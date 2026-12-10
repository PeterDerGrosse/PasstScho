# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 140 Spur C: Gruppe „Farben“ im Reiter „Einsatz“. Kopplung mit „Taschen“, „Beschriftung“ und den Optionen in
beide Richtungen, Kurzfassung, Sperren bei einfarbigem Drucker, „alle an“ / „alle aus“ in einem Verlaufsschritt.

Prüfbilder (Inspektor mit offener Gruppe in Hell und Dunkel, zwei- und einfarbiger Drucker) nur, wenn die
Umgebungsvariable PASSTSCHO_PRUEFBILDER auf einen Ordner zeigt."""

import os
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher_elemente as fe
from werkzeugkontur import pipeline, stil
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_einsatz_farben import farbe_filament
from werkzeugkontur.gui_optionen import OptionenDialog
from werkzeugkontur.netzdatei import FARBE_GRUND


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
    a.gruppen["farben"].setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    assert a.drucker.zweifarbig
    yield f
    f.close()


def _drucker_waehlen(f, drucker: dr.Drucker) -> None:
    """Standarddrucker über die Optionen wechseln, wie der Optionen-Dialog es tut."""
    liste = tuple(f.optionen.drucker)
    if drucker.name not in [d.name for d in liste]:
        liste += (drucker,)
    f.optionen_anwenden(replace(f.optionen, drucker=liste, standard=[d.name for d in liste].index(drucker.name)))
    assert f.einsatz_ansicht.drucker.name == drucker.name


def _waehlen(auswahl, daten) -> None:
    """Eintrag wie der Nutzer wählen (setCurrentIndex sendet kein `activated`)."""
    i = auswahl.findData(daten)
    auswahl.setCurrentIndex(i)
    auswahl.activated.emit(i)


def test_gruppe_direkt_unter_groesse_und_hoehe(fenster):
    a = fenster.einsatz_ansicht
    assert list(a.gruppen)[:4] == ["bauart", "groesse", "farben", "fuss"]      # Bauart oben (Block 146)
    layout = a.seite_einsatz.layout()
    assert layout.indexOf(a.gruppen["farben"]) == layout.indexOf(a.gruppen["groesse"]) + 1
    assert a.gruppen["farben"].label_titel.text() == "Farben"


def test_farbflaechen_aus_den_anzeigefarben(fenster):
    a = fenster.einsatz_ansicht
    b = a.farben
    assert farbe_filament(1).getRgbF()[:3] == pytest.approx(FARBE_GRUND[:3], abs=0.01)
    assert farbe_filament(2).name().upper() == "#E88A2B"
    for modus in (stil.MODUS_HELL, stil.MODUS_DUNKEL):
        fenster.farbmodus_anwenden(modus)
        for nummer in (1, 2):
            bild = b.flaechen[nummer].grab().toImage()
            mitte = bild.pixelColor(bild.width() // 2, bild.height() // 2)
            assert mitte.name() == farbe_filament(nummer).name()          # Füllung in beiden Modi gleich
    assert stil.modus() == stil.MODUS_DUNKEL


def test_farbboden_von_farben_nach_taschen_und_optionen(fenster):
    f = fenster
    a = f.einsatz_ansicht
    meldungen = []
    a.farbboden_geaendert.connect(lambda *w: meldungen.append(w))
    _waehlen(a.farben.auswahl_farbboden, em.BODEN_EINLAGE)
    assert len(meldungen) == 1
    assert a.auswahl_farbboden.art() == em.BODEN_EINLAGE and f.optionen.boden_einlage and a.einsatz.boden_einlage
    a.farben.feld_farbschicht.setValue(0.8)
    assert a.feld_farbschicht.value() == pytest.approx(0.8) and f.optionen.farbschicht_mm == pytest.approx(0.8)
    a.farben.feld_spiel.setValue(0.2)
    assert a.feld_spiel.value() == pytest.approx(0.2) and f.optionen.einlage_spiel_mm == pytest.approx(0.2)
    assert len(meldungen) == 3                                             # je Änderung eine Meldung, keine Schleife
    assert a.farben.feld_spiel.isEnabled() and a.knopf_zapfen_auto.isEnabled()
    assert not a.verlauf.rueckgaengig_moeglich                             # Einstellung, kein Verlaufsschritt


def test_farbboden_von_taschen_nach_farben(fenster):
    a = fenster.einsatz_ansicht
    _waehlen(a.auswahl_farbboden, em.BODEN_ZWEIFARBIG)
    assert a.farben.auswahl_farbboden.art() == em.BODEN_ZWEIFARBIG
    a.feld_farbschicht.setValue(1.0)
    assert a.farben.feld_farbschicht.value() == pytest.approx(1.0)
    a.feld_spiel.setValue(0.3)
    assert a.farben.feld_spiel.value() == pytest.approx(0.3)
    assert not a.farben.feld_spiel.isEnabled()                            # Spiel nur bei Einlage oder Label separat
    assert a.farben.feld_spiel.toolTip() == a.feld_spiel.toolTip()


def test_optionen_aendern_kommt_in_der_gruppe_an(fenster):
    f = fenster
    a = f.einsatz_ansicht
    f.optionen_anwenden(replace(f.optionen.mit_bodenart(em.BODEN_EINLAGE), farbschicht_mm=1.2, einlage_spiel_mm=0.25))
    assert a.farben.auswahl_farbboden.art() == em.BODEN_EINLAGE
    assert a.farben.feld_farbschicht.value() == pytest.approx(1.2)
    assert a.farben.feld_spiel.value() == pytest.approx(0.25)
    assert "Boden: als Einlage" in a.gruppen["farben"].label_kurz.text()


def test_ausfuehrung_beide_richtungen_mit_gleichem_schritt(fenster):
    a = fenster.einsatz_ansicht
    b = a.farben
    start = a.einsatz.schrift
    assert start != em.SCHRIFT_ERHABEN and b.auswahl_schrift.currentData() == start
    _waehlen(b.auswahl_schrift, em.SCHRIFT_ERHABEN)
    assert a.einsatz.schrift == em.SCHRIFT_ERHABEN
    assert a.auswahl_schrift.currentData() == em.SCHRIFT_ERHABEN
    assert b.schalter_schrift_farbig.isVisibleTo(a) and not a.schalter_schrift_farbig.isHidden()
    name_farben = a.rueckgaengig().name
    assert a.einsatz.schrift == start and b.auswahl_schrift.currentData() == start
    assert not b.schalter_schrift_farbig.isVisibleTo(a)
    _waehlen(a.auswahl_schrift, em.SCHRIFT_ERHABEN)                       # von der Gruppe „Beschriftung“
    assert b.auswahl_schrift.currentData() == em.SCHRIFT_ERHABEN
    assert a.rueckgaengig().name == name_farben


def test_zweite_farbe_und_label_separat_beide_richtungen(fenster):
    a = fenster.einsatz_ansicht
    b = a.farben
    a.eigenschaft_setzen("schrift", em.SCHRIFT_ERHABEN)
    b.schalter_schrift_farbig.setChecked(True)
    assert a.einsatz.schrift_farbig and a.schalter_schrift_farbig.isChecked()
    name = a.rueckgaengig().name
    assert not a.einsatz.schrift_farbig and not b.schalter_schrift_farbig.isChecked()
    a.schalter_schrift_farbig.setChecked(True)
    assert b.schalter_schrift_farbig.isChecked() and a.rueckgaengig().name == name
    b.schalter_label_separat.setChecked(True)
    assert a.einsatz.label_separat and a.schalter_label_separat.isChecked()
    assert b.feld_spiel.isEnabled()                                       # Spiel gilt auch für Labels
    name = a.rueckgaengig().name
    assert not a.einsatz.label_separat and not b.schalter_label_separat.isChecked()
    a.schalter_label_separat.setChecked(True)
    assert b.schalter_label_separat.isChecked() and a.rueckgaengig().name == name


def test_kurzfassung(fenster):
    f = fenster
    a = f.einsatz_ansicht
    kurz = a.gruppen["farben"].label_kurz
    f.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    a.eigenschaft_setzen("schrift", em.SCHRIFT_ERHABEN)
    a.eigenschaft_setzen("schrift_farbig", True)
    assert kurz.text() == "Boden: als Einlage · Schrift: erhaben, Farbe 2"
    a.eigenschaft_setzen("label_separat", True)
    assert kurz.text() == "Boden: als Einlage · Schrift: erhaben, Farbe 2, Label"
    ids = _raster(a, 3)
    a.formen_farbig_setzen(ids, True)
    assert kurz.text().endswith(" · 3 Formen farbig")
    a.eigenschaft_setzen("schrift", em.SCHRIFT_ZWEIFARBIG)
    assert "Schrift: gefüllt, Label" in kurz.text()


def _raster(a, n=3) -> list[str]:
    a.einsatz.groesse_automatisch = False
    a.einsatz.breite = a.einsatz.tiefe = 3
    ids = a.raster_anlegen(em.FORM_SECHSKANT, 6.35, spalten=n, reihen=1)
    assert len(ids) == n
    return ids


def test_einfarbiger_drucker_sperrt_wie_in_taschen(fenster):
    f = fenster
    a = f.einsatz_ansicht
    b = a.farben
    f.farbboden_setzen(em.BODEN_ZWEIFARBIG, 0.6)
    assert "zweifarbig" in b.label_drucker.text()
    _raster(a, 2)
    assert b.knopf_alle_an.isEnabled()
    _drucker_waehlen(f, dr.PRUSA_MK3S)
    k = b.auswahl_farbboden
    eintrag = k.model().item(k.findData(em.BODEN_ZWEIFARBIG))
    # „mitgedruckt“ steht noch in den Optionen: wählbar, weil gewählt, wirkt aber nicht (Warnung, Dicke gesperrt)
    assert k.art() == em.BODEN_ZWEIFARBIG and eintrag.isEnabled()
    assert not k.warnung.isHidden() and dr.PRUSA_MK3S.anzeige in k.warnung.text()
    assert not b.feld_farbschicht.isEnabled() and not a.feld_farbschicht.isEnabled()
    assert dr.PRUSA_MK3S.anzeige in eintrag.toolTip()
    assert b.label_drucker.text() == f"einfarbig · {dr.PRUSA_MK3S.anzeige}"
    assert a.gruppen["farben"].label_kurz.text().startswith("einfarbig · Boden: ")
    assert not b.knopf_alle_an.isEnabled() and dr.PRUSA_MK3S.anzeige in b.knopf_alle_an.toolTip()
    assert len(b.knopf_alle_an.toolTip()) <= 90
    # gefüllte Schrift wie in „Beschriftung“ gesperrt, mit demselben Grund
    quelle = a.auswahl_schrift.model().item(a.auswahl_schrift.findData(em.SCHRIFT_ZWEIFARBIG))
    ziel = b.auswahl_schrift.model().item(b.auswahl_schrift.findData(em.SCHRIFT_ZWEIFARBIG))
    assert ziel.isEnabled() == quelle.isEnabled() and ziel.toolTip() == quelle.toolTip()
    # Stufe „aus“: „mitgedruckt“ ist jetzt gesperrt, ohne Warnung
    _waehlen(b.auswahl_farbboden, em.BODEN_AUS)
    assert f.optionen.bodenart == em.BODEN_AUS
    assert not eintrag.isEnabled() and k.warnung.isHidden() and not b.feld_farbschicht.isEnabled()
    # „als Einlage“ geht immer, Dicke und Knöpfe werden frei
    _waehlen(b.auswahl_farbboden, em.BODEN_EINLAGE)
    assert a.einsatz.boden_einlage and b.knopf_alle_an.isEnabled() and b.feld_farbschicht.isEnabled()


def test_alle_an_und_aus_in_einem_schritt_mit_sockel_und_werkzeug(fenster):
    f = fenster
    a = f.einsatz_ansicht
    b = a.farben
    f.farbboden_setzen(em.BODEN_ZWEIFARBIG, 0.6)
    pid = a.hinzufuegen("stab")
    p = a.einsatz.platzierung(pid)
    ids = _raster(a, 3)
    am_werkzeug = a.form_anlegen(em.FORM_KREIS, (p.x_mm, p.y_mm), 6.0)
    sockel = a.form_anlegen(em.FORM_KREIS, (p.x_mm + 30.0, p.y_mm), 6.0)
    assert em.form_suchen(a.einsatz, am_werkzeug)[1] is not None
    assert a.form_hoehe_setzen(sockel, 3.0) and em.form_suchen(a.einsatz, sockel)[0].erhoehend
    assert b.formen_zaehlen() == (0, 4)
    assert b.label_formen.text() == "0 von 4 mit farbigem Boden"
    assert not b.knopf_alle_aus.isEnabled() and b.knopf_alle_aus.toolTip() == "Keine Form hat einen farbigen Boden"
    vorher = len(a.verlauf._zurueck)
    b.knopf_alle_an.click()
    alle = [em.form_suchen(a.einsatz, i)[0] for i in [*ids, am_werkzeug]]
    assert all(x.farbiger_boden for x in alle) and not em.form_suchen(a.einsatz, sockel)[0].farbiger_boden
    assert b.label_formen.text() == "4 von 4 mit farbigem Boden"
    assert not b.knopf_alle_an.isEnabled() and "schon" in b.knopf_alle_an.toolTip()
    assert len(a.verlauf._zurueck) == vorher + 1
    assert a.rueckgaengig().name == "Farbiger Boden aller Formen an"         # ein Schritt für alle
    assert not any(em.form_suchen(a.einsatz, i)[0].farbiger_boden for i in [*ids, am_werkzeug])
    a.wiederholen()
    b.knopf_alle_aus.click()
    assert not any(em.form_suchen(a.einsatz, i)[0].farbiger_boden for i in [*ids, am_werkzeug])
    assert a.rueckgaengig().name == "Farbiger Boden aller Formen aus"
    assert b.formen_zaehlen() == (4, 4)


def test_alle_an_gesperrt_bei_farbboden_aus_und_ohne_formen(fenster):
    f = fenster
    a = f.einsatz_ansicht
    b = a.farben
    f.farbboden_setzen(em.BODEN_ZWEIFARBIG, 0.6)
    assert not b.knopf_alle_an.isEnabled() and b.knopf_alle_an.toolTip() == "Keine vertiefte Form im Einsatz"
    assert b.label_formen.text() == "keine vertiefte Form"
    _raster(a, 2)
    f.farbboden_setzen(em.BODEN_AUS, 0.6)
    assert not b.knopf_alle_an.isEnabled()
    assert b.knopf_alle_an.toolTip() == "Farbiger Boden ist aus; oben einschalten"
    assert not b.formen_alle_setzen(True)
    assert b.formen_zaehlen() == (0, 2)


def test_formen_im_fach(fenster):
    f = fenster
    a = f.einsatz_ansicht
    b = a.farben
    f.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    assert a.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": 3, "faecher_y": 1}, fragen=False)
    flaechen = fe.flaechen(a.einsatz)
    mitten = [((x.lichte.x0 + x.lichte.x1) / 2, (x.lichte.y0 + x.lichte.y1) / 2) for x in flaechen]
    tief = a.form_anlegen(em.FORM_KREIS, mitten[0], 10.0)
    hoch = a.form_anlegen(em.FORM_KREIS, mitten[1], 10.0)
    assert a.form_hoehe_setzen(hoch, 4.0)
    assert b.formen_zaehlen() == (0, 1)
    # Gruppe gilt auch im Bin mit Fächern: Schrift und Farbschicht wirken über die Kopie wie an den Originalstellen
    start = a.einsatz.schrift
    _waehlen(b.auswahl_schrift, em.SCHRIFT_ERHABEN)
    assert a.einsatz.schrift == em.SCHRIFT_ERHABEN != start and a.einsatz.faecher is not None
    b.feld_farbschicht.setValue(0.8)
    assert f.optionen.farbschicht_mm == pytest.approx(0.8) and a.einsatz.farbschicht_mm == pytest.approx(0.8)
    b.knopf_alle_an.click()
    assert em.form_suchen(a.einsatz, tief)[0].farbiger_boden
    assert not em.form_suchen(a.einsatz, hoch)[0].farbiger_boden
    assert a.gruppen["farben"].label_kurz.text().endswith(" · 1 Form farbig")


def test_alle_aus_auch_an_fehlendem_werkzeug_und_auswahl_bleibt(fenster):
    f = fenster
    a = f.einsatz_ansicht
    b = a.farben
    f.farbboden_setzen(em.BODEN_ZWEIFARBIG, 0.6)
    pid = a.hinzufuegen("stab")
    p = a.einsatz.platzierung(pid)
    ids = _raster(a, 3)
    assert a.gruppe_aufloesen()                        # Raster ist seit Block 141 eine Gruppe: einzeln wählen
    am_werkzeug = a.form_anlegen(em.FORM_KREIS, (p.x_mm, p.y_mm), 6.0)
    b.knopf_alle_an.click()
    assert em.form_suchen(a.einsatz, am_werkzeug)[0].farbiger_boden
    # Mehrfachauswahl bleibt nach dem Schritt stehen (wie beim Kästchen der Form)
    a.form_waehlen(ids[0])
    a.form_items[ids[1]].setSelected(True)
    b.knopf_alle_aus.click()
    assert set(a._formen_gewaehlt_ids()) == {ids[0], ids[1]}
    a.rueckgaengig()
    # das Werkzeug fehlt in der Bibliothek: seine Form zählt nicht mit, „alle aus“ schaltet sie trotzdem aus
    p = a.einsatz.platzierung(pid)                     # Rückgängig baut den Einsatz neu auf
    p.kennung, p.stand = "fehlt_in_der_bibliothek", None       # ohne Stand bleibt keine Kopie
    a._anzeigen()
    assert b.formen_zaehlen() == (3, 3)
    b.knopf_alle_aus.click()
    assert not em.form_suchen(a.einsatz, am_werkzeug)[0].farbiger_boden
    assert not any(em.form_suchen(a.einsatz, i)[0].farbiger_boden for i in ids)


def test_hilfekarten_der_kopien(fenster):
    a = fenster.einsatz_ansicht
    b = a.farben
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)            # Spiel frei: gesperrte Felder zeigen keine Karte
    for g in a.gruppen.values():
        g.setAufgeklappt(g is a.gruppen["farben"], merken=False)
    a._reiter_zeigen(0)
    QApplication.processEvents()
    h = a.hilfekarte
    for w, schluessel in ((b.labels_filament[1][1], "farben"), (b.label_drucker, "farben"),
                          (b.labels_filament[2][0], "farben"), (b.auswahl_farbboden, "zweifarbig"),
                          (b.feld_farbschicht, "zweifarbig"), (b.feld_spiel, "spiel"),
                          (b.schalter_label_separat, "label_separat")):
        a.inspektor.scroll.ensureWidgetVisible(w)
        QApplication.processEvents()
        assert h.zeile_unter(w.mapToGlobal(w.rect().center())) == schluessel, schluessel
    # der Link in die Optionen hat keine Karte und behält seinen Tooltip
    k = b.knopf_drucker
    a.inspektor.scroll.ensureWidgetVisible(k)
    QApplication.processEvents()
    assert h.zeile_unter(k.mapToGlobal(k.rect().center())) is None


def test_link_oeffnet_die_optionen_auf_der_seite_drucker(fenster):
    f = fenster
    gesehen = []
    vorher = OptionenDialog.zuletzt
    f.optionen_abfrage = lambda o: gesehen.append(OptionenDialog.zuletzt)
    try:
        OptionenDialog.zuletzt = "allgemein"
        f.einsatz_ansicht.farben.knopf_drucker.click()
        assert gesehen == ["drucker"]
    finally:
        OptionenDialog.zuletzt = vorher


def test_tooltips_der_gruppe_kurz(fenster):
    a = fenster.einsatz_ansicht
    _raster(a, 1)
    for w in a.farben.findChildren(object):
        tipp = getattr(w, "toolTip", lambda: "")()
        assert len(tipp) <= 90, (w, tipp)


@pytest.mark.skipif(not os.environ.get("PASSTSCHO_PRUEFBILDER"), reason="nur mit PASSTSCHO_PRUEFBILDER")
def test_pruefbilder(fenster):
    f = fenster
    a = f.einsatz_ansicht
    ziel = Path(os.environ["PASSTSCHO_PRUEFBILDER"])
    ziel.mkdir(parents=True, exist_ok=True)
    f.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    a.eigenschaft_setzen("schrift", em.SCHRIFT_ERHABEN)
    a.eigenschaft_setzen("schrift_farbig", True)
    ids = _raster(a, 3)
    a.formen_farbig_setzen(ids[:2], True)
    for schluessel, g in a.gruppen.items():
        g.setAufgeklappt(schluessel in ("groesse", "farben"), merken=False)
    try:
        for drucker, name in ((None, "zweifarbig"), (dr.PRUSA_MK3S, "einfarbig")):
            if drucker is not None:
                _drucker_waehlen(f, drucker)
            for modus in (stil.MODUS_DUNKEL, stil.MODUS_HELL):
                f.farbmodus_anwenden(modus)
                a._reiter_zeigen(0)
                QApplication.processEvents()
                a.inspektor.scroll.ensureWidgetVisible(a.farben.knopf_alle_an)
                QApplication.processEvents()
                assert a.inspektor.grab().save(str(ziel / f"farben_{name}_{modus}.png"))
    finally:
        f.farbmodus_anwenden(stil.MODUS_DUNKEL)
