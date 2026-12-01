# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 30: Feinschliff, Eckpunkte der fertigen Kontur von Hand ziehen (F59)."""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import ezdxf
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from werkzeugkontur import pipeline
from werkzeugkontur.geometrie import (
    Kontur, Segment, abmessungen, kontur_abtasten, kontur_gueltig, mm_nach_px, punkt_einfuegen, punkt_entfernen,
    punkt_verschieben, segment_bei,
)
from werkzeugkontur.gui import Hauptfenster, Modus
from werkzeugkontur.pipeline import Handkontur, punkt_im_werkzeug


def _quadrat(kante: float = 10.0) -> Kontur:
    ecken = [(0.0, 0.0), (kante, 0.0), (kante, kante), (0.0, kante)]
    return Kontur([Segment(ecken[i], ecken[(i + 1) % 4]) for i in range(4)])


# Geometrie

def test_punkt_verschieben_zieht_beide_segmente_mit():
    k = punkt_verschieben(_quadrat(), 2, (12.0, 13.0))
    assert k.segmente[2].start == (12.0, 13.0) and k.segmente[1].ende == (12.0, 13.0)
    assert _quadrat().segmente[2].start == (10.0, 10.0)            # Original unverändert


def test_punkt_einfuegen_und_entfernen_auf_gerade():
    k = punkt_einfuegen(_quadrat(), 0, (4.0, 0.7))                 # neben der Unterkante: auf sie projiziert
    assert len(k.segmente) == 5 and k.segmente[1].start == pytest.approx((4.0, 0.0))
    assert punkt_entfernen(k, 1).punkte.tolist() == _quadrat().punkte.tolist()
    dreieck = punkt_entfernen(_quadrat(), 0)
    assert len(dreieck.segmente) == 3 and len(punkt_entfernen(dreieck, 0).segmente) == 3   # mindestens drei


def test_punkt_einfuegen_auf_bogen_bleibt_auf_dem_kreis():
    # Halbkreis von (10, 0) nach (-10, 0) um den Ursprung, gegen den Uhrzeigersinn (Bulge 1 = 180°)
    bogen = Segment((10.0, 0.0), (-10.0, 0.0), 1.0)
    k = Kontur([bogen, Segment((-10.0, 0.0), (10.0, 0.0))])
    neu = punkt_einfuegen(k, 0, (7.0, 7.5))
    m = neu.segmente[0].ende
    assert math.hypot(*m) == pytest.approx(10.0) and math.degrees(math.atan2(m[1], m[0])) == pytest.approx(
        math.degrees(math.atan2(7.5, 7.0)))
    w1, w2 = (4 * math.atan(s.bulge) for s in neu.segmente[:2])
    assert w1 > 0 and w2 > 0 and w1 + w2 == pytest.approx(math.pi)
    # die abgetastete Kontur bleibt gleich
    vorher, nachher = kontur_abtasten(k, 0.1), kontur_abtasten(neu, 0.1)
    assert np.abs(np.hypot(*nachher[nachher[:, 1] > 1e-6].T) - 10.0).max() < 1e-6
    assert len(vorher) > 10
    assert segment_bei(neu, (0.0, -0.3)) == (2, pytest.approx(0.3))


def test_kontur_gueltig_erkennt_selbstschnitt():
    assert kontur_gueltig(_quadrat())
    assert not kontur_gueltig(punkt_verschieben(_quadrat(), 2, (5.0, -5.0)))    # Achterschleife


# Pipeline

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    yield f
    f.close()


def _rechter_punkt(fenster) -> tuple[int, float, float]:
    """Index und Bildposition des Eckpunkts ganz rechts im gewählten Werkzeug."""
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    px = mm_nach_px(w.kontur.punkte, fenster._bild_hoehe())
    i = int(np.argmax(px[:, 0]))
    return i, float(px[i, 0]), float(px[i, 1])


def _feinschliff(fenster, bild):
    fenster.bild_laden(bild)
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    assert fenster.auswahl == 0                                     # einziges Werkzeug gleich gewählt
    return fenster.ergebnis.werkzeuge[0]


