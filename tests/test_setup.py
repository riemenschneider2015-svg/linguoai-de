from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from linguoai import __version__
from scripts import build_setup

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = (ROOT / "website" if (ROOT / "website").is_dir() else ROOT) / "downloads"
SETUP_EXE = DOWNLOADS / f"LinguoAI-Setup-{__version__}.exe"
CHECKSUMS = DOWNLOADS / f"SHA256SUMS-{__version__}.txt"
HAS_DOWNLOADS = CHECKSUMS.is_file()


class SetupTests(unittest.TestCase):
    def test_setup_source_and_release_integration(self) -> None:
        source = (ROOT / "installer" / "LinguoAISetup.cs").read_text(encoding="utf-8")
        self.assertIn('internal const string AppVersion = "@VERSION@";', source)
        self.assertIn("FACT_SUMMARY_SYSTEM_PROMPT", source)
        self.assertIn("--silent", source)
        self.assertIn("--extras", source)

        workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("downloads/LinguoAI-Setup-${VERSION}.exe", workflow)

    @unittest.skipUnless(HAS_DOWNLOADS, "Download-Artefakte fehlen in diesem Arbeitsbaum.")
    def test_setup_executable_exists_and_matches_checksum(self) -> None:
        self.assertTrue(SETUP_EXE.is_file(), f"Setup EXE fehlt: {SETUP_EXE}")
        payload = SETUP_EXE.read_bytes()
        self.assertTrue(payload.startswith(b"MZ"), "Setup EXE besitzt keine gültige PE-Signatur.")

        digest = hashlib.sha256(payload).hexdigest()
        expected = f"{digest}  {SETUP_EXE.name}"
        manifest_lines = CHECKSUMS.read_text(encoding="utf-8").splitlines()
        self.assertIn(expected, manifest_lines)

    @unittest.skipUnless(
        sys.platform == "win32",
        "Setup-Kompilierung erfordert Windows/.NET Framework.",
    )
    def test_build_setup_compiles_and_cli_flags_work(self) -> None:
        with tempfile.TemporaryDirectory(prefix="linguoai-setup-test-") as temporary:
            out_exe = Path(temporary) / f"LinguoAI-Setup-{__version__}.exe"
            built = build_setup.build_setup(out_exe)
            self.assertEqual(built, out_exe)
            self.assertTrue(out_exe.is_file())
            self.assertTrue(out_exe.read_bytes().startswith(b"MZ"))

            ver = subprocess.run(
                [str(out_exe), "--version"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(ver.stdout.strip(), f"LinguoAI-Setup {__version__}")

            hlp = subprocess.run(
                [str(out_exe), "--help"],
                capture_output=True,
                text=True,
                check=True,
            )
            flags = (
                "--silent",
                "--dir",
                "--extras",
                "--lang",
                "--cuda",
                "--no-shortcuts",
                "--no-register",
            )
            for flag in flags:
                self.assertIn(flag, hlp.stdout)

            chk = subprocess.run(
                [str(out_exe), "--check-only", "--lang", "fr"],
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(chk.stdout)
            self.assertEqual(data["version"], __version__)
            self.assertEqual(data["lang"], "fr")
            self.assertIn("LinguoAI", data["default_dir"])
            self.assertIn("python", data)
            self.assertIn("ffmpeg_dir", data)

    @unittest.skipUnless(
        sys.platform == "win32" and HAS_DOWNLOADS,
        "Windows Setup CLI-Check erfordert Windows und gebaute EXE.",
    )
    def test_check_only_respects_python_and_ffmpeg_env_overrides(self) -> None:
        base_python = getattr(sys, "_base_executable", sys.executable)
        with tempfile.TemporaryDirectory(prefix="linguoai-ff-override-") as temporary:
            ff_dir = Path(temporary)
            (ff_dir / "ffmpeg.exe").write_bytes(b"MZ")
            (ff_dir / "ffprobe.exe").write_bytes(b"MZ")

            env = os.environ.copy()
            env["LINGUOAI_PYTHON"] = str(base_python)
            env["LINGUOAI_FFMPEG_DIR"] = str(ff_dir)
            chk = subprocess.run(
                [str(SETUP_EXE), "--check-only"],
                capture_output=True,
                text=True,
                env=env,
                check=True,
            )
            data = json.loads(chk.stdout)
            self.assertEqual(Path(data["python"]).resolve(), Path(base_python).resolve())
            self.assertEqual(Path(data["ffmpeg_dir"]).resolve(), ff_dir.resolve())


if __name__ == "__main__":
    unittest.main()
