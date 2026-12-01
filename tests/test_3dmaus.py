# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 100, 112: 3D-Maus von 3Dconnexion in 3D-Vorschau und 2D-Ansichten (ohne echtes Gerät)."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtWidgets import QApplication, QGraphicsScene, QGraphicsView

from werkzeugkontur import gui_3dmaus as m3
from werkzeugkontur import gui_ansicht
from werkzeugkontur.gui_vorschau3d import NetzAnsicht
from werkzeugkontur.netz3d import Netz


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _quader() -> Netz:
    ecken = [(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0),
             (-10, -10, 20), (10, -10, 20), (10, 10, 20), (-10, 10, 20)]
    dreiecke = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
                (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return Netz(ecken, dreiecke)


def _view(app, knapp: bool = True) -> QGraphicsView:
    """View wie Draufsicht/PlanSicht: Scrollbalken aus, sceneRect knapp um das Item."""
    szene = QGraphicsScene()
    szene.addRect(QRectF(0, 0, 100, 50))
    szene.setSceneRect(QRectF(0, 0, 100, 50) if knapp else QRectF(-5000, -5000, 10000, 10000))
    v = QGraphicsView(szene)
    v._szene = szene
    v.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    v.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    v.resize(400, 300)
    v.show()
    app.processEvents()
    v.fitInView(QRectF(0, 0, 100, 50), Qt.KeepAspectRatio)
    return v


def _mitte(v: QGraphicsView) -> QPointF:
    r = v.viewport().rect()
    return v.mapToScene(r.width() // 2, r.height() // 2)


# Rohdaten und Leser


def test_aufbereiten_totzone_und_achsen():
    assert m3.aufbereiten([5, -10, 3, 0, 0, 0]) == (0.0,) * 6
    w = m3.aufbereiten([350, 0, -350, 0, 0, 175])
    assert w[0] == pytest.approx(1.0)            # x rechts
    assert w[1] == pytest.approx(1.0)            # HID z nach unten negativ = anheben = ty positiv
    assert w[4] < 0                              # rz roh positiv -> ry negativ


def test_report_sechs_achsen_und_tasten(app):
    leser = m3.Maus3dLeser(hid_modul=None)
    werte = [100, -200, 300, -1, 2, 350]
    daten = [1] + [b for v in werte for b in (v & 0xFF, (v >> 8) & 0xFF)]
    leser.report(daten)
    assert leser._roh == werte
    leser.report([2, 0x5E, 0x01, 0, 0, 0, 0])            # ältere Geräte: Drehung extra
    assert leser._roh[3:] == [350, 0, 0]
    tasten = []
    leser.taste.connect(lambda nr, an: tasten.append((nr, an)))
    leser.report([3, 0b01, 0, 0, 0])
    leser.report([3, 0b00, 0, 0, 0])
    assert tasten == [(0, True), (0, False)]


class _Dauergeraet:
    """Simuliert den Universal Receiver: liefert ohne Pause immer denselben Report."""

    def __init__(self, report):
        self.report = report
        self.zu = False

    def open_path(self, pfad):
        pass

    def read(self, n, timeout=0):
        import time
        time.sleep(0.0005)
        return list(self.report)

    def close(self):
        self.zu = True


def _hid_fuer(geraet):
    class Hid:
        @staticmethod
        def enumerate():
            return [{"vendor_id": 0x256F, "usage_page": 1, "usage": 8, "path": b"x", "product_string": "Test"},
                    {"vendor_id": 0x046D, "usage_page": 1, "usage": 6, "path": b"t"}]

        @staticmethod
        def device():
            return geraet
    return Hid


def _warten(app, bedingung, sekunden=3.0):
    import time
    ende = time.monotonic() + sekunden
    while not bedingung() and time.monotonic() < ende:
        app.processEvents()
        time.sleep(0.005)
    return bedingung()


def test_leser_mit_simuliertem_geraet(app):
    """Thread je Schnittstelle liest den Dauerstrom, `stand` liefert den letzten Ausschlag, Stopp ist sauber."""
    geraet = _Dauergeraet([1, 0x5E, 0x01] + [0] * 10)
    leser = m3.Maus3dLeser(hid_modul=_hid_fuer(geraet))
    verbunden = []
    leser.verbunden.connect(verbunden.append)
    leser.starten()
    assert _warten(app, lambda: leser.stand()[0] == 350)
    leser.stoppen()
    assert not leser.laeuft()
    assert geraet.zu
    assert _warten(app, lambda: verbunden == [True, False])


def test_stand_veraltet_gilt_als_null():
    leser = m3.Maus3dLeser(hid_modul=None)
    leser.report([1, 0x5E, 0x01] + [0] * 10)
    assert leser.stand()[0] == 350
    assert leser.stand(leser._zeit + m3.VERALTET_S + 0.01) == [0] * 6


def test_takt_bewegt_gleichmaessig_bei_dauerstrom(app):
    """Peters Gerät: tausende Reports pro Sekunde. Der Timer im GUI-Thread bewegt trotzdem regelmäßig,
    und Drehungen kommen an (nicht nur Zoom)."""
    import time
    geraet = _Dauergeraet([1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x5E, 0x01])    # Drehen um z, voller Ausschlag
    maus = m3.Maus3d(_hid_fuer(geraet))
    zeiten, achsen = [], []
    maus.verteiler.bewegen = lambda a, dt: (zeiten.append(time.perf_counter()), achsen.append(a))
    maus.leser.starten()
    try:
        assert _warten(app, lambda: len(zeiten) >= 30)
    finally:
        maus.stoppen()
    assert any(achsen[-1][3:])
    abstaende = [b - a for a, b in zip(zeiten[5:], zeiten[6:])]
    assert max(abstaende) < 0.05                 # keine Hänger
    assert sum(abstaende) / len(abstaende) < 0.02


def test_schritt_glaettet_und_bewegt(app):
    maus = m3.Maus3d(None)
    angewendet = []
    maus.verteiler.bewegen = lambda a, dt: angewendet.append((a, dt))
    maus.leser.report([1, 0x5E, 0x01] + [0] * 10)
    maus.schritt(1 / 120)
    erst = angewendet[-1][0][0]
    assert 0 < erst < 1.0                        # Sprung gedämpft
    for _ in range(60):
        maus.schritt(1 / 120)
    assert angewendet[-1][0][0] == pytest.approx(1.0, abs=0.01)
    maus.leser._zeit = 0.0                       # Gerät schweigt: läuft weich aus
    n = len(angewendet)
    for _ in range(120):
        maus.schritt(1 / 120)
    assert len(angewendet) > n and not any(maus._glatt)


def test_einrichten_ohne_paket(app, monkeypatch):
    monkeypatch.setitem(sys.modules, "hid", None)          # Import schlägt fehl
    assert m3.einrichten(app) is None


def test_einrichten_mit_fremdem_hid_paket(app, monkeypatch):
    monkeypatch.setitem(sys.modules, "hid", type(sys)("hid"))   # gleichnamiges Paket ohne device()
    assert m3.einrichten(app) is None


# 3D-Vorschau


def test_netzansicht_dreht_zoomt_schiebt(app):
    w = NetzAnsicht()
    w.resize(300, 200)
    w.netz_setzen(_quader(), "Test")
    k = w.kamera
    az, hoehe, abstand, ziel = k.azimut_grad, k.hoehe_grad, k.abstand, k.ziel.copy()
    m3.anwenden(w, (0, 0, 0, 0.5, 0, 0), 0.1)         # oben zum Nutzer kippen: man sieht mehr von oben
    assert k.hoehe_grad == pytest.approx(hoehe + 0.5 * m3.DREHUNG_GRAD_S * 0.1)
    assert k.azimut_grad == pytest.approx(az % 360) and k.ohne_rollen()
    m3.anwenden(w, (0, 0, 0, 0, 0.5, 0), 0.1)         # Kappe gegen den Uhrzeigersinn: Teil dreht mit
    assert k.azimut_grad != pytest.approx(az % 360)
    m3.anwenden(w, (0, 0, 1.0, 0, 0, 0), 0.1)          # heranziehen = heranzoomen
    assert k.abstand < abstand
    m3.anwenden(w, (1.0, 0, 0, 0, 0, 0), 0.1)          # schieben
    assert not (k.ziel == ziel).all()
    k.abstand = 1e4
    m3.einpassen(w)
    assert k.abstand < 1e3


def test_verteiler_zuletzt_genutzt(app):
    w = NetzAnsicht()
    w.netz_setzen(_quader(), "Test")
    w.show()
    v = m3.Maus3dVerteiler()
    v.nur_aktiv = False
    v.merken(w)
    az = w.kamera.azimut_grad
    v.bewegen((0, 0, 0, 0, 1.0, 0), 0.05)
    assert w.kamera.azimut_grad != az
    abstand = w.kamera.abstand
    w.kamera.abstand = abstand * 5
    v.taste(0, True)
    assert w.kamera.abstand == pytest.approx(abstand)
    w.hide()
    assert v.ziel() is None or v.ziel() is not w


# 2D-Ansichten


@pytest.mark.parametrize("knapp", [True, False])
def test_schieben_ohne_scrollbalken(app, knapp):
    v = _view(app, knapp)
    skala = v.transform().m11()
    vorher = _mitte(v)
    gui_ansicht.schieben(v, 40, -20)          # Inhalt nach rechts und oben
    nachher = _mitte(v)
    assert (vorher.x() - nachher.x()) * skala == pytest.approx(40, abs=1.0)
    assert (vorher.y() - nachher.y()) * skala == pytest.approx(-20, abs=1.0)


def test_schieben_sammelt_bruchteile(app):
    v = _view(app)
    skala = v.transform().m11()
    vorher = _mitte(v)
    for _ in range(20):
        gui_ansicht.schieben(v, 0.3, 0)
    assert (vorher.x() - _mitte(v).x()) * skala == pytest.approx(6, abs=1.0)


def test_zoomen_haelt_anker(app):
    v = _view(app)
    m = v.transform().m11()
    anker = QPointF(100, 80)
    punkt = v.mapToScene(anker.toPoint())
    gui_ansicht.zoomen(v, 2.0, anker)
    assert v.transform().m11() == pytest.approx(2 * m)
    wo = v.mapFromScene(punkt)
    assert abs(wo.x() - anker.x()) <= 1.5 and abs(wo.y() - anker.y()) <= 1.5
    gui_ansicht.zoomen(v, 0.5)
    assert v.transform().m11() == pytest.approx(m)


def test_3dmaus_auf_graphicsview(app):
    """Block 112: tx und Kippen links/rechts schieben waagrecht, tz und Kippen vorn/hinten senkrecht, Heben zoomt,
    Drehen der Kappe wirkt nicht."""
    v = _view(app, knapp=False)
    m = v.transform().m11()
    vorher = _mitte(v)
    m3.anwenden(v, (0.5, 0, 0, 0, 0, 0), 0.1)
    assert _mitte(v).x() < vorher.x()                  # Inhalt nach rechts = Ausschnitt nach links
    assert v.transform().m11() == pytest.approx(m)
    vorher = _mitte(v)
    m3.anwenden(v, (0, 0, 0, 0, 0, -0.5), 0.1)         # nach rechts kippen: ebenso nach rechts
    assert _mitte(v).x() < vorher.x() and _mitte(v).y() == pytest.approx(vorher.y(), abs=0.5)
    vorher = _mitte(v)
    m3.anwenden(v, (0, 0, 0.5, 0, 0, 0), 0.1)          # heranziehen: Inhalt nach unten, kein Zoom mehr
    assert _mitte(v).y() < vorher.y() and v.transform().m11() == pytest.approx(m)
    vorher = _mitte(v)
    m3.anwenden(v, (0, 0, 0, 0.5, 0, 0), 0.1)          # oben zum Nutzer kippen: wie heranziehen
    assert _mitte(v).y() < vorher.y() and _mitte(v).x() == pytest.approx(vorher.x(), abs=0.5)
    vorher = _mitte(v)
    m3.anwenden(v, (0, 0, 0, 0, 1.0, 0), 0.1)          # Kappe drehen: nichts
    assert _mitte(v) == vorher and v.transform().m11() == pytest.approx(m)
    m3.anwenden(v, (0, 1.0, 0, 0, 0, 0), 0.1)          # anheben: heranzoomen
    assert v.transform().m11() > m
    m2 = v.transform().m11()
    m3.anwenden(v, (0, -1.0, 0, 0, 0, 0), 0.1)         # drücken: wegzoomen
    assert v.transform().m11() < m2
    gui_ansicht.einpassen(v)
    assert v.transform().m11() == pytest.approx(m, rel=0.05)


def test_kennlinie_fein_bei_kleinem_ausschlag():
    halb = m3.aufbereiten([0, 0, 0, 0, 0, 0])
    assert halb == (0.0,) * 6
    w = m3.aufbereiten([175, 0, 0, 0, 0, 0])[0]
    linear = (0.5 - m3.TOTZONE) / (1 - m3.TOTZONE)
    assert 0 < w < linear                        # halber Ausschlag wirkt schwächer als linear
    assert m3.aufbereiten([350, 0, 0, 0, 0, 0])[0] == pytest.approx(1.0)


def test_glaetten_daempft_spruenge_und_laeuft_aus():
    null = (0.0,) * 6
    eins = (1.0, 0, 0, 0, 0, 0)
    w = m3.glaetten(null, eins, 1 / 60)
    assert 0 < w[0] < 0.5                        # Sprung wird gedämpft
    for _ in range(120):                         # 2 s ohne Ausschlag
        w = m3.glaetten(w, null, 1 / 60)
    assert w == null                             # läuft auf null aus


# Block 112: Übersprechen, Rad-Sperre, Kamera mit Drehmatrix


def test_dominanz_unterdrueckt_schwache_achsen():
    # Kippen voll, Schieben mit 20 %: das Schieben zählt nicht
    w = m3.aufbereiten([70, 0, 0, 350, 0, 0])
    assert w[0] == 0.0 and w[3] == pytest.approx(1.0)
    # 40 % bleibt (über DOMINANZ)
    w = m3.aufbereiten([140, 0, 0, 350, 0, 0])
    assert w[0] > 0 and w[3] == pytest.approx(1.0)
    assert m3.aufbereiten([70, 0, 0, 350, 0, 0], dominanz=0.0)[0] > 0
    assert m3.DOMINANZ == pytest.approx(0.3)
    # weich: knapp über der Schwelle kein Sprung, die Nebenachse wächst stetig ab null
    werte = [m3.aufbereiten([x, 0, 0, 350, 0, 0])[0] for x in range(100, 351, 5)]
    assert werte[0] == 0.0 and all(b >= a for a, b in zip(werte, werte[1:]))
    assert max(b - a for a, b in zip(werte, werte[1:])) < 0.05
    assert werte[-1] == pytest.approx(1.0)                 # gleich stark: beide voll


def test_kamera_maus_ziehen_nach_rollen_in_beide_richtungen():
    """Review 112: nach Rollen um 90° oder 180° wirkt senkrechtes Ziehen in beide Richtungen."""
    import numpy as np
    from werkzeugkontur.netz3d import Kamera
    for rollen in (90, 180, -90):
        for d in (1.0, -1.0):
            k = Kamera()
            k.drehen_bild(0, 0, rollen)
            vorher = k.lage.copy()
            k.drehen(0, d)
            assert not np.allclose(k.lage, vorher), (rollen, d)


def test_kamera_ohne_sprung_nach_kippen_ueber_die_grenze():
    """Review 112: steht die Höhe nach der 3D-Maus über 89°, springt das erste Ziehen nicht zurück auf 89°."""
    from werkzeugkontur.netz3d import Kamera
    k = Kamera()
    k.drehen_bild(Kamera.HOEHE_GRENZE + 0.5 - Kamera.START_HOEHE, 0, 0)
    assert k.ohne_rollen() and k.hoehe_grad > Kamera.HOEHE_GRENZE
    h = k.hoehe_grad
    k.drehen(0, 1.0)                                      # weiter hinauf: bleibt stehen
    assert k.hoehe_grad == pytest.approx(h)
    k.drehen(0, -1.0)                                     # zurück: geht stetig
    assert k.hoehe_grad == pytest.approx(h - 1.0)


def _report(werte):
    return [1] + [b for v in werte for b in (v & 0xFF, (v >> 8) & 0xFF)]


def test_ausgelenkt_schon_unter_der_totzone_und_nachhalten():
    import time
    leser = m3.Maus3dLeser(hid_modul=None)
    assert not leser.ausgelenkt()
    leser.report(_report([0, 0, 0, 0, 0, 0]))
    assert not leser.ausgelenkt()
    leser.report(_report([0, 0, 0, -20, 0, 0]))           # unter der Totzone, aber über der Schwelle
    assert leser.ausgelenkt(time.monotonic())
    assert m3.aufbereiten(leser.stand()) == (0.0,) * 6    # bewegt noch nichts
    leser.report(_report([0, 0, 0, 0, 0, 0]))             # losgelassen: noch 0,3 s gesperrt
    t0 = leser._zeit
    assert leser.ausgelenkt(t0 + 0.29)
    assert not leser.ausgelenkt(t0 + m3.RAD_NACHHALTEN_S + 0.01)
    leser.report(_report([0, 0, 0, m3.RAD_SCHWELLE_ROH, 0, 0]))      # Restversatz der Kappe: Ruhe
    spaeter = m3.RAD_NACHHALTEN_S + 0.01
    assert not leser.ausgelenkt(time.monotonic() + spaeter)
    leser.report(_report([300, 300, 300, 0, 300, 300]))   # nur Kippen vorn/hinten (HID Rx) geht aufs Rad
    assert not leser.ausgelenkt(time.monotonic() + spaeter)
    assert m3.RAD_ACHSE_ROH == 3 and m3.RAD_SCHWELLE_ROH >= 10


def test_lange_sperre_wird_einmal_protokolliert(caplog):
    import logging
    leser = m3.Maus3dLeser(hid_modul=None)
    zeiten = iter([100.0 + 0.1 * i for i in range(60)] + [200.0 + 0.1 * i for i in range(60)])
    import werkzeugkontur.gui_3dmaus as modul
    alt = modul.time.monotonic
    modul.time.monotonic = lambda: next(zeiten)
    try:
        with caplog.at_level(logging.INFO, logger="werkzeugkontur"):
            for _ in range(60):                           # 6 s am Stück ausgelenkt
                leser.report(_report([0, 0, 0, 100, 0, 0]))
            for _ in range(60):                           # neue Phase nach einer Pause
                leser.report(_report([0, 0, 0, 100, 0, 0]))
    finally:
        modul.time.monotonic = alt
    meldungen = [r for r in caplog.records if "Mausrad" in r.getMessage()]
    assert len(meldungen) == 2


def _rad(ziel, global_pos):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QWheelEvent
    lokal = QPointF(ziel.mapFromGlobal(global_pos))
    return QWheelEvent(lokal, QPointF(global_pos), QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                       Qt.NoScrollPhase, False)


@pytest.mark.parametrize("rad_filter_zuerst", [True, False])
def test_rad_gesperrt_auch_ueber_den_radfilter(app, rad_filter_zuerst):
    """Rad über einer Spinbox im Scrollbereich: RadFilter reicht es an den Scrollbereich weiter (sendEvent). Bei
    ausgelenkter Kappe schluckt die Sperre beides, egal welcher Filter zuerst installiert wurde; nach 0,3 s
    scrollt das Rad wieder."""
    from PySide6.QtWidgets import QScrollArea, QSpinBox, QVBoxLayout, QWidget
    from werkzeugkontur import gui_rad
    bereich = QScrollArea()
    inhalt = QWidget()
    lay = QVBoxLayout(inhalt)
    feld = QSpinBox()
    feld.setRange(0, 100)
    feld.setValue(50)
    lay.addWidget(feld)
    lay.addSpacing(2000)
    bereich.setWidget(inhalt)
    bereich.resize(200, 200)
    bereich.show()
    app.processEvents()
    leiste = bereich.verticalScrollBar()
    assert leiste.maximum() > 0
    leser = m3.Maus3dLeser(hid_modul=None)
    rad = gui_rad.RadFilter()
    sperre = m3.RadSperre(leser)
    sperre.nur_aktiv = False                               # offscreen ist die App nie im Vordergrund
    filter_ = [rad, sperre] if rad_filter_zuerst else [sperre, rad]
    for f in filter_:
        app.installEventFilter(f)
    try:
        mitte = feld.mapToGlobal(feld.rect().center())
        leser.report(_report([0, 0, 0, 120, 0, 0]))       # Kippen vorn/hinten
        assert leser.ausgelenkt()
        QApplication.sendEvent(feld, _rad(feld, mitte))
        assert leiste.value() == 0 and feld.value() == 50
        QApplication.sendEvent(bereich.viewport(), _rad(bereich.viewport(), mitte))
        assert leiste.value() == 0
        leser._ausgelenkt_zeit -= m3.RAD_NACHHALTEN_S + 0.05      # 0,3 s später
        assert not leser.ausgelenkt()
        QApplication.sendEvent(feld, _rad(feld, mitte))
        assert leiste.value() > 0 and feld.value() == 50  # RadFilter wirkt wie bisher
        # App im Hintergrund: keine Sperre (Raw-HID kennt keinen Fokus)
        sperre.nur_aktiv = True
        leser.report(_report([0, 0, 0, 120, 0, 0]))
        stand = leiste.value()
        if QApplication.applicationState() != Qt.ApplicationActive:
            QApplication.sendEvent(feld, _rad(feld, mitte))
            assert leiste.value() != stand
    finally:
        for f in filter_:
            app.removeEventFilter(f)
        bereich.close()


def test_einrichten_installiert_die_sperre(app, monkeypatch):
    """`einrichten` hängt die Sperre an die Anwendung: über einer View zoomt das Rad bei Ausschlag nicht."""
    class Hid:
        @staticmethod
        def enumerate():
            return []

        @staticmethod
        def device():
            raise AssertionError
    monkeypatch.setattr(m3, "NEUVERSUCH_S", 0.05)
    monkeypatch.setattr(m3, "_hid_laden", lambda: Hid)
    maus = m3.einrichten(app)
    try:
        assert isinstance(maus.rad_sperre, m3.RadSperre)
        maus.rad_sperre.nur_aktiv = False
        v = _view(app, knapp=False)
        vorher = _mitte(v)
        mitte = v.viewport().mapToGlobal(v.viewport().rect().center())
        maus.leser.report(_report([0, 0, 0, 200, 0, 0]))
        QApplication.sendEvent(v.viewport(), _rad(v.viewport(), mitte))
        assert _mitte(v) == vorher
        maus.leser._ausgelenkt_zeit -= m3.RAD_NACHHALTEN_S + 0.05
        QApplication.sendEvent(v.viewport(), _rad(v.viewport(), mitte))
        assert _mitte(v) != vorher                     # frei: das Rad wirkt wieder
    finally:
        app.removeEventFilter(maus.rad_sperre)
        maus.stoppen()


def test_kamera_lage_wie_bisher_ohne_rollen():
    """Ohne Rollen ergibt die Drehmatrix dieselbe Ansicht wie die alte Rechnung aus Azimut und Höhe."""
    import numpy as np
    from werkzeugkontur.netz3d import Kamera, blickmatrix
    for az in (-60.0, 0.0, 45.0, 170.0, 300.0):
        for h in (-80.0, -10.0, 0.0, 30.0, 89.0):
            k = Kamera(azimut_grad=az, hoehe_grad=h, ziel=np.array([1.0, 2.0, 3.0]))
            assert np.allclose(k.ansicht(), blickmatrix(k.auge(), k.ziel, np.array([0.0, 0.0, 1.0])), atol=1e-9)
    k = Kamera()
    for d in ((20, 10), (-50, -70), (400, 3)):
        k.drehen(*d)
        assert np.allclose(k.ansicht(), blickmatrix(k.auge(), k.ziel, np.array([0.0, 0.0, 1.0])), atol=1e-9)


def test_kamera_rollen_und_zuruecksetzen():
    import numpy as np
    from werkzeugkontur.netz3d import Kamera
    k = Kamera(seitenverhaeltnis=1.5)
    k.einpassen((-10, -10, 0), (10, 10, 20))
    k.drehen_bild(0, 0, 30)                            # rollen um die Blickachse
    assert not k.ohne_rollen()
    assert k.hoehe_grad == pytest.approx(Kamera.START_HOEHE) and k.azimut_grad == pytest.approx(300.0)
    for _ in range(200):                               # viele kleine Schritte wie bei 120 Hz
        k.drehen_bild(0.3, -0.2, 0.1)
    lage = k.lage
    assert np.allclose(lage.T @ lage, np.identity(3), atol=1e-9) and np.linalg.det(lage) == pytest.approx(1.0)
    anfang, richtung = k.strahl(150, 100, 300, 200)    # Bildmitte trifft weiter das Ziel
    assert np.linalg.norm(np.cross(richtung, k.ziel - anfang)) < 1e-6
    k.drehen(10, 5)                                    # Maus-Ziehen geht auch mit Rollen
    anfang, richtung = k.strahl(150, 100, 300, 200)
    assert np.linalg.norm(np.cross(richtung, k.ziel - anfang)) < 1e-6
    k.zuruecksetzen((-10, -10, 0), (10, 10, 20))       # Taste 2: Startlage ohne Rollen
    assert k.ohne_rollen()
    assert k.azimut_grad == Kamera.START_AZIMUT and k.hoehe_grad == Kamera.START_HOEHE
    assert np.allclose(k.lage, Kamera().lage)
    assert np.allclose(k.ziel, (0, 0, 10))


def test_kamera_bildachsen_richtungen():
    """Objektmodus: rx dreht die Oberseite heran (man sieht mehr von oben), ry dreht wie bisher das Azimut
    zurück, rz rollt das Bild: gegen den Uhrzeigersinn wandert oben nach links."""
    from werkzeugkontur.netz3d import Kamera
    k = Kamera()
    k.drehen_bild(10, 0, 0)
    assert k.hoehe_grad == pytest.approx(Kamera.START_HOEHE + 10) and k.ohne_rollen()
    k = Kamera()
    k.drehen_bild(0, 10, 0)
    assert k.azimut_grad < 300.0
    k = Kamera()
    k.drehen_bild(0, 0, 20)
    oben = k.projizieren([(0, 0, 50)])[0] - k.projizieren([(0, 0, 0)])[0]
    assert oben[0] < 0


def test_netzansicht_maus3d_rollt_und_taste_2_setzt_zurueck(app):
    import numpy as np
    from werkzeugkontur.netz3d import Kamera
    w = NetzAnsicht()
    w.resize(300, 200)
    w.netz_setzen(_quader(), "Test")
    m3.anwenden(w, (0, 0, 0, 0, 0, 1.0), 0.1)          # links/rechts kippen: rollen
    assert not w.kamera.ohne_rollen()
    m3.einpassen(w, zuruecksetzen=True)
    assert w.kamera.ohne_rollen() and np.allclose(w.kamera.lage, Kamera().lage)
