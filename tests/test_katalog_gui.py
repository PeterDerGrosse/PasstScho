# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 34: Werkzeugkatalog in der Bibliothek (Lastenheft der Suite S17, S17a, Abnahme B8)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog

from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Herkunft
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, Hauptfenster

# So speichert Excel „CSV (Trennzeichen-getrennt)“: Windows-1252, CRLF, Semikolon am Zeilenende
EXCEL_CP1252 = ("Hersteller;Artikelnummer;Bezeichnung;Größe;\r\n"
                "Knipex;03 02 180;Kombizange;180 mm;\r\n"
                "Knipex;87 01 250;Cobra Wasserpumpenzange;250 mm;\r\n"
                "Gedore;7 10;Maulschlüssel;10 × 13;\r\n"
                ";;;\r\n"
                "Wera;;Kraftform Schraubendreher;PH2;\r\n"
                "Knipex;03 02 180;Kombizange doppelt;180 mm;\r\n")
EXCEL_UTF8 = "﻿Hersteller;Artikelnummer;Bezeichnung;Größe\r\nWera;05006450001;Kraftform 334;PH2\r\n"


def _rechteck(laenge, breite):
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def kataloge(tmp_path):
    a = tmp_path / "Knipex Gedore.csv"
    a.write_bytes(EXCEL_CP1252.encode("cp1252"))
    b = tmp_path / "Wera.csv"
    b.write_bytes(EXCEL_UTF8.encode("utf-8"))
    return a, b


@pytest.fixture
def fenster(app, tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    foto = str(tmp_path / "IMG_2041.jpeg")
    bib.speichern(Eintrag("IMG_2041 1", _rechteck(180, 60), kennung="vorschl1", herkunft=Herkunft(bild=foto)))
    bib.speichern(Eintrag("Meine Zange", _rechteck(250, 50), kennung="eigen001", herkunft=Herkunft(bild=foto)))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.bereich_setzen(BEREICH_BIBLIOTHEK)
    yield f
    f.close()


def _dialog(fenster):
    a = fenster.bibliothek_ansicht
    a.knopf_katalog.click()
    return a, a.katalog_dialog


def _artikel(dialog):
    return [dialog.tabelle.item(z, 1).text() for z in range(dialog.tabelle.rowCount())]


def test_excel_kataloge_laden_und_filtern(fenster, kataloge, monkeypatch):
    a, d = _dialog(fenster)
    assert d.isVisible() and not d.isModal() and d.tabelle.rowCount() == 0
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_a, **_k: (str(kataloge[0]), ""))
    d.knopf_laden.click()
    assert d.liste_kataloge.count() == 1 and "3 Einträge" in d.liste_kataloge.item(0).text()
    # Zeilenfehler und Dublette sichtbar (B8), Umlaute aus Windows-1252 richtig
    assert "Zeile 6: Artikelnummer fehlt" in d.label_meldungen.text()
    assert "Zeile 7" in d.label_meldungen.text() and "doppelt" in d.label_meldungen.text()
    assert "Maulschlüssel" in [d.tabelle.item(z, 2).text() for z in range(d.tabelle.rowCount())]
    assert "Zeilen übersprungen" in fenster.statusBar().currentMessage()
    d.laden(kataloge[1])
    assert d.tabelle.rowCount() == 4
    assert [d.auswahl_hersteller.itemText(i) for i in range(d.auswahl_hersteller.count())] == \
        ["Alle Hersteller", "Gedore", "Knipex", "Wera"]
    d.auswahl_hersteller.setCurrentIndex(d.auswahl_hersteller.findData("Knipex"))
    assert sorted(_artikel(d)) == ["03 02 180", "87 01 250"]
    d.feld_suche.setText("cobra 250")
    assert _artikel(d) == ["87 01 250"] and d.tabelle.item(0, 4).text() == "Knipex Gedore"
    d.feld_suche.setText("")
    d.auswahl_hersteller.setCurrentIndex(0)
    d.liste_kataloge.setCurrentRow(1)
    d.knopf_entfernen.click()
    assert d.liste_kataloge.count() == 1 and fenster.extra["kataloge"] == [str(kataloge[0])]


