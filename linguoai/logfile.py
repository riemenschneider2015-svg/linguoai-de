"""Dauerhaftes Sitzungsprotokoll, das während eines Laufs live mitgelesen werden kann."""

from __future__ import annotations

import os
import threading
from datetime import datetime
from pathlib import Path

from .runtime import redact_secrets

MAXIMUM_LOG_BYTES = 5 * 1024 * 1024


def log_directory() -> Path:
    """Ordner für Protokolldateien neben Modellen und Einstellungen."""
    return Path.home() / ".linguoai" / "logs"


def log_file() -> Path:
    return log_directory() / "linguoai.log"


class SessionLog:
    """Schreibt Zeitstempel-Zeilen in eine Datei; ein Schreibfehler bleibt folgenlos."""

    def __init__(self, path: Path | None = None, *, title: str = "") -> None:
        self.path = Path(path) if path is not None else log_file()
        self._lock = threading.Lock()
        if title:
            self.write(f"=== {title} ===")

    def write(self, message: str, level: str = "INFO") -> None:
        label = (level or "INFO")[:9].ljust(9)
        safe = redact_secrets(
            message.rstrip(),
            *(
                os.environ.get(key, "")
                for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "DEEPL_API_KEY")
            ),
        )
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} [{label}] {safe}\n"
        try:
            with self._lock:
                self._rotate()
                self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                with os.fdopen(descriptor, "a", encoding="utf-8", newline="\n") as handle:
                    handle.write(line)
                    handle.flush()
        except OSError:
            return

    def _rotate(self) -> None:
        try:
            if self.path.exists() and self.path.stat().st_size > MAXIMUM_LOG_BYTES:
                self.path.replace(self.path.with_name(f"{self.path.name}.1"))
        except OSError:
            return
