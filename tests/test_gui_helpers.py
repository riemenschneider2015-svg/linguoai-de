from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


@unittest.skipUnless(importlib.util.find_spec("ttkbootstrap"), "ttkbootstrap not installed")
class GuiHelperTests(unittest.TestCase):
    def test_recognition_depends_on_subtitles_for_each_selected_video(self) -> None:
        from linguoai.gui import LinguoAIApp

        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            video = folder / "first.mp4"
            video.touch()
            subtitle = video.with_suffix(".srt")
            subtitle.touch()
            app = SimpleNamespace(
                subtitle_path=Mock(),
                source_path=Mock(),
                use_existing_subtitles=Mock(),
                output_path=Mock(),
                _source_mode="file",
            )
            app.use_existing_subtitles.get.return_value = True
            app.output_path.get.return_value = str(folder / "out")
            app.subtitle_path.get.return_value = ""
            app.source_path.get.return_value = str(video)
            app._source_subtitle = lambda: LinguoAIApp._source_subtitle(app)
            self.assertFalse(LinguoAIApp._needs_recognition(app))
            app._source_mode = "folder"
            app.source_path.get.return_value = str(folder)
            app.subtitle_path.get.return_value = str(folder / "unrelated.srt")
            self.assertIsNone(app._source_subtitle())
            self.assertFalse(LinguoAIApp._needs_recognition(app))
            (folder / "child").mkdir()
            (folder / "child" / "second.mp4").touch()
            self.assertTrue(LinguoAIApp._needs_recognition(app))
            app._source_mode = "file"
            app.subtitle_path.get.return_value = ""
            app.source_path.get.return_value = str(video)
            app.use_existing_subtitles.get.return_value = False
            self.assertTrue(LinguoAIApp._needs_recognition(app))
            app.subtitle_path.get.return_value = str(subtitle)
            self.assertFalse(LinguoAIApp._needs_recognition(app))

    def test_main_window_builds_with_installed_ttkbootstrap(self) -> None:
        from tkinter import TclError

        from linguoai.gui import LinguoAIApp, ttk

        try:
            root = ttk.Window(themename="darkly")
        except TclError as error:
            self.skipTest(f"Tk display unavailable: {error}")
        self.addCleanup(root.destroy)
        root.withdraw()
        temporary_home = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_home.cleanup)
        home_patch = patch.object(Path, "home", return_value=Path(temporary_home.name))
        home_patch.start()
        self.addCleanup(home_patch.stop)
        app = LinguoAIApp(root)
        root.update_idletasks()
        self.assertIn("LinguoAI", root.title())
        self.assertTrue(app.parakeet_model_directory.get().strip())

        # Statusanzeige, Sprachwahl und Theme-Schalter sitzen in einer Zeile.
        controls = {app.run_badge.winfo_parent()}
        self.assertEqual(
            {
                widget.winfo_parent()
                for widget in (app.run_badge, app.language_choice, app.theme_button)
            },
            controls,
        )
        self.assertGreaterEqual(len(app.language_choice.cget("values")), 38)

        # Die Oberfläche muss ohne zweites Tk-Fenster auskommen (ttkbootstrap-Layouts
        # werden pro Prozess nur einmal registriert), daher hier mitgeprüft.
        self._check_interface_language_switch(app, root)
        self._check_subtitle_on_source_change(app, Path(temporary_home.name))

    def _check_subtitle_on_source_change(self, app, folder: Path) -> None:
        first = folder / "first.mp4"
        second = folder / "second.mp4"
        manual = folder / "captions.srt"
        sidecar = second.with_suffix(".srt")
        for path in (first, second, manual, sidecar):
            path.touch()

        app.subtitle_path.set(str(manual))
        with patch("linguoai.gui.filedialog.askopenfilename", return_value=str(first)):
            app._select_file()
            self.assertEqual(app._source_subtitle(), manual)
            app._select_file()
            self.assertEqual(app._source_subtitle(), manual)

        app.source_path.set(str(second))
        self.assertEqual(app.subtitle_path.get(), "")
        self.assertEqual(app._source_subtitle(), sidecar)

        app.subtitle_path.set(str(manual))
        with patch("linguoai.gui.filedialog.askdirectory", return_value=str(folder)):
            app._select_folder()
        self.assertEqual(app.subtitle_path.get(), "")
        self.assertIsNone(app._source_subtitle())

        # Auch eine vor dem ersten Video gewählte SRT gehört nie zu einem Ordner.
        app.source_path.set("")
        app.subtitle_path.set(str(manual))
        with patch("linguoai.gui.filedialog.askdirectory", return_value=str(folder)):
            app._select_folder()
        self.assertEqual(app.subtitle_path.get(), "")
        self.assertTrue(app._needs_recognition())  # first.mp4 fehlt noch die SRT.
        first.with_suffix(".srt").touch()
        self.assertFalse(app._needs_recognition())
        app._set_running_state(True)
        app._set_running_state(False)
        for control in (app.subtitle_entry, app.subtitle_button):
            self.assertTrue(control.instate(["disabled"]))
        with patch("linguoai.gui.filedialog.askopenfilename") as choose:
            app._select_subtitle()
            choose.assert_not_called()

        # Ein Ordner als Zwischenstand beim Eintippen ist noch keine Auswahl.
        app.source_path.set("")
        app.subtitle_path.set(str(manual))
        app.source_path.set(str(folder))
        self.assertIsNone(app._source_subtitle())
        app.source_path.set(str(first))
        self.assertEqual(app._source_subtitle(), manual)
        for control in (app.subtitle_entry, app.subtitle_button):
            self.assertFalse(control.instate(["disabled"]))

        app.source_path.set("")
        app.subtitle_path.set(str(manual))
        app.source_path.set(str(folder))
        app.source_entry.event_generate("<FocusOut>")
        self.assertEqual(app.subtitle_path.get(), "")

    def _check_interface_language_switch(self, app, root) -> None:
        from linguoai import i18n

        self.addCleanup(i18n.set_language, "de")
        app._remember_settings = lambda: None

        app.ui_language.set("Українська")
        app._on_language_change()
        root.update_idletasks()
        self.assertEqual(app.notebook.tab(0, "text").strip(), "Старт")
        self.assertEqual(app.start_button.cget("text"), "Почати обробку")

        app.ui_language.set("Deutsch")
        app._on_language_change()
        root.update_idletasks()
        self.assertEqual(app.notebook.tab(0, "text").strip(), "Start")
        self.assertEqual(app.start_button.cget("text"), "Verarbeitung starten")

    def test_language_display_and_custom_code_are_parsed(self) -> None:
        from linguoai.gui import LinguoAIApp

        self.assertEqual(LinguoAIApp._code_from_display("Deutsch [de]"), "de")
        self.assertEqual(LinguoAIApp._code_from_display("zh-cn"), "zh-CN")
        self.assertEqual(LinguoAIApp._code_from_display("ace"), "ace")

    def test_file_output_suggestion_contains_current_target(self) -> None:
        from linguoai.gui import LinguoAIApp

        source = Path("C:/Videos/demo.mp4")
        suggestion = LinguoAIApp._suggest_output_path(source, "fr", "file")
        self.assertEqual(Path(suggestion), source.with_name("demo.translated-fr.mp4"))

    def test_folder_output_suggestion_contains_current_target(self) -> None:
        from linguoai.gui import LinguoAIApp

        source = Path("C:/Videos/Eingang")
        suggestion = LinguoAIApp._suggest_output_path(source, "de", "folder")
        self.assertEqual(Path(suggestion), source.with_name("Eingang-translated-de"))

    def test_chatterbox_language_check_handles_regional_codes(self) -> None:
        from linguoai.gui import LinguoAIApp

        self.assertTrue(LinguoAIApp._chatterbox_supports_language("de-DE"))
        self.assertTrue(LinguoAIApp._chatterbox_supports_language("zh-CN"))
        self.assertFalse(LinguoAIApp._chatterbox_supports_language("vi"))

    def test_default_asr_engine_prefers_parakeet_with_ready_model(self) -> None:
        from linguoai.gui import ASR_ENGINE_DISPLAY, default_asr_engine_display

        whisper = next(k for k, v in ASR_ENGINE_DISPLAY.items() if v == "whisper")
        parakeet = next(k for k, v in ASR_ENGINE_DISPLAY.items() if v == "parakeet")
        self.assertEqual(default_asr_engine_display({}, True), parakeet)
        self.assertEqual(default_asr_engine_display({}, False), whisper)
        self.assertEqual(default_asr_engine_display({"asr_engine": "parakeet"}, False), whisper)
        self.assertEqual(default_asr_engine_display({"asr_engine": "whisper"}, True), whisper)

    def test_default_languages_are_ukrainian_target_and_german_source(self) -> None:
        from linguoai.gui import (
            AUTO_SOURCE_DISPLAY,
            stored_source_language_display,
            stored_target_language_display,
        )

        self.assertEqual(stored_target_language_display({}), "Ukrainisch [uk]")
        self.assertEqual(stored_source_language_display({}), "Deutsch [de]")
        self.assertEqual(stored_target_language_display({"target_language": "en"}), "Englisch [en]")
        self.assertEqual(
            stored_source_language_display({"source_language": "auto"}), AUTO_SOURCE_DISPLAY
        )
        self.assertEqual(
            stored_source_language_display({"source_language": "fr"}), "Französisch [fr]"
        )

    def test_default_translation_service_is_gemini(self) -> None:
        from linguoai.gui import SERVICE_DISPLAY, LinguoAIApp

        gemini = next(k for k, v in SERVICE_DISPLAY.items() if v == "gemini")
        deepl = next(k for k, v in SERVICE_DISPLAY.items() if v == "deepl")
        self.assertEqual(LinguoAIApp._default_service_display(), gemini)
        self.assertEqual(
            LinguoAIApp._default_service_display({"translation_service": "deepl"}), deepl
        )

    def test_parakeet_model_helpers_available(self) -> None:
        from linguoai.model_downloader import default_parakeet_directory, is_parakeet_model_ready

        self.assertIsNotNone(default_parakeet_directory())
        self.assertFalse(is_parakeet_model_ready(Path("/nonexistent/path/for/test")))

    def test_check_environment_with_parakeet_does_not_raise_unbound_local(self) -> None:
        import types

        from linguoai.gui import ASR_ENGINE_DISPLAY, LinguoAIApp

        status_value = []
        parakeet_key = next(k for k, v in ASR_ENGINE_DISPLAY.items() if v == "parakeet")
        fake_app = types.SimpleNamespace(
            _needs_recognition=lambda: True,
            environment_label=types.SimpleNamespace(configure=lambda **kw: None),
            environment_status=types.SimpleNamespace(set=lambda val: status_value.append(val)),
            asr_engine=types.SimpleNamespace(get=lambda: parakeet_key),
            parakeet_model_directory=types.SimpleNamespace(get=lambda: ""),
            _missing_modules=lambda mods: [],
            service=types.SimpleNamespace(get=lambda: "google"),
            optimize=types.SimpleNamespace(get=lambda: False),
            _tts_engine_code=lambda: "edge",
            compute_type=types.SimpleNamespace(get=lambda: "Automatisch"),
            device=types.SimpleNamespace(get=lambda: "Automatisch (empfohlen)"),
        )
        LinguoAIApp._check_environment(fake_app)
        self.assertTrue(any("Parakeet-Modell herunterladen" in s for s in status_value))

    def test_study_summary_settings_persist_through_settings_store(self) -> None:
        from linguoai.settings import load_settings, save_settings

        with tempfile.TemporaryDirectory() as temporary:
            settings_file = Path(temporary) / "settings.json"
            save_settings(
                {"study_summary": True, "study_summary_mode": "text"},
                path=settings_file,
            )
            loaded = load_settings(path=settings_file)
            self.assertEqual(loaded["study_summary"], True)
            self.assertEqual(loaded["study_summary_mode"], "text")


if __name__ == "__main__":
    unittest.main()
