# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 68: Fase je Öffnung als Kantenfase (Lastenheft der Suite S24, B16)."""

import json
import math
import time
from pathlib import Path

import build123d as bd
import numpy as np
import pytest
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN
from scipy.spatial import cKDTree

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import kantenfase as kf
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.netz3d import Kamera, Netz

DATEN = Path(__file__).resolve().parent / "daten" / "abisolierzange"


def _abisolierzange(fase: float):
    """Abisolierzange aus der Erfassung (Polygon mit Bögen) mit Griffmulde, Einsatz 3 × 5."""
    eintrag = Eintrag.aus_json(json.loads((DATEN / "werkzeug.json").read_text(encoding="utf-8")))
    einsatz = em.Einsatz.aus_json(json.loads((DATEN / "einsatz.json").read_text(encoding="utf-8")))
    einsatz.fase_mm = fase
    return einsatz, {eintrag.kennung: eintrag}


def _koerper(einsatz, bib, fase: bool):
    liste, _ = em.taschen(einsatz, bib)
    schale = em.schale(einsatz, liste)
    warnungen: list[str] = []
    teil = ez._kern(einsatz, liste, schale, fase, False, warnungen, sparen=False)[0]
    return teil, schale.oberkante_mm, warnungen, liste, schale


@pytest.fixture(scope="module")
def zange():
    """Ohne und mit 2 mm Fase; die Fase allein wird gestoppt."""
    einsatz, bib = _abisolierzange(2.0)
    roh, oben, _, liste, schale = _koerper(einsatz, bib, False)
    mulden = em.mulden_aufloesen(einsatz, liste)
    formen = em.formen_aufloesen(einsatz, liste)
    oeffnungen = em.oeffnungen(einsatz, liste, mulden, formen)
    start = time.perf_counter()
    ergebnis = kf.fasen(roh, oben, lambda p: em.oeffnung_zuordnen(oeffnungen, p), lambda i: oeffnungen[i].fase_mm)
    dauer = time.perf_counter() - start
    return roh, ergebnis, oben, dauer, mulden, oeffnungen


def _randpunkte(flaechen, oeffnungen, schritt: float = 0.05) -> tuple[np.ndarray, np.ndarray]:
    """Punkte auf den Rändern der Oberkante: an den Öffnungen und am übrigen Rand (Lippe des Bins, ohne Fase)."""
    punkte = []
    for f in flaechen:
        for kante in f.edges():
            n = max(int(kante.length / schritt), 4)
            punkte += [(p.X, p.Y) for p in (kante.position_at(t) for t in np.linspace(0, 1, n))]
    punkte = np.array(punkte)
    an = em.oeffnung_zuordnen(oeffnungen, punkte) >= 0
    return punkte[an], punkte[~an]


def _abweichungen(teil, oeffnungen, oben: float, fase: float, rand, anzahl: int,
                  nahe: np.ndarray | None = None) -> list:
    """Stichproben über dem Material der Oberkante ohne Fase: Material genau unter der Fläche
    z = oben − fase + Abstand zum Rand (45°). `nahe`: nur Punkte um diese Stellen."""
    an, frei = rand
    rng = np.random.default_rng(1)
    baum, baum_frei = cKDTree(an), cKDTree(frei)
    basis = an if nahe is None else nahe
    fehler, geprueft, versuche = [], 0, 0
    while geprueft < anzahl and versuche < anzahl * 200:
        versuche += 1
        q = basis[rng.integers(len(basis))] + rng.normal(0, fase, 2)
        d = baum.query(q)[0]
        if d < 0.05 or d > fase - 0.05 or baum_frei.query(q)[0] < fase + 0.3:
            continue
        if max(o.abstand(q[None])[0] for o in oeffnungen) > 0:      # in der Öffnung, nicht über Material
            continue
        z = oben - rng.uniform(0.02, fase + 0.3)
        grenze = oben - fase + d
        if abs(z - grenze) < 0.03:
            continue
        drin = BRepClass3d_SolidClassifier(teil.wrapped, gp_Pnt(q[0], q[1], z), 1e-6).State() == TopAbs_IN
        geprueft += 1
        if drin != (z < grenze):
            fehler.append((q[0], q[1], z, d))
    assert geprueft >= anzahl // 2
    return fehler


