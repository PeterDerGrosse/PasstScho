# SPDX-License-Identifier: GPL-3.0-or-later
"""Blöcke 62 und 69: Überstand in der Oberfläche (Suite S28a, S28b): Designer mit Unterseite je Seite und Hinweis
für alte Einsätze, Reiter Einsätze, Planer mit Vorschlag und Warnung zur Unterseite."""

import json
import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import pipeline
from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, REITER_EINSAETZE, REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_einsatz import UEBERSTAND_ALT_HINWEIS, draufsicht_bild
from werkzeugkontur.gui_schublade import plan_bild

E = sp.EINHEIT_MM


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Klotz", _rechteck(30, 10), hoehe_mm=5.0, kennung="klotz"))
    einsaetze = tmp_path / "Einsätze"
    einsaetze.mkdir()
    for kennung, name, ueber in (("schmal", "Schmal", {"rechts": 17.5}), ("normal", "Normal", {})):
        e = em.Einsatz(name=name, werkzeuge=[em.Platzierung("klotz")], ueberstand=ueber, kennung=kennung)
        (einsaetze / f"{name}.json").write_text(json.dumps(e.nach_json(), ensure_ascii=False), encoding="utf-8")
    return tmp_path


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.resize(1500, 900)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.einsatz_ansicht.name_abfrage = lambda v: v
    f.einsaetze_ansicht.rueckfrage = lambda _titel, _text: True
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.close()


