# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 6: DXF und SVG (Lastenheft F21 bis F26) und der Durchlauf über pipeline."""

import math
import xml.etree.ElementTree as ET

import ezdxf
import numpy as np
import pytest
from ezdxf.math import bulge_radius

from conftest import MESSSCHIEBER_BREITE_MM, TOLERANZ_MM
from werkzeugkontur.export import LAYER_KONTUR, LAYER_REFERENZ, LAYER_ROH, ExportInhalt, dxf_schreiben, svg_schreiben
from werkzeugkontur.geometrie import Darstellung, Kontur, Segment, vereinfachen_geometrie
from werkzeugkontur import pipeline


def _quadrat_kontur(x0, y0, kante):
    e = [(x0, y0), (x0 + kante, y0), (x0 + kante, y0 + kante), (x0, y0 + kante)]
    return Kontur([Segment(e[i], e[(i + 1) % 4]) for i in range(4)])


def _kreis_kontur(mx, my, r):
    n = int(2 * math.pi * r / 0.1)
    w = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return vereinfachen_geometrie(np.stack([mx + r * np.cos(w), my + r * np.sin(w)], axis=1), 0.05)


def test_dxf_einheiten_und_layer(tmp_path):
    pfad = tmp_path / "test.dxf"
    dxf_schreiben(ExportInhalt([_quadrat_kontur(10, 20, 30)], [_quadrat_kontur(11, 21, 28)], 210, 297, blattrahmen=True), pfad)
    doc = ezdxf.readfile(pfad)
    assert doc.header["$INSUNITS"] == 4          # Millimeter
    layer = {e.dxf.layer for e in doc.modelspace()}
    assert layer == {LAYER_KONTUR, LAYER_ROH, LAYER_REFERENZ}


def test_dxf_polylinie_geschlossen_und_masshaltig(tmp_path):
    pfad = tmp_path / "test.dxf"
    dxf_schreiben(ExportInhalt([_quadrat_kontur(10, 20, 30)]), pfad)
    doc = ezdxf.readfile(pfad)
    polylinien = list(doc.modelspace().query("LWPOLYLINE"))
    assert len(polylinien) == 1
    p = polylinien[0]
    assert p.closed
    punkte = [(x, y) for x, y, _ in p.get_points(format="xyb")]
    assert sorted(punkte) == [(10, 20), (10, 50), (40, 20), (40, 50)]


def test_dxf_boegen_als_bulge(tmp_path):
    pfad = tmp_path / "kreis.dxf"
    dxf_schreiben(ExportInhalt([_kreis_kontur(50, 50, 15)]), pfad)
    doc = ezdxf.readfile(pfad)
    p = doc.modelspace().query("LWPOLYLINE")[0]
    punkte = p.get_points(format="xyb")
    assert all(abs(b) > 0 for _, _, b in punkte)
    for (x1, y1, b), (x2, y2, _) in zip(punkte, punkte[1:] + punkte[:1]):
        assert abs(bulge_radius((x1, y1), (x2, y2), b) - 15) < 0.1


def test_svg_mm_und_struktur(tmp_path):
    pfad = tmp_path / "test.svg"
    svg_schreiben(ExportInhalt([_quadrat_kontur(10, 20, 30), _kreis_kontur(100, 100, 10)], [], 210, 297), pfad)
    wurzel = ET.parse(pfad).getroot()
    assert wurzel.attrib["width"] == "210.000mm" and wurzel.attrib["height"] == "297.000mm"
    assert wurzel.attrib["viewBox"] == "0.000 0.000 210.000 297.000"
    pfade = [e.attrib["d"] for e in wurzel.iter("{http://www.w3.org/2000/svg}path")]
    assert len(pfade) == 2
    # y gespiegelt: Punkt (10, 20) liegt in SVG bei y = 297 - 20 = 277
    assert pfade[0].startswith("M 10.000 277.000")
    assert " A " in pfade[1] and pfade[1].endswith("Z")


@pytest.mark.parametrize("bulge, innen, aussen", [(1.0, (50, 57), (50, 43)), (-1.0, (50, 43), (50, 57))])
def test_svg_bogen_auf_der_richtigen_seite(tmp_path, bulge, innen, aussen):
    """Halbkreis von (60, 50) nach (40, 50): Bulge > 0 läuft gegen den Uhrzeigersinn über (50, 60), < 0 über (50, 40).

    Ein Vollkreis aus zwei Halbkreisen sieht auch mit verkehrtem Drehsinn richtig aus; erst ein halber
    Kreis zeigt, ob der Bogen auf der richtigen Seite liegt. Gerendert wird das SVG mit Qt.
    """
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication
    # QApplication, nicht QGuiApplication: Die Instanz bleibt für alle folgenden Tests, und ohne QApplication beendet
    # Qt den Prozess beim ersten Widget hart (0xC0000409, Block 107)
    QApplication.instance() or QApplication([])

    halbkreis = Kontur([Segment((60.0, 50.0), (40.0, 50.0), bulge), Segment((40.0, 50.0), (60.0, 50.0))])
    pfad = tmp_path / "halbkreis.svg"
    svg_schreiben(ExportInhalt([halbkreis], [], 100, 100), pfad)
    text = pfad.read_text(encoding="utf-8").replace('fill="none"', 'fill="black"')
    renderer = QSvgRenderer(text.encode("utf-8"))
    assert renderer.isValid()
    bild = QImage(1000, 1000, QImage.Format_RGB32)          # 10 px je mm
    bild.fill(QColor("white"))
    maler = QPainter(bild)
    renderer.render(maler, QRectF(0, 0, 1000, 1000))
    maler.end()

    def schwarz(punkt_mm) -> bool:
        x, y = punkt_mm
        return QColor(bild.pixel(int(x * 10), int((100 - y) * 10))).lightness() < 128

    assert schwarz(innen) and not schwarz(aussen)


