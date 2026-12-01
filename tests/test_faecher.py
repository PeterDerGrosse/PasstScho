# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 88: Fächer im Einsatzmodell (Bin mit hohlem Innenraum und Trennwänden) in B-Rep und Netzkern, ohne Qt."""

import json
import math

import manifold3d as m3
import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur import schubladenplan as sp

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)
MAGNETE = gm.Loecher(magnete=True, schrauben=False)
# Volumen des alten Standard-Bins 2 × 1 × 3 mit 2 Fächern (`gridfinity.standardbin_koerper`, entfernt in Block 90),
# je (Lippe, Magnetlöcher), einmal gemessen
STANDARDBIN_VOLUMEN_MM3 = {(True, True): 26337.12350039059, (False, True): 24767.44328413625,
                           (True, False): 26974.238490538577}


def _bin(x=2, y=1, fx=2, fy=1, hoehe=3, lippe=True, loecher=MAGNETE) -> em.Einsatz:
    e = em.Einsatz(breite=x, tiefe=y, hoehe=hoehe, lippe=lippe, loecher=loecher)
    em.faecher_gleich(e, fx, fy)
    return e


# Modell und JSON

def test_json_ohne_faecher_unveraendert():
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3)
    d = e.nach_json()
    assert "faecher" not in d
    assert em.Einsatz.aus_json(json.loads(json.dumps(d))).faecher is None
    assert em.Einsatz.aus_json(d).nach_json() == d


def test_json_rundlauf_mit_faechern():
    e = _bin(2, 1, 3, 2)
    w = next(w for w in e.faecher.waende() if w.wand.achse == sp.X)
    e.faecher.wand_setzen(w.id, w.wand.pos + 3.0)
    text = json.dumps(e.nach_json(), ensure_ascii=False)
    d = json.loads(text)
    assert set(d["faecher"]) == {"format", "naechste", "wurzel"}          # ohne Spiel und Grundplatte
    neu = em.Einsatz.aus_json(d)
    assert isinstance(neu.faecher, fc.Faecherplan) and neu.faecher.min_feld_mm == gm.FACH_MIN_MM
    assert neu == e and neu.faecher.nach_json() == e.faecher.nach_json()
    assert json.dumps(neu.nach_json(), ensure_ascii=False) == text
    assert (neu.faecher.breite, neu.faecher.tiefe) == pytest.approx(fc.innenmass(e))


def test_faecher_gleich_3x2_wie_standardbin():
    e = _bin(2, 1, 3, 2)
    b, t = fc.innenmass(e)
    assert (b, t) == pytest.approx((2 * 42 - 0.5 - 2.4, 42 - 0.5 - 2.4))
    assert e.hoehe == 3 and e.faecher.min_feld_mm == 5.0 and sp.Plan.min_feld_mm == sp.MIN_FELD_MM
    felder = e.faecher.felder()
    assert len(felder) == 6 and {f.feld.art for f in felder} == {sp.FREI}
    # Fach wie beim alten Standard-Bin: Innenraum minus Trennwände, gleich geteilt
    fach_b, fach_t = (b - 2 * gm.TRENNWAND_MM) / 3, (t - gm.TRENNWAND_MM) / 2
    for f in felder:                       # Feld bis zur Mittellinie: Fach plus halbe Wand je Innenseite
        innen_x = sum(1 for k in (f.rechteck.x0, f.rechteck.x1) if 0.01 < k < b - 0.01)
        innen_y = sum(1 for k in (f.rechteck.y0, f.rechteck.y1) if 0.01 < k < t - 0.01)
        assert f.rechteck.breite - innen_x * gm.TRENNWAND_MM / 2 == pytest.approx(fach_b, abs=0.11)
        assert f.rechteck.tiefe - innen_y * gm.TRENNWAND_MM / 2 == pytest.approx(fach_t, abs=0.11)
    waende = em.fachwaende(e)
    assert len(waende) == 2 + 3                       # zwei Wände längs, die Querwand je Spalte
    raum = em.innenraum(e)
    for w in waende:
        assert min(w.breite, w.tiefe) == pytest.approx(gm.TRENNWAND_MM)
        assert raum.x0 - 1e-9 <= w.x0 and w.x1 <= raum.x1 + 1e-9 and raum.y0 - 1e-9 <= w.y0 and w.y1 <= raum.y1 + 1e-9


