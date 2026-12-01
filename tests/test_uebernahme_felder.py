# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 48: Übernahme mit allen Feldern, Katalogdaten als Freitext (Lastenheft der Suite S2, S17).

Seit Block 49 sind die Felder Auswahlfelder, „Aus Katalog …“ ist entfallen (S18)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QDialog

from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import (
    OHNE_KATEGORIE,
    Bibliothek,
    Eintrag,
    Herkunft,
    Katalogdaten,
    katalog_zusammenfuehren,
)
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, UEBERSCHREIBEN, Hauptfenster, UebernahmeDialog
from werkzeugkontur.uebernahme import Uebernahmeangaben, eintrag_aus_erkennung

KATALOG = ("Hersteller;Artikelnummer;Bezeichnung;Größe\n"
           "Knipex;03 02 180;Kombizange;180 mm\n"
           "Mahr;4103400;MarCal 16 ER;150 mm\n")


def _rechteck(laenge, breite):
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def katalogdatei(tmp_path):
    pfad = tmp_path / "Katalog.csv"
    pfad.write_text(KATALOG, encoding="utf-8")
    return pfad


def _dialog(katalog=None, anzahl=3):
    werkzeuge = [(f"{i + 1}: {100 + i} × 20 mm", f"Foto {i + 1}",
                  np.full((20, 60, 4), 200, np.uint8) if i == 0 else None) for i in range(anzahl)]
    return UebernahmeDialog(None, werkzeuge, ["Zangen", "Messzeug"], katalog)


# Ohne Oberfläche

def test_katalogdaten_und_zusammenfuehren():
    assert Uebernahmeangaben("Zange").katalogdaten() is None
    assert Uebernahmeangaben("Zange", hersteller="  ", groesse=" ").katalogdaten() is None
    assert Uebernahmeangaben("Zange", hersteller=" Knipex ").katalogdaten() == Katalogdaten("Knipex")
    alt = Katalogdaten("Mahr", "4103400", "MarCal 16 ER", "150 mm")
    assert katalog_zusammenfuehren(alt, None) == alt
    assert katalog_zusammenfuehren(alt, Katalogdaten(artikelnummer="4103401")) == \
        Katalogdaten("Mahr", "4103401", "MarCal 16 ER", "150 mm")
    assert katalog_zusammenfuehren(None, Katalogdaten(hersteller="Wera")) == Katalogdaten("Wera")
    assert katalog_zusammenfuehren(None, None) is None


def test_eintrag_bekommt_hoehe_und_katalog(beispielbild_pfad):
    ergebnis = pipeline.analysieren(pipeline.vorbereiten(beispielbild_pfad), pipeline.Einstellungen())
    k = Katalogdaten("Mahr", "4103400", "MarCal 16 ER", "150 mm")
    eintrag, _bild = eintrag_aus_erkennung(ergebnis, 0, "Schieber", "Messzeug", 16.04, k)
    assert (eintrag.name, eintrag.kategorie, eintrag.hoehe_mm, eintrag.katalog) == ("Schieber", "Messzeug", 16.04, k)
    eintrag, _bild = eintrag_aus_erkennung(ergebnis, 0, hoehe_mm=0.0)
    assert eintrag.hoehe_mm is None and eintrag.katalog is None


# Dialog

def test_dialog_alle_felder_je_werkzeug(app):
    d = _dialog()
    assert not d.liste.isHidden() and d.liste.count() == 3 and not d.liste.item(0).icon().isNull()
    assert [a.name for a in d.angaben()] == ["Foto 1", "Foto 2", "Foto 3"]
    assert d.angaben()[0] == Uebernahmeangaben("Foto 1")
    d.feld_name.setText("  Kombizange ")
    d.auswahl_kategorie.setCurrentText("Zangen")
    d.feld_hoehe.setValue(18.5)
    for schluessel, wert in (("hersteller", " Knipex "), ("artikelnummer", "03 02 180"),
                             ("bezeichnung", "Kombizange"), ("groesse", "180 mm")):
        d.katalogfelder[schluessel].setText(wert)
    assert "Kombizange" in d.liste.item(0).text()
    d.werkzeug_waehlen(1)                                         # Formular zeigt das zweite Werkzeug
    assert d.feld_name.text() == "Foto 2" and d.feld_hoehe.text() == "leer"
    assert d.katalogfelder["hersteller"].text() == "" and d.auswahl_kategorie.currentText() == OHNE_KATEGORIE
    d.werkzeug_waehlen(0)
    assert d.feld_name.text() == "  Kombizange " and d.feld_hoehe.value() == 18.5
    erstes, zweites, _ = d.angaben()
    assert erstes == Uebernahmeangaben("Kombizange", "Zangen", 18.5, "Knipex", "03 02 180", "Kombizange", "180 mm")
    assert erstes.katalogdaten() == Katalogdaten("Knipex", "03 02 180", "Kombizange", "180 mm")
    assert zweites == Uebernahmeangaben("Foto 2") and zweites.katalogdaten() is None


