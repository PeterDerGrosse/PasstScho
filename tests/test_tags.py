# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 56: Tags, abgeleitetes „neu“, „nicht mehr verwenden“ (Lastenheft der Suite S11a, S11b, S49)."""

import json
import os
from datetime import datetime, timedelta

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QApplication

from werkzeugkontur import pipeline, suche
from werkzeugkontur.bibliothek import (DATEI_WERKZEUG, TAG_NEU, TAG_NICHT_VERWENDEN, Bibliothek, Eintrag, Herkunft,
                                       ist_neu, tags_bereinigen)
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, UEBERSCHREIBEN, Hauptfenster, UebernahmeDialog
from werkzeugkontur import filter as fl
from werkzeugkontur.gui_bibliothek import ROLLE_CHIPS, ROLLE_GRAU, ROLLE_KENNUNG, passt
from werkzeugkontur.gui_einsatz import ROLLE_KENNUNG as ROLLE_VORRAT
from werkzeugkontur.gui_einsatz import MIME_KENNUNG
from werkzeugkontur.katalogliste import tagliste
from werkzeugkontur.uebernahme import Uebernahmeangaben

JETZT = datetime(2026, 11, 20, 12, 0, 0)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _eintrag(name="Zange", datum="", **felder) -> Eintrag:
    return Eintrag(name, _rechteck(100, 20), herkunft=Herkunft(datum=datum), kennung=name[:4].lower(), **felder)


def _vor(stunden: float) -> str:
    return (JETZT - timedelta(hours=stunden)).isoformat(timespec="seconds")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


# Modell

def test_tags_bereinigen():
    assert tags_bereinigen(["  Lieblings  Zange ", "lieblings zange", "", "   ", "Neu", "NEU", "Bit"]) == \
        ["Lieblings Zange", "Bit"]                                    # trimmen, ohne Groß/klein eindeutig, kein „neu“
    assert tags_bereinigen(["Nicht Mehr VERWENDEN"]) == [TAG_NICHT_VERWENDEN]
    assert tags_bereinigen(None) == [] and tags_bereinigen("Zange") == [] and tags_bereinigen([1, None, "x"]) == ["x"]


def test_modell_hin_und_zurueck_und_alte_datei(tmp_path):
    e = _eintrag(tags=["Lieblings", "Wera"], neu_ausgeblendet=True)
    daten = e.nach_json()
    assert daten["tags"] == ["Lieblings", "Wera"] and daten["neu_ausgeblendet"] is True and daten["format"] == 1
    zurueck = Eintrag.aus_json(json.loads(json.dumps(daten)))
    assert zurueck.tags == ["Lieblings", "Wera"] and zurueck.neu_ausgeblendet is True
    # ohne Tags und ohne Flag stehen die Felder nicht in der Datei: Format und Dateien bleiben wie vorher
    leer = _eintrag().nach_json()
    assert "tags" not in leer and "neu_ausgeblendet" not in leer
    alt = Eintrag.aus_json(leer)
    assert alt.tags == [] and alt.neu_ausgeblendet is False
    # unbrauchbare Werte in der Datei fallen weg, statt den Eintrag zu verwerfen
    kaputt = {**leer, "tags": "Zange", "neu_ausgeblendet": "ja"}
    e2 = Eintrag.aus_json(kaputt)
    assert e2.tags == [] and e2.neu_ausgeblendet is False
    # auf der Platte
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(e)
    gelesen = json.loads((e.ordner / DATEI_WERKZEUG).read_text(encoding="utf-8"))
    assert gelesen["tags"] == ["Lieblings", "Wera"]
    assert Bibliothek.oeffnen(tmp_path / "Bibliothek").eintrag(e.kennung).tags == ["Lieblings", "Wera"]


