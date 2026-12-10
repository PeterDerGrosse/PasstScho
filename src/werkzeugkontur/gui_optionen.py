# SPDX-License-Identifier: GPL-3.0-or-later
"""Optionen-Dialog (S73): Einstellungen je Rechner, geöffnet über das Zahnrad oben rechts.

Der Dialog arbeitet auf einer Kopie der Optionen und liefert mit `ergebnis()` die neuen Werte; anwenden und
speichern macht das Hauptfenster.

Aufbau seit Block 126 (Lastenheft UI15): links eine Navigation mit den Bereichen aus `BEREICHE`, rechts je Bereich
eine Seite (QStackedWidget) mit Titel und Karten, die bei Bedarf senkrecht scrollt. Unten ein fester Fuß mit Version,
„Abbrechen“ und der blauen Hauptaktion „Übernehmen“. Der Dialog hat eine feste Größe (`BREITE` × `HOEHE`), kleiner
nur, wenn der Bildschirm es verlangt. Alle Seiten werden beim Bau angelegt; die Methoden `_seite_<bereich>` bauen sie.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from . import __version__, programm, sprache, stil
from . import ablage as ab
from . import bibliothek as bib
from . import bibliothek_export as be
from . import drucker as dr
from . import einsatzmodell as em
from . import gridmass as gm
from . import sicherung as si
from .einsatzmodell import (BODEN_AUS, EINLAGE_SPIEL_MAX_MM, EINLAGE_SPIEL_MIN_MM, FARBSCHICHT_MAX_MM,
                            FARBSCHICHT_MIN_MM, MINDESTMODUL_MAX_MM, MINDESTMODUL_MIN_MM)
from .bausteine import ROLLE_MASSE, ROLLE_NAME, FarbbodenAuswahl, feldzeile, gefahr_knopf, hauptaktion, knopf
from .bausteine import experten_dialog, nur_experte
from .anzeigetexte import Texte
from .optionen import DRUCKBETT_MAX_MM, DRUCKBETT_MIN_MM, Optionen
from .sprache import tx, zahl
from .korrektur import ist_korrekturdatei
from .stil import farbe


def groesse_text(byte: int) -> str:
    """Dateigröße kurz: „840 KB“, „12,4 MB“."""
    if byte < 1024 * 1024:
        return tx("optionen.groesse.kb", n=max(1, round(byte / 1024)))
    return tx("optionen.groesse.mb", wert=zahl(byte / 1024 / 1024, 1))


# Feste Größe (Block 126): passt auf 1440 × 900 bei 125 % (1152 × 720 logisch, abzüglich Taskleiste und Titelleiste)
BREITE = 860
HOEHE = 600
GROESSE_MINDESTENS = 300     # kleiner wird der Dialog auch auf winzigen Bildschirmen nicht
NAV_BREITE = 180             # Navigation links, breiter, wenn ein übersetzter Bereich mehr braucht
RAND = 24                    # Rand der Seiten links und rechts
BESCHRIFTUNG_HOECHSTENS = 150   # Beschriftungen vor Feldern: so breit wie die längste der Seite, darüber Umbruch

PFAD_MINDESTBREITE = 120     # Pfade kürzen in der Mitte (Block 124: 180); bei voller Größe sind sie über 250 px breit,
                             # 120 lässt die Seite Sicherung bis 700 px Dialogbreite ohne waagrechten Bildlauf

ROLLE_STANDARD = Qt.UserRole + 10    # Druckerliste: Zeile des Standarddruckers

# Sätze um die Bereiche der Bibliotheken als ganze Sätze je Bereich (Block 123): Artikel, Beugung und Wortstellung
# hängen in anderen Sprachen am Namen
_EXPORT_ZUGANG = Texte({be.WERKZEUGE: lambda: tx("optionen.bibliotheken.exportieren_zugang.werkzeuge"),
                        be.EINSAETZE: lambda: tx("optionen.bibliotheken.exportieren_zugang.einsaetze"),
                        be.SCHUBLADEN: lambda: tx("optionen.bibliotheken.exportieren_zugang.schubladen")})
_IMPORT_ZUGANG = Texte({be.WERKZEUGE: lambda: tx("optionen.bibliotheken.importieren_zugang.werkzeuge"),
                        be.EINSAETZE: lambda: tx("optionen.bibliotheken.importieren_zugang.einsaetze"),
                        be.SCHUBLADEN: lambda: tx("optionen.bibliotheken.importieren_zugang.schubladen")})
_EXPORTIERT: dict[str, Callable[[Path], str]] = {
    be.WERKZEUGE: lambda pfad: tx("optionen.bibliotheken.exportiert.werkzeuge", pfad=pfad),
    be.EINSAETZE: lambda pfad: tx("optionen.bibliotheken.exportiert.einsaetze", pfad=pfad),
    be.SCHUBLADEN: lambda pfad: tx("optionen.bibliotheken.exportiert.schubladen", pfad=pfad)}


class PfadLabel(QLabel):
    """Einzeiliger Pfad, der bei Platzmangel in der Mitte kürzt statt den Dialog zu verbreitern oder auf „C:“
    umzubrechen (Block 124). `text()` liefert den vollen Pfad, der Tooltip zeigt ihn; angezeigt (und mit der Maus
    markierbar) ist die gekürzte Fassung, solange der Platz nicht reicht."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._voll = ""
        self.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.setText(text)

    def text(self) -> str:
        return self._voll

    def setText(self, text: str) -> None:  # noqa: N802
        self._voll = text
        self.setToolTip(text)
        self._kuerzen()

    def _kuerzen(self) -> None:
        breite = self.contentsRect().width()
        QLabel.setText(self, self.fontMetrics().elidedText(self._voll, Qt.ElideMiddle, max(breite, 1)))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._kuerzen()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.FontChange:
            self._kuerzen()

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(PFAD_MINDESTBREITE, super().minimumSizeHint().height())

    def sizeHint(self) -> QSize:  # noqa: N802
        breite = self.fontMetrics().horizontalAdvance(self._voll) + 4
        return QSize(max(PFAD_MINDESTBREITE, min(breite, 360)), super().sizeHint().height())


class DruckerZeile(QStyledItemDelegate):
    """Zeile der Druckerliste (Block 126) wie die Listen der Bibliotheken: Name, darunter gedämpft Druckbett,
    Slicer und Farbigkeit, beim Standarddrucker rechts das Abzeichen „Standard“. Der Text des Eintrags bleibt die
    ganze Zeile (Screenreader, Tooltip, Tests); gezeichnet wird aus `ROLLE_NAME`, `ROLLE_MASSE`, `ROLLE_STANDARD`."""

    HOEHE = 52

    def sizeHint(self, option, _index) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), self.HOEHE)

    def paint(self, p: QPainter, option, index) -> None:
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        rahmen = QRectF(option.rect).adjusted(0.5, 1.5, -0.5, -1.5)
        gewaehlt = bool(option.state & QStyle.State_Selected)
        fokus = gewaehlt and option.widget is not None and option.widget.hasFocus()
        if gewaehlt:
            p.setPen(QPen(farbe("akzent") if fokus else farbe("nav_an_rand"), 2 if fokus else 1))
            p.setBrush(farbe("nav_an_grund"))
            p.drawRoundedRect(rahmen, 8, 8)
        elif option.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("karte_hover"))
            p.drawRoundedRect(rahmen, 8, 8)
        links = rahmen.left() + 12
        rechts = rahmen.right() - 12
        if index.data(ROLLE_STANDARD):
            marke = QFont(option.font)
            marke.setPixelSize(stil.SCHRIFT["mini"])
            marke.setWeight(QFont.DemiBold)
            text = tx("optionen.drucker.standard_marke")
            breite = QFontMetricsF(marke).horizontalAdvance(text) + 16
            abzeichen = QRectF(rechts - breite, rahmen.center().y() - 11, breite, 22)
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("karte"))
            p.drawRoundedRect(abzeichen, 6, 6)
            p.setFont(marke)
            p.setPen(farbe("link"))
            p.drawText(abzeichen, Qt.AlignCenter, text)
            rechts = abzeichen.left() - 8
        breite = max(rechts - links, 1.0)
        name = QFont(option.font)
        name.setPixelSize(stil.SCHRIFT["normal"])
        name.setWeight(QFont.DemiBold)
        p.setFont(name)
        p.setPen(farbe("text"))
        text = QFontMetricsF(name).elidedText(index.data(ROLLE_NAME) or "", Qt.ElideRight, breite)
        p.drawText(QRectF(links, rahmen.top() + 7, breite, 20), Qt.AlignLeft | Qt.AlignVCenter, text)
        zweite = QFont(option.font)
        zweite.setPixelSize(stil.SCHRIFT["klein"])
        p.setFont(zweite)
        p.setPen(farbe("text_gedaempft"))
        text = QFontMetricsF(zweite).elidedText(index.data(ROLLE_MASSE) or "", Qt.ElideRight, breite)
        p.drawText(QRectF(links, rahmen.top() + 27, breite, 18), Qt.AlignLeft | Qt.AlignVCenter, text)
        p.restore()


def _gedaempft(text: str) -> QLabel:
    """Erklärender Text in gedämpfter Farbe, umbrechend."""
    label = QLabel(text)
    label.setProperty("rolle", "gedaempft")
    label.setWordWrap(True)
    return label


def _zeile(*widgets, abstand: int = 8) -> QHBoxLayout:
    """Waagrechte Zeile; None steht für einen Dehner."""
    zeile = QHBoxLayout()
    zeile.setContentsMargins(0, 0, 0, 0)
    zeile.setSpacing(abstand)
    for w in widgets:
        if w is None:
            zeile.addStretch(1)
        else:
            zeile.addWidget(w)
    return zeile


