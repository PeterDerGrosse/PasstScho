# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 37: Einsatz mit einer Werkzeugtasche (Lastenheft der Suite S21 bis S24, S22a, S28, B1); Formen und Zonen
(Block 44 und 45, S36 bis S37a)."""

import math
import os
import time

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

bd = pytest.importorskip("build123d")

from werkzeugkontur import gridfinity as g
from werkzeugkontur import pipeline
from werkzeugkontur.ablage import Ablage
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.einsatz import ausrichtung_grad, einsatz_einzeln, kontur_flaeche
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.uebernahme import eintrag_aus_erkennung


def _stab(laenge=100.0, breite=20.0, bogen=True, x0=10.0, y0=10.0) -> Kontur:
    """Stab mit rundem Ende rechts (Halbkreis als Bogen), sonst Rechteck."""
    p = [(x0, y0), (x0 + laenge, y0), (x0 + laenge, y0 + breite), (x0, y0 + breite)]
    bulge = [0.0, 1.0 if bogen else 0.0, 0.0, 0.0]
    return Kontur([Segment(p[i], p[(i + 1) % 4], bulge[i]) for i in range(4)])


def _loch_flaeche(teil, z: float) -> float:
    """Fläche der Aussparungen in einer Scheibe bei Höhe z (Außenfläche des Bins minus Material)."""
    scheibe = teil & bd.Pos(0, 0, z) * bd.Box(1000, 1000, 0.02)
    b = scheibe.bounding_box()
    aussen = b.size.X * b.size.Y - (4 - math.pi) * g.ECKRADIUS_MM ** 2
    return aussen - scheibe.volume / 0.02


def test_kontur_flaeche_mit_bogen():
    f = kontur_flaeche(_stab())
    assert f.area == pytest.approx(100 * 20 + math.pi * 10 ** 2 / 2, rel=1e-6)
    assert any(k.geom_type == bd.GeomType.CIRCLE for k in f.edges())


def test_ausrichtung_lange_seite_in_x():
    hoch = Kontur([Segment(s.start[::-1], s.ende[::-1], -s.bulge) for s in _stab(bogen=False).segmente])
    assert ausrichtung_grad(_stab(bogen=False)) in (0.0, 180.0)
    assert ausrichtung_grad(hoch) in (90.0, 270.0)


def test_einsatz_masse_tiefe_offset():
    e = Eintrag("Stab", _stab(), hoehe_mm=10.0)
    r = einsatz_einzeln(e, offset_mm=1.0, fase_mm=0.0)
    assert r.teil.is_valid and len(r.teil.solids()) == 1 and r.warnungen == []
    # 110 + 2 Offset + 4 Steg = 116 → 3 Einheiten; 20 + 2 + 4 = 26 → 1 Einheit; Tiefe = Werkzeughöhe 10 (seit
    # 10.12.2026 ohne Zuschlag) → 4,75 + 2 + 10 → 3 Einheiten
    assert (r.schale.breite, r.schale.tiefe, r.schale.hoehe) == (3, 1, 3) and r.tiefe_mm == 10.0
    oben = r.schale.oberkante_mm
    tasche = (100 + 2) * (20 + 2) + math.pi * 11 ** 2 / 2 - (4 - math.pi) * 1.0 ** 2 / 2   # Offset rundet Ecken
    assert _loch_flaeche(r.teil, oben - 1) == pytest.approx(tasche, rel=0.01)
    assert _loch_flaeche(r.teil, oben - 9.9) == pytest.approx(tasche, rel=0.01)     # noch in der Tasche
    assert _loch_flaeche(r.teil, oben - 10.1) == pytest.approx(0, abs=1)             # darunter voll


def test_fase_und_bogen_im_step(tmp_path):
    e = Eintrag("Stab", _stab(), hoehe_mm=10.0)
    ohne = einsatz_einzeln(e, fase_mm=0.0)
    mit = einsatz_einzeln(e, fase_mm=0.5)
    assert mit.warnungen == [] and mit.teil.volume < ohne.teil.volume
    oben = mit.schale.oberkante_mm
    assert _loch_flaeche(mit.teil, oben - 0.05) > _loch_flaeche(mit.teil, oben - 1)  # oben breiter
    step = g.step_schreiben(mit.teil, tmp_path / "stab.step")
    def radien(teil):
        return {round(k.radius, 2) for k in teil.edges() if k.geom_type == bd.GeomType.CIRCLE}
    # Halbkreis Radius 10 plus Standard-Offset 0,5 bleibt ein echter Kreisbogen, auch nach STEP
    assert 10.5 in radien(bd.import_step(str(step)))
    assert 10.5 not in radien(einsatz_einzeln(Eintrag("Rechteck", _stab(bogen=False), hoehe_mm=10.0)).teil)


def test_fehlende_hoehe_und_hand_offset():
    r = einsatz_einzeln(Eintrag("Ohne Höhe", _stab()))
    assert r.hoehe_fehlt and r.tiefe_mm == 15.0 and "Höhe" in r.warnungen[0]
    assert einsatz_einzeln(Eintrag("Stab", _stab()), tiefe_mm=8.0).tiefe_mm == 8.0
    normal = einsatz_einzeln(Eintrag("Stab", _stab(), hoehe_mm=5), offset_mm=1.0, fase_mm=0)
    hand = einsatz_einzeln(Eintrag("Stab", _stab(), hoehe_mm=5, hand=True, offset_enthalten_mm=1.0),
                           offset_mm=1.0, fase_mm=0)
    oben = normal.schale.oberkante_mm
    # die Hand-Kontur enthält den Offset schon: Tasche 1 mm je Seite kleiner
    assert _loch_flaeche(normal.teil, oben - 1) - _loch_flaeche(hand.teil, oben - 1) > 200


def test_messschieber_6x2_gerade_und_schnell(beispielbild_pfad):
    v = pipeline.vorbereiten(beispielbild_pfad)
    e, _ = eintrag_aus_erkennung(pipeline.analysieren(v, pipeline.Einstellungen()), 0, "Messschieber")
    e.hoehe_mm = 16.0
    start = time.perf_counter()
    r = einsatz_einzeln(e, loecher=g.Loecher())
    assert time.perf_counter() - start < 5.0
    assert (r.schale.breite, r.schale.tiefe, r.schale.hoehe) == (6, 2, 4)
    assert r.drehung_grad in (90.0, 270.0) and r.teil.is_valid and r.warnungen == []


# Oberfläche: Knopf in der Bibliothek

def test_kontur_exportieren_schreibt_dxf_und_svg_ohne_hoehenabfrage(tmp_path, monkeypatch):
    import ezdxf
    from werkzeugkontur import gui_exportdialog
    from werkzeugkontur.gui_exportdialog import ExportWahl
    from PySide6.QtWidgets import QApplication
    from werkzeugkontur.einsatzmodell import OFFSET_STANDARD_MM
    from werkzeugkontur.gui_bibliothek import BibliothekAnsicht
    QApplication.instance() or QApplication([])
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    e = bib.speichern(Eintrag("Stab", _stab(bogen=False)))
    ansicht = BibliothekAnsicht()
    ansicht.laden(Ablage(tmp_path))
    vorschlaege = []
    # Block 115: Der Export-Dialog ersetzt die Speicherort-Abfrage; die Attrappe nimmt den Vorschlag unverändert.
    def fragen(parent, titel, formate, ziel, **weitere):
        vorschlaege.append(ziel)
        return ExportWahl({"dxf", "svg"}, ziel.parent, ziel.name, endungen={"dxf": ".dxf", "svg": ".svg"},
                          reihenfolge=["dxf", "svg"])
    monkeypatch.setattr(gui_exportdialog, "export_fragen", fragen)
    pfade = ansicht.kontur_exportieren(e.kennung)
    assert [p.suffix for p in pfade] == [".dxf", ".svg"] and all(p.exists() for p in pfade)
    assert pfade[0].parent == tmp_path / "Einsätze" and pfade[0].stem == "Stab" == vorschlaege[0].stem
    assert "Stab.dxf" in ansicht.letzte_meldung and "Stab.svg" in ansicht.letzte_meldung
    assert Bibliothek.oeffnen(tmp_path / "Bibliothek").eintrag(e.kennung).hoehe_mm is None   # nichts gespeichert
    msp = ezdxf.readfile(str(pfade[0])).modelspace()

    def breite(layer):
        xs = [p[0] for pl in msp.query(f'LWPOLYLINE[layer=="{layer}"]') for p in pl.get_points("xy")]
        return max(xs) - min(xs)
    assert breite("Kontur") == pytest.approx(100.0, abs=1e-6)                       # roh wie gespeichert
    assert breite("Tasche") == pytest.approx(100.0 + 2 * OFFSET_STANDARD_MM, abs=0.1)
    svg = pfade[1].read_text(encoding="utf-8")
    assert 'id="Kontur"' in svg and 'id="Tasche"' in svg
    monkeypatch.setattr(gui_exportdialog, "export_fragen", lambda *a, **k: None)     # Abbrechen schreibt nichts
    assert ansicht.kontur_exportieren(e.kennung) == []


# Block 38: mehrere Werkzeuge in einem Einsatz

def test_einsatz_mit_zwei_taschen():
    from werkzeugkontur.einsatz import Einsatz, Platzierung, einsatz_koerper
    a = Eintrag("A", _stab(), hoehe_mm=10.0, kennung="a")
    b = Eintrag("B", _stab(bogen=False), hoehe_mm=5.0, kennung="b")
    bib = {"a": a, "b": b}
    e = Einsatz(breite=3, tiefe=2, fase_mm=0.0, werkzeuge=[Platzierung("a", 0, -15), Platzierung("b", 0, 15, 180, True)])
    k = einsatz_koerper(e, bib)
    assert k.befunde == [] and k.warnungen == []
    assert k.teil.is_valid and len(k.teil.solids()) == 1 and k.schale.hoehe == 3
    voll = g.bin_koerper(k.schale).volume
    # Standard: Offset 0,5 mm, Tiefe = Werkzeughöhe (10.12.2026)
    tasche_a = ((100 + 1) * (20 + 1) + math.pi * 10.5 ** 2 / 2 - (4 - math.pi) * 0.25 / 2) * 10
    tasche_b = ((100 + 1) * (20 + 1) - (4 - math.pi) * 0.25) * 5
    assert voll - k.teil.volume == pytest.approx(tasche_a + tasche_b, rel=0.01)
    oben = k.schale.oberkante_mm
    assert _loch_flaeche(k.teil, oben - 8) == pytest.approx(tasche_a / 10, rel=0.01)   # nur A ist so tief


def test_dichte_polygonkontur_mit_fase_schnell_und_gueltig():
    """Polygon aus der Erfassung mit 3000 Punkten (wie die Abisolierzange): früher Minuten im Loft der Fase,
    während derer die Oberfläche einfror. Jetzt Raster-Offset und gerader Loft über gleich viele Punkte."""
    import time
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.einsatz import einsatz_koerper
    from werkzeugkontur.einsatzmodell import Einsatz, Platzierung, groesse_vorschlagen
    from werkzeugkontur.geometrie import Kontur, Segment
    rng = np.random.default_rng(3)
    w = np.linspace(0, 2 * np.pi, 3000, endpoint=False)
    r = 1 + 0.25 * np.cos(3 * w)                                     # Lappen: auch hohle Stellen
    p = np.column_stack([95 * r * np.cos(w), 50 * r * np.sin(w)]) + rng.normal(0, 0.05, (3000, 2))
    kontur = Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % len(p)])) for i in range(len(p))])
    bib = {"dicht": Eintrag("Dicht", kontur, hoehe_mm=12.0, kennung="dicht")}
    ein = Einsatz(werkzeuge=[Platzierung("dicht")])
    n, m, dx, dy = groesse_vorschlagen(ein, bib)
    ein.breite, ein.tiefe = n, m
    start = time.perf_counter()
    k = einsatz_koerper(ein, bib)
    assert time.perf_counter() - start < 30
    assert k.teil.is_valid and not k.warnungen
    netz = k.teil.tessellate(0.1, 0.3)
    assert len(netz[1]) > 0


# Griffmulden (S25)

def _mulden_einsatz(mulden=(), frei=(), hoehe_mm=21.0, **kw):
    """Stab 100 × 20 mittig im Bin (Rahmen um (50, 10)): x im Bin = x im Rahmen − 50, y im Bin = y − 10. Tasche so
    tief wie `hoehe_mm`, Offset fest 1 mm."""
    from werkzeugkontur.einsatzmodell import Einsatz, Griffmulde, Platzierung
    bib = {"a": Eintrag("A", _stab(bogen=False, x0=0, y0=0), hoehe_mm=hoehe_mm, kennung="a")}
    e = Einsatz(**({"breite": 3, "tiefe": 2, "offset_mm": 1.0} | kw),
                werkzeuge=[Platzierung("a", mulden=[Griffmulde(*m) for m in mulden])],
                mulden=[Griffmulde(*m) for m in frei])
    return e, bib


def _gueltig(k) -> None:
    assert k.teil.is_valid and len(k.teil.solids()) == 1 and k.warnungen == []
    assert len(k.teil.tessellate(0.1, 0.3)[1]) > 0


@pytest.fixture(scope="module")
def ohne_mulde():
    from werkzeugkontur.einsatz import einsatz_koerper
    return einsatz_koerper(*_mulden_einsatz()).teil.volume


@pytest.mark.parametrize("name, mulden, frei", [
    ("tief, über die Tasche hinaus", [(40, -15, 40, 35)], []),             # T 21 > B/2: Wände plus runder Boden
    ("flach", [(40, -15, 40, 35, 20.0, 5.0)], []),                        # T 5 < B/2: Schale
    ("rund", [(40, 10, 40, 10, 30.0)], []),                               # Achslänge 0, breiter als die Tasche
    ("rund am Rand", [(40, 0, 40, 0)], []),
    ("schräg und gekreuzt", [(20, -15, 60, 35), (10, 10, 90, 10, 15.0)], []),
    ("frei", [], [(-40, -30, 40, -30, 20.0, 8.0)]),                        # neben der Tasche, ganz im Material
    ("frei über der Tasche", [], [(0, -30, 0, 0)]),
])
def test_griffmulde_koerper_gueltig(name, mulden, frei, ohne_mulde):
    from werkzeugkontur.einsatz import einsatz_koerper
    k = einsatz_koerper(*_mulden_einsatz(mulden, frei))
    _gueltig(k)
    assert k.teil.volume < ohne_mulde - 100                       # Material weg
    assert len(k.mulden) == len(mulden) + len(frei)


def tief_weg(ohne, mit) -> float:
    return ohne.teil.volume - mit.teil.volume


def test_griffmulde_querschnitt_und_rundung():
    from werkzeugkontur.einsatz import einsatz_koerper
    tief = einsatz_koerper(*_mulden_einsatz([(40, -15, 40, 35)]))
    ohne_rundung = einsatz_koerper(*_mulden_einsatz([(40, -15, 40, 35, 20.0, None, 0.0)]))
    _gueltig(ohne_rundung)
    # Rundung der ganzen Schnittkante: zwei U-Kanten aus je 2 × 11 mm Wand (T 21 − R 10) und 31 mm Halbkreis,
    # Querschnitt r²(1 − π/4) = 1,93 mm² bei r = 3, also etwa 200 mm³ abzüglich Fase und Treppe. Nur die
    # senkrechten Kanten (früherer Stand) wären unter 120 mm³.
    assert 140 < ohne_rundung.teil.volume - tief.teil.volume < 260
    oben = tief.schale.oberkante_mm

    def breite(teil, z):
        """Breite der Mulde quer zur Achse (x = −10 im Bin) bei y = −20, außerhalb der Tasche."""
        s = teil & bd.Pos(-10, -20, z) * bd.Box(30, 0.02, 0.02)
        return 30 - (s.volume if s is not None else 0.0) / 0.02 ** 2
    assert breite(tief.teil, oben - 5) == pytest.approx(20, abs=0.1)               # senkrechte Wände
    assert breite(tief.teil, oben - 16) == pytest.approx(2 * math.sqrt(75), abs=0.1)   # runder Boden, R 10
    assert breite(tief.teil, oben - 21.1) == pytest.approx(0, abs=0.01)
    flach = einsatz_koerper(*_mulden_einsatz([(40, -15, 40, 35, 20.0, 5.0)]))
    flach_ohne = einsatz_koerper(*_mulden_einsatz([(40, -15, 40, 35, 20.0, 5.0, 0.0)]))
    # flach: die Rundung folgt der Schale (aufgeweitete Mulde ∩ Wandband) und rundet auch hier die Schnittkante
    _gueltig(flach)
    assert 20 < flach_ohne.teil.volume - flach.teil.volume < tief_weg(ohne_rundung, tief)
    assert breite(flach.teil, oben - 0.02) == pytest.approx(20, abs=0.1)           # oben trotzdem 20 breit
    assert breite(flach.teil, oben - 4.9) > 0 and breite(flach.teil, oben - 5.1) == pytest.approx(0, abs=0.01)


def test_griffmulde_auf_den_boden_begrenzt():
    from werkzeugkontur.einsatz import einsatz_koerper
    e, bib = _mulden_einsatz([(40, -15, 40, 35, 20.0, 40.0)], hoehe=4)        # 28 − 4,75 − 2 = 21,25 mm Platz
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    assert any(b.art == "mulde" for b in k.befunde)
    boden = g.FUSS_HOEHE_MM + e.boden_mm
    def material(z):
        return (k.teil & bd.Pos(-10, -20, z) * bd.Box(30, 0.02, 0.02)).volume / 0.02 ** 2
    assert material(boden - 0.05) == pytest.approx(30, abs=0.01)                  # Boden bleibt zu
    assert material(boden + 0.1) < 28                                             # Mulde reicht bis dorthin


@pytest.mark.parametrize("name, zweite", [
    ("rechtwinklig", (10, -25, 70, -25)),
    ("flacher Winkel", (0, -40, 80, -28)),
])
def test_zwei_gleiche_mulden_kreuzen_sich_im_material(name, zweite):
    """Zwei Standardmulden (gleicher Radius, gleiche Tiefe) kreuzen sich neben der Tasche."""
    from werkzeugkontur.einsatz import einsatz_koerper
    start = time.perf_counter()
    k = einsatz_koerper(*_mulden_einsatz([(40, -35, 40, 55), zweite], tiefe=3))
    assert time.perf_counter() - start < 15
    _gueltig(k)
    assert not [b for b in k.befunde if b.art in ("wand", "ausserhalb")]


def test_rundung_nicht_unter_den_taschenboden():
    """Mulde 20 mm tief an einer 6 mm tiefen Tasche: die Rundung endet über dem Taschenboden, darunter gibt es
    keine Kante zu runden, und der Überstand in die Tasche hinein darf dort keinen Schlitz hinterlassen."""
    from werkzeugkontur.einsatz import einsatz_koerper
    k = einsatz_koerper(*_mulden_einsatz([(40, -15, 40, 35, 20.0, 20.0)], hoehe_mm=6.0))
    _gueltig(k)
    oben = k.schale.oberkante_mm
    ecke = bd.Pos(-21.5, -11.5, oben - 7) * bd.Box(2, 1.6, 0.02)      # Ecke links unten, unter dem Taschenboden
    assert (k.teil & ecke).volume == pytest.approx(ecke.volume, rel=1e-6)
    darueber = bd.Pos(-21.5, -11.5, oben - 3) * bd.Box(2, 1.6, 0.02)
    assert (k.teil & darueber).volume < darueber.volume - 1e-4         # oben ist die Ecke gerundet


def test_griffmulde_scheitert_ohne_den_rest_zu_verlieren(monkeypatch, ohne_mulde):
    from werkzeugkontur import einsatz
    def kaputt(*_):
        raise RuntimeError("Testfehler")
    monkeypatch.setattr(einsatz, "_muldenkoerper", kaputt)
    k = einsatz.einsatz_koerper(*_mulden_einsatz([(40, -15, 40, 35)]))
    assert k.teil.is_valid and k.teil.volume == pytest.approx(ohne_mulde)
    assert len(k.warnungen) == 1 and "Testfehler" in k.warnungen[0] and "Griffmulde an „A“" in k.warnungen[0]


def test_dichte_polygonkontur_mit_griffmulde_schnell_und_gueltig():
    """Wie oben, dazu eine Mulde quer über die Zange: Raster-Rundung und einfache Schnittkörper halten das schnell."""
    from werkzeugkontur.einsatz import einsatz_koerper
    from werkzeugkontur.einsatzmodell import Einsatz, Platzierung, groesse_vorschlagen, mulde_anlegen
    rng = np.random.default_rng(3)
    w = np.linspace(0, 2 * np.pi, 3000, endpoint=False)
    r = 1 + 0.25 * np.cos(3 * w)
    p = np.column_stack([95 * r * np.cos(w), 50 * r * np.sin(w)]) + rng.normal(0, 0.05, (3000, 2))
    kontur = Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % len(p)])) for i in range(len(p))])
    bib = {"dicht": Eintrag("Dicht", kontur, hoehe_mm=12.0, kennung="dicht")}
    ein = Einsatz(werkzeuge=[Platzierung("dicht")])
    mulde_anlegen(ein, bib, (0, -70), (0, 70))
    mulde_anlegen(ein, bib, (-60, 0), (-140, 0))
    n, m, dx, dy = groesse_vorschlagen(ein, bib)
    ein.breite, ein.tiefe = n, m
    start = time.perf_counter()
    k = einsatz_koerper(ein, bib)
    assert time.perf_counter() - start < 30
    _gueltig(k)


# Formen (S37, S37a, S39)

def _formen_einsatz(formen=(), frei=(), mulden=(), **kw):
    """Stab 100 × 40, Höhe 11 (Tasche 11 mm, Offset fest 1 mm), mittig im Bin: x im Bin = x im Rahmen − 60, y im
    Bin = y − 30."""
    from werkzeugkontur.einsatzmodell import Einsatz, Form, Griffmulde, Platzierung
    bib = {"a": Eintrag("A", _stab(100, 40, bogen=False), hoehe_mm=11.0, kennung="a")}
    e = Einsatz(**({"breite": 4, "tiefe": 3, "offset_mm": 1.0} | kw),
                werkzeuge=[Platzierung("a", formen=[Form(*f[:4], **f[4]) if isinstance(f[-1], dict) else Form(*f)
                                                    for f in formen],
                                       mulden=[Griffmulde(*m) for m in mulden])],
                formen=[Form(*f[:4], **f[4]) if isinstance(f[-1], dict) else Form(*f) for f in frei])
    return e, bib


def _boden_im_koerper(k, x: float, y: float) -> float:
    """Bodentiefe ab Oberkante, gemessen am Körper: höchstes Material in einer dünnen Säule."""
    oben = k.schale.oberkante_mm
    saeule = k.teil & bd.Pos(x, y, oben / 2) * bd.Box(0.3, 0.3, oben + 10)
    return oben - max(s.bounding_box().max.Z for s in saeule.solids())


# abziehendes Rechteck, erhöhendes Rechteck mit abziehendem Kreis darin, Form über den Rand, freie Form mit Fase
_FORMEN = [("rechteck", 90, 30, 10, {"laenge_mm": 10, "tiefe_mm": 4.0, "eckenradius_mm": 2.0}),
           ("rechteck", 30, 30, 20, {"laenge_mm": 20, "erhoehend": True, "tiefe_mm": 5.0, "drehung_grad": 20.0}),
           ("kreis", 30, 30, 6, {"tiefe_mm": 2.0}),
           ("rechteck", 60, 52, 10, {"laenge_mm": 10, "tiefe_mm": 0.0})]
_FREI = [("kreis", -70, 0, 8, {"tiefe_mm": 6.0})]


@pytest.fixture(scope="module")
def formen_koerper():
    from werkzeugkontur.einsatz import einsatz_koerper
    return einsatz_koerper(*_formen_einsatz(_FORMEN, _FREI))


def test_formen_koerper_gueltig_und_hoehen_wie_im_modell(formen_koerper):
    from werkzeugkontur import einsatzmodell as em
    k = formen_koerper
    _gueltig(k)
    assert len(k.formen) == 5
    punkte = {"tasche": (0, 15), "sockel": (-24, -6), "kreis": (-30, 0), "rechteck": (30, 0), "ueber_rand": (0, 24),
              "neben": (0, 40), "frei": (-70, 0)}
    erwartet = {"tasche": 11, "sockel": 6, "kreis": 13, "rechteck": 15, "ueber_rand": 11, "neben": 0, "frei": 6}
    modell = em.boden_tiefe(np.array(list(punkte.values()), float), k.taschen, em.stufen(*_formen_einsatz(
        _FORMEN, _FREI)[:1], k.taschen))
    for (name, (x, y)), m in zip(punkte.items(), modell):
        assert _boden_im_koerper(k, x, y) == pytest.approx(erwartet[name], abs=0.02), name
        assert m == pytest.approx(erwartet[name]), name
    # senkrechte Stufen am um 20° gedrehten Sockel: 0,5 mm innen und außen vor seiner Kante
    import math
    for abstand, tiefe in ((9.5, 6), (10.5, 11)):
        x, y = -30 + abstand * math.cos(math.radians(20)), abstand * math.sin(math.radians(20))
        assert _boden_im_koerper(k, x, y) == pytest.approx(tiefe, abs=0.02)


def test_freie_form_hat_oben_die_fase(formen_koerper):
    oben = formen_koerper.schale.oberkante_mm
    # Kreis Ø 8: 0,3 mm neben dem Rand ist oben die Fase (0,5 mm), weiter unten Material
    assert _loch_flaeche(formen_koerper.teil & bd.Pos(-70, 0, 0) * bd.Box(30, 30, 200), oben - 0.1) > \
        _loch_flaeche(formen_koerper.teil & bd.Pos(-70, 0, 0) * bd.Box(30, 30, 200), oben - 2)


def test_formen_bestimmen_die_bin_hoehe_und_werden_begrenzt():
    from werkzeugkontur.einsatz import einsatz_koerper
    e, bib = _formen_einsatz([("kreis", 30, 30, 6, {"tiefe_mm": 14.0})])       # 11 + 14 = 25 → Höhe 5
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    assert k.schale.hoehe == 5 and _boden_im_koerper(k, -30, 0) == pytest.approx(25, abs=0.02)
    e.hoehe = 3                                                    # 14,25 mm Platz: begrenzt, Export scheitert nicht
    k = einsatz_koerper(e, bib)
    assert k.teil.is_valid and len(k.teil.solids()) == 1 and any(b.art == "form" for b in k.befunde)
    assert _boden_im_koerper(k, -30, 0) == pytest.approx(14.25, abs=0.02)


@pytest.mark.parametrize("name, formen", [
    ("Sockel als Insel", [("kreis", 60, 30, 10, {"erhoehend": True, "tiefe_mm": 3.0})]),
    ("Sockel bis zur Oberkante", [("rechteck", 60, 30, 30, {"laenge_mm": 20, "erhoehend": True, "tiefe_mm": 20.0})]),
    ("Sockel über den Rand", [("rechteck", 10, 30, 30, {"laenge_mm": 20, "erhoehend": True, "tiefe_mm": 4.0})]),
    ("zwei Sockel, der tiefere gewinnt", [("kreis", 50, 30, 16, {"erhoehend": True, "tiefe_mm": 6.0}),
                                          ("kreis", 58, 30, 16, {"erhoehend": True, "tiefe_mm": 2.0})]),
    ("Stufe 0 an der Wand", [("rechteck", 105, 30, 20, {"laenge_mm": 10, "tiefe_mm": 0.0})]),
])
def test_sockel_und_stufen_ein_koerper(name, formen):
    from werkzeugkontur.einsatz import einsatz_koerper
    k = einsatz_koerper(*_formen_einsatz(formen))
    _gueltig(k)
    if name == "Sockel bis zur Oberkante":
        assert _boden_im_koerper(k, 0, 0) == pytest.approx(0, abs=0.02)
    if name == "Sockel über den Rand":
        assert _boden_im_koerper(k, -50, 0) == pytest.approx(7, abs=0.02)
        assert _boden_im_koerper(k, -64, 0) == pytest.approx(0, abs=0.02)          # außerhalb der Tasche bleibt Material
    if name == "zwei Sockel, der tiefere gewinnt":
        assert _boden_im_koerper(k, -4, 0) == pytest.approx(9, abs=0.02)           # Überlappung: 11 − 2
        assert _boden_im_koerper(k, -15, 0) == pytest.approx(5, abs=0.02)
    if name == "Stufe 0 an der Wand":
        assert _boden_im_koerper(k, 53, 0) == pytest.approx(11, abs=0.02)          # Tasche dort breiter


def test_griffmulde_bleibt_auf_der_tiefe_der_tasche():
    from werkzeugkontur.einsatz import einsatz_koerper
    # Sockel unter der Mulde: die Mulde schneidet ihn wie die Tasche, ihr Boden bleibt bei 11 mm
    e, bib = _formen_einsatz([("rechteck", 30, 30, 30, {"laenge_mm": 60, "erhoehend": True, "tiefe_mm": 4.0})],
                             mulden=[(30, 0, 30, 60, 20.0, None, 0.0)])
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    assert _boden_im_koerper(k, -30, 0) == pytest.approx(11, abs=0.1)              # Mulde 0,05 über dem Boden
    assert _boden_im_koerper(k, -30 + 12, 0) == pytest.approx(7, abs=0.02)         # neben der Mulde der Sockel


def test_formen_step_ein_koerper(tmp_path, formen_koerper):
    step = g.step_schreiben(formen_koerper.teil, tmp_path / "formen.step")
    wieder = bd.import_step(str(step))
    assert len(wieder.solids()) == 1 and wieder.is_valid
    radien = {round(k.radius, 2) for k in wieder.edges() if k.geom_type == bd.GeomType.CIRCLE}
    assert {3.0, 2.0, 4.0} <= radien                                               # Kreis, Eckenradius, freier Kreis


def test_formen_scheitern_ohne_den_rest_zu_verlieren(monkeypatch):
    from werkzeugkontur import einsatz
    e, bib = _formen_einsatz([("kreis", 30, 30, 6, {"tiefe_mm": 2.0})])
    ohne = einsatz.einsatz_koerper(*_formen_einsatz()).teil.volume

    def kaputt(*_a, **_k):
        raise RuntimeError("Testfehler")
    monkeypatch.setattr(einsatz, "_stufen_schneiden", kaputt)
    k = einsatz.einsatz_koerper(e, bib)
    assert k.teil.is_valid and k.teil.volume == pytest.approx(ohne)
    assert len(k.warnungen) == 1 and "Formen" in k.warnungen[0] and "Testfehler" in k.warnungen[0]


def test_dichte_polygonkontur_mit_sockel_schnell_und_gueltig():
    """Zange mit 3000 Punkten: ein Sockel über den Rand wird mit der Tasche beschnitten, dazu ein Kreis darin."""
    from werkzeugkontur.einsatz import einsatz_koerper
    from werkzeugkontur.einsatzmodell import FORM_KREIS, FORM_RECHTECK, Einsatz, Platzierung, form_anlegen, \
        groesse_vorschlagen
    rng = np.random.default_rng(3)
    w = np.linspace(0, 2 * np.pi, 3000, endpoint=False)
    r = 1 + 0.25 * np.cos(3 * w)
    p = np.column_stack([95 * r * np.cos(w), 50 * r * np.sin(w)]) + rng.normal(0, 0.05, (3000, 2))
    kontur = Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % len(p)])) for i in range(len(p))])
    bib = {"dicht": Eintrag("Dicht", kontur, hoehe_mm=12.0, kennung="dicht")}
    ein = Einsatz(werkzeuge=[Platzierung("dicht")])
    form_anlegen(ein, bib, FORM_RECHTECK, (80, 0), 60, 40, 15.0, erhoehend=True, tiefe_mm=5.0)
    form_anlegen(ein, bib, FORM_KREIS, (80, 0), 12, tiefe_mm=3.0)
    n, m, dx, dy = groesse_vorschlagen(ein, bib)
    ein.breite, ein.tiefe = n, m
    start = time.perf_counter()
    k = einsatz_koerper(ein, bib)
    assert time.perf_counter() - start < 30
    _gueltig(k)
    assert _boden_im_koerper(k, 80, 0) == pytest.approx(15, abs=0.05)              # Tasche 12 + Kreis 3
    assert _boden_im_koerper(k, 70, 0) == pytest.approx(7, abs=0.05)


def test_stufen_als_polygon_fuer_zonen_aus_block_45():
    """Der Weg, den Block 45 nimmt: Zonen als Polygon-Stufen mit Rang 1, darüber eine Polygon-Stufe mit Rang 2."""
    from types import SimpleNamespace
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.einsatz import _stufen_schneiden, einsatz_koerper
    e, bib = _formen_einsatz(hoehe=4)                                # Platz 28 − 4,75 − 2 = 21,25 mm
    k = einsatz_koerper(e, bib)
    tid = k.taschen[0].platzierung.id
    tief = np.array([[-60, -30], [-60, 30], [-5, 30], [-5, -30]], float)          # im Uhrzeigersinn
    flach = np.array([[10, -30], [60, -30], [60, 30], [10, 30]], float)
    form = np.array([[-35, -5], [-25, -5], [-25, 5], [-35, 5]], float)
    stufen = [em.Stufe("tief", em.RANG_ZONE, tief, 15.0, tid, True),
              em.Stufe("flach", em.RANG_ZONE, flach, 6.0, tid, True),          # flacher: muss füllen
              em.Stufe("form", em.RANG_FORM, form, 13.0, tid, False)]          # über der tiefen Zone: gilt
    oben = k.schale.oberkante_mm
    teil = _stufen_schneiden(k.teil, k.taschen, stufen, oben)
    neu = SimpleNamespace(teil=teil, schale=k.schale)
    assert teil.is_valid and len(teil.solids()) == 1
    punkte = {"tief": (-40, 10), "form": (-30, 0), "tasche": (0, 0), "flach": (30, 0), "ausserhalb": (55, 0)}
    erwartet = {"tief": 15, "form": 13, "tasche": 11, "flach": 6, "ausserhalb": 0}
    modell = em.boden_tiefe(np.array(list(punkte.values()), float), k.taschen, stufen)
    for (name, (x, y)), m in zip(punkte.items(), modell):
        assert m == pytest.approx(erwartet[name]), name
        assert _boden_im_koerper(neu, x, y) == pytest.approx(erwartet[name], abs=0.02), name


# Zonen (Block 45, S36)

def _zonen_einsatz(drehung=0.0, gespiegelt=False, zonen=None, formen=(), **kw):
    """Stab 100 × 40 (Tasche 11 mm, 1 mm Offset) mit zwei Schnittlinien bei x = 40 und 80 im Rahmen; links eine
    tiefere Zone (+4), rechts eine flachere (−5), in der Mitte keine. Ungedreht: x im Bin = x im Rahmen − 60."""
    from werkzeugkontur.einsatzmodell import Schnittlinie, Zone
    e, bib = _formen_einsatz(formen, **kw)
    p = e.werkzeuge[0]
    p.drehung_grad, p.gespiegelt = drehung, gespiegelt
    p.linien = [Schnittlinie([(40, 0), (40, 60)]), Schnittlinie([(80, 60), (78, 20), (80, 0)])]
    p.zonen = zonen if zonen is not None else [Zone(20, 30, tiefe_mm=4.0), Zone(100, 30, erhoehend=True,
                                                                                tiefe_mm=5.0)]
    return e, bib


@pytest.fixture(scope="module")
def zonen_koerper():
    from werkzeugkontur.einsatz import einsatz_koerper
    return einsatz_koerper(*_zonen_einsatz(formen=[("kreis", 25, 30, 6, {"tiefe_mm": 2.0})]))


def test_zonen_koerper_gueltig_und_hoehen_wie_im_modell(zonen_koerper):
    from werkzeugkontur import einsatzmodell as em
    k = zonen_koerper
    _gueltig(k)
    e, _ = _zonen_einsatz(formen=[("kreis", 25, 30, 6, {"tiefe_mm": 2.0})])
    punkte = {"tief": (-45, 10), "form_in_zone": (-35, 0), "mitte": (0, 0), "flach": (35, 0), "neben": (0, 24),
              "links_der_linie": (-20.4, 0), "rechts_der_linie": (-19.6, 0), "tief_an_der_wand": (-50.6, 0),
              "tief_am_rand": (-45, 20.6), "flach_an_der_wand": (50.6, 0)}
    erwartet = {"tief": 15, "form_in_zone": 13, "mitte": 11, "flach": 6, "neben": 0, "links_der_linie": 15,
                "rechts_der_linie": 11, "tief_an_der_wand": 15, "tief_am_rand": 15, "flach_an_der_wand": 6}
    modell = em.boden_tiefe(np.array(list(punkte.values()), float), k.taschen, em.stufen(e, k.taschen))
    for (name, (x, y)), m in zip(punkte.items(), modell):
        assert m == pytest.approx(erwartet[name]), name
        assert _boden_im_koerper(k, x, y) == pytest.approx(erwartet[name], abs=0.02), name
    assert k.schale.hoehe == 4                                      # ohne Zone reicht Höhe 3 (14,25 mm Platz)


def test_zonen_wandern_im_koerper_mit_drehen_und_spiegeln():
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.einsatz import einsatz_koerper
    e, bib = _zonen_einsatz(90.0, True)
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    # gespiegelt, dann um 90° gedreht: Rahmen (x, y) → Bin (−(y − 30), −(x − 60))
    punkte = {"tief": (0, 40), "mitte": (0, 0), "flach": (0, -35)}
    erwartet = {"tief": 15, "mitte": 11, "flach": 6}
    modell = em.boden_tiefe(np.array(list(punkte.values()), float), k.taschen, em.stufen(e, k.taschen))
    for (name, (x, y)), m in zip(punkte.items(), modell):
        assert m == pytest.approx(erwartet[name]), name
        assert _boden_im_koerper(k, x, y) == pytest.approx(erwartet[name], abs=0.02), name


def test_zonen_bestimmen_die_bin_hoehe_und_werden_begrenzt():
    from werkzeugkontur.einsatz import einsatz_koerper
    from werkzeugkontur.einsatzmodell import Zone
    e, bib = _zonen_einsatz(zonen=[Zone(20, 30, tiefe_mm=14.0)])                 # 11 + 14 = 25 → Höhe 5
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    assert k.schale.hoehe == 5 and _boden_im_koerper(k, -40, 0) == pytest.approx(25, abs=0.02)
    e.hoehe = 3                                                    # 14,25 mm Platz: begrenzt, Export scheitert nicht
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    assert any(b.art == "zone" for b in k.befunde)
    assert _boden_im_koerper(k, -40, 0) == pytest.approx(14.25, abs=0.02)
    e.werkzeuge[0].zonen = [Zone(20, 30, erhoehend=True, tiefe_mm=30.0)]        # Sockel bis zur Oberkante
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    assert _boden_im_koerper(k, -40, 0) == pytest.approx(0, abs=0.02)


def test_griffmulde_bleibt_auf_der_tiefe_der_tasche_auch_in_einer_zone():
    from werkzeugkontur.einsatz import einsatz_koerper
    from werkzeugkontur.einsatzmodell import Griffmulde, Zone
    e, bib = _zonen_einsatz(zonen=[Zone(20, 30, erhoehend=True, tiefe_mm=4.0)])
    e.werkzeuge[0].mulden.append(Griffmulde(25, 0, 25, 60, 10.0, None, 0.0))
    k = einsatz_koerper(e, bib)
    _gueltig(k)
    assert _boden_im_koerper(k, -35, 0) == pytest.approx(11, abs=0.1)              # Mulde schneidet den Sockel
    assert _boden_im_koerper(k, -45, 0) == pytest.approx(7, abs=0.02)              # daneben die flachere Zone


def test_dichte_polygonkontur_mit_zonen_schnell_und_gueltig():
    """Zange mit 3000 Punkten, zwei Schnittlinien, eine tiefere und eine flachere Zone."""
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.einsatz import einsatz_koerper
    rng = np.random.default_rng(3)
    w = np.linspace(0, 2 * np.pi, 3000, endpoint=False)
    r = 1 + 0.25 * np.cos(3 * w)
    p = np.column_stack([95 * r * np.cos(w), 50 * r * np.sin(w)]) + rng.normal(0, 0.05, (3000, 2))
    kontur = Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % len(p)])) for i in range(len(p))])
    bib = {"dicht": Eintrag("Dicht", kontur, hoehe_mm=12.0, kennung="dicht")}
    ein = em.Einsatz(werkzeuge=[em.Platzierung("dicht")])
    start = time.perf_counter()
    em.linie_anlegen(ein, bib, [(40, -80), (45, 80)])
    em.linie_anlegen(ein, bib, [(-40, -80), (-30, 0), (-40, 80)])
    tief, _ = em.zone_anlegen(ein, bib, ein.werkzeuge[0].id, (80, 0))
    flach, _ = em.zone_anlegen(ein, bib, ein.werkzeuge[0].id, (-80, 0))
    em.zone_setzen(ein, tief.id, "tiefe_mm", 4.0)
    em.zone_setzen(ein, flach.id, "erhoehend", True)
    em.zone_setzen(ein, flach.id, "tiefe_mm", 3.0)
    assert time.perf_counter() - start < 2                          # Zerlegen und Anlegen
    n, m, _dx, _dy = em.groesse_vorschlagen(ein, bib)
    ein.breite, ein.tiefe = n, m
    start = time.perf_counter()
    k = einsatz_koerper(ein, bib)
    assert time.perf_counter() - start < 30
    _gueltig(k)
    assert _boden_im_koerper(k, 80, 0) == pytest.approx(16, abs=0.05)              # Tasche 12 (Werkzeughöhe)
    assert _boden_im_koerper(k, 0, 0) == pytest.approx(12, abs=0.05)
    assert _boden_im_koerper(k, -80, 0) == pytest.approx(9, abs=0.05)


def test_einsatz_einzeln_bringt_standard_mit():
    """Block 46 (S38): auch der Einsatz für ein Werkzeug aus der Bibliothek bekommt Formen und Zonen des Standards."""
    from werkzeugkontur import einsatzmodell as em
    standard = {"formen": [em.Form(em.FORM_KREIS, 40, 20, 6, 6, tiefe_mm=2).nach_json()]}
    e = Eintrag("Stab", _stab(bogen=False), hoehe_mm=10.0, standard=standard)
    r = einsatz_einzeln(e, fase_mm=0.0)
    [p] = r.einsatz.werkzeuge
    assert len(p.formen) == 1 and p.formen[0].id != standard["formen"][0]["id"]
    assert em.formen(r.einsatz, {e.kennung: e})[0].tiefe_mm == pytest.approx(12.0)            # Tasche 10 + 2
    kaputt = einsatz_einzeln(Eintrag("Stab", _stab(bogen=False), hoehe_mm=10.0, standard={"formen": [{"art": "x"}]}),
                             fase_mm=0.0)
    assert kaputt.einsatz.werkzeuge[0].formen == [] and any("Standard unbrauchbar" in w for w in kaputt.warnungen)
