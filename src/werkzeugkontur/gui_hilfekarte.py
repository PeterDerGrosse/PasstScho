# SPDX-License-Identifier: GPL-3.0-or-later
"""Hilfe-Karten im Einsatz (Block 117) und in der Erfassung (Block 134, 135), Lastenheft UI9.

Bleibt die Maus 1 s auf einer Zeile (Beschriftung und Feld) oder einem Knopf der Zeichenleiste, erscheint neben ihr
eine Karte (300 px) mit einer Grafik (280 × 150) und darunter Titel und einem Satz. Verlässt die Maus die Zeile,
verschwindet die Karte sofort. Nach Tippen, Klicken oder Rad in einer Zeile kommt dort keine Karte mehr, bis die Maus
die Zeile verlassen hat (Block 126). Die Grafiken zeichnet QPainter nach den Keyframes des Entwurfs
(`docs/ui-entwurf/Einsatz.dc.html`, CSS `pop`, `bl`, `fd`, `gr`, `ly`, `dp`, `dw`, `lf`, `of`) als Schleife von
3,2 s; `zeichnen(p, phase)` bekommt die Phase 0 bis 1.

Titel, Satz und die Bildtexte der Grafiken stehen in `sprachen/<code>/hilfekarten.toml` (Block 123), nicht im
Tooltip der Felder: Tooltips dienen als Sperre (`EinsatzAnsicht._faecher_sperren` ersetzt sie bei einem Bin mit
Fächern, in der Erfassung `Hauptfenster._sperrgrund`). Über einem angemeldeten, freigegebenen
Widget schluckt der Filter das Tooltip-Ereignis (Block 126, UI9): dort kommt die Karte. Ein gesperrtes Widget bekommt
das Ereignis weiter (Qt schickt es auch an gesperrte Widgets) und zeigt den Grund der Sperre.

`HilfeKarte` ist ein Ereignisfilter: `anmelden(schluessel, *widgets, seite="links")` meldet eine Zeile an. Die Zeile
ist das umschließende Rechteck ihrer sichtbaren Widgets, die Lücke zwischen Beschriftung und Feld zählt mit.
`anmelden_bereich` meldet einen gemalten Teil eines Widgets an (Block 146: Zeile „+ Linienebene anlegen“ in der
Werkzeugkarte der Erfassung). Zum Testen lassen sich Mausposition (`maus`) und Uhr (`uhr`) ersetzen.
"""

from __future__ import annotations

import math
import time
import weakref
from dataclasses import dataclass
from typing import Callable

import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QColor, QCursor, QFont, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen,
                           QPolygonF)
from PySide6.QtWidgets import QApplication, QDialog, QFrame, QLabel, QToolTip, QVBoxLayout, QWidget

from . import sprache
from .stil import DUNKEL, FARBEN, SCHRIFT

RUHE_MS = 1000                   # so lange ruht die Maus auf der Zeile, bis die Karte erscheint
SCHLEIFE_MS = 3200               # eine Runde der Animation (Entwurf: animation 3.2s infinite)
TAKT_MS = 33                     # Bildtakt der Animation und Prüftakt der Maus
WACKELN_PX = 4                   # so weit darf die Maus zittern, ohne dass die Ruhezeit neu beginnt
KARTE_BREITE = 300
GRAFIK_BREITE, GRAFIK_HOEHE = 280, 150
ABSTAND_PX = 14                  # Karte neben der Zeile (Entwurf: 14 px rechts bzw. 16 px links)

# Farben der Grafiken aus dem Entwurf (Hilfe-Karten in Einsatz.dc.html); vorhandene Tokens aus stil.DUNKEL, die
# übrigen Grautöne und Orangetöne gibt es nur in diesen Grafiken. Die Grafik ist ein dunkles Bild und bleibt im
# hellen Modus gleich (Block 120); Rand, Grund und Text der Karte folgen dem Farbmodus.
F = {
    "grund": DUNKEL["bildflaeche"],      # #0f1114
    "akzent": DUNKEL["akzent"],          # #4cc2ff
    "kontur": DUNKEL["kontur"],          # #ffb020
    "text": DUNKEL["text_gedaempft"],    # #9aa3af
    "text_hell": DUNKEL["text_hell"],    # #c4cad3
    "raster": DUNKEL["haken_rahmen"],    # #6b7280
    "bin": "#2c3139",
    "bin_rand": "#5a626e",
    "schnitt": "#3b4048",
    "tasche": "#a87a1f",
    "deckel": "#5a626e",
    "deckel_rand": "#8a929e",
    "farbtext": "#ffd58a",
    "bezug": DUNKEL["bezugsstrecke"],    # Bezugsstrecke des eigenen Maßstabs (Block 134)
    "weiss": "#ffffff",
}


# Keyframes (CSS, Zeitfunktion „ease“ zwischen zwei Stützstellen)

def _bezier(t: float, p1: float, p2: float) -> float:
    return 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3


