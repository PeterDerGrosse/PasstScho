# SPDX-License-Identifier: GPL-3.0-or-later
"""Name, Symbol und Einstellungsort des Programms (Block 119).

Das Programm heißt PasstScho; das Python-Paket heißt weiter `werkzeugkontur`, ebenso alles, was in Nutzerdaten
steht (Hauptordner, Sicherungen, Kennungen in Dateien).

Einstellungen: Bis Block 118 lag `einstellungen.json` unter `%LOCALAPPDATA%\\<Programmname>\\werkzeugkontur`,
und Qt nahm als Programmnamen den Namen der exe: `pythonw` über start.bat, `python` aus der Konsole,
`Werkzeugkontur` als installierte exe. Jetzt gibt es einen festen Ort `%LOCALAPPDATA%\\PasstScho` für start.bat
und exe. Fehlt die Datei dort, übernimmt `einstellungen_uebernehmen` beim Start die jüngste alte Datei als Kopie.
"""

from __future__ import annotations

import json
import logging
import shutil
import sys
from pathlib import Path

NAME = "PasstScho"
BILDER = Path(__file__).with_name("bilder")
SYMBOL = BILDER / "passtscho.ico"
EINSTELLUNGEN = "einstellungen.json"
ENTWICKLUNG = f"{NAME}.Entwicklung"         # AppUserModelID über start.bat, getrennt von der exe
ALTER_UNTERORDNER = "werkzeugkontur"        # bisher: %LOCALAPPDATA%\<exe-Name>\werkzeugkontur\einstellungen.json

log = logging.getLogger("werkzeugkontur")


def titel() -> str:
    """Name mit Version, z. B. „PasstScho 0.8.0“ (Block 146). Titel des Hauptfensters und Anzeigename der Anwendung:
    Qt hängt den Anzeigenamen an jeden Fenstertitel, der nicht auf ihn endet („… - PasstScho 0.8.0“). Sind beide
    gleich, bleibt der Titel des Hauptfensters genau so stehen."""
    from . import __version__
    return f"{NAME} {__version__}"


def lokaler_ordner() -> Path:
    """`%LOCALAPPDATA%` unter Windows (GenericConfigLocation), unabhängig vom Programmnamen in Qt."""
    from PySide6.QtCore import QStandardPaths
    return Path(QStandardPaths.writableLocation(QStandardPaths.GenericConfigLocation))


def einstellungsdatei(basis: Path | None = None) -> Path:
    return Path(basis or lokaler_ordner()) / NAME / EINSTELLUNGEN


AUSGESCHLOSSEN = {"programs", NAME.casefold()}


def _lesbar(datei: Path) -> bool:
    """Nur eine Datei übernehmen, die als JSON ein Objekt enthält; leere oder kaputte überspringen."""
    try:
        return isinstance(json.loads(datei.read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):
        return False


def alte_einstellungsdateien(basis: Path | None = None) -> list[Path]:
    """Einstellungen früherer Stände, die jüngste zuerst. Alle `<basis>\\*\\werkzeugkontur\\einstellungen.json`,
    damit neben pythonw, python und Werkzeugkontur auch andere exe-Namen gefunden werden. Nicht unter `Programs`
    (Installationsordner) und nicht unter dem neuen Ordner selbst."""
    basis = Path(basis or lokaler_ordner())
    try:
        kandidaten = [p for p in basis.glob(f"*/{ALTER_UNTERORDNER}/{EINSTELLUNGEN}")
                      if p.parent.parent.name.casefold() not in AUSGESCHLOSSEN and p.is_file()]
    except OSError:
        return []

    def zeit(p: Path) -> float:
        try:
            return p.stat().st_mtime
        except OSError:
            return 0.0
    return sorted(kandidaten, key=zeit, reverse=True)


def einstellungen_uebernehmen(basis: Path | None = None) -> Path | None:
    """Kopiert beim ersten Start unter dem neuen Namen die jüngste alte Einstellungsdatei an den neuen Ort.
    Die alte bleibt liegen. Leere oder unlesbare Dateien werden übersprungen, dann gilt die nächstältere.
    `copyfile` statt `copy2`: Attribute wie der Schreibschutz der alten Datei kommen nicht mit, sonst ließe sich
    die neue nie speichern. Liefert die übernommene Datei oder None (neue Datei gibt es schon, keine brauchbare
    alte, Kopie gescheitert)."""
    ziel = einstellungsdatei(basis)
    if ziel.exists():
        return None
    for quelle in alte_einstellungsdateien(basis):
        if not _lesbar(quelle):
            log.info("Alte Einstellungen %s übersprungen: leer oder kein JSON-Objekt", quelle)
            continue
        try:
            ziel.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(quelle, ziel)
        except OSError as fehler:
            log.warning("Einstellungen aus %s nicht übernommen: %s", quelle, fehler)
            continue
        log.info("Einstellungen übernommen: %s -> %s", quelle, ziel)
        return quelle
    return None


def kennung() -> str:
    """AppUserModelID: „PasstScho“ für die exe (wie in den Verknüpfungen des Installers), „PasstScho.Entwicklung“
    über start.bat, damit eine angeheftete exe und der Entwicklungsstand getrennt bleiben."""
    return NAME if getattr(sys, "frozen", False) else ENTWICKLUNG


def taskleiste_kennung() -> None:
    """Eigene AppUserModelID: Über start.bat läuft das Programm als pythonw.exe; ohne eigene Kennung gruppiert
    Windows das Fenster mit anderen Python-Programmen und zeigt deren Symbol in der Taskleiste."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(kennung())
    except (AttributeError, OSError):
        pass
