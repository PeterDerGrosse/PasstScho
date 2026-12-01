# SPDX-License-Identifier: GPL-3.0-or-later
"""Schubladenplaner (Suite S50 bis S50c, S41, S41b, S41c): Wände, Felder und Raster einer Schublade, ohne Qt.

Koordinaten in mm, Ursprung vorne links an der Innenwand der Schublade, x nach rechts, y nach hinten. Die Draufsicht
zeichnet y nach oben, vorne liegt also unten.

Wände teilen die Schublade als Baum (Guillotine): Jeder Knoten ist entweder ein Feld (Blatt) oder eine Wand, die das
Rechteck ihres Knotens in zwei Teile schneidet, `a` (links bzw. vorne) und `b` (rechts bzw. hinten). Eine neue Wand
teilt immer genau ein Feld, läuft also von Rand zu Rand bis zur nächsten Wand; jedes Feld ist ein Rechteck. Die Lage
einer Wand steht absolut in mm (`pos`); verschiebt man eine Wand, bleiben alle anderen, wo sie sind, quer laufende
Wände darunter werden länger oder kürzer. Felder und Wände haben feste Kennungen („f1“, „w2“), die beim Verschieben
bleiben. Beim Teilen behält die Seite `a` die Kennung des Felds, die Seite `b` bekommt eine neue und erbt Art und
Ausrichtung. Entfernen lässt sich nur eine Wand mit je einem Feld auf beiden Seiten; das größere Feld bleibt.

Der Plan steht in der Datei der Schublade unter dem Schlüssel "plan" (`Schublade.extra`, das Format der Schublade
bleibt). Er hat ein eigenes `format`; Schlüssel, die das Programm nicht kennt, bleiben auf jeder Ebene erhalten
(Plan, Feld, Wand). Das Innenmaß bleibt allein im Feld `innenmass` der Schublade und wird beim Lesen hineingereicht.

Raster je Gridfinity-Feld und Achse (S41, S41c): Vom Feld geht auf jeder Seite das Spiel zur Wand ab (S40, Standard
0,5 mm), in den Rest passen n ganze Einheiten zu 42 mm. Der Rest füllt Teilzellen: mittig gleich auf beiden Seiten,
bündig am Anfang (links, vorne) oder am Ende (rechts, hinten). Jeder Rest ist eine Teilzelle mit Profil, gleich wie
schmal (S41a, Block 74); nur ein Rest unter `REST_MIN_MM` entfällt und bleibt Spiel zur Wand. Das Spiel stellt der
Plan ein, ebenso die Variante der Grundplatte (`Plan.grundplatte`, S43). Kacheln und
Körper der Grundplatte stehen in `kacheln.py` und `gridfinity.py` (Block 61).

Positionen von Einsätzen (Block 60) gehören nicht hierher, sondern in den Posten der Schublade (Feld, Zelle als
ganze Einheiten ab 0 von links und vorne im Raster des Felds, Drehung); Lage und Prüfungen in `platzierung.py`.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import ClassVar, Iterator

from . import gridmass as gm
from .schubladen import Schublade, zahl_text
from .sprache import tx

SCHLUESSEL = "plan"                 # in der Datei der Schublade
FORMAT = 1
WANDSPIEL_MM = 0.5                  # Spiel der Grundplatte zur Wand je Seite (S40); nicht gm.SPIEL_MM (Bin)
REST_MIN_MM = 0.1                   # kürzerer Rest (Mikrofläche) wird keine Teilzelle, sondern Spiel (Block 74)
SPIEL_MAX_MM = 10.0
MIN_FELD_MM = 10.0                  # kein Feld wird schmaler
EINHEIT_MM = gm.RASTER_MM
GRIDFINITY = "gridfinity"
FREI = "frei"
ARTEN = (GRIDFINITY, FREI)
MITTIG = "mittig"
ANFANG = "anfang"                   # bündig links bzw. vorne
ENDE = "ende"                       # bündig rechts bzw. hinten
AUSRICHTUNGEN = (MITTIG, ANFANG, ENDE)
X = "x"                             # Wand bei festem x (läuft von vorne nach hinten), Achse x eines Felds
Y = "y"
ACHSEN = (X, Y)
GANZ = "ganz"                       # Arten der Zellen im Raster
TEIL = "teil"
STREIFEN = "streifen"               # Füllstreifen bis Block 73; wird nicht mehr vergeben (S41a)
_EPS = 1e-6


def runden(wert: float) -> float:
    """Auf 0,1 mm (S41)."""
    return round(float(wert) * 10.0) / 10.0


def seiten(achse: str) -> tuple[str, str]:
    """Namen der beiden Seiten einer Wand oder Enden einer Achse: ("links", "rechts") oder ("vorne", "hinten")."""
    if achse == X:
        return tx("schublade.seite.links"), tx("schublade.seite.rechts")
    return tx("schublade.seite.vorne"), tx("schublade.seite.hinten")


def quer(achse: str) -> str:
    return Y if achse == X else X


@dataclass(frozen=True)
class Rechteck:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def breite(self) -> float:
        return self.x1 - self.x0

    @property
    def tiefe(self) -> float:
        return self.y1 - self.y0

    def spanne(self, achse: str) -> tuple[float, float]:
        return (self.x0, self.x1) if achse == X else (self.y0, self.y1)

    def laenge(self, achse: str) -> float:
        lo, hi = self.spanne(achse)
        return hi - lo

    def enthaelt(self, x: float, y: float) -> bool:
        return self.x0 - _EPS <= x <= self.x1 + _EPS and self.y0 - _EPS <= y <= self.y1 + _EPS

    def teilen(self, achse: str, pos: float) -> tuple[Rechteck, Rechteck]:
        if achse == X:
            return Rechteck(self.x0, self.y0, pos, self.y1), Rechteck(pos, self.y0, self.x1, self.y1)
        return Rechteck(self.x0, self.y0, self.x1, pos), Rechteck(self.x0, pos, self.x1, self.y1)


# Baum

@dataclass
class Feld:
    """Blatt des Baums. `ausrichtung` je Achse (S41c); `extra` hält unbekannte Schlüssel."""
    id: str
    art: str = GRIDFINITY
    ausrichtung: dict[str, str] = field(default_factory=lambda: {X: MITTIG, Y: MITTIG})
    extra: dict = field(default_factory=dict)

    def nach_json(self) -> dict:
        return {**self.extra, "feld": self.id, "art": self.art, "ausrichtung": dict(self.ausrichtung)}


@dataclass
class Wand:
    """Teilung eines Rechtecks bei `pos` auf der Achse `achse` (X: senkrechte Linie bei x = pos)."""
    id: str
    achse: str
    pos: float
    a: Feld | Wand
    b: Feld | Wand
    extra: dict = field(default_factory=dict)

    def nach_json(self) -> dict:
        return {**self.extra, "wand": self.id, "achse": self.achse, "pos": self.pos,
                "a": self.a.nach_json(), "b": self.b.nach_json()}


Knoten = Feld | Wand


@dataclass(frozen=True)
class FeldLage:
    feld: Feld
    rechteck: Rechteck

    @property
    def id(self) -> str:
        return self.feld.id


@dataclass(frozen=True)
class WandLage:
    wand: Wand
    rechteck: Rechteck          # das Rechteck, das die Wand teilt

    @property
    def id(self) -> str:
        return self.wand.id

    @property
    def linie(self) -> tuple[tuple[float, float], tuple[float, float]]:
        r, p = self.rechteck, self.wand.pos
        return ((p, r.y0), (p, r.y1)) if self.wand.achse == X else ((r.x0, p), (r.x1, p))

    @property
    def mitte(self) -> tuple[float, float]:
        (ax, ay), (bx, by) = self.linie
        return (ax + bx) / 2, (ay + by) / 2


def _blaetter(k: Knoten) -> Iterator[Feld]:
    if isinstance(k, Feld):
        yield k
    else:
        yield from _blaetter(k.a)
        yield from _blaetter(k.b)


def _waende_in(k: Knoten) -> Iterator[Wand]:
    if isinstance(k, Wand):
        yield k
        yield from _waende_in(k.a)
        yield from _waende_in(k.b)


def _ausrichtung_lesen(roh) -> dict[str, str]:
    roh = roh if isinstance(roh, dict) else {}
    return {a: roh.get(a) if roh.get(a) in AUSRICHTUNGEN else MITTIG for a in ACHSEN}


def _knoten_lesen(d, ids: set[str]) -> Knoten:
    if not isinstance(d, dict):
        raise ValueError(tx("schublade.plan.knoten_kein_objekt"))
    if "feld" in d:
        id = d["feld"]
        bekannt = ("feld", "art", "ausrichtung")
        k: Knoten = Feld(str(id), d.get("art") if d.get("art") in ARTEN else GRIDFINITY,
                         _ausrichtung_lesen(d.get("ausrichtung")), {s: v for s, v in d.items() if s not in bekannt})
    elif "wand" in d:
        id = d["wand"]
        achse, pos = d.get("achse"), d.get("pos")
        if achse not in ACHSEN:
            raise ValueError(tx("schublade.plan.wand_ohne_achse", wand=id))
        if isinstance(pos, bool) or not isinstance(pos, (int, float)) or not math.isfinite(pos):
            raise ValueError(tx("schublade.plan.wand_ohne_lage", wand=id))
        bekannt = ("wand", "achse", "pos", "a", "b")
        k = Wand(str(id), achse, runden(pos), _knoten_lesen(d.get("a"), ids), _knoten_lesen(d.get("b"), ids),
                 {s: v for s, v in d.items() if s not in bekannt})
    else:
        raise ValueError(tx("schublade.plan.knoten_unbekannt"))
    if not isinstance(id, str) or not id:
        raise ValueError(tx("schublade.plan.knoten_ohne_kennung"))
    if id in ids:
        raise ValueError(tx("schublade.plan.kennung_doppelt", kennung=id))
    ids.add(id)
    return k


def _nummer(id: str) -> int:
    ziffern = id[1:]
    return int(ziffern) if ziffern.isdigit() else 0


@dataclass
class Plan:
    """Wände und Felder einer Schublade mit dem Innenmaß `breite` × `tiefe` (aus der Schublade, nicht gespeichert).
    `hinweise` sammelt, was beim Lesen auffiel; `nur_lesen` ist gesetzt, wenn der Plan aus einem neueren Programm
    stammt und nicht überschrieben werden darf."""
    breite: float
    tiefe: float
    wurzel: Knoten = field(default_factory=lambda: Feld("f1"))
    spiel_mm: float = WANDSPIEL_MM
    naechste: int = 2
    grundplatte: gm.Grundplatte = field(default_factory=gm.Grundplatte)
    extra: dict = field(default_factory=dict)
    hinweise: list[str] = field(default_factory=list)
    nur_lesen: bool = False
    # kleinste Breite eines Felds (Abstand der Mittellinien); ein Bin mit Fächern (`faecher.Faecherplan`) setzt weniger
    min_feld_mm: ClassVar[float] = MIN_FELD_MM

    # Lesen und Schreiben

    def nach_json(self) -> dict:
        return {**self.extra, "format": FORMAT, "spiel_mm": self.spiel_mm, "naechste": self.naechste,
                "grundplatte": self.grundplatte.nach_json(), "wurzel": self.wurzel.nach_json()}

    @classmethod
    def aus_json(cls, d, breite: float, tiefe: float) -> Plan:
        """Plan aus der Datei; wirft ValueError, wenn er nicht lesbar ist. Wände außerhalb des Innenmaßes fallen weg
        (mit Hinweis)."""
        if not isinstance(d, dict):
            raise ValueError(tx("schublade.plan.kein_objekt"))
        fmt = d.get("format", FORMAT)
        if not isinstance(fmt, int) or fmt > FORMAT:
            raise ValueError(tx("schublade.plan.format_neuer", format=fmt, eigenes=FORMAT))
        ids: set[str] = set()
        wurzel = _knoten_lesen(d.get("wurzel"), ids)
        spiel = d.get("spiel_mm", WANDSPIEL_MM)
        if isinstance(spiel, bool) or not isinstance(spiel, (int, float)) or not 0 <= spiel <= SPIEL_MAX_MM:
            spiel = WANDSPIEL_MM
        naechste = d.get("naechste")
        hoechste = max((_nummer(i) for i in ids), default=0) + 1
        if isinstance(naechste, bool) or not isinstance(naechste, int) or naechste < hoechste:
            naechste = hoechste
        bekannt = ("format", "spiel_mm", "naechste", "grundplatte", "wurzel")
        plan = cls(float(breite), float(tiefe), wurzel, float(spiel), naechste,
                   gm.Grundplatte.aus_json(d.get("grundplatte")), {k: v for k, v in d.items() if k not in bekannt})
        plan.normalisieren()
        return plan

    def kopie(self) -> Plan:
        return copy.deepcopy(self)

    def groesse_setzen(self, breite: float, tiefe: float) -> None:
        """Anderes Innenmaß: Wände, die nicht mehr hineinpassen, fallen weg."""
        self.breite, self.tiefe = float(breite), float(tiefe)
        self.normalisieren()

    def normalisieren(self) -> None:
        """Jede Wand liegt mindestens `min_feld_mm` innerhalb ihres Rechtecks; sonst fällt sie weg und die Seite, die
        im Rechteck liegt, bleibt."""
        def gehen(k: Knoten, r: Rechteck) -> Knoten:
            if isinstance(k, Feld):
                return k
            lo, hi = r.spanne(k.achse)
            if not lo + self.min_feld_mm - _EPS <= k.pos <= hi - self.min_feld_mm + _EPS:
                self.hinweise.append(tx("schublade.plan.wand_faellt_weg", lage=zahl_text(k.pos)))
                return gehen(k.a if k.pos > (lo + hi) / 2 else k.b, r)
            ra, rb = r.teilen(k.achse, k.pos)
            k.a, k.b = gehen(k.a, ra), gehen(k.b, rb)
            return k
        self.wurzel = gehen(self.wurzel, self.rechteck)

    # Abfragen

    @property
    def rechteck(self) -> Rechteck:
        return Rechteck(0.0, 0.0, self.breite, self.tiefe)

    def _lagen(self) -> Iterator[tuple[Knoten, Rechteck, Wand | None]]:
        stapel: list[tuple[Knoten, Rechteck, Wand | None]] = [(self.wurzel, self.rechteck, None)]
        while stapel:
            k, r, eltern = stapel.pop()
            yield k, r, eltern
            if isinstance(k, Wand):
                ra, rb = r.teilen(k.achse, k.pos)
                stapel.append((k.b, rb, k))
                stapel.append((k.a, ra, k))

    def felder(self) -> list[FeldLage]:
        """Alle Felder mit Rechteck, in der Reihenfolge des Baums."""
        return [FeldLage(k, r) for k, r, _e in self._lagen() if isinstance(k, Feld)]

    def waende(self) -> list[WandLage]:
        return [WandLage(k, r) for k, r, _e in self._lagen() if isinstance(k, Wand)]

    def feld(self, id: str) -> FeldLage | None:
        return next((f for f in self.felder() if f.id == id), None)

    def wand(self, id: str) -> WandLage | None:
        return next((w for w in self.waende() if w.id == id), None)

    def feld_an(self, x: float, y: float) -> FeldLage | None:
        return next((f for f in self.felder() if f.rechteck.enthaelt(x, y)), None)

    def _eltern(self, id: str) -> tuple[Wand | None, Knoten]:
        for k, _r, eltern in self._lagen():
            if (isinstance(k, Feld) and k.id == id) or (isinstance(k, Wand) and k.id == id):
                return eltern, k
        raise ValueError(tx("schublade.plan.fehlt", kennung=id))

    def _ersetzen(self, alt: Knoten, neu: Knoten) -> None:
        eltern, _k = self._eltern(alt.id)
        if eltern is None:
            self.wurzel = neu
        elif eltern.a is alt:
            eltern.a = neu
        else:
            eltern.b = neu

    def _neue_id(self, praefix: str) -> str:
        id = f"{praefix}{self.naechste}"
        self.naechste += 1
        return id

    # Änderungen

    def teilen(self, feld_id: str, achse: str, pos: float) -> str:
        """Feld bei `pos` teilen (Achse X: senkrechte Wand bei x = pos). Liefert die Kennung der neuen Wand. Die
        Seite links bzw. vorne behält die Kennung des Felds, die andere erbt Art und Ausrichtung."""
        lage = self.feld(feld_id)
        if lage is None:
            raise ValueError(tx("schublade.plan.feld_fehlt", feld=feld_id))
        if achse not in ACHSEN:
            raise ValueError(tx("schublade.plan.achse_unbekannt", achse=repr(achse)))
        pos = runden(pos)
        lo, hi = lage.rechteck.spanne(achse)
        if not lo + self.min_feld_mm - _EPS <= pos <= hi - self.min_feld_mm + _EPS:
            raise ValueError(tx("schublade.plan.wand_mindestens", mm=zahl_text(self.min_feld_mm)))
        alt = lage.feld
        neu = Feld(self._neue_id("f"), alt.art, dict(alt.ausrichtung))
        wand = Wand(self._neue_id("w"), achse, pos, alt, neu)
        self._ersetzen(alt, wand)
        return wand.id

    def wand_grenzen(self, wand_id: str) -> tuple[float, float]:
        """Bereich, in dem die Wand liegen darf: im geteilten Rechteck und zwischen den nächsten parallelen Wänden
        darunter, je mit `min_feld_mm` Abstand."""
        lage = self.wand(wand_id)
        if lage is None:
            raise ValueError(tx("schublade.plan.wand_fehlt", wand=wand_id))
        w = lage.wand
        lo, hi = lage.rechteck.spanne(w.achse)
        lo, hi = lo + self.min_feld_mm, hi - self.min_feld_mm
        for k in _waende_in(w.a):
            if k.achse == w.achse:
                lo = max(lo, k.pos + self.min_feld_mm)
        for k in _waende_in(w.b):
            if k.achse == w.achse:
                hi = min(hi, k.pos - self.min_feld_mm)
        return lo, hi

    def wand_setzen(self, wand_id: str, pos: float) -> float:
        """Wand verschieben, begrenzt auf `wand_grenzen`, auf 0,1 mm. Liefert die neue Lage."""
        lo, hi = self.wand_grenzen(wand_id)
        pos = runden(min(max(float(pos), lo), hi))
        self.wand(wand_id).wand.pos = pos
        return pos

    def wand_entfernen(self, wand_id: str) -> str:
        """Wand mit je einem Feld auf beiden Seiten entfernen; das größere Feld (bei Gleichstand links bzw. vorne)
        bleibt und bekommt die ganze Fläche. Liefert dessen Kennung."""
        lage = self.wand(wand_id)
        if lage is None:
            raise ValueError(tx("schublade.plan.wand_fehlt", wand=wand_id))
        w = lage.wand
        if not isinstance(w.a, Feld) or not isinstance(w.b, Feld):
            raise ValueError(tx("schublade.plan.wand_traegt"))
        lo, hi = lage.rechteck.spanne(w.achse)
        bleibt = w.a if w.pos - lo >= hi - w.pos - _EPS else w.b
        self._ersetzen(w, bleibt)
        return bleibt.id

    def spiel_setzen(self, spiel: float) -> None:
        """Spiel der Grundplatte zur Wand je Seite (S40), auf 0,1 mm."""
        spiel = runden(spiel)
        if not 0 <= spiel <= SPIEL_MAX_MM:
            raise ValueError(tx("schublade.plan.spiel_bereich", mm=zahl_text(SPIEL_MAX_MM)))
        self.spiel_mm = spiel

    def feld_setzen(self, feld_id: str, art: str | None = None, achse: str | None = None,
                    ausrichtung: str | None = None) -> None:
        lage = self.feld(feld_id)
        if lage is None:
            raise ValueError(tx("schublade.plan.feld_fehlt", feld=feld_id))
        if art is not None:
            if art not in ARTEN:
                raise ValueError(tx("schublade.plan.art_unbekannt", art=repr(art)))
            lage.feld.art = art
        if achse is not None:
            if achse not in ACHSEN or ausrichtung not in AUSRICHTUNGEN:
                raise ValueError(tx("schublade.plan.ausrichtung_unbekannt", achse=repr(achse),
                                    ausrichtung=repr(ausrichtung)))
            lage.feld.ausrichtung[achse] = ausrichtung

    # Nachbarn, Rastpunkte und Etikett (S50c)

    def nachbarn(self, wand_id: str) -> tuple[list[FeldLage], list[FeldLage]]:
        """Felder, die an der Wand anliegen: links bzw. vorne und rechts bzw. hinten."""
        lage = self.wand(wand_id)
        if lage is None:
            raise ValueError(tx("schublade.plan.wand_fehlt", wand=wand_id))
        w = lage.wand
        ids_a = {f.id for f in _blaetter(w.a)}
        ids_b = {f.id for f in _blaetter(w.b)}
        alle = self.felder()
        a = [f for f in alle if f.id in ids_a and abs(f.rechteck.spanne(w.achse)[1] - w.pos) < 1e-3]
        b = [f for f in alle if f.id in ids_b and abs(f.rechteck.spanne(w.achse)[0] - w.pos) < 1e-3]
        return a, b

    def raster(self, feld_id: str) -> FeldRaster | None:
        lage = self.feld(feld_id)
        return raster(lage, self.spiel_mm) if lage is not None else None


@dataclass(frozen=True)
class Rastpunkt:
    pos: float
    seite: str                  # "a" (links, vorne) oder "b" (rechts, hinten): das Feld, das dort n Einheiten hat
    n: int
    feld_id: str


def _punkte(seite: str, feld_id: str, kante: float, richtung: int, lo: float, hi: float,
            spiel: float) -> list[Rastpunkt]:
    punkte = []
    n = 1
    while True:
        p = runden(kante + richtung * (n * EINHEIT_MM + 2 * spiel))
        if (richtung > 0 and p > hi + _EPS) or (richtung < 0 and p < lo - _EPS):
            return punkte
        if lo - _EPS <= p <= hi + _EPS:
            punkte.append(Rastpunkt(p, seite, n, feld_id))
        n += 1


def rastpunkte(plan: Plan, wand_id: str) -> list[Rastpunkt]:
    """Lagen, an denen ein Gridfinity-Feld an der Wand, gerechnet von seiner gegenüberliegenden Kante, genau n ganze
    Einheiten plus 2 × Spiel breit ist; für die Felder auf beiden Seiten, sortiert."""
    w = plan.wand(wand_id).wand
    lo, hi = plan.wand_grenzen(wand_id)
    a, b = plan.nachbarn(wand_id)
    punkte = []
    for f in a:
        if f.feld.art == GRIDFINITY:
            punkte += _punkte("a", f.id, f.rechteck.spanne(w.achse)[0], 1, lo, hi, plan.spiel_mm)
    for f in b:
        if f.feld.art == GRIDFINITY:
            punkte += _punkte("b", f.id, f.rechteck.spanne(w.achse)[1], -1, lo, hi, plan.spiel_mm)
    return sorted(punkte, key=lambda p: (p.pos, p.seite))


def teilungs_rastpunkte(plan: Plan, feld_id: str, achse: str) -> list[Rastpunkt]:
    """Rastpunkte für eine neue Wand in einem Feld: beide Teile erben die Art, also bei Gridfinity für beide."""
    lage = plan.feld(feld_id)
    if lage is None or lage.feld.art != GRIDFINITY:
        return []
    start, ende = lage.rechteck.spanne(achse)
    lo, hi = start + MIN_FELD_MM, ende - MIN_FELD_MM
    punkte = (_punkte("a", feld_id, start, 1, lo, hi, plan.spiel_mm)
              + _punkte("b", feld_id, ende, -1, lo, hi, plan.spiel_mm))
    return sorted(punkte, key=lambda p: (p.pos, p.seite))


def rasten(pos: float, punkte: list[Rastpunkt], fang_mm: float, frei: bool = False
           ) -> tuple[float, list[Rastpunkt]]:
    """Lage beim Ziehen: ohne `frei` zum nächsten Rastpunkt im Fangbereich, sonst auf ganze mm. Liefert die Lage und
    die Rastpunkte, die genau dort liegen (leer: nicht gerastet, die Wand wird nicht grün)."""
    if not frei and punkte:
        naechster = min(punkte, key=lambda p: abs(p.pos - pos))
        if abs(naechster.pos - pos) <= fang_mm:
            pos = naechster.pos
        else:
            pos = float(round(pos))
    else:
        pos = float(round(pos))
    return pos, [p for p in punkte if abs(p.pos - pos) < 0.05]


def einheiten(laenge: float, spiel: float = WANDSPIEL_MM) -> tuple[int, float]:
    """Ganze Einheiten und Rest in mm für ein Feld dieser Länge."""
    nutzbar = max(0.0, laenge - 2 * spiel)
    n = int(math.floor(nutzbar / EINHEIT_MM + 1e-9))
    return n, max(0.0, runden(nutzbar - n * EINHEIT_MM))


def breite_text(lage: FeldLage, achse: str, spiel: float = WANDSPIEL_MM) -> str:
    """„4 E + 17,5 mm“ für Gridfinity, „frei 120 mm“ für ein freies Feld."""
    laenge = lage.rechteck.laenge(achse)
    if lage.feld.art != GRIDFINITY:
        return tx("schublade.plan.breite_frei", mm=zahl_text(runden(laenge)))
    n, rest = einheiten(laenge, spiel)
    return tx("schublade.plan.breite_einheiten", n=n, rest=zahl_text(rest))


def _vertreter(felder: list[FeldLage], wand: WandLage) -> FeldLage | None:
    """Feld einer Seite für das Etikett: das an der Mitte der Wand."""
    if not felder:
        return None
    q = quer(wand.wand.achse)
    m = wand.mitte[0] if q == X else wand.mitte[1]
    return next((f for f in felder if f.rechteck.spanne(q)[0] - _EPS <= m <= f.rechteck.spanne(q)[1] + _EPS),
                felder[0])


def etikett(plan: Plan, wand_id: str) -> str:
    """„links 4 E + 0 mm | rechts 3 E + 17,5 mm“ (bei einer Wand quer „vorne … | hinten …“)."""
    lage = plan.wand(wand_id)
    a, b = plan.nachbarn(wand_id)
    namen = seiten(lage.wand.achse)
    teile = []
    for name, felder in zip(namen, (a, b)):
        f = _vertreter(felder, lage)
        if f is not None:
            teile.append(tx("schublade.plan.etikett_seite", seite=name,
                            breite=breite_text(f, lage.wand.achse, plan.spiel_mm)))
    return " | ".join(teile)


# Raster je Feld (S41, S41b, S41c)

@dataclass(frozen=True)
class AchsRaster:
    """Raster eines Felds auf einer Achse. `start`, `ende`: Kanten des Felds; die ganzen Einheiten beginnen bei
    `raster_start`. Die Teilzellen liegen zwischen Spiel und Raster."""
    start: float
    ende: float
    spiel: float
    n: int
    rest_anfang: float
    rest_ende: float

    @property
    def laenge(self) -> float:
        return self.ende - self.start

    @property
    def raster_start(self) -> float:
        return self.start + self.spiel + self.rest_anfang

    def teile(self) -> list[tuple[float, float, str]]:
        """(Anfang, Breite, Art) von vorne nach hinten bzw. links nach rechts: Teilzelle, ganze Einheiten, Teilzelle.
        Art GANZ oder TEIL; jeder Rest ist eine Teilzelle (S41a)."""
        teile = []
        p = self.start + self.spiel
        if self.rest_anfang > _EPS:
            teile.append((p, self.rest_anfang, TEIL))
            p += self.rest_anfang
        for _i in range(self.n):
            teile.append((p, EINHEIT_MM, GANZ))
            p += EINHEIT_MM
        if self.rest_ende > _EPS:
            teile.append((p, self.rest_ende, TEIL))
        return teile


def achsraster(start: float, ende: float, ausrichtung: str = MITTIG, spiel: float = WANDSPIEL_MM) -> AchsRaster:
    n, rest = einheiten(ende - start, spiel)
    if ausrichtung == ANFANG or n == 0:         # ohne ganze Einheit ist der Rest ein Stück
        anfang = 0.0
    elif ausrichtung == ENDE:
        anfang = rest
    else:
        anfang = rest / 2
    ende_rest = rest - anfang
    # Mikrofläche: ein Rest unter REST_MIN_MM gäbe nur einen Span von Körper; er bleibt Spiel zur Wand
    if n > 0 and anfang < REST_MIN_MM - _EPS:
        anfang = 0.0
    if n > 0 and ende_rest < REST_MIN_MM - _EPS:
        ende_rest = 0.0
    return AchsRaster(start, ende, spiel, n, anfang, ende_rest)


@dataclass(frozen=True)
class Zelle:
    rechteck: Rechteck
    art: str                    # GANZ oder TEIL
    i: int | None               # ganze Einheit ab 0 von links; None in einer Teilzelle
    j: int | None               # ganze Einheit ab 0 von vorne


@dataclass(frozen=True)
class FeldRaster:
    """Raster eines Gridfinity-Felds. Zellen (i, j) zählen die ganzen Einheiten ab 0 von links und vorne."""
    feld_id: str
    rechteck: Rechteck
    x: AchsRaster
    y: AchsRaster

    @property
    def nx(self) -> int:
        return self.x.n

    @property
    def ny(self) -> int:
        return self.y.n

    def zelle(self, i: int, j: int) -> Rechteck:
        """Rechteck der ganzen Zelle (i, j); ValueError außerhalb des Rasters."""
        if not (0 <= i < self.nx and 0 <= j < self.ny):
            raise ValueError(tx("schublade.plan.zelle_ausserhalb", i=i, j=j, nx=self.nx, ny=self.ny))
        x0, y0 = self.x.raster_start + i * EINHEIT_MM, self.y.raster_start + j * EINHEIT_MM
        return Rechteck(x0, y0, x0 + EINHEIT_MM, y0 + EINHEIT_MM)

    def zellen(self) -> list[Zelle]:
        """Alle Zellen samt Teilzellen."""
        ergebnis = []
        tx, ty = self.x.teile(), self.y.teile()
        i0 = next((k for k, t in enumerate(tx) if t[2] == GANZ), 0)
        j0 = next((k for k, t in enumerate(ty) if t[2] == GANZ), 0)
        for ky, (y, h, art_y) in enumerate(ty):
            for kx, (x, b, art_x) in enumerate(tx):
                art = GANZ if art_x == GANZ and art_y == GANZ else TEIL
                ergebnis.append(Zelle(Rechteck(x, y, x + b, y + h), art,
                                      kx - i0 if art_x == GANZ else None, ky - j0 if art_y == GANZ else None))
        return ergebnis

    def teilzellen_text(self) -> str:
        """„links 8,8 mm, rechts 8,8 mm · vorne 0 mm, hinten 17,5 mm“."""
        teile = []
        for achse, r in ((X, self.x), (Y, self.y)):
            a, b = seiten(achse)
            teile.append(tx("schublade.plan.teilzellen", seite_a=a, rest_a=zahl_text(runden(r.rest_anfang)),
                            seite_b=b, rest_b=zahl_text(runden(r.rest_ende))))
        return " · ".join(teile)


def raster(lage: FeldLage, spiel: float = WANDSPIEL_MM) -> FeldRaster | None:
    """Raster eines Felds; None bei einem freien Feld."""
    if lage.feld.art != GRIDFINITY:
        return None
    r = lage.rechteck
    return FeldRaster(lage.id, r, achsraster(r.x0, r.x1, lage.feld.ausrichtung[X], spiel),
                      achsraster(r.y0, r.y1, lage.feld.ausrichtung[Y], spiel))


# Schublade

def plan_fuer(s: Schublade) -> Plan | None:
    """Plan einer Schublade; None ohne Breite oder Tiefe im Innenmaß. Ohne gespeicherten Plan ein Gridfinity-Feld
    über alles. Ein unlesbarer Plan wird zu diesem Standard (mit Hinweis), ein Plan aus einem neueren Programm
    ebenso, dann aber mit `nur_lesen`."""
    b, t = s.innenmass.breite, s.innenmass.tiefe
    if not b or not t:
        return None
    roh = s.extra.get(SCHLUESSEL)
    if roh is None:
        return Plan(b, t)
    try:
        return Plan.aus_json(roh, b, t)
    except ValueError as fehler:
        plan = Plan(b, t)
        neuer = isinstance(roh, dict) and isinstance(roh.get("format"), int) and roh["format"] > FORMAT
        plan.nur_lesen = neuer
        plan.hinweise.append(tx("schublade.plan.nicht_lesbar_neuer", fehler=fehler) if neuer
                             else tx("schublade.plan.nicht_lesbar", fehler=fehler))
        return plan


def plan_setzen(s: Schublade, plan: Plan) -> None:
    """Plan in die Schublade schreiben (unter "plan" in `extra`)."""
    if plan.nur_lesen:
        raise ValueError(tx("schublade.plan.neuer_unveraendert"))
    s.extra[SCHLUESSEL] = plan.nach_json()
