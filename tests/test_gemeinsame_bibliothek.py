# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 55: Gemeinsame Bibliothek mit Änderungssignal, Gruppe „Diese Sitzung“, Link-Knopf (S76, S77)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import pipeline
from werkzeugkontur import schubladen as sb
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import (BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, REITER_EINSAETZE, REITER_SCHUBLADEN,
                                REITER_WERKZEUGE, Hauptfenster)
from werkzeugkontur.gui_bibliothek import ROLLE_KOPF, SITZUNG_TITEL, BibliothekDienst
from werkzeugkontur.gui_einsatz import ROLLE_KENNUNG
from werkzeugkontur.stil import stylesheet
from werkzeugkontur.uebernahme import Uebernahmeangaben


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    """Hauptordner mit Stab (Wera), Klotz und einer Schublade, in der der Stab lose liegt."""
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab",
                          katalog=Katalogdaten("Wera", "05 1", "Stab", "100 mm")))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    schubladen = haupt / "Schubladen"
    schubladen.mkdir()
    s = sb.Schublade("lade1", "Werkstatt", 1, 1, werkzeuge=[sb.Posten("stab", 1)])
    (schubladen / "Werkstatt-1-1.json").write_text(json.dumps(s.nach_json()), encoding="utf-8")
    return haupt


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


def _vorrat(fenster) -> list[str]:
    """Werkzeugliste im Einsatz-Designer: Überschriften in Großbuchstaben, Werkzeuge mit Namen."""
    v = fenster.einsatz_ansicht.vorrat
    return [v.item(i).text() if v.item(i).data(ROLLE_KENNUNG) else v.item(i).text().upper() for i in range(v.count())]


def _werkzeuge(fenster) -> list[str]:
    """Reiter Werkzeuge: Überschriften als „# Titel“, Werkzeuge mit Namen."""
    liste = fenster.bibliothek_ansicht.liste
    return [f"# {liste.item(i).text()}" if liste.item(i).data(ROLLE_KOPF) else liste.item(i).text()
            for i in range(liste.count())]


def _einsatz_speichern(fenster, name: str, *kennungen: str):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    assert a.neu()
    a.eigenschaft_setzen("name", name)
    for i, k in enumerate(kennungen):
        a.hinzufuegen(k, 0, -30 + 30 * i)
    return a.speichern()


# Signal in der Bibliothek ohne Qt

