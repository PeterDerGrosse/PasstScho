# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 109: übernommener Stand der Bibliothek im Einsatz."""

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import brep_dienst
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Herkunft, Katalogdaten
from werkzeugkontur.einsatz_export import export_inhalt
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, BEREICH_ERFASSUNG, Hauptfenster
from werkzeugkontur.gui_einsatz_stand import StandDialog

PRUEFBILDER = Path(os.environ["PRUEFBILDER"]) if os.environ.get("PRUEFBILDER") else None   # Prüfbilder nur auf Wunsch


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _laenge(t: em.Tasche) -> float:
    x0, _y0, x1, _y1 = t.rahmen()
    return round(x1 - x0 - 2 * t.rest_offset_mm, 3)


@pytest.fixture
def bib(tmp_path):
    b = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    b.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10, kennung="stab"))
    b.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    return b


def _einsatz(bib) -> em.Einsatz:
    e = em.Einsatz(breite=4, tiefe=2, werkzeuge=[em.Platzierung("stab", 0, 10), em.Platzierung("klotz", 0, -20)])
    em.staende_ergaenzen(e, bib)
    return e


# Modell

def test_schluessel_stabil_ueber_speichern_und_laden(bib, tmp_path):
    e = _einsatz(bib)
    s = e.werkzeuge[0].stand
    assert s.schluessel == em.eintrag_schluessel(bib.eintrag("stab")) and len(s.schluessel) == 64
    pfad = em.speichern(e, tmp_path / "e.json")
    neu = Bibliothek.oeffnen(bib.ordner)                            # 10 (int) wurde 10.0 in der Datei
    geladen = em.laden(pfad)
    assert geladen.werkzeuge[0].stand == s and em.stand_aktuell(geladen.werkzeuge[0], neu)
    assert em.Einsatz.aus_json(e.nach_json()).nach_json() == e.nach_json()
    # Herkunft, Tags, Katalog und Kategorie gehören nicht zum Stand
    x = bib.eintrag("stab")
    x.herkunft = Herkunft(bild="anderswo/foto.jpg")
    x.tags = ["Wera"]
    x.katalog = Katalogdaten("Knipex", "1", "", "")
    x.kategorie = "Zangen"
    bib.speichern(x)
    assert em.eintrag_schluessel(x) == s.schluessel and not em.stand_abweichungen(e, bib)


def test_von_hand_geaenderter_stand_faellt_beim_laden_weg(bib, tmp_path):
    e = _einsatz(bib)
    daten = e.nach_json()
    daten["staende"][daten["werkzeuge"][0]["stand"]]["hoehe_mm"] = 99.0
    pfad = tmp_path / "e.json"
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    assert em.laden(pfad).werkzeuge[0].stand is None and em.laden(pfad).werkzeuge[1].stand is not None


def test_abweichung_und_aenderungszeilen(bib):
    e = _einsatz(bib)
    x = bib.eintrag("stab")
    x.name, x.hoehe_mm, x.aussen = "Stab lang", 14.0, _rechteck(110, 20)
    x.innen = [_rechteck(5, 5)]
    x.standard = {"formen": [], "schnittlinien": [], "zonen": []}
    bib.speichern(x)
    [a] = em.stand_abweichungen(e, bib)
    assert a.kennung == "stab" and a.name == "Stab" and not a.fehlt
    assert a.zeilen == ["Name: Stab → Stab lang", "Höhe: 10 → 14 mm", "Kontur geändert (Fläche +10,0 %)",
                        "Innenkonturen: 0 → 1", "Standard geändert"]
    bib.loeschen("klotz")
    abw = em.stand_abweichungen(e, bib)
    assert [x.kennung for x in abw] == ["stab", "klotz"] and abw[1].fehlt and abw[1].bib_schluessel is None
    assert abw[1].zeilen == ["fehlt in der Bibliothek – alter Stand wird benutzt"]


