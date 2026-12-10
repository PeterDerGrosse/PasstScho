# SPDX-License-Identifier: GPL-3.0-or-later
"""Blöcke 62 und 69: Überhängende Einsätze (Suite S28a, S28b, B15): Datenmodell, Körper mit geschnittenem Fuß,
Planer mit Warnung zur Unterseite, Export. Der Pfeil am Teil ist mit Block 69 entfallen."""

import json
import math

import numpy as np
import pytest

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladen as sb
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

E = sp.EINHEIT_MM


def _rechteck(laenge=100.0, breite=20.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib(*eintraege) -> dict:
    return {e.kennung: e for e in eintraege}


STAB = Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0, kennung="stab")
KLOTZ = Eintrag("Klotz", _rechteck(30, 10), hoehe_mm=5.0, kennung="klotz")


def _mit_stab(rechts=25.0, **kw) -> Einsatz:
    """Stab 100 × 20 mm (Tasche 102 × 22) in einem Einsatz mit Überstand rechts, Größe automatisch angepasst."""
    e = Einsatz(werkzeuge=[Platzierung("stab")], ueberstand={"rechts": rechts}, **kw)
    em.groesse_anpassen(e, _bib(STAB))
    return e


# Datenmodell

def test_json_nur_wenn_gesetzt_und_lesbar_fuer_den_planer():
    leer = Einsatz()
    assert "ueberstand" not in leer.nach_json() and "pfeil" not in leer.nach_json()
    assert "ueberstand_regel" not in leer.nach_json()
    assert leer.ueberstand == {"vorne": 0.0, "rechts": 0.0, "hinten": 0.0, "links": 0.0}
    e = Einsatz(breite=2, ueberstand={"rechts": 17.5, "vorne": 0.0})
    d = json.loads(json.dumps(e.nach_json()))
    assert d["ueberstand"] == {"rechts": 17.5} and "pfeil" not in d and d["format"] == em.FORMAT
    zurueck = Einsatz.aus_json(d)
    assert zurueck.ueberstand_tupel == (0.0, 17.5, 0.0, 0.0)
    assert zurueck.nach_json() == e.nach_json()
    # dasselbe Format liest der Planer (Block 60)
    assert pz.Groesse.aus_daten(d).ueberstand == (("rechts", 17.5),)


def test_ungueltige_werte_fallen_weg_zu_grosse_werden_begrenzt():
    roh = {"rechts": "viel", "links": -3, "vorne": True, "hinten": 80, "oben": 5}
    assert em.ueberstand_aus_json(roh) == {"vorne": 0.0, "rechts": 0.0, "hinten": gm.UEBERSTAND_MAX_MM,
                                           "links": 0.0}
    assert em.ueberstand_aus_json(None) == em.ueberstand_aus_json([1, 2])
    assert gm.UEBERSTAND_MAX_MM < gm.RASTER_MM


def test_text_je_seite_mit_dezimalkomma():
    assert em.ueberstand_text({"rechts": 17.5, "vorne": 3}) == "vorne 3 mm, rechts 17,5 mm"
    assert em.ueberstand_text((0, 0, 0, 0)) == ""


def test_schale_und_rahmen_mit_ueberstand():
    e = Einsatz(breite=2, tiefe=1, ueberstand={"rechts": 10, "vorne": 4})
    s = em.schale(e, [])
    assert s.ueberstand == (4.0, 10.0, 0.0, 0.0) and s.mit_ueberstand
    assert s.aussen_mm == (83.5, 41.5)                      # das Raster bleibt
    assert e.koerper_rahmen == pytest.approx((-41.75, -24.75, 51.75, 20.75))
    assert s.koerper_rahmen == pytest.approx(e.koerper_rahmen)


def test_keine_eigene_hoehe_fuer_den_ueberstand():
    """Block 69: ohne Fase braucht der Überstand keine Höhe, eine feste Höhe gibt keinen Befund."""
    e = Einsatz(ueberstand={"links": 20.0})
    assert em.hoehe_fuer_taschen(e, []) == em.hoehe_fuer_taschen(Einsatz(), []) == 1
    e.hoehe = 1
    assert em.pruefen(e, {}) == []
    assert not hasattr(gm, "ueberstand_hoehe_mm") and not hasattr(em, "ueberstand_eindringen")


def test_taschen_im_ueberstand_mit_voller_tiefe():
    ohne = Einsatz(werkzeuge=[Platzierung("stab")])
    em.groesse_anpassen(ohne, _bib(STAB))
    assert (ohne.breite, ohne.tiefe) == (3, 1)
    e = _mit_stab(25.0)
    # 102 + 2 × 2 Steg = 106 mm, davon trägt der Überstand 25: 2 Einheiten; die Tasche rückt in den Überstand
    assert (e.breite, e.tiefe) == (2, 1)
    assert e.werkzeuge[0].x_mm == pytest.approx(12.5)
    liste, _ = em.taschen(e, _bib(STAB))
    assert em.pruefen(e, _bib(STAB)) == []
    # die Höhe ist die der Tasche allein: 4,75 + 2 + 11 → 3 Einheiten (mit Fase waren es 6)
    assert em.hoehe_fuer_taschen(e, liste) == gm.hoehe_fuer(11.0, e.boden_mm) == 3
    # eine feste, knappe Höhe reicht, solange die Tasche hineinpasst
    e.hoehe = 3
    assert [b.art for b in em.pruefen(e, _bib(STAB))] == []
    # ohne Überstand ragte dieselbe Lage über den Rand
    e.ueberstand = {"rechts": 0.0}
    assert "ausserhalb" in [b.art for b in em.pruefen(e, _bib(STAB))]


