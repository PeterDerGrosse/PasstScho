# SPDX-License-Identifier: GPL-3.0-or-later
"""Hilfefenster und F1 (Block 133, Lastenheft S103).

`HilfeFenster` ist ein eigenes, nicht-modales Fenster: links Inhaltsverzeichnis (Kapitel und ihre ##-Abschnitte) bzw.
die Trefferliste der Suche, oben Zurück, Vor und Suchfeld, rechts der Text in einem `QTextBrowser` (kein
QtWebEngine). Größe und Lage merkt sich das Hauptfenster je Rechner in den Einstellungen (`SCHLUESSEL_LAGE`).

Der Text kommt aus `hilfe_inhalt`: `HilfeText.loadResource` liefert für eine Kapiteldatei das vorbereitete Markdown
der aktiven Sprache (Rückfall Deutsch), Qt baut daraus das Dokument, und `_nachbearbeiten` setzt danach, was
`setMarkdown` nicht kann: Anker an den Überschriften, Kasten mit dem Text der Hilfe-Karte, Hinweis bei Rückfall,
Platzhalter für fehlende Bilder, Farben der Links, Tasten und Tabellen im Farbmodus, Bildbreite. Nach dem Mockup der
Hilfe (Block 137) kommen nach dem Laden einmal dazu: großer Titel und Einleitung, Zitate als Hinweis-Kasten, in der
Begriffsliste Buchstabenleiste und große Buchstaben. Als Quelle dient der
Dateipfad des Kapitels in der aktiven Sprache; Links wie `12_einsatz.md#spiel` lösen sich daran auf, Zurück/Vor ist der
Verlauf des `QTextBrowser`.

F1 (`F1Filter` am Ereignisfilter der Anwendung aus `gui_rad`, damit es auch in modalen Dialogen greift): Hilfe-Karte offen oder Maus über einem
Element mit Karte → Abschnitt des Kartenschlüssels, in dem Kapitel, in dem der Anker steht; sonst das Kapitel des
offenen Dialogs bzw. der offenen Seite (`ziel_fuer`). Fehlt ein Anker, öffnet das Kapitel oben. Ist ein modaler
Dialog offen, hängt das Fenster für dessen Dauer an ihm, sonst wäre es gesperrt (`an_fenster_haengen`).
"""

from __future__ import annotations

import html
import re
import unicodedata
import weakref
from typing import Callable

import shiboken6

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QRegularExpression, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QImage, QImageReader, QKeySequence, QPainter, QPixmap, QShortcut,
                           QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat,
                           QTextFrameFormat, QTextImageFormat, QTextLength, QTextTable, QTextTableFormat)
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QScrollArea, QSizePolicy, QSplitter,
                               QStackedWidget, QTextBrowser, QTextEdit, QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from . import gui_hilfekarte as hk
from . import gui_rad
from . import hilfe_inhalt as hi
from . import sprache, stil
from .sprache import tx
from .stil import FARBEN, SCHRIFT, symbol

SCHLUESSEL_LAGE = "hilfe_fenster"      # in einstellungen.json: [x, y, Breite, Höhe, maximiert (0/1)]
TITEL_PX = 32                          # Titelleiste über der Lage: muss auf einem Bildschirm liegen
GROESSE_START = QSize(980, 720)
GROESSE_MIN = QSize(560, 400)
BILD_BREITE_MAX = 760                  # Bildschirmfotos werden höchstens so breit gezeigt
SPALTE_MAX = 800                       # Textspalte höchstens so breit (Block 137, Mockup: Spalte etwa 700 px)
SUCHE_BREITE_MAX = 420                 # Suchfeld rechts im Kopf
ZEILENHOEHE = 145                      # Zeilenabstand der Absätze in Prozent
ROLLE_ZIEL = Qt.UserRole + 1
ROLLE_GRUPPE = Qt.UserRole + 2         # Gruppenkopf im Inhaltsverzeichnis (nicht wählbar)
KARTE_SYMBOL = "passtscho-hilfe:karte"  # Ressource des runden „?“ im Kasten der Hilfe-Karte
_PROPORTIONAL = QTextBlockFormat.LineHeightTypes.ProportionalHeight.value
_FEST = QTextBlockFormat.LineHeightTypes.FixedHeight.value
_BEGRIFF = re.compile(r"^(.+?)\s*[:：]\s*")   # „Begriff: Erklärung“ (zh mit vollbreitem Doppelpunkt)

# Kapitel je Dialog (Klassenname, auch geerbt); die Seiten stehen in `ziel_fuer`
DIALOG_KAPITEL = {
    "UebernahmeDialog": "10_erfassung.md",
    "ListenDialog": "11_bibliotheken.md",
    "KatalogDialog": "11_bibliotheken.md",
    "StandardBinDialog": "12_einsatz.md",
    "RasterDialog": "12_einsatz.md",
    "StandDialog": "12_einsatz.md",
    "VorgabenDialog": "12_einsatz.md",
    "ExportDialog": "15_export_drucken.md",
    "DruckDialog": "15_export_drucken.md",
    "StuecklisteDialog": "15_export_drucken.md",
    "ErgebnisFenster": "15_export_drucken.md",
    "OptionenDialog": "16_optionen.md",
    "DruckerDialog": "16_optionen.md",
}
SEITEN_KAPITEL = ("10_erfassung.md", "11_bibliotheken.md", "12_einsatz.md", "13_schublade.md")
BIBLIOTHEK_ANKER = ("werkzeuge", "einsaetze", "schubladen")
_MARKEN = QRegularExpression(r"@@(karte:[a-z0-9_]*|bildfehlt|rueckfall)@@")


ERSTE_SCHRITTE = hi.ERSTE_SCHRITTE


def link_html(text: str, ziel: str) -> str:
    """Link für ein QLabel mit Rich Text (leere Zustände): `linkActivated` liefert das Ziel in der Hilfe."""
    return f'<a href="{html.escape(ziel)}" style="color: {FARBEN["link"]}; text-decoration: none;">' \
           f"{html.escape(text)}</a>"


def ziel_text(datei: str, anker: str = "") -> str:
    return f"{datei}#{anker}" if anker else datei


def _mit_anker(datei: str, anker: str) -> str:
    """`datei#anker`, wenn der Anker im Kapitel steht, sonst nur das Kapitel (öffnet oben)."""
    return ziel_text(datei, anker if anker in hi.anker(hi.quelle(datei, sprache.aktiv())[0]) else "")


def karten_text(schluessel: str) -> str:
    if schluessel not in hk.KARTEN:
        return ""
    return f"{tx(f'hilfekarten.{schluessel}.titel')} {tx(f'hilfekarten.{schluessel}.satz')}"