def test_bibliothek_tags_setzen_meldet(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(_eintrag())
    meldungen = []
    bib.beobachter = lambda kennungen, art: meldungen.append((kennungen, art))
    bib.tags_setzen("zang", [" Bit ", "bit", "Wera"])
    assert bib.eintrag("zang").tags == ["Bit", "Wera"] and meldungen == [(["zang"], "tags")]
    bib.neu_ausblenden("zang")
    assert bib.eintrag("zang").neu_ausgeblendet and meldungen[-1] == (["zang"], "tags")
    neu = Bibliothek.oeffnen(tmp_path / "Bibliothek").eintrag("zang")
    assert neu.tags == ["Bit", "Wera"] and neu.neu_ausgeblendet


def test_neu_ist_abgeleitet_24_stunden():
    assert ist_neu(_eintrag(datum=_vor(0)), JETZT)
    assert ist_neu(_eintrag(datum=_vor(23.9)), JETZT)
    assert not ist_neu(_eintrag(datum=_vor(24)), JETZT)
    assert not ist_neu(_eintrag(datum=_vor(48)), JETZT)
    assert not ist_neu(_eintrag(datum=""), JETZT) and not ist_neu(_eintrag(datum="gestern"), JETZT)
    assert ist_neu(_eintrag(datum=_vor(-0.5)), JETZT)                  # Uhr geht etwas vor
    assert not ist_neu(_eintrag(datum=_vor(-5)), JETZT)
    e = _eintrag(datum=_vor(1), tags=["Bit"])
    assert e.chips(JETZT) == [TAG_NEU, "Bit"]
    e.neu_ausgeblendet = True                                          # von Hand ausgeblendet
    assert e.chips(JETZT) == ["Bit"] and not ist_neu(e, JETZT)
    # nie als Tag gespeichert
    assert TAG_NEU not in _eintrag(datum=_vor(1)).nach_json().get("tags", [])


def test_nicht_verwenden_markierung():
    assert not _eintrag().nicht_verwenden
    assert _eintrag(tags=["Bit", TAG_NICHT_VERWENDEN]).nicht_verwenden


# Abgeleitete Liste, Filter, Suche

def test_tagliste_abgeleitet():
    a = _eintrag("Zange", tags=["Wera", "lieblings"])
    b = _eintrag("Bit", tags=["Lieblings", "alt"])
    assert tagliste([a, b]) == ["alt", "Lieblings", TAG_NICHT_VERWENDEN, "Wera"]     # Schreibweise des ersten nach Kennung
    assert tagliste([]) == [TAG_NICHT_VERWENDEN]                      # der reservierte Tag ist immer wählbar
    assert TAG_NEU not in tagliste([_eintrag(datum=_vor(1))])


def test_filter_und_suche_nach_tag():
    a = _eintrag("Zange", datum=_vor(2), tags=["Wera"])
    b = _eintrag("Bit", datum=_vor(100), tags=["Lieblings Bit"])
    wera = fl.Filterzustand(tags=["wera"])                              # Tag-Filter (S98, filter.py)
    assert fl.werkzeug_passt(a, wera) and not fl.werkzeug_passt(b, wera)
    assert fl.werkzeug_passt(b, fl.Filterzustand(tags=["lieblings bit"])) and passt(b, "", None)
    assert passt(a, "zange", None) and not passt(a, "bit", None)
    # „neu“ ist ein Filter und ein Suchwort, solange der Chip dasteht (feste Zeit über `werkzeug_felder`)
    assert "neu" in suche.werkzeug_felder(a, JETZT) and "neu" not in suche.werkzeug_felder(b, JETZT)
    assert TAG_NEU not in suche.werkzeug_felder(a, datetime.fromisoformat(a.herkunft.datum) + timedelta(days=5))
    eintraege = {"zang": a, "bit": b}
    assert suche.werkzeuge(eintraege, "wera") == {"zang": ""}          # Tag trägt als eigenes Feld, kein Grund
    assert suche.werkzeuge(eintraege, "LIEBLINGS") == {"bit": ""}
    assert suche.werkzeuge(eintraege, "bit lieblings") == {"bit": ""}
    assert suche.werkzeuge(eintraege, "wera lieblings") == {}


# Oberfläche

@pytest.fixture
def ordner(tmp_path):
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bild = np.full((20, 100, 3), 50, np.uint8)
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab",
                          herkunft=Herkunft(datum="2026-01-01T10:00:00"), tags=["Wera"]), bild)
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz",
                          herkunft=Herkunft(datum="2026-01-01T10:00:00"), tags=["Wera", TAG_NICHT_VERWENDEN]), bild)
    bib.speichern(Eintrag("Würfel", _rechteck(20, 20), hoehe_mm=5.0, kennung="wuerfel",
                          herkunft=Herkunft(datum=datetime.now().isoformat(timespec="seconds"))), bild)
    return haupt


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.bibliothek_ansicht.rueckfrage = lambda _titel, _text: True
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.einsatz_ansicht.hoehe_abfrage = lambda _e: pytest.fail("Höhenabfrage unerwartet")
    yield f
    f.close()


