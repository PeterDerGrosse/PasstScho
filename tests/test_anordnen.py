# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 67: Auto-Anordnen (Suite S21b)."""

import json
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from werkzeugkontur import anordnen as an
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

from test_einsatz_gui import ansicht, app, fenster, ordner  # noqa: F401

MASSE = [(150, 20), (120, 25), (80, 15), (60, 40), (100, 12), (30, 30), (70, 18), (90, 22)]


def _rechteck(laenge, breite) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _l_form() -> Kontur:
    p = [(0, 0), (60, 0), (60, 10), (10, 10), (10, 30), (0, 30)]
    return Kontur([Segment(p[i], p[(i + 1) % len(p)]) for i in range(len(p))])


def _bib(anzahl=len(MASSE)):
    bib = {f"w{i}": Eintrag(f"W{i}", _rechteck(l, b), hoehe_mm=10.0, kennung=f"w{i}")
           for i, (l, b) in enumerate(MASSE[:anzahl])}
    bib["l"] = Eintrag("L", _l_form(), hoehe_mm=10.0, kennung="l")
    return bib


def _naiv(bib, kennungen) -> Einsatz:
    e = Einsatz()
    em.untereinander_legen(e, bib, kennungen)
    em.groesse_anpassen(e, bib)
    return e


def _sauber(e, bib):
    assert an.lagebefunde(e, bib) == []


@pytest.mark.parametrize("anzahl", [3, 5, 8])
def test_kleiner_oder_gleich_als_untereinander_und_ohne_befund(anzahl):
    bib = _bib()
    e = _naiv(bib, [f"w{i}" for i in range(anzahl)])
    vorher = e.breite * e.tiefe
    ergebnis = an.anordnen(e, bib)
    _sauber(e, bib)
    assert e.breite * e.tiefe <= vorher
    assert (e.breite, e.tiefe) == ergebnis.nachher
    if ergebnis.geaendert:
        assert "Strg+Z" in ergebnis.text


def test_fuenf_werkzeuge_spart_einheiten_und_bleibt_schnell():
    bib = _bib()
    e = _naiv(bib, [f"w{i}" for i in range(5)])
    assert (e.breite, e.tiefe) == (4, 4)
    beginn = time.monotonic()
    ergebnis = an.anordnen(e, bib)
    assert time.monotonic() - beginn < 3.0
    assert ergebnis.geaendert and e.breite * e.tiefe < 16
    assert "4 × 4 →" in ergebnis.text
    _sauber(e, bib)


def test_acht_werkzeuge_unter_zwei_sekunden():
    bib = _bib()
    e = _naiv(bib, [f"w{i}" for i in range(8)])
    beginn = time.monotonic()
    an.anordnen(e, bib)
    assert time.monotonic() - beginn < 2.5          # Ziel 2 s, etwas Luft für langsame Testrechner
    _sauber(e, bib)


def test_ueberlappende_werkzeuge_werden_getrennt():
    bib = _bib()
    e = Einsatz(werkzeuge=[Platzierung("w0"), Platzierung("w1"), Platzierung("l", 10, 5)])
    em.groesse_anpassen(e, bib)
    assert any(b.art == "steg" for b in an.lagebefunde(e, bib))
    assert an.anordnen(e, bib).geaendert
    _sauber(e, bib)


def test_nur_vierteldrehungen_nie_gespiegelt():
    bib = _bib()
    e = _naiv(bib, ["w0", "w3", "l"])
    e.werkzeuge[2].gespiegelt = True
    an.anordnen(e, bib)
    for p in e.werkzeuge:
        assert p.drehung_grad % 90 == pytest.approx(0, abs=1e-6)
    assert e.werkzeuge[2].gespiegelt and not e.werkzeuge[0].gespiegelt


def test_feste_groesse_wird_eingehalten():
    bib = _bib()
    e = Einsatz(breite=4, tiefe=3, groesse_automatisch=False,
                werkzeuge=[Platzierung("w0"), Platzierung("w2", 0, 30), Platzierung("w5", 0, -30)])
    ergebnis = an.anordnen(e, bib)
    assert (e.breite, e.tiefe) == (4, 3) and not e.groesse_automatisch
    assert ergebnis.geaendert
    _sauber(e, bib)


