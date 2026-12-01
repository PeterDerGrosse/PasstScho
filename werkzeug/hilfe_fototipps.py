# SPDX-License-Identifier: GPL-3.0-or-later
"""Foto-Tipps der Hilfe als SVG zeichnen (Block 133, S103): je Tipp ein Bild mit „richtig“ links und „falsch“ rechts,
im Stil der Hilfe-Karten (Karte mit Rand und Radius 14, Grafik oben, darunter statt Text ein Abzeichen mit Haken bzw.
Kreuz). Ohne Text, damit die Bilder in jeder Sprache passen. Farben aus `stil.DUNKEL` und `stil.HELL`; die übrigen
Töne (Tisch, Metall, Holz) gibt es nur in diesen Bildern.

    PYTHONPATH=src .venv/Scripts/python.exe werkzeug/hilfe_fototipps.py

schreibt `src/werkzeugkontur/hilfe/bilder/foto_<tipp>_<modus>.svg`. Die Dateien sind eingecheckt; das Skript nur
nach einer Änderung hier laufen lassen. Nur Elemente, die QSvgRenderer (SVG Tiny 1.2) zeichnet: keine CSS-Variablen,
keine Filter, kein clipPath, kein foreignObject."""

from __future__ import annotations

import math
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "src"))

from werkzeugkontur.stil import DUNKEL, HELL  # noqa: E402

ZIEL = HIER.parent / "src" / "werkzeugkontur" / "hilfe" / "bilder"
TIPPS = ("senkrecht", "licht", "schatten", "untergrund", "bezug", "lineal")

KARTE_B, GRAFIK_H, FUSS_H, LUECKE = 300, 170, 46, 20
BREITE, HOEHE = 2 * KARTE_B + LUECKE, GRAFIK_H + FUSS_H


def farben(modus: str) -> dict[str, str]:
    s = DUNKEL if modus == "dunkel" else HELL
    f = {
        "karte": s["karte"], "rand": s["rahmen_hell"], "grafik": s["bildflaeche"], "akzent": s["akzent"],
        "erfolg": s["erfolg"], "fehler": s["fehler"], "auf_abzeichen": s["auf_erfolg"], "kontur": s["kontur"],
        "warnung": s["warnung"],
    }
    if modus == "dunkel":
        f.update(tisch="#2c3139", tisch_hell="#3b4048", papier="#e8eaed", papier_rand="#c4cad3", metall="#8a929e",
                 metall_dunkel="#5a626e", griff=s["akzent"], handy="#c4cad3", handy_glas="#14161a",
                 schatten="#000000", schatten_deckung="0.7", lampe="#ffd27a", licht="#ffd27a", holz="#6b4a2b",
                 holz_linie="#8a6238", holz_dunkel="#4f3520", lineal="#f2c14e", strich="#2c3139",
                 dunkel_deckung="0.55")
    else:
        f.update(tisch="#cfc9bc", tisch_hell="#dcd8ce", papier="#ffffff", papier_rand="#b3ad9f", metall="#6b7280",
                 metall_dunkel="#4a515c", griff=s["akzent"], handy="#3a4048", handy_glas="#1d2126",
                 schatten="#1d2126", schatten_deckung="0.55", lampe="#c48a00", licht="#e0a800", holz="#a0703f",
                 holz_linie="#7d5228", holz_dunkel="#6b4421", lineal="#e0a800", strich="#1d2126",
                 dunkel_deckung="0.4")
    return f


def z(wert: float) -> str:
    """Zahl knapp (eine Nachkommastelle, ohne ,0)."""
    text = f"{wert:.1f}"
    return text[:-2] if text.endswith(".0") else text


# Bausteine der Szenen (Koordinaten der Grafik 300 × 170)

