# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 33: Arbeitsbereich Bibliothek (Lastenheft der Suite S11, S12, S16, S61, S70)."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QInputDialog

from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import OHNE_KATEGORIE, Bibliothek, Eintrag, Herkunft, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.uebernahme import Uebernahmeangaben
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_ERFASSUNG, Hauptfenster
from werkzeugkontur.gui_bibliothek import ROLLE_KATEGORIE, ROLLE_MASSE, ROLLE_VORSCHAU, ListenDialog, passt


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path, beispielbild_kopie):
    """Bibliothek mit drei Einträgen: Zange (mit Katalog und Bild), Hammer, Messschieber (Foto vorhanden)."""
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bild = np.full((60, 120, 3), 200, np.uint8)
    bib.speichern(Eintrag("Kombizange 180", _rechteck(180, 60), "Zangen", kennung="zange001",
                          katalog=Katalogdaten("Knipex", "03 02 180", "Kombizange", "180 mm")), bild)
    bib.speichern(Eintrag("Schlosserhammer", _rechteck(300, 100), "Hämmer", kennung="hammer01"))
    bib.speichern(Eintrag("Messschieber", _rechteck(238, 77), kennung="schieb01",
                          herkunft=Herkunft(bild=str(beispielbild_kopie), datum="2026-11-16T10:30:00",
                                            bezug="a4")), bild)
    return bib.ordner


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner.parent)
    f.bibliothek_ansicht.rueckfrage = lambda _titel, _text: True
    yield f
    f.close()


