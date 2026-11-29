import tempfile
import unittest
from pathlib import Path

from linguoai.settings import load_settings, save_settings, settings_path


class SettingsTests(unittest.TestCase):
    def test_provider_credentials_are_never_persisted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            save_settings({"ui_language": "uk", "gemini_api_key": "test-secret"}, path)
            self.assertEqual(load_settings(path), {"ui_language": "uk"})
            self.assertNotIn("test-secret", path.read_text(encoding="utf-8"))

    def test_settings_path_lives_next_to_the_models(self) -> None:
        self.assertEqual(settings_path(), Path.home() / ".linguoai" / "settings.json")

    def test_roundtrip_keeps_asr_choice_without_partial_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            values = {
                "asr_engine": "parakeet",
                "parakeet_model_directory": "C:/Modelle/parakeet-v3",
                "parakeet_profile": "multilingual-v3",
            }
            save_settings(values, path)
            self.assertEqual(load_settings(path), values)
            self.assertEqual([item.name for item in path.parent.iterdir()], ["settings.json"])

    def test_broken_or_foreign_files_are_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            path.write_text("{kaputt", encoding="utf-8")
            self.assertEqual(load_settings(path), {})
            path.write_text("[1, 2]", encoding="utf-8")
            self.assertEqual(load_settings(path), {})
            self.assertEqual(load_settings(Path(temporary) / "fehlt.json"), {})

    def test_unserializable_values_keep_the_previous_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.json"
            save_settings({"asr_engine": "whisper"}, path)
            save_settings({"asr_engine": object()}, path)
            self.assertEqual(load_settings(path), {"asr_engine": "whisper"})


if __name__ == "__main__":
    unittest.main()
