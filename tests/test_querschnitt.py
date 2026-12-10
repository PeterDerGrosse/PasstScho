# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 146, Spur C: Querschnitt in der 3D-Vorschau (Schnittpolygon, Rasten, Messung, 2D-Fenster). Nur offscreen."""

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m3
import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from werkzeugkontur import gridmass as gm
from werkzeugkontur import gui_vorschau3d as v3
from werkzeugkontur import querschnitt as qs
from werkzeugkontur.einsatzmodell import Einsatz
from werkzeugkontur.netz3d import Netz, netz_vereinigen
from werkzeugkontur.netzkern import netz_aus_manifold as _netz_aus_manifold


def netz_aus_manifold(m) -> Netz:
    """Wie im Netzkern, aber mit eigenen Arrays: sonst hält das Netz das `manifold3d.Mesh` bis zum Programmende
    (nanobind meldet es dann als Leck)."""
    n = _netz_aus_manifold(m)
    return Netz(n.ecken.copy(), n.dreiecke.copy())

# Prüfkörper: Block 80 × 40 × 20 mm, Unterseite z = 0, mittig um die z-Achse. Oben eine Tasche 30 × 20, 12 tief
# (x −25 … 5, y −10 … 10, z 8 … 20), darunter bei x = 20 ein geschlossener Hohlraum wie ein eingedruckter Magnet:
# Zylinder r = 3, z 2 … 5 (Boden 2 mm, Decke 15 mm bis zur Oberkante, dort keine Tasche).
B, T, H = 80.0, 40.0, 20.0


def _koerper() -> m3.Manifold:
    block = m3.Manifold.cube((B, T, H), True).translate((0, 0, H / 2))
    tasche = m3.Manifold.cube((30, 20, 13)).translate((-25, -10, 8))
    hohl = m3.Manifold.cylinder(3, 3.0, 3.0, 96).translate((20, 0, 2))
    return block - tasche - hohl


@pytest.fixture(scope="module")
def netz() -> Netz:
    return netz_aus_manifold(_koerper())


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _ring_rahmen(r):
    return r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max()


# Schnittpolygon

def test_schnitt_quer_zu_x_durch_tasche(netz):
    q = qs.schneiden(qs.koerper_aus_netz(netz), "x", -10.0)
    assert q.fehler is None and len(q.ringe) == 1
    assert q.rahmen() == pytest.approx((-20.0, 0.0, 20.0, 20.0), abs=1e-4)
    # u ist y: voller Querschnitt minus Tasche 20 breit, 12 hoch
    assert q.flaeche() == pytest.approx(T * H - 20 * 12, abs=1e-3)
    assert len(q.dreiecke) > 0 and q.punkte.shape[1] == 2


def test_schnitt_quer_zu_x_hohlraum_ist_loch(netz):
    q = qs.schneiden(qs.koerper_aus_netz(netz), "x", 20.0)
    flaechen = sorted((qs._flaeche(r) for r in q.ringe), key=abs, reverse=True)
    assert len(flaechen) == 2
    assert flaechen[0] == pytest.approx(T * H, abs=1e-3)              # außen gegen den Uhrzeigersinn
    assert flaechen[1] == pytest.approx(-6 * 3, rel=2e-3)             # Loch: Durchmesser 6 × Höhe 3, im Uhrzeigersinn
    loch = next(r for r in q.ringe if qs._flaeche(r) < 0)
    assert _ring_rahmen(loch) == pytest.approx((-3.0, 2.0, 3.0, 5.0), abs=2e-3)
    # Dreiecke der Schnittfläche decken genau die Fläche ohne Loch
    p = q.punkte[q.dreiecke]
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    a = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    assert a.sum() == pytest.approx(q.flaeche(), rel=1e-6)


def test_schnitt_quer_zu_y(netz):
    q = qs.schneiden(qs.koerper_aus_netz(netz), "y", 0.0)
    # u ist x: Tasche x −25 … 5, Hohlraum x 17 … 23
    assert q.rahmen() == pytest.approx((-40.0, 0.0, 40.0, 20.0), abs=1e-4)
    assert q.flaeche() == pytest.approx(B * H - 30 * 12 - 6 * 3, rel=1e-3)
    assert sum(1 for r in q.ringe if qs._flaeche(r) < 0) == 1


