# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 31: Werkzeugbibliothek als Datenmodul (Lastenheft der Suite S10, S14, S16); Bildlage S39a (Block 43)."""

import json

import cv2
import numpy as np
import pytest

from werkzeugkontur.bibliothek import (
    BILD_PX_PRO_MM, Bildlage, bild_fuer_ueberlagerung, bildlage_zurueckrechnen, freistellen,
    DATEI_BILD, DATEI_KATEGORIEN, DATEI_LISTEN, DATEI_WERKZEUG, FORMAT, OHNE_KATEGORIE, STARTKATEGORIEN, Bibliothek,
    BibliotheksFehler, Eintrag, Herkunft, Katalogdaten, bild_lesen, freier_name, kontur_aus_json, kontur_nach_json,
    namensschluessel, ordnername,
)
from werkzeugkontur.geometrie import Kontur, Segment


def _kontur() -> Kontur:
    """Rechteck 100 × 20 mm mit einem Bogen an der rechten Schmalseite, krumme Zahlen für den Bitvergleich."""
    p = [(10.1234567, 20.7654321), (110.0000001, 20.7654321), (110.0000001, 40.7654321), (10.1234567, 40.7654321)]
    bulges = [0.0, 0.41421356237, 0.0, 0.0]
    return Kontur([Segment(p[i], p[(i + 1) % 4], bulges[i]) for i in range(4)])


def _eintrag(name="Kombizange 180", **kw) -> Eintrag:
    return Eintrag(name=name, aussen=_kontur(), **kw)


def test_kontur_json_bitgenau():
    k = _kontur()
    assert kontur_aus_json(json.loads(json.dumps(kontur_nach_json(k)))) == k
    with pytest.raises(ValueError):
        kontur_aus_json([[0, 0, 0], [1, 0, 0]])
    kreis = kontur_aus_json([[0, 0, 1.0], [10, 0, 1.0]])                    # zwei Halbkreise sind gültig
    assert len(kreis.segmente) == 2 and kreis.segmente[1].ende == (0.0, 0.0)


