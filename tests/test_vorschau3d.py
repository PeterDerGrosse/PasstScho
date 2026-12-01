# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 40: 3D-Vorschau des Einsatzes (Lastenheft der Suite S32)."""

import os
import threading
import time
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import gridmass as gm
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.einsatzmodell import Einsatz
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_vorschau3d import VorschauSteuerung
from werkzeugkontur.netz3d import Kamera, Netz, beschriftung


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _quader(b: float, t: float, h: float) -> Netz:
    """Quader mittig um die z-Achse, Unterseite bei z = 0, Dreiecke nach außen gewunden."""
    x, y = b / 2, t / 2
    ecken = [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, h), (x, -y, h), (x, y, h), (-x, y, h)]
    dreiecke = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
                (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return Netz(ecken, dreiecke)


def _warte_bis(bedingung, timeout_ms: int) -> bool:
    """Ereignisse verarbeiten, bis die Bedingung gilt (QTest.qWaitFor fehlt in PySide6)."""
    ende = time.perf_counter() + timeout_ms / 1000
    while not bedingung():
        if time.perf_counter() > ende:
            return False
        QTest.qWait(5)
    return True


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


# Netz und Kamera ohne GL

def test_normalen_und_flache_ecken():
    q = _quader(10, 20, 5)
    n = q.normalen()
    assert np.allclose(np.linalg.norm(n, axis=1), 1.0)
    assert np.allclose(n[0], (0, 0, -1)) and np.allclose(n[2], (0, 0, 1)) and np.allclose(n[4], (0, -1, 0))
    flach = q.flach()
    assert flach.shape == (36, 6) and flach.dtype == np.float32
    assert np.allclose(flach[:3, 3:], (0, 0, -1))                  # jede Ecke trägt die Normale ihres Dreiecks
    kleinste, groesste = q.rahmen()
    assert np.allclose(kleinste, (-5, -10, 0)) and np.allclose(groesste, (5, 10, 5))


def test_boeden_nach_tiefe_gestuft():
    """Zwei Böden unter der Oberkante 8: Quader 5 hoch (3 tief) und 2 hoch (6 tief); Wände und Unterseiten 0."""
    a, b = _quader(10, 20, 5), _quader(4, 4, 2)
    netz = Netz(np.vstack([a.ecken, b.ecken + (20, 0, 0)]), np.vstack([a.dreiecke, b.dreiecke + len(a.ecken)]))
    stufe = netz.stufen(8.0)
    assert stufe[2] == stufe[3] == pytest.approx(0.5) and stufe[14] == stufe[15] == pytest.approx(1.0)
    assert np.count_nonzero(stufe) == 4
    assert np.all(_quader(10, 20, 8).stufen(8.0) == 0)                 # Oberkante selbst bleibt grau
    daten = netz.flach_mit_stufen(8.0)
    assert daten.shape == (72, 7) and np.allclose(daten[:, :6], netz.flach()) and daten[6, 6] == pytest.approx(0.5)
    assert np.all(netz.flach_mit_stufen(None)[:, 6] == 0)


def test_entartetes_dreieck_hat_keine_nan_normale():
    n = Netz([(0, 0, 0), (1, 0, 0), (2, 0, 0)], [(0, 1, 2)]).normalen()
    assert np.isfinite(n).all()


def test_beschriftung_mit_dezimalkomma():
    assert beschriftung(gm.Schale(3, 2, 4, True)) == "3 × 2 × 4 · 125,5 × 83,5 mm · 32,4 mm hoch"
    assert beschriftung(gm.Schale(1, 1, 3, False)) == "1 × 1 × 3 · 41,5 × 41,5 mm · 21,0 mm hoch"


@pytest.mark.parametrize("seiten", [1.6, 1.0, 0.5])
def test_kamera_passt_bin_ins_bild(seiten):
    q = _quader(125.5, 83.5, 32.4)
    k = Kamera(seitenverhaeltnis=seiten)
    k.einpassen(*q.rahmen())
    bild = k.projizieren(q.ecken)
    assert (np.abs(bild[:, :2]) <= 1.0).all() and (np.abs(bild[:, 2]) < 1.0).all()
    assert np.abs(bild[:, :2]).max() > 0.4                           # und nicht winzig
    # Startansicht schräg von vorne oben: die Oberseite liegt im Bild über der Unterseite
    assert k.projizieren([(0, 0, 32.4)])[0, 1] > k.projizieren([(0, 0, 0)])[0, 1]


def test_kamera_drehen_zoomen_verschieben():
    k = Kamera()
    k.einpassen((-50, -50, 0), (50, 50, 30))
    abstand = k.abstand
    k.drehen(30, 100)
    assert k.hoehe_grad == 89.0 and k.azimut_grad == pytest.approx(Kamera.START_AZIMUT + 30 + 360)
    k.zoomen(2)
    assert k.abstand == pytest.approx(abstand * 0.85 ** 2)
    k.zoomen(-1000)
    assert k.abstand == pytest.approx(k.radius * 30)                # Grenze
    k = Kamera()
    k.einpassen((-50, -50, 0), (50, 50, 30))
    mitte = k.ziel.copy()
    k.verschieben(40, 0, 400)                                        # Maus nach rechts: Bild folgt
    assert k.projizieren([mitte])[0, 0] > 0.1
    k.zuruecksetzen((-50, -50, 0), (50, 50, 30))
    assert np.allclose(k.ziel, (0, 0, 15)) and k.azimut_grad == Kamera.START_AZIMUT


# Steuerung mit einer Ersatzrechnung (deterministisch, ohne build123d)

class Ersatz:
    """Rechnung, die auf Freigabe wartet; merkt sich Thread und Breite jedes Aufrufs."""

    def __init__(self, sofort: bool = False) -> None:
        self.freigabe = threading.Semaphore(1000 if sofort else 0)
        self.aufrufe: list[int] = []
        self.threads: list[threading.Thread] = []

    def __call__(self, einsatz: Einsatz, _eintraege: dict):
        self.aufrufe.append(einsatz.breite)
        self.threads.append(threading.current_thread())
        assert self.freigabe.acquire(timeout=20)
        b, t = einsatz.aussen_mm
        return SimpleNamespace(netz=_quader(b, t, 21.0), schale=gm.Schale(einsatz.breite, einsatz.tiefe, 3, False),
                               warnungen=[])


@pytest.fixture
def ersatz_steuerung(app):
    ersatz = Ersatz()
    s = VorschauSteuerung(ersatz)
    s.verzoegerung_ms = 20
    yield s, ersatz
    s.beenden()
    ersatz.freigabe.release(100)                                     # wartende Rechnung endet, Ergebnis verfällt


def test_veraltete_ergebnisse_werden_verworfen(ersatz_steuerung):
    s, ersatz = ersatz_steuerung
    s.anstossen(Einsatz(breite=2), {})
    assert _warte_bis(lambda: len(ersatz.aufrufe) == 1, 5000)
    s.anstossen(Einsatz(breite=3), {})                               # während die erste läuft
    s.anstossen(Einsatz(breite=4), {})
    QTest.qWait(100)
    assert len(ersatz.aufrufe) == 1                                  # nie zwei Rechnungen gleichzeitig
    ersatz.freigabe.release()
    assert _warte_bis(lambda: len(ersatz.aufrufe) == 2, 5000)
    assert ersatz.aufrufe == [2, 4]                                  # Breite 3 wird übersprungen, die neueste gewinnt
    ersatz.freigabe.release()
    assert s.warten(5)
    assert s.verworfen == 1 and s.rechnungen == 2
    assert s.ergebnis.beschriftung.startswith("4 × 1 × 3") and s.ergebnis.generation == 3


def test_ergebnis_kommt_im_gui_thread_an(ersatz_steuerung):
    s, ersatz = ersatz_steuerung
    ersatz.freigabe.release(10)
    angekommen = []
    s.netz_da.connect(lambda: angekommen.append(threading.current_thread()))
    s.anstossen(Einsatz(breite=2), {})
    assert s.warten(5)
    assert angekommen == [threading.main_thread()] and ersatz.threads[0] is not threading.main_thread()


def test_entprellen_und_gleiche_geometrie(ersatz_steuerung):
    s, ersatz = ersatz_steuerung
    ersatz.freigabe.release(10)
    s.verzoegerung_ms = 150
    for breite in (2, 3, 4, 5):                                      # schnelle Folge: eine Rechnung
        s.anstossen(Einsatz(breite=breite), {})
        QTest.qWait(20)
    assert s.warten(5) and ersatz.aufrufe == [5]
    assert not s.anstossen(Einsatz(name="Anderer Name", breite=5), {})   # Name ändert die Form nicht
    assert s.rechnungen == 1


def test_fehler_der_rechnung_wird_gemeldet(app):
    def kaputt(_e, _b):
        raise ValueError("Boolesche Operation fehlgeschlagen")
    s = VorschauSteuerung(kaputt)
    s.verzoegerung_ms = 0
    s.anstossen(Einsatz(), {})
    assert s.warten(5)
    assert s.fehler == "Boolesche Operation fehlgeschlagen" and s.ergebnis is None
    s.beenden()


def test_steuerung_weg_waehrend_gerechnet_wird(app):
    """Die Steuerung wird beendet und gelöscht, während ihr Thread noch rechnet: kein Absturz, kein Ergebnis."""
    import gc
    ersatz = Ersatz()
    s = VorschauSteuerung(ersatz)
    s.verzoegerung_ms = 0
    s.anstossen(Einsatz(breite=2), {})
    assert _warte_bis(lambda: len(ersatz.aufrufe) == 1, 5000)
    s.beenden()
    del s
    gc.collect()
    ersatz.freigabe.release()
    QTest.qWait(100)                                                 # das Ergebnis kommt beim Boten an und verfällt


def test_unsichtbar_wird_nicht_gerechnet(ersatz_steuerung):
    s, ersatz = ersatz_steuerung
    ersatz.freigabe.release(10)
    sichtbar = [False]
    s.ist_sichtbar = lambda: sichtbar[0]
    s.anstossen(Einsatz(breite=2), {})
    QTest.qWait(150)
    assert ersatz.aufrufe == [] and s.veraltet
    sichtbar[0] = True
    s.nachholen()
    assert s.warten(5) and ersatz.aufrufe == [2]


# Im Arbeitsbereich Einsatz, mit build123d

@pytest.fixture
def ordner(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    return bib.ordner


@pytest.fixture
def ansicht(app, tmp_path, ordner, monkeypatch):
    pytest.importorskip("build123d")
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner.parent)
    f.resize(1600, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    yield a
    f.close()


def _breite_des_netzes(a) -> float:
    kleinste, groesste = a.vorschau.steuerung.ergebnis.netz.rahmen()
    return float(groesste[0] - kleinste[0])


def test_vorschau_erscheint_und_folgt_einer_aenderung(ansicht):
    a = ansicht
    s = a.vorschau.steuerung
    assert a.vorschau.isVisible() and a.draufsicht.isVisible()       # beide gleichzeitig
    a.schalter_groesse.setChecked(False)                            # 1 × 1, sonst wählt die Automatik 2 × 1
    a.hinzufuegen("klotz")
    assert s.warten(120), "Vorschau kam nicht"                       # erster Start lädt build123d
    assert not s.ergebnis.netz.leer and s.fehler is None
    assert _breite_des_netzes(a) == pytest.approx(41.5, abs=0.05)
    assert a.vorschau.ansicht.titel == "1 × 1 × 2 · 41,5 × 41,5 mm · 18,4 mm hoch"
    assert a.vorschau.ansicht.zustand == ""
    a.feld_breite.setValue(3)
    assert s.rechnet and a.vorschau.ansicht.zustand.startswith("rechnet")
    assert s.warten(60)
    assert _breite_des_netzes(a) == pytest.approx(125.5, abs=0.05)
    assert a.vorschau.ansicht.titel.startswith("3 × 1 × 2 · 125,5 × 41,5 mm")
    assert s.ergebnis.latenz_s < 3.0                                 # neuer Bin (kalt, build123d); Luft für die Suite
    id = a.einsatz.werkzeuge[0].id
    a.verschieben([id], 5.0, 0.0)                                    # Fall einfach, Bin warm: Netzkern (Block 84)
    assert s.warten(60)
    assert s.ergebnis.latenz_s < 0.3
    a.rueckgaengig()                                                 # Verschieben zurück
    a.rueckgaengig()                                                 # Rückgängig stößt ebenso an
    assert s.warten(60) and _breite_des_netzes(a) == pytest.approx(41.5, abs=0.05)


def test_oberflaeche_bleibt_waehrend_des_rechnens_bedienbar(ansicht):
    a = ansicht
    s = a.vorschau.steuerung
    a.eigenschaft_setzen("breite", 3)
    a.eigenschaft_setzen("tiefe", 2)
    id = a.hinzufuegen("stab")
    assert s.warten(120)
    a.eigenschaft_setzen("breite", 4)                                # baut einen neuen Bin
    ticks = []
    takt = QTimer()
    takt.timeout.connect(lambda: ticks.append(time.perf_counter()))
    takt.start(10)
    assert _warte_bis(lambda: s._laeuft is not None, 5000)
    # während der Rechnung: Ereignisschleife läuft, ein Bedienschritt wirkt sofort in der Draufsicht
    assert a.verschieben([id], 5.0, 0.0)
    assert a.einsatz.platzierung(id).x_mm == 5.0 and a.items[id].isVisible()
    assert s.warten(60)
    takt.stop()
    assert len(ticks) >= 5
    assert max(np.diff(ticks)) < 0.5                                 # nie eine halbe Sekunde stehen geblieben
    assert s.ergebnis.beschriftung.startswith("4 × 2")              # das neueste Ergebnis zählt
    assert s.ergebnis.generation == s._generation


def test_ausgeblendet_wird_nicht_gerechnet(ansicht):
    a = ansicht
    s = a.vorschau.steuerung
    a.hinzufuegen("klotz")
    assert s.warten(120)
    gerechnet = s.rechnungen
    a.schalter_vorschau.setChecked(False)
    assert not a.vorschau.isVisible() and a.draufsicht.isVisible()
    a.eigenschaft_setzen("breite", 2)
    QTest.qWait(600)
    assert s.rechnungen == gerechnet and s.veraltet
    a.schalter_vorschau.setChecked(True)                             # eingeblendet: der Stand wird nachgeholt
    assert s.warten(60) and s.rechnungen == gerechnet + 1
    assert _breite_des_netzes(a) == pytest.approx(83.5, abs=0.05)


def test_zwischenspeicher_des_bins_greift(ansicht):
    """Rechenweg wie im Rechenprozess (`_im_prozess`), hier im Thread, damit die Statistik sichtbar ist."""
    from werkzeugkontur import gridfinity as g
    from werkzeugkontur.gui_vorschau3d import _im_prozess
    a = ansicht
    s = a.vorschau.steuerung
    s.rechnen = _im_prozess          # im Testprozess rechnen: der Zwischenspeicher lebt sonst im Rechenprozess
    a.eigenschaft_setzen("breite", 3)
    id = a.hinzufuegen("klotz")
    assert s.warten(120)
    from werkzeugkontur import netzkern as nk                         # seit Block 84: Bin-Netz je Schale gemerkt
    gebaut = g.ZWISCHENSPEICHER_STATISTIK["gebaut"]
    neu, treffer = nk.statistik["bin_neu"], nk.statistik["bin_treffer"]
    a.verschieben([id], 10.0, 0.0)                                   # nur die Tasche ändert sich
    assert s.warten(60)
    assert g.ZWISCHENSPEICHER_STATISTIK["gebaut"] == gebaut
    assert nk.statistik["bin_neu"] == neu and nk.statistik["bin_treffer"] == treffer + 1


def test_gemerkter_bin_gleich_dem_neu_gebauten():
    g = pytest.importorskip("werkzeugkontur.gridfinity")
    g.zwischenspeicher_leeren()
    s = gm.Schale(2, 1, 3, True, gm.Loecher(magnete=True))
    eins = g.bin_koerper(s, gemerkt=True)
    zwei = g.bin_koerper(gm.Schale(2, 1, 3, True, gm.Loecher(magnete=True)), gemerkt=True)
    assert g.ZWISCHENSPEICHER_STATISTIK == {"treffer": 1, "gebaut": 1}
    assert eins is not zwei and eins.volume == pytest.approx(g.bin_koerper(s).volume)
    g.bin_koerper(gm.Schale(2, 1, 3, True, gm.Loecher(magnete=False)), gemerkt=True)   # Löcher gehören zum Schlüssel
    assert g.ZWISCHENSPEICHER_STATISTIK["gebaut"] == 2


def test_vorschau_rechnet_im_eigenen_prozess():
    """Die Oberfläche rechnet die Vorschau in einem eigenen Prozess (OpenCascade hält sonst die GIL)."""
    from werkzeugkontur import gui_vorschau3d as v
    from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment
    quadrat = Kontur([Segment((0, 0), (30, 0)), Segment((30, 0), (30, 20)), Segment((30, 20), (0, 20)),
                      Segment((0, 20), (0, 0))])
    e = Eintrag("Klotz", quadrat, hoehe_mm=10.0, kennung="klotz")
    ein = Einsatz(breite=2, tiefe=1, werkzeuge=[Platzierung("klotz")])
    try:
        ergebnis = v._vorschau_rechnen(ein, {"klotz": e})
        assert len(ergebnis.netz.dreiecke) > 0
        pid = next(iter(v._prozess._processes))
        import os
        assert pid != os.getpid()
    finally:
        v.rechenprozess_beenden()
    assert v._prozess is None
