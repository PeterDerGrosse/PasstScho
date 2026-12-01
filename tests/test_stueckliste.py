# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 63: Stückliste und Druckauftrag einer Schublade (Suite S53, S54)."""

import datetime as dt

import pytest

from werkzeugkontur import ablage as ab
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladen as sb
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur import stueckliste as st
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE
from werkzeugkontur.geometrie import Kontur, Segment


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture
def ordner(tmp_path):
    """Hauptordner mit drei Einsätzen: Fach 2 × 1 (Magnete), Kiste 1 × 1 (Schrauben, Überstand), Schale 1 × 1
    zweifarbig ohne Löcher mit einem Werkzeug, das in der Bibliothek fehlt."""
    a = ab.Ablage(tmp_path / "Haupt")
    fach = em.Einsatz(name="Fach", breite=2, tiefe=1, hoehe=3, kennung="fach", loecher=gm.Loecher(magnete=True),
                    schrift=em.SCHRIFT_VERTIEFT)
    kiste = em.Einsatz(name="Kiste", breite=1, tiefe=1, hoehe=6, kennung="kiste", schrift=em.SCHRIFT_VERTIEFT,
                       loecher=gm.Loecher(magnete=False, schrauben=True), ueberstand={"rechts": 5.0})
    schale = em.Einsatz(name="Schale", breite=1, tiefe=1, hoehe=3, kennung="schale", loecher=None,
                        boden_farbig=True, werkzeuge=[em.Platzierung("gibtsnicht")])
    for e in (fach, kiste, schale):
        ab.json_schreiben(e.nach_json(), a.einsaetze / f"{e.name}.json")
    return a


def _eintraege():
    return {"stab": Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0, kennung="stab")}


def _schublade(breite=180.0, tiefe=100.0, variante=gm.MAGNETE) -> tuple[sb.Schublade, sp.Plan]:
    """180 × 100 mm: 4 × 2 ganze Einheiten, mittig Teilzellen von 5,5 mm und 7,5 mm, eine Kachel."""
    s = sb.Schublade("s1", "Werkstatt", 1, 2, innenmass=sb.Innenmass(breite, tiefe, 80.0))
    plan = sp.plan_fuer(s)
    plan.grundplatte = gm.Grundplatte(variante=variante)
    s.einsaetze = [sb.Posten("fach", 3), sb.Posten("kiste", 1)]
    s.werkzeuge = [sb.Posten("stab", 2), sb.Posten("weg", 1)]
    pz.plaetze_setzen(s.einsaetze[0], [pz.Platz("f1", 0, 0), pz.Platz("f1", 2, 0)])
    return s, plan


def test_zaehlt_kacheln_einsaetze_magnete_und_schrauben(ordner):
    s, plan = _schublade()
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    assert stl.kacheln_anzahl == 1 and stl.praefix == "Werkstatt-S1-2"
    assert stl.teile[0].kacheln[0].einheiten_text == "4,3 × 2,4"
    fach, kiste = stl.einsaetze
    assert (fach.name, fach.groesse_text, fach.anzahl, fach.platziert) == ("Fach", "2 × 1 × 3", 3, 2)
    assert (fach.magnete_je, fach.magnete, fach.schrauben) == (8, 24, 0)
    assert fach.stamm == "Fach 2x1x3" and fach.bemerkung() == "2 von 3 platziert"
    assert (kiste.magnete_je, kiste.schrauben_je, kiste.schrauben) == (0, 4, 4)
    assert kiste.stamm == "Kiste 1x1x6_Ueberstand" and "Überstand rechts 5 mm" in kiste.bemerkung()
    # Grundplatte mit Magneten: vier je ganzer Zelle; die Teilzellen von 5,5 und 7,5 mm haben Taschen, aber für ein
    # Magnetloch mit 1 mm Wand sind sie zu schmal
    bef = {text: (n, p, e) for text, n, p, e in stl.befestigung()}
    assert bef["Magnete für Löcher 6,5 × 2,4 mm"] == (8 * 4 + 24, 32, 24)
    assert bef["Schrauben für Löcher 3 × 6 mm"] == (4, 0, 4)
    assert stl.kurztext() == "1 Kachel, 4 Einsätze, 56 Magnete, 4 Schrauben"
    # lose Werkzeuge (alte Dateien) stehen nicht in der Stückliste, auch nicht als Problem (S87)
    assert not hasattr(stl, "werkzeuge")
    assert not any("weg" in p for p in stl.probleme)


