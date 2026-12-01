# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 49: Katalog als abgeleitete Liste und Speichern als CSV (Lastenheft der Suite S17, S18, S19)."""

from werkzeugkontur.bibliothek import Eintrag, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.katalog import KatalogEintrag, Kataloge, katalog_laden
from werkzeugkontur.katalogliste import Katalogliste, eigene_katalogzeilen, katalog_schreiben

CSV = ("Hersteller;Artikelnummer;Bezeichnung;Größe\n"
       "Knipex;03 02 180;Kombizange;180 mm\n"
       "Knipex;87 01 250;Cobra;250 mm\n"
       "Wera;05006450001;Kraftform 334;PH2\n")


def _rechteck():
    p = [(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (0.0, 5.0)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _werkzeug(kennung, katalog):
    return Eintrag(kennung, _rechteck(), kennung=kennung, katalog=katalog)


def _liste(tmp_path, *werkzeuge):
    pfad = tmp_path / "Hersteller.csv"
    pfad.write_text(CSV, encoding="utf-8")
    kataloge = Kataloge()
    kataloge.laden(pfad)
    return Katalogliste.ableiten(werkzeuge, kataloge)


def test_ableiten_hersteller_und_nummern(tmp_path):
    liste = _liste(tmp_path,
                   _werkzeug("b", Katalogdaten("knipex", "03 02 250", "Kombizange", "250 mm")),
                   _werkzeug("a", Katalogdaten("Gedore", "", "", "")),            # nur Hersteller
                   _werkzeug("c", None))
    assert liste.hersteller() == ["Gedore", "knipex", "Wera"]   # erste Schreibweise (eigene zuerst) gilt
    assert [e.artikelnummer for e in liste.artikelnummern("KNIPEX ")] == ["03 02 180", "03 02 250", "87 01 250"]
    assert [e.artikelnummer for e in liste.artikelnummern("Gedore")] == []
    assert len(liste.artikelnummern()) == 4 and liste.artikelnummern("Wera")[0].hersteller == "Wera"
    assert liste.bezeichnungen() == ["Cobra", "Kombizange", "Kraftform 334"]
    assert liste.groessen() == ["180 mm", "250 mm", "PH2"]
    assert Katalogliste.ableiten().hersteller() == []


def test_finden_eigene_daten_zuerst_leere_felder_aus_csv(tmp_path):
    liste = _liste(tmp_path,
                   _werkzeug("z2", Katalogdaten("Knipex", "03 02 180", "Kombizange alt", "")),
                   _werkzeug("z1", Katalogdaten(" KNIPEX", "03 02 180 ", "", "")),
                   _werkzeug("z3", Katalogdaten("Wera", "05006450001", "Mein Kreuzschlitz", "PH 2")))
    # z1 (Kennung zuerst) hat keine Bezeichnung: die von z2 gilt, die Größe kommt aus der CSV
    assert liste.finden("knipex", " 03 02 180") == KatalogEintrag("KNIPEX", "03 02 180", "Kombizange alt", "180 mm")
    assert liste.finden("Wera", "05006450001") == KatalogEintrag("Wera", "05006450001", "Mein Kreuzschlitz", "PH 2")
    assert liste.finden("Knipex", "87 01 250").bezeichnung == "Cobra"
    assert liste.finden("Knipex", "99") is None and liste.finden("", "03 02 180") is None
    liste.finden("Knipex", "87 01 250").bezeichnung = "geändert"         # Kopie, die Liste bleibt
    assert liste.finden("Knipex", "87 01 250").bezeichnung == "Cobra"


def test_csv_rundlauf(tmp_path):
    werkzeuge = [
        _werkzeug("w1", Katalogdaten("Knipex", "03 02 180", "Kombizange; isoliert", "180 mm")),
        _werkzeug("w2", Katalogdaten("knipex", "03 02 180", "", "")),                  # gleicher Schlüssel
        _werkzeug("w3", Katalogdaten("Gedore", "7 10", 'Maulschlüssel "Ring"', "10 × 13")),
        _werkzeug("w4", Katalogdaten("Wera", "", "Schraubendreher", "PH2")),          # ohne Artikelnummer
        _werkzeug("w5", Katalogdaten("Hazet", "123", "", "")),                        # ohne Bezeichnung
        _werkzeug("w6", None),
    ]
    zeilen, fehlend = eigene_katalogzeilen(werkzeuge)
    assert fehlend == 2
    assert zeilen == [KatalogEintrag("Gedore", "7 10", 'Maulschlüssel "Ring"', "10 × 13"),
                      KatalogEintrag("Knipex", "03 02 180", "Kombizange; isoliert", "180 mm")]
    pfad = katalog_schreiben(tmp_path / "Eigene.csv", zeilen)
    roh = pfad.read_bytes()
    assert roh.startswith(b"\xef\xbb\xbfHersteller;Artikelnummer;Bezeichnung;Gr\xc3\xb6\xc3\x9fe\r\n")
    katalog = katalog_laden(pfad)
    assert katalog.meldungen == []
    assert katalog.eintraege == zeilen
    zeilen_leer, _ = eigene_katalogzeilen([])
    assert katalog_laden(katalog_schreiben(tmp_path / "Leer.csv", zeilen_leer)).eintraege == []


# Listen aus Bibliothek und Herstellerlisten (Block 76, S83)

def test_listenwerte_vereinen_gespeicherte_werkzeug_und_csv_werte(tmp_path):
    from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Katalogdaten
    from werkzeugkontur.geometrie import Kontur, Segment
    from werkzeugkontur.katalog import Kataloge
    from werkzeugkontur.katalogliste import artikelnummern_mit_gespeicherten, listenwerte
    p = [(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (0.0, 5.0)]
    kontur = Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])
    csv_datei = tmp_path / "Hersteller.csv"
    csv_datei.write_text("Hersteller;Artikelnummer;Bezeichnung;Größe\nWera;05004;Schraubendreher;PH2\n",
                         encoding="utf-8-sig")
    kataloge = Kataloge()
    kataloge.laden(csv_datei)
    bib = Bibliothek.oeffnen(tmp_path / "Bib")
    bib.speichern(Eintrag("Zange", kontur, "Zangen", kennung="z1", tags=["alt"],
                          katalog=Katalogdaten("Knipex", "03 02 180", "Kombizange", "180 mm")))
    bib.listenwert_anlegen("hersteller", "Gedore")
    bib.listenwert_anlegen("artikelnummer", "777", "Gedore")
    bib.listenwert_anlegen("tag", "gespeichert")
    assert listenwerte(bib, "hersteller", kataloge=kataloge) == ["Gedore", "Knipex", "Wera"]
    assert listenwerte(bib, "bezeichnung", kataloge=kataloge) == ["Kombizange", "Schraubendreher"]
    assert listenwerte(bib, "artikelnummer", "Wera", kataloge) == ["05004"]
    assert listenwerte(bib, "artikelnummer", "Gedore", kataloge) == ["777"]
    assert listenwerte(bib, "artikelnummer", "", kataloge) == ["03 02 180", "05004", "777"]
    assert listenwerte(bib, "tag", kataloge=kataloge) == ["alt", "gespeichert", "nicht mehr verwenden"]
    assert listenwerte(bib, "kategorie") == bib.kategorien
    kl = Katalogliste.ableiten(bib.eintraege.values(), kataloge)
    zeilen = artikelnummern_mit_gespeicherten(bib, kl, "Gedore")             # gespeicherte Nummer ohne Katalogzeile
    assert [(z.hersteller, z.artikelnummer, z.bezeichnung) for z in zeilen] == [("Gedore", "777", "")]
    assert "Wera" not in bib.listenwerte("hersteller")                       # nur in der CSV: nicht „eigen“
