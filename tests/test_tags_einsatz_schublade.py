# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 104: Tags für Einsätze und Schubladen nach dem Muster der Werkzeug-Tags (Block 56)."""

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import brep_dienst as bdienst
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur import schubladen as sb
from werkzeugkontur import suche
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, BEREICH_SCHUBLADE, REITER_EINSAETZE, REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_vorschau3d import _geometrie_stand


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    return tmp_path


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.einsatz_ansicht.hoehe_abfrage = lambda _e: pytest.fail("Höhenabfrage unerwartet")
    f.einsatz_ansicht.name_abfrage = lambda v: v
    f.einsaetze_ansicht.rueckfrage = lambda _titel, _text: True
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.close()


def _speichern(fenster, name: str, *kennungen: str) -> Path:
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    assert a.neu() is not False
    a.eigenschaft_setzen("name", name)
    for i, k in enumerate(kennungen):
        a.hinzufuegen(k, 0, -30 + 30 * i)
    return a.speichern()


def _einsaetze(fenster):
    fenster.reiter_setzen(REITER_EINSAETZE)
    return fenster.einsaetze_ansicht


def _kennung(r, name: str) -> str:
    return next(d.kennung for d in r.verz.dateien if d.name == name)


def _namen(r) -> list[str]:
    return [r.liste.item(i).text().splitlines()[0] for i in range(r.liste.count())]


def _filter(r, tag: str | None) -> None:
    """Tag im Filterknopf (S98, Block 130) setzen wie ein Haken im Klappfeld; None hebt den Tag-Filter auf."""
    r.knopf_filter.setzen(tags=[] if tag is None else [tag])


def _tagwerte(r) -> list[str]:
    """Tags, die das Klappfeld zur Wahl anbietet."""
    liste = r.knopf_filter.feld.felder["tags"]
    return [liste.item(i).text() for i in range(liste.count())]


def _tags_im_filter(r) -> list[str]:
    return r.knopf_filter.zustand.tags


# Modell

def test_einsatz_tags_hin_und_zurueck(tmp_path):
    e = em.Einsatz(name="Fach", tags=["Elektro", "elektro ", "  Prüfen  mit Strom ", "neu", ""])
    assert "tags" in e.nach_json()
    e = em.Einsatz.aus_json(e.nach_json())
    assert e.tags == ["Elektro", "Prüfen mit Strom"]                  # bereinigt wie bei Werkzeugen, „neu“ fällt weg
    ohne = em.Einsatz(name="Ohne").nach_json()
    assert "tags" not in ohne                                         # leer: kein Schlüssel
    assert em.Einsatz.aus_json(ohne).tags == []                       # alte Datei ohne Schlüssel
    assert em.Einsatz.aus_json({**ohne, "tags": "kaputt"}).tags == []
    assert em.Einsatz.aus_json({**ohne, "tags": [1, None, "ok"]}).tags == ["ok"]


def test_schublade_tags_hin_und_zurueck():
    s = sb.Schublade("k1", "Werkstatt", tags=["Rollwagen", "rollwagen"])
    d = s.nach_json()
    assert d["tags"] == ["Rollwagen"]
    assert sb.Schublade.aus_json(d).tags == ["Rollwagen"]
    alt = sb.Schublade("k2", "Werkstatt").nach_json()
    assert "tags" not in alt and sb.Schublade.aus_json(alt).tags == []
    assert "tags" not in sb.Schublade.aus_json(alt).extra


def test_tags_aendern_die_geometrie_nicht():
    e = em.Einsatz(name="A")
    mit = em.Einsatz.aus_json({**e.nach_json(), "tags": ["x"]})
    assert _geometrie_stand(e, {})[0] == _geometrie_stand(mit, {})[0]
    assert bdienst.stand_schluessel(e, {}) == bdienst.stand_schluessel(mit, {})


def test_suche_findet_tags(tmp_path):
    pfad = em.speichern(em.Einsatz(name="Kasten", tags=["Elektro"]), tmp_path / "Kasten.json")
    datei = ab.Datei("k", "Kasten", pfad, json.loads(pfad.read_text(encoding="utf-8")))
    assert suche.einsaetze([datei], {}, "elektro") == {"k": ""}
    bestand = sb.Bestand([sb.Schublade("s1", "Werkstatt", tags=["Rollwagen"])])
    assert suche.schubladen(bestand, ab.Verzeichnis([], []), {}, "rollwagen") == {"s1": ""}


