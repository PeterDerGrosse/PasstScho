# SPDX-License-Identifier: GPL-3.0-or-later
"""Einsätze in der linken Leiste des Designers (Block 146, Entwurf docs/ui-entwurf/block146 Abschnitt 4).

`EinsatzLeiste` ist die Seite „Einsätze“ unter dem Umschalter „Werkzeuge | Einsätze“: Suche, Filter (`fl.EINSATZ`,
mit Bauart), die Einsätze aus dem Ordner `Einsätze/` und unten „Öffnen“. Die Zeilen folgen dem Reiter Bibliotheken ›
Einsätze, aber schmal: Bild 48 × 32, Name (gekürzt, der volle steht in der Vorschau-Karte), Maße (Gridfinity in
Einheiten, flach in mm) und darunter das Abzeichen „GF“ oder „Flach“ mit der Zahl der Werkzeuge. Der gerade im
Designer offene Einsatz ist blau hinterlegt (`offen_setzen`), die Auswahl grau.

Doppelklick, Enter und „Öffnen“ senden `oeffnen_angefordert(pfad)`; die Rückfrage bei ungespeicherten Änderungen
stellt der Designer (`EinsatzAnsicht.einsatz_aus_leiste`).

Gelesen wird der Ordner über `filter.einsaetze_gelesen`, also nur neu, wenn sich darin eine Datei geändert hat.
`nachziehen` (beim Zeigen und nach dem Speichern) kostet sonst nur einen Blick auf die Dateiliste.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QModelIndex, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QFont, QFontMetrics, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QStackedWidget, QStyle, QStyledItemDelegate,
                               QStyleOptionViewItem, QVBoxLayout, QWidget)

from . import ablage as ab
from . import einsatzmodell as em
from . import filter as fl
from . import suche
from .gui_einsaetze import anzahl_text, bauart_kennzeichen, ist_flach, masse_text
from .gui_filter import FilterKnopf
from .gui_tags import tag_vorschlaege
from .gui_vorschaukarte import LISTENBILD, EinsatzBilder, VorschauKarte, einsatz_vorschau
from .sprache import tx
from .stil import SCHRIFT, farbe

ROLLE_KENNUNG = Qt.UserRole + 50
ROLLE_OFFEN = Qt.UserRole + 51         # True beim Einsatz, der gerade im Designer offen ist
ROLLE_ZEILEN = Qt.UserRole + 52        # (Name, Maße, Abzeichen, Werkzeuge, flach)

RAND = 6                               # Polster der Zeile
ABSTAND_BILD = 8                       # zwischen Bild und Text


class EinsatzZeile(QStyledItemDelegate):
    """Zeichnet eine Zeile der Einsätze (Entwurf .er): Bild, Name fett, Maße gedämpft, Abzeichen und Werkzeuge. Der
    offene Einsatz bekommt den Grund des aktiven Reiters (blau), die Auswahl den Grund beim Überfahren."""

    def __init__(self, liste: QListWidget, bild: Callable[[QModelIndex, QSize, float], object]) -> None:
        super().__init__(liste)
        self.liste = liste
        self.bild = bild

    def _schriften(self, basis: QFont) -> tuple[QFont, QFont, QFont]:
        name = QFont(basis)
        name.setPixelSize(SCHRIFT["normal"])
        name.setWeight(QFont.DemiBold)
        klein = QFont(basis)
        klein.setPixelSize(SCHRIFT["mini"])
        abzeichen = QFont(basis)
        abzeichen.setPixelSize(SCHRIFT["mini"] - 1)
        abzeichen.setWeight(QFont.DemiBold)
        return name, klein, abzeichen

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        name, klein, abzeichen = self._schriften(option.font)
        hoch = (QFontMetrics(name).height() + 1 + QFontMetrics(klein).height() + 3
                + QFontMetrics(abzeichen).height() + 4)
        return QSize(max(0, self.liste.viewport().width()), max(LISTENBILD.height() + 4, hoch) + 2 * RAND)

    def paint(self, p: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        zeilen = index.data(ROLLE_ZEILEN)
        if not zeilen:
            super().paint(p, option, index)
            return
        name_text, masse, kennzeichen, werkzeuge, flach = zeilen
        r = QRectF(option.rect).adjusted(0.5, 1.5, -0.5, -1.5)
        p.save()
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            gewaehlt = bool(option.state & QStyle.State_Selected)
            ueber = bool(option.state & QStyle.State_MouseOver)
            if index.data(ROLLE_OFFEN):
                p.setPen(QPen(farbe("nav_an_rand"), 1))
                p.setBrush(farbe("nav_an_grund"))
                p.drawRoundedRect(r, 8, 8)
                if gewaehlt:                                # offen und gewählt: Rand etwas kräftiger
                    p.setPen(QPen(farbe("akzent"), 1))
                    p.setBrush(Qt.NoBrush)
                    p.drawRoundedRect(r, 8, 8)
            elif gewaehlt or ueber:
                p.setPen(Qt.NoPen)
                p.setBrush(farbe("karte_hover"))
                p.drawRoundedRect(r, 8, 8)
            # Bild 48 × 32, oben bündig mit dem Namen
            x = r.left() + RAND
            y = r.top() + RAND
            pix = self.bild(index, LISTENBILD, self.liste.devicePixelRatioF())
            if pix is not None and not pix.isNull():
                p.drawPixmap(int(x), int(y + 2), pix)
            links = x + LISTENBILD.width() + ABSTAND_BILD
            breite = max(10.0, r.right() - RAND - links)
            f_name, f_klein, f_abz = self._schriften(option.font)
            fm = QFontMetrics(f_name)
            p.setFont(f_name)
            p.setPen(farbe("text"))
            p.drawText(QRectF(links, y, breite, fm.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(name_text, Qt.ElideRight, int(breite)))
            y += fm.height() + 1
            fk = QFontMetrics(f_klein)
            p.setFont(f_klein)
            p.setPen(farbe("text_gedaempft"))
            p.drawText(QRectF(links, y, breite, fk.height()), Qt.AlignLeft | Qt.AlignVCenter,
                       fk.elidedText(masse, Qt.ElideRight, int(breite)))
            y += fk.height() + 3
            # Abzeichen „Flach“ (Farbe der Kategorien) oder „GF“ (Linkfarbe), daneben die Werkzeuge
            fa = QFontMetrics(f_abz)
            ab_b = fa.horizontalAdvance(kennzeichen) + 12
            ab_h = fa.height() + 4
            kasten = QRectF(links, y, ab_b, ab_h)
            p.setFont(f_abz)
            p.setPen(QPen(farbe("kategorie") if flach else farbe("rahmen_feld"), 1))
            p.setBrush(farbe("karte_hover"))
            p.drawRoundedRect(kasten.adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)
            p.setPen(farbe("kategorie") if flach else farbe("link"))
            p.drawText(kasten, Qt.AlignCenter, kennzeichen)
            rest = breite - ab_b - 6
            if rest > 10:
                p.setFont(f_klein)
                p.setPen(farbe("text_gedaempft"))
                p.drawText(QRectF(links + ab_b + 6, y, rest, ab_h), Qt.AlignLeft | Qt.AlignVCenter,
                           fk.elidedText(werkzeuge, Qt.ElideRight, int(rest)))
        finally:
            p.restore()


class EinsatzLeiste(QWidget):
    """Seite „Einsätze“ der linken Leiste im Designer; siehe Modulkopf. Der Designer setzt `ablage_quelle`,
    `eintraege_quelle` und den offenen Pfad, das Hauptfenster die gemeinsamen `bilder`."""

    oeffnen_angefordert = Signal(str)       # Pfad der JSON

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ablage_quelle: Callable[[], ab.Ablage | None] = lambda: None
        self.eintraege_quelle: Callable[[], dict] = dict
        self.bilder = EinsatzBilder(lambda: self.eintraege_quelle())
        self.offen: Path | None = None
        self._offen_norm: str | None = None         # normalisiert, einmal je offen_setzen
        self._norm: dict[str, str] = {}             # Pfad der Zeile → normalisiert (resolve greift auf die Platte)
        self.veraltet = False                       # Bibliothek geändert, solange die Seite verdeckt war
        self.dateien: list[ab.Datei] = []
        self.treffer: dict[str, str] = {}
        self._gelesen: object = None            # die Liste aus `einsaetze_gelesen` beim letzten Füllen
        self._einsaetze: dict[str, em.Einsatz] = {}

        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("einsatz.vorrat.einsaetze_suchen"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.setAccessibleName(tx("einsatz.vorrat.einsaetze_suche_zugang"))
        self.feld_suche.setMinimumWidth(60)
        self.feld_suche.textChanged.connect(lambda _t: self.fuellen())
        self.knopf_filter = FilterKnopf(fl.EINSATZ)       # Suche und Filter getrennt von der Werkzeugliste
        self.knopf_filter.geaendert.connect(self.fuellen)
        suchzeile = QHBoxLayout()
        suchzeile.setContentsMargins(0, 0, 0, 0)
        suchzeile.setSpacing(6)
        suchzeile.addWidget(self.feld_suche, 1)
        suchzeile.addWidget(self.knopf_filter)
        spalte.addLayout(suchzeile)
        self.mitte = QStackedWidget()
        self.liste = QListWidget()
        self.liste.setObjectName("einsatzleiste")
        self.liste.setAccessibleName(tx("einsatz.vorrat.einsaetze_zugang"))
        self.liste.setToolTip(tx("einsatz.vorrat.einsaetze_liste_tipp"))
        self.liste.setSelectionMode(QAbstractItemView.SingleSelection)
        self.liste.setFrameShape(QFrame.NoFrame)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.liste.setMouseTracking(True)
        self.liste.setItemDelegate(EinsatzZeile(self.liste, self._bild))
        self.liste.itemDoubleClicked.connect(lambda item: self._oeffnen(item))
        self.liste.currentItemChanged.connect(lambda *_a: self._knopf_anpassen())
        self.karte = VorschauKarte(self.liste, self._karte_daten, seite="rechts")   # voller Name nach 1 s (S97)
        for taste in (Qt.Key_Return, Qt.Key_Enter):    # Enter auch vom Ziffernblock
            enter = QShortcut(QKeySequence(taste), self.liste, context=Qt.WidgetShortcut)
            enter.activated.connect(lambda: self._oeffnen(self.liste.currentItem()))
        self.mitte.addWidget(self.liste)
        self.label_leer = QLabel("")
        self.label_leer.setObjectName("leerhinweis")
        self.label_leer.setAlignment(Qt.AlignCenter)
        self.label_leer.setWordWrap(True)
        self.mitte.addWidget(self.label_leer)
        spalte.addWidget(self.mitte, 1)
        self.label_hinweis = QLabel(tx("einsatz.vorrat.doppelklick_oeffnet"))
        self.label_hinweis.setProperty("rolle", "gedaempft")
        self.label_hinweis.setWordWrap(True)
        spalte.addWidget(self.label_hinweis)
        self.knopf_oeffnen = QPushButton(tx("einsatz.vorrat.einsatz_oeffnen"))
        self.knopf_oeffnen.setToolTip(tx("einsatz.vorrat.einsatz_oeffnen_tipp"))
        self.knopf_oeffnen.clicked.connect(lambda: self._oeffnen(self.liste.currentItem()))
        spalte.addWidget(self.knopf_oeffnen)
        self._knopf_anpassen()

    # Daten

    @property
    def ablage(self) -> ab.Ablage | None:
        return self.ablage_quelle()

    def _lesen(self) -> list[ab.Datei]:
        return fl.einsaetze_gelesen(self.ablage) if self.ablage is not None else []

    def _einsatz(self, datei: ab.Datei) -> em.Einsatz:
        e = self._einsaetze.get(datei.kennung)
        if e is None:
            e = self._einsaetze[datei.kennung] = em.einsatz_aus_daten(datei.daten)
        return e

    def _bezuege(self) -> fl.Bezuege:
        """Bezüge für „nur unbenutzte“ und die Höhe (wie im Reiter Einsätze), erst beim ersten Bedarf gerechnet."""
        def hoehe(datei):
            e = self._einsatz(datei)
            return em.hoehe_fuer_taschen(e, em.taschen(e, self.eintraege_quelle())[0])
        return fl.Bezuege(bestand=lambda: fl.bestand_gelesen(self.ablage), hoehe=hoehe)

    def sichtbare(self) -> list[ab.Datei]:
        """Einsätze, die zu Suche und Filter passen, sortiert nach Name; füllt `treffer` mit dem Grund."""
        z = self.knopf_filter.zustand
        dateien = list(self.dateien)
        if z.aktiv:
            bezuege = self._bezuege()
            dateien = [d for d in dateien if fl.einsatz_passt(d, z, bezuege)]
        text = self.feld_suche.text()
        if suche.woerter(text):
            self.treffer = suche.einsaetze(dateien, self.eintraege_quelle(), text)
            dateien = [d for d in dateien if d.kennung in self.treffer]
        else:
            self.treffer = {}
        return sorted(dateien, key=lambda d: (d.name.casefold(), d.kennung))

    def zeilen(self, datei: ab.Datei) -> tuple[str, str, str, str, bool]:
        """(Name, Maße, Abzeichen, Werkzeuge, flach) einer Zeile."""
        e = self._einsatz(datei)
        flach = ist_flach(e, datei.daten)
        try:
            masse = masse_text(e, self.eintraege_quelle(), datei.daten)
        except (ValueError, KeyError, TypeError):
            masse = ""
        return datei.name, masse, bauart_kennzeichen(flach), anzahl_text(len(e.werkzeuge)), flach

    # Füllen

    def fuellen(self) -> None:
        """Ordner lesen (nur nach einer Änderung neu) und die Liste aufbauen; Auswahl und Bildlauf bleiben."""
        gelesen = self._lesen()
        self.veraltet = False
        if gelesen is not self._gelesen:
            self._einsaetze.clear()
            self._norm.clear()
            self.bilder.pruefen()                   # Ordner neu gelesen: Stände der Bilder neu prüfen
        self._gelesen = gelesen
        self.dateien = list(gelesen)
        kennung = self.gewaehlte_kennung()
        scroll = self.liste.verticalScrollBar().value()
        self.knopf_filter.werte_setzen(tags=tag_vorschlaege(suche.datei_tags(d) for d in self.dateien))
        sichtbar = self.sichtbare()
        self.liste.blockSignals(True)
        try:
            self.liste.clear()
            for datei in sichtbar:
                item = QListWidgetItem(datei.name)
                item.setData(ROLLE_KENNUNG, datei.kennung)
                item.setData(ROLLE_ZEILEN, self.zeilen(datei))
                item.setData(ROLLE_OFFEN, self._ist_offen(datei))
                self.liste.addItem(item)
                if datei.kennung == kennung:
                    self.liste.setCurrentItem(item)
        finally:
            self.liste.blockSignals(False)
        self.liste.verticalScrollBar().setValue(scroll)
        n = len(self.dateien)
        self.label_leer.setText(tx("einsaetze.liste.kein_treffer") if n else tx("einsatz.vorrat.keine_einsaetze"))
        self.mitte.setCurrentWidget(self.liste if sichtbar else self.label_leer)
        anzahl = tx("einsaetze.liste.anzahl", n=n)
        if len(sichtbar) != n:
            anzahl = tx("einsaetze.liste.gefiltert", gezeigt=len(sichtbar), gesamt=anzahl)
        self.knopf_filter.ergebnis_setzen(anzahl)
        self._knopf_anpassen()

    def nachziehen(self) -> None:
        """Beim Zeigen und nach dem Speichern: neu füllen, wenn sich der Ordner geändert hat, sonst nur die
        Markierung des offenen Einsatzes."""
        if self._lesen() is not self._gelesen:
            self.fuellen()
        else:
            self._markieren()

    @staticmethod
    def _normalisieren(pfad: Path) -> str:
        try:
            return os.path.normcase(str(Path(pfad).resolve()))
        except OSError:
            return os.path.normcase(str(pfad))

    def _ist_offen(self, datei: ab.Datei) -> bool:
        """Wie ab.gleicher_pfad, aber je Pfad nur einmal aufgelöst (die Suche füllt bei jedem Tastendruck)."""
        if self._offen_norm is None:
            return False
        schluessel = str(datei.pfad)
        norm = self._norm.get(schluessel)
        if norm is None:
            norm = self._norm[schluessel] = self._normalisieren(datei.pfad)
        return norm == self._offen_norm

    def offen_setzen(self, pfad: Path | None) -> None:
        """Den im Designer offenen Einsatz markieren (None: neuer, ungespeicherter)."""
        pfad = Path(pfad) if pfad is not None else None
        if pfad == self.offen:
            return
        self.offen = pfad
        self._offen_norm = self._normalisieren(pfad) if pfad is not None else None
        self._markieren()

    def _markieren(self) -> None:
        for i in range(self.liste.count()):
            item = self.liste.item(i)
            datei = self._datei(item.data(ROLLE_KENNUNG))
            offen = datei is not None and self._ist_offen(datei)
            if bool(item.data(ROLLE_OFFEN)) != offen:
                item.setData(ROLLE_OFFEN, offen)

    def offene_kennung(self) -> str | None:
        """Kennung der markierten (offenen) Zeile, für Tests und Prüfbilder."""
        for i in range(self.liste.count()):
            if self.liste.item(i).data(ROLLE_OFFEN):
                return self.liste.item(i).data(ROLLE_KENNUNG)
        return None

    def farben_neu(self) -> None:
        """Farbmodus gewechselt: Bilder und Zeilen neu zeichnen."""
        self.liste.viewport().update()

    # Auswahl und Öffnen

    def _datei(self, kennung: str | None) -> ab.Datei | None:
        if kennung is None:
            return None
        return next((d for d in self.dateien if d.kennung == kennung), None)

    def gewaehlte_kennung(self) -> str | None:
        item = self.liste.currentItem()
        return item.data(ROLLE_KENNUNG) if item is not None else None

    def waehlen(self, kennung: str) -> bool:
        for i in range(self.liste.count()):
            if self.liste.item(i).data(ROLLE_KENNUNG) == kennung:
                self.liste.setCurrentRow(i)
                return True
        return False

    def kennungen(self) -> list[str]:
        """Kennungen der sichtbaren Zeilen in ihrer Reihenfolge."""
        return [self.liste.item(i).data(ROLLE_KENNUNG) for i in range(self.liste.count())]

    def _knopf_anpassen(self) -> None:
        self.knopf_oeffnen.setEnabled(self.liste.currentItem() is not None)

    def _oeffnen(self, item: QListWidgetItem | None) -> bool:
        datei = self._datei(item.data(ROLLE_KENNUNG)) if item is not None else None
        if datei is None:
            return False
        self.oeffnen_angefordert.emit(str(datei.pfad))
        return True

    def doppelklick(self, kennung: str) -> bool:
        """Wie ein Doppelklick auf die Zeile (Tests)."""
        if not self.waehlen(kennung):
            return False
        item = self.liste.currentItem()
        self.liste.itemDoubleClicked.emit(item)
        return True

    # Bilder und Karte

    def _bild(self, index: QModelIndex, groesse: QSize, dpr: float):
        datei = self._datei(index.data(ROLLE_KENNUNG))
        if datei is None:
            return None
        return self.bilder.klein(datei, groesse, dpr, self.liste.viewport().update)

    def _karte_daten(self, index):
        datei = self._datei(index.data(ROLLE_KENNUNG))
        if datei is None:
            return None
        return einsatz_vorschau(datei, self.eintraege_quelle(), self.bilder, self.treffer.get(datei.kennung, ""))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.nachziehen()