def _ansicht(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    return fenster.bibliothek_ansicht


def _zeile(ansicht, kennung):
    liste = ansicht.liste
    return next(liste.item(i) for i in range(liste.count()) if liste.item(i).data(ROLLE_KENNUNG) == kennung)


def _namen(ansicht) -> list[str]:
    return [ansicht.liste.item(i).text() for i in range(ansicht.liste.count())
            if ansicht.liste.item(i).data(ROLLE_KENNUNG)]


def test_liste_zeigt_chips_und_graut_aus(fenster):
    a = _ansicht(fenster)
    assert _zeile(a, "stab").data(ROLLE_CHIPS) == ["Wera"] and _zeile(a, "stab").data(ROLLE_GRAU) is False
    assert _zeile(a, "klotz").data(ROLLE_CHIPS) == ["Wera", TAG_NICHT_VERWENDEN]
    assert _zeile(a, "klotz").data(ROLLE_GRAU) is True
    assert _zeile(a, "wuerfel").data(ROLLE_CHIPS) == [TAG_NEU]           # eben erst übernommen
    assert "nicht mehr verwenden" in a.karte.fuer_item(_zeile(a, "klotz")).text.lower()   # Karte (S97)
    a.liste.viewport().grab()                                            # Zeichnen ohne Fehler
    a.ansicht_setzen(kacheln=False)
    a.liste.viewport().grab()


def test_tag_filter_in_der_werkzeugliste(fenster):
    a = _ansicht(fenster)
    liste = a.knopf_filter.feld.felder["tags"]                          # Tags im Filter (S98, Block 130)
    daten = [liste.item(i).data(Qt.UserRole) for i in range(liste.count())]
    assert daten == [TAG_NEU, TAG_NICHT_VERWENDEN, "Wera"]
    liste.item(daten.index("Wera")).setCheckState(Qt.Checked)
    assert _namen(a) == ["Klotz", "Stab"] and a.knopf_filter.text() == "Filter (1)"
    a.knopf_filter.setzen(tags=[TAG_NEU])
    assert _namen(a) == ["Würfel"]
    a.knopf_filter.setzen(tags=[TAG_NEU, "Wera"])                       # mehrere: ein Treffer genügt
    assert len(_namen(a)) == 3
    a.knopf_filter.setzen(tags=[])
    assert len(_namen(a)) == 3
    # Tag in der Suche
    a.feld_suche.setText("wera")
    assert _namen(a) == ["Klotz", "Stab"]
    a.feld_suche.setText("nicht mehr")
    assert _namen(a) == ["Klotz"]
    a.feld_suche.setText("")
    # Filter auf einen Tag, der wegfällt: der Tag fällt aus dem Filter
    a.knopf_filter.setzen(tags=["Wera"])
    a.tags_setzen("stab", [])
    a.tags_setzen("klotz", [TAG_NICHT_VERWENDEN])
    assert a.knopf_filter.zustand.tags == [] and len(_namen(a)) == 3


def test_tags_in_den_details_setzen_entfernen_und_rueckgaengig(fenster):
    a = _ansicht(fenster)
    assert a.eintrag_waehlen("stab")
    assert a.tag_editor.leiste.texte() == ["Wera"]
    assert "Wera" not in a.tag_editor.feld.werte() and TAG_NICHT_VERWENDEN in a.tag_editor.feld.werte()
    # nur Listenwerte (S83): ein unbekannter Tag fragt „Neuen Tag anlegen?“ (Block 87)
    feld = a.tag_editor.feld
    fragen = []
    feld.frage_anlegen = lambda w: fragen.append(w) or False
    feld.combo.lineEdit().setText("Lieblings")
    feld.combo.lineEdit().editingFinished.emit()                         # Nein: nichts angelegt, Feld leer
    assert fragen == ["Lieblings"] and a.bib.eintrag("stab").tags == ["Wera"] and feld.text() == ""
    assert "Lieblings" not in a.bib.listenwerte("tag") and feld.combo.lineEdit().text() == ""
    assert not a.tag_editor.hinzufuegen("Lieblings") and fragen == ["Lieblings", "Lieblings"]
    feld.frage_anlegen = lambda w: fragen.append(w) or True
    schritte = len(a.verlauf._zurueck)
    feld.combo.lineEdit().setText("Lieblings")
    feld.combo.lineEdit().editingFinished.emit()                         # Ja: in listen.json und am Werkzeug
    assert a.entwurf_felder() == ["tags"] and a.bib.eintrag("stab").tags == ["Wera"]   # erst nach Speichern
    assert a.details_speichern()
    assert a.bib.eintrag("stab").tags == ["Wera", "Lieblings"] and "Lieblings" in a.bib.listen["tag"]
    assert len(a.verlauf._zurueck) == schritte + 2                       # Anlegen und Tag setzen
    fenster.rueckgaengig()
    fenster.rueckgaengig()
    assert a.bib.eintrag("stab").tags == ["Wera"] and "Lieblings" not in a.bib.listen["tag"]
    assert a.listenwert_anlegen("tag", "Lieblings")
    a.tag_editor.feld.waehlen(a.tag_editor.feld.werte().index("Lieblings"))
    assert a.details_speichern()
    assert a.bib.eintrag("stab").tags == ["Wera", "Lieblings"]
    assert a.tag_editor.leiste.texte() == ["Wera", "Lieblings"] and a.tag_editor.feld.text() == ""
    # Auswahl aus der Liste
    a.tag_editor.feld.waehlen(a.tag_editor.feld.werte().index(TAG_NICHT_VERWENDEN))
    assert a.details_speichern()
    assert a.bib.eintrag("stab").tags == ["Wera", "Lieblings", TAG_NICHT_VERWENDEN]
    assert _zeile(a, "stab").data(ROLLE_GRAU) is True
    # × entfernt
    wera = next(c for c in a.tag_editor.leiste.chips if c.text == "Wera")
    wera.knopf.click()
    assert a.details_speichern()
    assert a.bib.eintrag("stab").tags == ["Lieblings", TAG_NICHT_VERWENDEN]
    # auf der Platte
    assert json.loads((a.bib.eintrag("stab").ordner / DATEI_WERKZEUG).read_text("utf-8"))["tags"] == \
        ["Lieblings", TAG_NICHT_VERWENDEN]
    # Rückgängig und Wiederholen, ein Schritt je Änderung
    a.rueckgaengig()
    assert a.bib.eintrag("stab").tags == ["Wera", "Lieblings", TAG_NICHT_VERWENDEN]
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.bib.eintrag("stab").tags == ["Wera"] and a.tag_editor.leiste.texte() == ["Wera"]
    assert _zeile(a, "stab").data(ROLLE_GRAU) is False
    a.wiederholen()
    assert a.bib.eintrag("stab").tags == ["Wera", "Lieblings"]
    # bereinigt derselbe Wert: keine Änderung, kein Schritt; ein vorhandener Tag in anderer Schreibweise kommt nicht dazu
    assert not a.tags_setzen("stab", ["Wera", " Lieblings ", "lieblings"]) and a.bib.eintrag("stab").tags == ["Wera", "Lieblings"]
    assert not a.tag_editor.hinzufuegen("  lieblings ")
    assert not a.tag_editor.hinzufuegen("NEU")                           # „neu“ ist abgeleitet, kein Tag


def test_neu_chip_in_den_details_ausblenden_und_rueckgaengig(fenster):
    a = _ansicht(fenster)
    assert a.eintrag_waehlen("wuerfel")
    assert a.tag_editor.leiste.texte() == [TAG_NEU]
    next(c for c in a.tag_editor.leiste.chips if c.text == TAG_NEU).knopf.click()
    assert a.bib.eintrag("wuerfel").neu_ausgeblendet is True
    assert a.tag_editor.leiste.texte() == [] and _zeile(a, "wuerfel").data(ROLLE_CHIPS) == []
    a.knopf_filter.setzen(tags=[TAG_NEU])                               # „neu“ bleibt wählbar
    assert a.knopf_filter.zustand.tags == [TAG_NEU]
    assert _namen(a) == []                                               # ausgeblendet, also auch nicht „neu“
    a.knopf_filter.setzen(tags=[])
    assert Bibliothek.oeffnen(a.ordner).eintrag("wuerfel").neu_ausgeblendet is True
    a.rueckgaengig()
    assert a.bib.eintrag("wuerfel").neu_ausgeblendet is False and a.tag_editor.leiste.texte() == [TAG_NEU]


def test_aenderung_erreicht_den_einsatz_designer(fenster):
    a = _ansicht(fenster)
    e = fenster.einsatz_ansicht
    meldungen = []
    fenster.bibliothek_dienst.geaendert.connect(lambda k, art: meldungen.append((k, art)))
    a.tags_setzen("stab", ["Wera", TAG_NICHT_VERWENDEN])
    assert meldungen == [(["stab"], "tags")]                             # eine Meldung, Art „tags“
    fenster.bereich_setzen(BEREICH_EINSATZ)
    zeile = next(e.vorrat.item(i) for i in range(e.vorrat.count()) if e.vorrat.item(i).data(ROLLE_VORRAT) == "stab")
    assert TAG_NICHT_VERWENDEN in zeile.text() and "Tags: Wera" in e.vorrat_karte.fuer_item(zeile).text
    # in der Bibliothek zurück: der Designer folgt sofort
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a.rueckgaengig()
    zeile = next(e.vorrat.item(i) for i in range(e.vorrat.count()) if e.vorrat.item(i).data(ROLLE_VORRAT) == "stab")
    assert TAG_NICHT_VERWENDEN not in zeile.text()
    # „neu“ steht in der Liste des Designers
    wuerfel = next(e.vorrat.item(i) for i in range(e.vorrat.count())
                   if e.vorrat.item(i).data(ROLLE_VORRAT) == "wuerfel")
    assert wuerfel.text() == "Würfel  ·  neu"


def test_designer_graut_aus_und_warnt_beim_ablegen(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    a.schalter_groesse.setChecked(False)
    graue = {a.vorrat.item(i).data(ROLLE_VORRAT): a.vorrat.item(i).foreground().color().name()
             for i in range(a.vorrat.count()) if a.vorrat.item(i).data(ROLLE_VORRAT)}
    assert graue["klotz"] != graue["stab"]                               # ausgegraut gegenüber den anderen
    assert "Nicht mehr verwenden" in a.vorrat_karte.fuer_item(next(
        a.vorrat.item(i) for i in range(a.vorrat.count()) if a.vorrat.item(i).data(ROLLE_VORRAT) == "klotz")).text
    # Knopf: Hinweis in der Meldung, abgelegt wird trotzdem
    assert a.vorrat_waehlen("klotz")
    a.knopf_hinzufuegen.click()
    assert [p.kennung for p in a.einsatz.werkzeuge] == ["klotz"]
    assert TAG_NICHT_VERWENDEN in a.letzte_meldung and "abgelegt" in a.letzte_meldung
    # normales Werkzeug: kein Hinweis
    a.hinzufuegen("stab")
    assert TAG_NICHT_VERWENDEN not in a.letzte_meldung
    # Ziehen auf die Draufsicht
    a.vorrat_waehlen("klotz")
    daten = a.vorrat.mimeData([a.vorrat.currentItem()])
    assert bytes(daten.data(MIME_KENNUNG)).decode() == "klotz"
    ziel = a.draufsicht.mapFromScene(QPointF(10.0, -5.0))
    a.draufsicht.dropEvent(QDropEvent(QPointF(ziel), Qt.CopyAction, daten, Qt.LeftButton, Qt.NoModifier))
    QApplication.processEvents()
    assert [p.kennung for p in a.einsatz.werkzeuge] == ["klotz", "stab", "klotz"]
    assert TAG_NICHT_VERWENDEN in a.letzte_meldung


# Übernahme

def _dialog(anzahl=3, tags=None):
    werkzeuge = [(f"{i + 1}: {100 + i} × 20 mm", f"Foto {i + 1}", None) for i in range(anzahl)]
    return UebernahmeDialog(None, werkzeuge, ["Zangen"], None, tags)


def test_uebernahmedialog_tags_und_auf_alle(app):
    d = _dialog(tags=["Wera", TAG_NICHT_VERWENDEN])
    assert d.angaben()[0].tags == [] and "tags" in d.knoepfe_auf_alle
    assert d.tag_editor.feld.werte() == ["Wera", TAG_NICHT_VERWENDEN]    # Vorschläge aus der Bibliothek
    d.tag_editor.hinzufuegen("Wera")
    d.tag_editor.feld.frage_anlegen = lambda _w: True                    # neuer Tag: Ja (Block 87)
    d.tag_editor.hinzufuegen("Neuer Tag")
    d.werkzeug_waehlen(1)
    assert d.tag_editor.tags() == []                                     # je Werkzeug eigene Tags
    d.tag_editor.hinzufuegen(TAG_NICHT_VERWENDEN)
    d.werkzeug_waehlen(0)
    assert d.tag_editor.tags() == ["Wera", "Neuer Tag"] and d.tag_editor.leiste.texte() == ["Wera", "Neuer Tag"]
    assert [a.tags for a in d.angaben()] == [["Wera", "Neuer Tag"], [TAG_NICHT_VERWENDEN], []]
    d.knoepfe_auf_alle["tags"].click()
    assert [a.tags for a in d.angaben()] == [["Wera", "Neuer Tag"]] * 3
    d.werkzeug_waehlen(2)
    assert d.tag_editor.leiste.texte() == ["Wera", "Neuer Tag"]
    d.tag_editor.entfernen("Wera")                                       # nur an diesem Werkzeug
    assert [a.tags for a in d.angaben()] == [["Wera", "Neuer Tag"], ["Wera", "Neuer Tag"], ["Neuer Tag"]]


def test_uebernahme_speichert_tags_und_neu_ist_abgeleitet(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    [e] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Schieber", tags=["Wera", "wera", "Bit"])])
    assert e.tags == ["Wera", "Bit"]
    gelesen = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(e.kennung)
    assert gelesen.tags == ["Wera", "Bit"] and gelesen.chips() == [TAG_NEU, "Wera", "Bit"]   # frisch übernommen: neu
    assert TAG_NEU not in json.loads((gelesen.ordner / DATEI_WERKZEUG).read_text("utf-8")).get("tags", [])


def test_ueberschreiben_fuegt_tags_hinzu_und_macht_wieder_neu(fenster, beispielbild_kopie):
    fenster.bibliothek_dienst.sicherstellen(fenster.ablage).neu_ausblenden("stab")
    fenster.bild_laden(beispielbild_kopie)
    fenster.namensrueckfrage = lambda _name, _weitere: (UEBERSCHREIBEN, False)
    fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Stab", tags=["Neu dazu", "wera"])])
    jetzt = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("stab")
    assert jetzt.tags == ["Wera", "Neu dazu"] and jetzt.neu_ausgeblendet is False and TAG_NEU in jetzt.chips()
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.rueckgaengig()                                               # ein Schritt: alles zurück
    zurueck = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("stab")
    assert zurueck.tags == ["Wera"] and zurueck.neu_ausgeblendet is True


def test_chips_in_den_details_haben_platz(fenster):
    a = _ansicht(fenster)
    fenster.resize(1500, 900)
    fenster.show()
    a.eintrag_waehlen("klotz")
    QApplication.processEvents()
    a.tag_editor.leiste.layout().activate()
    QApplication.processEvents()
    chips = a.tag_editor.leiste.chips
    assert [c.text for c in chips] == ["Wera", TAG_NICHT_VERWENDEN]
    assert all(c.geometry().height() > 0 and c.geometry().width() > 0 for c in chips)
    assert not chips[0].geometry().intersects(chips[1].geometry())