def test_anlegen_setzt_regeln_durch_und_hoehe():
    e = em.Einsatz(breite=1, tiefe=1, werkzeuge=[em.Platzierung("x", 0.0, 0.0)], boden_sparen=True,
                   ueberstand={"rechts": 5.0}, unterseite={"rechts": gm.FLACH}, boden_farbig=True)
    em.faecher_gleich(e, 2, 2)
    assert e.werkzeuge == [] and not e.boden_sparen and not e.groesse_automatisch
    # Block 127: Überstand, Unterseite und zweifarbiger Boden bleiben, die Fächer teilen den Innenraum samt Überstand
    assert e.ueberstand["rechts"] == 5.0 and e.unterseite["rechts"] == gm.FLACH and e.boden_farbig
    assert e.faecher.breite == pytest.approx(42 - 0.5 + 5.0 - 2 * gm.BIN_WAND_MM)
    assert e.hoehe == gm.FAECHER_STANDARD_HOEHE == 6
    e.hoehe = None
    assert em.hoehe_fuer_taschen(e, []) == 6
    with pytest.raises(ValueError, match="passen nicht"):
        em.faecher_gleich(em.Einsatz(breite=1, tiefe=1), 10, 1)


def test_pruefen_meldet_verbotenes_und_bauform_laesst_es_weg():
    e = _bin(2, 1, 2, 1)
    assert not [b for b in em.pruefen(e, {}) if b.art == "faecher"]
    e.werkzeuge.append(em.Platzierung("fehlt", 0.0, 0.0))
    e.boden_sparen = True
    befund = next(b for b in em.pruefen(e, {}) if b.art == "faecher")
    assert "Werkzeuge" in befund.text and "sparender Boden" in befund.text
    bau = em.bauform(e)
    assert bau.werkzeuge == [] and not bau.boden_sparen and e.werkzeuge and e.boden_sparen
    assert em.bauform(em.Einsatz()) is not None


def test_wand_verschieben_und_entfernen_im_modell():
    e = _bin(2, 1, 3, 1)
    w1, w2 = sorted(e.faecher.waende(), key=lambda w: w.wand.pos)
    lo, hi = e.faecher.wand_grenzen(w1.id)
    assert lo == pytest.approx(5.0) and hi == pytest.approx(w2.wand.pos - 5.0)
    assert e.faecher.wand_setzen(w1.id, 1.0) == pytest.approx(5.0)
    assert em.fachwaende(e)[0].x0 == pytest.approx(em.innenraum(e).x0 + 5.0 - gm.TRENNWAND_MM / 2)
    with pytest.raises(ValueError, match="weitere Wände"):
        e.faecher.wand_entfernen(w1.id)                 # trägt die zweite Wand
    e.faecher.wand_entfernen(w2.id)
    assert len(em.fachwaende(e)) == 1 and len(e.faecher.felder()) == 2


def test_groesse_aendern_passt_plan_an_ohne_einsatz_zu_aendern():
    e = _bin(3, 1, 3, 1)
    e.breite = 1
    plan = fc.plan_fuer(e)
    assert plan is not e.faecher and plan.breite == pytest.approx(fc.innenmass(e)[0])
    assert e.faecher.breite == pytest.approx(3 * 42 - 0.5 - 2.4)
    assert all(w.wand.pos <= plan.breite - 5.0 for w in plan.waende())


# Geometrie

def _vergleich(e: em.Einsatz):
    b = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True)
    n = nk.netzkern_koerper(e, {}, farben=False)
    assert b.teil.is_valid and not b.warnungen and not n.warnungen
    assert n.teil.status() == m3.Error.NoError and len(n.teil.decompose()) == 1
    assert n.teil.volume() == pytest.approx(b.teil.volume, rel=0.005)
    return b, n


