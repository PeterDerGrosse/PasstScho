# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 35: Eintrag neu erfassen (S13) und Aufnahmehinweis (S3)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Herkunft, Katalogdaten, bild_lesen
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.uebernahme import Uebernahmeangaben
from werkzeugkontur.gui import (ALS_NEU, BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, BEREICH_ERFASSUNG, UEBERSCHREIBEN,
                               UEBERSPRINGEN, Hauptfenster)


def _rechteck(laenge, breite):
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    import numpy as np
    bib.speichern(Eintrag("Messschieber Mahr", _rechteck(100, 20), "Messzeug", hoehe_mm=16.0, kennung="mahr0001",
                          katalog=Katalogdaten("Mahr", "4103400", "MarCal 16 ER", "150 mm"),
                          herkunft=Herkunft(bild="C:/alt/Foto.jpeg", datum="2026-01-01T10:00:00")),
                  np.full((20, 100, 3), 50, np.uint8))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    yield f
    f.close()


def test_neu_erfassen_ersetzt_kontur_und_behaelt_stammdaten(fenster, beispielbild_kopie):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    ordner = fenster.bibliotheksordner
    bild_alt = (ordner / "Messschieber Mahr-mahr0001" / "bild.png").read_bytes()
    a.eintrag_waehlen("mahr0001")
    assert not hasattr(a, "knopf_neu_erfassen") and not hasattr(a, "neu_erfassen")   # Knopf entfällt (S84)
    fenster.neu_erfassen_beginnen("mahr0001")
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG and fenster.ersetzen_ziel == "mahr0001"
    assert not fenster.hinweis_ersetzen.isHidden() and "Messschieber Mahr" in fenster.label_ersetzen.text()
    assert fenster.knopf_bibliothek.text() == "Ersetzt Messschieber Mahr"

    fenster.bild_laden(beispielbild_kopie)
    assert fenster.ersetzen_ziel == "mahr0001" and fenster.knopf_bibliothek.isEnabled()
    fenster.knopf_bibliothek.click()                              # ein Werkzeug im Bild: ersetzt ohne Dialog
    assert fenster.ersetzen_ziel is None and fenster.knopf_bibliothek.text() == "1 Werkzeug in Bibliothek übernehmen"
    assert fenster.hinweis_ersetzen.isHidden()
    assert fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK and a.gewaehlt().kennung == "mahr0001"

    bib = Bibliothek.oeffnen(ordner)
    assert list(bib.eintraege) == ["mahr0001"]                    # kein neuer Eintrag
    e = bib.eintrag("mahr0001")
    assert (e.name, e.kategorie, e.hoehe_mm) == ("Messschieber Mahr", "Messzeug", 16.0)
    assert e.katalog.artikelnummer == "4103400"
    assert e.masse[0] > 200 and e.herkunft.bild.startswith("Fotos/")             # Kopie in der Ablage (Block 110)
    assert e.fotopfad.name == beispielbild_kopie.name and e.fotopfad.read_bytes() == beispielbild_kopie.read_bytes()
    assert e.bildpfad.read_bytes() != bild_alt
    assert e.bildlage is not None and e.bildlage.px_pro_mm == 5.0               # neues Bildformat (S39a)
    assert bild_lesen(e.bildpfad).shape[2] == 4

    fenster.rueckgaengig()                                        # ein Schritt im Bibliotheksverlauf
    e = Bibliothek.oeffnen(ordner).eintrag("mahr0001")
    assert e.masse[0] == pytest.approx(100.0) and e.herkunft.bild == "C:/alt/Foto.jpeg"
    assert e.bildlage is None                                     # alter Eintrag: wieder ohne Lage
    assert e.bildpfad.read_bytes() == bild_alt and e.katalog.hersteller == "Mahr"
    fenster.wiederholen()
    assert Bibliothek.oeffnen(ordner).eintrag("mahr0001").masse[0] > 200


def test_neu_erfassen_abbrechen(fenster, beispielbild_kopie):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.neu_erfassen_beginnen("mahr0001")
    fenster.bild_laden(beispielbild_kopie)
    fenster.knopf_ersetzen_abbrechen.click()
    assert fenster.ersetzen_ziel is None and fenster.hinweis_ersetzen.isHidden()
    assert fenster.knopf_bibliothek.text() == "1 Werkzeug in Bibliothek übernehmen"     # ein Werkzeug im Bild


