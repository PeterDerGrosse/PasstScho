# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 71: Druckerliste mit MK3S, Farbwechsel M600 für einfarbige Drucker, Bettprüfung mit Teilungsvorschlag
(Lastenheft der Suite S35, S73, S80)."""

import json
import os
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import kacheln as ka
from werkzeugkontur import optionen as op
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.bibliothek import Eintrag, Katalogdaten
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

WERA = Katalogdaten("Wera", "05073660001", "Schraubendreher Kraftform Plus", "PH 2")


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib() -> dict:
    return {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab", katalog=WERA)}


def _einsatz(breite=2, werkzeuge=None, **kw) -> Einsatz:
    """Bin ohne Lippe, Stab 30 × 12 mm (Tasche etwa von x = −31 bis 1)."""
    kw.setdefault("lippe", False)
    if werkzeuge is None:
        werkzeuge = [Platzierung("stab", -15.0, 6.0)]
    return Einsatz(breite=breite, tiefe=1, groesse_automatisch=False, werkzeuge=werkzeuge, **kw)


# Drucker und Optionen

def test_vorgaben():
    assert [d.name for d in dr.VORGABEN] == ["Bambu Lab H2D, eine Düse", "Bambu Lab H2D, zwei Düsen", "Prusa MK3S",
                                            "Bambu Lab H3C"]
    h3c = dr.BAMBU_H3C
    assert (h3c.bett.breite_mm, h3c.bett.tiefe_mm, h3c.slicer, h3c.zweifarbig) == (330.0, 320.0, dr.SLICER_BAMBU, True)
    assert h3c.bett is em.H3C and h3c.anzeige == "Bambu Lab H3C" and dr.bett("Bambu Lab H3C", 330, 320) is em.H3C
    # Turmrechteck ab Plattenmitte (S94): H2D hinten rechts der Mitte, H3C vorne rechts, Prusa keins
    assert dr.H2D_EIN.turm_mm == dr.H2D_ZWEI.turm_mm == (42.4, 77.0, 76.0, 76.0)
    assert h3c.turm_mm == (82.0, -153.0, 76.0, 76.0) and dr.PRUSA_MK3S.turm_mm is None
    assert dr.H2D_EIN.bett is em.H2D_EINE_DUESE and dr.H2D_ZWEI.bett is em.H2D_ZWEI_DUESEN
    m = dr.PRUSA_MK3S
    assert (m.bett.breite_mm, m.bett.tiefe_mm, m.slicer, m.zweifarbig) == (250.0, 210.0, dr.SLICER_PRUSA, False)
    assert all(d.slicer == dr.SLICER_BAMBU and d.zweifarbig for d in (dr.H2D_EIN, dr.H2D_ZWEI))
    assert all(d.slicer_pfad is None and d.mindestmodul_mm == 1.0 for d in dr.VORGABEN)
    assert m.text == "Prusa MK3S · 250 × 210 mm · PrusaSlicer · einfarbig"
    o = op.Optionen(Path("x"))
    assert o.standard_drucker is dr.H2D_EIN and o.druckbett is em.H2D_EINE_DUESE and o.slicer_oeffnen


def test_speichern_und_laden(tmp_path):
    exe = tmp_path / "prusa-slicer.exe"
    exe.write_bytes(b"")
    eigen = dr.Drucker("Werkstatt-Prusa", dr.bett("Werkstatt-Prusa", 250, 220), dr.SLICER_PRUSA, False, exe, 0.8)
    n = len(dr.VORGABEN)
    o = op.Optionen(tmp_path, dr.VORGABEN + (eigen,), n, slicer_oeffnen=False)
    extra = {}
    op.schreiben(o, extra)
    assert extra["drucker_standard"] == "Werkstatt-Prusa" and extra["slicer_oeffnen"] is False
    assert extra["drucker"][n] == {"name": "Werkstatt-Prusa", "breite_mm": 250.0, "tiefe_mm": 220.0,
                                   "slicer": "prusaslicer", "zweifarbig": False, "mindestmodul_mm": 0.8,
                                   "turm_mm": None, "slicer_pfad": str(exe)}
    assert extra["drucker"][0]["turm_mm"] == [42.4, 77.0, 76.0, 76.0] and extra["drucker_vorgaben_stand"] == 2
    assert "slicer_pfad" not in extra["drucker"][0]                  # automatisch: kein Pfad gespeichert
    assert extra["druckbett"] == {"breite_mm": 250.0, "tiefe_mm": 220.0} and extra["mindestmodul_mm"] == 0.8
    neu, _ = op.laden(json.loads(json.dumps(extra)), tmp_path)
    assert neu.drucker == o.drucker and neu.standard == n and not neu.slicer_oeffnen
    assert neu.drucker[0].bett is em.H2D_EINE_DUESE and neu.mindestmodul_mm == 0.8
    assert neu.standard_drucker.programm() == exe
    # Unlesbares fällt weg, doppelte Namen auch; der Standard nach Namen
    extra["drucker"] += [{"name": ""}, {"name": "Werkstatt-Prusa", "breite_mm": 1, "tiefe_mm": 1}, "x"]
    extra["drucker_standard"] = "gibt es nicht"
    neu, _ = op.laden(extra, tmp_path)
    assert len(neu.drucker) == n + 1 and neu.standard == 0


def test_alte_einstellungen_werden_uebernommen(tmp_path):
    # Vorgabe wiedererkannt, altes Mindestmodul gilt für alle
    o, _ = op.laden({"druckbett": {"breite_mm": 300.0, "tiefe_mm": 320.0}, "mindestmodul_mm": 0.8}, tmp_path)
    assert o.drucker == tuple(replace(d, mindestmodul_mm=0.8) for d in dr.VORGABEN) and len(o.drucker) == 4
    assert o.standard == 1 and o.druckbett is em.H2D_ZWEI_DUESEN and o.mindestmodul_mm == 0.8
    # eigenes Maß: „Eigener Drucker“ kommt dazu und ist der Standard
    o, _ = op.laden({"druckbett": {"breite_mm": 250.0, "tiefe_mm": 250.0}}, tmp_path)
    assert len(o.drucker) == 5 and o.standard == 4
    d = o.standard_drucker
    assert (d.name, d.bett.breite_mm, d.bett.tiefe_mm, d.slicer, d.zweifarbig) == (
        dr.EIGENER_DRUCKER, 250.0, 250.0, dr.SLICER_BAMBU, True)
    # nichts oder Unlesbares: die Vorgaben, Standard H2D mit einer Düse
    assert op.laden({}, tmp_path)[0].drucker == dr.VORGABEN
    assert op.laden({"druckbett": {"breite_mm": "x"}, "drucker": "kaputt"}, tmp_path)[0].standard == 0
    # ist die Liste da, zählen die alten Schlüssel nicht mehr
    extra = {}
    op.schreiben(op.Optionen(tmp_path, standard=2), extra)
    extra["druckbett"] = {"breite_mm": 325.0, "tiefe_mm": 320.0}
    assert op.laden(extra, tmp_path)[0].standard_drucker == dr.PRUSA_MK3S


def test_mit_druckbett_und_mindestmodul():
    o = op.Optionen(Path("x"))
    assert o.mit_druckbett(em.MK3S).standard_drucker is dr.PRUSA_MK3S
    eigen = o.mit_druckbett(em.Druckbett("egal", 200, 180))
    assert eigen.standard == 0 and eigen.druckbett.name == dr.H2D_EIN.name
    assert (eigen.druckbett.breite_mm, eigen.druckbett.tiefe_mm) == (200, 180)
    assert o.mit_mindestmodul(5).mindestmodul_mm == 2.0 and o.mit_mindestmodul(0.9).drucker[1].mindestmodul_mm == 1.0


# Slicer suchen

class Schluessel:
    def __init__(self, werte=None, kinder=None):
        self.werte, self.kinder = werte or {}, kinder or {}

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False


class FalscheRegistry:
    """Nur so viel von `winreg`, wie `slicer_finden` braucht."""
    HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER = "HKLM", "HKCU"

    def __init__(self, baum):
        self.baum = baum

    def OpenKey(self, wurzel, pfad):                          # noqa: N802
        if isinstance(wurzel, Schluessel):
            if pfad in wurzel.kinder:
                return wurzel.kinder[pfad]
            raise OSError(pfad)
        if (wurzel, pfad) in self.baum:
            return self.baum[(wurzel, pfad)]
        raise OSError(pfad)

    def EnumKey(self, schluessel, i):                         # noqa: N802
        namen = list(schluessel.kinder)
        if i >= len(namen):
            raise OSError("Ende")
        return namen[i]

    def QueryValueEx(self, schluessel, name):                 # noqa: N802
        if name not in schluessel.werte:
            raise OSError(name)
        return schluessel.werte[name], 1


def test_slicer_an_ueblichen_orten(tmp_path):
    programme = tmp_path / "Programme"
    exe = programme / "Prusa3D" / "PrusaSlicer" / "prusa-slicer.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    bambu = programme / "Bambu Studio" / "bambu-studio.exe"
    bambu.parent.mkdir(parents=True)
    bambu.write_bytes(b"")
    assert dr.slicer_finden(dr.SLICER_PRUSA, orte=[tmp_path / "leer", programme], reg=None) == exe
    assert dr.slicer_finden(dr.SLICER_BAMBU, orte=[programme], reg=None) == bambu
    assert dr.slicer_finden(dr.SLICER_BAMBU, orte=[tmp_path / "leer"], reg=None) is None
    assert dr.slicer_finden("cura", orte=[programme], reg=None) is None


def test_slicer_aus_der_registry(tmp_path):
    ordner = tmp_path / "Woanders" / "PrusaSlicer"
    ordner.mkdir(parents=True)
    (ordner / "prusa-slicer.exe").write_bytes(b"")
    bambu = tmp_path / "BS" / "bambu-studio.exe"
    bambu.parent.mkdir()
    bambu.write_bytes(b"")
    uninstall = Schluessel(kinder={
        "Treiber": Schluessel({"DisplayName": "Windows-Treiberpaket - Prusa Research s.r.o. MK3",
                               "DisplayIcon": str(ordner / "prusa-slicer.exe")}),
        "PS": Schluessel({"DisplayName": "PrusaSlicer", "InstallLocation": str(ordner) + "\\"}),
    })
    app_paths = Schluessel({"": f'"{bambu}"'})
    reg = FalscheRegistry({
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"): uninstall,
        ("HKCU", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\bambu-studio.exe"): app_paths,
    })
    assert dr.slicer_finden(dr.SLICER_PRUSA, orte=[], reg=reg) == ordner / "prusa-slicer.exe"
    assert dr.slicer_finden(dr.SLICER_BAMBU, orte=[], reg=reg) == bambu
    # nur der Treiber: kein Fund
    nur_treiber = FalscheRegistry({("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"):
                                   Schluessel(kinder={"Treiber": uninstall.kinder["Treiber"]})})
    assert dr.slicer_finden(dr.SLICER_PRUSA, orte=[], reg=nur_treiber) is None


def test_programm_gewaehlt_oder_automatisch(tmp_path, monkeypatch):
    exe = tmp_path / "bambu-studio.exe"
    exe.write_bytes(b"")
    assert replace(dr.H2D_EIN, slicer_pfad=exe).programm() == exe
    assert replace(dr.H2D_EIN, slicer_pfad=tmp_path / "fehlt.exe").programm() is None
    assert dr.H2D_EIN.programm() is None                             # conftest: Suche findet nichts
    monkeypatch.setattr(dr, "slicer_suchen", lambda slicer: exe if slicer == dr.SLICER_BAMBU else None)
    assert dr.H2D_EIN.programm() == exe and dr.PRUSA_MK3S.programm() is None


# Einfarbiger Drucker (S80)

def test_fuer_drucker():
    e = _einsatz(schrift=em.SCHRIFT_ZWEIFARBIG, boden_farbig=True)
    gleich, hinweise = drucken.fuer_drucker(e, dr.H2D_EIN)
    assert gleich is e and hinweise == []
    neu, hinweise = drucken.fuer_drucker(e, dr.PRUSA_MK3S)
    assert neu.schrift == em.SCHRIFT_VERTIEFT and not neu.boden_farbig and not neu.zweifarbig
    assert e.schrift == em.SCHRIFT_ZWEIFARBIG and e.boden_farbig            # der Einsatz bleibt
    assert len(hinweise) == 2 and "vertieft" in hinweise[1]
    assert e.schrift_tiefe_mm == em.SCHRIFT_TIEFE_MM and neu.schrift_tiefe_mm == em.SCHRIFT_TIEFE_ALT_MM   # sichtbar (Block 93)
    tief = _einsatz(schrift=em.SCHRIFT_ZWEIFARBIG, schrift_tiefe_mm=1.0)
    assert drucken.fuer_drucker(tief, dr.PRUSA_MK3S)[0].schrift_tiefe_mm == 1.0
    erhaben = _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True)
    assert drucken.fuer_drucker(erhaben, dr.PRUSA_MK3S)[0] is erhaben
    assert drucken.farbwechsel_noetig(erhaben, dr.PRUSA_MK3S) and not drucken.farbwechsel_noetig(erhaben, dr.H2D_EIN)


def test_farbwechsel_hoehe_und_xml():
    assert drucken.farbwechsel_hoehe(14.0) == 14.2
    assert drucken.farbwechsel_hoehe(21.1) == 21.4                     # erste Schicht ganz über der Oberkante
    assert drucken.farbwechsel_hoehe(21.04) == 21.2                    # bis Viertelschicht darüber gilt als darauf
    assert drucken.farbwechsel_hoehe(15.0, unten_mm=1.0) == 14.2
    wurzel = ET.fromstring(drucken.farbwechsel_xml(14.2))
    assert wurzel.tag == "custom_gcodes_per_print_z" and wurzel.get("bed_idx") == "0"
    code = wurzel.find("code")
    assert {k: code.get(k) for k in ("print_z", "type", "extruder", "gcode", "extra")} == {
        "print_z": "14.2", "type": "0", "extruder": "1", "gcode": "M600", "extra": ""}
    assert code.get("color").startswith("#") and wurzel.find("mode").get("value") == "SingleExtruder"


def _modell(pfad: Path) -> str:
    return zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8")


def _objektnamen(pfad: Path) -> list[str]:
    import re
    return re.findall(r'<object [^>]*name="([^"]+)"', _modell(pfad))


def test_m600_in_der_3mf_fuer_mk3s(tmp_path):
    from werkzeugkontur import gridfinity as g
    bib = _bib()
    e = _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True, boden_farbig=True)
    em.text_anlegen(e, bib, (15.0, -12.0), "AB")                      # auf der Oberfläche
    pfad = tmp_path / "Prüfung MK3S.3mf"                              # Umlaut im Pfad
    d = drucken.einsatz_3mf_schreiben(e, bib, dr.PRUSA_MK3S, "Prüfung", pfad)
    oben = d.koerper.schale.oberkante_mm
    assert oben == 14.0 and d.objekt.farbwechsel_mm == pytest.approx(14.2)
    assert drucken.farbwechsel_lesen(pfad) == [pytest.approx(14.2)]
    assert _objektnamen(pfad) == ["Prüfung"]                          # einteilig, vereinigt
    assert len(d.koerper.teil.solids()) == 1
    assert d.koerper.teil.bounding_box().max.Z == pytest.approx(oben + em.SCHRIFT_HOEHE_MM, abs=1e-3)
    assert any("ohne Farbschicht" in h for h in d.hinweise) and any("M600 bei 14,2 mm" in h for h in d.hinweise)
    with zipfile.ZipFile(pfad) as z:
        assert drucken.FARBWECHSEL_DATEI in z.namelist() and z.testzip() is None
    # derselbe Einsatz für den H2D: zwei Teile, kein Farbwechsel
    h2d = drucken.einsatz_3mf_schreiben(e, bib, dr.H2D_EIN, "H2D", tmp_path / "h2d.3mf")
    assert sorted(_objektnamen(tmp_path / "h2d.3mf")) == sorted(["H2D", g.TEIL_GRUND, g.TEIL_FARBE])
    assert h2d.objekt.farbwechsel_mm is None and drucken.farbwechsel_lesen(tmp_path / "h2d.3mf") == []
    # erhaben ohne zweite Farbe: kein Farbwechsel
    e.schrift_farbig = False
    ohne = drucken.einsatz_3mf_schreiben(e, bib, dr.PRUSA_MK3S, "ohne", tmp_path / "ohne.3mf")
    assert ohne.objekt.farbwechsel_mm is None and drucken.farbwechsel_lesen(tmp_path / "ohne.3mf") == []


def test_m600_mit_lippe_und_schrift_in_der_tasche(tmp_path):
    bib = _bib()
    e = _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True, lippe=True)
    em.text_anlegen(e, bib, (-15.0, 6.0), "AB")                       # im Taschenboden
    em.text_anlegen(e, bib, (15.0, -12.0), "AB")                      # auf der Oberfläche
    d = drucken.einsatz_3mf_schreiben(e, bib, dr.PRUSA_MK3S, "Lippe", tmp_path / "lippe.3mf")
    assert d.objekt.farbwechsel_mm == pytest.approx(14.2)
    assert any("Stapellippe" in h for h in d.hinweise) and any("Grundfarbe" in h for h in d.hinweise)
    # nur Schrift in der Tasche: kein Farbwechsel, ein Hinweis
    e2 = _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True)
    em.text_anlegen(e2, bib, (-15.0, 6.0), "AB")
    d2 = drucken.einsatz_3mf_schreiben(e2, bib, dr.PRUSA_MK3S, "Tasche", tmp_path / "tasche.3mf")
    assert d2.objekt.farbwechsel_mm is None and any("ohne Farbwechsel" in h for h in d2.hinweise)


# Bettprüfung und Teilung (S35)

def test_warnung_mit_teilungsvorschlag():
    bib = _bib()
    e = _einsatz(breite=7)                                            # 293,5 mm: zu breit für den MK3S
    assert drucken.einsatz_bett_warnung(e, bib, dr.H2D_EIN) is None
    text = drucken.einsatz_bett_warnung(e, bib, dr.PRUSA_MK3S)
    assert "passt nicht aufs Druckbett Prusa MK3S (250 × 210 mm)" in text
    # die Tasche liegt auf der Linie nach 3 Einheiten, die nächste zur Mitte ohne Tasche ist die nach 4
    assert "nach 4 von 7 Einheiten von links teilen (4 + 3)" in text and "trotzdem geschrieben" in text
    assert drucken.teilung_vorschlagen(e, bib, em.MK3S).startswith("an der Rasterlinie nach 4")
    # Taschen auf allen Linien, nach denen beide Teile passen
    voll = _einsatz(breite=7, werkzeuge=[Platzierung("stab", x, 6.0) for x in (-63.0, -15.0, 21.0, 63.0)])
    text = drucken.einsatz_bett_warnung(voll, bib, dr.PRUSA_MK3S)
    assert "Keine Rasterlinie ohne Tasche" in text
    # in der Tiefe: Teilung von vorne
    tief = Einsatz(breite=1, tiefe=7, groesse_automatisch=False, lippe=False)
    assert "Einheiten von vorne" in drucken.einsatz_bett_warnung(tief, bib, dr.PRUSA_MK3S)


def test_kacheln_nach_drucker():
    plan = sp.Plan(510, 335)
    h2d = ka.kachelung(plan, dr.H2D_EIN.bett)
    mk3s = ka.kachelung(plan, dr.PRUSA_MK3S.bett)
    assert len(mk3s.kacheln) > len(h2d.kacheln)
    assert all(dr.PRUSA_MK3S.bett.passt(k.rechteck.breite, k.rechteck.tiefe) for k in mk3s.kacheln)
    teil = drucken.Druckteil("Werkstatt", plan=plan, punkt=(10.0, 10.0))
    assert drucken.bett_warnung(teil, dr.PRUSA_MK3S) is None


def test_druckauftrag_mit_anderem_drucker_schneidet_neu(app, tmp_path, monkeypatch):
    from werkzeugkontur import gui_druckauftrag as gd
    from werkzeugkontur import stueckliste as st
    aufrufe = {}
    stl = st.Stueckliste("T", "P", [], [], [])
    stl2 = st.Stueckliste("T2", "P2", [], [], [])

    def schreiben(stl_neu, ordner, eintraege, bett, endung, fortschritt, drucker):
        aufrufe.update(stl=stl_neu, bett=bett, drucker=drucker)
        return st.Ergebnis()
    monkeypatch.setattr(st, "druckauftrag_schreiben", schreiben)
    monkeypatch.setattr(st, "schritte", lambda _s: 1)
    neu = []
    antwort = gd.ausfuehren(None, stl, tmp_path, {}, em.H2D_EINE_DUESE,
                            lambda v: (tmp_path / "A", "3mf", dr.PRUSA_MK3S), dr.H2D_EIN,
                            lambda bett: neu.append(bett) or stl2)
    assert neu == [em.MK3S] and aufrufe == {"stl": stl2, "bett": em.MK3S, "drucker": dr.PRUSA_MK3S}
    assert antwort[1].drucker is dr.PRUSA_MK3S
    # gleicher Drucker: keine neue Stückliste
    neu.clear()
    gd.ausfuehren(None, stl, tmp_path, {}, em.H2D_EINE_DUESE, lambda v: (tmp_path / "A", "3mf"), dr.H2D_EIN,
                  lambda bett: neu.append(bett))
    assert neu == [] and aufrufe["drucker"] is dr.H2D_EIN


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def franzoesisch(monkeypatch):
    """Zweite Sprache mit übersetzten Druckernamen (die echten Tabellen bleiben unberührt)."""
    from werkzeugkontur import sprache
    fr = {"drucker.vorgabe.h2d_eine_duese": "Bambu Lab H2D, une buse",
          "drucker.vorgabe.h2d_zwei_duesen": "Bambu Lab H2D, deux buses",
          "drucker.vorgabe.eigener_drucker": "Imprimante perso", "drucker.einfarbig": "monochrome"}
    monkeypatch.setitem(sprache._tabellen, "fr", fr)
    sprache.setzen("fr")
    yield
    sprache.setzen("de")


def test_vorgabenamen_sind_kennungen(app, tmp_path, franzoesisch):
    """Block 123: Die Namen der Vorgaben bleiben im Speicher und in den Einstellungen die deutschen Kennungen (alte
    Einstellungen gelten unverändert), angezeigt wird die Übersetzung. Unverändert gespeichert bleibt die Kennung."""
    from werkzeugkontur.gui_optionen import DruckerDialog, OptionenDialog
    o = op.Optionen(tmp_path)
    extra = {}
    op.schreiben(o, extra)
    assert extra["drucker_standard"] == "Bambu Lab H2D, eine Düse"
    assert [d["name"] for d in extra["drucker"]] == [x.name for x in dr.VORGABEN]
    assert dr.H2D_EIN.anzeige == "Bambu Lab H2D, une buse" and dr.PRUSA_MK3S.anzeige == "Prusa MK3S"
    assert dr.PRUSA_MK3S.text.startswith("Prusa MK3S · 250 × 210 mm") and dr.PRUSA_MK3S.text.endswith("monochrome")
    alt, _ = op.drucker_laden({"druckbett": {"breite_mm": 222, "tiefe_mm": 222}})
    assert alt[-1].name == dr.EIGENER_DRUCKER and alt[-1].anzeige == "Imprimante perso"
    d = OptionenDialog(o)
    assert d.liste_drucker.item(0).text().startswith("Bambu Lab H2D, une buse · ")
    # Hinzufügen: Vorschlag übersetzt; unverändert übernommen bleibt er die Kennung
    d.drucker_abfrage = lambda vorlage, andere: vorlage
    assert d.drucker_hinzufuegen() and d.ergebnis().drucker[-1].name == dr.EIGENER_DRUCKER
    assert d.liste_drucker.item(4).text().startswith("Imprimante perso · ")
    # Bearbeiten ohne neuen Namen: Kennung bleibt; übersetzter Name eines anderen gilt als doppelt
    dd = DruckerDialog(dr.H2D_EIN, [x.name for x in dr.VORGABEN[1:]], d)
    assert dd.feld_name.text() == "Bambu Lab H2D, une buse"
    assert dd.ergebnis().name == "Bambu Lab H2D, eine Düse" and dd.ergebnis().bett is em.H2D_EINE_DUESE
    dd.feld_name.setText("Bambu Lab H2D, deux buses")
    assert not dd.knoepfe.button(QDialogButtonBox.Ok).isEnabled()
    d.close()
    dd.close()


def test_review_druckernamen_kennung_und_anzeige(app, tmp_path, franzoesisch):
    """Review Spur A: Rückweg Anzeige → Kennung ohne Groß und Klein; der Bearbeiten-Dialog sperrt einen Drucker nie
    gegen sich selbst (auch wenn seine Anzeige einer anderen Kennung gleicht); gleiche Anzeigetexte in der
    Druckerwahl bleiben unterscheidbar."""
    from werkzeugkontur.gui_druckauftrag import eindeutige_texte
    from werkzeugkontur.gui_optionen import DruckerDialog, OptionenDialog
    assert dr.name_aus_anzeige("bambu lab h2d, UNE buse") == dr.H2D_EIN.name
    assert dr.name_aus_anzeige("Imprimante perso 2") == "Imprimante perso 2"
    # eigener Drucker heißt wie die Kennung einer Vorgabe, die anders angezeigt wird
    eigen = dr.PRUSA_MK3S.umbenannt("Bambu Lab H2D, une buse")
    d = OptionenDialog(op.Optionen(tmp_path))
    dd = DruckerDialog(eigen, [x.name for x in dr.VORGABEN], d)
    assert dd.knoepfe.button(QDialogButtonBox.Ok).isEnabled()
    dd.close()
    d.close()
    assert eindeutige_texte(["A", "B", "A", "A (2)"]) == ["A", "B", "A (3)", "A (2)"]
    texte = eindeutige_texte(["X · 1", "X · 1"])
    assert len(set(texte)) == 2 and texte.index(texte[1]) == 1


def test_dialog_druckerliste(app, tmp_path):
    from werkzeugkontur.gui_optionen import DruckerDialog, OptionenDialog
    d = OptionenDialog(op.Optionen(tmp_path))
    assert [d.liste_drucker.item(i).text().split(" · ")[0] for i in range(4)] == [x.name for x in dr.VORGABEN]
    assert "(Standard)" in d.liste_drucker.item(0).text() and not d.knopf_drucker_standard.isEnabled()
    assert "nicht gefunden" in d.label_drucker_slicer.text()
    # Hinzufügen: Vorlage ist der Standard mit freiem Namen
    vorlagen = []
    d.drucker_abfrage = lambda vorlage, andere: vorlagen.append((vorlage, andere)) or vorlage.umbenannt("Neu")
    assert d.drucker_hinzufuegen() and len(d.ergebnis().drucker) == 5
    assert vorlagen[0][0].name == dr.EIGENER_DRUCKER and vorlagen[0][1] == [x.name for x in dr.VORGABEN]
    assert d.liste_drucker.currentRow() == 4
    assert d.drucker_als_standard() and d.ergebnis().standard_drucker.name == "Neu"
    # den Standard löschen: der erste wird Standard
    assert d.drucker_loeschen() and d.ergebnis().standard == 0 and len(d.ergebnis().drucker) == 4
    for _ in range(3):
        assert d.drucker_loeschen(0)
    assert not d.drucker_loeschen(0) and len(d.ergebnis().drucker) == 1       # der letzte bleibt
    # Drucker-Dialog: Name Pflicht und eindeutig, Pfad wählen, automatisch
    exe = tmp_path / "prusa-slicer.exe"
    exe.write_bytes(b"")
    dd = DruckerDialog(dr.PRUSA_MK3S, ["Bambu Lab H2D, eine Düse"], d)
    assert dd.auswahl_slicer.currentData() == dr.SLICER_PRUSA and not dd.haken_zweifarbig.isChecked()
    dd.feld_name.setText("bambu lab h2d, eine düse")
    assert "schon" in dd.label_fehler.text() and not dd.knoepfe.button(QDialogButtonBox.Ok).isEnabled()
    dd.feld_name.setText("")
    assert not dd.knoepfe.button(QDialogButtonBox.Ok).isEnabled()
    dd.feld_name.setText("MK3S Keller")
    assert dd.knoepfe.button(QDialogButtonBox.Ok).isEnabled()
    dd.datei_abfrage = lambda start: exe
    assert dd.pfad_waehlen()
    dd.feld_breite.setValue(255)
    neu = dd.ergebnis()
    assert (neu.name, neu.bett.name, neu.bett.breite_mm, neu.slicer_pfad, neu.zweifarbig) == (
        "MK3S Keller", "MK3S Keller", 255.0, exe, False)
    dd.knopf_automatisch.click()
    assert dd.ergebnis().slicer_pfad is None and "nicht gefunden" in dd.label_pfad.text()
    dd.feld_pfad.setText(str(tmp_path / "fehlt.exe"))
    assert "gibt es nicht" in dd.label_pfad.text()
    d.close()


def test_prufbild_optionen(app, tmp_path):
    """Prüfbild der Seite Drucker (pruefung/block71_drucker.png), offscreen."""
    from werkzeugkontur.gui_optionen import OptionenDialog
    from werkzeugkontur.stil import stylesheet
    d = OptionenDialog(op.Optionen(tmp_path, standard=2), bereich="drucker")
    d.setStyleSheet(stylesheet())
    d.show()
    app.processEvents()
    bild = d.grab()
    assert not bild.isNull()
    ziel = Path(__file__).resolve().parent.parent / "pruefung" / "block71_drucker.png"
    if ziel.parent.is_dir():
        bild.save(str(ziel))
    d.close()


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    from werkzeugkontur.bibliothek import Bibliothek
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(30, 12), "Messzeug", hoehe_mm=5.0, kennung="stab", katalog=WERA))
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    yield f
    f.close()


def test_designer_bietet_nur_an_was_der_drucker_kann(fenster):
    f = fenster
    a = f.einsatz_ansicht
    assert a.drucker == dr.H2D_EIN
    gefuellt = a.auswahl_schrift.model().item(a.auswahl_schrift.findData(em.SCHRIFT_ZWEIFARBIG))
    assert gefuellt.isEnabled() and a.einsatz.schrift == em.SCHRIFT_ZWEIFARBIG
    a.eigenschaft_setzen("schrift", em.SCHRIFT_VERTIEFT)             # Vorgabe seit Block 91 ist zweifarbig: bliebe wählbar
    assert f.optionen_anwenden(replace(f.optionen, standard=2))
    assert a.drucker == dr.PRUSA_MK3S and a.druckbett is em.MK3S
    assert f.schublade_ansicht.druckbett is em.MK3S
    assert not gefuellt.isEnabled()
    a.eigenschaft_setzen("schrift", em.SCHRIFT_ERHABEN)
    a.eigenschaft_setzen("schrift_farbig", True)
    assert "Farbwechsel M600" in a.label_schrift_hinweis.text() and not a.label_schrift_hinweis.isHidden()
    # ein Einsatz mit Farbschicht (Laufzeitwert): der Hinweis erscheint
    a.einsatz.boden_farbig = True
    a._anzeigen()
    assert "ohne Farbschicht" in a.label_schrift_hinweis.text()


def test_mk3s_als_standard_neuer_einsatz_vertieft_und_ohne_farbboden(fenster):
    f = fenster
    a = f.einsatz_ansicht
    assert f.optionen_anwenden(replace(f.optionen, standard=2, boden_farbig=True))
    assert not a.einsatz.boden_farbig                                 # einfarbiger Drucker: Schalter ohne Wirkung
    assert em.Einsatz().schrift == em.SCHRIFT_VERTIEFT and em.Einsatz().schrift_tiefe_mm == em.SCHRIFT_TIEFE_ALT_MM
    assert not em.Einsatz().boden_farbig
    assert f.optionen_anwenden(replace(f.optionen, standard=0))
    assert a.einsatz.boden_farbig and em.Einsatz().schrift == em.SCHRIFT_ZWEIFARBIG


def test_export_fuer_mk3s_mit_farbwechsel(fenster, tmp_path, export_wahl):
    f = fenster
    a = f.einsatz_ansicht
    assert f.optionen_anwenden(replace(f.optionen, standard=2))
    a.hinzufuegen("stab")
    a.eigenschaft_setzen("lippe", False)
    a.eigenschaft_setzen("schrift", em.SCHRIFT_ERHABEN)
    a.eigenschaft_setzen("schrift_farbig", True)
    x0, y0, x1, y1 = a.einsatz.koerper_rahmen
    a.text_anlegen((x1 - 12.0, y0 + 8.0), "AB")
    export_wahl(tmp_path / "Export" / "mk3s")
    pfade = a.exportieren()
    dreimf = tmp_path / "Export" / "mk3s.3mf"
    assert dreimf in pfade
    hoehe = drucken.farbwechsel_lesen(dreimf)
    assert len(hoehe) == 1 and "Farbwechsel M600" in a.letzte_meldung


@pytest.mark.parametrize("standard", [2, 0])
def test_export_mit_eingedrueckten_magneten_hat_pause(fenster, tmp_path, export_wahl, standard):
    """Block 146: Der Einzel-Export schreibt die Pause M601 für PrusaSlicer auch ohne Farbwechsel; Bambu Studio liest
    sie nicht, dort nur der Hinweis."""
    from werkzeugkontur import gridmass as gm
    f = fenster
    a = f.einsatz_ansicht
    assert f.optionen_anwenden(replace(f.optionen, standard=standard))
    a.hinzufuegen("stab")
    a.einsatz.loecher = gm.Loecher(magnete=True, magnet_art=gm.MAGNET_EINGEDRUECKT)
    export_wahl(tmp_path / "Export" / "magnete")
    pfade = a.exportieren()
    dreimf = tmp_path / "Export" / "magnete.3mf"
    assert dreimf in pfade
    erwartet = [(3.2, "Magnete einlegen")] if a.drucker == dr.PRUSA_MK3S else []
    assert drucken.pausen_lesen(dreimf) == erwartet and drucken.farbwechsel_lesen(dreimf) == []
    assert "3,2" in a.letzte_meldung


# H3C und Reinigungsturm (S73, S94, Block 127)

def test_turm_serialisierung():
    """`turm_mm` steht immer in der Datei: Liste oder null (abgeschaltet). Fehlt es (vor Block 127), gilt die
    Vorgabe gleichen Namens; Unlesbares ergibt keins."""
    assert dr.Drucker.aus_dict(dr.BAMBU_H3C.nach_dict()) == dr.BAMBU_H3C
    aus = replace(dr.H2D_EIN, turm_mm=None)
    assert aus.nach_dict()["turm_mm"] is None and dr.Drucker.aus_dict(aus.nach_dict()).turm_mm is None
    eigen = replace(dr.PRUSA_MK3S.umbenannt("Werkstatt"), slicer=dr.SLICER_BAMBU, turm_mm=(10.0, -20.5, 40.0, 50.0))
    assert dr.Drucker.aus_dict(json.loads(json.dumps(eigen.nach_dict()))) == eigen
    alt = {k: v for k, v in dr.H2D_ZWEI.nach_dict().items() if k != "turm_mm"}
    assert dr.Drucker.aus_dict(alt).turm_mm == dr.TURM_H2D
    alt_h3c = {"name": "Bambu Lab H3C", "breite_mm": 330, "tiefe_mm": 320}
    assert dr.Drucker.aus_dict(alt_h3c).turm_mm == dr.TURM_H3C
    assert dr.Drucker.aus_dict({"name": "Eigen", "breite_mm": 300, "tiefe_mm": 300}).turm_mm is None
    # ohne Namen der Vorgabe: Bambu-Drucker nach dem Druckbett (S2 der Prüfung), PrusaSlicer nie
    for (b, t), erwartet in (((325, 320), dr.TURM_H2D), ((300, 320), dr.TURM_H2D), ((330, 320), dr.TURM_H3C)):
        assert dr.Drucker.aus_dict({"name": "Mein Bambu", "breite_mm": b, "tiefe_mm": t}).turm_mm == erwartet
        prusa = {"name": "Mein Prusa", "breite_mm": b, "tiefe_mm": t, "slicer": dr.SLICER_PRUSA}
        assert dr.Drucker.aus_dict(prusa).turm_mm is None
    # Platte in Bambu Studio: H2D 350 mm breit, sonst das Druckbett
    assert dr.H2D_EIN.platte_mm == dr.H2D_ZWEI.platte_mm == (350.0, 320.0)
    assert dr.BAMBU_H3C.platte_mm == (330.0, 320.0) and dr.PRUSA_MK3S.platte_mm == (250.0, 210.0)
    # erreichbarer Bereich ab Plattenmitte: H2D x 25…325 (beide Düsen; bei einer Düse ist offen, welche), H3C ganz
    assert dr.H2D_EIN.bereich_mm == dr.H2D_ZWEI.bereich_mm == (-150.0, -160.0, 150.0, 160.0)
    assert dr.BAMBU_H3C.bereich_mm == (-165.0, -160.0, 165.0, 160.0)
    assert dr.PRUSA_MK3S.bereich_mm == (-125.0, -105.0, 125.0, 105.0)
    for kaputt in ("x", [1, 2, 3], [1, 2, 0, 5], [1, "a", 3, 4], [float("nan"), 0, 1, 1]):
        assert dr.Drucker.aus_dict(dict(alt, turm_mm=kaputt)).turm_mm is None
    assert dr.turm([-900, 900, 1, 2]) == (-500.0, 500.0, 1.0, 2.0)


def test_turm_aus_profil_wie_bambu_studio():
    """Umrechnung der relativen Standardlage wie `PartPlate.cpp`: mal Plattenmaß, geklemmt auf 15 mm Rand, Hülle für
    Türme bis 60 mm samt 8 mm Brim, ab Plattenmitte."""
    x, y, b, t = dr.turm_aus_profil(350.0, 320.0, 0.644, 0.977)
    assert (x + 175, y + 160) == pytest.approx((0.644 * 350 - 8, 320 - 15 - 60 - 8))
    assert (x + b + 175, y + t + 160) == pytest.approx((0.644 * 350 + 60 + 8, 320 - 15 + 8))
    x, y, b, t = dr.turm_aus_profil(330.0, 320.0, 1.0, 0.0)
    assert (x + 165, y + 160, x + b + 165, y + t + 160) == pytest.approx((330 - 15 - 60 - 8, 15 - 8, 330 - 15 + 8, 15 + 60 + 8))


def test_h3c_kommt_einmal_in_gespeicherte_listen(tmp_path):
    """Eine Liste von vor Block 127 bekommt den H3C einmal angehängt; nach dem Speichern bleibt ein gelöschter H3C
    weg. Ein eigener Drucker gleichen Namens wird nicht verdoppelt."""
    alt = {"drucker": [d.nach_dict() for d in dr.VORGABEN[:3]], "drucker_standard": dr.PRUSA_MK3S.name}
    for d in alt["drucker"]:
        del d["turm_mm"]
    o, _ = op.laden(json.loads(json.dumps(alt)), tmp_path)
    assert o.drucker == dr.VORGABEN and o.standard_drucker == dr.PRUSA_MK3S
    extra = dict(alt)
    op.schreiben(o.mit_drucker(o.drucker[:3]), extra)                 # Nutzer löscht den H3C
    assert extra["drucker_vorgaben_stand"] == op.VORGABEN_STAND == 2
    neu, _ = op.laden(json.loads(json.dumps(extra)), tmp_path)
    assert [d.name for d in neu.drucker] == [d.name for d in dr.VORGABEN[:3]]
    eigen = dict(alt, drucker=alt["drucker"] + [{"name": "bambu lab h3c", "breite_mm": 300, "tiefe_mm": 300}])
    liste, _ = op.drucker_laden(eigen)
    assert len(liste) == 4 and liste[-1].name == "bambu lab h3c"
    kaputt, _ = op.drucker_laden(dict(alt, drucker_vorgaben_stand="zwei"))
    assert kaputt[-1] == dr.BAMBU_H3C
    for stand in (2.0, "2", 7):                                       # schon bekannt: nichts anhängen
        assert len(op.drucker_laden(dict(alt, drucker_vorgaben_stand=stand))[0]) == 3
    assert len(op.drucker_laden(dict(alt, drucker_vorgaben_stand=float("nan")))[0]) == 4


def test_druckerdialog_reinigungsturm(app, tmp_path):
    """Zeile „Reinigungsturm frei halten“: Haken mit vier Feldern, nur für Bambu Studio; ohne Haken kein Rechteck."""
    from werkzeugkontur.gui_optionen import DruckerDialog
    dd = DruckerDialog(dr.BAMBU_H3C, [])
    assert dd.haken_turm.isChecked() and [f.value() for f in dd.felder_turm] == list(dr.TURM_H3C)
    assert dd.ergebnis() == dr.BAMBU_H3C
    dd.felder_turm[0].setValue(12.5)
    assert dd.ergebnis().turm_mm == (12.5,) + dr.TURM_H3C[1:]
    dd.haken_turm.setChecked(False)
    assert dd.ergebnis().turm_mm is None and not dd.felder_turm[0].isEnabled()
    dd.close()
    dd = DruckerDialog(dr.PRUSA_MK3S, [])
    assert not dd.haken_turm.isChecked() and not dd.haken_turm.isEnabled() and dd.ergebnis().turm_mm is None
    dd.auswahl_slicer.setCurrentIndex(dd.auswahl_slicer.findData(dr.SLICER_BAMBU))
    assert dd.haken_turm.isEnabled() and not dd.felder_turm[0].isEnabled()
    dd.haken_turm.setChecked(True)
    assert dd.ergebnis().turm_mm == dr.TURM_H2D                       # ohne eigenes Rechteck die Werte des H2D
    dd.auswahl_slicer.setCurrentIndex(dd.auswahl_slicer.findData(dr.SLICER_PRUSA))
    assert dd.haken_turm.isChecked() and dd.ergebnis().turm_mm is None    # gilt nur für Bambu Studio
    dd.close()


def test_hinzufuegen_erbt_kein_turmrechteck(app, tmp_path):
    """„Hinzufügen …“: Die Vorlage hat das Turmrechteck der Bambu-Vorgabe zu ihrem Druckbett, nie ein eigenes des
    Standarddruckers."""
    from werkzeugkontur.gui_optionen import OptionenDialog
    eigen = replace(dr.H2D_EIN.umbenannt("Werkstatt"), turm_mm=(1.0, 2.0, 3.0, 4.0))
    vorlagen = []
    for standard, erwartet in ((eigen, dr.TURM_H2D), (replace(eigen, slicer=dr.SLICER_PRUSA), None),
                               (eigen.mit_bett(200, 200), None)):
        d = OptionenDialog(op.Optionen(tmp_path, (standard,), 0))
        d.drucker_abfrage = lambda vorlage, andere: vorlagen.append(vorlage) or None
        assert not d.drucker_hinzufuegen()
        assert vorlagen[-1].turm_mm == erwartet
        d.close()
