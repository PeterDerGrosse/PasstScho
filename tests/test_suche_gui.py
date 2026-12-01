# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 54: Suchfeld je Reiter, Verwendet in und Liegt in mit Sprüngen (Lastenheft der Suite S49, B10)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen, schublade_ohne
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import REITER_EINSAETZE, REITER_SCHUBLADEN, REITER_WERKZEUGE, Hauptfenster
from werkzeugkontur.gui_einsaetze import KEIN_TREFFER

ARTIKEL = "05 020 1"
KETTE = "Werkstatt › Schrank 2 (Rollwagen) › Schublade 1 › Einsatz „Hoch“ (2×)"


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    """Ringschlüssel von Wera und Klotz in der Bibliothek. Einsatz Hoch enthält den Schlüssel zweimal und den Klotz,
    Flach den Schlüssel einmal, Leer nichts."""
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Ringschlüssel 10 mm", _rechteck(100, 20), "Schlüssel", hoehe_mm=10.0, kennung="ring",
                          katalog=Katalogdaten("Wera", ARTIKEL, "Joker Ringschlüssel", "10 mm")))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    for kennung, name, werkzeuge, bemerkung in (("hoch", "Hoch", ["ring", "ring", "klotz"], ""),
                                                ("flach", "Flach", ["ring"], "Reserve fürs Auto"),
                                                ("leer", "Leer", [], "")):
        e = em.Einsatz(name=name, hoehe=6, groesse_automatisch=False, bemerkung=bemerkung,
                       werkzeuge=[em.Platzierung(k, y_mm=30.0 * i) for i, k in enumerate(werkzeuge)])
        daten = {**e.nach_json(), "kennung": kennung}
        (einsaetze / f"{name}.json").write_text(json.dumps(daten), encoding="utf-8")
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


@pytest.fixture
def schubladen(fenster) -> dict[str, str]:
    """B10: Hoch liegt in Werkstatt › Schrank 2 (Rollwagen) › Schublade 1, der Schlüssel liegt in einer alten Datei lose im Keller
    (zählt nicht, S87), Flach in keiner Schublade. Dazu eine leere Schublade in Werkstatt › Schrank 1."""
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    k = {"w11": r.neue_schublade("Werkstatt", 1), "w21": r.neue_schublade("Werkstatt", 2),
         "k11": r.neue_schublade("Keller", 1)}
    schublade_belegen(r, k["w21"], "einsatz", "hoch")
    schublade_belegen(r, k["k11"], "werkzeug", "ring")
    r.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    return k


def _namen(liste) -> list[str]:
    return [liste.item(i).text().split("\n")[0] for i in range(liste.count())]


def test_werkzeuge_suche_auch_in_bezeichnung_und_groesse(fenster):
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    assert "Bezeichnung" in w.feld_suche.placeholderText()
    for text in ("joker", "JOKER 10 mm", ARTIKEL, "wera schlüssel"):
        w.feld_suche.setText(text)
        assert _namen(w.liste) == ["Ringschlüssel 10 mm"], text
    w.feld_suche.setText("joker klotz")
    assert _namen(w.liste) == []


def test_einsaetze_suche_mit_grund(fenster):
    fenster.reiter_setzen(REITER_EINSAETZE)
    e = fenster.einsaetze_ansicht
    e.feld_suche.setText("wera")
    assert _namen(e.liste) == ["Flach", "Hoch"]
    assert e.liste.item(0).text().split("\n")[-1] == "enthält: Ringschlüssel 10 mm (Wera)"
    assert "enthält: Ringschlüssel 10 mm (Wera)" in e.karte.fuer_item(e.liste.item(1)).text   # Karte (S97)
    assert "2 von 3 Einsätze" in e.label_anzahl.text()
    e.feld_suche.setText("reserve wera")                        # Bemerkung und Werkzeug: UND über die Ebenen
    assert _namen(e.liste) == ["Flach"]
    e.feld_suche.setText("hoch")                                # direkt: kein Grund, nur zwei Zeilen
    assert _namen(e.liste) == ["Hoch"] and len(e.liste.item(0).text().split("\n")) == 2
    e.feld_suche.setText("klotz wera")                          # zwei Werkzeuge tragen je ein Wort
    assert _namen(e.liste) == ["Hoch"]
    assert e.liste.item(0).text().endswith("enthält: Ringschlüssel 10 mm (Wera), Klotz")
    e.feld_suche.setText("gibtesnicht")
    assert e.mitte.currentWidget() is e.label_leer and e.label_leer.text() == KEIN_TREFFER
    e.feld_suche.setText("")
    assert _namen(e.liste) == ["Flach", "Hoch", "Leer"] and "von" not in e.label_anzahl.text()


def test_schubladen_suche_filtert_den_baum(fenster, schubladen):
    r = fenster.schubladen_ansicht
    r.feld_suche.setText(ARTIKEL)                               # B10: beide Fundorte
    assert r.baumtexte() == [
        "Werkstatt", "  Schrank 2 (Rollwagen)",
        "    Schublade 1  ·  1 Einsatz  —  Einsatz „Hoch“ enthält: Ringschlüssel 10 mm (Wera)"]
    assert "1 von 3 Schubladen" in r.label_anzahl.text()
    r.feld_suche.setText("Wera Rollwagen")                      # Wörter auf verschiedenen Ebenen
    assert r.baumtexte()[0] == "Werkstatt" and len(r.baumtexte()) == 3
    r.feld_suche.setText("werkstatt")                           # Ort: direkte Treffer ohne Grund
    assert r.baumtexte() == ["Werkstatt", "  Schrank 1", "    Schublade 1", "  Schrank 2 (Rollwagen)",
                             "    Schublade 1  ·  1 Einsatz"]
    r.feld_suche.setText("gibtesnicht")
    assert r.mitte.currentWidget() is r.label_leer and "passt" in r.label_leer.text()
    r.feld_suche.setText("")
    assert len(r.baumtexte()) == 8 and r.mitte.currentWidget() is r.baum