def test_behaltener_stand_wirkt_in_taschen_und_export(bib):
    e = _einsatz(bib)
    x = bib.eintrag("stab")
    x.aussen, x.hoehe_mm = _rechteck(150, 20), 30.0
    bib.speichern(x)
    liste, befunde = em.taschen(e, bib)
    stab = next(t for t in liste if t.platzierung.kennung == "stab")
    assert _laenge(stab) == 100.0 and stab.tiefe_mm == 10.0 and em.ist_alter_stand(stab.eintrag)
    assert not befunde
    assert em.wirksamer_eintrag(e.werkzeuge[1], bib) is bib.eintrag("klotz")   # unverändert: die Bibliothek
    werkzeug = export_inhalt(e, bib).weitere[0]                     # Layer Werkzeug: Konturen wie gerechnet
    breiten = sorted(round(max(s.start[0] for s in k.segmente) - min(s.start[0] for s in k.segmente), 3)
                     for k in werkzeug.konturen)
    assert breiten == [40.0, 100.0]                                 # DXF/SVG mit dem alten Stand
    alt = brep_dienst.stand_schluessel(e, bib)
    assert em.stand_uebernehmen(e, bib, ["stab"]) == 1
    liste, _ = em.taschen(e, bib)
    assert _laenge(next(t for t in liste if t.platzierung.kennung == "stab")) == 150.0
    assert brep_dienst.stand_schluessel(e, bib) != alt


def test_fehlendes_werkzeug_nutzt_die_kopie(bib):
    e = _einsatz(bib)
    bib.loeschen("stab")
    liste, befunde = em.taschen(e, bib)
    assert len(liste) == 2 and [b.art for b in befunde] == ["stand_fehlt"]
    stab = next(t for t in liste if t.platzierung.kennung == "stab")
    assert stab.eintrag.name == "Stab" and stab.eintrag.ordner is None and _laenge(stab) == 100.0
    assert em.wirksame_eintraege(e, bib)["stab"].hoehe_mm == 10.0
    ohne = em.Einsatz(werkzeuge=[em.Platzierung("stab")])           # ohne Stand bleibt es „fehlt“
    assert [b.art for b in em.taschen(ohne, bib)[1]] == ["fehlt"]


def test_brep_schluessel_ohne_herkunft(bib):
    e = _einsatz(bib)
    alt = brep_dienst.stand_schluessel(e, bib)
    x = bib.eintrag("stab")
    x.herkunft = Herkunft(bild="relativ/foto.jpg", datum="2026-11-26T10:00:00")
    bib.speichern(x)
    assert brep_dienst.stand_schluessel(e, bib) == alt


def test_kern_stand_nach_tiefe_ohne_zuschlag(bib, monkeypatch):
    """Nacharbeit Block 146: Standardtiefe ohne + 1 mm und flach nur Ecklöcher bauen anders; gespeicherte STEP aus
    dem alten Stand (136.3) dürfen nicht mehr passen."""
    assert tuple(map(int, brep_dienst.KERN_STAND.split("."))) >= (146, 1)
    e = _einsatz(bib)
    neu = brep_dienst.stand_schluessel(e, bib)
    monkeypatch.setattr(brep_dienst, "KERN_STAND", "136.3")
    assert brep_dienst.stand_schluessel(e, bib) != neu


def test_hoehe_nachziehen_nur_das_feld_bei_altem_stand(bib):
    e = _einsatz(bib)
    x = bib.eintrag("stab")
    x.aussen = _rechteck(120, 20)
    bib.speichern(x)                                                # nicht übernommen
    vorher = em.eintrag_schluessel(x)
    x.hoehe_mm = 20.0
    bib.speichern(x)
    assert em.stand_nachziehen(e, "stab", vorher, x, ("hoehe_mm",))
    s = e.werkzeuge[0].stand
    assert s.daten["hoehe_mm"] == 20.0 and len(s.daten["aussen"]) == 4 and s.daten["aussen"][1][0] == 100.0
    assert s.schluessel == em.stand_schluessel_aus(s.daten)


def test_dialog_liste_und_pruefbild(fenster, app, bib):
    e = _einsatz(bib)
    x = bib.eintrag("stab")
    x.name, x.hoehe_mm, x.aussen = "Stab lang", 14.0, _rechteck(103.2, 20)
    bib.speichern(x)
    bib.loeschen("klotz")
    d = StandDialog(fenster, "Messzeug oben", em.stand_abweichungen(e, bib))   # mit dem Stil des Fensters
    assert d.uebernehmen() == ["stab"] and d.knopf_uebernehmen.text() == "Übernehmen"
    assert d.knopf_behalten.text() == "Alten Stand behalten"
    assert d.baum.topLevelItem(0).child(1).text(0).strip() == "Höhe: 10 → 14 mm"
    if PRUEFBILDER is not None and PRUEFBILDER.is_dir():
        d.show()
        app.processEvents()
        d.grab().save(str(PRUEFBILDER / "b109_stand_dialog.png"))
    d.close()


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, bib):
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    a.hoehe_abfrage = lambda _e: pytest.fail("Höhenabfrage unerwartet")
    yield f
    f.close()


