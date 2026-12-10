# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 66: Langloch und Sechskant als Formen, Raster aus gleichen Formen (Suite S26)."""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QTest

from werkzeugkontur import einsatz_export as ex
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Form, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment, kontur_abtasten

from test_einsatz_gui import _feste_groesse, _maus, _mm, _ziehen, ansicht, app, fenster, ordner  # noqa: F401


def _rechteck(laenge, breite) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib():
    return {"stab": Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0, kennung="stab")}


def _flaeche(p) -> float:
    x, y = p[:, 0], p[:, 1]
    return abs(float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)) / 2)


def _frei(art, breite, laenge=None, drehung=0.0, mitte=(0.0, 0.0)) -> em.FormImBin:
    e = Einsatz(breite=3, tiefe=3)
    f, _p = em.form_anlegen(e, {}, art, mitte, breite, laenge, drehung)
    return em.formen_aufloesen(e, [])[0]


# Datenmodell

def test_neue_arten_json_rundreise():
    e = Einsatz(breite=2, tiefe=2, formen=[Form(em.FORM_LANGLOCH, 1.0, 2.0, 20.0, 8.0, 30.0),
                                           Form(em.FORM_SECHSKANT, -5.0, 0.0, 6.55, 6.55, 15.0, tiefe_mm=12.0)])
    zurueck = Einsatz.aus_json(e.nach_json())
    assert [f.nach_json() for f in zurueck.formen] == [f.nach_json() for f in e.formen]
    assert [f.art for f in zurueck.formen] == ["langloch", "sechskant"]
    with pytest.raises(ValueError):
        Form.aus_json({"art": "achteck", "x_mm": 0, "y_mm": 0})


def test_einmassig_und_drehbar():
    assert em.form_einmassig(em.FORM_KREIS) and em.form_einmassig(em.FORM_SECHSKANT)
    assert not em.form_einmassig(em.FORM_LANGLOCH) and not em.form_einmassig(em.FORM_RECHTECK)
    assert not em.form_drehbar(em.FORM_KREIS)
    assert all(em.form_drehbar(a) for a in (em.FORM_RECHTECK, em.FORM_LANGLOCH, em.FORM_SECHSKANT))
    s = _frei(em.FORM_SECHSKANT, 6.55, 30.0, 20.0)                  # Länge folgt der Schlüsselweite, Drehung bleibt
    assert (s.form.laenge_mm, s.laenge_mm, s.drehung_grad, s.eckenradius_mm) == (6.55, 6.55, 20.0, 0.0)
    l = _frei(em.FORM_LANGLOCH, 20.0, 8.0, 30.0)
    assert (l.breite_mm, l.laenge_mm, l.eckenradius_mm, l.drehung_grad) == (20.0, 8.0, 4.0, 30.0)
    assert em.form_name(s) == "Freier Sechskant" and em.form_name(l) == "Freies Langloch"


def test_sechskant_schluesselweite_und_ecken():
    sw = 6.55
    f = _frei(em.FORM_SECHSKANT, sw)
    p = f.umriss()
    assert len(p) % 6 == 0 and len(p) >= 64
    # Flanken links und rechts: Abstand über die Flanken = Schlüsselweite, über die Ecken (senkrecht) SW / cos 30°
    assert p[:, 0].max() - p[:, 0].min() == pytest.approx(sw, abs=1e-9)
    assert p[:, 1].max() - p[:, 1].min() == pytest.approx(sw / math.cos(math.pi / 6), abs=1e-9)
    assert _flaeche(p) == pytest.approx(math.sqrt(3) / 2 * sw ** 2, rel=1e-9)
    # gedreht um 30°: jetzt liegen die Flanken oben und unten
    g = _frei(em.FORM_SECHSKANT, sw, drehung=30.0).umriss()
    assert g[:, 1].max() - g[:, 1].min() == pytest.approx(sw, abs=1e-9)
    # Aufweitung versetzt die Flanken, die Ecken bleiben spitz
    breit = f.umriss(0.5)
    assert breit[:, 0].max() - breit[:, 0].min() == pytest.approx(sw + 1.0, abs=1e-9)
    assert em.form_ausdehnung(em.FORM_SECHSKANT, sw) == pytest.approx((sw, sw / math.cos(math.pi / 6)))