def test_schnitt_ausserhalb_leer(netz):
    q = qs.schneiden(qs.koerper_aus_netz(netz), "x", 60.0)
    assert q.leer and q.fehler is None and q.rahmen() is None


def test_zweite_farbe_getrennt(netz):
    deckel = netz_aus_manifold(m3.Manifold.cube((10, 10, 1)).translate((-5, -5, H)))
    beide = netz_vereinigen(netz, deckel)
    k = qs.koerper_aus_netz(beide)
    assert [f for _m, f in k] == [False, True]
    q = qs.schneiden(k, "x", 0.0)
    assert len(q.ringe_farbig) == 1 and abs(qs._flaeche(q.ringe_farbig[0])) == pytest.approx(10.0)
    assert q.rahmen()[3] == pytest.approx(H + 1)


def test_rechenprozess_merkt_das_netz(netz):
    qs.netz_merken("a", netz)
    q = qs.schnitt_im_prozess("a", None, "x", 20.0)
    assert q is not None and len(q.ringe) == 2
    assert qs.schnitt_im_prozess("b", None, "x", 20.0) is None        # unbekannt: Oberfläche schickt das Netz mit
    q = qs.schnitt_im_prozess("b", netz, "y", 0.0)
    assert q is not None and qs._GEMERKT["schluessel"] == "b"


def test_offenes_netz_meldet_fehler():
    offen = Netz(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float), np.array([[0, 1, 2]]))
    q = qs.schnitt_im_prozess(None, offen, "x", 0.2)
    assert q is not None and q.fehler


# Messung

def test_messen_boden_wand_decke(netz):
    q = qs.schneiden(qs.koerper_aus_netz(netz), "x", -10.0)
    m = qs.messen(q, 0.0, 4.0)                    # unter der Tasche
    assert m.art == "boden" and m.wert_mm == pytest.approx(8.0)
    m = qs.messen(q, 15.0, 15.0)                  # Wand zwischen Tasche (y ≤ 10) und Außenseite (y = 20)
    assert m.art == "wand" and m.wert_mm == pytest.approx(10.0)
    assert m.a == pytest.approx((10.0, 15.0)) and m.b == pytest.approx((20.0, 15.0))
    assert qs.messen(q, 0.0, 15.0) is None        # in der Tasche: kein Material
    q = qs.schneiden(qs.koerper_aus_netz(netz), "x", 20.0)
    m = qs.messen(q, 0.0, 10.0)                   # über dem Hohlraum
    assert m.art == "decke" and m.wert_mm == pytest.approx(15.0, abs=1e-3)
    m = qs.messen(q, 0.0, 1.0)                    # unter dem Hohlraum: eigene Art, nicht „boden“
    assert m.art == "unter_hohlraum" and m.wert_mm == pytest.approx(2.0, abs=1e-3)
    m = qs.messen(q, 10.0, 1.0)                   # neben dem Hohlraum: Boden bis zur Oberkante
    assert m.art == "boden"
    assert qs.zu_duenn(qs.Messung("decke", 0.4, (0, 0), (0, 0.4)), 2.0)
    assert not qs.zu_duenn(qs.Messung("wand", 2.0, (0, 0), (2, 0)), 2.0)
    assert qs.zu_duenn(qs.Messung("wand", 1.5, (0, 0), (1.5, 0)), 2.0)
    assert qs.DECKE_MIN_MM == gm.DECKE_MIN_MM


def test_haut_unter_eingedruecktem_magnet_mit_standard_nicht_rot():
    """Standard Spur A: Hohlraum ab 0,6 mm über der Unterseite. Gegen 1 mm (Boden) wäre jeder Einsatz rot."""
    unten = gm.BODEN_UNTER_EINGEDRUECKT_MM
    block = m3.Manifold.cube((20, 20, 6), True).translate((0, 0, 3))
    hohl = m3.Manifold.cylinder(2.4, 3.0, 3.0, 64).translate((0, 0, unten))
    q = qs.schneiden(qs.koerper_aus_netz(netz_aus_manifold(block - hohl)), "x", 0.0)
    m = qs.messen(q, 0.0, unten / 2)
    assert m.art == "unter_hohlraum" and m.wert_mm == pytest.approx(unten, abs=1e-3)
    assert not qs.zu_duenn(m, 2.0)
    assert qs.zu_duenn(qs.Messung("unter_hohlraum", 0.4, (0, 0), (0, 0.4)), 2.0)
    assert qs.zu_duenn(qs.Messung("boden", unten, (0, 0), (0, unten)), 2.0)
    m = qs.messen(q, 0.0, 5.0)                    # darüber: Decke
    assert m.art == "decke" and not qs.zu_duenn(m, 2.0)


