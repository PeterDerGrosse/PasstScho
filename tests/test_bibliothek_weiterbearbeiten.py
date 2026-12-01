# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 95: Werkzeug aus der Bibliothek mit der gespeicherten Kontur weiterbearbeiten."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Herkunft, kontur_im_foto
from werkzeugkontur.entzerrung import Referenz
from werkzeugkontur.geometrie import Darstellung, Kontur, Segment, kontur_abtasten, mm_nach_px
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_ERFASSUNG, Hauptfenster, Modus
from werkzeugkontur.pipeline import WerkzeugEinstellungen
from werkzeugkontur.uebernahme import (Uebernahmeangaben, einstellungen_aus_herkunft, kontur_abweichung_mm,
                                       werkzeug_zur_kontur)

SCHERE = Path(__file__).resolve().parent.parent / "Beispielbild" / "Schere.jpg"


def _schere():
    """Schere.jpg liegt nur im privaten Repository; im öffentlichen wird der Test übersprungen."""
    if not SCHERE.exists():
        pytest.skip("Foto fehlt: Beispielbild/Schere.jpg")
    return SCHERE


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def meldungen(monkeypatch):
    texte: list[tuple[str, str]] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _el, titel, text, *_a: texte.append((titel, text)))
    return texte


@pytest.fixture
def fenster(app, tmp_path, monkeypatch, meldungen):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Haupt")
    yield f
    f.close()


def _rechter_punkt(fenster) -> tuple[int, float, float]:
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    px = mm_nach_px(w.kontur.punkte, fenster._bild_hoehe())
    i = int(np.argmax(px[:, 0]))
    return i, float(px[i, 0]), float(px[i, 1])


def _erfassen_mit_feinschliff(fenster, bild):
    """Foto erfassen, rechten Eckpunkt 8 mm nach außen ziehen, übernehmen. Liefert den Eintrag aus der Datei."""
    fenster.bild_laden(bild)
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    i, x, y = _rechter_punkt(fenster)
    fenster.feinschliff_ziehen(i, x + 80, y)
    fenster.feinschliff_loslassen()
    assert fenster.ergebnis.werkzeuge[0].hand is not None
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Messzeug")])
    fenster.modus_setzen(Modus.ZEIGER)
    return Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)


def _doppelklick(fenster, kennung):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.eintrag_waehlen(kennung)
    a.liste.itemDoubleClicked.emit(a.liste.currentItem())


def test_doppelklick_bringt_die_handkontur_zurueck_und_ersetzt_denselben_eintrag(fenster, beispielbild_kopie):
    gespeichert = _erfassen_mit_feinschliff(fenster, beispielbild_kopie)
    assert gespeichert.hand
    fenster.bild_laden(_schere())                                    # anderes Foto dazwischen
    fenster.einst.referenz = Referenz.QUADRAT                     # anderer Bezug eingestellt: muss zurück auf A4

    _doppelklick(fenster, gespeichert.kennung)
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG
    # geöffnet wird die Kopie in Bibliothek/Fotos (Block 110)
    assert fenster.vorbereitet.pfad == gespeichert.fotopfad and fenster.einst.referenz is Referenz.A4
    assert gespeichert.fotopfad.parent.parent == fenster.bibliotheksordner / "Fotos"
    # Öffnen-Dialog und Export-Vorschlag landen nicht in Bibliothek/Fotos
    assert "Fotos" not in Path(fenster.extra["letzter_ordner"]).parts
    vorschlaege = []
    from werkzeugkontur import gui_exportdialog
    import unittest.mock as mock
    with mock.patch.object(gui_exportdialog, "export_fragen", lambda _p, _t, _f, ziel, **k: vorschlaege.append(ziel)):
        fenster.export_dialog()
    assert vorschlaege and "Fotos" not in Path(vorschlaege[0]).parts
    assert Path(vorschlaege[0]).name == beispielbild_kopie.stem
    assert fenster.vorschau.modus is Modus.FEINSCHLIFF and fenster.auswahl is not None
    assert fenster.ersetzen_ziel == gespeichert.kennung
    assert fenster.knopf_bibliothek.text() == "Ersetzt Messschieber Mahr"
    assert fenster.feld_werkzeugname.text() == "Messschieber Mahr"
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    assert w.hand is not None
    assert kontur_abweichung_mm(w.kontur, gespeichert.aussen) <= 0.1
    assert kontur_abweichung_mm(w.rohkontur, gespeichert.aussen) > 1.0   # nicht bloß neu erkannt

    i, x, y = _rechter_punkt(fenster)                              # weiterarbeiten: noch 3 mm nach außen
    fenster.feinschliff_ziehen(i, x + 30, y)
    fenster.feinschliff_loslassen()
    weiter = fenster.ergebnis.werkzeuge[fenster.auswahl].kontur
    fenster.in_bibliothek_dialog()                                 # „Ersetzt Messschieber Mahr“
    assert fenster.ersetzen_ziel is None and fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK

    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    assert list(bib.eintraege) == [gespeichert.kennung]           # derselbe Eintrag, kein neuer
    e = bib.eintrag(gespeichert.kennung)
    assert e.name == "Messschieber Mahr" and e.kategorie == "Messzeug"
    # Ersetzen aus der Kopie heraus kopiert sie nicht noch einmal: gleicher Pfad, ein Ordner unter Fotos
    assert e.herkunft.bild == gespeichert.herkunft.bild
    assert len(list((fenster.bibliotheksordner / "Fotos").iterdir())) == 1
    assert e.hand and e.offset_enthalten_mm == gespeichert.offset_enthalten_mm
    # Beim Ersetzen rückt die Kontur auf den alten Schwerpunkt (Taschen in Einsätzen bleiben); der Versatz steht
    # in der Herkunft, im Foto liegt sie genau dort, wo sie bearbeitet wurde.
    assert e.herkunft.versatz_mm != (0.0, 0.0)
    assert kontur_abweichung_mm(kontur_im_foto(e), weiter) <= 0.1
    assert kontur_abweichung_mm(kontur_im_foto(e), gespeichert.aussen) > 2   # die neue Änderung ist drin

    fenster.bild_laden(_schere())                                    # noch einmal: der Versatz zählt nicht doppelt
    _doppelklick(fenster, e.kennung)
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    assert w.hand is not None and kontur_abweichung_mm(w.kontur, weiter) <= 0.1


