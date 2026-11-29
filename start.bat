@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" -m linguoai
    exit /b
)
echo Bitte zuerst die virtuelle Umgebung wie in README.md beschrieben einrichten.
pause
exit /b 1
