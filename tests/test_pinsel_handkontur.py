# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 95a: Pinsel und Radierer wirken auch auf ein Werkzeug mit Hand-Kontur (Feinschliff, Bibliothek)."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, kontur_im_foto
from werkzeugkontur.geometrie import Darstellung, Kontur, Segment, kontur_abtasten, mm_nach_px
from werkzeugkontur.korrektur import Korrektur
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, Hauptfenster, Modus
from werkzeugkontur.pipeline import Handkontur, Stufe, handkontur_mit_pinsel
from werkzeugkontur.uebernahme import Uebernahmeangaben, kontur_abweichung_mm

SCHERE = Path(__file__).resolve().parent.parent / "Beispielbild" / "Schere.jpg"


def _schere():
    """Schere.jpg liegt nur im privaten Repository; im öffentlichen wird der Test übersprungen."""
    if not SCHERE.exists():
        pytest.skip("Foto fehlt: Beispielbild/Schere.jpg")
    return SCHERE


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *_a: None)
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Haupt")
    yield f
    f.close()


def _gewaehlt(fenster):
    return fenster.ergebnis.werkzeuge[fenster.auswahl]


def _flaeche(kontur) -> float:
    return abs(cv2.contourArea(kontur_abtasten(kontur).astype(np.float32)))


def _rechter_punkt(fenster) -> tuple[int, float, float]:
    px = mm_nach_px(_gewaehlt(fenster).kontur.punkte, fenster._bild_hoehe())
    i = int(np.argmax(px[:, 0]))
    return i, float(px[i, 0]), float(px[i, 1])


def _rechter_rand(fenster) -> float:
    """Rechter Rand der abgetasteten Kontur in Pixeln (Bögen reichen über ihre Endpunkte hinaus)."""
    return float(mm_nach_px(kontur_abtasten(_gewaehlt(fenster).kontur, 0.1), fenster._bild_hoehe())[:, 0].max())


def _max_abstand_abseits_mm(fenster, alt, neu, strich_beginn) -> float:
    """Größter Abstand der Punkte von `alt`, die über 5 mm vor dem Strich liegen, zur Kontur `neu`."""
    hoehe = fenster._bild_hoehe()
    punkte = mm_nach_px(kontur_abtasten(alt), hoehe)
    abseits = punkte[punkte[:, 0] < strich_beginn[0] - 50]
    assert len(abseits) > 100
    umriss = mm_nach_px(kontur_abtasten(neu, 0.1), hoehe).astype(np.float32).reshape(-1, 1, 2)
    return max(abs(cv2.pointPolygonTest(umriss, (float(px), float(py)), True)) for px, py in abseits) / 10


def _feinschliff(fenster) -> None:
    """Rechten Eckpunkt 8 mm nach außen ziehen: das gewählte Werkzeug bekommt eine Hand-Kontur."""
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    i, x, y = _rechter_punkt(fenster)
    fenster.feinschliff_ziehen(i, x + 80, y)
    fenster.feinschliff_loslassen()
    fenster.modus_setzen(Modus.PINSEL)
    assert _gewaehlt(fenster).hand is not None


def _aus_bibliothek_oeffnen(fenster, bild) -> None:
    fenster.bild_laden(bild)
    _feinschliff(fenster)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Messzeug")])
    fenster.modus_setzen(Modus.ZEIGER)
    gespeichert = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    fenster.bild_laden(_schere())
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.eintrag_waehlen(gespeichert.kennung)
    a.liste.itemDoubleClicked.emit(a.liste.currentItem())
    assert fenster.vorschau.modus is Modus.FEINSCHLIFF and _gewaehlt(fenster).hand is not None
    fenster.modus_setzen(Modus.PINSEL)


def _pinsel_radierer_rueckgaengig(fenster) -> None:
    """Strich vom rechten Eckpunkt 15 mm nach außen: Kontur wächst; Radierer und Rückgängig wie erwartet."""
    vorher = _gewaehlt(fenster).kontur
    flaeche_vorher = _flaeche(vorher)
    _, x, y = _rechter_punkt(fenster)
    strich = [(x - 20, y), (x + 150, y)]

    anzahl = len(fenster.ergebnis.werkzeuge)
    fenster.pinselstrich(strich)
    w = _gewaehlt(fenster)
    assert w.hand is not None                                   # die Hand-Kontur bleibt Grundlage
    assert len(fenster.ergebnis.werkzeuge) == anzahl            # der Strich wird kein eigenes Werkzeug
    assert _flaeche(w.kontur) > flaeche_vorher + 40             # 15 mm Strich, 4 mm breit: gut 50 mm² dazu
    assert _rechter_rand(fenster) >= x + 165               # Strichende samt Pinselradius 2 mm
    # Abseits des Strichs bleibt die Hand-Kontur, wie sie war (keine neu erkannte Kontur): Segmente, an die der
    # Strich nicht reicht, sind unverändert; die berührten weichen höchstens um die Toleranz (0,5 mm) ab.
    gleich = sum(seg in w.kontur.segmente for seg in vorher.segmente)
    assert gleich >= len(vorher.segmente) - 4
    assert _max_abstand_abseits_mm(fenster, vorher, w.kontur, (x, y)) <= w.einstellungen.toleranz_mm + 0.05
    gewachsen = w.kontur
    fenster.neu_rechnen(Stufe.FEIN)                             # bleibt auch nach dem Feinabgleich
    assert kontur_abweichung_mm(_gewaehlt(fenster).kontur, gewachsen) <= 0.05

    fenster.radieren(strich)                                     # Radierer nimmt den Strich wieder weg
    w = _gewaehlt(fenster)
    assert w.hand is not None and _flaeche(w.kontur) < _flaeche(gewachsen) - 40
    assert kontur_abweichung_mm(w.kontur, vorher) <= 0.5

    fenster.rueckgaengig()                                       # Radierer zurück: wieder gewachsen
    assert kontur_abweichung_mm(_gewaehlt(fenster).kontur, gewachsen) <= 0.05
    fenster.rueckgaengig()                                       # Pinsel zurück: genau die alte Hand-Kontur
    w = _gewaehlt(fenster)
    assert w.hand is not None and kontur_abweichung_mm(w.kontur, vorher) <= 0.01
    assert fenster.vorbereitet.korrektur.leer
    fenster.wiederholen()
    assert kontur_abweichung_mm(_gewaehlt(fenster).kontur, gewachsen) <= 0.05


