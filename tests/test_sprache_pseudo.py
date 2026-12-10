# SPDX-License-Identifier: GPL-3.0-or-later
"""Texte in einer Pseudosprache (Review Block 123, Spur B): Englisch mit jedem deutschen Text in ⟦ ⟧ (Fixture
`pseudosprache` in conftest). Prüft Stellen, an denen Texte außerhalb der Oberfläche landen: Teilnamen in der 3MF,
die Sprache der Rechenprozesse und die Suche nach „Ohne Kategorie“."""

import re
import zipfile

import manifold3d as m

from werkzeugkontur import drucker as dr
from werkzeugkontur import netzdatei as nd
from werkzeugkontur import sprache
from werkzeugkontur import suche
from werkzeugkontur.bibliothek import OHNE_KATEGORIE, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def test_pseudosprache_wirkt_und_endet(pseudosprache):
    assert sprache.aktiv() == "en"
    assert sprache.tx("befunde.trenner") == "⟦, ⟧"


def test_teilnamen_der_3mf_in_der_sprache(pseudosprache, tmp_path):
    """Grundkörper und Farbe stehen in der Sprache in der 3MF (im Slicer sichtbar), andere Namen bleiben."""
    assert nd.teilname_anzeige(nd.TEIL_GRUND) == "⟦Grundkörper⟧"
    assert nd.teilname_anzeige(nd.TEIL_FARBE) == "⟦Farbe⟧"
    assert nd.teilname_anzeige("Fach 1") == "Fach 1"
    grund = m.Manifold.cube([40, 30, 5])
    farbe = m.Manifold.cube([20, 10, 0.6]).translate([10, 10, 5])
    for slicer, datei in ((dr.SLICER_BAMBU, "b.3mf"), (None, "p.3mf")):
        pfad = nd.dreimf_zweifarbig("Eins", grund, farbe, tmp_path / datei, slicer=slicer)
        with zipfile.ZipFile(pfad) as z:
            inhalt = " ".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
        namen = set(re.findall(r"⟦[^⟧]*⟧", inhalt))
        assert namen == {"⟦Grundkörper⟧", "⟦Farbe⟧"}, (datei, namen)


def test_vorschau_gibt_die_sprache_an_den_rechenprozess(pseudosprache, monkeypatch):
    from werkzeugkontur import gui_vorschau3d as gv
    aufrufe = []

    class Ergebnis:
        def result(self):
            return "fertig"

    class Pool:
        def submit(self, funktion, *argumente):
            aufrufe.append((funktion, argumente))
            return Ergebnis()

    monkeypatch.setattr(gv, "_prozess", Pool())
    assert gv._vorschau_rechnen("einsatz", {}) == "fertig"
    assert aufrufe == [(gv._im_prozess, ("einsatz", {}, "en"))]


def test_rechenprozess_setzt_die_uebergebene_sprache(pseudosprache, monkeypatch):
    """Empfängerseite: `_im_prozess` stellt die übergebene Sprache ein, bevor es rechnet."""
    from werkzeugkontur import gui_vorschau3d as gv
    from werkzeugkontur import netzkern
    gesehen = []
    from types import SimpleNamespace
    netz = SimpleNamespace(netz=None)                # `_im_prozess` merkt das Netz für den Querschnitt (Block 146)
    monkeypatch.setattr(netzkern, "vorschau_netz_manifold", lambda e, b: gesehen.append(sprache.aktiv()) or netz)
    monkeypatch.setattr(gv.qs, "netz_merken", lambda *_a: None)
    sprache.setzen("de")
    assert gv._im_prozess("einsatz", {}, "en") is netz and gesehen == ["en"]


def test_brep_dienst_gibt_die_sprache_an_den_hintergrundprozess(pseudosprache, tmp_path):
    from werkzeugkontur import brep_dienst as bd
    gestartet = []

    class Prozess:
        def __init__(self, target, args, name, daemon):
            gestartet.append((target, args))

        def start(self):
            pass

        def is_alive(self):
            return False

    class Kontext:
        Process = Prozess

        @staticmethod
        def Queue():
            return None

    d = bd.BrepDienst(tmp_path)
    d._ctx = Kontext()
    d._prozess_sicher()
    d._prozess = None
    (ziel, argumente), = gestartet
    assert ziel is bd._arbeiter and argumente[-1] == "en"


