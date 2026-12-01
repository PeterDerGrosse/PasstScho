# SPDX-License-Identifier: GPL-3.0-or-later
"""Data-Matrix-Code nach ISO/IEC 16022, ECC200, quadratisch 10 × 10 bis 144 × 144 (Lastenheft der Suite S27f).

Reines Python ohne weitere Pakete. Eigene Umsetzung, weil die reinen Python-Pakete auf PyPI (ppf-datamatrix) keine
Zeichen über ASCII kennen; Herstellernamen wie „Würth“ brauchen das.

Kodierung: nur der ASCII-Modus der Norm. Ziffernpaare kommen in ein Codewort (130 + Wert), Zeichen bis 127 als Wert
+ 1, jedes Byte ab 128 mit „Upper Shift“ (235) davor. Der Inhalt geht als UTF-8 hinein. Enthält er Zeichen über
ASCII, steht ein ECI-Kennzeichen für UTF-8 davor (ECI 000026, Codewörter 241 und 27); reiner ASCII-Text bleibt ohne
ECI und damit für jeden Leser gleich. C40, Text und Base 256 wären bei manchen Inhalten kürzer; der Gewinn wäre
höchstens eine Symbolgröße.

Ablauf: Codewörter, Auffüllen (129, dann nach dem 253-Zustands-Verfahren), Reed-Solomon über GF(256) mit dem Polynom
x⁸ + x⁵ + x³ + x² + 1 je Block, Blöcke verschränkt, Platzierung nach Anhang F der Norm, Suchmuster je Datenbereich.

`matrix(daten)` liefert die Module als Liste von Zeilen (oben zuerst, 1 = dunkel), ohne Ruhezone.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Symbol:
    """Quadratische Symbolgröße der ECC200-Tabelle."""

    groesse: int                 # Module je Seite ohne Ruhezone
    daten: int                   # Datencodewörter
    pruef: int                   # Fehlerkorrektur-Codewörter insgesamt
    bereiche: int                # Datenbereiche je Seite
    bloecke: int                 # verschränkte Reed-Solomon-Blöcke

    @property
    def bereich(self) -> int:
        """Module je Datenbereich und Seite (ohne Suchmuster)."""
        return (self.groesse - 2 * self.bereiche) // self.bereiche


SYMBOLE = (
    Symbol(10, 3, 5, 1, 1), Symbol(12, 5, 7, 1, 1), Symbol(14, 8, 10, 1, 1), Symbol(16, 12, 12, 1, 1),
    Symbol(18, 18, 14, 1, 1), Symbol(20, 22, 18, 1, 1), Symbol(22, 30, 20, 1, 1), Symbol(24, 36, 24, 1, 1),
    Symbol(26, 44, 28, 1, 1), Symbol(32, 62, 36, 2, 1), Symbol(36, 86, 42, 2, 1), Symbol(40, 114, 48, 2, 1),
    Symbol(44, 144, 56, 2, 1), Symbol(48, 174, 68, 2, 1), Symbol(52, 204, 84, 2, 2), Symbol(64, 280, 112, 4, 2),
    Symbol(72, 368, 144, 4, 4), Symbol(80, 456, 192, 4, 4), Symbol(88, 576, 224, 4, 4), Symbol(96, 696, 272, 4, 4),
    Symbol(104, 816, 336, 4, 6), Symbol(120, 1050, 408, 6, 6), Symbol(132, 1304, 496, 6, 8),
    Symbol(144, 1558, 620, 6, 10),
)

UPPER_SHIFT = 235
PAD = 129
ECI = 241
ECI_UTF8 = 26
MIT_ECI = True                   # Inhalt mit Zeichen über ASCII: ECI 26 (UTF-8) voranstellen


class ZuLang(ValueError):
    """Der Inhalt passt in kein Symbol bis 144 × 144."""


# Kodierung

def codewoerter(daten: bytes | str) -> list[int]:
    """Datencodewörter im ASCII-Modus, ohne Auffüllung. Text geht als UTF-8 hinein (mit ECI, wenn nötig)."""
    if isinstance(daten, str):
        roh = daten.encode("utf-8")
        cw = [ECI, ECI_UTF8 + 1] if MIT_ECI and not daten.isascii() else []
    else:
        roh, cw = bytes(daten), []
    i = 0
    while i < len(roh):
        b = roh[i]
        if 48 <= b <= 57 and i + 1 < len(roh) and 48 <= roh[i + 1] <= 57:
            cw.append(130 + (b - 48) * 10 + roh[i + 1] - 48)
            i += 2
            continue
        if b >= 128:
            cw += [UPPER_SHIFT, b - 128 + 1]
        else:
            cw.append(b + 1)
        i += 1
    return cw


def symbol_fuer(anzahl: int) -> Symbol:
    """Kleinstes quadratisches Symbol für `anzahl` Datencodewörter."""
    for s in SYMBOLE:
        if s.daten >= anzahl:
            return s
    raise ZuLang(f"Inhalt zu lang für einen Data-Matrix-Code ({anzahl} Codewörter, höchstens {SYMBOLE[-1].daten})")


def auffuellen(cw: list[int], kapazitaet: int) -> list[int]:
    """Auf die Kapazität auffüllen: erst 129, dann pseudozufällig nach der Position (253-Zustands-Verfahren)."""
    cw = list(cw)
    if len(cw) < kapazitaet:
        cw.append(PAD)
    while len(cw) < kapazitaet:
        position = len(cw) + 1
        wert = PAD + ((149 * position) % 253) + 1
        cw.append(wert - 254 if wert > 254 else wert)
    return cw


# Reed-Solomon über GF(256), Polynom 301

@lru_cache(maxsize=1)
def _tafeln() -> tuple[list[int], list[int]]:
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x12D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


def _mal(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    exp, log = _tafeln()
    return exp[log[a] + log[b]]


@lru_cache(maxsize=None)
def _generator(n: int) -> tuple[int, ...]:
    """Koeffizienten von (x − α¹)…(x − αⁿ), höchster zuerst (führende 1 weggelassen)."""
    exp, _ = _tafeln()
    g = [1]
    for i in range(1, n + 1):
        neu = g + [0]
        for j in range(len(g)):
            neu[j + 1] ^= _mal(g[j], exp[i])
        g = neu
    return tuple(g[1:])


def reed_solomon(daten: list[int], n: int) -> list[int]:
    """n Prüfcodewörter zu `daten` (Rest der Polynomdivision durch den Generator)."""
    g = _generator(n)
    rest = [0] * n
    for d in daten:
        f = d ^ rest[0]
        rest = rest[1:] + [0]
        if f:
            for j in range(n):
                rest[j] ^= _mal(g[j], f)
    return rest


def mit_pruefung(daten: list[int], s: Symbol) -> list[int]:
    """Daten und Prüfcodewörter, über die Blöcke verschränkt: Codewort i gehört zu Block i mod Blockzahl."""
    b = s.bloecke
    je_block = s.pruef // b
    alle = list(daten) + [0] * s.pruef
    for k in range(b):
        pruef = reed_solomon(daten[k::b], je_block)
        for j, wert in enumerate(pruef):
            alle[s.daten + k + j * b] = wert
    return alle


# Platzierung (Anhang F)

def _platzieren(cw: list[int], zeilen: int, spalten: int) -> list[list[int]]:
    feld = [[-1] * spalten for _ in range(zeilen)]

    def modul(r: int, c: int, pos: int, bit: int) -> None:
        if r < 0:
            r += zeilen
            c += 4 - ((zeilen + 4) % 8)
        if c < 0:
            c += spalten
            r += 4 - ((spalten + 4) % 8)
        wert = cw[pos] if pos < len(cw) else 0
        feld[r][c] = (wert >> (8 - bit)) & 1

    def utah(r: int, c: int, pos: int) -> None:
        for bit, (dr, dc) in enumerate(((-2, -2), (-2, -1), (-1, -2), (-1, -1), (-1, 0), (0, -2), (0, -1), (0, 0)),
                                       start=1):
            modul(r + dr, c + dc, pos, bit)

    def ecke(lage: tuple, pos: int) -> None:
        for bit, (r, c) in enumerate(lage, start=1):
            modul(r, c, pos, bit)

    n, m = zeilen, spalten
    ecke1 = ((n - 1, 0), (n - 1, 1), (n - 1, 2), (0, m - 2), (0, m - 1), (1, m - 1), (2, m - 1), (3, m - 1))
    ecke2 = ((n - 3, 0), (n - 2, 0), (n - 1, 0), (0, m - 4), (0, m - 3), (0, m - 2), (0, m - 1), (1, m - 1))
    ecke3 = ((n - 3, 0), (n - 2, 0), (n - 1, 0), (0, m - 2), (0, m - 1), (1, m - 1), (2, m - 1), (3, m - 1))
    ecke4 = ((n - 1, 0), (n - 1, m - 1), (0, m - 3), (0, m - 2), (0, m - 1), (1, m - 3), (1, m - 2), (1, m - 1))
    pos, r, c = 0, 4, 0
    while True:
        if r == n and c == 0:
            ecke(ecke1, pos)
            pos += 1
        if r == n - 2 and c == 0 and m % 4:
            ecke(ecke2, pos)
            pos += 1
        if r == n - 2 and c == 0 and m % 8 == 4:
            ecke(ecke3, pos)
            pos += 1
        if r == n + 4 and c == 2 and m % 8 == 0:
            ecke(ecke4, pos)
            pos += 1
        while True:                                 # nach rechts oben
            if r < n and c >= 0 and feld[r][c] < 0:
                utah(r, c, pos)
                pos += 1
            r -= 2
            c += 2
            if not (r >= 0 and c < m):
                break
        r += 1
        c += 3
        while True:                                 # nach links unten
            if r >= 0 and c < m and feld[r][c] < 0:
                utah(r, c, pos)
                pos += 1
            r += 2
            c -= 2
            if not (r < n and c >= 0):
                break
        r += 3
        c += 1
        if not (r < n or c < m):
            break
    if feld[n - 1][m - 1] < 0:                      # unbelegte Ecke unten rechts
        feld[n - 1][m - 1] = feld[n - 2][m - 2] = 1
        feld[n - 1][m - 2] = feld[n - 2][m - 1] = 0
    return [[max(v, 0) for v in zeile] for zeile in feld]


def _mit_suchmuster(daten: list[list[int]], s: Symbol) -> list[list[int]]:
    """Datenbereiche mit L-Muster (links und unten durchgehend) und Taktspur (oben und rechts im Wechsel)."""
    g, b = s.groesse, s.bereich
    m = [[0] * g for _ in range(g)]
    for by in range(s.bereiche):
        for bx in range(s.bereiche):
            y0, x0 = by * (b + 2), bx * (b + 2)
            for i in range(b + 2):
                m[y0 + b + 1][x0 + i] = 1                     # unten durchgehend
                m[y0 + i][x0] = 1                             # links durchgehend
                m[y0][x0 + i] = 1 if i % 2 == 0 else m[y0][x0 + i]   # oben im Wechsel
                if i % 2 == 1:
                    m[y0 + i][x0 + b + 1] = 1                 # rechts im Wechsel
            for r in range(b):
                for c in range(b):
                    m[y0 + 1 + r][x0 + 1 + c] = daten[by * b + r][bx * b + c]
    return m


def matrix(daten: bytes | str) -> list[list[int]]:
    """Module des Codes, Zeilen von oben nach unten, 1 = dunkel, ohne Ruhezone."""
    cw = codewoerter(daten)
    s = symbol_fuer(len(cw))
    alle = mit_pruefung(auffuellen(cw, s.daten), s)
    n = s.bereiche * s.bereich
    return _mit_suchmuster(_platzieren(alle, n, n), s)


def groesse(daten: bytes | str) -> int:
    """Module je Seite für diesen Inhalt (ohne Ruhezone)."""
    return symbol_fuer(len(codewoerter(daten))).groesse