@pytest.mark.parametrize("lippe, loecher", [(True, MAGNETE), (False, MAGNETE), (True, None)])
def test_volumen_wie_standardbin(lippe, loecher):
    e = _bin(2, 1, 2, 1, lippe=lippe, loecher=loecher)
    b, n = _vergleich(e)
    assert em.schale(e, []) == gm.Schale(2, 1, 3, lippe, loecher)
    alt = STANDARDBIN_VOLUMEN_MM3[(lippe, loecher is not None)]
    assert b.teil.volume == pytest.approx(alt, rel=0.001)
    assert n.teil.volume() == pytest.approx(alt, rel=0.001)
    # Innenraum hohl: viel weniger als der volle Bin
    assert b.teil.volume < 0.5 * g.bin_koerper(em.schale(e, [])).volume


def test_unregelmaessige_waende_und_cache_unberuehrt():
    e = _bin(2, 2, 3, 2, hoehe=4)
    voll = g.bin_koerper(em.schale(e, []), gemerkt=True).volume
    waende = e.faecher.waende()
    quer = next(w for w in waende if w.wand.achse == sp.Y)
    e.faecher.wand_setzen(quer.id, quer.wand.pos + 12.0)
    laengs = next(w for w in waende if w.wand.achse == sp.X)
    e.faecher.wand_setzen(laengs.id, laengs.wand.pos - 7.0)
    ohne = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True).teil.volume
    feld = e.faecher.felder()[0]
    e.faecher.teilen(feld.id, sp.Y, feld.rechteck.y0 + 8.0)
    b, n = _vergleich(e)
    # die neue Wand steht im Fach bis zur Mittellinie der Längswand, die halbe Dicke steckt schon in ihr
    schale = em.schale(e, [])
    hoehe = fc.wandhoehe_mm(e, schale.oberkante_mm) - fc.boden_z(e)
    wand = (feld.rechteck.breite - gm.TRENNWAND_MM / 2) * gm.TRENNWAND_MM * hoehe
    assert b.teil.volume - ohne == pytest.approx(wand, rel=0.01)
    assert g.bin_koerper(em.schale(e, []), gemerkt=True).volume == pytest.approx(voll, rel=1e-9)


def test_export_ohne_werkzeuge_mit_leerer_bibliothek(tmp_path):
    from werkzeugkontur import drucken as dr
    from werkzeugkontur import drucker as drk
    from werkzeugkontur import netzdatei as nd
    e = _bin(1, 1, 2, 2)
    k = nk.einsatz_netz(e, {})
    assert k.teil.is_valid and k.grund is None and k.farbe is None
    assert nd.stl_schreiben(k.teil, tmp_path / "bin.stl").stat().st_size > 0
    for drucker in (drk.H2D_EIN, drk.PRUSA_MK3S):
        druck = dr.einsatz_3mf_schreiben(e, {}, drucker, "Bin", tmp_path / f"{drucker.slicer}.3mf")
        assert druck.koerper.teil.is_valid and (tmp_path / f"{drucker.slicer}.3mf").stat().st_size > 0


# Block 127: Fächer wachsen in den Überstand, Farbschicht unter dem ganzen Fachboden

def _bin_ueberstand(unterseite=gm.FUSS, farbig=False, rechts=10.0, links=0.0) -> em.Einsatz:
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3, lippe=True, loecher=MAGNETE, boden_farbig=farbig,
                   ueberstand={"rechts": rechts, "links": links}, unterseite={"rechts": unterseite})
    em.faecher_gleich(e, 2, 1)
    return e


def test_innenraum_waechst_in_den_ueberstand():
    e = _bin_ueberstand(rechts=10.0, links=4.0)
    raum = em.innenraum(e)
    x0, y0, x1, y1 = e.koerper_rahmen
    w = gm.BIN_WAND_MM
    assert (raum.x0, raum.y0, raum.x1, raum.y1) == pytest.approx((x0 + w, y0 + w, x1 - w, y1 - w))
    assert fc.innenmass(e) == pytest.approx((2 * 42 - 0.5 + 14.0 - 2 * w, 42 - 0.5 - 2 * w))
    # gleich geteilt über den ganzen Innenraum: die Wand steht mittig im Innenraum, nicht mittig im Bin
    (wand,) = em.fachwaende(e)
    assert (wand.x0 + wand.x1) / 2 == pytest.approx((raum.x0 + raum.x1) / 2, abs=0.06)
    assert fc.regelverstoesse(e) == [] and em.bauform(e) is e
    e.boden_sparen = True
    bau = em.bauform(e)
    assert not bau.boden_sparen and bau.ueberstand == e.ueberstand and bau.boden_farbig == e.boden_farbig


