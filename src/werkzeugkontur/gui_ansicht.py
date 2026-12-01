# SPDX-License-Identifier: GPL-3.0-or-later
"""Schieben, Zoomen und Einpassen für beliebige QGraphicsViews (Block 100, genutzt auch von Block 97).

Die Funktionen ändern nur die Transformation und den Bildausschnitt, nie die View-Klassen selbst. Sie
funktionieren auch bei ausgeschalteten Scrollbalken und knappem sceneRect: Reicht die Szene nicht bis
zum neuen Ausschnitt, wird ihr sceneRect so weit erweitert, dass er hineinpasst. Views, die beim nächsten
`einpassen()` ihr sceneRect neu setzen (Draufsicht, PlanSicht, Erfassungsvorschau), räumen das selbst auf.

Vorzeichen wie beim Ziehen mit der Hand: positives `dx_px` schiebt den Inhalt nach rechts, positives
`dy_px` nach unten (Bildschirmpixel im Viewport).
"""

from __future__ import annotations

import weakref

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtWidgets import QGraphicsView

# Nicht ganze Pixel je View merken: bei kleinen Schritten (3D-Maus mit 60 Hz) ginge sonst alles verloren
_rest: "weakref.WeakKeyDictionary[QGraphicsView, tuple[float, float]]" = weakref.WeakKeyDictionary()


def _mitte(view: QGraphicsView) -> QPointF:
    r = view.viewport().rect()
    return QPointF(r.width() / 2, r.height() / 2)


def _zur_szene(view: QGraphicsView, p: QPointF) -> QPointF:
    """Viewport-Punkt mit Bruchteilen in Szenenkoordinaten (mapToScene kennt nur ganze Pixel)."""
    umkehr, _ = view.viewportTransform().inverted()
    return umkehr.map(QPointF(p))


def _szene_erweitern(view: QGraphicsView, sichtbar: QRectF) -> None:
    """sceneRect der Szene (bzw. der View, falls sie ein eigenes hat) um den gewünschten Ausschnitt erweitern."""
    rand = 4.0 / max(abs(view.transform().m11()), 1e-9)       # ein paar Pixel Luft gegen Rundung
    noetig = sichtbar.adjusted(-rand, -rand, rand, rand)
    eigenes = view.sceneRect() != view.scene().sceneRect()
    aktuell = view.sceneRect()
    if aktuell.contains(noetig):
        return
    neu = aktuell.united(noetig)
    if eigenes:
        view.setSceneRect(neu)
    else:
        view.scene().setSceneRect(neu)


def schieben(view: QGraphicsView, dx_px: float, dy_px: float) -> None:
    """Inhalt der View um (dx_px, dy_px) Bildschirmpixel verschieben, wie beim Ziehen mit der Hand.

    Bruchteile von Pixeln werden je View gesammelt und beim nächsten Aufruf mitgenommen."""
    if view.scene() is None:
        return
    rx, ry = _rest.get(view, (0.0, 0.0))
    dx, dy = dx_px + rx, dy_px + ry
    ganz_x, ganz_y = round(dx), round(dy)
    _rest[view] = (dx - ganz_x, dy - ganz_y)
    if ganz_x == 0 and ganz_y == 0:
        return
    benutzer_bewegt_setzen(view)
    vp = view.viewport().rect()
    neu_sichtbar = view.mapToScene(vp.translated(-ganz_x, -ganz_y)).boundingRect()
    alt_sichtbar = view.mapToScene(vp).boundingRect()
    mitte = _mitte(view)
    ziel = _zur_szene(view, mitte - QPointF(ganz_x, ganz_y))
    _szene_erweitern(view, neu_sichtbar.united(alt_sichtbar))
    view.centerOn(ziel)


