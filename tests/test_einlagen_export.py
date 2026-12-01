# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 131 Spur C: Einlagen und Labels in eigener Datei `<name>_einlagen.<format>` (S102), „Im Slicer öffnen“ für
beide Dateien nacheinander, Farbwechsel der Labels. Die meisten Tests ersetzen `einlage.einlagen_objekte` (Spur A)
durch Quader in derselben Form; `test_echter_einsatz_*` bauen ohne Ersatz."""

import os
import re
import zipfile
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m
import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import drucken
from werkzeugkontur import einlage
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import drucker as dr
from werkzeugkontur import gui_exportdialog as ged
from werkzeugkontur import netzdatei as nd
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

KERN = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
PLATTE_MM = 1.2                      # S101: Label-Platte 1,2 mm, Schrift darüber


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib() -> dict:
    return {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab")}


def _einsatz(name="Stab") -> Einsatz:
    return Einsatz(name=name, breite=2, tiefe=1, groesse_automatisch=False, lippe=False,
                   werkzeuge=[Platzierung("stab", -15.0, 6.0)])


def _platzhalter(einlagen=1, labels=1, schrift=True):
    """Einlagen (ein Quader 0,6 mm) und Labels (Platte 1,2 mm, Schrift 0,4 mm darüber) in der Form von
    `einlage.einlagen_objekte`: zweifarbig Platte und Schrift als Teile, sonst vereinigt mit Farbwechsel."""
    def einlagen_objekte(_einsatz, _eintraege, zweifarbig=True, koerper=None, brep=False):
        erg = []
        for i in range(einlagen):
            name = f"Einlage {i + 1}"
            erg.append(drucken.Objekt(name, [(name, m.Manifold.cube([20, 15, 0.6]), nd.FARBE_ZWEITE)],
                                      art=drucken.ART_EINLAGE))
        for i in range(labels):
            name = f"Label {i + 1}"
            platte = m.Manifold.cube([30, 10, PLATTE_MM])
            text = m.Manifold.cube([20, 5, 0.4]).translate([5, 2.5, PLATTE_MM]) if schrift else None
            if zweifarbig and text is not None:
                erg.append(drucken.Objekt(name, [(nd.TEIL_GRUND, platte, nd.FARBE_GRUND),
                                                 (nd.TEIL_FARBE, text, nd.FARBE_ZWEITE)], art=drucken.ART_LABEL))
            else:
                o = drucken.Objekt(name, [(name, platte if text is None else platte + text, None)],
                                   art=drucken.ART_LABEL)
                if text is not None:
                    o.farbwechsel_mm = drucken.farbwechsel_hoehe(em.LABEL_DICKE_MM)
                erg.append(o)
        return erg
    return einlagen_objekte


@pytest.fixture
def einlagen(monkeypatch):
    """`einlagen(n_einlagen, n_labels, schrift=True)` setzt die Platzhalter als `einlage.einlagen_objekte`."""
    def setzen(einlagen_=1, labels=1, schrift=True):
        monkeypatch.setattr(einlage, "einlagen_objekte", _platzhalter(einlagen_, labels, schrift))
        monkeypatch.setattr(einlage, "hat_einlagen", lambda _e, _b=None: True)
    return setzen


def _items(pfad: Path) -> list:
    with zipfile.ZipFile(pfad) as z:
        wurzel = __import__("xml.etree.ElementTree", fromlist=["x"]).fromstring(z.read("3D/3dmodel.model"))
    return list(wurzel.iter(f"{KERN}item"))


def _namen(pfad: Path) -> list[str]:
    text = zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8")
    return re.findall(r'<object [^>]*name="([^"]+)"', text)


# ohne Qt

def test_ohne_einlage_und_label_keine_einlagen(tmp_path):
    """Ohne „Einlage separat“ und „Label separat“ gibt es keine Einlagen: alles bleibt wie bisher."""
    assert drucken.einlagen_objekte(_einsatz(), _bib()) == []
    assert not drucken.hat_einlagen(_einsatz(), _bib())
    assert drucken.einlagen_druck(_einsatz(), _bib(), dr.H2D_EIN) is None
    assert drucken.einlagen_step_schreiben(_einsatz(), _bib(), tmp_path / "x.step", dr.H2D_EIN) == (None, 0)


def test_einlagen_pfad():
    assert drucken.einlagen_pfad(Path("A/Ratsche 3x2x4.3mf")) == Path("A/Ratsche 3x2x4_einlagen.3mf")
    assert drucken.einlagen_pfad(Path("A/v1.5 Bin.stl")).name == "v1.5 Bin_einlagen.stl"


def test_zweifarbig_bambu_einlage_filament_2_label_beide(tmp_path, einlagen):
    """Zweifarbiger Drucker: die Einlage ganz in Filament 2, das Label Platte 1 und Schrift 2; kein Farbwechsel."""
    einlagen(1, 1)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.H2D_EIN)
    assert [o.name for o in d.objekte] == ["Einlage 1", "Label 1"] and d.labels == 1
    assert d.farbwechsel_mm is None and d.hinweise == []
    pfad = tmp_path / "Stab_einlagen.3mf"
    drucken.einlagen_3mf_schreiben(d, pfad, dr.H2D_EIN)
    assert nd.bambu_teile(pfad) == [("Einlage 1", [("Einlage 1", 2)]),
                                    ("Label 1", [(nd.teilname_anzeige(nd.TEIL_GRUND), 1),
                                                 (nd.teilname_anzeige(nd.TEIL_FARBE), 2)])]
    assert drucken.farbwechsel_lesen(pfad) == []


def test_nur_einlagen_bambu_mit_filament_2(tmp_path, einlagen):
    """Auch ohne mehrteiliges Objekt steht das Filament in model_settings.config (sonst druckte Bambu Studio die
    Einlage in Filament 1)."""
    einlagen(2, 0)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.H2D_EIN)
    pfad = tmp_path / "e.3mf"
    assert drucken.einlagen_3mf_schreiben(d, pfad, dr.H2D_EIN) == []          # ein Filament: kein Turm, kein Hinweis
    assert nd.bambu_teile(pfad) == [("Einlage 1", [("Einlage 1", 2)]), ("Einlage 2", [("Einlage 2", 2)])]


def test_einfarbig_prusa_farbwechsel_auf_plattenhoehe(tmp_path, einlagen):
    """MK3S: Label einfarbig in einem Teil, Farbwechsel M600 eine Schicht über der Platte (1,2 → 1,4 mm), Hinweis,
    dass Einlagen daneben in der Farbe vor dem Wechsel drucken."""
    einlagen(1, 2)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.PRUSA_MK3S)
    assert d.farbwechsel_mm == pytest.approx(1.4)
    assert d.hinweise[0] == "Labels: Farbwechsel M600 bei 1,4 mm (erste Schicht über der Oberkante)."
    assert any("vor dem Farbwechsel" in h for h in d.hinweise)
    pfad = tmp_path / "e.3mf"
    drucken.einlagen_3mf_schreiben(d, pfad, dr.PRUSA_MK3S)
    assert drucken.farbwechsel_lesen(pfad) == [pytest.approx(1.4)]
    assert nd.bambu_teile(pfad) == []                                          # PrusaSlicer-Variante
    assert _namen(pfad).count("Label 1") == 1 and "Einlage 1" in _namen(pfad)


def test_einfarbig_nur_labels_ohne_mischhinweis(einlagen):
    einlagen(0, 1)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.PRUSA_MK3S)
    assert d.farbwechsel_mm == pytest.approx(1.4) and len(d.hinweise) == 1


def test_einfarbig_bambu_alles_filament_1_wechsel_von_hand(tmp_path, einlagen):
    einlagen(1, 1)
    einfarbig = replace(dr.H2D_EIN, zweifarbig=False)
    d = drucken.einlagen_druck(_einsatz(), _bib(), einfarbig)
    pfad = tmp_path / "e.3mf"
    drucken.einlagen_3mf_schreiben(d, pfad, einfarbig)
    assert nd.bambu_teile(pfad) == []                  # alles Filament 1, einteilig: keine model_settings.config
    assert drucken.farbwechsel_lesen(pfad) == []
    assert d.hinweise[0] == "Labels: In Bambu Studio den Filamentwechsel bei 1,4 mm (erste Schicht über der " \
                            "Oberkante) von Hand setzen."


def test_viele_einlagen_in_reihen_innerhalb_des_betts(tmp_path, einlagen):
    """Ohne Turm (MK3S) brechen die Teile in Reihen um, keine Reihe breiter als das Bett."""
    einlagen(25, 0)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.PRUSA_MK3S)
    pfad = tmp_path / "e.3mf"
    drucken.einlagen_3mf_schreiben(d, pfad, dr.PRUSA_MK3S)
    lagen = [(i.get("transform") or "1 0 0 0 1 0 0 0 1 0 0 0").split() for i in _items(pfad)]
    xs = [float(t[9]) for t in lagen]
    ys = {float(t[10]) for t in lagen}
    assert len(xs) == 25 and max(xs) + 20 <= dr.PRUSA_MK3S.bett.breite_mm + 1e-6 and len(ys) > 1


def test_mit_turm_in_reihen_im_bereich_und_turm_frei(einlagen):
    """H2D mit Label (zwei Filamente, Turm): auch viele Teile liegen in Reihen im Bereich der Düsen, das Turmrechteck
    bleibt frei."""
    einlagen(30, 1)
    drucker = dr.H2D_EIN
    d = drucken.einlagen_druck(_einsatz(), _bib(), drucker)
    turm = drucken.turm_fuer(d.objekte, drucker)
    assert turm is not None
    x0, y0, x1, y1 = drucker.bereich_mm
    lage = drucken.anordnung(d.objekte, turm, drucker.bereich_mm, x1 - x0)
    assert lage.frei
    sperre = drucken._sperre(turm)
    for o, (dx, dy, gedreht) in zip(d.objekte, lage.lagen):
        r = drucken._rahmen_2d(o)
        r = drucken._gedreht(r) if gedreht else r
        f = (r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy)
        assert x0 - 1e-6 <= f[0] and f[2] <= x1 + 1e-6 and y0 - 1e-6 <= f[1] and f[3] <= y1 + 1e-6
        assert not drucken._ueberlappt(f, sperre)


def test_stl_alle_teile_in_einer_datei(tmp_path, einlagen):
    einlagen(2, 1)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.PRUSA_MK3S)
    pfad = drucken.einlagen_stl_schreiben(d.objekte, tmp_path / "Stab_einlagen.stl", dr.PRUSA_MK3S)
    dreiecke, _n = nd.stl_lesen(pfad)
    assert len(dreiecke) == 2 * 12 + len(nd.netz_von(m.Manifold.cube([30, 10, 1.2]) + m.Manifold.cube(
        [20, 5, 0.4]).translate([5, 2.5, 1.2]))[1])                           # zwei Quader, ein vereinigtes Label
    assert dreiecke[:, :, 0].min() >= -1e-6 and dreiecke[:, :, 0].max() < 3 * 30 + 3 * drucken.OBJEKT_ABSTAND_MM


def test_step_aus_brep_koerpern(tmp_path, monkeypatch):
    import build123d as bd

    def brep(_e, _b, zweifarbig=True, koerper=None, brep=False, einfarbig=False):
        assert brep and zweifarbig and einfarbig      # STEP einfarbig wie der zweifarbige Bin (Block 135)
        return [drucken.Objekt("Einlage 1", [("Einlage 1", bd.Box(20, 15, 0.6), None)], art=drucken.ART_EINLAGE),
                drucken.Objekt("Label 1", [(nd.TEIL_GRUND, bd.Box(30, 10, 1.2), None),
                                           (nd.TEIL_FARBE, bd.Pos(0, 0, 0.8) * bd.Box(20, 5, 0.4), None)],
                               art=drucken.ART_LABEL)]
    monkeypatch.setattr(einlage, "einlagen_objekte", brep)
    pfad, n = drucken.einlagen_step_schreiben(_einsatz(), _bib(), tmp_path / "Stab_einlagen.step", dr.H2D_EIN)
    assert n == 2 and pfad.is_file() and b"ISO-10303-21" in pfad.read_bytes()[:100]
    zurueck = bd.import_step(str(pfad))
    assert len(zurueck.solids()) == 3


def test_slicer_nacheinander(tmp_path, monkeypatch, slicer_aufrufe):
    exe = tmp_path / "prusa-slicer.exe"
    exe.write_bytes(b"")
    drucker = replace(dr.PRUSA_MK3S, slicer_pfad=exe)
    a, b = tmp_path / "a.3mf", tmp_path / "a_einlagen.3mf"
    assert drucken.im_slicer_oeffnen(drucker, [a, b], nacheinander=True) is None
    assert slicer_aufrufe == [[str(exe), str(a)], [str(exe), str(b)]]
    # scheitert der erste Start, kommt kein zweiter
    aufrufe = []

    def kaputt(befehl):
        aufrufe.append(befehl)
        raise OSError("Zugriff verweigert")
    monkeypatch.setattr(drucken, "starten", kaputt)
    assert "Zugriff verweigert" in drucken.im_slicer_oeffnen(drucker, [a, b], nacheinander=True)
    assert len(aufrufe) == 1


def test_schnelldruck_zweite_datei(tmp_path, einlagen):
    einlagen(1, 1)
    erg = drucken.schnelldruck([drucken.Druckteil("Stab", _einsatz(), _bib())], dr.H2D_EIN, tmp_path)
    assert erg.fehler == [] and erg.pfad.is_file()
    assert erg.einlagen_pfad == erg.pfad.with_name(erg.pfad.stem + "_einlagen.3mf") and erg.einlagen_pfad.is_file()
    assert erg.dateien == [erg.pfad, erg.einlagen_pfad]
    assert _namen(erg.pfad) == ["Stab"] and len(_items(erg.einlagen_pfad)) == 2


def test_schnelldruck_ohne_einlagen_eine_datei(tmp_path):
    erg = drucken.schnelldruck([drucken.Druckteil("Stab", _einsatz(), _bib())], dr.H2D_EIN, tmp_path)
    assert erg.einlagen_pfad is None and erg.dateien == [erg.pfad]
    assert [p.name for p in erg.pfad.parent.iterdir()] == [erg.pfad.name]


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def slicer(tmp_path, monkeypatch):
    pfade = {}
    for art, datei in dr.SLICER_DATEI.items():
        pfade[art] = tmp_path / "Programme" / art / datei
        pfade[art].parent.mkdir(parents=True)
        pfade[art].write_bytes(b"")
    monkeypatch.setattr(dr, "slicer_suchen", lambda art: pfade.get(art))
    return pfade


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    from werkzeugkontur.gui import Hauptfenster
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(30, 12), "Messzeug", hoehe_mm=5.0, kennung="stab"))
    ab.Ablage(haupt)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(haupt)
    f.resize(1500, 900)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    f.druck_dienst.drucker_abfrage = lambda teile, parent: f.optionen.standard_drucker
    yield f
    f.close()


def test_export_zweite_datei_und_slicer_zweimal(fenster, slicer, slicer_aufrufe, tmp_path, export_wahl, einlagen):
    from werkzeugkontur.gui import BEREICH_EINSATZ
    einlagen(1, 1)
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.hinzufuegen("stab")
    aufrufe = []
    ziel = tmp_path / "Export" / "stab"
    export_wahl(ziel, formate={"stl", "3mf"}, optionen={"slicer": True}, aufrufe=aufrufe)
    pfade = a.exportieren()
    assert aufrufe[0]["dateien"] is ged.einsatz_dateien
    assert [p.name for p in pfade] == ["stab.stl", "stab_einlagen.stl", "stab.3mf", "stab_einlagen.3mf"]
    assert all(p.is_file() for p in pfade)
    exe = str(slicer[f.optionen.standard_drucker.slicer])
    assert slicer_aufrufe == [[exe, str(ziel.with_suffix(".3mf"))], [exe, str(ziel.parent / "stab_einlagen.3mf")]]
    assert "Einlagen und Labels (2 Teile) in eigener Datei: stab_einlagen.stl, stab_einlagen.3mf" in a.letzte_meldung


def test_export_ohne_einlagen_unveraendert(fenster, slicer, slicer_aufrufe, tmp_path, export_wahl):
    from werkzeugkontur.gui import BEREICH_EINSATZ
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.hinzufuegen("stab")
    aufrufe = []
    export_wahl(tmp_path / "Export" / "stab", formate={"stl", "3mf"}, optionen={"slicer": True}, aufrufe=aufrufe)
    pfade = a.exportieren()
    assert "dateien" not in aufrufe[0]
    assert [p.name for p in pfade] == ["stab.stl", "stab.3mf"] and len(slicer_aufrufe) == 1
    assert "Einlagen" not in a.letzte_meldung


def test_drucken_oeffnet_beide_dateien(fenster, slicer, slicer_aufrufe, einlagen):
    from werkzeugkontur.gui import BEREICH_EINSATZ
    einlagen(1, 0)
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.hinzufuegen("stab")
    erg = a.drucken()
    exe = str(slicer[f.optionen.standard_drucker.slicer])
    assert slicer_aufrufe == [[exe, str(erg.pfad)], [exe, str(erg.einlagen_pfad)]]
    assert "Einlagen und Labels (1 Teil) in eigener Datei" in f.druck_dienst.letzte_meldung


def test_dialog_zeigt_einlagen_dateien(app, tmp_path):
    (tmp_path / "Bin_einlagen.3mf").write_bytes(b"")
    d = ged.ExportDialog(None, "Export", ged.FORMATE_EINSATZ, tmp_path / "Bin", ged.OPTIONEN_EINSATZ,
                         dateien=ged.einsatz_dateien, formate_start={"stl", "3mf", "dxf"})
    assert [p.name for p in d.dateien()] == ["Bin.stl", "Bin_einlagen.stl", "Bin.3mf", "Bin_einlagen.3mf", "Bin.dxf"]
    assert "Bin_einlagen.3mf" in d.label_dateien.text() and "Bin_einlagen.3mf" in d.label_warnung.text()
    d.deleteLater()


# Nacharbeit nach der Prüfung (Fable): Fehler behalten den Bin, Körper einmal, Druckauftrag, Bereich, PrusaSlicer

def _kaputt(*_a, **_k):
    raise RuntimeError("Einlage kaputt")


def test_schnelldruck_fehler_der_einlagen_behaelt_den_bin(tmp_path, monkeypatch):
    monkeypatch.setattr(einlage, "einlagen_objekte", _kaputt)
    erg = drucken.schnelldruck([drucken.Druckteil("Stab", _einsatz(), _bib())], dr.H2D_EIN, tmp_path)
    assert erg.pfad.is_file() and erg.einlagen_pfad is None and erg.objekte == 1
    assert erg.fehler == ["Stab: Einlagen und Labels nicht geschrieben: Einlage kaputt"]


def test_koerper_wird_durchgereicht(tmp_path, monkeypatch):
    """Der Bin wird mit Einlagen gebaut und als `koerper` an `einlage.einlagen_objekte` gegeben (kein zweiter Bau)."""
    gesehen = []
    bauen = _platzhalter(1, 0)

    def mit_koerper(einsatz, eintraege, zweifarbig=True, koerper=None, brep=False):
        gesehen.append(koerper)
        return bauen(einsatz, eintraege, zweifarbig, koerper, brep)
    monkeypatch.setattr(einlage, "einlagen_objekte", mit_koerper)
    monkeypatch.setattr(einlage, "hat_einlagen", lambda _e, _b=None: True)
    erg = drucken.schnelldruck([drucken.Druckteil("Stab", _einsatz(), _bib())], dr.H2D_EIN, tmp_path)
    assert erg.einlagen_pfad.is_file() and len(gesehen) == 1 and hasattr(gesehen[0], "einlagen")


def test_gruppe_zu_gross_meldet_breite_und_tiefe(tmp_path, monkeypatch):
    """Passt der Rahmen aller Teile nicht in den Bereich der Düsen (hier in der Tiefe), sagt ein Hinweis das; sonst
    bleiben alle Teile auch in y im Bett."""
    def gross(_e, _b, zweifarbig=True, koerper=None, brep=False, n=10):
        return [drucken.Objekt(f"E{i}", [(f"E{i}", m.Manifold.cube([110, 60, 0.6]), None)], art=drucken.ART_EINLAGE)
                for i in range(n)]
    monkeypatch.setattr(einlage, "einlagen_objekte", gross)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.PRUSA_MK3S)
    hinweise = drucken.einlagen_3mf_schreiben(d, tmp_path / "e.3mf", dr.PRUSA_MK3S)
    assert any("passen nicht auf Prusa MK3S" in h and "230 × 340 mm" in h for h in hinweise), hinweise
    monkeypatch.setattr(einlage, "einlagen_objekte", lambda *a, **k: gross(*a, **k)[:4])
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.PRUSA_MK3S)
    assert drucken.einlagen_3mf_schreiben(d, tmp_path / "f.3mf", dr.PRUSA_MK3S) == []
    lagen = [(i.get("transform") or "1 0 0 0 1 0 0 0 1 0 0 0").split() for i in _items(tmp_path / "f.3mf")]
    assert max(float(t[10]) for t in lagen) + 60 <= dr.PRUSA_MK3S.bett.tiefe_mm


def test_zweifarbiger_prusa_hinweis_extruder(einlagen):
    einlagen(1, 1)
    d = drucken.einlagen_druck(_einsatz(), _bib(), replace(dr.PRUSA_MK3S, zweifarbig=True))
    assert d.hinweise == ["In PrusaSlicer die Einlagen und die Schrift der Labels dem zweiten Extruder zuweisen."]
    assert drucken.einlagen_druck(_einsatz(), _bib(), dr.H2D_EIN).hinweise == []


def test_druckauftrag_schreibt_einlagen_datei(tmp_path, einlagen):
    from werkzeugkontur import schubladen as sb
    from werkzeugkontur import stueckliste as st
    from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE
    einlagen(1, 1)
    a = ab.Ablage(tmp_path / "Haupt")
    e = _einsatz("Fach")
    e.kennung = "fach"
    ab.json_schreiben(e.nach_json(), a.einsaetze / "Fach.json")
    s = sb.Schublade("s1", "Werkstatt", 1, 2)
    s.einsaetze = [sb.Posten("fach", 2)]
    stl = st.erstellen([(s, None)], H2D_EINE_DUESE, ab.einsaetze(a), _bib())
    erg = st.druckauftrag_schreiben(stl, tmp_path / "A", _bib(), H2D_EINE_DUESE, "3mf", drucker=dr.H2D_EIN)
    namen = [p.name for p in erg.pfade if p.suffix == ".3mf"]
    assert len(namen) == 2 and namen[1] == namen[0].replace(".3mf", "_einlagen.3mf"), (namen, erg.fehler)
    assert all(p.is_file() for p in erg.pfade)


def test_druckauftrag_fehler_der_einlagen_behaelt_den_bin(tmp_path, monkeypatch):
    from werkzeugkontur import schubladen as sb
    from werkzeugkontur import stueckliste as st
    from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE
    monkeypatch.setattr(einlage, "einlagen_objekte", _kaputt)
    a = ab.Ablage(tmp_path / "Haupt")
    e = _einsatz("Fach")
    e.kennung = "fach"
    ab.json_schreiben(e.nach_json(), a.einsaetze / "Fach.json")
    s = sb.Schublade("s1", "Werkstatt", 1, 2)
    s.einsaetze = [sb.Posten("fach", 1)]
    stl = st.erstellen([(s, None)], H2D_EINE_DUESE, ab.einsaetze(a), _bib())
    erg = st.druckauftrag_schreiben(stl, tmp_path / "A", _bib(), H2D_EINE_DUESE, "3mf", drucker=dr.H2D_EIN)
    assert len([p for p in erg.pfade if p.suffix == ".3mf"]) == 1, (erg.pfade, erg.fehler)
    assert "Fach: Einlagen und Labels nicht geschrieben: Einlage kaputt" in erg.fehler


def test_export_fehler_der_einlagen_behaelt_bin_und_slicer(fenster, slicer, slicer_aufrufe, tmp_path, export_wahl,
                                                          monkeypatch):
    from werkzeugkontur.gui import BEREICH_EINSATZ
    monkeypatch.setattr(einlage, "einlagen_objekte", _kaputt)
    monkeypatch.setattr(einlage, "hat_einlagen", lambda _e, _b=None: True)
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.hinzufuegen("stab")
    export_wahl(tmp_path / "Export" / "stab", formate={"stl", "3mf", "dxf"}, optionen={"slicer": True})
    pfade = a.exportieren()
    assert [p.name for p in pfade] == ["stab.stl", "stab.3mf", "stab.dxf"]
    assert len(slicer_aufrufe) == 1
    assert "Einlagen und Labels nicht geschrieben: Einlage kaputt." in a.letzte_meldung


def test_einlagen_step_im_hintergrund(fenster, tmp_path, monkeypatch):
    """Die STEP der Einlagen rechnet ein eigener Faden; die Datei kommt erst nach dem Ende an ihren Platz."""
    import build123d as bd
    monkeypatch.setattr(einlage, "einlagen_objekte", lambda *_a, **_k: [
        drucken.Objekt("E", [("E", bd.Box(10, 10, 1), None)], art=drucken.ART_EINLAGE)])
    a = fenster.einsatz_ansicht
    ziel = tmp_path / "x_einlagen.step"
    assert a._einlagen_step_dialog(_einsatz(), _bib(), ziel) == (ziel, 1) and ziel.is_file()
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []
    monkeypatch.setattr(einlage, "einlagen_objekte", _kaputt)
    with pytest.raises(RuntimeError):
        a._einlagen_step_dialog(_einsatz(), _bib(), tmp_path / "y.step")
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []


# Teil 2 (nach dem Merge von Spur A)

def test_label_ohne_schrift_bleibt_in_filament_1(tmp_path, einlagen):
    """Ein Label ohne Schrift ist ein Teil, aber keine Einlage: Filament 1, nicht 2."""
    einlagen(0, 1, schrift=False)
    d = drucken.einlagen_druck(_einsatz(), _bib(), dr.H2D_EIN)
    pfad = tmp_path / "e.3mf"
    drucken.einlagen_3mf_schreiben(d, pfad, dr.H2D_EIN)
    assert d.objekte[0].art == drucken.ART_LABEL and nd.bambu_teile(pfad) == []      # alles Filament 1


def test_fuer_drucker_label_separat_laesst_schrift():
    """Mit „Label separat“ steht keine Schrift im Bin: kein Umstellen auf vertieft, kein Hinweis dazu."""
    e = replace(_einsatz(), schrift=em.SCHRIFT_ZWEIFARBIG, label_separat=True)
    neu, hinweise = drucken.fuer_drucker(e, dr.PRUSA_MK3S)
    assert neu.schrift == em.SCHRIFT_ZWEIFARBIG and not any("gefüllte Schrift" in h for h in hinweise)
    neu, hinweise = drucken.fuer_drucker(replace(e, label_separat=False), dr.PRUSA_MK3S)
    assert neu.schrift == em.SCHRIFT_VERTIEFT and any("gefüllte Schrift" in h for h in hinweise)


def _echt():
    """Echter Einsatz mit „Einlage separat“ (Farbschicht unter der Werkzeugtasche) und einem Label."""
    bib = _bib()
    e = _einsatz()
    e.bodenart = em.BODEN_EINLAGE
    e.label_separat = True
    em.text_anlegen(e, bib, (15.0, -12.0), "AB")
    return e, bib


def test_echter_einsatz_zweifarbig_bambu(tmp_path):
    e, bib = _echt()
    assert drucken.hat_einlagen(e, bib)
    erg = drucken.schnelldruck([drucken.Druckteil("Echt", e, bib)], dr.H2D_EIN, tmp_path)
    assert erg.fehler == [] and erg.einlagen_pfad.is_file()
    arten = sorted(o.art for o in erg.einlagen.objekte)
    assert arten == [drucken.ART_EINLAGE, drucken.ART_LABEL]
    teile = dict(nd.bambu_teile(erg.einlagen_pfad))
    einlage_name = next(o.name for o in erg.einlagen.objekte if o.art == drucken.ART_EINLAGE)
    label_name = next(o.name for o in erg.einlagen.objekte if o.art == drucken.ART_LABEL)
    assert [f for _t, f in teile[einlage_name]] == [2]
    assert [f for _t, f in teile[label_name]] == [1, 2]
    assert drucken.farbwechsel_lesen(erg.einlagen_pfad) == []


def test_echter_einsatz_einfarbig_prusa(tmp_path):
    e, bib = _echt()
    erg = drucken.schnelldruck([drucken.Druckteil("Echt", e, bib)], dr.PRUSA_MK3S, tmp_path)
    assert erg.einlagen_pfad.is_file()
    z = drucken.farbwechsel_hoehe(em.LABEL_DICKE_MM)
    assert drucken.farbwechsel_lesen(erg.einlagen_pfad) == [pytest.approx(z)]
    assert any(h.startswith("Labels: Farbwechsel M600") for h in erg.hinweise)
    assert any("vor dem Farbwechsel" in h for h in erg.hinweise)
    assert len(_items(erg.einlagen_pfad)) == 2