def test_pinsel_erweitert_die_kontur_nach_dem_oeffnen_aus_der_bibliothek(fenster, beispielbild_kopie):
    _aus_bibliothek_oeffnen(fenster, beispielbild_kopie)
    kennung = fenster.ersetzen_ziel
    _pinsel_radierer_rueckgaengig(fenster)
    gewachsen = _gewaehlt(fenster).kontur

    fenster.in_bibliothek_dialog()                                 # „Ersetzt Messschieber Mahr“: mit dem Strich
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(kennung)
    assert e.hand and kontur_abweichung_mm(kontur_im_foto(e), gewachsen) <= 0.1

    fenster.bild_laden(_schere())                                     # noch einmal öffnen: Strich zählt nicht doppelt
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.eintrag_waehlen(kennung)
    a.liste.itemDoubleClicked.emit(a.liste.currentItem())
    w = _gewaehlt(fenster)
    assert w.hand is not None and kontur_abweichung_mm(w.kontur, gewachsen) <= 0.1


def test_pinsel_erweitert_die_kontur_nach_dem_feinschliff(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fenster.werkzeug_auswaehlen(0)
    _feinschliff(fenster)
    _pinsel_radierer_rueckgaengig(fenster)

    # Feinschliff nach dem Strich: Der Strich steckt dann in der Hand-Kontur und bleibt.
    rand = _rechter_rand(fenster)
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    px = mm_nach_px(_gewaehlt(fenster).kontur.punkte, fenster._bild_hoehe())
    i = int(np.argmin(px[:, 0]))
    fenster.feinschliff_ziehen(i, float(px[i, 0]) - 30, float(px[i, 1]))
    fenster.feinschliff_loslassen()
    assert _rechter_rand(fenster) >= rand - 1
    fenster.neu_rechnen(Stufe.FEIN)
    assert _rechter_rand(fenster) >= rand - 1


def test_strich_ueber_eine_bucht_schliesst_sie():
    """U-Form, Strich über die Öffnung: die Bucht gehört danach zum Werkzeug."""
    hoehe = 400
    ecken = [(2, 2), (32, 2), (32, 32), (22, 32), (22, 12), (12, 12), (12, 32), (2, 32)]
    u = Kontur([Segment(ecken[i], ecken[(i + 1) % len(ecken)]) for i in range(len(ecken))])
    k = Korrektur(hoehe, 400)
    hand = Handkontur((50.0, 350.0), u, k.werkzeug.copy())
    k.pinsel(mm_nach_px(np.array([[11.0, 30.0], [23.0, 30.0]]), hoehe), 2.0)
    kontur, umriss = handkontur_mit_pinsel(hand, k, hoehe, 0.0, 0.2, Darstellung.POLYGON)
    assert umriss is not None
    assert _flaeche(kontur) > 880                                  # U allein 700 mm², ganz geschlossen 900 mm²
    assert Segment((2, 2), (32, 2)) in kontur.segmente             # unten unverändert


def test_pinsel_innerhalb_der_handkontur_aendert_sie_nicht(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fenster.werkzeug_auswaehlen(0)
    _feinschliff(fenster)
    hand = _gewaehlt(fenster).hand
    fenster.pinselstrich([hand.punkt])                           # Anker liegt sicher im Werkzeug
    hand = hand.kontur
    w = _gewaehlt(fenster)
    assert w.hand is not None and kontur_abweichung_mm(w.kontur, hand) <= 0.001


def test_pinsel_waechst_um_den_offset_der_handkontur(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fenster.werkzeug_auswaehlen(0)
    fenster.feld_offset.setValue(1.5)                             # eigene Regler: Hand-Kontur enthält 1,5 mm Offset
    fenster.erkennung_starten()
    _feinschliff(fenster)
    _, x, y = _rechter_punkt(fenster)
    fenster.pinselstrich([(x - 20, y), (x + 150, y)])
    w = _gewaehlt(fenster)
    assert w.hand is not None
    assert _rechter_rand(fenster) >= x + 150 + 20 + 12       # Strichende, Pinselradius und Offset
