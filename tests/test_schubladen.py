# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 53: Schubladen, Modell und Dateien (Lastenheft der Suite S46 bis S48)."""

import json

import pytest

from werkzeugkontur import ablage as ab
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import schubladen as sb
from werkzeugkontur.bezuege import schubladen_mit_einsatz


def _schublade(ort="Werkstatt", schrank=1, nummer=1, **kw) -> sb.Schublade:
    return sb.Schublade(kennung=kw.pop("kennung", ""), ort=ort, schrank=schrank, nummer=nummer, **kw)


def _ausfuehren(ordner, alt: sb.Bestand, neu: sb.Bestand) -> sb.Aenderung:
    a = sb.aenderung(ordner, alt, neu)
    a.anwenden()
    return a


def test_json_hin_und_zurueck_mit_unbekannten_feldern():
    s = _schublade("Keller", 2, 3, kennung="s1", bemerkung="Bohrer",
                   innenmass=sb.Innenmass(400.0, 500.0, 62.5),
                   einsaetze=[sb.Posten("e1", 2, {"position": [1, 2]})], werkzeuge=[sb.Posten("w1")],
                   extra={"farbe": "rot"})
    d = s.nach_json()
    assert d["format"] == 1 and d["innenmass"] == {"breite": 400.0, "tiefe": 500.0, "hoehe": 62.5}
    assert d["einsaetze"] == [{"position": [1, 2], "kennung": "e1", "anzahl": 2}] and d["farbe"] == "rot"
    assert sb.Schublade.aus_json(json.loads(json.dumps(d))) == s
    leer = _schublade(kennung="s2").nach_json()
    assert leer["innenmass"] is None and sb.Schublade.aus_json(leer).innenmass.leer
    for kaputt in ({**d, "format": 2}, {**d, "schrank": 0}, {**d, "nummer": 1.5}, {**d, "ort": "  "},
                   {**d, "einsaetze": [{"anzahl": 1}]}):
        with pytest.raises(ValueError):
            sb.Schublade.aus_json(kaputt)


def test_eindeutig_mit_ort_ohne_gross_und_klein():
    b = sb.Bestand()
    b.anlegen(_schublade("Werkstatt", 2, 3))
    with pytest.raises(ValueError, match="Werkstatt › Schrank 2 › Schublade 3 gibt es schon"):
        b.anlegen(_schublade("  werkstatt ", 2, 3))
    s = b.anlegen(_schublade("WERKSTATT", 2, 4))
    assert s.ort == "Werkstatt" and b.orte() == ["Werkstatt"]          # Schreibweise des vorhandenen Orts
    s.nummer = 3
    with pytest.raises(ValueError, match="gibt es schon"):
        b.ersetzen(s)


def test_anzeige_baum_und_natuerliche_sortierung():
    b = sb.Bestand()
    for ort, schrank, nummer in (("Regal 10", 1, 1), ("Regal 2", 1, 1), ("Keller", 10, 2), ("Keller", 2, 11),
                                 ("Keller", 2, 3)):
        b.anlegen(_schublade(ort, schrank, nummer))
    b.schrank_bemerkung_setzen("keller", 2, "Rollwagen")
    baum = b.baum()
    assert [o for o, _ in baum] == ["Keller", "Regal 2", "Regal 10"]
    assert [(nr, bem, [s.nummer for s in liste]) for nr, bem, liste in baum[0][1]] == \
        [(2, "Rollwagen", [3, 11]), (10, "", [2])]
    assert b.anzeige(baum[0][1][0][2][0]) == "Keller › Schrank 2 (Rollwagen) › Schublade 3"


def test_naechste_freie_nummer():
    b = sb.Bestand()
    assert b.naechste_nummer("Werkstatt", 1) == 1
    for n in (1, 2, 4):
        b.anlegen(_schublade(nummer=n))
    assert b.naechste_nummer("werkstatt", 1) == 3 and b.naechste_nummer("Werkstatt", 2) == 1


