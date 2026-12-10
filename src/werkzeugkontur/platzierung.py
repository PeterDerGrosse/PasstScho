# SPDX-License-Identifier: GPL-3.0-or-later
"""Einsätze in der Schublade platzieren (Suite S51a, S51b, S52), ohne Qt.

Die Positionen sind die Wahrheit (S51b): Jeder platzierte Einsatz ist ein Eintrag in der Liste `plaetze` seines
Postens (`Posten.extra["plaetze"]`), mit Feld, Zelle und Drehung:

    {"kennung": "…", "anzahl": 3, "plaetze": [{"feld": "f2", "zelle": [1, 0], "drehung": 90}]}

Die Zelle ist die vordere linke ganze Rasterzelle, die der Einsatz einnimmt, gezählt ab 0 von links und vorne im
Raster des Felds (`schubladenplan.FeldRaster`). Die Drehung ist 0, 90, 180 oder 270 Grad gegen den Uhrzeigersinn in
der Draufsicht; bei 90 und 270 tauschen Breite und Tiefe. Schlüssel, die das Programm nicht kennt, bleiben in jedem
Eintrag erhalten.

Anzahl und Plätze: `anzahl` bleibt die Zahl der Exemplare in der Schublade (die Rückwärtssuche zählt weiter nur
sie), es gilt immer `anzahl >= len(plaetze)`. Nicht platzierte Exemplare sind erlaubt. Ein Platz, dessen Feld es
nicht mehr gibt oder das frei geschaltet ist, gilt als nicht platziert, bleibt aber stehen; kommt das Feld zurück
(Rückgängig, wieder Gridfinity), liegt der Einsatz wieder dort. Ein neuer Platz nimmt zuerst einen solchen
verwaisten Eintrag, dann ein nicht platziertes Exemplar; erst wenn alle platziert sind, steigt die Anzahl.

Lage in mm: Der Fuß (`Abdruck.fuss`) sind die ganzen Rasterzellen, die der Einsatz belegt. Der Körper
(`Abdruck.koerper`) ist der Umriss des Bins darüber, ringsum `gridmass.SPIEL_MM / 2` kleiner als der Fuß, dazu der
Überstand je Seite (S28a, Block 62). Ob ein Einsatz über das Raster ragt, prüft der Fuß; Überlappung prüft der
Körper. So ragt ein Überstand über Teilzellen, ohne dass etwas rot wird.

Rot markiert, aber erlaubt (S51a): Überlappung zweier Körper (samt Überstand), Ragen des Fußes über die ganzen
Zellen des Felds, Ragen des Körpers über das Feld (an eine Wand oder den Rand der Schublade, Block 62), zu hoch für
die nutzbare Höhe.

Flache Einsätze (Block 146, Bauart flach) liegen nur in freien Feldern, Gridfinity-Einsätze nur in
Gridfinity-Feldern; beim falschen Typ liefert `einrasten` keinen Platz und nennt den Grund. Ein flacher Platz hat
die Lage seiner vorderen linken Ecke in mm ab der vorderen linken Ecke des Felds (`lage_mm`) und daneben die Zelle
[0, 0], damit ältere Programme den Eintrag lesen können. Er rastet bündig an Feldkanten und an Kanten anderer
Einsätze im Feld, ohne Spiel (Peter: Spiel summiert sich), sonst auf ganze mm; Körper und Fuß sind das Außenmaß.
Passt die Bauart des Einsatzes nicht mehr zum Feld (im Designer umgeschaltet), bleibt der Platz liegen und wird rot
(`BAUART`).

Restmaß (Block 146): `restmasse` misst vom Körper des gewählten Einsatzes in vier Richtungen bis zum nächsten
Hindernis (Feldkante, Wand, anderer Einsatz im Feld), im Gridfinity-Feld dazu die freien ganzen Einheiten, und
liefert je Richtung die Lücke, in die ein neuer Einsatz passt.

Gelb (Warnung, Block 69): Die Unterseite des Überstands passt nicht zum Feld darunter, also eine flache Unterseite
über einer Teilzelle oder ganzen Zelle mit Aufnahmeprofil (hält, verschenkt aber den Sitz). Maßgebend ist, was
unmittelbar neben dem Fuß liegt: an einer Seite am Ende der ganzen Zellen die Teilzelle, sonst eine ganze Zelle. Seit
Block 74 hat jede Teilzelle eine Tasche (S41a); die Warnung zum Fuß über einem Füllstreifen ist entfallen.

Überstand vorschlagen (S28a): `ueberstand_vorschlag` misst je Seite den Abstand vom Körper ohne Überstand bis zur
Wand, zum Rand der Schublade oder zum nächsten Körper (samt dessen Überstand) und zieht `VORSCHLAG_ABSTAND_MM` ab.
Vorgeschlagen wird nur auf Seiten, an denen der Fuß am Ende der ganzen Zellen steht; eine Seite mit freien ganzen
Zellen daneben bleibt für weitere Einsätze. Der Überstand gehört zum Einsatz, nicht zum Platz: Liegt derselbe
Einsatz mehrmals in der Schublade, gilt je Seite des Einsatzes der kleinste Wert aller Plätze.

Standard-Bins sind seit Block 88 Einsätze mit Fächern; die eigene Liste `Schublade.standardbins` und das Füllen
freier Flächen sind mit Block 90 entfallen (alte Einträge wandelt `standardbins_umwandeln` in Einsätze um).
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Callable

from . import gridmass as gm
from . import schubladenplan as sp
from . import sprache
from .schubladen import PLAETZE, Posten, Schublade, posten_setzen
from .sprache import tx

SCHLUESSEL = PLAETZE
DREHUNGEN = (0, 90, 180, 270)
UEBERLAPPUNG = "ueberlappung"           # Befunde eines Platzes
AUSSERHALB = "ausserhalb"
WAND = "wand"                           # Körper samt Überstand ragt über das Feld (Wand oder Rand der Schublade)
ZU_HOCH = "zu_hoch"
FEHLT = "fehlt"                         # Einsatz gibt es nicht mehr: Größe unbekannt, gezeichnet als 1 × 1
FLACH_PROFIL = "flach_profil"           # flacher Überstand über einer Teilzelle oder ganzen Zelle (Warnung)
BAUART = "bauart"                       # Bauart des Einsatzes passt nicht zum Feld (Block 146)
LAGE_MM = "lage_mm"                     # Lage eines flachen Platzes im freien Feld (Block 146)
RESTMASS_MIN_MM = 10.0                  # kürzere Restmaße sind nur Spiel zum Rand und entfallen samt Linie


def befund_texte() -> dict[str, str]:
    """Anzeigetext je Befund eines Platzes (früher die Konstante BEFUND_TEXT)."""
    return {UEBERLAPPUNG: tx("befunde.platzierung.ueberlappung"), AUSSERHALB: tx("befunde.platzierung.ausserhalb"),
            WAND: tx("befunde.platzierung.wand"), ZU_HOCH: tx("befunde.platzierung.zu_hoch"),
            FEHLT: tx("befunde.platzierung.fehlt"), FLACH_PROFIL: tx("befunde.platzierung.flach_profil"),
            BAUART: tx("befunde.platzierung.bauart")}


def __getattr__(name):
    """`BEFUND_TEXT` wie früher, in der aktiven Sprache."""
    if name == "BEFUND_TEXT":
        return befund_texte()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


WARNUNGEN = {FEHLT, FLACH_PROFIL}   # gelb statt rot
SEITEN = gm.SEITEN                      # vorne, rechts, hinten, links: gegen den Uhrzeigersinn, je 90°
VORSCHLAG_ABSTAND_MM = 0.5              # vorgeschlagener Überstand endet so weit vor Wand, Rand oder Nachbar
_EPS = 1e-6


# Plätze im Posten

@dataclass
class Platz:
    """Lage eines Exemplars: Feld, vordere linke ganze Zelle (i, j) und Drehung in Grad. Ein flacher Einsatz im
    freien Feld hat dazu `mm`: Lage der vorderen linken Ecke ab der vorderen linken Ecke des Felds (Block 146);
    i und j sind dann 0."""
    feld: str
    i: int
    j: int
    drehung: int = 0
    extra: dict = field(default_factory=dict)
    mm: tuple[float, float] | None = None

    @property
    def frei(self) -> bool:
        """Platz in einem freien Feld (Lage in mm)?"""
        return self.mm is not None

    def nach_json(self) -> dict:
        d = {**self.extra, "feld": self.feld, "zelle": [self.i, self.j], "drehung": self.drehung}
        if self.mm is not None:
            d[LAGE_MM] = [round(float(self.mm[0]), 3), round(float(self.mm[1]), 3)]
        return d

    @classmethod
    def aus_json(cls, d) -> Platz | None:
        """None, wenn der Eintrag nicht lesbar ist."""
        if not isinstance(d, dict):
            return None
        feld_id, zelle, drehung = d.get("feld"), d.get("zelle"), d.get("drehung", 0)
        if not isinstance(feld_id, str) or not feld_id:
            return None
        if (not isinstance(zelle, list) or len(zelle) != 2
                or any(isinstance(z, bool) or not isinstance(z, int) for z in zelle)):
            return None
        if isinstance(drehung, bool) or not isinstance(drehung, (int, float)) or int(drehung) % 90:
            return None
        lage = d.get(LAGE_MM)
        mm = None
        if lage is not None:
            if (not isinstance(lage, list) or len(lage) != 2
                    or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                           for v in lage)):
                return None
            mm = (float(lage[0]), float(lage[1]))
        return cls(feld_id, zelle[0], zelle[1], int(drehung) % 360,
                   {k: v for k, v in d.items() if k not in ("feld", "zelle", "drehung", LAGE_MM)}, mm)

    def mit(self, **aenderung) -> Platz:
        neu = copy.deepcopy(self)
        for k, v in aenderung.items():
            setattr(neu, k, v)
        return neu


def plaetze(p: Posten) -> list[Platz]:
    """Lesbare Plätze eines Postens in der gespeicherten Reihenfolge; unlesbare fallen weg (beim nächsten
    Schreiben auch aus der Datei)."""
    roh = p.extra.get(SCHLUESSEL)
    if not isinstance(roh, list):
        return []
    return [pl for pl in (Platz.aus_json(d) for d in roh) if pl is not None]


def plaetze_setzen(p: Posten, liste: list[Platz]) -> None:
    """Plätze schreiben; die Anzahl wächst mit, wenn es mehr Plätze als Exemplare sind. Leer: Schlüssel weg."""
    if liste:
        p.extra[SCHLUESSEL] = [pl.nach_json() for pl in liste]
    else:
        p.extra.pop(SCHLUESSEL, None)
    p.anzahl = max(p.anzahl, len(liste))


def _posten(s: Schublade, kennung: str) -> Posten | None:
    return next((p for p in s.einsaetze if p.kennung == kennung), None)


# Größe und Lage in mm

@dataclass(frozen=True)
class Groesse:
    """Größe eines Einsatzes in Rastereinheiten, Gesamthöhe in mm (None: unbekannt), Überstand je Seite in mm auf
    den Seiten des Einsatzes (Block 62) und die Seiten mit flacher Unterseite (Block 69)."""
    breite: int
    tiefe: int
    hoehe: float | None = None
    ueberstand: tuple[tuple[str, float], ...] = ()
    flach: tuple[str, ...] = ()
    flach_mm: tuple[float, float] | None = None     # Bauart flach (Block 146): Außenmaß B × T in mm

    @property
    def ist_flach(self) -> bool:
        return self.flach_mm is not None

    @classmethod
    def aus_daten(cls, daten: dict, hoehe: float | None = None) -> Groesse:
        """Aus der JSON eines Einsatzes (`breite`, `tiefe` in Einheiten, Standard 1). Bauart flach ohne Fächer: Maß
        in mm (`einsatzmodell.flach_aus_json`), Einheiten aufgerundet, ohne Überstand."""
        def einheiten(wert) -> int:
            return int(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool) and wert >= 1 else 1
        if daten.get("bauart") == gm.BAUART_FLACH and daten.get("faecher") is None:
            from .einsatzmodell import flach_aus_json
            _bauart, mass, _hoehe = flach_aus_json(daten)
            b, t = float(mass[0]), float(mass[1])
            return cls(gm.einheiten_fuer(b), gm.einheiten_fuer(t), hoehe, (), (), (b, t))
        roh = daten.get("ueberstand") if isinstance(daten.get("ueberstand"), dict) else {}
        ueberstand = tuple((s, float(roh[s])) for s in SEITEN
                           if isinstance(roh.get(s), (int, float)) and not isinstance(roh.get(s), bool) and roh[s] > 0)
        unten = daten.get("ueberstand_unterseite") if isinstance(daten.get("ueberstand_unterseite"), dict) else {}
        flach = tuple(s for s in SEITEN if unten.get(s) == gm.FLACH)
        return cls(einheiten(daten.get("breite", 1)), einheiten(daten.get("tiefe", 1)), hoehe, ueberstand, flach)


def flach_gedreht(groesse: Groesse, drehung: int) -> set[str]:
    """Seiten der Schublade mit flacher Unterseite des Überstands (gedreht wie `ueberstand_gedreht`)."""
    schritte = (drehung // 90) % 4
    return {SEITEN[(SEITEN.index(seite) + schritte) % 4] for seite in groesse.flach}


def masse(groesse: Groesse, drehung: int) -> tuple[int, int]:
    """Einheiten in x und y nach der Drehung."""
    return (groesse.tiefe, groesse.breite) if drehung % 180 == 90 else (groesse.breite, groesse.tiefe)


def masse_mm(groesse: Groesse, drehung: int) -> tuple[float, float]:
    """Außenmaß des Körpers in mm in x und y nach der Drehung: flach das freie Maß, Gridfinity Einheiten minus Spiel
    samt Überstand."""
    if groesse.flach_mm is not None:
        b, t = groesse.flach_mm
    else:
        u = dict(groesse.ueberstand)
        b = groesse.breite * sp.EINHEIT_MM - gm.SPIEL_MM + u.get("links", 0.0) + u.get("rechts", 0.0)
        t = groesse.tiefe * sp.EINHEIT_MM - gm.SPIEL_MM + u.get("vorne", 0.0) + u.get("hinten", 0.0)
    return (t, b) if drehung % 180 == 90 else (b, t)


def ueberstand_gedreht(groesse: Groesse, drehung: int) -> dict[str, float]:
    """Überstand auf den Seiten der Schublade: Bei 90° gegen den Uhrzeigersinn kommt die Seite vorne des Einsatzes
    nach rechts, rechts nach hinten und so weiter."""
    schritte = (drehung // 90) % 4
    ergebnis = {s: 0.0 for s in SEITEN}
    for seite, wert in groesse.ueberstand:
        ergebnis[SEITEN[(SEITEN.index(seite) + schritte) % 4]] = wert
    return ergebnis


@dataclass(frozen=True)
class Abdruck:
    """Lage eines Platzes im Feld: ganze Zellen ab (i0, j0), `nb` × `nt` Einheiten; `fuss` die Zellen in mm,
    `koerper` der Umriss des Bins samt Überstand in mm; `nx`, `ny` die ganzen Zellen des Felds."""
    feld: str
    i0: int
    j0: int
    nb: int
    nt: int
    nx: int
    ny: int
    fuss: sp.Rechteck
    koerper: sp.Rechteck
    feldrand: sp.Rechteck | None = None      # Rechteck des Felds (Wände und Rand der Schublade)
    ueberstand: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)   # auf den Seiten der Schublade
    frei: bool = False                       # flacher Platz im freien Feld: Fuß und Körper sind das Außenmaß

    @property
    def ausserhalb(self) -> bool:
        if self.frei:
            return False
        return self.i0 < 0 or self.j0 < 0 or self.i0 + self.nb > self.nx or self.j0 + self.nt > self.ny

    @property
    def an_der_wand(self) -> bool:
        """Ragt der Körper samt Überstand über sein Feld, also an eine Wand oder den Rand der Schublade?"""
        r, k = self.feldrand, self.koerper
        if r is None:
            return False
        return (k.x0 < r.x0 - _EPS or k.y0 < r.y0 - _EPS or k.x1 > r.x1 + _EPS or k.y1 > r.y1 + _EPS)

    @property
    def mit_ueberstand(self) -> bool:
        return any(u > 0 for u in self.ueberstand)

    @property
    def grundkoerper(self) -> sp.Rechteck:
        """Körper ohne Überstand (Umriss des Bins über dem Fuß); flach der Körper selbst."""
        if self.frei:
            return self.koerper
        rand = gm.SPIEL_MM / 2
        f = self.fuss
        return sp.Rechteck(f.x0 + rand, f.y0 + rand, f.x1 - rand, f.y1 - rand)

    def zellen(self) -> list[tuple[int, int]]:
        """Belegte ganze Zellen innerhalb des Rasters."""
        return [(i, j) for i in range(max(0, self.i0), min(self.nx, self.i0 + self.nb))
                for j in range(max(0, self.j0), min(self.ny, self.j0 + self.nt))]


def liegt(plan: sp.Plan, platz: Platz) -> bool:
    """Ein Platz zählt als platziert, wenn sein Feld da ist und zur Art des Platzes passt: Zelle im Gridfinity-Feld,
    Lage in mm (Block 146) im freien Feld."""
    lage = plan.feld(platz.feld)
    return lage is not None and lage.feld.art == (sp.FREI if platz.frei else sp.GRIDFINITY)


def abdruck(plan: sp.Plan, platz: Platz, groesse: Groesse) -> Abdruck | None:
    """Lage in mm; None, wenn das Feld fehlt oder nicht zur Art des Platzes passt. Auch außerhalb des Rasters gibt
    es ein Rechteck."""
    lage = plan.feld(platz.feld)
    if lage is None:
        return None
    if platz.frei:
        if lage.feld.art != sp.FREI:
            return None
        r = lage.rechteck
        b, t = masse_mm(groesse, platz.drehung)
        x0, y0 = r.x0 + platz.mm[0], r.y0 + platz.mm[1]
        koerper = sp.Rechteck(x0, y0, x0 + b, y0 + t)
        return Abdruck(platz.feld, 0, 0, 0, 0, 0, 0, koerper, koerper, r, frei=True)
    raster = sp.raster(lage, plan.spiel_mm)
    if raster is None:
        return None
    nb, nt = masse(groesse, platz.drehung)
    x0 = raster.x.raster_start + platz.i * sp.EINHEIT_MM
    y0 = raster.y.raster_start + platz.j * sp.EINHEIT_MM
    fuss = sp.Rechteck(x0, y0, x0 + nb * sp.EINHEIT_MM, y0 + nt * sp.EINHEIT_MM)
    u = ueberstand_gedreht(groesse, platz.drehung)
    rand = gm.SPIEL_MM / 2
    koerper = sp.Rechteck(fuss.x0 + rand - u["links"], fuss.y0 + rand - u["vorne"],
                          fuss.x1 - rand + u["rechts"], fuss.y1 - rand + u["hinten"])
    return Abdruck(platz.feld, platz.i, platz.j, nb, nt, raster.nx, raster.ny, fuss, koerper, lage.rechteck,
                   tuple(u[s] for s in SEITEN))


def ueberlappen(a: sp.Rechteck, b: sp.Rechteck) -> bool:
    """Echte Überlappung; Rechtecke, die sich nur an einer Kante berühren, überlappen nicht."""
    return min(a.x1, b.x1) - max(a.x0, b.x0) > _EPS and min(a.y1, b.y1) - max(a.y0, b.y0) > _EPS


# Einrasten (S51a)

def _rastachse(wert: float, start: float, n_feld: int, n_einsatz: int, griff: float) -> int:
    """Vordere bzw. linke Zelle so, dass der Griffpunkt (Anteil des Einsatzes) möglichst unter der Maus liegt; im
    Raster gehalten, solange der Einsatz hineinpasst. Ist er größer als das Feld, beginnt er an der ersten Zelle."""
    k = math.floor((wert - start) / sp.EINHEIT_MM - griff * n_einsatz + 0.5)
    if n_feld >= n_einsatz:
        return min(max(k, 0), n_feld - n_einsatz)
    return 0


def einrasten(plan: sp.Plan, x: float, y: float, groesse: Groesse, drehung: int = 0,
              griff: tuple[float, float] = (0.5, 0.5), belegt: list[Belegt] | None = None, fang_mm: float = 0.0,
              ausser: tuple[str, int] | None = None) -> tuple[Platz | None, str]:
    """Platz im Feld unter der Maus (x, y in mm). `griff` ist die Stelle des Einsatzes unter der Maus als Anteil von
    Breite und Tiefe nach der Drehung (Mitte beim Hineinziehen). Gridfinity: Die Ecke rastet auf eine ganze Zelle;
    Teilzellen nimmt der Einsatz nicht ein. Flach (Block 146): frei in mm im freien Feld, Fang bündig an Feldkanten
    und an den Körpern in `belegt` (ohne den Platz `ausser`, den man gerade verschiebt) im Umkreis `fang_mm`; 0
    schaltet den Fang ab (Alt). Liefert (None, Grund) außerhalb der Schublade und im Feld der falschen Art."""
    lage = plan.feld_an(x, y)
    if lage is None:
        return None, tx("befunde.platzierung.ausserhalb_schublade")
    if groesse.ist_flach:
        if lage.feld.art != sp.FREI:
            return None, tx("befunde.platzierung.flach_nur_frei")
        return platz_frei(lage, x, y, groesse, drehung, griff, belegt or [], fang_mm, ausser), ""
    raster = sp.raster(lage, plan.spiel_mm)
    if raster is None:
        return None, tx("befunde.platzierung.gridfinity_nur_raster")
    if raster.nx == 0 or raster.ny == 0:
        return None, tx("befunde.platzierung.diesem_feld_keine_ganze")
    nb, nt = masse(groesse, drehung)
    i = _rastachse(x, raster.x.raster_start, raster.nx, nb, griff[0])
    j = _rastachse(y, raster.y.raster_start, raster.ny, nt, griff[1])
    return Platz(lage.id, i, j, drehung % 360), ""


def falscher_typ(plan: sp.Plan, x: float, y: float, groesse: Groesse) -> bool:
    """Liegt unter dem Punkt ein Feld, das die Bauart des Einsatzes nicht annimmt (Block 146)?"""
    lage = plan.feld_an(x, y)
    return lage is not None and (lage.feld.art == sp.FREI) != groesse.ist_flach


def _fang_achse(lo: float, laenge: float, f0: float, f1: float, ziele_lo: list[float], ziele_hi: list[float],
                fang: float) -> float:
    """Anfang auf einer Achse: im Feld gehalten, solange der Einsatz hineinpasst, dann bündig an das nächste Ziel im
    Fangbereich (Anfang an `ziele_lo`, Ende an `ziele_hi`), sonst auf ganze mm ab der Feldkante."""
    def halten(wert: float) -> float:
        return min(max(wert, f0), f1 - laenge) if laenge <= f1 - f0 + _EPS else f0
    lo = halten(lo)
    bester = None
    if fang > 0:
        for ziel in ziele_lo:
            d = ziel - lo
            if abs(d) <= fang and (bester is None or abs(d) < abs(bester)):
                bester = d
        for ziel in ziele_hi:
            d = ziel - (lo + laenge)
            if abs(d) <= fang and (bester is None or abs(d) < abs(bester)):
                bester = d
    if bester is not None:
        return lo + bester
    return halten(f0 + round(lo - f0))


def platz_frei(lage: sp.FeldLage, x: float, y: float, groesse: Groesse, drehung: int = 0,
               griff: tuple[float, float] = (0.5, 0.5), belegt: list[Belegt] | None = None, fang_mm: float = 0.0,
               ausser: tuple[str, int] | None = None) -> Platz:
    """Flacher Platz im freien Feld `lage` mit dem Griffpunkt an (x, y), siehe `einrasten`. Bündig heißt ohne
    Spiel: Kante auf Kante."""
    r = lage.rechteck
    b, t = masse_mm(groesse, drehung)
    andere = [o.abdruck.koerper for o in belegt or [] if o.abdruck.feld == lage.id and o.schluessel != ausser]
    x0 = _fang_achse(x - griff[0] * b, b, r.x0, r.x1, [r.x0] + [k.x1 for k in andere] + [k.x0 for k in andere],
                     [r.x1] + [k.x0 for k in andere] + [k.x1 for k in andere], fang_mm)
    y0 = _fang_achse(y - griff[1] * t, t, r.y0, r.y1, [r.y0] + [k.y1 for k in andere] + [k.y0 for k in andere],
                     [r.y1] + [k.y0 for k in andere] + [k.y1 for k in andere], fang_mm)
    return Platz(lage.id, 0, 0, drehung % 360, mm=(round(x0 - r.x0, 3), round(y0 - r.y0, 3)))


def fanglinien(b: Belegt, belegt: list[Belegt]) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Hilfslinien für einen flachen Platz: je Kante, die mit einer Kante eines anderen Körpers im Feld fluchtet,
    eine Linie über beide (Feldkanten nicht)."""
    if not b.abdruck.frei:
        return []
    k = b.abdruck.koerper
    linien = set()
    for o in belegt:
        if o.schluessel == b.schluessel or o.abdruck.feld != b.abdruck.feld:
            continue
        a = o.abdruck.koerper
        for x in (k.x0, k.x1):
            if any(abs(x - w) < 1e-3 for w in (a.x0, a.x1)):
                linien.add(((round(x, 3), round(min(k.y0, a.y0), 3)), (round(x, 3), round(max(k.y1, a.y1), 3))))
        for y in (k.y0, k.y1):
            if any(abs(y - w) < 1e-3 for w in (a.y0, a.y1)):
                linien.add(((round(min(k.x0, a.x0), 3), round(y, 3)), (round(max(k.x1, a.x1), 3), round(y, 3))))
    return sorted(linien)


