# SPDX-License-Identifier: GPL-3.0-or-later
"""Gridfinity-Körper mit build123d (Lastenheft der Suite S28 bis S30, S33).

Maße nach der Originalspezifikation von Zack Freedman
(https://www.printables.com/model/417152-gridfinity-specification), gegengeprüft mit
gridfinity-rebuilt-openscad, Datei src/core/standard.scad. Alle Maße in mm.

Koordinaten: Bin mittig um den Ursprung, Unterseite des Fußes bei z = 0. Ein Bin der Höhe H
endet mit seiner Oberseite (ohne Stapellippe) bei z = 7 · H; die Lippe sitzt darüber.

build123d braucht beim ersten Import einige Sekunden; dieses Modul wird deshalb nur dort
importiert, wo 3D gerechnet wird.
"""

from __future__ import annotations

import copy
import dataclasses
import os
import shutil
import tempfile
import threading
from collections import OrderedDict
from pathlib import Path

import build123d as bd

from .gridmass import (  # noqa: F401 – Maße und Parameter gehören zur Schnittstelle dieses Moduls
    BODEN_STANDARD_MM, ECKRADIUS_MM, FLACH_FASE_MM, FUSS_HOEHE_MM, FUSS_PROFIL, GRUNDPLATTE_ECKRADIUS_MM, GRUNDPLATTE_HOEHE_MM,
    GRUNDPLATTE_PROFIL, HOEHENEINHEIT_MM, LIPPE_HOEHE_MM, LIPPE_PROFIL, LOCH_ABSTAND_RAND_MM, MAGNET_DURCHMESSER_MM,
    MAGNET_TIEFE_MM, RASTER_MM, SCHLANK, SCHRAUBE_DURCHMESSER_MM, SCHRAUBE_TIEFE_MM, SEITEN, SPIEL_MM, Grundplatte,
    Lochmuster, Loecher, Schale, einheiten_fuer, hoehe_fuer, ueberstand_unterseite_mm)
from .sprache import tx

_UEBERSTAND = 0.01               # schneidende Körper ragen etwas über, damit keine Hautflächen bleiben

# Zwischenspeicher gemerkter Bins (`bin_koerper(..., gemerkt=True)`), die zuletzt benutzten zuerst behalten
ZWISCHENSPEICHER_GROESSE = 8
ZWISCHENSPEICHER_STATISTIK = {"treffer": 0, "gebaut": 0}
_ZWISCHENSPEICHER: OrderedDict[tuple, bd.Shape] = OrderedDict()
_ZWISCHENSPEICHER_SPERRE = threading.Lock()
# Wer gemerkte Körper schneidet oder tesselliert, hält diese Sperre (Rechen-Thread der 3D-Vorschau)
GEOMETRIE_SPERRE = threading.RLock()


def _abgerundet(breite: float, tiefe: float, radius: float, z: float) -> bd.Face:
    """Rechteck mit abgerundeten Ecken in der Ebene z, mittig um die z-Achse."""
    radius = max(0.01, min(radius, breite / 2 - 0.01, tiefe / 2 - 0.01))
    flaeche = bd.RectangleRounded(breite, tiefe, radius).face()      # Normale +z: extrude geht nach oben
    return flaeche.moved(bd.Location((0, 0, z)))


def _profilkoerper(breite: float, tiefe: float, profil, z0: float = 0.0, radius: float = ECKRADIUS_MM,
                   mitte: tuple[float, float] = (0.0, 0.0)) -> bd.Shape:
    """Körper aus übereinanderliegenden Lofts: je Profilpunkt ein Rechteck mit Einzug, Radius schrumpft mit.
    `mitte`: Lage der Rechteckmitte in der Ebene (sonst der Ursprung)."""
    teile = []
    for (e1, h1), (e2, h2) in zip(profil, profil[1:]):
        unten = _abgerundet(breite - 2 * e1, tiefe - 2 * e1, radius - e1, z0 + h1)
        oben = _abgerundet(breite - 2 * e2, tiefe - 2 * e2, radius - e2, z0 + h2)
        teile.append(bd.Solid.make_loft([unten.outer_wire(), oben.outer_wire()]))
    koerper = teile[0]
    for t in teile[1:]:
        koerper = koerper.fuse(t)
    koerper = koerper.clean()
    if mitte != (0.0, 0.0):
        koerper = koerper.moved(bd.Location((*mitte, 0)))
    return koerper


