import importlib.util
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from linguoai.settings import load_settings, save_settings
from linguoai.update_client import Release, UpdateError


@unittest.skipUnless(importlib.util.find_spec("ttkbootstrap"), "ttkbootstrap not installed")
class UpdatePanelTests(unittest.TestCase):
    def setUp(self):
        from linguoai import update_ui as ui

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        for target, replacement in (
            ("ttk", Mock()),
            ("tk", Mock()),
            ("messagebox", Mock()),
            ("webbrowser", Mock()),
            ("latest_release", Mock()),
            ("prepare_update", Mock()),
            ("__version__", "2.9.9"),
        ):
            change = patch.object(ui, target, replacement)
            change.start()
            self.addCleanup(change.stop)
        home = patch.object(Path, "home", return_value=self.project)
        home.start()
        self.addCleanup(home.stop)
        self.ui = ui
        self.release = Release("2.10.0", "a" * 64, 500)
        self.ui.latest_release.return_value = self.release
        self.dialog = self.ui.messagebox.askyesno
        self.busy = False
        self.panel = ui.UpdatePanel(Mock(), self.project, {}, lambda: self.busy)
        self.panel.automatic.get.return_value = True
        self.callback = self.panel.frame.after
        self.assertEqual(self.callback.call_args.args[0], 1800)

    def poll(self):
        self.callback.call_args.args[1]()

    def finish(self):
        # Nur die Testschleife wartet auf den Worker. Tk bleibt dabei im Hauptthread.
        for _ in range(200):
            if not self.panel.pending:
                return
            threading.Event().wait(0.005)
            self.poll()
        self.fail("Update-Prüfung wurde nicht beendet")

    def test_no_skips_only_one_version_and_preserves_settings(self):
        save_settings({"source_language": "de"})
        self.dialog.return_value = False
        self.poll()
        self.finish()
        self.dialog.assert_called_once()
        self.assertEqual(load_settings()["source_language"], "de")
        self.assertEqual(load_settings()["skipped_update"], self.release.version)
        self.panel.check(automatic=True)
        self.finish()
        self.dialog.assert_called_once()
        self.panel.check()
        self.finish()
        self.assertEqual(self.dialog.call_count, 2)
        self.ui.latest_release.return_value = Release("2.11.0", "b" * 64, 600)
        self.panel.check(automatic=True)
        self.finish()
        self.assertEqual(self.dialog.call_count, 3)
        self.ui.prepare_update.assert_not_called()
        self.ui.webbrowser.open_new.assert_not_called()

    def test_yes_prepares_exactly_the_approved_package_after_video_job(self):
        self.busy = True
        self.dialog.return_value = True
        self.poll()
        self.poll()
        self.panel.check()
        self.dialog.assert_not_called()
        self.ui.prepare_update.assert_not_called()
        self.busy = False
        self.finish()
        self.ui.latest_release.assert_called_once()
        self.ui.prepare_update.assert_called_once_with(self.project, self.release)
        self.assertEqual(self.panel.ready, self.release.version)
        self.ui.messagebox.showinfo.assert_called_once()
        self.panel.check()
        self.ui.prepare_update.assert_called_once()

    def test_disabled_startup_does_not_contact_github_and_manual_check_works(self):
        self.panel.automatic.get.return_value = False
        self.panel._save()
        self.assertFalse(load_settings()["check_updates_on_start"])
        self.poll()
        self.ui.latest_release.assert_not_called()
        self.ui.latest_release.return_value = Release("2.9.9", "a" * 64, 500)
        self.panel.check()
        self.finish()
        self.ui.messagebox.showinfo.assert_called_once()
        self.dialog.assert_not_called()

    def test_offline_start_is_silent_and_manual_failure_is_visible(self):
        self.ui.latest_release.side_effect = UpdateError()
        self.poll()
        self.finish()
        self.ui.messagebox.showwarning.assert_not_called()
        self.panel.check()
        self.finish()
        self.ui.messagebox.showwarning.assert_called_once()
        self.ui.prepare_update.assert_not_called()

    def test_failed_download_does_not_claim_success_or_open_browser_without_consent(self):
        self.dialog.side_effect = [True, False]
        self.ui.prepare_update.side_effect = UpdateError()
        self.poll()
        self.finish()
        self.assertFalse(self.panel.ready)
        self.ui.messagebox.showinfo.assert_not_called()
        self.ui.webbrowser.open_new.assert_not_called()

    def test_unmanaged_install_opens_only_the_approved_release_page(self):
        self.panel.project = None
        self.dialog.return_value = True
        self.poll()
        self.finish()
        self.ui.webbrowser.open_new.assert_called_once_with(self.release.page_url)
        self.ui.prepare_update.assert_not_called()
