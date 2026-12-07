# SPDX-License-Identifier: GPL-3.0-or-later
"""Arbeitsbereich Bibliothek (Lastenheft der Suite S11 bis S13, S16, S17, S61, S70).

Oben Suche, Kategorie-Filter, Umschalter Kacheln/Liste, Katalog und Listen-Dialog, in der Mitte
die Einträge als Kacheln oder Liste, rechts die Daten des gewählten Eintrags zum Bearbeiten.
Jede Änderung geht sofort auf die Platte (bibliothek.py) und landet als Schritt im eigenen
Verlauf. Ausnahme sind die Detailfelder (Block 108): Name, Kategorie, Höhe, Katalog und Tags sammeln sich in
einem Entwurf und gehen erst mit „Speichern“ (Strg+S) in einem Schritt auf die Platte. Die Schritte merken sich nur Kennungen und Namen, keine Objekte: nach dem Neuladen
der Bibliothek greifen sie so weiter auf die richtigen Einträge.
"""

from __future__ import annotations

import copy
import html
import json
import re
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Callable

import numpy as np
from PySide6.QtCore import QItemSelectionModel, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from . import gui_exportdialog
from . import sprache
from . import suche
from .ablage import Ablage
from .anzeigetexte import Texte, saetze
from .bezuege import Fundzeile
from .bausteine import Gruppe, Inspektor, KurzLabel, feldzeile
from .bibliothek import (
    DATEI_BILD,
    DATEI_WERKZEUG,
    DREHUNG_HINWEIS_GRAD,
    LISTEN,
    LISTENNAMEN,
    OHNE_KATEGORIE,
    erfassung_uebernehmen,
    kategorie_anzeige,
    kategorie_aus_anzeige,
    TAG_NEU,
    TAG_NICHT_VERWENDEN,
    Bibliothek,
    BibliotheksFehler,
    Eintrag,
    Katalogdaten,
    angleichen,
    bild_fuer_ueberlagerung,
    katalog_zusammenfuehren,
    name_aus_katalog,
    tag_schluessel,
    tags_bereinigen,
)
from .gui_auswahl import Auswahlfeld
from . import gui_kontextmenue as km
from .gui_reiterleiste import Reiterleiste, aktion
from . import filter as fl
from .gui_filter import FilterKnopf
from .gui_tags import TagEditor, chip_farben
from .gui_vorschaukarte import VorschauKarte, WerkzeugBilder, werkzeug_vorschau
from .katalog import KatalogEintrag, KatalogFehler, Kataloge
from .katalogliste import Katalogliste, artikelnummern_mit_gespeicherten
from .katalogliste import listenwerte as katalog_listenwerte
from .geometrie import kontur_abtasten
from .sprache import tx
from .stil import farbe, symbol
from .verlauf import Schritt, Verlauf

ROLLE_KENNUNG = Qt.UserRole + 10
ROLLE_MASSE = Qt.UserRole + 11
ROLLE_KATEGORIE = Qt.UserRole + 12
ROLLE_VORSCHAU = Qt.UserRole + 13
ROLLE_KOPF = Qt.UserRole + 14        # Zwischenüberschrift in der Liste (Gruppe „Diese Sitzung“, S77)
ROLLE_CHIPS = Qt.UserRole + 15       # Chips des Werkzeugs: abgeleitetes „neu“ und Tags (S11a, S11b)
ROLLE_GRAU = Qt.UserRole + 16        # „nicht mehr verwenden“: ausgegraut zeichnen (S11b)

MERK_KONTUR = "bibliothek.kontur"   # Schlüssel im Merker des Export-Dialogs
SITZUNG_TITEL = "Diese Sitzung"     # deutsch, für gui_einsatz.py und Tests; Anzeige: sitzung_titel() (Block 123)


def sitzung_titel() -> str:
    """Überschrift der Gruppe „Diese Sitzung“ (S77) in der aktiven Sprache."""
    return tx("bibliothek.kopf.sitzung")


def weitere_titel() -> str:
    return tx("bibliothek.kopf.weitere")


# Felder der Katalogdaten (S17): Schlüssel in Katalogdaten und Beschriftung. Die Konstante bleibt deutsch für gui.py;
# die Anzeige nimmt katalogfelder() (Block 123)
KATALOGFELDER = (("hersteller", "Hersteller"), ("artikelnummer", "Artikelnummer"),
                 ("bezeichnung", "Bezeichnung"), ("groesse", "Größe"))


def katalogfelder() -> tuple[tuple[str, str], ...]:
    """Wie KATALOGFELDER, Beschriftungen in der aktiven Sprache."""
    return (("hersteller", tx("bibliothek.feld.hersteller")), ("artikelnummer", tx("bibliothek.feld.artikelnummer")),
            ("bezeichnung", tx("bibliothek.feld.bezeichnung")), ("groesse", tx("bibliothek.feld.groesse")))


# Fragetext „Neuen … anlegen?“ je Katalogfeld mit Liste (Block 87, S83)
# Detailfelder mit Speichern (Block 108): Feld des Entwurfs und Name in Meldungen
ENTWURF_FELDER = Texte({"name": lambda: tx("bibliothek.feld.name"),
                        "kategorie": lambda: tx("bibliothek.feld.kategorie"),
                        "hoehe_mm": lambda: tx("bibliothek.feld.hoehe"),
                        "hersteller": lambda: tx("bibliothek.feld.hersteller"),
                        "artikelnummer": lambda: tx("bibliothek.feld.artikelnummer"),
                        "bezeichnung": lambda: tx("bibliothek.feld.bezeichnung"),
                        "groesse": lambda: tx("bibliothek.feld.groesse"),
                        "tags": lambda: tx("bibliothek.feld.tags")})
GEAENDERT_ZEICHEN = " •"             # hinter der Beschriftung eines geänderten, ungespeicherten Felds
BILD_HOEHE = 120                     # Foto und Kontur nebeneinander im Inspektor (Block 115)


def leer_text() -> str:
    return tx("bibliothek.leer.bibliothek")


def leer_html() -> str:
    """Leere Bibliothek als Rich Text mit Link auf „Erste Schritte“ in der Hilfe (Block 133, S103)."""
    from . import gui_hilfe
    text = html.escape(leer_text()).replace("\n", "<br>")
    return f"{text}<br><br>{gui_hilfe.link_html(tx('hilfe.leer.erste_schritte'), gui_hilfe.ERSTE_SCHRITTE)}"


def _zahl(wert: float, stellen: int = 1) -> str:
    return sprache.zahl(wert, stellen)


def masse_text(e: Eintrag) -> str:
    laenge, breite = e.masse
    return f"{_zahl(laenge)} × {_zahl(breite)} mm"


def standard_text(e: Eintrag) -> str:
    """Kurzer Hinweis auf den Standard eines Eintrags (S38) für den Detailbereich."""
    if not e.hat_standard:
        return tx("bibliothek.standard.keiner")
    namen = (lambda n: tx("bibliothek.standard.formen", n=n), lambda n: tx("bibliothek.standard.schnittlinien", n=n),
             lambda n: tx("bibliothek.standard.zonen", n=n), lambda n: tx("bibliothek.standard.beschriftungen", n=n))
    anzahl = (*e.standard_anzahl, e.standard_beschriftungen)
    teile = [text(n) for n, text in zip(anzahl, namen) if n]
    return tx("bibliothek.standard.text", liste=tx("befunde.trenner").join(teile))


def passt(e: Eintrag, suchtext: str, kategorie: str | None) -> bool:
    """Kategorie (None: alle) und Suche (S11, S49, S11a): jedes Wort muss in Name, Kategorie, Hersteller,
    Artikelnummer, Bezeichnung, Größe oder einem Tag vorkommen, ohne Groß- und Kleinschreibung. Tags und die übrigen
    Kriterien prüft der Filter (S98, `filter.py`)."""
    if kategorie is not None and e.kategorie != kategorie:
        return False
    return suche.treffer(suche.Knoten(suche.werkzeug_felder(e), e.name), suchtext) is not None