def test_unterseite_je_seite_im_json_nur_flach():
    e = Einsatz(ueberstand={"rechts": 17.5, "vorne": 5.0})
    assert e.unterseite_tupel == (gm.FUSS,) * 4
    d = e.nach_json()
    assert d["ueberstand_regel"] == em.UEBERSTAND_REGEL and "ueberstand_unterseite" not in d
    e.unterseite = {**e.unterseite, "rechts": gm.FLACH, "links": gm.FLACH}   # links ohne Überstand: kein Eintrag
    d = json.loads(json.dumps(e.nach_json()))
    assert d["ueberstand_unterseite"] == {"rechts": gm.FLACH}
    zurueck = Einsatz.aus_json(d)
    assert zurueck.unterseite_tupel == (gm.FUSS, gm.FLACH, gm.FUSS, gm.FUSS) and not zurueck.ueberstand_alt
    assert zurueck.nach_json() == d
    s = em.schale(zurueck, [])
    assert s.unterseite == (gm.FUSS, gm.FLACH, gm.FUSS, gm.FUSS)
    # unbekannte Werte sind „Fuß“; der Planer liest die flachen Seiten
    assert em.unterseite_aus_json({"rechts": "schräg", "vorne": gm.FLACH}) == {
        "vorne": gm.FLACH, "rechts": gm.FUSS, "hinten": gm.FUSS, "links": gm.FUSS}
    assert pz.Groesse.aus_daten(d).flach == ("rechts",)


def test_altes_json_mit_pfeil_und_fase():
    """Einsatz aus Block 62: Fuß auf allen Seiten, Pfeil übergangen, von Hand gesetzte Höhe bleibt, Hinweis."""
    alt = {"format": 1, "name": "Alt", "breite": 2, "tiefe": 1, "hoehe": 6, "ueberstand": {"rechts": 20.0},
           "pfeil": False, "werkzeuge": []}
    e = Einsatz.aus_json(alt)
    assert e.ueberstand_alt and e.hoehe == 6 and e.unterseite_tupel == (gm.FUSS,) * 4
    d = e.nach_json()
    assert "pfeil" not in d and d["ueberstand_regel"] == em.UEBERSTAND_REGEL and d["hoehe"] == 6
    assert not Einsatz.aus_json(d).ueberstand_alt                  # einmal gespeichert: neue Regeln
    # ohne Überstand ist nichts alt, und es kommt kein Schlüssel dazu
    ohne = Einsatz.aus_json({"format": 1, "name": "X", "pfeil": True})
    assert not ohne.ueberstand_alt and "ueberstand_regel" not in ohne.nach_json()
    assert not hasattr(e, "pfeil") and not hasattr(em, "pfeile_aufloesen") and not hasattr(em, "Pfeil")


def test_loch_regel_gemeinsam_mit_der_grundplatte():
    from werkzeugkontur import kacheln as ka
    assert ka.LOCH_WAND_MM == gm.LOCH_WAND_MM == 1.0
    r = sp.Rechteck(0.0, 0.0, 30.0, 42.0)
    for x in (4.24, 4.25, 25.75, 25.76):
        assert ka._loch_drin(x, 21.0, 3.25, r) == gm.loch_drin(x, 21.0, 3.25, (0.0, 0.0, 30.0, 42.0))
    assert gm.loch_drin(4.25, 21.0, 3.25, (0.0, 0.0, 30.0, 42.0))
    assert not gm.loch_drin(4.2, 21.0, 3.25, (0.0, 0.0, 30.0, 42.0))


