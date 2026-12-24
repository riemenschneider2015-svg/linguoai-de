# ruff: noqa: RUF001
"""Dependency-free localization helpers shared by LinguoAI frontends.

German source strings are used as catalog keys.  This keeps migration of the
existing user interfaces small while still separating translated labels from
application state and provider codes.
"""

from __future__ import annotations

import json
import locale as system_locale
import os
import string
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .config import LANGUAGES
from .desktop_locales import DESKTOP_LOCALES, build_desktop_tables

SUPPORTED_UI_LOCALES = ("de", "en", "ru", "uk", "tr", "es", "it")
DEFAULT_UI_LOCALE = "en"
UI_LANGUAGE_ENV = "LINGUOAI_UI_LANGUAGE"

_SETTINGS_FILE_NAME = "settings.json"
_SETTINGS_VERSION = 1
_MAX_SETTINGS_BYTES = 64 * 1024

_LOCALE_NAME_ALIASES = {
    "deutsch": "de",
    "german": "de",
    "deu": "de",
    "ger": "de",
    "english": "en",
    "englisch": "en",
    "eng": "en",
    "russian": "ru",
    "russisch": "ru",
    "rus": "ru",
    "ukrainian": "uk",
    "ukrainisch": "uk",
    "ukr": "uk",
    "turkish": "tr",
    "türkisch": "tr",
    "turkisch": "tr",
    "tur": "tr",
    "spanish": "es",
    "spanisch": "es",
    "spa": "es",
    "italian": "it",
    "italienisch": "it",
    "ita": "it",
}

