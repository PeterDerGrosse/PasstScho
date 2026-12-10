# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 140 Spur A: Stärke und Radius der Trennwände eines Bins mit Fächern.

Standardwerte (1,2 mm, Radius 0) bauen bit-gleich wie vorher (Volumen, Dreiecke und Stand-Schlüssel gegen Werte, die
auf dem Stand vor Block 140 gemessen wurden), die Datei bleibt gleich. Stärke 0,8 und 3,0 mm, Radius an T-Stoß, Kreuz
und Außenwand, Netzkern gegen B-Rep, Begrenzung mit gelbem Hinweis, Datei-Rundlauf, Lage von Formen in gerundeten
Ecken, Einsatz-Vorgaben und die Felder im Dialog und in der Gruppe „Fächer“ samt Verlauf.

Prüfbilder (Draufsicht, 3D, Dialog, Gruppe „Fächer“) nur mit der Umgebungsvariablen PRUEFBILDER (Ordner)."""

import json
import math
import os
from pathlib import Path

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import brep_dienst as bdienst
from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import faecher_elemente as fe
from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur import netzvergleich as nv
from werkzeugkontur import schubladenplan as sp

from werkzeugkontur.sprache import zahl as _zahl  # noqa: E402

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)
PRUEFBILDER = Path(os.environ["PRUEFBILDER"]) if os.environ.get("PRUEFBILDER") else None

# Gemessen auf dem Stand vor Block 140 (743bee4): Netzkern-Volumen und Dreiecke (mit Farben), B-Rep-Volumen,
# Stand-Schlüssel, Volumen der Farbschicht in beiden Kernen
BASIS = {
    "b32_lippe": (82149.96785597685, 3376, 82153.37786411826, "fee28500b2d73cb3be6c1e46", None, None),
    "b32_ohne": (79731.36448680183, 2092, 79734.44576617381, "752bf4fbe03123bcc24d267d", None, None),
    "b21_farbe": (32128.410392040914, 2258, 32131.212816484498, "dec7e516d6f2cf7c4031f0e8", 1871.04279025873,
                  1871.1049237379793),
}


def sprache_zahl(wert: float) -> str:
    return _zahl(wert, 2, kuerzen=True)


def _basis_bin(name: str) -> em.Einsatz:
    # offset_mm 1,0 wie bei der Messung: der Offset (Standard seit 10.12.2026 0,5 mm) steht in der Datei und damit im
    # Stand-Schlüssel; ein Bin mit Fächern hat keine Taschen, die Geometrie hängt nicht davon ab
    if name == "b32_lippe":
        e = em.Einsatz(breite=3, tiefe=2, hoehe=4, lippe=True, offset_mm=1.0)
        em.faecher_gleich(e, 3, 2)
    elif name == "b32_ohne":
        e = em.Einsatz(breite=3, tiefe=2, hoehe=4, lippe=False, offset_mm=1.0)
        em.faecher_gleich(e, 3, 2)
    else:
        e = em.Einsatz(breite=2, tiefe=1, hoehe=6, lippe=True, offset_mm=1.0)
        e.bodenart = em.BODEN_ZWEIFARBIG
        em.faecher_gleich(e, 2, 1)
    return e


def _bin(breite=3, tiefe=2, x=3, y=2, hoehe=4, lippe=True, wand=None, radius=None, bodenart=em.BODEN_AUS):
    e = em.Einsatz(breite=breite, tiefe=tiefe, hoehe=hoehe, lippe=lippe)
    e.bodenart = bodenart
    em.faecher_gleich(e, x, y, wand, radius)
    return e


def _vergleich(e, farben=False):
    """Netzkern gegen B-Rep: dicht, ein Stück, Volumen unter 0,2 %, Hausdorff P99,9 unter 0,05 mm."""
    k = nk.netzkern_koerper(e, {}, farben=farben)
    assert not k.warnungen and k.teil.status() == m3.Error.NoError and len(k.teil.decompose()) == 1
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=farben)
        assert not ref.warnungen and ref.teil.is_valid
        v_brep = float(ref.teil.volume)
        brep = nv.brep_manifold(ref.teil, 0.02)
    assert abs(k.teil.volume() - v_brep) / v_brep < 0.002
    if not farben:
        h = nv.hausdorff(k.teil, brep, k.schale.oberkante_mm, 0.0, anzahl=20000, kante_mm=1.0)
        for richtung, werte in h.items():
            assert werte["p999"] < 0.05, (richtung, werte)
    return k, ref


# Standardwerte: alte Geometrie, alte Datei, alter Stand-Schlüssel

@pytest.mark.parametrize("name", list(BASIS))
def test_standardwerte_bauen_wie_vorher(name, monkeypatch):
    monkeypatch.setattr(bdienst, "KERN_STAND", "136.3")     # Stand der Messung; andere Spuren dürfen ihn erhöhen
    e = _basis_bin(name)
    assert fc.wanddicke(e.faecher) == gm.TRENNWAND_MM and fc.wandradius(e.faecher) == 0.0
    assert fc.zwickel(e) == []
    d = e.nach_json()["faecher"]
    assert fc.TRENNWAND_SCHLUESSEL not in d and fc.WANDRADIUS_SCHLUESSEL not in d
    netz, dreiecke, brep, schluessel, farbe_netz, farbe_brep = BASIS[name]
    assert bdienst.stand_schluessel(e, {}) == schluessel
    k = nk.netzkern_koerper(e, {}, farben=True)
    assert k.teil.volume() == pytest.approx(netz, abs=1e-6) and k.teil.num_tri() == dreiecke
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=True)
    assert float(ref.teil.volume) == pytest.approx(brep, abs=1e-3)
    if farbe_netz is None:
        assert k.farbe is None
    else:
        assert k.farbe.volume() == pytest.approx(farbe_netz, abs=1e-6)
        assert float(ref.farbe.volume) == pytest.approx(farbe_brep, abs=1e-3)


def test_standardwerte_gesetzt_schreiben_nichts(monkeypatch):
    """Werden die Standardwerte ausdrücklich gesetzt (etwa aus dem Dialog), bleibt die Datei wie ohne."""
    monkeypatch.setattr(bdienst, "KERN_STAND", "136.3")
    e = _basis_bin("b32_lippe")
    vorher = json.dumps(e.nach_json(), sort_keys=True)
    e.faecher = fc.wandwerte_aendern(e.faecher, 1.2, 0.0)
    assert json.dumps(e.nach_json(), sort_keys=True) == vorher
    assert bdienst.stand_schluessel(e, {}) == BASIS["b32_lippe"][3]
    neu = _bin(wand=1.2, radius=0.0)
    assert fc.TRENNWAND_SCHLUESSEL not in neu.faecher.extra and fc.WANDRADIUS_SCHLUESSEL not in neu.faecher.extra


# Stärke

@pytest.mark.parametrize("wand", [0.8, 3.0])
def test_staerke_waende_lichte_weiten_und_kerne(wand):
    e = _bin(wand=wand)
    plan = e.faecher
    assert fc.wanddicke(plan) == wand and fc.gleich_geteilt(plan) == (3, 2)
    for r in fc.fachwaende(e):
        assert min(r.breite, r.tiefe) == pytest.approx(wand)
    # gleiche lichte Weiten (Lagen auf 0,1 mm gerundet), Summe aus Fächern und Wänden gleich dem Innenmaß
    masse = [fc.fach_masse(plan, f.id) for f in plan.felder()]
    bx = sorted({round(m[0], 1) for m in masse})
    assert bx[-1] - bx[0] <= 0.15
    zeile = [f for f in plan.felder() if f.rechteck.y0 == 0.0]
    assert sum(fc.fach_masse(plan, f.id)[0] for f in zeile) + 2 * wand == pytest.approx(plan.breite)
    # Etikett und Lage für eine lichte Weite rechnen mit der Stärke
    w = plan.waende()[0]
    links, rechts = fc.lichte_weiten(plan, w.id)
    assert fc.lage_fuer_weite(plan, w.id, links) == pytest.approx(w.wand.pos)
    standard = nk.netzkern_koerper(_bin(), {}, farben=False).teil.volume()
    k, _ref = _vergleich(e)
    assert (k.teil.volume() > standard) == (wand > gm.TRENNWAND_MM)


def test_staerke_aendern_teilt_gleiche_faecher_neu_und_haelt_scoops():
    e = _bin(x=3, y=2)
    plan = e.faecher
    f = plan.felder()[0].id
    fc.scoop_setzen(plan, f, "vorne", 6.0)
    neu = fc.wandwerte_aendern(plan, 2.4)
    assert fc.wanddicke(neu) == 2.4 and fc.gleich_geteilt(neu) == (3, 2)
    assert fc.scoop(neu, f) == fc.Scoop("vorne", 6.0)
    assert [x.id for x in neu.felder()] == [x.id for x in plan.felder()]
    assert fc.wanddicke(plan) == gm.TRENNWAND_MM                      # Kopie, der Plan bleibt
    # von Hand verschoben: die Mittellinien bleiben
    w = plan.waende()[0]
    plan.wand_setzen(w.id, w.wand.pos + 7.0)
    assert fc.gleich_geteilt(plan) is None
    neu = fc.wandwerte_aendern(plan, 3.0)
    assert [x.wand.pos for x in neu.waende()] == [x.wand.pos for x in plan.waende()]
    # nur der Radius: Lagen bleiben auch bei gleicher Teilung
    gleich = _bin().faecher
    assert [x.wand.pos for x in fc.wandwerte_aendern(gleich, None, 4.0).waende()] == [
        x.wand.pos for x in gleich.waende()]


def test_ueberstand_und_gleich_teilen_behalten_die_werte():
    e = _bin(x=2, y=1, wand=2.0, radius=2.5)
    alt = fc.innenraum(e)
    e.ueberstand = {"rechts": 12.0}
    neu = fc.plan_verschieben(e.faecher, alt, fc.innenraum(e))
    assert (fc.wanddicke(neu), fc.wandradius(neu)) == (2.0, 2.5) and fc.gleich_geteilt(neu) == (2, 1)
    em.faecher_gleich(e, 3, 1)                          # ohne Angabe: die Werte des bisherigen Plans
    assert (fc.wanddicke(e.faecher), fc.wandradius(e.faecher)) == (2.0, 2.5)


def test_eingabe_begrenzt_und_unlesbares_gilt_als_standard():
    plan = _bin().faecher
    fc.wandwerte_setzen(plan, 5.0, 25.0)
    assert (fc.wanddicke(plan), fc.wandradius(plan)) == (fc.TRENNWAND_MAX_MM, fc.WANDRADIUS_MAX_MM)
    fc.wandwerte_setzen(plan, 0.1, -3.0)
    assert (fc.wanddicke(plan), fc.wandradius(plan)) == (fc.TRENNWAND_MIN_MM, 0.0)
    assert fc.WANDRADIUS_SCHLUESSEL not in plan.extra
    plan.extra[fc.TRENNWAND_SCHLUESSEL] = "dick"
    plan.extra[fc.WANDRADIUS_SCHLUESSEL] = float("nan")
    assert (fc.wanddicke(plan), fc.wandradius(plan)) == (gm.TRENNWAND_MM, 0.0)


# Radius

def test_zwickel_an_t_stoss_kreuz_und_aussenwand():
    """2 × 2 Fächer: in jedem Fach drei Ecken mit Trennwand (Kreuz in der Mitte, T-Stöße an der Außenwand), die Ecke
    des Innenraums bleibt beim Eckradius. 3 × 1: T-Stöße der Längswände an vorne und hinten."""
    e = _bin(breite=2, tiefe=2, x=2, y=2, radius=3.0)
    z = fc.zwickel(e)
    assert len(z) == 12 and all(x.radius_mm == 3.0 for x in z)
    raum = fc.innenraum(e)
    wx = next(w for w in e.faecher.waende() if w.wand.achse == sp.X).wand.pos
    wy = next(w for w in e.faecher.waende() if w.wand.achse == sp.Y).wand.pos
    mx, my = raum.x0 + wx, raum.y0 + wy                 # Mittellinien der Wände (Lagen auf 0,1 mm gerundet)
    am_kreuz = [x for x in z if abs(x.x - mx) < 1.0 and abs(x.y - my) < 1.0]
    assert len(am_kreuz) == 4 and {(x.sx, x.sy) for x in am_kreuz} == {(1, 1), (-1, 1), (1, -1), (-1, -1)}
    for x in am_kreuz:                                # an den Wandflächen
        assert abs(abs(x.x - mx) - gm.TRENNWAND_MM / 2) < 1e-9 and abs(abs(x.y - my) - gm.TRENNWAND_MM / 2) < 1e-9
    assert not any(abs(x.x - raum.x0) < 1e-6 and abs(x.y - raum.y0) < 1e-6 for x in z)    # Ecke des Innenraums
    assert len(fc.zwickel(_bin(x=3, y=1, radius=3.0))) == 8
    assert fc.zwickel(_bin(x=1, y=1, radius=3.0)) == []                                    # kein Stoß


@pytest.mark.parametrize("lippe", [True, False])
def test_radius_volumen_und_kerne(lippe):
    e0 = _bin(breite=2, tiefe=2, x=2, y=2, lippe=lippe, wand=2.0)
    e = _bin(breite=2, tiefe=2, x=2, y=2, lippe=lippe, wand=2.0, radius=3.0)
    ohne = nk.netzkern_koerper(e0, {}, farben=False).teil.volume()
    k, ref = _vergleich(e)
    hoehe = fc.wandhoehe_mm(e, k.schale.oberkante_mm) - fc.boden_z(e)
    erwartet = len(fc.zwickel(e)) * 9.0 * (1 - math.pi / 4) * hoehe
    assert erwartet * 0.99 < k.teil.volume() - ohne < erwartet * 1.03
    # B-Rep exakt: ein fehlender Zwickel (1/12) fiele hier auf
    with g.GEOMETRIE_SPERRE:
        brep0 = float(ez.einsatz_koerper(e0, {}, UNBEGRENZT, bin_gemerkt=True, farben=False).teil.volume)
    assert float(ref.teil.volume) - brep0 == pytest.approx(erwartet, rel=0.01)


def test_radius_querschnitt_ist_ein_viertelkreis():
    """Stab senkrecht auf der Winkelhalbierenden am Kreuz: Material bis zum Bogen, dahinter frei bis zum Boden."""
    e = _bin(breite=2, tiefe=2, x=2, y=2, radius=4.0)
    k = nk.netzkern_koerper(e, {}, farben=False).teil
    z = next(x for x in fc.zwickel(e) if x.sx == 1 and x.sy == 1 and x.x > fc.innenraum(e).x0 + 5)
    boden, oben = fc.boden_z(e), k.bounding_box()[5]
    bogen = 4.0 * (1 - 1 / math.sqrt(2))              # Abstand Ecke–Bogen auf der Winkelhalbierenden je Achse
    for d, voll in ((bogen - 0.3, True), (bogen + 0.3, False)):
        x, y = z.x + d, z.y + d
        stab = m3.Manifold.cube((0.1, 0.1, 2.0)).translate((x - 0.05, y - 0.05, boden + 5.0))
        assert ((k ^ stab).volume() > 0.015) == voll, d
    assert boden < oben


def test_radius_begrenzt_mit_gelbem_hinweis():
    e = _bin(breite=1, tiefe=1, x=5, y=1, radius=10.0)     # Fächer etwa 6,6 mm licht
    plan = e.faecher
    radien = fc.wandradien(plan)
    licht = min(fc.fach_masse(plan, f.id)[0] for f in plan.felder())
    assert all(r <= licht / 2 for r in radien.values()) and max(radien.values()) < 10.0
    befunde = [b for b in em.pruefen(e, {}) if b.art == "wandradius_begrenzt"]
    assert len(befunde) == 1 and "passt in" in befunde[0].text and "10 mm" in befunde[0].text
    kleinster = min(r for _id, r in fc.wandradius_begrenzt(plan))
    assert sprache_zahl(math.floor(kleinster * 100 + 1e-6) / 100) in befunde[0].text
    _vergleich(e)
    # passt der Radius, kein Hinweis
    assert not [b for b in em.pruefen(_bin(radius=3.0), {}) if b.art == "wandradius_begrenzt"]


@pytest.mark.parametrize("radius", [4.0, 10.0])
def test_scoops_an_gerundeten_ecken_in_beiden_kernen(radius):
    """Scoop an der Außenwand und an Trennwänden in Fächern mit Radius (Block 140 mit Block 136), auch mit gleichem
    Radius wie der Scoop (10 mm: Zylinder von Zwickel und Scoop gleich groß, Achsen schneiden sich)."""
    e = _bin(breite=2, tiefe=2, x=2, y=2, hoehe=4, radius=radius)
    f1, f2, f3, f4 = [f.id for f in e.faecher.felder()]
    fc.scoop_setzen(e.faecher, f1, "vorne", 10.0)
    fc.scoop_setzen(e.faecher, f2, "rechts", 10.0)                  # an der Trennwand
    fc.scoop_setzen(e.faecher, f3, "links", 6.0)
    fc.scoop_setzen(e.faecher, f4, "hinten", 10.0)
    assert len(fc.scoops_wirksam(e)) == 4 and fc.zwickel(e)
    _vergleich(e)
    e.bodenart = em.BODEN_ZWEIFARBIG
    _vergleich(e, farben=True)


def test_dicke_wand_am_rand_mit_grossem_radius():
    """3 mm Wand 5 mm vor der Außenwand mit Radius 10: der Zwickel reicht in die Rundung der Innenraum-Ecke."""
    e = _bin(breite=2, tiefe=1, x=1, y=1, hoehe=4)
    w = e.faecher.teilen("f1", sp.X, 5.0)
    assert e.faecher.wand(w) is not None
    e.faecher = fc.wandwerte_aendern(e.faecher, 3.0, 10.0)
    assert fc.wandradius_begrenzt(e.faecher)
    _vergleich(e)


def test_farbschicht_und_einlage_mit_radius():
    flaeche = 4 * 25.0 * (1 - math.pi / 4)               # vier Zwickel mit Radius 5 (2 × 1 Fächer)
    # mitgedruckt: die Farbschicht spart die Zwickel aus, beide Kerne gleich
    e = _bin(breite=2, tiefe=1, x=2, y=1, wand=2.0, radius=5.0, bodenart=em.BODEN_ZWEIFARBIG)
    assert len(fc.zwickel(e)) == 4
    k, ref = _vergleich(e, farben=True)
    assert k.farbe is not None and ref.farbe is not None
    assert abs(k.farbe.volume() - float(ref.farbe.volume)) / float(ref.farbe.volume) < 0.005
    e0 = _bin(breite=2, tiefe=1, x=2, y=1, wand=2.0, bodenart=em.BODEN_ZWEIFARBIG)
    f0 = nk.netzkern_koerper(e0, {}, farben=True).farbe.volume()
    z0, z1 = fc.farbschicht_z(e)
    assert f0 - k.farbe.volume() == pytest.approx(flaeche * (z1 - z0), rel=0.1)
    # als Einlage: die Einlagen folgen den gerundeten Fächern, beide Kerne gleich
    e = _bin(breite=2, tiefe=1, x=2, y=1, wand=2.0, radius=5.0, bodenart=em.BODEN_EINLAGE)
    _vergleich(e, farben=True)
    k = nk.netzkern_koerper(e, {}, farben=True, einlagen=True)
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=True, einlagen=True)
    v_netz = sum(x.volume() for x in k.einlagen)
    v_brep = sum(float(x.volume) for x in ref.einlagen)
    assert v_netz > 0 and abs(v_netz - v_brep) / v_brep < 0.005
    e0 = _bin(breite=2, tiefe=1, x=2, y=1, wand=2.0, bodenart=em.BODEN_EINLAGE)
    v0 = sum(x.volume() for x in nk.netzkern_koerper(e0, {}, farben=True, einlagen=True).einlagen)
    assert v0 > v_netz


def test_zwickel_zaehlen_als_wand_fuer_zapfen_und_boden():
    e = _bin(breite=2, tiefe=1, x=2, y=1, radius=5.0, bodenart=em.BODEN_EINLAGE)
    z = fc.zwickel(e)[0]
    in_ecke = np.array([[z.x + z.sx * 0.5, z.y + z.sy * 0.5]])
    im_fach = np.array([[z.x + z.sx * 6.0, z.y + z.sy * 6.0]])
    assert not em._faecher_innen(e, in_ecke)[0] and em._faecher_innen(e, im_fach)[0]
    assert fc.in_zwickeln(fc.zwickel(e), in_ecke)[0] and not fc.in_zwickeln(fc.zwickel(e), im_fach)[0]


def _rechteck_an(z, ab_x: float, ab_y: float, bx: float, by: float) -> np.ndarray:
    """Rechteck bx × by im Fach des Zwickels, die wandnahe Ecke `ab_x`, `ab_y` von der Ecke der Wandflächen."""
    x0, y0 = z.x + z.sx * ab_x, z.y + z.sy * ab_y
    return np.array([[x0, y0], [x0 + z.sx * bx, y0], [x0 + z.sx * bx, y0 + z.sy * by], [x0, y0 + z.sy * by]])


@pytest.mark.parametrize("seite", [5.0, 8.0, 12.0])
def test_buendig_in_der_gerundeten_ecke_ragt_ueber_das_fach(seite):
    """Fable 03.12.2026: bündig in der Ecke (Umrissecken genau auf den Wandflächen) lief die Form unter dem Zwickel
    durch. Ohne Radius liegt sie frei."""
    for radius, grund in ((6.0, fe.RAND), (0.0, None)):
        e = _bin(breite=2, tiefe=1, x=2, y=1, radius=radius)
        f = fe.flaechen(e)[0]
        # Ecke Trennwand/Außenwand vorne rechts im linken Fach
        z = fc.Zwickel(f.id, f.lichte.x1, f.lichte.y0, -1, 1, 6.0)
        p = _rechteck_an(z, 0.0, 0.0, seite, seite)
        assert fe.lage_pruefen(e, p.mean(axis=0), p, rampen=[])[1] == grund, (radius, seite)


@pytest.mark.parametrize("ab, quer, grund", [(2.0, 0.0, fe.RAND), (2.0, 0.002, fe.RAND), (2.0, 0.5, fe.RAND),
                                             (5.0, 0.0, fe.RAND), (7.0, 0.0, None), (6.0, 0.0, None),
                                             (2.0, 1.6, None)])
def test_buendig_an_einer_wand_neben_der_ecke(ab, quer, grund):
    """Bündig an nur einer Wand, `ab` mm von der Ecke: im Bereich des Bogens ragt die Kante in den Zwickel, auch ohne
    dass eine Ecke darin liegt; ab dem Radius (6 mm) und vor dem Bogen (bei 2 mm reicht er 1,53 mm ins Fach) frei."""
    e = _bin(breite=2, tiefe=1, x=2, y=1, radius=6.0)
    f = fe.flaechen(e)[0]
    z = f.zwickel[0]
    p = _rechteck_an(z, quer, ab, 8.0, 8.0)
    assert fe.lage_pruefen(e, p.mean(axis=0), p, rampen=[])[1] == grund


def test_streifen_an_der_wand_quer_durch_den_zwickel():
    """Dieselbe Prüfung gilt für Texte und Codes (`lage_pruefen` mit ihrem Umriss): Kante entlang der Wand quer durch
    den Zwickel, keine Ecke im Bogen."""
    e = _bin(breite=2, tiefe=1, x=2, y=1, radius=6.0)
    z = fe.flaechen(e)[0].zwickel[0]
    lang = _rechteck_an(z, 0.0, 1.0, 20.0, 3.0)        # flacher Streifen an der Wand, über den Zwickel hinweg
    assert fe.im_zwickel(lang, [z])
    assert not fe.im_zwickel(_rechteck_an(z, 6.0, 6.0, 5.0, 5.0), [z])


def test_form_in_gerundeter_ecke_ragt_ueber_das_fach():
    e = _bin(breite=2, tiefe=1, x=2, y=1, radius=6.0)
    flaechen = fe.flaechen(e)
    f = flaechen[0]
    assert f.zwickel
    z = f.zwickel[0]
    # kleines Quadrat genau in der Ecke an den Wandflächen: liegt im Rechteck, aber im Zwickel
    s = 1.0
    ecke = np.array([[z.x, z.y], [z.x + z.sx * s, z.y], [z.x + z.sx * s, z.y + z.sy * s], [z.x, z.y + z.sy * s]])
    mitte = ecke.mean(axis=0)
    assert fe.lage_pruefen(e, mitte, ecke, rampen=[])[1] == fe.RAND
    # dasselbe Quadrat weiter im Fach liegt frei; erhöhend darf es an die Wand
    weiter = ecke + np.array([z.sx * 6.0, z.sy * 6.0])
    assert fe.lage_pruefen(e, weiter.mean(axis=0), weiter, rampen=[]) == (f.id, None)
    assert fe.lage_pruefen(e, mitte, ecke, erhoehend=True, rampen=[]) == (f.id, None)


# Datei

def test_datei_rundlauf_und_alte_datei():
    e = _bin(wand=2.2, radius=3.5)
    d = e.nach_json()
    assert d["faecher"][fc.TRENNWAND_SCHLUESSEL] == 2.2 and d["faecher"][fc.WANDRADIUS_SCHLUESSEL] == 3.5
    neu = em.Einsatz.aus_json(json.loads(json.dumps(d)))
    assert neu.faecher == e.faecher and (fc.wanddicke(neu.faecher), fc.wandradius(neu.faecher)) == (2.2, 3.5)
    assert bdienst.stand_schluessel(neu, {}) == bdienst.stand_schluessel(e, {})
    assert bdienst.stand_schluessel(e, {}) != bdienst.stand_schluessel(_bin(), {})
    # ältere Datei ohne die Werte
    alt = _basis_bin("b32_lippe").nach_json()
    geladen = em.Einsatz.aus_json(alt)
    assert (fc.wanddicke(geladen.faecher), fc.wandradius(geladen.faecher)) == (1.2, 0.0)
    assert geladen.nach_json() == alt


# Einsatz-Vorgaben

def test_vorgaben_nur_vom_bin_mit_faechern():
    em.einsatz_vorgaben_setzen({})
    voll = em.Einsatz()
    assert "trennwand_mm" not in em.einsatz_vorgaben_aus(voll)
    e = _bin(wand=2.0, radius=4.0)
    d = em.einsatz_vorgaben_aus(e)
    assert d["trennwand_mm"] == 2.0 and d["trennwand_radius_mm"] == 4.0
    em.einsatz_vorgaben_setzen(d)
    stand = em.einsatz_vorgaben_stand()
    assert stand["trennwand_mm"] == 2.0 and stand["trennwand_radius_mm"] == 4.0
    assert em.einsatz_vorgaben_pruefen({"trennwand_mm": 9.0, "trennwand_radius_mm": -1})["trennwand_mm"] == 3.0
    em.einsatz_vorgaben_setzen({})


# Oberfläche

from PySide6.QtWidgets import QApplication  # noqa: E402

from werkzeugkontur import pipeline  # noqa: E402
from werkzeugkontur.bibliothek import Bibliothek  # noqa: E402
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster  # noqa: E402
from werkzeugkontur.gui_einsatz import StandardBinDialog, standardbin_text  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: pytest.fail(f"Rückfrage unerwartet: {_text}")
    app.processEvents()
    yield f
    f.close()


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


def _speichern(widget, name: str) -> None:
    if PRUEFBILDER is not None and PRUEFBILDER.is_dir():
        widget.grab().save(str(PRUEFBILDER / name))


def _bild_3d(e, name: str) -> None:
    if PRUEFBILDER is None or not PRUEFBILDER.is_dir():
        return
    from werkzeugkontur.gui_vorschau3d import NetzAnsicht
    from werkzeugkontur.hilfe_bilder import netz_bild
    v = nk.vorschau_netz_manifold(e, {})
    n = NetzAnsicht()
    n.resize(900, 640)
    n.netz_setzen(v.netz, e.name or "Bin", em.schale(e, []).oberkante_mm)
    netz_bild(n, 900, 640).save(str(PRUEFBILDER / name))
    n.deleteLater()


def test_dialog_felder_text_und_werte(app):
    d = StandardBinDialog(None, {"breite": 3, "tiefe": 2, "faecher_x": 3, "faecher_y": 2})
    try:
        d.show()
        QApplication.processEvents()
        assert d.feld_wandstaerke.value() == pytest.approx(1.2) and d.feld_wandradius.value() == 0.0
        assert d.feld_wandstaerke.minimum() == pytest.approx(0.8) and d.feld_wandstaerke.maximum() == pytest.approx(3.0)
        assert d.feld_wandstaerke.singleStep() == pytest.approx(0.1) and d.feld_wandradius.maximum() == 10.0
        vorher = d.label_ergebnis.text()
        d.feld_wandstaerke.setValue(2.0)
        d.feld_wandradius.setValue(3.0)
        w = d.werte()
        assert (w["trennwand_mm"], w["trennwand_radius_mm"]) == (2.0, 3.0) and d.label_ergebnis.text() != vorher
        d.art_setzen("voll")
        assert not d.feld_wandstaerke.isEnabled() and not d.feld_wandradius.isEnabled()
        d.art_setzen("faecher")
        _speichern(d, "b140a_dialog_standardbin.png")
        # schmale Fächer: begrenzt, mit Hinweis, OK bleibt frei
        text, ok = standardbin_text({**w, "breite": 1, "tiefe": 1, "faecher_x": 5, "trennwand_radius_mm": 10.0})
        assert ok and "passt in" in text
        # der Hinweis kommt im offenen Dialog dazu: die Felder überlappen nicht
        from fensterpruefung import ueberlappungen
        d.feld_breite.setValue(1)
        d.feld_tiefe.setValue(1)
        d.feld_faecher_x.setValue(5)
        d.feld_wandradius.setValue(10.0)
        QApplication.processEvents()
        assert "passt in" in d.label_ergebnis.text()
        assert [b for b in ueberlappungen(d) if "zu niedrig" not in b] == []
        _speichern(d, "b140a_dialog_standardbin_begrenzt.png")
        hoch = d.height()
        d.feld_wandradius.setValue(0.0)                  # Hinweis weg: der Dialog schrumpft wieder
        QApplication.processEvents()
        assert "passt in" not in d.label_ergebnis.text() and d.height() < hoch
    finally:
        d.close()


def test_standardbin_und_gleich_teilen_mit_werten(fenster):
    a = fenster.einsatz_ansicht
    a.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 4, "faecher_x": 3, "faecher_y": 2, "trennwand_mm": 2.0,
                       "trennwand_radius_mm": 3.0}, fragen=False)
    plan = a.einsatz.faecher
    assert (fc.wanddicke(plan), fc.wandradius(plan)) == (2.0, 3.0)
    # „Gleich teilen …“: der Dialog beginnt mit den Werten des Bins und übernimmt neue
    gesehen = []

    def abfrage(vorgabe, nur):
        gesehen.append((vorgabe["trennwand_mm"], vorgabe["trennwand_radius_mm"], nur))
        return {**vorgabe, "faecher_x": 2, "faecher_y": 2, "trennwand_mm": 1.6, "trennwand_radius_mm": 1.0}
    a.standardbin_abfrage = abfrage
    assert a.faecher_gleich_teilen()
    assert gesehen == [(2.0, 3.0, True)]
    plan = a.einsatz.faecher
    assert fc.gleich_geteilt(plan) == (2, 2) and (fc.wanddicke(plan), fc.wandradius(plan)) == (1.6, 1.0)
    # gleiche Teilung, nur Stärke neu (Fable 03.12.2026): die Scoops bleiben, keine Rückfrage
    f1 = a.einsatz.faecher.felder()[0].id
    assert a.scoop_setzen("vorne", fach=f1)
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, "faecher_x": 2, "faecher_y": 2, "trennwand_mm": 2.2}
    assert a.faecher_gleich_teilen()
    plan = a.einsatz.faecher
    assert fc.wanddicke(plan) == 2.2 and fc.gleich_geteilt(plan) == (2, 2) and fc.scoop(plan, f1) is not None
    # andere Teilung: die Scoops fallen weg, mit Rückfrage
    fragen = []
    a.rueckfrage = lambda _t, text: fragen.append(text) or True
    # ohne Dialog bleiben die Werte
    assert a.faecher_gleich_teilen(3, 1)
    assert len(fragen) == 1 and not fc.hat_scoops(a.einsatz.faecher)
    assert fc.wanddicke(a.einsatz.faecher) == 2.2
    assert a.faecher_gleich_teilen(2, 1)
    assert (fc.wanddicke(a.einsatz.faecher), fc.wandradius(a.einsatz.faecher)) == (2.2, 1.0)


def test_gruppe_faecher_felder_verlauf_und_draufsicht(fenster):
    a = fenster.einsatz_ansicht
    a.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 4, "faecher_x": 3, "faecher_y": 2}, fragen=False)
    QApplication.processEvents()
    v = a.draufsicht
    assert a.feld_wandstaerke.value() == pytest.approx(1.2) and a.feld_wandradius.value() == 0.0
    assert v.zwickel_item is None
    breite = next(iter(v.wand_items.values())).rechteck
    assert min(breite.width(), breite.height()) == pytest.approx(1.2)
    _speichern(v.viewport(), "b140a_draufsicht_1_2_r0.png")
    n = len(_schritte(a))
    a.feld_wandstaerke.setValue(0.8)
    a.feld_wandstaerke.setValue(0.9)
    a.feld_wandstaerke.setValue(0.8)                 # Pfeilschritte: ein Schritt im Verlauf
    assert fc.wanddicke(a.einsatz.faecher) == 0.8 and fc.gleich_geteilt(a.einsatz.faecher) == (3, 2)
    assert len(_schritte(a)) == n + 1 and _schritte(a)[-1] == "Trennwände ändern"
    r = next(iter(v.wand_items.values())).rechteck
    assert min(r.width(), r.height()) == pytest.approx(0.8)
    QApplication.processEvents()
    _speichern(v.viewport(), "b140a_draufsicht_0_8_r0.png")
    _bild_3d(a.einsatz, "b140a_3d_0_8_r0.png")
    a.rueckgaengig()
    assert fc.wanddicke(a.einsatz.faecher) == pytest.approx(1.2) and a.feld_wandstaerke.value() == pytest.approx(1.2)
    a.wiederholen()
    assert fc.wanddicke(a.einsatz.faecher) == 0.8
    # 2,0 mm mit Radius 3: Zwickel in der Draufsicht
    a.feld_wandstaerke.setValue(2.0)
    a.feld_wandradius.setValue(3.0)
    plan = a.einsatz.faecher
    assert (fc.wanddicke(plan), fc.wandradius(plan)) == (2.0, 3.0)
    assert v.zwickel_item is not None and not v.zwickel_item.path().isEmpty()
    assert "Radius 3" in a.letzte_meldung or "3 mm" in a.letzte_meldung
    QApplication.processEvents()
    _speichern(v.viewport(), "b140a_draufsicht_2_0_r3.png")
    _bild_3d(a.einsatz, "b140a_3d_2_0_r3.png")
    g = a.gruppen["faecher"]
    _speichern(g, "b140a_gruppe_faecher.png")
    # Radius zu groß für schmale Fächer: gelber Hinweis in der Gruppe
    assert a.faecher_gleich_teilen(10, 2)
    a.feld_wandradius.setValue(10.0)
    assert any(b.art == "wandradius_begrenzt" for b in a.befunde)
    assert a.label_wandradius_hinweis.isVisibleTo(a.faecher_panel) and "passt in" in a.label_wandradius_hinweis.text()
    _speichern(g, "b140a_gruppe_faecher_begrenzt.png")
    # als Standard: die Vorgaben bekommen beide Werte, ein neuer Standard-Bin beginnt damit
    em.einsatz_vorgaben_setzen(em.einsatz_vorgaben_aus(a.einsatz, {}, em.EINSATZ_VORGABE_FELDER_FAECHER))
    try:
        a._standardbin_gewaehlt = False
        start = a._standardbin_start()
        assert (start["trennwand_mm"], start["trennwand_radius_mm"]) == (2.0, 10.0)
    finally:
        em.einsatz_vorgaben_setzen({})


def test_vorgaben_dialog_zeile_trennwaende(app):
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    em.einsatz_vorgaben_setzen({})
    e = _bin(wand=2.0, radius=4.0)
    d = VorgabenDialog(None, e)
    try:
        k = d.kaestchen["trennwand"]
        assert k.isEnabled() and k.isChecked() and d.wert_labels["trennwand"][0].text() == "2,0 mm, Radius 4,0 mm"
        assert d.bisher_labels["trennwand"].text() == "bisher 1,2 mm, Radius 0,0 mm"
        assert {"trennwand_mm", "trennwand_radius_mm"} <= set(d.felder())
    finally:
        d.deleteLater()