def test_schraenke_json_entsteht_und_verschwindet(tmp_path):
    ordner = tmp_path / "Schubladen"
    alt = sb.lesen(ordner)
    neu = alt.kopie()
    s = neu.anlegen(_schublade("Werkstatt", 2, 1))
    _ausfuehren(ordner, alt, neu)
    datei = ordner / sb.SCHRAENKE
    assert json.loads(datei.read_text(encoding="utf-8"))["schraenke"] == \
        [{"ort": "Werkstatt", "schrank": 2, "bemerkung": ""}]
    assert (ordner / "Werkstatt-2-1.json").is_file()
    alt = sb.lesen(ordner)
    assert sb.lesen(ordner).hinweise == [] and datei.read_bytes() == datei.read_bytes()
    vorher = datei.read_bytes()
    assert ab.einlesen(ordner, ausser=(sb.SCHRAENKE,)).kennungen() == {s.kennung}
    assert datei.read_bytes() == vorher                               # schraenke.json bekommt keine Kennung
    neu = alt.kopie()
    neu.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    _ausfuehren(ordner, alt, neu)
    alt = sb.lesen(ordner)
    assert alt.schrank_text("Werkstatt", 2) == "Schrank 2 (Rollwagen)"
    neu = alt.kopie()
    neu.entfernen(s.kennung)
    letzte = _ausfuehren(ordner, alt, neu)
    assert not datei.exists() and list(ordner.glob("*.json")) == []   # mit der letzten Schublade weg
    letzte.zuruecknehmen()                                             # Rückgängig bringt die Bemerkung wieder
    assert sb.lesen(ordner).schrank_text("Werkstatt", 2) == "Schrank 2 (Rollwagen)"


def test_unveraenderte_dateien_bleiben_unberuehrt(tmp_path):
    ordner = tmp_path / "Schubladen"
    alt = sb.lesen(ordner)
    neu = alt.kopie()
    a = neu.anlegen(_schublade(nummer=1))
    neu.anlegen(_schublade(nummer=2))
    _ausfuehren(ordner, alt, neu)
    pfad = ordner / "Werkstatt-1-1.json"
    roh = json.loads(pfad.read_text(encoding="utf-8"))
    roh["unbekannt"] = {"x": 1}
    pfad.write_text(json.dumps(roh), encoding="utf-8")                # von außen, anders formatiert
    alt = sb.lesen(ordner)
    neu = alt.kopie()
    zweite = next(s for s in neu.schubladen if s.nummer == 2)
    zweite.bemerkung = "neu"
    neu.ersetzen(zweite)
    aenderung = _ausfuehren(ordner, alt, neu)
    assert list(aenderung.dateien) == [ordner / "Werkstatt-1-2.json"]
    alt = sb.lesen(ordner)
    neu = alt.kopie()
    erste = neu.finden(a.kennung)
    erste.bemerkung = "auch"
    neu.ersetzen(erste)
    _ausfuehren(ordner, alt, neu)
    assert json.loads(pfad.read_text(encoding="utf-8"))["unbekannt"] == {"x": 1}


def test_ort_umbenennen_und_schrank_umnummerieren(tmp_path):
    ordner = tmp_path / "Schubladen"
    alt = sb.lesen(ordner)
    neu = alt.kopie()
    for ort, schrank, nummer in (("Werkstatt", 1, 1), ("Werkstatt", 1, 2), ("Werkstatt", 2, 1), ("Keller", 1, 1)):
        neu.anlegen(_schublade(ort, schrank, nummer))
    neu.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    _ausfuehren(ordner, alt, neu)
    alt = sb.lesen(ordner)
    neu = alt.kopie()
    assert neu.ort_umbenennen("werkstatt", "Garage") == 3
    aenderung = _ausfuehren(ordner, alt, neu)
    assert len(aenderung.dateien) == 4                                 # drei Schubladen und schraenke.json
    b = sb.lesen(ordner)
    assert b.orte() == ["Garage", "Keller"] and b.schrank_text("Garage", 2) == "Schrank 2 (Rollwagen)"
    assert (ordner / "Werkstatt-1-1.json").is_file()                   # Dateiname bleibt
    aenderung.zuruecknehmen()
    assert sb.lesen(ordner).orte() == ["Keller", "Werkstatt"]
    # Kollision: Keller hat Schrank 1, Schublade 1 schon
    b = sb.lesen(ordner)
    with pytest.raises(ValueError, match="Keller › Schrank 1 › Schublade 1 gibt es schon"):
        b.kopie().ort_umbenennen("Werkstatt", "keller")
    with pytest.raises(ValueError, match="Werkstatt › Schrank 1 › Schublade 1 gibt es schon"):
        b.kopie().schrank_verschieben("Werkstatt", 2, "Werkstatt", 1)
    neu = b.kopie()
    neu.schrank_verschieben("Werkstatt", 2, "Werkstatt", 5)
    assert neu.schrank_text("Werkstatt", 5) == "Schrank 5 (Rollwagen)" and neu.schraenke("Werkstatt") == [1, 5]
    neu = b.kopie()
    neu.ort_umbenennen("Werkstatt", "WERKSTATT")                        # nur Groß und klein: keine Kollision
    assert neu.orte() == ["Keller", "WERKSTATT"]