def ease(x: float) -> float:
    """CSS `ease` = cubic-bezier(.25, .1, .25, 1): zu x den y-Wert (Bisektion über t)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(30):
        mitte = (lo + hi) / 2
        if _bezier(mitte, 0.25, 0.25) < x:
            lo = mitte
        else:
            hi = mitte
    return _bezier((lo + hi) / 2, 0.1, 1.0)


def keyframes(phase: float, stuetzen: list[tuple[float, float]]) -> float:
    """Wert einer CSS-Animation bei `phase` (0 bis 1, wird umgebrochen). `stuetzen`: (Anteil, Wert), aufsteigend,
    von 0 bis 1; dazwischen mit `ease`."""
    t = phase % 1.0
    for (a, va), (b, vb) in zip(stuetzen, stuetzen[1:]):
        if a <= t <= b:
            return va if b <= a else va + (vb - va) * ease((t - a) / (b - a))
    return stuetzen[-1][1]


def _verzoegert(phase: float, verzoegerung_s: float) -> float:
    return (phase - verzoegerung_s * 1000 / SCHLEIFE_MS) % 1.0


def pop(phase: float, verzoegerung_s: float = 0.0) -> tuple[float, float]:
    """`pop`: (Deckkraft, Maßstab); erscheint wachsend, bleibt, verschwindet schrumpfend."""
    t = _verzoegert(phase, verzoegerung_s)
    return (keyframes(t, [(0, 0), (.1, 0), (.3, 1), (.85, 1), (1, 0)]),
            keyframes(t, [(0, .2), (.1, .2), (.3, 1), (.85, 1), (1, .2)]))


def bl(phase: float) -> float:
    """`bl`: Deckkraft, blendet ein und wieder aus."""
    return keyframes(phase, [(0, 0), (.2, 0), (.4, 1), (.85, 1), (1, 0)])


def fd(phase: float) -> float:
    """`fd`: Deckkraft, blendet bis auf 8 % aus und wieder ein (Gegenstück zu `bl`)."""
    return keyframes(phase, [(0, 1), (.2, 1), (.4, .08), (.8, .08), (1, 1)])


def gr(phase: float) -> float:
    """`gr`: Maßstab in x, wächst von links auf 145 %."""
    return keyframes(phase, [(0, 1), (.15, 1), (.45, 1.45), (.85, 1.45), (1, 1)])


def ly(phase: float) -> float:
    """`ly`: Maßstab in y von unten, die Schicht wächst."""
    return keyframes(phase, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])


def dp(phase: float) -> float:
    """`dp`: Versatz in y, senkt sich aus 36 px Höhe."""
    return keyframes(phase, [(0, -36), (.1, -36), (.45, 0), (.85, 0), (1, -36)])


def dw(phase: float) -> float:
    """`dw`: Länge des gezeichneten Strichs bei stroke-dasharray 400 (0 bis 400 px)."""
    return 400.0 - keyframes(phase, [(0, 400), (.4, 0), (.85, 0), (1, 400)])


def lf(phase: float) -> float:
    """`lf`: Versatz in y, hebt sich um 16 px."""
    return keyframes(phase, [(0, 0), (.5, 0), (.7, -16), (.9, -16), (1, 0)])


def of(phase: float) -> float:
    """`of`: Maßstab um die Mitte, wächst auf 116 %."""
    return keyframes(phase, [(0, 1), (.15, 1), (.5, 1.16), (.85, 1.16), (1, 1)])


# Zeichenhilfen im Koordinatensystem der Grafik (280 × 150, wie viewBox im Entwurf)

def _farbe(name_oder_wert: str, deckkraft: float = 1.0) -> QColor:
    c = QColor(F.get(name_oder_wert, name_oder_wert))
    c.setAlphaF(max(0.0, min(1.0, c.alphaF() * deckkraft)))
    return c


def _stift(farbe: str | None, breite: float = 2.0, deckkraft: float = 1.0) -> QPen:
    if farbe is None:
        return QPen(Qt.NoPen)
    pen = QPen(_farbe(farbe, deckkraft), breite)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _form(p: QPainter, pfad: QPainterPath, fuellung: str | None = None, rand: str | None = None,
          breite: float = 2.0, deckkraft: float = 1.0, strich: float | None = None) -> None:
    """Pfad füllen und umranden; `strich`: nur so viele px des Rands zeichnen (Animation `dw`)."""
    p.setPen(Qt.NoPen)
    if fuellung is not None:
        p.setBrush(_farbe(fuellung, deckkraft))
        p.drawPath(pfad)
    p.setBrush(Qt.NoBrush)
    if rand is not None:
        pen = _stift(rand, breite, deckkraft)
        if strich is not None:
            if strich <= 0.01:
                return
            pen.setCapStyle(Qt.FlatCap)
            pen.setDashPattern([strich / breite, 10000.0 / breite])
        p.setPen(pen)
        p.drawPath(pfad)


def _rechteck(x, y, b, h, r=0.0) -> QPainterPath:
    pfad = QPainterPath()
    if r:
        pfad.addRoundedRect(QRectF(x, y, b, h), r, r)
    else:
        pfad.addRect(QRectF(x, y, b, h))
    return pfad


def _kreis(cx, cy, r) -> QPainterPath:
    pfad = QPainterPath()
    pfad.addEllipse(QPointF(cx, cy), r, r)
    return pfad


def _ellipse(cx, cy, rx, ry) -> QPainterPath:
    pfad = QPainterPath()
    pfad.addEllipse(QPointF(cx, cy), rx, ry)
    return pfad


def _vieleck(*punkte) -> QPainterPath:
    pfad = QPainterPath()
    pfad.addPolygon(QPolygonF([QPointF(x, y) for x, y in punkte]))
    pfad.closeSubpath()
    return pfad


def _linie(*punkte) -> QPainterPath:
    pfad = QPainterPath(QPointF(*punkte[0]))
    for x, y in punkte[1:]:
        pfad.lineTo(x, y)
    return pfad


def _gestrichelt(p: QPainter, pfad: QPainterPath, farbe: str, muster: tuple[float, float] = (4, 4),
                 breite: float = 1.0) -> None:
    pen = QPen(_farbe(farbe), breite)
    pen.setDashPattern([muster[0] / breite, muster[1] / breite])
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(pfad)


def bildtext(schluessel: str) -> str:
    """Bildtext einer Grafik aus der Texttabelle (`hilfekarten.<karte>.bild…`, Block 123)."""
    return sprache.tx(f"hilfekarten.{schluessel}")


def bildtext_schrift(schluessel: str = "") -> QFont:
    """Schrift eines Bildtexts: 11 px Inter, der Beispielname (`….bild_name`) 18 px halbfett. Der Breitentest je
    Sprache (`test_sprache.py`) misst mit derselben Schrift."""
    schrift = QFont(SCHRIFT["familie"].split(",")[0].strip('" '))
    if schluessel.endswith(".bild_name"):
        schrift.setPixelSize(18)
        schrift.setWeight(QFont.DemiBold)
    else:
        schrift.setPixelSize(11)
    return schrift


def _text(p: QPainter, x: float, y: float, text: str, farbe: str = "text", deckkraft: float = 1.0) -> None:
    """Beschriftung 11 px mittig auf x, Grundlinie y (text-anchor middle)."""
    p.setFont(bildtext_schrift())
    p.setPen(_farbe(farbe, deckkraft))
    breite = p.fontMetrics().horizontalAdvance(text)
    p.drawText(QPointF(x - breite / 2, y), text)


def _skaliert(p: QPainter, sx: float, sy: float, ux: float, uy: float, zeichnen: Callable[[], None]) -> None:
    """Zeichnen mit Maßstab sx, sy um den Ursprung ux, uy (transform-origin)."""
    p.save()
    p.translate(ux, uy)
    p.scale(sx, sy)
    p.translate(-ux, -uy)
    zeichnen()
    p.restore()


def _bin_oben(p: QPainter, x=50, y=20, b=180, h=110) -> None:
    _form(p, _rechteck(x, y, b, h, 8), "bin", "bin_rand")


def _pfeil_rechts(p: QPainter, deckkraft: float, x=222, y=71) -> None:
    _form(p, _linie((x, y), (x + 30, y)), rand="akzent", breite=2.5, deckkraft=deckkraft)
    _form(p, _linie((x + 22, y - 6), (x + 30, y), (x + 22, y + 6)), rand="akzent", breite=2.5, deckkraft=deckkraft)


# Grafiken der Karten aus dem Entwurf

def _magnete(p: QPainter, t: float) -> None:
    _form(p, _rechteck(50, 30, 180, 90, 8), "bin", "bin_rand")
    _gestrichelt(p, _linie((140, 30), (140, 120)), "bin_rand")
    for i, (cx, cy) in enumerate(((70, 50), (120, 50), (70, 100), (120, 100), (160, 50), (210, 50), (160, 100),
                                  (210, 100))):
        deckkraft, s = pop(t, i * 0.1)
        _skaliert(p, s, s, cx, cy, lambda cx=cx, cy=cy, d=deckkraft: _form(p, _kreis(cx, cy, 9), "akzent",
                                                                           deckkraft=d))
    _text(p, 140, 144, bildtext("magnete.bild"))


def _schrauben(p: QPainter, t: float) -> None:
    # Abweichung vom Entwurf: Schraublöcher sitzen an denselben Stellen wie die Magnetlöcher (gridfinity._loecher)
    _form(p, _rechteck(50, 30, 180, 90, 8), "bin", "bin_rand")
    _gestrichelt(p, _linie((140, 30), (140, 120)), "bin_rand")
    for i, (cx, cy) in enumerate(((70, 50), (120, 50), (70, 100), (120, 100), (160, 50), (210, 50), (160, 100),
                                  (210, 100))):
        _form(p, _kreis(cx, cy, 9), rand="akzent", breite=1.5, deckkraft=0.35)
        deckkraft, s = pop(t, i * 0.08)
        _skaliert(p, s, s, cx, cy, lambda cx=cx, cy=cy, d=deckkraft: _form(p, _kreis(cx, cy, 4), "akzent",
                                                                           deckkraft=d))
    _text(p, 140, 144, bildtext("schrauben.bild"))


def _lochmuster(p: QPainter, t: float) -> None:
    _form(p, _rechteck(50, 30, 180, 90, 8), "bin", "bin_rand")
    _gestrichelt(p, _linie((140, 30), (140, 120)), "bin_rand")
    for cx, cy in ((70, 50), (70, 100), (210, 50), (210, 100)):
        _form(p, _kreis(cx, cy, 9), "akzent")
    for cx, cy in ((120, 50), (120, 100), (160, 50), (160, 100)):
        _form(p, _kreis(cx, cy, 9), "akzent", deckkraft=fd(t))
    _text(p, 140, 144, bildtext("lochmuster.bild_alle"), "text_hell", fd(t))
    _text(p, 140, 144, bildtext("lochmuster.bild_ecken"), "text_hell", bl(t))


def _ueberstand(p: QPainter, t: float) -> None:
    _gestrichelt(p, _rechteck(40, 26, 120, 90), "raster", (5, 4))
    _skaliert(p, gr(t), 1.0, 40, 71, lambda: _form(p, _rechteck(40, 26, 120, 90, 6), "bin", "bin_rand"))
    _form(p, _rechteck(58, 46, 70, 50, 10), "tasche", "kontur")
    _pfeil_rechts(p, bl(t))
    _text(p, 140, 142, bildtext("ueberstand.bild"))


def _zweifarbig(p: QPainter, t: float) -> None:
    for x, y, b, h in ((50, 24, 30, 96), (200, 24, 30, 96), (50, 100, 180, 20)):
        _form(p, _rechteck(x, y, b, h), "schnitt")
    _skaliert(p, 1.0, ly(t), 140, 100, lambda: _form(p, _rechteck(80, 88, 120, 12), "kontur"))
    d = bl(t)
    _form(p, _linie((140, 70), (140, 84)), rand="kontur", deckkraft=d)
    _form(p, _linie((135, 78), (140, 84), (145, 78)), rand="kontur", deckkraft=d)
    _text(p, 140, 62, bildtext("zweifarbig.bild_schicht"), "farbtext", d)
    _text(p, 140, 142, bildtext("zweifarbig.bild"))


def _lippe(p: QPainter, t: float) -> None:
    _form(p, _rechteck(70, 86, 140, 44), "schnitt")
    _form(p, _rechteck(70, 78, 10, 8), "akzent")
    _form(p, _rechteck(200, 78, 10, 8), "akzent")
    p.save()
    p.translate(0, dp(t))
    _form(p, _rechteck(70, 34, 140, 44), "deckel", "deckel_rand", 1.0)
    _form(p, _rechteck(82, 78, 116, 6), "deckel_rand")
    p.restore()
    _text(p, 140, 146, bildtext("lippe.bild"))


def _boden(p: QPainter, t: float) -> None:
    for x, y, b, h in ((50, 24, 30, 96), (200, 24, 30, 96), (50, 94, 180, 26)):
        _form(p, _rechteck(x, y, b, h), "schnitt")
    _form(p, _rechteck(100, 74, 80, 20, 6), "tasche", "kontur")
    d = bl(t)
    _form(p, _linie((205, 94), (205, 120)), rand="akzent", deckkraft=d)
    _form(p, _linie((201, 98), (205, 94), (209, 98)), rand="akzent", deckkraft=d)
    _form(p, _linie((201, 116), (205, 120), (209, 116)), rand="akzent", deckkraft=d)
    _text(p, 140, 142, bildtext("boden.bild"))


def _taschenpfad() -> QPainterPath:
    return _rechteck(98, 50, 84, 50, 12)


def _offset(p: QPainter, t: float) -> None:
    _bin_oben(p)
    s = of(t)
    p.save()
    p.translate(140, 75)
    p.scale(s, s)
    p.translate(-140, -75)
    pen = QPen(_farbe("akzent"), 2.0 / s)
    pen.setDashPattern([2.5, 1.5])
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(_taschenpfad())
    p.restore()
    _form(p, _taschenpfad(), "tasche", "kontur", 2.5)


def _fase(p: QPainter, t: float) -> None:
    _form(p, _rechteck(40, 40, 110, 80), "schnitt")
    _form(p, _rechteck(150, 90, 110, 30), "schnitt")
    d = bl(t)
    _form(p, _vieleck((150, 40), (124, 40), (150, 66)), "grund", "akzent", deckkraft=d)
    _form(p, _linie((124, 40), (150, 66)), rand="kontur", breite=3, deckkraft=d)
    _text(p, 140, 142, bildtext("fase.bild"))


def _steg(p: QPainter, t: float) -> None:
    # Abweichung vom Entwurf: der Steg wird zu schmal (rot) statt die Taschen auseinanderzuschieben
    _form(p, _rechteck(30, 20, 220, 110, 8), "bin", "bin_rand")
    _form(p, _rechteck(50, 40, 80, 70, 10), "tasche", "kontur")
    _form(p, _rechteck(150, 40, 80, 70, 10), "tasche", "kontur")
    d = bl(t)
    _form(p, _rechteck(130, 40, 20, 70), "akzent", deckkraft=0.6 * d)
    pfeile = QPainterPath()
    for a, b in (((130, 75), (150, 75)), ((130, 75), (135, 71)), ((130, 75), (135, 79)), ((150, 75), (145, 71)),
                 ((150, 75), (145, 79))):
        pfeile.moveTo(*a)
        pfeile.lineTo(*b)
    _form(p, pfeile, rand="weiss", breite=1.5, deckkraft=d)


def _griffmulde(p: QPainter, t: float) -> None:
    # Abweichung vom Entwurf: die Mulde wird von A nach B aufgezogen (Strich wächst), danach steht sie
    _bin_oben(p)
    _form(p, _rechteck(70, 62, 140, 34, 10), "tasche", "kontur")
    laenge = min(dw(t), 60.0) / 60.0
    a, b = 110.0, 110.0 + 60.0 * laenge
    pfad = QPainterPath()
    pfad.moveTo(a, 62)
    pfad.lineTo(b, 62)
    stift = QPen(_farbe("grund"), 36)
    stift.setCapStyle(Qt.RoundCap)
    p.setPen(stift)
    p.drawPath(pfad)
    stift = QPen(_farbe("akzent"), 2)
    p.setPen(stift)
    rand = QPainterPath()
    rand.addRoundedRect(QRectF(a - 18, 44, b - a + 36, 36), 18, 18)
    p.setBrush(Qt.NoBrush)
    p.drawPath(rand)
    deckkraft = bl(t)
    for x in (a, b):
        _form(p, _kreis(x, 62, 3.5), "akzent", deckkraft=deckkraft)


def _schnitt(p: QPainter, t: float) -> None:
    _form(p, _rechteck(50, 14, 180, 42, 12), "tasche", "kontur", 2.5)
    _form(p, _rechteck(150, 14, 80, 42), "akzent", deckkraft=0.5 * bl(t))
    _form(p, _linie((150, 6), (150, 64)), rand="akzent", breite=3, strich=dw(t))
    _form(p, _rechteck(50, 116, 180, 14), "schnitt")
    p.save()
    p.translate(0, lf(t))
    _form(p, _rechteck(150, 116, 80, 14), "akzent")
    p.restore()
    # Abweichung vom Entwurf: Beschriftung unter der Seitenansicht (y 104 überdeckte die gehobene Zone)
    _text(p, 140, 146, bildtext("schnitt.bild"))


def _querschnitt(p: QPainter, t: float) -> None:
    """Block 146: links der Bin von oben, die Ebene wandert bis zur Reihe der Magnete; rechts erscheint der Schnitt
    gefüllt, mit Taschenboden oben und zwei eingedruckten Magneten als Löcher."""
    _form(p, _rechteck(18, 22, 104, 84, 8), "bin", "bin_rand")
    _form(p, _rechteck(30, 36, 50, 26, 4), "tasche", "kontur", 2)
    for cx, cy in ((106, 36), (106, 92), (34, 92)):
        _gestrichelt(p, _kreis(cx, cy, 5), "bin_rand")
    x = 40 + 66 * keyframes(t, [(0, 0), (.1, 0), (.4, 1), (.85, 1), (1, 0)])
    _form(p, _linie((x, 12), (x, 116)), rand="akzent", breite=2.5)
    d = bl(t)
    # Schnitt bei der Lage der Ebene: Profil 104 breit (y), 40 hoch (z), Raster dahinter
    for i in range(6):
        _form(p, _linie((150 + i * 20, 30), (150 + i * 20, 100)), rand="raster", breite=0.6, deckkraft=0.5 * d)
    profil = _rechteck(150, 50, 104, 40)
    loch = QPainterPath()
    loch.addRect(QRectF(158, 78, 12, 6))
    loch.addRect(QRectF(234, 78, 12, 6))
    _form(p, profil.subtracted(loch), "akzent", deckkraft=0.45 * d)
    _form(p, profil, rand="akzent", breite=1.5, deckkraft=d)
    _form(p, loch, rand="akzent", breite=1.2, deckkraft=d)
    _form(p, _linie((240, 84), (240, 90)), rand="text_hell", breite=1.5, deckkraft=d)
    _text(p, 230, 106, bildtext("querschnitt.bild_mass"), "text_hell", deckkraft=d)
    _text(p, 140, 144, bildtext("querschnitt.bild"))


def _gezeichnet(p: QPainter, t: float, pfad: QPainterPath) -> None:
    _bin_oben(p)
    _form(p, pfad, rand="kontur", breite=3, strich=dw(t))
    _form(p, pfad, "tasche", deckkraft=0.6 * bl(t))


def _kreisform(p: QPainter, t: float) -> None:
    _gezeichnet(p, t, _kreis(140, 75, 30))


def _rechteckform(p: QPainter, t: float) -> None:
    _gezeichnet(p, t, _rechteck(105, 50, 70, 50, 3))


def _langloch(p: QPainter, t: float) -> None:
    _gezeichnet(p, t, _rechteck(86, 58, 108, 34, 17))


def _sechskant(p: QPainter, t: float) -> None:
    _gezeichnet(p, t, _vieleck((140, 41), (169.4, 58), (169.4, 92), (140, 109), (110.6, 92), (110.6, 58)))


# Grafiken für Einträge, die der Entwurf nicht zeichnet (im selben Stil)

def _anordnen(p: QPainter, t: float) -> None:
    """Zwei Taschen rücken aus der Unordnung platzsparend zusammen, der Bin schrumpft."""
    k = keyframes(t, [(0, 0), (.2, 0), (.5, 1), (.85, 1), (1, 0)])
    breite = 200 - 70 * k
    _form(p, _rechteck(140 - breite / 2, 20, breite, 110, 8), "bin", "bin_rand")

    def tasche(x0, y0, w0, h0, x1, y1, w1, h1):
        x, y = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        w, h = w0 + (w1 - w0) * k, h0 + (h1 - h0) * k
        _form(p, _rechteck(x - w / 2, y - h / 2, w, h, 8), "tasche", "kontur")
    tasche(80, 55, 70, 24, 140, 50, 100, 24)        # liegt quer, dreht sich in die Länge (90°-Schritt)
    tasche(180, 95, 24, 70, 140, 100, 100, 24)
    _text(p, 140, 144, bildtext("anordnen.bild"))


def _textform(p: QPainter, t: float) -> None:
    _bin_oben(p)
    _form(p, _rechteck(70, 36, 140, 34, 10), "tasche", "kontur")
    d = pop(t)[0]
    p.setFont(bildtext_schrift("text.bild_name"))
    p.setPen(_farbe("text_hell", d))
    text = bildtext("text.bild_name")
    p.drawText(QPointF(140 - p.fontMetrics().horizontalAdvance(text) / 2, 104), text)
    _text(p, 140, 144, bildtext("text.bild"))


def _codeform(p: QPainter, t: float) -> None:
    _bin_oben(p)
    _form(p, _rechteck(64, 50, 100, 50, 10), "tasche", "kontur")
    # 10 × 10 Module, fest gemustert (kein echter Code, nur das Bild)
    muster = ["1010101010", "1100110011", "1011001101", "1100101001", "1001100111",
              "1110010011", "1001101101", "1101001001", "1010110111", "1111111111"]
    x0, y0, m = 178, 52, 4.6
    for i, zeile in enumerate(muster):
        for j, z in enumerate(zeile):
            if z == "1":
                d, s = pop(t, (i + j) * 0.02)
                _skaliert(p, s, s, x0 + j * m + m / 2, y0 + i * m + m / 2,
                          lambda j=j, i=i, d=d: _form(p, _rechteck(x0 + j * m, y0 + i * m, m, m), "text_hell",
                                                      deckkraft=d))
    _text(p, 140, 144, bildtext("code.bild"))


def _faecher(p: QPainter, t: float) -> None:
    _bin_oben(p, 50, 20, 180, 110)
    d1 = keyframes(t, [(0, 0), (.15, 0), (.35, 1), (.85, 1), (1, 0)])
    d2 = keyframes(t, [(0, 0), (.3, 0), (.5, 1), (.85, 1), (1, 0)])
    for x in (110, 170):
        _form(p, _linie((x, 26), (x, 124)), rand="text_hell", breite=4, deckkraft=d1)
    _form(p, _linie((56, 75), (224, 75)), rand="text_hell", breite=4, deckkraft=d2)
    _text(p, 140, 144, bildtext("faecher.bild"))


def _scoop(p: QPainter, t: float) -> None:
    """Schnitt durch ein Fach (Block 136): an der linken Wand wächst die Rampe, ein Teil rutscht über sie heraus."""
    for x, y, b, h in ((50, 24, 12, 96), (218, 24, 12, 96), (50, 104, 180, 16)):
        _form(p, _rechteck(x, y, b, h), "schnitt")
    k = keyframes(t, [(0, 0), (.1, 0), (.35, 1), (.9, 1), (1, 0)])
    r = 18 + 30 * k
    rampe = QPainterPath()
    rampe.moveTo(62, 104)
    rampe.lineTo(62 + r, 104)
    rampe.arcTo(QRectF(62, 104 - 2 * r, 2 * r, 2 * r), 270, -90)
    rampe.closeSubpath()
    _form(p, rampe, "schnitt")
    bogen = QPainterPath()
    bogen.moveTo(62 + r, 104)
    bogen.arcTo(QRectF(62, 104 - 2 * r, 2 * r, 2 * r), 270, -90)
    _form(p, bogen, rand="akzent", breite=2.5, deckkraft=k)
    # das Teil (Kreis, Radius 6) rollt auf dem Bogen von oben an der Wand zum Boden und weiter ins Fach
    u = keyframes(t, [(0, 0), (.4, 0), (.65, 1), (.8, 1.6), (.9, 1.6), (1, 1.6)])
    teil, cx, cy = 6.0, 62 + r, 104 - r
    if u <= 1.0:
        w = math.radians(180 + 90 * u)
        x, y = cx + (r - teil) * math.cos(w), cy - (r - teil) * math.sin(w)
    else:
        x, y = cx + (u - 1.0) * 120, 104 - teil
    _form(p, _kreis(x, y, teil), "tasche", "kontur", deckkraft=keyframes(t, [(0, 0), (.35, 0), (.42, 1), (.9, 1),
                                                                              (1, 0)]))
    _text(p, 140, 144, bildtext("scoop.bild"))


def _trennwand(p: QPainter, t: float) -> None:
    """Draufsicht (Block 140): zwei Trennwände werden dicker, ihre Mittellinie (gestrichelt) bleibt."""
    _bin_oben(p)
    d = 4 + 8 * keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])
    for x in (110, 170):
        _form(p, _rechteck(x - d / 2, 26, d, 98), "text_hell")
        _form(p, _linie((x, 26), (x, 124)), rand="akzent", breite=1.5, strich=None)
    _text(p, 140, 144, bildtext("trennwand.bild"))


def _wandradius(p: QPainter, t: float) -> None:
    """Draufsicht (Block 140): an den Stößen der Trennwände wachsen die Rundungen in die Ecken der Fächer."""
    _bin_oben(p)
    r = 16 * keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])
    x0, y0, x1, y1, w = 56, 26, 224, 124, 6
    mx, my = 140, 75
    waende = QPainterPath()
    waende.setFillRule(Qt.WindingFill)          # die Wände überlappen am Kreuz
    waende.addRect(QRectF(mx - w / 2, y0, w, y1 - y0))
    waende.addRect(QRectF(x0, my - w / 2, x1 - x0, w))
    if r > 0.5:
        for sx in (-1, 1):
            for sy in (-1, 1):
                ex, ey = mx + sx * w / 2, my + sy * w / 2            # Ecke am Kreuz
                for cx, cy in ((ex, ey), (ex + sx * (mx - x0 - w / 2), ey), (ex, ey + sy * (my - y0 - w / 2))):
                    ox, oy = (sx, sy) if (cx, cy) == (ex, ey) else ((-sx, sy) if cy == ey else (sx, -sy))
                    quadrat = QPainterPath()
                    quadrat.addRect(QRectF(min(cx, cx + ox * r), min(cy, cy + oy * r), r, r))
                    kreis = QPainterPath()
                    kreis.addEllipse(QPointF(cx + ox * r, cy + oy * r), r, r)
                    waende.addPath(quadrat.subtracted(kreis))
    _form(p, waende.simplified(), "text_hell")
    _text(p, 140, 144, bildtext("wandradius.bild"))


def _farben(p: QPainter, t: float) -> None:
    """Block 140, Gruppe „Farben“: oben die Farbflächen der zwei Filamente (Anzeigefarben wie in der 3MF), darunter
    ein Schnitt durch die Tasche; Boden und erhabene Schrift wechseln in Filament 2."""
    from .drucken import FARBE_ZWEITE_HEX
    from .netzdatei import FARBE_GRUND
    grau, orange = QColor.fromRgbF(*FARBE_GRUND).name(), FARBE_ZWEITE_HEX
    for x, farbe, text in ((80, grau, bildtext("farben.bild_1")), (200, orange, bildtext("farben.bild_2"))):
        _form(p, _rechteck(x - 12, 12, 24, 24, 4), farbe, "bin_rand", 1.0)
        _text(p, x, 52, text, "text_hell")
    k = keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])
    for x, y, b, h in ((40, 66, 24, 64), (216, 66, 24, 64), (40, 112, 200, 18)):
        _form(p, _rechteck(x, y, b, h), grau)
    _form(p, _rechteck(64, 104, 152, 8), grau)
    _form(p, _rechteck(64, 104, 152, 8), orange, deckkraft=k)              # farbiger Boden
    for x in (110, 124, 138, 152, 166):                                   # erhabene Schrift auf dem Boden
        _form(p, _rechteck(x - 4, 96, 8, 8), orange, deckkraft=k)


def _einsatzbibliothek(p: QPainter, t: float) -> None:
    """Block 146, linke Leiste im Einsatz: Der Umschalter springt von „Werkzeuge“ auf „Einsätze“, die Einsätze
    erscheinen, ein Doppelklick auf den unteren öffnet ihn (blau hinterlegt wie der offene Einsatz)."""
    g = keyframes(t, [(0, 0), (.12, 0), (.24, 1), (.9, 1), (1, 0)])
    _form(p, _rechteck(40, 10, 200, 28, 7), "bin", "bin_rand", 1.0)
    _form(p, _rechteck(43 + 97 * g, 13, 97, 22, 5), "deckel")
    _text(p, 91, 28, bildtext("einsatzbibliothek.bild_werkzeuge"), "weiss" if g < 0.5 else "text")
    _text(p, 189, 28, bildtext("einsatzbibliothek.bild_einsaetze"), "weiss" if g >= 0.5 else "text")
    zeilen = keyframes(t, [(0, 0), (.2, 0), (.32, 1), (.9, 1), (1, 0)])
    offen = keyframes(t, [(0, 0), (.62, 0), (.68, 1), (.9, 1), (1, 0)])
    for i, y in enumerate((46, 72, 98)):
        if i == 0:                                                  # bisher offen
            _form(p, _rechteck(40, y, 200, 24, 6), "akzent", deckkraft=0.18 * zeilen * (1 - offen))
        if i == 2:                                                  # per Doppelklick geöffnet
            _form(p, _rechteck(40, y, 200, 24, 6), "akzent", deckkraft=0.18 * offen)
            _form(p, _rechteck(40, y, 200, 24, 6), rand="akzent", breite=1.0, deckkraft=0.6 * offen)
        _form(p, _rechteck(46, y + 4, 24, 16, 3), "bin", "bin_rand", 1.0, deckkraft=zeilen)
        _form(p, _rechteck(51, y + 8, 14, 8, 2), "tasche", deckkraft=zeilen)
        _form(p, _rechteck(78, y + 6, 90 - 16 * i, 5, 2), "text_hell", deckkraft=zeilen)
        _form(p, _rechteck(78, y + 14, 54, 4, 2), "raster", deckkraft=zeilen)
    # Zeiger zur unteren Zeile, zweimal kurz gedrückt (Lichthof)
    x = 150 + 40 * keyframes(t, [(0, 0), (.36, 0), (.5, 1), (1, 1)])
    y = 60 + 50 * keyframes(t, [(0, 0), (.36, 0), (.5, 1), (1, 1)])
    for a, b in ((.52, .57), (.58, .63)):
        klick = keyframes(t, [(0, 0), (a, 0), ((a + b) / 2, 1), (b, 0), (1, 0)])
        _form(p, _kreis(x, y, 9), "akzent", deckkraft=0.45 * klick)
    _e_zeiger(p, x, y, zeilen)
    _text(p, 140, 144, bildtext("einsatzbibliothek.bild"))


def _werkzeug(p: QPainter) -> QPainterPath:
    return _vieleck((-40, -10), (20, -10), (40, -18), (40, 18), (20, 10), (-40, 10))


def _lage(p: QPainter, t: float) -> None:
    _bin_oben(p)
    _gestrichelt(p, _linie((50, 75), (230, 75)), "raster")
    _gestrichelt(p, _linie((140, 20), (140, 130)), "raster")
    k = keyframes(t, [(0, 0), (.2, 0), (.5, 1), (.85, 1), (1, 0)])
    p.save()
    p.translate(120 + 40 * k, 85 - 25 * k)
    _form(p, _werkzeug(p), "tasche", "kontur")
    p.restore()
    _text(p, 140, 144, bildtext("lage.bild"))


def _drehung(p: QPainter, t: float) -> None:
    _bin_oben(p)
    grad = keyframes(t, [(0, 0), (.2, 0), (.5, 90), (.85, 90), (1, 0)])
    p.save()
    p.translate(140, 75)
    p.rotate(-grad)
    _form(p, _werkzeug(p), "tasche", "kontur")
    p.restore()
    bogen = QPainterPath()
    bogen.arcMoveTo(QRectF(140 - 50, 75 - 50, 100, 100), 0)
    bogen.arcTo(QRectF(140 - 50, 75 - 50, 100, 100), 0, max(grad, 0.1))
    _form(p, bogen, rand="akzent", breite=2, deckkraft=bl(t))
    _text(p, 140, 144, bildtext("drehung.bild"))


def _spiegeln(p: QPainter, t: float) -> None:
    _bin_oben(p)
    _gestrichelt(p, _linie((140, 24), (140, 126)), "akzent", (5, 4), 1.5)
    s = keyframes(t, [(0, 1), (.2, 1), (.5, -1), (.85, -1), (1, 1)])
    p.save()
    p.translate(140, 75)
    p.scale(s, 1)
    p.translate(30, 0)
    _form(p, _werkzeug(p), "tasche", "kontur")
    p.restore()
    _text(p, 140, 144, bildtext("spiegeln.bild"))


def _einsatz_standard(p: QPainter, t: float) -> None:
    """Block 127 (S93): Der Einsatz links gibt seine Einstellungen (Fuß mit Magneten, Tasche mit Fase) an zwei neue,
    leere Bins rechts weiter; die erscheinen nacheinander."""
    def bin_mit_fuss(x: float, y: float, b: float, h: float, deckkraft: float = 1.0) -> None:
        _form(p, _rechteck(x, y, b, h, 6), "bin", "bin_rand", deckkraft=deckkraft)
        for i in range(2):
            _form(p, _kreis(x + b * (0.3 + 0.4 * i), y + h - 10, 4), "akzent", deckkraft=deckkraft)
    bin_mit_fuss(30, 30, 90, 90)
    _form(p, _rechteck(46, 44, 58, 30, 8), "tasche", "kontur")
    _pfeil_rechts(p, bl(t), 126, 75)
    for i, (x, y) in enumerate(((170, 24), (200, 70))):
        d, s = pop(t, 0.15 + i * 0.15)
        _skaliert(p, s, s, x + 30, y + 26, lambda x=x, y=y, d=d: bin_mit_fuss(x, y, 60, 52, d))
    _text(p, 140, 144, bildtext("einsatz_standard.bild"))


# Raster und Ausrichten (Block 128, S96): je Schalter der Leiste unter der Draufsicht eine Karte

def _rast_tasche(p: QPainter, x: float, y: float, b: float = 46, h: float = 26, deckkraft: float = 1.0) -> None:
    _form(p, _rechteck(x - b / 2, y - h / 2, b, h, 6), "tasche", "kontur", deckkraft=deckkraft)


def _rast_marke(p: QPainter, x: float, y: float, kante: bool, deckkraft: float) -> None:
    pfad = _rechteck(x - 4, y - 4, 8, 8) if kante else _kreis(x, y, 4)
    _form(p, pfad, "grund", "akzent", breite=1.5, deckkraft=deckkraft)


def _rast_raster(p: QPainter, t: float) -> None:
    """Die Tasche springt beim Ziehen von Rasterpunkt zu Rasterpunkt, ihre Mitte sitzt immer auf einem Punkt."""
    _bin_oben(p)
    for i in range(9):
        for j in range(6):
            _form(p, _kreis(60 + i * 20, 30 + j * 18, 1.3), "raster")
    k = keyframes(t, [(0, 0), (.15, 0), (.7, 4), (.85, 4), (1, 0)])
    schritt = math.floor(k + 0.5)
    x, y = 80 + schritt * 20, 102 - (schritt // 2) * 18     # schräg nach rechts oben, Punkt für Punkt
    _rast_tasche(p, x, y)
    _form(p, _kreis(x, y, 3), "akzent")
    _text(p, 140, 144, bildtext("rast_raster.bild"))


def _rast_fluchten(p: QPainter, t: float) -> None:
    """Die untere Tasche rückt nach links, bis ihre linke Kante mit der oberen fluchtet; dann erscheint die Linie."""
    _bin_oben(p)
    _rast_tasche(p, 110, 48, 70, 24)
    k = keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])
    x = 165 - 65 * k                                 # linke Kante 140 → 75
    _rast_tasche(p, x, 100, 50, 24)
    d = bl(t)
    if d > 0.5:
        _gestrichelt(p, _linie((75, 48), (75, 100)), "akzent", (4, 3), 1.5)
    _rast_marke(p, 75, 48, True, d)
    _rast_marke(p, 75, 100, True, d)
    _text(p, 140, 144, bildtext("rast_fluchten.bild"))


def _rast_mitte(p: QPainter, t: float) -> None:
    """Die Tasche rückt auf die senkrechte Mittellinie des Bins; die Linie leuchtet, ein Kreis markiert die Mitte."""
    _bin_oben(p)
    _gestrichelt(p, _linie((140, 22), (140, 128)), "raster", (3, 4))
    _gestrichelt(p, _linie((52, 75), (228, 75)), "raster", (3, 4))
    k = keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])
    x = 190 - 50 * k
    _rast_tasche(p, x, 52, 56, 26)
    d = bl(t)
    _form(p, _linie((140, 22), (140, 128)), rand="akzent", breite=1.5, deckkraft=d)
    _rast_marke(p, 140, 52, False, d)
    _text(p, 140, 144, bildtext("rast_mitte.bild"))


def _rast_abstaende(p: QPainter, t: float) -> None:
    """Zwei Taschen mit Abstand, die dritte rückt nach, bis ihr Abstand gleich ist; Maßpfeile zeigen beide."""
    _bin_oben(p)
    _rast_tasche(p, 82, 70, 40, 40)
    _rast_tasche(p, 132, 70, 40, 40)
    k = keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])
    x = 215 - 33 * k
    _rast_tasche(p, x, 70, 40, 40)
    d = bl(t)
    for x0 in (102, 152):
        _form(p, _linie((x0, 100), (x0 + 10, 100)), rand="akzent", breite=1.5, deckkraft=d)
        for spitze, r in ((x0, 1), (x0 + 10, -1)):
            _form(p, _vieleck((spitze, 100), (spitze + 4 * r, 97), (spitze + 4 * r, 103)), "akzent", deckkraft=d)
    _text(p, 140, 144, bildtext("rast_abstaende.bild"))


def _spiel(p: QPainter, t: float) -> None:
    """Block 131: Schnitt durch die Vertiefung im Boden, die Einlage senkt sich hinein; der Spalt links und rechts
    leuchtet auf und ist das Spiel."""
    _form(p, _rechteck(40, 70, 200, 50), "schnitt")
    _form(p, _rechteck(80, 70, 120, 14), "grund")              # Vertiefung im Bin
    p.save()
    p.translate(0, keyframes(t, [(0, -34), (.1, -34), (.45, 0), (.85, 0), (1, -34)]))
    _form(p, _rechteck(84, 70, 112, 14), "kontur")             # Einlage, rundum etwas kleiner
    p.restore()
    d = bl(t)
    for x in (82, 198):
        _form(p, _linie((x, 58), (x, 66)), rand="akzent", breite=1.5, deckkraft=d)
    _text(p, 140, 50, bildtext("spiel.bild_spalt"), "akzent", d)
    _text(p, 140, 144, bildtext("spiel.bild"))


def _zapfen(p: QPainter, t: float) -> None:
    """Block 131: Einlage von unten mit zwei Zapfen, die in die Bohrungen im Bin fallen."""
    _form(p, _rechteck(40, 76, 200, 44), "schnitt")
    _form(p, _rechteck(70, 76, 140, 12), "grund")
    for x in (95, 185):                                        # Bohrungen im Bin
        _form(p, _rechteck(x - 5, 88, 10, 14), "grund")
    p.save()
    p.translate(0, keyframes(t, [(0, -36), (.1, -36), (.45, 0), (.85, 0), (1, -36)]))
    _form(p, _rechteck(72, 76, 136, 12), "kontur")
    for x in (95, 185):
        _form(p, _rechteck(x - 4, 88, 8, 11), "kontur")
    p.restore()
    _text(p, 140, 144, bildtext("zapfen.bild"))


def _label_separat(p: QPainter, t: float) -> None:
    """Block 131: flache Tasche im Bin, das Label mit erhabener Schrift senkt sich bündig hinein."""
    _form(p, _rechteck(30, 80, 220, 40), "schnitt")
    _form(p, _rechteck(70, 80, 140, 12, 3), "grund")
    p.save()
    p.translate(0, keyframes(t, [(0, -36), (.1, -36), (.45, 0), (.85, 0), (1, -36)]))
    _form(p, _rechteck(72, 80, 136, 12, 3), "deckel", "deckel_rand", 1.0)
    for x in (88, 108, 128, 148, 168, 188):                     # erhabene Zeichen in der zweiten Farbe
        _form(p, _rechteck(x - 4, 74, 8, 6), "kontur")
    p.restore()
    _text(p, 140, 144, bildtext("label_separat.bild"))


def _form_hoehe(p: QPainter, t: float) -> None:
    """Block 136: Schnitt durch ein Fach zwischen zwei Trennwänden. Links wächst ein Sockel aus dem Fachboden, rechts
    senkt sich eine Vertiefung hinein; darunter bleibt der Boden über dem Fuß stehen."""
    _form(p, _rechteck(40, 100, 200, 22), "schnitt")                 # Fachboden über dem Fuß
    for x in (40, 232):                                              # Trennwände
        _form(p, _rechteck(x, 34, 8, 66), "schnitt")
    k = keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])
    hoch = 52 * k
    _form(p, _rechteck(80, 100 - hoch, 26, hoch + 1), "akzent", deckkraft=0.9)      # Sockel
    tief = 12 * k
    _form(p, _rechteck(160, 100, 40, tief), "grund")                 # Vertiefung, Boden bleibt
    _text(p, 93, 40, bildtext("form_hoehe.bild_sockel"), "akzent", k)
    _text(p, 180, 92, bildtext("form_hoehe.bild_tiefe"), "text_hell", k)
    _text(p, 140, 144, bildtext("form_hoehe.bild"))


def _eigener_massstab(p: QPainter, t: float) -> None:
    """Block 134 (F60): Lineal im Foto, eine Linie wächst von Strich 0 bis 100, an den Enden Fadenkreuze, darüber
    die eingegebene Länge."""
    _form(p, _rechteck(30, 62, 220, 34, 3), "farbtext", "bin_rand", 1.0, deckkraft=0.85)
    for i in range(21):                                        # Teilung: alle 10 Striche ein langer
        x = 40 + i * 10
        lang = 14 if i % 10 == 0 else (10 if i % 5 == 0 else 6)
        _form(p, _linie((x, 62), (x, 62 + lang)), rand="grund", breite=1.0)
    anteil = keyframes(t, [(0, 0), (.1, 0), (.45, 1), (.85, 1), (1, 0)])
    x0, x1 = 40, 40 + 200 * anteil
    _form(p, _linie((x0, 80), (x1, 80)), rand="bezug", breite=2.5)
    for x in (x0, x1) if anteil > 0.02 else (x0,):
        _form(p, _kreis(x, 80, 5), rand="bezug", breite=2.0)
    deckkraft = keyframes(t, [(0, 0), (.45, 0), (.55, 1), (.85, 1), (1, 0)])
    _form(p, _rechteck(112, 26, 56, 22, 4), "bezug", deckkraft=deckkraft)
    _text(p, 140, 41, bildtext("eigener_massstab.bild_laenge"), "weiss", deckkraft)
    _text(p, 140, 132, bildtext("eigener_massstab.bild"))


# Erfassung (Block 135, UI9): Werkzeugleiste und Seitenfeld. Gemeinsame Szene: helles Blatt im Foto, ein Werkzeug
# (dunkler Griff, heller Schaft), erkannte Fläche orange wie in der Vorschau. Bei Reglern läuft unten ein kleiner
# Schieber mit: Der Knopf wandert nach rechts, während sich das Bild ändert, so ist die Drehrichtung zu sehen.

F.update({
    "papier": "#dcd8ce",          # Blatt im Foto (hell, auch im dunklen Bild)
    "griff": "#30353d",           # dunkler Griff, findet die Erkennung immer
    "chrom": "#b4bac2",           # heller, glänzender Schaft, kaum dunkler als das Papier
    "glanz": "#f4f2ec",           # Spiegelung, so hell wie Papier
    "pinsel": "#3cc83c",          # Pinselstrich (FARBE_KORREKTUR_WERKZEUG in gui.py)
})


def _wert(t: float) -> float:
    """Gemeinsamer Verlauf der Regler-Karten: 0 (Knopf links), gleitet auf 1, bleibt, gleitet zurück."""
    return keyframes(t, [(0, 0), (.15, 0), (.45, 1), (.85, 1), (1, 0)])


def _e_blatt(p: QPainter, x=30, y=10, b=220, h=92) -> None:
    _form(p, _rechteck(x, y, b, h, 3), "papier")


def _e_griff() -> QPainterPath:
    return _rechteck(56, 40, 70, 30, 12)


def _e_schaft() -> QPainterPath:
    return _vieleck((126, 49), (204, 49), (214, 55), (204, 61), (126, 61))


def _e_werkzeug(p: QPainter, schaft: str = "chrom") -> None:
    _form(p, _e_griff(), "griff")
    _form(p, _e_schaft(), schaft)


def _e_erkannt(p: QPainter, pfad: QPainterPath, deckkraft: float = 1.0) -> None:
    """Erkannte Fläche: orange hinterlegt, Rand in voller Farbe."""
    _form(p, pfad, "kontur", deckkraft=0.45 * deckkraft)
    _form(p, pfad, rand="kontur", breite=1.5, deckkraft=deckkraft)


def _e_regler(p: QPainter, anteil: float, y: float = 118, x: float = 80, b: float = 120) -> None:
    """Kleiner Schieber: Spur, gefüllter Teil in Akzentfarbe, Knopf bei `anteil` (0 bis 1)."""
    _form(p, _linie((x, y), (x + b, y)), rand="raster", breite=3)
    _form(p, _linie((x, y), (x + b * anteil, y)), rand="akzent", breite=3)
    _form(p, _kreis(x + b * anteil, y, 6), "weiss", "akzent", 2)


def _e_zeiger(p: QPainter, x: float, y: float, deckkraft: float = 1.0) -> None:
    """Mauszeiger mit der Spitze bei x, y."""
    _form(p, _vieleck((x, y), (x, y + 16), (x + 4, y + 12), (x + 7, y + 18), (x + 9, y + 17), (x + 6, y + 11),
                      (x + 11, y + 11)), "weiss", "grund", 1.2, deckkraft)


def _erf_zeiger(p: QPainter, t: float) -> None:
    """Klick wählt das obere Werkzeug (Lichthof), Doppelklick nimmt das untere aus dem Export (blass)."""
    _e_blatt(p)
    oben, unten = _rechteck(60, 22, 110, 22, 10), _rechteck(110, 62, 110, 22, 10)
    gewaehlt = keyframes(t, [(0, 0), (.2, 0), (.28, 1), (.9, 1), (1, 0)])
    aus = keyframes(t, [(0, 0), (.55, 0), (.62, 1), (.9, 1), (1, 0)])
    _form(p, oben, rand="akzent", breite=7, deckkraft=0.5 * gewaehlt)
    _e_erkannt(p, oben)
    _e_erkannt(p, unten, 1 - 0.75 * aus)
    k = keyframes(t, [(0, 0), (.05, 0), (.2, 1), (.4, 1), (.55, 2), (1, 2)])
    x, y = (200 - 85 * k, 100 - 70 * k) if k <= 1 else (115 + 50 * (k - 1), 30 + 42 * (k - 1))
    _e_zeiger(p, x, y)
    _text(p, 140, 144, bildtext("erfassung_zeiger.bild"))


def _erf_pinsel(p: QPainter, t: float) -> None:
    """Die Spitze des Schafts fehlt (Spiegelung); der Pinsel malt sie grün dazu, danach ist sie erkannt."""
    _e_blatt(p)
    _e_werkzeug(p)
    anteil = keyframes(t, [(0, 0), (.15, 0), (.5, 1), (.9, 1), (1, 0)])
    fehlt = QRectF(160, 40, 70, 30)
    teil = QPainterPath()
    teil.addRect(QRectF(0, 0, 160, 150))
    _e_erkannt(p, _e_griff().united(_e_schaft().intersected(teil)))
    strich = _linie((158, 55), (158 + 56 * anteil, 55))
    if anteil > 0.01:
        stift = QPen(_farbe("pinsel", 0.6), 12)
        stift.setCapStyle(Qt.RoundCap)
        p.setPen(stift)
        p.drawPath(strich)
    _form(p, _kreis(158 + 56 * anteil, 55, 6), rand="weiss", breite=1.5)
    rest = QPainterPath()
    rest.addRect(fehlt)
    _e_erkannt(p, _e_schaft().intersected(rest), keyframes(t, [(0, 0), (.5, 0), (.6, 1), (.9, 1), (1, 0)]))
    _text(p, 140, 144, bildtext("erfassung_pinsel.bild"))


def _erf_messen(p: QPainter, t: float) -> None:
    """Eine Strecke wird über das Werkzeug gezogen, danach erscheint die Länge."""
    _e_blatt(p)
    _e_werkzeug(p)
    _e_erkannt(p, _e_griff().united(_e_schaft()))
    anteil = keyframes(t, [(0, 0), (.1, 0), (.45, 1), (.9, 1), (1, 0)])
    x0, x1 = 56, 56 + 158 * anteil
    _form(p, _linie((x0, 86), (x1, 86)), rand="akzent", breite=2)
    for x in (x0, x1):
        _form(p, _linie((x, 80), (x, 92)), rand="akzent", breite=2)
    d = keyframes(t, [(0, 0), (.45, 0), (.55, 1), (.9, 1), (1, 0)])
    _form(p, _rechteck(106, 16, 68, 20, 4), "grund", deckkraft=0.85 * d)
    _text(p, 140, 30, bildtext("erfassung_messen.bild_wert"), "weiss", d)
    _text(p, 140, 144, bildtext("erfassung_messen.bild"))


def _erf_feinschliff(p: QPainter, t: float) -> None:
    """Fertige Kontur mit Markern an den Ecken; ein Marker wird nach außen gezogen, die Kontur folgt."""
    _e_blatt(p)
    k = _wert(t)
    punkte = [(60, 30), (150, 26), (215, 40), (215 + 12 * k, 66 + 8 * k), (150, 82), (60, 80)]
    pfad = _vieleck(*punkte)
    _form(p, pfad, "kontur", deckkraft=0.3)
    _form(p, pfad, rand="kontur", breite=2)
    for i, (x, y) in enumerate(punkte):
        aktiv = i == 3
        _form(p, _rechteck(x - 4, y - 4, 8, 8), "akzent" if aktiv else "weiss", "grund", 1.2)
    _e_zeiger(p, punkte[3][0] + 2, punkte[3][1] + 2)
    _text(p, 140, 144, bildtext("erfassung_feinschliff.bild"))


def _erf_symmetrie(p: QPainter, t: float) -> None:
    """Werkzeug mit Achse (Block 142): ein Punkt der linken Hälfte wird gezogen, die rechte folgt gespiegelt."""
    _e_blatt(p)
    k = _wert(t)
    mitte = 140
    links = [(mitte, 22), (104, 28), (78 - 14 * k, 50 - 4 * k), (104, 72), (mitte, 86)]
    rechts = [(2 * mitte - x, y) for x, y in links]
    _form(p, _vieleck(*links, *rechts[::-1][1:-1]), "kontur", deckkraft=0.3)
    _form(p, _linie(*links), rand="kontur", breite=2)
    _gestrichelt(p, _linie(*rechts), "kontur", (4, 3), 2)
    _gestrichelt(p, _linie((mitte, 14), (mitte, 96)), "akzent", (6, 3), 1.5)
    x, y = links[2]
    _form(p, _rechteck(x - 4, y - 4, 8, 8), "akzent", "grund", 1.2)
    gx, gy = rechts[2]
    _form(p, _rechteck(gx - 4, gy - 4, 8, 8), "weiss", "grund", 1.2)
    _e_zeiger(p, x + 2, y + 2)
    _text(p, 140, 144, bildtext("erfassung_symmetrie.bild"))


def _erf_pinselgroesse(p: QPainter, t: float) -> None:
    """Der Pinselstrich wird breiter, während der Knopf des Reglers nach rechts wandert."""
    _e_blatt(p)
    k = _wert(t)
    radius = 3 + 9 * k
    pfad = QPainterPath(QPointF(60, 70))
    pfad.cubicTo(100, 20, 160, 100, 205, 45)
    stift = QPen(_farbe("pinsel", 0.6), 2 * radius)
    stift.setCapStyle(Qt.RoundCap)
    p.setPen(stift)
    p.setBrush(Qt.NoBrush)
    p.drawPath(pfad)
    _form(p, _kreis(205, 45, radius), rand="weiss", breite=1.5)
    _e_regler(p, k)
    _text(p, 140, 144, bildtext("erfassung_pinselgroesse.bild"))


def _erf_bezug(p: QPainter, t: float) -> None:
    """Bezug A4: das schräg fotografierte Blatt wird über seine vier Ecken gerade gerechnet."""
    k = _wert(t)
    schraeg = ((70, 22), (214, 14), (236, 112), (44, 104))
    gerade = ((70, 14), (210, 14), (210, 112), (70, 112))
    ecken = [(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k) for a, b in zip(schraeg, gerade)]
    _form(p, _vieleck(*ecken), "papier")
    mitte_x = sum(e[0] for e in ecken) / 4
    mitte_y = sum(e[1] for e in ecken) / 4
    _form(p, _rechteck(mitte_x - 40, mitte_y - 9, 80, 18, 8), "griff")
    for x, y in ecken:
        _form(p, _kreis(x, y, 4), "grund", "akzent", 1.5)
    _text(p, 140, 136, bildtext("erfassung_bezug.bild"))


def _erf_sollmass(p: QPainter, t: float) -> None:
    """Kalibrierquadrat im Foto; das Maß der Kante erscheint darüber."""
    _e_blatt(p, 30, 10, 220, 100)
    _form(p, _rechteck(110, 42, 60, 60), "griff")
    d = bl(t)
    _form(p, _rechteck(106, 38, 68, 68, 3), rand="akzent", breite=2, deckkraft=d)
    _form(p, _linie((110, 26), (170, 26)), rand="akzent", breite=1.5, deckkraft=d)
    for x, r in ((110, 1), (170, -1)):
        _form(p, _vieleck((x, 26), (x + 5 * r, 23), (x + 5 * r, 29)), "akzent", deckkraft=d)
    _text(p, 140, 22, bildtext("erfassung_sollmass.bild_mass"), "grund", d)
    _text(p, 140, 136, bildtext("erfassung_sollmass.bild"))


def _erf_kontrolle(p: QPainter, t: float) -> None:
    """Das Quadrat wird nachgemessen; die Zeile „Kontrollmessung“ zeigt Maß und Abweichung."""
    _e_blatt(p, 30, 10, 220, 100)
    _form(p, _rechteck(60, 37, 46, 46), "griff")
    anteil = keyframes(t, [(0, 0), (.1, 0), (.4, 1), (.9, 1), (1, 0)])
    _form(p, _rechteck(56, 33, 54, 54, 3), rand="akzent", breite=2, strich=216 * anteil)
    d = keyframes(t, [(0, 0), (.4, 0), (.5, 1), (.9, 1), (1, 0)])
    _form(p, _rechteck(124, 49, 112, 22, 4), "bin", "bin_rand", 1.0, deckkraft=d)
    _text(p, 180, 64, bildtext("erfassung_kontrolle.bild_wert"), "text_hell", d)
    _text(p, 140, 136, bildtext("erfassung_kontrolle.bild"))


def _erf_empfindlichkeit(p: QPainter, t: float) -> None:
    """Niedrig findet die Erkennung nur den dunklen Griff; nach rechts gedreht auch den hellen Schaft."""
    _e_blatt(p)
    _e_werkzeug(p)
    k = _wert(t)
    _e_erkannt(p, _e_griff())
    _e_erkannt(p, _e_schaft(), k)
    _e_regler(p, 0.25 + 0.55 * k)
    _text(p, 140, 144, bildtext("erfassung_empfindlichkeit.bild"))


def _erf_luecken(p: QPainter, t: float) -> None:
    """Eine Spiegelung unterbricht die Kante des Schafts; die Erkennung läuft dort ins Werkzeug. Nach rechts gedreht
    überbrückt der Regler die Lücke und der Schaft ist ganz erkannt."""
    _e_blatt(p)
    _e_werkzeug(p)
    glanz = _ellipse(170, 49, 14, 7)
    _form(p, glanz, "glanz")
    k = _wert(t)
    loch = QPainterPath()
    loch.addRect(QRectF(150, 40, 70, 30))
    _e_erkannt(p, _e_griff().united(_e_schaft().subtracted(loch)))
    _e_erkannt(p, _e_schaft().intersected(loch), k)
    _form(p, _linie((157, 47), (183, 47)), rand="akzent", breite=2, deckkraft=k)
    _e_regler(p, 0.05 + 0.6 * k)
    _text(p, 140, 144, bildtext("erfassung_luecken.bild"))


def _erf_helligkeit(p: QPainter, t: float) -> None:
    """Der Chromschaft ist kaum dunkler als das Papier. Liegt der Bereich zwischen den Fahnen auf seiner Helligkeit,
    zählt er als Werkzeug."""
    _e_blatt(p, 30, 10, 220, 72)
    _form(p, _rechteck(56, 30, 70, 30, 12), "griff")
    schaft = _vieleck((126, 39), (204, 39), (214, 45), (204, 51), (126, 51))
    _form(p, schaft, "chrom")
    _e_erkannt(p, _rechteck(56, 30, 70, 30, 12))
    k = _wert(t)
    _e_erkannt(p, schaft, k)
    # Leiste 0 bis 110 % der Papierhelligkeit, Fahnen „von“ und „bis“
    x0, b = 50, 180
    verlauf = QPainterPath()
    verlauf.addRoundedRect(QRectF(x0, 96, b, 12), 3, 3)
    g = QLinearGradient(x0, 0, x0 + b, 0)
    g.setColorAt(0, QColor("#111111"))
    g.setColorAt(1, QColor(F["glanz"]))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawPath(verlauf)
    von, bis = x0 + b * (0.15 + 0.5 * k), x0 + b * (0.35 + 0.5 * k)
    _form(p, _rechteck(von, 94, bis - von, 16, 2), "akzent", deckkraft=0.35)
    for x in (von, bis):
        _form(p, _linie((x, 90), (x, 112)), rand="akzent", breite=2.5)
    _text(p, 140, 136, bildtext("erfassung_helligkeit.bild"))


def _erf_innen(p: QPainter, t: float) -> None:
    """Ringschlüssel: mit dem Schalter bekommt auch das Loch im Ring eine eigene Kontur."""
    _e_blatt(p)
    ring = _kreis(90, 56, 28).united(_rechteck(110, 46, 110, 20, 8))
    loch = _kreis(90, 56, 12)
    _form(p, ring.subtracted(loch), "griff")
    _e_erkannt(p, ring)
    _form(p, loch, "papier")
    d = bl(t)
    _form(p, loch, rand="kontur", breite=2, strich=80 * d)
    _form(p, _rechteck(78, 110, 14, 14, 3), rand="text_hell", breite=1.5)
    _form(p, _rechteck(81, 113, 8, 8, 1), "akzent", deckkraft=d)
    _form(p, _kreis(90, 56, 18), rand="akzent", breite=1.2, deckkraft=0.6 * d)
    _text(p, 160, 121, bildtext("erfassung_innen.bild"))


def _erf_uebertragen(p: QPainter, t: float) -> None:
    """Das gewählte Werkzeug gibt seine Regler an die anderen weiter; dort erscheint dasselbe Reglersymbol."""
    _e_blatt(p)
    werkzeuge = ((50, 26), (130, 22), (130, 66))

    def symbol(x, y, d=1.0, s=1.0):
        def zeichnen():
            _form(p, _rechteck(x - 9, y - 7, 18, 14, 3), "akzent", deckkraft=d)
            for i, lage in enumerate((0.3, 0.7)):
                _form(p, _linie((x - 5, y - 3 + 6 * i), (x + 5, y - 3 + 6 * i)), rand="weiss", breite=1.2,
                      deckkraft=d)
                _form(p, _kreis(x - 5 + 10 * lage, y - 3 + 6 * i, 1.6), "weiss", deckkraft=d)
        _skaliert(p, s, s, x, y, zeichnen)

    for i, (x, y) in enumerate(werkzeuge):
        pfad = _rechteck(x, y, 76, 22, 10)
        if i == 0:
            _form(p, pfad, rand="akzent", breite=7, deckkraft=0.5)
        _e_erkannt(p, pfad)
    symbol(88, 37 + 22)
    d = bl(t)
    for _x, y0 in werkzeuge[1:]:
        _form(p, _linie((98, 58), (126, y0 + 11)), rand="akzent", breite=1.5, deckkraft=d)
    for i, (x, y) in enumerate(werkzeuge[1:]):                # Symbol rechts neben dem Werkzeug, auf dem Blatt
        deckkraft, s = pop(t, 0.3 + 0.15 * i)
        symbol(x + 90, y + 11, deckkraft, s)
    _text(p, 140, 132, bildtext("erfassung_uebertragen.bild"))


def _erf_umriss(p: QPainter, t: float) -> None:
    """Zange mit offenem Maul: nach rechts gedreht füllt der Umriss den Spalt, am Anschlag liegt er wie ein
    Gummiband um das Werkzeug."""
    _e_blatt(p)
    zange = (_rechteck(60, 24, 130, 16, 6).united(_rechteck(60, 70, 130, 16, 6))
             .united(_rechteck(170, 24, 40, 62, 8)))
    _form(p, zange, "griff")
    k = _wert(t)
    huelle = _rechteck(60, 24, 150, 62, 8)
    _form(p, zange, "kontur", deckkraft=0.45)
    _form(p, huelle.subtracted(zange), "kontur", deckkraft=0.45 * k)
    _form(p, zange, rand="kontur", breite=1.5, deckkraft=1 - k)
    _form(p, huelle, rand="kontur", breite=1.5, deckkraft=k)
    _e_regler(p, 0.1 + 0.9 * k)
    _text(p, 140, 144, bildtext("erfassung_umriss.bild"))


def _erf_toleranz(p: QPainter, t: float) -> None:
    """Gemessene Kante (Bogen) und der Umriss als Linienzug darauf: nach rechts gedreht weniger Punkte, gröber."""
    _e_blatt(p)
    k = _wert(t)
    mitte, r = QPointF(140, 96), 74.0
    bogen = QPainterPath()
    bogen.arcMoveTo(QRectF(mitte.x() - r, mitte.y() - r, 2 * r, 2 * r), 180)
    bogen.arcTo(QRectF(mitte.x() - r, mitte.y() - r, 2 * r, 2 * r), 180, -180)
    _form(p, bogen, rand="griff", breite=6)
    n = int(round(14 - 11 * k))
    punkte = [(mitte.x() - r * math.cos(math.pi * i / n), mitte.y() - r * math.sin(math.pi * i / n))
              for i in range(n + 1)]
    _form(p, _linie(*punkte), rand="kontur", breite=2)
    for x, y in punkte:
        _form(p, _kreis(x, y, 2.5), "akzent")
    _e_regler(p, 0.1 + 0.8 * k)
    _text(p, 140, 144, bildtext("erfassung_toleranz.bild"))


def _erf_offset(p: QPainter, t: float) -> None:
    """Um das erkannte Werkzeug wächst ein gleichmäßiger Rand nach außen."""
    _e_blatt(p)
    k = _wert(t)
    werkzeug = _e_griff().united(_e_schaft())
    if k > 0.01:
        stroker = QPainterPathStroker()
        stroker.setWidth(2 * 10 * k)
        stroker.setJoinStyle(Qt.RoundJoin)
        stroker.setCapStyle(Qt.RoundCap)
        aussen = stroker.createStroke(werkzeug).united(werkzeug).simplified()
        _form(p, aussen, "akzent", deckkraft=0.25)
        pen = QPen(_farbe("akzent"), 1.5)
        pen.setDashPattern([3, 2])
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(aussen)
    _form(p, _e_griff(), "griff")
    _form(p, _e_schaft(), "chrom")
    _e_erkannt(p, werkzeug)
    _e_regler(p, 0.05 + 0.9 * k)
    _text(p, 140, 144, bildtext("erfassung_offset.bild"))


def _erf_darstellung(p: QPainter, t: float) -> None:
    """Rundes Ende eines Werkzeugs: „Polygon“ legt einen Linienzug mit Ecken darauf, „Geometrie“ Geraden und
    Kreisbögen (Punkte nur an den Übergängen)."""
    _e_blatt(p, 30, 10, 220, 90)
    g = keyframes(t, [(0, 0), (.4, 0), (.5, 1), (.9, 1), (1, 0)])
    form = _rechteck(60, 28, 160, 52, 26)
    _form(p, form, "griff")
    # Polygon: gerade Stücke, Ecken auf der Kontur
    n = 5
    rechts = [(194 + 26 * math.sin(math.pi * i / n), 54 - 26 * math.cos(math.pi * i / n)) for i in range(n + 1)]
    links = [(86 - 26 * math.sin(math.pi * i / n), 54 + 26 * math.cos(math.pi * i / n)) for i in range(n + 1)]
    zug = rechts + links + [rechts[0]]
    _form(p, _linie(*zug), rand="kontur", breite=2, deckkraft=1 - g)
    for x, y in zug:
        _form(p, _kreis(x, y, 2.5), "akzent", deckkraft=1 - g)
    _form(p, form, rand="kontur", breite=2, deckkraft=g)
    for x, y in ((86, 28), (194, 28), (194, 80), (86, 80)):
        _form(p, _kreis(x, y, 2.5), "akzent", deckkraft=g)
    # Umschalter wie im Seitenfeld
    _form(p, _rechteck(40, 108, 200, 26, 6), "bin", "bin_rand", 1.0)
    _form(p, _rechteck(43 + 97 * g, 111, 97, 20, 5), "akzent", deckkraft=0.85)
    _text(p, 91, 125, bildtext("erfassung_darstellung.bild_polygon"), "weiss" if g < 0.5 else "text_hell")
    _text(p, 189, 125, bildtext("erfassung_darstellung.bild_geometrie"), "weiss" if g >= 0.5 else "text_hell")


F.update({
    "linie": DUNKEL["linie"],     # Linienebene im Bild: Lime mit dunklem Saum (FARBE_LINIE in gui.py, Block 144)
    "linie_saum": "#1b2600",
})


def _erf_linienebene(p: QPainter, t: float) -> None:
    """Linienebene (Block 146): Die Tasche liegt als glatte Hülle um das Werkzeug, die Linie zeichnet sich danach
    entlang der echten Werkzeugkante (Lime mit Saum, wie im Bild)."""
    _e_blatt(p)
    _e_werkzeug(p)
    huelle = _rechteck(48, 33, 174, 44, 16)
    _form(p, huelle, "kontur", deckkraft=0.25)
    _form(p, huelle, rand="kontur", breite=2)
    kante = _e_griff().united(_e_schaft()).simplified()
    strich = dw(t)
    _form(p, kante, rand="linie_saum", breite=4.5, strich=strich)
    _form(p, kante, rand="linie", breite=2.5, strich=strich)
    for x, farbe, text in ((78, "kontur", bildtext("erfassung_linienebene.bild_tasche")),
                           (172, "linie", bildtext("erfassung_linienebene.bild_linie"))):
        _form(p, _rechteck(x - 34, 119, 16, 4, 1.5), farbe)
        _text(p, x + 10, 125, text, "text_hell")
    _text(p, 140, 144, bildtext("erfassung_linienebene.bild"))


def _schublade_restmass(p: QPainter, t: float) -> None:
    """Restmaß im Schubladenplaner (Block 146): gewählter Einsatz mit Maßlinien zu Feldrand und Nachbar; die Lücke
    rechts leuchtet auf, dann erscheint dort ein neuer Einsatz im selben Maß (Kante an Kante, ohne Spiel)."""
    _form(p, _rechteck(20, 10, 240, 106, 4), "schnitt", "bin_rand", 1.0)
    _form(p, _rechteck(36, 32, 60, 66, 4), "bin", "akzent", 2.0)            # gewählt
    _form(p, _rechteck(196, 10, 64, 106, 4), "bin", "bin_rand", 1.5)        # Nachbar
    lueck = ease(min(1.0, max(0.0, (t - 0.25) / 0.2))) * (1.0 - ease(min(1.0, max(0.0, (t - 0.6) / 0.2))))
    _form(p, _rechteck(96, 10, 100, 106), "akzent", deckkraft=0.22 * lueck)
    neu = ease(min(1.0, max(0.0, (t - 0.6) / 0.2)))
    _form(p, _rechteck(96, 10, 100, 106, 4), "bin", "akzent", 1.5, deckkraft=neu)
    linie = 1.0 - neu
    for (x0, y0, x1, y1), text, tx_, ty in (((20, 65, 36, 65), "16", 28, 58), ((96, 65, 196, 65), "100", 146, 58),
                                             ((66, 98, 66, 116), "18", 78, 111)):
        pfad = _linie((x0, y0), (x1, y1))
        _form(p, pfad, rand="akzent", breite=1.5, deckkraft=linie)
        _text(p, tx_, ty, text, "akzent", deckkraft=linie)
    _text(p, 140, 138, bildtext("schublade_restmass.bild"))


F.update({
    "nord": "#e5484d",            # Nordpol der Magnete (rot), Block 146
    "sued": "#3b82f6",            # Südpol (blau)
})


def _magnet_np(p: QPainter, x: float, y: float, b: float = 34, h: float = 24, deckkraft: float = 1.0) -> None:
    """Scheibenmagnet im Schnitt: oben Nordpol (rot, „N“), unten Südpol (blau, „S“)."""
    _form(p, _rechteck(x, y, b, h / 2), "nord", deckkraft=deckkraft)
    _form(p, _rechteck(x, y + h / 2, b, h / 2), "sued", deckkraft=deckkraft)
    _text(p, x + b / 2, y + h / 2 - 2, "N", "weiss", deckkraft)
    _text(p, x + b / 2, y + h - 2, "S", "weiss", deckkraft)


def _magnete_eingedrueckt(p: QPainter, t: float) -> None:
    """Block 146 (S30a): Schnitt durch den Boden mit zwei Hohlräumen. Der Drucker baut Boden und Wände der
    Hohlräume, hält an, die Magnete senken sich hinein (alle mit dem Nordpol oben), dann schließt die Decke."""
    x0, x1, unten = 20.0, 196.0, 120.0
    boden, hohl, decke = 112.0, 82.0, 74.0              # Oberkanten: Boden 0,6 · Hohlraum · Decke 0,6
    oben = keyframes(t, [(0, boden), (.3, hohl), (.66, hohl), (.86, 52), (1, 52)])
    _form(p, _rechteck(x0, oben, x1 - x0, unten - oben), "schnitt")
    lagen = (48.0, 140.0)
    if oben < boden:
        for x in lagen:
            _form(p, _rechteck(x, max(oben, hohl), 40, boden - max(oben, hohl)), "grund")
    deckkraft = keyframes(t, [(0, 0), (.3, 0), (.34, 1), (.95, 1), (1, 0)])
    versatz = keyframes(t, [(0, -60), (.34, -60), (.56, 0), (1, 0)])
    for x in lagen:
        _magnet_np(p, x + 3, boden - 26 + versatz, deckkraft=deckkraft)
    pause = keyframes(t, [(0, 0), (.3, 0), (.34, 1), (.62, 1), (.66, 0), (1, 0)])
    _form(p, _linie((x0 - 6, hohl), (x1 + 6, hohl)), rand="akzent", breite=1.5, deckkraft=pause)
    _text(p, (x0 + x1) / 2, 30, bildtext("magnete_eingedrueckt.bild_pause"), "akzent", pause)
    _text(p, 238, decke + 6, bildtext("magnete_eingedrueckt.bild_decke"), "text_hell")
    _text(p, 238, 97, bildtext("magnete_eingedrueckt.bild_magnet"), "text_hell")
    _text(p, 238, unten - 1, bildtext("magnete_eingedrueckt.bild_boden"), "text_hell")
    _text(p, 140, 144, bildtext("magnete_eingedrueckt.bild"))


@dataclass(frozen=True)
class Karte:
    """Eine Hilfe-Karte: Schlüssel und Grafik (`zeichnen(p, phase)` auf 280 × 150). Titel und Satz kommen beim Abruf
    aus der Texttabelle (`sprachen/<code>/hilfekarten.toml`, Block 123), nie beim Import."""
    schluessel: str
    zeichnen: Callable[[QPainter, float], None]

    @property
    def titel(self) -> str:
        return sprache.tx(f"hilfekarten.{self.schluessel}.titel")

    @property
    def satz(self) -> str:
        return sprache.tx(f"hilfekarten.{self.schluessel}.satz")


# Pflicht nach UI9 zuerst (Texte aus dem Entwurf, ans Verhalten angepasst, Abweichungen in AUFGABEN.md, Block 117),
# danach die Karten, die der Entwurf nicht kennt. Die Reihenfolge ist die der Prüfbilder.
KARTEN: dict[str, Karte] = {s: Karte(s, z) for s, z in (
    ("magnete", _magnete), ("schrauben", _schrauben), ("lochmuster", _lochmuster), ("ueberstand", _ueberstand),
    ("zweifarbig", _zweifarbig), ("lippe", _lippe), ("boden", _boden), ("offset", _offset), ("fase", _fase),
    ("steg", _steg), ("griffmulde", _griffmulde), ("schnitt", _schnitt), ("kreis", _kreisform),
    ("rechteck", _rechteckform), ("langloch", _langloch), ("sechskant", _sechskant),
    ("anordnen", _anordnen), ("text", _textform), ("code", _codeform), ("faecher", _faecher), ("lage", _lage),
    ("drehung", _drehung), ("spiegeln", _spiegeln), ("einsatz_standard", _einsatz_standard),
    ("rast_raster", _rast_raster), ("rast_fluchten", _rast_fluchten), ("rast_mitte", _rast_mitte),
    ("rast_abstaende", _rast_abstaende), ("spiel", _spiel), ("zapfen", _zapfen), ("label_separat", _label_separat),
    ("form_hoehe", _form_hoehe),
    ("scoop", _scoop),
    ("trennwand", _trennwand), ("wandradius", _wandradius),
    ("farben", _farben),            # Block 140: Gruppe „Farben“
    ("querschnitt", _querschnitt),  # Block 146: Querschnitt in der 3D-Vorschau
    ("einsatzbibliothek", _einsatzbibliothek),     # Block 146: Werkzeuge | Einsätze links im Einsatz
    ("magnete_eingedrueckt", _magnete_eingedrueckt),   # Block 146: Zeilen „Einbau“ und „Boden darunter“
    ("eigener_massstab", _eigener_massstab),
    # Erfassung (Block 135): Werkzeugleiste, Pinselgröße, Schritte Maßstab, Erkennung und Kontur
    ("erfassung_zeiger", _erf_zeiger), ("erfassung_pinsel", _erf_pinsel), ("erfassung_messen", _erf_messen),
    ("erfassung_feinschliff", _erf_feinschliff), ("erfassung_pinselgroesse", _erf_pinselgroesse),
    ("erfassung_bezug", _erf_bezug), ("erfassung_sollmass", _erf_sollmass), ("erfassung_kontrolle", _erf_kontrolle),
    ("erfassung_empfindlichkeit", _erf_empfindlichkeit), ("erfassung_luecken", _erf_luecken),
    ("erfassung_helligkeit", _erf_helligkeit), ("erfassung_innen", _erf_innen),
    ("erfassung_uebertragen", _erf_uebertragen), ("erfassung_umriss", _erf_umriss),
    ("erfassung_toleranz", _erf_toleranz), ("erfassung_offset", _erf_offset),
    ("erfassung_darstellung", _erf_darstellung),
    ("erfassung_symmetrie", _erf_symmetrie),       # Block 142: Werkzeug „Symmetrie“
    ("erfassung_linienebene", _erf_linienebene),   # Block 146: Zeile „+ Linienebene anlegen“ (gemalter Bereich)
    ("schublade_restmass", _schublade_restmass),   # Block 146 Spur D: Zeile „Restmaß“ im Inspektor des Planers
)}


class KartenFenster(QFrame):
    """Die sichtbare Karte: Grafik 280 × 150 auf dunklem Grund, darunter Titel (14 px, fett) und Satz (13 px)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        # Tool statt ToolTip: bleibt über dem eigenen Fenster, nicht über fremden (ToolTip liegt systemweit oben)
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
                         | Qt.NoDropShadowWindowHint)
        self.setObjectName("hilfekarte")
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)     # sonst bleiben die Ecken des Fensters eckig
        self.setFixedWidth(KARTE_BREITE)
        # Grund und Rand malt paintEvent (Stylesheet-Grund malt bei durchsichtigem Fenster nicht verlässlich)
        self.farben_neu()
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(1, 1, 1, 1)
        spalte.setSpacing(0)
        self.grafik = _GrafikFlaeche(self)
        spalte.addWidget(self.grafik)
        text = QWidget()
        innen = QVBoxLayout(text)
        innen.setContentsMargins(14, 12, 14, 14)
        innen.setSpacing(4)
        self.label_titel = QLabel()
        self.label_titel.setObjectName("kartentitel")
        self.label_satz = QLabel()
        self.label_satz.setObjectName("kartensatz")
        self.label_satz.setWordWrap(True)
        # Hinweis auf die Bedienhilfe (Block 133): F1 springt zum Abschnitt dieser Karte
        self.label_f1 = QLabel(sprache.tx("hilfe.karte.f1"))
        self.label_f1.setObjectName("kartenf1")
        innen.addWidget(self.label_titel)
        innen.addWidget(self.label_satz)
        innen.addSpacing(4)
        innen.addWidget(self.label_f1)
        spalte.addWidget(text)
        self.karte: Karte | None = None
        self.phase = 0.0
        self.schluessel = ""

    def farben_neu(self) -> None:
        """Schrift in den Farben des Farbmodus (beim Aufbau und nach einem Wechsel, Block 120)."""
        self.setStyleSheet(
            "QLabel { background: transparent; border: none; }"
            f"QLabel#kartentitel {{ color: {FARBEN['text']}; font-size: {SCHRIFT['normal']}px; font-weight: 600; }}"
            f"QLabel#kartensatz {{ color: {FARBEN['text_hell']}; font-size: {SCHRIFT['klein']}px; }}"
            f"QLabel#kartenf1 {{ color: {FARBEN['text_gedaempft']}; font-size: {SCHRIFT['klein']}px; }}")

    def paintEvent(self, _ereignis) -> None:  # noqa: N802
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setPen(QPen(QColor(FARBEN["rahmen_hell"]), 1))
            p.setBrush(QColor(FARBEN["karte"]))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        finally:
            p.end()

    def zeigen_fuer(self, schluessel: str) -> None:
        self.schluessel = schluessel
        self.karte = KARTEN[schluessel]
        self.label_titel.setText(self.karte.titel)
        self.label_satz.setText(self.karte.satz)
        # feste Breite mit umbrechendem Satz: Höhe aus heightForWidth des Satzes, sizeHint() rechnet ohne Umbruch
        # (das innere Textfeld reicht heightForWidth nicht weiter, deshalb von Hand: Rand, Grafik, Polster, Texte)
        satz_breite = KARTE_BREITE - 2 - 28
        self.label_titel.ensurePolished()                     # Schrift aus dem Stylesheet, sonst zu klein gerechnet
        self.label_satz.ensurePolished()
        self.label_f1.ensurePolished()
        self.setFixedHeight(2 + GRAFIK_HOEHE + 12 + self.label_titel.sizeHint().height() + 4
                            + self.label_satz.heightForWidth(satz_breite) + 4 + 4
                            + self.label_f1.sizeHint().height() + 14)