@pytest.fixture(scope="module")
def ergebnis(beispielbild_pfad):
    v = pipeline.vorbereiten(beispielbild_pfad)
    return pipeline.analysieren(v, pipeline.Einstellungen())


def test_pipeline_beispielbild(ergebnis):
    assert ergebnis.vorbereitet.quadrat is not None
    assert len(ergebnis.werkzeuge) == 1
    w = ergebnis.werkzeuge[0]
    assert abs(w.abmessungen.breite_mm - MESSSCHIEBER_BREITE_MM) <= TOLERANZ_MM
    assert w.abmessungen.gridfinity_laenge == 6 and w.abmessungen.gridfinity_breite == 2
    assert not any("berührt" in warnung for warnung in ergebnis.warnungen)
    # Fertige Kontur hat deutlich weniger Punkte als die dichte Rohkontur
    assert 20 < len(w.kontur.segmente) < len(w.roh_mm) / 5


def test_pipeline_offset_vergroessert(beispielbild_pfad, ergebnis):
    mit = pipeline.analysieren(ergebnis.vorbereitet, pipeline.Einstellungen(offset_mm=1.0))
    assert abs(mit.werkzeuge[0].abmessungen.laenge_mm - ergebnis.werkzeuge[0].abmessungen.laenge_mm - 2.0) < 0.15
    assert abs(mit.werkzeuge[0].abmessungen.breite_mm - ergebnis.werkzeuge[0].abmessungen.breite_mm - 2.0) < 0.15


def test_pipeline_geometrie(ergebnis):
    polygon = pipeline.analysieren(ergebnis.vorbereitet, pipeline.Einstellungen(darstellung=Darstellung.POLYGON))
    mit = pipeline.analysieren(ergebnis.vorbereitet, pipeline.Einstellungen(darstellung=Darstellung.GEOMETRIE))
    k = mit.werkzeuge[0].kontur
    assert polygon.werkzeuge[0].kontur.anzahl_boegen == 0
    assert k.anzahl("gerade") >= 4
    assert len(k.segmente) < len(polygon.werkzeuge[0].kontur.segmente)


def test_pipeline_export_dxf_und_svg(tmp_path, ergebnis):
    pfade = pipeline.exportieren(ergebnis, {"svg": tmp_path / "Messschieber.svg", "dxf": tmp_path / "Messschieber.dxf"})
    assert [p.suffix for p in pfade] == [".dxf", ".svg"]
    doc = ezdxf.readfile(pfade[0])
    polylinien = list(doc.modelspace().query("LWPOLYLINE"))
    assert {p.dxf.layer for p in polylinien} == {LAYER_KONTUR}          # kein Rahmen, keine Rohkontur
    kontur = polylinien[0]
    xs = [x for x, _, _ in kontur.get_points(format="xyb")]
    ys = [y for _, y, _ in kontur.get_points(format="xyb")]
    # Nullpunkt unten links, Werkzeug liegt oben rechts auf dem Blatt
    assert 90 < min(xs) < 100 and 170 < max(xs) < 180
    assert 10 < min(ys) < 20 and 250 < max(ys) < 260
    # Nur SVG: keine DXF; fertige Pfade, ein Punkt im Namen bleibt (Block 114)
    assert [p.name for p in pipeline.exportieren(ergebnis, {"svg": tmp_path / "Zange 1.5.svg"})] == ["Zange 1.5.svg"]
    assert not list(tmp_path.glob("Zange*.dxf"))
    assert pipeline.exportieren(ergebnis, {}) == []
    with pytest.raises(ValueError):
        pipeline.exportieren(ergebnis, {"stl": tmp_path / "x.stl"})


def test_pipeline_inaktives_werkzeug_wird_nicht_exportiert(tmp_path, ergebnis):
    ergebnis.werkzeuge[0].werkzeug.aktiv = False
    pipeline.exportieren(ergebnis, {"dxf": tmp_path / "leer.dxf"})
    assert len(ezdxf.readfile(tmp_path / "leer.dxf").modelspace()) == 0
    ergebnis.werkzeuge[0].werkzeug.aktiv = True
