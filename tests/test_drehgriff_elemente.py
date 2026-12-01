# SPDX-License-Identifier: GPL-3.0-or-later
"""Drehgriff an eingefügten Elementen (S95, Block 127): Formen, Texte, Codes und Griffmulden drehen am gezeichneten
Griff (Knauf mit Stiel), offene Hand darüber, geschlossene beim Ziehen, Griff vor „neues Element anlegen“."""

import math

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment


def _rechteck(b: float, h: float) -> Kontur:
    p = [(0.0, 0.0), (b, 0.0), (b, h), (0.0, h)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ansicht(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Haupt" / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    f.show()
    a.schalter_groesse.setChecked(False)
    a.feld_breite.setValue(4)
    a.feld_tiefe.setValue(3)
    app.processEvents()
    yield a
    f.close()


def _maus(v, art, punkt, gedrueckt=Qt.LeftButton, taste=Qt.LeftButton):
    QApplication.sendEvent(v.viewport(), QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)),
                                                     taste, gedrueckt, Qt.NoModifier))


def _ziehen(v, start, ziel, schritte=6):
    start, ziel = QPointF(start), QPointF(ziel)
    _maus(v, QEvent.MouseButtonPress, start)
    for i in range(1, schritte + 1):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * (i / schritte))
    _maus(v, QEvent.MouseButtonRelease, ziel, Qt.NoButton)


def _bewegen(v, punkt):
    _maus(v, QEvent.MouseMove, punkt, Qt.NoButton, Qt.NoButton)


def _gezeichnet(v, g) -> QPointF:
    """Mitte des gezeichneten Griffs im Viewport, aus seiner shape() (nicht aus pos() oder den Hilfsfunktionen)."""
    return g.deviceTransform(v.viewportTransform()).map(g.shape().boundingRect().center())


def _drehgriff(griffe):
    return next(g for g in griffe if g.art == "drehen")


def _nach(v, mitte_mm, punkt, grad):
    """Punkt `punkt` (Viewport) um die Mitte (mm, Bin) um `grad` gegen den Uhrzeigersinn gedreht."""
    m = v.mapFromScene(QPointF(mitte_mm[0], -mitte_mm[1]))
    d = QPointF(punkt) - QPointF(m)
    r = math.radians(-grad)                    # Viewport: y nach unten
    return QPointF(m) + QPointF(d.x() * math.cos(r) - d.y() * math.sin(r), d.x() * math.sin(r) + d.y() * math.cos(r))


def _form(a, id):
    return next(f for f in a.einsatz.formen if f.id == id)


def test_form_dreht_am_gezeichneten_griff(ansicht, app):
    a = ansicht
    id = a.form_anlegen(em.FORM_RECHTECK, (-40, 40), 30, 10)
    app.processEvents()
    v = a.draufsicht
    g = _drehgriff(v.form_griffe())
    p = _gezeichnet(v, g)
    assert (v.form_griff_punkt("drehen") - p).manhattanLength() < 1.5       # Hilfsfunktion zeigt, was gezeichnet ist
    # der Knauf sitzt über der Form (am Stiel), nicht rechts daneben
    m = v.mapFromScene(QPointF(-40, -40))
    assert abs(p.x() - m.x()) < 1.5 and p.y() < m.y()
    _ziehen(v, p, _nach(v, (-40, 40), p, -90))
    assert _form(a, id).drehung_grad == pytest.approx(270.0)
    assert a.rueckgaengig().name == "Form drehen"


def test_text_und_code_drehen_am_gezeichneten_griff(ansicht, app):
    a = ansicht
    a.hinzufuegen("stab")
    id = a.text_anlegen((45, 40), "Fach")
    app.processEvents()
    v = a.draufsicht
    t = next(b for b in a.einsatz.beschriftungen if b.id == id)
    mitte = (t.x_mm, t.y_mm)
    p = _gezeichnet(v, _drehgriff(v.text_griffe()))
    _ziehen(v, p, _nach(v, mitte, p, 90))
    assert next(b for b in a.einsatz.beschriftungen if b.id == id).drehung_grad == pytest.approx(90.0)
    cid = a.code_anlegen((0, 22))
    assert cid is not None
    app.processEvents()
    item = v.textitem(cid)                                   # am Stab verankert: Mitte aus der Szene
    m = item.mapToScene(item.mitte)
    p = _gezeichnet(v, _drehgriff(v.text_griffe()))
    _ziehen(v, p, _nach(v, (m.x(), -m.y()), p, -90))
    assert v.textitem(cid).drehung == pytest.approx(270.0)
    a.rueckgaengig()
    app.processEvents()
    assert v.textitem(cid).drehung == pytest.approx(0.0)


