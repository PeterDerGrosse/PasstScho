# SPDX-License-Identifier: GPL-3.0-or-later
"""Verlauf aller Nutzeraktionen für Rückgängig und Wiederholen (Lastenheft F34).

Jeder Schritt bringt zwei Funktionen mit: eine, die ihn zurücknimmt, und eine, die ihn
wieder ausführt. Was sie tun, bestimmt die Oberfläche (Korrekturmaske zurückrollen,
Regler und Profile auf einen Stand setzen). Der Verlauf kennt
nur die Reihenfolge. Schritte mit gleicher Kennung direkt hintereinander verschmelzen,
damit ein Reglerzug ein Schritt bleibt und nicht hundert.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

MAX_SCHRITTE = 40
# Schritte mit gleicher Kennung verschmelzen nur, wenn sie so dicht aufeinander folgen (ein Reglerzug).
VERSCHMELZEN_SEKUNDEN = 2.0


@dataclass
class Schritt:
    name: str                       # für die Statuszeile: "Pinsel", "Regler", "Zurücksetzen"
    zurueck: Callable[[], None]
    vor: Callable[[], None]
    kennung: object = None          # gleiche Kennung hintereinander: Schritte verschmelzen
    zeit: float = field(default_factory=time.monotonic)


class Verlauf:
    def __init__(self, max_schritte: int = MAX_SCHRITTE) -> None:
        self._max = max_schritte
        self._zurueck: list[Schritt] = []
        self._vor: list[Schritt] = []
        self._offen = False         # der letzte Schritt darf noch mit dem nächsten verschmelzen

    @property
    def rueckgaengig_moeglich(self) -> bool:
        return bool(self._zurueck)

    @property
    def wiederholen_moeglich(self) -> bool:
        return bool(self._vor)

    def merken(self, schritt: Schritt) -> None:
        """Neuen Schritt aufnehmen; ein Wiederholen-Stapel verfällt dabei."""
        letzter = self._zurueck[-1] if self._zurueck else None
        if (self._offen and letzter is not None and schritt.kennung is not None
                and letzter.kennung == schritt.kennung and schritt.zeit - letzter.zeit <= VERSCHMELZEN_SEKUNDEN):
            letzter.vor = schritt.vor       # Ausgangspunkt bleibt, Endpunkt rückt nach
            letzter.zeit = schritt.zeit
        else:
            self._zurueck.append(schritt)
            del self._zurueck[:-self._max]
        self._vor.clear()
        self._offen = schritt.kennung is not None

    def abschliessen(self) -> None:
        """Der nächste Schritt beginnt neu, auch mit gleicher Kennung (z. B. nach dem Neurechnen)."""
        self._offen = False

    def rueckgaengig(self) -> Schritt | None:
        if not self._zurueck:
            return None
        s = self._zurueck.pop()
        self._offen = False
        s.zurueck()
        self._vor.append(s)
        return s

    def wiederholen(self) -> Schritt | None:
        if not self._vor:
            return None
        s = self._vor.pop()
        self._offen = False
        s.vor()
        self._zurueck.append(s)
        return s

    def leeren(self) -> None:
        self._zurueck.clear()
        self._vor.clear()
        self._offen = False
