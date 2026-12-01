# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 75: Selbstaktualisierung der Bibliotheken bei Änderungen im Hauptordner (Lastenheft der Suite S82)."""

import json
import os
import shutil
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage_beobachter as abb
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur.ablage import Ablage
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import REITER_EINSAETZE, REITER_SCHUBLADEN, REITER_WERKZEUGE, Hauptfenster
from werkzeugkontur.gui_bibliothek import ROLLE_KENNUNG
from werkzeugkontur.gui_schubladen import SchubladenAnsicht


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def warten_bis(bedingung, ms: int = 5000) -> bool:
    """Ereignisse verarbeiten, bis die Bedingung gilt (wie qtbot.waitUntil)."""
    ende = time.monotonic() + ms / 1000
    while time.monotonic() < ende:
        QApplication.processEvents()
        if bedingung():
            return True
        time.sleep(0.02)
    QApplication.processEvents()
    return bedingung()


def warten(ms: int) -> None:
    warten_bis(lambda: False, ms)


def _einsatz(ordner, kennung: str, name: str, hoehe: int = 3) -> None:
    e = em.Einsatz(name=name, hoehe=hoehe, groesse_automatisch=False)
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{name}.json").write_text(json.dumps({**e.nach_json(), "kennung": kennung}), encoding="utf-8")


@pytest.fixture(autouse=True)
def _beobachten(monkeypatch):
    monkeypatch.setattr(abb, "AKTIV", True)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    _einsatz(haupt / "Einsätze", "fach", "Fach")
    _einsatz(haupt / "Einsätze", "hoch", "Hoch", 6)
    return haupt


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.einsaetze_ansicht.rueckfrage = lambda _titel, _text: True
    f.bibliothek_ansicht.rueckfrage = lambda _titel, _text: True
    yield f
    f.close()


def _namen_werkzeuge(a) -> list[str]:
    return sorted(a.liste.item(i).text() for i in range(a.liste.count()) if a.liste.item(i).data(ROLLE_KENNUNG))


def _einsatznamen(r) -> list[str]:
    return [r.liste.item(i).text().split("\n")[0] for i in range(r.liste.count())]


def test_beobachtet_hauptordner_bereiche_und_werkzeugordner(fenster, ordner):
    b = fenster.ablage_beobachter
    pfade = {os.path.normcase(os.path.normpath(p)) for p in b.pfade()}
    erwartet = [ordner, ordner / "Bibliothek", ordner / "Einsätze"]
    erwartet += [p for p in (ordner / "Bibliothek").iterdir() if p.is_dir()]
    assert {os.path.normcase(os.path.normpath(str(p))) for p in erwartet} <= pfade
    assert len([p for p in (ordner / "Bibliothek").iterdir() if p.is_dir()]) == 2


def test_werkzeug_von_aussen_angelegt_geaendert_geloescht(fenster, ordner):
    fenster.reiter_setzen(REITER_WERKZEUGE)
    a = fenster.bibliothek_ansicht
    assert a.eintrag_waehlen("stab") and _namen_werkzeuge(a) == ["Klotz", "Stab"]
    aussen = Bibliothek.oeffnen(ordner / "Bibliothek")            # wie ein zweites Programm oder der Explorer
    aussen.speichern(Eintrag("Feile", _rechteck(150, 15), hoehe_mm=4.0, kennung="feile"))
    assert warten_bis(lambda: _namen_werkzeuge(a) == ["Feile", "Klotz", "Stab"])
    assert a.gewaehlt().kennung == "stab"                         # Auswahl bleibt
    # geändert: neuer Name in der Datei des Werkzeugs
    aussen.umbenennen("klotz", "Würfel")
    assert warten_bis(lambda: "Würfel" in _namen_werkzeuge(a))
    assert a.gewaehlt().kennung == "stab"
    # neuer Werkzeugordner wird mitbeobachtet: Änderung darin kommt an
    feile = next(p for p in (ordner / "Bibliothek").iterdir() if "feile" in p.name)
    assert warten_bis(lambda: any(os.path.normcase(p) == os.path.normcase(str(feile)) for p in
                                  fenster.ablage_beobachter.pfade()))
    aussen.umbenennen("feile", "Raspel")
    assert warten_bis(lambda: "Raspel" in _namen_werkzeuge(a))
    # gelöscht im Explorer (der Ordner heißt nach dem Umbenennen anders, auch er wird beobachtet)
    shutil.rmtree(aussen.eintrag("feile").ordner)
    assert warten_bis(lambda: _namen_werkzeuge(a) == ["Stab", "Würfel"])
    assert a.gewaehlt().kennung == "stab"