def griff_an(abdr: Abdruck, x: float, y: float) -> tuple[float, float]:
    """Stelle eines Punkts im Fuß als Anteil (für das Verschieben mit gleichem Griff)."""
    f = abdr.fuss
    return ((x - f.x0) / f.breite if f.breite else 0.5, (y - f.y0) / f.tiefe if f.tiefe else 0.5)


def gedreht(plan: sp.Plan, platz: Platz, groesse: Groesse, schritt: int = 90) -> Platz:
    """Um 90° weiter gedreht. Die vordere linke Zelle bleibt, solange der Einsatz so ins Raster passt; sonst rückt er
    so weit zurück, dass er passt."""
    neu = platz.mit(drehung=(platz.drehung + schritt) % 360)
    lage = plan.feld(platz.feld)
    if platz.frei:                      # flach: vordere linke Ecke bleibt, im Feld gehalten (Block 146)
        if lage is not None:
            b, t = masse_mm(groesse, neu.drehung)
            r = lage.rechteck
            mx, my = platz.mm
            if b <= r.breite + _EPS:
                mx = max(0.0, min(mx, r.breite - b))
            if t <= r.tiefe + _EPS:
                my = max(0.0, min(my, r.tiefe - t))
            neu.mm = (round(mx, 3), round(my, 3))
        return neu
    raster = sp.raster(lage, plan.spiel_mm) if lage is not None else None
    if raster is not None:
        nb, nt = masse(groesse, neu.drehung)
        if raster.nx >= nb and platz.i >= 0:
            neu.i = min(neu.i, raster.nx - nb)
        if raster.ny >= nt and platz.j >= 0:
            neu.j = min(neu.j, raster.ny - nt)
    return neu


