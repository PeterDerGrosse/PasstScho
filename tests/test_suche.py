# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 54: Suche durch alle Ebenen und Verwendet in (Lastenheft der Suite S49, B10), ohne Oberfläche."""

from pathlib import Path

from werkzeugkontur import ablage as ab
from werkzeugkontur import schubladen as sb
from werkzeugkontur import suche
from werkzeugkontur.bezuege import Fundzeile, verwendung
from werkzeugkontur.bibliothek import Eintrag, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _werkzeug(kennung, name, kategorie="Schlüssel", **katalog) -> Eintrag:
    return Eintrag(name, _rechteck(100, 20), kategorie, kennung=kennung,
                   katalog=Katalogdaten(**katalog) if katalog else None)


EINTRAEGE = {e.kennung: e for e in (
    _werkzeug("r10", "Ringschlüssel 10 mm", hersteller="Wera", artikelnummer="05 020 1",
              bezeichnung="Joker Ringschlüssel", groesse="10 mm"),
    _werkzeug("r13", "Ringschlüssel 13 mm", hersteller="Gedore", artikelnummer="2 13",
              bezeichnung="Ringschlüssel", groesse="13 mm"),
    _werkzeug("z", "Kombizange", "Zangen", hersteller="Knipex", artikelnummer="03 02 180"),
    _werkzeug("bit", "Bit PH2", "Bits"),
)}


def _einsatz(kennung, name, werkzeuge, bemerkung="") -> ab.Datei:
    daten = {"kennung": kennung, "name": name, "bemerkung": bemerkung,
             "werkzeuge": [{"kennung": k} for k in werkzeuge]}
    return ab.Datei(kennung, name, Path(f"{name}.json"), daten)


EINSAETZE = ab.Verzeichnis([
    _einsatz("e1", "Ringschlüssel 8–13", ["r10", "r13", "r10"], "für den Rollwagen oben"),
    _einsatz("e2", "Zangen", ["z"]),
    _einsatz("e3", "Bits", ["bit"]),
], [])


def _bestand() -> sb.Bestand:
    b = sb.Bestand()
    b.anlegen(sb.Schublade("s1", "Werkstatt", 2, 3, einsaetze=[sb.Posten("e1")]))
    b.anlegen(sb.Schublade("s2", "Werkstatt", 1, 1, bemerkung="Zangen und Bits", einsaetze=[sb.Posten("e2")],
                           werkzeuge=[sb.Posten("bit", 2)]))
    b.anlegen(sb.Schublade("s3", "Keller", 1, 12, werkzeuge=[sb.Posten("r10")]))
    b.anlegen(sb.Schublade("s4", "Keller", 1, 2, einsaetze=[sb.Posten("weg")]))
    b.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    return b


def test_woerter():
    assert suche.woerter("  Wera  wera 10 ") == ["wera", "10"]
    assert suche.woerter("") == []


def test_werkzeuge_alle_felder_und_und():
    assert set(suche.werkzeuge(EINTRAEGE, "")) == set(EINTRAEGE)          # leere Suche: alles, ohne Grund
    assert suche.werkzeuge(EINTRAEGE, "WERA") == {"r10": ""}                 # Hersteller, ohne Groß/klein
    assert suche.werkzeuge(EINTRAEGE, "03 02 180") == {"z": ""}              # Artikelnummer in Wörtern
    assert suche.werkzeuge(EINTRAEGE, "joker") == {"r10": ""}                # Bezeichnung
    assert set(suche.werkzeuge(EINTRAEGE, "13 mm")) == {"r13"}              # Größe und Name
    assert set(suche.werkzeuge(EINTRAEGE, "zangen")) == {"z"}               # Kategorie
    assert suche.werkzeuge(EINTRAEGE, "wera gedore") == {}                   # UND, nicht ODER
    assert suche.werkzeuge(EINTRAEGE, "ph2 bits") == {"bit": ""}            # ohne Katalog


def test_einsaetze_ueber_ihre_werkzeuge():
    t = suche.einsaetze(EINSAETZE.dateien, EINTRAEGE, "rollwagen")          # Bemerkung: direkt
    assert t == {"e1": ""}
    t = suche.einsaetze(EINSAETZE.dateien, EINTRAEGE, "wera")
    assert t == {"e1": "enthält: Ringschlüssel 10 mm (Wera)"}
    t = suche.einsaetze(EINSAETZE.dateien, EINTRAEGE, "ringschlüssel")      # Name des Einsatzes trägt
    assert t == {"e1": ""}
    t = suche.einsaetze(EINSAETZE.dateien, EINTRAEGE, "ringschlüssel knipex")
    assert t == {}
    # UND über die Ebenen: ein Wort auf dem Einsatz, eins auf einem Werkzeug
    t = suche.einsaetze(EINSAETZE.dateien, EINTRAEGE, "rollwagen gedore")
    assert t == {"e1": "enthält: Ringschlüssel 13 mm (Gedore)"}
    # zwei Werkzeuge tragen je ein Wort
    t = suche.einsaetze(EINSAETZE.dateien, EINTRAEGE, "wera gedore")
    assert t == {"e1": "enthält: Ringschlüssel 10 mm (Wera), Ringschlüssel 13 mm (Gedore)"}
    # Hersteller steckt schon im Namen: nicht doppelt
    zange = {"z": _werkzeug("z", "Knipex Zange", hersteller="Knipex")}
    assert suche.einsaetze(EINSAETZE.dateien, zange, "knipex") == {"e2": "enthält: Knipex Zange"}


