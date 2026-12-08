# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 30: Feinschliff, Eckpunkte der fertigen Kontur von Hand ziehen (F59)."""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import ezdxf
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from werkzeugkontur import pipeline
from werkzeugkontur.geometrie import (
    Kontur, Segment, abmessungen, bogenmitte, kontur_abtasten, kontur_gueltig, mm_nach_px, punkt_einfuegen,
    punkt_entfernen, punkt_verschieben, segment_bei, segment_biegen, segment_gerade,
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


# Bögen von Hand (Block 145)

def _tangentenwinkel(s: Segment, am_ende: bool) -> float:
    sehne = math.atan2(s.ende[1] - s.start[1], s.ende[0] - s.start[0])
    halb = 2 * math.atan(s.bulge)
    return sehne + (halb if am_ende else -halb)


def _knick(w1: float, w2: float) -> float:
    return abs((w1 - w2 + math.pi) % (2 * math.pi) - math.pi)


def test_bogenmitte_und_vorzeichen_am_halbkreis():
    # (10, 0) nach (−10, 0) mit Bulge 1 läuft gegen den Uhrzeigersinn über (0, 10)
    assert bogenmitte(Segment((10.0, 0.0), (-10.0, 0.0), 1.0)) == pytest.approx((0.0, 10.0))
    assert bogenmitte(Segment((10.0, 0.0), (-10.0, 0.0))) == pytest.approx((0.0, 0.0))
    k, info = segment_biegen(Kontur([Segment((10.0, 0.0), (-10.0, 0.0)), Segment((-10.0, 0.0), (10.0, 0.0))]),
                             0, (0.0, 10.0))
    assert k.segmente[0].bulge == pytest.approx(1.0) and info.radius == pytest.approx(10.0)
    assert info.mitte == pytest.approx((0.0, 10.0)) and k.segmente[0].art == "bogen"


def test_segment_abstand_exakt_am_bogen():
    from werkzeugkontur.geometrie import segment_abstand
    bogen = Segment((10.0, 0.0), (-10.0, 0.0), 1.0)                          # obere Hälfte des Kreises um 0
    assert segment_abstand(bogen, (0.0, 12.0)) == pytest.approx(2.0)
    assert segment_abstand(bogen, (0.0, 3.0)) == pytest.approx(7.0)
    assert segment_abstand(bogen, (0.0, -12.0)) == pytest.approx(math.hypot(10.0, 12.0))   # unten: Endpunkte
    assert segment_abstand(Segment((10.0, 0.0), (-10.0, 0.0), -1.0), (0.0, -12.0)) == pytest.approx(2.0)
    assert segment_abstand(Segment((0.0, 0.0), (10.0, 0.0)), (13.0, 4.0)) == pytest.approx(5.0)


def test_biegen_geht_durch_den_zeigerpunkt():
    # Unterkante des Quadrats nach unten wölben, Zeiger seitlich versetzt
    k, info = segment_biegen(_quadrat(), 0, (3.0, -2.0))
    s = k.segmente[0]
    assert s.start == (0.0, 0.0) and s.ende == (10.0, 0.0) and s.bulge > 0     # rechts der Laufrichtung
    punkte = kontur_abtasten(Kontur([s, Segment(s.ende, s.start)]), 0.01)
    assert np.hypot(*(punkte - (3.0, -2.0)).T).min() < 0.02
    assert info.fang == "" and info.radius == pytest.approx(s.radius()) and kontur_gueltig(k)
    assert _quadrat().segmente[0].bulge == 0.0                                  # Original unverändert


def test_biegen_hoechstens_halbkreis():
    for zeiger in [(5.0, -9.0), (12.0, -0.5), (-3.0, -1.0)]:
        k, info = segment_biegen(_quadrat(), 0, zeiger, frei=True)
        assert abs(k.segmente[0].bulge) <= 1.0 + 1e-12
    k, info = segment_biegen(_quadrat(), 0, (5.0, -9.0))
    assert k.segmente[0].bulge == pytest.approx(1.0) and info.radius == pytest.approx(5.0)


def test_fang_gerade_und_alt_ohne_fang():
    k, info = segment_biegen(_quadrat(), 0, (4.0, -0.3), fang=0.5)
    assert k.segmente[0].bulge == 0.0 and info.fang == "gerade" and k.segmente[0].art == "gerade"
    k, info = segment_biegen(_quadrat(), 0, (4.0, -0.3), fang=0.5, frei=True)
    assert k.segmente[0].bulge != 0.0 and info.fang == ""


def test_fang_tangente_schliesst_knickfrei_an():
    # Rechteck mit einem Bogen als linker Seite; die Unterkante soll knickfrei daran anschließen
    ecken = [(0.0, 0.0), (20.0, 0.0), (20.0, 10.0), (0.0, 10.0)]
    k = Kontur([Segment(ecken[i], ecken[(i + 1) % 4]) for i in range(4)])
    k.segmente[3] = Segment((0.0, 10.0), (0.0, 0.0), 0.3)                       # nach links gewölbt
    tangente_davor = _tangentenwinkel(k.segmente[3], am_ende=True)
    # Bulge, der genau tangential anschließt, und ein Zeiger knapp neben seiner Bogenmitte
    sehne = 0.0
    b = math.tan(2 * (((sehne - tangente_davor) + math.pi) % (2 * math.pi) - math.pi) / 4)
    mitte = bogenmitte(Segment((0.0, 0.0), (20.0, 0.0), b))
    neu, info = segment_biegen(k, 0, (mitte[0] + 0.1, mitte[1] + 0.2), fang=0.5)
    assert info.fang == "tangente" and info.anschluss == 0
    assert _knick(_tangentenwinkel(neu.segmente[3], True), _tangentenwinkel(neu.segmente[0], False)) < 1e-9
    # ohne Fang (Alt) nicht genau tangential
    frei, info = segment_biegen(k, 0, (mitte[0] + 0.1, mitte[1] + 0.2), fang=0.5, frei=True)
    assert info.fang == "" and _knick(_tangentenwinkel(frei.segmente[3], True),
                                      _tangentenwinkel(frei.segmente[0], False)) > 1e-3
    # Nachfolger: an die Gerade rechts (senkrecht) braucht es einen Halbkreis nach unten; der Vorgänger kommt schräg
    # herein, sein Anschluss (Bulge 0,618) liegt weit vom Zeiger
    viereck = Kontur([Segment((0.0, 0.0), (10.0, 0.0)), Segment((10.0, 0.0), (10.0, 10.0)),
                      Segment((10.0, 10.0), (-5.0, 10.0)), Segment((-5.0, 10.0), (0.0, 0.0))])
    neu, info = segment_biegen(viereck, 0, (5.0, -5.0), fang=0.5)
    assert info.fang == "tangente" and info.anschluss == 1 and neu.segmente[0].bulge == pytest.approx(1.0)
    assert _knick(_tangentenwinkel(neu.segmente[0], True), _tangentenwinkel(neu.segmente[1], False)) < 1e-9
    assert _knick(_tangentenwinkel(neu.segmente[3], True), _tangentenwinkel(neu.segmente[0], False)) > 0.1


def test_anschluss_ueber_einen_halbkreis_faengt_nicht():
    # spitzes Dreieck: knickfrei an beide Nachbarn bräuchte es Bulge 9,5 (337°)
    dreieck = Kontur([Segment((0.0, 0.0), (10.0, 0.0)), Segment((10.0, 0.0), (5.0, 1.0)),
                      Segment((5.0, 1.0), (0.0, 0.0))])
    b = math.tan((2 * (math.pi - math.atan2(1.0, 5.0))) / 4)
    assert b > 1.0
    zeiger = bogenmitte(Segment((0.0, 0.0), (10.0, 0.0), b))                   # liegt genau auf diesem Kreis
    neu, info = segment_biegen(dreieck, 0, zeiger, fang=0.5)
    assert info.fang == "" and neu.segmente[0].bulge == pytest.approx(1.0)


def test_tangentenfang_nur_auf_der_seite_des_zeigers():
    # (5, 5) liegt auf dem Kreis des tangentialen Halbkreises nach unten, aber über der Sehne: kein Fang
    k, info = segment_biegen(_quadrat(), 0, (5.0, 5.0), fang=0.5)
    assert info.fang == "" and k.segmente[0].bulge == pytest.approx(-1.0)


def test_segment_gerade():
    k, _info = segment_biegen(_quadrat(), 1, (13.0, 5.0))
    assert k.segmente[1].ist_bogen
    g = segment_gerade(k, 1)
    assert g.segmente[1].bulge == 0.0 and g.segmente[1].art == "gerade" and g == _quadrat()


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


# Bögen von Hand in der Oberfläche (Block 145)

def _langes_segment(fenster) -> tuple[int, np.ndarray, np.ndarray]:
    """Längstes gerades Segment des gewählten Werkzeugs: Index, Anfang und Ende in Bildpixeln."""
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    px = mm_nach_px(w.kontur.punkte, fenster._bild_hoehe())
    n = len(px)
    laengen = [np.hypot(*(px[(i + 1) % n] - px[i])) if not w.kontur.segmente[i].ist_bogen else 0.0 for i in range(n)]
    i = int(np.argmax(laengen))
    return i, px[i], px[(i + 1) % n]


def _bogenpunkte_px(fenster, s: Segment) -> np.ndarray:
    return mm_nach_px(kontur_abtasten(Kontur([s, Segment(s.ende, s.start)]), 0.05), fenster._bild_hoehe())


def _sichtbar(fenster, app):
    fenster.resize(1440, 900)
    fenster.show()
    app.processEvents()


def _maus_mod(fenster, art, x, y, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, mod=Qt.NoModifier):
    view = fenster.vorschau
    pos = QPointF(view.mapFromScene(QPointF(x, y)))
    ereignis = QMouseEvent(art, pos, view.viewport().mapToGlobal(pos), knopf, gedrueckt, mod)
    QApplication.sendEvent(view.viewport(), ereignis)


def _schritte(fenster) -> list[str]:
    return [s.name for s in fenster.verlauf._zurueck]


def _aussen(fenster, i: int, a: np.ndarray, b: np.ndarray, abstand_px: float) -> np.ndarray:
    """Punkt neben der Mitte des Segments, auf der Seite, auf der das gebogene Segment gültig bleibt."""
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    d = (b - a) / np.hypot(*(b - a))
    n = np.array([-d[1], d[0]])
    for vorzeichen in (1, -1):
        p = (a + b) / 2 + vorzeichen * abstand_px * n
        k, _info = segment_biegen(w.kontur, i, fenster._in_mm(*p), frei=True)
        if kontur_gueltig(k):
            return p
    raise AssertionError("keine Seite ohne Selbstschnitt")


def test_bogengriff_hover_biegen_rueckgaengig_wiederholen(fenster, beispielbild_kopie, app):
    from werkzeugkontur.bausteine import Bogengriff
    _sichtbar(fenster, app)
    _feinschliff(fenster, beispielbild_kopie)
    app.processEvents()
    i, a, b = _langes_segment(fenster)
    mitte = (a + b) / 2
    schirm = 1 / fenster.vorschau.transform().m11()                 # Bildpixel je Bildschirmpixel
    # Überfahren der Linie zeigt den Griff (Raute) nur in der Mitte dieses Segments
    d = (b - a) / np.hypot(*(b - a))
    neben = mitte + 0.25 * np.hypot(*(b - a)) * d
    _maus_mod(fenster, QEvent.MouseMove, *neben, knopf=Qt.NoButton, gedrueckt=Qt.NoButton)
    griffe = [g for g in fenster.vorschau.szene.items() if isinstance(g, Bogengriff) and g.isVisible()]
    assert len(griffe) == 1 and (griffe[0].pos().x(), griffe[0].pos().y()) == pytest.approx(tuple(mitte), abs=1e-6)
    assert fenster.vorschau.viewport().cursor().shape() == Qt.OpenHandCursor
    _maus_mod(fenster, QEvent.MouseMove, *mitte, knopf=Qt.NoButton, gedrueckt=Qt.NoButton)
    assert fenster.vorschau.viewport().cursor().shape() == Qt.PointingHandCursor
    # weit weg von der Linie: kein Griff
    _maus_mod(fenster, QEvent.MouseMove, 30, 30, knopf=Qt.NoButton, gedrueckt=Qt.NoButton)
    assert not [g for g in fenster.vorschau.szene.items() if isinstance(g, Bogengriff) and g.isVisible()]

    ziel = _aussen(fenster, i, a, b, 40 * schirm)
    schritte = len(_schritte(fenster))
    _maus_mod(fenster, QEvent.MouseButtonPress, *mitte)
    assert fenster.vorschau._bieg_index == i
    _maus_mod(fenster, QEvent.MouseMove, *((mitte + ziel) / 2), knopf=Qt.NoButton)
    _maus_mod(fenster, QEvent.MouseMove, *ziel, knopf=Qt.NoButton)
    assert fenster.vorbereitet.handkonturen == []                   # erst beim Loslassen
    assert "R " in fenster.statusBar().currentMessage() and " mm" in fenster.statusBar().currentMessage()
    schilder = [s for s in fenster.vorschau.szene.items() if type(s).__name__ == "Massschild" and s.text.startswith("R ")]
    assert len(schilder) == 1
    _maus_mod(fenster, QEvent.MouseButtonRelease, *ziel, gedrueckt=Qt.NoButton)
    w = fenster.ergebnis.werkzeuge[0]
    s = w.kontur.segmente[i]
    assert s.ist_bogen and abs(s.bulge) <= 1.0 and s.art == "bogen" and w.hand is not None
    # der Bogen läuft durch den Zeiger (bis auf den Fang von 8 Bildschirmpixeln)
    assert np.hypot(*(_bogenpunkte_px(fenster, s) - ziel).T).min() <= fenster.vorschau.fangradius() + 1
    assert _schritte(fenster)[schritte:] == ["Segment gebogen"]
    bulge = s.bulge
    fenster.rueckgaengig()
    assert fenster.vorbereitet.handkonturen == [] and not fenster.ergebnis.werkzeuge[0].kontur.segmente[i].ist_bogen
    fenster.wiederholen()
    assert fenster.ergebnis.werkzeuge[0].kontur.segmente[i].bulge == pytest.approx(bulge)


def test_rechtsklick_auf_den_griff_macht_gerade(fenster, beispielbild_kopie, app):
    _sichtbar(fenster, app)
    _feinschliff(fenster, beispielbild_kopie)
    app.processEvents()
    i, a, b = _langes_segment(fenster)
    ziel = _aussen(fenster, i, a, b, 40 / fenster.vorschau.transform().m11())
    fenster.feinschliff_biegen(i, *ziel, fenster.vorschau.fangradius(), frei=True)
    fenster.feinschliff_biegen_loslassen()
    s = fenster.ergebnis.werkzeuge[0].kontur.segmente[i]
    griff = mm_nach_px(np.array([bogenmitte(s)]), fenster._bild_hoehe())[0]
    schritte = len(_schritte(fenster))
    _maus_mod(fenster, QEvent.MouseButtonPress, *griff, knopf=Qt.RightButton, gedrueckt=Qt.RightButton)
    _maus_mod(fenster, QEvent.MouseButtonRelease, *griff, knopf=Qt.RightButton, gedrueckt=Qt.NoButton)
    w = fenster.ergebnis.werkzeuge[0]
    assert not w.kontur.segmente[i].ist_bogen and w.kontur.segmente[i].art == "gerade"
    assert _schritte(fenster)[schritte:] == ["Segment gerade"]
    assert len(w.kontur.segmente) == len(fenster.ergebnis.werkzeuge[0].kontur.segmente)   # kein Punkt entfernt
    # schon gerade: kein Schritt
    fenster.feinschliff_rechtsklick(*((a + b) / 2), fenster.vorschau.fangradius())
    assert _schritte(fenster)[schritte:] == ["Segment gerade"] and "schon gerade" in fenster.statusBar().currentMessage()


def test_griff_anklicken_aendert_grossen_bogen_nicht_und_esc_bricht_ab(fenster, beispielbild_kopie, app):
    _sichtbar(fenster, app)
    w = _feinschliff(fenster, beispielbild_kopie)
    app.processEvents()
    # ein erkannter Bogen über dem Halbkreis (|Bulge| > 1) auf einem kurzen Segment
    kontur = w.kontur
    for k, s in enumerate(kontur.segmente):
        versuch = Kontur([Segment(t.start, t.ende, t.bulge, t.art) for t in kontur.segmente])
        versuch.segmente[k] = Segment(s.start, s.ende, 1.4, "bogen")
        if math.dist(s.start, s.ende) > 2.0 and kontur_gueltig(versuch):
            break
        versuch = Kontur([Segment(t.start, t.ende, t.bulge, t.art) for t in kontur.segmente])
        versuch.segmente[k] = Segment(s.start, s.ende, -1.4, "bogen")
        if math.dist(s.start, s.ende) > 2.0 and kontur_gueltig(versuch):
            break
    fenster._hand_setzen(0, versuch, "Vorbereitung")
    bulge = fenster.ergebnis.werkzeuge[0].kontur.segmente[k].bulge
    assert abs(bulge) == pytest.approx(1.4)
    griff = mm_nach_px(np.array([bogenmitte(fenster.ergebnis.werkzeuge[0].kontur.segmente[k])]),
                       fenster._bild_hoehe())[0]
    schritte = len(_schritte(fenster))
    _maus_mod(fenster, QEvent.MouseMove, *griff, knopf=Qt.NoButton, gedrueckt=Qt.NoButton)     # Überfahren
    _maus_mod(fenster, QEvent.MouseButtonPress, *griff)
    assert fenster.vorschau._bieg_index == k
    _maus_mod(fenster, QEvent.MouseMove, griff[0] + 0.5 / fenster.vorschau.transform().m11(), griff[1],
              knopf=Qt.NoButton)                                                              # Zittern
    _maus_mod(fenster, QEvent.MouseButtonRelease, *griff, gedrueckt=Qt.NoButton)
    assert fenster.ergebnis.werkzeuge[0].kontur.segmente[k].bulge == bulge
    assert len(_schritte(fenster)) == schritte
    # Ziehen und Esc: nichts geändert, kein Schritt, der Feinschliff bleibt an
    _maus_mod(fenster, QEvent.MouseButtonPress, *griff)
    _maus_mod(fenster, QEvent.MouseMove, griff[0] + 30 / fenster.vorschau.transform().m11(), griff[1],
              knopf=Qt.NoButton)
    assert fenster._fs_zug is not None
    QApplication.sendEvent(fenster.vorschau, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    assert fenster.vorschau.modus is Modus.FEINSCHLIFF and fenster.vorschau._bieg_index is None
    _maus_mod(fenster, QEvent.MouseButtonRelease, griff[0] + 30 / fenster.vorschau.transform().m11(), griff[1],
              gedrueckt=Qt.NoButton)
    assert fenster.ergebnis.werkzeuge[0].kontur.segmente[k].bulge == bulge
    assert len(_schritte(fenster)) == schritte


def test_alt_biegt_ohne_fang(fenster, beispielbild_kopie, app):
    _sichtbar(fenster, app)
    _feinschliff(fenster, beispielbild_kopie)
    app.processEvents()
    i, a, b = _langes_segment(fenster)
    mitte = (a + b) / 2
    d = (b - a) / np.hypot(*(b - a))
    schirm = 1 / fenster.vorschau.transform().m11()
    knapp = mitte + 3 * schirm * np.array([-d[1], d[0]])               # 3 Bildschirmpixel neben der Sehne
    for mod, gerade in ((Qt.NoModifier, True), (Qt.AltModifier, False)):
        _maus_mod(fenster, QEvent.MouseButtonPress, *mitte)
        _maus_mod(fenster, QEvent.MouseMove, *(mitte + 20 * schirm * d), knopf=Qt.NoButton)
        _maus_mod(fenster, QEvent.MouseMove, *knapp, knopf=Qt.NoButton, mod=mod)
        assert fenster._fs_zug.segmente[i].ist_bogen is not gerade
        QApplication.sendEvent(fenster.vorschau, QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
        _maus_mod(fenster, QEvent.MouseButtonRelease, *knapp, gedrueckt=Qt.NoButton)


def test_selbstschnitt_beim_biegen_wird_verworfen(fenster, beispielbild_kopie):
    w = _feinschliff(fenster, beispielbild_kopie)
    i, a, b = _langes_segment(fenster)
    d = (b - a) / np.hypot(*(b - a))
    n = np.array([-d[1], d[0]])
    # Halbkreis nach beiden Seiten: einer davon schneidet den Rest des länglichen Werkzeugs
    for vorzeichen in (1, -1):
        ziel = (a + b) / 2 + vorzeichen * np.hypot(*(b - a)) / 2 * n
        k, _info = segment_biegen(w.kontur, i, fenster._in_mm(*ziel), frei=True)
        if not kontur_gueltig(k):
            break
    else:
        pytest.skip("Beispielbild: beide Halbkreise ohne Selbstschnitt")
    fenster.feinschliff_biegen(i, *ziel, 8.0, frei=True)
    fenster.feinschliff_biegen_loslassen()
    assert fenster.vorbereitet.handkonturen == []
    assert "kreuzen" in fenster.statusBar().currentMessage()


def test_gebogenes_segment_landet_als_bogen_in_dxf_und_svg(fenster, beispielbild_kopie, tmp_path):
    w = _feinschliff(fenster, beispielbild_kopie)
    i, a, b = _langes_segment(fenster)
    ziel = _aussen(fenster, i, a, b, 60.0)
    fenster.feinschliff_biegen(i, *ziel, 8.0, frei=True)
    fenster.feinschliff_biegen_loslassen()
    s = fenster.ergebnis.werkzeuge[0].kontur.segmente[i]
    assert s.ist_bogen
    pfade = fenster.exportieren({"dxf": tmp_path / "bogen.dxf", "svg": tmp_path / "bogen.svg"})
    dxf = next(p for p in pfade if str(p).endswith(".dxf"))
    svg = next(p for p in pfade if str(p).endswith(".svg"))
    punkte = ezdxf.readfile(dxf).modelspace().query("LWPOLYLINE")[0].get_points("xyb")
    treffer = [p for p in punkte if np.allclose(p[:2], s.start, atol=1e-6)]
    assert treffer and treffer[0][2] == pytest.approx(s.bulge, abs=1e-6)
    # SVG: Bogenbefehl mit dem Radius des Segments
    import re
    text = svg.read_text(encoding="utf-8")
    radien = [float(r) for r in re.findall(r"A\s*([0-9.]+)[ ,]", text)]
    assert any(r == pytest.approx(s.radius(), abs=1e-3) for r in radien)


def test_tangentenfang_zeigt_ring_und_schliesst_knickfrei_an(fenster, beispielbild_kopie):
    from werkzeugkontur.bausteine import Fangmarke
    w = _feinschliff(fenster, beispielbild_kopie)
    k = w.kontur
    n = len(k.segmente)
    from werkzeugkontur import PX_PRO_MM
    fang_mm = 8.0 / PX_PRO_MM
    for i, s in enumerate(k.segmente):
        davor = k.segmente[i - 1]
        laenge = math.dist(s.start, s.ende)
        sehne = math.atan2(s.ende[1] - s.start[1], s.ende[0] - s.start[0])
        winkel = 2 * ((sehne - _tangentenwinkel(davor, True) + math.pi) % (2 * math.pi) - math.pi)
        b = math.tan(winkel / 4)
        if laenge > 5.0 and 0.1 < abs(b) < 0.9 and abs(b) * laenge / 2 > 2 * fang_mm:
            versuch = Kontur(list(k.segmente))
            versuch.segmente[i] = Segment(s.start, s.ende, b)
            if kontur_gueltig(versuch):
                break
    else:
        pytest.skip("kein passendes Segment im Beispielbild")
    zeiger = mm_nach_px(np.array([bogenmitte(Segment(s.start, s.ende, b))]), fenster._bild_hoehe())[0]
    fenster.feinschliff_biegen(i, *zeiger, 8.0)
    marken = [m for m in fenster.vorschau.szene.items() if isinstance(m, Fangmarke) and m.isVisible()]
    assert len(marken) == 1 and "knickfrei" in fenster.statusBar().currentMessage()
    fenster.feinschliff_biegen_loslassen()
    neu = fenster.ergebnis.werkzeuge[0].kontur
    assert neu.segmente[i].bulge == pytest.approx(b)
    assert _knick(_tangentenwinkel(neu.segmente[i - 1], True), _tangentenwinkel(neu.segmente[i], False)) < 1e-9
    assert not [m for m in fenster.vorschau.szene.items() if isinstance(m, Fangmarke) and m.isVisible()]
    assert n == len(neu.segmente)


def test_zug_ohne_aenderung_ist_kein_schritt(fenster, beispielbild_kopie):
    w = _feinschliff(fenster, beispielbild_kopie)
    i, a, b = _langes_segment(fenster)
    ziel = _aussen(fenster, i, a, b, 40.0)
    fenster.feinschliff_biegen(i, *ziel, 8.0, frei=True)
    fenster.feinschliff_biegen_loslassen()
    schritte = len(_schritte(fenster))
    s = fenster.ergebnis.werkzeuge[0].kontur.segmente[i]
    # genau auf die Bogenmitte gezogen: derselbe Bogen (bis auf Rundung), kein weiterer Schritt
    mitte = mm_nach_px(np.array([bogenmitte(s)]), fenster._bild_hoehe())[0]
    fenster.feinschliff_biegen(i, *mitte, 8.0, frei=True)
    assert fenster._fs_zug is not None
    fenster.feinschliff_biegen_loslassen()
    assert len(_schritte(fenster)) == schritte


def test_rechtsklick_auf_eckpunkt_entfernt_auch_neben_einer_segmentmitte(fenster, beispielbild_kopie):
    w = _feinschliff(fenster, beispielbild_kopie)
    n = len(w.kontur.segmente)
    px = mm_nach_px(w.kontur.punkte, fenster._bild_hoehe())
    laengen = np.hypot(*(np.roll(px, -1, axis=0) - px).T)
    k = int(np.argmin(laengen))
    # das kürzeste Segment als Bogen, damit Geradeziehen sichtbar wäre; Fangradius reicht bis zu seiner Mitte
    versuch = Kontur([Segment(t.start, t.ende, t.bulge, t.art) for t in w.kontur.segmente])
    s = versuch.segmente[k]
    versuch.segmente[k] = Segment(s.start, s.ende, 0.3, "bogen")
    if not kontur_gueltig(versuch):
        versuch.segmente[k] = Segment(s.start, s.ende, -0.3, "bogen")
    fenster._hand_setzen(0, versuch, "Vorbereitung")
    radius = max(8.0, 0.8 * float(laengen[k]))
    mitte = mm_nach_px(np.array([bogenmitte(fenster.ergebnis.werkzeuge[0].kontur.segmente[k])]),
                       fenster._bild_hoehe())[0]
    assert np.hypot(*(mitte - px[k])) <= radius
    assert fenster.feinschliff_griff_treffer(*px[k], radius) is None       # Eckpunkt hat Vorrang
    fenster.feinschliff_rechtsklick(*px[k], radius)
    assert len(fenster.ergebnis.werkzeuge[0].kontur.segmente) == n - 1
    assert _schritte(fenster)[-1] == "Punkt entfernt"


def test_biegen_das_eckpunkte_verschiebt_wird_verworfen(fenster, beispielbild_kopie, monkeypatch):
    """Sicherung beim Loslassen: verschiebt das Ergebnis eines Zugs einen Eckpunkt (etwa durch Spiegeln), gilt es nicht."""
    w = _feinschliff(fenster, beispielbild_kopie)
    i, a, b = _langes_segment(fenster)
    p = w.kontur.punkte[i]
    verschoben = punkt_verschieben(w.kontur, i, (p[0] + 0.3, p[1]))
    assert kontur_gueltig(verschoben)
    from werkzeugkontur.geometrie import Biegung
    monkeypatch.setattr(fenster, "fs_biegen", lambda *_a, **_k: (verschoben, Biegung(0.0, 0.0, mitte=tuple(p))))
    fenster.feinschliff_biegen(i, *((a + b) / 2), 8.0)
    fenster.feinschliff_biegen_loslassen()
    assert fenster.vorbereitet.handkonturen == [] and "Spiegelachse" in fenster.statusBar().currentMessage()


def _vieleck(n: int, radius: float = 50.0) -> Kontur:
    w = np.linspace(0.0, 2 * math.pi, n, endpoint=False)
    p = np.column_stack([radius * np.cos(w), radius * np.sin(w)])
    return Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % n])) for i in range(n)])


