# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 146 Spur D: flache Einsätze im Planer, falscher Feldtyp, Restmaß und Lücken-Einsatz (offscreen)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import pipeline
from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.gui import BEREICH_EINSATZ, REITER_SCHUBLADEN, Hauptfenster

WAND_X = 300.0


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    haupt = tmp_path / "Haupt"
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    flach = em.Einsatz(name="Messschieber flach", bauart=gm.BAUART_FLACH, flach_mass_mm=(92.0, 186.0),
                       flach_hoehe_mm=16.0)
    grid = em.Einsatz(name="Ratschen", breite=3, tiefe=2, hoehe=4)
    for kennung, e in (("mess", flach), ("ratschen", grid)):
        daten = {**e.nach_json(), "kennung": kennung}
        (einsaetze / f"{e.name}.json").write_text(json.dumps(daten), encoding="utf-8")
    return haupt


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.resize(1500, 900)
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.close()


def _offen(fenster):
    """Schublade 510 × 335: links Gridfinity bis x = 300, rechts frei (210 × 335)."""
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    schublade_belegen(r, kennung, "einsatz", "mess", 1)
    r.laden()
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    a.teilen("f1", sp.X, WAND_X)
    frei = a.plan.feld_an(400, 100).id
    assert a.feld_art_setzen(frei, sp.FREI)
    return a, kennung, frei


def test_flach_nur_ins_freie_feld(fenster):
    a, _k, frei = _offen(fenster)
    a.liste_zug("mess", 100, 100)                       # über dem Gridfinity-Feld
    assert a.zeichenstand.geist is None and a.zeichenstand.fehl is not None
    assert "Flache Einsätze nur in freie Felder" in a.etikett
    assert a.liste_los() is None and a.zaehlung("mess") == (0, 1)
    assert a.zeichenstand.fehl is None
    # Gridfinity-Einsatz ins freie Feld: auch nicht
    assert a.ablegen_bei("ratschen", 400, 100) is None and "Gridfinity-Einsätze nur" in a.letzte_meldung
    # ins freie Feld: liegt in mm, Mitte an der Maus
    a.liste_zug("mess", 400.4, 150)
    assert a.zeichenstand.geist == ("mess", 0) and "mm von links" in a.etikett
    assert a.liste_los() == 0
    b = a.belegt("mess", 0)
    assert b.platz.frei and b.platz.feld == frei and b.platz.mm == pytest.approx((54.0, 57.0))
    assert "mm von links" in a.letzte_meldung or "platziert" in a.letzte_meldung
    assert "92 × 186 mm, flach" in a.label_e_groesse.text() and "54 mm von links" in a.label_e_lage.text()
    assert not a.knopf_ueberstand.isEnabled()


def test_drehen_verschieben_und_speichern(fenster):
    a, kennung, frei = _offen(fenster)
    assert a.ablegen_bei("mess", 400, 150) == 0
    assert a.drehen()
    b = a.belegt("mess", 0)
    assert b.platz.drehung == 90 and (b.abdruck.koerper.breite, b.abdruck.koerper.tiefe) == pytest.approx((186, 92))
    # mit der Maus an den Feldrand schieben: fängt bündig (vordere Kante auf 0)
    k = b.abdruck.koerper
    a.maus_druck((k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2)
    a.maus_zug((k.x0 + k.x1) / 2, (k.y1 - k.y0) / 2 + 2.0)
    a.maus_los((k.x0 + k.x1) / 2, (k.y1 - k.y0) / 2 + 2.0)
    assert a.belegt("mess", 0).platz.mm[1] == pytest.approx(0.0)
    assert a.speichern()
    daten = json.loads(fenster.schubladen_ansicht.bestand.pfade[kennung].read_text(encoding="utf-8"))
    platz = next(p for p in daten["einsaetze"] if p["kennung"] == "mess")["plaetze"][0]
    assert platz["feld"] == frei and platz["zelle"] == [0, 0] and platz["drehung"] == 90 and "lage_mm" in platz


def test_restmass_im_plan_inspektor_und_menue(fenster):
    a, _k, _frei = _offen(fenster)
    assert a.ablegen_bei("mess", WAND_X + 12 + 46, 20 + 93) == 0
    assert a.belegt("mess", 0).platz.mm == pytest.approx((12.0, 20.0))
    rm = {r.seite: r for r in a.restmasse()}
    assert set(rm) == {"links", "rechts", "vorne", "hinten"}
    assert rm["rechts"].mm == pytest.approx(106) and rm["hinten"].mm == pytest.approx(335 - 206)
    text = a.label_e_restmass.text()
    assert "links 12 mm" in text and "hinten 129 mm" in text
    # Rechtsklick auf die Maßlinie hinten: Lücken-Menü, die Auswahl bleibt
    (x0, y0), (x1, y1) = rm["hinten"].linie
    texte = [x.text() for x in a.menue_aktionen(x0, (y0 + y1) / 2) if x is not None]
    assert texte[:2] == ["Neuer Einsatz für diese Lücke …", "flach, 210 × 129 mm"]
    assert a.zeichenstand.auswahl == ("einsatz", "mess", 0)
    werte = a.luecke_werte(rm["hinten"])
    assert werte == {"bauart": "flach", "mass_mm": [210.0, 129.0], "hoehe_mm": 16.0}
    # Restmaße ausblenden
    a.restmasse_zeigen(False)
    assert a.restmasse() == [] and a.restmass_an(x0, (y0 + y1) / 2) is None
    a.restmasse_zeigen(True)
    # Hilfekarte an der Zeile Restmaß
    assert "schublade_restmass" in a.hilfekarte.zeilen
    assert len(a.label_e_restmass_titel.toolTip()) <= 90


def test_neuer_einsatz_fuer_luecke_im_designer(fenster):
    a, _k, _frei = _offen(fenster)
    a.ablegen_bei("mess", WAND_X + 12 + 46, 20 + 93)
    rm = next(r for r in a.restmasse() if r.seite == "hinten")
    assert a.luecke_einsatz_anlegen(rm) is not None
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ
    e = fenster.einsatz_ansicht.einsatz
    assert e.flach and e.flach_mass_mm == (210.0, 129.0) and e.flach_hoehe_mm == 16.0
    assert not e.groesse_automatisch and e.werkzeuge == []


def test_luecke_gridfinity_in_einheiten(fenster):
    a, _k, _frei = _offen(fenster)
    assert a.ablegen_bei("ratschen", 3 + 1.5 * 42, 20.5 + 42) == 0       # vorne links im Gridfinity-Feld
    rechts = next(r for r in a.restmasse() if r.seite == "rechts")
    assert rechts.einheiten == 4
    werte = a.luecke_werte(rechts)
    assert werte["bauart"] == "gridfinity" and (werte["breite"], werte["tiefe"]) == (4, 7) and werte["hoehe"] == 4
    e = em.einsatz_fuer_luecke(werte)
    assert (e.breite, e.tiefe, e.hoehe, e.flach, e.groesse_automatisch) == (4, 7, 4, False, False)


def test_einsatz_fuer_luecke_ohne_aufrunden():
    e = em.einsatz_fuer_luecke({"bauart": "flach", "mass_mm": [83.4, 41.7], "hoehe_mm": None})
    assert e.flach and e.flach_mass_mm == (83.4, 41.7) and e.flach_hoehe_mm is None
    assert pz.Groesse.aus_daten(e.nach_json()).flach_mm == (83.4, 41.7)