# Each German source string has complete translations for the six non-German
# locales.  Catalogs are generated below and exposed as immutable mappings.
_TRANSLATIONS: dict[str, dict[str, str]] = {
    "Automatisch": {
        "en": "Automatic",
        "ru": "Автоматически",
        "uk": "Автоматично",
        "tr": "Otomatik",
        "es": "Automático",
        "it": "Automatico",
    },
    "Automatisch erkennen": {
        "en": "Detect automatically",
        "ru": "Определять автоматически",
        "uk": "Визначати автоматично",
        "tr": "Otomatik algıla",
        "es": "Detectar automáticamente",
        "it": "Rileva automaticamente",
    },
    "Automatisch (empfohlen)": {
        "en": "Automatic (recommended)",
        "ru": "Автоматически (рекомендуется)",
        "uk": "Автоматично (рекомендовано)",
        "tr": "Otomatik (önerilen)",
        "es": "Automático (recomendado)",
        "it": "Automatico (consigliato)",
    },
    "Bereit": {
        "en": "Ready",
        "ru": "Готово",
        "uk": "Готово",
        "tr": "Hazır",
        "es": "Listo",
        "it": "Pronto",
    },
    "Bereit für ein Video": {
        "en": "Ready for a video",
        "ru": "Готово к обработке видео",
        "uk": "Готово до обробки відео",
        "tr": "Video için hazır",
        "es": "Listo para procesar un vídeo",
        "it": "Pronto per elaborare un video",
    },
    "Start": {
        "en": "Start",
        "ru": "Начало",
        "uk": "Початок",
        "tr": "Başlangıç",
        "es": "Inicio",
        "it": "Avvio",
    },
    "Erweitert": {
        "en": "Advanced",
        "ru": "Дополнительно",
        "uk": "Розширені налаштування",
        "tr": "Gelişmiş",
        "es": "Avanzado",
        "it": "Avanzate",
    },
    "Protokoll": {
        "en": "Log",
        "ru": "Журнал",
        "uk": "Журнал",
        "tr": "Günlük",
        "es": "Registro",
        "it": "Registro",
    },
    "Video und Ausgabe": {
        "en": "Video and output",
        "ru": "Видео и результат",
        "uk": "Відео та результат",
        "tr": "Video ve çıktı",
        "es": "Vídeo y salida",
        "it": "Video e output",
    },
    "Quelle": {
        "en": "Source",
        "ru": "Источник",
        "uk": "Джерело",
        "tr": "Kaynak",
        "es": "Origen",
        "it": "Origine",
    },
    "Datei …": {
        "en": "File …",
        "ru": "Файл …",
        "uk": "Файл …",
        "tr": "Dosya …",
        "es": "Archivo …",
        "it": "File …",
    },
    "Ordner …": {
        "en": "Folder …",
        "ru": "Папка …",
        "uk": "Папка …",
        "tr": "Klasör …",
        "es": "Carpeta …",
        "it": "Cartella …",
    },
    "Ausgabe": {
        "en": "Output",
        "ru": "Результат",
        "uk": "Результат",
        "tr": "Çıktı",
        "es": "Salida",
        "it": "Output",
    },
    "Auswählen …": {
        "en": "Select …",
        "ru": "Выбрать …",
        "uk": "Вибрати …",
        "tr": "Seç …",
        "es": "Seleccionar …",
        "it": "Seleziona …",
    },
    "Sprache und Übersetzung": {
        "en": "Language and translation",
        "ru": "Язык и перевод",
        "uk": "Мова та переклад",
        "tr": "Dil ve çeviri",
        "es": "Idioma y traducción",
        "it": "Lingua e traduzione",
    },
    "Zielsprache": {
        "en": "Target language",
        "ru": "Язык перевода",
        "uk": "Цільова мова",
        "tr": "Hedef dil",
        "es": "Idioma de destino",
        "it": "Lingua di destinazione",
    },
    "Quellsprache": {
        "en": "Source language",
        "ru": "Исходный язык",
        "uk": "Мова оригіналу",
        "tr": "Kaynak dil",
        "es": "Idioma de origen",
        "it": "Lingua di origine",
    },
    "Übersetzungsart": {
        "en": "Translation method",
        "ru": "Способ перевода",
        "uk": "Спосіб перекладу",
        "tr": "Çeviri yöntemi",
        "es": "Método de traducción",
        "it": "Metodo di traduzione",
    },
    "Erkennung und Stimme": {
        "en": "Recognition and voice",
        "ru": "Распознавание и голос",
        "uk": "Розпізнавання та голос",
        "tr": "Tanıma ve ses",
        "es": "Reconocimiento y voz",
        "it": "Riconoscimento e voce",
    },
    "Spracherkennungsmodell": {
        "en": "Speech recognition model",
        "ru": "Модель распознавания речи",
        "uk": "Модель розпізнавання мовлення",
        "tr": "Konuşma tanıma modeli",
        "es": "Modelo de reconocimiento de voz",
        "it": "Modello di riconoscimento vocale",
    },
    "TTS-Engine": {
        "en": "TTS engine",
        "ru": "Модуль синтеза речи",
        "uk": "Система синтезу мовлення",
        "tr": "TTS motoru",
        "es": "Motor TTS",
        "it": "Motore TTS",
    },
    "Video verarbeiten": {
        "en": "Process video",
        "ru": "Обработать видео",
        "uk": "Обробити відео",
        "tr": "Videoyu işle",
        "es": "Procesar vídeo",
        "it": "Elabora video",
    },
    "Verarbeitung starten": {
        "en": "Start processing",
        "ru": "Начать обработку",
        "uk": "Почати обробку",
        "tr": "İşlemeyi başlat",
        "es": "Iniciar procesamiento",
        "it": "Avvia elaborazione",
    },
    "Abbrechen": {
        "en": "Cancel",
        "ru": "Отмена",
        "uk": "Скасувати",
        "tr": "İptal",
        "es": "Cancelar",
        "it": "Annulla",
    },
    "Status": {
        "en": "Status",
        "ru": "Статус",
        "uk": "Стан",
        "tr": "Durum",
        "es": "Estado",
        "it": "Stato",
    },
    "Ergebnisse herunterladen": {
        "en": "Download results",
        "ru": "Скачать результаты",
        "uk": "Завантажити результати",
        "tr": "Sonuçları indir",
        "es": "Descargar resultados",
        "it": "Scarica i risultati",
    },
    "Vorbereitung": {
        "en": "Preparing",
        "ru": "Подготовка",
        "uk": "Підготовка",
        "tr": "Hazırlık",
        "es": "Preparación",
        "it": "Preparazione",
    },
    "Audio extrahieren": {
        "en": "Extracting audio",
        "ru": "Извлечение аудио",
        "uk": "Вилучення аудіо",
        "tr": "Sesi çıkarma",
        "es": "Extrayendo audio",
        "it": "Estrazione audio",
    },
    "Sprache erkennen": {
        "en": "Recognizing speech",
        "ru": "Распознавание речи",
        "uk": "Розпізнавання мовлення",
        "tr": "Konuşmayı tanıma",
        "es": "Reconociendo voz",
        "it": "Riconoscimento vocale",
    },
    "Transkript optimieren": {
        "en": "Optimizing transcript",
        "ru": "Улучшение транскрипции",
        "uk": "Покращення транскрипції",
        "tr": "Transkripti iyileştirme",
        "es": "Optimizando transcripción",
        "it": "Ottimizzazione della trascrizione",
    },
    "Text übersetzen": {
        "en": "Translating text",
        "ru": "Перевод текста",
        "uk": "Переклад тексту",
        "tr": "Metni çevirme",
        "es": "Traduciendo texto",
        "it": "Traduzione del testo",
    },
    "Stimme erzeugen": {
        "en": "Generating voice",
        "ru": "Создание озвучки",
        "uk": "Створення озвучення",
        "tr": "Ses oluşturma",
        "es": "Generando voz",
        "it": "Generazione della voce",
    },
    "Tonspur synchronisieren": {
        "en": "Synchronizing audio track",
        "ru": "Синхронизация аудиодорожки",
        "uk": "Синхронізація аудіодоріжки",
        "tr": "Ses parçasını eşzamanlama",
        "es": "Sincronizando pista de audio",
        "it": "Sincronizzazione della traccia audio",
    },
    "Video fertigstellen": {
        "en": "Finalizing video",
        "ru": "Завершение видео",
        "uk": "Завершення відео",
        "tr": "Videoyu tamamlama",
        "es": "Finalizando vídeo",
        "it": "Finalizzazione del video",
    },
    "Abgeschlossen": {
        "en": "Completed",
        "ru": "Завершено",
        "uk": "Завершено",
        "tr": "Tamamlandı",
        "es": "Completado",
        "it": "Completato",
    },
    "Fehler": {
        "en": "Error",
        "ru": "Ошибка",
        "uk": "Помилка",
        "tr": "Hata",
        "es": "Error",
        "it": "Errore",
    },
    "Unerwarteter Fehler: {error}": {
        "en": "Unexpected error: {error}",
        "ru": "Непредвиденная ошибка: {error}",
        "uk": "Неочікувана помилка: {error}",
        "tr": "Beklenmeyen hata: {error}",
        "es": "Error inesperado: {error}",
        "it": "Errore imprevisto: {error}",
    },
    "Warnung: {warning}": {
        "en": "Warning: {warning}",
        "ru": "Предупреждение: {warning}",
        "uk": "Попередження: {warning}",
        "tr": "Uyarı: {warning}",
        "es": "Advertencia: {warning}",
        "it": "Avviso: {warning}",
    },
    "Erstellt: {path}": {
        "en": "Created: {path}",
        "ru": "Создано: {path}",
        "uk": "Створено: {path}",
        "tr": "Oluşturuldu: {path}",
        "es": "Creado: {path}",
        "it": "Creato: {path}",
    },
    "Untertitel: {path}": {
        "en": "Subtitles: {path}",
        "ru": "Субтитры: {path}",
        "uk": "Субтитри: {path}",
        "tr": "Altyazılar: {path}",
        "es": "Subtítulos: {path}",
        "it": "Sottotitoli: {path}",
    },
    "Fehlgeschlagen: {path}: {error}": {
        "en": "Failed: {path}: {error}",
        "ru": "Ошибка: {path}: {error}",
        "uk": "Не вдалося: {path}: {error}",
        "tr": "Başarısız: {path}: {error}",
        "es": "Falló: {path}: {error}",
        "it": "Non riuscito: {path}: {error}",
    },
    "Fertig: {name}": {
        "en": "Finished: {name}",
        "ru": "Готово: {name}",
        "uk": "Готово: {name}",
        "tr": "Tamamlandı: {name}",
        "es": "Finalizado: {name}",
        "it": "Completato: {name}",
    },
    "Erfolgreich: {completed} · Fehlgeschlagen: {failed}": {
        "en": "Successful: {completed} · Failed: {failed}",
        "ru": "Успешно: {completed} · Ошибки: {failed}",
        "uk": "Успішно: {completed} · Помилки: {failed}",
        "tr": "Başarılı: {completed} · Başarısız: {failed}",
        "es": "Correctos: {completed} · Fallidos: {failed}",
        "it": "Completati: {completed} · Non riusciti: {failed}",
    },
    "Abgebrochen.": {
        "en": "Cancelled.",
        "ru": "Отменено.",
        "uk": "Скасовано.",
        "tr": "İptal edildi.",
        "es": "Cancelado.",
        "it": "Annullato.",
    },
    "Verarbeitung wurde abgebrochen.": {
        "en": "Processing was cancelled.",
        "ru": "Обработка отменена.",
        "uk": "Обробку скасовано.",
        "tr": "İşleme iptal edildi.",
        "es": "Se canceló el procesamiento.",
        "it": "L'elaborazione è stata annullata.",
    },
    "Abbruch angefordert …": {
        "en": "Cancellation requested …",
        "ru": "Запрошена отмена …",
        "uk": "Надіслано запит на скасування …",
        "tr": "İptal istendi …",
        "es": "Cancelación solicitada …",
        "it": "Annullamento richiesto …",
    },
    "Verarbeitung fehlgeschlagen": {
        "en": "Processing failed",
        "ru": "Ошибка обработки",
        "uk": "Помилка обробки",
        "tr": "İşleme başarısız",
        "es": "Error de procesamiento",
        "it": "Elaborazione non riuscita",
    },
    "Einstellungen prüfen": {
        "en": "Check settings",
        "ru": "Проверьте настройки",
        "uk": "Перевірте налаштування",
        "tr": "Ayarları kontrol edin",
        "es": "Comprobar configuración",
        "it": "Controlla le impostazioni",
    },
    "Bitte einen Sprachcode auswählen oder eingeben.": {
        "en": "Select or enter a language code.",
        "ru": "Выберите или введите код языка.",
        "uk": "Виберіть або введіть код мови.",
        "tr": "Bir dil kodu seçin veya girin.",
        "es": "Selecciona o introduce un código de idioma.",
        "it": "Seleziona o inserisci un codice lingua.",
    },
    "Video direkt hochladen (hat Vorrang)": {
        "en": "Upload video directly (takes priority)",
        "ru": "Загрузить видео напрямую (имеет приоритет)",
        "uk": "Завантажити відео безпосередньо (має пріоритет)",
        "tr": "Videoyu doğrudan yükle (önceliklidir)",
        "es": "Subir vídeo directamente (tiene prioridad)",
        "it": "Carica direttamente il video (ha la priorità)",
    },
    "Alternativ: Pfad in MyDrive": {
        "en": "Alternatively: path in MyDrive",
        "ru": "Или укажите путь в MyDrive",
        "uk": "Або вкажіть шлях у MyDrive",
        "tr": "Alternatif: MyDrive yolu",
        "es": "Alternativa: ruta en MyDrive",
        "it": "In alternativa: percorso in MyDrive",
    },
    "Ergebnisse in MyDrive kopieren": {
        "en": "Copy results to MyDrive",
        "ru": "Копировать результаты в MyDrive",
        "uk": "Копіювати результати в MyDrive",
        "tr": "Sonuçları MyDrive'a kopyala",
        "es": "Copiar resultados a MyDrive",
        "it": "Copia i risultati in MyDrive",
    },
    "Helles Design": {
        "en": "Light theme",
        "ru": "Светлая тема",
        "uk": "Світла тема",
        "tr": "Açık tema",
        "es": "Tema claro",
        "it": "Tema chiaro",
    },
    "Dunkles Design": {
        "en": "Dark theme",
        "ru": "Тёмная тема",
        "uk": "Темна тема",
        "tr": "Koyu tema",
        "es": "Tema oscuro",
        "it": "Tema scuro",
    },
    "Deutsch": {
        "en": "German",
        "ru": "Немецкий",
        "uk": "Німецька",
        "tr": "Almanca",
        "es": "Alemán",
        "it": "Tedesco",
    },
    "Englisch": {
        "en": "English",
        "ru": "Английский",
        "uk": "Англійська",
        "tr": "İngilizce",
        "es": "Inglés",
        "it": "Inglese",
    },
    "Russisch": {
        "en": "Russian",
        "ru": "Русский",
        "uk": "Російська",
        "tr": "Rusça",
        "es": "Ruso",
        "it": "Russo",
    },
    "Ukrainisch": {
        "en": "Ukrainian",
        "ru": "Украинский",
        "uk": "Українська",
        "tr": "Ukraynaca",
        "es": "Ucraniano",
        "it": "Ucraino",
    },
    "Türkisch": {
        "en": "Turkish",
        "ru": "Турецкий",
        "uk": "Турецька",
        "tr": "Türkçe",
        "es": "Turco",
        "it": "Turco",
    },
    "Spanisch": {
        "en": "Spanish",
        "ru": "Испанский",
        "uk": "Іспанська",
        "tr": "İspanyolca",
        "es": "Español",
        "it": "Spagnolo",
    },
    "Italienisch": {
        "en": "Italian",
        "ru": "Итальянский",
        "uk": "Італійська",
        "tr": "İtalyanca",
        "es": "Italiano",
        "it": "Italiano",
    },
}