def test_schrauben_der_grundplatte_und_teilzellen(ordner):
    """Bündig vorne mit 210 mm Tiefe entsteht hinten eine Teilzelle von 41 mm, die eine eigene Schraube bekommt."""
    s, plan = _schublade(tiefe=210.0, variante=gm.SCHRAUBEN)
    plan.feld_setzen("f1", achse=sp.Y, ausrichtung=sp.ANFANG)
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    r = stl.teile[0].plan.raster("f1")
    teile = [z for z in r.zellen() if z.art == sp.TEIL]
    assert teile                                  # hinten eine Reihe Teilzellen mit Profil
    bef = {text: n for text, n, _p, _e in stl.befestigung()}
    schrauben = sum(len(k.schrauben) for k in stl.teile[0].kacheln)
    assert schrauben == 4 * 4 + 4                 # 4 × 4 ganze Zellen und vier Teilzellen
    assert bef["Senkkopfschrauben für Bohrung 3 mm (Senkung 6 mm)"] == schrauben


def test_magnete_in_schmaler_teilzelle(ordner):
    """Block 74: bündig links bleibt rechts ein Rest von 15 mm. Die Teilzelle hat eine Tasche, und ihre zwei inneren
    Magnetlöcher (8 mm von der Rasterlinie, 1 mm Wand) zählen in der Stückliste mit."""
    s, plan = _schublade(breite=2 * 42 + 15 + 1.0, tiefe=43.0)
    s.einsaetze, s.werkzeuge = [], []
    plan.feld_setzen("f1", achse=sp.X, ausrichtung=sp.ANFANG)
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    kachel = stl.teile[0].kacheln[0]
    assert len(kachel.taschen) == 3 and len(kachel.magnete) == 2 * 4 + 2
    bef = {text: n for text, n, _p, _e in stl.befestigung()}
    assert bef["Magnete für Löcher 6,5 × 2,4 mm"] == 10


def test_fehlender_einsatz_und_fehlendes_werkzeug(ordner):
    s, plan = _schublade()
    s.einsaetze += [sb.Posten("verschwunden", 2), sb.Posten("schale", 1)]
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    fehlt = next(e for e in stl.einsaetze if e.kennung == "verschwunden")
    assert fehlt.fehlt and fehlt.groesse_text == "–" and stl.einsaetze[-1] is fehlt
    assert stl.einsaetze_anzahl == 5              # der fehlende zählt nicht
    schale = next(e for e in stl.einsaetze if e.kennung == "schale")
    assert schale.zweifarbig and schale.magnete_je == 0 and len(schale.fehlende_werkzeuge) == 1
    assert any("verschwunden" in p and "fehlt im Druckauftrag" in p for p in stl.probleme)
    assert any("Schale" in p and "gibtsnicht" in p for p in stl.probleme)


def test_ohne_innenmass_keine_grundplatte(ordner):
    s = sb.Schublade("s2", "Keller", einsaetze=[sb.Posten("fach", 1)])
    stl = st.erstellen([(s, None)], H2D_EINE_DUESE, ab.einsaetze(ordner), {})
    assert stl.kacheln_anzahl == 0 and stl.einsaetze[0].platziert == 0
    assert any("keine Grundplatte" in p for p in stl.probleme)
    assert "keine Grundplatte" in st.text(stl)