def zange(f: dict, x: float, y: float, drehung: float = 0.0, massstab: float = 1.0,
          einfarbig: str | None = None, deckung: str = "1") -> str:
    """Abisolierzange in Draufsicht, Kopf links, Länge etwa 155 × Maßstab. `einfarbig`: alles in einer Farbe
    (Schatten)."""
    metall = einfarbig or f["metall"]
    metall_d = einfarbig or f["metall_dunkel"]
    griff = einfarbig or f["griff"]
    teile = [
        f'<path d="M0,-2 L36,-10 L52,-9 L52,9 L36,10 L0,2 Z" fill="{metall}"/>',
        f'<path d="M56,-3 Q72,-6 84,-9" stroke="{metall}" stroke-width="7" fill="none" stroke-linecap="round"/>',
        f'<path d="M56,3 Q72,6 84,9" stroke="{metall}" stroke-width="7" fill="none" stroke-linecap="round"/>',
        f'<path d="M80,-8 Q115,-15 150,-25" stroke="{griff}" stroke-width="11" fill="none" stroke-linecap="round"/>',
        f'<path d="M80,8 Q115,15 150,25" stroke="{griff}" stroke-width="11" fill="none" stroke-linecap="round"/>',
        f'<circle cx="56" cy="0" r="10" fill="{metall}"/>',
        f'<circle cx="56" cy="0" r="3.5" fill="{metall_d}"/>',
        f'<line x1="8" y1="0" x2="34" y2="0" stroke="{metall_d}" stroke-width="1.5"/>',
    ]
    return (f'<g transform="translate({z(x)},{z(y)}) rotate({z(drehung)}) scale({massstab:g})"'
            f' opacity="{deckung}">' + "".join(teile) + "</g>")


def schattenriss(x: float, y: float, massstab: float) -> str:
    """Schlagschatten der Zange: eine schwarze Silhouette ohne Binnendetails, durchscheinend (die Gruppe hat die
    Deckkraft, Überlappungen werden nicht dunkler), etwas länger und breiter als die Zange."""
    teile = [
        '<path d="M0,-2 L36,-10 L52,-9 L52,9 L36,10 L0,2 Z"/>',
        '<circle cx="56" cy="0" r="10"/>',
        '<path d="M56,-3 Q72,-6 84,-9 Q115,-15 150,-25" stroke="#000000" stroke-width="12" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>',
        '<path d="M56,3 Q72,6 84,9 Q115,15 150,25" stroke="#000000" stroke-width="12" fill="none" '
        'stroke-linecap="round" stroke-linejoin="round"/>',
    ]
    # von der Zange bis zum Versatz durchgezogen (Kopien in 2-px-Schritten): der Schatten hängt an der Zange
    form = "".join(teile)
    kopien = "".join(f'<g transform="translate({i},{i})">{form}</g>' for i in range(0, 11, 2))
    return (f'<g transform="translate({z(x)},{z(y)}) scale({massstab * 1.03:g},{massstab * 1.08:g})" '
            'fill="#000000" opacity="0.33">' + kopien + "</g>")


def blatt(f: dict, x: float, y: float, b: float, h: float) -> str:
    return (f'<rect x="{z(x)}" y="{z(y)}" width="{z(b)}" height="{z(h)}" rx="2" fill="{f["papier"]}" '
            f'stroke="{f["papier_rand"]}" stroke-width="1"/>')


def flaeche(farbe: str) -> str:
    """Grund der ganzen Grafik, oben gerundet wie die Karte."""
    return (f'<path d="M0,{GRAFIK_H} L0,13 Q0,0 13,0 L{KARTE_B - 13},0 Q{KARTE_B},0 {KARTE_B},13 '
            f'L{KARTE_B},{GRAFIK_H} Z" fill="{farbe}"/>')


def lampe(f: dict, x: float, y: float, drehung: float) -> str:
    """Schreibtischlampe von oben: Schirm als Kegel, Lichtöffnung zur Seite `drehung` (0 = nach rechts)."""
    return (f'<g transform="translate({z(x)},{z(y)}) rotate({z(drehung)})">'
            f'<path d="M-12,-7 L4,-14 L4,14 L-12,7 Z" fill="{f["metall"]}"/>'
            f'<rect x="-18" y="-5" width="7" height="10" rx="2" fill="{f["metall_dunkel"]}"/>'
            f'<ellipse cx="5" cy="0" rx="3" ry="13" fill="{f["lampe"]}"/></g>')