def test_langloch_ist_rechteck_mit_halbrunden_enden():
    f = _frei(em.FORM_LANGLOCH, 20.0, 8.0)
    p = f.umriss(schritt_mm=0.05)
    assert p[:, 0].max() - p[:, 0].min() == pytest.approx(20.0, abs=1e-6)
    assert p[:, 1].max() - p[:, 1].min() == pytest.approx(8.0, abs=1e-6)
    assert _flaeche(p) == pytest.approx(12 * 8 + math.pi * 16, rel=1e-3)
    assert len(np.unique(np.round(p, 9), axis=0)) == len(p)               # keine doppelten Punkte
    hoch = _frei(em.FORM_LANGLOCH, 8.0, 20.0).umriss(schritt_mm=0.05)   # stehend
    assert hoch[:, 1].max() - hoch[:, 1].min() == pytest.approx(20.0, abs=1e-6)


def test_export_konturen():
    e = Einsatz(breite=3, tiefe=2, groesse_automatisch=False)
    em.form_anlegen(e, {}, em.FORM_SECHSKANT, (-30, 0), 6.55)
    em.form_anlegen(e, {}, em.FORM_LANGLOCH, (20, 0), 20.0, 8.0, 90.0)
    formen = {k: v for k, v in ((l.name, l.konturen) for l in ex.export_inhalt(e, {}).weitere)}[ex.LAYER_FORMEN]
    sechs, lang = formen
    assert len(sechs.segmente) == 6 and not any(s.ist_bogen for s in sechs.segmente)
    assert _flaeche(kontur_abtasten(sechs)) == pytest.approx(math.sqrt(3) / 2 * 6.55 ** 2, rel=1e-9)
    assert sum(s.ist_bogen for s in lang.segmente) == 4 and len(lang.segmente) == 6   # zwei Halbkreise aus 4 Vierteln
    p = kontur_abtasten(lang, 0.05)
    assert p[:, 1].max() - p[:, 1].min() == pytest.approx(20.0, abs=1e-6)       # um 90° gedreht
    assert _flaeche(p) == pytest.approx(12 * 8 + math.pi * 16, rel=1e-3)