def test_mehrere_schubladen_zaehlen_einsaetze_zusammen(ordner):
    s1, plan1 = _schublade()
    s2 = sb.Schublade("s2", "Werkstatt", 1, 3, innenmass=sb.Innenmass(100.0, 100.0), einsaetze=[sb.Posten("fach", 2)])
    bestand = sb.Bestand([s1, s2])
    titel, praefix = st.auswahl_titel(bestand, "werkstatt", 1)
    assert (titel, praefix) == ("Werkstatt › Schrank 1", "Werkstatt-S1")
    stl = st.erstellen([(s1, plan1), (s2, None)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege(), bestand,
                       titel, praefix)
    assert stl.kacheln_anzahl == 2
    fach = next(e for e in stl.einsaetze if e.kennung == "fach")
    assert fach.anzahl == 5 and fach.schubladen == (("Werkstatt-S1-2", 3), ("Werkstatt-S1-3", 2))
    assert "in Werkstatt-S1-2 (3), Werkstatt-S1-3 (2)" in st.text(stl)


def test_text_und_csv(ordner, tmp_path):
    s, plan = _schublade()
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    stl.datum = dt.date(2026, 11, 20)
    t = st.text(stl, filament_g=123.4)
    assert t.startswith("Stückliste Werkstatt › Schrank 1 › Schublade 2\nStand 20.11.2026\n")
    assert "Kachel 1 (Feld F1): 4,3 × 2,4 E, 179 × 99 mm, 32 Magnete" in t
    assert "  3 × Fach, 2 × 1 × 3, je Stück 8 Magnete (2 von 3 platziert)" in t
    assert "Magnete für Löcher 6,5 × 2,4 mm: 56 (Grundplatten 32, Einsätze 24)" in t
    assert "LOSE WERKZEUGE" not in t and "Stab" not in t
    assert "FILAMENT grob: 123 g PLA (1,24 g/cm³" in t
    pfad = st.csv_schreiben(tmp_path / "s.csv", stl, {"fach": "Fach 2x1x3_3x.3mf"}, filament_g=10.0)
    roh = pfad.read_bytes()
    assert roh.startswith(b"\xef\xbb\xbf")
    zeilen = roh.decode("utf-8-sig").splitlines()
    assert zeilen[0] == ";".join(st.csv_kopf())
    assert zeilen[1] == "Grundplatte;Werkstatt-S1-2;Kachel 1 Feld F1;4,3 × 2,4 E;179 × 99 mm;1;32;0;;mit Magnetlöchern"
    assert zeilen[2] == "Einsatz;Werkstatt-S1-2 (3);Fach;2 × 1 × 3;;3;24;0;Fach 2x1x3_3x.3mf;2 von 3 platziert"
    assert any(z.startswith("Magnete;;Magnete für Löcher 6,5 × 2,4 mm;;;56;") for z in zeilen)
    assert not any(z.startswith("Werkzeug lose") for z in zeilen)
    assert zeilen[-1].startswith("Filament;;PLA grob")


def test_ordnervorschlag_mit_datum(tmp_path):
    datum = dt.date(2026, 11, 20)
    erster = st.ordner_vorschlag(tmp_path, "Werkstatt-S1-2", datum)
    assert erster == tmp_path / "Druckauftraege" / "Werkstatt-S1-2_2026-11-20"
    erster.mkdir(parents=True)
    assert st.ordner_vorschlag(tmp_path, "Werkstatt-S1-2", datum).name == "Werkstatt-S1-2_2026-11-20_2"


# Druckauftrag mit Geometrie: kleine Schublade, damit es schnell geht

def _kleine(ordner):
    """90 × 50 mm: 2 × 1 Einheiten, eine Kachel; Fach 2 × 1 zweimal, Schale einmal, ein Einsatz fehlt."""
    s = sb.Schublade("s1", "Büro", 1, 1, innenmass=sb.Innenmass(90.0, 50.0, 80.0))
    s.einsaetze = [sb.Posten("fach", 2), sb.Posten("schale", 1), sb.Posten("verschwunden", 1)]
    plan = sp.plan_fuer(s)
    return st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())


