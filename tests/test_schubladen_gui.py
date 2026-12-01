# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 53 und 78: Reiter Schubladen (Lastenheft der Suite S46 bis S48, S75, S87)."""

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur import schubladen as sb
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import REITER_EINSAETZE, REITER_SCHUBLADEN, REITER_WERKZEUGE, Hauptfenster


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    """Hauptordner mit Stab und Klotz in der Bibliothek und zwei Einsätzen (Hoch: 6 Einheiten, Flach: 3)."""
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    for kennung, name, hoehe in (("hoch", "Hoch", 6), ("flach", "Flach", 3)):
        e = em.Einsatz(name=name, hoehe=hoehe, groesse_automatisch=False)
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


def _reiter(fenster):
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    return fenster.schubladen_ansicht


def _werkstatt(r) -> dict[str, str]:
    """Werkstatt mit Schrank 1 (Schubladen 1 und 2) und Schrank 2 (Schublade 1), Keller mit Schrank 1."""
    k = {}
    k["w11"] = r.neue_schublade("Werkstatt", 1)
    k["w12"] = r.neue_schublade("Werkstatt", 1)
    k["w21"] = r.neue_schublade("Werkstatt", 2)
    k["k11"] = r.neue_schublade("Keller", 1)
    return k


def test_reiter_angemeldet_und_leer(fenster, app):
    fenster.show()
    r = _reiter(fenster)
    app.processEvents()
    assert fenster.bibliotheken.aktive_ansicht is r and r.isVisible()
    assert r.mitte.currentWidget() is r.label_leer and r.knopf_neu.isEnabled()
    assert not r.knopf_duplizieren.isEnabled() and not r.knopf_loeschen.isEnabled()
    # kein Inhaltsfeld mehr (S87): weder Bibliotheksfeld noch Filter, „Hinzufügen“ oder Anzahl-Tabellen
    for name in ("bibliotheksfeld", "feld_filter", "knopf_hinzufuegen", "tabelle_einsaetze", "tabelle_werkzeuge",
                 "hinzufuegen", "anzahl_setzen", "posten_entfernen", "ablegen", "werkzeug_zeigen"):
        assert not hasattr(r, name), name
    assert "Hinzufügen" not in [k.text() for k in r.findChildren(QPushButton)]
    assert not r.acceptDrops() and not r.seiten.widget(3).acceptDrops()


def test_neue_schublade_baum_und_sortierung(fenster, ordner):
    r = _reiter(fenster)
    k = _werkstatt(r)
    assert r.neue_schublade() is not None                   # Auswahl: Keller › Schrank 1 › Schublade 1
    assert r.bestand.finden(r.gewaehlt().kennung).nummer == 2
    r.waehlen(("schrank", "Werkstatt", 1))
    k["w13"] = r.neue_schublade()                            # übernimmt Ort und Schrank, nächste freie Nummer
    s = r.bestand.finden(k["w13"])
    assert (s.ort, s.schrank, s.nummer) == ("Werkstatt", 1, 3)
    for _ in range(8):
        r.waehlen(("schrank", "Werkstatt", 1))
        r.neue_schublade()
    assert r.baumtexte()[:6] == ["Keller", "  Schrank 1", "    Schublade 1", "    Schublade 2", "Werkstatt",
                                 "  Schrank 1"]
    werkstatt = r.baumtexte()[6:]
    assert werkstatt[:2] == ["    Schublade 1", "    Schublade 2"] and werkstatt[9] == "    Schublade 10"
    assert werkstatt[-2:] == ["  Schrank 2", "    Schublade 1"]
    assert (ordner / "Schubladen" / "Werkstatt-1-1.json").is_file()
    assert json.loads((ordner / "Schubladen" / sb.SCHRAENKE).read_text(encoding="utf-8"))["schraenke"] == [
        {"ort": "Keller", "schrank": 1, "bemerkung": ""}, {"ort": "Werkstatt", "schrank": 1, "bemerkung": ""},
        {"ort": "Werkstatt", "schrank": 2, "bemerkung": ""}]


