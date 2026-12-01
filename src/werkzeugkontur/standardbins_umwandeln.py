# SPDX-License-Identifier: GPL-3.0-or-later
"""Alte Standard-Bins in Einsätze mit Fächern umwandeln (Block 90, Suite S51, S52a). Ohne Qt und ohne build123d.

Bis Block 89 lagen Standard-Bins als eigene Liste in der Datei der Schublade (`Schublade.standardbins`), ein Eintrag
je Art mit Kennung, Anzahl und Plätzen:

    {"kennung": "std:2x1x3:f2x1", "anzahl": 2, "breite": 2, "tiefe": 1, "hoehe": 3,
     "faecher": {"x": 2, "y": 1}, "lippe": true, "loecher": "magnete",
     "plaetze": [{"feld": "f1", "zelle": [0, 0], "drehung": 0}, …]}

Die Kennung beschreibt die Art vollständig: Breite × Tiefe × Höhe in Einheiten (ungedreht), dahinter optional
„fXxY“ (Fächer längs der Breite und der Tiefe), „ohnelippe“ und die Löcher „schrauben“, „beides“ oder „ohne“
(Standard sind Magnetlöcher). Seit Block 88 ist ein Standard-Bin ein Einsatz mit Fächern (`faecher.py`), und der
Planer kennt nur noch Einsätze.

`umwandeln(ablage)` liest alle Schubladen und legt je Art einen Einsatz in `Einsätze/` an: Name „Bin 2×1×3 2×1“
(Abweichungen wie „ohne Lippe“ dahinter), Maße, Lippe und Löcher aus der Art, gleiche Fächer über
`faecher.faecher_gleich`. Der Einsatz merkt sich die Art in `Einsatz.herkunft`; gibt es schon einen Einsatz mit
dieser Herkunft, wird er wiederverwendet. Die Posten wandern mit Anzahl und Plätzen unverändert in die Liste der
Einsätze (die Art steht ungedreht wie der Einsatz, die Drehung des Platzes bleibt). Liegt der Einsatz dort schon,
kommen Anzahl und Plätze dazu. Erst werden die Einsätze geschrieben, dann die Schubladen in einem Schritt
(`schubladen.aenderung`). Ein zweiter Aufruf findet nichts mehr und schreibt nichts.

Einträge, deren Kennung keine lesbare Art beschreibt oder deren Fächer nicht in den Bin passen, bleiben in der Datei
stehen und erscheinen als Hinweis.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import ablage as ab
from . import einsatzmodell as em
from . import gridmass as gm
from . import schubladen as sb
from .anzeigetexte import Texte
from .sprache import tx

PRAEFIX = "std:"
LOECHER = ("magnete", "schrauben", "beides", "ohne")
LOECHER_NAMEN = Texte({"magnete": lambda: tx("einsaetze.standardbins.loecher.magnete"),
                       "schrauben": lambda: tx("einsaetze.standardbins.loecher.schrauben"),
                       "beides": lambda: tx("einsaetze.standardbins.loecher.beides"),
                       "ohne": lambda: tx("einsaetze.standardbins.loecher.ohne")})
# lesbare Felder eines alten Eintrags neben Kennung, Anzahl und Plätzen; sie kommen nicht in den Posten des Einsatzes
ANGABEN = ("breite", "tiefe", "hoehe", "faecher", "lippe", "loecher")
MAX_EINHEITEN = 20
MAX_HOEHE = 30
MAX_FAECHER = 10

_MUSTER = re.compile(r"^std:(\d+)x(\d+)x(\d+)((?::[a-z0-9]+)*)$")


@dataclass(frozen=True)
class Art:
    """Art eines alten Standard-Bins: Einheiten in x und y (ungedreht), Höhe in Einheiten zu 7 mm, Fächer je
    Richtung, Stapellippe und Löcher im Fuß."""
    breite: int = 1
    tiefe: int = 1
    hoehe: int = 3
    faecher_x: int = 1
    faecher_y: int = 1
    lippe: bool = True
    loecher: str = "magnete"

    @classmethod
    def aus_kennung(cls, kennung: str) -> Art | None:
        """None, wenn die Kennung keine lesbare Art beschreibt."""
        m = _MUSTER.match(kennung) if isinstance(kennung, str) else None
        if m is None:
            return None
        werte = {"breite": int(m[1]), "tiefe": int(m[2]), "hoehe": int(m[3])}
        for teil in (t for t in m[4].split(":") if t):
            f = re.fullmatch(r"f(\d+)x(\d+)", teil)
            if f:
                werte.update(faecher_x=int(f[1]), faecher_y=int(f[2]))
            elif teil == "ohnelippe":
                werte["lippe"] = False
            elif teil in LOECHER:
                werte["loecher"] = teil
            else:
                return None
        for schluessel, hi in (("breite", MAX_EINHEITEN), ("tiefe", MAX_EINHEITEN), ("hoehe", MAX_HOEHE),
                               ("faecher_x", MAX_FAECHER), ("faecher_y", MAX_FAECHER)):
            if not 1 <= werte.get(schluessel, 1) <= hi:
                return None
        return cls(**werte)

    def gm_loecher(self) -> gm.Loecher | None:
        """Löcher im Fuß mit den Standardmaßen (S30), None ohne Löcher."""
        if self.loecher == "ohne":
            return None
        return gm.Loecher(magnete=self.loecher in ("magnete", "beides"),
                          schrauben=self.loecher in ("schrauben", "beides"))

    def merkmale(self) -> str:
        """„ohne Lippe, Schraublöcher“: was vom Standard abweicht."""
        teile = [] if self.lippe else [tx("einsaetze.standardbins.ohne_lippe")]
        if self.loecher != "magnete":
            teile.append(LOECHER_NAMEN[self.loecher])
        return tx("befunde.trenner").join(teile)

    @property
    def name(self) -> str:
        """„Bin 2×1×3 2×1“ wie ein neuer Standard-Bin im Designer, Abweichungen dahinter."""
        name = tx("einsaetze.standardbins.name", breite=self.breite, tiefe=self.tiefe, hoehe=self.hoehe,
                  faecher_x=self.faecher_x, faecher_y=self.faecher_y)
        merkmale = self.merkmale()
        return tx("einsaetze.standardbins.name_merkmale", name=name, merkmale=merkmale) if merkmale else name

    def einsatz(self, herkunft: str = "") -> em.Einsatz:
        """Einsatz mit gleichen Fächern; wirft ValueError, wenn die Fächer nicht in den Bin passen."""
        e = em.Einsatz(name=self.name, breite=self.breite, tiefe=self.tiefe, hoehe=self.hoehe, lippe=self.lippe,
                       loecher=self.gm_loecher(), herkunft=herkunft)
        em.faecher_gleich(e, self.faecher_x, self.faecher_y)
        return e


def art(kennung: str) -> Art | None:
    return Art.aus_kennung(kennung) if isinstance(kennung, str) and kennung.startswith(PRAEFIX) else None


@dataclass
class Ergebnis:
    bins: int = 0                                   # umgewandelte Exemplare
    schubladen: int = 0                             # geänderte Schubladen
    neue: list[Path] = field(default_factory=list)  # neu angelegte Einsätze
    hinweise: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        """„3 Standard-Bins in Einsätze umgewandelt“ samt Hinweisen; leer, wenn nichts zu tun war."""
        teile = [tx("einsaetze.standardbins.umgewandelt", n=self.bins)] if self.bins else []
        return " ".join([*teile, *self.hinweise])


def umwandeln(ablage: ab.Ablage) -> Ergebnis:
    """Alle Standard-Bins der Schubladen in Einsätze mit Fächern umwandeln (siehe Modultext). Idempotent; wirft
    nicht, Fehler stehen in `Ergebnis.hinweise`."""
    erg = Ergebnis()
    alt = sb.lesen(ablage.schubladen)
    arten: dict[str, Art | None] = {}
    for s in alt.schubladen:
        for p in s.standardbins:
            arten.setdefault(p.kennung, art(p.kennung))
    if not arten:
        return erg
    for kennung, a in arten.items():
        if a is None:
            erg.hinweise.append(tx("einsaetze.standardbins.unlesbar", kennung=kennung))
    verz = ab.einsaetze(ablage)
    vorhanden = verz.kennungen()
    herkunft = {}
    for d in verz.dateien:
        h = d.daten.get("herkunft")
        if isinstance(h, str) and h:
            herkunft.setdefault(h, d.kennung)
    ziel: dict[str, str] = {}                       # Kennung der Art -> Kennung des Einsatzes
    for kennung, a in arten.items():
        if a is None:
            continue
        if kennung in herkunft:
            ziel[kennung] = herkunft[kennung]
            continue
        try:
            e = a.einsatz(kennung)
            while e.kennung in vorhanden:
                e.kennung = ab.neue_kennung()
            pfad = ab.freier_pfad(ablage.einsaetze, ab.dateiname(e.name))
            em.speichern(e, pfad)
        except (ValueError, OSError) as fehler:
            erg.hinweise.append(tx("einsaetze.standardbins.fehler", kennung=kennung, fehler=fehler))
            continue
        vorhanden.add(e.kennung)
        erg.neue.append(pfad)
        ziel[kennung] = e.kennung
    neu = alt.kopie()
    for s in neu.schubladen:
        geaendert = False
        for p in list(s.standardbins):
            if p.kennung not in ziel:
                continue
            _verschieben(s, p, ziel[p.kennung])
            erg.bins += p.anzahl
            geaendert = True
        erg.schubladen += geaendert
    if erg.schubladen:
        try:
            sb.aenderung(ablage.schubladen, alt, neu).anwenden()
        except OSError as fehler:
            erg.hinweise.append(tx("einsaetze.standardbins.schreiben", fehler=fehler))
            erg.bins = erg.schubladen = 0
    return erg


def _verschieben(s: sb.Schublade, p: sb.Posten, kennung: str) -> None:
    """Posten eines Standard-Bins als Posten des Einsatzes `kennung` in die Liste der Einsätze; liegt der Einsatz
    schon darin, kommen Anzahl und Plätze dazu."""
    roh = p.extra.get(sb.PLAETZE)
    plaetze = [dict(pl) for pl in roh if isinstance(pl, dict)] if isinstance(roh, list) else []
    rest = {k: v for k, v in p.extra.items() if k not in ANGABEN and k != sb.PLAETZE}
    vorhanden = next((q for q in s.einsaetze if q.kennung == kennung), None)
    if vorhanden is None:
        s.einsaetze.append(sb.Posten(kennung, p.anzahl, {**rest, **({sb.PLAETZE: plaetze} if plaetze else {})}))
    else:
        vorhanden.anzahl += p.anzahl
        if plaetze:
            bisher = vorhanden.extra.get(sb.PLAETZE)
            vorhanden.extra[sb.PLAETZE] = (list(bisher) if isinstance(bisher, list) else []) + plaetze
    s.standardbins.remove(p)