def test_loecher_im_geschnittenen_fuss_nur_mit_wand():
    """Gedachte Einheit rechts bei x = 42, Löcher bei 29 und 55; Schnitt bei 20,75 + u − 0,25."""
    def schale(u, **kw):
        return gm.Schale(1, 1, 3, loecher=gm.Loecher(**{"magnete": True, **kw}), ueberstand=(0.0, u, 0.0, 0.0))
    assert schale(20.0).ueberstand_zellen() == [(42.0, 0.0)]
    assert sorted(schale(20.0).ueberstand_lochpositionen()) == [(29.0, -13.0), (29.0, 13.0)]
    # Grenze: Lochrand 29 + 3,25 + 1 = 33,25 genau am Schnitt
    assert len(schale(12.75).ueberstand_lochpositionen()) == 2
    assert schale(12.7).ueberstand_lochpositionen() == []
    # bis kurz vor die nächste Einheit: auch die äußeren Löcher passen
    assert len(schale(41.0).ueberstand_lochpositionen()) == 4       # 55 + 4,25 ≤ 61,5
    assert len(schale(38.7).ueberstand_lochpositionen()) == 2       # 59,25 > 59,2
    # „nur Ecken“: die Löcher des Bins bleiben, der geschnittene Fuß bekommt keine
    ecken = schale(20.0, muster=gm.Lochmuster.ECKEN)
    assert ecken.ueberstand_lochpositionen() == [] and len(ecken.lochpositionen()) == 4
    # ohne Löcher, flach oder zu schmal für einen Fuß: keine
    assert gm.Schale(1, 1, 3, loecher=None, ueberstand=(0, 20, 0, 0)).ueberstand_lochpositionen() == []
    flach = gm.Schale(1, 1, 3, loecher=gm.Loecher(magnete=True), ueberstand=(0, 20, 0, 0),
                      unterseite=(gm.FUSS, gm.FLACH, gm.FUSS, gm.FUSS))
    assert flach.ueberstand_zellen() == [] and flach.ueberstand_lochpositionen() == []
    assert schale(1.7).ueberstand_zellen() == [] and schale(1.75).ueberstand_zellen() == [(42.0, 0.0)]
    # die Stückliste zählt die Löcher im Fuß mit
    assert len(schale(20.0).alle_lochpositionen()) == 6


def test_gedachte_einheiten_in_der_ecke_nur_mit_zwei_fuessen():
    s = gm.Schale(1, 1, 3, ueberstand=(10.0, 10.0, 0.0, 0.0))
    assert sorted(s.ueberstand_zellen()) == [(0.0, -42.0), (42.0, -42.0), (42.0, 0.0)]
    assert s.fuss_rahmen() == pytest.approx((-20.75, -30.5, 30.5, 20.75))
    s = gm.Schale(1, 1, 3, ueberstand=(10.0, 10.0, 0.0, 0.0), unterseite=(gm.FLACH, gm.FUSS, gm.FUSS, gm.FUSS))
    assert s.ueberstand_zellen() == [(42.0, 0.0)]
    assert s.fuss_rahmen() == pytest.approx((-20.75, -30.75, 30.5, 20.75))


def test_groesse_mittig_auf_der_flaeche_mit_ueberstand():
    e = Einsatz(werkzeuge=[Platzierung("klotz")], ueberstand={"links": 10.0, "hinten": 6.0})
    n, m, dx, dy = em.groesse_vorschlagen(e, _bib(KLOTZ))
    assert (n, m) == (1, 1) and dx == pytest.approx(-5.0) and dy == pytest.approx(3.0)


# Planer (Block 60 erweitert)

def _plan_mit_teilzelle(s: sb.Schublade) -> sp.Plan:
    """Beispielschublade 510 × 335, bündig vorne: hinten bleibt eine Teilzelle von 40 mm."""
    plan = sp.plan_fuer(s)
    plan.feld_setzen("f1", achse=sp.Y, ausrichtung=sp.ANFANG)
    return plan


def _schublade() -> sb.Schublade:
    return sb.Schublade("s1", "Werkstatt", innenmass=sb.Innenmass(510.0, 335.0, 100.0))


def test_ueberstand_ueber_teilzelle_ist_nicht_rot_an_der_wand_schon():
    s = _schublade()
    plan = _plan_mit_teilzelle(s)
    r = sp.raster(plan.feld("f1"), plan.spiel_mm)
    assert r.ny == 7 and r.y.raster_start == pytest.approx(0.5)
    groessen = {"a": pz.Groesse(2, 1, 30.0, (("hinten", 35.0),))}
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 0, 6))       # hinterste ganze Zeile, Überstand über die Teilzelle
    b = pz.belegung(s, plan, groessen.get)[0]
    assert b.befunde == set() and b.abdruck.koerper.y1 == pytest.approx(0.5 + 7 * E - 0.25 + 35)
    groessen["a"] = pz.Groesse(2, 1, 30.0, (("hinten", 41.0),))   # 0,25 mm über die Wand hinaus
    b = pz.belegung(s, plan, groessen.get)[0]
    assert b.befunde == {pz.WAND} and b.rot and "Wand" in pz.befund_text(b)


def test_ueberstand_kollidiert_mit_nachbar_und_dessen_ueberstand():
    s = _schublade()
    plan = sp.plan_fuer(s)
    groessen = {"a": pz.Groesse(1, 1, None, (("rechts", 10.0),)), "b": pz.Groesse(1, 1)}
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 0, 0))
    pz.hinzufuegen(s, plan, "b", pz.Platz("f1", 1, 0))       # direkt rechts daneben
    assert {b.kennung: b.befunde for b in pz.belegung(s, plan, groessen.get)} == {
        "a": {pz.UEBERLAPPUNG}, "b": {pz.UEBERLAPPUNG}}
    pz.setzen(s, "b", 0, pz.Platz("f1", 2, 0))               # eine Zelle Luft: frei
    assert all(not b.befunde for b in pz.belegung(s, plan, groessen.get))
    groessen["b"] = pz.Groesse(1, 1, None, (("links", 33.0),))  # Überstand trifft Überstand
    assert all(b.befunde == {pz.UEBERLAPPUNG} for b in pz.belegung(s, plan, groessen.get))


