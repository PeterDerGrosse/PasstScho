# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 146 Spur B2: Einsätze in der linken Leiste des Designers. Umschalter „Werkzeuge | Einsätze“ mit Stand über
einen Neustart, Liste mit Markierung des offenen Einsatzes, Kennzeichen und Filter der Bauart (auch im Reiter
Bibliotheken › Einsätze), Doppelklick öffnet mit Rückfrage bei ungespeicherten Änderungen. Nur offscreen, Hauptordner
und Einstellungen in `tmp_path`."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import filter as fl
from werkzeugkontur import gui_einsaetze as ge
from werkzeugkontur import gui_einsatz
from werkzeugkontur import optionen as op
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_einsatzleiste import ROLLE_KENNUNG, ROLLE_ZEILEN


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _einsatz_datei(ordner, name: str, kennung: str, flach: bool = False, breite: int = 2, faecher: bool = False):
    """Einsatz-JSON im Ordner Einsätze; `flach` schreibt die Felder aus Spur A (Bauart, Maß und Höhe in mm)."""
    e = em.Einsatz(name=name, breite=breite, tiefe=1, kennung=kennung)
    d = e.nach_json()
    if flach:
        d.update({"bauart": "flach", "flach_mass_mm": [186.0, 92.0], "flach_hoehe_mm": 15.6})
    if faecher:
        d["faecher"] = {"x": [], "y": []}
    ordner.mkdir(parents=True, exist_ok=True)
    pfad = ordner / f"{name}.json"
    pfad.write_text(json.dumps(d), encoding="utf-8")
    return pfad


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _fenster(tmp_path):
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Ablage")
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    QApplication.processEvents()
    return f


@pytest.fixture
def ablage_ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    einsaetze = tmp_path / "Ablage" / "Einsätze"
    _einsatz_datei(einsaetze, "Zangen flach", "e_flach", flach=True)
    _einsatz_datei(einsaetze, "Ratschen", "e_gf", breite=3)
    _einsatz_datei(einsaetze, "Schraubendreher Werkstattwagen oben links", "e_lang")
    return tmp_path


@pytest.fixture
def fenster(app, ablage_ordner):
    f = _fenster(ablage_ordner)
    yield f
    f.close()


# Umschalten und Merken

def test_umschalter_steht_oben_und_startet_mit_werkzeugen(fenster):
    a = fenster.einsatz_ansicht
    assert a.leiste_ansicht() == gui_einsatz.LEISTE_WERKZEUGE
    assert [k.text() for k in a.leiste_umschalter.knoepfe] == ["Werkzeuge", "Einsätze"]
    assert a.leiste_stapel.currentIndex() == 0 and a.vorrat.isVisible()
    for knopf in a.leiste_umschalter.knoepfe:
        assert 0 < len(knopf.toolTip()) <= 90
        assert knopf.width() >= knopf.fontMetrics().horizontalAdvance(knopf.text())      # nichts abgeschnitten


def test_umschalten_merkt_sich_den_stand_ueber_einen_neustart(app, ablage_ordner):
    f = _fenster(ablage_ordner)
    a = f.einsatz_ansicht
    a.leiste_umschalter.knoepfe[1].click()                       # wie ein Klick
    assert a.leiste_ansicht() == gui_einsatz.LEISTE_EINSAETZE and a.einsatz_leiste.isVisible()
    assert f.optionen.einsatz_leiste == "einsaetze"
    gespeichert = json.loads((ablage_ordner / "einstellungen.json").read_text(encoding="utf-8"))
    assert "einsaetze" in json.dumps(gespeichert)
    f.close()
    zweites = _fenster(ablage_ordner)
    try:
        b = zweites.einsatz_ansicht
        assert b.leiste_ansicht() == gui_einsatz.LEISTE_EINSAETZE
        assert b.leiste_umschalter.index() == 1
        assert sorted(b.einsatz_leiste.kennungen()) == ["e_flach", "e_gf", "e_lang"]   # gefüllt, nicht nur gewählt
        b.leiste_umschalter.knoepfe[0].click()
        assert zweites.optionen.einsatz_leiste == "werkzeuge" and b.vorrat.isVisible()
    finally:
        zweites.close()