def ziel_fuer(hauptfenster) -> str:
    """Ziel für F1 (siehe Modul-Docstring)."""
    schluessel = hk.karte_fuer_f1()
    if schluessel:
        datei = hi.kapitel_mit_anker(schluessel, sprache.aktiv())
        if datei:
            return ziel_text(datei, schluessel)
    bereich = hauptfenster.bereiche.currentIndex()
    w = QApplication.activeModalWidget() or QApplication.activeWindow()
    while w is not None and w is not hauptfenster:
        for klasse in type(w).__mro__:
            datei = DIALOG_KAPITEL.get(klasse.__name__)
            if datei:
                if klasse.__name__ == "ExportDialog" and bereich == 3:
                    return "14_grundplatte.md"         # im Bereich Schublade exportiert er die Grundplatten
                return datei
        eltern = w.parentWidget()
        w = eltern.window() if eltern is not None else None
    if bereich == 1:
        index = hauptfenster.bibliotheken.index
        if 0 <= index < len(BIBLIOTHEK_ANKER):
            return _mit_anker(SEITEN_KAPITEL[1], BIBLIOTHEK_ANKER[index])
    return SEITEN_KAPITEL[bereich] if 0 <= bereich < len(SEITEN_KAPITEL) else hi.ERSTE_SCHRITTE


class F1Filter:
    """F1 an der Anwendung abfangen. Kein eigener Ereignisfilter: Ein Filter an der Anwendung sieht jedes Ereignis
    und kostet in Python bei jedem etwas; F1 hängt deshalb am Filter des Scrollrads (`gui_rad`), der nur Tasten an
    `taste` weitergibt. Die Rückrufe der Hauptfenster hängen schwach daran; der erste, der True liefert, hat F1
    verarbeitet."""

    def __init__(self) -> None:
        self.rueckrufe: list[weakref.WeakMethod] = []

    def taste(self, ereignis) -> bool:
        if ereignis.key() != Qt.Key_F1 or ereignis.isAutoRepeat() or ereignis.modifiers() & ~Qt.KeypadModifier:
            return False
        for ref in list(self.rueckrufe):
            rueckruf = ref()
            if rueckruf is None or not shiboken6.isValid(rueckruf.__self__):
                self.rueckrufe.remove(ref)
                continue
            if rueckruf():
                return True
        return False


F1 = F1Filter()


def f1_anmelden(rueckruf: Callable[[], bool]) -> F1Filter:
    """Rückruf (gebundene Methode eines Hauptfensters) für F1 anmelden und den Filter der Anwendung (gui_rad) darauf
    verweisen lassen."""
    gui_rad.installieren(QApplication.instance())
    gui_rad.tasten_setzen(F1.taste)
    F1.rueckrufe.append(weakref.WeakMethod(rueckruf))
    return F1


