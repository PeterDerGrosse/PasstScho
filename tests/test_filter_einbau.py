# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 130: Filter in den Listen (Lastenheft der Suite S98): Designer, Planer und die Reiter der Bibliotheken."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import (BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, BEREICH_SCHUBLADE, REITER_EINSAETZE,
                                REITER_SCHUBLADEN, REITER_WERKZEUGE, Hauptfenster)
from werkzeugkontur.gui_bibliothek import ROLLE_KOPF
from werkzeugkontur.gui_einsatz import ROLLE_KENNUNG


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab",
                          katalog=Katalogdaten(hersteller="Wera")))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    bib.speichern(Eintrag("Ringschlüssel", _rechteck(150, 25), "Schlüssel", kennung="ring",
                          katalog=Katalogdaten(hersteller="Gedore")))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.einsatz_ansicht.hoehe_abfrage = lambda _e: 10.0
    f.einsatz_ansicht.name_abfrage = lambda v: v
    f.einsaetze_ansicht.rueckfrage = lambda _titel, _text: True
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.close()


def _speichern(fenster, name: str, *kennungen: str) -> Path:
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    assert a.neu() is not False
    a.eigenschaft_setzen("name", name)
    for i, k in enumerate(kennungen):
        a.hinzufuegen(k, 0, -30 + 30 * i)
    return a.speichern()


def _vorrat(fenster) -> list[str]:
    v = fenster.einsatz_ansicht.vorrat
    return [v.item(i).text().split("  ·  ")[0] for i in range(v.count()) if v.item(i).data(ROLLE_KENNUNG) is not None]


def _werkzeuge(fenster) -> list[str]:
    liste = fenster.bibliothek_ansicht.liste
    return [liste.item(i).text() for i in range(liste.count()) if not liste.item(i).data(ROLLE_KOPF)]