def _build_catalogs() -> Mapping[str, Mapping[str, str]]:
    catalogs: dict[str, Mapping[str, str]] = {}
    catalogs["de"] = MappingProxyType({source: source for source in _TRANSLATIONS})
    for locale_code in SUPPORTED_UI_LOCALES:
        if locale_code == "de":
            continue
        catalog = {
            source: translations[locale_code]
            for source, translations in _TRANSLATIONS.items()
            if locale_code in translations
        }
        catalogs[locale_code] = MappingProxyType(catalog)
    return MappingProxyType(catalogs)


CATALOGS = _build_catalogs()


def _match_supported_locale(value: str | None) -> str | None:
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    if not candidate:
        return None
    candidate = candidate.split(".", maxsplit=1)[0].split("@", maxsplit=1)[0]
    folded = candidate.casefold().replace("-", "_")
    if folded in {"auto", "c", "posix", "system", "default"}:
        return None
    base = folded.split("_", maxsplit=1)[0]
    base = _LOCALE_NAME_ALIASES.get(base, base)
    return base if base in SUPPORTED_UI_LOCALES else None


def normalize_ui_locale(value: str | None, *, fallback: str = DEFAULT_UI_LOCALE) -> str:
    """Return a supported base locale, falling back to English by default."""

    matched = _match_supported_locale(value)
    if matched:
        return matched
    return _match_supported_locale(fallback) or DEFAULT_UI_LOCALE


