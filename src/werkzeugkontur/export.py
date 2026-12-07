# SPDX-License-Identifier: GPL-3.0-or-later
"""DXF und SVG schreiben (Lastenheft F21 bis F26).

DXF: Einheit Millimeter, jede Kontur eine geschlossene LWPOLYLINE, Bögen als
Bulge. Layer: "Kontur" (fertig, mit Offset), optional "Kontur_roh" und
"Referenz" (Blattumriss), "Linie" (Linienebene, Block 144, nur wenn es eine gibt). Weitere Layer (`Layer`) hängt der Einsatz an (S33): Werkzeug, Tasche, Tasche mit
Griffmulden, Mulden, Bin.

SVG: Einheit Millimeter (width/height in mm, viewBox in mm), y-Achse gespiegelt,
damit das Blatt wie im Foto aussieht. Bögen als Pfad-Bogenbefehle.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

import ezdxf

from .geometrie import Kontur, Segment, kontur_abtasten

LAYER_KONTUR = "Kontur"
LAYER_ROH = "Kontur_roh"
LAYER_REFERENZ = "Referenz"
LAYER_LINIE = "Linie"                     # Linienebene der Werkzeuge (Block 144)
LINIE_FARBE_DXF = 3                       # grün, nächster AutoCAD-Farbindex zum Lime der Oberfläche
LINIE_FARBE_SVG = "#a8e600"               # Lime wie `stil` (Schlüssel `linie`)


def linien_layer(konturen: list[Kontur]) -> list["Layer"]:
    """Layer „Linie“ mit den Konturen der Linienebenen; leer ohne Linie (der Layer fehlt dann ganz)."""
    return [Layer(LAYER_LINIE, list(konturen), LINIE_FARBE_DXF, LINIE_FARBE_SVG, 0.2)] if konturen else []

# AutoCAD-Farbindizes, nur zur Unterscheidung in Fusion: weiß/schwarz, grau, blau
_LAYER_FARBEN = {LAYER_KONTUR: 7, LAYER_ROH: 8, LAYER_REFERENZ: 5}


@dataclass
class Layer:
    """Benannter Layer mit eigenen Farben (DXF: AutoCAD-Farbindex, SVG: Strichfarbe und -stärke in mm)."""

    name: str
    konturen: list[Kontur]
    farbe_dxf: int = 7
    farbe_svg: str = "#000000"
    staerke_mm: float = 0.3


@dataclass
class ExportInhalt:
    konturen: list[Kontur]
    rohkonturen: list[Kontur] = field(default_factory=list)
    blatt_breite_mm: float | None = None   # Blattgröße: Zeichenfläche der SVG
    blatt_hoehe_mm: float | None = None
    blattrahmen: bool = False              # Blattumriss als Layer "Referenz" mit ausgeben
    weitere: list[Layer] = field(default_factory=list)   # nach den Standard-Layern, leere fallen weg


def _blattrahmen(inhalt: ExportInhalt) -> Kontur | None:
    if not inhalt.blattrahmen or inhalt.blatt_breite_mm is None or inhalt.blatt_hoehe_mm is None:
        return None
    b, h = inhalt.blatt_breite_mm, inhalt.blatt_hoehe_mm
    ecken = [(0.0, 0.0), (b, 0.0), (b, h), (0.0, h)]
    return Kontur([Segment(ecken[i], ecken[(i + 1) % 4]) for i in range(4)])


def dxf_schreiben(inhalt: ExportInhalt, pfad: str | Path) -> None:
    doc = ezdxf.new("R2010", setup=False)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = ezdxf.units.MM
    msp = doc.modelspace()

    def polylinie(kontur: Kontur, layer: str, farbe: int | None = None) -> None:
        if layer not in doc.layers:
            doc.layers.add(layer, color=_LAYER_FARBEN.get(layer, 7) if farbe is None else farbe)
        punkte = [(s.start[0], s.start[1], s.bulge) for s in kontur.segmente]
        msp.add_lwpolyline(punkte, format="xyb", close=True, dxfattribs={"layer": layer})

    for kontur in inhalt.konturen:
        polylinie(kontur, LAYER_KONTUR)
    for kontur in inhalt.rohkonturen:
        polylinie(kontur, LAYER_ROH)
    rahmen = _blattrahmen(inhalt)
    if rahmen is not None:
        polylinie(rahmen, LAYER_REFERENZ)
    for layer in inhalt.weitere:
        for kontur in layer.konturen:
            polylinie(kontur, layer.name, layer.farbe_dxf)
    doc.saveas(Path(pfad))


def _svg_pfad(kontur: Kontur, hoehe_mm: float) -> str:
    """SVG-Pfadtext einer Kontur; y wird gespiegelt (SVG zählt y nach unten)."""
    def p(punkt: tuple[float, float]) -> str:
        return f"{punkt[0]:.3f} {hoehe_mm - punkt[1]:.3f}"

    teile = [f"M {p(kontur.segmente[0].start)}"]
    for s in kontur.segmente:
        if not s.ist_bogen:
            teile.append(f"L {p(s.ende)}")
            continue
        winkel = 4 * math.atan(abs(s.bulge))
        radius = s.radius()
        grosser_bogen = 1 if winkel > math.pi else 0
        # Bulge > 0 heißt gegen den Uhrzeigersinn (y nach oben). Die Spiegelung ändert das Bild nicht,
        # der Bogen läuft auch auf dem Bildschirm gegen den Uhrzeigersinn; SVG-Sweep 1 ist dort im
        # Uhrzeigersinn (positive Winkel bei y nach unten), also Sweep 0.
        sweep = 0 if s.bulge > 0 else 1
        teile.append(f"A {radius:.3f} {radius:.3f} 0 {grosser_bogen} {sweep} {p(s.ende)}")
    teile.append("Z")
    return " ".join(teile)


def svg_schreiben(inhalt: ExportInhalt, pfad: str | Path) -> None:
    alle = inhalt.konturen + inhalt.rohkonturen + [k for layer in inhalt.weitere for k in layer.konturen]
    if inhalt.blatt_breite_mm is not None and inhalt.blatt_hoehe_mm is not None:
        x0, y0, breite, hoehe = 0.0, 0.0, inhalt.blatt_breite_mm, inhalt.blatt_hoehe_mm
    else:
        # abgetastet, damit Bögen, die über ihre Endpunkte hinausragen, in der Zeichenfläche liegen
        punkte = [pt for k in alle for pt in kontur_abtasten(k, 0.5)] or [(0.0, 0.0)]
        xs, ys = [q[0] for q in punkte], [q[1] for q in punkte]
        rand = 5.0
        x0, y0 = min(xs) - rand, min(ys) - rand
        breite, hoehe = max(xs) - x0 + rand, max(ys) - y0 + rand
    hoehe_gesamt = y0 + hoehe

    zeilen = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite:.3f}mm" height="{hoehe:.3f}mm" '
        f'viewBox="{x0:.3f} {hoehe_gesamt - (y0 + hoehe):.3f} {breite:.3f} {hoehe:.3f}">',
    ]
    gruppen = []
    if inhalt.konturen or not inhalt.weitere:
        gruppen.append((LAYER_KONTUR, inhalt.konturen, "#000000", 0.3))
    if inhalt.rohkonturen:
        gruppen.append((LAYER_ROH, inhalt.rohkonturen, "#888888", 0.2))
    rahmen = _blattrahmen(inhalt)
    if rahmen is not None:
        gruppen.append((LAYER_REFERENZ, [rahmen], "#3366cc", 0.2))
    gruppen += [(l.name, l.konturen, l.farbe_svg, l.staerke_mm) for l in inhalt.weitere if l.konturen]
    for name, konturen, farbe, staerke in gruppen:
        zeilen.append(f'  <g id="{escape(name)}" fill="none" stroke="{farbe}" stroke-width="{staerke}">')
        for kontur in konturen:
            zeilen.append(f'    <path d="{_svg_pfad(kontur, hoehe_gesamt)}"/>')
        zeilen.append("  </g>")
    zeilen.append("</svg>")
    Path(pfad).write_text("\n".join(zeilen) + "\n", encoding="utf-8")