def fuss() -> bd.Shape:
    """Ein Fuß für eine Einheit, Unterseite bei z = 0."""
    a = RASTER_MM - SPIEL_MM
    return _profilkoerper(a, a, FUSS_PROFIL)


def _lippe(schale: Schale) -> bd.Shape:
    """Ring der Stapellippe auf der Wandoberkante. Er folgt dem Außenumriss samt Überstand (`Schale.koerper_rahmen`,
    Block 81): Auf Seiten mit Überstand läuft die Lippe bis an dessen Außenrand, das Profil der Innenseite ist
    dasselbe, nur auf den größeren Rahmen gerechnet. Ohne Überstand ist das der Umriss des Bins."""
    x0, y0, x1, y1 = schale.koerper_rahmen
    b, t = x1 - x0, y1 - y0
    mitte = ((x0 + x1) / 2, (y0 + y1) / 2)
    z0 = schale.oberkante_mm

    def verschoben(flaeche: bd.Face) -> bd.Face:
        return flaeche if mitte == (0.0, 0.0) else flaeche.moved(bd.Location((*mitte, 0)))

    aussen = bd.extrude(verschoben(_abgerundet(b, t, ECKRADIUS_MM, z0)), amount=LIPPE_HOEHE_MM)
    # Innenraum: das Profil, unten und oben etwas verlängert, damit der Schnitt sauber durchgeht
    profil = [(LIPPE_PROFIL[0][0], -_UEBERSTAND), *LIPPE_PROFIL[1:-1],
              (LIPPE_PROFIL[-1][0], LIPPE_PROFIL[-1][1])]
    innen = _profilkoerper(b, t, profil, z0, mitte=mitte)
    oben = bd.extrude(verschoben(_abgerundet(b + 1, t + 1, ECKRADIUS_MM, z0 + LIPPE_HOEHE_MM - _UEBERSTAND)),
                      amount=1)
    return (aussen - innen - oben).clean()


def _ueberhang(schale: Schale) -> bd.Shape | None:
    """Überstand (S28a, Block 69): voller Körper im Umriss samt Überstand (außen mit dem gewohnten Eckenradius) von
    der Oberkante des Fußprofils bis zur Wandoberkante. Darunter läuft auf Seiten mit „Fuß“ das Fußmuster im Raster
    weiter, als lägen dort weitere Einheiten, und endet senkrecht `UEBERSTAND_FUSS_RUECK_MM` hinter dem Außenrand
    (`_ueberstand_fuesse`). Auf flachen Seiten endet der Überstand unten auf der Oberkante des Fußprofils."""
    if not schale.mit_ueberstand:
        return None
    x0, y0, x1, y1 = schale.koerper_rahmen
    z0 = ueberstand_unterseite_mm()
    oben = schale.oberkante_mm
    if oben - z0 < 0.05:
        return None
    flaeche = _abgerundet(x1 - x0, y1 - y0, ECKRADIUS_MM, z0).moved(
        bd.Location(((x0 + x1) / 2, (y0 + y1) / 2, 0)))
    return bd.extrude(flaeche, amount=oben - z0)


