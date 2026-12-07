# SPDX-License-Identifier: GPL-3.0-or-later
"""DXF und SVG eines Einsatzes (S33): Draufsicht in Koordinaten des Bins, Ursprung in der Bin-Mitte wie im STEP.

Layer:
- „Werkzeug_roh“: Werkzeugkontur aus der Bibliothek, gedreht und platziert; Bögen bleiben Bögen
- „Tasche“: Kontur mit Offset, ohne Griffmulden
- „Tasche_Mulden“: Taschen und Mulden vereinigt, die Schnittkontur (ohne die Rundung der Oberkante, die ist ein
  3D-Merkmal und würde den Umriss oben um bis zu ihren Radius verbreitern)
- „Mulden“: jede Griffmulde als Langloch oder Kreis in der oberen Breite
- „Formen“: Umriss jeder Form (S37, S26), Kreis als zwei Halbkreise, Rechteck und Langloch aus Geraden und
  Viertelkreisen, Sechskant aus sechs Geraden; ohne Tiefe. Freie Formen ohne Wirkung fehlen
- „Zonen“: Umriss jeder wirksamen Zone mit einer Stufe ungleich 0 (S36), ohne Tiefe. Zonen mit Stufe 0 sind nur
  gewählte Teile und ändern nichts, sie fehlen wie Zonen ohne Wirkung. Der Umriss folgt der Tasche der Draufsicht
  (Raster-Offset) und den Schnittlinien, aus Geraden
- „Beschriftung“: Umrisse der Zeichen jeder Beschriftung (S27c), soweit sie auf ihrer Ebene liegen und also im Körper
  stehen; Bögen der Schrift als kurze Geraden (Sehne höchstens 0,2 mm)
- „Linie“ (Block 144): Kanten des Bands der Werkzeuglinie im mitgedruckten Farbboden (`netzkern.linien_baender`),
  aus Geraden; ohne Farbboden oder mit Einlage die Linienkontur selbst als Information. Fehlt, wenn kein Werkzeug eine wirksame Linie hat
- „Bin“: Außenumriss des Bins, mit Überstand (S28a) samt Überstand
- „Bin_Raster“: nur mit Überstand, der Umriss des Bins auf dem Raster (dort beginnt der Überstand)

Ohne build123d: läuft auch, wenn der Geometriekern fehlt.
"""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np

from . import einsatzmodell as em
from . import gridmass as gm
from .export import ExportInhalt, Layer, dxf_schreiben, linien_layer, svg_schreiben
from .geometrie import Darstellung, Kontur, Segment, kontur_abtasten, offset_punkte, vereinfachen

LAYER_WERKZEUG = "Werkzeug_roh"
LAYER_TASCHE = "Tasche"
LAYER_TASCHE_MULDEN = "Tasche_Mulden"
LAYER_MULDEN = "Mulden"
LAYER_FORMEN = "Formen"
LAYER_ZONEN = "Zonen"
LAYER_BESCHRIFTUNG = "Beschriftung"
LAYER_BIN = "Bin"
LAYER_BIN_RASTER = "Bin_Raster"

TOLERANZ_MM = 0.05           # Vereinfachung gerasterter Umrisse (wie für den 3D-Körper)
RASTER_MM = 0.05             # Raster der Vereinigung Tasche + Mulde
_LOCH_MIN_MM2 = 1.0          # kleinere Löcher in der Vereinigung sind Rasterreste


def taschenkonturen(t: em.Tasche) -> list[Kontur]:
    """Außenkontur und Löcher der Tasche mit Rest-Offset. Ohne Offset die Kontur selbst, sonst wie der Körper:
    Offset im Raster, dann zu Geraden und Bögen vereinfacht."""
    return versetzte_konturen(t.aussen, t.innen, t.rest_offset_mm, t.punkte)


def versetzte_konturen(aussen: Kontur, innen: list[Kontur], offset_mm: float,
                       punkte: np.ndarray | None = None) -> list[Kontur]:
    """Außenkontur und Löcher um `offset_mm` versetzt (Offset im Raster, dann vereinfacht); ohne Offset unverändert."""
    if abs(offset_mm) < 1e-6:
        return [aussen, *innen]
    if punkte is None:
        punkte = kontur_abtasten(aussen)
    ergebnis = [vereinfachen(offset_punkte(punkte, offset_mm), TOLERANZ_MM, Darstellung.GEOMETRIE)]
    for k in innen:
        loch = offset_punkte(kontur_abtasten(k), offset_mm, loch=True)
        if len(loch) >= 3:
            ergebnis.append(vereinfachen(loch, TOLERANZ_MM, Darstellung.GEOMETRIE))
    return ergebnis


