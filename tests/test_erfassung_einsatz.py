# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 66: Aus der Erfassung direkt in einen neuen Einsatz (Suite S72)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.einsatzmodell import Einsatz
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, BEREICH_ERFASSUNG, ALS_NEU, Hauptfenster, UebernahmeDialog


def _rechteck(laenge, breite) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0, kennung="stab"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.namensrueckfrage = lambda _name, _weitere: (ALS_NEU, False)
    yield f
    f.close()


def _dialog_bestaetigen(monkeypatch, hoehe=None, gesehen=None):
    def exec_(dialog):
        if gesehen is not None:
            gesehen.append(len(dialog.vorschlaege))
        if hoehe is not None:
            for i in range(len(dialog.vorschlaege)):
                dialog.werkzeug_waehlen(i)
                dialog.feld_hoehe.setValue(hoehe)
        dialog.accept()
        return dialog.result()
    monkeypatch.setattr(UebernahmeDialog, "exec", exec_)


def test_knopf_nur_mit_erkannten_werkzeugen(fenster, beispielbild_kopie):
    assert not fenster.knopf_neuer_einsatz.isEnabled()
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.knopf_neuer_einsatz.isEnabled() and fenster.knopf_neuer_einsatz.text() == "Neuer Einsatz aus Erfassung"


def test_neuer_einsatz_aus_erfassung(fenster, beispielbild_kopie, monkeypatch):
    fenster.bild_laden(beispielbild_kopie)
    aktive = [i for i, w in enumerate(fenster.ergebnis.werkzeuge) if w.aktiv]
    assert aktive
    fenster.liste_werkzeuge.setCurrentRow(0)                         # Auswahl zählt nicht: alle aktiven Werkzeuge
    vorher = set(fenster.bibliothek_dienst.sicherstellen(fenster.ablage).eintraege)
    gesehen = []
    _dialog_bestaetigen(monkeypatch, hoehe=12.0, gesehen=gesehen)
    assert fenster.einsatz_aus_erfassung()
    assert gesehen == [len(aktive)]
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ
    a = fenster.einsatz_ansicht
    neu = set(a.bib.eintraege) - vorher
    assert len(neu) == len(aktive) and {p.kennung for p in a.einsatz.werkzeuge} == neu
    # untereinander, ohne Überlappung, Steg und Wand eingehalten, Größe automatisch
    befunde = em.pruefen(a.einsatz, a.bib)
    assert not [b for b in befunde if b.art in ("steg", "wand", "ausserhalb")]
    liste, _ = em.taschen(a.einsatz, a.bib)
    for t in liste:
        x0, y0, x1, y1 = t.rahmen()
        assert x1 - x0 >= y1 - y0 - 1e-6                               # lange Seite waagerecht
    rahmen = sorted((t.rahmen() for t in liste), key=lambda r: -r[3])
    for oben, unten in zip(rahmen, rahmen[1:]):
        assert oben[1] - unten[3] == pytest.approx(a.einsatz.steg_mm, abs=1e-3)
    # ungespeichert, ein Schritt im Verlauf, der Rückgängig den leeren Einsatz gibt
    assert a.pfad is None and a.geaendert and len(a.verlauf._zurueck) == 1
    assert "Neuer Einsatz aus der Erfassung" in fenster.statusBar().currentMessage()
    a.rueckgaengig()
    assert a.einsatz.werkzeuge == []


def test_abbrechen_aendert_nichts(fenster, beispielbild_kopie, monkeypatch):
    fenster.bild_laden(beispielbild_kopie)
    a = fenster.einsatz_ansicht
    vorher = set(fenster.bibliothek_dienst.sicherstellen(fenster.ablage).eintraege)
    monkeypatch.setattr(UebernahmeDialog, "exec", lambda dialog: 0)
    assert not fenster.einsatz_aus_erfassung()
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG
    assert set(fenster.bibliothek_dienst.bib.eintraege) == vorher and a.einsatz.werkzeuge == []


def test_rueckfrage_bei_ungespeichertem_einsatz_vor_dem_dialog(fenster, beispielbild_kopie, monkeypatch):
    fenster.bild_laden(beispielbild_kopie)
    a = fenster.einsatz_ansicht
    a.laden(fenster.ablage, einlesen=False)
    a.hinzufuegen("stab")                                            # ungespeichert
    fragen = []

    def rueckfrage(titel, _text):
        fragen.append(titel)
        return False
    a.rueckfrage = rueckfrage
    monkeypatch.setattr(UebernahmeDialog, "exec", lambda dialog: pytest.fail("Dialog trotz Nein"))
    assert not fenster.einsatz_aus_erfassung()
    assert fragen == ["Einsatz nicht gespeichert"] and [p.kennung for p in a.einsatz.werkzeuge] == ["stab"]


def test_nicht_im_modus_neu_erfassen(fenster, beispielbild_kopie, monkeypatch):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.neu_erfassen_beginnen("stab")
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.ersetzen_ziel == "stab"
    assert not fenster.knopf_neuer_einsatz.isEnabled()
    monkeypatch.setattr(UebernahmeDialog, "exec", lambda dialog: pytest.fail("Dialog im Modus Neu erfassen"))
    assert not fenster.einsatz_aus_erfassung()


def test_untereinander_legen_dreht_hohe_werkzeuge():
    bib = {"hoch": Eintrag("Hoch", _rechteck(20, 80), hoehe_mm=5.0, kennung="hoch"),
           "stab": Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0, kennung="stab")}
    e = Einsatz()
    neu = em.untereinander_legen(e, bib, ["hoch", "fehlt", "stab"])
    assert [p.kennung for p in neu] == ["hoch", "stab"] and neu[0].drehung_grad == 90.0 and neu[1].drehung_grad == 0
    liste, _ = em.taschen(e, bib)
    r0, r1 = liste[0].rahmen(), liste[1].rahmen()
    assert r0[1] - r1[3] == pytest.approx(e.steg_mm) and r0[3] == pytest.approx(0.0)
    assert (r0[0] + r0[2]) / 2 == pytest.approx(0.0) and (r1[0] + r1[2]) / 2 == pytest.approx(0.0)