def test_dialog_name_pflicht(app):
    d = _dialog()
    d.werkzeug_waehlen(2)
    d.feld_name.setText("   ")
    d.werkzeug_waehlen(0)
    d.accept()
    assert d.result() != QDialog.Accepted
    assert d.liste.currentRow() == 2 and not d.label_hinweis.isHidden()
    d.feld_name.setText("Säge")
    assert d.label_hinweis.isHidden()
    d.accept()
    assert d.result() == QDialog.Accepted and d.angaben()[2].name == "Säge"


def test_dialog_auf_alle(app):
    d = _dialog()
    d.werkzeug_waehlen(1)
    d.auswahl_kategorie.setCurrentText("Messzeug")
    d.feld_hoehe.setValue(12.0)
    d.katalogfelder["hersteller"].setText("Gedore")
    d.katalogfelder["artikelnummer"].setText("7 10")
    for schluessel in ("kategorie", "hoehe_mm", "hersteller"):
        d.knoepfe_auf_alle[schluessel].click()
    angaben = d.angaben()
    assert [(a.kategorie, a.hoehe_mm, a.hersteller) for a in angaben] == [("Messzeug", 12.0, "Gedore")] * 3
    assert [a.artikelnummer for a in angaben] == ["", "7 10", ""]         # nur die drei Felder mit Knopf
    assert [a.name for a in angaben] == ["Foto 1", "Foto 2", "Foto 3"]
    d.werkzeug_waehlen(2)
    assert d.katalogfelder["hersteller"].text() == "Gedore" and d.feld_hoehe.value() == 12.0


def test_dialog_ein_werkzeug_ohne_liste(app):
    d = _dialog(anzahl=1)
    assert d.liste.isHidden() and all(k.isHidden() for k in d.knoepfe_auf_alle.values())
    assert d.label_werkzeug.text() == "WERKZEUG 1: 100 × 20 mm" and d.bildfeld.pixmap() is not None


# Im Hauptfenster

@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Messschieber Mahr", _rechteck(100, 20), "Messzeug", hoehe_mm=16.0, kennung="mahr0001",
                          katalog=Katalogdaten("Mahr", "4103400", "MarCal 16 ER", "150 mm"),
                          herkunft=Herkunft(bild="C:/alt/Foto.jpeg", datum="2026-01-01T10:00:00")),
                  np.full((20, 100, 3), 50, np.uint8))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    yield f
    f.close()