def kontur_inhalt(eintrag) -> ExportInhalt:
    """Nur die Kontur eines Werkzeugs im Werkzeugrahmen (Block 86): Ebene „Kontur“ die gespeicherte Kontur roh,
    Ebene „Tasche“ mit Standard-Offset (abzüglich des schon enthaltenen), Ebene „Linie“ die Kontur der Linienebene,
    wie gespeichert und im selben Rahmen (Block 144, nur wenn es eine gibt)."""
    tasche = versetzte_konturen(eintrag.aussen, list(eintrag.innen), em.OFFSET_STANDARD_MM - eintrag.offset_enthalten_mm)
    linie = getattr(eintrag, "linie", None)
    return ExportInhalt([eintrag.aussen, *eintrag.innen],
                        weitere=[Layer(LAYER_TASCHE, tasche, farbe_dxf=5, farbe_svg="#3366cc", staerke_mm=0.2),
                                 *linien_layer([linie.kontur] if linie is not None else [])])


def muldenkontur(m: em.Mulde) -> Kontur:
    """Langloch um die Achse der Mulde aus zwei Geraden und zwei Halbkreisen, gegen den Uhrzeigersinn;
    Achse gleich Punkt: Kreis aus zwei Halbkreisen."""
    r = m.breite_mm / 2
    a, b = np.asarray(m.a, dtype=float), np.asarray(m.b, dtype=float)
    laenge = float(np.hypot(*(b - a)))
    if laenge < 1e-9:
        p1, p2 = (float(a[0] + r), float(a[1])), (float(a[0] - r), float(a[1]))
        return Kontur([Segment(p1, p2, 1.0), Segment(p2, p1, 1.0)])
    d = (b - a) / laenge
    n = np.array([-d[1], d[0]])                      # links der Achse
    p1, p2, p3, p4 = (tuple(map(float, q)) for q in (a - r * n, b - r * n, b + r * n, a + r * n))
    return Kontur([Segment(p1, p2), Segment(p2, p3, 1.0), Segment(p3, p4), Segment(p4, p1, 1.0)])