def test_abisolierzange_2_mm_gueltig_und_ohne_splitter(zange):
    roh, ergebnis, oben, dauer, _, _ = zange
    teil = ergebnis.teil
    assert ergebnis.warnungen == [] and ergebnis.gefast
    assert teil.is_valid and len(teil.solids()) == 1
    assert roh.volume - teil.volume > 100                            # die Fase nimmt sichtbar Material weg
    # Flächen ganz im Band der Fase: eben unter 45° (oder Kegel an Ecken); ein Splitter
    # aus Material hätte eine andere Neigung
    for f in teil.faces():
        b = f.bounding_box()
        if b.max.Z > oben + 0.01 or b.min.Z < oben - 2.0 - 0.01 or b.max.Z - b.min.Z < 0.01:
            continue
        assert f.area > 1e-6                                         # nicht entartet; kleine Dreiecke liegen auch auf 45°
        if f.geom_type == bd.GeomType.PLANE:
            if abs(f.normal_at().Z) < 0.01:                          # Rest der Wand an Ecken zwischen Tasche und Mulde
                continue
            assert abs(f.normal_at().Z) == pytest.approx(math.sqrt(0.5), abs=0.02)
        else:
            assert f.geom_type == bd.GeomType.CONE
    assert dauer < 15                                                # gemessen 3 bis 5 s je nach Last


def test_abisolierzange_netz_ist_dicht(zange):
    """STL/3MF ohne Reparatur: nach dem Zusammenlegen gleicher Ecken hat jede Kante genau zwei Dreiecke."""
    teil = zange[1].teil
    ecken, dreiecke = teil.tessellate(0.05, 0.3)
    p = np.round(np.array([(v.X, v.Y, v.Z) for v in ecken]), 4)
    _, nummer = np.unique(p, axis=0, return_inverse=True)
    d = nummer.ravel()[np.array(dreiecke)]
    d = d[(d[:, 0] != d[:, 1]) & (d[:, 1] != d[:, 2]) & (d[:, 0] != d[:, 2])]
    kanten = np.sort(np.vstack([d[:, [0, 1]], d[:, [1, 2]], d[:, [2, 0]]]), axis=1)
    _, wie_oft = np.unique(kanten, axis=0, return_counts=True)
    assert np.all(wie_oft == 2)


def test_abisolierzange_fase_folgt_dem_abstand_zum_rand(zange):
    roh, ergebnis, oben, _, _, oeffnungen = zange
    rand = _randpunkte(kf.oberkante_flaechen(roh, oben), oeffnungen)
    assert _abweichungen(ergebnis.teil, oeffnungen, oben, 2.0, rand, 800) == []


def test_fase_stetig_am_uebergang_zur_mulde(zange):
    """Um die Ecken der Oberkante (dort stoßen Tasche und Griffmulde aneinander) läuft die Fase ohne Sprung."""
    roh, ergebnis, oben, _, mulden, oeffnungen = zange
    assert mulden
    oberkante = kf.oberkante_flaechen(roh, oben)
    ecken = np.array([(v.X, v.Y) for f in oberkante for v in f.vertices()])
    mitte = (np.array(mulden[0].a) + np.array(mulden[0].b)) / 2
    ecken = ecken[np.argsort(np.linalg.norm(ecken - mitte, axis=1))[:6]]   # die Ecken an der Mulde
    rand = _randpunkte(oberkante, oeffnungen)
    assert _abweichungen(ergebnis.teil, oeffnungen, oben, 2.0, rand, 400, nahe=ecken) == []


# Fase je Öffnung

def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _zwei(fase_a: float | None = None):
    bib = {"k": Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=8.0, kennung="k")}
    e = em.Einsatz(breite=3, tiefe=2, fase_mm=1.0,
                   werkzeuge=[em.Platzierung("k", -30, 0, id="a", fase_mm=fase_a), em.Platzierung("k", 30, 0, id="b")])
    return e, bib


def _material(teil, x: float, y: float, z: float) -> bool:
    return BRepClass3d_SolidClassifier(teil.wrapped, gp_Pnt(x, y, z), 1e-6).State() == TopAbs_IN


