# SPDX-License-Identifier: GPL-3.0-or-later
"""Bezüge zwischen den Ebenen der Bibliotheken (S12, S74): welche Werkzeuge ein Einsatz enthält und welche
Einsätze ein Werkzeug nutzen. Gearbeitet wird auf dem Rohinhalt der Dateien (`ablage.Datei.daten`), damit die
Liste ohne geladenes Modell auskommt. Die Schubladen (Block 53) arbeiten auf dem eingelesenen `schubladen.Bestand`.
`verwendung` setzt beides zur ganzen Kette zusammen (S49, „Verwendet in“); die Suche steht in `suche.py`.

Ohne Qt.
"""

from __future__ import annotations

from dataclasses import dataclass

from .ablage import Datei, Verzeichnis
from .sprache import tx


def werkzeuge_im_einsatz(daten: dict) -> list[tuple[str, int]]:
    """Kennungen der platzierten Werkzeuge mit Anzahl, in der Reihenfolge des ersten Auftretens."""
    anzahl: dict[str, int] = {}
    for p in daten.get("werkzeuge") or []:
        kennung = p.get("kennung") if isinstance(p, dict) else None
        if isinstance(kennung, str) and kennung:
            anzahl[kennung] = anzahl.get(kennung, 0) + 1
    return list(anzahl.items())


def einsaetze_mit_werkzeug(verz: Verzeichnis, kennung: str) -> list[Datei]:
    """Einsätze, in denen das Werkzeug mindestens einmal liegt, nach Name sortiert wie das Verzeichnis."""
    return [d for d in verz.dateien if any(k == kennung for k, _n in werkzeuge_im_einsatz(d.daten))]


# Schubladen (S46, S12): auf dem eingelesenen Bestand, siehe `schubladen.lesen`

def schubladen_mit_einsatz(bestand, kennung: str) -> list:
    """Schubladen, in denen der Einsatz liegt, als (Schublade, Anzahl), sortiert wie der Baum."""
    return bestand.mit("einsatz", kennung)


# Verwendet in (S49): ganze Kette vom Werkzeug über die Einsätze bis zu den Schubladen

@dataclass(frozen=True)
class Fundzeile:
    """Eine Zeile unter „Verwendet in“. `schublade` und `einsatz` sind Kennungen; ein Klick springt zur Schublade,
    wenn es eine gibt, sonst zum Einsatz."""
    text: str
    einsatz: str | None = None
    schublade: str | None = None


def _anzahl(n: int) -> str:
    return tx("bausteine.bezuege.anzahl", n=n) if n > 1 else ""


def verwendung(verz: Verzeichnis, bestand, kennung: str) -> list[Fundzeile]:
    """Wo das Werkzeug liegt: je Einsatz, der es enthält, jede Schublade mit diesem Einsatz
    („Werkstatt › Schrank 2 (Rollwagen) › Schublade 3 › Einsatz „…“ (2×)“, die Anzahl ist die Zahl der
    Werkzeuge in dieser Schublade). Ein Einsatz in keiner Schublade steht ohne Ort da („Einsatz „…“ (2×)“). Lose Werkzeuge
    in alten Schubladendateien zählen nicht mehr (S87)."""
    zeilen = []
    for d in einsaetze_mit_werkzeug(verz, kennung):
        n = dict(werkzeuge_im_einsatz(d.daten)).get(kennung, 0)
        orte = bestand.mit("einsatz", d.kennung)
        if not orte:
            zeilen.append(Fundzeile(tx("bausteine.bezuege.einsatz", name=d.name, anzahl=_anzahl(n)), einsatz=d.kennung))
        for s, m in orte:
            zeilen.append(Fundzeile(tx("bausteine.bezuege.im_ort", ort=bestand.anzeige(s), name=d.name,
                                       anzahl=_anzahl(n * m)), einsatz=d.kennung,
                                    schublade=s.kennung))
    return zeilen
