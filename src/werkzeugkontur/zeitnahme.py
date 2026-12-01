# SPDX-License-Identifier: GPL-3.0-or-later
"""Zeitnehmer für die Rechenphasen der 3D-Vorschau (Block 82).

Standardmäßig aus: `phase(name)` kostet dann nur die Abfrage eines Schalters. Einschalten per Umgebungsvariable
`WERKZEUGKONTUR_ZEITNAHME=1` oder mit `einschalten()`. Phasen dürfen verschachtelt sein; eine innere Phase wird unter
dem Pfad „aussen/innen“ gezählt, die äußere zählt ihre Gesamtzeit mit.

Prüfpunkte (Block 84): Ist mit `pruefer_setzen(f)` eine Funktion gesetzt, ruft jeder Beginn einer Phase sie auf, auch
wenn die Zeitnahme aus ist. Der Hintergrundprozess für das B-Rep (`brep_dienst`) bricht so eine überholte Rechnung
zwischen zwei Phasen ab: Seine Funktion wirft `Abgebrochen`. Das ist eine `BaseException`, damit die vielen
`except Exception` der Rückfallwege in `einsatz` und `kantenfase` sie nicht als gewöhnlichen Fehler schlucken.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict

_an = os.environ.get("WERKZEUGKONTUR_ZEITNAHME", "") not in ("", "0")
_summen: dict[str, float] = defaultdict(float)
_zaehler: dict[str, int] = defaultdict(int)
_pfad: list[str] = []
_pruefer = None


class Abgebrochen(BaseException):
    """Die Rechnung ist überholt und wird zwischen zwei Phasen abgebrochen."""


def pruefer_setzen(f) -> None:
    """Funktion ohne Argumente, die zu Beginn jeder Phase läuft (None: keine)."""
    global _pruefer
    _pruefer = f


class _Aus:
    def __enter__(self):
        return None

    def __exit__(self, *_):
        return False


_AUS = _Aus()


class _Phase:
    __slots__ = ("name", "start")

    def __init__(self, name: str):
        self.name = name

    def __enter__(self):
        _pfad.append(self.name)
        self.start = time.perf_counter()
        return self

    def __exit__(self, *_):
        dauer = time.perf_counter() - self.start
        schluessel = "/".join(_pfad)
        _pfad.pop()
        _summen[schluessel] += dauer
        _zaehler[schluessel] += 1
        return False


def phase(name: str):
    """Kontextmanager: zählt die Zeit des Blocks unter `name` (verschachtelt mit „/“). Vorher läuft der Prüfpunkt."""
    if _pruefer is not None:
        _pruefer()
    return _Phase(name) if _an else _AUS


def einschalten(an: bool = True) -> None:
    global _an
    _an = an


def ist_an() -> bool:
    return _an


def zuruecksetzen() -> None:
    _summen.clear()
    _zaehler.clear()
    _pfad.clear()


def summen() -> dict[str, float]:
    """Summe in Sekunden je Phasenpfad seit dem letzten Zurücksetzen."""
    return dict(_summen)


def anzahlen() -> dict[str, int]:
    return dict(_zaehler)