def test_feste_groesse_zu_klein_meldet_und_aendert_nichts():
    bib = _bib()
    e = Einsatz(breite=2, tiefe=1, groesse_automatisch=False,
                werkzeuge=[Platzierung("w0"), Platzierung("w1", 0, 30)])
    vorher = json.dumps(e.nach_json(), sort_keys=True)
    ergebnis = an.anordnen(e, bib)
    assert not ergebnis.geaendert
    assert "passen mit Steg nicht in 2 × 1 Einheiten" in ergebnis.text
    assert json.dumps(e.nach_json(), sort_keys=True) == vorher


def test_fehlendes_werkzeug_und_leerer_einsatz():
    bib = _bib()
    e = Einsatz(werkzeuge=[Platzierung("gibtsnicht")])
    assert not an.anordnen(e, bib).geaendert and "fehlt" in an.anordnen(e, bib).text
    assert "leer" in an.anordnen(Einsatz(), bib).text


def test_schon_kompakt_bleibt_unveraendert():
    bib = _bib()
    e = _naiv(bib, ["w0", "w1"])
    an.anordnen(e, bib)
    stand = json.dumps(e.nach_json(), sort_keys=True)
    ergebnis = an.anordnen(e, bib)
    assert not ergebnis.geaendert and "schon so klein" in ergebnis.text
    assert json.dumps(e.nach_json(), sort_keys=True) == stand


def test_verankerte_mulde_form_und_text_wandern_mit():
    bib = _bib()
    e = _naiv(bib, ["w0", "w1", "w3"])
    p = e.werkzeuge[2]                                       # 60 × 40
    liste, _ = em.taschen(e, bib)
    t = next(t for t in liste if t.platzierung is p)
    mitte = t.nach_bin(np.array([[30.0, 20.0]]))[0]
    em.mulde_anlegen(e, bib, mitte - (10, 0), mitte + (10, 0))
    em.form_anlegen(e, bib, em.FORM_KREIS, mitte + (15, 5), 8.0)
    em.text_anlegen(e, bib, mitte + (0, -10))
    assert p.mulden and p.formen and p.beschriftungen and not e.mulden and not e.formen
    im_rahmen = (p.mulden[0].x1_mm, p.formen[0].x_mm, p.beschriftungen[0].x_mm)
    em.groesse_anpassen(e, bib)
    an.anordnen(e, bib)
    # im Rahmen des Werkzeugs unverändert, im Bin also mitgewandert
    assert (p.mulden[0].x1_mm, p.formen[0].x_mm, p.beschriftungen[0].x_mm) == im_rahmen
    liste, _ = em.taschen(e, bib)
    m = em.mulden_aufloesen(e, liste)[0]
    t = next(t for t in liste if t.platzierung is p)
    assert np.allclose(t.nach_werkzeug(np.array([m.a]))[0], (p.mulden[0].x1_mm, p.mulden[0].y1_mm), atol=1e-6)
    _sauber(e, bib)


def test_schrift_steht_nie_auf_dem_kopf():
    bib = _bib()
    e = _naiv(bib, ["w0", "w2", "w4"])
    for p in e.werkzeuge:
        liste, _ = em.taschen(e, bib)
        t = next(t for t in liste if t.platzierung is p)
        em.text_anlegen(e, bib, tuple(t.nach_bin(np.array([[20.0, 5.0]]))[0]))
    em.groesse_anpassen(e, bib)
    an.anordnen(e, bib)
    liste, _ = em.taschen(e, bib)
    for x in em.beschriftungen_aufloesen(e, liste, ebenen=False):
        assert abs(an._normal(x.drehung_grad)) <= 90 + 1e-6