def _ueberstand_fuesse(schale: Schale) -> bd.Shape | None:
    """Geschnittene Füße unter dem Überstand (S28a, Block 69): je gedachter Einheit (`Schale.ueberstand_zellen`) ein
    voller Fuß, geschnitten mit dem Umriss `Schale.fuss_rahmen` (abgerundet wie der Körper, auf Seiten ohne Schnitt
    etwas größer, damit keine Fläche des Fußes auf dem Schnitt liegt). So sitzt der Fuß in der gerade geschnittenen
    Tasche einer Teilzelle der Grundplatte, mit demselben Spiel wie die Außenkante des Bins."""
    zellen = schale.ueberstand_zellen()
    if not zellen:
        return None
    fx0, fy0, fx1, fy1 = schale.fuss_rahmen()
    rx0, ry0, rx1, ry1 = schale.koerper_rahmen
    # Seiten ohne Schnitt: über den Außenumriss hinaus, damit der Schnitt dort nichts berührt
    fx0, fy0 = (fx0 if fx0 > rx0 + 1e-9 else fx0 - _UEBERSTAND), (fy0 if fy0 > ry0 + 1e-9 else fy0 - _UEBERSTAND)
    fx1, fy1 = (fx1 if fx1 < rx1 - 1e-9 else fx1 + _UEBERSTAND), (fy1 if fy1 < ry1 - 1e-9 else fy1 + _UEBERSTAND)
    umriss = _abgerundet(fx1 - fx0, fy1 - fy0, ECKRADIUS_MM, -1.0).moved(
        bd.Location(((fx0 + fx1) / 2, (fy0 + fy1) / 2, 0)))
    schnitt = bd.extrude(umriss, amount=FUSS_HOEHE_MM + 2.0)
    ein_fuss = fuss()
    roh = [bd.Pos(x, y, 0) * ein_fuss for x, y in zellen]
    fuesse = roh[0].fuse(*roh[1:]) if len(roh) > 1 else roh[0]
    geschnitten = (fuesse & schnitt).clean()
    return geschnitten if geschnitten.volume > 1e-6 else None


def _loecher(schale: Schale) -> bd.Shape | None:
    """Magnet- und Schraublöcher von unten; eingedruckte Magnete (Block 146) als geschlossener Hohlraum
    (`Loecher.hohlraum_mm`), dann ohne Schrauben."""
    l = schale.loecher
    if l is None or not (l.magnete or l.schrauben):
        return None
    koerper = []
    unten, oben = l.hohlraum_mm()
    for x, y in schale.alle_lochpositionen():
        if l.eingedrueckt:
            koerper.append(bd.Pos(x, y, unten) * bd.Cylinder(
                l.magnet_durchmesser_mm / 2, oben - unten, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))
        elif l.magnete:
            koerper.append(bd.Pos(x, y, -_UEBERSTAND) * bd.Cylinder(
                l.magnet_durchmesser_mm / 2, l.magnet_tiefe_mm + _UEBERSTAND,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))
        if l.schrauben_wirksam:
            koerper.append(bd.Pos(x, y, -_UEBERSTAND) * bd.Cylinder(
                l.schraube_durchmesser_mm / 2, l.schraube_tiefe_mm + _UEBERSTAND,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))
    ergebnis = koerper[0]
    for k in koerper[1:]:
        ergebnis = ergebnis.fuse(k)
    return ergebnis