class Fragen(list):
    def __init__(self, antwort) -> None:
        super().__init__()
        self.antwort = antwort

    def __call__(self, name, abweichungen):
        self.append([(a.kennung, list(a.zeilen)) for a in abweichungen])
        return list(self.antwort)


def _datei(fenster, bib, mit_stand: bool = True) -> Path:
    e = em.Einsatz(name="Messzeug", breite=4, tiefe=2, groesse_automatisch=False,
                   werkzeuge=[em.Platzierung("stab", 0, 10), em.Platzierung("klotz", 0, -20)])
    if mit_stand:
        em.staende_ergaenzen(e, bib)
    return em.speichern(e, fenster.ablage.einsaetze / "Messzeug.json")


def _hoehe_aendern(fenster, kennung: str, hoehe: float) -> None:
    b = fenster.bibliothek_dienst.sicherstellen(fenster.ablage)
    x = b.eintrag(kennung)
    x.hoehe_mm = hoehe
    b.speichern(x)


def test_alte_einsaetze_still_ergaenzt(fenster, bib):
    pfad = _datei(fenster, bib, mit_stand=False)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])
    assert fenster.einsatz_oeffnen(pfad)
    assert all(p.stand is not None for p in a.einsatz.werkzeuge) and not a.geaendert and a.stand_frage == []
    assert "stand" not in json.loads(pfad.read_text(encoding="utf-8"))["werkzeuge"][0]   # erst beim Speichern


def test_wechsel_fragt_einmal_behalten_wirkt(fenster, bib):
    pfad = _datei(fenster, bib)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])
    assert fenster.einsatz_oeffnen(pfad) and a.stand_frage == []
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    _hoehe_aendern(fenster, "stab", 14.0)
    assert fenster.bereich_setzen(BEREICH_EINSATZ)
    assert a.stand_frage == [[("stab", ["Höhe: 10 → 14 mm"])]]
    stab = next(t for t in a.taschen_liste if t.platzierung.kennung == "stab")
    assert stab.tiefe_mm == 10.0 and not a.geaendert                # alter Stand: 10 mm
    assert "(alter Stand)" in a.tabelle.item(0, 0).text()
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    fenster.bereich_setzen(BEREICH_EINSATZ)                         # ohne neue Änderung: keine Frage
    assert len(a.stand_frage) == 1
    _hoehe_aendern(fenster, "stab", 16.0)
    fenster.bereich_setzen(BEREICH_EINSATZ)                         # neuer Stand der Bibliothek: wieder
    assert len(a.stand_frage) == 2 and a.stand_frage[1] == [("stab", ["Höhe: 10 → 16 mm"])]


def test_werkzeughoehe_zeigt_stand_und_abweichende_bibliothek(fenster, bib):
    """Nacharbeit Block 146: die graue Zeile nennt die wirksame Höhe (Stand), die abweichende Bibliothek dahinter."""
    pfad = _datei(fenster, bib)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])                                      # behalten: Stand 10 mm
    assert fenster.einsatz_oeffnen(pfad)
    stab = next(p.id for p in a.einsatz.werkzeuge if p.kennung == "stab")
    a.waehlen(stab)
    assert a.label_wz_hoehe.text() == "Werkzeughöhe 10,0 mm"
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    _hoehe_aendern(fenster, "stab", 14.0)
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a.waehlen(stab)
    assert a.label_wz_hoehe.text() == "Werkzeughöhe 10,0 mm · Bibliothek 14,0 mm"
    assert a.label_taschen_hoehe.text() == "Werkzeughöhen 5,0 bis 10,0 mm"     # wirksame Höhen
    fenster.bibliothek_dienst.sicherstellen(fenster.ablage).loeschen("stab")
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a.waehlen(stab)
    assert a.label_wz_hoehe.text() == "Werkzeughöhe 10,0 mm · nicht in der Bibliothek"


