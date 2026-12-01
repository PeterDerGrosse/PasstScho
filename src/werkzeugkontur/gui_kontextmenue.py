# SPDX-License-Identifier: GPL-3.0-or-later
"""Rechtsklickmenüs aus den Aktionen eines Elements (Suite S88, Block 79).

Ein Menü besteht aus denselben `QAction`s wie Knöpfe und Tastenkürzel, damit ein Eintrag genau das auslöst, was
der Knopf oder das Kürzel auslöst. `None` in der Liste ist ein Trenner. Unsichtbare Aktionen fallen weg, doppelte
und randständige Trenner auch. Deaktivierte Aktionen stehen deaktiviert im Menü, das Kürzel steht rechts daneben.

Das echte Menü zeigt Kopien der Aktionen (Text, Kürzel, Zustand, Haken) und löst danach das Original einmal aus.
So laufen Tests und echte Bedienung durch denselben Weg: Die Abfrage bekommt die Texte und liefert den gewählten
Text oder None. Tests ersetzen sie durch eine Funktion (`menue_abfrage`, Muster aus Block 72). Das echte Menü findet
das Original über die Kopie (`data()`), nicht über den Text, damit zwei gleich übersetzte Einträge nicht verwechselt
werden (Block 123).

Ein `Untermenue` in der Liste wird zum Untermenü mit eigenen Einträgen (Block 128: „Ausrichten“). Für die Abfrage
und `letztes_menue` stehen seine Einträge flach als „Ausrichten › Links bündig“ in der Liste.
"""

from __future__ import annotations

from typing import Callable, Sequence

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QCursor, QKeySequence
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QMenu, QWidget

Abfrage = Callable[[list[str]], "str | None"]

# zuletzt gezeigtes Menü als Liste (Text, aktiv, Kürzel); None steht für einen Trenner. Für Tests.
letztes_menue: list[tuple[str, bool, str] | None] = []

TRENNER_UNTERMENUE = " › "


class Untermenue(QAction):
    """Eintrag mit eigenen Aktionen, die als Untermenü erscheinen. Aktiv, solange einer seiner Einträge aktiv ist."""

    def __init__(self, eltern, text: str, aktionen: Sequence[QAction | None]) -> None:
        super().__init__(text, eltern)
        self.aktionen = list(aktionen)

    def eintraege(self) -> list[QAction | None]:
        liste = bereinigen(self.aktionen)
        self.setEnabled(any(a is not None and a.isEnabled() for a in liste))
        return liste


def _flach(liste: Sequence[QAction | None]) -> list[tuple[str, QAction] | None]:
    """Einträge mit ihrem Text, Untermenüs aufgelöst zu „Untermenü › Eintrag“."""
    ergebnis: list[tuple[str, QAction] | None] = []
    for a in liste:
        if isinstance(a, Untermenue):
            ergebnis += [None if u is None else (a.text() + TRENNER_UNTERMENUE + u.text(), u)
                         for u in a.eintraege()]
        else:
            ergebnis.append(None if a is None else (a.text(), a))
    return ergebnis


def bereinigen(aktionen: Sequence[QAction | None]) -> list[QAction | None]:
    """Unsichtbare Aktionen und überzählige Trenner entfernen; gleiche Aktion nur einmal."""
    ergebnis: list[QAction | None] = []
    gesehen: set[int] = set()
    for a in aktionen:
        if a is None:
            if ergebnis and ergebnis[-1] is not None:
                ergebnis.append(None)
            continue
        if not a.isVisible() or id(a) in gesehen:
            continue
        gesehen.add(id(a))
        ergebnis.append(a)
    while ergebnis and ergebnis[-1] is None:
        ergebnis.pop()
    return ergebnis


def texte(aktionen: Sequence[QAction | None]) -> list[str]:
    """Texte der Einträge ohne Trenner, so wie die Abfrage sie bekommt."""
    return [e[0] for e in _flach(bereinigen(aktionen)) if e is not None]


def _kuerzel(a: QAction) -> str:
    return a.shortcut().toString(QKeySequence.NativeText)


def menue_bauen(eltern: QWidget | None, aktionen: Sequence[QAction | None]) -> QMenu:
    """QMenu mit Kopien der Aktionen: Text, Kürzel (sichtbar), Zustand, Haken. Die Kopie trägt das Original in
    `data()`, ausgelöst wird es erst nach der Wahl."""
    menue = QMenu(eltern)
    for a in bereinigen(aktionen):
        if a is None:
            menue.addSeparator()
            continue
        if isinstance(a, Untermenue):
            unter = menue_bauen(menue, a.eintraege())
            unter.setTitle(a.text())
            unter.setEnabled(a.isEnabled())
            menue.addMenu(unter)
            continue
        kopie = QAction(a.icon(), a.text(), menue)
        kopie.setShortcut(a.shortcut())
        kopie.setShortcutVisibleInContextMenu(True)
        kopie.setEnabled(a.isEnabled())
        kopie.setCheckable(a.isCheckable())
        kopie.setChecked(a.isChecked())
        kopie.setToolTip(a.toolTip())
        kopie.setData(a)
        menue.addAction(kopie)
    menue.setToolTipsVisible(True)
    return menue