def handy_seitlich(f: dict, x: float, y: float, drehung: float) -> str:
    """Handy von der Seite (100 × 10), Kamera unten in der Mitte."""
    return (f'<g transform="translate({z(x)},{z(y)}) rotate({z(drehung)})">'
            f'<rect x="-50" y="-5" width="100" height="10" rx="4" fill="{f["handy"]}"/>'
            f'<rect x="-48" y="-5" width="96" height="3" rx="1.5" fill="{f["handy_glas"]}"/>'
            f'<rect x="-6" y="5" width="12" height="3.5" rx="1.5" fill="{f["handy_glas"]}"/></g>')


def sichtkegel(f: dict, x: float, y: float, drehung: float, halb: float = 24.0, boden: float = 136.0) -> str:
    """Bildwinkel der Kamera als Kegel bis zum Tisch. `drehung` wie beim Handy (0 = Kamera schaut senkrecht nach
    unten), Kamera am Punkt unter der Mitte des Handys."""
    rad = math.radians(drehung)
    kx, ky = x - 8.5 * math.sin(rad), y + 8.5 * math.cos(rad)
    punkte = []
    for w in (drehung - halb, drehung + halb):
        a = math.radians(w)
        punkte.append((kx - (boden - ky) * math.tan(a), boden))
    (ax, ay), (bx, by) = punkte
    return (f'<polygon points="{z(kx)},{z(ky)} {z(ax)},{z(ay)} {z(bx)},{z(by)}" fill="{f["akzent"]}" '
            f'fill-opacity="0.16"/>'
            f'<line x1="{z(kx)}" y1="{z(ky)}" x2="{z(ax)}" y2="{z(ay)}" stroke="{f["akzent"]}" stroke-width="1.5" '
            f'stroke-dasharray="5,4"/>'
            f'<line x1="{z(kx)}" y1="{z(ky)}" x2="{z(bx)}" y2="{z(by)}" stroke="{f["akzent"]}" stroke-width="1.5" '
            f'stroke-dasharray="5,4"/>')


def lineal(f: dict, x: float, y: float, drehung: float = 0.0, laenge: float = 150.0,
           einfarbig: str | None = None, deckung: str = "1") -> str:
    """Lineal von oben (Länge × 16), Teilstriche an der Oberkante."""
    if einfarbig:
        return (f'<g transform="translate({z(x)},{z(y)}) rotate({z(drehung)})" opacity="{deckung}">'
                f'<rect x="0" y="0" width="{z(laenge)}" height="16" rx="1.5" fill="{einfarbig}"/></g>')
    striche = []
    i, schritt = 0, 6.0
    while 6 + i * schritt <= laenge - 6:
        sx = 6 + i * schritt
        lang = 9 if i % 5 == 0 else 5
        striche.append(f'<line x1="{z(sx)}" y1="0" x2="{z(sx)}" y2="{lang}" stroke="{f["strich"]}" '
                       f'stroke-width="1"/>')
        i += 1
    return (f'<g transform="translate({z(x)},{z(y)}) rotate({z(drehung)})">'
            f'<rect x="0" y="0" width="{z(laenge)}" height="16" rx="1.5" fill="{f["lineal"]}"/>'
            + "".join(striche) + "</g>")


# Szenen: je Tipp (richtig, falsch) als SVG-Teile in Koordinaten der Grafik

def senkrecht(f: dict, richtig: bool) -> str:
    teile = [flaeche(f["grafik"]),
             f'<rect x="0" y="140" width="{KARTE_B}" height="30" fill="{f["tisch"]}"/>',
             f'<rect x="60.5" y="135.5" width="179" height="4" fill="{f["papier"]}" stroke="{f["papier_rand"]}" '
             f'stroke-width="1"/>',
             f'<rect x="112" y="129" width="76" height="7" rx="3" fill="{f["griff"]}"/>',
             f'<rect x="112" y="129" width="28" height="7" rx="3" fill="{f["metall"]}"/>']
    if richtig:
        teile += [sichtkegel(f, 150, 34, 0), handy_seitlich(f, 150, 34, 0)]
    else:
        teile += [sichtkegel(f, 62, 50, -38), handy_seitlich(f, 62, 50, -38)]
    return "".join(teile)


