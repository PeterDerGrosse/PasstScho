# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 42, 44 und 45: DXF und SVG des Einsatzes mit Griffmulden, Formen und Zonen (S33, S25, S36, S39)."""

import math
import time
import xml.etree.ElementTree as ET

import ezdxf
import numpy as np

from werkzeugkontur import einsatz_export as ex
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment, kontur_abtasten


def _rechteck(laenge=100.0, breite=20.0, x0=10.0, y0=10.0, bogen=0.0) -> Kontur:
    p = [(x0, y0), (x0 + laenge, y0), (x0 + laenge, y0 + breite), (x0, y0 + breite)]
    bulge = [0.0, bogen, 0.0, 0.0]
    return Kontur([Segment(p[i], p[(i + 1) % 4], bulge[i]) for i in range(4)])


def _bib(*eintraege) -> dict:
    return {e.kennung: e for e in eintraege}


def _stab(kennung="stab", **kw) -> Eintrag:
    return Eintrag("Stab", _rechteck(**kw), hoehe_mm=10.0, kennung=kennung)


def _flaeche(k: Kontur) -> float:
    p = kontur_abtasten(k, 0.05)
    x, y = p[:, 0], p[:, 1]
    return abs(float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)) / 2)


def _rahmen(k: Kontur) -> tuple[float, float, float, float]:
    p = kontur_abtasten(k, 0.05)
    return (*p.min(axis=0), *p.max(axis=0))


def _layer(inhalt) -> dict[str, list[Kontur]]:
    return {l.name: l.konturen for l in inhalt.weitere}


def _einsatz(mulden=(), drehung=0.0, gespiegelt=False, offset_mm=1.0) -> Einsatz:
    return Einsatz(breite=3, tiefe=1, offset_mm=offset_mm,
                   werkzeuge=[Platzierung("stab", 0.0, 0.0, drehung, gespiegelt, mulden=list(mulden))])


def test_alle_layer_und_masse_ohne_mulde():
    inhalt = ex.export_inhalt(_einsatz(), _bib(_stab()))
    layer = _layer(inhalt)
    assert list(layer) == [ex.LAYER_WERKZEUG, ex.LAYER_TASCHE, ex.LAYER_TASCHE_MULDEN, ex.LAYER_MULDEN, ex.LAYER_FORMEN,
                           ex.LAYER_ZONEN, ex.LAYER_BIN]
    assert layer[ex.LAYER_MULDEN] == [] and layer[ex.LAYER_FORMEN] == [] and layer[ex.LAYER_ZONEN] == []
    # Werkzeug 100 × 20 mittig um die Platzierung (0, 0), Tasche 1 mm Offset ringsum
    x0, y0, x1, y1 = _rahmen(layer[ex.LAYER_WERKZEUG][0])
    assert abs(x0 + 50) < 1e-6 and abs(x1 - 50) < 1e-6 and abs(y0 + 10) < 1e-6 and abs(y1 - 10) < 1e-6
    x0, y0, x1, y1 = _rahmen(layer[ex.LAYER_TASCHE][0])
    assert abs(x0 + 51) < 0.1 and abs(x1 - 51) < 0.1 and abs(y0 + 11) < 0.1 and abs(y1 - 11) < 0.1
    # ohne Mulde ist die Schnittkontur die Tasche
    assert layer[ex.LAYER_TASCHE_MULDEN] == layer[ex.LAYER_TASCHE]
    # Bin 3 × 1: 125,5 × 41,5 mm mittig, Ecken als Bögen
    x0, y0, x1, y1 = _rahmen(layer[ex.LAYER_BIN][0])
    assert abs(x1 - x0 - 125.5) < 0.01 and abs(y1 - y0 - 41.5) < 0.01 and abs(x0 + x1) < 1e-6
    assert layer[ex.LAYER_BIN][0].anzahl_boegen == 4


def test_boegen_des_werkzeugs_bleiben_boegen():
    e = _stab(bogen=0.5)
    inhalt = ex.export_inhalt(_einsatz(), _bib(e))
    roh = _layer(inhalt)[ex.LAYER_WERKZEUG][0]
    assert roh.anzahl_boegen == 1
    # gespiegelt: Wölbrichtung kehrt um
    gespiegelt = _layer(ex.export_inhalt(_einsatz(gespiegelt=True), _bib(e)))[ex.LAYER_WERKZEUG][0]
    assert [s.bulge for s in gespiegelt.segmente if s.ist_bogen] == [-0.5]


