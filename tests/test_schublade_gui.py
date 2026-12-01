# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 59: Bereich Schublade, der Schubladenplaner (Suite S50 bis S50c, S41b, S41c, S75)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur import schubladen as sb
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.gui import BEREICH_EINSATZ, BEREICH_SCHUBLADE, REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_schublade import AUSWAHL, UMSCHALTEN, WAND, plan_bild


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    haupt = tmp_path / "Haupt"
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    for kennung, name in (("ratschen", "Ratschen"), ("zangen", "Zangen")):
        daten = {**em.Einsatz(name=name).nach_json(), "kennung": kennung}
        (einsaetze / f"{name}.json").write_text(json.dumps(daten), encoding="utf-8")
    return haupt


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.resize(1500, 900)
    antworten = []
    f.schublade_ansicht.frage = lambda _titel, _text: antworten.pop(0) if antworten else "verwerfen"
    f.antworten = antworten
    yield f
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    f.close()


def _schublade(fenster, breite=510.0, tiefe=335.0, extra=None) -> str:
    """Schublade im Reiter anlegen und eine unbekannte Angabe in die Datei schreiben."""
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    if breite:
        r.innenmass_setzen(kennung, breite, tiefe, 100.0)
    schublade_belegen(r, kennung, "einsatz", "ratschen", 2)
    pfad = r.bestand.pfade[kennung]
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["zukunft"] = {"wert": 1}
    daten.update(extra or {})
    pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    r.laden()
    return kennung


def _datei(fenster, kennung) -> dict:
    return json.loads(fenster.schubladen_ansicht.bestand.pfade[kennung].read_text(encoding="utf-8"))


def _offen(fenster, kennung):
    assert fenster.schublade_planen(kennung)
    return fenster.schublade_ansicht


def test_bereich_mit_strg_4_und_leer(fenster, app):
    fenster.show()
    assert fenster.aktion_bereich_schublade.shortcut().toString() == "Ctrl+4"
    fenster.aktion_bereich_schublade.trigger()
    app.processEvents()
    a = fenster.schublade_ansicht
    assert fenster.bereiche.currentIndex() == BEREICH_SCHUBLADE and fenster.knopf_bereich_schublade.isChecked()
    assert a.mitte.currentWidget() is a.label_leer and not a.knopf_speichern.isEnabled()
    assert sorted(a.listentexte()) == ["Ratschen", "Zangen"]
    assert fenster._aktiver_verlauf() is a.verlauf


def test_doppelklick_im_reiter_oeffnet_den_bereich(fenster, app):
    kennung = _schublade(fenster)
    r = fenster.schubladen_ansicht
    r.waehlen(("schublade", kennung))
    item = r.baum.currentItem()
    r.baum.itemDoubleClicked.emit(item, 0)
    a = fenster.schublade_ansicht
    assert fenster.bereiche.currentIndex() == BEREICH_SCHUBLADE and a.kennung == kennung
    assert a.mitte.currentWidget() is a.sicht
    assert [f.id for f in a.plan.felder()] == ["f1"] and a.plan.felder()[0].feld.art == sp.GRIDFINITY
    assert "Ratschen  ·  0 von 2 platziert" in a.listentexte()
    assert not a.geaendert
    # Knopf „Planen“ im Reiter geht auch
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r.knopf_planen.click()
    assert fenster.bereiche.currentIndex() == BEREICH_SCHUBLADE


def test_ohne_innenmass_hinweis_und_mass_eingeben(fenster):
    kennung = _schublade(fenster, breite=None)
    a = _offen(fenster, kennung)
    assert a.plan is None and a.mitte.currentWidget() is a.label_leer
    assert "Innenmaß" in a.label_leer.text() and not a.rahmen_hinweise.isHidden()
    assert a.innenmass_setzen(400, 300, None)
    assert a.plan is not None and a.mitte.currentWidget() is a.sicht
    a.rueckgaengig()
    assert a.plan is None


