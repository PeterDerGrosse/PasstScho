# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 60: Einsätze in der Schublade platzieren, Datenmodell (Suite S51a, S51b, S52)."""

import json

import pytest

from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladen as sb
from werkzeugkontur import schubladenplan as sp

E = sp.EINHEIT_MM
# Beispielschublade 510 × 335: 12 × 7 ganze Einheiten, Raster mittig ab x = 3, y = 20,5
X0, Y0 = 3.0, 20.5


def _schublade(hoehe=100.0) -> sb.Schublade:
    return sb.Schublade("s1", "Werkstatt", innenmass=sb.Innenmass(510.0, 335.0, hoehe))


def _groessen(**werte):
    return lambda kennung: werte.get(kennung)


def test_raster_der_beispielschublade():
    plan = sp.plan_fuer(_schublade())
    r = plan.raster("f1")
    assert (r.nx, r.ny) == (12, 7)
    assert r.x.raster_start == pytest.approx(X0) and r.y.raster_start == pytest.approx(Y0)


def test_einrasten_mit_der_mitte_unter_der_maus():
    plan = sp.plan_fuer(_schublade())
    g = pz.Groesse(2, 3)
    platz, grund = pz.einrasten(plan, X0 + 5 * E, Y0 + 2.5 * E, g)
    assert grund == "" and (platz.feld, platz.i, platz.j, platz.drehung) == ("f1", 4, 1, 0)
    # etwas daneben rastet auf dieselbe Zelle, ab einer halben Einheit auf die nächste
    assert pz.einrasten(plan, X0 + 5 * E + 20, Y0 + 2.5 * E - 20, g)[0].i == 4
    assert pz.einrasten(plan, X0 + 5 * E + 22, Y0 + 2.5 * E, g)[0].i == 5
    # gedreht tauschen Breite und Tiefe
    platz, _ = pz.einrasten(plan, X0 + 5 * E, Y0 + 2.5 * E, g, 90)
    assert (platz.i, platz.j, platz.drehung) == (4, 2, 90)
    assert pz.masse(g, 90) == (3, 2) and pz.masse(g, 180) == (2, 3)
    # mit eigenem Griff (Verschieben): linke vordere Ecke unter der Maus
    assert (pz.einrasten(plan, X0 + 7 * E + 5, Y0 + 3 * E + 5, g, 0, (0.0, 0.0))[0].i) == 7


def test_teilzellen_nimmt_ein_einsatz_nicht_ein():
    plan = sp.plan_fuer(_schublade())
    g = pz.Groesse(2, 2)
    # Maus in der Teilzelle links vorne: der Einsatz bleibt auf den ganzen Zellen
    platz, _ = pz.einrasten(plan, 1.0, 5.0, g)
    assert (platz.i, platz.j) == (0, 0)
    platz, _ = pz.einrasten(plan, 509.0, 334.0, g)
    assert (platz.i, platz.j) == (10, 5)
    a = pz.abdruck(plan, platz, g)
    assert not a.ausserhalb and a.fuss.x1 == pytest.approx(X0 + 12 * E)


def test_freie_felder_nehmen_keine_einsaetze_an():
    plan = sp.plan_fuer(_schublade())
    plan.feld_setzen("f1", art=sp.FREI)
    platz, grund = pz.einrasten(plan, 100, 100, pz.Groesse(1, 1))
    assert platz is None and "Gridfinity-Einsätze nur" in grund
    assert pz.einrasten(plan, 600, 100, pz.Groesse(1, 1))[0] is None


def test_abdruck_fuss_und_koerper():
    plan = sp.plan_fuer(_schublade())
    g = pz.Groesse(2, 1)
    a = pz.abdruck(plan, pz.Platz("f1", 4, 1), g)
    assert (a.fuss.x0, a.fuss.y0, a.fuss.x1, a.fuss.y1) == pytest.approx((X0 + 4 * E, Y0 + E, X0 + 6 * E, Y0 + 2 * E))
    # der Körper ist der Bin, ringsum ein halbes Spiel kleiner (83,5 × 41,5 mm)
    assert a.koerper.breite == pytest.approx(83.5) and a.koerper.tiefe == pytest.approx(41.5)
    assert a.zellen() == [(4, 1), (5, 1)]
    assert pz.abdruck(plan, pz.Platz("f9", 0, 0), g) is None