def licht(f: dict, richtig: bool) -> str:
    teile = [flaeche(f["tisch"]), blatt(f, 72, 44, 156, 110), zange(f, 85, 99, 0, 0.84)]
    if richtig:
        teile.append(f'<rect x="60" y="12" width="180" height="8" rx="4" fill="{f["licht"]}"/>')
        for i in range(7):
            x = 75 + i * 25
            teile.append(f'<line x1="{x}" y1="25" x2="{x}" y2="34" stroke="{f["licht"]}" stroke-width="2" '
                         f'stroke-linecap="round"/>')
    else:
        teile.insert(1, '<defs><radialGradient id="fleck" cx="0.5" cy="0.5" r="0.5">'
                        f'<stop offset="0" stop-color="{f["licht"]}" stop-opacity="0.95"/>'
                        f'<stop offset="1" stop-color="{f["licht"]}" stop-opacity="0"/></radialGradient>'
                        '<linearGradient id="dunkel" x1="0" y1="0" x2="1" y2="0">'
                        f'<stop offset="0" stop-color="{f["schatten"]}" stop-opacity="0"/>'
                        f'<stop offset="1" stop-color="{f["schatten"]}" stop-opacity="{f["dunkel_deckung"]}"/>'
                        '</linearGradient></defs>')
        teile += [f'<rect x="72" y="44" width="156" height="110" rx="2" fill="url(#dunkel)"/>',
                  '<ellipse cx="88" cy="96" rx="62" ry="50" fill="url(#fleck)"/>',
                  lampe(f, 32, 96, 0)]
    return "".join(teile)


def schatten(f: dict, richtig: bool) -> str:
    teile = [flaeche(f["tisch"]), blatt(f, 60, 26, 180, 124)]
    if not richtig:
        # Lampe flach von links oben: harter Schatten nach rechts unten
        teile += [schattenriss(82, 88, 0.9), lampe(f, 26, 30, 35)]
    teile.append(zange(f, 82, 88, 0, 0.9))
    return "".join(teile)


def untergrund(f: dict, richtig: bool) -> str:
    if richtig:
        return "".join([flaeche(f["tisch_hell"]), blatt(f, 50, 22, 200, 130), zange(f, 76, 87, 0, 0.95)])
    teile = [flaeche(f["holz"])]
    for i in range(9):
        y = 12 + i * 19
        d = 6 if i % 2 else -6
        farbe = f["holz_linie"] if i % 3 else f["holz_dunkel"]
        teile.append(f'<path d="M0,{y} C60,{y + d} 100,{y - d} 150,{y} S240,{y + d} {KARTE_B},{y}" '
                     f'stroke="{farbe}" stroke-width="{3 if i % 3 else 2}" fill="none"/>')
    teile.append('<ellipse cx="236" cy="40" rx="14" ry="6" fill="none" stroke="'
                 + f["holz_dunkel"] + '" stroke-width="2"/>')
    teile.append(zange(f, 76, 87, 0, 0.95))
    return "".join(teile)


def _ecken(f: dict, punkte: list[tuple[float, float]]) -> str:
    return "".join(f'<circle cx="{z(x)}" cy="{z(y)}" r="5" fill="none" stroke="{f["akzent"]}" stroke-width="2"/>'
                   for x, y in punkte)


def bezug(f: dict, richtig: bool) -> str:
    if richtig:
        x, y, b, h = 64, 24, 172, 122
        return "".join([flaeche(f["tisch"]), blatt(f, x, y, b, h), zange(f, 84, 85, 0, 0.88),
                        _ecken(f, [(x, y), (x + b, y), (x, y + h), (x + b, y + h)])])
    # Blatt läuft rechts und unten aus dem Bild (bis an den Rand gezeichnet, ohne clipPath)
    x, y = 128, 58
    return "".join([flaeche(f["tisch"]),
                    f'<path d="M{x},{y + 2} Q{x},{y} {x + 2},{y} L{KARTE_B},{y} L{KARTE_B},{GRAFIK_H} '
                    f'L{x},{GRAFIK_H} Z" fill="{f["papier"]}" stroke="{f["papier_rand"]}" stroke-width="1"/>',
                    zange(f, 146, 118, 0, 0.88), _ecken(f, [(x, y)])])