def test_mulde_aendert_schnittkontur_nicht_die_tasche():
    # Mulde quer über die Mitte des Stabs: Achse im Rahmen des Werkzeugs (60, 0)–(60, 40), Werkzeug y 10 bis 30
    mulde = em.Griffmulde(60, 0, 60, 40, breite_mm=20.0)
    ohne = _layer(ex.export_inhalt(_einsatz(), _bib(_stab())))
    mit = _layer(ex.export_inhalt(_einsatz([mulde]), _bib(_stab())))
    assert [_rahmen(k) for k in mit[ex.LAYER_TASCHE]] == [_rahmen(k) for k in ohne[ex.LAYER_TASCHE]]
    assert len(mit[ex.LAYER_MULDEN]) == 1
    m = mit[ex.LAYER_MULDEN][0]
    assert m.anzahl_boegen == 2
    # Langloch: 20 breit, Achse 40 lang → 20 × 60 mm, Fläche 40·20 + π·10²
    x0, y0, x1, y1 = _rahmen(m)
    assert abs(x1 - x0 - 20) < 0.01 and abs(y1 - y0 - 60) < 0.01
    assert abs(_flaeche(m) - (800 + math.pi * 100)) < 1.0
    # Schnittkontur: eine Fläche, Rahmen von Tasche und Mulde zusammen, Fläche Tasche + Mulde − Überlappung
    schnitt = mit[ex.LAYER_TASCHE_MULDEN]
    assert len(schnitt) == 1
    x0, y0, x1, y1 = _rahmen(schnitt[0])
    assert abs(x0 + 51) < 0.15 and abs(x1 - 51) < 0.15 and abs(y0 + 30) < 0.15 and abs(y1 - 30) < 0.15
    tasche = _flaeche(ohne[ex.LAYER_TASCHE][0])
    erwartet = tasche + _flaeche(m) - 20 * 22                    # Überlappung: Muldenbreite × Taschenhöhe
    assert abs(_flaeche(schnitt[0]) - erwartet) < 5.0
    # ohne Rundung: an der Ecke zwischen Mulde und Tasche bleibt die Kante scharf (kein Material zusätzlich weg)
    punkte = kontur_abtasten(schnitt[0], 0.05)
    ecke = np.array([10.0 + 0.5, 11.0 + 0.5])                    # knapp neben der Ecke Mulde/Taschenkante, im Material
    assert np.min(np.hypot(*(punkte - ecke).T)) < 1.0


def test_mulde_wandert_mit_drehung():
    mulde = em.Griffmulde(60, 20, 60, 20, breite_mm=10.0)        # runde Mulde mitten auf dem Stab
    layer = _layer(ex.export_inhalt(_einsatz([mulde], drehung=90.0), _bib(_stab())))
    x0, y0, x1, y1 = _rahmen(layer[ex.LAYER_MULDEN][0])
    assert abs((x0 + x1) / 2) < 0.01 and abs((y0 + y1) / 2) < 0.01 and abs(x1 - x0 - 10) < 0.01
    # gedrehte Tasche steht hochkant
    x0, y0, x1, y1 = _rahmen(layer[ex.LAYER_TASCHE][0])
    assert abs(y1 - y0 - 102) < 0.2 and abs(x1 - x0 - 22) < 0.2
    # die Mulde liegt ganz in der Tasche: Schnittkontur gleich der Tasche
    assert len(layer[ex.LAYER_TASCHE_MULDEN]) == 1
    assert abs(_flaeche(layer[ex.LAYER_TASCHE_MULDEN][0]) - _flaeche(layer[ex.LAYER_TASCHE][0])) < 3.0


def test_freie_mulde_und_zweite_tasche_ohne_mulde():
    links = _stab("links", laenge=40.0)
    rechts = _stab("rechts", laenge=40.0)
    e = Einsatz(breite=3, tiefe=1, werkzeuge=[Platzierung("links", -30.0, 0.0), Platzierung("rechts", 30.0, 0.0)],
                mulden=[em.Griffmulde(-30, 0, -30, 0, breite_mm=10.0)])
    e.werkzeuge[0].mulden.append(em.Griffmulde(30, 20, 30, 40))   # rechts aus der Tasche heraus
    layer = _layer(ex.export_inhalt(e, _bib(links, rechts)))
    assert len(layer[ex.LAYER_MULDEN]) == 2
    # links: Tasche + Mulde vereinigt (die freie Mulde liegt darin), rechts: Tasche unverändert
    assert len(layer[ex.LAYER_TASCHE_MULDEN]) == 2
    assert layer[ex.LAYER_TASCHE][1] in layer[ex.LAYER_TASCHE_MULDEN]