def test_gescheiterter_koerper_wird_gemerkt(monkeypatch):
    offen = Netz(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float), np.array([[0, 1, 2]]))
    aufrufe = []
    echt = qs.koerper_aus_netz
    monkeypatch.setattr(qs, "koerper_aus_netz", lambda n: aufrufe.append(1) or echt(n))
    q1 = qs.schnitt_im_prozess("kaputt", offen, "x", 0.2)
    q2 = qs.schnitt_im_prozess("kaputt", None, "x", 0.3)        # gleicher Schlüssel, nächster Schieberschritt
    assert q1.fehler and q2.fehler == q1.fehler and q2.lage_mm == pytest.approx(0.3)
    assert len(aufrufe) == 1
    qs.schnitt_im_prozess("neu", offen, "x", 0.2)               # neues Netz: neuer Versuch
    assert len(aufrufe) == 2
    qs.netz_merken(None, None)


# Rasten

def test_einrasten_und_rastziele():
    assert qs.einrasten(10.4, [0.0, 10.0, 20.0], 0.5) == 10.0
    assert qs.einrasten(10.6, [0.0, 10.0, 20.0], 0.5) == 10.6
    assert qs.einrasten(3.0, [], 5.0) == 3.0
    assert qs.rastziele([(1.0, 5.0), (1.004, -3.0), (2.0, 5.0)], "x") == [1.0, 2.0]
    assert qs.rastziele([(1.0, 5.0), (1.0, -3.0)], "y") == [-3.0, 5.0]


# Oberfläche (offscreen)

def _ergebnis(netz):
    def rechnen(einsatz, _eintraege):
        return SimpleNamespace(netz=netz, schale=gm.Schale(2, 1, 3, False), warnungen=[])
    return rechnen


def _direkt(schluessel, netz, achse, lage):
    return qs.schneiden(qs.koerper_aus_netz(netz), achse, lage)


@pytest.fixture
def feld(app, netz):
    fenster = QWidget()
    fenster.resize(1200, 700)
    f = v3.VorschauFeld(_ergebnis(netz), fenster, schnitt_rechnen=_direkt)
    f.setGeometry(700, 0, 500, 700)
    f.steuerung.verzoegerung_ms = 0
    fenster.show()
    f.anstossen(Einsatz(breite=2), {})
    assert f.steuerung.warten(10) and f.ansicht.netz is not None
    yield f
    f.beenden()
    fenster.close()


def test_steuerung_rechnet_nicht_ohne_netz(app):
    st = v3.QuerschnittSteuerung(_direkt)
    st.anfordern("x", 0.0)
    assert st.wunsch is not None and not st.rechnet and st.warten(0.1)
    st.beenden()


def test_neues_netz_fordert_den_schnitt_einmal_an(feld, netz):
    aufrufe = []
    feld.schnitt_steuerung.rechnen = lambda *a: aufrufe.append(a) or _direkt(*a)
    feld.knopf_querschnitt.click()
    assert feld.schnitt_steuerung.warten(10)
    aufrufe.clear()
    feld.schnitt_steuerung._starten = lambda: aufrufe.append("start")   # zählt die Anforderungen, rechnet nicht
    feld.steuerung.ergebnis.netz = netz
    feld._netz_da()
    assert aufrufe == ["start"]


def test_schnitt_an_beiden_raendern_gleich(feld):
    feld.knopf_querschnitt.click()
    for achse, breite in (("x", B), ("y", T)):
        feld.achse_setzen(achse)
        flaechen = []
        for wert in (0.0, breite):
            feld.leiste.feld.setValue(wert)
            assert feld.schnitt_steuerung.warten(10)
            q = feld.fenster.bild.querschnitt
            assert not q.leer, (achse, wert)
            flaechen.append(q.flaeche())
        lo, hi = feld._bereich()
        assert feld.lage_mm == pytest.approx(hi - v3.RAND_INNEN_MM)
        feld.leiste.schieber.setValue(feld.leiste.schieber.minimum())
        assert feld.lage_mm == pytest.approx(lo + v3.RAND_INNEN_MM)


