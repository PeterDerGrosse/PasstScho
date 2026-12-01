# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 61: Grundplatten je Feld und Kacheln nach Druckbett (Suite S40 bis S45, B2, B14), ohne Geometriekern."""

import pytest

from werkzeugkontur import gridmass as gm
from werkzeugkontur import kacheln as ka
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE, H2D_ZWEI_DUESEN, MK3S, Druckbett
from werkzeugkontur.schubladen import Schublade


def _plan(breite, tiefe, x=sp.MITTIG, y=sp.MITTIG) -> sp.Plan:
    plan = sp.Plan(breite, tiefe)
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=x)
    plan.feld_setzen("f1", achse=sp.Y, ausrichtung=y)
    return plan


def _pruefen(plan: sp.Plan, k: ka.Kachelung, bett) -> None:
    """Für jede Platte: Kacheln decken den Umriss lückenlos, Schnitte auf Rasterlinien, keine Kachel unter einer
    Einheit, alle passen aufs Bett, Umriss höchstens 0,5 mm neben Feld minus Spiel (B2, B14)."""
    for p in k.platten:
        feld = plan.feld(p.feld_id).rechteck
        for achse, spannen in ((sp.X, p.spalten), (sp.Y, p.zeilen)):
            lo, hi = p.rechteck.spanne(achse)
            soll = feld.laenge(achse) - 2 * plan.spiel_mm
            assert abs((hi - lo) - soll) <= 0.5
            assert spannen[0][0] == pytest.approx(lo) and spannen[-1][1] == pytest.approx(hi)
            ar = p.raster.x if achse == sp.X else p.raster.y
            linien = [ar.raster_start + i * gm.RASTER_MM for i in range(1, ar.n)]
            for (_a, b), (c, _d) in zip(spannen, spannen[1:]):
                assert b == pytest.approx(c)
                assert any(abs(b - l) < 1e-6 for l in linien)
            assert all(b - a >= gm.RASTER_MM - 1e-6 for a, b in spannen)
        flaeche = sum(t.rechteck.breite * t.rechteck.tiefe for t in p.kacheln)
        assert flaeche == pytest.approx(p.rechteck.breite * p.rechteck.tiefe)
        assert all(t.passt and bett.passt(t.rechteck.breite, t.rechteck.tiefe) for t in p.kacheln)


@pytest.mark.parametrize("breite, tiefe", [(510, 335), (335, 510)])
def test_beispielschublade_mittig_vier_kacheln_mit_teilzellen(breite, tiefe):
    """B14: 510 × 335 mm, ein Feld, mittig. 509 mm = 12 E + 2 × 2,5 mm, 334 mm = 7 E + 2 × 20 mm: alle Reste sind
    Teilzellen mit Tasche, auch die von 2,5 mm (S41a, Block 74). Keine Achse passt ungeteilt aufs H2D, also vier
    Kacheln."""
    plan = _plan(breite, tiefe)
    k = ka.kachelung(plan, H2D_EINE_DUESE)
    assert not k.hinweise
    assert len(k.platten) == 1 and len(k.kacheln) == 4
    _pruefen(plan, k, H2D_EINE_DUESE)
    p = k.platten[0]
    arten = {z.art for z in p.raster.zellen()}
    assert arten == {sp.GANZ, sp.TEIL}
    # jede Zelle trägt eine Tasche: (12 + 2) × (7 + 2)
    assert sum(len(t.taschen) for t in k.kacheln) == 14 * 9
    assert all(ta.breite == pytest.approx(42) and ta.tiefe == pytest.approx(42) for t in k.kacheln for ta in t.taschen)
    # gierig (Block 98): 509 mm = 7 E + 2,5 mm voll, Rest 5 E + 2,5 mm hinten; 334 mm: 6 E + 20 mm, Rest 1 E + 20 mm
    if breite == 510:
        assert {t.einheiten_text for t in k.kacheln} == {"7,1 × 6,5", "5,1 × 6,5", "7,1 × 1,5", "5,1 × 1,5"}
    else:
        assert {t.einheiten_text for t in k.kacheln} == {"6,5 × 7,1", "1,5 × 7,1", "6,5 × 5,1", "1,5 × 5,1"}
    assert [t.nummer for t in k.kacheln] == [1, 2, 3, 4]
    assert k.kacheln[0].rechteck.x0 == pytest.approx(0.5) and k.kacheln[0].rechteck.y0 == pytest.approx(0.5)