def test_einsaetze_von_aussen_und_schubladen_folgen(fenster, ordner):
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    s = fenster.schubladen_ansicht
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    assert r.einsatz_waehlen("hoch") and _einsatznamen(r) == ["Fach", "Hoch"]
    _einsatz(ordner / "Einsätze", "neu1", "Neu")                    # angelegt
    assert warten_bis(lambda: _einsatznamen(r) == ["Fach", "Hoch", "Neu"])
    assert r.gewaehlt().kennung == "hoch"
    assert warten_bis(lambda: s.einsaetze.finden("neu1") is not None)    # Reiter Schubladen folgt den Einsätzen
    # geändert: Name in der Datei, Datei an Ort und Stelle überschrieben
    pfad = ordner / "Einsätze" / "Fach.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    pfad.write_text(json.dumps({**daten, "name": "Fach breit"}), encoding="utf-8")
    assert warten_bis(lambda: "Fach breit" in _einsatznamen(r))
    assert warten_bis(lambda: s.name("einsatz", "fach") == "Fach breit")
    assert r.gewaehlt().kennung == "hoch"
    # gelöscht
    (ordner / "Einsätze" / "Neu.json").unlink()
    assert warten_bis(lambda: "Neu" not in _einsatznamen(r))
    assert r.gewaehlt().kennung == "hoch"


def test_schubladen_von_aussen(fenster, ordner):
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    s = fenster.schubladen_ansicht
    assert s.baumtexte() == []
    aussen = SchubladenAnsicht(Ablage(ordner))
    aussen.laden()
    k1 = aussen.neue_schublade("Werkstatt", 1)
    assert warten_bis(lambda: any("Schublade 1" in t for t in s.baumtexte()))
    assert s.waehlen(("schublade", k1))
    k2 = aussen.neue_schublade("Werkstatt", 1)
    assert warten_bis(lambda: any("Schublade 2" in t for t in s.baumtexte()))
    assert s.gewaehlt().kennung == k1                             # Auswahl bleibt
    assert aussen.loeschen(k2)
    assert warten_bis(lambda: not any("Schublade 2" in t for t in s.baumtexte()))
    assert s.gewaehlt().kennung == k1


def test_eigene_aenderung_laedt_nicht_noch_einmal(fenster, ordner):
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    meldungen = []
    fenster.ablage_beobachter.geaendert.connect(meldungen.append)
    r.einsatz_waehlen("fach")
    assert r.umbenennen("fach", "Fach neu")
    assert r.duplizieren("fach")
    fenster.reiter_setzen(REITER_WERKZEUGE)
    a = fenster.bibliothek_ansicht
    assert a.umbenennen("stab", "Stab lang")
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    assert fenster.schubladen_ansicht.neue_schublade("Werkstatt", 1)
    warten(1200)
    assert meldungen == []


def test_entprellen_eine_meldung_fuer_viele_dateien(fenster, ordner):
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    meldungen = []
    fenster.ablage_beobachter.geaendert.connect(meldungen.append)
    for i in range(5):
        _einsatz(ordner / "Einsätze", f"viel{i}", f"Viel {i}")
    assert warten_bis(lambda: len(_einsatznamen(r)) == 7)
    warten(600)
    assert meldungen == ["einsaetze"]


def test_scrollstand_bleibt(fenster, ordner):
    for i in range(40):
        _einsatz(ordner / "Einsätze", f"e{i:02d}", f"Einsatz {i:02d}")
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    r.resize(900, 400)
    fenster.resize(1400, 700)
    fenster.show()
    QApplication.processEvents()
    leiste = r.liste.verticalScrollBar()
    assert leiste.maximum() > 0
    leiste.setValue(leiste.maximum() // 2)
    wert = leiste.value()
    _einsatz(ordner / "Einsätze", "zzz", "Zuletzt")
    assert warten_bis(lambda: "Zuletzt" in _einsatznamen(r))
    assert leiste.value() == wert


def test_neuer_hauptordner_neue_pfade(fenster, tmp_path):
    anders = tmp_path / "Anders"
    _einsatz(anders / "Einsätze", "x", "X")
    assert fenster.hauptordner_setzen(anders)
    pfade = {os.path.normcase(os.path.normpath(p)) for p in fenster.ablage_beobachter.pfade()}
    assert os.path.normcase(str(anders / "Einsätze")) in pfade
    assert not any("haupt" in os.path.basename(p) for p in pfade)
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    _einsatz(anders / "Einsätze", "y", "Y")
    assert warten_bis(lambda: _einsatznamen(r) == ["X", "Y"])


def test_ordner_entsteht_erst_spaeter(app, tmp_path):
    haupt = tmp_path / "Leer"
    haupt.mkdir()
    b = abb.AblageBeobachter(Ablage(haupt))
    meldungen = []
    b.geaendert.connect(meldungen.append)
    assert [os.path.normcase(p) for p in b.pfade()] == [os.path.normcase(str(haupt))]
    _einsatz(haupt / "Einsätze", "a", "A")
    assert warten_bis(lambda: "einsaetze" in meldungen)
    assert warten_bis(lambda: any(p.endswith("Einsätze") for p in b.pfade()))


def test_abgeschaltet_ohne_watcher(app, tmp_path, monkeypatch):
    monkeypatch.setattr(abb, "AKTIV", False)
    b = abb.AblageBeobachter(Ablage(tmp_path))
    assert b.watcher is None and b.pfade() == []
