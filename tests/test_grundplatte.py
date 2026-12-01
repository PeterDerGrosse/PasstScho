# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 61: Körper der Grundplatte mit build123d (Suite S41a, S43, S44, B2): Profil, Teilzellen, Varianten, Passung."""

import math

import pytest

bd = pytest.importorskip("build123d")

from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import kacheln as ka
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE, Druckbett


def _kachel(breite=85.0, tiefe=43.0, variante=gm.SCHLANK, x=sp.MITTIG):
    plan = sp.Plan(breite, tiefe)
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=x)
    plan.grundplatte.variante = variante
    k = ka.kachelung(plan, H2D_EINE_DUESE).kacheln
    assert len(k) == 1
    return k[0], plan.grundplatte


def _oeffnung(teil, z: float, x: float, y: float) -> float:
    """Breite der Öffnung in x auf Höhe z um die Stelle (x, y): Lücke zwischen den Stücken einer dünnen Linie."""
    linie = teil & bd.Pos(x, y, z) * bd.Box(1000, 0.02, 0.02)
    voll = sorted((s.bounding_box().min.X, s.bounding_box().max.X) for s in linie.solids())
    luecken = [b[0] - a[1] for a, b in zip(voll, voll[1:]) if a[1] < x < b[0]]
    return round(luecken[0], 2)


def test_profil_nach_spezifikation_und_geschlossen():
    k, e = _kachel()
    teil = g.grundplatte_koerper(k, e)
    assert teil.is_valid and len(teil.solids()) == 1
    b = teil.bounding_box()
    assert (round(b.max.X - b.min.X, 3), round(b.max.Y - b.min.Y, 3), round(b.max.Z, 3)) == (84, 42, 4.65)
    # Öffnung der ersten Zelle (Mitte bei x = 21): unten 36,3, im senkrechten Teil 37,7, oben fast 42 mm
    assert _oeffnung(teil, 0.02, 21, 21) == pytest.approx(36.3 + 0.04, abs=0.03)
    assert _oeffnung(teil, 1.6, 21, 21) == pytest.approx(37.7, abs=0.03)
    assert _oeffnung(teil, 4.6, 21, 21) == pytest.approx(42 - 0.1, abs=0.03)


@pytest.mark.parametrize("variante", gm.VARIANTEN)
def test_fuss_passt_ohne_ueberschneidung(variante):
    """B2 rechnerisch: Ein Fuß (Bin 41,5 mm) auf dem Grund der Zelle schneidet die Platte nicht. Etwas verschoben
    oder tiefer schneidet er sie: die Aufnahme hält ihn also wirklich."""
    k, e = _kachel(variante=variante)
    teil = g.grundplatte_koerper(k, e)
    fuss = g.fuss()
    z = e.boden_mm
    assert (teil & (bd.Pos(21, 21, z) * fuss)).volume == pytest.approx(0, abs=1e-3)
    assert (teil & (bd.Pos(63, 21, z) * fuss)).volume == pytest.approx(0, abs=1e-3)
    assert (teil & (bd.Pos(21.5, 21, z) * fuss)).volume > 1
    assert (teil & (bd.Pos(21, 21, z - 0.5) * fuss)).volume > 1


