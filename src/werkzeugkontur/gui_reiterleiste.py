# SPDX-License-Identifier: GPL-3.0-or-later
"""Filterzeile und Aktionsknöpfe der Reiter in Bibliotheken (Suite S81, Block 75, Umbau Block 115).

Seit Block 115 (UI3, UI7) ist die `Reiterleiste` nur noch die schlanke Filterzeile über der Liste: Suche, Filter und
Ansichtsumschalter. Die Aktionen auf die Auswahl stehen unten im Inspektor (`fuss_fuellen`): Hauptaktion blau,
Löschen rot umrandet, die übrigen als normale Knöpfe. „Listen …“, „Katalog …“ und „Neue Schublade“ (Zusatzaktionen)
liegen in `kopf_rechts`; der Bereich Bibliotheken holt dieses Widget rechts in die Zeile der Unterreiter, ohne Bereich
(eigene Ansicht im Test) steht es rechts in der Filterzeile. Ebenso wandert `label_anzahl` in die Statuszeile.

Jede Aktion ist eine `QAction` mit Text, Tastenkürzel, Tooltip und Zustand. Die Knöpfe hängen an der Aktion: ein Klick
löst sie aus, Text, Tooltip und Zustand folgen ihr. Nicht verfügbare Aktionen sind deaktiviert, nicht ausgeblendet.
Dieselben Aktionen nutzt das Rechtsklickmenü (S88, Block 79).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from .stil import HOEHE_BEDIENELEMENT, HOEHE_HAUPTAKTION

LEISTE_HOEHE = 60
ABSTAND = 8


def aktion(eltern, text: str, tipp: str = "", ausloesen=None, kuerzel=None,
           kontext: Qt.ShortcutContext = Qt.WidgetShortcut) -> QAction:
    """QAction mit Text, Tooltip und Kürzeln. `kuerzel` ist eine Taste oder eine Liste davon; sie gelten nur im Widget,
    dem die Aktion hinzugefügt wird (Liste oder Baum), damit Entf nicht in einem anderen Reiter löscht."""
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


class AktionsKnopf(QPushButton):
    """Knopf an einer QAction: Klick löst sie aus, Text, Tooltip (mit Kürzel) und Zustand kommen von ihr.

    `rolle` wie die Bausteine (Block 113): "haupt" ist die blaue Hauptaktion (44 px, wie `bausteine.hauptaktion`),
    "gefahr" rot umrandet und 44 px hoch (wie `bausteine.gefahr_knopf(text, hoch=True)`), "ghost" randlos für die
    Zusatzaktionen oben rechts. Ohne Rolle ein normaler Knopf mit 36 px."""

    def __init__(self, aktion_: QAction, rolle: str | None = None, text: str | None = None) -> None:
        super().__init__()
        self.aktion = aktion_
        self.eigener_text = text            # anderer Text als die Aktion, etwa „+ Neue Schublade“
        if rolle is not None:
            self.setProperty("rolle", rolle)
        if rolle == "gefahr":
            self.setProperty("hoch", "true")
        hoch = rolle in ("haupt", "gefahr")
        self.setFixedHeight(HOEHE_HAUPTAKTION if hoch else HOEHE_BEDIENELEMENT)
        self.setFocusPolicy(Qt.TabFocus)
        self.clicked.connect(lambda _an=False: self.aktion.trigger())
        aktion_.changed.connect(self._uebernehmen)
        self._uebernehmen()

    def _uebernehmen(self) -> None:
        a = self.aktion
        self.setText(self.eigener_text or a.text())
        tipp = a.toolTip()
        kuerzel = a.shortcut().toString(QKeySequence.NativeText)
        if kuerzel and kuerzel not in tipp:
            tipp = f"{tipp} ({kuerzel})" if tipp and tipp != a.text() else f"{a.text()} ({kuerzel})"
        self.setToolTip(tipp)
        self.setEnabled(a.isEnabled())
        self.setVisible(a.isVisible())


class Reiterleiste(QWidget):
    """Filterzeile eines Reiters (Entwurf: Suche, Filter, Kacheln/Liste). Erst die linken Teile mit `links`, dann
    `anzahl`, zuletzt `aktionen`; die Knöpfe der Auswahl setzt `fuss_fuellen` in den Inspektor."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("bibliothekleiste")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(LEISTE_HOEHE)
        self.zeile = QHBoxLayout(self)
        self.zeile.setContentsMargins(16, 12, 16, 12)
        self.zeile.setSpacing(ABSTAND)
        self.knoepfe: dict[QAction, AktionsKnopf] = {}
        self.haupt: AktionsKnopf | None = None
        self.drucken: AktionsKnopf | None = None
        self.loeschen: AktionsKnopf | None = None
        self.zusatz: list[AktionsKnopf] = []        # oben rechts (Listen, Katalog, Neue Schublade)
        self.weitere: list[AktionsKnopf] = []       # im Fuß neben Drucken und Löschen (Duplizieren, Stückliste)
        # Zusatzaktionen; der Bereich Bibliotheken setzt das Widget in die Zeile der Unterreiter
        self.kopf_rechts = QWidget()
        self.kopf_rechts.setObjectName("reiterkopfrechts")
        self._kopf_zeile = QHBoxLayout(self.kopf_rechts)
        self._kopf_zeile.setContentsMargins(0, 0, 0, 0)
        self._kopf_zeile.setSpacing(4)

    def links(self, widget: QWidget, stretch: int = 0) -> QWidget:
        """Suche, Filter oder Ansichtsumschalter, von links nach rechts in der Reihenfolge des Aufrufs."""
        self.zeile.addWidget(widget, stretch)
        return widget

    def anzahl(self, label: QWidget) -> QWidget:
        """Anzahl der Einträge mit Ordner. Steht hier nur, bis der Bereich Bibliotheken sie in die Statuszeile holt."""
        self.zeile.addWidget(label, 1)
        return label

    def aktionen(self, zusatz: list[QAction], haupt: QAction, drucken: QAction | None, loeschen: QAction,
                 weitere: list[QAction] | None = None, zusatz_texte: dict | None = None) -> None:
        """Knöpfe aller Aktionen anlegen. Zusatzaktionen kommen randlos nach `kopf_rechts` (rechts in der Zeile, bis
        der Bereich das Widget übernimmt), die übrigen setzt `fuss_fuellen` in den Inspektor."""
        texte = zusatz_texte or {}
        for a in zusatz:
            knopf = AktionsKnopf(a, "ghost", texte.get(a))
            self.zusatz.append(knopf)
            self.knoepfe[a] = knopf
            self._kopf_zeile.addWidget(knopf)
        if zusatz:
            self.zeile.addWidget(self.kopf_rechts)
        self.haupt = self._neu(haupt, AktionsKnopf(haupt, "haupt"))
        if drucken is not None:
            self.drucken = self._neu(drucken, AktionsKnopf(drucken))
        for a in weitere or []:
            self.weitere.append(self._neu(a, AktionsKnopf(a)))
        self.loeschen = self._neu(loeschen, AktionsKnopf(loeschen, "gefahr"))

    def _neu(self, a: QAction, knopf: AktionsKnopf) -> AktionsKnopf:
        self.knoepfe[a] = knopf
        return knopf

    def fuss_fuellen(self, inspektor, zeilen: list[list[QAction]]) -> None:
        """Knöpfe zeilenweise unten in den Inspektor (`bausteine.Inspektor`); je Zeile teilen sich die Knöpfe die
        Breite. Die Zeile mit der Hauptaktion ist 44 px hoch (Löschen daneben ebenso, wie im Entwurf), die übrigen
        36 px."""
        for zeile in zeilen:
            layout = inspektor.fuss_zeile()
            hoch = self.haupt is not None and self.haupt.aktion in zeile
            for a in zeile:
                knopf = self.knoepfe[a]
                if knopf.property("rolle") == "gefahr":
                    knopf.setProperty("hoch", "true" if hoch else "false")
                knopf.setFixedHeight(HOEHE_HAUPTAKTION if hoch else HOEHE_BEDIENELEMENT)
                layout.addWidget(knopf, 2 if knopf is self.haupt else 1)

    def knopf(self, a: QAction) -> AktionsKnopf:
        return self.knoepfe[a]

    def rechte_knoepfe(self) -> list[AktionsKnopf]:
        """Hauptaktion, Drucken (None bei Werkzeugen) und Löschen, für Tests und Prüfbilder."""
        return [self.haupt, self.drucken, self.loeschen]