def test_mulde_dreht_um_ihre_mitte(ansicht, app):
    a = ansicht
    id = a.mulde_anlegen((-20, -40), (20, -40))
    app.processEvents()
    v = a.draufsicht
    arten = sorted(g.art for g in v.mulden_griffe())
    assert arten == ["a", "b", "drehen", "mitte"]
    p = _gezeichnet(v, _drehgriff(v.mulden_griffe()))
    m = v.mapFromScene(QPointF(0, 40))
    assert abs(p.x() - m.x()) < 1.5 and p.y() < m.y()                    # über der Achse
    schritte = len(a.verlauf._zurueck)
    _ziehen(v, p, _nach(v, (0, -40), p, 90))                             # nach links: +90°
    g = next(x for x in a.einsatz.mulden if x.id == id)
    assert (g.x1_mm, g.y1_mm, g.x2_mm, g.y2_mm) == pytest.approx((0, -60, 0, -20), abs=0.05)
    assert len(a.verlauf._zurueck) == schritte + 1 and a.rueckgaengig().name == "Griffmulde drehen"
    g = next(x for x in a.einsatz.mulden if x.id == id)
    assert (g.x1_mm, g.y1_mm, g.x2_mm, g.y2_mm) == pytest.approx((-20, -40, 20, -40), abs=0.05)


def test_runde_mulde_ohne_drehgriff(ansicht, app):
    a = ansicht
    a.mulde_anlegen((30, -40), (30, -40))
    app.processEvents()
    assert sorted(g.art for g in a.draufsicht.mulden_griffe()) == ["a", "b", "mitte"]


def test_zeiger_offene_und_geschlossene_hand(ansicht, app):
    a = ansicht
    a.form_anlegen(em.FORM_RECHTECK, (-40, 40), 30, 10)
    app.processEvents()
    v = a.draufsicht
    g = _drehgriff(v.form_griffe())
    assert g.cursor().shape() == Qt.OpenHandCursor
    p = _gezeichnet(v, g)
    _bewegen(v, p)
    assert v.viewport().cursor().shape() == Qt.OpenHandCursor
    _maus(v, QEvent.MouseButtonPress, p)
    assert v.viewport().cursor().shape() == Qt.ClosedHandCursor
    _maus(v, QEvent.MouseMove, p + QPointF(10, 0))
    assert v.viewport().cursor().shape() == Qt.ClosedHandCursor
    _maus(v, QEvent.MouseButtonRelease, p + QPointF(10, 0), Qt.NoButton)
    assert v.viewport().cursor().shape() != Qt.ClosedHandCursor
    _bewegen(v, v.mapFromScene(QPointF(60, 45)))                          # leere Fläche: kein Griffzeiger
    assert v.viewport().cursor().shape() not in (Qt.OpenHandCursor, Qt.ClosedHandCursor)


@pytest.mark.parametrize("modus", ["kreis", "text", "mulde"])
def test_griff_vor_neuem_element_im_modus(ansicht, app, modus):
    a = ansicht
    id = a.form_anlegen(em.FORM_RECHTECK, (-40, 40), 30, 10)
    app.processEvents()
    v = a.draufsicht
    getattr(a, f"aktion_{modus}").trigger()
    app.processEvents()
    assert a.form_gewaehlt == id and v.form_griffe()
    vorher = (len(a.einsatz.formen), len(a.einsatz.beschriftungen), len(a.einsatz.mulden))
    p = _gezeichnet(v, _drehgriff(v.form_griffe()))
    _bewegen(v, p)
    assert v.viewport().cursor().shape() == Qt.OpenHandCursor               # Griffzeiger statt Kreuz
    _ziehen(v, p, _nach(v, (-40, 40), p, -90))
    assert _form(a, id).drehung_grad == pytest.approx(270.0)
    assert (len(a.einsatz.formen), len(a.einsatz.beschriftungen), len(a.einsatz.mulden)) == vorher
    _bewegen(v, v.mapFromScene(QPointF(60, 45)))                          # neben dem Griff: wieder der Moduszeiger
    assert v.viewport().cursor().shape() in (Qt.CrossCursor, Qt.IBeamCursor)


