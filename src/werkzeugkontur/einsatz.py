# SPDX-License-Identifier: GPL-3.0-or-later
"""Einsatz: Gridfinity-Bin mit Werkzeugtaschen (Lastenheft der Suite S21 bis S24, S28).

Block 37: ein Werkzeug je Einsatz, Größe und Höhe automatisch. Die Anordnung mehrerer
Werkzeuge folgt mit Block 38.

Konturen kommen aus der Bibliothek in mm (y nach oben), Bögen als Bulge. Für die Tasche
werden sie zu echten Kreisbögen in build123d, damit STEP und Fusion Bögen sehen.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import build123d as bd
import numpy as np

from . import gridfinity as g
from .bibliothek import Eintrag
from .geometrie import Darstellung, Kontur, Segment, abmessungen, kontur_abtasten, offset_punkte, vereinfachen
from .netz3d import Netz, netz_aus_teil, netz_vereinigen

from .einsatzmodell import (  # noqa: F401 – Standardwerte gehören zur Schnittstelle
    FASE_STANDARD_MM, OFFSET_STANDARD_MM, STEG_STANDARD_MM, TIEFE_OHNE_HOEHE_MM, TIEFE_ZUSCHLAG_MM, Befund, Einsatz,
    Platzierung, Tasche)
from . import einsatzmodell as em
from . import faecher as fc
from . import faecher_elemente as fe
from . import form_scoop as fs
from . import kantenfase as kf
from . import sparboden as sb
from .zeitnahme import phase
from .sprache import tx


def _bogenmitte(start: np.ndarray, ende: np.ndarray, bulge: float) -> np.ndarray:
    """Punkt in der Mitte des Bogens: auf der Mittelsenkrechten der Sehne, Pfeilhöhe = Bulge · halbe Sehne."""
    sehne = ende - start
    laenge = float(np.linalg.norm(sehne))
    normale = np.array([-sehne[1], sehne[0]]) / laenge        # links der Sehne
    # positiver Bulge = gegen den Uhrzeigersinn: der Bogen wölbt sich nach rechts der Laufrichtung
    return (start + ende) / 2 - normale * bulge * laenge / 2


def kontur_flaeche(kontur: Kontur, innen: list[Kontur] | None = None) -> bd.Face:
    """Kontur in mm als ebene Fläche bei z = 0; Bögen als Kreisbögen, Innenkonturen als Löcher."""
    def draht(k: Kontur) -> bd.Wire:
        kanten = []
        for s in k.segmente:
            a = np.array(s.start, dtype=float)
            e = np.array(s.ende, dtype=float)
            if np.linalg.norm(e - a) < 1e-6:
                continue
            if s.ist_bogen:
                m = _bogenmitte(a, e, s.bulge)
                kanten.append(bd.Edge.make_three_point_arc((*a, 0), (*m, 0), (*e, 0)))
            else:
                kanten.append(bd.Edge.make_line((*a, 0), (*e, 0)))
        return bd.Wire(kanten)

    flaeche = bd.Face(draht(kontur), [draht(k) for k in (innen or [])])
    if flaeche.normal_at().Z < 0:
        flaeche = flaeche.reversed() if hasattr(flaeche, "reversed") else flaeche
    return flaeche


@dataclass
class EinzelEinsatz:
    """Ergebnis von `einsatz_einzeln`: Körper und die Werte, die dazu geführt haben."""

    teil: bd.Shape
    schale: g.Schale
    tiefe_mm: float
    offset_mm: float
    drehung_grad: float               # Drehung der Kontur, damit die lange Seite in x liegt
    hoehe_fehlt: bool                 # Tiefe ohne Werkzeughöhe gewählt (S22a)
    warnungen: list[str] = field(default_factory=list)
    einsatz: Einsatz | None = None    # das gebaute Einsatz-Modell (für DXF und SVG)

    @property
    def name(self) -> str:
        s = self.schale
        return f"{s.breite}x{s.tiefe}x{s.hoehe}"


def ausrichtung_grad(kontur: Kontur, zuschlag_mm: float = 0.0) -> float:
    """Drehung (Grad, gegen den Uhrzeigersinn) für den kleinsten Bin, lange Seite in x.

    Kandidaten sind die Lage wie fotografiert (0° und 90°) und die Lage des flächenkleinsten Rechtecks
    (beide Drehrichtungen, statt sich auf die Winkelkonvention von OpenCV zu verlassen). Es gewinnt die
    kleinste Zahl Einheiten; bei Gleichstand bleibt das Werkzeug gerade, wie es auf dem Blatt lag.
    `zuschlag_mm` kommt je Seite auf das Maß (Offset und Rand).
    """
    punkte = kontur_abtasten(kontur)
    w = abmessungen(punkte).winkel_grad

    def kasten(grad: float) -> tuple[float, float]:
        r = math.radians(grad)
        d = punkte @ np.array([[math.cos(r), math.sin(r)], [-math.sin(r), math.cos(r)]])
        return float(np.ptp(d[:, 0])) + 2 * zuschlag_mm, float(np.ptp(d[:, 1])) + 2 * zuschlag_mm

    def bewertung(grad: float) -> tuple:
        bx, by = kasten(grad)
        einheiten = g.einheiten_fuer(bx) * g.einheiten_fuer(by)
        gerade = abs(((grad + 45) % 90) - 45) < 1e-6
        return einheiten, not gerade, bx * by

    bester = min((0.0, 90.0, -w, w, 90 - w, w - 90), key=bewertung)
    bx, by = kasten(bester)
    if by > bx:
        bester += 90
    return bester % 360


def taschentiefe(eintrag: Eintrag, tiefe_mm: float | None = None) -> tuple[float, bool]:
    """Tiefe der Tasche und ob die Werkzeughöhe gefehlt hat."""
    t = em.tasche_aufloesen(em.Einsatz(), em.Platzierung(eintrag.kennung, tiefe_mm=tiefe_mm), eintrag)
    return t.tiefe_mm, t.hoehe_fehlt


SEGMENTE_EXAKT = 200         # bis hierhin rechnet OpenCascade den Offset selbst, darüber das Raster
TOLERANZ_3D_MM = 0.05        # Vereinfachung dichter Konturen für den Körper


def _polygon_draht(punkte: np.ndarray, z: float) -> bd.Wire:
    return bd.Wire.make_polygon([bd.Vector(float(x), float(y), z) for x, y in punkte], close=True)


def _taschenflaeche(t: Tasche) -> bd.Face:
    """Grundfläche der Tasche mit Rest-Offset. Dichte Konturen (Polygone aus der Erfassung mit Tausenden
    Punkten) laufen über den Raster-Offset und eine Vereinfachung: OpenCascade braucht dafür sonst Minuten
    oder scheitert, und solange es rechnet, hält es die GIL – die Oberfläche friert ein."""
    segmente = len(t.aussen.segmente) + sum(len(k.segmente) for k in t.innen)
    if segmente <= SEGMENTE_EXAKT:
        try:
            flaeche = kontur_flaeche(t.aussen, t.innen)
            if abs(t.rest_offset_mm) > 1e-6:
                flaeche = bd.offset(flaeche, t.rest_offset_mm, kind=bd.Kind.ARC).face()
            return flaeche
        except Exception:                                # noqa: BLE001 – dann über das Raster
            pass
    aussen = vereinfachen(offset_punkte(t.punkte, t.rest_offset_mm), TOLERANZ_3D_MM, Darstellung.GEOMETRIE)
    innen = []
    for k in t.innen:
        loch = offset_punkte(kontur_abtasten(k), t.rest_offset_mm, loch=True)
        if len(loch) >= 3:
            innen.append(vereinfachen(loch, TOLERANZ_3D_MM, Darstellung.GEOMETRIE))
    return kontur_flaeche(aussen, innen)


def _taschenkoerper(t: Tasche, oben: float) -> bd.Shape:
    """Körper, der eine Tasche aus dem Bin schneidet: Kontur mit Rest-Offset, nach unten extrudiert. Die Fase kommt
    zuletzt über die ganze Öffnung (`_fasen`)."""
    with phase("flaeche"):
        flaeche = _taschenflaeche(t)
    return bd.extrude(flaeche.moved(bd.Location((0, 0, oben + 0.01))), amount=t.tiefe_mm + 0.01, dir=(0, 0, -1))


MULDE_ABSTAND_MM = em.MULDE_ABSTAND_MM     # gebaute Tiefen der Mulden: `einsatzmodell.mulden_tiefen`
_UEBER_OBERKANTE_MM = 0.01  # Schnittkörper ragen so weit über die Oberkante (nicht in die Lippe)


def _muldenprofil(radius: float, z_achse: float, z_oben: float, halb: bool) -> bd.Face:
    """Querschnitt der Mulde in der Ebene x = 0 (y quer, z hoch): Kreisbogen unten, darüber senkrechte Wände bis
    `z_oben` oder, flach, der Bogen bis `z_oben`. `halb`: nur y ≥ 0 (für die Enden, die rotiert werden)."""
    r = radius
    unten = z_achse - r

    def p(y: float, z: float) -> tuple[float, float, float]:
        return (0.0, y, z)

    if z_achse < z_oben - 1e-3:                          # runder Boden, senkrechte Wände
        rand, z_rand = r, z_achse
    else:                                                # flache Schale: Bogen bis zur Oberkante
        rand, z_rand = math.sqrt(max(r * r - (z_achse - z_oben) ** 2, 0.0)), z_oben
    winkel = math.atan2(rand, z_achse - z_rand)          # vom tiefsten Punkt bis zum Rand
    if halb:
        mitte = p(r * math.sin(winkel / 2), z_achse - r * math.cos(winkel / 2))
        kanten = [bd.Edge.make_three_point_arc(p(0, unten), mitte, p(rand, z_rand))]
        if z_rand < z_oben:
            kanten.append(bd.Edge.make_line(p(rand, z_rand), p(rand, z_oben)))
        kanten += [bd.Edge.make_line(p(rand, z_oben), p(0, z_oben)), bd.Edge.make_line(p(0, z_oben), p(0, unten))]
    else:
        kanten = [bd.Edge.make_three_point_arc(p(-rand, z_rand), p(0, unten), p(rand, z_rand))]
        if z_rand < z_oben:
            kanten.append(bd.Edge.make_line(p(rand, z_rand), p(rand, z_oben)))
        kanten.append(bd.Edge.make_line(p(rand, z_oben), p(-rand, z_oben)))
        if z_rand < z_oben:
            kanten.append(bd.Edge.make_line(p(-rand, z_oben), p(-rand, z_rand)))
    return bd.Face(bd.Wire(kanten))


def _muldenkoerper(m: em.Mulde, oben: float, tiefe: float, aufweitung: float = 0.0) -> bd.Shape:
    """Körper der Griffmulde: Querschnitt entlang der Achse extrudiert, an den Enden um 180° gedreht (halbkugelig);
    Achslänge 0: einmal ganz herum. Ein Stück statt Kapsel plus Langloch: dessen Wände lägen tangential am
    Zylinder. `aufweitung`: Fläche um so viel nach außen versetzt (gleiche Achse, Radius größer), für die
    Rundung."""
    r0 = em.muldenradius(m.breite_mm, tiefe)
    z_achse = oben - tiefe + r0
    r = r0 + aufweitung
    z_oben = oben + _UEBER_OBERKANTE_MM
    laenge = m.achslaenge_mm
    halb = _muldenprofil(r, z_achse, z_oben, True)
    if laenge < 1e-3:
        koerper = bd.Solid.revolve(halb, 360, bd.Axis.Z)
        winkel = 0.0
    else:
        mitte = bd.Solid.extrude(_muldenprofil(r, z_achse, z_oben, False), (laenge, 0, 0))
        anfang = bd.Solid.revolve(halb, 180, bd.Axis.Z)                   # x ≤ 0
        ende = bd.Pos(laenge, 0, 0) * (bd.Rot(0, 0, 180) * anfang)
        koerper = mitte.fuse(anfang, ende).clean()
        winkel = math.degrees(math.atan2(m.b[1] - m.a[1], m.b[0] - m.a[0]))
    return bd.Pos(m.a[0], m.a[1], 0) * (bd.Rot(0, 0, winkel) * koerper)


RUNDUNG_STUFEN = 6          # Stufen der Rundung zwischen Mulde und Taschenwand (bei 3 mm je 0,5 mm)


def _wandband(t: Tasche, oben: float, abstand: float) -> bd.Solid:
    """Taschenumriss um `abstand` ins Material vergrößert, vom Taschenboden (knapp darüber) bis über die Oberkante."""
    umriss = vereinfachen(offset_punkte(t.punkte, t.rest_offset_mm + abstand), TOLERANZ_3D_MM, Darstellung.GEOMETRIE)
    unten = oben - t.tiefe_mm + MULDE_ABSTAND_MM
    flaeche = kontur_flaeche(umriss, []).moved(bd.Location((0, 0, unten)))
    return bd.Solid.extrude(flaeche, (0, 0, oben + _UEBER_OBERKANTE_MM - unten))


def _rundung_an_tasche(m: em.Mulde, t: Tasche, oben: float, tiefe: float) -> list[bd.Shape]:
    """Rundet die ganze Schnittkante von Mulde und Taschenwand: senkrechte Wände und runden Boden der Mulde.

    Ein Punkt im Material mit Abstand d zur Muldenfläche und e zur Taschenwand fällt weg, wenn er außerhalb des
    Viertelkreises mit Radius r liegt: d < r, e < r − √(r² − (r − d)²). Angenähert als Treppe aus RUNDUNG_STUFEN
    Stufen: Mulde um d aufgeweitet (gleiche Achse) geschnitten mit dem Wandband der Breite e, e jeweils in der
    Mitte der Stufe genommen. Das fillet von OpenCascade scheiterte an schräg geschnittenen, geschwungenen
    Taschenwänden schon an einzelnen Kanten; diese Körper sind einfache Schnitte und gelingen."""
    r = m.rundung_mm
    teile = []
    for k in range(1, RUNDUNG_STUFEN + 1):
        d = r * k / RUNDUNG_STUFEN
        mitte = r * (k - 0.5) / RUNDUNG_STUFEN
        e = r - math.sqrt(max(r * r - (r - mitte) ** 2, 0.0))
        if e < 0.02:
            continue
        stufe = _muldenkoerper(m, oben, tiefe, d) & _wandband(t, oben, e)
        if stufe.volume > 1e-6:
            teile.append(stufe)
    return teile


def _muldenschnitte(liste: list[Tasche], mulden: list[em.Mulde], tiefen: list[float], oben: float,
                    warnungen: list[str]) -> list[bd.Shape]:
    """Schnittkörper der Griffmulden samt Rundung. An geschnittenen Taschen rundet `_rundung_an_tasche` die ganze
    Schnittkante, auch am runden Muldenboden. Wo zwei Mulden sich schneiden, bleiben die senkrechten
    Rundungsflächen aus dem Modell (`rundungsflaechen`): von oben bis zur Wandtiefe der Mulde, höchstens bis zur
    Wandtiefe der geschnittenen Mulde. `tiefen`: gebaute Tiefen (`einsatzmodell.mulden_tiefen`)."""
    waende = {m.id: t - em.muldenradius(m.breite_mm, t) for m, t in zip(mulden, tiefen)}
    waende |= {t.platzierung.id: t.tiefe_mm - MULDE_ABSTAND_MM for t in liste}
    taschen = {t.platzierung.id: t for t in liste}
    flaechen = em.rundungsflaechen(liste, mulden)
    stege = em.steg_abtrag(liste, mulden)
    ergebnis = []
    for m, tiefe, (rundung, gegenstuecke), (steg, steg_ids) in zip(mulden, tiefen, flaechen, stege):
        wer = tx("befunde.koerper.griffmulde", name=m.name) if m.name else tx("befunde.koerper.freie_griffmulde")
        try:
            koerper = _muldenkoerper(m, oben, tiefe)
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.mulde_nicht_erzeugt", wer=wer, fehler=fehler))
            continue
        an_taschen = [taschen[i] for i in gegenstuecke if i in taschen]
        if m.rundung_mm > 0 and an_taschen:
            try:
                stufen = [s for t in an_taschen for s in _rundung_an_tasche(m, t, oben, tiefe)]
                if stufen:
                    koerper = koerper.fuse(*stufen).clean()
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.rundung_liess_nicht_erzeugen", wer=wer, fehler=fehler))
                koerper = _muldenkoerper(m, oben, tiefe)
        if steg:                    # schmaler Steg neben der Mulde: auf Länge der Rundung weg (Block 103)
            try:
                unten = oben - min(taschen[i].tiefe_mm for i in steg_ids) + MULDE_ABSTAND_MM
                weit = _muldenkoerper(m, oben, tiefe, m.rundung_mm)
                for p in steg:
                    flaeche = bd.Face(_polygon_draht(p, unten))
                    koerper = koerper.fuse(weit & bd.Solid.extrude(flaeche, (0, 0, oben + _UEBER_OBERKANTE_MM - unten)))
                koerper = koerper.clean()
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.schmaler_steg_liess_nicht", wer=wer, fehler=fehler))
        mulden_gegen = [i for i in gegenstuecke if i not in taschen]
        wand = min([waende[m.id]] + [waende[i] for i in mulden_gegen]) if mulden_gegen else 0.0
        if rundung and mulden_gegen and wand > MULDE_ABSTAND_MM:
            vorher = koerper        # fuse liefert neue Körper: Rundung an Taschen und Steg-Abtrag bleiben (Block 101a)
            try:
                for p in rundung:
                    flaeche = bd.Face(_polygon_draht(p, oben + _UEBER_OBERKANTE_MM))
                    koerper = koerper.fuse(bd.Solid.extrude(flaeche, (0, 0, -(wand + _UEBER_OBERKANTE_MM))))
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.rundung_liess_nicht_erzeugen", wer=wer, fehler=fehler))
                koerper = vorher
        ergebnis.append(koerper)
    return ergebnis


# Formen und Zonen: Stufen im Taschenboden (S37, S37a)

FUELLUNG_UNTER_BODEN_MM = 0.3   # Sockel reicht so weit unter den Taschenboden ins Material: ein Körper, keine Haut


def _form_flaeche(f: em.FormImBin) -> bd.Face:
    """Kreis, abgerundetes Rechteck, Langloch oder Sechskant bei z = 0 mit echten Kreisen und Bögen (für STEP und
    Fusion)."""
    if f.art == em.FORM_KREIS:
        flaeche = bd.Circle(f.breite_mm / 2).face()
    elif f.art == em.FORM_SECHSKANT:
        ecken = em.form_umriss(em.FORM_SECHSKANT, (0.0, 0.0), 0.0, f.breite_mm, f.breite_mm, 0.0, schritt_mm=1e6)
        flaeche = bd.Face(_polygon_draht(ecken[::len(ecken) // 6], 0.0))
    elif f.art == em.FORM_LANGLOCH and abs(f.breite_mm - f.laenge_mm) > 0.02:
        lang, kurz = max(f.breite_mm, f.laenge_mm), min(f.breite_mm, f.laenge_mm)
        flaeche = bd.SlotOverall(lang, kurz, rotation=0 if f.breite_mm >= f.laenge_mm else 90).face()
    else:
        r = min(f.eckenradius_mm, min(f.breite_mm, f.laenge_mm) / 2 - 0.01)
        flaeche = (bd.RectangleRounded(f.breite_mm, f.laenge_mm, r) if r >= 0.01 else
                   bd.Rectangle(f.breite_mm, f.laenge_mm)).face()
    return bd.Pos(f.mitte[0], f.mitte[1], 0) * (bd.Rot(0, 0, f.drehung_grad) * flaeche)


def _stufen_flaeche(s: em.Stufe) -> bd.Face:
    if s.form is not None:
        return _form_flaeche(s.form)
    p = np.asarray(s.umriss, dtype=float)
    return kontur_flaeche(Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % len(p)])) for i in range(len(p))]))


def _prisma(flaeche: bd.Face, z0: float, z1: float) -> bd.Solid:
    """Fläche von z0 bis z1 extrudiert; Richtung fest, die Normale einer Fläche aus `kontur_flaeche` kann unten liegen."""
    return bd.extrude(flaeche.moved(bd.Location((0, 0, z0))), amount=z1 - z0, dir=(0, 0, 1))


def _stufen_schneiden(teil: bd.Shape, liste: list[Tasche], stufen: list[em.Stufe], oben: float,
                      scoops: dict[str, fs.FormScoopLage] | None = None) -> bd.Shape:
    """Stufen in einen Bin bauen, dessen Taschen schon geschnitten sind. Rang für Rang: erst füllen, wo eine Stufe ihre
    Tasche flacher macht (Sockel; in Block 45 auch eine flachere Zone), von knapp unter dem tiefsten Boden darunter
    bis zur Stufe und auf die Tasche beschnitten; dann alle Stufen des Rangs von oben bis zu ihrer Tiefe schneiden.
    So gewinnt im Rang die tiefste und der höhere Rang vor dem niedrigeren, wie in `einsatzmodell.boden_tiefe`.
    Stufenkanten bleiben senkrecht; die Fase oben (auch an freien Formen) kommt zuletzt über die ganze Öffnung.
    `scoops` (Block 140, `form_scoop.nach_form`): Rechtecke mit Scoop schneiden ohne dessen Füllkörper."""
    taschen = {t.platzierung.id: t for t in liste}
    tiefste = {t.platzierung.id: t.tiefe_mm for t in liste}
    taschenflaechen: dict[str, bd.Face] = {}
    unten_min = g.FUSS_HOEHE_MM + 0.05

    def beschnitten(s: em.Stufe, koerper: bd.Shape, z0: float, z1: float) -> bd.Shape:
        t = taschen[s.tasche_id]
        if s.tasche_id not in taschenflaechen:
            taschenflaechen[s.tasche_id] = _taschenflaeche(t)
        return koerper & _prisma(taschenflaechen[s.tasche_id], z0 - 0.01, z1 + 0.01)

    for rang in sorted({s.rang for s in stufen}):
        im_rang = [s for s in stufen if s.rang == rang and (s.tasche_id is None or s.tasche_id in taschen)]
        fuellen = []
        for s in im_rang:
            if s.tasche_id is not None and s.tiefe_mm < tiefste[s.tasche_id] - 1e-6:
                z0 = max(oben - tiefste[s.tasche_id] - FUELLUNG_UNTER_BODEN_MM, unten_min)
                z1 = oben - s.tiefe_mm
                fuellen.append(beschnitten(s, _prisma(_stufen_flaeche(s), z0, z1), z0, z1))
        if fuellen:
            teil = teil.fuse(*fuellen).clean() if len(fuellen) > 1 else teil.fuse(fuellen[0]).clean()
        schnitte = []
        for s in im_rang:
            if s.tiefe_mm < 0.01:
                continue                                  # Sockel bis zur Oberkante: nichts zu schneiden
            z0, z1 = oben - s.tiefe_mm, oben + 0.01
            k = _prisma(_stufen_flaeche(s), z0, z1)
            if s.nur_in_tasche:
                k = beschnitten(s, k, z0, z1)
            if scoops and s.id in scoops:
                k = k - form_scoop_koerper(scoops[s.id], oben)
            schnitte.append(k)
        if schnitte:
            teil = (teil - _vereinigt(schnitte)).clean()
        for s in im_rang:
            if s.tasche_id is not None:
                tiefste[s.tasche_id] = max(tiefste[s.tasche_id], s.tiefe_mm)
    return teil


@dataclass
class EinsatzKoerper:
    """Ergebnis von `einsatz_koerper`. `teil` ist der Körper für STL und STEP (einfarbig: Schrift vertieft oder
    erhaben angesetzt); mit zwei Farben stehen in `grund` und `farbe` die beiden Körper der 3MF (S27, S27b), sonst
    sind beide None."""

    teil: bd.Shape
    schale: g.Schale
    taschen: list[Tasche]
    befunde: list[Befund]                # Prüfungen aus dem Datenmodell
    warnungen: list[str] = field(default_factory=list)   # Meldungen beim Bau des Körpers
    mulden: list[em.Mulde] = field(default_factory=list)
    formen: list[em.FormImBin] = field(default_factory=list)
    beschriftungen: list[em.BeschriftungImBin] = field(default_factory=list)
    grund: bd.Shape | None = None        # zweifarbig: Körper in der Grundfarbe
    farbe: bd.Shape | None = None        # zweifarbig: Körper in der zweiten Farbe
    # Block 131 (nur mit `einlagen=True`): Einlagen und Labels eingebaut, geprüfte Zapfen und Label-Taschen
    einlagen: list[bd.Shape] = field(default_factory=list)
    labels: list[tuple[bd.Shape, bd.Shape | None]] = field(default_factory=list)
    zapfen: list[em.ZapfenImBin] = field(default_factory=list)
    label_taschen: list[em.LabelTasche] = field(default_factory=list)
    # Block 135: je Einlage (gleiche Reihenfolge) der Körper der Schrift in der Grundfarbe oder None
    einlage_schrift: list = field(default_factory=list)


def _kern(einsatz: Einsatz, liste: list[Tasche], schale: g.Schale, fase: bool, bin_gemerkt: bool,
          warnungen: list[str], sparen: bool = True, mit_mulden: bool = True
          ) -> tuple[bd.Shape, list[em.FormImBin], list[em.Stufe], list[em.Mulde], list[float]]:
    """Bin mit Taschen, Formen, Zonen und Griffmulden, ohne Beschriftung. `fase` False: ohne Fase an den Öffnungen,
    `sparen` False: ohne die Hohlräume des sparenden Bodens, `mit_mulden` False: ohne Griffmulden (alles Hilfskörper
    für die Farbschicht). Zuletzt die gebauten Tiefen der Mulden, leer, wenn sie nicht geschnitten sind (wie
    `netzkern`: dann keine Aussparung der Einlage und keine Farbschicht in den Mulden)."""
    with phase("bin"):
        teil = g.bin_koerper(schale, gemerkt=bin_gemerkt)
    oben = schale.oberkante_mm
    if einsatz.faecher is not None:
        # Bin mit Fächern (Block 88): Innenraum minus Trennwände; sonst ist nichts zu schneiden (`em.bauform`)
        with phase("faecher"):
            teil = (teil - faecher_raum(einsatz, schale)).clean()
        fach_formen = em.fach_formen_gebaut(einsatz, liste)
        if fach_formen:
            try:
                with phase("fach_formen"):
                    mit = _fach_formen_bauen(teil, einsatz, fach_formen, oben)
                    if not mit.is_valid:
                        raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
                teil = mit
            except Exception as fehler:                  # noqa: BLE001 – Geometriekern meldet vieles
                warnungen.append(tx("befunde.koerper.formen_zonen_liessen_nicht", fehler=fehler))
    with phase("taschen"):
        with phase("koerper"):
            schnitte = [_taschenkoerper(t, oben) for t in liste]
        if schnitte:
            with phase("schnitt"):
                with phase("vereinigung"):
                    vereint = _vereinigt(schnitte)
                with phase("boolean"):
                    teil = (teil - vereint).clean()
    formen = em.formen_aufloesen(einsatz, liste)
    stufen = em.stufen(einsatz, liste, formen)
    if stufen:
        # nach den Taschen, vor den Mulden (Mulden bleiben auf der Tiefe der Grundtasche, S37a)
        try:
            with phase("stufen"):
                mit = _stufen_schneiden(teil, liste, stufen, oben, fs.nach_form(einsatz, formen))
                if not mit.is_valid:
                    raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
            teil = mit
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.formen_zonen_liessen_nicht", fehler=fehler))
    mulden = em.mulden_aufloesen(einsatz, liste)
    tiefen = em.mulden_tiefen(einsatz, liste, mulden, stufen)
    gebaut: list[float] = []
    if mulden and mit_mulden:
        # erst die Taschen, dann die Mulden: scheitern die Mulden, bleibt der Einsatz ohne sie
        try:
            with phase("mulden"):
                with phase("koerper"):
                    mulden_schnitte = _muldenschnitte(liste, mulden, tiefen, oben, warnungen)
                if mulden_schnitte:
                    with phase("boolean"):
                        mit = (teil - _vereinigt(mulden_schnitte)).clean()
                        if not mit.is_valid:
                            raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
                    teil = mit
            gebaut = tiefen
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.griffmulden_liessen_nicht_schneiden", fehler=fehler))
    if fase:
        with phase("fase"):
            teil = _fasen(einsatz, liste, oben, teil, formen, stufen, mulden, warnungen)
    if einsatz.boden_sparen and sparen and not bin_gemerkt:
        # nicht in der 3D-Vorschau (gemerkter Bin): der Schnitt kostet etwa eine Sekunde, und von oben sieht man
        # die Hohlräume nicht; der Designer nennt das gesparte Volumen
        teil = _boden_sparen(einsatz, liste, schale, teil, warnungen)
    return teil, formen, stufen, mulden, gebaut


def faecher_raum(einsatz: Einsatz, schale: g.Schale) -> bd.Shape:
    """Schneidender Körper des Innenraums mit Fächern (`faecher`): vom Boden bis zur Wandoberkante, ohne Lippe etwas
    darüber; die Trennwände bleiben stehen, mit Lippe bis `TRENNWAND_UNTER_LIPPE_MM` unter der Oberkante."""
    r = fc.innenraum(einsatz)
    oben = schale.oberkante_mm
    raum = g.innenraum_koerper(r.breite, r.tiefe, fc.eckradius_mm(), fc.boden_z(einsatz), oben, not schale.lippe,
                               fc.fachwaende(einsatz, g._UEBERSTAND), fc.wandhoehe_mm(einsatz, oben),
                               ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), _zwickel(einsatz))
    scoops = scoop_koerper(einsatz)
    return raum - scoops if scoops is not None else raum


def _zwickel(einsatz: Einsatz) -> list[tuple]:
    """Zwickel an den Stößen der Trennwände (Block 140) für `gridfinity.innenraum_koerper`, wie
    `netzkern.zwickel_querschnitt`."""
    ergebnis = []
    for z in fc.zwickel(einsatz):
        q = z.rechteck(fc.ZWICKEL_UEBER_MM)
        ergebnis.append((q.x0, q.y0, q.x1, q.y1, *z.mitte, z.radius_mm))
    return ergebnis


def scoop_koerper(einsatz: Einsatz) -> bd.Shape | None:
    """Füllkörper der gebauten Scoops (Block 136, `faecher.scoops_wirksam`): je Scoop ein Quader über den Grundriss
    `koerper` vom Fachboden (etwas darunter) bis Radius hoch, minus dem Zylinder mit dem Radius, dessen Achse Radius
    vor der Wandfläche und Radius über dem Boden entlang der Wand läuft. Vom Innenraum abgezogen bleibt die
    Viertelkreis-Hohlkehle stehen, mit dem Eckradius des Innenraums verschnitten. None ohne Scoop."""
    boden = fc.boden_z(einsatz)
    teile = [scoop_fuellkoerper(s.koerper, s.wand, s.radius_mm, s.wandflaeche, boden)
             for s in fc.scoops_wirksam(einsatz)]
    if not teile:
        return None
    return teile[0].fuse(*teile[1:]) if len(teile) > 1 else teile[0]


def scoop_fuellkoerper(k, wand: str, r: float, wandflaeche: float, boden: float, hoehe: float | None = None,
                       mitte: tuple[float, float] | None = None, drehung_grad: float = 0.0) -> bd.Shape:
    """Füllkörper eines Scoops (Block 136, allgemein seit Block 140; wie `netzkern.scoop_fuellkoerper`): Quader über
    dem Grundriss `k` (achsparalleles Rechteck) von `faecher.SCOOP_UEBER_MM` unter `boden` bis `hoehe` (ohne Angabe
    der Radius) darüber, minus dem Zylinder mit Radius `r`, dessen Achse `r` vor der Wandfläche (`wandflaeche` auf der
    Achse quer zur Wand) und `r` über dem Boden entlang der Wand läuft. Mit `mitte` wird der Körper aus lokalen
    Koordinaten um `drehung_grad` gedreht und dorthin geschoben (Scoop an einer Rechteck-Form)."""
    unten = fc.SCOOP_UEBER_MM
    h = r if hoehe is None else hoehe
    quader = bd.Pos((k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2, boden - unten) * bd.Box(
        k.x1 - k.x0, k.y1 - k.y0, h + unten, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    if wand in ("vorne", "hinten"):
        achse = wandflaeche + (r if wand == "vorne" else -r)
        zylinder = bd.Pos((k.x0 + k.x1) / 2, achse, boden + r) * bd.Cylinder(
            r, k.x1 - k.x0 + 2.0, rotation=(0, 90, 0))
    else:
        achse = wandflaeche + (r if wand == "links" else -r)
        zylinder = bd.Pos(achse, (k.y0 + k.y1) / 2, boden + r) * bd.Cylinder(
            r, k.y1 - k.y0 + 2.0, rotation=(90, 0, 0))
    koerper = quader - zylinder
    if mitte is not None:
        koerper = bd.Pos(mitte[0], mitte[1], 0) * (bd.Rot(0, 0, drehung_grad) * koerper)
    return koerper


def form_scoop_koerper(x: fs.FormScoopLage, oben: float) -> bd.Shape:
    """Füllkörper des Scoops an einer Rechteck-Form (Block 140) im Bin; der Schnitt der Form verliert ihn."""
    return scoop_fuellkoerper(x.koerper_lokal, x.wand, x.radius_mm, x.wandflaeche_lokal, oben - x.boden_tiefe_mm,
                              x.hoehe_mm, x.mitte, x.drehung_grad)


def _fach_form_koerper(einsatz: Einsatz, f: em.FormImBin, oben: float, formen=()) -> bd.Solid:
    """Schnitt einer vertieften bzw. Körper einer erhöhenden Form im Fach (`faecher_elemente.form_hoehen`); ein
    Rechteck mit Scoop (Block 140) schneidet ohne dessen Füllkörper."""
    k = _prisma(_form_flaeche(f), *fe.form_hoehen(einsatz, f, oben, formen))
    x = fs.lage(f) if not f.erhoehend and f.form.scoop is not None else None
    if x is not None and x.wirksam:
        k = k - form_scoop_koerper(x, oben)
    return k


def _fach_formen_bauen(teil: bd.Shape, einsatz: Einsatz, formen: list[em.FormImBin], oben: float) -> bd.Shape:
    """Formen im Bin mit Fächern (Block 136) in den geschnittenen Innenraum bauen: erst die vertieften in den
    Fachboden schneiden, dann die Sockel ansetzen (an einer Wand verschmelzen sie mit ihr), wie der Netzkern."""
    schnitte = [_fach_form_koerper(einsatz, f, oben) for f in formen if not f.erhoehend]
    if schnitte:
        teil = (teil - _vereinigt(schnitte)).clean()
    sockel = [_fach_form_koerper(einsatz, f, oben, formen) for f in formen if f.erhoehend]
    if sockel:
        teil = teil.fuse(*sockel).clean()
    return teil


def faecher_farbschicht(einsatz: Einsatz, teil: bd.Shape) -> bd.Shape | None:
    """Farbschicht eines Bins mit Fächern (S27b, Block 127): unter dem ganzen Fachboden, Fläche des Innenraums ohne
    Trennwände, `farbschicht_mm` dick (`faecher.farbschicht_z`), geschnitten mit dem Körper. Das Prisma reicht oben
    etwas in den leeren Innenraum, damit keine Fläche auf dem Fachboden liegt. Formen im Fach (Block 136): erhöhende
    und vertiefte ohne „Farbiger Boden“ nehmen ihre Fläche heraus, vertiefte mit bekommen die Schicht unter ihrem
    Boden (wie `netzkern.faecher_farbschicht`)."""
    z0, z1 = fc.farbschicht_z(einsatz)
    r = fc.innenraum(einsatz)
    prisma = g.innenraum_koerper(r.breite, r.tiefe, fc.eckradius_mm(), z0, z1 + fc.FARBSCHICHT_UEBER_MM, False,
                                 fc.fachwaende(einsatz, g._UEBERSTAND), None, ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2),
                                 _zwickel(einsatz))
    formen = em.fach_formen_gebaut(einsatz, [])
    ohne = [_prisma(_form_flaeche(f), z0 - 0.1, z1 + fc.FARBSCHICHT_UEBER_MM + 0.1) for f in formen
            if fe.farbschicht_ohne(f)]
    # nicht unter der Rampe eines Rechtecks mit Scoop (Block 140), auch nicht auf Höhe des Fachbodens
    rampen = fs.nach_form(einsatz, formen)
    ohne += [_scoop_grundriss(x, z0 - 0.1, z1 + fc.FARBSCHICHT_UEBER_MM + 0.1) for x in rampen.values()]
    # nicht unter der Rampe eines Scoops (Block 136): sie steht auf dem Boden, eine Einlage endet an ihrem Fuß
    ohne += [bd.Pos((k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2, z0 - g._UEBERSTAND) * bd.Box(
        k.x1 - k.x0, k.y1 - k.y0, z1 - z0 + fc.FARBSCHICHT_UEBER_MM + 2 * g._UEBERSTAND,
        align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)) for k in fc.farbschicht_ohne(einsatz)]
    if ohne:
        prisma = prisma - _vereinigt(ohne)
    teile = []
    schicht = teil & prisma
    if schicht is not None and schicht.volume > 1e-6:
        teile.append(schicht)
    if formen:
        oben = em.schale(einsatz, []).oberkante_mm
        dicke = z1 - z0
        # ein Sockel in der Vertiefung bleibt bis zum Fuß in der Grundfarbe (Block 136, Merge)
        sockel = [f for f in formen if f.erhoehend]
        for f in formen:
            if not fe.farbschicht_ohne(f):
                b = oben - f.tiefe_mm
                prisma_f = _prisma(_form_flaeche(f), b - dicke, b + fe.FARBE_UEBER_BODEN_MM)
                darin = [s for s in sockel if fe.ueberlappt(s.umriss(), f.umriss())]
                if darin:
                    prisma_f = prisma_f - _vereinigt([_prisma(_form_flaeche(s), b - dicke - 0.1,
                                                              b + fe.FARBE_UEBER_BODEN_MM + 0.1) for s in darin])
                if f.id in rampen:
                    prisma_f = prisma_f - _scoop_grundriss(rampen[f.id], b - dicke - 0.1,
                                                           b + fe.FARBE_UEBER_BODEN_MM + 0.1)
                k = teil & prisma_f
                if k is not None and k.volume > 1e-6:
                    teile.append(k)
    if not teile:
        return None
    return (_in_einem(teile).clean() if len(teile) > 1 else teile[0].clean())


def _fasen(einsatz: Einsatz, liste: list[Tasche], oben: float, teil: bd.Shape, formen: list[em.FormImBin],
           stufen: list[em.Stufe], mulden: list[em.Mulde], warnungen: list[str]) -> bd.Shape:
    """Fase an der Oberkante jeder Öffnung in einem Zug (S24, `kantenfase`), mit dem Wert der Öffnung."""
    with phase("oeffnungen"):
        oeffnungen = em.oeffnungen(einsatz, liste, mulden, formen)
    if not any(o.fase_mm > 0 for o in oeffnungen):
        return teil
    sockel = em.sockel_umrisse(stufen)

    def auf_sockel(punkte: np.ndarray) -> np.ndarray:
        drin = np.zeros(len(punkte), bool)
        for u in sockel:
            drin |= em._abstaende(punkte, u, 1.0) > 0
        return drin

    try:
        ergebnis = kf.fasen(teil, oben, lambda p: em.oeffnung_zuordnen(oeffnungen, p),
                            lambda i: oeffnungen[i].fase_mm, lambda i: oeffnungen[i].name, auf_sockel)
    except Exception as fehler:                          # noqa: BLE001 – Geometriekern meldet vieles
        warnungen.append(tx("befunde.koerper.fase_liess_nicht_erzeugen", fehler=fehler))
        return teil
    warnungen += ergebnis.warnungen
    return ergebnis.teil


def _schichtkoerper(schicht: sb.Schicht) -> list[bd.Shape]:
    koerper = []
    for aussen, loecher in schicht.flaechen:
        # Richtung ausdrücklich: Konturen aus OpenCV laufen mal so, mal so herum
        prisma = bd.extrude(bd.Face(_polygon_draht(aussen, schicht.z0)), amount=schicht.z1 - schicht.z0,
                            dir=(0, 0, 1))
        for loch in loecher:
            prisma = prisma - bd.extrude(bd.Face(_polygon_draht(loch, schicht.z0 - 0.01)),
                                         amount=schicht.z1 - schicht.z0 + 0.02, dir=(0, 0, 1))
        koerper.append(prisma)
    return koerper


def _boden_sparen(einsatz: Einsatz, liste: list[Tasche], schale: g.Schale, teil: bd.Shape,
                  warnungen: list[str]) -> bd.Shape:
    """Hohlräume des materialsparenden Bodens (S31) von unten aus dem Körper schneiden. Scheitert das, bleibt der
    Boden voll und eine Warnung sagt es."""
    try:
        boden = sb.hohlraeume_gemerkt(einsatz, liste, schale)
        if not boden.schichten:
            if boden.hinweis:
                warnungen.append(boden.hinweis)
            return teil
        schnitte = [k for s in boden.schichten for k in _schichtkoerper(s)]
        mit = (teil - _in_einem(schnitte)).clean()
        if not mit.is_valid:
            raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
        return mit
    except Exception as fehler:                          # noqa: BLE001 – Geometriekern meldet vieles
        warnungen.append(tx("befunde.koerper.sparender_boden_liess_nicht", fehler=fehler))
        return teil


def einsatz_koerper(einsatz: Einsatz, bibliothek, druckbett: em.Druckbett = em.H2D_EINE_DUESE,
                    bin_gemerkt: bool = False, farben: bool | None = False, einlagen: bool = False) -> EinsatzKoerper:
    """Bin mit allen Taschen eines Einsatzes. Fehlende Einträge fehlen auch als Tasche und stehen in den Befunden.

    `bin_gemerkt`: den vollen Bin aus dem Zwischenspeicher nehmen (3D-Vorschau, nur unter
    `gridfinity.GEOMETRIE_SPERRE`); dann schneidet eine Änderung an den Werkzeugen nur die Taschen neu.

    `farben` (S27, S27b): False baut nur `teil` einfarbig, Schrift vertieft oder erhaben angesetzt (STL, STEP). Braucht
    der Einsatz eine zweite Farbe, baut None zusätzlich `grund` und `farbe` (Export), True nur diese, dann ist `teil`
    gleich `grund` (Vorschau). Ohne zweite Farbe bleiben `grund` und `farbe` None.

    Block 131: Bei „Einlage separat“ hat der Bin die Vertiefung der Farbschicht und die Bohrungen der Zapfen, bei
    „Label separat“ die Label-Taschen statt der Schrift (wie `netzkern.netzkern_koerper`). Mit `einlagen` stehen
    Einlagen und Labels eingebaut in `einlagen` und `labels`.
    """
    with phase("vorbereitung"):
        with phase("pruefen"):
            befunde = em.pruefen(einsatz, bibliothek, druckbett)
        einsatz = em.bauform(einsatz)
        with phase("taschen"):
            liste, _ = em.taschen(einsatz, bibliothek)
        with phase("schale"):
            schale = em.schale(einsatz, liste)
    warnungen: list[str] = []
    teil, formen, stufen, mulden, gebaut = _kern(einsatz, liste, schale, True, bin_gemerkt, warnungen)
    with phase("schrift_aufloesen"):
        schilder = em.beschriftungen_aufloesen(einsatz, liste, stufen, mulden)
    taschen_label = em.label_taschen(einsatz, schilder, schale)
    ausgespart = em.schrift_ausgespart(einsatz, schilder, liste, stufen, mulden)
    in_einlage = em.schrift_in_einlage(einsatz, schilder, liste, stufen, mulden)   # Block 135
    baender = {}                                         # Werkzeuglinie (Block 144), nur mitgedruckt, wie im Netzkern
    if einsatz.boden_farbig and einsatz.zweifarbig and farben is not False:
        try:
            from . import netzkern as nk
            with phase("werkzeuglinie"):
                baender = nk.linien_teile(einsatz, liste, stufen, schilder)
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.werkzeuglinie_liess_nicht", fehler=fehler))
    if taschen_label:
        try:
            with phase("label_taschen"):
                teil = (teil - _in_einem([label_tasche_koerper(t) for t in taschen_label])).clean()
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.label_liess_nicht", fehler=fehler))
            taschen_label = []
    einlage_schicht, zapfen, stuecke = None, [], None
    if einsatz.boden_einlage:
        try:
            with phase("einlage"):
                einlage_schicht = farbschicht(einsatz, liste, schale, teil, bin_gemerkt, warnungen, gebaut)
                if einlage_schicht is not None:
                    dicke = max(einsatz.farbschicht_mm, 0.1)
                    aussparungen = [k for x in schilder if x.id in ausgespart
                                    for k in _schrift_koerper(x, _ebene_z(x, schale) - dicke - FARBE_UNTER_SCHICHT_MM
                                                              - UEBER_EBENE_MM, _ebene_z(x, schale) + UEBER_EBENE_MM)]
                    if aussparungen:
                        einlage_schicht = (einlage_schicht - _in_einem(aussparungen)).clean()
                    stuecke = einlage_stuecke(einsatz, einlage_schicht, schale,
                                              em.einlage_ebenen(einsatz, liste, stufen, schale),
                                              em.einlage_mulden(einsatz, mulden, schale, gebaut),
                                              [x for x in schilder if x.id in in_einlage])
                    # Vertiefung nur, wo eine Einlage liegt; der Rest der Schicht bleibt Grundfarbe
                    einlage_schicht = ((einlage_schicht & _in_einem(
                        [_prisma(f, z0, z1) for f, z0, z1 in stuecke.vertiefung])).clean()
                        if stuecke.vertiefung else None)
                    zapfen = em.zapfen_aufloesen(einsatz, liste, schale, stufen, mulden, None, schilder)
                    abzug = ([einlage_schicht] if einlage_schicht is not None else []) + [
                        bohrung_koerper(einsatz, z) for z in zapfen if z.wirksam]
                    if abzug:
                        mit = (teil - _in_einem(abzug)).clean()
                        if not mit.is_valid:
                            raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
                        teil = mit
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.einlage_liess_nicht", fehler=fehler))
            einlage_schicht, zapfen, stuecke = None, [], None
    schilder = [] if einsatz.label_separat else [x for x in schilder if x.id not in in_einlage and (
        x.id not in ausgespart or einsatz.erhaben)]
    grund = farbe = None
    roh = teil
    if einsatz.zweifarbig and farben is not False:
        with phase("farbschicht_gesamt"):
            grund, farbe = _zweifarbig(einsatz, liste, schale, roh, schilder, bin_gemerkt, warnungen, gebaut,
                                       baender)
    if farben is not True or grund is None:
        with phase("schrift"):
            teil = _einfarbig(roh, schilder, schale, einsatz, warnungen)
    else:
        teil = grund
    with phase("is_valid"):
        gueltig = teil.is_valid
    if not gueltig:
        warnungen.append(tx("befunde.koerper.koerper_geometrisch_ungueltig_vor"))
    if farben is True:
        grund = None if farbe is None else teil
    ergebnis = EinsatzKoerper(teil, schale, liste, befunde, warnungen, mulden, formen, schilder, grund, farbe,
                              zapfen=zapfen, label_taschen=taschen_label)
    if einlagen and einlage_schicht is not None and stuecke is not None:
        try:
            with phase("einlagen"):
                paare = einlagen_aus_stuecken(einsatz, stuecke, zapfen)
                ergebnis.einlagen = [k_ for k_, _s in paare]
                ergebnis.einlage_schrift = [s_ for _k, s_ in paare]
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.einlagen_fehlen", fehler=fehler))
    if einlagen and taschen_label:
        try:
            with phase("labels"):
                ergebnis.labels = [label_teile(einsatz, t) for t in taschen_label]
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            warnungen.append(tx("befunde.koerper.label_liess_nicht", fehler=fehler))
    return ergebnis


# Einlage, Zapfen und Label (S99 bis S101, Block 131); gleiche Regeln wie im Netzkern (`netzkern`)

def _oben(f: bd.Face) -> bd.Face:
    """Dieselbe Fläche mit Normale nach +z."""
    return f if f.normal_at().Z > 0 else bd.Shape.cast(f.wrapped.Reversed())


ABTASTUNG_MM = 0.05              # Abstand der Punkte, wenn Schnittflächen für den 2D-Kern abgetastet werden


def _draht_punkte(w: bd.Wire) -> np.ndarray:
    """Umriss eines Drahts als Punkte: Kante für Kante in Reihenfolge des Drahts, Geraden nur mit ihren Endpunkten,
    gebogene Kanten alle ABTASTUNG_MM; Eckpunkte sind immer dabei (sonst schneidet die Abtastung Ecken ab)."""
    from OCP.BRepTools import BRepTools_WireExplorer
    stuecke: list[np.ndarray] = []
    erkunder = BRepTools_WireExplorer(w.wrapped)
    while erkunder.More():
        kante = bd.Edge(erkunder.Current())
        erkunder.Next()
        if kante.length < 1e-9:
            continue
        if kante.geom_type == bd.GeomType.LINE:
            q = [kante.position_at(0.0), kante.position_at(1.0)]
        else:
            n = max(4, int(math.ceil(kante.length / ABTASTUNG_MM)))
            q = kante.positions([i / n for i in range(n + 1)])
        stuecke.append(np.array([(v.X, v.Y) for v in q], dtype=np.float64))
    if not stuecke:
        return np.zeros((0, 2))
    # Richtung jeder Kante an die vorige anschließen (die Parameter laufen nicht immer mit dem Draht)
    if len(stuecke) > 1:
        a, b = stuecke[0], stuecke[1]
        if min(np.linalg.norm(a[0] - b[0]), np.linalg.norm(a[0] - b[-1])) < \
                min(np.linalg.norm(a[-1] - b[0]), np.linalg.norm(a[-1] - b[-1])):
            stuecke[0] = a[::-1]
    punkte = [stuecke[0]]
    for q in stuecke[1:]:
        ende = punkte[-1][-1]
        if np.linalg.norm(q[-1] - ende) < np.linalg.norm(q[0] - ende):
            q = q[::-1]
        punkte.append(q[1:])
    p = np.vstack(punkte)
    if len(p) > 1 and np.linalg.norm(p[0] - p[-1]) < 1e-9:
        p = p[:-1]
    return p


def _als_querschnitt(flaechen: list[bd.Face]):
    """Flächen auf z = 0 abgetastet als `manifold3d.CrossSection` (Löcher nach gerader/ungerader Regel, die Richtung
    der Drähte spielt keine Rolle)."""
    import manifold3d as m3
    polygone = [_draht_punkte(w) for f in flaechen for w in [f.outer_wire()] + list(f.inner_wires())]
    return m3.CrossSection([q for q in polygone if len(q) >= 3], m3.FillRule.EvenOdd)


def _polygon_draht_xy(p) -> bd.Wire:
    return bd.Wire.make_polygon([bd.Vector(float(x), float(y), 0.0) for x, y in p], close=True)


def _aus_querschnitt(cs) -> list[bd.Face]:
    """`CrossSection` als ebene Flächen auf z = 0 (je Stück Außenumriss mit Löchern, gerade Kanten)."""
    ergebnis = []
    for stueck in cs.simplify(0.002).decompose():      # fast gleiche Punkte verderben die Vernetzung
        polygone = [np.asarray(q, dtype=float) for q in stueck.to_polygons() if len(q) >= 3]
        if not polygone:
            continue
        flaeche = [0.5 * float(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))
                   for q in polygone]
        i = int(np.argmax(flaeche))
        loecher = [_polygon_draht_xy(q) for j, q in enumerate(polygone) if j != i and abs(flaeche[j]) > 1e-9]
        f = bd.Face(_polygon_draht_xy(polygone[i]), loecher) if loecher else bd.Face(_polygon_draht_xy(polygone[i]))
        ergebnis.append(_oben(f))
    return ergebnis


@dataclass
class EinlageStuecke:
    """Wie `netzkern.EinlageStuecke`, als Flächen auf z = 0: Querschnitte der Einlagen je mit der Höhe ihrer
    Oberkante, und die Bereiche der Schicht, die Vertiefung werden (je (Fläche, z0, z1)). `schrift` (Block 135): je
    Einlage die Flächen der Schrift in ihr oder None."""
    einlagen: list = field(default_factory=list)
    vertiefung: list = field(default_factory=list)
    schrift: list = field(default_factory=list)


VERTIEFUNG_ZUGABE_MM = 0.02      # Vertiefung im B-Rep so viel größer, damit am abgetasteten Rand keine Haut bleibt
ABTAST_RAND_MM = 0.005           # Einlage im B-Rep so viel kleiner: Sehnen der Abtastung an gebogenen Rändern (Schrift)
                                 # schneiden sonst bei Spiel 0 in den Bin


def einlage_stuecke(einsatz: Einsatz, schicht: bd.Shape, schale: g.Schale, ebenen: list,
                    mulden: list = (), schilder: list = ()) -> EinlageStuecke:
    """Farbschicht nach Bodenhöhen in Einlagen zerlegt mit demselben 2D-Kern wie im Netzkern
    (`netzkern.einlage_stuecke_flaechen`): die exakten Schnittflächen je Ebene werden fein abgetastet (ABTASTUNG_MM),
    Versatz, Tragfähigkeit (Ø 2 mm), Lippe, Mulden und abgeschnürte Lappen rechnet der 2D-Kern. So bauen beide Kerne
    dieselben Teile; die Einlagen haben im B-Rep gerade Kanten in feiner Teilung. Die Vertiefung ist um
    VERTIEFUNG_ZUGABE_MM größer und wird mit der exakten Schicht geschnitten. `schilder`: Schrift in der Einlage
    (Block 135), geteilt mit `netzkern.einlage_schrift_teilen` wie im Netzkern."""
    import manifold3d as m3
    from . import netzkern as nk
    flaechen = []
    for ebene in ebenen:
        unten = _schnitt(schicht, ebene.unter)
        if not unten:
            continue
        oben = _schnitt(schicht, ebene.ueber)
        flaechen.append((ebene, _als_querschnitt(unten), _als_querschnitt(oben) if oben else None))
    roh = nk.einlage_stuecke_flaechen(einsatz, flaechen, schale, mulden)
    klein = [(cs.offset(-ABTAST_RAND_MM, m3.JoinType.Miter), z) for cs, z in roh.einlagen]
    texte = nk.einlage_schrift_teilen(klein, nk.einlage_schriften(list(schilder), schale)) if schilder else \
        [None] * len(klein)
    erg = EinlageStuecke()
    for (cs, z), text in zip(klein, texte):
        for stueck in cs.decompose():
            flaechen = _aus_querschnitt(stueck)
            drin = None if text is None else text ^ stueck
            for i, f in enumerate(flaechen):
                erg.einlagen.append((f, z))
                if i or drin is None or drin.is_empty() or drin.area() < 1e-6:
                    erg.schrift.append(None)
                else:
                    erg.schrift.append(_aus_querschnitt(drin))
    for cs, z0, z1 in roh.vertiefung:
        groesser = cs.offset(VERTIEFUNG_ZUGABE_MM, m3.JoinType.Miter)
        erg.vertiefung += [(f, z0, z1) for f in _aus_querschnitt(groesser)]
    return erg


def einlagen_aus_stuecken(einsatz: Einsatz, stuecke: EinlageStuecke, zapfen: list[em.ZapfenImBin]
                          ) -> list[tuple[bd.Shape, bd.Shape | None]]:
    """Einlagen eingebaut wie `netzkern.einlagen_aus_stuecken` als (Einlage, Schrift oder None): je Querschnitt ein
    flacher Körper unter seiner Ebene, mit den wirksamen Zapfen, deren Mitte unter dem vollen Querschnitt liegt;
    Schrift in der Einlage (Block 135) zweifarbig als eigener Körper oder vertieft von der Sichtseite."""
    dicke = max(einsatz.farbschicht_mm, 0.1)
    art = em.einlage_schrift_art(einsatz)
    schriften = stuecke.schrift or [None] * len(stuecke.einlagen)
    ergebnis = []
    for (stueck, z), text in zip(stuecke.einlagen, schriften):
        k = _prisma(stueck, z - dicke, z)
        stifte = [zapfen_koerper(z_) for z_ in zapfen
                  if z_.wirksam and k.is_inside(bd.Vector(z_.x, z_.y, z_.z_unten + 0.02))]
        if text is None:
            ergebnis.append((k.fuse(*stifte).clean() if stifte else k, None))
            continue
        text_flaechen = text
        if art == em.EINLAGE_SCHRIFT_FARBIG:
            # die Einlage ist der volle Körper ohne die Schrift (eine Grenze für beide, keine Durchdringung)
            schrift = _in_einem([_prisma(f, z - dicke, z) for f in text_flaechen]).clean()
            rest = (k - schrift).clean()
            stifte = [(st - schrift).clean() for st in stifte]
            ergebnis.append(((rest.fuse(*stifte).clean() if stifte else rest), schrift))
        else:
            tiefe = em.einlage_schrift_tiefe(einsatz)
            voll = k.fuse(*stifte).clean() if stifte else k
            if tiefe > 0.01:
                voll = (voll - _in_einem([_prisma(f, z - tiefe, z + 0.05) for f in text_flaechen])).clean()
            ergebnis.append((voll, None))
    return ergebnis


def einlage_einfarbig(einlage: bd.Shape, schrift: bd.Shape | None, einsatz: Einsatz) -> bd.Shape:
    """Einfarbige Fassung einer zweifarbigen Einlage für STEP wie `netzkern.einlage_einfarbig`: Schrift vertieft
    statt gefüllt, Körper eingebaut übergeben (Sichtseite oben), danach `druck_lage_einlage`."""
    if schrift is None:
        return einlage
    tiefe = em.einlage_einfarbig_tiefe(einsatz)
    r = schrift.bounding_box()
    unten = r.max.Z - tiefe if tiefe > 0.01 else r.max.Z
    if unten <= r.min.Z + 1e-6:
        return einlage
    x0, y0, x1, y1 = r.min.X - 1, r.min.Y - 1, r.max.X + 1, r.max.Y + 1
    kasten = bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, r.min.Z - 1) * bd.Box(
        x1 - x0, y1 - y0, unten - r.min.Z + 1, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    return einlage.fuse(schrift & kasten).clean()


def _schnitt(schicht: bd.Shape, z: float) -> list[bd.Face]:
    """Querschnitt eines Körpers auf der Höhe z als Flächen (Unterseite einer dünnen Scheibe ab z)."""
    r = schicht.bounding_box()
    x0, y0, x1, y1 = r.min.X - 1, r.min.Y - 1, r.max.X + 1, r.max.Y + 1
    kasten = bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, z) * bd.Box(
        x1 - x0, y1 - y0, 0.002, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    scheibe = schicht & kasten
    if scheibe is None or scheibe.volume <= 1e-12:
        return []
    return [bd.Pos(0, 0, -z) * f for f in scheibe.clean().faces()
            if abs(f.center().Z - z) < 1e-6 and f.normal_at().Z < -0.5]


def zapfen_koerper(z: em.ZapfenImBin, ueber: float | None = None) -> bd.Solid:
    """Zapfen eingebaut wie `netzkern.zapfen_koerper`; `ueber` None: IN_GRUND_MM."""
    ueber = IN_GRUND_MM if ueber is None else ueber
    return bd.Pos(z.x, z.y, z.z_unten - em.ZAPFEN_HOEHE_MM) * bd.Cylinder(
        em.ZAPFEN_DURCHMESSER_MM / 2, em.ZAPFEN_HOEHE_MM + ueber,
        align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def bohrung_koerper(einsatz: Einsatz, z: em.ZapfenImBin) -> bd.Solid:
    """Bohrung im Bin wie `netzkern.bohrung_koerper`."""
    return bd.Pos(z.x, z.y, z.z_unten - em.BOHRUNG_TIEFE_MM) * bd.Cylinder(
        em.bohrung_radius(einsatz), em.BOHRUNG_TIEFE_MM + 0.05,
        align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def _rechteck_rund(t: em.LabelTasche, rand: float) -> bd.Face:
    """Rechteck der Label-Tasche wie `netzkern._rechteck_rund`, mit echten Bögen in den Ecken."""
    b, h = t.breite_mm + 2 * rand, t.hoehe_mm + 2 * rand
    flaeche = (bd.RectangleRounded(b, h, rand) if rand > 1e-6 else bd.Rectangle(b, h)).faces()[0]
    mx, my = t.schild.mitte
    lx, ly = t.mitte_lokal
    return bd.Pos(mx, my, 0) * bd.Rot(0, 0, t.drehung_grad) * bd.Pos(lx, ly, 0) * flaeche


def label_tasche_koerper(t: em.LabelTasche) -> bd.Solid:
    """Tasche des Labels im Bin wie `netzkern.label_tasche_koerper`."""
    return _prisma(_rechteck_rund(t, em.LABEL_RAND_MM), t.z_oben - em.LABEL_DICKE_MM, t.z_oben + _UEBER_OBERKANTE_MM)


def label_teile(einsatz: Einsatz, t: em.LabelTasche) -> tuple[bd.Shape, bd.Shape | None]:
    """Label eingebaut wie `netzkern.label_teile`: Platte und erhabene Schrift (zwei Teile)."""
    spiel = min(max(einsatz.einlage_spiel_mm, 0.0), em.LABEL_RAND_MM)
    platte = _prisma(_rechteck_rund(t, em.LABEL_RAND_MM - spiel), t.z_oben - em.LABEL_DICKE_MM, t.z_oben)
    teile = _schrift_koerper(t.schild, t.z_oben, t.z_oben + em.label_schrift_mm(einsatz), alle=True)
    return platte, (_in_einem(teile).clean() if teile else None)


def druck_lage_einlage(teil: bd.Shape, schrift: bd.Shape | None = None):
    """Einlage für den Druck wie `netzkern.druck_lage_einlage`: 180° um die x-Achse, Sichtseite auf z = 0; mit
    `schrift` (Block 135) beide gleich verschoben, Ergebnis (Einlage, Schrift)."""
    g_ = bd.Rot(180, 0, 0) * teil
    gs = None if schrift is None else bd.Rot(180, 0, 0) * schrift
    r = g_.bounding_box() if gs is None else bd.Compound(children=[g_, gs]).bounding_box()
    lage = bd.Pos(-(r.min.X + r.max.X) / 2, -(r.min.Y + r.max.Y) / 2, -r.min.Z)
    return lage * g_ if gs is None else (lage * g_, lage * gs)


def druck_lage_label(t: em.LabelTasche, teile) -> list:
    """Teile eines Labels für den Druck wie `netzkern.druck_lage_label`."""
    mx, my = t.schild.mitte
    lx, ly = t.mitte_lokal

    def lage(k):
        if k is None:
            return None
        return bd.Pos(-lx, -ly, -(t.z_oben - em.LABEL_DICKE_MM)) * (bd.Rot(0, 0, -t.drehung_grad)
                                                                    * (bd.Pos(-mx, -my, 0) * k))
    return [lage(k) for k in teile]


# Beschriftung und zweite Farbe (S27, S27b, S27c)

UEBER_EBENE_MM = 0.01            # Schnittkörper der Schrift ragen so weit über ihre Ebene
FARBE_UNTER_SCHICHT_MM = 0.0     # Aussparung im farbigen Boden geht genau durch die Schicht (Grundfarbe bündig)
REST_UNTER_SCHRIFT_MM = em.REST_UNTER_SCHRIFT_MM
IN_GRUND_MM = 0.01               # erhabene Schrift reicht so weit in den Körper, an den sie angesetzt wird
BAND_ZUGABE_MM = 0.02            # Band der Farbschicht je Element etwas höher als die Schicht
# Aussparungen in der Farbschicht (Schrift im farbigen Boden, Werkzeuglinie) reichen über das Band hinaus: Der
# Netzkern lässt an Taschenwänden flache Keile der Schicht bis zur Bandoberkante über dem Boden stehen, die eine
# nur UEBER_EBENE_MM hohe Aussparung zudecken (Block 144f, Lücken der Werkzeuglinie in der 3D-Vorschau)
AUSSPARUNG_UEBER_MM = BAND_ZUGABE_MM + UEBER_EBENE_MM
EINLAGE_OEFFNEN_MM = 0.1         # Querschnitt der Einlage so weit zusätzlich nach innen und zurück (Block 131)


def _kante(seg) -> bd.Edge:
    if seg[0] == "linie":
        return bd.Edge.make_line((*seg[1], 0), (*seg[2], 0))
    return bd.Edge.make_bezier((*seg[1], 0), (*seg[2], 0), (*seg[3], 0))


def _schrift_draht(kontur) -> bd.Wire:
    return bd.Wire([_kante(s) for s in kontur.segmente
                    if math.dist(s[1], s[-1]) > 1e-6 or s[0] != "linie"])


def zeichen_flaechen(zeichen: list) -> list[bd.Face]:
    """Flächen eines Zeichens (Umrisse im Bin, `schrift.Kontur`) bei z = 0: jeder äußere Umriss mit den Löchern, die in
    ihm liegen; Bögen als quadratische Bézierkurven (echte Kurven im STEP)."""
    aussen = [k for k in zeichen if not k.loch]
    loecher = [k for k in zeichen if k.loch]
    zuordnung: dict[int, list] = {i: [] for i in range(len(aussen))}
    punkte = [k.punkte(0.5) for k in aussen]
    for loch in loecher:
        probe = loch.segmente[0][1]
        for i, p in enumerate(punkte):
            if em._innen(np.asarray(probe), p):
                zuordnung[i].append(loch)
                break
    flaechen = []
    for i, k in enumerate(aussen):
        f = bd.Face(_schrift_draht(k), [_schrift_draht(l) for l in zuordnung[i]])
        flaechen.append(f)
    return flaechen


def _schrift_koerper(x: em.BeschriftungImBin, z0: float, z1: float, alle: bool = False) -> list[bd.Shape]:
    """Prismen der Zeichen auf der Ebene von z0 bis z1; Zeichen neben der Ebene fallen weg (`alle`: nicht, für das
    Label)."""
    teile = []
    for zeichen, auf in zip(x.zeichen, (True,) * len(x.zeichen) if alle else x.auf_ebene):
        if not auf:
            continue
        for f in zeichen_flaechen(zeichen):
            teile.append(_prisma(f, z0, z1))
    return teile


def _ebene_z(x: em.BeschriftungImBin, schale: g.Schale) -> float:
    return schale.oberkante_mm - x.ebene_mm


def _schrift_tiefe(einsatz: Einsatz, z_ebene: float, tiefe_mm: float,
                   x: em.BeschriftungImBin | None = None) -> float:
    """Tiefe einer Vertiefung, höchstens so, dass über dem Fuß REST_UNTER_SCHRIFT_MM bleibt (im Bin mit Fächern auch
    über einem Loch unter der Beschriftung `x`). Die Prüfung meldet die Begrenzung (Befund „schrift_tiefe“, Block 70)."""
    umriss = x.umriss() if x is not None and einsatz.faecher is not None else None
    return em.schrift_tiefe_begrenzt(z_ebene, tiefe_mm, einsatz, umriss)


def _schrift_schnitte(einsatz: Einsatz, schilder: list[em.BeschriftungImBin], schale: g.Schale,
                      auswahl=lambda x: True) -> list[bd.Shape]:
    """Schnittkörper der vertieften Schrift aller (ausgewählten) Beschriftungen mit Ebene."""
    schnitte = []
    for x in schilder:
        if x.ebene_mm is None or not auswahl(x):
            continue
        z = _ebene_z(x, schale)
        tiefe = _schrift_tiefe(einsatz, z, einsatz.schrift_tiefe_mm, x)
        if tiefe > 0.01:
            schnitte += _schrift_koerper(x, z - tiefe, z + UEBER_EBENE_MM)
    return schnitte


def _erhebungen(einsatz: Einsatz, schilder: list[em.BeschriftungImBin], schale: g.Schale,
                unten_mm: float) -> list[bd.Shape]:
    """Prismen der erhabenen Schrift (Block 70) von der Ebene um `unten_mm` tiefer bis zur Höhe der Schrift."""
    h = em.schrift_hoehe(einsatz)
    teile = []
    for x in schilder:
        if x.ebene_mm is None:
            continue
        z = _ebene_z(x, schale)
        teile += _schrift_koerper(x, z - unten_mm, z + h)
    return teile


def _einfarbig(teil: bd.Shape, schilder: list[em.BeschriftungImBin], schale: g.Schale, einsatz: Einsatz,
               warnungen: list[str]) -> bd.Shape:
    """Alle Beschriftungen einfarbig (STL und STEP): vertieft geschnitten oder, erhaben, mit dem Körper vereinigt.
    Zweifarbig gefüllt ist einfarbig vertieft."""
    if not schilder:
        return teil
    try:
        if einsatz.erhaben:
            teile = _erhebungen(einsatz, schilder, schale, IN_GRUND_MM)
            if not teile:
                return teil
            mit = teil.fuse(_in_einem(teile)).clean()
        else:
            schnitte = _schrift_schnitte(einsatz, schilder, schale)
            if not schnitte:
                return teil
            mit = (teil - _in_einem(schnitte)).clean()
        if not mit.is_valid:
            raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
        return mit
    except Exception as fehler:                          # noqa: BLE001 – Geometriekern meldet vieles
        warnungen.append(tx("befunde.koerper.beschriftung_ansetzen" if einsatz.erhaben else
                            "befunde.koerper.beschriftung_schneiden", fehler=fehler))
        return teil


_vertiefen = _einfarbig                                  # früherer Name


def _farbbereich(einsatz: Einsatz, liste: list[Tasche], schale: g.Schale, dicke: float,
                 stufen: list[em.Stufe]) -> tuple[bd.Shape | None, list[bd.Face]]:
    """Raum, in dem die Farbschicht der Taschen, Zonen und Formen liegen darf (S27b, Block 70), nach der Regel von
    `einsatzmodell.farbig_an`, dazu die Flächen von Taschen und Stufen (für die Griffmulden).

    Je Element ein Band aus seiner Fläche, in der Höhe von seinem Boden eine Schichtdicke nach unten. Der Reihe nach
    (Taschen, Stufen nach Rang und Tiefe) kommt das Band dazu, wenn das Element farbig ist, sonst fällt es weg. Ein
    Band trifft nur die Schicht unter dem eigenen Boden; liegt ein anderer Boden an derselben Stelle mehr als eine
    Schichtdicke höher oder tiefer, bleibt dessen Schicht unberührt."""
    oben = schale.oberkante_mm
    werte = em.farbwerte(einsatz)
    taschenflaechen: dict[str, bd.Face] = {}
    belegt: list[bd.Face] = []
    bereich: bd.Shape | None = None

    def band(flaeche: bd.Face, z_boden: float) -> bd.Solid:
        return _prisma(flaeche, z_boden - dicke - BAND_ZUGABE_MM, z_boden + BAND_ZUGABE_MM)

    def malen(koerper: bd.Shape, an: bool) -> None:
        nonlocal bereich
        if an:
            bereich = koerper if bereich is None else bereich.fuse(koerper).clean()
        elif bereich is not None:
            bereich = (bereich - koerper).clean()

    for t in liste:
        f = _taschenflaeche(t)
        taschenflaechen[t.platzierung.id] = f
        belegt.append(f)
        malen(band(f, oben - t.tiefe_mm), werte.get(t.platzierung.id, True))
    for s in em.stufen_farbfolge(stufen):
        f = _stufen_flaeche(s)
        belegt.append(f)
        an = werte.get(s.id, False)
        if s.tiefe_mm < 0.01 or (not an and bereich is None):
            continue                                    # Sockel bis zur Oberkante: kein Boden
        k = band(f, oben - s.tiefe_mm)
        if s.nur_in_tasche and s.tasche_id in taschenflaechen:
            k = k & _prisma(taschenflaechen[s.tasche_id], g.FUSS_HOEHE_MM, oben + 1.0)
        malen(k, an)
    # nicht unter der Rampe eines Rechtecks mit Scoop (Block 140): der farbige Boden endet an ihrem Fuß
    rampen = [_scoop_grundriss(x, g.FUSS_HOEHE_MM, oben + 1.0)
              for x in fs.rampen(einsatz, [s.form for s in stufen if s.form is not None])]
    if rampen and bereich is not None:
        bereich = (bereich - _vereinigt(rampen)).clean()
    return bereich, belegt


def _scoop_grundriss(x: fs.FormScoopLage, z0: float, z1: float) -> bd.Solid:
    """Prisma über dem Grundriss des Füllkörpers eines Scoops an einem Rechteck (Block 140)."""
    return _prisma(bd.Face(_polygon_draht(x.grundriss, 0.0)), z0, z1)


def _mulden_schicht(einsatz: Einsatz, liste: list[Tasche], schale: g.Schale, teil: bd.Shape, dicke: float,
                    mulden: list[em.Mulde], tiefen: list[float], belegt: list[bd.Face],
                    warnungen: list[str]) -> list[bd.Shape]:
    """Farbschicht im Boden der Griffmulden mit Kästchen (Block 70): der Muldenkörper um die Schichtdicke nach unten
    geschoben und mit dem Körper geschnitten, nur außerhalb von Taschen und Stufen (dort gehört der Boden ihnen)."""
    werte = em.farbwerte(einsatz)
    if not any(werte.get(m.id, False) for m in mulden):
        return []
    oben = schale.oberkante_mm
    teile = []
    for m, tiefe in zip(mulden, tiefen):                  # gebaute Tiefen wie `_muldenschnitte`
        if not werte.get(m.id, False):
            continue
        try:
            k = teil & _muldenkoerper(m, oben, tiefe).moved(bd.Location((0, 0, -dicke)))
            if belegt and k is not None:
                k = k - _in_einem([_prisma(f, g.FUSS_HOEHE_MM, oben + 2.0) for f in belegt])
            if k is not None and k.volume > 1e-6:
                teile.append(k.clean())
        except Exception as fehler:                      # noqa: BLE001 – Geometriekern meldet vieles
            wer = tx("befunde.koerper.griffmulde", name=m.name) if m.name else tx("befunde.koerper.freie_griffmulde")
            warnungen.append(tx("befunde.koerper.farbschicht_liess_nicht_bauen", wer=wer, fehler=fehler))
    return teile


def farbschicht(einsatz: Einsatz, liste: list[Tasche], schale: g.Schale, teil: bd.Shape, bin_gemerkt: bool,
                warnungen: list[str], tiefen: list[float] | None = None) -> bd.Shape | None:
    """Oberste Schicht der farbigen Böden in der Dicke `farbschicht_mm` (S27b, Block 70).

    Der Hohlraum der Taschen ohne Fase (voller Bin minus Körper ohne Fase) wird um die Schichtdicke nach unten
    geschoben und mit dem Körper geschnitten. So entsteht die Schicht unter allen Böden, die Wände bleiben frei, und
    unter der Fase entsteht kein farbiger Keil. Davon bleibt nur, was im Farbbereich liegt (`_farbbereich`):
    standardmäßig die Böden der Werkzeugtaschen samt ihren Zonen, dazu Elemente mit dem Kästchen „Farbschicht“."""
    if einsatz.faecher is not None:
        return faecher_farbschicht(einsatz, teil)
    dicke = max(einsatz.farbschicht_mm, 0.1)
    stufen = em.stufen(einsatz, liste)
    mulden = em.mulden_aufloesen(einsatz, liste)
    bereich, belegt = _farbbereich(einsatz, liste, schale, dicke, stufen)
    if tiefen is None:                                  # gebaute Tiefen aus `_kern`, leer ohne geschnittene Mulden
        tiefen = em.mulden_tiefen(einsatz, liste, mulden, stufen)
    teile = _mulden_schicht(einsatz, liste, schale, teil, dicke, mulden, tiefen, belegt, warnungen)
    if bereich is not None and bereich.volume > 1e-6:
        # Hilfskörper ohne Fase und ohne Griffmulden: am runden Muldenboden knapp über dem Taschenboden scheiterte
        # der Schnitt mit dem verschobenen Hohlraum still (leeres Ergebnis)
        if em.fase_groesste(einsatz) > 0 or mulden:
            with phase("kern_ohne_fase"):
                ohne = _kern(einsatz, liste, schale, False, bin_gemerkt, [], sparen=False, mit_mulden=False)[0]
        else:
            ohne = teil
        hohl = g.bin_koerper(schale, gemerkt=bin_gemerkt) - ohne
        if hohl.volume > 1e-6:
            schicht = teil & hohl.moved(bd.Location((0, 0, -dicke))) & bereich
            if schicht is not None and schicht.volume > 1e-6:
                teile.insert(0, schicht.clean())
    if not teile:
        return None
    schicht = _in_einem(teile).clean() if len(teile) > 1 else teile[0]
    return schicht if schicht.volume > 1e-6 else None


def _linien_koerper(einsatz: Einsatz, schale: g.Schale, baender: dict) -> list[bd.Shape]:
    """Prismen der Bänder der Werkzeuglinie (Block 144) wie `netzkern.linien_prismen`, je Teil ab seinem eigenen
    Boden (`netzkern.linien_teile`), als Flächen mit geraden Kanten aus demselben 2D-Querschnitt."""
    dicke = max(einsatz.farbschicht_mm, 0.1)
    oben = schale.oberkante_mm
    koerper = []
    for teile in baender.values():
        for tiefe, band in teile:
            z = oben - tiefe
            koerper += [_prisma(f, z - dicke - FARBE_UNTER_SCHICHT_MM - UEBER_EBENE_MM, z + AUSSPARUNG_UEBER_MM)
                        for f in _aus_querschnitt(band)]
    return koerper


def _zweifarbig(einsatz: Einsatz, liste: list[Tasche], schale: g.Schale, roh: bd.Shape,
                schilder: list[em.BeschriftungImBin], bin_gemerkt: bool, warnungen: list[str],
                tiefen: list[float] | None = None, baender: dict | None = None
                ) -> tuple[bd.Shape | None, bd.Shape | None]:
    """Körper in Grundfarbe und zweiter Farbe (S27, S27b, Block 70).

    Schrift auf einer Fläche in Grundfarbe (Oberfläche oder ein Boden ohne Farbschicht): „zweifarbig“ vertieft und
    mit einem Körper der zweiten Farbe bündig gefüllt, „vertieft“ nur vertieft. Schrift im farbigen Taschenboden: aus
    der Farbschicht ausgespart, die Grundfarbe füllt die Aussparung bündig. Erhaben steht die Schrift auf ihrer Ebene,
    in der zweiten Farbe als Teil des Farbkörpers, sonst als Teil des Grundkörpers; die Farbschicht darunter bleibt
    ganz. Scheitert etwas, gibt es keine zweite Farbe (Warnung). `baender` (Block 144): Bänder der Werkzeuglinie je
    Platzierung, wie Schrift im farbigen Boden aus der Farbschicht ausgespart."""
    try:
        if einsatz.boden_farbig:
            with phase("farbschicht"):
                schicht = farbschicht(einsatz, liste, schale, roh, bin_gemerkt, warnungen, tiefen)
        else:
            schicht = None
        grund = roh
        fuellungen, schnitte, aussparungen, erhaben_grund, erhaben_farbe = [], [], [], [], []
        gefuellt = einsatz.schrift == em.SCHRIFT_ZWEIFARBIG
        h = em.schrift_hoehe(einsatz)
        stufen = mulden = None
        with phase("zeichenkoerper"):
            for x in schilder:
                if x.ebene_mm is None:
                    continue
                z = _ebene_z(x, schale)
                im_farbboden = False
                if schicht is not None and not x.oberflaeche:
                    if stufen is None:
                        stufen, mulden = em.stufen(einsatz, liste), em.mulden_aufloesen(einsatz, liste)
                    im_farbboden = bool(em.farbig_an(einsatz, [x.mitte], liste, stufen, mulden)[0])
                if einsatz.erhaben:
                    # angesetzt an den Körper derselben Farbe, den der anderen Farbe berührt sie nur
                    if einsatz.schrift_farbig:
                        erhaben_farbe += _schrift_koerper(x, z - (IN_GRUND_MM if im_farbboden else 0.0), z + h)
                    else:
                        erhaben_grund += _schrift_koerper(x, z - (0.0 if im_farbboden else IN_GRUND_MM), z + h)
                    continue
                if im_farbboden:
                    dicke = max(einsatz.farbschicht_mm, 0.1)
                    aussparungen += _schrift_koerper(x, z - dicke - FARBE_UNTER_SCHICHT_MM - UEBER_EBENE_MM,
                                                     z + AUSSPARUNG_UEBER_MM)
                    continue
                tiefe = _schrift_tiefe(einsatz, z, einsatz.schrift_tiefe_mm, x)
                if tiefe <= 0.01:
                    continue
                schnitte += _schrift_koerper(x, z - tiefe, z + UEBER_EBENE_MM)
                if gefuellt:
                    fuellungen += _schrift_koerper(x, z - tiefe, z)
        if schnitte:
            with phase("schrift"):
                grund = (grund - _in_einem(schnitte)).clean()
        if schicht is not None and baender:
            aussparungen += _linien_koerper(einsatz, schale, baender)
        if schicht is not None and aussparungen:
            with phase("aussparung"):
                schicht = (schicht - _in_einem(aussparungen)).clean()
        if schicht is not None:
            with phase("grund_minus_schicht"):
                grund = (grund - schicht).clean()
        if erhaben_grund:
            with phase("erhaben"):
                grund = grund.fuse(_in_einem(erhaben_grund)).clean()
        farbteile = ([schicht] if schicht is not None else []) + fuellungen + erhaben_farbe
        if not farbteile:
            return None, None
        with phase("farbkoerper"):
            farbe = _in_einem(farbteile).clean() if len(farbteile) > 1 else farbteile[0]
        with phase("is_valid"):
            gueltig = grund.is_valid and farbe.is_valid
        if not gueltig:
            raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
        return grund, farbe
    except Exception as fehler:                          # noqa: BLE001 – Geometriekern meldet vieles
        warnungen.append(tx("befunde.koerper.zweite_farbe_liess_nicht", fehler=fehler))
        return None, None


def _in_einem(koerper: list[bd.Shape]) -> bd.Shape:
    """Vereinigung in einer einzigen booleschen Operation: bei vielen kleinen Körpern (Zeichen, Module eines
    Data-Matrix-Codes) weit schneller als Stück für Stück."""
    return koerper[0] if len(koerper) == 1 else koerper[0].fuse(*koerper[1:])


def _vereinigt(koerper: list[bd.Shape]) -> bd.Shape:
    alle = koerper[0]
    for k in koerper[1:]:
        alle = alle.fuse(k)
    return alle


@dataclass
class VorschauNetz:
    """Ergebnis von `vorschau_netz`: Netz zum Zeichnen und die Schale für die Einblendung."""

    netz: Netz
    schale: g.Schale
    warnungen: list[str] = field(default_factory=list)


def _netz_anhaengen(a: Netz, b: Netz) -> Netz:
    """Beide Netze in einem, `b` in der Grundfarbe."""
    farbig = None if a.farbig is None else np.concatenate([a.farbig, np.zeros(len(b.dreiecke), bool)])
    return Netz(np.vstack([a.ecken, b.ecken]), np.vstack([a.dreiecke, b.dreiecke + len(a.ecken)]), farbig)


def vorschau_netz(einsatz: Einsatz, bibliothek) -> VorschauNetz:
    """Netz des Einsatzes für die 3D-Vorschau (S32). Läuft im Rechen-Thread; der volle Bin kommt aus dem
    Zwischenspeicher, gemerkte Körper werden nur unter der Geometrie-Sperre geschnitten und tesselliert. Mit zweiter
    Farbe (S27) zeigt sie den Körper der zweiten Farbe mit, seine Dreiecke sind in `Netz.farbig` markiert."""
    with g.GEOMETRIE_SPERRE:
        k = einsatz_koerper(einsatz, bibliothek, em.Druckbett("unbegrenzt", math.inf, math.inf), bin_gemerkt=True,
                            farben=True if einsatz.zweifarbig else False, einlagen=True)
        with phase("tesselierung"):
            netz = netz_aus_teil(k.teil)
            for platte, _schrift in k.labels:          # Block 131: Platten der Labels in der Grundfarbe
                netz = _netz_anhaengen(netz, netz_aus_teil(platte))
            for schrift in k.einlage_schrift:          # Block 135: Schrift zweifarbiger Einlagen in der Grundfarbe
                if schrift is not None:
                    netz = _netz_anhaengen(netz, netz_aus_teil(schrift))
            for t in ([k.farbe] if k.farbe is not None else []) + k.einlagen + [s_ for _p, s_ in k.labels
                                                                                 if s_ is not None]:
                netz = netz_vereinigen(netz, netz_aus_teil(t))
    return VorschauNetz(netz, k.schale, k.warnungen)


def einsatz_einzeln(eintrag: Eintrag, offset_mm: float = OFFSET_STANDARD_MM, tiefe_mm: float | None = None,
                    fase_mm: float = FASE_STANDARD_MM, steg_mm: float = STEG_STANDARD_MM,
                    boden_mm: float = g.BODEN_STANDARD_MM, lippe: bool = True,
                    loecher: g.Loecher | None = None) -> EinzelEinsatz:
    """Bin mit einer Tasche für das Werkzeug, kleinste passende Größe und Höhe.

    Der Offset der Tasche ist der Abstand zum Werkzeug; enthält die gespeicherte Kontur schon einen
    Offset (Hand-Kontur), wird nur der Rest aufgeschlagen. Die Kontur wird so gedreht, dass der Bin
    möglichst wenige Einheiten braucht, lange Seite in x, und mittig gesetzt. Hat der Eintrag einen Standard (S38),
    kommen dessen Formen, Schnittlinien und Zonen mit.
    """
    einsatz, drehung, standard_fehler = einsatz_einzeln_modell(eintrag, offset_mm, tiefe_mm, fase_mm, steg_mm,
                                                               boden_mm, lippe, loecher)
    bib = {eintrag.kennung: eintrag}
    k = einsatz_koerper(einsatz, bib, em.Druckbett("unbegrenzt", math.inf, math.inf))
    t = k.taschen[0]
    warnungen = [b.text + "." for b in k.befunde if b.art == "hoehe"] + k.warnungen + standard_fehler
    return EinzelEinsatz(k.teil, k.schale, t.tiefe_mm, offset_mm, drehung % 360, t.hoehe_fehlt, warnungen, einsatz)


def einsatz_einzeln_modell(eintrag: Eintrag, offset_mm: float = OFFSET_STANDARD_MM, tiefe_mm: float | None = None,
                           fase_mm: float = FASE_STANDARD_MM, steg_mm: float = STEG_STANDARD_MM,
                           boden_mm: float = g.BODEN_STANDARD_MM, lippe: bool = True,
                           loecher: g.Loecher | None = None) -> tuple[Einsatz, float, list[str]]:
    """Das Einsatz-Modell aus `einsatz_einzeln` ohne Körper (für den Schnelldruck, S79): Einsatz, Drehung der Kontur
    und Fehler beim Übernehmen des Standards."""
    rest_offset = offset_mm - eintrag.offset_enthalten_mm
    # Steg = Wand zwischen Taschenwand (unter der Fase) und Außenseite des Bins (S21a)
    drehung = ausrichtung_grad(eintrag.aussen, rest_offset + steg_mm)
    einsatz = Einsatz(name=eintrag.name, lippe=lippe, loecher=loecher, boden_mm=boden_mm, offset_mm=offset_mm,
                      fase_mm=fase_mm, steg_mm=steg_mm,
                      werkzeuge=[Platzierung(eintrag.kennung, drehung_grad=drehung, tiefe_mm=tiefe_mm)])
    standard_fehler = []
    try:                                     # Formen, Linien und Zonen des Standards kommen mit (S38)
        em.standard_anwenden(einsatz.werkzeuge[0], eintrag.standard)
    except ValueError as fehler:
        standard_fehler.append(tx("befunde.koerper.ohne_standard_gerechnet", fehler=fehler))
    bib = {eintrag.kennung: eintrag}
    n, m, dx, dy = em.groesse_vorschlagen(einsatz, bib)
    einsatz.breite, einsatz.tiefe = n, m
    einsatz.werkzeuge[0].x_mm, einsatz.werkzeuge[0].y_mm = dx, dy
    return einsatz, drehung, standard_fehler


def einlagen_objekte(einsatz: Einsatz, bibliothek, koerper: EinsatzKoerper | None = None) -> list:
    """Einlagen und Labels in Drucklage als build123d-Körper für STEP (Block 131, Schnittstelle für Spur C), in der Form
    von `netzkern.einlagen_objekte`: [(name, [(teilname, Körper, farbe), ...]), ...]. `koerper`: schon gebaut mit
    `einsatz_koerper(..., einlagen=True)`."""
    from . import einlage
    return einlage.als_tupel(einlage.einlagen_objekte(einsatz, bibliothek, zweifarbig=True, koerper=koerper,
                                                       brep=True))
