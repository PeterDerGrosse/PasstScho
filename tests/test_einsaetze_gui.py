# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 52: Bereich Bibliotheken mit Reiter Einsätze (Lastenheft der Suite S74, S12)."""

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import (BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, REITER_EINSAETZE, REITER_WERKZEUGE,
                                Hauptfenster)
from werkzeugkontur.gui_einsatz import VORSCHAU_PX


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    """Hauptordner mit Stab (Höhe 10) und Klotz (Höhe 5) in der Bibliothek."""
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
    f.bibliothek_ansicht.rueckfrage = lambda _titel, _text: True
    yield f
    f.close()


def _speichern(fenster, name: str, *kennungen: str) -> Path:
    """Einsatz im Designer anlegen und speichern."""
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    a.rueckfrage = lambda *_a: True
    assert a.neu()
    a.eigenschaft_setzen("name", name)
    for i, k in enumerate(kennungen):
        a.hinzufuegen(k, 0, -30 + 30 * i)
    return a.speichern()


def _reiter(fenster):
    fenster.reiter_setzen(REITER_EINSAETZE)
    return fenster.einsaetze_ansicht


def _zeilen(r) -> list[str]:
    return [r.liste.item(i).text() for i in range(r.liste.count())]


def _waehlen(r, name: str):
    datei = next(d for d in r.verz.dateien if d.name == name)
    assert r.einsatz_waehlen(datei.kennung)
    return datei


# Modell

def test_bemerkung_im_modell_hin_und_zurueck(tmp_path):
    e = em.Einsatz(name="Fach", bemerkung="Rollwagen oben\nzweite Zeile")
    pfad = em.speichern(e, tmp_path / "e.json")
    assert em.laden(pfad).bemerkung == "Rollwagen oben\nzweite Zeile"
    alt = e.nach_json()
    del alt["bemerkung"]                                            # ältere Datei ohne das Feld
    assert em.Einsatz.aus_json(alt).bemerkung == "" and alt["format"] == em.FORMAT


# Bereich und Reiter

def test_bereich_heisst_bibliotheken_mit_drei_reitern(fenster, app):
    fenster.show()
    assert fenster.knopf_bereich_bibliothek.text() == "Bibliotheken"
    assert fenster.aktion_bereich_bibliothek.text() == "Bibliotheken"
    fenster.aktion_bereich_bibliothek.trigger()
    b = fenster.bibliotheken
    assert [b.knopf(i).text() for i in range(len(b.ansichten))] == ["Werkzeuge", "Einsätze", "Schubladen"]
    assert b.index == REITER_WERKZEUGE and b.aktive_ansicht is fenster.bibliothek_ansicht
    b.knopf(REITER_EINSAETZE).click()
    app.processEvents()
    assert b.aktive_ansicht is fenster.einsaetze_ansicht and fenster.einsaetze_ansicht.isVisible()