def test_varianten_merkmale():
    k, e = _kachel(variante=gm.MAGNETE)
    teil = g.grundplatte_koerper(k, e)
    assert teil.is_valid and len(teil.solids()) == 1
    assert teil.bounding_box().max.Z == pytest.approx(e.boden_mm + 4.65)
    # acht Magnetlöcher von oben in den Boden
    zylinder = [f for f in teil.faces() if f.geom_type == bd.GeomType.CYLINDER
                and abs((f.radius or 0) - gm.MAGNET_DURCHMESSER_MM / 2) < 1e-3]
    assert len(zylinder) == 8
    boden = bd.extrude(bd.Rectangle(84, 42, align=(bd.Align.MIN, bd.Align.MIN)), amount=e.boden_mm)
    loch = math.pi * (gm.MAGNET_DURCHMESSER_MM / 2) ** 2 * gm.MAGNET_TIEFE_MM
    ecken = 4 * (1 - math.pi / 4) * gm.GRUNDPLATTE_ECKRADIUS_MM ** 2 * e.boden_mm      # runde Außenecken
    assert (boden - teil).volume == pytest.approx(8 * loch + ecken, rel=0.01)
    # Schrauben: je ganze Zelle eine Bohrung mit Senkung, die Bohrung geht durch
    ks, es = _kachel(variante=gm.SCHRAUBEN)
    teil = g.grundplatte_koerper(ks, es)
    assert teil.is_valid and len(teil.solids()) == 1
    def kegel(t):
        return len([f for f in t.faces() if f.geom_type == bd.GeomType.CONE])
    assert kegel(teil) == kegel(g.grundplatte_koerper(k, e)) + 2          # dazu die zwei Senkungen
    durch = teil & bd.Pos(21, 21, es.boden_mm / 2) * bd.Cylinder(1.4, es.boden_mm + 1)
    assert durch.volume == pytest.approx(0, abs=1e-3)
    # schlank: unten offen
    k0, e0 = _kachel()
    teil0 = g.grundplatte_koerper(k0, e0)
    assert (teil0 & bd.Pos(21, 21, 0.3) * bd.Box(30, 30, 0.2)).volume == pytest.approx(0, abs=1e-6)


def _profilhoehe(d: float) -> float:
    """Höhe des Aufnahmeprofils über dem Boden im Abstand d von der Zellkante (GRUNDPLATTE_PROFIL)."""
    if d <= 0:
        return gm.GRUNDPLATTE_HOEHE_MM
    if d < 2.15:
        return 2.5 + (2.15 - d)
    return max(0.0, 2.85 - d)


@pytest.mark.parametrize("variante", [gm.SCHLANK, gm.MAGNETE])
@pytest.mark.parametrize("rest", [0.5, 3.0, 15.0, 25.0])
def test_teilzelle_jeder_breite_offen_geschnitten(variante, rest):
    """Block 74 (S41a): Bündig links mit Rest rechts. Jeder Rest, auch 0,5 mm und 3 mm, bekommt die Tasche der ganzen
    Zelle, am Plattenrand senkrecht geschnitten; kein voller Füllstreifen. Körper gültig und einteilig."""
    k, e = _kachel(42 + rest + 1, 43, variante=variante, x=sp.ANFANG)
    assert len(k.taschen) == 2
    teil = g.grundplatte_koerper(k, e)
    assert teil.is_valid and len(teil.solids()) == 1
    rand = 42 + rest
    assert teil.bounding_box().max.X <= rand + 1e-6
    boden, h = e.boden_mm, gm.GRUNDPLATTE_HOEHE_MM
    # dünne senkrechte Sonde mitten in y kurz vor dem Plattenrand: Material nur bis zur Höhe des Profils
    x = rand - min(0.2, rest / 4)
    sonde = teil & bd.Pos(x, 21, boden + h / 2) * bd.Box(0.02, 0.02, h - 0.02)
    oben = max((s.bounding_box().max.Z for s in sonde.solids()), default=boden) - boden
    assert oben == pytest.approx(_profilhoehe(x - 42), abs=0.05)
    # ab 3 mm kein voller Streifen mehr: deutlich weniger Material als Rest × 42 × Profilhöhe (darunter steht nur
    # die Schräge an der Rasterlinie, das zeigt die Sonde)
    if rest >= 3:
        streifen = bd.Pos(42 + rest / 2, 21, boden + h / 2) * bd.Box(rest, 42, h)
        assert (teil & streifen).volume < 0.8 * rest * 42 * h


def test_ecken_aussen_rund_innen_gerade():
    k = ka.kachelung(sp.Plan(510, 335), H2D_EINE_DUESE).kacheln[0]
    assert k.ecken == (True, False, False, False)
    flaeche = g._umriss(k.rechteck.breite, k.rechteck.tiefe, k.ecken, gm.GRUNDPLATTE_ECKRADIUS_MM)
    voll = k.rechteck.breite * k.rechteck.tiefe
    assert flaeche.area == pytest.approx(voll - (1 - math.pi / 4) * gm.GRUNDPLATTE_ECKRADIUS_MM ** 2, rel=1e-6)


