# SPDX-License-Identifier: GPL-3.0-or-later
"""Tabellen mit Anzeige-Texten, die erst beim Zugriff geholt werden (Block 123).

Viele Module hatten Namen und Hinweise als Konstanten auf Modulebene (`VARIANTEN_NAMEN = {…: "schlank"}`). Module
werden vor `sprache.beim_start` importiert, die Texte dürfen deshalb nicht beim Import entstehen. `Texte` behält
Name und Form einer solchen Tabelle (Mapping: `[]`, `get`, `in`, `items()` …) und holt jeden Text erst beim Zugriff:

    VARIANTEN_NAMEN = Texte({gm.SCHLANK: lambda: tx("schublade.variante.schlank"), …})

Die Werte sind Funktionen ohne Argument mit einem wörtlichen `tx("…")`, damit `test_sprache.py` die Schlüssel findet.
Ohne Qt.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator, Mapping


class Texte(Mapping):
    """Nur lesbares Mapping Kennung → Text; der Text entsteht bei jedem Zugriff in der aktiven Sprache."""

    def __init__(self, texte: dict[object, Callable[[], str]]) -> None:
        self._texte = dict(texte)

    def __getitem__(self, schluessel) -> str:
        return self._texte[schluessel]()

    def __iter__(self) -> Iterator:
        return iter(self._texte)

    def __len__(self) -> int:
        return len(self._texte)

    def __repr__(self) -> str:
        return f"Texte({dict(self)!r})"


SATZENDE = ".!?。！？…"


def saetze(*teile: str) -> str:
    """Sätze zu einer Meldung verbinden; leere fallen weg. Nach einem Satzzeichen steht, was `allgemein.text.saetze`
    sagt: im Deutschen ein Leerzeichen, im Chinesischen nichts (nach „。“). Endet ein Teil ohne Satzzeichen (z. B.
    „Datei.3mf: Fehler“), folgt immer ein Leerzeichen, damit nichts zusammenklebt."""
    from .sprache import tx
    text = ""
    for t in teile:
        if not t:
            continue
        if not text:
            text = t
        elif text.rstrip()[-1:] in SATZENDE:
            verbunden = tx("allgemein.text.saetze", erster=text, zweiter=t)
            # fremder Text (z. B. Ausnahme in {fehler}) endet auf ASCII-Punkt: auch im Chinesischen ein Leerzeichen
            if verbunden == text + t and text.rstrip()[-1:] in ".!?":
                verbunden = f"{text} {t}"
            text = verbunden
        else:
            text = f"{text} {t}"
    return text


def satz(text: str) -> str:
    """Satzzeichen der Sprache anhängen („.“ bzw. „。“), wenn der Text noch keines am Ende hat."""
    from .sprache import tx
    if not text or text.rstrip()[-1:] in SATZENDE:
        return text
    return tx("allgemein.text.satz", satz=text)


_LOCALE_SLIST = 0x0C
_LOCALE_SDECIMAL = 0x0E


def windows_region() -> tuple[str, str] | None:
    """Listentrenner und Dezimalzeichen aus den Regionseinstellungen von Windows (`GetLocaleInfoEx`), sonst None.
    Tests ersetzen die Funktion (conftest), damit das Ergebnis nicht vom Rechner abhängt."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        holen = ctypes.windll.kernel32.GetLocaleInfoEx
        werte = []
        for art in (_LOCALE_SLIST, _LOCALE_SDECIMAL):
            puffer = ctypes.create_unicode_buffer(16)
            if not holen(None, art, puffer, len(puffer)):
                return None
            werte.append(puffer.value)
        return werte[0], werte[1]
    except (AttributeError, OSError):
        return None


def csv_format() -> tuple[str, str]:
    """(Trenner, Dezimalzeichen) der CSV-Dateien für Menschen (Stückliste, Druckliste), damit Excel sie mit einem
    Doppelklick in Spalten öffnet: aus der Windows-Region; fehlt sie, nach der Sprache (Semikolon und Komma für de,
    fr, es, sonst Komma und Punkt). Wären Trenner und Dezimalzeichen gleich, wird `;` der Trenner. Peter,
    27.11.2026. Nicht für die Katalog-CSV."""
    from . import sprache
    region = windows_region()
    if region and len(region[0]) == 1 and len(region[1]) == 1:
        trenner, dezimal = region
    else:
        dezimal = sprache.dezimalzeichen()
        trenner = ";" if dezimal == "," else ","
    if trenner == dezimal:
        trenner = ";"
    return trenner, dezimal


def csv_trenner() -> str:
    """Nur der Trenner aus `csv_format`."""
    return csv_format()[0]
