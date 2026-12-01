# SPDX-License-Identifier: GPL-3.0-or-later
"""„Drucken …“ und die Übergabe an den Slicer (Suite S78, S79, Block 72): Dialog und gemeinsamer Ablauf für die
Bereiche Einsatz, Bibliotheken › Einsätze und Schublade. Gerechnet wird in `drucken.py`.

`DruckDienst` gehört dem Hauptfenster und holt sich die Optionen (Druckerliste, Hauptordner) über `optionen_quelle`.
Der Dialog fragt den Drucker (Standard vorbelegt) und zeigt die Warnungen zum Druckbett für den gewählten Drucker;
nach OK entsteht die 3MF unter `Druckauftraege/Schnelldruck` und öffnet sich im Slicer des Druckers. Fehlt der Slicer,
sagt die Statuszeile das mit dem Verweis auf Optionen › Drucker; ein Meldungsfenster gibt es dafür nicht.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from . import drucken
from .drucker import Drucker
from .protokoll import schritt
from .anzeigetexte import saetze
from .sprache import tx

DRUCKEN_TASTE = "Ctrl+P"


class DruckDialog(QDialog):
    """Drucker wählen (Standard vorbelegt), darunter die Warnungen zum Druckbett für diesen Drucker."""

    def __init__(self, optionen, teile: list[drucken.Druckteil], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tx("druckauftrag.dialog.titel"))
        self.setModal(True)
        self.setMinimumWidth(480)
        self.optionen, self.teile = optionen, teile
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(10)
        was = drucken.sammelname(teile)
        titel = QLabel(tx("druckauftrag.dialog.eins", name=was) if len(teile) == 1 else
                       tx("druckauftrag.dialog.mehrere", n=len(teile)))
        titel.setWordWrap(True)
        spalte.addWidget(titel)
        self.auswahl = QComboBox()
        self.auswahl.setAccessibleName(tx("druckauftrag.dialog.drucker_zugang"))
        for d in optionen.drucker:
            self.auswahl.addItem(d.text)
        self.auswahl.setCurrentIndex(optionen.standard)
        self.auswahl.currentIndexChanged.connect(lambda _i: self._warnungen())
        spalte.addWidget(self.auswahl)
        self.label_warnung = QLabel("")
        self.label_warnung.setProperty("rolle", "warnung")
        self.label_warnung.setWordWrap(True)
        self.label_warnung.setAccessibleName(tx("druckauftrag.dialog.hinweise_zugang"))
        spalte.addWidget(self.label_warnung)
        ablage = QLabel(tx("druckauftrag.dialog.ablage",
                           pfad=Path(optionen.hauptordner) / drucken.DRUCKAUFTRAEGE / drucken.SCHNELLDRUCK))
        ablage.setProperty("rolle", "gedaempft")
        ablage.setWordWrap(True)
        spalte.addWidget(ablage)
        knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        knoepfe.button(QDialogButtonBox.Ok).setText(tx("druckauftrag.dialog.drucken"))
        knoepfe.button(QDialogButtonBox.Cancel).setText(tx("druckauftrag.dialog.abbrechen"))
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        spalte.addWidget(knoepfe)
        self._warnungen()

    @property
    def drucker(self) -> Drucker:
        return self.optionen.drucker[self.auswahl.currentIndex()]

    def _warnungen(self) -> None:
        texte = warnungen(self.teile, self.drucker)
        self.label_warnung.setText("\n".join(texte))
        self.label_warnung.setVisible(bool(texte))


def warnungen(teile: list[drucken.Druckteil], drucker: Drucker) -> list[str]:
    """Warnungen zum Druckbett und zu den Farben für den Dialog (vor dem Bauen, schnell)."""
    texte = []
    for t in teile:
        try:
            w = drucken.bett_warnung(t, drucker)
        except Exception:                            # noqa: BLE001 – Warnung ist nur ein Hinweis
            w = None
        if w:
            texte.append(w)
        if t.einsatz is not None:
            texte += [h for h in drucken.fuer_drucker(t.einsatz, drucker, t.eintraege)[1] if h not in texte]
            if drucken.farbwechsel_noetig(t.einsatz, drucker):
                texte.append(tx("druckauftrag.hinweis.farbwechsel_teil", name=t.name,
                                hinweis=drucken.farbwechsel_text(drucker)))
    return texte


def slicer_text(drucker: Drucker, dateien: list[Path], nacheinander: bool = False) -> str:
    """Dateien im Slicer öffnen und den Satz für die Statuszeile liefern. `nacheinander`: je Datei ein Start (Bin,
    dann Einlagen, S102)."""
    fehler = drucken.im_slicer_oeffnen(drucker, dateien, nacheinander)
    if fehler:
        return fehler
    return tx("druckauftrag.slicer.geoeffnet", slicer=drucker.slicer_name)


class DruckDienst:
    """„Drucken …“ für alle Bereiche (S79). `drucker_abfrage(teile, parent)` liefert den Drucker oder None (für Tests
    ersetzbar), `meldung(text)` schreibt in die Statuszeile, `jetzt` ersetzt in Tests die Uhrzeit im Dateinamen."""

    def __init__(self, optionen_quelle: Callable[[], object]) -> None:
        self.optionen_quelle = optionen_quelle
        self.drucker_abfrage: Callable[[list, QWidget | None], Drucker | None] = self._dialog
        self.meldung: Callable[[str], None] = lambda _t: None
        self.letzte_meldung = ""
        self.jetzt = None

    def _melden(self, text: str) -> None:
        self.letzte_meldung = text
        self.meldung(text)

    def _dialog(self, teile: list[drucken.Druckteil], parent: QWidget | None) -> Drucker | None:
        dialog = DruckDialog(self.optionen_quelle(), teile, parent)
        return dialog.drucker if dialog.exec() == QDialog.Accepted else None

    def drucken(self, teile: list[drucken.Druckteil], parent: QWidget | None = None) -> drucken.Schnelldruck | None:
        """Drucker abfragen, 3MF unter Druckauftraege/Schnelldruck schreiben und im Slicer öffnen. None, wenn nichts
        zu drucken ist oder der Nutzer abbricht."""
        if not teile:
            self._melden(tx("druckauftrag.meldung.nichts_gewaehlt"))
            return None
        drucker = self.drucker_abfrage(teile, parent)
        if drucker is None:
            return None
        o = self.optionen_quelle()
        schritt("Drucken", f"{drucken.sammelname(teile)} {drucker.name}")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            erg = drucken.schnelldruck(teile, drucker, Path(o.hauptordner), self.jetzt)
        finally:
            QApplication.restoreOverrideCursor()
        if erg.pfad is None:
            self._melden(tx("druckauftrag.meldung.nicht_gedruckt", fehler=saetze(*erg.fehler)))
            return erg
        n = tx("druckauftrag.meldung.objekte", n=erg.objekte)
        teile_text = [tx("druckauftrag.meldung.geschrieben", datei=erg.pfad.name, objekte=n, drucker=drucker.anzeige)]
        if erg.einlagen_pfad is not None:            # zweite Datei mit Einlagen und Labels (S102)
            teile_text.append(drucken.einlagen_text([erg.einlagen_pfad], len(erg.einlagen.objekte)))
        teile_text.append(slicer_text(drucker, erg.dateien, nacheinander=len(erg.dateien) > 1))
        self._melden(saetze(*teile_text, *erg.hinweise, *erg.fehler))
        return erg

    def oeffnen(self, drucker: Drucker, dateien: list[Path]) -> str:
        """Dateien im Slicer öffnen; liefert den Satz für die Meldung."""
        text = slicer_text(drucker, dateien)
        self._melden(text)
        return text
