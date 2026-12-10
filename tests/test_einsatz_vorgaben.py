# SPDX-License-Identifier: GPL-3.0-or-later
"""Einsatz-Vorgaben (S93, Block 127): „Als Standard setzen“ im Einsatz, gespeichert in den Optionen, angewendet auf
neue Einsätze, „Standard zurücksetzen“ in den Optionen. Block 129: Dialog mit einem Kästchen je Einstellung."""

import json
import math
from dataclasses import replace

import pytest

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import optionen as op
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment


def _rechteck(b: float, h: float) -> Kontur:
    p = [(0.0, 0.0), (b, 0.0), (b, h), (0.0, h)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


EIGENE = {"lippe": False, "loecher": {"magnete": True, "schrauben": True, "magnet_durchmesser_mm": 6.5,
                                      "magnet_tiefe_mm": 2.2, "schraube_durchmesser_mm": 3.0,
                                      "schraube_tiefe_mm": 6.0, "muster": "ecken"},
          "boden_mm": 3.0, "tiefe_mm": 12.0, "offset_mm": 1.5, "fase_mm": 1.0, "steg_mm": 3.0,
          "schrift": "erhaben", "schrift_tiefe_mm": 0.4, "schrift_hoehe_mm": 1.0, "schrift_farbig": True,
          "label_separat": True, "werkzeuglinie": False, "linie_breite_mm": 0.8, "linie_abstand_mm": 2.0,   # Block 144
          "flach_rand_mm": 8.0}                                                                     # Block 146


# Modell

def test_pruefen_bereinigt_kaputte_werte():
    assert em.einsatz_vorgaben_pruefen(None) == {} and em.einsatz_vorgaben_pruefen([1, 2]) == {}
    roh = {"lippe": 1, "boden_mm": "3", "offset_mm": True, "fase_mm": math.nan, "steg_mm": 99.0,
           "tiefe_mm": None, "loecher": "viele", "unterseite": {"vorne": "flach"}, "schrift": "gestickt",
           "schrift_hoehe_mm": 0.01, "name": "Bin", "breite": 3, "ueberstand": {"vorne": 5}, "boden_farbig": True}
    d = em.einsatz_vorgaben_pruefen(roh)
    # Wahrheitswert als Zahl, Text, NaN, unbekannte Art und Felder des einzelnen Einsatzes (auch Unterseite und der
    # globale Taschenboden) fallen weg
    assert d == {"steg_mm": 10.0, "tiefe_mm": None, "schrift_hoehe_mm": em.SCHRIFT_HOEHE_MIN_MM}
    # Werte, an denen Prüfen früher scheiterte: Liste als Muster, zu große ganze Zahl, Liste als Ausführung
    assert em.einsatz_vorgaben_pruefen({"loecher": {"muster": []}})["loecher"]["muster"] == gm.Lochmuster.ALLE.value
    assert em.einsatz_vorgaben_pruefen({"boden_mm": 10 ** 400, "fase_mm": -10 ** 400}) == {}
    assert em.einsatz_vorgaben_pruefen({"schrift": ["erhaben"], "loecher": {"magnet_tiefe_mm": 10 ** 400}}) == {
        "loecher": em.einsatz_vorgaben_pruefen({"loecher": {}})["loecher"]}
    assert em.einsatz_vorgaben_pruefen({"loecher": None}) == {"loecher": None}
    teil = em.einsatz_vorgaben_pruefen({"loecher": {"magnete": False, "magnet_tiefe_mm": "tief", "muster": "?"}})
    assert teil["loecher"]["magnete"] is False and teil["loecher"]["magnet_tiefe_mm"] == gm.Loecher().magnet_tiefe_mm


def test_vorgaben_aus_einem_einsatz_und_anwenden():
    quelle = em.Einsatz(name="Quelle", breite=3, tiefe=2, hoehe=6)
    em.einsatz_vorgaben_setzen(EIGENE)
    em.einsatz_vorgaben_anwenden(quelle)
    d = em.einsatz_vorgaben_aus(quelle)
    assert d == EIGENE and set(d) == set(em.EINSATZ_VORGABE_FELDER)
    json.dumps(d)                                               # landet in einstellungen.json
    neu = em.einsatz_neu()
    assert (neu.lippe, neu.boden_mm, neu.tiefe_mm, neu.offset_mm, neu.fase_mm, neu.steg_mm) == (
        False, 3.0, 12.0, 1.5, 1.0, 3.0)
    assert neu.loecher == gm.Loecher(True, True, 6.5, 2.2, 3.0, 6.0, gm.Lochmuster.ECKEN)
    assert neu.unterseite_tupel == em.Einsatz().unterseite_tupel           # gehört zum Überstand, keine Vorgabe
    assert (neu.schrift, neu.schrift_tiefe_mm, neu.schrift_hoehe_mm, neu.schrift_farbig) == ("erhaben", 0.4, 1.0, True)
    # Größe, Höhe, Überstand und Name bleiben die eingebauten
    s = em.Einsatz()
    assert (neu.breite, neu.tiefe, neu.hoehe, neu.ueberstand_tupel, neu.name) == (
        s.breite, s.tiefe, s.hoehe, s.ueberstand_tupel, s.name)


def test_einfarbiger_drucker_schrift_vertieft_und_kein_farbboden():
    em.einsatz_vorgaben_setzen({**EIGENE, "schrift": "zweifarbig", "schrift_tiefe_mm": 0.2})
    em.farbvorgaben_setzen(True, 1.0, drucker_zweifarbig=False)
    neu = em.einsatz_neu()
    assert neu.schrift == em.SCHRIFT_VERTIEFT and neu.schrift_tiefe_mm >= em.SCHRIFT_TIEFE_ALT_MM
    assert not neu.boden_farbig and not neu.zweifarbig
    em.einsatz_vorgaben_setzen(EIGENE)                          # erhaben in Farbe: einfarbig
    assert not em.einsatz_neu().schrift_farbig
    em.farbvorgaben_setzen(True, 1.0)                           # zweifarbig: Vorgabe gilt
    neu = em.einsatz_neu()
    assert neu.schrift_farbig and neu.boden_farbig and neu.farbschicht_mm == 1.0


def test_bin_mit_faechern_gibt_nur_lippe_loecher_und_boden_weiter():
    em.einsatz_vorgaben_setzen(EIGENE)
    bin_ = em.einsatz_neu()
    bin_.breite, bin_.tiefe, bin_.hoehe = 2, 1, 6
    em.faecher_gleich(bin_, 2, 1)
    bin_.lippe, bin_.boden_mm = True, 4.0
    d = em.einsatz_vorgaben_aus(bin_, em.einsatz_vorgaben())
    # dazu Stärke und Radius der Trennwände (Block 140), hier der Standard
    assert d == {**EIGENE, "lippe": True, "boden_mm": 4.0, "trennwand_mm": 1.2, "trennwand_radius_mm": 0.0}
    assert em.einsatz_vorgaben_aus(bin_) == {k: d[k] for k in em.EINSATZ_VORGABE_FELDER_FAECHER}


def test_geladener_einsatz_bleibt():
    gespeichert = em.Einsatz(name="Alt").nach_json()
    em.einsatz_vorgaben_setzen(EIGENE)
    e = em.Einsatz.aus_json(gespeichert)
    assert e.lippe and e.offset_mm == em.OFFSET_STANDARD_MM and e.schrift != "erhaben"


def test_nur_gewaehlte_felder_der_rest_bleibt():
    em.einsatz_vorgaben_setzen(EIGENE)
    e = em.Einsatz(offset_mm=0.5, fase_mm=2.0, lippe=True)
    d = em.einsatz_vorgaben_aus(e, em.einsatz_vorgaben(), ("fase_mm", "lippe"))
    assert d == {**EIGENE, "fase_mm": 2.0, "lippe": True}                  # Offset bleibt 1,5
    assert em.einsatz_vorgaben_aus(e, EIGENE, ()) == EIGENE
    assert em.einsatz_vorgaben_aus(e, None, ("offset_mm",)) == {"offset_mm": 0.5}
    # ein Bin mit Fächern gibt auch mit Auswahl nur Lippe, Löcher und Boden weiter
    bin_ = em.einsatz_neu()
    bin_.breite, bin_.tiefe, bin_.hoehe = 2, 1, 6
    em.faecher_gleich(bin_, 2, 1)
    bin_.boden_mm = 4.0
    assert em.einsatz_vorgaben_aus(bin_, EIGENE, ("boden_mm", "offset_mm")) == {**EIGENE, "boden_mm": 4.0}


def test_zeilen_decken_alle_felder():
    felder = [f for _z, fs in em.EINSATZ_VORGABE_ZEILEN for f in fs]
    assert sorted(felder) == sorted(em.EINSATZ_VORGABE_ALLE) and len(felder) == len(set(felder))
    em.einsatz_vorgaben_setzen({"offset_mm": 2.0})
    stand = em.einsatz_vorgaben_stand()
    assert stand["offset_mm"] == 2.0 and set(stand) == set(em.EINSATZ_VORGABE_ALLE)
    assert stand["fase_mm"] == em.Einsatz().fase_mm


# Optionen

def test_optionen_speichern_laden_und_zuruecksetzen(tmp_path):
    o = op.Optionen(tmp_path, einsatz_vorgaben=dict(EIGENE), boden_farbig=True, farbschicht_mm=1.2)
    extra = {}
    op.schreiben(o, extra)
    extra = json.loads(json.dumps(extra))
    geladen, _ = op.laden(extra, tmp_path)
    assert geladen.einsatz_vorgaben == EIGENE and geladen.boden_farbig and geladen.farbschicht_mm == 1.2
    leer = geladen.ohne_einsatz_vorgaben()                       # der Taschenboden ist global und bleibt
    assert leer.einsatz_vorgaben == {} and leer.boden_farbig and leer.farbschicht_mm == 1.2
    gesetzt = leer.mit_einsatz_vorgaben(em.Einsatz(offset_mm=2.0, boden_farbig=False, farbschicht_mm=0.4))
    assert gesetzt.einsatz_vorgaben["offset_mm"] == 2.0 and gesetzt.boden_farbig and gesetzt.farbschicht_mm == 1.2
    teil = gesetzt.mit_einsatz_vorgaben(em.Einsatz(offset_mm=0.5, fase_mm=2.5), ("fase_mm",))
    assert teil.einsatz_vorgaben["offset_mm"] == 2.0 and teil.einsatz_vorgaben["fase_mm"] == 2.5
    # fehlend oder kaputt: eingebaute Vorgaben, kein Fehler
    assert op.laden({}, tmp_path)[0].einsatz_vorgaben == {}
    assert op.laden({"einsatz_vorgaben": "kaputt"}, tmp_path)[0].einsatz_vorgaben == {}
    assert op.laden({"einsatz_vorgaben": {"fase_mm": "x", "lippe": False}}, tmp_path)[0].einsatz_vorgaben == {
        "lippe": False}


# Boden sparen entfällt (Peter, 10.12.2026)

def test_alte_json_mit_boden_sparen_laedt_und_schreibt_ihn_nicht():
    alt = {**em.Einsatz(name="alt", boden_mm=3.0).nach_json(), "boden_sparen": True}
    e = em.Einsatz.aus_json(json.loads(json.dumps(alt)))
    assert e.name == "alt" and e.boden_mm == 3.0 and not hasattr(e, "boden_sparen")
    assert "boden_sparen" not in e.nach_json()
    assert "boden_sparen" not in em.Einsatz.aus_json(e.nach_json()).nach_json()


def test_alte_vorgaben_mit_boden_sparen_laden_und_fallen_weg(tmp_path):
    assert em.einsatz_vorgaben_pruefen({"boden_sparen": True, "lippe": False}) == {"lippe": False}
    o, _ = op.laden({"einsatz_vorgaben": {"boden_sparen": True, "boden_mm": 3.0}}, tmp_path)
    assert o.einsatz_vorgaben == {"boden_mm": 3.0}
    extra = {}
    op.schreiben(o, extra)
    assert "boden_sparen" not in json.dumps(extra)
    em.einsatz_vorgaben_setzen({"boden_sparen": True, "boden_mm": 3.0})
    assert em.einsatz_vorgaben() == {"boden_mm": 3.0} and em.einsatz_neu().boden_mm == 3.0
    assert not any(z == "boden_sparen" for z, _f in em.EINSATZ_VORGABE_ZEILEN)


# Oberfläche

@pytest.fixture
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _fenster(tmp_path):
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    bib = Bibliothek.oeffnen(tmp_path / "Haupt" / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    f.hauptordner_setzen(bib.ordner.parent)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    return f


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = _fenster(tmp_path)
    yield f
    f.close()


def _dialog_steuern(monkeypatch, wahl):
    """Dialog „Als Standard setzen“ ohne exec: `wahl(dialog)` setzt die Kästchen, True heißt Übernehmen,
    False Abbrechen. Liefert die Liste der gezeigten Dialoge."""
    from PySide6.QtWidgets import QDialog

    from werkzeugkontur import gui_einsatz_vorgaben as gv
    gezeigt = []

    def exec_(dialog):
        gezeigt.append(dialog)
        return QDialog.Accepted if wahl(dialog) else QDialog.Rejected
    monkeypatch.setattr(gv.VorgabenDialog, "exec", exec_)
    return gezeigt


def test_knopf_einsatz_standard_mit_dialog(fenster, tmp_path, monkeypatch):
    a = fenster.einsatz_ansicht
    assert a.seite_einsatz.isAncestorOf(a.knopf_einsatz_standard)
    assert a.aktion_einsatz_standard in a.menue_aktionen(None)                # Rechtsklick in die leere Draufsicht
    a.schalter_lippe.setChecked(False)
    a.feld_offset.setValue(2.5)
    a.feld_breite.setValue(3)
    gezeigt = _dialog_steuern(monkeypatch, lambda d: False)                  # abgebrochen: nichts
    a.knopf_einsatz_standard.click()
    assert len(gezeigt) == 1 and fenster.optionen.einsatz_vorgaben == {} and em.einsatz_vorgaben() == {}
    _dialog_steuern(monkeypatch, lambda d: True)                             # alle an
    a.knopf_einsatz_standard.click()
    assert fenster.optionen.einsatz_vorgaben["lippe"] is False
    assert fenster.optionen.einsatz_vorgaben["offset_mm"] == 2.5
    assert "breite" not in fenster.optionen.einsatz_vorgaben
    assert a.letzte_meldung.startswith("Einstellungen als Standard")
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert json.dumps(gespeichert).count('"einsatz_vorgaben"') == 1
    # neuer Einsatz, Einsatz aus Werkzeugen und Standard-Bin beginnen mit den Vorgaben
    assert a.neu(fragen=False)
    assert not a.einsatz.lippe and a.einsatz.offset_mm == 2.5 and a.einsatz.breite == 1
    assert not a.geaendert                                              # leer mit Vorgaben: nichts zu speichern
    a.neu_aus_werkzeugen(["stab"], fragen=False)
    assert a.einsatz.offset_mm == 2.5
    a.feld_boden.setValue(3.5)
    a.einsatz_als_standard(fragen=False)
    assert a.standardbin_neu({"breite": 2, "tiefe": 1, "hoehe": 3, "faecher_x": 2, "faecher_y": 1}, fragen=False)
    assert a.einsatz.boden_mm == 3.5 and not a.einsatz.lippe     # Boden aus der Vorgabe, Lippe als Startwert
    # „Als Standard setzen“ im Bin mit Fächern: nur Lippe, Löcher, Boden; Offset und Taschenboden bleiben
    fenster.farbboden_setzen(True, 1.0)
    a.schalter_lippe.setChecked(True)
    gezeigt = _dialog_steuern(monkeypatch, lambda d: True)
    a.knopf_einsatz_standard.click()
    assert not gezeigt[0].kaestchen["offset"].isEnabled()
    v = fenster.optionen.einsatz_vorgaben
    assert v["lippe"] is True and v["offset_mm"] == 2.5 and v["boden_mm"] == 3.5
    assert fenster.optionen.boden_farbig and fenster.optionen.farbschicht_mm == 1.0


def test_offset_abgewaehlt_alter_offset_bleibt(fenster, tmp_path, monkeypatch):
    a = fenster.einsatz_ansicht
    a.feld_offset.setValue(2.0)
    a.einsatz_als_standard(fragen=False)
    a.feld_offset.setValue(0.5)
    a.feld_fase.setValue(2.0)

    def ohne_offset(d):
        d.kaestchen["offset"].setChecked(False)
        return True
    _dialog_steuern(monkeypatch, ohne_offset)
    a.knopf_einsatz_standard.click()
    v = fenster.optionen.einsatz_vorgaben
    assert v["offset_mm"] == 2.0 and v["fase_mm"] == 2.0 and em.einsatz_vorgaben()["offset_mm"] == 2.0
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert gespeichert["einsatz_vorgaben"]["offset_mm"] == 2.0
    assert em.einsatz_neu().offset_mm == 2.0


def test_dialog_zeigt_werte_und_bisher(app):
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    em.einsatz_vorgaben_setzen({"offset_mm": 0.5})
    e = em.Einsatz(offset_mm=1.0, schrift=em.SCHRIFT_ERHABEN, schrift_hoehe_mm=1.0, schrift_farbig=True,
                   loecher=gm.Loecher(True, True, 6.0, 2.4, 3.0, 6.0, gm.Lochmuster.ECKEN), tiefe_mm=None)
    d = VorgabenDialog(None, e)
    try:
        # Rand flacher Einsätze (Block 146) nur bei einem flachen Einsatz
        assert [z for z, _f in em.EINSATZ_VORGABE_ZEILEN if z != "flach_rand"] == list(d.kaestchen)
        # anfangs alle an; die Trennwände (Block 140) gibt nur ein Bin mit Fächern weiter
        assert all(k.isChecked() and k.isEnabled() for z, k in d.kaestchen.items() if z != "trennwand")
        assert not d.kaestchen["trennwand"].isEnabled()
        assert d.kaestchen["trennwand"].toolTip().startswith("Nur ein Bin mit Fächern")
        assert d.wert_labels["offset"][0].text() == "1,0 mm"
        assert d.bisher_labels["offset"].text() == "bisher 0,5 mm"
        assert d.bisher_labels["boden"].text() == ""                               # gleich: kein „bisher“
        assert [lab.text() for lab in d.wert_labels["loecher"]] == [
            "Magnete Ø 6,0 × 2,4 mm", "Schrauben Ø 3,0 × 6,0 mm", "nur Ecken des Bins"]
        assert d.wert_labels["tiefe"][0].text() == "Werkzeughöhe"
        assert d.wert_labels["schrift"][0].text() == "erhaben, 1,0 mm hoch, in zweiter Farbe"
        assert d.wert_labels["lippe"][0].text() == "an"
        assert set(d.felder()) == set(em.EINSATZ_VORGABE_FELDER) - {"flach_rand_mm"}
        d.knopf_keine.click()
        assert d.felder() == () and not d.knopf_uebernehmen.isEnabled()
        d.knopf_alle.click()
        d.kaestchen["schrift"].setChecked(False)
        assert "schrift_farbig" not in d.felder() and "offset_mm" in d.felder() and d.knopf_uebernehmen.isEnabled()
        assert d.knopf_uebernehmen.isDefault() and d.knopf_uebernehmen.property("rolle") == "haupt"
    finally:
        d.deleteLater()


def test_dialog_sperrt_beim_bin_mit_faechern(app):
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    em.einsatz_vorgaben_setzen({"offset_mm": 2.0})
    bin_ = em.einsatz_neu()
    bin_.breite, bin_.tiefe, bin_.hoehe = 2, 1, 6
    em.faecher_gleich(bin_, 2, 1)
    d = VorgabenDialog(None, bin_)
    try:
        frei = {z for z, k in d.kaestchen.items() if k.isEnabled()}
        assert frei == {"lippe", "loecher", "boden", "trennwand"}
        gesperrt = d.kaestchen["offset"]
        assert not gesperrt.isChecked() and gesperrt.toolTip().startswith("Ein Bin mit Fächern")
        assert d.wert_labels["offset"][0].text() == "2,0 mm"                     # der Standard, der bleibt
        assert set(d.felder()) == set(em.EINSATZ_VORGABE_FELDER_FAECHER)
        d.knopf_alle.click()
        assert not gesperrt.isChecked()
    finally:
        d.deleteLater()


def test_dialog_abbrechen_aendert_nichts(app, monkeypatch):
    from werkzeugkontur.gui_einsatz import EinsatzAnsicht
    em.einsatz_vorgaben_setzen({"fase_mm": 1.0})
    a = EinsatzAnsicht()
    try:
        gesetzt = []
        a.vorgaben_gesetzt.connect(gesetzt.append)
        a.einsatz.fase_mm = 2.5
        _dialog_steuern(monkeypatch, lambda d: False)
        assert not a.einsatz_als_standard()
        assert em.einsatz_vorgaben() == {"fase_mm": 1.0} and gesetzt == []
        _dialog_steuern(monkeypatch, lambda d: True)
        assert a.einsatz_als_standard()
        assert em.einsatz_vorgaben()["fase_mm"] == 2.5 and set(gesetzt[0]) == set(em.EINSATZ_VORGABE_FELDER) - {"flach_rand_mm"}
    finally:
        a.deleteLater()


def test_standardbin_dialog_beginnt_mit_lippe_und_loechern_der_vorgaben(fenster):
    a = fenster.einsatz_ansicht
    fenster.optionen_anwenden(replace(fenster.optionen, einsatz_vorgaben={
        "lippe": False, "loecher": {**EIGENE["loecher"], "muster": "ecken"}}))
    gefragt = []

    def abfrage(werte, _nur_faecher):
        gefragt.append(dict(werte))
        return {**werte, "lippe": True, "magnete": False}           # Wahl im Dialog
    a.standardbin_abfrage = abfrage
    assert a.standardbin_neu(fragen=False)
    assert (gefragt[0]["lippe"], gefragt[0]["magnete"], gefragt[0]["schrauben"], gefragt[0]["muster"]) == (
        False, True, True, "ecken")
    assert a.einsatz.lippe and not a.einsatz.loecher.magnete
    assert a.einsatz.loecher.magnet_durchmesser_mm == 6.5          # Maße aus der Vorgabe
    assert a.standardbin_neu(fragen=False)                         # danach gilt das zuletzt Gewählte
    assert gefragt[1]["lippe"] is True and gefragt[1]["magnete"] is False


def test_ordnerwechsel_beginnt_mit_den_neuen_vorgaben(fenster, tmp_path):
    neu = tmp_path / "Anderer"
    neu.mkdir()
    fenster.optionen_anwenden(replace(fenster.optionen, hauptordner=neu, einsatz_vorgaben={"fase_mm": 2.0}))
    assert fenster.optionen.hauptordner == neu
    assert fenster.einsatz_ansicht.einsatz.fase_mm == 2.0


def test_vorgaben_gelten_nach_neustart(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = _fenster(tmp_path)
    a = f.einsatz_ansicht
    a.feld_fase.setValue(1.5)
    assert a.einsatz_als_standard(fragen=False)
    f.close()
    em.einsatz_vorgaben_setzen({})                              # wie ein neuer Prozess
    zweites = _fenster(tmp_path)
    try:
        assert zweites.optionen.einsatz_vorgaben["fase_mm"] == 1.5
        assert zweites.einsatz_ansicht.einsatz.fase_mm == 1.5     # der leere Einsatz beim Start
    finally:
        zweites.close()


def test_geladener_einsatz_unveraendert(fenster):
    a = fenster.einsatz_ansicht
    pfad = a.einsatzordner() / "Alt.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(em.Einsatz(name="Alt").nach_json()), encoding="utf-8")
    fenster.optionen_anwenden(replace(fenster.optionen, einsatz_vorgaben={"offset_mm": 3.0}))
    assert em.einsatz_neu().offset_mm == 3.0
    assert a.oeffnen(pfad)
    assert a.einsatz.name == "Alt" and a.einsatz.offset_mm == em.OFFSET_STANDARD_MM


def test_optionen_standard_zuruecksetzen(app, tmp_path):
    from werkzeugkontur.gui_optionen import OptionenDialog
    leer = OptionenDialog(op.Optionen(tmp_path))
    try:
        assert not leer.knopf_vorgaben_zuruecksetzen.isEnabled()
        assert leer.label_vorgaben.text() == "Eingebauter Standard."
    finally:
        leer.deleteLater()
    o = op.Optionen(tmp_path, einsatz_vorgaben={"lippe": False}, boden_farbig=True, farbschicht_mm=1.5)
    d = OptionenDialog(o)
    try:
        assert d.label_vorgaben.text() == "Eigener Standard gesetzt." and d.knopf_vorgaben_zuruecksetzen.isEnabled()
        fragen = []
        d.rueckfrage = lambda titel, text: fragen.append(titel) or False
        d.knopf_vorgaben_zuruecksetzen.click()
        assert fragen == ["Standard zurücksetzen"] and d.ergebnis().einsatz_vorgaben == {"lippe": False}
        d.rueckfrage = lambda titel, text: True
        d.knopf_vorgaben_zuruecksetzen.click()
        e = d.ergebnis()
        assert e.einsatz_vorgaben == {} and e.boden_farbig and e.farbschicht_mm == 1.5      # Taschenboden bleibt
        assert d.auswahl_farbboden.art() == "zweifarbig" and d.label_vorgaben.text() == "Eingebauter Standard."
        assert not d.knopf_vorgaben_zuruecksetzen.isEnabled()
    finally:
        d.deleteLater()


def test_zuruecksetzen_ueber_die_optionen_wirkt_sofort(fenster):
    a = fenster.einsatz_ansicht
    a.feld_steg.setValue(4.0)
    a.einsatz_als_standard(fragen=False)
    assert em.einsatz_neu().steg_mm == 4.0
    fenster.optionen_anwenden(fenster.optionen.ohne_einsatz_vorgaben())
    assert em.einsatz_neu().steg_mm == em.STEG_STANDARD_MM
    assert a.einsatz.steg_mm == 4.0                               # der offene Einsatz bleibt


def test_schrift_nur_einfarbig_angepasst_ist_anfangs_aus(app):
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    em.einsatz_vorgaben_setzen({"schrift": "zweifarbig", "schrift_tiefe_mm": 0.2})
    em.farbvorgaben_setzen(False, 1.0, drucker_zweifarbig=False)
    e = em.einsatz_neu()                                       # vertieft, 0,6 mm: nur angepasst
    assert e.schrift == em.SCHRIFT_VERTIEFT
    d = VorgabenDialog(None, e)
    try:
        k = d.kaestchen["schrift"]
        assert k.isEnabled() and not k.isChecked() and k.toolTip().startswith("Nur an den einfarbigen Drucker")
        assert d.bisher_labels["schrift"].text().startswith("bisher zweifarbig")
        assert "schrift" not in d.felder() and d.kaestchen["offset"].isChecked()
    finally:
        d.deleteLater()
    e.schrift_tiefe_mm = 1.0                                   # von Hand geändert: angehakt
    d = VorgabenDialog(None, e)
    try:
        assert d.kaestchen["schrift"].isChecked() and d.kaestchen["schrift"].toolTip() == ""
    finally:
        d.deleteLater()
    em.farbvorgaben_setzen(False, 1.0)                         # zweifarbig: keine Anpassung
    d = VorgabenDialog(None, em.einsatz_neu())
    try:
        assert d.kaestchen["schrift"].isChecked()
    finally:
        d.deleteLater()


def test_dialog_umbruch_oben_nimmt_den_zeilen_keine_hoehe(app):
    """Block 132 Spur C: Die Erklärung oben bricht um (2 Zeilen), der Dialog war aber nur so hoch wie mit einer Zeile
    (minimumSize ohne heightForWidth). Die fehlenden 17 px fehlten der Zeile Löcher: „Magnete …“ überdeckte
    „Schrauben …“ (Breitentest in allen Sprachen). Wie im Programm mit dem vollen Stylesheet des Hauptfensters am
    Elternteil; ohne Stylesheet bricht die Erklärung nicht um, und der Test sähe den Fehler nicht."""
    from PySide6.QtWidgets import QApplication, QLabel, QWidget

    from fensterpruefung import ueberlappungen
    from werkzeugkontur import stil
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    stil.schriften_laden()
    eltern = QWidget()
    eltern.setStyleSheet(stil.stylesheet())
    e = em.Einsatz(lippe=False, loecher=gm.Loecher(True, True, 10.5, 2.4, 3.5, 6.5, gm.Lochmuster.ECKEN),
                   boden_mm=12.5, tiefe_mm=25.5, offset_mm=1.5, fase_mm=2.5, steg_mm=8.5,
                   schrift=em.SCHRIFT_ERHABEN, schrift_hoehe_mm=1.5, schrift_farbig=True)
    d = VorgabenDialog(eltern, e)
    try:
        d.show()
        QApplication.processEvents()
        erklaerung = next(lab for lab in d.findChildren(QLabel) if lab.wordWrap())
        assert erklaerung.height() >= 2 * erklaerung.fontMetrics().lineSpacing()          # wirklich zweizeilig
        assert d.height() >= d.layout().totalHeightForWidth(d.width())
        assert ueberlappungen(d) == []
        d.resize(d.width() + 300, d.height())                  # breiter: Erklärung einzeilig, weiter ohne Befund
        QApplication.processEvents()
        assert ueberlappungen(d) == []
    finally:
        d.close()
        eltern.deleteLater()