# Belegung und Prüfungen

@dataclass
class Belegt:
    """Ein platzierter Einsatz: Posten (Kennung), Index in seiner Liste `plaetze`, Platz, Lage und Befunde."""
    kennung: str
    index: int
    platz: Platz
    groesse: Groesse
    abdruck: Abdruck
    befunde: set[str] = field(default_factory=set)

    @property
    def schluessel(self) -> tuple[str, int]:
        return self.kennung, self.index

    @property
    def rot(self) -> bool:
        return bool(self.befunde - WARNUNGEN)

    @property
    def gelb(self) -> bool:
        """Nur Warnungen (fehlender Einsatz, Unterseite des Überstands passt nicht zum Feld)."""
        return not self.rot and bool(self.befunde & WARNUNGEN)


GroesseVon = Callable[[str], "Groesse | None"]


def belegung(s: Schublade, plan: sp.Plan, groesse_von: GroesseVon) -> list[Belegt]:
    """Alle platzierten Einsätze mit Lage und Befunden. `groesse_von(kennung)` liefert die Größe, None für einen
    fehlenden Einsatz (er wird als 1 × 1 gezeichnet und gelb markiert)."""
    ergebnis: list[Belegt] = []
    for p in s.einsaetze:
        g = groesse_von(p.kennung)
        fehlt = g is None
        g = g or Groesse(1, 1)
        for index, pl in enumerate(plaetze(p)):
            a = abdruck(plan, pl, g)
            if a is None:
                continue
            befunde = {FEHLT} if fehlt else set()
            if a.ausserhalb:
                befunde.add(AUSSERHALB)
            if a.an_der_wand:
                befunde.add(WAND)
            grenze = s.innenmass.hoehe
            if grenze is not None and g.hoehe is not None and g.hoehe > grenze + 1e-9:
                befunde.add(ZU_HOCH)
            if not fehlt and g.ist_flach != pl.frei:
                befunde.add(BAUART)
            if not fehlt and not a.frei:
                befunde |= unterseite_befunde(plan, a, flach_gedreht(g, pl.drehung))
            ergebnis.append(Belegt(p.kennung, index, pl, g, a, befunde))
    for n, a in enumerate(ergebnis):
        for b in ergebnis[n + 1:]:
            if ueberlappen(a.abdruck.koerper, b.abdruck.koerper):
                a.befunde.add(UEBERLAPPUNG)
                b.befunde.add(UEBERLAPPUNG)
    return ergebnis