def test_neue_bibliothek_mit_startkategorien(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bib")
    assert bib.kategorien == STARTKATEGORIEN and bib.eintraege == {} and bib.fehler == []
    assert json.loads((tmp_path / "Bib" / DATEI_LISTEN).read_text(encoding="utf-8"))["kategorie"] == STARTKATEGORIEN
    assert not (tmp_path / "Bib" / DATEI_KATEGORIEN).exists()


def test_speichern_und_laden_ohne_verlust(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    e = _eintrag(kategorie="Zangen", innen=[_kontur()], hoehe_mm=19.5, hand=True, offset_enthalten_mm=0.5,
                 herkunft=Herkunft("C:/Fotos/Zange.jpg", "2026-11-16T10:00:00", "quadrat", {"toleranz_mm": 0.5}),
                 katalog=Katalogdaten("Knipex", "03 02 180", "Kombizange", "180 mm"))
    bild = np.full((40, 60, 3), 200, np.uint8)
    bib.speichern(e, bild)
    assert (e.ordner / DATEI_WERKZEUG).exists() and e.ordner.name == f"Kombizange 180-{e.kennung}"
    daten = json.loads((e.ordner / DATEI_WERKZEUG).read_text(encoding="utf-8"))
    assert daten["format"] == FORMAT and daten["laenge_mm"] > 99            # lesbar ohne Programm

    neu = Bibliothek.oeffnen(tmp_path)
    geladen = neu.eintrag(e.kennung)
    assert geladen == e                                                       # Kontur samt Bögen bitgenau
    assert geladen.masse == pytest.approx(e.masse)
    assert np.array_equal(bild_lesen(geladen.bildpfad), bild)


def test_umbenennen_verschiebt_ordner_und_loeschen(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    e = bib.speichern(_eintrag(), np.zeros((5, 5, 3), np.uint8))
    alt = e.ordner
    bib.umbenennen(e.kennung, "Seitenschneider")
    assert not alt.exists() and e.ordner.name.startswith("Seitenschneider-") and (e.ordner / DATEI_BILD).exists()
    with pytest.raises(BibliotheksFehler):
        bib.umbenennen(e.kennung, "  ")
    bib.loeschen(e.kennung)
    assert not e.ordner.exists() and bib.eintraege == {}
    assert Bibliothek.oeffnen(tmp_path).eintraege == {}
    with pytest.raises(BibliotheksFehler):
        bib.loeschen(e.kennung)


def test_kategorien_pflegen(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    with pytest.raises(BibliotheksFehler):
        bib.speichern(_eintrag(kategorie="Gibt es nicht"))
    bib.kategorie_anlegen("Ratschen")
    with pytest.raises(BibliotheksFehler):
        bib.kategorie_anlegen("Ratschen")
    with pytest.raises(BibliotheksFehler):
        bib.kategorie_anlegen(OHNE_KATEGORIE)
    a = bib.speichern(_eintrag("Ratsche 1/4", kategorie="Ratschen"))
    b = bib.speichern(_eintrag("Ratsche 3/8", kategorie="Ratschen"))
    bib.kategorie_umbenennen("Ratschen", "Knarren")                         # Einträge folgen
    assert {a.kategorie, b.kategorie} == {"Knarren"} and "Ratschen" not in bib.kategorien
    bib.kategorie_loeschen("Knarren")                                        # Einträge nach „Ohne Kategorie“
    neu = Bibliothek.oeffnen(tmp_path)
    assert "Knarren" not in neu.kategorien
    assert {e.kategorie for e in neu.eintraege.values()} == {OHNE_KATEGORIE}
    assert [e.name for e in neu.nach_kategorie(OHNE_KATEGORIE)] == ["Ratsche 1/4", "Ratsche 3/8"]


def test_kaputte_und_fremde_dateien_werden_gemeldet(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    gut = bib.speichern(_eintrag())
    (tmp_path / "kaputt").mkdir()
    (tmp_path / "kaputt" / DATEI_WERKZEUG).write_text("{ nicht json", encoding="utf-8")
    (tmp_path / "zukunft").mkdir()
    zukunft = gut.nach_json() | {"format": FORMAT + 1, "kennung": "abc"}
    (tmp_path / "zukunft" / DATEI_WERKZEUG).write_text(json.dumps(zukunft), encoding="utf-8")
    (tmp_path / "doppelt").mkdir()
    (tmp_path / "doppelt" / DATEI_WERKZEUG).write_text(json.dumps(gut.nach_json()), encoding="utf-8")
    (tmp_path / "ohne_json").mkdir()                                         # fremder Ordner: still übergangen
    neu = Bibliothek.oeffnen(tmp_path)
    assert list(neu.eintraege) == [gut.kennung]
    assert len(neu.fehler) == 3
    assert any("kaputt" in f for f in neu.fehler) and any("neuer" in f for f in neu.fehler)


def test_von_hand_eingetragene_kategorie_wird_uebernommen(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    e = bib.speichern(_eintrag(kategorie="Zangen"))
    daten = json.loads((e.ordner / DATEI_WERKZEUG).read_text(encoding="utf-8"))
    daten["kategorie"] = "Spezialzangen"
    (e.ordner / DATEI_WERKZEUG).write_text(json.dumps(daten), encoding="utf-8")
    assert "Spezialzangen" in Bibliothek.oeffnen(tmp_path).kategorien


@pytest.mark.parametrize("name", ['Zange 180 "Knipex"', "Schlüssel SW 13/17", "Bit: PH2 *lang*", "Punkt am Ende."])
def test_ordnername_ohne_verbotene_zeichen(tmp_path, name):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek mit Ümläuten")
    e = bib.speichern(_eintrag(name), np.zeros((3, 3, 3), np.uint8))
    assert e.ordner.exists() and not any(c in e.ordner.name for c in '<>:"/\\|?*')
    assert not e.ordner.name.split("-")[0].endswith(".")
    assert Bibliothek.oeffnen(tmp_path / "Bibliothek mit Ümläuten").eintrag(e.kennung).name == name


def test_loeschen_nur_in_der_bibliothek(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "bib")
    e = bib.speichern(_eintrag())
    fremd = tmp_path / "fremd"
    fremd.mkdir()
    e.ordner = fremd                                                          # manipuliert: zeigt nach außen
    with pytest.raises(BibliotheksFehler):
        bib.loeschen(e.kennung)
    assert fremd.exists()
    assert ordnername(e).endswith(e.kennung)


def test_gleiche_namen_finden_und_freien_namen_vergeben(tmp_path):
    assert namensschluessel("  Abisolier   ZANGE ") == namensschluessel("abisolier zange")
    assert namensschluessel("Abisolierzange") != namensschluessel("Abisolierzange 1")
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_eintrag("Abisolierzange", kennung="b0000002"))
    bib.speichern(_eintrag("abisolierzange", kennung="a0000001"))     # schon doppelt: der nach Kennung erste
    assert bib.mit_namen(" ABISOLIERZANGE").kennung == "a0000001"
    assert bib.mit_namen("Abisolierzange 1") is None
    assert freier_name("Abisolierzange", ["Abisolierzange"]) == "Abisolierzange (2)"
    assert freier_name("Abisolierzange", ["Abisolierzange", "abisolierzange  (2)"]) == "Abisolierzange (3)"


# Bild unter der Kontur (S39a, Block 43)

def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _alpha_bei(bild, lage, x_mm: float, y_mm: float) -> int:
    """Alpha des Pixels, das den Punkt (mm) enthält."""
    u = int((x_mm - lage.links_mm) * lage.px_pro_mm)
    v = int(bild.shape[0] - (y_mm - lage.unten_mm) * lage.px_pro_mm)
    return int(bild[v, u, 3])


def test_freistellen_rand_2_mm():
    lage = Bildlage(-10.0, -10.0, BILD_PX_PRO_MM)
    bild = np.full((int(40 * 5), int(60 * 5), 3), 120, np.uint8)            # 60 × 40 mm ab (−10, −10)
    frei = freistellen(bild, _rechteck(40, 20), lage)
    assert frei.shape == (200, 300, 4) and np.array_equal(frei[:, :, :3], bild)
    assert set(np.unique(frei[:, :, 3])) == {0, 255}
    assert _alpha_bei(frei, lage, 20, 10) == 255                              # innen
    assert _alpha_bei(frei, lage, 41.5, 10) == 255                            # 1,5 mm außerhalb: noch Rand
    assert _alpha_bei(frei, lage, 20, -1.5) == 255
    assert _alpha_bei(frei, lage, 43.0, 10) == 0                              # 3 mm außerhalb
    assert _alpha_bei(frei, lage, 20, 23.0) == 0
    assert _alpha_bei(frei, lage, 41.8, 21.8) == 0                            # Ecke: 2,5 mm diagonal
    assert frei[0, 0, 3] == 0 and frei[-1, -1, 3] == 0
    # vorhandene Transparenz bleibt (Fläche außerhalb des Fotos)
    vorher = cv2.cvtColor(bild, cv2.COLOR_BGR2BGRA)
    vorher[:, :75, 3] = 0                                                     # links 15 mm: bis x = 5 mm
    assert _alpha_bei(freistellen(vorher, _rechteck(40, 20), lage), lage, 2, 10) == 0


def test_bildlage_json_rundlauf_und_alte_json(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    lage = Bildlage(-2.2, -3.4, 5.0)
    e = bib.speichern(_eintrag(bildlage=lage), np.zeros((10, 10, 4), np.uint8))
    daten = json.loads((e.ordner / DATEI_WERKZEUG).read_text(encoding="utf-8"))
    assert daten["bild"] == {"links_mm": -2.2, "unten_mm": -3.4, "px_pro_mm": 5.0} and daten["format"] == FORMAT
    geladen = Bibliothek.oeffnen(tmp_path).eintrag(e.kennung)
    assert geladen.bildlage == lage and geladen == e
    assert bild_lesen(geladen.bildpfad).shape == (10, 10, 4)                  # Alphakanal bleibt beim Lesen
    del daten["bild"]                                                         # alter Eintrag ohne das Feld
    assert Eintrag.aus_json(daten).bildlage is None
    daten["bild"] = {"links_mm": "x"}                                         # unbrauchbar: wie alt
    assert Eintrag.aus_json(daten).bildlage is None
    m = lage.matrix(10)                                                       # Pixelkanten nach mm
    assert m @ [0, 10, 1] == pytest.approx([-2.2, -3.4]) and m @ [10, 0, 1] == pytest.approx([-0.2, -1.4])


def test_alter_eintrag_lage_zurueckgerechnet(tmp_path):
    """Alter Ausschnitt: Kontur plus Offset der Erkennung plus 5 mm, 10 px/mm ohne Verkleinerung."""
    bib = Bibliothek.oeffnen(tmp_path)
    e = Eintrag("Alt", _rechteck(40, 20), herkunft=Herkunft(einstellungen={"offset_mm": 1.0}), kennung="alt")
    alt = np.full(((20 + 12) * 10, (40 + 12) * 10, 3), 90, np.uint8)        # 520 × 320 px
    bib.speichern(e, alt)
    bytes_vorher = e.bildpfad.read_bytes()
    geladen = Bibliothek.oeffnen(tmp_path).eintrag("alt")
    u = bild_fuer_ueberlagerung(geladen)
    assert geladen.bildlage is None and u.hinweis == ""
    assert u.lage.px_pro_mm == pytest.approx(10.0)
    assert (u.lage.links_mm, u.lage.unten_mm) == pytest.approx((-6.0, -6.0))  # Ecken, nicht nur die Mitte
    mitte = u.lage.matrix(320) @ [260, 160, 1]
    assert mitte == pytest.approx([20.0, 10.0])
    assert _alpha_bei(u.bild, u.lage, 20, 10) == 255 and _alpha_bei(u.bild, u.lage, 44, 10) == 0
    assert geladen.bildpfad.read_bytes() == bytes_vorher                      # Datei bleibt unverändert
    # Hand-Kontur: der Offset steckt schon in der Kontur, nur 5 mm Rand
    hand = Eintrag("Hand", _rechteck(40, 20), hand=True, offset_enthalten_mm=1.0,
                   herkunft=Herkunft(einstellungen={"offset_mm": 1.0}))
    lage, beschnitten = bildlage_zurueckrechnen(hand, 500, 300)
    assert (lage.links_mm, lage.unten_mm, lage.px_pro_mm) == pytest.approx((-5.0, -5.0, 10.0)) and not beschnitten


def test_alter_eintrag_verkleinert_und_beschnitten():
    e = Eintrag("Lang", _rechteck(200, 30), herkunft=Herkunft(einstellungen={"offset_mm": 0.0}))
    # 210 × 40 mm bei 10 px/mm wären 2100 × 400 px, verkleinert auf 800 lange Seite
    lage, beschnitten = bildlage_zurueckrechnen(e, 800, round(400 * 800 / 2100))
    assert lage.px_pro_mm == pytest.approx(800 / 210, rel=0.01) and not beschnitten
    assert lage.links_mm == pytest.approx(-5.0, abs=0.2) and lage.unten_mm == pytest.approx(-5.0, abs=0.2)
    # am Fotorand beschnitten: unten fehlen 10 mm; der Maßstab kommt aus der vollen Seite
    lage, beschnitten = bildlage_zurueckrechnen(e, 800, round(300 * 800 / 2100))
    assert beschnitten and lage.px_pro_mm == pytest.approx(800 / 210, rel=0.01)


# Standard im Eintrag (S38, Block 46)

STANDARD = {"formen": [{"id": "f1", "art": "kreis", "x_mm": 30.0, "y_mm": 30.0, "breite_mm": 6.0, "laenge_mm": 6.0,
                        "drehung_grad": 0.0, "eckenradius_mm": 0.0, "seiten_gleich": False, "wirkung": "abziehend",
                        "tiefe_mm": 2.0}],
            "schnittlinien": [{"id": "l1", "punkte": [[60.0, 10.0], [60.0, 50.0]]}],
            "zonen": [{"id": "z1", "x_mm": 90.0, "y_mm": 30.0, "wirkung": "erhoehend", "tiefe_mm": 3.0}]}


def test_standard_json_rundlauf_mit_und_ohne(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bib")
    mit = bib.speichern(_eintrag("Ratsche", standard=json.loads(json.dumps(STANDARD))))
    ohne = bib.speichern(_eintrag("Zange"))
    daten = json.loads((mit.ordner / DATEI_WERKZEUG).read_text(encoding="utf-8"))
    assert daten["format"] == FORMAT == 1 and daten["standard"] == STANDARD
    assert json.loads((ohne.ordner / DATEI_WERKZEUG).read_text(encoding="utf-8"))["standard"] is None
    wieder = Bibliothek.oeffnen(bib.ordner)
    assert wieder.eintrag(mit.kennung) == mit and wieder.eintrag(mit.kennung).standard == STANDARD
    assert wieder.eintrag(mit.kennung).standard_anzahl == (1, 1, 1) and wieder.eintrag(mit.kennung).hat_standard
    assert wieder.eintrag(ohne.kennung).standard is None and not wieder.eintrag(ohne.kennung).hat_standard
    # nach_json gibt eine Kopie: Ändern am Ergebnis ändert den Eintrag nicht
    mit.nach_json()["standard"]["formen"].clear()
    assert mit.standard_anzahl == (1, 1, 1)


def test_alte_werkzeug_json_ohne_standard_und_kaputter_standard(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bib")
    e = bib.speichern(_eintrag())
    datei = e.ordner / DATEI_WERKZEUG
    daten = json.loads(datei.read_text(encoding="utf-8"))
    del daten["standard"]
    datei.write_text(json.dumps(daten), encoding="utf-8")
    assert Bibliothek.oeffnen(bib.ordner).eintrag(e.kennung).standard is None
    daten["standard"] = "Unsinn"                                 # kein Objekt: Eintrag lädt, ohne Standard
    datei.write_text(json.dumps(daten), encoding="utf-8")
    wieder = Bibliothek.oeffnen(bib.ordner)
    assert wieder.fehler == [] and wieder.eintrag(e.kennung).standard is None
    daten["standard"] = {"formen": "kaputt", "zonen": []}       # unbrauchbare Liste zählt nicht
    datei.write_text(json.dumps(daten), encoding="utf-8")
    assert not Bibliothek.oeffnen(bib.ordner).eintrag(e.kennung).hat_standard


def test_angleichen_verschiebt_kontur_innen_und_bild():
    from werkzeugkontur.bibliothek import angleichen, schwerpunkt_und_achse
    from werkzeugkontur.einsatzmodell import kontur_transformieren
    alt = _kontur()
    loch = Kontur([Segment((20, 25), (30, 25), 0), Segment((30, 25), (30, 30), 0), Segment((30, 30), (20, 25), 0)])
    neu = Eintrag("x", kontur_transformieren(alt, (0, 0), 0, False, (312.3, -151.7)),
                  innen=[kontur_transformieren(loch, (0, 0), 0, False, (312.3, -151.7))],
                  bildlage=Bildlage(300.0, -160.0, 5.0))
    (dx, dy), drehung = angleichen(alt, neu)
    assert (dx, dy) == pytest.approx((-312.4, 151.8)) and drehung == pytest.approx(0, abs=0.01)   # 0,2-mm-Raster
    assert schwerpunkt_und_achse(neu.aussen)[0] == pytest.approx(schwerpunkt_und_achse(alt)[0], abs=0.11)
    assert neu.innen[0].segmente[0].start == pytest.approx((20 + 312.3 - 312.4, 25 - 151.7 + 151.8))
    assert (neu.bildlage.links_mm, neu.bildlage.unten_mm) == pytest.approx((300 - 312.4, -160 + 151.8))
    assert neu.aussen.segmente[1].bulge == alt.segmente[1].bulge
    # gedreht: nicht korrigiert, aber erkannt; ein Kreis hat keine Achse
    gedreht = Eintrag("x", kontur_transformieren(alt, (60, 30), 30.0, False, (200, 100)))
    assert angleichen(alt, gedreht)[1] == pytest.approx(30, abs=0.5)
    kreis = Kontur([Segment((0, 0), (10, 0), 1.0), Segment((10, 0), (0, 0), 1.0)])
    assert angleichen(kreis, Eintrag("k", kontur_transformieren(kreis, (0, 0), 0, False, (5, 5))))[1] is None


# Listen (Block 76, S83)

def _mit_katalog(name, kennung, hersteller="Knipex", nummer="03 02 180", bez="Kombizange", groesse="180 mm", **kw):
    return _eintrag(name, kennung=kennung, katalog=Katalogdaten(hersteller, nummer, bez, groesse), **kw)


def test_listen_uebernahme_aus_kategorien_json(tmp_path):
    (tmp_path / DATEI_KATEGORIEN).write_text(json.dumps({"format": 1, "kategorien": ["Feilen", "Zangen"]}),
                                             encoding="utf-8")
    bib = Bibliothek.oeffnen(tmp_path)
    assert bib.kategorien == ["Feilen", "Zangen"]
    daten = json.loads((tmp_path / DATEI_LISTEN).read_text(encoding="utf-8"))
    assert daten["kategorie"] == ["Feilen", "Zangen"] and daten["hersteller"] == [] and daten["artikelnummer"] == {}
    assert daten["bezeichnung"] == [] and daten["tag"] == []
    alt = (tmp_path / DATEI_KATEGORIEN).read_text(encoding="utf-8")
    bib.kategorie_anlegen("Sägen")
    assert (tmp_path / DATEI_KATEGORIEN).read_text(encoding="utf-8") == alt      # bleibt liegen, wird nicht geschrieben
    assert Bibliothek.oeffnen(tmp_path).kategorien == ["Feilen", "Zangen", "Sägen"]   # listen.json gilt jetzt


def test_listen_json_gilt_vor_kategorien_json_und_kaputte_datei(tmp_path):
    (tmp_path / DATEI_KATEGORIEN).write_text(json.dumps({"kategorien": ["Alt"]}), encoding="utf-8")
    (tmp_path / DATEI_LISTEN).write_text(json.dumps({"kategorie": ["Neu"], "hersteller": [" Wera ", "wera", ""],
                                                    "artikelnummer": {"Wera": ["05", "05"]}}), encoding="utf-8")
    bib = Bibliothek.oeffnen(tmp_path)
    assert bib.kategorien == ["Neu"] and bib.listen["hersteller"] == ["Wera"] and bib.artikelnummern == {"Wera": ["05"]}
    (tmp_path / DATEI_LISTEN).write_text("{ kaputt", encoding="utf-8")
    bib = Bibliothek.oeffnen(tmp_path)
    assert bib.kategorien == STARTKATEGORIEN and any(DATEI_LISTEN in f for f in bib.fehler)


@pytest.mark.parametrize("liste", ["hersteller", "bezeichnung", "tag"])
def test_listenwert_anlegen_und_duplikat(tmp_path, liste):
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_mit_katalog("Zange", "z1", tags=["Lieblings"]))
    meldungen = []
    bib.beobachter = lambda k, art: meldungen.append(art)
    bib.listenwert_anlegen(liste, "  Neuer   Wert ")
    assert "Neuer Wert" in bib.listenwerte(liste) and meldungen
    assert "Neuer Wert" in json.loads((tmp_path / DATEI_LISTEN).read_text(encoding="utf-8"))[liste]
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_anlegen(liste, "neuer wert")                            # auch in anderer Schreibweise doppelt
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_anlegen(liste, "   ")
    vorhanden = {"hersteller": "knipex", "bezeichnung": "KOMBIZANGE", "tag": "lieblings"}[liste]
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_anlegen(liste, vorhanden)                                # abgeleiteter Wert zählt mit


def test_listenwert_artikelnummer_je_hersteller(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_mit_katalog("Zange", "z1"))
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_anlegen("artikelnummer", "99")                          # Hersteller fehlt
    bib.listenwert_anlegen("artikelnummer", "99", "Knipex")
    bib.listenwert_anlegen("artikelnummer", "77", "Wera")
    assert bib.listenwerte("artikelnummer", "knipex") == ["03 02 180", "99"]
    assert bib.listenwerte("artikelnummer", "Wera") == ["77"]
    assert bib.artikelnummern_gespeichert("Wera") == [("Wera", "77")]
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_anlegen("artikelnummer", "03 02 180", "Knipex")
    bib.listenwert_anlegen("artikelnummer", "03 02 180", "Wera")                 # bei anderem Hersteller erlaubt


def test_listenwert_umbenennen_zieht_in_allen_werkzeugen_nach(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_mit_katalog("Zange A", "a1", tags=["Lieblings", "alt"]))
    bib.speichern(_mit_katalog("Zange B", "b1", nummer="03 02 200", tags=["alt"]))
    bib.speichern(_mit_katalog("Hammer", "h1", hersteller="Picard", nummer="03 02 180", bez="Hammer", groesse=""))
    bib.listenwert_anlegen("artikelnummer", "999", "Knipex")
    assert bib.listenwert_zaehlen("hersteller", "knipex") == 2
    assert bib.listenwert_umbenennen("hersteller", "Knipex", "Knipex GmbH") == 2
    for k in ("a1", "b1"):
        assert bib.eintrag(k).katalog.hersteller == "Knipex GmbH"
    assert bib.eintrag("h1").katalog.hersteller == "Picard"
    assert "Knipex" not in bib.listenwerte("hersteller") and "Knipex GmbH" in bib.listenwerte("hersteller")
    assert bib.artikelnummern == {"Knipex GmbH": ["999"]}                          # Schlüssel folgt
    # Artikelnummer: nur Werkzeuge dieses Herstellers
    assert bib.listenwert_umbenennen("artikelnummer", "03 02 180", "03 02 181", "Knipex GmbH") == 1
    assert bib.eintrag("a1").katalog.artikelnummer == "03 02 181"
    assert bib.eintrag("h1").katalog.artikelnummer == "03 02 180"
    assert bib.listenwert_umbenennen("bezeichnung", "Kombizange", "Kombi") == 2
    assert bib.eintrag("b1").katalog.bezeichnung == "Kombi"
    assert bib.listenwert_umbenennen("tag", "alt", "veraltet") == 2
    assert bib.eintrag("a1").tags == ["Lieblings", "veraltet"] and bib.eintrag("b1").tags == ["veraltet"]
    neu = Bibliothek.oeffnen(tmp_path)                                             # auch auf der Platte
    assert neu.eintrag("b1").tags == ["veraltet"] and neu.eintrag("a1").katalog.hersteller == "Knipex GmbH"
    assert neu.artikelnummern == {"Knipex GmbH": ["999"]}
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_umbenennen("hersteller", "Picard", "knipex gmbh")              # Ziel gibt es schon
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_umbenennen("hersteller", "Gibt es nicht", "X")
    assert bib.listenwert_umbenennen("hersteller", "Picard", "PICARD") == 1          # nur die Schreibweise ändern
    assert bib.listenwert_umbenennen("kategorie", "Zangen", "Zangen und Scheren") == 0


def test_listenwert_tag_reserviert(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_mit_katalog("Zange", "z1", tags=["a"]))
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_umbenennen("tag", "nicht mehr verwenden", "x")
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_loeschen("tag", "nicht mehr verwenden")
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_anlegen("tag", "neu")
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_umbenennen("tag", "a", "Neu")


def test_listenwert_loeschen_leert_felder(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_mit_katalog("Zange A", "a1", tags=["Lieblings", "alt"]))
    bib.speichern(_mit_katalog("Zange B", "b1", nummer="2", tags=["alt"], kategorie="Zangen"))
    bib.speichern(_eintrag("Schlicht", kennung="s1", katalog=Katalogdaten("", "", "Nur Bezeichnung", ""),
                           kategorie="Bits"))
    bib.listenwert_anlegen("artikelnummer", "999", "Knipex")
    assert bib.listenwert_loeschen("artikelnummer", "03 02 180", "Knipex") == 1
    assert bib.eintrag("a1").katalog.artikelnummer == "" and bib.eintrag("a1").katalog.hersteller == "Knipex"
    assert bib.listenwert_loeschen("hersteller", "Knipex") == 2                    # Hersteller samt gespeicherten Nummern
    assert bib.eintrag("b1").katalog.hersteller == "" and bib.artikelnummern == {}
    assert bib.listenwert_loeschen("bezeichnung", "Nur Bezeichnung") == 1
    assert bib.eintrag("s1").katalog is None                                        # alle vier leer: nicht verknüpft
    assert bib.listenwert_loeschen("tag", "alt") == 2
    assert bib.eintrag("a1").tags == ["Lieblings"] and bib.eintrag("b1").tags == []
    assert bib.listenwert_loeschen("kategorie", "Zangen") == 1 and bib.eintrag("b1").kategorie == OHNE_KATEGORIE
    neu = Bibliothek.oeffnen(tmp_path)
    assert neu.eintrag("b1").katalog.hersteller == "" and neu.eintrag("s1").katalog is None
    with pytest.raises(BibliotheksFehler):
        bib.listenwert_loeschen("hersteller", "Knipex")                              # gibt es nicht mehr


def test_listen_sicherung_stellt_listen_und_werkzeuge_her(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_mit_katalog("Zange", "z1", tags=["alt"]))
    bib.listenwert_anlegen("hersteller", "Wera")
    vorher = bib.listen_sicherung(["z1"])
    bib.listenwert_loeschen("hersteller", "Knipex")
    bib.listenwert_loeschen("hersteller", "Wera")
    bib.listenwert_loeschen("tag", "alt")
    nachher = bib.listen_sicherung(["z1"])
    bib.listen_wiederherstellen(vorher)
    assert bib.eintrag("z1").katalog.hersteller == "Knipex" and bib.eintrag("z1").tags == ["alt"]
    assert bib.listen["hersteller"] == ["Wera"]
    bib.listen_wiederherstellen(nachher)
    assert bib.eintrag("z1").katalog.hersteller == "" and bib.listen["hersteller"] == []
    assert Bibliothek.oeffnen(tmp_path).eintrag("z1").tags == []


def test_listenaenderung_meldet_einmal(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(_mit_katalog("Zange A", "a1"))
    bib.speichern(_mit_katalog("Zange B", "b1", nummer="2"))
    meldungen = []
    bib.beobachter = lambda kennungen, art: meldungen.append((sorted(kennungen), art))
    bib.listenwert_umbenennen("hersteller", "Knipex", "Knipex GmbH")
    assert meldungen == [(["a1", "b1"], "katalog")]


def test_ohne_kategorie_fester_schluessel_und_anzeige(tmp_path, monkeypatch):
    """Block 123: „Ohne Kategorie“ steht in werkzeug.json leer, alte Dateien mit dem deutschen Text gelten weiter;
    nur die Anzeige folgt der Sprache, und auch der übersetzte Name ist keine eigene Kategorie."""
    from werkzeugkontur import sprache
    from werkzeugkontur.bibliothek import ist_ohne_kategorie, kategorie_anzeige, kategorie_aus_anzeige
    bib = Bibliothek.oeffnen(tmp_path)
    e = bib.speichern(_eintrag())
    datei = e.ordner / DATEI_WERKZEUG
    daten = json.loads(datei.read_text(encoding="utf-8"))
    assert daten["kategorie"] == ""
    daten["kategorie"] = "Ohne Kategorie"                                    # Datei aus einer älteren Version
    datei.write_text(json.dumps(daten), encoding="utf-8")
    assert Bibliothek.oeffnen(tmp_path).eintrag(e.kennung).kategorie == OHNE_KATEGORIE
    assert kategorie_anzeige(OHNE_KATEGORIE) == "Ohne Kategorie" and kategorie_anzeige("Zangen") == "Zangen"
    monkeypatch.setitem(sprache._tabellen, "en", {"bibliothek.ohne_kategorie": "No category"})
    sprache.setzen("en")
    try:
        assert kategorie_anzeige(OHNE_KATEGORIE) == "No category"
        assert ist_ohne_kategorie("no category") and ist_ohne_kategorie(OHNE_KATEGORIE) and ist_ohne_kategorie(" ")
        assert kategorie_aus_anzeige("No category") == OHNE_KATEGORIE and kategorie_aus_anzeige("Zangen") == "Zangen"
        neu = Bibliothek.oeffnen(tmp_path)
        assert neu.eintrag(e.kennung).kategorie == OHNE_KATEGORIE
        with pytest.raises(BibliotheksFehler):
            neu.kategorie_anlegen("No Category")
    finally:
        sprache.setzen("de")


def test_kategorie_wie_uebersetzte_ohne_kategorie_bleibt_in_der_datei(tmp_path, monkeypatch):
    """Review Block 123: Eine Kategorie, die so heißt wie die Übersetzung von „Ohne Kategorie“ (angelegt in einer
    anderen Sprache), verschwindet beim Lesen nicht aus listen.json; gesperrt ist der Name nur bei der Eingabe."""
    from werkzeugkontur import sprache
    bib = Bibliothek.oeffnen(tmp_path)
    bib.kategorie_anlegen("No category")                                    # auf Deutsch ein gewöhnlicher Name
    monkeypatch.setitem(sprache._tabellen, "en", {"bibliothek.ohne_kategorie": "No category"})
    sprache.setzen("en")
    try:
        neu = Bibliothek.oeffnen(tmp_path)
        assert "No category" in neu.kategorien
        neu.kategorie_anlegen("Probe K")                                      # speichert listen.json neu
        assert "No category" in Bibliothek.oeffnen(tmp_path).kategorien
        with pytest.raises(BibliotheksFehler):
            neu.kategorie_umbenennen("Probe K", "no category")
        with pytest.raises(BibliotheksFehler):
            neu.listenwert_anlegen("kategorie", "No Category")
    finally:
        sprache.setzen("de")
