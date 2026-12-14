@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    set "PATH=%CD%\.venv\Scripts;%PATH%"
    start "" ".venv\Scripts\pythonw.exe" -I "linguoai\desktop_launcher.py"
    exit /b
)
echo Bitte zuerst die virtuelle Umgebung wie in README.md beschrieben einrichten.
pause
exit /b 1
