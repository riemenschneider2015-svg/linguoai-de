"""Erstellt das grafische Windows-Setup LinguoAI-Setup-<version>.exe."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website" if (ROOT / "website").is_dir() else ROOT
DOWNLOADS = WEBSITE / "downloads"
SOURCE = ROOT / "installer" / "LinguoAISetup.cs"
ICON = ROOT / "linguoai.ico"


def project_version() -> str:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"\s*$', pyproject, flags=re.MULTILINE)
    if not match:
        raise RuntimeError("Projektversion in pyproject.toml nicht gefunden.")
    return match.group(1)


def find_csc() -> Path:
    candidates = [
        Path(os.environ.get("WINDIR", r"C:\Windows"))
        / "Microsoft.NET"
        / "Framework64"
        / "v4.0.30319"
        / "csc.exe",
        Path(os.environ.get("WINDIR", r"C:\Windows"))
        / "Microsoft.NET"
        / "Framework"
        / "v4.0.30319"
        / "csc.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError(".NET Framework csc.exe (v4.0.30319) nicht gefunden.")


def build_setup(output: Path | None = None) -> Path:
    version = project_version()
    csc = find_csc()
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    target = output or (DOWNLOADS / f"LinguoAI-Setup-{version}.exe")

    source_text = SOURCE.read_text(encoding="utf-8").replace("@VERSION@", version)
    assembly_info = f"""using System.Reflection;

[assembly: AssemblyTitle("LinguoAI {version} Profi-Setup")]
[assembly: AssemblyProduct("LinguoAI")]
[assembly: AssemblyDescription("Vollautomatisches Setup für LinguoAI Desktop")]
[assembly: AssemblyCompany("LinguoAI")]
[assembly: AssemblyVersion("{version}.0")]
[assembly: AssemblyFileVersion("{version}.0")]
"""

    with tempfile.TemporaryDirectory(prefix="linguoai-setup-build-") as temporary:
        work = Path(temporary)
        cs_file = work / "LinguoAISetup.cs"
        info_file = work / "AssemblyInfo.cs"
        staged = work / target.name
        cs_file.write_text(source_text, encoding="utf-8-sig")
        info_file.write_text(assembly_info, encoding="utf-8-sig")

        command = [
            str(csc),
            "/nologo",
            "/utf8output",
            "/codepage:65001",
            "/target:winexe",
            "/optimize+",
            "/warnaserror",
            f"/out:{staged}",
            "/r:System.dll",
            "/r:System.Drawing.dll",
            "/r:System.Windows.Forms.dll",
            "/r:System.IO.Compression.dll",
            "/r:System.IO.Compression.FileSystem.dll",
        ]
        if ICON.is_file():
            command.append(f"/win32icon:{ICON}")
        command.extend([str(cs_file), str(info_file)])

        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError(
                f"Setup-Kompilierung fehlgeschlagen:\n{result.stdout}\n{result.stderr}"
            )
        staged.replace(target)

    print(f"Setup EXE: {target}")
    return target


if __name__ == "__main__":
    build_setup()
