# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 61: Grundplatten im Bereich Schublade (Suite S40 bis S45, S41b, S42, S44, S45)."""

import json
import os
from dataclasses import replace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import gridmass as gm
from werkzeugkontur import gui_exportdialog
from werkzeugkontur import pipeline
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE, H2D_ZWEI_DUESEN, Druckbett
from werkzeugkontur.gui import REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_exportdialog import ExportWahl
from werkzeugkontur.gui_schublade import plan_bild


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    haupt = tmp_path / "Haupt"
    (haupt / "Einsätze").mkdir(parents=True)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(haupt)
    f.resize(1500, 900)
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.close()


def _schublade(fenster, breite=510.0, tiefe=335.0, ort="Büro") -> str:
    """Schublade nur mit Innenmaß: keine Wände, keine Einsätze (S45)."""
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade(ort, 1)
    r.innenmass_setzen(kennung, breite, tiefe, 100.0)
    return kennung


def test_druckbett_aus_den_optionen(fenster):
    a = fenster.schublade_ansicht
    assert a.druckbett == fenster.optionen.druckbett == H2D_EINE_DUESE
    fenster.optionen_anwenden(fenster.optionen.mit_druckbett(H2D_ZWEI_DUESEN))
    assert a.druckbett == H2D_ZWEI_DUESEN


def test_export_ohne_planer_und_ohne_einsaetze(fenster, tmp_path, monkeypatch):
    """S45 mit der Beispielschublade (B14): Innenmaß genügt, ein Feld über alles, vier Kacheln aufs H2D."""
    kennung = _schublade(fenster)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    assert a.knopf_grundplatten.isEnabled()
    assert a.label_kacheln.text().startswith("4 Kacheln, 4,65 mm hoch, Druckbett 325 × 320 mm")
    assert "Grundplatte 4 Kacheln" in a.label_status.text()
    gefragt = []

    def fragen(_parent, _titel, formate, ziel, **weitere):
        gefragt.append((formate, ziel, weitere))
        return ExportWahl({"stl"}, tmp_path / "Ausgabe", "Buero-S1-1", endungen={"stl": ".stl"},
                          reihenfolge=["stl"])
    monkeypatch.setattr(gui_exportdialog, "export_fragen", fragen)
    pfade = a.grundplatten_exportieren()
    # Block 118: Export-Dialog statt Ordnerwahl; Ziel ist Ordner Grundplatten/<Präfix> mit dem Präfix als Name
    formate, ziel, weitere = gefragt[0]
    assert formate is gui_exportdialog.FORMATE_GRUNDPLATTE and weitere["ordner_merken"] is False
    assert ziel.name == "Buero-S1-1" and ziel.parent.name == "Buero-S1-1"
    assert ziel.parent.parent.name == "Grundplatten"
    namen = sorted(p.name for p in pfade)
    # Block 98: volle Kacheln vorne links, Rest hinten rechts
    assert namen == ["Buero-S1-1_Druckliste.csv", "Buero-S1-1_FeldF1_Kachel1_7,1x6,5.stl",
                     "Buero-S1-1_FeldF1_Kachel2_5,1x6,5.stl", "Buero-S1-1_FeldF1_Kachel3_7,1x1,5.stl",
                     "Buero-S1-1_FeldF1_Kachel4_5,1x1,5.stl"]
    zeilen = (tmp_path / "Ausgabe" / "Buero-S1-1_Druckliste.csv").read_text(encoding="utf-8-sig").splitlines()
    assert zeilen[1].startswith("1;F1;7,1 × 6,5;296,5;272;0,5;0,5;1;1;schlank;4,65;")
    assert "4 Kacheln als STL" in a.letzte_meldung
    assert not a.geaendert                         # Export ändert nichts am Plan


def test_einstellungen_mit_rueckgaengig_und_speichern(fenster):
    kennung = _schublade(fenster)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    assert not a.zeile_magnet.isVisibleTo(a) and a.wahl_variante.currentData() == gm.SCHLANK
    assert a.grundplatte_setzen(variante=gm.MAGNETE)
    assert a.plan.grundplatte.variante == gm.MAGNETE and a.zeile_magnet.isVisibleTo(a)
    assert "7,85 mm hoch" in a.label_kacheln.text()           # 2,4 + 0,8 + 4,65
    a.wahl_variante.setCurrentIndex(a.wahl_variante.findData(gm.SCHRAUBEN))
    a._grundplatte_fertig()
    assert a.plan.grundplatte.variante == gm.SCHRAUBEN
    # Spiel über das Feld: 335 mit 1 mm Spiel gibt 7 E + 2 × 19,5 mm, 510 gibt 12 E + 2 × 2 mm, alles Teilzellen
    # mit Tasche (Block 74); ein Feld für die Mindestbreite gibt es nicht mehr
    assert not hasattr(a, "feld_teilzelle")
    a.feld_spiel.setValue(1.0)
    a._grundplatte_fertig()
    assert a.plan.spiel_mm == 1.0
    raster = a.plan.raster("f1")
    assert {z.art for z in raster.zellen()} == {sp.GANZ, sp.TEIL}
    assert raster.y.rest_anfang == pytest.approx(19.5) and raster.x.rest_anfang == pytest.approx(2.0)
    a.rueckgaengig()
    assert a.plan.spiel_mm == 0.5
    assert a.feld_spiel.value() == 0.5
    a.wiederholen()
    assert a.speichern()
    daten = json.loads(fenster.schubladen_ansicht.bestand.pfade[kennung].read_text(encoding="utf-8"))
    assert daten["plan"]["spiel_mm"] == 1.0
    assert daten["plan"]["grundplatte"]["variante"] == gm.SCHRAUBEN
    assert "teilzelle_min_mm" not in daten["plan"]["grundplatte"]
    assert not a.grundplatte_setzen(variante="gibtsnicht")
    assert "unbekannte Variante" in a.letzte_meldung


