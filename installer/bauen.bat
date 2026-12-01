@echo off
rem Baut die Installationsdatei dist\PasstScho-Setup-<Version>.exe
rem Voraussetzung: Python 3.12 (py-Launcher) und Inno Setup 6 (winget install JRSoftware.InnoSetup)
setlocal
cd /d "%~dp0.."

if not exist ".venv_build\Scripts\python.exe" (
    echo Lege Build-Umgebung .venv_build an ...
    py -3.12 -m venv .venv_build || goto :fehler
)
".venv_build\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv_build\Scripts\python.exe" -m pip install -r installer\requirements-build.txt || goto :fehler

rem Sprachen (Block 125): Fehler in den Texttabellen (unlesbar, verwaist, Platzhalter, Mehrzahl) brechen ab,
rem offene Uebersetzungen geben nur eine Warnung. Regeln: docs\sprachen\pflege.md
".venv_build\Scripts\python.exe" werkzeug\sprachabgleich.py --kurz
if errorlevel 2 goto :fehler
if errorlevel 1 (
    echo.
    echo ****************************************************************
    echo WARNUNG: Uebersetzungen offen, siehe oben. Diese Texte erscheinen
    echo deutsch. Vor einem Release erst den Uebersetzungslauf machen.
    echo ****************************************************************
    echo.
)

rem Bildschirmfotos der Hilfe (Block 133) je Sprache und Farbmodus, ohne sichtbare Fenster (offscreen);
rem die Spec legt sie nach werkzeugkontur\hilfe\screenshots ins Paket
rem Fertige Bilder (Peter, 01.12.2026): Die Fotos dafuer (Abisolierzange, Knipex) sind privat. Mit Fotos werden die
rem Bilder neu erzeugt und nach installer\hilfe_bilder gespiegelt (dort versioniert); ohne Fotos, etwa im
rem oeffentlichen Repository, nimmt der Bau die fertigen Bilder aus installer\hilfe_bilder.
if exist "build\hilfe_bilder" rmdir /s /q "build\hilfe_bilder"
set "PYTHONPATH=%CD%\src"
if exist "Beispielbild\Abisolierzange.JPG" if exist "Beispielbild\KnipexSeitenschneider.JPG" goto :bilder_erzeugen
if not exist "installer\hilfe_bilder" (
    echo Fotos fuer die Hilfebilder fehlen und installer\hilfe_bilder gibt es nicht.
    goto :fehler
)
echo Fotos fehlen: nehme die fertigen Hilfebilder aus installer\hilfe_bilder
robocopy "installer\hilfe_bilder" "build\hilfe_bilder" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :fehler
goto :bilder_fertig
:bilder_erzeugen
".venv_build\Scripts\python.exe" -m werkzeugkontur.hilfe_bilder --ziel build\hilfe_bilder --zeit 180 || goto :fehler
robocopy "build\hilfe_bilder" "installer\hilfe_bilder" /MIR /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto :fehler
:bilder_fertig
rem Lizenzen (Block 138): Liste aus den installierten Paketen und Ordner lizenzen\ mit den Lizenztexten
".venv_build\Scripts\python.exe" -m werkzeugkontur.lizenzen --ziel build\lizenzen || goto :fehler
set "PYTHONPATH="

".venv_build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --distpath dist --workpath build installer\werkzeugkontur.spec || goto :fehler

set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
    echo Inno Setup 6 nicht gefunden. Installieren mit: winget install JRSoftware.InnoSetup
    goto :fehler
)
"%ISCC%" installer\werkzeugkontur.iss || goto :fehler
echo.
echo Fertig: dist\PasstScho-Setup-*.exe
exit /b 0

:fehler
echo Abbruch mit Fehler.
exit /b 1
