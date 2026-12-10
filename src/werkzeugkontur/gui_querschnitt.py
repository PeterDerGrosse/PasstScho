# SPDX-License-Identifier: GPL-3.0-or-later
"""2D-Fenster „Querschnitt“ der 3D-Vorschau (Block 146, Spur C, Entwurf docs/ui-entwurf/block146 Abschnitt 5).

Ein kleines Fenster, das über der Seite schwebt (Kind des Hauptfensters, kein eigenes Fenster des Systems): Kopf mit
Griff, Titel „Querschnitt X = 64,7 mm“, Maßstab in px/mm und ✕, darunter der Schnitt maßstäblich mit mm-Raster
(1 mm fein, 10 mm kräftig), unten die Bedienung. Am Kopf ziehen verschiebt es, die Ecke unten rechts ändert die Größe;
Lage und Größe gelten bis zum Programmende (`_GEMERKT`). Mausrad zoomt um die Maus, rechts ziehen verschiebt den
Ausschnitt, Doppelklick passt ein. Unter der Maus steht die Stärke von Wand, Boden oder Decke (`querschnitt.messen`),
rot unter ihrer Grenze. ✕ schaltet den ganzen Querschnitt aus (`geschlossen`).

Koordinaten im Bild: u waagrecht ab dem linken bzw. vorderen Rand des Netzes, v = z ab der Unterseite.
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from . import querschnitt as qs
from .sprache import tx, zahl
from .stil import farbe

START_GROESSE = QSize(392, 290)     # Entwurf: 392 breit, Bild 230 hoch plus Kopf und Fuß
RAND_PX = 18                        # Luft um den Schnitt beim Einpassen
ZOOM_MIN, ZOOM_MAX = 0.5, 80.0      # px/mm
ZWEITFARBE = "#e8892b"              # wie gui_vorschau3d.ZWEITFARBE
LINIE_SCHILD_MIN_PX = 20            # Werkzeughöhe: Schild erst ab so viel sichtbarer Linie

_GEMERKT: dict = {"lage": None, "groesse": None}     # bis zum Programmende (Entwurf, Frage 3)


def _kasten(fm, text: str) -> QRectF:
    return QRectF(0, 0, fm.horizontalAdvance(text) + 10, fm.height() + 2)


def schild_ausweichen(kasten: QRectF, belegt: list[QRectF], grenze: QRectF | None = None) -> QRectF:
    """Platz für ein Schild: ganz in die `grenze` geholt, dann je um die eigene Höhe nach oben verschoben, bis es kein
    Schild aus `belegt` überdeckt; oben kein Platz mehr, dann nach unten (nie aus der Grenze hinaus). Findet sich
    nichts, bleibt es an der eingeholten Stelle. Der Platz kommt in `belegt`."""
    start = QRectF(kasten)
    if grenze is not None:
        start.moveLeft(min(max(start.left(), grenze.left()), grenze.right() - start.width()))
        start.moveTop(min(max(start.top(), grenze.top()), grenze.bottom() - start.height()))

    def drin(k: QRectF) -> bool:
        return grenze is None or (k.top() >= grenze.top() - 1e-6 and k.bottom() <= grenze.bottom() + 1e-6)

    for richtung in (-1, 1):
        k = QRectF(start)
        for _ in range(12):
            if not drin(k):
                break
            if not any(k.intersects(b) for b in belegt):
                belegt.append(k)
                return k
            k.translate(0, richtung * (k.height() + 2))
    belegt.append(start)
    return start


class QuerschnittBild(QWidget):
    """Der Schnitt maßstäblich mit Raster und Messung unter der Maus."""

    massstab_geaendert = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(200, 120)
        self.setAccessibleName(tx("vorschau3d.querschnitt.bild_zugang"))
        self.querschnitt: qs.Querschnitt | None = None
        self.null_u = 0.0                   # u des linken bzw. vorderen Rands (Nullpunkt der Achse)
        self.null_v = 0.0                   # z der Unterseite
        self.steg_mm = 2.0                  # Grenze der Wand (Mindeststeg des Einsatzes)
        self.meldung = ""                   # statt des Schnitts: rechnet, Fehler, leer
        self.px_mm = 6.0
        self.mitte = QPointF(0.0, 0.0)      # Bildmitte in (u, v) ab Nullpunkt
        self._eingepasst = False
        self.maus: QPointF | None = None
        self._zieh: QPointF | None = None
        self.marken: list[qs.WerkzeugMarke] = []     # Werkzeughöhe je geschnittener Tasche (`querschnitt.werkzeug_marken`)
        self.schilder: list[tuple[str, QRectF]] = []  # zuletzt gezeichnete Beschriftungen der Marken (für Tests)

    # Daten

    def setzen(self, q: qs.Querschnitt | None, null_u: float, null_v: float, neu_einpassen: bool = False,
               marken: list[qs.WerkzeugMarke] | None = None) -> None:
        self.querschnitt, self.null_u, self.null_v = q, float(null_u), float(null_v)
        self.marken = list(marken or [])
        if neu_einpassen or not self._eingepasst:
            self.einpassen()
        self.update()

    def einpassen(self) -> None:
        q = self.querschnitt
        rahmen = None if q is None else q.rahmen()
        if rahmen is None:
            return
        u0, v0, u1, v1 = rahmen
        b, h = max(self.width() - 2 * RAND_PX, 40), max(self.height() - 2 * RAND_PX - 14, 40)
        if self.marken:                             # ragt ein Werkzeug heraus, gehört es mit ins Bild, samt Schild
            v1 = max([v1] + [m.werkzeug_z for m in self.marken])
            h = max(h - 22, 40)
        self.px_mm = min(max(min(b / max(u1 - u0, 1e-3), h / max(v1 - v0, 1e-3)), ZOOM_MIN), ZOOM_MAX)
        oben_frei = 11 / self.px_mm if self.marken else 0.0     # Platz für das Schild über der Linie
        self.mitte = QPointF((u0 + u1) / 2 - self.null_u, (v0 + v1) / 2 - self.null_v + oben_frei)
        self._eingepasst = True
        self.massstab_geaendert.emit(self.px_mm)
        self.update()

    # Abbildung

    def nach_bild(self, u: float, v: float) -> QPointF:
        """(u, v) ab Nullpunkt in Pixel."""
        return QPointF(self.width() / 2 + (u - self.mitte.x()) * self.px_mm,
                       self.height() / 2 - (v - self.mitte.y()) * self.px_mm)

    def nach_mm(self, x: float, y: float) -> tuple[float, float]:
        return (self.mitte.x() + (x - self.width() / 2) / self.px_mm,
                self.mitte.y() - (y - self.height() / 2) / self.px_mm)

    def messung(self) -> qs.Messung | None:
        """Messung an der Maus in Koordinaten des Schnitts (nicht ab Nullpunkt)."""
        if self.maus is None or self.querschnitt is None:
            return None
        u, v = self.nach_mm(self.maus.x(), self.maus.y())
        return qs.messen(self.querschnitt, u + self.null_u, v + self.null_v)

    # Maus

    def wheelEvent(self, event) -> None:  # noqa: N802
        stufen = event.angleDelta().y() / 120
        if not stufen:
            return
        x, y = event.position().x(), event.position().y()
        vorher = self.nach_mm(x, y)
        self.px_mm = min(max(self.px_mm * 1.2 ** stufen, ZOOM_MIN), ZOOM_MAX)
        nachher = self.nach_mm(x, y)               # Punkt unter der Maus bleibt stehen
        self.mitte += QPointF(vorher[0] - nachher[0], vorher[1] - nachher[1])
        self.massstab_geaendert.emit(self.px_mm)
        self.update()
        event.accept()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() in (Qt.RightButton, Qt.MiddleButton):
            self._zieh = event.position()
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        self.maus = event.position()
        if self._zieh is not None:
            d = event.position() - self._zieh
            self._zieh = event.position()
            self.mitte -= QPointF(d.x() / self.px_mm, -d.y() / self.px_mm)
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._zieh = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.einpassen()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.maus = None
        self.update()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        event.accept()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if not self._eingepasst:
            self.einpassen()

    # Zeichnen

    def _pfad(self, ringe) -> QPainterPath:
        pfad = QPainterPath()
        pfad.setFillRule(Qt.OddEvenFill)
        for r in ringe:
            punkte = [self.nach_bild(float(u) - self.null_u, float(v) - self.null_v) for u, v in r]
            pfad.moveTo(punkte[0])
            for pt in punkte[1:]:
                pfad.lineTo(pt)
            pfad.closeSubpath()
        return pfad

    def _raster(self, p: QPainter) -> None:
        u0, v1 = self.nach_mm(0, 0)
        u1, v0 = self.nach_mm(self.width(), self.height())
        for schritt, name, breite in ((1.0, "rahmen", 0.6), (10.0, "rahmen_feld", 1.0)):
            if schritt * self.px_mm < 4:            # zu dicht: weglassen
                continue
            p.setPen(QPen(farbe(name), breite))
            for k in range(math.floor(u0 / schritt), math.ceil(u1 / schritt) + 1):
                if schritt == 1.0 and k % 10 == 0 and 10 * self.px_mm >= 4:
                    continue
                x = self.nach_bild(k * schritt, 0).x()
                p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
            for k in range(math.floor(v0 / schritt), math.ceil(v1 / schritt) + 1):
                if schritt == 1.0 and k % 10 == 0 and 10 * self.px_mm >= 4:
                    continue
                y = self.nach_bild(0, k * schritt).y()
                p.drawLine(QPointF(0, y), QPointF(self.width(), y))

    def _skala(self, p: QPainter) -> None:
        """Zahlen an der Unterkante alle 10 mm (bei kleinem Maßstab alle 50 mm)."""
        schritt = 10.0 if 10 * self.px_mm >= 28 else 50.0
        u0, _ = self.nach_mm(0, 0)
        u1, _ = self.nach_mm(self.width(), 0)
        schrift = QFont(self.font())
        schrift.setPixelSize(10)
        p.setFont(schrift)
        p.setPen(farbe("text_gedaempft"))
        letzte = None
        for k in range(math.ceil(u0 / schritt), math.floor(u1 / schritt) + 1):
            x = self.nach_bild(k * schritt, 0).x() + 2
            letzte = (x, k)
            p.drawText(QPointF(x, self.height() - 6), zahl(k * schritt, 0))
        if letzte is not None:
            breite = p.fontMetrics().horizontalAdvance(zahl(letzte[1] * schritt, 0) + " ")
            p.drawText(QPointF(letzte[0] + breite, self.height() - 6), "mm")

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), farbe("bildflaeche"))
        self._raster(p)
        q = self.querschnitt
        meldung = self.meldung
        if q is not None and q.fehler:
            meldung = tx("vorschau3d.querschnitt.fehler", fehler=q.fehler)
        elif q is not None and q.leer and not meldung:
            meldung = tx("vorschau3d.querschnitt.leer")
        if q is not None and not q.leer:
            akzent = QColor(farbe("akzent"))
            flaeche = QColor(akzent)
            flaeche.setAlphaF(0.35)
            p.setPen(QPen(akzent, 1.5))
            p.setBrush(flaeche)
            p.drawPath(self._pfad(q.ringe))
            if q.ringe_farbig:
                zweit = QColor(ZWEITFARBE)
                zweit.setAlphaF(0.55)
                p.setPen(Qt.NoPen)
                p.setBrush(zweit)
                p.drawPath(self._pfad(q.ringe_farbig))
            self._skala(p)
            self._marken_zeichnen(p)
            self._messung_zeichnen(p)
        else:
            self.schilder = []
        if meldung:
            p.setPen(farbe("text_gedaempft"))
            p.drawText(QRectF(self.rect()).adjusted(12, 12, -12, -12), Qt.AlignCenter | Qt.TextWordWrap, meldung)
        p.end()

    def schrift_marken(self) -> QFont:
        """Schrift der Werkzeughöhe: 10 px ganz klein gezoomt bis 13 px groß, immer lesbar."""
        schrift = QFont(self.font())
        schrift.setPixelSize(int(min(max(9 + self.px_mm / 3, 10), 13)))
        schrift.setWeight(QFont.DemiBold)
        return schrift

    def _marken_zeichnen(self, p: QPainter) -> None:
        """Werkzeughöhe je geschnittener Tasche (Nacharbeit Block 146): gestrichelte Linie über die Tasche mit Schild
        „Werkzeug 12,0 mm“, dazu die Maßlinie bis zur Oberkante mit „Überstand“ bzw. „Senkmaß“; bündig nur das Wort,
        ohne Maßlinie. Gezeichnet wird nur, was im Bild liegt: eine Marke, deren Linie das Bild schneidet, ein Maß, dessen
        Maßlinie im Bild steht. Das Schild der Höhe sitzt fest links über seiner Linie (am sichtbaren Anfang des
        breitesten Abschnitts, nur gegen andere Höhenschilder versetzt), das Maß weicht aus (`schild_ausweichen`)."""
        self.schilder = []
        if not self.marken:
            return
        linie = QColor(farbe("werkzeughoehe"))
        p.setFont(self.schrift_marken())
        fm = p.fontMetrics()
        breite, hoehe = self.width(), self.height()
        grenze = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        sichtbar = []
        for m in self.marken:
            yw = self.nach_bild(0.0, m.werkzeug_z - self.null_v).y()
            yo = self.nach_bild(0.0, m.oben_z - self.null_v).y()
            if not 0 <= yw <= hoehe:
                continue
            teile = [(self.nach_bild(a - self.null_u, 0.0).x(), self.nach_bild(b - self.null_u, 0.0).x())
                     for a, b in m.abschnitte]
            teile = [(xa, xb) for xa, xb in teile if xb >= 0 and xa <= breite]
            if not teile:
                continue
            p.setPen(QPen(linie, 1.6, Qt.DashLine))
            for xa, xb in teile:
                p.drawLine(QPointF(xa, yw), QPointF(xb, yw))
            breit = max(teile, key=lambda t: min(t[1], breite) - max(t[0], 0.0))
            sichtbar.append((m, yw, yo, breit))
        # Schilder der Höhe: fest an ihrer Linie
        hoehen: list[QRectF] = []
        for m, yw, _yo, (xa, xb) in sichtbar:
            x0, x1 = max(xa, 0.0), min(xb, float(breite))
            if x1 - x0 < LINIE_SCHILD_MIN_PX:            # vom Rest am Rand kein Schild wegziehen
                continue
            text = tx("vorschau3d.querschnitt.werkzeug", mm=zahl(m.hoehe_mm, 1))
            kasten = _kasten(fm, text)
            kasten.moveBottomLeft(QPointF(x0 + 2, yw - 3))
            if kasten.right() > grenze.right():           # rechts zu knapp: an das sichtbare Ende der Linie
                kasten.moveRight(x1 - 2)
            if kasten.top() < grenze.top():               # über der Linie kein Platz: darunter
                kasten.moveTop(yw + 3)
            self._schild(p, schild_ausweichen(kasten, hoehen, grenze), text, linie)
        # Maße: rechts neben der Maßlinie (nahe der rechten Taschenwand) bzw. „bündig“ rechts neben der Linie; reicht
        # der Platz rechts nicht, links davon über beiden Kanten (sonst deckte es die Linie zu). Sie weichen aus.
        belegt = list(hoehen)
        for m, yw, yo, (xa, xb) in sichtbar:
            if m.art == "buendig":
                text = tx("vorschau3d.querschnitt.buendig")
                rechts, links, y = min(xb, breite) + 6, max(xa, 0.0) - 6, yw
            else:
                xd = xb - 10 if xb - xa >= 40 else (xa + xb) / 2
                if not 0 <= xd <= breite:
                    continue
                text = tx(f"vorschau3d.querschnitt.{m.art}", mm=zahl(abs(m.abstand_mm), 1))
                self._masslinie(p, xd, yo, yw, linie)
                rechts, links, y = xd + 10, xd - 10, (yo + yw) / 2
            kasten = _kasten(fm, text)
            if rechts + kasten.width() <= grenze.right():
                kasten.moveCenter(QPointF(rechts + kasten.width() / 2, y))
            else:
                kasten.moveBottomRight(QPointF(links, min(yo, yw) - 3))
            self._schild(p, schild_ausweichen(kasten, belegt, grenze), text, linie)

    def _schild(self, p: QPainter, kasten: QRectF, text: str, farbe_text: QColor) -> None:
        grund = QColor(farbe("bildflaeche"))
        grund.setAlphaF(0.85)
        p.setPen(Qt.NoPen)
        p.setBrush(grund)
        p.drawRoundedRect(kasten, 3, 3)
        p.setPen(farbe_text)
        p.drawText(kasten, Qt.AlignCenter, text)
        self.schilder.append((text, QRectF(kasten)))

    @staticmethod
    def _masslinie(p: QPainter, x: float, y_oben_kante: float, y_werkzeug: float, linie: QColor) -> None:
        """Senkrechte Maßlinie bei x zwischen Oberkante und Werkzeugoberkante, Querstriche an beiden Enden. Pfeile
        innen; ist der Abstand unter 16 px, außen mit Verlängerung (wie in der Technischen Zeichnung)."""
        y0, y1 = min(y_oben_kante, y_werkzeug), max(y_oben_kante, y_werkzeug)
        p.setPen(QPen(linie, 1.2))
        p.setBrush(linie)
        for y in (y0, y1):
            p.drawLine(QPointF(x - 6, y), QPointF(x + 6, y))
        innen = y1 - y0 >= 16
        if innen:
            p.drawLine(QPointF(x, y0), QPointF(x, y1))
        else:
            p.drawLine(QPointF(x, y0 - 12), QPointF(x, y1 + 12))
        for y, richtung in ((y0, -1 if innen else 1), (y1, 1 if innen else -1)):
            r = float(richtung)
            p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x - 3.5, y - r * 7), QPointF(x + 3.5, y - r * 7)]))

    def _messung_zeichnen(self, p: QPainter) -> None:
        m = self.messung()
        if m is None:
            return
        a = self.nach_bild(m.a[0] - self.null_u, m.a[1] - self.null_v)
        b = self.nach_bild(m.b[0] - self.null_u, m.b[1] - self.null_v)
        duenn = qs.zu_duenn(m, self.steg_mm)
        stift = QPen(farbe("fehler" if duenn else "text"), 1.5)
        p.setPen(stift)
        p.drawLine(a, b)
        quer = QPointF(0, 5) if m.art == "wand" else QPointF(5, 0)
        for e in (a, b):
            p.drawLine(e - quer, e + quer)
        text = tx(f"vorschau3d.querschnitt.{m.art}", mm=zahl(m.wert_mm, 1))
        schrift = QFont(self.font())
        schrift.setPixelSize(12)
        schrift.setWeight(QFont.DemiBold)
        p.setFont(schrift)
        fm = p.fontMetrics()
        kasten = QRectF(0, 0, fm.horizontalAdvance(text) + 16, fm.height() + 6)
        ort = self.maus + QPointF(12, -kasten.height() - 6)
        ort.setX(min(max(ort.x(), 4), self.width() - kasten.width() - 4))
        ort.setY(min(max(ort.y(), 4), self.height() - kasten.height() - 4))
        kasten.moveTopLeft(ort)
        p.setPen(QPen(farbe("rahmen_hell"), 1))
        p.setBrush(farbe("karte"))
        p.drawRoundedRect(kasten, 4, 4)
        p.setPen(farbe("fehler" if duenn else "text"))
        p.drawText(kasten, Qt.AlignCenter, text)


class Groessengriff(QWidget):
    """Ecke unten rechts: Ziehen ändert die Größe des Fensters `rahmen`. Eigener Griff, weil `QSizeGrip` immer das
    nächste Fenster des Systems ändert, hier also das Hauptfenster statt des schwebenden Kind-Widgets. Die Größe
    bleibt zwischen der Mindestgröße des Rahmens und dem Rand seines Elternteils."""

    def __init__(self, rahmen: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.rahmen = rahmen
        self.setFixedSize(16, 16)
        self.setCursor(Qt.SizeFDiagCursor)
        self._start: tuple[QPoint, QSize] | None = None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._start = (event.globalPosition().toPoint(), self.rahmen.size())
        event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._start is None:
            return
        maus, groesse = self._start
        d = event.globalPosition().toPoint() - maus
        self.rahmen.resize(self.begrenzt(QSize(groesse.width() + d.x(), groesse.height() + d.y())))
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._start = None
        event.accept()

    def begrenzt(self, groesse: QSize) -> QSize:
        r = self.rahmen
        mini = r.minimumSize()
        b, h = groesse.width(), groesse.height()
        eltern = r.parentWidget()
        if eltern is not None:
            b = min(b, eltern.width() - r.x())
            h = min(h, eltern.height() - r.y())
        return QSize(max(b, mini.width()), max(h, mini.height()))

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(farbe("text_gedaempft"))
        for i in range(3):                          # Punkte im Dreieck zur Ecke hin
            for j in range(3 - i):
                p.drawEllipse(QPointF(13 - 4 * i, 13 - 4 * j), 1.1, 1.1)
        p.end()


class QuerschnittFenster(QFrame):
    """Das schwebende 2D-Fenster. `geschlossen` beim ✕."""

    geschlossen = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("querschnittfenster")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_NoMousePropagation, True)
        self.setAccessibleName(tx("vorschau3d.querschnitt.fenster_zugang"))
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(1, 1, 1, 1)
        spalte.setSpacing(0)
        self.kopf = QWidget()
        self.kopf.setObjectName("querschnittkopf")
        self.kopf.setAttribute(Qt.WA_StyledBackground, True)
        self.kopf.setFixedHeight(34)
        self.kopf.setCursor(Qt.SizeAllCursor)
        self.kopf.setToolTip(tx("vorschau3d.querschnitt.griff_tipp"))
        zeile = QHBoxLayout(self.kopf)
        zeile.setContentsMargins(10, 0, 4, 0)
        zeile.setSpacing(8)
        self.label_griff = QLabel("⋮⋮")
        self.label_griff.setProperty("rolle", "hell")
        zeile.addWidget(self.label_griff)
        self.label_titel = QLabel("")
        self.label_titel.setProperty("rolle", "fett")
        zeile.addWidget(self.label_titel, 1)
        self.label_massstab = QLabel("")
        self.label_massstab.setProperty("rolle", "hell")
        zeile.addWidget(self.label_massstab)
        self.knopf_schliessen = QPushButton("✕")
        self.knopf_schliessen.setProperty("rolle", "ghost")
        self.knopf_schliessen.setFixedSize(28, 28)
        self.knopf_schliessen.setAccessibleName(tx("vorschau3d.querschnitt.schliessen"))
        self.knopf_schliessen.setToolTip(tx("vorschau3d.querschnitt.schliessen"))
        self.knopf_schliessen.clicked.connect(self.geschlossen.emit)
        zeile.addWidget(self.knopf_schliessen)
        spalte.addWidget(self.kopf)
        self.bild = QuerschnittBild()
        spalte.addWidget(self.bild, 1)
        self.fuss = QWidget()
        self.fuss.setObjectName("querschnittfuss")
        self.fuss.setAttribute(Qt.WA_StyledBackground, True)
        self.fuss.setFixedHeight(26)
        fz = QHBoxLayout(self.fuss)
        fz.setContentsMargins(12, 0, 0, 0)
        fz.setSpacing(12)
        for text in (tx("vorschau3d.querschnitt.fuss_zoom"), tx("vorschau3d.querschnitt.fuss_verschieben")):
            label = QLabel(text)
            label.setProperty("rolle", "hell")
            fz.addWidget(label)
        fz.addStretch(1)
        self.label_raster = QLabel(tx("vorschau3d.querschnitt.fuss_raster"))
        self.label_raster.setProperty("rolle", "hell")
        fz.addWidget(self.label_raster)
        self.griff_groesse = Groessengriff(self, self.fuss)
        self.griff_groesse.setToolTip(tx("vorschau3d.querschnitt.groesse_tipp"))
        fz.addWidget(self.griff_groesse, 0, Qt.AlignBottom | Qt.AlignRight)
        spalte.addWidget(self.fuss)
        schatten = QGraphicsDropShadowEffect(self)
        schatten.setBlurRadius(32)
        schatten.setOffset(0, 12)
        schatten.setColor(farbe("schatten"))
        self.setGraphicsEffect(schatten)
        self.bild.massstab_geaendert.connect(self._massstab)
        self.kopf.installEventFilter(self)
        parent.installEventFilter(self)             # Hauptfenster kleiner: wieder hinein
        self._zieh: QPoint | None = None
        self.setMinimumSize(260, 180)
        self.resize(_GEMERKT["groesse"] or START_GROESSE)
        self._massstab(self.bild.px_mm)

    def _massstab(self, px_mm: float) -> None:
        self.label_massstab.setText(tx("vorschau3d.querschnitt.massstab", px=zahl(px_mm, 1 if px_mm < 10 else 0)))

    def titel_setzen(self, achse: str, lage_ab_rand_mm: float) -> None:
        self.label_titel.setText(tx("vorschau3d.querschnitt.titel", achse=achse.upper(),
                                    lage=zahl(lage_ab_rand_mm, 1)))

    def zeigen(self, start: QPoint | None = None) -> None:
        """Einblenden an der gemerkten Stelle, beim ersten Mal an `start` (oder unten links im Elternteil)."""
        eltern = self.parentWidget()
        lage = _GEMERKT["lage"] or start
        if lage is None:
            lage = QPoint(24, eltern.height() - self.height() - 60)
        self.move(self._eingegrenzt(lage))
        self.eingrenzen()
        self.show()
        self.raise_()

    def eingrenzen(self) -> None:
        """Ganz in den Elternteil holen: erst kleiner (nicht unter die Mindestgröße), dann verschieben."""
        eltern = self.parentWidget()
        groesse = QSize(min(self.width(), max(eltern.width(), self.minimumWidth())),
                        min(self.height(), max(eltern.height(), self.minimumHeight())))
        if groesse != self.size():
            self.resize(groesse)
        lage = self._eingegrenzt(self.pos())
        if lage != self.pos():
            self.move(lage)

    def _eingegrenzt(self, lage: QPoint) -> QPoint:
        eltern = self.parentWidget()
        x = min(max(lage.x(), 0), max(eltern.width() - self.width(), 0))
        y = min(max(lage.y(), 0), max(eltern.height() - self.height(), 0))
        return QPoint(x, y)

    def eventFilter(self, objekt, event) -> bool:  # noqa: N802
        if objekt is self.kopf:
            typ = event.type()
            if typ == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._zieh = event.globalPosition().toPoint() - self.pos()
                return True
            if typ == QEvent.MouseMove and self._zieh is not None:
                self.move(self._eingegrenzt(event.globalPosition().toPoint() - self._zieh))
                _GEMERKT["lage"] = self.pos()
                return True
            if typ == QEvent.MouseButtonRelease and self._zieh is not None:
                self._zieh = None
                return True
        elif objekt is self.parentWidget() and event.type() == QEvent.Resize and self.isVisible():
            self.eingrenzen()
        return super().eventFilter(objekt, event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.isVisible():
            _GEMERKT["groesse"] = self.size()

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        if self.isVisible():
            _GEMERKT["lage"] = self.pos()
