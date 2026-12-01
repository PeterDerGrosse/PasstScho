# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 59: Datenmodell des Schubladenplaners (Suite S50 bis S50c, S41, S41c)."""

import json

import pytest

from werkzeugkontur import schubladen as sb
from werkzeugkontur import schubladenplan as sp


def _plan(breite=510.0, tiefe=335.0) -> sp.Plan:
    return sp.Plan(breite, tiefe)


def test_neue_schublade_hat_ein_gridfinity_feld_ueber_alles():
    s = sb.Schublade("k", "Werkstatt", innenmass=sb.Innenmass(510, 335, 100))
    plan = sp.plan_fuer(s)
    felder = plan.felder()
    assert len(felder) == 1 and felder[0].feld.art == sp.GRIDFINITY
    assert felder[0].rechteck == sp.Rechteck(0, 0, 510, 335)
    assert plan.waende() == [] and plan.hinweise == []


def test_ohne_innenmass_kein_plan():
    assert sp.plan_fuer(sb.Schublade("k", "Werkstatt")) is None
    assert sp.plan_fuer(sb.Schublade("k", "Werkstatt", innenmass=sb.Innenmass(breite=300))) is None


def test_felder_aus_waenden_sind_rechtecke():
    plan = _plan()
    w1 = plan.teilen("f1", sp.X, 200)
    f_rechts = plan.wand(w1).wand.b.id
    w2 = plan.teilen(f_rechts, sp.Y, 100)
    rechtecke = {f.id: f.rechteck for f in plan.felder()}
    assert rechtecke["f1"] == sp.Rechteck(0, 0, 200, 335)
    assert rechtecke[f_rechts] == sp.Rechteck(200, 0, 510, 100)
    hinten = plan.wand(w2).wand.b.id
    assert rechtecke[hinten] == sp.Rechteck(200, 100, 510, 335)
    # Wand quer läuft nur von der Wand bei 200 bis zum rechten Rand
    assert plan.wand(w2).linie == ((200, 100), (510, 100))
    assert plan.wand(w1).linie == ((200, 0), (200, 335))
    assert sum(r.breite * r.tiefe for r in rechtecke.values()) == pytest.approx(510 * 335)
    assert plan.feld_an(300, 50).id == f_rechts and plan.feld_an(10, 300).id == "f1"


def test_teilen_vererbt_art_und_ausrichtung_und_prueft_mindestbreite():
    plan = _plan()
    plan.feld_setzen("f1", art=sp.FREI)
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=sp.ENDE)
    w = plan.teilen("f1", sp.X, 100.04)
    neu = plan.wand(w).wand.b
    assert plan.wand(w).wand.pos == 100.0
    assert neu.art == sp.FREI and neu.ausrichtung[sp.X] == sp.ENDE
    with pytest.raises(ValueError):
        plan.teilen("f1", sp.X, 5)


def test_wand_verschieben_behaelt_kennungen_und_quer_waende_wachsen_mit():
    plan = _plan()
    w1 = plan.teilen("f1", sp.X, 200)
    rechts = plan.wand(w1).wand.b.id
    w2 = plan.teilen(rechts, sp.Y, 100)
    vorher = {f.id for f in plan.felder()}
    assert plan.wand_setzen(w1, 250.04) == 250.0
    assert {f.id for f in plan.felder()} == vorher
    assert plan.wand(w2).linie == ((250, 100), (510, 100))
    assert plan.feld("f1").rechteck.x1 == 250


def test_wand_grenzen_zwischen_parallelen_waenden():
    plan = _plan()
    w1 = plan.teilen("f1", sp.X, 200)
    rechts = plan.wand(w1).wand.b.id
    w3 = plan.teilen(rechts, sp.X, 350)
    assert plan.wand_grenzen(w1) == (10, 340)
    assert plan.wand_setzen(w1, 400) == 340
    assert plan.wand_grenzen(w3) == (350, 500)


def test_wand_entfernen():
    plan = _plan()
    w1 = plan.teilen("f1", sp.X, 300)
    rechts = plan.wand(w1).wand.b.id
    assert plan.wand_entfernen(w1) == "f1"          # das größere Feld bleibt
    assert [f.id for f in plan.felder()] == ["f1"] and plan.feld("f1").rechteck.x1 == 510
    w1 = plan.teilen("f1", sp.X, 100)
    rechts = plan.wand(w1).wand.b.id
    assert plan.wand_entfernen(w1) == rechts
    w1 = plan.teilen(rechts, sp.X, 200)
    plan.teilen(plan.wand(w1).wand.b.id, sp.Y, 100)
    with pytest.raises(ValueError, match="weitere Wände"):
        plan.wand_entfernen(w1)


