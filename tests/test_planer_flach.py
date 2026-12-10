# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 146 Spur D: flache Einsätze im freien Feld, Fang, Trennung der Feldtypen, Restmaß und Lücke (ohne Qt)."""

import json

import pytest

from werkzeugkontur import gridmass as gm
from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladen as sb
from werkzeugkontur import schubladenplan as sp

E = sp.EINHEIT_MM
WAND_X = 300.0          # links Gridfinity f1 (0 … 300), rechts frei f2 (300 … 510)


def _schublade() -> sb.Schublade:
    return sb.Schublade("s1", "Werkstatt", innenmass=sb.Innenmass(510.0, 335.0, 100.0))


def _plan() -> sp.Plan:
    plan = sp.plan_fuer(_schublade())
    plan.teilen("f1", sp.X, WAND_X)
    rechts = plan.feld_an(400, 100).id
    plan.feld_setzen(rechts, art=sp.FREI)
    return plan


def _flach(b=92.0, t=186.0) -> pz.Groesse:
    return pz.Groesse.aus_daten({"bauart": "flach", "flach_mass_mm": [b, t], "breite": 1, "tiefe": 1})


def _frei_id(plan) -> str:
    return plan.feld_an(400, 100).id


def test_groesse_flach_aus_daten():
    g = _flach(92, 186)
    assert g.ist_flach and g.flach_mm == (92.0, 186.0) and g.ueberstand == ()
    assert (g.breite, g.tiefe) == (gm.einheiten_fuer(92), gm.einheiten_fuer(186))
    assert pz.masse_mm(g, 0) == (92.0, 186.0) and pz.masse_mm(g, 90) == (186.0, 92.0)
    # mit Fächern bleibt es Gridfinity, ohne Bauart auch
    assert not pz.Groesse.aus_daten({"bauart": "flach", "faecher": {}, "breite": 2}).ist_flach
    assert not pz.Groesse.aus_daten({"breite": 2, "tiefe": 1}).ist_flach


def test_platzierung_in_mm_mit_griff_ohne_fang():
    plan = _plan()
    g = _flach()
    # Mitte an der Maus, ganze mm ab der Feldkante
    platz, grund = pz.einrasten(plan, 380.3, 150.2, g)
    assert grund == "" and platz.frei and platz.feld == _frei_id(plan)
    assert platz.mm == (round(380.3 - 46 - WAND_X), round(150.2 - 93))
    a = pz.abdruck(plan, platz, g)
    assert a.frei and a.koerper == a.fuss and a.koerper.breite == pytest.approx(92)
    assert a.koerper.x0 == pytest.approx(WAND_X + platz.mm[0]) and not a.ausserhalb and a.zellen() == []
    # im Feld gehalten, solange er hineinpasst
    platz, _ = pz.einrasten(plan, 505, 330, g)
    assert platz.mm == pytest.approx((210 - 92, 335 - 186))


def test_drehung_in_90_grad_schritten():
    plan = _plan()
    g = _flach()
    platz, _ = pz.einrasten(plan, 400, 100, g, 90)
    a = pz.abdruck(plan, platz, g)
    assert platz.drehung == 90 and (a.koerper.breite, a.koerper.tiefe) == pytest.approx((186, 92))
    # Drehen behält die vordere linke Ecke, im Feld gehalten
    p0 = pz.Platz(_frei_id(plan), 0, 0, 0, mm=(100.0, 10.0))
    p1 = pz.gedreht(plan, p0, g)
    assert p1.drehung == 90 and p1.mm == pytest.approx((210 - 186, 10.0))
    assert pz.gedreht(plan, p1, g).drehung == 180


def test_fang_buendig_ohne_spiel_an_feldrand_und_nachbar():
    plan = _plan()
    s = _schublade()
    g = _flach(92, 100)
    feld = _frei_id(plan)
    # 3 mm neben der Feldkante links: bündig, kein Spiel
    platz, _ = pz.einrasten(plan, WAND_X + 3 + 46, 60, g, fang_mm=5)
    assert platz.mm[0] == pytest.approx(0.0)
    pz.hinzufuegen(s, plan, "a", pz.Platz(feld, 0, 0, 0, mm=(0.0, 0.0)))
    belegt = pz.belegung(s, plan, lambda k: g)
    # zweiter Einsatz knapp hinter dem ersten: liegt Kante an Kante (y0 = 100 genau)
    platz, _ = pz.einrasten(plan, WAND_X + 46, 100 + 2 + 50, g, belegt=belegt, fang_mm=5)
    assert platz.mm == pytest.approx((0.0, 100.0))
    pz.hinzufuegen(s, plan, "b", platz, verwaiste=False)
    neu = pz.belegung(s, plan, lambda k: g)
    assert not any(b.rot for b in neu)
    # Hilfslinie: linke Kanten fluchten, Kante an Kante
    linien = pz.fanglinien(neu[1], neu)
    assert ((WAND_X, 0.0), (WAND_X, 200.0)) in linien
    # ohne Fang (Alt) nur ganze mm
    platz, _ = pz.einrasten(plan, WAND_X + 46 + 3.4, 100 + 2.4 + 50, g, belegt=belegt, fang_mm=0)
    assert platz.mm == pytest.approx((3.0, 102.0))