def test_vorschaubild_beim_speichern(fenster):
    pfad = _speichern(fenster, "Messzeug", "stab")
    png = pfad.with_suffix(".png")
    assert png.is_file() and "ohne Vorschaubild" not in fenster.einsatz_ansicht.letzte_meldung
    bild = QImage(str(png))
    assert max(bild.width(), bild.height()) == VORSCHAU_PX
    mitte = bild.pixelColor(bild.width() // 2, bild.height() // 2)
    ecke = bild.pixelColor(0, 0)
    assert ecke.alpha() == 0 and mitte.alpha() == 255               # Rand durchsichtig, Werkzeug in der Mitte
    assert mitte.red() > mitte.blue()                               # Kontur orange, nicht der dunkle Bin


def test_liste_mit_bild_groesse_und_anzahl(fenster, ordner):
    _speichern(fenster, "Zwei Stäbe", "stab", "stab")
    einsaetze = ordner / "Einsätze"
    ohne_bild = em.Einsatz(name="Fest", breite=2, tiefe=1, hoehe=6, groesse_automatisch=False)
    (einsaetze / "fest.json").write_text(json.dumps(ohne_bild.nach_json()), encoding="utf-8")
    r = _reiter(fenster)
    zeilen = _zeilen(r)
    assert len(zeilen) == 2 and zeilen[0].startswith("Fest\n2 × 1 × 6") and "0 Werkzeuge" in zeilen[0]
    e = em.laden(einsaetze / "Zwei Stäbe.json")
    assert zeilen[1].startswith(f"Zwei Stäbe\n{e.breite} × {e.tiefe} × ") and "2 Werkzeuge" in zeilen[1]
    assert not r.liste.item(0).icon().isNull()                     # ohne PNG: aus der JSON gerechnet
    _waehlen(r, "Zwei Stäbe")
    assert r.knopf_oeffnen.isEnabled() and r.werkzeugliste.item(0).text() == "2 × Stab"
    assert r.fundort_texte() == ["In keiner Schublade."]
    assert r.bildfeld.pixmap() is not None and not r.bildfeld.pixmap().isNull()


def test_liste_folgt_dem_speichern_im_designer(fenster):
    r = _reiter(fenster)
    assert _zeilen(r) == [] and r.mitte.currentWidget() is r.label_leer
    _speichern(fenster, "Neu gespeichert", "klotz")
    assert len(_zeilen(r)) == 1 and _zeilen(r)[0].startswith("Neu gespeichert")


# Name und Bemerkung

def test_name_und_bemerkung_direkt_bearbeiten(fenster, ordner):
    pfad = _speichern(fenster, "Fach", "stab")
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    pfad.write_text(json.dumps({**daten, "zukunft": {"a": 1}}), encoding="utf-8")   # unbekanntes Feld
    fenster.einsatz_ansicht.neu()                                   # nicht mehr offen im Designer
    r = _reiter(fenster)
    datei = _waehlen(r, "Fach")
    r.feld_name.setText("Messzeug oben")
    r.feld_name.editingFinished.emit()
    r.feld_bemerkung.setPlainText("Schublade 3")
    r.feld_bemerkung.fertig.emit()
    neu = json.loads(pfad.read_text(encoding="utf-8"))
    assert neu["name"] == "Messzeug oben" and neu["bemerkung"] == "Schublade 3" and neu["zukunft"] == {"a": 1}
    assert pfad.exists() and sorted(p.name for p in pfad.parent.glob("*.json")) == ["Fach.json"]   # Datei bleibt
    assert _zeilen(r)[0].startswith("Messzeug oben") and r.gewaehlt().kennung == datei.kennung
    assert fenster.aktion_rueckgaengig.isEnabled()
    fenster.rueckgaengig()
    assert json.loads(pfad.read_text(encoding="utf-8"))["bemerkung"] == ""
    fenster.rueckgaengig()
    assert json.loads(pfad.read_text(encoding="utf-8"))["name"] == "Fach" and r.feld_name.text() == "Fach"
    fenster.wiederholen()
    assert json.loads(pfad.read_text(encoding="utf-8"))["name"] == "Messzeug oben"


def test_bearbeiten_waehrend_der_einsatz_offen_ist(fenster):
    pfad = _speichern(fenster, "Offen", "stab")
    a = fenster.einsatz_ansicht
    r = _reiter(fenster)
    kennung = _waehlen(r, "Offen").kennung
    assert r.umbenennen(kennung, "Umbenannt") and r.bemerkung_setzen(kennung, "Notiz")
    assert a.einsatz.name == "Umbenannt" and a.einsatz.bemerkung == "Notiz" and not a.geaendert
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a.verschieben([a.einsatz.werkzeuge[0].id], 2, 0)
    assert a.speichern() == pfad
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    assert daten["name"] == "Umbenannt" and daten["bemerkung"] == "Notiz"   # Speichern bringt nichts Altes zurück


# Öffnen und Neu

def test_oeffnen_per_doppelklick_fuehrt_in_den_bereich_einsatz(fenster):
    _speichern(fenster, "Erster", "stab")
    zweiter = _speichern(fenster, "Zweiter", "klotz", "klotz")
    fenster.einsatz_ansicht.neu()
    r = _reiter(fenster)
    _waehlen(r, "Zweiter")
    r.liste.itemDoubleClicked.emit(r.liste.currentItem())
    a = fenster.einsatz_ansicht
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ and a.pfad == zweiter
    assert a.einsatz.name == "Zweiter" and len(a.einsatz.werkzeuge) == 2 and len(a.taschen_liste) == 2


def test_oeffnen_fragt_bei_ungespeichertem(fenster):
    _speichern(fenster, "Erster", "stab")
    a = fenster.einsatz_ansicht
    a.hinzufuegen("klotz")                                          # ungespeichert
    fragen = []
    a.rueckfrage = lambda titel, _text: fragen.append(titel) or False
    r = _reiter(fenster)
    _speichern_anderer = r.verz.dateien[0]
    assert r.einsatz_waehlen(_speichern_anderer.kennung)
    # dieselbe Datei ist schon offen: nur umschalten, ohne Rückfrage
    assert fenster.einsatz_oeffnen(_speichern_anderer.pfad) and fragen == []
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ and len(a.einsatz.werkzeuge) == 2
    # eine andere Datei: Rückfrage, bei Nein bleibt alles
    andere = a.einsatzordner() / "Anderer.json"
    em.speichern(em.Einsatz(name="Anderer"), andere)
    fenster.reiter_setzen(REITER_EINSAETZE)
    assert not fenster.einsatz_oeffnen(andere) and fragen == ["Einsatz nicht gespeichert"]
    assert fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK and a.einsatz.name == "Erster"


def test_leiste_ohne_neu_import_duplizieren_und_kopie(fenster):
    """Block 75 (S85): Öffnen, Drucken und Löschen, seit Block 115 im Inspektor-Fuß samt Duplizieren; ein neuer
    Einsatz entsteht im Designer."""
    _speichern(fenster, "Alt", "stab")
    r = _reiter(fenster)
    texte = [k.text() for k in r.leiste.knoepfe.values()]
    assert texte == ["Öffnen", "Drucken …", "Duplizieren", "Löschen …"]
    assert r.knopf_duplizieren.parentWidget() is r.inspektor.fuss
    for alt in ("knopf_neu", "knopf_importieren", "knopf_kopie", "knopf_aktualisieren"):
        assert not hasattr(r, alt)
    assert fenster.einsatz_neu()
    a = fenster.einsatz_ansicht
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ and a.einsatz.werkzeuge == [] and a.pfad is None


def test_oeffnen_im_designer_bleibt(fenster):
    pfad = _speichern(fenster, "Dialog", "stab")
    a = fenster.einsatz_ansicht
    assert a.neu()
    a.oeffnen_abfrage = lambda ordner: pfad if ordner == a.einsatzordner() else None
    assert a.oeffnen() and a.pfad == pfad and a.einsatz.name == "Dialog"


# Duplizieren, Löschen, Import, Export

def test_duplizieren_mit_neuer_kennung(fenster):
    pfad = _speichern(fenster, "Vorlage", "stab")
    r = _reiter(fenster)
    alt = _waehlen(r, "Vorlage")
    r.aktion_duplizieren.trigger()                                 # im Rechtsklickmenü (S85)
    neu = r.gewaehlt()
    assert neu.kennung != alt.kennung and neu.name == "Vorlage (2)" and neu.pfad.name == "Vorlage (2).json"
    assert neu.pfad.with_suffix(".png").read_bytes() == pfad.with_suffix(".png").read_bytes()
    assert neu.daten["werkzeuge"] == alt.daten["werkzeuge"]
    assert r.duplizieren(alt.kennung) and r.gewaehlt().name == "Vorlage (3)"
    fenster.rueckgaengig()
    fenster.rueckgaengig()
    assert [d.name for d in r.verz.dateien] == ["Vorlage"] and not neu.pfad.with_suffix(".png").exists()
    fenster.wiederholen()
    assert r.verz.finden(neu.kennung).pfad == neu.pfad and neu.pfad.with_suffix(".png").exists()


def test_loeschen_mit_rueckfrage_und_rueckgaengig(fenster):
    pfad = _speichern(fenster, "Weg", "stab")
    fenster.einsatz_ansicht.neu()
    json_vorher, png_vorher = pfad.read_bytes(), pfad.with_suffix(".png").read_bytes()
    r = _reiter(fenster)
    kennung = _waehlen(r, "Weg").kennung
    fragen = []
    r.rueckfrage = lambda titel, text: fragen.append(text) or False
    r.knopf_loeschen.click()
    assert "„Weg“" in fragen[0] and "Weg.json" in fragen[0] and pfad.exists()
    r.fundorte = lambda k: [("Werkstatt › Schrank 2 › Schublade 3", "s1")] if k == kennung else []   # Block 53
    r.knopf_loeschen.click()
    assert "Werkstatt › Schrank 2 › Schublade 3" in fragen[1]
    r.rueckfrage = lambda *_a: True
    assert r.loeschen(kennung)
    assert not pfad.exists() and not pfad.with_suffix(".png").exists() and _zeilen(r) == []
    fenster.rueckgaengig()
    assert pfad.read_bytes() == json_vorher and pfad.with_suffix(".png").read_bytes() == png_vorher
    assert r.gewaehlt().kennung == kennung
    fenster.wiederholen()
    assert not pfad.exists() and "Wiederholt: Löschen" in fenster.statusBar().currentMessage()


def test_loeschen_der_offenen_datei(fenster):
    pfad = _speichern(fenster, "Offen", "stab")
    r = _reiter(fenster)
    assert r.loeschen(_waehlen(r, "Offen").kennung)
    a = fenster.einsatz_ansicht
    assert a.pfad is None and a.einsatz.name == "Offen" and a.geaendert   # bleibt offen, gilt als ungespeichert
    assert not pfad.exists()


def test_kopie_exportieren(fenster, tmp_path):
    pfad = _speichern(fenster, "Weitergabe", "stab")
    r = _reiter(fenster)
    kennung = _waehlen(r, "Weitergabe").kennung
    aussen = tmp_path / "aussen" / "Kopie.json"
    assert r.kopie_exportieren(kennung, aussen) == aussen
    assert aussen.read_bytes() == pfad.read_bytes() and aussen.with_suffix(".png").is_file()
    assert r.kopie_exportieren(kennung, pfad.parent / "Doppelt.json") is None and "dieselbe Kennung" in r.letzte_meldung


# Werkzeuge im Einsatz (S12)

def test_werkzeug_loeschen_nennt_die_einsaetze(fenster):
    _speichern(fenster, "Zwei Stäbe", "stab", "stab")
    _speichern(fenster, "Nur Klotz", "klotz")
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    fragen = []
    w.rueckfrage = lambda titel, text: fragen.append(text) or True
    assert w.loeschen("stab")
    assert "Einsatz „Zwei Stäbe“ (2×)" in fragen[0] and "Nur Klotz" not in fragen[0]
    assert "fehlt in der Bibliothek" in fragen[0]
    assert w.loeschen("klotz") and "Einsatz „Nur Klotz“" in fragen[1]
    # danach erscheint der Verweis als fehlend
    r = _reiter(fenster)
    _waehlen(r, "Zwei Stäbe")
    item = r.werkzeugliste.item(0)
    assert item.text() == "2 × Stab – fehlt in der Bibliothek (alter Stand)"     # Name aus dem Stand (Block 109)
    r.werkzeugliste.itemClicked.emit(item)
    assert fenster.bibliotheken.index == REITER_EINSAETZE and "fehlt in der Bibliothek" in r.letzte_meldung


def test_klick_auf_werkzeug_springt_zum_reiter_werkzeuge(fenster):
    _speichern(fenster, "Gemischt", "stab", "klotz")
    fenster.reiter_setzen(REITER_WERKZEUGE)
    fenster.bibliothek_ansicht.feld_suche.setText("Stab")          # Klotz ist ausgeblendet
    r = _reiter(fenster)
    _waehlen(r, "Gemischt")
    texte = [r.werkzeugliste.item(i).text() for i in range(r.werkzeugliste.count())]
    assert texte == ["Stab", "Klotz"]
    r.werkzeugliste.itemClicked.emit(r.werkzeugliste.item(1))
    w = fenster.bibliothek_ansicht
    assert fenster.bibliotheken.index == REITER_WERKZEUGE and w.gewaehlt().kennung == "klotz"
    assert fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK


def test_rueckgaengig_je_reiter(fenster):
    _speichern(fenster, "Fach", "stab")
    fenster.reiter_setzen(REITER_WERKZEUGE)
    fenster.bibliothek_ansicht.umbenennen("klotz", "Würfel")
    r = _reiter(fenster)
    assert not fenster.aktion_rueckgaengig.isEnabled()              # der Reiter Einsätze hat seinen eigenen
    r.umbenennen(_waehlen(r, "Fach").kennung, "Kiste")
    fenster.reiter_setzen(REITER_WERKZEUGE)
    fenster.rueckgaengig()
    assert Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("klotz").name == "Klotz"
    assert r.verz.dateien[0].name == "Kiste"
    fenster.reiter_setzen(REITER_EINSAETZE)
    fenster.rueckgaengig()
    assert r.verz.dateien[0].name == "Fach"


def test_hauptordner_wechsel_leert_den_verlauf_des_reiters(fenster, tmp_path):
    _speichern(fenster, "Fach", "stab")
    r = _reiter(fenster)
    r.umbenennen(_waehlen(r, "Fach").kennung, "Kiste")
    assert r.verlauf.rueckgaengig_moeglich
    fenster.einsatz_ansicht.neu()
    assert fenster.hauptordner_setzen(tmp_path / "anderer")
    assert not r.verlauf.rueckgaengig_moeglich and _zeilen(r) == []