def befund_text(b: Belegt) -> str:
    texte = befund_texte()
    return tx("befunde.trenner").join(texte[k] for k in (FEHLT, BAUART, UEBERLAPPUNG, AUSSERHALB, WAND,
                                                         ZU_HOCH, FLACH_PROFIL) if k in b.befunde)


def unter_ueberstand(plan: sp.Plan, a: Abdruck, seite: str) -> str | None:
    """Was neben dem Fuß auf der Seite `seite` der Schublade unter dem Überstand liegt: `schubladenplan.GANZ`,
    `TEIL` oder None (nichts: am Rand ohne Rest, außerhalb des Rasters oder freies Feld)."""
    lage = plan.feld(a.feld)
    raster = sp.raster(lage, plan.spiel_mm) if lage is not None else None
    if raster is None or a.ausserhalb:
        return None
    achse = raster.x if seite in ("links", "rechts") else raster.y
    anfang = a.i0 if seite in ("links", "rechts") else a.j0
    laenge = a.nb if seite in ("links", "rechts") else a.nt
    am_anfang = seite in ("links", "vorne")
    if (anfang > 0) if am_anfang else (anfang + laenge < achse.n):
        return sp.GANZ
    rest = achse.rest_anfang if am_anfang else achse.rest_ende
    return sp.TEIL if rest > _EPS else None


