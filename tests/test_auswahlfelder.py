# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 49: Auswahlfelder mit Hinweis „neu“, Ausfüllen aus dem Katalog, CSV speichern (Lastenheft der Suite S17 bis S19)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QFileDialog

from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import OHNE_KATEGORIE, Bibliothek, Eintrag, Herkunft, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, UEBERSCHREIBEN, Hauptfenster, UebernahmeDialog
from werkzeugkontur.gui_auswahl import Auswahlfeld
from werkzeugkontur.katalog import Kataloge, katalog_laden
from werkzeugkontur.katalogliste import Katalogliste
from werkzeugkontur.uebernahme import Uebernahmeangaben

CSV = ("Hersteller;Artikelnummer;Bezeichnung;Größe\n"
       "Knipex;03 02 180;Kombizange;180 mm\n"
       "Knipex;87 01 250;Cobra;250 mm\n"
       "Mahr;4103400;MarCal 16 ER;150 mm\n")


def _rechteck(laenge, breite):
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def katalogdatei(tmp_path):
    pfad = tmp_path / "Hersteller.csv"
    pfad.write_text(CSV, encoding="utf-8")
    return pfad


@pytest.fixture
def katalog(katalogdatei):
    kataloge = Kataloge()
    kataloge.laden(katalogdatei)
    eigene = [Eintrag("Rohrzange", _rechteck(300, 60), kennung="rohr0001",
                      katalog=Katalogdaten("Rothenberger", "7.0110", "Rohrzange Super", "1 Zoll"))]
    return Katalogliste.ableiten(eigene, kataloge)


def _dialog(katalog, anzahl=2):
    werkzeuge = [(f"{i + 1}: 100 × 20 mm", f"Foto {i + 1}", None) for i in range(anzahl)]
    return UebernahmeDialog(None, werkzeuge, ["Zangen", "Messzeug"], katalog)


# Das Auswahlfeld

def test_auswahlfeld_hinweis_neu_und_vorschlaege(app):
    f = Auswahlfeld()
    geaendert = []
    f.textChanged.connect(geaendert.append)
    f.werte_setzen(["Knipex", "Wera", "Gedore"])
    assert f.text() == "" and f.label_neu.isHidden() and not f.ist_neu()
    f.setText("Hazet")
    assert f.ist_neu() and not f.label_neu.isHidden() and geaendert[-1] == "Hazet"
    f.setText(" knipex ")                                          # ohne Groß-/Kleinschreibung bekannt
    assert not f.ist_neu() and f.label_neu.isHidden()
    f.setText("Hazet")
    f.werte_setzen(["Hazet"])                                     # neue Liste: Text bleibt, Hinweis folgt
    assert f.text() == "Hazet" and f.label_neu.isHidden()
    f.werte_setzen(["Knipex", "Wera", "Gedore"])
    vorschlaege = f.combo.completer()
    vorschlaege.setCompletionPrefix("R")                           # Teiltreffer ohne Groß-/Kleinschreibung
    treffer = [vorschlaege.completionModel().index(i, 0).data() for i in range(vorschlaege.completionCount())]
    assert treffer == ["Wera", "Gedore"]
    f.setPlaceholderText("nicht verknüpft")
    assert f.placeholderText() == "nicht verknüpft"


def test_auswahlfeld_anzeige_und_wert(app):
    f = Auswahlfeld()
    gewaehlt, fertig = [], []
    f.gewaehlt.connect(gewaehlt.append)
    f.editingFinished.connect(lambda: fertig.append(True))
    f.werte_setzen([("03 02 180", "03 02 180 — Knipex", "Knipex"), ("7 10", "7 10 — Gedore", "Gedore")])
    f.waehlen(1)
    assert f.text() == "7 10" and gewaehlt == ["Gedore"] and fertig and not f.ist_neu()
    f.combo.setEditText("03 02 180 — Knipex")                     # so setzen Liste und Vorschläge den Text
    assert f.text() == "03 02 180" and gewaehlt == ["Gedore"]       # gemeldet wird die Wahl nur über activated


# Übernahme-Dialog