class _GrafikFlaeche(QWidget):
    """Grafikfläche der Karte (280 × 150 auf dunklem Grund), malt die Karte des Fensters bei seiner Phase."""

    def __init__(self, fenster: KartenFenster) -> None:
        super().__init__(fenster)
        self.fenster = fenster
        self.setFixedHeight(GRAFIK_HOEHE)

    def paintEvent(self, _ereignis) -> None:  # noqa: N802
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            grafik_malen(p, QRect(0, 0, self.width(), self.height()), self.fenster.karte, self.fenster.phase)
        finally:
            p.end()


def grafik_malen(p: QPainter, rahmen: QRect, karte: Karte | None, phase: float) -> None:
    """Grund der Grafik (oben gerundet wie die Karte) und die Zeichnung, waagrecht mittig mit 280 × 150."""
    grund = QPainterPath()
    r = QRectF(rahmen)
    grund.addRoundedRect(r.adjusted(0, 0, 0, 14), 13, 13)
    clip = QPainterPath()
    clip.addRect(r)
    p.setPen(Qt.NoPen)
    p.setBrush(_farbe("grund"))
    p.drawPath(grund.intersected(clip))
    if karte is None:
        return
    p.save()
    p.translate(rahmen.x() + (rahmen.width() - GRAFIK_BREITE) / 2, rahmen.y() + (rahmen.height() - GRAFIK_HOEHE) / 2)
    p.setClipRect(QRectF(0, 0, GRAFIK_BREITE, GRAFIK_HOEHE))
    karte.zeichnen(p, phase % 1.0)
    p.restore()


