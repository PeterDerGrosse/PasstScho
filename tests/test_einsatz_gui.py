# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 39: Arbeitsbereich Einsatz (Lastenheft der Suite S20 bis S23, S21a, S22a, S35, S61, S70)."""

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QDropEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur import rastung
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, BEREICH_ERFASSUNG, Hauptfenster
from werkzeugkontur.gui_einsatz import MIME_KENNUNG, ROLLE_KENNUNG
from werkzeugkontur.stil import farbe

WURZEL = Path(__file__).resolve().parents[1]


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    """Stab 100 × 20 mit Höhe 10, Klotz 40 × 20 mit Höhe 5, Ohne Höhe 60 × 20."""
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    bib.speichern(Eintrag("Ohne Höhe", _rechteck(60, 20), kennung="ohne"))
    return bib.ordner


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    a.hoehe_abfrage = lambda _e: pytest.fail("Höhenabfrage unerwartet")
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    return fenster.einsatz_ansicht


def _p(a, id):
    return a.einsatz.platzierung(id)


# Bereich und Start

def test_bereich_mit_strg_3(fenster, app):
    fenster.show()
    assert fenster.aktion_bereich_einsatz.shortcut().toString() == "Ctrl+3"
    fenster.aktion_bereich_einsatz.trigger()
    app.processEvents()
    a = fenster.einsatz_ansicht
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ and fenster.knopf_bereich_einsatz.isChecked()
    assert not fenster.knopf_oeffnen.isVisible() and not fenster.modus_gruppe.isEnabled()      # UI2
    texte = [a.vorrat.item(i).text() for i in range(a.vorrat.count())]
    assert "Stab" in texte and "Klotz" in texte and any("Ohne Höhe" in t and "Höhe fehlt" in t for t in texte)
    assert "Messzeug" in texte                                       # Kopfzeile der Kategorie
    fenster.aktion_bereich_erfassung.trigger()
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG and fenster.knopf_oeffnen.isVisible()


def test_build123d_wird_beim_start_nicht_geladen():
    code = ("import os, sys; os.environ['QT_QPA_PLATFORM'] = 'offscreen'; "
            "import werkzeugkontur.gui, werkzeugkontur.gui_einsatz; "
            "sys.exit(1 if 'build123d' in sys.modules else 0)")
    umgebung = dict(os.environ, PYTHONPATH=str(WURZEL / "src"))
    assert subprocess.run([sys.executable, "-c", code], cwd=WURZEL, env=umgebung, timeout=120).returncode == 0


def test_bibliothek_wird_beim_umschalten_neu_geladen(fenster, ansicht):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.bibliothek_ansicht.umbenennen("klotz", "Würfel")
    fenster.bereich_setzen(BEREICH_EINSATZ)
    texte = [ansicht.vorrat.item(i).text() for i in range(ansicht.vorrat.count())]
    assert "Würfel" in texte and "Klotz" not in texte


# Hinzufügen und Höhenabfrage (S20, S22a)

def test_hinzufuegen_ueber_knopf_doppelklick_und_ziehen(ansicht):
    a = ansicht
    a.schalter_groesse.setChecked(False)                            # Werkzeuge bleiben, wo sie abgelegt werden
    assert a.vorrat_waehlen("stab")
    a.knopf_hinzufuegen.click()
    assert [(p.kennung, p.x_mm, p.y_mm) for p in a.einsatz.werkzeuge] == [("stab", 0.0, 0.0)]
    assert a.gewaehlt == a.einsatz.werkzeuge[0].id
    a.vorrat_waehlen("klotz")
    a.vorrat.itemDoubleClicked.emit(a.vorrat.currentItem())
    assert [p.kennung for p in a.einsatz.werkzeuge] == ["stab", "klotz"]
    # Ziehen: die Liste packt die Kennung in eigene Mime-Daten, die Draufsicht legt an der Mausposition ab
    daten = a.vorrat.mimeData([a.vorrat.currentItem()])
    assert bytes(daten.data(MIME_KENNUNG)).decode() == "klotz"
    ziel = a.draufsicht.mapFromScene(QPointF(10.0, -5.0))           # Szene: y nach unten
    ereignis = QDropEvent(QPointF(ziel), Qt.CopyAction | Qt.MoveAction, daten, Qt.LeftButton, Qt.ShiftModifier)
    a.draufsicht.dropEvent(ereignis)
    assert ereignis.dropAction() == Qt.CopyAction                    # auch mit Umschalt bleibt die Liste
    assert len(a.einsatz.werkzeuge) == 2                             # abgelegt wird nach dem Ziehen
    QApplication.processEvents()
    p = a.einsatz.werkzeuge[-1]
    assert p.kennung == "klotz" and p.x_mm == pytest.approx(10.0, abs=1.0) and p.y_mm == pytest.approx(5.0, abs=1.0)
    assert len(a.items) == 3


def test_hoehe_wird_abgefragt_und_in_der_bibliothek_gespeichert(ansicht, ordner):
    a = ansicht
    gefragt = []
    a.hoehe_abfrage = lambda e: gefragt.append(e.name) or 12.0
    id = a.hinzufuegen("ohne")
    assert gefragt == ["Ohne Höhe"]
    assert Bibliothek.oeffnen(ordner).eintrag("ohne").hoehe_mm == 12.0
    t = next(t for t in a.taschen_liste if t.platzierung.id == id)
    assert t.tiefe_mm == 12.0 and not t.hoehe_fehlt                  # Tiefe = Werkzeughöhe
    a.hinzufuegen("ohne")                                            # Höhe ist jetzt bekannt
    assert gefragt == ["Ohne Höhe"]
    # Schritte: Höhe, Hinzufügen, Hinzufügen
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.einsatz.werkzeuge == [] and Bibliothek.oeffnen(ordner).eintrag("ohne").hoehe_mm == 12.0
    assert a.rueckgaengig().name == "Höhe von „Ohne Höhe“"
    assert Bibliothek.oeffnen(ordner).eintrag("ohne").hoehe_mm is None
    a.wiederholen()
    assert Bibliothek.oeffnen(ordner).eintrag("ohne").hoehe_mm == 12.0


def test_hoehe_abbrechen_gibt_15_mm_und_markierung(ansicht, ordner):
    a = ansicht
    a.hoehe_abfrage = lambda _e: None
    a.eigenschaft_setzen("breite", 2)
    id = a.hinzufuegen("ohne")
    t = a.taschen_liste[0]
    assert t.tiefe_mm == em.TIEFE_OHNE_HOEHE_MM and t.hoehe_fehlt and _p(a, id).tiefe_mm is None
    assert Bibliothek.oeffnen(ordner).eintrag("ohne").hoehe_mm is None
    zelle = a.tabelle.item(0, 0)
    assert "Höhe fehlt" in zelle.text() and zelle.foreground().color() == farbe("warnung")
    assert "hoehe" in [b.art for b in a.befunde] and id not in a.rote_ids()   # nicht rot, nur markiert
    assert "15,0 mm" in a.letzte_meldung


# Verschieben, Drehen, Spiegeln, Duplizieren, Entfernen (S20)

def _maus(view, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    ereignis = QMouseEvent(art, QPointF(punkt), view.viewport().mapToGlobal(QPointF(punkt)), knopf, gedrueckt,
                           tasten)
    QApplication.sendEvent(view.viewport(), ereignis)


def test_verschieben_mit_der_maus_ist_ein_schritt(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    id = a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    start = v.mapFromScene(QPointF(30.0, 0.0))                      # auf dem Stab, rechts der Beschriftung
    ziel = v.mapFromScene(QPointF(30.0 + 20.0, -10.0))              # 20 mm nach rechts, 10 mm nach oben
    _maus(v, QEvent.MouseButtonPress, start)
    for i in range(1, 6):
        zwischen = start + (ziel - start) * i / 5
        _maus(v, QEvent.MouseMove, zwischen, Qt.NoButton)
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton)
    p = _p(a, id)
    assert p.x_mm == pytest.approx(20.0, abs=1.5) and p.y_mm == pytest.approx(10.0, abs=1.5)
    a.rueckgaengig()
    assert (_p(a, id).x_mm, _p(a, id).y_mm) == (0.0, 0.0)            # ein Ziehen, ein Schritt
    a.rueckgaengig()
    assert a.einsatz.werkzeuge == []


def test_pfeiltasten_verschieben(ansicht):
    a = ansicht
    id = a.hinzufuegen("stab")
    QTest.keyClick(a.draufsicht, Qt.Key_Right)
    QTest.keyClick(a.draufsicht, Qt.Key_Right)
    QTest.keyClick(a.draufsicht, Qt.Key_Up, Qt.ShiftModifier)
    assert (_p(a, id).x_mm, _p(a, id).y_mm) == pytest.approx((2.0, 0.1))
    a.rueckgaengig()                                                 # Pfeile hintereinander sind ein Schritt
    assert (_p(a, id).x_mm, _p(a, id).y_mm) == pytest.approx((0.0, 0.0))
    assert a.rueckgaengig().name == "Hinzufügen"


def test_drehen_in_90_grad_schritten_und_frei(ansicht):
    a = ansicht
    id = a.hinzufuegen("stab")
    assert a.aktion_links.shortcut().toString() == "R" and a.aktion_rechts.shortcut().toString() == "Shift+R"
    a.aktion_links.trigger()
    assert _p(a, id).drehung_grad == 90.0
    x0, y0, x1, y1 = a.taschen_liste[0].rahmen()
    assert y1 - y0 > x1 - x0                                         # lange Seite jetzt senkrecht
    a.aktion_rechts.trigger()
    a.aktion_rechts.trigger()
    assert _p(a, id).drehung_grad == 270.0
    a.feld_drehung.setValue(30.0)
    assert _p(a, id).drehung_grad == 30.0
    a.rueckgaengig()
    assert _p(a, id).drehung_grad == 270.0
    a.wiederholen()
    assert _p(a, id).drehung_grad == 30.0


def test_spiegeln_duplizieren_entfernen(ansicht):
    a = ansicht
    a.schalter_groesse.setChecked(False)
    id = a.hinzufuegen("stab")
    a.aktion_spiegeln.trigger()
    assert _p(a, id).gespiegelt
    assert a.aktion_duplizieren.shortcut().toString() == "Ctrl+D"
    a.aktion_duplizieren.trigger()
    assert len(a.einsatz.werkzeuge) == 2
    kopie = a.einsatz.werkzeuge[1]
    assert kopie.id != id and kopie.gespiegelt and a.gewaehlt == kopie.id
    assert (kopie.x_mm, kopie.y_mm) == (10.0, -10.0)
    a.aktion_entfernen.trigger()                                     # Entf nimmt die gewählte Kopie
    assert [p.id for p in a.einsatz.werkzeuge] == [id] and a.gewaehlt is None
    a.rueckgaengig()
    assert [p.id for p in a.einsatz.werkzeuge] == [id, kopie.id]
    a.rueckgaengig()
    a.rueckgaengig()
    assert len(a.einsatz.werkzeuge) == 1 and not _p(a, id).gespiegelt


def test_entf_wirkt_nicht_im_namensfeld(ansicht):
    a = ansicht
    a.hinzufuegen("stab")
    assert a.aktion_entfernen.shortcutContext() == Qt.WidgetWithChildrenShortcut
    assert a.aktion_entfernen in a.draufsicht.actions() and a.aktion_entfernen not in a.feld_name.actions()


def test_groesse_automatisch_nach_jeder_aenderung(ansicht):
    a = ansicht
    assert a.schalter_groesse.isChecked() and not hasattr(a, "knopf_groesse")
    eins = a.hinzufuegen("stab", 30, 50)
    assert (a.einsatz.breite, a.einsatz.tiefe) == (3, 1) and (_p(a, eins).x_mm, _p(a, eins).y_mm) == (0.0, 0.0)
    zwei = a.hinzufuegen("stab", 30, 80)                             # Gruppe 132 × 102 mm mit Offset
    assert (a.einsatz.breite, a.einsatz.tiefe) == (4, 3) and (a.feld_breite.value(), a.feld_tiefe.value()) == (4, 3)
    assert (_p(a, eins).x_mm, _p(a, eins).y_mm) == (-15.0, -40.0) and (_p(a, zwei).x_mm, _p(a, zwei).y_mm) == (15.0, 40.0)
    assert a.befunde == []
    a.rueckgaengig()                                                 # ein Schritt für Ablegen, Größe und Lage
    assert (a.einsatz.breite, a.einsatz.tiefe) == (3, 1) and len(a.einsatz.werkzeuge) == 1
    a.wiederholen()
    a.drehen(90.0, [zwei])                                           # Drehen passt ebenfalls an
    assert a.einsatz.tiefe == 4 and a.befunde == []
    a.entfernen([zwei])
    assert (a.einsatz.breite, a.einsatz.tiefe) == (3, 1) and (_p(a, eins).x_mm, _p(a, eins).y_mm) == (0.0, 0.0)
    # Breite von Hand: Automatik aus, im selben Schritt
    a.feld_breite.setValue(5)
    assert not a.einsatz.groesse_automatisch and not a.schalter_groesse.isChecked()
    a.verschieben([eins], 30, 0)
    assert a.einsatz.breite == 5 and _p(a, eins).x_mm == 30.0
    a.schalter_groesse.setChecked(True)                              # Einschalten passt sofort an, ein Schritt
    assert (a.einsatz.breite, _p(a, eins).x_mm) == (3, 0.0)
    a.rueckgaengig()
    assert (a.einsatz.breite, _p(a, eins).x_mm, a.schalter_groesse.isChecked()) == (5, 30.0, False)


def test_automatik_verschieben_bleibt_im_bin(ansicht):
    a = ansicht
    id = a.hinzufuegen("stab")                                       # 3 × 1: 125,5 breit, Tasche 101
    a.verschieben([id], 5, 0)
    assert _p(a, id).x_mm == 5.0                                     # in der Lücke: bleibt, wo es hingeschoben wurde
    a.verschieben([id], 30, 0)                                       # über den Rand: nur so weit zurück wie nötig
    assert _p(a, id).x_mm == pytest.approx(125.5 / 2 - 2 - 50.5, abs=0.001) and a.befunde == []
    assert a.einsatz.breite == 3


def test_alte_datei_ohne_automatik_bleibt_wie_gelegt(ansicht, tmp_path):
    a = ansicht
    daten = em.Einsatz(breite=4, tiefe=2, werkzeuge=[em.Platzierung("stab", -30, 0)]).nach_json()
    del daten["groesse_automatisch"]
    pfad = tmp_path / "alt.json"
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    assert a.oeffnen(pfad)
    assert not a.schalter_groesse.isChecked()
    a.waehlen(a.einsatz.werkzeuge[0].id)
    QTest.keyClick(a.draufsicht, Qt.Key_Right)
    assert (a.einsatz.breite, a.einsatz.tiefe, a.einsatz.werkzeuge[0].x_mm) == (4, 2, -29.0)


# Drehgriff und Live-Prüfung

def _ziehen(v, start, ziel, schritte=4, tasten=Qt.NoModifier, loslassen=True):
    start, ziel = QPointF(start), QPointF(ziel)
    _maus(v, QEvent.MouseButtonPress, start)
    for i in range(1, schritte + 1):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * i / schritte, Qt.NoButton, tasten=tasten)
    if loslassen:
        _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=tasten)