def test_druckauftrag_schreibt_alle_dateien(ordner, tmp_path):
    stl = _kleine(ordner)
    meldungen = []
    erg = st.druckauftrag_schreiben(stl, tmp_path / "Auftrag", _eintraege(), H2D_EINE_DUESE, "3mf",
                                    lambda i, n, was: meldungen.append((i, n, was)) or True)
    namen = sorted(p.name for p in erg.pfade)
    assert namen == ["Buero-S1-1_Druckliste.csv", "Buero-S1-1_FeldF1_Kachel1_2,1x1,2.3mf",
                     "Buero-S1-1_Stueckliste.csv", "Buero-S1-1_Stueckliste.txt",
                     "Fach 2x1x3_2x.3mf", "Schale 1x1x3_1x.3mf"]
    assert all((tmp_path / "Auftrag" / n).is_file() for n in namen)
    assert not erg.abgebrochen and erg.filament_g is not None and erg.filament_g > 0
    assert any("verschwunden" in f for f in erg.fehler)
    assert meldungen[0] == (0, 3, "Buero-S1-1: Kachel 1 von 1") and meldungen[-1] == (3, 3, "Stückliste")
    # Schale mit Farbschicht, aber ohne Werkzeug: keine Fläche in der zweiten Farbe, ein Körper aus dem Netzkern
    import zipfile
    with zipfile.ZipFile(tmp_path / "Auftrag" / "Schale 1x1x3_1x.3mf") as z:
        modell = z.read("3D/3dmodel.model").decode("utf-8")
    assert modell.count("<object ") == 1 and 'name="Schale 1x1x3_1x"' in modell
    t = (tmp_path / "Auftrag" / "Buero-S1-1_Stueckliste.txt").read_text(encoding="utf-8")
    assert "2 × Fach, 2 × 1 × 3" in t and "– Fach 2x1x3_2x.3mf" in t and "FILAMENT grob:" in t
    assert "– Buero-S1-1_FeldF1_Kachel1_2,1x1,2.3mf" in t
    assert "Druckauftrag: 6 Dateien" in erg.text(tmp_path / "Auftrag")


def test_druckauftrag_als_stl_und_fehler_je_datei(ordner, tmp_path, monkeypatch):
    stl = _kleine(ordner)
    from werkzeugkontur import netzdatei as nd        # Einsätze schreibt seit Block 84 der Netzschreiber
    echt = nd.stl_schreiben

    def kaputt(teil, pfad):
        if "Fach" in str(pfad):
            raise RuntimeError("Kern kaputt")
        return echt(teil, pfad)
    monkeypatch.setattr(nd, "stl_schreiben", kaputt)
    erg = st.druckauftrag_schreiben(stl, tmp_path / "A", _eintraege(), H2D_EINE_DUESE, "stl")
    namen = sorted(p.name for p in erg.pfade)
    assert "Schale 1x1x3_1x.stl" in namen and not any(n.startswith("Fach") for n in namen)
    assert "Buero-S1-1_Stueckliste.txt" in namen and "Buero-S1-1_FeldF1_Kachel1_2,1x1,2.stl" in namen
    assert any(f.startswith("Fach 2x1x3_2x.stl: Kern kaputt") for f in erg.fehler)
    zeilen = (tmp_path / "A" / "Buero-S1-1_Stueckliste.csv").read_text(encoding="utf-8-sig").splitlines()
    assert any(z.startswith("Einsatz;Buero-S1-1 (2);Fach;2 × 1 × 3;;2;16;0;;") for z in zeilen)


def test_druckauftrag_abbrechen(ordner, tmp_path):
    stl = _kleine(ordner)
    erg = st.druckauftrag_schreiben(stl, tmp_path / "A", _eintraege(), H2D_EINE_DUESE, "3mf",
                                    lambda i, n, was: i < 1)
    assert erg.abgebrochen
    # die Kachel ist fertig, vor dem ersten Einsatz kommt der Abbruch: keine Einsätze, keine Stückliste
    assert sorted(p.name for p in erg.pfade) == ["Buero-S1-1_Druckliste.csv", "Buero-S1-1_FeldF1_Kachel1_2,1x1,2.3mf"]
    assert not (tmp_path / "A" / "Buero-S1-1_Stueckliste.csv").exists()
    assert "abgebrochen" in erg.text(tmp_path / "A")