def test_rastpunkte_erst_bei_bedarf(feld):
    aufrufe = []
    feld.rastpunkte_quelle = lambda: aufrufe.append(1) or [(20.0, 0.0)]
    for _ in range(3):
        feld.rastpunkte_veraltet(1.6)                                  # Änderungen am Einsatz, Querschnitt aus
    assert aufrufe == [] and feld.steg_mm == pytest.approx(1.6)
    assert feld.rastziele() == [20.0] and feld.rastziele() == [20.0]
    assert aufrufe == [1]


def _ziehen(widget, von: QPoint, nach: QPoint) -> None:
    QTest.mousePress(widget, Qt.LeftButton, Qt.NoModifier, von)
    QTest.mouseMove(widget, nach)
    QTest.mouseRelease(widget, Qt.LeftButton, Qt.NoModifier, nach)


def test_griff_aendert_das_2d_fenster_nicht_das_hauptfenster(feld):
    from werkzeugkontur import gui_querschnitt as gq
    gq._GEMERKT.update(lage=None, groesse=None)
    feld.knopf_querschnitt.click()
    f, haupt = feld.fenster, feld.window()
    f.move(100, 100)
    vorher_f, vorher_h = f.size(), haupt.size()
    griff = f.griff_groesse
    assert isinstance(griff, gq.Groessengriff)
    _ziehen(griff, QPoint(8, 8), QPoint(68, 58))                       # 60 × 50 px
    assert f.width() == vorher_f.width() + 60 and f.height() == vorher_f.height() + 50
    assert haupt.size() == vorher_h and gq._GEMERKT["groesse"] == f.size()
    _ziehen(griff, QPoint(8, 8), QPoint(5000, 5000))                   # nicht über den Rand des Hauptfensters
    assert f.geometry().right() == haupt.width() - 1 and f.geometry().bottom() == haupt.height() - 1
    _ziehen(griff, QPoint(8, 8), QPoint(-5000, -5000))                 # nicht unter die Mindestgröße
    assert f.size() == f.minimumSize() and haupt.size() == vorher_h
    gq._GEMERKT.update(lage=None, groesse=None)


def test_2d_fenster_bleibt_im_kleineren_hauptfenster(feld, app):
    from werkzeugkontur import gui_querschnitt as gq
    gq._GEMERKT.update(lage=None, groesse=None)
    feld.knopf_querschnitt.click()
    f, haupt = feld.fenster, feld.window()
    f.move(haupt.width() - f.width(), haupt.height() - f.height())     # ganz unten rechts
    haupt.resize(700, 400)
    app.processEvents()
    assert haupt.rect().contains(f.geometry())
    haupt.resize(200, 150)                                             # kleiner als das Fenster: Mindestgröße, links oben
    app.processEvents()
    assert f.size() == f.minimumSize() and f.pos() == QPoint(0, 0)
    gq._GEMERKT.update(lage=None, groesse=None)


def test_knopf_oeffnet_leiste_und_fenster(feld):
    assert feld.knopf_querschnitt.text() == "Querschnitt" and len(feld.knopf_querschnitt.toolTip()) <= 90
    assert not feld.leiste.isVisible() and feld.fenster is None
    feld.knopf_querschnitt.click()
    assert feld.aktiv and feld.leiste.isVisible() and feld.fenster.isVisible()
    assert feld.fenster.parentWidget() is feld.window()
    assert feld.ansicht.oben_frei > 0
    assert feld.schnitt_steuerung.warten(10)
    q = feld.fenster.bild.querschnitt
    assert q is not None and q.achse == "x" and q.lage_mm == pytest.approx(0.0)
    assert feld.ansicht._kappe is not None and np.all(feld.ansicht._kappe[:, 6] == v3.KAPPE)
    assert feld.fenster.label_titel.text() == "Querschnitt X = 40,0 mm"          # ab dem linken Rand
    assert "Querschnitt X 40,0 mm" in feld.ansicht.bedienung()
    # ✕ schaltet den ganzen Querschnitt aus
    feld.fenster.knopf_schliessen.click()
    assert not feld.aktiv and not feld.knopf_querschnitt.isChecked()
    assert not feld.fenster.isVisible() and not feld.leiste.isVisible() and feld.ansicht._kappe is None