def test_gemerkte_kacheln():
    g.zwischenspeicher_leeren()
    k, e = _kachel()
    with g.GEOMETRIE_SPERRE:
        a = g.grundplatte_koerper(k, e, gemerkt=True)
        b = g.grundplatte_koerper(k, e, gemerkt=True)
    assert g.PLATTEN_STATISTIK == {"treffer": 1, "gebaut": 1}
    assert a is not b and a.volume == pytest.approx(b.volume)
    g.zwischenspeicher_leeren()


@pytest.mark.parametrize("endung", ka.FORMATE)
def test_export_dateien_und_druckliste(tmp_path, endung):
    plan = sp.Plan(2 * 42 + 1 + 30, 43)          # 2 E + 30 mm, mittig je 15 mm Teilzelle
    bett = Druckbett("klein", 70, 70)              # zwei Kacheln
    schritte = []
    pfade = ka.exportieren(plan, bett, tmp_path / "Grundplatten", endung, "Werkstatt-S1-2",
                           lambda i, n: schritte.append((i, n)) or True)
    assert sorted(p.name for p in pfade) == sorted([f"Werkstatt-S1-2_FeldF1_Kachel1_1,4x1.{endung}",
                                                    f"Werkstatt-S1-2_FeldF1_Kachel2_1,4x1.{endung}",
                                                    "Werkstatt-S1-2_Druckliste.csv"])
    assert all(p.stat().st_size > 0 for p in pfade)
    assert schritte == [(0, 2), (1, 2), (2, 2)]
    zeilen = (tmp_path / "Grundplatten" / "Werkstatt-S1-2_Druckliste.csv").read_text(
        encoding="utf-8-sig").splitlines()
    assert len(zeilen) == 3
    assert zeilen[2] == f"2;F1;1,4 × 1;57;42;57,5;0,5;2;1;schlank;4,65;Werkstatt-S1-2_FeldF1_Kachel2_1,4x1.{endung}"
    # Abbruch nach der ersten Kachel: keine Druckliste
    assert len(ka.exportieren(plan, bett, tmp_path / "Abbruch", endung, "X", lambda i, n: i < 1)) == 1


def test_export_ohne_gridfinity_feld(tmp_path):
    plan = sp.Plan(500, 300)
    plan.feld_setzen("f1", art=sp.FREI)
    with pytest.raises(ValueError, match="Keine Grundplatte"):
        ka.exportieren(plan, H2D_EINE_DUESE, tmp_path)


def test_beispielschublade_b14_alle_kacheln_gueltig():
    """B14 (Block 74): 510 × 335 mittig mit Teilzellen von 2,5 und 20 mm, auch in den runden Außenecken; alle vier
    Kacheln gültig und einteilig."""
    plan = sp.Plan(510, 335)
    kacheln = ka.kachelung(plan, H2D_EINE_DUESE).kacheln
    assert len(kacheln) == 4 and sum(len(k.taschen) for k in kacheln) == 14 * 9
    for k in kacheln:
        t = g.grundplatte_koerper(k, plan.grundplatte)
        assert t.is_valid and len(t.solids()) == 1


@pytest.mark.parametrize("rest", [0.5, 3.0])
def test_ecke_mit_schmalen_teilzellen_in_beiden_richtungen(rest):
    plan = sp.Plan(42 + rest + 1, 42 + rest + 1)
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=sp.ANFANG)
    plan.feld_setzen("f1", achse=sp.Y, ausrichtung=sp.ANFANG)
    plan.grundplatte.variante = gm.MAGNETE
    k = ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0]
    assert len(k.taschen) == 4
    t = g.grundplatte_koerper(k, plan.grundplatte)
    assert t.is_valid and len(t.solids()) == 1