def test_wand_einziehen_mit_rasten_und_etikett(fenster):
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    a.werkzeug_setzen(WAND)
    a.wand_achse_waehlen(sp.X)
    # senkrechte Wand bei x; 168,6 rastet auf 169 (4 E + 2 × 0,5)
    a.maus_zug(168.6, 100, gedrueckt=False)
    assert a.zeichenstand.neue_wand is not None and a.zeichenstand.gruen
    assert a.etikett.startswith("links 4 E + 0 mm | rechts 8 E + 4 mm")
    a.maus_druck(168.6, 100)
    a.maus_los(168.6, 100)
    wand = a.zeichenstand.auswahl[1]
    assert a.plan.wand(wand).wand.pos == 169.0 and len(a.plan.felder()) == 2 and a.werkzeug == AUSWAHL
    assert a.seiten.currentIndex() == 2 and a.feld_wand.value() == 169.0
    assert a.geaendert and "geändert" in a.label_datei.text()


def test_wand_verschieben_mit_rasten_alt_und_genauem_mass(fenster):
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    wand = a.teilen("f1", sp.X, 200)
    mx, my = a.plan.wand(wand).mitte
    a.werkzeug_setzen(AUSWAHL)
    a.maus_druck(mx, my)
    a.maus_zug(212, my)
    assert a.zeichenstand.gruen and a.etikett.startswith("links 5 E + 0 mm")
    a.maus_zug(212.4, my, alt=True)                 # Alt: frei in ganzen mm
    assert not a.zeichenstand.gruen and "rechts" in a.label_status.text()
    a.maus_los(212.4, my, alt=True)
    assert a.plan.wand(wand).wand.pos == 212.0
    assert a.zeichenstand.ziehen is None and a.etikett == ""
    # rechts rasten: 510 − (7 × 42 + 1) = 215
    a.maus_druck(212, my)
    a.maus_zug(240, my)
    a.maus_zug(214.2, my)
    a.maus_los(214.2, my)
    assert a.plan.wand(wand).wand.pos == 215.0
    # Doppelklick: genaues Maß
    a.wert_abfrage = lambda *_args: 250.5
    a.maus_doppel(215, 30)
    assert a.plan.wand(wand).wand.pos == 250.5
    for _ in range(4):
        a.rueckgaengig()
    assert len(a.plan.waende()) == 0
    a.wiederholen()
    assert a.plan.wand(wand).wand.pos == 200.0


def test_feld_umschalten_und_buendig_hier(fenster):
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    wand = a.teilen("f1", sp.X, 200)
    rechts = a.plan.wand(wand).wand.b.id
    a.werkzeug_setzen(UMSCHALTEN)
    a.maus_druck(300, 100)
    a.maus_los(300, 100)
    assert a.plan.feld(rechts).feld.art == sp.FREI
    a.werkzeug_setzen(AUSWAHL)
    fang = a.sicht.mm_pro_px()
    # Klick nah an die linke Außenkante von f1: links bündig, zweiter Klick wieder mittig
    a.maus_druck(3 * fang, 100)
    a.maus_los(3 * fang, 100)
    assert a.plan.feld("f1").feld.ausrichtung[sp.X] == sp.ANFANG
    assert a.seiten.currentIndex() == 1 and a.wahl_ausrichtung[sp.X].currentData() == sp.ANFANG
    a.maus_druck(3 * fang, 100)
    a.maus_los(3 * fang, 100)
    assert a.plan.feld("f1").feld.ausrichtung[sp.X] == sp.MITTIG
    # Ausrichtung im Eigenschaftenfeld: hinten bündig
    wahl = a.wahl_ausrichtung[sp.Y]
    wahl.setCurrentIndex(wahl.findData(sp.ENDE))
    wahl.activated.emit(wahl.currentIndex())
    assert a.plan.feld("f1").feld.ausrichtung[sp.Y] == sp.ENDE
    r = a.plan.raster("f1")
    assert r.y.rest_ende == 0 and r.y.rest_anfang == pytest.approx(40)
    assert "vorne 40 mm, hinten 0 mm" in a.label_teilzellen.text()


