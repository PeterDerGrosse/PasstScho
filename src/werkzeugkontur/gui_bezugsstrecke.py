# SPDX-License-Identifier: GPL-3.0-or-later
"""Bezugsstrecke des eigenen Maßstabs in der Vorschau (Block 134, Lastenheft F60): Linie mit Endpunkten und Schild
in eigener Farbe und die Lupe mit Fadenkreuz, die beim Ziehen eines Endpunkts neben dem Mauszeiger steht.

Die Strecke liegt in Pixeln des Fotos; gezeichnet wird in Szenenkoordinaten (Pixel des skalierten Bildes), die
Umrechnung macht das Hauptfenster über `Entzerrt.ins_bild`.
"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem, QGraphicsPathItem, QWidget

from .bausteine import Massschild
from .stil import DUNKEL

# Zeichenfarben über dem Foto wie die übrigen Overlays aus dem dunklen Satz (Block 120): sie liegen auf dem Foto
# und bleiben in beiden Farbmodi gleich. Das Token steht auch im hellen Satz, damit die Sätze gleich aufgebaut sind.
FARBE_BEZUG = QColor(DUNKEL["bezugsstrecke"])
FARBE_SCHILD_TEXT = QColor("#ffffff")
ENDPUNKT_PX = 6                # Radius der Endpunkte am Bildschirm
LUPE_PX = 150                  # Kantenlänge der Lupe
LUPE_ABSTAND_PX = 24           # Lupe neben dem Mauszeiger
LUPE_VERGROESSERUNG = 4.0      # mindestens so viele Bildschirmpixel je Bildpixel


def strecke_items(p0: tuple[float, float], p1: tuple[float, float], schild: str,
                  gewaehlt: int | None = None) -> list[QGraphicsItem]:
    """Linie, zwei Endpunkte (der gewählte gefüllt) und ein Schild an der Mitte, in Szenenkoordinaten."""
    pfad = QPainterPath()
    pfad.moveTo(*p0)
    pfad.lineTo(*p1)
    linie = QGraphicsPathItem(pfad)
    stift = QPen(FARBE_BEZUG, 2.5)
    stift.setCosmetic(True)
    linie.setPen(stift)
    linie.setZValue(6)
    items: list[QGraphicsItem] = [linie]
    for i, (x, y) in enumerate((p0, p1)):
        punkt = QGraphicsEllipseItem(-ENDPUNKT_PX, -ENDPUNKT_PX, 2 * ENDPUNKT_PX, 2 * ENDPUNKT_PX)
        punkt.setFlag(QGraphicsItem.ItemIgnoresTransformations)     # feste Größe am Bildschirm
        punkt.setPos(x, y)
        rand = QPen(FARBE_BEZUG, 2)
        rand.setCosmetic(True)
        punkt.setPen(rand)
        punkt.setBrush(QBrush(FARBE_BEZUG) if i == gewaehlt else QBrush(QColor(0, 0, 0, 120)))
        punkt.setZValue(7)
        punkt.setData(0, "bezug_endpunkt")
        items.append(punkt)
    marke = Massschild(schild, FARBE_BEZUG, FARBE_SCHILD_TEXT)
    marke.setPos((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
    marke.setZValue(7)
    items.append(marke)
    return items


class Lupe(QWidget):
    """Vergrößerter Ausschnitt des Bildes um einen Punkt, mit Fadenkreuz in der Farbe der Bezugsstrecke. Kind des
    Viewports der Vorschau, für Mausereignisse durchlässig."""

    def __init__(self, eltern: QWidget) -> None:
        super().__init__(eltern)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(LUPE_PX, LUPE_PX)
        self.pixmap: QPixmap | None = None
        self.mitte = QPointF()                  # Punkt in Szenenkoordinaten (Pixel des Bildes)
        self.vergroesserung = LUPE_VERGROESSERUNG
        self.hide()

    def zeigen(self, pixmap: QPixmap, mitte: QPointF, maus: QPoint, ansicht_massstab: float) -> None:
        """Lupe für den Szenenpunkt `mitte` neben der Mausposition `maus` (Viewport) zeigen."""
        self.pixmap = pixmap
        self.mitte = QPointF(mitte)
        self.vergroesserung = max(LUPE_VERGROESSERUNG, 3.0 * ansicht_massstab)
        eltern = self.parentWidget()
        x, y = maus.x() + LUPE_ABSTAND_PX, maus.y() - LUPE_ABSTAND_PX - LUPE_PX
        if eltern is not None:
            if x + LUPE_PX > eltern.width():
                x = maus.x() - LUPE_ABSTAND_PX - LUPE_PX
            if y < 0:
                y = maus.y() + LUPE_ABSTAND_PX
        self.move(int(x), int(y))
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, _ereignis) -> None:  # noqa: N802 (Qt-Name)
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)     # Pixel scharf, damit man sie zählen kann
        p.fillRect(self.rect(), QColor(DUNKEL["bildflaeche"]))
        if self.pixmap is not None:
            seite = LUPE_PX / self.vergroesserung
            quelle = QRectF(self.mitte.x() - seite / 2, self.mitte.y() - seite / 2, seite, seite)
            p.drawPixmap(QRectF(0, 0, LUPE_PX, LUPE_PX), self.pixmap, quelle)
        mitte = LUPE_PX / 2
        stift = QPen(FARBE_BEZUG, 1)
        p.setPen(stift)
        luecke = 5
        p.drawLine(QPointF(0, mitte), QPointF(mitte - luecke, mitte))
        p.drawLine(QPointF(mitte + luecke, mitte), QPointF(LUPE_PX, mitte))
        p.drawLine(QPointF(mitte, 0), QPointF(mitte, mitte - luecke))
        p.drawLine(QPointF(mitte, mitte + luecke), QPointF(mitte, LUPE_PX))
        p.setPen(QPen(FARBE_BEZUG, 2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(1, 1, LUPE_PX - 2, LUPE_PX - 2))
        p.end()