def _bibliothek(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    return fenster.bibliothek_ansicht


def _namen(ansicht) -> list[str]:
    return [ansicht.liste.item(i).text() for i in range(ansicht.liste.count())]


def test_ohne_umschalten_wird_nichts_geladen(app, tmp_path):
    f = Hauptfenster(einstellungsdatei=tmp_path / "e.json")
    f.hauptordner_setzen(tmp_path / "nie")
    assert f.bibliothek_ansicht.bib is None and not (tmp_path / "nie").exists()
    f.close()


def test_bereiche_umschalten(fenster, app):
    fenster.show()
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG and fenster.knopf_bereich_erfassung.isChecked()
    assert fenster.aktion_bereich_bibliothek.shortcut().toString() == "Ctrl+2"
    fenster.knopf_bereich_bibliothek.click()
    app.processEvents()
    assert fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK and fenster.knopf_bereich_bibliothek.isChecked()
    assert not fenster.knopf_oeffnen.isVisible() and not fenster.aktion_zuruecksetzen.isVisible()   # nur Erfassung
    assert not any(w.isVisible() for w in fenster.aktion_zuruecksetzen.associatedObjects() if hasattr(w, "isVisible"))
    assert not fenster.modus_gruppe.isEnabled() and not fenster.aktion_erkennung.isEnabled()
    fenster.aktion_bereich_erfassung.trigger()
    app.processEvents()
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG and fenster.knopf_bereich_erfassung.isChecked()
    assert fenster.knopf_oeffnen.isVisible() and fenster.aktion_zuruecksetzen.isVisible()
    assert fenster.modus_gruppe.isEnabled() and fenster.aktion_erkennung.isEnabled()


def test_kacheln_zeigen_alle_und_liste(fenster, app):
    fenster.show()
    a = _bibliothek(fenster)
    app.processEvents()
    assert _namen(a) == ["Kombizange 180", "Messschieber", "Schlosserhammer"]
    assert a.kacheln and a.mitte.currentWidget() is a.liste
    zange = a.liste.item(0)
    assert zange.data(ROLLE_MASSE) == "180,0 × 60,0 mm" and zange.data(ROLLE_KATEGORIE) == "Zangen"
    assert zange.data(ROLLE_VORSCHAU) is not None                   # Vorschaubild aus bild.png
    assert a.liste.item(2).data(ROLLE_VORSCHAU) is None             # Hammer ohne Bild
    a.knopf_liste.click()
    assert not a.kacheln and a.liste.count() == 3
    assert "3 Werkzeuge" in a.label_anzahl.text()


def test_suche_und_filter(fenster):
    a = _bibliothek(fenster)
    a.feld_suche.setText("knipex")                                # Hersteller, ohne Groß/klein
    assert _namen(a) == ["Kombizange 180"]
    a.feld_suche.setText("03 02 180")                             # Artikelnummer, alle Wörter
    assert _namen(a) == ["Kombizange 180"]
    a.feld_suche.setText("hämmer")                                # Kategorie
    assert _namen(a) == ["Schlosserhammer"]
    a.feld_suche.setText("zange hammer")                          # nicht beide Wörter in einem Eintrag
    assert _namen(a) == [] and a.mitte.currentWidget() is a.label_leer
    assert "passt" in a.label_leer.text() and "1 von" not in a.label_anzahl.text()
    a.feld_suche.setText("")
    kategorie = a.knopf_filter.feld.felder["kategorie"]                 # Kategorie im Filter (S98, Block 130)
    kategorie.setCurrentIndex(kategorie.findData(OHNE_KATEGORIE))
    assert _namen(a) == ["Messschieber"]
    kategorie.setCurrentIndex(kategorie.findData("Zangen"))
    assert _namen(a) == ["Kombizange 180"] and "1 von 3" in a.label_anzahl.text()
    assert "1 von 3" in a.knopf_filter.ergebnis()
    kategorie.setCurrentIndex(0)
    assert len(_namen(a)) == 3


def test_passt_ohne_katalog():
    e = Eintrag("Bit PH2", _rechteck(25, 7), "Bits")
    assert passt(e, "ph2 BITS", None) and not passt(e, "knipex", None) and not passt(e, "", "Zangen")


def test_detail_und_umbenennen_ordner_folgt(fenster, ordner):
    a = _bibliothek(fenster)
    a.eintrag_waehlen("zange001")
    assert a.feld_name.text() == "Kombizange 180" and a.auswahl_kategorie.currentText() == "Zangen"
    assert a.feld_hoehe.text() == "leer" and a.feld_hersteller.text() == "Knipex"
    assert a.konturvorschau.aussen is not None and a.bildfeld.pixmap() is not None
    a.feld_name.setText("Kombizange Knipex")
    a.feld_name.editingFinished.emit()
    assert not (ordner / "Kombizange Knipex-zange001").exists()     # erst Speichern schreibt (Block 108)
    assert a.entwurf_felder() == ["name"] and a.knopf_speichern.isEnabled()
    assert a.details_speichern()
    assert (ordner / "Kombizange Knipex-zange001" / "werkzeug.json").exists()
    assert not (ordner / "Kombizange 180-zange001").exists()
    assert a.gewaehlt().kennung == "zange001"                      # Auswahl bleibt am Eintrag
    assert "Kombizange Knipex" in _namen(a)
    a.feld_name.setText("   ")                                    # leer: alter Name zurück, nichts geändert
    a.feld_name.editingFinished.emit()
    assert a.feld_name.text() == "Kombizange Knipex" and len(a.verlauf._zurueck) == 1


def test_kategorie_und_hoehe(fenster, ordner):
    a = _bibliothek(fenster)
    a.eintrag_waehlen("schieb01")
    a.auswahl_kategorie.waehlen(a.auswahl_kategorie.werte().index("Messzeug"))
    assert a.details_speichern()
    assert Bibliothek.oeffnen(ordner).eintrag("schieb01").kategorie == "Messzeug"
    a.feld_hoehe.setValue(16.5)
    a.feld_hoehe.editingFinished.emit()
    assert a.details_speichern()
    assert Bibliothek.oeffnen(ordner).eintrag("schieb01").hoehe_mm == 16.5
    a.feld_hoehe.setValue(0.0)                                    # 0 heißt leer
    a.feld_hoehe.editingFinished.emit()
    assert a.details_speichern()
    assert Bibliothek.oeffnen(ordner).eintrag("schieb01").hoehe_mm is None
    assert a.feld_hoehe.text() == "leer"
    fenster.rueckgaengig()
    assert Bibliothek.oeffnen(ordner).eintrag("schieb01").hoehe_mm == 16.5 and a.feld_hoehe.value() == 16.5


def test_loeschen_mit_rueckfrage(fenster, ordner):
    a = _bibliothek(fenster)
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append(text) or False
    a.eintrag_waehlen("hammer01")
    a.knopf_loeschen.click()
    assert "Schlosserhammer" in fragen[0] and "hammer01" in Bibliothek.oeffnen(ordner).eintraege
    assert not fenster.aktion_rueckgaengig.isEnabled()
    a.rueckfrage = lambda titel, text: True
    a.knopf_loeschen.click()
    assert "hammer01" not in Bibliothek.oeffnen(ordner).eintraege and "Schlosserhammer" not in _namen(a)
    assert fenster.aktion_rueckgaengig.isEnabled()


def test_rueckgaengig_loeschen_und_umbenennen(fenster, ordner):
    a = _bibliothek(fenster)
    bild_vorher = (ordner / "Kombizange 180-zange001" / "bild.png").read_bytes()
    assert a.umbenennen("zange001", "Zange")
    assert a.loeschen("zange001")
    assert not any(p.name.endswith("zange001") for p in ordner.iterdir())
    fenster.rueckgaengig()                                        # Löschen zurück: gleiche Kennung, Bild bitgleich
    bib = Bibliothek.oeffnen(ordner)
    e = bib.eintrag("zange001")
    assert e.name == "Zange" and e.katalog.hersteller == "Knipex"
    assert e.bildpfad.read_bytes() == bild_vorher
    assert a.gewaehlt().kennung == "zange001"
    fenster.rueckgaengig()                                        # Umbenennen zurück
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").name == "Kombizange 180"
    assert (ordner / "Kombizange 180-zange001").exists()
    assert not fenster.aktion_rueckgaengig.isEnabled() and fenster.aktion_wiederholen.isEnabled()
    fenster.wiederholen()
    fenster.wiederholen()                                         # wieder umbenannt und gelöscht
    assert "zange001" not in Bibliothek.oeffnen(ordner).eintraege
    assert "Wiederholt: Löschen" in fenster.statusBar().currentMessage()


def test_verlauf_je_bereich(fenster):
    a = _bibliothek(fenster)
    a.loeschen("hammer01")
    assert fenster.aktion_rueckgaengig.isEnabled()
    fenster.bereich_setzen(BEREICH_ERFASSUNG)                     # Erfassung ohne Bild: eigener, leerer Verlauf
    assert not fenster.aktion_rueckgaengig.isEnabled()
    fenster.rueckgaengig()
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)                    # Neuladen: Schritt wirkt weiter über die Kennung
    assert fenster.aktion_rueckgaengig.isEnabled()
    fenster.aktion_rueckgaengig.trigger()
    assert "Schlosserhammer" in _namen(a)