def test_fehlendes_werkzeug_faellt_weg():
    layer = _layer(ex.export_inhalt(_einsatz(), {}))
    assert layer[ex.LAYER_WERKZEUG] == [] and layer[ex.LAYER_TASCHE_MULDEN] == []
    assert len(layer[ex.LAYER_BIN]) == 1


def test_dxf_und_svg_schreiben(tmp_path):
    e = _einsatz([em.Griffmulde(60, 0, 60, 40)])
    e.werkzeuge[0].formen.append(em.Form(em.FORM_KREIS, 30, 20, 6))
    e.werkzeuge[0].linien.append(em.Schnittlinie([(40, 0), (40, 40)]))
    e.werkzeuge[0].zonen.append(em.Zone(20, 20, tiefe_mm=2.0))
    pfade = ex.schreiben(e, _bib(_stab()), tmp_path / "Einsatz 3x1x3.stl")
    assert [p.name for p in pfade] == ["Einsatz 3x1x3.dxf", "Einsatz 3x1x3.svg"]
    doc = ezdxf.readfile(pfade[0])
    assert doc.header["$INSUNITS"] == 4
    layer = {p.dxf.layer for p in doc.modelspace().query("LWPOLYLINE")}
    assert layer == {ex.LAYER_WERKZEUG, ex.LAYER_TASCHE, ex.LAYER_TASCHE_MULDEN, ex.LAYER_MULDEN, ex.LAYER_FORMEN,
                     ex.LAYER_ZONEN, ex.LAYER_BIN}
    assert all(p.closed for p in doc.modelspace().query("LWPOLYLINE"))
    wurzel = ET.parse(pfade[1]).getroot()
    gruppen = [g.attrib["id"] for g in wurzel.iter("{http://www.w3.org/2000/svg}g")]
    assert gruppen == [ex.LAYER_WERKZEUG, ex.LAYER_TASCHE, ex.LAYER_TASCHE_MULDEN, ex.LAYER_MULDEN, ex.LAYER_FORMEN,
                       ex.LAYER_ZONEN, ex.LAYER_BIN]
    # Zeichenfläche umfasst den Bin (125,5 mm) mit Rand
    assert float(wurzel.attrib["width"].removesuffix("mm")) > 125.5


def test_dichte_kontur_schnell():
    """Polygon mit Tausenden Stücken (wie die Abisolierzange): Export in wenigen Sekunden."""
    w = np.linspace(0, 2 * math.pi, 3000, endpoint=False)
    r = 30 + 2 * np.sin(40 * w)
    p = np.column_stack([60 + r * np.cos(w), 40 + r * np.sin(w)])
    kontur = Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % len(p)])) for i in range(len(p))])
    e = Einsatz(breite=2, tiefe=2, werkzeuge=[Platzierung("zange", mulden=[em.Griffmulde(60, 0, 60, 80)])])
    start = time.perf_counter()
    layer = _layer(ex.export_inhalt(e, _bib(Eintrag("Zange", kontur, hoehe_mm=10.0, kennung="zange"))))
    assert time.perf_counter() - start < 10.0
    assert len(layer[ex.LAYER_TASCHE_MULDEN]) == 1
    assert len(layer[ex.LAYER_TASCHE_MULDEN][0].segmente) < 3000


def test_svg_zeichenflaeche_umfasst_boegen(tmp_path):
    """Ein Halbkreis ragt über seine Endpunkte hinaus; die Zeichenfläche muss ihn trotzdem ganz zeigen."""
    from werkzeugkontur.export import ExportInhalt, Layer, svg_schreiben
    halbkreis = Kontur([Segment((10.0, 0.0), (-10.0, 0.0), 1.0), Segment((-10.0, 0.0), (10.0, 0.0))])
    pfad = tmp_path / "bogen.svg"
    svg_schreiben(ExportInhalt([], weitere=[Layer("x", [halbkreis])]), pfad)
    wurzel = ET.parse(pfad).getroot()
    assert float(wurzel.attrib["height"].removesuffix("mm")) >= 10.0 + 2 * 5.0 - 0.01