def test_beispielschublade_buendig_mit_teilzelle():
    """Bündig vorne: 40 mm Rest hinten wird eine Teilzelle mit Profil; deren Tasche liegt an der Rasterlinie und
    ragt über den Rand der Platte (gerade geschnitten)."""
    plan = _plan(510, 335, y=sp.ANFANG)
    k = ka.kachelung(plan, H2D_EINE_DUESE)
    _pruefen(plan, k, H2D_EINE_DUESE)
    hinten = [t for t in k.kacheln if t.zeile == 1]
    assert all(t.rechteck.y1 == pytest.approx(334.5) for t in hinten)
    assert sum(len(t.taschen) for t in k.kacheln) == 14 * 8         # 7 ganze Reihen und die Teilzellen, in x je 2,5 mm
    teil = [ta for t in hinten for ta in t.taschen if ta.y1 > 334.5]
    assert len(teil) == 14
    assert all(ta.y0 == pytest.approx(294.5) and ta.tiefe == pytest.approx(42) for ta in teil)
    assert hinten[0].einheiten_text == "7,1 × 2"          # Rest hinten: 1 E + 40 mm = 1,95


@pytest.mark.parametrize("x, y", [(sp.ANFANG, sp.ENDE), (sp.ENDE, sp.ANFANG), (sp.ENDE, sp.MITTIG)])
def test_asymmetrische_ausrichtung(x, y):
    plan = _plan(400, 290, x, y)                         # B2: geht nicht in 42 mm auf
    k = ka.kachelung(plan, H2D_EINE_DUESE)
    _pruefen(plan, k, H2D_EINE_DUESE)
    p = k.platten[0]
    # die Teilzellen bleiben an ihren Nachbarzellen: erste und letzte Spalte haben eine ganze Einheit plus Rest
    assert p.spalten[0][1] - p.spalten[0][0] >= 42 + p.raster.x.rest_anfang - 1e-6
    assert p.spalten[-1][1] - p.spalten[-1][0] >= 42 + p.raster.x.rest_ende - 1e-6
    for t in k.kacheln:
        for ta in t.taschen:
            assert ta.breite == pytest.approx(42) and ta.tiefe == pytest.approx(42)
            # Taschen sitzen auf dem Raster des Felds
            versatz = (ta.x0 - p.raster.x.raster_start) / 42
            assert versatz == pytest.approx(round(versatz), abs=1e-6)


def _raster(plan):
    return sp.raster(plan.feld("f1"), plan.spiel_mm)


@pytest.mark.parametrize("rest", [0.1, 0.5, 3.0, 15.0, 20.8, 21.0, 41.9])
def test_jeder_rest_ist_teilzelle_mit_tasche(rest):
    """Block 74 (S41a): bündig links bekommt jeder Rest rechts eine Tasche, an der Rasterlinie ausgerichtet und über
    den Plattenrand hinaus, gleich wie schmal. Keine Mindestbreite mehr."""
    plan = _plan(2 * 42 + rest + 1.0, 43, x=sp.ANFANG)
    k = ka.kachelung(plan, H2D_EINE_DUESE)
    assert len(k.kacheln) == 1
    kachel = k.kacheln[0]
    assert kachel.rechteck.x1 == pytest.approx(84.5 + rest)
    assert len(kachel.taschen) == 3
    letzte = max(kachel.taschen, key=lambda t: t.x0)
    assert letzte.x0 == pytest.approx(84.5) and letzte.breite == pytest.approx(42)
    assert [t[2] for t in _raster(plan).x.teile()] == [sp.GANZ, sp.GANZ, sp.TEIL]