def test_kategorien_pflegen(fenster, ordner):
    a = _bibliothek(fenster)
    assert a.kategorie_anlegen("Feilen")
    assert not a.kategorie_anlegen("Feilen") and "gibt es schon" in a.letzte_meldung
    a.knopf_filter.setzen(kategorie="Zangen")
    assert a.kategorie_umbenennen("Zangen", "Zangen und Scheren")
    assert a.filter_wert() == "Zangen und Scheren" and _namen(a) == ["Kombizange 180"]
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").kategorie == "Zangen und Scheren"
    position = Bibliothek.oeffnen(ordner).kategorien.index("Hämmer")
    assert a.kategorie_loeschen("Hämmer")
    bib = Bibliothek.oeffnen(ordner)
    assert "Hämmer" not in bib.kategorien and bib.eintrag("hammer01").kategorie == OHNE_KATEGORIE
    fenster.rueckgaengig()                                        # Kategorie zurück an ihren Platz, Hammer wieder drin
    bib = Bibliothek.oeffnen(ordner)
    assert bib.kategorien.index("Hämmer") == position and bib.eintrag("hammer01").kategorie == "Hämmer"
    fenster.rueckgaengig()                                        # Umbenennen zurück, der Filter folgt
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").kategorie == "Zangen" and a.filter_wert() == "Zangen"
    fenster.rueckgaengig()
    assert "Feilen" not in Bibliothek.oeffnen(ordner).kategorien