def test_versatz_bleibt_in_der_datei(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    k = Kontur([Segment((0.0, 0.0), (10.0, 0.0)), Segment((10.0, 0.0), (10.0, 5.0)), Segment((10.0, 5.0), (0.0, 0.0))])
    bib.speichern(Eintrag("Keil", k, kennung="keil0001", herkunft=Herkunft(bild="x.jpg", versatz_mm=(0.4, -1.2))))
    bib.speichern(Eintrag("Ohne", k, kennung="ohne0001"))
    neu = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    assert neu.eintrag("keil0001").herkunft.versatz_mm == (0.4, -1.2)
    assert neu.eintrag("ohne0001").herkunft.versatz_mm == (0.0, 0.0)
    assert kontur_im_foto(neu.eintrag("keil0001")).punkte[1] == pytest.approx((9.6, 1.2))


def test_handkontur_mit_offset_behaelt_den_offset(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fenster.werkzeug_auswaehlen(0)
    fenster.feld_offset.setValue(1.5)                             # eigene Regler des Werkzeugs
    fenster.erkennung_starten()
    gespeichert = _erfassen_mit_feinschliff_ohne_laden(fenster)
    assert gespeichert.hand and gespeichert.offset_enthalten_mm == pytest.approx(1.5)
    fenster.bild_laden(_schere())
    _doppelklick(fenster, gespeichert.kennung)
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    assert kontur_abweichung_mm(w.kontur, gespeichert.aussen) <= 0.1
    assert w.einstellungen.offset_mm == pytest.approx(1.5) and fenster.feld_offset.value() == pytest.approx(1.5)
    fenster.in_bibliothek_dialog()
    e = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(gespeichert.kennung)
    assert e.offset_enthalten_mm == pytest.approx(1.5) and kontur_abweichung_mm(kontur_im_foto(e), gespeichert.aussen) <= 0.1


def _erfassen_mit_feinschliff_ohne_laden(fenster):
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    i, x, y = _rechter_punkt(fenster)
    fenster.feinschliff_ziehen(i, x + 80, y)
    fenster.feinschliff_loslassen()
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr", "Messzeug")])
    fenster.modus_setzen(Modus.ZEIGER)
    return Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)


def test_erkannte_kontur_kommt_mit_den_reglern_der_uebernahme_wieder(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fenster.werkzeug_auswaehlen(0)
    fenster.feld_toleranz.setValue(1.0)                           # eigene Regler, die beim Weiterbearbeiten gelten
    fenster.erkennung_starten()
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr")])
    gespeichert = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    assert not gespeichert.hand
    fenster.bild_laden(_schere())
    fenster.einst.toleranz_mm = 0.3                               # allgemeine Regler inzwischen anders
    _doppelklick(fenster, gespeichert.kennung)
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    assert w.hand is None                                         # Regler bleiben wirksam, keine Hand-Kontur
    assert w.einstellungen.toleranz_mm == pytest.approx(1.0)
    assert kontur_abweichung_mm(w.rohkontur, gespeichert.aussen) <= 0.1
    assert fenster.ersetzen_ziel == gespeichert.kennung


def test_erkannte_kontur_mit_abweichung_wird_handkontur(fenster, beispielbild_kopie, monkeypatch):
    fenster.bild_laden(beispielbild_kopie)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr")])
    bib = fenster._bibliothek()                                   # die gemeinsame Bibliothek
    e = bib.eintrag(neu.kennung)
    # gespeicherte Kontur um 2 mm nach rechts verschoben, als hätte sich die Erkennung seither geändert
    for s in e.aussen.segmente:
        s.start, s.ende = (s.start[0] + 2.0, s.start[1]), (s.ende[0] + 2.0, s.ende[1])
    bib.speichern(e)
    gespeichert = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    _doppelklick(fenster, gespeichert.kennung)
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    assert w.hand is not None and kontur_abweichung_mm(w.kontur, gespeichert.aussen) <= 0.1
    assert "gilt als Hand-Kontur" in fenster.statusBar().currentMessage()


def test_originalfoto_geloescht_weiterbearbeiten_geht_weiter(fenster, beispielbild_kopie, meldungen):
    fenster.bild_laden(beispielbild_kopie)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr")])
    fenster.bild_laden(_schere())
    beispielbild_kopie.unlink()                                   # das Original ist weg, die Kopie bleibt (Block 110)
    _doppelklick(fenster, neu.kennung)
    assert not meldungen
    assert fenster.ersetzen_ziel == neu.kennung and fenster.vorbereitet.pfad.parent.parent.name == "Fotos"


def test_foto_fehlt_meldet_und_aendert_nichts(fenster, beispielbild_kopie, meldungen):
    fenster.bild_laden(beispielbild_kopie)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr")])
    fenster.bild_laden(_schere())
    beispielbild_kopie.unlink()
    fenster._bibliothek().eintrag(neu.kennung).fotopfad.unlink()   # auch die Kopie in Bibliothek/Fotos fehlt
    _doppelklick(fenster, neu.kennung)
    assert meldungen and meldungen[-1][0] == "Foto nicht gefunden" and "Messschieber Mahr" in meldungen[-1][1]
    assert fenster.ersetzen_ziel is None and fenster.vorbereitet.pfad == SCHERE
    assert fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK


def test_kein_passendes_werkzeug_bricht_ab(fenster, beispielbild_kopie, meldungen):
    fenster.bild_laden(beispielbild_kopie)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber Mahr")])
    bib = fenster._bibliothek()
    e = bib.eintrag(neu.kennung)
    for s in e.aussen.segmente:                                   # Kontur liegt weit neben dem Werkzeug
        s.start, s.ende = (s.start[0], s.start[1] + 150.0), (s.ende[0], s.ende[1] + 150.0)
    bib.speichern(e)
    _doppelklick(fenster, neu.kennung)
    assert meldungen and meldungen[-1][0] == "Kontur nicht gefunden"
    assert fenster.ersetzen_ziel is None and fenster.knopf_bibliothek.text() == "1 Werkzeug in Bibliothek übernehmen"
    assert fenster.vorbereitet.profile == [] and fenster.vorbereitet.handkonturen == []


def test_einstellungen_aus_herkunft():
    standard = WerkzeugEinstellungen(toleranz_mm=0.5)
    e = einstellungen_aus_herkunft({"toleranz_mm": 0.8, "offset_mm": "x", "innenkonturen": True,
                                    "darstellung": "polygon", "eigene_regler": True, "fremd": 1}, standard)
    assert e.toleranz_mm == 0.8 and e.offset_mm == standard.offset_mm and e.innenkonturen
    assert e.darstellung is Darstellung.POLYGON
    assert einstellungen_aus_herkunft(None, standard) == standard


def test_werkzeug_zur_kontur(beispielbild_pfad):
    v = pipeline.vorbereiten(beispielbild_pfad)
    ergebnis = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    form = v.entzerrt.bild.shape[:2]
    assert werkzeug_zur_kontur(ergebnis.werkzeuge, ergebnis.werkzeuge[0].kontur, form) == 0
    p = kontur_abtasten(ergebnis.werkzeuge[0].kontur)
    assert p.shape[0] > 10