def test_fang_mit_krummem_mass_ohne_ueberlappung():
    """Kein Runden nach dem Fang: Ein Nachbar mit 83,527 mm Breite darf nicht rot werden."""
    plan = _plan()
    s = _schublade()
    g = _flach(83.527, 50)
    feld = _frei_id(plan)
    pz.hinzufuegen(s, plan, "a", pz.Platz(feld, 0, 0, 0, mm=(0.0, 0.0)))
    belegt = pz.belegung(s, plan, lambda k: g)
    platz, _ = pz.einrasten(plan, WAND_X + 83.527 + 1 + 41.76, 25, g, belegt=belegt, fang_mm=5)
    pz.hinzufuegen(s, plan, "b", platz, verwaiste=False)
    assert not any(b.rot for b in pz.belegung(s, plan, lambda k: g))


def test_kollision_rot():
    plan = _plan()
    s = _schublade()
    g = _flach(92, 100)
    feld = _frei_id(plan)
    pz.hinzufuegen(s, plan, "a", pz.Platz(feld, 0, 0, 0, mm=(0.0, 0.0)))
    pz.hinzufuegen(s, plan, "b", pz.Platz(feld, 0, 0, 0, mm=(50.0, 50.0)))
    belegt = pz.belegung(s, plan, lambda k: g)
    assert all(pz.UEBERLAPPUNG in b.befunde and b.rot for b in belegt)
    # über den Feldrand (in die Wand): rot
    s2 = _schublade()
    pz.hinzufuegen(s2, plan, "a", pz.Platz(feld, 0, 0, 0, mm=(150.0, 0.0)))
    assert pz.WAND in pz.belegung(s2, plan, lambda k: g)[0].befunde


def test_trennung_der_feldtypen():
    plan = _plan()
    flach, grid = _flach(), pz.Groesse(2, 2)
    platz, grund = pz.einrasten(plan, 100, 100, flach)
    assert platz is None and grund == "Flache Einsätze nur in freie Felder."
    platz, grund = pz.einrasten(plan, 400, 100, grid)
    assert platz is None and grund == "Gridfinity-Einsätze nur in Gridfinity-Felder."
    assert pz.falscher_typ(plan, 100, 100, flach) and not pz.falscher_typ(plan, 400, 100, flach)
    assert pz.falscher_typ(plan, 400, 100, grid) and not pz.falscher_typ(plan, 100, 100, grid)
    assert pz.einrasten(plan, 100, 100, grid)[0] is not None


def test_platz_verwaist_beim_umschalten_und_bauart_befund():
    plan = _plan()
    feld = _frei_id(plan)
    s = _schublade()
    pz.hinzufuegen(s, plan, "a", pz.Platz(feld, 0, 0, 0, mm=(10.0, 10.0)))
    assert pz.platziert(s, plan, "a") == 1
    plan.feld_setzen(feld, art=sp.GRIDFINITY)           # flacher Platz im Gridfinity-Feld: nicht platziert
    assert pz.platziert(s, plan, "a") == 0 and pz.belegung(s, plan, lambda k: _flach()) == []
    plan.feld_setzen(feld, art=sp.FREI)
    assert pz.platziert(s, plan, "a") == 1
    # im Designer auf Gridfinity umgeschaltet: der Platz bleibt, ist aber rot
    b = pz.belegung(s, plan, lambda k: pz.Groesse(2, 2))[0]
    assert pz.BAUART in b.befunde and b.rot and "Bauart" in pz.befund_text(b)


def test_planformat_flach_und_alt():
    p = pz.Platz("f2", 0, 0, 90, {"x": 1}, mm=(12.25, 100.0))
    d = p.nach_json()
    assert d == {"x": 1, "feld": "f2", "zelle": [0, 0], "drehung": 90, "lage_mm": [12.25, 100.0]}
    assert pz.Platz.aus_json(json.loads(json.dumps(d))) == p
    # alter Platz ohne lage_mm: unverändert, Zeichen für Zeichen
    alt = {"feld": "f1", "zelle": [2, 3], "drehung": 0, "fremd": True}
    assert pz.Platz.aus_json(alt).nach_json() == alt and not pz.Platz.aus_json(alt).frei
    assert pz.Platz.aus_json({"feld": "f1", "zelle": [0, 0], "lage_mm": [1, "x"]}) is None