def test_ueberstand_dreht_mit_und_vergroessert_nur_den_koerper():
    """Vorbereitung für Block 62: Überstand auf den Seiten des Einsatzes, gedreht auf die Seiten der Schublade."""
    g = pz.Groesse.aus_daten({"breite": 1, "tiefe": 1, "ueberstand": {"vorne": 5, "links": 0}})
    assert g.ueberstand == (("vorne", 5.0),)
    assert pz.ueberstand_gedreht(g, 90)["rechts"] == 5.0 and pz.ueberstand_gedreht(g, 270)["links"] == 5.0
    plan = sp.plan_fuer(_schublade())
    a = pz.abdruck(plan, pz.Platz("f1", 0, 0, 90), g)
    assert a.fuss.x1 == pytest.approx(X0 + E) and a.koerper.x1 == pytest.approx(X0 + E - 0.25 + 5)
    assert not a.ausserhalb                    # über das Raster ragt nur der Fuß


def test_rote_faelle_ohne_sperre():
    s = _schublade(hoehe=50.0)
    plan = sp.plan_fuer(s)
    groessen = _groessen(a=pz.Groesse(2, 2, 30.0), b=pz.Groesse(2, 2, 30.0), c=pz.Groesse(13, 1, 30.0),
                         d=pz.Groesse(1, 1, 60.0))
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 0, 0))
    pz.hinzufuegen(s, plan, "b", pz.Platz("f1", 1, 1))       # überlappt a
    pz.hinzufuegen(s, plan, "c", pz.Platz("f1", 0, 6))       # 13 Einheiten in 12
    pz.hinzufuegen(s, plan, "d", pz.Platz("f1", 8, 3))       # zu hoch
    pz.hinzufuegen(s, plan, "x", pz.Platz("f1", 10, 3))      # Einsatz fehlt
    befunde = {b.kennung: b.befunde for b in pz.belegung(s, plan, groessen)}
    # c ragt über die ganzen Zellen und damit auch über den Rand der Schublade (Block 62)
    assert befunde == {"a": {pz.UEBERLAPPUNG}, "b": {pz.UEBERLAPPUNG}, "c": {pz.AUSSERHALB, pz.WAND},
                       "d": {pz.ZU_HOCH}, "x": {pz.FEHLT}}
    # nebeneinander berühren sich die Körper nicht
    pz.setzen(s, "b", 0, pz.Platz("f1", 2, 0))
    befunde = {b.kennung: b.befunde for b in pz.belegung(s, plan, groessen)}
    assert befunde["a"] == set() and befunde["b"] == set()
    # über das Raster hinaus verschoben: außerhalb
    pz.setzen(s, "b", 0, pz.Platz("f1", 11, 0))
    b = next(x for x in pz.belegung(s, plan, groessen) if x.kennung == "b")
    assert b.befunde == {pz.AUSSERHALB, pz.WAND} and b.rot and "ragt" in pz.befund_text(b)


def test_freie_flaeche_je_feld():
    s = _schublade()
    plan = sp.plan_fuer(s)
    groessen = _groessen(a=pz.Groesse(2, 3), b=pz.Groesse(2, 2))
    assert pz.freie_flaeche(plan, []) == {"f1": (84, 84)}
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 0, 0))
    pz.hinzufuegen(s, plan, "b", pz.Platz("f1", 1, 1))       # überlappt: jede Zelle zählt einmal
    pz.hinzufuegen(s, plan, "b", pz.Platz("f1", 11, 6))      # ragt hinaus: nur die Zelle im Raster
    frei = pz.freie_flaeche(plan, pz.belegung(s, plan, groessen))
    assert frei == {"f1": (84 - 6 - 2 - 1, 84)} and pz.frei_text(*frei["f1"]) == "75 von 84 E frei"
    plan.teilen("f1", sp.X, 300.0)
    plan.feld_setzen("f2", art=sp.FREI)
    assert set(pz.freie_flaeche(plan, [])) == {"f1"}


def test_zaehlung_und_anzahl_waechst_beim_hineinziehen():
    s = _schublade()
    s.einsaetze.append(sb.Posten("a", 3))                     # alte Schublade ohne Positionen
    plan = sp.plan_fuer(s)
    assert pz.zaehlung(s, plan, "a") == (0, 3) and pz.zaehl_text(0, 3) == "0 von 3 platziert"
    for i in range(3):
        assert pz.hinzufuegen(s, plan, "a", pz.Platz("f1", i, 0)) == i
    assert pz.zaehlung(s, plan, "a") == (3, 3)
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 5, 0))
    assert pz.zaehlung(s, plan, "a") == (4, 4)
    pz.hinzufuegen(s, plan, "neu", pz.Platz("f1", 0, 3))
    assert pz.zaehlung(s, plan, "neu") == (1, 1)
    # Platz räumen: Exemplar bleibt; herausnehmen: Anzahl sinkt
    pz.raeumen(s, "a", 0)
    assert pz.zaehlung(s, plan, "a") == (3, 4)
    pz.herausnehmen(s, "a", 0)
    assert pz.zaehlung(s, plan, "a") == (2, 3)
    pz.herausnehmen(s, "neu", 0)
    assert s.anzahl("einsatz", "neu") == 0 and [p.kennung for p in s.einsaetze] == ["a"]
    with pytest.raises(ValueError):
        pz.setzen(s, "a", 5, pz.Platz("f1", 0, 0))
    assert pz.zaehlung(s, None, "a") == (0, 3)