def test_neu_erfassen_braucht_genau_ein_werkzeug(fenster, beispielbild_kopie):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.neu_erfassen_beginnen("mahr0001")
    fenster.feld_pinsel.setValue(4.0)
    fenster.bild_laden(beispielbild_kopie)
    fenster.pinselstrich([(500, 2650)])                           # zweites Werkzeug, beide im Export
    assert len(fenster._bibliothek_indizes()) == 2
    fenster.in_bibliothek_dialog()
    assert fenster.ersetzen_ziel == "mahr0001" and "erst ein Werkzeug anklicken" in fenster.statusBar().currentMessage()
    fenster.werkzeug_auswaehlen(0)
    fenster.in_bibliothek_dialog()
    assert fenster.ersetzen_ziel is None


def test_aufnahmehinweis_einmal_und_abschaltbar(app, tmp_path, beispielbild_kopie, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    einst = tmp_path / "einstellungen.json"
    f = Hauptfenster(einstellungsdatei=einst)
    f.show()
    assert f.hinweis_aufnahme.isHidden()
    f.bild_laden(beispielbild_kopie)
    app.processEvents()
    assert f.hinweis_aufnahme.isVisible() and "senkrecht" in f.hinweis_aufnahme.findChild(type(f.label_datei)).text()
    f.knopf_aufnahme_zu.click()                                   # Schließen: in diesem Lauf nicht wieder
    assert f.hinweis_aufnahme.isHidden()
    f.bild_laden(beispielbild_kopie)
    assert f.hinweis_aufnahme.isHidden()
    f.close()

    f = Hauptfenster(einstellungsdatei=einst)                     # neuer Lauf: wieder da
    f.bild_laden(beispielbild_kopie)
    assert not f.hinweis_aufnahme.isHidden()
    f.knopf_aufnahme_aus.click()                                  # Nicht mehr zeigen: sofort gespeichert
    assert f.extra["aufnahmehinweis"] is False and f.hinweis_aufnahme.isHidden()
    f.close()

    f = Hauptfenster(einstellungsdatei=einst)
    f.bild_laden(beispielbild_kopie)
    assert f.hinweis_aufnahme.isHidden()
    f.close()


def test_hinweise_stapeln_sich(fenster, beispielbild_kopie, app):
    from werkzeugkontur.gui import Modus
    fenster.show()
    fenster.bild_laden(beispielbild_kopie)
    fenster.modus_setzen(Modus.MESSEN)
    app.processEvents()
    assert fenster.hinweis_aufnahme.isVisible() and fenster.hinweis_messen.isVisible()
    assert fenster.hinweis_aufnahme.y() >= fenster.hinweis_messen.y() + fenster.hinweis_messen.height()


# Übernehmen mit vorhandenem Namen: Rückfrage Überschreiben / Als neues Werkzeug / Abbrechen

def _antworten(fenster, *antworten):
    """Rückfrage ersetzen: gibt die Antworten der Reihe nach zurück und merkt sich die Fragen."""
    fragen = []
    liste = list(antworten)

    def rueckfrage(name, weitere):
        fragen.append((name, weitere))
        return liste.pop(0)
    fenster.namensrueckfrage = rueckfrage
    return fragen


def test_uebernehmen_ueberschreibt_vorhandenen_namen(fenster, beispielbild_kopie):
    ordner = fenster.bibliotheksordner
    bild_alt = (ordner / "Messschieber Mahr-mahr0001" / "bild.png").read_bytes()
    fenster.bild_laden(beispielbild_kopie)
    fragen = _antworten(fenster, (UEBERSCHREIBEN, False))
    [e] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("  messschieber   MAHR ", "Sonstiges")])
    assert fragen == [("Messschieber Mahr", False)]               # Groß/Klein und Leerzeichen egal
    assert e.kennung == "mahr0001"
    bib = Bibliothek.oeffnen(ordner)
    assert list(bib.eintraege) == ["mahr0001"]
    e = bib.eintrag("mahr0001")
    assert (e.name, e.kategorie, e.hoehe_mm) == ("Messschieber Mahr", "Sonstiges", 16.0)
    assert e.katalog.artikelnummer == "4103400"
    assert e.masse[0] > 200 and e.herkunft.bild.startswith("Fotos/")             # Kopie in der Ablage (Block 110)
    assert e.fotopfad.name == beispielbild_kopie.name and e.fotopfad.read_bytes() == beispielbild_kopie.read_bytes()
    assert e.bildpfad.read_bytes() != bild_alt and e.bildlage is not None         # neues Bildformat (S39a)
    assert "Überschrieben: Messschieber Mahr" in fenster.statusBar().currentMessage()

    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.rueckgaengig()                                        # ein Schritt im Bibliotheksverlauf
    e = Bibliothek.oeffnen(ordner).eintrag("mahr0001")
    assert e.masse[0] == pytest.approx(100.0) and e.kategorie == "Messzeug"
    assert e.herkunft.bild == "C:/alt/Foto.jpeg" and e.bildpfad.read_bytes() == bild_alt