# Formen (S39): eigener Layer, Umrisse ohne Tiefe

def test_formen_layer_kreis_und_rechteck_mit_boegen():
    e = _einsatz(drehung=90.0)
    e.werkzeuge[0].formen += [em.Form(em.FORM_KREIS, 30, 20, 6),                                   # Rahmen um (60, 20)
                              em.Form(em.FORM_RECHTECK, 80, 20, 12, 6, drehung_grad=10, eckenradius_mm=1.5,
                                      erhoehend=True)]
    e.formen.append(em.Form(em.FORM_RECHTECK, -50, 0, 8, 8))
    layer = _layer(ex.export_inhalt(e, _bib(_stab())))
    kreis, rechteck, frei = layer[ex.LAYER_FORMEN]
    assert kreis.anzahl_boegen == 2 and abs(_flaeche(kreis) - math.pi * 9) < 0.05
    x0, y0, x1, y1 = _rahmen(kreis)                                  # um 90° gedreht: Mitte bei (0, −30)
    assert abs((x0 + x1) / 2) < 1e-6 and abs((y0 + y1) / 2 + 30) < 1e-6
    assert rechteck.anzahl_boegen == 4 and len(rechteck.segmente) == 8
    assert abs(_flaeche(rechteck) - (72 - (4 - math.pi) * 1.5 ** 2)) < 0.05
    assert frei.anzahl_boegen == 0 and len(frei.segmente) == 4 and abs(_flaeche(frei) - 64) < 1e-6
    # die Umrisse decken sich mit dem Modell
    for k, f in zip(layer[ex.LAYER_FORMEN], em.formen(e, _bib(_stab()))):
        assert np.allclose(_rahmen(k), (*f.umriss().min(axis=0), *f.umriss().max(axis=0)), atol=0.02)
    # Formen ändern Tasche und Schnittkontur nicht, freie Formen ohne Wirkung fehlen
    ohne = _layer(ex.export_inhalt(_einsatz(drehung=90.0), _bib(_stab())))
    assert layer[ex.LAYER_TASCHE] == ohne[ex.LAYER_TASCHE] and layer[ex.LAYER_TASCHE_MULDEN] == ohne[ex.LAYER_TASCHE_MULDEN]
    e.formen[0].erhoehend = True
    assert len(_layer(ex.export_inhalt(e, _bib(_stab())))[ex.LAYER_FORMEN]) == 2


def test_zonen_layer_nur_mit_stufe():
    """Layer „Zonen“: Umrisse der wirksamen Zonen mit Stufe ungleich 0, ohne Tiefe; sie wandern mit dem Werkzeug."""
    e = _einsatz(drehung=90.0, gespiegelt=True)                      # Stab 100 × 20, Rahmen x 10 … 110, y 10 … 30
    p = e.werkzeuge[0]
    p.linien += [em.Schnittlinie([(40, 0), (40, 40)]), em.Schnittlinie([(80, 0), (82, 40)]),
                 em.Schnittlinie([(60, 35), (60, 50)])]                # die dritte erreicht die Tasche nicht: ungültig
    p.zonen += [em.Zone(20, 20, tiefe_mm=3.0), em.Zone(60, 20, erhoehend=True, tiefe_mm=2.0),
                em.Zone(100, 20)]                                    # Stufe 0: nur gewählt, nicht im Layer
    layer = _layer(ex.export_inhalt(e, _bib(_stab())))
    zonen = layer[ex.LAYER_ZONEN]
    aufgeloest = em.zonen(e, _bib(_stab()))
    assert len(zonen) == 2 and all(k.anzahl_boegen == 0 for k in zonen)
    # tiefe Zone: x 9 … 40 im Rahmen (mit 1 mm Offset), 22 breit; gedreht und gespiegelt im Bin
    assert abs(_flaeche(zonen[0]) - 31 * 22) < 1.0 and abs(_flaeche(zonen[1]) - 41 * 22) < 1.0
    for k, z in zip(zonen, aufgeloest):
        assert np.allclose(_rahmen(k), (*z.umriss.min(axis=0), *z.umriss.max(axis=0)), atol=1e-6)
    x0, y0, x1, y1 = _rahmen(zonen[0])                               # um 90° gedreht: oben im Bin
    assert abs(x1 - x0 - 22) < 0.2 and y0 > 0