def test_raster_mittig_mit_teilzellen():
    # 510 mm: 509 nutzbar, 12 Einheiten = 504, Rest 5 → je 2,5 mm (Teilzelle, S41a)
    plan = _plan()
    r = plan.raster("f1")
    assert (r.nx, r.ny) == (12, 7)
    assert r.x.rest_anfang == pytest.approx(2.5) and r.x.rest_ende == pytest.approx(2.5)
    # 335: 334 nutzbar, 7 × 42 = 294, Rest 40 → je 20 mm (Teilzelle)
    assert r.y.rest_anfang == pytest.approx(20) and r.y.rest_ende == pytest.approx(20)
    assert r.x.raster_start == pytest.approx(3.0)
    assert r.zelle(0, 0) == sp.Rechteck(3.0, 20.5, 45.0, 62.5)
    arten = [z.art for z in r.zellen()]
    assert arten.count(sp.GANZ) == 84 and arten.count(sp.TEIL) == 14 * 9 - 84 and sp.STREIFEN not in arten
    assert len(arten) == 14 * 9
    with pytest.raises(ValueError):
        r.zelle(12, 0)


def test_raster_buendig_und_teilzelle_jeder_breite():
    plan = sp.Plan(200.0, 100.0)
    # 199 nutzbar: 4 Einheiten = 168, Rest 31
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=sp.ANFANG)
    plan.feld_setzen("f1", achse=sp.Y, ausrichtung=sp.ENDE)
    r = plan.raster("f1")
    assert (r.x.rest_anfang, r.x.rest_ende) == (0.0, pytest.approx(31))
    assert r.x.raster_start == pytest.approx(0.5)
    # 99 nutzbar: 2 Einheiten, Rest 15 vorne
    assert (r.y.rest_anfang, r.y.rest_ende) == (pytest.approx(15), 0.0)
    assert r.zelle(0, 0) == sp.Rechteck(0.5, 15.5, 42.5, 57.5)
    teile = r.x.teile()
    assert teile[-1][2] == sp.TEIL and teile[0][2] == sp.GANZ
    assert [t[2] for t in r.y.teile()] == [sp.TEIL, sp.GANZ, sp.GANZ]       # auch 15 mm (Block 74)
    ecke = [z for z in r.zellen() if z.i is None and z.j is None]
    assert len(ecke) == 1 and ecke[0].art == sp.TEIL
    rand = [z for z in r.zellen() if (z.i is None) != (z.j is None)]
    assert all(z.art == sp.TEIL for z in rand) and len(rand) == 2 + 4
    assert r.teilzellen_text() == "links 0 mm, rechts 31 mm · vorne 15 mm, hinten 0 mm"


def test_raster_kleiner_als_eine_einheit_und_frei():
    plan = sp.Plan(30.0, 100.0)
    r = plan.raster("f1")
    assert r.nx == 0 and r.x.teile() == [(0.5, pytest.approx(29.0), sp.TEIL)]
    plan.feld_setzen("f1", art=sp.FREI)
    assert plan.raster("f1") is None


def test_rastpunkte_beidseitig():
    plan = _plan()
    w = plan.teilen("f1", sp.X, 200)
    punkte = sp.rastpunkte(plan, w)
    links = [p.pos for p in punkte if p.seite == "a"]
    rechts = [p.pos for p in punkte if p.seite == "b"]
    assert links[:3] == [43.0, 85.0, 127.0]                  # n × 42 + 1 von der linken Kante
    assert rechts[-3:] == [383.0, 425.0, 467.0]                # 510 − (n × 42 + 1)
    assert all(10 <= p.pos <= 500 for p in punkte)
    # freies Feld rechts: nur noch Rastpunkte für links
    plan.feld_setzen(plan.wand(w).wand.b.id, art=sp.FREI)
    assert {p.seite for p in sp.rastpunkte(plan, w)} == {"a"}


def test_rastpunkte_von_der_gegenueberliegenden_kante():
    plan = _plan()
    w1 = plan.teilen("f1", sp.X, 100)
    mitte = plan.wand(w1).wand.b.id
    w2 = plan.teilen(mitte, sp.X, 300)
    punkte = sp.rastpunkte(plan, w2)
    assert sp.Rastpunkt(185.0, "a", 2, mitte) in punkte        # 100 + 2 × 42 + 1
    assert any(p.seite == "b" and p.pos == 341.0 for p in punkte)   # 510 − 4 × 42 − 1