def test_kleines_druckbett_mehr_kacheln_und_vorschau(fenster, app, tmp_path):
    kennung = _schublade(fenster)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    a.druckbett_setzen(Druckbett("klein", 200, 200))
    k = a.anzeige_kacheln()
    assert len(k.kacheln) == 3 * 2
    assert a.label_kacheln.text().startswith("6 Kacheln")
    fenster.show()
    app.processEvents()
    bild = a.sicht.viewport().grab()
    assert not bild.isNull()
    pfad = tmp_path / "kacheln.png"
    assert fenster.grab().save(str(pfad))
    # die kleine Vorschau im Reiter bleibt ohne Kacheln
    assert not plan_bild(a.plan, 200, 120).isNull()


def test_export_ohne_gridfinity_und_abbrechen(fenster, tmp_path, monkeypatch):
    kennung = _schublade(fenster, 300, 200)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    monkeypatch.setattr(gui_exportdialog, "export_fragen", lambda *_a, **_k: None)
    assert a.grundplatten_exportieren() == []
    a.feld_art_setzen("f1", sp.FREI)
    monkeypatch.setattr(gui_exportdialog, "export_fragen", lambda *_a, **_k: ExportWahl(
        {"step"}, tmp_path / "x", "x", endungen={"step": ".step"}, reihenfolge=["step"]))
    assert a.grundplatten_exportieren() == []
    assert "Keine Grundplatte" in a.letzte_meldung
    assert not (tmp_path / "x").exists()


def test_planer_inspektor_breite_und_leisten(fenster, app, tmp_path):
    """Block 118: Aktionsleiste mit „Exportieren …“, Modi schwebend über dem Plan, Inspektor 380 px in jedem
    Zustand ohne Überbreite, der Seitenstapel so hoch wie die sichtbare Seite."""
    from werkzeugkontur.bausteine import BREITE_INSPEKTOR, inhalt_breite_ok
    from werkzeugkontur.gui_schublade import AUSWAHL, WAND
    from werkzeugkontur import einsatzmodell as em
    haupt = tmp_path / "Haupt"
    daten = {**em.Einsatz(name="Zange", breite=2, tiefe=4).nach_json(), "kennung": "zange"}
    (haupt / "Einsätze" / "Zange.json").write_text(json.dumps(daten), encoding="utf-8")
    fenster.hauptordner_setzen(haupt)
    kennung = _schublade(fenster, 525.0, 520.0)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    assert a.ablegen_bei("zange", 30.0, 30.0) == 0
    a.waehlen(None)
    fenster.resize(1440, 900)
    fenster.show()
    app.processEvents()
    assert a.knopf_grundplatten.text() == "Exportieren …"
    assert a.knopf_druckauftrag.text() == "Druckauftrag erstellen …"
    assert a.inspektor.width() == BREITE_INSPEKTOR
    assert all(k.parent() is a.planleiste for k in a.werkzeug_knoepfe.values())
    assert a.planleiste.parent() in (a.sicht, a.sicht.viewport())          # schwebt über dem Plan

    def ok(zustand):
        for _ in range(5):
            app.processEvents()
        assert inhalt_breite_ok(a.inspektor), zustand
    ok("schublade")
    # Review K2: die Maßzellen haben QSizePolicy.Ignored und zählen in inhalt_breite_ok nicht
    from PySide6.QtWidgets import QLineEdit
    for f in a.felder_mass.values():
        zeile = f.findChild(QLineEdit)
        assert zeile.width() >= zeile.fontMetrics().horizontalAdvance("1999,9"), f.accessibleName()
    for variante in (gm.MAGNETE, gm.SCHRAUBEN):
        assert a.grundplatte_setzen(variante=variante)
        ok(variante)
    a.werkzeug_setzen(WAND)
    assert a.werkzeug_knoepfe[WAND].isChecked()
    ok("wand-werkzeug")
    a.werkzeug_setzen(AUSWAHL)
    wand = a.wand_einziehen("x", 300.0, 200.0)
    a.waehlen(("wand", wand))
    ok("wand")
    seite = a.seiten.currentWidget()
    assert a.seiten.height() <= seite.heightForWidth(a.seiten.width()) + 2   # kurze Seite, nicht die höchste
    a.waehlen(("feld", a.plan.felder()[0].id))
    ok("feld")
    a.waehlen(("einsatz", "zange", 0))
    assert a.seiten.currentIndex() == 3
    ok("einsatz")
