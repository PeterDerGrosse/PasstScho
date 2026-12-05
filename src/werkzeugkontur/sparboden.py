# SPDX-License-Identifier: GPL-3.0-or-later
"""Materialsparender Boden (S31): Hohlräume im vollen Körper unter Flächen ohne Tasche.

Ausführung: je Einheit ein Hohlraum, der unten offen ist und von unten in den Fuß und den Block darüber reicht.
Gedruckt wird der Bin wie immer auf dem Fuß stehend; der Hohlraum braucht keine Stützen:

- unten offen, also keine eingeschlossene Luft und keine Hülle, die der Slicer extra behandeln müsste;
- senkrechte Wände, oben ein Dach in Stufen von höchstens 1 mm nach innen je 1 mm Höhe (45°), sodass nur ein
  schmaler Rest als Brücke bleibt;
- darüber bleibt eine Decke von `HAUT_MM` bis zur Oberkante (mindestens 1,2 mm, hier 1,6 mm wegen der Brücke).

Wo ein Hohlraum liegen darf (in der Draufsicht):

- innerhalb des Fußes einer Einheit, mit `WAND_FUSS_MM` Wand innerhalb des Fußprofils und abgerundeten Ecken;
- nur unter den ganzen Einheiten: Der Überstand samt geschnittenem Fuß (Block 69) bleibt voll;
- mindestens `abstand_mm` (zweimal der Steg, mindestens 2 mm) von jeder Tasche samt Offset, Griffmulde, abziehenden
  Form und Beschriftung;
- mit `WAND_FUSS_MM` Abstand um Magnet- und Schraublöcher;
- nur, wo ein Kreis von `MIN_BREITE_MM` hineinpasst, und nur Flächen ab `MIN_FLAECHE_MM2`: kleine Hohlräume kosten
  mehr Umfangslinien, als sie sparen.

Das Modul rechnet nur die Flächen (ohne Geometriekern); den Körper schneidet `einsatz._kern`.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import einsatzmodell as em
from . import gridmass as gm
from .sprache import tx

HAUT_MM = 1.6                    # Decke über dem Hohlraum bis zur Oberkante (S31: mindestens 1,2 mm)
WAND_FUSS_MM = 2.0               # Wand innerhalb des Fußprofils und um die Löcher
ECKRADIUS_MM = 3.0               # Ecken des Hohlraums: so bleibt auch in der Ecke des Fußes die Wand
MIN_BREITE_MM = 8.0
MIN_FLAECHE_MM2 = 150.0
STUFE_MM = 1.0                   # Dach: so weit nach innen je so viel Höhe (45°)
STUFEN_MAX = 12                  # mehr Stufen werden höher und breiter, bleiben aber bei 45°
MIN_HOEHE_MM = 6.0               # niedriger lohnt kein Hohlraum (ein Bin der Höhe 1 bekommt keinen)
RASTER_MM = 0.25
UNTEN_MM = -0.01                 # Schnitt beginnt knapp unter der Unterseite: keine Haut


def abstand_mm(einsatz: em.Einsatz) -> float:
    """Mindestabstand der Hohlräume zu Taschen und allem, was von oben schneidet."""
    return max(2.0 * einsatz.steg_mm, 2.0)


@dataclass
class Schicht:
    """Eine Lage des Hohlraums: Flächen (Außenumriss, Löcher) von z0 bis z1."""

    flaechen: list[tuple[np.ndarray, list[np.ndarray]]]
    z0: float
    z1: float


@dataclass
class Sparboden:
    schichten: list[Schicht] = field(default_factory=list)
    volumen_mm3: float = 0.0
    hinweis: str | None = None           # warum es keinen Hohlraum gibt


def _flaeche(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)))


def sperrflaechen(einsatz: em.Einsatz, liste: list[em.Tasche]) -> list[np.ndarray]:
    """Umrisse von allem, was von oben schneidet: Taschen mit Offset, Mulden, Formen, Beschriftungen."""
    umrisse = [em.offset_umriss(t.punkte, t.rest_offset_mm) if t.rest_offset_mm > 0 else t.punkte for t in liste]
    mulden = em.mulden_aufloesen(einsatz, liste)
    formen = em.formen_aufloesen(einsatz, liste)
    umrisse += [em.mulde_umriss(m) for m in mulden]
    umrisse += [f.umriss() for f in formen if not f.wirkungslos]
    schilder = [x.umriss() for x in em.beschriftungen_aufloesen(einsatz, liste, ebenen=False)]
    umrisse += schilder
    return umrisse


def loch_radius(schale: gm.Schale) -> float:
    l = schale.loecher
    if l is None or not (l.magnete or l.schrauben):
        return 0.0
    return max(l.magnet_durchmesser_mm / 2 if l.magnete else 0.0,
               l.schraube_durchmesser_mm / 2 if l.schrauben else 0.0)


def hohlraeume(einsatz: em.Einsatz, liste: list[em.Tasche], schale: gm.Schale) -> Sparboden:
    """Hohlräume des sparenden Bodens als Schichten. Leer (mit Hinweis), wenn es keinen Platz gibt."""
    z_oben = schale.oberkante_mm - HAUT_MM
    if z_oben - UNTEN_MM < MIN_HOEHE_MM:
        return Sparboden(hinweis=tx("befunde.sparboden.bin_niedrig_sparenden_boden"))
    b, t = schale.aussen_mm
    x0, y0 = -b / 2, -t / 2
    spalten, zeilen = int(math.ceil(b / RASTER_MM)), int(math.ceil(t / RASTER_MM))

    def px(punkte: np.ndarray) -> np.ndarray:
        """mm → Pixel mit 4 Bit Unterpixel; Pixel j steht für die Mitte x0 + (j + 0,5)·R."""
        return np.round(((np.asarray(punkte) - (x0, y0)) / RASTER_MM - 0.5) * 16).astype(np.int32).reshape(-1, 1, 2)

    # erlaubt: je Einheit ein abgerundetes Quadrat innerhalb des Fußes
    erlaubt = np.zeros((zeilen, spalten), np.uint8)
    halb = (gm.RASTER_MM - gm.SPIEL_MM) / 2 - gm.FUSS_PROFIL[0][0] - WAND_FUSS_MM
    r = ECKRADIUS_MM
    winkel = np.linspace(0, math.pi / 2, 9)
    for mx, my in schale.zellmitten():
        ecken = []
        for sx, sy, w0 in ((1, 1, 0.0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi)):
            cx, cy = mx + sx * (halb - r), my + sy * (halb - r)
            ecken += [(cx + r * math.cos(w0 + w), cy + r * math.sin(w0 + w)) for w in winkel]
        cv2.fillPoly(erlaubt, [px(np.array(ecken))], 1, cv2.LINE_8, 4)
    erlaubt = cv2.erode(erlaubt, np.ones((3, 3), np.uint8))    # Randpixel weg: Umriss sicher innen

    # gesperrt: alles, was von oben schneidet, aufgeweitet um den Abstand (plus ein Pixel Reserve)
    gesperrt = np.zeros_like(erlaubt)
    for u in sperrflaechen(einsatz, liste):
        cv2.fillPoly(gesperrt, [px(u)], 1, cv2.LINE_8, 4)
        cv2.polylines(gesperrt, [px(u)], True, 1, 1, cv2.LINE_8, 4)
    k = int(math.ceil(abstand_mm(einsatz) / RASTER_MM)) + 1
    gesperrt = cv2.dilate(gesperrt, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1)))
    radius = loch_radius(schale)
    if radius > 0:
        for lx, ly in schale.lochpositionen():
            mitte = px(np.array([[lx, ly]]))[0, 0]
            cv2.circle(gesperrt, (int(mitte[0]), int(mitte[1])),
                       int(round((radius + WAND_FUSS_MM + RASTER_MM) / RASTER_MM * 16)), 1, -1, cv2.LINE_8, 4)
    frei = erlaubt & (1 - gesperrt)
    # nur Flächen, in die ein Kreis von MIN_BREITE_MM passt
    d = int(round(MIN_BREITE_MM / RASTER_MM))
    frei = cv2.morphologyEx(frei, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d | 1, d | 1)))
    frei &= erlaubt & (1 - gesperrt)                            # Öffnen kann an Ecken minimal wachsen
    anzahl, marken, werte, _ = cv2.connectedComponentsWithStats(frei, connectivity=8)
    for i in range(1, anzahl):
        if werte[i, cv2.CC_STAT_AREA] * RASTER_MM ** 2 < MIN_FLAECHE_MM2:
            frei[marken == i] = 0
    if not frei.any():
        return Sparboden(hinweis=tx("befunde.sparboden.kein_platz_sparenden_boden"))

    abstand = cv2.distanceTransform(frei, cv2.DIST_L2, 5) * RASTER_MM   # mm bis zum Rand der freien Fläche
    dach = min(float(abstand.max()), (z_oben - UNTEN_MM) / 2)
    stufen = max(1, min(STUFEN_MAX, int(math.ceil(dach / STUFE_MM))))
    schritt = dach / stufen
    knick = z_oben - dach
    lagen = [(frei, UNTEN_MM, knick)]
    for i in range(1, stufen + 1):
        maske = (abstand >= i * schritt + RASTER_MM).astype(np.uint8) & frei
        if not maske.any():
            break
        lagen.append((maske, knick + (i - 1) * schritt, knick + i * schritt))

    ergebnis = Sparboden()
    for maske, z0, z1 in lagen:
        if z1 - z0 < 0.05:
            continue
        konturen, hierarchie = cv2.findContours(maske, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchie is None:
            continue
        flaechen = []
        for i, k_ in enumerate(konturen):
            if hierarchie[0][i][3] != -1 or len(k_) < 3:
                continue                                   # Löcher kommen mit ihrem Außenumriss
            aussen = _mm(k_, x0, y0)
            if _flaeche(aussen) < 1.0:
                continue
            loecher = []
            j = hierarchie[0][i][2]
            while j != -1:
                if len(konturen[j]) >= 3:
                    loch = _mm(konturen[j], x0, y0)
                    if _flaeche(loch) >= 1.0:
                        loecher.append(loch)
                j = hierarchie[0][j][0]
            flaechen.append((aussen, loecher))
            ergebnis.volumen_mm3 += (_flaeche(aussen) - sum(_flaeche(l) for l in loecher)) * (z1 - z0)
        if flaechen:
            ergebnis.schichten.append(Schicht(flaechen, z0, z1))
    return ergebnis


_GEMERKT: "OrderedDict[str, Sparboden]" = OrderedDict()
_GEMERKT_GRENZE = 8
_GEMERKT_SPERRE = threading.Lock()          # Vorschau, STEP im Hintergrund und Export rufen parallel


def hohlraeume_gemerkt(einsatz: em.Einsatz, liste: list[em.Tasche], schale: gm.Schale) -> Sparboden:
    """`hohlraeume` mit Zwischenspeicher je Stand: Körper und Prüfung der Zapfen (Block 131) rechnen ihn nur einmal.
    Der Schlüssel enthält das Ergebnis von `sperrflaechen` (dort stecken auch Umrisse aus der Bibliothek, etwa der des
    Codes), `abstand_mm`, die Schale, die Taschen und den Einsatz ohne Name. Das Ergebnis nicht ändern."""
    daten = einsatz.nach_json()
    for k in ("name", "kennung", "tags", "bemerkung", "zapfen", *em.GRUPPEN_SCHLUESSEL):
        daten.pop(k, None)
    # Laufzeitwerte (globale Farbvorgaben) stehen nicht im JSON
    daten["_lauf"] = [getattr(einsatz, k, None) for k in ("boden_farbig", "boden_einlage", "farbschicht_mm",
                                                         "einlage_spiel_mm", "boden_sparen")]
    h = hashlib.sha256(json.dumps(daten, sort_keys=True, default=str).encode("utf-8"))
    h.update(repr(dataclasses.astuple(dataclasses.replace(schale, erhebung_mm=0.0))).encode("utf-8"))
    for t in liste:
        h.update(np.ascontiguousarray(t.punkte, dtype=np.float64).tobytes())
        h.update(repr((t.tiefe_mm, t.rest_offset_mm)).encode("utf-8"))
    h.update(repr(abstand_mm(einsatz)).encode("utf-8"))
    for u in sperrflaechen(einsatz, liste):
        h.update(b"|")
        h.update(np.ascontiguousarray(u, dtype=np.float64).tobytes())
    schluessel = h.hexdigest()
    with _GEMERKT_SPERRE:
        if schluessel in _GEMERKT:
            _GEMERKT.move_to_end(schluessel)
            return _GEMERKT[schluessel]
    ergebnis = hohlraeume(einsatz, liste, schale)        # außerhalb der Sperre: rechnet im Zweifel doppelt
    with _GEMERKT_SPERRE:
        _GEMERKT[schluessel] = ergebnis
        while len(_GEMERKT) > _GEMERKT_GRENZE:
            _GEMERKT.popitem(last=False)
    return ergebnis


def _mm(kontur: np.ndarray, x0: float, y0: float) -> np.ndarray:
    """Pixelkontur (Mitten der Randpixel) in mm, leicht vereinfacht."""
    k = cv2.approxPolyDP(kontur, 0.7, True).reshape(-1, 2).astype(float)
    return (k + 0.5) * RASTER_MM + (x0, y0)
