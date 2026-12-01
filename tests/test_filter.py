# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 130: Filterlogik der Bibliothekslisten (Lastenheft der Suite S98), ohne Oberfläche."""

from datetime import datetime, timedelta
from pathlib import Path

from werkzeugkontur import ablage as ab
from werkzeugkontur import filter as fl
from werkzeugkontur import schubladen as sb
from werkzeugkontur import suche
from werkzeugkontur.bibliothek import (OHNE_KATEGORIE, TAG_NEU, TAG_NICHT_VERWENDEN, Eintrag, Herkunft,
                                       Katalogdaten)
from werkzeugkontur.geometrie import Kontur, Segment


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


ALT = Herkunft(datum=(datetime.now() - timedelta(days=3)).isoformat(timespec="seconds"))


def _werkzeug(kennung, name, kategorie="Schlüssel", masse=(100, 20), hoehe=10.0, tags=(), hersteller=None,
              herkunft=ALT) -> Eintrag:
    return Eintrag(name, _rechteck(*masse), kategorie, kennung=kennung, hoehe_mm=hoehe, tags=list(tags),
                   herkunft=herkunft, katalog=Katalogdaten(hersteller=hersteller) if hersteller else None)


EINTRAEGE = {e.kennung: e for e in (
    _werkzeug("r10", "Ringschlüssel 10 mm", masse=(150, 25.04), hersteller="Wera", tags=["Rollwagen"]),
    _werkzeug("r13", "Ringschlüssel 13 mm", masse=(180, 30), hersteller="Gedore", hoehe=None),
    _werkzeug("z", "Kombizange", "Zangen", masse=(180, 55), hersteller="wera", tags=[TAG_NICHT_VERWENDEN]),
    _werkzeug("bit", "Bit PH2", OHNE_KATEGORIE, masse=(25, 7), tags=["Bits", "Klein"],
              herkunft=Herkunft(datum=datetime.now().isoformat(timespec="seconds"))),
)}


def _einsatz(kennung, name, werkzeuge=(), breite=1, tiefe=1, hoehe=None, tags=(), faecher=False) -> ab.Datei:
    daten = {"kennung": kennung, "name": name, "breite": breite, "tiefe": tiefe, "hoehe": hoehe,
             "werkzeuge": [{"kennung": k} for k in werkzeuge]}
    if tags:
        daten["tags"] = list(tags)
    if faecher:
        daten["faecher"] = {"waende": []}
    return ab.Datei(kennung, name, Path(f"{name}.json"), daten)


EINSAETZE = [
    _einsatz("e1", "Ringschlüssel", ["r10", "r13"], 2, 3, 6, tags=["Elektro"]),
    _einsatz("e2", "Zangen", ["z"], 3, 2, None),
    _einsatz("e3", "Bits", [], 1, 1, 3, tags=["Holz", "elektro"], faecher=True),
]


def _bestand() -> sb.Bestand:
    b = sb.Bestand()
    b.anlegen(sb.Schublade("s1", "Werkstatt", 2, 3, einsaetze=[sb.Posten("e1")], tags=["Rollwagen"]))
    b.anlegen(sb.Schublade("s2", "Werkstatt", 1, 1, einsaetze=[sb.Posten("e2")]))
    b.anlegen(sb.Schublade("s3", "Keller", 1, 2, tags=["rollwagen", "Feucht"]))
    b.schrank_bemerkung_setzen("Werkstatt", 2, "Rollwagen")
    return b


def _werkzeuge(z: fl.Filterzustand, bezuege=None) -> list[str]:
    return [k for k, e in EINTRAEGE.items() if fl.passt(e, z, bezuege)]


def _einsaetze(z: fl.Filterzustand, bezuege=None) -> list[str]:
    return [d.kennung for d in EINSAETZE if fl.passt(d, z, bezuege)]


def test_leerer_filter_laesst_alles_durch():
    for art in (fl.WERKZEUG, fl.EINSATZ, fl.SCHUBLADE):
        z = fl.Filterzustand(art)
        assert z.anzahl_aktiv() == 0 and not z.aktiv and fl.anzahl_aktiv(z) == 0
    assert _werkzeuge(fl.Filterzustand()) == list(EINTRAEGE)
    assert _einsaetze(fl.Filterzustand(fl.EINSATZ)) == ["e1", "e2", "e3"]


def test_kategorie_und_hersteller():
    z = fl.Filterzustand(kategorie="Zangen")
    assert _werkzeuge(z) == ["z"]
    z.kategorie = OHNE_KATEGORIE
    assert _werkzeuge(z) == ["bit"]
    z = fl.Filterzustand(hersteller="WERA")                 # ohne Groß- und Kleinschreibung
    assert _werkzeuge(z) == ["r10", "z"]
    z.kategorie = "Schlüssel"
    assert _werkzeuge(z) == ["r10"] and z.anzahl_aktiv() == 2