def test_vorschlag_bis_halber_millimeter_vor_wand_und_nachbar():
    s = _schublade()
    plan = _plan_mit_teilzelle(s)
    groessen = {"a": pz.Groesse(2, 1), "b": pz.Groesse(1, 1, None, (("links", 10.0),))}
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 10, 6))      # hinten rechts in der Ecke
    belegt = pz.belegung(s, plan, groessen.get)
    v = pz.ueberstand_vorschlag(belegt, "a")
    # hinten: Wand bei 335, Körper endet bei 0,5 + 294 − 0,25; rechts: Raster mittig, Wand bei 510
    hinten = math.floor((335 - (0.5 + 7 * E - 0.25) - 0.5) * 10) / 10
    rechts = math.floor((510 - (3 + 12 * E - 0.25) - 0.5) * 10 + 1e-6) / 10
    assert v == {"vorne": 0.0, "rechts": pytest.approx(rechts), "hinten": pytest.approx(hinten), "links": 0.0}
    # Nachbar links mit Überstand in derselben Zeile: links bleibt 0 (freie ganze Zellen dazwischen wären Platz
    # für Einsätze); hinten am Rand der ganzen Zellen misst der Vorschlag bis zu dessen Überstand
    pz.setzen(s, "a", 0, pz.Platz("f1", 0, 6))
    pz.hinzufuegen(s, plan, "b", pz.Platz("f1", 2, 6))
    v = pz.ueberstand_vorschlag(pz.belegung(s, plan, groessen.get), "a")
    assert v["links"] == pytest.approx(2.7)                 # Raster in x mittig ab 3 mm: 3 + 0,25 − 0,5
    assert v["rechts"] == 0.0 and v["hinten"] == pytest.approx(hinten)
    assert pz.ueberstand_vorschlag([], "a") is None


def test_vorschlag_dreht_zurueck_und_nimmt_das_kleinste_aller_plaetze():
    s = _schublade()
    plan = _plan_mit_teilzelle(s)
    groessen = {"a": pz.Groesse(1, 2)}
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 10, 6, 90))  # gedreht: 2 × 1, hinten rechts
    v = pz.ueberstand_vorschlag(pz.belegung(s, plan, groessen.get), "a")
    hinten = math.floor((335 - (0.5 + 7 * E - 0.25) - 0.5) * 10 + 1e-6) / 10
    rechts = math.floor((510 - (3 + 12 * E - 0.25) - 0.5) * 10 + 1e-6) / 10
    # 90° gegen den Uhrzeigersinn: hinten in der Schublade ist rechts am Einsatz, rechts in der Schublade vorne
    assert v == {"vorne": pytest.approx(rechts), "rechts": pytest.approx(hinten), "hinten": 0.0, "links": 0.0}
    g = pz.Groesse(1, 2, None, tuple((k, w) for k, w in v.items() if w > 0))
    b = pz.belegung(s, plan, lambda _k: g)[0]
    # rechts liegt eine Teilzelle von 3 mm mit Tasche (Block 74): der Fuß sitzt darin, keine Warnung
    assert b.befunde == set() and not b.rot
    g = pz.Groesse(1, 2, None, g.ueberstand, ("vorne",))     # vorne am Einsatz ist rechts in der Schublade
    assert pz.belegung(s, plan, lambda _k: g)[0].befunde == {pz.FLACH_PROFIL}
    # zweites Exemplar weiter vorn mitten im Feld: dort ist kein Platz, je Seite gilt das Kleinste
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 5, 2, 90))
    v2 = pz.ueberstand_vorschlag(pz.belegung(s, plan, groessen.get), "a")
    assert v2 == {"vorne": 0.0, "rechts": 0.0, "hinten": 0.0, "links": 0.0}


def _schmale_schublade(breite: float) -> tuple[sb.Schublade, sp.Plan]:
    """Ein Feld bündig links, eine Zeile: rechts bleibt ein Reststück (breite − 1 − 84 mm bei zwei Einheiten)."""
    s = sb.Schublade("s", "W", innenmass=sb.Innenmass(breite, 43.0, 100.0))
    plan = sp.plan_fuer(s)
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=sp.ANFANG)
    return s, plan