def test_fenster_schliesst_mit_dem_querschnitt(feld):
    feld.knopf_querschnitt.click()
    assert feld.fenster.isVisible()
    feld.knopf_querschnitt.click()
    assert not feld.fenster.isVisible() and not feld.aktiv
    feld.knopf_querschnitt.click()
    assert feld.fenster.isVisible()
    feld.hide()                                                        # 3D-Vorschau ausgeblendet
    assert not feld.aktiv and not feld.fenster.isVisible() and not feld.knopf_querschnitt.isChecked()


def test_schieber_rastet_beim_ziehen_und_alt_frei(feld):
    feld.rastpunkte_setzen([(20.0, 0.0), (-10.0, 0.0)], steg_mm=2.0)
    feld.knopf_querschnitt.click()
    s = feld.leiste.schieber
    fang = feld.fang_mm()
    assert 0.2 < fang < 8.0
    s.setSliderDown(True)                                              # Ziehen mit der Maus
    s.setValue(round((20.0 - fang / 2) * 10))                         # knapp neben dem Magneten
    assert feld.lage_mm == pytest.approx(20.0) and feld.ansicht.schnitt == ("x", pytest.approx(20.0))
    s.setValue(round((20.0 + 2 * fang + 0.5) * 10))                   # außerhalb des Fangs
    assert feld.lage_mm == pytest.approx(round((20.0 + 2 * fang + 0.5) * 10) / 10)
    feld.modifikatoren = lambda: Qt.AltModifier
    s.setValue(round((20.0 - fang / 2) * 10))
    assert feld.lage_mm == pytest.approx(round((20.0 - fang / 2) * 10) / 10)   # mit Alt kein Rasten
    feld.modifikatoren = lambda: Qt.NoModifier
    s.setValue(round((20.0 - fang / 3) * 10))
    s.setSliderDown(False)
    assert feld.lage_mm == pytest.approx(20.0)
    # Pfeiltaste und Rad neben dem Ziel: ein Zehntel weiter, kein Zurückspringen aufs Ziel
    s.setFocus()
    QTest.keyClick(s, Qt.Key_Right)
    assert feld.lage_mm == pytest.approx(20.1)
    QTest.keyClick(s, Qt.Key_Left)
    QTest.keyClick(s, Qt.Key_Left)
    assert feld.lage_mm == pytest.approx(19.9)
    s.wheelEvent(_rad(s, 120))
    assert feld.lage_mm != pytest.approx(20.0, abs=0.05)
    # Zahlenfeld: mm ab dem linken Rand, ohne Rasten
    feld.leiste.feld.setValue(55.0)
    assert feld.lage_mm == pytest.approx(15.0)
    assert feld.schnitt_steuerung.warten(10)
    assert feld.fenster.bild.querschnitt.lage_mm == pytest.approx(15.0)


def test_achse_y_und_einschalten_rastet_an_der_mitte(feld):
    feld.rastpunkte_setzen([(20.0, 3.0)])
    feld.knopf_querschnitt.click()
    feld.leiste.achse.knoepfe[1].click()
    assert feld.achse == "y" and feld.ansicht.schnitt[0] == "y"
    assert feld.lage_mm == pytest.approx(3.0)                         # Rastziel nahe der Mitte
    assert feld.schnitt_steuerung.warten(10)
    q = feld.fenster.bild.querschnitt
    assert q.achse == "y" and q.rahmen() == pytest.approx((-40.0, 0.0, 40.0, 20.0), abs=1e-4)
    assert feld.leiste.feld.value() == pytest.approx(23.0)


def test_messung_im_fenster(feld):
    feld.knopf_querschnitt.click()
    feld.leiste.feld.setValue(30.0)                                   # x = −10: durch die Tasche
    assert feld.schnitt_steuerung.warten(10)
    bild = feld.fenster.bild
    punkt = bild.nach_bild(20.0, 4.0)                                 # u = 0 (Mitte), z = 4 ab Unterseite
    QTest.mouseMove(bild, QPoint(round(punkt.x()), round(punkt.y())))
    bild.maus = QPointF(punkt)
    m = bild.messung()
    assert m is not None and m.art == "boden" and m.wert_mm == pytest.approx(8.0)
    bild.grab()                                                       # zeichnet ohne Fehler
    vorher = bild.px_mm
    bild.wheelEvent(_rad(bild, 120))
    assert bild.px_mm == pytest.approx(vorher * 1.2) and feld.fenster.label_massstab.text().endswith("px/mm")