def _dialog(eltern: QWidget | None, aktionen: Sequence[QAction | None], pos: QPoint | None) -> QAction | None:
    """Echtes Menü; Rückgabe: die gewählte Original-Aktion (über `data()` der Kopie) oder None."""
    menue = menue_bauen(eltern, aktionen)
    gewaehlt = menue.exec(pos if pos is not None else QCursor.pos())
    original = gewaehlt.data() if gewaehlt is not None else None
    menue.deleteLater()
    return original if isinstance(original, QAction) else None


def zeigen(eltern: QWidget | None, aktionen: Sequence[QAction | None], abfrage: Abfrage | None = None,
           pos: QPoint | None = None) -> str | None:
    """Menü zeigen und die gewählte Aktion einmal auslösen. `abfrage` (Texte -> Text oder None) ersetzt das echte
    Menü, etwa in Tests. Liefert den gewählten Text (auch für eine deaktivierte Aktion, die dann nichts tut) oder
    None. Ohne Einträge erscheint kein Menü."""
    liste = bereinigen(aktionen)
    flach = _flach(liste)
    letztes_menue[:] = [None if e is None else (e[0], e[1].isEnabled(), _kuerzel(e[1])) for e in flach]
    if not any(e is not None for e in flach):
        return None
    if abfrage is not None:
        # Tests wählen über den Text (bei zwei gleichen Texten der erste)
        wahl = abfrage([e[0] for e in flach if e is not None])
        if wahl is None:
            return None
        gewaehlt = next((e[1] for e in flach if e is not None and e[0] == wahl), None)
    else:
        gewaehlt = _dialog(eltern, liste, pos)
        if gewaehlt is None:
            return None
        wahl = gewaehlt.text()
    if gewaehlt is not None and gewaehlt.isEnabled():
        gewaehlt.trigger()
    return wahl


def aktion(eltern, text: str, ausloesen: Callable[[], object] | None = None, kuerzel=None, tipp: str = "",
           kontext: Qt.ShortcutContext = Qt.WidgetWithChildrenShortcut) -> QAction:
    """Aktion für ein Menü; `kuerzel` wirkt erst, wenn die Aktion einem Widget hinzugefügt wird."""
    a = QAction(text, eltern)
    if tipp:
        a.setToolTip(tipp)
    if kuerzel is not None:
        liste = kuerzel if isinstance(kuerzel, (list, tuple)) else [kuerzel]
        a.setShortcuts([k if isinstance(k, QKeySequence) else QKeySequence(k) for k in liste])
        a.setShortcutContext(kontext)
    if ausloesen is not None:
        a.triggered.connect(lambda _an=False: ausloesen())
    return a


class Verweisliste:
    """Rechtsklick in einer Verweisliste der Details („Verwendet in“, „Werkzeuge“, „Liegt in“, Inhalt): ein Eintrag,
    der dasselbe tut wie der Klick auf die Zeile. `besitzer.menue_abfrage` ersetzt das Menü in Tests."""

    def __init__(self, besitzer, liste: QListWidget, text: str | Callable[[QListWidgetItem], str],
                 ausloesen: Callable[[QListWidgetItem], None]) -> None:
        self.besitzer = besitzer
        self.liste = liste
        self.text = text
        self.ausloesen = ausloesen
        self._item: QListWidgetItem | None = None
        self.aktion = QAction("", liste)
        self.aktion.triggered.connect(lambda _an=False: self._item is not None and self.ausloesen(self._item))
        liste.setContextMenuPolicy(Qt.CustomContextMenu)
        liste.customContextMenuRequested.connect(lambda pos: self.menue(self.liste.itemAt(pos)))

    def menue(self, item: QListWidgetItem | int | None) -> str | None:
        """Menü für eine Zeile (Item oder Zeilennummer). Zeilen ohne Ziel (Hinweis „keine …“) haben kein Menü."""
        if isinstance(item, int):
            item = self.liste.item(item)
        if item is None or not (item.flags() & Qt.ItemIsEnabled):
            return None
        self._item = item
        self.aktion.setText(self.text(item) if callable(self.text) else self.text)
        try:
            return zeigen(self.liste, [self.aktion], getattr(self.besitzer, "menue_abfrage", None))
        finally:
            self._item = None