def test_mikrorest_bleibt_spiel():
    """Ein Rest unter 0,1 mm (mittig 2 × 0,05 mm) wird keine Teilzelle, sondern bleibt Spiel zur Wand."""
    plan = _plan(2 * 42 + 1.1, 43)
    r = _raster(plan)
    assert r.x.rest_anfang == 0 and r.x.rest_ende == 0
    assert [t[2] for t in r.x.teile()] == [sp.GANZ, sp.GANZ]
    k = ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0]
    assert len(k.taschen) == 2 and k.rechteck.breite == pytest.approx(84)


def test_wenigste_kacheln_und_drehung():
    # 7 × 8 E = 294 × 336: passt nur gedreht nicht, 336 > 325; also 2 Kacheln
    plan = _plan(7 * 42 + 1, 8 * 42 + 1)
    k = ka.kachelung(plan, H2D_EINE_DUESE)
    assert len(k.kacheln) == 2
    _pruefen(plan, k, H2D_EINE_DUESE)
    # 7,7 × 7 E (gerade 323,4 × 294) passt auf 325 × 320 und auf 300 × 320 nur gedreht nicht: 2 Kacheln
    plan = _plan(7 * 42 + 30 + 1, 7 * 42 + 1, x=sp.ANFANG)
    assert len(ka.kachelung(plan, H2D_EINE_DUESE).kacheln) == 1
    k2 = ka.kachelung(plan, H2D_ZWEI_DUESEN)
    assert len(k2.kacheln) == 2
    _pruefen(plan, k2, H2D_ZWEI_DUESEN)
    # quer liegendes Bett: 320 breit, 325 tief, gleiche Platte passt gedreht
    assert len(ka.kachelung(plan, Druckbett("quer", 294.5, 330)).kacheln) == 1


def test_minimax_teilung():
    linien = [42.0 * i for i in range(1, 10)]
    stuecke = ka.teilung(0.0, 420.0, linien, 3)
    assert sorted(round(b - a) for a, b in stuecke) == [126, 126, 168]
    assert ka.teilung(0.0, 420.0, linien, 11) is None
    assert ka.teilung(0.0, 420.0, [], 1) == [(0.0, 420.0)]


def test_mehrere_felder_nummern_und_freie_felder():
    plan = sp.Plan(510, 335)
    plan.teilen("f1", sp.X, 300)
    neu = plan.felder()[1].id
    plan.teilen(neu, sp.Y, 200)
    plan.feld_setzen(plan.felder()[2].id, art=sp.FREI)
    k = ka.kachelung(plan, H2D_EINE_DUESE)
    assert [p.feld_id for p in k.platten] == ["f1", neu]
    assert [t.nummer for t in k.kacheln] == list(range(1, len(k.kacheln) + 1))
    _pruefen(plan, k, H2D_EINE_DUESE)
    assert ka.kachel_text(k).endswith("in 2 Feldern")


def test_schmales_feld_ohne_platte_und_zu_kleines_bett():
    plan = sp.Plan(510, 335)
    plan.teilen("f1", sp.X, 30)
    k = ka.kachelung(plan, H2D_EINE_DUESE)
    assert any("F1 ist schmaler als eine Einheit" in h for h in k.hinweise)
    assert [p.feld_id for p in k.platten] == [plan.felder()[1].id]
    klein = Druckbett("klein", 60, 60)
    k2 = ka.kachelung(_plan(4 * 42 + 40, 2 * 42 + 1), klein)      # 1 E + 19,5 mm > 60 mm
    assert any("passen nicht aufs Druckbett" in h for h in k2.hinweise)
    assert len(k2.kacheln) == 4 * 2


def test_ecken_nur_aussen_abgerundet():
    k = ka.kachelung(_plan(510, 335), H2D_EINE_DUESE)
    ecken = [t.ecken for t in k.kacheln]
    assert ecken == [(True, False, False, False), (False, True, False, False), (False, False, False, True),
                     (False, False, True, False)]


