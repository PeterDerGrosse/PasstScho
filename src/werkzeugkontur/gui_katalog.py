# SPDX-License-Identifier: GPL-3.0-or-later
"""Katalogfenster der Bibliothek (Lastenheft der Suite S17, S17a, S19).

Kataloge laden und entfernen, Tabelle mit Filter nach Hersteller und Freitext, den gewählten
Katalogeintrag mit dem in der Bibliothek gewählten Werkzeug verknüpfen oder die Verknüpfung
lösen. „Als CSV speichern …“ schreibt die Katalogdaten der eigenen Werkzeuge als wieder ladbare
Katalogdatei. Das Fenster ist nicht modal: daneben bleibt die Bibliothek bedienbar. Die Kataloge
selbst und die Änderungen (mit Verlauf) liegen in der BibliothekAnsicht.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .katalog import KatalogEintrag, Kataloge, filtern, hersteller_liste
from .katalogliste import eigene_katalogzeilen, katalog_schreiben
from .sprache import tx


def spalten() -> list[str]:
    """Spaltenköpfe der Tabelle in der Sprache der Oberfläche."""
    return [tx("katalog.tabelle.spalte.hersteller"), tx("katalog.tabelle.spalte.artikelnummer"),
            tx("katalog.tabelle.spalte.bezeichnung"), tx("katalog.tabelle.spalte.groesse"),
            tx("katalog.tabelle.spalte.katalog")]


class KatalogTabelle(QWidget):
    """Filter nach Hersteller und Freitext über alle geladenen Kataloge, darunter die Tabelle (S17)."""

    auswahl_geaendert = Signal()
    doppelklick = Signal()
    gefuellt = Signal()

    def __init__(self, kataloge: Kataloge) -> None:
        super().__init__()
        self.kataloge = kataloge
        self.zeilen: list[KatalogEintrag] = []
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(12)
        filterzeile = QHBoxLayout()
        filterzeile.setSpacing(12)
        self.auswahl_hersteller = QComboBox()
        self.auswahl_hersteller.setMinimumWidth(200)
        self.auswahl_hersteller.setAccessibleName(tx("katalog.tabelle.hersteller_zugang"))
        self.auswahl_hersteller.currentIndexChanged.connect(lambda _i: self._tabelle_fuellen())
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("katalog.tabelle.suche_platzhalter"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.textChanged.connect(lambda _t: self._tabelle_fuellen())
        filterzeile.addWidget(self.auswahl_hersteller)
        filterzeile.addWidget(self.feld_suche, 1)
        spalte.addLayout(filterzeile)

        koepfe = spalten()
        self.tabelle = QTableWidget(0, len(koepfe))
        self.tabelle.setObjectName("katalogtabelle")
        self.tabelle.setHorizontalHeaderLabels(koepfe)
        self.tabelle.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabelle.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabelle.verticalHeader().hide()
        self.tabelle.setShowGrid(False)
        self.tabelle.setAlternatingRowColors(False)
        kopfzeile = self.tabelle.horizontalHeader()
        kopfzeile.setSectionResizeMode(QHeaderView.Interactive)
        kopfzeile.setSectionResizeMode(2, QHeaderView.Stretch)
        kopfzeile.setHighlightSections(False)
        for i, breite in enumerate((130, 140, 0, 100, 120)):
            if breite:
                self.tabelle.setColumnWidth(i, breite)
        self.tabelle.itemSelectionChanged.connect(self.auswahl_geaendert.emit)
        self.tabelle.itemDoubleClicked.connect(lambda _i: self.doppelklick.emit())
        spalte.addWidget(self.tabelle, 1)

    def fuellen(self) -> None:
        """Herstellerfilter und Tabelle neu aufbauen; der gewählte Hersteller bleibt, solange es ihn gibt."""
        wert = self.auswahl_hersteller.currentData()
        self.auswahl_hersteller.blockSignals(True)
        self.auswahl_hersteller.clear()
        self.auswahl_hersteller.addItem(tx("katalog.tabelle.alle_hersteller"), None)
        for h in hersteller_liste([e for _k, e in self.kataloge.alle_eintraege]):
            self.auswahl_hersteller.addItem(h, h)
        i = self.auswahl_hersteller.findData(wert) if wert is not None else 0
        self.auswahl_hersteller.setCurrentIndex(max(0, i))
        self.auswahl_hersteller.blockSignals(False)
        self._tabelle_fuellen()

    def _tabelle_fuellen(self) -> None:
        hersteller = self.auswahl_hersteller.currentData()
        text = self.feld_suche.text()
        self.zeilen = []
        namen: list[str] = []
        for k in self.kataloge.kataloge:
            for e in filtern(k.eintraege, hersteller, text):
                self.zeilen.append(e)
                namen.append(k.name)
        self.tabelle.setSortingEnabled(False)
        self.tabelle.setRowCount(len(self.zeilen))
        for zeile, (e, katalog) in enumerate(zip(self.zeilen, namen)):
            for spalte, wert in enumerate((e.hersteller, e.artikelnummer, e.bezeichnung, e.groesse, katalog)):
                item = QTableWidgetItem(wert)
                if spalte == 0:
                    item.setData(Qt.UserRole, zeile)
                self.tabelle.setItem(zeile, spalte, item)
        self.tabelle.setSortingEnabled(True)
        self.gefuellt.emit()

    def gewaehlter_eintrag(self) -> KatalogEintrag | None:
        zeilen = self.tabelle.selectionModel().selectedRows()
        if not zeilen:
            return None
        item = self.tabelle.item(zeilen[0].row(), 0)
        return None if item is None else self.zeilen[item.data(Qt.UserRole)]

    def zeile_waehlen(self, artikelnummer: str) -> bool:
        """Tabellenzeile nach Artikelnummer wählen (für Tests und Tastatur)."""
        for zeile in range(self.tabelle.rowCount()):
            if self.tabelle.item(zeile, 1).text() == artikelnummer:
                self.tabelle.selectRow(zeile)
                return True
        return False


class KatalogDialog(QDialog):
    def __init__(self, ansicht) -> None:
        super().__init__(ansicht)
        self.ansicht = ansicht
        self.setWindowTitle(tx("katalog.dialog.titel"))
        self.setModal(False)
        self.resize(900, 640)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(12)

        kopf = QLabel(tx("katalog.dialog.geladene"))
        kopf.setProperty("rolle", "ueberschrift")
        spalte.addWidget(kopf)
        zeile = QHBoxLayout()
        zeile.setSpacing(12)
        self.liste_kataloge = QListWidget()
        self.liste_kataloge.setObjectName("kategorienliste")
        self.liste_kataloge.setMaximumHeight(110)
        self.liste_kataloge.currentRowChanged.connect(lambda _z: self._knoepfe_anpassen())
        zeile.addWidget(self.liste_kataloge, 1)
        knoepfe = QVBoxLayout()
        knoepfe.setSpacing(8)
        self.knopf_laden = QPushButton(tx("katalog.dialog.laden"))
        self.knopf_laden.setToolTip(tx("katalog.dialog.laden_tipp"))
        self.knopf_laden.clicked.connect(self.laden_dialog)
        self.knopf_entfernen = QPushButton(tx("katalog.dialog.entfernen"))
        self.knopf_entfernen.setToolTip(tx("katalog.dialog.entfernen_tipp"))
        self.knopf_entfernen.clicked.connect(self.entfernen)
        self.knopf_speichern = QPushButton(tx("katalog.dialog.speichern"))
        self.knopf_speichern.setToolTip(tx("katalog.dialog.speichern_tipp"))
        self.knopf_speichern.clicked.connect(self.speichern_dialog)
        knoepfe.addWidget(self.knopf_laden)
        knoepfe.addWidget(self.knopf_entfernen)
        knoepfe.addWidget(self.knopf_speichern)
        knoepfe.addStretch(1)
        zeile.addLayout(knoepfe)
        spalte.addLayout(zeile)
        self.label_meldungen = QLabel("")
        self.label_meldungen.setProperty("rolle", "warnung")
        self.label_meldungen.setWordWrap(True)
        self.label_meldungen.setTextInteractionFlags(Qt.TextSelectableByMouse)
        spalte.addWidget(self.label_meldungen)

        self.katalogtabelle = KatalogTabelle(ansicht.kataloge)
        self.katalogtabelle.auswahl_geaendert.connect(self._knoepfe_anpassen)
        self.katalogtabelle.doppelklick.connect(self.verknuepfen)
        self.katalogtabelle.gefuellt.connect(self._ziel_anzeigen)
        self.auswahl_hersteller = self.katalogtabelle.auswahl_hersteller
        self.feld_suche = self.katalogtabelle.feld_suche
        self.tabelle = self.katalogtabelle.tabelle
        spalte.addWidget(self.katalogtabelle, 1)

        self.label_ziel = QLabel("")
        self.label_ziel.setProperty("rolle", "hell")
        self.label_ziel.setWordWrap(True)
        spalte.addWidget(self.label_ziel)
        unten = QHBoxLayout()
        unten.setSpacing(12)
        self.knopf_verknuepfen = QPushButton(tx("katalog.dialog.verknuepfen"))
        self.knopf_verknuepfen.setProperty("rolle", "akzent")
        self.knopf_verknuepfen.setToolTip(tx("katalog.dialog.verknuepfen_tipp"))
        self.knopf_verknuepfen.clicked.connect(self.verknuepfen)
        self.knopf_loesen = QPushButton(tx("katalog.dialog.loesen"))
        self.knopf_loesen.clicked.connect(self.loesen)
        schliessen = QPushButton(tx("katalog.dialog.schliessen"))
        schliessen.clicked.connect(self.close)
        unten.addWidget(self.knopf_verknuepfen)
        unten.addWidget(self.knopf_loesen)
        unten.addStretch(1)
        unten.addWidget(schliessen)
        spalte.addLayout(unten)
        ansicht.auswahl_geaendert.connect(self._ziel_anzeigen)
        self.fuellen()

    # Anzeige

    def fuellen(self) -> None:
        """Katalogliste, Meldungen, Herstellerfilter und Tabelle aus dem Stand der Ansicht."""
        kataloge = self.ansicht.kataloge.kataloge
        gewaehlt = self.gewaehlter_katalog()
        self.liste_kataloge.clear()
        for k in kataloge:
            item = QListWidgetItem(tx("katalog.dialog.katalog_zeile", name=k.name, n=len(k.eintraege)))
            item.setData(Qt.UserRole, str(k.pfad))
            item.setToolTip(str(k.pfad))
            self.liste_kataloge.addItem(item)
            if str(k.pfad) == gewaehlt:
                self.liste_kataloge.setCurrentItem(item)
        meldungen = list(self.ansicht.katalog_hinweise)
        for k in kataloge:
            meldungen += [tx("katalog.dialog.meldung", katalog=k.name, meldung=m) for m in k.meldungen]
        if len(meldungen) > 8:
            meldungen = meldungen[:8] + [tx("katalog.dialog.weitere", n=len(meldungen) - 8)]
        self.label_meldungen.setText("\n".join(meldungen))
        self.label_meldungen.setVisible(bool(meldungen))
        self.katalogtabelle.fuellen()

    def _ziel_anzeigen(self) -> None:
        e = self.ansicht.gewaehlt()
        if e is None:
            self.label_ziel.setText(tx("katalog.dialog.kein_werkzeug"))
        elif e.katalog is None:
            self.label_ziel.setText(tx("katalog.dialog.gewaehlt", name=e.name))
        else:
            k = e.katalog
            self.label_ziel.setText(tx("katalog.dialog.gewaehlt_verknuepft", name=e.name, hersteller=k.hersteller,
                                       artikelnummer=k.artikelnummer))
        self._knoepfe_anpassen()

    def _knoepfe_anpassen(self) -> None:
        e = self.ansicht.gewaehlt()
        self.knopf_entfernen.setEnabled(self.gewaehlter_katalog() is not None)
        self.knopf_verknuepfen.setEnabled(e is not None and self.gewaehlter_eintrag() is not None)
        self.knopf_loesen.setEnabled(e is not None and e.katalog is not None)

    def gewaehlter_katalog(self) -> str | None:
        item = self.liste_kataloge.currentItem()
        return None if item is None else item.data(Qt.UserRole)

    @property
    def zeilen(self) -> list[KatalogEintrag]:
        return self.katalogtabelle.zeilen

    def gewaehlter_eintrag(self) -> KatalogEintrag | None:
        return self.katalogtabelle.gewaehlter_eintrag()

    def zeile_waehlen(self, artikelnummer: str) -> bool:
        """Tabellenzeile nach Artikelnummer wählen (für Tests und Tastatur)."""
        return self.katalogtabelle.zeile_waehlen(artikelnummer)

    # Aktionen

    def laden_dialog(self) -> None:
        start = str(Path(self.ansicht.kataloge.pfade[-1]).parent) if self.ansicht.kataloge.pfade else ""
        pfad, _ = QFileDialog.getOpenFileName(self, tx("katalog.datei.laden_titel"), start, tx("katalog.datei.filter"))
        if pfad:
            self.laden(pfad)

    def laden(self, pfad: str | Path) -> bool:
        ok = self.ansicht.katalog_laden(pfad)
        self.fuellen()
        if not ok:
            self.label_meldungen.setText(self.ansicht.letzte_meldung)
            self.label_meldungen.setVisible(True)
        return ok

    def speichern_dialog(self) -> None:
        bib = self.ansicht.bib
        name = tx("katalog.datei.eigene") + ".csv"
        start = bib.ordner.parent / name if bib is not None else Path(name)
        pfad, _ = QFileDialog.getSaveFileName(self, tx("katalog.datei.speichern_titel"), str(start),
                                              tx("katalog.datei.filter_speichern"))
        if pfad:
            self.speichern(pfad)

    def speichern(self, pfad: str | Path) -> bool:
        """Katalogdaten der eigenen Werkzeuge als CSV im Format S17a (S19); Meldung in der Statuszeile."""
        bib = self.ansicht.bib
        if bib is None:
            self.ansicht._melden(tx("katalog.meldung.keine_bibliothek"))
            return False
        zeilen, fehlend = eigene_katalogzeilen(bib.eintraege.values())
        try:
            katalog_schreiben(pfad, zeilen)
        except OSError as fehler:
            self.ansicht._melden(tx("katalog.meldung.nicht_gespeichert", fehler=fehler))
            return False
        hinweis = tx("katalog.meldung.fehlend", n=fehlend) if fehlend else ""
        self.ansicht._melden(tx("katalog.meldung.gespeichert", datei=Path(pfad).name,
                                zeilen=tx("katalog.meldung.zeilen", n=len(zeilen)), fehlend=hinweis))
        return True

    def entfernen(self) -> None:
        pfad = self.gewaehlter_katalog()
        if pfad is not None:
            self.ansicht.katalog_entfernen(pfad)
            self.fuellen()

    def verknuepfen(self) -> bool:
        e, k = self.ansicht.gewaehlt(), self.gewaehlter_eintrag()
        if e is None or k is None:
            return False
        ok = self.ansicht.katalog_verknuepfen(e.kennung, k)
        self._ziel_anzeigen()
        return ok

    def loesen(self) -> bool:
        e = self.ansicht.gewaehlt()
        ok = e is not None and self.ansicht.verknuepfung_loesen(e.kennung)
        self._ziel_anzeigen()
        return ok
