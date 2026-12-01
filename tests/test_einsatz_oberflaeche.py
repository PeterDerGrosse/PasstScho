# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 116: Oberfläche des Einsatzes (Lastenheft 3.12, UI8). Aktionsleiste, Export-Dialog, Inspektor mit den Reitern
„Einsatz“ und „Auswahl“, senkrechte Zeichenleiste, Kopf der 3D-Vorschau."""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton

from werkzeugkontur import bausteine
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gui_einsatz
from werkzeugkontur import gui_exportdialog as ged
from werkzeugkontur import pipeline
from werkzeugkontur.bausteine import Gruppe, inhalt_breite_ok
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    a.hoehe_abfrage = lambda _e: pytest.fail("Höhenabfrage unerwartet")
    app.processEvents()
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster):
    return fenster.einsatz_ansicht


def _bin(a, x=2, y=2):
    """Standard-Bin 3 × 2 mit x × y Fächern."""
    assert a.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": x, "faecher_y": y}, fragen=False)
    QApplication.processEvents()
    return a.einsatz.faecher


def _feste_groesse(a, breite=4, tiefe=3):
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", breite)
    a.eigenschaft_setzen("tiefe", tiefe)


# Aktionsleiste und Export

def test_aktionsleiste_und_mindestbreite(fenster, ansicht, app):
    a = ansicht
    links = [a.aktionsleiste.links().itemAt(i).widget() for i in range(a.aktionsleiste.links().count())]
    rechts = [a.aktionsleiste.rechts().itemAt(i).widget() for i in range(a.aktionsleiste.rechts().count())]
    for k in (a.knopf_neu, a.knopf_oeffnen, a.knopf_speichern, a.knopf_importieren, a.knopf_standardbin,
              a.label_datei):
        assert k in links
    knoepfe = [w for w in rechts if w.objectName() != "trenner" and not w.inherits("QFrame")]
    assert knoepfe == [a.schalter_vorschau, a.knopf_drucken, a.knopf_export]   # Block 130: 3D-Vorschau vor Drucken
    assert a.knopf_export.property("rolle") == "haupt"
    for weg in ("knopf_pdf", "knopf_kopie", "schalter_slicer"):
        assert not hasattr(a, weg)
    assert fenster.minimumSizeHint().width() <= 1280                 # früher 1460 px wegen zwölf Knöpfen


def test_export_nur_gewaehlte_formate_mit_punkt_im_namen(ansicht, tmp_path, export_wahl):
    """Die Schreiber bekommen fertige Pfade je Format: ein Punkt im Namen bleibt, nur Gewähltes entsteht."""
    a = ansicht
    a.hinzufuegen("klotz")
    export_wahl(tmp_path / "Ziel" / "Zange 1.5", formate={"dxf", "svg", "json"})
    pfade = a.exportieren()
    assert [p.name for p in pfade] == ["Zange 1.5.dxf", "Zange 1.5.svg", "Zange 1.5.json"]
    assert all(p.exists() for p in pfade) and sorted(x.name for x in (tmp_path / "Ziel").iterdir()) == sorted(
        p.name for p in pfade)
    assert em.laden(pfade[2]).name == a.einsatz.name and "Kopie" in a.letzte_meldung


def test_export_dialog_sperrt_einsatzdatei_im_ordner_einsaetze(fenster, ansicht, tmp_path, monkeypatch):
    a = ansicht
    a.hinzufuegen("klotz")
    gesehen = {}

    def fragen(parent, titel, formate, ziel, optionen=(), merk_schluessel="", merker=None, **weitere):
        d = ged.ExportDialog(parent, titel, formate, ziel, optionen, merk_schluessel, merker, **weitere)
        gesehen["standard"] = d.grund()
        d.haekchen["json"].setChecked(True)
        gesehen["json_innen"] = d.grund()
        d.feld_ordner.setText(str(tmp_path / "aussen"))
        gesehen["json_aussen"] = d.grund()
        gesehen["slicer"] = d.option_haekchen["slicer"].isChecked()
        gesehen["merker"] = merker
        gesehen["schluessel"] = merk_schluessel
        d.deleteLater()
        return None
    monkeypatch.setattr(ged, "export_fragen", fragen)
    assert a.exportieren() == []
    assert gesehen["standard"] is None                               # Ziel im Ordner Einsätze, JSON aus
    assert "Ordner Einsätze" in gesehen["json_innen"]
    assert gesehen["json_aussen"] is None and gesehen["slicer"] is True
    assert gesehen["merker"] is fenster.extra["export"] and gesehen["schluessel"] == "export_einsatz"


def test_rechtsklick_pdf_und_kopie_oeffnen_den_dialog(ansicht, tmp_path, export_wahl):
    a = ansicht
    a.hinzufuegen("klotz")
    aufrufe = []
    export_wahl(tmp_path / "aussen" / "Kopie", aufrufe=aufrufe)
    a.aktion_kopie.trigger()
    assert aufrufe[-1]["formate_start"] == {"json"} and (tmp_path / "aussen" / "Kopie.json").exists()
    a.aktion_pdf.trigger()
    assert aufrufe[-1]["formate_start"] == {"pdf"} and (tmp_path / "aussen" / "Kopie_1zu1.pdf").exists()


# Inspektor

def _alle_seiten(a):
    yield "einsatz", lambda: a._reiter_zeigen(0)
    for art in ("nichts", "werkzeug", "oeffnung", "mulde", "form", "zone", "linie", "text", "code", "wand", "fach"):
        def zeigen(art=art):
            a._reiter_zeigen(1)
            a._auswahl_seite_setzen(art)
        yield art, zeigen


def test_inspektor_passt_in_380_px(ansicht, app):
    a = ansicht
    _feste_groesse(a)
    a.hinzufuegen("stab")
    a.einsatz.schrift = em.SCHRIFT_ERHABEN                          # Höhe und Kästchen statt Tiefe
    a.text_anlegen((0.0, -40.0))
    for name, zeigen in _alle_seiten(a):
        zeigen()
        app.processEvents()
        assert inhalt_breite_ok(a.inspektor), name
    _bin(a, 2, 2)
    a._reiter_zeigen(0)
    app.processEvents()
    assert a.faecher_panel.isVisibleTo(a.inspektor) and inhalt_breite_ok(a.inspektor)


def test_reiter_folgt_der_auswahl(ansicht, app):
    a = ansicht
    _feste_groesse(a)
    reiter = a.inspektor_reiter
    assert reiter.index() == 0 and reiter.knoepfe[1].text() == "Auswahl · nichts gewählt"
    id = a.hinzufuegen("stab")
    assert reiter.index() == 1 and a.seite_auswahl.isVisible() and not a.seite_einsatz.isVisible()
    assert reiter.knoepfe[1].text() == "Auswahl · Werkzeug" and a.auswahl_seiten["werkzeug"].isVisible()
    assert a.feld_x.isVisible() and a.knopf_standard.isVisible() and a.knopf_als_standard.isVisible()
    reiter.knoepfe[0].click()                                        # selbst auf „Einsatz“
    assert a.seite_einsatz.isVisible()
    a.feld_x.setValue(5.0)                                           # Felder neu gefüllt, Auswahl gleich
    assert reiter.index() == 0
    a.form_anlegen(em.FORM_KREIS, (0.0, 0.0), 10.0)
    assert reiter.index() == 1 and reiter.knoepfe[1].text() == "Auswahl · Form"
    assert a.schalter_form_gleich.isVisibleTo(a.window())
    a.waehlen(id)
    assert reiter.knoepfe[1].text() == "Auswahl · Werkzeug"
    a.waehlen(None)
    assert reiter.index() == 0 and a.seite_einsatz.isVisible()
    assert reiter.knoepfe[1].text() == "Auswahl · nichts gewählt"


def test_faechergruppe_klappt_bei_faechern_auf(ansicht, app):
    a = ansicht
    g = a.gruppen["faecher"]
    g.setAufgeklappt(False)
    assert not g.aufgeklappt and not a.label_keine_faecher.isHidden() and g.kurzfassung() == "keine Fächer"
    plan = _bin(a, 2, 3)
    a._reiter_zeigen(0)
    app.processEvents()
    assert g.aufgeklappt and bausteine.gruppen_zustand.get("einsatz.faecher") is False   # nicht gemerkt
    assert a.faecher_panel.isVisible() and a.label_keine_faecher.isHidden()
    assert g.kurzfassung() == "6 Fächer"
    a.wand_waehlen(plan.waende()[0].id)
    assert a.inspektor_reiter.knoepfe[1].text() == "Auswahl · Wand" and a.knopf_wand_lage.isVisible()
    assert a.knopf_wand_entfernen.isVisible() and a.knopf_wand_entfernen.isEnabled()


def test_kurzfassungen_der_gruppen(ansicht):
    a = ansicht
    _feste_groesse(a, 3, 2)
    g = a.gruppen
    assert g["groesse"].kurzfassung() == "3 × 2 · Höhe automatisch"
    assert g["ueberstand"].kurzfassung() == "kein Überstand"
    a.hinzufuegen("klotz")
    assert g["werkzeuge"].kurzfassung() == "1"
    assert g["anzeige"].kurzfassung().startswith("Druckbett ") and "Fotos 50 %" in g["anzeige"].kurzfassung()


def test_funktionskarte_erreichbar(ansicht, app):
    """Abnahme 116: jedes Feld der Funktionskarte Einsatz ist über Reiter und Gruppe erreichbar."""
    a = ansicht
    fenster = a.window()
    einsatz = [a.feld_name, a.feld_breite, a.feld_tiefe, a.schalter_groesse, a.knopf_anordnen, a.feld_hoehe,
               a.schalter_lippe, a.schalter_magnete, a.feld_magnet_d, a.feld_magnet_t, a.schalter_schrauben,
               a.feld_schraube_d, a.feld_schraube_t, a.auswahl_muster, a.feld_boden, a.schalter_boden_sparen,
               a.feld_taschentiefe, a.feld_offset, a.feld_fase, a.feld_steg, a.auswahl_farbboden,
               a.feld_farbschicht, a.feld_spiel, a.knopf_zapfen_auto, *a.felder_ueberstand.values(),
               *a.auswahl_unterseite.values(),
               a.label_druckbett, a.schalter_bilder, a.regler_deckkraft, a.auswahl_schrift,
               a.schalter_label_separat, a.tabelle]
    for w in einsatz:
        a._reiter_zeigen(0)
        gruppe = next(g for g in a.gruppen.values() if g.isAncestorOf(w))
        gruppe.setAufgeklappt(True, merken=False)
        assert w.isVisibleTo(fenster), w.accessibleName() or w.objectName()
    seiten = {"werkzeug": [a.feld_x, a.feld_y, a.feld_drehung, a.knopf_links, a.knopf_rechts, a.knopf_spiegeln,
                           a.knopf_duplizieren, a.knopf_entfernen, a.knopf_standard, a.knopf_als_standard,
                           a.feld_wz_tiefe, a.feld_wz_offset],
              "oeffnung": [a.feld_oeffnung_fase, a.knopf_oeffnung_standard],
              "mulde": [a.feld_mulde_breite, a.feld_mulde_laenge, a.feld_mulde_winkel, a.feld_mulde_tiefe,
                        a.knopf_mulde_tiefe, a.feld_mulde_rundung, a.knopf_mulde_entfernen],
              "form": [a.feld_form_breite, a.feld_form_laenge, a.feld_form_radius, a.schalter_form_gleich,
                       a.feld_form_drehung, a.feld_form_hoehe, a.knopf_form_entfernen],
              "zone": [a.feld_zone_hoehe, a.knopf_zone_entfernen, a.knopf_linie_entfernen],
              "text": [a.feld_text, a.feld_text_hoehe, a.feld_text_drehung, a.auswahl_text_schrift,
                       a.knopf_text_entfernen],
              "wand": [a.knopf_wand_lage, a.knopf_wand_entfernen]}
    for art, liste in seiten.items():
        a._reiter_zeigen(1)
        a._auswahl_seite_setzen(art)
        for w in liste:
            assert w.isVisibleTo(fenster), (art, w.accessibleName() or w.text())
    # Code: die Seite zeigt den Code-Abschnitt, sobald ein Code gewählt ist
    _feste_groesse(a)
    a.hinzufuegen("stab")
    a.code_anlegen((0.0, -25.0))
    for w in (a.feld_code_kante, a.kaestchen_code_auto, a.feld_code_drehung, a.knopf_code_entfernen,
              *a.code_kaestchen.values()):
        assert w.isVisibleTo(fenster)
    for w in (a.knopf_mulde, a.knopf_raster, a.knopf_linie, a.knopf_text, a.knopf_code, *a.knoepfe_form.values(),
              a.knopf_ansicht_2d, a.vorschau.knopf_zuruecksetzen, a.schalter_vorschau):
        assert w.isVisibleTo(fenster)


# Zeichenleiste

def test_zeichenleiste_exklusiv_mit_zweitem_klick_und_esc(ansicht, app):
    a = ansicht
    v = a.draufsicht
    _feste_groesse(a)
    leiste = a.zeichenleiste
    knoepfe = [a.knopf_auswahl, a.knopf_mulde, *a.knoepfe_form.values(), a.knopf_raster, a.knopf_linie,
               a.knopf_text, a.knopf_code, a.knopf_zapfen]
    assert leiste.knoepfe == knoepfe and all(isinstance(k, QToolButton) for k in knoepfe)
    assert [k.text() for k in knoepfe] == ["Auswahl", "Griffmulde", "Kreis", "Rechteck", "Langloch", "Sechskant",
                                           "Raster …", "Schnitt", "Text", "Code", "Zapfen"]
    assert leiste.gruppe.exclusive() and not a.knopf_raster.isCheckable() and a.knopf_auswahl.isChecked()
    a.knopf_mulde.click()
    assert v.mulden_modus and a.knopf_mulde.isChecked() and not a.knopf_auswahl.isChecked()
    a.knoepfe_form[em.FORM_KREIS].click()
    assert v.form_modus == em.FORM_KREIS and not v.mulden_modus and not a.knopf_mulde.isChecked()
    a.knoepfe_form[em.FORM_KREIS].click()                            # zweiter Klick: aus
    assert v.form_modus is None and a.knopf_auswahl.isChecked()
    a.knopf_code.click()
    a.knopf_text.click()                                             # wechselt herüber
    assert v.text_modus and v.text_art == em.BESCHRIFTUNG_TEXT and a.knopf_text.isChecked()
    assert not a.knopf_code.isChecked()
    QTest.keyClick(v, Qt.Key_Escape)
    assert not v.text_modus and a.knopf_auswahl.isChecked() and not a.knopf_text.isChecked()
    a.knopf_linie.click()
    a.knopf_auswahl.click()                                          # Auswahl beendet jedes Werkzeug
    assert not v.linien_modus and a.knopf_auswahl.isChecked()
    _bin(a, 2, 1)                                                     # Wandmodus (Gruppe Fächer): kein Knopf gewählt
    a.knoepfe_wand["x"].setChecked(True)
    assert v.wand_modus is not None and leiste.gruppe.checkedButton() is None
    a.knoepfe_wand["x"].setChecked(False)
    assert a.knopf_auswahl.isChecked()


def test_leiste_kompakt_bei_wenig_hoehe(fenster, ansicht, app):
    a = ansicht
    leiste = a.zeichenleiste
    assert not leiste.kompakt
    unten = leiste.geometry().bottom()
    assert unten < a.draufsicht.height()
    fenster.resize(1280, 720)
    app.processEvents()
    assert leiste.kompakt and leiste.geometry().bottom() < a.draufsicht.height()
    a.hinzufuegen("stab")                                            # Legende unten links erscheint
    app.processEvents()
    assert a.draufsicht.legende.isVisible()
    assert leiste.geometry().bottom() < a.draufsicht.legende.geometry().top()
    # eingepasst: der Bin liegt rechts der Leiste
    links = a.draufsicht.mapFromScene(a.draufsicht.rahmen.topLeft()).x()
    assert links > leiste.geometry().right()


# 3D-Kopf

def test_schalter_in_der_leiste_gibt_der_draufsicht_die_breite(ansicht, app):
    """Block 130: Der Schalter steht in der Aktionsleiste; aus blendet die ganze Vorschau-Spalte aus, die Draufsicht
    bekommt die volle Breite, ein meldet den Zustand (je Rechner gespeichert) und stellt 3 : 2 wieder her."""
    a = ansicht
    gemeldet = []
    a.vorschau_3d_geaendert.connect(gemeldet.append)
    assert a.schalter_vorschau.parent() is not a.vorschau_feld
    assert a.aktionsleiste.isAncestorOf(a.schalter_vorschau)
    breite_vorher = a.draufsicht.width()
    assert a.vorschau_feld.isVisible()
    a.schalter_vorschau.setChecked(False)
    app.processEvents()
    assert not a.vorschau_feld.isVisible() and not a.vorschau.isVisible()
    assert a.draufsicht.width() > breite_vorher + 100
    a.schalter_vorschau.setChecked(True)
    app.processEvents()
    assert a.vorschau_feld.isVisible() and a.vorschau.isVisible()
    links, rechts = a.teiler.sizes()
    assert links / (links + rechts) == pytest.approx(0.6, abs=0.05)
    assert gemeldet == [False, True]
    a.vorschau_3d_setzen(False)                      # aus den Optionen: ohne Meldung
    assert not a.vorschau_feld.isVisible() and not a.schalter_vorschau.isChecked() and gemeldet == [False, True]


# Review 116

def _zeile_klicken(a, zeile, knopf=Qt.LeftButton):
    t = a.tabelle
    punkt = t.visualItemRect(t.item(zeile, 0)).center()
    QTest.mouseClick(t.viewport(), knopf, Qt.NoModifier, punkt)
    QApplication.processEvents()


def test_auswahl_aus_der_tabelle_behaelt_reiter_und_tastatur(fenster, ansicht, app):
    a = ansicht
    erster = a.hinzufuegen("klotz")
    zweiter = a.hinzufuegen("stab")
    a.waehlen(None)
    a._reiter_zeigen(0)
    a.gruppen["werkzeuge"].setAufgeklappt(True, merken=False)
    a.inspektor.scroll.ensureWidgetVisible(a.tabelle)
    QApplication.processEvents()
    zeile = next(r for r in range(a.tabelle.rowCount()) if a.tabelle.item(r, 0).data(gui_einsatz.ROLLE_ID) == erster)
    a.tabelle.setFocus()
    _zeile_klicken(a, zeile)
    assert a.gewaehlt == erster
    assert a.inspektor_reiter.index() == 0 and a.tabelle.isVisible()
    assert a.tabelle.hasFocus() or a.isAncestorOf(QApplication.focusWidget())
    QTest.keyClick(a.tabelle, Qt.Key_Delete)
    QApplication.processEvents()
    assert [p.id for p in a.einsatz.werkzeuge] == [zweiter]
    # Rechtsklick auf eine nicht gewählte Zeile: Reiter bleibt, das Menü gilt dieser Zeile
    a.waehlen(None)
    a._reiter_zeigen(0)
    QApplication.processEvents()
    gezeigt = []
    a.menue_abfrage = lambda texte: gezeigt.append(texte) or None
    _zeile_klicken(a, 0, Qt.RightButton)
    a.tabelle.customContextMenuRequested.emit(a.tabelle.visualItemRect(a.tabelle.item(0, 0)).center())
    assert a.inspektor_reiter.index() == 0 and a.tabelle.isVisible() and gezeigt


def test_reiterwechsel_nimmt_den_fokus_nicht_mit(ansicht, app):
    a = ansicht
    pid = a.hinzufuegen("klotz")
    a.waehlen(None)
    a._reiter_zeigen(0)
    a.gruppen["taschen"].setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    a.feld_offset.setFocus()
    QApplication.processEvents()
    a.waehlen(pid)                                    # Reiter springt auf „Auswahl“
    assert a.inspektor_reiter.index() == 1
    assert a.draufsicht.hasFocus()


def test_rechtsklick_wege_merken_eigenen_schluessel(fenster, ansicht, tmp_path, monkeypatch):
    a = ansicht
    a.hinzufuegen("klotz")
    a.rueckfrage = lambda *_a: pytest.fail("PDF per Rechtsklick fragt nicht nach Befunden")
    starts = []

    def fragen(parent, titel, formate, ziel, optionen=(), merk_schluessel="", merker=None, **weitere):
        d = ged.ExportDialog(parent, titel, formate, ziel, optionen, merk_schluessel, merker, **weitere)
        starts.append((merk_schluessel, d.feld_ordner.text(), d.grund()))
        d.feld_ordner.setText(str(tmp_path / "anders"))
        d.accept()
        wahl = d.wahl()
        d.deleteLater()
        return wahl
    monkeypatch.setattr(ged, "export_fragen", fragen)
    merker = fenster.extra["export"]
    merker.pop(gui_einsatz.EXPORT_MERKER, None)
    a.pdf_exportieren()
    a.kopie_exportieren()
    assert gui_einsatz.EXPORT_MERKER not in merker               # „Exportieren …“ bleibt unberührt
    assert merker[gui_einsatz.EXPORT_MERKER_PDF]["formate"] == ["pdf"]
    assert merker[gui_einsatz.EXPORT_MERKER_KOPIE]["formate"] == ["json"]
    schluessel, ordner, grund = starts[1]
    assert schluessel == gui_einsatz.EXPORT_MERKER_KOPIE and grund is None    # Kopie startet außerhalb, nicht gesperrt
    assert not ordner.startswith(str(a.einsatzordner()))


def test_fehler_bei_pdf_und_json_bricht_den_rest_nicht_ab(ansicht, tmp_path, export_wahl, monkeypatch):
    a = ansicht
    a.hinzufuegen("klotz")
    monkeypatch.setattr(a, "_pdf_schreiben", lambda ziel: (_ for _ in ()).throw(PermissionError("PDF ist offen")))
    monkeypatch.setattr(em, "speichern", lambda *_a: (_ for _ in ()).throw(PermissionError("gesperrt")))
    gemeldet = []
    monkeypatch.setattr(a, "_melden", gemeldet.append)
    export_wahl(tmp_path / "aus" / "Teil", formate={"stl", "dxf", "pdf", "json"})
    pfade = a.exportieren()
    assert [p.suffix for p in pfade] == [".stl", ".dxf"]
    assert "PDF nicht geschrieben: PDF ist offen" in gemeldet[-1]
    assert "Einsatz-Datei nicht geschrieben: gesperrt" in gemeldet[-1]


def test_nur_step_ohne_ergebnis_meldet_keine_leere_liste(ansicht, tmp_path, export_wahl, monkeypatch):
    a = ansicht
    a.hinzufuegen("klotz")
    monkeypatch.setattr(a, "_step_exportieren", lambda ziel: (None, "STEP gesperrt."))
    gemeldet = []
    monkeypatch.setattr(a, "_melden", gemeldet.append)
    export_wahl(tmp_path / "aus" / "Teil", formate={"step"})
    assert a.exportieren() == []
    assert "Einsatz exportiert: " not in gemeldet[-1] and gemeldet[-1].startswith("Nichts exportiert.")