def test_planer_warnt_wenn_die_unterseite_nicht_zum_feld_passt():
    """Block 69/74: flach über Profil ist gelb, nicht rot. Jeder Rest ist eine Teilzelle mit Tasche, ein Fuß darüber
    ist richtig; die Warnung zum Füllstreifen gibt es nicht mehr."""
    assert not hasattr(pz, "FUSS_STREIFEN")
    s, plan = _schmale_schublade(100.0)                       # Rest 15 mm: Teilzelle
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 0, 0))
    fuss = pz.Groesse(1, 1, None, (("rechts", 10.0),))
    a = pz.belegung(s, plan, lambda _k: fuss)[0]
    assert a.befunde == set()                                 # rechts liegt die zweite ganze Zelle
    pz.setzen(s, "a", 0, pz.Platz("f1", 1, 0))
    a = pz.belegung(s, plan, lambda _k: fuss)[0]
    assert pz.unter_ueberstand(plan, a.abdruck, "rechts") == sp.TEIL
    assert a.befunde == set() and not a.rot and not a.gelb
    flach = pz.Groesse(1, 1, None, (("rechts", 10.0),), ("rechts",))
    a = pz.belegung(s, plan, lambda _k: flach)[0]
    assert a.befunde == {pz.FLACH_PROFIL} and not a.rot and a.gelb
    assert "flacher Überstand" in pz.befund_text(a)
    # flach über der ganzen Zelle links daneben und über einer Teilzelle: Warnung
    links = pz.Groesse(1, 1, None, (("links", 10.0),), ("links",))
    assert pz.belegung(s, plan, lambda _k: links)[0].befunde == {pz.FLACH_PROFIL}
    s, plan = _schmale_schublade(110.0)                       # Rest 25 mm: Teilzelle
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 1, 0))
    assert pz.belegung(s, plan, lambda _k: flach)[0].befunde == {pz.FLACH_PROFIL}
    assert pz.belegung(s, plan, lambda _k: fuss)[0].befunde == set()
    # gedreht: die flache Seite vorne am Einsatz liegt bei 90° rechts in der Schublade
    gedreht = pz.Groesse(1, 1, None, (("vorne", 10.0),), ("vorne",))
    assert pz.flach_gedreht(gedreht, 90) == {"rechts"}
    pz.setzen(s, "a", 0, pz.Platz("f1", 1, 0, 90))
    assert pz.belegung(s, plan, lambda _k: gedreht)[0].befunde == {pz.FLACH_PROFIL}
    # zusammen mit einer Kollision bleibt es rot
    zu_weit = pz.Groesse(1, 1, None, (("rechts", 30.0),), ("rechts",))
    pz.setzen(s, "a", 0, pz.Platz("f1", 1, 0))
    b = pz.belegung(s, plan, lambda _k: zu_weit)[0]
    assert b.befunde == {pz.WAND, pz.FLACH_PROFIL} and b.rot and not b.gelb


def test_ueberstand_kollidiert_mit_innerer_wand():
    """Block 60 offen, seit Block 62 umgesetzt: auch eine Wand zwischen zwei Feldern begrenzt den Überstand."""
    s = _schublade()
    plan = sp.plan_fuer(s)
    plan.teilen("f1", sp.X, 300.0)                           # Wand bei x = 300, links 7 Einheiten und 2,5 mm Rest
    r = sp.raster(plan.feld("f1"), plan.spiel_mm)
    assert r.nx == 7 and r.x.rest_ende == pytest.approx(2.5)
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 6, 0))
    g = pz.Groesse(1, 1, None, (("rechts", 2.5),))
    assert pz.belegung(s, plan, lambda _k: g)[0].befunde == set()          # endet bei 299,25
    g = pz.Groesse(1, 1, None, (("rechts", 3.5),))
    b = pz.belegung(s, plan, lambda _k: g)[0]
    assert b.befunde == {pz.WAND} and b.rot
    # der Rest von 2,5 mm ist eine Teilzelle (Block 74): Fuß passt, flach warnt, solange ein Fuß möglich wäre
    g = pz.Groesse(1, 1, None, (("rechts", 2.0),), ("rechts",))
    assert pz.belegung(s, plan, lambda _k: g)[0].befunde == {pz.FLACH_PROFIL}
    g = pz.Groesse(1, 1, None, (("rechts", 1.5),), ("rechts",))            # zu schmal für einen Fuß: nichts
    assert pz.belegung(s, plan, lambda _k: g)[0].befunde == set()


# Körper (build123d)

bd = None


@pytest.fixture(scope="module")
def g():
    global bd
    bd = pytest.importorskip("build123d")
    from werkzeugkontur import gridfinity
    return gridfinity


def _menge(teil):
    return 0.0 if teil is None else teil.volume


def _punkt(teil, x, y, z, a=0.05):
    return _menge(teil & (bd.Pos(x, y, z) * bd.Box(a, a, a)))


def _unten(teil, z1=gm.FUSS_HOEHE_MM - 0.01):
    """Teil des Körpers unterhalb der Oberkante des Fußprofils."""
    return teil & (bd.Pos(0, 0, -1) * bd.Box(400, 400, z1 + 1, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))