def test_felder_bearbeiten_mit_eindeutigkeit_und_rueckgaengig(fenster, ordner):
    r = _reiter(fenster)
    k = _werkstatt(r)
    r.waehlen(("schublade", k["w12"]))
    assert r.seiten.currentIndex() == 3 and r.label_nummer_hinweis.text() == "von oben nach unten zählen"
    assert r.feld_ort.werte() == ["Keller", "Werkstatt"] and not r.feld_ort.ist_neu()
    r.feld_nummer.setValue(1)
    r.feld_nummer.editingFinished.emit()
    assert "Werkstatt › Schrank 1 › Schublade 1 gibt es schon" in r.letzte_meldung
    assert r.bestand.finden(k["w12"]).nummer == 2 and r.feld_nummer.value() == 2      # Feld zurückgesetzt
    r.feld_ort.setText("Garage")
    assert r.feld_ort.ist_neu()
    r.feld_ort.editingFinished.emit()
    assert r.bestand.finden(k["w12"]).ort == "Garage" and r.label_titel.text() == "Garage › Schrank 1 › Schublade 2"
    r.feld_bemerkung.setPlainText("Schraubendreher")
    r.feld_bemerkung.fertig.emit()
    r.felder_mass["hoehe"].setValue(55.5)
    r.felder_mass["hoehe"].editingFinished.emit()
    s = r.bestand.finden(k["w12"])
    assert s.bemerkung == "Schraubendreher" and s.innenmass == sb.Innenmass(None, None, 55.5)
    roh = json.loads(r.bestand.pfade[k["w12"]].read_text(encoding="utf-8"))
    assert roh["innenmass"] == {"hoehe": 55.5} and roh["ort"] == "Garage"
    assert "    Schublade 2 (Schraubendreher)" in r.baumtexte()
    fenster.rueckgaengig()                                    # Innenmaß
    fenster.rueckgaengig()                                    # Bemerkung
    fenster.rueckgaengig()                                    # Ort
    s = r.bestand.finden(k["w12"])
    assert (s.ort, s.bemerkung, s.innenmass.leer) == ("Werkstatt", "", True) and r.gewaehlt().kennung == k["w12"]
    fenster.wiederholen()
    assert r.bestand.finden(k["w12"]).ort == "Garage" and "Wiederholt: Platz" in fenster.statusBar().currentMessage()


def test_ort_umbenennen_und_schrank_umnummerieren_im_baum(fenster, ordner):
    r = _reiter(fenster)
    k = _werkstatt(r)
    r.waehlen(("schrank", "Werkstatt", 2))
    r.schrank_bemerkung.setText("Rollwagen")
    r.schrank_bemerkung.editingFinished.emit()
    assert "  Schrank 2 (Rollwagen)" in r.baumtexte()
    r.waehlen(("ort", "Werkstatt"))
    assert r.seiten.currentIndex() == 1
    r.feld_ortsname.setText("Garage")
    r.feld_ortsname.editingFinished.emit()
    assert r.bestand.orte() == ["Garage", "Keller"] and r.baum.currentItem().text(0) == "Garage"
    assert all(r.bestand.finden(k[x]).ort == "Garage" for x in ("w11", "w12", "w21"))
    r.feld_ortsname.setText("keller")                         # Keller hat Schrank 1, Schublade 1 schon
    r.feld_ortsname.editingFinished.emit()
    assert "Keller › Schrank 1 › Schublade 1 gibt es schon" in r.letzte_meldung
    assert r.bestand.orte() == ["Garage", "Keller"]
    r.waehlen(("schrank", "Garage", 2))
    r.schrank_nummer.setValue(1)
    r.schrank_nummer.editingFinished.emit()
    assert "gibt es schon" in r.letzte_meldung and r.schrank_nummer.value() == 2
    r.schrank_nummer.setValue(7)
    r.schrank_nummer.editingFinished.emit()
    assert r.bestand.finden(k["w21"]).schrank == 7 and r.bestand.schrank_text("Garage", 7) == "Schrank 7 (Rollwagen)"
    fenster.rueckgaengig()
    fenster.rueckgaengig()                                    # beide Schritte, je ein Schritt für alle Dateien
    b = sb.lesen(ordner / "Schubladen")
    assert b.orte() == ["Keller", "Werkstatt"] and b.schrank_text("Werkstatt", 2) == "Schrank 2 (Rollwagen)"


def _plaetze_legen(r, kennung: str, *eintraege) -> None:
    """Plätze wie der Planer in die Datei der Schublade schreiben: (Kennung, Zelle x, Zelle y) je Exemplar."""
    alt = sb.lesen(r.ordner)
    neu = alt.kopie()
    s = neu.finden(kennung)
    plan = sp.plan_fuer(s)
    for posten, x, y in eintraege:
        pz.hinzufuegen(s, plan, posten, pz.Platz("f1", x, y))
    sb.aenderung(r.ordner, alt, neu).anwenden()
    r.laden()


def _inhalt(r) -> list[str]:
    return [r.liste_inhalt.item(i).text() for i in range(r.liste_inhalt.count())]