def test_suche_findet_ohne_kategorie_in_der_sprache(pseudosprache):
    eintraege = {"a": Eintrag("Zange", _rechteck(), OHNE_KATEGORIE, kennung="a"),
                 "b": Eintrag("Schlüssel", _rechteck(), "Schlüssel", kennung="b")}
    assert set(suche.werkzeuge(eintraege, "⟦ohne")) == {"a"}
    assert set(suche.werkzeuge(eintraege, OHNE_KATEGORIE)) == {"a"}     # der feste Schlüssel weiter


def test_vorgabe_drucker_in_meldungen_mit_anzeigenamen(pseudosprache):
    """Vorgabe-Drucker sind feste deutsche Kennungen; Meldungen nennen sie über den Anzeigenamen (Spur A)."""
    from werkzeugkontur import drucken
    from werkzeugkontur import drucker as dr
    from werkzeugkontur import einsatzmodell as em
    assert dr.H2D_EIN.anzeige.startswith("⟦")
    assert drucken._bett_text(dr.H2D_EIN).startswith("⟦" + dr.H2D_EIN.anzeige + " (")
    assert em._bett_anzeige(em.H2D_EINE_DUESE) == dr.anzeigename(em.H2D_EINE_DUESE.name) != em.H2D_EINE_DUESE.name


def test_suche_schrank_und_schublade_in_der_sprache_und_deutsch(pseudosprache):
    """Nacharbeit Block 123: „Schrank N“ und „Schublade N“ sind zugleich Suchtext. Gefunden wird der angezeigte
    (übersetzte) Text und weiter der deutsche; der Grund des Treffers steht ganz in der Sprache."""
    from werkzeugkontur import ablage as ab
    from werkzeugkontur import schubladen as sb
    from pathlib import Path
    b = sb.Bestand()
    b.anlegen(sb.Schublade("s1", "Werkstatt", 2, 3, einsaetze=[sb.Posten("e1")]))
    b.anlegen(sb.Schublade("s2", "Werkstatt", 1, 1))
    eintraege = {"z": Eintrag("Zange", _rechteck(), "Zangen", kennung="z")}
    einsaetze = ab.Verzeichnis([ab.Datei("e1", "Zangen", Path("Zangen.json"),
                                         {"kennung": "e1", "name": "Zangen", "werkzeuge": [{"kennung": "z"}]})], [])
    assert set(suche.schubladen(b, einsaetze, eintraege, "⟦Schrank 2⟧")) == {"s1"}
    assert set(suche.schubladen(b, einsaetze, eintraege, "⟦Schublade 1⟧")) == {"s2"}
    felder = suche.schublade_knoten(b.schubladen[0], b, einsaetze, eintraege).felder
    assert {"⟦Schrank 2⟧", "⟦Schublade 3⟧", "Schrank 2", "Schublade 3"} <= set(felder)
    assert suche.schubladen(b, einsaetze, eintraege, "zange") == {"s1": "⟦⟦enthält⟧: ⟦Einsatz „Zangen“⟧⟧"}


def test_saetze_im_chinesischen_ohne_leerzeichen_nur_nach_satzzeichen():
    """Nacharbeit Block 123: Sätze stehen im Chinesischen ohne Leerzeichen hintereinander; Teile ohne Satzzeichen
    (Fehlerzeilen „Datei: Grund“) bekommen trotzdem eines, sonst klebten sie zusammen."""
    from werkzeugkontur.anzeigetexte import saetze, satz
    sprache.setzen("zh")
    try:
        assert saetze("已保存。", "", "请检查。") == "已保存。请检查。"
        assert saetze("a.3mf: x", "b.3mf: y") == "a.3mf: x b.3mf: y"
        assert saetze("a.3mf: Permission denied.", "b.3mf: y") == "a.3mf: Permission denied. b.3mf: y"
        assert satz("已保存") == "已保存。" and satz("已保存。") == "已保存。"
    finally:
        sprache.setzen("de")
    assert saetze("Gespeichert.", "Bitte prüfen.") == "Gespeichert. Bitte prüfen." and satz("Fertig") == "Fertig."