def test_kategorie_loeschen_abgelehnt(fenster, ordner):
    a = _bibliothek(fenster)
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append(text) or False
    assert not a.kategorie_loeschen("Hämmer")
    assert "1 Werkzeug kommt" in fragen[0] and "Hämmer" in Bibliothek.oeffnen(ordner).kategorien


def test_listen_dialog_kategorien(fenster, ordner):
    a = _bibliothek(fenster)
    dialog = ListenDialog(a)
    eingaben = iter(["Feilen", "Raspeln", "Feilen"])
    dialog.eingabe = lambda *_a: next(eingaben)
    dialog.knopf_neu.click()
    assert dialog.gewaehlt() == "Feilen" and "Feilen" in Bibliothek.oeffnen(ordner).kategorien
    dialog.knopf_umbenennen.click()
    assert dialog.gewaehlt() == "Raspeln"
    dialog.knopf_neu.click()                                      # „Feilen“ gibt es nicht mehr, Raspeln ist gewählt
    dialog.liste_waehlen("kategorie")
    dialog.eingabe = lambda *_a: "raspeln"                        # doppelt (auch in anderer Schreibweise): Fehler sichtbar
    dialog.knopf_neu.click()
    assert "gibt es schon" in dialog.label_fehler.text()
    dialog.werte.setCurrentRow(0)
    dialog.fuellen("Raspeln")
    dialog.knopf_loeschen.click()
    assert "Raspeln" not in Bibliothek.oeffnen(ordner).kategorien
    dialog.close()


def test_listen_dialog_zeigt_zahl_und_fragt_nach(fenster, ordner):
    a = _bibliothek(fenster)
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append((titel, text)) or True
    dialog = ListenDialog(a)
    texte = [dialog.werte.item(i).text() for i in range(dialog.werte.count())]
    assert "Zangen   (1)" in texte and "Sägen und Messer   (0)" in texte
    dialog.fuellen("Zangen")
    dialog.eingabe = lambda *_a: "Zangen und Scheren"
    dialog.knopf_umbenennen.click()
    assert fragen[-1][0] == "Kategorie umbenennen" and "1 Werkzeug folgt" in fragen[-1][1]
    dialog.eingabe = lambda *_a: "Lehren"                          # ohne Werkzeuge: keine Rückfrage
    dialog.fuellen("Sägen und Messer")
    anzahl = len(fragen)
    dialog.knopf_umbenennen.click()
    assert len(fragen) == anzahl and "Lehren" in Bibliothek.oeffnen(ordner).kategorien
    dialog.close()


def test_listen_dialog_hersteller_artikelnummer_tag(fenster, ordner):
    a = _bibliothek(fenster)
    a.rueckfrage = lambda _t, _x: True
    dialog = ListenDialog(a)
    dialog.liste_waehlen("hersteller")
    assert [dialog.werte.item(i).data(0x0100) for i in range(dialog.werte.count())] == ["Knipex"]
    dialog.eingabe = lambda *_a: "Wera"
    dialog.knopf_neu.click()
    assert dialog.gewaehlt() == "Wera"
    dialog.liste_waehlen("artikelnummer")                        # Hersteller-Auswahl oben, Nummern des Herstellers
    assert not dialog.zeile_hersteller.isHidden()
    dialog.hersteller_waehlen("Knipex")
    assert [dialog.werte.item(i).data(0x0100) for i in range(dialog.werte.count())] == ["03 02 180"]
    dialog.eingabe = lambda *_a: "03 02 181"
    dialog.knopf_neu.click()
    assert Bibliothek.oeffnen(ordner).artikelnummern == {"Knipex": ["03 02 181"]}
    dialog.liste_waehlen("tag")
    dialog.eingabe = lambda *_a: "Lieblingswerkzeug"
    dialog.knopf_neu.click()
    assert "Lieblingswerkzeug" in Bibliothek.oeffnen(ordner).listen["tag"]
    dialog.fuellen("nicht mehr verwenden")                       # reserviert: nicht änderbar
    assert not dialog.knopf_loeschen.isEnabled() and not dialog.knopf_umbenennen.isEnabled()
    dialog.close()