def test_alle_griffe_sitzen_wo_sie_gezeichnet_sind(ansicht, app):
    """Der alte Fehler (18 px Versatz) traf auch Größen- und Linienpunktgriffe: gezeichnet = Testhilfe = Treffer."""
    a = ansicht
    id = a.form_anlegen(em.FORM_RECHTECK, (-40, 40), 30, 10)
    app.processEvents()
    v = a.draufsicht
    for g in v.form_griffe():
        assert (_gezeichnet(v, g) - v.form_griff_punkt(g.art)).manhattanLength() < 1.0, g.art
    p = _gezeichnet(v, next(g for g in v.form_griffe() if g.art == "groesse"))
    _ziehen(v, p, p + (v.mapFromScene(QPointF(5, -5)) - v.mapFromScene(QPointF(0, 0))))
    f = _form(a, id)
    assert (f.breite_mm, f.laenge_mm) == pytest.approx((40, 20), abs=1.0)
    a.text_anlegen((45, 40), "Fach")
    app.processEvents()
    for g in v.text_griffe():
        assert (_gezeichnet(v, g) - v.text_griff_punkt(g.art)).manhattanLength() < 1.0, g.art
    a.hinzufuegen("stab")
    a.linie_anlegen([(0, -20), (0, 20)])                               # quer durch den Stab
    app.processEvents()
    assert v.linien_griffe()
    for g in v.linien_griffe():
        assert (_gezeichnet(v, g) - v.linien_griff_punkt(g.index)).manhattanLength() < 1.0


# Pixelvergleich (Fable, Block 127): die Mitte des tatsächlich gezeichneten Griffs aus grab(), nicht aus shape()

def _bild(v):
    import numpy as np
    from PySide6.QtGui import QImage
    bild = v.viewport().grab().toImage().convertToFormat(QImage.Format_RGB32)
    breite, hoehe = bild.width(), bild.height()
    zeile = bild.bytesPerLine()
    roh = np.frombuffer(bytes(bild.constBits())[:zeile * hoehe], dtype=np.uint8).reshape(hoehe, zeile)
    return roh[:, :breite * 4].reshape(hoehe, breite, 4)[:, :, :3].copy()


def _pixelmitte(v, g) -> QPointF:
    """Viewport mit und ohne diesen Griff (alle anderen Griffe ausgeblendet) vergleichen; beim Drehgriff zählt nur
    der Knauf am Ende des Stiels."""
    import numpy as np
    from werkzeugkontur.gui_einsatz import GRIFF_RADIUS_PX, MuldenGriff
    andere = [x for x in v.szene.items() if isinstance(x, MuldenGriff) and x is not g and x.isVisible()]
    for x in andere:
        x.hide()
    try:
        mit = _bild(v)
        g.hide()
        ohne = _bild(v)
        g.show()
    finally:
        for x in andere:
            x.show()
    ys, xs = np.nonzero(np.any(mit != ohne, axis=2))
    assert len(xs) > 10, g.art
    if g.art == "drehen":
        weit = xs * g.richtung.x() + ys * g.richtung.y()
        knauf = weit >= weit.max() - (2 * GRIFF_RADIUS_PX + 3)
        xs, ys = xs[knauf], ys[knauf]
    return QPointF(xs.mean() + 0.5, ys.mean() + 0.5)


def _pruefe_pixel(v, griffe, unter):
    for g in griffe:
        p = _pixelmitte(v, g)
        q = v._griff_px(g)
        assert math.hypot(p.x() - q.x(), p.y() - q.y()) <= 1.0, (g.art, p, q)
        assert unter(p) is g, g.art                                       # Klick dort trifft genau diesen Griff


def test_pixel_form_und_gedrehte_form(ansicht, app):
    a = ansicht
    id = a.form_anlegen(em.FORM_RECHTECK, (-40, 40), 30, 10)
    app.processEvents()
    v = a.draufsicht
    _pruefe_pixel(v, v.form_griffe(), v._formgriff_unter)
    p = _gezeichnet(v, _drehgriff(v.form_griffe()))
    _ziehen(v, p, _nach(v, (-40, 40), p, 40))
    app.processEvents()
    assert _form(a, id).drehung_grad == pytest.approx(40.0)
    _pruefe_pixel(v, v.form_griffe(), v._formgriff_unter)


def test_pixel_text(ansicht, app):
    a = ansicht
    a.text_anlegen((45, 40), "Fach")
    app.processEvents()
    v = a.draufsicht
    _pruefe_pixel(v, v.text_griffe(), v._textgriff_unter)


def test_pixel_kleine_mulde_bei_kleinem_zoom(ansicht, app):
    from werkzeugkontur import gui_ansicht
    a = ansicht
    a.mulde_anlegen((30, -40), (34, -40))                                  # kurz: Spitzen rücken hinaus
    app.processEvents()
    v = a.draufsicht
    gui_ansicht.zoomen(v, 0.3)
    app.processEvents()
    assert any(g.versatz_px().manhattanLength() > 0.5 for g in v.mulden_griffe() if g.art in ("a", "b"))
    _pruefe_pixel(v, v.mulden_griffe(), v._muldengriff_unter)