def test_optionen_lesen_und_schreiben_die_leiste(tmp_path):
    from dataclasses import replace
    extra: dict = {}
    o, _ = op.laden(extra, tmp_path)
    assert o.einsatz_leiste == "werkzeuge"
    op.schreiben(replace(o, einsatz_leiste="einsaetze"), extra)
    assert extra[op.SCHLUESSEL_EINSATZ_LEISTE] == "einsaetze"
    assert op.laden(extra, tmp_path)[0].einsatz_leiste == "einsaetze"
    extra[op.SCHLUESSEL_EINSATZ_LEISTE] = "quatsch"
    assert op.laden(extra, tmp_path)[0].einsatz_leiste == "werkzeuge"


# Liste und Markierung

def test_liste_zeigt_einsaetze_mit_kennzeichen_und_markiert_den_offenen(fenster):
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    leiste = a.einsatz_leiste
    assert leiste.kennungen() == ["e_gf", "e_lang", "e_flach"]           # nach Name
    daten = {leiste.liste.item(i).data(ROLLE_KENNUNG): leiste.liste.item(i).data(ROLLE_ZEILEN)
             for i in range(leiste.liste.count())}
    name, masse, abzeichen, werkzeuge, flach = daten["e_flach"]
    assert (name, masse, abzeichen, werkzeuge, flach) == ("Zangen flach", "186 × 92 × 15,6 mm", "Flach",
                                                          "0 Werkzeuge", True)
    assert daten["e_gf"][1].startswith("3 × 1 × ") and daten["e_gf"][2] == "GF" and not daten["e_gf"][4]
    assert leiste.offene_kennung() is None                              # neuer Einsatz: keiner markiert
    assert a.oeffnen(ablage_pfad(fenster, "Ratschen"))
    assert leiste.offene_kennung() == "e_gf"
    a.speichern()                                                         # gespeichert: Markierung bleibt
    assert leiste.offene_kennung() == "e_gf"
    a.neu()
    assert leiste.offene_kennung() is None


def ablage_pfad(fenster, name: str):
    return fenster.einsatz_ansicht.einsatzordner() / f"{name}.json"


def test_neu_gespeicherter_einsatz_erscheint_in_der_leiste(fenster):
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    a.name_abfrage = lambda _vorschlag: "Neuer Bin"
    a.hinzufuegen("klotz")
    pfad = a.speichern()
    assert pfad is not None
    kennung = a.einsatz.kennung
    assert kennung in a.einsatz_leiste.kennungen() and a.einsatz_leiste.offene_kennung() == kennung


def test_suche_und_filter_der_leiste(fenster):
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    leiste = a.einsatz_leiste
    leiste.knopf_filter.setzen(bauart=fl.BAUART_FLACH)
    assert leiste.kennungen() == ["e_flach"] and leiste.knopf_filter.text() == "Filter (1)"
    leiste.knopf_filter.setzen(bauart=fl.BAUART_GRIDFINITY)
    assert sorted(leiste.kennungen()) == ["e_gf", "e_lang"]
    leiste.knopf_filter.zuruecksetzen()
    leiste.feld_suche.setText("Ratschen")
    assert leiste.kennungen() == ["e_gf"]
    assert a.feld_suche.text() == ""                                    # die Werkzeugliste hat ihre eigene Suche


# Doppelklick

def test_doppelklick_oeffnet_ohne_rueckfrage_wenn_nichts_offen(fenster):
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    gefragt = []
    a.rueckfrage = lambda titel, text: gefragt.append(titel) or True
    assert a.einsatz_leiste.doppelklick("e_flach")
    assert a.pfad is not None and ab.gleicher_pfad(a.pfad, ablage_pfad(fenster, "Zangen flach"))
    assert a.einsatz.kennung == "e_flach" and gefragt == []
    assert a.einsatz_leiste.offene_kennung() == "e_flach"
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ


def test_doppelklick_fragt_bei_ungespeicherten_aenderungen(fenster):
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    assert a.oeffnen(ablage_pfad(fenster, "Ratschen"))
    a.hinzufuegen("klotz")                                           # ungespeichert, mit Werkzeug
    assert a.geaendert
    gefragt = []
    a.rueckfrage = lambda titel, text: gefragt.append((titel, text)) or False      # „Nein“
    a.einsatz_leiste.doppelklick("e_flach")
    assert len(gefragt) == 1 and "Ratschen" in gefragt[0][1]
    assert a.einsatz.kennung == "e_gf" and a.geaendert                # alles bleibt
    assert a.einsatz_leiste.offene_kennung() == "e_gf"
    a.rueckfrage = lambda titel, text: gefragt.append((titel, text)) or True       # „Ja“, verwerfen
    a.einsatz_leiste.doppelklick("e_flach")
    assert len(gefragt) == 2
    assert a.einsatz.kennung == "e_flach" and not a.geaendert
    assert a.einsatz_leiste.offene_kennung() == "e_flach"


def test_doppelklick_auf_den_offenen_tut_nichts(fenster):
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    assert a.oeffnen(ablage_pfad(fenster, "Ratschen"))
    a.hinzufuegen("klotz")
    a.rueckfrage = lambda *_a: pytest.fail("keine Rückfrage beim offenen Einsatz")
    assert a.einsatz_leiste.doppelklick("e_gf")
    assert a.geaendert and len(a.einsatz.werkzeuge) == 1


def test_knopf_oeffnen_in_der_leiste(fenster):
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    leiste = a.einsatz_leiste
    leiste.liste.setCurrentRow(-1)
    leiste.liste.setCurrentItem(None)
    assert not leiste.knopf_oeffnen.isEnabled()
    assert leiste.waehlen("e_lang") and leiste.knopf_oeffnen.isEnabled()
    leiste.knopf_oeffnen.click()
    assert a.einsatz.kennung == "e_lang"


# Bauart im Filter und im Reiter Einsätze

def _datei(kennung: str, daten: dict) -> ab.Datei:
    from pathlib import Path
    return ab.Datei(kennung, kennung, Path(f"{kennung}.json"), daten)


def test_filter_bauart_und_einheiten_nur_fuer_gridfinity():
    gf = _datei("gf", {"breite": 5, "tiefe": 5, "hoehe": 6})
    flach = _datei("fl", {"breite": 1, "tiefe": 1, "bauart": "flach"})
    mit_faechern = _datei("fa", {"breite": 2, "tiefe": 2, "bauart": "flach", "faecher": {"x": []}})
    assert fl.bauart(gf.daten) == "gridfinity" and fl.bauart(flach.daten) == "flach"
    assert fl.bauart(mit_faechern.daten) == "gridfinity"              # Fächer: immer Gridfinity (wie Spur A)
    assert fl.bauart(None) == "gridfinity"
    z = fl.Filterzustand(fl.EINSATZ, bauart="flach")
    assert z.kriterien() == ["bauart"]
    assert [d.kennung for d in (gf, flach, mit_faechern) if fl.einsatz_passt(d, z)] == ["fl"]
    z = fl.Filterzustand(fl.EINSATZ, bauart="gridfinity")
    assert [d.kennung for d in (gf, flach, mit_faechern) if fl.einsatz_passt(d, z)] == ["gf", "fa"]
    # Größe und Höhe in Einheiten lassen flache Einsätze bei „Alle“ durch
    z = fl.Filterzustand(fl.EINSATZ, groesse=(3, 4))
    assert [d.kennung for d in (gf, flach, mit_faechern) if fl.einsatz_passt(d, z)] == ["fl"]
    z = fl.Filterzustand(fl.EINSATZ, hoehe=(1, 2))
    assert [d.kennung for d in (gf, flach) if fl.einsatz_passt(d, z)] == ["fl"]