def lineal_szene(f: dict, richtig: bool) -> str:
    teile = [flaeche(f["tisch"]), blatt(f, 50, 18, 200, 136), zange(f, 72, 66, 0, 0.92)]
    if richtig:
        teile.append(lineal(f, 72, 116, 0, 156))
    else:
        teile += [lineal(f, 92, 124, -24, 150, einfarbig=f["schatten"], deckung=f["schatten_deckung"]),
                  lineal(f, 80, 112, -24, 150)]
    return "".join(teile)


SZENEN = {"senkrecht": senkrecht, "licht": licht, "schatten": schatten, "untergrund": untergrund,
          "bezug": bezug, "lineal": lineal_szene}


def abzeichen(f: dict, richtig: bool) -> str:
    cx, cy = KARTE_B / 2, GRAFIK_H + FUSS_H / 2
    farbe = f["erfolg"] if richtig else f["fehler"]
    if richtig:
        zeichen = (f'<path d="M{z(cx - 7)},{z(cy)} L{z(cx - 2)},{z(cy + 5)} L{z(cx + 7.5)},{z(cy - 5)}" '
                   f'stroke="{f["auf_abzeichen"]}" stroke-width="3" fill="none" stroke-linecap="round" '
                   'stroke-linejoin="round"/>')
    else:
        zeichen = (f'<path d="M{z(cx - 5.5)},{z(cy - 5.5)} L{z(cx + 5.5)},{z(cy + 5.5)} M{z(cx + 5.5)},'
                   f'{z(cy - 5.5)} L{z(cx - 5.5)},{z(cy + 5.5)}" stroke="{f["auf_abzeichen"]}" stroke-width="3" '
                   'fill="none" stroke-linecap="round"/>')
    return f'<circle cx="{z(cx)}" cy="{z(cy)}" r="14" fill="{farbe}"/>' + zeichen


def karte(f: dict, x: float, tipp: str, richtig: bool) -> str:
    szene = SZENEN[tipp](f, richtig)
    # Verlaufs-Kennungen je Karte eindeutig halten (beide Karten im selben Dokument)
    kennung = "r" if richtig else "f"
    szene = szene.replace('id="fleck"', f'id="fleck_{kennung}"').replace("url(#fleck)", f"url(#fleck_{kennung})")
    szene = szene.replace('id="dunkel"', f'id="dunkel_{kennung}"').replace("url(#dunkel)",
                                                                          f"url(#dunkel_{kennung})")
    return (f'<g transform="translate({z(x)},0)">'
            f'<rect x="0.5" y="0.5" width="{KARTE_B - 1}" height="{HOEHE - 1}" rx="14" fill="{f["karte"]}"/>'
            + szene + abzeichen(f, richtig)
            + f'<rect x="0.5" y="0.5" width="{KARTE_B - 1}" height="{HOEHE - 1}" rx="14" fill="none" '
              f'stroke="{f["rand"]}" stroke-width="1"/></g>')


def svg(tipp: str, modus: str) -> str:
    f = farben(modus)
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" version="1.2" baseProfile="tiny" '
            f'width="{BREITE}" height="{HOEHE}" viewBox="0 0 {BREITE} {HOEHE}">\n'
            f'<title>foto_{tipp}</title>\n'
            + karte(f, 0, tipp, True) + "\n" + karte(f, KARTE_B + LUECKE, tipp, False) + "\n</svg>\n")


def main() -> int:
    ZIEL.mkdir(parents=True, exist_ok=True)
    for tipp in TIPPS:
        for modus in ("dunkel", "hell"):
            pfad = ZIEL / f"foto_{tipp}_{modus}.svg"
            pfad.write_text(svg(tipp, modus), encoding="utf-8", newline="\n")
            print(pfad.relative_to(HIER.parent))
    return 0


if __name__ == "__main__":
    sys.exit(main())
