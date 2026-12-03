# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 84: Netzkern gegen B-Rep für die übrigen Testfälle (Überstand, Sockel, erhabene Schrift, Formen frei und am
Werkzeug, sparender Boden, Zange aus `tests/daten`): Volumen auf 0,5 %, Netz dicht, Hausdorff P99,9 unter 0,05 mm.

Die B-Rep-Seite ist der einfarbige Körper für STL und STEP (`einsatz_koerper(..., farben=False)`), die Netzseite
derselbe aus `netzkern_koerper(..., farben=False)`. Geprüft wird P99,9 über alle Stichproben, auch in der Fase. Der Bin kommt aus dem Zwischenspeicher, außer beim sparenden Boden
(den baut das B-Rep nur ohne gemerkten Bin). Hausdorff mit 20 000 Stichproben je Richtung, B-Rep mit 0,02 mm
tesselliert. Zusammen etwa 40 s.
"""

import json
import math
from pathlib import Path

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridfinity as g
from werkzeugkontur import netzkern as nk
from werkzeugkontur import netzvergleich as nv
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)
ZANGE = Path(__file__).parent / "daten" / "abisolierzange"


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _mit_bogen() -> Kontur:
    return Kontur([Segment((0.0, 0.0), (40.0, 0.0)), Segment((40.0, 0.0), (40.0, 16.0), 1.0),
                   Segment((40.0, 16.0), (0.0, 16.0)), Segment((0.0, 16.0), (0.0, 0.0))])


def _bib():
    return {"stab": Eintrag("Stab", _mit_bogen(), hoehe_mm=8.0, kennung="stab"),
            "klotz": Eintrag("Klotz", _rechteck(30.0, 14.0), hoehe_mm=10.0, kennung="klotz")}


def ueberstand():
    bib = _bib()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.8,
                   ueberstand={"rechts": 12.0, "vorne": 8.0},
                   werkzeuge=[em.Platzierung("stab", 20.0, -4.0)])
    return e, bib


def sockel():
    """Erhöhende Form in der Tasche (Sockel) und eine frei abziehende Form."""
    bib = _bib()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.6,
                   werkzeuge=[em.Platzierung("klotz", -12.0, 0.0)])
    em.form_anlegen(e, bib, em.FORM_KREIS, (-12.0, 0.0), 8.0, erhoehend=True, tiefe_mm=3.0)
    em.form_anlegen(e, bib, em.FORM_RECHTECK, (24.0, 0.0), 10.0, 16.0, drehung_grad=20.0)
    return e, bib


def formen_am_werkzeug():
    bib = _bib()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.8,
                   werkzeuge=[em.Platzierung("stab", 0.0, 0.0, drehung_grad=10.0)])
    em.form_anlegen(e, bib, em.FORM_KREIS, (6.0, 2.0), 6.0)                       # am Werkzeug, tiefer
    em.form_anlegen(e, bib, em.FORM_KREIS, (-30.0, 0.0), 7.0)                     # frei
    return e, bib


def erhabene_schrift():
    bib = _bib()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.6, lippe=False,
                   schrift=em.SCHRIFT_ERHABEN, werkzeuge=[em.Platzierung("klotz", -18.0, 4.0)])
    em.text_anlegen(e, bib, (-18.0, 4.0), "AB")                                    # im Taschenboden
    em.text_anlegen(e, bib, (22.0, -10.0), "XY")                                   # auf der Oberfläche
    return e, bib


def vertiefte_schrift_gedreht():
    bib = _bib()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.6,
                   werkzeuge=[em.Platzierung("stab", -10.0, 0.0, gespiegelt=True)])
    em.text_anlegen(e, bib, (24.0, 0.0), "Ä8", drehung_grad=35.0)
    return e, bib


def zonen_und_code():
    """Wie Fall c und d aus Block 82 im Kleinen: Schnittlinie mit zwei Zonen (tiefer und Sockel) und ein Code."""
    bib = _bib()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.6,
                   werkzeuge=[em.Platzierung("klotz", -10.0, 0.0)])
    p = e.werkzeuge[0]
    em.linie_anlegen(e, bib, [(-12.0, -12.0), (-12.0, 12.0)])
    links, _ = em.zone_anlegen(e, bib, p.id, (-20.0, 0.0))
    rechts, _ = em.zone_anlegen(e, bib, p.id, (-2.0, 0.0))
    links.tiefe_mm = 3.0
    rechts.erhoehend, rechts.tiefe_mm = True, 2.0
    em.code_anlegen(e, bib, (-10.0, 13.0), kante_mm=12.0)
    return e, bib


def sparender_boden():
    bib = _bib()
    e = em.Einsatz(breite=3, tiefe=2, hoehe=5, groesse_automatisch=False, boden_sparen=True, fase_mm=0.6,
                   werkzeuge=[em.Platzierung("klotz", -20.0, 15.0)])
    return e, bib


def zange():
    eintrag = Eintrag.aus_json(json.loads((ZANGE / "werkzeug.json").read_text(encoding="utf-8")))
    einsatz = em.Einsatz.aus_json(json.loads((ZANGE / "einsatz.json").read_text(encoding="utf-8")))
    einsatz.fase_mm = 2.0
    return einsatz, {eintrag.kennung: eintrag}


def faecher():
    """Bin mit Fächern (Block 88): 3 × 2, eine Längswand verschoben, mit Lippe."""
    e = em.Einsatz(breite=3, tiefe=2, hoehe=4)
    em.faecher_gleich(e, 3, 2)
    w = next(w for w in e.faecher.waende() if w.wand.achse == "x")
    e.faecher.wand_setzen(w.id, w.wand.pos + 15.0)
    return e, {}


def faecher_wand_radius():
    """Bin mit Fächern, Trennwände 2 mm mit Radius 3 mm (Block 140): T-Stöße, Kreuz, Stöße an der Außenwand."""
    from werkzeugkontur import faecher as fc
    e = em.Einsatz(breite=3, tiefe=2, hoehe=4)
    em.faecher_gleich(e, 3, 2, 2.0, 3.0)
    assert fc.zwickel(e)
    return e, {}


FAELLE = [ueberstand, sockel, formen_am_werkzeug, erhabene_schrift, vertiefte_schrift_gedreht, zonen_und_code,
          sparender_boden, zange, faecher, faecher_wand_radius]


@pytest.mark.parametrize("bauer", FAELLE, ids=[f.__name__ for f in FAELLE])
def test_netzkern_wie_brep(bauer):
    einsatz, bib = bauer()
    sparen = einsatz.boden_sparen
    k = nk.netzkern_koerper(einsatz, bib, farben=False, sparen=sparen)
    assert not any("ließ sich nicht" in w for w in k.warnungen), k.warnungen
    assert k.teil.status() == m3.Error.NoError and len(k.teil.decompose()) == 1
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(einsatz, bib, UNBEGRENZT, bin_gemerkt=not sparen, farben=False)
        assert not any("ließ sich nicht" in w for w in ref.warnungen), ref.warnungen
        v_brep = float(ref.teil.volume)
        brep = nv.brep_manifold(ref.teil, 0.02)
    assert abs(k.teil.volume() - v_brep) / v_brep < 0.005
    if sparen:
        voll = nk.netzkern_koerper(einsatz, bib, farben=False, sparen=False).teil.volume()
        assert voll - k.teil.volume() > 1000                                   # die Hohlräume sind da
    h = nv.hausdorff(k.teil, brep, k.schale.oberkante_mm, em.fase_groesste(einsatz), anzahl=20000, kante_mm=1.0)
    for richtung, werte in h.items():
        assert werte["p999"] < 0.05, (richtung, werte)


def test_zwischenspeicher_haben_grenzen():
    nk.zwischenspeicher_leeren()
    e, bib = _bib(), None
    bib = _bib()
    for i in range(nk.TASCHEN_GRENZE // 2 + 5):                               # je Lauf zwei Einträge (Fläche, Körper)
        einsatz = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, offset_mm=0.3 + i * 0.001,
                             werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
        liste, _ = em.taschen(einsatz, bib)
        nk._tasche_koerper(liste[0], 10.0)
    assert nk.zwischenspeicher_groesse()["taschen"] == nk.TASCHEN_GRENZE
    assert nk.BINS_GRENZE <= 16


def test_schrift_aus_dem_zwischenspeicher_gleich_neu_abgetastet():
    einsatz, bib = vertiefte_schrift_gedreht()
    nk.zwischenspeicher_leeren()
    a = nk.netzkern_koerper(einsatz, bib, farben=False).teil
    assert nk.statistik["schrift_neu"] == 1
    text = next(b for p in [*einsatz.werkzeuge, einsatz] for b in p.beschriftungen)
    text.x_mm += 3.0                                                         # nur verschoben
    nk.netzkern_koerper(einsatz, bib, farben=False)
    assert nk.statistik["schrift_neu"] == 1 and nk.statistik["schrift_treffer"] >= 1
    text.x_mm -= 3.0
    b = nk.netzkern_koerper(einsatz, bib, farben=False).teil
    assert b.volume() == pytest.approx(a.volume(), rel=1e-9)
    # gedrehte Zeichen liegen wie `schrift.transformieren`
    x = next(s for s in em.beschriftungen_aufloesen(einsatz, em.taschen(einsatz, bib)[0]) if s.ebene_mm is not None)
    cs = nk._zeichen_querschnitt(x)
    direkt = m3.CrossSection([np.asarray(k.punkte(nk.SCHRIFT_SCHRITT_MM)) for z, auf in zip(x.zeichen, x.auf_ebene)
                              if auf for k in z], m3.FillRule.EvenOdd)
    assert cs.area() == pytest.approx(direkt.area(), rel=1e-3)
    assert (cs ^ direkt).area() == pytest.approx(cs.area(), rel=1e-3)


def test_rueckfall_mit_warnung_bei_mulden_und_farbschicht(monkeypatch):
    einsatz, bib = formen_am_werkzeug()
    em.mulde_anlegen(einsatz, bib, (-8.0, 0.0), (8.0, 0.0), breite_mm=12.0)
    einsatz.boden_farbig = True

    def kaputt(*_a, **_k):
        raise RuntimeError("kaputt")
    monkeypatch.setattr(nk, "_mulden", kaputt)
    monkeypatch.setattr(nk, "_farbschicht", kaputt)
    k = nk.netzkern_koerper(einsatz, bib, farben=None)
    assert any(w.startswith("Griffmulden ließen sich nicht schneiden (kaputt)") for w in k.warnungen)
    assert any(w.startswith("Zweite Farbe ließ sich nicht bauen (kaputt)") for w in k.warnungen)
    assert k.farbe is None and k.grund is None and k.teil.status() == m3.Error.NoError