def test_listen_dialog_ein_schritt_rueckgaengig(fenster, ordner):
    a = _bibliothek(fenster)
    a.rueckfrage = lambda _t, _x: True
    schritte = len(a.verlauf._zurueck)
    assert a.listenwert_umbenennen("hersteller", "Knipex", "Knipex GmbH")
    assert len(a.verlauf._zurueck) == schritte + 1
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").katalog.hersteller == "Knipex GmbH"
    fenster.rueckgaengig()
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").katalog.hersteller == "Knipex"
    fenster.wiederholen()
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").katalog.hersteller == "Knipex GmbH"
    assert a.listenwert_loeschen("hersteller", "Knipex GmbH")
    bib = Bibliothek.oeffnen(ordner)
    assert bib.eintrag("zange001").katalog.hersteller == "" and bib.eintrag("zange001").katalog.artikelnummer == "03 02 180"
    fenster.rueckgaengig()
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").katalog.hersteller == "Knipex GmbH"


def test_detailfelder_nur_liste(fenster, ordner):
    a = _bibliothek(fenster)
    a.eintrag_waehlen("zange001")
    for feld in (a.auswahl_kategorie, a.feld_hersteller, a.feld_artikelnummer, a.feld_bezeichnung):
        assert feld.nur_liste and feld.anlegen is not None and not feld.label_neu.isVisible()
    assert a.feld_groesse.combo.isEditable() and a.feld_name.isEnabled()      # Größe und Name bleiben frei
    assert a.feld_hersteller.text() == "Knipex" and a.feld_artikelnummer.text() == "03 02 180"
    a.feld_bezeichnung.waehlen(-1)                                # leerer Eintrag leert das Feld, ein Schritt
    assert a.details_speichern()
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").katalog.bezeichnung == ""
    fenster.rueckgaengig()
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").katalog.bezeichnung == "Kombizange"
    a.eintrag_waehlen("hammer01")
    a.auswahl_kategorie.waehlen(a.auswahl_kategorie.werte().index("Zangen"))
    assert a.details_speichern()
    assert Bibliothek.oeffnen(ordner).eintrag("hammer01").kategorie == "Zangen"
    fenster.rueckgaengig()
    assert Bibliothek.oeffnen(ordner).eintrag("hammer01").kategorie == "Hämmer"


def _tippen(feld, text):
    feld.combo.lineEdit().setText(text)
    feld.combo.lineEdit().editingFinished.emit()