def _live_abwarten(a):
    """Gedrosselte Live-Prüfung abwarten (unter Last der Suite kann der Timer später feuern)."""
    QTest.qWait(60)
    for _ in range(100):
        if not a._live_uhr.isActive():
            break
        QTest.qWait(20)
    QApplication.processEvents()


def _richtung(v, grad, abstand=60.0):
    """Viewport-Punkt in Richtung `grad` (Modell, gegen den Uhrzeigersinn) vom Ursprung aus."""
    import math
    r = math.radians(grad)
    return QPointF(v.mapFromScene(QPointF(abstand * math.cos(r), -abstand * math.sin(r))))


def test_drehwinkel_rastet_an_5_grad():
    from werkzeugkontur.gui_einsatz import drehwinkel_rasten
    assert drehwinkel_rasten(13.0) == 13.0 and drehwinkel_rasten(14.0) == 15.0 and drehwinkel_rasten(15.6) == 15.0
    assert drehwinkel_rasten(17.4) == 17.0 and drehwinkel_rasten(-1.2) == 0.0
    assert drehwinkel_rasten(14.0, frei=True) == 14.0 and drehwinkel_rasten(15.6, frei=True) == 16.0


def test_drehgriff_dreht_in_grad_schritten_und_rastet_ein(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    id = a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    assert v.griff is not None and v.griff.id == id
    griff = v.griff_punkt()
    # gegen den Uhrzeigersinn: von oben nach links oben, 46° → rastet bei 45° ein
    _ziehen(v, griff, _richtung(v, 90 + 46), loslassen=False)
    assert v.taschenitem(id).rotation() == pytest.approx(-45.0)      # dreht sichtbar mit (Szene: y nach unten)
    assert v.winkel_text == "45°" and _p(a, id).drehung_grad == 0.0  # Modell erst beim Loslassen
    _maus(v, QEvent.MouseButtonRelease, _richtung(v, 90 + 46), gedrueckt=Qt.NoButton)
    assert _p(a, id).drehung_grad == 45.0 and v.winkel_text == ""
    assert v.griff is not None and v.taschenitem(id).rotation() == 0.0   # neu aufgebaut, gedreht gezeichnet
    assert a.rueckgaengig().name == "Drehen" and _p(a, id).drehung_grad == 0.0
    # zwischen den Rastpunkten ganze Grad: 52,5° → 52° oder 53°, beide weiter als 1° vom Raster
    _ziehen(v, v.griff_punkt(), _richtung(v, 90 + 52.5))
    assert _p(a, id).drehung_grad in (52.0, 53.0)
    assert _p(a, id).drehung_grad % 5 != 0
    a.rueckgaengig()
    # mit Umschalt ohne Einrasten, im Uhrzeigersinn: 90° − 34° → 326°
    _ziehen(v, v.griff_punkt(), _richtung(v, 90 - 34), tasten=Qt.ShiftModifier)
    assert _p(a, id).drehung_grad == pytest.approx(326.0, abs=1.0) and _p(a, id).drehung_grad % 1 == 0
    # Klick ohne Ziehen: kein Schritt, alles bleibt
    schritte = len(a.verlauf._zurueck)
    _maus(v, QEvent.MouseButtonPress, v.griff_punkt())
    _maus(v, QEvent.MouseButtonRelease, v.griff_punkt(), gedrueckt=Qt.NoButton)
    assert len(a.verlauf._zurueck) == schritte and v.taschenitem(id).rotation() == 0.0 and v.griff is not None


def test_drehgriff_nur_bei_einem_gewaehlten(ansicht):
    a = ansicht
    eins = a.hinzufuegen("klotz")
    zwei = a.hinzufuegen("klotz")
    assert a.draufsicht.griff.id == zwei
    a.items[eins].setSelected(True)                                  # zwei gewählt: kein Griff
    assert a.draufsicht.griff is None
    a.waehlen(None)
    assert a.draufsicht.griff is None
    a.waehlen(eins)
    assert a.draufsicht.griff.id == eins


def test_strg_z_waehrend_des_drehens_stuerzt_nicht_ab(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    id = a.hinzufuegen("stab")
    a.hinzufuegen("klotz", 0, 40)
    a.waehlen(id)
    app.processEvents()
    v = a.draufsicht
    _ziehen(v, v.griff_punkt(), _richtung(v, 135), loslassen=False)
    a.rueckgaengig()                                                 # Szene neu aufgebaut, Griff gelöscht
    _maus(v, QEvent.MouseMove, _richtung(v, 160), Qt.NoButton)
    _maus(v, QEvent.MouseButtonRelease, _richtung(v, 160), gedrueckt=Qt.NoButton)
    _live_abwarten(a)
    assert _p(a, id).drehung_grad == 0.0 and len(a.einsatz.werkzeuge) == 1
    # dasselbe beim Verschieben mit der Maus
    a.hinzufuegen("klotz", 0, 40)
    app.processEvents()
    start = v.mapFromScene(QPointF(30.0, -_p(a, id).y_mm))
    _ziehen(v, start, QPointF(start) + QPointF(0, 30), loslassen=False)
    a.rueckgaengig()
    _maus(v, QEvent.MouseMove, QPointF(start) + QPointF(0, 40), Qt.NoButton)
    _maus(v, QEvent.MouseButtonRelease, QPointF(start) + QPointF(0, 40), gedrueckt=Qt.NoButton)
    _live_abwarten(a)
    assert len(a.einsatz.werkzeuge) == 1 and v.hinweis == "" and v.griff is not None


def test_live_pruefung_beim_ziehen_ohne_automatik(fenster, ansicht, app):
    """Mit der Programmvorgabe der Rastung (Block 128): ohne Alt rastet die Kante im Abstand des Stegs ein (siehe
    `test_live_pruefung_mit_rastung_haelt_den_steg`), mit Alt gezogen kommt es zum roten Befund."""
    fenster.show()
    a = ansicht
    a.rastung_setzen(rastung.Einstellungen())                       # Programmvorgabe: alles an
    alt = Qt.AltModifier
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)                                 # 167,5 × 83,5 mm, Automatik aus
    eins = a.hinzufuegen("stab", 0, -15)
    zwei = a.hinzufuegen("stab", 0, 15)                              # Steg 8 mm
    app.processEvents()
    assert a.rote_ids() == set()
    v = a.draufsicht
    start = v.mapFromScene(QPointF(30.0, -15.0))                     # auf „zwei“
    _ziehen(v, start, v.mapFromScene(QPointF(30.0, -8.0)), tasten=alt, loslassen=False)    # 7 mm nach unten
    _live_abwarten(a)
    assert a.items[zwei].rot and _p(a, zwei).y_mm == 15.0            # rot, Modell unverändert
    assert v.hinweis.startswith("Steg zu „Stab“ nur ") and "(mindestens 2 mm)" in v.hinweis
    assert a.letzte_meldung == v.hinweis and fenster.statusBar().currentMessage() == v.hinweis
    _maus(v, QEvent.MouseMove, v.mapFromScene(QPointF(30.0, -45.0)), Qt.NoButton, tasten=alt)   # über den Rand
    _live_abwarten(a)
    assert a.items[zwei].rot and v.hinweis == "ragt über den Rand"
    _maus(v, QEvent.MouseMove, QPointF(start) + QPointF(0, -1), Qt.NoButton, tasten=alt)
    _live_abwarten(a)
    assert not a.items[zwei].rot and v.hinweis == ""
    _maus(v, QEvent.MouseMove, v.mapFromScene(QPointF(30.0, -8.0)), Qt.NoButton, tasten=alt)
    _live_abwarten(a)
    _maus(v, QEvent.MouseButtonRelease, v.mapFromScene(QPointF(30.0, -8.0)), gedrueckt=Qt.NoButton, tasten=alt)
    # nach dem Loslassen gilt die normale Anzeige
    assert v.hinweis == "" and a.rote_ids() == {eins, zwei} and a.items[zwei].rot and a.items[eins].rot
    assert "Steg zwischen" in a.label_befunde.text()



def test_live_pruefung_mit_rastung_haelt_den_steg(fenster, ansicht, app):
    """Programmvorgabe der Rastung (Block 128, Peter 28.11.2026): Fluchten über Kreuz zwischen Taschen rasten im
    Abstand des Mindeststegs, das gezogene Werkzeug bleibt grün."""
    fenster.show()
    a = ansicht
    a.rastung_setzen(rastung.Einstellungen())
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    eins = a.hinzufuegen("stab", 0, -15)
    zwei = a.hinzufuegen("stab", 0, 15)
    app.processEvents()
    v = a.draufsicht
    start = v.mapFromScene(QPointF(30.0, -15.0))
    _ziehen(v, start, v.mapFromScene(QPointF(30.0, -8.0)), loslassen=False)    # 7 mm nach unten
    _live_abwarten(a)
    assert not a.items[zwei].rot and v.hinweis == ""
    _maus(v, QEvent.MouseButtonRelease, v.mapFromScene(QPointF(30.0, -8.0)), gedrueckt=Qt.NoButton)
    t = {x.platzierung.id: x.rahmen() for x in a.taschen_liste}
    assert t[zwei][1] - t[eins][3] == pytest.approx(a.einsatz.steg_mm, abs=1e-3)
    assert a.rote_ids() == set()

def test_live_pruefung_mit_automatik_nur_stege(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    eins = a.hinzufuegen("klotz")
    zwei = a.hinzufuegen("klotz", 0, 30)
    app.processEvents()
    v = a.draufsicht
    mitte = _p(a, zwei)
    start = v.mapFromScene(QPointF(mitte.x_mm + 10, -mitte.y_mm))
    _ziehen(v, start, start + (v.mapFromScene(QPointF(0, -60)) - v.mapFromScene(QPointF(0, 0))), loslassen=False)
    _live_abwarten(a)
    assert v.hinweis == "" and not a.items[zwei].rot                  # weit draußen, aber der Bin wächst mit
    ziel = v.mapFromScene(QPointF(mitte.x_mm + 10, -_p(a, eins).y_mm))
    _maus(v, QEvent.MouseMove, ziel, Qt.NoButton)                    # auf „eins“
    _live_abwarten(a)
    assert v.hinweis == "überlappt „Klotz“" and a.items[zwei].rot and a.items[eins].rot
    _maus(v, QEvent.MouseMove, start, Qt.NoButton)                   # zurück, dann loslassen
    _maus(v, QEvent.MouseButtonRelease, start, gedrueckt=Qt.NoButton)
    assert v.hinweis == "" and a.letzte_meldung == "" and a.befunde == []


def test_live_pruefung_beim_drehen(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 3)
    a.eigenschaft_setzen("tiefe", 3)                                 # 125,5 × 125,5 mm
    eins = a.hinzufuegen("stab", 0, 0)
    a.hinzufuegen("klotz", 0, 40)
    a.waehlen(eins)
    app.processEvents()
    v = a.draufsicht
    _ziehen(v, v.griff_punkt(), _richtung(v, 180), loslassen=False)  # 90°: Stab steht senkrecht, trifft den Klotz
    _live_abwarten(a)
    assert v.winkel_text == "90°" and a.items[eins].rot and "Klotz" in v.hinweis
    _maus(v, QEvent.MouseButtonRelease, _richtung(v, 180), gedrueckt=Qt.NoButton)
    assert _p(a, eins).drehung_grad == 90.0 and eins in a.rote_ids()


# Tiefe und Offset (S22, S23)

def test_tiefe_und_offset_ueberschreiben_und_zuruecksetzen(ansicht):
    a = ansicht
    id = a.hinzufuegen("stab")
    assert a.tabelle.item(0, 1).text() == "10,0 mm" and not a.tabelle.item(0, 1).font().bold()
    a.feld_wz_tiefe.setValue(6.0)
    a.feld_wz_offset.setValue(2.5)
    p = _p(a, id)
    assert (p.tiefe_mm, p.offset_mm) == (6.0, 2.5)
    assert a.tabelle.item(0, 1).text() == "6,0 mm" and a.tabelle.item(0, 1).font().bold()
    assert a.tabelle.item(0, 2).font().bold() and a.tabelle.item(0, 2).foreground().color() == farbe("akzent")
    assert a.knopf_standard.isEnabled()
    a.knopf_standard.click()
    p = _p(a, id)
    assert (p.tiefe_mm, p.offset_mm) == (None, None)
    assert a.tabelle.item(0, 1).text() == "10,0 mm" and not a.tabelle.item(0, 1).font().bold()
    assert not a.knopf_standard.isEnabled()
    a.rueckgaengig()
    assert (_p(a, id).tiefe_mm, _p(a, id).offset_mm) == (6.0, 2.5)
    # Standard des Einsatzes wirkt auf alle ohne eigenen Wert
    a.knopf_standard.click()
    a.feld_taschentiefe.setValue(20.0)
    assert a.taschen_liste[0].tiefe_mm == 20.0 and not a.tabelle.item(0, 1).font().bold()
    a.feld_taschentiefe.setValue(0.0)                               # „Werkzeughöhe“
    assert a.einsatz.tiefe_mm is None and a.taschen_liste[0].tiefe_mm == 10.0


def test_werkzeughoehe_text():
    from werkzeugkontur.gui_einsatz import werkzeughoehe_text
    assert werkzeughoehe_text([]) == ""
    assert werkzeughoehe_text([12.0]) == "Werkzeughöhe 12,0 mm"
    assert werkzeughoehe_text([10.0, 10.0]) == "Werkzeughöhe 10,0 mm"
    assert werkzeughoehe_text([5.0, 10.0, 7.25]) == "Werkzeughöhen 5,0 bis 10,0 mm"
    assert werkzeughoehe_text([None]) == "Werkzeughöhe fehlt"
    assert werkzeughoehe_text([10.0, None, 0.0]) == "Werkzeughöhe 10,0 mm · 2 Werkzeuge ohne Höhe"
    assert werkzeughoehe_text([5.0, 10.0, None]) == "Werkzeughöhen 5,0 bis 10,0 mm · 1 Werkzeug ohne Höhe"
    # gerundet wie das Tiefenfeld (eine Stelle, 7,25 → 7,3), gleich gerundete Höhen sind eine
    assert werkzeughoehe_text([7.25]) == "Werkzeughöhe 7,3 mm"
    assert werkzeughoehe_text([2.15]) == "Werkzeughöhe 2,1 mm"      # wie das Feld (binär 2,1499…)
    assert werkzeughoehe_text([10.0, 10.02]) == "Werkzeughöhe 10,0 mm"
    from werkzeugkontur.gui_einsatz import werkzeug_hoehe_text
    assert werkzeug_hoehe_text(10.0, 10.04) == "Werkzeughöhe 10,0 mm"
    assert werkzeug_hoehe_text(10.0, 14.0) == "Werkzeughöhe 10,0 mm · Bibliothek 14,0 mm"
    assert werkzeug_hoehe_text(10.0, None) == "Werkzeughöhe 10,0 mm · Bibliothek ohne Höhe"
    assert werkzeug_hoehe_text(10.0) == "Werkzeughöhe 10,0 mm · nicht in der Bibliothek"


def test_werkzeughoehe_unter_den_tiefenfeldern(ansicht):
    """Nacharbeit Block 146: unter der Tiefe steht immer die wirksame Werkzeughöhe, auch nach einer Änderung."""
    a = ansicht
    assert a.label_taschen_hoehe.isHidden() and a.label_taschen_hoehe.text() == ""        # leer: nichts
    assert a.label_wz_hoehe.isHidden() and a.label_wz_hoehe.text() == ""
    stab = a.hinzufuegen("stab")
    a.waehlen(stab)
    assert a.label_wz_hoehe.text() == "Werkzeughöhe 10,0 mm" and a.label_wz_hoehe.isVisibleTo(a)
    assert a.label_taschen_hoehe.text() == "Werkzeughöhe 10,0 mm"
    a.feld_wz_tiefe.setValue(6.0)
    assert _p(a, stab).tiefe_mm == 6.0 and a.label_wz_hoehe.text() == "Werkzeughöhe 10,0 mm"
    a.feld_taschentiefe.setValue(20.0)
    assert a.label_taschen_hoehe.text() == "Werkzeughöhe 10,0 mm"
    klotz = a.hinzufuegen("klotz")
    assert a.label_taschen_hoehe.text() == "Werkzeughöhen 5,0 bis 10,0 mm"
    a.waehlen(klotz)
    assert a.label_wz_hoehe.text() == "Werkzeughöhe 5,0 mm"
    a.hoehe_abfrage = lambda _e: None                               # Abfrage abgebrochen: Höhe fehlt
    ohne = a.hinzufuegen("ohne")
    a.waehlen(ohne)
    assert a.label_wz_hoehe.text() == "Werkzeughöhe fehlt"
    assert a.label_taschen_hoehe.text() == "Werkzeughöhen 5,0 bis 10,0 mm · 1 Werkzeug ohne Höhe"
    a.hoehe_eintragen("ohne", 8.0)
    assert a.label_wz_hoehe.text() == "Werkzeughöhe 8,0 mm"
    a.waehlen(None)
    assert a.label_wz_hoehe.isHidden() and a.label_wz_hoehe.text() == ""


# Prüfungen (S21a, S35)

def test_steg_unterschreitung_wird_rot(ansicht):
    a = ansicht
    a.eigenschaft_setzen("breite", 3)
    a.eigenschaft_setzen("tiefe", 2)
    eins = a.hinzufuegen("stab", 0, -12.0)
    zwei = a.hinzufuegen("stab", 0, 10.0)                            # Steg 1 mm statt 2 mm (Offset 0,5)
    assert a.rote_ids() == {eins, zwei}
    assert a.items[eins].rot and a.items[zwei].rot
    assert a.rahmen_befunde.isVisibleTo(a) and "Steg" in a.label_befunde.text()
    a.feld_steg.setValue(0.5)
    assert a.rote_ids() == set() and not a.items[eins].rot and not a.rahmen_befunde.isVisibleTo(a)
    a.rueckgaengig()
    assert a.items[zwei].rot
    # Pfeil nach oben bis Abstand reicht
    a.waehlen(zwei)
    a.verschieben([zwei], 0, 1.0)
    assert a.rote_ids() == set()


def test_druckbett_aus_den_optionen(fenster, ansicht):
    a = ansicht
    a.eigenschaft_setzen("breite", 7)
    a.eigenschaft_setzen("tiefe", 7)                                 # 293,5 × 293,5 mm passt auf beide
    assert a.befunde == []
    a.eigenschaft_setzen("breite", 8)                                # 335,5 mm passt auf keins
    assert [b.art for b in a.befunde] == ["druckbett"] and "eine Düse" in a.befunde[0].text
    assert a.label_druckbett.text() == "325 × 320 mm"
    fenster.optionen_anwenden(fenster.optionen.mit_druckbett(em.H2D_ZWEI_DUESEN))
    assert a.druckbett is em.H2D_ZWEI_DUESEN and "zwei Düsen" in a.befunde[0].text
    a.rueckgaengig()                                                 # das Druckbett ist kein Schritt
    assert a.einsatz.breite == 7 and a.druckbett is em.H2D_ZWEI_DUESEN


# Eigenschaften des Einsatzes (S28 bis S30) im Verlauf

def test_eigenschaften_sind_schritte(ansicht):
    a = ansicht
    a.feld_breite.setValue(4)
    a.feld_hoehe.setValue(5)
    a.schalter_lippe.setChecked(False)
    a.schalter_schrauben.setChecked(True)
    a.feld_magnet_d.setValue(6.0)
    a.auswahl_muster.setCurrentIndex(1)
    a.auswahl_muster.activated.emit(1)
    a.feld_offset.setValue(1.5)
    a.feld_name.setText("Schublade links")
    a.feld_name.editingFinished.emit()
    e = a.einsatz
    assert (e.breite, e.hoehe, e.lippe, e.offset_mm, e.name) == (4, 5, False, 1.5, "Schublade links")
    assert e.loecher.schrauben and e.loecher.magnet_durchmesser_mm == 6.0 and e.loecher.muster.value == "ecken"
    for _ in range(8):
        assert a.rueckgaengig() is not None
    e = a.einsatz
    assert (e.breite, e.hoehe, e.lippe, e.offset_mm, e.name) == (1, None, True, 0.5, "Einsatz")
    assert not e.loecher.schrauben and a.feld_hoehe.value() == 0 and a.feld_hoehe.text() == "automatisch"


def test_zahlfeld_ziehen_verschmilzt(ansicht):
    a = ansicht
    for wert in (2.5, 3.0, 3.5):
        a.feld_steg.setValue(wert)
    a.rueckgaengig()
    assert a.einsatz.steg_mm == em.STEG_STANDARD_MM and not a.verlauf.rueckgaengig_moeglich


# Speichern und Öffnen (S60)

def test_speichern_und_oeffnen_meldet_fehlende_eintraege(ansicht, tmp_path, ordner):
    a = ansicht
    einsaetze = ordner.parent / "Einsätze"
    assert a.einsatzordner() == einsaetze
    namen = []
    a.name_abfrage = lambda v: namen.append(v) or "Messzeug oben"
    a.hinzufuegen("stab", 0, -10)
    pfad = a.speichern()                                           # neu: Name abfragen, ohne Dateidialog (S67)
    assert pfad == einsaetze / "Messzeug oben.json" and pfad.exists()
    assert namen == ["Einsatz"] and a.einsatz.name == "Messzeug oben" and not a.geaendert
    a.verschieben([a.einsatz.werkzeuge[0].id], 1, 0)
    assert a.speichern() == pfad and len(namen) == 1               # bekannte Datei: ohne Abfrage
    # ein Eintrag verschwindet aus der Bibliothek
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["werkzeuge"].append({"kennung": "weg0001", "x_mm": 0, "y_mm": 10})
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    assert a.neu() and a.einsatz.werkzeuge == [] and not a.verlauf.rueckgaengig_moeglich
    a.oeffnen_abfrage = lambda o: pfad if o == einsaetze else None
    assert a.oeffnen()
    assert a.einsatz.name == "Messzeug oben" and len(a.einsatz.werkzeuge) == 2
    assert "weg0001" in a.letzte_meldung and "fehlt" in a.label_befunde.text()
    assert "fehlt in der Bibliothek" in a.tabelle.item(1, 0).text()
    assert a.einsatz.werkzeuge[0].x_mm == 1.0


def test_neuer_einsatz_mit_belegtem_namen_bekommt_zaehler(ansicht, ordner):
    a = ansicht
    a.name_abfrage = lambda v: v
    a.eigenschaft_setzen("name", "Fach")
    erste = a.speichern()
    assert a.neu()
    a.eigenschaft_setzen("name", "Fach")
    zweite = a.speichern()
    assert erste.name == "Fach.json" and zweite.name == "Fach (2).json"
    assert {d.name for d in a.einsaetze().dateien} == {"Fach"} and len(a.einsaetze().dateien) == 2
    a.name_abfrage = lambda v: None                                 # Abbrechen: nichts gespeichert
    assert a.neu() and a.speichern() is None and len(a.einsaetze().dateien) == 2


def test_kopie_exportieren_und_importieren(ansicht, ordner, tmp_path):
    a = ansicht
    a.name_abfrage = lambda v: v
    a.hinzufuegen("stab")
    eigen = a.speichern()
    aussen = tmp_path / "aussen" / "Weitergabe.json"
    assert a.kopie_exportieren(aussen) == aussen and aussen.exists()
    assert a.pfad == eigen and len(a.einsaetze().dateien) == 1     # die Kopie zählt nicht
    assert a.kopie_exportieren(ordner.parent / "Einsätze" / "Doppelt.json") is None   # nicht in den Ordner
    assert "dieselbe Kennung" in a.letzte_meldung
    # Import: die Kennung gibt es schon, die Kopie bekommt eine neue
    assert a.importieren(aussen)
    assert a.pfad == ordner.parent / "Einsätze" / "Weitergabe.json" and "neue Kennung" in a.letzte_meldung
    kennungen = [d.kennung for d in a.einsaetze().dateien]
    assert len(kennungen) == 2 and len(set(kennungen)) == 2 and a.einsatz.kennung in kennungen
    # Öffnen einer Datei von außerhalb importiert ebenfalls
    a.oeffnen_abfrage = lambda _o: aussen
    assert a.oeffnen() and a.pfad.parent == ordner.parent / "Einsätze" and a.pfad.name == "Weitergabe (2).json"
    assert aussen.exists() and len(a.einsaetze().dateien) == 3
    kaputt = tmp_path / "kaputt.json"
    kaputt.write_text("{kein json", encoding="utf-8")
    assert not a.importieren(kaputt) and "Importieren fehlgeschlagen" in a.letzte_meldung


def test_doppelte_kennung_beim_laden(fenster, ordner):
    einsaetze = ordner.parent / "Einsätze"
    einsaetze.mkdir()
    daten = em.Einsatz(name="Alt", kennung="gleich01").nach_json()
    (einsaetze / "alt.json").write_text(json.dumps(daten), encoding="utf-8")
    (einsaetze / "jung.json").write_text(json.dumps({**daten, "name": "Jung"}), encoding="utf-8")
    os.utime(einsaetze / "alt.json", (1_700_000_000, 1_700_000_000))
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    assert "jung.json" in a.letzte_meldung and "neue Kennung" in a.letzte_meldung
    assert json.loads((einsaetze / "alt.json").read_text(encoding="utf-8"))["kennung"] == "gleich01"
    assert json.loads((einsaetze / "jung.json").read_text(encoding="utf-8"))["kennung"] != "gleich01"


def test_ungespeichertes_wird_nur_nach_rueckfrage_verworfen(ansicht):
    a = ansicht
    fragen = []
    a.rueckfrage = lambda titel, _text: fragen.append(titel) or False
    a.hinzufuegen("stab")
    assert not a.neu() and len(a.einsatz.werkzeuge) == 1 and fragen == ["Einsatz nicht gespeichert"]
    a.rueckfrage = lambda *_a: True
    assert a.neu() and a.einsatz.werkzeuge == []


# Rückgängig im Hauptfenster (S61)

def test_strg_z_im_hauptfenster_wirkt_auf_den_einsatz(fenster, ansicht):
    a = ansicht
    assert not fenster.aktion_rueckgaengig.isEnabled()
    a.hinzufuegen("stab")
    assert fenster.aktion_rueckgaengig.isEnabled() and not fenster.aktion_wiederholen.isEnabled()
    fenster.aktion_rueckgaengig.trigger()
    assert a.einsatz.werkzeuge == [] and fenster.aktion_wiederholen.isEnabled()
    assert fenster.statusBar().currentMessage() == "Rückgängig: Hinzufügen."
    fenster.aktion_wiederholen.trigger()
    assert len(a.einsatz.werkzeuge) == 1
    fenster.bereich_setzen(BEREICH_ERFASSUNG)                      # Erfassung hat ihren eigenen, leeren Verlauf
    assert not fenster.aktion_rueckgaengig.isEnabled()


# Export (S33, S35)

def test_export_fragt_bei_befunden(ansicht, tmp_path, monkeypatch):
    from werkzeugkontur import gui_exportdialog as ged
    a = ansicht
    a.schalter_groesse.setChecked(False)
    a.hinzufuegen("stab")                                            # ragt aus dem 1 × 1 heraus
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append(text) or False
    monkeypatch.setattr(ged, "export_fragen", lambda *_a, **_k: pytest.fail("ohne Zustimmung kein Export-Dialog"))
    assert a.exportieren() == [] and "ragt über den Rand" in fragen[0]
    assert a.letzte_meldung == "Nicht exportiert."


def test_export_schreibt_stl_step_3mf_dxf_svg(ansicht, tmp_path, export_wahl):
    pytest.importorskip("build123d")
    a = ansicht
    a.vorrat_waehlen("klotz")
    a.knopf_hinzufuegen.click()                                      # Automatik: kleinste Größe
    assert a.befunde == []
    aufrufe = []
    export_wahl(tmp_path / "Einsätze" / "klotz", aufrufe=aufrufe)     # Standardformate des Export-Dialogs
    pfade = a.exportieren()
    assert [p.suffix for p in pfade] == [".stl", ".step", ".3mf", ".dxf", ".svg"]
    assert all(p.exists() and p.stat().st_size > 0 for p in pfade)
    assert aufrufe[0]["ziel"].name == "Einsatz 2x1x2" and aufrufe[0]["ziel"].parent == a.einsatzordner()
    assert "Einsatz 2 × 1 × 2" in a.letzte_meldung
    from werkzeugkontur import netzdatei as nd
    import zipfile
    with zipfile.ZipFile(pfade[2]) as z:                             # H2D: Bambu-Variante (Block 121)
        assert b"PasstScho-" in z.read("3D/3dmodel.model") and nd.BAMBU_EINSTELLUNGEN not in z.namelist()


# Griffmulden (S25)

def _mm(v, x, y):
    """Viewport-Punkt zu Modellkoordinaten in mm (y nach oben)."""
    return QPointF(v.mapFromScene(QPointF(x, -y)))


def _feste_groesse(a, breite=4, tiefe=3):
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", breite)
    a.eigenschaft_setzen("tiefe", tiefe)                             # 4 × 3: 167,5 × 125,5 mm


def _mulde(a, id):
    return next(m for m in a.mulden_liste if m.id == id)


def _vorschau(v):
    from werkzeugkontur.gui_einsatz import MuldeItem
    return [i for i in v.szene.items() if isinstance(i, MuldeItem) and i.vorschau]


def test_griffmulde_aufziehen_haengt_am_werkzeug(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    id = a.hinzufuegen("stab")                                       # 100 × 20 um den Ursprung
    app.processEvents()
    v = a.draufsicht
    assert a.aktion_mulde.shortcut().toString() == "G"
    a.aktion_mulde.trigger()
    assert v.mulden_modus and a.knopf_mulde.isChecked()
    _ziehen(v, _mm(v, 20, -25), _mm(v, 20, 25), loslassen=False)
    vorschau = _vorschau(v)
    assert len(vorschau) == 1 and vorschau[0].breite == em.MULDE_BREITE_MM
    assert vorschau[0].sceneBoundingRect().height() == pytest.approx(72.0, abs=2.0)   # 50 mm Achse + 20 mm breit
    assert _p(a, id).mulden == [] and v.winkel_text == "90° · 50 mm"
    _maus(v, QEvent.MouseButtonRelease, _mm(v, 20, 25), gedrueckt=Qt.NoButton)
    assert not v.mulden_modus and not a.knopf_mulde.isChecked() and _vorschau(v) == []
    assert len(_p(a, id).mulden) == 1                                # verankert: im Rahmen des Stabs (Mitte 50, 10)
    g = _p(a, id).mulden[0]
    assert (g.x1_mm, g.y1_mm, g.x2_mm, g.y2_mm) == pytest.approx((70, -15, 70, 35), abs=1.0)
    assert a.mulde_gewaehlt == g.id and a.gewaehlt is None and a.mulden_items[g.id].isSelected()
    assert not a.items[id].isSelected() and v.griff is None and len(v.mulden_griffe()) == 4
    assert a.items[id].umriss is not None                            # Gesamtumriss mit der Mulde
    assert a.items[id].umriss.boundingRect().height() > 60
    assert "Griffmulde an „Stab“" in a.mulden_items[g.id].toolTip() and a.label_mulde.text() == "Griffmulde an „Stab“"
    assert a.rueckgaengig().name == "Griffmulde" and _p(a, id).mulden == [] and a.mulde_gewaehlt is None
    assert a.items[id].umriss is None


def test_griffmulde_klick_rund_und_frei(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    a.hinzufuegen("klotz", -50, 0)
    app.processEvents()
    v = a.draufsicht
    QTest.keyClick(v, Qt.Key_G)
    assert v.mulden_modus
    punkt = _mm(v, 30, 20)                                           # neben dem Klotz
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseMove, punkt + QPointF(1, 0), Qt.NoButton)   # unter 1 mm: Klick
    _maus(v, QEvent.MouseButtonRelease, punkt + QPointF(1, 0), gedrueckt=Qt.NoButton)
    assert len(a.einsatz.mulden) == 1 and a.einsatz.werkzeuge[0].mulden == []
    g = a.einsatz.mulden[0]
    assert (g.x1_mm, g.y1_mm) == (g.x2_mm, g.y2_mm) and (g.x1_mm, g.y1_mm) == pytest.approx((30, 20), abs=1.0)
    assert _mulde(a, g.id).platzierung_id is None and a.letzte_meldung == "Freie Griffmulde gesetzt."
    assert a.label_mulde.text() == "Griffmulde frei" and "rund" in a.label_mulde_info.text()
    # Klick auf den Klotz: runde Mulde, an ihm verankert
    a.aktion_mulde.trigger()
    _maus(v, QEvent.MouseButtonPress, _mm(v, -60, 0))
    _maus(v, QEvent.MouseButtonRelease, _mm(v, -60, 0), gedrueckt=Qt.NoButton)
    assert len(a.einsatz.werkzeuge[0].mulden) == 1 and len(a.einsatz.mulden) == 1
    assert a.einsatz.werkzeuge[0].x_mm == -50                        # Klotz nicht verschoben


def test_griffmulde_esc_bricht_ab(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    schritte = len(a.verlauf._zurueck)
    a.knopf_mulde.click()
    assert v.mulden_modus
    _ziehen(v, _mm(v, 20, -25), _mm(v, 20, 25), loslassen=False)
    QTest.keyClick(v, Qt.Key_Escape)
    assert not v.mulden_modus and not a.knopf_mulde.isChecked() and _vorschau(v) == []
    _maus(v, QEvent.MouseButtonRelease, _mm(v, 20, 25), gedrueckt=Qt.NoButton)
    assert len(a.verlauf._zurueck) == schritte and a.einsatz.werkzeuge[0].mulden == []
    assert a.einsatz.werkzeuge[0].x_mm == 0.0
    a.aktion_mulde.trigger()                                         # Esc ohne Ziehen schaltet nur aus
    QTest.keyClick(v, Qt.Key_Escape)
    assert not v.mulden_modus


def test_griffmulde_griffe_verschieben_und_laengen(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.mulde_anlegen((20, -25), (20, 25))
    app.processEvents()
    v = a.draufsicht
    mitte = v.mulden_griff_punkt("mitte")
    assert (mitte - _mm(v, 20, 0)).manhattanLength() < 2
    ziel = mitte + (_mm(v, 30, 0) - _mm(v, 20, 0))                   # 10 mm nach rechts
    _ziehen(v, mitte, ziel, loslassen=False)
    item = a.mulden_items[id]
    assert item.mapToScene(item.a).x() == pytest.approx(30.0, abs=1.0)            # Vorschau
    assert _mulde(a, id).a == pytest.approx((20, -25), abs=0.01)                  # Modell erst beim Loslassen
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton)
    m = _mulde(a, id)
    assert m.a == pytest.approx((30, -25), abs=1.0) and m.b == pytest.approx((30, 25), abs=1.0)
    assert m.platzierung_id == pid and a.mulde_gewaehlt == id      # bleibt verankert und gewählt
    # Spitze b (10 mm über dem Achsende) 10 mm weiter ziehen: Achse 60 mm
    spitze = v.mulden_griff_punkt("b")
    assert (spitze - _mm(v, m.b[0], m.b[1] + 10)).manhattanLength() < 2
    _ziehen(v, spitze, spitze + (_mm(v, 0, 10) - _mm(v, 0, 0)))
    m = _mulde(a, id)
    assert m.b == pytest.approx((30, 35), abs=1.0) and m.a == pytest.approx((30, -25), abs=1.0)
    assert m.achslaenge_mm == pytest.approx(60.0, abs=1.5)
    # Spitze a bis kurz vor die Spitze b ziehen: rund
    spitze = v.mulden_griff_punkt("a")
    _ziehen(v, spitze, _mm(v, m.b[0], m.b[1] - 5))
    assert _mulde(a, id).achslaenge_mm == pytest.approx(0.0, abs=1e-6)
    # je Ziehen ein Schritt
    assert a.rueckgaengig().name == "Griffmulde ändern" and _mulde(a, id).achslaenge_mm == pytest.approx(60, abs=1.5)
    assert a.rueckgaengig().name == "Griffmulde ändern" and _mulde(a, id).b == pytest.approx((30, 25), abs=1.0)
    assert a.rueckgaengig().name == "Griffmulde verschieben" and _mulde(a, id).a == pytest.approx((20, -25), abs=0.01)
    assert a.rueckgaengig().name == "Griffmulde"


def test_griffmulde_eigenschaften(ansicht):
    a = ansicht
    _feste_groesse(a)
    a.eigenschaft_setzen("hoehe", 3)
    pid = a.hinzufuegen("stab")                                      # Taschentiefe 10 mm
    assert not a.feld_mulde_breite.isEnabled() and a.label_mulde.text() == "Keine Griffmulde gewählt"
    id = a.mulde_anlegen((20, -25), (20, 25))
    assert a.feld_mulde_breite.isEnabled() and a.feld_mulde_breite.value() == 20.0
    assert a.feld_mulde_tiefe.value() == 0.0 and a.feld_mulde_tiefe.text() == "wie Tasche"
    assert not a.knopf_mulde_tiefe.isEnabled() and "Wirksam 10,0 mm tief" in a.label_mulde_info.text()
    a.feld_mulde_breite.setValue(30.0)
    a.feld_mulde_rundung.setValue(5.0)
    a.feld_mulde_tiefe.setValue(6.0)
    g = _p(a, pid).mulden[0]
    assert (g.breite_mm, g.rundung_mm, g.tiefe_mm) == (30.0, 5.0, 6.0)
    assert a.knopf_mulde_tiefe.isEnabled() and a.feld_mulde_tiefe.font().bold()
    assert "Wirksam 6,0 mm tief" in a.label_mulde_info.text()
    assert a.mulden_items[id].breite == 30.0
    a.knopf_mulde_tiefe.click()                                      # Zurücksetzen: wie die Tasche
    assert _p(a, pid).mulden[0].tiefe_mm is None and a.feld_mulde_tiefe.text() == "wie Tasche"
    a.feld_mulde_tiefe.setValue(60.0)                                # Höhe 3 lässt das nicht zu
    assert _mulde(a, id).begrenzt and "begrenzt" in a.label_mulde_info.text()
    assert a.mulden_items[id].rot and id in a.rote_mulden() and pid not in a.rote_ids()
    assert "zu tief" in a.mulden_items[id].toolTip()
    for name in ("Tiefe der Griffmulde", "Tiefe der Griffmulde", "Tiefe der Griffmulde", "Rundung der Griffmulde",
                 "Breite der Griffmulde"):
        assert a.rueckgaengig().name == name
    g = _p(a, pid).mulden[0]
    assert (g.breite_mm, g.rundung_mm, g.tiefe_mm) == (20.0, em.MULDE_RUNDUNG_MM, None)
    assert a.mulde_gewaehlt == id                                    # bleibt gewählt


def _in_richtung(v, start, grad, abstand):
    """Viewport-Punkt `abstand` mm von `start` (mm, Bin) in Richtung `grad`."""
    import math
    r = math.radians(grad)
    return _mm(v, start[0] + abstand * math.cos(r), start[1] + abstand * math.sin(r))


def test_griffmulde_endgriff_rastet_winkel(fenster, ansicht, app):
    from werkzeugkontur.gui_einsatz import achsenwinkel
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    id = a.mulde_anlegen((-40, 40), (0, 40))                         # frei, waagerecht, Achse 40 mm
    app.processEvents()
    v = a.draufsicht
    v.scale(4, 4)                                                    # feiner als 0,1° je Pixel
    # Spitze b (10 mm hinter dem Achsende) auf 0,6° über der Waagerechten: rastet bei 0° ein
    _ziehen(v, v.mulden_griff_punkt("b"), _in_richtung(v, (-40, 40), 0.6, 50), loslassen=False)
    assert v.winkel_text == "0° · 40 mm" and _mulde(a, id).b == pytest.approx((0, 40), abs=0.01)
    _maus(v, QEvent.MouseButtonRelease, _in_richtung(v, (-40, 40), 0.6, 50), gedrueckt=Qt.NoButton)
    assert v.winkel_text == ""                                       # nach dem Loslassen weg
    m = _mulde(a, id)
    assert m.a == pytest.approx((-40, 40), abs=0.01) and m.b == pytest.approx((0, 40), abs=0.01)
    # 8° liegt 2° neben dem Raster: ganze Grad, kein Fang; Länge in ganzen mm, fester Endpunkt a bleibt
    _ziehen(v, v.mulden_griff_punkt("b"), _in_richtung(v, (-40, 40), 8, 50.3), loslassen=False)
    assert v.winkel_text == "8° · 40 mm"
    _maus(v, QEvent.MouseButtonRelease, _in_richtung(v, (-40, 40), 8, 50.3), gedrueckt=Qt.NoButton)
    m = _mulde(a, id)
    assert achsenwinkel(m.a, m.b) == 8.0 and m.achslaenge_mm == pytest.approx(40.0, abs=1e-3)
    assert m.a == pytest.approx((-40, 40), abs=0.01) and v.winkel_text == ""
    # 4° rastet ohne Umschalt bei 5° ein, mit Umschalt nicht
    _ziehen(v, v.mulden_griff_punkt("b"), _in_richtung(v, (-40, 40), 4, 50), loslassen=False)
    assert v.winkel_text == "5° · 40 mm"
    _maus(v, QEvent.MouseButtonRelease, _in_richtung(v, (-40, 40), 4, 50), gedrueckt=Qt.NoButton)
    assert achsenwinkel(_mulde(a, id).a, _mulde(a, id).b) == 5.0
    _ziehen(v, v.mulden_griff_punkt("b"), _in_richtung(v, (-40, 40), 4, 50), tasten=Qt.ShiftModifier)
    m = _mulde(a, id)
    assert achsenwinkel(m.a, m.b) == 4.0 and m.achslaenge_mm == pytest.approx(40.0, abs=1e-3)
    assert a.rueckgaengig().name == "Griffmulde ändern" and achsenwinkel(_mulde(a, id).a, _mulde(a, id).b) == 5.0


def test_griffmulde_aufziehen_rastet_winkel(fenster, ansicht, app):
    from werkzeugkontur.gui_einsatz import achsenwinkel
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    app.processEvents()
    v = a.draufsicht
    v.scale(4, 4)
    a.aktion_mulde.trigger()
    start = _mm(v, -40, -30)
    _ziehen(v, start, _in_richtung(v, (-40, -30), 90.8, 30.3), loslassen=False)
    assert v.winkel_text == "90° · 30 mm"
    _maus(v, QEvent.MouseButtonRelease, _in_richtung(v, (-40, -30), 90.8, 30.3), gedrueckt=Qt.NoButton)
    assert v.winkel_text == ""
    m = a.mulden_liste[0]
    assert achsenwinkel(m.a, m.b) == 90.0 and m.achslaenge_mm == pytest.approx(30.0, abs=1e-3)
    assert m.a == pytest.approx((-40, -30), abs=0.5)                 # Startpunkt bleibt
    # mit Umschalt kein Fang
    a.aktion_mulde.trigger()
    _ziehen(v, _mm(v, -20, -30), _in_richtung(v, (-20, -30), 4, 30), tasten=Qt.ShiftModifier)
    m = a.mulden_liste[-1]
    assert achsenwinkel(m.a, m.b) == 4.0 and m.achslaenge_mm == pytest.approx(30.0, abs=1e-3)


def test_griffmulde_winkel_und_laenge_im_feld(fenster, ansicht, app):
    from werkzeugkontur.gui_einsatz import achsenwinkel
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    a.drehung_setzen(pid, 30.0)                                      # Winkel gilt im Bin, nicht im Werkzeug
    id = a.mulde_anlegen((20, -25), (20, 25))
    assert _mulde(a, id).platzierung_id == pid
    assert a.feld_mulde_winkel.isEnabled() and a.feld_mulde_winkel.value() == 90.0
    assert a.feld_mulde_laenge.value() == 50.0
    a.feld_mulde_winkel.setValue(0.0)                                # dreht um die Mitte (20, 0)
    m = _mulde(a, id)
    assert m.a == pytest.approx((-5, 0), abs=0.01) and m.b == pytest.approx((45, 0), abs=0.01)
    assert m.platzierung_id == pid and a.mulde_gewaehlt == id      # bleibt verankert und gewählt
    a.feld_mulde_laenge.setValue(30.0)                               # streckt um die Mitte
    m = _mulde(a, id)
    assert m.a == pytest.approx((5, 0), abs=0.01) and m.b == pytest.approx((35, 0), abs=0.01)
    a.feld_mulde_winkel.setValue(135.0)
    m = _mulde(a, id)
    assert achsenwinkel(m.a, m.b) == 135.0 and m.achslaenge_mm == pytest.approx(30.0, abs=1e-3)
    assert ((m.a[0] + m.b[0]) / 2, (m.a[1] + m.b[1]) / 2) == pytest.approx((20, 0), abs=0.01)
    assert a.rueckgaengig().name == "Winkel der Griffmulde"
    assert a.rueckgaengig().name == "Länge der Griffmulde"
    assert _mulde(a, id).achslaenge_mm == pytest.approx(50, abs=1e-3)
    assert a.rueckgaengig().name == "Winkel der Griffmulde" and _mulde(a, id).a == pytest.approx((20, -25), abs=0.01)
    assert a.feld_mulde_winkel.value() == 90.0 and _mulde(a, id).platzierung_id == pid
    # runde Mulde: kein Winkel; Länge macht sie waagerecht lang
    rund = a.mulde_anlegen((60, 40), (60, 40))
    assert a.mulde_gewaehlt == rund and not a.feld_mulde_winkel.isEnabled() and a.feld_mulde_laenge.value() == 0.0
    a.feld_mulde_laenge.setValue(20.0)
    m = _mulde(a, rund)
    assert m.a == pytest.approx((50, 40), abs=0.01) and m.b == pytest.approx((70, 40), abs=0.01)
    assert a.feld_mulde_winkel.isEnabled() and a.feld_mulde_winkel.value() == 0.0


def test_griffmulde_entfernen(ansicht):
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.mulde_anlegen((20, -25), (20, 25))
    a.aktion_entfernen.trigger()                                     # Entf nimmt die Mulde, nicht das Werkzeug
    assert _p(a, pid).mulden == [] and len(a.einsatz.werkzeuge) == 1 and a.mulde_gewaehlt is None
    assert a.letzte_meldung == "Griffmulde entfernt. Rückgängig mit Strg+Z."
    assert a.rueckgaengig().name == "Griffmulde entfernen" and len(_p(a, pid).mulden) == 1
    a.mulde_waehlen(id)
    a.knopf_mulde_entfernen.click()
    assert _p(a, pid).mulden == [] and a.mulden_items == {}


def test_griffmulde_auswahl_und_pfeiltasten(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.mulde_anlegen((20, -25), (20, 25))
    app.processEvents()
    v = a.draufsicht
    QTest.keyClick(v, Qt.Key_Right)                                  # verschiebt die Mulde, nicht das Werkzeug
    QTest.keyClick(v, Qt.Key_Up, Qt.ShiftModifier)
    assert _mulde(a, id).a == pytest.approx((21, -24.9), abs=0.01) and _p(a, pid).x_mm == 0.0
    assert len(_p(a, pid).mulden) == 1                               # bleibt verankert
    assert a.rueckgaengig().name == "Griffmulde verschieben"         # Pfeile hintereinander: ein Schritt
    assert _mulde(a, id).a == pytest.approx((20, -25), abs=0.01)
    a.waehlen(pid)                                                   # Werkzeug gewählt: Mulde nicht mehr
    assert a.mulde_gewaehlt is None and not a.mulden_items[id].isSelected() and v.mulden_griffe() == []
    assert v.griff is not None
    _maus(v, QEvent.MouseButtonPress, _mm(v, 20, 18))                # Klick auf die Mulde wählt sie
    _maus(v, QEvent.MouseButtonRelease, _mm(v, 20, 18), gedrueckt=Qt.NoButton)
    assert a.mulde_gewaehlt == id and a.gewaehlt is None and not a.items[pid].isSelected()
    assert v.griff is None and len(v.mulden_griffe()) == 4 and a.tabelle.selectionModel().selectedRows() == []
    assert _mulde(a, id).a == pytest.approx((20, -25), abs=0.01)     # Klick ohne Ziehen: kein Schritt
    _maus(v, QEvent.MouseButtonPress, _mm(v, -30, 0))                # Klick auf das Werkzeug wählt es
    _maus(v, QEvent.MouseButtonRelease, _mm(v, -30, 0), gedrueckt=Qt.NoButton)
    assert a.gewaehlt == pid and a.mulde_gewaehlt is None and v.mulden_griffe() == []


def test_griffmulde_rot_bei_befund(ansicht):
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab", -20, 0)
    id = a.mulde_anlegen((80, 0), (80, 0))                           # frei, ragt über den Rand (Bin 167,5 breit)
    assert _mulde(a, id).platzierung_id is None
    assert a.mulden_items[id].rot and "ragt über den Rand" in a.mulden_items[id].toolTip()
    assert "ragt über den Rand" in a.label_mulde_info.text() and pid not in a.rote_ids()
    a.mulde_achse(id, (60, 0), (60, 0))
    assert not a.mulden_items[id].rot


def test_griffmulde_wandert_mit_dem_werkzeug(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.mulde_anlegen((20, -25), (20, 25))
    a.waehlen(pid)
    app.processEvents()
    v = a.draufsicht
    # Drehen am Griff: verankerte Mulde dreht live mit
    _ziehen(v, v.griff_punkt(), _richtung(v, 180), loslassen=False)  # 90° gegen den Uhrzeigersinn
    mitte = a.mulden_items[id].sceneBoundingRect().center()
    assert (mitte.x(), -mitte.y()) == pytest.approx((0, 20), abs=1.5)
    _maus(v, QEvent.MouseButtonRelease, _richtung(v, 180), gedrueckt=Qt.NoButton)
    m = _mulde(a, id)
    assert m.a == pytest.approx((25, 20), abs=0.5) and m.b == pytest.approx((-25, 20), abs=0.5)
    a.rueckgaengig()
    a.waehlen(pid)
    app.processEvents()
    # Verschieben mit der Maus: Mulde zieht live mit
    _ziehen(v, _mm(v, -30, 0), _mm(v, -20, 10), loslassen=False)
    mitte = a.mulden_items[id].sceneBoundingRect().center()
    assert (mitte.x(), -mitte.y()) == pytest.approx((30, 10), abs=1.5)
    _maus(v, QEvent.MouseButtonRelease, _mm(v, -20, 10), gedrueckt=Qt.NoButton)
    m = _mulde(a, id)
    assert m.a == pytest.approx((30, -15), abs=1.0) and m.b == pytest.approx((30, 35), abs=1.0)
    # Drehen über die Taste und Duplizieren nehmen sie mit
    a.drehen(90.0, [pid])
    assert _mulde(a, id).a == pytest.approx((35, 30), abs=1.0)
    kopie = a.duplizieren([pid])[0]
    assert len(_p(a, kopie).mulden) == 1 and len(a.mulden_items) == 2


def test_griffmulde_gruppe_aus_zwei_werkzeugen(ansicht):
    from werkzeugkontur.gui_einsatz import GruppenItem
    a = ansicht
    _feste_groesse(a)
    eins = a.hinzufuegen("klotz", 0, -20)
    zwei = a.hinzufuegen("klotz", 0, 20)
    a.mulde_anlegen((0, -20), (0, 20))                               # verbindet beide Taschen
    gruppen = [i for i in a.draufsicht.szene.items() if isinstance(i, GruppenItem)]
    assert len(gruppen) == 1 and set(gruppen[0].ids) == {eins, zwei}
    assert a.items[eins].ohne_tasche and a.items[zwei].ohne_tasche


def test_strg_z_waehrend_muldengriff_stuerzt_nicht_ab(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.mulde_anlegen((20, -25), (20, 25))
    a.mulde_setzen(id, "breite_mm", 30.0)
    app.processEvents()
    v = a.draufsicht
    mitte = v.mulden_griff_punkt("mitte")
    _ziehen(v, mitte, mitte + QPointF(30, 0), loslassen=False)
    a.rueckgaengig()                                                 # Breite zurück, Szene neu aufgebaut
    _maus(v, QEvent.MouseMove, mitte + QPointF(40, 0), Qt.NoButton)
    _maus(v, QEvent.MouseButtonRelease, mitte + QPointF(40, 0), gedrueckt=Qt.NoButton)
    m = _mulde(a, id)
    assert m.breite_mm == 20.0 and m.a == pytest.approx((20, -25), abs=0.01) and v.winkel_text == ""
    assert a.verlauf.wiederholen_moeglich                            # kein neuer Schritt
    # dasselbe, wenn die Mulde dabei verschwindet
    a.mulde_waehlen(id)
    app.processEvents()
    mitte = v.mulden_griff_punkt("mitte")
    _ziehen(v, mitte, mitte + QPointF(0, 30), loslassen=False)
    a.rueckgaengig()                                                 # Mulde weg
    _maus(v, QEvent.MouseMove, mitte + QPointF(0, 40), Qt.NoButton)
    _maus(v, QEvent.MouseButtonRelease, mitte + QPointF(0, 40), gedrueckt=Qt.NoButton)
    assert _p(a, pid).mulden == [] and a.mulden_items == {} and len(a.einsatz.werkzeuge) == 1


# Bild-Überlagerung (S39a, Block 43)

def _foto_eintrag(ordner):
    """Eintrag 40 × 20 mm mit Foto 44,4 × 24,4 mm (2,2 mm Rand) bei 5 px/mm, Bildmitte = Konturmitte (20, 10)."""
    import numpy as np
    from werkzeugkontur.bibliothek import Bildlage
    bild = np.zeros((122, 222, 4), np.uint8)
    bild[..., 2], bild[..., 3] = 200, 255
    bib = Bibliothek.oeffnen(ordner)
    bib.speichern(Eintrag("Foto", _rechteck(40, 20), hoehe_mm=5.0, bildlage=Bildlage(-2.2, -2.2, 5.0),
                          kennung="foto"), bild)


def test_bild_ueberlagerung_taste_b_und_deckkraft(fenster, ansicht, app, ordner):
    _foto_eintrag(ordner)
    fenster.show()
    a = ansicht
    a.laden()
    _feste_groesse(a)
    id = a.hinzufuegen("foto", -30, 0)
    ohne = a.hinzufuegen("klotz", 40, 0)
    app.processEvents()
    item = a.items[id]
    assert item.bild is not None and item.bild.isVisible() and item.bild.opacity() == pytest.approx(0.5)
    assert item.bild.flags() & item.bild.GraphicsItemFlag.ItemStacksBehindParent    # unter der Kontur
    assert a.items[ohne].bild is None                                # ohne Foto: nichts gezeichnet
    assert a.regler_deckkraft.value() == 50 and a.label_deckkraft.text() == "50 %" and a.schalter_bilder.isChecked()
    stand, schritte = a.einsatz.nach_json(), len(a.verlauf._zurueck)

    assert a.aktion_bilder.shortcut().toString() == "B"
    a.draufsicht.setFocus()
    QTest.keyClick(a.draufsicht, Qt.Key_B)
    assert not a.bilder_an and not item.bild.isVisible() and not a.schalter_bilder.isChecked()
    a.regler_deckkraft.setValue(80)
    assert item.bild.opacity() == pytest.approx(0.8) and a.label_deckkraft.text() == "80 %"
    a.schalter_bilder.setChecked(True)
    assert item.bild.isVisible() and item.bild.opacity() == pytest.approx(0.8)
    assert a.einsatz.nach_json() == stand and len(a.verlauf._zurueck) == schritte   # Ansicht, kein Schritt

    pixmap = item.bild.pixmap().cacheKey()
    a.drehen(90.0, [id])                                             # Szene neu aufgebaut: Bild aus dem Speicher
    neu = a.items[id]
    assert neu is not item and neu.bild.pixmap().cacheKey() == pixmap
    assert neu.bild.isVisible() and neu.bild.opacity() == pytest.approx(0.8)
    a.bilder_zeigen(False)
    a.drehen(90.0, [id])
    assert not a.items[id].bild.isVisible()


@pytest.mark.parametrize("drehung, gespiegelt", [(0.0, False), (30.0, False), (30.0, True), (270.0, True)])
def test_bild_ueberlagerung_folgt_der_kontur(ansicht, ordner, drehung, gespiegelt):
    from werkzeugkontur.bibliothek import Bildlage
    _foto_eintrag(ordner)
    a = ansicht
    a.laden()
    _feste_groesse(a)
    id = a.hinzufuegen("foto", 10, 5)
    a.drehung_setzen(id, drehung)
    if gespiegelt:
        a.spiegeln([id])
    tasche = next(t for t in a.taschen_liste if t.platzierung.id == id)
    item = a.items[id]
    lage = Bildlage(-2.2, -2.2, 5.0)
    for u, v in [(0, 0), (222, 0), (0, 122), (222, 122)]:            # Bildecken wie die Kontur abgebildet
        szene = item.bild.sceneTransform().map(QPointF(u, v))
        soll = tasche.nach_bin(lage.matrix(122) @ [u, v, 1])
        assert (szene.x(), -szene.y()) == pytest.approx(tuple(soll), abs=1e-6)
    mitte = item.bild.sceneTransform().map(QPointF(111, 61))          # Bildmitte = Mitte der Kontur
    if drehung % 90 == 0:                                            # achsparallel: Mitte des Rahmens
        kontur = item.werkzeug.boundingRect().center()
        assert (mitte.x(), mitte.y()) == pytest.approx((kontur.x(), kontur.y()), abs=1e-3)
    assert tasche.nach_werkzeug([mitte.x(), -mitte.y()]) == pytest.approx([20.0, 10.0], abs=1e-6)
    vorher = item.bild.sceneTransform().map(QPointF(0, 0))
    item.setPos(QPointF(5, -3))                                      # Ziehen: das Bild hängt am Werkzeug
    nachher = item.bild.sceneTransform().map(QPointF(0, 0))
    assert (nachher - vorher).x() == pytest.approx(5) and (nachher - vorher).y() == pytest.approx(-3)


def test_bibliothek_zeigt_alte_bilder_freigestellt(fenster, ordner):
    import numpy as np
    bib = Bibliothek.oeffnen(ordner)
    bib.speichern(Eintrag("Alt", _rechteck(40, 20), kennung="altbild"), np.full((300, 500, 3), 90, np.uint8))
    datei = bib.eintrag("altbild").bildpfad
    vorher = datei.read_bytes()
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    b = fenster.bibliothek_ansicht
    pix, klein = b._vorschau(b.bib.eintrag("altbild"))
    bild = pix.toImage()
    assert pix.hasAlphaChannel() and bild.pixelColor(0, 0).alpha() == 0 and bild.pixelColor(250, 150).alpha() == 255
    assert klein is not None and datei.read_bytes() == vorher        # Datei bleibt unverändert


# Formen (S37, S39)

def _form(a, id):
    return next(f for f in a.formen_liste if f.id == id)


def _formvorschau(v):
    from werkzeugkontur.gui_einsatz import FormItem
    return [i for i in v.szene.items() if isinstance(i, FormItem) and i.vorschau]


def test_rechteck_per_taste_aufziehen_haengt_am_werkzeug(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    id = a.hinzufuegen("stab")                                       # 100 × 20 um den Ursprung, Tasche 11 mm
    app.processEvents()
    v = a.draufsicht
    assert a.aktion_rechteck.shortcut().toString() == "E" and a.aktion_kreis.shortcut().toString() == "K"
    QTest.keyClick(v, Qt.Key_E)
    assert v.form_modus == em.FORM_RECHTECK and a.knoepfe_form[em.FORM_RECHTECK].isChecked()
    assert not a.knoepfe_form[em.FORM_KREIS].isChecked()
    _ziehen(v, _mm(v, 10, -5), _mm(v, 30, 5), loslassen=False)
    vorschau = _formvorschau(v)
    assert len(vorschau) == 1 and (vorschau[0].breite, vorschau[0].laenge) == pytest.approx((20, 10), abs=1.0)
    assert v.winkel_text.endswith(" mm") and " × " in v.winkel_text and _p(a, id).formen == []
    _maus(v, QEvent.MouseButtonRelease, _mm(v, 30, 5), gedrueckt=Qt.NoButton)
    assert v.form_modus is None and not a.knoepfe_form[em.FORM_RECHTECK].isChecked() and _formvorschau(v) == []
    assert len(_p(a, id).formen) == 1
    g = _p(a, id).formen[0]                                          # im Rahmen des Stabs (Mitte 50, 10)
    assert (g.art, g.x_mm, g.y_mm, g.breite_mm, g.laenge_mm) == pytest.approx(
        (em.FORM_RECHTECK, 70, 10, 20, 10), abs=1.0) and not g.erhoehend and g.tiefe_mm == em.FORM_STUFE_MM
    assert a.form_gewaehlt == g.id and a.gewaehlt is None and a.mulde_gewaehlt is None
    item = a.form_items[g.id]
    assert item.isSelected() and item.parentItem() is a.items[id] and item.beschriftung.text() == "−3,0"
    assert sorted(gr.art for gr in v.form_griffe()) == ["drehen", "groesse", "mitte"]
    assert a.label_form.text() == "Rechteck an „Stab“" and a.label_form_hoehe.text() == "Höhe relativ"
    assert "−3,0 mm zum Taschenboden" in a.label_form_info.text() and "13,0 mm ab Oberkante" in a.label_form_info.text()
    assert a.feld_form_hoehe.value() == -3.0 and a.feld_form_hoehe.maximum() > 0 and a.feld_form_laenge.isEnabled()
    assert a.rueckgaengig().name == "Rechteck" and _p(a, id).formen == [] and a.form_gewaehlt is None


def test_kreis_per_klick_frei_nur_abziehend(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    a.hinzufuegen("klotz", -50, 0)
    app.processEvents()
    v = a.draufsicht
    QTest.keyClick(v, Qt.Key_K)
    assert v.form_modus == em.FORM_KREIS
    QTest.keyClick(v, Qt.Key_K)                                      # noch einmal: aus
    assert v.form_modus is None
    a.knoepfe_form[em.FORM_KREIS].click()
    assert v.form_modus == em.FORM_KREIS
    QTest.keyClick(v, Qt.Key_G)                                      # Muldenmodus schließt den Formmodus aus
    assert v.mulden_modus and v.form_modus is None and not a.knoepfe_form[em.FORM_KREIS].isChecked()
    QTest.keyClick(v, Qt.Key_K)
    assert v.form_modus == em.FORM_KREIS and not v.mulden_modus
    punkt = _mm(v, 30, 20)
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    assert len(a.einsatz.formen) == 1 and a.einsatz.werkzeuge[0].formen == []
    f = _form(a, a.einsatz.formen[0].id)
    assert f.frei and f.breite_mm == em.FORM_DURCHMESSER_MM and f.tiefe_mm == em.FORM_TIEFE_FREI_MM
    assert f.mitte == pytest.approx((30, 20), abs=1.0) and a.letzte_meldung == "Freier Kreis gesetzt."
    assert a.form_items[f.id].beschriftung.text() == "10,0 tief" and a.feld_form_hoehe.value() == -10.0
    assert a.feld_form_hoehe.maximum() < 0 and not a.feld_form_laenge.isEnabled()
    assert not a.feld_form_drehung.isEnabled() and "ab Oberkante, oben mit Fase" in a.label_form_info.text()
    assert not a.form_setzen(f.id, "erhoehend", True) and not a.einsatz.formen[0].erhoehend
    assert not a.form_hoehe_setzen(f.id, 2.0) and not a.einsatz.formen[0].erhoehend
    a.feld_form_hoehe.setValue(5.0)                                  # Feld lässt nichts Positives zu
    assert a.feld_form_hoehe.value() < 0 and not a.einsatz.formen[0].erhoehend
    a.feld_form_hoehe.setValue(-4.0)
    assert a.einsatz.formen[0].tiefe_mm == 4.0 and not a.einsatz.formen[0].erhoehend
    a.rueckgaengig()
    # aufziehen: Mitte, dann Radius; Klotz nicht verschoben
    QTest.keyClick(v, Qt.Key_K)
    _ziehen(v, _mm(v, -50, 0), _mm(v, -50 + 4, 3))                   # Radius 5 → Ø 10
    k = a.einsatz.werkzeuge[0].formen
    assert len(k) == 1 and k[0].breite_mm == pytest.approx(10.0, abs=1.0) and a.einsatz.werkzeuge[0].x_mm == -50


def test_form_esc_bricht_ab(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    schritte = len(a.verlauf._zurueck)
    QTest.keyClick(v, Qt.Key_E)
    _ziehen(v, _mm(v, 10, -5), _mm(v, 30, 5), loslassen=False)
    QTest.keyClick(v, Qt.Key_Escape)
    assert v.form_modus is None and _formvorschau(v) == []
    _maus(v, QEvent.MouseButtonRelease, _mm(v, 30, 5), gedrueckt=Qt.NoButton)
    assert len(a.verlauf._zurueck) == schritte and a.einsatz.werkzeuge[0].formen == []


def test_form_eigenschaften_schritte_und_begrenzung(ansicht):
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.form_anlegen(em.FORM_RECHTECK, (20, 0), 20, 10)
    a.feld_form_breite.setValue(25.0)
    a.schalter_form_gleich.setChecked(True)                          # Quadrat
    g = _p(a, pid).formen[0]
    assert (g.breite_mm, g.laenge_mm, g.seiten_gleich) == (25.0, 25.0, True) and not a.feld_form_laenge.isEnabled()
    a.feld_form_radius.setValue(3.0)
    a.feld_form_drehung.setValue(30.0)
    assert _form(a, id).drehung_grad == pytest.approx(30.0) and _form(a, id).mitte == pytest.approx((20, 0), abs=1e-3)
    a.feld_form_hoehe.setValue(1.5)                                  # positiv: erhöhend (Sockel)
    f = _form(a, id)
    assert f.form.erhoehend and f.form.tiefe_mm == pytest.approx(1.5) and f.relativ_mm == pytest.approx(-1.5)
    a.feld_form_hoehe.setValue(-2.0)                                 # negativ: abziehend
    f = _form(a, id)
    assert not f.form.erhoehend and f.form.tiefe_mm == pytest.approx(2.0) and f.relativ_mm == pytest.approx(2.0)
    assert a.feld_form_hoehe.value() == -2.0 and f.form.nach_json()["wirkung"] == "abziehend" and f.form.nach_json()["tiefe_mm"] == 2.0
    a.feld_form_hoehe.setValue(4.0)
    f = _form(a, id)
    assert f.erhoehend and f.relativ_mm == pytest.approx(-4.0) and f.tiefe_mm == pytest.approx(6.0)    # 10 − 4
    assert a.form_items[id].beschriftung.text() == "+4,0" and "6,0 mm ab Oberkante" in a.label_form_info.text()
    for name in ("Höhe der Form", "Drehung der Form", "Eckenradius", "Seiten gleich",
                 "Breite der Form"):
        assert a.rueckgaengig().name == name
    g = _p(a, pid).formen[0]
    assert (g.breite_mm, g.laenge_mm, g.eckenradius_mm, g.erhoehend, g.tiefe_mm) == (20, 10, 0, False, 3.0)
    assert a.form_gewaehlt == id
    # zu tief für eine feste Höhe: begrenzt, gelb, die Tasche bleibt ohne Rot
    a.eigenschaft_setzen("hoehe", 3)
    a.feld_form_hoehe.setValue(-10.0)
    f = _form(a, id)
    assert f.begrenzt and id in a.gelbe_formen() and a.form_items[id].gelb and not a.form_items[id].rot
    assert pid not in a.rote_ids() and "begrenzt" in a.label_form_info.text() and "zu tief" in a.form_items[id].toolTip()
    # Werkzeughöhe ändert sich: die Stufe wandert mit
    a.eigenschaft_setzen("hoehe", None)
    a.tiefe_setzen(pid, 15.0)
    assert _form(a, id).tiefe_mm == pytest.approx(25.0) and _form(a, id).relativ_mm == pytest.approx(10.0)


def test_form_griffe_verschieben_groesse_drehen(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.form_anlegen(em.FORM_RECHTECK, (20, 0), 20, 10)
    app.processEvents()
    v = a.draufsicht
    mitte = v.form_griff_punkt("mitte")
    assert (mitte - _mm(v, 20, 0)).manhattanLength() < 2
    _ziehen(v, mitte, mitte + (_mm(v, 30, 0) - _mm(v, 20, 0)), loslassen=False)
    assert a.form_items[id].mapToScene(a.form_items[id].mitte).x() == pytest.approx(30, abs=1.0)    # Vorschau
    assert _form(a, id).mitte == pytest.approx((20, 0), abs=0.01)
    _maus(v, QEvent.MouseButtonRelease, mitte + (_mm(v, 30, 0) - _mm(v, 20, 0)), gedrueckt=Qt.NoButton)
    f = _form(a, id)
    assert f.mitte == pytest.approx((30, 0), abs=1.0) and f.platzierung_id == pid and a.form_gewaehlt == id
    # Ecke (40, 5) nach (45, 10): 30 × 20 um die Mitte
    ecke = v.form_griff_punkt("groesse")
    assert (ecke - _mm(v, f.mitte[0] + 10, 5)).manhattanLength() < 2
    _ziehen(v, ecke, ecke + (_mm(v, 5, 5) - _mm(v, 0, 0)))
    f = _form(a, id)
    assert (f.breite_mm, f.laenge_mm) == pytest.approx((30, 20), abs=1.0) and f.mitte == pytest.approx(
        (30, 0), abs=1.0)
    # Drehgriff über der Form nach rechts: −90°
    dreh = v.form_griff_punkt("drehen")
    assert dreh is not None
    _ziehen(v, dreh, _mm(v, f.mitte[0] + 40, f.mitte[1]))
    assert _form(a, id).drehung_grad == pytest.approx(270.0)
    for name in ("Form drehen", "Größe der Form", "Form verschieben", "Rechteck"):
        assert a.rueckgaengig().name == name


def test_form_entf_pfeil_und_auswahl(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.form_anlegen(em.FORM_KREIS, (20, 0), 6)
    app.processEvents()
    v = a.draufsicht
    a.waehlen(pid)                                                   # Werkzeug gewählt
    assert a.form_gewaehlt is None and not a.form_items[id].isSelected()
    # Klick auf die Form wählt sie (sie liegt über dem Werkzeug)
    _maus(v, QEvent.MouseButtonPress, _mm(v, 21, 1))
    _maus(v, QEvent.MouseButtonRelease, _mm(v, 21, 1), gedrueckt=Qt.NoButton)
    assert a.form_gewaehlt == id and a.gewaehlt is None
    QTest.keyClick(v, Qt.Key_Right)
    assert _form(a, id).mitte == pytest.approx((21, 0), abs=1e-3) and _p(a, pid).x_mm == 0.0
    QTest.keyClick(v, Qt.Key_Delete)
    assert _p(a, pid).formen == [] and len(a.einsatz.werkzeuge) == 1
    assert a.rueckgaengig().name == "Form entfernen" and len(_p(a, pid).formen) == 1


def test_form_wandert_mit_dem_werkzeug_und_speichern(ansicht, tmp_path):
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    id = a.form_anlegen(em.FORM_RECHTECK, (30, 5), 8, 4)
    a.waehlen(pid)
    a.drehen(90.0)
    f = _form(a, id)
    assert f.mitte == pytest.approx((-5, 30), abs=1e-3) and f.drehung_grad == pytest.approx(90.0)
    a.spiegeln()
    assert _form(a, id).mitte == pytest.approx((-5, -30), abs=1e-3)
    pfad = a.speichern(tmp_path / "formen.json")
    assert a.oeffnen(pfad)
    assert [x.id for x in a.formen_liste] == [id] and _form(a, id).mitte == pytest.approx((-5, -30), abs=1e-3)


# Schnittlinien und Zonen (S36)

def _zonen_im(a, pid):
    return list(_p(a, pid).zonen)


def _klick(v, punkt, doppelt=False):
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    if doppelt:
        _maus(v, QEvent.MouseButtonDblClick, punkt)
        _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)


def _linienvorschau(v):
    from werkzeugkontur.gui_einsatz import LinieItem
    return [i for i in v.szene.items() if isinstance(i, LinieItem) and i.vorschau]


def test_schnittlinie_zeichnen_mit_taste_l(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")                                      # 100 × 20 um den Ursprung, Tasche 11 mm
    app.processEvents()
    v = a.draufsicht
    assert a.aktion_linie.shortcut().toString() == "L"
    QTest.keyClick(v, Qt.Key_L)
    assert v.linien_modus and a.knopf_linie.isChecked()
    QTest.keyClick(v, Qt.Key_K)                                      # Kreis schließt den Linienmodus aus
    assert v.form_modus == em.FORM_KREIS and not v.linien_modus and not a.knopf_linie.isChecked()
    QTest.keyClick(v, Qt.Key_L)
    assert v.linien_modus and v.form_modus is None
    _klick(v, _mm(v, -20, -25))
    _maus(v, QEvent.MouseMove, _mm(v, -22, 0), Qt.NoButton, Qt.NoButton)          # Gummiband zum Mauszeiger
    vorschau = _linienvorschau(v)
    assert len(vorschau) == 1 and len(vorschau[0].punkte) == 2 and _p(a, pid).linien == []
    _klick(v, _mm(v, -22, 0))
    _klick(v, _mm(v, -20, 25), doppelt=True)                         # Doppelklick beendet
    assert not v.linien_modus and not a.knopf_linie.isChecked() and _linienvorschau(v) == []
    assert len(_p(a, pid).linien) == 1
    l = _p(a, pid).linien[0]
    assert len(l.punkte) == 3                                        # im Rahmen des Stabs (Mitte 50, 10)
    assert l.punkte[0] == pytest.approx((30, -15), abs=0.5) and l.punkte[1] == pytest.approx((28, 10), abs=0.5)
    assert a.linie_gewaehlt == l.id and a.gewaehlt is None and a.linien_gueltig[l.id]
    item = a.linien_items[l.id]
    assert item.isSelected() and item.parentItem() is a.items[pid] and item.gueltig
    assert len(v.linien_griffe()) == 3 and a.knopf_linie_entfernen.isEnabled()
    assert "Schnittlinie an „Stab“ gesetzt" in a.letzte_meldung
    assert a.rueckgaengig().name == "Schnittlinie" and _p(a, pid).linien == []


def test_schnittlinie_enter_esc_und_ungueltig(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    QTest.keyClick(v, Qt.Key_L)
    _klick(v, _mm(v, 0, -25))
    QTest.keyClick(v, Qt.Key_Escape)                                 # bricht ab
    assert not v.linien_modus and _linienvorschau(v) == [] and _p(a, pid).linien == []
    QTest.keyClick(v, Qt.Key_L)
    _klick(v, _mm(v, 0, 0))                                          # beginnt in der Tasche:
    _klick(v, _mm(v, 0, 25))
    QTest.keyClick(v, Qt.Key_Return)                                 # Enter beendet
    assert len(_p(a, pid).linien) == 1
    l = _p(a, pid).linien[0]
    assert a.linien_gueltig[l.id]                                    # für die Rechnung bis zur Kante (Block 96b)
    assert min(y for _x, y in l.punkte) == pytest.approx(10, abs=0.5)   # gespeichert wie gesetzt (Mitte y = 10)
    a.rueckgaengig()
    lid = a.linie_anlegen([(0, 0), (0, 25)])                         # ohne Zeichnen: ebenso gültig
    assert a.linien_gueltig[lid]
    assert a.linie_setzen(lid, [(70, 20), (70, 40)])                 # weg von der Tasche: bleibt, ungültig
    l = _p(a, pid).linien[0]
    assert not a.linien_gueltig[l.id] and not a.linien_items[l.id].gueltig
    assert any(b.art == "linie" and b.linie_id == l.id for b in a.befunde)
    assert pid not in a.rote_ids()                                   # die Tasche bleibt ohne Rot
    QTest.keyClick(v, Qt.Key_L)                                      # über keinem Werkzeug: keine Linie
    _klick(v, _mm(v, 70, -40))
    _klick(v, _mm(v, 70, 40), doppelt=True)
    assert len(_p(a, pid).linien) == 1 and "über keinem Werkzeug" in a.letzte_meldung


def test_teil_anklicken_waehlt_zone_tiefe_und_rueckgaengig(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    lid = a.linie_anlegen([(-20, -25), (-20, 25)])
    app.processEvents()
    v = a.draufsicht
    # die Linie ist gewählt: ein Klick auf einen Teil der Tasche wählt ihn als Zone mit Stufe 0
    _klick(v, _mm(v, -40, 5))
    assert len(_zonen_im(a, pid)) == 1
    zone = _zonen_im(a, pid)[0]
    assert a.zone_gewaehlt == zone.id and a.gewaehlt is None and a.linie_gewaehlt is None
    assert zone.tiefe_mm == 0 and a.zonen_items[zone.id].isSelected()
    assert a.zonen_items[zone.id].parentItem() is a.items[pid]
    assert a.label_zone.text() == "Zone an „Stab“" and a.feld_zone_hoehe.isEnabled()
    assert "+0,0 mm zum Taschenboden" in a.label_zone_info.text()
    # Stufe setzen: ein Schritt, Zahl in der Draufsicht
    a.feld_zone_hoehe.setValue(-3.0)
    assert _zonen_im(a, pid)[0].tiefe_mm == 3.0 and not _zonen_im(a, pid)[0].erhoehend
    assert a.zonen_items[zone.id].beschriftung.text() == "−3,0" and a.zone_gewaehlt == zone.id
    assert "13,0 mm ab Oberkante" in a.label_zone_info.text()
    a.feld_zone_hoehe.setValue(1.5)
    z0 = _zonen_im(a, pid)[0]
    assert z0.erhoehend and z0.tiefe_mm == 1.5 and z0.nach_json()["wirkung"] == "erhoehend"
    a.feld_zone_hoehe.setValue(3.0)
    assert _zonen_im(a, pid)[0].erhoehend and a.zonen_items[zone.id].beschriftung.text() == "+3,0"
    # Klick in denselben Teil: dieselbe Zone, kein neuer Schritt
    schritte = len(a.verlauf._zurueck)
    _klick(v, _mm(v, -30, -5))
    assert len(_zonen_im(a, pid)) == 1 and a.zone_gewaehlt == zone.id and len(a.verlauf._zurueck) == schritte
    # Klick in den anderen Teil: neue Zone
    _klick(v, _mm(v, 20, 0))
    assert len(_zonen_im(a, pid)) == 2 and a.zone_gewaehlt == _zonen_im(a, pid)[1].id
    # Block 111: die neue Zone hat Stufe 0 und ist nur gefüllt, solange sie gewählt ist; die erste (+3,0) bleibt
    neu = _zonen_im(a, pid)[1]
    assert neu.tiefe_mm == 0 and a.zonen_items[neu.id].gefuellt() and a.zonen_items[zone.id].gefuellt()
    assert a.rueckgaengig().name == "Zone" and len(_zonen_im(a, pid)) == 1
    # aufeinanderfolgende Änderungen desselben Felds sind ein Schritt
    assert a.rueckgaengig().name == "Höhe der Zone"
    assert _zonen_im(a, pid)[0].tiefe_mm == 0 and not _zonen_im(a, pid)[0].erhoehend
    assert a.rueckgaengig().name == "Zone" and _zonen_im(a, pid) == []
    assert _p(a, pid).linien[0].id == lid


def test_zone_mit_stufe_null_nur_gewaehlt_gefuellt(fenster, ansicht, app):
    """Block 111: beide Hälften nacheinander angeklickt; die abgewählte Hälfte mit Stufe 0 sieht wieder aus wie
    vorher (ungefüllt, ohne Rand), die gewählte ist gefüllt. Auch im gezeichneten Bild."""
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    a.linie_anlegen([(-20, -25), (-20, 25)])
    app.processEvents()
    v = a.draufsicht
    links = _mm(v, -40, 5)
    probe = _mm(v, -45, -10).toPoint()                               # neben der Zahl
    bild_vorher = v.viewport().grab().toImage().pixelColor(probe)
    _klick(v, links)
    erste = _zonen_im(a, pid)[0]
    app.processEvents()
    assert a.zonen_items[erste.id].gefuellt()
    assert v.viewport().grab().toImage().pixelColor(probe) != bild_vorher
    _klick(v, _mm(v, 20, 0))
    app.processEvents()
    zweite = _zonen_im(a, pid)[1]
    assert a.zone_gewaehlt == zweite.id
    assert a.zonen_items[zweite.id].gefuellt() and not a.zonen_items[erste.id].gefuellt()
    assert not a.zonen_items[erste.id].beschriftung.isVisible() and a.zonen_items[zweite.id].beschriftung.isVisible()
    assert v.viewport().grab().toImage().pixelColor(probe) == bild_vorher
    # mit Stufe ≠ 0 bleibt die Zone auch abgewählt gefüllt
    a.feld_zone_hoehe.setValue(-2.0)
    _klick(v, links)
    app.processEvents()
    assert a.zone_gewaehlt == erste.id and a.zonen_items[zweite.id].gefuellt()


def test_zone_zahl_bei_gelb_und_ohne_teil_auch_mit_stufe_null(app):
    """Review 111: nur eine echte Teilfläche mit Stufe 0 versteckt die Zahl, die gelbe Marke und die Zone ohne
    Teil zeigen sie immer."""
    import numpy as np
    from werkzeugkontur.gui_einsatz import ZoneItem
    from werkzeugkontur.stil import farbe
    quadrat = np.array([(0, 0), (10, 0), (10, 10), (0, 10)], float)
    teil = ZoneItem("z1", quadrat, QPointF(5, -5), "+0,0", farbe("akzent", 60), stufe_null=True)
    assert teil.stufe_null and not teil.beschriftung.isVisible()
    ohne = ZoneItem("z2", None, QPointF(5, -5), "+0,0", farbe("akzent", 60), stufe_null=True)
    assert not ohne.stufe_null and ohne.beschriftung.isVisible()
    gelb = ZoneItem("z3", quadrat, QPointF(5, -5), "+0,0", farbe("akzent", 60), gelb=True, stufe_null=True)
    assert not gelb.stufe_null and gelb.beschriftung.isVisible() and gelb.gefuellt()


def test_klick_auf_nicht_gewaehltes_werkzeug_waehlt_das_werkzeug(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    a.linie_anlegen([(-20, -25), (-20, 25)])
    a.waehlen(None)
    app.processEvents()
    v = a.draufsicht
    _klick(v, _mm(v, -40, 5))
    assert a.gewaehlt == pid and _zonen_im(a, pid) == []             # erst das Werkzeug
    _klick(v, _mm(v, -40, 5))
    assert a.zone_gewaehlt is not None and len(_zonen_im(a, pid)) == 1   # dann der Teil
    QTest.keyClick(v, Qt.Key_Escape)                                 # Esc: zurück zum Werkzeug
    assert a.gewaehlt == pid and a.zone_gewaehlt is None
    # Ziehen in einem Teil verschiebt das Werkzeug, es entsteht keine Zone
    _ziehen(v, _mm(v, 20, 0), _mm(v, 30, 0))
    assert _p(a, pid).x_mm == pytest.approx(10, abs=1.0) and len(_zonen_im(a, pid)) == 1


def test_linie_griff_klick_und_entf(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    lid = a.linie_anlegen([(-20, -25), (-20, 25)])
    app.processEvents()
    v = a.draufsicht
    # Griff am oberen Punkt nach rechts ziehen: ein Schritt
    _ziehen(v, v.linien_griff_punkt(1), _mm(v, 0, 25))
    l = _p(a, pid).linien[0]
    assert l.punkte[1] == pytest.approx((50, 35), abs=0.5) and a.linie_gewaehlt == lid
    assert a.rueckgaengig().name == "Schnittlinie ändern"
    assert _p(a, pid).linien[0].punkte[1] == pytest.approx((30, 35), abs=1e-3)
    # Klick knapp neben der Linie (Pixel) wählt sie, Entf entfernt sie
    a.waehlen(pid)
    assert a.linie_gewaehlt is None
    p = _mm(v, -20, 3)
    _klick(v, QPointF(p.x() + 2, p.y()))
    assert a.linie_gewaehlt == lid and a.gewaehlt is None
    QTest.keyClick(v, Qt.Key_Delete)
    assert _p(a, pid).linien == [] and len(a.einsatz.werkzeuge) == 1
    assert a.rueckgaengig().name == "Schnittlinie entfernen" and len(_p(a, pid).linien) == 1
    # Entf auf einer Zone entfernt nur die Zone
    zid = a.teil_waehlen(pid, (-40, 0))
    a.zone_setzen(zid, "tiefe_mm", 2.0)
    assert a.zone_gewaehlt == zid
    QTest.keyClick(v, Qt.Key_Delete)
    assert _zonen_im(a, pid) == [] and len(_p(a, pid).linien) == 1 and len(a.einsatz.werkzeuge) == 1
    assert a.rueckgaengig().name == "Zone entfernen" and len(_zonen_im(a, pid)) == 1


def test_zonen_wandern_mit_dem_werkzeug_und_speichern(fenster, ansicht, app, tmp_path):
    import numpy as np
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    a.linie_anlegen([(-20, -25), (-20, 25)])
    zid = a.teil_waehlen(pid, (-40, 0))
    a.zone_setzen(zid, "tiefe_mm", 4.0)
    app.processEvents()
    v = a.draufsicht
    vorher = a.zonen_items[zid].sceneBoundingRect()
    a.waehlen(pid)
    _ziehen(v, _mm(v, 20, 0), _mm(v, 30, 5), loslassen=False)
    mitgezogen = a.zonen_items[zid].sceneBoundingRect()            # Kind des Werkzeugs: zieht live mit
    assert mitgezogen.center().x() - vorher.center().x() == pytest.approx(10, abs=1.0)
    _maus(v, QEvent.MouseButtonRelease, _mm(v, 30, 5), gedrueckt=Qt.NoButton)
    z = next(z for z in a.zonen_liste if z.id == zid)
    assert z.umriss.min(axis=0)[0] == pytest.approx(-41, abs=1.0)
    a.waehlen(pid)
    a.drehen(90.0)
    a.spiegeln()
    z = next(z for z in a.zonen_liste if z.id == zid)
    assert z.grund is None and z.tiefe_mm == 14
    lage = (z.umriss.min(axis=0), z.umriss.max(axis=0))
    pfad = a.speichern(tmp_path / "zonen.json")
    assert a.oeffnen(pfad)
    z = next(z for z in a.zonen_liste if z.id == zid)
    assert np.allclose((z.umriss.min(axis=0), z.umriss.max(axis=0)), lage)
    assert a.linien_items and a.zonen_items[zid].beschriftung.text() == "−4,0"


# Standard im Bibliothekseintrag (S38, Block 46)

def _mit_standardteilen(a):
    """Stab bei (0, 0) mit Kreis, Schnittlinie und Zone mit Stufe 4; gibt die Platzierung zurück."""
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    assert not a.knopf_als_standard.isEnabled()                      # nichts zum Speichern
    a.form_anlegen(em.FORM_KREIS, (20, 0), 6)
    a.linie_anlegen([(-20, -25), (-20, 25)])
    zid = a.teil_waehlen(pid, (-40, 5))
    a.zone_setzen(zid, "tiefe_mm", 4.0)
    a.waehlen(pid)
    return _p(a, pid)


def _ids(p):
    return {x.id for x in (*p.formen, *p.linien, *p.zonen)}


def _standard_auf_platte(ordner):
    return Bibliothek.oeffnen(ordner).eintrag("stab").standard


def test_als_standard_speichern_rueckfrage_und_rueckgaengig(fenster, ansicht, ordner):
    a = ansicht
    p = _mit_standardteilen(a)
    assert a.knopf_als_standard.isEnabled() and a.knopf_als_standard.text() == "Als Standard des Werkzeugs speichern"
    vorher = a.einsatz.nach_json()
    a.knopf_als_standard.click()
    standard = _standard_auf_platte(ordner)
    assert standard == em.standard_aus_platzierung(p) and len(standard["zonen"]) == 1
    assert json.loads(json.dumps(standard))["formen"][0]["x_mm"] == pytest.approx(70)   # Rahmen der Kontur
    def ohne_stand(d):
        return ([{k: v for k, v in w.items() if k != "stand"} for w in d["werkzeuge"]],
                {k: v for k, v in d.items() if k not in ("werkzeuge", "staende")})
    assert ohne_stand(a.einsatz.nach_json()) == ohne_stand(vorher)   # der Einsatz bleibt, wie er ist,
    assert p.stand.daten["standard"] == standard                     # nur sein Stand zieht nach (Block 109)
    assert "Standard von „Stab“ gespeichert: 1 Form, 1 Schnittlinie, 1 Zone" in a.letzte_meldung
    # vorhandener Standard: Rückfrage, Nein ändert nichts
    fragen = []
    a.rueckfrage = lambda titel, _text: fragen.append(titel) or False
    a.form_setzen(p.formen[0].id, "tiefe_mm", 5.0)
    a.waehlen(p.id)
    assert not a.als_standard_speichern(p.id) and fragen == ["Standard ersetzen"]
    assert _standard_auf_platte(ordner)["formen"][0]["tiefe_mm"] == 3.0
    a.rueckfrage = lambda titel, _text: fragen.append(titel) or True
    assert a.als_standard_speichern(p.id) and _standard_auf_platte(ordner)["formen"][0]["tiefe_mm"] == 5.0
    # Rückgängig im Einsatz: erst der alte Standard, dann die Tiefe der Form, dann kein Standard
    assert a.rueckgaengig().name == "Standard von „Stab“" and _standard_auf_platte(ordner)["formen"][0]["tiefe_mm"] == 3
    assert a.rueckgaengig().name == "Tiefe der Form" and p.formen[0].id in _ids(_p(a, p.id))
    assert a.rueckgaengig().name == "Standard von „Stab“" and _standard_auf_platte(ordner) is None
    assert a.wiederholen() and _standard_auf_platte(ordner) is not None


def test_platzieren_bringt_standard_als_kopie_mit(fenster, ansicht, ordner, app):
    a = ansicht
    p = _mit_standardteilen(a)
    a.als_standard_speichern(p.id)
    zweite = _p(a, a.hinzufuegen("stab", 0, 40))                    # Hinzufügen und Doppelklick
    assert "Mit Standard" in a.letzte_meldung
    dritte_id = None
    v = a.draufsicht                                                  # Ziehen aus dem Vorrat
    v.abgelegt.emit("stab", 0.0, -40.0)
    dritte = next(x for x in a.einsatz.werkzeuge if x.y_mm == -40.0)
    dritte_id = dritte.id
    for neu in (zweite, dritte):
        assert em.standard_aus_platzierung(neu) is not None
        assert [(f.x_mm, f.y_mm, f.tiefe_mm) for f in neu.formen] == [(f.x_mm, f.y_mm, f.tiefe_mm) for f in p.formen]
        assert neu.linien[0].punkte == p.linien[0].punkte and neu.zonen[0].tiefe_mm == 4.0
    assert len(_ids(p) | _ids(zweite) | _ids(dritte)) == 9            # lauter neue ids
    standard_ids = {d["id"] for k, liste in _standard_auf_platte(ordner).items() for d in liste}
    assert not standard_ids & (_ids(zweite) | _ids(dritte))
    # im Einsatz unabhängig: Ändern und Entfernen ändern weder den Standard noch die anderen Werkzeuge
    a.form_setzen(zweite.formen[0].id, "tiefe_mm", 8.0)
    a.zone_entfernen(dritte.zonen[0].id)
    assert _standard_auf_platte(ordner)["formen"][0]["tiefe_mm"] == 3.0 and len(_standard_auf_platte(ordner)["zonen"]) == 1
    assert p.formen[0].tiefe_mm == 3.0 and len(_p(a, dritte_id).zonen) == 0 and len(zweite.zonen) == 1
    # Rückgängig nimmt das Platzieren samt Kopien in einem Schritt zurück
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.rueckgaengig().name == "Hinzufügen" and len(a.einsatz.werkzeuge) == 2
    # Standard entfernt: neue Platzierung ohne, vorhandene behalten ihre Formen
    assert fenster.bibliothek_ansicht is not None
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    b = fenster.bibliothek_ansicht
    b.eintrag_waehlen("stab")
    assert b.label_standard.text() == "1 Form, 1 Schnittlinie, 1 Zone. Kommt beim Platzieren mit."
    # „Standard entfernen“ steht im Rechtsklickmenü der Liste (Block 79), nur wenn ein Standard da ist
    menues = []
    b.menue_abfrage = lambda eintraege: menues.append(eintraege) or "Standard entfernen"
    assert b.kontextmenue() == "Standard entfernen" and "Standard entfernen" in menues[-1]
    assert _standard_auf_platte(ordner) is None and not b.aktion_standard_entfernen.isEnabled()
    b.kontextmenue()
    assert "Standard entfernen" not in menues[-1]
    assert "Kein Standard" in b.label_standard.text()
    a.stand_frage = lambda _name, liste: ["stab"]                    # Block 109: neuen Stand übernehmen
    fenster.bereich_setzen(BEREICH_EINSATZ)
    ohne = _p(a, a.hinzufuegen("stab", 0, -40))
    assert _ids(ohne) == set() and len(p.formen) == 1 and len(zweite.formen) == 1
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.rueckgaengig()                                            # Bibliotheksverlauf
    assert _standard_auf_platte(ordner)["formen"][0]["tiefe_mm"] == 3.0


def test_neu_erfassen_behaelt_standard_und_richtet_aus(fenster, ansicht, ordner):
    a = ansicht
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)                       # Bibliothek geladen, noch ohne Standard
    fenster.bereich_setzen(BEREICH_EINSATZ)
    p = _mit_standardteilen(a)
    a.als_standard_speichern(p.id)
    bib_vorher = Bibliothek.oeffnen(ordner)
    vorher_tasche = em.taschen(a.einsatz, bib_vorher.eintraege)[0][0].rahmen()
    vorher_form = em.formen(a.einsatz, bib_vorher.eintraege)[0].mitte
    # neues Foto: gleiches Werkzeug 300 mm weiter rechts und 150 mm höher (Erfassung, ohne die Bibliothek neu zu laden)
    from werkzeugkontur.einsatzmodell import kontur_transformieren
    neu = Eintrag("egal", kontur_transformieren(_rechteck(101, 20), (0, 0), 0, False, (300.1, 150.3)))
    b = fenster.bibliothek_ansicht
    assert b.bib.eintrag("stab").standard == em.standard_aus_platzierung(p)   # gemeinsame Bibliothek (S76)
    assert b.eintrag_ersetzen("stab", neu, None)
    assert "Standard prüfen" in b.letzte_meldung
    nachher = Bibliothek.oeffnen(ordner).eintrag("stab")
    assert nachher.standard == em.standard_aus_platzierung(p) and nachher.hoehe_mm == 10.0
    assert nachher.masse[0] == pytest.approx(101)
    # ausgerichtet: Rahmen wie vorher (bis auf das Raster von 0,2 mm), die Tasche bleibt, die Form sitzt mit ihr
    p0 = nachher.aussen.segmente[0].start
    assert p0[0] == pytest.approx(-0.5, abs=0.11) and p0[1] == pytest.approx(0, abs=0.11)
    assert em.stand_abweichungen(a.einsatz, {"stab": nachher})           # Block 109: erst nach Übernehmen
    uebernommen = em.Einsatz.aus_json(a.einsatz.nach_json())
    em.stand_uebernehmen(uebernommen, {"stab": nachher}, ["stab"])
    t = em.taschen(uebernommen, {"stab": nachher})[0][0]
    assert t.rahmen()[1::2] == pytest.approx(vorher_tasche[1::2], abs=1e-6)
    assert t.rahmen()[2] - t.rahmen()[0] == pytest.approx(vorher_tasche[2] - vorher_tasche[0] + 1)
    assert em.formen(uebernommen, {"stab": nachher})[0].mitte == pytest.approx(vorher_form, abs=0.6)
    # Rückgängig in der Bibliothek: Kontur zurück, Standard bleibt
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.rueckgaengig()
    zurueck = Bibliothek.oeffnen(ordner).eintrag("stab")
    assert zurueck.masse[0] == pytest.approx(100) and zurueck.standard is not None


# Fase je Öffnung (Block 68, S24)

def _kantenpunkt(a, o, aussen_mm: float = 0.3) -> QPointF:
    """Punkt in der Szene knapp außerhalb der Kante einer Öffnung (Mitte der ersten langen Strecke)."""
    u = o.umrisse[0][0]
    i = int(np.argmax(np.linalg.norm(np.roll(u, -1, axis=0) - u, axis=1)))
    p0, p1 = u[i], u[(i + 1) % len(u)]
    t = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.array([t[1], -t[0]])
    m = (p0 + p1) / 2
    if o.abstand((m + n * aussen_mm)[None])[0] > 0:
        n = -n
    q = m + n * aussen_mm
    return QPointF(float(q[0]), float(-q[1]))


def test_oeffnung_per_klick_auf_die_kante_waehlen_und_fase_setzen(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    eins = a.hinzufuegen("stab", 0.0, -15.0)
    zwei = a.hinzufuegen("klotz", 0.0, 20.0)
    app.processEvents()
    assert len(a.oeffnungen_liste) == 2 and a.oeffnungen_gewaehlt == []
    assert not a.feld_oeffnung_fase.isEnabled()
    v = a.draufsicht
    o1 = em.oeffnung_suchen(a.oeffnungen_liste, eins)
    o2 = em.oeffnung_suchen(a.oeffnungen_liste, zwei)
    punkt = v.mapFromScene(_kantenpunkt(a, o1))
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    app.processEvents()
    assert [o.kennung for o in a.oeffnungen_gewaehlt] == [eins] and a.gewaehlt is None
    assert a.oeffnung_items and a.feld_oeffnung_fase.isEnabled()
    assert a.feld_oeffnung_fase.value() == pytest.approx(a.einsatz.fase_mm) and "Stab" in a.label_oeffnung.text()
    # Strg nimmt die zweite dazu
    punkt = v.mapFromScene(_kantenpunkt(a, o2))
    _maus(v, QEvent.MouseButtonPress, punkt, tasten=Qt.ControlModifier)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=Qt.ControlModifier)
    app.processEvents()
    assert {o.kennung for o in a.oeffnungen_gewaehlt} == {eins, zwei} and "2 Öffnungen" in a.label_oeffnung.text()
    # Fase für beide setzen: ein Schritt
    a.feld_oeffnung_fase.setValue(3.0)
    app.processEvents()
    assert _p(a, eins).fase_mm == 3.0 and _p(a, zwei).fase_mm == 3.0
    assert all(o.fase_mm == 3.0 and o.eigen for o in a.oeffnungen_liste)
    assert {o.kennung for o in a.oeffnungen_gewaehlt} == {eins, zwei}            # Auswahl bleibt
    assert a.knopf_oeffnung_standard.isEnabled()
    a.rueckgaengig()
    assert _p(a, eins).fase_mm is None and _p(a, zwei).fase_mm is None
    a.wiederholen()
    assert _p(a, eins).fase_mm == 3.0
    # nur eine wählen, 0 setzen, dann zurück auf den Standard
    a.oeffnung_waehlen(zwei)
    a.feld_oeffnung_fase.setValue(0.0)
    assert _p(a, zwei).fase_mm == 0.0 and _p(a, eins).fase_mm == 3.0
    a.knopf_oeffnung_standard.click()
    assert _p(a, zwei).fase_mm is None
    assert a.rueckgaengig().name == "Fase auf Standard" and _p(a, zwei).fase_mm == 0.0
    # Werkzeug wählen hebt die Auswahl der Öffnung auf, Esc ebenso
    a.waehlen(eins)
    assert a.oeffnungen_gewaehlt == [] and not a.oeffnung_items
    a.oeffnung_waehlen(eins)
    a._zurueck_zum_werkzeug()
    assert a.oeffnungen_gewaehlt == []


def test_klick_auf_das_werkzeug_waehlt_keine_oeffnung(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    id = a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    punkt = v.mapFromScene(QPointF(30.0, 0.0))                       # mitten auf dem Stab
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    app.processEvents()
    assert a.gewaehlt == id and a.oeffnungen_gewaehlt == []


def test_oeffnung_in_der_3d_vorschau_waehlen(ansicht):
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    id = a.hinzufuegen("stab")
    oben = em.schale(a.einsatz, a.taschen_liste).oberkante_mm
    o = em.oeffnung_suchen(a.oeffnungen_liste, id)
    q = _kantenpunkt(a, o, 0.3)
    a._vorschau_angeklickt(q.x(), -q.y(), oben - 0.2, False)          # auf der Fase getroffen
    assert [x.kennung for x in a.oeffnungen_gewaehlt] == [id]
    assert a.vorschau.ansicht.markierungen and a.vorschau.ansicht.markierungen[0][0, 2] == pytest.approx(oben)
    a._vorschau_angeklickt(0.0, 0.0, oben - 11.0, False)              # Boden der Tasche: nichts gewählt
    assert a.oeffnungen_gewaehlt == [] and a.vorschau.ansicht.markierungen == []
    # Klick ohne Ziehen im Widget: Sehstrahl gegen das Netz, Signal mit dem Treffer
    from werkzeugkontur.netz3d import Netz
    ansicht3d = a.vorschau.ansicht
    ansicht3d.resize(400, 300)
    netz = Netz(np.array([[-100, -100, oben], [100, -100, oben], [100, 100, oben], [-100, 100, oben]], np.float32),
                np.array([[0, 1, 2], [0, 2, 3]], np.uint32))
    ansicht3d.netz = netz
    ansicht3d.kamera.seitenverhaeltnis = 400 / 300
    ansicht3d.kamera.einpassen(np.array([-100, -100, 0]), np.array([100, 100, oben]))
    gemeldet = []
    ansicht3d.angeklickt.connect(lambda x, y, z, m: gemeldet.append((x, y, z, m)))
    assert ansicht3d.klicken(200, 150, True)
    assert gemeldet and gemeldet[0][2] == pytest.approx(oben, abs=1e-3) and gemeldet[0][3] is True


# Block 91: Fokus nach dem Platzieren eines Texts

def test_text_setzen_fokussiert_das_feld_mit_markiertem_inhalt(fenster, ansicht, app):
    fenster.show()
    app.processEvents()
    t = ansicht.text_anlegen((10.0, 10.0))
    assert t is not None
    app.processEvents()
    assert ansicht.feld_text.hasFocus()
    assert ansicht.feld_text.textCursor().selectedText() == ansicht.feld_text.toPlainText() == em.TEXT_STANDARD


def test_code_setzen_fokussiert_das_textfeld_nicht(fenster, ansicht, app):
    fenster.show()
    app.processEvents()
    ansicht.code_anlegen((10.0, 10.0))        # ohne Werkzeug nur eine Meldung
    assert not ansicht.feld_text.hasFocus()