class HilfeKarte(QObject):
    """Ereignisfilter für die Zeilen einer Seite (siehe Modul-Docstring)."""

    def __init__(self, parent: QWidget, ruhe_ms: int = RUHE_MS) -> None:
        super().__init__(parent)
        self.seite = parent
        self.ruhe_ms = ruhe_ms
        self.zeilen: dict[str, tuple[list[QWidget], str]] = {}
        self._teile: dict[str, list[list[QWidget]]] = {}
        self._teil_seiten: dict[str, list[str]] = {}        # Seite je Anmeldung (Knopf im Inspektor, Werkzeug rechts)
        self._widgets: dict[int, str] = {}
        # gemalte Bereiche (Block 146): Schlüssel, Widget, Rechteck am Punkt (global) oder None, Seite
        self.bereiche: list[tuple[str, QWidget, Callable[[QPoint], QRect | None], str]] = []
        self.maus: Callable[[], QPoint] = QCursor.pos        # für Tests ersetzbar
        self.uhr: Callable[[], float] = time.monotonic
        self.fenster = KartenFenster(parent)
        self.fenster.hide()
        self.aktiv: str | None = None          # Zeile unter der Maus
        self._ruhe_seit = 0.0
        self._ruhe_punkt: QPoint | None = None
        self._bedient: set[str] = set()        # Zeile unter der Maus beim Tippen, Klicken oder Rad
        self._start = 0.0
        self.takt = QTimer(self)
        self.takt.setInterval(TAKT_MS)
        self.takt.timeout.connect(self.pruefen)
        parent.installEventFilter(self)        # Seite versteckt (Dialog nach exec zu): Karte sofort weg (Block 129)
        _INSTANZEN.add(self)                   # für F1 (Block 133)

    # Anmelden

    def anmelden(self, schluessel: str, *widgets: QWidget, seite: str = "links") -> None:
        """Zeile `schluessel` (aus KARTEN) mit ihren Widgets anmelden; `seite`: Karte links (Inspektor) oder rechts
        (Zeichenleiste) der Zeile."""
        if schluessel not in KARTEN:
            raise KeyError(schluessel)
        liste = [w for w in widgets if w is not None]
        alt = self.zeilen.get(schluessel, ([], seite))[0]
        self.zeilen[schluessel] = (alt + liste, seite)
        # jede Anmeldung ist ein eigenes Rechteck: Ein zweites Anmelden derselben Karte (Drehfeld und die Knöpfe
        # ↺/↻) überdeckt so nicht, was dazwischen liegt (Spiegeln)
        self._teile.setdefault(schluessel, []).append(liste)
        self._teil_seiten.setdefault(schluessel, []).append(seite)
        for w in liste:
            self._widgets[id(w)] = schluessel
            w.installEventFilter(self)
            for kind in w.findChildren(QWidget):              # Drehfelder: das Eingabefeld darin bekommt die Maus
                kind.installEventFilter(self)
                self._widgets[id(kind)] = schluessel

    def anmelden_bereich(self, schluessel: str, widget: QWidget, rechteck: Callable[[QPoint], QRect | None],
                         seite: str = "links") -> None:
        """Gemalten Teil eines Widgets anmelden (Block 146), etwa eine Zeile, die ein Delegate in eine Listenkarte
        zeichnet. `rechteck(punkt)` liefert zum globalen Punkt das globale Rechteck des Bereichs, in dem er liegt,
        sonst None. Anders als bei `anmelden` gehört nicht das ganze Widget zur Zeile: Den Tooltip schluckt der Filter
        nur im Bereich, sonst zeigt das Widget seine eigenen."""
        if schluessel not in KARTEN:
            raise KeyError(schluessel)
        self.bereiche.append((schluessel, widget, rechteck, seite))
        widget.installEventFilter(self)

    def _bereich_unter(self, punkt: QPoint, widget: QWidget | None = None) -> tuple[str, QRect, str] | None:
        """Schlüssel, Rechteck und Seite des angemeldeten Bereichs am globalen Punkt (nur auf `widget`, wenn
        angegeben), sonst None."""
        for schluessel, w, rechteck, seite in self.bereiche:
            if (widget is not None and w is not widget) or not shiboken6.isValid(w) or not w.isVisible():
                continue
            r = rechteck(punkt)
            if r is not None and r.contains(punkt):
                return schluessel, r, seite
        return None

    def _ueber_bereich_widget(self, punkt: QPoint) -> bool:
        """Liegt der Punkt auf einem Widget mit angemeldeten Bereichen? Dort läuft der Takt weiter, auch wenn kein
        Bereich unter der Maus ist: Innerhalb des Widgets kommt beim Wechsel auf einen Bereich kein Enter."""
        for _s, w, _r, _seite in self.bereiche:
            if shiboken6.isValid(w) and w.isVisible() and QRect(w.mapToGlobal(QPoint(0, 0)), w.size()).contains(punkt):
                return True
        return False

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        art = ereignis.type()
        if objekt is self.seite and art == QEvent.Hide:
            self.takt.stop()
            self.schliessen()
            return False
        if any(objekt is w for _s, w, _r, _seite in self.bereiche) and id(objekt) not in self._widgets:
            return self._bereich_ereignis(objekt, ereignis)
        if art == QEvent.Enter and id(objekt) in self._widgets:
            if not self.takt.isActive():
                self.takt.start()
            self.pruefen()
        elif art == QEvent.Leave and id(objekt) in self._widgets:
            self.pruefen()                                     # sofort schließen, wenn die Zeile verlassen ist
        elif art in (QEvent.MouseButtonPress, QEvent.Wheel, QEvent.KeyPress) and id(objekt) in self._widgets:
            # Bedienen beendet die Ruhe. Die Zeile unter der Maus bekommt keine Karte mehr, bis die Maus sie
            # verlässt: Wer tippt oder am Rad dreht, braucht keine Erklärung, auch nicht in jeder Pause. Am Fokus
            # hängt die Sperre nicht, der bleibt nach dem Tippen im Feld und sperrte die Karte auch später beim
            # bloßen Überfahren (Block 126). Liegt die Maus über keiner Zeile, sperrt das Tippen nichts.
            self.schliessen()
            self._ruhe_seit = self.uhr()
            unter = self.zeile_unter(self.maus())
            if unter is not None:
                self._bedient.add(unter)
        elif art == QEvent.ToolTip and id(objekt) in self._widgets and objekt.isEnabled():
            return True                                        # Karte statt Tooltip (Block 126); gesperrt: Grund
        return False

    def _bereich_ereignis(self, objekt: QWidget, ereignis) -> bool:
        """Ereignisse eines Widgets mit gemalten Bereichen: Takt bei Enter und Mausbewegung starten, Bedienen sperrt
        den Bereich unter der Maus, Tooltip nur im Bereich schlucken."""
        art = ereignis.type()
        if art in (QEvent.Enter, QEvent.MouseMove, QEvent.HoverMove, QEvent.HoverEnter):
            if not self.takt.isActive():
                self.takt.start()
                self.pruefen()
        elif art in (QEvent.Leave, QEvent.HoverLeave):
            self.pruefen()
        elif art in (QEvent.MouseButtonPress, QEvent.Wheel, QEvent.KeyPress):
            unter = self._bereich_unter(self.maus(), objekt)
            if unter is not None:
                self.schliessen()
                self._ruhe_seit = self.uhr()
                self._bedient.add(unter[0])
        elif art == QEvent.ToolTip and objekt.isEnabled():
            return self._bereich_unter(objekt.mapToGlobal(ereignis.pos()), objekt) is not None
        return False

    # Zustand

    def zeile_rechteck(self, schluessel: str) -> QRect | None:
        """Umschließendes Rechteck der sichtbaren Teile einer Zeile in globalen Koordinaten. Gezählt wird nur, was
        wirklich zu sehen ist (`visibleRegion`): Eine aus dem Inspektor gescrollte Zeile hat kein Rechteck."""
        return self._rechteck(self.zeilen.get(schluessel, ([], ""))[0])

    def _rechteck(self, widgets: list[QWidget]) -> QRect | None:
        rechteck = QRect()
        for w in widgets:
            if not shiboken6.isValid(w) or not w.isVisible():
                continue
            sichtbar = w.visibleRegion().boundingRect()
            if sichtbar.isEmpty():
                continue
            rechteck = rechteck.united(QRect(w.mapToGlobal(sichtbar.topLeft()), sichtbar.size()))
        return rechteck if rechteck.isValid() else None

    def _frei(self, punkt: QPoint) -> bool:
        """Liegt am Punkt die Seite selbst (kein Dialog, keine aufgeklappte Liste darüber) und kein gesperrtes
        Widget? Ein gesperrtes Feld behält so seinen Tooltip (Sperre bei Fächern, `_faecher_sperren`)."""
        w = QApplication.widgetAt(punkt)
        if w is None or w.window() is self.fenster:          # offscreen kennt widgetAt keine Fenster
            fenster = self.seite.window()
            w = fenster.childAt(fenster.mapFromGlobal(punkt))
            if w is None:
                return True
        return w.window() is self.seite.window() and w.isEnabled()

    def zeile_unter(self, punkt: QPoint) -> str | None:
        for schluessel, teile in self._teile.items():
            for teil in teile:
                r = self._rechteck(teil)
                if r is not None and r.contains(punkt):
                    return schluessel if self._frei(punkt) else None
        unter = self._bereich_unter(punkt)
        if unter is not None:
            return unter[0] if self._frei(punkt) else None
        return None

    def _bereit(self) -> bool:
        """Karten nur, solange das Fenster der Seite aktiv ist und kein modaler Dialog oder keine Popup-Liste offen
        ist (Fensterwechsel, Dialog darüber: schließen). Ist die Seite selbst ein modaler Dialog (Standard-Bin, „Als
        Standard setzen“, mit exec), zählt nur ein anderer modaler Dialog darüber (Block 129)."""
        if not self.seite.isVisible():
            return False
        modal = QApplication.activeModalWidget()
        if (modal is not None and modal is not self.seite.window()) or QApplication.activePopupWidget() is not None:
            return False
        aktiv = QApplication.activeWindow()
        return aktiv is not None and (aktiv is self.seite.window() or aktiv is self.fenster)

    def pruefen(self) -> None:
        """Takt: Zeile unter der Maus bestimmen, Ruhezeit zählen, Karte zeigen, verschieben oder schließen."""
        jetzt = self.uhr()
        punkt = self.maus()
        zeile = self.zeile_unter(punkt) if self._bereit() else None
        if zeile not in self._bedient:
            self._bedient.clear()                              # bediente Zeile verlassen: Karten wieder frei
        if zeile is None:
            self.schliessen()
            self.aktiv = None
            if not (self.bereiche and self._bereit() and self._ueber_bereich_widget(punkt)):
                self.takt.stop()
            return
        if zeile in self._bedient:
            self.schliessen()
            self.aktiv = zeile
            return
        if zeile != self.aktiv:
            self.schliessen()
            self.aktiv = zeile
            self._ruhe_seit, self._ruhe_punkt = jetzt, punkt
        elif self._ruhe_punkt is not None and (punkt - self._ruhe_punkt).manhattanLength() > WACKELN_PX:
            if not self.fenster.isVisible():                   # vor dem Erscheinen: Ruhe beginnt neu
                self._ruhe_seit = jetzt
            self._ruhe_punkt = punkt
        if not self.fenster.isVisible() and (jetzt - self._ruhe_seit) * 1000 >= self.ruhe_ms:
            self.zeigen(zeile)
        if self.fenster.isVisible():
            self.fenster.phase = ((jetzt - self._start) * 1000 / SCHLEIFE_MS) % 1.0
            self.fenster.grafik.update()

    def _teil_unter(self, schluessel: str) -> tuple[QRect, str] | None:
        """Rechteck und Seite der Anmeldung unter der Maus: Liegen die Teile einer Karte weit auseinander (Werkzeug
        in der Zeichenleiste, Knopf im Inspektor), steht die Karte an dem Teil, über dem die Maus ist."""
        punkt = self.maus()
        for teil, seite in zip(self._teile.get(schluessel, []), self._teil_seiten.get(schluessel, [])):
            r = self._rechteck(teil)
            if r is not None and r.contains(punkt):
                return r, seite
        bereich = self._bereich_unter(punkt)
        if bereich is not None and bereich[0] == schluessel:
            return bereich[1], bereich[2]
        return None

    def zeigen(self, schluessel: str) -> None:
        unter = self._teil_unter(schluessel)
        if unter is None and schluessel not in self.zeilen:
            return                                             # nur als Bereich angemeldet, die Maus ist weg
        r, seite = unter if unter is not None else (self.zeile_rechteck(schluessel), self.zeilen[schluessel][1])
        if r is None:
            return
        QToolTip.hideText()
        self.fenster.zeigen_fuer(schluessel)
        self._start = self.uhr()
        self.fenster.phase = 0.0
        groesse = QSize(KARTE_BREITE, self.fenster.height())
        bildschirm = (QApplication.screenAt(r.center()) or QApplication.primaryScreen()).availableGeometry()
        if seite == "rechts":
            x = r.right() + ABSTAND_PX
            y = r.top() - 40
        else:
            links = r.left()
            fenster = self.seite.window()
            if isinstance(fenster, QDialog):      # im Dialog links neben dem Fenster, nicht über den Kästchen
                links = min(links, fenster.frameGeometry().left())
            x = links - groesse.width() - ABSTAND_PX - 2
            y = r.top() - 60
        x = max(bildschirm.left(), min(x, bildschirm.right() - groesse.width()))
        y = max(bildschirm.top(), min(y, bildschirm.bottom() - groesse.height()))
        self.fenster.move(x, y)
        self.fenster.show()
        self.fenster.raise_()

    def schliessen(self) -> None:
        if self.fenster.isVisible():
            self.fenster.hide()

    @property
    def sichtbar(self) -> str | None:
        return self.fenster.schluessel if self.fenster.isVisible() else None