def test_koerper_voll_mit_geschnittenem_fuss(g):
    ohne = g.bin_koerper(g.Schale(2, 1, 5))
    s = g.Schale(2, 1, 5, ueberstand=(0.0, 20.0, 0.0, 0.0))
    mit = g.bin_koerper(s)
    assert mit.is_valid and len(mit.solids()) == 1
    assert mit.volume > ohne.volume + 1000
    bb = mit.bounding_box()
    assert bb.max.X == pytest.approx(41.75 + 20, abs=1e-3) and bb.min.X == pytest.approx(-41.75, abs=1e-3)
    # der Fuß läuft im Raster weiter (gedachte Einheit bei x = 63) und endet 0,25 mm vor dem Außenrand
    unten = _unten(mit)
    ub = unten.bounding_box()
    assert ub.max.X == pytest.approx(41.75 + 20 - 0.25, abs=1e-3) and ub.min.X == pytest.approx(-41.75, abs=0.02)
    assert ub.max.Y == pytest.approx(20.75, abs=0.02)
    assert _menge(unten) > _menge(_unten(ohne)) + 300
    # Profil wie ein Fuß: unten 2,95 mm eingezogen ab der gedachten Einheit (63 − 20,75), an der Rasterlinie Spalt
    assert _punkt(mit, 42.25 + 2.95 + 0.15, 0, 0.03) > 0 and _punkt(mit, 42.25 + 2.95 - 0.15, 0, 0.03) == 0
    assert _punkt(mit, 42.0, 0, 2.0) == 0                     # zwischen den Füßen
    assert _punkt(mit, 61.4, 0, 0.1) > 0 and _punkt(mit, 61.6, 0, 0.1) == 0 and _punkt(mit, 61.6, 0, 4.0) == 0
    # über dem Fuß voll bis an den Rand, keine Fase
    for x in (42.0, 50.0, 61.7):
        assert _punkt(mit, x, 0, gm.FUSS_HOEHE_MM + 0.1) > 0
    # die Lippe läuft über den Überstand bis an dessen Außenrand (Block 81), an der Rasterkante ist innen frei
    oben = 35 + 2.0
    assert _punkt(mit, 41.75 + 20 - 1.0, 0, oben, 0.2) > 0
    assert _punkt(mit, 41.75 - 1.0, 0, oben, 0.2) == 0
    assert _punkt(mit, -41.75 + 1.0, 0, oben, 0.2) > 0
    assert bb.max.Z == pytest.approx(35 + gm.LIPPE_HOEHE_MM, abs=0.02)


def _lippe_teil(teil, oben):
    """Teil des Körpers über der Wandoberkante."""
    return teil & (bd.Pos(0, 0, oben + 0.01) * bd.Box(400, 400, 10, align=(bd.Align.CENTER, bd.Align.CENTER,
                                                                             bd.Align.MIN)))


def test_lippe_laeuft_bis_zum_aussenrand(g):
    """Block 81: Überstand vorne und rechts. Die Lippe folgt dem Umriss samt Überstand, ihre Oberkante reicht auf allen
    Seiten bis an den Außenrand, die Ecken sind rund, das Profil innen ist auf allen Seiten dasselbe."""
    s = gm.Schale(2, 1, 3, ueberstand=(8.0, 12.0, 0.0, 0.0))
    teil = g.bin_koerper(s)
    assert teil.is_valid and len(teil.solids()) == 1
    oben = s.oberkante_mm
    rx0, ry0, rx1, ry1 = s.koerper_rahmen
    lippe = _lippe_teil(teil, oben)
    lb = lippe.bounding_box()
    assert (lb.min.X, lb.min.Y, lb.max.X, lb.max.Y) == pytest.approx((rx0, ry0, rx1, ry1), abs=1e-3)
    assert lb.max.Z == pytest.approx(oben + gm.LIPPE_HOEHE_MM, abs=0.02)
    # Oberkante bis an den Rand: knapp unter der Spitze (Einzug 0,4 mm bei 4,0 mm) Material dicht am Außenrand
    z = oben + 4.0
    for x, y in ((rx1 - 0.2, 0.0), (rx0 + 0.2, 0.0), (0.0, ry0 + 0.2), (0.0, ry1 - 0.2)):
        assert _punkt(teil, x, y, z) > 0
    # Profil: an der senkrechten Stufe (1,9 mm Einzug) Material bis 1,9 mm, dahinter frei, auf jeder Seite gleich
    z = oben + 1.6
    for x, y, dx, dy in ((rx1, 0.0, -1, 0), (rx0, 0.0, 1, 0), (0.0, ry0, 0, 1), (0.0, ry1, 0, -1)):
        assert _punkt(teil, x + dx * 1.7, y + dy * 1.7, z) > 0
        assert _punkt(teil, x + dx * 2.1, y + dy * 2.1, z) == 0
    # an der alten Rasterkante rechts und vorne keine Stufe mehr: innen frei
    b, t = s.aussen_mm
    assert _punkt(teil, b / 2 - 1.0, 0.0, z) == 0 and _punkt(teil, 0.0, -t / 2 + 1.0, z) == 0
    # Ecken rund: in der Ecke des Rahmens kein Material, auch nicht in der Lippe
    for x, y in ((rx1 - 0.3, ry0 + 0.3), (rx0 + 0.3, ry0 + 0.3), (rx1 - 0.3, ry1 - 0.3)):
        assert _punkt(teil, x, y, oben + 0.5) == 0
    assert _punkt(teil, rx1 - 0.3, ry0 + 5.0, oben + 0.5) > 0