def test_plan_verschieben_haelt_die_waende_im_bin():
    e = _bin(2, 1, 3, 1)
    w1 = sorted(e.faecher.waende(), key=lambda w: w.wand.pos)[0]
    e.faecher.wand_setzen(w1.id, w1.wand.pos + 4.0)               # nicht mehr gleich geteilt
    vorher = sorted((w.x0 + w.x1) / 2 for w in em.fachwaende(e))
    alt = em.innenraum(e)
    e.ueberstand = {**e.ueberstand, "links": 10.0}
    e.faecher = fc.plan_verschieben(e.faecher, alt, em.innenraum(e))
    assert e.faecher.breite == pytest.approx(fc.innenmass(e)[0])
    assert sorted((w.x0 + w.x1) / 2 for w in em.fachwaende(e)) == pytest.approx(vorher, abs=1e-6)
    # gleich geteilt bleibt gleich geteilt
    g2 = _bin(2, 1, 3, 1)
    alt = em.innenraum(g2)
    g2.ueberstand = {**g2.ueberstand, "rechts": 12.0}
    g2.faecher = fc.plan_verschieben(g2.faecher, alt, em.innenraum(g2))
    assert fc.gleich_geteilt(g2.faecher) == (3, 1) and g2.faecher.breite == pytest.approx(fc.innenmass(g2)[0])


def _vergleich_genau(e: em.Einsatz, farben=False):
    b = ez.einsatz_koerper(e, {}, UNBEGRENZT, farben=None if farben else False)
    n = nk.netzkern_koerper(e, {}, farben=None if farben else False)
    assert b.teil.is_valid and not b.warnungen and not n.warnungen
    assert n.teil.status() == m3.Error.NoError and len(n.teil.decompose()) == 1
    assert n.teil.volume() == pytest.approx(b.teil.volume, rel=0.001)
    paare = [(b.teil, n.teil)] + ([(b.farbe, n.farbe), (b.grund, n.grund)] if farben else [])
    for brep, netz in paare:
        bb = brep.bounding_box()
        assert netz.bounding_box() == pytest.approx((bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z),
                                                    abs=0.01)
    return b, n


@pytest.mark.parametrize("unterseite", [gm.FUSS, gm.FLACH])
def test_faecher_im_ueberstand_netzkern_wie_brep(unterseite):
    e = _bin_ueberstand(unterseite)
    b, n = _vergleich_genau(e)
    x0, y0, x1, y1 = e.koerper_rahmen
    bb = b.teil.bounding_box()
    assert (bb.min.X, bb.max.X) == pytest.approx((x0, x1), abs=0.01)
    # hohl bis in den Überstand: weniger als ein voller Bin, und weniger als ohne Wachsen um den ganzen Überstand
    voll = g.bin_koerper(em.schale(e, [])).volume
    assert b.teil.volume < 0.5 * voll
    raum = em.innenraum(e)
    assert raum.x1 == pytest.approx(x1 - gm.BIN_WAND_MM)
    # der Querschnitt knapp über dem Boden ist im Überstand leer (Fach), die Wand außen bleibt 1,2 mm
    z = fc.boden_z(e) + 1.0
    schnitt = n.teil.slice(z)
    probe = m3.CrossSection.square((0.4, 0.4), True).translate((x1 - gm.BIN_WAND_MM - 3.0, 0.0))
    assert (schnitt ^ probe).area() == pytest.approx(0.0, abs=1e-6)
    wand = m3.CrossSection.square((0.4, 0.4), True).translate((x1 - gm.BIN_WAND_MM / 2, 0.0))
    assert (schnitt ^ wand).area() == pytest.approx(0.16, rel=1e-3)
    if unterseite == gm.FLACH:                     # flach: unter dem Überstand kein Fuß
        assert (n.teil.slice(1.0) ^ probe).area() == pytest.approx(0.0, abs=1e-6)