def test_uebernehmen_als_neues_werkzeug_mit_nummer(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    _antworten(fenster, (ALS_NEU, False), (ALS_NEU, False))
    [e] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Messzeug")])
    assert e.name == "Messschieber Mahr (2)" and e.kennung != "mahr0001"
    [e] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("messschieber mahr", "Messzeug")])
    assert e.name == "messschieber mahr (3)"
    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    assert len(bib.eintraege) == 3 and bib.eintrag("mahr0001").masse[0] == pytest.approx(100.0)
    assert "übernommen: messschieber mahr (3)" in fenster.statusBar().currentMessage()


def test_uebernehmen_abbrechen_speichert_nichts(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fragen = _antworten(fenster, (UEBERSPRINGEN, False))
    fenster.werkzeug_umbenennen(0, "Messschieber Mahr")           # ohne Angaben: Name aus der Erfassung
    assert fenster.in_bibliothek_uebernehmen([0]) == []
    assert fragen == [("Messschieber Mahr", False)]
    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    assert list(bib.eintraege) == ["mahr0001"]
    assert bib.eintrag("mahr0001").masse[0] == pytest.approx(100.0)
    assert "Nicht übernommen: Messschieber Mahr" in fenster.statusBar().currentMessage()


def test_uebernehmen_fuer_alle_weiteren(fenster, beispielbild_kopie):
    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    bib.speichern(Eintrag("Schere", _rechteck(150, 60), kennung="schere01"))
    fenster.feld_pinsel.setValue(4.0)
    fenster.bild_laden(beispielbild_kopie)
    fenster.pinselstrich([(500, 2650)])                           # zweites Werkzeug
    fragen = _antworten(fenster, (UEBERSCHREIBEN, True))
    gespeichert = fenster.in_bibliothek_uebernehmen([0, 1], [Uebernahmeangaben("Messschieber Mahr", "Messzeug"),
                                                             Uebernahmeangaben("Schere", "Zangen")])
    assert fragen == [("Messschieber Mahr", True)]                # nur einmal gefragt, mit Kästchen
    assert [e.kennung for e in gespeichert] == ["mahr0001", "schere01"]
    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    assert len(bib.eintraege) == 2 and bib.eintrag("schere01").kategorie == "Zangen"
    assert bib.eintrag("schere01").masse[0] != pytest.approx(150.0)
    assert "Überschrieben: Messschieber Mahr, Schere" in fenster.statusBar().currentMessage()


def test_namensrueckfrage_dialog(fenster, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    gesehen = []

    def klicken(text, haken):
        def exec_(box):                                           # statt des modalen Dialogs: Knopf klicken
            gesehen.append((box.text(), box.checkBox() is not None))
            if haken:
                box.checkBox().setChecked(True)
            next(k for k in box.buttons() if k.text() == text).click()
            return 0
        monkeypatch.setattr(QMessageBox, "exec", exec_)

    klicken("Als neues Werkzeug", True)
    assert fenster._namensrueckfrage_dialog("Messschieber Mahr", True) == (ALS_NEU, True)
    klicken("Überschreiben", False)
    assert fenster._namensrueckfrage_dialog("Messschieber Mahr", False) == (UEBERSCHREIBEN, False)
    klicken("Abbrechen", False)
    assert fenster._namensrueckfrage_dialog("Messschieber Mahr", False) == (UEBERSPRINGEN, False)
    assert gesehen[0] == ("„Messschieber Mahr“ gibt es schon in der Bibliothek.", True)
    assert [k for _t, k in gesehen] == [True, False, False]


def test_ueberschreiben_behaelt_standard_aus_dem_einsatz(fenster, beispielbild_kopie):
    """Block 46 (S38): Den Standard schreibt der Bereich Einsatz in die gemeinsame Bibliothek (S76). Überschreiben aus
    der Erfassung behält ihn und richtet die neue Kontur am Schwerpunkt der alten aus."""
    from werkzeugkontur.bibliothek import schwerpunkt_und_achse
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    standard = {"formen": [], "schnittlinien": [{"id": "l1", "punkte": [[50.0, -5.0], [50.0, 25.0]]}], "zonen": []}
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert fenster.einsatz_ansicht._standard_setzen("mahr0001", "Messschieber Mahr", standard)
    fenster.bild_laden(beispielbild_kopie)
    _antworten(fenster, (UEBERSCHREIBEN, False))
    fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Messzeug")])
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag("mahr0001")
    assert e.masse[0] > 200 and e.standard == standard
    assert schwerpunkt_und_achse(e.aussen)[0] == pytest.approx((50, 10), abs=0.11)
    assert "Standard" in fenster.bibliothek_ansicht.letzte_meldung