def test_varianten_loecher():
    plan = _plan(85, 43)                                 # 2 × 1 E
    assert ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0].magnete == ()
    plan.grundplatte.variante = gm.MAGNETE
    k = ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0]
    assert len(k.magnete) == 8 and k.schrauben == ()
    plan.grundplatte.variante = gm.SCHRAUBEN
    k = ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0]
    assert k.magnete == () and sorted(k.schrauben) == [(21.5, 21.5), (63.5, 21.5)]
    # Teilzelle 23 mm bündig links: Tasche ragt nach rechts hinaus, nur die zwei linken Magnetlöcher passen,
    # die Schraube in der Mitte der Tasche liegt außerhalb
    plan = _plan(42 + 23 + 1, 43, x=sp.ANFANG)
    plan.grundplatte.variante = gm.MAGNETE
    k = ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0]
    assert len(k.taschen) == 2 and len(k.magnete) == 4 + 2
    plan.grundplatte.variante = gm.SCHRAUBEN
    assert len(ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0].schrauben) == 1


def test_grundplatte_json_und_boden():
    g = gm.Grundplatte.aus_json({"variante": "magnete", "magnet_tiefe_mm": 3, "teilzelle_min_mm": "x",
                                 "zukunft": 1})
    assert g.variante == gm.MAGNETE and g.extra == {"zukunft": 1}
    assert not hasattr(g, "teilzelle_min_mm") and "teilzelle_min_mm" not in g.nach_json()
    assert g.boden_mm == pytest.approx(3.8) and g.hoehe_mm == pytest.approx(8.45)
    assert gm.Grundplatte().boden_mm == 0 and gm.Grundplatte().hoehe_mm == pytest.approx(4.65)
    assert gm.Grundplatte(variante=gm.SCHRAUBEN).boden_mm == pytest.approx(3.0)
    assert gm.Grundplatte.aus_json({"senkung_durchmesser_mm": 2}).senkung_durchmesser_mm == 3.0
    plan = sp.Plan(510, 335)
    plan.grundplatte = g
    plan.spiel_setzen(1.04)
    d = plan.nach_json()
    neu = sp.Plan.aus_json(d, 510, 335)
    assert neu.grundplatte == g and neu.spiel_mm == 1.0
    assert "grundplatte" not in neu.extra
    with pytest.raises(ValueError):
        plan.spiel_setzen(11)
    # alter Plan ohne Grundplatte: Standard
    assert sp.Plan.aus_json({"wurzel": {"feld": "f1"}}, 100, 100).grundplatte == gm.Grundplatte()
    # alter Plan mit Mindestbreite (bis Block 73): lädt ohne Fehler, der Wert wird überlesen und nicht geschrieben
    alt = sp.Plan.aus_json({"wurzel": {"feld": "f1"}, "grundplatte": {"variante": "magnete", "teilzelle_min_mm": 30}},
                           2 * 42 + 15 + 1, 43)
    assert alt.grundplatte == gm.Grundplatte(variante=gm.MAGNETE)
    assert "teilzelle_min_mm" not in alt.nach_json()["grundplatte"]
    assert len(ka.kachelung(alt, H2D_EINE_DUESE).kacheln[0].taschen) == 4      # 2 E + 2 × 7,5 mm Teilzellen


def test_dateinamen_ascii_und_druckliste(tmp_path):
    s = Schublade("x", "Büro Süd", 2, 3)
    vorne = ka.praefix(s)
    assert vorne == "Buero_Sued-S2-3"
    plan = _plan(510, 335, y=sp.ANFANG)
    k = ka.kachelung(plan, H2D_EINE_DUESE).kacheln
    assert ka.dateiname(vorne, k[2], "stl") == "Buero_Sued-S2-3_FeldF1_Kachel3_7,1x2.stl"
    assert ka.ascii_name("a/b:c*?ß") == "a_b_c_ss"
    pfad = ka.druckliste_schreiben(tmp_path / "d.csv", k, plan.grundplatte, ["a.stl", "b.stl", "c.stl", "d.stl"])
    roh = pfad.read_bytes()
    assert roh.startswith(b"\xef\xbb\xbf")
    zeilen = roh.decode("utf-8-sig").splitlines()
    assert zeilen[0] == ("Kachel;Feld;Einheiten;Breite mm;Tiefe mm;Lage ab links mm;Lage ab vorne mm;Spalte;Zeile;"
                         "Variante;Höhe mm;Datei")
    assert zeilen[1] == "1;F1;7,1 × 6;296,5;252;0,5;0,5;1;1;schlank;4,65;a.stl"
    assert zeilen[4] == "4;F1;5,1 × 2;212,5;82;297;252,5;2;2;schlank;4,65;d.stl"


