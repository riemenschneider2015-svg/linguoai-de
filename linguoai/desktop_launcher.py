"""Startet das bestätigte Desktop-Update oder die unveränderte ZIP-Version.

start.bat ruft diese Datei direkt mit Python -I auf. Bis zur Prüfung des
gewählten Pakets darf daher kein Modul aus LinguoAI importiert werden.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path


def update_dir(project: Path) -> Path:
    return project / ".venv" / "linguoai-updates"


def active_wheel(project: Path) -> tuple[Path, str] | None:
    directory = update_dir(project)
    try:
        with (directory / "active.json").open("rb") as handle:
            record = json.loads(handle.read(1024))
        version, digest = record["version"], record["sha256"]
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            return None
        if not re.fullmatch(r"[0-9]{1,9}\.[0-9]{1,9}\.[0-9]{1,9}", version):
            return None
        source = (project / "pyproject.toml").read_text(encoding="utf-8")
        base = re.search(r'^version\s*=\s*"([0-9.]+)"', source, re.MULTILINE)
        if not base or tuple(map(int, version.split("."))) <= tuple(map(int, base[1].split("."))):
            return None
        wheel = directory / f"{digest}.whl"
        if wheel.stat().st_size > 16 * 1024**2:
            return None
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
            return None
        return wheel, version
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return None


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    original = "--original" in sys.argv
    selected = None if original else active_wheel(project)
    sys.path.insert(0, str(selected[0] if selected else project))
    try:
        import linguoai

        if selected:
            if linguoai.__version__ != selected[1]:
                raise ImportError("Die Paketversion stimmt nicht mit der Freigabe überein.")
            linguoai._load_project_environment(project)
        from linguoai.gui import run_gui

        run_gui(update_root=project)
    except Exception:
        if not selected:
            raise
        # Bei Inkompatibilität mit der vorhandenen Python-Umgebung den
        # ursprünglichen Stand in einem frischen Interpreter öffnen.
        subprocess.run([sys.executable, "-I", __file__, "--original"], check=True)


if __name__ == "__main__":
    main()