def test_designer_felder_schraffur_unterseite_und_rueckgaengig(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    assert a.neu()
    a.hinzufuegen("klotz", 0, 0)
    assert a.ueberstand_item is None and not hasattr(a, "schalter_pfeil") and not hasattr(a, "pfeil_items")
    assert not a.auswahl_unterseite["rechts"].isEnabled()
    a.felder_ueberstand["rechts"].setValue(17.5)
    assert a.einsatz.ueberstand_tupel == (0.0, 17.5, 0.0, 0.0)
    assert a.ueberstand_item is not None
    assert "Überstand rechts 17,5 mm" in a.label_masse.text()
    # Unterseite je Seite (Block 69): Standard Fuß, flach als eigener Schritt
    auswahl = a.auswahl_unterseite["rechts"]
    assert auswahl.isEnabled() and auswahl.currentData() == gm.FUSS
    assert not a.auswahl_unterseite["links"].isEnabled()
    auswahl.setCurrentIndex(auswahl.findData(gm.FLACH))
    auswahl.activated.emit(auswahl.currentIndex())
    assert a.einsatz.unterseite_tupel == (gm.FUSS, gm.FLACH, gm.FUSS, gm.FUSS)
    assert a.einsatz.nach_json()["ueberstand_unterseite"] == {"rechts": gm.FLACH}
    # Vorschaubild mit Überstand breiter als ohne
    b = draufsicht_bild(a.einsatz, a._eintraege())
    assert b.width() > b.height() * 1.3
    a.rueckgaengig()
    assert a.einsatz.unterseite_tupel == (gm.FUSS,) * 4 and a.auswahl_unterseite["rechts"].currentData() == gm.FUSS
    a.rueckgaengig()
    assert a.einsatz.ueberstand_tupel == (0.0, 0.0, 0.0, 0.0) and a.felder_ueberstand["rechts"].value() == 0
    assert a.ueberstand_item is None


def test_alter_einsatz_mit_ueberstand_meldet_die_neuen_regeln(fenster, ordner):
    """Block 69: Einsatz aus Block 62 (Pfeil aus, Höhe von Hand): einmal Hinweis in der Statuszeile, Höhe bleibt."""
    alt = {"format": 1, "kennung": "alt", "name": "Alt", "breite": 1, "tiefe": 1, "hoehe": 5,
           "ueberstand": {"rechts": 12.0}, "pfeil": False, "werkzeuge": [{"kennung": "klotz"}]}
    pfad = ordner / "Einsätze" / "Alt.json"
    pfad.write_text(json.dumps(alt, ensure_ascii=False), encoding="utf-8")
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    assert a.oeffnen(pfad)
    assert UEBERSTAND_ALT_HINWEIS in a.letzte_meldung and fenster.statusBar().currentMessage() == a.letzte_meldung
    assert a.einsatz.hoehe == 5 and a.einsatz.unterseite_tupel == (gm.FUSS,) * 4 and not a.geaendert
    assert a.speichern()
    gespeichert = json.loads(pfad.read_text(encoding="utf-8"))
    assert "pfeil" not in gespeichert and gespeichert["ueberstand_regel"] == em.UEBERSTAND_REGEL
    assert a.oeffnen(pfad) and UEBERSTAND_ALT_HINWEIS not in a.letzte_meldung
    # ein Einsatz ohne Überstand meldet nichts
    assert a.oeffnen(ordner / "Einsätze" / "Normal.json") and UEBERSTAND_ALT_HINWEIS not in a.letzte_meldung


def test_reiter_einsaetze_zeigt_abzeichen(fenster):
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    zeilen = {r.liste.item(i).text().split("\n")[0]: r.liste.item(i) for i in range(r.liste.count())}
    assert "Überstand" in zeilen["Schmal"].text() and "Überstand" not in zeilen["Normal"].text()
    assert "Überstand: rechts 17,5 mm" in r.karte.fuer_item(zeilen["Schmal"]).text      # Karte (S97)
    assert r.einsatz_waehlen("schmal")
    assert not r.label_ueberstand.isHidden() and r.label_ueberstand.text() == "Überstand: rechts 17,5 mm"
    assert r.einsatz_waehlen("normal")
    assert r.label_ueberstand.isHidden()


def _schublade(fenster):
    """Beispielschublade 510 × 335, Raster bündig vorne (hinten eine Teilzelle von 40 mm), offen im Planer."""
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    schublade_belegen(r, kennung, "einsatz", "normal", 1)
    schublade_belegen(r, kennung, "einsatz", "schmal", 1)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    assert a.ausrichtung_setzen("f1", sp.Y, sp.ANFANG)
    return a


def test_planer_zeigt_ueberstand_und_schlaegt_vor(fenster):
    a = _schublade(fenster)
    # „Schmal“ (Überstand rechts 17,5) ganz rechts in der hintersten Zeile: über die Teilzelle bis an die Wand
    assert a.ablegen_bei("schmal", 3 + 11.5 * E, 0.5 + 6.5 * E) is not None
    b = a.belegt("schmal", 0)
    assert b.abdruck.mit_ueberstand and pz.WAND in b.befunde      # 17,5 mm passen rechts nicht (nur 2,75)
    assert b.befunde == {pz.WAND}                                # Teilzelle mit Tasche: keine Warnung (Block 74)
    assert plan_bild(a.plan, 400, 300, a.belegung(), bilder=a.bild).width() == 400
    a.waehlen(("einsatz", "schmal", 0))
    assert a.label_e_ueberstand.text().startswith("rechts 17,5 mm")
    assert a.label_e_befunde.text().startswith("Rot markiert") and "Wand" in a.label_e_befunde.text()
    # Vorschlag: rechts bis 0,5 mm vor die Wand, hinten über die Teilzelle; nach Rückfrage im Designer übernommen
    fragen = []
    a.bestaetigung = lambda titel, text: fragen.append(text) or True
    vorschlag = a.ueberstand_vorschlagen()
    hinten = math.floor((335 - (0.5 + 7 * E - 0.25) - 0.5) * 10 + 1e-6) / 10
    assert vorschlag == {"vorne": 0.0, "rechts": pytest.approx(2.7), "hinten": pytest.approx(hinten), "links": 0.0}
    assert "rechts 2,7 mm" in fragen[0] and "Bisher: rechts 17,5 mm" in fragen[0]
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ
    d = fenster.einsatz_ansicht
    assert d.pfad.stem == "Schmal" and d.einsatz.ueberstand_tupel == pytest.approx((0.0, 2.7, hinten, 0.0))
    assert d.geaendert
    d.rueckgaengig()
    assert d.einsatz.ueberstand_tupel == (0.0, 17.5, 0.0, 0.0)


def test_vorschlag_ablehnen_und_ohne_platz(fenster):
    a = _schublade(fenster)
    assert a.ablegen_bei("normal", 3 + 5.5 * E, 0.5 + 3.5 * E) is not None   # mitten im Feld
    a.waehlen(("einsatz", "normal", 0))
    a.bestaetigung = lambda *_a: pytest.fail("keine Rückfrage ohne Vorschlag")
    assert a.ueberstand_vorschlagen() is None and "kein Überstand möglich" in a.letzte_meldung
    assert a.ablegen_bei("normal", 3 + 0.5 * E, 0.5 + 6.5 * E) is not None   # hinten links
    a.waehlen(("einsatz", "normal", 1))
    a.bestaetigung = lambda *_a: False
    assert a.ueberstand_vorschlagen() is None
    assert fenster.bereiche.currentIndex() != BEREICH_EINSATZ