def test_detailfelder_neuen_wert_anlegen_ja_und_nein(fenster, ordner):
    """Block 87: unbekannter Wert im Detailfeld fragt „Neuen … anlegen?“; Ja legt in listen.json an (mit Undo)."""
    a = _bibliothek(fenster)
    a.eintrag_waehlen("zange001")
    fragen = []

    def antwort(wert, ja):
        fragen.append(wert)
        return ja

    def katalog():
        return Bibliothek.oeffnen(ordner).eintrag("zange001").katalog

    a.feld_hersteller.frage_anlegen = lambda w: antwort(w, False)             # Nein: zurück auf den alten Wert
    _tippen(a.feld_hersteller, "Hazet")
    assert fragen == ["Hazet"] and a.feld_hersteller.text() == "Knipex" and katalog().hersteller == "Knipex"
    assert "Hazet" not in Bibliothek.oeffnen(ordner).listen["hersteller"]
    a.feld_hersteller.frage_anlegen = lambda w: antwort(w, True)              # Ja: angelegt, übernommen
    _tippen(a.feld_hersteller, "Hazet")
    a.details_speichern()
    assert katalog().hersteller == "Hazet" and a.feld_hersteller.text() == "Hazet"
    assert "Hazet" in Bibliothek.oeffnen(ordner).listen["hersteller"]
    # Artikelnummer gehört zum eingetragenen Hersteller
    a.feld_artikelnummer.frage_anlegen = lambda w: antwort(w, True)
    _tippen(a.feld_artikelnummer, "163-1")
    a.details_speichern()
    assert katalog().artikelnummer == "163-1" and a.feld_artikelnummer.text() == "163-1"
    assert Bibliothek.oeffnen(ordner).artikelnummern_gespeichert("Hazet") == [("Hazet", "163-1")]
    assert Bibliothek.oeffnen(ordner).artikelnummern_gespeichert("Knipex") == []
    a.feld_bezeichnung.frage_anlegen = lambda w: antwort(w, True)
    _tippen(a.feld_bezeichnung, "Seitenschneider")
    a.details_speichern()
    assert katalog().bezeichnung == "Seitenschneider" and "Seitenschneider" in Bibliothek.oeffnen(ordner).listen["bezeichnung"]
    assert fragen == ["Hazet", "Hazet", "163-1", "Seitenschneider"]
    _tippen(a.feld_hersteller, "hazet")                                       # bekannt (Schreibweise): keine Frage
    assert len(fragen) == 4 and not a.hat_entwurf
    for _ in range(6):                                                        # drei Mal Anlegen und Setzen
        fenster.rueckgaengig()
    assert katalog() == Katalogdaten("Knipex", "03 02 180", "Kombizange", katalog().groesse)
    assert "Hazet" not in Bibliothek.oeffnen(ordner).listen["hersteller"]
    # Kategorie
    a.auswahl_kategorie.frage_anlegen = lambda w: antwort(w, True)
    _tippen(a.auswahl_kategorie, "Prüfmittel")
    a.details_speichern()
    assert Bibliothek.oeffnen(ordner).eintrag("zange001").kategorie == "Prüfmittel"
    assert "Prüfmittel" in Bibliothek.oeffnen(ordner).kategorien


def test_detail_artikelnummer_ohne_hersteller_wird_nicht_angelegt(fenster, ordner):
    a = _bibliothek(fenster)
    a.eintrag_waehlen("zange001")
    a.feld_hersteller.waehlen(-1)
    fragen = []
    a.feld_artikelnummer.frage_anlegen = lambda w: fragen.append(w) or True
    _tippen(a.feld_artikelnummer, "999")
    assert fragen == ["999"] and "Hersteller" in a.letzte_meldung
    assert Bibliothek.oeffnen(ordner).artikelnummern_gespeichert() == []
    assert a.feld_artikelnummer.text() == "03 02 180"


def test_leere_bibliothek_und_ladefehler(app, tmp_path):
    f = Hauptfenster(einstellungsdatei=tmp_path / "e.json")
    f.hauptordner_setzen(tmp_path / "Leer")
    a = _bibliothek(f)
    assert a.mitte.currentWidget() is a.label_leer and "In Bibliothek übernehmen" in a.label_leer.text()
    kaputt = tmp_path / "Leer" / "Bibliothek" / "Kaputt-1234"
    kaputt.mkdir()
    (kaputt / "werkzeug.json").write_text("{kein json", encoding="utf-8")
    a.laden()                                                     # wie die Selbstaktualisierung (S82)
    assert not a.rahmen_fehler.isHidden() and "Kaputt-1234" in a.label_fehler.text()
    f.close()


