# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 63: Stückliste und Druckauftrag im Bereich Schublade und im Reiter Schubladen (Suite S53, S54)."""

import datetime as dt
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen, schublade_ohne
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import pipeline
from werkzeugkontur.gui import REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_druckauftrag import StuecklisteDialog


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    haupt = tmp_path / "Haupt"
    a = ab.Ablage(haupt)
    for e in (em.Einsatz(name="Fach", breite=2, tiefe=1, hoehe=3, kennung="fach", loecher=gm.Loecher(magnete=True)),
              em.Einsatz(name="Klein", breite=1, tiefe=1, hoehe=3, kennung="klein", loecher=None)):
        ab.json_schreiben(e.nach_json(), a.einsaetze / f"{e.name}.json")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(haupt)
    f.resize(1500, 900)
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.close()


def _schublade(fenster, nummer=1, breite=90.0, tiefe=50.0) -> str:
    """Kleine Schublade 90 × 50 mm (eine Kachel 2 × 1) mit zwei Fächern und einem fehlenden Einsatz."""
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Büro", 1)              # nächste freie Nummer
    assert r.bestand.finden(kennung).nummer == nummer
    r.innenmass_setzen(kennung, breite, tiefe, 80.0)
    schublade_belegen(r, kennung, "einsatz", "fach", 2)
    schublade_belegen(r, kennung, "einsatz", "verschwunden", 1)
    return kennung


def test_stueckliste_in_den_eigenschaften_und_im_dialog(fenster, app):
    kennung = _schublade(fenster)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    assert a.knopf_druckauftrag.isEnabled() and a.knopf_stueckliste.isEnabled()
    assert a.label_stueckliste.text() == "1 Kachel, 2 Einsätze, 16 Magnete, 0 Schrauben"
    # Magnetvariante der Grundplatte: acht Löcher mehr, sofort in den Eigenschaften (Stand im Planer)
    assert a.grundplatte_setzen(variante=gm.MAGNETE)
    assert a.label_stueckliste.text() == "1 Kachel, 2 Einsätze, 24 Magnete, 0 Schrauben"
    gezeigt = []
    a.stueckliste_anzeige = lambda stl: gezeigt.append(stl) or False
    assert a.stueckliste_anzeigen() == []
    stl = gezeigt[0]
    assert stl.titel == "Büro › Schrank 1 › Schublade 1"
    assert any("verschwunden" in p for p in stl.probleme)
    dialog = StuecklisteDialog(stl)
    text = dialog.text.toPlainText()
    assert "2 × Fach, 2 × 1 × 3" in text and "PROBLEME" in text
    assert dialog.knopf_auftrag.isEnabled()
    dialog.close()


def test_druckauftrag_aus_dem_planer(fenster, tmp_path):
    kennung = _schublade(fenster)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    gefragt = []

    def abfrage(vorschlag):
        gefragt.append(vorschlag)
        return tmp_path / "Auftrag", "3mf"
    a.druckauftrag_abfrage = abfrage
    a.stueckliste_anzeige = lambda stl: True             # im Dialog „Druckauftrag erstellen …“
    pfade = a.stueckliste_anzeigen()
    heute = dt.date.today().isoformat()
    assert gefragt[0].name == f"Buero-S1-1_{heute}" and gefragt[0].parent.name == "Druckauftraege"
    assert sorted(p.name for p in pfade) == ["Buero-S1-1_Druckliste.csv", "Buero-S1-1_FeldF1_Kachel1_2,1x1,2.3mf",
                                             "Buero-S1-1_Stueckliste.csv", "Buero-S1-1_Stueckliste.txt",
                                             "Fach 2x1x3_2x.3mf"]
    assert "Druckauftrag: 5 Dateien" in a.letzte_meldung and "verschwunden" in a.letzte_meldung
    assert not a.geaendert
    # Abbrechen im Ordnerdialog: nichts passiert
    a.druckauftrag_abfrage = lambda _v: None
    assert a.druckauftrag_erstellen() == []


def test_druckauftrag_ohne_schublade_und_ohne_inhalt(fenster):
    a = fenster.schublade_ansicht
    assert not a.knopf_druckauftrag.isEnabled()
    assert a.druckauftrag_erstellen() == [] and "Keine Schublade" in a.letzte_meldung
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    leer = r.neue_schublade("Keller", 1)               # ohne Innenmaß und ohne Einsätze
    assert fenster.schublade_planen(leer)
    a.druckauftrag_abfrage = lambda _v: pytest.fail("ohne Inhalt keine Abfrage")
    assert a.druckauftrag_erstellen() == []
    assert "Nichts zu drucken" in a.letzte_meldung


def test_stueckliste_eines_schranks_im_reiter(fenster, tmp_path):
    _schublade(fenster, 1)
    zweite = _schublade(fenster, 2, breite=50.0)
    r = fenster.schubladen_ansicht
    schublade_ohne(r, zweite, "einsatz", "verschwunden")
    schublade_belegen(r, zweite, "einsatz", "klein", 3)
    assert r.waehlen(("schrank", "büro", 1))
    assert r.knopf_stueckliste.isEnabled()
    stl = r.stueckliste()
    assert (stl.titel, stl.praefix) == ("Büro › Schrank 1", "Buero-S1")
    assert stl.kacheln_anzahl == 2
    fach = next(e for e in stl.einsaetze if e.kennung == "fach")
    assert fach.anzahl == 4 and fach.schubladen == (("Buero-S1-1", 2), ("Buero-S1-2", 2))
    r.stueckliste_anzeige = lambda _stl: True
    r.druckauftrag_abfrage = lambda vorschlag: (tmp_path / "Schrank", "stl")
    pfade = r.stueckliste_anzeigen()
    namen = sorted(p.name for p in pfade)
    assert "Buero-S1_Stueckliste.txt" in namen and "Fach 2x1x3_4x.stl" in namen and "Klein 1x1x3_3x.stl" in namen
    assert "Buero-S1-1_Druckliste.csv" in namen and "Buero-S1-2_Druckliste.csv" in namen
    assert "Druckauftrag:" in r.letzte_meldung
    # ein Ort umfasst alle Schränke
    assert r.waehlen(("ort", "büro"))
    assert r.stueckliste().titel == "Büro"