def test_fase_null_an_einer_oeffnung():
    e, bib = _zwei(0.0)
    teil, oben, warnungen, liste, _ = _koerper(e, bib, True)
    assert warnungen == [] and teil.is_valid
    o = em.oeffnungen(e, liste)
    assert [(x.taschen, x.fase_mm, x.eigen) for x in o] == [(("a",), 0.0, True), (("b",), 1.0, False)]
    rand_a = -30 + 20 + 1.0                                          # rechte Kante von A mit 1 mm Offset
    rand_b = 30 + 20 + 1.0
    assert _material(teil, rand_a + 0.3, 0, oben - 0.1)               # A scharf
    assert not _material(teil, rand_b + 0.3, 0, oben - 0.1)           # B gefast
    assert _material(teil, rand_b + 0.3, 0, oben - 0.9)


def test_oeffnung_fase_setzen_und_json():
    e, bib = _zwei()
    liste, _ = em.taschen(e, bib)
    a = em.oeffnungen(e, liste)[0]
    em.oeffnung_fase_setzen(e, a, 2.0)
    assert e.werkzeuge[0].fase_mm == 2.0 and e.werkzeuge[1].fase_mm is None
    d = e.nach_json()
    assert d["werkzeuge"][0]["fase_mm"] == 2.0 and "fase_mm" not in d["werkzeuge"][1]
    zurueck = em.Einsatz.aus_json(json.loads(json.dumps(d)))
    assert [p.fase_mm for p in zurueck.werkzeuge] == [2.0, None]
    em.oeffnung_fase_setzen(e, a, 1.0)                               # gleich dem Standard: kein eigenes Feld
    assert e.werkzeuge[0].fase_mm is None and "fase_mm" not in e.nach_json()["werkzeuge"][0]


def test_alte_json_ohne_fase_je_oeffnung():
    alt = json.loads((DATEN / "einsatz.json").read_text(encoding="utf-8"))
    text = json.dumps(alt)
    assert '"fase_mm"' in text and text.count('"fase_mm"') == 1      # nur der Standard des Einsatzes
    e = em.Einsatz.aus_json(alt)
    assert all(p.fase_mm is None for p in e.werkzeuge)
    assert all(m.fase_mm is None for p in e.werkzeuge for m in p.mulden)
    assert json.dumps(e.nach_json()).count('"fase_mm"') == 1
    eintrag = Eintrag.aus_json(json.loads((DATEN / "werkzeug.json").read_text(encoding="utf-8")))
    liste, _ = em.taschen(e, {eintrag.kennung: eintrag})
    o = em.oeffnungen(e, liste)
    assert len(o) == 1 and o[0].fase_mm == e.fase_mm and not o[0].eigen and o[0].mulden


def test_oeffnung_bleibt_beim_verschieben_erkannt():
    e, bib = _zwei()
    liste, _ = em.taschen(e, bib)
    em.oeffnung_fase_setzen(e, em.oeffnungen(e, liste)[1], 0.5)
    e.werkzeuge[1].x_mm, e.werkzeuge[1].y_mm = 25.0, 5.0
    liste, _ = em.taschen(e, bib)
    o = em.oeffnung_suchen(em.oeffnungen(e, liste), "b")
    assert o is not None and o.fase_mm == 0.5 and o.eigen
    assert em.fase_groesste(e) == 1.0


def test_ueberlappende_taschen_sind_eine_oeffnung():
    bib = {"k": Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=8.0, kennung="k")}
    e = em.Einsatz(breite=3, tiefe=2, fase_mm=1.0,
                   werkzeuge=[em.Platzierung("k", -10, 0, id="a"), em.Platzierung("k", 10, 5, id="b", fase_mm=0.4)])
    liste, _ = em.taschen(e, bib)
    o = em.oeffnungen(e, liste)
    assert len(o) == 1 and set(o[0].taschen) == {"a", "b"} and o[0].fase_mm == 0.4


