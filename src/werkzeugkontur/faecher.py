# SPDX-License-Identifier: GPL-3.0-or-later
"""Fächer eines Einsatzes (Suite S51, S52a, Block 88): Bin mit hohlem Innenraum bis zum Boden, geteilt durch
Trennwände. Ohne Qt und ohne build123d.

Ein Einsatz mit Fächern (`Einsatz.faecher` gesetzt) ist der frühere Standard-Bin: keine Werkzeuge oder Griffmulden,
keine Fase, kein sparender Boden. Formen, Texte und Codes im Fach regelt seit Block 136 `faecher_elemente`. Der Innenraum ist der Außenumriss samt Überstand
(`Einsatz.koerper_rahmen`, Block 127: die Fächer wachsen in den Überstand) minus `gridmass.BIN_WAND_MM` je Seite, mit
dem Eckradius `ECKRADIUS_MM − BIN_WAND_MM`, vom Boden (`Einsatz.boden_mm` über dem Fußprofil) bis zur Wandoberkante.
Ohne Überstand liegt er mittig um den Ursprung, mit Überstand entsprechend verschoben. Ein zweifarbiger Boden ist eine
Farbschicht unter dem ganzen Fachboden (`farbschicht_bereich`).

Die Wände stehen als Guillotine-Baum im `Faecherplan`, demselben Baum wie im Schubladenplaner (`schubladenplan.Plan`):
Koordinaten in mm, Ursprung in der Innenecke vorne links, Größe gleich dem Innenmaß. Eine Wand liegt mit ihrer
Mittellinie auf `pos` und ist `wanddicke(plan)` dick (Standard `gridmass.TRENNWAND_MM`, Block 140 einstellbar); ein
Fach reicht also bis zur Mittellinie seiner Wände. Ein Radius (`wandradius`, Block 140) rundet die senkrechten Kanten
an jedem Stoß zweier Wände bzw. einer Wand mit der Außenwand (`zwickel`).
Zwei Mittellinien bzw. Mittellinie und Innenrand liegen mindestens `gridmass.FACH_MIN_MM` auseinander. Mit Lippe
enden die Trennwände `TRENNWAND_UNTER_LIPPE_MM` unter der Wandoberkante, damit ein gestapelter Bin aufsitzt.

In der Datei des Einsatzes steht der Plan unter "faecher", nur wenn er gesetzt ist (ohne Spiel und Grundplatte, die
nur der Planer braucht). Das Innenmaß wird beim Lesen aus Breite und Tiefe des Einsatzes hineingereicht.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np

from . import gridmass as gm
from . import schubladenplan as sp
from . import sprache
from .sprache import tx

SCHLUESSEL = "faecher"
MAX_FAECHER = 10                 # je Richtung beim gleichmäßigen Teilen
FARBSCHICHT_UEBER_MM = 0.5       # Prisma der Farbschicht ragt so weit in den leeren Innenraum


class Faecherplan(sp.Plan):
    """Wände und Fächer im Innenraum eines Bins. Wie `schubladenplan.Plan`, aber mit kleinerem Mindestmaß und ohne
    Spiel und Grundplatte in der Datei. Felder haben die Art „frei“."""

    min_feld_mm = gm.FACH_MIN_MM

    def nach_json(self) -> dict:
        return {**self.extra, "format": sp.FORMAT, "naechste": self.naechste, "wurzel": self.wurzel.nach_json()}

    def __eq__(self, other) -> bool:
        if not isinstance(other, Faecherplan):
            return NotImplemented
        return (self.breite, self.tiefe, self.nach_json()) == (other.breite, other.tiefe, other.nach_json())

    __hash__ = None

    @classmethod
    def leer(cls, breite: float, tiefe: float) -> Faecherplan:
        """Ein Fach über den ganzen Innenraum."""
        return cls(float(breite), float(tiefe), sp.Feld("f1", sp.FREI))


def innenmass(einsatz) -> tuple[float, float]:
    """Breite und Tiefe des Innenraums in mm (Außenumriss samt Überstand minus zweimal die Wand, Block 127)."""
    r = innenraum(einsatz)
    return r.breite, r.tiefe


def innenraum(einsatz) -> sp.Rechteck:
    """Innenraum im Koordinatensystem des Bins als achsparalleles Rechteck: der Außenumriss samt Überstand
    (`koerper_rahmen`) um die Wand eingerückt, ohne Überstand mittig um den Ursprung. Die Ecken sind mit
    `ECKRADIUS_MM − BIN_WAND_MM` gerundet."""
    x0, y0, x1, y1 = einsatz.koerper_rahmen
    w = gm.BIN_WAND_MM
    return sp.Rechteck(x0 + w, y0 + w, x1 - w, y1 - w)


# Bezug der Lagen im Plan, nur bei einem Einsatz mit Überstand in der Datei: „rahmen“ = Innenecke des Umrisses samt
# Überstand (Block 127). Fehlt die Angabe, ist die Datei älter; dort bezog sich der Plan auf den Innenraum ohne
# Überstand (mittig), auch wenn ein Überstand gespeichert war (etwa aus „Überstand vorschlagen …“ im Planer)
BEZUG_SCHLUESSEL = "bezug"
BEZUG_RAHMEN = "rahmen"


def plan_nach_json(einsatz) -> dict:
    """Plan der Fächer für die Datei des Einsatzes; mit Überstand samt `BEZUG_SCHLUESSEL`."""
    d = einsatz.faecher.nach_json()
    if einsatz.mit_ueberstand:
        d[BEZUG_SCHLUESSEL] = BEZUG_RAHMEN
    return d


def plan_aus_json(roh: dict, einsatz) -> Faecherplan:
    """Plan der Fächer aus der Datei, auf das Innenmaß des Einsatzes (Überstand und Größe schon gesetzt). Eine ältere
    Datei mit Überstand, aber ohne `BEZUG_SCHLUESSEL`, hat die Lagen ab dem Innenraum ohne Überstand; der Plan wird
    mit diesem Maß gelesen und mit `plan_verschieben` auf den Innenraum samt Überstand gebracht. Die Wände bleiben
    im Bin, wo sie waren, auch bei gleich geteilten Fächern (gebaut wurde der Bin damals ohne Überstand)."""
    roh = dict(roh)
    bezug = roh.pop(BEZUG_SCHLUESSEL, None)
    neu = innenraum(einsatz)
    if bezug == BEZUG_RAHMEN or not einsatz.mit_ueberstand:
        return Faecherplan.aus_json(roh, neu.breite, neu.tiefe)
    b, t = einsatz.aussen_mm
    w = gm.BIN_WAND_MM
    alt = sp.Rechteck(-b / 2 + w, -t / 2 + w, b / 2 - w, t / 2 - w)
    plan = plan_verschieben(Faecherplan.aus_json(roh, alt.breite, alt.tiefe), alt, neu, gleich_neu=False)
    plan.hinweise = []
    return plan


def plan_verschieben(plan: Faecherplan, alt: sp.Rechteck, neu: sp.Rechteck, gleich_neu: bool = True
                     ) -> Faecherplan:
    """Plan auf einen anderen Innenraum bringen (Überstand geändert, Block 127), ohne dass die Wände im Bin wandern:
    Die Lagen verschieben sich genau um die Änderung der Innenecke vorne links (ohne Rundung), dann gilt das neue
    Innenmaß. Wände, die nicht mehr hineinpassen, fallen weg; ein Hinweis im Plan nennt ihre Zahl. War der Plan
    gleich geteilt, wird der neue Innenraum wieder gleich geteilt, mit so vielen Fächern je Richtung, wie noch
    hineinpassen (dann mit Hinweis); mit `gleich_neu` False bleiben auch dort die Wände stehen. Liefert eine Kopie,
    der Plan bleibt unverändert."""
    gleich = gleich_geteilt(plan) if gleich_neu else None
    if gleich is not None:
        x, y = gleich
        w = wanddicke(plan)
        nx = next(n for n in range(x, 0, -1) if _passt(neu.breite, n, w))
        ny = next(n for n in range(y, 0, -1) if _passt(neu.tiefe, n, w))
        ergebnis = gleich_teilen(neu.breite, neu.tiefe, nx, ny, w)
        ergebnis.extra = copy.deepcopy(plan.extra)      # Stärke und Radius der Wände (Block 140) bleiben
        ergebnis.hinweise = list(plan.hinweise)
        # Scoops (Block 136) bleiben an den Fächern, deren Kennung es noch gibt; die übrigen nennt ein Hinweis
        weg = 0
        for f in plan.felder():
            s = scoop(plan, f.id)
            if s is None:
                continue
            if ergebnis.feld(f.id) is not None:
                _scoop_schreiben(ergebnis.feld(f.id).feld, s)
            else:
                weg += 1
        if weg:
            ergebnis.hinweise.append(tx("befunde.scoop.weg_neu_geteilt", n=weg))
        if (nx, ny) != (x, y):
            ergebnis.hinweise.append(tx("befunde.faecher.neu_gleich_geteilt", x=nx, y=ny, x_alt=x, y_alt=y))
        return ergebnis
    kopie = plan.kopie()
    dx, dy = alt.x0 - neu.x0, alt.y0 - neu.y0
    if abs(dx) > 1e-9 or abs(dy) > 1e-9:
        for lage in kopie.waende():
            lage.wand.pos = round(lage.wand.pos + (dx if lage.wand.achse == sp.X else dy), 9)
    vorher, waende = len(kopie.hinweise), len(kopie.waende())
    kopie.breite, kopie.tiefe = float(neu.breite), float(neu.tiefe)
    kopie.normalisieren()
    # die Hinweise von `normalisieren` nennen die verschobene Lage (auch negativ); hier nur die Zahl
    del kopie.hinweise[vorher:]
    weg = waende - len(kopie.waende())
    if weg:
        kopie.hinweise.append(tx("befunde.faecher.waende_fallen_weg", n=weg))
    return kopie


def _passt(laenge: float, n: int, wand_mm: float = gm.TRENNWAND_MM) -> bool:
    """Lassen sich `n` gleiche Fächer in die Länge teilen (wie `gleich_teilen`, quer ein Fach)?"""
    try:
        gleich_teilen(laenge, laenge, n, 1, wand_mm)
    except ValueError:
        return False
    return True


def eckradius_mm() -> float:
    return gm.ECKRADIUS_MM - gm.BIN_WAND_MM


def plan_fuer(einsatz) -> Faecherplan | None:
    """Plan der Fächer auf das aktuelle Innenmaß gebracht; passt er nicht mehr, eine angepasste Kopie (Wände, die
    nicht hineinpassen, fallen weg). Der Einsatz bleibt unverändert."""
    plan = einsatz.faecher
    if plan is None:
        return None
    b, t = innenmass(einsatz)
    if abs(plan.breite - b) > 1e-9 or abs(plan.tiefe - t) > 1e-9:
        plan = plan.kopie()
        plan.groesse_setzen(b, t)
    return plan


def gleich_teilen(breite: float, tiefe: float, x: int, y: int, wand_mm: float | None = None,
                  radius_mm: float | None = None) -> Faecherplan:
    """Plan mit `x` × `y` gleichen Fächern: erst längs der Breite in Spalten, dann jede Spalte in der Tiefe. Die Fächer
    sind gleich breit abzüglich der Trennwände (wie beim alten Standard-Bin), die Lagen auf 0,1 mm gerundet.
    `wand_mm` und `radius_mm` (Block 140): Stärke und Radius der Trennwände, ohne Angabe der Standard."""
    for n in (x, y):
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_FAECHER:
            raise ValueError(tx("befunde.faecher.faecher_je_richtung_zwischen", max_faecher=MAX_FAECHER, wert=repr(n)))
    plan = Faecherplan.leer(breite, tiefe)
    wandwerte_setzen(plan, wand_mm, radius_mm)
    w = wanddicke(plan)

    def lagen(laenge: float, n: int) -> list[float]:
        fach = (laenge - (n - 1) * w) / n
        return [k * fach + (k - 0.5) * w for k in range(1, n)]

    def spalten(feld_id: str, achse: str, n: int, laenge: float) -> list[str]:
        ids = [feld_id]
        for pos in lagen(laenge, n):
            try:
                wand_id = plan.teilen(ids[-1], achse, pos)
            except ValueError:
                raise ValueError(tx("befunde.faecher.x_faecher_passen_nicht", x=x, y=y, breite=_zahl(round(breite, 1)),
                                    tiefe=_zahl(round(tiefe, 1)), fach_min=_zahl(gm.FACH_MIN_MM))) from None
            ids.append(plan.wand(wand_id).wand.b.id)
        return ids

    for spalte in spalten("f1", sp.X, x, breite):
        spalten(spalte, sp.Y, y, tiefe)
    return plan


def faecher_gleich(einsatz, x: int, y: int, wand_mm: float | None = None,
                   radius_mm: float | None = None) -> Faecherplan:
    """Einsatz zum Bin mit `x` × `y` gleichen Fächern machen (Anlegen). Setzt die Regeln eines Einsatzes mit Fächern
    durch: Werkzeuge, Griffmulden und der sparende Boden fallen weg (`regelverstoesse`). Formen und Beschriftungen
    wären erlaubt (Block 136), der neue Bin beginnt aber leer, weil sie zur alten Aufteilung gehörten. Die Größe bleibt
    fest. Überstand, Unterseite und zweifarbiger Boden bleiben (Block 127), die Fächer teilen den Innenraum samt
    Überstand. Ohne eigene Höhe gilt `FAECHER_STANDARD_HOEHE`. Der Boden wird höchstens angehoben, bis über den
    Löchern `BODEN_UNTER_MAGNET_MM` bleiben (`boden_fuer_loecher`, Block 136: mit Schrauben 2,1 statt 2,0 mm); danach
    bleibt er, wie er ist. Stärke und Radius der Trennwände (Block 140): ohne Angabe die des bisherigen Plans, sonst
    der Standard. Ändert den Einsatz."""
    alt = einsatz.faecher
    if wand_mm is None and alt is not None:
        wand_mm = wanddicke(alt)
    if radius_mm is None and alt is not None:
        radius_mm = wandradius(alt)
    plan = gleich_teilen(*innenmass(einsatz), x, y, wand_mm, radius_mm)
    einsatz.faecher = plan
    einsatz.boden_mm = max(einsatz.boden_mm, boden_fuer_loecher(einsatz))
    einsatz.werkzeuge = []
    einsatz.mulden = []
    einsatz.formen = []
    einsatz.beschriftungen = []
    einsatz.boden_sparen = False
    einsatz.groesse_automatisch = False
    if einsatz.hoehe is None:
        einsatz.hoehe = gm.FAECHER_STANDARD_HOEHE
    return plan


def boden_fuer_loecher(einsatz) -> float:
    """Kleinster Boden eines Bins mit Fächern, bei dem über den Magnet- und Schraublöchern `BODEN_UNTER_MAGNET_MM`
    bleiben, auf 0,1 mm aufgerundet; bei „Einlage separat“ samt ihrer Vertiefung (wie der Befund `loch_rest`). 0 ohne
    Löcher. Mit den Standardmaßen: Schrauben 6 mm tief ergeben 2,1 mm."""
    l = einsatz.loecher
    if l is None or not (l.magnete or l.schrauben):
        return 0.0
    oben = max(([l.magnet_tiefe_mm] if l.magnete else []) + ([l.schraube_tiefe_mm] if l.schrauben else []))
    noetig = oben + gm.BODEN_UNTER_MAGNET_MM - gm.FUSS_HOEHE_MM
    if getattr(einsatz, "boden_einlage", False):
        noetig += max(einsatz.farbschicht_mm, 0.1)
    return max(math.ceil(noetig * 10 - 1e-6) / 10, 0.0)


def fachwaende(einsatz, verlaengerung_mm: float = 0.0) -> list[sp.Rechteck]:
    """Trennwände als Rechtecke im Koordinatensystem des Bins (Dicke `wanddicke` um die Mittellinie, Länge über
    das geteilte Rechteck). `verlaengerung_mm`: beide Enden um so viel länger (schneidende Körper, die über den Rand
    des Innenraums bzw. in die quer laufende Wand reichen sollen). Ohne Fächer leer."""
    plan = plan_fuer(einsatz)
    if plan is None:
        return []
    raum = innenraum(einsatz)
    dx, dy = raum.x0, raum.y0
    h, v = wanddicke(plan) / 2, verlaengerung_mm
    waende = []
    for lage in plan.waende():
        r, p = lage.rechteck, lage.wand.pos
        if lage.wand.achse == sp.X:
            waende.append(sp.Rechteck(dx + p - h, dy + r.y0 - v, dx + p + h, dy + r.y1 + v))
        else:
            waende.append(sp.Rechteck(dx + r.x0 - v, dy + p - h, dx + r.x1 + v, dy + p + h))
    return waende


def wandhoehe_mm(einsatz, oberkante_mm: float) -> float:
    """Oberkante der Trennwände (z): mit Lippe `TRENNWAND_UNTER_LIPPE_MM` unter der Wandoberkante."""
    return oberkante_mm - (gm.TRENNWAND_UNTER_LIPPE_MM if einsatz.lippe else 0.0)


def boden_z(einsatz) -> float:
    """Unterseite des Innenraums (z): Boden über dem Fußprofil."""
    return gm.FUSS_HOEHE_MM + einsatz.boden_mm


def farbschicht_z(einsatz) -> tuple[float, float]:
    """Unter- und Oberkante der Farbschicht unter dem Fachboden (S27b, Block 127): `farbschicht_mm` (mindestens
    0,1 mm) unter dem Boden des Innenraums. Die Fläche ist der Innenraum ohne die Trennwände."""
    oben = boden_z(einsatz)
    return oben - max(einsatz.farbschicht_mm, 0.1), oben


def _zahl(wert: float) -> str:
    """Millimeter für die Anzeige: Dezimalzeichen der Sprache, ganze Zahlen ohne Nachkommastelle."""
    return sprache.zahl(wert, 1, kuerzen=True)


def regelverstoesse(einsatz) -> list[str]:
    """Was ein Einsatz mit Fächern nicht haben darf, als lesbare Liste (leer ohne Fächer oder ohne Verstoß)."""
    if einsatz.faecher is None:
        return []
    teile = []
    # Formen, Texte und Codes sind seit Block 136 erlaubt (`faecher_elemente`)
    for liste, name in ((einsatz.werkzeuge, tx("befunde.faecher.werkzeuge")), (einsatz.mulden,
                                                                               tx("befunde.faecher.griffmulden"))):
        if liste:
            teile.append(name)
    if einsatz.boden_sparen:
        teile.append(tx("befunde.faecher.sparender_boden"))
    return teile


# Bearbeiten im Designer (Block 89)

TEILUNG_MAX = 6                  # Rastpunkte beim Ziehen: gleiche Teilung bis in Sechstel


@dataclass(frozen=True)
class Rastpunkt:
    """Lage, an der eine gezogene Wand einrastet; `text` sagt, warum („1/3“, „Flucht“)."""
    pos: float
    text: str


def _ist_rand(plan: Faecherplan, achse: str, wert: float) -> bool:
    return wert <= 1e-6 or wert >= plan.rechteck.spanne(achse)[1] - 1e-6


def gleich_lagen(plan: Faecherplan, achse: str, lo: float, hi: float, n: int) -> list[float]:
    """Lagen von `n` − 1 Wänden, die den Bereich `lo` … `hi` (Mittellinien oder Innenrand) in `n` Fächer gleicher
    lichter Weite teilen, wie `gleich_teilen` (nicht gerundet)."""
    w = wanddicke(plan)
    a = lo + (0.0 if _ist_rand(plan, achse, lo) else w / 2)
    b = hi - (0.0 if _ist_rand(plan, achse, hi) else w / 2)
    fach = (b - a - (n - 1) * w) / n
    return [a + k * fach + (k - 0.5) * w for k in range(1, n)]


def flucht(plan: Faecherplan, wand_id: str) -> list[str]:
    """Die Wand und alle Wandstücke gleicher Achse und Lage, die mit ihr eine durchgehende Linie bilden (die Querwand
    eines Rasters besteht aus einem Stück je Spalte), geordnet entlang der Linie."""
    lage = plan.wand(wand_id)
    if lage is None:
        raise ValueError(tx("befunde.faecher.plan_gibt_wand_nicht", wand_id=wand_id))
    achse, pos = lage.wand.achse, lage.wand.pos
    q = sp.quer(achse)
    gleich = {w.id: w.rechteck.spanne(q) for w in plan.waende()
              if w.wand.achse == achse and abs(w.wand.pos - pos) < 1e-3}
    gruppe, offen = {wand_id}, [wand_id]
    while offen:
        lo, hi = gleich[offen.pop()]
        for id, (lo2, hi2) in gleich.items():
            if id not in gruppe and (abs(lo2 - hi) < 1e-3 or abs(hi2 - lo) < 1e-3):
                gruppe.add(id)
                offen.append(id)
    return sorted(gruppe, key=lambda i: gleich[i][0])


def grenzen(plan: Faecherplan, ids: list[str]) -> tuple[float, float]:
    """Bereich, in dem alle diese Wände zugleich liegen dürfen (Schnitt ihrer `wand_grenzen`)."""
    lo, hi = -math.inf, math.inf
    for id in ids:
        a, b = plan.wand_grenzen(id)
        lo, hi = max(lo, a), min(hi, b)
    return lo, hi


def _teilungen(plan: Faecherplan, achse: str, a: float, b: float, lo: float, hi: float,
               punkte: dict[float, Rastpunkt]) -> None:
    for n in range(2, TEILUNG_MAX + 1):
        for k, pos in enumerate(gleich_lagen(plan, achse, a, b, n), start=1):
            pos = sp.runden(pos)
            if lo - 1e-6 <= pos <= hi + 1e-6 and pos not in punkte and math.gcd(k, n) == 1:
                punkte[pos] = Rastpunkt(pos, f"{k}/{n}")


def _fluchten(plan: Faecherplan, achse: str, ohne: list[str], lo: float, hi: float,
              punkte: dict[float, Rastpunkt]) -> None:
    for w in plan.waende():
        if w.id not in ohne and w.wand.achse == achse:
            pos = sp.runden(w.wand.pos)
            if lo - 1e-6 <= pos <= hi + 1e-6 and pos not in punkte:
                punkte[pos] = Rastpunkt(pos, tx("befunde.faecher.flucht"))


def rastpunkte(plan: Faecherplan, ids: list[str]) -> list[Rastpunkt]:
    """Rastpunkte beim Ziehen der Wände `ids` (gleiche Achse und Lage): gleiche Teilung des Bereichs, den die erste
    Wand teilt (1/2, 1/3, 2/3 … bis `TEILUNG_MAX`, lichte Weiten gleich), und die Lagen anderer Wände derselben
    Achse. Gerundet auf 0,1 mm, nur innerhalb der Grenzen, nach Lage sortiert."""
    lage = plan.wand(ids[0])
    achse = lage.wand.achse
    lo, hi = grenzen(plan, ids)
    punkte: dict[float, Rastpunkt] = {}
    _teilungen(plan, achse, *lage.rechteck.spanne(achse), lo, hi, punkte)
    _fluchten(plan, achse, ids, lo, hi, punkte)
    return sorted(punkte.values(), key=lambda p: p.pos)


def teilungs_rastpunkte(plan: Faecherplan, feld_id: str, achse: str) -> list[Rastpunkt]:
    """Rastpunkte für eine neue Wand im Fach: gleiche Teilung des Fachs und Fluchten anderer Wände derselben Achse."""
    a, b = plan.feld(feld_id).rechteck.spanne(achse)
    lo, hi = a + plan.min_feld_mm, b - plan.min_feld_mm
    punkte: dict[float, Rastpunkt] = {}
    _teilungen(plan, achse, a, b, lo, hi, punkte)
    _fluchten(plan, achse, [], lo, hi, punkte)
    return sorted(punkte.values(), key=lambda p: p.pos)


def waende_setzen(plan: Faecherplan, ids: list[str], pos: float) -> float:
    """Alle Wände `ids` auf dieselbe Lage setzen, begrenzt auf `grenzen`, auf 0,1 mm. Liefert die Lage."""
    lo, hi = grenzen(plan, ids)
    pos = sp.runden(min(max(float(pos), lo), hi))
    for id in ids:
        plan.wand(id).wand.pos = pos
    return pos


def entfernen_grund(plan: Faecherplan, ids: list[str]) -> str | None:
    """Warum sich die Wände `ids` nicht entfernen lassen, oder None. Eine Wand lässt sich entfernen, wenn auf
    mindestens einer Seite ein einzelnes Fach liegt."""
    for id in ids:
        lage = plan.wand(id)
        if lage is None:
            return tx("befunde.faecher.plan_gibt_wand_nicht", wand_id=id)
        w = lage.wand
        if not isinstance(w.a, sp.Feld) and not isinstance(w.b, sp.Feld):
            return tx("befunde.faecher.wand_traegt_beiden_seiten")
    return None


def waende_entfernen(plan: Faecherplan, ids: list[str]) -> int:
    """Wände entfernen (vorher `entfernen_grund` prüfen, sonst ValueError). Liegt auf beiden Seiten ein Fach, bleibt
    das größere (`Plan.wand_entfernen`). Liegt nur auf einer Seite ein Fach, fällt es weg und die Wände der anderen
    Seite reichen über die frei gewordene Fläche; quer laufende werden dabei länger.

    Scoops (Block 136): Ein Scoop an der entfernten Wand fällt weg. Beim Zusammenlegen zweier Fächer behält das
    bleibende Fach seinen Scoop, hat es keinen (mehr), übernimmt es den des anderen, dessen Wand noch steht. Liefert
    die Zahl der Scoops, die dabei verloren gehen (für die Meldung)."""
    grund = entfernen_grund(plan, ids)
    if grund:
        raise ValueError(grund)
    verloren = 0
    for id in ids:
        w = plan.wand(id).wand
        an_der_wand = ("rechts", "links") if w.achse == sp.X else ("hinten", "vorne")     # Seite a, Seite b
        felder = [k for k in (w.a, w.b) if isinstance(k, sp.Feld)]
        gueltig = {}
        for k, seite in ((w.a, an_der_wand[0]), (w.b, an_der_wand[1])):
            if isinstance(k, sp.Feld):
                s = scoop(plan, k.id)
                if s is not None and s.wand == seite:
                    verloren += 1                       # stand an der entfernten Wand
                    s = None
                gueltig[k.id] = s
        if len(felder) == 2:
            bleibt_id = plan.wand_entfernen(id)
            anderes = next(k.id for k in felder if k.id != bleibt_id)
            eigen, fremd = gueltig[bleibt_id], gueltig[anderes]
            neu = eigen if eigen is not None else fremd
            if eigen is not None and fremd is not None and fremd != eigen:
                verloren += 1
            _scoop_schreiben(plan.feld(bleibt_id).feld, neu)
        else:
            plan._ersetzen(w, w.b if isinstance(w.a, sp.Feld) else w.a)
            verloren += sum(1 for s in gueltig.values() if s is not None)       # das Fach fällt ganz weg
    return verloren


def lichte_weiten(plan: Faecherplan, wand_id: str) -> tuple[float, float]:
    """Lichte Weite der Fächer links und rechts (bzw. vorne und hinten) der Wand, gemessen an ihrer Mitte: vom
    Innenrand oder der Fläche der Nachbarwand bis zur Fläche dieser Wand."""
    lage = plan.wand(wand_id)
    w, achse, pos = wanddicke(plan), lage.wand.achse, lage.wand.pos
    a, b = plan.nachbarn(wand_id)
    va, vb = sp._vertreter(a, lage), sp._vertreter(b, lage)
    lo = va.rechteck.spanne(achse)[0] if va is not None else lage.rechteck.spanne(achse)[0]
    hi = vb.rechteck.spanne(achse)[1] if vb is not None else lage.rechteck.spanne(achse)[1]
    links = pos - w / 2 - lo - (0.0 if _ist_rand(plan, achse, lo) else w / 2)
    rechts = hi - pos - w / 2 - (0.0 if _ist_rand(plan, achse, hi) else w / 2)
    return links, rechts


def lage_fuer_weite(plan: Faecherplan, wand_id: str, weite: float) -> float:
    """Lage der Wand, bei der das Fach links bzw. vorne die lichte Weite `weite` hat (nicht begrenzt)."""
    links, _rechts = lichte_weiten(plan, wand_id)
    return plan.wand(wand_id).wand.pos + (float(weite) - links)


def etikett(plan: Faecherplan, wand_id: str) -> str:
    """„links 38,8 mm | rechts 38,8 mm“ (lichte Weiten; bei einer Wand quer „vorne … | hinten …“)."""
    namen = sp.seiten(plan.wand(wand_id).wand.achse)
    links, rechts = lichte_weiten(plan, wand_id)
    return tx("befunde.faecher.etikett", seite=namen[0], weite=_zahl(sp.runden(links)), seite2=namen[1],
              weite2=_zahl(sp.runden(rechts)))


def fach_masse(plan: Faecherplan, feld_id: str) -> tuple[float, float]:
    """Lichtes Maß eines Fachs in x und y."""
    r = plan.feld(feld_id).rechteck
    w = wanddicke(plan)

    def weite(achse: str) -> float:
        lo, hi = r.spanne(achse)
        return (hi - lo - (0.0 if _ist_rand(plan, achse, lo) else w / 2)
                - (0.0 if _ist_rand(plan, achse, hi) else w / 2))
    return weite(sp.X), weite(sp.Y)


def fach_text(plan: Faecherplan, feld_id: str) -> str:
    """Lichtes Maß eines Fachs: „38,8 × 76,4 mm“."""
    bx, by = fach_masse(plan, feld_id)
    return tx("befunde.faecher.fach_masse", x=_zahl(sp.runden(bx)), y=_zahl(sp.runden(by)))


def gleich_geteilt(plan: Faecherplan) -> tuple[int, int] | None:
    """(x, y), wenn der Plan genau `gleich_teilen` mit x × y Fächern ist, sonst None (Wände verschoben, entfernt
    oder dazugekommen). Scoops (Block 136) zählen nicht."""
    wurzel = _ohne_scoops(plan.wurzel.nach_json())
    n = len(plan.felder())
    for x in range(1, MAX_FAECHER + 1):
        for y in range(1, MAX_FAECHER + 1):
            if x * y != n:
                continue
            try:
                if gleich_teilen(plan.breite, plan.tiefe, x, y, wanddicke(plan)).wurzel.nach_json() == wurzel:
                    return x, y
            except ValueError:
                continue
    return None


def _ohne_scoops(knoten: dict) -> dict:
    """Knoten des Plans (JSON) ohne die Scoops der Felder (Block 136)."""
    if "feld" in knoten:
        return {k: v for k, v in knoten.items() if k != SCOOP}
    return {**knoten, "a": _ohne_scoops(knoten["a"]), "b": _ohne_scoops(knoten["b"])}


# Scoop (Block 136): gerundete Rampe zwischen Fachboden und einer Fachwand, über die Kleinteile herausrutschen
#
# Ein Scoop gehört zu seinem Fach und steht im Feld des Plans (`Feld.extra["scoop"]`: Wand aus `gm.SEITEN` und der
# gewünschte Radius). So liest eine ältere Datei ohne Scoop unverändert, und Kopie, Vergleich, Speichern und
# Rückgängig tragen ihn wie jedes andere Feld. Der Querschnitt ist eine Viertelkreis-Hohlkehle: von der Wandfläche
# `radius` ins Fach und `radius` hoch, über die ganze Fachbreite entlang der Wand. Wirksam ist der Radius höchstens
# so groß wie die Fachhöhe (Oberkante der Trennwände über dem Fachboden) und die halbe lichte Weite des Fachs quer zur
# Wand; darüber begrenzt mit Hinweis. Bleibt weniger als `SCOOP_MIN_MM`, entfällt der Scoop (Hinweis). Unter der
# Rampe liegt keine Farbschicht (`farbschicht_ohne`): sie steht auf dem Boden des Bins, eine Einlage endet an ihrem
# Fuß und bleibt flach.

SCOOP = "scoop"                  # Schlüssel im Feld
SCOOP_STANDARD_MM = 10.0
SCOOP_MIN_MM = 3.0
SCOOP_MAX_MM = 200.0             # Eingabegrenze; wirksam begrenzen Fachhöhe und Fachweite
SCOOP_UEBER_MM = 0.01            # der Körper reicht so weit über den Innenrand hinaus (keine Hautflächen)
SCOOP_WAENDE = gm.SEITEN         # vorne, rechts, hinten, links


@dataclass(frozen=True)
class Scoop:
    """Scoop eines Fachs, wie er im Plan steht: Wand und gewünschter Radius."""
    wand: str
    radius_mm: float = SCOOP_STANDARD_MM


@dataclass(frozen=True)
class ScoopLage:
    """Aufgelöster Scoop. `radius_mm` ist der wirksame Radius (0, wenn er entfällt), `gewuenscht_mm` der eingestellte,
    `grund` warum begrenzt bzw. entfallen ("hoehe", "weite") oder None. `flaeche`: Rampe von oben (lichte Breite des
    Fachs entlang der Wand × Radius ab der Wandfläche, beim entfallenen der Platz bis zur Grenze); `koerper`:
    Grundriss des Füllkörpers, entlang der Wand bis zur Mittellinie der Querwände bzw. über den Innenrand, quer ab der
    Mittellinie der eigenen Wand bzw. über den Rand. Koordinaten im Plan (`scoops_im_plan`) oder im Bin
    (`scoops_aufloesen`)."""
    feld_id: str
    wand: str
    radius_mm: float
    gewuenscht_mm: float
    grund: str | None
    flaeche: sp.Rechteck
    koerper: sp.Rechteck

    @property
    def wirksam(self) -> bool:
        return self.radius_mm >= SCOOP_MIN_MM - 1e-9

    @property
    def wandflaeche(self) -> float:
        """Lage der Wandfläche auf der Achse quer zur Wand (y bei vorne/hinten, x bei links/rechts)."""
        f = self.flaeche
        return {"vorne": f.y0, "hinten": f.y1, "links": f.x0, "rechts": f.x1}[self.wand]


def _radius_lesen(wert) -> float:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
        return SCOOP_STANDARD_MM
    return min(max(float(wert), SCOOP_MIN_MM), SCOOP_MAX_MM)


def scoop(plan: Faecherplan, feld_id: str) -> Scoop | None:
    """Scoop des Fachs oder None. Unlesbare Angaben in der Datei gelten als kein Scoop bzw. Standardradius."""
    lage = plan.feld(feld_id)
    roh = lage.feld.extra.get(SCOOP) if lage is not None else None
    if not isinstance(roh, dict) or roh.get("wand") not in SCOOP_WAENDE:
        return None
    return Scoop(roh["wand"], _radius_lesen(roh.get("radius_mm")))


def _scoop_schreiben(feld: sp.Feld, s: Scoop | None) -> None:
    if s is None:
        feld.extra.pop(SCOOP, None)
    else:
        feld.extra[SCOOP] = {"wand": s.wand, "radius_mm": round(float(s.radius_mm), 3)}


def scoop_setzen(plan: Faecherplan, feld_id: str, wand: str | None, radius_mm: float | None = None) -> Scoop | None:
    """Scoop des Fachs setzen (`wand` None: entfernen). Ohne `radius_mm` bleibt der bisherige, sonst der Standard.
    Der Radius wird auf `SCOOP_MIN_MM` bis `SCOOP_MAX_MM` gebracht; durch das Fach begrenzt wird erst beim Bauen
    (`scoop_lage`). Liefert den Scoop, wie er jetzt im Plan steht."""
    lage = plan.feld(feld_id)
    if lage is None:
        raise ValueError(tx("befunde.scoop.fach_fehlt", feld_id=feld_id))
    if wand is None:
        _scoop_schreiben(lage.feld, None)
        return None
    if wand not in SCOOP_WAENDE:
        raise ValueError(tx("befunde.scoop.wand_unbekannt", wand=repr(wand)))
    alt = scoop(plan, feld_id)
    r = _radius_lesen(radius_mm if radius_mm is not None else alt.radius_mm if alt is not None
                      else SCOOP_STANDARD_MM)
    neu = Scoop(wand, r)
    _scoop_schreiben(lage.feld, neu)
    return neu


def hat_scoops(plan: Faecherplan | None) -> bool:
    return plan is not None and any(scoop(plan, f.id) is not None for f in plan.felder())


def scoops_entfernen(plan: Faecherplan) -> int:
    """Alle Scoops aus dem Plan nehmen; liefert ihre Zahl."""
    n = 0
    for f in plan.felder():
        if SCOOP in f.feld.extra:
            n += scoop(plan, f.id) is not None
            del f.feld.extra[SCOOP]
    return n


def _teilen_mit_scoop(plan: Faecherplan, feld_id: str, achse: str, pos: float) -> str:
    """`Plan.teilen` mit Scoop: Die Seite an der Scoop-Wand behält ihn (rechts bzw. hinten wandert er auf die neue
    Seite b). Läuft die neue Wand quer zur Scoop-Wand, liegen beide Hälften an ihr und beide behalten ihn."""
    s = scoop(plan, feld_id)
    wand_id = sp.Plan.teilen(plan, feld_id, achse, pos)
    if s is None:
        return wand_id
    w = plan.wand(wand_id).wand
    quer_zur_wand = (achse == sp.X) == (s.wand in ("vorne", "hinten"))
    if quer_zur_wand:
        _scoop_schreiben(w.b, s)
    elif s.wand in ("rechts", "hinten"):
        _scoop_schreiben(w.a, None)
        _scoop_schreiben(w.b, s)
    return wand_id


Faecherplan.teilen = _teilen_mit_scoop


def fachhoehe_mm(einsatz) -> float:
    """Fachhöhe für den Scoop: Oberkante der Trennwände (mit Lippe `TRENNWAND_UNTER_LIPPE_MM` tiefer) über dem
    Fachboden."""
    hoehe = einsatz.hoehe if einsatz.hoehe is not None else gm.FAECHER_STANDARD_HOEHE
    return wandhoehe_mm(einsatz, hoehe * gm.HOEHENEINHEIT_MM) - boden_z(einsatz)


def _halbe_wand(plan: Faecherplan, achse: str, wert: float) -> float:
    """Halbe Wanddicke an einer Trennwand, 0 am Innenrand."""
    return 0.0 if _ist_rand(plan, achse, wert) else wanddicke(plan) / 2


def scoop_lage(plan: Faecherplan, feld_id: str, s: Scoop, fachhoehe: float) -> ScoopLage:
    """Scoop eines Fachs im Plan aufgelöst: wirksamer Radius und Grundrisse (siehe `ScoopLage`)."""
    r = plan.feld(feld_id).rechteck
    bx, by = fach_masse(plan, feld_id)
    weite = by if s.wand in ("vorne", "hinten") else bx
    grenze, grund_ = fachhoehe, "hoehe"
    if weite / 2 < grenze:
        grenze, grund_ = weite / 2, "weite"
    radius, grund = s.radius_mm, None
    if radius > grenze + 1e-9:
        radius, grund = grenze, grund_
    tief = max(radius, 0.0)                     # Grundriss; ein entfallener Scoop zeigt den Platz, den er hätte
    if radius < SCOOP_MIN_MM - 1e-9:
        radius = 0.0
    u = SCOOP_UEBER_MM
    hx0, hx1 = _halbe_wand(plan, sp.X, r.x0), _halbe_wand(plan, sp.X, r.x1)
    hy0, hy1 = _halbe_wand(plan, sp.Y, r.y0), _halbe_wand(plan, sp.Y, r.y1)
    lx0, lx1, ly0, ly1 = r.x0 + hx0, r.x1 - hx1, r.y0 + hy0, r.y1 - hy1          # lichte Fläche
    kx0, kx1 = r.x0 - (0.0 if hx0 else u), r.x1 + (0.0 if hx1 else u)           # bis Mittellinie bzw. über den Rand
    ky0, ky1 = r.y0 - (0.0 if hy0 else u), r.y1 + (0.0 if hy1 else u)
    if s.wand == "vorne":
        flaeche, koerper = sp.Rechteck(lx0, ly0, lx1, ly0 + tief), sp.Rechteck(kx0, ky0, kx1, ly0 + tief)
    elif s.wand == "hinten":
        flaeche, koerper = sp.Rechteck(lx0, ly1 - tief, lx1, ly1), sp.Rechteck(kx0, ly1 - tief, kx1, ky1)
    elif s.wand == "links":
        flaeche, koerper = sp.Rechteck(lx0, ly0, lx0 + tief, ly1), sp.Rechteck(kx0, ky0, lx0 + tief, ky1)
    else:
        flaeche, koerper = sp.Rechteck(lx1 - tief, ly0, lx1, ly1), sp.Rechteck(lx1 - tief, ky0, kx1, ky1)
    return ScoopLage(feld_id, s.wand, radius, s.radius_mm, grund, flaeche, koerper)


def scoops_im_plan(plan: Faecherplan | None, fachhoehe: float) -> list[ScoopLage]:
    """Alle Scoops des Plans in Koordinaten des Plans, auch entfallene (`wirksam` False)."""
    if plan is None:
        return []
    ergebnis = []
    for f in plan.felder():
        s = scoop(plan, f.id)
        if s is not None:
            ergebnis.append(scoop_lage(plan, f.id, s, fachhoehe))
    return ergebnis


def _verschoben(r: sp.Rechteck, dx: float, dy: float) -> sp.Rechteck:
    return sp.Rechteck(r.x0 + dx, r.y0 + dy, r.x1 + dx, r.y1 + dy)


def scoops_aufloesen(einsatz) -> list[ScoopLage]:
    """Alle Scoops des Einsatzes in Koordinaten des Bins (wie `fachwaende`), auch entfallene."""
    plan = plan_fuer(einsatz)
    if plan is None:
        return []
    raum = innenraum(einsatz)
    return [ScoopLage(s.feld_id, s.wand, s.radius_mm, s.gewuenscht_mm, s.grund,
                      _verschoben(s.flaeche, raum.x0, raum.y0), _verschoben(s.koerper, raum.x0, raum.y0))
            for s in scoops_im_plan(plan, fachhoehe_mm(einsatz))]


def scoops_wirksam(einsatz) -> list[ScoopLage]:
    """Die Scoops, die gebaut werden (Bin-Koordinaten)."""
    return [s for s in scoops_aufloesen(einsatz) if s.wirksam]


def _polygon(r: sp.Rechteck) -> np.ndarray:
    return np.array([(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)], dtype=float)


def scoop_flaechen(einsatz) -> list[np.ndarray]:
    """Rampenflächen aller gebauten Scoops als Polygone (4 × 2, gegen den Uhrzeigersinn) in Bin-Koordinaten: dort
    darf kein Element des Fachs liegen (Formen, Texte, Codes, Zapfen)."""
    return [_polygon(s.flaeche) for s in scoops_wirksam(einsatz)]


def scoop_flaechen_je_fach(einsatz) -> dict[str, np.ndarray]:
    """Wie `scoop_flaechen`, je Fach-Kennung."""
    return {s.feld_id: _polygon(s.flaeche) for s in scoops_wirksam(einsatz)}


def farbschicht_ohne(einsatz) -> list[sp.Rechteck]:
    """Grundrisse, in denen keine Farbschicht unter dem Fachboden liegt: die Füllkörper der gebauten Scoops. Beide
    Kerne und die Zapfenprüfung nehmen sie aus der Fläche der Farbschicht."""
    return [s.koerper for s in scoops_wirksam(einsatz)]


def scoop_text(einsatz, s: ScoopLage) -> str | None:
    """Gelber Hinweis zu einem begrenzten oder entfallenen Scoop, sonst None."""
    if s.grund is None and s.wirksam:
        return None
    plan = plan_fuer(einsatz)
    fach = fach_text(plan, s.feld_id) if plan is not None and plan.feld(s.feld_id) is not None else s.feld_id
    wand = tx(f"befunde.seite.{s.wand}")
    grund = tx(f"befunde.scoop.grund_{s.grund or 'weite'}")
    if not s.wirksam:
        return tx("befunde.scoop.entfaellt", wand=wand, fach=fach, grund=grund, minimum=_zahl(SCOOP_MIN_MM))
    return tx("befunde.scoop.begrenzt", wand=wand, fach=fach, grund=grund, gewuenscht=_zahl(s.gewuenscht_mm),
              radius=_zahl(s.radius_mm))


# Stärke und Radius der Trennwände (Block 140)
#
# Beide Werte gelten für alle Trennwände eines Bins und stehen im Plan (`Faecherplan.extra`), nur wenn sie vom Standard
# abweichen: Eine ältere Datei liest sich als 1,2 mm ohne Radius, und ein Plan mit Standardwerten schreibt dieselbe
# Datei wie vorher (der Stand-Schlüssel bleibt). Die Wände bleiben auf ihrer Mittellinie; der Mindestabstand der
# Mittellinien bleibt `FACH_MIN_MM`, bei 3 mm Wand bleiben also mindestens 2 mm lichte Weite.
#
# Der Radius rundet die senkrechten Kanten an jedem Stoß Wand/Wand (T-Stoß, Kreuz) und Wand/Außenwand: In jede Ecke
# eines Fachs, an der mindestens eine Trennwand liegt, kommt ein Zwickel (Quadrat Radius × Radius minus Viertelkreis),
# der zur Wand gehört. Die Ecken des Innenraums behalten ihren Eckradius. Keine Kehle zum Boden. Passt der Radius nicht
# ins Fach (mehr als die halbe lichte Weite), wird er dort begrenzt, mit gelbem Hinweis. Beide Kerne ziehen die Zwickel
# wie die Wände vom Innenraum ab, die Farbschicht und die Prüfungen sehen sie als Wand.

TRENNWAND_SCHLUESSEL = "trennwand_mm"
WANDRADIUS_SCHLUESSEL = "trennwand_radius_mm"
TRENNWAND_MIN_MM = 0.8
TRENNWAND_MAX_MM = 3.0
WANDRADIUS_MAX_MM = 10.0
WANDRADIUS_MIN_MM = 0.05         # kleiner wirksam: kein Zwickel
ZWICKEL_RAND_MM = 0.05           # zwei Zwickel an einer Fachseite berühren sich nie (sauberer Schnitt in beiden Kernen)
ZWICKEL_UEBER_MM = 0.01          # der Zwickel reicht so weit in die Wand (keine deckungsgleichen Flächen)


def _wert(roh, standard: float, lo: float, hi: float, stellen: int) -> float:
    if isinstance(roh, bool) or not isinstance(roh, (int, float)) or not math.isfinite(roh):
        return standard
    return round(min(max(float(roh), lo), hi), stellen)


def wanddicke(plan: Faecherplan | None) -> float:
    """Stärke der Trennwände in mm (0,8 bis 3,0, auf 0,1 mm); ohne Angabe `gridmass.TRENNWAND_MM`."""
    if plan is None:
        return gm.TRENNWAND_MM
    return _wert(plan.extra.get(TRENNWAND_SCHLUESSEL), gm.TRENNWAND_MM, TRENNWAND_MIN_MM, TRENNWAND_MAX_MM, 1)


def wandradius(plan: Faecherplan | None) -> float:
    """Eingestellter Radius an den Stößen der Trennwände in mm (0 bis 10); ohne Angabe 0. Wirksam je Fach höchstens
    die halbe lichte Weite (`wandradien`)."""
    if plan is None:
        return 0.0
    return _wert(plan.extra.get(WANDRADIUS_SCHLUESSEL), 0.0, 0.0, WANDRADIUS_MAX_MM, 2)


def wandwerte_setzen(plan: Faecherplan, wand_mm: float | None = None, radius_mm: float | None = None) -> None:
    """Stärke und/oder Radius im Plan setzen (None: bleibt), begrenzt und gerundet; der Standard steht nicht im Plan."""
    for schluessel, wert, standard, lo, hi, stellen in (
            (TRENNWAND_SCHLUESSEL, wand_mm, gm.TRENNWAND_MM, TRENNWAND_MIN_MM, TRENNWAND_MAX_MM, 1),
            (WANDRADIUS_SCHLUESSEL, radius_mm, 0.0, 0.0, WANDRADIUS_MAX_MM, 2)):
        if wert is None:
            continue
        w = _wert(wert, standard, lo, hi, stellen)
        if abs(w - standard) < 1e-9:
            plan.extra.pop(schluessel, None)
        else:
            plan.extra[schluessel] = w


def wandwerte_aendern(plan: Faecherplan, wand_mm: float | None = None,
                      radius_mm: float | None = None) -> Faecherplan:
    """Kopie des Plans mit neuer Stärke und/oder neuem Radius. Die Wände bleiben auf ihrer Mittellinie; war der Plan
    gleich geteilt, wird er mit der neuen Stärke wieder gleich geteilt (gleiche Fächer, gleiche Kennungen, die Scoops
    bleiben). Passen die Fächer mit der neuen Stärke nicht mehr gleich hinein, bleiben die Mittellinien."""
    neu = plan.kopie()
    wandwerte_setzen(neu, wand_mm, radius_mm)
    if abs(wanddicke(neu) - wanddicke(plan)) < 1e-9:
        return neu
    gleich = gleich_geteilt(plan)
    if gleich is None:
        return neu
    try:
        ergebnis = gleich_teilen(plan.breite, plan.tiefe, *gleich, wanddicke(neu))
    except ValueError:
        return neu
    ergebnis.extra = copy.deepcopy(neu.extra)
    ergebnis.hinweise = list(neu.hinweise)
    for f in plan.felder():
        s = scoop(plan, f.id)
        if s is not None and ergebnis.feld(f.id) is not None:
            _scoop_schreiben(ergebnis.feld(f.id).feld, s)
    return ergebnis


@dataclass(frozen=True)
class Zwickel:
    """Rundung in einer Ecke eines Fachs: `x`, `y` der Schnittpunkt der beiden Wandflächen, `sx`, `sy` (±1) die
    Richtung ins Fach, `radius_mm` wirksam. Material ist das Quadrat von der Ecke bis Radius ins Fach minus dem Kreis
    um `mitte`."""
    feld_id: str
    x: float
    y: float
    sx: int
    sy: int
    radius_mm: float

    @property
    def mitte(self) -> tuple[float, float]:
        return self.x + self.sx * self.radius_mm, self.y + self.sy * self.radius_mm

    def rechteck(self, ueber: float = 0.0) -> sp.Rechteck:
        """Quadrat des Zwickels, um `ueber` in die Wände verlängert."""
        xa, xb = self.x - self.sx * ueber, self.x + self.sx * self.radius_mm
        ya, yb = self.y - self.sy * ueber, self.y + self.sy * self.radius_mm
        return sp.Rechteck(min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb))


def _lichte_flaeche(plan: Faecherplan, lage: sp.FeldLage) -> tuple[sp.Rechteck, tuple[bool, bool, bool, bool]]:
    """Lichte Fläche eines Fachs im Plan und je Seite (links, vorne, rechts, hinten), ob sie am Innenrand liegt."""
    r = lage.rechteck
    rand = (_ist_rand(plan, sp.X, r.x0), _ist_rand(plan, sp.Y, r.y0), _ist_rand(plan, sp.X, r.x1),
            _ist_rand(plan, sp.Y, r.y1))
    h = wanddicke(plan) / 2
    return sp.Rechteck(r.x0 + (0 if rand[0] else h), r.y0 + (0 if rand[1] else h), r.x1 - (0 if rand[2] else h),
                       r.y1 - (0 if rand[3] else h)), rand


def wandradien(plan: Faecherplan | None) -> dict[str, float]:
    """Wirksamer Radius je Fach: der eingestellte, höchstens die halbe kleinere lichte Weite (abzüglich
    `ZWICKEL_RAND_MM`); leer ohne Radius."""
    r = wandradius(plan)
    if plan is None or r < WANDRADIUS_MIN_MM:
        return {}
    ergebnis = {}
    for lage in plan.felder():
        licht, rand = _lichte_flaeche(plan, lage)
        if all(rand):
            continue                    # ein Fach über den ganzen Innenraum hat keinen Stoß
        grenze = min(licht.breite, licht.tiefe) / 2
        ergebnis[lage.id] = min(r, grenze - ZWICKEL_RAND_MM)
    return ergebnis


def wandradius_begrenzt(plan: Faecherplan | None) -> list[tuple[str, float]]:
    """Fächer, in die der Radius nicht passt, mit dem wirksamen Radius (mehr als die halbe lichte Weite)."""
    r = wandradius(plan)
    radien = wandradien(plan)
    ergebnis = []
    for lage in plan.felder() if radien else []:
        licht, rand = _lichte_flaeche(plan, lage)
        if not all(rand) and r > min(licht.breite, licht.tiefe) / 2 + 1e-9:
            ergebnis.append((lage.id, max(radien.get(lage.id, 0.0), 0.0)))
    return ergebnis


def zwickel_im_plan(plan: Faecherplan | None) -> list[Zwickel]:
    """Zwickel aller Fächer in Koordinaten des Plans: in jeder Ecke, an der mindestens eine Trennwand liegt."""
    ergebnis = []
    radien = wandradien(plan)
    for lage in plan.felder() if radien else []:
        r = radien.get(lage.id, 0.0)
        if r < WANDRADIUS_MIN_MM:
            continue
        licht, (links, vorne, rechts, hinten) = _lichte_flaeche(plan, lage)
        for x, y, sx, sy, rand_x, rand_y in ((licht.x0, licht.y0, 1, 1, links, vorne),
                                             (licht.x1, licht.y0, -1, 1, rechts, vorne),
                                             (licht.x1, licht.y1, -1, -1, rechts, hinten),
                                             (licht.x0, licht.y1, 1, -1, links, hinten)):
            if not (rand_x and rand_y):     # Ecke des Innenraums: dort gilt der Eckradius
                ergebnis.append(Zwickel(lage.id, x, y, sx, sy, r))
    return ergebnis


def zwickel(einsatz) -> list[Zwickel]:
    """Zwickel des Einsatzes in Koordinaten des Bins (wie `fachwaende`); leer ohne Fächer oder ohne Radius."""
    plan = plan_fuer(einsatz)
    if plan is None:
        return []
    raum = innenraum(einsatz)
    return [Zwickel(z.feld_id, z.x + raum.x0, z.y + raum.y0, z.sx, z.sy, z.radius_mm) for z in zwickel_im_plan(plan)]


def in_zwickeln(liste: list[Zwickel], p: np.ndarray, rand: float = 0.0) -> np.ndarray:
    """Liegen die Punkte (n × 2) im Material eines Zwickels? `rand` > 0 zählt Punkte bis so weit vor dem Bogen mit."""
    p = np.asarray(p, dtype=float).reshape(-1, 2)
    drin = np.zeros(len(p), dtype=bool)
    for z in liste:
        q = z.rechteck()
        cx, cy = z.mitte
        im_quadrat = (p[:, 0] > q.x0) & (p[:, 0] < q.x1) & (p[:, 1] > q.y0) & (p[:, 1] < q.y1)
        drin |= im_quadrat & (np.hypot(p[:, 0] - cx, p[:, 1] - cy) > z.radius_mm - rand)
    return drin


def wandradius_text(plan: Faecherplan | None) -> str | None:
    """Gelber Hinweis, wenn der Radius nicht in alle Fächer passt, sonst None."""
    begrenzt = wandradius_begrenzt(plan)
    if not begrenzt:
        return None
    kleinster = min(r for _id, r in begrenzt)
    return tx("befunde.faecher.wandradius_begrenzt", n=len(begrenzt), gewuenscht=_zahl(wandradius(plan)),
              radius=sprache.zahl(math.floor(max(kleinster, 0.0) * 100 + 1e-6) / 100, 2, kuerzen=True))