def test_alte_schublade_bleibt_gleich():
    s = _schublade()
    plan = sp.plan_fuer(s)
    pz.hinzufuegen(s, plan, "r", pz.Platz("f1", 1, 2, 90))
    sp.plan_setzen(s, plan)
    vorher = json.dumps(s.nach_json(), sort_keys=True)
    s2 = sb.Schublade.aus_json(json.loads(vorher))
    plan2 = sp.plan_fuer(s2)
    p = s2.einsaetze[0]
    pz.plaetze_setzen(p, pz.plaetze(p))
    sp.plan_setzen(s2, plan2)
    assert json.dumps(s2.nach_json(), sort_keys=True) == vorher


def _lage(plan, s, g, mm, kennung="a"):
    pz.hinzufuegen(s, plan, kennung, pz.Platz(_frei_id(plan), 0, 0, 0, mm=mm), verwaiste=False)


def test_restmass_flach_wie_im_entwurf():
    """Freies Feld 210 × 335, gewählter Einsatz 92 × 186 bei (12, 20), dahinter ein Einsatz quer."""
    plan = _plan()
    s = _schublade()
    groessen = {"a": _flach(92, 186), "b": _flach(150, 60)}
    _lage(plan, s, None, (12.0, 20.0), "a")
    _lage(plan, s, None, (0.0, 320.0 - 60), "b")     # b liegt 54 mm hinter a, von x 0 bis 150
    belegt = pz.belegung(s, plan, groessen.get)
    a = next(b for b in belegt if b.kennung == "a")
    alle = {r.seite: r for r in pz.restmasse(a, belegt, min_mm=0)}
    assert alle["links"].mm == pytest.approx(12) and alle["rechts"].mm == pytest.approx(210 - 104)
    assert alle["vorne"].mm == pytest.approx(20) and alle["hinten"].mm == pytest.approx(260 - 206)
    assert all(r.einheiten is None and r.flach for r in alle.values())
    # Lücke hinten: zwischen a und b, quer über die ganze Feldbreite (nichts im Streifen)
    h = alle["hinten"].luecke
    assert (h.x0, h.y0, h.x1, h.y1) == pytest.approx((WAND_X, 206, 510, 260))
    assert pz.luecke_mass(alle["hinten"]) == pytest.approx((210.0, 54.0))
    # Lücke rechts: quer von vorne bis zu b
    r = alle["rechts"].luecke
    assert (r.x0, r.y0, r.x1, r.y1) == pytest.approx((WAND_X + 104, 0, 510, 260))
    # unter 10 mm entfällt nichts hier; mit 15 mm fällt links (12) weg
    assert [x.seite for x in pz.restmasse(a, belegt, min_mm=15)] == ["vorne", "rechts", "hinten"]
    assert pz.luecke_mass(alle["links"]) == pytest.approx((12.0, 260.0))   # b liegt auch hinter dem Streifen


def test_luecke_zu_klein():
    r = pz.Restmass("links", 8.0, ((0, 0), (8, 0)), sp.Rechteck(0, 0, 8, 100))
    assert pz.luecke_mass(r) is None


def test_restmass_gridfinity_mit_einheiten():
    s = _schublade()
    plan = sp.plan_fuer(s)                          # 12 × 7 E, Raster ab x 3, y 20,5
    g = pz.Groesse(3, 2)
    pz.hinzufuegen(s, plan, "r", pz.Platz("f1", 0, 0, 0))
    pz.hinzufuegen(s, plan, "x", pz.Platz("f1", 0, 4, 0), verwaiste=False)      # 3 × 2 bei Zeile 4 und 5
    belegt = pz.belegung(s, plan, lambda k: g)
    r = belegt[0]
    alle = {m.seite: m for m in pz.restmasse(r, belegt)}
    assert set(alle) == {"rechts", "hinten", "vorne"}       # links nur 3,25 mm: entfällt
    rechts = alle["rechts"]
    assert rechts.einheiten == 9 and rechts.mm == pytest.approx(510 - (3 + 3 * E - 0.25))
    # Block rechts: 9 Spalten frei, quer alle 7 Zeilen frei
    assert pz.luecke_mass(rechts) == (9, 7)
    hinten = alle["hinten"]
    assert hinten.einheiten == 2 and pz.luecke_mass(hinten) == (12, 2)
    assert alle["vorne"].einheiten == 0 and pz.luecke_mass(alle["vorne"]) is None


def test_luecke_neben_gridfinity_ueber_dem_raster_bietet_nichts_flaches():
    """Ragt ein Gridfinity-Einsatz über das Raster, gibt es keine Einheiten; die Lücke bleibt trotzdem Gridfinity."""
    s = _schublade()
    plan = sp.plan_fuer(s)
    pz.hinzufuegen(s, plan, "r", pz.Platz("f1", 11, 0, 0))         # 3 × 2 ab Spalte 11 von 12: ragt hinaus
    belegt = pz.belegung(s, plan, lambda k: pz.Groesse(3, 2))
    links = next(m for m in pz.restmasse(belegt[0], belegt) if m.seite == "links")
    assert not links.flach and links.einheiten is None and pz.luecke_mass(links) is None