def _datum(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return iso


def qbild(bgra: np.ndarray) -> QImage:
    """BGRA-Bild (numpy, 8 bit) als eigenständiges QImage mit Alphakanal."""
    daten = np.ascontiguousarray(bgra)
    hoehe, breite = daten.shape[:2]
    return QImage(daten.data, breite, hoehe, daten.strides[0], QImage.Format_ARGB32).copy()


def _bild_einpassen(p: QPainter, pix: QPixmap | None, ziel: QRectF) -> None:
    """Pixmap mittig und unverzerrt in das Rechteck zeichnen."""
    if pix is None or pix.isNull():
        return
    b, h = pix.width() / pix.devicePixelRatio(), pix.height() / pix.devicePixelRatio()
    s = min(ziel.width() / b, ziel.height() / h)
    rect = QRectF(0, 0, b * s, h * s)
    rect.moveCenter(ziel.center())
    p.drawPixmap(rect, pix, QRectF(pix.rect()))


def linie_zeichnen(p: QPainter, pfad: QPainterPath, breite: float) -> None:
    """Linienebene (Block 144) in Lime auf dünnem dunklem Saum, wie in der Erfassung."""
    p.save()
    p.setBrush(Qt.NoBrush)
    for farb, b in ((QColor("#1b2600"), breite + 1.6), (farbe("linie"), breite)):
        stift = QPen(farb, b)
        stift.setJoinStyle(Qt.RoundJoin)
        p.setPen(stift)
        p.drawPath(pfad)
    p.restore()


def linie_auf_bild(pix: QPixmap, e: Eintrag, lage) -> QPixmap:
    """Linie des Eintrags auf das freigestellte Bild (Lage `lage` wie `bild_fuer_ueberlagerung`) malen; Strich etwa
    0,8 mm breit (in der Kachel sonst kaum zu sehen). Ohne Linie das Bild unverändert."""
    if e.linie is None or pix.isNull():
        return pix
    punkte = kontur_abtasten(e.linie.kontur)
    if len(punkte) < 2:
        return pix
    s = lage.px_pro_mm
    hoehe = pix.height()
    pfad = QPainterPath()
    for i, (x, y) in enumerate(punkte):
        pt = QPointF((x - lage.links_mm) * s, hoehe - (y - lage.unten_mm) * s)
        pfad.moveTo(pt) if i == 0 else pfad.lineTo(pt)
    pfad.closeSubpath()
    neu = QPixmap(pix)
    p = QPainter(neu)
    p.setRenderHint(QPainter.Antialiasing)
    linie_zeichnen(p, pfad, max(2.0, 0.8 * s))
    p.end()
    return neu


def _wartecursor(an: bool) -> None:
    """Wartecursor, solange die Bibliothek alte Herkunftsfotos nachzieht; ohne QApplication nichts."""
    if QApplication.instance() is None:
        return
    if an:
        QApplication.setOverrideCursor(Qt.WaitCursor)
    else:
        QApplication.restoreOverrideCursor()


class BibliothekDienst(QObject):
    """Die eine Bibliothek aller Ansichten (S76). Das Hauptfenster besitzt sie; Bibliotheken › Werkzeuge,
    Einsatz-Designer, die Reiter Einsätze und Schubladen und die Erfassung greifen über `bib` darauf zu.

    Jede Änderung an der Bibliothek kommt als `geaendert(kennungen, art)`: art ist „gespeichert“, „umbenannt“,
    „kategorie“, „tags“, „geloescht“, „uebernommen“, „neu_erfasst“, „geladen“ (alles neu von der Platte, Kennungen leer),
    „sitzung“ oder „mehrere“. Geladen wird erst, wenn eine Ansicht die Bibliothek braucht (`sicherstellen`).

    `sitzung` hält die Kennungen, die seit dem Programmstart übernommen oder neu erfasst wurden, das Neueste
    zuerst (S77). Sie lebt nur im Speicher; ein anderer Hauptordner leert sie."""

    geaendert = Signal(list, str)

    def __init__(self, ablage: Ablage | None = None) -> None:
        super().__init__()
        self.ablage = ablage
        self.bib: Bibliothek | None = None
        self.fehler: list[str] = []          # beim letzten Laden: übersprungene Dateien oder Ordner nicht erreichbar
        self.sitzung: list[str] = []
        self.stand = 0                       # zählt jede Meldung; Zwischenspeicher vergleichen damit
        self.bilder = WerkzeugBilder()       # kleine Bilder und Bilder der Vorschau-Karte (S97), für alle Ansichten

    @property
    def ordner(self) -> Path | None:
        return self.ablage.bibliothek if self.ablage is not None else None

    @property
    def eintraege(self) -> dict[str, Eintrag]:
        """Einträge der Bibliothek; leer, solange nicht geladen. Nach dem Neueinlesen dasselbe Wörterbuch."""
        return self.bib.eintraege if self.bib is not None else {}

    def _weiter(self, kennungen: list[str], art: str) -> None:
        self.stand += 1
        self.bilder.leeren()
        self.geaendert.emit(list(kennungen), art)

    def sicherstellen(self, ablage: Ablage | None = None) -> Bibliothek | None:
        """Bibliothek des Hauptordners `ablage` (sonst des bisherigen); lädt nur, wenn noch nicht geladen."""
        if ablage is not None and ablage != self.ablage:
            self.ablage_setzen(ablage)
        if self.bib is None and self.ordner is not None:
            self.laden()
        return self.bib

    def laden(self) -> Bibliothek | None:
        """Ordner neu einlesen (Änderungen von außen, S82). Meldet „geladen“."""
        if self.ordner is None:
            return None
        try:
            if self.bib is None or self.bib.ordner != self.ordner:
                bib = Bibliothek(self.ordner)
                bib.ordner.mkdir(parents=True, exist_ok=True)
                bib.beobachter = self._weiter
                bib.warten = _wartecursor               # erstes Nachziehen alter Fotos (Block 110)
                self.bib = bib
            self.bib.laden()
            self.fehler = list(self.bib.fehler)
        except OSError as fehler:
            self.bib = None
            self.fehler = [tx("bibliothek.fehler.nicht_erreichbar", ordner=self.ordner, fehler=fehler)]
            self._weiter([], "geladen")
        return self.bib

    def ablage_setzen(self, ablage: Ablage) -> None:
        """Anderer Hauptordner: Sitzung leer; war die Bibliothek geladen, kommt die neue gleich."""
        if ablage == self.ablage:
            return
        geladen = self.bib is not None
        self.ablage = ablage
        self.sitzung.clear()
        self.bilder.leeren()
        self.bib = None
        if geladen:
            self.laden()

    def sitzung_merken(self, kennungen, melden: bool = True) -> None:
        """Übernommen oder neu erfasst: an die Spitze der Gruppe „Diese Sitzung“."""
        kennungen = list(kennungen)
        for k in kennungen:
            if k in self.sitzung:
                self.sitzung.remove(k)
            self.sitzung.insert(0, k)
        if melden and kennungen:
            self._weiter(kennungen, "sitzung")


class KachelKarte(QStyledItemDelegate):
    """Zeichnet einen Eintrag als Kachel (Bild, Name, Maße, Kategorie) oder als Listenzeile."""

    BREITE = 196
    HOEHE = 250
    BILD = 120
    ZEILE = 70

    def __init__(self, liste: QListWidget) -> None:
        super().__init__(liste)
        self.liste = liste

    def _kachel(self) -> bool:
        return self.liste.viewMode() == QListView.IconMode

    KOPF = 34

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        if index.data(ROLLE_KOPF):              # Überschrift über die ganze Breite, auch zwischen Kacheln
            return QSize(max(200, self.liste.viewport().width() - 2 * self.liste.spacing() - 4), self.KOPF)
        if self._kachel():
            return QSize(self.BREITE, self.HOEHE)
        return QSize(max(200, self.liste.viewport().width() - 2), self.ZEILE)

    @staticmethod
    def _schrift(basis: QFont, px: int, fett: bool = False) -> QFont:
        f = QFont(basis)
        f.setPixelSize(px)
        f.setBold(fett)
        return f

    def _chip(self, p: QPainter, text: str, rechts: float | None, links: float | None, mitte_y: float,
              schrift: QFont) -> None:
        breite = QFontMetricsF(schrift).horizontalAdvance(text) + 16
        x = links if links is not None else rechts - breite
        chip = QRectF(x, mitte_y - 11, breite, 22)
        p.setPen(Qt.NoPen)
        p.setBrush(farbe("panel"))
        p.drawRoundedRect(chip, 6, 6)
        p.setFont(schrift)
        p.setPen(farbe("kategorie"))                    # Kategorie in eigener Farbe (S97)
        p.drawText(chip, Qt.AlignCenter, text)

    def _tags(self, p: QPainter, chips: list[str], links: float, breite: float, mitte_y: float) -> None:
        """Chips von links nach rechts in die Breite; was nicht mehr passt, wird zu „+N“."""
        schrift = self._schrift(self.liste.font(), 12, True)
        fm = QFontMetricsF(schrift)
        x, rest = links, list(chips)
        p.setFont(schrift)
        p.setPen(Qt.NoPen)
        while rest:
            text = rest[0]
            b = fm.horizontalAdvance(text) + 14
            mehr = len(rest) - 1
            platz_fuer_mehr = fm.horizontalAdvance(f"+{mehr}") + 14 + 4 if mehr else 0
            if x + b + platz_fuer_mehr > links + breite and x > links:
                text, b = f"+{len(rest)}", fm.horizontalAdvance(f"+{len(rest)}") + 14
                rest = []
            elif x + b > links + breite:                    # ein einzelner Chip, der nicht passt: kürzen
                text = fm.elidedText(text, Qt.ElideRight, links + breite - x - 14)
                b = links + breite - x
                rest = rest[1:]
            else:
                rest = rest[1:]
            hintergrund, vorder = chip_farben(text)
            chip = QRectF(x, mitte_y - 10, b, 20)
            p.setPen(Qt.NoPen)
            p.setBrush(hintergrund)
            p.drawRoundedRect(chip, 10, 10)
            p.setPen(vorder)
            p.drawText(chip, Qt.AlignCenter, text)
            x += b + 4

    def paint(self, p: QPainter, option, index) -> None:
        if index.data(ROLLE_KOPF):
            p.save()
            p.setFont(self._schrift(option.font, 12, True))
            p.setPen(farbe("kategorie"))
            p.drawText(QRectF(option.rect).adjusted(6, 0, -6, -4), Qt.AlignLeft | Qt.AlignBottom,
                       (index.data(Qt.DisplayRole) or "").upper())
            p.restore()
            return
        p.save()
        if index.data(ROLLE_GRAU):                  # „nicht mehr verwenden“ (S11b)
            p.setOpacity(0.45)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        gewaehlt = bool(option.state & QStyle.State_Selected)
        ueber = bool(option.state & QStyle.State_MouseOver)
        kachel = self._kachel()
        karte = QRectF(option.rect).adjusted(4.5, 4.5, -4.5, -4.5) if kachel \
            else QRectF(option.rect).adjusted(0.5, 3.5, -0.5, -3.5)
        p.setPen(QPen(farbe("akzent") if gewaehlt else farbe("rahmen_karte"), 2 if gewaehlt else 1))
        p.setBrush(farbe("karte_hover") if ueber else farbe("karte"))
        p.drawRoundedRect(karte, 12, 12)

        name = index.data(Qt.DisplayRole) or ""
        masse = index.data(ROLLE_MASSE) or ""
        kategorie = index.data(ROLLE_KATEGORIE) or ""
        pix = index.data(ROLLE_VORSCHAU)
        chips = index.data(ROLLE_CHIPS) or []
        f_name = self._schrift(option.font, 14, True)
        f_masse = self._schrift(option.font, 13)
        f_chip = self._schrift(option.font, 12, True)

        if kachel:
            bild = QRectF(karte.left() + 8, karte.top() + 8, karte.width() - 16, self.BILD)
            breite = karte.width() - 24
            links = karte.left() + 12
            y_name = bild.bottom() + 10
            y_masse = y_name + 22
            chip_y = y_masse + 18 + 18
        else:
            bild = QRectF(karte.left() + 8, karte.top() + 6, 84, karte.height() - 12)
            links = bild.right() + 14
            breite = karte.width() - (links - karte.left()) - 180
            y_name = karte.top() + 12
            y_masse = y_name + 22
            chip_y = karte.center().y()
        p.setPen(Qt.NoPen)
        p.setBrush(farbe("bildflaeche"))
        p.drawRoundedRect(bild, 8, 8)
        _bild_einpassen(p, pix, bild.adjusted(4, 4, -4, -4))

        p.setFont(f_name)
        p.setPen(farbe("text"))
        p.drawText(QRectF(links, y_name, breite, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   QFontMetricsF(f_name).elidedText(name, Qt.ElideRight, breite))
        p.setFont(f_masse)
        p.setPen(farbe("text_gedaempft"))
        p.drawText(QRectF(links, y_masse, breite, 18), Qt.AlignLeft | Qt.AlignVCenter, masse)
        if kachel:
            text = QFontMetricsF(f_chip).elidedText(kategorie, Qt.ElideRight, breite - 16)
            self._chip(p, text, None, links, chip_y, f_chip)
            if chips:
                self._tags(p, chips, links, breite, chip_y + 28)
        else:
            if chips:
                self._chip(p, kategorie, karte.right() - 14, None, chip_y - 14, f_chip)
                self._tags(p, chips, karte.right() - 14 - 176, 176, chip_y + 14)
            else:
                self._chip(p, kategorie, karte.right() - 14, None, chip_y, f_chip)
        p.restore()


class KonturVorschau(QWidget):
    """Außen- und Innenkonturen maßstäblich, y nach oben, mit einem 10-mm-Strich als Maßstab."""

    RAND = 14

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(110)
        self.setMaximumHeight(110)
        self.aussen: np.ndarray | None = None
        self.innen: list[np.ndarray] = []
        self.linie: np.ndarray | None = None        # Linienebene (Block 144), im Rahmen der Außenkontur

    def kontur_setzen(self, e: Eintrag | None) -> None:
        self.aussen = None if e is None else kontur_abtasten(e.aussen)
        self.innen = [] if e is None else [kontur_abtasten(k) for k in e.innen]
        self.linie = None if e is None or e.linie is None else kontur_abtasten(e.linie.kontur)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        flaeche = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(farbe("rahmen_karte"), 1))
        p.setBrush(farbe("bildflaeche"))
        p.drawRoundedRect(flaeche, 8, 8)
        if self.aussen is None or len(self.aussen) < 2:
            p.setPen(farbe("text_aus"))
            p.drawText(flaeche, Qt.AlignCenter, tx("bibliothek.vorschau.keine_kontur"))
            return
        alle = self.aussen if self.linie is None else np.vstack([self.aussen, self.linie])
        x0, y0 = alle.min(axis=0)
        x1, y1 = alle.max(axis=0)
        r = self.RAND
        s = min((flaeche.width() - 2 * r) / max(x1 - x0, 1e-6), (flaeche.height() - 2 * r - 14) / max(y1 - y0, 1e-6))
        dx = flaeche.left() + (flaeche.width() - (x1 - x0) * s) / 2
        dy = flaeche.top() + r + (flaeche.height() - 2 * r - 14 - (y1 - y0) * s) / 2

        def pfad(punkte: np.ndarray) -> QPainterPath:
            pf = QPainterPath()
            for i, (x, y) in enumerate(punkte):
                pt = QPointF(dx + (x - x0) * s, dy + (y1 - y) * s)      # y nach oben
                pf.moveTo(pt) if i == 0 else pf.lineTo(pt)
            pf.closeSubpath()
            return pf

        gesamt = pfad(self.aussen)
        for k in self.innen:
            gesamt.addPath(pfad(k))
        gesamt.setFillRule(Qt.OddEvenFill)
        p.setPen(QPen(farbe("kontur"), 1.6))
        p.setBrush(farbe("kontur", 45))
        p.drawPath(gesamt)
        if self.linie is not None and len(self.linie) >= 2:
            linie_zeichnen(p, pfad(self.linie), 1.6)
        # Maßstab unten rechts
        laenge = 10 * s
        y = flaeche.bottom() - 10
        x_ende = flaeche.right() - r
        p.setPen(QPen(farbe("text_gedaempft"), 1.5))
        p.drawLine(QPointF(x_ende - laenge, y), QPointF(x_ende, y))
        schrift = QFont(self.font())
        schrift.setPixelSize(12)
        p.setFont(schrift)
        p.drawText(QRectF(x_ende - laenge - 60, y - 16, 54, 16), Qt.AlignRight | Qt.AlignVCenter, "10 mm")


def _eingabe_dialog(eltern, titel: str, text: str, vorgabe: str = "") -> str | None:
    """Kurze Texteingabe; None bei Abbrechen. Der Listen-Dialog hält sie als austauschbares Attribut `eingabe`."""
    wert, ok = QInputDialog.getText(eltern, titel, text, text=vorgabe)
    return wert if ok else None


class ListenDialog(QDialog):
    """Listen für Kategorie, Hersteller, Artikelnummer, Bezeichnung und Tag pflegen (S16, S83): links die fünf
    Listen, rechts die Werte mit der Zahl der Werkzeuge. Bei Artikelnummer wählt man oben den Hersteller. Die
    Änderungen laufen über die Ansicht in den Verlauf und fragen bei betroffenen Werkzeugen nach. Werte, die nur
    aus einem Herstellerkatalog (CSV) kommen, zeigt der Dialog, ändern lassen sie sich hier nicht.

    `eingabe(eltern, titel, text, vorgabe)` ist für Tests austauschbar, die Rückfrage der Ansicht (`rueckfrage`)
    ebenso."""

    def __init__(self, ansicht: "BibliothekAnsicht", liste: str = "kategorie") -> None:
        super().__init__(ansicht)
        self.ansicht = ansicht
        self.eingabe: Callable[..., str | None] = _eingabe_dialog
        self.setWindowTitle(tx("bibliothek.listen.titel"))
        self.setMinimumSize(640, 460)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(12)
        hinweis = QLabel(tx("bibliothek.listen.hinweis"))
        hinweis.setProperty("rolle", "gedaempft")
        hinweis.setWordWrap(True)
        spalte.addWidget(hinweis)
        zeile = QHBoxLayout()
        zeile.setSpacing(12)
        self.namen = QListWidget()
        self.namen.setObjectName("listennamen")
        self.namen.setFixedWidth(160)
        for name in LISTEN:
            item = QListWidgetItem(LISTENNAMEN[name])
            item.setData(Qt.UserRole, name)
            self.namen.addItem(item)
        zeile.addWidget(self.namen)
        mitte = QVBoxLayout()
        mitte.setSpacing(8)
        self.zeile_hersteller = QWidget()
        kopf = QHBoxLayout(self.zeile_hersteller)
        kopf.setContentsMargins(0, 0, 0, 0)
        kopf.addWidget(QLabel(tx("bibliothek.feld.hersteller")))
        self.auswahl_hersteller = QComboBox()
        self.auswahl_hersteller.setAccessibleName(tx("bibliothek.listen.hersteller_zugang"))
        self.auswahl_hersteller.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        kopf.addWidget(self.auswahl_hersteller, 1)
        mitte.addWidget(self.zeile_hersteller)
        self.werte = QListWidget()
        self.werte.setObjectName("listenwerte")
        mitte.addWidget(self.werte, 1)
        zeile.addLayout(mitte, 1)
        knoepfe = QVBoxLayout()
        knoepfe.setSpacing(8)
        self.knopf_neu = QPushButton(tx("bibliothek.listen.knopf.neu"))
        self.knopf_umbenennen = QPushButton(tx("bibliothek.listen.knopf.umbenennen"))
        self.knopf_loeschen = QPushButton(tx("bibliothek.listen.knopf.loeschen"))
        self.knopf_neu.clicked.connect(self.neu)
        self.knopf_umbenennen.clicked.connect(self.umbenennen)
        self.knopf_loeschen.clicked.connect(self.loeschen)
        for k in (self.knopf_neu, self.knopf_umbenennen, self.knopf_loeschen):
            knoepfe.addWidget(k)
        knoepfe.addStretch(1)
        zeile.addLayout(knoepfe)
        spalte.addLayout(zeile, 1)
        self.label_fehler = QLabel("")
        self.label_fehler.setProperty("rolle", "warnung")
        self.label_fehler.setWordWrap(True)
        spalte.addWidget(self.label_fehler)
        schliessen = QDialogButtonBox(QDialogButtonBox.Close)
        schliessen.button(QDialogButtonBox.Close).setText(tx("bibliothek.listen.knopf.schliessen"))
        schliessen.rejected.connect(self.reject)
        spalte.addWidget(schliessen)
        self.namen.setCurrentRow(LISTEN.index(liste) if liste in LISTEN else 0)
        self.namen.currentRowChanged.connect(lambda _z: self._liste_gewechselt())
        self.auswahl_hersteller.currentIndexChanged.connect(lambda _i: self.fuellen())
        self.werte.currentRowChanged.connect(lambda _z: self._knoepfe_anpassen())
        self._liste_gewechselt()

    def liste(self) -> str:
        item = self.namen.currentItem()
        return "kategorie" if item is None else item.data(Qt.UserRole)

    def liste_waehlen(self, name: str) -> None:
        self.namen.setCurrentRow(LISTEN.index(name))

    def hersteller(self) -> str:
        """Hersteller der angezeigten Artikelnummern; sonst leer."""
        return self.auswahl_hersteller.currentText() if self.liste() == "artikelnummer" else ""

    def hersteller_waehlen(self, name: str) -> None:
        i = self.auswahl_hersteller.findText(name)
        if i >= 0:
            self.auswahl_hersteller.setCurrentIndex(i)

    def _liste_gewechselt(self) -> None:
        artikel = self.liste() == "artikelnummer"
        self.zeile_hersteller.setVisible(artikel)
        self.label_fehler.setText("")
        if artikel:
            alt = self.auswahl_hersteller.currentText()
            self.auswahl_hersteller.blockSignals(True)
            self.auswahl_hersteller.clear()
            self.auswahl_hersteller.addItems(self.ansicht.listenwerte("hersteller"))
            i = self.auswahl_hersteller.findText(alt)
            self.auswahl_hersteller.setCurrentIndex(max(0, i) if self.auswahl_hersteller.count() else -1)
            self.auswahl_hersteller.blockSignals(False)
        self.fuellen()

    def fuellen(self, waehlen: str | None = None) -> None:
        bib = self.ansicht.bib
        liste, hersteller = self.liste(), self.hersteller()
        self.werte.clear()
        if bib is not None and not (liste == "artikelnummer" and not hersteller):
            eigene = {tag_schluessel(w) for w in bib.listenwerte(liste, hersteller)}
            for wert in self.ansicht.listenwerte(liste, hersteller):
                anzahl = bib.listenwert_zaehlen(liste, wert, hersteller)
                aenderbar = tag_schluessel(wert) in eigene and not (liste == "tag" and wert == TAG_NICHT_VERWENDEN)
                zusatz = f"{anzahl}" if aenderbar else tx("bibliothek.listen.reserviert") \
                    if liste == "tag" and wert == TAG_NICHT_VERWENDEN else tx("bibliothek.listen.nur_katalog")
                item = QListWidgetItem(f"{wert}   ({zusatz})")
                item.setData(Qt.UserRole, wert)
                item.setData(Qt.UserRole + 1, aenderbar)
                self.werte.addItem(item)
                if waehlen is not None and tag_schluessel(wert) == tag_schluessel(waehlen):
                    self.werte.setCurrentItem(item)
        self._knoepfe_anpassen()

    def gewaehlt(self) -> str | None:
        item = self.werte.currentItem()
        return None if item is None else item.data(Qt.UserRole)

    def _knoepfe_anpassen(self) -> None:
        item = self.werte.currentItem()
        aenderbar = item is not None and bool(item.data(Qt.UserRole + 1))
        self.knopf_umbenennen.setEnabled(aenderbar)
        self.knopf_loeschen.setEnabled(aenderbar)
        self.knopf_neu.setEnabled(self.ansicht.bib is not None
                                  and not (self.liste() == "artikelnummer" and not self.hersteller()))

    def _ergebnis(self, ok: bool, waehlen: str | None) -> None:
        self.label_fehler.setText("" if ok else self.ansicht.letzte_meldung)
        self.fuellen(waehlen if ok else self.gewaehlt())

    def neu(self) -> None:
        name = LISTENNAMEN[self.liste()]
        wert = self.eingabe(self, tx("bibliothek.listen.anlegen.titel", liste=name),
                            tx("bibliothek.listen.anlegen.text", liste=name), "")
        if wert is not None and wert.strip():
            self._ergebnis(self.ansicht.listenwert_anlegen(self.liste(), wert, self.hersteller()),
                           " ".join(wert.split()))

    def umbenennen(self) -> None:
        alt = self.gewaehlt()
        if alt is None:
            return
        name = LISTENNAMEN[self.liste()]
        neu = self.eingabe(self, tx("bibliothek.listen.umbenennen.titel", liste=name),
                           tx("bibliothek.listen.umbenennen.text", wert=alt), alt)
        if neu is not None and neu.strip() and " ".join(neu.split()) != alt:
            self._ergebnis(self.ansicht.listenwert_umbenennen(self.liste(), alt, neu, self.hersteller()),
                           " ".join(neu.split()))

    def loeschen(self) -> None:
        wert = self.gewaehlt()
        if wert is not None:
            self._ergebnis(self.ansicht.listenwert_loeschen(self.liste(), wert, self.hersteller()), None)


class BibliothekAnsicht(QWidget):
    """Der Arbeitsbereich Bibliothek. Das Hauptfenster lädt ihn beim Umschalten über `laden(ordner)`."""

    foto_oeffnen = Signal(str)              # Pfad des Herkunftsfotos, das Hauptfenster öffnet es in der Erfassung
    weiterbearbeiten = Signal(str)          # Doppelklick (Block 95): Kennung, die Erfassung öffnet die gespeicherte Kontur
    kataloge_geaendert = Signal(list)       # Pfade der geladenen Kataloge, für die Einstellungen
    einsatz_zeigen = Signal(str)            # Klick unter „Verwendet in“ (S49): Kennung des Einsatzes
    schublade_zeigen = Signal(str)          # … oder der Schublade
    auswahl_geaendert = Signal()
    verlauf_geaendert = Signal()
    meldung = Signal(str)
    anzahl_geaendert = Signal(int)          # Zahl aller Werkzeuge, für den Zähler am Unterreiter (Block 115)
    hilfe_angefordert = Signal(str)         # Link „Erste Schritte“ der leeren Bibliothek (Block 133)

    def __init__(self, ablage: Ablage | None = None, dienst: BibliothekDienst | None = None) -> None:
        super().__init__()
        self.ablage = ablage                # Hauptordner und seine Unterordner (S66)
        # gemeinsame Bibliothek (S76); ohne Hauptfenster eine eigene
        self.dienst = dienst if dienst is not None else BibliothekDienst(ablage)
        self.dienst.geaendert.connect(self._bib_geaendert)
        self._eigen = 0                     # > 0 während eigener Änderungen: die Ansicht baut danach selbst neu auf
        self.kataloge = Kataloge()          # Werkzeugkataloge (S17), unabhängig vom Bibliotheksordner
        self.katalog_hinweise: list[str] = []   # Kataloge, die sich nicht laden ließen
        self.katalog_dialog = None
        self.katalogliste = Katalogliste([], [])   # abgeleitet beim Anzeigen (S17, S18)
        self.ladefehler: list[str] = []
        self.verlauf = Verlauf()            # Rückgängig und Wiederholen für alle Änderungen (S61)
        self._verlauf_fotos: set[str] = set()   # Herkunftsfotos der Stände im Verlauf (Block 122)
        self.letzte_meldung = ""
        self._sperre = False                # beim Füllen der Felder keine Änderung auslösen
        self._schrittfehler: str | None = None
        self._vorschauen: dict[str, tuple[int, QPixmap, QPixmap]] = {}   # Pfad: (mtime, Bild, Kachelbild)
        # Rückfrage vor dem Löschen; für Tests ersetzbar durch eine Funktion (titel, text) -> bool
        self.rueckfrage: Callable[[str, str], bool] = self._rueckfrage_dialog
        # Rechtsklickmenü (S88): Texte -> gewählter Text oder None; None zeigt das echte Menü, Tests ersetzen es
        self.menue_abfrage: Callable[[list[str]], str | None] | None = None
        # gemerkte Wahl des Export-Dialogs (Block 115) unter MERK_KONTUR; das Hauptfenster setzt das gemeinsame dict
        # aus den Einstellungen (extra["export"])
        self.export_merker: dict = {}
        # Wo ein Werkzeug verwendet wird (S12, S49): Einsätze, Schubladen über die Einsätze. Liest frisch
        # aus dem Hauptordner; die Details merken sich das Ergebnis bis zum nächsten `laden`.
        self.verwendung: Callable[[str], list[Fundzeile]] = self._verwendung
        self._verwendung_gemerkt: dict[str, list[Fundzeile]] = {}
        self._bezuege: fl.Bezuege | None = None     # für den Filter (S98), siehe `_filter_bezuege`
        # Entwurf der Detailfelder (Block 108): Feld (ENTWURF_FELDER) -> Wert, nur geänderte Felder des Eintrags
        # `_entwurf_kennung`. Rückfrage beim Wechsel; für Tests ersetzbar: (titel, text) -> "speichern",
        # "verwerfen" oder "abbrechen"
        self._entwurf: dict[str, object] = {}
        self._entwurf_kennung: str | None = None
        self.frage: Callable[[str, str], str] = self._frage_dialog

        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        spalte.addWidget(self._leiste())
        unten = QHBoxLayout()
        unten.setContentsMargins(0, 0, 0, 0)
        unten.setSpacing(0)
        unten.addWidget(self._flaeche(), 1)
        unten.addWidget(self._detailbereich())
        spalte.addLayout(unten, 1)
        self.ansicht_setzen(kacheln=True)
        self._detail_fuellen()

    # Aufbau

    def _aktionen(self) -> None:
        """Aktionen des Reiters (S81): Knöpfe der Leiste, Tastenkürzel und später das Rechtsklickmenü (S88)."""
        self.aktion_listen = aktion(self, tx("bibliothek.aktion.listen.text"), tx("bibliothek.aktion.listen.tipp"),
                                    self.listen_dialog)
        self.aktion_katalog = aktion(self, tx("bibliothek.aktion.katalog.text"), tx("bibliothek.aktion.katalog.tipp"),
                                     self.katalog_zeigen)
        self.aktion_kontur_exportieren = aktion(
            self, tx("bibliothek.aktion.kontur_exportieren.text"), tx("bibliothek.aktion.kontur_exportieren.tipp"),
            lambda: self.gewaehlt() and self.kontur_exportieren(self.gewaehlt().kennung))
        self.aktion_haupt = self.aktion_kontur_exportieren
        self.aktion_loeschen = aktion(self, tx("bibliothek.aktion.loeschen.text"), tx("bibliothek.aktion.loeschen.tipp"),
                                      lambda: self.gewaehlt() and self.loeschen(self.gewaehlt().kennung),
                                      QKeySequence.Delete)
        self.aktion_foto = aktion(self, tx("bibliothek.aktion.foto.text"), tx("bibliothek.aktion.foto.tipp"),
                                  self._foto_geklickt)
        self.aktion_standard_entfernen = aktion(
            self, tx("bibliothek.aktion.standard_entfernen.text"), tx("bibliothek.aktion.standard_entfernen.tipp"),
            lambda: self.gewaehlt() and self.standard_entfernen(self.gewaehlt().kennung))
        # Strg+S speichert die geänderten Detailfelder (Block 108); wirkt nur, solange der Reiter sichtbar ist
        self.aktion_speichern = QAction(tx("bibliothek.knopf.speichern"), self)
        self.aktion_speichern.setShortcut(QKeySequence.Save)
        self.aktion_speichern.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.aktion_speichern.triggered.connect(lambda _=False: self.details_speichern())
        self.addAction(self.aktion_speichern)

    def _leiste(self) -> QWidget:
        self._aktionen()
        leiste = Reiterleiste()
        self.leiste = leiste
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("bibliothek.suche.platzhalter"))
        self.feld_suche.setToolTip(tx("bibliothek.suche.tipp"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.setMinimumWidth(180)
        self.feld_suche.setAccessibleName(tx("bibliothek.suche.zugang"))
        self.feld_suche.textChanged.connect(lambda _t: self._liste_fuellen())
        leiste.links(self.feld_suche, 2)
        # Filter (S98): Kategorie, Hersteller, Tags, Maße, unbenutzte …; zusätzlich zur Suche. Ersetzt die
        # Auswahl nach Kategorie und Tag (Block 130)
        self.knopf_filter = FilterKnopf(fl.WERKZEUG)
        self.knopf_filter.geaendert.connect(lambda: None if self._sperre else self._liste_fuellen())
        leiste.links(self.knopf_filter)

        segmente = QFrame()
        segmente.setObjectName("segmente")
        z = QHBoxLayout(segmente)
        z.setContentsMargins(3, 3, 3, 3)
        z.setSpacing(2)
        self.knopf_kacheln = QPushButton(tx("bibliothek.ansicht.kacheln"))
        self.knopf_liste = QPushButton(tx("bibliothek.ansicht.liste"))
        self.gruppe_ansicht = QButtonGroup(self)
        for knopf in (self.knopf_kacheln, self.knopf_liste):
            knopf.setCheckable(True)
            knopf.setProperty("rolle", "segment")
            self.gruppe_ansicht.addButton(knopf)
            z.addWidget(knopf)
        self.knopf_kacheln.clicked.connect(lambda: self.ansicht_setzen(kacheln=True))
        self.knopf_liste.clicked.connect(lambda: self.ansicht_setzen(kacheln=False))
        leiste.links(segmente)
        self.label_anzahl = KurzLabel("")
        self.label_anzahl.setProperty("rolle", "gedaempft")
        leiste.anzahl(self.label_anzahl)
        leiste.aktionen([self.aktion_listen, self.aktion_katalog], self.aktion_haupt, None, self.aktion_loeschen)
        self.kopf_rechts = leiste.kopf_rechts           # holt der Bereich Bibliotheken in die Zeile der Unterreiter
        self.knopf_listen = leiste.knopf(self.aktion_listen)
        self.knopf_katalog = leiste.knopf(self.aktion_katalog)
        self.knopf_kontur = leiste.knopf(self.aktion_kontur_exportieren)
        self.knopf_loeschen = leiste.knopf(self.aktion_loeschen)
        return leiste

    def _flaeche(self) -> QWidget:
        flaeche = QWidget()
        flaeche.setObjectName("bibliotheksflaeche")
        flaeche.setAttribute(Qt.WA_StyledBackground, True)
        spalte = QVBoxLayout(flaeche)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(12)
        self.rahmen_fehler = QFrame()
        self.rahmen_fehler.setObjectName("warnungen")
        z = QHBoxLayout(self.rahmen_fehler)
        z.setContentsMargins(12, 8, 12, 8)
        self.label_fehler = QLabel("")
        self.label_fehler.setProperty("rolle", "warnung")
        self.label_fehler.setWordWrap(True)
        self.label_fehler.setTextInteractionFlags(Qt.TextSelectableByMouse)
        z.addWidget(self.label_fehler)
        self.rahmen_fehler.hide()
        spalte.addWidget(self.rahmen_fehler)

        self.mitte = QStackedWidget()
        self.liste = QListWidget()
        self.liste.setObjectName("bibliotheksliste")
        self.liste.setItemDelegate(KachelKarte(self.liste))
        self.liste.setSelectionMode(QAbstractItemView.SingleSelection)
        self.liste.setMouseTracking(True)
        self.liste.setFrameShape(QFrame.NoFrame)
        self.liste.setAccessibleName(tx("bibliothek.liste_zugang"))
        self.liste.currentItemChanged.connect(self._auswahl_gewechselt)
        self.liste.itemDoubleClicked.connect(lambda _item: self._doppelklick())     # Kontur in der Erfassung
        self.liste.addAction(self.aktion_loeschen)                                   # Entf in der Liste
        self.liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(lambda pos: self.kontextmenue(self.liste.itemAt(pos)))
        # Vorschau-Karte nach 1 s statt Tooltip (S97), in Liste und Kacheln
        self.karte = VorschauKarte(self.liste, self._karte_daten, seite="rechts")
        self.mitte.addWidget(self.liste)
        self.label_leer = QLabel(leer_html())
        self.label_leer.setObjectName("leerhinweis")
        self.label_leer.setAlignment(Qt.AlignCenter)
        self.label_leer.setWordWrap(True)
        self.label_leer.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
        self.label_leer.setFocusPolicy(Qt.TabFocus)                   # Link per Tab erreichbar (Block 133)
        self.label_leer.linkActivated.connect(self.hilfe_angefordert)
        self.mitte.addWidget(self.label_leer)
        spalte.addWidget(self.mitte, 1)
        return flaeche

    def _detailbereich(self) -> QWidget:
        """Inspektor (Block 115, Entwurf Bib_Werkzeuge): Titel mit Maßen, Foto und Kontur nebeneinander, Speichern
        und Verwerfen der Detailfelder (Block 108), Name, Kategorie, Höhe und Tags, darunter die Gruppen Katalog,
        Herkunft und Standard (beide eingeklappt mit Kurzfassung) und Verwendet in; unten Kontur exportieren und
        Löschen."""
        insp = Inspektor()
        self.inspektor = insp
        kopf = QHBoxLayout()
        kopf.setSpacing(8)
        self.label_titel = KurzLabel(tx("bibliothek.inspektor.titel"))
        self.label_titel.setObjectName("gruppentitel")
        kopf.addWidget(self.label_titel, 1)
        self.label_masse = QLabel("")
        self.label_masse.setProperty("rolle", "gedaempft")
        self.label_masse.setWordWrap(True)
        self.label_masse.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        kopf.addWidget(self.label_masse, 1)
        insp.inhalt_layout.addLayout(kopf)
        bilder = QHBoxLayout()
        bilder.setSpacing(8)
        self.bildfeld = QLabel()
        self.bildfeld.setObjectName("bildfeld")
        self.bildfeld.setAlignment(Qt.AlignCenter)
        self.bildfeld.setFixedHeight(BILD_HOEHE)
        self.bildfeld.setMinimumWidth(60)
        self.bildfeld.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.bildfeld.setToolTip(tx("bibliothek.inspektor.bild_tipp"))
        bilder.addWidget(self.bildfeld, 1)
        self.konturvorschau = KonturVorschau()
        self.konturvorschau.setFixedHeight(BILD_HOEHE)
        self.konturvorschau.setMinimumWidth(60)
        self.konturvorschau.setToolTip(tx("bibliothek.inspektor.kontur_tipp"))
        bilder.addWidget(self.konturvorschau, 1)
        insp.inhalt_layout.addLayout(bilder)

        # Speichern und Verwerfen der Detailfelder (Block 108), oben ohne Scrollen; die Zeile erscheint erst mit
        # Änderungen (Block 115, der Entwurf zeigt sie nicht)
        self.zeile_entwurf = QWidget()
        zeile_speichern = QHBoxLayout(self.zeile_entwurf)
        zeile_speichern.setContentsMargins(0, 0, 0, 0)
        zeile_speichern.setSpacing(8)
        self.label_entwurf = QLabel("")
        self.label_entwurf.setProperty("rolle", "geaendert")
        self.label_entwurf.setWordWrap(True)
        zeile_speichern.addWidget(self.label_entwurf, 1)
        self.knopf_verwerfen = QPushButton(tx("bibliothek.knopf.verwerfen"))
        self.knopf_verwerfen.setToolTip(tx("bibliothek.entwurf.verwerfen_tipp"))
        self.knopf_verwerfen.clicked.connect(lambda: self.details_verwerfen())
        zeile_speichern.addWidget(self.knopf_verwerfen)
        self.knopf_speichern = QPushButton(tx("bibliothek.knopf.speichern"))
        self.knopf_speichern.setProperty("rolle", "akzent")
        self.knopf_speichern.setToolTip(tx("bibliothek.entwurf.speichern_tipp"))
        self.knopf_speichern.clicked.connect(lambda: self.details_speichern())
        zeile_speichern.addWidget(self.knopf_speichern)
        insp.hinzufuegen(self.zeile_entwurf)

        self.feld_name = QLineEdit()
        self.feld_name.setAccessibleName(tx("bibliothek.feld.name"))
        self.feld_name.editingFinished.connect(self._name_fertig)
        self.feld_name.textEdited.connect(self._name_getippt)        # Entwurf schon beim Tippen (Strg+S sofort)
        self.auswahl_kategorie = Auswahlfeld(nur_liste=True, anlegen=lambda w: self._wert_anlegen("kategorie", w),
                                             art="kategorie")
        self.auswahl_kategorie.setAccessibleName(tx("bibliothek.feld.kategorie"))
        self.auswahl_kategorie.setToolTip(tx("bibliothek.feld.kategorie_tipp"))
        self.auswahl_kategorie.editingFinished.connect(self._kategorie_fertig)
        self.feld_hoehe = QDoubleSpinBox()
        self.feld_hoehe.setAccessibleName(tx("bibliothek.feld.hoehe"))
        self.feld_hoehe.setRange(0.0, 500.0)
        self.feld_hoehe.setDecimals(1)
        self.feld_hoehe.setSingleStep(1.0)
        self.feld_hoehe.setSuffix(" mm")
        self.feld_hoehe.setSpecialValueText(tx("bibliothek.feld.hoehe_leer"))
        self.feld_hoehe.setKeyboardTracking(True)                     # Entwurf schon beim Tippen
        self.feld_hoehe.setToolTip(tx("bibliothek.feld.hoehe_tipp"))
        self.feld_hoehe.editingFinished.connect(self._hoehe_fertig)
        self.feld_hoehe.valueChanged.connect(lambda _w: self._hoehe_fertig())
        self.tag_editor = TagEditor(nur_liste=True, anlegen=lambda w: self._wert_anlegen("tag", w))
        self.tag_editor.geaendert.connect(self._tags_fertig)
        self.tag_editor.abgeleitet_entfernt.connect(self._neu_ausgeblendet)
        self._feldlabels: dict[str, QLabel] = {}          # Beschriftung je Feld des Entwurfs (Block 108)

        def zeile(schluessel: str, feld: QWidget) -> QWidget:
            label = QLabel(ENTWURF_FELDER[schluessel])
            label.setProperty("rolle", "hell")
            label.setWordWrap(True)
            self._feldlabels[schluessel] = label
            return feldzeile(label, feld)
        for schluessel, feld in (("name", self.feld_name), ("kategorie", self.auswahl_kategorie),
                                 ("hoehe_mm", self.feld_hoehe), ("tags", self.tag_editor)):
            insp.hinzufuegen(zeile(schluessel, feld))

        # Katalogdaten als Freitext mit Auswahl (S17, S18), eingeklappt mit Kurzfassung (UI7)
        self.gruppe_katalog = Gruppe(tx("bibliothek.inspektor.katalog"), schluessel="bibliothek.katalog")
        self.katalogfelder: dict[str, Auswahlfeld] = {}
        for schluessel, text in katalogfelder():
            nur_liste = schluessel != "groesse"            # Größe bleibt frei (S18, S83)
            feld = (Auswahlfeld(nur_liste=True, leer_erlaubt=True,
                                anlegen=lambda w, s=schluessel: self._wert_anlegen(s, w),
                                art=schluessel) if nur_liste else Auswahlfeld())
            feld.setAccessibleName(text)
            feld.setClearButtonEnabled(True)
            feld.editingFinished.connect(self._katalogfeld_fertig)
            self.katalogfelder[schluessel] = feld
            self.gruppe_katalog.inhalt_layout.addWidget(zeile(schluessel, feld))
        insp.hinzufuegen(self.gruppe_katalog)
        self.feld_hersteller = self.katalogfelder["hersteller"]
        self.feld_artikelnummer = self.katalogfelder["artikelnummer"]
        self.feld_bezeichnung = self.katalogfelder["bezeichnung"]
        self.feld_groesse = self.katalogfelder["groesse"]
        self.feld_hersteller.setToolTip(tx("bibliothek.feld.hersteller_tipp"))
        self.feld_hersteller.textChanged.connect(lambda _t: self._sperre or self._artikelnummern_fuellen())
        self.feld_artikelnummer.setToolTip(tx("bibliothek.feld.artikelnummer_tipp"))
        self.feld_artikelnummer.gewaehlt.connect(self._artikel_gewaehlt)
        self.feld_groesse.textChanged.connect(self._groesse_getippt)  # frei: Entwurf schon beim Tippen

        # Herkunft und Standard, eingeklappt; die Labels sind auch zugeklappt gefüllt
        self.gruppe_herkunft = Gruppe(tx("bibliothek.inspektor.herkunft_standard"), schluessel="bibliothek.herkunft")
        kopf_herkunft = QLabel(tx("bibliothek.inspektor.herkunft"))
        kopf_herkunft.setProperty("rolle", "hell")
        self.label_herkunft = QLabel("")
        self.label_herkunft.setProperty("rolle", "gedaempft")
        self.label_herkunft.setWordWrap(True)
        kopf_standard = QLabel(tx("bibliothek.inspektor.standard"))
        kopf_standard.setProperty("rolle", "hell")
        self.label_standard = QLabel("")
        self.label_standard.setProperty("rolle", "gedaempft")
        self.label_standard.setWordWrap(True)
        # „Standard entfernen“ steht im Rechtsklickmenü der Liste (S88), die Gruppe zeigt nur Daten (S81)
        for w in (kopf_herkunft, self.label_herkunft, kopf_standard, self.label_standard):
            self.gruppe_herkunft.inhalt_layout.addWidget(w)
        insp.hinzufuegen(self.gruppe_herkunft)

        self.gruppe_verwendet = Gruppe(tx("bibliothek.inspektor.verwendet"), aufgeklappt=True,
                                       schluessel="bibliothek.verwendet")
        self.liste_verwendet = QListWidget()
        self.liste_verwendet.setObjectName("verwendetin")
        self.liste_verwendet.setAccessibleName(tx("bibliothek.inspektor.verwendet"))
        self.liste_verwendet.setToolTip(tx("bibliothek.verwendet.tipp"))
        self.liste_verwendet.setSelectionMode(QAbstractItemView.NoSelection)
        self.liste_verwendet.setWordWrap(True)
        self.liste_verwendet.setMinimumHeight(48)
        self.liste_verwendet.setMaximumHeight(140)
        self.liste_verwendet.itemClicked.connect(self._verwendet_geklickt)
        self.menue_verwendet = km.Verweisliste(
            self, self.liste_verwendet,
            lambda item: tx("bibliothek.verwendet.schublade_zeigen") if (item.data(ROLLE_KENNUNG) or ["", ""])[1]
            else tx("bibliothek.verwendet.einsatz_zeigen"),
            self._verwendet_geklickt)
        self.gruppe_verwendet.inhalt_layout.addWidget(self.liste_verwendet)
        insp.hinzufuegen(self.gruppe_verwendet)

        # Aktionen auf die Auswahl unten (UI3): Kontur exportieren blau, Löschen rot
        self.leiste.fuss_fuellen(insp, [[self.aktion_kontur_exportieren, self.aktion_loeschen]])
        self.detail_felder = [self.feld_name, self.auswahl_kategorie, self.feld_hoehe, *self.katalogfelder.values(),
                              self.tag_editor]
        return insp

    # Laden und Anzeigen

    @property
    def ordner(self) -> Path | None:
        """Ordner der Bibliothek im Hauptordner."""
        return self.ablage.bibliothek if self.ablage is not None else None

    @property
    def bib(self) -> Bibliothek | None:
        """Die gemeinsame Bibliothek (S76); None, solange nicht geladen."""
        return self.dienst.bib

    def laden(self, ablage: Ablage | None = None, einlesen: bool = True) -> None:
        """Bibliothek zeigen. `einlesen` liest den Ordner neu (Änderungen von außen, S82); sonst wird
        nur geladen, was noch nicht geladen ist, denn die gemeinsame Bibliothek ist immer aktuell. Der Verlauf
        bleibt, solange es derselbe Hauptordner ist: Schritte arbeiten mit Kennungen."""
        if ablage is not None:
            if self.ablage is not None and ablage != self.ablage:
                self.verlauf.leeren()
                self._verlauf_fotos.clear()
                self.verlauf_geaendert.emit()
            self.ablage = ablage
        if self.ordner is None:
            return
        kennung = self._gewaehlte_kennung()
        self._verwendung_gemerkt.clear()
        self._bezuege = None
        self._eigen += 1
        try:
            if self.dienst.ablage != self.ablage or self.dienst.bib is None:
                self.dienst.sicherstellen(self.ablage)
            elif einlesen:
                self.dienst.laden()
        finally:
            self._eigen -= 1
        self.ladefehler = list(self.dienst.fehler)
        self._anzeigen(kennung)

    def _bib_geaendert(self, kennungen: list, art: str) -> None:
        """Signal der gemeinsamen Bibliothek: Zwischenspeicher verwerfen und neu aufbauen, außer während einer
        eigenen Änderung (danach baut die Ansicht ohnehin neu auf)."""
        self._verwendung_gemerkt.clear()
        self._bezuege = None
        if art == "geladen":
            self.ladefehler = list(self.dienst.fehler)
        if self._eigen or self.ablage is None:
            return
        self._anzeigen()
        if self.katalog_dialog is not None:
            self.katalog_dialog.fuellen()

    def _anzeigen(self, kennung: str | None = None) -> None:
        """Filter, Liste, Hinweise und Detailbereich aus dem Stand der Bibliothek neu aufbauen."""
        kennung = kennung or self._gewaehlte_kennung()
        self._sperre = True
        try:
            # Werte des Filters (S98); weggefallene Kategorien, Hersteller und Tags fallen aus dem Filter
            self.knopf_filter.werte_setzen(**fl.werkzeug_werte(self.bib))
            self.auswahl_kategorie.werte_setzen([kategorie_anzeige(OHNE_KATEGORIE),
                                                 *(self.bib.kategorien if self.bib else [])])
            # Katalog als abgeleitete Liste aus Werkzeugen und Herstellerlisten (S17, S18); die Listen vereinen
            # sie mit den gespeicherten Werten aus listen.json (S83)
            self.katalogliste = Katalogliste.ableiten(self.bib.eintraege.values() if self.bib else (), self.kataloge)
            self.feld_hersteller.werte_setzen(self.listenwerte("hersteller"))
            self.feld_bezeichnung.werte_setzen(self.listenwerte("bezeichnung"))
            self.feld_groesse.werte_setzen(self.katalogliste.groessen())
        finally:
            self._sperre = False
        teile = []
        if self.ladefehler:
            weitere = ("\n" + tx("bibliothek.ladefehler.weitere", n=len(self.ladefehler) - 5)
                       if len(self.ladefehler) > 5 else "")
            teile.append(tx("bibliothek.ladefehler.uebersprungen", n=len(self.ladefehler)) + "\n"
                         + "\n".join(self.ladefehler[:5]) + weitere)
        if self.katalog_hinweise:
            teile.append(tx("bibliothek.ladefehler.kataloge") + "\n" + "\n".join(self.katalog_hinweise))
        self.label_fehler.setText("\n\n".join(teile))
        self.rahmen_fehler.setVisible(bool(teile))
        self.aktion_listen.setEnabled(self.bib is not None)
        self._liste_fuellen(kennung)

    def filter_wert(self) -> str | None:
        """Gewählte Kategorie im Filter (S98); None für alle."""
        return self.knopf_filter.zustand.kategorie

    def _filter_bezuege(self) -> fl.Bezuege:
        """Bezüge für „nur unbenutzte“: Einsätze aus dem Hauptordner, gelesen beim ersten Bedarf, gemerkt bis zum
        nächsten `laden` oder einer Änderung der Bibliothek."""
        if self._bezuege is None:
            self._bezuege = fl.bezuege_aus_ablage(self.ablage)
        return self._bezuege

    def sichtbare(self) -> list[Eintrag]:
        if self.bib is None:
            return []
        such = self.feld_suche.text()
        z = self.knopf_filter.zustand
        bezuege = self._filter_bezuege() if z.aktiv else None

        def durch(e: Eintrag) -> bool:
            return passt(e, such, None) and (not z.aktiv or fl.werkzeug_passt(e, z, bezuege))
        # ein Werkzeug mit ungespeicherten Details bleibt sichtbar, auch wenn Suche oder Filter es ausblenden
        return sorted((e for e in self.bib.eintraege.values()
                       if durch(e) or (self._entwurf and e.kennung == self._entwurf_kennung)),
                      key=lambda e: (e.name.casefold(), e.kennung))

    def _vorschau(self, e: Eintrag) -> tuple[QPixmap | None, QPixmap | None]:
        """Freigestelltes Bild und verkleinertes Kachelbild, zwischengespeichert nach Pfad und Änderungszeit. Alte
        Bilder ohne Alphakanal werden dabei freigestellt (S39a)."""
        pfad = e.bildpfad
        if pfad is None:
            return None, None
        try:
            mtime = pfad.stat().st_mtime_ns
        except OSError:
            return None, None
        # Block 144: die Linie gehört mit in den Schlüssel, sie kann sich ohne neues Bild ändern
        schluessel = (mtime, None if e.linie is None else repr(e.linie.kontur))
        gemerkt = self._vorschauen.get(str(pfad))
        if gemerkt is not None and gemerkt[0] == schluessel:
            return gemerkt[1], gemerkt[2]
        ueber = bild_fuer_ueberlagerung(e)
        if ueber is None:
            return None, None
        pix = QPixmap.fromImage(qbild(ueber.bild))
        if pix.isNull():
            return None, None
        pix = linie_auf_bild(pix, e, ueber.lage)    # Linienebene in Lime (Block 144)
        klein = pix.scaled(2 * KachelKarte.BREITE, 2 * KachelKarte.BILD, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._vorschauen[str(pfad)] = (schluessel, pix, klein)
        return pix, klein

    def gruppen(self) -> list[tuple[str | None, list[Eintrag]]]:
        """Sichtbare Einträge in Gruppen: oben „Diese Sitzung“ (S77), Neuestes zuerst, darunter der Rest. Ohne
        Sitzung eine Gruppe ohne Überschrift."""
        eintraege = self.sichtbare()
        rang = {k: i for i, k in enumerate(self.dienst.sitzung)}
        sitzung = sorted((e for e in eintraege if e.kennung in rang), key=lambda e: rang[e.kennung])
        if not sitzung:
            return [(None, eintraege)]
        rest = [e for e in eintraege if e.kennung not in rang]
        return [(sitzung_titel(), sitzung)] + ([(weitere_titel(), rest)] if rest else [])

    def _liste_fuellen(self, kennung: str | None = None) -> None:
        # mit Entwurf bleibt dessen Werkzeug gewählt (Block 108): gewechselt wird nur über die Rückfrage
        kennung = (self._entwurf_kennung if self._entwurf else None) or kennung or self._gewaehlte_kennung()
        gruppen = self.gruppen()
        eintraege = [e for _titel, teil in gruppen for e in teil]
        scroll = self.liste.verticalScrollBar().value()      # bleibt beim Neuaufbau (S82)
        self._sperre = True
        try:
            self.liste.clear()
            for titel, teil in gruppen:
                if titel is not None:
                    kopf = QListWidgetItem(titel)
                    kopf.setData(ROLLE_KOPF, True)
                    kopf.setFlags(Qt.NoItemFlags)
                    self.liste.addItem(kopf)
                for e in teil:
                    self._listeneintrag(e, kennung)
        finally:
            self._sperre = False
        self.liste.doItemsLayout()
        self.liste.verticalScrollBar().setValue(scroll)
        self._liste_fertig(eintraege)

    def _listeneintrag(self, e: Eintrag, kennung: str | None) -> None:
        item = QListWidgetItem(e.name)
        item.setData(ROLLE_KENNUNG, e.kennung)
        item.setData(ROLLE_MASSE, masse_text(e))
        item.setData(ROLLE_KATEGORIE, kategorie_anzeige(e.kategorie))
        item.setData(ROLLE_VORSCHAU, self._vorschau(e)[1])
        item.setData(ROLLE_CHIPS, e.chips())
        item.setData(ROLLE_GRAU, e.nicht_verwenden)
        self.liste.addItem(item)
        if e.kennung == kennung:
            self.liste.setCurrentItem(item)

    def _karte_daten(self, index):
        """Inhalt der Vorschau-Karte (S97): Name, Maße, Höhe, Kategorie, Hersteller, Tags; None für Kopfzeilen."""
        e = self.bib.eintraege.get(index.data(ROLLE_KENNUNG)) if self.bib is not None else None
        return werkzeug_vorschau(e, self.dienst.bilder, designer=False) if e is not None else None

    def _liste_fertig(self, eintraege: list[Eintrag]) -> None:
        gesamt = len(self.bib.eintraege) if self.bib else 0
        if self.bib is None:
            self.label_leer.setText(tx("bibliothek.leer.nicht_erreichbar"))
        elif gesamt == 0:
            self.label_leer.setText(leer_html())
        else:
            self.label_leer.setText(tx("bibliothek.leer.kein_treffer"))
        self.mitte.setCurrentWidget(self.liste if eintraege else self.label_leer)
        anzahl = (tx("bibliothek.anzahl.gefiltert", sichtbar=len(eintraege), n=gesamt) if len(eintraege) != gesamt
                  else tx("bibliothek.anzahl.alle", n=gesamt))
        self.knopf_filter.ergebnis_setzen(anzahl)
        # Statuszeile rechts (Block 115): Anzahl und Ordner im Hauptordner, der volle Pfad im Tooltip
        self.label_anzahl.setText(tx("bibliothek.anzahl.mit_ordner", anzahl=anzahl, ordner=self.ordner.name)
                                  if self.ordner else anzahl)
        self.label_anzahl.setToolTip(str(self.ordner) if self.ordner else "")
        self.anzahl_geaendert.emit(gesamt)
        self._detail_fuellen()

    def ansicht_setzen(self, kacheln: bool) -> None:
        """Kacheln mit großem Bild oder Liste mit einer Zeile je Werkzeug."""
        self.knopf_kacheln.setChecked(kacheln)
        self.knopf_liste.setChecked(not kacheln)
        if kacheln:
            self.liste.setViewMode(QListView.IconMode)
            self.liste.setMovement(QListView.Static)
            self.liste.setResizeMode(QListView.Adjust)
            self.liste.setWrapping(True)
            self.liste.setSpacing(6)
            self.liste.setUniformItemSizes(False)   # Überschriften der Gruppen sind breiter
        else:
            self.liste.setViewMode(QListView.ListMode)
            self.liste.setMovement(QListView.Static)
            self.liste.setResizeMode(QListView.Adjust)
            self.liste.setWrapping(False)
            self.liste.setSpacing(0)
            self.liste.setUniformItemSizes(False)
        self.liste.doItemsLayout()

    @property
    def kacheln(self) -> bool:
        return self.liste.viewMode() == QListView.IconMode

    # Auswahl und Detailbereich

    def _gewaehlte_kennung(self) -> str | None:
        item = self.liste.currentItem()
        return None if item is None else item.data(ROLLE_KENNUNG)

    def gewaehlt(self) -> Eintrag | None:
        k = self._gewaehlte_kennung()
        return None if k is None or self.bib is None else self.bib.eintraege.get(k)

    def eintrag_waehlen(self, kennung: str | None) -> bool:
        for i in range(self.liste.count()):
            if kennung is not None and self.liste.item(i).data(ROLLE_KENNUNG) == kennung:
                self.liste.setCurrentRow(i)
                return True
        self.liste.setCurrentItem(None)
        return False

    def _detail_fuellen(self) -> None:
        self._entwurf_pruefen()
        e = self.gewaehlt()
        self._sperre = True
        try:
            for feld in self.detail_felder:
                feld.setEnabled(e is not None)
            for a in (self.aktion_kontur_exportieren, self.aktion_loeschen):
                a.setEnabled(e is not None)            # deaktiviert statt ausgeblendet (S81)
            self.konturvorschau.kontur_setzen(e)
            if e is None:
                self.label_titel.setText(tx("bibliothek.inspektor.titel"))
                self.bildfeld.clear()
                self.bildfeld.setText(tx("bibliothek.inspektor.anklicken") if self.bib and self.bib.eintraege
                                      else "")
                self.label_masse.setText("")
                self.feld_name.setText("")
                self.auswahl_kategorie.setText("")
                self.feld_hoehe.setValue(0.0)
                for feld in self.katalogfelder.values():
                    feld.setText("")
                self._artikelnummern_fuellen()
                self.tag_editor.tags_setzen([], self.listenwerte("tag"))
                self.label_herkunft.setText("")
                self.label_standard.setText("")
                self._kurzfassungen(None)
                self.aktion_standard_entfernen.setEnabled(False)
                self.aktion_foto.setEnabled(False)
                self.liste_verwendet.clear()
                self._entwurf_zeigen()
                return
            self.label_titel.setText(e.name)
            self.label_titel.setToolTip(e.name)
            pix = self._vorschau(e)[0]
            if pix is None:
                self.bildfeld.setPixmap(QPixmap())
                self.bildfeld.setText(tx("bibliothek.inspektor.kein_bild"))
            else:
                # Breite aus dem Inspektor, nicht bildfeld.width(): vor dem ersten Layout stünde dort 640 (Review K4).
                # Bild und Kontur teilen sich die Zeile mit 8 px Abstand, wie in den Einsätzen ohne das Polster
                breite = (self.inspektor.nutzbare_breite() - 32 - 8) // 2      # Polster 2 × 16 px
                ziel = QSize(max(40, breite - 12), BILD_HOEHE - 12)
                self.bildfeld.setPixmap(pix.scaled(ziel, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            zusatz = (" · " + tx("bibliothek.inspektor.hand_kontur", offset=_zahl(e.offset_enthalten_mm))
                      if e.hand else "")
            innen = " · " + tx("bibliothek.inspektor.innenkonturen", n=len(e.innen)) if e.innen else ""
            linie = " · " + tx("bibliothek.inspektor.linie") if e.linie is not None else ""     # Block 144
            self.label_masse.setText(masse_text(e) + innen + zusatz + linie)
            self.feld_name.setText(e.name)
            self.auswahl_kategorie.setText(kategorie_anzeige(e.kategorie))
            self.feld_hoehe.setValue(e.hoehe_mm or 0.0)
            k = e.katalog or Katalogdaten()
            for schluessel, feld in self.katalogfelder.items():
                feld.setText(getattr(k, schluessel))
                feld.setPlaceholderText(tx("bibliothek.inspektor.nicht_verknuepft") if e.katalog is None else "")
            self._artikelnummern_fuellen()
            self.tag_editor.tags_setzen(e.tags, self.listenwerte("tag"),
                                        [TAG_NEU] if TAG_NEU in e.chips() else [])
            h = e.herkunft
            foto = e.fotopfad                               # relativ zur Bibliothek oder alter absoluter Pfad
            zeilen = [foto.name if foto else Path(h.bild.replace("\\", "/")).name if h.bild
                      else tx("bibliothek.herkunft.foto_unbekannt")]
            if h.datum:
                zeilen.append(tx("bibliothek.herkunft.uebernommen", datum=_datum(h.datum)))
            if h.bezug:
                zeilen.append(tx("bibliothek.herkunft.bezug", bezug=h.bezug))
            self.label_herkunft.setText("\n".join(zeilen))
            self.label_herkunft.setToolTip(str(foto) if foto else h.bild)
            self.label_standard.setText(standard_text(e))
            self.aktion_standard_entfernen.setEnabled(e.hat_standard)
            vorhanden = foto is not None and foto.is_file()
            self.aktion_foto.setEnabled(vorhanden)
            self.aktion_foto.setToolTip(str(foto) if vorhanden
                                        else tx("bibliothek.herkunft.foto_fehlt", pfad=foto or h.bild)
                                        if h.bild else tx("bibliothek.herkunft.kein_foto"))
            self._verwendet_fuellen(e.kennung)
            self._entwurf_ueberlagern(e)
            self._entwurf_zeigen()
            self._kurzfassungen(e)
        finally:
            self._sperre = False
            self.auswahl_geaendert.emit()

    def _kurzfassungen(self, e: Eintrag | None) -> None:
        """Kurzfassung rechts in den Gruppenköpfen (UI7): Katalog aus den angezeigten Feldern (mit Entwurf), Herkunft
        mit Foto und Datum, Verwendet in mit der Zahl der Fundstellen."""
        if e is None:
            for g in (self.gruppe_katalog, self.gruppe_herkunft, self.gruppe_verwendet):
                g.kurz_setzen("")
            return
        teile = [self.katalogfelder[s].text().strip() for s in ("hersteller", "artikelnummer", "bezeichnung")]
        self.gruppe_katalog.kurz_setzen(" · ".join(t for t in teile if t) or tx("bibliothek.inspektor.nicht_verknuepft"))
        h = e.herkunft
        foto = e.fotopfad
        name = foto.name if foto else Path(h.bild.replace("\\", "/")).name if h.bild else ""
        datum = _datum(h.datum).split(" ")[0] if h.datum else ""
        self.gruppe_herkunft.kurz_setzen(" · ".join(t for t in (name, datum) if t))
        n = len(self._verwendung_gemerkt.get(e.kennung, []))
        self.gruppe_verwendet.kurz_setzen(tx("bibliothek.inspektor.stellen", n=n) if n else "")

    # Entwurf der Detailfelder (Block 108)

    @staticmethod
    def _feldwert(e: Eintrag, feld: str):
        """Gespeicherter Wert eines Felds des Entwurfs; Katalogfelder ohne Verknüpfung leer."""
        if feld in ("name", "kategorie", "hoehe_mm"):
            return getattr(e, feld)
        if feld == "tags":
            return list(e.tags)
        return getattr(e.katalog, feld) if e.katalog is not None else ""

    def _angezeigt(self, e: Eintrag, feld: str):
        """Wert im Feld: aus dem Entwurf, sonst gespeichert."""
        if self._entwurf_kennung == e.kennung and feld in self._entwurf:
            return self._entwurf[feld]
        return self._feldwert(e, feld)

    @property
    def hat_entwurf(self) -> bool:
        """Ungespeicherte Änderungen an den Detailfeldern."""
        self._entwurf_pruefen()
        return bool(self._entwurf)

    def entwurf_felder(self) -> list[str]:
        """Geänderte Felder (Schlüssel aus ENTWURF_FELDER) in der Reihenfolge der Anzeige, für Tests und Meldungen."""
        return [f for f in ENTWURF_FELDER if f in self._entwurf]

    def _entwurf_leeren(self) -> None:
        self._entwurf = {}
        self._entwurf_kennung = None

    def _entwurf_pruefen(self) -> None:
        """Werkzeug des Entwurfs inzwischen gelöscht (auch von außen): der Entwurf verfällt mit Hinweis."""
        if not self._entwurf:
            self._entwurf_kennung = None
            return
        if self.bib is not None and self._entwurf_kennung in self.bib.eintraege:
            return
        felder = tx("befunde.trenner").join(ENTWURF_FELDER[f] for f in self.entwurf_felder())
        self._entwurf_leeren()
        self._melden(tx("bibliothek.entwurf.verfallen", felder=felder))

    def _entwurf_setzen(self, feld: str, wert) -> None:
        """Feld in den Entwurf des gewählten Werkzeugs; gleich dem gespeicherten Wert fällt es wieder heraus."""
        e = self.gewaehlt()
        if e is None:
            return
        if self._entwurf_kennung != e.kennung:
            self._entwurf_leeren()
        if wert == self._feldwert(e, feld):
            self._entwurf.pop(feld, None)
        else:
            self._entwurf[feld] = copy.deepcopy(wert)
        self._entwurf_kennung = e.kennung if self._entwurf else None
        self._entwurf_zeigen()

    def _entwurf_ueberlagern(self, e: Eintrag) -> None:
        """Beim Füllen der Details (unter `_sperre`): Felder, die inzwischen gespeichert so stehen, fallen aus dem
        Entwurf; die übrigen überschreiben die frisch gefüllten Werte."""
        if self._entwurf_kennung != e.kennung:
            return
        for feld in list(self._entwurf):
            if self._entwurf[feld] == self._feldwert(e, feld):
                del self._entwurf[feld]
        if not self._entwurf:
            self._entwurf_kennung = None
            return
        if "name" in self._entwurf:
            self.feld_name.setText(self._entwurf["name"])
        if "kategorie" in self._entwurf:
            self.auswahl_kategorie.setText(kategorie_anzeige(self._entwurf["kategorie"]))
        if "hoehe_mm" in self._entwurf:
            self.feld_hoehe.setValue(self._entwurf["hoehe_mm"] or 0.0)
        if any(s in self._entwurf for s in self.katalogfelder):
            for schluessel, feld in self.katalogfelder.items():
                if schluessel in self._entwurf:
                    feld.setText(self._entwurf[schluessel])
                feld.setPlaceholderText("")
            self._artikelnummern_fuellen()
        if "tags" in self._entwurf:
            self.tag_editor.tags_setzen(self._entwurf["tags"], self.listenwerte("tag"),
                                        [TAG_NEU] if TAG_NEU in e.chips() else [])

    def _entwurf_zeigen(self) -> None:
        """Geänderte Felder markieren (Beschriftung mit Punkt in Akzentfarbe), Speichern und Verwerfen schalten."""
        for feld, label in self._feldlabels.items():
            geaendert = feld in self._entwurf
            text = ENTWURF_FELDER[feld] + (GEAENDERT_ZEICHEN if geaendert else "")
            rolle = "geaendert" if geaendert else "hell"
            if label.text() != text or label.property("rolle") != rolle:
                label.setText(text)
                label.setProperty("rolle", rolle)
                label.setToolTip(tx("bibliothek.entwurf.feld_tipp") if geaendert else "")
                label.style().unpolish(label)
                label.style().polish(label)
        aktiv = bool(self._entwurf)
        for w in (self.knopf_speichern, self.knopf_verwerfen):      # Strg+S bleibt immer aktiv: es gibt erst
            w.setEnabled(aktiv)                                       # den Fokus ab, dann entsteht der Entwurf
        self.label_entwurf.setText(tx("bibliothek.entwurf.nicht_gespeichert") if aktiv else "")
        self.zeile_entwurf.setVisible(aktiv)
        # ein geändertes Katalogfeld soll man sehen: Gruppe öffnen, ohne den gemerkten Zustand zu ändern
        if any(f in self._entwurf for f, _t in KATALOGFELDER) and not self.gruppe_katalog.aufgeklappt:
            self.gruppe_katalog.setAufgeklappt(True, merken=False)

    def _fokus_abgeben(self) -> None:
        """Steht der Cursor noch in einem Detailfeld (Strg+S, Wechsel, Schließen), kam dessen `editingFinished`
        noch nicht: Fokus abgeben, damit die letzte Eingabe im Entwurf landet."""
        w = QApplication.focusWidget()
        if w is None or not self.isAncestorOf(w):
            return
        if any(f is w or f.isAncestorOf(w) for f in self.detail_felder):
            w.clearFocus()

    def _entwurf_werte(self, e: Eintrag) -> dict[str, object]:
        """Entwurf als Felder des Eintrags (name, kategorie, hoehe_mm, katalog, tags), angewandt auf den Stand von
        `e`; nur, was sich gegen `e` wirklich ändert."""
        werte: dict[str, object] = {f: self._entwurf[f] for f in ("name", "kategorie", "hoehe_mm", "tags")
                                    if f in self._entwurf and self._entwurf[f] != getattr(e, f)}
        if any(s in self._entwurf for s in self.katalogfelder):
            k = replace(e.katalog) if e.katalog is not None else Katalogdaten()
            for s in self.katalogfelder:
                if s in self._entwurf:
                    setattr(k, s, self._entwurf[s])
            katalog = k if any((k.hersteller, k.artikelnummer, k.bezeichnung, k.groesse)) else None
            if katalog != e.katalog:
                werte["katalog"] = katalog
        return werte

    def details_speichern(self, waehlen: str | None = None) -> bool:
        """Entwurf speichern (Block 108): die geänderten Felder auf den aktuellen Eintrag der Bibliothek anwenden
        (ein zwischenzeitliches Ersetzen aus der Erfassung bleibt so erhalten), ein Schritt im Verlauf. Ein neuer
        Name benennt den Ordner um, eine unbekannte Kategorie wird im selben Schritt angelegt. Scheitert das
        Schreiben, bleibt der Entwurf. `waehlen`: danach dieses Werkzeug zeigen (Wechsel mit Speichern)."""
        self._fokus_abgeben()
        if not self.hat_entwurf or self.bib is None:
            if self.gewaehlt() is not None and waehlen is None:
                self._melden(tx("bibliothek.meldung.nichts_zu_speichern"))
            return False
        kennung = self._entwurf_kennung
        e = self.bib.eintraege[kennung]
        neu = self._entwurf_werte(e)
        if not neu:
            self._entwurf_leeren()
            self._anzeigen(waehlen or kennung)
            return False
        alt = {f: copy.deepcopy(getattr(e, f)) for f in neu}
        kategorie = neu.get("kategorie")
        anlegen = (kategorie if kategorie and kategorie != OHNE_KATEGORIE and kategorie not in self.bib.kategorien
                   else None)

        def setzen(werte: dict, anlegen_: str | None, loeschen: str | None) -> str:
            if anlegen_:
                self.bib.kategorie_anlegen(anlegen_)
            eintrag = self.bib.eintrag(kennung)            # nach dem Neuladen ein anderes Objekt
            vorher = {f: getattr(eintrag, f) for f in werte}
            for f, w in werte.items():
                setattr(eintrag, f, copy.deepcopy(w))
            try:
                self.bib.speichern(eintrag)
            except Exception:
                for f, w in vorher.items():                # nichts halb geändert im Speicher lassen
                    setattr(eintrag, f, w)
                if anlegen_:
                    self.bib.kategorie_loeschen(anlegen_)
                raise
            if loeschen:
                self.bib.kategorie_loeschen(loeschen)
            return kennung
        if not self._tun(lambda: setzen(neu, anlegen, None)):
            return False                                   # Meldung kam schon, der Entwurf bleibt
        self._merken(tx("bibliothek.schritt.details_speichern"), lambda: setzen(alt, None, anlegen), lambda: setzen(neu, anlegen, None))
        felder = [ENTWURF_FELDER[f] for f in self.entwurf_felder()]
        name = self.bib.eintraege[kennung].name
        self._entwurf_leeren()
        self._melden(tx("bibliothek.meldung.gespeichert_kategorie", name=name, felder=tx("befunde.trenner").join(felder),
                        kategorie=anlegen) if anlegen
                     else tx("bibliothek.meldung.gespeichert", name=name, felder=tx("befunde.trenner").join(felder)))
        self._anzeigen(waehlen or kennung)
        return True

    def details_verwerfen(self) -> bool:
        """Entwurf verwerfen: die Felder zeigen wieder den gespeicherten Stand."""
        if not self._entwurf:
            return False
        self._entwurf_leeren()
        self._detail_fuellen()
        self._melden(tx("bibliothek.meldung.verworfen"))
        return True

    def verlassen_antwort(self) -> str:
        """Nur fragen, noch nichts tun (wie im Planer, Block 102b): "ok" ohne Entwurf, sonst "speichern",
        "verwerfen" oder "abbrechen"."""
        self._fokus_abgeben()
        if not self.hat_entwurf:
            return "ok"
        e = self.bib.eintraege[self._entwurf_kennung]
        felder = tx("befunde.trenner").join(ENTWURF_FELDER[f] for f in self.entwurf_felder())
        return self.frage(tx("bibliothek.frage.nicht_gespeichert.titel"),
                          tx("bibliothek.frage.nicht_gespeichert.text", name=e.name, felder=felder))

    def verlassen_ausfuehren(self, antwort: str) -> bool:
        """Antwort aus `verlassen_antwort` umsetzen; False bei Abbrechen oder wenn das Speichern scheitert."""
        if antwort == "speichern":                         # Entwurf gleich dem gespeicherten Stand: auch gut
            return self.details_speichern() or not self.hat_entwurf
        if antwort == "verwerfen":
            self.details_verwerfen()
            return True
        return antwort == "ok"

    def verlassen_ok(self) -> bool:
        """Vor Wechsel des Bereichs, des Reiters oder des Hauptordners und beim Schließen: ungespeicherte Details
        speichern oder verwerfen; False bei Abbrechen."""
        return self.verlassen_ausfuehren(self.verlassen_antwort())

    def _auswahl_gewechselt(self, aktuell: QListWidgetItem | None, _vorher=None) -> None:
        """Anderes Werkzeug gewählt: mit Entwurf erst die Rückfrage. Abbrechen (oder gescheitertes Speichern)
        bleibt beim Werkzeug des Entwurfs."""
        if self._sperre:
            return
        neu = None if aktuell is None else aktuell.data(ROLLE_KENNUNG)
        if self.hat_entwurf and neu != self._entwurf_kennung:
            antwort = self.verlassen_antwort()
            if antwort == "speichern":
                if self.details_speichern(neu):
                    return                                 # die Liste ist neu aufgebaut, `neu` gewählt
            elif antwort == "verwerfen":
                self._entwurf_leeren()
                self._melden(tx("bibliothek.meldung.verworfen"))
            if self._entwurf:                              # Abbrechen oder Speichern gescheitert
                self._entwurf_zeile_waehlen()
                # der Mausklick setzt die Markierung erst nach diesem Signal: danach noch einmal zurück
                QTimer.singleShot(0, self._entwurf_zeile_waehlen)
        self._detail_fuellen()

    def _entwurf_zeile_waehlen(self) -> None:
        """Werkzeug des Entwurfs als aktuelles und einziges markiertes wählen, ohne neue Rückfrage."""
        if not self._entwurf:
            return
        self._sperre = True
        try:
            for i in range(self.liste.count()):
                if self.liste.item(i).data(ROLLE_KENNUNG) == self._entwurf_kennung:
                    self.liste.setCurrentRow(i, QItemSelectionModel.ClearAndSelect)
                    break
        finally:
            self._sperre = False

    def _name_fertig(self) -> None:
        e = self.gewaehlt()
        if self._sperre or e is None:
            return
        if not self.feld_name.text().strip():
            self._melden(tx("bibliothek.meldung.name_leer"))
            self._sperre = True
            try:
                self.feld_name.setText(self._angezeigt(e, "name"))
            finally:
                self._sperre = False
            return
        self._entwurf_setzen("name", self.feld_name.text().strip())

    def _kategorie_fertig(self) -> None:
        """Kategorie aus der Liste gewählt (S83); leer stellt den vorigen Wert wieder her."""
        e = self.gewaehlt()
        if self._sperre or e is None or self.bib is None:
            return
        text = self.auswahl_kategorie.text().strip()
        if not text:
            self._sperre = True
            try:
                self.auswahl_kategorie.setText(kategorie_anzeige(self._angezeigt(e, "kategorie")))
            finally:
                self._sperre = False
            return
        text = kategorie_aus_anzeige(text)
        for k in self.bib.kategorien:
            if text.casefold() == k.casefold():
                text = k
                break
        self._entwurf_setzen("kategorie", text)

    def _name_getippt(self, text: str) -> None:
        if not self._sperre and text.strip():
            self._entwurf_setzen("name", text.strip())

    def _groesse_getippt(self, text: str) -> None:
        if not self._sperre and self.gewaehlt() is not None:
            self._entwurf_setzen("groesse", text.strip())

    def _hoehe_fertig(self) -> None:
        e = self.gewaehlt()
        if not self._sperre and e is not None:
            wert = self.feld_hoehe.value()
            self._entwurf_setzen("hoehe_mm", round(float(wert), 2) if wert > 0 else None)

    def _artikelnummern_fuellen(self) -> None:
        """Nummern des eingetragenen Herstellers; ohne Hersteller alle als „Nummer — Hersteller“ (S18)."""
        hersteller = self.feld_hersteller.text().strip()
        eintraege = (artikelnummern_mit_gespeicherten(self.bib, self.katalogliste, hersteller) if self.bib is not None
                     else self.katalogliste.artikelnummern(hersteller))
        if hersteller:
            werte = [(k.artikelnummer, k.artikelnummer, k.hersteller) for k in eintraege]
        else:
            werte = [(k.artikelnummer, f"{k.artikelnummer} — {k.hersteller}", k.hersteller) for k in eintraege]
        self.feld_artikelnummer.werte_setzen(werte)

    def _artikel_gewaehlt(self, hersteller: str | None) -> None:
        """Artikelnummer aus der Liste gewählt: ohne Hersteller wird ihr Hersteller eingetragen; eine bekannte
        Kombination übernimmt Bezeichnung und Größe und, solange der Name ein Vorschlag ist, den Namen, in einem
        Schritt wie „Verknüpfen“ im Katalogfenster (S18)."""
        e = self.gewaehlt()
        if self._sperre or e is None:
            return
        if not self.feld_hersteller.text().strip() and hersteller:
            self._sperre = True
            try:
                self.feld_hersteller.setText(hersteller)
            finally:
                self._sperre = False
        zeile = self.katalogliste.finden(self.feld_hersteller.text(), self.feld_artikelnummer.text())
        if zeile is not None:
            # wie „Verknüpfen“ im Katalogfenster, aber in den Entwurf (Block 108): Katalogfelder und, solange der
            # Name ein Vorschlag ist und nicht schon geändert, der Name aus Bezeichnung und Größe
            daten = zeile.katalogdaten()
            self._sperre = True
            try:
                for schluessel, feld in self.katalogfelder.items():
                    feld.setText(getattr(daten, schluessel))
                if "name" not in self._entwurf and self.ist_namensvorschlag(e):
                    name = name_aus_katalog(zeile.bezeichnung, zeile.groesse) or e.name
                    self.feld_name.setText(name)
                    self._entwurf_setzen("name", name)
            finally:
                self._sperre = False
        self._katalogfeld_fertig()

    def _katalogfeld_fertig(self) -> None:
        e = self.gewaehlt()
        if not self._sperre and e is not None:
            for schluessel, feld in self.katalogfelder.items():
                self._entwurf_setzen(schluessel, feld.text().strip())

    def kontextmenue(self, item: QListWidgetItem | None = None) -> str | None:
        """Rechtsklick auf ein Werkzeug (S88): wählt es, dann Foto in der Erfassung, Kontur exportieren …,
        Listen …, Katalog …, Standard entfernen (nur mit Standard) und Löschen …. Die Einträge sind die
        Aktionen der Leiste; was gerade nicht geht, steht deaktiviert da."""
        if item is not None and item.data(ROLLE_KENNUNG) and item is not self.liste.currentItem():
            self.liste.setCurrentItem(item)
        e = self.gewaehlt()
        if e is None:
            return None
        aktionen = [self.aktion_foto, None, self.aktion_kontur_exportieren, None,
                    self.aktion_listen, self.aktion_katalog]
        if e.hat_standard:
            aktionen += [None, self.aktion_standard_entfernen]
        aktionen += [None, self.aktion_loeschen]
        return km.zeigen(self.liste, aktionen, self.menue_abfrage)

    def _doppelklick(self) -> None:
        e = self.gewaehlt()
        if e is not None and self.verlassen_ok():          # die Erfassung verlässt den Reiter (Block 108)
            self.weiterbearbeiten.emit(e.kennung)

    def _foto_geklickt(self) -> None:
        e = self.gewaehlt()
        if e is not None and e.fotopfad is not None and self.verlassen_ok():
            self.foto_oeffnen.emit(str(e.fotopfad))

    # Ausführen, Melden, Verlauf

    def _wert_anlegen(self, liste: str, wert: str) -> bool:
        """Neuer Wert aus einem Detailfeld nach der Rückfrage „Neuen … anlegen?“ (Block 87): legt ihn in der Liste an
        (ein Schritt im Verlauf, Meldung); die Artikelnummer gehört zum eingetragenen Hersteller."""
        hersteller = self.feld_hersteller.text().strip()
        if liste == "artikelnummer" and not hersteller:
            self._melden(tx("bibliothek.meldung.erst_hersteller"))
            return False
        return self.listenwert_anlegen(liste, wert, hersteller if liste == "artikelnummer" else "")

    def _tags_fertig(self, tags: list) -> None:
        e = self.gewaehlt()
        if not self._sperre and e is not None:
            self._entwurf_setzen("tags", tags_bereinigen(tags))

    def _neu_ausgeblendet(self, _text: str) -> None:
        e = self.gewaehlt()
        if not self._sperre and e is not None:
            self.neu_ausblenden(e.kennung)

    def _melden(self, text: str) -> None:
        self.letzte_meldung = text
        self.meldung.emit(text)

    def _tun(self, aktion: Callable[[], object], art: str | None = None) -> bool:
        """Eine Änderung an der Bibliothek ausführen; Fehler kommen als Meldung, nicht als Absturz. Die anderen
        Ansichten bekommen eine Meldung am Ende (S76)."""
        if self.bib is None:
            self._melden(tx("bibliothek.meldung.nicht_geladen"))
            return False
        try:
            with self._eigene_aenderung(art):
                aktion()
        except (BibliotheksFehler, OSError, ValueError) as fehler:
            self._melden(str(fehler))
            self._anzeigen()
            return False
        return True

    @contextmanager
    def _eigene_aenderung(self, art: str | None = None):
        """Änderungen gebündelt melden; die eigene Anzeige baut der Aufrufer danach selbst auf."""
        bib = self.bib
        self._eigen += 1
        try:
            if bib is None:
                yield
            else:
                with bib.sammeln(art):
                    yield
        finally:
            self._eigen -= 1

    def _merken(self, name: str, zurueck: Callable[[], str | None], vor: Callable[[], str | None]) -> None:
        """Schritt ohne Kennung: Änderungen der Bibliothek verschmelzen nie."""
        def mit_nachlauf(wirkung):
            def laeuft() -> None:
                kennung = None
                try:
                    if self.bib is None:
                        raise BibliotheksFehler(tx("bibliothek.fehler.nicht_geladen"))
                    with self._eigene_aenderung():       # Rückgängig und Wiederholen melden sich auch (S76)
                        kennung = wirkung()
                except (BibliotheksFehler, OSError, ValueError) as fehler:
                    self._schrittfehler = tx("bibliothek.meldung.schritt_fehler", schritt=name, fehler=fehler)
                self._anzeigen(kennung)
            return laeuft
        self.verlauf.merken(Schritt(name, mit_nachlauf(zurueck), mit_nachlauf(vor)))
        self.verlauf_geaendert.emit()

    def rueckgaengig(self) -> Schritt | None:
        return self._schritt(self.verlauf.rueckgaengig,
                             lambda name: tx("bibliothek.verlauf.rueckgaengig", schritt=name),
                             lambda: tx("bibliothek.verlauf.nichts_rueckgaengig"))

    def wiederholen(self) -> Schritt | None:
        return self._schritt(self.verlauf.wiederholen, lambda name: tx("bibliothek.verlauf.wiederholt", schritt=name),
                             lambda: tx("bibliothek.verlauf.nichts_wiederholen"))

    def _schritt(self, ausfuehren, meldung: Callable[[str], str], nichts: Callable[[], str]) -> Schritt | None:
        self._schrittfehler = None
        schritt = ausfuehren()
        self.verlauf_geaendert.emit()
        if schritt is None:
            self._melden(nichts())
        else:
            self._melden(self._schrittfehler or meldung(schritt.name))
        return schritt

    # Einträge bearbeiten (S12)

    def umbenennen(self, kennung: str, name: str) -> bool:
        e = self.bib.eintraege.get(kennung) if self.bib else None
        neu = name.strip()
        if e is None or neu == e.name:
            return False
        alt = e.name
        if not self._tun(lambda: self.bib.umbenennen(kennung, neu)):
            return False

        def setzen(wert: str) -> str:
            self.bib.umbenennen(kennung, wert)
            return kennung
        self._merken(tx("bibliothek.schritt.umbenennen"), lambda: setzen(alt), lambda: setzen(neu))
        self._melden(tx("bibliothek.meldung.umbenannt", name=neu))
        self._anzeigen(kennung)
        return True

    def kategorie_setzen(self, kennung: str, kategorie: str) -> bool:
        """Kategorie des Eintrags; eine noch unbekannte Kategorie wird dabei angelegt, im selben Schritt (S18)."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        kategorie = kategorie.strip()
        if e is None or not kategorie or e.kategorie == kategorie:
            return False
        alt = e.kategorie
        neu = kategorie != OHNE_KATEGORIE and kategorie not in self.bib.kategorien

        def vor() -> str:
            if neu:
                self.bib.kategorie_anlegen(kategorie)
            self.bib.kategorie_setzen(kennung, kategorie)
            return kennung

        def zurueck() -> str:
            self.bib.kategorie_setzen(kennung, alt)
            if neu:
                self.bib.kategorie_loeschen(kategorie)
            return kennung
        if not self._tun(vor):
            return False
        self._merken(tx("bibliothek.schritt.kategorie_anlegen") if neu else tx("bibliothek.schritt.kategorie"),
                     zurueck, vor)
        self._melden(tx("bibliothek.meldung.kategorie_angelegt", kategorie=kategorie, name=e.name) if neu
                     else tx("bibliothek.meldung.kategorie_gesetzt", name=e.name,
                             kategorie=kategorie_anzeige(kategorie)))
        self._anzeigen(kennung)
        return True

    def hoehe_setzen(self, kennung: str, hoehe_mm: float | None) -> bool:
        """Höhe in mm; None oder 0 lässt sie leer (wird beim ersten Einsatz abgefragt)."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        neu = None if hoehe_mm is None or hoehe_mm <= 0 else round(float(hoehe_mm), 2)
        if e is None or e.hoehe_mm == neu:
            return False
        alt = e.hoehe_mm

        def setzen(wert: float | None) -> str:
            eintrag = self.bib.eintrag(kennung)
            eintrag.hoehe_mm = wert
            self.bib.speichern(eintrag)
            return kennung
        if not self._tun(lambda: setzen(neu)):
            return False
        self._merken(tx("bibliothek.schritt.hoehe"), lambda: setzen(alt), lambda: setzen(neu))
        self._melden(tx("bibliothek.meldung.hoehe", name=e.name, hoehe=_zahl(neu)) if neu is not None
                     else tx("bibliothek.meldung.hoehe_leer", name=e.name))
        self._anzeigen(kennung)
        return True

    def tags_setzen(self, kennung: str, tags) -> bool:
        """Tags des Werkzeugs ersetzen (S11a); ein Schritt im Verlauf, die anderen Ansichten bekommen die Meldung."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        neu = tags_bereinigen(tags)
        if e is None or neu == e.tags:
            return False
        alt = list(e.tags)

        def setzen(wert: list[str]) -> str:
            self.bib.tags_setzen(kennung, wert)
            return kennung
        if not self._tun(lambda: setzen(neu)):
            return False
        self._merken(tx("bibliothek.schritt.tags"), lambda: setzen(alt), lambda: setzen(neu))
        self._melden(tx("bibliothek.meldung.tags", name=e.name, tags=tx("befunde.trenner").join(neu)) if neu
                     else tx("bibliothek.meldung.tags_keine", name=e.name))
        self._anzeigen(kennung)
        return True

    def neu_ausblenden(self, kennung: str, ausgeblendet: bool = True) -> bool:
        """Chip „neu“ vor Ablauf der 24 Stunden aus- oder wieder einblenden (S11b); ein Schritt im Verlauf."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None or e.neu_ausgeblendet == ausgeblendet:
            return False

        def setzen(wert: bool) -> str:
            self.bib.neu_ausblenden(kennung, wert)
            return kennung
        if not self._tun(lambda: setzen(ausgeblendet)):
            return False
        self._merken(tx("bibliothek.schritt.neu_ausblenden") if ausgeblendet else tx("bibliothek.schritt.neu_einblenden"),
                     lambda: setzen(not ausgeblendet), lambda: setzen(ausgeblendet))
        self._melden(tx("bibliothek.meldung.neu_ausgeblendet", name=e.name) if ausgeblendet
                     else tx("bibliothek.meldung.neu_eingeblendet", name=e.name))
        self._anzeigen(kennung)
        return True

    # Einsatz für ein Werkzeug (Block 37, S22a, S33)

    def kontur_exportieren(self, kennung: str) -> list[Path]:
        """Nur die Kontur als DXF und/oder SVG über den Export-Dialog (Block 115, `FORMATE_KONTUR`): Ebene „Kontur“ roh
        wie gespeichert, Ebene „Tasche“ mit Standard-Offset (Block 86). Kein 3D-Körper, keine Höhenabfrage. Die
        Pfade kommen fertig aus `wahl.pfad`, damit ein Punkt im Namen bleibt."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None:
            return []
        from .einsatz_export import kontur_inhalt
        from .export import dxf_schreiben, svg_schreiben
        ordner = self.ablage.einsaetze if self.ablage is not None else Path.home()
        name = re.sub(r'[<>:"/\\|?*]', "_", e.name)
        wahl = gui_exportdialog.export_fragen(self, tx("bibliothek.kontur.titel"), gui_exportdialog.FORMATE_KONTUR,
                                              ordner / name, merk_schluessel=MERK_KONTUR, merker=self.export_merker)
        if wahl is None:
            return []
        schreiber = {"dxf": dxf_schreiben, "svg": svg_schreiben}
        pfade: list[Path] = []
        try:
            wahl.ordner.mkdir(parents=True, exist_ok=True)
            inhalt = kontur_inhalt(e)
            for schluessel in wahl.reihenfolge or sorted(wahl.formate):
                pfad = wahl.pfad(schluessel)
                schreiber[schluessel](inhalt, pfad)
                pfade.append(pfad)
        except Exception as fehler:                    # noqa: BLE001 – Offset und Schreiben melden vieles
            self._melden(tx("bibliothek.kontur.fehlgeschlagen", fehler=fehler))
            return pfade
        if len(pfade) == 2:
            self._melden(tx("bibliothek.kontur.exportiert_zwei", name=e.name, datei1=pfade[0].name,
                            datei2=pfade[1].name))
        else:
            self._melden(tx("bibliothek.kontur.exportiert", name=e.name, dateien=tx("befunde.trenner").join(p.name for p in pfade)))
        gui_exportdialog.export_erledigt()             # Spendenhinweis (Block 138)
        return pfade

    def loeschen(self, kennung: str) -> bool:
        """Nach Rückfrage löschen. Daten und Bild bleiben im Verlauf, Rückgängig legt den Eintrag mit gleicher Kennung an."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None:
            return False
        verwendet = self.verwendet_in(kennung)
        ordner = e.ordner.name if e.ordner else ""
        if verwendet:
            text = tx("bibliothek.loeschen.text_verwendet", name=e.name, ordner=ordner,
                      verwendet="\n".join(f"• {v}" for v in verwendet))
        else:
            text = tx("bibliothek.loeschen.text", name=e.name, ordner=ordner)
        if not self.rueckfrage(tx("bibliothek.loeschen.titel"), text):
            self._melden(tx("bibliothek.meldung.nicht_geloescht"))
            return False
        daten, bild = self._stand(e)
        name = e.name
        if not self._tun(lambda: self.bib.loeschen(kennung)):
            return False

        def wieder_loeschen() -> None:
            self.bib.loeschen(kennung)
        self._merken(tx("bibliothek.schritt.loeschen"), lambda: self._stand_setzen(daten, bild), wieder_loeschen)
        self._melden(tx("bibliothek.meldung.geloescht", name=name))
        self._anzeigen()
        return True

    def verwendung_vergessen(self) -> None:
        """Einsätze oder Schubladen haben sich geändert (S82): „Verwendet in“ neu bestimmen, und bei „nur unbenutzte“
        im Filter die Liste neu filtern."""
        self._verwendung_gemerkt.clear()
        self._bezuege = None
        if self.bib is not None and self.knopf_filter.zustand.nur_unbenutzt:
            self._liste_fuellen()
        if self.isVisible() and self.bib is not None and self.gewaehlt() is not None:   # sonst beim Zeigen
            self._verwendet_fuellen(self.gewaehlt().kennung)

    def _verwendung(self, kennung: str) -> list[Fundzeile]:
        """Wo das Werkzeug liegt, frisch aus den Ordnern Einsätze und Schubladen (S12, S49)."""
        if self.ablage is None:
            return []
        from . import schubladen as sb
        from .ablage import einsaetze
        from .bezuege import verwendung
        return verwendung(einsaetze(self.ablage), sb.lesen(self.ablage.schubladen), kennung)

    def verwendet_in(self, kennung: str) -> list[str]:
        """Zeilen für die Rückfrage beim Löschen, immer frisch gelesen."""
        return [z.text for z in self.verwendung(kennung)]

    def _verwendet_fuellen(self, kennung: str) -> None:
        """„Verwendet in“ in den Details. Gemerkt bis zum nächsten `laden`, weil die Suche bei jedem Tastendruck die
        Details neu füllt."""
        if kennung not in self._verwendung_gemerkt:
            self._verwendung_gemerkt[kennung] = self.verwendung(kennung)
        n = len(self._verwendung_gemerkt[kennung])          # Kurzfassung auch nach verwendung_vergessen
        self.gruppe_verwendet.kurz_setzen(tx("bibliothek.inspektor.stellen", n=n) if n else "")
        self.liste_verwendet.clear()
        for z in self._verwendung_gemerkt[kennung]:
            item = QListWidgetItem(z.text)
            item.setData(ROLLE_KENNUNG, [z.einsatz or "", z.schublade or ""])
            item.setToolTip(z.text)
            self.liste_verwendet.addItem(item)
        if not self.liste_verwendet.count():
            leer = QListWidgetItem(tx("bibliothek.verwendet.leer"))
            leer.setFlags(Qt.NoItemFlags)
            self.liste_verwendet.addItem(leer)

    def verwendet_texte(self) -> list[str]:
        """Zeilen unter „Verwendet in“, für Tests."""
        return [self.liste_verwendet.item(i).text() for i in range(self.liste_verwendet.count())]

    def verwendet_klicken(self, zeile: int) -> None:
        """Wie ein Klick auf eine Zeile unter „Verwendet in“."""
        self._verwendet_geklickt(self.liste_verwendet.item(zeile))

    def _verwendet_geklickt(self, item: QListWidgetItem | None) -> None:
        ziel = None if item is None else item.data(ROLLE_KENNUNG)
        if not ziel:
            return
        einsatz, schublade = ziel
        if not self.verlassen_ok():                        # der Sprung verlässt den Reiter (Block 108)
            return
        if schublade:
            self.schublade_zeigen.emit(schublade)
        elif einsatz:
            self.einsatz_zeigen.emit(einsatz)

    def werkzeug_zeigen(self, kennung: str) -> bool:
        """Werkzeug wählen, auch wenn Suche oder Filter es gerade ausblenden (beide werden dafür geleert)."""
        if self.bib is None or kennung not in self.bib.eintraege:
            return False
        if self.eintrag_waehlen(kennung):
            return True
        self._sperre = True
        try:
            self.feld_suche.clear()
            self.knopf_filter.zuruecksetzen(melden=False)
        finally:
            self._sperre = False
        self._liste_fuellen(kennung)
        return self.eintrag_waehlen(kennung)

    def _stand(self, e: Eintrag) -> tuple[dict, bytes | None]:
        """Alle Daten eines Eintrags samt Bildbytes, um ihn später genau so wieder anzulegen. Das Herkunftsfoto merkt
        sich die Ansicht: Rückgängig legt den Eintrag mit demselben `herkunft.bild` wieder an, also darf das
        Aufräumen der Fotos (Block 122) es nicht entfernen."""
        try:
            bild = e.bildpfad.read_bytes() if e.bildpfad is not None else None
        except OSError:
            bild = None
        daten = e.nach_json()
        foto = (daten.get("herkunft") or {}).get("bild") if isinstance(daten.get("herkunft"), dict) else None
        if isinstance(foto, str) and foto:
            self._verlauf_fotos.add(foto)
        return daten, bild

    def verlauf_fotos(self) -> list[str]:
        """Herkunftsfotos aller Stände im Verlauf (`herkunft.bild` wie gespeichert), für das Aufräumen (Block 122)."""
        return sorted(self._verlauf_fotos)

    def _stand_setzen(self, daten: dict, bild: bytes | None) -> str:
        """Eintrag aus einem gemerkten Stand anlegen oder überschreiben, mit gleicher Kennung und bitgleichem Bild."""
        eintrag = Eintrag.aus_json(daten)
        if eintrag.kategorie != OHNE_KATEGORIE and eintrag.kategorie not in self.bib.kategorien:
            eintrag.kategorie = OHNE_KATEGORIE              # Kategorie inzwischen von außen gelöscht
        self.bib.speichern(eintrag)
        pfad = eintrag.ordner / DATEI_BILD
        if bild is not None:
            pfad.write_bytes(bild)
        elif pfad.exists():
            pfad.unlink()
        return eintrag.kennung

    # Neu erfassen (S13)

    def eintrag_ersetzen(self, kennung: str, neu: Eintrag, bild: np.ndarray | None,
                         kategorie: str | None = None, schrittname: str | None = None,
                         hoehe_mm: float | None = None, katalog: Katalogdaten | None = None,
                         tags: list[str] | None = None, art: str | None = None, linie_entfernt: bool = False) -> bool:
        """Kontur, Innenkonturen, Hand-Vermerk, Bild samt Lage, Herkunft und Linienebene aus `neu`
        (`bibliothek.erfassung_uebernehmen`; ohne Linie in `neu` bleibt die alte, außer `linie_entfernt`, Block 144);
        Name, Kategorie, Höhe,
        Katalogdaten, Standard und Kennung bleiben. Beim Überschreiben aus der Übernahme ersetzen `kategorie`,
        `hoehe_mm` und jedes ausgefüllte Feld von `katalog` die alten Werte (S2); `tags` kommen zu den vorhandenen
        dazu (S11a). Mit der neuen Herkunft ist das Werkzeug wieder „neu“ (das Ausblenden gilt nicht mehr).
        Ein Schritt im Verlauf. `art` ist die Art der Änderungsmeldung („neu_erfasst“ oder „uebernommen“); ohne
        Angabe gilt „neu_erfasst“, wenn kein eigener `schrittname` kommt (Neu erfassen), sonst „uebernommen“."""
        if art is None:
            art = "neu_erfasst" if schrittname is None else "uebernommen"
        if schrittname is None:
            schrittname = tx("bibliothek.schritt.neu_erfassen")
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None:
            self._melden(tx("bibliothek.meldung.nicht_mehr_da"))
            return False
        vorher = self._stand(e)
        _versatz, drehung = angleichen(e.aussen, neu)

        def ersetzen() -> None:
            erfassung_uebernehmen(e, neu, linie_entfernt=linie_entfernt)
            if kategorie is not None:
                e.kategorie = kategorie
            if hoehe_mm is not None and hoehe_mm > 0:
                e.hoehe_mm = round(float(hoehe_mm), 2)
            e.katalog = katalog_zusammenfuehren(e.katalog, katalog)
            e.tags = tags_bereinigen([*e.tags, *(tags or [])])
            e.neu_ausgeblendet = False
            self.bib.speichern(e, bild)
            if bild is None and e.bildpfad is not None:
                e.bildpfad.unlink()
        if not self._tun(ersetzen, art):
            return False
        nachher = self._stand(e)
        self._merken(schrittname, lambda: self._stand_setzen(*vorher), lambda: self._stand_setzen(*nachher))
        hinweis = ""
        if drehung is not None and drehung > DREHUNG_HINWEIS_GRAD:
            grad = sprache.zahl(drehung, 0)
            hinweis = (tx("bibliothek.neu_erfasst.gedreht_standard", grad=grad) if e.hat_standard
                       else tx("bibliothek.neu_erfasst.gedreht", grad=grad))
        elif e.hat_standard:
            hinweis = tx("bibliothek.neu_erfasst.standard_pruefen")
        self._melden(saetze(tx("bibliothek.neu_erfasst.meldung", name=e.name), hinweis,
                            tx("bibliothek.neu_erfasst.rueckgaengig")))
        self._anzeigen(kennung)
        return True

    def standard_entfernen(self, kennung: str) -> bool:
        """Standard (S38) eines Eintrags löschen; ein Schritt im Verlauf. Einsätze bleiben unverändert."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None or not e.hat_standard:
            return False
        alt = e.standard

        def setzen(wert: dict | None) -> str:
            eintrag = self.bib.eintrag(kennung)
            eintrag.standard = wert
            self.bib.speichern(eintrag)
            return kennung
        if not self._tun(lambda: setzen(None)):
            return False
        self._merken(tx("bibliothek.schritt.standard_entfernen"), lambda: setzen(alt), lambda: setzen(None))
        self._melden(tx("bibliothek.meldung.standard_entfernt", name=e.name))
        self._anzeigen(kennung)
        return True

    # Katalog (S17)

    def kataloge_laden(self, pfade: list[str]) -> None:
        """Gemerkte Kataloge beim Programmstart laden; fehlende oder kaputte Dateien als Hinweis, nicht als Abbruch.
        Die Hinweise erscheinen in der Bibliothek, sobald sie geladen ist."""
        self.katalog_hinweise = []
        for pfad in pfade:
            try:
                self.kataloge.laden(pfad)
            except KatalogFehler as fehler:
                self.katalog_hinweise.append(tx("bibliothek.katalog.aus_liste", fehler=fehler))
        self.kataloge_geaendert.emit([str(p) for p in self.kataloge.pfade])
        if self.bib is not None:
            self._anzeigen()

    def katalog_laden(self, pfad: str | Path) -> bool:
        try:
            katalog = self.kataloge.laden(pfad)
        except KatalogFehler as fehler:
            self._melden(str(fehler))
            return False
        self.katalog_hinweise = [h for h in self.katalog_hinweise if Path(pfad).name not in h]
        self.kataloge_geaendert.emit([str(p) for p in self.kataloge.pfade])
        if katalog.meldungen:
            self._melden(tx("bibliothek.katalog.geladen_zeilen", name=katalog.name, eintraege=len(katalog.eintraege),
                            zeilen=len(katalog.meldungen)))
        else:
            self._melden(tx("bibliothek.katalog.geladen", name=katalog.name, eintraege=len(katalog.eintraege)))
        self._anzeigen()
        return True

    def katalog_entfernen(self, pfad: str | Path) -> None:
        self.kataloge.entfernen(pfad)
        self.kataloge_geaendert.emit([str(p) for p in self.kataloge.pfade])
        self._melden(tx("bibliothek.katalog.entfernt", name=Path(pfad).stem))

    @staticmethod
    def ist_namensvorschlag(e: Eintrag) -> bool:
        """Name noch so, wie ihn die Übernahme vorschlägt: „<Name des Herkunftsfotos> <Zahl>“ (S2). Die Kopie in
        Bibliothek/Fotos trägt den Originalnamen (Block 110), der Stamm gilt also auch beim relativen Pfad."""
        if not e.herkunft.bild:
            return False
        stamm = Path(e.herkunft.bild.replace("\\", "/")).stem
        return re.fullmatch(re.escape(stamm) + r" \d+", e.name) is not None

    def _katalog_setzen(self, kennung: str, katalog: Katalogdaten | None, name: str) -> str:
        e = self.bib.eintrag(kennung)
        e.katalog = None if katalog is None else replace(katalog)
        e.name = name
        self.bib.speichern(e)
        return kennung

    def katalog_verknuepfen(self, kennung: str, eintrag: KatalogEintrag) -> bool:
        """Katalogdaten übernehmen; die Bezeichnung (mit Größe) wird zum Namen, solange der Name ein Vorschlag ist."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None:
            return False
        alt = (None if e.katalog is None else replace(e.katalog), e.name)
        name = e.name
        if self.ist_namensvorschlag(e):
            name = name_aus_katalog(eintrag.bezeichnung, eintrag.groesse) or e.name
        neu = (eintrag.katalogdaten(), name)
        if not self._tun(lambda: self._katalog_setzen(kennung, *neu)):
            return False
        self._merken(tx("bibliothek.schritt.katalog_verknuepfen"), lambda: self._katalog_setzen(kennung, *alt),
                     lambda: self._katalog_setzen(kennung, *neu))
        self._melden(tx("bibliothek.meldung.verknuepft", name=name, hersteller=eintrag.hersteller,
                        artikelnummer=eintrag.artikelnummer))
        self._anzeigen(kennung)
        return True

    def katalog_aendern(self, kennung: str, katalog: Katalogdaten | None) -> bool:
        """Katalogdaten als Freitext setzen (S17); alle vier Felder leer heißt nicht verknüpft. Der Name bleibt.
        Ein Schritt im Verlauf, nichts, wenn sich nichts ändert."""
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None:
            return False
        if katalog is not None:
            katalog = Katalogdaten(katalog.hersteller.strip(), katalog.artikelnummer.strip(),
                                   katalog.bezeichnung.strip(), katalog.groesse.strip())
            if not any((katalog.hersteller, katalog.artikelnummer, katalog.bezeichnung, katalog.groesse)):
                katalog = None
        if katalog == e.katalog:
            return False
        alt = None if e.katalog is None else replace(e.katalog)
        name = e.name
        if not self._tun(lambda: self._katalog_setzen(kennung, katalog, name)):
            return False
        self._merken(tx("bibliothek.schritt.katalogdaten"), lambda: self._katalog_setzen(kennung, alt, name),
                     lambda: self._katalog_setzen(kennung, katalog, name))
        self._melden(tx("bibliothek.meldung.katalog_geloescht", name=name) if katalog is None
                     else tx("bibliothek.meldung.katalog_geaendert", name=name))
        self._anzeigen(kennung)
        return True

    def verknuepfung_loesen(self, kennung: str) -> bool:
        e = self.bib.eintraege.get(kennung) if self.bib else None
        if e is None or e.katalog is None:
            return False
        alt = replace(e.katalog)
        if not self._tun(lambda: self._katalog_setzen(kennung, None, e.name)):
            return False
        name = e.name
        self._merken(tx("bibliothek.schritt.verknuepfung_loesen"), lambda: self._katalog_setzen(kennung, alt, name),
                     lambda: self._katalog_setzen(kennung, None, name))
        self._melden(tx("bibliothek.meldung.verknuepfung_geloest", name=name))
        self._anzeigen(kennung)
        return True

    def katalog_zeigen(self) -> None:
        """Katalogfenster (nicht modal: man kann daneben Werkzeuge in der Bibliothek wählen)."""
        from .gui_katalog import KatalogDialog
        if self.katalog_dialog is None:
            self.katalog_dialog = KatalogDialog(self)
        self.katalog_dialog.fuellen()
        self.katalog_dialog.show()
        self.katalog_dialog.raise_()

    # Listen (S16, S83)

    def listenwerte(self, liste: str, hersteller: str = "") -> list[str]:
        """Angezeigte Werte einer Liste: gespeicherte, die der Werkzeuge und die der Herstellerlisten (CSV)."""
        if self.bib is None:
            return []
        return katalog_listenwerte(self.bib, liste, hersteller, self.kataloge,
                                   self.katalogliste if liste in ("hersteller", "bezeichnung", "artikelnummer")
                                   else None)

    def _listen_schritt(self, name: str, liste: str, aenderung: Callable[[], object], betroffen: list[str],
                        filter_wechsel: tuple[str, str] | None = None) -> bool:
        """Änderung an den Listen ausführen und als einen Schritt in den Verlauf legen (Rückgängig und Wiederholen
        stellen den gesicherten Stand der Listen und der betroffenen Werkzeuge her). `filter_wechsel` ist (alt, neu)
        des Kategorie-Filters, der einer Umbenennung folgt."""
        vorher = self.bib.listen_sicherung(betroffen, liste)
        if not self._tun(aenderung):
            return False
        nachher = self.bib.listen_sicherung(betroffen, liste)

        def setzen(sicherung: dict, von: str | None, nach: str | None) -> None:
            folgt = von is not None and self.filter_wert() == von
            self.bib.listen_wiederherstellen(sicherung)
            if folgt and nach is not None:
                self._filter_auf(nach)
        alt, neu = filter_wechsel if filter_wechsel else (None, None)
        self._merken(name, lambda: setzen(vorher, neu, alt), lambda: setzen(nachher, alt, neu))
        if alt is not None and self.filter_wert() == alt:
            self._filter_auf(neu)
        return True

    def listenwert_anlegen(self, liste: str, wert: str, hersteller: str = "") -> bool:
        """Neuen Wert in eine der fünf Listen aufnehmen (ein Schritt im Verlauf); Doppelte lehnt das Modell ab."""
        if self.bib is None:
            return False
        name = LISTENNAMEN[liste]
        wert = " ".join(wert.split())
        if not self._listen_schritt(tx("bibliothek.schritt.liste_anlegen", liste=name), liste, lambda: self.bib.listenwert_anlegen(liste, wert, hersteller),
                                    []):
            return False
        self._melden(tx("bibliothek.meldung.wert_angelegt", liste=name, wert=wert))
        self._anzeigen()
        return True

    def listenwert_umbenennen(self, liste: str, alt: str, neu: str, hersteller: str = "") -> bool:
        """Wert umbenennen; die Werkzeuge folgen. Sind welche betroffen, fragt die Ansicht vorher kurz nach."""
        if self.bib is None:
            return False
        name = LISTENNAMEN[liste]
        neu = " ".join(neu.split())
        if neu == alt:
            return False
        betroffen = self.bib.betroffene(liste, alt, hersteller)
        if betroffen and not self.rueckfrage(
                tx("bibliothek.rueckfrage.umbenennen.titel", liste=name),
                tx("bibliothek.rueckfrage.umbenennen.text", liste=name, alt=alt, neu=neu, n=len(betroffen))):
            self._melden(tx("bibliothek.meldung.nicht_umbenannt", liste=name))
            return False
        wechsel = (alt, neu) if liste == "kategorie" else None
        if not self._listen_schritt(tx("bibliothek.schritt.liste_umbenennen", liste=name), liste,
                                    lambda: self.bib.listenwert_umbenennen(liste, alt, neu, hersteller),
                                    betroffen, wechsel):
            return False
        self._melden(tx("bibliothek.meldung.wert_umbenannt_werkzeuge", liste=name, alt=alt, neu=neu, n=len(betroffen))
                     if betroffen else tx("bibliothek.meldung.wert_umbenannt", liste=name, alt=alt, neu=neu))
        self._anzeigen()
        return True

    def listenwert_loeschen(self, liste: str, wert: str, hersteller: str = "") -> bool:
        """Wert löschen; bei den Werkzeugen wird das Feld geleert (Kategorie: „Ohne Kategorie“), ein Tag entfernt.
        Sind welche betroffen, fragt die Ansicht vorher kurz nach."""
        if self.bib is None:
            return False
        name = LISTENNAMEN[liste]
        betroffen = self.bib.betroffene(liste, wert, hersteller)
        if betroffen:
            n = len(betroffen)
            if liste == "kategorie":
                text = tx("bibliothek.rueckfrage.loeschen.text_kategorie", liste=name, wert=wert, n=n,
                          ohne=kategorie_anzeige(OHNE_KATEGORIE))
            elif liste == "tag":
                text = tx("bibliothek.rueckfrage.loeschen.text_tag", liste=name, wert=wert, n=n)
            else:
                text = tx("bibliothek.rueckfrage.loeschen.text_feld", liste=name, wert=wert, n=n)
            if not self.rueckfrage(tx("bibliothek.rueckfrage.loeschen.titel", liste=name), text):
                self._melden(tx("bibliothek.meldung.nicht_geloescht_liste", liste=name))
                return False
        if not self._listen_schritt(tx("bibliothek.schritt.liste_loeschen", liste=name), liste, lambda: self.bib.listenwert_loeschen(liste, wert, hersteller),
                                    betroffen):
            return False
        self._melden(tx("bibliothek.meldung.wert_geloescht", liste=name, wert=wert))
        self._anzeigen()
        return True

    # Kategorien (S16), dünne Hüllen um die Listen

    def kategorie_anlegen(self, name: str) -> bool:
        return self.listenwert_anlegen("kategorie", name)

    def kategorie_umbenennen(self, alt: str, neu: str) -> bool:
        return self.listenwert_umbenennen("kategorie", alt, neu)

    def kategorie_loeschen(self, name: str) -> bool:
        return self.listenwert_loeschen("kategorie", name)

    def _filter_auf(self, kategorie: str) -> None:
        """Filter auf eine Kategorie stellen, die es vielleicht erst nach dem nächsten Anzeigen gibt (das Anzeigen
        danach füllt die Werte des Filters)."""
        self.knopf_filter.setzen(melden=False, kategorie=kategorie)

    def listen_dialog(self, liste: str = "kategorie") -> None:
        if self.bib is not None:
            ListenDialog(self, liste if liste in LISTEN else "kategorie").exec()

    def _frage_dialog(self, titel: str, text: str) -> str:
        box = QMessageBox(QMessageBox.Question, titel, text, parent=self)
        speichern = box.addButton(tx("bibliothek.knopf.speichern"), QMessageBox.AcceptRole)
        verwerfen = box.addButton(tx("bibliothek.knopf.verwerfen"), QMessageBox.DestructiveRole)
        abbrechen = box.addButton(tx("bibliothek.knopf.abbrechen"), QMessageBox.RejectRole)
        box.setDefaultButton(speichern)
        box.setEscapeButton(abbrechen)
        box.exec()
        return {speichern: "speichern", verwerfen: "verwerfen"}.get(box.clickedButton(), "abbrechen")

    def _rueckfrage_dialog(self, titel: str, text: str) -> bool:
        antwort = QMessageBox.question(self, titel, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return antwort == QMessageBox.Yes