def test_schubladen_ueber_alle_ebenen():
    b = _bestand()
    # UND über die Ebenen: Rollwagen ist die Bemerkung von Schrank 2, Wera trägt ein Werkzeug im Einsatz.
    # s3 enthält das Werkzeug nur lose (alte Datei); das zählt seit S87 nicht mehr.
    s = suche.schubladen(b, EINSAETZE, EINTRAEGE, "Wera Rollwagen")
    assert s == {"s1": "Einsatz „Ringschlüssel 8–13“ enthält: Ringschlüssel 10 mm (Wera)"}
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "wera") == {
        "s1": "Einsatz „Ringschlüssel 8–13“ enthält: Ringschlüssel 10 mm (Wera)"}
    # eigene Felder: Ort, Schrank, Nummer, Bemerkungen
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "keller") == {"s3": "", "s4": ""}
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "schublade 12") == {"s3": ""}
    # Jedes Wort zählt für sich: die „2“ steckt in s2 in der Artikelnummer der Zange
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "werkstatt schrank 2") == {
        "s1": "", "s2": "Einsatz „Zangen“ enthält: Kombizange (Knipex)"}
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "zangen") == {"s2": ""}               # Bemerkung trägt
    # ein loses Werkzeug aus einer alten Datei wird nicht gefunden
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "ph2") == {}
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "knipex") == {
        "s2": "Einsatz „Zangen“ enthält: Kombizange (Knipex)"}
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "ringschlüssel 8–13") == {"s1": "enthält: Einsatz „Ringschlüssel 8–13“"}
    # fehlender Einsatz ist über seine Kennung zu finden
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "weg") == {"s4": "enthält: Einsatz weg (fehlt)"}
    assert suche.schubladen(b, EINSAETZE, EINTRAEGE, "gibt es nicht") == {}


def test_grund_mit_vielen_treffern_gekuerzt():
    viele = {f"w{i}": _werkzeug(f"w{i}", f"Schlüssel {i}", hersteller="Wera") for i in range(5)}
    d = _einsatz("e", "Kiste", list(viele))
    assert suche.einsaetze([d], viele, "wera") == {
        "e": "enthält: Schlüssel 0 (Wera), Schlüssel 1 (Wera), Schlüssel 2 (Wera) und 2 weitere"}


def test_b10_artikelnummer_in_zwei_schubladen_und_verwendet_in():
    """B10: ein Werkzeug über einen Einsatz in einer Schublade (lose in einer anderen zählt nicht), dazu ein Einsatz ohne
    Schublade."""
    verz = ab.Verzeichnis([_einsatz("e1", "Ringschlüssel 8–13", ["r10", "r13", "r10"]),
                           _einsatz("e9", "Reserve", ["r10"])], [])
    b = sb.Bestand()
    b.anlegen(sb.Schublade("a", "Werkstatt", 2, 3, einsaetze=[sb.Posten("e1", 2)]))
    b.anlegen(sb.Schublade("b", "Keller", 1, 1, werkzeuge=[sb.Posten("r10")]))
    b.anlegen(sb.Schublade("c", "Keller", 1, 2, werkzeuge=[sb.Posten("z")]))
    b.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    assert suche.schubladen(b, verz, EINTRAEGE, "05 020 1") == {
        "a": "Einsatz „Ringschlüssel 8–13“ enthält: Ringschlüssel 10 mm (Wera)",
    }
    assert verwendung(verz, b, "r10") == [
        Fundzeile("Werkstatt › Schrank 2 (Rollwagen) › Schublade 3 › Einsatz „Ringschlüssel 8–13“ (4×)",
                  einsatz="e1", schublade="a"),
        Fundzeile("Einsatz „Reserve“", einsatz="e9"),
    ]
    assert verwendung(verz, b, "bit") == []
    # Einsatz in zwei Schubladen: zwei Zeilen
    b.anlegen(sb.Schublade("d", "Keller", 1, 3, einsaetze=[sb.Posten("e9")]))
    assert [z.text for z in verwendung(verz, b, "r10")][1:] == ["Keller › Schrank 1 › Schublade 3 › Einsatz „Reserve“"]


def test_fundorte_mit_sprungziel():
    b = _bestand()
    assert sb.fundorte(b, "werkzeug", "bit") == []                  # lose Werkzeuge zählen nicht mehr (S87)
    assert sb.fundort_zeilen(b, "einsatz", "e1") == ["Werkstatt › Schrank 2 (Rollwagen) › Schublade 3"]


def test_und_weitere_einzahl_ohne_nomen():
    """Fable-Prüfung Block 123: Bei einem weiteren Treffer bleibt der Text wie vor Block 123 („und 1 weitere“)."""
    from werkzeugkontur.sprache import tx
    assert tx("allgemein.suche.und_weitere", n=1) == "und 1 weitere"
    assert tx("allgemein.suche.namen_und_weitere", namen="a, b, c", n=1) == "a, b, c und 1 weitere"