def _rad(widget, delta):
    from PySide6.QtCore import QPoint as P
    from PySide6.QtGui import QWheelEvent
    mitte = QPointF(widget.width() / 2, widget.height() / 2)
    return QWheelEvent(mitte, QPointF(widget.mapToGlobal(mitte.toPoint())), P(0, 0), P(0, delta), Qt.NoButton,
                       Qt.NoModifier, Qt.NoScrollPhase, False)


def test_fenster_verschieben_und_lage_gemerkt(feld):
    from werkzeugkontur import gui_querschnitt as gq
    gq._GEMERKT.update(lage=None, groesse=None)
    feld.knopf_querschnitt.click()
    f = feld.fenster
    start = f.pos()
    kopf = f.kopf
    QTest.mousePress(kopf, Qt.LeftButton, Qt.NoModifier, QPoint(60, 10))
    QTest.mouseMove(kopf, QPoint(20, 5))
    QTest.mouseRelease(kopf, Qt.LeftButton, Qt.NoModifier, QPoint(20, 5))
    assert f.pos() != start and gq._GEMERKT["lage"] == f.pos()
    gemerkt = f.pos()
    feld.knopf_querschnitt.click()
    feld.knopf_querschnitt.click()
    assert f.pos() == gemerkt                                         # bis zum Programmende an derselben Stelle
    gq._GEMERKT.update(lage=None, groesse=None)


def test_treffer_ignoriert_die_weggeschnittene_seite(feld):
    a = feld.ansicht
    feld.knopf_querschnitt.click()
    feld.leiste.feld.setValue(60.0)                                   # x = 20, durch den Hohlraum
    assert feld.schnitt_steuerung.warten(10)
    # Strahl von +x her auf die Ebene: ohne Schnitt träfe er die Außenseite bei x = 40
    o, r = np.array([100.0, 0.0, 10.0]), np.array([-1.0, 0.0, 0.0])
    ebene = (np.array([1.0, 0.0, 0.0]), 20.0)
    assert a.netz.treffer(o, r)[0] == pytest.approx(40.0)
    assert a.netz.treffer(o, r, ebene)[0] == pytest.approx(5.0, abs=1e-3)   # Taschenwand hinter der Ebene
    # die Ansicht nimmt die Schnittfläche (sie liegt vor dem Hohlraum, wenn der Strahl auf Material trifft)
    a.kamera.strahl = lambda *_: (np.array([100.0, 0.0, 15.0]), np.array([-1.0, 0.0, 0.0]))
    a.kamera.auge = lambda: np.array([100.0, 0.0, 15.0])
    punkt = a.treffer(0, 0)
    assert punkt is not None and punkt[0] == pytest.approx(20.0, abs=1e-2)


def test_shader_mit_ebene_formatierbar():
    for teile in v3._GLSL.values():
        ecken = v3._SHADER_ECKEN.format(**teile["ecken"])
        flaechen = v3._SHADER_FLAECHEN.format(**teile["flaechen"])
        assert "ort = lage;" in ecken and "discard" in flaechen and "schnittfarbe" in flaechen


def test_prozess_liefert_schluessel_und_schnitt(app):
    """Echter Rechenprozess: Vorschau rechnen, dann den Schnitt mit dem dort gemerkten Netz."""
    e = Einsatz(breite=1, tiefe=1)
    v = v3._vorschau_rechnen(e, {})
    try:
        assert v.schnitt_schluessel
        q = v3._querschnitt_rechnen(v.schnitt_schluessel, v.netz, "x", 0.0)
        assert q.fehler is None and not q.leer
        lo, hi = v.netz.rahmen()
        u0, v0, u1, v1 = q.rahmen()
        assert u0 == pytest.approx(lo[1], abs=0.05) and u1 == pytest.approx(hi[1], abs=0.05)
        # unbekannter Schlüssel: das Netz geht mit
        q2 = v3._querschnitt_rechnen("gibt-es-nicht", v.netz, "y", 0.0)
        assert q2.fehler is None and not q2.leer
    finally:
        v3.rechenprozess_beenden()


