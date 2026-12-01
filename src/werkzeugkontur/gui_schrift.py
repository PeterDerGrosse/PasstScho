# SPDX-License-Identifier: GPL-3.0-or-later
"""Auswahl der Schrift für einen Text im Einsatz (Block 105, Lastenheft der Suite S27a).

`SchriftAuswahl` ist eine QComboBox. Oben steht immer die Vorgabe Atkinson Hyperlegible Bold (Wert leer), darunter
die installierten Schriften, die die Textgeometrie verarbeiten kann (`schrift.systemschriften`). Die Suche nach den
Schriften dauert einige Sekunden; sie läuft deshalb erst, wenn die Liste zum ersten Mal aufgeklappt wird, und das
Ergebnis gilt für die ganze Sitzung. Bis dahin steht nur die Schrift des gewählten Texts in der Liste.

Eine Schrift, die im Einsatz steht, hier aber fehlt, erscheint als „Name (fehlt)“; gesetzt wird dann mit Atkinson.
`gewaehlt(name)` meldet nur Wahlen des Nutzers, nicht `wert_setzen`.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QComboBox

from . import schrift
from .sprache import tx



def vorgabe_text() -> str:
    """Eintrag der Vorgabe in der Liste („Atkinson Hyperlegible Bold (Vorgabe)“); nur Anzeige, Wert ist leer."""
    return tx("bausteine.schrift.vorgabe", name=schrift.SCHRIFT_NAME)


def fehlt_text() -> str:
    """Zusatz hinter einer fehlenden Schrift („ (fehlt)“); nur Anzeige, Wert ist der Name."""
    return tx("bausteine.schrift.fehlt")


def __getattr__(name: str):
    """`VORGABE_TEXT` und `FEHLT` wie früher als Namen des Moduls, aber in der aktiven Sprache (Block 123)."""
    if name == "VORGABE_TEXT":
        return vorgabe_text()
    if name == "FEHLT":
        return fehlt_text()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class SchriftAuswahl(QComboBox):
    gewaehlt = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAccessibleName(tx("bausteine.schrift.zugang"))
        self.setToolTip(tx("bausteine.schrift.tipp"))
        self.setMaxVisibleItems(20)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(12)
        self.gefuellt = False
        self.addItem(vorgabe_text(), "")
        self.activated.connect(lambda i: self.gewaehlt.emit(self.itemData(i) or ""))

    def wert(self) -> str:
        return self.currentData() or ""

    def _index(self, name: str) -> int:
        schluessel = name.casefold()
        return next((i for i in range(self.count()) if (self.itemData(i) or "").casefold() == schluessel), -1)

    def wert_setzen(self, name: str, datei: str = "") -> None:
        """Schrift zeigen, ohne Signal. Steht sie nicht in der Liste, kommt sie dazu (fehlend markiert). `datei`: Pfad
        als Hinweis aus dem Einsatz. Ob sie fehlt, prüft nur schnelle Wege, nie die volle Suche (Block 102b)."""
        name = " ".join(str(name or "").split())
        if name.casefold() == schrift.SCHRIFT_NAME.casefold():
            name = ""
        i = self._index(name)
        if i < 0:
            text = name if schrift.vorhanden(name, datei) else name + fehlt_text()
            self.addItem(text, name)
            i = self.count() - 1
        self.blockSignals(True)
        self.setCurrentIndex(i)
        self.blockSignals(False)

    def liste_fuellen(self) -> None:
        """Alle wählbaren Systemschriften eintragen (einmal je Sitzung, mit Wartecursor)."""
        if self.gefuellt:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            namen = list(schrift.systemschriften())
        finally:
            QApplication.restoreOverrideCursor()
        aktuell = self.wert()
        self.blockSignals(True)
        try:
            for i in range(self.count() - 1, 0, -1):
                if (self.itemData(i) or "") in namen:
                    self.removeItem(i)            # gleich mit Platz in der sortierten Liste
            for name in namen:
                self.addItem(name, name)
            self.setCurrentIndex(max(0, self._index(aktuell)))
        finally:
            self.blockSignals(False)
        self.gefuellt = True

    def showPopup(self) -> None:  # noqa: N802
        self.liste_fuellen()
        super().showPopup()