def bin_koerper(schale: Schale, gemerkt: bool = False) -> bd.Shape:
    """Vollen Bin erzeugen: Füße (im Überstand geschnitten), Block bis zur Oberkante, Lippe, Löcher. Taschen
    schneidet `einsatz`.

    `gemerkt`: aus dem Zwischenspeicher je Schalen-Parametersatz (3D-Vorschau: Verschieben eines Werkzeugs
    baut den Bin nicht neu). Gemerkte Körper teilen ihre Flächen mit allen, die denselben Satz bekommen haben,
    und Tessellieren schreibt in diese Flächen. Deshalb nur unter `GEOMETRIE_SPERRE` benutzen; der Export
    rechnet ungemerkt.
    """
    if not gemerkt:
        return _bin_bauen(schale)
    # nimmt die Löcher mit; die Erhebung der Schrift ändert den Bin nicht
    schluessel = dataclasses.astuple(dataclasses.replace(schale, erhebung_mm=0.0))
    with _ZWISCHENSPEICHER_SPERRE:
        teil = _ZWISCHENSPEICHER.get(schluessel)
        if teil is not None:
            _ZWISCHENSPEICHER.move_to_end(schluessel)
            ZWISCHENSPEICHER_STATISTIK["treffer"] += 1
    if teil is None:
        teil = _bin_bauen(schale)
        with _ZWISCHENSPEICHER_SPERRE:
            _ZWISCHENSPEICHER[schluessel] = teil
            ZWISCHENSPEICHER_STATISTIK["gebaut"] += 1
            while len(_ZWISCHENSPEICHER) > ZWISCHENSPEICHER_GROESSE:
                _ZWISCHENSPEICHER.popitem(last=False)
    return copy.copy(teil)                             # eigenes Objekt (Label), gleiche Geometrie


def zwischenspeicher_leeren() -> None:
    with _ZWISCHENSPEICHER_SPERRE:
        _ZWISCHENSPEICHER.clear()
        ZWISCHENSPEICHER_STATISTIK.update(treffer=0, gebaut=0)
        _PLATTEN.clear()
        PLATTEN_STATISTIK.update(treffer=0, gebaut=0)


def flach_profil(hoehe_mm: float) -> tuple[tuple[float, float], ...]:
    """Profil des flachen Einsatzes (S28c, Block 146) als (Einzug, Höhe) von unten: Fase FLACH_FASE_MM unten, darüber
    senkrecht bis zur Oberkante. Gleiches Profil im Netzkern (`netzkern.bin_netz`)."""
    f = min(FLACH_FASE_MM, hoehe_mm / 2)
    return ((f, 0.0), (0.0, f), (0.0, hoehe_mm))


def _flach_bauen(schale: Schale) -> bd.Shape:
    """Flacher Einsatz (Block 146): abgerundeter Block mit Fase unten, ohne Fuß, Lippe und Überstand, Löcher wie beim
    Bin."""
    b, t = schale.aussen_mm
    koerper = _profilkoerper(b, t, flach_profil(schale.oberkante_mm))
    loecher = _loecher(schale)
    if loecher is not None:
        koerper = koerper - loecher
    return koerper.clean()


def _bin_bauen(schale: Schale) -> bd.Shape:
    if schale.flach:
        return _flach_bauen(schale)
    b, t = schale.aussen_mm
    ein_fuss = fuss()
    teile = [bd.Pos(x, y, 0) * ein_fuss for x, y in schale.zellmitten()]
    ueberhang = _ueberhang(schale)
    if ueberhang is None:
        teile.append(bd.extrude(_abgerundet(b, t, ECKRADIUS_MM, FUSS_HOEHE_MM),
                                amount=schale.oberkante_mm - FUSS_HOEHE_MM))
    else:                                      # Block samt Überstand, darunter die geschnittenen Füße
        teile.append(ueberhang)
        fuesse = _ueberstand_fuesse(schale)
        if fuesse is not None:
            teile.append(fuesse)
    if schale.lippe:
        teile.append(_lippe(schale))
    # eine Vereinigung mit allen Teilen statt einer Kette: gleiches Ergebnis, 20 bis 30 % schneller
    koerper = teile[0].fuse(*teile[1:])
    loecher = _loecher(schale)
    if loecher is not None:
        koerper = koerper - loecher
    return koerper.clean()


# Innenraum mit Fächern (Block 88)

