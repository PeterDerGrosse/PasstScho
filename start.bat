@echo off
rem Startet PasstScho (Oberfläche) aus der virtuellen Umgebung.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Virtuelle Umgebung fehlt. Bitte zuerst ausfuehren:
    echo   python -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)
set PYTHONPATH=%~dp0src
".venv\Scripts\pythonw.exe" -m werkzeugkontur