class HilfeText(QTextBrowser):
    """Textfläche: lädt Kapitel aus `hilfe_inhalt` und bearbeitet das Dokument nach (siehe Modul-Docstring)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("hilfetext")
        self.setOpenLinks(True)
        self.setOpenExternalLinks(True)
        self.ueberschriften: list[tuple[int, str, str | None]] = []
        self.anker_namen: list[str] = []
        self.rueckfall = False
        self._frisch = False                       # Kapitel frisch geladen: Kästen, Leiste usw. einmal setzen
        self._datei = ""
        self.sourceChanged.connect(self._nach_laden)

    @staticmethod
    def kapitel_url(datei: str, anker: str = "") -> QUrl:
        url = QUrl.fromLocalFile(str(hi.kapitel_pfad(datei, sprache.aktiv()).resolve()))
        if anker:
            url.setFragment(anker)
        return url

    def kapitel(self) -> str:
        name = self.source().fileName()
        return name if name in hi.KAPITEL else ""

    def loadResource(self, typ, url):  # noqa: N802
        if typ == QTextDocument.ImageResource and url.isLocalFile():
            bild = QImage(url.toLocalFile())
            if bild.isNull():
                return super().loadResource(typ, url)
            grenze = self._bildgrenze()
            if bild.width() > grenze:
                # glatt vorskalieren: das Dokument skaliert selbst nur grob, Bildschirmfotos wären unlesbar
                return bild.scaledToWidth(grenze, Qt.SmoothTransformation)
            return bild
        if url.isLocalFile() and url.fileName() in hi.KAPITEL:
            code = sprache.aktiv()
            text, aus = hi.quelle(url.fileName(), code)
            self.rueckfall = aus != code
            self._frisch = True
            self._datei = url.fileName()
            self.ueberschriften = hi.ueberschriften(text)
            self.anker_namen = hi.anker_liste(text)
            return hi.vorbereiten(text, code, "hell" if stil.ist_hell() else "dunkel", self.rueckfall)
        return super().loadResource(typ, url)

    def _nach_laden(self, url: QUrl) -> None:
        self._nachbearbeiten()
        if url.fragment():
            self.scrollToAnchor(url.fragment())
        else:
            self.verticalScrollBar().setValue(0)

    # Nachbearbeitung des Dokuments

    def _nachbearbeiten(self) -> None:
        if not self._frisch:
            return          # Sprung zu einem Anker im selben Kapitel: das Dokument ist schon umgebaut (Block 137)
        self._frisch = False
        doc = self.document()
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        try:
            self._ueberschriften_setzen(doc)
            self._fragmente_faerben(doc)
            self._tabellen(doc.rootFrame())
            # vor den Marken: Einleitung und Leiste überspringen Absätze mit @@ (Hinweis bei Rückfall, Karte)
            self._titel_und_einleitung(doc)
            self._kaesten(doc)
            if self._datei == hi.BEGRIFFE:
                self._begriffe(doc)
            self._marken_ersetzen(doc)
            self._leere_um_rahmen(doc)
        finally:
            cursor.endEditBlock()
        doc.setModified(False)

    def _ueberschriften_setzen(self, doc: QTextDocument) -> None:
        i = 0
        block = doc.begin()
        while block.isValid():
            ebene = block.blockFormat().headingLevel()
            if ebene > 0 and i < len(self.anker_namen):
                c = QTextCursor(block)
                c.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                f = QTextCharFormat()
                f.setAnchor(True)
                f.setAnchorNames([self.anker_namen[i]])
                f.setForeground(QColor(FARBEN["text_stark"]))
                c.mergeCharFormat(f)
                abstand = block.blockFormat()
                abstand.setTopMargin(4 if ebene == 1 else 18)
                abstand.setBottomMargin(10 if ebene == 1 else 6)
                c.setBlockFormat(abstand)
                if c.selectedText() == "":
                    c.insertText("​", f)              # leere Überschrift: der Anker braucht ein Zeichen
                i += 1
            elif ebene == 0 and QTextCursor(block).currentFrame() is doc.rootFrame():
                abstand = block.blockFormat()              # Absätze mit Luft dazwischen (setMarkdown setzt keine)
                abstand.setBottomMargin(3 if block.textList() is not None else 8)
                if block.text().strip() and "\ufffc" not in block.text():      # nicht bei Bildern
                    abstand.setLineHeight(ZEILENHOEHE, _PROPORTIONAL)
                QTextCursor(block).setBlockFormat(abstand)
            block = block.next()

    def _fragmente_faerben(self, doc: QTextDocument) -> None:
        aenderungen: list[tuple[int, int, QTextCharFormat]] = []
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                teil = it.fragment()
                cf = teil.charFormat()
                f = None
                if cf.isImageFormat():
                    pass                                   # Größe: _bilder_anpassen
                elif cf.isAnchor() and cf.anchorHref():
                    f = QTextCharFormat()
                    f.setForeground(QColor(FARBEN["link"]))
                    f.setFontUnderline(False)
                elif cf.fontFixedPitch() and not block.blockFormat().nonBreakableLines():
                    # `Code` und <kbd> im Text: wie eine Taste, in der Textschrift; Codeblöcke bleiben Festbreite
                    f = QTextCharFormat()
                    f.setFontFamilies([self.font().family()])
                    f.setFontFixedPitch(False)
                    if self.font().pointSizeF() > 0:
                        f.setFontPointSize(self.font().pointSizeF())
                    f.setBackground(QColor(FARBEN["rahmen"]))
                    f.setForeground(QColor(FARBEN["text_stark"]))
                if f is not None:
                    aenderungen.append((teil.position(), teil.length(), f))
                it += 1
            block = block.next()
        for pos, laenge, f in aenderungen:
            c = QTextCursor(doc)
            c.setPosition(pos)
            c.setPosition(pos + laenge, QTextCursor.KeepAnchor)
            c.mergeCharFormat(f)
        self._bilder_anpassen()

    def _bilder_anpassen(self) -> None:
        """Bilder auf die Breite der Textfläche bringen (nach dem Laden und bei jeder Größenänderung)."""
        doc = self.document()
        grenze = self._bildgrenze()
        aenderungen = []
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                teil = it.fragment()
                if teil.charFormat().isImageFormat():
                    f = self._bildformat(teil.charFormat().toImageFormat(), grenze)
                    if f is not None and abs(f.width() - teil.charFormat().toImageFormat().width()) > 0.5:
                        aenderungen.append((teil.position(), teil.length(), f))
                it += 1
            block = block.next()
        for pos, laenge, f in aenderungen:
            c = QTextCursor(doc)
            c.setPosition(pos)
            c.setPosition(pos + laenge, QTextCursor.KeepAnchor)
            c.mergeCharFormat(f)
        doc.setModified(False)

    def resizeEvent(self, ereignis) -> None:  # noqa: N802
        super().resizeEvent(ereignis)
        if ereignis.size().width() != ereignis.oldSize().width():
            self._spalte_anpassen()
            self._bilder_anpassen()

    def _spalte_anpassen(self) -> None:
        """Textspalte höchstens SPALTE_MAX breit, links bündig (lange Zeilen liest niemand gern). Mit Abstand zwischen
        Ein- und Ausschalten, damit die Bildlaufleiste kein Hin und Her auslöst."""
        frei = self.viewport().width()
        fest = self.lineWrapMode() == QTextEdit.FixedPixelWidth
        if not fest and frei > SPALTE_MAX + 60:
            self.setLineWrapMode(QTextEdit.FixedPixelWidth)
            self.setLineWrapColumnOrWidth(SPALTE_MAX)
        elif fest and frei < SPALTE_MAX + 30:
            self.setLineWrapMode(QTextEdit.WidgetWidth)

    # Bild in Originalgröße

    def bild_an(self, punkt) -> str:
        """Dateipfad des Bilds an einem Punkt der Textfläche (Viewport-Koordinaten), sonst leer."""
        ort = QPointF(punkt) + QPointF(self.horizontalScrollBar().value(), self.verticalScrollBar().value())
        name = self.document().documentLayout().imageAt(ort)
        return QUrl(name).toLocalFile() if name else ""

    def mouseMoveEvent(self, ereignis) -> None:  # noqa: N802
        super().mouseMoveEvent(ereignis)
        if not self.anchorAt(ereignis.position().toPoint()):
            hand = bool(self.bild_an(ereignis.position()))
            self.viewport().setCursor(Qt.PointingHandCursor if hand else Qt.IBeamCursor)

    def mouseReleaseEvent(self, ereignis) -> None:  # noqa: N802
        super().mouseReleaseEvent(ereignis)
        if ereignis.button() == Qt.LeftButton and not self.textCursor().hasSelection():
            pfad = self.bild_an(ereignis.position())
            if pfad:
                self.bild_zeigen(pfad)

    def bild_zeigen(self, pfad: str) -> "BildFenster":
        """Bild in Originalgröße in einem eigenen Fenster mit Bildlauf (Klick auf ein Bild)."""
        fenster = BildFenster(pfad, self.window())
        fenster.show()
        fenster.raise_()
        return fenster

    def _bildgrenze(self) -> int:
        """Bilder höchstens BILD_BREITE_MAX und nicht breiter als die Textfläche (kein waagrechter Bildlauf)."""
        breite = self.viewport().width()
        if self.lineWrapMode() == QTextEdit.FixedPixelWidth:
            breite = min(breite, self.lineWrapColumnOrWidth())
        frei = breite - 2 * int(self.document().documentMargin()) - 8
        return max(320, min(BILD_BREITE_MAX, frei))

    @staticmethod
    def _bildformat(alt: QTextImageFormat, grenze: int = BILD_BREITE_MAX) -> QTextImageFormat | None:
        pfad = QUrl(alt.name()).toLocalFile()
        groesse = QImageReader(pfad).size() if pfad else QSize()
        if not groesse.isValid() or groesse.width() <= 0:
            return None
        neu = QTextImageFormat()
        breite = min(groesse.width(), grenze)
        neu.setWidth(breite)
        neu.setHeight(groesse.height() * breite / groesse.width())
        return neu

    def _tabellen(self, rahmen) -> None:
        for kind in rahmen.childFrames():
            if isinstance(kind, QTextTable):        # läuft vor den Karten: deren Tabelle bleibt ohne Stil
                f = kind.format()
                f.setBorder(1)
                f.setBorderBrush(QColor(FARBEN["rahmen_hell"]))
                f.setBorderStyle(QTextFrameFormat.BorderStyle_Solid)
                f.setBorderCollapse(True)
                f.setCellPadding(6)
                f.setCellSpacing(0)
                kind.setFormat(f)
                for spalte in range(kind.columns()):           # Kopfzeile auf Panelgrund (Mockup th)
                    zelle = kind.cellAt(0, spalte)
                    zf = zelle.format().toTableCellFormat()
                    zf.setBackground(QColor(FARBEN["panel"]))
                    zelle.setFormat(zf)
            self._tabellen(kind)

    def _marken_ersetzen(self, doc: QTextDocument) -> None:
        c = doc.find(_MARKEN)
        while not c.isNull():
            marke = c.selectedText()[2:-2]
            if marke.startswith("karte:"):
                self._karte_einsetzen(c, marke.removeprefix("karte:"))
            else:
                f = QTextCharFormat()
                f.setForeground(QColor(FARBEN["text_gedaempft"]))
                f.setFontItalic(True)
                c.insertText(tx("hilfe.fenster.bild_fehlt") if marke == "bildfehlt"
                             else tx("hilfe.fenster.rueckfall"), f)
            c = doc.find(_MARKEN, c)

    def _karte_einsetzen(self, c: QTextCursor, schluessel: str) -> None:
        """Kasten mit Titel und Satz der Hilfe-Karte (aus der Sprachdatei, nicht abgeschrieben), Block 137 nach dem
        Mockup: Akzentgrund, links ein rundes „?“, darüber klein „Hilfe-Karte“. Eine Karte, die es im Code noch nicht
        gibt, fällt still weg (statt ihres Schlüssels)."""
        c.removeSelectedText()
        if schluessel not in hk.KARTEN:
            return
        self.document().addResource(QTextDocument.ImageResource, QUrl(KARTE_SYMBOL), _karten_symbol())
        rahmen = QTextFrameFormat()
        rahmen.setBackground(QColor(FARBEN["nav_an_grund"]))
        rahmen.setBorder(1)
        rahmen.setBorderBrush(QColor(FARBEN["nav_an_rand"]))
        rahmen.setBorderStyle(QTextFrameFormat.BorderStyle_Solid)
        rahmen.setPadding(10)
        rahmen.setTopMargin(4)
        rahmen.setBottomMargin(8)
        c.insertFrame(rahmen)
        tabelle = QTextTableFormat()
        tabelle.setBorder(0)
        tabelle.setBorderStyle(QTextFrameFormat.BorderStyle_None)
        tabelle.setCellPadding(0)
        tabelle.setCellSpacing(0)
        tabelle.setWidth(QTextLength(QTextLength.PercentageLength, 100))
        tabelle.setColumnWidthConstraints([QTextLength(QTextLength.FixedLength, 40),
                                           QTextLength(QTextLength.VariableLength, 0)])
        t = c.insertTable(1, 2, tabelle)
        bild = QTextImageFormat()
        bild.setName(KARTE_SYMBOL)
        bild.setWidth(26)
        bild.setHeight(26)
        t.cellAt(0, 0).firstCursorPosition().insertImage(bild)
        z = t.cellAt(0, 1).firstCursorPosition()
        marke = QTextCharFormat()
        marke.setFontCapitalization(QFont.AllUppercase)
        marke.setFontLetterSpacingType(QFont.AbsoluteSpacing)
        marke.setFontLetterSpacing(0.6)
        marke.setProperty(QTextFormat.FontPixelSize, SCHRIFT["klein"] - 1)
        marke.setForeground(QColor(FARBEN["nav_an_text"]))
        z.insertText(tx("hilfe.fenster.karte_marke"), marke)
        z.insertBlock()
        fett = QTextCharFormat()
        fett.setFontWeight(QFont.DemiBold)
        fett.setForeground(QColor(FARBEN["text_stark"]))
        z.insertText(tx(f"hilfekarten.{schluessel}.titel"), fett)
        z.insertBlock()
        satz = QTextCharFormat()
        satz.setForeground(QColor(FARBEN["text_hell"]))
        z.insertText(tx(f"hilfekarten.{schluessel}.satz"), satz)

    # Umbau nach dem Laden (Block 137, Mockup der Hilfe)

    def _schriftgroesse(self) -> int:
        groesse = self.font().pixelSize()
        return groesse if groesse > 0 else SCHRIFT["normal"]

    def _titel_und_einleitung(self, doc: QTextDocument) -> None:
        """Titel größer, der erste Absatz danach als Einleitung etwas größer und heller (Mockup .lead)."""
        groesse = self._schriftgroesse()
        titel_gesehen = False
        block = doc.begin()
        while block.isValid():
            ebene = block.blockFormat().headingLevel()
            if ebene == 1 and not titel_gesehen:
                titel_gesehen = True
                teile = []
                it = block.begin()
                while not it.atEnd():
                    teile.append((it.fragment().position(), it.fragment().length(), it.fragment().charFormat()))
                    it += 1
                for pos, laenge, f in teile:
                    # Größe in Pixeln statt der Stufe aus setMarkdown (die rechnet von Punkten und schlüge sie)
                    f.clearProperty(QTextFormat.FontSizeAdjustment)
                    f.setProperty(QTextFormat.FontPixelSize, round(groesse * 2))
                    c = QTextCursor(doc)
                    c.setPosition(pos)
                    c.setPosition(pos + laenge, QTextCursor.KeepAnchor)
                    c.setCharFormat(f)
            elif ebene > 1:
                return
            elif titel_gesehen and self._ist_absatz(doc, block):
                einleitung = QTextCharFormat()
                einleitung.setProperty(QTextFormat.FontPixelSize, round(groesse * 1.15))
                self._faerben(block, einleitung, FARBEN["text_hell"])
                bf = block.blockFormat()
                bf.setBottomMargin(14)
                QTextCursor(block).setBlockFormat(bf)
                return
            block = block.next()

    @staticmethod
    def _ist_absatz(doc: QTextDocument, block) -> bool:
        """Gewöhnlicher Absatz mit Text im Hauptrahmen (keine Liste, Tabelle, Marke, Überschrift)."""
        return (block.blockFormat().headingLevel() == 0 and block.textList() is None and bool(block.text().strip())
                and not block.text().startswith("@@") and QTextCursor(block).currentFrame() is doc.rootFrame())

    @staticmethod
    def _faerben(block, f: QTextCharFormat, farbe: str | None, ab: int = 0) -> None:
        """`f` auf die Teile des Blocks ab Stelle `ab` legen; `farbe` nur auf Teile, die keine Links sind."""
        teile = []
        it = block.begin()
        while not it.atEnd():
            teil = it.fragment()
            if teil.position() + teil.length() > block.position() + ab:
                teile.append((max(teil.position(), block.position() + ab), teil.position() + teil.length(),
                              teil.charFormat().isAnchor() and bool(teil.charFormat().anchorHref())))
            it += 1
        for von, bis, link in teile:
            g = QTextCharFormat(f)
            if farbe and not link:
                g.setForeground(QColor(farbe))
            c = QTextCursor(block.document())
            c.setPosition(von)
            c.setPosition(bis, QTextCursor.KeepAnchor)
            c.mergeCharFormat(g)

    def _kaesten(self, doc: QTextDocument) -> None:
        """Zitate (`> …`) als Hinweis-Kasten mit warmem Grund (Mockup .praxis, .tip); aufeinander folgende
        Zitatzeilen bilden einen Kasten."""
        gruppen: list[list] = []
        block = doc.begin()
        while block.isValid():
            if block.blockFormat().intProperty(QTextFormat.BlockQuoteLevel) > 0 \
                    and QTextCursor(block).currentFrame() is doc.rootFrame():
                if gruppen and gruppen[-1][-1].next() == block:
                    gruppen[-1].append(block)
                else:
                    gruppen.append([block])
            block = block.next()
        for gruppe in reversed(gruppen):
            c = QTextCursor(doc)
            c.setPosition(gruppe[0].position())
            c.setPosition(gruppe[-1].position() + gruppe[-1].length() - 1, QTextCursor.KeepAnchor)
            rahmen = QTextFrameFormat()
            rahmen.setBackground(QColor(FARBEN["kasten"]))
            rahmen.setBorder(1)
            rahmen.setBorderBrush(QColor(FARBEN["kasten_rand"]))
            rahmen.setBorderStyle(QTextFrameFormat.BorderStyle_Solid)
            rahmen.setPadding(10)
            rahmen.setTopMargin(4)
            rahmen.setBottomMargin(8)
            kasten = c.insertFrame(rahmen)
            vor = doc.findBlock(kasten.firstPosition()).previous()       # Rest des Zitats vor dem Kasten
            if vor.isValid():
                bf = vor.blockFormat()
                bf.clearProperty(QTextFormat.BlockQuoteLevel)
                QTextCursor(vor).setBlockFormat(bf)
            b = doc.findBlock(kasten.firstPosition())
            while b.isValid() and b.position() < kasten.lastPosition():
                bf = b.blockFormat()
                bf.clearProperty(QTextFormat.BlockQuoteLevel)
                bf.setLeftMargin(0)
                bf.setRightMargin(0)
                bf.setTopMargin(0)
                bf.setBottomMargin(0 if b.next().position() >= kasten.lastPosition() else 6)
                bf.setLineHeight(ZEILENHOEHE, _PROPORTIONAL)
                QTextCursor(b).setBlockFormat(bf)
                self._fett_und_text(b)
                b = b.next()

    @staticmethod
    def _fett_und_text(block) -> None:
        """Farben im Hinweis-Kasten: fetter Anfang in `kasten_marke`, übriger Text `kasten_text`, Links bleiben."""
        teile = []
        it = block.begin()
        while not it.atEnd():
            teil = it.fragment()
            cf = teil.charFormat()
            if not (cf.isAnchor() and cf.anchorHref()) and not cf.isImageFormat():
                fett = cf.fontWeight() >= QFont.DemiBold
                teile.append((teil.position(), teil.length(), FARBEN["kasten_marke" if fett else "kasten_text"]))
            it += 1
        for pos, laenge, farbe in teile:
            c = QTextCursor(block.document())
            c.setPosition(pos)
            c.setPosition(pos + laenge, QTextCursor.KeepAnchor)
            f = QTextCharFormat()
            f.setForeground(QColor(farbe))
            c.mergeCharFormat(f)

    def _leere_um_rahmen(self, doc: QTextDocument) -> None:
        """Ein Rahmen (Kasten, Hilfe-Karte) steht im Dokument zwischen zwei leeren Absätzen; die sollen keinen
        Abstand machen."""
        flach = []
        for rahmen in doc.rootFrame().childFrames():
            if isinstance(rahmen, QTextTable):
                continue
            for b in (doc.findBlock(rahmen.firstPosition()).previous(), doc.findBlock(rahmen.lastPosition() + 1)):
                if b.isValid() and not b.text() and QTextCursor(b).currentFrame() is doc.rootFrame():
                    flach.append(b)
        for b in flach:
            bf = b.blockFormat()
            bf.setTopMargin(0)
            bf.setBottomMargin(0)
            bf.setLineHeight(1, _FEST)
            QTextCursor(b).setBlockFormat(bf)

    def _begriffe(self, doc: QTextDocument) -> None:
        """Begriffsliste (Mockup 21_begriffe): Begriff fett in eigener Zeile, Erklärung darunter heller; je
        Anfangsbuchstabe ein großer Buchstabe mit Anker `buchstabe_<x>` und über der Liste eine Leiste mit den
        Buchstaben als Links. Ohne lateinische Anfangsbuchstaben (zh) zeigt die Leiste die Abschnitte."""
        eintraege = []
        block = doc.begin()
        while block.isValid():
            if self._ist_absatz(doc, block) and not block.begin().atEnd():
                teil = block.begin().fragment()
                m = _BEGRIFF.match(block.text())
                if m and teil.charFormat().fontWeight() >= QFont.DemiBold \
                        and teil.text().strip(" :：") == m.group(1).strip():
                    eintraege.append((block, m))
            block = block.next()
        if not eintraege:
            return
        erste: dict[str, object] = {}
        lateinisch = 0
        for block, m in eintraege:
            # Begriff und Erklärung: Doppelpunkt durch Zeilenumbruch im Absatz ersetzen
            c = QTextCursor(doc)
            c.setPosition(block.position() + m.end(1))
            c.setPosition(block.position() + m.end(), QTextCursor.KeepAnchor)
            c.insertText("\u2028", QTextCharFormat())
            erklaerung = QTextCharFormat()
            erklaerung.setFontWeight(QFont.Normal)
            self._faerben(block, erklaerung, FARBEN["text_hell"], m.end(1) + 1)
            buchstabe = unicodedata.normalize("NFD", m.group(1).strip())[:1].upper()
            if "A" <= buchstabe <= "Z":
                lateinisch += 1
                erste.setdefault(buchstabe, block)
        if 2 * lateinisch < len(eintraege):
            erste = {}                       # zh: einzelne lateinische Begriffe (Data-Matrix) ergeben keine Leiste
        if erste:
            leiste = [(b, f"buchstabe_{b.lower()}") for b in erste]
            groesse = self._schriftgroesse()
            for buchstabe, block in reversed(list(erste.items())):
                c = QTextCursor(block.previous())
                c.movePosition(QTextCursor.EndOfBlock)
                bf = QTextBlockFormat()
                bf.setTopMargin(14)
                bf.setBottomMargin(2)
                cf = QTextCharFormat()
                cf.setFontWeight(QFont.Bold)
                cf.setProperty(QTextFormat.FontPixelSize, round(groesse * 1.5))
                cf.setForeground(QColor(FARBEN["akzent_text"]))
                cf.setAnchor(True)
                cf.setAnchorNames([f"buchstabe_{buchstabe.lower()}"])
                c.insertBlock(bf, cf)
                c.insertText(buchstabe, cf)
        else:
            leiste = []
            block = doc.begin()
            while block.isValid():
                if block.blockFormat().headingLevel() == 2 and not block.begin().atEnd():
                    namen = block.begin().fragment().charFormat().anchorNames()
                    if namen:
                        leiste.append((block.text().replace("\u200b", ""), namen[0]))
                block = block.next()
        self._leiste_einsetzen(doc, leiste)

    def _leiste_einsetzen(self, doc: QTextDocument, leiste: list[tuple[str, str]]) -> None:
        """Buchstabenleiste nach der Einleitung: je Eintrag ein Link mit Akzentgrund (Mockup .rail)."""
        if not leiste:
            return
        nach = None
        block = doc.begin()
        while block.isValid():
            ebene = block.blockFormat().headingLevel()
            if ebene == 1:
                nach = block
            elif ebene > 1:
                break
            elif nach is not None and self._ist_absatz(doc, block):
                nach = block
                break
            block = block.next()
        if nach is None:
            return
        c = QTextCursor(nach)
        c.movePosition(QTextCursor.EndOfBlock)
        bf = QTextBlockFormat()
        bf.setTopMargin(2)
        bf.setBottomMargin(12)
        bf.setLineHeight(190, _PROPORTIONAL)
        c.insertBlock(bf, QTextCharFormat())
        for i, (text, anker) in enumerate(leiste):
            if i:
                c.insertText("  ", QTextCharFormat())
            f = QTextCharFormat()
            f.setAnchor(True)
            f.setAnchorHref(f"#{anker}")
            f.setFontWeight(QFont.DemiBold)
            f.setBackground(QColor(FARBEN["nav_an_grund"]))
            f.setForeground(QColor(FARBEN["nav_an_text"]))
            c.insertText(f"\u00a0{text}\u00a0", f)


def _karten_symbol() -> QImage:
    """Rundes „?“ in Akzentfarbe für den Kasten der Hilfe-Karte, doppelt aufgelöst."""
    bild = QImage(52, 52, QImage.Format_ARGB32_Premultiplied)
    bild.fill(Qt.transparent)
    p = QPainter(bild)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor(FARBEN["akzent"])))
    p.drawEllipse(QRectF(1, 1, 50, 50))
    schrift = QFont(SCHRIFT["familie"].split(",")[0].strip('" '))
    schrift.setPixelSize(30)
    schrift.setWeight(QFont.Bold)
    p.setFont(schrift)
    p.setPen(QColor(FARBEN["auf_akzent"]))
    p.drawText(QRectF(0, 0, 52, 52), Qt.AlignCenter, "?")
    p.end()
    bild.setDevicePixelRatio(2)
    return bild


class BildFenster(QDialog):
    """Ein Bild der Hilfe in Originalgröße, nicht-modal, mit Bildlauf; höchstens 90 % des Bildschirms groß."""

    def __init__(self, pfad: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setWindowTitle(tx("hilfe.fenster.bild_titel"))
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        self.flaeche = QScrollArea()
        self.flaeche.setWidgetResizable(False)
        self.label_bild = QLabel()
        self.label_bild.setPixmap(QPixmap(pfad))
        self.label_bild.adjustSize()
        self.flaeche.setWidget(self.label_bild)
        spalte.addWidget(self.flaeche)
        bild = self.label_bild.pixmap().size()
        frei = (parent.screen() if parent is not None else QApplication.primaryScreen()).availableGeometry()
        self.resize(min(bild.width() + 24, int(frei.width() * 0.9)), min(bild.height() + 24, int(frei.height() * 0.9)))


class HilfeFenster(QWidget):
    """Das Hilfefenster (siehe Modul-Docstring). `lage` ist die gemerkte Lage [x, y, Breite, Höhe] oder None,
    `lage_merken(liste)` wird beim Verstecken mit der aktuellen Lage gerufen. „Über PasstScho“ rechts im Kopf meldet
    `ueber_angefordert` (Block 138; ein Hilfe-Menü gibt es nicht, der „?“-Knopf öffnet weiter direkt die Hilfe)."""

    ueber_angefordert = Signal()

    def __init__(self, parent: QWidget | None = None, lage=None,
                 lage_merken: Callable[[list[int]], None] | None = None) -> None:
        super().__init__(parent, Qt.Window)
        self.setObjectName("hilfefenster")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle(tx("hilfe.fenster.titel"))
        self.setMinimumSize(GROESSE_MIN)
        self.lage = lage
        self.lage_merken = lage_merken
        self._heimat = parent
        self._gastgeber: QWidget | None = None
        self._lage_gesetzt = False
        self._maximiert = False

        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        kopf = QWidget()
        kopf.setObjectName("hilfekopf")
        kopf.setAttribute(Qt.WA_StyledBackground, True)
        zeile = QHBoxLayout(kopf)
        zeile.setContentsMargins(12, 8, 12, 8)
        zeile.setSpacing(6)
        self.knopf_zurueck = self._knopf("pfeil_links", tx("hilfe.fenster.zurueck"), tx("hilfe.fenster.zurueck_tipp"))
        self.knopf_vor = self._knopf("pfeil_rechts", tx("hilfe.fenster.vor"), tx("hilfe.fenster.vor_tipp"))
        zeile.addWidget(self.knopf_zurueck)
        zeile.addWidget(self.knopf_vor)
        zeile.addSpacing(8)
        self.label_titel = QLabel(f"PasstScho · {tx('hilfe.fenster.titel')}")      # Mockup: Titel im Kopf
        self.label_titel.setObjectName("hilfetitel")
        zeile.addWidget(self.label_titel)
        zeile.addStretch(1)
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("hilfe.fenster.suche_platzhalter"))
        self.feld_suche.setToolTip(tx("hilfe.fenster.suche_tipp"))
        self.feld_suche.setAccessibleName(tx("hilfe.fenster.suche_platzhalter"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.setMaximumWidth(SUCHE_BREITE_MAX)
        self.feld_suche.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        zeile.addWidget(self.feld_suche, 2)
        self.knopf_ueber = QToolButton()
        self.knopf_ueber.setText(tx("hilfe.fenster.ueber"))
        self.knopf_ueber.setToolTip(tx("hilfe.fenster.ueber_tipp"))
        self.knopf_ueber.setAutoRaise(True)
        self.knopf_ueber.clicked.connect(self.ueber_angefordert.emit)
        zeile.addWidget(self.knopf_ueber)
        spalte.addWidget(kopf)

        self.teiler = QSplitter(Qt.Horizontal)
        self.teiler.setChildrenCollapsible(False)
        self.links = QStackedWidget()
        self.baum_inhalt = QTreeWidget()
        self.baum_inhalt.setObjectName("hilfeinhalt")
        self.baum_inhalt.setHeaderHidden(True)
        self.baum_inhalt.setAccessibleName(tx("hilfe.fenster.inhalt_zugang"))
        self.baum_inhalt.itemClicked.connect(self._eintrag_gewaehlt)
        self.baum_inhalt.itemActivated.connect(self._eintrag_gewaehlt)
        self.liste_treffer = QListWidget()
        self.liste_treffer.setObjectName("hilfetreffer")
        self.liste_treffer.setAccessibleName(tx("hilfe.fenster.treffer_zugang"))
        self.liste_treffer.setWordWrap(True)
        self.liste_treffer.itemClicked.connect(self._eintrag_gewaehlt)
        self.liste_treffer.itemActivated.connect(self._eintrag_gewaehlt)
        self.links.addWidget(self.baum_inhalt)
        self.links.addWidget(self.liste_treffer)
        self.links.setMinimumWidth(200)
        self.text = HilfeText()
        self.teiler.addWidget(self.links)
        self.teiler.addWidget(self.text)
        self.teiler.setStretchFactor(1, 1)
        self.teiler.setSizes([270, 700])
        spalte.addWidget(self.teiler, 1)

        self.knopf_zurueck.clicked.connect(self.text.backward)
        self.knopf_vor.clicked.connect(self.text.forward)
        self.text.backwardAvailable.connect(self.knopf_zurueck.setEnabled)
        self.text.forwardAvailable.connect(self.knopf_vor.setEnabled)
        self.text.sourceChanged.connect(self._kapitel_markieren)
        self.knopf_zurueck.setEnabled(False)
        self.knopf_vor.setEnabled(False)
        self._suchtakt = QTimer(self)
        self._suchtakt.setSingleShot(True)
        self._suchtakt.setInterval(200)
        self._suchtakt.timeout.connect(lambda: self.suchen(self.feld_suche.text()))
        self.feld_suche.textChanged.connect(lambda _t: self._suchtakt.start())
        self.feld_suche.returnPressed.connect(self._erster_treffer)
        self.kuerzel_suche = QShortcut(QKeySequence.Find, self)            # Strg+F: ins Suchfeld
        self.kuerzel_suche.activated.connect(self._suche_fokus)
        self.inhalt_fuellen()
        self.farben_neu()

    def _suche_fokus(self) -> None:
        self.feld_suche.setFocus(Qt.ShortcutFocusReason)
        self.feld_suche.selectAll()

    def _knopf(self, name: str, zugang: str, tipp: str) -> QToolButton:
        k = QToolButton()
        k.setProperty("rolle", "symbol")
        k.setAutoRaise(True)
        k.setIcon(symbol(name, farbe_an=None, groesse=18))
        k.setIconSize(QSize(18, 18))
        k.setToolTip(tipp)
        k.setAccessibleName(zugang)
        k.setProperty("symbol_name", name)
        return k

    # Inhalt

    def inhalt_fuellen(self) -> None:
        """Inhaltsverzeichnis: je Kapitel der Titel, darunter die Abschnitte der Ebene 2. Vor jeder Gruppe von
        Kapiteln (Start, Grundlagen, Bereiche, Nachschlagen) ein Kopf, klein in Großbuchstaben und nicht wählbar
        (Block 137); Gruppen ohne Kapitel fallen weg."""
        self.baum_inhalt.clear()
        code = sprache.aktiv()
        gruppe_davor = None
        for datei in hi.KAPITEL:
            text, _aus = hi.quelle(datei, code)
            if not text:
                continue
            gruppe = hi.gruppe(datei)
            if gruppe and gruppe != gruppe_davor:
                self.baum_inhalt.addTopLevelItem(self._gruppenkopf(gruppe))
                gruppe_davor = gruppe
            kapitel = QTreeWidgetItem([hi.titel(text) or datei])
            kapitel.setData(0, ROLLE_ZIEL, ziel_text(datei))
            for (ebene, name, _a), anker in zip(hi.ueberschriften(text), hi.anker_liste(text)):
                if ebene == 2:
                    kind = QTreeWidgetItem([name])
                    kind.setData(0, ROLLE_ZIEL, ziel_text(datei, anker))
                    kapitel.addChild(kind)
            self.baum_inhalt.addTopLevelItem(kapitel)

    def _gruppenkopf(self, gruppe: str) -> QTreeWidgetItem:
        kopf = QTreeWidgetItem([tx(f"hilfe.fenster.gruppe_{gruppe}").upper()])
        kopf.setFlags(Qt.NoItemFlags)
        kopf.setData(0, ROLLE_GRUPPE, gruppe)
        schrift = QFont(self.baum_inhalt.font())
        schrift.setPixelSize(SCHRIFT["klein"] - 1)
        schrift.setLetterSpacing(QFont.AbsoluteSpacing, 0.8)
        kopf.setFont(0, schrift)
        kopf.setForeground(0, QColor(FARBEN["text_gedaempft"]))
        kopf.setTextAlignment(0, Qt.AlignLeft | Qt.AlignBottom)
        kopf.setSizeHint(0, QSize(0, 30))
        return kopf

    def suchen(self, begriff: str) -> list[hi.Treffer]:
        """Volltextsuche; leer zeigt wieder das Inhaltsverzeichnis."""
        self.liste_treffer.clear()
        if not begriff.strip():
            self.links.setCurrentWidget(self.baum_inhalt)
            return []
        treffer = hi.suchen(begriff, sprache.aktiv(), karte_text=self._karte_klartext)
        for t in treffer:
            ueber = t.kapitel if t.abschnitt == t.kapitel else f"{t.kapitel} › {t.abschnitt}"
            item = QListWidgetItem(f"{ueber}\n{t.ausschnitt}")
            item.setData(ROLLE_ZIEL, ziel_text(t.datei, t.anker))
            self.liste_treffer.addItem(item)
        if not treffer:
            item = QListWidgetItem(tx("hilfe.fenster.kein_treffer"))
            item.setFlags(Qt.NoItemFlags)
            self.liste_treffer.addItem(item)
        self.links.setCurrentWidget(self.liste_treffer)
        return treffer

    @staticmethod
    def _karte_klartext(schluessel: str) -> str:
        return karten_text(schluessel)

    def _erster_treffer(self) -> None:
        self._suchtakt.stop()
        self.suchen(self.feld_suche.text())
        item = self.liste_treffer.item(0)
        if item is not None and item.data(ROLLE_ZIEL):
            self.ziel_oeffnen(item.data(ROLLE_ZIEL))

    def _eintrag_gewaehlt(self, item, _spalte: int = 0) -> None:
        ziel = item.data(0, ROLLE_ZIEL) if isinstance(item, QTreeWidgetItem) else item.data(ROLLE_ZIEL)
        if ziel:
            self.ziel_oeffnen(ziel)

    def _kapitel_markieren(self, url: QUrl) -> None:
        datei = url.fileName()                      # source() ist während sourceChanged noch die alte Quelle
        for i in range(self.baum_inhalt.topLevelItemCount()):
            item = self.baum_inhalt.topLevelItem(i)
            if item.data(0, ROLLE_ZIEL) == datei:
                self.baum_inhalt.blockSignals(True)
                self.baum_inhalt.setCurrentItem(item)
                item.setExpanded(True)
                self.baum_inhalt.blockSignals(False)
                break

    def ziel_oeffnen(self, ziel: str) -> None:
        """`datei.md#anker`, `datei.md` oder `#anker` (im offenen Kapitel)."""
        datei, anker = hi.ziel_zerlegen(ziel, self.text.kapitel() or hi.ERSTE_SCHRITTE)
        if datei not in hi.KAPITEL:
            datei, anker = hi.ERSTE_SCHRITTE, ""
        self.text.setSource(HilfeText.kapitel_url(datei, anker))

    def zeigen(self, ziel: str | None = None) -> None:
        """Fenster zeigen (nach vorn holen) und das Ziel öffnen; ohne Ziel bleibt die Stelle, anfangs Erste
        Schritte."""
        if not self._lage_gesetzt:
            self._lage_gesetzt = True
            self._lage_herstellen()
        if self.isMinimized():
            self.showNormal()
        elif self.isHidden() and self._maximiert:
            self.showMaximized()
        self.show()                                 # erst zeigen: die Bildbreite richtet sich nach der Textfläche
        if ziel:
            self.ziel_oeffnen(ziel)
        elif not self.text.kapitel():
            self.ziel_oeffnen(hi.ERSTE_SCHRITTE)
        self.raise_()
        self.activateWindow()
        self.text.setFocus(Qt.OtherFocusReason)     # Pfeiltasten und Bild-auf/ab gleich im Text, Strg+F sucht

    # Fenster

    def an_fenster_haengen(self, fenster: QWidget | None) -> None:
        """Für die Dauer eines modalen Dialogs an ihm hängen (sonst sperrt ihn Qt), danach zurück ans Hauptfenster."""
        ziel = fenster if fenster is not None else self._heimat
        if ziel is self.parentWidget():
            return
        lage = self.geometry()
        sichtbar = self.isVisible()
        if self._gastgeber is not None and shiboken6.isValid(self._gastgeber):
            self._gastgeber.removeEventFilter(self)
        self._gastgeber = fenster
        self.setParent(ziel, self.windowFlags())
        self.setGeometry(lage)
        if fenster is not None:
            fenster.installEventFilter(self)
        if sichtbar:
            self.show()

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if objekt is self._gastgeber and ereignis.type() == QEvent.Hide:
            # sofort zurück nach Hause (der Dialog kann gleich gelöscht werden und nähme das Fenster mit), danach
            # an den modalen Dialog darunter, wenn es einen gibt (verschachtelte Dialoge)
            self.an_fenster_haengen(None)
            QTimer.singleShot(0, self._an_modalen_dialog)
        return False

    def _an_modalen_dialog(self) -> None:
        if not shiboken6.isValid(self):
            return
        modal = QApplication.activeModalWidget()
        if modal is not None and modal.isVisible() and modal is not self._heimat:
            self.an_fenster_haengen(modal)

    def lage_liste(self) -> list[int]:
        """Lage zum Merken: [x, y, Breite, Höhe, maximiert]; maximiert zählt die normale Lage."""
        g = self.normalGeometry() if self.isMaximized() else self.geometry()
        if not g.isValid():
            g = self.geometry()
        return [g.x(), g.y(), g.width(), g.height(), int(self.isMaximized())]

    def showEvent(self, ereignis) -> None:  # noqa: N802
        if not self._lage_gesetzt:
            self._lage_gesetzt = True
            self._lage_herstellen()
        super().showEvent(ereignis)

    def hideEvent(self, ereignis) -> None:  # noqa: N802
        if self.lage_merken is not None and self._lage_gesetzt:
            self.lage_merken(self.lage_liste())
        super().hideEvent(ereignis)

    def _lage_herstellen(self) -> None:
        r = lage_rechteck(self.lage)
        self._maximiert = bool(r is not None and len(self.lage) > 4 and self.lage[4])
        if r is not None:
            self.setGeometry(r)
            return
        self.resize(GROESSE_START)
        eltern = self._heimat
        bildschirm = ((eltern.screen() if eltern is not None else None) or QApplication.primaryScreen())
        frei = bildschirm.availableGeometry()
        mitte = eltern.frameGeometry().center() if eltern is not None and eltern.isVisible() else frei.center()
        x = min(max(frei.left(), mitte.x() - GROESSE_START.width() // 2), frei.right() - GROESSE_START.width())
        y = min(max(frei.top(), mitte.y() - GROESSE_START.height() // 2), frei.bottom() - GROESSE_START.height())
        self.move(max(frei.left(), x), max(frei.top(), y))

    def farben_neu(self) -> None:
        """Farbmodus (Block 120): Flächen neu, Symbole neu, Text neu laden (Farben, Bilder `_dunkel`/`_hell`)."""
        f = FARBEN
        self.setStyleSheet(
            f"QWidget#hilfefenster {{ background: {f['hintergrund']}; }}"
            f"QWidget#hilfekopf {{ background: {f['panel']}; border-bottom: 1px solid {f['rahmen']}; }}"
            f"QTreeWidget#hilfeinhalt, QListWidget#hilfetreffer {{ background: {f['panel']}; color: {f['text']};"
            f" border: none; border-right: 1px solid {f['rahmen']}; outline: none; font-size: {SCHRIFT['normal']}px;"
            f" selection-background-color: {stil.css('nav_an_grund')}; selection-color: {f['nav_an_text']}; }}"
            f"QTreeWidget#hilfeinhalt::item, QListWidget#hilfetreffer::item {{ padding: 4px 6px; border-radius: 6px; }}"
            f"QTreeWidget#hilfeinhalt::item:selected, QListWidget#hilfetreffer::item:selected {{"
            f" background: {stil.css('nav_an_grund')}; color: {f['nav_an_text']}; }}"
            f"QLabel#hilfetitel {{ color: {f['text_stark']}; font-weight: 600; background: transparent; }}"
            f"QTextBrowser#hilfetext {{ background: {f['hintergrund']}; color: {f['text']}; border: none;"
            f" padding: 12px 28px; font-size: {SCHRIFT['normal']}px; selection-background-color: {f['akzent']}; }}")
        for i in range(self.baum_inhalt.topLevelItemCount()):        # Gruppenköpfe: Farbe steht am Eintrag
            item = self.baum_inhalt.topLevelItem(i)
            if item.data(0, ROLLE_GRUPPE):
                item.setForeground(0, QColor(f["text_gedaempft"]))
        for k in (self.knopf_zurueck, self.knopf_vor):
            k.setIcon(symbol(k.property("symbol_name"), farbe_an=None, groesse=18))
        if self.text.kapitel():
            stelle = self.text.verticalScrollBar().value()
            self.text.reload()
            self.text.verticalScrollBar().setValue(stelle)      # Farbwechsel behält die Stelle


def lage_rechteck(lage) -> QRect | None:
    """Gemerkte Lage [x, y, Breite, Höhe(, maximiert)] als Rechteck. Liegt der Streifen der Titelleiste (TITEL_PX über
    der Lage) nicht zu wenigstens 100 px auf einem Bildschirm, kommt das Fenster auf den nächsten Bildschirm,
    höchstens so groß wie dieser. None bei ungültigen oder zu kleinen Werten."""
    if not (isinstance(lage, (list, tuple)) and len(lage) in (4, 5) and all(isinstance(v, int) for v in lage)):
        return None
    r = QRect(*lage[:4])
    if r.width() < GROESSE_MIN.width() or r.height() < GROESSE_MIN.height():
        return None
    titel = QRect(r.left(), r.top() - TITEL_PX, r.width(), TITEL_PX)
    for bildschirm in QApplication.screens():
        schnitt = bildschirm.availableGeometry().intersected(titel)
        if schnitt.width() >= 100 and schnitt.height() >= TITEL_PX // 2:
            return r
    bildschirm = QApplication.screenAt(r.center()) or min(
        QApplication.screens(), key=lambda s: (s.availableGeometry().center() - r.center()).manhattanLength())
    frei = bildschirm.availableGeometry()
    breite, hoehe = min(r.width(), frei.width()), min(r.height(), frei.height() - TITEL_PX)
    x = min(max(r.x(), frei.left()), frei.right() + 1 - breite)
    y = min(max(r.y(), frei.top() + TITEL_PX), frei.bottom() + 1 - hoehe)
    return QRect(x, y, breite, hoehe)
