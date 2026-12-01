# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 91: Scrollrad ändert keine Werte, es scrollt den umgebenden Bereich."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QComboBox, QDoubleSpinBox, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget

from werkzeugkontur import gui_rad


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    gui_rad.installieren(a)
    return a


def _rad(ziel: QWidget, delta: int = -120) -> None:
    pos = QPointF(ziel.width() / 2, ziel.height() / 2)
    ev = QWheelEvent(pos, ziel.mapToGlobal(pos), QPoint(0, 0), QPoint(0, delta), Qt.NoButton, Qt.NoModifier,
                     Qt.NoScrollPhase, False)
    QApplication.sendEvent(ziel, ev)


def _bereich(feld: QWidget) -> QScrollArea:
    inhalt = QWidget()
    spalte = QVBoxLayout(inhalt)
    spalte.addWidget(feld)
    spalte.addSpacing(2000)
    bereich = QScrollArea()
    bereich.setWidgetResizable(True)
    bereich.setWidget(inhalt)
    bereich.resize(300, 200)
    bereich.show()
    QApplication.processEvents()
    return bereich


def _felder():
    sp = QSpinBox()
    sp.setRange(0, 100)
    sp.setValue(50)
    ds = QDoubleSpinBox()
    ds.setRange(0, 100)
    ds.setValue(5)
    cb = QComboBox()
    cb.addItems(["a", "b", "c"])
    cb.setCurrentIndex(1)
    sl = QSlider(Qt.Horizontal)
    sl.setRange(0, 100)
    sl.setValue(40)
    return [(sp, sp.value), (ds, ds.value), (cb, cb.currentIndex), (sl, sl.value)]


@pytest.mark.parametrize("nr", range(4))
def test_wert_bleibt_und_bereich_scrollt(app, nr):
    feld, wert = _felder()[nr]
    bereich = _bereich(feld)
    feld.setFocus()
    vorher = wert()
    _rad(feld)
    assert wert() == vorher
    assert bereich.verticalScrollBar().value() > 0
    bereich.close()


def test_kind_widget_der_spinbox(app):
    sp = QSpinBox()
    sp.setRange(0, 100)
    sp.setValue(50)
    bereich = _bereich(sp)
    sp.setFocus()
    _rad(sp.lineEdit())
    assert sp.value() == 50
    assert bereich.verticalScrollBar().value() > 0
    bereich.close()


def test_scrollleiste_selbst_wirkt_weiter(app):
    sp = QSpinBox()
    bereich = _bereich(sp)
    leiste = bereich.verticalScrollBar()
    assert gui_rad.wertfeld_zu(leiste) is None
    bereich.close()


def test_installieren_ist_idempotent(app):
    gui_rad.installieren(app)
    gui_rad.installieren(app)
    sp = QSpinBox()
    sp.setValue(3)
    sp.show()
    _rad(sp)
    assert sp.value() == 3
