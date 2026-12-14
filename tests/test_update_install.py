import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from linguoai import __version__, desktop_launcher
from linguoai.desktop_launcher import active_wheel, update_dir
from linguoai.update_client import Release, UpdateError
from linguoai.update_install import prepare_update


def make_wheel(version="99.1.1", *, requires="", gui=None, package="linguoai"):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(
            f"linguoai-{version}.dist-info/METADATA",
            f"Name: {package}\nVersion: {version}\n{requires}\n",
        )
        archive.writestr(
            "linguoai/__init__.py",
            f"__version__ = '{version}'\n"
            "def _load_project_environment(project):\n"
            "    global setting\n"
            "    setting = (project / '.env').read_text()\n",
        )
        archive.writestr("linguoai/desktop_launcher.py", "")
        archive.writestr(
            "linguoai/gui.py",
            gui
            or "def run_gui(update_root):\n"
            "    from . import __version__, setting\n"
            "    print(__version__, setting)\n",
        )
    payload = data.getvalue()
    return Release(version, hashlib.sha256(payload).hexdigest(), len(payload)), payload


class UpdateInstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / "LinguoAI Desktop"
        package = self.project / "linguoai"
        package.mkdir(parents=True)
        self.launcher = package / "desktop_launcher.py"
        shutil.copyfile(desktop_launcher.__file__, self.launcher)
        (package / "__init__.py").write_text(f"__version__ = '{__version__}'\n")
        (package / "gui.py").write_text("def run_gui(update_root): print('original')\n")
        (self.project / "pyproject.toml").write_text(f'version = "{__version__}"\n')
        (self.project / ".env").write_bytes(b"local-setting")
        self.marker = update_dir(self.project) / "active.json"
        download = patch("linguoai.update_install.download_wheel")
        self.download = download.start()
        self.addCleanup(download.stop)

    def stage(self, version="99.1.1", **kwargs):
        release, self.download.return_value = make_wheel(version, **kwargs)
        prepare_update(self.project, release)

    def launch(self, *args):
        return subprocess.check_output(
            [sys.executable, "-I", str(self.launcher), *args], text=True, timeout=10
        ).strip()

    def test_next_start_loads_only_the_verified_wheel_and_preserves_project(self):
        self.assertEqual(self.launch(), "original")
        self.stage()
        path, version = active_wheel(self.project)
        self.assertEqual(version, "99.1.1")
        self.assertEqual(path.read_bytes(), self.download.return_value)
        self.assertEqual(self.launch(), "99.1.1 local-setting")
        self.assertEqual(self.launch("--original"), "original")
        self.assertEqual((self.project / ".env").read_bytes(), b"local-setting")
        path.write_bytes(b"damaged")
        self.assertEqual(self.launch(), "original")

    def test_failed_import_restarts_the_original_without_a_loop(self):
        self.stage(gui="raise ImportError('incompatible')\n")
        self.assertEqual(self.launch(), "original")

    def test_corrupt_marker_or_newer_base_never_selects_the_old_wheel(self):
        self.stage()
        (self.project / "pyproject.toml").write_text('version = "99.1.2"\n')
        self.assertIsNone(active_wheel(self.project))
        (self.project / "pyproject.toml").write_text(f'version = "{__version__}"\n')
        for invalid in ("{", "[]", '{"version":"99.1.1","sha256":"../other"}'):
            with self.subTest(invalid=invalid):
                self.marker.write_text(invalid)
                self.assertIsNone(active_wheel(self.project))

    def test_bad_digest_or_incompatible_package_cannot_replace_the_active_update(self):
        self.stage()
        before = self.marker.read_bytes()
        release, data = make_wheel("99.1.2")
        self.download.return_value = b"!" + data[1:]
        with self.assertRaises(UpdateError):
            prepare_update(self.project, release)
        for changes in (
            {"package": "other"},
            {"requires": "Requires-Python: >=100"},
            {"requires": "Requires-Dist: packaging>=123456"},
        ):
            with self.subTest(changes=changes), self.assertRaises(UpdateError):
                self.stage("99.1.2", **changes)
        self.assertEqual(self.marker.read_bytes(), before)
        self.assertEqual(active_wheel(self.project)[1], "99.1.1")

    def test_blocked_marker_swap_leaves_the_previous_wheel_runnable(self):
        self.stage()
        before = self.marker.read_bytes()
        replace = os.replace

        def block_commit(source, target):
            if target == self.marker:
                raise PermissionError("locked")
            return replace(source, target)

        with (
            patch("linguoai.update_install.os.replace", side_effect=block_commit),
            self.assertRaises(UpdateError),
        ):
            self.stage("99.1.2")
        self.assertEqual(self.marker.read_bytes(), before)
        self.assertEqual(self.launch(), "99.1.1 local-setting")

    def test_no_downgrade_of_the_running_or_prepared_version(self):
        for version in ("0.0.1", __version__):
            with self.subTest(version=version), self.assertRaises(UpdateError):
                self.stage(version)
        self.download.assert_not_called()
        self.stage("99.1.10")
        with self.assertRaises(UpdateError):
            self.stage("99.1.9")
        self.assertEqual(active_wheel(self.project)[1], "99.1.10")