def _system_locale_name() -> str | None:
    try:
        locale_name = system_locale.getlocale()[0]
    except (TypeError, ValueError):
        locale_name = None
    if locale_name:
        return locale_name
    try:
        queried = system_locale.setlocale(system_locale.LC_CTYPE)
    except (TypeError, ValueError, OSError):
        return None
    return queried or None


def detect_ui_locale(
    explicit: str | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    os_locale: str | None = None,
) -> str:
    """Detect the UI locale using explicit, environment, OS, then English."""

    environment = os.environ if environ is None else environ
    candidates = (
        explicit,
        environment.get(UI_LANGUAGE_ENV),
        os_locale if os_locale is not None else _system_locale_name(),
    )
    for candidate in candidates:
        matched = _match_supported_locale(candidate)
        if matched:
            return matched
    return DEFAULT_UI_LOCALE


def get_user_config_path(
    *,
    environ: Mapping[str, str] | None = None,
    home: str | Path | None = None,
) -> Path:
    """Return the per-user settings path without creating any directories."""

    environment = os.environ if environ is None else environ
    custom_root = environment.get("LINGUOAI_CONFIG_HOME", "").strip()
    if custom_root:
        return Path(custom_root).expanduser() / _SETTINGS_FILE_NAME

    user_home = Path(home).expanduser() if home is not None else Path.home()
    if sys.platform == "win32":
        app_data = environment.get("APPDATA", "").strip()
        root = Path(app_data).expanduser() if app_data else user_home / "AppData" / "Roaming"
        return root / "LinguoAI" / _SETTINGS_FILE_NAME
    if sys.platform == "darwin":
        return user_home / "Library" / "Application Support" / "LinguoAI" / _SETTINGS_FILE_NAME

    xdg_root = environment.get("XDG_CONFIG_HOME", "").strip()
    root = Path(xdg_root).expanduser() if xdg_root else user_home / ".config"
    return root / "linguoai" / _SETTINGS_FILE_NAME


def _read_settings(path: Path) -> dict[str, Any] | None:
    try:
        if path.stat().st_size > _MAX_SETTINGS_BYTES:
            return None
        raw = path.read_text(encoding="utf-8")
        parsed = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def load_saved_ui_locale(path: str | Path | None = None) -> str | None:
    """Load a valid saved UI locale; malformed or inaccessible files yield None."""

    settings_path = Path(path).expanduser() if path is not None else get_user_config_path()
    settings = _read_settings(settings_path)
    if settings is None:
        return None
    return _match_supported_locale(settings.get("ui_language"))


def save_ui_locale(locale_code: str, path: str | Path | None = None) -> bool:
    """Atomically persist a supported locale and preserve unrelated JSON settings."""

    normalized = _match_supported_locale(locale_code)
    if normalized is None:
        return False

    settings_path = Path(path).expanduser() if path is not None else get_user_config_path()
    temporary_path: Path | None = None
    try:
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings = _read_settings(settings_path) or {}
        settings["version"] = _SETTINGS_VERSION
        settings["ui_language"] = normalized
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=f".{settings_path.name}.",
            suffix=".tmp",
            dir=settings_path.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(settings, temporary, ensure_ascii=False, indent=2, sort_keys=True)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, settings_path)
        temporary_path = None
        return True
    except (OSError, TypeError, ValueError):
        return False
    finally:
        if temporary_path is not None:
            with suppress(OSError):
                temporary_path.unlink(missing_ok=True)


def placeholder_names(template: str) -> frozenset[str]:
    """Return named format fields from a catalog string.

    Invalid brace syntax raises ``ValueError`` so catalog validation can report
    a broken translation before it reaches a user.
    """

    names: set[str] = set()
    for _literal, field_name, _format_spec, _conversion in string.Formatter().parse(template):
        if field_name is not None:
            names.add(field_name)
    return frozenset(names)


def catalog_placeholder_errors(
    catalogs: Mapping[str, Mapping[str, str]] = CATALOGS,
) -> tuple[str, ...]:
    """Return deterministic diagnostics for malformed or mismatched placeholders."""

    errors: list[str] = []
    for locale_code in sorted(catalogs):
        for source, translation in sorted(catalogs[locale_code].items()):
            try:
                source_fields = placeholder_names(source)
            except ValueError as exc:
                errors.append(f"{locale_code}: invalid source {source!r}: {exc}")
                continue
            try:
                translated_fields = placeholder_names(translation)
            except ValueError as exc:
                errors.append(f"{locale_code}: invalid translation for {source!r}: {exc}")
                continue
            if source_fields != translated_fields:
                errors.append(
                    f"{locale_code}: placeholders for {source!r}: "
                    f"{sorted(source_fields)!r} != {sorted(translated_fields)!r}"
                )
    return tuple(errors)


def _render(template: str, params: Mapping[str, Any]) -> str | None:
    if not params:
        return template
    try:
        required = placeholder_names(template)
    except ValueError:
        return None
    if not required.issubset(params):
        return None
    try:
        return template.format_map(params)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return None


