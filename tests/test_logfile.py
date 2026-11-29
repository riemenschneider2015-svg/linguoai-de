import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from linguoai import logfile
from linguoai.logfile import SessionLog, log_file


class SessionLogTests(unittest.TestCase):
    def test_saved_log_redacts_known_keys_in_provider_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "linguoai.log"
            with patch.dict("os.environ", {"GEMINI_API_KEY": "test/credential"}):
                SessionLog(path).write("Provider failed with test%2Fcredential")
            self.assertIn("[REDACTED]", path.read_text(encoding="utf-8"))
            self.assertNotIn("credential", path.read_text(encoding="utf-8"))

    def test_log_file_lives_in_the_app_data_directory(self) -> None:
        self.assertEqual(log_file(), Path.home() / ".linguoai" / "logs" / "linguoai.log")

    def test_writes_timestamped_lines_with_level_and_appends(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "linguoai.log"
            SessionLog(path, title="Start").write("Job gestartet", "info")
            SessionLog(path).write("[ 42.00%] Übersetze", "progress")
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 3)
            self.assertIn("=== Start ===", lines[0])
            self.assertIn("[info     ] Job gestartet", lines[1])
            self.assertIn("[progress ] [ 42.00%] Übersetze", lines[2])
            self.assertRegex(lines[1], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ")

    def test_rotates_oversized_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "linguoai.log"
            path.write_text("alt" * 50, encoding="utf-8")
            original = logfile.MAXIMUM_LOG_BYTES
            logfile.MAXIMUM_LOG_BYTES = 100
            try:
                SessionLog(path).write("neu")
            finally:
                logfile.MAXIMUM_LOG_BYTES = original
            self.assertTrue(path.with_name("linguoai.log.1").exists())
            self.assertIn("neu", path.read_text(encoding="utf-8"))

    def test_unwritable_target_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            blocker = Path(temporary) / "blocker"
            blocker.write_text("x", encoding="utf-8")
            SessionLog(blocker / "linguoai.log").write("egal")


if __name__ == "__main__":
    unittest.main()
