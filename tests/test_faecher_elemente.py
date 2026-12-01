# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 136 Spur A: Formen, Texte und Codes im Bin mit Fächern.

Lage ganz in einem Fach (erhöhende Formen bis zur Mitte der Wand), Tiefe ab dem Fachboden mit 0,8 mm Restboden
(Farbschicht eingerechnet), Sockel bis zur Oberkante der Trennwände, gelbe und rote Befunde, beide Kerne gleich,
Farbiger Boden (zweifarbig und als Einlage), Label separat, Export, Druck und die Freigabe in der Oberfläche mit
echten Mausereignissen.
"""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import brep_dienst as bdienst
from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import faecher_elemente as fe
from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzdatei as nd
from werkzeugkontur import netzkern as nk
from werkzeugkontur import netzvergleich as nv
from werkzeugkontur import rastung as ra
from werkzeugkontur import schubladenplan as sp

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _bin(fx=3, fy=1, boden=2.0, lippe=True) -> em.Einsatz:
    e = em.Einsatz(breite=3, tiefe=2, hoehe=4, lippe=lippe)
    em.faecher_gleich(e, fx, fy)
    e.boden_mm = boden
    return e


def _mitte(f: fe.FachFlaeche) -> tuple[float, float]:
    return (f.lichte.x0 + f.lichte.x1) / 2, (f.lichte.y0 + f.lichte.y1) / 2


def _form(e, art=em.FORM_KREIS, mitte=(0.0, 0.0), breite=10.0, **werte) -> em.Form:
    f = em.Form(art, float(mitte[0]), float(mitte[1]), breite, breite, **werte)
    e.formen.append(f)
    return f


def _aufgeloest(e, id) -> em.FormImBin:
    return next(f for f in em.formen_aufloesen(e, []) if f.id == id)


# Lage im Fach

def test_flaechen_lichte_bis_zur_wand_und_bis_zur_mitte():
    e = _bin()
    a, b, c = fe.flaechen(e)
    raum = fc.innenraum(e)
    h = gm.TRENNWAND_MM / 2
    assert a.lichte.x0 == pytest.approx(raum.x0) and a.bis_mitte.x0 == pytest.approx(raum.x0 - h)
    assert b.lichte.x0 - a.lichte.x1 == pytest.approx(gm.TRENNWAND_MM)          # dazwischen genau die Wand
    assert a.bis_mitte.x1 == pytest.approx(b.bis_mitte.x0)                       # Mitte der Wand gemeinsam
    assert fe.fach_an(e, _mitte(b)).id == b.id
    assert fe.fach_an(e, ((a.lichte.x1 + b.lichte.x0) / 2, 0.0)) is None         # auf der Wand


def test_lage_vertieft_ganz_im_fach_erhoehend_bis_zur_wandmitte():
    e = _bin()
    a, b, _c = fe.flaechen(e)
    x_wand = a.lichte.x1
    innen = _form(e, mitte=(x_wand - 5.0, 0.0))                       # berührt die Wandfläche
    ueber = _form(e, mitte=(x_wand - 4.0, 10.0))                      # 1 mm in die Wand
    auf = _form(e, mitte=((a.lichte.x1 + b.lichte.x0) / 2, -20.0))    # Mitte auf der Wand
    sockel = _form(e, mitte=(x_wand - 4.5, 25.0), erhoehend=True, tiefe_mm=5.0)        # 0,5 mm in die Wand
    zu_weit = _form(e, mitte=(x_wand - 4.0, -30.0), erhoehend=True, tiefe_mm=5.0)      # über die Mitte
    lagen = {f.id: (f.fach_id, f.fach_grund) for f in em.formen_aufloesen(e, [])}
    assert lagen[innen.id] == (a.id, None)
    assert lagen[ueber.id] == (a.id, fe.RAND)
    assert lagen[auf.id] == (None, fe.AUSSERHALB)
    assert lagen[sockel.id] == (a.id, None)
    assert lagen[zu_weit.id] == (a.id, fe.RAND)
    rot = {b_.form_id: b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.art == "ausserhalb"}
    assert set(rot) == {ueber.id, auf.id, zu_weit.id}
    assert "reicht über das Fach hinaus" in rot[ueber.id].text and "nicht gebaut" in rot[ueber.id].text
    assert "nicht in einem Fach" in rot[auf.id].text
    assert not any(b_.art == "faecher" for b_ in em.pruefen(e, {}, UNBEGRENZT))     # erlaubt, kein Regelverstoß


def test_wand_verschoben_element_bleibt_stehen_und_wird_rot():
    e = _bin()
    a, b, _c = fe.flaechen(e)
    f = _form(e, mitte=(a.lichte.x1 - 8.0, 0.0))
    assert _aufgeloest(e, f.id).gebaut
    wand = next(w for w in e.faecher.waende() if w.wand.achse == sp.X)
    fc.waende_setzen(e.faecher, [wand.id], wand.wand.pos - 6.0)
    neu = _aufgeloest(e, f.id)
    assert neu.mitte == pytest.approx((a.lichte.x1 - 8.0, 0.0)) and neu.fach_grund == fe.RAND and not neu.gebaut
    # neu gleich teilen: die Form bleibt im Bin stehen
    e.faecher = fc.gleich_teilen(*fc.innenmass(e), 3, 1)
    assert _aufgeloest(e, f.id).mitte == pytest.approx((a.lichte.x1 - 8.0, 0.0))


# Tiefe und Höhe

def test_tiefe_begrenzt_mit_nötigem_boden():
    e = _bin(boden=2.0)
    _a, b, _c = fe.flaechen(e)
    f = _form(e, em.FORM_SECHSKANT, _mitte(b), tiefe_mm=3.0)
    x = _aufgeloest(e, f.id)
    assert x.stufe_fach_mm == pytest.approx(2.0 - gm.BODEN_UNTER_MAGNET_MM) and x.begrenzt
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.form_id == f.id]
    assert befund.art == "form" and "nicht tiefer, Boden zu dünn" in befund.text and "3,8 mm" in befund.text
    # mit „Farbiger Boden“ liegt unter der tiefsten Stelle auch die Farbschicht
    e.bodenart = em.BODEN_ZWEIFARBIG
    e.farbschicht_mm = 0.4
    f.farbiger_boden = True
    assert _aufgeloest(e, f.id).stufe_fach_mm == pytest.approx(2.0 - 0.8 - 0.4)
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.form_id == f.id]
    assert "4,2 mm" in befund.text
    # dickerer Boden: nicht mehr begrenzt
    e.boden_mm = 4.5
    assert not _aufgeloest(e, f.id).begrenzt
    assert not [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.form_id == f.id]


def test_sockel_bis_oberkante_der_trennwaende():
    for lippe in (True, False):
        e = _bin(lippe=lippe)
        a, _b, _c = fe.flaechen(e)
        f = _form(e, mitte=_mitte(a), erhoehend=True, tiefe_mm=100.0)
        x = _aufgeloest(e, f.id)
        oben = e.hoehe * gm.HOEHENEINHEIT_MM
        wand = oben - (gm.TRENNWAND_UNTER_LIPPE_MM if lippe else 0.0)
        assert -x.stufe_fach_mm == pytest.approx(wand - fc.boden_z(e)) and x.begrenzt and not x.wirkungslos
        [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.form_id == f.id]
        assert befund.art == "form" and "Oberkante der Trennwände" in befund.text


def test_neue_form_im_fach_so_tief_wie_der_boden_hergibt():
    e = _bin(boden=2.0)
    _a, b, _c = fe.flaechen(e)
    f, p = em.form_anlegen(e, {}, em.FORM_KREIS, _mitte(b), 10.0)
    assert p is None and f.tiefe_mm == pytest.approx(1.2) and not _aufgeloest(e, f.id).begrenzt
    f2, _p = em.form_anlegen(e, {}, em.FORM_KREIS, _mitte(b), 10.0, erhoehend=True, tiefe_mm=6.0)
    assert f2.erhoehend                                                 # im Fach erlaubt


# Texte und Codes

def test_text_auf_dem_fachboden_und_lage():
    e = _bin()
    a, b, _c = fe.flaechen(e)
    em.text_anlegen(e, {}, _mitte(b), "Bits")
    em.text_anlegen(e, {}, ((a.lichte.x1 + b.lichte.x0) / 2, 30.0), "WAND")
    gut, wand = em.beschriftungen_aufloesen(e, [])
    oben = e.hoehe * gm.HOEHENEINHEIT_MM
    assert gut.ebene_mm == pytest.approx(oben - fc.boden_z(e)) and all(gut.auf_ebene)
    assert wand.ebene_mm is None and wand.grund in em.FACH_GRUENDE and wand.ueber_kante
    befunde = {b_.beschriftung_id: b_.text for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.beschriftung_id}
    assert "nicht gebaut" in befunde[wand.objekt.id] and gut.objekt.id not in befunde
    assert em.ebene_text(wand) == "keine Ebene (nicht ganz in einem Fach)"


def test_zeichen_auf_einer_form_fallen_weg():
    e = _bin()
    _a, b, _c = fe.flaechen(e)
    mx, my = _mitte(b)
    em.text_anlegen(e, {}, (mx, my), "IIII")
    x = em.beschriftungen_aufloesen(e, [])[0]
    links = x.umriss()[:, 0].min()
    _form(e, mitte=(links + 1.0, my), breite=4.0, erhoehend=True, tiefe_mm=3.0)
    x = em.beschriftungen_aufloesen(e, [])[0]
    assert x.ebene_mm is not None and not x.auf_ebene[0] and all(x.auf_ebene[2:])


def test_schrifttiefe_im_fachboden_begrenzt():
    e = _bin(boden=1.2)
    _a, b, _c = fe.flaechen(e)
    e.schrift, e.schrift_tiefe_mm = em.SCHRIFT_VERTIEFT, 0.6
    em.text_anlegen(e, {}, _mitte(b), "AB")
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.art == "schrift_tiefe"]
    assert "0,4 mm tief" in befund.text and "Boden zu dünn" in befund.text and "1,4 mm" in befund.text
    assert em.schrift_tiefe_begrenzt(fc.boden_z(e), 0.6, e) == pytest.approx(0.4)


def test_code_im_fach_traegt_den_namen_des_einsatzes():
    e = _bin()
    e.name = "Bits 1/4"
    _a, b, _c = fe.flaechen(e)
    c, p = em.code_anlegen(e, {}, _mitte(b))
    assert p is None and c.felder == em.CODE_FELDER_FACH
    [x] = em.beschriftungen_aufloesen(e, [])
    assert x.code and x.ebene_mm is not None and c.inhalt(x.eintrag) == "Bits 1/4"
    stand = em.code_stand(c, x.eintrag)
    assert not stand.ohne_werkzeug and stand.fehlt_text is None


# Kerne

def _sockel_und_sechskant(farbe=None, schrift=em.SCHRIFT_VERTIEFT, label=False):
    e = _bin(boden=3.0)
    a, b, c = fe.flaechen(e)
    ax, ay = _mitte(a)
    _form(e, mitte=(ax, ay + 20.0), breite=12.0, erhoehend=True, tiefe_mm=15.0)
    _form(e, mitte=(a.lichte.x1 - 4.6, ay - 20.0), erhoehend=True, tiefe_mm=8.0)          # verschmilzt mit der Wand
    bx, by = _mitte(b)
    _form(e, em.FORM_SECHSKANT, (bx, by + 15.0), tiefe_mm=5.0, farbiger_boden=farbe is not None)   # begrenzt
    _form(e, em.FORM_RECHTECK, (bx, by - 15.0), tiefe_mm=1.0)
    _form(e, mitte=((a.lichte.x1 + b.lichte.x0) / 2, 0.0), tiefe_mm=1.0)                 # rot, nicht gebaut
    em.text_anlegen(e, {}, _mitte(c), "Bits")
    e.schrift, e.schrift_tiefe_mm = schrift, 0.4
    if farbe is not None:
        e.bodenart = farbe
        e.farbschicht_mm = 0.6
    if farbe == em.BODEN_EINLAGE:
        e.zapfen = [(_mitte(c)[0], _mitte(c)[1] + 25.0), (ax, ay + 20.0)]
    e.label_separat = label
    return e


FAELLE = {"einfarbig": {}, "erhaben": {"schrift": em.SCHRIFT_ERHABEN},
          "label": {"label": True}}


@pytest.mark.parametrize("name", list(FAELLE))
def test_netzkern_wie_brep(name):
    e = _sockel_und_sechskant(**FAELLE[name])
    k = nk.netzkern_koerper(e, {}, farben=False)
    assert not k.warnungen and k.teil.status() == m3.Error.NoError and len(k.teil.decompose()) == 1
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=False)
        assert not ref.warnungen
        v = float(ref.teil.volume)
        brep = nv.brep_manifold(ref.teil, 0.02)
    assert abs(k.teil.volume() - v) / v < 0.002
    assert _xor(k.teil, brep) / v < 3e-4                     # nicht nur gleich viel, sondern am selben Ort
    h = nv.hausdorff(k.teil, brep, k.schale.oberkante_mm, 0.0, anzahl=20000, kante_mm=1.0)
    for richtung, werte in h.items():
        assert werte["p999"] < 0.05, (richtung, werte)


def _scheibe(m: m3.Manifold, z: float) -> float:
    return float(m.slice(z).area())


def test_geometrie_im_netzkern():
    """Vertiefung nur in den Fachboden (0,8 mm Rest), Sockel bis zu seiner Höhe, rote Form nicht gebaut."""
    e = _sockel_und_sechskant()
    leer = nk.netzkern_koerper(_bin(boden=3.0), {}, farben=False).teil
    k = nk.netzkern_koerper(e, {}, farben=False).teil
    bz = fc.boden_z(e)
    # knapp über dem Fuß ist der Boden überall voll: die Vertiefung endet 0,8 mm darüber
    assert _scheibe(k, bz - 3.0 + 0.79) == pytest.approx(_scheibe(leer, bz - 3.0 + 0.79), rel=1e-6)
    assert _scheibe(k, bz - 3.0 + 0.81) < _scheibe(leer, bz - 3.0 + 0.81) - 50.0      # Sechskant (2,2 mm tief)
    # über dem Boden: zwei Sockel, der hohe noch auf 14,9 mm
    hoch = _scheibe(k, bz + 14.9) - _scheibe(leer, bz + 14.9)
    assert hoch == pytest.approx(math.pi * 36.0, rel=0.01)
    # die rote Form auf der Wand fehlt: unter der Wand ist der Boden voll
    ohne = _sockel_und_sechskant()
    ohne.formen = [f for f in ohne.formen if _aufgeloest(ohne, f.id).gebaut]
    assert nk.netzkern_koerper(ohne, {}, farben=False).teil.volume() == pytest.approx(k.volume(), rel=1e-9)


@pytest.mark.parametrize("schrift", [em.SCHRIFT_VERTIEFT, em.SCHRIFT_ERHABEN])
def test_zweifarbig_beide_kerne(schrift):
    e = _sockel_und_sechskant(em.BODEN_ZWEIFARBIG, schrift)
    k = nk.netzkern_koerper(e, {}, farben=None)
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=None)
    assert not k.warnungen and not ref.warnungen
    assert k.farbe.volume() == pytest.approx(ref.farbe.volume, rel=0.003)
    assert k.grund.volume() == pytest.approx(ref.grund.volume, rel=0.002)
    # Sockel in der Grundfarbe: in seiner Mitte keine Farbschicht; Sechskant mit „Farbiger Boden“ farbig am Boden
    a, b, _c = fe.flaechen(e)
    z0, z1 = fc.farbschicht_z(e)
    ax, ay = _mitte(a)
    farbe = k.farbe.slice((z0 + z1) / 2)
    assert not _punkt_in(farbe, (ax, ay + 20.0)) and _punkt_in(farbe, (ax, ay - 5.0))
    sechskant = _aufgeloest(e, e.formen[2].id)
    boden = e.hoehe * gm.HOEHENEINHEIT_MM - sechskant.tiefe_mm
    assert _punkt_in(k.farbe.slice(boden - 0.3), sechskant.mitte)


def _punkt_in(cs: m3.CrossSection, p) -> bool:
    klein = m3.CrossSection.square((0.2, 0.2), True).translate(tuple(p))
    return (cs ^ klein).area() > 0.03


def test_einlage_mit_schrift_und_zapfen_beide_kerne():
    e = _sockel_und_sechskant(em.BODEN_EINLAGE, em.SCHRIFT_ZWEIFARBIG)
    befunde = em.pruefen(e, {}, UNBEGRENZT)
    zapfen = [b_ for b_ in befunde if b_.art == "zapfen"]
    assert [b_.zapfen_index for b_ in zapfen] == [1]                    # der Zapfen auf dem Sockel entfällt
    k = nk.netzkern_koerper(e, {}, farben=None, einlagen=True)
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=None, einlagen=True)
    assert not k.warnungen and not ref.warnungen
    assert len(k.einlagen) == len(ref.einlagen) == 4                    # drei Fächer und der Boden des Sechskants
    for a_, b_ in zip(sorted(x.volume() for x in k.einlagen), sorted(x.volume for x in ref.einlagen)):
        assert a_ == pytest.approx(b_, rel=0.003)
    schrift = [x for x in k.einlage_schrift if x is not None]
    assert len(schrift) == 1 and schrift[0].volume() > 1.0              # Text in der Einlage (Block 135)
    assert [z.grund for z in k.zapfen] == [None, "ausserhalb"]
    assert k.teil.volume() == pytest.approx(ref.teil.volume, rel=0.002)


def test_label_separat_tasche_im_fachboden_und_zu_duenn():
    e = _sockel_und_sechskant(label=True)
    k = nk.netzkern_koerper(e, {}, farben=False, einlagen=True)
    assert len(k.label_taschen) == 1 and len(k.labels) == 1
    assert k.label_taschen[0].z_oben == pytest.approx(fc.boden_z(e))
    e.boden_mm = 1.5
    assert em.label_taschen(e, em.beschriftungen_aufloesen(e, []), em.schale(e, [])) == []
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.art == "label"]
    assert "2,0 mm" in befund.text and "entfällt" in befund.text


# Export und Druck

def test_export_3mf_stl_step(tmp_path):
    import build123d as bd
    e = _sockel_und_sechskant(em.BODEN_ZWEIFARBIG)
    d = drucken.einsatz_3mf_schreiben(e, {}, dr.H2D_EIN, "Fach", tmp_path / "Fach.3mf")
    assert (tmp_path / "Fach.3mf").is_file() and len(d.objekt.teile) == 2
    k = nk.netzkern_koerper(e, {}, farben=False)
    stl = nd.stl_schreiben(k.teil, tmp_path / "Fach.stl")
    p, _n = nd.stl_lesen(stl)
    volumen = float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()) / 6
    assert volumen == pytest.approx(k.teil.volume(), rel=1e-3)
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, farben=False)
    bd.export_step(ref.teil, str(tmp_path / "Fach.step"))
    zurueck = bd.import_step(str(tmp_path / "Fach.step"))
    assert zurueck.volume == pytest.approx(ref.teil.volume, rel=1e-4)


def test_schnelldruck_mit_einlage(tmp_path):
    e = _sockel_und_sechskant(em.BODEN_EINLAGE, em.SCHRIFT_ZWEIFARBIG)
    erg = drucken.schnelldruck([drucken.Druckteil("Fach", e, {})], dr.H2D_EIN, tmp_path)
    assert erg.fehler == [] and erg.einlagen_pfad.is_file()
    assert len(erg.einlagen.objekte) == 4


def test_kern_stand_erhoeht():
    assert tuple(map(int, bdienst.KERN_STAND.split("."))) >= (136, 1)


# Rasten an Fachmitte und Fachrand

def test_rasten_an_fachmitte_und_fachrand():
    fach = (0.0, 0.0, 40.0, 80.0)
    b = ra.Bezuege([], (-10.0, -10.0, 100.0, 100.0), (500.0, 500.0), faecher=[fach])
    e = ra.Einstellungen(raster=False, fluchten=True, mittellinien=True, abstaende=False)
    (x, y), erg = ra.punkt_rasten((19.0, 41.5), b, e, 2.0)
    assert (x, y) == pytest.approx((20.0, 40.0)) and erg.treffer
    erg = ra.rasten((1.0, 10.0, 11.0, 20.0), b, e, 2.0)                  # linke Kante an den Fachrand
    assert erg.dx == pytest.approx(-1.0)
    ohne = ra.rasten((1.0, 10.0, 11.0, 20.0), ra.Bezuege([], faecher=[]), e, 2.0)
    assert ohne.dx == 0.0
    # nur im Fach unter der Mitte des Elements
    weit = ra.rasten((61.0, 10.0, 71.0, 20.0), b, e, 30.0)
    assert weit.dx == 0.0 or abs(weit.dx) < 1e-9


# Oberfläche (echte Mausereignisse auf dem Viewport)

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from werkzeugkontur import pipeline  # noqa: E402
from werkzeugkontur.bibliothek import Bibliothek  # noqa: E402
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ansicht(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    f.resize(1600, 1000)
    f.bereich_setzen(BEREICH_EINSATZ)
    f.show()
    app.processEvents()
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, "breite": 3, "tiefe": 2, "hoehe": 4, "faecher_x": 3,
                                                  "faecher_y": 1}
    a.aktion_standardbin.trigger()
    app.processEvents()
    assert a.einsatz.faecher is not None
    yield a
    f.close()


def _maus(v, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    QApplication.sendEvent(v.viewport(), QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)),
                                                     knopf, gedrueckt, tasten))


def _vp(v, x, y) -> QPointF:
    return QPointF(v.mapFromScene(QPointF(x, -y)))


def _klick(v, p, tasten=Qt.NoModifier):
    _maus(v, QEvent.MouseButtonPress, p, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, p, gedrueckt=Qt.NoButton, tasten=tasten)


def _ziehen(v, start, ziel, schritte=6, tasten=Qt.AltModifier):
    _maus(v, QEvent.MouseButtonPress, start, tasten=tasten)
    for i in range(1, schritte + 1):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * i / schritte, Qt.NoButton, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=tasten)


def test_gui_werkzeuge_frei_griffmulde_und_schnitt_gesperrt(ansicht):
    a = ansicht
    for w in (*a.knoepfe_form.values(), a.knopf_raster, a.knopf_text, a.knopf_code, a.knopf_rast_raster,
              a.knopf_rast_fluchten, a.knopf_rast_mitte):
        assert w.isEnabled(), w.toolTip()
    for w in (a.knopf_mulde, a.knopf_linie, a.knopf_hinzufuegen):
        assert not w.isEnabled() and "Bin mit Fächern" in w.toolTip()
    assert "Formen" not in w.toolTip() and "Schnitte" in w.toolTip()


def test_gui_kreis_setzen_waehlen_ziehen_vor_wand_und_fach(ansicht):
    a = ansicht
    v = a.draufsicht
    _a, b, _c = fe.flaechen(a.einsatz)
    bx, by = _mitte(b)
    a.knoepfe_form[em.FORM_KREIS].click()
    assert v.form_modus == em.FORM_KREIS
    _klick(v, _vp(v, bx, by), tasten=Qt.AltModifier)
    [f] = a.einsatz.formen
    assert (f.x_mm, f.y_mm) == pytest.approx((bx, by), abs=0.3)
    assert not f.erhoehend and f.tiefe_mm == pytest.approx(fe.tiefe_neu_mm(a.einsatz))
    x = _aufgeloest(a.einsatz, f.id)
    assert x.im_fach and x.gebaut
    a.knoepfe_form[em.FORM_KREIS].click()                                # Werkzeug aus
    v.form_modus_setzen(None)
    a.fach_waehlen(None)
    a.form_waehlen(None)
    # Klick auf die Form wählt sie, nicht das Fach darunter
    _klick(v, _vp(v, f.x_mm, f.y_mm))
    assert a.form_gewaehlt == f.id and a.fach_gewaehlt is None
    assert v.element_unter(_vp(v, f.x_mm, f.y_mm)) == ("form", f.id)
    # Ziehen verschiebt sie im Fach
    _ziehen(v, _vp(v, f.x_mm, f.y_mm), _vp(v, f.x_mm, f.y_mm + 12.0))
    f = a.einsatz.formen[0]
    assert f.y_mm == pytest.approx(by + 12.0, abs=0.3) and len(a.einsatz.faecher.felder()) == 3


def test_gui_hoehe_positiv_macht_sockel_und_rot_gestrichelt(ansicht):
    a = ansicht
    a_, b, _c = fe.flaechen(a.einsatz)
    fid = a.form_anlegen(em.FORM_KREIS, _mitte(b), 10.0)
    a.form_waehlen(fid)
    a.feld_form_hoehe.setValue(6.0)
    f = a.einsatz.formen[0]
    assert f.erhoehend and f.tiefe_mm == pytest.approx(6.0)
    assert a.form_items[fid].fuellung is not None and "+6" in a._form_tiefe_text(_aufgeloest(a.einsatz, fid))
    wand = ((a_.lichte.x1 + b.lichte.x0) / 2, 0.0)
    rot = a.form_anlegen(em.FORM_KREIS, wand, 10.0)
    item = a.form_items[rot]
    assert item.rot and item.entfaellt
    assert any(b_.form_id == rot and "nicht in einem Fach" in b_.text for b_ in a.befunde)


def test_gui_wand_neben_sockel_bleibt_ziehbar(ansicht):
    a = ansicht
    v = a.draufsicht
    a_, _b, _c = fe.flaechen(a.einsatz)
    # Sockel an der Wand, weit weg von der Mitte der Wand
    a.form_anlegen(em.FORM_KREIS, (a_.lichte.x1 - 4.6, a_.lichte.y0 + 8.0), 10.0)
    a.form_setzen(a.einsatz.formen[0].id, "erhoehend", True)
    assert _aufgeloest(a.einsatz, a.einsatz.formen[0].id).gebaut
    wand = next(w for w in a.einsatz.faecher.waende() if w.wand.achse == sp.X)
    pos0 = wand.wand.pos
    start = v.wand_punkt(wand.id)
    _ziehen(v, start, start + QPointF(v.transform().m11() * 4.0, 0.0))
    assert a.einsatz.faecher.wand(wand.id).wand.pos == pytest.approx(pos0 + 4.0, abs=0.6)     # Alt: ganze mm
    # der Sockel bleibt im Bin stehen und liegt jetzt ganz im Fach
    assert _aufgeloest(a.einsatz, a.einsatz.formen[0].id).mitte[0] == pytest.approx(a_.lichte.x1 - 4.6)


def test_gui_text_und_code_im_fach(ansicht):
    a = ansicht
    v = a.draufsicht
    _a, _b, c = fe.flaechen(a.einsatz)
    cx, cy = _mitte(c)
    a.knopf_text.click()
    assert v.text_modus
    _klick(v, _vp(v, cx, cy), tasten=Qt.AltModifier)
    [t] = a.einsatz.beschriftungen
    x = next(x for x in a.texte_liste if x.id == t.id)
    assert x.ebene_mm is not None and not x.ueber_kante
    a.knopf_code.click()
    _klick(v, _vp(v, cx, cy - 25.0), tasten=Qt.AltModifier)
    assert len(a.einsatz.beschriftungen) == 2 and a.einsatz.beschriftungen[1].art == em.BESCHRIFTUNG_CODE


def test_gui_rechtsklick_ins_fach_bietet_elemente(ansicht):
    a = ansicht
    v = a.draufsicht
    menues = []
    a.menue_abfrage = lambda texte: menues.append(texte) or None
    fach = a.einsatz.faecher.felder()[1]
    a.draufsicht_menue(v.fach_punkt(fach.id))
    for aktion in (a.aktion_kreis, a.aktion_sechskant, a.aktion_raster, a.aktion_text, a.aktion_code):
        assert aktion.text() in menues[-1]
    assert a.aktion_mulde.text() not in menues[-1] and a.aktion_linie.text() not in menues[-1]
    # „Raster …“ legt das Raster mittig in das gewählte Fach
    a.raster_abfrage = lambda vorgabe: {**vorgabe, "art": em.FORM_KREIS, "breite_mm": 6.0, "laenge_mm": None,
                                        "spalten": 2, "reihen": 2, "spiel_mm": 0.2}
    a.menue_abfrage = lambda texte: a.aktion_raster.text()
    a.draufsicht_menue(v.fach_punkt(fach.id))
    assert len(a.einsatz.formen) == 4
    f = next(f for f in fe.flaechen(a.einsatz) if f.id == fach.id)
    xs = [x.mitte for x in em.formen_aufloesen(a.einsatz, [])]
    assert np.mean(xs, axis=0) == pytest.approx(_mitte(f), abs=0.01)
    assert all(_aufgeloest(a.einsatz, x.id).fach_id == fach.id for x in a.einsatz.formen)


# Nacharbeit nach der Fable-Prüfung: Löcher, Sockel über Vertiefungen, Formen ohne Platz, Überlappung und Rückgängig

LOCH = (-29.0, -8.0)            # Schraub- bzw. Magnetloch der Zelle vorne links (Bin 3 × 2)


def _saeule(teil: m3.Manifold, x: float, y: float, r: float = 0.15) -> list[tuple[float, float]]:
    """Materialabschnitte (z unten, z oben) in einer dünnen Säule an (x, y)."""
    c = m3.Manifold.cylinder(50.0, r, r, 16).translate((x, y, -1.0))
    return sorted((round(p.bounding_box()[2], 3), round(p.bounding_box()[5], 3)) for p in (teil ^ c).decompose())


def _beide(e, farben=False, einlagen=False):
    k = nk.netzkern_koerper(e, {}, farben=farben, einlagen=einlagen)
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=farben, einlagen=einlagen)
        brep = nv.brep_manifold(ref.teil, 0.01)
    assert not k.warnungen and not ref.warnungen
    return k, ref, brep


def _xor(a: m3.Manifold, b: m3.Manifold) -> float:
    return (a - b).volume() + (b - a).volume()


def _loch_bin(loecher: gm.Loecher, boden: float) -> em.Einsatz:
    e = em.Einsatz(breite=3, tiefe=2, hoehe=4, loecher=loecher)
    em.faecher_gleich(e, 1, 1)
    e.boden_mm = boden
    return e


def _mm(wert: float) -> str:
    return f"{wert:.1f}".replace(".", ",") + " mm"


LOCH_FAELLE = {"schrauben": (gm.Loecher(schrauben=True), gm.SCHRAUBE_TIEFE_MM),
               "magnete": (gm.Loecher(magnete=True, magnet_tiefe_mm=5.0), 5.0)}


@pytest.mark.parametrize("name", list(LOCH_FAELLE))
def test_form_ueber_loch_laesst_rest_ueber_dem_loch(name):
    loecher, oben_loch = LOCH_FAELLE[name]
    rest = gm.BODEN_UNTER_MAGNET_MM
    # Boden 2,0: über dem Loch kein oder kaum Platz; der Befund nennt den nötigen Boden
    e = _loch_bin(loecher, 2.0)
    f = _form(e, mitte=LOCH, breite=8.0, tiefe_mm=5.0)
    x = _aufgeloest(e, f.id)
    noetig = fe.aufgerundet(5.0 + oben_loch + rest - gm.FUSS_HOEHE_MM)
    assert fe.untergrenze_z(e, x.umriss()) == pytest.approx(oben_loch + rest)
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.form_id == f.id]
    assert _mm(noetig) in befund.text
    if fc.boden_z(e) - (oben_loch + rest) < em.FACH_STUFE_MIN_MM:
        assert not x.gebaut and "kein Platz" in befund.text
    # Boden 3,0: so tief, dass über dem Loch 0,8 mm bleiben, in beiden Kernen
    e = _loch_bin(loecher, 3.0)
    f = _form(e, mitte=LOCH, breite=8.0, tiefe_mm=5.0)
    x = _aufgeloest(e, f.id)
    assert x.gebaut and x.stufe_fach_mm == pytest.approx(fc.boden_z(e) - oben_loch - rest)
    k, _ref, brep = _beide(e)
    for teil in (k.teil, brep):
        [(unten, oben)] = _saeule(teil, *LOCH)
        assert unten == pytest.approx(oben_loch, abs=0.02) and oben - unten >= rest - 0.02
    # neben dem Loch (außerhalb von Rand und Form) bleibt der Boden voll
    assert _saeule(k.teil, LOCH[0] + 12.0, LOCH[1])[-1][1] == pytest.approx(fc.boden_z(e), abs=0.01)


def test_text_und_label_ueber_schraubloch():
    e = _loch_bin(gm.Loecher(schrauben=True), 3.0)
    e.schrift, e.schrift_tiefe_mm = em.SCHRIFT_VERTIEFT, 1.0
    em.text_anlegen(e, {}, LOCH, "IIIIII")
    x = em.beschriftungen_aufloesen(e, [])[0]
    erwartet = fc.boden_z(e) - gm.SCHRAUBE_TIEFE_MM - gm.BODEN_UNTER_MAGNET_MM          # 0,95 statt 1,0
    oben = e.hoehe * gm.HOEHENEINHEIT_MM
    assert em.schrift_tiefe_begrenzt(oben - x.ebene_mm, 1.0, e, x.umriss()) == pytest.approx(erwartet)
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.art == "schrift_tiefe"]
    assert "nur 0,9 mm" in befund.text and "3,1 mm" in befund.text
    k, _ref, brep = _beide(e)
    for teil in (k.teil, brep):
        dicke = min(s[-1][1] - s[-1][0] for s in (_saeule(teil, LOCH[0] + dx, LOCH[1] + dy, 0.05)
                                                  for dx in np.linspace(-1.4, 1.4, 8)
                                                  for dy in np.linspace(-1.4, 1.4, 8)))
        assert dicke >= gm.BODEN_UNTER_MAGNET_MM - 0.06
    # Label-Tasche über dem Loch: entfällt mit Befund, keine Tasche
    e.label_separat = True
    assert em.label_taschen(e, em.beschriftungen_aufloesen(e, []), em.schale(e, [])) == []
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.art == "label"]
    assert "entfällt" in befund.text and "3,3 mm" in befund.text
    # weit weg vom Loch gibt es die Tasche
    e.beschriftungen[0].x_mm, e.beschriftungen[0].y_mm = 0.0, 0.0
    assert len(em.label_taschen(e, em.beschriftungen_aufloesen(e, []), em.schale(e, []))) == 1


def test_sockel_ueber_vertiefung_ist_ein_koerper():
    e = _bin(boden=3.0)
    a = fe.flaechen(e)[0]
    ax, ay = _mitte(a)
    _form(e, mitte=(ax, ay), breite=10.0, tiefe_mm=2.0)
    _form(e, mitte=(ax, ay), breite=6.0, erhoehend=True, tiefe_mm=5.0)           # ganz in der Vertiefung
    _form(e, mitte=(ax, ay + 25.0), breite=10.0, tiefe_mm=2.0)
    _form(e, mitte=(ax + 6.0, ay + 25.0), breite=10.0, erhoehend=True, tiefe_mm=5.0)   # halb darüber
    k, _ref, brep = _beide(e)
    assert len(k.teil.decompose()) == 1 and len(brep.decompose()) == 1
    for teil in (k.teil, brep):
        ueber_fuss = [s for s in _saeule(teil, ax, ay) if s[1] > gm.FUSS_HOEHE_MM + 0.01]
        assert len(ueber_fuss) == 1                                               # keine Luft unter dem Sockel
        assert ueber_fuss[0][1] == pytest.approx(fc.boden_z(e) + 5.0, abs=0.02)
    assert _xor(k.teil, brep) / k.teil.volume() < 3e-4
    # Sockel über einer Label-Tasche: die Tasche entfällt (rot), der Körper bleibt eins
    e2 = _bin(boden=3.0)
    a2 = fe.flaechen(e2)[0]
    e2.label_separat = True
    em.text_anlegen(e2, {}, _mitte(a2), "HHHH")
    _form(e2, mitte=_mitte(a2), breite=6.0, erhoehend=True, tiefe_mm=5.0)
    k2 = nk.netzkern_koerper(e2, {}, farben=False, einlagen=True)
    assert k2.label_taschen == [] and len(k2.teil.decompose()) == 1
    assert any(b_.art == "label" for b_ in em.pruefen(e2, {}, UNBEGRENZT))


@pytest.mark.parametrize("boden", [0.4, 0.8])
def test_form_ohne_platz_wird_nicht_gebaut_und_laesst_die_farbschicht(boden):
    e = _bin(boden=boden)
    e.bodenart, e.farbschicht_mm = em.BODEN_ZWEIFARBIG, 0.6
    ax, ay = _mitte(fe.flaechen(e)[0])
    f = _form(e, mitte=(ax, ay), tiefe_mm=1.0)
    x = _aufgeloest(e, f.id)
    assert not x.gebaut and em.fach_formen_gebaut(e, []) == []
    [befund] = [b_ for b_ in em.pruefen(e, {}, UNBEGRENZT) if b_.form_id == f.id]
    assert "kein Platz" in befund.text and "1,8 mm" in befund.text
    k = nk.netzkern_koerper(e, {}, farben=None)
    leer = _bin(boden=boden)
    leer.bodenart, leer.farbschicht_mm = em.BODEN_ZWEIFARBIG, 0.6
    assert k.farbe.volume() == pytest.approx(nk.netzkern_koerper(leer, {}, farben=None).farbe.volume(), rel=1e-6)


def test_ueberlappende_elemente_beide_kerne_gleich():
    """Vertiefung, zweite Vertiefung, Sockel und Text überlappen sich teils; Netzkern und B-Rep stimmen per XOR und
    Säulen überein."""
    e = _bin(boden=3.0)
    bx, by = _mitte(fe.flaechen(e)[1])
    _form(e, em.FORM_RECHTECK, (bx, by), breite=16.0, tiefe_mm=1.0)
    _form(e, mitte=(bx + 6.0, by), breite=10.0, tiefe_mm=2.0)
    _form(e, em.FORM_SECHSKANT, (bx - 5.0, by), breite=8.0, erhoehend=True, tiefe_mm=6.0)
    em.text_anlegen(e, {}, (bx, by + 22.0), "AB")
    e.schrift, e.schrift_tiefe_mm = em.SCHRIFT_VERTIEFT, 0.6
    k, _ref, brep = _beide(e)
    assert len(k.teil.decompose()) == 1
    assert _xor(k.teil, brep) / k.teil.volume() < 3e-4
    for p in ((bx, by), (bx + 6.0, by), (bx + 9.0, by), (bx - 5.0, by), (bx - 7.5, by + 6.0)):
        a_, b_ = _saeule(k.teil, *p), _saeule(brep, *p)
        assert len(a_) == len(b_) and np.allclose(a_, b_, atol=0.03), (p, a_, b_)


def test_gui_ueberlappung_und_rueckgaengig_im_fach(ansicht):
    a = ansicht
    bx, by = _mitte(fe.flaechen(a.einsatz)[1])
    tief = a.form_anlegen(em.FORM_KREIS, (bx, by), 12.0)
    hoch = a.form_anlegen(em.FORM_KREIS, (bx, by), 6.0)
    a.form_waehlen(hoch)
    a.feld_form_hoehe.setValue(5.0)
    assert [(f.erhoehend, f.id) for f in a.einsatz.formen] == [(False, tief), (True, hoch)]
    assert len(nk.netzkern_koerper(a.einsatz, {}, farben=False).teil.decompose()) == 1
    # Rückgängig: erst die Höhe, dann die zweite Form, dann die erste
    assert a.rueckgaengig() is not None and not a.einsatz.formen[1].erhoehend
    assert a.rueckgaengig() is not None and [f.id for f in a.einsatz.formen] == [tief]
    assert a.rueckgaengig() is not None and a.einsatz.formen == [] and a.einsatz.faecher is not None
    assert a.wiederholen() is not None and [f.id for f in a.einsatz.formen] == [tief]


def test_gui_fach_hinter_form_per_rechtsklick(ansicht):
    a = ansicht
    v = a.draufsicht
    fach = a.einsatz.faecher.felder()[1]
    f = next(f for f in fe.flaechen(a.einsatz) if f.id == fach.id)
    fid = a.form_anlegen(em.FORM_RECHTECK, _mitte(f), 30.0)
    a.form_waehlen(None)
    a.fach_waehlen(None)
    assert v.element_unter(v.fach_punkt(fach.id)) == ("form", fid)
    menues = []
    a.menue_abfrage = lambda texte: menues.append(texte) or a.aktion_fach_dahinter.text()
    a.draufsicht_menue(v.fach_punkt(fach.id))
    assert a.aktion_fach_dahinter.text() in menues[-1]
    assert a.fach_gewaehlt == fach.id and fid in [x.id for x in a.einsatz.formen]