def test_tags_oder_auch_neu():
    z = fl.Filterzustand(tags=["rollwagen", "Klein"])      # ein Treffer genügt
    assert _werkzeuge(z) == ["r10", "bit"] and z.anzahl_aktiv() == 1
    z.tags = [TAG_NEU]
    assert _werkzeuge(z) == ["bit"]


def test_nicht_verwenden_und_hoehe_fehlt():
    assert _werkzeuge(fl.Filterzustand(ohne_nicht_verwenden=True)) == ["r10", "r13", "bit"]
    assert _werkzeuge(fl.Filterzustand(hoehe_fehlt=True)) == ["r13"]


def test_laenge_und_breite_mit_grenzen():
    assert _werkzeuge(fl.Filterzustand(laenge=(180, None))) == ["r13", "z"]
    assert _werkzeuge(fl.Filterzustand(laenge=(None, 150))) == ["r10", "bit"]       # einschließlich
    assert _werkzeuge(fl.Filterzustand(breite=(25, 30))) == ["r10", "r13"]           # 25,04 zeigt 25,0
    assert _werkzeuge(fl.Filterzustand(breite=(30, 25))) == ["r10", "r13"]           # vertauscht: dazwischen
    z = fl.Filterzustand(laenge=(100, 200), breite=(None, 40))
    assert _werkzeuge(z) == ["r10", "r13"] and z.anzahl_aktiv() == 2


def test_im_bereich():
    assert fl.im_bereich(None, fl.OFFEN) and not fl.im_bereich(None, (1, None))
    assert fl.im_bereich(2, (2, 2), 0) and not fl.im_bereich(3, (2, 2), 0)
    assert fl.im_bereich(10.04, (None, 10.0)) and not fl.im_bereich(10.06, (None, 10.0))


def test_masse_gemerkt_je_kontur():
    e = _werkzeug("m", "Maß", masse=(40, 10))
    assert fl.masse(e) == e.masse
    e.aussen = _rechteck(60, 10)                               # neue Kontur: neu gemessen
    assert round(fl.masse(e)[0]) == 60


def test_unbenutzt_ueber_einmal_berechnete_bezuege():
    gerufen = []

    def einsaetze():
        gerufen.append(1)
        return ab.Verzeichnis(EINSAETZE, [])
    bezuege = fl.Bezuege(einsaetze=einsaetze)
    z = fl.Filterzustand(nur_unbenutzt=True)
    assert not gerufen
    assert _werkzeuge(z, bezuege) == ["bit"]
    assert _werkzeuge(z, bezuege) == ["bit"] and len(gerufen) == 1    # nur einmal gelesen
    assert _werkzeuge(fl.Filterzustand(), fl.Bezuege(einsaetze=lambda: 1 / 0)) == list(EINTRAEGE)   # nicht nötig

    b = fl.Bezuege(bestand=_bestand)
    assert _einsaetze(fl.Filterzustand(fl.EINSATZ, nur_unbenutzt=True), b) == ["e3"]


def test_einsatz_groesse_hoehe_faecher_tags():
    assert _einsaetze(fl.Filterzustand(fl.EINSATZ, groesse=(2, 3))) == ["e1", "e2"]     # beide Seiten im Bereich
    assert _einsaetze(fl.Filterzustand(fl.EINSATZ, groesse=(None, 2))) == ["e3"]
    assert _einsaetze(fl.Filterzustand(fl.EINSATZ, faecher=True)) == ["e3"]
    assert _einsaetze(fl.Filterzustand(fl.EINSATZ, faecher=False)) == ["e1", "e2"]
    assert _einsaetze(fl.Filterzustand(fl.EINSATZ, tags=["ELEKTRO"])) == ["e1", "e3"]
    # automatische Höhe kommt aus den Bezügen, gemerkt je Einsatz
    gerufen = []
    b = fl.Bezuege(hoehe=lambda d: gerufen.append(d.kennung) or 4)
    z = fl.Filterzustand(fl.EINSATZ, hoehe=(4, 6))
    assert _einsaetze(z, b) == ["e1", "e2"]
    assert _einsaetze(z, b) == ["e1", "e2"] and gerufen == ["e2"]
    z.groesse, z.faecher, z.tags = (1, 3), False, ["Elektro"]
    assert z.anzahl_aktiv() == 4 and _einsaetze(z, b) == ["e1"]


def test_schublade_tags_und_schrank():
    b = _bestand()
    z = fl.Filterzustand(fl.SCHUBLADE, tags=["Rollwagen"])
    assert [s.kennung for s in b.schubladen if fl.passt(s, z)] == ["s1", "s3"]
    z.schrank = fl.schrank_schluessel(" werkstatt ", 2)
    assert [s.kennung for s in b.schubladen if fl.passt(s, z)] == ["s1"] and z.anzahl_aktiv() == 2
    z.tags = []
    z.schrank = fl.schrank_schluessel("Keller", 1)
    assert [s.kennung for s in b.schubladen if fl.passt(s, z)] == ["s3"]
    werte = fl.schrank_werte(b)
    assert [w[1] for w in werte] == ["Keller › Schrank 1", "Werkstatt › Schrank 1", "Werkstatt › Schrank 2 (Rollwagen)"]
    assert werte[0][0] == ("keller", 1)