def zoomen(view: QGraphicsView, faktor: float, anker: QPointF | None = None) -> None:
    """Um `faktor` vergrößern (> 1 heran). Der Szenenpunkt unter `anker` (Viewport-Koordinaten, sonst die
    Mitte) bleibt an seiner Stelle. Hat die View ein Signal `zoomGeaendert`, wird es mit dem neuen Maßstab
    gesendet."""
    if view.scene() is None or faktor <= 0:
        return
    benutzer_bewegt_setzen(view)
    anker = QPointF(anker) if anker is not None else _mitte(view)
    punkt = _zur_szene(view, anker)
    vorher = view.transformationAnchor()
    view.setTransformationAnchor(QGraphicsView.NoAnchor)
    try:
        view.scale(faktor, faktor)
    finally:
        view.setTransformationAnchor(vorher)
    wo = view.viewportTransform().map(punkt)
    _rest.pop(view, None)
    schieben(view, anker.x() - wo.x(), anker.y() - wo.y())
    signal = getattr(view, "zoomGeaendert", None)
    if signal is not None:
        signal.emit(view.transform().m11())


def einpassen(view: QGraphicsView) -> None:
    """Alles zeigen: die eigene `einpassen()` der View, falls vorhanden, sonst fitInView auf alle Items."""
    _rest.pop(view, None)
    benutzer_bewegt_setzen(view, False)
    eigene = getattr(view, "einpassen", None)
    if callable(eigene):
        eigene()
        return
    if view.scene() is None:
        return
    r = view.scene().itemsBoundingRect()
    if not r.isEmpty():
        view.fitInView(r, Qt.KeepAspectRatio)


def vom_benutzer_bewegt(view: QGraphicsView) -> bool:
    """Hat der Benutzer Ausschnitt oder Zoom selbst geändert (Schieben, Zoomen, 3D-Maus)? Dann passt ein
    Größenänderung des Fensters nicht mehr neu ein."""
    return bool(getattr(view, "_vom_benutzer_bewegt", False))


def benutzer_bewegt_setzen(view: QGraphicsView, wert: bool = True) -> None:
    view._vom_benutzer_bewegt = wert


class RechtsZiehen:
    """Rechte Maustaste: Klick ohne Weg (Menü u. a.) oder Ziehen, das den Ausschnitt verschiebt (Block 97).

    Die View ruft `druck` beim Drücken, `zug` bei jeder Mausbewegung und `los` beim Loslassen. `los` liefert
    True bei einem Klick ohne Bewegung. Erst ab `schwelle` Pixeln Mausweg beginnt das Schieben; der Inhalt
    folgt der Maus, der Cursor wird zur geschlossenen Hand."""

    def __init__(self, view: QGraphicsView, schwelle: float = 3.0) -> None:
        # nur schwach verweisen (Block 107): View → RechtsZiehen → View wäre ein Zyklus, den erst die
        # Speicherbereinigung zu einem zufälligen Zeitpunkt auflöst; ein Fenster ohne Eltern würde dann mitten in
        # fremder Ereignisverarbeitung zerstört.
        self._view = weakref.ref(view)
        self.schwelle = schwelle
        self._start: QPointF | None = None
        self._letzt: QPointF | None = None
        self.zieht = False
        self._cursor = None

    @property
    def view(self) -> QGraphicsView:
        return self._view()

    @property
    def aktiv(self) -> bool:
        return self._start is not None

    def druck(self, pos: QPointF) -> None:
        self._start = QPointF(pos)
        self._letzt = QPointF(pos)
        self.zieht = False

    def zug(self, pos: QPointF) -> bool:
        """Maus bewegt. True, wenn dieser Zug zum Rechts-Ziehen gehört (Ereignis verbraucht)."""
        if self._start is None:
            return False
        pos = QPointF(pos)
        if not self.zieht:
            d = pos - self._start
            if (d.x() ** 2 + d.y() ** 2) ** 0.5 <= self.schwelle:
                return True
            self.zieht = True
            vp = self.view.viewport()
            self._cursor = vp.cursor() if vp.testAttribute(Qt.WA_SetCursor) else None
            vp.setCursor(Qt.ClosedHandCursor)
            self._letzt = self._start               # den Weg bis zur Schwelle mitnehmen
        d = pos - self._letzt
        self._letzt = pos
        schieben(self.view, d.x(), d.y())
        return True

    def los(self) -> bool:
        """Taste losgelassen. True, wenn es ein Klick ohne Ziehen war."""
        klick = self._start is not None and not self.zieht
        if self.zieht:
            vp = self.view.viewport()
            if self._cursor is not None:
                vp.setCursor(self._cursor)
            else:
                vp.unsetCursor()
        self._start = self._letzt = None
        self.zieht = False
        return klick