# Block 98: Kacheln füllen das Druckbett

def _spannen(k: ka.Kachelung) -> tuple[list[float], list[float]]:
    p = k.platten[0]
    return [round(b - a, 1) for a, b in p.spalten], [round(b - a, 1) for a, b in p.zeilen]


def test_gierige_teilung():
    linien = [42.0 * i for i in range(1, 10)]
    assert ka.teilung_gierig(0.0, 420.0, linien, 200) == [(0.0, 168.0), (168.0, 336.0), (336.0, 420.0)]
    assert ka.teilung_gierig(0.0, 420.0, linien, 420) == [(0.0, 420.0)]
    assert ka.teilung_gierig(0.0, 420.0, linien, 41) is None


def test_schublade_10_mal_8_einheiten_auf_h2d_und_mk3s():
    """Schublade 10 × 8 E mit je 2,5 mm Teilzelle, mittig (Platte 426 × 342 mm abzüglich Spiel)."""
    plan = _plan(10 * 42 + 6, 8 * 42 + 6)
    for bett, spalten, zeilen in ((H2D_EINE_DUESE, [296.5, 128.5], [296.5, 44.5]),
                                  (H2D_ZWEI_DUESEN, [296.5, 128.5], [296.5, 44.5]),
                                  (MK3S, [212.5, 212.5], [170.5, 170.5])):
        k = ka.kachelung(plan, bett)
        _pruefen(plan, k, bett)
        assert not k.hinweise
        assert _spannen(k) == (spalten, zeilen)
        assert len(k.kacheln) == 4
        # volle Kacheln vorne links, Restkachel hinten rechts
        assert k.kacheln[0].rechteck.breite >= max(t.rechteck.breite for t in k.kacheln) - 1e-6
        letzte = k.kacheln[-1]
        assert letzte.spalte == len(spalten) - 1 and letzte.zeile == len(zeilen) - 1
        assert letzte.rechteck.breite <= k.kacheln[0].rechteck.breite and letzte.rechteck.tiefe <= k.kacheln[0].rechteck.tiefe
        assert [t.nummer for t in k.kacheln] == [1, 2, 3, 4]


def test_gedrehte_zuordnung_spart_kacheln():
    """510 × 335 mm auf der MK3S (250 × 210): x auf der Bett-Tiefe (3 Spalten), y auf der Bett-Breite (2 Zeilen)."""
    plan = _plan(510, 335)
    k = ka.kachelung(plan, MK3S)
    _pruefen(plan, k, MK3S)
    assert _spannen(k) == ([170.5, 210.0, 128.5], [230.0, 104.0])
    assert len(k.kacheln) == 6


@pytest.mark.parametrize("bett", [H2D_EINE_DUESE, H2D_ZWEI_DUESEN, MK3S])
@pytest.mark.parametrize("breite, tiefe", [(426, 342), (510, 335), (335, 510), (610, 420), (300, 300)])
def test_keine_kachel_groesser_als_das_bett_und_einheitlich_gedreht(bett, breite, tiefe):
    plan = _plan(breite, tiefe)
    k = ka.kachelung(plan, bett)
    _pruefen(plan, k, bett)
    assert not k.hinweise
    gerade = all(t.rechteck.breite <= bett.breite_mm + 0.01 and t.rechteck.tiefe <= bett.tiefe_mm + 0.01
                 for t in k.kacheln)
    gedreht = all(t.rechteck.breite <= bett.tiefe_mm + 0.01 and t.rechteck.tiefe <= bett.breite_mm + 0.01
                  for t in k.kacheln)
    assert gerade or gedreht