def test_speichern_behaelt_andere_felder_und_rueckgaengig(fenster):
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    wand = a.teilen("f1", sp.Y, 127)
    a.feld_art_setzen("f1", sp.FREI)
    # inzwischen ändert jemand die Bemerkung in der Datei (Reiter); der Planer liest beim Speichern frisch
    fenster.schubladen_ansicht.bemerkung_setzen(kennung, "Ratschen und Nüsse")
    assert a.speichern() and not a.geaendert
    daten = _datei(fenster, kennung)
    assert daten["zukunft"] == {"wert": 1} and daten["bemerkung"] == "Ratschen und Nüsse"
    assert daten["einsaetze"] == [{"kennung": "ratschen", "anzahl": 2}]
    plan = sp.Plan.aus_json(daten["plan"], 510, 335)
    assert plan.wand(wand).wand.pos == 127 and plan.feld("f1").feld.art == sp.FREI
    # der Reiter hat neu gelesen; sein Verlauf ist leer, damit er den Plan nicht überschreibt
    r = fenster.schubladen_ansicht
    assert r.bestand.finden(kennung).extra["plan"] == daten["plan"]
    assert not r.verlauf.rueckgaengig_moeglich
    # Rückgängig im Bereich: nur im Speicher, bis wieder gespeichert wird
    a.rueckgaengig()
    assert a.geaendert and a.plan.feld("f1").feld.art == sp.GRIDFINITY
    fenster.rueckgaengig()                       # Strg+Z im Hauptfenster wirkt auf den Bereich
    assert len(a.plan.waende()) == 0


def test_rueckfrage_beim_wechsel_und_schliessen(fenster, app):
    k1 = _schublade(fenster)
    k2 = _schublade(fenster)
    a = _offen(fenster, k1)
    a.teilen("f1", sp.X, 200)
    # Abbrechen: Bereich bleibt
    fenster.antworten.append("abbrechen")
    assert not fenster.bereich_setzen(BEREICH_EINSATZ)
    assert fenster.bereiche.currentIndex() == BEREICH_SCHUBLADE and fenster.knopf_bereich_schublade.isChecked()
    # Abbrechen beim Wechsel der Schublade: die erste bleibt offen
    fenster.antworten.append("abbrechen")
    assert not a.oeffnen(k2) and a.kennung == k1 and a.geaendert
    # Abbrechen beim Schließen: Fenster bleibt
    fenster.show()
    fenster.antworten.append("abbrechen")
    assert not fenster.close() and fenster.isVisible()
    # Speichern beim Wechsel des Bereichs
    fenster.antworten.append("speichern")
    assert fenster.bereich_setzen(BEREICH_EINSATZ)
    assert "plan" in _datei(fenster, k1) and len(sp.Plan.aus_json(_datei(fenster, k1)["plan"], 510, 335).waende()) == 1
    # Verwerfen beim Wechsel der Schublade
    a = _offen(fenster, k1)
    a.teilen("f1", sp.X, 100)
    fenster.antworten.append("verwerfen")
    assert a.oeffnen(k2) and a.kennung == k2
    assert len(sp.Plan.aus_json(_datei(fenster, k1)["plan"], 510, 335).waende()) == 1


def test_innenmass_aus_dem_reiter_gilt_im_bereich(fenster):
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    a.teilen("f1", sp.X, 400)
    assert a.speichern()
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    fenster.schubladen_ansicht.innenmass_setzen(kennung, 300, 335, 100)
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    assert a.plan.breite == 300 and a.plan.waende() == [] and a.plan.hinweise
    assert not a.rahmen_hinweise.isHidden()