def test_uebernehmen_ist_ein_schritt(fenster, bib):
    pfad = _datei(fenster, bib)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen(["stab", "klotz"])
    fenster.einsatz_oeffnen(pfad)
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    _hoehe_aendern(fenster, "stab", 14.0)
    _hoehe_aendern(fenster, "klotz", 7.0)
    schritte = len(a.verlauf._zurueck)
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert [k for k, _z in a.stand_frage[0]] == ["stab", "klotz"]
    assert len(a.verlauf._zurueck) == schritte + 1 and a.geaendert
    assert {t.platzierung.kennung: t.tiefe_mm for t in a.taschen_liste} == {"stab": 14.0, "klotz": 7.0}
    assert not em.stand_abweichungen(a.einsatz, a.bib) and "übernommen" in a.letzte_meldung
    a.rueckgaengig()
    assert {t.platzierung.kennung: t.tiefe_mm for t in a.taschen_liste} == {"stab": 10.0, "klotz": 5.0}


def test_oeffnen_prueft_nur_einmal(fenster, bib):
    pfad = _datei(fenster, bib)
    _hoehe_aendern(fenster, "stab", 14.0)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    assert fenster.einsatz_oeffnen(pfad)
    assert len(a.stand_frage) == 1 and fenster.bereiche.currentIndex() == BEREICH_EINSATZ
    neu = Fragen([])                                                # ausdrücklich geöffnet: wieder gefragt
    a.stand_frage = neu
    assert a.oeffnen(pfad) and len(neu) == 1                        # Öffnen im Designer prüft selbst


def test_neue_platzierungen_und_hoehe_aus_dem_einsatz(fenster, bib):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])
    id1 = a.hinzufuegen("stab")
    p = a.einsatz.platzierung(id1)
    assert p.stand is not None and p.stand.schluessel == em.eintrag_schluessel(a.bib.eintrag("stab"))
    a.waehlen(id1)
    a.duplizieren()
    assert len({q.stand for q in a.einsatz.werkzeuge}) == 1
    assert a.hoehe_eintragen("stab", 14.0)                          # schreibt in die Bibliothek, Stand zieht nach
    assert all(q.stand.daten["hoehe_mm"] == 14.0 for q in a.einsatz.werkzeuge)
    assert not em.stand_abweichungen(a.einsatz, a.bib)
    a.rueckgaengig()
    assert a.bib.eintrag("stab").hoehe_mm == 10.0
    assert all(q.stand.daten["hoehe_mm"] == 10.0 for q in a.einsatz.werkzeuge)
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert a.stand_frage == []


# Review-Befunde Block 109

def test_staende_einmal_je_einsatz_und_kompakt(bib, tmp_path):
    e = _einsatz(bib)
    e.werkzeuge.append(e.werkzeuge[0].kopie(x_mm=50.0))
    daten = e.nach_json()
    assert len(daten["staende"]) == 2 and all(isinstance(w["stand"], str) for w in daten["werkzeuge"])
    pfad = em.speichern(e, tmp_path / "e.json")
    text = pfad.read_text(encoding="utf-8")
    zeilen = text.splitlines()
    assert sum('"aussen"' in z for z in zeilen) == 2 and len(zeilen) < 120   # eine Zeile je Stand
    geladen = em.laden(pfad)
    assert [w.stand for w in geladen.werkzeuge] == [w.stand for w in e.werkzeuge]
    # die erste Schreibweise (Daten an jeder Platzierung) bleibt lesbar
    alt = json.loads(text)
    for w in alt["werkzeuge"]:
        w["stand"] = {"schluessel": w["stand"], "daten": alt["staende"][w["stand"]]}
    del alt["staende"]
    assert em.Einsatz.aus_json(alt).werkzeuge[2].stand == e.werkzeuge[0].stand
    assert em.einsatz_aus_daten(json.loads(text)).werkzeuge[0].stand == e.werkzeuge[0].stand


def test_geloeschtes_werkzeug_behaelt_die_code_felder(bib):
    x = bib.eintrag("stab")
    x.katalog = Katalogdaten("Wera", "05 123", "Prüfstab", "100 mm")
    bib.speichern(x)
    e = _einsatz(bib)
    schluessel = e.werkzeuge[0].stand.schluessel
    x.katalog = Katalogdaten("Knipex", "1", "", "")                 # Katalog wirkt ohne Rückfrage, Schlüssel bleibt
    bib.speichern(x)
    assert em.eintrag_schluessel(x) == schluessel
    bib.loeschen("stab")
    kopie = em.wirksamer_eintrag(e.werkzeuge[0], bib)
    assert kopie.katalog == Katalogdaten("Wera", "05 123", "Prüfstab", "100 mm")
    assert em.werkzeug_daten(kopie)["artikelnummer"] == "05 123"


