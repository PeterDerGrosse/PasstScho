# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 90 und 99: Wand senkrecht/waagrecht im Schubladenplaner und Umwandlung alter Standard-Bins beim Wechsel des Hauptordners."""

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur import schubladen as sb
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.gui import REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_schublade import AUSWAHL, UNTERTEILEN_TIPP, WAND

E = sp.EINHEIT_MM


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    haupt = tmp_path / "Haupt"
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    daten = {**em.Einsatz(name="Ratschen", breite=2, tiefe=3).nach_json(), "kennung": "ratschen"}
    (einsaetze / "Ratschen.json").write_text(json.dumps(daten), encoding="utf-8")
    return haupt


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.resize(1500, 900)
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.close()


def _offen(fenster, ordner):
    fenster.hauptordner_setzen(ordner)
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    schublade_belegen(r, kennung, "einsatz", "ratschen", 1)
    assert fenster.schublade_planen(kennung)
    return fenster.schublade_ansicht


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


# Planer

def test_wand_senkrecht_und_waagrecht(fenster, ordner):
    a = _offen(fenster, ordner)
    # leerer Plan: der Hinweis sagt, wie man unterteilt
    a.waehlen(None)
    assert UNTERTEILEN_TIPP in a.label_schublade_info.text() and "Wand" in UNTERTEILEN_TIPP
    # die alten Knöpfe der Feldseite gibt es nicht mehr
    assert not hasattr(a, "knoepfe_trennwand")
    assert a.werkzeug_knoepfe[WAND].text() == "Wand"
    a.werkzeug_knoepfe[WAND].click()
    assert a.werkzeug == WAND and a.seiten.currentIndex() == 4 and a.label_titel.text() == "WAND"
    senkrecht, waagrecht = a.knoepfe_wand[sp.X], a.knoepfe_wand[sp.Y]
    assert (senkrecht.text(), waagrecht.text()) == ("Senkrecht", "Waagrecht")
    assert not senkrecht.isChecked() and not waagrecht.isChecked()
    assert not senkrecht.icon().isNull() and not waagrecht.icon().isNull()
    # ohne Wahl des Symbols setzt ein Klick nichts
    a.maus_druck(100.0, 100.0)
    assert a.plan.waende() == [] and a.werkzeug == WAND and "Senkrecht" in a.letzte_meldung
    # senkrecht = Wand mit festem x; 168,6 rastet auf 169 (4 E + 2 × 0,5), Vorschau beim Überfahren
    senkrecht.click()
    assert senkrecht.isChecked() and not waagrecht.isChecked() and a.wand_achse == sp.X
    a.maus_zug(168.6, 100.0, gedrueckt=False)
    assert a.zeichenstand.neue_wand is not None and a.zeichenstand.gruen
    (ax, ay), (bx, by) = a.zeichenstand.neue_wand
    assert ax == bx == 169.0 and ay < by and a.plan.waende() == []
    # Prüfbild: Werkzeug Wand mit gewähltem Symbol und Vorschau (Ordner pruefung ist nicht versioniert)
    fenster.show()
    QApplication.processEvents()
    ziel = Path(__file__).resolve().parent.parent / "pruefung" / "block99_wand.png"
    ziel.parent.mkdir(exist_ok=True)
    assert fenster.grab().save(str(ziel))
    a.maus_druck(168.6, 100.0)
    (w,) = a.plan.waende()
    assert w.wand.achse == sp.X and w.wand.pos == 169.0
    assert a.werkzeug == AUSWAHL and a.werkzeug_knoepfe[AUSWAHL].isChecked() and a.zeichenstand.neue_wand is None
    assert a.zeichenstand.auswahl == ("wand", w.id) and a.seiten.currentIndex() == 2
    assert _schritte(a) == ["Wand einziehen"] and "Rückgängig" in a.letzte_meldung
    assert a.label_wand_richtung.text() == "von vorne nach hinten"
    # waagrecht im rechten Feld, Alt: ganze mm ohne Rasten
    a.werkzeug_setzen(WAND)
    assert a.wand_achse is None and not waagrecht.isChecked()                 # Wahl beginnt jedes Mal neu
    waagrecht.click()
    a.maus_druck(300.0, 120.4, alt=True)
    neu = [x for x in a.plan.waende() if x.wand.achse == sp.Y]
    assert len(neu) == 1 and neu[0].wand.pos == 120.0 and neu[0].rechteck.x0 == 169.0
    assert a.werkzeug == AUSWAHL and a.zeichenstand.auswahl == ("wand", neu[0].id)
    assert _schritte(a) == ["Wand einziehen", "Wand einziehen"]
    # zweiter Klick auf das gedrückte Symbol löst es wieder
    a.werkzeug_setzen(WAND)
    senkrecht.click()
    senkrecht.click()
    assert a.wand_achse is None and not senkrecht.isChecked()
    # Esc wählt das Werkzeug ab
    a.werkzeug_setzen(AUSWAHL)
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.plan.waende() == []


def test_alter_zug_von_der_kante_erzeugt_keine_wand(fenster, ordner):
    a = _offen(fenster, ordner)
    a.werkzeug_setzen(WAND)
    a.wand_achse_waehlen(sp.X)
    fang = a.sicht.mm_pro_px()
    a.maus_druck(0.5 * fang, 100.0)                  # nah am linken Rand: das ist jetzt schon der Klick ins Feld
    a.maus_zug(40.0, 100.0)
    a.maus_los(40.0, 100.0)
    assert len(a.plan.waende()) == 1                 # eine Wand durch den Klick, keine weitere durch den Zug
    assert a.plan.waende()[0].wand.pos >= a.plan.min_feld_mm and a.werkzeug == AUSWAHL
    a.rueckgaengig()
    # im Auswahlwerkzeug zieht die Kante nur das Raster, nie eine Wand
    a.maus_druck(0.5 * fang, 100.0)
    a.maus_zug(80.0, 100.0)
    a.maus_los(80.0, 100.0)
    assert a.plan.waende() == []


def test_wand_im_zu_schmalen_feld_meldet(fenster, ordner):
    a = _offen(fenster, ordner)
    wand = a.teilen("f1", sp.X, 15.0)                                   # links ein Streifen von 15 mm
    links = a.plan.wand(wand).wand.a.id
    assert a.wand_grund(links, sp.X) is not None and "20 mm breit" in a.wand_grund(links, sp.X)
    assert a.wand_grund(links, sp.Y) is None
    a.werkzeug_setzen(WAND)
    a.wand_achse_waehlen(sp.X)
    a.maus_zug(7.0, 100.0, gedrueckt=False)
    assert a.zeichenstand.neue_wand is None                              # keine Vorschau in zu schmalem Feld
    a.maus_druck(7.0, 100.0)
    assert len(a.plan.waende()) == 1 and a.werkzeug == WAND and a.wand_achse == sp.X
    assert "zu schmal" in a.letzte_meldung
    # waagrecht geht im selben Feld
    a.wand_achse_waehlen(sp.X)                                           # abwählen
    a.wand_achse_waehlen(sp.Y)
    a.maus_druck(7.0, 100.0)
    assert len(a.plan.waende()) == 2 and a.werkzeug == AUSWAHL
    # Kontextmenü: „… hier“ im schmalen Feld gesperrt, im rechten Feld an der Klickstelle gesetzt
    gewaehlt = []
    a.menue_abfrage = lambda texte: gewaehlt.append(texte) or None
    a.maus_rechts(7.0, 200.0)
    assert not a.aktion_wand_hier[sp.X].isEnabled() and a.aktion_wand_hier[sp.Y].isEnabled()
    assert "zu schmal" in a.aktion_wand_hier[sp.X].toolTip()
    i = gewaehlt[-1].index("Wand senkrecht hier")
    assert gewaehlt[-1][i:i + 2] == ["Wand senkrecht hier", "Wand waagrecht hier"]


def test_wand_hier_im_kontextmenue(fenster, ordner):
    a = _offen(fenster, ordner)
    a.menue_abfrage = lambda texte: "Wand senkrecht hier"
    assert a.maus_rechts(168.6, 100.0) == "Wand senkrecht hier"
    (w,) = a.plan.waende()
    assert w.wand.achse == sp.X and w.wand.pos == 169.0                  # gerastet an der Klickstelle
    assert a.zeichenstand.auswahl == ("wand", w.id) and _schritte(a) == ["Wand einziehen"]
    a.menue_abfrage = lambda texte: "Wand waagrecht hier"
    a.maus_rechts(300.0, 100.4)
    neu = [x for x in a.plan.waende() if x.wand.achse == sp.Y]
    assert len(neu) == 1 and neu[0].rechteck.x0 == 169.0 and abs(neu[0].wand.pos - 100.4) <= 20.0
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.plan.waende() == []


def test_planer_ohne_standardbins(fenster, ordner):
    a = _offen(fenster, ordner)
    for name in ("binliste", "felder_bin", "knopf_fuellen", "knopf_feld_fuellen", "aktion_fuellen",
                 "knopf_bins_aufraeumen", "freie_flaeche_fuellen"):
        assert not hasattr(a, name)
    assert a.seiten.count() == 5      # Schublade, Feld, Wand, Einsatz, Werkzeug Wand


def test_hauptordner_wandelt_alte_standardbins_um(fenster, ordner):
    s = sb.Schublade("alt", "Werkstatt", innenmass=sb.Innenmass(510.0, 335.0, 100.0), standardbins=[
        sb.Posten("std:2x1x3:f2x1", 2, {"plaetze": [{"feld": "f1", "zelle": [0, 0], "drehung": 0},
                                                     {"feld": "f1", "zelle": [3, 2], "drehung": 90}]})])
    (ordner / "Schubladen").mkdir()
    (ordner / "Schubladen" / "Alt.json").write_text(json.dumps(s.nach_json()), encoding="utf-8")
    assert fenster.hauptordner_setzen(ordner)
    meldung = fenster.statusBar().currentMessage()
    assert meldung.startswith("Hauptordner: ") and "2 Standard-Bins in Einsätze umgewandelt." in meldung
    verz = ab.einsaetze(ab.Ablage(ordner))
    bin2 = next(d for d in verz.dateien if d.daten.get("herkunft") == "std:2x1x3:f2x1")
    assert bin2.name == "Bin 2×1×3 2×1"
    assert fenster.schublade_planen("alt")
    a = fenster.schublade_ansicht
    assert sorted((b.kennung, b.platz.drehung) for b in a.belegung()) == [(bin2.kennung, 0), (bin2.kennung, 90)]
    assert not a.geaendert