def test_foto_oeffnen_schaltet_auf_erfassung(fenster, beispielbild_kopie):
    a = _bibliothek(fenster)
    a.eintrag_waehlen("schieb01")
    assert a.aktion_foto.isEnabled() and "Messschieber.jpeg" in a.label_herkunft.text()
    assert "16.11.2026 10:30" in a.label_herkunft.text()
    kopie = a.gewaehlt().fotopfad                                 # beim Laden nach Bibliothek/Fotos kopiert (Block 110)
    assert kopie.parent.parent.name == "Fotos" and kopie.read_bytes() == beispielbild_kopie.read_bytes()
    a.aktion_foto.trigger()
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG and fenster.knopf_bereich_erfassung.isChecked()
    assert fenster.vorbereitet is not None and fenster.vorbereitet.pfad == kopie
    a.eintrag_waehlen("hammer01")                                 # ohne Herkunftsfoto
    assert not a.aktion_foto.isEnabled()


def test_doppelklick_oeffnet_foto_und_benennt_werkzeug(fenster, beispielbild_kopie):
    schere = Path(__file__).resolve().parent.parent / "Beispielbild" / "Schere.jpg"
    if not schere.exists():                                       # nur im privaten Repository
        pytest.skip("Foto fehlt: Beispielbild/Schere.jpg")
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    fenster.bild_laden(beispielbild_kopie)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Messzeug")])
    fenster.bild_laden(schere)                                    # anderes Bild dazwischen
    a = _bibliothek(fenster)
    a.eintrag_waehlen(neu.kennung)
    a.liste.itemDoubleClicked.emit(a.liste.currentItem())
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG
    assert fenster.vorbereitet.pfad == a.gewaehlt().fotopfad and fenster.vorbereitet.pfad.name == beispielbild_kopie.name
    assert fenster.auswahl == 0 and fenster.feld_werkzeugname.text() == "Messschieber Mahr"


def test_uebernahme_nimmt_namen_aus_der_erfassung(fenster, beispielbild_kopie):
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    fenster.bild_laden(beispielbild_kopie)
    fenster.werkzeug_umbenennen(0, "Messschieber Mahr")
    [neu] = fenster.in_bibliothek_uebernehmen([0])
    assert neu.name == "Messschieber Mahr"


def test_uebernahme_erscheint_nach_umschalten(fenster, beispielbild_kopie):
    a = _bibliothek(fenster)
    assert a.liste.count() == 3
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    fenster.bild_laden(beispielbild_kopie)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Messzeug")])
    fenster.aktion_bereich_bibliothek.trigger()
    assert fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK
    assert "Messschieber Mahr" in _namen(a)
    a.eintrag_waehlen(neu.kennung)
    assert a.auswahl_kategorie.currentText() == "Messzeug" and a.aktion_foto.isEnabled()


def test_wert_ausserhalb_der_liste_wird_angezeigt(fenster, ordner):
    a = _bibliothek(fenster)
    e = a.bib.eintrag("hammer01")
    e.katalog = Katalogdaten("", "X1", "", "")           # ohne Hersteller keine Katalogzeile: X1 steht nicht in der Liste
    a.bib.speichern(e)
    e.kategorie = "Von Hand"                             # nur im Speicher: steht nicht in der Kategorienliste
    a.eintrag_waehlen("hammer01")
    assert "X1" not in a.feld_artikelnummer.werte() and "Von Hand" not in a.auswahl_kategorie.werte()
    assert a.feld_artikelnummer.text() == "X1" and a.feld_artikelnummer.combo.currentText() == "X1"
    assert a.auswahl_kategorie.text() == "Von Hand" and a.auswahl_kategorie.combo.currentText() == "Von Hand"


def test_rueckgaengig_dreht_nur_die_betroffene_liste_zurueck(fenster, ordner):
    a = _bibliothek(fenster)
    a.rueckfrage = lambda _t, _x: True
    assert a.listenwert_anlegen("tag", "Lieblings")
    assert a.listenwert_umbenennen("tag", "Lieblings", "Favorit")
    a.bib.kategorie_anlegen("Dazugekommen")               # zwischendurch, etwa von außen
    fenster.rueckgaengig()
    bib = Bibliothek.oeffnen(ordner)
    assert "Lieblings" in bib.listen["tag"] and "Favorit" not in bib.listen["tag"]
    assert "Dazugekommen" in bib.kategorien