@dataclass(frozen=True, slots=True)
class Translator:
    """Immutable locale-bound translator with English and German fallbacks."""

    locale: str = DEFAULT_UI_LOCALE

    def __post_init__(self) -> None:
        object.__setattr__(self, "locale", normalize_ui_locale(self.locale))

    def gettext(self, source: str, **params: Any) -> str:
        primary = CATALOGS[self.locale].get(source)
        if self.locale == "de":
            primary = source
        candidates = (primary, CATALOGS["en"].get(source), source)
        first = next((candidate for candidate in candidates if candidate is not None), source)
        for candidate in candidates:
            if candidate is None:
                continue
            rendered = _render(candidate, params)
            if rendered is not None:
                return rendered
        return first

    __call__ = gettext


# Desktop controls use reversible label translations when switching a live Tk window.
DEFAULT_LANGUAGE = "de"

LANGUAGE_DISPLAY: dict[str, str] = {
    "de": "Deutsch",
    "uk": "Українська",
}

# Auswahlliste der Oberflächensprachen: alle Sprachen, die das Tool vertont.
UI_LANGUAGE_NAMES: dict[str, str] = {
    "de": LANGUAGE_DISPLAY["de"],
    "uk": LANGUAGE_DISPLAY["uk"],
}
for _code, _name in sorted(LANGUAGES.items(), key=lambda item: item[1]):
    UI_LANGUAGE_NAMES.setdefault(_code, _name)

_DISPLAY_TO_CODE = {name: code for code, name in UI_LANGUAGE_NAMES.items()}

# Deutsch → (Ukrainisch, Englisch). Auch ältere englische Sprachpakete sollen
# den neuen Update-Dialog ohne weitere Übersetzungsanfrage anzeigen können.
_UPDATE_LABELS: dict[str, tuple[str, str]] = {
    "Updates": ("Оновлення", "Updates"),
    "Nach Updates suchen": ("Перевірити наявність оновлень", "Check for updates"),
    "Beim Start auf GitHub prüfen": (
        "Перевіряти оновлення на GitHub під час запуску",
        "Check GitHub on startup",
    ),
    "Suche nach Updates …": ("Пошук оновлень…", "Checking for updates…"),
    "LinguoAI {version} ist aktuell.": (
        "Ви використовуєте останню версію LinguoAI {version}.",
        "LinguoAI {version} is up to date.",
    ),
    "Die Update-Prüfung ist gerade nicht möglich.": (
        "Зараз неможливо перевірити наявність оновлень.",
        "Unable to check for updates right now.",
    ),
    "LinguoAI {latest} ist verfügbar. Du verwendest {current}.": (
        "Доступна версія LinguoAI {latest}. Ви використовуєте версію {current}.",
        "LinguoAI {latest} is available. You’re using {current}.",
    ),
    "Update herunterladen und beim nächsten Start aktivieren?": (
        "Завантажити оновлення й активувати його під час наступного запуску?",
        "Download the update and apply it the next time you start LinguoAI?",
    ),
    "Die neue Version auf GitHub öffnen?": (
        "Відкрити нову версію на GitHub?",
        "Open the new release on GitHub?",
    ),
    "Nein überspringt diese Version. Du kannst jederzeit manuell nach Updates suchen.": (
        "Якщо вибрати «Ні», цю версію буде пропущено. Ви можете будь-коли "
        "перевірити наявність оновлень вручну.",
        "Choose No to skip this version. You can check for updates manually at any time.",
    ),
    "Update wird heruntergeladen …": (
        "Завантаження оновлення…",
        "Downloading the update…",
    ),
    "LinguoAI {version} ist bereit. Öffne die App erneut über start.bat.": (
        "LinguoAI {version} готова до запуску. Перезапустіть програму через start.bat.",
        "LinguoAI {version} is ready. Restart the app using start.bat.",
    ),
    "Das Update konnte nicht vorbereitet werden. Deine Version bleibt erhalten.": (
        "Не вдалося підготувати оновлення. Поточну версію збережено.",
        "Couldn’t prepare the update. Your current version is unchanged.",
    ),
    "Download auf GitHub öffnen?": (
        "Відкрити сторінку завантаження на GitHub?",
        "Open the download page on GitHub?",
    ),
    "Update verfügbar": ("Доступне оновлення", "Update available"),
    "Update bereit": ("Оновлення готове", "Update ready"),
    "GitHub konnte nicht geöffnet werden.": (
        "Не вдалося відкрити GitHub.",
        "Couldn’t open GitHub.",
    ),
    "Updates beim Start": ("Оновлення під час запуску", "Updates on startup"),
    "Jetzt prüfen": ("Перевірити зараз", "Check now"),
    "Beim Start prüfen": ("Перевіряти під час запуску", "Check on startup"),
    "Update-Prüfung": ("Перевірка оновлень", "Update check"),
}