def innenraum_koerper(breite: float, tiefe: float, radius: float, boden: float, oben: float, offen: bool,
                      waende=(), wand_oben: float | None = None, mitte: tuple[float, float] = (0.0, 0.0),
                      zwickel=()) -> bd.Shape:
    """Schneidender Körper des hohlen Innenraums eines Bins mit Fächern (`faecher`): abgerundetes Rechteck um `mitte`
    (mit Überstand nicht mehr der Ursprung, Block 127) von `boden` bis `oben` (mit `offen` etwas darüber, ohne
    Lippe), ohne die Trennwände `waende` (Rechtecke x0, y0, x1, y1 im Bin, schon über den Rand verlängert) bis
    `wand_oben`. `zwickel` (Block 140): Rundungen an den Stößen der Wände als (Quadrat x0, y0, x1, y1, Kreismitte x,
    y, Radius), Quadrat minus Kreis gehört wie die Wände zum Material."""
    flaeche = _abgerundet(breite, tiefe, radius, boden)
    if mitte != (0.0, 0.0):
        flaeche = flaeche.moved(bd.Location((*mitte, 0)))
    raum = bd.extrude(flaeche, amount=oben - boden + (_UEBERSTAND if offen else 0.0))
    if waende:
        hoch = (oben if wand_oben is None else wand_oben) - boden + _UEBERSTAND
        teile = [bd.Pos((w.x0 + w.x1) / 2, (w.y0 + w.y1) / 2, boden - _UEBERSTAND)
                 * bd.Box(w.x1 - w.x0, w.y1 - w.y0, hoch, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
                 for w in waende]
        for x0, y0, x1, y1, cx, cy, r in zwickel:
            quadrat = bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, boden - _UEBERSTAND) * bd.Box(
                x1 - x0, y1 - y0, hoch, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
            teile.append(quadrat - bd.Pos(cx, cy, boden - 2 * _UEBERSTAND) * bd.Cylinder(
                r, hoch + 2 * _UEBERSTAND, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))
        raum = raum - (teile[0].fuse(*teile[1:]) if len(teile) > 1 else teile[0])
    return raum


# Grundplatte (S40 bis S45, Block 61)

_TASCHEN: dict[tuple, bd.Shape] = {}            # Werkzeug einer Tasche je Boden und Variante
_PLATTEN: OrderedDict[tuple, bd.Shape] = OrderedDict()   # gemerkte Kacheln je Form (`Kachel.schluessel`)
PLATTEN_STATISTIK = {"treffer": 0, "gebaut": 0}


def _tasche(boden: float, offen: bool) -> bd.Shape:
    """Werkzeug für die Aufnahme einer Zelle, mittig um die z-Achse: Profil ab `boden`, oben ein Stück 42 × 42 mm
    darüber (nicht breiter, sonst würden die Grate zwischen den Zellen abgetragen). `offen`: unten durch."""
    schluessel = (round(boden, 4), offen)
    with _ZWISCHENSPEICHER_SPERRE:
        werkzeug = _TASCHEN.get(schluessel)
    if werkzeug is None:
        profil = list(GRUNDPLATTE_PROFIL)
        if offen:
            profil.insert(0, (profil[0][0], -_UEBERSTAND - boden))
        profil.append((0.0, GRUNDPLATTE_HOEHE_MM + _UEBERSTAND))
        werkzeug = _profilkoerper(RASTER_MM, RASTER_MM, profil, boden, GRUNDPLATTE_ECKRADIUS_MM)
        with _ZWISCHENSPEICHER_SPERRE:
            _TASCHEN[schluessel] = werkzeug
    return werkzeug


def _umriss(breite: float, tiefe: float, ecken: tuple[bool, bool, bool, bool], radius: float) -> bd.Face:
    """Rechteck ab dem Ursprung, die gewählten Ecken (vorne links, vorne rechts, hinten rechts, hinten links)
    abgerundet."""
    flaeche = bd.Rectangle(breite, tiefe, align=(bd.Align.MIN, bd.Align.MIN)).face()
    radius = min(radius, breite / 2 - 0.01, tiefe / 2 - 0.01)
    for an, (x, y, sx, sy) in zip(ecken, ((0, 0, 1, 1), (breite, 0, -1, 1), (breite, tiefe, -1, -1),
                                          (0, tiefe, 1, -1))):
        if not an:
            continue
        ecke = bd.Pos(x + sx * radius / 2, y + sy * radius / 2) * bd.Rectangle(radius, radius)
        rund = bd.Pos(x + sx * radius, y + sy * radius) * bd.Circle(radius)
        flaeche = (flaeche - (ecke - rund)).face()
    return flaeche


def grundplatte_koerper(kachel, einstellung: Grundplatte, gemerkt: bool = False) -> bd.Shape:
    """Körper einer Kachel der Grundplatte (`kacheln.Kachel`), Ursprung an ihrer vorderen linken Ecke, Unterseite
    bei z = 0. Taschen ganzer Zellen und Teilzellen jeder Breite mit dem Aufnahmeprofil (Teilzellen vom Rand
    senkrecht geschnitten, S41a). Schlank: unten offen; Magnete: Löcher von oben in den Boden; Schrauben: Bohrung mit Senkung
    oben in der Mitte der Zelle.

    `gemerkt`: aus dem Zwischenspeicher je Form der Kachel (gleiche Kacheln einer Schublade werden einmal gebaut).
    Gemerkte Körper teilen ihre Flächen; nur unter `GEOMETRIE_SPERRE` schneiden oder tessellieren."""
    if not gemerkt:
        return _platte_bauen(kachel, einstellung)
    schluessel = kachel.schluessel(einstellung)
    with _ZWISCHENSPEICHER_SPERRE:
        teil = _PLATTEN.get(schluessel)
        if teil is not None:
            _PLATTEN.move_to_end(schluessel)
            PLATTEN_STATISTIK["treffer"] += 1
    if teil is None:
        teil = _platte_bauen(kachel, einstellung)
        with _ZWISCHENSPEICHER_SPERRE:
            _PLATTEN[schluessel] = teil
            PLATTEN_STATISTIK["gebaut"] += 1
            while len(_PLATTEN) > ZWISCHENSPEICHER_GROESSE:
                _PLATTEN.popitem(last=False)
    return copy.copy(teil)


def _platte_bauen(kachel, einstellung: Grundplatte) -> bd.Shape:
    r = kachel.rechteck
    x0, y0 = r.x0, r.y0
    boden = einstellung.boden_mm
    hoehe = boden + GRUNDPLATTE_HOEHE_MM
    koerper = bd.extrude(_umriss(r.breite, r.tiefe, kachel.ecken, GRUNDPLATTE_ECKRADIUS_MM), amount=hoehe)
    tasche = _tasche(boden, einstellung.variante == SCHLANK)
    werkzeuge = [bd.Pos((t.x0 + t.x1) / 2 - x0, (t.y0 + t.y1) / 2 - y0, 0) * tasche for t in kachel.taschen]
    unten = bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN
    for x, y in kachel.magnete:
        tiefe = einstellung.magnet_tiefe_mm
        werkzeuge.append(bd.Pos(x - x0, y - y0, boden - tiefe) * bd.Cylinder(
            einstellung.magnet_durchmesser_mm / 2, tiefe + _UEBERSTAND, align=unten))
    for x, y in kachel.schrauben:
        rb, rk = einstellung.schraube_durchmesser_mm / 2, einstellung.senkung_durchmesser_mm / 2
        werkzeuge.append(bd.Pos(x - x0, y - y0, -_UEBERSTAND) * bd.Cylinder(rb, boden + 2 * _UEBERSTAND, align=unten))
        if rk > rb + 1e-3:                         # Senkung 90°: so tief wie der Radius wächst
            werkzeuge.append(bd.Pos(x - x0, y - y0, boden - (rk - rb)) * bd.Cone(
                rb, rk + _UEBERSTAND, rk - rb + _UEBERSTAND, align=unten))
    if werkzeuge:
        werkzeug = werkzeuge[0].fuse(*werkzeuge[1:]) if len(werkzeuge) > 1 else werkzeuge[0]
        koerper = koerper - werkzeug
    return koerper.clean()


# Export (S33)

def stl_schreiben(teil: bd.Shape, pfad: str | Path) -> Path:
    """STL schreiben. Der STL-Writer von OpenCascade verstümmelt unter Windows Pfade mit Umlauten (meldet aber
    Erfolg); deshalb erst in eine Zwischendatei mit ASCII-Namen, dann verschieben."""
    pfad = Path(pfad)
    fd, zwischen = tempfile.mkstemp(suffix=".stl")
    os.close(fd)
    try:
        if not bd.export_stl(teil, zwischen, tolerance=0.01, angular_tolerance=0.1):
            raise OSError(tx("schublade.gridfinity.stl_nicht_geschrieben", datei=pfad.name))
        shutil.move(zwischen, pfad)
    finally:
        if os.path.exists(zwischen):
            os.remove(zwischen)
    return pfad


def step_schreiben(teil: bd.Shape, pfad: str | Path) -> Path:
    pfad = Path(pfad)
    bd.export_step(teil, str(pfad))
    return pfad


def dreimf_schreiben(teile: dict[str, bd.Shape], pfad: str | Path) -> Path:
    """3MF mit einem benannten Objekt je Teil (S33)."""
    pfad = Path(pfad)
    mesher = bd.Mesher()
    for name, teil in teile.items():
        teil.label = name
        mesher.add_shape(teil, linear_deflection=0.01, angular_deflection=0.1)
    mesher.write(str(pfad))
    return pfad


from .netzdatei import FARBE_GRUND, FARBE_ZWEITE, TEIL_FARBE, TEIL_GRUND, teilname_anzeige  # noqa: E402 – Namen der Teile (S27)


def dreimf_zweifarbig(name: str, grund: bd.Shape, farbe: bd.Shape, pfad: str | Path) -> Path:
    """3MF für zwei Filamente (S27, B13): ein Objekt `name` aus zwei Teilen, „Grundkörper“ und „Farbe“, als
    Komponenten eines Objekts mit einem einzigen Druckauftrag (build item). Bambu Studio und PrusaSlicer lesen
    Komponenten als Teile eines Objekts; jedem Teil lässt sich dort ein eigenes Filament zuweisen. Die Teile tragen
    dazu eine Anzeigefarbe (Grundmaterial der 3MF)."""
    pfad = Path(pfad)
    mesher = bd.Mesher()
    modell, wrapper = mesher.model, mesher.wrapper
    gesamt = modell.AddComponentsObject()
    gesamt.SetName(name)
    for teilname, teil, rgba in ((TEIL_GRUND, grund, FARBE_GRUND), (TEIL_FARBE, farbe, FARBE_ZWEITE)):
        ecken, dreiecke = bd.Mesher._mesh_shape(copy.deepcopy(teil), 0.01, 0.1)
        if len(ecken) < 3 or not dreiecke:
            raise ValueError(tx("schublade.gridfinity.teil_leer", teil=teilname_anzeige(teilname)))
        netz = modell.AddMeshObject()
        netz.SetGeometry(*bd.Mesher._create_3mf_mesh(ecken, dreiecke))
        netz.SetName(teilname_anzeige(teilname))
        netz.SetType(bd.Mesher._map_b3d_mesh_type_3mf[bd.MeshType.MODEL])
        gruppe = modell.AddBaseMaterialGroup()
        material = gruppe.AddMaterial(Name=teilname_anzeige(teilname), DisplayColor=wrapper.FloatRGBAToColor(*rgba))
        netz.SetObjectLevelProperty(gruppe.GetResourceID(), material)
        gesamt.AddComponent(netz, wrapper.GetIdentityTransform())
    modell.AddBuildItem(gesamt, wrapper.GetIdentityTransform())
    modell.QueryWriter("3mf").WriteToFile(str(pfad))
    return pfad