def _karte(titel: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    """Karte einer Seite (Grund karte, Ecken 12 px), wahlweise mit Titel wie eine Gruppe im Inspektor."""
    rahmen = QFrame()
    rahmen.setObjectName("karte")
    spalte = QVBoxLayout(rahmen)
    spalte.setContentsMargins(16, 14, 16, 16)
    spalte.setSpacing(8)
    if titel:
        label = QLabel(titel)
        label.setObjectName("gruppentitel")
        spalte.addWidget(label)
        rahmen.setAccessibleName(titel)
    return rahmen, spalte


def _stil_lokal() -> str:
    """Was nur der Dialog braucht, aus den Tokens: Navigation, Seitentitel, Fuß. Hängt an `wurzel`, nicht am Dialog,
    damit ein setStyleSheet am Dialog es nicht ersetzt."""
    f = {name: stil.css(name) for name in stil.FARBEN}
    return f"""
QFrame#optionennavflaeche {{ background: {f["panel"]}; border: none; border-right: 1px solid {f["rahmen"]}; }}
QListWidget#optionennav {{ background: transparent; border: none; outline: none; }}
QListWidget#optionennav::item {{ min-height: 34px; padding: 0 12px; margin: 1px 0; border-radius: 8px;
    border: 1px solid transparent; color: {f["text_hell"]}; }}
QListWidget#optionennav::item:hover {{ background: {f["karte"]}; color: {f["text"]}; }}
QListWidget#optionennav::item:selected {{ background: {f["nav_an_grund"]}; border: 1px solid {f["nav_an_rand"]};
    color: {f["nav_an_text"]}; }}
/* Fokus 2 px statt 1 px Rand: Polster und Höhe 1 px kleiner, damit der Text nicht springt */
QListWidget#optionennav::item:selected:focus {{ border: 2px solid {f["akzent"]}; padding: 0 11px; min-height: 32px; }}
QLabel#seitentitel {{ color: {f["text"]}; font-size: 18px; font-weight: 600; }}
QFrame#optionenfuss {{ background: {f["panel"]}; border: none; border-top: 1px solid {f["rahmen"]}; }}
QFrame#optionenfuss QLabel {{ background: transparent; }}
QPushButton#knopf_abbrechen {{ min-height: {stil.HOEHE_HAUPTAKTION - 2}px; }}
QPushButton#knopf_abbrechen:focus {{ min-height: {stil.HOEHE_HAUPTAKTION - 4}px; }}
QListWidget#druckerliste:focus {{ border: 2px solid {f["akzent"]}; padding: 3px; }}
"""


class OptionenDialog(QDialog):
    # Bereiche der Navigation in dieser Reihenfolge; je Bereich baut `_seite_<bereich>` die Seite
    BEREICHE = ("allgemein", "ablage", "sicherung", "bibliotheken", "drucker", "einsatz")
    zuletzt = "allgemein"      # zuletzt gewählter Bereich, gilt für die Sitzung (Klassenattribut)
    ueber_gewuenscht = Signal()             # Knopf „Über PasstScho und Lizenzen …“ (Karte Unterstützen)
    bibliothek_importiert = Signal(str)     # Bereich (`bibliothek_export.WERKZEUGE` usw.), wenn der Import etwas geändert hat

    def __init__(self, optionen: Optionen, parent: QWidget | None = None, bereich: str | None = None) -> None:
        """`bereich`: mit diesem Bereich öffnen (z. B. "sicherung"), sonst mit dem zuletzt gewählten."""
        super().__init__(parent)
        experten_dialog(self)          # Block 144: angemeldete Zeilen beim Schließen abmelden
        self.setWindowTitle(tx("optionen.titel"))
        self.setModal(True)
        self.optionen = optionen
        self._sperre = False
        # Ordnerwahl, für Tests ersetzbar
        self.ordner_abfrage: Callable[[Path], Path | None] = self._ordner_dialog
        self.ziel_abfrage: Callable[[int, Path | None], Path | None] = self._ziel_dialog
        self.zip_abfrage: Callable[[Path | None], Path | None] = self._zip_dialog
        self.neuer_ordner_abfrage: Callable[[Path], Path | None] = self._neuer_ordner_dialog
        # Export und Import ganzer Bibliotheken (S86), für Tests ersetzbar
        self.export_abfrage: Callable[[str, Path], Path | None] = self._export_dialog       # (Bereich, Vorschlag)
        self.import_abfrage: Callable[[str], Path | None] = self._import_dialog             # (Bereich)
        self.konflikt_abfrage: Callable[[int], str | None] = self._konflikt_dialog          # (Zahl) -> ERSETZEN, UEBERSPRINGEN, None
        self.meldung: Callable[[str, str], None] = self._meldung_dialog     # (Titel, Text), für Tests ersetzbar
        # Fotos aufräumen (Block 122): Fotos, die nur das Programm im Speicher hält (Verlauf, offenes Bild); setzt
        # das Hauptfenster. Rückfrage (Titel, Text) -> bool und Papierkorb (Pfad) -> bool für Tests ersetzbar
        self.foto_verweise: Callable[[], list[str]] = list
        self.rueckfrage: Callable[[str, str], bool] = self._rueckfrage_dialog
        self.papierkorb: Callable[[Path], bool] | None = None
        # Drucker anlegen oder ändern: (Vorlage, Namen der übrigen) -> neuer Drucker oder None, für Tests ersetzbar
        self.drucker_abfrage: Callable[[dr.Drucker, list[str]], dr.Drucker | None] = self._drucker_dialog
        self._groesse_beim_zeigen = False
        self._beschriftungen: dict[str, list[QWidget]] = {}     # je Bereich, gleich breit (`_beschriftungen_angleichen`)
        self._baut = ""

        # Wurzel trägt den eigenen Stil; darin Navigation | Seiten, darunter der Fuß
        self.wurzel = QWidget()
        self.wurzel.setObjectName("optionenwurzel")
        self.wurzel.setStyleSheet(_stil_lokal())
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.addWidget(self.wurzel)
        spalte = QVBoxLayout(self.wurzel)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        koerper = QHBoxLayout()
        koerper.setContentsMargins(0, 0, 0, 0)
        koerper.setSpacing(0)
        spalte.addLayout(koerper, 1)

        flaeche = QFrame()
        flaeche.setObjectName("optionennavflaeche")
        nav_layout = QVBoxLayout(flaeche)
        nav_layout.setContentsMargins(10, 16, 10, 16)
        self.navigation = QListWidget()
        self.navigation.setObjectName("optionennav")
        self.navigation.setAccessibleName(tx("optionen.navigation_zugang"))
        self.navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.navigation.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.navigation.setFrameShape(QFrame.NoFrame)
        nav_layout.addWidget(self.navigation)
        self.nav_flaeche = flaeche
        koerper.addWidget(flaeche)

        self.seiten = QStackedWidget()
        self.seiten.setObjectName("optionenseiten")
        self.scrolls: dict[str, QScrollArea] = {}
        self.seiten_inhalt: dict[str, QWidget] = {}
        for schluessel in self.BEREICHE:
            self._baut = schluessel
            titel, karten = getattr(self, f"_seite_{schluessel}")()
            self.seiten.addWidget(self._seite_bauen(schluessel, titel, karten))
            item = QListWidgetItem(titel)
            item.setData(Qt.UserRole, schluessel)
            self.navigation.addItem(item)
        self._baut = ""
        koerper.addWidget(self.seiten, 1)

        fuss = QFrame()
        fuss.setObjectName("optionenfuss")
        self.fuss = fuss
        zeile = QHBoxLayout(fuss)
        zeile.setContentsMargins(16, 12, 16, 12)
        zeile.setSpacing(8)
        self.label_version = QLabel(tx("optionen.version", name=programm.NAME, version=__version__))
        self.label_version.setProperty("rolle", "gedaempft")
        zeile.addWidget(self.label_version)
        zeile.addStretch(1)
        self.knopf_abbrechen = knopf(tx("optionen.knopf.abbrechen"))
        self.knopf_abbrechen.setObjectName("knopf_abbrechen")
        self.knopf_abbrechen.clicked.connect(self.reject)
        self.knopf_uebernehmen = hauptaktion(tx("optionen.knopf.uebernehmen"))
        self.knopf_uebernehmen.clicked.connect(self.accept)
        zeile.addWidget(self.knopf_abbrechen)
        zeile.addWidget(self.knopf_uebernehmen)
        spalte.addWidget(fuss)
        # Enter übernimmt, Esc bricht ab (QDialog). Erst jetzt, mit dem Dialog als Vorfahr: sonst merkt sich der
        # Dialog den Standardknopf nicht und nimmt beim Zeigen den ersten Knopf der ersten Seite
        self.knopf_uebernehmen.setDefault(True)

        self.navigation.currentRowChanged.connect(self._bereich_gewechselt)
        self.navigation.itemSelectionChanged.connect(self._auswahl_halten)
        start = bereich if bereich in self.BEREICHE else (
            OptionenDialog.zuletzt if OptionenDialog.zuletzt in self.BEREICHE else self.BEREICHE[0])
        self.navigation.setCurrentRow(self.BEREICHE.index(start))
        self.navigation.setFocus()

        self._drucker_anzeigen(optionen.standard)
        self._sicherung_anzeigen()
        self.groesse_anpassen()

    # Aufbau

    def _seite_bauen(self, schluessel: str, titel: str, karten: list[QWidget]) -> QWidget:
        """Seite: Titel oben fest, darunter die Karten in einer Scrollfläche (senkrecht bei Bedarf; waagrecht nur,
        wenn der Bildschirm schmaler ist als der Inhalt)."""
        seite = QWidget()
        seite.setObjectName(f"seite_{schluessel}")
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        kopf = QLabel(titel)
        kopf.setObjectName("seitentitel")
        kopf.setContentsMargins(RAND, 12, RAND, 8)
        spalte.addWidget(kopf)
        inhalt = QWidget()
        inhalt.setObjectName("seiteninhalt")
        lay = QVBoxLayout(inhalt)
        lay.setContentsMargins(RAND, 0, RAND, 12)
        lay.setSpacing(10)
        for karte_ in karten:
            lay.addWidget(karte_)
        lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setObjectName("seitenscroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setFocusPolicy(Qt.NoFocus)              # kein Tab-Stopp; Tab in ein Feld scrollt es sichtbar
        scroll.setWidget(inhalt)
        inhalt.setAutoFillBackground(False)            # setWidget schaltet es ein: sonst heller Grund (Fusion)
        scroll.viewport().setAutoFillBackground(False)
        spalte.addWidget(scroll, 1)
        self.scrolls[schluessel] = scroll
        self.seiten_inhalt[schluessel] = inhalt
        return seite

    def _feldzeile(self, beschriftung: str, *felder) -> QWidget:
        """Zeile wie im Inspektor (`bausteine.feldzeile`): Beschriftung links, gleich breit je Seite; leerer Text
        lässt die Spalte frei (Hinweise und Stand unter einem Feld)."""
        zeile = feldzeile(beschriftung, *felder)
        self._beschriftungen.setdefault(self._baut, []).append(zeile.beschriftung)
        return zeile

    def _beschriftungen_angleichen(self) -> None:
        """Beschriftungen einer Seite so breit wie die längste (höchstens `BESCHRIFTUNG_HOECHSTENS`, darüber bricht
        sie um), auch übersetzt (Block 124)."""
        for labels in self._beschriftungen.values():
            breiten = []
            for label in labels:
                label.ensurePolished()
                text = label.text() if isinstance(label, QLabel) else ""
                breiten.append(label.fontMetrics().horizontalAdvance(text) + 2 if text else 0)
            breite = min(max(breiten + [40]), BESCHRIFTUNG_HOECHSTENS)
            for label, noetig in zip(labels, breiten):
                label.setFixedWidth(breite)
                if isinstance(label, QLabel):          # Umschalten verwirft den gemerkten minimumSizeHint
                    label.setWordWrap(False)
                    label.setWordWrap(noetig > breite)

    def _nav_angleichen(self) -> None:
        """Navigation so breit, dass der längste Bereich hineinpasst, mindestens `NAV_BREITE`."""
        self.navigation.ensurePolished()
        metrik = self.navigation.fontMetrics()
        text = max(metrik.horizontalAdvance(self.navigation.item(i).text()) for i in range(self.navigation.count()))
        rand = self.nav_flaeche.layout().contentsMargins()
        self.nav_flaeche.setFixedWidth(max(NAV_BREITE, text + 2 * 12 + 4 + rand.left() + rand.right() + 12))

    # Bereiche

    @property
    def bereich(self) -> str:
        """Gewählter Bereich, z. B. "drucker"."""
        return self.BEREICHE[max(self.navigation.currentRow(), 0)]

    def bereich_zeigen(self, bereich: str) -> None:
        self.navigation.setCurrentRow(self.BEREICHE.index(bereich))

    def _auswahl_halten(self) -> None:
        """Strg+Klick auf den gewählten Bereich hebt die Auswahl auf (Einfachauswahl in Qt); dann wieder wählen."""
        if not self.navigation.selectedItems() and self.navigation.currentItem() is not None:
            self.navigation.currentItem().setSelected(True)

    def farben_neu(self) -> None:
        """Farbmodus gewechselt, während der Dialog offen ist (`Hauptfenster.farbmodus_anwenden`, etwa „Wie Windows“
        und Windows schaltet um): den eigenen Stil aus den neuen Tokens setzen. Die Druckerliste liest die Farben
        beim Zeichnen."""
        self.wurzel.setStyleSheet(_stil_lokal())
        self.liste_drucker.viewport().update()

    def _bereich_gewechselt(self, zeile: int) -> None:
        if 0 <= zeile < len(self.BEREICHE):
            self.seiten.setCurrentIndex(zeile)
            OptionenDialog.zuletzt = self.BEREICHE[zeile]

    # Größe

    def groesse_anpassen(self, verfuegbar: int | None = None, verfuegbar_breite: int | None = None) -> None:
        """Feste Größe `BREITE` × `HOEHE` (Block 126); nur wenn der Bildschirm kleiner ist (`verfuegbar` Höhe,
        `verfuegbar_breite` Breite, sonst vom Bildschirm abzüglich 40 px, für Tests setzbar), so groß wie er.
        Längere Seiten scrollen in sich, der Fuß bleibt stehen. Mehrfach aufrufbar, gleiches Ergebnis."""
        self.ensurePolished()                          # Schrift und Abstände aus dem Stylesheet des Hauptfensters
        self._beschriftungen_angleichen()
        self._nav_angleichen()
        bildschirm = self._bildschirm()
        bereich = bildschirm.availableGeometry() if bildschirm is not None else None
        if verfuegbar is None:
            verfuegbar = bereich.height() - 40 if bereich is not None else HOEHE
        if verfuegbar_breite is None:
            verfuegbar_breite = bereich.width() - 40 if bereich is not None else BREITE
        breite = max(min(BREITE, verfuegbar_breite), GROESSE_MINDESTENS)
        hoehe = max(min(HOEHE, verfuegbar), GROESSE_MINDESTENS)
        self.setFixedSize(breite, hoehe)

    def _bildschirm(self):
        eltern = self.parentWidget()
        return eltern.screen() if eltern is not None else self.screen()

    def im_bildschirm_halten(self) -> None:
        """Dialog ganz in den verfügbaren Bereich des Bildschirms schieben (z. B. nach dem Zentrieren über dem
        Hauptfenster)."""
        bildschirm = self._bildschirm()
        if bildschirm is None:
            return
        bereich = bildschirm.availableGeometry()
        rahmen = self.frameGeometry()
        x = min(max(rahmen.x(), bereich.left()), max(bereich.left(), bereich.right() + 1 - rahmen.width()))
        y = min(max(rahmen.y(), bereich.top()), max(bereich.top(), bereich.bottom() + 1 - rahmen.height()))
        if (x, y) != (rahmen.x(), rahmen.y()):
            self.move(self.pos() + QPoint(x - rahmen.x(), y - rahmen.y()))

    def showEvent(self, event) -> None:  # noqa: N802
        if not self._groesse_beim_zeigen:              # erst jetzt steht der Bildschirm fest
            self._groesse_beim_zeigen = True
            self.groesse_anpassen()
        super().showEvent(event)
        self.im_bildschirm_halten()

    # Allgemein: Sprache und Farbmodus

    def _seite_allgemein(self) -> tuple[str, list[QWidget]]:
        """Sprache (Block 123): „Wie Windows“ oder eine der übersetzten Sprachen, gilt nach einem Neustart (den
        Hinweis gibt das Hauptfenster beim Übernehmen). Farbmodus (Block 120): dunkel, hell oder wie Windows, wirkt
        mit „Übernehmen“ sofort."""
        karte_, spalte = _karte()
        self.auswahl_sprache = QComboBox()
        self.auswahl_sprache.setAccessibleName(tx("optionen.darstellung.sprache"))
        self.auswahl_sprache.setToolTip(tx("optionen.darstellung.sprache_tipp"))
        for code, name in sprache.auswahl():
            self.auswahl_sprache.addItem(name, code)
        index = self.auswahl_sprache.findData(self.optionen.sprache)
        if index < 0:                       # nicht (mehr) wählbar: „Wie Windows“ zeigen und auch so speichern
            self.optionen = replace(self.optionen, sprache="")
            index = 0
        self.auswahl_sprache.setCurrentIndex(index)
        self.auswahl_sprache.currentIndexChanged.connect(
            lambda _i: setattr(self, "optionen", replace(self.optionen,
                                                         sprache=self.auswahl_sprache.currentData() or "")))
        zeile = self._feldzeile(tx("optionen.darstellung.sprache"), _zeile(self.auswahl_sprache, None))
        self.label_sprache = zeile.beschriftung
        spalte.addWidget(zeile)
        self.hinweis_sprache = _gedaempft(tx("optionen.darstellung.sprache_hinweis"))
        spalte.addWidget(self._feldzeile("", self.hinweis_sprache))
        # enger als die anderen Karten, damit die Zeile Expertenmodus ohne Bildlauf passt (Block 144)
        spalte.setSpacing(6)
        spalte.setContentsMargins(16, 8, 16, 10)

        self.auswahl_farbmodus = QComboBox()
        self.auswahl_farbmodus.setAccessibleName(tx("optionen.darstellung.farbmodus"))
        modi = {"dunkel": tx("optionen.darstellung.modus.dunkel"), "hell": tx("optionen.darstellung.modus.hell"),
                "system": tx("optionen.darstellung.modus.system")}
        for schluessel, text in stil.MODI.items():
            self.auswahl_farbmodus.addItem(modi.get(schluessel, text), schluessel)
        index = self.auswahl_farbmodus.findData(self.optionen.farbmodus)
        self.auswahl_farbmodus.setCurrentIndex(max(index, 0))
        self.auswahl_farbmodus.setToolTip(tx("optionen.darstellung.farbmodus_tipp"))
        self.auswahl_farbmodus.currentIndexChanged.connect(
            lambda _i: setattr(self, "optionen", replace(self.optionen,
                                                         farbmodus=self.auswahl_farbmodus.currentData())))
        # gleich breit wie die Sprache, damit beide Felder untereinander bündig stehen
        for feld in (self.auswahl_sprache, self.auswahl_farbmodus):
            feld.setMinimumWidth(200)
        spalte.addWidget(self._feldzeile(tx("optionen.darstellung.farbmodus"), _zeile(self.auswahl_farbmodus, None)))
        spalte.addWidget(self._feldzeile("", _gedaempft(tx("optionen.darstellung.farbmodus_hinweis"))))
        # Expertenmodus (Block 144): wie der Schalter in der Kopfleiste, wirkt mit „Übernehmen“ sofort
        self.schalter_experte = QCheckBox(tx("optionen.darstellung.experte"))
        self.schalter_experte.setToolTip(tx("optionen.darstellung.experte_tipp"))
        self.schalter_experte.setChecked(self.optionen.expertenmodus)
        self.schalter_experte.toggled.connect(
            lambda an: setattr(self, "optionen", replace(self.optionen, expertenmodus=bool(an))))
        spalte.addWidget(self._feldzeile(tx("optionen.darstellung.oberflaeche"), _zeile(self.schalter_experte, None)))
        return tx("optionen.allgemein.titel"), [karte_, self._karte_internet(), self._karte_unterstuetzen()]

    def _karte_internet(self) -> QFrame:
        """Versionssuche und Spendenhinweis (Block 138): die einzige Internetverbindung des Programms ist abschaltbar,
        der Spendenhinweis auch für immer."""
        karte_, spalte = _karte(tx("optionen.internet.titel"))
        spalte.setContentsMargins(16, 10, 16, 12)      # enger, Allgemein ohne Bildlauf auch in Französisch (Block 144)
        spalte.setSpacing(6)
        self.schalter_versionssuche = QCheckBox(tx("optionen.internet.versionssuche"))
        self.schalter_versionssuche.setToolTip(tx("optionen.internet.versionssuche_tipp"))
        self.schalter_versionssuche.setChecked(self.optionen.versionssuche)
        self.schalter_versionssuche.toggled.connect(
            lambda an: setattr(self, "optionen", replace(self.optionen, versionssuche=an)))
        spalte.addWidget(self.schalter_versionssuche)
        spalte.addWidget(_gedaempft(tx("optionen.internet.versionssuche_hinweis")))
        spalte.addSpacing(0)
        self.schalter_spende_aus = QCheckBox(tx("optionen.internet.spende_aus"))
        self.schalter_spende_aus.setToolTip(tx("optionen.internet.spende_aus_tipp"))
        self.schalter_spende_aus.setChecked(self.optionen.spendenhinweis_aus)
        self.schalter_spende_aus.toggled.connect(
            lambda an: setattr(self, "optionen", replace(self.optionen, spendenhinweis_aus=an)))
        spalte.addWidget(self.schalter_spende_aus)
        return karte_

    def _karte_unterstuetzen(self) -> QFrame:
        """Ko-fi-Knopf auch in den Optionen (Peter, 01.12.2026), unabhängig vom Spendenhinweis."""
        from .gui_ueber import kofi_knopf
        karte_, spalte = _karte()                      # ohne Titel, Text und Knopf in einer Zeile: Allgemein ohne Bildlauf
        karte_.setAccessibleName(tx("optionen.unterstuetzen.titel"))
        spalte.setContentsMargins(16, 8, 16, 8)        # zwei Zeilen, deshalb enger als die anderen Karten
        spalte.setSpacing(4)
        text = QLabel(tx("optionen.unterstuetzen.text"))
        text.setWordWrap(True)
        self.knopf_kofi = kofi_knopf()
        zeile = QHBoxLayout()
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.addWidget(text, 1)
        zeile.addWidget(self.knopf_kofi, 0, Qt.AlignVCenter)
        spalte.addLayout(zeile)
        # Lizenzhinweis und Weg zum Dialog „Über PasstScho“ (Peter, 03.12.2026): gedämpfte Zeile mit Knopf; dafür ist
        # der Dialog 40 px höher (HOEHE) und die Karte enger, damit Allgemein weiter ohne Bildlauf auskommt
        self.label_lizenz = _gedaempft(tx("optionen.unterstuetzen.lizenz", name=programm.NAME, version=__version__))
        self.knopf_ueber = knopf(tx("optionen.unterstuetzen.ueber"))
        self.knopf_ueber.setToolTip(tx("optionen.unterstuetzen.ueber_tipp"))
        self.knopf_ueber.setMinimumHeight(0)
        self.knopf_ueber.setStyleSheet("QPushButton { min-height: 0; padding: 3px 12px; }")   # flach wie eine Textzeile
        self.knopf_ueber.clicked.connect(lambda _c=False: self.ueber_gewuenscht.emit())
        zeile2 = QHBoxLayout()
        zeile2.setContentsMargins(0, 0, 0, 0)
        zeile2.addWidget(self.label_lizenz, 1)
        zeile2.addWidget(self.knopf_ueber, 0, Qt.AlignVCenter)
        spalte.addLayout(zeile2)
        return karte_

    # Ablage (S66)

    def _seite_ablage(self) -> tuple[str, list[QWidget]]:
        karte_ordner, spalte = _karte(tx("optionen.ablage.hauptordner"))
        self.label_hauptordner = PfadLabel(str(self.optionen.hauptordner))
        self.label_hauptordner.setAccessibleName(tx("optionen.ablage.hauptordner"))
        self.knopf_ordner = knopf(tx("optionen.knopf.ordner_waehlen"))
        self.knopf_ordner.clicked.connect(self.ordner_waehlen)
        zeile = _zeile(self.label_hauptordner, self.knopf_ordner, abstand=12)
        zeile.setStretch(0, 1)
        spalte.addLayout(zeile)
        spalte.addWidget(_gedaempft(tx("optionen.ablage.erklaerung", bibliothek=ab.BIBLIOTHEK,
                                       einsaetze=ab.EINSAETZE, schubladen=ab.SCHUBLADEN)))
        # Block 122: Kopien der Herkunftsfotos, die kein Werkzeug mehr braucht, in den Papierkorb
        karte_fotos, spalte = _karte(tx("optionen.fotos.titel"))
        spalte.addWidget(_gedaempft(tx("optionen.fotos.erklaerung")))
        self.knopf_fotos_aufraeumen = knopf(tx("optionen.fotos.knopf"))
        self.knopf_fotos_aufraeumen.setToolTip(tx("optionen.fotos.knopf_tipp", ordner=f"{ab.BIBLIOTHEK}/Fotos"))
        self.knopf_fotos_aufraeumen.clicked.connect(lambda _c=False: self.fotos_aufraeumen())
        spalte.addLayout(_zeile(self.knopf_fotos_aufraeumen, None))
        return tx("optionen.ablage.titel"), [karte_ordner, karte_fotos]

    def fotos_aufraeumen(self) -> list[Path]:
        """Unbenutzte Fotos der Bibliothek suchen, mit Anzahl und Größe nachfragen und in den Papierkorb verschieben
        (Block 122). Vor dem Verschieben wird noch einmal frisch gesucht; nur was dann noch unbenutzt ist, geht."""
        ablage = ab.Ablage(self.optionen.hauptordner)
        # Verweise aus dem Speicher immer mitnehmen: ein überflüssiger Verweis schützt nur ein Foto zu viel
        verweise = list(self.foto_verweise())
        fund = bib.unbenutzte_fotos(ablage.bibliothek, [ablage.einsaetze], verweise)
        titel = tx("optionen.fotos.titel")
        if fund.fehler:
            weitere = ("\n" + tx("optionen.fotos.weitere", n=len(fund.fehler) - 3)) if len(fund.fehler) > 3 else ""
            self.meldung(titel, tx("optionen.fotos.unlesbar") + "\n\n" + "\n".join(fund.fehler[:3]) + weitere)
            return []
        if not fund.dateien:
            self.meldung(titel, tx("optionen.fotos.keine"))
            return []
        fotos = sum(1 for p in fund.dateien if not ist_korrekturdatei(p.name))   # beide Ebenen (Block 144)
        korrekturen = len(fund.dateien) - fotos
        was = tx("optionen.fotos.anzahl_fotos", n=fotos)
        if korrekturen:
            was = tx("optionen.fotos.fotos_und_korrekturen", fotos=was,
                     korrekturen=tx("optionen.fotos.anzahl_korrekturen", n=korrekturen))
        text = tx("optionen.fotos.frage", was=was, groesse=groesse_text(fund.groesse),
                  ordner=ablage.bibliothek / "Fotos")
        if not self.rueckfrage(titel, text):
            return []
        zweiter = bib.unbenutzte_fotos(ablage.bibliothek, [ablage.einsaetze], verweise)
        if zweiter.fehler:
            self.meldung(titel, tx("optionen.fotos.unlesbar_zweiter") + "\n\n" + "\n".join(zweiter.fehler[:3]))
            return []
        frisch = {str(p) for p in zweiter.dateien}
        verschoben, fehler = bib.fotos_aufraeumen([p for p in fund.dateien if str(p) in frisch], ablage.bibliothek,
                                                  self.papierkorb)
        bericht = tx("optionen.fotos.verschoben", n=len(verschoben))
        if fehler:
            bericht += "\n\n" + tx("optionen.fotos.nicht_verschoben") + "\n" + "\n".join(fehler[:5])
        self.meldung(titel, bericht)
        return verschoben

    def ordner_waehlen(self) -> bool:
        pfad = self.ordner_abfrage(self.optionen.hauptordner)
        if pfad is None:
            return False
        self.optionen = replace(self.optionen, hauptordner=Path(pfad))
        self.label_hauptordner.setText(str(self.optionen.hauptordner))
        return True

    def _ordner_dialog(self, start: Path) -> Path | None:
        pfad = QFileDialog.getExistingDirectory(self, tx("optionen.ablage.ordner_dialog"),
                                                str(start if start.exists() else start.parent))
        return Path(pfad) if pfad else None

    # Sicherung (S68)

    def _seite_sicherung(self) -> tuple[str, list[QWidget]]:
        """Karten Ziele (mit „Jetzt sichern“ und „Wiederherstellen …“) und Automatik; passt bei voller Größe ohne
        Bildlauf (Block 126). Je Ziel eine Zeile aus Beschriftung, Pfad und Knopf, darunter der Stand (Block 124:
        Zeilen statt eines Rasters mit überspannenden Texten, damit nichts die Knöpfe überdeckt)."""
        karte_ziele, spalte = _karte(tx("optionen.sicherung.karte_ziele"))
        self.label_ziele: dict[int, QLabel] = {}
        self.label_letzte: dict[int, QLabel] = {}
        self.knopf_ziele: dict[int, QPushButton] = {}
        self._zeilen_letzte: dict[int, QWidget] = {}
        self.knopf_ziel2_leeren = knopf(tx("optionen.sicherung.entfernen"), rolle="link")   # 24 px hoch
        self.knopf_ziel2_leeren.clicked.connect(lambda _c=False: self.ziel2_leeren())
        for nummer in (1, 2):
            beschriftung = (tx("optionen.sicherung.ziel", nummer=nummer) if nummer == 1
                            else tx("optionen.sicherung.ziel_optional", nummer=nummer))
            label = PfadLabel()
            label.setAccessibleName(beschriftung)
            self.label_ziele[nummer] = label
            knopf_ = knopf(tx("optionen.knopf.ordner_waehlen"))
            knopf_.clicked.connect(lambda _c=False, n=nummer: self.ziel_waehlen(n))
            self.knopf_ziele[nummer] = knopf_
            pfad = _zeile(label, knopf_, abstand=12)
            pfad.setStretch(0, 1)
            spalte.addWidget(self._feldzeile(beschriftung, pfad))
            letzte = _gedaempft("")
            self.label_letzte[nummer] = letzte
            # Stand unter dem Pfad, ohne Text (und ohne Knopf) ausgeblendet; „Entfernen“ für Ziel 2 rechts daneben
            stand = _zeile(letzte, *((self.knopf_ziel2_leeren,) if nummer == 2 else ()), abstand=12)
            stand.setStretch(0, 1)
            einzug = self._feldzeile("", stand)
            self._zeilen_letzte[nummer] = einzug
            spalte.addWidget(einzug)
        self.knopf_jetzt = knopf(tx("optionen.sicherung.jetzt"))
        self.knopf_jetzt.setToolTip(tx("optionen.sicherung.jetzt_tipp"))
        self.knopf_jetzt.clicked.connect(lambda _c=False: self.jetzt_sichern())
        self.knopf_wiederherstellen = knopf(tx("optionen.sicherung.wiederherstellen"))
        self.knopf_wiederherstellen.clicked.connect(lambda _c=False: self.wiederherstellen())
        spalte.addLayout(_zeile(self.knopf_jetzt, self.knopf_wiederherstellen, None))
        spalte.addWidget(_gedaempft(tx("optionen.sicherung.wiederherstellen_hinweis")))

        karte_auto, spalte = _karte(tx("optionen.sicherung.karte_automatik"))
        self.haken_automatisch = QCheckBox(tx("optionen.sicherung.automatisch"))
        self.haken_automatisch.setProperty("rolle", "stark")
        self.haken_automatisch.toggled.connect(self._automatisch_geaendert)
        spalte.addWidget(self.haken_automatisch)
        self.feld_anzahl = QSpinBox()
        self.feld_anzahl.setAccessibleName(tx("optionen.sicherung.anzahl_zugang"))
        self.feld_anzahl.setRange(1, 999)
        self.feld_anzahl.setSuffix(tx("optionen.sicherung.je_ziel"))
        self.feld_anzahl.valueChanged.connect(self._anzahl_geaendert)
        spalte.addWidget(self._feldzeile(tx("optionen.sicherung.aufbewahren"), _zeile(self.feld_anzahl, None)))
        spalte.addWidget(_gedaempft(tx("optionen.sicherung.automatik_hinweis")))
        self.gruppe_sicherung = karte_ziele             # die Karte mit den langen Pfaden (Prüfung auf Überdecken)
        return tx("optionen.sicherung.titel"), [karte_ziele, karte_auto]

    def _sicherung_anzeigen(self) -> None:
        s = self.optionen.sicherung
        self._sperre = True
        try:
            self.haken_automatisch.setChecked(s.automatisch)
            self.feld_anzahl.setValue(s.anzahl)
        finally:
            self._sperre = False
        for nummer, ziel in ((1, s.ziel1), (2, s.ziel2)):
            self.label_ziele[nummer].setText(str(ziel) if ziel else tx("optionen.sicherung.nicht_gesetzt"))
            letzte = s.letzte(nummer)
            if not ziel:
                text = ""
            elif letzte is None:
                text = tx("optionen.sicherung.noch_nicht")
            else:
                text = tx("optionen.sicherung.letzte",
                          datum=tx("optionen.datum_zeit",
                                   **sprache.datum_zeit_werte(datetime.fromtimestamp(letzte))))
            fehler = s.fehler1 if nummer == 1 else s.fehler2
            self.label_letzte[nummer].setText(tx("optionen.sicherung.mit_fehler", text=text, fehler=fehler) if fehler
                                              else text)
            self._zeilen_letzte[nummer].setVisible(nummer == 2 or bool(self.label_letzte[nummer].text()))
        self.knopf_ziel2_leeren.setEnabled(s.ziel2 is not None)

    def _sicherung_setzen(self, **felder) -> None:
        self.optionen = replace(self.optionen, sicherung=replace(self.optionen.sicherung, **felder))

    def _automatisch_geaendert(self, an: bool) -> None:
        if not self._sperre:
            self._sicherung_setzen(automatisch=an)

    def _anzahl_geaendert(self, wert: int) -> None:
        if not self._sperre:
            self._sicherung_setzen(anzahl=wert)

    def ziel_waehlen(self, nummer: int) -> bool:
        s = self.optionen.sicherung
        pfad = self.ziel_abfrage(nummer, s.ziel1 if nummer == 1 else s.ziel2)
        if pfad is None:
            return False
        self.optionen = replace(self.optionen, sicherung=s.mit_ziel(nummer, Path(pfad)))
        self._sicherung_anzeigen()
        return True

    def ziel2_leeren(self) -> None:
        self.optionen = replace(self.optionen, sicherung=self.optionen.sicherung.mit_ziel(2, None))
        self._sicherung_anzeigen()

    def _ziel_dialog(self, nummer: int, start: Path | None) -> Path | None:
        ausgang = start if start is not None else Path.home()
        while not ausgang.exists() and ausgang != ausgang.parent:
            ausgang = ausgang.parent
        pfad = QFileDialog.getExistingDirectory(self, tx("optionen.sicherung.ziel_dialog", nummer=nummer), str(ausgang))
        return Path(pfad) if pfad else None

    def jetzt_sichern(self) -> list[si.Ergebnis]:
        """Sofort auf alle gesetzten Ziele sichern (immer, auch ohne Änderung) und das Ergebnis melden."""
        s = self.optionen.sicherung
        if not s.ziele():
            self.meldung(tx("optionen.sicherung.titel"), tx("optionen.sicherung.kein_ziel"))
            return []
        neu, ergebnisse = si.ausfuehren(self.optionen.hauptordner, s, automatisch=False)
        self.optionen = replace(self.optionen, sicherung=neu)
        self._sicherung_anzeigen()
        zeilen = []
        for nummer, ziel in s.ziele():
            e = next((r for r in ergebnisse if r.ziel == ziel), None)
            if e is None:
                continue
            zeilen.append(tx("optionen.sicherung.geschrieben", nummer=nummer, datei=e.pfad.name) if e.ok
                          else tx("optionen.sicherung.fehlgeschlagen", nummer=nummer, fehler=e.fehler))
        self.meldung(tx("optionen.sicherung.titel"), "\n".join(zeilen))
        return ergebnisse

    def wiederherstellen(self) -> bool:
        """ZIP wählen, in einen neuen leeren Ordner entpacken und diesen als Hauptordner vormerken (gilt mit
        „Übernehmen“, im Hauptfenster samt Rückfrage bei ungespeichertem Einsatz). Überschreibt nie."""
        s = self.optionen.sicherung
        zip_pfad = self.zip_abfrage(s.ziel1 or s.ziel2)
        if zip_pfad is None:
            return False
        ordner = self.neuer_ordner_abfrage(self.optionen.hauptordner.parent)
        if ordner is None:
            return False
        try:
            ziel = si.wiederherstellen(zip_pfad, ordner)
        except ValueError as fehler:
            self.meldung(tx("optionen.wiederherstellen.titel"), str(fehler))
            return False
        self.optionen = replace(self.optionen, hauptordner=ziel)
        self.label_hauptordner.setText(str(ziel))
        self.meldung(tx("optionen.wiederherstellen.titel"), tx("optionen.wiederherstellen.entpackt", ziel=ziel))
        return True

    def _zip_dialog(self, start: Path | None) -> Path | None:
        pfad, _ = QFileDialog.getOpenFileName(self, tx("optionen.wiederherstellen.zip_dialog"),
                                              str(start) if start else "", tx("optionen.wiederherstellen.zip_filter"))
        return Path(pfad) if pfad else None

    def _neuer_ordner_dialog(self, start: Path) -> Path | None:
        pfad = QFileDialog.getExistingDirectory(self, tx("optionen.wiederherstellen.ordner_dialog"),
                                                str(start if start.exists() else start.parent))
        return Path(pfad) if pfad else None

    def _meldung_dialog(self, titel: str, text: str) -> None:
        QMessageBox.information(self, titel, text)

    def _rueckfrage_dialog(self, titel: str, text: str) -> bool:
        return QMessageBox.question(self, titel, text, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    # Bibliotheken (S86)

    def _seite_bibliotheken(self) -> tuple[str, list[QWidget]]:
        karte_, spalte = _karte()
        raster = QGridLayout()
        raster.setContentsMargins(0, 0, 0, 0)
        raster.setHorizontalSpacing(8)
        raster.setVerticalSpacing(8)
        self.knoepfe_export: dict[str, QPushButton] = {}
        self.knoepfe_import: dict[str, QPushButton] = {}
        for zeile, bereich in enumerate(be.BEREICHE):
            raster.addWidget(QLabel(be.NAMEN[bereich]), zeile, 0)
            export = knopf(tx("optionen.bibliotheken.exportieren"))
            export.setAccessibleName(_EXPORT_ZUGANG[bereich])
            export.clicked.connect(lambda _c=False, b=bereich: self.bibliothek_exportieren(b))
            importieren = knopf(tx("optionen.bibliotheken.importieren"))
            importieren.setAccessibleName(_IMPORT_ZUGANG[bereich])
            importieren.clicked.connect(lambda _c=False, b=bereich: self.bibliothek_importieren(b))
            self.knoepfe_export[bereich], self.knoepfe_import[bereich] = export, importieren
            raster.addWidget(export, zeile, 2)
            raster.addWidget(importieren, zeile, 3)
        raster.setColumnStretch(1, 1)
        raster.setColumnMinimumWidth(1, 12)
        spalte.addLayout(raster)
        spalte.addSpacing(2)
        spalte.addWidget(_gedaempft(tx("optionen.bibliotheken.erklaerung")))
        spalte.addWidget(_gedaempft(tx("optionen.bibliotheken.einzeln")))
        return tx("optionen.bibliotheken.titel"), [karte_]

    def bibliothek_exportieren(self, bereich: str) -> Path | None:
        """Bereich als ZIP schreiben; Ziel und Dateiname aus `export_abfrage`. Liefert die Datei, bei Abbruch None."""
        vorschlag = Path.home() / be.vorschlag_name(bereich)
        ziel = self.export_abfrage(bereich, vorschlag)
        if ziel is None:
            return None
        ziel = Path(ziel)
        if ziel.suffix.casefold() != ".zip":
            ziel = ziel.with_name(ziel.name + ".zip")
        try:
            pfad = be.exportieren(self.optionen.hauptordner, bereich, ziel)
        except ValueError as fehler:
            self.meldung(tx("optionen.bibliotheken.export_titel"), str(fehler))
            return None
        self.meldung(tx("optionen.bibliotheken.export_titel"), _EXPORTIERT[bereich](pfad))
        return pfad

    def bibliothek_importieren(self, bereich: str) -> be.Bericht | None:
        """ZIP wählen, prüfen, bei vorhandenen Kennungen einmal fragen, zusammenführen und berichten."""
        quelle = self.import_abfrage(bereich)
        if quelle is None:
            return None
        haupt = self.optionen.hauptordner
        try:
            vorschau = be.vorschau(haupt, quelle, bereich)
            entscheidung = be.UEBERSPRINGEN
            if vorschau.konflikte:
                antwort = self.konflikt_abfrage(vorschau.konflikte)
                if antwort is None:
                    return None
                entscheidung = antwort
            bericht = be.importieren(haupt, quelle, entscheidung, bereich)
        except ValueError as fehler:
            self.meldung(tx("optionen.bibliotheken.import_titel"), str(fehler))
            return None
        if bericht.geaendert:
            self.bibliothek_importiert.emit(bereich)        # vor der Meldung: sie hält die Ereignisschleife an
        self.meldung(tx("optionen.bibliotheken.import_titel"), bericht.text())
        return bericht

    def _export_dialog(self, bereich: str, vorschlag: Path) -> Path | None:
        pfad, _ = QFileDialog.getSaveFileName(self, _EXPORT_ZUGANG[bereich], str(vorschlag),
                                              tx("optionen.bibliotheken.zip_filter"))
        return Path(pfad) if pfad else None

    def _import_dialog(self, bereich: str) -> Path | None:
        pfad, _ = QFileDialog.getOpenFileName(self, _IMPORT_ZUGANG[bereich], str(Path.home()),
                                              tx("optionen.bibliotheken.zip_filter"))
        return Path(pfad) if pfad else None

    def _konflikt_dialog(self, anzahl: int) -> str | None:
        box = QMessageBox(QMessageBox.Question, tx("optionen.bibliotheken.import_titel"),
                          tx("optionen.bibliotheken.konflikt", n=anzahl), parent=self)
        ersetzen = box.addButton(tx("optionen.bibliotheken.ersetzen"), QMessageBox.AcceptRole)
        ueberspringen = box.addButton(tx("optionen.bibliotheken.ueberspringen"), QMessageBox.AcceptRole)
        box.addButton(tx("optionen.knopf.abbrechen"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is ersetzen:
            return be.ERSETZEN
        return be.UEBERSPRINGEN if box.clickedButton() is ueberspringen else None

    # Drucker (S35, S73, Block 71)

    def _seite_drucker(self) -> tuple[str, list[QWidget]]:
        """Liste der Drucker wie die Listen der Bibliotheken (`DruckerZeile`), rechts daneben die Knöpfe (Löschen
        unten), darunter der Slicer des gewählten Druckers und ein Satz zur Bedeutung des Standarddruckers."""
        karte_, spalte = _karte()
        self.liste_drucker = QListWidget()
        self.liste_drucker.setObjectName("druckerliste")
        self.liste_drucker.setAccessibleName(tx("optionen.drucker.liste_zugang"))
        self.liste_drucker.setItemDelegate(DruckerZeile(self.liste_drucker))
        self.liste_drucker.setMouseTracking(True)
        self.liste_drucker.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # lange Einträge enden mit „…“
        self.liste_drucker.setUniformItemSizes(True)
        self.liste_drucker.currentRowChanged.connect(lambda _r: self._drucker_details())
        self.liste_drucker.itemDoubleClicked.connect(lambda _i: self.drucker_bearbeiten())
        self.knopf_drucker_neu = knopf(tx("optionen.drucker.hinzufuegen"))
        self.knopf_drucker_neu.clicked.connect(lambda _c=False: self.drucker_hinzufuegen())
        self.knopf_drucker_bearbeiten = knopf(tx("optionen.drucker.bearbeiten"))
        self.knopf_drucker_bearbeiten.clicked.connect(lambda _c=False: self.drucker_bearbeiten())
        self.knopf_drucker_loeschen = gefahr_knopf(tx("optionen.drucker.loeschen"))
        self.knopf_drucker_loeschen.clicked.connect(lambda _c=False: self.drucker_loeschen())
        self.knopf_drucker_standard = knopf(tx("optionen.drucker.als_standard"))
        self.knopf_drucker_standard.setToolTip(tx("optionen.drucker.als_standard_tipp"))
        self.knopf_drucker_standard.clicked.connect(lambda _c=False: self.drucker_als_standard())
        knoepfe = QVBoxLayout()
        knoepfe.setSpacing(8)
        for k in (self.knopf_drucker_neu, self.knopf_drucker_bearbeiten, self.knopf_drucker_standard):
            knoepfe.addWidget(k)
        knoepfe.addStretch(1)
        knoepfe.addWidget(self.knopf_drucker_loeschen)
        zeile = QHBoxLayout()
        zeile.setSpacing(12)
        zeile.addWidget(self.liste_drucker, 1)
        zeile.addLayout(knoepfe)
        spalte.addLayout(zeile)
        self.label_drucker_slicer = _gedaempft("")
        self.label_drucker_slicer.setTextInteractionFlags(Qt.TextSelectableByMouse)
        spalte.addWidget(self.label_drucker_slicer)
        spalte.addWidget(_gedaempft(tx("optionen.drucker.erklaerung")))
        return tx("optionen.drucker.titel"), [karte_]

    def _drucker_anzeigen(self, zeile: int | None = None) -> None:
        o = self.optionen
        if zeile is None:
            zeile = self.liste_drucker.currentRow() if self.liste_drucker.currentRow() >= 0 else o.standard
        self.liste_drucker.blockSignals(True)
        self.liste_drucker.clear()
        for i, d in enumerate(o.drucker):
            # Text: die ganze Zeile (Screenreader, Tooltip); gezeichnet werden Name, Zweitzeile und Abzeichen
            item = QListWidgetItem(tx("optionen.drucker.standard", text=d.text) if i == o.standard else d.text)
            item.setToolTip(item.text())
            item.setData(ROLLE_NAME, d.anzeige)
            farbig = tx("drucker.zweifarbig") if d.zweifarbig else tx("drucker.einfarbig")
            item.setData(ROLLE_MASSE, tx("optionen.drucker.zweitzeile", breite=zahl(d.bett.breite_mm, 2, kuerzen=True),
                                         tiefe=zahl(d.bett.tiefe_mm, 2, kuerzen=True), slicer=d.slicer_name,
                                         farbe=farbig))
            item.setData(ROLLE_STANDARD, i == o.standard)
            self.liste_drucker.addItem(item)
        self.liste_drucker.setCurrentRow(min(max(zeile, 0), len(o.drucker) - 1))
        self.liste_drucker.blockSignals(False)
        # vier Zeilen, darüber scrollt die Liste in sich (die Seite passt bei voller Größe ohne Bildlauf)
        zeilen = 4
        rand = 2 * self.liste_drucker.frameWidth() + 2 * 4 + 2
        self.liste_drucker.setFixedHeight(zeilen * DruckerZeile.HOEHE + rand)
        self._drucker_details()
        self._farbboden_sperren()                # Standarddrucker gewechselt: „mitgedruckt“ (Block 131)

    def _drucker_gewaehlt(self) -> int | None:
        i = self.liste_drucker.currentRow()
        return i if 0 <= i < len(self.optionen.drucker) else None

    def _drucker_details(self) -> None:
        i = self._drucker_gewaehlt()
        self.knopf_drucker_bearbeiten.setEnabled(i is not None)
        self.knopf_drucker_loeschen.setEnabled(i is not None and len(self.optionen.drucker) > 1)
        self.knopf_drucker_standard.setEnabled(i is not None and i != self.optionen.standard)
        if i is None:
            self.label_drucker_slicer.setText("")
            return
        self.label_drucker_slicer.setText(slicer_text(self.optionen.drucker[i]))

    def drucker_hinzufuegen(self) -> bool:
        namen = [d.name for d in self.optionen.drucker]
        s = self.optionen.standard_drucker
        # Turmrechteck nur, wenn das Druckbett zu einer Bambu-Vorgabe gehört (Block 127), nie geerbt
        vorlage = replace(s, slicer_pfad=None, turm_mm=dr.turm_vorgabe(s.slicer, s.bett.breite_mm, s.bett.tiefe_mm))
        # Vorschlag in der Sprache der Oberfläche; „Eigener Drucker“ selbst bleibt die Kennung (übersetzt angezeigt)
        vorschlag = dr.freier_name(namen + [d.anzeige for d in self.optionen.drucker],
                                   dr.anzeigename(dr.EIGENER_DRUCKER))
        vorlage = vorlage.umbenannt(dr.name_aus_anzeige(vorschlag))
        neu = self.drucker_abfrage(vorlage, namen)
        if neu is None:
            return False
        self.optionen = self.optionen.mit_drucker(self.optionen.drucker + (neu,))
        self._drucker_anzeigen(len(self.optionen.drucker) - 1)
        return True

    def drucker_bearbeiten(self, index: int | None = None) -> bool:
        i = self._drucker_gewaehlt() if index is None else index
        if i is None:
            return False
        liste = list(self.optionen.drucker)
        neu = self.drucker_abfrage(liste[i], [d.name for j, d in enumerate(liste) if j != i])
        if neu is None:
            return False
        liste[i] = neu
        self.optionen = self.optionen.mit_drucker(liste)
        self._drucker_anzeigen(i)
        return True

    def drucker_loeschen(self, index: int | None = None) -> bool:
        i = self._drucker_gewaehlt() if index is None else index
        if i is None or len(self.optionen.drucker) <= 1:
            return False
        liste = list(self.optionen.drucker)
        del liste[i]
        s = self.optionen.standard
        standard = 0 if i == s else (s - 1 if i < s else s)
        self.optionen = self.optionen.mit_drucker(liste, standard)
        self._drucker_anzeigen(min(i, len(liste) - 1))
        return True

    def drucker_als_standard(self, index: int | None = None) -> bool:
        i = self._drucker_gewaehlt() if index is None else index
        if i is None:
            return False
        self.optionen = replace(self.optionen, standard=i)
        self._drucker_anzeigen(i)
        return True

    def _seite_einsatz(self) -> tuple[str, list[QWidget]]:
        """Farbiger Boden für alle Einsätze (Block 93, seit Block 131 dreistufig): aus, mitgedruckt, als Einlage;
        Dicke der Farbschicht und Spiel der Einlage."""
        karte_, spalte = _karte()
        self.auswahl_farbboden = FarbbodenAuswahl()
        self.auswahl_farbboden.setToolTip(tx("optionen.einsatz.boden_farbig_tipp"))
        self.auswahl_farbboden.art_setzen(self.optionen.bodenart)
        self.auswahl_farbboden.gewaehlt.connect(self._farbboden_geaendert)
        spalte.addWidget(self._feldzeile(tx("optionen.einsatz.boden_farbig"), _zeile(self.auswahl_farbboden, None)))
        spalte.addWidget(self.auswahl_farbboden.warnung)     # „mitgedruckt“ auf einfarbigem Drucker (Block 131)
        spalte.addWidget(_gedaempft(tx("optionen.einsatz.boden_farbig_hinweis")))
        self.feld_farbschicht = QDoubleSpinBox()
        self.feld_farbschicht.setAccessibleName(tx("optionen.einsatz.farbschicht_zugang"))
        self.feld_farbschicht.setRange(FARBSCHICHT_MIN_MM, FARBSCHICHT_MAX_MM)
        self.feld_farbschicht.setSingleStep(0.1)
        self.feld_farbschicht.setDecimals(1)
        self.feld_farbschicht.setSuffix(tx("optionen.einsatz.mm"))
        self.feld_farbschicht.setToolTip(tx("optionen.einsatz.farbschicht_tipp"))
        self.feld_farbschicht.setValue(self.optionen.farbschicht_mm)
        self.feld_farbschicht.valueChanged.connect(
            lambda v: setattr(self, "optionen", replace(self.optionen, farbschicht_mm=float(v))))
        spalte.addSpacing(4)
        # Farbschicht und Spiel nur im Expertenmodus (Block 144); die Werte gelten weiter
        spalte.addWidget(nur_experte(self._feldzeile(tx("optionen.einsatz.farbschicht"),
                                                     _zeile(self.feld_farbschicht, None))))
        self.feld_spiel = QDoubleSpinBox()
        self.feld_spiel.setAccessibleName(tx("optionen.einsatz.spiel_zugang"))
        self.feld_spiel.setRange(EINLAGE_SPIEL_MIN_MM, EINLAGE_SPIEL_MAX_MM)
        self.feld_spiel.setSingleStep(0.05)
        self.feld_spiel.setDecimals(2)
        self.feld_spiel.setSuffix(tx("optionen.einsatz.mm"))
        self.feld_spiel.setToolTip(tx("optionen.einsatz.spiel_tipp"))
        self.feld_spiel.setValue(self.optionen.einlage_spiel_mm)
        self.feld_spiel.valueChanged.connect(
            lambda v: setattr(self, "optionen", replace(self.optionen, einlage_spiel_mm=float(v))))
        spalte.addWidget(nur_experte(self._feldzeile(tx("optionen.einsatz.spiel"), _zeile(self.feld_spiel, None))))
        self._farbboden_sperren()
        # Vorgaben für neue Einsätze (S93, Block 127): gesetzt im Einsatz, hier nur zurücksetzen
        karte_vorgaben, spalte = _karte(tx("optionen.einsatz.vorgaben"))
        spalte.addWidget(_gedaempft(tx("optionen.einsatz.vorgaben_erklaerung")))
        # Bauart und Einbau der Magnete neuer Einsätze (Block 146): immer eine Wahl, Standard Gridfinity, offen
        self.auswahl_bauart = QComboBox()
        self.auswahl_bauart.setAccessibleName(tx("optionen.einsatz.bauart_zugang"))
        self.auswahl_bauart.setToolTip(tx("optionen.einsatz.bauart_tipp"))
        self.auswahl_bauart.addItem(tx("einsatz.flach.gridfinity"), gm.BAUART_GRIDFINITY)
        self.auswahl_bauart.addItem(tx("einsatz.flach.flach"), gm.BAUART_FLACH)
        self.auswahl_bauart.activated.connect(
            lambda _i: self.bauart_vorgabe_setzen(bauart=str(self.auswahl_bauart.currentData())))
        self.auswahl_magnet_art = QComboBox()
        self.auswahl_magnet_art.setAccessibleName(tx("optionen.einsatz.magnete_zugang"))
        self.auswahl_magnet_art.setToolTip(tx("optionen.einsatz.magnete_tipp"))
        self.auswahl_magnet_art.addItem(tx("einsatz.magnete.offen"), gm.MAGNET_OFFEN)
        self.auswahl_magnet_art.addItem(tx("einsatz.magnete.eingedrueckt"), gm.MAGNET_EINGEDRUECKT)
        self.auswahl_magnet_art.activated.connect(
            lambda _i: self.bauart_vorgabe_setzen(magnet_art=str(self.auswahl_magnet_art.currentData())))
        spalte.addWidget(self._feldzeile(tx("optionen.einsatz.bauart"), _zeile(self.auswahl_bauart, None)))
        spalte.addWidget(self._feldzeile(tx("optionen.einsatz.magnete"), _zeile(self.auswahl_magnet_art, None)))
        self._bauart_vorgabe_anzeigen()
        self.label_vorgaben = QLabel()
        self.label_vorgaben.setProperty("rolle", "gedaempft")
        spalte.addWidget(self.label_vorgaben)
        self.knopf_vorgaben_zuruecksetzen = knopf(tx("optionen.einsatz.zuruecksetzen"))
        self.knopf_vorgaben_zuruecksetzen.setToolTip(tx("optionen.einsatz.zuruecksetzen_tipp"))
        self.knopf_vorgaben_zuruecksetzen.clicked.connect(lambda _c=False: self.vorgaben_zuruecksetzen())
        spalte.addLayout(_zeile(self.knopf_vorgaben_zuruecksetzen, None))
        self._vorgaben_stand()
        return tx("optionen.einsatz.titel"), [karte_, karte_vorgaben]

    def bauart_vorgabe_setzen(self, bauart: str | None = None, magnet_art: str | None = None) -> None:
        """Bauart oder Einbau der Magnete für neue Einsätze (Block 146, `Optionen.mit_bauart_vorgabe`); gilt wie alles
        im Dialog erst mit „Übernehmen“. Die übrigen Vorgaben bleiben. Erneutes Wählen des gezeigten Werts ändert
        nichts; der eingebaute Wert ist keine eigene Vorgabe."""
        stand = em.einsatz_vorgaben_stand(self.optionen.einsatz_vorgaben)
        if bauart == stand.get("bauart", gm.BAUART_GRIDFINITY):
            bauart = None
        if magnet_art == (stand.get("loecher") or {}).get("magnet_art", gm.MAGNET_OFFEN):
            magnet_art = None
        if bauart is None and magnet_art is None:
            return
        self.optionen = self.optionen.mit_bauart_vorgabe(bauart, magnet_art)
        self._bauart_vorgabe_anzeigen()
        self._vorgaben_stand()

    def _bauart_vorgabe_anzeigen(self) -> None:
        stand = em.einsatz_vorgaben_stand(self.optionen.einsatz_vorgaben)
        loecher = stand.get("loecher") or {}
        for auswahl, wert in ((self.auswahl_bauart, stand.get("bauart", gm.BAUART_GRIDFINITY)),
                              (self.auswahl_magnet_art, loecher.get("magnet_art", gm.MAGNET_OFFEN))):
            auswahl.setCurrentIndex(max(0, auswahl.findData(wert)))

    def _vorgaben_stand(self) -> None:
        eigene = bool(self.optionen.einsatz_vorgaben)
        self.label_vorgaben.setText(tx("optionen.einsatz.vorgaben_eigene") if eigene
                                    else tx("optionen.einsatz.vorgaben_eingebaut"))
        self.knopf_vorgaben_zuruecksetzen.setEnabled(eigene)

    def vorgaben_zuruecksetzen(self) -> bool:
        """„Standard zurücksetzen“ (S93): nach Rückfrage eingebaute Vorgaben für neue Einsätze; der Taschenboden bleibt.
        Gilt wie alles im Dialog erst mit „Übernehmen“. Ohne eigene Vorgaben ist der Knopf gesperrt."""
        if not self.optionen.einsatz_vorgaben or not self.rueckfrage(tx("optionen.einsatz.zuruecksetzen_titel"), tx("optionen.einsatz.zuruecksetzen_frage")):
            return False
        self.optionen = self.optionen.ohne_einsatz_vorgaben()
        self._bauart_vorgabe_anzeigen()
        self._vorgaben_stand()
        return True

    def _farbboden_geaendert(self, art: str) -> None:
        """Stufe des farbigen Bodens gewählt (Block 131): gilt wie alles im Dialog erst mit „Übernehmen“."""
        self.optionen = self.optionen.mit_bodenart(art)
        self._farbboden_sperren()

    def _farbboden_sperren(self) -> None:
        """„mitgedruckt“ nur mit zweifarbigem Standarddrucker (Grund am Eintrag, steht es schon da: Warnung darunter);
        Dicke bei jeder wirksamen Farbschicht. Spiel ist immer frei, es gilt auch für „Label separat“."""
        if not hasattr(self, "feld_spiel"):
            return
        d = self.optionen.standard_drucker
        self.auswahl_farbboden.drucker_setzen(d.zweifarbig, tx("einsatz.farbboden_sperren.druckt_einfarbig_kurz",
                                                                name=d.anzeige))
        art = self.optionen.bodenart
        self.feld_farbschicht.setEnabled(art != BODEN_AUS and not self.auswahl_farbboden.wirkungslos())

    def _drucker_dialog(self, drucker: dr.Drucker, andere: list[str]) -> dr.Drucker | None:
        dialog = DruckerDialog(drucker, andere, self)
        return dialog.ergebnis() if dialog.exec() == QDialog.Accepted else None

    def ergebnis(self) -> Optionen:
        return self.optionen


def slicer_text(drucker: dr.Drucker) -> str:
    """Zeile zum Slicer eines Druckers: gewählter oder automatisch gefundener Pfad, sonst der Hinweis."""
    if drucker.slicer_pfad is not None:
        if drucker.slicer_pfad.is_file():
            return tx("optionen.drucker.slicer_pfad", slicer=drucker.slicer_name, pfad=drucker.slicer_pfad)
        return tx("optionen.drucker.slicer_fehlt", slicer=drucker.slicer_name, pfad=drucker.slicer_pfad)
    gefunden = dr.slicer_suchen(drucker.slicer)
    if gefunden is None:
        return tx("optionen.drucker.slicer_nicht_gefunden", slicer=drucker.slicer_name)
    return tx("optionen.drucker.slicer_gefunden", slicer=drucker.slicer_name, pfad=gefunden)


class DruckerDialog(QDialog):
    """Einen Drucker anlegen oder ändern (Block 71): Name, Druckbett, Slicer, zweifarbig, Pfad zum Slicer (leer:
    automatisch suchen), Mindestmodul und seit Block 127 „Reinigungsturm frei halten“ (S94: Schalter und Rechteck
    x, y, Breite × Tiefe ab Plattenmitte, nur für Bambu Studio wirksam, sonst gesperrt). `andere`: Namen der übrigen
    Drucker, ein Name darf nur einmal vorkommen."""

    def __init__(self, drucker: dr.Drucker, andere: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        experten_dialog(self)          # Block 144: angemeldete Zeilen beim Schließen abmelden
        self.setWindowTitle(tx("optionen.druckerdialog.titel"))
        self.setModal(True)
        self.setMinimumWidth(520)
        # Namen der übrigen Drucker als Kennung und als Anzeige (Vorgaben sind übersetzt, Block 123)
        self.andere = {n.casefold() for n in andere} | {dr.anzeigename(n).casefold() for n in andere}
        self.andere -= {drucker.name.casefold(), drucker.anzeige.casefold()}    # nie gegen sich selbst
        self._bisher = drucker.name
        self.datei_abfrage: Callable[[Path | None], Path | None] = self._datei_dialog   # für Tests ersetzbar
        raster = QGridLayout(self)
        raster.setContentsMargins(16, 16, 16, 16)
        raster.setHorizontalSpacing(12)
        raster.setVerticalSpacing(8)
        raster.addWidget(QLabel(tx("optionen.druckerdialog.name")), 0, 0)
        self.feld_name = QLineEdit(drucker.anzeige)
        self.feld_name.setAccessibleName(tx("optionen.druckerdialog.name_zugang"))
        self.feld_name.textChanged.connect(lambda _t: self._pruefen())
        raster.addWidget(self.feld_name, 0, 1, 1, 2)
        raster.addWidget(QLabel(tx("optionen.druckerdialog.druckbett")), 1, 0)
        self.feld_breite = self._mm_feld(tx("optionen.druckerdialog.breite_zugang"), drucker.bett.breite_mm)
        self.feld_tiefe = self._mm_feld(tx("optionen.druckerdialog.tiefe_zugang"), drucker.bett.tiefe_mm)
        masse = QHBoxLayout()
        masse.setSpacing(6)
        masse.addWidget(self.feld_breite)
        masse.addWidget(QLabel("×"))
        masse.addWidget(self.feld_tiefe)
        masse.addStretch(1)
        raster.addLayout(masse, 1, 1, 1, 2)
        raster.addWidget(QLabel(tx("optionen.druckerdialog.slicer")), 2, 0)
        self.auswahl_slicer = QComboBox()
        self.auswahl_slicer.setAccessibleName(tx("optionen.druckerdialog.slicer"))
        for s in dr.SLICER:
            self.auswahl_slicer.addItem(dr.SLICER_NAMEN[s], s)
        self.auswahl_slicer.setCurrentIndex(max(self.auswahl_slicer.findData(drucker.slicer), 0))
        self.auswahl_slicer.currentIndexChanged.connect(lambda _i: (self._pfad_anzeigen(), self._turm_anzeigen()))
        raster.addWidget(self.auswahl_slicer, 2, 1, alignment=Qt.AlignLeft)
        self.haken_zweifarbig = QCheckBox(tx("optionen.druckerdialog.zweifarbig"))
        self.haken_zweifarbig.setChecked(drucker.zweifarbig)
        self.haken_zweifarbig.setToolTip(tx("optionen.druckerdialog.zweifarbig_tipp"))
        raster.addWidget(self.haken_zweifarbig, 3, 1, 1, 2)
        raster.addWidget(_gedaempft(tx("optionen.druckerdialog.zweifarbig_hinweis")), 4, 1, 1, 2)
        raster.addWidget(QLabel(tx("optionen.druckerdialog.programmdatei")), 5, 0)
        self.feld_pfad = QLineEdit(str(drucker.slicer_pfad) if drucker.slicer_pfad else "")
        self.feld_pfad.setAccessibleName(tx("optionen.druckerdialog.programmdatei_zugang"))
        self.feld_pfad.textChanged.connect(lambda _t: self._pfad_anzeigen())
        raster.addWidget(self.feld_pfad, 5, 1)
        pfadknoepfe = QHBoxLayout()
        self.knopf_pfad = QPushButton(tx("optionen.druckerdialog.waehlen"))
        self.knopf_pfad.clicked.connect(lambda _c=False: self.pfad_waehlen())
        self.knopf_automatisch = QPushButton(tx("optionen.druckerdialog.automatisch"))
        self.knopf_automatisch.setToolTip(tx("optionen.druckerdialog.automatisch_tipp"))
        self.knopf_automatisch.clicked.connect(lambda _c=False: self.feld_pfad.clear())
        pfadknoepfe.addWidget(self.knopf_pfad)
        pfadknoepfe.addWidget(self.knopf_automatisch)
        raster.addLayout(pfadknoepfe, 5, 2)
        self.label_pfad = QLabel("")
        self.label_pfad.setProperty("rolle", "gedaempft")
        self.label_pfad.setWordWrap(True)
        raster.addWidget(self.label_pfad, 6, 1, 1, 2)
        raster.addWidget(QLabel(tx("optionen.druckerdialog.mindestmodul")), 7, 0)
        self.feld_mindestmodul = QDoubleSpinBox()
        self.feld_mindestmodul.setAccessibleName(tx("optionen.druckerdialog.mindestmodul_zugang"))
        self.feld_mindestmodul.setRange(MINDESTMODUL_MIN_MM, MINDESTMODUL_MAX_MM)
        self.feld_mindestmodul.setDecimals(1)
        self.feld_mindestmodul.setSingleStep(0.1)
        self.feld_mindestmodul.setSuffix(tx("optionen.einsatz.mm"))
        self.feld_mindestmodul.setValue(drucker.mindestmodul_mm)
        self.feld_mindestmodul.setToolTip(tx("optionen.druckerdialog.mindestmodul_tipp"))
        raster.addWidget(self.feld_mindestmodul, 7, 1, alignment=Qt.AlignLeft)
        raster.addWidget(_gedaempft(tx("optionen.druckerdialog.mindestmodul_hinweis")), 8, 1, 1, 2)
        # Reinigungsturm (S94): Schalter, dann x und y der vorderen linken Ecke und Breite × Tiefe, ab Plattenmitte
        raster.addWidget(QLabel(tx("optionen.druckerdialog.turm")), 9, 0)
        turm = drucker.turm_mm or next((v.turm_mm for v in dr.VORGABEN if v.name == drucker.name and v.turm_mm),
                                       dr.TURM_H2D)
        self.haken_turm = QCheckBox(tx("optionen.druckerdialog.turm_frei"))
        self.haken_turm.setChecked(drucker.turm_mm is not None)
        self.haken_turm.setToolTip(tx("optionen.druckerdialog.turm_tipp"))
        self.haken_turm.toggled.connect(lambda _a: self._turm_anzeigen())
        self.felder_turm = [self._turm_feld(tx(f"optionen.druckerdialog.turm_{k}_zugang"), wert, praefix, k in "bt")
                            for k, wert, praefix in zip("xybt", turm, ("x ", "y ", "", ""))]
        raster.addWidget(self.haken_turm, 9, 1, 1, 2)
        # eigene Zeilen unter dem Haken: x und y der Ecke, darunter Breite × Tiefe (passt in jeder Sprache)
        for zeile, felder, mitte in ((10, self.felder_turm[:2], ""), (11, self.felder_turm[2:], "×")):
            turmzeile = QHBoxLayout()
            turmzeile.setSpacing(6)
            turmzeile.addWidget(felder[0])
            if mitte:
                turmzeile.addWidget(QLabel(mitte))
            turmzeile.addWidget(felder[1])
            turmzeile.addWidget(QLabel("mm"))
            turmzeile.addStretch(1)
            raster.addLayout(turmzeile, zeile, 1, 1, 2)
        raster.addWidget(_gedaempft(tx("optionen.druckerdialog.turm_hinweis")), 12, 1, 1, 2)
        self.label_fehler = QLabel("")
        self.label_fehler.setProperty("rolle", "warnung")
        raster.addWidget(self.label_fehler, 13, 0, 1, 3)
        self.knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.knoepfe.button(QDialogButtonBox.Cancel).setText(tx("optionen.knopf.abbrechen"))
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        raster.addWidget(self.knoepfe, 14, 0, 1, 3)
        raster.setColumnStretch(1, 1)
        self._nur_experte_zeilen(raster, range(7, 13))      # Mindestmodul und Reinigungsturm (Block 144)
        self._pfad_anzeigen()
        self._turm_anzeigen()
        self._pruefen()

    @staticmethod
    def _nur_experte_zeilen(raster: QGridLayout, zeilen) -> None:
        """Expertenmodus (Block 144): Zeilen des Rasters nur im Expertenmodus zeigen; die Werte gelten weiter. Der
        Dialog entsteht beim Öffnen, `nur_experte` setzt den Zustand gleich bei der Anmeldung."""
        def widgets(item):
            if item.widget() is not None:
                yield item.widget()
            elif item.layout() is not None:
                for i in range(item.layout().count()):
                    yield from widgets(item.layout().itemAt(i))
        for i in range(raster.count()):
            zeile, _spalte, _hoch, _breit = raster.getItemPosition(i)
            if zeile in zeilen:
                for w in widgets(raster.itemAt(i)):
                    nur_experte(w)

    def showEvent(self, ereignis) -> None:
        """Erst beim Zeigen gilt das Stylesheet des Fensters (Polster der Felder). Danach die Größe nachziehen, auch
        die Höhe der umbrochenen Hinweise, sonst wird der Dialog gequetscht (Block 127, Breitentest)."""
        super().showEvent(ereignis)
        QTimer.singleShot(0, self._groesse_nachziehen)

    def _groesse_nachziehen(self) -> None:
        raster = self.layout()
        raster.invalidate()
        raster.activate()
        breite = max(self.width(), raster.minimumSize().width())
        hoehe = max(self.height(), raster.minimumSize().height(),
                    raster.heightForWidth(breite) if raster.hasHeightForWidth() else 0)
        self.resize(breite, hoehe)

    def _mm_feld(self, name: str, wert: float) -> QDoubleSpinBox:
        feld = QDoubleSpinBox()
        feld.setAccessibleName(name)
        feld.setRange(DRUCKBETT_MIN_MM, DRUCKBETT_MAX_MM)
        feld.setDecimals(1)
        feld.setSingleStep(5.0)
        feld.setSuffix(" mm")
        feld.setValue(wert)
        return feld

    def _turm_feld(self, name: str, wert: float, praefix: str, mass: bool) -> QDoubleSpinBox:
        feld = QDoubleSpinBox()
        feld.setAccessibleName(name)
        feld.setToolTip(name)
        feld.setRange(1.0 if mass else dr.TURM_MIN_MM, dr.TURM_MAX_MM)
        feld.setDecimals(1)
        feld.setSingleStep(5.0)
        feld.setPrefix(praefix)
        feld.setValue(wert)
        return feld

    def _turm_anzeigen(self) -> None:
        """Turm nur für Bambu Studio; die Felder nur mit Haken."""
        bambu = self.slicer == dr.SLICER_BAMBU
        self.haken_turm.setEnabled(bambu)
        for feld in self.felder_turm:
            feld.setEnabled(bambu and self.haken_turm.isChecked())

    @property
    def slicer(self) -> str:
        return self.auswahl_slicer.currentData()

    def _pfad(self) -> Path | None:
        text = self.feld_pfad.text().strip().strip('"')
        return Path(text) if text else None

    def _pfad_anzeigen(self) -> None:
        pfad = self._pfad()
        name = dr.SLICER_NAMEN[self.slicer]
        if pfad is not None:
            self.label_pfad.setText("" if pfad.is_file() else tx("optionen.druckerdialog.datei_fehlt", pfad=pfad))
            return
        gefunden = dr.slicer_suchen(self.slicer)
        self.feld_pfad.setPlaceholderText(tx("optionen.druckerdialog.platzhalter_gefunden", pfad=gefunden) if gefunden
                                          else tx("optionen.druckerdialog.platzhalter_suchen"))
        self.label_pfad.setText(tx("optionen.druckerdialog.gefunden", pfad=gefunden) if gefunden else
                                tx("optionen.druckerdialog.nicht_gefunden", slicer=name))

    def _pruefen(self) -> bool:
        name = self.feld_name.text().strip()
        doppelt = {name.casefold(), dr.name_aus_anzeige(name, self._bisher).casefold()} & self.andere
        fehler = (tx("optionen.druckerdialog.name_fehlt") if not name else
                  tx("optionen.druckerdialog.name_doppelt") if doppelt else "")
        self.label_fehler.setText(fehler)
        self.knoepfe.button(QDialogButtonBox.Ok).setEnabled(not fehler)
        return not fehler

    def pfad_waehlen(self) -> bool:
        pfad = self.datei_abfrage(self._pfad() or dr.slicer_suchen(self.slicer))
        if pfad is None:
            return False
        self.feld_pfad.setText(str(pfad))
        return True

    def _datei_dialog(self, start: Path | None) -> Path | None:
        pfad, _ = QFileDialog.getOpenFileName(self, tx("optionen.druckerdialog.datei_dialog"),
                                              str(start) if start else r"C:\Program Files",
                                              tx("optionen.druckerdialog.datei_filter"))
        return Path(pfad) if pfad else None

    def ergebnis(self) -> dr.Drucker:
        name = dr.name_aus_anzeige(self.feld_name.text().strip(), self._bisher)
        bambu = self.slicer == dr.SLICER_BAMBU               # der Turm gilt nur für Bambu Studio
        turm = dr.turm([f.value() for f in self.felder_turm]) if bambu and self.haken_turm.isChecked() else None
        return dr.Drucker(name, dr.bett(name, self.feld_breite.value(), self.feld_tiefe.value()), self.slicer,
                          self.haken_zweifarbig.isChecked(), self._pfad(),
                          dr.mindestmodul(self.feld_mindestmodul.value()), turm)