# Reiter Einsätze

def test_einsatz_tags_bearbeiten_filtern_rueckgaengig(fenster):
    pfad = _speichern(fenster, "Elektrik", "stab")
    _speichern(fenster, "Holz", "klotz")
    fenster.einsatz_ansicht.neu()
    r = _einsaetze(fenster)
    k = _kennung(r, "Elektrik")
    assert r.einsatz_waehlen(k)
    assert r.tag_editor.isEnabled()
    assert r.tag_editor.hinzufuegen("Elektro")                       # wie Enter im Feld
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    assert daten["tags"] == ["Elektro"] and daten["name"] == "Elektrik"
    assert "Tags: Elektro" in r.liste.currentItem().text()
    assert r.tag_editor.tags() == ["Elektro"]
    # Filter
    assert _tagwerte(r) == ["Elektro"]
    _filter(r, "Elektro")
    assert _namen(r) == ["Elektrik"]
    assert "1 von 2" in r.label_anzahl.text()
    _filter(r, None)
    assert sorted(_namen(r)) == ["Elektrik", "Holz"]
    # Entfernen und Rückgängig
    _filter(r, "Elektro")
    assert r.tags_setzen(k, [])
    assert "tags" not in json.loads(pfad.read_text(encoding="utf-8"))   # leer: Schlüssel weg
    assert _tags_im_filter(r) == [] and _tagwerte(r) == []        # Tag weg: fällt aus dem Filter
    r.rueckgaengig()
    assert json.loads(pfad.read_text(encoding="utf-8"))["tags"] == ["Elektro"]
    r.wiederholen()
    assert "tags" not in json.loads(pfad.read_text(encoding="utf-8"))
    assert not r.tags_setzen(k, [])                                  # gleicher Wert: kein Schritt


def test_einsatz_tags_waehrend_offen_im_designer(fenster):
    pfad = _speichern(fenster, "Offen", "stab")
    a = fenster.einsatz_ansicht
    r = _einsaetze(fenster)
    k = _kennung(r, "Offen")
    assert r.tags_setzen(k, ["Werkbank"])
    assert a.einsatz.tags == ["Werkbank"] and not a.geaendert
    assert r.tags_setzen(k, [])
    assert a.einsatz.tags == [] and not a.geaendert                  # leere Tags: kein falsches „geändert“
    assert r.tags_setzen(k, ["Werkbank", "Rot"])
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a.verschieben([a.einsatz.werkzeuge[0].id], 2, 0)
    assert a.speichern() == pfad
    assert json.loads(pfad.read_text(encoding="utf-8"))["tags"] == ["Werkbank", "Rot"]   # nichts Altes zurück


def test_suche_im_reiter_findet_tag(fenster):
    _speichern(fenster, "Elektrik", "stab")
    _speichern(fenster, "Holz", "klotz")
    r = _einsaetze(fenster)
    r.tags_setzen(_kennung(r, "Holz"), ["Schreinerei"])
    r.feld_suche.setText("schrein")
    assert _namen(r) == ["Holz"]


# Reiter Schubladen

def _schubladen(fenster):
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    return fenster.schubladen_ansicht


def test_schublade_tags_bearbeiten_filtern_rueckgaengig(fenster):
    r = _schubladen(fenster)
    k1 = r.neue_schublade("Werkstatt", 1)
    k2 = r.neue_schublade("Keller", 2)
    assert r.waehlen(("schublade", k1))
    assert r.tag_editor.hinzufuegen("Rollwagen")
    pfad = r.bestand.pfade[k1]
    assert json.loads(pfad.read_text(encoding="utf-8"))["tags"] == ["Rollwagen"]
    assert "tags" not in json.loads(r.bestand.pfade[k2].read_text(encoding="utf-8"))
    assert any("Tags: Rollwagen" in z for z in r.baumtexte())
    assert _tagwerte(r) == ["Rollwagen"]
    _filter(r, "Rollwagen")
    texte = r.baumtexte()
    assert any("Werkstatt" in z for z in texte) and not any("Keller" in z for z in texte)
    assert r.label_anzahl.text().startswith("1 von 2")
    _filter(r, None)
    assert any("Keller" in z for z in r.baumtexte())
    r.rueckgaengig()
    assert "tags" not in json.loads(pfad.read_text(encoding="utf-8"))
    r.wiederholen()
    assert json.loads(pfad.read_text(encoding="utf-8"))["tags"] == ["Rollwagen"]


