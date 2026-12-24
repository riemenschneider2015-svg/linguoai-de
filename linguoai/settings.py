"""Kleine, dauerhaft gemerkte Benutzereinstellungen der Desktop-App."""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any

_STORED_FIELDS = {
    "check_updates_on_start",
    "fallback_to_google",
    "skipped_update",
    "asr_engine",
    "parakeet_model_directory",
    "parakeet_profile",
    "source_language",
    "study_summary",
    "study_summary_mode",
    "target_language",
    "translation_service",
    "ui_language",
}


def settings_path() -> Path:
    """Ort der Einstellungsdatei neben den heruntergeladenen Modellen."""
    return Path.home() / ".linguoai" / "settings.json"


def load_settings(path: Path | None = None) -> dict[str, Any]:
    """Liest gemerkte Einstellungen; fehlende oder kaputte Dateien ergeben ``{}``."""
    target = Path(path) if path is not None else settings_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: value for key, value in data.items() if key in _STORED_FIELDS}


def save_settings(values: Mapping[str, Any], path: Path | None = None) -> None:
    """Schreibt die Einstellungen atomar; ein Fehler darf die App nie stoppen."""
    target = Path(path) if path is not None else settings_path()
    temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex[:8]}.partial")
    try:
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        stored = {key: value for key, value in values.items() if key in _STORED_FIELDS}
        payload = json.dumps(stored, indent=2, sort_keys=True) + "\n"
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(temporary, target)
    except (OSError, TypeError, ValueError):
        with suppress(OSError):
            temporary.unlink(missing_ok=True)