def test_farbschicht_unter_dem_ganzen_fachboden():
    e = _bin_ueberstand(farbig=True)
    assert e.zweifarbig
    b, n = _vergleich_genau(e, farben=True)
    assert b.farbe is not None and n.farbe is not None and b.grund is not None and n.grund is not None
    assert n.farbe.volume() == pytest.approx(b.farbe.volume, rel=0.001)
    assert n.grund.volume() == pytest.approx(b.grund.volume, rel=0.001)
    assert n.grund.volume() + n.farbe.volume() == pytest.approx(n.teil.volume(), rel=1e-4)
    # Fläche des Innenraums ohne Trennwand mal Dicke (Ecken gerundet: etwas weniger)
    raum = em.innenraum(e)
    r = fc.eckradius_mm()
    flaeche = raum.breite * raum.tiefe - (4 - math.pi) * r * r - gm.TRENNWAND_MM * raum.tiefe
    assert b.farbe.volume == pytest.approx(flaeche * e.farbschicht_mm, rel=0.002)
    z0, z1 = fc.farbschicht_z(e)
    fb = b.farbe.bounding_box()
    assert (fb.min.Z, fb.max.Z) == pytest.approx((z0, z1), abs=1e-3)
    assert (fb.min.X, fb.max.X) == pytest.approx((raum.x0, raum.x1), abs=0.01)


def test_farbboden_im_3mf_zwei_teile(tmp_path):
    from werkzeugkontur import drucken as dr
    from werkzeugkontur import drucker as drk
    e = _bin_ueberstand(farbig=True)
    import re
    import zipfile

    from werkzeugkontur import netzdatei as nd
    druck = dr.einsatz_3mf_schreiben(e, {}, drk.H2D_EIN, "Bin", tmp_path / "bin.3mf")
    assert druck.koerper.farbe is not None and druck.koerper.grund is not None
    z1 = fc.farbschicht_z(e)[1]
    assert druck.koerper.farbe.bounding_box().max.Z == pytest.approx(z1, abs=1e-3)    # keine Lamellen über dem Boden
    with zipfile.ZipFile(tmp_path / "bin.3mf") as z:
        inhalt = " ".join(z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.endswith(".model"))
    namen = re.findall(r'<object [^>]*name="([^"]*)"', inhalt)
    farbe, grund = nd.teilname_anzeige(nd.TEIL_FARBE), nd.teilname_anzeige(nd.TEIL_GRUND)
    assert namen.count(farbe) == 1 and namen.count(grund) == 1, namen


def test_faecher_im_ueberstand_vorne_hinten():
    e = em.Einsatz(breite=1, tiefe=2, hoehe=3, loecher=MAGNETE, boden_farbig=True,
                   ueberstand={"hinten": 8.0, "vorne": 4.0}, unterseite={"vorne": gm.FLACH})
    em.faecher_gleich(e, 1, 2)
    raum = em.innenraum(e)
    assert (raum.y0, raum.y1) == pytest.approx((e.koerper_rahmen[1] + gm.BIN_WAND_MM, e.koerper_rahmen[3]
                                                - gm.BIN_WAND_MM))
    (wand,) = em.fachwaende(e)
    assert (wand.y0 + wand.y1) / 2 == pytest.approx((raum.y0 + raum.y1) / 2, abs=0.06)   # gleich_teilen rundet
    b, n = _vergleich_genau(e, farben=True)
    fb = b.farbe.bounding_box()
    assert (fb.min.Y, fb.max.Y) == pytest.approx((raum.y0, raum.y1), abs=0.01)


def test_ueberstand_kleiner_teilt_gleich_neu_mit_weniger_faechern():
    e = em.Einsatz(breite=1, tiefe=1, hoehe=3, ueberstand={"rechts": 30.0})
    em.faecher_gleich(e, 10, 1)
    alt = em.innenraum(e)
    e.ueberstand = {**e.ueberstand, "rechts": 3.0}
    neu = fc.plan_verschieben(e.faecher, alt, em.innenraum(e))
    x, y = fc.gleich_geteilt(neu)
    assert y == 1 and 1 < x < 10 and len(neu.felder()) == x
    with pytest.raises(ValueError):
        fc.gleich_teilen(neu.breite, neu.tiefe, x + 1, 1)
    assert neu.hinweise and f"{x} × 1 statt 10 × 1" in neu.hinweise[-1]