def test_hoehenwarnung(tmp_path):
    hoch = em.Einsatz(name="Hoch", hoehe=6, groesse_automatisch=False).nach_json()
    flach = em.Einsatz(name="Flach", hoehe=3, groesse_automatisch=False).nach_json()
    h_hoch, h_flach = sb.einsatz_hoehe_mm(hoch, {}), sb.einsatz_hoehe_mm(flach, {})
    assert h_hoch == pytest.approx(6 * 7 + 4.4) and h_flach == pytest.approx(3 * 7 + 4.4)
    hoehen = {"hoch": h_hoch, "flach": h_flach}
    s = _schublade(einsaetze=[sb.Posten("hoch"), sb.Posten("flach"), sb.Posten("fehlt")])
    namen = {"hoch": "Hoch", "flach": "Flach"}
    assert sb.hoehenwarnungen(s, hoehen.get, namen.get) == []          # ohne nutzbare Höhe keine Warnung
    s.innenmass = sb.Innenmass(hoehe=40.0)
    assert sb.hoehenwarnungen(s, hoehen.get, namen.get) == \
        ["Einsatz „Hoch“ ist 46,4 mm hoch, nutzbar sind 40 mm."]


def test_fundorte_und_bezuege():
    b = sb.Bestand()
    b.anlegen(_schublade("Werkstatt", 2, 3, einsaetze=[sb.Posten("e1", 2)], werkzeuge=[sb.Posten("w1")]))
    b.anlegen(_schublade("Keller", 1, 1, einsaetze=[sb.Posten("e1")], werkzeuge=[sb.Posten("w1", 3)]))
    b.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    assert sb.fundort_zeilen(b, "einsatz", "e1") == ["Keller › Schrank 1 › Schublade 1",
                                                     "Werkstatt › Schrank 2 (Rollwagen) › Schublade 3 (2×)"]
    # lose Werkzeuge zählen nicht mehr (S87)
    assert sb.fundort_zeilen(b, "werkzeug", "w1") == []
    assert [n for _s, n in schubladen_mit_einsatz(b, "e1")] == [1, 2]


def test_alte_datei_mit_losen_werkzeugen_bleibt_unveraendert(tmp_path):
    """S87: lose Werkzeuge werden nicht gezeigt, aber beim Lesen und Schreiben nicht angetastet."""
    ordner = tmp_path / "Schubladen"
    ordner.mkdir()
    alt = {"format": 1, "kennung": "s1", "ort": "Keller", "schrank": 1, "nummer": 1, "bemerkung": "",
           "innenmass": None, "einsaetze": [{"kennung": "e1", "anzahl": 2}],
           "werkzeuge": [{"kennung": "w1", "anzahl": 3, "notiz": "x"}]}
    (ordner / "s1.json").write_text(json.dumps(alt, ensure_ascii=False, indent=2), encoding="utf-8")
    b = sb.lesen(ordner)
    s = b.finden("s1")
    assert [(p.kennung, p.anzahl) for p in s.werkzeuge] == [("w1", 3)]
    # eine Änderung an der Schublade schreibt die losen Werkzeuge unverändert zurück
    neu = b.kopie()
    neu.finden("s1").bemerkung = "Bohrer"
    _ausfuehren(ordner, b, neu)
    geschrieben = json.loads((ordner / "s1.json").read_text(encoding="utf-8"))
    assert geschrieben["werkzeuge"] == alt["werkzeuge"] and geschrieben["bemerkung"] == "Bohrer"
    # ohne Änderung bleibt die Datei Byte für Byte gleich
    vorher = (ordner / "s1.json").read_bytes()
    gleich = sb.lesen(ordner)
    assert sb.aenderung(ordner, gleich, gleich.kopie()).leer
    assert (ordner / "s1.json").read_bytes() == vorher
    assert sb.fundorte(gleich, "werkzeug", "w1") == []


def test_posten_setzen():
    liste = [sb.Posten("a", 1, {"position": 1})]
    sb.posten_setzen(liste, "a", 3)
    sb.posten_setzen(liste, "b", 1)
    assert [(p.kennung, p.anzahl, p.extra) for p in liste] == [("a", 3, {"position": 1}), ("b", 1, {})]
    sb.posten_setzen(liste, "a", 0)
    assert [p.kennung for p in liste] == ["b"]


def test_einlesen_mit_hinweisen(tmp_path):
    ordner = tmp_path / "Schubladen"
    ordner.mkdir()
    for name, nummer in (("a.json", 1), ("b.json", 1)):
        (ordner / name).write_text(json.dumps(_schublade(nummer=nummer, kennung=name[0]).nach_json()),
                                   encoding="utf-8")
    (ordner / "kaputt.json").write_text(json.dumps({"kennung": "k", "ort": "", "format": 1}), encoding="utf-8")
    b = sb.lesen(ordner)
    texte = " ".join(b.hinweise)
    assert len(b.schubladen) == 2 and "denselben Platz" in texte and "kaputt.json" in texte