def test_filterfeld_bauart_sperrt_einheiten(app):
    from werkzeugkontur.gui_filter import FilterKnopf
    k = FilterKnopf(fl.EINSATZ)
    feld = k.feld
    seg = feld.felder["bauart"]
    assert [b.text() for b in seg.knoepfe] == ["Alle", "Gridfinity", "Flach"]
    label, zeile = feld._bereich_zeilen["groesse"]
    assert zeile.isEnabled()
    seg.knoepfe[2].click()
    assert k.zustand.bauart == "flach" and k.text() == "Filter (1)"
    assert not zeile.isEnabled() and not feld._bereich_zeilen["hoehe"][1].isEnabled()
    assert "Gridfinity" in label.toolTip()
    k.zuruecksetzen()
    assert k.zustand.bauart is None and seg.index() == 0 and zeile.isEnabled()
    k.setzen(bauart="gridfinity")
    assert seg.index() == 1
    k.deleteLater()


def test_reiter_einsaetze_zeigt_bauart_und_filtert(app, ablage_ordner):
    ansicht = ge.EinsaetzeAnsicht(ab.Ablage(ablage_ordner / "Ablage"))
    ansicht.laden()
    texte = {ansicht.liste.item(i).data(ge.ROLLE_KENNUNG): ansicht.liste.item(i).text()
             for i in range(ansicht.liste.count())}
    assert "\n186 × 92 × 15,6 mm  ·  Flach  ·  0 Werkzeuge" in texte["e_flach"]
    assert "\n3 × 1 × " in texte["e_gf"] and "  ·  GF  ·  0 Werkzeuge" in texte["e_gf"]
    ansicht.knopf_filter.setzen(bauart="flach")
    assert [ansicht.liste.item(i).data(ge.ROLLE_KENNUNG) for i in range(ansicht.liste.count())] == ["e_flach"]
    assert ansicht.einsatz_waehlen("e_flach")
    assert ansicht.label_masse.text().startswith("Flach  ·  186 × 92 × 15,6 mm")
    ansicht.deleteLater()


def test_masse_flach_mit_und_ohne_modellfeld():
    e = em.Einsatz(name="X")
    daten = {"bauart": "flach", "flach_mass_mm": [120.5, 80], "flach_hoehe_mm": None}
    assert ge.ist_flach(e, daten) and not ge.ist_flach(e, {})
    assert ge.masse_text(e, {}, daten) == "120,5 × 80 × – mm"
    assert ge.bauart_kennzeichen(True) == "Flach" and ge.bauart_kennzeichen(False) == "GF"


def test_bibliothek_geaendert_bei_verdeckter_leiste_fuellt_beim_umschalten(fenster):
    # Fable-Prüfung 10.12.2026: Zeilentexte hängen an der Bibliothek, die verdeckte Leiste füllt beim Umschalten neu
    a = fenster.einsatz_ansicht
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    a.leiste_setzen(gui_einsatz.LEISTE_WERKZEUGE)
    leiste = a.einsatz_leiste
    gefuellt = []
    echt = leiste.fuellen
    leiste.fuellen = lambda: gefuellt.append(1) or echt()
    a._leiste_nachziehen(fuellen=True)
    assert leiste.veraltet and gefuellt == []
    a.leiste_setzen(gui_einsatz.LEISTE_EINSAETZE)
    assert gefuellt == [1] and not leiste.veraltet


def test_enter_auch_vom_ziffernblock(fenster):
    from PySide6.QtGui import QShortcut
    leiste = fenster.einsatz_ansicht.einsatz_leiste
    tasten = {s.key().toString() for s in leiste.liste.findChildren(QShortcut)}
    assert {"Return", "Enter"} <= tasten
