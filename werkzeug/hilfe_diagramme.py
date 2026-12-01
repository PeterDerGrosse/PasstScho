# SPDX-License-Identifier: GPL-3.0-or-later
"""Diagramme der Hilfe als SVG zeichnen (Block 137): schematische Skizzen im Stil der Foto-Tipps, ohne Text, damit sie
in jeder Sprache passen. Farben aus `stil.DUNKEL` und `stil.HELL`.

    PYTHONPATH=src .venv/Scripts/python.exe werkzeug/hilfe_diagramme.py

schreibt `src/werkzeugkontur/hilfe/bilder/<diagramm>_<modus>.svg` für alle Namen in `hilfe_inhalt.DIAGRAMME`. Die
Dateien sind eingecheckt; das Skript nur nach einer Änderung hier laufen lassen. Nur Elemente, die QSvgRenderer
(SVG Tiny 1.2) zeichnet."""

from __future__ import annotations

import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "src"))

from werkzeugkontur.hilfe_inhalt import DIAGRAMME  # noqa: E402
from werkzeugkontur.stil import DUNKEL, HELL  # noqa: E402

ZIEL = HIER.parent / "src" / "werkzeugkontur" / "hilfe" / "bilder"
BREITE, HOEHE = 420, 230


def farben(modus: str) -> dict[str, str]:
    s = DUNKEL if modus == "dunkel" else HELL
    return {"karte": s["karte"], "rand": s["rahmen_hell"], "boden": s["bildflaeche"], "akzent": s["akzent"],
            "mass": s["text"], "werkzeug": "#8a929e" if modus == "dunkel" else "#6b7280",
            "werkzeug_dunkel": "#5a626e" if modus == "dunkel" else "#4a515c"}


def _pfeil(x1: float, x2: float, y: float, farbe: str) -> str:
    """Maßpfeil waagrecht zwischen x1 und x2 mit Spitzen an beiden Enden und Begrenzungsstrichen."""
    s = 5
    return (f'<line x1="{x1}" y1="{y - 14}" x2="{x1}" y2="{y + 14}" stroke="{farbe}" stroke-width="1.5"/>'
            f'<line x1="{x2}" y1="{y - 14}" x2="{x2}" y2="{y + 14}" stroke="{farbe}" stroke-width="1.5"/>'
            f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{farbe}" stroke-width="2"/>'
            f'<path d="M{x1},{y} L{x1 + s},{y - s} L{x1 + s},{y + s} Z" fill="{farbe}"/>'
            f'<path d="M{x2},{y} L{x2 - s},{y - s} L{x2 - s},{y + s} Z" fill="{farbe}"/>')


def offset(f: dict[str, str]) -> str:
    """Draufsicht: Werkzeug (grau) in der Tasche (gestrichelte Wand in Akzentblau), der Abstand rundum ist der
    Offset; links und rechts je ein Maßpfeil."""
    a = 34                                                   # Offset in der Zeichnung
    wx, wy, ww, wh = 110, 70, 200, 90                        # Werkzeug
    teile = [
        f'<rect x="0.5" y="0.5" width="{BREITE - 1}" height="{HOEHE - 1}" rx="14" fill="{f["karte"]}"'
        f' stroke="{f["rand"]}" stroke-width="1"/>',
        f'<rect x="40" y="24" width="{BREITE - 80}" height="{HOEHE - 48}" rx="10" fill="{f["boden"]}"/>',
        f'<rect x="{wx - a}" y="{wy - a}" width="{ww + 2 * a}" height="{wh + 2 * a}" rx="{12 + a}"'
        f' fill="{f["karte"]}" stroke="{f["akzent"]}" stroke-width="2.5" stroke-dasharray="8 5"/>',
        f'<rect x="{wx}" y="{wy}" width="{ww}" height="{wh}" rx="12" fill="{f["werkzeug"]}"/>',
        f'<circle cx="{wx + 46}" cy="{wy + wh / 2}" r="13" fill="{f["werkzeug_dunkel"]}"/>',
        f'<line x1="{wx + 80}" y1="{wy + wh / 2}" x2="{wx + ww - 24}" y2="{wy + wh / 2}"'
        f' stroke="{f["werkzeug_dunkel"]}" stroke-width="3" stroke-linecap="round"/>',
        _pfeil(wx - a, wx, wy + wh / 2, f["mass"]),
        _pfeil(wx + ww, wx + ww + a, wy + wh / 2, f["mass"]),
    ]
    return "".join(teile)


ZEICHNER = {"offset": offset}


def svg(name: str, modus: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" version="1.2" baseProfile="tiny" width="{BREITE}"'
            f' height="{HOEHE}" viewBox="0 0 {BREITE} {HOEHE}">\n<title>{name}</title>\n'
            f'{ZEICHNER[name](farben(modus))}\n</svg>\n')


def main() -> int:
    for name in DIAGRAMME:
        for modus in ("dunkel", "hell"):
            (ZIEL / f"{name}_{modus}.svg").write_text(svg(name, modus), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