def test_verschobene_waende_fallen_weg_ohne_negative_lage():
    e = _bin_ueberstand(rechts=0.0, links=30.0)
    w = e.faecher.waende()[0]
    e.faecher.wand_setzen(w.id, 8.0)                    # im Überstand links, nicht mehr gleich geteilt
    alt = em.innenraum(e)
    e.ueberstand = {**e.ueberstand, "links": 0.0}
    neu = fc.plan_verschieben(e.faecher, alt, em.innenraum(e))
    assert neu.waende() == [] and neu.hinweise == ["1 Wand passt nicht mehr in den Innenraum und fällt weg."]


def test_alte_datei_mit_ueberstand_behaelt_die_waende():
    """Auf main entstand ein Bin mit Fächern und gespeichertem Überstand über „Überstand vorschlagen …“; der Plan
    bezog sich auf den Innenraum ohne Überstand. Beim Laden bleiben die Wände im Bin, wo sie waren."""
    e = _bin(2, 1, 3, 1)
    w = sorted(e.faecher.waende(), key=lambda x: x.wand.pos)[0]
    e.faecher.wand_setzen(w.id, w.wand.pos + 4.0)
    vorher = sorted((r.x0 + r.x1) / 2 for r in em.fachwaende(e))
    d = json.loads(json.dumps(e.nach_json()))
    assert "bezug" not in d["faecher"]
    d["ueberstand"] = {"links": 10.0, "vorne": 6.0}
    d["ueberstand_regel"] = em.UEBERSTAND_REGEL
    alt = em.Einsatz.aus_json(d)
    assert alt.faecher.breite == pytest.approx(fc.innenmass(alt)[0])
    assert sorted((r.x0 + r.x1) / 2 for r in em.fachwaende(alt)) == pytest.approx(vorher, abs=1e-6)
    # neu gespeichert steht der Bezug in der Datei, und der Plan liest sich unverändert
    d2 = json.loads(json.dumps(alt.nach_json()))
    assert d2["faecher"]["bezug"] == "rahmen" and "bezug" not in alt.faecher.extra
    wieder = em.Einsatz.aus_json(d2)
    assert wieder.faecher == alt.faecher and wieder == alt
    # ohne Überstand kein Bezug: Dateien ohne Überstand bleiben wie bisher
    assert set(_bin(2, 1, 2, 1).nach_json()["faecher"]) == {"format", "naechste", "wurzel"}


# Boden bei Schraublöchern (Block 136, Peter 01.12.2026: Standardboden 2,1 mm statt 2,0)

def test_neuer_faecher_bin_mit_schrauben_hebt_boden_auf_2_1():
    e = _bin(loecher=gm.Loecher(magnete=True, schrauben=True))
    assert e.boden_mm == pytest.approx(2.1)
    assert not [b for b in em.pruefen(e, {}, UNBEGRENZT) if b.art == "loch_rest"]


def test_neuer_faecher_bin_ohne_schrauben_behaelt_boden():
    assert _bin().boden_mm == pytest.approx(gm.BODEN_STANDARD_MM)
    assert _bin(loecher=None).boden_mm == pytest.approx(gm.BODEN_STANDARD_MM)


def test_dickerer_boden_bleibt():
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3, loecher=gm.Loecher(schrauben=True), boden_mm=3.0)
    em.faecher_gleich(e, 2, 1)
    assert e.boden_mm == pytest.approx(3.0)


def test_gespeicherter_bin_mit_schrauben_bleibt_beim_laden():
    e = _bin(loecher=gm.Loecher(schrauben=True))
    d = e.nach_json()
    d["boden_mm"] = 2.0
    geladen = em.Einsatz.aus_json(d)
    assert geladen.boden_mm == pytest.approx(2.0)
    assert [b for b in em.pruefen(geladen, {}, UNBEGRENZT) if b.art == "loch_rest"]


def test_boden_fuer_loecher_mit_einlage():
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3, loecher=gm.Loecher(schrauben=True))
    e.boden_einlage, e.farbschicht_mm = True, 0.6
    assert fc.boden_fuer_loecher(e) == pytest.approx(2.7)