def test_bibliothek_meldet_jede_aenderung(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    meldungen = []
    bib.beobachter = lambda kennungen, art: meldungen.append((kennungen, art))
    e = bib.speichern(Eintrag("Stab", _rechteck(100, 20), kennung="stab"))
    bib.umbenennen("stab", "Langer Stab")
    bib.kategorie_anlegen("Neu")
    bib.kategorie_setzen("stab", "Neu")
    bib.kategorie_umbenennen("Neu", "Neuer")              # Kategorie und Eintrag: eine Meldung
    bib.kategorie_loeschen("Neuer")
    with bib.sammeln("uebernommen"):
        bib.speichern(Eintrag("Klotz", _rechteck(40, 20), kennung="klotz"))
        bib.speichern(e)
    bib.laden()
    bib.loeschen("klotz")
    assert meldungen == [(["stab"], "gespeichert"), (["stab"], "umbenannt"), ([], "kategorie"),
                         (["stab"], "kategorie"), (["stab"], "kategorie"), (["stab"], "kategorie"),
                         (["klotz", "stab"], "uebernommen"), ([], "geladen"), (["klotz"], "geloescht")]


def test_sammeln_meldet_auch_nach_einem_fehler(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    meldungen = []
    bib.beobachter = lambda kennungen, art: meldungen.append((kennungen, art))
    with pytest.raises(RuntimeError):
        with bib.sammeln():
            bib.speichern(Eintrag("Stab", _rechteck(100, 20), kennung="stab"))
            raise RuntimeError("halb fertig")
    assert meldungen == [(["stab"], "gespeichert")]


def test_dienst_laedt_erst_bei_bedarf_und_leert_die_sitzung_beim_ordnerwechsel(app, tmp_path):
    d = BibliothekDienst(ab.Ablage(tmp_path / "A"))
    assert d.bib is None and d.eintraege == {} and not (tmp_path / "A").exists()
    signale = []
    d.geaendert.connect(lambda k, art: signale.append((k, art)))
    bib = d.sicherstellen()
    assert bib is not None and (tmp_path / "A" / "Bibliothek").is_dir() and signale == [([], "geladen")]
    assert d.sicherstellen() is bib and len(signale) == 1             # kein zweites Laden
    d.sitzung_merken(["a"])
    d.sitzung_merken(["b", "a"], melden=False)
    assert d.sitzung == ["a", "b"] and signale[-1] == (["a"], "sitzung")
    d.ablage_setzen(ab.Ablage(tmp_path / "B"))
    assert d.sitzung == [] and d.bib is not None and d.bib.ordner == tmp_path / "B" / "Bibliothek"


# Eine Bibliothek für alle Ansichten

def test_alle_ansichten_teilen_eine_bibliothek(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.bereich_setzen(BEREICH_EINSATZ)
    bib = fenster.bibliothek_dienst.bib
    assert bib is not None
    assert fenster.bibliothek_ansicht.bib is bib and fenster.einsatz_ansicht.bib is bib
    assert fenster._bibliothekseintraege() is bib.eintraege


def test_loeschen_im_reiter_werkzeuge_wirkt_sofort_ueberall(fenster):
    _einsatz_speichern(fenster, "Mit Stab", "stab", "klotz")
    pfad = fenster.einsatz_ansicht.pfad
    ab.vorschaupfad(pfad).unlink()                       # ohne PNG: das Bild wird aus der Bibliothek gerechnet
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    s = fenster.schubladen_ansicht
    assert s.waehlen(("schublade", "lade1"))
    hoehe_vorher = s._hoehe(next(d.kennung for d in s.einsaetze.dateien))
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    datei = r.verz.dateien[0]
    assert r.einsatz_waehlen(datei.kennung)
    bild_vorher = r.vorschau(datei).toImage()
    assert [r.werkzeugliste.item(i).text() for i in range(r.werkzeugliste.count())] == ["Stab", "Klotz"]
    assert "Stab" in _vorrat(fenster)
    assert "Wera" in fenster.bibliothek_ansicht.katalogliste.hersteller()

    fenster.reiter_setzen(REITER_WERKZEUGE)
    assert fenster.bibliothek_ansicht.loeschen("stab")

    # Einsatz-Designer: aus der Werkzeugliste weg, der offene Einsatz rechnet mit seiner Kopie (Block 109)
    a = fenster.einsatz_ansicht
    assert "Stab" not in _vorrat(fenster) and "Klotz" in _vorrat(fenster)
    assert [p.kennung for p in a.einsatz.werkzeuge] == ["stab", "klotz"]
    assert any(b.art == "stand_fehlt" and "Stab" in b.text for b in a.befunde)
    assert not any(b.art == "fehlt" for b in a.befunde)
    # Reiter Einsätze: Verweis als fehlend mit altem Stand, Vorschaubild und Höhe bleiben
    assert r.werkzeugliste.item(0).text() == "Stab – fehlt in der Bibliothek (alter Stand)"
    assert r.vorschau(datei).toImage() == bild_vorher
    assert s.name("werkzeug", "stab") is None
    assert s._hoehe(datei.kennung) == hoehe_vorher
    # abgeleitete Katalogliste und Auswahlfelder
    assert "Wera" not in fenster.bibliothek_ansicht.katalogliste.hersteller()

    # Rückgängig im Reiter Werkzeuge meldet sich auch
    fenster.rueckgaengig()
    assert "Stab" in _vorrat(fenster)
    assert r.werkzeugliste.item(0).text() == "Stab" and s.name("werkzeug", "stab") == "Stab"
    assert not any(b.art in ("fehlt", "stand_fehlt") for b in a.befunde)


def test_umbenennen_erscheint_in_allen_ansichten(fenster):
    _einsatz_speichern(fenster, "Mit Stab", "stab")
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    assert r.einsatz_waehlen(r.verz.dateien[0].kennung)
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    s = fenster.schubladen_ansicht
    s.waehlen(("schublade", "lade1"))
    signale = []
    fenster.bibliothek_dienst.geaendert.connect(lambda k, art: signale.append((k, art)))
    fenster.reiter_setzen(REITER_WERKZEUGE)
    assert fenster.bibliothek_ansicht.umbenennen("stab", "Prüfstab")
    assert signale == [(["stab"], "umbenannt")]
    assert "Prüfstab" in _vorrat(fenster) and "Stab" not in _vorrat(fenster)
    assert r.werkzeugliste.item(0).text() == "Stab"           # der Einsatz behält seinen Stand bis zur Übernahme
    fenster.wiederholen()                                  # nichts zu wiederholen
    fenster.rueckgaengig()
    assert signale[-1] == (["stab"], "umbenannt") and r.werkzeugliste.item(0).text() == "Stab"


def test_hoehe_und_standard_aus_dem_einsatz_sieht_die_bibliothek(fenster):
    """Block 46 schrieb mit eigenem Objekt; jetzt sieht der Reiter Werkzeuge den Stand sofort, und eine Änderung
    dort schreibt nichts Altes zurück."""
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    w = fenster.bibliothek_ansicht
    w.eintrag_waehlen("stab")
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    standard = {"formen": [], "schnittlinien": [{"id": "l1", "punkte": [[50.0, -5.0], [50.0, 25.0]]}], "zonen": []}
    assert a._standard_setzen("stab", "Stab", standard)
    assert a.hoehe_eintragen("stab", 12.5)
    assert w.gewaehlt().standard == standard and w.feld_hoehe.value() == 12.5
    assert "1 Schnittlinie" in w.label_standard.text()
    # Umbenennen im Reiter Werkzeuge behält Standard und Höhe auf der Platte
    assert w.umbenennen("stab", "Stab neu")
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("stab")
    assert e.standard == standard and e.hoehe_mm == 12.5 and e.name == "Stab neu"
    # Rückgängig im Designer meldet sich im Reiter Werkzeuge
    a.rueckgaengig()
    assert w.feld_hoehe.value() == 10.0


def test_katalogfenster_folgt_der_bibliothek(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    w = fenster.bibliothek_ansicht
    w.katalog_zeigen()
    gefuellt = []
    w.katalog_dialog.fuellen = lambda: gefuellt.append(True)
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert fenster.einsatz_ansicht.hoehe_eintragen("klotz", 7.0)
    assert gefuellt
    w.katalog_dialog.close()


# Gruppe „Diese Sitzung“ (S77)

def test_gruppe_diese_sitzung_ist_beim_start_leer(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    assert _werkzeuge(fenster) == ["Klotz", "Stab"]
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert SITZUNG_TITEL.upper() not in _vorrat(fenster)


def test_uebernahme_erscheint_oben_in_der_gruppe_diese_sitzung(fenster, beispielbild_kopie):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.bereich_setzen(BEREICH_EINSATZ)                # beide Listen sind geladen und hören zu
    fenster.bild_laden(beispielbild_kopie)
    signale = []
    fenster.bibliothek_dienst.geaendert.connect(lambda k, art: signale.append(art))
    erster = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber", hersteller="Mahr")])
    zweiter = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Zweiter Schieber", "Messzeug")])
    assert signale == ["uebernommen", "uebernommen"]
    assert fenster.bibliothek_dienst.sitzung == [zweiter[0].kennung, erster[0].kennung]
    # Reiter Werkzeuge: oben die Sitzung, Neuestes zuerst, darunter nicht noch einmal
    assert _werkzeuge(fenster) == ["# Diese Sitzung", "Zweiter Schieber", "Messschieber",
                                   "# Weitere Werkzeuge", "Klotz", "Stab"]
    assert "Mahr" in fenster.bibliothek_ansicht.katalogliste.hersteller()
    # Einsatz-Designer: Gruppe vor den Kategorien, nur dort
    v = _vorrat(fenster)
    namen = [t.split("  ·  ")[0] for t in v]              # ohne Höhe: „Name  ·  Höhe fehlt“
    assert namen[:3] == ["DIESE SITZUNG", "Zweiter Schieber", "Messschieber"]
    assert namen.count("Messschieber") == 1 and namen.count("Zweiter Schieber") == 1 and "Stab" in namen
    # Suche gilt auch für die Gruppe
    fenster.einsatz_ansicht.feld_suche.setText("zweiter")
    assert [t.split("  ·  ")[0] for t in _vorrat(fenster)] == ["DIESE SITZUNG", "Zweiter Schieber"]
    fenster.bibliothek_ansicht.feld_suche.setText("Stab")
    assert _werkzeuge(fenster) == ["Stab"]
    fenster.bibliothek_ansicht.feld_suche.setText("Schieber")
    assert _werkzeuge(fenster) == ["# Diese Sitzung", "Zweiter Schieber", "Messschieber"]
    fenster.bibliothek_ansicht.feld_suche.clear()
    # Filter nach Kategorie ebenso
    w = fenster.bibliothek_ansicht
    w.knopf_filter.setzen(kategorie="Messzeug")
    assert _werkzeuge(fenster) == ["# Diese Sitzung", "Zweiter Schieber", "# Weitere Werkzeuge", "Stab"]
    # Überschriften lassen sich nicht wählen
    assert not w.eintrag_waehlen(None) and w.gewaehlt() is None
    assert w.eintrag_waehlen(zweiter[0].kennung) and w.gewaehlt().name == "Zweiter Schieber"
    # ein neues Fenster (Neustart) beginnt ohne Sitzung
    g = Hauptfenster(einstellungsdatei=fenster.einstellungsdatei)
    g.hauptordner_setzen(fenster.optionen.hauptordner)
    g.bereich_setzen(BEREICH_BIBLIOTHEK)
    assert not any(t.startswith("#") for t in _werkzeuge(g)) and len(_werkzeuge(g)) == 4
    g.close()


def test_neu_erfassen_kommt_in_die_gruppe(fenster, beispielbild_kopie):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.bibliothek_ansicht.eintrag_waehlen("klotz")
    fenster.neu_erfassen_beginnen("klotz")
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.eintrag_ersetzen(0)
    assert fenster.bibliothek_dienst.sitzung == ["klotz"]
    assert _werkzeuge(fenster)[:2] == ["# Diese Sitzung", "Klotz"]


# Link-Knopf „Erweiterte Einstellungen“

def test_link_knopf_bleibt_aufgeklappt_normal():
    regeln = [z.strip() for z in stylesheet().splitlines()]
    regel = next(z for z in regeln if z.startswith('QPushButton[rolle="link"]:checked {'))
    assert "font-weight: 500" in regel and "background: transparent" in regel
    # die Regel steht nach der allgemeinen für :checked und gewinnt damit
    allgemein = next(i for i, z in enumerate(regeln) if z.startswith("QPushButton:checked"))
    assert regeln.index(regel) > allgemein


def test_link_knopf_aufgeklappt_im_fenster(fenster, app):
    """Seit Block 114 ist „Erweiterte Einstellungen“ der Kopf einer Gruppe statt eines Link-Knopfs (UI6); geprüft
    wird weiter, dass der Kopf beim Aufklappen nicht springt."""
    k = fenster.knopf_erweitert
    assert k.property("rolle") == "gruppenkopf" and k is fenster.gruppe_erweitert.kopf
    breite_zu = k.sizeHint().width()
    fenster.gruppe_erweitert.setAufgeklappt(True, merken=False)     # ohne Bild ist der Schritt gesperrt
    app.processEvents()
    assert fenster.gruppe_erweitert.aufgeklappt and k.sizeHint().width() == breite_zu