def test_druckauftrag_kachel_mit_fehler(ordner, tmp_path, monkeypatch):
    """Scheitert eine Kachel, kommen die Einsätze und die Stückliste trotzdem; die Druckliste nennt keine Datei."""
    stl = _kleine(ordner)
    from werkzeugkontur import gridfinity as g

    def kaputt(*_a, **_k):
        raise RuntimeError("Platte kaputt")
    monkeypatch.setattr(g, "grundplatte_koerper", kaputt)
    erg = st.druckauftrag_schreiben(stl, tmp_path / "A", _eintraege(), H2D_EINE_DUESE, "stl")
    namen = sorted(p.name for p in erg.pfade)
    assert namen == ["Buero-S1-1_Druckliste.csv", "Buero-S1-1_Stueckliste.csv", "Buero-S1-1_Stueckliste.txt",
                     "Fach 2x1x3_2x.stl", "Schale 1x1x3_1x.stl"]
    assert any(f.startswith("Buero-S1-1_FeldF1_Kachel1_2,1x1,2.stl: Platte kaputt") for f in erg.fehler)
    zeilen = (tmp_path / "A" / "Buero-S1-1_Druckliste.csv").read_text(encoding="utf-8-sig").splitlines()
    assert zeilen[1].endswith(";")


def test_befestigung_mit_art(ordner):
    """Block 123: Magnete und Schrauben werden an der Art unterschieden, nicht am Anzeigetext."""
    s, plan = _schublade()
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    arten = stl.befestigung_arten()
    assert [(t, n, p, e) for _a, t, n, p, e in arten] == stl.befestigung()
    assert {a for a, t, *_r in arten if t.startswith("Magnete")} == {st.MAGNETE}
    assert {a for a, t, *_r in arten if t.startswith("Schrauben")} == {st.SCHRAUBEN}


def test_csv_folgt_der_sprache(ordner, tmp_path):
    """Block 123 (Peter, 27.11.2026): Kopfzeile, Trenner und Dezimalzeichen der CSV (Stückliste, Druckliste) folgen
    der Sprache; Deutsch Semikolon und Komma, Englisch Komma und Punkt. Kachel-Dateinamen bleiben mit Komma."""
    import csv
    from werkzeugkontur import kacheln as ka
    from werkzeugkontur import sprache
    s, plan = _schublade()
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    de = st.csv_schreiben(tmp_path / "de.csv", stl).read_text(encoding="utf-8-sig").splitlines()
    assert de[0] == "Art;Schublade;Teil;Größe;Maß;Anzahl;Magnete;Schrauben;Datei;Bemerkung"
    kachel = stl.teile[0].kacheln[0]
    sprache.setzen("en")
    try:
        assert stl.kurztext_teile() == ["1 tile", "4 inserts", "56 magnets", "4 screws"]
        en = st.csv_schreiben(tmp_path / "en.csv", stl).read_text(encoding="utf-8-sig")
        zeilen = list(csv.reader(en.splitlines(), delimiter=","))
        assert zeilen[0] == st.csv_kopf() and len(zeilen[1]) == 10
        assert zeilen[0][0] == "Type"                     # Kopfzeile in der Sprache
        assert zeilen[1][3] == "4.3 × 2.4 U" and zeilen[1][4] == "179 × 99 mm"
        assert any(z[2] == "Magnets for holes 6.5 × 2.4 mm" for z in zeilen)
        druck = ka.druckliste_schreiben(tmp_path / "d.csv", stl.teile[0].kacheln, plan.grundplatte)
        d = list(csv.reader(druck.read_text(encoding="utf-8-sig").splitlines(), delimiter=","))
        assert len(d[0]) == 12 and d[1][2] == "4.3 × 2.4"
        assert ka.dateiname("A", kachel, "stl") == "A_FeldF1_Kachel1_4,3x2,4.stl"
    finally:
        sprache.setzen("de")


