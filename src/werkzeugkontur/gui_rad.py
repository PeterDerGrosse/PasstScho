# SPDX-License-Identifier: GPL-3.0-or-later
"""Scrollrad ändert keine Werte (Block 91): über Spinboxen, Auswahllisten und Reglern scrollt das Rad den
umgebenden Scrollbereich, auch wenn das Feld den Fokus hat. Die Zoom-Funktion von QGraphicsView bleibt."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication, QComboBox, \
    QScrollBar, QWidget

_WERTFELDER = (QAbstractSpinBox, QComboBox, QAbstractSlider)


def wertfeld_zu(widget: QObject) -> QWidget | None:
    """Spinbox, Auswahlliste oder Regler, zu dem das Widget gehört (auch als Kind, etwa das LineEdit der Spinbox).
    Scrollleisten, offene Listen der Auswahl und eigene Fenster zählen nicht: dort soll das Rad wirken."""
    w = widget if isinstance(widget, QWidget) else None
    while w is not None:
        if isinstance(w, QScrollBar):
            return None
        if isinstance(w, _WERTFELDER):
            return w
        if isinstance(w, QAbstractScrollArea) or w.isWindow():
            return None
        w = w.parentWidget()
    return None


class RadFilter(QObject):
    """Einziger Python-Filter an der Anwendung: Rad (siehe oben) und Tasten für `tasten` (F1 der Hilfe, Block 133).
    Ein zweiter Filter an der Anwendung kostete bei jedem Ereignis noch einmal einen Aufruf in Python."""

    tasten: Callable[[QEvent], bool] | None = None

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        typ = event.type()
        if typ == QEvent.KeyPress:
            return self.tasten is not None and bool(self.tasten(event))
        if typ != QEvent.Wheel:
            return False
        feld = wertfeld_zu(watched)
        if feld is None:
            return False
        ziel = feld.parentWidget()
        while ziel is not None and not isinstance(ziel, QAbstractScrollArea):
            ziel = ziel.parentWidget()
        if ziel is not None:                        # Rad an den nächsten Scrollbereich weiterreichen
            ziel = ziel.viewport()
            neu = QWheelEvent(ziel.mapFromGlobal(event.globalPosition().toPoint()), event.globalPosition(),
                              event.pixelDelta(), event.angleDelta(), event.buttons(), event.modifiers(),
                              event.phase(), event.inverted(), event.source())
            QApplication.sendEvent(ziel, neu)
        return True                                 # das Feld selbst bekommt das Rad nie


_filter: RadFilter | None = None


def installieren(app: QObject | None) -> None:
    """Filter einmal an die Anwendung hängen; weitere Aufrufe tun nichts."""
    global _filter
    if app is None or (_filter is not None and _filter.parent() is app):
        return
    _filter = RadFilter(app)
    app.installEventFilter(_filter)


def tasten_setzen(tasten: Callable[[QEvent], bool] | None) -> None:
    """Tastenrückruf am Filter der Anwendung (nach `installieren`); liefert er True, ist die Taste verbraucht."""
    if _filter is not None:
        _filter.tasten = tasten