def formkontur(f: em.FormImBin) -> Kontur:
    """Umriss einer Form gegen den Uhrzeigersinn: Kreis aus zwei Halbkreisen, Rechteck aus vier Geraden und, mit
    Eckenradius, vier Viertelkreisen (ein Langloch ist ein Rechteck mit der halben kürzeren Seite als Radius),
    Sechskant aus sechs Geraden."""
    mx, my = f.mitte
    if f.art == em.FORM_KREIS:
        r = f.breite_mm / 2
        p1, p2 = (mx + r, my), (mx - r, my)
        return Kontur([Segment(p1, p2, 1.0), Segment(p2, p1, 1.0)])
    if f.art == em.FORM_SECHSKANT:                   # sechs Geraden durch die Ecken
        p = f.umriss(schritt_mm=1e6)
        ecken = [tuple(map(float, q)) for q in p[::len(p) // 6]]
        return Kontur([Segment(ecken[i], ecken[(i + 1) % 6]) for i in range(6)])
    hb, hl, r = f.breite_mm / 2, f.laenge_mm / 2, f.eckenradius_mm
    w = math.radians(f.drehung_grad)
    c, s = math.cos(w), math.sin(w)

    def punkt(x: float, y: float) -> tuple[float, float]:
        return (mx + c * x - s * y, my + s * x + c * y)

    bogen = math.tan(math.pi / 8)
    segmente = []
    ecken = [((hb - r, -hl), (hb, -hl + r)), ((hb, hl - r), (hb - r, hl)),
             ((-hb + r, hl), (-hb, hl - r)), ((-hb, -hl + r), (-hb + r, -hl))]
    for i, (anfang, ende) in enumerate(ecken):
        if r > 1e-6:
            segmente.append(Segment(punkt(*anfang), punkt(*ende), bogen))
        naechster = ecken[(i + 1) % 4][0]
        if math.dist(ende, naechster) > 1e-6:
            segmente.append(Segment(punkt(*ende), punkt(*naechster)))
    return Kontur(segmente)


def zonenkontur(z: em.ZoneImBin) -> Kontur:
    """Umriss einer Zone als geschlossener Linienzug aus Geraden."""
    p = z.umriss
    return Kontur([Segment(tuple(map(float, p[i])), tuple(map(float, p[(i + 1) % len(p)]))) for i in range(len(p))])


def beschriftungskonturen(x: em.BeschriftungImBin, schritt_mm: float = 0.2) -> list[Kontur]:
    """Umrisse der Zeichen auf der Ebene als geschlossene Linienzüge; Zeichen neben der Ebene fehlen wie im Körper."""
    ergebnis = []
    for zeichen, auf in zip(x.zeichen, x.auf_ebene):
        if not auf:
            continue
        for k in zeichen:
            p = k.punkte(schritt_mm)
            if len(p) >= 3:
                ergebnis.append(Kontur([Segment(tuple(map(float, p[i])), tuple(map(float, p[(i + 1) % len(p)])))
                                        for i in range(len(p))]))
    return ergebnis


def binkontur(breite_mm: float, tiefe_mm: float, radius_mm: float = gm.ECKRADIUS_MM,
              mitte: tuple[float, float] = (0.0, 0.0)) -> Kontur:
    """Außenumriss des Bins: Rechteck mittig um `mitte` (sonst den Ursprung) mit Viertelkreisen an den Ecken."""
    bx, by = breite_mm / 2, tiefe_mm / 2
    r = min(radius_mm, bx, by)
    w = math.tan(math.pi / 8)                        # Bulge eines Viertelkreises
    mx, my = mitte
    punkte = [((mx + bx - r, my - by), (mx + bx, my - by + r)), ((mx + bx, my + by - r), (mx + bx - r, my + by)),
              ((mx - bx + r, my + by), (mx - bx, my + by - r)), ((mx - bx, my - by + r), (mx - bx + r, my - by))]
    segmente = []
    for i, (anfang, ende) in enumerate(punkte):
        segmente.append(Segment(anfang, ende, w))
        naechster = punkte[(i + 1) % 4][0]
        segmente.append(Segment(ende, naechster))
    return Kontur(segmente)


def _vereinigung(taschen: list[list[Kontur]], mulden: list[em.Mulde]) -> list[Kontur]:
    """Schnittkontur: Taschen ohne Mulde und ohne Nachbarn wie in „Tasche“, jede zusammenhängende Gruppe mit einer
    Mulde oder mehreren Taschen als Vereinigung im Raster, zu Geraden und Bögen vereinfacht."""
    if not mulden:
        return [k for ks in taschen for k in ks]
    flaechen = [kontur_abtasten(ks[0], 0.1) for ks in taschen] + [kontur_abtasten(muldenkontur(m), 0.1)
                                                                   for m in mulden]
    alles = np.vstack(flaechen)
    r = em._Raster(*(alles.min(axis=0) - 1.0), *(alles.max(axis=0) + 1.0), RASTER_MM)
    maske = r.leer()
    taschenmasken = []
    for ks in taschen:
        t = r.fuellen(r.leer(), kontur_abtasten(ks[0], 0.1))
        for loch in ks[1:]:
            t &= cv2.bitwise_not(r.fuellen(r.leer(), kontur_abtasten(loch, 0.1)))
        taschenmasken.append(t)
        maske |= t
    muldenmaske = r.leer()
    for m in mulden:
        r.fuellen(muldenmaske, kontur_abtasten(muldenkontur(m), 0.1))
    maske |= muldenmaske
    anzahl, etiketten, stats, _ = cv2.connectedComponentsWithStats(maske)
    ergebnis: list[Kontur] = []
    gerastert = np.zeros(anzahl, bool)
    for i in range(1, anzahl):
        x, y, w, h = stats[i, :4]
        fenster = np.s_[y:y + h, x:x + w]
        teil = etiketten[fenster] == i
        drin = [j for j, t in enumerate(taschenmasken) if np.any(t[fenster][teil])]
        if len(drin) == 1 and not np.any(muldenmaske[fenster][teil]):
            ergebnis.extend(taschen[drin[0]])
        else:
            gerastert[i] = True
    if gerastert.any():
        auswahl = np.where(gerastert[etiketten], 255, 0).astype(np.uint8)
        # alle Randpixel (wie `offset_punkte`): die Anpassung von Bögen braucht dichte Punkte
        konturen, _ = cv2.findContours(auswahl, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        for k in konturen:
            punkte = k.reshape(-1, 2).astype(float) * r.raster + r.ursprung
            if len(punkte) >= 8 and abs(em._flaeche(punkte)) >= _LOCH_MIN_MM2:
                ergebnis.append(vereinfachen(punkte, TOLERANZ_MM, Darstellung.GEOMETRIE))
    return ergebnis


def _polygon_kontur(p: np.ndarray) -> Kontur:
    return Kontur([Segment(tuple(map(float, p[i])), tuple(map(float, p[(i + 1) % len(p)]))) for i in range(len(p))])


def linienkonturen(einsatz: em.Einsatz, liste: list[em.Tasche], schilder: list | None = None) -> list[Kontur]:
    """Konturen des Layers „Linie“ (Block 144): je Werkzeug mit eingeschalteter Linie die Kanten seines Bands, wenn
    der Farbboden mitgedruckt wird; sonst (aus oder als Einlage) die Linienkontur als Information. Braucht
    `manifold3d` nur, wenn es ein Band geben kann."""
    an = [t for t in liste if t.linie is not None and t.linie_an]
    if not an:
        return []
    if not einsatz.boden_farbig or einsatz.faecher is not None:
        return [t.linie for t in an]
    from . import netzkern as nk
    baender = nk.linien_baender(einsatz, liste, schilder=schilder)
    return [_polygon_kontur(q) for b in baender.values() for q in nk.linien_polygone(b)]


def export_inhalt(einsatz: em.Einsatz, bibliothek) -> ExportInhalt:
    """Alle Layer des Einsatzes; Werkzeuge, die in der Bibliothek fehlen, fallen weg."""
    liste, _ = em.taschen(einsatz, bibliothek)
    mulden = em.mulden_aufloesen(einsatz, liste)
    formen = [f for f in em.formen_aufloesen(einsatz, liste) if not f.wirkungslos]
    zonen = [z for z in em.zonen_aufloesen(einsatz, liste) if not z.wirkungslos and abs(z.relativ_mm) > 1e-6]
    taschen = [taschenkonturen(t) for t in liste]
    schilder = em.beschriftungen_aufloesen(einsatz, liste, mulden_liste=mulden)
    schale = em.schale(einsatz, liste)
    breite, tiefe = schale.aussen_mm
    schrift = [k for x in schilder for k in beschriftungskonturen(x)]
    x0, y0, x1, y1 = schale.koerper_rahmen
    bin_layer = [Layer(LAYER_BIN, [binkontur(x1 - x0, y1 - y0, mitte=((x0 + x1) / 2, (y0 + y1) / 2))], 5, "#3366cc",
                       0.2)]
    if schale.mit_ueberstand:
        bin_layer.append(Layer(LAYER_BIN_RASTER, [binkontur(breite, tiefe)], 5, "#7799dd", 0.1))
    return ExportInhalt([], weitere=[
        Layer(LAYER_WERKZEUG, [k for t in liste for k in (t.aussen, *t.innen)], 8, "#888888", 0.2),
        Layer(LAYER_TASCHE, [k for ks in taschen for k in ks], 7, "#000000", 0.3),
        Layer(LAYER_TASCHE_MULDEN, _vereinigung(taschen, mulden), 1, "#cc0000", 0.3),
        Layer(LAYER_MULDEN, [muldenkontur(m) for m in mulden], 3, "#009933", 0.2),
        Layer(LAYER_FORMEN, [formkontur(f) for f in formen], 6, "#cc33cc", 0.2),
        Layer(LAYER_ZONEN, [zonenkontur(z) for z in zonen], 4, "#00a0a0", 0.2),
        *([Layer(LAYER_BESCHRIFTUNG, schrift, 2, "#e8892b", 0.1)] if schrift else []),
        *linien_layer(linienkonturen(einsatz, liste)),
        *bin_layer,
    ])


def schreiben(einsatz: em.Einsatz, bibliothek, ziel: str | Path) -> list[Path]:
    """DXF und SVG mit dem Namen von `ziel`; liefert die geschriebenen Pfade."""
    ziel = Path(ziel)
    inhalt = export_inhalt(einsatz, bibliothek)
    dxf, svg = ziel.with_suffix(".dxf"), ziel.with_suffix(".svg")
    dxf_schreiben(inhalt, dxf)
    svg_schreiben(inhalt, svg)
    return [dxf, svg]