def test_freies_raster_bleibt_zusammen():
    bib = _bib()
    e = _naiv(bib, ["w0", "w1"])
    em.raster_anlegen(e, bib, em.FORM_SECHSKANT, 6.35, spalten=5, reihen=1, mitte=(0.0, 60.0))
    em.groesse_anpassen(e, bib)
    vorher = np.array([(f.x_mm, f.y_mm) for f in e.formen])
    assert len(vorher) == 5 and all(f in e.formen for f in e.formen)
    an.anordnen(e, bib)
    nachher = np.array([(f.x_mm, f.y_mm) for f in e.formen])
    versatz = nachher - vorher
    assert np.allclose(versatz, versatz[0], atol=1e-3)   # nur verschoben, als Ganzes
    assert {f.drehung_grad for f in e.formen} == {0.0}
    _sauber(e, bib)


def test_json_unveraendert_bis_auf_lagen():
    bib = _bib()
    e = _naiv(bib, ["w0", "w1", "w2"])
    vorher = e.nach_json()
    an.anordnen(e, bib)
    nachher = e.nach_json()
    for d in (vorher, nachher):
        d.pop("breite"), d.pop("tiefe")
        for p in d["werkzeuge"]:
            p.pop("x_mm"), p.pop("y_mm"), p.pop("drehung_grad")
    assert vorher == nachher


# Designer

def test_knopf_anordnen_ein_schritt_mit_rueckgaengig(ansicht):
    a = ansicht
    a.hinzufuegen("stab")
    a.hinzufuegen("klotz")
    a.hinzufuegen("stab")
    # alles übereinander auf einen Fleck
    for p in a.einsatz.werkzeuge:
        p.x_mm, p.y_mm, p.drehung_grad = 0.0, 0.0, 0.0
    a._anzeigen()
    stand = json.dumps(a.einsatz.nach_json(), sort_keys=True)
    schritte = len(a.verlauf._zurueck)
    assert a.knopf_anordnen.text() == "Anordnen"
    a.knopf_anordnen.click()
    assert len(a.verlauf._zurueck) == schritte + 1
    assert "Angeordnet" in a.letzte_meldung and "Strg+Z" in a.letzte_meldung
    assert not [b for b in a.befunde if b.art in ("steg", "wand", "ausserhalb")]
    schritt = a.rueckgaengig()
    assert schritt.name == "Anordnen"
    assert json.dumps(a.einsatz.nach_json(), sort_keys=True) == stand
    a.wiederholen()
    assert not [b for b in a.befunde if b.art in ("steg", "wand", "ausserhalb")]


def test_knopf_anordnen_feste_groesse_zu_klein(ansicht):
    a = ansicht
    a.hinzufuegen("stab")
    a.hinzufuegen("stab")
    a.eigenschaft_setzen("breite", 1)
    a.eigenschaft_setzen("tiefe", 1)
    schritte = len(a.verlauf._zurueck)
    assert not a.anordnen()
    assert len(a.verlauf._zurueck) == schritte
    assert "passen mit Steg nicht in 1 × 1 Einheiten" in a.letzte_meldung


def test_ueberstand_nimmt_auch_tiefe_taschen():
    """Seit Block 69 hat der Überstand die volle Tiefe: Anordnen darf die tiefe Tasche auch in den Überstand legen,
    es bleibt kein Befund."""
    bib = _bib()
    bib["tief"] = Eintrag("Tief", _rechteck(60, 30), hoehe_mm=34.25, kennung="tief")
    e = Einsatz(breite=3, tiefe=2, hoehe=6, groesse_automatisch=False, ueberstand={"vorne": 20.0},
                werkzeuge=[Platzierung("tief", 0, 10), Platzierung("w5", 0, 10)])
    assert an._zaehlen(e, bib) == {"steg": 1}
    ergebnis = an.anordnen(e, bib)
    assert ergebnis.geaendert
    assert not [b for b in em.pruefen(e, bib) if b.art in ("steg", "wand", "ausserhalb", "tiefe")]


def test_knopf_anordnen_schon_kompakt_ohne_schritt(ansicht):
    a = ansicht
    a.hinzufuegen("stab")
    a.anordnen()
    schritte = len(a.verlauf._zurueck)
    stand = json.dumps(a.einsatz.nach_json(), sort_keys=True)
    assert not a.anordnen()
    assert len(a.verlauf._zurueck) == schritte and "Nichts geändert" in a.letzte_meldung
    assert json.dumps(a.einsatz.nach_json(), sort_keys=True) == stand
