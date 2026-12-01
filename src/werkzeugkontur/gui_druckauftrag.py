# SPDX-License-Identifier: GPL-3.0-or-later
"""Stückliste ansehen und Druckauftrag erstellen (Suite S53, S54): Dialoge für den Bereich Schublade und den Reiter
Schubladen. Gerechnet wird in `stueckliste.py`; hier stehen nur Fenster, Abfragen und der Fortschritt.

Der Druckauftrag fragt zuerst das Format der Einsätze und Kacheln (3MF, Standard, oder STL), dann den Ordner. Der
Vorschlag ist `<Hauptordner>/Druckauftraege/<Ort>-S<Schrank>-<Nr>_<Datum>`; wird der Dialog abgebrochen, verschwindet
der eben angelegte leere Ordner wieder. Gerechnet wird im Vordergrund mit Fortschritt und Abbrechen, wie der Export
der Grundplatten.

Nach dem Schreiben zeigt `ErgebnisFenster` (nicht modal) die Dateiliste mit je einem Knopf „Im Slicer öffnen“ und
den Knopf „Ordner öffnen“ (S79). Von selbst öffnet der Druckauftrag nichts.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import drucken
from . import stueckliste as st
from .drucker import Drucker
from .protokoll import schritt
from .sprache import tx

SLICER_ENDUNGEN = (".3mf", ".stl")


class StuecklisteDialog(QDialog):
    """Stückliste als Text, mit „Druckauftrag erstellen …“. `exec()` liefert Accepted, wenn der Auftrag gewünscht
    ist."""

    def __init__(self, stl: st.Stueckliste, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tx("druckauftrag.stueckliste.titel", titel=stl.titel))
        self.resize(760, 560)
        spalte = QVBoxLayout(self)
        self.text = QPlainTextEdit(st.text(stl))
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.text.setAccessibleName(tx("druckauftrag.stueckliste.zugang"))
        schrift = QFont("Consolas")
        schrift.setStyleHint(QFont.Monospace)
        self.text.setFont(schrift)
        spalte.addWidget(self.text, 1)
        zeile = QHBoxLayout()
        zeile.addStretch(1)
        self.knopf_auftrag = QPushButton(tx("druckauftrag.stueckliste.auftrag"))
        self.knopf_auftrag.setToolTip(tx("druckauftrag.stueckliste.auftrag_tipp"))
        self.knopf_auftrag.clicked.connect(self.accept)
        self.knopf_auftrag.setEnabled(st.schritte(stl) > 0)
        zeile.addWidget(self.knopf_auftrag)
        schliessen = QPushButton(tx("druckauftrag.stueckliste.schliessen"))
        schliessen.clicked.connect(self.reject)
        zeile.addWidget(schliessen)
        spalte.addLayout(zeile)


def stueckliste_zeigen(parent: QWidget, stl: st.Stueckliste) -> bool:
    """Dialog zeigen; True, wenn danach der Druckauftrag erstellt werden soll."""
    return StuecklisteDialog(stl, parent).exec() == QDialog.Accepted


def eindeutige_texte(texte: list[str]) -> list[str]:
    """Gleiche Texte mit „ (2)“, „ (3)“ … unterscheidbar machen, damit die Wahl in `QInputDialog.getItem` (liefert nur
    den Text) auf genau einen Eintrag zurückführt."""
    ergebnis, gesehen = [], {}
    for text in texte:
        gesehen[text] = gesehen.get(text, 0) + 1
        neu = text if gesehen[text] == 1 else f"{text} ({gesehen[text]})"
        while neu in ergebnis or (neu != text and neu in texte):
            gesehen[text] += 1
            neu = f"{text} ({gesehen[text]})"
        ergebnis.append(neu)
    return ergebnis


def auftrag_dialog(parent: QWidget, vorschlag: Path, optionen=None) -> tuple | None:
    """Drucker (wenn es mehr als einen gibt, der Standard vorbelegt, S73), Format und Ordner abfragen;
    None bei Abbrechen. Liefert (Ordner, Format, Drucker oder None)."""
    drucker = None
    if optionen is not None:
        drucker = optionen.standard_drucker
        if len(optionen.drucker) > 1:
            texte = eindeutige_texte([d.text for d in optionen.drucker])     # Index über den Text
            wahl, ok = QInputDialog.getItem(parent, tx("druckauftrag.auftrag.titel"),
                                            tx("druckauftrag.auftrag.drucker_frage"), texte, optionen.standard, False)
            if not ok:
                return None
            drucker = optionen.drucker[texte.index(wahl)]
    namen = [st.FORMAT_NAMEN[f] for f in st.FORMATE]
    wahl, ok = QInputDialog.getItem(parent, tx("druckauftrag.auftrag.titel"), tx("druckauftrag.auftrag.format_frage"),
                                    namen, 0, False)
    if not ok:
        return None
    neu = not vorschlag.exists()
    vorschlag.mkdir(parents=True, exist_ok=True)
    ordner = QFileDialog.getExistingDirectory(parent, tx("druckauftrag.auftrag.ordner_titel"), str(vorschlag))
    if neu and (not ordner or Path(ordner) != vorschlag):
        try:
            vorschlag.rmdir()                   # leer und eben angelegt: wieder weg
        except OSError:
            pass
    return (Path(ordner), st.FORMATE[namen.index(wahl)], drucker) if ordner else None


def ausfuehren(parent: QWidget, stl: st.Stueckliste, hauptordner: Path | None, eintraege: dict, bett,
               abfrage: Callable[[Path], tuple | None], drucker=None,
               neu_erstellen: Callable[[object], st.Stueckliste] | None = None) -> tuple[Path, st.Ergebnis] | None:
    """Ordner abfragen und den Druckauftrag mit Fortschritt schreiben. None, wenn nichts zu tun ist oder der Nutzer
    abbricht, bevor etwas geschrieben wird. Die Abfrage liefert Ordner, Format und den Drucker
    (Block 71; fehlt er, gilt `drucker`). Hat der gewählte Drucker
    ein anderes Bett, rechnet `neu_erstellen(bett)` die Stückliste neu (Kacheln für diesen Drucker, S35)."""
    if st.schritte(stl) == 0:
        return None
    basis = hauptordner if hauptordner is not None else Path.home()
    antwort = abfrage(st.ordner_vorschlag(basis, stl.praefix, stl.datum))
    if antwort is None:
        return None
    ordner, endung = Path(antwort[0]), antwort[1]
    if len(antwort) > 2 and antwort[2] is not None:
        drucker = antwort[2]
    if drucker is not None:
        if neu_erstellen is not None and drucker.bett != bett:
            stl = neu_erstellen(drucker.bett)
        bett = drucker.bett
    gesamt = st.schritte(stl)
    fortschritt = QProgressDialog(tx("druckauftrag.auftrag.gerechnet"), tx("druckauftrag.auftrag.abbrechen"), 0,
                                  gesamt, parent)
    fortschritt.setWindowTitle(tx("druckauftrag.auftrag.titel"))
    fortschritt.setWindowModality(Qt.WindowModal)
    fortschritt.setMinimumDuration(500)

    def melden(i: int, n: int, was: str) -> bool:
        fortschritt.setValue(min(i, n))
        fortschritt.setLabelText(tx("druckauftrag.auftrag.schritt", was=was, i=min(i + 1, n), n=n) if i < n
                                 else tx("druckauftrag.auftrag.stueckliste"))
        QApplication.processEvents()
        return not fortschritt.wasCanceled()
    schritt("Druckauftrag", f"{stl.praefix} {endung}")
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        erg = st.druckauftrag_schreiben(stl, ordner, eintraege, bett, endung, melden, drucker)
    except Exception as fehler:                    # noqa: BLE001 – Ordner nicht anlegbar und Ähnliches
        erg = st.Ergebnis(fehler=[tx("druckauftrag.auftrag.fehlgeschlagen", fehler=fehler)])
    finally:
        QApplication.restoreOverrideCursor()
        fortschritt.close()
    erg.drucker = drucker
    return ordner, erg


class ErgebnisFenster(QDialog):
    """Dateien des Druckauftrags (S79): je 3MF oder STL ein Knopf „Im Slicer öffnen“, unten „Ordner öffnen“. Nicht
    modal; öffnet nichts von selbst. `drucker`: dessen Slicer; None: ohne Slicer-Knöpfe."""

    def __init__(self, ordner: Path, erg: st.Ergebnis, drucker: Drucker | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tx("druckauftrag.ergebnis.titel"))
        self.resize(640, 420)
        self.ordner, self.drucker = Path(ordner), drucker
        spalte = QVBoxLayout(self)
        kopf = QLabel(erg.text(ordner))
        kopf.setWordWrap(True)
        kopf.setTextInteractionFlags(Qt.TextSelectableByMouse)
        spalte.addWidget(kopf)
        self.liste = QListWidget()
        self.liste.setAccessibleName(tx("druckauftrag.ergebnis.dateien_zugang"))
        self.knoepfe_slicer: dict[str, QPushButton] = {}
        for pfad in erg.pfade:
            item = QListWidgetItem()
            self.liste.addItem(item)
            zeile = QWidget()
            z = QHBoxLayout(zeile)
            z.setContentsMargins(6, 2, 6, 2)
            name = QLabel(pfad.name)
            z.addWidget(name, 1)
            if pfad.suffix.lower() in SLICER_ENDUNGEN:
                knopf = QPushButton(tx("druckauftrag.ergebnis.slicer"))
                knopf.setEnabled(drucker is not None)
                if drucker is not None:
                    knopf.setToolTip(tx("druckauftrag.ergebnis.slicer_tipp", datei=pfad.name,
                                        slicer=drucker.slicer_name, drucker=drucker.anzeige))
                knopf.clicked.connect(lambda _c=False, p=pfad: self.im_slicer_oeffnen(p))
                self.knoepfe_slicer[pfad.name] = knopf
                z.addWidget(knopf)
            item.setSizeHint(zeile.sizeHint())
            self.liste.setItemWidget(item, zeile)
        spalte.addWidget(self.liste, 1)
        self.label_meldung = QLabel("")
        self.label_meldung.setProperty("rolle", "gedaempft")
        self.label_meldung.setWordWrap(True)
        spalte.addWidget(self.label_meldung)
        unten = QHBoxLayout()
        self.knopf_ordner = QPushButton(tx("druckauftrag.ergebnis.ordner"))
        self.knopf_ordner.setToolTip(tx("druckauftrag.ergebnis.ordner_tipp", ordner=self.ordner))
        self.knopf_ordner.clicked.connect(lambda _c=False: self.ordner_oeffnen())
        unten.addWidget(self.knopf_ordner)
        unten.addStretch(1)
        schliessen = QPushButton(tx("druckauftrag.ergebnis.schliessen"))
        schliessen.clicked.connect(self.close)
        unten.addWidget(schliessen)
        spalte.addLayout(unten)

    def im_slicer_oeffnen(self, pfad: Path) -> str:
        from .gui_drucken import slicer_text
        text = (slicer_text(self.drucker, [pfad]) if self.drucker is not None
                else tx("druckauftrag.ergebnis.kein_drucker"))
        self.label_meldung.setText(f"{Path(pfad).name}: {text}")
        return text

    def ordner_oeffnen(self) -> str | None:
        fehler = drucken.ordner_oeffnen(self.ordner)
        self.label_meldung.setText(fehler or tx("druckauftrag.ergebnis.ordner_geoeffnet", ordner=self.ordner))
        return fehler


def ergebnis_zeigen(parent: QWidget, ordner: Path, erg: st.Ergebnis) -> ErgebnisFenster | None:
    """Dateiliste nach dem Druckauftrag zeigen (nicht modal); ohne geschriebene Dateien nichts."""
    if not erg.pfade:
        return None
    fenster = ErgebnisFenster(ordner, erg, erg.drucker, parent)
    fenster.setAttribute(Qt.WA_DeleteOnClose)
    parent.ergebnis_fenster = fenster
    fenster.show()
    return fenster