def test_inhalt_lesend_aus_dem_plan_mit_anzahl_und_sprung(fenster):
    r = _reiter(fenster)
    k = _werkstatt(r)
    r.innenmass_setzen(k["w11"], 510, 335, 100)
    r.waehlen(("schublade", k["w11"]))
    assert _inhalt(r) == ["Inhalt im Planer festlegen („Planen“ oben rechts)."]      # leer: Hinweis, kein Eintrag
    assert r.liste_inhalt.item(0).data(Qt.UserRole + 43) is None
    sprung = []
    r.einsatz_zeigen.connect(sprung.append)
    r.inhalt_klicken(0)
    assert sprung == []
    # zwei Hoch (platziert), ein Einsatz, den es nicht mehr gibt, zweimal
    _plaetze_legen(r, k["w11"], ("hoch", 0, 0), ("hoch", 3, 0), ("weg", 0, 3), ("weg", 1, 3))
    assert _inhalt(r) == ["2 × Hoch", "2 × weg – fehlt"]
    assert "    Schublade 1  ·  4 Einsätze" in r.baumtexte()
    r.inhalt_klicken(1)                                       # fehlender Einsatz: kein Sprung
    assert sprung == []
    r.inhalt_klicken(0)
    assert sprung == ["hoch"]
    # nichts im Detailfeld ändert die Datei
    vorher = r.bestand.pfade[k["w11"]].read_bytes()
    for i in range(r.liste_inhalt.count()):
        r.inhalt_klicken(i)
    assert r.bestand.pfade[k["w11"]].read_bytes() == vorher


def test_exemplare_ohne_platz_stehen_als_nicht_platziert_da(fenster):
    """Alte Dateien: Anzahl ohne Plätze oder mit mehr Exemplaren als Plätzen. Nichts verschwindet, die Datei bleibt."""
    r = _reiter(fenster)
    k = _werkstatt(r)
    schublade_belegen(r, k["w11"], "einsatz", "hoch", 3)                # ohne Innenmaß: kein Plan, 0 platziert
    schublade_belegen(r, k["w11"], "einsatz", "weg")                   # Einsatz gibt es nicht
    r.waehlen(("schublade", k["w11"]))
    assert _inhalt(r) == ["3 × Hoch · nicht platziert", "1 × weg – fehlt · nicht platziert"]
    r.innenmass_setzen(k["w11"], 510, 335, 100)
    _plaetze_legen(r, k["w11"], ("hoch", 0, 0))
    r.waehlen(("schublade", k["w11"]))
    assert _inhalt(r)[:2] == ["1 × Hoch", "2 × Hoch · nicht platziert"]
    roh = json.loads(r.bestand.pfade[k["w11"]].read_text(encoding="utf-8"))
    assert [(p["kennung"], p["anzahl"]) for p in roh["einsaetze"]] == [("hoch", 3), ("weg", 1)]


def test_lose_werkzeuge_alter_dateien_bleiben_erhalten_aber_unsichtbar(fenster, ordner):
    r = _reiter(fenster)
    k = _werkstatt(r)
    schublade_belegen(r, k["w12"], "werkzeug", "stab", 3)               # wie eine Datei aus Block 53 bis 77
    r.waehlen(("schublade", k["w12"]))
    assert _inhalt(r) == ["Inhalt im Planer festlegen („Planen“ oben rechts)."]
    assert "    Schublade 2" in r.baumtexte()                          # ohne „1 Werkzeug“
    pfad = r.bestand.pfade[k["w12"]]
    # Bearbeiten in der Oberfläche schreibt sie unverändert zurück
    assert r.bemerkung_setzen(k["w12"], "Bits")
    roh = json.loads(pfad.read_text(encoding="utf-8"))
    assert roh["werkzeuge"] == [{"kennung": "stab", "anzahl": 3}] and roh["bemerkung"] == "Bits"
    fenster.reiter_setzen(REITER_WERKZEUGE)
    assert fenster.bibliothek_ansicht.verwendet_in("stab") == []
    assert fenster.fundorte("werkzeug", "stab") == []


def test_hoehenwarnung_in_den_details(fenster):
    r = _reiter(fenster)
    k = _werkstatt(r)
    schublade_belegen(r, k["w11"], "einsatz", "hoch")
    schublade_belegen(r, k["w11"], "einsatz", "flach")
    r.waehlen(("schublade", k["w11"]))
    assert r.label_hoehe.isHidden()
    assert r.innenmass_setzen(k["w11"], 0, 0, 40)
    assert not r.label_hoehe.isHidden()
    assert r.label_hoehe.text() == "Einsatz „Hoch“ ist 46,4 mm hoch, nutzbar sind 40 mm."
    item = r.baum.currentItem()
    assert item.toolTip(0) == "" and "46,4 mm" in r.baum_karte.fuer_item(item).text   # Karte statt Tooltip (S97)