def test_pruefbild_ohne_gl_zeigt_schnitt(feld):
    """`hilfe_bilder.netz_bild` (Prüf- und Hilfebilder ohne OpenGL) schneidet wie der Shader und malt die Kappe."""
    from PySide6.QtGui import QColor
    from werkzeugkontur.hilfe_bilder import _abschneiden, netz_bild
    from werkzeugkontur.stil import farbe

    def akzent_anteil(bild) -> int:
        a = QColor(farbe("akzent"))
        n = 0
        for y in range(0, bild.height(), 3):
            for x in range(0, bild.width(), 3):
                c = bild.pixelColor(x, y)
                n += c.blue() > 60 and c.blue() > c.red() + 40 and abs(c.hue() - a.hue()) < 20
        return n

    a = feld.ansicht
    vorher = akzent_anteil(netz_bild(a, 300, 240))       # ohne Schnitt nur Saum der Schrift
    feld.knopf_querschnitt.click()
    assert feld.schnitt_steuerung.warten(10)
    assert akzent_anteil(netz_bild(a, 300, 240)) > vorher + 50
    # Abschneiden: ein Dreieck über der Ebene wird zum Viereck, ganz dahinter fällt es weg
    d = np.array([[0.0, 0, 0], [2, 0, 0], [0, 2, 0]])
    teile = _abschneiden([d, d + [5, 0, 0]], np.array([1.0, 0, 0]), 1.0)
    assert len(teile[0]) == 4 and np.all(teile[0][:, 0] <= 1.0 + 1e-9) and teile[1] is None


# Im echten Einsatz (Hauptfenster, isoliert über conftest)

@pytest.fixture
def hauptfenster(app, tmp_path):
    from werkzeugkontur.bibliothek import Bibliothek
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    netz = netz_aus_manifold(_koerper())
    v = a.vorschau
    v.steuerung.rechnen = _ergebnis(netz)
    v.steuerung.verzoegerung_ms = 0
    v.schnitt_steuerung.rechnen = _direkt
    v.anstossen(Einsatz(breite=3, tiefe=2), {})
    assert v.steuerung.warten(10) and v.ansicht.netz is not None
    app.processEvents()
    yield f
    f.close()
    v3.rechenprozess_beenden()          # falls das Hauptfenster vor dem Ersatz schon gerechnet hat


def test_im_einsatz_ueber_der_draufsicht_und_schliessen(hauptfenster, app):
    from werkzeugkontur.gui import BEREICH_BIBLIOTHEK
    a = hauptfenster.einsatz_ansicht
    v = a.vorschau
    k = v.knopf_querschnitt
    assert k.text() == "" and not k.icon().isNull() and k.property("rolle") == "ghost"
    assert len(k.toolTip()) <= 90 and "querschnitt" in a.hilfekarte.zeilen
    k.click()
    app.processEvents()
    f = v.fenster
    assert f.isVisible() and f.parentWidget() is hauptfenster
    drauf = a.draufsicht
    oben_links = drauf.mapTo(hauptfenster, drauf.rect().topLeft())
    bereich = drauf.rect().translated(oben_links)
    assert bereich.contains(f.geometry().bottomLeft()) and bereich.contains(f.geometry().topLeft())
    assert v.schnitt_steuerung.warten(10) and f.bild.querschnitt is not None
    # Schalter „3D-Vorschau anzeigen“ aus: Querschnitt und Fenster zu
    a.schalter_vorschau.setChecked(False)
    app.processEvents()
    assert not v.aktiv and not f.isVisible() and not k.isChecked()
    a.schalter_vorschau.setChecked(True)
    app.processEvents()
    k.click()
    assert f.isVisible() and v.schnitt_steuerung.warten(10)
    # anderer Bereich: ebenso
    hauptfenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    app.processEvents()
    assert not v.aktiv and not f.isVisible()
    assert v.schnitt_steuerung.warten(10)


def test_im_einsatz_rastpunkte_nur_mit_querschnitt(hauptfenster, monkeypatch):
    """Eine Änderung am Einsatz rechnet die Rastziele (Schale) nicht, solange der Querschnitt aus ist."""
    a = hauptfenster.einsatz_ansicht
    v = a.vorschau
    aufrufe = []
    echt = a._querschnitt_rastpunkte_rechnen
    monkeypatch.setattr(v, "rastpunkte_quelle", lambda: aufrufe.append(1) or echt())
    a._anzeigen()
    a._anzeigen()
    assert aufrufe == [] and v._rast_veraltet and v.steg_mm == pytest.approx(a.einsatz.steg_mm)
    v.knopf_querschnitt.click()                                       # Einschalten sucht ein Rastziel an der Mitte
    assert aufrufe == [1] and not v._rast_veraltet
    assert v.schnitt_steuerung.warten(10)
