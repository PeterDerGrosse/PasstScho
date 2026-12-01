# SPDX-License-Identifier: GPL-3.0-or-later
"""Dateien sicher schreiben: erst in eine Zwischendatei, dann ersetzen.

Unter Windows schlägt das Ersetzen gelegentlich mit „Zugriff verweigert“ (WinError 5) oder „Datei wird von einem
anderen Prozess verwendet“ (WinError 32) fehl, obwohl unser Programm die Datei längst geschlossen hat. Meist hält
dann der Virenscanner, die Windows-Suche oder ein Sync-Programm die Datei für einen Augenblick offen. Deshalb
versucht `ersetzen` es einige Male mit kurzer Pause (zusammen knapp eine Sekunde) und gibt erst dann den Fehler weiter.
"""

from __future__ import annotations

import json

import os
import time
from pathlib import Path

# Pausen zwischen den Versuchen in Sekunden, zusammen 0,95 s
PAUSEN_S = (0.02, 0.05, 0.1, 0.18, 0.25, 0.35)
_VORUEBERGEHEND = {5, 32, 33}                   # Zugriff verweigert, Freigabeverletzung, Sperrverletzung


def _voruebergehend(fehler: OSError) -> bool:
    if isinstance(fehler, (FileExistsError, FileNotFoundError, IsADirectoryError, NotADirectoryError)):
        return False
    winerror = getattr(fehler, "winerror", None)
    if winerror is not None:
        return winerror in _VORUEBERGEHEND
    return isinstance(fehler, PermissionError)


def _wiederholt(aktion, *args) -> None:
    for pause in (*PAUSEN_S, None):
        try:
            aktion(*args)
            return
        except OSError as fehler:
            if pause is None or not _voruebergehend(fehler):
                raise
            time.sleep(pause)


def ersetzen(quelle: str | Path, ziel: str | Path) -> None:
    """`os.replace` mit Wiederholung bei vorübergehenden Sperren."""
    _wiederholt(os.replace, quelle, ziel)


def umbenennen(quelle: str | Path, ziel: str | Path) -> None:
    """`os.rename` mit Wiederholung: überschreibt unter Windows nie, ein vorhandenes Ziel wirft sofort."""
    _wiederholt(os.rename, quelle, ziel)


def schreiben(pfad: str | Path, inhalt: bytes | str, endung: str = ".tmp") -> Path:
    """Inhalt atomar schreiben: Zwischendatei neben dem Ziel, dann ersetzen. Text wird als UTF-8 geschrieben.

    Scheitert das Ersetzen endgültig, wird die Zwischendatei wieder entfernt und der Fehler weitergegeben."""
    pfad = Path(pfad)
    zwischen = pfad.with_name(pfad.name + endung)
    if isinstance(inhalt, str):                 # wie Path.write_text: Zeilenenden des Systems
        with open(zwischen, "w", encoding="utf-8") as datei:
            datei.write(inhalt)
    else:
        with open(zwischen, "wb") as datei:
            datei.write(inhalt)
    try:
        ersetzen(zwischen, pfad)
    except OSError:
        try:
            zwischen.unlink()
        except OSError:
            pass
        raise
    return pfad


def json_text(daten, kompakt: tuple[str, ...] = ("staende",)) -> str:
    """JSON mit Einrückung wie überall; die Werte der Schlüssel in `kompakt` (oberste Ebene, je ein dict) stehen je
    Eintrag in einer Zeile. So füllen die Konturen der übernommenen Stände (Block 109) keine Zeile je Zahl."""
    if not isinstance(daten, dict) or not any(isinstance(daten.get(k), dict) and daten.get(k) for k in kompakt):
        return json.dumps(daten, ensure_ascii=False, indent=2)
    kopie = dict(daten)
    ersatz = {}
    for k in kompakt:
        wert = kopie.get(k)
        if isinstance(wert, dict) and wert:
            marke = f"@@kompakt:{k}@@"
            kopie[k] = marke
            zeilen = [f"    {json.dumps(sk, ensure_ascii=False)}: "
                      f"{json.dumps(sv, ensure_ascii=False, separators=(',', ':'))}" for sk, sv in wert.items()]
            ersatz[json.dumps(marke)] = "{\n" + ",\n".join(zeilen) + "\n  }"
    text = json.dumps(kopie, ensure_ascii=False, indent=2)
    for marke, block in ersatz.items():
        text = text.replace(marke, block, 1)
    return text