_UKRAINIAN: dict[str, str] = {
    **{source: uk for source, (uk, _) in _UPDATE_LABELS.items()},
    "Start": "Старт",
    "Erweitert": "Додатково",
    "Protokoll": "Журнал",
    "01 Video und Ausgabe": "01 Відео та вивід",
    "02 Sprache und Übersetzung": "02 Мова та переклад",
    "03 Erkennung und Stimme": "03 Розпізнавання та голос",
    "BEREIT": "ГОТОВО",
    "LÄUFT": "ПРАЦЮЄ",
    "ABBRUCH": "СКАСУВАННЯ",
    "LOKAL": "ЛОКАЛЬНО",
    "ABGEBROCHEN": "СКАСОВАНО",
    "FEHLER": "ПОМИЛКА",
    "TEILERGEBNIS": "ЧАСТКОВО",
    "FERTIG": "ЗАВЕРШЕНО",
    "Abgebrochen": "Скасовано",
    "Verarbeitung fehlgeschlagen": "Обробка не вдалася",
    "Kein Ergebnis erzeugt": "Результату не створено",
    "Mit Fehlern abgeschlossen": "Завершено з помилками",
    "Erfolgreich abgeschlossen": "Успішно завершено",
    "Der Job wurde abgebrochen. Die Quelldatei blieb unverändert.": (
        "Завдання скасовано. Вихідний файл не змінено."
    ),
    "Der Job konnte nicht abgeschlossen werden. Technische Details stehen im Protokoll.": (
        "Завдання не вдалося завершити. Технічні подробиці є в журналі."
    ),
    "Sprache": "Мова",
    "Helles Design": "Світла тема",
    "Dunkles Design": "Темна тема",
    "Video übersetzen, neu vertonen und Untertitel erzeugen": (
        "Перекласти відео, переозвучити та створити субтитри"
    ),
    "Eingabe": "Вхід",
    "Ausgabe": "Вивід",
    "Quelle": "Джерело",
    "Zielsprache": "Цільова мова",
    "Quellsprache": "Мова джерела",
    "Übersetzungsart": "Спосіб перекладу",
    "Gewählter Modus": "Обраний режим",
    "Video öffnen": "Відкрити відео",
    "Ordner öffnen": "Відкрити теку",
    "Video …": "Відео …",
    "Ordner …": "Тека …",
    "Datei …": "Файл …",
    "Audio …": "Аудіо …",
    "JSON …": "JSON …",
    "ONNX …": "ONNX …",
    "Auswählen …": "Вибрати …",
    "Lädt …": "Завантаження …",
    "Leeren": "Очистити",
    "Kopieren": "Копіювати",
    "Abbrechen": "Скасувати",
    "Verarbeitung starten": "Почати обробку",
    "Video und Ausgabe": "Відео та вивід",
    "Sprache und Übersetzung": "Мова та переклад",
    "Erkennung und Stimme": "Розпізнавання та голос",
    "Fortschritt und Ergebnis": "Прогрес і результат",
    "Online-Dienste und Schlüssel": "Онлайн-сервіси та ключі",
    "Audio und Netzwerk": "Аудіо та мережа",
    "Technisches Protokoll": "Технічний журнал",
    "Systemcheck": "Перевірка системи",
    "Leistung": "Продуктивність",
    "Lokale Stimme und TTS-Engine": "Локальний голос і рушій TTS",
    "Lokales NLLB-Modell": "Локальна модель NLLB",
    "Spracherkennungsmodell": "Модель розпізнавання мовлення",
    "Parakeet-Modellordner": "Тека моделі Parakeet",
    "Parakeet: Quellsprache auswählen, sherpa-onnx-Export lokal laden.": (
        "Parakeet: виберіть мову джерела та завантажте локальний експорт sherpa-onnx."
    ),
    "Modell herunterladen": "Завантажити модель",
    "Neu prüfen": "Перевірити знову",
    "TTS-Engine": "Рушій TTS",
    "Edge-Stimme": "Голос Edge",
    "gTTS-Sprache": "Мова gTTS",
    "Referenzaufnahme der gewünschten Stimme": "Референсний запис бажаного голосу",
    "Piper-Stimmenmodell (.onnx)": "Голосова модель Piper (.onnx)",
    "Modellkonfiguration (.json, optional)": "Конфігурація моделі (.json, необов’язково)",
    "Modell-ID oder lokaler Ordner": "ID моделі або локальна тека",
    "Sprecher-ID (optional)": "ID мовця (необов’язково)",
    "Revision (optional)": "Ревізія (необов’язково)",
    "FLORES-Quelle": "FLORES-джерело",
    "FLORES-Ziel": "FLORES-ціль",
    "DeepL API-Key": "Ключ API DeepL",
    "Gemini API-Key": "Ключ API Gemini",
    "Gemini-Modell": "Модель Gemini",
    "Gemini-Fallback-Modelle (Komma)": "Резервні моделі Gemini (через кому)",
    "DeepL-Key anlegen": "Створити ключ DeepL",
    "Gemini-Key anlegen": "Створити ключ Gemini",
    "Schlüssel anzeigen": "Показати ключі",
    "Bei Ausfall Google Translate nutzen": (
        "У разі збою використовувати Google Translate"
    ),
    "Ich habe die Erlaubnis, diese Stimme zu verwenden.": (
        "Я маю дозвіл використовувати цей голос."
    ),
    "Vorhandene Ausgaben ersetzen": "Замінити наявні результати",
    "Vorhandene SRT nutzen (Video→Text überspringen)": (
        "Використовувати наявні SRT (пропустити відео→текст)"
    ),
    "Transkript optional mit Gemini korrigieren": (
        "За бажанням виправляти транскрипт через Gemini"
    ),
    "Lernzusammenfassung erstellen": "Створити навчальний конспект",
    "Fakten-Lernzusammenfassung als PDF erstellen": ("Створити конспект фактів у PDF"),
    "Mit Grafiken & Animation": "Із графікою та анімацією",
    "Nur Text-Zusammenfassung": "Лише текстовий конспект",
    "Lernhilfe (PDF)": "Конспект (PDF)",
    "Grafik & Animation": "Графіка та анімація",
    "Strg+O: Datei · Strg+Enter: Start · Esc: Abbrechen": (
        "Ctrl+O: файл · Ctrl+Enter: старт · Esc: скасувати"
    ),
    "Mindestabstand zwischen Gemini-Anfragen in Sekunden.": (
        "Мінімальний інтервал між запитами до Gemini в секундах."
    ),
    "Original-Untertitel (SRT, optional)": "Оригінальні субтитри (SRT, необов’язково)",
    "Original-Untertitel auswählen": "Вибрати оригінальні субтитри",
    "Leer lassen für Zielsprache automatisch. Optional z. B. de, en, fr oder es.": (
        "Залиште порожнім для автоматичного вибору цільової мови. Наприклад: de, en, fr або es."
    ),
    "float16 benötigt die explizite Auswahl NVIDIA-GPU (CUDA).": (
        "float16 потребує явного вибору NVIDIA-GPU (CUDA)."
    ),
    "Piper nutzt dein lokales ONNX-Stimmenmodell. Modell, Sprecher-ID und Tempo "
    "stellst du unter „Erweitert“ ein.": (
        "Piper використовує вашу локальну голосову модель ONNX. Модель, ID мовця та "
        "темп налаштовуються в розділі «Додатково»."
    ),
    "Chatterbox übernimmt die Stimme aus deiner Referenzaufnahme. Aufnahme und "
    "Einwilligung stellst du unter „Erweitert“ ein.": (
        "Chatterbox переймає голос із вашого референсного запису. Запис і згоду "
        "налаштовуєте в розділі «Додатково»."
    ),
    "Automatisch nutzt CUDA, wenn die lokale Engine und deine Installation es "
    "unterstützen; Edge TTS rechnet im Onlinedienst.": (
        "Автоматично використовує CUDA, якщо локальний рушій і ваша інсталяція це "
        "підтримують; Edge TTS працює онлайн."
    ),
    "Edge TTS benötigt kein lokales Stimmenmodell. Die Stimme wählst du im Tab "
    "„Start“; die Textabschnitte werden online vertont.": (
        "Edge TTS не потребує локальної голосової моделі. Голос обирається на вкладці "
        "«Старт»; текст озвучується онлайн."
    ),
    "gTTS nutzt Google Translate Text-to-Speech online. Es gibt keine einzelnen "
    "Stimmen wie bei Edge; im Start-Tab kann optional ein Sprachcode eingetragen "
    "werden.": (
        "gTTS використовує Google Translate Text-to-Speech онлайн. Окремих голосів, "
        "як в Edge, немає; на вкладці «Старт» можна вказати код мови."
    ),
    "Ohne eigenen JSON-Pfad wird <modell>.onnx.json verwendet. Ein kleinerer "
    "Längenfaktor spricht schneller.": (
        "Без власного шляху JSON використовується <модель>.onnx.json. Менший "
        "коефіцієнт довжини означає швидше мовлення."
    ),
    "Empfohlen: 6 bis 10 Sekunden saubere Sprache ohne Musik oder Hall. Chatterbox "
    "versieht erzeugtes Audio mit einem nicht hörbaren PerTh-Wasserzeichen. Nutze "
    "nur Stimmen mit ausdrücklicher Erlaubnis.": (
        "Рекомендовано: 6–10 секунд чистого мовлення без музики та відлуння. "
        "Chatterbox додає нечутний водяний знак PerTh. Використовуйте лише голоси "
        "з явним дозволом."
    ),
    "Niedrige NLLB-Batches sparen Speicher. Bei CPU-Betrieb sind Whisper small, "
    "int8 und ein NLLB-Batch von 2 bis 4 ein guter Start.": (
        "Малі пакети NLLB економлять пам’ять. Для CPU гарний старт — Whisper small, "
        "int8 і пакет NLLB 2–4."
    ),
    "Bereit für ein Video": "Готово до відео",
    "Noch nicht gestartet": "Ще не запущено",
    "Vorbereitung": "Підготовка",
    "Abbruch": "Скасування",
    "Abbruch wird sicher ausgeführt …": "Скасування виконується безпечно …",
    "Der erste Modellstart kann einige Minuten dauern.": (
        "Перший запуск моделі може тривати кілька хвилин."
    ),
    "Die Pipeline wurde beendet, hat aber kein Video erzeugt.": (
        "Обробку завершено, але відео не створено."
    ),
    "Download fehlgeschlagen": "Не вдалося завантажити",
    "Download wird vorbereitet …": "Підготовка завантаження …",
    "Ein laufender Modell- oder Netzwerkaufruf darf noch zurückkehren.": (
        "Поточний виклик моделі або мережі ще може завершитися."
    ),
    "Modell vollständig geladen ✓": "Модель повністю завантажена ✓",
    "Pipeline und Modelle werden vorbereitet …": "Підготовка обробки та моделей …",
    "Protokoll in die Zwischenablage kopiert": "Журнал скопійовано в буфер обміну",
    "Verarbeitung läuft. Details stehen im Protokoll.": ("Обробка триває. Подробиці в журналі."),
    "System wird geprüft …": "Система перевіряється …",
    "Sprachpaket wird vorbereitet …": "Готується мовний пакет …",
    "Nach dem Lauf erscheinen hier die Ergebnisse.": ("Після запуску тут з’являться результати."),
}


