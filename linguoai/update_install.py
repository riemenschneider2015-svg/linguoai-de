"""Ein bestätigtes Update für den nächsten Start über start.bat bereitstellen."""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tempfile
import zipfile
from email.parser import BytesParser
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet

from . import __version__
from .desktop_launcher import active_wheel, update_dir
from .update_client import Release, UpdateError, download_wheel, version_key


def _check_package(data: bytes, release: Release) -> None:
    if len(data) != release.size or hashlib.sha256(data).hexdigest() != release.sha256:
        raise UpdateError("Das Paket entspricht nicht der bestätigten Version.")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 64 * 1024**2:
            raise UpdateError("Das Paket ist zu groß.")
        metadata = BytesParser().parsebytes(
            archive.read(f"linguoai-{release.version}.dist-info/METADATA")
        )
        if metadata["Name"] != "linguoai" or metadata["Version"] != release.version:
            raise UpdateError("Falsches Paket.")
        for module in ("__init__", "gui", "desktop_launcher"):
            archive.getinfo(f"linguoai/{module}.py")
        if archive.testzip() is not None:
            raise UpdateError("Beschädigtes Paket.")
    python = ".".join(map(str, sys.version_info[:3]))
    if python not in SpecifierSet(metadata.get("Requires-Python", "")):
        raise UpdateError("Das Update benötigt eine andere Python-Version.")
    for spec in metadata.get_all("Requires-Dist", []):
        dependency = Requirement(spec)
        if dependency.marker and not dependency.marker.evaluate({"extra": ""}):
            continue
        if version(dependency.name) not in dependency.specifier:
            raise UpdateError("Eine Abhängigkeit muss zuerst aktualisiert werden.")


def prepare_update(project: Path, release: Release) -> None:
    """Unverändertes Wheel ablegen. Erst der atomare Zeigerwechsel aktiviert es."""
    if version_key(release.version) <= version_key(__version__):
        raise UpdateError("Kein neueres Update.")
    try:
        data = download_wheel(release)
        _check_package(data, release)
        directory = update_dir(project)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            wheel = Path(tmp) / "download.whl"
            wheel.write_bytes(data)
            marker = Path(tmp) / "active.json"
            marker.write_text(
                json.dumps({"version": release.version, "sha256": release.sha256}),
                encoding="utf-8",
            )
            previous = active_wheel(project)
            if previous and version_key(previous[1]) > version_key(release.version):
                raise UpdateError("Es liegt bereits eine neuere Version vor.")
            os.replace(wheel, directory / f"{release.sha256}.whl")
            os.replace(marker, directory / marker.name)
    except (OSError, KeyError, ValueError, PackageNotFoundError, zipfile.BadZipFile) as exc:
        raise UpdateError("Das Update konnte nicht vorbereitet werden.") from exc
