"""Stabile LinguoAI-Releases von GitHub abrufen und das Desktop-Wheel prüfen."""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.request
from dataclasses import dataclass
from http.client import HTTPException
from urllib.parse import urlsplit

_REPO = "riemenschneider2015-svg/linguoai-de"
_LATEST = f"https://api.github.com/repos/{_REPO}/releases/latest"
_RELEASES = f"https://github.com/{_REPO}/releases"
_MAX_WHEEL = 16 * 1024 * 1024


class UpdateError(Exception):
    """Der Abruf ist fehlgeschlagen oder das Update konnte nicht geprüft werden."""


def version_key(version: str) -> tuple[int, int, int]:
    """Nur stabile Versionen der Form X.Y.Z zulassen und numerisch vergleichen."""
    parts = version.split(".") if isinstance(version, str) else []
    if len(parts) != 3 or not all(re.fullmatch("0|[1-9][0-9]{0,8}", part) for part in parts):
        raise ValueError("Ungültige Versionsnummer.")
    major, minor, patch = parts
    return int(major), int(minor), int(patch)


@dataclass(frozen=True)
class Release:
    version: str
    sha256: str
    size: int

    def __post_init__(self) -> None:
        version_key(self.version)
        if not isinstance(self.sha256, str) or not re.fullmatch("[a-f0-9]{64}", self.sha256):
            raise ValueError("Ungültige SHA-256-Prüfsumme.")
        if type(self.size) is not int or not 1 <= self.size <= _MAX_WHEEL:
            raise ValueError("Ungültige Paketgröße.")

    @property
    def filename(self) -> str:
        return f"linguoai-{self.version}-py3-none-any.whl"

    @property
    def page_url(self) -> str:
        return f"{_RELEASES}/tag/v{self.version}"

    @property
    def download_url(self) -> str:
        return f"{_RELEASES}/download/v{self.version}/{self.filename}"


class _ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Nur der Wheel-Download benötigt einen Sprung zu GitHubs Dateiserver.
        target = urlsplit(newurl)
        if (
            not req.full_url.startswith(f"{_RELEASES}/download/")
            or target.scheme != "https"
            or target.netloc != "release-assets.githubusercontent.com"
        ):
            raise UpdateError("Unerwartete Weiterleitung beim Update.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _read(url: str, *, limit: int, timeout: int) -> bytes:
    opener = urllib.request.build_opener(_ReleaseRedirect())
    for attempt in range(3):
        request = urllib.request.Request(url, headers={"User-Agent": "LinguoAI-Desktop"})
        try:
            with opener.open(request, timeout=timeout) as response:
                if response.status != 200:
                    raise UpdateError("Unvollständige Antwort von GitHub.")
                data = response.read(limit + 1)
            break
        except (OSError, HTTPException, ValueError) as exc:
            # WinError 10054 tritt teils schon beim Verbindungsaufbau auf.
            if attempt == 2 or not isinstance(getattr(exc, "reason", exc), ConnectionResetError):
                raise UpdateError("GitHub konnte nicht erreicht werden.") from None
            time.sleep(0.25 * (attempt + 1))
    if len(data) > limit:
        raise UpdateError("Die Antwort von GitHub ist zu groß.")
    return data


def latest_release() -> Release:
    """Nur Metadaten abrufen. Das Wheel wird erst nach Zustimmung geladen."""
    raw = _read(_LATEST, limit=512 * 1024, timeout=6)
    try:
        data = json.loads(raw)
        if (
            not isinstance(data, dict)
            or data.get("draft") is not False
            or data.get("prerelease") is not False
            or not isinstance(data.get("published_at"), str)
            or not data["published_at"].strip()
            or not isinstance(data.get("assets"), list)
            or not data["tag_name"].startswith("v")
        ):
            raise ValueError
        version = data["tag_name"][1:]
        name = f"linguoai-{version}-py3-none-any.whl"
        (asset,) = [a for a in data["assets"] if a["name"] == name]
        algorithm, digest = asset["digest"].split(":", 1)
        release = Release(version, digest, asset["size"])
        if (
            algorithm != "sha256"
            or asset["state"] != "uploaded"
            or asset["browser_download_url"] != release.download_url
        ):
            raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
        raise UpdateError("GitHub liefert kein gültiges stabiles Desktop-Paket.") from None
    return release


def download_wheel(release: Release) -> bytes:
    """Die angezeigte Version laden, auch wenn inzwischen eine weitere erschienen ist."""
    data = _read(release.download_url, limit=release.size, timeout=20)
    if len(data) != release.size or hashlib.sha256(data).hexdigest() != release.sha256:
        raise UpdateError("Größe oder SHA-256-Prüfsumme des Downloads stimmt nicht.")
    return data