def test_feld_verschwindet_platz_gilt_als_nicht_platziert():
    s = _schublade()
    plan = sp.plan_fuer(s)
    wand = plan.teilen("f1", sp.X, 300.0)                   # f1 links, f3 rechts
    neu = plan.waende()[0].wand.b.id
    pz.hinzufuegen(s, plan, "a", pz.Platz(neu, 0, 0))
    assert pz.zaehlung(s, plan, "a") == (1, 1)
    plan.wand_entfernen(wand)                              # das linke, größere Feld bleibt
    assert plan.feld(neu) is None
    assert pz.zaehlung(s, plan, "a") == (0, 1) and pz.belegung(s, plan, _groessen(a=pz.Groesse(1, 1))) == []
    assert len(pz.plaetze(s.einsaetze[0])) == 1             # der Eintrag bleibt stehen
    # ein neuer Platz nimmt den verwaisten Eintrag, die Anzahl bleibt
    assert pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 2, 2)) == 0
    assert pz.zaehlung(s, plan, "a") == (1, 1)
    # freies Feld: ebenso nicht platziert
    plan.feld_setzen("f1", art=sp.FREI)
    assert pz.zaehlung(s, plan, "a") == (0, 1)


def test_drehen_behaelt_die_ecke_und_bleibt_im_raster():
    plan = sp.plan_fuer(_schublade())
    g = pz.Groesse(1, 3)
    p = pz.gedreht(plan, pz.Platz("f1", 2, 1), g)
    assert (p.i, p.j, p.drehung) == (2, 1, 90)
    p = pz.gedreht(plan, pz.Platz("f1", 11, 0), g)          # 3 breit an der rechten Kante: rückt zurück
    assert (p.i, p.j, p.drehung) == (9, 0, 90)
    assert pz.gedreht(plan, pz.Platz("f1", 0, 0, 270), g).drehung == 0


def test_json_hin_und_zurueck_mit_unbekannten_feldern():
    s = _schublade()
    plan = sp.plan_fuer(s)
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 1, 2, 90, {"zukunft": True}))
    s.einsaetze[0].extra["notiz"] = "x"
    roh = json.loads(json.dumps(s.nach_json()))
    assert roh["einsaetze"] == [{"notiz": "x", "plaetze": [{"zukunft": True, "feld": "f1", "zelle": [1, 2],
                                                            "drehung": 90}], "kennung": "a", "anzahl": 1}]
    zurueck = sb.Schublade.aus_json(roh)
    assert zurueck == s
    p = pz.plaetze(zurueck.einsaetze[0])[0]
    assert (p.feld, p.i, p.j, p.drehung, p.extra) == ("f1", 1, 2, 90, {"zukunft": True})


def test_unlesbare_plaetze_und_anzahl_aus_der_datei():
    roh = {"kennung": "a", "anzahl": 1, "plaetze": [{"feld": "f1", "zelle": [0, 0]}, {"feld": "f1", "zelle": [1, 0]},
                                                    {"feld": "", "zelle": [2, 0]}, {"feld": "f1", "zelle": "x"},
                                                    {"feld": "f1", "zelle": [3, 0], "drehung": 45}, "kaputt"]}
    p = sb.Posten.aus_json(roh)
    assert p.anzahl == 5                                     # nie weniger Exemplare als Plätze
    assert [(x.i, x.j) for x in pz.plaetze(p)] == [(0, 0), (1, 0)]
    # Anzahl im Reiter senken: die zuletzt gesetzten Plätze fallen weg
    liste = [p]
    sb.posten_setzen(liste, "a", 1)
    assert p.anzahl == 1 and len(p.extra["plaetze"]) == 1


def test_rueckwaertssuche_bleibt_unveraendert():
    b = sb.Bestand()
    s = b.anlegen(_schublade())
    s.einsaetze.append(sb.Posten("a", 2))
    zeilen_vorher = sb.fundort_zeilen(b, "einsatz", "a")
    plan = sp.plan_fuer(s)
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 0, 0))
    pz.hinzufuegen(s, plan, "a", pz.Platz("f1", 2, 0))
    assert sb.fundort_zeilen(b, "einsatz", "a") == zeilen_vorher == ["Werkstatt › Schrank 1 › Schublade 1 (2×)"]
    assert b.mit("einsatz", "a")[0][1] == 2