def test_kaputter_katalog_wird_gemeldet(fenster, tmp_path):
    a, d = _dialog(fenster)
    falsch = tmp_path / "falsch.csv"
    falsch.write_text("Name;Preis\nZange;3\n", encoding="utf-8")
    assert not d.laden(falsch)
    assert "Kopfzeile" in d.label_meldungen.text() and d.liste_kataloge.count() == 0


def test_verknuepfen_name_folgt_nur_beim_vorschlag(fenster, kataloge):
    a, d = _dialog(fenster)
    d.laden(kataloge[0])
    assert not d.knopf_verknuepfen.isEnabled()                    # weder Werkzeug noch Zeile gewählt
    a.eintrag_waehlen("vorschl1")
    assert a.ist_namensvorschlag(a.gewaehlt())
    assert d.zeile_waehlen("03 02 180") and d.knopf_verknuepfen.isEnabled()
    d.knopf_verknuepfen.click()
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("vorschl1")
    assert e.name == "Kombizange 180 mm" and e.katalog.artikelnummer == "03 02 180"
    assert e.katalog.hersteller == "Knipex" and e.katalog.groesse == "180 mm"
    assert a.feld_hersteller.text() == "Knipex" and a.feld_artikelnummer.text() == "03 02 180" and "verknüpft mit Knipex" in d.label_ziel.text()

    a.eintrag_waehlen("eigen001")                                 # eigener Name bleibt
    assert not a.ist_namensvorschlag(a.gewaehlt())
    d.zeile_waehlen("87 01 250")
    d.verknuepfen()
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("eigen001")
    assert e.name == "Meine Zange" and e.katalog.artikelnummer == "87 01 250"

    assert d.knopf_loesen.isEnabled()
    d.knopf_loesen.click()
    assert Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("eigen001").katalog is None
    assert not d.knopf_loesen.isEnabled()

    fenster.rueckgaengig()                                        # Lösen zurück
    assert Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("eigen001").katalog.artikelnummer == "87 01 250"
    fenster.rueckgaengig()
    fenster.rueckgaengig()                                        # erste Verknüpfung zurück: Name wieder Vorschlag
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("vorschl1")
    assert e.name == "IMG_2041 1" and e.katalog is None
    fenster.wiederholen()
    assert Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("vorschl1").name == "Kombizange 180 mm"


def test_suche_findet_verknuepfte_daten(fenster, kataloge):
    a, d = _dialog(fenster)
    d.laden(kataloge[0])
    a.eintrag_waehlen("eigen001")
    d.zeile_waehlen("87 01 250")
    d.verknuepfen()
    a.feld_suche.setText("87 01")
    assert [a.liste.item(i).text() for i in range(a.liste.count())] == ["Meine Zange"]


def test_kataloge_gemerkt_und_wieder_geladen(app, tmp_path, kataloge):
    einst = tmp_path / "einstellungen.json"
    f = Hauptfenster(einstellungsdatei=einst)
    f.hauptordner_setzen(tmp_path)
    f.bereich_setzen(BEREICH_BIBLIOTHEK)
    for pfad in kataloge:
        f.bibliothek_ansicht.katalog_laden(pfad)
    f.close()

    kataloge[1].unlink()                                          # eine Datei fehlt beim nächsten Start
    f = Hauptfenster(einstellungsdatei=einst)                     # Block 48: beim Start geladen, ohne Bibliothek
    a = f.bibliothek_ansicht
    assert a.bib is None and a.kataloge.pfade == [kataloge[0]]
    assert f.extra["kataloge"] == [str(kataloge[0])]
    f.hauptordner_setzen(tmp_path)
    f.bereich_setzen(BEREICH_BIBLIOTHEK)                          # Hinweis erscheint in der Bibliothek
    assert not a.rahmen_fehler.isHidden() and "Wera.csv" in a.label_fehler.text()
    f.bereich_setzen(0)
    f.bereich_setzen(BEREICH_BIBLIOTHEK)                          # nicht doppelt geladen
    assert a.kataloge.pfade == [kataloge[0]]
    f.close()