def test_analysieren_nimmt_handkontur(beispielbild_pfad):
    v = pipeline.vorbereiten(beispielbild_pfad)
    e = pipeline.Einstellungen()
    w = pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    hand = punkt_verschieben(w.kontur, 0, (w.kontur.punkte[0][0] + 20, w.kontur.punkte[0][1]))
    v.handkonturen.append(Handkontur(punkt_im_werkzeug(w.werkzeug.aussen), hand))
    e.offset_mm = 1.0                                               # spätere Regler ändern die Hand-Kontur nicht
    neu = pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    assert neu.hand is not None and neu.kontur == hand
    assert neu.abmessungen == abmessungen(kontur_abtasten(hand))
    assert pipeline.export_inhalt(pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB)).konturen[0] == hand


# Oberfläche

def test_modus_zeigt_marker_auf_der_fertigen_kontur(fenster, beispielbild_kopie):
    from werkzeugkontur.bausteine import Ziehpunkt
    w = _feinschliff(fenster, beispielbild_kopie)
    assert fenster.ergebnis.stufe is pipeline.Stufe.FEIN
    marker = [i for i in fenster.vorschau.szene.items() if isinstance(i, Ziehpunkt)]
    assert len(marker) == len(w.kontur.segmente) > 10
    assert fenster.hinweis_feinschliff.isVisibleTo(fenster) and not fenster.knopf_kontur_zuruecksetzen.isEnabled()
    fenster.modus_setzen(Modus.ZEIGER)                              # „Fertig“: Marker weg
    assert not [i for i in fenster.vorschau.szene.items() if isinstance(i, Ziehpunkt)]
    assert not fenster.hinweis_feinschliff.isVisibleTo(fenster)


def test_punkt_ziehen_bleibt_ueber_neurechnen_export_und_verlauf(fenster, beispielbild_kopie, tmp_path):
    w = _feinschliff(fenster, beispielbild_kopie)
    umfang = w.abmessungen.laenge_mm + w.abmessungen.breite_mm
    i, x, y = _rechter_punkt(fenster)
    assert fenster.feinschliff_treffer(x + 3, y, 8) == i and fenster.feinschliff_treffer(x + 30, y, 8) is None
    fenster.feinschliff_ziehen(i, x + 100, y)                       # 10 mm nach außen
    assert fenster.vorbereitet.handkonturen == []                   # erst beim Loslassen
    fenster.feinschliff_loslassen()
    w = fenster.ergebnis.werkzeuge[0]
    ziel = tuple(w.kontur.punkte[i])
    assert w.hand is not None and len(fenster.vorbereitet.handkonturen) == 1
    assert w.abmessungen.laenge_mm + w.abmessungen.breite_mm > umfang + 5   # Maße folgen
    assert "von Hand" in fenster.liste_werkzeuge.item(0).text()
    assert fenster.knopf_kontur_zuruecksetzen.isEnabled()

    fenster.feld_offset.setValue(1.0)                               # Regler und Neurechnen ändern sie nicht
    fenster.erkennung_starten()
    assert tuple(fenster.ergebnis.werkzeuge[0].kontur.punkte[i]) == ziel

    pfad = fenster.exportieren({"dxf": tmp_path / "hand.dxf"})[0]
    punkte = [p[:2] for p in ezdxf.readfile(pfad).modelspace().query("LWPOLYLINE")[0].get_points("xy")]
    assert any(np.allclose(p, ziel) for p in punkte)

    fenster.rueckgaengig()                                          # Offset
    fenster.rueckgaengig()                                          # Punkt
    assert fenster.vorbereitet.handkonturen == [] and fenster.ergebnis.werkzeuge[0].hand is None
    fenster.wiederholen()
    assert tuple(fenster.ergebnis.werkzeuge[0].kontur.punkte[i]) == ziel


def test_selbstschnitt_wird_abgelehnt(fenster, beispielbild_kopie):
    _feinschliff(fenster, beispielbild_kopie)
    i, x, y = _rechter_punkt(fenster)
    fenster.feinschliff_ziehen(i, x - 2500, y + 600)                # quer über das ganze Werkzeug
    fenster.feinschliff_loslassen()
    assert fenster.vorbereitet.handkonturen == []
    assert "kreuzen" in fenster.statusBar().currentMessage()