def test_koerper_flaechen_der_neuen_formen():
    bd = pytest.importorskip("build123d")
    from werkzeugkontur.einsatz import _form_flaeche
    s = _frei(em.FORM_SECHSKANT, 6.55, drehung=10.0, mitte=(5.0, -3.0))
    flaeche = _form_flaeche(s)
    assert flaeche.area == pytest.approx(math.sqrt(3) / 2 * 6.55 ** 2, rel=1e-6)
    # dieselben Ecken wie der Umriss der Draufsicht
    ecken = sorted((round(v.X, 6), round(v.Y, 6)) for v in flaeche.vertices())
    umriss = s.umriss(schritt_mm=1e6)
    assert ecken == sorted((round(x, 6), round(y, 6)) for x, y in umriss[::len(umriss) // 6])
    l = _frei(em.FORM_LANGLOCH, 8.0, 20.0)                              # stehendes Langloch mit echten Bögen
    fl = _form_flaeche(l)
    bb = fl.bounding_box()
    assert (bb.size.X, bb.size.Y) == pytest.approx((8.0, 20.0), abs=1e-6)
    assert fl.area == pytest.approx(12 * 8 + math.pi * 16, rel=1e-6)
    assert isinstance(fl, bd.Face)


def test_sechskant_frei_im_koerper_mit_fase():
    pytest.importorskip("build123d")
    from werkzeugkontur.einsatz import einsatz_koerper
    e = Einsatz(breite=2, tiefe=1, hoehe=4, groesse_automatisch=False)
    em.raster_anlegen(e, {}, em.FORM_SECHSKANT, 6.35, spalten=3)
    ohne = Einsatz(breite=2, tiefe=1, hoehe=4, groesse_automatisch=False)
    k, k0 = einsatz_koerper(e, {}), einsatz_koerper(ohne, {})
    # drei Löcher 6,55 SW und 10 mm tief, oben mit Fase: Volumen etwas über 3 × Fläche × Tiefe
    loch = math.sqrt(3) / 2 * 6.55 ** 2 * em.FORM_TIEFE_FREI_MM
    assert 3 * loch < k0.teil.volume - k.teil.volume < 3 * loch * 1.15


# Raster

def test_raster_mitten_und_reihenfolge():
    m = em.raster_mitten(3, 2, 10.0, 5.0, (1.0, 2.0))
    assert m == [(-9.0, 4.5), (1.0, 4.5), (11.0, 4.5), (-9.0, -0.5), (1.0, -0.5), (11.0, -0.5)]


def test_raster_anlegen_mit_spiel_und_abstand():
    e = Einsatz(breite=3, tiefe=1, groesse_automatisch=False)
    neu = em.raster_anlegen(e, {}, em.FORM_SECHSKANT, 6.35, spalten=10, reihen=1)
    assert len(neu) == 10 and len(e.formen) == 10 and all(p is None for _f, p in neu)
    assert {f.breite_mm for f in e.formen} == {6.55} and {f.laenge_mm for f in e.formen} == {6.55}
    xs = [f.x_mm for f in e.formen]
    assert np.diff(xs) == pytest.approx([6.55 + e.steg_mm] * 9) and sum(xs) == pytest.approx(0, abs=1e-9)
    # Langloch 2 × 3 mit eigenem Abstand, Spiel 0
    e2 = Einsatz(breite=3, tiefe=3)
    em.raster_anlegen(e2, {}, em.FORM_LANGLOCH, 20.0, 8.0, 2, 3, 25.0, 12.0, 0.0, (5.0, 0.0))
    assert sorted({f.x_mm for f in e2.formen}) == [-7.5, 17.5] and sorted({f.y_mm for f in e2.formen}) == [-12, 0, 12]
    assert {(f.breite_mm, f.laenge_mm) for f in e2.formen} == {(20.0, 8.0)}
    with pytest.raises(ValueError):
        em.raster_anlegen(e2, {}, em.FORM_KREIS, 5.0, spalten=0)
    with pytest.raises(ValueError):
        em.raster_anlegen(e2, {}, "achteck", 5.0)


def test_raster_mitte_neben_dem_inhalt():
    bib = _bib()
    e = Einsatz(breite=4, tiefe=2, werkzeuge=[Platzierung("stab", 0.0, 0.0)])
    assert em.raster_mitte_vorschlagen(Einsatz(), bib, 50, 10) == (0.0, 0.0)
    x, y = em.raster_mitte_vorschlagen(e, bib, 50, 10)
    assert x == pytest.approx(50 + e.offset_mm + e.steg_mm + 25) and y == pytest.approx(0, abs=1e-9)
    # dort angelegt hängt keine Form am Stab, und es gibt keinen Steg-Befund zum Stab
    em.raster_anlegen(e, bib, em.FORM_KREIS, 6.0, spalten=4, mitte=(x, y))
    assert len(e.formen) == 4 and e.werkzeuge[0].formen == []
    em.groesse_anpassen(e, bib)
    assert not [b for b in em.pruefen(e, bib) if b.art in ("steg", "wand", "ausserhalb")]


# Designer

def test_tasten_und_knoepfe_fuer_langloch_und_sechskant(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    app.processEvents()
    v = a.draufsicht
    assert a.aktion_langloch.shortcut().toString() == "O" and a.aktion_sechskant.shortcut().toString() == "H"
    QTest.keyClick(v, Qt.Key_H)
    assert v.form_modus == em.FORM_SECHSKANT and a.knoepfe_form[em.FORM_SECHSKANT].isChecked()
    punkt = _mm(v, 30, 20)                                           # Klick: 1/4"-Bit
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    f = a.einsatz.formen[0]
    assert (f.art, f.breite_mm, f.laenge_mm) == (em.FORM_SECHSKANT, em.FORM_SECHSKANT_MM, em.FORM_SECHSKANT_MM)
    assert a.label_form.text() == "Freier Sechskant" and a.label_form_masse.text() == "SW"
    assert a.feld_form_drehung.isEnabled() and not a.feld_form_laenge.isEnabled()
    # ein Maß: Zeile „Länge“ samt Beschriftung ausgeblendet (Block 132 Spur C)
    assert a.feld_form_laenge.isHidden() and a.label_form_laenge.isHidden()
    assert sorted(g.art for g in v.form_griffe()) == ["drehen", "groesse", "mitte"]
    assert a.form_setzen(f.id, "breite_mm", 8.0) and a.einsatz.formen[0].laenge_mm == 8.0
    # Langloch aufziehen von Ecke zu Ecke
    QTest.keyClick(v, Qt.Key_O)
    assert v.form_modus == em.FORM_LANGLOCH
    _ziehen(v, _mm(v, -40, -10), _mm(v, -20, -2))
    g = a.einsatz.formen[1]
    assert g.art == em.FORM_LANGLOCH and (g.breite_mm, g.laenge_mm) == pytest.approx((20, 8), abs=1.0)
    assert a.label_form.text() == "Freies Langloch" and a.feld_form_laenge.isEnabled()
    assert not a.feld_form_laenge.isHidden() and not a.label_form_laenge.isHidden()
    assert not a.feld_form_radius.isEnabled() and not a.schalter_form_gleich.isEnabled()
    assert a.feld_form_radius.value() == pytest.approx(g.laenge_mm / 2, abs=0.05)


def test_raster_im_designer_ein_schritt(ansicht):
    a = ansicht
    gesehen = []

    def abfrage(werte):
        gesehen.append(dict(werte))
        return dict(werte)                                           # Vorgaben unverändert übernehmen
    a.raster_abfrage = abfrage
    schritte = len(a.verlauf._zurueck)
    ids = a.raster_dialog()
    assert gesehen[0]["art"] == em.FORM_SECHSKANT and gesehen[0]["breite_mm"] == em.FORM_SECHSKANT_MM
    assert gesehen[0]["spalten"] == 10 and gesehen[0]["reihen"] == 1 and gesehen[0]["spiel_mm"] == 0.2
    assert len(ids) == 10 and len(a.einsatz.formen) == 10 and len(a.verlauf._zurueck) == schritte + 1
    assert {f.breite_mm for f in a.einsatz.formen} == {6.55} and a.form_gewaehlt == ids[0]
    assert "Raster angelegt: 10 × 1 Sechskant, Schlüsselweite 6,55 mm" in a.letzte_meldung
    assert a.einsatz.breite == 3                                     # Größe automatisch: 83,5 mm plus zwei Stege
    assert not [b for b in a.befunde if b.art in ("steg", "wand", "ausserhalb")]
    schritt = a.rueckgaengig()
    assert schritt.name == "Raster 10 × 1 Sechskant" and a.einsatz.formen == []
    a.wiederholen()
    assert len(a.einsatz.formen) == 10
    a.raster_abfrage = lambda _w: None                               # Abbrechen ändert nichts
    assert a.raster_dialog() == [] and len(a.einsatz.formen) == 10


def test_raster_dialog_werte_und_text(app):
    from werkzeugkontur.gui_einsatz import RasterDialog, raster_text
    d = RasterDialog(None, {"art": em.FORM_SECHSKANT, "breite_mm": 6.35, "spiel_mm": 0.2, "spalten": 10,
                            "reihen": 1, "steg_mm": 2.0})
    w = d.werte()
    assert w == {"art": em.FORM_SECHSKANT, "breite_mm": 6.35, "laenge_mm": None, "spiel_mm": 0.2, "spalten": 10,
                 "reihen": 1, "steg_mm": 2.0, "farbiger_boden": False}
    assert not d.feld_laenge.isEnabled() and d.label_breite.text() == "Schlüsselweite"
    assert d.label_ergebnis.text() == raster_text(w)
    assert raster_text(w).startswith("10 × 1 Sechskant, Schlüsselweite 6,55 mm mit Spiel, Mittenabstand 8,55 mm")
    d.auswahl_art.setCurrentIndex(d.auswahl_art.findData(em.FORM_LANGLOCH))
    d.feld_laenge.setValue(4.0)
    d.feld_reihen.setValue(2)
    assert d.feld_laenge.isEnabled() and d.werte()["laenge_mm"] == 4.0
    assert "6,55 × 4,2 mm mit Spiel, Mittenabstand 8,55 × 6,2 mm" in d.label_ergebnis.text()