def test_csv_trenner_und_dezimalzeichen_aus_der_windows_region(ordner, tmp_path, monkeypatch):
    """Review Block 123: Trenner und Dezimalzeichen der CSV kommen aus der Windows-Region (Excel öffnet die Datei
    dann per Doppelklick in Spalten), die Kopfzeile bleibt in der Sprache. Gleiche Zeichen: `;` wird der Trenner."""
    import csv
    from werkzeugkontur import anzeigetexte
    from werkzeugkontur import kacheln as ka
    s, plan = _schublade()
    stl = st.erstellen([(s, plan)], H2D_EINE_DUESE, ab.einsaetze(ordner), _eintraege())
    import re
    monkeypatch.setattr(anzeigetexte, "windows_region", lambda: (",", "."))
    roh = st.csv_schreiben(tmp_path / "r.csv", stl, filament_g=10.0).read_text(encoding="utf-8-sig")
    zeilen = list(csv.reader(roh.splitlines()))
    assert zeilen[0][0] == "Art" and zeilen[1][3] == "4.3 × 2.4 E"
    zellen = [z for zeile in zeilen for z in zeile]
    assert not any(re.search(r"\d,\d", z) for z in zellen)       # kein Dezimalkomma, auch in Magneten und Dichte
    assert any(re.search(r"\d\.\d", z) for z in zellen if "6.5" in z)
    druck = ka.druckliste_schreiben(tmp_path / "d.csv", stl.teile[0].kacheln, plan.grundplatte)
    d = list(csv.reader(druck.read_text(encoding="utf-8-sig").splitlines()))
    assert d[0][0] == "Kachel" and d[1][2] == "4.3 × 2.4"
    assert not any(re.search(r"\d,\d", z) for zeile in d for z in zeile)
    monkeypatch.setattr(anzeigetexte, "windows_region", lambda: (",", ","))
    assert anzeigetexte.csv_format() == (";", ",")
    monkeypatch.setattr(anzeigetexte, "windows_region", lambda: None)
    assert anzeigetexte.csv_format() == (";", ",")
    assert ka.hundertstel(4.65) == "4,65"          # außerhalb der CSV wieder die Sprache


def test_druckauftrag_meldet_kein_platz_fuer_den_turm(ordner, tmp_path):
    """S94: Ein zweifarbiger Einsatz 7 × 7 für den H2D überdeckt den Reinigungsturm in jeder Lage. Der Hinweis steht
    mit dem Namen des Einsatzes in den Problemen, die Datei entsteht trotzdem."""
    from werkzeugkontur import drucker as dr
    eintraege = _eintraege()
    gross = em.Einsatz(name="Gross", breite=7, tiefe=7, hoehe=3, kennung="gross", groesse_automatisch=False,
                       lippe=False, schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True,
                       werkzeuge=[em.Platzierung("stab", 0.0, 0.0)])
    em.text_anlegen(gross, eintraege, (0.0, -60.0), "AB")
    ab.json_schreiben(gross.nach_json(), ordner.einsaetze / "Gross.json")
    s = sb.Schublade("s9", "Werkstatt", 1, 9)
    s.einsaetze = [sb.Posten("gross", 1)]
    stl = st.erstellen([(s, None)], H2D_EINE_DUESE, ab.einsaetze(ordner), eintraege)
    erg = st.druckauftrag_schreiben(stl, tmp_path / "A", eintraege, H2D_EINE_DUESE, "3mf", drucker=dr.H2D_EIN)
    turm = [f for f in erg.fehler if "Reinigungsturm" in f]
    assert turm == ["Gross: Neben dem Bin ist kein Platz für den Reinigungsturm. In Bambu Studio den Turm schmaler "
                    "stellen oder den Bin teilen."]
    assert any(p.suffix == ".3mf" and p.name.startswith("Gross") and p.is_file() for p in erg.pfade)