def test_tasche_nahe_am_rand_mit_ueberstand_wie_ohne():
    """Block 81: Die Lippe läuft über den Überstand. Eine Tasche 2 mm vor dessen Außenrand (näher als der Einzug der
    Lippe von 2,6 mm) bekommt dieselbe Fase wie eine Tasche 2 mm vor dem Rand auf der Seite ohne Überstand, und der
    Außenrand bleibt in beiden Fällen ohne Fase. Geprüft wird spiegelbildlich an Punkten um beide Ränder."""
    bib = {"k": Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=8.0, kennung="k")}
    # Bin 3 × 2: x von −62,75 bis 62,75, rechts 10 mm Überstand bis 72,75; Taschen 42 × 22 mm (1 mm Offset)
    e = em.Einsatz(breite=3, tiefe=2, fase_mm=1.0, ueberstand={"rechts": 10.0},
                   werkzeuge=[em.Platzierung("k", 72.75 - 2.0 - 21.0, 0, id="a"),
                              em.Platzierung("k", -62.75 + 2.0 + 21.0, 0, id="b")])
    assert not [b for b in em.pruefen(e, bib) if b.art in ("wand", "ausserhalb")]
    teil, oben, warnungen, liste, schale = _koerper(e, bib, True)
    assert warnungen == [] and teil.is_valid and len(teil.solids()) == 1
    rx0, _, rx1, _ = schale.koerper_rahmen
    assert (rx0, rx1) == pytest.approx((-62.75, 72.75))
    unterschiede = []
    for d in np.arange(0.13, 4.0, 0.25):                              # Abstand vom Außenrand
        for z in np.arange(oben - 1.47, oben + 4.4, 0.25):
            for y in (-5.0, 0.0, 7.0):
                if _material(teil, rx1 - d, y, z) != _material(teil, rx0 + d, y, z):
                    unterschiede.append((round(d, 2), y, round(z, 2)))
    assert unterschiede == []
    # Außenrand ohne Fase, Lippe darüber; an der Kante unter der Lippe bleibt die Tasche scharf wie ohne Überstand,
    # auf ihrer inneren Seite ist sie gefast (1 mm)
    assert _material(teil, rx1 - 0.3, 0, oben - 0.1) and _material(teil, rx1 - 0.3, 0, oben + 1.0)
    assert _material(teil, rx1 - 2.0 + 0.3, 0, oben - 0.1)
    innen = rx1 - 2.0 - 42.0
    assert not _material(teil, innen - 0.3, 0, oben - 0.1) and _material(teil, innen - 0.3, 0, oben - 0.9)


def test_farbschicht_ohne_keil_unter_der_fase():
    e, bib = _zwei()
    teil, oben, _, liste, schale = _koerper(e, bib, True)
    schicht = ez.farbschicht(e, liste, schale, teil, False, [])
    assert schicht is not None
    assert schicht.bounding_box().max.Z < oben - 5.0                 # nur auf dem Boden, nichts an der Fase


def test_fuenf_werkzeuge_in_3_mal_2_schnell():
    bib = {"k": Eintrag("Klotz", _rechteck(30, 15), hoehe_mm=8.0, kennung="k")}
    lagen = [(-40, -18), (0, -18), (40, -18), (-20, 18), (20, 18)]
    e = em.Einsatz(breite=3, tiefe=2, fase_mm=1.0, werkzeuge=[em.Platzierung("k", x, y) for x, y in lagen])
    start = time.perf_counter()
    k = ez.einsatz_koerper(e, bib)
    dauer = time.perf_counter() - start
    assert k.teil.is_valid and k.warnungen == []
    assert dauer < 10                                                # Ziel 5 s; Spielraum für eine belastete Maschine


# 3D: Anklicken

def test_sehstrahl_trifft_das_netz():
    netz = Netz(np.array([[-10, -10, 5], [10, -10, 5], [10, 10, 5], [-10, 10, 5]], np.float32),
                np.array([[0, 1, 2], [0, 2, 3]], np.uint32))
    k = Kamera()
    k.einpassen(np.array([-10, -10, 0]), np.array([10, 10, 5]))
    k.seitenverhaeltnis = 400 / 300
    q = k.projizieren(np.array([[3.0, -4.0, 5.0]]))[0]
    x, y = (q[0] + 1) / 2 * 400, (1 - q[1]) / 2 * 300
    anfang, richtung = k.strahl(x, y, 400, 300)
    assert np.linalg.norm(richtung) == pytest.approx(1.0)
    treffer = netz.treffer(anfang, richtung)
    assert treffer is not None and np.allclose(treffer, (3.0, -4.0, 5.0), atol=1e-3)
    assert netz.treffer(anfang, -richtung) is None