def test_dialog_aus_der_erfassung_mit_katalog_vom_start(app, tmp_path, katalogdatei, beispielbild_kopie, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    einst = tmp_path / "einstellungen.json"
    f = Hauptfenster(einstellungsdatei=einst)
    f.bibliothek_ansicht.katalog_laden(katalogdatei)
    f.close()
    f = Hauptfenster(einstellungsdatei=einst)                     # Kataloge ohne Umweg über die Bibliothek
    f.hauptordner_setzen(tmp_path)
    assert f.bibliothek_ansicht.kataloge.pfade == [katalogdatei]
    f.bild_laden(beispielbild_kopie)
    gesehen = []

    def exec_(dialog):
        gesehen.append((not hasattr(dialog, "knopf_katalog"), dialog.bilder[0] is not None, dialog.liste.isHidden()))
        nummer = dialog.katalogfelder["artikelnummer"]                # ohne Hersteller: alle Nummern
        nummer.waehlen(nummer.anzeigen().index("4103400 — Mahr"))     # Katalog vom Start, Wahl setzt Hersteller
        dialog.feld_hoehe.setValue(16.0)
        dialog.auswahl_kategorie.setCurrentText("Messzeug")
        dialog.accept()
        return dialog.result()
    monkeypatch.setattr(UebernahmeDialog, "exec", exec_)
    f.in_bibliothek_dialog()
    assert gesehen == [(True, True, True)]
    [e] = Bibliothek.oeffnen(f.bibliotheksordner).eintraege.values()
    assert (e.name, e.kategorie, e.hoehe_mm) == ("MarCal 16 ER 150 mm", "Messzeug", 16.0)
    assert e.katalog == Katalogdaten("Mahr", "4103400", "MarCal 16 ER", "150 mm")
    f.close()


def _tippen(feld, text):
    feld.combo.lineEdit().setText(text)
    feld.combo.lineEdit().editingFinished.emit()


def test_dialog_listenwerte_ja_und_nein_ohne_bibliothek(app):
    """Block 87 ohne Bibliothek: Werte bleiben nur im Dialog; Artikelnummern je Hersteller, Tag, Größe frei."""
    d = _dialog()
    f = d.katalogfelder
    assert all(f[s].nur_liste for s in ("hersteller", "artikelnummer", "bezeichnung")) and not f["groesse"].nur_liste
    assert d.auswahl_kategorie.nur_liste and d.tag_editor.nur_liste
    fragen = []
    for feld in (*f.values(), d.auswahl_kategorie, d.tag_editor.feld):
        feld.frage_anlegen = lambda w, fr=fragen: fr.append(w) or False
    _tippen(f["hersteller"], "Hazet")                                         # Nein: Feld fällt zurück
    assert fragen == ["Hazet"] and f["hersteller"].text() == "" and d.angaben()[0].hersteller == ""
    f["hersteller"].frage_anlegen = lambda w: fragen.append(w) or True
    _tippen(f["hersteller"], "Hazet")                                         # Ja
    assert f["hersteller"].text() == "Hazet" and d.angaben()[0].hersteller == "Hazet"
    assert "Hazet" in f["hersteller"].werte()
    f["artikelnummer"].frage_anlegen = lambda w: fragen.append(w) or True
    _tippen(f["artikelnummer"], "163-1")                                      # gehört zu Hazet
    assert d.angaben()[0].artikelnummer == "163-1" and f["artikelnummer"].werte() == ["163-1"]
    f["hersteller"].setText("")
    assert "163-1" in f["artikelnummer"].werte()                              # ohne Hersteller alle
    f["hersteller"].setText("Hazet")
    assert f["artikelnummer"].werte() == ["163-1"]
    f["hersteller"].setText("Mahr")                                           # anderer Hersteller: Nummer nicht dabei
    assert "163-1" not in f["artikelnummer"].werte()
    f["hersteller"].setText("")
    f["artikelnummer"].setText("")
    _tippen(f["artikelnummer"], "777")                                        # ohne Hersteller nicht möglich
    assert not d.label_hinweis.isHidden() and f["artikelnummer"].text() == ""
    f["groesse"].setText("freie Größe")                                       # Größe bleibt frei, ohne Frage
    assert d.angaben()[0].groesse == "freie Größe" and "freie Größe" not in fragen
    d.tag_editor.feld.frage_anlegen = lambda w: fragen.append(w) or True
    d.tag_editor.hinzufuegen("Neu Tag")
    assert fragen[-1] == "Neu Tag" and d.angaben()[0].tags == ["Neu Tag"]


def test_dialog_mit_bibliothek_legt_sofort_in_listen_json_an(fenster, beispielbild_kopie):
    """Block 87: Der Dialog legt über die Bibliotheksansicht an; Abbrechen der Übernahme lässt die Werte stehen."""
    fenster.bild_laden(beispielbild_kopie)
    gesehen = []

    def exec_(dialog):
        for feld in (*dialog.katalogfelder.values(), dialog.auswahl_kategorie, dialog.tag_editor.feld):
            feld.frage_anlegen = lambda _w: True
        assert "Mahr" in dialog.katalogfelder["hersteller"].werte()           # aus Werkzeugen und Katalog
        _tippen(dialog.auswahl_kategorie, "Prüfmittel")
        _tippen(dialog.katalogfelder["hersteller"], "Hazet")
        _tippen(dialog.katalogfelder["artikelnummer"], "163-1")
        _tippen(dialog.katalogfelder["bezeichnung"], "Seitenschneider")
        dialog.tag_editor.hinzufuegen("Lieblings")
        gesehen.append(dialog.angaben()[0])
        return QDialog.Rejected                                               # Übernahme abgebrochen
    import werkzeugkontur.gui as gui
    original = gui.UebernahmeDialog.exec
    gui.UebernahmeDialog.exec = exec_
    try:
        fenster.in_bibliothek_dialog()
    finally:
        gui.UebernahmeDialog.exec = original
    a = gesehen[0]
    assert (a.kategorie, a.hersteller, a.artikelnummer, a.bezeichnung, a.tags) == \
        ("Prüfmittel", "Hazet", "163-1", "Seitenschneider", ["Lieblings"])
    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    assert "Prüfmittel" in bib.kategorien and "Hazet" in bib.listen["hersteller"]
    assert bib.artikelnummern_gespeichert("Hazet") == [("Hazet", "163-1")]
    assert "Seitenschneider" in bib.listen["bezeichnung"] and "Lieblings" in bib.listen["tag"]
    assert not any(e.name == "Foto" for e in bib.eintraege.values())          # nichts übernommen


def _rueckfrage(fenster):
    fenster.namensrueckfrage = lambda _name, _weitere: (UEBERSCHREIBEN, False)


def test_ueberschreiben_leere_felder_behalten_alte_werte(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    _rueckfrage(fenster)
    [e] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", artikelnummer="4103401")])
    assert e.kennung == "mahr0001"
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("mahr0001")
    assert (e.name, e.kategorie, e.hoehe_mm) == ("Messschieber Mahr", "Messzeug", 16.0)
    assert e.katalog == Katalogdaten("Mahr", "4103401", "MarCal 16 ER", "150 mm")
    assert e.masse[0] > 200                                       # Kontur ersetzt


def test_ueberschreiben_ausgefuellte_felder_gewinnen_ein_schritt(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    _rueckfrage(fenster)
    fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Sonstiges", 20.0, "Mitutoyo",
                                                              "500-181", "Digimatic", "150 mm")])
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("mahr0001")
    assert (e.name, e.kategorie, e.hoehe_mm) == ("Messschieber Mahr", "Sonstiges", 20.0)
    assert e.katalog == Katalogdaten("Mitutoyo", "500-181", "Digimatic", "150 mm")
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.rueckgaengig()                                        # ein Schritt: alles zurück
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("mahr0001")
    assert (e.kategorie, e.hoehe_mm, e.masse[0]) == ("Messzeug", 16.0, pytest.approx(100.0))
    assert e.katalog == Katalogdaten("Mahr", "4103400", "MarCal 16 ER", "150 mm")