def test_einfuegen_entfernen_und_kontur_zuruecksetzen(fenster, beispielbild_kopie):
    w = _feinschliff(fenster, beispielbild_kopie)
    n = len(w.kontur.segmente)
    a, b = mm_nach_px(w.kontur.punkte[:2], fenster._bild_hoehe())
    mitte = (a + b) / 2
    fenster.feinschliff_einfuegen(float(mitte[0]), float(mitte[1]), 8)
    assert len(fenster.ergebnis.werkzeuge[0].kontur.segmente) == n + 1
    fenster.feinschliff_einfuegen(float(mitte[0]) + 500, float(mitte[1]) + 500, 8)    # weit weg: nichts
    assert len(fenster.ergebnis.werkzeuge[0].kontur.segmente) == n + 1
    fenster.feinschliff_entfernen(float(a[0]), float(a[1]), 8)
    assert len(fenster.ergebnis.werkzeuge[0].kontur.segmente) == n
    fenster.knopf_kontur_zuruecksetzen.click()
    assert fenster.vorbereitet.handkonturen == [] and fenster.ergebnis.werkzeuge[0].hand is None
    assert len(fenster.ergebnis.werkzeuge[0].kontur.segmente) == n
    fenster.rueckgaengig()                                          # Zurücksetzen der Kontur rückgängig
    assert len(fenster.vorbereitet.handkonturen) == 1


def test_alles_zuruecksetzen_nimmt_feinschliff_mit(fenster, beispielbild_kopie):
    _feinschliff(fenster, beispielbild_kopie)
    i, x, y = _rechter_punkt(fenster)
    fenster.feinschliff_ziehen(i, x + 50, y)
    fenster.feinschliff_loslassen()
    fenster.alles_zuruecksetzen()
    assert fenster.vorbereitet.handkonturen == [] and fenster.ergebnis.werkzeuge[0].hand is None
    fenster.rueckgaengig()
    assert len(fenster.vorbereitet.handkonturen) == 1 and fenster.ergebnis.werkzeuge[0].hand is not None


def _maus(fenster, art, x, y, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton):
    view = fenster.vorschau
    pos = QPointF(view.mapFromScene(QPointF(x, y)))
    ereignis = QMouseEvent(art, pos, view.viewport().mapToGlobal(pos), knopf, gedrueckt, Qt.NoModifier)
    QApplication.sendEvent(view.viewport(), ereignis)


def test_ziehen_mit_der_maus(fenster, beispielbild_kopie, app):
    fenster.resize(1440, 900)
    fenster.show()
    app.processEvents()
    _feinschliff(fenster, beispielbild_kopie)
    app.processEvents()
    i, x, y = _rechter_punkt(fenster)
    schritt = 40 / fenster.vorschau.transform().m11()               # 40 Bildschirmpixel
    _maus(fenster, QEvent.MouseButtonPress, x, y)
    assert fenster.vorschau._zug_index == i
    _maus(fenster, QEvent.MouseMove, x + schritt, y)
    _maus(fenster, QEvent.MouseButtonRelease, x + schritt, y, gedrueckt=Qt.NoButton)
    assert fenster.vorschau._zug_index is None
    px = mm_nach_px(fenster.ergebnis.werkzeuge[0].kontur.punkte, fenster._bild_hoehe())[i]
    assert px[0] == pytest.approx(x + schritt, abs=2 * schritt / 40 + 1)
    # Klick daneben aufs Papier ändert die Auswahl nicht, Esc beendet den Modus
    _maus(fenster, QEvent.MouseButtonPress, 50, 50)
    _maus(fenster, QEvent.MouseButtonRelease, 50, 50, gedrueckt=Qt.NoButton)
    assert fenster.auswahl == 0
    fenster.knopf_feinschliff_fertig.click()
    assert fenster.vorschau.modus is Modus.ZEIGER