def _extra_ukrainian_entry() -> dict[str, str]:
    key = (
        "Parakeet: Quellsprache auswählen, sherpa-onnx-Export lokal laden. "
        "CPU, standardmäßig 4 Threads. Whisper-Modell/Hardware gelten nur für Whisper."
    )
    return {
        key: "Parakeet: виберіть мову джерела та завантажте sherpa-onnx локально. "
        "CPU, типово 4 потоки. Налаштування Whisper стосуються лише Whisper."
    }


def normalize(text: str) -> str:
    """Vergleichsform eines GUI-Textes: alle Whitespace-Folgen zu einem Leerzeichen."""
    return " ".join(str(text).split())


_DESKTOP_SOURCE_KEYS: frozenset[str] = frozenset(
    normalize(k) for k in ({**_UKRAINIAN, **_extra_ukrainian_entry()})
)

_tables: dict[str, dict[str, str]] = {}
_reverse: dict[str, str] = {en: source for source, (_, en) in _UPDATE_LABELS.items()}
_current_language = DEFAULT_LANGUAGE


def _register_table(code: str, mapping: Mapping[str, str]) -> None:
    table = {
        normalize(german): translated
        for german, translated in mapping.items()
        if normalize(german) and translated
    }
    # Automatisch übersetzte Feldnamen dürfen den Update-Dialog nicht unterbrechen.
    for source in _UPDATE_LABELS.keys() & table.keys():
        if catalog_placeholder_errors({code: {source: table[source]}}):
            del table[source]
    _tables[code] = table
    for german, translated in table.items():
        norm_translated = normalize(translated)
        # Deutsche Quellbegriffe nie durch gleichlautende Fremdwörter überschreiben.
        if norm_translated not in _DESKTOP_SOURCE_KEYS:
            _reverse.setdefault(norm_translated, german)


_register_table("uk", {**_UKRAINIAN, **_extra_ukrainian_entry()})
for _desktop_code, _desktop_map in build_desktop_tables().items():
    _register_table(_desktop_code, _desktop_map)