def test_rasten_fang_und_frei():
    plan = _plan()
    w = plan.teilen("f1", sp.X, 200)
    punkte = sp.rastpunkte(plan, w)
    pos, treffer = sp.rasten(211.4, punkte, 3.0)
    assert pos == 211.0 and treffer and treffer[0].n == 5     # 5 × 42 + 1 = 211
    pos, treffer = sp.rasten(211.4, punkte, 3.0, frei=True)
    assert pos == 211.0 and treffer                           # zufällig auf dem Rastpunkt
    pos, treffer = sp.rasten(220.4, punkte, 3.0)
    assert pos == 220.0 and not treffer
    pos, treffer = sp.rasten(209.6, punkte, 3.0, frei=True)
    assert pos == 210.0 and not treffer


def test_teilungs_rastpunkte():
    plan = _plan()
    punkte = sp.teilungs_rastpunkte(plan, "f1", sp.Y)
    assert punkte[0].pos == 40.0 and any(p.seite == "a" and p.pos == 43.0 for p in punkte) and any(p.seite == "b" and p.pos == 292.0 for p in punkte)
    plan.feld_setzen("f1", art=sp.FREI)
    assert sp.teilungs_rastpunkte(plan, "f1", sp.Y) == []


def test_etikett():
    plan = _plan()
    w = plan.teilen("f1", sp.X, 169)
    # links 169: 168 nutzbar = 4 E + 0; rechts 341: 340 nutzbar = 8 E + 4
    assert sp.etikett(plan, w) == "links 4 E + 0 mm | rechts 8 E + 4 mm"
    plan.wand_setzen(w, 386.5)
    # rechts 123,5: 122,5 nutzbar = 2 E + 38,5
    assert sp.etikett(plan, w).endswith("rechts 2 E + 38,5 mm")
    plan.feld_setzen("f1", art=sp.FREI)
    assert sp.etikett(plan, w).startswith("links frei 386,5 mm")
    q = plan.teilen(plan.wand(w).wand.b.id, sp.Y, 100)
    assert sp.etikett(plan, q).startswith("vorne 2 E + 15 mm | hinten")


def test_json_rundreise_mit_unbekannten_feldern():
    plan = _plan()
    w = plan.teilen("f1", sp.X, 200)
    plan.feld_setzen("f1", art=sp.FREI)
    plan.feld_setzen(plan.wand(w).wand.b.id, achse=sp.Y, ausrichtung=sp.ANFANG)
    d = plan.nach_json()
    d["zukunft"] = 1
    d["wurzel"]["farbe"] = "rot"
    d["wurzel"]["a"]["kacheln"] = [1, 2]
    zurueck = sp.Plan.aus_json(json.loads(json.dumps(d)), 510, 335)
    assert zurueck.nach_json() == d
    assert zurueck.naechste == plan.naechste
    assert zurueck.teilen("f1", sp.Y, 100) not in {w}


def test_schublade_rundreise_und_alte_datei_ohne_plan():
    alt = {"format": 1, "kennung": "k", "ort": "Werkstatt", "schrank": 1, "nummer": 1, "bemerkung": "",
           "innenmass": {"breite": 510.0, "tiefe": 335.0}, "einsaetze": [], "werkzeuge": []}
    s = sb.Schublade.aus_json(alt)
    assert s.nach_json() == alt and "plan" not in s.nach_json()
    plan = sp.plan_fuer(s)
    plan.teilen("f1", sp.X, 200)
    sp.plan_setzen(s, plan)
    wieder = sb.Schublade.aus_json(json.loads(json.dumps(s.nach_json())))
    assert [f.id for f in sp.plan_fuer(wieder).felder()] == [f.id for f in plan.felder()]


def test_kleineres_innenmass_wirft_waende_hinaus():
    plan = _plan()
    w1 = plan.teilen("f1", sp.X, 400)
    plan.teilen(plan.wand(w1).wand.b.id, sp.Y, 100)
    plan.teilen("f1", sp.X, 200)
    plan.groesse_setzen(300, 335)
    assert [w.wand.pos for w in plan.waende()] == [200]
    assert plan.hinweise and "400" in plan.hinweise[0]
    assert plan.feld("f1").rechteck.x1 == 200


def test_unlesbarer_und_neuerer_plan():
    s = sb.Schublade("k", "Werkstatt", innenmass=sb.Innenmass(300, 200), extra={"plan": {"wurzel": 5}})
    plan = sp.plan_fuer(s)
    assert len(plan.felder()) == 1 and plan.hinweise and not plan.nur_lesen
    s.extra["plan"] = {"format": 99, "wurzel": {}}
    plan = sp.plan_fuer(s)
    assert plan.nur_lesen
    with pytest.raises(ValueError):
        sp.plan_setzen(s, plan)
    assert s.extra["plan"]["format"] == 99
    doppelt = {"wurzel": {"wand": "w1", "achse": "x", "pos": 100, "a": {"feld": "f1"}, "b": {"feld": "f1"}}}
    with pytest.raises(ValueError, match="doppelt"):
        sp.Plan.aus_json(doppelt, 300, 200)
