"""LinguoAI: Video-Dubbing mit klar getrennten, testbaren Komponenten."""

import os
from pathlib import Path

from .config import AppConfig
from .domain import BatchResult, JobResult, Segment


def _load_project_environment(project: Path | None = None) -> None:
    project = project or Path(__file__).resolve().parents[1]
    if not (project / "pyproject.toml").is_file():
        return
    try:
        lines = (project / ".env").read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return
    for line in lines:
        key, separator, value = line.partition("=")
        key = key.strip()
        if separator and key in {
            "GOOGLE_API_KEY",
            "GEMINI_API_KEY",
            "DEEPL_API_KEY",
            "LINGUOAI_GEMINI_MODEL",
            "LINGUOAI_GEMINI_FALLBACK_MODELS",
        }:
            value = value.strip()
            if value[:1] in {"'", '"'} and value[-1:] == value[:1]:
                value = value[1:-1]
            if value or key == "LINGUOAI_GEMINI_FALLBACK_MODELS":
                os.environ.setdefault(key, value)


_load_project_environment()

__all__ = ["AppConfig", "BatchResult", "JobResult", "Segment"]
__version__ = "2.4.0"