def test_vorschau_im_reiter(fenster, app):
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    a.teilen("f1", sp.X, 200)
    a.feld_art_setzen("f1", sp.FREI)
    a.speichern()
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    r.waehlen(("schublade", kennung))
    bild = r.label_plan.pixmap()
    assert bild is not None and not bild.isNull() and r.label_plan.text() == ""
    ohne = r.neue_schublade("Werkstatt", 1)
    r.waehlen(("schublade", ohne))
    assert "Innenmaß" in r.label_plan.text()


def test_plan_bild_zeichnet_felder():
    plan = sp.Plan(510, 335)
    w = plan.teilen("f1", sp.X, 200)
    plan.feld_setzen(plan.wand(w).wand.b.id, art=sp.FREI)
    bild = plan_bild(plan, 300, 200)
    assert isinstance(bild, QImage) and bild.width() == 300
    # links (Gridfinity) und rechts (frei) sehen verschieden aus
    assert bild.pixelColor(60, 100) != bild.pixelColor(250, 100)


def _bewegen(widget, punkt: QPoint) -> None:
    """Mausbewegung direkt zustellen; QTest.mouseMove geht in der vollen Suite gelegentlich verloren."""
    lokal = QPointF(punkt)
    QApplication.sendEvent(widget, QMouseEvent(QMouseEvent.Type.MouseMove, lokal, QPointF(widget.mapToGlobal(punkt)),
                                               Qt.NoButton, Qt.NoButton, Qt.NoModifier))


def test_mausrad_zoomt_um_die_mausposition_plansicht(fenster, app):
    """Block 97b."""
    from conftest import rad_zoom_pruefen
    a = _offen(fenster, _schublade(fenster))
    fenster.show()
    app.processEvents()
    rad_zoom_pruefen(a.sicht, app)


def test_maus_in_der_sicht(fenster, app):
    """Echte Mausereignisse: Symbol „Waagrecht“ wählen, in die Sicht klicken."""
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    fenster.show()
    app.processEvents()
    a.werkzeug_setzen(WAND)
    a.knoepfe_wand[sp.Y].click()
    v = a.sicht

    def px(x, y) -> QPoint:
        return v.mapFromScene(QPointF(x, a.plan.tiefe - y))
    ziel = px(150.0, 150.0)
    _bewegen(v.viewport(), ziel)
    assert a.zeichenstand.neue_wand is not None
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, ziel)
    (w,) = a.plan.waende()
    assert w.wand.achse == sp.Y and abs(w.wand.pos - 150.0) <= 21.0
    assert a.werkzeug == AUSWAHL and a.zeichenstand.auswahl == ("wand", w.id)
    # Ziehen von der Kante zeichnet keine Wand mehr
    a.werkzeug_setzen(WAND)
    a.knoepfe_wand[sp.X].click()
    start, ende = px(0.0, 250.0), px(0.0, 280.0)
    _bewegen(v.viewport(), px(100.0, 280.0))
    assert a.zeichenstand.neue_wand is not None
    a.werkzeug_setzen(AUSWAHL)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(v.viewport(), px(60.0, 250.0))
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, px(60.0, 250.0))
    assert len(a.plan.waende()) == 1


def test_prueffbild(fenster, app, tmp_path):
    kennung = _schublade(fenster)
    a = _offen(fenster, kennung)
    w1 = a.teilen("f1", sp.X, 169)
    rechts = a.plan.wand(w1).wand.b.id
    a.teilen(rechts, sp.Y, 127)
    a.feld_art_setzen(rechts, sp.FREI)
    a.ausrichtung_setzen("f1", sp.Y, sp.ANFANG)
    fenster.show()
    app.processEvents()
    a.waehlen(("feld", "f1"))
    app.processEvents()
    pfad = tmp_path / "schublade.png"
    assert fenster.grab().save(str(pfad))
    assert a.label_titel.text() == "FELD F1"