def test_bibliothek_katalogfelder_als_freitext(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.eintrag_waehlen("mahr0001")
    assert [a.katalogfelder[s].text() for s in ("hersteller", "artikelnummer", "bezeichnung", "groesse")] == \
        ["Mahr", "4103400", "MarCal 16 ER", "150 mm"]
    assert all(f.isEnabled() for f in a.katalogfelder.values())

    def eintrag():
        return Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("mahr0001")

    a.feld_artikelnummer.setText(" 4103401 ")
    a.feld_artikelnummer.editingFinished.emit()
    assert eintrag().katalog.artikelnummer == "4103400"            # Entwurf, erst Speichern schreibt (Block 108)
    assert a.details_speichern()
    assert eintrag().katalog == Katalogdaten("Mahr", "4103401", "MarCal 16 ER", "150 mm")
    a.feld_artikelnummer.editingFinished.emit()                   # nichts geändert: kein Schritt
    assert not a.details_speichern()
    for feld in a.katalogfelder.values():
        feld.setText("")
    a.feld_groesse.editingFinished.emit()
    assert a.details_speichern()
    e = eintrag()
    assert e.katalog is None and e.name == "Messschieber Mahr"
    assert a.feld_hersteller.placeholderText() == "nicht verknüpft"
    fenster.rueckgaengig()
    assert eintrag().katalog.artikelnummer == "4103401" and a.feld_hersteller.text() == "Mahr"
    fenster.rueckgaengig()
    assert eintrag().katalog.artikelnummer == "4103400"
    fenster.wiederholen()
    assert eintrag().katalog.artikelnummer == "4103401"

    a.eintrag_waehlen(None)                                       # ohne Auswahl leer und gesperrt
    assert a.feld_hersteller.text() == "" and not a.feld_hersteller.isEnabled()