def unterseite_befunde(plan: sp.Plan, a: Abdruck, flach: set[str]) -> set[str]:
    """Warnungen zur Unterseite des Überstands (Block 69): flach über einer Teilzelle oder ganzen Zelle, wenn dort
    ein Fuß möglich wäre (`gridmass.fuss_im_ueberstand`); unter 1,75 mm Überstand gibt es auch mit „Fuß“ keinen."""
    befunde = set()
    for seite, u in zip(SEITEN, a.ueberstand):
        if (seite in flach and gm.fuss_im_ueberstand(u)
                and unter_ueberstand(plan, a, seite) in (sp.TEIL, sp.GANZ)):
            befunde.add(FLACH_PROFIL)
    return befunde


# Überstand vorschlagen (S28a)

def _abstand_seite(k: sp.Rechteck, seite: str, hindernis: sp.Rechteck) -> float | None:
    """Freier Weg vom Rechteck `k` auf der Seite der Schublade `seite` bis zum Hindernis; None, wenn das Hindernis
    nicht in diese Richtung vor dem Rechteck liegt (Spannen quer dazu überlappen sich nicht echt)."""
    if seite in ("rechts", "links"):
        if min(k.y1, hindernis.y1) - max(k.y0, hindernis.y0) <= _EPS:
            return None
        weg = hindernis.x0 - k.x1 if seite == "rechts" else k.x0 - hindernis.x1
    else:
        if min(k.x1, hindernis.x1) - max(k.x0, hindernis.x0) <= _EPS:
            return None
        weg = hindernis.y0 - k.y1 if seite == "hinten" else k.y0 - hindernis.y1
    return weg if weg > -_EPS else None


