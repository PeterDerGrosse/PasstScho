# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 146 Spur A-UI: Bauart Gridfinity | Flach und eingedruckte Magnete im Inspektor, Druckbett-Warnung,
Vorgaben in den Optionen, Hinweis zur Druckpause im Export-Dialog und Meldung nach dem Export in mm.

Prüfbilder (Inspektor in beiden Bauarten, Hilfe-Karte „Magnete eingedruckt“, Hell und Dunkel) nur, wenn die
Umgebungsvariable PASSTSCHO_PRUEFBILDER auf einen Ordner zeigt."""

import os
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import gui_hilfekarte as hk
from werkzeugkontur import pipeline, stil
from werkzeugkontur.bausteine import expertenmodus_anwenden
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_exportdialog import FORMATE_EINSATZ, ExportDialog
from werkzeugkontur.gui_optionen import OptionenDialog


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
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    expertenmodus_anwenden(True)                     # Gruppe „Fuß“ nur im Expertenmodus
    for g in a.gruppen.values():
        g.setAufgeklappt(True, merken=False)
    a._reiter_zeigen(0)
    QApplication.processEvents()
    yield f
    expertenmodus_anwenden(False)
    f.close()


def _drucker_waehlen(f, drucker: dr.Drucker) -> None:
    liste = tuple(f.optionen.drucker)
    if drucker.name not in [d.name for d in liste]:
        liste += (drucker,)
    f.optionen_anwenden(replace(f.optionen, drucker=liste, standard=[d.name for d in liste].index(drucker.name)))
    assert f.einsatz_ansicht.drucker.name == drucker.name


def _flach(a) -> None:
    a.auswahl_bauart.knoepfe[1].click()
    assert a.einsatz.flach


def _gezeigt(w) -> bool:
    return not w.isHidden()


# Umschalten

def test_bauart_umschalten_blendet_um_und_ist_ein_schritt(fenster):
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    assert list(a.gruppen)[0] == "bauart" and a.gruppen["bauart"].kurzfassung() == "Gridfinity"
    assert _gezeigt(a.huelle_groesse_gf) and not _gezeigt(a.huelle_flach_mass)
    assert a.gruppen["fuss"].label_titel.text() == "Fuß"
    breite, tiefe = a.einsatz.breite, a.einsatz.tiefe
    _flach(a)
    assert a.auswahl_bauart.index() == 1
    for w in (a.huelle_flach_mass, a.feld_flach_rand, a.feld_flach_hoehe, a.label_flach_bett):
        assert _gezeigt(w)
    for w in (a.huelle_groesse_gf, a.huelle_hoehe_gf, a.huelle_lippe_gf):
        assert not _gezeigt(w)
    assert a.gruppen["ueberstand"].isHidden()
    assert a.gruppen["fuss"].label_titel.text() == "Magnete"
    assert a.gruppen["bauart"].kurzfassung() == "Flach"
    b, t = a.einsatz.flach_mass_mm                    # Maß bleibt beim Wechsel nach flach
    assert (b, t) == (breite * gm.RASTER_MM - gm.SPIEL_MM, tiefe * gm.RASTER_MM - gm.SPIEL_MM)
    assert a.feld_flach_breite.value() == pytest.approx(b)
    assert "mm" in a.gruppen["groesse"].kurzfassung()
    assert a.label_masse.text().startswith("Flach ")
    # Expertenmodus aus und wieder an: Lippe bleibt bei flach aus
    expertenmodus_anwenden(False)
    expertenmodus_anwenden(True)
    assert not _gezeigt(a.huelle_lippe_gf) and a.gruppen["ueberstand"].isHidden()
    a.rueckgaengig()
    assert not a.einsatz.flach and a.auswahl_bauart.index() == 0
    assert _gezeigt(a.huelle_groesse_gf) and not a.gruppen["ueberstand"].isHidden()
    assert a.gruppen["fuss"].label_titel.text() == "Fuß"


def test_bin_mit_faechern_bleibt_gridfinity(fenster):
    a = fenster.einsatz_ansicht
    assert a.standardbin_neu({"breite": 2, "tiefe": 1, "hoehe": 3, "faecher_x": 2, "faecher_y": 1}, fragen=False)
    knopf = a.auswahl_bauart.knoepfe[1]
    assert not knopf.isEnabled() and "Fächern" in knopf.toolTip()
    assert not a.bauart_setzen(gm.BAUART_FLACH) and not a.einsatz.flach


# Eingaben

def test_mass_und_hoehe_ganze_mm_und_automatik(fenster):
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    _flach(a)
    a.schalter_groesse.setChecked(True)                # Automatik „Kontur + Rand“ (6 mm Standard)
    assert a.einsatz.groesse_automatisch and a.feld_flach_rand.isEnabled()
    a.feld_flach_rand.setValue(6.5)
    b0, t0 = a.einsatz.flach_mass_mm
    a.feld_flach_rand.setValue(10.5)                   # Rand größer: Maß wächst je Seite um 4 mm
    assert a.einsatz.flach_rand_mm == 10.5
    assert a.einsatz.flach_mass_mm == (b0 + 8.0, t0 + 8.0)
    a.feld_flach_breite.setValue(150.3)                # von Hand: Zielmaß, ganze mm aufgerundet, Automatik aus
    assert a.einsatz.flach_mass_mm[0] == 151.0 and not a.einsatz.groesse_automatisch
    assert a.feld_flach_breite.value() == 151.0 and not a.feld_flach_rand.isEnabled()
    a.feld_flach_breite.setValue(150.6)                # rundet auf denselben Wert: das Feld zeigt wieder 151
    assert a.feld_flach_breite.value() == 151.0
    a.feld_flach_tiefe.setValue(60.0)
    assert a.einsatz.flach_mass_mm == (151.0, 60.0)
    assert a.feld_flach_hoehe.value() == 0.0 and a.feld_flach_hoehe.text() == "automatisch"
    assert "tiefste Tasche" in a.label_flach_hoehe_hinweis.text()
    a.feld_flach_hoehe.setValue(17.2)
    assert a.einsatz.flach_hoehe_mm == 18.0 and "automatisch wären es" in a.label_flach_hoehe_hinweis.text()
    a.feld_flach_hoehe.setValue(0.0)
    assert a.einsatz.flach_hoehe_mm is None
    a.rueckgaengig()                                   # Höhe von Hand und zurück: ein Schritt (gleiches Feld)
    assert a.einsatz.flach_hoehe_mm is None and a.einsatz.flach_mass_mm == (151.0, 60.0)
    a.rueckgaengig()                                   # Breite und Tiefe von Hand: auch ein Schritt
    assert a.einsatz.flach_mass_mm[0] != 151.0
    for w in (a.feld_flach_breite, a.feld_flach_hoehe, a.feld_flach_rand, a.auswahl_bauart):
        assert len(w.toolTip()) <= 90


def test_druckbett_warnung_bei_flach(fenster):
    a = fenster.einsatz_ansicht
    _flach(a)
    assert "passt aufs Druckbett" in a.label_flach_bett.text()
    a.flach_werte_setzen(breite_mm=400.0)
    w = a.label_flach_bett_warnung
    assert _gezeigt(w) and not _gezeigt(a.label_flach_bett)
    assert w.text().startswith("▲ 400 × ") and "größer als das Druckbett" in w.text()
    arten = [b.art for b in a.befunde]
    assert "druckbett_flach" in arten and "druckbett" not in arten


# Magnete

def test_eingedrueckt_sperrt_schrauben_und_nennt_pause(fenster):
    a = fenster.einsatz_ansicht
    a.schalter_magnete.setChecked(True)
    a.schalter_schrauben.setChecked(True)
    assert a.auswahl_einbau.isEnabled() and a.schalter_schrauben.isEnabled()
    assert not _gezeigt(a.feld_boden_magnet) and not _gezeigt(a.label_pause)
    a.auswahl_einbau.knoepfe[1].click()
    l = a.einsatz.loecher
    assert l.magnet_art == gm.MAGNET_EINGEDRUECKT and l.schrauben and not l.schrauben_wirksam
    assert not a.schalter_schrauben.isEnabled() and "eingedruckt" in a.schalter_schrauben.toolTip()
    assert len(a.schalter_schrauben.toolTip()) <= 90
    assert not a.feld_schraube_d.isEnabled()
    assert _gezeigt(a.feld_boden_magnet) and a.feld_boden_magnet.value() == pytest.approx(0.6)
    assert "Druckpause bei 3,2 mm" in a.label_pause.text() and "derselben Seite" in a.label_pause.text()
    assert a.gruppen["fuss"].kurzfassung() == "Magnete eingedruckt · Pause 3,2 mm"
    a.feld_boden_magnet.setValue(1.0)                  # Boden 1,0: Hohlraum 1,0 … 3,4, Pause bei 3,6
    assert a.einsatz.loecher.boden_unter_magnet_mm == pytest.approx(1.0)
    assert "3,6 mm" in a.label_pause.text()
    a.auswahl_einbau.knoepfe[0].click()               # zurück: Schrauben wieder frei, Werte stehen noch
    assert a.schalter_schrauben.isEnabled() and a.schalter_schrauben.isChecked()
    assert a.einsatz.loecher.schrauben_wirksam and not _gezeigt(a.label_pause)
    a.schalter_magnete.setChecked(False)
    assert not a.auswahl_einbau.isEnabled()


def test_flach_loecher_als_feste_regel(fenster):
    a = fenster.einsatz_ansicht
    _flach(a)
    a.flach_werte_setzen(breite_mm=200.0, tiefe_mm=60.0)
    a.schalter_magnete.setChecked(True)
    a.auswahl_einbau.knoepfe[1].click()
    assert not _gezeigt(a.auswahl_muster) and _gezeigt(a.label_loecher_flach)
    n = len(em.schale(a.einsatz, a.taschen_liste).lochpositionen())
    assert n == 4 and a.label_loecher_flach.text() == "Ecken · 4 Löcher"           # nur Ecken (10.12.2026)
    assert a.gruppen["fuss"].kurzfassung() == f"{n} eingedruckt · Pause 3,2 mm"


def test_hilfekarte_an_einbau_und_boden(fenster):
    a = fenster.einsatz_ansicht
    widgets, seite = a.hilfekarte.zeilen["magnete_eingedrueckt"]
    assert a.auswahl_einbau in widgets and a.feld_boden_magnet in widgets and seite == "links"
    karte = hk.KARTEN["magnete_eingedrueckt"]
    assert "derselben Seite nach oben" in karte.satz and karte.titel == "Magnete eingedruckt"


# Vorgaben

def test_optionen_vorgabe_bauart_und_magnete_fuer_neue_einsaetze(fenster):
    f = fenster
    d = OptionenDialog(f.optionen, f)
    try:
        assert d.auswahl_bauart.currentData() == gm.BAUART_GRIDFINITY
        assert d.auswahl_magnet_art.currentData() == gm.MAGNET_OFFEN
        for auswahl, wert in ((d.auswahl_bauart, gm.BAUART_FLACH), (d.auswahl_magnet_art, gm.MAGNET_EINGEDRUECKT)):
            i = auswahl.findData(wert)
            auswahl.setCurrentIndex(i)
            auswahl.activated.emit(i)
        neu = d.ergebnis()
        assert neu.einsatz_vorgaben["bauart"] == gm.BAUART_FLACH
        assert neu.einsatz_vorgaben["loecher"]["magnet_art"] == gm.MAGNET_EINGEDRUECKT
        assert d.knopf_vorgaben_zuruecksetzen.isEnabled()
    finally:
        d.deleteLater()
    f.optionen_anwenden(neu)
    a = f.einsatz_ansicht
    assert a.neu(fragen=False)
    assert a.einsatz.flach and a.einsatz.loecher.magnet_art == gm.MAGNET_EINGEDRUECKT
    assert a.auswahl_bauart.index() == 1 and a.auswahl_einbau.index() == 1
    # Zurücksetzen stellt die Auswahl auf den eingebauten Standard
    d = OptionenDialog(f.optionen, f)
    try:
        d.rueckfrage = lambda *_a: True
        assert d.auswahl_bauart.currentData() == gm.BAUART_FLACH
        assert d.vorgaben_zuruecksetzen()
        assert d.auswahl_bauart.currentData() == gm.BAUART_GRIDFINITY
        assert d.auswahl_magnet_art.currentData() == gm.MAGNET_OFFEN
    finally:
        d.deleteLater()


def test_als_standard_setzen_mit_rand_und_eingedrueckt(fenster):
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    a = fenster.einsatz_ansicht
    _flach(a)
    a.feld_flach_rand.setValue(9.0)
    a.schalter_magnete.setChecked(True)
    a.auswahl_einbau.knoepfe[1].click()
    d = VorgabenDialog(None, a.einsatz)
    try:
        assert "flach_rand_mm" in d.felder()
        assert d.wert_labels["flach_rand"][0].text() == "9,0 mm"
        assert any("eingedruckt" in lab.text() for lab in d.wert_labels["loecher"])
    finally:
        d.deleteLater()
    a.einsatz_als_standard(fragen=False)
    assert em.einsatz_neu().flach_rand_mm == 9.0


# Nacharbeit nach Prüfung (Block 146 Spur A-UI)

def _vorgabe_flach(f) -> None:
    f.optionen_anwenden(f.optionen.mit_bauart_vorgabe(gm.BAUART_FLACH))
    assert f.einsatz_ansicht.neu(fragen=False) and f.einsatz_ansicht.einsatz.flach


@pytest.mark.parametrize("werte", [
    {"art": "voll", "breite": 2, "tiefe": 1, "hoehe": 3},
    {"breite": 2, "tiefe": 1, "hoehe": 3, "faecher_x": 2, "faecher_y": 1}])
def test_standardbin_bleibt_gridfinity_trotz_vorgabe_flach(fenster, werte):
    """M1: Die Vorgabe „flach“ wirkt über `neu()`; ein Standard-Bin ist trotzdem Gridfinity, auch im JSON."""
    _vorgabe_flach(fenster)
    a = fenster.einsatz_ansicht
    assert a.standardbin_neu(werte, fragen=False)
    assert a.einsatz.bauart == gm.BAUART_GRIDFINITY and not a.einsatz.flach
    assert a.einsatz.nach_json().get("bauart", gm.BAUART_GRIDFINITY) == gm.BAUART_GRIDFINITY
    assert (a.einsatz.breite, a.einsatz.tiefe, a.einsatz.hoehe) == (2, 1, 3)
    assert a.auswahl_bauart.index() == 0


def test_klick_auf_gewaehlte_bauart_aendert_nichts(fenster):
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    vorher = a.einsatz.nach_json()
    assert not a._bauart_feld(gm.BAUART_GRIDFINITY) and a.einsatz.nach_json() == vorher
    _flach(a)
    vorher = a.einsatz.nach_json()
    assert not a._bauart_feld(gm.BAUART_FLACH) and a.einsatz.nach_json() == vorher


def test_hoehe_flach_mit_pfeilen_bis_automatik(fenster):
    """M2: Pfeil runter von 10 mm gibt die Automatik, aus der Automatik nach oben 10 mm."""
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    _flach(a)
    a.feld_flach_hoehe.setValue(gm.FLACH_MIN_MM)
    assert a.einsatz.flach_hoehe_mm == gm.FLACH_MIN_MM
    a.feld_flach_hoehe.stepDown()
    assert a.einsatz.flach_hoehe_mm is None
    assert a.feld_flach_hoehe.value() == 0.0 and a.feld_flach_hoehe.text() == "automatisch"
    a.feld_flach_hoehe.stepUp()
    assert a.einsatz.flach_hoehe_mm == gm.FLACH_MIN_MM and a.feld_flach_hoehe.value() == gm.FLACH_MIN_MM
    a.feld_flach_hoehe.setValue(4.0)                   # eingetippt unter 10 mm bei fester Höhe: Automatik
    assert a.einsatz.flach_hoehe_mm is None


def test_wechsel_nach_flach_behaelt_mass(fenster):
    """S1: Nach flach bleibt das Maß als Zielmaß, die nächste Änderung springt nicht auf „Kontur + Rand“."""
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    a.schalter_groesse.setChecked(True)
    assert a.einsatz.groesse_automatisch
    _flach(a)
    mass = a.einsatz.flach_mass_mm
    assert not a.einsatz.groesse_automatisch and not a.schalter_groesse.isChecked()
    a.hinzufuegen("stab")                              # nächste Änderung an den Werkzeugen
    assert a.einsatz.flach_mass_mm == mass
    a.rueckgaengig()
    a.rueckgaengig()
    assert not a.einsatz.flach and a.einsatz.groesse_automatisch


def test_optionen_standard_erneut_waehlen_ist_keine_eigene_vorgabe(fenster):
    f = fenster
    d = OptionenDialog(f.optionen, f)
    try:
        for auswahl in (d.auswahl_bauart, d.auswahl_magnet_art):
            auswahl.activated.emit(auswahl.currentIndex())     # Standard noch einmal gewählt
        assert d.ergebnis().einsatz_vorgaben == {} and not d.knopf_vorgaben_zuruecksetzen.isEnabled()
        i = d.auswahl_bauart.findData(gm.BAUART_FLACH)
        d.auswahl_bauart.setCurrentIndex(i)
        d.auswahl_bauart.activated.emit(i)
        assert d.ergebnis().einsatz_vorgaben == {"bauart": gm.BAUART_FLACH}
        i = d.auswahl_bauart.findData(gm.BAUART_GRIDFINITY)
        d.auswahl_bauart.setCurrentIndex(i)
        d.auswahl_bauart.activated.emit(i)              # zurück zum Standard: Eintrag fällt weg
        assert d.ergebnis().einsatz_vorgaben == {} and not d.knopf_vorgaben_zuruecksetzen.isEnabled()
        assert "Expertenmodus" in d.auswahl_magnet_art.toolTip() and len(d.auswahl_magnet_art.toolTip()) <= 90
    finally:
        d.deleteLater()


def test_als_standard_setzen_rand_nur_bei_flach(fenster):
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    d = VorgabenDialog(None, a.einsatz)
    try:
        assert "flach_rand" not in d.kaestchen and "flach_rand_mm" not in d.felder()
    finally:
        d.deleteLater()
    _flach(a)
    d = VorgabenDialog(None, a.einsatz)
    try:
        assert "flach_rand" in d.kaestchen and "flach_rand_mm" in d.felder()
    finally:
        d.deleteLater()


# Export

def test_exporthinweis_mit_pause_prusa_und_bambu(fenster, tmp_path, export_wahl):
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    aufrufe: list = []
    export_wahl(tmp_path / "aus" / "ohne", formate={"json"}, aufrufe=aufrufe)
    a.exportieren(befunde_fragen=False)
    assert "hinweise" not in aufrufe[-1]                 # ohne eingedruckte Magnete kein Hinweis
    a.schalter_magnete.setChecked(True)
    a.auswahl_einbau.knoepfe[1].click()
    assert "von Hand" in a.export_pause_hinweis() and "Bambu Studio" in a.export_pause_hinweis()   # H2D
    for bauart in (gm.BAUART_GRIDFINITY, gm.BAUART_FLACH):
        a.bauart_setzen(bauart)
        for drucker in (dr.PRUSA_MK3S, dr.H2D_EIN):
            _drucker_waehlen(fenster, drucker)
            aufrufe.clear()
            ziel = tmp_path / "aus" / f"{bauart}_{drucker.name}"
            export_wahl(ziel, formate={"3mf"}, aufrufe=aufrufe)
            pfade = a.exportieren(befunde_fragen=False)
            hinweis = aufrufe[-1]["hinweise"][0]
            assert "3,2 mm" in hinweis
            if drucker is dr.H2D_EIN:
                assert "von Hand" in hinweis and drucken.pausen_lesen(pfade[0]) == []
            else:                                        # Höhe im Hinweis = Pause in der Datei
                assert drucken.pausen_lesen(pfade[0]) == [(3.2, "Magnete einlegen")]
    dialog = ExportDialog(None, "Export", FORMATE_EINSATZ, tmp_path / "x", hinweise=[hinweis, ""])
    try:
        assert [h.text() for h in dialog.label_hinweise] == [hinweis]
    finally:
        dialog.deleteLater()


def test_meldung_nach_dem_export_flach_in_mm(fenster, tmp_path, export_wahl):
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    _flach(a)
    a.flach_werte_setzen(breite_mm=120.0, tiefe_mm=40.0, hoehe_mm=16.0)
    export_wahl(tmp_path / "aus" / "flach", formate={"stl"})
    assert a.exportieren(befunde_fragen=False)
    assert a.letzte_meldung.startswith("Einsatz flach 120 × 40 mm, 16 mm hoch"), a.letzte_meldung


# Prüfbilder

@pytest.mark.skipif(not os.environ.get("PASSTSCHO_PRUEFBILDER"), reason="nur mit PASSTSCHO_PRUEFBILDER")
def test_pruefbilder(fenster):
    f = fenster
    a = f.einsatz_ansicht
    ziel = Path(os.environ["PASSTSCHO_PRUEFBILDER"])
    ziel.mkdir(parents=True, exist_ok=True)
    a.hinzufuegen("stab")
    a.schalter_magnete.setChecked(True)
    for schluessel, g in a.gruppen.items():
        g.setAufgeklappt(schluessel in ("bauart", "groesse", "fuss"), merken=False)
    try:
        for bauart in (gm.BAUART_GRIDFINITY, gm.BAUART_FLACH):
            a.bauart_setzen(bauart)
            if bauart == gm.BAUART_FLACH:
                a.auswahl_einbau.knoepfe[1].click()
                a.schalter_groesse.setChecked(True)
            for modus in (stil.MODUS_DUNKEL, stil.MODUS_HELL):
                f.farbmodus_anwenden(modus)
                a._reiter_zeigen(0)
                QApplication.processEvents()
                a.inspektor.scroll.verticalScrollBar().setValue(0)
                QApplication.processEvents()
                assert a.inspektor.grab().save(str(ziel / f"inspektor_{bauart}_{modus}.png"))
                assert f.grab().save(str(ziel / f"fenster_{bauart}_{modus}.png"))
        # Bett zu klein
        a.flach_werte_setzen(breite_mm=340.0)
        a._reiter_zeigen(0)
        QApplication.processEvents()
        assert a.inspektor.grab().save(str(ziel / "inspektor_flach_bett.png"))
        # Hilfe-Karte in drei Phasen und als Fenster in beiden Farbmodi
        karte = hk.KARTEN["magnete_eingedrueckt"]
        for phase in (0.2, 0.45, 0.8):
            bild = QImage(hk.GRAFIK_BREITE * 2, hk.GRAFIK_HOEHE * 2, QImage.Format_ARGB32)
            bild.fill(hk._farbe("grund"))
            p = QPainter(bild)
            try:
                p.setRenderHint(QPainter.Antialiasing)
                p.scale(2, 2)
                karte.zeichnen(p, phase)
            finally:
                p.end()
            assert bild.save(str(ziel / f"karte_magnete_eingedrueckt_{int(phase * 100):02d}.png"))
        for modus in (stil.MODUS_DUNKEL, stil.MODUS_HELL):
            f.farbmodus_anwenden(modus)
            fenster_karte = hk.KartenFenster()
            fenster_karte.zeigen_fuer("magnete_eingedrueckt")
            QApplication.processEvents()
            assert fenster_karte.grab().save(str(ziel / f"karte_fenster_{modus}.png"))
            fenster_karte.close()
            fenster_karte.deleteLater()
    finally:
        f.farbmodus_anwenden(stil.MODUS_DUNKEL)