def test_kriterien_anderer_arten_zaehlen_nicht():
    z = fl.Filterzustand(fl.SCHUBLADE, kategorie="Zangen", nur_unbenutzt=True)
    assert z.anzahl_aktiv() == 0
    z = fl.Filterzustand(fl.EINSATZ, hoehe_fehlt=True, faecher=False)
    assert z.kriterien() == ["faecher"]


def test_zuruecksetzen_und_kopie():
    z = fl.Filterzustand(fl.WERKZEUG, kategorie="Zangen", tags=["a"], laenge=(1, 2), nur_unbenutzt=True)
    k = z.kopie()
    k.tags.append("b")
    assert z.tags == ["a"]
    z.zuruecksetzen()
    assert z == fl.Filterzustand(fl.WERKZEUG) and z.art == fl.WERKZEUG


def test_kombination_mit_suche():
    """Filter und Suche gelten zusammen (UND)."""
    z = fl.Filterzustand(hersteller="Wera")
    such = [k for k, e in EINTRAEGE.items()
            if fl.passt(e, z) and suche.treffer(suche.werkzeug_knoten(k, EINTRAEGE), "ring") is not None]
    assert such == ["r10"]


def test_hersteller_werte():
    assert fl.hersteller_werte(EINTRAEGE.values()) == ["Gedore", "Wera"]


# Gemerktes Lesen der Ordner und Bezüge am Bildschirm (Nacharbeit Block 130)

def test_gelesen_nur_nach_aenderung(tmp_path):
    import os
    ordner = tmp_path / "Einsätze"
    ordner.mkdir()
    (ordner / "a.json").write_text("{}", encoding="utf-8")
    gelesen = []

    def lesen():
        gelesen.append(1)
        return len(gelesen)
    assert fl.gelesen(ordner, lesen) == 1 and fl.gelesen(ordner, lesen) == 1      # unverändert: gemerkt
    datei = ordner / "a.json"
    datei.write_text('{"x": 1}', encoding="utf-8")                                 # geändert (Größe)
    assert fl.gelesen(ordner, lesen) == 2
    stand = datei.stat()
    os.utime(datei, ns=(stand.st_atime_ns, stand.st_mtime_ns + 10_000_000))      # nur die Zeit
    assert fl.gelesen(ordner, lesen) == 3
    (ordner / "b.json").write_text("{}", encoding="utf-8")                         # neu
    assert fl.gelesen(ordner, lesen) == 4
    (ordner / "b.json").unlink()                                                   # gelöscht
    assert fl.gelesen(ordner, lesen) == 5 and fl.gelesen(ordner, lesen) == 5
    assert fl._stand(tmp_path / "fehlt") == ()


def test_bezuege_aus_ablage_mit_offenem_einsatz(tmp_path):
    import json
    from werkzeugkontur import einsatzmodell as em
    ablage = ab.Ablage(tmp_path)
    ablage.einsaetze.mkdir(parents=True)

    def schreiben(kennung, werkzeuge):
        e = em.Einsatz(name=kennung, kennung=kennung, werkzeuge=[em.Platzierung(k) for k in werkzeuge])
        (ablage.einsaetze / f"{kennung}.json").write_text(json.dumps(e.nach_json()), encoding="utf-8")
    schreiben("e1", ["r10"])
    schreiben("e2", ["z"])
    assert fl.bezuege_aus_ablage(ablage).werkzeuge_benutzt == {"r10", "z"}
    schreiben("e3", ["bit"])                                                       # neue Datei: neu gelesen
    assert fl.bezuege_aus_ablage(ablage).werkzeuge_benutzt == {"r10", "z", "bit"}
    (ablage.einsaetze / "e3.json").unlink()
    assert fl.bezuege_aus_ablage(ablage).werkzeuge_benutzt == {"r10", "z"}
    offen = em.Einsatz(name="e2", kennung="e2", werkzeuge=[em.Platzierung("r13")])   # e2 offen, ohne Zange
    assert fl.bezuege_aus_ablage(ablage, offen=offen).werkzeuge_benutzt == {"r10", "r13"}
    assert fl.bezuege_aus_ablage(None).werkzeuge_benutzt == set()


def test_einsaetze_benutzt_mit_offener_schublade():
    b = _bestand()
    assert fl.einsaetze_benutzt(b) == {"e1", "e2"}
    offen = sb.Schublade("s2", "Werkstatt", 1, 1, einsaetze=[sb.Posten("e3")])     # s2 am Bildschirm geändert
    assert fl.einsaetze_benutzt(b, offen) == {"e1", "e3"}
    z = fl.Filterzustand(fl.EINSATZ, nur_unbenutzt=True)
    bez = fl.Bezuege(einsaetze_benutzt=lambda: fl.einsaetze_benutzt(b, offen))
    assert _einsaetze(z, bez) == ["e2"]