def ueberstand_platz(b: Belegt, alle: list[Belegt]) -> dict[str, float]:
    """Vorschlag je Seite der Schublade für einen Platz: Weg vom Körper ohne Überstand bis zur Wand (Rand des Felds)
    oder zum nächsten Körper samt Überstand, minus VORSCHLAG_ABSTAND_MM, abgerundet auf 0,1 mm, höchstens
    `gridmass.UEBERSTAND_MAX_MM`. 0 auf Seiten, an denen noch ganze Zellen des Felds frei liegen, und bei weniger
    als 0,1 mm."""
    a = b.abdruck
    if a.frei or b.groesse.ist_flach:                   # flach ohne Überstand (Block 146)
        return {seite: 0.0 for seite in SEITEN}
    k, rand = a.grundkoerper, a.feldrand
    am_ende = {"links": a.i0 <= 0, "rechts": a.i0 + a.nb >= a.nx, "vorne": a.j0 <= 0, "hinten": a.j0 + a.nt >= a.ny}
    ergebnis = {}
    for seite in SEITEN:
        if not am_ende[seite] or rand is None:
            ergebnis[seite] = 0.0
            continue
        wege = [{"rechts": rand.x1 - k.x1, "links": k.x0 - rand.x0, "hinten": rand.y1 - k.y1,
                 "vorne": k.y0 - rand.y0}[seite]]
        for andere in alle:
            if andere is b or andere.abdruck.feld != a.feld:
                continue
            weg = _abstand_seite(k, seite, andere.abdruck.koerper)
            if weg is not None:
                wege.append(weg)
        wert = math.floor((min(wege) - VORSCHLAG_ABSTAND_MM) * 10 + 1e-6) / 10
        ergebnis[seite] = min(max(wert, 0.0), gm.UEBERSTAND_MAX_MM) if wert >= 0.1 else 0.0
    return ergebnis


