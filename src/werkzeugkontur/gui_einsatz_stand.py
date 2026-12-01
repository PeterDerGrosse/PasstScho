# SPDX-License-Identifier: GPL-3.0-or-later
"""Rückfrage „Bibliothek geändert“ beim Wechsel in den Bereich Einsatz und beim Öffnen eines Einsatzes (Block 109).

Je Werkzeug eine Zeile mit Häkchen (vorbelegt) und darunter die Änderungen, z. B. „Name: A → B“ oder „Kontur
geändert (Fläche +3,2 %)“. Werkzeuge, die in der Bibliothek fehlen, stehen ohne Häkchen da: Der Einsatz rechnet
mit seiner Kopie weiter. „Übernehmen“ liefert die angehakten Kennungen, „Alten Stand behalten“ eine leere Liste.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from .sprache import tx
from .stil import farbe

ROLLE_KENNUNG = Qt.UserRole + 1


class StandDialog(QDialog):
    """Liste der geänderten Werkzeuge; `uebernehmen()` liest die Häkchen."""

    def __init__(self, eltern, einsatzname: str, abweichungen) -> None:
        super().__init__(eltern)
        self.setWindowTitle(tx("einsatz.stand_dialog.bibliothek_geaendert"))
        self.setMinimumWidth(520)
        spalte = QVBoxLayout(self)
        spalte.setSpacing(10)
        text = QLabel(tx("einsatz.stand_dialog.erklaerung", einsatzname=einsatzname))
        text.setWordWrap(True)
        spalte.addWidget(text)
        self.baum = QTreeWidget()
        self.baum.setObjectName("standliste")
        self.baum.setHeaderHidden(True)
        self.baum.setRootIsDecorated(False)
        self.baum.setSelectionMode(QTreeWidget.NoSelection)
        self.baum.setAccessibleName(tx("einsatz.stand_dialog.geaenderte_werkzeuge"))
        for a in abweichungen:
            kopf = QTreeWidgetItem([a.name])
            kopf.setData(0, ROLLE_KENNUNG, a.kennung)
            schrift = kopf.font(0)
            schrift.setBold(True)
            kopf.setFont(0, schrift)
            if a.fehlt:
                kopf.setFlags(Qt.ItemIsEnabled)
                kopf.setForeground(0, farbe("warnung"))
            else:
                kopf.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                kopf.setCheckState(0, Qt.Checked)
            for zeile in a.zeilen:
                kind = QTreeWidgetItem(["    " + zeile])
                kind.setFlags(Qt.ItemIsEnabled)
                kind.setForeground(0, farbe("text_hell"))
                kopf.addChild(kind)
            self.baum.addTopLevelItem(kopf)
            kopf.setExpanded(True)
        spalte.addWidget(self.baum, 1)
        knoepfe = QDialogButtonBox()
        self.knopf_uebernehmen = knoepfe.addButton(tx("einsatz.stand_dialog.uebernehmen"), QDialogButtonBox.AcceptRole)
        self.knopf_behalten = knoepfe.addButton(tx("einsatz.stand_dialog.alten_stand_behalten"),
                                                QDialogButtonBox.RejectRole)
        self.knopf_uebernehmen.setProperty("rolle", "akzent")
        self.knopf_uebernehmen.setEnabled(any(not a.fehlt for a in abweichungen))
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        spalte.addWidget(knoepfe)
        self.resize(560, min(640, 160 + 26 * sum(1 + len(a.zeilen) for a in abweichungen)))

    def uebernehmen(self) -> list[str]:
        """Kennungen der angehakten Werkzeuge."""
        ergebnis = []
        for i in range(self.baum.topLevelItemCount()):
            item = self.baum.topLevelItem(i)
            if item.flags() & Qt.ItemIsUserCheckable and item.checkState(0) == Qt.Checked:
                ergebnis.append(item.data(0, ROLLE_KENNUNG))
        return ergebnis


def stand_dialog(eltern, einsatzname: str, abweichungen) -> list[str]:
    """Dialog zeigen; die zu übernehmenden Kennungen, leer bei „Alten Stand behalten“."""
    d = StandDialog(eltern, einsatzname, abweichungen)
    return d.uebernehmen() if d.exec() == QDialog.Accepted else []
