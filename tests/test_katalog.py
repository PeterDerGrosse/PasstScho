# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests des Werkzeugkatalogs (S17, S17a, Abnahme B8)."""

import pytest

from werkzeugkontur.bibliothek import Katalogdaten
from werkzeugkontur.katalog import (Kataloge, KatalogEintrag, KatalogFehler, filtern, hersteller_liste,
                                    katalog_laden)

BEISPIEL = ("Hersteller;Artikelnummer;Bezeichnung;Größe;\n"
            "Knipex;03 02 180;Kombizange;180 mm;\n"
            "Wera;05006450001;Kraftform 334 Kreuzschlitz;PH2;\n")


def schreiben(tmp_path, text, kodierung="utf-8", name="katalog.csv"):
    pfad = tmp_path / name
    pfad.write_bytes(text.encode(kodierung))
    return pfad


def test_beispiel_mit_semikolon_am_zeilenende(tmp_path):
    k = katalog_laden(schreiben(tmp_path, BEISPIEL))
    assert k.name == "katalog"
    assert k.meldungen == []
    assert k.eintraege == [KatalogEintrag("Knipex", "03 02 180", "Kombizange", "180 mm"),
                           KatalogEintrag("Wera", "05006450001", "Kraftform 334 Kreuzschlitz", "PH2")]


def test_utf8_mit_bom_und_umlauten(tmp_path):
    text = "Hersteller;Artikelnummer;Bezeichnung;Größe\nWera;1;Schlüssel;10 mm\n"
    k = katalog_laden(schreiben(tmp_path, text, "utf-8-sig"))
    assert k.eintraege[0].bezeichnung == "Schlüssel"
    assert k.eintraege[0].groesse == "10 mm"


def test_cp1252_mit_umlauten_und_eszett(tmp_path):
    text = "Hersteller;Artikelnummer;Bezeichnung;Größe\nGedore;2;Maulschlüssel groß;Straße\n"
    k = katalog_laden(schreiben(tmp_path, text, "cp1252"))
    assert k.eintraege[0].bezeichnung == "Maulschlüssel groß"
    assert k.eintraege[0].groesse == "Straße"


def test_spalten_anders_sortiert_mit_zusatzspalte_und_groesse_ohne_umlaut(tmp_path):
    text = " bezeichnung ;Preis;ARTIKELNUMMER;Groesse;hersteller\nZange;9,99;A1;180 mm;Knipex\n"
    k = katalog_laden(schreiben(tmp_path, text))
    assert k.eintraege == [KatalogEintrag("Knipex", "A1", "Zange", "180 mm")]


def test_groesse_ist_optional(tmp_path):
    k = katalog_laden(schreiben(tmp_path, "Hersteller;Artikelnummer;Bezeichnung\nKnipex;A1;Zange\n"))
    assert k.eintraege[0].groesse == ""


def test_pflichtspalte_fehlt(tmp_path):
    with pytest.raises(KatalogFehler, match="Artikelnummer"):
        katalog_laden(schreiben(tmp_path, "Hersteller;Bezeichnung;Größe\nKnipex;Zange;1\n"))


def test_leere_datei(tmp_path):
    with pytest.raises(KatalogFehler):
        katalog_laden(schreiben(tmp_path, "\n\n"))


def test_zeile_ohne_artikelnummer_mit_zeilennummer_auch_nach_leerzeile(tmp_path):
    text = ("Hersteller;Artikelnummer;Bezeichnung;Größe;\n"   # 1
            "Knipex;A1;Zange;1;\n"                            # 2
            "\n"                                              # 3
            "Knipex;;Zange;2;\n"                              # 4
            "Wera;B2;Bit;3;\n")                               # 5
    k = katalog_laden(schreiben(tmp_path, text))
    assert k.meldungen == ["Zeile 4: Artikelnummer fehlt"]
    assert [e.artikelnummer for e in k.eintraege] == ["A1", "B2"]


def test_doppelter_eintrag_erster_gilt(tmp_path):
    text = ("Hersteller;Artikelnummer;Bezeichnung;Größe\n"
            "Knipex;A1;Erste;1\n"
            "Wera;A1;Andere;1\n"
            " KNIPEX ; a1 ;Zweite;2\n")
    k = katalog_laden(schreiben(tmp_path, text))
    assert len(k.eintraege) == 2
    assert k.eintraege[0].bezeichnung == "Erste"
    assert len(k.meldungen) == 1 and k.meldungen[0].startswith("Zeile 4:")


def test_feld_mit_semikolon_in_anfuehrungszeichen(tmp_path):
    text = 'Hersteller;Artikelnummer;Bezeichnung;Größe\nKnipex;A1;"Zange; lang";"180 mm"\n'
    k = katalog_laden(schreiben(tmp_path, text))
    assert k.eintraege[0].bezeichnung == "Zange; lang"
    assert k.eintraege[0].groesse == "180 mm"


@pytest.fixture
def eintraege(tmp_path):
    text = ("Hersteller;Artikelnummer;Bezeichnung;Größe\n"
            "Knipex;03 02 180;Kombizange;180 mm\n"
            "Knipex;03 02 200;Kombizange;200 mm\n"
            "Wera;334;Kraftform Kreuzschlitz;PH2\n"
            "knipex;X1;Seitenschneider;160 mm\n")
    return katalog_laden(schreiben(tmp_path, text)).eintraege


def test_hersteller_liste(eintraege):
    assert hersteller_liste(eintraege) == ["Knipex", "Wera"]


def test_filter_nach_hersteller(eintraege):
    assert [e.artikelnummer for e in filtern(eintraege, hersteller="KNIPEX")] == ["03 02 180", "03 02 200", "X1"]
    assert len(filtern(eintraege)) == 4


def test_filter_freitext_zwei_woerter(eintraege):
    assert [e.artikelnummer for e in filtern(eintraege, text="kombi 200")] == ["03 02 200"]
    assert [e.artikelnummer for e in filtern(eintraege, "Wera", "ph2")] == ["334"]
    assert filtern(eintraege, text="kombi 999") == []


def test_katalogdaten(eintraege):
    d = eintraege[0].katalogdaten()
    assert isinstance(d, Katalogdaten)
    assert (d.hersteller, d.artikelnummer, d.bezeichnung, d.groesse) == ("Knipex", "03 02 180", "Kombizange",
                                                                         "180 mm")


def test_kataloge_laden_ersetzen_entfernen(tmp_path):
    a = schreiben(tmp_path, BEISPIEL, name="a.csv")
    b = schreiben(tmp_path, "Hersteller;Artikelnummer;Bezeichnung\nBosch;1;Bohrer\n", name="b.csv")
    kataloge = Kataloge()
    kataloge.laden(a)
    kataloge.laden(b)
    assert kataloge.pfade == [a, b]
    assert len(kataloge.alle_eintraege) == 3
    assert kataloge.alle_eintraege[2][0].name == "b"

    schreiben(tmp_path, "Hersteller;Artikelnummer;Bezeichnung\nHilti;9;Meißel\n", name="a.csv")
    kataloge.laden(a)
    assert kataloge.pfade == [a, b]
    assert [e.hersteller for _, e in kataloge.alle_eintraege] == ["Hilti", "Bosch"]

    kataloge.entfernen(a)
    assert kataloge.pfade == [b]
    kataloge.entfernen(a)                         # unbekannt: kein Fehler
    assert len(kataloge.alle_eintraege) == 1