def test_lippe_ohne_ueberstand_unveraendert(g):
    """Block 81: Ohne Überstand ist der Bin derselbe wie vorher (Volumen aus dem Stand vor Block 81)."""
    assert g.bin_koerper(gm.Schale(1, 1, 3)).volume == pytest.approx(35700.670886, rel=1e-7)
    assert g.bin_koerper(gm.Schale(3, 2, 5, loecher=gm.Loecher(magnete=True))).volume == pytest.approx(358666.662803, rel=1e-7)


def test_ecken_bleiben_rund_und_der_fuss_im_umriss(g):
    """Zwei Seiten mit Fuß: gedachte Einheiten rechts, vorne und in der Ecke; alles unter dem Körper liegt im
    Umriss samt Überstand (abgerundet wie der Bin), außen 0,25 mm zurück."""
    s = g.Schale(1, 1, 3, ueberstand=(10.0, 10.0, 0.0, 0.0))
    teil = g.bin_koerper(s)
    assert teil.is_valid and len(teil.solids()) == 1
    x0, y0, x1, y1 = s.fuss_rahmen()
    umriss = g._abgerundet(x1 - x0 + 0.04, y1 - y0 + 0.04, g.ECKRADIUS_MM, -1).moved(
        bd.Location(((x0 + x1) / 2, (y0 + y1) / 2, 0)))
    prisma = bd.extrude(umriss, amount=10)
    assert _menge(_unten(teil) - prisma) == pytest.approx(0, abs=1e-3)
    # die äußere Ecke ist rund: in der Ecke des Rahmens kein Material, auch nicht im Fuß
    rx0, ry0, rx1, ry1 = s.koerper_rahmen
    assert _punkt(teil, rx1 - 0.3, ry0 + 0.3, 2.0) == 0 and _punkt(teil, rx1 - 0.3, ry0 + 0.3, 8.0) == 0
    assert _punkt(teil, rx1 - 0.3, ry0 + 5.0, 8.0) > 0
    # Fuß in der Ecke vorhanden (gedachte Einheit bei 42, −42)
    assert _punkt(teil, 26.0, -26.0, 1.0) > 0


def test_flache_seite_ohne_fuss_auf_plattenhoehe(g):
    s = g.Schale(2, 1, 3, ueberstand=(0.0, 20.0, 0.0, 0.0), unterseite=(gm.FUSS, gm.FLACH, gm.FUSS, gm.FUSS))
    teil = g.bin_koerper(s)
    assert teil.is_valid and len(teil.solids()) == 1
    # unter dem Überstand nichts bis zur Oberkante des Fußprofils, 0,1 mm über der Grundplatte
    rechts = bd.Pos(41.76, -30, -1) * bd.Box(30, 60, 1 + gm.FUSS_HOEHE_MM - 0.01,
                                              align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN))
    assert _menge(teil & rechts) == pytest.approx(0, abs=1e-6)
    assert gm.ueberstand_unterseite_mm() == pytest.approx(gm.GRUNDPLATTE_HOEHE_MM + 0.1)
    for x in (42.0, 50.0, 61.7):
        assert _punkt(teil, x, 0, gm.FUSS_HOEHE_MM + 0.05, 0.05) > 0
    # die Füße der ganzen Einheiten bleiben
    assert _menge(_unten(teil)) == pytest.approx(_menge(_unten(g.bin_koerper(g.Schale(2, 1, 3)))), rel=1e-6)


def test_magnetloecher_im_geschnittenen_fuss_nur_mit_wand(g):
    mit = g.bin_koerper(g.Schale(1, 1, 3, loecher=gm.Loecher(magnete=True), ueberstand=(0.0, 20.0, 0.0, 0.0)))
    assert mit.is_valid
    assert _punkt(mit, 29.0, 13.0, 1.0) == 0 and _punkt(mit, 29.0, -13.0, 1.0) == 0      # Loch
    knapp = g.bin_koerper(g.Schale(1, 1, 3, loecher=gm.Loecher(magnete=True), ueberstand=(0.0, 12.0, 0.0, 0.0)))
    assert knapp.is_valid and _punkt(knapp, 29.0, 13.0, 1.0) > 0                       # kein Loch, Fuß voll


@pytest.mark.parametrize("breite, unterseite", [
    (110.0, gm.FUSS), (100.0, gm.FUSS), (88.0, gm.FUSS), (100.0, gm.FLACH), (88.0, gm.FLACH)])