def test_designer_bibliotheksliste_mit_filter(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    k = a.knopf_filter
    assert k.parentWidget() is a.feld_suche.parentWidget()               # in der Zeile der Suche
    assert sorted(_vorrat(fenster)) == ["Klotz", "Ringschlüssel", "Stab"]
    assert k.ergebnis() == "3 Werkzeuge"
    k.setzen(hersteller="Wera")
    assert _vorrat(fenster) == ["Stab"] and k.ergebnis() == "1 von 3 Werkzeuge" and k.text() == "Filter (1)"
    k.setzen(hersteller=None, hoehe_fehlt=True)
    assert _vorrat(fenster) == ["Ringschlüssel"]
    k.setzen(hoehe_fehlt=False, laenge=(None, 100))
    a.feld_suche.setText("klo")                                           # Suche und Filter zusammen
    assert _vorrat(fenster) == ["Klotz"]
    a.feld_suche.clear()
    kat = k.feld.felder["kategorie"]
    werte = [kat.itemData(i) for i in range(kat.count())]
    assert werte[0] is None and {"Messzeug", "Schlüssel"} <= set(werte)        # Werte aus den Daten
    k.zuruecksetzen()
    assert len(_vorrat(fenster)) == 3


def test_unbenutzte_werkzeuge_im_reiter_und_im_designer(fenster):
    _speichern(fenster, "Mit Stab", "stab")
    a = fenster.einsatz_ansicht
    a.knopf_filter.setzen(nur_unbenutzt=True)
    assert sorted(_vorrat(fenster)) == ["Klotz", "Ringschlüssel"]
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    w.knopf_filter.setzen(nur_unbenutzt=True)
    assert _werkzeuge(fenster) == ["Klotz", "Ringschlüssel"] and "2 von 3" in w.label_anzahl.text()
    w.knopf_filter.setzen(breite=(22, None))                               # Breite 25 mm
    assert _werkzeuge(fenster) == ["Ringschlüssel"] and "1 von 3" in w.label_anzahl.text()
    assert w.werkzeug_zeigen("stab")                                       # Sprung: Filter fällt
    assert w.knopf_filter.anzahl_aktiv() == 0 and w.knopf_filter.text() == "Filter"


def test_planer_suche_nach_werkzeug_im_einsatz_und_filter(fenster):
    _speichern(fenster, "Messen", "stab")
    _speichern(fenster, "Blöcke", "klotz", "klotz")
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    s = fenster.schublade_ansicht
    assert sorted(s.listentexte()) == ["Blöcke", "Messen"]
    s.feld_suche.setText("wera")                                           # Hersteller des enthaltenen Werkzeugs
    assert s.listentexte() == ["Messen"] and s.listengruende() == ["enthält: Stab (Wera)"]   # Grund gedämpft
    s.einsatzliste.viewport().grab()                                       # zweizeilig zeichnen ohne Fehler
    s.feld_suche.setText("mess")                                           # Name: ohne Grund
    assert s.listentexte() == ["Messen"] and s.listengruende() == [""]
    s.feld_suche.clear()
    groessen = {d.daten["name"]: (d.daten["breite"], d.daten["tiefe"]) for d in s.einsaetze.dateien}
    s.knopf_filter.setzen(groesse=(None, 1))
    assert sorted(s.listentexte()) == sorted(n for n, (b, t) in groessen.items() if b <= 1 and t <= 1)
    s.knopf_filter.zuruecksetzen()
    s.knopf_filter.setzen(faecher=True)
    assert s.listentexte() == [] and s.knopf_filter.ergebnis().startswith("0 von 2")
    s.knopf_filter.setzen(faecher=False, nur_unbenutzt=True)
    assert sorted(s.listentexte()) == ["Blöcke", "Messen"]


def test_reiter_einsaetze_groesse_und_faecher(fenster):
    _speichern(fenster, "Eins", "klotz")
    a = fenster.einsatz_ansicht
    assert a.neu() is not False
    a.eigenschaft_setzen("name", "Breit")
    a.einsatz.breite, a.einsatz.tiefe = 4, 2
    a.speichern()
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    breite = {d.name: d.daten["breite"] for d in r.verz.dateien}
    gross = max(breite.values())
    r.knopf_filter.setzen(groesse=(gross, None))
    namen = [r.liste.item(i).text().splitlines()[0] for i in range(r.liste.count())]
    assert namen == [n for n, b in breite.items() if b >= gross and
                     next(d for d in r.verz.dateien if d.name == n).daten["tiefe"] >= gross]
    assert r.knopf_filter.ergebnis() == (f"{len(namen)} von 2 Einsätze" if len(namen) != 2 else "2 Einsätze")
    r.knopf_filter.setzen(groesse=(None, None), faecher=True)
    assert r.liste.count() == 0 and "0 von 2" in r.label_anzahl.text()
    r.knopf_filter.setzen(faecher=None, nur_unbenutzt=True)                # keine Schubladen: alle unbenutzt
    assert r.liste.count() == 2
    assert r.einsatz_waehlen(r.verz.dateien[0].kennung)


def test_reiter_schubladen_schrank(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    s = fenster.schubladen_ansicht
    s.neue_schublade("Werkstatt", 1)
    s.neue_schublade("Werkstatt", 2)
    s.neue_schublade("Keller", 1)
    schrank = s.knopf_filter.feld.felder["schrank"]
    assert [schrank.itemText(i) for i in range(schrank.count())] == [
        "Alle", "Keller › Schrank 1", "Werkstatt › Schrank 1", "Werkstatt › Schrank 2"]
    s.knopf_filter.setzen(schrank=("werkstatt", 2))
    texte = s.baumtexte()
    assert any("Schrank 2" in z for z in texte) and not any("Keller" in z for z in texte)
    assert s.label_anzahl.text().startswith("1 von 3") and s.knopf_filter.ergebnis().startswith("1 von 3")
    k = s.neue_schublade("Keller", 3)                                      # neue Schublade: Filter fällt
    assert s.gewaehlt().kennung == k and s.knopf_filter.anzahl_aktiv() == 0


# „Nur unbenutzte“: was am Bildschirm benutzt ist, zählt, auch ungespeichert (Nacharbeit Block 130)

def test_planer_offene_schublade_zaehlt_ungespeichert(fenster):
    _speichern(fenster, "Messen", "stab")
    _speichern(fenster, "Blöcke", "klotz")
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    k = fenster.schubladen_ansicht.neue_schublade("Werkstatt", 1)
    assert fenster.schublade_planen(k)
    s = fenster.schublade_ansicht
    s.innenmass_setzen(410, 300, 80)
    s.knopf_filter.setzen(nur_unbenutzt=True)
    assert sorted(s.listentexte()) == ["Blöcke", "Messen"]
    messen = next(d.kennung for d in s.einsaetze.dateien if d.daten["name"] == "Messen")
    index = s.ablegen_bei(messen, 60, 60)
    assert index is not None and s.geaendert                               # nicht gespeichert
    assert s.listentexte() == ["Blöcke"]                                   # nach dem Ablegen neu gefiltert
    assert s.platz_raeumen(messen, index)                                  # Exemplar bleibt in der Schublade
    assert s.listentexte() == ["Blöcke"]
    s.rueckgaengig()
    s.rueckgaengig()                                                       # Ablegen zurück: nicht mehr drin
    assert sorted(s.listentexte()) == ["Blöcke", "Messen"]


def test_designer_offener_einsatz_zaehlt_ungespeichert(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    assert a.neu() is not False
    a.knopf_filter.setzen(nur_unbenutzt=True)
    assert sorted(_vorrat(fenster)) == ["Klotz", "Ringschlüssel", "Stab"]
    pid = a.hinzufuegen("stab")
    assert sorted(_vorrat(fenster)) == ["Klotz", "Ringschlüssel"]           # ungespeichert schon benutzt
    assert a.entfernen([pid])
    assert sorted(_vorrat(fenster)) == ["Klotz", "Ringschlüssel", "Stab"]
    a.hinzufuegen("klotz")
    a.eigenschaft_setzen("name", "Gespeichert")
    assert a.speichern() is not None
    assert sorted(_vorrat(fenster)) == ["Ringschlüssel", "Stab"]
    assert a.neu() is not False                                            # gespeichert zählt weiter
    assert sorted(_vorrat(fenster)) == ["Ringschlüssel", "Stab"]


def test_reiter_werkzeuge_nach_geaenderten_einsaetzen(fenster):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    w.knopf_filter.setzen(nur_unbenutzt=True)
    assert _werkzeuge(fenster) == ["Klotz", "Ringschlüssel", "Stab"]
    _speichern(fenster, "Mit Klotz", "klotz")
    w.verwendung_vergessen()                                               # wie nach einer Änderung im Ordner
    assert _werkzeuge(fenster) == ["Ringschlüssel", "Stab"]


def test_reiter_einsaetze_nach_geaenderten_schubladen(fenster):
    _speichern(fenster, "Messen", "stab")
    _speichern(fenster, "Blöcke", "klotz")
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    fenster.reiter_setzen(REITER_EINSAETZE)
    r = fenster.einsaetze_ansicht
    r.knopf_filter.setzen(nur_unbenutzt=True)
    assert r.liste.count() == 2
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    sch = fenster.schubladen_ansicht
    k = sch.neue_schublade("Werkstatt", 1)
    messen = next(d.kennung for d in r.verz.dateien if d.name == "Messen")
    from werkzeugkontur import schubladen as sb
    pfad = sch.bestand.pfade[k]
    import json
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["einsaetze"] = [sb.Posten(messen).nach_json()]
    pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    r.fundorte_vergessen()                                                 # wie nach einer Änderung der Schubladen
    assert [r.liste.item(i).text().splitlines()[0] for i in range(r.liste.count())] == ["Blöcke"]