def test_planer_speichern_behaelt_tags(fenster):
    r = _schubladen(fenster)
    k = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(k, 400, 300, 80)
    assert fenster.schublade_planen(k)
    a = fenster.schublade_ansicht
    r.tags_setzen(k, ["Rollwagen"])                                    # im Reiter, während der Planer offen ist
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    a.innenmass_setzen(410, 300, 80)
    assert a.speichern()
    assert json.loads(r.bestand.pfade[k].read_text(encoding="utf-8"))["tags"] == ["Rollwagen"]


def test_filter_gibt_ausgeblendete_auswahl_frei(fenster):
    _speichern(fenster, "Elektrik", "stab")
    _speichern(fenster, "Holz", "klotz")
    r = _einsaetze(fenster)
    r.tags_setzen(_kennung(r, "Elektrik"), ["Elektro"])
    _filter(r, "Elektro")
    assert _namen(r) == ["Elektrik"]
    assert r.einsatz_waehlen(_kennung(r, "Holz"))                     # Sprung zu einem ausgeblendeten Einsatz
    assert _tags_im_filter(r) == [] and sorted(_namen(r)) == ["Elektrik", "Holz"]
    s = _schubladen(fenster)
    k1 = s.neue_schublade("Werkstatt", 1)
    s.tags_setzen(k1, ["Rollwagen"])
    _filter(s, "Rollwagen")
    k2 = s.neue_schublade("Keller", 1)                                 # neue Schublade ohne Tag: wird gezeigt
    assert s.gewaehlt() is not None and s.gewaehlt().kennung == k2
    assert _tags_im_filter(s) == []


def test_tag_entfernen_laesst_filter_und_suche(fenster):
    """Block 102b: Tag am gewählten Eintrag entfernen, andere tragen ihn noch: Filter und Suche bleiben."""
    _speichern(fenster, "Elektrik", "stab")
    _speichern(fenster, "Holz", "klotz")
    r = _einsaetze(fenster)
    ke, kh = _kennung(r, "Elektrik"), _kennung(r, "Holz")
    r.tags_setzen(ke, ["x"])
    r.tags_setzen(kh, ["x"])
    _filter(r, "x")
    r.feld_suche.setText("elektrik")
    assert r.einsatz_waehlen(ke) and _namen(r) == ["Elektrik"]
    assert r.tags_setzen(ke, [])
    assert r.feld_suche.text() == "elektrik"
    assert _tags_im_filter(r) == ["x"] and _namen(r) == []
    r.laden()                                                        # Neuladen setzt nichts zurück
    assert r.feld_suche.text() == "elektrik" and _tags_im_filter(r) == ["x"]
    r.feld_suche.clear()
    assert _namen(r) == ["Holz"]
    assert r.tags_setzen(kh, [])                                     # keiner trägt „x“ mehr: „Alle Tags“
    assert _tags_im_filter(r) == [] and sorted(_namen(r)) == ["Elektrik", "Holz"]

    s = _schubladen(fenster)
    k1 = s.neue_schublade("Werkstatt", 1)
    k2 = s.neue_schublade("Keller", 2)
    s.tags_setzen(k1, ["Rollwagen"])
    s.tags_setzen(k2, ["Rollwagen"])
    _filter(s, "Rollwagen")
    s.feld_suche.setText("werkstatt")
    assert s.waehlen(("schublade", k1))
    assert s.tags_setzen(k1, [])
    assert s.feld_suche.text() == "werkstatt" and _tags_im_filter(s) == ["Rollwagen"]
    s.laden()
    assert s.feld_suche.text() == "werkstatt" and _tags_im_filter(s) == ["Rollwagen"]
    s.feld_suche.clear()
    texte = s.baumtexte()
    assert any("Keller" in z for z in texte) and not any("Werkstatt" in z for z in texte)
    assert s.tags_setzen(k2, [])
    assert _tags_im_filter(s) == []
