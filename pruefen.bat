@echo off
rem Prueft die Beispielbilder und schreibt Overlays und Bericht nach pruefung\ (Argumente siehe pruefung.py).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Virtuelle Umgebung fehlt. Bitte zuerst ausfuehren:
    echo   python -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
    exit /b 1
)
set PYTHONPATH=%~dp0src
".venv\Scripts\python.exe" -m werkzeugkontur.pruefung %*