def _auf_einsatz(werte: dict[str, float], drehung: int) -> dict[str, float]:
    """Seiten der Schublade zurück auf die Seiten des Einsatzes (Umkehrung von `ueberstand_gedreht`)."""
    schritte = (drehung // 90) % 4
    return {s: werte[SEITEN[(SEITEN.index(s) + schritte) % 4]] for s in SEITEN}


def ueberstand_vorschlag(belegt: list[Belegt], kennung: str) -> dict[str, float] | None:
    """Vorschlag je Seite des Einsatzes für alle seine Plätze in der Schublade: je Seite der kleinste Wert, damit
    jedes Exemplar passt. None, wenn der Einsatz nicht platziert ist."""
    eigene = [b for b in belegt if b.kennung == kennung]
    if not eigene or eigene[0].groesse.ist_flach:       # flach hat keinen Überstand (Block 146)
        return None
    vorschlag = None
    for b in eigene:
        werte = _auf_einsatz(ueberstand_platz(b, belegt), b.platz.drehung)
        vorschlag = werte if vorschlag is None else {s: min(vorschlag[s], werte[s]) for s in SEITEN}
    return vorschlag


# Restmaß und Lücke (Block 146)

@dataclass(frozen=True)
class Restmass:
    """Freier Weg vom Körper eines Einsatzes auf der Seite `seite` der Schublade bis zum nächsten Hindernis.
    `linie` ist die Maßlinie in mm, `luecke` das freie Rechteck dahinter (quer so breit, bis links und rechts bzw.
    vorne und hinten etwas im Weg ist). Im Gridfinity-Feld: `einheiten` freie ganze Zellen in dieser Richtung und
    `luecke_einheiten` (Breite, Tiefe) des freien Zellblocks, sonst None."""
    seite: str
    mm: float
    linie: tuple[tuple[float, float], tuple[float, float]]
    luecke: sp.Rechteck
    einheiten: int | None = None
    luecke_einheiten: tuple[int, int] | None = None
    frei: bool = True                   # im freien Feld (flacher Einsatz), sonst im Gridfinity-Feld

    @property
    def flach(self) -> bool:
        return self.frei


def _quer_spanne(rand: sp.Rechteck, hindernisse: list[sp.Rechteck], streifen: sp.Rechteck, achse: str,
                 lo: float, hi: float) -> tuple[float, float]:
    """Quer zur Richtung: von [lo, hi] nach beiden Seiten bis zum nächsten Hindernis, das den Streifen (Lücke in
    Richtung) echt überlappt, höchstens bis zum Feldrand. `achse` ist die Querachse."""
    unten, oben = (rand.x0, rand.x1) if achse == sp.X else (rand.y0, rand.y1)
    for h in hindernisse:
        if achse == sp.X:
            ueber = min(h.y1, streifen.y1) - max(h.y0, streifen.y0) > _EPS
            h0, h1 = h.x0, h.x1
        else:
            ueber = min(h.x1, streifen.x1) - max(h.x0, streifen.x0) > _EPS
            h0, h1 = h.y0, h.y1
        if not ueber:
            continue
        if h1 <= lo + _EPS:
            unten = max(unten, h1)
        elif h0 >= hi - _EPS:
            oben = min(oben, h0)
    return unten, oben


def _freie_zellen(b: Belegt, alle: list[Belegt], seite: str) -> tuple[int, tuple[int, int]] | None:
    """Gridfinity: freie ganze Zellen ab dem Fuß in Richtung `seite` (über alle Zeilen bzw. Spalten des Einsatzes)
    und der freie Block (Breite, Tiefe in Einheiten), quer erweitert, solange die ganze Reihe frei ist."""
    a = b.abdruck
    if a.frei or a.ausserhalb:
        return None
    besetzt = {z for o in alle if o.schluessel != b.schluessel and o.abdruck.feld == a.feld
               for z in o.abdruck.zellen()}

    def frei(zellen) -> bool:
        return all(0 <= i < a.nx and 0 <= j < a.ny and (i, j) not in besetzt for i, j in zellen)
    waagrecht = seite in ("links", "rechts")
    schritt = 1 if seite in ("rechts", "hinten") else -1
    if waagrecht:
        reihe = list(range(a.j0, a.j0 + a.nt))
        start = a.i0 + a.nb if schritt > 0 else a.i0 - 1
    else:
        reihe = list(range(a.i0, a.i0 + a.nb))
        start = a.j0 + a.nt if schritt > 0 else a.j0 - 1
    weg = []
    k = start
    while frei([(k, q) for q in reihe] if waagrecht else [(q, k) for q in reihe]):
        weg.append(k)
        k += schritt
    if not weg:
        return 0, (0, 0)
    lo, hi = reihe[0], reihe[-1]
    while frei([(w, lo - 1) for w in weg] if waagrecht else [(lo - 1, w) for w in weg]):
        lo -= 1
    while frei([(w, hi + 1) for w in weg] if waagrecht else [(hi + 1, w) for w in weg]):
        hi += 1
    quer = hi - lo + 1
    return len(weg), ((len(weg), quer) if waagrecht else (quer, len(weg)))


def restmasse(b: Belegt, alle: list[Belegt], min_mm: float = RESTMASS_MIN_MM) -> list[Restmass]:
    """Restmaße des Einsatzes `b` in den vier Richtungen (Reihenfolge `SEITEN`), gemessen vom Körper bis zur
    Feldkante oder zum Körper eines anderen Einsatzes im selben Feld. Restmaße unter `min_mm` entfallen (nur Spiel
    zum Rand)."""
    a = b.abdruck
    k, rand = a.koerper, a.feldrand
    if rand is None:
        return []
    hindernisse = [o.abdruck.koerper for o in alle if o.schluessel != b.schluessel and o.abdruck.feld == a.feld]
    ergebnis = []
    for seite in SEITEN:
        wege = [{"rechts": rand.x1 - k.x1, "links": k.x0 - rand.x0, "hinten": rand.y1 - k.y1,
                 "vorne": k.y0 - rand.y0}[seite]]
        for h in hindernisse:
            weg = _abstand_seite(k, seite, h)
            if weg is not None:
                wege.append(weg)
        d = max(0.0, min(wege))
        if d < min_mm - _EPS:
            continue
        if seite in ("links", "rechts"):
            x0, x1 = (k.x1, k.x1 + d) if seite == "rechts" else (k.x0 - d, k.x0)
            ym = (max(k.y0, rand.y0) + min(k.y1, rand.y1)) / 2
            linie = ((x0, ym), (x1, ym))
            y0, y1 = _quer_spanne(rand, hindernisse, sp.Rechteck(x0, k.y0, x1, k.y1), sp.Y, k.y0, k.y1)
            luecke = sp.Rechteck(x0, y0, x1, y1)
        else:
            y0, y1 = (k.y1, k.y1 + d) if seite == "hinten" else (k.y0 - d, k.y0)
            xm = (max(k.x0, rand.x0) + min(k.x1, rand.x1)) / 2
            linie = ((xm, y0), (xm, y1))
            x0, x1 = _quer_spanne(rand, hindernisse, sp.Rechteck(k.x0, y0, k.x1, y1), sp.X, k.x0, k.x1)
            luecke = sp.Rechteck(x0, y0, x1, y1)
        zellen = None if a.frei else _freie_zellen(b, alle, seite)
        ergebnis.append(Restmass(seite, round(d, 3), linie, luecke, None if zellen is None else zellen[0],
                                 None if zellen is None or not zellen[0] else zellen[1], a.frei))
    return ergebnis


def luecke_mass(r: Restmass) -> tuple[float, float] | tuple[int, int] | None:
    """Maß eines neuen Einsatzes für die Lücke, ohne Abzug für Spiel (Peter, Block 146): flach (B, T) in mm, auf
    0,1 mm abgerundet; Gridfinity (B, T) in Einheiten. None, wenn nichts hineinpasst (flach unter
    `gridmass.FLACH_MIN_MM`, Gridfinity keine ganze Zelle)."""
    if not r.flach:
        return r.luecke_einheiten
    b = math.floor(r.luecke.breite * 10 + 1e-6) / 10
    t = math.floor(r.luecke.tiefe * 10 + 1e-6) / 10
    if min(b, t) < gm.FLACH_MIN_MM - _EPS:
        return None
    return min(b, gm.FLACH_MAX_MM), min(t, gm.FLACH_MAX_MM)


def platziert(s: Schublade, plan: sp.Plan | None, kennung: str) -> int:
    """Wie viele Exemplare des Einsatzes in der Schublade auf einem Platz liegen."""
    p = _posten(s, kennung)
    if p is None or plan is None:
        return 0
    return sum(1 for pl in plaetze(p) if liegt(plan, pl))


def zaehlung(s: Schublade, plan: sp.Plan | None, kennung: str) -> tuple[int, int]:
    """(platziert, Anzahl)."""
    p = _posten(s, kennung)
    return platziert(s, plan, kennung), (p.anzahl if p is not None else 0)


def zaehl_text(n: int, m: int) -> str:
    """„2 von 3 platziert“."""
    return tx("befunde.platzierung.platziert", n=n, m=m)


def freie_flaeche(plan: sp.Plan, belegt: list[Belegt]) -> dict[str, tuple[int, int]]:
    """Je Gridfinity-Feld (frei, ganze Zellen): ganze Zellen, auf denen kein Einsatz steht (S52). Jede Zelle zählt
    einmal, auch wenn sich Einsätze darauf überlappen."""
    ergebnis = {}
    for lage in plan.felder():
        raster = sp.raster(lage, plan.spiel_mm)
        if raster is None:
            continue
        besetzt = {z for b in belegt if b.abdruck.feld == lage.id for z in b.abdruck.zellen()}
        gesamt = raster.nx * raster.ny
        ergebnis[lage.id] = (gesamt - len(besetzt), gesamt)
    return ergebnis


def frei_text(frei: int, gesamt: int) -> str:
    """„12 von 20 E frei“."""
    return tx("befunde.platzierung.frei", frei=frei, gesamt=gesamt)


# Änderungen an der Schublade

def hinzufuegen(s: Schublade, plan: sp.Plan, kennung: str, platz: Platz, verwaiste: bool = True) -> int:
    """Exemplar auf einen Platz legen und dessen Index liefern. Der Platz ersetzt zuerst einen verwaisten Eintrag
    (Feld fehlt oder frei), dann kommt er dazu; die Anzahl steigt erst, wenn alle Exemplare platziert sind.
    `verwaiste` False: immer ein neues Exemplar."""
    p = _posten(s, kennung)
    if p is None:
        p = Posten(kennung, 0)
        s.einsaetze.append(p)
    liste = plaetze(p)
    index = next((k for k, pl in enumerate(liste) if not liegt(plan, pl)), None) if verwaiste else None
    if index is None:
        liste.append(platz)
        index = len(liste) - 1
        if not verwaiste:
            p.anzahl += 1                   # neues Exemplar, auch wenn noch nicht platzierte da sind
    else:
        liste[index] = platz
    plaetze_setzen(p, liste)
    return index


def setzen(s: Schublade, kennung: str, index: int, platz: Platz) -> None:
    """Platz eines Exemplars ändern (Verschieben, Drehen)."""
    p = _posten(s, kennung)
    liste = plaetze(p) if p is not None else []
    if not 0 <= index < len(liste):
        raise ValueError(tx("befunde.platzierung.diesen_platz_gibt_nicht"))
    liste[index] = platz
    plaetze_setzen(p, liste)


def raeumen(s: Schublade, kennung: str, index: int) -> None:
    """Platz räumen: Das Exemplar bleibt in der Schublade, nur nicht mehr platziert (Anzahl bleibt)."""
    p = _posten(s, kennung)
    liste = plaetze(p) if p is not None else []
    if not 0 <= index < len(liste):
        raise ValueError(tx("befunde.platzierung.diesen_platz_gibt_nicht"))
    del liste[index]
    plaetze_setzen(p, liste)


def herausnehmen(s: Schublade, kennung: str, index: int) -> None:
    """Exemplar ganz aus der Schublade nehmen: Platz weg und Anzahl eins weniger (bei 0 fällt die Zeile weg)."""
    raeumen(s, kennung, index)
    p = _posten(s, kennung)
    posten_setzen(s.einsaetze, kennung, p.anzahl - 1)


def hoehe_text(g: Groesse) -> str:
    return "–" if g.hoehe is None else tx("befunde.platzierung.hoehe_mm", hoehe=sprache.zahl(round(g.hoehe, 1), 1,
                                                                                             kuerzen=True))