def test_duplizieren_und_loeschen(fenster, ordner):
    r = _reiter(fenster)
    k = _werkstatt(r)
    schublade_belegen(r, k["w21"], "einsatz", "hoch", 2)
    r.bemerkung_setzen(k["w21"], "Zangen")
    r.waehlen(("schublade", k["w21"]))
    r.knopf_duplizieren.click()
    kopie = r.gewaehlt()
    assert kopie.kennung != k["w21"] and (kopie.ort, kopie.schrank, kopie.nummer) == ("Werkstatt", 2, 2)
    assert kopie.bemerkung == "Zangen" and [(p.kennung, p.anzahl) for p in kopie.einsaetze] == [("hoch", 2)]
    r.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    r.waehlen(("schublade", kopie.kennung))
    r.knopf_loeschen.click()
    assert r.bestand.finden(kopie.kennung) is None and r.baum.currentItem().text(0) == "Schrank 2 (Rollwagen)"
    r.loeschen(k["w21"])                                       # letzte im Schrank: Schrank verschwindet
    assert r.bestand.schraenke("Werkstatt") == [1] and r.baum.currentItem().text(0) == "Werkstatt"
    assert json.loads((ordner / "Einsätze" / "Hoch.json").read_text(encoding="utf-8"))["kennung"] == "hoch"
    fenster.rueckgaengig()
    assert r.bestand.schrank_text("Werkstatt", 2) == "Schrank 2 (Rollwagen)" and r.gewaehlt().kennung == k["w21"]


def test_fundorte_im_reiter_einsaetze_und_rueckfrage(fenster):
    r = _reiter(fenster)
    k = _werkstatt(r)
    schublade_belegen(r, k["w21"], "einsatz", "hoch", 2)
    schublade_belegen(r, k["k11"], "einsatz", "hoch")
    r.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    fenster.reiter_setzen(REITER_EINSAETZE)
    e = fenster.einsaetze_ansicht
    assert e.einsatz_waehlen("hoch")
    assert e.fundort_texte() == ["Keller › Schrank 1 › Schublade 1",
                                 "Werkstatt › Schrank 2 (Rollwagen) › Schublade 1 (2×)"]
    assert e.einsatz_waehlen("flach") and e.fundort_texte() == ["In keiner Schublade."]
    fragen = []
    e.rueckfrage = lambda titel, text: fragen.append(text) or True
    assert e.loeschen("hoch")
    assert "Werkstatt › Schrank 2 (Rollwagen) › Schublade 1 (2×)" in fragen[0]
    # danach erscheint der Verweis in der Schublade als fehlend
    r = _reiter(fenster)
    r.waehlen(("schublade", k["w21"]))
    assert _inhalt(r) == ["2 × hoch – fehlt · nicht platziert"]
    assert "Einsatz hoch fehlt" in r.baum_karte.fuer_item(r.baum.currentItem()).text


def test_umbenannter_einsatz_erscheint_mit_neuem_namen(fenster):
    r = _reiter(fenster)
    k = _werkstatt(r)
    schublade_belegen(r, k["w11"], "einsatz", "flach")
    fenster.reiter_setzen(REITER_EINSAETZE)
    assert fenster.einsaetze_ansicht.umbenennen("flach", "Flachbin")
    r = _reiter(fenster)
    r.waehlen(("schublade", k["w11"]))
    assert _inhalt(r) == ["1 × Flachbin · nicht platziert"]


def test_hauptordner_wechsel_laedt_neu_und_leert_den_verlauf(fenster, tmp_path):
    r = _reiter(fenster)
    _werkstatt(r)
    assert r.verlauf.rueckgaengig_moeglich
    fenster.hauptordner_setzen(tmp_path / "Anderer")
    assert not r.verlauf.rueckgaengig_moeglich and r.bestand.schubladen == []
    assert r.ordner == Path(tmp_path / "Anderer" / "Schubladen")


def test_prueffbild(fenster, app, tmp_path):
    """Kein Prüfwert: zeichnet den Reiter für die Sichtung (Layout bei 1400 × 860)."""
    fenster.resize(1400, 860)
    fenster.show()
    r = _reiter(fenster)
    k = _werkstatt(r)
    schublade_belegen(r, k["w11"], "einsatz", "hoch", 2)
    r.innenmass_setzen(k["w11"], 400, 500, 40)
    r.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    r.waehlen(("schublade", k["w11"]))
    app.processEvents()
    ziel = os.environ.get("PRUEFBILD_ORDNER")
    if ziel:
        fenster.grab().save(str(Path(ziel) / "schubladen.png"))