def test_dialog_artikelnummer_nach_hersteller_und_ausfuellen(app, katalog):
    d = _dialog(katalog)
    assert not hasattr(d, "knopf_katalog")                         # „Aus Katalog …“ entfällt
    hersteller, nummer = d.katalogfelder["hersteller"], d.katalogfelder["artikelnummer"]
    assert hersteller.werte() == ["Knipex", "Mahr", "Rothenberger"]
    assert nummer.anzeigen() == ["03 02 180 — Knipex", "87 01 250 — Knipex", "4103400 — Mahr",
                                 "7.0110 — Rothenberger"]
    hersteller.setText("knipex")
    assert nummer.anzeigen() == ["03 02 180", "87 01 250"] and d.angaben()[0].hersteller == "knipex"
    nummer.waehlen(1)
    a = d.angaben()[0]
    assert (a.artikelnummer, a.bezeichnung, a.groesse, a.name) == ("87 01 250", "Cobra", "250 mm", "Cobra 250 mm")
    assert d.katalogfelder["bezeichnung"].text() == "Cobra" and d.feld_name.text() == "Cobra 250 mm"
    assert "Cobra 250 mm" in d.liste.item(0).text()
    nummer.waehlen(0)                                              # andere Nummer: Name folgt weiter
    assert d.feld_name.text() == "Kombizange 180 mm" and d.katalogfelder["groesse"].text() == "180 mm"
    d.feld_name.setText("Meine Zange")                             # eigener Name bleibt
    nummer.waehlen(1)
    assert d.feld_name.text() == "Meine Zange" and d.angaben()[0].bezeichnung == "Cobra"


def test_dialog_ohne_hersteller_wahl_setzt_hersteller(app, katalog):
    d = _dialog(katalog)
    d.werkzeug_waehlen(1)
    nummer = d.katalogfelder["artikelnummer"]
    nummer.waehlen(nummer.anzeigen().index("7.0110 — Rothenberger"))    # Eintrag aus einem eigenen Werkzeug
    a = d.angaben()[1]
    assert (a.hersteller, a.artikelnummer, a.bezeichnung, a.groesse) == \
        ("Rothenberger", "7.0110", "Rohrzange Super", "1 Zoll")
    assert nummer.text() == "7.0110" and d.katalogfelder["hersteller"].text() == "Rothenberger"
    assert nummer.anzeigen() == ["7.0110"] and a.name == "Rohrzange Super 1 Zoll"
    assert d.angaben()[0] == Uebernahmeangaben("Foto 1")


def test_dialog_hinweis_neu_an_den_feldern(app, katalog):
    d = _dialog(katalog)
    felder = d.katalogfelder
    felder["hersteller"].setText("Hazet")
    felder["artikelnummer"].setText("163-1")
    felder["bezeichnung"].setText("Kombizange")
    assert not felder["hersteller"].ist_neu() and felder["groesse"].ist_neu() is False   # „neu“ nur bei freier Größe
    felder["groesse"].setText("99 mm")
    assert felder["groesse"].ist_neu() and felder["hersteller"].label_neu.isHidden()
    felder["groesse"].setText("")
    assert d.angaben()[0].katalogdaten() == Katalogdaten("Hazet", "163-1", "Kombizange", "")
    d.werkzeug_waehlen(1)
    assert felder["hersteller"].label_neu.isHidden() and felder["hersteller"].text() == ""


def test_dialog_neue_kategorie(app, katalog):
    d = _dialog(katalog)
    assert not d.auswahl_kategorie.ist_neu() and d.auswahl_kategorie.text() == OHNE_KATEGORIE
    fragen = []
    d.auswahl_kategorie.frage_anlegen = lambda w: fragen.append(w) or True
    tippe(d.auswahl_kategorie, "Werkstatt ")                       # unbekannt: Rückfrage, Ja
    assert fragen == ["Werkstatt"] and not d.auswahl_kategorie.ist_neu()
    assert "Werkstatt" in d.auswahl_kategorie.werte()
    d.knoepfe_auf_alle["kategorie"].click()
    d.werkzeug_waehlen(1)
    d.auswahl_kategorie.setText("zangen")                          # bekannt in anderer Schreibweise
    assert [a.kategorie for a in d.angaben()] == ["Werkstatt", "Zangen"]
    assert "Werkstatt" in d.kategorien                                 # schon angelegt, nicht erst beim Übernehmen
    d.auswahl_kategorie.setText("")
    assert d.angaben()[1].kategorie == OHNE_KATEGORIE


# Im Hauptfenster

@pytest.fixture
def fenster(app, tmp_path, katalogdatei, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    foto = str(tmp_path / "IMG_2041.jpeg")
    bib.speichern(Eintrag("IMG_2041 1", _rechteck(180, 60), "Zangen", kennung="vorschl1",
                          herkunft=Herkunft(bild=foto)), np.full((20, 60, 3), 50, np.uint8))
    bib.speichern(Eintrag("Messschieber Mahr", _rechteck(100, 20), "Messzeug", kennung="mahr0001",
                          katalog=Katalogdaten("Mahr", "4103400", "MarCal 16 ER", "150 mm"),
                          herkunft=Herkunft(bild=foto)), np.full((20, 100, 3), 50, np.uint8))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.bibliothek_ansicht.katalog_laden(katalogdatei)
    yield f
    f.close()


def _eintrag(fenster, kennung):
    return Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(kennung)


def test_uebernehmen_legt_neue_kategorie_an(fenster, beispielbild_kopie, monkeypatch):
    fenster.bild_laden(beispielbild_kopie)
    gesehen = []

    def exec_(dialog):
        gesehen.append(dialog.katalog.finden("Mahr", "4103400").bezeichnung)   # Werkzeuge und Herstellerliste
        dialog.auswahl_kategorie.setText("Werkstatt")
        dialog.feld_name.setText("Neues Werkzeug")
        dialog.accept()
        return dialog.result()
    monkeypatch.setattr(UebernahmeDialog, "exec", exec_)
    fenster.in_bibliothek_dialog()
    assert gesehen == ["MarCal 16 ER"]
    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    assert bib.kategorien[-1] == "Werkstatt" and bib.mit_namen("Neues Werkzeug").kategorie == "Werkstatt"
    assert "Neue Kategorie: Werkstatt" in fenster.statusBar().currentMessage()


def test_ueberschreiben_mit_neuer_kategorie(fenster, beispielbild_kopie):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)                    # Ansicht geladen, kennt „Lehren“ noch nicht
    fenster.bereich_setzen(0)
    fenster.bild_laden(beispielbild_kopie)
    fenster.namensrueckfrage = lambda _name, _weitere: (UEBERSCHREIBEN, False)
    [e] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Lehren")])
    assert e.kennung == "mahr0001" and _eintrag(fenster, "mahr0001").kategorie == "Lehren"
    assert "Lehren" in Bibliothek.oeffnen(fenster.bibliotheksordner).kategorien


def test_bibliothek_auswahlfelder_ausfuellen_und_rueckgaengig(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.eintrag_waehlen("vorschl1")
    assert a.feld_hersteller.werte() == ["Knipex", "Mahr"]
    assert a.feld_artikelnummer.anzeigen() == ["03 02 180 — Knipex", "87 01 250 — Knipex", "4103400 — Mahr"]
    schritte = len(a.verlauf._zurueck)
    a.feld_artikelnummer.waehlen(1)                                # setzt Hersteller, füllt und benennt um
    assert a.feld_name.text() == "Cobra 250 mm" and _eintrag(fenster, "vorschl1").katalog is None   # Entwurf
    assert a.details_speichern()
    e = _eintrag(fenster, "vorschl1")
    assert e.katalog == Katalogdaten("Knipex", "87 01 250", "Cobra", "250 mm") and e.name == "Cobra 250 mm"
    assert len(a.verlauf._zurueck) == schritte + 1                 # ein Schritt
    assert a.feld_artikelnummer.anzeigen() == ["03 02 180", "87 01 250"] and a.feld_groesse.text() == "250 mm"
    a.feld_artikelnummer.waehlen(0)                                # Name ist kein Vorschlag mehr: er bleibt
    assert a.details_speichern()
    e = _eintrag(fenster, "vorschl1")
    assert e.katalog.artikelnummer == "03 02 180" and e.name == "Cobra 250 mm"
    assert a.listenwert_anlegen("bezeichnung", "Kombizange isoliert")   # neue Werte entstehen im Listen-Dialog (S83)
    a.feld_bezeichnung.waehlen(a.feld_bezeichnung.werte().index("Kombizange isoliert"))
    assert a.details_speichern()
    assert _eintrag(fenster, "vorschl1").katalog.bezeichnung == "Kombizange isoliert"
    a.feld_groesse.setText("250 mm lang")                           # Größe bleibt frei, Hinweis „neu“
    assert a.feld_groesse.ist_neu()
    a.feld_groesse.editingFinished.emit()
    assert a.details_speichern()
    assert _eintrag(fenster, "vorschl1").katalog.groesse == "250 mm lang" and not a.feld_groesse.ist_neu()
    for _ in range(4):                                              # Größe, Bezeichnung wählen, Bezeichnung anlegen, Nummer
        fenster.rueckgaengig()
    assert _eintrag(fenster, "vorschl1").katalog.artikelnummer == "87 01 250"
    assert "Kombizange isoliert" not in a.feld_bezeichnung.werte()
    fenster.rueckgaengig()
    e = _eintrag(fenster, "vorschl1")
    assert e.katalog is None and e.name == "IMG_2041 1" and a.feld_hersteller.text() == ""
    fenster.wiederholen()
    assert _eintrag(fenster, "vorschl1").name == "Cobra 250 mm"


def test_bibliothek_kategorie_nur_wahl_ein_schritt(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.eintrag_waehlen("mahr0001")
    assert a.auswahl_kategorie.text() == "Messzeug" and a.auswahl_kategorie.anlegen is not None
    schritte = len(a.verlauf._zurueck)
    a.auswahl_kategorie.waehlen(a.auswahl_kategorie.werte().index("Zangen"))
    assert a.details_speichern()
    assert _eintrag(fenster, "mahr0001").kategorie == "Zangen"
    assert len(a.verlauf._zurueck) == schritte + 1 and not a.auswahl_kategorie.ist_neu()
    fenster.rueckgaengig()
    assert _eintrag(fenster, "mahr0001").kategorie == "Messzeug"
    fenster.wiederholen()
    assert _eintrag(fenster, "mahr0001").kategorie == "Zangen"
    # eine neue Kategorie im Feld: Nein lässt alles, Ja legt sie an (ein Schritt) und setzt sie nicht
    fragen = []
    a.auswahl_kategorie.frage_anlegen = lambda w: fragen.append(w) or False
    tippe(a.auswahl_kategorie, "Prüfmittel")
    assert fragen == ["Prüfmittel"] and "Prüfmittel" not in a.bib.kategorien
    assert a.auswahl_kategorie.text() == "Zangen" and _eintrag(fenster, "mahr0001").kategorie == "Zangen"
    a.auswahl_kategorie.frage_anlegen = lambda w: True
    schritte = len(a.verlauf._zurueck)
    tippe(a.auswahl_kategorie, "Prüfmittel")
    assert a.details_speichern()
    assert "Prüfmittel" in a.bib.kategorien and _eintrag(fenster, "mahr0001").kategorie == "Prüfmittel"
    assert len(a.verlauf._zurueck) == schritte + 2
    a.kategorie_setzen("mahr0001", "Zangen")
    assert a.kategorie_anlegen("Lehren")
    assert "Lehren" in a.auswahl_kategorie.werte() and _eintrag(fenster, "mahr0001").kategorie == "Zangen"


def tippe(feld, text):
    """Text in die Eingabezeile des Felds schreiben und mit Enter bestätigen."""
    feld.combo.lineEdit().setText(text)
    feld.combo.lineEdit().editingFinished.emit()


def test_auswahlfeld_anlegen_ja_und_nein():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    angelegt, fragen = [], []
    f = Auswahlfeld(nur_liste=True, leer_erlaubt=True, anlegen=lambda w: angelegt.append(w) or True,
                    art="hersteller")
    f.werte_setzen(["Knipex", "Wera"])
    gemeldet, fertig = [], []
    f.textChanged.connect(gemeldet.append)
    f.editingFinished.connect(lambda: fertig.append(f.text()))
    f.setText("Wera")
    gemeldet.clear()
    f.frage_anlegen = lambda w: fragen.append(w) or False
    f.combo.lineEdit().setText("Hazet")
    assert f.text() == "Wera" and gemeldet == []                      # getippt, aber noch nicht bestätigt
    f.combo.lineEdit().editingFinished.emit()                         # Nein: zurück auf den vorigen Wert
    assert fragen == ["Hazet"] and angelegt == [] and f.text() == "Wera" and f.combo.currentText() == "Wera"
    assert gemeldet == [] and fertig == []
    tippe(f, "knipex")                                                # bekannt (andere Schreibweise): keine Frage
    assert fragen == ["Hazet"] and f.text() == "Knipex" and gemeldet == ["Knipex"] and fertig == ["Knipex"]
    f.frage_anlegen = lambda w: fragen.append(w) or True
    tippe(f, "  Hazet  ")                                             # Ja: Callback, Wert bleibt
    assert angelegt == ["Hazet"] and f.text() == "Hazet" and fertig[-1] == "Hazet" and gemeldet[-1] == "Hazet"
    f.werte_setzen(["Hazet", "Knipex", "Wera"])
    assert f.text() == "Hazet" and f.combo.currentText() == "Hazet"
    tippe(f, "")                                                      # leer: mit leer_erlaubt wird das Feld leer
    assert f.text() == "" and fertig[-1] == "" and len(fragen) == 3 - 1
    f.anlegen = lambda w: False                                       # Callback scheitert: zurück
    tippe(f, "Neu")
    assert f.text() == "" and f.combo.currentText() == ""
    g = Auswahlfeld(nur_liste=True, anlegen=lambda w: True)           # ohne leer_erlaubt: leer fällt zurück
    g.werte_setzen(["A"])
    g.setText("A")
    tippe(g, "")
    assert g.text() == "A" and g.combo.currentText() == "A"
    h = Auswahlfeld(nur_liste=True)                                   # ohne Callback wie heute
    assert not h.combo.isEditable()


def test_auswahlfeld_nur_liste():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    f = Auswahlfeld(nur_liste=True, leer_erlaubt=True)
    gemeldet, fertig = [], []
    f.textChanged.connect(gemeldet.append)
    f.editingFinished.connect(lambda: fertig.append(f.text()))
    f.werte_setzen(["Alpha", "Beta", ("42", "42 — Firma", "Firma")])
    assert not f.combo.isEditable() and f.werte() == ["Alpha", "Beta", "42"] and f.anzeigen()[2] == "42 — Firma"
    f.setText("Beta")                                            # programmatisch: kein editingFinished, aber textChanged
    assert f.combo.currentText() == "Beta" and fertig == [] and gemeldet == ["Beta"] and not f.ist_neu()
    f.setText("Gamma")                                            # unbekannter Wert wird trotzdem gezeigt
    assert f.combo.currentText() == "Gamma" and f.text() == "Gamma" and not f.ist_neu() and not f.label_neu.isVisible()
    assert f.werte() == ["Alpha", "Beta", "42"]
    f.werte_setzen(["Alpha", "Beta"])                             # Liste neu: der Wert bleibt sichtbar
    assert f.combo.currentText() == "Gamma"
    f.waehlen(0)
    assert f.text() == "Alpha" and fertig == ["Alpha"]
    f.waehlen(-1)                                                 # leerer Eintrag leert
    assert f.text() == "" and fertig[-1] == ""
    f.setText("Alpha")
    f.setText("")
    assert f.combo.currentIndex() == -1


def test_katalogfenster_als_csv_speichern(fenster, tmp_path, monkeypatch):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.knopf_katalog.click()
    d = a.katalog_dialog
    ziel = tmp_path / "Eigene Werkzeuge.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a, **_k: (str(ziel), ""))
    d.knopf_speichern.click()
    katalog = katalog_laden(ziel)
    assert katalog.meldungen == []                                 # nur eigene Werkzeuge, nicht die Herstellerliste
    assert [(e.hersteller, e.artikelnummer, e.bezeichnung) for e in katalog.eintraege] == \
        [("Mahr", "4103400", "MarCal 16 ER")]
    assert "1 Zeile" in a.letzte_meldung
    assert d.laden(ziel) and len(a.kataloge.kataloge) == 2         # wieder ladbar