def test_sitz_in_teilzelle(g, breite, unterseite):
    """B15 rechnerisch: Bin 2 × 1 bündig links, Überstand rechts nach Vorschlag über das Reststück von 25, 15 oder
    3 mm. Seit Block 74 ist jeder Rest eine Teilzelle mit am Rand geschnittener Tasche: der geschnittene Fuß sitzt
    darin ohne Überschneidung, flach liegt darüber."""
    from werkzeugkontur import kacheln as ka
    from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE
    s = sb.Schublade("s", "W", innenmass=sb.Innenmass(breite, 43.0, 100.0))
    plan = sp.plan_fuer(s)
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=sp.ANFANG)
    groesse = pz.Groesse(2, 1)
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 0, 0))
    vorschlag = pz.ueberstand_vorschlag(pz.belegung(s, plan, lambda _k: groesse), "a")
    assert vorschlag["rechts"] == pytest.approx(math.floor((breite - 0.5 - 84 + 0.25 - 0.5) * 10 + 1e-6) / 10)
    kachel = ka.kachelung(plan, H2D_EINE_DUESE).kacheln[0]
    zellen = [t[2] for t in sp.raster(plan.feld("f1"), plan.spiel_mm).x.teile()]
    assert zellen == [sp.GANZ, sp.GANZ, sp.TEIL]
    assert len(kachel.taschen) == 3
    platte = g.grundplatte_koerper(kachel, plan.grundplatte)
    flach = (gm.FUSS, unterseite, gm.FUSS, gm.FUSS)
    teil = g.bin_koerper(g.Schale(2, 1, 3, ueberstand=(0.0, vorschlag["rechts"], 0.0, 0.0), unterseite=flach))
    sitz = bd.Pos(42.0, 21.0, plan.grundplatte.boden_mm) * teil       # Ursprung der Kachel am Raster
    assert _menge(platte & sitz) == pytest.approx(0, abs=1e-3)
    if unterseite == gm.FUSS:
        # der Fuß reicht wirklich über das Raster hinaus in das Reststück, bis 0,25 mm vor den Rand der Platte
        fuss = sitz & (bd.Pos(84.5, -5, -1) * bd.Box(60, 60, 1 + gm.GRUNDPLATTE_HOEHE_MM,
                                                    align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN)))
        assert _menge(fuss) > (100 if breite > 90 else 20)
        assert fuss.bounding_box().max.X == pytest.approx(kachel.rechteck.x1 - kachel.rechteck.x0 - 0.25 - 0.05,
                                                          abs=0.06)


def test_koerper_tasche_im_ueberstand_volle_tiefe(g):
    from werkzeugkontur.einsatz import EinsatzKoerper, einsatz_koerper
    from werkzeugkontur.einsatzmodell import Druckbett
    bett = Druckbett("unbegrenzt", math.inf, math.inf)
    e = Einsatz(breite=1, tiefe=1, ueberstand={"rechts": 15.0}, werkzeuge=[Platzierung("klotz", x_mm=12.0)])
    k = einsatz_koerper(e, _bib(KLOTZ), bett)
    assert k.teil.is_valid and len(k.teil.solids()) == 1 and k.warnungen == []
    assert not hasattr(k, "pfeile") and "pfeile" not in EinsatzKoerper.__dataclass_fields__
    oben = k.schale.oberkante_mm
    tiefe = KLOTZ.hoehe_mm                                          # Standardtiefe = Werkzeughöhe (10.12.2026)
    assert k.schale.hoehe == gm.hoehe_fuer(tiefe, e.boden_mm)            # keine Höhe für eine Fase
    boden = oben - tiefe
    # Boden im Überstand (Außenkante bei 20,75) auf derselben Höhe wie mitten im Bin (x = 0)
    for x in (0.0, 22.0, 26.0):
        assert _punkt(k.teil, x, 0, boden + 0.1) == 0
        assert _punkt(k.teil, x, 0, boden - 0.1) > 0
    # die Oberkante neben der Tasche bleibt voll, ohne Pfeil
    assert _punkt(k.teil, 30.0, 15.0, oben - 0.3) > 0


# Export

def test_dateiname_und_umriss_im_dxf(tmp_path):
    pytest.importorskip("PySide6")
    from werkzeugkontur import einsatz_export as ex
    from werkzeugkontur.gui_einsatz import export_name
    e = Einsatz(name="Ratsche", breite=2, tiefe=1, ueberstand={"rechts": 12.5}, werkzeuge=[Platzierung("klotz")])
    s = em.schale(e, em.taschen(e, _bib(KLOTZ))[0])
    assert export_name(e, s) == f"Ratsche 2x1x{s.hoehe}_Ueberstand"
    assert export_name(Einsatz(name="Ratsche"), em.schale(Einsatz(), [])) == "Ratsche 1x1x1"
    inhalt = ex.export_inhalt(e, _bib(KLOTZ))
    layer = {l.name: l for l in inhalt.weitere}
    assert {ex.LAYER_BIN, ex.LAYER_BIN_RASTER} <= set(layer)
    assert not hasattr(ex, "LAYER_PFEIL") and "Pfeil" not in layer
    punkte = np.vstack([np.array([s_.start for s_ in k.segmente]) for k in layer[ex.LAYER_BIN].konturen])
    assert punkte[:, 0].max() == pytest.approx(41.75 + 12.5) and punkte[:, 0].min() == pytest.approx(-41.75)
    ohne = {l.name for l in ex.export_inhalt(Einsatz(werkzeuge=[Platzierung("klotz")]), _bib(KLOTZ)).weitere}
    assert ex.LAYER_BIN_RASTER not in ohne
    pfade = ex.schreiben(e, _bib(KLOTZ), tmp_path / "x.dxf")
    assert "Pfeil" not in pfade[1].read_text(encoding="utf-8")