def test_ecken_bleiben_mit_der_toleranz_des_glatten_stosses():
    """Nachprüfung Block 145: Das Spiegeln vereint einen Bogen am Achspunkt schon bei einer Abweichung bis
    STOSS_GLATT_MM mit seinem Spiegelbild; ein so verschobener Achspunkt ist kein Grund zum Verwerfen, 0,3 mm schon."""
    from werkzeugkontur.gui import _ecken_bleiben
    from werkzeugkontur.symmetrie import STOSS_GLATT_MM
    alt = _vieleck(6)
    for versatz, erwartet in ((0.5 * STOSS_GLATT_MM, True), (0.3, False)):
        p = alt.punkte[0]
        neu = punkt_verschieben(alt, 0, (p[0] + versatz, p[1]))
        assert _ecken_bleiben(alt, neu) is erwartet


def test_ecken_bleiben_ist_bei_vielen_punkten_schnell():
    """Nachprüfung Block 145: Bei 1000 Eckpunkten dauerte die Prüfung 8,6 s (quadratisch über segment_abstand)."""
    import time
    from werkzeugkontur.gui import _ecken_bleiben
    alt = _vieleck(1000)
    neu = Kontur([Segment(s.start, s.ende, 0.2 if i == 3 else s.bulge, s.art) for i, s in enumerate(alt.segmente)])
    t0 = time.perf_counter()
    assert _ecken_bleiben(alt, neu)
    assert time.perf_counter() - t0 < 1.0
