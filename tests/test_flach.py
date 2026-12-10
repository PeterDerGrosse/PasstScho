# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 146 Spur A: Bauart flach (S28c), eingedruckte Magnete mit Druckpause (S30a), nur Daten, Geometrie und Export.

Flacher Einsatz: Außenmaß und Höhe frei in mm, glatte Unterseite mit Fase gegen den Elefantenfuß, ohne Fuß, Lippe und
Überstand; B-Rep und Netzkern liefern dieselben Maße. Eingedruckte Magnete: geschlossener Hohlraum auf dem
Schichtraster, Pause vor der ersten Deckschicht, für PrusaSlicer in der 3MF.
"""

import json
import math
import xml.etree.ElementTree as ET
import zipfile

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib():
    return {"klotz": Eintrag("Klotz", _rechteck(60.0, 20.0), hoehe_mm=10.0, kennung="klotz")}


def _flach(b=80.0, t=50.0, h=12.0, **kw) -> em.Einsatz:
    kw.setdefault("loecher", None)
    return em.Einsatz(bauart=gm.BAUART_FLACH, flach_mass_mm=(b, t), flach_hoehe_mm=h, groesse_automatisch=False,
                      **kw)


def _eingedrueckt(**kw) -> gm.Loecher:
    return gm.Loecher(magnete=True, magnet_art=gm.MAGNET_EINGEDRUECKT, **kw)


def _flaeche_bei(m: m3.Manifold, z: float) -> float:
    return m.slice(z).area()


# Datenmodell und JSON

def test_altdatei_ist_gridfinity_und_bleibt_zeichengleich():
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3)
    d = e.nach_json()
    assert "bauart" not in d and "flach_mass_mm" not in d
    assert "magnet_art" not in d["loecher"] and "boden_unter_magnet_mm" not in d["loecher"]
    neu = em.Einsatz.aus_json(json.loads(json.dumps(d)))
    assert neu.bauart == gm.BAUART_GRIDFINITY and not neu.flach
    assert neu.loecher.magnet_art == gm.MAGNET_OFFEN and neu.loecher.boden_unter_magnet_mm == 0.6
    assert neu.nach_json() == d


def test_json_roundtrip_flach_und_eingedrueckt():
    e = _flach(123.4, 56.7, 18.5, loecher=_eingedrueckt(boden_unter_magnet_mm=0.8))
    d = json.loads(json.dumps(e.nach_json()))
    assert d["bauart"] == "flach" and d["flach_mass_mm"] == [123.4, 56.7] and d["flach_hoehe_mm"] == 18.5
    assert d["loecher"]["magnet_art"] == "eingedrueckt" and d["loecher"]["boden_unter_magnet_mm"] == 0.8
    neu = em.Einsatz.aus_json(d)
    assert neu.flach and neu.flach_mass_mm == (123.4, 56.7) and neu.flach_hoehe_mm == 18.5
    assert neu.loecher.eingedrueckt and neu.loecher.boden_unter_magnet_mm == 0.8
    assert neu.nach_json() == d
    automatisch = em.Einsatz.aus_json({**d, "flach_hoehe_mm": None})
    assert automatisch.flach_hoehe_mm is None


def test_json_ungueltige_werte_werden_standard():
    e = em.Einsatz.aus_json({"bauart": "rund", "flach_mass_mm": "x", "loecher": {"magnet_art": "geklebt",
                                                                                  "boden_unter_magnet_mm": 99}})
    assert e.bauart == gm.BAUART_GRIDFINITY
    assert e.loecher.magnet_art == gm.MAGNET_OFFEN and e.loecher.boden_unter_magnet_mm == 3.0
    e = em.Einsatz.aus_json({"bauart": "flach", "flach_mass_mm": [1, 5000], "flach_hoehe_mm": -3})
    assert e.flach_mass_mm == (gm.FLACH_MIN_MM, gm.FLACH_MAX_MM) and e.flach_hoehe_mm == gm.FLACH_MIN_MM


def test_flach_ignoriert_lippe_und_ueberstand():
    e = _flach(ueberstand={"rechts": 10.0}, lippe=True)
    assert e.ueberstand_tupel == (0.0, 0.0, 0.0, 0.0) and not e.lippe_wirksam
    assert e.koerper_rahmen == (-40.0, -25.0, 40.0, 25.0)
    s = em.schale(e, [])
    assert s.flach and not s.lippe and not s.mit_ueberstand and s.zellmitten() == []
    assert s.aussen_mm == (80.0, 50.0) and s.oberkante_mm == 12.0 and s.gesamthoehe_mm == 12.0
    assert e.ueberstand["rechts"] == 10.0                    # Wert bleibt im Modell


def test_faecher_bleiben_gridfinity():
    from werkzeugkontur import faecher as fc
    e = em.Einsatz(breite=2, tiefe=1)
    fc.faecher_gleich(e, 2, 1)
    e.bauart = gm.BAUART_FLACH
    assert not e.flach
    with pytest.raises(ValueError):
        em.bauart_setzen(e, gm.BAUART_FLACH)


# Maße und Höhe

def test_groesse_automatisch_in_mm_ohne_raster():
    bib = _bib()
    e = em.Einsatz(bauart=gm.BAUART_FLACH, loecher=None, werkzeuge=[em.Platzierung("klotz", 5.0, 3.0)])
    assert em.groesse_anpassen(e, bib)
    b, t = e.flach_mass_mm
    assert b == 73.0 and t == 33.0                          # 61 × 21 mit Offset 0,5, plus Rand 6 mm je Seite
    assert b != pytest.approx(2 * gm.RASTER_MM - gm.SPIEL_MM)
    liste, _ = em.taschen(e, bib)
    x0, y0, x1, y1 = liste[0].rahmen()
    assert (x0 + x1) / 2 == pytest.approx(0.0, abs=1e-3) and (y0 + y1) / 2 == pytest.approx(0.0, abs=1e-3)
    assert not [x for x in em.pruefen(e, bib, UNBEGRENZT) if x.art == "wand"]


def test_hoehe_automatisch_boden_plus_tiefste_tasche_und_manuell():
    bib = _bib()
    e = em.Einsatz(bauart=gm.BAUART_FLACH, loecher=None, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    em.groesse_anpassen(e, bib)
    liste, _ = em.taschen(e, bib)
    assert em.oberkante_mm(e, liste) == pytest.approx(gm.BODEN_STANDARD_MM + 10.0)      # Werkzeughöhe (S22)
    assert em.platz_mm(e, liste) == pytest.approx(10.0)
    e.flach_hoehe_mm = 9.0
    assert em.oberkante_mm(e, liste) == 9.0
    assert [x for x in em.pruefen(e, bib, UNBEGRENZT) if x.art == "tiefe"]
    assert em.oberkante_mm(_flach(h=None), []) == gm.FLACH_MIN_MM          # leer: Mindesthöhe


# Körper: B-Rep und Netz

@pytest.fixture(scope="module")
def flach_koerper():
    s = gm.Schale(bauart=gm.BAUART_FLACH, flach_aussen_mm=(90.0, 60.0), flach_hoehe_mm=12.0, lippe=True)
    return s, nk.bin_netz(s), g.bin_koerper(s)


def test_flach_koerper_masse_ohne_fuss_und_lippe(flach_koerper):
    s, netz, brep = flach_koerper
    x0, y0, z0, x1, y1, z1 = netz.bounding_box()
    assert (x0, y0, z0) == pytest.approx((-45.0, -30.0, 0.0), abs=1e-4)
    assert (x1, y1, z1) == pytest.approx((45.0, 30.0, 12.0), abs=1e-4)     # keine Lippe über der Oberkante
    r = gm.ECKRADIUS_MM
    voll = 90.0 * 60.0 - (4 - math.pi) * r * r
    # ab der Fase voller Querschnitt bis oben, keine Stufen eines Fußes
    for z in (0.5, 3.0, 6.0, 11.9):
        assert _flaeche_bei(netz, z) == pytest.approx(voll, rel=2e-3)
    # unten um die Fase eingezogen (gegen den Elefantenfuß)
    f = gm.FLACH_FASE_MM
    assert _flaeche_bei(netz, 0.001) == pytest.approx(
        (90 - 2 * f) * (60 - 2 * f) - (4 - math.pi) * (r - f) ** 2, rel=2e-3)
    assert _flaeche_bei(netz, gm.FUSS_PROFIL[1][1]) == pytest.approx(voll, rel=2e-3)   # kein Fußprofil
    assert netz.volume() == pytest.approx(voll * 12.0 - f * f * (2 * 90 + 2 * 60) / 2, rel=2e-3)


def test_brep_und_netz_gleich(flach_koerper):
    _s, netz, brep = flach_koerper
    bb = brep.bounding_box()
    assert (bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z) == pytest.approx(netz.bounding_box(),
                                                                                         abs=1e-3)
    assert brep.volume == pytest.approx(netz.volume(), rel=1e-3)


def test_einsatz_flach_brep_und_netz_gleich():
    bib = _bib()
    e = em.Einsatz(bauart=gm.BAUART_FLACH, boden_mm=4.0, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)],
                   loecher=_eingedrueckt())
    em.groesse_anpassen(e, bib)
    vorher = dict(nk.statistik)
    k = nk.einsatz_netz(e, bib)
    b = ez.einsatz_koerper(e, bib)
    assert not k.warnungen and not b.warnungen
    nb, bb = k.teil.bounding_box(), b.teil.bounding_box()
    assert (nb.min.Z, nb.max.Z) == pytest.approx((0.0, 14.0), abs=1e-4)
    assert (nb.max.X - nb.min.X, nb.max.Y - nb.min.Y) == pytest.approx(e.flach_mass_mm, abs=1e-4)
    assert (bb.min.X, bb.min.Z, bb.max.X, bb.max.Z) == pytest.approx((nb.min.X, nb.min.Z, nb.max.X, nb.max.Z),
                                                                     abs=1e-3)
    assert b.teil.volume == pytest.approx(k.teil.volume, rel=2e-3)
    assert nk.statistik["bin_neu"] >= vorher["bin_neu"]
    assert k.schale.flach and k.schale.zellmitten() == []


def test_netz_baut_flach_ohne_rueckfall(caplog):
    s = gm.Schale(bauart=gm.BAUART_FLACH, flach_aussen_mm=(77.0, 41.0), flach_hoehe_mm=10.0, loecher=_eingedrueckt())
    nk.zwischenspeicher_leeren()
    with caplog.at_level("WARNING", logger="werkzeugkontur"):
        nk._bin(s)
    assert not [r for r in caplog.records if "Rückfall" in r.getMessage()]


def test_gridfinity_unveraendert():
    """Bauart Gridfinity: dieselbe Schale wie vor Block 146 (Felder mit Standard), derselbe Körper."""
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3)
    s = em.schale(e, [])
    assert (s.bauart, s.flach_aussen_mm, s.flach_hoehe_mm) == (gm.BAUART_GRIDFINITY, (0.0, 0.0), 0.0)
    assert s.aussen_mm == (83.5, 41.5) and s.oberkante_mm == 21.0 and s.lippe
    assert em.fuss_mm(e) == gm.FUSS_HOEHE_MM and em.oberkante_mm(e, []) == 21.0
    netz = nk.bin_netz(s)
    assert netz.bounding_box()[5] == pytest.approx(21.0 + gm.LIPPE_HOEHE_MM, abs=0.02)


# Umschalten

def test_umschalten_gridfinity_nach_flach_und_zurueck():
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3, loecher=None, formen=[em.Form(em.FORM_KREIS, 10.0, 5.0, 8.0)])
    assert em.bauart_setzen(e, gm.BAUART_FLACH)
    assert e.flach and e.flach_mass_mm == (83.5, 41.5) and e.flach_hoehe_mm == 21.0
    assert not em.bauart_setzen(e, gm.BAUART_FLACH)
    e.flach_mass_mm, e.flach_hoehe_mm = (100.0, 50.0), 20.0
    assert em.bauart_setzen(e, gm.BAUART_GRIDFINITY)
    assert not e.flach and (e.breite, e.tiefe, e.hoehe) == (3, 2, 3)      # 100,5/42 → 3, 50,5/42 → 2, 20/7 → 3
    assert e.aussen_mm[0] >= 100.0 and e.aussen_mm[1] >= 50.0


def test_umschalten_genau_auf_einheiten_und_automatik():
    e = _flach(83.5, 41.5, None)
    em.bauart_setzen(e, gm.BAUART_GRIDFINITY)
    assert (e.breite, e.tiefe, e.hoehe) == (2, 1, None)
    e = _flach(83.6, 41.5, 21.0)
    em.bauart_setzen(e, gm.BAUART_GRIDFINITY)
    assert (e.breite, e.tiefe, e.hoehe) == (3, 1, 3)


def test_umschalten_mit_ueberstand_rueckt_inhalt_auf_die_mitte():
    e = em.Einsatz(breite=1, tiefe=1, hoehe=None, loecher=None, ueberstand={"rechts": 10.0},
                   werkzeuge=[em.Platzierung("klotz", 5.0, 0.0)])
    em.bauart_setzen(e, gm.BAUART_FLACH)
    assert e.flach_mass_mm == (51.5, 41.5)
    assert e.werkzeuge[0].x_mm == pytest.approx(0.0)                 # Rahmen −20,75 … 30,75, Mitte 5
    em.bauart_setzen(e, gm.BAUART_GRIDFINITY)
    assert (e.breite, e.tiefe) == (1, 1) and e.werkzeuge[0].x_mm == pytest.approx(5.0)


# Löcher

def test_lochpositionen_flach_nur_ecken():
    klein = gm.flach_lochpositionen(66.0, 26.0)
    assert klein == [(-25.0, -5.0), (-25.0, 5.0), (25.0, -5.0), (25.0, 5.0)]
    gross = gm.flach_lochpositionen(400.0, 300.0)                # auch lange Seiten: nur die vier Ecken (10.12.2026)
    assert gross == [(-192.0, -142.0), (-192.0, 142.0), (192.0, -142.0), (192.0, 142.0)]
    assert gm.flach_lochpositionen(200.0, 60.0, mitte=(10.0, 5.0)) == [
        (-82.0, -17.0), (-82.0, 27.0), (102.0, -17.0), (102.0, 27.0)]
    schmal = gm.flach_lochpositionen(14.0, 40.0)
    assert schmal == [(0.0, -12.0), (0.0, 12.0)]                  # zu schmal für zwei Ecklöcher: Mitte
    assert gm.flach_lochpositionen(14.0, 14.0) == [(0.0, 0.0)]


def test_loch_rest_greift_bei_flach():
    bib = _bib()
    e = em.Einsatz(bauart=gm.BAUART_FLACH, boden_mm=2.0, loecher=gm.Loecher(magnete=True),
                   werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)], groesse_automatisch=False,
                   flach_mass_mm=(66.0, 26.0))
    befunde = [x for x in em.pruefen(e, bib, UNBEGRENZT) if x.art == "loch_rest"]
    assert befunde and "Magnetlöcher" in befunde[0].text
    assert "3,2" in befunde[0].text                              # 2,4 + 0,8 über der Unterseite (kein Fuß)


# Eingedruckte Magnete

def test_hohlraum_auf_schichtraster():
    l = _eingedrueckt()
    assert l.hohlraum_mm() == pytest.approx((0.6, 3.0))          # 2,4 enthält das Spiel schon, nichts obendrauf
    assert gm.pause_hoehe_mm(l) == pytest.approx(3.0)
    l = _eingedrueckt(boden_unter_magnet_mm=0.7, magnet_tiefe_mm=2.0)
    unten, oben = l.hohlraum_mm()
    assert (unten, oben) == pytest.approx((0.8, 2.8))
    for z in (unten, oben):
        assert abs(z / gm.SCHICHT_MM - round(z / gm.SCHICHT_MM)) < 1e-9
    assert oben - unten >= 2.0 - 1e-9
    assert _eingedrueckt(magnet_tiefe_mm=2.1).hohlraum_mm() == pytest.approx((0.6, 2.8))    # aufs Raster
    assert gm.pause_hoehe_mm(gm.Loecher(magnete=True)) is None
    assert drucken.pause_print_z(_eingedrueckt()) == pytest.approx(3.2)       # erste Deckschicht


@pytest.mark.parametrize("bauart", [gm.BAUART_FLACH, gm.BAUART_GRIDFINITY])
def test_hohlraum_geschlossen(bauart):
    if bauart == gm.BAUART_FLACH:
        kw = dict(bauart=bauart, flach_aussen_mm=(60.0, 40.0), flach_hoehe_mm=8.0)
    else:
        kw = dict(breite=1, tiefe=1, hoehe=2)
    offen = nk.bin_netz(gm.Schale(loecher=gm.Loecher(magnete=True), **kw))
    zu = nk.bin_netz(gm.Schale(loecher=_eingedrueckt(schrauben=True), **kw))
    voll = nk.bin_netz(gm.Schale(loecher=None, **kw))
    n = len(gm.Schale(loecher=None, **kw).lochpositionen())
    teile = zu.decompose()
    assert len(teile) == 1 + n                                    # Körper und n eingeschlossene Hohlräume
    assert sorted(t.volume() for t in teile)[0] < 0               # Hohlräume zählen negativ
    hohl = math.pi * (gm.MAGNET_DURCHMESSER_MM / 2) ** 2 * 2.4
    assert voll.volume() - zu.volume() == pytest.approx(n * hohl, rel=1e-2)   # Schrauben nicht gebaut
    # unten geschlossen: Querschnitt in 0,3 mm voll, bei offenen Magneten mit Löchern
    assert _flaeche_bei(zu, 0.3) == pytest.approx(_flaeche_bei(voll, 0.3), rel=1e-6)
    assert _flaeche_bei(offen, 0.3) < _flaeche_bei(voll, 0.3) - n * 30
    assert _flaeche_bei(zu, 2.0) < _flaeche_bei(voll, 2.0) - n * 30
    assert _flaeche_bei(zu, 2.9) < _flaeche_bei(voll, 2.9) - n * 30
    assert _flaeche_bei(zu, 3.1) == pytest.approx(_flaeche_bei(voll, 3.1), rel=1e-6)     # Decke ab 3,0 mm
    brep = g.bin_koerper(gm.Schale(loecher=_eingedrueckt(schrauben=True), **kw))
    assert brep.volume == pytest.approx(zu.volume(), rel=2e-3)


def test_decke_befund_und_schrauben_aus():
    """Feste Höhe: der Boden unter der Tasche (10 mm tief, Werkzeughöhe) ist Höhe − 10; zu dünn gibt den Befund."""
    bib = _bib()
    e = em.Einsatz(bauart=gm.BAUART_FLACH, boden_mm=2.0, loecher=_eingedrueckt(schrauben=True),
                   werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)], groesse_automatisch=False,
                   flach_mass_mm=(66.0, 26.0), flach_hoehe_mm=12.0)
    befunde = em.pruefen(e, bib, UNBEGRENZT)
    texte = [x.text for x in befunde if x.art == "loch_rest"]
    assert len(texte) == 1 and "eingedruckten Magnete" in texte[0] and "3,6" in texte[0]   # 3,0 + 0,6
    assert [x for x in befunde if x.art == "schrauben_aus"]
    assert em.schrauben_aus_grund(e.loecher) and em.schrauben_aus_grund(gm.Loecher(magnete=True)) is None
    e.flach_hoehe_mm = 13.7                                          # Boden 3,7, Decke 0,7 mm
    assert not [x for x in em.pruefen(e, bib, UNBEGRENZT) if x.art == "loch_rest"]
    e.flach_hoehe_mm = 13.5                                          # Boden 3,5, Decke 0,5 mm
    duenn = [x.text for x in em.pruefen(e, bib, UNBEGRENZT) if x.art == "loch_rest"]
    assert duenn and "0,5" in duenn[0] and "0,6" in duenn[0]


def test_hoehe_automatisch_hebt_boden_fuer_eingedrueckte_magnete():
    """Automatische Höhe: Boden mindestens 0,6 + 2,4 + 0,6 = 3,6 mm, dann kein Befund, auf ganze mm aufgerundet."""
    bib = _bib()
    e = em.Einsatz(bauart=gm.BAUART_FLACH, boden_mm=2.0, loecher=_eingedrueckt(),
                   werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    em.groesse_anpassen(e, bib)
    liste, _ = em.taschen(e, bib)
    assert em.flach_boden_mm(e) == pytest.approx(3.6)
    assert em.oberkante_mm(e, liste) == 14.0                         # 3,6 + 10 = 13,6 → 14
    assert not [x for x in em.pruefen(e, bib, UNBEGRENZT) if x.art == "loch_rest"]
    e.boden_mm = 5.0                                                 # mehr bleibt
    assert em.oberkante_mm(e, liste) == 15.0
    e.boden_mm, e.loecher = 2.0, gm.Loecher(magnete=True)            # offen: keine Anhebung
    assert em.oberkante_mm(e, liste) == 12.0


def test_eingedrueckt_auch_bei_gridfinity_im_fuss():
    e = em.Einsatz(breite=1, tiefe=1, hoehe=3, loecher=_eingedrueckt())
    s = em.schale(e, [])
    assert len(s.lochpositionen()) == 4
    assert not [x for x in em.pruefen(e, {}, UNBEGRENZT) if x.art == "loch_rest"]       # Fuß 4,75 darüber


# Druckpause im Export

def test_pause_xml_prusa_mit_farbwechsel():
    wurzel = ET.fromstring(drucken.farbwechsel_xml(14.2, pausen=[(3.4, "Magnete einlegen")]))
    codes = list(wurzel.iter("code"))
    assert [c.get("print_z") for c in codes] == ["3.4", "14.2"]
    pause, wechsel = codes
    assert pause.get("type") == "1" and pause.get("gcode") == "M601" and pause.get("extra") == "Magnete einlegen"
    assert wechsel.get("type") == "0" and wechsel.get("gcode") == "M600"
    nur = ET.fromstring(drucken.farbwechsel_xml(None, pausen=[(3.4, "a & b")]))
    assert [c.get("extra") for c in nur.iter("code")] == ["a & b"]


def _objekt(pause_mm):
    s = gm.Schale(bauart=gm.BAUART_FLACH, flach_aussen_mm=(40.0, 30.0), flach_hoehe_mm=8.0)
    return drucken.Objekt("Flach", [("Flach", nk.NetzTeil(nk.bin_netz(s)), None)], pause_mm=pause_mm)


def test_pause_in_der_3mf_fuer_prusa_nicht_fuer_bambu(tmp_path):
    prusa = tmp_path / "p.3mf"
    drucken.objekte_schreiben([_objekt(3.4)], prusa, farbwechsel_mm=10.0, slicer=dr.PRUSA_MK3S.slicer)
    assert drucken.pausen_lesen(prusa) == [(3.4, "Magnete einlegen")]
    assert drucken.farbwechsel_lesen(prusa) == [10.0]
    bambu = tmp_path / "b.3mf"
    drucken.objekte_schreiben([_objekt(3.4)], bambu, slicer=dr.H2D_EIN.slicer)
    with zipfile.ZipFile(bambu) as z:
        namen = z.namelist()
    assert drucken.FARBWECHSEL_DATEI not in namen and "Metadata/custom_gcode_per_layer.xml" not in namen
    ohne = tmp_path / "o.3mf"
    drucken.objekte_schreiben([_objekt(None)], ohne, slicer=dr.PRUSA_MK3S.slicer)
    with zipfile.ZipFile(ohne) as z:
        assert drucken.FARBWECHSEL_DATEI not in z.namelist()


def test_einsatz_export_mit_pause_und_hinweis(tmp_path):
    e = _flach(60.0, 40.0, 8.0, loecher=_eingedrueckt())
    d = drucken.einsatz_3mf_schreiben(e, {}, dr.PRUSA_MK3S, "Flach", tmp_path / "f.3mf")
    assert d.objekt.pause_mm == pytest.approx(3.2)
    assert drucken.pausen_lesen(tmp_path / "f.3mf") == [(3.2, "Magnete einlegen")]
    assert any("Pause bei 3,2 mm" in h and "Magnete einlegen" in h and "0,2 mm" in h for h in d.hinweise)
    b = drucken.einsatz_3mf_schreiben(e, {}, dr.H2D_EIN, "Flach", tmp_path / "b.3mf")
    assert any("Bambu Studio" in h and "3,2" in h and "Schichten von 0,2 mm" in h for h in b.hinweise)
    assert drucken.pause_text(None, 3.2).startswith("Pause bei 3,2 mm: Magnete einlegen")
    assert "Oberkante 3 mm" in drucken.pause_text(None, 3.2)


# Druckbett, Vorgaben

def test_druckbett_befund_flach():
    e = _flach(260.0, 100.0, 10.0)
    befund = drucken.flach_bett_befund(e, dr.PRUSA_MK3S)
    assert befund is not None and befund.art == "druckbett_flach" and "260 × 100 mm" in befund.text
    assert drucken.flach_bett_befund(_flach(200.0, 100.0), dr.PRUSA_MK3S) is None
    assert drucken.flach_bett_befund(em.Einsatz(breite=8, tiefe=1), dr.PRUSA_MK3S) is None
    warnung = drucken.einsatz_bett_warnung(e, {}, dr.PRUSA_MK3S)
    assert warnung and "flachen Einsatz" in warnung and "Rasterlinie" not in warnung
    assert [x for x in em.pruefen(e, {}, dr.PRUSA_MK3S.bett) if x.art == "druckbett"]


def test_vorgabe_bauart_und_magnet_art_fuer_neue_einsaetze(tmp_path):
    from werkzeugkontur.optionen import Optionen
    try:
        o = Optionen(tmp_path).mit_bauart_vorgabe(gm.BAUART_FLACH, gm.MAGNET_EINGEDRUECKT)
        assert o.einsatz_vorgaben["bauart"] == "flach"
        assert o.einsatz_vorgaben["loecher"]["magnet_art"] == "eingedrueckt"
        em.einsatz_vorgaben_setzen(o.einsatz_vorgaben)
        neu = em.einsatz_neu()
        assert neu.flach and neu.loecher.magnet_art == gm.MAGNET_EINGEDRUECKT   # Magnete selbst bleiben aus
        zurueck = em.bauart_vorgabe_setzen(o.einsatz_vorgaben, gm.BAUART_GRIDFINITY, gm.MAGNET_OFFEN)
        assert zurueck == {}                         # wieder eingebaut: weder Bauart noch Löcher als eigene Vorgabe
        # der eingebaute Wert ist keine eigene Vorgabe
        assert em.bauart_vorgabe_setzen({}, gm.BAUART_GRIDFINITY, gm.MAGNET_OFFEN) == {}
        with pytest.raises(ValueError):
            em.bauart_vorgabe_setzen({}, "rund")
    finally:
        em.einsatz_vorgaben_setzen({})
    assert not em.einsatz_neu().flach


# Nacharbeit nach der Prüfung (Block 146 Spur A)

def test_pause_auch_ohne_farbwechsel_in_einzeldatei(tmp_path):
    """Weg des Einzel-Exports (`gui_einsatz.export_schreiben`): Netzdatei schreiben, dann Farbwechsel und Pause."""
    from werkzeugkontur import netzdatei as nd
    o = _objekt(3.2)
    for drucker, erwartet in ((dr.PRUSA_MK3S, [(3.2, "Magnete einlegen")]), (dr.H2D_EIN, []), (None, [(3.2,
                                                                                                    "Magnete einlegen")])):
        pfad = tmp_path / f"{getattr(drucker, 'anzeige', 'ohne')}.3mf"
        nd.dreimf_einfach("Flach", o.teile[0][1], pfad, slicer=None if drucker is None else drucker.slicer)
        drucken.farbwechsel_fuer_drucker(pfad, o.farbwechsel_mm, drucker, drucken.pausen_fuer([o]))
        assert drucken.pausen_lesen(pfad) == erwartet
        assert drucken.farbwechsel_lesen(pfad) == []
    beides = tmp_path / "beides.3mf"
    nd.dreimf_einfach("Flach", o.teile[0][1], beides, slicer=dr.PRUSA_MK3S.slicer)
    drucken.farbwechsel_fuer_drucker(beides, 7.4, dr.PRUSA_MK3S, drucken.pausen_fuer([o]))
    assert drucken.pausen_lesen(beides) == [(3.2, "Magnete einlegen")] and drucken.farbwechsel_lesen(beides) == [7.4]


def _auftrag(tmp_path, endung, drucker):
    from werkzeugkontur import ablage as ab
    from werkzeugkontur import schubladen as sbl
    from werkzeugkontur import stueckliste as st
    a = ab.Ablage(tmp_path / "Haupt")
    e = _flach(60.0, 40.0, 12.0, loecher=_eingedrueckt(), name="Flach")
    e.kennung = "flach"
    ab.json_schreiben(e.nach_json(), a.einsaetze / "Flach.json")
    s = sbl.Schublade("s1", "Werkstatt", 1, 2)
    s.einsaetze = [sbl.Posten("flach", 1)]
    stl = st.erstellen([(s, None)], em.H2D_EINE_DUESE, ab.einsaetze(a), {})
    ziel = tmp_path / f"A_{endung}_{getattr(drucker, 'anzeige', 'ohne')}"
    return stl, st.druckauftrag_schreiben(stl, ziel, {}, em.H2D_EINE_DUESE, endung, drucker=drucker)


@pytest.mark.parametrize("endung, drucker", [("3mf", None), ("3mf", dr.PRUSA_MK3S), ("3mf", dr.H2D_EIN),
                                             ("stl", None)])
def test_druckauftrag_pause_und_hinweis(tmp_path, endung, drucker):
    stl, erg = _auftrag(tmp_path, endung, drucker)
    dateien = [p for p in erg.pfade if p.suffix == f".{endung}"]
    assert len(dateien) == 1, erg.fehler
    assert "60x40x12mm" in dateien[0].name                        # flach: Maß in mm statt Einheiten
    assert stl.einsaetze[0].groesse_text == "60 × 40 × 12 mm"
    hinweise = [h for h in erg.fehler if "3,2" in h and "Magnete einlegen" in h]
    assert len(hinweise) == 1, erg.fehler
    if endung == "3mf":
        erwartet = [] if drucker is dr.H2D_EIN else [(3.2, "Magnete einlegen")]
        assert drucken.pausen_lesen(dateien[0]) == erwartet


@pytest.mark.parametrize("breite", [17.0, 20.0, 22.0, 23.0])
def test_lochpositionen_flach_schmal_ohne_ueberlappung(breite, caplog):
    s = gm.Schale(bauart=gm.BAUART_FLACH, flach_aussen_mm=(breite, 60.0), flach_hoehe_mm=10.0,
                  loecher=_eingedrueckt())
    punkte = s.lochpositionen()
    assert {x for x, _ in punkte} == {0.0}                          # nur die Mitte in x
    d = gm.MAGNET_DURCHMESSER_MM
    for i, p in enumerate(punkte):
        for q in punkte[i + 1:]:
            assert math.dist(p, q) >= d + gm.LOCH_WAND_MM - 1e-6
    nk.zwischenspeicher_leeren()
    with caplog.at_level("WARNING", logger="werkzeugkontur"):
        netz = nk.bin_netz(s)
    assert not [r for r in caplog.records if "Rückfall" in r.getMessage()]
    assert len(netz.decompose()) == 1 + len(punkte)                 # Körper dicht, je Loch ein Hohlraum
    offen = nk.bin_netz(gm.Schale(bauart=gm.BAUART_FLACH, flach_aussen_mm=(breite, 60.0), flach_hoehe_mm=10.0,
                                  loecher=gm.Loecher(magnete=True)))
    assert len(offen.decompose()) == 1
    breit = gm.flach_lochpositionen(24.0, 60.0)                     # 8 mm Abstand reicht für 6,5 + 1
    assert sorted({x for x, _ in breit}) == [-4.0, 4.0]


def test_flach_mass_und_hoehe_auf_ganze_mm():
    bib = _bib()
    e = em.Einsatz(bauart=gm.BAUART_FLACH, loecher=None, boden_mm=2.3, werkzeuge=[em.Platzierung("klotz", 5.0, 3.0)])
    em.groesse_anpassen(e, bib)
    b, t = e.flach_mass_mm
    assert b == int(b) and t == int(t)
    liste, _ = em.taschen(e, bib)
    assert em.oberkante_mm(e, liste) == 13.0                        # 2,3 + 10 = 12,3 → 13
    em.flach_werte_setzen(e, 100.2, 50.0, 12.01)
    assert e.flach_mass_mm == (101.0, 50.0) and e.flach_hoehe_mm == 13.0
    em.flach_werte_setzen(e, hoehe_automatisch=True)
    assert e.flach_hoehe_mm is None and e.flach_mass_mm == (101.0, 50.0)
    em.flach_werte_setzen(e, 3.0)
    assert e.flach_mass_mm[0] == gm.FLACH_MIN_MM
    assert em.flach_mm_aufrunden(42.0000001) == 42.0


def test_flach_nach_gridfinity_hoehe_mit_fuss():
    bib = _bib()                                                     # Klotz 10 mm hoch: Tasche 11 mm
    e = em.Einsatz(bauart=gm.BAUART_FLACH, loecher=None, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)],
                   groesse_automatisch=False, flach_mass_mm=(80.0, 40.0), flach_hoehe_mm=14.0)
    em.bauart_setzen(e, gm.BAUART_GRIDFINITY, bib)
    assert e.hoehe == gm.hoehe_fuer(11.0, e.boden_mm) == 3             # 4,75 + 2 + 11 = 17,75 → 3, nicht 14/7 = 2
    liste, _ = em.taschen(e, bib)
    assert not [x for x in em.pruefen(e, bib, UNBEGRENZT) if x.art == "tiefe"]
    # hin und zurück bleibt die Höhe
    g3 = em.Einsatz(breite=2, tiefe=1, hoehe=3, loecher=None, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    em.bauart_setzen(g3, gm.BAUART_FLACH, bib)
    em.bauart_setzen(g3, gm.BAUART_GRIDFINITY, bib)
    assert g3.hoehe == 3


def test_druckbett_befund_flach_wert_in_knappster_lage():
    befund = drucken.flach_bett_befund(_flach(220.0, 215.0), dr.PRUSA_MK3S)      # Bett 250 × 210
    assert befund is not None and befund.wert_mm == pytest.approx(5.0)
    assert drucken.flach_bett_befund(_flach(260.0, 100.0), dr.PRUSA_MK3S).wert_mm == pytest.approx(10.0)


def test_loch_oberkante_bei_eingedrueckten_magneten():
    from werkzeugkontur import faecher as fc
    l = _eingedrueckt(boden_unter_magnet_mm=2.4)                     # Hohlraum 2,4 … 4,8
    assert l.magnet_oberkante_mm() == pytest.approx(4.8) == l.loch_oberkante_mm()
    assert gm.Loecher(magnete=True, schrauben=True).magnet_oberkante_mm() == gm.MAGNET_TIEFE_MM
    # Fächer: Boden über der Hohlraum-Oberkante statt der Magnettiefe
    e = em.Einsatz(breite=2, tiefe=1, loecher=_eingedrueckt(boden_unter_magnet_mm=3.0))   # 3,0 … 5,4
    assert fc.boden_fuer_loecher(e) == pytest.approx(1.5)             # 5,4 + 0,8 − 4,75 = 1,45 → 1,5
    # Zapfen: die Bohrung (Unterkante 4,95 mm) trifft den Hohlraum bis 4,8, nicht den Magneten bis 2,4
    tief = {"k": Eintrag("K", _rechteck(60, 30), hoehe_mm=5.0, kennung="k")}
    z = em.Einsatz(breite=2, tiefe=1, hoehe=3, tiefe_mm=14.25, groesse_automatisch=False, loecher=l,
                   werkzeuge=[em.Platzierung("k", 0.0, 0.0)])
    z.bodenart = em.BODEN_EINLAGE
    loch = gm.Schale(2, 1).lochpositionen()[2]
    z.zapfen = [(loch[0] + 1.0, loch[1]), (-15.0, 0.0)]
    assert [x.grund for x in em.zapfen_aufloesen(z, em.taschen(z, tief)[0])] == ["loch", None]
    z.loecher = gm.Loecher(magnete=True)                            # offen 2,4 mm: kein Treffer
    assert all(x.wirksam for x in em.zapfen_aufloesen(z, em.taschen(z, tief)[0]))


def test_namen_flach_in_mm():
    from werkzeugkontur import einsatz_pdf
    s = em.schale(_flach(84.0, 42.0, 13.0), [])
    assert s.groesse_name() == "84x42x13mm" and s.groesse_name(" × ") == "84 × 42 × 13 mm"
    assert em.schale(em.Einsatz(breite=2, tiefe=1, hoehe=3), []).groesse_name() == "2x1x3"
    halb = em.schale(_flach(83.5, 42.0, 13.0), [])        # Anzeige mit Komma, Dateiname mit Punkt (Spur A-UI)
    assert halb.groesse_name() == "83.5x42x13mm" and halb.groesse_name(" × ") == "83,5 × 42 × 13 mm"
    assert einsatz_pdf.plan(_flach(84.0, 42.0, 13.0, name="Satz"), {}).titel == "Satz 84 × 42 × 13 mm"


# Hohlräume eingedrückter Magnete bleiben in Vorschau und Export (Nacharbeit Block 146 Spur A): `bereinigt` setzte
# nach `decompose` mit `Manifold.compose` zusammen, das die Hüllen der Hohlräume (negatives Volumen) verwarf

def _mit_magneten(bauart: str, variante: str, loecher) -> em.Einsatz:
    kw = dict(loecher=loecher, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    if variante == "boden_farbig":
        kw["boden_farbig"] = True
    elif variante == "einlage":
        kw["boden_einlage"] = True
    elif variante == "einfarbig":
        kw["schrift"] = em.SCHRIFT_VERTIEFT
    if bauart == gm.BAUART_FLACH:
        return _flach(80.0, 50.0, 16.0, **kw)
    return em.Einsatz(breite=2, tiefe=1, hoehe=3, **kw)


def _hohlraum_mm3() -> float:
    unten, oben = _eingedrueckt().hohlraum_mm()
    return math.pi * (gm.MAGNET_DURCHMESSER_MM / 2) ** 2 * (oben - unten)


def _netze_aus_3mf(pfad) -> list[m3.Manifold]:
    """Alle Netze einer 3MF (auch Bambu mit Teilen in eigenen Modelldateien) als Manifold."""
    netze = []
    with zipfile.ZipFile(pfad) as z:
        for name in z.namelist():
            if not name.endswith(".model"):
                continue
            for knoten in ET.fromstring(z.read(name)).iter():
                if not knoten.tag.endswith("}mesh"):
                    continue
                ecken = np.array([[float(v.get(a)) for a in "xyz"] for v in knoten.iter()
                                  if v.tag.endswith("}vertex")], dtype=np.float32)
                dreiecke = np.array([[int(d.get(a)) for a in ("v1", "v2", "v3")] for d in knoten.iter()
                                     if d.tag.endswith("}triangle")], dtype=np.uint32)
                m = m3.Manifold(m3.Mesh(vert_properties=ecken, tri_verts=dreiecke))
                assert m.status() == m3.Error.NoError, name
                netze.append(m)
    return netze


def _hohlraeume_pruefen(mit: m3.Manifold, ohne: m3.Manifold, n: int) -> None:
    assert mit.status() == m3.Error.NoError
    assert sum(1 for t in mit.decompose() if t.volume() < 0) == n                # n geschlossene Hüllen
    assert ohne.volume() - mit.volume() == pytest.approx(n * _hohlraum_mm3(), rel=2e-2)
    loch = math.pi * (gm.MAGNET_DURCHMESSER_MM / 2) ** 2
    assert _flaeche_bei(ohne, 1.8) - _flaeche_bei(mit, 1.8) == pytest.approx(n * loch, rel=2e-2)   # Magnetmitte
    assert _flaeche_bei(mit, 0.3) == pytest.approx(_flaeche_bei(ohne, 0.3), rel=1e-6)           # unten zu


VARIANTEN = ["standard", "boden_farbig", "einlage", "einfarbig"]


def test_bereinigt_behaelt_hohlraum_und_entfernt_splitter():
    voll = m3.Manifold.cube((10.0, 10.0, 10.0), True) - m3.Manifold.cube((2.0, 2.0, 2.0), True)
    splitter = m3.Manifold.cube((1.0, 1.0, 1e-5)).translate((20.0, 0.0, 0.0))
    r = nk.bereinigt(m3.Manifold.compose([voll, splitter]))
    assert r.status() == m3.Error.NoError and r.volume() == pytest.approx(992.0)
    assert sorted(t.volume() for t in r.decompose()) == pytest.approx([-8.0, 1000.0])
    assert nk.bereinigt(voll) is voll                                    # nichts fällt weg: unverändert


@pytest.mark.parametrize("bauart", [gm.BAUART_FLACH, gm.BAUART_GRIDFINITY])
@pytest.mark.parametrize("variante", VARIANTEN)
def test_hohlraeume_in_vorschau_und_koerper(bauart, variante):
    bib = _bib()
    e = _mit_magneten(bauart, variante, _eingedrueckt())
    ohne = _mit_magneten(bauart, variante, None)
    n = len(em.schale(e, []).alle_lochpositionen())
    assert n >= 4
    for farben in (True, None, False):
        k = nk.netzkern_koerper(e, bib, farben=farben, einlagen=True)
        k0 = nk.netzkern_koerper(ohne, bib, farben=farben, einlagen=True)
        _hohlraeume_pruefen(k.teil, k0.teil, n)
        if k.grund is not None:
            _hohlraeume_pruefen(k.grund, k0.grund, n)
    # das gezeichnete Netz: Dreiecke an der Wand jedes Hohlraums
    netz = nk.vorschau_netz_manifold(e, bib).netz
    ecken = np.asarray(netz.ecken)[np.asarray(netz.dreiecke)].mean(axis=1)
    unten, oben = _eingedrueckt().hohlraum_mm()
    for x, y in em.schale(e, []).alle_lochpositionen():
        r = np.hypot(ecken[:, 0] - x, ecken[:, 1] - y)
        an_der_wand = (r > gm.MAGNET_DURCHMESSER_MM / 2 - 0.3) & (r < gm.MAGNET_DURCHMESSER_MM / 2 + 0.01) & (
            ecken[:, 2] > unten) & (ecken[:, 2] < oben)
        assert an_der_wand.sum() >= 8, (x, y)


@pytest.mark.parametrize("bauart", [gm.BAUART_FLACH, gm.BAUART_GRIDFINITY])
@pytest.mark.parametrize("variante", VARIANTEN)
@pytest.mark.parametrize("drucker", [dr.H2D_EIN, dr.PRUSA_MK3S], ids=["h2d", "mk3s"])
def test_hohlraeume_im_export(tmp_path, bauart, variante, drucker):
    bib = _bib()
    e = _mit_magneten(bauart, variante, _eingedrueckt())
    n = len(em.schale(e, []).alle_lochpositionen())
    d = drucken.einsatz_3mf_schreiben(e, bib, drucker, "Mit", tmp_path / "mit.3mf")
    drucken.einsatz_3mf_schreiben(_mit_magneten(bauart, variante, None), bib, drucker, "Ohne", tmp_path / "ohne.3mf")
    assert d.objekt.pause_mm == pytest.approx(3.2)                    # die Pause hat nur Sinn mit Hohlraum
    mit = max(_netze_aus_3mf(tmp_path / "mit.3mf"), key=lambda m: m.volume())     # Bin bzw. Grundkörper
    ohne = max(_netze_aus_3mf(tmp_path / "ohne.3mf"), key=lambda m: m.volume())
    _hohlraeume_pruefen(mit, ohne, n)


@pytest.mark.parametrize("bauart", [gm.BAUART_FLACH, gm.BAUART_GRIDFINITY])
def test_hohlraeume_mit_farbboden(bauart):
    """Export-Körper mit farbigem Boden in allen drei Arten (`farben`): die Hohlräume der Magnete bleiben."""
    bib = _bib()
    e = _mit_magneten(bauart, "boden_farbig", _eingedrueckt())
    n = len(em.schale(e, []).alle_lochpositionen())
    for farben in (True, None, False):
        k = nk.einsatz_netz(e, bib, farben=farben)
        assert k.teil.is_valid
        hohl = [t.volume() for t in k.teil.manifold.decompose() if t.volume() < 0]
        assert len(hohl) == n and hohl == pytest.approx([-_hohlraum_mm3()] * n, rel=2e-2)


def test_magnet_vorgabe_hin_und_zurueck_laesst_keinen_rest():
    # Fable-Prüfung A-UI: eingedruckt und wieder offen ist keine eigene Löcher-Vorgabe
    d = em.bauart_vorgabe_setzen({}, magnet_art=gm.MAGNET_EINGEDRUECKT)
    assert d["loecher"]["magnet_art"] == gm.MAGNET_EINGEDRUECKT
    assert "loecher" not in em.bauart_vorgabe_setzen(d, magnet_art=gm.MAGNET_OFFEN)


def test_gridfinity_hoehe_1_nach_flach_mindestens_flach_min():
    e = em.Einsatz(name="h1", breite=1, tiefe=1, hoehe=1)
    em.bauart_setzen(e, gm.BAUART_FLACH)
    assert e.flach_hoehe_mm >= gm.FLACH_MIN_MM