def resolve_desktop_ui_language(
    explicit: str | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    os_locale: str | None = None,
) -> str:
    """Ermittelt die UI-Sprache für die Desktop-App inkl. aller 38+ Desktop-Sprachen."""
    environment = os.environ if environ is None else environ
    candidates = (
        explicit,
        environment.get(UI_LANGUAGE_ENV),
        os_locale if os_locale is not None else _system_locale_name(),
    )
    for raw in candidates:
        if not raw or not isinstance(raw, str):
            continue
        cleaned = raw.strip()
        if not cleaned or cleaned.casefold() in {"auto", "c", "posix"}:
            continue
        # Exakte oder gebietsbereinigte Prüfung gegen alle Desktop-Sprachcodes.
        hyphenated = cleaned.split(".", 1)[0].split("@", 1)[0].replace("_", "-")
        for cand in (hyphenated, hyphenated.split("-", 1)[0].lower()):
            if cand in UI_LANGUAGE_NAMES:
                return cand
        alias = _LOCALE_NAME_ALIASES.get(cleaned.lower())
        if alias and alias in UI_LANGUAGE_NAMES:
            return alias
        matched = _match_supported_locale(cleaned)
        if matched:
            return matched
    return DEFAULT_UI_LOCALE


def desktop_supported_builtin_locales() -> tuple[str, ...]:
    """Alle ohne Internet sofort verfügbaren Desktop-Oberflächensprachen."""
    return ("de", "uk", *DESKTOP_LOCALES)


def language_code(display: str | None) -> str:
    """Wandelt den angezeigten Sprachnamen in einen Sprachcode um."""
    return _DISPLAY_TO_CODE.get((display or "").strip(), DEFAULT_LANGUAGE)


def display_name(code: str) -> str:
    return UI_LANGUAGE_NAMES.get(code, UI_LANGUAGE_NAMES[DEFAULT_LANGUAGE])


def cache_file(code: str) -> Path:
    """Ort der zwischengespeicherten Oberflächentexte einer Sprache."""
    return Path.home() / ".linguoai" / f"ui-{code}.json"


def _match_case(source: str, translated: str) -> str:
    """Einzelwörter kommen maschinell oft klein zurück; Beschriftungen bleiben groß."""
    if not source or not translated:
        return translated
    if source[:1].isupper() and translated[:1].islower():
        return translated[:1].upper() + translated[1:]
    return translated


_GTX_ENDPOINT = "https://translate.googleapis.com/translate_a/single"
_GTX_BATCH_SIZE = 30


def _gtx_request(text: str, target: str, timeout: float = 25.0) -> str:
    """Eine Anfrage an den öffentlichen Google-Übersetzer-Endpunkt."""
    import urllib.parse
    import urllib.request

    query = urllib.parse.urlencode(
        {"client": "gtx", "sl": "de", "tl": target, "dt": "t", "q": text}
    )
    request = urllib.request.Request(f"{_GTX_ENDPOINT}?{query}", headers={"User-Agent": "LinguoAI"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return "".join(part[0] for part in payload[0] if part and part[0])


def _google_translations(code: str, texts: Sequence[str]) -> dict[str, str]:
    """Übersetzt Oberflächentexte über den öffentlichen Google-Endpunkt."""
    import time

    result: dict[str, str] = {}
    for start in range(0, len(texts), _GTX_BATCH_SIZE):
        chunk = list(texts[start : start + _GTX_BATCH_SIZE])
        translated = ""
        try:
            translated = _gtx_request("\n".join(chunk), code)
        except Exception:
            translated = ""
        lines = [line.strip() for line in translated.split("\n")] if translated else []
        if len(lines) == len(chunk):
            result.update(zip(chunk, lines, strict=True))
            for key in chunk:
                result[key] = _match_case(key, result[key])
        else:
            for text in chunk:
                try:
                    single = _gtx_request(text, code)
                except Exception:
                    continue
                if single.strip():
                    result[text] = _match_case(text, single.strip())
        time.sleep(0.25)
    return result


def ensure_language(
    code: str,
    *,
    translator: Callable[[str, Sequence[str]], Mapping[str, str]] | None = None,
    cache_path: Path | None = None,
) -> bool:
    """Stellt die Texttabelle einer Sprache bereit (statisch, Cache oder online)."""
    if code == DEFAULT_LANGUAGE or code in _tables:
        return True
    target = cache_path or cache_file(code)
    try:
        cached = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cached = None
    if isinstance(cached, dict) and cached:
        _register_table(code, {str(key): str(value) for key, value in cached.items()})
        return True
    build = translator or _google_translations
    try:
        built = dict(build(code, list(_UKRAINIAN)))
    except Exception:
        return False
    built = {key: value for key, value in built.items() if value}
    if not built:
        return False
    _register_table(code, built)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(built, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except (OSError, TypeError, ValueError):
        pass
    return True


def language_ready(code: str) -> bool:
    """Ist die Texttabelle dieser Sprache schon geladen?"""
    return code == DEFAULT_LANGUAGE or code in _tables


def set_language(code: str) -> str:
    """Setzt die aktive Oberflächensprache und gibt den gültigen Code zurück."""
    global _current_language
    _current_language = code if code in UI_LANGUAGE_NAMES else DEFAULT_LANGUAGE
    return _current_language


def current_language() -> str:
    return _current_language


def switch_text(text: str, language: str) -> str:
    """Übersetzt einen bekannten Text in die Zielsprache; Unbekanntes bleibt."""
    key = normalize(text)
    if not key:
        return text
    if language == DEFAULT_LANGUAGE:
        if key in _DESKTOP_SOURCE_KEYS:
            return key
        return _reverse.get(key, text)
    if language == "en" and key in _UPDATE_LABELS:
        return _UPDATE_LABELS[key][1]
    return _tables.get(language, {}).get(key, text)


def translate(text: str) -> str:
    """Übersetzt in die aktive Oberflächensprache."""
    return switch_text(text, _current_language)


def has_translation(text: str) -> bool:
    key = normalize(text)
    return key in _tables.get("uk", {}) or key in _reverse
