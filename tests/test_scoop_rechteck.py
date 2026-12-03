# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 140 Spur B: Scoop an Rechteck-Formen (`form_scoop`). Viertelkreis-Rampe von einer Seite des Rechtecks zu
seinem Boden, im Taschen-Bin (frei und an einer Tasche) und im Bin mit Fächern, gerade und gedreht.

Modell (Form.scoop, Datei, alte Dateien, Grenzen, erhöhend, gespiegelt), Geometrie in Netzkern und B-Rep (gleiches
Volumen, Rampe an der richtigen Seite, Fase ringsum auch bei Radius gleich Tiefe), Farbschicht und Einlage ohne Rampe,
Elemente auf der Rampe rot, Fach-Scoops unverändert, Bedienung im Designer (Seite „Auswahl · Form“, Rechtsklick,
Verlauf, Draufsicht) und die Prüfbilder."""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import form_scoop as fs
from werkzeugkontur import gridfinity as g
from werkzeugkontur import kantenfase as kf
from werkzeugkontur import netzkern as nk
from werkzeugkontur import netzvergleich as nv
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _klotz() -> dict:
    p = [(0.0, 0.0), (30.0, 0.0), (30.0, 14.0), (0.0, 14.0)]
    return {"klotz": Eintrag("Klotz", Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)]), hoehe_mm=10.0,
                             kennung="klotz")}


def _taschenbin(radius=10.0, wand="vorne", drehung=0.0, tiefe=15.0, fase=0.0, eck=0.0, **mehr) -> em.Einsatz:
    """Taschen-Bin 2 × 2 mit einem freien Rechteck 40 × 25 × `tiefe` mm in der Mitte."""
    e = em.Einsatz(breite=2, tiefe=2, hoehe=4, groesse_automatisch=False, fase_mm=fase, **mehr)
    e.formen.append(em.Form(em.FORM_RECHTECK, 0.0, 0.0, 40.0, 25.0, drehung, eck, tiefe_mm=tiefe,
                            scoop=None if radius is None else fc.Scoop(wand, radius)))
    return e


def _faecherbin(radius=10.0, wand="vorne", drehung=0.0, tiefe=6.0) -> em.Einsatz:
    """Bin 2 × 2 mit zwei Fächern und 8 mm Boden, im linken Fach ein Rechteck 24 × 30 × `tiefe` mm."""
    e = em.Einsatz(breite=2, tiefe=2, hoehe=6, lippe=False, boden_mm=8.0)
    e.bodenart = em.BODEN_AUS
    em.faecher_gleich(e, 2, 1)
    links = fc.innenraum(e).x0 + fc.innenraum(e).breite / 4
    e.formen.append(em.Form(em.FORM_RECHTECK, links, 0.0, 24.0, 30.0, drehung, tiefe_mm=tiefe,
                            scoop=None if radius is None else fc.Scoop(wand, radius)))
    return e


def _vergleich(e, eintraege=None, farben=False, rel=0.002):
    eintraege = eintraege or {}
    k = nk.netzkern_koerper(e, eintraege, farben=farben)
    assert not k.warnungen, k.warnungen
    assert k.teil.status() == m3.Error.NoError and len(k.teil.decompose()) == 1
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, eintraege, UNBEGRENZT, bin_gemerkt=True, farben=farben)
        assert not ref.warnungen, ref.warnungen
        assert ref.teil.is_valid and len(ref.teil.solids()) == 1
        v_brep = float(ref.teil.volume)
        brep = nv.brep_manifold(ref.teil, 0.02)
    assert abs(k.teil.volume() - v_brep) / v_brep < rel
    h = nv.hausdorff(k.teil, brep, k.schale.oberkante_mm, em.fase_groesste(e), anzahl=20000, kante_mm=1.0)
    for richtung, werte in h.items():
        assert werte["p999"] < 0.05, (richtung, werte)
    return k, ref


def _rampe(r: float, laenge: float) -> float:
    return r * r * (1 - math.pi / 4) * laenge


def _stab(x: float, y: float, z0: float, z1: float, d: float = 0.2) -> m3.Manifold:
    return m3.Manifold.cube((d, d, z1 - z0)).translate((x - d / 2, y - d / 2, z0))


def _material_oben(k: m3.Manifold, x: float, y: float, z0: float, z1: float) -> float:
    """Höchste Stelle des Materials in einem dünnen Stab bei (x, y)."""
    s = k ^ _stab(x, y, z0, z1, 0.02)
    return s.bounding_box()[5] if s.volume() > 1e-9 else -math.inf


# Modell

def test_datei_alte_datei_und_unlesbares():
    e = _taschenbin(radius=None)
    alt = e.nach_json()
    assert "scoop" not in str(alt)                                   # ohne Scoop schreibt die Form nichts dazu
    assert em.Einsatz.aus_json(alt).nach_json() == alt
    e.formen[0].scoop = fc.Scoop("links", 7.5)
    d = e.nach_json()
    assert d["formen"][0]["scoop"] == {"wand": "links", "radius_mm": 7.5}
    wieder = em.Einsatz.aus_json(d)
    assert wieder.formen[0].scoop == fc.Scoop("links", 7.5) and wieder.nach_json() == d
    roh = dict(d["formen"][0])
    roh["scoop"] = {"wand": "oben"}
    assert em.Form.aus_json(roh).scoop is None
    roh["scoop"] = {"wand": "hinten", "radius_mm": "viel"}
    assert em.Form.aus_json(roh).scoop == fc.Scoop("hinten", fc.SCOOP_STANDARD_MM)
    roh["scoop"] = {"wand": "hinten", "radius_mm": 1.0}
    assert em.Form.aus_json(roh).scoop.radius_mm == fc.SCOOP_MIN_MM
    assert e.formen[0].kopie().scoop == e.formen[0].scoop        # Kopie trägt ihn mit


def test_lage_gerade_und_gedreht():
    (f,) = em.formen_aufloesen(_taschenbin(10.0, "vorne"), [])
    x = fs.lage(f)
    assert x.wirksam and x.radius_mm == 10.0 and x.grund is None
    p = x.flaeche
    assert p[:, 1].min() == pytest.approx(-12.5) and p[:, 1].max() == pytest.approx(-2.5)
    assert p[:, 0].min() == pytest.approx(-20.0) and p[:, 0].max() == pytest.approx(20.0)
    (f,) = em.formen_aufloesen(_taschenbin(10.0, "vorne", drehung=30.0), [])
    x = fs.lage(f)
    # die Wand ist die ohne Drehung vordere Seite: ihre Mitte liegt bei (0, -12,5) um 30° gedreht
    mitte = x.nach_bin([(0.0, -12.5)])[0]
    assert mitte == pytest.approx((12.5 * math.sin(math.radians(30)), -12.5 * math.cos(math.radians(30))))
    # Rampe von oben liegt im Umriss des Rechtecks
    assert x.anteil(f.umriss()) == pytest.approx(40.0 * 10.0, rel=1e-3)
    # 90° gedreht: „vorne“ liegt rechts im Bin wie „rechts“ ungedreht bei vertauschten Maßen
    (g90,) = em.formen_aufloesen(_taschenbin(8.0, "vorne", drehung=90.0), [])
    q = fs.lage(g90).flaeche
    assert q[:, 0].max() == pytest.approx(12.5) and q[:, 0].min() == pytest.approx(4.5)


def test_grenzen_tiefe_weite_entfallen():
    (f,) = em.formen_aufloesen(_taschenbin(20.0, "links", tiefe=15.0), [])
    x = fs.lage(f)
    assert x.radius_mm == 15.0 and x.grund == fs.GRUND_TIEFE
    (f,) = em.formen_aufloesen(_taschenbin(20.0, "vorne", tiefe=15.0), [])
    x = fs.lage(f)
    assert x.radius_mm == 12.5 and x.grund == fs.GRUND_WEITE
    (f,) = em.formen_aufloesen(_taschenbin(10.0, "vorne", tiefe=2.5), [])
    x = fs.lage(f)
    assert not x.wirksam and x.radius_mm == 0.0 and fs.rampen(em.Einsatz(), [f]) == []
    e = _taschenbin(20.0, "vorne")
    texte = [b.text for b in em.pruefen(e, {}) if b.art == "scoop_begrenzt"]
    assert texte == ["Scoop vorne an Freies Rechteck: Radius 20 mm auf 12,5 mm begrenzt, mehr als die halbe Weite "
                     "der Form."]
    e = _taschenbin(10.0, "vorne", tiefe=2.5)
    (b,) = [b for b in em.pruefen(e, {}) if b.art == "scoop_begrenzt"]
    assert "entfällt" in b.text and b.form_id == e.formen[0].id


def test_erhoehend_und_andere_formen_ohne_scoop():
    bib = _klotz()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    form, _p = em.form_anlegen(e, bib, em.FORM_RECHTECK, (0.0, 0.0), 10.0, 8.0, erhoehend=True, tiefe_mm=2.0)
    form.scoop = fc.Scoop("vorne", 5.0)
    (f,) = em.formen_aufloesen(e, em.taschen(e, bib)[0])
    assert fs.sperrgrund(f) == "erhoehend" and fs.lage(f) is None
    (b,) = [b for b in em.pruefen(e, bib) if b.art == "scoop_begrenzt"]
    assert b.form_id == form.id and "erhöhend" in b.text
    form.erhoehend = False                                           # zurück auf vertieft: der Scoop ist wieder da
    (f,) = em.formen_aufloesen(e, em.taschen(e, bib)[0])
    assert fs.lage(f) is not None
    kreis = em.Form(em.FORM_KREIS, 0.0, 0.0, 10.0, scoop=fc.Scoop("vorne", 5.0))
    assert fs.sperrgrund(kreis) == "art"


def test_gespiegelte_tasche_tauscht_links_und_rechts():
    bib = _klotz()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    form, _p = em.form_anlegen(e, bib, em.FORM_RECHTECK, (5.0, 0.0), 12.0, 10.0, tiefe_mm=3.0)
    form.scoop = fc.Scoop("rechts", 4.0)
    (f,) = em.formen_aufloesen(e, em.taschen(e, bib)[0])
    rechts = fs.lage(f).flaeche[:, 0].mean()
    assert fs.lage(f).wand == "rechts" and rechts > f.mitte[0]
    e.werkzeuge[0].gespiegelt = True
    (f,) = em.formen_aufloesen(e, em.taschen(e, bib)[0])
    x = fs.lage(f)
    assert f.gespiegelt and x.wand == "links" and x.flaeche[:, 0].mean() < f.mitte[0]


# Geometrie

def test_fach_scoops_unveraendert():
    """Der Füllkörper der Fach-Scoops ist nach dem Umbau auf den allgemeinen Kern derselbe (Werte vor Block 140)."""
    for lippe in (True, False):
        e = em.Einsatz(breite=2, tiefe=2, hoehe=4, lippe=lippe)
        e.bodenart = em.BODEN_AUS
        em.faecher_gleich(e, 2, 2)
        for i, w in zip([f.id for f in e.faecher.felder()], ("vorne", "rechts", "hinten", "links")):
            fc.scoop_setzen(e.faecher, i, w, 12.0)
        b, m = ez.scoop_koerper(e), nk.scoop_koerper(e)
        assert float(b.volume) == pytest.approx(5910.6373, abs=1e-3)
        assert m.volume() == pytest.approx(5929.484, abs=1e-3)
        bb = b.bounding_box()
        assert [bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z] == pytest.approx(
            [-40.56, -40.56, 6.74, 40.56, 40.56, 18.75], abs=1e-3)
        assert list(m.bounding_box()) == pytest.approx([-40.56, -40.56, 6.74, 40.56, 40.56, 18.75], abs=1e-3)


@pytest.mark.parametrize("drehung", [0.0, 30.0])
def test_taschenbin_frei_netz_wie_brep_und_rampe_an_der_wand(drehung):
    e = _taschenbin(10.0, "vorne", drehung)
    k, ref = _vergleich(e)
    ohne_k, ohne_ref = _vergleich(_taschenbin(None, drehung=drehung))
    soll = _rampe(10.0, 40.0)
    assert k.teil.volume() - ohne_k.teil.volume() == pytest.approx(soll, rel=0.01)
    assert float(ref.teil.volume) - float(ohne_ref.teil.volume) == pytest.approx(soll, rel=0.005)
    # Rampe an der richtigen Seite, in beiden Kernen: nahe der Wand fast bis Radius, weiter innen flach
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f)
    oben = k.schale.oberkante_mm
    boden = oben - 15.0
    with g.GEOMETRIE_SPERRE:
        brep = nv.brep_manifold(ref.teil, 0.02)
    for a, soll_z in ((1.0, boden + 10.0 - math.sqrt(100 - 81)), (5.0, boden + 10.0 - math.sqrt(100 - 25)),
                      (12.0, boden)):
        px, py = x.nach_bin([(0.0, -12.5 + a)])[0]
        for teil in (k.teil, brep):
            assert _material_oben(teil, px, py, boden - 1.0, boden + 11.0) == pytest.approx(soll_z, abs=0.15)
    # gegenüber (hinten) kein Scoop
    px, py = x.nach_bin([(0.0, 12.5 - 1.0)])[0]
    assert _material_oben(k.teil, px, py, boden - 1.0, boden + 11.0) == pytest.approx(boden, abs=0.05)


def test_taschenbin_an_tasche_und_mit_eckenradius():
    bib = _klotz()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    form, p = em.form_anlegen(e, bib, em.FORM_RECHTECK, (0.0, -5.0), 20.0, 12.0, tiefe_mm=3.0, eckenradius_mm=2.0)
    assert p is not None                                             # hängt an der Tasche
    form.scoop = fc.Scoop("vorne", 10.0)
    (f,) = em.formen_aufloesen(e, em.taschen(e, bib)[0])
    x = fs.lage(f)
    # begrenzt auf die Stufe unter dem Taschenboden (3 mm), nicht auf die Tiefe ab Oberkante
    assert x.wirksam and x.radius_mm == pytest.approx(3.0) and x.grund == fs.GRUND_STUFE
    assert any(b.art == "scoop_begrenzt" and b.form_id == form.id and "Stufe unter dem Taschenboden" in b.text
               for b in em.pruefen(e, bib))
    k, _ref = _vergleich(e, bib)
    ohne = em.Einsatz.aus_json(e.nach_json())
    ohne.werkzeuge[0].formen[0].scoop = None
    assert k.teil.volume() > nk.netzkern_koerper(ohne, bib, farben=False).teil.volume() + 0.8 * _rampe(3.0, 20.0)


def test_faecherbin_netz_wie_brep_gerade_und_gedreht():
    e = _faecherbin(10.0, "vorne")
    (f,) = em.formen_aufloesen(e, [])
    assert f.gebaut
    x = fs.lage(f)
    assert x.wirksam and x.radius_mm == pytest.approx(min(10.0, f.stufe_fach_mm))
    k, _ = _vergleich(e)
    ohne = nk.netzkern_koerper(_faecherbin(None), {}, farben=False).teil.volume()
    assert k.teil.volume() - ohne == pytest.approx(_rampe(x.radius_mm, 24.0), rel=0.02)
    _vergleich(_faecherbin(10.0, "links", drehung=30.0))


@pytest.mark.parametrize("fase", [0.5, 1.0])
def test_radius_gleich_tiefe_mit_fase_gueltig_und_fase_ringsum(fase):
    e = _taschenbin(15.0, "links", tiefe=15.0, fase=fase)
    (f,) = em.formen_aufloesen(e, [])
    assert fs.lage(f).hoehe_mm == 15.0                               # ohne Fase bis zum Radius
    x = fs.lage(f, fs.fase_fuer(e, f))
    assert x.radius_mm == 15.0 and x.hoehe_mm == pytest.approx(15.0 - fase - fs.FASE_ABSTAND_MM)
    assert fs.FASE_ABSTAND_MM >= kf.FASE_UEBERSTAND_MM + 0.05 + 0.04
    k, ref = _vergleich(e)                                           # gültig, ein Körper, keine Fasen-Warnung
    oben = k.schale.oberkante_mm
    # an der Scoop-Wand (links, x = -20) ist die Kante gefast wie gegenüber (rechts, x = 20)
    for xw, aussen in ((-20.0, -1.0), (20.0, 1.0)):
        z = _material_oben(k.teil, xw + aussen * fase / 2, 0.0, oben - 3.0, oben + 1.0)
        assert z == pytest.approx(oben - fase / 2, abs=0.08)


def test_farbiger_boden_endet_vor_der_rampe_mitgedruckt():
    e = _taschenbin(10.0, "vorne")
    e.bodenart = em.BODEN_ZWEIFARBIG
    e.formen[0].farbiger_boden = True
    k = nk.netzkern_koerper(e, {}, farben=None)
    assert k.farbe is not None and not k.warnungen
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f)
    oben = k.schale.oberkante_mm
    boden = oben - 15.0
    rampe = nk._prisma(nk._polygon_cs(x.flaeche), boden - 2.0, oben)
    assert (k.farbe ^ rampe).volume() < 1e-6                        # keine Farbe unter oder auf der Rampe
    px, py = x.nach_bin([(0.0, 5.0)])[0]                            # im übrigen Boden schon
    assert (k.farbe ^ _stab(px, py, boden - 2.0, boden + 0.1)).volume() > 0
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=None)
    assert not b.warnungen
    assert float(b.farbe.volume) == pytest.approx(k.farbe.volume(), rel=5e-3)
    assert float(b.grund.volume) == pytest.approx(k.grund.volume(), rel=5e-3)


def test_farbiger_boden_als_einlage_ohne_rampe():
    e = _taschenbin(10.0, "vorne", drehung=30.0)
    e.bodenart = em.BODEN_EINLAGE
    e.formen[0].farbiger_boden = True
    n = nk.netzkern_koerper(e, {}, farben=False, einlagen=True)
    assert not n.warnungen and n.einlagen
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f)
    oben = n.schale.oberkante_mm
    rampe = nk._prisma(nk._polygon_cs(x.flaeche), oben - 20.0, oben)
    for einlage in n.einlagen:
        assert (einlage ^ rampe).volume() < 1e-6
    b = ez.einsatz_koerper(e, {}, UNBEGRENZT, farben=False, einlagen=True)
    assert not b.warnungen
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=5e-3)
    assert sorted(v.volume for v in b.einlagen) == pytest.approx(sorted(v.volume() for v in n.einlagen), rel=5e-3)


def test_farbiger_boden_im_fach_ohne_rampe():
    e = _faecherbin(10.0, "vorne")
    e.bodenart = em.BODEN_ZWEIFARBIG
    e.formen[0].farbiger_boden = True
    k = nk.netzkern_koerper(e, {}, farben=None)
    assert k.farbe is not None and not k.warnungen
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f)
    rampe = nk._prisma(nk._polygon_cs(x.flaeche), 0.0, 100.0)
    assert (k.farbe ^ rampe).volume() < 1e-6
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=None)
    assert not b.warnungen
    assert float(b.farbe.volume) == pytest.approx(k.farbe.volume(), rel=5e-3)


# Elemente auf der Rampe

def _rot(e, eintraege=None):
    return [b for b in em.pruefen(e, eintraege or {}) if b.art == "scoop"]


def test_text_und_form_auf_der_rampe_rot_im_taschenbin():
    e = _taschenbin(10.0, "vorne")
    em.text_anlegen(e, {}, (0.0, -9.0), "AB", hoehe_mm=4.0)          # auf der Rampe
    em.form_anlegen(e, {}, em.FORM_KREIS, (12.0, -10.0), 4.0)        # auf der Rampe
    em.form_anlegen(e, {}, em.FORM_KREIS, (12.0, 6.0), 4.0)          # im Rechteck, aber nicht auf der Rampe
    rote = _rot(e)
    assert {b.beschriftung_id for b in rote if b.beschriftung_id} == {e.beschriftungen[0].id}
    assert {b.form_id for b in rote if b.form_id} == {e.formen[1].id}
    assert all("liegt auf einem Scoop" in b.text for b in rote)
    (x,) = em.beschriftungen_aufloesen(e, [])
    assert x.ebene_mm is None and x.grund == "fach_scoop"
    stufen = em.stufen(e, [])
    assert e.formen[1].id not in {s.id for s in stufen} and e.formen[2].id in {s.id for s in stufen}
    e.formen[0].scoop = None                                          # ohne Scoop nichts mehr rot
    assert _rot(e) == []


def test_text_und_form_auf_der_rampe_rot_im_fach():
    e = _faecherbin(10.0, "vorne")
    r = e.formen[0]
    em.text_anlegen(e, {}, (r.x_mm, -12.0), "AB", hoehe_mm=4.0)
    em.form_anlegen(e, {}, em.FORM_KREIS, (r.x_mm + 6.0, -12.0), 3.0, erhoehend=True, tiefe_mm=2.0)
    rote = _rot(e)
    assert {b.beschriftung_id for b in rote if b.beschriftung_id} == {e.beschriftungen[0].id}
    assert {b.form_id for b in rote if b.form_id} == {e.formen[1].id}
    assert [f.id for f in em.fach_formen_gebaut(e, [])] == [r.id]    # das Rechteck selbst wird gebaut


def test_zapfen_auf_der_rampe_entfaellt():
    e = _taschenbin(10.0, "vorne")
    e.bodenart = em.BODEN_EINLAGE
    e.formen[0].farbiger_boden = True
    z = em.zapfen_pruefen(e, [(0.0, -8.0), (0.0, 6.0)], [])
    assert z[0].grund == "scoop" and z[1].grund != "scoop"


# Designer

from pathlib import Path  # noqa: E402

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen, QPolygonF  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from werkzeugkontur import pipeline  # noqa: E402
from werkzeugkontur.bibliothek import Bibliothek  # noqa: E402
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster  # noqa: E402

BILDER = Path(os.environ["PRUEFBILDER"]) if os.environ.get("PRUEFBILDER") else None   # Prüfbilder nur auf Wunsch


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
    a.scoop_radius_abfrage = lambda *_a: pytest.fail("Radius-Dialog unerwartet")
    app.processEvents()
    yield f
    f.close()


def _mit_rechteck(a, drehung=0.0, scoop=None, faecher=False) -> str:
    """Neuer Einsatz mit einem Rechteck 40 × 25 × 15 mm (Taschen-Bin) bzw. 24 × 30 × 6 mm im linken Fach."""
    if faecher:
        a.standardbin_neu({"breite": 2, "tiefe": 2, "hoehe": 6, "faecher_x": 2, "faecher_y": 1}, fragen=False)
        a._aendern("Boden", lambda e: setattr(e, "boden_mm", 8.0))
        r = fc.innenraum(a.einsatz)
        form = em.Form(em.FORM_RECHTECK, r.x0 + r.breite / 4, 0.0, 24.0, 30.0, drehung, tiefe_mm=6.0, scoop=scoop)
    else:
        assert a.neu(fragen=False)
        a._aendern("Größe", lambda e: (setattr(e, "groesse_automatisch", False), setattr(e, "breite", 2),
                                       setattr(e, "tiefe", 2), setattr(e, "hoehe", 4)))
        form = em.Form(em.FORM_RECHTECK, 0.0, 0.0, 40.0, 25.0, drehung, tiefe_mm=15.0, scoop=scoop)
    a._aendern("Form", lambda e: e.formen.append(form))
    QApplication.processEvents()
    return form.id


def _form(a, id):
    return em.form_suchen(a.einsatz, id)[0]


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


def _viewport(a, item, punkt):
    return a.draufsicht.mapFromScene(item.mapToScene(punkt))


def _klick(v, punkt):
    for art, gedrueckt in ((QEvent.MouseButtonPress, Qt.LeftButton), (QEvent.MouseButtonRelease, Qt.NoButton)):
        e = QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)), Qt.LeftButton, gedrueckt,
                        Qt.NoModifier)
        QApplication.sendEvent(v.viewport(), e)
    QApplication.processEvents()


def _rechtsklick(v, punkt):
    punkt = QPointF(punkt).toPoint()
    QTest.mousePress(v.viewport(), Qt.RightButton, Qt.NoModifier, punkt)
    QTest.mouseRelease(v.viewport(), Qt.RightButton, Qt.NoModifier, punkt)
    QApplication.processEvents()


def test_seite_form_wand_radius_verlauf_und_draufsicht(fenster):
    a = fenster.einsatz_ansicht
    id = _mit_rechteck(a)
    a.form_waehlen(id)
    a._reiter_zeigen(1)
    k, feld = a.auswahl_form_scoop, a.feld_form_scoop_radius
    assert k.isEnabled() and not feld.isEnabled() and k.currentData() is None
    assert k.toolTip() == "Rampe an dieser Seite des Rechtecks; sie dreht mit dem Rechteck"
    k.setCurrentIndex(k.findData("vorne"))                           # kein Dialog, Standard 10 mm
    assert _form(a, id).scoop == fc.Scoop("vorne", 10.0) and feld.isEnabled() and _schritte(a)[-1] == "Scoop ändern"
    n = len(_schritte(a))
    feld.setValue(6.0)
    feld.setValue(6.5)                                               # ein Schritt im Verlauf
    assert _form(a, id).scoop == fc.Scoop("vorne", 6.5) and len(_schritte(a)) == n + 1
    a.rueckgaengig()
    assert _form(a, id).scoop == fc.Scoop("vorne", 10.0)
    a.wiederholen()
    # zu groß: begrenzt, Hinweis unter den Werten der Form
    feld.setValue(30.0)
    assert any(b.art == "scoop_begrenzt" and b.form_id == id for b in a.befunde)
    assert "begrenzt" in a.label_form_info.text()
    # Draufsicht: Rampe auf dem Rechteck, ein Klick darauf wählt das Rechteck
    item = a.form_items[id]
    assert item.rampe is not None and item.rampe[3]
    a.form_waehlen(None)
    _klick(a.draufsicht, _viewport(a, item, item.rampe_mitte()))
    assert a.form_gewaehlt == id
    # gedreht: die Rampe dreht mit
    assert a.form_setzen(id, "drehung_grad", 30.0)
    item = a.form_items[id]
    m = item.mapToScene(item.rampe_mitte())
    (f,) = [f for f in a.formen_liste if f.id == id]
    soll = fs.lage(f).flaeche.mean(axis=0)
    assert (m.x(), -m.y()) == pytest.approx(tuple(soll), abs=0.05)
    k.setCurrentIndex(0)
    assert _form(a, id).scoop is None and a.form_items[id].rampe is None


def test_rechtsklick_untermenue_und_radius_dialog(fenster):
    a = fenster.einsatz_ansicht
    id = _mit_rechteck(a)
    v = a.draufsicht
    item = a.form_items[id]
    gezeigt = []
    a.menue_abfrage = lambda texte: gezeigt.append(texte) or "Scoop › Scoop links"
    _rechtsklick(v, _viewport(a, item, item.mitte))
    assert {"Scoop › Scoop vorne", "Scoop › Scoop hinten", "Scoop › Scoop links", "Scoop › Scoop rechts",
            "Scoop › Kein Scoop", "Scoop › Radius …"} <= set(gezeigt[0])
    assert a.form_gewaehlt == id and _form(a, id).scoop == fc.Scoop("links", 10.0)
    a.menue_aktionen(("form", id))
    assert a.aktion_form_scoop_wand["links"].isChecked() and a.aktion_form_scoop_radius.isEnabled()
    a.scoop_radius_abfrage = lambda titel, text, wert, von, bis: (wert, von, bis) == (10.0, 3.0, 200.0) and 12.0
    a.menue_abfrage = lambda texte: "Scoop › Radius …"
    _rechtsklick(v, _viewport(a, a.form_items[id], a.form_items[id].mitte))
    assert _form(a, id).scoop == fc.Scoop("links", 12.0)
    a.menue_abfrage = lambda texte: "Scoop › Kein Scoop"
    _rechtsklick(v, _viewport(a, a.form_items[id], a.form_items[id].mitte))
    assert _form(a, id).scoop is None
    a.rueckgaengig()
    assert _form(a, id).scoop == fc.Scoop("links", 12.0)
    # ein Kreis hat kein Untermenü „Scoop“
    kreis = em.Form(em.FORM_KREIS, 60.0, 60.0, 10.0, tiefe_mm=5.0)
    a._aendern("Kreis", lambda e: e.formen.append(kreis))
    assert a.menue_form_scoop not in a.menue_aktionen(("form", kreis.id))


def test_erhoehend_gesperrt_mit_grund_scoop_bleibt(fenster):
    a = fenster.einsatz_ansicht
    id = _mit_rechteck(a, scoop=fc.Scoop("vorne", 5.0), faecher=True)
    a.form_waehlen(id)
    a._reiter_zeigen(1)
    assert a.auswahl_form_scoop.isEnabled() and a.auswahl_form_scoop.currentData() == "vorne"
    assert a.form_items[id].rampe is not None
    assert a.form_hoehe_setzen(id, 2.0)                              # erhöhend
    assert _form(a, id).erhoehend and _form(a, id).scoop == fc.Scoop("vorne", 5.0)
    # Auswahlfeld bleibt für „keiner“ offen, die Wände darin und der Radius sind gesperrt
    k = a.auswahl_form_scoop
    assert k.isEnabled() and not a.feld_form_scoop_radius.isEnabled()
    assert k.model().item(0).isEnabled() and not any(k.model().item(i).isEnabled() for i in range(1, k.count()))
    assert a.auswahl_form_scoop.toolTip() == "Kein Scoop an erhöhenden Formen; vertieft wird er gebaut."
    assert a.form_items[id].rampe is None
    assert any(b.art == "scoop_begrenzt" and b.form_id == id and "erhöhend" in b.text for b in a.befunde)
    a.menue_aktionen(("form", id))
    grund = "Kein Scoop an erhöhenden Formen; vertieft wird er gebaut."
    for aktion in (*a.aktion_form_scoop_wand.values(), a.aktion_form_scoop_radius):
        assert not aktion.isEnabled() and aktion.toolTip() == grund
    assert a.aktion_form_scoop_aus.isEnabled()                       # abschalten bleibt möglich
    assert not a.form_scoop_setzen("links")
    k.setCurrentIndex(0)                                             # „keiner“: Scoop abgeschaltet, ein Schritt
    assert _form(a, id).scoop is None and _schritte(a)[-1] == "Scoop ändern"
    a.rueckgaengig()
    assert _form(a, id).scoop == fc.Scoop("vorne", 5.0)
    assert a.form_hoehe_setzen(id, -3.0)                             # wieder vertieft: der Scoop ist wieder da
    assert a.auswahl_form_scoop.isEnabled() and a.form_items[id].rampe is not None


# Prüfbilder (nur mit PRUEFBILDER=Ordner)

def _polygone_malen(p_, cs, farbe_, abb) -> None:
    from PySide6.QtGui import QPainterPath
    pfad = QPainterPath()
    pfad.setFillRule(Qt.OddEvenFill)
    for poly in cs.to_polygons():
        q = [abb(x, y) for x, y in np.asarray(poly, dtype=float)]
        if len(q) >= 3:
            pfad.addPolygon(QPolygonF(q + [q[0]]))
    p_.setPen(Qt.NoPen)
    p_.setBrush(farbe_)
    p_.drawPath(pfad)


def _netzbild(grund, farbe_teil, pfad, ausschnitt, schnitt=None, breite=1000, hoehe=560):
    """Prüfbild ohne OpenGL: links Höhenbild von oben (Schichten von unten nach oben gemalt, hell ist hoch, die
    zweite Farbe orange), rechts der Schnitt quer zur Scoop-Wand (`schnitt`: Mitte und Drehung des Rechtecks)."""
    x0, y0, x1, y1 = ausschnitt
    kasten = m3.Manifold.cube((x1 - x0, y1 - y0, 200.0)).translate((x0, y0, -10.0))
    teile = [(grund ^ kasten, False)] + ([(farbe_teil ^ kasten, True)] if farbe_teil is not None else [])
    z0 = min(t.bounding_box()[2] for t, _f in teile if not t.is_empty())
    z1 = max(t.bounding_box()[5] for t, _f in teile if not t.is_empty())
    bild = QImage(breite, hoehe, QImage.Format_ARGB32_Premultiplied)
    bild.fill(QColor("#20242a"))
    p_ = QPainter(bild)
    p_.setRenderHint(QPainter.Antialiasing, True)
    links = breite // 2 - 10
    s = 0.92 * min(links / (x1 - x0), hoehe / (y1 - y0))

    def oben(x, y):
        return QPointF(links / 2 + (x - (x0 + x1) / 2) * s, hoehe / 2 - (y - (y0 + y1) / 2) * s)
    for z in np.linspace(z0 + 0.01, z1 - 0.01, 120):
        t = (z - z0) / max(z1 - z0, 1e-9)
        for teil, orange in teile:
            c = QColor.fromRgbF(0.94, 0.55 * (0.6 + 0.4 * t), 0.16) if orange else QColor.fromRgbF(
                0.15 + 0.75 * t, 0.17 + 0.75 * t, 0.2 + 0.75 * t)
            _polygone_malen(p_, teil.slice(z), c, oben)
    if schnitt is not None:
        (mx, my), drehung = schnitt
        rechts0 = links + 20
        for teil, orange in teile:
            # um die Mitte des Rechtecks zurückdrehen, Ebene x = 0 (quer zur Wand vorne/hinten) waagerecht legen
            gedreht = teil.translate((-mx, -my, 0.0)).rotate((0.0, 0.0, -drehung)).rotate((0.0, -90.0, 0.0))
            cs = gedreht.slice(0.0)
            if cs.is_empty():
                continue
            bb = cs.bounds()
            sz = 0.92 * min((breite - rechts0) / max(bb[3] - bb[1], 1e-9), hoehe / max(bb[2] - bb[0], 1e-9))

            def seite(u, v):
                # u: z des Bins (nach der Drehung), v: y lokal
                return QPointF(rechts0 + (v - bb[1]) * sz, hoehe / 2 + (u - (bb[0] + bb[2]) / 2) * sz)
            _polygone_malen(p_, cs, QColor("#f08c28") if orange else QColor("#b8bec6"), seite)
    p_.end()
    bild.save(str(pfad))


@pytest.mark.skipif(BILDER is None, reason="Prüfbilder nur mit PRUEFBILDER")
def test_pruefbilder(fenster):
    BILDER.mkdir(parents=True, exist_ok=True)
    a = fenster.einsatz_ansicht
    for name, drehung in (("gerade", 0.0), ("gedreht30", 30.0)):
        id = _mit_rechteck(a, drehung, fc.Scoop("vorne", 10.0))
        a.form_waehlen(id)
        a._reiter_zeigen(1)
        QApplication.processEvents()
        a.draufsicht.grab().save(str(BILDER / f"b140b_taschenbin_{name}_draufsicht.png"))
        k = nk.netzkern_koerper(a.einsatz, {}, farben=False)
        _netzbild(k.teil, None, BILDER / f"b140b_taschenbin_{name}_3d.png", (-32, -28, 32, 28),
                  ((0.0, 0.0), drehung))
        if name == "gerade":
            a.window().grab().save(str(BILDER / "b140b_seite_auswahl_form.png"))       # mit Stil des Fensters
    id = _mit_rechteck(a, 0.0, fc.Scoop("vorne", 10.0), faecher=True)
    a._aendern("Farbe", lambda e: (setattr(e, "bodenart", em.BODEN_ZWEIFARBIG),
                                   setattr(em.form_suchen(e, id)[0], "farbiger_boden", True)))
    a.form_waehlen(id)
    QApplication.processEvents()
    a.draufsicht.grab().save(str(BILDER / "b140b_faecherbin_draufsicht.png"))
    k = nk.netzkern_koerper(a.einsatz, {}, farben=None)
    r = fc.innenraum(a.einsatz)
    f = _form(a, id)
    _netzbild(k.grund, k.farbe, BILDER / "b140b_faecherbin_3d.png", (r.x0 - 3, r.y0 - 3, (r.x0 + r.x1) / 2, r.y1 + 3),
              ((f.x_mm, f.y_mm), 0.0))


# Nachtrag: Vorschau, Einlage im Fach, Label

@pytest.mark.parametrize("faecher", [False, True])
def test_vorschau_farbe_nicht_auf_der_rampe(faecher):
    """3D-Vorschau (Netzkern wie im Designer): keine Dreiecke der zweiten Farbe im Grundriss der Rampe."""
    e = _faecherbin(10.0, "vorne") if faecher else _taschenbin(10.0, "vorne", drehung=30.0)
    e.bodenart = em.BODEN_ZWEIFARBIG
    e.formen[0].farbiger_boden = True
    v = nk.vorschau_netz_manifold(e, {})
    netz = v.netz
    assert netz.farbig is not None and netz.farbig.any() and not v.warnungen
    ecken = np.asarray(netz.ecken)[np.asarray(netz.dreiecke)[np.asarray(netz.farbig)]]
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f)
    lokal = x.nach_lokal(ecken.mean(axis=1)[:, :2])
    r = x.flaeche_lokal
    drin = ((lokal[:, 0] > r.x0 + 0.05) & (lokal[:, 0] < r.x1 - 0.05) & (lokal[:, 1] > r.y0 + 0.05)
            & (lokal[:, 1] < r.y1 - 0.05))
    assert not drin.any()
    # die Modellregel (Zapfen, Schrift im Farbboden) sieht die Rampe ebenso
    mitte = x.nach_bin([((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)])
    stufen = em.stufen(e, [])
    assert not em.farbig_an(e, mitte, [], stufen)[0]


def test_einlage_im_fach_ohne_rampe():
    e = _faecherbin(10.0, "vorne")
    e.bodenart = em.BODEN_EINLAGE
    e.formen[0].farbiger_boden = True
    n = nk.netzkern_koerper(e, {}, farben=False, einlagen=True)
    assert not n.warnungen and n.einlagen
    (f,) = em.formen_aufloesen(e, [])
    rampe = nk._prisma(nk._polygon_cs(fs.lage(f).flaeche), 0.0, 100.0)
    for einlage in n.einlagen:
        assert (einlage ^ rampe).volume() < 1e-6
    b = ez.einsatz_koerper(e, {}, UNBEGRENZT, farben=False, einlagen=True)
    assert not b.warnungen
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=5e-3)
    assert sorted(v.volume for v in b.einlagen) == pytest.approx(sorted(v.volume() for v in n.einlagen), rel=5e-3)


def test_label_separat_neben_der_rampe_mit_rand():
    """Im Taschen-Bin zählt bei „Label separat“ die Tasche samt Rand: ein Text knapp neben der Rampe ist rot."""
    e = _taschenbin(10.0, "vorne")
    em.text_anlegen(e, {}, (0.0, 0.0), "AB", hoehe_mm=4.0)
    (x,) = em.beschriftungen_aufloesen(e, [])
    unten = x.umriss()[:, 1].min()
    e.beschriftungen[0].y_mm += -2.5 + 0.5 - unten                   # Rahmen 0,5 mm über dem Fuß der Rampe
    (x,) = em.beschriftungen_aufloesen(e, [])
    assert x.grund is None and x.ebene_mm is not None
    e.label_separat = True
    (x,) = em.beschriftungen_aufloesen(e, [])
    assert x.grund == "fach_scoop" and em.label_taschen(e, [x], em.schale(e, [])) == []


# Nacharbeit nach Fable-Prüfung

@pytest.mark.parametrize("faecher", [False, True])
def test_farbe_in_den_ecken_neben_gerundetem_rechteck(faecher):
    """Eckenradius 6: neben der gerundeten Ecke (im Grundriss des Füllkörpers, aber außerhalb der Form) bleibt die
    Farbschicht, in beiden Kernen; die Modellregel sagt dasselbe."""
    if faecher:
        e = _faecherbin(10.0, "vorne")
        e.formen[0].eckenradius_mm = 6.0
    else:
        e = _taschenbin(10.0, "vorne", eck=6.0)
        e.bodenart = em.BODEN_ZWEIFARBIG
    e.bodenart = em.BODEN_ZWEIFARBIG
    e.formen[0].farbiger_boden = not faecher        # im Fach färbt der Fachboden, im Taschen-Bin der Boden der Form
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f, fs.fase_fuer(e, f))
    hb, hl = f.breite_mm / 2, f.laenge_mm / 2
    ecke = x.nach_bin([(-hb + 0.6, -hl + 0.6)])[0]                  # außerhalb des Bogens (Radius 6)
    k = nk.netzkern_koerper(e, {}, farben=None)
    assert not k.warnungen
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=None)
        brep_farbe = nv.brep_manifold(b.farbe, 0.02)
    assert not b.warnungen
    oben = k.schale.oberkante_mm
    stab = _stab(ecke[0], ecke[1], 0.0, oben, 0.1)
    if faecher:
        assert (k.farbe ^ stab).volume() > 0 and (brep_farbe ^ stab).volume() > 0
        assert em.farbig_an(e, [ecke], [], em.stufen(e, []))[0]
    else:
        # im Taschen-Bin liegt dort Material bis zur Oberkante: keine Farbe, die Form färbt nur ihren Boden
        mitte = x.nach_bin([(0.0, 5.0)])[0]
        assert (k.farbe ^ _stab(mitte[0], mitte[1], 0.0, oben, 0.1)).volume() > 0
    assert float(b.farbe.volume) == pytest.approx(k.farbe.volume(), rel=5e-3)
    # unter der Rampe weiterhin keine Farbe
    r = x.radius_mm
    for lx in (-hb + 6.0, 0.0, hb - 6.0):
        px, py = x.nach_bin([(lx, -hl + r / 2)])[0]
        assert (k.farbe ^ _stab(px, py, 0.0, oben, 0.1)).volume() < 1e-9


def test_fremde_fase_kuerzt_die_rampe_nicht():
    e = em.Einsatz(breite=3, tiefe=2, hoehe=4, groesse_automatisch=False, fase_mm=0.0)
    e.formen.append(em.Form(em.FORM_RECHTECK, -30.0, 0.0, 30.0, 25.0, 0.0, tiefe_mm=6.0, scoop=fc.Scoop("vorne", 6.0)))
    e.formen.append(em.Form(em.FORM_KREIS, 40.0, 0.0, 20.0, tiefe_mm=10.0, fase_mm=3.0))
    f = em.formen_aufloesen(e, [])[0]
    assert fs.fase_fuer(e, f) == 0.0
    x = fs.lage(f, fs.fase_fuer(e, f))
    assert x.radius_mm == 6.0 and x.hoehe_mm == 6.0 and x.grund is None
    assert not [b for b in em.pruefen(e, {}) if b.art == "scoop_begrenzt"]
    _vergleich(e)


def test_eigene_fase_hinweis_und_entfallen():
    # Radius = Tiefe, eigene Fase 1 mm: Rampe endet 1,2 mm tiefer, gelber Hinweis
    e = _taschenbin(15.0, "links", tiefe=15.0, fase=1.0)
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f, fs.fase_fuer(e, f))
    assert x.wirksam and x.grund == fs.GRUND_FASE and x.hoehe_mm == pytest.approx(13.8)
    (b,) = [b for b in em.pruefen(e, {}) if b.art == "scoop_begrenzt"]
    assert "Fase" in b.text and "13,8" in b.text
    # kleiner Radius: die Fase berührt die Rampe nicht, kein Hinweis
    e = _taschenbin(8.0, "links", tiefe=15.0, fase=1.0)
    assert not [b for b in em.pruefen(e, {}) if b.art == "scoop_begrenzt"]
    # flache Form mit großer Fase: unter 3 mm Höhe entfällt der Scoop
    e = _taschenbin(4.0, "links", tiefe=4.0, fase=1.5)
    (f,) = em.formen_aufloesen(e, [])
    x = fs.lage(f, fs.fase_fuer(e, f))
    assert not x.wirksam and x.grund == fs.GRUND_FASE
    (b,) = [b for b in em.pruefen(e, {}) if b.art == "scoop_begrenzt"]
    assert "entfällt" in b.text
    _vergleich(e)


def test_kerne_gleich_an_gespiegelter_gedrehter_tasche():
    bib = _klotz()
    e = em.Einsatz(breite=2, tiefe=2, hoehe=4, groesse_automatisch=False, fase_mm=0.5,
                   werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    form, _p = em.form_anlegen(e, bib, em.FORM_RECHTECK, (5.0, 2.0), 16.0, 12.0, tiefe_mm=6.0)
    form.drehung_grad = 20.0
    form.scoop = fc.Scoop("links", 5.0)
    e.werkzeuge[0].drehung_grad = 40.0
    e.werkzeuge[0].gespiegelt = True
    (f,) = em.formen_aufloesen(e, em.taschen(e, bib)[0])
    x = fs.lage(f, fs.fase_fuer(e, f))
    assert x.wirksam and x.wand == "rechts"
    _vergleich(e, bib)


def test_rote_form_ohne_rampe_und_begrenzt_gelb(fenster):
    a = fenster.einsatz_ansicht
    id = _mit_rechteck(a, scoop=fc.Scoop("vorne", 30.0))
    assert id in a.gelbe_formen()                                    # begrenzt: gelb
    # ein zweites Rechteck mit Scoop auf der Rampe des ersten ist rot und zeigt keine Rampe
    zweites = em.Form(em.FORM_RECHTECK, 0.0, -10.0, 8.0, 4.0, tiefe_mm=5.0, scoop=fc.Scoop("hinten", 3.0))
    a._aendern("Form", lambda e: e.formen.append(zweites))
    assert zweites.id in a.rote_formen() and a.form_items[zweites.id].rampe is None
    assert a.form_items[id].rampe is not None