_INSTANZEN: weakref.WeakSet = weakref.WeakSet()


def karte_fuer_f1() -> str | None:
    """Schlüssel für F1 (Block 133): eine offene Karte, sonst die Zeile mit Karte unter der Maus (nur auf einer
    sichtbaren Seite, die frei liegt, also nicht unter einem Dialog). None, wenn es keine gibt."""
    lebend = [h for h in list(_INSTANZEN)
              if shiboken6.isValid(h) and shiboken6.isValid(h.seite) and shiboken6.isValid(h.fenster)]
    for h in lebend:
        if h.sichtbar:
            return h.sichtbar
    for h in lebend:
        if h.seite.isVisible():
            schluessel = h.zeile_unter(h.maus())
            if schluessel:
                return schluessel
    return None


def alle_karten_bild(phase: float = 0.6, spalten: int = 4):
    """Prüfbild: alle Karten als Raster (Standbild bei `phase`), als QImage. Im Programm erbt die Karte das
    Stylesheet des Hauptfensters (Schrift von Titel und Satz); hier hat sie kein Elternfenster und bekommt es selbst."""
    from PySide6.QtGui import QImage

    from . import stil
    stil.schriften_laden()
    fenster = KartenFenster()
    fenster.setStyleSheet(stil.stylesheet())
    karten = list(KARTEN)
    hoehen = []
    for s in karten:
        fenster.zeigen_fuer(s)
        hoehen.append(fenster.height())
    zelle_h = max(hoehen) + 16
    zeilen = math.ceil(len(karten) / spalten)
    bild = QImage((KARTE_BREITE + 16) * spalten + 16, zelle_h * zeilen + 16, QImage.Format_ARGB32)
    bild.fill(QColor(FARBEN["hintergrund"]))
    p = QPainter(bild)
    for i, s in enumerate(karten):
        fenster.zeigen_fuer(s)
        fenster.phase = phase
        fenster.resize(KARTE_BREITE, fenster.height())
        fenster.layout().activate()
        fenster.render(p, QPoint(16 + (i % spalten) * (KARTE_BREITE + 16), 16 + (i // spalten) * zelle_h))
    p.end()
    fenster.deleteLater()
    return bild
