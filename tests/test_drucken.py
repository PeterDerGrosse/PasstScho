# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 72: Übergabe an den Slicer und „Drucken …“ aus Einsatz, Bibliothek und Schublade (Lastenheft der Suite S78,
S79, B17). Der Slicer startet nie: `conftest` ersetzt den Programmstart durch eine Attrappe."""

import datetime as dt
import json
import os
import re
import zipfile
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtWidgets import QAbstractItemView, QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Katalogdaten
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

WERA = Katalogdaten("Wera", "05073660001", "Schraubendreher Kraftform Plus", "PH 2")
JETZT = dt.datetime(2026, 11, 21, 14, 30, 5)


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib() -> dict:
    return {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab", katalog=WERA)}


def _einsatz(name="Stab", **kw) -> Einsatz:
    kw.setdefault("lippe", False)
    return Einsatz(name=name, breite=2, tiefe=1, groesse_automatisch=False,
                   werkzeuge=[Platzierung("stab", -15.0, 6.0)], **kw)


def _objekte(pfad: Path) -> list[str]:
    return re.findall(r'<object [^>]*name="([^"]+)"', zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8"))


def _items(pfad: Path) -> list[str]:
    return re.findall(r"<item [^>]*>", zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8"))


@pytest.fixture
def slicer(tmp_path, monkeypatch):
    """Ein „installierter“ Slicer je Art (leere Dateien); gestartet wird nur die Attrappe."""
    pfade = {}
    for art, datei in dr.SLICER_DATEI.items():
        pfade[art] = tmp_path / "Programme" / art / datei
        pfade[art].parent.mkdir(parents=True)
        pfade[art].write_bytes(b"")
    monkeypatch.setattr(dr, "slicer_suchen", lambda art: pfade.get(art))
    return pfade


# ohne Qt

def test_ablage_und_dateiname(tmp_path):
    pfad = drucken.schnelldruck_pfad(tmp_path, "Ratsche: groß", JETZT)
    assert pfad == tmp_path / "Druckauftraege" / "Schnelldruck" / "Ratsche_ groß_2026-11-21_143005.3mf"
    pfad.parent.mkdir(parents=True)
    pfad.write_bytes(b"")
    assert drucken.schnelldruck_pfad(tmp_path, "Ratsche: groß", JETZT).name == "Ratsche_ groß_2026-11-21_143005_2.3mf"
    teile = [drucken.Druckteil("A"), drucken.Druckteil("B"), drucken.Druckteil("C")]
    assert drucken.sammelname(teile) == "A und 2 weitere" and drucken.sammelname(teile[:1]) == "A"


def test_slicer_oeffnen_mit_attrappe(tmp_path, slicer, slicer_aufrufe):
    datei = tmp_path / "x.3mf"
    assert drucken.im_slicer_oeffnen(dr.PRUSA_MK3S, [datei]) is None
    assert slicer_aufrufe == [[str(slicer[dr.SLICER_PRUSA]), str(datei)]]
    assert drucken.im_slicer_oeffnen(dr.H2D_EIN, [datei, datei]) is None
    assert slicer_aufrufe[1] == [str(slicer[dr.SLICER_BAMBU]), str(datei), str(datei)]


def test_fehlender_slicer(tmp_path, slicer_aufrufe, monkeypatch):
    text = drucken.im_slicer_oeffnen(dr.PRUSA_MK3S, [tmp_path / "x.3mf"])
    assert "PrusaSlicer für „Prusa MK3S“ nicht gefunden" in text and "Optionen › Drucker" in text
    gewaehlt = replace(dr.H2D_EIN, slicer_pfad=tmp_path / "weg.exe")
    assert str(tmp_path / "weg.exe") in drucken.im_slicer_oeffnen(gewaehlt, [tmp_path / "x.3mf"])
    assert slicer_aufrufe == []

    def kaputt(_befehl):
        raise OSError("Zugriff verweigert")
    exe = tmp_path / "bambu-studio.exe"
    exe.write_bytes(b"")
    monkeypatch.setattr(drucken, "starten", kaputt)
    assert "ließ sich nicht starten: Zugriff verweigert" in drucken.im_slicer_oeffnen(
        replace(dr.H2D_EIN, slicer_pfad=exe), [tmp_path / "x.3mf"])


def _bin() -> em.Einsatz:
    """Standard-Bin 1 × 1 × 3 als Einsatz mit Fächern (Block 88)."""
    e = em.Einsatz(name="Bin", breite=1, tiefe=1, hoehe=3)
    em.faecher_gleich(e, 1, 1)
    return e


def test_mehrfachauswahl_eine_3mf_mit_getrennten_objekten(tmp_path):
    from werkzeugkontur import gridfinity as g
    bib = _bib()
    farbig = _einsatz("Farbig", schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True)
    em.text_anlegen(farbig, bib, (15.0, -12.0), "AB")
    teile = [drucken.Druckteil("Einfach", _einsatz("Einfach"), bib), drucken.Druckteil("Farbig", farbig, bib),
             drucken.Druckteil("Bin", _bin(), bib)]
    erg = drucken.schnelldruck(teile, dr.H2D_EIN, tmp_path, JETZT)
    assert erg.fehler == [] and erg.objekte == 3
    assert erg.pfad == tmp_path / "Druckauftraege" / "Schnelldruck" / "Einfach und 2 weitere_2026-11-21_143005.3mf"
    assert sorted(_objekte(erg.pfad)) == sorted(["Einfach", "Farbig", g.TEIL_GRUND, g.TEIL_FARBE, "Bin"])
    assert len(_items(erg.pfad)) == 3                                  # drei Objekte, je ein Druckauftrag
    # nebeneinander, nicht übereinander
    versatz = [float(re.search(r'transform="[^"]* ([-\d.]+) [-\d.]+ [-\d.]+"', i).group(1)) for i in _items(erg.pfad)]
    assert versatz == sorted(versatz) and len(set(versatz)) == 3
    assert drucken.farbwechsel_lesen(erg.pfad) == []


def test_mehrfachauswahl_mk3s_farbwechsel_gemeinsam_oder_keiner(tmp_path):
    bib = _bib()
    a = _einsatz("A", schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True)
    em.text_anlegen(a, bib, (15.0, -12.0), "AB")
    b = Einsatz.aus_json(a.nach_json())
    b.name, b.kennung = "B", "b"
    erg = drucken.schnelldruck([drucken.Druckteil("A", a, bib), drucken.Druckteil("B", b, bib)], dr.PRUSA_MK3S,
                               tmp_path, JETZT)
    assert erg.farbwechsel_mm == pytest.approx(14.2) and drucken.farbwechsel_lesen(erg.pfad) == [pytest.approx(14.2)]
    assert _objekte(erg.pfad) == ["A", "B"]
    # verschiedene Höhen: kein Farbwechsel, ein Hinweis
    b.hoehe = 3
    erg = drucken.schnelldruck([drucken.Druckteil("A", a, bib), drucken.Druckteil("B", b, bib)], dr.PRUSA_MK3S,
                               tmp_path, JETZT)
    assert erg.farbwechsel_mm is None and drucken.farbwechsel_lesen(erg.pfad) == []
    assert any("verschiedenen Höhen" in h for h in erg.hinweise)
    # ein höheres Objekt ohne Farbe bekommt ab der Höhe die zweite Farbe: Hinweis
    hoch = Einsatz(name="Hoch", breite=1, tiefe=1, hoehe=4, groesse_automatisch=False, lippe=False)
    erg = drucken.schnelldruck([drucken.Druckteil("A", a, bib), drucken.Druckteil("Hoch", hoch, bib)],
                               dr.PRUSA_MK3S, tmp_path, JETZT)
    assert erg.farbwechsel_mm == pytest.approx(14.2) and any("auch Hoch" in h for h in erg.hinweise)


def test_kachel_fuer_den_drucker(tmp_path):
    plan = sp.Plan(510, 335)
    teil = drucken.Druckteil("Werkstatt-S1-1", plan=plan, punkt=(20.0, 20.0))
    objekte, hinweise = drucken.teil_objekte(teil, dr.PRUSA_MK3S)
    assert len(objekte) == 1 and objekte[0].name.startswith("Werkstatt-S1-1 Kachel K1")
    assert "für Prusa MK3S geschnitten" in hinweise[0]
    leer = drucken.Druckteil("x", plan=plan, punkt=(-50.0, -50.0))
    assert drucken.teil_objekte(leer, dr.PRUSA_MK3S) == ([], ["An dieser Stelle liegt keine Kachel der Grundplatte."])


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    from werkzeugkontur.gui import Hauptfenster
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(30, 12), "Messzeug", hoehe_mm=5.0, kennung="stab", katalog=WERA))
    a = ab.Ablage(haupt)
    for e in (_einsatz("Fach"), _einsatz("Klein")):
        e.kennung = e.name.lower()
        ab.json_schreiben(e.nach_json(), a.einsaetze / f"{e.name}.json")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(haupt)
    f.resize(1500, 900)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    gefragt = []
    f.druck_dienst.drucker_abfrage = lambda teile, parent: gefragt.append(teile) or f.optionen.standard_drucker
    f.druck_dienst.jetzt = JETZT
    f.gefragt = gefragt
    yield f
    f.close()


def test_drucken_im_bereich_einsatz_mit_strg_p(fenster, slicer, slicer_aufrufe):
    from werkzeugkontur.gui import BEREICH_EINSATZ
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    assert a.aktion_drucken.shortcut().toString() == "Ctrl+P" and a.aktion_drucken in a.actions()
    assert a.knopf_drucken.text() == "Drucken …"
    a.hinzufuegen("stab")                                            # ungespeichert
    a.eigenschaft_setzen("name", "Neu")
    a.aktion_drucken.trigger()
    teile = f.gefragt[0]
    assert len(teile) == 1 and teile[0].name == "Neu" and len(teile[0].einsatz.werkzeuge) == 1
    ziel = f.ablage.hauptordner / "Druckauftraege" / "Schnelldruck" / "Neu_2026-11-21_143005.3mf"
    assert ziel.is_file() and _objekte(ziel) == ["Neu"]
    assert slicer_aufrufe == [[str(slicer[dr.SLICER_BAMBU]), str(ziel)]]
    assert "Geöffnet in Bambu Studio" in f.druck_dienst.letzte_meldung
    assert a.pfad is None                                            # nichts gespeichert
    # abgebrochen: nichts geschrieben
    f.druck_dienst.drucker_abfrage = lambda teile, parent: None
    assert a.drucken() is None and len(slicer_aufrufe) == 1


def test_drucken_ohne_slicer_meldet_optionen(fenster, slicer_aufrufe):
    from werkzeugkontur.gui import BEREICH_EINSATZ
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.hinzufuegen("stab")
    erg = a.drucken()
    assert erg.pfad.is_file() and slicer_aufrufe == []
    assert "Optionen › Drucker" in f.druck_dienst.letzte_meldung
    assert "Optionen › Drucker" in f.statusBar().currentMessage()


def test_druckdialog_mit_warnung(fenster, app):
    from werkzeugkontur.gui_drucken import DruckDialog
    f = fenster
    breit = Einsatz(name="Breit", breite=7, tiefe=1, groesse_automatisch=False)
    teile = [drucken.Druckteil("Breit", breit, {})]
    d = DruckDialog(replace(f.optionen, standard=1), teile, f)
    assert d.auswahl.currentIndex() == 1 and d.drucker == dr.H2D_ZWEI and d.label_warnung.isHidden()
    d.auswahl.setCurrentIndex(2)
    assert d.drucker == dr.PRUSA_MK3S and "passt nicht aufs Druckbett Prusa MK3S" in d.label_warnung.text()
    d.close()


def test_export_mit_haken_danach_im_slicer_oeffnen(fenster, slicer, slicer_aufrufe, tmp_path, export_wahl):
    """Block 116: „Danach im Slicer öffnen“ ist eine Option im Export-Dialog; Anfangswert aus den Optionen,
    zurückgeschrieben nach dem Dialog."""
    from werkzeugkontur.gui import BEREICH_EINSATZ
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    assert a.slicer_oeffnen and f.optionen.slicer_oeffnen
    aufrufe = []
    export_wahl(tmp_path / "Export" / "stab", aufrufe=aufrufe)
    a.hinzufuegen("stab")
    pfade = a.exportieren()
    assert aufrufe[0]["optionen_start"] == {"slicer": True}
    assert slicer_aufrufe == [[str(slicer[dr.SLICER_BAMBU]), str(tmp_path / "Export" / "stab.3mf")]]
    assert len(pfade) >= 3 and "Geöffnet in Bambu Studio" in a.letzte_meldung
    # im Dialog aus: nichts öffnet sich; gemerkt in den Optionen
    export_wahl(tmp_path / "Export" / "stab", optionen={"slicer": False}, aufrufe=aufrufe)
    a.exportieren()
    assert not f.optionen.slicer_oeffnen and not a.slicer_oeffnen
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert gespeichert["slicer_oeffnen"] is False
    assert len(slicer_aufrufe) == 1 and aufrufe[1]["optionen_start"] == {"slicer": True}
    a.exportieren()
    assert aufrufe[2]["optionen_start"] == {"slicer": False}
    # ohne 3MF ist die Option gesperrt: die Einstellung bleibt
    export_wahl(tmp_path / "Export" / "stab", formate={"stl"}, optionen={"slicer": True})
    a.exportieren()
    assert not f.optionen.slicer_oeffnen and len(slicer_aufrufe) == 1


def test_bibliothek_einsaetze_mehrfachauswahl_im_kontextmenue(fenster, slicer, slicer_aufrufe):
    from werkzeugkontur.gui import REITER_EINSAETZE
    f = fenster
    f.reiter_setzen(REITER_EINSAETZE)
    e = f.einsaetze_ansicht
    assert e.liste.count() == 2, (e.liste.count(), e.ablage, e.verz.dateien)
    assert e.liste.selectionMode() == QAbstractItemView.ExtendedSelection
    for i in range(e.liste.count()):
        e.liste.item(i).setSelected(True)
    assert sorted(e.gewaehlte_kennungen()) == ["fach", "klein"]
    menues = []
    e.menue_abfrage = lambda eintraege: menues.append(eintraege) or "Drucken …"
    assert e.kontextmenue() == "Drucken …"
    assert menues == [["Drucken …"]]                                 # „Öffnen“ nur bei einem
    teile = f.gefragt[0]
    assert sorted(t.name for t in teile) == ["Fach", "Klein"]
    pfad = Path(slicer_aufrufe[0][1])
    assert pfad.parent == f.ablage.hauptordner / "Druckauftraege" / "Schnelldruck"
    assert sorted(_objekte(pfad)) == ["Fach", "Klein"] and len(_items(pfad)) == 2
    # ein Eintrag: „Öffnen“, „Drucken …“, „Duplizieren“, „Kopie exportieren …“ (Block 75) und „Löschen …“ (Block 79)
    e.liste.clearSelection()
    e.liste.setCurrentRow(0)
    e.menue_abfrage = lambda eintraege: menues.append(eintraege) or None
    assert e.kontextmenue() is None and menues[-1] == ["Öffnen", "Drucken …", "Duplizieren", "Kopie exportieren …",
                                                       "Löschen …"]


def _schublade_mit_einsatz(fenster):
    from werkzeugkontur.gui import REITER_SCHUBLADEN
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    schublade_belegen(r, kennung, "einsatz", "fach", 1)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    x0, y0 = 3.0, 20.5                                               # Raster 12 × 7 ab hier
    assert a.ablegen_bei("fach", x0 + 42.0, y0 + 21.0) is not None
    return a, x0, y0


def test_schublade_kontextmenue_einsatz_kachel(fenster, slicer, slicer_aufrufe):
    a, x0, y0 = _schublade_mit_einsatz(fenster)
    menues = []
    a.menue_abfrage = lambda eintraege: menues.append(eintraege) or "Drehen 90°"
    drehung = a.belegung()[0].platz.drehung
    assert a.maus_rechts(x0 + 10, y0 + 10) == "Drehen 90°"
    assert menues[-1] == ["Drehen 90°", "Im Einsatz-Designer öffnen", "Überstand vorschlagen …", "Drucken …",
                          "Platz räumen", "Aus der Schublade nehmen", "Restmaße ausblenden"]
    assert a.belegung()[0].platz.drehung != drehung
    a.rueckgaengig()
    # Einsatz drucken
    a.menue_abfrage = lambda eintraege: menues.append(eintraege) or "Drucken …"
    assert a.maus_rechts(x0 + 10, y0 + 10) == "Drucken …"
    teil = fenster.gefragt[-1][0]
    assert teil.name == "Fach" and teil.einsatz is not None and _objekte(Path(slicer_aufrufe[-1][1])) == ["Fach"]
    # daneben die Kachel der Grundplatte
    a.maus_rechts(x0 + 42.0 * 9, y0 + 42.0 * 5)
    assert menues[-1][-2:] == ["Drucken …", "Grundplatten exportieren …"]       # Feld mit Kachel (Block 79)
    teil = fenster.gefragt[-1][0]
    assert teil.plan is not None and teil.punkt == (x0 + 42.0 * 9, y0 + 42.0 * 5)
    assert "Kachel K" in _objekte(Path(slicer_aufrufe[-1][1]))[0] and len(slicer_aufrufe) == 2
    # beim Ziehen dreht der Rechtsklick ohne Menü
    n = len(menues)
    a.maus_druck(x0 + 10, y0 + 10)
    a.maus_zug(x0 + 42.0 * 3, y0 + 10)
    assert a.maus_rechts(x0 + 42.0 * 3, y0 + 10) == "Drehen 90°" and len(menues) == n
    a.maus_los(x0 + 42.0 * 3, y0 + 10)


def test_druckauftrag_zeigt_dateien_und_oeffnet_nichts_von_selbst(fenster, slicer, slicer_aufrufe, ordner_aufrufe,
                                                                     tmp_path):
    from werkzeugkontur import gui_druckauftrag as gd
    a, _x0, _y0 = _schublade_mit_einsatz(fenster)
    gezeigt = []
    a.auftrag_ergebnis = lambda ordner, erg: gezeigt.append((ordner, erg))
    a.druckauftrag_abfrage = lambda v: (tmp_path / "Auftrag", "3mf", dr.H2D_EIN)
    pfade = a.druckauftrag_erstellen()
    assert pfade and slicer_aufrufe == [] and ordner_aufrufe == []   # nichts öffnet sich von selbst
    ordner, erg = gezeigt[0]
    w = gd.ErgebnisFenster(ordner, erg, erg.drucker)
    namen = [p.name for p in erg.pfade]
    assert sorted(w.knoepfe_slicer) == sorted(n for n in namen if n.endswith((".3mf", ".stl")))
    assert w.liste.count() == len(namen) and any(n.endswith(".csv") for n in namen)
    einsatz = next(n for n in w.knoepfe_slicer if n.startswith("Fach"))
    w.knoepfe_slicer[einsatz].click()
    assert slicer_aufrufe == [[str(slicer[dr.SLICER_BAMBU]), str(tmp_path / "Auftrag" / einsatz)]]
    w.knopf_ordner.click()
    assert ordner_aufrufe == [tmp_path / "Auftrag"]
    w.close()
    # ohne Ersatz zeigt die Schublade das Fenster nicht modal
    a.auftrag_ergebnis = lambda o, e: gd.ergebnis_zeigen(a, o, e)
    a.druckauftrag_erstellen()
    assert a.ergebnis_fenster.isVisible() and not a.ergebnis_fenster.isModal()
    a.ergebnis_fenster.close()


# Reinigungsturm (S94, Block 127)

class _Kasten:
    """Körper nur mit Rahmen (wie manifold3d: `bounding_box` als Tupel), für die Anordnung ohne Geometrie."""

    def __init__(self, breite, tiefe, x0=None, y0=None):
        x0 = -breite / 2 if x0 is None else x0
        y0 = -tiefe / 2 if y0 is None else y0
        self.b = (x0, y0, 0.0, x0 + breite, y0 + tiefe, 20.0)

    def bounding_box(self):
        return self.b


def _obj(name, breite, tiefe, farbig=True, x0=None, y0=None) -> drucken.Objekt:
    k = _Kasten(breite, tiefe, x0, y0)
    return drucken.Objekt(name, [("Grund", k, None), ("Farbe", k, None)] if farbig else [(name, k, None)])


def _turm_bin(n, m, farbig=True):
    return _obj(f"{n}x{m}", n * 42.0 - 0.5, m * 42.0 - 0.5, farbig)


def _flaechen(objekte, lagen):
    """Rahmen nach der Lage (dx, dy, gedreht) wie in der 3MF."""
    aus = []
    for o, (dx, dy, gedreht) in zip(objekte, lagen):
        r = drucken._rahmen_2d(o)
        if gedreht:
            r = drucken._gedreht(r)
        aus.append((r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy))
    return aus


def _frei(flaechen, turm) -> bool:
    return not any(drucken._ueberlappt(f, drucken._sperre(turm)) for f in flaechen)


def _gruppe(flaechen):
    return (min(f[0] for f in flaechen), min(f[1] for f in flaechen),
            max(f[2] for f in flaechen), max(f[3] for f in flaechen))


VERSCHIEBEN = "Der Bin liegt in Bambu Studio auf dem Platz des Reinigungsturms. Dort Bin oder Turm verschieben oder " \
              "neu anordnen (Taste A)."
KEIN_PLATZ = "Neben dem Bin ist kein Platz für den Reinigungsturm. In Bambu Studio den Turm schmaler stellen oder den " \
             "Bin teilen."


@pytest.mark.parametrize("drucker", [dr.H2D_EIN, dr.H2D_ZWEI, dr.BAMBU_H3C], ids=lambda d: d.name)
def test_turm_grosser_bin_frei_zu_grosser_mit_hinweis(drucker):
    """7 × 3 liegt in der Plattenmitte und lässt das Turmrechteck samt 10 mm frei. 7 × 5 überdeckt es, daneben wäre
    aber Platz: Hinweis „verschieben“. 7 × 7 passt in keiner Lage neben den Turm: Hinweis „kein Platz“."""
    gross = [_turm_bin(7, 3)]
    a = drucken.anordnung(gross, drucken.turm_fuer(gross, drucker), drucker.bereich_mm)
    f = _flaechen(gross, a.lagen)
    assert a.frei and _frei(f, drucker.turm_mm) and not a.lagen[0][2]
    assert f[0][0] == pytest.approx(-f[0][2]) and f[0][1] == pytest.approx(-f[0][3])   # Mitte auf der Plattenmitte
    assert drucken.turm_warnung(gross, drucker) is None
    assert drucken.turm_warnung([_turm_bin(7, 5)], drucker) == VERSCHIEBEN
    assert drucken.turm_warnung([_turm_bin(7, 7)], drucker) == KEIN_PLATZ
    assert drucken.anordnung([_turm_bin(7, 7)], drucker.turm_mm, drucker.bereich_mm).turm == drucken.TURM_KEIN_PLATZ


def test_turm_bin_wird_gedreht_wenn_dann_frei():
    """H2D: Ein Bin 2 × 5 träfe den Turm hinten rechts der Mitte; um 90° gedreht (5 × 2) bleibt er frei. Die 3MF
    dreht ihn im Druckauftrag (Drehung um z, (x, y) → (−y, x))."""
    objekte = [_turm_bin(2, 5)]
    a = drucken.anordnung(objekte, dr.H2D_EIN.turm_mm, dr.H2D_EIN.bereich_mm)
    f = _flaechen(objekte, a.lagen)
    assert a.frei and a.lagen[0][2] and _frei(f, dr.H2D_EIN.turm_mm)
    assert f[0][2] - f[0][0] == pytest.approx(5 * 42 - 0.5) and _gruppe(f)[0] == pytest.approx(-_gruppe(f)[2])


def test_turm_reihe_nur_wenn_sie_in_den_bereich_der_duesen_passt():
    """Die zentrierte Gruppe muss im Bereich liegen, den die Düsen erreichen: H2D x 25…325 mm der 350-mm-Platte
    (−150…150 ab Mitte), H3C die ganze Platte 330 × 320. H2D: Bins 1 × 2 und 1 × 4 nebeneinander träfen den Turm,
    untereinander (261 mm) bleibt er frei. Zwei 1 × 4 wären untereinander 345 mm tief (Platte 320) und gedreht
    nebeneinander 345 mm breit (Bereich 300): beides nicht druckbar, es gilt gedreht untereinander."""
    objekte = [_turm_bin(1, 2), _turm_bin(1, 4, farbig=False)]
    a = drucken.anordnung(objekte, dr.H2D_EIN.turm_mm, dr.H2D_EIN.bereich_mm)
    f = _flaechen(objekte, a.lagen)
    assert a.frei and _frei(f, dr.H2D_EIN.turm_mm) and not any(l[2] for l in a.lagen)
    assert f[0][0] == pytest.approx(f[1][0]) and f[1][1] >= f[0][3] + drucken.OBJEKT_ABSTAND_MM - 1e-6
    lang = [_turm_bin(1, 4), _turm_bin(1, 4)]
    a = drucken.anordnung(lang, dr.H2D_EIN.turm_mm, dr.H2D_EIN.bereich_mm)
    g = _gruppe(_flaechen(lang, a.lagen))
    assert a.frei and all(l[2] for l in a.lagen) and _frei(_flaechen(lang, a.lagen), dr.H2D_EIN.turm_mm)
    assert g[0] >= -150 - 1e-6 and g[2] <= 150 + 1e-6 and g[3] - g[1] <= 320.0
    ohne = drucken.anordnung(lang, dr.H2D_EIN.turm_mm)
    g = _gruppe(_flaechen(lang, ohne.lagen))
    assert ohne.frei and not ohne.lagen[0][2] and g[3] - g[1] == pytest.approx(345.0)
    a = drucken.anordnung(lang, dr.BAMBU_H3C.turm_mm, dr.BAMBU_H3C.bereich_mm)
    g = _gruppe(_flaechen(lang, a.lagen))
    assert a.frei and g[0] >= -165 - 1e-6 and g[2] <= 165 + 1e-6 and g[3] - g[1] <= 320.0
    # ein 310 mm breites Teil passt aufs Druckbett (325), zentriert aber nicht zwischen 25 und 325: gedreht
    schmal = [_obj("Leiste", 310.0, 41.5)]
    a = drucken.anordnung(schmal, dr.H2D_EIN.turm_mm, dr.H2D_EIN.bereich_mm)
    assert a.frei and a.lagen[0][2]
    assert drucken.anordnung(schmal, dr.H2D_EIN.turm_mm, (-175.0, -160.0, 175.0, 160.0)).lagen[0][2] is False
    # mehrere Objekte: Hinweise über „die Teile“; 2 × 4 und 4 × 4 träfen den Turm in jeder Reihe, daneben wäre Platz,
    # drei 3 × 3 passen in keiner Reihe auf die Platte
    assert drucken.turm_warnung([_turm_bin(2, 4), _turm_bin(4, 4)], dr.H2D_EIN).startswith("Die Teile liegen in Bambu Studio")
    assert drucken.turm_warnung([_turm_bin(3, 3)] * 3, dr.H2D_EIN).startswith("Neben den Teilen ist kein Platz")


def test_turm_schwellen_je_drucker():
    """Durchlauf 1 bis 7 Einheiten je Richtung (ohne Überstand): D = gedreht frei, V = verschieben, K = kein Platz."""
    def tabelle(drucker):
        zeilen = []
        for b in range(1, 8):
            z = ""
            for t in range(1, 8):
                a = drucken.anordnung([_turm_bin(b, t)], drucker.turm_mm, drucker.bereich_mm)
                z += {"frei": "D" if a.lagen[0][2] else ".", "verschieben": "V", "kein_platz": "K"}[a.turm]
            zeilen.append(z)
        return zeilen
    assert tabelle(dr.H2D_EIN) == [".......", "...DDDD", "...DDDD", "...VVVV", "...VVVV", "...VVKK", "...VVKK"]
    assert tabelle(dr.BAMBU_H3C) == [".......", ".......", ".......", "...VVVV", "...VVVV", "...VVKK", "...VVKK"]


def test_turm_nur_bambu_mit_zwei_filamenten_sonst_wie_bisher():
    """Prusa, einfarbige Objekte und Drucker ohne Rechteck behalten die Reihe ab (0, 0) und bekommen keinen Hinweis."""
    farbig = [_obj("7x7", 293.5, 293.5, x0=5.0, y0=-3.0), _obj("B", 40.0, 40.0, x0=0.0, y0=0.0)]
    einfarbig = [_turm_bin(7, 7, farbig=False)]
    assert drucken.turm_fuer(farbig, dr.PRUSA_MK3S) is None and drucken.turm_fuer(einfarbig, dr.H2D_EIN) is None
    assert drucken.turm_fuer(farbig, replace(dr.H2D_EIN, turm_mm=None)) is None
    assert drucken.turm_fuer(farbig, None) is None and drucken.turm_fuer(farbig, dr.BAMBU_H3C) == dr.TURM_H3C
    for objekte, drucker in ((farbig, dr.PRUSA_MK3S), (einfarbig, dr.H2D_EIN)):
        assert drucken.turm_warnung(objekte, drucker) is None
    a = drucken.anordnung(farbig, None)
    assert a.frei and a.lagen == [(-5.0, 3.0, False), (293.5 + drucken.OBJEKT_ABSTAND_MM, 0.0, False)]


def _transformen(pfad: Path) -> list[list[float]]:
    return [[float(v) for v in re.search(r'transform="([^"]+)"', i).group(1).split()] for i in _items(pfad)]


def test_turm_3mf_legt_mitte_auf_null_und_dreht(tmp_path):
    """Echte 3MF für Bambu Studio: Ein zweifarbiges Objekt abseits des Ursprungs bekommt eine Verschiebung, die seine
    Mitte auf (0, 0) legt; ein 2 × 5 auf dem H2D zusätzlich die Drehung um 90°."""
    import manifold3d as m

    def koerper(b, t, x0, y0):
        return (m.Manifold.cube([b, t, 5]).translate([x0, y0, 0]),
                m.Manifold.cube([10, 10, 0.6]).translate([x0 + 5, y0 + 5, 5]))
    grund, farbe = koerper(293.5, 125.5, 100.0, 50.0)
    o = drucken.Objekt("A", [("Grundkörper", grund, None), ("Farbe", farbe, None)])
    assert drucken.objekte_fuer_drucker([o], tmp_path / "a.3mf", dr.BAMBU_H3C) is None
    (t,) = _transformen(tmp_path / "a.3mf")
    assert t[:9] == [1, 0, 0, 0, 1, 0, 0, 0, 1]
    assert (t[9], t[10]) == (pytest.approx(-(100 + 293.5 / 2), abs=0.01), pytest.approx(-(50 + 125.5 / 2), abs=0.01))
    grund, farbe = koerper(83.5, 209.5, 0.0, 0.0)
    o = drucken.Objekt("B", [("Grundkörper", grund, None), ("Farbe", farbe, None)])
    assert drucken.objekte_fuer_drucker([o], tmp_path / "b.3mf", dr.H2D_EIN) is None
    (t,) = _transformen(tmp_path / "b.3mf")
    assert t[:6] == [0, 1, 0, -1, 0, 0]
    # gedreht: (x, y) → (−y, x); Rahmen x −209,5…0, y 0…83,5, Mitte auf (0, 0)
    assert (t[9], t[10]) == (pytest.approx(209.5 / 2, abs=0.01), pytest.approx(-83.5 / 2, abs=0.01))


def test_turm_echter_einsatz_3mf_und_schnelldruck(tmp_path):
    """Ganzer Weg mit Geometrie: zweifarbiger Einsatz 7 × 3 auf dem H3C ohne Hinweis, 7 × 7 mit Hinweis, die Datei
    entsteht trotzdem; auf dem MK3S kein Hinweis; im Schnelldruck erst nach dem Schreiben."""
    bib = _bib()

    def farbig(breite, tiefe):
        e = Einsatz(name="Farbig", breite=breite, tiefe=tiefe, groesse_automatisch=False, lippe=False,
                    werkzeuge=[Platzierung("stab", -15.0, 6.0)], schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True)
        em.text_anlegen(e, bib, (15.0, -12.0), "AB")
        return e
    passt = drucken.einsatz_3mf_schreiben(farbig(7, 3), bib, dr.BAMBU_H3C, "Passt", tmp_path / "passt.3mf")
    assert passt.objekt.zweifarbig and passt.turm_hinweis is None
    assert not any("Reinigungsturm" in h for h in passt.hinweise)
    gross = drucken.einsatz_3mf_schreiben(farbig(7, 7), bib, dr.BAMBU_H3C, "Gross", tmp_path / "gross.3mf")
    assert gross.turm_hinweis == KEIN_PLATZ and KEIN_PLATZ in gross.hinweise
    assert (tmp_path / "gross.3mf").is_file()
    prusa = drucken.einsatz_3mf_schreiben(farbig(7, 7), bib, dr.PRUSA_MK3S, "Prusa", tmp_path / "prusa.3mf")
    assert prusa.turm_hinweis is None and not any("Reinigungsturm" in h for h in prusa.hinweise)
    erg = drucken.schnelldruck([drucken.Druckteil("Gross", farbig(7, 7), bib)], dr.H2D_EIN, tmp_path, JETZT)
    assert erg.pfad is not None and erg.pfad.is_file() and KEIN_PLATZ in erg.hinweise


def test_turm_hinweis_beim_export_im_designer(fenster, tmp_path, export_wahl):
    """Export als 3MF im Designer: zweifarbiger Einsatz 7 × 7 auf dem H2D, die Meldung nennt den Turm, die Datei
    entsteht."""
    from werkzeugkontur.gui import BEREICH_EINSATZ
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    a.hinzufuegen("stab")
    e = a.einsatz
    e.groesse_automatisch, e.breite, e.tiefe, e.lippe = False, 7, 7, False
    e.schrift, e.schrift_farbig = em.SCHRIFT_ERHABEN, True
    em.text_anlegen(e, a.bib, (15.0, -12.0), "AB")
    assert a.drucker.name == dr.H2D_EIN.name
    export_wahl(tmp_path / "Export" / "gross", formate={"3mf"}, optionen={"slicer": False})
    pfade = a.exportieren()
    assert (tmp_path / "Export" / "gross.3mf").is_file() and pfade
    assert KEIN_PLATZ in a.letzte_meldung