def test_suche_findet_geloeschtes_werkzeug_unter_altem_namen(bib):
    from werkzeugkontur import suche
    from werkzeugkontur.ablage import Datei
    e = _einsatz(bib)
    bib.loeschen("stab")
    datei = Datei("e1", "Messzeug", Path("Messzeug.json"), e.nach_json())
    assert suche.treffer(suche.einsatz_knoten(datei, bib.eintraege), "stab") is not None
    assert "Stab" in suche.treffer(suche.einsatz_knoten(datei, bib.eintraege), "stab")


def _kontur_aendern(fenster, kennung: str, laenge: float) -> None:
    b = fenster.bibliothek_dienst.sicherstellen(fenster.ablage)
    x = b.eintrag(kennung)
    x.aussen = _rechteck(laenge, 20)
    b.speichern(x)


def test_alter_einsatz_behaelt_den_stand_auch_nach_erneutem_oeffnen(fenster, bib):
    pfad = _datei(fenster, bib, mit_stand=False)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])
    assert fenster.einsatz_oeffnen(pfad) and not a.geaendert
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    _kontur_aendern(fenster, "stab", 150)
    fenster.bereich_setzen(BEREICH_EINSATZ)                         # „Alten Stand behalten“
    assert len(a.stand_frage) == 1 and not a.geaendert
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    assert daten["staende"] and all(isinstance(w.get("stand"), str) for w in daten["werkzeuge"])
    a.neu(fragen=False)
    assert a.oeffnen(pfad)                                          # erneut: alter Stand, wieder gefragt
    stab = next(t for t in a.taschen_liste if t.platzierung.kennung == "stab")
    assert _laenge(stab) == 100.0 and len(a.stand_frage) == 2


def test_rechtsklick_uebernimmt_und_hinzufuegen_mit_altem_stand(fenster, bib):
    pfad = _datei(fenster, bib)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])
    fenster.einsatz_oeffnen(pfad)
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    _hoehe_aendern(fenster, "stab", 14.0)
    fenster.bereich_setzen(BEREICH_EINSATZ)
    stab = next(p for p in a.einsatz.werkzeuge if p.kennung == "stab")
    neu = a.einsatz.platzierung(a.hinzufuegen("stab", 0, 40))       # bekommt den alten Stand der anderen
    assert "alter Stand" in a.letzte_meldung and neu.stand == stab.stand
    a.waehlen(stab.id)
    assert a._alte_kennungen({stab.id}) == ["stab"]
    assert a.stand_uebernehmen([stab.id]) and not em.stand_abweichungen(a.einsatz, a.bib)
    assert {t.tiefe_mm for t in a.taschen_liste if t.platzierung.kennung == "stab"} == {14.0}


def test_hoehe_aus_dem_einsatz_gegen_den_wirksamen_stand(fenster, bib):
    pfad = _datei(fenster, bib)
    a = fenster.einsatz_ansicht
    a.stand_frage = Fragen([])
    fenster.einsatz_oeffnen(pfad)
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    _hoehe_aendern(fenster, "stab", 14.0)
    fenster.bereich_setzen(BEREICH_EINSATZ)                         # abgelehnt: der Einsatz rechnet mit 10
    assert a.hoehe_eintragen("stab", 14.0)                          # Bibliothek hat schon 14, der Stand nicht
    assert all(p.stand.daten["hoehe_mm"] == 14.0 for p in a.einsatz.werkzeuge if p.kennung == "stab")


def test_einsatz_oeffnen_klaert_erst_die_details(fenster, bib):
    pfad = _datei(fenster, bib)
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    w = fenster.bibliothek_ansicht
    w.frage = lambda _t, _x: "abbrechen"
    w.eintrag_waehlen("stab")
    w.feld_name.setText("Stab neu")
    w.feld_name.editingFinished.emit()
    assert not fenster.einsatz_oeffnen(pfad)
    assert fenster.einsatz_ansicht.pfad is None and fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK
