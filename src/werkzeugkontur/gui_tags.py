# SPDX-License-Identifier: GPL-3.0-or-later
"""Chips und Tag-Eingabe (Lastenheft der Suite S11a, S11b).

Ein Chip ist ein kleines, abgerundetes Label. Drei Arten haben eigene Farben: ein gewöhnlicher Tag (Akzentfarbe),
das abgeleitete „neu“ (grün) und der reservierte Tag „nicht mehr verwenden“ (rot). `chip_farben` liefert die
Farben für Widgets und für das Zeichnen in den Listen.

`TagEditor` zeigt die Chips eines Werkzeugs mit × zum Entfernen und ein Auswahlfeld (`Auswahlfeld`) zum
Hinzufügen; bekannte Tags erscheinen als Vorschläge, ein unbekannter bekommt den Hinweis „neu“. Der Editor ändert
nichts selbst: er meldet die neue Liste über `geaendert`, der Besitzer schreibt sie (Bibliothek, Dialog).
Mit `nur_liste=True` (Detailfeld der Bibliothek, S83) wählt man nur aus der Liste; neue Tags entstehen im
Listen-Dialog, ein Tag außerhalb der Liste lehnt `hinzufuegen` ab.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QMargins, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLayout, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from .bibliothek import TAG_NEU, TAG_NICHT_VERWENDEN, tag_schluessel, tags_bereinigen
from .gui_auswahl import Auswahlfeld
from .sprache import tx
from .stil import farbe


def chip_farben(text: str) -> tuple[QColor, QColor]:
    """Hintergrund und Schrift eines Chips: „neu“ grün, „nicht mehr verwenden“ rot, sonst Akzentfarbe."""
    schluessel = tag_schluessel(text)
    if schluessel == TAG_NEU:
        return farbe("erfolg", 60), farbe("tag_gruen_text")
    if schluessel == TAG_NICHT_VERWENDEN:
        return farbe("fehler", 60), farbe("tag_rot_text")
    return farbe("akzent", 45), farbe("tag_blau_text")


def _css(c: QColor) -> str:
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"


class FlussLayout(QLayout):
    """Ordnet Widgets von links nach rechts und bricht in die nächste Zeile um."""

    def __init__(self, parent: QWidget | None = None, abstand: int = 6) -> None:
        super().__init__(parent)
        self._items: list = []
        self._abstand = abstand
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i: int):  # noqa: N802
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i: int):  # noqa: N802
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, breite: int) -> int:  # noqa: N802
        return self._anordnen(QRect(0, 0, breite, 0), nur_messen=True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._anordnen(rect, nur_messen=False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        groesse = QSize()
        for item in self._items:
            groesse = groesse.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return groesse + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _anordnen(self, rect: QRect, nur_messen: bool) -> int:
        m = self.contentsMargins()
        innen = rect.marginsRemoved(QMargins(m.left(), m.top(), m.right(), m.bottom()))
        x, y, zeile = innen.x(), innen.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x > innen.x() and x + hint.width() > innen.right() + 1:
                x, y, zeile = innen.x(), y + zeile + self._abstand, 0
            if not nur_messen:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._abstand
            zeile = max(zeile, hint.height())
        return y + zeile - rect.y() + m.bottom() + m.top()


class Chip(QFrame):
    """Ein Chip mit Text und, wenn `entfernbar`, einem ×; `entfernt` kommt mit dem Text."""

    entfernt = Signal(str)

    def __init__(self, text: str, entfernbar: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.text = text
        self.setObjectName("tagchip")
        self.farben_neu()
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(9, 1, 6 if entfernbar else 9, 1)
        zeile.setSpacing(4)
        self.label = QLabel(text)
        zeile.addWidget(self.label)
        self.knopf: QToolButton | None = None
        if entfernbar:
            self.knopf = QToolButton()
            self.knopf.setText("×")
            self.knopf.setCursor(Qt.PointingHandCursor)
            self.knopf.setToolTip(tx("bibliothek.tags.chip.entfernen", tag=text) if tag_schluessel(text) != TAG_NEU
                                  else tx("bibliothek.tags.chip.neu_ausblenden"))
            self.knopf.setAccessibleName(tx("bibliothek.tags.chip.entfernen_zugang", tag=text))
            self.knopf.setFixedSize(16, 16)
            self.knopf.clicked.connect(lambda _c=False: self.entfernt.emit(self.text))
            zeile.addWidget(self.knopf)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def farben_neu(self) -> None:
        """Farben aus dem Farbmodus, beim Aufbau und nach einem Wechsel (Block 120)."""
        hintergrund, schrift = chip_farben(self.text)
        self.setStyleSheet(f"QFrame#tagchip {{ background: {_css(hintergrund)}; border-radius: 10px; }}"
                           f"QFrame#tagchip QLabel {{ color: {_css(schrift)}; font-size: 12px; font-weight: 600; "
                           f"background: transparent; }}"
                           f"QFrame#tagchip QToolButton {{ color: {_css(schrift)}; border: none; padding: 0; "
                           f"background: transparent; font-size: 14px; font-weight: 700; }}")


class ChipLeiste(QWidget):
    """Umbrechende Reihe von Chips. `setzen(chips)` mit (Text, entfernbar); × meldet `entfernt(text)`."""

    entfernt = Signal(str)

    def __init__(self, leer_text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.leer_text = leer_text
        self._fluss = FlussLayout(self)
        self.chips: list[Chip] = []
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, breite: int) -> int:  # noqa: N802
        return self._fluss.heightForWidth(breite)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(200, self._fluss.heightForWidth(200))

    def setzen(self, chips: list[tuple[str, bool]]) -> None:
        for c in self.chips:
            self._fluss.removeWidget(c)
            c.hide()
            c.deleteLater()
        self.chips = []
        for text, entfernbar in chips:
            chip = Chip(text, entfernbar, self)
            chip.entfernt.connect(self.entfernt)
            self._fluss.addWidget(chip)
            chip.show()
            self.chips.append(chip)
        self.updateGeometry()

    def texte(self) -> list[str]:
        return [c.text for c in self.chips]


class TagEditor(QWidget):
    """Chips mit × und Auswahlfeld zum Hinzufügen.

    `tags_setzen(tags, vorschlaege, abgeleitet=…)` füllt den Editor ohne Signal. `abgeleitet` sind Chips, die
    nicht zu den Tags gehören (das abgeleitete „neu“); ihr × meldet `abgeleitet_entfernt(text)`.
    `geaendert(liste)` kommt, wenn ein Tag hinzukommt oder wegfällt.

    Im Modus „nur Liste“ mit `anlegen(tag)->bool` (Block 87) lässt sich ein Tag eintippen, der nicht in der Liste
    steht: das Feld fragt „Neuen Tag anlegen?“ (`feld.frage_anlegen`, für Tests austauschbar), bei Ja legt
    `anlegen` ihn an und er wird hinzugefügt. Ohne `anlegen` verwirft `hinzufuegen` unbekannte Tags still."""

    geaendert = Signal(list)
    abgeleitet_entfernt = Signal(str)

    def __init__(self, parent: QWidget | None = None, nur_liste: bool = False,
                 anlegen: Callable[[str], bool] | None = None) -> None:
        super().__init__(parent)
        self.nur_liste = nur_liste
        self._anlegen = anlegen if nur_liste else None
        self._vorschlaege: set[str] = set()
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(6)
        self.leiste = ChipLeiste()
        self.leiste.entfernt.connect(self._chip_entfernt)
        spalte.addWidget(self.leiste)
        self.feld = Auswahlfeld(nur_liste=nur_liste, anlegen=self._tag_anlegen if self._anlegen else None,
                                art="tag")
        self.feld.bekannt = lambda t: tag_schluessel(t) in self._vorschlaege
        self.feld.setAccessibleName(tx("bibliothek.tags.feld.zugang"))
        self.feld.setPlaceholderText(tx("bibliothek.tags.feld.platzhalter"))
        self.feld.setToolTip(tx("bibliothek.tags.feld.tipp_anlegen") if self._anlegen
                             else tx("bibliothek.tags.feld.tipp_nur_liste") if nur_liste
                             else tx("bibliothek.tags.feld.tipp_frei"))
        self.feld.editingFinished.connect(self._hinzufuegen)
        spalte.addWidget(self.feld)
        self._tags: list[str] = []
        self._abgeleitet: list[str] = []
        self._sperre = False

    def tags(self) -> list[str]:
        return list(self._tags)

    def tags_setzen(self, tags: list[str], vorschlaege: list[str], abgeleitet: list[str] | tuple = ()) -> None:
        self._sperre = True
        try:
            self._tags = tags_bereinigen(tags)
            self._abgeleitet = list(abgeleitet)
            vorhanden = {tag_schluessel(t) for t in self._tags}
            self._vorschlaege = {tag_schluessel(v) for v in vorschlaege}
            self.feld.werte_setzen([v for v in vorschlaege if tag_schluessel(v) not in vorhanden])
            self.feld.setText("")
            self._leiste_fuellen()
        finally:
            self._sperre = False

    def _leiste_fuellen(self) -> None:
        self.leiste.setzen([(t, True) for t in self._abgeleitet] + [(t, True) for t in self._tags])

    def hinzufuegen(self, text: str) -> bool:
        """Tag hinzufügen (wie Eintippen und Enter); False bei leerem, schon vorhandenem oder reserviertem „neu“, im
        Modus „nur Liste“ auch bei einem Tag, der nicht in der Liste steht."""
        if (self.nur_liste and tag_schluessel(text) not in self._vorschlaege
                and not (self._anlegen is not None and self.feld.anlegen_bestaetigen(" ".join(text.split())))):
            self.feld.setText("")
            return False
        neu = tags_bereinigen([*self._tags, text])
        if neu == self._tags:
            self.feld.setText("")
            return False
        self._tags = neu
        self._aenderung()
        return True

    def _tag_anlegen(self, tag: str) -> bool:
        if not self._anlegen(tag):
            return False
        self._vorschlaege.add(tag_schluessel(tag))
        return True

    def entfernen(self, text: str) -> bool:
        rest = [t for t in self._tags if tag_schluessel(t) != tag_schluessel(text)]
        if rest == self._tags:
            return False
        self._tags = rest
        self._aenderung()
        return True

    def _aenderung(self) -> None:
        self._leiste_fuellen()
        self.feld.setText("")
        self.geaendert.emit(list(self._tags))

    def _hinzufuegen(self) -> None:
        if not self._sperre and self.feld.text().strip():
            self.hinzufuegen(self.feld.text())

    def _chip_entfernt(self, text: str) -> None:
        if self._sperre:
            return
        if text in self._abgeleitet:
            self.abgeleitet_entfernt.emit(text)
        else:
            self.entfernen(text)


# Tags für Einsätze und Schubladen (Block 104); gefiltert wird über den Filterknopf (S98, `gui_filter.py`)

def tag_vorschlaege(tag_listen) -> list[str]:
    """Alle Tags aus mehreren Listen: eindeutig ohne Groß- und Kleinschreibung (erste Schreibweise), sortiert."""
    eindeutig = tags_bereinigen([t for tags in tag_listen for t in tags])
    return sorted(eindeutig, key=str.casefold)