def test_schubladen_suche_weicht_neuer_schublade(fenster, schubladen):
    r = fenster.schubladen_ansicht
    r.feld_suche.setText("keller")
    r.waehlen(("schublade", schubladen["k11"]))
    neu = r.neue_schublade("Garage", 1)                          # passt nicht zur Suche: Suche wird geleert
    assert r.feld_suche.text() == "" and r.gewaehlt().kennung == neu
    r.feld_suche.setText("keller")
    assert r.gewaehlt() is None                                  # ausgeblendet, aber gemerkt
    r.feld_suche.setText("")
    assert r.gewaehlt().kennung == neu


def test_verwendet_in_mit_zwei_schubladen_und_spruengen(fenster, schubladen):
    """B10: „Verwendet in“ nennt die Schublade über den Einsatz und den Einsatz ohne Schublade ohne Ort; ein loses
    Werkzeug in einer alten Datei erscheint nicht (S87)."""
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    assert w.werkzeug_zeigen("ring")
    assert w.verwendet_texte() == ["Einsatz „Flach“", KETTE]
    w.verwendet_klicken(1)                                      # Kette: zur Schublade
    assert fenster.bibliotheken.index == REITER_SCHUBLADEN
    assert fenster.schubladen_ansicht.gewaehlt().kennung == schubladen["w21"]
    # Einsatz ohne Schublade: zum Einsatz, auch wenn die Suche im Reiter Einsätze ihn ausblendet
    fenster.reiter_setzen(REITER_EINSAETZE)
    fenster.einsaetze_ansicht.feld_suche.setText("hoch")
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w.verwendet_klicken(0)
    e = fenster.einsaetze_ansicht
    assert fenster.bibliotheken.index == REITER_EINSAETZE and e.gewaehlt().kennung == "flach"
    assert e.feld_suche.text() == ""


def test_verwendet_in_klotz_und_leer(fenster, schubladen):
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    assert w.werkzeug_zeigen("klotz")
    assert w.verwendet_texte() == ["Werkstatt › Schrank 2 (Rollwagen) › Schublade 1 › Einsatz „Hoch“"]
    bib = Bibliothek.oeffnen(fenster.ablage.bibliothek)
    bib.speichern(Eintrag("Neu", _rechteck(20, 20), kennung="neu"))
    w.laden()
    assert w.werkzeug_zeigen("neu") and w.verwendet_texte() == ["In keinem Einsatz und keiner Schublade."]


def test_liegt_in_springt_zur_schublade(fenster, schubladen):
    r = fenster.schubladen_ansicht
    r.feld_suche.setText("keller")                              # blendet die Schublade des Einsatzes aus
    fenster.reiter_setzen(REITER_EINSAETZE)
    e = fenster.einsaetze_ansicht
    assert e.einsatz_waehlen("hoch")
    assert e.fundort_texte() == ["Werkstatt › Schrank 2 (Rollwagen) › Schublade 1"]
    e.fundort_klicken(0)
    assert fenster.bibliotheken.index == REITER_SCHUBLADEN and r.gewaehlt().kennung == schubladen["w21"]
    assert r.feld_suche.text() == ""
    fenster.reiter_setzen(REITER_EINSAETZE)
    assert e.einsatz_waehlen("flach") and e.fundort_texte() == ["In keiner Schublade."]
    e.fundort_klicken(0)                                        # keine Schublade: kein Sprung
    assert fenster.bibliotheken.index == REITER_EINSAETZE


def test_rueckfrage_beim_loeschen_nennt_die_ganze_kette(fenster, schubladen):
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    fragen = []
    w.rueckfrage = lambda _titel, text: fragen.append(text) or False
    assert not w.loeschen("ring")
    for zeile in ("• Einsatz „Flach“", f"• {KETTE}"):
        assert zeile in fragen[0]
    assert "lose" not in fragen[0]


def test_verwendet_in_liest_nicht_bei_jedem_tastendruck(fenster, schubladen):
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    aufrufe = []
    echt = w.verwendung
    w.verwendung = lambda k: aufrufe.append(k) or echt(k)
    assert w.werkzeug_zeigen("ring")
    for text in ("R", "Ri", "Rin", "Ring"):
        w.feld_suche.setText(text)
    assert aufrufe == ["ring"] and w.verwendet_texte()[1] == KETTE
    fenster.reiter_setzen(REITER_SCHUBLADEN)                    # nach dem Umschalten frisch
    schublade_ohne(fenster.schubladen_ansicht, schubladen["w21"], "einsatz", "hoch")
    fenster.reiter_setzen(REITER_WERKZEUGE)
    assert w.verwendet_texte() == ["Einsatz „Flach“", "Einsatz „Hoch“ (2×)"] and aufrufe == ["ring", "ring"]
    # Liegt in im Reiter Einsätze ebenso
    fenster.reiter_setzen(REITER_EINSAETZE)
    e = fenster.einsaetze_ansicht
    orte = []
    echt_orte = e.fundorte
    e.fundorte = lambda k: orte.append(k) or echt_orte(k)
    assert e.einsatz_waehlen("hoch")
    for text in ("h", "ho", "hoc"):
        e.feld_suche.setText(text)
    assert orte == ["hoch"]
