from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from linguoai import i18n


class I18nTests(unittest.TestCase):
    def tearDown(self) -> None:
        i18n.set_language("de")

    def test_translates_into_ukrainian_and_back(self) -> None:
        self.assertEqual(i18n.switch_text("Start", "uk"), "Старт")
        self.assertEqual(i18n.switch_text("Старт", "de"), "Start")

    def test_unknown_texts_are_left_alone(self) -> None:
        self.assertEqual(i18n.switch_text("67 %", "uk"), "67 %")
        self.assertEqual(i18n.switch_text("", "uk"), "")

    def test_whitespace_is_normalised(self) -> None:
        self.assertEqual(i18n.switch_text("   Start   ", "uk"), "Старт")
        self.assertEqual(
            i18n.switch_text("Strg+O: Datei  ·  Strg+Enter: Start  ·  Esc: Abbrechen", "uk"),
            "Ctrl+O: файл · Ctrl+Enter: старт · Esc: скасувати",
        )

    def test_language_code_and_display_name_round_trip(self) -> None:
        self.assertEqual(i18n.language_code("Українська"), "uk")
        self.assertEqual(i18n.language_code("Deutsch"), "de")
        self.assertEqual(i18n.language_code("Klingon"), "de")
        self.assertEqual(i18n.display_name("uk"), "Українська")
        self.assertEqual(i18n.display_name("klingon"), "Deutsch")

    def test_set_language_falls_back_to_german(self) -> None:
        i18n.set_language("uk")
        self.assertEqual(i18n.current_language(), "uk")
        self.assertEqual(i18n.translate("Start"), "Старт")
        self.assertEqual(i18n.set_language("klingon"), "de")
        self.assertEqual(i18n.translate("Start"), "Start")

    def test_ukrainian_table_is_reversible(self) -> None:
        texts = [value for key, value in i18n._UKRAINIAN.items()]
        self.assertEqual(len(texts), len(set(texts)), "doppelte ukrainische Texte")
        for german, ukrainian in i18n._UKRAINIAN.items():
            self.assertEqual(i18n.switch_text(ukrainian, "de"), german)
            self.assertEqual(i18n.switch_text(german, "uk"), ukrainian)

    def test_all_tool_languages_are_selectable(self) -> None:
        self.assertGreaterEqual(len(i18n.UI_LANGUAGE_NAMES), 38)
        for code in ("de", "uk", "en", "fr", "tr", "zh-CN", "ar"):
            self.assertIn(code, i18n.UI_LANGUAGE_NAMES)
        self.assertEqual(i18n.language_code("Französisch"), "fr")
        self.assertEqual(i18n.display_name("fr"), "Französisch")
        self.assertEqual(i18n.UI_LANGUAGE_NAMES["uk"], "Українська")

    def test_builtin_offline_desktop_locales_are_complete_and_reversible(self) -> None:
        from linguoai import desktop_locales

        expected = ("de", "uk", "en", "ru", "tr", "es", "it", "fr", "pt", "pl", "nl")
        self.assertEqual(i18n.desktop_supported_builtin_locales(), expected)
        for code in desktop_locales.DESKTOP_LOCALES:
            with self.subTest(locale=code):
                self.assertTrue(i18n.language_ready(code))
                table = i18n._tables[code]
                # Alle Schluessel der Desktop-Oberflaeche muessen eindeutig bleiben.
                self.assertEqual(len(table), len(set(table.values())))
                for german_key in i18n._UKRAINIAN:
                    translated = i18n.switch_text(german_key, code)
                    self.assertTrue(translated.strip())
                    self.assertEqual(i18n.switch_text(translated, "de"), german_key)

    def test_resolve_desktop_ui_language_detects_supported_languages(self) -> None:
        self.assertEqual(i18n.resolve_desktop_ui_language("fr-FR"), "fr")
        self.assertEqual(
            i18n.resolve_desktop_ui_language(None, environ={}, os_locale="pl_PL"), "pl"
        )
        self.assertEqual(
            i18n.resolve_desktop_ui_language(
                None, environ={"LINGUOAI_UI_LANGUAGE": "nl-NL"}, os_locale="de_DE"
            ),
            "nl",
        )
        self.assertEqual(i18n.resolve_desktop_ui_language("auto", environ={}, os_locale="C"), "en")

    def test_other_languages_use_translator_and_cache(self) -> None:
        code = "xx-test"
        self.addCleanup(i18n._tables.pop, code, None)
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "ui-xx.json"
            requested: list[str] = []

            def fake_translator(language: str, texts):
                requested.append(language)
                return {text: f"XX {text}" for text in texts}

            self.assertTrue(
                i18n.ensure_language(code, translator=fake_translator, cache_path=cache)
            )
            self.assertEqual(requested, [code])
            self.assertTrue(i18n.language_ready(code))
            self.assertEqual(i18n.switch_text("Start", code), "XX Start")
            self.assertEqual(i18n.switch_text("XX Start", "de"), "Start")
            self.assertEqual(json.loads(cache.read_text(encoding="utf-8"))["Start"], "XX Start")

            # Ein zweiter Aufruf nutzt den Cache statt erneut zu übersetzen.
            i18n._tables.pop(code)

            def failing_translator(language: str, texts):
                raise AssertionError("Cache wurde nicht benutzt")

            self.assertTrue(
                i18n.ensure_language(code, translator=failing_translator, cache_path=cache)
            )
            self.assertEqual(i18n.switch_text("Abbrechen", code), "XX Abbrechen")

    def test_missing_translation_source_reports_failure(self) -> None:
        def broken_translator(language: str, texts):
            raise RuntimeError("offline")

        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "ui-yy.json"
            self.assertFalse(
                i18n.ensure_language("yy", translator=broken_translator, cache_path=cache)
            )
            self.assertFalse(i18n.language_ready("yy"))

    def test_interface_strings_used_by_the_window_exist(self) -> None:
        for text in (
            "Sprache",
            "Verarbeitung starten",
            "Abbrechen",
            "Zielsprache",
            "Quellsprache",
            "Online-Dienste und Schlüssel",
            "Technisches Protokoll",
        ):
            self.assertTrue(i18n.has_translation(text), text)


if __name__ == "__main__":
    unittest.main()
