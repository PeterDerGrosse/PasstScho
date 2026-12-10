# SPDX-License-Identifier: GPL-3.0-or-later
"""PySide6-Oberfläche (Lastenheft F27 bis F30, 3.8 manuelle Korrektur, F47 bis F55).

Aufbau nach dem Entwurf in docs/ui-entwurf: Kopfleiste (Öffnen, Rückgängig, Export), links
die Werkzeugleiste (Zeiger, Pinsel, Messen), in der Mitte das entzerrte Blatt mit Konturen
und schwebenden Leisten, rechts ein Akkordeon in drei Schritten (Maßstab, Erkennung, Kontur),
die Werkzeugliste als Karten und unten fest die Export-Leiste. Farben und
Schriften kommen aus stil.py, die Bausteine aus bausteine.py. Jede Reglerbewegung rechnet
die Erkennung neu (gedrosselt), F5 rechnet sofort. Jede Aktion landet im Verlauf.
Die Kopfleiste schaltet zwischen den Arbeitsbereichen Erfassung, Bibliotheken (gui_einsaetze.py mit den
Reitern Werkzeuge aus gui_bibliothek.py und Einsätze), Einsatz (gui_einsatz.py), Schublade (gui_schublade.py).
"""

from __future__ import annotations

import html
import json
import math
import sys
from dataclasses import asdict, replace
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
import shiboken6
from werkzeugkontur.gui_ansicht import RechtsZiehen, benutzer_bewegt_setzen
from werkzeugkontur import gui_ansicht
from PySide6.QtCore import QEvent, QLineF, QLocale, QPointF, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QFontMetricsF,
    QGuiApplication,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLineEdit,
    QDoubleSpinBox,
    QFileDialog,
    QInputDialog,
    QGraphicsOpacityEffect,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QSizePolicy,
    QSlider,
    QToolButton,
    QStackedWidget,
    QStatusBar,
    QStyle,
    QStyleOptionViewItem,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import PX_PRO_MM, __version__, programm
from .entzerrung import (STRECKE_MIN_PX, KeinQuadratGefunden, MassstabUngueltig, Referenz, massstab_plausibel,
                         strecke_px, strecke_zu_kurz, unsicherheit_prozent)
from . import gui_bezugsstrecke as gb
from .erkennung import PAPIER_GRAU, UMRISS_MAX_MM, quadrat_finden
from .geometrie import (
    Darstellung, Kontur, abmessungen, bogenmitte, kontur_abtasten, kontur_gueltig, kontur_kopie, mm_nach_px,
    punkt_einfuegen, punkt_entfernen, offset_punkte, punkt_verschieben, px_nach_mm, segment_abstand, segment_bei, vereinfachen,
)
from .korrektur import Ziel, strich_maske
from . import gui_exportdialog, gui_hilfe, gui_rad
from . import gui_ueber
from . import versionssuche as vs
from . import dateien
from . import sprache
from .anzeigetexte import saetze, satz
from .sprache import tx
from .pipeline import (
    TOLERANZ_MIN_MM,
    symmetrisch_machen,
    Einstellungen,
    Ergebnis,
    Handkontur,
    Profil,
    Werkzeugname,
    Stufe,
    Vorbereitet,
    WerkzeugEinstellungen,
    analysieren,
    exportieren,
    handkontur_fuer,
    profil_fuer,
    name_fuer,
    punkt_im_werkzeug,
    quadrat_neu_waehlen,
    quadrat_umschalten,
    empfindlichkeit_scannen,
    neu_skalieren,
    vorbereiten,
    LINIE_NICHT_GEFUNDEN,
    LINIE_SYMMETRIE,
    LINIE_ZERFALLEN,
    Linienebene,
    linie_fuer,
    linienebene_anlegen,
    linienebene_entfernen,
    werkzeug_bereich_px,
)
from .bausteine import (
    ROLLE_MASSE,
    ROLLE_NAME,
    ROLLE_RASTER,
    Abschnitt,
    Aktionsleiste,
    Bildflaeche,
    Bogengriff,
    Eckpunkt,
    Fangmarke,
    Gruppe,
    Inspektor,
    KurzLabel,
    Massschild,
    WerkzeugKarte,
    Werkzeugliste,
    ExpertenLink,
    Kippschalter,
    Ziehpunkt,
    experten_einschalter_setzen,
    experten_hinweise_aktualisieren,
    experten_melder,
    expertenmodus_aktiv,
    expertenmodus_anwenden,
    gruppen_zustand,
    hauptaktion,
    huelle,
    knopf,
    neu_polieren,
    nur_experte,
    schwebe_rahmen,
    trenner,
)
from .bibliothek import (
    OHNE_KATEGORIE,
    ORDNER_FOTOS,
    TAG_NICHT_VERWENDEN,
    Bibliothek,
    BibliotheksFehler,
    Eintrag,
    foto_pruefsumme,
    freier_name,
    ist_abgelegt,
    ist_ohne_kategorie,
    kategorie_anzeige,
    kontur_im_foto,
    name_aus_katalog,
    namensschluessel,
    tag_schluessel,
    tags_bereinigen,
)
from . import gui_kontextmenue as km
from .gui_hilfekarte import HilfeKarte
from .gui_bibliothek import BibliothekAnsicht, BibliothekDienst, katalogfelder, qbild
from .gui_auswahl import Auswahlfeld
from .gui_einsaetze import BibliothekenAnsicht, EinsaetzeAnsicht
from .gui_vorschaukarte import EinsatzBilder
from .gui_schubladen import SchubladenAnsicht
from .gui_schublade import SchubladeAnsicht
from . import einsatzmodell as em
from . import schubladen as sb
from .gui_einsatz import EinsatzAnsicht
from .ablage import SCHLUESSEL_ALT_BIBLIOTHEK, Ablage, gleicher_pfad
from .gui_optionen import OptionenDialog
from .gui_drucken import DruckDienst
from . import ablage_beobachter as abb
from . import standardbins_umwandeln as su
from . import bibliothek_export as be
from .optionen import SCHLUESSEL_FARBMODUS, Optionen, laden as optionen_laden, schreiben as optionen_schreiben
from .sicherung import ausfuehren as sicherung_ausfuehren
from . import stil
from .stil import BREITE_INSPEKTOR, DUNKEL, FARBEN, farbe, logo_pixmap, stylesheet, symbol
from .stil import anwenden as stil_anwenden
from .stil import farbe as stil_farbe
from .katalog import KatalogEintrag
from .gui_tags import TagEditor
from .katalogliste import Katalogliste, artikelnummern_mit_gespeicherten, tagliste
from .katalogliste import listenwerte as katalog_listenwerte
from .uebernahme import (
    Uebernahmeangaben, bildausschnitt, eintrag_aus_erkennung, einstellungen_aus_herkunft, kontur_abweichung_mm,
    linie_abgleichen, linie_wiederherstellen, namensvorschlag, werkzeug_zur_kontur,
)
from .protokoll import log, schritt
from .verlauf import Schritt, Verlauf
from .gui_symmetrie import SymmetrieErfassung, _SpiegelPfad
from .symmetrie import STOSS_GLATT_MM, Symmetrie, seite_aus_mm

ABWEICHUNG_WEITER_MM = 0.5   # erkannte Kontur weicht beim Weiterbearbeiten mehr ab: die gespeicherte gilt (Block 95)


def referenz_text(referenz: Referenz) -> str:
    """Eintrag der Auswahl „Bezug“ (Block 123: beim Aufruf in der aktiven Sprache)."""
    return {Referenz.A4: tx("erfassung.referenz.a4"), Referenz.QUADRAT: tx("erfassung.referenz.quadrat"),
            Referenz.EIGEN: tx("erfassung.referenz.eigen")}[referenz]


def referenz_kurz(referenz: Referenz) -> str:
    return {Referenz.A4: tx("erfassung.referenz.a4_kurz"),
            Referenz.QUADRAT: tx("erfassung.referenz.quadrat_kurz"),
            Referenz.EIGEN: tx("erfassung.referenz.eigen_kurz")}.get(referenz, "")


def __getattr__(name: str):
    """`REFERENZ_TEXTE`, `REFERENZ_KURZ` und `AUFNAHMEHINWEIS` wie früher als Namen des Moduls, in der aktiven
    Sprache (Block 123)."""
    if name == "REFERENZ_TEXTE":
        return {r: referenz_text(r) for r in Referenz}
    if name == "REFERENZ_KURZ":
        return {r: referenz_kurz(r) for r in Referenz}
    if name == "AUFNAHMEHINWEIS":
        return tx("erfassung.aufnahmehinweis")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# Arbeitsbereiche (Suite S70), Index im QStackedWidget
BEREICH_ERFASSUNG = 0
BEREICH_BIBLIOTHEK = 1          # Bereich „Bibliotheken“ mit Reitern (S74)
REITER_WERKZEUGE = 0
REITER_EINSAETZE = 1
REITER_SCHUBLADEN = 2
BEREICH_EINSATZ = 2
BEREICH_SCHUBLADE = 3          # Schubladenplaner (S50)
EXPORT_MERKSCHLUESSEL = "export_erfassung"     # Wahl im Export-Dialog der Erfassung (Block 114)


# Linienebene in der Werkzeugkarte (Block 144): Ebenenzeilen nur im Expertenmodus, im einfachen Modus ein Abzeichen
ROLLE_EBENEN = Qt.UserRole + 50      # dict: tasche (Kurzinfo), linie (Kurzinfo oder None), aktiv ("tasche"/"linie"/None)
ROLLE_LINIE_ABZEICHEN = Qt.UserRole + 51   # True: Abzeichen „Linie“ (einfacher Modus, Linie vorhanden)
EBENE_TASCHE = "tasche"
EBENE_LINIE = "linie"
EBENE_ANLEGEN = "anlegen"            # Zeile „+ Linienebene anlegen“


class ErfassungsKarte(WerkzeugKarte):
    """Werkzeugkarte der Erfassung (Block 114): abgewählte Werkzeuge gedimmt (Entwurf: Deckkraft 0,6); den Text
    „nicht im Export“ setzt die Liste in ROLLE_MASSE. Die Karte in Zeile `feld_zeile` ist um FELD höher; darin liegt
    das Namensfeld (`ErfassungsListe`).

    Block 144: Mit ROLLE_EBENEN bekommt die Karte unter Name und Maßen die Ebenenzeilen „Tasche“ und „Linie“ (oder
    „+ Linienebene anlegen“), je ZEILE hoch; das Namensfeld rückt darunter. ROLLE_LINIE_ABZEICHEN zeichnet links
    neben der Gridfinity-Größe das Abzeichen „Linie“ mit eigenem Tooltip. Alle Maße kommen aus `zeilen` und
    `abzeichen_linie`, die Zeichnen, Klick, Kontextmenü und Tooltip gemeinsam nutzen."""

    FELD = 46
    ZEILE = 28
    ZEILEN_RAND = 6

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.feld_zeile = -1

    def ebenen_hoehe(self, index) -> int:
        return 2 * self.ZEILE + self.ZEILEN_RAND if index.data(ROLLE_EBENEN) else 0

    def hoehe(self, index) -> int:
        return (self.HOEHE + self.ABSTAND + self.ebenen_hoehe(index)
                + (self.FELD if index.row() == self.feld_zeile else 0))

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        groesse = super().sizeHint(option, index)
        groesse.setHeight(self.hoehe(index))
        return groesse

    def zeilen(self, rect, index) -> list[tuple[str, QRectF]]:
        """Ebenenzeilen der Karte in `rect`: (Art, Rechteck), Art EBENE_TASCHE, EBENE_LINIE oder EBENE_ANLEGEN."""
        daten = index.data(ROLLE_EBENEN)
        if not daten:
            return []
        oben = rect.y() + self.HOEHE - self.ABSTAND - 2
        arten = (EBENE_TASCHE, EBENE_LINIE if daten.get("linie") is not None else EBENE_ANLEGEN)
        return [(art, QRectF(rect.x() + 12, oben + i * self.ZEILE, rect.width() - 24, self.ZEILE - 2))
                for i, art in enumerate(arten)]

    def zeile_bei(self, rect, index, pos) -> str | None:
        for art, r in self.zeilen(rect, index):
            if r.contains(QPointF(pos)):
                return art
        return None

    def abzeichen_linie(self, option, index) -> QRectF | None:
        """Rechteck des Abzeichens „Linie“ links neben der Gridfinity-Größe, None ohne Abzeichen."""
        if not index.data(ROLLE_LINIE_ABZEICHEN):
            return None
        karte = self._karte(QRect(option.rect.x(), option.rect.y(), option.rect.width(), self.HOEHE + self.ABSTAND))
        schrift = QFont(option.font)
        schrift.setPixelSize(12)
        schrift.setBold(True)
        fm = QFontMetricsF(schrift)
        raster = index.data(ROLLE_RASTER) or ""
        rechts = karte.right() - 14 - ((fm.horizontalAdvance(raster) + 16 + 6) if raster else 0)
        breite = fm.horizontalAdvance(tx("erfassung.ebene.abzeichen")) + 14
        return QRectF(rechts - breite, karte.top() + 10, breite, 20)        # in der Zeile des Namens

    def paint(self, p: QPainter, option, index) -> None:
        wert = index.data(Qt.CheckStateRole)
        an = wert == Qt.Checked or wert == Qt.Checked.value
        p.save()
        if not an:
            p.setOpacity(0.6)
        hoch = index.row() == self.feld_zeile or self.ebenen_hoehe(index) > 0
        if not hoch:
            super().paint(p, option, index)
        else:
            # hohe Karte selbst zeichnen, den oberen Teil (Haken, Name, Maße) zeichnet die normale Karte darüber;
            # ihr unterer Rand fällt unter den Schnitt
            p.setRenderHint(QPainter.Antialiasing)
            gewaehlt = bool(option.state & QStyle.State_Selected) or index.row() == self.feld_zeile
            fokus = bool(option.state & QStyle.State_HasFocus) and option.widget is not None \
                and option.widget.hasFocus()
            p.setPen(QPen(farbe("akzent") if gewaehlt or fokus else farbe("rahmen_karte"), 2 if fokus else 1))
            p.setBrush(farbe("karte_hover") if option.state & QStyle.State_MouseOver else farbe("karte"))
            p.drawRoundedRect(QRectF(option.rect).adjusted(0.5, 0.5, -0.5, -self.ABSTAND - 0.5), 12, 12)
            p.save()
            p.setClipRect(QRect(option.rect.x(), option.rect.y(), option.rect.width(), self.HOEHE - 12))
            super().paint(p, self._oben(option), index)
            p.restore()
            self._zeilen_zeichnen(p, option, index)
        self._abzeichen_zeichnen(p, option, index)
        p.restore()

    def _zeilen_zeichnen(self, p: QPainter, option, index) -> None:
        daten = index.data(ROLLE_EBENEN)
        if not daten:
            return
        p.setRenderHint(QPainter.Antialiasing)
        schrift = QFont(option.font)
        schrift.setPixelSize(13)
        klein = QFont(option.font)
        klein.setPixelSize(12)
        for art, r in self.zeilen(option.rect, index):
            aktiv = daten.get("aktiv") == art
            if aktiv:
                p.setPen(Qt.NoPen)
                p.setBrush(farbe("panel"))
                p.drawRoundedRect(r, 7, 7)
            if art == EBENE_ANLEGEN:
                p.setFont(schrift)
                p.setPen(farbe("link"))
                p.drawText(r.adjusted(10, 0, -8, 0), Qt.AlignLeft | Qt.AlignVCenter, tx("erfassung.ebene.anlegen"))
                continue
            # Farbmarke der Ebene: Tasche orange, Linie Lime mit dunklem Saum (wie im Bild)
            marke = QRectF(r.left() + 10, r.center().y() - 1.5, 16, 3)
            if art == EBENE_LINIE:
                p.setPen(QPen(FARBE_LINIE_SAUM, 1))
                p.setBrush(FARBE_LINIE)
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(FARBE_KONTUR)
            p.drawRoundedRect(marke, 1.5, 1.5)
            p.setFont(schrift)
            p.setPen(farbe("akzent") if aktiv else farbe("text"))
            name = tx("erfassung.ebene.tasche" if art == EBENE_TASCHE else "erfassung.ebene.linie")
            links = marke.right() + 8
            namensbreite = QFontMetricsF(schrift).horizontalAdvance(name)
            p.drawText(QRectF(links, r.top(), namensbreite + 2, r.height()), Qt.AlignLeft | Qt.AlignVCenter, name)
            info = daten.get(art) or ""
            if info:
                p.setFont(klein)
                p.setPen(farbe("text_gedaempft"))
                rest = QRectF(links + namensbreite + 12, r.top(), r.right() - 8 - (links + namensbreite + 12),
                              r.height())
                p.drawText(rest, Qt.AlignRight | Qt.AlignVCenter,
                           QFontMetricsF(klein).elidedText(info, Qt.ElideRight, max(0.0, rest.width())))

    def _abzeichen_zeichnen(self, p: QPainter, option, index) -> None:
        r = self.abzeichen_linie(option, index)
        if r is None:
            return
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(farbe("karte"))                  # deckt einen langen Namen ab
        p.drawRect(r.adjusted(-6, 0, 0, 0))
        p.setBrush(farbe("panel"))
        p.drawRoundedRect(r, 6, 6)
        schrift = QFont(option.font)
        schrift.setPixelSize(12)
        schrift.setBold(True)
        p.setFont(schrift)
        p.setPen(farbe("linie"))
        p.drawText(r, Qt.AlignCenter, tx("erfassung.ebene.abzeichen"))

    def _oben(self, option) -> QStyleOptionViewItem:
        """Option mit dem oberen Teil der hohen Karte (so hoch wie eine normale Karte): Haken, Name und Maße liegen
        dort, gezeichnet wie geklickt."""
        oben = QStyleOptionViewItem(option)
        oben.rect = QRect(option.rect.x(), option.rect.y(), option.rect.width(), self.HOEHE + self.ABSTAND)
        return oben

    def helpEvent(self, event, view, option, index) -> bool:  # noqa: N802
        """Tooltip des Abzeichens „Linie“ und der Zeile „+ Linienebene anlegen“ (über ihr kommt sonst die Hilfe-Karte,
        Block 146); sonst der der Karte."""
        r = self.abzeichen_linie(option, index)
        if r is not None and r.contains(QPointF(event.pos())):
            QToolTip.showText(event.globalPos(), tx("erfassung.ebene.abzeichen_tipp"), view)
            return True
        if self.zeile_bei(option.rect, index, event.pos()) == EBENE_ANLEGEN:
            QToolTip.showText(event.globalPos(), tx("erfassung.ebene.anlegen_tipp"), view)
            return True
        return super().helpEvent(event, view, option, index)

    def editorEvent(self, event, model, option, index) -> bool:  # noqa: N802
        """Klick auf eine Ebenenzeile meldet die Liste (nach dem Ereignis, die Liste wird dabei neu gefüllt); Klick
        auf den Haken: in der hohen Karte mit demselben Rechteck wie beim Zeichnen prüfen (Review F1)."""
        if event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseButtonDblClick) \
                and event.button() == Qt.LeftButton:
            art = self.zeile_bei(option.rect, index, event.position())
            if art is not None:
                liste = self.parent()
                if event.type() == QEvent.MouseButtonRelease and isinstance(liste, ErfassungsListe):
                    zeile = index.row()
                    QTimer.singleShot(0, lambda: liste.ebene_geklickt.emit(zeile, art))
                return True
        if index.row() == self.feld_zeile or self.ebenen_hoehe(index) > 0:
            option = self._oben(option)
        return super().editorEvent(event, model, option, index)


class ErfassungsListe(Werkzeugliste):
    """Werkzeugkarten der Erfassung mit dem Namensfeld in der gewählten Karte (Entwurf). Das Feld ist ein Kind des
    Viewports und liegt im unteren Teil der hohen Karte; ohne Auswahl ist es ausgeblendet. `ebene_geklickt` meldet
    einen Klick auf eine Ebenenzeile (Zeile, Art; Block 144)."""

    ebene_geklickt = Signal(int, str)

    def __init__(self) -> None:
        self.feld: QLineEdit | None = None
        super().__init__()
        self.karte = ErfassungsKarte(self)
        self.setItemDelegate(self.karte)

    def feld_setzen(self, feld: QLineEdit) -> None:
        self.feld = feld
        feld.setParent(self.viewport())
        feld.hide()

    def hoehe_anpassen(self) -> None:
        karte = getattr(self, "karte", None)
        if karte is None or self.count() == 0:
            super().hoehe_anpassen()
            return
        self.setFixedHeight(sum(karte.hoehe(self.model().index(i, 0)) for i in range(self.count())))

    def ebene_bei(self, pos) -> tuple[int, str | None] | None:
        """(Zeile, Art der Ebenenzeile oder None) unter `pos` im Viewport, None neben den Karten."""
        item = self.itemAt(pos)
        if item is None:
            return None
        zeile = self.row(item)
        return zeile, self.karte.zeile_bei(self.visualItemRect(item), self.model().index(zeile, 0), pos)

    def anlegen_rechteck(self, punkt: QPoint) -> QRect | None:
        """Globales Rechteck der Zeile „+ Linienebene anlegen“ unter dem globalen `punkt`, nur ihr sichtbarer Teil;
        None, wenn dort keine liegt (Hilfe-Karte, Block 146)."""
        vp = self.viewport()
        pos = vp.mapFromGlobal(punkt)
        item = self.itemAt(pos)
        if item is None:
            return None
        zeile = self.row(item)
        index = self.model().index(zeile, 0)
        for art, r in self.karte.zeilen(self.visualItemRect(item), index):
            if art != EBENE_ANLEGEN or not r.contains(QPointF(pos)):
                continue
            sichtbar = r.toAlignedRect().intersected(vp.visibleRegion().boundingRect())
            if sichtbar.isEmpty():
                return None
            return QRect(vp.mapToGlobal(sichtbar.topLeft()), sichtbar.size())
        return None

    def feld_zeile_setzen(self, zeile: int) -> None:
        """Namensfeld in die Karte `zeile` legen (-1: ausblenden)."""
        self.karte.feld_zeile = zeile if 0 <= zeile < self.count() else -1
        self.doItemsLayout()
        self.hoehe_anpassen()
        self._feld_platzieren()

    def _feld_platzieren(self) -> None:
        if self.feld is None:
            return
        zeile = self.karte.feld_zeile
        if zeile < 0:
            self.feld.hide()
            return
        r = self.visualItemRect(self.item(zeile))
        unten = self.karte.ebenen_hoehe(self.model().index(zeile, 0))
        self.feld.setGeometry(r.x() + 14, r.y() + WerkzeugKarte.HOEHE - 6 + unten, r.width() - 28, 36)
        self.feld.show()
        self.feld.raise_()

    def resizeEvent(self, ereignis) -> None:  # noqa: N802
        super().resizeEvent(ereignis)
        if getattr(self, "karte", None) is not None:
            self.doItemsLayout()
            self._feld_platzieren()


BILD_ENDUNGEN = (".jpg", ".jpeg", ".png")      # wie im Öffnen-Dialog


def bilddatei_aus(mime) -> Path | None:
    """Erste lokale Bilddatei (jpg, jpeg, png) aus gezogenen Daten, sonst None."""
    if mime is None or not mime.hasUrls():
        return None
    for url in mime.urls():
        if url.isLocalFile():
            pfad = Path(url.toLocalFile())
            if pfad.suffix.lower() in BILD_ENDUNGEN:
                return pfad
    return None


class Startflaeche(QWidget):
    """Startzustand der Erfassung ohne Bild (Block 114, UI6): liegt über der Bildfläche und füllt sie, in der Mitte die
    Öffnen-Fläche (`rahmen`, QFrame#ablageflaeche, Eigenschaft `aktiv` beim Ziehen) mit Titel, Aufnahmetipp, „Bild
    öffnen“ und „oder ein Bild hierher ziehen“. Abgelegt werden kann auf der ganzen Fläche; `bild_abgelegt(Path)`
    meldet die Datei."""

    bild_abgelegt = Signal(object)
    hilfe_angefordert = Signal(str)       # Link „Erste Schritte“ (Block 133): Ziel in der Hilfe

    def __init__(self, eltern: QWidget) -> None:
        super().__init__(eltern)
        self.setObjectName("startflaeche")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAcceptDrops(True)
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(32, 32, 32, 32)
        aussen.addStretch(1)
        self.rahmen = QFrame()
        self.rahmen.setObjectName("ablageflaeche")
        self.rahmen.setProperty("aktiv", "false")
        self.rahmen.setMaximumWidth(560)
        self.rahmen.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        spalte = QVBoxLayout(self.rahmen)
        spalte.setContentsMargins(40, 48, 40, 48)
        spalte.setSpacing(16)
        kachel = QLabel()
        kachel.setObjectName("ablagesymbol")
        kachel.setFixedSize(64, 64)
        kachel.setAlignment(Qt.AlignCenter)
        self.kachel = kachel
        self.farben_neu()
        spalte.addWidget(kachel, 0, Qt.AlignHCenter)
        titel = QLabel(tx("erfassung.start.titel"))
        titel.setStyleSheet("font-size: 22px; font-weight: 600;")      # Größe wie im Entwurf (h1)
        titel.setAlignment(Qt.AlignCenter)
        spalte.addWidget(titel)
        text = QLabel(tx("erfassung.start.text"))
        text.setProperty("rolle", "hell")
        text.setWordWrap(True)
        text.setAlignment(Qt.AlignCenter)
        text.setStyleSheet("font-size: 15px;")
        spalte.addWidget(text)
        self.knopf_oeffnen = hauptaktion(tx("erfassung.aktion.oeffnen"), "ordner")
        self.knopf_oeffnen.setToolTip(tx("erfassung.aktion.oeffnen_tipp"))
        spalte.addWidget(self.knopf_oeffnen, 0, Qt.AlignHCenter)
        hinweis = QLabel(tx("erfassung.start.ziehen"))
        hinweis.setProperty("rolle", "gedaempft")
        hinweis.setAlignment(Qt.AlignCenter)
        spalte.addWidget(hinweis)
        # Link in die Bedienhilfe (Block 133, S103): leerer Zustand ohne Foto
        self.label_hilfe = QLabel()
        self.label_hilfe.setAlignment(Qt.AlignCenter)
        self.label_hilfe.setTextFormat(Qt.RichText)
        self.label_hilfe.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
        self.label_hilfe.setFocusPolicy(Qt.TabFocus)                 # per Tab erreichbar, Eingabe öffnet
        self.label_hilfe.linkActivated.connect(self.hilfe_angefordert)
        spalte.addWidget(self.label_hilfe)
        self.farben_neu()
        zeile = QHBoxLayout()
        zeile.addStretch(1)
        zeile.addWidget(self.rahmen, 100)
        zeile.addStretch(1)
        aussen.addLayout(zeile)
        aussen.addStretch(1)
        eltern.installEventFilter(self)
        self.setGeometry(eltern.rect())

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if objekt is self.parentWidget() and ereignis.type() == QEvent.Resize:
            self.setGeometry(objekt.rect())
            self.raise_()
        return super().eventFilter(objekt, ereignis)

    def farben_neu(self) -> None:
        """Bildsymbol in der Akzentfarbe des Farbmodus (Block 120); die Flächen kommen aus dem Stylesheet."""
        self.kachel.setPixmap(symbol("bild", farbe_name="akzent", farbe_an=None, groesse=30, staerke=1.8)
                              .pixmap(30, 30))
        if hasattr(self, "label_hilfe"):
            self.label_hilfe.setText(gui_hilfe.link_html(tx("hilfe.leer.erste_schritte"), gui_hilfe.ERSTE_SCHRITTE))

    def _aktiv(self, an: bool) -> None:
        wert = "true" if an else "false"
        if self.rahmen.property("aktiv") != wert:
            self.rahmen.setProperty("aktiv", wert)
            neu_polieren(self.rahmen)

    def dragEnterEvent(self, ereignis) -> None:  # noqa: N802
        if bilddatei_aus(ereignis.mimeData()) is not None:
            ereignis.acceptProposedAction()
            self._aktiv(True)
        else:
            ereignis.ignore()

    def dragMoveEvent(self, ereignis) -> None:  # noqa: N802
        if bilddatei_aus(ereignis.mimeData()) is not None:
            ereignis.acceptProposedAction()
        else:
            ereignis.ignore()

    def dragLeaveEvent(self, ereignis) -> None:  # noqa: N802
        self._aktiv(False)
        super().dragLeaveEvent(ereignis)

    def dropEvent(self, ereignis) -> None:  # noqa: N802
        self._aktiv(False)
        pfad = bilddatei_aus(ereignis.mimeData())
        if pfad is None:
            ereignis.ignore()
            return
        ereignis.acceptProposedAction()
        self.bild_abgelegt.emit(pfad)


def zahl(wert: float, stellen: int = 1) -> str:
    """Zahl für Beschriftungen, mit dem Dezimalzeichen der Sprache (Block 123)."""
    return sprache.zahl(wert, stellen)


def _konturen_gleich(a: Kontur, b: Kontur, toleranz: float = 1e-9) -> bool:
    """Gleiche Segmente bis auf Rundungsrauschen (Feinschliff: ein Zug ohne Änderung ist kein Schritt)."""
    if len(a.segmente) != len(b.segmente):
        return False
    return all(math.dist(s.start, t.start) <= toleranz and math.dist(s.ende, t.ende) <= toleranz
               and abs(s.bulge - t.bulge) <= toleranz for s, t in zip(a.segmente, b.segmente))


def _ecken_bleiben(alt: Kontur, neu: Kontur, toleranz: float = STOSS_GLATT_MM + 1e-6) -> bool:
    """Liegt jeder Eckpunkt von `alt` noch auf `neu`? (Biegen ändert keine Eckpunkte; ein Achspunkt darf beim Spiegeln
    in einem glatten Stoß aufgehen, er liegt dann auf dem vereinten Bogen. Das Spiegeln vereint schon bei einer
    Abweichung bis STOSS_GLATT_MM, deshalb dieselbe Toleranz.) Eckpunkte, die unverändert auch in `neu` vorkommen,
    werden vorab vektorisiert aussortiert; nur die übrigen gehen über `segment_abstand` (sonst quadratisch langsam)."""
    p_alt, p_neu = np.asarray(alt.punkte, dtype=float), np.asarray(neu.punkte, dtype=float)
    if len(p_alt) == 0:
        return True
    if len(p_neu):
        naechster = np.sqrt(((p_alt[:, None, :] - p_neu[None, :, :]) ** 2).sum(axis=2)).min(axis=1)
        p_alt = p_alt[naechster > 1e-9]
    return all(min(segment_abstand(s, tuple(p)) for s in neu.segmente) <= toleranz for p in p_alt)


# Zeichenfarben über dem Foto, aus den Tokens des dunklen Satzes: Sie liegen auf dem Foto, nicht auf der Oberfläche,
# und bleiben deshalb in beiden Farbmodi gleich (Block 120)
FARBE_KONTUR = QColor(DUNKEL["kontur"])
FARBE_INAKTIV = QColor(DUNKEL["text_gedaempft"])
FARBE_INNEN = QColor(DUNKEL["innenkontur"])     # Innenkonturen: helleres Orange
FARBE_QUADRAT = QColor(DUNKEL["akzent"])
FARBE_AUSWAHL = QColor(DUNKEL["akzent"])
FARBE_SCHILD_TEXT = QColor(DUNKEL["auf_akzent"])
FARBE_WARNUNG = DUNKEL["warnung"]
FARBE_FLAECHE_DECKKRAFT = 51                    # erkannte Fläche: 80 % Transparenz
# Linienebene (Block 144): Lime mit dünnem dunklem Saum, lesbar auf Papier und auf dem Orange der Tasche; die nicht
# gewählte Ebene eines Werkzeugs erscheint mit EBENE_BLASS Deckkraft
FARBE_LINIE = QColor(DUNKEL["linie"])
FARBE_LINIE_SAUM = QColor("#1b2600")
EBENE_BLASS = 0.45
LINK_VERWAIST = "linien_verwaist"           # Link im Hinweis der Seitenleiste: verwaiste Linienebenen entfernen
FARBE_RADIERER = QColor(DUNKEL["radierer"])
# Overlay der Korrekturen, BGRA
FARBE_KORREKTUR_WERKZEUG = (60, 200, 60, 90)
FARBE_KORREKTUR_PAPIER = (60, 60, 230, 90)
FARBE_MESSUNG = QColor(DUNKEL["erfolg"])
MESS_FANGWEITE_PX = 15                          # Rechtsklick so nah an einer Strecke entfernt sie
# Obergrenzen der Regler; ältere Einstellungen werden beim Laden darauf begrenzt.
TOLERANZ_MAX_MM = 2.0
PINSEL_MIN_MM = 0.2
PINSEL_MAX_MM = 4.0
OFFSET_MAX_MM = 2.0
# Helligkeits-Pipette: Ausreißer abschneiden (Perzentile) und etwas Rand zugeben (Anteil der Papierhelligkeit).
PIPETTE_PERZENTILE = (2, 98)
PIPETTE_RAND = 0.02
PIPETTE_RADIUS_MIN_MM = 1.0


class Modus(Enum):
    ZEIGER = "zeiger"
    PINSEL = "pinsel"
    MESSEN = "messen"
    HELLIGKEIT = "helligkeit"       # Pipette für den Helligkeitsbereich (Knopf in der Erkennung)
    FEINSCHLIFF = "feinschliff"     # Eckpunkte der fertigen Kontur von Hand ziehen (F59)
    BEZUGSSTRECKE = "bezugsstrecke"  # Messwerkzeug im Modus „Bezugsstrecke“ für den eigenen Maßstab (F60)
    SYMMETRIE = "symmetrie"         # Achse setzen, eine Hälfte gespiegelt (Block 142)


def _einstellungsdatei() -> Path:
    """Fester Ort `%LOCALAPPDATA%/PasstScho/einstellungen.json` für start.bat und exe (Block 119)."""
    datei = programm.einstellungsdatei()
    datei.parent.mkdir(parents=True, exist_ok=True)
    return datei


def einstellungen_laden(datei: Path | None = None) -> tuple[Einstellungen, dict]:
    """Zuletzt verwendete Einstellungen (F30). Liefert Einstellungen und restliche Werte (z. B. Ordner)."""
    datei = datei or _einstellungsdatei()
    einst = Einstellungen()
    extra: dict = {}
    try:
        daten = json.loads(datei.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return einst, extra
    # Älterer Stand: Schalter "Entzerrung über das Blatt" statt der Referenzauswahl.
    if "referenz" not in daten and "entzerrung_ueber_blatt" in daten:
        daten["referenz"] = Referenz.A4.value if daten["entzerrung_ueber_blatt"] else Referenz.QUADRAT.value
    daten.pop("entzerrung_ueber_blatt", None)
    # Älterer Stand: eine Helligkeitsgrenze statt des Bereichs (F52).
    if "helligkeit_bis" not in daten and "helligkeitsgrenze" in daten:
        grenze = daten.pop("helligkeitsgrenze")
        if isinstance(grenze, (int, float)) and grenze > 0:
            daten["helligkeit_an"], daten["helligkeit_von"], daten["helligkeit_bis"] = True, 0.0, float(grenze)
    daten.pop("ki_maske", None)             # KI-Maske gibt es nicht mehr (27.11.2026)
    daten.pop("pipette_toleranz", None)     # Farbpipette gibt es nicht mehr
    daten.pop("raster_mm", None)            # Millimeterpapier gibt es nicht mehr (Block 20)
    # Älterer Stand ohne "Umriss vereinfachen" (Block 27): Die alte Standardtoleranz 0,2 mm wird zur neuen 0,5 mm.
    if "umriss_schliessen_mm" not in daten and daten.get("toleranz_mm") == 0.2:
        daten["toleranz_mm"] = einst.toleranz_mm
    # Älterer Stand: "SVG zusätzlich" neben der immer geschriebenen DXF, dazu Rohkontur und Blattrahmen.
    if "svg_zusaetzlich" in daten and "svg_exportieren" not in daten:
        daten["svg_exportieren"] = daten["svg_zusaetzlich"]
    for alt in ("svg_zusaetzlich", "rohkontur_exportieren", "blattrahmen_exportieren"):
        daten.pop(alt, None)
    for name in asdict(einst):
        if name in daten:
            wert = daten[name]
            try:
                if name == "darstellung":
                    # "boegen" (Linien und Bögen bis Block 24) heißt jetzt Geometrie
                    wert = Darstellung.GEOMETRIE if wert == "boegen" else Darstellung(wert)
                elif name == "referenz":
                    wert = Referenz(wert)
            except ValueError:
                continue
            setattr(einst, name, wert)
    einst.toleranz_mm = min(max(einst.toleranz_mm, TOLERANZ_MIN_MM), TOLERANZ_MAX_MM)
    einst.offset_mm = min(einst.offset_mm, OFFSET_MAX_MM)
    einst.umriss_schliessen_mm = min(max(einst.umriss_schliessen_mm, 0.0), UMRISS_MAX_MM)
    einst.pinsel_mm = min(max(einst.pinsel_mm, PINSEL_MIN_MM), PINSEL_MAX_MM)
    extra = {k: v for k, v in daten.items() if k not in asdict(einst)}
    for alt in ("gridfinity_an", "gridfinity_n", "gridfinity_m"):   # Gridfinity-Feld der Erfassung entfällt (F54)
        extra.pop(alt, None)
    return einst, extra


def einstellungen_speichern(einst: Einstellungen, extra: dict, datei: Path | None = None) -> None:
    datei = datei or _einstellungsdatei()
    daten = asdict(einst)
    daten["darstellung"] = einst.darstellung.value
    daten["referenz"] = einst.referenz.value
    daten.update(extra)
    try:
        dateien.schreiben(datei, json.dumps(daten, indent=2, ensure_ascii=False))
    except OSError:
        pass


def _bgr_zu_pixmap(bild: np.ndarray) -> QPixmap:
    rgb = np.ascontiguousarray(cv2.cvtColor(bild, cv2.COLOR_BGR2RGB))
    h, w, _ = rgb.shape
    qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


def _korrektur_zu_pixmap(werkzeug: np.ndarray, papier: np.ndarray) -> QPixmap:
    h, w = werkzeug.shape
    bgra = np.zeros((h, w, 4), dtype=np.uint8)
    bgra[werkzeug > 0] = FARBE_KORREKTUR_WERKZEUG
    bgra[papier > 0] = FARBE_KORREKTUR_PAPIER
    bgra = np.ascontiguousarray(bgra)
    qimg = QImage(bgra.data, w, h, 4 * w, QImage.Format_ARGB32)
    return QPixmap.fromImage(qimg.copy())


class Regler(QWidget):
    """Schieberegler mit Beschriftung links und Zahlenwert rechts darüber (F47).

    Rechnet intern in ganzen Schritten; value() und setValue() arbeiten mit dem echten
    Wert (z. B. mm oder %), damit der Regler die Spinboxen ersetzen kann.
    """

    valueChanged = Signal(float)

    def __init__(self, name: str, minimum: float, maximum: float, schritt: float, dezimalen: int,
                 einheit: str = "", null_text: str | None = None, hinweis: str = "", kompakt: bool = False,
                 max_text: str | None = None) -> None:
        super().__init__()
        self._schritt = schritt
        self._dezimalen = dezimalen
        self._einheit = einheit
        self._null_text = null_text
        self._max_text = max_text
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        zeile = QHBoxLayout()
        zeile.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(6)
        self.label_name = QLabel(name)
        self.label_name.setProperty("rolle", "hell")
        self.label_wert = QLabel()
        self.label_wert.setProperty("rolle", "wert")
        self.label_wert.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        zeile.addWidget(self.label_name)
        zeile.addStretch(1)
        zeile.addWidget(self.label_wert)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(int(round(minimum / schritt)), int(round(maximum / schritt)))
        self.slider.setPageStep(max(1, (self.slider.maximum() - self.slider.minimum()) // 20))
        self.slider.setAccessibleName(name)
        if kompakt:
            # Name, Schieber und Wert in einer Zeile (Pinselgröße über dem Bild)
            zeile.takeAt(1)
            self.slider.setFixedWidth(120)
            self.label_wert.setMinimumWidth(56)
            zeile.insertWidget(1, self.slider)
            zeile.setSpacing(12)
            spalte.addLayout(zeile)
        else:
            spalte.addLayout(zeile)
            spalte.addWidget(self.slider)
        if hinweis:
            self.setToolTip(hinweis)
        self.slider.valueChanged.connect(self._geaendert)
        self._anzeigen()

    def value(self) -> float:
        return round(self.slider.value() * self._schritt, self._dezimalen)

    def setValue(self, wert: float) -> None:  # noqa: N802 (wie QDoubleSpinBox)
        self.slider.setValue(int(round(wert / self._schritt)))

    def _geaendert(self, _roh: int) -> None:
        self._anzeigen()
        self.valueChanged.emit(self.value())

    def _anzeigen(self) -> None:
        if self._null_text is not None and self.slider.value() == self.slider.minimum():
            text = self._null_text
        elif self._max_text is not None and self.slider.value() == self.slider.maximum():
            text = self._max_text
        else:
            text = QLocale().toString(float(self.value()), "f", self._dezimalen) + self._einheit
        self.label_wert.setText(text)


class Helligkeitsbereich(QWidget):
    """Leiste für den Helligkeitsbereich (F52) in Prozent der Papierhelligkeit.

    Zwei Fahnen markieren „von“ und „bis“; dazwischen ist der Bereich eingefärbt. Eine
    Fahne ziehen setzt ihre Grenze, im Band ziehen verschiebt den ganzen Bereich mit
    gleicher Breite, ein Klick daneben holt die nähere Fahne dorthin.
    """

    FANGWEITE_PX = 10
    MAX_ANTEIL = 255 / PAPIER_GRAU          # rechter Rand als Anteil der Papierhelligkeit
    VON, BIS, BAND = 0, 1, 2

    bereichGeaendert = Signal(float, float)     # von, bis als Anteil der Papierhelligkeit

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(62)
        self.setMouseTracking(True)
        self.bereich: tuple[float, float] = (0.0, 0.6)
        self.bereich_aktiv = False
        self._zieht: int | None = None
        self._start: tuple[float, tuple[float, float]] = (0.0, self.bereich)   # Anteil am Klick, Bereich davor

    def bereich_setzen(self, von: float, bis: float, aktiv: bool) -> None:
        """Fahnen setzen, ohne ein Signal auszulösen (Werte aus den Einstellungen)."""
        von, bis = sorted((self._begrenzt(von), self._begrenzt(bis)))
        self.bereich = (von, bis)
        self.bereich_aktiv = aktiv
        self.update()

    # Geometrie

    def _begrenzt(self, anteil: float) -> float:
        return max(0.0, min(self.MAX_ANTEIL, anteil))

    def _leiste(self) -> QRectF:
        rand = 16
        return QRectF(rand, 18, self.width() - 2 * rand, 22)

    def _x(self, anteil: float) -> float:
        leiste = self._leiste()
        return leiste.left() + leiste.width() * self._begrenzt(anteil) / self.MAX_ANTEIL

    def _anteil(self, x: float) -> float:
        leiste = self._leiste()
        return self._begrenzt((x - leiste.left()) / max(1.0, leiste.width()) * self.MAX_ANTEIL)

    def _treffer(self, x: float) -> int | None:
        """Was unter dem Zeiger liegt: eine Fahne, das Band oder nichts."""
        x0, x1 = self._x(self.bereich[0]), self._x(self.bereich[1])
        abstaende = [abs(x - x0), abs(x - x1)]
        if min(abstaende) <= self.FANGWEITE_PX:
            if abs(x0 - x1) < 1:            # beide Fahnen übereinander: die Seite entscheidet
                return self.VON if x < x0 else self.BIS
            return self.VON if abstaende[0] <= abstaende[1] else self.BIS
        if x0 < x < x1:
            return self.BAND
        return None

    # Maus

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.LeftButton:
            return
        x = event.position().x()
        treffer = self._treffer(x)
        if treffer is None:
            # Klick daneben: die nähere Fahne springt dorthin
            x0, x1 = self._x(self.bereich[0]), self._x(self.bereich[1])
            treffer = self.VON if abs(x - x0) <= abs(x - x1) else self.BIS
            self._zieht = treffer
            self._fahne_setzen(self._anteil(x))
        self._zieht = treffer
        self._start = (self._anteil(x), self.bereich)
        self.setCursor(Qt.ClosedHandCursor if treffer == self.BAND else Qt.SizeHorCursor)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        x = event.position().x()
        if self._zieht is None:
            treffer = self._treffer(x)
            self.setCursor(Qt.OpenHandCursor if treffer == self.BAND
                           else Qt.SizeHorCursor if treffer is not None else Qt.ArrowCursor)
            return
        if self._zieht == self.BAND:
            anteil0, (von0, bis0) = self._start
            breite = bis0 - von0
            von = max(0.0, min(self.MAX_ANTEIL - breite, von0 + self._anteil(x) - anteil0))
            self._uebernehmen(von, von + breite)
        else:
            self._fahne_setzen(self._anteil(x))

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802
        self._zieht = None
        self.setCursor(Qt.ArrowCursor)

    def _fahne_setzen(self, anteil: float) -> None:
        von, bis = self.bereich
        if self._zieht == self.VON:
            von = min(anteil, bis)
        else:
            bis = max(anteil, von)
        self._uebernehmen(von, bis)

    def _uebernehmen(self, von: float, bis: float) -> None:
        if (von, bis) != self.bereich:
            self.bereich = (von, bis)
            self.update()
            self.bereichGeaendert.emit(von, bis)

    # Zeichnen

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        leiste = self._leiste()
        verlauf = QLinearGradient(leiste.topLeft(), leiste.topRight())
        verlauf.setColorAt(0.0, farbe("verlauf_dunkel"))
        verlauf.setColorAt(1.0, farbe("verlauf_hell"))
        p.setPen(QPen(farbe("rahmen_feld"), 1))
        p.setBrush(QBrush(verlauf))
        p.drawRoundedRect(leiste, 6, 6)

        aktiv = self.bereich_aktiv and self.isEnabled()
        akzent = farbe("akzent") if aktiv else farbe("text_gedaempft")
        x0, x1 = self._x(self.bereich[0]), self._x(self.bereich[1])
        p.setPen(QPen(akzent, 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(x0, leiste.top() - 3, max(1.0, x1 - x0), leiste.height() + 6), 4, 4)

        p.setPen(farbe("text_gedaempft"))
        schrift = p.font()
        schrift.setPixelSize(12)
        p.setFont(schrift)
        for prozent in (0, 50, 100):
            x = self._x(prozent / 100)
            p.drawText(QRectF(x - 24, leiste.bottom() + 6, 48, 16), Qt.AlignHCenter | Qt.AlignTop, f"{prozent} %")

        # Fahnen als Griffe: Stange bis über die Leiste, Fähnchen oben nach außen ("von" links, "bis" rechts)
        for x, richtung in ((x0, -1), (x1, 1)):
            p.setPen(QPen(akzent, 2))
            p.drawLine(QPointF(x, 3), QPointF(x, leiste.bottom() + 3))
            fahne = QPolygonF([QPointF(x, 3), QPointF(x + richtung * 12, 7.5), QPointF(x, 12)])
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(akzent))
            p.drawPolygon(fahne)


def messung_mm(p0: tuple[float, float], p1: tuple[float, float]) -> tuple[float, float, float]:
    """Länge, Δx und Δy einer Strecke im entzerrten Bild in mm."""
    dx, dy = (p1[0] - p0[0]) / PX_PRO_MM, (p1[1] - p0[1]) / PX_PRO_MM
    return float(np.hypot(dx, dy)), abs(dx), abs(dy)


def _abstand_zur_strecke(punkt: tuple[float, float], p0: tuple[float, float], p1: tuple[float, float]) -> float:
    a, b, q = np.asarray(p0, float), np.asarray(p1, float), np.asarray(punkt, float)
    richtung = b - a
    laenge2 = float(richtung @ richtung)
    t = 0.0 if laenge2 == 0 else max(0.0, min(1.0, float((q - a) @ richtung) / laenge2))
    return float(np.linalg.norm(q - (a + t * richtung)))


def mess_items(p0: tuple[float, float], p1: tuple[float, float]) -> list:
    """Linie mit Querstrichen an den Enden und Beschriftung (Länge, darunter Δx und Δy)."""
    laenge, dx, dy = messung_mm(p0, p1)
    pfad = QPainterPath()
    pfad.moveTo(*p0)
    pfad.lineTo(*p1)
    richtung = np.subtract(p1, p0).astype(float)
    norm = float(np.hypot(*richtung))
    if norm > 0:
        quer = np.array([-richtung[1], richtung[0]]) / norm * 15
        for x, y in (p0, p1):
            pfad.moveTo(x - quer[0], y - quer[1])
            pfad.lineTo(x + quer[0], y + quer[1])
    linie = QGraphicsPathItem(pfad)
    stift = QPen(FARBE_MESSUNG, 2)
    stift.setCosmetic(True)
    linie.setPen(stift)
    linie.setZValue(3)
    text = QGraphicsSimpleTextItem(tx("erfassung.bild.messung", laenge=zahl(laenge), dx=zahl(dx), dy=zahl(dy)))
    text.setBrush(QBrush(FARBE_MESSUNG))
    umriss = QPen(QColor(0, 0, 0, 160), 1)
    umriss.setCosmetic(True)
    text.setPen(umriss)
    schrift = text.font()
    schrift.setPixelSize(45)
    text.setFont(schrift)
    text.setPos((p0[0] + p1[0]) / 2 + 20, (p0[1] + p1[1]) / 2 + 10)
    text.setZValue(3)
    return [linie, text]


def dokumente_ordner() -> Path:
    """Ordner „Dokumente“ des Nutzers; darunter liegt der Standard-Hauptordner Werkzeugkontur (S66)."""
    return Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation))


# Antworten der Rückfrage, wenn es den Namen beim Übernehmen schon gibt
UEBERSCHREIBEN = "überschreiben"
ALS_NEU = "neu"
UEBERSPRINGEN = "überspringen"


class UebernahmeDialog(QDialog):
    """Alle Felder eines Bibliothekseintrags je Werkzeug, bevor es in die Bibliothek geht (S2, S17, S18).

    Links die Werkzeuge mit Bild und Maßen (bei nur einem ausgeblendet), rechts das Formular des gewählten.
    Jede Eingabe geht sofort in dessen Angaben; „Auf alle“ kopiert Kategorie, Höhe oder Hersteller auf alle
    Werkzeuge der Liste. Kategorie, Hersteller, Artikelnummer, Bezeichnung und Tags sind wie im Detailfeld der
    Bibliothek nur Listenwerte (Block 87, S83): gespeicherte, die der Werkzeuge und die der Herstellerlisten
    (`katalogliste.listenwerte`); Größe und Name bleiben frei. Ein eingetippter unbekannter Wert fragt „Neuen …
    anlegen?“; bei Ja legt `anlegen(liste, wert, hersteller)` ihn an (im Programm die Bibliotheksansicht, ein
    Schritt im Verlauf mit Meldung) und er gilt sofort. Ohne `bib` und `anlegen` (Tests) bleiben die neuen Werte
    nur im Dialog. Die Wahl einer bekannten Artikelnummer füllt Bezeichnung und Größe.

    Entscheidung Block 87: Angelegte Werte stehen sofort in `listen.json`. Bricht man die Übernahme danach ab,
    bleiben sie in der Liste (zu löschen im Listen-Dialog oder mit Strg+Z in der Bibliothek)."""

    def __init__(self, parent, werkzeuge: list[tuple[str, str, np.ndarray | None]], kategorien: list[str],
                 katalog: Katalogliste | None = None, tags: list[str] | None = None, bib: Bibliothek | None = None,
                 anlegen: Callable[[str, str, str], bool] | None = None) -> None:
        super().__init__(parent)
        self.bib = bib
        self._anlegen_hook = anlegen
        self._lokal: dict[str, list[str]] = {"hersteller": [], "bezeichnung": []}       # nur ohne Bibliothek
        self._lokal_nummern: list[KatalogEintrag] = []
        tagliste_vorschlaege = list(tags) if tags is not None else [TAG_NICHT_VERWENDEN]
        self.setWindowTitle(tx("erfassung.uebernahme.titel"))
        self.katalog = katalog or Katalogliste([], [])
        self._tag_vorschlaege = tagliste_vorschlaege
        self.kategorien = list(kategorien)
        self.beschreibungen = [b for b, _v, _bild in werkzeuge]
        self.vorschlaege = [v for _b, v, _bild in werkzeuge]
        self.bilder = [None if bild is None else QPixmap.fromImage(qbild(bild)) for _b, _v, bild in werkzeuge]
        self.eintraege = [Uebernahmeangaben(name=v) for v in self.vorschlaege]
        # Zuletzt aus dem Katalog gesetzter Name je Werkzeug: gilt weiter als Vorschlag (S18)
        self._katalognamen: list[str | None] = [None] * len(werkzeuge)
        self._aktuell = 0
        self._sperre = False
        mehrere = len(werkzeuge) > 1

        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(12)
        zeile = QHBoxLayout()
        zeile.setSpacing(16)
        self.liste = QListWidget()
        self.liste.setObjectName("kategorienliste")
        self.liste.setIconSize(QSize(48, 48))
        self.liste.setMinimumWidth(240)
        for i in range(len(werkzeuge)):
            item = QListWidgetItem(self._listentext(i))
            if self.bilder[i] is not None:
                item.setIcon(QIcon(self.bilder[i]))
            self.liste.addItem(item)
        self.liste.currentRowChanged.connect(self._werkzeug_gewaehlt)
        self.liste.setVisible(mehrere)
        zeile.addWidget(self.liste)

        formular = QVBoxLayout()
        formular.setSpacing(8)
        self.label_werkzeug = QLabel("")
        self.label_werkzeug.setProperty("rolle", "ueberschrift")
        formular.addWidget(self.label_werkzeug)
        self.bildfeld = QLabel()
        self.bildfeld.setObjectName("bildfeld")
        self.bildfeld.setAlignment(Qt.AlignCenter)
        self.bildfeld.setFixedHeight(110)
        formular.addWidget(self.bildfeld)
        raster = QGridLayout()
        raster.setHorizontalSpacing(12)
        raster.setVerticalSpacing(8)
        self.feld_name = QLineEdit()
        self.feld_name.setAccessibleName(tx("erfassung.uebernahme.name"))
        self.feld_name.setMinimumWidth(260)
        self.feld_name.textChanged.connect(self._name_geaendert)
        self.auswahl_kategorie = Auswahlfeld(nur_liste=True, anlegen=lambda w: self._anlegen("kategorie", w),
                                             art="kategorie")
        self.auswahl_kategorie.setAccessibleName(tx("erfassung.uebernahme.kategorie"))
        self.auswahl_kategorie.setToolTip(tx("erfassung.uebernahme.kategorie_tipp"))
        self.auswahl_kategorie.werte_setzen([kategorie_anzeige(OHNE_KATEGORIE), *self.kategorien])
        self.auswahl_kategorie.textChanged.connect(lambda t: self._setzen("kategorie", t))
        self.feld_hoehe = QDoubleSpinBox()
        self.feld_hoehe.setAccessibleName(tx("erfassung.uebernahme.hoehe"))
        self.feld_hoehe.setRange(0.0, 500.0)
        self.feld_hoehe.setDecimals(1)
        self.feld_hoehe.setSingleStep(1.0)
        self.feld_hoehe.setSuffix(tx("erfassung.mm"))
        self.feld_hoehe.setSpecialValueText(tx("erfassung.uebernahme.hoehe_leer"))
        self.feld_hoehe.setToolTip(tx("erfassung.uebernahme.hoehe_tipp"))
        self.feld_hoehe.valueChanged.connect(lambda w: self._setzen("hoehe_mm", w if w > 0 else None))
        self.katalogfelder: dict[str, Auswahlfeld] = {}
        for schluessel, text in katalogfelder():
            if schluessel == "groesse":                      # Größe bleibt frei (S18, S83)
                feld = Auswahlfeld()
            else:
                feld = Auswahlfeld(nur_liste=True, leer_erlaubt=True,
                                   anlegen=lambda w, s=schluessel: self._anlegen(s, w),
                                   art=schluessel)
                feld.setClearButtonEnabled(True)
            feld.setAccessibleName(text)
            feld.textChanged.connect(lambda t, s=schluessel: self._setzen(s, t))
            self.katalogfelder[schluessel] = feld
        self.katalogfelder["hersteller"].werte_setzen(self._listenwerte("hersteller"))
        self.katalogfelder["hersteller"].textChanged.connect(lambda _t: self._artikelnummern_fuellen())
        self.katalogfelder["artikelnummer"].gewaehlt.connect(self._artikel_gewaehlt)
        self.katalogfelder["artikelnummer"].setToolTip(tx("erfassung.uebernahme.artikelnummer_tipp"))
        self.katalogfelder["bezeichnung"].werte_setzen(self._listenwerte("bezeichnung"))
        self.katalogfelder["groesse"].werte_setzen(self.katalog.groessen())
        self.tag_editor = TagEditor(nur_liste=True, anlegen=lambda w: self._anlegen("tag", w))
        self.tag_editor.tags_setzen([], tagliste_vorschlaege)
        self.tag_editor.geaendert.connect(lambda t: self._setzen("tags", list(t)))
        self.knoepfe_auf_alle: dict[str, QPushButton] = {}
        for schluessel, text in (("kategorie", tx("erfassung.uebernahme.kategorie")),
                                 ("hoehe_mm", tx("erfassung.uebernahme.hoehe")), ("tags", tx("erfassung.uebernahme.tags")),
                                 ("hersteller", tx("erfassung.uebernahme.hersteller"))):
            knopf = QPushButton(tx("erfassung.uebernahme.auf_alle"))
            knopf.setProperty("rolle", "link")
            knopf.setToolTip(tx("erfassung.uebernahme.auf_alle_tipp", feld=text))
            knopf.clicked.connect(lambda _c=False, s=schluessel: self.auf_alle(s))
            knopf.setVisible(mehrere)
            self.knoepfe_auf_alle[schluessel] = knopf
        felder = [(tx("erfassung.uebernahme.name"), self.feld_name, None),
                  (tx("erfassung.uebernahme.kategorie"), self.auswahl_kategorie, "kategorie"),
                  (tx("erfassung.uebernahme.hoehe"), self.feld_hoehe, "hoehe_mm"),
                  (tx("erfassung.uebernahme.tags"), self.tag_editor, "tags")]
        felder += [(text, self.katalogfelder[s], s if s == "hersteller" else None) for s, text in katalogfelder()]
        r = 0
        for nr, (text, feld, auf_alle) in enumerate(felder):
            if nr == 4:                                     # ab hier die Katalogdaten
                kopf = QLabel(tx("erfassung.uebernahme.katalog"))
                kopf.setProperty("rolle", "ueberschrift")
                raster.addWidget(kopf, r, 0)
                r += 1
            label = QLabel(text)
            label.setProperty("rolle", "hell")
            raster.addWidget(label, r, 0)
            raster.addWidget(feld, r, 1)
            if auf_alle is not None:
                raster.addWidget(self.knoepfe_auf_alle[auf_alle], r, 2)
            r += 1
        raster.setColumnStretch(1, 1)
        formular.addLayout(raster)
        self.label_hinweis = QLabel("")
        self.label_hinweis.setProperty("rolle", "warnung")
        self.label_hinweis.setWordWrap(True)
        self.label_hinweis.hide()
        formular.addWidget(self.label_hinweis)
        formular.addStretch(1)
        zeile.addLayout(formular, 1)
        spalte.addLayout(zeile, 1)
        knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        knoepfe.button(QDialogButtonBox.Ok).setText(tx("erfassung.uebernahme.uebernehmen"))
        knoepfe.button(QDialogButtonBox.Cancel).setText(tx("erfassung.uebernahme.abbrechen"))
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        spalte.addWidget(knoepfe)
        self.liste.setCurrentRow(0)
        self._formular_fuellen()

    def _listentext(self, i: int) -> str:
        return f"{self.beschreibungen[i]}\n{self.eintraege[i].name.strip() or tx('erfassung.uebernahme.ohne_namen')}"

    def _werkzeug_gewaehlt(self, zeile: int) -> None:
        if 0 <= zeile < len(self.eintraege):
            self._aktuell = zeile
            self._formular_fuellen()

    def _formular_fuellen(self) -> None:
        a = self.eintraege[self._aktuell]
        self._sperre = True
        try:
            self.label_werkzeug.setText(tx("erfassung.uebernahme.werkzeug", beschreibung=self.beschreibungen[self._aktuell]))
            bild = self.bilder[self._aktuell]
            if bild is None:
                self.bildfeld.setPixmap(QPixmap())
                self.bildfeld.setText(tx("erfassung.uebernahme.kein_bild"))
            else:
                self.bildfeld.setPixmap(bild.scaled(QSize(320, self.bildfeld.height() - 8), Qt.KeepAspectRatio,
                                                    Qt.SmoothTransformation))
            self.feld_name.setText(a.name)
            self.auswahl_kategorie.setText(kategorie_anzeige(a.kategorie))
            self.feld_hoehe.setValue(a.hoehe_mm or 0.0)
            self.tag_editor.tags_setzen(a.tags, self._tag_vorschlaege)
            for schluessel, feld in self.katalogfelder.items():   # Hersteller zuerst: er filtert die Nummern
                feld.setText(getattr(a, schluessel))
            self._artikelnummern_fuellen()
        finally:
            self._sperre = False

    def _listenwerte(self, liste: str) -> list[str]:
        """Werte einer Liste wie im Detailfeld: mit Bibliothek gespeicherte, benutzte und Katalogwerte."""
        if self.bib is not None:
            return katalog_listenwerte(self.bib, liste, "", None, self.katalog)
        basis = self.katalog.hersteller() if liste == "hersteller" else self.katalog.bezeichnungen()
        return [*basis, *(w for w in self._lokal[liste] if w not in basis)]

    def _anlegen(self, liste: str, wert: str) -> bool:
        """Neuen Listenwert anlegen (nach der Rückfrage des Felds) und die Listen im Dialog auffrischen."""
        wert = " ".join(wert.split())
        hersteller = self.katalogfelder["hersteller"].text().strip()
        if liste == "artikelnummer" and not hersteller:
            self.label_hinweis.setText(tx("erfassung.uebernahme.hersteller_zuerst"))
            self.label_hinweis.show()
            return False
        if self._anlegen_hook is not None:
            if not self._anlegen_hook(liste, wert, hersteller):
                return False
        elif self.bib is not None:
            try:
                self.bib.listenwert_anlegen(liste, wert, hersteller)
            except BibliotheksFehler as fehler:
                self.label_hinweis.setText(str(fehler))
                self.label_hinweis.show()
                return False
        elif not self._lokal_anlegen(liste, wert, hersteller):
            return False
        self.label_hinweis.hide()
        self._listen_auffrischen(liste)
        return True

    def _lokal_anlegen(self, liste: str, wert: str, hersteller: str) -> bool:
        """Ohne Bibliothek: Wert nur im Dialog merken; False bei einem Duplikat."""
        if liste == "kategorie":
            if ist_ohne_kategorie(wert) or wert.casefold() in (k.casefold() for k in self.kategorien):
                return False
            self.kategorien.append(wert)
        elif liste == "tag":
            if tag_schluessel(wert) in {tag_schluessel(t) for t in self._tag_vorschlaege}:
                return False
            self._tag_vorschlaege.append(wert)
        elif liste == "artikelnummer":
            self._lokal_nummern.append(KatalogEintrag(hersteller, wert, ""))
        else:
            self._lokal[liste].append(wert)
        return True

    def _listen_auffrischen(self, liste: str) -> None:
        """Nach dem Anlegen die betroffene Liste neu füllen; die Texte in den Feldern bleiben."""
        if self.bib is not None:
            self.kategorien = list(self.bib.kategorien)
            self._tag_vorschlaege = katalog_listenwerte(self.bib, "tag")
        if liste == "kategorie":
            self.auswahl_kategorie.werte_setzen([kategorie_anzeige(OHNE_KATEGORIE), *self.kategorien])
        elif liste == "artikelnummer":
            self._artikelnummern_fuellen()
        elif liste == "tag":
            pass            # die Liste des Tag-Editors füllt `_formular_fuellen` beim nächsten Werkzeug
        else:
            self.katalogfelder[liste].werte_setzen(self._listenwerte(liste))

    def _artikelnummern_fuellen(self) -> None:
        """Nummern des eingetragenen Herstellers; ohne Hersteller alle als „Nummer — Hersteller“ (S18)."""
        hersteller = self.katalogfelder["hersteller"].text().strip()
        if self.bib is not None:
            eintraege = artikelnummern_mit_gespeicherten(self.bib, self.katalog, hersteller)
        else:
            eintraege = self.katalog.artikelnummern(hersteller)
            h = hersteller.casefold()
            vorhanden = {(e.hersteller.casefold(), e.artikelnummer.casefold()) for e in eintraege}
            eintraege += [e for e in self._lokal_nummern if (not h or e.hersteller.casefold() == h)
                          and (e.hersteller.casefold(), e.artikelnummer.casefold()) not in vorhanden]
        if hersteller:
            werte = [(e.artikelnummer, e.artikelnummer, e.hersteller) for e in eintraege]
        else:
            werte = [(e.artikelnummer, tx("erfassung.uebernahme.nummer_hersteller", nummer=e.artikelnummer,
                                          hersteller=e.hersteller), e.hersteller) for e in eintraege]
        self.katalogfelder["artikelnummer"].werte_setzen(werte)

    def _setzen(self, feld: str, wert) -> None:
        if not self._sperre:
            setattr(self.eintraege[self._aktuell], feld, wert)

    def _name_geaendert(self, text: str) -> None:
        if self._sperre:
            return
        self.eintraege[self._aktuell].name = text
        self.liste.item(self._aktuell).setText(self._listentext(self._aktuell))
        if text.strip():
            self.label_hinweis.hide()

    def werkzeug_waehlen(self, index: int) -> None:
        self.liste.setCurrentRow(index)

    def auf_alle(self, feld: str) -> None:
        """Wert des gewählten Werkzeugs (kategorie, hoehe_mm, tags oder hersteller) auf alle Werkzeuge übertragen."""
        wert = getattr(self.eintraege[self._aktuell], feld)
        for a in self.eintraege:
            setattr(a, feld, list(wert) if isinstance(wert, list) else wert)
        if feld == "tags":
            self._formular_fuellen()

    def _artikel_gewaehlt(self, hersteller: str | None) -> None:
        """Artikelnummer aus der Liste gewählt: ohne Hersteller wird ihr Hersteller eingetragen, eine bekannte
        Kombination füllt Bezeichnung und Größe (S18)."""
        if self._sperre:
            return
        a = self.eintraege[self._aktuell]
        if not a.hersteller.strip() and hersteller:
            a.hersteller = hersteller
        zeile = self.katalog.finden(a.hersteller, a.artikelnummer)
        if zeile is not None:
            self.katalog_einsetzen(zeile)
        else:
            self._formular_fuellen()

    def katalog_einsetzen(self, zeile: KatalogEintrag) -> bool:
        """Katalogeintrag in die vier Felder des gewählten Werkzeugs; die Bezeichnung (mit Größe) wird zum Namen,
        solange der Name noch der Vorschlag ist oder der zuletzt aus dem Katalog gesetzte (S17, S18)."""
        i = self._aktuell
        a = self.eintraege[i]
        vorschlag = a.name.strip() in (self.vorschlaege[i].strip(), self._katalognamen[i])
        a.hersteller, a.artikelnummer = zeile.hersteller, zeile.artikelnummer
        a.bezeichnung, a.groesse = zeile.bezeichnung, zeile.groesse
        if vorschlag:
            name = name_aus_katalog(zeile.bezeichnung, zeile.groesse)
            if name:
                a.name = self._katalognamen[i] = name
            self.liste.item(i).setText(self._listentext(i))
        self._formular_fuellen()
        return True

    def _kategorie(self, text: str) -> str:
        """Eingetippte oder angezeigte Kategorie zum Wert im Speicher: leer und „Ohne Kategorie“ (auch übersetzt)
        sind der Schlüssel `OHNE_KATEGORIE`, eine bekannte gilt in ihrer Schreibweise."""
        text = text.strip()
        if ist_ohne_kategorie(text):
            return OHNE_KATEGORIE
        for k in self.kategorien:
            if text.casefold() == k.casefold():
                return k
        return text

    def angaben(self) -> list[Uebernahmeangaben]:
        """Je Werkzeug Name, Kategorie, Höhe (None für leer), Katalogfelder und Tags, Texte ohne Rand-Leerzeichen."""
        return [Uebernahmeangaben(a.name.strip(), self._kategorie(a.kategorie), a.hoehe_mm, a.hersteller.strip(),
                                  a.artikelnummer.strip(), a.bezeichnung.strip(), a.groesse.strip(),
                                  tags_bereinigen(a.tags))
                for a in self.eintraege]

    def accept(self) -> None:
        """Nur mit Namen für jedes Werkzeug; sonst wird das erste ohne Namen gewählt und ein Hinweis gezeigt."""
        leer = [i for i, a in enumerate(self.eintraege) if not a.name.strip()]
        if leer:
            self.werkzeug_waehlen(leer[0])
            self.label_hinweis.setText(tx("erfassung.uebernahme.name_fehlt"))
            self.label_hinweis.show()
            self.feld_name.setFocus()
            return
        super().accept()


class Statustext(KurzLabel):
    """Text der Statuszeile (Block 124): kürzt lange Meldungen mit „…“, statt das Fenster zu verbreitern. Der Tooltip
    zeigt den vollen Text, aber nur, wenn er gekürzt ist."""

    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(text)
        self._tooltip()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._tooltip()

    def gekuerzt(self) -> bool:
        return self.fontMetrics().horizontalAdvance(self.text()) > self.contentsRect().width()

    def _tooltip(self) -> None:
        self.setToolTip(self.text() if self.gekuerzt() else "")


class Statusleiste(QStatusBar):
    """Statuszeile mit farbigem Punkt und Text (Entwurf). Jeder Bereich hat seinen eigenen Hinweis (UI4): Meldungen
    landen im Fach ihres Bereichs, sichtbar ist das Fach des aktiven Bereichs. showMessage schreibt in den aktiven
    Bereich, currentMessage liefert den sichtbaren Text, beide wie bei QStatusBar."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizeGripEnabled(False)
        inhalt = QWidget()
        zeile = QHBoxLayout(inhalt)
        zeile.setContentsMargins(8, 0, 0, 0)
        zeile.setSpacing(8)
        self.punkt = QLabel()
        self.punkt.setFixedSize(8, 8)
        self.text = Statustext()
        self.text.setObjectName("statustext")
        zeile.addWidget(self.punkt)
        zeile.addWidget(self.text, 1)
        self.addWidget(inhalt, 1)
        self.bereich = BEREICH_ERFASSUNG
        self._texte: dict[int, str] = {}
        self._arten: dict[int, str] = {}
        self._zustaende: dict[int, str] = {}
        self._anzeigen()

    def showMessage(self, text: str, _timeout: int = 0) -> None:  # noqa: N802 (Qt-Name)
        self.melden(self.bereich, text)

    def melden(self, bereich: int, text: str, art: str = "") -> None:
        """Hinweis eines Bereichs setzen; sichtbar sofort, wenn der Bereich aktiv ist, sonst beim Wechsel dorthin.
        `art` merkt, was für eine Meldung es ist (z. B. "bereit" nach dem Rechnen), damit niemand den Text prüfen
        muss (Block 123)."""
        self._texte[bereich] = text
        self._arten[bereich] = art
        if bereich == self.bereich:
            self._anzeigen()

    def meldung(self, bereich: int) -> str:
        return self._texte.get(bereich, "")

    def art(self, bereich: int) -> str:
        """Art der letzten Meldung des Bereichs ("" ohne Angabe)."""
        return self._arten.get(bereich, "")

    def currentMessage(self) -> str:  # noqa: N802
        return self.meldung(self.bereich)

    def zustand_setzen(self, zustand: str, bereich: int | None = None) -> None:
        """bereit (grün), warnung (orange) oder leer (grau), für den angegebenen oder den aktiven Bereich."""
        self._zustaende[self.bereich if bereich is None else bereich] = zustand
        self._anzeigen()

    def bereich_zeigen(self, bereich: int) -> None:
        """Text und Punkt des Bereichs wiederherstellen (beim Wechsel des Bereichs)."""
        self.bereich = bereich
        self._anzeigen()

    def _anzeigen(self) -> None:
        self.text.setText(self._texte.get(self.bereich, ""))
        token = {"bereit": "erfolg", "warnung": "warnung"}.get(self._zustaende.get(self.bereich, "bereit"),
                                                                "text_gedaempft")
        self.punkt.setStyleSheet(f"background: {FARBEN[token]}; border-radius: 4px;")

    def farben_neu(self) -> None:
        """Farbmodus gewechselt (Block 120): Punkt in der Farbe des neuen Satzes."""
        self._anzeigen()


class Strich(Enum):
    """Was ein Strich in der Vorschau tut."""

    PINSEL = "pinsel"           # linke Maustaste im Pinsel-Modus: als Werkzeug malen
    RADIERER = "radierer"       # rechte Maustaste im Pinsel-Modus: Korrekturen entfernen
    HELLIGKEIT = "helligkeit"   # Pipette: Helligkeitsbereich aus der überstrichenen Fläche


class Vorschau(QGraphicsView):
    """Zoombare Ansicht des entzerrten Blatts; Klicks und Striche gehen ans Hauptfenster."""

    zoomGeaendert = Signal(float)        # Maßstab der Ansicht, 1.0 = ein Bildpixel je Bildschirmpixel

    def __init__(self, fenster: "Hauptfenster") -> None:
        super().__init__()
        self.fenster = fenster
        self.szene = QGraphicsScene(self)
        self.setScene(self.szene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.bild_item: QGraphicsPixmapItem | None = None
        self.korrektur_item: QGraphicsPixmapItem | None = None
        self.modus = Modus.ZEIGER
        self._start_klick: QPointF | None = None
        self._strich: list[tuple[float, float]] = []
        self._strich_item: QGraphicsPathItem | None = None
        self._strich_art = Strich.PINSEL
        self._strich_knopf = Qt.LeftButton
        self._mess_start: tuple[float, float] | None = None
        self._mess_items: list = []
        self._zug_index: int | None = None      # Feinschliff: Index des gezogenen Eckpunkts
        self._bieg_index: int | None = None     # Feinschliff: Segment, dessen Bogengriff gezogen wird (Block 145)
        self._bieg_druck: QPointF | None = None # Viewport-Position beim Greifen; None, sobald gezogen wird
        self._sym_zug: int | str | None = None  # Symmetrie: gezogener Endpunkt (0, 1) oder "achse" (Block 142, 143)
        self._sym_start: tuple[float, float] | None = None   # Druckpunkt beim Verschieben der Achse
        self._rechts = RechtsZiehen(self)       # Rechts-Ziehen schiebt den Ausschnitt (Block 97)
        self._rechts_punkt: tuple[float, float] | None = None   # Messen/Feinschliff: Rechtsklick erst beim Loslassen
        self._bezug_zug: int | None = None      # eigener Maßstab: Index des gegriffenen Endpunkts (F60)
        self._bezug_versatz = (0.0, 0.0)        # Endpunkt minus Klickpunkt (Szene): Greifen versetzt ihn nicht
        self._bezug_druck: QPointF | None = None    # Viewport-Position beim Greifen; None, sobald gezogen wird
        self._bezug_start: tuple[float, float] | None = None    # neue Bezugsstrecke: Anfang in Szenenkoordinaten
        self.lupe = gb.Lupe(self.viewport())
        self.modus_setzen(Modus.ZEIGER)

    def modus_setzen(self, modus: Modus) -> None:
        self.abbrechen()
        self.modus = modus
        if modus in (Modus.ZEIGER, Modus.FEINSCHLIFF):
            # Feinschliff: Ziehen auf einem Marker verschiebt den Punkt, sonst das Bild
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.viewport().setCursor(Qt.OpenHandCursor)
        else:
            self.setDragMode(QGraphicsView.NoDrag)
            self.viewport().setCursor(Qt.CrossCursor)

    def bild_setzen(self, pixmap: QPixmap) -> None:
        # Laufenden Strich und Messvorschau vor clear() abräumen (Block 107): addPath() legt das Item in C++ an,
        # clear() löscht es, ohne dass der Python-Verweis davon erfährt; ein späteres abbrechen() griffe ins Leere.
        self.abbrechen()
        self.szene.clear()
        self.korrektur_item = None
        self._mess_items = []
        self._mess_start = None
        self.bild_item = self.szene.addPixmap(pixmap)
        self.szene.setSceneRect(self.bild_item.boundingRect())
        self.einpassen()

    def bild_tauschen(self, pixmap: QPixmap, faktor: float) -> None:
        """Gleiches Foto in anderem Maßstab (eigener Maßstab, F60): Bild ersetzen, Ausschnitt und Bildschirmgröße
        bleiben. `faktor` ist neues Bild / altes Bild."""
        if self.bild_item is None or faktor <= 0:
            self.bild_setzen(pixmap)
            return
        mitte = self.mapToScene(self.viewport().rect().center())
        zoom = self.transform().m11()
        bewegt = getattr(self, "_vom_benutzer_bewegt", False)
        self.bild_setzen(pixmap)
        if bewegt:
            self.setTransform(QTransform.fromScale(zoom / faktor, zoom / faktor))
            self.centerOn(QPointF(mitte.x() * faktor, mitte.y() * faktor))
            benutzer_bewegt_setzen(self, True)
            self.zoomGeaendert.emit(self.transform().m11())

    def einpassen(self) -> None:
        if self.bild_item is not None:
            # Zoomen und Schieben erweitern das sceneRect (gui_ansicht): zurück auf das Bild, sonst bleiben
            # Scrollbalken stehen
            self.szene.setSceneRect(self.bild_item.boundingRect())
            self.fitInView(self.bild_item, Qt.KeepAspectRatio)
            benutzer_bewegt_setzen(self, False)
            self.zoomGeaendert.emit(self.transform().m11())

    def zoomen(self, faktor: float, anker: QPointF | None = None) -> None:
        """Um `faktor` zoomen; der Bildpunkt unter `anker` (Viewport, sonst die Mitte) bleibt stehen (Block 97b).
        Sendet `zoomGeaendert`."""
        gui_ansicht.zoomen(self, faktor, anker)

    def abbrechen(self, bezug: bool = True) -> None:
        """Laufenden Strich oder laufende Messung verwerfen. `bezug`: auch ein laufendes Ziehen der Bezugsstrecke
        verwerfen (Esc, neues Bild); das Neuzeichnen nach dem Rechnen lässt es weiterlaufen."""
        if self._strich_item is not None and self._strich_item.scene() is self.szene:
            self.szene.removeItem(self._strich_item)
        self._strich_item = None
        self._strich = []
        self._mess_vorschau_entfernen()
        self._mess_start = None
        self._zug_index = None
        self._bieg_index = None
        self._bieg_druck = None
        self._sym_zug = None
        if bezug and (self._bezug_zug is not None or self._bezug_start is not None):
            self._bezug_zug = None
            self._bezug_druck = None
            self._bezug_start = None
            self.fenster.bezug_abbrechen()          # Stand vor dem Ziehen, kein Schritt
        if bezug:
            self.lupe.hide()

    def fangradius(self) -> float:
        """Fangradius für Marker in Bildpixeln: 8 Bildschirmpixel bei jedem Zoom."""
        return 8.0 / max(self.transform().m11(), 1e-6)

    def _mess_vorschau_entfernen(self) -> None:
        for item in self._mess_items:
            if item.scene() is self.szene:
                self.szene.removeItem(item)
        self._mess_items = []

    def _mess_vorschau(self, ende: tuple[float, float]) -> None:
        self._mess_vorschau_entfernen()
        if self._mess_start is not None:
            self._mess_items = mess_items(self._mess_start, ende)
            for item in self._mess_items:
                self.szene.addItem(item)

    def _stift_vorschau(self, art: Strich) -> QPen:
        if art is Strich.PINSEL:
            farbe = QColor(*FARBE_KORREKTUR_WERKZEUG[2::-1])
            farbe.setAlpha(140)
        elif art is Strich.RADIERER:
            farbe = QColor(FARBE_RADIERER)
        else:
            farbe = QColor(FARBE_WARNUNG)
            farbe.setAlpha(140)
        stift = QPen(farbe, 2 * self.fenster.strich_radius_mm(art) * PX_PRO_MM)
        stift.setCapStyle(Qt.RoundCap)
        stift.setJoinStyle(Qt.RoundJoin)
        return stift

    def _strich_pfad(self) -> QPainterPath:
        """Pfad des laufenden Strichs; der Pfad wird jedes Mal neu aus den Punkten gebaut.

        Ein einzelner Punkt wird als winzige Linie gezeichnet: mit runder Kappe ergibt das
        den Pinselpunkt. (Ein leerer QPainterPath beginnt bei (0, 0); wer dort nur lineTo
        anhängt, bekommt einen Strich aus der linken oberen Ecke.)
        """
        pfad = QPainterPath()
        if not self._strich:
            return pfad
        x0, y0 = self._strich[0]
        pfad.moveTo(x0, y0)
        if len(self._strich) == 1:
            pfad.lineTo(x0 + 0.01, y0)
        for x, y in self._strich[1:]:
            pfad.lineTo(x, y)
        return pfad

    def _strich_art_fuer(self, knopf) -> Strich | None:
        if self.modus is Modus.PINSEL:
            return {Qt.LeftButton: Strich.PINSEL, Qt.RightButton: Strich.RADIERER}.get(knopf)
        if self.modus is Modus.HELLIGKEIT and knopf == Qt.LeftButton:
            return Strich.HELLIGKEIT
        return None

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt-Name)
        if event.angleDelta().y():
            self.zoomen(1.25 if event.angleDelta().y() > 0 else 0.8, event.position())   # um die Maus (97b)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        richtung = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(
            event.key())
        if richtung is not None and self.fenster.bezug_pfeil(*richtung):
            event.accept()                          # nicht scrollen (F60: Endpunkt um 1 px)
            return
        if event.key() == Qt.Key_Escape:
            zog_achse = self._sym_zug is not None
            if self.modus is Modus.FEINSCHLIFF and self._bieg_index is not None:
                self.abbrechen()                        # Biegen abbrechen, der Feinschliff bleibt an (Block 145)
                self.fenster.feinschliff_zug_abbrechen()
                return
            self.abbrechen()
            if self.modus in (Modus.HELLIGKEIT, Modus.BEZUGSSTRECKE):
                self.fenster.modus_setzen(Modus.ZEIGER)
            elif self.modus is Modus.MESSEN:
                self.fenster.messungen_loeschen()
            elif self.modus is Modus.FEINSCHLIFF:
                self.fenster.modus_setzen(Modus.ZEIGER)
            elif self.modus is Modus.SYMMETRIE:
                if zog_achse:                           # Endpunkt gezogen: die Achse bleibt, wie sie war
                    self.fenster.symmetrie_zug_abbrechen()
                else:
                    self.fenster.symmetrie_esc()        # halb gezogene Achse verwerfen, sonst Modus beenden
            return
        super().keyPressEvent(event)

    def _sym_ueber(self, punkt):
        """Griff oder Linie der Achse unter dem Zeiger; solange der zweite Klick einer neuen Achse aussteht, keiner."""
        if self.fenster._sym_klick1 is not None:
            return None
        return self.fenster.symmetrie_treffer(punkt.x(), punkt.y(), self.fangradius())

    def _sym_cursor(self, punkt) -> None:
        ueber = self._sym_ueber(punkt)
        self.viewport().setCursor(Qt.CrossCursor if ueber is None
                                  else Qt.OpenHandCursor if ueber == "achse" else Qt.PointingHandCursor)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if self.bild_item is None:
            return
        # Noch nicht gerechnete Pfeiltasten zuerst übernehmen: das Bild kann sich dabei ändern (F60)
        self.fenster.bezug_pfeile_abschliessen()
        punkt = self.mapToScene(event.position().toPoint())
        self._start_klick = event.position()
        art = self._strich_art_fuer(event.button())
        if event.button() == Qt.RightButton and art is None:
            # kein Radierer: Ziehen schiebt, Klick ohne Weg wie bisher (Messung/Punkt entfernen, im Zeiger nichts)
            self._rechts.druck(event.position())
            self._rechts_punkt = (punkt.x(), punkt.y())
            return
        if (event.button() == Qt.LeftButton and art is None
                and self.modus in (Modus.ZEIGER, Modus.MESSEN, Modus.BEZUGSSTRECKE)):
            # Endpunkt der Bezugsstrecke ziehen (F60); im Modus Bezugsstrecke sonst eine neue Strecke
            index = self.fenster.bezug_treffer(punkt.x(), punkt.y(), self.fangradius())
            if index is not None:
                # Greifen wählt den Endpunkt nur aus; verschoben wird erst beim Ziehen, um den Mausweg (Versatz
                # zwischen Endpunkt und Klickpunkt bleibt)
                ex, ey = self.fenster.bezug_endpunkt(index)
                self._bezug_zug = index
                self._bezug_versatz = (ex - punkt.x(), ey - punkt.y())
                self._bezug_druck = event.position()
                self._start_klick = None
                self.setFocus()                     # Pfeiltasten wirken danach auf den Endpunkt
                self.viewport().setCursor(Qt.ClosedHandCursor)
                self.fenster.bezug_waehlen(index)
                return
            if self.modus is Modus.BEZUGSSTRECKE:
                self._bezug_start = (punkt.x(), punkt.y())
                self.setFocus()
                return
        if art is not None:
            # Pinsel: links malt Werkzeug, rechts radiert (F31). Pipette: links streicht über die Fläche.
            self._strich_knopf = event.button()
            self._strich_art = art
            self._strich = [(punkt.x(), punkt.y())]
            self._strich_item = self.szene.addPath(self._strich_pfad(), self._stift_vorschau(art))
            self._strich_item.setZValue(4)
            return
        if self.modus is Modus.MESSEN:
            if event.button() == Qt.LeftButton:
                self._mess_start = (punkt.x(), punkt.y())
                self._mess_vorschau(self._mess_start)
            return
        if self.modus is Modus.FEINSCHLIFF:
            if event.button() == Qt.LeftButton:
                index = self.fenster.feinschliff_treffer(punkt.x(), punkt.y(), self.fangradius())
                if index is not None:
                    self._zug_index = index
                    self._start_klick = None
                    self.viewport().setCursor(Qt.ClosedHandCursor)
                    return
                # Bogengriff (Block 145): gebogen wird erst beim Ziehen, ein Klick ändert nichts
                segment = self.fenster.feinschliff_griff_treffer(punkt.x(), punkt.y(), self.fangradius())
                if segment is not None:
                    self._bieg_index = segment
                    self._bieg_druck = event.position()
                    self._start_klick = None
                    self.setFocus()                     # Esc bricht den Zug ab
                    self.viewport().setCursor(Qt.ClosedHandCursor)
                    return
            super().mousePressEvent(event)
            return
        if self.modus is Modus.SYMMETRIE:
            if event.button() == Qt.LeftButton:
                index = self._sym_ueber(punkt)
                if index is not None:
                    self._sym_zug = index
                    self._sym_start = (punkt.x(), punkt.y()) if index == "achse" else None
                    self._start_klick = None
                    self.viewport().setCursor(Qt.ClosedHandCursor)
            return
        if self.modus is not Modus.ZEIGER:
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._rechts.zug(event.position()):
            return
        if self._strich_item is not None:
            punkt = self.mapToScene(event.position().toPoint())
            self._strich.append((punkt.x(), punkt.y()))
            self._strich_item.setPath(self._strich_pfad())
            return
        if self._mess_start is not None:
            punkt = self.mapToScene(event.position().toPoint())
            self._mess_vorschau((punkt.x(), punkt.y()))
            return
        if self._bezug_zug is not None:
            if self._bezug_druck is not None:
                if (event.position() - self._bezug_druck).manhattanLength() < QApplication.startDragDistance():
                    return                          # noch kein Ziehen: Zittern beim Klick verschiebt nichts
                self._bezug_druck = None
            punkt = self.mapToScene(event.position().toPoint())
            dx, dy = self._bezug_versatz
            self.fenster.bezug_ziehen(self._bezug_zug, punkt.x() + dx, punkt.y() + dy, event.position().toPoint())
            return
        if self._bezug_start is not None:
            punkt = self.mapToScene(event.position().toPoint())
            self.fenster.bezug_vorschau(self._bezug_start, (punkt.x(), punkt.y()))
            return
        if self._zug_index is not None:
            punkt = self.mapToScene(event.position().toPoint())
            self.fenster.feinschliff_ziehen(self._zug_index, punkt.x(), punkt.y())
            return
        if self._bieg_index is not None:
            if self._bieg_druck is not None:
                if (event.position() - self._bieg_druck).manhattanLength() < QApplication.startDragDistance():
                    return                          # noch kein Ziehen: ein Klick biegt nichts
                self._bieg_druck = None
            punkt = self.mapToScene(event.position().toPoint())
            self.fenster.feinschliff_biegen(self._bieg_index, punkt.x(), punkt.y(), self.fangradius(),
                                            bool(event.modifiers() & Qt.AltModifier))
            return
        if self._sym_zug is not None:
            punkt = self.mapToScene(event.position().toPoint())
            frei = bool(event.modifiers() & Qt.AltModifier)
            if self._sym_zug == "achse":
                self.fenster.symmetrie_schieben(self._sym_start, punkt.x(), punkt.y(), frei)
            else:
                self.fenster.symmetrie_ziehen(self._sym_zug, punkt.x(), punkt.y(), frei)
            return
        if self.modus is Modus.SYMMETRIE and event.buttons() == Qt.NoButton and self.bild_item is not None:
            punkt = self.mapToScene(event.position().toPoint())
            self.fenster.symmetrie_maus(punkt.x(), punkt.y(), bool(event.modifiers() & Qt.AltModifier))
            self._sym_cursor(punkt)
            return
        super().mouseMoveEvent(event)
        if self.modus is Modus.FEINSCHLIFF and event.buttons() == Qt.NoButton:
            punkt = self.mapToScene(event.position().toPoint())
            ueber = self.fenster.feinschliff_hover(punkt.x(), punkt.y(), self.fangradius())
            self.viewport().setCursor(Qt.OpenHandCursor if ueber is None else Qt.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.RightButton and self._rechts.aktiv:
            punkt, self._rechts_punkt = self._rechts_punkt, None
            if self._rechts.los() and punkt is not None:
                if self.modus in (Modus.MESSEN, Modus.ZEIGER, Modus.BEZUGSSTRECKE):
                    self.fenster.messung_menue(*punkt)      # entfernen oder als Bezugsstrecke (F53, F60)
                elif self.modus is Modus.FEINSCHLIFF:
                    self.fenster.feinschliff_rechtsklick(*punkt, self.fangradius())
                elif self.modus is Modus.SYMMETRIE:
                    self.fenster.symmetrie_menue(*punkt)
            return
        if self._zug_index is not None:
            if event.button() == Qt.LeftButton:
                self._zug_index = None
                self.viewport().setCursor(Qt.OpenHandCursor)
                self.fenster.feinschliff_loslassen()
            return
        if self._bieg_index is not None:
            if event.button() == Qt.LeftButton:
                self._bieg_index = None
                self._bieg_druck = None
                self.viewport().setCursor(Qt.OpenHandCursor)
                self.fenster.feinschliff_biegen_loslassen()
            return
        if self._sym_zug is not None:
            if event.button() == Qt.LeftButton:
                self._sym_zug = None
                self._sym_start = None
                self.fenster.symmetrie_loslassen()
                self._sym_cursor(self.mapToScene(event.position().toPoint()))
            return
        if self._bezug_zug is not None:
            if event.button() == Qt.LeftButton:
                self._bezug_zug = None
                self._bezug_druck = None
                self.lupe.hide()
                self.viewport().setCursor(Qt.CrossCursor if self.modus is Modus.BEZUGSSTRECKE
                                          else Qt.OpenHandCursor)
                self.fenster.bezug_loslassen()
            return
        if self._bezug_start is not None:
            if event.button() == Qt.LeftButton:
                start, self._bezug_start = self._bezug_start, None
                punkt = self.mapToScene(event.position().toPoint())
                self.fenster.bezugsstrecke_gezogen(start, (punkt.x(), punkt.y()))
            return
        super().mouseReleaseEvent(event)
        if self.bild_item is None:
            return
        if self._strich_item is not None:
            if event.button() != self._strich_knopf:
                return
            strich, art = self._strich, self._strich_art
            self.abbrechen()
            if art is Strich.PINSEL:
                self.fenster.pinselstrich(strich)
            elif art is Strich.RADIERER:
                self.fenster.radieren(strich)
            else:
                self.fenster.helligkeit_aufnehmen(strich)
            return
        if event.button() != Qt.LeftButton:
            return
        punkt = self.mapToScene(event.position().toPoint())
        if self._mess_start is not None:
            start = self._mess_start
            self.abbrechen()
            self.fenster.messung_hinzufuegen(start, (punkt.x(), punkt.y()))
            return
        if self.modus in (Modus.ZEIGER, Modus.FEINSCHLIFF, Modus.SYMMETRIE) and self._start_klick is not None:
            if (event.position() - self._start_klick).manhattanLength() <= 4:
                if self.modus is Modus.ZEIGER:
                    self.fenster.klick_im_bild(punkt.x(), punkt.y())
                elif self.modus is Modus.SYMMETRIE:
                    self.fenster.symmetrie_klick(punkt.x(), punkt.y(), bool(event.modifiers() & Qt.AltModifier))
                else:
                    self.fenster.feinschliff_klick(punkt.x(), punkt.y())
            self._start_klick = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if self.modus is Modus.FEINSCHLIFF and event.button() == Qt.LeftButton and self.bild_item is not None:
            punkt = self.mapToScene(event.position().toPoint())
            self.fenster.feinschliff_einfuegen(punkt.x(), punkt.y(), self.fangradius())
            return
        if self.modus is Modus.ZEIGER and event.button() == Qt.LeftButton and self.bild_item is not None:
            punkt = self.mapToScene(event.position().toPoint())
            self.fenster.doppelklick_im_bild(punkt.x(), punkt.y())
            return
        super().mouseDoubleClickEvent(event)


class Hauptfenster(SymmetrieErfassung, QMainWindow):
    # Automatische Sicherung beim Schließen nur im echten Programm (main setzt True). Skripte und
    # Prüfbilder, die das Fenster selbst bauen, sichern so nie in das echte Ziel (Block 132, 29.11.2026)
    automatisch_sichern = False

    def __init__(self, einstellungsdatei: Path | None = None) -> None:
        super().__init__()
        gui_rad.installieren(QApplication.instance())     # Scrollrad ändert keine Werte (Block 91)
        # Name mit Version (Block 146), genau der Anzeigename aus main: sonst hängt Qt ihn als „ - …“ an (Block 119)
        self.setWindowTitle(programm.titel())
        self._startgroesse_setzen()
        self.einstellungsdatei = einstellungsdatei
        self.einst, self.extra = einstellungen_laden(einstellungsdatei)
        # Farbmodus (Block 120) vor dem ersten Stylesheet; immer setzen, er gilt für den ganzen Prozess
        stil.modus_setzen(self.extra.get(SCHLUESSEL_FARBMODUS))
        sprache.beim_start(self.extra)       # vor dem Aufbau der Texte (Block 123)
        self.setLocale(QLocale())            # das Fenster entstand vor beim_start; Kinder erben seine Locale
        stil_anwenden()                                  # kleines Stylesheet an der Anwendung: Menüs, Rückfragen
        self.setStyleSheet(stylesheet())                 # volles Stylesheet am Fenster, Dialoge mit Eltern erben es
        self.setStatusBar(Statusleiste())
        # gemerkte Klappzustände der Gruppen, bevor die Seiten aufgebaut werden (Block 113)
        gruppen_zustand.clear()
        gemerkt = self.extra.get("gruppen")
        if isinstance(gemerkt, dict):
            gruppen_zustand.update({k: v for k, v in gemerkt.items() if isinstance(k, str) and isinstance(v, bool)})
        # Optionen je Rechner (S73): Hauptordner (S66) und Druckbett (S35). Eine Übernahme des alten
        # Bibliotheksordners wird gleich gespeichert, damit sie nur einmal läuft; ihr Hinweis kommt nach dem Start.
        uebernahme = SCHLUESSEL_ALT_BIBLIOTHEK in self.extra
        self.optionen, self.ablage_hinweis = optionen_laden(self.extra, dokumente_ordner())
        # Expertenmodus (Block 144) vor dem Aufbau der Seiten: angemeldete Elemente entstehen gleich im richtigen Zustand
        expertenmodus_anwenden(self.optionen.expertenmodus)
        self._farbvorgaben_setzen()      # vor dem ersten Einsatz (Block 93)
        if uebernahme:
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)
        self.hinweis_anzeigen: Callable[[str, str], None] = self._hinweis_dialog   # für Tests ersetzbar
        self.optionen_abfrage: Callable[[Optionen], Optionen | None] = self._optionen_dialog
        self.vorbereitet: Vorbereitet | None = None
        self.ergebnis: Ergebnis | None = None
        self.quadrat_wahl_aktiv = False
        self.auswahl: int | None = None                 # Index des gewählten Werkzeugs (eigene Regler)
        self._auswahl_punkt: tuple[float, float] | None = None   # um die Auswahl nach dem Neurechnen wiederzufinden
        # Linienebene (Block 144): True, wenn am gewählten Werkzeug die Ebene „Linie“ gewählt ist (nur im
        # Expertenmodus wirksam, sonst gilt immer die Tasche); Anker der ausdrücklich entfernten Linienebenen
        self._ebene_linie = False
        self._linien_entfernt: list[tuple[float, float]] = []
        self.messungen: list[tuple[tuple[float, float], tuple[float, float]]] = []   # Strecken in Pixeln (F53)
        self._messung_items: list = []
        self._fs_bogen_items_leeren()                   # Bogengriff im Feinschliff (Block 145)
        self._symmetrie_init()                          # Symmetrie-Modus (Block 142)
        # Eigener Maßstab (F60): Strecke und Länge hängen am Vorbereiteten (gehören zum Foto). Für andere Fotos der
        # Sitzung gemerkt, beim Weiterbearbeiten aus der Herkunft vorgegeben.
        self._massstab_je_foto: dict[Path, tuple] = {}
        self._massstab_vorgabe: dict[Path, tuple] = {}
        self._bezug_items: list = []
        self._bezug_temp = None                         # Strecke beim Ziehen und Pfeiltasten-Schieben, Pixel des Fotos
        self._bezug_vorher = None                       # Stand vor dem Ziehen bzw. der Pfeilserie
        self._bezug_gewaehlt: int | None = None         # Endpunkt für die Pfeiltasten
        self._menue_messung: int | None = None
        self._strecke_mm_vorab: float | None = None     # Länge, vor dem ersten Bild eingegeben
        # Länge der Strecke beim „Als Bezugsstrecke verwenden …“: (Vorschlag mm) -> mm oder None; für Tests ersetzbar
        self.laengen_abfrage: Callable[[float], float | None] = self._laengen_dialog
        self.verlauf = Verlauf()                        # Rückgängig und Wiederholen für alles (F34)
        self.ersetzen_ziel: str | None = None           # Kennung des Bibliothekseintrags, der neu erfasst wird (S13)
        # Rückfrage bei gleichem Namen in der Bibliothek; für Tests ersetzbar durch eine Funktion
        # (name, weitere) -> (UEBERSCHREIBEN | ALS_NEU | UEBERSPRINGEN, für alle weiteren)
        self.namensrueckfrage = self._namensrueckfrage_dialog
        self._aufnahmehinweis_gezeigt = False           # Aufnahmehinweis höchstens einmal je Programmlauf (S3)
        # Versionssuche, Hinweis zur Internetverbindung und Spendenhinweis (Block 138): nur das echte Programm
        # (`main` ruft `netz_und_hinweise_starten`); in Tests und beim Bau der Hilfe-Bilder bleibt alles still
        self.programm_hinweise = False
        self._suche_automatisch = False                 # die laufende Suche kam vom Start, nicht aus „Über“
        self.versionspruefer = gui_ueber.Versionspruefer(self)
        self.versionspruefer.fertig.connect(self._version_gefunden)
        self.ueber_zeigen: Callable[[QDialog], object] = lambda d: (d.exec(), d.deleteLater())   # danach löschen
        self.veraltet = False                           # Regler verstellt, Neurechnen steht an (F51)
        self._reglersperre = False

        self.rechentimer = QTimer(self)                 # drosselt das Neurechnen beim Ziehen eines Reglers
        self.rechentimer.setSingleShot(True)
        self.rechentimer.setInterval(250)
        self.rechentimer.timeout.connect(self.neu_rechnen)
        self.feintimer = QTimer(self)                   # Feinabgleich (GrabCut), wenn die Regler ruhen (F51, F56)
        self.feintimer.setSingleShot(True)
        self.feintimer.setInterval(300)
        self.feintimer.timeout.connect(self._feinabgleich)
        self.bezugtimer = QTimer(self)                  # Pfeiltasten: erst nach kurzer Ruhe neu skalieren (F60)
        self.bezugtimer.setSingleShot(True)
        self.bezugtimer.setInterval(400)
        self.bezugtimer.timeout.connect(self._bezug_pfeile_fertig)

        self.vorschau = Vorschau(self)
        self.hilfe_fenster: gui_hilfe.HilfeFenster | None = None      # Bedienhilfe (Block 133), beim ersten Öffnen
        gui_hilfe.f1_anmelden(self.f1_gedrueckt)     # ein Filter an der Anwendung, auch in modalen Dialogen
        self._aktionen()
        wurzel = QWidget()
        wurzel.setObjectName("wurzel")
        spalte = QVBoxLayout(wurzel)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        spalte.addWidget(self._kopfleiste())
        mitte = QHBoxLayout()
        mitte.setContentsMargins(0, 0, 0, 0)
        mitte.setSpacing(0)
        mitte.addWidget(self._werkzeugleiste())
        # Rechts der Inspektor mit fester Breite (UI1, UI5); den ziehbaren Teiler gibt es nicht mehr (Block 114).
        self.extra.pop("panel_breite", None)
        mitte.addWidget(self._bildflaeche(), 1)
        mitte.addWidget(self._seitenleiste())
        # Arbeitsbereiche: Seite 0 Erfassung (bisherige Oberfläche), Seite 1 Bibliothek, Seite 2 Einsatz (S70)
        erfassung = QWidget()
        erfassung_spalte = QVBoxLayout(erfassung)
        erfassung_spalte.setContentsMargins(0, 0, 0, 0)
        erfassung_spalte.setSpacing(0)
        erfassung_spalte.addWidget(self._aktionsleiste_erfassung())
        erfassung_spalte.addLayout(mitte, 1)
        # Eine Bibliothek für alle Ansichten mit Änderungssignal (S76); geladen wird erst, wenn eine Ansicht sie
        # braucht. Sie hält auch die Gruppe „Diese Sitzung“ (S77).
        self.bibliothek_dienst = BibliothekDienst(self.ablage)
        self.bibliothek_ansicht = BibliothekAnsicht(dienst=self.bibliothek_dienst)
        self.bibliothek_ansicht.meldung.connect(lambda text: self.statusBar().melden(BEREICH_BIBLIOTHEK, text))
        self.bibliothek_ansicht.verlauf_geaendert.connect(self._verlauf_knoepfe)
        self.bibliothek_ansicht.foto_oeffnen.connect(self._foto_aus_bibliothek)
        self.bibliothek_ansicht.weiterbearbeiten.connect(self.eintrag_weiterbearbeiten)
        self.bibliothek_ansicht.hilfe_angefordert.connect(self.hilfe_oeffnen)       # leere Bibliothek (Block 133)
        self.bibliothek_ansicht.kataloge_geaendert.connect(lambda pfade: self.extra.__setitem__("kataloge", pfade))
        # Gemerkte Kataloge gleich beim Start laden: auch die Auswahlfelder beim Übernehmen brauchen sie (S18).
        # Was sich nicht laden lässt, steht als Hinweis in der Bibliothek.
        pfade = self.extra.get("kataloge")
        if isinstance(pfade, list) and pfade:
            self.bibliothek_ansicht.kataloge_laden([str(p) for p in pfade])
        self.einsatz_ansicht = EinsatzAnsicht(dienst=self.bibliothek_dienst)
        self.einsatz_ansicht.verlauf_aktionen = [self.aktion_rueckgaengig, self.aktion_wiederholen]   # Menü (S88)
        self.einsatz_ansicht.meldung.connect(lambda text: self.statusBar().melden(BEREICH_EINSATZ, text))
        # STEP gesperrt (Block 84): rechts in der Statuszeile, nur im Bereich Einsatz (UI4)
        self._statusrechts_einsatz = QWidget()
        rechts = QHBoxLayout(self._statusrechts_einsatz)
        rechts.setContentsMargins(0, 0, 8, 0)
        rechts.addWidget(self.einsatz_ansicht.label_hinweis)
        self._statusrechts_einsatz.hide()
        self.statusBar().addPermanentWidget(self._statusrechts_einsatz)
        self.einsatz_ansicht.verlauf_geaendert.connect(self._verlauf_knoepfe)
        # Bereich Bibliotheken (S74): Reiter Werkzeuge (die bisherige Bibliothek), Einsätze und Schubladen (S75)
        self.einsaetze_ansicht = EinsaetzeAnsicht()
        self.einsaetze_ansicht.eintraege_quelle = self._bibliothekseintraege
        self.einsaetze_ansicht.meldung.connect(lambda text: self.statusBar().melden(BEREICH_BIBLIOTHEK, text))
        self.einsaetze_ansicht.oeffnen_angefordert.connect(self.einsatz_oeffnen)
        self.einsaetze_ansicht.werkzeug_zeigen.connect(self.werkzeug_zeigen)
        self.einsaetze_ansicht.datei_geaendert.connect(
            lambda pfad, felder: self.einsatz_ansicht.datei_geaendert(Path(pfad), felder))
        self.einsaetze_ansicht.datei_entfernt.connect(lambda pfad: self.einsatz_ansicht.datei_entfernt(Path(pfad)))
        self.einsatz_ansicht.gespeichert.connect(self._einsatz_gespeichert)
        # Link „Expertenwerte aktiv: …“ unten im Reiter Einsatz schaltet den Expertenmodus ein (Block 144)
        self.einsatz_ansicht.experte_einschalten = lambda: self.expertenmodus_setzen(True)
        experten_einschalter_setzen(lambda: self.expertenmodus_setzen(True))   # Links „… im Expertenmodus“
        self.schubladen_ansicht = SchubladenAnsicht()
        self.schubladen_ansicht.eintraege_quelle = self._bibliothekseintraege
        self.bibliothek_dienst.geaendert.connect(self.einsaetze_ansicht.bibliothek_geaendert)
        self.bibliothek_dienst.geaendert.connect(self.schubladen_ansicht.bibliothek_geaendert)
        self.schubladen_ansicht.meldung.connect(lambda text: self.statusBar().melden(BEREICH_BIBLIOTHEK, text))
        self.schubladen_ansicht.einsatz_zeigen.connect(self.einsatz_zeigen)
        self.schubladen_ansicht.planen.connect(self.schublade_planen)
        # Bereich Schublade (S50): Schubladenplaner mit eigenem Verlauf
        self.schublade_ansicht = SchubladeAnsicht()
        # eine gemeinsame Quelle der Einsatzbilder für Reiter Einsätze, Reiter Schubladen und Planer (S97)
        self.einsatzbilder = EinsatzBilder(self._bibliothekseintraege)
        self.einsaetze_ansicht.bilder = self.einsatzbilder
        self.schubladen_ansicht.einsatzbilder = self.einsatzbilder
        self.schublade_ansicht.einsatzbilder = self.einsatzbilder
        self.schublade_ansicht.verlauf_aktionen = [self.aktion_rueckgaengig, self.aktion_wiederholen]  # Menü (S88)
        self.schublade_ansicht.meldung.connect(lambda text: self.statusBar().melden(BEREICH_SCHUBLADE, text))
        self.schublade_ansicht.verlauf_geaendert.connect(self._verlauf_knoepfe)
        self.schublade_ansicht.gespeichert.connect(self._schublade_gespeichert)
        self.schublade_ansicht.eintraege_quelle = self._bibliothekseintraege
        self.schublade_ansicht.einsatz_oeffnen.connect(self._einsatz_aus_planer)
        self.schublade_ansicht.ueberstand_uebernehmen.connect(self._ueberstand_aus_planer)
        self.schublade_ansicht.luecke_einsatz.connect(self._luecke_aus_planer)        # Block 146
        self.bibliothek_dienst.geaendert.connect(self.schublade_ansicht.einsaetze_geaendert)
        # Fundorte frisch aus dem Ordner Schubladen, auch wenn der Reiter noch nie offen war (S12, S74). Die Zeilen
        # unter „Liegt in“ und „Verwendet in“ springen in die Reiter Schubladen und Einsätze (S49).
        self.einsaetze_ansicht.fundorte = lambda kennung: self.fundorte("einsatz", kennung)
        self.einsaetze_ansicht.schublade_zeigen.connect(self.schublade_zeigen)
        self.bibliothek_ansicht.einsatz_zeigen.connect(self.einsatz_zeigen)
        self.bibliothek_ansicht.schublade_zeigen.connect(self.schublade_zeigen)
        self._drucker_verteilen()
        for ansicht in (self.schublade_ansicht, self.schubladen_ansicht):
            ansicht.optionen_quelle = lambda: self.optionen      # Druckerwahl im Druckauftrag (S73)
        # „Drucken …“ aus Einsatz, Bibliotheken › Einsätze und Schublade (S79); Häkchen „danach im Slicer öffnen“
        self.druck_dienst = DruckDienst(lambda: self.optionen)
        self.druck_dienst.meldung = self.statusBar().showMessage
        for ansicht in (self.einsatz_ansicht, self.einsaetze_ansicht, self.schublade_ansicht, self.bibliothek_ansicht,
                        self.schubladen_ansicht):
            ansicht.druck_dienst = self.druck_dienst
        self.einsatz_ansicht.slicer_oeffnen = self.optionen.slicer_oeffnen     # Option im Export-Dialog (Block 116)
        self.einsatz_ansicht.slicer_oeffnen_geaendert.connect(self.slicer_oeffnen_setzen)
        self.einsatz_ansicht.farbboden_geaendert.connect(self.farbboden_setzen)     # Block 93a
        self.einsatz_ansicht.vorgaben_gesetzt.connect(self.einsatz_vorgaben_setzen)  # Block 127 (S93)
        self.einsatz_ansicht.optionen_gewuenscht.connect(self.optionen_bereich_oeffnen)   # Block 140
        self.einsatz_ansicht.rastung_setzen(self.optionen.rastung)                # Block 128 (S96), je Rechner
        self.einsatz_ansicht.rastung_geaendert.connect(self.rastung_speichern)
        self.einsatz_ansicht.vorschau_3d_setzen(self.optionen.vorschau_3d)          # Block 130, je Rechner
        self.einsatz_ansicht.vorschau_3d_geaendert.connect(self.vorschau_3d_speichern)
        # linke Liste „Werkzeuge | Einsätze“ (Block 146): Stand je Rechner, Bilder aus der gemeinsamen Quelle
        self.einsatz_ansicht.einsatz_leiste.bilder = self.einsatzbilder
        self.einsatz_ansicht.leiste_setzen(self.optionen.einsatz_leiste)
        self.einsatz_ansicht.leiste_geaendert.connect(self.einsatz_leiste_speichern)
        self.bibliotheken = BibliothekenAnsicht()
        self.bibliotheken.reiter_hinzufuegen(tx("erfassung.bibliotheken.werkzeuge"), self.bibliothek_ansicht,
                                             tx("erfassung.bibliotheken.werkzeuge_tipp"))
        self.bibliotheken.reiter_hinzufuegen(tx("erfassung.bibliotheken.einsaetze"), self.einsaetze_ansicht,
                                             tx("erfassung.bibliotheken.einsaetze_tipp"))
        self.bibliotheken.reiter_hinzufuegen(tx("erfassung.bibliotheken.schubladen"), self.schubladen_ansicht,
                                             tx("erfassung.bibliotheken.schubladen_tipp"))
        self.bibliotheken.verlauf_geaendert.connect(self._verlauf_knoepfe)
        # Anzahl und Ordner des sichtbaren Reiters rechts in der Statuszeile, nur im Bereich Bibliotheken (Block 115)
        self.bibliotheken.status_info.hide()
        self.statusBar().addPermanentWidget(self.bibliotheken.status_info)
        # Gemerkte Wahl des Export-Dialogs (Block 115/118): ein dict in den Einstellungen, Schlüssel je Seite
        if not isinstance(self.extra.get("export"), dict):
            self.extra["export"] = {}
        for ansicht in (self.einsatz_ansicht, self.bibliothek_ansicht, self.einsaetze_ansicht, self.schublade_ansicht):
            ansicht.export_merker = self.extra["export"]
        # Selbstaktualisierung (S82): Änderungen von außen im Hauptordner laden die Ansichten neu. Eigene Änderungen
        # merkt sich der Beobachter, damit sie kein zweites Neuladen auslösen.
        self.ablage_beobachter = abb.AblageBeobachter(parent=self)
        self.ablage_beobachter.geaendert.connect(self._ablage_geaendert)
        self.bibliothek_dienst.geaendert.connect(lambda *_a: self.ablage_beobachter.merken(abb.BIBLIOTHEK))
        self.einsaetze_ansicht.datei_geaendert.connect(lambda *_a: self.ablage_beobachter.merken(abb.EINSAETZE))
        self.einsaetze_ansicht.verlauf_geaendert.connect(self._einsaetze_selbst_geaendert)
        self.schubladen_ansicht.verlauf_geaendert.connect(self._schubladen_selbst_geaendert)
        bins_meldung = self._standardbins_umwandeln(self.ablage)   # vor dem Beobachter: eigene Schreibvorgänge
        self.ablage_beobachter.ablage_setzen(self.ablage)
        self.bereiche = QStackedWidget()
        self.bereiche.addWidget(erfassung)
        self.bereiche.addWidget(self.bibliotheken)
        self.bereiche.addWidget(self.einsatz_ansicht)
        self.bereiche.addWidget(self.schublade_ansicht)
        spalte.addWidget(self.bereiche, 1)
        self.setCentralWidget(wurzel)
        # schwebende Hinweise unten rechts neben dem Inspektor (Block 138)
        self.hinweise = gui_ueber.HinweisStapel(wurzel, BREITE_INSPEKTOR)
        gui_exportdialog.beim_export_anmelden(self.export_gezaehlt)
        # Mausklicks nehmen Knöpfen nicht den Fokus; der Fokusrahmen erscheint so nur bei Tastaturbedienung.
        for knopf in wurzel.findChildren(QAbstractButton):
            knopf.setFocusPolicy(Qt.TabFocus)
        self._regler_aus_einstellungen()
        self._hilfekarten_erfassung()
        self.modus_setzen(Modus.ZEIGER)
        # Startmeldung erst nach modus_setzen: sonst ersetzt der Hinweis des Zeigers sie gleich wieder (UI4)
        self.statusBar().melden(BEREICH_ERFASSUNG,
                                saetze(tx("erfassung.status.start"), bins_meldung))
        self.statusBar().zustand_setzen("leer", BEREICH_ERFASSUNG)
        self._bereichshinweise()
        self.vorschau.setFocus()                        # kein Fokusrahmen auf einem Knopf beim Start
        if self.ablage_hinweis:
            QTimer.singleShot(0, self._ablage_hinweis_zeigen)
        if self.optionen.sicherung.fehler1 or self.optionen.sicherung.fehler2:
            QTimer.singleShot(0, self._sicherung_hinweis_zeigen)

    # Aktionen (Tastenkürzel gelten im ganzen Fenster)

    def _aktionen(self) -> None:
        self.modus_gruppe = QActionGroup(self)
        self.modus_gruppe.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        self.modus_aktionen: dict[Modus, QAction] = {}
        for modus, text, taste, hinweis in (
            (Modus.ZEIGER, tx("erfassung.modus.zeiger"), "V", tx("erfassung.modus.zeiger_tipp")),
            (Modus.PINSEL, tx("erfassung.modus.pinsel"), "B", tx("erfassung.modus.pinsel_tipp")),
            (Modus.MESSEN, tx("erfassung.modus.messen"), "M", tx("erfassung.modus.messen_tipp")),
            (Modus.FEINSCHLIFF, tx("erfassung.modus.kontur"), "F", tx("erfassung.modus.kontur_tipp")),
            (Modus.SYMMETRIE, tx("erfassung.symmetrie.modus"), "S", tx("erfassung.symmetrie.modus_tipp")),
        ):
            aktion = QAction(symbol(modus.value), text, self)
            aktion.setCheckable(True)
            aktion.setShortcut(QKeySequence(taste))
            aktion.setToolTip(hinweis)
            aktion.triggered.connect(lambda _=False, m=modus: self.modus_setzen(m))
            self.modus_gruppe.addAction(aktion)
            self.addAction(aktion)
            self.modus_aktionen[modus] = aktion
        self.modus_aktionen[Modus.ZEIGER].setChecked(True)

        self.aktion_oeffnen = QAction(symbol("ordner", farbe_name="text", farbe_an=None, groesse=16),
                                      tx("erfassung.aktion.oeffnen"), self)
        self.aktion_oeffnen.setShortcut(QKeySequence.Open)
        self.aktion_oeffnen.triggered.connect(self.bild_oeffnen_dialog)
        self.addAction(self.aktion_oeffnen)
        self.aktion_rueckgaengig = QAction(symbol("rueckgaengig", farbe_an=None, groesse=18),
                                           tx("erfassung.aktion.rueckgaengig"), self)
        self.aktion_rueckgaengig.setShortcut(QKeySequence.Undo)
        self.aktion_rueckgaengig.setToolTip(tx("erfassung.aktion.rueckgaengig_tipp"))
        self.aktion_rueckgaengig.setEnabled(False)
        self.aktion_rueckgaengig.triggered.connect(self.rueckgaengig)
        self.aktion_wiederholen = QAction(symbol("wiederholen", farbe_an=None, groesse=18),
                                          tx("erfassung.aktion.wiederholen"), self)
        self.aktion_wiederholen.setShortcut(QKeySequence.Redo)
        self.aktion_wiederholen.setToolTip(tx("erfassung.aktion.wiederholen_tipp"))
        self.aktion_wiederholen.setEnabled(False)
        self.aktion_wiederholen.triggered.connect(self.wiederholen)
        self.aktion_zuruecksetzen = QAction(tx("erfassung.aktion.zuruecksetzen"), self)
        self.aktion_zuruecksetzen.setToolTip(tx("erfassung.aktion.zuruecksetzen_tipp"))
        self.aktion_zuruecksetzen.triggered.connect(self.alles_zuruecksetzen)
        self.aktion_korrekturen_zeigen = QAction(symbol("auge", groesse=16), tx("erfassung.aktion.korrekturen"), self)
        self.aktion_korrekturen_zeigen.setCheckable(True)
        self.aktion_korrekturen_zeigen.setChecked(True)
        self.aktion_korrekturen_zeigen.setToolTip(tx("erfassung.aktion.korrekturen_tipp"))
        self.aktion_korrekturen_zeigen.toggled.connect(lambda _an: self._korrektur_overlay())
        self.aktion_erkennung = QAction(tx("erfassung.aktion.erkennung"), self)
        self.aktion_erkennung.setShortcut(QKeySequence("F5"))
        self.aktion_erkennung.triggered.connect(self.erkennung_starten)
        for aktion in (self.aktion_rueckgaengig, self.aktion_wiederholen, self.aktion_erkennung):
            self.addAction(aktion)
        self.aktion_bereich_erfassung = QAction(tx("erfassung.bereich.erfassung"), self)
        self.aktion_bereich_erfassung.setShortcut(QKeySequence("Ctrl+1"))
        self.aktion_bereich_erfassung.triggered.connect(lambda: self.bereich_setzen(BEREICH_ERFASSUNG))
        self.aktion_bereich_bibliothek = QAction(tx("erfassung.bereich.bibliotheken"), self)
        self.aktion_bereich_bibliothek.setShortcut(QKeySequence("Ctrl+2"))
        self.aktion_bereich_bibliothek.triggered.connect(lambda: self.bereich_setzen(BEREICH_BIBLIOTHEK))
        self.aktion_bereich_einsatz = QAction(tx("erfassung.bereich.einsatz"), self)
        self.aktion_bereich_einsatz.setShortcut(QKeySequence("Ctrl+3"))
        self.aktion_bereich_einsatz.triggered.connect(lambda: self.bereich_setzen(BEREICH_EINSATZ))
        self.aktion_bereich_schublade = QAction(tx("erfassung.bereich.schublade"), self)
        self.aktion_bereich_schublade.setShortcut(QKeySequence("Ctrl+4"))
        self.aktion_bereich_schublade.triggered.connect(lambda: self.bereich_setzen(BEREICH_SCHUBLADE))
        for aktion in (self.aktion_bereich_erfassung, self.aktion_bereich_bibliothek, self.aktion_bereich_einsatz,
                       self.aktion_bereich_schublade):
            self.addAction(aktion)

    @staticmethod
    def _werkzeugknopf(aktion: QAction, rolle: str, stil=Qt.ToolButtonIconOnly) -> QToolButton:
        knopf = QToolButton()
        knopf.setDefaultAction(aktion)
        knopf.setProperty("rolle", rolle)
        knopf.setToolButtonStyle(stil)
        knopf.setAutoRaise(True)
        return knopf

    def _kopfleiste(self) -> QWidget:
        """Kopf nach UI1: Logo und Schriftzug, Reiter 1 bis 4, Rückgängig, Wiederholen, Einstellungen. Bild öffnen,
        Datei-Info und Zurücksetzen stehen in der Aktionsleiste der Erfassung (UI2), Exportieren im Kopf entfällt."""
        kopf = QWidget()
        kopf.setObjectName("kopfleiste")
        kopf.setAttribute(Qt.WA_StyledBackground, True)
        kopf.setFixedHeight(56)
        zeile = QHBoxLayout(kopf)
        zeile.setContentsMargins(16, 0, 16, 0)
        zeile.setSpacing(16)
        marke = QHBoxLayout()
        marke.setSpacing(10)
        self.logo = logo = QLabel()
        logo.setObjectName("logo")
        logo.setFixedSize(28, 28)
        logo.setPixmap(logo_pixmap(28))                  # hell: passtscho-hell.svg (Block 120)
        logo.setAccessibleName("PasstScho")
        marke.addWidget(logo)
        try:                                             # „Wie Windows“ (Block 120); colorSchemeChanged ab Qt 6.5
            QGuiApplication.styleHints().colorSchemeChanged.connect(self._windows_farbschema)
        except AttributeError:
            pass
        schriftzug = QHBoxLayout()
        schriftzug.setSpacing(0)
        passt, scho = QLabel("Passt"), QLabel("Scho")
        passt.setObjectName("marke_passt")
        scho.setObjectName("marke_scho")
        schriftzug.addWidget(passt)
        schriftzug.addWidget(scho)
        marke.addLayout(schriftzug)
        zeile.addLayout(marke)
        zeile.addSpacing(12)                            # Entwurf: margin-right 12 px nach dem Schriftzug
        # Reiter der Arbeitsbereiche (S70) im Nav-Stil des Entwurfs; Ziffer als eigenes Label, der Knopftext bleibt
        # „Erfassung“ usw. Die Grundplatte gehört zum Bereich Schublade (Block 61).
        reiter = QWidget()
        reiter.setObjectName("bereichwahl")
        wahl = QHBoxLayout(reiter)
        wahl.setContentsMargins(0, 0, 0, 0)
        wahl.setSpacing(4)
        self.bereich_gruppe = QButtonGroup(self)
        self.bereich_gruppe.setExclusive(True)
        self.knopf_bereich_erfassung = QPushButton(tx("erfassung.bereich.erfassung"))
        self.knopf_bereich_erfassung.setToolTip(tx("erfassung.bereich.erfassung_tipp"))
        self.knopf_bereich_bibliothek = QPushButton(tx("erfassung.bereich.bibliotheken"))
        self.knopf_bereich_bibliothek.setToolTip(tx("erfassung.bereich.bibliotheken_tipp"))
        self.knopf_bereich_einsatz = QPushButton(tx("erfassung.bereich.einsatz"))
        self.knopf_bereich_einsatz.setToolTip(tx("erfassung.bereich.einsatz_tipp"))
        self.knopf_bereich_schublade = QPushButton(tx("erfassung.bereich.schublade"))
        self.knopf_bereich_schublade.setToolTip(tx("erfassung.bereich.schublade_tipp"))
        self.reiter_ziffern: dict[int, QLabel] = {}
        for bereich, knopf_ in ((BEREICH_ERFASSUNG, self.knopf_bereich_erfassung),
                                (BEREICH_BIBLIOTHEK, self.knopf_bereich_bibliothek),
                                (BEREICH_EINSATZ, self.knopf_bereich_einsatz),
                                (BEREICH_SCHUBLADE, self.knopf_bereich_schublade)):
            knopf_.setCheckable(True)
            knopf_.setProperty("rolle", "nav")
            knopf_.setAccessibleName(f"{bereich + 1} {knopf_.text()}")
            innen = QHBoxLayout(knopf_)
            innen.setContentsMargins(14, 0, 0, 0)
            ziffer = QLabel(str(bereich + 1))
            ziffer.setObjectName("navziffer")
            ziffer.setProperty("an", "false")
            ziffer.setAttribute(Qt.WA_TransparentForMouseEvents)
            innen.addWidget(ziffer)
            innen.addStretch(1)
            self.reiter_ziffern[bereich] = ziffer
            # gewählt ist der Text fett und breiter; die Breite dafür vorhalten, sonst rückt er in die Ziffer
            knopf_.ensurePolished()
            fett = QFont(knopf_.font())
            fett.setWeight(QFont.DemiBold)
            knopf_.setMinimumWidth(QFontMetrics(fett).horizontalAdvance(knopf_.text()) + 30 + 14 + 4)
            knopf_.toggled.connect(lambda an, z=ziffer: self._reiter_ziffer(z, an))
            self.bereich_gruppe.addButton(knopf_, bereich)
            wahl.addWidget(knopf_)
        self.knopf_bereich_erfassung.setChecked(True)
        self.bereich_gruppe.idClicked.connect(self.bereich_setzen)
        zeile.addWidget(reiter)
        zeile.addStretch(1)
        for aktion in (self.aktion_rueckgaengig, self.aktion_wiederholen):
            k = self._werkzeugknopf(aktion, "symbol")
            k.setAccessibleName(aktion.text())
            zeile.addWidget(k)
        self._kopf_trenner = trenner(senkrecht=True)
        zeile.addWidget(self._kopf_trenner)
        # Expertenmodus (Block 144): Schnellschalter neben dem Zahnrad, gleich wie Optionen › Allgemein, sofort gespeichert
        self.knopf_experte = Kippschalter(tx("erfassung.kopf.experte"))
        self.knopf_experte.setChecked(self.optionen.expertenmodus)
        self.knopf_experte.setToolTip(tx("erfassung.kopf.experte_tipp"))
        self.knopf_experte.setAccessibleName(tx("erfassung.kopf.experte_zugang"))
        self.knopf_experte.setFocusPolicy(Qt.TabFocus)
        self.knopf_experte.toggled.connect(self.expertenmodus_setzen)
        zeile.addWidget(self.knopf_experte)
        self.knopf_optionen = QToolButton()
        self.knopf_optionen.setIcon(symbol("einstellungen", farbe_an=None, groesse=18))
        self.knopf_optionen.setIconSize(QSize(18, 18))
        self.knopf_optionen.setToolTip(tx("erfassung.kopf.optionen_tipp"))
        self.knopf_optionen.setAccessibleName(tx("erfassung.kopf.optionen"))
        self.knopf_optionen.setProperty("rolle", "symbol")
        self.knopf_optionen.setAutoRaise(True)
        self.knopf_optionen.clicked.connect(lambda: self.optionen_oeffnen())
        zeile.addWidget(self.knopf_optionen)
        # fester „?“-Knopf (Block 133, S103): öffnet die Hilfe beim Kapitel der offenen Seite wie F1
        self.knopf_hilfe = QToolButton()
        self.knopf_hilfe.setIcon(symbol("hilfe", farbe_an=None, groesse=18))
        self.knopf_hilfe.setIconSize(QSize(18, 18))
        self.knopf_hilfe.setToolTip(tx("hilfe.knopf.tipp"))
        self.knopf_hilfe.setAccessibleName(tx("hilfe.knopf.name"))
        self.knopf_hilfe.setProperty("rolle", "symbol")
        self.knopf_hilfe.setAutoRaise(True)
        self.knopf_hilfe.clicked.connect(lambda: self.hilfe_oeffnen(gui_hilfe.ziel_fuer(self)))
        zeile.addWidget(self.knopf_hilfe)
        return kopf

    @staticmethod
    def _reiter_ziffer(ziffer: QLabel, an: bool) -> None:
        ziffer.setProperty("an", "true" if an else "false")
        neu_polieren(ziffer)

    def _aktionsleiste_erfassung(self) -> QWidget:
        """Aktionsleiste der Erfassung (UI2): Bild öffnen und Datei-Info links, Zurücksetzen rechts. Den Rest der
        Seite (Schritte als Karten, Fußleiste) baut Block 114."""
        leiste = Aktionsleiste()
        self.aktionsleiste_erfassung = leiste
        self.knopf_oeffnen = knopf(tx("erfassung.aktion.oeffnen"), "ordner")
        self.knopf_oeffnen.setToolTip(tx("erfassung.aktion.oeffnen_tipp"))
        self.knopf_oeffnen.clicked.connect(self.bild_oeffnen_dialog)
        leiste.links_hinzufuegen(self.knopf_oeffnen)
        self.label_datei = QLabel(tx("erfassung.kopf.kein_bild"))   # QLabel: test_neu_erfassen sucht nach dem Typ
        self.label_datei.setObjectName("label_datei")          # Tooltip ist der volle Pfad (Ausnahme in test_tooltips)
        self.label_datei.setProperty("rolle", "gedaempft")
        leiste.links_hinzufuegen(self.label_datei)
        self.aktion_zuruecksetzen.setIconText(tx("erfassung.aktion.alles_zuruecksetzen"))   # Text im Knopf wie im Entwurf
        self.knopf_alles_zuruecksetzen = self._werkzeugknopf(self.aktion_zuruecksetzen, "text", Qt.ToolButtonTextOnly)
        leiste.rechts_hinzufuegen(self.knopf_alles_zuruecksetzen)
        # alter Name aus dem Kopf (bis Block 112) für das UI-Inventar; der Knopf steht jetzt in der Aktionsleiste
        self._kopf_zuruecksetzen = self.knopf_alles_zuruecksetzen
        return leiste

    def _werkzeugleiste(self) -> QWidget:
        leiste = QWidget()
        leiste.setObjectName("werkzeugleiste")
        leiste.setAttribute(Qt.WA_StyledBackground, True)
        leiste.setFixedWidth(72)
        spalte = QVBoxLayout(leiste)
        spalte.setContentsMargins(8, 16, 8, 16)
        spalte.setSpacing(8)
        spalte.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.werkzeug_knoepfe: dict[Modus, QToolButton] = {}
        for modus, aktion in self.modus_aktionen.items():
            knopf = self._werkzeugknopf(aktion, "werkzeug", Qt.ToolButtonTextUnderIcon)
            knopf.setIconSize(QSize(20, 20))
            knopf.setFixedSize(56, 56)
            knopf.setAccessibleName(aktion.text())
            spalte.addWidget(knopf, 0, Qt.AlignHCenter)
            self.werkzeug_knoepfe[modus] = knopf
        # Expertenmodus (Block 144): Spiegeln/Symmetrie anlegen nur im Expertenmodus; der Knopf folgt seiner Aktion
        # nicht von selbst. Bestehende Spiegelungen bleiben als Vorschau sichtbar
        nur_experte(self.modus_aktionen[Modus.SYMMETRIE])
        nur_experte(self.werkzeug_knoepfe[Modus.SYMMETRIE])
        return leiste

    def _hilfekarten_erfassung(self) -> None:
        """Hilfe-Karten der Erfassung (UI9, Block 134 und 135). Zeilen im Inspektor: Karte links daneben; Knöpfe der
        Werkzeugleiste und die Pinselgröße über dem Bild: Karte rechts. Über einem angemeldeten, freigegebenen Widget
        kommt kein Tooltip (Block 126); gesperrt zeigt es den Grund (`_sperrgrund`). Ohne Karte bleiben Knöpfe, die
        ihr Tooltip ganz erklärt: Bild öffnen, Alles zurücksetzen, Zoom, Korrekturen anzeigen, Erkennen (F5), die
        Knöpfe in den schwebenden Hinweisen, die Werkzeugliste (Tooltips beschreiben dort das Objekt) und die
        Fußleiste (Übernehmen, Neuer Einsatz und Exportieren öffnen je einen Dialog). Ausnahme in der Werkzeugliste:
        die Zeile „+ Linienebene anlegen“ (Block 146)."""
        h = self.hilfekarte = HilfeKarte(self.inspektor_erfassung)
        for modus, schluessel in ((Modus.ZEIGER, "erfassung_zeiger"), (Modus.PINSEL, "erfassung_pinsel"),
                                  (Modus.MESSEN, "erfassung_messen"), (Modus.FEINSCHLIFF, "erfassung_feinschliff"),
                                  (Modus.SYMMETRIE, "erfassung_symmetrie")):
            h.anmelden(schluessel, self.werkzeug_knoepfe[modus], seite="rechts")
        h.anmelden("erfassung_pinselgroesse", self.feld_pinsel, seite="rechts")
        h.anmelden("erfassung_bezug", self.label_bezug, self.auswahl_referenz)
        h.anmelden("eigener_massstab", self.label_strecke_titel, self.feld_strecke_mm, self.knopf_strecke)
        h.anmelden("erfassung_sollmass", self.label_sollmass, self.feld_quadrat, self.knopf_quadrat)
        h.anmelden("erfassung_kontrolle", self.schalter_quadrat, self.rahmen_kontrolle)
        h.anmelden("erfassung_empfindlichkeit", self.regler_empfindlichkeit)
        h.anmelden("erfassung_luecken", self.feld_luecken)
        h.anmelden("erfassung_helligkeit", self.schalter_helligkeit, self.label_bereich, self.label_helligkeit,
                   self.knopf_pipette, self.bereichsleiste)
        h.anmelden("erfassung_innen", self.schalter_innen)
        h.anmelden("erfassung_uebertragen", self.knopf_uebertragen)
        h.anmelden("erfassung_umriss", self.feld_umriss)
        h.anmelden("erfassung_toleranz", self.feld_toleranz)
        h.anmelden("erfassung_offset", self.feld_offset)
        h.anmelden("erfassung_darstellung", self.segmente_darstellung)
        # gemalte Zeile „+ Linienebene anlegen“ in der Werkzeugkarte (Block 146), die übrige Karte behält ihre Tooltips
        liste = self.liste_werkzeuge
        h.anmelden_bereich("erfassung_linienebene", liste.viewport(), liste.anlegen_rechteck)

    @staticmethod
    def _sperrgrund(widget: QWidget, frei: bool, tipp: str, grund: str) -> None:
        """Freigeben oder sperren; gesperrt nennt der Tooltip den Grund statt der Erklärung (UI9, UI14)."""
        widget.setEnabled(frei)
        widget.setToolTip(tipp if frei else grund)

    def _bildflaeche(self) -> QWidget:
        self.bildflaeche = Bildflaeche(self.vorschau)

        self.hinweis_pinsel, zeile = schwebe_rahmen("hinweis")
        self.feld_pinsel = Regler(tx("erfassung.bild.pinselgroesse"), PINSEL_MIN_MM, PINSEL_MAX_MM, 0.1, 1,
                                  tx("erfassung.mm"), kompakt=True, hinweis=tx("erfassung.bild.pinselgroesse_tipp"))
        zeile.addWidget(self.feld_pinsel)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_pinsel)
        self.hinweis_messen, zeile = schwebe_rahmen("hinweis")
        text = QLabel(tx("erfassung.bild.messen"))
        text.setProperty("rolle", "hell")
        zeile.addWidget(text)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_messen)
        self.hinweis_bezug, zeile = schwebe_rahmen("hinweis")
        text = QLabel(tx("erfassung.bild.bezugsstrecke"))
        text.setProperty("rolle", "hell")
        zeile.addWidget(text)
        self.knopf_bezug_fertig = QPushButton(tx("erfassung.bild.bezugsstrecke_fertig"))
        self.knopf_bezug_fertig.setProperty("rolle", "akzent")
        self.knopf_bezug_fertig.setToolTip(tx("erfassung.bild.bezugsstrecke_fertig_tipp"))
        self.knopf_bezug_fertig.clicked.connect(lambda: self.modus_setzen(Modus.ZEIGER))
        zeile.addWidget(self.knopf_bezug_fertig)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_bezug)
        self.hinweis_pipette, zeile = schwebe_rahmen("hinweis")
        text = QLabel(tx("erfassung.bild.pipette"))
        text.setProperty("rolle", "hell")
        zeile.addWidget(text)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_pipette)
        self.hinweis_feinschliff, zeile = schwebe_rahmen("hinweis")
        self.label_feinschliff = QLabel()
        self.label_feinschliff.setProperty("rolle", "hell")
        zeile.addWidget(self.label_feinschliff)
        self.knopf_kontur_zuruecksetzen = QPushButton(tx("erfassung.bild.kontur_zuruecksetzen"))
        self.knopf_kontur_zuruecksetzen.setToolTip(tx("erfassung.bild.kontur_zuruecksetzen_tipp"))
        self.knopf_kontur_zuruecksetzen.clicked.connect(lambda: self.aktion_kontur_zuruecksetzen.trigger())
        self.knopf_feinschliff_fertig = QPushButton(tx("erfassung.bild.fertig"))
        self.knopf_feinschliff_fertig.setProperty("rolle", "akzent")
        self.knopf_feinschliff_fertig.setToolTip(tx("erfassung.bild.fertig_tipp"))
        self.knopf_feinschliff_fertig.clicked.connect(lambda: self.modus_setzen(Modus.ZEIGER))
        zeile.addWidget(self.knopf_kontur_zuruecksetzen)
        zeile.addWidget(self.knopf_feinschliff_fertig)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_feinschliff)
        # Symmetrie (Block 142): Stand am gewählten Werkzeug und „Fertig“
        self.hinweis_symmetrie, zeile = schwebe_rahmen("hinweis")
        self.label_symmetrie = QLabel()
        self.label_symmetrie.setProperty("rolle", "hell")
        zeile.addWidget(self.label_symmetrie)
        self.knopf_symmetrie_fertig = QPushButton(tx("erfassung.symmetrie.fertig"))
        self.knopf_symmetrie_fertig.setProperty("rolle", "akzent")
        self.knopf_symmetrie_fertig.setToolTip(tx("erfassung.symmetrie.fertig_tipp"))
        self.knopf_symmetrie_fertig.clicked.connect(lambda: self.modus_setzen(Modus.ZEIGER))
        zeile.addWidget(self.knopf_symmetrie_fertig)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_symmetrie)

        # Neu erfassen eines Bibliothekseintrags (S13): Ziel nennen, Abbrechen möglich
        self.hinweis_ersetzen, zeile = schwebe_rahmen("hinweis")
        self.label_ersetzen = QLabel()
        self.label_ersetzen.setProperty("rolle", "hell")
        zeile.addWidget(self.label_ersetzen)
        self.knopf_ersetzen_abbrechen = QPushButton(tx("erfassung.bild.ersetzen_abbrechen"))
        self.knopf_ersetzen_abbrechen.setToolTip(tx("erfassung.bild.ersetzen_abbrechen_tipp"))
        self.knopf_ersetzen_abbrechen.clicked.connect(self.neu_erfassen_abbrechen)
        zeile.addWidget(self.knopf_ersetzen_abbrechen)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_ersetzen)
        # Aufnahmehinweis beim ersten Foto (S3), nicht blockierend und abschaltbar
        self.hinweis_aufnahme, zeile = schwebe_rahmen("hinweis")
        self.hinweis_aufnahme.layout().setContentsMargins(14, 8, 14, 8)
        text = QLabel(tx("erfassung.aufnahmehinweis"))
        text.setProperty("rolle", "hell")
        zeile.addWidget(text)
        self.knopf_aufnahme_aus = QPushButton(tx("erfassung.bild.aufnahme_aus"))
        self.knopf_aufnahme_aus.clicked.connect(lambda: self.aufnahmehinweis_schliessen(dauerhaft=True))
        self.knopf_aufnahme_zu = QPushButton(tx("erfassung.bild.aufnahme_zu"))
        self.knopf_aufnahme_zu.clicked.connect(lambda: self.aufnahmehinweis_schliessen(dauerhaft=False))
        knoepfe = QVBoxLayout()                        # untereinander: passt so auch bei Mindestbreite (Block 124)
        knoepfe.setSpacing(6)
        knoepfe.addWidget(self.knopf_aufnahme_aus)
        knoepfe.addWidget(self.knopf_aufnahme_zu)
        zeile.addLayout(knoepfe)
        self.bildflaeche.hinweis_hinzufuegen(self.hinweis_aufnahme)

        leiste, zeile = schwebe_rahmen("schwebeleiste")
        self.knopf_verkleinern = QToolButton()
        self.knopf_verkleinern.setText("−")
        self.knopf_verkleinern.setAccessibleName(tx("erfassung.bild.verkleinern"))
        self.knopf_verkleinern.setToolTip(tx("erfassung.bild.verkleinern_tipp"))
        self.knopf_zoom = QToolButton()
        self.knopf_zoom.setText(tx("erfassung.bild.zoom", prozent=100))
        self.knopf_zoom.setToolTip(tx("erfassung.bild.zoom_tipp"))
        self.knopf_vergroessern = QToolButton()
        self.knopf_vergroessern.setText("+")
        self.knopf_vergroessern.setAccessibleName(tx("erfassung.bild.vergroessern"))
        self.knopf_vergroessern.setToolTip(tx("erfassung.bild.vergroessern_tipp"))
        self.knopf_verkleinern.setProperty("rolle", "zoom")
        self.knopf_vergroessern.setProperty("rolle", "zoom")
        self.knopf_zoom.setProperty("rolle", "zoomwert")
        self.knopf_verkleinern.clicked.connect(lambda: self.vorschau.zoomen(0.8))
        self.knopf_vergroessern.clicked.connect(lambda: self.vorschau.zoomen(1.25))
        self.knopf_zoom.clicked.connect(self.vorschau.einpassen)
        self.vorschau.zoomGeaendert.connect(lambda m: self.knopf_zoom.setText(tx("erfassung.bild.zoom",
                                                                                 prozent=f"{m * 100:.0f}")))
        for knopf in (self.knopf_verkleinern, self.knopf_zoom, self.knopf_vergroessern):
            zeile.addWidget(knopf)
        zeile.addWidget(trenner(senkrecht=True))
        self.knopf_korrekturen = self._werkzeugknopf(self.aktion_korrekturen_zeigen, "schwebe",
                                                     Qt.ToolButtonTextBesideIcon)
        zeile.addWidget(self.knopf_korrekturen)
        self.bildflaeche.unten_setzen(leiste)
        self._zoomleiste = leiste
        # Startzustand ohne Bild (UI6): Öffnen-Fläche mit Ziehen und Ablegen über der ganzen Bildfläche
        self.startflaeche = Startflaeche(self.bildflaeche)
        self.ablageflaeche = self.startflaeche.rahmen
        self.knopf_ablage_oeffnen = self.startflaeche.knopf_oeffnen
        self.knopf_ablage_oeffnen.clicked.connect(self.bild_oeffnen_dialog)
        # verzögert: der Explorer soll nicht warten, bis das Bild geladen ist (oder eine Fehlermeldung steht)
        self.startflaeche.bild_abgelegt.connect(self.bild_laden, Qt.QueuedConnection)
        self.startflaeche.hilfe_angefordert.connect(self.hilfe_oeffnen)
        return self.bildflaeche

    @staticmethod
    def _beschriftet(text: str, feld: QWidget) -> QVBoxLayout:
        """Beschriftung über einem Feld (Entwurf: Label 13 px, 6 px Abstand)."""
        spalte = QVBoxLayout()
        spalte.setSpacing(6)
        label = QLabel(text)
        label.setProperty("rolle", "hell")
        label.setBuddy(feld)
        spalte.addWidget(label)
        spalte.addWidget(feld)
        return spalte

    def modus_setzen(self, modus: Modus) -> None:
        war_feinschliff = self.vorschau.modus is Modus.FEINSCHLIFF
        war_symmetrie = self.vorschau.modus is Modus.SYMMETRIE
        if war_symmetrie:
            self.symmetrie_beenden()
        self.vorschau.modus_setzen(modus)
        if getattr(self, "_bezug_gewaehlt", None) is not None:
            self.bezug_waehlen(None)                    # Pfeiltasten schieben nur nach einem Klick im selben Modus
        if modus in self.modus_aktionen:
            self.modus_aktionen[modus].setChecked(True)
        elif modus is Modus.BEZUGSSTRECKE:
            self.modus_aktionen[Modus.MESSEN].setChecked(True)    # das Messwerkzeug im Modus Bezugsstrecke (F60)
        elif self.modus_gruppe.checkedAction() is not None:
            self.modus_gruppe.checkedAction().setChecked(False)
        self.knopf_pipette.blockSignals(True)
        self.knopf_pipette.setChecked(modus is Modus.HELLIGKEIT)
        self.knopf_pipette.blockSignals(False)
        # Pinselgröße nur beim Pinsel, Messhinweis nur beim Messen (Entwurf)
        self.hinweis_pinsel.setVisible(modus is Modus.PINSEL)
        self.hinweis_messen.setVisible(modus is Modus.MESSEN)
        self.hinweis_pipette.setVisible(modus is Modus.HELLIGKEIT)
        self.hinweis_feinschliff.setVisible(modus is Modus.FEINSCHLIFF)
        self.hinweis_bezug.setVisible(modus is Modus.BEZUGSSTRECKE)
        self.hinweis_symmetrie.setVisible(modus is Modus.SYMMETRIE)
        if hasattr(self, "knopf_strecke"):
            self.knopf_strecke.blockSignals(True)
            self.knopf_strecke.setChecked(modus is Modus.BEZUGSSTRECKE)
            self.knopf_strecke.blockSignals(False)
        self._feinschliff_leiste()
        self.bildflaeche.anordnen()
        hinweise = {
            Modus.ZEIGER: tx("erfassung.modus.status.zeiger"),
            Modus.PINSEL: tx("erfassung.modus.status.pinsel"),
            Modus.MESSEN: tx("erfassung.modus.status.messen"),
            Modus.HELLIGKEIT: tx("erfassung.modus.status.pipette"),
            Modus.FEINSCHLIFF: tx("erfassung.modus.status.feinschliff"),
            Modus.BEZUGSSTRECKE: tx("erfassung.modus.status.bezugsstrecke"),
            Modus.SYMMETRIE: tx("erfassung.symmetrie.status_modus"),
        }
        self.statusBar().melden(BEREICH_ERFASSUNG, hinweise[modus])     # nur der Hinweis der Erfassung (UI4)
        if modus is Modus.FEINSCHLIFF:
            self._feinschliff_beginnen()
        elif modus is Modus.SYMMETRIE:
            self.symmetrie_beginnen()
        elif war_feinschliff or war_symmetrie:
            self._anzeige_aktualisieren()           # Marker und Achsgriffe weg

    def strich_radius_mm(self, art: Strich) -> float:
        """Radius eines Strichs in der Vorschau: Pinselradius, bei der Pipette mindestens 1 mm."""
        if art is Strich.HELLIGKEIT:
            return max(PIPETTE_RADIUS_MIN_MM, self.einst.pinsel_mm)
        return self.einst.pinsel_mm

    # Aufbau des rechten Panels: Akkordeon mit drei Schritten, Werkzeugliste, Export-Leiste

    def _seitenleiste(self) -> QWidget:
        """Inspektor der Erfassung (Block 114, UI6): Schritte Maßstab, Erkennung und Kontur als Karten, von denen nur
        eine offen ist; darunter Warnungen und die Werkzeugkarten. Unten fest die Fußleiste mit der Hauptaktion."""
        self.inspektor_erfassung = insp = Inspektor()
        spalte = insp.inhalt_layout
        spalte.setSpacing(10)
        self._abschnitte_sperre = False
        self._start_offen = True            # ohne Bild ist „Maßstab“ offen, das wird nicht gemerkt
        offen = self._gemerkter_schritt()

        # 1. Maßstab
        self.gruppe_massstab = abschnitt = Abschnitt(1, tx("erfassung.massstab.titel"), True)
        box = abschnitt.inhalt_layout
        self.auswahl_referenz = QComboBox()
        for referenz in Referenz:
            self.auswahl_referenz.addItem(referenz_text(referenz), referenz)
        self.auswahl_referenz.setToolTip(tx("erfassung.massstab.referenz_tipp"))
        zeile_bezug = self._beschriftet(tx("erfassung.massstab.bezug"), self.auswahl_referenz)
        self.label_bezug = zeile_bezug.itemAt(0).widget()
        box.addLayout(zeile_bezug)
        # Eigener Maßstab (F60): Länge der Strecke, Knopf zum Ziehen, Zustand mit Unsicherheit, Hinweis „senkrecht“
        self.rahmen_strecke = QWidget()
        spalte_strecke = QVBoxLayout(self.rahmen_strecke)
        spalte_strecke.setContentsMargins(0, 0, 0, 0)
        spalte_strecke.setSpacing(8)
        self.feld_strecke_mm = QDoubleSpinBox()
        self.feld_strecke_mm.setRange(0.0, 5000.0)
        self.feld_strecke_mm.setDecimals(2)
        self.feld_strecke_mm.setSuffix(tx("erfassung.mm"))
        self.feld_strecke_mm.setSpecialValueText("–")         # 0: Länge fehlt noch
        self.feld_strecke_mm.setKeyboardTracking(False)        # erst Enter, Fokuswechsel oder Pfeile übernehmen
        self.feld_strecke_mm.setToolTip(tx("erfassung.massstab.strecke_laenge_tipp"))
        self.feld_strecke_mm.valueChanged.connect(self._strecke_mm_geaendert)
        self.knopf_strecke = QPushButton(tx("erfassung.massstab.strecke_ziehen"))
        self.knopf_strecke.setCheckable(True)
        self.knopf_strecke.setProperty("rolle", "randlos")
        self.knopf_strecke.setToolTip(tx("erfassung.massstab.strecke_ziehen_tipp"))
        self.knopf_strecke.toggled.connect(
            lambda an: self.modus_setzen(Modus.BEZUGSSTRECKE if an else Modus.ZEIGER))
        zeile = QHBoxLayout()
        zeile.setSpacing(10)
        self._zeile_strecke = self._beschriftet(tx("erfassung.massstab.strecke_laenge"), self.feld_strecke_mm)
        self.label_strecke_titel = self._zeile_strecke.itemAt(0).widget()
        zeile.addLayout(self._zeile_strecke, 1)
        zeile.addWidget(self.knopf_strecke, 0, Qt.AlignBottom)
        spalte_strecke.addLayout(zeile)
        self.label_strecke = QLabel("–")
        self.label_strecke.setProperty("rolle", "warnung")
        self.label_strecke.setWordWrap(True)
        spalte_strecke.addWidget(self.label_strecke)
        self.label_strecke_hinweis = QLabel(tx("erfassung.massstab.senkrecht"))
        self.label_strecke_hinweis.setProperty("rolle", "gedaempft")
        self.label_strecke_hinweis.setWordWrap(True)
        spalte_strecke.addWidget(self.label_strecke_hinweis)
        box.addWidget(self.rahmen_strecke)
        self.feld_quadrat = QDoubleSpinBox()
        self.feld_quadrat.setRange(10.0, 200.0)
        self.feld_quadrat.setDecimals(2)
        self.feld_quadrat.setSuffix(tx("erfassung.mm"))
        self.feld_quadrat.setKeyboardTracking(False)        # erst Enter, Fokuswechsel oder Pfeile übernehmen
        self.feld_quadrat.setToolTip(tx("erfassung.massstab.sollmass_tipp"))
        self.knopf_quadrat = QPushButton(tx("erfassung.massstab.neu_waehlen"))
        self.knopf_quadrat.setCheckable(True)
        self.knopf_quadrat.setProperty("rolle", "randlos")
        self.knopf_quadrat.setToolTip(tx("erfassung.massstab.neu_waehlen_tipp"))
        self.knopf_quadrat.toggled.connect(self._quadrat_wahl_umschalten)
        zeile = QHBoxLayout()
        zeile.setSpacing(10)
        zeile_soll = self._beschriftet(tx("erfassung.massstab.sollmass"), self.feld_quadrat)
        self.label_sollmass = zeile_soll.itemAt(0).widget()
        zeile.addLayout(zeile_soll, 1)
        zeile.addWidget(self.knopf_quadrat, 0, Qt.AlignBottom)
        box.addLayout(zeile)
        self.schalter_quadrat = QCheckBox(tx("erfassung.massstab.kontrolle"))
        self.schalter_quadrat.setToolTip(tx("erfassung.massstab.kontrolle_tipp"))
        box.addWidget(self.schalter_quadrat)
        self.rahmen_kontrolle = kontrolle = QFrame()
        kontrolle.setObjectName("kontrollzeile")
        zeile = QHBoxLayout(kontrolle)
        zeile.setContentsMargins(12, 10, 12, 10)
        label = QLabel(tx("erfassung.massstab.kontrollmessung"))
        label.setProperty("rolle", "hell")
        self.label_quadrat = QLabel("–")
        self.label_quadrat.setProperty("rolle", "wert")
        zeile.addWidget(label)
        zeile.addStretch(1)
        zeile.addWidget(self.label_quadrat)
        box.addWidget(kontrolle)
        self.label_entzerrung = QLabel("–")
        self.label_entzerrung.setProperty("rolle", "gedaempft")
        self.label_entzerrung.setWordWrap(True)
        box.addWidget(self.label_entzerrung)
        spalte.addWidget(abschnitt)

        # 2. Erkennung
        self.gruppe_erkennung = abschnitt = Abschnitt(2, tx("erfassung.erkennung.titel"), False)
        box = abschnitt.inhalt_layout
        box.setSpacing(14)
        self.regler_empfindlichkeit = Regler(
            tx("erfassung.erkennung.empfindlichkeit"), 0, 100, 1, 0, tx("erfassung.prozent"),
            hinweis=tx("erfassung.erkennung.empfindlichkeit_tipp"))
        box.addWidget(self.regler_empfindlichkeit)
        self.knopf_erkennung = QPushButton(tx("erfassung.erkennung.erkennen"))
        self.knopf_erkennung.setToolTip(tx("erfassung.erkennung.erkennen_tipp"))
        self.knopf_erkennung.setEnabled(False)
        self.knopf_erkennung.clicked.connect(self.erkennung_starten)
        box.addWidget(self.knopf_erkennung)

        # Erweiterte Einstellungen: eingeklappte Gruppe mit Kurztext (UI6). Der alte Schlüssel erweitert_offen
        # (bis Block 113) gilt einmal als Anfangszustand.
        alt_offen = bool(self.extra.pop("erweitert_offen", False))
        self.gruppe_erweitert = Gruppe(tx("erfassung.erkennung.erweitert"), tx("erfassung.erkennung.erweitert_info"), alt_offen,
                                       schluessel="erfassung.erweitert")
        self._erweitert_kurz()                                     # einfacher Modus: nur „Lücken“ (Block 144)
        self.knopf_erweitert = self.gruppe_erweitert.kopf          # Name bis Block 113, Klick klappt
        self.rahmen_erweitert = self.gruppe_erweitert.inhalt
        erw = self.gruppe_erweitert.inhalt_layout
        erw.setSpacing(14)
        self.feld_luecken = Regler(
            tx("erfassung.erkennung.luecken"), 0.0, 10.0, 0.1, 1, tx("erfassung.mm"), null_text=tx("erfassung.aus"),
            hinweis=tx("erfassung.erkennung.luecken_tipp"))
        erw.addWidget(self.feld_luecken)
        # Helligkeitsbereich samt Bereich und Pipette und „Innenkonturen ausgeben“ nur im Expertenmodus (Block 144)
        self.rahmen_helligkeit_innen = QWidget()
        hell = QVBoxLayout(self.rahmen_helligkeit_innen)
        hell.setContentsMargins(0, 0, 0, 0)
        hell.setSpacing(14)
        erw.addWidget(self.rahmen_helligkeit_innen)
        self.schalter_helligkeit = QCheckBox(tx("erfassung.erkennung.helligkeit"))
        self.schalter_helligkeit.setToolTip(tx("erfassung.erkennung.helligkeit_tipp"))
        hell.addWidget(self.schalter_helligkeit)
        self.label_helligkeit = QLabel(tx("erfassung.aus"))
        self.label_helligkeit.setProperty("rolle", "wert")
        self.knopf_pipette = QPushButton(symbol("pipette", groesse=14), tx("erfassung.erkennung.pipette"))
        self.knopf_pipette.setCheckable(True)
        self.knopf_pipette.setProperty("rolle", "karte_klein")
        self.knopf_pipette.setToolTip(tx("erfassung.erkennung.pipette_tipp"))
        zeile = QHBoxLayout()
        zeile.setSpacing(8)
        self.label_bereich = label = QLabel(tx("erfassung.erkennung.bereich"))
        label.setProperty("rolle", "hell")
        zeile.addWidget(label)
        zeile.addStretch(1)
        zeile.addWidget(self.label_helligkeit)
        zeile.addWidget(self.knopf_pipette)
        hell.addLayout(zeile)
        self.bereichsleiste = Helligkeitsbereich()
        self.bereichsleiste.setToolTip(tx("erfassung.erkennung.bereichsleiste_tipp"))
        self.bereichsleiste.setAccessibleName(tx("erfassung.erkennung.bereichsleiste_zugang"))
        hell.addWidget(self.bereichsleiste)
        self.schalter_innen = QCheckBox(tx("erfassung.erkennung.innen"))
        hell.addWidget(self.schalter_innen)
        nur_experte(self.rahmen_helligkeit_innen,
                    abweichend=lambda: self.schalter_helligkeit.isChecked() or self.schalter_innen.isChecked())
        self.knopf_uebertragen = QPushButton(tx("erfassung.erkennung.uebertragen"))
        self.knopf_uebertragen.setProperty("rolle", "karte_klein")
        self._sperrgrund(self.knopf_uebertragen, False, tx("erfassung.erkennung.uebertragen_tipp"),
                         tx("erfassung.erkennung.uebertragen_zu_wenige"))
        self.knopf_uebertragen.clicked.connect(lambda: self.aktion_uebertragen.trigger())
        erw.addWidget(self.knopf_uebertragen)
        box.addWidget(self.gruppe_erweitert)
        spalte.addWidget(abschnitt)

        # 3. Kontur
        self.gruppe_kontur = abschnitt = Abschnitt(3, tx("erfassung.kontur.titel"), False)
        box = abschnitt.inhalt_layout
        box.setSpacing(14)
        self.feld_umriss = Regler(
            tx("erfassung.kontur.umriss"), 0.0, UMRISS_MAX_MM, 0.5, 1, tx("erfassung.mm"), null_text=tx("erfassung.aus"),
            max_text=tx("erfassung.kontur.gummiband"), hinweis=tx("erfassung.kontur.umriss_tipp"))
        box.addWidget(self.feld_umriss)
        self.feld_toleranz = Regler(
            tx("erfassung.kontur.toleranz"), TOLERANZ_MIN_MM, TOLERANZ_MAX_MM, 0.01, 2, tx("erfassung.mm"),
            hinweis=tx("erfassung.kontur.toleranz_tipp"))
        box.addWidget(self.feld_toleranz)
        self.feld_offset = Regler(
            tx("erfassung.kontur.offset"), 0.0, OFFSET_MAX_MM, 0.05, 2, tx("erfassung.mm"),
            hinweis=tx("erfassung.kontur.offset_tipp"))
        box.addWidget(self.feld_offset)
        self.segmente_darstellung = segmente = QFrame()
        segmente.setObjectName("segmente")
        segmente.setToolTip(tx("erfassung.kontur.darstellung_tipp"))
        segmente.setAccessibleName(tx("erfassung.kontur.darstellung"))
        zeile = QHBoxLayout(segmente)
        zeile.setContentsMargins(4, 4, 4, 4)
        zeile.setSpacing(4)
        self.radio_polygon = QPushButton(tx("erfassung.kontur.polygon"))
        self.radio_polygon.setToolTip(tx("erfassung.kontur.polygon_tipp"))
        self.radio_geometrie = QPushButton(tx("erfassung.kontur.geometrie"))
        self.radio_geometrie.setToolTip(tx("erfassung.kontur.geometrie_tipp"))
        self.gruppe_darstellung = QButtonGroup(self)
        for knopf_ in (self.radio_polygon, self.radio_geometrie):
            knopf_.setCheckable(True)
            knopf_.setProperty("rolle", "segment")
            self.gruppe_darstellung.addButton(knopf_)
            zeile.addWidget(knopf_, 1)
        # Darstellung Polygon/Geometrie nur im Expertenmodus (Block 144); der Wert wirkt weiter
        self.zeile_darstellung = huelle(segmente)
        box.addWidget(self.zeile_darstellung)
        nur_experte(self.zeile_darstellung, abweichend=lambda: not self.radio_geometrie.isChecked())
        spalte.addWidget(abschnitt)
        self.abschnitte = (self.gruppe_massstab, self.gruppe_erkennung, self.gruppe_kontur)
        for a in self.abschnitte:
            a.umgeschaltet.connect(lambda auf, a=a: self._abschnitt_umgeschaltet(a, auf))
            # Titel in voller Länge, die Zusammenfassung nimmt den Rest und kürzt sich (statt 3 : 2)
            zeile = a.kopf.layout()
            zeile.setStretchFactor(a.label_titel, 0)
            zeile.setStretchFactor(a.label_info, 1)
        # Block 144: Kennzeichnung „gilt für: Linie“ im Kopf von ② und ③, nur bei gewählter Linienebene
        self.label_gilt_erkennung, self.label_gilt_kontur = gilt = (QLabel(tx("erfassung.ebene.gilt_linie")),
                                                                     QLabel(tx("erfassung.ebene.gilt_linie")))
        for a, label in zip((self.gruppe_erkennung, self.gruppe_kontur), gilt):
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
            label.setWordWrap(False)
            label.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)     # nie umbrechen, der Titel kürzt sich
            label.setToolTip(tx("erfassung.ebene.gilt_linie_tipp"))
            a.kopf.layout().insertWidget(a.kopf.layout().indexOf(a.label_info), label)
            label.hide()
        self._gemerkter_index = offen

        # Warnungen
        self.rahmen_warnungen = QFrame()
        self.rahmen_warnungen.setObjectName("warnungen")
        zeile = QHBoxLayout(self.rahmen_warnungen)
        zeile.setContentsMargins(12, 10, 12, 10)
        self.label_warnungen = QLabel("")
        self.label_warnungen.setWordWrap(True)
        self.label_warnungen.setProperty("rolle", "warnung")
        self.label_warnungen.linkActivated.connect(
            lambda ziel: self.verwaiste_linien_entfernen() if ziel == LINK_VERWAIST else None)
        zeile.addWidget(self.label_warnungen)
        self.rahmen_warnungen.hide()
        spalte.addWidget(self.rahmen_warnungen)

        # Werkzeuge im Bild: Karten mit Haken, abgewählte gedimmt mit „nicht im Export“
        spalte.addSpacing(6)
        zeile = QHBoxLayout()
        zeile.setContentsMargins(2, 0, 2, 0)
        titel = QLabel(tx("erfassung.liste.titel"))
        titel.setProperty("rolle", "ueberschrift")
        self.label_anzahl = QLabel("")
        self.label_anzahl.setProperty("rolle", "gedaempft")
        zeile.addWidget(titel)
        zeile.addStretch(1)
        zeile.addWidget(self.label_anzahl)
        spalte.addLayout(zeile)
        self.label_liste_leer = QLabel(tx("erfassung.liste.leer"))
        self.label_liste_leer.setProperty("rolle", "gedaempft")
        self.label_liste_leer.setWordWrap(True)
        spalte.addWidget(self.label_liste_leer)
        self.liste_werkzeuge = ErfassungsListe()
        self.liste_werkzeuge.itemChanged.connect(self._listenhaken_geaendert)
        self.liste_werkzeuge.currentRowChanged.connect(self._listenauswahl_geaendert)
        # Rechtsklickmenü der Werkzeugliste (S88): wählt das Werkzeug, dann seine Aktionen (`werkzeug_menue`)
        self.liste_werkzeuge.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste_werkzeuge.customContextMenuRequested.connect(self._listenmenue)
        self.liste_werkzeuge.ebene_geklickt.connect(self._ebenenzeile_geklickt)
        self.menue_abfrage = None       # Texte -> gewählter Text oder None; None zeigt das echte Menü, für Tests
        self.aktion_umbenennen = QAction(tx("erfassung.liste.umbenennen"), self.liste_werkzeuge)
        self.aktion_umbenennen.setShortcut(QKeySequence(Qt.Key_F2))
        self.aktion_umbenennen.setShortcutContext(Qt.WidgetShortcut)
        self.aktion_umbenennen.triggered.connect(self._umbenennen_beginnen)
        self.liste_werkzeuge.addAction(self.aktion_umbenennen)
        self.aktion_im_export = km.aktion(self, tx("erfassung.liste.exportieren"), lambda: self.auswahl is not None
                                          and self.werkzeug_umschalten(self.auswahl),
                                          tipp=tx("erfassung.liste.exportieren_tipp"))
        self.aktion_im_export.setCheckable(True)
        self.aktion_uebernehmen = km.aktion(self, tx("erfassung.fuss.bibliothek"), self.in_bibliothek_dialog)
        self.aktion_uebertragen = km.aktion(self, tx("erfassung.erkennung.uebertragen"), self.auf_alle_uebertragen)
        self.aktion_kontur_zuruecksetzen = km.aktion(self, tx("erfassung.bild.kontur_zuruecksetzen"),
                                                     self.feinschliff_zuruecksetzen)
        # Symmetrie (Block 142): im Rechtsklick des Werkzeugs und in der Seitenleiste
        self.aktion_seite_tauschen = km.aktion(self, tx("erfassung.symmetrie.seite_tauschen"), self.seite_tauschen,
                                               tipp=tx("erfassung.symmetrie.seite_tauschen_tipp"))
        self.aktion_spiegelung_loesen = km.aktion(self, tx("erfassung.symmetrie.loesen"), self.spiegelung_loesen,
                                                  tipp=tx("erfassung.symmetrie.loesen_tipp"))
        # Linienebene (Block 144): im Rechtsklick der Werkzeugkarte, nur im Expertenmodus
        self.aktion_linie_anlegen = nur_experte(km.aktion(self, tx("erfassung.ebene.anlegen_aktion"),
                                                          lambda: self.linienebene_anlegen(),
                                                          tipp=tx("erfassung.ebene.anlegen_tipp")))
        self.aktion_linie_entfernen = nur_experte(km.aktion(self, tx("erfassung.ebene.entfernen"),
                                                            lambda: self.linienebene_entfernen(),
                                                            tipp=tx("erfassung.ebene.entfernen_tipp")))
        self.aktion_linie_verwaist = km.aktion(self, tx("erfassung.ebene.verwaist_entfernen"),
                                               lambda: self.verwaiste_linien_entfernen(),
                                               tipp=tx("erfassung.ebene.verwaist_entfernen_tipp"))
        # Rechtsklick auf eine Messstrecke (F53, F60)
        self.aktion_als_bezug = km.aktion(self, tx("erfassung.messung.als_bezug"), self.als_bezugsstrecke_verwenden)
        self.aktion_messung_entfernen = km.aktion(self, tx("erfassung.messung.entfernen"), self._menue_messung_entfernen)
        # Namensfeld in der gewählten Karte (Entwurf); ohne Werkzeuge ist der Rahmen ausgeblendet und der
        # Leerhinweis steht da.
        self.rahmen_karten = QWidget()
        namen = QVBoxLayout(self.rahmen_karten)
        namen.setContentsMargins(0, 0, 0, 0)
        namen.setSpacing(0)
        namen.addWidget(self.liste_werkzeuge)
        self.feld_werkzeugname = QLineEdit()
        self.feld_werkzeugname.setAccessibleName(tx("erfassung.liste.name_zugang"))
        self.feld_werkzeugname.setToolTip(tx("erfassung.liste.name_tipp"))
        self.feld_werkzeugname.setEnabled(False)
        self.feld_werkzeugname.editingFinished.connect(self._werkzeugname_fertig)
        self.liste_werkzeuge.feld_setzen(self.feld_werkzeugname)
        spalte.addWidget(self.rahmen_karten)
        self.rahmen_karten.hide()
        # Symmetrie des gewählten Werkzeugs (Block 142): nur sichtbar, wenn es eine Achse hat
        self.rahmen_symmetrie = QFrame()
        self.rahmen_symmetrie.setObjectName("symmetrie")
        sym_spalte = QVBoxLayout(self.rahmen_symmetrie)
        sym_spalte.setContentsMargins(2, 4, 2, 0)
        sym_spalte.setSpacing(6)
        self.label_symmetrie_info = QLabel("")
        self.label_symmetrie_info.setProperty("rolle", "gedaempft")
        self.label_symmetrie_info.setWordWrap(True)
        sym_spalte.addWidget(self.label_symmetrie_info)
        sym_zeile = QHBoxLayout()
        sym_zeile.setSpacing(8)
        self.knopf_seite_tauschen = knopf(tx("erfassung.symmetrie.seite_tauschen"))
        self.knopf_seite_tauschen.setToolTip(tx("erfassung.symmetrie.seite_tauschen_tipp"))
        self.knopf_seite_tauschen.clicked.connect(lambda: self.aktion_seite_tauschen.trigger())
        self.knopf_spiegelung_loesen = knopf(tx("erfassung.symmetrie.loesen"))
        self.knopf_spiegelung_loesen.setToolTip(tx("erfassung.symmetrie.loesen_tipp"))
        self.knopf_spiegelung_loesen.clicked.connect(lambda: self.aktion_spiegelung_loesen.trigger())
        sym_zeile.addWidget(self.knopf_seite_tauschen, 1)
        sym_zeile.addWidget(self.knopf_spiegelung_loesen, 1)
        # „Seite tauschen“ und „Spiegelung lösen“ nur im Expertenmodus (Block 144); die Info bleibt
        self.zeile_symmetrie_knoepfe = huelle(sym_zeile)
        sym_spalte.addWidget(self.zeile_symmetrie_knoepfe)
        nur_experte(self.zeile_symmetrie_knoepfe)
        # im einfachen Modus statt der Knöpfe: „Gespiegelt · Bearbeiten im Expertenmodus“, Link schaltet ihn ein
        self.label_symmetrie_experte = ExpertenLink(tx("erfassung.symmetrie.experte_hinweis"),
                                                    tx("erfassung.symmetrie.experte_hinweis_tipp"))
        sym_spalte.addWidget(self.label_symmetrie_experte)
        self.label_symmetrie_experte.setVisible(not expertenmodus_aktiv())
        spalte.addWidget(self.rahmen_symmetrie)
        self.rahmen_symmetrie.hide()

        # Fußleiste (UI6): Hauptaktion, neuer Einsatz, Export als Datei
        self.knopf_bibliothek = hauptaktion(tx("erfassung.fuss.bibliothek"))
        self.knopf_bibliothek.setToolTip(tx("erfassung.fuss.bibliothek_tipp"))
        self.knopf_bibliothek.setEnabled(False)
        self.knopf_bibliothek.clicked.connect(lambda: self.aktion_uebernehmen.trigger())
        # lange Namen („Ersetzt …“) dürfen den Fuß nicht verbreitern; der Text wird gekürzt (Tooltip voll)
        self.knopf_bibliothek.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        insp.fuss_hinzufuegen(self.knopf_bibliothek)
        self.knopf_neuer_einsatz = knopf(tx("erfassung.fuss.neuer_einsatz"))
        self.knopf_neuer_einsatz.setToolTip(tx("erfassung.fuss.neuer_einsatz_tipp"))
        self.knopf_neuer_einsatz.setEnabled(False)
        self.knopf_neuer_einsatz.clicked.connect(lambda: self.einsatz_aus_erfassung())
        insp.fuss_hinzufuegen(self.knopf_neuer_einsatz)
        zeile = insp.fuss_zeile()
        label = QLabel(tx("erfassung.fuss.als_datei"))
        label.setProperty("rolle", "hell")
        label.setProperty("_schmal", True)
        zeile.addWidget(label)
        self.knopf_export = knopf(tx("erfassung.fuss.exportieren"), "export")
        self.knopf_export.setToolTip(tx("erfassung.fuss.exportieren_tipp"))
        self.knopf_export.setEnabled(False)
        self.knopf_export.clicked.connect(self.export_dialog)
        zeile.addWidget(self.knopf_export, 1)
        for w in (self.knopf_bibliothek, self.knopf_neuer_einsatz, self.knopf_export):
            w.setFocusPolicy(Qt.TabFocus)

        for feld in (self.feld_luecken, self.feld_umriss, self.feld_toleranz, self.feld_offset):
            feld.valueChanged.connect(self._regler_geaendert)
        self.feld_quadrat.valueChanged.connect(self._sollmass_geaendert)
        self.regler_empfindlichkeit.valueChanged.connect(self._regler_geaendert)
        for schalter in (self.schalter_innen, self.schalter_helligkeit, self.radio_polygon, self.radio_geometrie):
            schalter.toggled.connect(self._regler_geaendert)
        self.bereichsleiste.bereichGeaendert.connect(self._helligkeitsbereich_gezogen)
        self.knopf_pipette.toggled.connect(self._pipette_umgeschaltet)
        self.feld_pinsel.valueChanged.connect(self._exportschalter_geaendert)
        self.auswahl_referenz.currentIndexChanged.connect(self._entzerrung_umgeschaltet)
        self.schalter_quadrat.toggled.connect(self._quadrat_verwenden_umgeschaltet)
        self._schritte_anpassen()
        return insp

    def _erweitert_umschalten(self, offen: bool) -> None:
        """„Erweiterte Einstellungen“ auf- oder zuklappen (Name bis Block 113)."""
        self.gruppe_erweitert.setAufgeklappt(offen)

    def _gemerkter_schritt(self) -> int | None:
        """Index des zuletzt offenen Schritts aus `abschnitte_offen` (Liste mit drei Wahrheitswerten). Ältere
        Stände mit mehreren offenen Schritten: Erkennung, wenn sie dabei ist, sonst der erste."""
        offen = self.extra.get("abschnitte_offen")
        if not (isinstance(offen, list) and len(offen) == 3):
            return 1
        auf = [i for i, o in enumerate(offen) if o is True]
        if not auf:
            return None
        return 1 if 1 in auf else auf[0]

    def _abschnitt_umgeschaltet(self, abschnitt: Abschnitt, offen: bool) -> None:
        """Immer nur ein Schritt offen (UI6): Öffnen klappt die anderen zu. Gemerkt wird erst mit Bild."""
        if self._abschnitte_sperre:
            return
        self._abschnitte_sperre = True
        try:
            if offen:
                for a in self.abschnitte:
                    if a is not abschnitt and a.aufgeklappt:
                        a.setAufgeklappt(False)
        finally:
            self._abschnitte_sperre = False
        if not self._start_offen:
            self._abschnitte_merken()

    def _schritt_oeffnen(self, index: int | None) -> None:
        """Einen Schritt öffnen und die anderen schließen (None: alle zu), ohne zu merken."""
        self._abschnitte_sperre = True
        try:
            for i, a in enumerate(self.abschnitte):
                a.setAufgeklappt(i == index)
        finally:
            self._abschnitte_sperre = False

    def _schritte_anpassen(self) -> None:
        """Startzustand ohne Bild (UI6): „Maßstab“ offen, damit der Bezug vorab wählbar ist; Erkennung und Kontur
        gesperrt mit „nach dem Öffnen“. Mit dem ersten Bild gilt wieder der gemerkte Schritt."""
        ohne_bild = self.vorbereitet is None
        for a in (self.gruppe_erkennung, self.gruppe_kontur):
            a.setEnabled(not ohne_bild)
            if ohne_bild:                           # Entwurf: gedimmt mit Deckkraft 0,5
                effekt = QGraphicsOpacityEffect(a)
                effekt.setOpacity(0.5)
                a.setGraphicsEffect(effekt)
            else:
                a.setGraphicsEffect(None)
        self.startflaeche.setVisible(ohne_bild)
        self._zoomleiste.setVisible(not ohne_bild)
        if ohne_bild:
            self.startflaeche.raise_()
            self._start_offen = True
            self._schritt_oeffnen(0)
        elif self._start_offen:
            self._start_offen = False
            self._schritt_oeffnen(self._gemerkter_index)
        self._zusammenfassungen()

    def _abschnitte_merken(self, *_args) -> None:
        self.extra["abschnitte_offen"] = [a.aufgeklappt for a in self.abschnitte]
        offen = [i for i, a in enumerate(self.abschnitte) if a.aufgeklappt]
        self._gemerkter_index = offen[0] if offen else None

    def _zusammenfassungen(self) -> None:
        """Kurzinfos in den Köpfen der drei Schritte; ein Schritt gilt als erledigt, wenn er passt."""
        v, e = self.vorbereitet, self.einst
        info = referenz_kurz(e.referenz)
        fertig = False
        if v is not None:
            q = v.quadrat
            fertig = (q is None or q.warnung(e.quadrat_soll_mm) is None) and not v.massstab_fehlt
            if q is not None:
                info = tx("erfassung.massstab.info", bezug=info, wert=zahl(q.kante_mm, 2))
            elif v.original is not None and v.strecke_mm:
                info = tx("erfassung.massstab.info", bezug=info, wert=zahl(v.strecke_mm, 2))
        self.gruppe_massstab.info_setzen(info)
        self.gruppe_massstab.fertig_setzen(fertig)
        anzahl = len(self.ergebnis.werkzeuge) if self.ergebnis is not None else 0
        grob = (tx("erfassung.erkennung.grob") if self.ergebnis is not None and self.ergebnis.stufe is Stufe.GROB
                else "")
        auto = ""
        if v is not None and v.empfindlichkeit_vorschlag is not None and abs(e.empfindlichkeit - v.empfindlichkeit_vorschlag) < 1e-9:
            auto = tx("erfassung.erkennung.automatisch", prozent=round(100 * v.empfindlichkeit_vorschlag))
        self.gruppe_erkennung.info_setzen(tx("erfassung.erkennung.info", n=anzahl, zusatz=grob + auto)
                                          if self.ergebnis is not None else "")
        self.gruppe_erkennung.fertig_setzen(anzahl > 0)
        darstellung = (tx("erfassung.kontur.geometrie") if self.radio_geometrie.isChecked()
                       else tx("erfassung.kontur.polygon"))
        self.gruppe_kontur.info_setzen(tx("erfassung.kontur.info", toleranz=zahl(self.feld_toleranz.value(), 2),
                                          darstellung=darstellung, umriss=self.feld_umriss.label_wert.text()))
        if v is None:                               # Startzustand (UI6)
            self.gruppe_massstab.info_setzen(tx("erfassung.massstab.info_vorab"))
            self.gruppe_erkennung.info_setzen(tx("erfassung.erkennung.info_nach"))
            self.gruppe_kontur.info_setzen(tx("erfassung.erkennung.info_nach"))
        experten_hinweise_aktualisieren()      # „● angepasst“ an ② Erweitert und ③ (Block 144)

    # Einstellungen <-> Regler

    # Die Regler in "Erkennung" und "Kontur" zeigen die Werte des gewählten Werkzeugs, sonst die
    # allgemeinen (F49). Ein Profil entsteht beim ersten Verstellen mit Auswahl.

    def _gewaehlte_kontur(self) -> np.ndarray | None:
        if self.ergebnis is None or self.auswahl is None or not 0 <= self.auswahl < len(self.ergebnis.werkzeuge):
            return None
        return self.ergebnis.werkzeuge[self.auswahl].werkzeug.aussen

    def _gewaehltes_profil(self) -> Profil | None:
        kontur = self._gewaehlte_kontur()
        if kontur is None or self.vorbereitet is None:
            return None
        return profil_fuer(self.vorbereitet.profile, kontur)

    # Linienebene (Block 144): Die Ebene wird jedes Mal über den Anker im Werkzeug der Tasche gesucht (wie das
    # Profil), nicht über das zwischengespeicherte Ergebnis.

    def linienebene_von(self, index: int | None) -> Linienebene | None:
        """Linienebene des Werkzeugs `index`, sonst None."""
        if (index is None or self.ergebnis is None or self.vorbereitet is None
                or not 0 <= index < len(self.ergebnis.werkzeuge)):
            return None
        return linie_fuer(self.vorbereitet.linien, self.ergebnis.werkzeuge[index].werkzeug.aussen)

    def linie_gewaehlt(self) -> bool:
        """Ist am gewählten Werkzeug die Ebene „Linie“ gewählt? Nur im Expertenmodus; im einfachen Modus gelten
        Regler, Pinsel und Feinschliff immer der Tasche."""
        return (self._ebene_linie and expertenmodus_aktiv() and self.auswahl is not None
                and self.linienebene_von(self.auswahl) is not None)

    def _gewaehlte_linienebene(self) -> Linienebene | None:
        return self.linienebene_von(self.auswahl) if self.linie_gewaehlt() else None

    def _aktive_korrektur(self):
        """Pinselstriche der gewählten Ebene: Linienkorrektur, wenn die Linie gewählt ist, sonst die der Tasche."""
        return self.vorbereitet.linienkorrektur() if self.linie_gewaehlt() else self.vorbereitet.korrektur

    def ebene_waehlen(self, index: int, linie: bool) -> bool:
        """Werkzeug `index` wählen und darin die Ebene Tasche (False) oder Linie (True). Die Linie nur im
        Expertenmodus und nur, wenn es sie gibt."""
        if self.ergebnis is None or not 0 <= index < len(self.ergebnis.werkzeuge):
            return False
        linie = bool(linie) and expertenmodus_aktiv() and self.linienebene_von(index) is not None
        if index != self.auswahl:
            self.werkzeug_auswaehlen(index, linie=linie)
        elif linie != self._ebene_linie:
            self.verlauf.abschliessen()             # ein Reglerzug gilt einer Ebene
            self._ebene_linie = linie
            self._sym_klick1 = None
            self._sym_vorschlag = None              # der Achsvorschlag gilt der Kontur der anderen Ebene
            self._regler_aus_einstellungen()
            self._anzeige_aktualisieren()
        return True

    def _wirksame(self) -> WerkzeugEinstellungen:
        """Die Regler, die in der Seitenleiste stehen: die der gewählten Linienebene, eigene des gewählten Werkzeugs
        oder die allgemeinen."""
        ebene = self._gewaehlte_linienebene()
        if ebene is not None:
            return replace(ebene.einstellungen)
        profil = self._gewaehltes_profil()
        return replace(profil.einstellungen) if profil is not None else WerkzeugEinstellungen.aus(self.einst)

    def _regler_aus_einstellungen(self) -> None:
        self._reglersperre = True
        e = self.einst
        self.auswahl_referenz.setCurrentIndex(self.auswahl_referenz.findData(e.referenz))
        self.schalter_quadrat.setChecked(e.quadrat_verwenden)
        self.feld_quadrat.setValue(e.quadrat_soll_mm)
        self._referenzfelder_anpassen()
        w = self._wirksame()
        self.regler_empfindlichkeit.setValue(w.empfindlichkeit * 100)
        self.feld_luecken.setValue(w.luecken_schliessen_mm)
        self.schalter_helligkeit.setChecked(w.helligkeit_an)
        self.bereichsleiste.bereich_setzen(w.helligkeit_von, w.helligkeit_bis, w.helligkeit_an)
        self._helligkeit_beschriften()
        self.schalter_innen.setChecked(w.innenkonturen)
        self.feld_umriss.setValue(w.umriss_schliessen_mm)
        self.feld_toleranz.setValue(w.toleranz_mm)
        self.feld_offset.setValue(w.offset_mm)
        self._offset_beschriften()
        (self.radio_geometrie if w.darstellung is Darstellung.GEOMETRIE else self.radio_polygon).setChecked(True)
        self.feld_pinsel.setValue(e.pinsel_mm)
        self._reglersperre = False
        self._gilt_anzeigen()
        self._exportknopf_anpassen()
        self._zusammenfassungen()

    def _einstellungen_aus_reglern(self) -> None:
        e = self.einst
        e.referenz = self.auswahl_referenz.currentData()
        e.quadrat_verwenden = self.schalter_quadrat.isChecked()
        e.quadrat_soll_mm = self.feld_quadrat.value()
        e.pinsel_mm = self.feld_pinsel.value()
        teil = WerkzeugEinstellungen(
            empfindlichkeit=self.regler_empfindlichkeit.value() / 100,
            luecken_schliessen_mm=self.feld_luecken.value(),
            helligkeit_an=self.schalter_helligkeit.isChecked(),
            helligkeit_von=self.bereichsleiste.bereich[0],
            helligkeit_bis=self.bereichsleiste.bereich[1],
            innenkonturen=self.schalter_innen.isChecked(),
            toleranz_mm=self.feld_toleranz.value(),
            umriss_schliessen_mm=self.feld_umriss.value(),
            offset_mm=self.feld_offset.value(),
            darstellung=Darstellung.GEOMETRIE if self.radio_geometrie.isChecked() else Darstellung.POLYGON,
        )
        ebene = self._gewaehlte_linienebene()
        if ebene is not None:                       # Linienebene (Block 144): eigene Regler, Offset ist der Einzug
            if ebene.hand is not None:              # die Hand-Kontur enthält ihren Einzug; er bleibt, wie er war
                teil.offset_mm = ebene.einstellungen.offset_mm
            ebene.einstellungen = teil
            return
        kontur = self._gewaehlte_kontur()
        if kontur is None or self.vorbereitet is None:
            teil.anwenden(e)
            return
        profil = profil_fuer(self.vorbereitet.profile, kontur)
        if profil is not None:
            profil.einstellungen = teil
        else:
            self.vorbereitet.profile.append(Profil(punkt_im_werkzeug(kontur), teil))

    def _helligkeit_beschriften(self) -> None:
        von, bis = self.bereichsleiste.bereich
        an = self.schalter_helligkeit.isChecked()
        self.bereichsleiste.bereich_aktiv = an
        self.bereichsleiste.update()
        self.label_helligkeit.setText(tx("erfassung.erkennung.helligkeit_wert", von=f"{von * 100:.0f}",
                                         bis=f"{bis * 100:.0f}") if an else tx("erfassung.aus"))

    def _helligkeitsbereich_gezogen(self, _von: float, _bis: float) -> None:
        """Fahne oder Band gezogen: schaltet den Bereich ein und übernimmt ihn wie einen Regler."""
        if self._reglersperre:
            return
        if not self.schalter_helligkeit.isChecked():
            self._reglersperre = True
            self.schalter_helligkeit.setChecked(True)
            self._reglersperre = False
        self._regler_geaendert()

    def _gilt_anzeigen(self) -> None:
        """Gruppentitel nennen das gewählte Werkzeug; Übertragen geht nur mit Auswahl und mehreren Werkzeugen."""
        if self.auswahl is not None and self.ergebnis is not None:
            name = self._werkzeugname(self.auswahl)
            schluessel = ("erfassung.titel_mit_werkzeug_eigene" if self._gewaehltes_profil() is not None
                          else "erfassung.titel_mit_werkzeug")
            self.gruppe_erkennung.setTitle(tx(schluessel, titel=tx("erfassung.erkennung.titel"), name=name))
            self.gruppe_kontur.setTitle(tx(schluessel, titel=tx("erfassung.kontur.titel"), name=name))
        else:
            self.gruppe_erkennung.setTitle(tx("erfassung.erkennung.titel"))
            self.gruppe_kontur.setTitle(tx("erfassung.kontur.titel"))
        mehrere = self.ergebnis is not None and len(self.ergebnis.werkzeuge) >= 2
        linie = self.linie_gewaehlt()
        # Block 144: „gilt für: Linie“ in den Köpfen von ② und ③, solange die Linienebene gewählt ist; „gilt für:
        # Tasche“, wenn das gewählte Werkzeug eine Linienebene hat, aber die Tasche gewählt ist
        tasche = (not linie and expertenmodus_aktiv() and self.auswahl is not None
                  and self.linienebene_von(self.auswahl) is not None)
        for label in (self.label_gilt_erkennung, self.label_gilt_kontur):
            label.setText(tx("erfassung.ebene.gilt_linie" if linie else "erfassung.ebene.gilt_tasche"))
            label.setToolTip(tx("erfassung.ebene.gilt_linie_tipp" if linie else "erfassung.ebene.gilt_tasche_tipp"))
            label.setStyleSheet(f"color: {farbe('linie' if linie else 'kontur').name()}; font-weight: 600;")
            label.setVisible(linie or tasche)
        # Sperrgrund je Fall: Mit nur einem erkannten Werkzeug hilft auch eine Auswahl nicht; die Regler einer
        # Linienebene gelten nie für die Taschen der anderen
        grund = (tx("erfassung.erkennung.uebertragen_zu_wenige") if not mehrere
                 else tx("erfassung.erkennung.uebertragen_linie") if linie
                 else tx("erfassung.erkennung.uebertragen_ohne_auswahl"))
        self._sperrgrund(self.knopf_uebertragen, self.auswahl is not None and mehrere and not linie,
                         tx("erfassung.erkennung.uebertragen_tipp"), grund)

    def _offset_beschriften(self) -> None:
        """Der Offset-Regler der Linienebene wirkt nach innen (Block 144): dort heißt er „Einzug“."""
        linie = self.linie_gewaehlt()
        name = tx("erfassung.kontur.einzug" if linie else "erfassung.kontur.offset")
        self.feld_offset.label_name.setText(name)
        self.feld_offset.slider.setAccessibleName(name)
        self.feld_offset.setToolTip(tx("erfassung.kontur.einzug_tipp" if linie else "erfassung.kontur.offset_tipp"))
        # Hand-Kontur der Linie: sie enthält ihren Einzug schon, der Regler wirkt nicht. Gesperrt, damit der gespeicherte
        # Einzug (`einzug_enthalten_mm`) der bleibt, mit dem die Kontur entstand
        ebene = self._gewaehlte_linienebene()
        hand = ebene is not None and ebene.hand is not None
        self.feld_offset.slider.setEnabled(not hand)
        self.feld_offset._anzeigen()
        if hand:
            self.feld_offset.label_wert.setText(tx("erfassung.kontur.einzug_hand"))
            self.feld_offset.setToolTip(tx("erfassung.kontur.einzug_hand_tipp"))

    def _pipette_umgeschaltet(self, an: bool) -> None:
        self.modus_setzen(Modus.HELLIGKEIT if an else Modus.ZEIGER)

    def helligkeit_aufnehmen(self, punkte: list[tuple[float, float]]) -> bool:
        """Pipette (F33): Helligkeitsbereich aus der überstrichenen Fläche, wirkt wie ein Regler."""
        self.modus_setzen(Modus.ZEIGER)
        if self.vorbereitet is None or not punkte or self.vorbereitet.massstab_fehlt:
            return False
        grau = self.vorbereitet.grau
        maske = strich_maske(punkte, self.strich_radius_mm(Strich.HELLIGKEIT), grau.shape[:2]) > 0
        werte = grau[maske]
        if werte.size == 0:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.pipette_ausserhalb"))
            return False
        unten, oben = np.percentile(werte, PIPETTE_PERZENTILE) / PAPIER_GRAU
        self.bereichsleiste.bereich_setzen(unten - PIPETTE_RAND, oben + PIPETTE_RAND, True)
        self.verlauf.abschliessen()             # eigener Schritt, nicht mit einem Reglerzug verschmelzen
        self._reglersperre = True
        self.schalter_helligkeit.setChecked(True)
        self._reglersperre = False
        self._regler_geaendert()
        self.verlauf.abschliessen()
        self.neu_rechnen()
        von, bis = self.bereichsleiste.bereich
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.pipette", von=f"{von * 100:.0f}",
                                                      bis=f"{bis * 100:.0f}"))
        return True

    def _sollmass_geaendert(self, *_args) -> None:
        """Sollmaß des Quadrats: beim Bezug Quadrat neu skalieren, sonst nur die Kontrolle neu bewerten."""
        if self._reglersperre:
            return
        self.einst.quadrat_soll_mm = self.feld_quadrat.value()
        v = self.vorbereitet
        if v is None:
            return
        if v.entzerrt.quelle in ("skaliert", "quadrat"):
            # Der Maßstab kommt aus dem Quadrat: Bild neu vorbereiten. Pinselstriche passen dann nicht mehr (F35).
            if self.bild_laden(v.pfad):
                self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.sollmass",
                                                              wert=sprache.zahl(self.einst.quadrat_soll_mm, 2, kuerzen=True)))
        else:
            self.neu_rechnen()

    # Messen (F53)

    def messung_hinzufuegen(self, p0: tuple[float, float], p1: tuple[float, float]) -> bool:
        if self.vorbereitet is None or np.hypot(p1[0] - p0[0], p1[1] - p0[1]) <= 3:
            return False
        if self.vorbereitet.massstab_fehlt:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.erst_massstab"))
            return False
        self.messungen.append((p0, p1))
        self._messungen_zeichnen()
        laenge, dx, dy = messung_mm(p0, p1)
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.gemessen", laenge=zahl(laenge), dx=zahl(dx),
                                                      dy=zahl(dy)))
        return True

    def _messung_bei(self, x: float, y: float) -> int | None:
        """Index der Messstrecke nahe (x, y), None ohne Treffer."""
        if not self.messungen:
            return None
        abstaende = [_abstand_zur_strecke((x, y), p0, p1) for p0, p1 in self.messungen]
        i = int(np.argmin(abstaende))
        if abstaende[i] > MESS_FANGWEITE_PX / max(1e-6, self.vorschau.transform().m11()):
            return None
        return i

    def messung_entfernen_bei(self, x: float, y: float) -> bool:
        i = self._messung_bei(x, y)
        if i is None:
            return False
        del self.messungen[i]
        self._messungen_zeichnen()
        return True

    def messung_menue(self, x: float, y: float) -> str | None:
        """Rechtsklick auf eine Messstrecke: „Als Bezugsstrecke verwenden …“ und „Messung entfernen“ (F53, F60).
        Liefert den gewählten Text, None ohne Strecke an der Stelle oder ohne Wahl."""
        i = self._messung_bei(x, y)
        if i is None:
            return None
        self._menue_messung = i
        try:
            return km.zeigen(self.vorschau, [self.aktion_als_bezug, None, self.aktion_messung_entfernen],
                             self.menue_abfrage)
        finally:
            self._menue_messung = None

    def _menue_messung_entfernen(self) -> None:
        i = self._menue_messung
        if i is not None and 0 <= i < len(self.messungen):
            del self.messungen[i]
            self._messungen_zeichnen()

    def _laengen_dialog(self, vorschlag: float) -> float | None:
        wert, ok = QInputDialog.getDouble(self, tx("erfassung.messung.laenge_titel"),
                                          tx("erfassung.messung.laenge_text"), vorschlag, 0.01, 5000.0, 2)
        return float(wert) if ok else None

    def als_bezugsstrecke_verwenden(self) -> bool:
        """Messstrecke aus dem Rechtsklickmenü als Bezugsstrecke: fragt die Länge, schaltet auf „Eigener Maßstab“
        (F60). Die Strecke wird über die Abbildung des Bildes in Pixel des Fotos umgerechnet, auch nach der
        Entzerrung über das A4-Blatt."""
        i, v = self._menue_messung, self.vorbereitet
        if i is None or v is None or not 0 <= i < len(self.messungen):
            return False
        p0, p1 = self.messungen[i]
        q0, q1 = v.entzerrt.ins_foto(p0), v.entzerrt.ins_foto(p1)
        if q0 is None or q1 is None or not self._strecke_lang_genug((q0, q1)):
            return False
        laenge = self.laengen_abfrage(round(messung_mm(p0, p1)[0], 1))
        if laenge is None or laenge <= 0:
            return False
        strecke = (q0, q1)
        if not massstab_plausibel(v.foto_form, strecke, float(laenge)):
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.massstab_unplausibel"))
            self.statusBar().zustand_setzen("warnung", BEREICH_ERFASSUNG)
            return False                                # alles bleibt beim Alten, auch der Bezug
        if v.original is not None:                      # schon eigener Maßstab: ein Schritt im Verlauf
            return self._massstab_aendern(strecke, float(laenge), tx("erfassung.verlauf.bezugsstrecke"))
        self._massstab_vorgabe[v.pfad] = (strecke, float(laenge))
        self.auswahl_referenz.setCurrentIndex(self.auswahl_referenz.findData(Referenz.EIGEN))
        self._massstab_vorgabe.pop(v.pfad, None)
        return self.vorbereitet is not v and self.vorbereitet.strecke == strecke

    # Eigener Maßstab (F60): Bezugsstrecke in Pixeln des Fotos, Länge in mm, beides am Vorbereiteten

    def _eigen(self) -> bool:
        return self.vorbereitet is not None and self.vorbereitet.original is not None

    def _strecke(self):
        """Gezeigte Bezugsstrecke (Pixel des Fotos): beim Ziehen und Pfeiltasten-Schieben die vorläufige."""
        if not self._eigen():
            return None
        return self._bezug_temp if self._bezug_temp is not None else self.vorbereitet.strecke

    def bezug_treffer(self, x: float, y: float, radius: float) -> int | None:
        """Endpunkt der Bezugsstrecke nahe dem Szenenpunkt (x, y), None ohne Treffer."""
        strecke = self._strecke()
        if strecke is None:
            return None
        e = self.vorbereitet.entzerrt
        abstaende = [float(np.hypot(*np.subtract(e.ins_bild(q), (x, y)))) for q in strecke]
        i = int(np.argmin(abstaende))
        return i if abstaende[i] <= 1.5 * radius else None

    def bezug_endpunkt(self, index: int) -> tuple[float, float]:
        """Endpunkt `index` der gezeigten Strecke in Szenenkoordinaten."""
        return self.vorbereitet.entzerrt.ins_bild(self._strecke()[index])

    def bezug_waehlen(self, index: int | None) -> None:
        """Endpunkt für die Pfeiltasten wählen (Klick ohne Ziehen): kein Schritt, kein Neurechnen."""
        if index != self._bezug_gewaehlt:
            self._bezug_gewaehlt = index
            self._bezug_zeichnen()

    def bezug_abbrechen(self) -> None:
        """Ziehen abgebrochen (Esc): der Stand vor dem Ziehen gilt wieder."""
        self._bezug_temp = None
        self.vorschau.lupe.hide()
        self._bezug_zeichnen()
        self._strecke_anzeigen()

    def bezug_ziehen(self, index: int, x: float, y: float, maus=None) -> None:
        """Endpunkt `index` an den Szenenpunkt (x, y) ziehen; gerechnet wird erst beim Loslassen. Die Lupe steht
        neben `maus` (Viewport-Koordinaten)."""
        strecke = self._strecke()
        if strecke is None:
            return
        punkte = list(strecke)
        punkte[index] = self.vorbereitet.entzerrt.ins_foto((x, y))
        self._bezug_temp = (punkte[0], punkte[1])
        self._bezug_gewaehlt = index
        self._bezug_zeichnen()
        self._strecke_anzeigen()
        if maus is not None and self.vorschau.bild_item is not None:
            self.vorschau.lupe.zeigen(self.vorschau.bild_item.pixmap(), QPointF(x, y), maus,
                                      self.vorschau.transform().m11())

    def bezug_loslassen(self) -> None:
        """Ziehen beendet: die neue Strecke ist ein Schritt im Verlauf und rechnet neu."""
        neu, self._bezug_temp = self._bezug_temp, None
        self.vorschau.lupe.hide()
        if neu is None or not self._eigen():
            return
        if not self._massstab_aendern(neu, self.vorbereitet.strecke_mm, tx("erfassung.verlauf.bezugsstrecke")):
            self._bezug_zeichnen()
            self._strecke_anzeigen()

    def bezug_vorschau(self, p0: tuple[float, float], p1: tuple[float, float]) -> None:
        """Neue Bezugsstrecke beim Ziehen (Szenenkoordinaten)."""
        if not self._eigen():
            return
        e = self.vorbereitet.entzerrt
        self._bezug_temp = (e.ins_foto(p0), e.ins_foto(p1))
        self._bezug_zeichnen()
        self._strecke_anzeigen()

    def bezugsstrecke_gezogen(self, p0: tuple[float, float], p1: tuple[float, float]) -> bool:
        """Neue Bezugsstrecke von p0 nach p1 (Szenenkoordinaten). Fehlt die Länge, steht danach das Feld bereit."""
        self._bezug_temp = None
        if not self._eigen():
            return False
        e = self.vorbereitet.entzerrt
        strecke = (e.ins_foto(p0), e.ins_foto(p1))
        weg = self.vorschau.mapFromScene(QPointF(*p1)) - self.vorschau.mapFromScene(QPointF(*p0))
        klick = weg.manhattanLength() < QApplication.startDragDistance()
        if klick or not self._strecke_lang_genug(strecke):  # Klick ohne Weg: keine Strecke, ohne Meldung
            self._bezug_zeichnen()
            self._strecke_anzeigen()
            return False
        self._bezug_gewaehlt = 1
        ok = self._massstab_aendern(strecke, self.vorbereitet.strecke_mm, tx("erfassung.verlauf.bezugsstrecke"))
        if ok and self.vorbereitet.strecke_mm is None:
            self._schritt_oeffnen(0)
            self.feld_strecke_mm.setFocus()
            self.feld_strecke_mm.selectAll()
        return ok

    def bezug_pfeil(self, dx: int, dy: int) -> bool:
        """Pfeiltaste: gewählten Endpunkt um 1 px des Fotos schieben. Gerechnet wird nach kurzer Ruhe; eine Serie
        ist ein Schritt, dicht aufeinander folgende Serien verschmelzen im Verlauf."""
        strecke = self._strecke()
        i = self._bezug_gewaehlt
        if (strecke is None or i is None or self.vorschau._bezug_zug is not None
                or self.vorschau._bezug_start is not None):
            return False
        punkte = list(strecke)
        x, y = punkte[i]
        punkte[i] = (x + dx, y + dy)
        self._bezug_temp = (punkte[0], punkte[1])
        self._bezug_zeichnen()
        self._strecke_anzeigen()
        self.bezugtimer.start()
        return True

    def bezug_pfeile_abschliessen(self) -> None:
        """Wartet noch eine Pfeiltasten-Serie auf das Neurechnen, sofort übernehmen (vor Greifen oder Klick)."""
        if self.bezugtimer.isActive():
            self.bezugtimer.stop()
            self._bezug_pfeile_fertig()

    def _bezug_pfeile_fertig(self) -> None:
        neu, self._bezug_temp = self._bezug_temp, None
        if neu is None or not self._eigen():
            return
        if not self._massstab_aendern(neu, self.vorbereitet.strecke_mm, tx("erfassung.verlauf.bezugsstrecke"),
                                      kennung=("bezugsstrecke_pfeil", self._bezug_gewaehlt)):
            self._bezug_zeichnen()                  # abgelehnt: die gültige Strecke wieder zeigen
            self._strecke_anzeigen()

    def _strecke_mm_geaendert(self, wert: float) -> None:
        if self._reglersperre:
            return
        laenge = float(wert) if wert > 0 else None
        if not self._eigen():
            self._strecke_mm_vorab = laenge             # vor dem ersten Bild: gilt für das nächste Foto
            return
        if not self._massstab_aendern(self.vorbereitet.strecke, laenge, tx("erfassung.verlauf.strecke_laenge")):
            self._feld_strecke_setzen(self.vorbereitet.strecke_mm)

    def _feld_strecke_setzen(self, laenge: float | None) -> None:
        self.feld_strecke_mm.blockSignals(True)
        self.feld_strecke_mm.setValue(laenge or 0.0)
        self.feld_strecke_mm.blockSignals(False)

    def _massstab_aendern(self, strecke, strecke_mm: float | None, name: str, kennung: object = None) -> bool:
        """Strecke oder Länge ändern: ein Schritt im Verlauf, danach neu skalieren und rechnen. False, wenn sich
        nichts ändert oder der Maßstab unplausibel wäre."""
        v = self.vorbereitet
        if v is None or v.original is None:
            return False
        vorher, nachher = (v.strecke, v.strecke_mm), (strecke, strecke_mm)
        if vorher == nachher:
            return False
        if not self._strecke_lang_genug(strecke):
            return False
        if not massstab_plausibel(v.original.shape, strecke, strecke_mm):
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.massstab_unplausibel"))
            self.statusBar().zustand_setzen("warnung", BEREICH_ERFASSUNG)
            return False
        schritt("Erfassung", name)
        self._massstab_setzen(*nachher)
        self.verlauf.merken(Schritt(name, lambda: self._massstab_setzen(*vorher),
                                    lambda: self._massstab_setzen(*nachher), kennung))
        self._verlauf_knoepfe()
        return True

    def _strecke_lang_genug(self, strecke) -> bool:
        """Kürzer als STRECKE_MIN_PX im Foto ergibt keinen Maßstab: Meldung statt Übernahme."""
        if strecke is None or strecke_px(strecke) >= STRECKE_MIN_PX:
            return True
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.strecke_zu_kurz_px",
                                                      px=int(STRECKE_MIN_PX)))
        self.statusBar().zustand_setzen("warnung", BEREICH_ERFASSUNG)
        return False

    def _massstab_setzen(self, strecke, strecke_mm: float | None) -> None:
        """Strecke und Länge setzen und alles darauf bringen: Bild neu skalieren (Ausschnitt bleibt), Messstrecken
        und die Auswahl mitnehmen, beim ersten Maßstab die Empfindlichkeit wie beim Öffnen schätzen, neu rechnen."""
        v = self.vorbereitet
        if v is None or v.original is None:
            return
        self.bezugtimer.stop()
        self._bezug_temp = None
        alt_form = v.entzerrt.bild.shape[:2]
        war_ohne = v.massstab_fehlt
        ausgeschlossen = ([punkt_im_werkzeug(w.werkzeug.aussen) for w in self.ergebnis.werkzeuge if not w.aktiv]
                          if self.ergebnis is not None else [])
        try:
            neu_skalieren(v, strecke, strecke_mm, self.einst.quadrat_verwenden)
        except MassstabUngueltig:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.massstab_unplausibel"))
            return
        self._massstab_je_foto[v.pfad] = (strecke, strecke_mm)
        self._feld_strecke_setzen(strecke_mm)
        neu_form = v.entzerrt.bild.shape[:2]
        ky, kx = neu_form[0] / alt_form[0], neu_form[1] / alt_form[1]
        if neu_form != alt_form:
            self._messung_items = []
            self._bezug_items = []
            if war_ohne or v.massstab_fehlt:
                self.messungen.clear()
                ausgeschlossen = []
                self._auswahl_punkt = None
                self.vorschau.bild_setzen(_bgr_zu_pixmap(v.entzerrt.bild))
            else:
                self.messungen[:] = [((a * kx, b * ky), (c * kx, d * ky)) for (a, b), (c, d) in self.messungen]
                ausgeschlossen = [(x * kx, y * ky) for x, y in ausgeschlossen]
                if self._auswahl_punkt is not None:
                    self._auswahl_punkt = (self._auswahl_punkt[0] * kx, self._auswahl_punkt[1] * ky)
                self.vorschau.bild_tauschen(_bgr_zu_pixmap(v.entzerrt.bild), kx)
        if war_ohne and not v.massstab_fehlt and v.empfindlichkeit_vorschlag is None:
            empfindlichkeit_scannen(v)                  # wie beim Öffnen (F13), kein eigener Schritt
            if v.empfindlichkeit_vorschlag is not None:
                self.einst.empfindlichkeit = v.empfindlichkeit_vorschlag
        self.ergebnis = None
        self.neu_rechnen()
        if self.ergebnis is not None and ausgeschlossen:
            for w in self.ergebnis.werkzeuge:
                w.werkzeug.aktiv = not any(cv2.pointPolygonTest(w.werkzeug.aussen, q, False) >= 0
                                           for q in ausgeschlossen)
            self._anzeige_aktualisieren()
        self._exportknopf_anpassen()
        if not v.massstab_fehlt:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx(
                "erfassung.status.massstab_gesetzt", laenge=sprache.zahl(strecke_mm, 2, kuerzen=True),
                unsicherheit=sprache.zahl(unsicherheit_prozent(strecke), 2)))

    def _bezug_zeichnen(self) -> None:
        """Bezugsstrecke in eigener Farbe mit Endpunkten und Schild (F60)."""
        szene = self.vorschau.szene
        for item in self._bezug_items:
            if shiboken6.isValid(item) and item.scene() is szene:
                szene.removeItem(item)
        self._bezug_items = []
        strecke = self._strecke()
        if strecke is None or self.vorschau.bild_item is None:
            return
        e = self.vorbereitet.entzerrt
        laenge = self.vorbereitet.strecke_mm
        schild = (tx("erfassung.bild.bezug_schild", laenge=sprache.zahl(laenge, 2, kuerzen=True)) if laenge
                  else tx("erfassung.bild.bezug_schild_ohne"))
        self._bezug_items = gb.strecke_items(e.ins_bild(strecke[0]), e.ins_bild(strecke[1]), schild,
                                             self._bezug_gewaehlt)
        for item in self._bezug_items:
            szene.addItem(item)

    def _strecke_anzeigen(self) -> None:
        """Zustand im Schritt Maßstab: was fehlt, sonst Länge in px, Unsicherheit und der Hinweis bei kurzer
        Strecke. Ohne Bild nur der Hinweis „senkrecht von oben“."""
        if not hasattr(self, "label_strecke"):
            return
        strecke = self._strecke()
        # ziehen erst mit Foto, die Länge geht auch vorab; gesperrt nennt der Tooltip den Grund statt der Karte
        self._sperrgrund(self.knopf_strecke, self._eigen(), tx("erfassung.massstab.strecke_ziehen_tipp"),
                         tx("erfassung.massstab.strecke_gesperrt"))
        if not self._eigen():
            self.label_strecke.setVisible(False)
            return
        self.label_strecke.setVisible(True)
        v = self.vorbereitet
        if strecke is None:
            text, rolle = tx("erfassung.massstab.strecke_fehlt"), "warnung"
        else:
            text = tx("erfassung.massstab.strecke_wert", px=sprache.zahl(strecke_px(strecke), 1),
                      unsicherheit=sprache.zahl(unsicherheit_prozent(strecke), 2))
            rolle = "wert"
            if strecke_zu_kurz(strecke, v.original.shape[1]):
                text += "\n" + tx("erfassung.massstab.strecke_kurz")
                rolle = "warnung"
            if v.strecke_mm is None:
                text = tx("erfassung.massstab.laenge_fehlt") + "\n" + text
                rolle = "warnung"
        self.label_strecke.setText(text)
        self._label_rolle(self.label_strecke, rolle)

    def _ohne_massstab_anzeigen(self) -> None:
        """Eigener Maßstab, Strecke oder Länge fehlen: nur Foto und Bezugsstrecke, keine Konturen, kein Maß."""
        szene = self.vorschau.szene
        for item in list(szene.items()):
            if item is not self.vorschau.bild_item:
                szene.removeItem(item)
        self.vorschau.korrektur_item = None
        self._messung_items = []
        self._bezug_items = []
        self._fs_linie = None
        self._fs_marker = []
        self._fs_zug = None
        self._fs_bogen_items_leeren()
        self._bezug_zeichnen()
        self._liste_fuellen()
        self.label_warnungen.setText("")
        self.rahmen_warnungen.setVisible(False)
        self.label_quadrat.setText("–")
        self._label_rolle(self.label_quadrat, "wert")
        self.label_entzerrung.setText(self.vorbereitet.entzerrt.info or "–")
        self._strecke_anzeigen()
        self._zusammenfassungen()
        self._exportknopf_anpassen()
        self._verlauf_knoepfe()
        fehlt = "strecke_fehlt" if self.vorbereitet.strecke is None else "laenge_fehlt"
        self.statusBar().melden(BEREICH_ERFASSUNG, tx(f"erfassung.status.{fehlt}"), art="warnung")
        self.statusBar().zustand_setzen("warnung", BEREICH_ERFASSUNG)

    def messungen_loeschen(self) -> None:
        self.messungen.clear()
        self._messungen_zeichnen()

    def _messungen_zeichnen(self) -> None:
        szene = self.vorschau.szene
        for item in self._messung_items:
            if item.scene() is szene:
                szene.removeItem(item)
        self._messung_items = [item for p0, p1 in self.messungen for item in mess_items(p0, p1)]
        for item in self._messung_items:
            szene.addItem(item)

    # Verlauf (F34): jede Aktion als Schritt mit Zurück und Vor

    def _zustand(self) -> tuple[Einstellungen, list[Profil], list[Linienebene]]:
        """Regler-Zustand: allgemeine Einstellungen, eigene Regler je Werkzeug und die Linienebenen (Block 144; als
        Kopien, ihre Regler gehören dazu)."""
        v = self.vorbereitet
        profile = [p.kopie() for p in v.profile] if v is not None else []
        linien = [l.kopie() for l in v.linien] if v is not None else []
        return replace(self.einst), profile, linien

    def _zustand_setzen(self, zustand: tuple[Einstellungen, list[Profil], list[Linienebene]]) -> None:
        einst, profile, linien = zustand
        self.einst = replace(einst)
        if self.vorbereitet is not None:
            self.vorbereitet.profile[:] = [p.kopie() for p in profile]
            self.vorbereitet.linien[:] = [l.kopie() for l in linien]
        self._regler_aus_einstellungen()

    def _merken(self, name: str, zurueck, vor, kennung: object = None, rechnen: bool = True) -> None:
        """Schritt in den Verlauf; nach Zurück oder Vor wird neu gerechnet (oder nur neu gezeichnet)."""
        schritt("Erfassung", name)
        def mit_nachlauf(wirkung):
            def laeuft() -> None:
                wirkung()
                if rechnen:
                    self.neu_rechnen()
                elif self.ergebnis is not None:
                    self._anzeige_aktualisieren()
            return laeuft
        self.verlauf.merken(Schritt(name, mit_nachlauf(zurueck), mit_nachlauf(vor), kennung))
        self._verlauf_knoepfe()

    def _korrektur_merken(self, name: str, k=None) -> None:
        """Korrekturschritt (Pinsel, Lasso, Pipette): die Korrektur rollt selbst zurück und vor. `k`: die Korrektur,
        in die gemalt wurde (Linienebene, Block 144), sonst die der Tasche."""
        k = self.vorbereitet.korrektur if k is None else k
        self._merken(name, k.rueckgaengig, k.wiederholen)

    def _verlauf_knoepfe(self) -> None:
        verlauf = self._aktiver_verlauf()
        self.aktion_rueckgaengig.setEnabled(verlauf.rueckgaengig_moeglich)
        self.aktion_wiederholen.setEnabled(verlauf.wiederholen_moeglich)

    # Arbeitsbereiche (Suite S70)

    def _bereich_ansicht(self):
        """Ansicht des sichtbaren Bereichs mit eigenem Verlauf (Bibliotheken mit dem Verlauf des sichtbaren Reiters,
        Einsatz); None in der Erfassung."""
        bereiche = getattr(self, "bereiche", None)
        if bereiche is None:
            return None
        return {BEREICH_BIBLIOTHEK: self.bibliotheken,
                BEREICH_EINSATZ: self.einsatz_ansicht,
                BEREICH_SCHUBLADE: self.schublade_ansicht}.get(bereiche.currentIndex())

    def _aktiver_verlauf(self) -> Verlauf:
        """Strg+Z und Strg+Y wirken auf den Verlauf des sichtbaren Bereichs; self.verlauf bleibt der der Erfassung."""
        ansicht = self._bereich_ansicht()
        return ansicht.verlauf if ansicht is not None else self.verlauf

    def bereich_setzen(self, bereich: int) -> bool:
        """Bereich zeigen. Die gemeinsame Bibliothek wird dabei nur beim ersten Mal geladen; danach ist sie durch
        ihr Signal überall aktuell (S76). Neu eingelesen wird mit „Aktualisieren“. Wer den Bereich Schublade oder
        Bibliotheken (Werkzeug mit ungespeicherten Details, Block 108) mit ungespeicherten Änderungen verlässt,
        speichert oder verwirft sie; bei Abbrechen bleibt er (False)."""
        schritt("Bereich", str(bereich))
        if (self.bereiche.currentIndex() == BEREICH_SCHUBLADE and bereich != BEREICH_SCHUBLADE
                and not self.schublade_ansicht.verlassen_ok()):
            self.bereich_gruppe.button(BEREICH_SCHUBLADE).setChecked(True)
            return False
        # ungespeicherte Details eines Werkzeugs (Block 108): speichern, verwerfen oder bleiben
        if (self.bereiche.currentIndex() == BEREICH_BIBLIOTHEK and bereich != BEREICH_BIBLIOTHEK
                and not self.bibliothek_ansicht.verlassen_ok()):
            self.bereich_gruppe.button(BEREICH_BIBLIOTHEK).setChecked(True)
            return False
        if bereich == BEREICH_SCHUBLADE:
            self.schublade_ansicht.laden(self.ablage)
        if bereich == BEREICH_EINSATZ:
            self.einsatz_ansicht.laden(self.ablage, einlesen=False)
        if bereich == BEREICH_BIBLIOTHEK:
            self.bibliotheken.laden(self.ablage, einlesen=False)
        self.bereiche.setCurrentIndex(bereich)
        self.statusBar().bereich_zeigen(bereich)          # Hinweis und Punkt des Bereichs (UI4)
        self._statusrechts_einsatz.setVisible(bereich == BEREICH_EINSATZ)
        self.bibliotheken.status_info.setVisible(bereich == BEREICH_BIBLIOTHEK)
        erfassung = bereich == BEREICH_ERFASSUNG
        knopf = self.bereich_gruppe.button(bereich)
        if not knopf.isChecked():
            knopf.setChecked(True)
        # Zurücksetzen, Werkzeuge der Leiste und F5 gehören zur Erfassung; Bild öffnen und Datei-Info stehen in
        # deren Aktionsleiste (UI2) und sind mit der Seite ausgeblendet
        self.aktion_zuruecksetzen.setVisible(erfassung)        # sperrt auch das Kürzel
        self.modus_gruppe.setEnabled(erfassung)
        self.aktion_erkennung.setEnabled(erfassung)
        self._verlauf_knoepfe()
        if erfassung:
            self.vorschau.setFocus()
        elif bereich == BEREICH_EINSATZ:
            self.einsatz_ansicht.draufsicht.setFocus()
        elif bereich == BEREICH_SCHUBLADE:
            self.schublade_ansicht.sicht.setFocus()
        else:
            self.bibliotheken.fokus()
        if bereich == BEREICH_EINSATZ:
            # erst nach der Rückfrage für ungespeicherte Details (Block 108): Bibliothek geändert? (Block 109)
            self.einsatz_ansicht.stand_pruefen()
        return True

    def _bereichshinweise(self) -> None:
        """Erster Hinweis je Bereich, bis die Ansicht selbst etwas meldet (UI4). Bibliotheken nennt den Ordner."""
        status = self.statusBar()
        status.melden(BEREICH_BIBLIOTHEK, tx("erfassung.status.ordner", ordner=self.ablage.hauptordner))
        status.melden(BEREICH_EINSATZ, tx("erfassung.status.einsatz_start"))
        status.melden(BEREICH_SCHUBLADE, tx("erfassung.status.schublade_start"))

    def schublade_planen(self, kennung: str) -> bool:
        """Schublade im Bereich Schublade öffnen (Doppelklick oder „Planen“ im Reiter Schubladen)."""
        if not self.bereich_setzen(BEREICH_SCHUBLADE):
            return False
        return self.schublade_ansicht.oeffnen(kennung)

    def _einsatz_aus_planer(self, pfad: str) -> bool:
        """„Im Einsatz-Designer öffnen“ im Planer: erst die Rückfrage für die Schublade, dann den Einsatz öffnen;
        sonst stünde er bei „Abbrechen“ schon im Designer."""
        if not self.schublade_ansicht.verlassen_ok():
            return False
        return self.einsatz_oeffnen(pfad)

    def _luecke_aus_planer(self, werte: dict) -> bool:
        """„Neuer Einsatz für diese Lücke …“ im Planer (Block 146): erst die Rückfrage für die Schublade, dann ein
        leerer Einsatz im Maß der Lücke im Designer (mit dessen Rückfrage bei ungespeicherten Änderungen)."""
        if not self.schublade_ansicht.verlassen_ok():
            return False
        a = self.einsatz_ansicht
        if a.bib is None or a.ablage != self.ablage:
            a.laden(self.ablage, einlesen=False)
        if not a.neu(einsatz=em.einsatz_fuer_luecke(werte)):
            return False
        return self.bereich_setzen(BEREICH_EINSATZ)

    def _ueberstand_aus_planer(self, pfad: str, werte: dict) -> bool:
        """„Überstand vorschlagen …“ im Planer (S28a): Einsatz im Designer öffnen (mit den Rückfragen wie beim
        Öffnen) und den Vorschlag dort als einen Schritt setzen. Gespeichert wird im Designer; Strg+Z nimmt den
        Vorschlag zurück."""
        if not self._einsatz_aus_planer(pfad):
            return False
        ok = self.einsatz_ansicht.ueberstand_setzen(werte, tx("erfassung.verlauf.ueberstand"))
        self.statusBar().showMessage(tx("erfassung.status.ueberstand", ueberstand=em.ueberstand_text(werte)) if ok
                                     else tx("erfassung.status.ueberstand_schon"))
        return ok

    def _schublade_gespeichert(self, kennung: str) -> None:
        """Der Planer hat die Datei der Schublade geschrieben: Der Reiter Schubladen liest neu. Sein Verlauf endet,
        weil ein Rückgängig dort die Datei mit dem alten Inhalt (ohne den neuen Plan) zurückschreiben würde."""
        self.ablage_beobachter.merken(abb.SCHUBLADEN)
        r = self.schubladen_ansicht
        if r.ablage is not None:
            r.verlauf.leeren()
            r.laden()
            self._verlauf_knoepfe()
        self._fundorte_vergessen()

    # Selbstaktualisierung (S82)

    def _ablage_geaendert(self, bereich: str) -> None:
        """Von außen hat sich im Hauptordner etwas geändert: die geladenen Ansichten des Bereichs neu einlesen. Was noch
        nie geladen war, liest beim ersten Zeigen ohnehin. Auswahl und Scrollstand behalten die Ansichten selbst."""
        if bereich == abb.BIBLIOTHEK:
            if self.bibliothek_dienst.bib is not None:
                self.bibliothek_dienst.laden()      # meldet „geladen“ an alle Ansichten (S76)
        elif bereich == abb.EINSAETZE:
            if self.einsaetze_ansicht.ablage is not None:
                self.einsaetze_ansicht.laden()
            self._schubladenreiter_laden()
            self.schublade_ansicht.einsaetze_geaendert()
            self.bibliothek_ansicht.verwendung_vergessen()
        elif bereich == abb.SCHUBLADEN:
            self._schubladenreiter_laden()
            self._fundorte_vergessen()

    def _schubladenreiter_laden(self) -> None:
        """Der Reiter Schubladen folgt den Schubladen und den Einsätzen (Namen, Höhen, Suche)."""
        if self.schubladen_ansicht.ablage is not None:
            self.schubladen_ansicht.laden()

    def _fundorte_vergessen(self) -> None:
        """Schubladen geändert: „Liegt in“ und „Verwendet in“ neu bestimmen."""
        self.einsaetze_ansicht.fundorte_vergessen()
        self.bibliothek_ansicht.verwendung_vergessen()

    def _einsaetze_selbst_geaendert(self) -> None:
        """Eigene Änderung im Reiter Einsätze (auch Rückgängig): merken, und der Reiter Schubladen zieht nach."""
        if self.einsaetze_ansicht.ablage != self.ablage:
            return                                  # Wechsel des Hauptordners läuft gerade
        self.ablage_beobachter.merken(abb.EINSAETZE)
        self._schubladenreiter_laden()
        self.bibliothek_ansicht.verwendung_vergessen()

    def _schubladen_selbst_geaendert(self) -> None:
        if self.schubladen_ansicht.ablage != self.ablage:
            return
        self.ablage_beobachter.merken(abb.SCHUBLADEN)
        self._fundorte_vergessen()

    def _bibliothekseintraege(self) -> dict:
        """Einträge der gemeinsamen Bibliothek für die Reiter Einsätze und Schubladen (Namen, Höhe, Vorschau); leer,
        solange nicht geladen."""
        return self.bibliothek_dienst.eintraege

    def reiter_setzen(self, reiter: int) -> bool:
        """Bereich Bibliotheken mit dem Reiter zeigen (REITER_WERKZEUGE, REITER_EINSAETZE, REITER_SCHUBLADEN).
        False, wenn eine Rückfrage abgebrochen wurde."""
        if self.bereiche.currentIndex() != BEREICH_BIBLIOTHEK and not self.bereich_setzen(BEREICH_BIBLIOTHEK):
            return False
        if self.bibliotheken.index != reiter:
            return self.bibliotheken.reiter_setzen(reiter)
        return True

    def werkzeug_zeigen(self, kennung: str) -> bool:
        """Aus einem Einsatz zum Werkzeug springen: Reiter Werkzeuge, Werkzeug gewählt."""
        if not self.reiter_setzen(REITER_WERKZEUGE):
            return False
        ok = self.bibliothek_ansicht.werkzeug_zeigen(kennung)
        if not ok:
            self.statusBar().showMessage(tx("erfassung.status.werkzeug_fehlt", kennung=kennung))
        return ok

    def einsatz_zeigen(self, kennung: str) -> bool:
        """Aus einer Schublade oder „Verwendet in“ zum Einsatz springen: Reiter Einsätze, Einsatz gewählt."""
        if not self.reiter_setzen(REITER_EINSAETZE):
            return False
        ok = self.einsaetze_ansicht.einsatz_waehlen(kennung)
        if not ok:
            self.statusBar().showMessage(tx("erfassung.status.einsatz_fehlt", kennung=kennung))
        return ok

    def schublade_zeigen(self, kennung: str) -> bool:
        """Aus „Liegt in“ oder „Verwendet in“ zur Schublade springen: Reiter Schubladen, Schublade gewählt (S49)."""
        if not self.reiter_setzen(REITER_SCHUBLADEN):
            return False
        ok = self.schubladen_ansicht.waehlen(("schublade", kennung))
        if not ok:
            self.statusBar().showMessage(tx("erfassung.status.schublade_fehlt", kennung=kennung))
        return ok

    def fundorte(self, art: str, kennung: str) -> list[tuple[str, str]]:
        """Schubladen, in denen ein Einsatz (`art` "einsatz") liegt, als
        (Zeile, Kennung der Schublade) für „Liegt in“ und die Rückfragen beim Löschen."""
        return sb.fundorte(sb.lesen(self.ablage.schubladen), art, kennung)

    def einsatz_oeffnen(self, pfad: str | Path) -> bool:
        """Einsatz aus dem Reiter Einsätze im Bereich Einsatz öffnen. Ist er dort schon offen, nur umschalten;
        sonst gilt die Rückfrage bei ungespeicherten Änderungen, und bei „Nein“ bleibt alles, wie es ist."""
        pfad = Path(pfad)
        a = self.einsatz_ansicht
        if a.pfad is not None and gleicher_pfad(a.pfad, pfad):
            self.bereich_setzen(BEREICH_EINSATZ)
            return True
        # ungespeicherte Details eines Werkzeugs erst klären, sonst stünde der Einsatz bei Abbrechen schon offen
        if self.bereiche.currentIndex() == BEREICH_BIBLIOTHEK and not self.bibliothek_ansicht.verlassen_ok():
            return False
        if a.bib is None or a.ablage != self.ablage:
            a.laden(self.ablage, einlesen=False)    # sonst fehlten beim Öffnen alle Werkzeuge
        if not a.oeffnen(pfad, pruefen=False):      # geprüft wird einmal, beim Bereichswechsel (Block 109)
            return False
        return self.bereich_setzen(BEREICH_EINSATZ)

    def einsatz_neu(self) -> bool:
        """Leerer Einsatz im Bereich Einsatz, mit der Rückfrage bei ungespeicherten Änderungen."""
        if not self.einsatz_ansicht.neu():
            return False
        self.bereich_setzen(BEREICH_EINSATZ)
        return True

    def _einsatz_gespeichert(self, _pfad: str) -> None:
        """Nach dem Speichern im Designer stimmt die Liste im Reiter Einsätze nicht mehr: neu einlesen, sobald
        sie einmal geladen war (sonst lädt sie beim ersten Zeigen ohnehin)."""
        self.ablage_beobachter.merken(abb.EINSAETZE)
        if self.einsaetze_ansicht.ablage is not None:
            self.einsaetze_ansicht.laden(self.ablage)
        self._schubladenreiter_laden()
        self.bibliothek_ansicht.verwendung_vergessen()

    # Optionen und Hauptordner (S66, S73)

    @property
    def ablage(self) -> Ablage:
        return self.optionen.ablage

    @property
    def bibliotheksordner(self) -> Path:
        return self.ablage.bibliothek

    def hilfe_oeffnen(self, ziel: str | None = None) -> gui_hilfe.HilfeFenster:
        """Bedienhilfe zeigen (Block 133): `ziel` wie `12_einsatz.md#spiel`, ohne Ziel die zuletzt offene Stelle.
        Ist ein modaler Dialog offen, hängt das Fenster an ihm (sonst wäre es gesperrt)."""
        if self.hilfe_fenster is None or not shiboken6.isValid(self.hilfe_fenster):
            self.hilfe_fenster = gui_hilfe.HilfeFenster(self, self.extra.get(gui_hilfe.SCHLUESSEL_LAGE),
                                                        self._hilfe_lage_merken)
            self.hilfe_fenster.ueber_angefordert.connect(self.ueber_oeffnen)
        modal = QApplication.activeModalWidget()
        self.hilfe_fenster.an_fenster_haengen(modal if modal is not None and modal is not self else None)
        self.hilfe_fenster.zeigen(ziel)
        return self.hilfe_fenster

    def _hilfe_beim_schliessen(self) -> None:
        """Offene Hilfe beim Beenden: Lage übernehmen (gespeichert wird gleich danach) und das Fenster schließen."""
        h = self.hilfe_fenster
        if h is None or not shiboken6.isValid(h):
            return
        if h.isVisible():
            self.extra[gui_hilfe.SCHLUESSEL_LAGE] = h.lage_liste()
        h.lage_merken = None
        h.close()

    def _hilfe_lage_merken(self, lage: list[int]) -> None:
        if self.extra.get(gui_hilfe.SCHLUESSEL_LAGE) != lage:
            self.extra[gui_hilfe.SCHLUESSEL_LAGE] = lage
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)

    def f1_gedrueckt(self) -> bool:
        """F1 (Block 133): gilt, wenn das aktive Fenster dieses Hauptfenster ist oder zu ihm gehört (Dialog, Hilfe).
        Im Hilfefenster selbst passiert nichts."""
        aktiv = QApplication.activeModalWidget() or QApplication.activeWindow()
        if aktiv is not None and not aktiv.isVisible():
            aktiv = None
        if aktiv is None:
            if not self.isVisible():
                return False
        else:
            w = aktiv
            while w is not None and w is not self:
                eltern = w.parentWidget()
                w = eltern.window() if eltern is not None else None
            if w is not self:
                return False
            if self.hilfe_fenster is not None and shiboken6.isValid(self.hilfe_fenster) \
                    and aktiv is self.hilfe_fenster:
                return True
        self.hilfe_oeffnen(gui_hilfe.ziel_fuer(self))
        return True

    def optionen_oeffnen(self) -> bool:
        neu = self.optionen_abfrage(self.optionen)
        return neu is not None and self.optionen_anwenden(neu)

    def _optionen_dialog(self, optionen: Optionen) -> Optionen | None:
        dialog = OptionenDialog(optionen, self)
        dialog.bibliothek_importiert.connect(lambda bereich: self._bibliothek_importiert(dialog, bereich))
        dialog.ueber_gewuenscht.connect(self.ueber_oeffnen)
        dialog.foto_verweise = self._foto_verweise                  # Fotos aufräumen (Block 122)
        return dialog.ergebnis() if dialog.exec() == QDialog.Accepted else None

    def _foto_verweise(self) -> list[str]:
        """Fotos, die nur im Speicher hängen: Stände im Verlauf der Bibliothek und das offene Bild der Erfassung."""
        verweise = self.bibliothek_ansicht.verlauf_fotos()
        if self.vorbereitet is not None:
            verweise.append(str(self.vorbereitet.pfad))
        return verweise

    def _bibliothek_importiert(self, dialog: OptionenDialog, bereich: str) -> None:
        """Bibliotheksimport in den Optionen (S86): die geladenen Ansichten des Bereichs neu einlesen und den Stand für
        den Beobachter als bekannt merken. Zielt der Dialog schon auf einen anderen Hauptordner, lädt dessen Wechsel."""
        if dialog.optionen.hauptordner != self.optionen.hauptordner:
            return
        stelle = {be.WERKZEUGE: abb.BIBLIOTHEK, be.EINSAETZE: abb.EINSAETZE, be.SCHUBLADEN: abb.SCHUBLADEN}[bereich]
        self._ablage_geaendert(stelle)
        self.ablage_beobachter.merken(stelle)

    def slicer_oeffnen_setzen(self, an: bool) -> None:
        """Option „Danach im Slicer öffnen“ (S79, im Export-Dialog des Einsatzes): im Einsatz und in den Optionen."""
        self.einsatz_ansicht.slicer_oeffnen = bool(an)
        if self.optionen.slicer_oeffnen != an:
            self.optionen = replace(self.optionen, slicer_oeffnen=an)
            optionen_schreiben(self.optionen, self.extra)
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)

    def rastung_speichern(self, einstellungen) -> None:
        """Leiste „Raster und Ausrichten“ unter der Draufsicht (S96, Block 128): gilt je Rechner, gleich gespeichert."""
        if self.optionen.rastung != einstellungen:
            self.optionen = replace(self.optionen, rastung=einstellungen)
            optionen_schreiben(self.optionen, self.extra)
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)

    def vorschau_3d_speichern(self, an: bool) -> None:
        """Schalter „3D-Vorschau“ in der Leiste des Einsatzes (Block 130): gilt je Rechner, gleich gespeichert."""
        if self.optionen.vorschau_3d != bool(an):
            self.optionen = replace(self.optionen, vorschau_3d=bool(an))
            optionen_schreiben(self.optionen, self.extra)
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)

    def einsatz_leiste_speichern(self, ansicht: str) -> None:
        """Umschalter „Werkzeuge | Einsätze“ links im Einsatz (Block 146): gilt je Rechner, gleich gespeichert."""
        if self.optionen.einsatz_leiste != ansicht:
            self.optionen = replace(self.optionen, einsatz_leiste=ansicht)
            optionen_schreiben(self.optionen, self.extra)
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)

    def _drucker_verteilen(self) -> None:
        """Standarddrucker an alle Bereiche (S35, S73, S80): Druckbett, Mindestmodul und ob er zweifarbig druckt."""
        d = self.optionen.standard_drucker
        self._farbvorgaben_setzen()
        self.einsatz_ansicht.drucker_setzen(d)
        self.schublade_ansicht.druckbett_setzen(d.bett)
        self.schubladen_ansicht.druckbett = d.bett     # Kacheln der Stückliste (S53)

    def _farbvorgaben_setzen(self) -> None:
        """Globale Einstellung „Farbiger Boden“ (Block 93, seit Block 131 dreistufig) aus den Optionen für alle
        Einsätze setzen."""
        o = self.optionen
        em.farbvorgaben_setzen(o.bodenart, o.farbschicht_mm, o.standard_drucker.zweifarbig, o.einlage_spiel_mm)
        em.einsatz_vorgaben_setzen(o.einsatz_vorgaben)     # Vorgaben neuer Einsätze (S93, Block 127)
        if hasattr(self, "einsatz_ansicht"):        # beim Start schon vor dem Einsatz gesetzt
            self.einsatz_ansicht.farbboden_zeigen(o.bodenart, o.farbschicht_mm, o.einlage_spiel_mm)

    def farbboden_setzen(self, art, dicke_mm: float, spiel_mm: float | None = None) -> None:
        """Zeile „Farbiger Boden“ im Seitenfeld des Einsatzes (Block 93a, Block 131): Stufe, Dicke und Spiel ändern
        die globale Einstellung und werden wie im Optionen-Dialog gespeichert; der offene Einsatz rechnet neu. `art`
        auch True/False wie bis Block 130; ohne `spiel_mm` bleibt das Spiel."""
        o = self.optionen
        spiel_mm = o.einlage_spiel_mm if spiel_mm is None else spiel_mm
        neu = replace(o.mit_bodenart(art), farbschicht_mm=float(dicke_mm),
                      einlage_spiel_mm=em.einlage_spiel_begrenzt(float(spiel_mm)))
        if (neu.bodenart, neu.farbschicht_mm, neu.einlage_spiel_mm) != (o.bodenart, o.farbschicht_mm,
                                                                         o.einlage_spiel_mm):
            self.optionen_anwenden(neu)

    def einsatz_vorgaben_setzen(self, felder=None) -> None:
        """Knopf „Als Standard setzen“ im Einsatz (S93, Block 127; den Dialog zeigt die Ansicht): die gewählten
        Einstellungen des offenen Einsatzes (`felder`, None: alle) als Vorgabe für neue Einsätze, gespeichert in den
        Optionen; der übrige Standard bleibt (Block 129)."""
        self.optionen_anwenden(self.optionen.mit_einsatz_vorgaben(self.einsatz_ansicht.einsatz, felder))

    def optionen_anwenden(self, neu: Optionen) -> bool:
        """Neue Optionen übernehmen und gleich speichern. Ein anderer Hauptordner lädt alles neu und verschiebt
        nichts; lehnt der Nutzer das Verwerfen eines ungespeicherten Einsatzes ab, bleibt der alte Ordner."""
        neu = neu.mit_zustand(self.optionen)   # Zähler und Daten der Hinweise führt das Fenster (Block 138)
        if neu.hauptordner != self.optionen.hauptordner:
            # der Ordnerwechsel legt einen neuen Einsatz an: der beginnt schon mit den neuen Vorgaben (S93)
            em.farbvorgaben_setzen(neu.bodenart, neu.farbschicht_mm, neu.standard_drucker.zweifarbig,
                                   neu.einlage_spiel_mm)
            em.einsatz_vorgaben_setzen(neu.einsatz_vorgaben)
            if not self.hauptordner_setzen(neu.hauptordner):
                neu = replace(neu, hauptordner=self.optionen.hauptordner)
        vorher = self.optionen.standard_drucker
        o = self.optionen
        self.optionen = replace(neu, hauptordner=self.optionen.hauptordner)
        if self.optionen.farbmodus != o.farbmodus:
            self.farbmodus_anwenden(self.optionen.farbmodus)
        if self.optionen.expertenmodus != expertenmodus_aktiv():
            self._expertenmodus_umschalten(self.optionen.expertenmodus)
        if self.optionen.standard_drucker != vorher:
            self._drucker_verteilen()       # setzt auch die Farbvorgaben
        elif ((o.bodenart, o.farbschicht_mm, o.einlage_spiel_mm, o.einsatz_vorgaben)
              != (self.optionen.bodenart, self.optionen.farbschicht_mm, self.optionen.einlage_spiel_mm,
                  self.optionen.einsatz_vorgaben)):
            self._farbvorgaben_setzen()
            self.einsatz_ansicht.farbvorgaben_neu()
        optionen_schreiben(self.optionen, self.extra)
        einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)
        # Sprache (Block 123): gilt erst nach einem Neustart, Hinweis nur, wenn die neue Wahl eine andere ergibt
        if self.optionen.sprache != o.sprache and sprache.bestimmen(self.extra) != sprache.aktiv():
            self.hinweis_anzeigen(tx("allgemein.sprache.neustart_titel"), tx("allgemein.sprache.neustart"))
        return True

    def expertenmodus_setzen(self, an: bool) -> None:
        """Expertenmodus ein oder aus (Block 144): Schnellschalter in der Kopfleiste, Link im Einsatz. Wirkt sofort
        in allen Bereichen und wird gleich gespeichert (wie Optionen › Allgemein)."""
        an = bool(an)
        if an != expertenmodus_aktiv():
            self._expertenmodus_umschalten(an)
        else:
            self._experte_knopf_setzen(an)
        if self.optionen.expertenmodus != an:
            self._optionen_speichern(expertenmodus=an)

    def _erweitert_kurz(self) -> None:
        """Kurzfassung der Erweiterten Einstellungen: im einfachen Modus nur, was dort sichtbar ist (Block 144)."""
        self.gruppe_erweitert.kurz_setzen(tx("erfassung.erkennung.erweitert_info" if expertenmodus_aktiv()
                                             else "erfassung.erkennung.erweitert_info_einfach"))

    def _experte_knopf_setzen(self, an: bool) -> None:
        if self.knopf_experte.isChecked() != an:
            self.knopf_experte.blockSignals(True)
            self.knopf_experte.setChecked(an)
            self.knopf_experte.blockSignals(False)

    def _expertenmodus_umschalten(self, an: bool) -> None:
        """Oberfläche umschalten, ohne zu speichern. Im einfachen Modus enden Symmetrie-Modus und Pipette; die
        Seiten mit eigener Sichtbarkeitslogik folgen über `experten_melder`."""
        if not an and self.vorschau.modus in (Modus.SYMMETRIE, Modus.HELLIGKEIT):
            self.modus_setzen(Modus.ZEIGER)
        expertenmodus_anwenden(an)
        self._experte_knopf_setzen(an)
        if not an and self._ebene_linie:            # einfacher Modus: Regler und Pinsel gelten der Tasche (Block 144)
            self.verlauf.abschliessen()
            self._ebene_linie = False
            self._regler_aus_einstellungen()
        if self.ergebnis is not None:
            self._anzeige_aktualisieren()           # Ebenenzeilen, Abzeichen und Linie im Bild
        self._symmetrie_knoepfe()
        self._erweitert_kurz()
        self.statusBar().melden(self.bereiche.currentIndex(), tx("erfassung.status.experte_an" if an
                                                                   else "erfassung.status.experte_aus"))

    def farbmodus_anwenden(self, name: str | None = None) -> None:
        """Farbmodus wechseln (Block 120), ohne Neustart: Tokens tauschen, beide Stylesheets und das Logo neu setzen,
        Ansichten mit eigenen Farben über `farben_neu()` nachziehen und alles neu zeichnen. Selbst gemalte Flächen
        lesen die Tokens beim Zeichnen, Symbole über ihre Engine ebenso. Ohne Namen gilt der gewählte Modus
        (für „Wie Windows“, wenn Windows wechselt)."""
        alt = dict(FARBEN)
        if not stil.modus_setzen(stil.modus() if name is None else name) and self.styleSheet() == stylesheet():
            return
        stil_anwenden()
        self.setStyleSheet(stylesheet())
        self.logo.setPixmap(logo_pixmap(28))
        stil.eintraege_umfaerben(alt)
        for w in QApplication.allWidgets():
            neu = getattr(w, "farben_neu", None)
            if callable(neu):
                neu()
        # Die Szene der Erfassung bleibt: Ihre Farben liegen über dem Foto und gelten in beiden Modi (FARBE_*)
        for w in QApplication.topLevelWidgets():
            w.update()
            for kind in w.findChildren(QWidget):
                kind.update()

    def _windows_farbschema(self, *_args) -> None:
        """Windows hat zwischen hell und dunkel gewechselt: bei „Wie Windows“ mitgehen."""
        if stil.modus() == stil.MODUS_SYSTEM:
            self.farbmodus_anwenden()

    def hauptordner_setzen(self, ordner: Path | str) -> bool:
        """Anderer Hauptordner (S66): Bibliothek und Einsatz laden neu, Verläufe und „Neu erfassen“ enden."""
        ordner = Path(ordner)
        if ordner == self.optionen.hauptordner:
            return True
        ablage = Ablage(ordner)
        if not self.bibliothek_ansicht.verlassen_ok():
            self.statusBar().showMessage(tx("erfassung.status.hauptordner_werkzeug"))
            return False
        if not self.schublade_ansicht.ablage_wechseln(ablage):
            self.statusBar().showMessage(tx("erfassung.status.hauptordner_schublade"))
            return False
        if not self.einsatz_ansicht.ablage_wechseln(ablage):
            self.statusBar().showMessage(tx("erfassung.status.hauptordner_einsatz"))
            return False
        bins_meldung = self._standardbins_umwandeln(ablage)
        if bins_meldung and self.schublade_ansicht.isVisible():
            self.schublade_ansicht.laden()          # hat beim Wechsel schon den alten Stand gelesen
        self.optionen = replace(self.optionen, hauptordner=ordner)
        optionen_schreiben(self.optionen, self.extra)
        if self.ersetzen_ziel is not None:
            self.ersetzen_ziel = None
            self._ersetzen_anzeigen()
        self.bibliothek_dienst.ablage_setzen(ablage)   # lädt neu, falls geladen; die Sitzung beginnt leer
        ansicht = self.bibliothek_ansicht
        if ansicht.bib is not None:
            ansicht.laden(ablage, einlesen=False)
        else:
            ansicht.ablage = ablage
            ansicht.verlauf.leeren()
        self.bibliotheken.ablage = ablage
        einsaetze = self.einsaetze_ansicht
        if einsaetze.ablage is not None:
            einsaetze.laden(ablage)                 # leert auch den Verlauf des Reiters
        if self.schubladen_ansicht.ablage is not None:
            self.schubladen_ansicht.laden(ablage)   # ebenso
        self.ablage_beobachter.ablage_setzen(ablage)   # Selbstaktualisierung im neuen Hauptordner (S82)
        self._verlauf_knoepfe()
        self.statusBar().melden(BEREICH_BIBLIOTHEK, tx("erfassung.status.ordner", ordner=self.ablage.hauptordner))
        self.statusBar().showMessage(saetze(tx("erfassung.status.hauptordner", ordner=ordner), bins_meldung))
        return True

    def _standardbins_umwandeln(self, ablage: Ablage) -> str:
        """Alte Standard-Bins der Schubladen in Einsätze mit Fächern umwandeln (Block 90, `standardbins_umwandeln`),
        beim Start und beim Wechsel des Hauptordners, bevor eine Ansicht die Schubladen liest. Liefert die Meldung für
        die Statuszeile, leer, wenn es nichts umzuwandeln gab."""
        try:
            return su.umwandeln(ablage).text
        except Exception as fehler:                    # noqa: BLE001 – darf Start und Wechsel nie verhindern
            return tx("erfassung.status.bins_fehler", fehler=fehler)

    def _ablage_hinweis_zeigen(self) -> None:
        hinweis, self.ablage_hinweis = self.ablage_hinweis, None
        if hinweis:
            self.hinweis_anzeigen(tx("erfassung.meldung.hauptordner_titel"), hinweis)

    def _sicherung_hinweis_zeigen(self) -> None:
        """Fehlgeschlagene Sicherung vom letzten Schließen (S68). Der Fehler wird danach gelöscht; das nächste
        Schließen versucht es erneut und merkt ihn sich, wenn es wieder scheitert."""
        s = self.optionen.sicherung
        texte = [t for t in (s.fehler1, s.fehler2) if t]
        if not texte:
            return
        self.optionen = replace(self.optionen, sicherung=replace(s, fehler1=None, fehler2=None))
        optionen_schreiben(self.optionen, self.extra)
        einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)
        self.hinweis_anzeigen(tx("erfassung.meldung.sicherung_titel"),
                              "\n\n".join(texte) + "\n\n" + tx("erfassung.meldung.sicherung_erneut"))

    def _startgroesse_setzen(self) -> None:
        """1440 × 900, auf kleineren Bildschirmen höchstens die freie Fläche (Block 132)."""
        breite, hoehe = 1440, 900
        bildschirm = QApplication.primaryScreen()
        if bildschirm is not None:
            frei = bildschirm.availableGeometry()
            rahmen = 40                                   # Titelleiste und Fensterrahmen
            breite = max(self.minimumWidth(), min(breite, frei.width()))
            hoehe = max(self.minimumHeight(), min(hoehe, frei.height() - rahmen))
        self.resize(breite, hoehe)

    def _sichern_beim_schliessen(self) -> None:
        """Automatische Sicherung (S68): nur wenn eingeschaltet, je Ziel höchstens einmal am Tag und nur bei Änderungen."""
        s = self.optionen.sicherung
        if not s.automatisch or not self.automatisch_sichern:
            return
        neu, ergebnisse = sicherung_ausfuehren(self.optionen.hauptordner, s, automatisch=True)
        if ergebnisse:
            self.optionen = replace(self.optionen, sicherung=neu)
            optionen_schreiben(self.optionen, self.extra)
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)

    def _hinweis_dialog(self, titel: str, text: str) -> None:
        QMessageBox.information(self, titel, text)

    def _foto_aus_bibliothek(self, pfad: str) -> None:
        """Herkunftsfoto eines Bibliothekseintrags in der Erfassung öffnen."""
        if not Path(pfad).is_file():
            QMessageBox.warning(self, tx("erfassung.meldung.foto_fehlt_titel"), tx("erfassung.meldung.foto_fehlt", pfad=pfad))
            return
        eintrag = self.bibliothek_ansicht.gewaehlt()
        if eintrag is not None and self.einst.referenz is Referenz.EIGEN and eintrag.herkunft.strecke is not None:
            self._massstab_vorgabe[Path(pfad).absolute()] = (eintrag.herkunft.strecke, eintrag.herkunft.strecke_mm)
        if not self.bild_laden(pfad) or eintrag is None or self.ergebnis is None:
            return
        # Das Werkzeug mit den passenden Maßen bekommt den Namen aus der Bibliothek.
        laenge, breite = eintrag.masse
        zugabe = 2 * (self.einst.offset_mm - eintrag.offset_enthalten_mm)
        abweichung = [abs(w.abmessungen.laenge_mm - zugabe - laenge) + abs(w.abmessungen.breite_mm - zugabe - breite)
                      for w in self.ergebnis.werkzeuge]
        if abweichung and min(abweichung) <= 6.0:
            index = abweichung.index(min(abweichung))
            self.werkzeug_auswaehlen(index)
            self.werkzeug_umbenennen(index, eintrag.name)

    def eintrag_weiterbearbeiten(self, kennung: str) -> bool:
        """Doppelklick in der Bibliothek (Block 95): das Herkunftsfoto so vorbereitet wie bei der Übernahme öffnen und
        die gespeicherte Kontur weiterbearbeiten; „Ersetzt …“ schreibt danach in denselben Eintrag (S13).

        Die Regler der Herkunft gelten als eigene Regler des Werkzeugs. Eine Hand-Kontur (F59) kommt unverändert als
        Hand-Kontur wieder. Eine erkannte Kontur ergibt sich neu aus Foto, Pinselstrichen und Reglern; weicht sie um
        mehr als ABWEICHUNG_WEITER_MM ab (andere Erkennung, Pinselstriche geändert), gilt die gespeicherte als
        Hand-Kontur. Fehlt das Foto oder passt kein erkanntes Werkzeug, bleibt es bei einer Meldung."""
        bib = self.bibliothek_ansicht.bib if self.bibliothek_ansicht.bib is not None else self._bibliothek()
        eintrag = bib.eintraege.get(kennung) if bib is not None else None
        if eintrag is None:
            return False
        name = eintrag.name
        if self.ersetzen_ziel is not None:                   # ein laufendes Neu erfassen endet hier
            self.ersetzen_ziel = None
            self._ersetzen_anzeigen()
        pfad = eintrag.fotopfad                             # Kopie in Bibliothek/Fotos (Block 110) oder alter Pfad
        if pfad is None or not pfad.is_file():
            QMessageBox.warning(self, tx("erfassung.meldung.foto_fehlt_titel"),
                                tx("erfassung.meldung.kein_herkunftsfoto", name=name) if pfad is None else
                                tx("erfassung.meldung.herkunftsfoto_fehlt", name=name, pfad=pfad))
            return False
        hinweise: list[str] = []
        referenz_vorher = self.einst.referenz
        try:
            bezug = Referenz(eintrag.herkunft.bezug)
        except ValueError:
            bezug = None                                     # alter Eintrag ohne Bezug: der eingestellte gilt
        if bezug is not None and bezug is not self.einst.referenz:
            # Anderer Bezug, anderes Raster: Die Kontur passt nur zum Foto, wie es bei der Übernahme vorbereitet war.
            self.einst.referenz = bezug
            self._regler_aus_einstellungen()
            hinweise.append(tx("erfassung.status.bezug_wie_uebernahme", bezug=referenz_text(bezug)))
        if bezug is Referenz.EIGEN:                         # Strecke und Länge gehören zum Foto (F60)
            self._massstab_vorgabe[pfad.absolute()] = (eintrag.herkunft.strecke, eintrag.herkunft.strecke_mm)
        if self.vorbereitet is not None and self.vorbereitet.pfad == pfad:
            self.vorbereitet.korrektur_speichern()         # Pinselstriche des offenen Fotos nicht verlieren
        if not self.bild_laden(pfad):
            if self.einst.referenz is not referenz_vorher:
                self.einst.referenz = referenz_vorher
                self._regler_aus_einstellungen()
            return False
        v = self.vorbereitet
        if self.ergebnis is None:                           # eigener Maßstab ohne Strecke (alter Eintrag, F60)
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.erst_massstab"))
            return False

        def abbrechen(text: str) -> bool:
            v.profile[:] = [p for p in v.profile if p is not profil]
            v.handkonturen[:] = [h for h in v.handkonturen if h is not hand]
            v.symmetrien[:] = [s for s in v.symmetrien if s is not sym]
            v.linien[:] = [l for l in v.linien if l is not ebene]
            self.neu_rechnen()
            QMessageBox.warning(self, tx("erfassung.meldung.kontur_fehlt_titel"), text)
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.kontur_nicht_uebernommen", name=name))
            return False

        profil = hand = sym = ebene = None
        im_foto = kontur_im_foto(eintrag)                   # ohne den Versatz vom Angleichen beim Ersetzen
        index = werkzeug_zur_kontur(self.ergebnis.werkzeuge, im_foto, v.entzerrt.bild.shape[:2])
        if index is None:
            return abbrechen(tx("erfassung.meldung.kontur_nicht_im_foto", name=name))
        anker = punkt_im_werkzeug(self.ergebnis.werkzeuge[index].werkzeug.aussen)
        teil = einstellungen_aus_herkunft(eintrag.herkunft.einstellungen, WerkzeugEinstellungen.aus(self.einst))
        if eintrag.hand:
            teil.offset_mm = eintrag.offset_enthalten_mm    # damit „Ersetzt …“ den Offset der Kontur wieder vermerkt
        profil = Profil(anker, teil)
        v.profile.append(profil)
        if eintrag.hand:
            hand = Handkontur(anker, im_foto, v.korrektur.stand())
            v.handkonturen.append(hand)
        if eintrag.herkunft.symmetrie is not None:
            # Block 142: die Achse kommt mit, vor dem Rechnen, sonst gälte die gespiegelte Kontur als Abweichung
            a0_mm, a1_mm, seite_mm = eintrag.herkunft.symmetrie
            a0, a1 = mm_nach_px(np.array([a0_mm, a1_mm], dtype=float), v.entzerrt.bild.shape[0])
            sym = Symmetrie(anker, (float(a0[0]), float(a0[1])), (float(a1[0]), float(a1[1])),
                            seite_aus_mm(seite_mm))
            v.symmetrien.append(sym)
        # Block 144: die Linienebene am selben Anker, ebenfalls vor dem Rechnen
        ebene = linie_wiederherstellen(v, eintrag, anker, WerkzeugEinstellungen.aus(self.einst))
        self.neu_rechnen(Stufe.FEIN)
        index = self._werkzeug_bei(*anker)
        if index is None or (hand is not None and self.ergebnis.werkzeuge[index].hand is not hand):
            return abbrechen(tx("erfassung.meldung.kontur_nicht_wieder", name=name))
        w = self.ergebnis.werkzeuge[index]
        if hand is None:
            abweichung = kontur_abweichung_mm(w.rohkontur, im_foto)
            if abweichung > ABWEICHUNG_WEITER_MM:
                kontur = kontur_kopie(im_foto)
                if abs(teil.offset_mm) > 1e-9:            # die Hand-Kontur enthält den Offset wie die fertige Kontur
                    kontur = vereinfachen(offset_punkte(kontur_abtasten(kontur), teil.offset_mm),
                                          max(teil.toleranz_mm, TOLERANZ_MIN_MM), teil.darstellung)
                if w.symmetrie is not None:                # Block 142: mit Achse gleich gespiegelt
                    kontur = symmetrisch_machen(kontur, w.symmetrie, v.entzerrt.bild.shape[0]) or kontur
                hand = Handkontur(anker, kontur, v.korrektur.stand())
                v.handkonturen.append(hand)
                w.kontur, w.hand = kontur_kopie(kontur), hand
                w.abmessungen = abmessungen(kontur_abtasten(kontur))
                hinweise.append(tx("erfassung.status.abweichung", wert=zahl(abweichung)))
        if ebene is not None:
            # Weicht die gerechnete Linie ab (oder fehlt sie), gilt die gespeicherte als Hand-Kontur der Linie
            abweichung = linie_abgleichen(v, w, eintrag, ABWEICHUNG_WEITER_MM)
            if abweichung is not None:
                if np.isfinite(abweichung):
                    hinweise.append(tx("erfassung.status.linie_abweichung", wert=zahl(abweichung)))
                else:                                       # Linie im Foto nicht gefunden: die gespeicherte gilt
                    hinweise.append(tx("erfassung.status.linie_nicht_gefunden"))
                self.neu_rechnen(Stufe.FEIN)
                index = self._werkzeug_bei(*anker)
                if index is None:
                    return abbrechen(tx("erfassung.meldung.kontur_nicht_wieder", name=name))
                w = self.ergebnis.werkzeuge[index]
        if name_fuer(v.namen, w.werkzeug.aussen) is None:
            v.namen.append(Werkzeugname(anker, name))
        self.werkzeug_auswaehlen(index)
        self.neu_erfassen_beginnen(kennung)
        self.modus_setzen(Modus.FEINSCHLIFF)
        self.statusBar().melden(BEREICH_ERFASSUNG, saetze(tx("erfassung.status.weiterbearbeiten", name=name),
                                                          *hinweise))
        return True

    # Neu erfassen eines Bibliothekseintrags (Suite S13)

    def _ersetzen_name(self) -> str | None:
        bib = self.bibliothek_ansicht.bib
        if self.ersetzen_ziel is None or bib is None or self.ersetzen_ziel not in bib.eintraege:
            return None
        return bib.eintraege[self.ersetzen_ziel].name

    def neu_erfassen_beginnen(self, kennung: str) -> None:
        """Ziel merken und in die Erfassung: dort ersetzt das gewählte Werkzeug Kontur und Bild des Eintrags."""
        self.ersetzen_ziel = kennung
        self.bereich_setzen(BEREICH_ERFASSUNG)
        self._ersetzen_anzeigen()
        name = self._ersetzen_name() or ""
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.neu_erfassen", name=name))

    def neu_erfassen_abbrechen(self) -> None:
        self.ersetzen_ziel = None
        self._ersetzen_anzeigen()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.neu_erfassen_abgebrochen"))

    def _ersetzen_anzeigen(self) -> None:
        name = self._ersetzen_name()
        if name is None:
            self.ersetzen_ziel = None
        aktiv = self.ersetzen_ziel is not None
        if aktiv:
            self.label_ersetzen.setText(tx("erfassung.bild.ersetzen", name=name))
            self.knopf_bibliothek.setToolTip(tx("erfassung.fuss.ersetzt_tipp", name=name))
        else:
            self.knopf_bibliothek.setToolTip(tx("erfassung.fuss.bibliothek_tipp_lang"))
        self._bibliothek_knopf_beschriften()
        self.hinweis_ersetzen.setVisible(aktiv)
        self.knopf_neuer_einsatz.setEnabled(not aktiv and bool(self._erfassung_indizes()))
        self.bildflaeche.anordnen()

    def eintrag_ersetzen(self, index: int) -> bool:
        """Werkzeug `index` ersetzt Kontur, Bild und Herkunft des Ziels; danach zeigt die Bibliothek das Ergebnis."""
        if self.ergebnis is None or self.ersetzen_ziel is None:
            return False
        self._fein_sicherstellen()
        if not self._verwaiste_linien_ok([index]):
            return False
        self._korrektur_sichern()
        ansicht = self.bibliothek_ansicht
        if ansicht.bib is None or ansicht.ablage != self.ablage:
            ansicht.laden(self.ablage, einlesen=False)
        neu, bild = eintrag_aus_erkennung(self.ergebnis, index)
        alt = ansicht.bib.eintraege.get(self.ersetzen_ziel) if ansicht.bib is not None else None
        entfernt, neues_foto = self._linie_ueberschreiben(alt, neu, index)
        # vor dem Schreiben in die Gruppe „Diese Sitzung“ (S77), damit das Signal sie schon mitbringt
        dienst = self.bibliothek_dienst
        vorher = list(dienst.sitzung)
        dienst.sitzung_merken([self.ersetzen_ziel], melden=False)
        if not ansicht.eintrag_ersetzen(self.ersetzen_ziel, neu, bild, linie_entfernt=entfernt):
            dienst.sitzung[:] = vorher
            QMessageBox.warning(self, tx("erfassung.meldung.neu_erfassen_fehlgeschlagen"), ansicht.letzte_meldung)
            self._ersetzen_anzeigen()                   # Ziel inzwischen gelöscht: zurück zum normalen Übernehmen
            return False
        kennung, self.ersetzen_ziel = self.ersetzen_ziel, None
        self._ersetzen_anzeigen()
        self.bereich_setzen(BEREICH_BIBLIOTHEK)
        ansicht.eintrag_waehlen(kennung)
        self.statusBar().showMessage(saetze(ansicht.letzte_meldung,
                                            tx("erfassung.status.linie_neues_foto") if neues_foto else ""))
        return True

    # Über PasstScho, Versionssuche, Spendenhinweis (Block 138)

    def ueber_oeffnen(self) -> gui_ueber.UeberDialog:
        """Dialog „Über PasstScho“; `ueber_zeigen(dialog)` ist für Tests ersetzbar (Standard: modal)."""
        dialog = gui_ueber.UeberDialog(QApplication.activeModalWidget() or self, self.versionspruefer)
        self.ueber_zeigen(dialog)
        return dialog

    def _optionen_speichern(self, **felder) -> None:
        self.optionen = replace(self.optionen, **felder)
        optionen_schreiben(self.optionen, self.extra)
        einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)

    def netz_und_hinweise_starten(self, heute=None) -> None:
        """Beim Start des echten Programms: Hinweise erlauben. Beim allerersten Start nur der Hinweis, dass PasstScho
        einmal am Tag bei GitHub fragt (ohne Suche, damit man vorher abschalten kann); danach höchstens einmal am Tag
        die Suche im Hintergrund, wenn sie eingeschaltet ist. Das Datum zählt beim Versuch, nicht erst bei Erfolg."""
        self.programm_hinweise = True
        if not self.optionen.netzhinweis_gezeigt:
            self._optionen_speichern(netzhinweis_gezeigt=True)
            self._netzhinweis_zeigen()
            return
        if self.optionen.versionssuche and vs.faellig(self.optionen.versionssuche_letzte, heute):
            self._optionen_speichern(versionssuche_letzte=(heute or date.today()).isoformat())
            self._suche_automatisch = True
            self.versionspruefer.starten()

    def _netzhinweis_zeigen(self) -> gui_ueber.SchwebenderHinweis:
        h = gui_ueber.SchwebenderHinweis("netz", tx("ueber.hinweis.netz"))
        h.knopf("ok", tx("ueber.hinweis.netz_ok"), haupt=True)
        h.knopf("optionen", tx("ueber.hinweis.netz_optionen"), self._optionen_allgemein)
        return self.hinweise.zeigen(h)

    def _optionen_allgemein(self) -> None:
        OptionenDialog.zuletzt = "allgemein"
        self.optionen_oeffnen()

    def optionen_bereich_oeffnen(self, bereich: str) -> bool:
        """Optionen mit dem Bereich `bereich` öffnen (z. B. "drucker" aus der Gruppe „Farben“ im Einsatz, Block 140)."""
        if bereich in OptionenDialog.BEREICHE:
            OptionenDialog.zuletzt = bereich
        return self.optionen_oeffnen()

    def _version_gefunden(self, ergebnis: vs.Ergebnis) -> None:
        """Ergebnis der Suche (GUI-Thread). Hinweis nur bei neuer Version, nur für die Suche beim Start (das Ergebnis
        von „Jetzt suchen“ zeigt der Dialog „Über“) und nur, wenn die Suche noch eingeschaltet ist; sonst still."""
        if not shiboken6.isValid(self):
            return
        automatisch, self._suche_automatisch = self._suche_automatisch, False
        if not automatisch or ergebnis.status != vs.NEU or not self.programm_hinweise or not self.optionen.versionssuche:
            return
        h = gui_ueber.SchwebenderHinweis("version", tx("ueber.hinweis.neu", version=vs.anzeige(ergebnis.version)))
        h.knopf("download", tx("ueber.hinweis.download"), lambda: gui_ueber.link_oeffnen(ergebnis.url), haupt=True)
        h.knopf("zu", tx("ueber.hinweis.schliessen"))
        self.hinweise.zeigen(h)

    def export_gezaehlt(self) -> None:
        """Ein Export ist geschrieben (`gui_exportdialog.export_erledigt`): zählen und, wenn fällig, den
        Spendenhinweis zeigen (einmal nach dem 10. Export, danach höchstens einmal je neuer Version)."""
        o = self.optionen
        exporte = o.exporte + 1
        if self.programm_hinweise and vs.spendenhinweis_faellig(exporte, o.spendenhinweis_version,
                                                                o.spendenhinweis_aus):
            self._optionen_speichern(exporte=exporte, spendenhinweis_version=__version__)
            self._spendenhinweis_zeigen()
        else:
            self._optionen_speichern(exporte=exporte)

    def _spendenhinweis_zeigen(self) -> gui_ueber.SchwebenderHinweis:
        h = gui_ueber.SchwebenderHinweis("spende", tx("ueber.hinweis.spende"))
        h.bild_knopf(gui_ueber.kofi_knopf())
        h.knopf("aus", tx("ueber.hinweis.spende_aus"), lambda: self._optionen_speichern(spendenhinweis_aus=True))
        h.knopf("zu", tx("ueber.hinweis.schliessen"))
        return self.hinweise.zeigen(h)

    # Aufnahmehinweis (Suite S3)

    def _aufnahmehinweis_zeigen(self) -> None:
        if self._aufnahmehinweis_gezeigt or self.extra.get("aufnahmehinweis", True) is False:
            return
        self._aufnahmehinweis_gezeigt = True
        self.hinweis_aufnahme.show()
        self.bildflaeche.anordnen()

    def aufnahmehinweis_schliessen(self, dauerhaft: bool = False) -> None:
        self.hinweis_aufnahme.hide()
        if dauerhaft:
            self.extra["aufnahmehinweis"] = False
            einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)
        self.bildflaeche.anordnen()

    def _regler_geaendert(self, *_args) -> None:
        """Regler oder Schalter verstellt: Zustand übernehmen, als Schritt merken, Ergebnis gilt als veraltet."""
        if self._reglersperre:
            return
        vorher = self._zustand()
        self._einstellungen_aus_reglern()
        nachher = self._zustand()
        if vorher == nachher:
            return
        self._merken(tx("erfassung.verlauf.regler"), lambda: self._zustand_setzen(vorher), lambda: self._zustand_setzen(nachher),
                     kennung=("regler", id(self.sender())))
        self._gilt_anzeigen()
        self._helligkeit_beschriften()
        experten_hinweise_aktualisieren()
        if self.vorbereitet is not None:
            self._veraltet_setzen(True)

    def _exportknopf_anpassen(self) -> None:
        """Export geht, sobald ein Bild offen ist; die Formate wählt der Export-Dialog (Block 114). Die Hauptaktion
        nennt die Zahl der Werkzeuge, die sie übernimmt."""
        self.knopf_export.setEnabled(self.vorbereitet is not None and not self.vorbereitet.massstab_fehlt)
        self.knopf_bibliothek.setEnabled(bool(self._bibliothek_indizes()))
        self.knopf_neuer_einsatz.setEnabled(bool(self._erfassung_indizes()) and self.ersetzen_ziel is None)
        self._bibliothek_knopf_beschriften()
        if self.ergebnis is None:
            self.label_anzahl.setText("")
            return
        aktiv, gesamt = len(self.ergebnis.aktive), len(self.ergebnis.werkzeuge)
        self.label_anzahl.setText(tx("erfassung.liste.anzahl", aktiv=aktiv, gesamt=gesamt))

    def _bibliothek_knopf_beschriften(self) -> None:
        """Hauptaktion: „N Werkzeuge in Bibliothek übernehmen“ (das gewählte oder alle angehakten), beim Neu erfassen
        „Ersetzt <Name>“."""
        name = self._ersetzen_name() if self.ersetzen_ziel is not None else None
        if name is not None:
            # ein langer Name verbreitert den Fuß nicht (Inspektor 380 px), er wird gekürzt
            breite = BREITE_INSPEKTOR - 2 * 16 - 2 * 16
            self.knopf_bibliothek.setText(QFontMetrics(self.knopf_bibliothek.font()).elidedText(
                tx("erfassung.fuss.ersetzt", name=name), Qt.ElideRight, breite))
            return
        n = len(self._bibliothek_indizes())
        self.knopf_bibliothek.setText(tx("erfassung.fuss.bibliothek_n", n=n) if n else tx("erfassung.fuss.bibliothek"))

    def _exportschalter_geaendert(self, *_args) -> None:
        if self._reglersperre:
            return
        self._exportknopf_anpassen()
        vorher = self._zustand()
        self._einstellungen_aus_reglern()
        nachher = self._zustand()
        if vorher != nachher:
            self._merken(tx("erfassung.verlauf.einstellung"), lambda: self._zustand_setzen(vorher),
                         lambda: self._zustand_setzen(nachher),
                         kennung=("einstellung", id(self.sender())), rechnen=False)

    def _veraltet_setzen(self, veraltet: bool) -> None:
        """Regler verstellt: Neurechnen gedrosselt anstoßen (F51); jede Bewegung wirkt live."""
        self.veraltet = veraltet
        bereit = self.vorbereitet is not None and not self.vorbereitet.massstab_fehlt
        self.knopf_erkennung.setEnabled(bereit)
        self.feintimer.stop()
        if veraltet and bereit:
            self.rechentimer.start()

    def erkennung_starten(self) -> None:
        """Knopf (F5): rechnet sofort mit den aktuellen Reglern, gleich mit Feinabgleich (F51)."""
        if self.vorbereitet is None:
            return
        self.verlauf.abschliessen()
        self.neu_rechnen(Stufe.FEIN)

    def _referenzfelder_anpassen(self) -> None:
        """Quadratkontrolle bei Referenz Quadrat erzwungen; die Felder des eigenen Maßstabs nur bei diesem Bezug."""
        referenz = self.auswahl_referenz.currentData()
        if referenz is Referenz.QUADRAT:
            self.schalter_quadrat.setChecked(True)
        self._sperrgrund(self.schalter_quadrat, referenz is not Referenz.QUADRAT,
                         tx("erfassung.massstab.kontrolle_tipp"), tx("erfassung.massstab.kontrolle_gesperrt"))
        self.rahmen_strecke.setVisible(referenz is Referenz.EIGEN)
        self._strecke_anzeigen()

    def _entzerrung_umgeschaltet(self, *_args) -> None:
        if self._reglersperre:
            return
        self._reglersperre = True
        self._referenzfelder_anpassen()
        self._reglersperre = False
        self._einstellungen_aus_reglern()
        if self.vorbereitet is None:
            return
        # Anderes Bildraster: Bild neu vorbereiten. Korrekturen passen dann nicht mehr.
        self.bild_laden(self.vorbereitet.pfad)

    def _quadrat_verwenden_umgeschaltet(self, an: bool) -> None:
        if self._reglersperre:
            return
        self._einstellungen_aus_reglern()
        if self.vorbereitet is not None and not self.vorbereitet.massstab_fehlt:
            quadrat_umschalten(self.vorbereitet, an)
            self.neu_rechnen()

    def alles_zuruecksetzen(self) -> None:
        """Alles auf Anfang wie nach dem Öffnen des Bildes (F37), als ein Schritt im Verlauf.

        Regler und Schalter auf Standard, Empfindlichkeit auf den Vorschlag des Scans (F13), eigene Regler
        der Werkzeuge, Pinselstriche und Messstrecken weg, das Quadrat neu gesucht (eine
        Wahl per Klick verfällt), alle Werkzeuge im Export. Bezug und Sollmaß gehören zum Foto und bleiben.
        """
        v = self.vorbereitet
        standard = Einstellungen(referenz=self.einst.referenz, quadrat_soll_mm=self.einst.quadrat_soll_mm)
        if v is not None and v.empfindlichkeit_vorschlag is not None:
            standard.empfindlichkeit = v.empfindlichkeit_vorschlag
        if v is None or v.massstab_fehlt:               # ohne Maßstab gibt es nur die Regler (F60)
            self.einst = standard
            self._regler_aus_einstellungen()
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.standard"))
            return

        vorher = self._zustand()
        k = v.korrektur
        mit_korrektur = not k.leer
        # Block 144: Linienebenen samt ihren Pinselstrichen fallen nur im Expertenmodus weg; im einfachen Modus sind
        # sie nicht bearbeitbar und bleiben, wie sie sind
        experte = expertenmodus_aktiv()
        linien_standard = [] if experte else [l.kopie() for l in v.linien]
        # je behaltener Linie der Umriss ihres Werkzeugs: ohne die eigenen Regler der Tasche (etwa Gummiband) kann
        # der Anker danach neben dem Werkzeug liegen, dann wird er im selben Werkzeug neu gesetzt
        linien_werkzeug = ([] if experte or self.ergebnis is None else
                           [(w.linienebene.punkt, w.werkzeug.aussen.copy()) for w in self.ergebnis.werkzeuge
                            if w.linienebene is not None])
        kl = v.korrektur_linie
        mit_linienkorrektur = experte and kl is not None and not kl.leer
        messungen_vorher = list(self.messungen)
        hand_vorher = [h.kopie() for h in v.handkonturen]
        sym_vorher = [s.kopie() for s in v.symmetrien]
        quadrat_vorher = v.quadrat
        klick_vorher = v.quadrat_klick
        quadrat_standard = quadrat_finden(v.erkennungsbild)
        ausgeschlossen = ([punkt_im_werkzeug(w.werkzeug.aussen) for w in self.ergebnis.werkzeuge if not w.aktiv]
                          if self.ergebnis is not None else [])

        def gleiches_quadrat() -> bool:
            if quadrat_vorher is None or quadrat_standard is None:
                return quadrat_vorher is quadrat_standard
            return bool(np.allclose(quadrat_vorher.ecken, quadrat_standard.ecken, atol=1.0))

        if (vorher == (standard, [], linien_standard) and not mit_korrektur and not mit_linienkorrektur and not messungen_vorher
                and not ausgeschlossen
                and not hand_vorher and not sym_vorher and gleiches_quadrat()):
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.schon_standard"))
            return

        def aktiv_setzen(punkte: list[tuple[float, float]]) -> None:
            if self.ergebnis is not None:
                for w in self.ergebnis.werkzeuge:
                    w.werkzeug.aktiv = not any(cv2.pointPolygonTest(w.werkzeug.aussen, p, False) >= 0 for p in punkte)

        def anwenden(erstmals: bool = False) -> None:
            if mit_korrektur:
                k.loeschen() if erstmals else k.wiederholen()
            if mit_linienkorrektur:
                kl.loeschen() if erstmals else kl.wiederholen()
            v.quadrat = quadrat_standard
            v.quadrat_klick = None                   # Standard: automatisch gefundenes Quadrat
            v.handkonturen.clear()
            v.symmetrien.clear()
            self.messungen.clear()
            self._messungen_zeichnen()
            aktiv_setzen([])                         # vor dem Rechnen: neu_rechnen übernimmt die Auswahl
            self._zustand_setzen((standard, [], linien_standard))
            self.neu_rechnen()
            if linien_werkzeug and self._linien_neu_verankern(linien_werkzeug):
                self.neu_rechnen()

        def zurueck() -> None:
            if mit_korrektur:
                k.rueckgaengig()
            if mit_linienkorrektur:
                kl.rueckgaengig()
            v.quadrat = quadrat_vorher
            v.quadrat_klick = klick_vorher
            v.handkonturen[:] = [h.kopie() for h in hand_vorher]
            v.symmetrien[:] = [s.kopie() for s in sym_vorher]
            self.messungen[:] = messungen_vorher
            self._messungen_zeichnen()
            self._zustand_setzen(vorher)
            self.neu_rechnen()
            aktiv_setzen(ausgeschlossen)

        anwenden(erstmals=True)
        # Die Schritte rechnen selbst neu (die Export-Auswahl muss danach gesetzt werden): nur neu zeichnen.
        self._merken(tx("erfassung.verlauf.zuruecksetzen"), zurueck, anwenden, rechnen=False)
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.zurueckgesetzt"))

    def auf_alle_uebertragen(self) -> None:
        """Regler des gewählten Werkzeugs gelten für alle (F50); eigene Regler aller Werkzeuge fallen weg."""
        if self.vorbereitet is None or self.ergebnis is None or self.auswahl is None or self.linie_gewaehlt():
            return                                  # Regler einer Linienebene gelten nie für alle Taschen (Block 144)
        vorher = self._zustand()
        quelle = self._wirksame()
        einst = replace(self.einst)
        quelle.anwenden(einst)
        self.einst = einst
        self.vorbereitet.profile.clear()
        nachher = self._zustand()
        if vorher == nachher:
            return
        self._merken(tx("erfassung.verlauf.auf_alle"), lambda: self._zustand_setzen(vorher),
                     lambda: self._zustand_setzen(nachher))
        name = self._werkzeugname(self.auswahl)
        self.neu_rechnen()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.regler_fuer_alle", name=name))

    def _schliessen_klaeren(self) -> bool:
        """Werkzeug, Planer und Einsatz mit ungespeicherten Änderungen (Block 102b, Block 108): erst alle Antworten
        einholen, dann handeln. Abbrechen bei einer lässt alles, wie es ist. Gespeichert wird zuerst, verworfen
        erst, wenn alles Speichern geklappt hat."""
        werkzeug = self.bibliothek_ansicht.verlassen_antwort()
        if werkzeug not in ("ok", "speichern", "verwerfen"):
            return False
        plan = self.schublade_ansicht.verlassen_antwort()
        if plan not in ("ok", "speichern", "verwerfen"):
            return False
        einsatz = self.einsatz_ansicht.schliessen_antwort()
        if einsatz not in ("ok", "speichern", "verwerfen"):
            return False
        if werkzeug == "speichern" and not self.bibliothek_ansicht.verlassen_ausfuehren(werkzeug):
            return False
        if plan == "speichern" and not self.schublade_ansicht.verlassen_ausfuehren(plan):
            return False
        if einsatz == "speichern" and not self.einsatz_ansicht.schliessen_ausfuehren(einsatz):
            return False
        if plan == "verwerfen":
            self.schublade_ansicht.verlassen_ausfuehren(plan)
        if werkzeug == "verwerfen":
            self.bibliothek_ansicht.verlassen_ausfuehren(werkzeug)
        return True

    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            schliessen = self._schliessen_klaeren()
        except Exception as fehler:                     # noqa: BLE001 – lieber offen bleiben als Daten verlieren
            log.warning("Rückfrage beim Schließen gescheitert", exc_info=fehler)
            QMessageBox.warning(self, tx("erfassung.meldung.schliessen_abgebrochen"),
                                tx("erfassung.meldung.schliessen_fehler", fehler=fehler))
            schliessen = False
        if not schliessen:
            event.ignore()
            return
        self.rechentimer.stop()
        self.feintimer.stop()
        self.einsatz_ansicht.beenden()
        self._einstellungen_aus_reglern()
        if gruppen_zustand or "gruppen" in self.extra:
            self.extra["gruppen"] = dict(gruppen_zustand)      # Klappzustand der Gruppen (Block 113)
        self._hilfe_beim_schliessen()
        einstellungen_speichern(self.einst, self.extra, self.einstellungsdatei)
        if self.vorbereitet is not None:
            self.vorbereitet.korrektur_speichern()
        self._sichern_beim_schliessen()
        super().closeEvent(event)

    # Bild laden und rechnen

    def bild_oeffnen_dialog(self) -> None:
        start = self.extra.get("letzter_ordner", "")
        pfad, _ = QFileDialog.getOpenFileName(self, tx("erfassung.meldung.bild_oeffnen"), start,
                                              tx("erfassung.meldung.bild_filter"))
        if pfad:
            self.bild_laden(pfad)

    def bild_laden(self, pfad: str | Path) -> bool:
        pfad = Path(pfad).absolute()            # relativ (Programmstart mit foto.jpg) taugt nicht als Herkunft (Block 110)
        schritt("Erfassung", f"Bild laden {pfad}")
        if self.vorbereitet is not None and self.vorbereitet.pfad != pfad:
            self.vorbereitet.korrektur_speichern()
        alt = self.vorbereitet
        if alt is not None and alt.original is not None:   # eigener Maßstab gehört zum Foto (F60)
            self._massstab_je_foto[alt.pfad] = (alt.strecke, alt.strecke_mm)
        self.bezugtimer.stop()
        self._bezug_temp = None
        self._sym_vorschlag = None
        self._sym_klick1 = None
        vorgabe = self._massstab_vorgabe.pop(pfad, None)
        if vorgabe is None or vorgabe == (None, None):
            vorgabe = self._massstab_je_foto.get(pfad, (None, None))
        strecke, strecke_mm = vorgabe
        if strecke is None and strecke_mm is None and self.einst.referenz is Referenz.EIGEN:
            strecke_mm, self._strecke_mm_vorab = self._strecke_mm_vorab, None     # vorab eingegeben: nur einmal
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.lade", datei=pfad.name))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.vorbereitet = vorbereiten(pfad, self.einst.quadrat_soll_mm, self.einst.referenz,
                                           self.einst.quadrat_verwenden, auto_empfindlichkeit=True,
                                           strecke=strecke, strecke_mm=strecke_mm)
        except (KeinQuadratGefunden, OSError, ValueError) as fehler:
            QApplication.restoreOverrideCursor()
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.nicht_verarbeitet"))
            QMessageBox.warning(self, tx("erfassung.meldung.bild_unbrauchbar"), str(fehler))
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.ergebnis = None
        self.auswahl = None
        self._auswahl_punkt = None
        self._ebene_linie = False
        self._linien_entfernt = []
        self.verlauf.leeren()
        if self.bereiche.currentIndex() != BEREICH_ERFASSUNG:
            self.bereich_setzen(BEREICH_ERFASSUNG)      # ein geöffnetes Foto zeigt immer die Erfassung
        self._verlauf_knoepfe()
        self.messungen.clear()
        self._messung_items = []
        self._bezug_items = []
        self._bezug_gewaehlt = None
        self._feld_strecke_setzen(self.vorbereitet.strecke_mm)
        if not self._in_fotoablage(pfad):
            self.extra["letzter_ordner"] = str(pfad.parent)   # der Öffnen-Dialog soll nicht in Bibliothek/Fotos landen
        self.label_datei.setText(pfad.name)
        self.label_datei.setToolTip(str(pfad))
        self.vorschau.bild_setzen(_bgr_zu_pixmap(self.vorbereitet.entzerrt.bild))
        self._schritte_anpassen()                   # Startzustand verlassen (UI6)
        self._exportknopf_anpassen()
        # Startwert je Bild aus dem Scan (F13). Nur das allgemeine Feld: Profile sind nach dem Laden leer.
        # Kein Verlaufsschritt, der Wert ist Teil des Ladens.
        vorschlag = self.vorbereitet.empfindlichkeit_vorschlag
        if vorschlag is not None:
            self.einst.empfindlichkeit = vorschlag
            self._regler_aus_einstellungen()
        self.neu_rechnen()
        if vorschlag is not None:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.empfindlichkeit",
                                                          prozent=round(100 * vorschlag)))
        if not self.vorbereitet.korrektur.leer:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.korrekturen"))
        if self.vorbereitet.massstab_fehlt:
            # Eigener Maßstab ohne Strecke oder Länge (F60): Messwerkzeug im Modus Bezugsstrecke, Schritt Maßstab
            self._schritt_oeffnen(0)
            if self.vorbereitet.strecke is None:
                self.modus_setzen(Modus.BEZUGSSTRECKE)
            self._ohne_massstab_anzeigen()
        elif self.vorschau.modus is Modus.BEZUGSSTRECKE and not self._eigen():
            self.modus_setzen(Modus.ZEIGER)
        self._strecke_anzeigen()
        self._aufnahmehinweis_zeigen()
        return True

    def neu_rechnen(self, stufe: Stufe = Stufe.GROB) -> None:
        """Rechnet mit den aktuellen Reglern. GROB (live) stößt danach den Feintimer an, FEIN nicht (F51).

        Berührt den Verlauf nicht: ein Reglerzug bleibt ein Schritt, auch wenn dazwischen fein gerechnet wird.
        """
        self.rechentimer.stop()
        self.feintimer.stop()
        if self.vorbereitet is None:
            return
        if self.vorbereitet.massstab_fehlt:             # kein Maßstab, kein Maß (F60)
            self.ergebnis = None
            self._regler_aus_einstellungen()
            self._veraltet_setzen(False)
            self._ohne_massstab_anzeigen()
            return
        aktiv_vorher = None
        ausgeschlossen: list[tuple[float, float]] = []
        if self.ergebnis is not None:
            aktiv_vorher = {i: w.aktiv for i, w in enumerate(self.ergebnis.werkzeuge)}
            # Über einen Punkt im Werkzeug wiederfinden: Der Feinabgleich ändert Flächen leicht,
            # dabei kann sich die Reihenfolge (nach Fläche) oder die Anzahl ändern.
            ausgeschlossen = [punkt_im_werkzeug(w.werkzeug.aussen) for w in self.ergebnis.werkzeuge if not w.aktiv]
        if stufe is Stufe.FEIN:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinabgleich"))
            self.statusBar().repaint()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.ergebnis = analysieren(self.vorbereitet, self.einst, aktiv_vorher, stufe=stufe)
        finally:
            QApplication.restoreOverrideCursor()
        self._sym_vorschlag = None                      # Umriss neu: der Achsvorschlag wird neu gesucht (Block 142)
        if ausgeschlossen:
            for w in self.ergebnis.werkzeuge:
                w.werkzeug.aktiv = not any(cv2.pointPolygonTest(w.werkzeug.aussen, p, False) >= 0
                                           for p in ausgeschlossen)
        # Die Auswahl über ihren Punkt wiederfinden: Indizes verschieben sich, wenn Teile verschmelzen.
        self.auswahl = self._werkzeug_bei(*self._auswahl_punkt) if self._auswahl_punkt is not None else None
        if self.auswahl is None:
            self._auswahl_punkt = None
        self._regler_aus_einstellungen()
        self._veraltet_setzen(False)
        self._anzeige_aktualisieren()
        if stufe is Stufe.GROB:
            self.feintimer.start()                  # erst nach _veraltet_setzen, das ihn stoppt

    def _feinabgleich(self) -> None:
        """Feintimer: fein rechnen, die Meldung der letzten Aktion (Rückgängig, Pipette …) bleibt stehen."""
        if (self.vorschau._zug_index is not None or self.vorschau._bezug_zug is not None
                or self.vorschau._bezug_start is not None or self.vorschau._sym_zug is not None):
            self.feintimer.start()                  # nicht mitten im Ziehen eines Punkts oder einer Strecke
            return
        meldung = self.statusBar().meldung(BEREICH_ERFASSUNG)
        art = self.statusBar().art(BEREICH_ERFASSUNG)
        self.neu_rechnen(Stufe.FEIN)
        if meldung and art != "bereit":
            self.statusBar().melden(BEREICH_ERFASSUNG, meldung, art)

    # Manuelle Korrektur

    def pinselstrich(self, punkte: list[tuple[float, float]]) -> None:
        """Pinselstrich (linke Maustaste): übermalte Pixel sind immer Werkzeug."""
        if self.vorbereitet is None:
            return
        if self.vorbereitet.massstab_fehlt:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.erst_massstab"))
            return
        k = self._aktive_korrektur()                # Linienebene gewählt: in die Korrektur der Linie (Block 144)
        # Symmetrie (Block 142): was auf der Spiegelseite gemalt ist, landet gespiegelt auf der Arbeitsseite
        flaeche = self.symmetrie_falten(strich_maske(punkte, self.einst.pinsel_mm, (k.hoehe, k.breite)), punkte)
        flaeche = self._linienbereich(flaeche)
        if k.flaeche_anwenden(flaeche, Ziel.WERKZEUG):
            self._korrektur_merken(tx("erfassung.verlauf.pinsel"), k)
            self.neu_rechnen()

    def radieren(self, punkte: list[tuple[float, float]]) -> None:
        """Radierer (rechte Maustaste): entfernt Pinselstriche unter dem Strich."""
        if self.vorbereitet is None or self.vorbereitet.massstab_fehlt:
            return
        k = self._aktive_korrektur()
        # Symmetrie (Block 142): löscht auf beiden Seiten der Achse (Strich und Spiegelbild)
        flaeche = self.symmetrie_falten(strich_maske(punkte, self.einst.pinsel_mm, (k.hoehe, k.breite)), punkte,
                                        beide=True)
        flaeche = self._linienbereich(flaeche)
        if k.radieren_flaeche(flaeche):
            self._korrektur_merken(tx("erfassung.verlauf.radierer"), k)
            self.neu_rechnen()
        else:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.radierer_leer"))

    def _linienbereich(self, flaeche: np.ndarray) -> np.ndarray:
        """Ist die Linie gewählt, wirken Pinsel und Radierer nur im Bereich des gewählten Werkzeugs
        (`korrektur.werkzeug_bereich`, Block 144): was darüber hinausgeht, fällt weg. Die Linienkorrektur ist eine für
        alle Werkzeuge; so landet nichts im Bereich eines Nachbarn."""
        if not self.linie_gewaehlt() or self.ergebnis is None:
            return flaeche
        bereich = werkzeug_bereich_px(self.ergebnis, self.auswahl)
        if bereich.shape != flaeche.shape:
            return flaeche
        return cv2.bitwise_and(flaeche, bereich)

    def rueckgaengig(self) -> None:
        ansicht = self._bereich_ansicht()
        if ansicht is not None:
            ansicht.rueckgaengig()                      # meldet selbst in der Statuszeile
            self._verlauf_knoepfe()
            return
        schritt = self.verlauf.rueckgaengig()
        self._verlauf_knoepfe()
        self.statusBar().showMessage(tx("erfassung.status.rueckgaengig", schritt=schritt.name) if schritt
                                     else tx("erfassung.status.nichts_rueckgaengig"))

    def wiederholen(self) -> None:
        ansicht = self._bereich_ansicht()
        if ansicht is not None:
            ansicht.wiederholen()
            self._verlauf_knoepfe()
            return
        schritt = self.verlauf.wiederholen()
        self._verlauf_knoepfe()
        self.statusBar().showMessage(tx("erfassung.status.wiederholt", schritt=schritt.name) if schritt
                                     else tx("erfassung.status.nichts_wiederholen"))

    def _korrektur_overlay(self) -> None:
        szene = self.vorschau.szene
        if self.vorschau.korrektur_item is not None and self.vorschau.korrektur_item.scene() is szene:
            szene.removeItem(self.vorschau.korrektur_item)
        self.vorschau.korrektur_item = None
        if self.vorbereitet is None or not self.aktion_korrekturen_zeigen.isChecked():
            return
        k = self._aktive_korrektur()                # die Striche der gewählten Ebene (Block 144)
        if k.leer:
            return
        item = szene.addPixmap(_korrektur_zu_pixmap(k.werkzeug, k.papier))
        item.setZValue(1)
        self.vorschau.korrektur_item = item

    # Anzeige

    def _anzeige_aktualisieren(self) -> None:
        if self.ergebnis is None or self.vorbereitet is None:
            return
        szene = self.vorschau.szene
        # Das Bild bleibt liegen. (Kein parentItem() hier: das bringt unter PySide6
        # die Besitzverhältnisse durcheinander und führt beim nächsten szene.clear() zum Absturz.)
        for item in list(szene.items()):
            if item is not self.vorschau.bild_item:
                szene.removeItem(item)
        self.vorschau.korrektur_item = None
        self._messung_items = []
        self._bezug_items = []
        self._fs_linie = None
        self._fs_halb = None
        self._fs_spiegel = None
        self._fs_marker = []
        self._fs_zug = None
        self._fs_bogen_items_leeren()
        self._sym_zug = None                         # ein Zug überlebt keine Neuzeichnung (Undo, Seite tauschen)
        self._sym_schieb = False
        self._messungen_zeichnen()
        self.vorschau.abbrechen(bezug=False)
        self._bezug_zeichnen()
        self._strecke_anzeigen()
        self._korrektur_overlay()
        hoehe_px = self.vorbereitet.entzerrt.bild.shape[0]

        quadrat = self.vorbereitet.quadrat
        if quadrat is not None:
            pfad = QPainterPath()
            ecken = quadrat.ecken
            pfad.moveTo(ecken[0][0], ecken[0][1])
            for x, y in ecken[1:]:
                pfad.lineTo(x, y)
            pfad.closeSubpath()
            item = QGraphicsPathItem(pfad)
            stift = QPen(FARBE_QUADRAT, 3)
            stift.setCosmetic(True)
            item.setPen(stift)
            item.setZValue(2)
            szene.addItem(item)
            unten = max(ecken, key=lambda e: e[1])
            schild = Massschild(tx("erfassung.bild.quadrat_schild_kontrolle" if self._eigen()
                                   else "erfassung.bild.quadrat_schild", wert=zahl(quadrat.kante_mm)), FARBE_QUADRAT,
                                FARBE_SCHILD_TEXT, ueber=False)
            schild.setPos(min(e[0] for e in ecken), unten[1])
            szene.addItem(schild)
            soll = self.einst.quadrat_soll_mm
            abweichung = quadrat.abweichung_prozent(soll)
            self.label_quadrat.setText(tx("erfassung.massstab.quadrat_wert", wert=zahl(quadrat.kante_mm, 2),
                                          abweichung=("+" if abweichung >= 0 else "-") + zahl(abs(abweichung), 2)))
            self._label_rolle(self.label_quadrat, "erfolg" if quadrat.warnung(soll) is None else "warnung")
        elif self.schalter_quadrat.isChecked() and self._eigen():
            # Eigener Maßstab: das Quadrat ist nur eine freiwillige Kontrolle, ohne Quadrat keine Warnung (F60)
            self.label_quadrat.setText(tx("erfassung.massstab.kein_quadrat"))
            self._label_rolle(self.label_quadrat, "wert")
        elif self.schalter_quadrat.isChecked():
            self.label_quadrat.setText(tx("erfassung.massstab.nicht_gefunden"))
            self._label_rolle(self.label_quadrat, "warnung")
        else:
            self.label_quadrat.setText(tx("erfassung.aus"))
            self._label_rolle(self.label_quadrat, "wert")
        self.label_entzerrung.setText(self.vorbereitet.entzerrt.info or "–")

        linie_gewaehlt = self.linie_gewaehlt()
        for nr, w in enumerate(self.ergebnis.werkzeuge, start=1):
            vorher_items = set(szene.items())
            farbe = FARBE_KONTUR if w.aktiv else FARBE_INAKTIV
            szene.addItem(self._flaeche_item(w.werkzeug.aussen, w.werkzeug.innen, farbe))
            stift = QPen(farbe, 2.5)
            stift.setCosmetic(True)
            stift.setJoinStyle(Qt.RoundJoin)
            if not w.aktiv:
                stift.setStyle(Qt.DashLine)
            if nr - 1 == self.auswahl:
                self._auswahl_zeichnen(nr, w, hoehe_px)
                farbe = FARBE_AUSWAHL
            if w.symmetrie is not None:
                # Block 142: Spiegelseite violett gestrichelt, Achse strichpunktiert
                linie, halb, _achse = self.symmetrie_linien(w, stift, nr - 1 == self.auswahl)
                if nr - 1 == self.auswahl and not linie_gewaehlt:
                    self._fs_halb = halb
                    self._fs_spiegel = linie
            else:
                linie = self._pfad_item(kontur_abtasten(w.kontur), hoehe_px, stift)
                szene.addItem(linie)
            if nr - 1 == self.auswahl and w.symmetrie is None and not linie_gewaehlt:
                self._fs_linie = linie
            innen_stift = QPen(FARBE_INNEN, 2)
            innen_stift.setCosmetic(True)
            for innen in w.innen:
                szene.addItem(self._pfad_item(kontur_abtasten(innen), hoehe_px, innen_stift))
            px = mm_nach_px(w.kontur.punkte, hoehe_px)
            text = QGraphicsSimpleTextItem(str(nr))
            text.setBrush(QBrush(farbe))
            schrift = text.font()
            schrift.setPixelSize(70)
            text.setFont(schrift)
            text.setPos(px[:, 0].min(), px[:, 1].min() - 80)
            text.setZValue(2)
            szene.addItem(text)
            # Linienebene (Block 144): die gewählte Ebene kräftig, die andere blass
            linie_aktiv = nr - 1 == self.auswahl and linie_gewaehlt
            if linie_aktiv:
                for item in set(szene.items()) - vorher_items:
                    if item.zValue() < 3:               # Auswahlrahmen, Schild und Eckpunkte bleiben kräftig
                        item.setOpacity(EBENE_BLASS)
            if w.linienebene is not None and w.linie is not None:
                linie_items = self._linie_zeichnen(w.linie, hoehe_px, linie_aktiv)
                if linie_aktiv:
                    self._fs_linie, self._fs_halb, self._fs_spiegel = linie_items

        self._liste_fuellen()
        warnungen = [*self.ergebnis.warnungen, *self._linien_hinweise()]
        if self.ergebnis.linien_verwaist and expertenmodus_aktiv():   # Block 144: verwaiste per Link entfernen
            self.label_warnungen.setTextFormat(Qt.RichText)
            self.label_warnungen.setText("<br>".join(html.escape(t) for t in warnungen)
                                         + f' <a href="{LINK_VERWAIST}" style="color: {stil_farbe('link').name()};">'
                                         + html.escape(tx("erfassung.ebene.verwaist_entfernen_link")) + "</a>")
        else:
            self.label_warnungen.setTextFormat(Qt.PlainText)
            self.label_warnungen.setText("\n".join(warnungen))
        self.rahmen_warnungen.setVisible(bool(warnungen))
        self._verlauf_knoepfe()
        self._gilt_anzeigen()
        self._offset_beschriften()
        self._zusammenfassungen()
        anzahl = len(self.ergebnis.werkzeuge)
        text = tx("erfassung.status.bereit", n=anzahl)
        if self.ergebnis.stufe is Stufe.GROB:
            text += tx("erfassung.status.grob")
        if quadrat is not None and quadrat.warnung(self.einst.quadrat_soll_mm) is None:
            text += tx("erfassung.status.massstab_geprueft")
        self.statusBar().melden(BEREICH_ERFASSUNG, text, art="bereit")
        self.statusBar().zustand_setzen("warnung" if warnungen else "bereit", BEREICH_ERFASSUNG)
        self._feinschliff_zeichnen(hoehe_px)
        self.symmetrie_zeichnen()

    def _linie_zeichnen(self, l, hoehe_px: int, aktiv: bool) -> tuple:
        """Linie eines Werkzeugs (Block 144) in Lime auf dunklem Saum; nicht gewählt blass, im einfachen Modus als
        gestrichelte Vorschau. Mit Achse die Spiegelhälfte gestrichelt, dazu bei gewählter Linie die Achse. Liefert
        (Linie, Arbeitshälfte, Spiegelhälfte) für den Feinschliff wie bei der Tasche: ohne Achse nur die Linie, mit
        Achse nur die beiden Hälften."""
        szene = self.vorschau.szene
        experte = expertenmodus_aktiv()

        def stifte(gestrichelt: bool) -> tuple[QPen, QPen]:
            saum = QPen(FARBE_LINIE_SAUM, 4.5)
            lime = QPen(FARBE_LINIE, 2.5)
            for s in (saum, lime):
                s.setCosmetic(True)
                s.setJoinStyle(Qt.RoundJoin)
                s.setCapStyle(Qt.RoundCap)
            if gestrichelt:
                lime.setDashPattern([3, 2.2])
                saum.setDashPattern([3 * 2.5 / 4.5, 2.2 * 2.5 / 4.5])   # gleiche Teilung bei breiterem Stift
            return saum, lime

        def pfad_item(pfad: QPainterPath, gestrichelt: bool, z: float) -> _SpiegelPfad:
            saum, lime = stifte(gestrichelt)
            unterlage = QGraphicsPathItem(pfad)
            unterlage.setPen(saum)
            unterlage.setZValue(z - 0.05)
            szene.addItem(unterlage)
            item = _SpiegelPfad(pfad, unterlage)
            item.setPen(lime)
            item.setZValue(z)
            szene.addItem(item)
            for i in (unterlage, item):
                i.setOpacity(1.0 if aktiv or not experte else EBENE_BLASS + 0.2)
            return item

        if l.symmetrie is None:
            return pfad_item(self._pfad(kontur_abtasten(l.kontur), hoehe_px), not experte, 2.4), None, None
        arbeit, spiegel = self._halbpfad(l.kontur, l.symmetrie)
        spiegel_item = pfad_item(spiegel, True, 2.35)
        arbeit_item = pfad_item(arbeit, not experte, 2.4)
        if aktiv:
            achse = szene.addLine(QLineF(QPointF(*l.symmetrie.a0), QPointF(*l.symmetrie.a1)),
                                  self._achsenstift(True, aktiv=True))
            achse.setZValue(3)
        return None, arbeit_item, spiegel_item

    def _linien_hinweise(self) -> list[str]:
        """Texte zu den Kennungen der Linienebenen (Block 144) für die Warnungen der Seitenleiste."""
        texte = []
        schluessel = {LINIE_NICHT_GEFUNDEN: "erfassung.ebene.hinweis_nicht_gefunden",
                      LINIE_ZERFALLEN: "erfassung.ebene.hinweis_zerfallen",
                      LINIE_SYMMETRIE: "erfassung.ebene.hinweis_symmetrie"}
        for i, w in enumerate(self.ergebnis.werkzeuge):
            if w.linienebene is None:
                continue
            for kennung in dict.fromkeys(w.linie_hinweise):
                if kennung in schluessel:
                    texte.append(tx(schluessel[kennung], name=self._werkzeugname(i)))
        if self.ergebnis.linien_verwaist:
            texte.append(tx("erfassung.ebene.hinweis_verwaist", n=len(self.ergebnis.linien_verwaist)))
        return texte

    def _auswahl_zeichnen(self, nr: int, w, hoehe_px: int) -> None:
        """Gewähltes Werkzeug (Entwurf): gestrichelter Akzentrahmen mit Eckpunkten und Maßschild darüber."""
        szene = self.vorschau.szene
        px = mm_nach_px(w.kontur.punkte, hoehe_px)
        rand = 1.5 * PX_PRO_MM
        x0, y0 = px[:, 0].min() - rand, px[:, 1].min() - rand
        x1, y1 = px[:, 0].max() + rand, px[:, 1].max() + rand
        rahmen = szene.addRect(QRectF(x0, y0, x1 - x0, y1 - y0))
        stift = QPen(FARBE_AUSWAHL, 1.5)
        stift.setCosmetic(True)
        stift.setDashPattern([4, 2.7])
        rahmen.setPen(stift)
        rahmen.setZValue(4)
        # Im Feinschliff keine Eckquadrate: neben den runden Markern sähen sie ziehbar aus
        ecken = [] if self.vorschau.modus is Modus.FEINSCHLIFF else ((x0, y0), (x1, y0), (x0, y1), (x1, y1))
        for x, y in ecken:
            ecke = Eckpunkt()
            ecke.setPos(x, y)
            szene.addItem(ecke)
        a = w.abmessungen
        text = tx("erfassung.bild.werkzeug_schild", name=self._werkzeugname(nr - 1), laenge=zahl(a.laenge_mm),
                  breite=zahl(a.breite_mm))
        if self.linie_gewaehlt():                   # beim Pinseln nicht in der falschen Ebene arbeiten (Block 144)
            text += tx("erfassung.ebene.schild")
        schild = Massschild(text, FARBE_AUSWAHL, FARBE_SCHILD_TEXT)
        schild.setPos(x0, y0)
        szene.addItem(schild)

    @staticmethod
    def _label_rolle(label: QLabel, rolle: str) -> None:
        if label.property("rolle") != rolle:
            label.setProperty("rolle", rolle)
            neu_polieren(label)

    @staticmethod
    def _flaeche_item(aussen: np.ndarray, innen: list[np.ndarray], farbe: QColor) -> QGraphicsPathItem:
        """Erkannte Fläche (Pixel) halbtransparent gefüllt, Löcher bleiben frei."""
        pfad = QPainterPath()
        pfad.setFillRule(Qt.OddEvenFill)
        for kontur in [aussen, *innen]:
            punkte = np.asarray(kontur).reshape(-1, 2)
            if len(punkte) < 3:
                continue
            pfad.addPolygon(QPolygonF([QPointF(float(x), float(y)) for x, y in punkte]))
            pfad.closeSubpath()
        item = QGraphicsPathItem(pfad)
        fuellung = QColor(farbe)
        fuellung.setAlpha(FARBE_FLAECHE_DECKKRAFT)
        item.setBrush(QBrush(fuellung))
        item.setPen(Qt.NoPen)
        item.setZValue(1.2)
        return item

    @staticmethod
    def _pfad(punkte_mm: np.ndarray, hoehe_px: int) -> QPainterPath:
        px = mm_nach_px(punkte_mm, hoehe_px)
        pfad = QPainterPath()
        pfad.moveTo(px[0][0], px[0][1])
        for x, y in px[1:]:
            pfad.lineTo(x, y)
        pfad.closeSubpath()
        return pfad

    @classmethod
    def _pfad_item(cls, punkte_mm: np.ndarray, hoehe_px: int, stift: QPen) -> QGraphicsPathItem:
        item = QGraphicsPathItem(cls._pfad(punkte_mm, hoehe_px))
        item.setPen(stift)
        item.setZValue(2)
        return item

    def _liste_fuellen(self) -> None:
        self.liste_werkzeuge.blockSignals(True)
        self.liste_werkzeuge.clear()
        if self.ergebnis is not None:
            # Bis der Feinabgleich gelaufen ist, sind die Maße vorläufig (F51).
            grob = tx("erfassung.erkennung.grob") if self.ergebnis.stufe is Stufe.GROB else ""
            for nr, w in enumerate(self.ergebnis.werkzeuge, start=1):
                a = w.abmessungen
                zusatz = ((tx("erfassung.liste.eigene_regler") if w.profil is not None else "")
                          + (tx("erfassung.liste.von_hand") if w.hand is not None else "")
                          + (tx("erfassung.symmetrie.liste") if w.symmetrie is not None else "") + grob)
                item = QListWidgetItem(
                    tx("erfassung.liste.zeile", nr=nr, laenge=zahl(a.laenge_mm), breite=zahl(a.breite_mm),
                       raster_l=a.gridfinity_laenge, raster_b=a.gridfinity_breite) + zusatz
                )
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked if w.aktiv else Qt.Unchecked)
                item.setData(ROLLE_NAME, self._werkzeugname(nr - 1))
                item.setData(ROLLE_MASSE, tx("erfassung.liste.masse", laenge=zahl(a.laenge_mm), breite=zahl(a.breite_mm))
                             + zusatz if w.aktiv else tx("erfassung.liste.nicht_im_export"))
                item.setData(ROLLE_RASTER, tx("erfassung.liste.raster", raster_l=a.gridfinity_laenge,
                                              raster_b=a.gridfinity_breite))
                # Block 144: Ebenenzeilen im Expertenmodus, sonst bei vorhandener Linie das Abzeichen „Linie“
                if expertenmodus_aktiv():
                    item.setData(ROLLE_EBENEN, self._ebenen_daten(nr - 1))
                elif self.linienebene_von(nr - 1) is not None:
                    item.setData(ROLLE_LINIE_ABZEICHEN, True)
                item.setToolTip(item.text())
                self.liste_werkzeuge.addItem(item)
            if self.auswahl is not None and self.auswahl < self.liste_werkzeuge.count():
                self.liste_werkzeuge.setCurrentRow(self.auswahl)
        self.liste_werkzeuge.hoehe_anpassen()
        leer = self.liste_werkzeuge.count() == 0
        self.rahmen_karten.setVisible(not leer)
        self.label_liste_leer.setVisible(leer)
        self.liste_werkzeuge.blockSignals(False)
        self._exportknopf_anpassen()
        self._namensfeld_anpassen()

    @staticmethod
    def _umriss_kurz(e: WerkzeugEinstellungen) -> str:
        if e.umriss_schliessen_mm >= UMRISS_MAX_MM - 1e-9:
            return tx("erfassung.kontur.gummiband")
        if e.umriss_schliessen_mm > 0:
            return tx("erfassung.ebene.umriss", wert=zahl(e.umriss_schliessen_mm))
        return ""

    def _ebenen_daten(self, index: int) -> dict:
        """Daten der Ebenenzeilen einer Werkzeugkarte (Block 144): Kurzinfo der Tasche (Umriss, von Hand,
        gespiegelt), der Linie (dazu Einzug, „nicht gefunden“) oder None ohne Linie, und die gewählte Ebene."""
        w = self.ergebnis.werkzeuge[index]
        trenner = tx("erfassung.ebene.trenner")
        tasche = [self._umriss_kurz(w.einstellungen), tx("erfassung.ebene.von_hand") if w.hand is not None else "",
                  tx("erfassung.ebene.gespiegelt") if w.symmetrie is not None else ""]
        daten = {EBENE_TASCHE: trenner.join(t for t in tasche if t), EBENE_LINIE: None, "aktiv": None}
        ebene = self.linienebene_von(index)
        if ebene is not None:
            l = w.linie if w.linienebene is not None else None
            if l is None:
                teile = [tx("erfassung.ebene.nicht_gefunden")]
            else:
                einzug = max(0.0, ebene.einstellungen.offset_mm)
                teile = [self._umriss_kurz(ebene.einstellungen),
                         tx("erfassung.ebene.einzug_kurz", wert=zahl(einzug)) if einzug > 0 else "",
                         tx("erfassung.ebene.von_hand") if l.hand is not None else "",
                         tx("erfassung.ebene.gespiegelt") if l.symmetrie is not None else ""]
            daten[EBENE_LINIE] = trenner.join(t for t in teile if t) or tx("erfassung.ebene.eigene_regler")
        if index == self.auswahl:
            daten["aktiv"] = EBENE_LINIE if self.linie_gewaehlt() else EBENE_TASCHE
        return daten

    def _werkzeugname(self, index: int) -> str:
        """Eigener Name aus der Erfassung, sonst „Werkzeug Nr“ wie in der Liste."""
        if self.ergebnis is not None and self.vorbereitet is not None and 0 <= index < len(self.ergebnis.werkzeuge):
            eigener = name_fuer(self.vorbereitet.namen, self.ergebnis.werkzeuge[index].werkzeug.aussen)
            if eigener is not None:
                return eigener.name
        return tx("erfassung.liste.werkzeug", nr=index + 1)

    def _namensfeld_anpassen(self) -> None:
        da = self.ergebnis is not None and self.auswahl is not None and 0 <= self.auswahl < len(self.ergebnis.werkzeuge)
        self.feld_werkzeugname.setEnabled(da)
        self.feld_werkzeugname.blockSignals(True)
        if da:
            eigener = name_fuer(self.vorbereitet.namen, self.ergebnis.werkzeuge[self.auswahl].werkzeug.aussen)
            self.feld_werkzeugname.setText(eigener.name if eigener is not None else "")
            self.feld_werkzeugname.setPlaceholderText(namensvorschlag(self.ergebnis, self.auswahl))
        else:
            self.feld_werkzeugname.clear()
            self.feld_werkzeugname.setPlaceholderText(tx("erfassung.liste.name_platzhalter"))
        self.feld_werkzeugname.blockSignals(False)
        self.liste_werkzeuge.feld_zeile_setzen(self.auswahl if da else -1)

    def _listenmenue(self, pos) -> str | None:
        """Rechtsklick in der Werkzeugliste: auf eine Ebenenzeile wählt diese Ebene (Block 144), dann das Menü."""
        treffer = self.liste_werkzeuge.ebene_bei(pos)
        if treffer is None:
            return self.werkzeug_menue(None)
        zeile, art = treffer
        if art in (EBENE_TASCHE, EBENE_LINIE):
            self.ebene_waehlen(zeile, art == EBENE_LINIE)
        return self.werkzeug_menue(zeile, ebene=art)

    def _ebenenzeile_geklickt(self, zeile: int, art: str) -> None:
        """Klick auf eine Ebenenzeile der Werkzeugkarte (Block 144): Ebene wählen oder Linienebene anlegen."""
        if art == EBENE_ANLEGEN:
            self.linienebene_anlegen(zeile)
        else:
            self.ebene_waehlen(zeile, art == EBENE_LINIE)

    def werkzeug_menue(self, index: int | None = None, ebene: str | None = None) -> str | None:
        """Rechtsklick in der Werkzeugliste (S88): wählt das Werkzeug unter der Maus, dann Umbenennen …,
        Exportieren (Haken), Kontur (Feinschliff), im Feinschliff Kontur zurücksetzen, Einstellungen auf alle Objekte
        übertragen und In Bibliothek übernehmen (oder „Ersetzt …“). Text und Zustand kommen von den Knöpfen."""
        if self.ergebnis is None:
            return None
        if index is not None and index != self.auswahl:
            self.liste_werkzeuge.setCurrentRow(index)
        verwaist = bool(self.ergebnis.linien_verwaist) and expertenmodus_aktiv()   # Block 144: auch ohne Auswahl
        self.aktion_linie_verwaist.setVisible(verwaist)
        if self.auswahl is None:
            return km.zeigen(self.liste_werkzeuge, [self.aktion_linie_verwaist], self.menue_abfrage) if verwaist \
                else None
        self.aktion_im_export.setChecked(bool(self.ergebnis.werkzeuge[self.auswahl].werkzeug.aktiv))
        # im Menü ohne Zahl (es gilt dem einen Werkzeug), beim Neu erfassen „Ersetzt …“ wie der Knopf
        self.aktion_uebernehmen.setText(self.knopf_bibliothek.text() if self.ersetzen_ziel is not None
                                        else tx("erfassung.fuss.bibliothek"))
        self.aktion_uebernehmen.setEnabled(self.knopf_bibliothek.isEnabled())
        self.aktion_uebertragen.setEnabled(self.knopf_uebertragen.isEnabled())
        w = self._feinschliff_werkzeug()
        self.aktion_kontur_zuruecksetzen.setVisible(w is not None)
        self.aktion_kontur_zuruecksetzen.setEnabled(w is not None and w.hand is not None)
        # Symmetrie (Block 142): nur an einem Werkzeug mit Achse
        mit_achse = self.symmetrie_von(self.auswahl) is not None
        self._symmetrie_aktionen()
        for aktion in (self.aktion_seite_tauschen, self.aktion_spiegelung_loesen):
            aktion.setVisible(mit_achse and expertenmodus_aktiv())     # Block 144: nur im Expertenmodus
        # Linienebene (Block 144): Anlegen ohne Linie, Entfernen an der Karte oder der Zeile „Linie“, nicht an „Tasche“
        mit_linie = self.linienebene_von(self.auswahl) is not None
        self.aktion_linie_anlegen.setVisible(expertenmodus_aktiv() and not mit_linie)
        self.aktion_linie_entfernen.setVisible(expertenmodus_aktiv() and mit_linie and ebene != EBENE_TASCHE)
        aktionen = [self.aktion_umbenennen, self.aktion_im_export, None, self.modus_aktionen[Modus.FEINSCHLIFF],
                    self.aktion_kontur_zuruecksetzen, self.modus_aktionen[Modus.SYMMETRIE], self.aktion_seite_tauschen,
                    self.aktion_spiegelung_loesen, self.aktion_uebertragen, None, self.aktion_linie_anlegen,
                    self.aktion_linie_entfernen, self.aktion_linie_verwaist, None, self.aktion_uebernehmen]
        return km.zeigen(self.liste_werkzeuge, aktionen, self.menue_abfrage)

    # Linienebene anlegen und entfernen (Block 144)

    def _linien_stand(self) -> tuple[list[Linienebene], list[tuple[float, float]]]:
        return [l.kopie() for l in self.vorbereitet.linien], list(self._linien_entfernt)

    def _linien_stand_setzen(self, stand) -> None:
        linien, entfernt = stand
        self.vorbereitet.linien[:] = [l.kopie() for l in linien]
        self._linien_entfernt[:] = entfernt

    def _linien_index(self, index: int | None) -> int | None:
        index = self.auswahl if index is None else index
        if self.ergebnis is None or self.vorbereitet is None or index is None \
                or not 0 <= index < len(self.ergebnis.werkzeuge):
            return None
        return index

    def linienebene_anlegen(self, index: int | None = None) -> bool:
        """„+ Linienebene anlegen“ am Werkzeug `index` (ohne: das gewählte): der Stand der Tasche ist der Startpunkt
        (pipeline.linienebene_anlegen), danach ist die Linie gewählt. Ein Schritt im Verlauf; die Linienkorrektur
        rollt nur mit, wenn sie dabei einen Schritt bekam."""
        index = self._linien_index(index)
        if index is None:
            return False
        if self.veraltet:                           # vom aktuellen Stand der Tasche kopieren
            self.verlauf.abschliessen()
            self.neu_rechnen()
            index = self._linien_index(index)
            if index is None:
                return False
        if self.linienebene_von(index) is not None:
            return False
        vorher = self._linien_stand()
        aussen = self.ergebnis.werkzeuge[index].werkzeug.aussen
        aenderung = linienebene_anlegen(self.ergebnis, index)
        if aenderung is None:
            return False
        # wieder angelegt: ein früheres „Entfernen“ an diesem Werkzeug gilt nicht mehr (im selben Schritt, undo-fähig)
        self._linien_entfernt[:] = [p for p in self._linien_entfernt
                                    if cv2.pointPolygonTest(aussen, (float(p[0]), float(p[1])), False) < 0]
        name = self._werkzeugname(index)
        self._linien_schritt(tx("erfassung.verlauf.linie_angelegt"), vorher, aenderung.korrekturschritt)
        if index != self.auswahl:
            self.werkzeug_auswaehlen(index, linie=True)
        self._ebene_linie = True
        self.neu_rechnen()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.linie_angelegt", name=name))
        return True

    def linienebene_entfernen(self, index: int | None = None) -> bool:
        """„Linienebene entfernen“ am Werkzeug `index` (ohne: das gewählte). Ein Schritt im Verlauf. Gilt beim
        Übernehmen als ausdrücklich entfernt: „Ersetzt …“ löscht dann auch die gespeicherte Linie."""
        index = self._linien_index(index)
        if index is None or self.linienebene_von(index) is None:
            return False
        vorher = self._linien_stand()
        aenderung = linienebene_entfernen(self.ergebnis, index)
        if aenderung is None:
            return False
        self._linien_entfernt.append(aenderung.ebene.punkt)
        name = self._werkzeugname(index)
        self._linien_schritt(tx("erfassung.verlauf.linie_entfernt"), vorher, aenderung.korrekturschritt)
        if index == self.auswahl:
            self._ebene_linie = False
        self.neu_rechnen()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.linie_entfernt", name=name))
        return True

    def _linien_schritt(self, name: str, vorher, korrekturschritt: bool) -> None:
        nachher = self._linien_stand()
        k = self.vorbereitet.linienkorrektur()

        def zurueck() -> None:
            self._linien_stand_setzen(vorher)
            if korrekturschritt:
                k.rueckgaengig()

        def vor() -> None:
            self._linien_stand_setzen(nachher)
            if korrekturschritt:
                k.wiederholen()

        self._merken(name, zurueck, vor)
        self.verlauf.abschliessen()

    def verwaiste_linien_entfernen(self) -> bool:
        """Linienebenen, deren Anker kein Werkzeug mehr trifft (`Ergebnis.linien_verwaist`), entfernen: Kontextmenü der
        Werkzeugliste oder Link im Hinweis der Seitenleiste. Ein Schritt im Verlauf. Die Linienkorrektur bleibt (sie
        gehört zum Bereich eines Werkzeugs, nicht zum Anker), eine gespeicherte Linie in der Bibliothek ebenso."""
        if self.ergebnis is None or self.vorbereitet is None or not self.ergebnis.linien_verwaist                 or not expertenmodus_aktiv():
            return False
        weg = [l.punkt for l in self.ergebnis.linien_verwaist]
        vorher = self._linien_stand()
        self.vorbereitet.linien[:] = [l for l in self.vorbereitet.linien if l.punkt not in weg]
        self._linien_schritt(tx("erfassung.verlauf.linie_verwaist_entfernt"), vorher, False)
        self.neu_rechnen()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.linie_verwaist_entfernt", n=len(weg)))
        return True

    def _linien_neu_verankern(self, zuordnung: list[tuple[tuple[float, float], np.ndarray]]) -> bool:
        """Verwaiste Linienebenen wieder an ihr Werkzeug hängen: `zuordnung` nennt je Anker den Pixelumriss des
        Werkzeugs, zu dem die Ebene vorher gehörte. Ein Werkzeug ohne Linie, dessen Innenpunkt in diesem Umriss liegt,
        bekommt den Anker. True, wenn sich ein Anker geändert hat (dann neu rechnen)."""
        if self.ergebnis is None or self.vorbereitet is None or not self.ergebnis.linien_verwaist:
            return False
        verwaist = {l.punkt for l in self.ergebnis.linien_verwaist}
        belegt: set[int] = {i for i, w in enumerate(self.ergebnis.werkzeuge) if w.linienebene is not None}
        geaendert = False
        for punkt, alt in zuordnung:
            if punkt not in verwaist:
                continue
            ebene = next((l for l in self.vorbereitet.linien if l.punkt == punkt), None)
            if ebene is None:
                continue
            for i, w in enumerate(self.ergebnis.werkzeuge):
                if i in belegt:
                    continue
                innen = punkt_im_werkzeug(w.werkzeug.aussen)
                if cv2.pointPolygonTest(alt, (float(innen[0]), float(innen[1])), False) >= 0:
                    ebene.punkt = (float(innen[0]), float(innen[1]))
                    belegt.add(i)
                    geaendert = True
                    break
        return geaendert

    def _verwaist_betroffen(self) -> set[int]:
        """Werkzeuge, zu denen eine verwaiste Linienebene gehören dürfte: je Anker das nächstgelegene Werkzeug."""
        betroffen: set[int] = set()
        if self.ergebnis is None or not self.ergebnis.werkzeuge:
            return betroffen
        for l in self.ergebnis.linien_verwaist:
            p = (float(l.punkt[0]), float(l.punkt[1]))
            abstand = [cv2.pointPolygonTest(w.werkzeug.aussen, p, True) for w in self.ergebnis.werkzeuge]
            betroffen.add(int(np.argmax(abstand)))
        return betroffen

    def _gleiches_foto(self, alt: Eintrag) -> bool:
        """Stammt der Eintrag `alt` aus dem offenen Foto? Gleicher Pfad oder gleicher Inhalt; die Kopie unter `Fotos/`
        liegt in einem Ordner mit der Prüfsumme als Namen (Block 110), ein Vergleich mit dem Original geht also auch."""
        if self.vorbereitet is None:
            return False
        offen = Path(self.vorbereitet.pfad)
        alt_pfad = alt.fotopfad
        try:
            if alt_pfad is not None and alt_pfad.resolve() == offen.resolve():
                return True
            if ist_abgelegt(alt.herkunft.bild):
                teile = [t for t in alt.herkunft.bild.replace("\\", "/").split("/") if t]
                return len(teile) > 1 and foto_pruefsumme(offen).casefold() == teile[1].casefold()
            if alt_pfad is not None and alt_pfad.is_file():
                return foto_pruefsumme(alt_pfad) == foto_pruefsumme(offen)
        except OSError:
            pass
        return False

    def _linie_ueberschreiben(self, alt: Eintrag | None, neu: Eintrag, index: int) -> tuple[bool, bool]:
        """Was wird beim Überschreiben von `alt` aus Werkzeug `index` aus der gespeicherten Linie? Liefert
        (linie_entfernt, wegen neuem Foto). Ausdrücklich entfernt: weg. Ohne neue Linie aus einem ANDEREN Foto: die alte
        Linie passt nicht mehr zur neuen Kontur und fällt weg. Beim Weiterbearbeiten desselben Fotos bleibt sie."""
        if self.linie_entfernt(index):
            return True, False
        if alt is not None and alt.linie is not None and neu.linie is None and not self._gleiches_foto(alt):
            return True, True
        return False, False

    def linie_entfernt(self, index: int) -> bool:
        """Wurde die Linienebene von Werkzeug `index` in dieser Erfassung ausdrücklich entfernt (und nicht wieder
        angelegt)? Eine verwaiste oder leere Linienebene zählt nicht."""
        if self.ergebnis is None or not 0 <= index < len(self.ergebnis.werkzeuge) \
                or self.linienebene_von(index) is not None:
            return False
        aussen = self.ergebnis.werkzeuge[index].werkzeug.aussen
        return any(cv2.pointPolygonTest(aussen, (float(x), float(y)), False) >= 0 for x, y in self._linien_entfernt)

    def _umbenennen_beginnen(self) -> None:
        if self.feld_werkzeugname.isEnabled():
            self.inspektor_erfassung.scroll.ensureWidgetVisible(self.feld_werkzeugname)
            self.feld_werkzeugname.setFocus()
            self.feld_werkzeugname.selectAll()

    def _werkzeugname_fertig(self) -> None:
        if self.auswahl is not None:
            self.werkzeug_umbenennen(self.auswahl, self.feld_werkzeugname.text())

    def werkzeug_umbenennen(self, index: int, name: str) -> None:
        """Eigenen Namen setzen (leer: zurück zum Vorschlag), als Schritt im Verlauf, ohne neu zu rechnen."""
        if self.ergebnis is None or self.vorbereitet is None or not 0 <= index < len(self.ergebnis.werkzeuge):
            return
        v = self.vorbereitet
        aussen = self.ergebnis.werkzeuge[index].werkzeug.aussen
        neu = " ".join(name.split())
        eintrag = name_fuer(v.namen, aussen)
        if (eintrag.name if eintrag is not None else "") == neu:
            return
        vorher = [replace(n) for n in v.namen]
        if not neu:
            v.namen.remove(eintrag)
        elif eintrag is None:
            v.namen.append(Werkzeugname(punkt_im_werkzeug(aussen), neu))
        else:
            eintrag.name = neu
        nachher = [replace(n) for n in v.namen]

        def setzen(stand: list[Werkzeugname]) -> None:
            v.namen[:] = [replace(n) for n in stand]

        self._merken(tx("erfassung.verlauf.umbenennen"), lambda: setzen(vorher), lambda: setzen(nachher), rechnen=False)
        self.verlauf.abschliessen()
        self._anzeige_aktualisieren()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.umbenannt", name=self._werkzeugname(index))
                                if neu else tx("erfassung.status.name_entfernt", name=self._werkzeugname(index)))

    def _listenhaken_geaendert(self, item: QListWidgetItem) -> None:
        if self.ergebnis is None:
            return
        index = self.liste_werkzeuge.row(item)
        self.werkzeug_umschalten(index, item.checkState() == Qt.Checked)

    def _listenauswahl_geaendert(self, zeile: int) -> None:
        if self.ergebnis is None:
            return
        self.werkzeug_auswaehlen(zeile if zeile >= 0 else None)

    def werkzeug_auswaehlen(self, index: int | None, linie: bool | None = None) -> None:
        """Werkzeug wählen, die Regler zeigen dann seine Werte (None hebt die Auswahl auf). `linie`: Ebene Linie
        (True) oder Tasche (False) wählen (Block 144); None lässt sie beim selben Werkzeug und nimmt bei einem
        anderen die Tasche."""
        if self.ergebnis is None or (index is not None and not 0 <= index < len(self.ergebnis.werkzeuge)):
            index = None
        if index != self.auswahl:
            self.verlauf.abschliessen()
            self._sym_klick1 = None                     # halb gezogene Achse gehört zum alten Werkzeug (Block 142)
            if linie is None:
                linie = False
        if linie is not None:
            self._ebene_linie = bool(linie) and index is not None
        self.auswahl = index
        if index is None:
            self._auswahl_punkt = None
        else:
            mitte = self.ergebnis.werkzeuge[index].werkzeug.aussen.reshape(-1, 2).mean(axis=0)
            punkt = (float(mitte[0]), float(mitte[1]))
            # Der Schwerpunkt kann außerhalb liegen (Ring, Haken); dann den ersten Konturpunkt nehmen.
            if self._werkzeug_bei(*punkt) != index:
                erster = self.ergebnis.werkzeuge[index].werkzeug.aussen.reshape(-1, 2)[0]
                punkt = (float(erster[0]), float(erster[1]))
            self._auswahl_punkt = punkt
        self._regler_aus_einstellungen()
        self._anzeige_aktualisieren()

    def _werkzeug_bei(self, x: float, y: float) -> int | None:
        """Index des Werkzeugs, dessen Außenkontur den Punkt enthält (Rand zählt mit)."""
        if self.ergebnis is None:
            return None
        for index, w in enumerate(self.ergebnis.werkzeuge):
            if cv2.pointPolygonTest(w.werkzeug.aussen, (float(x), float(y)), False) >= 0:
                return index
        return None

    def werkzeug_umschalten(self, index: int, aktiv: bool | None = None) -> None:
        if self.ergebnis is None or not 0 <= index < len(self.ergebnis.werkzeuge):
            return
        w = self.ergebnis.werkzeuge[index].werkzeug
        alt = w.aktiv
        neu = (not w.aktiv) if aktiv is None else aktiv
        if neu == alt:
            return
        w.aktiv = neu

        def setzen(wert: bool) -> None:
            if self.ergebnis is not None and 0 <= index < len(self.ergebnis.werkzeuge):
                self.ergebnis.werkzeuge[index].werkzeug.aktiv = wert

        self._merken(tx("erfassung.verlauf.export"), lambda: setzen(alt), lambda: setzen(neu), rechnen=False)
        self._anzeige_aktualisieren()

    # Klicks im Bild (Zeiger-Modus)

    def _quadrat_wahl_umschalten(self, an: bool) -> None:
        self.quadrat_wahl_aktiv = an
        if an:
            self.modus_setzen(Modus.ZEIGER)
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.quadrat_klicken"))

    def klick_im_bild(self, x: float, y: float) -> None:
        """Klick wählt das Werkzeug unter dem Zeiger aus; Klick aufs Papier hebt die Auswahl auf."""
        if self.vorbereitet is None or self.ergebnis is None:
            return
        if self.quadrat_wahl_aktiv:
            self.knopf_quadrat.setChecked(False)
            if quadrat_neu_waehlen(self.vorbereitet, (x, y)):
                self.neu_rechnen()
            else:
                self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.kein_quadrat"))
            return
        self.werkzeug_auswaehlen(self._werkzeug_bei(x, y))

    def doppelklick_im_bild(self, x: float, y: float) -> None:
        """Doppelklick nimmt das Werkzeug aus dem Export oder wieder hinein (F15)."""
        if self.ergebnis is None or self.quadrat_wahl_aktiv:
            return
        index = self._werkzeug_bei(x, y)
        if index is not None:
            self.werkzeug_umschalten(index)

    # Feinschliff (F59): Eckpunkte der fertigen Kontur von Hand ziehen

    def _feinschliff_werkzeug(self):
        """Ergebnis des gewählten Werkzeugs, solange der Feinschliff läuft, sonst None. Mit gewählter Linie das
        Ergebnis der Linie (Block 144; None, wenn sie nichts gefunden hat)."""
        if self.vorschau.modus is not Modus.FEINSCHLIFF or self.ergebnis is None or self.auswahl is None:
            return None
        if not 0 <= self.auswahl < len(self.ergebnis.werkzeuge):
            return None
        w = self.ergebnis.werkzeuge[self.auswahl]
        if self.linie_gewaehlt():
            return w.linie if w.linienebene is not None else None
        return w

    def _feinschliff_beginnen(self) -> None:
        """Modus an: fein rechnen (die Marker sitzen auf der fertigen Kontur), ein einzelnes Werkzeug gleich wählen."""
        if self.ergebnis is None:
            return
        if self.veraltet or self.ergebnis.stufe is Stufe.GROB:
            self.verlauf.abschliessen()
            self.neu_rechnen(Stufe.FEIN)
        if self.auswahl is None and len(self.ergebnis.werkzeuge) == 1:
            self.werkzeug_auswaehlen(0)
        else:
            self._anzeige_aktualisieren()
        if self.auswahl is None:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_waehlen"))

    def _feinschliff_leiste(self) -> None:
        w = self._feinschliff_werkzeug()
        if w is None:
            self.label_feinschliff.setText(tx("erfassung.bild.feinschliff_waehlen"))
        else:
            self.label_feinschliff.setText(tx("erfassung.bild.feinschliff_punkte", name=self._werkzeugname(self.auswahl)))
        self.knopf_kontur_zuruecksetzen.setEnabled(w is not None and w.hand is not None)
        self.bildflaeche.anordnen()

    def _feinschliff_zeichnen(self, hoehe_px: int) -> None:
        """Marker auf den Eckpunkten der Kontur des gewählten Werkzeugs."""
        self._feinschliff_leiste()
        w = self._feinschliff_werkzeug()
        if w is None:
            return
        for x, y in mm_nach_px(w.kontur.punkte, hoehe_px):
            marker = Ziehpunkt()
            marker.setPos(float(x), float(y))
            self.vorschau.szene.addItem(marker)
            self._fs_marker.append(marker)

    def _bild_hoehe(self) -> int:
        return self.vorbereitet.entzerrt.bild.shape[0]

    def _in_mm(self, x: float, y: float) -> tuple[float, float]:
        p = px_nach_mm(np.array([[x, y]], dtype=float), self._bild_hoehe())[0]
        return float(p[0]), float(p[1])

    def feinschliff_treffer(self, x: float, y: float, radius_px: float, vorbereiten: bool = True) -> int | None:
        """Index des Eckpunkts unter (x, y) innerhalb von radius_px, sonst None.

        vorbereiten: vor dem ersten Ziehen fein rechnen, falls noch grob gerechnet ist (sonst säßen die
        Punkte auf dem Polygon statt auf der fertigen Kontur).
        """
        w = self._feinschliff_werkzeug()
        if w is None:
            return None
        if vorbereiten and w.hand is None and (self.veraltet or self.ergebnis.stufe is Stufe.GROB):
            self.verlauf.abschliessen()
            self.neu_rechnen(Stufe.FEIN)
            w = self._feinschliff_werkzeug()
            if w is None:
                return None
        px = mm_nach_px(w.kontur.punkte, self._bild_hoehe())
        abstand = np.hypot(px[:, 0] - x, px[:, 1] - y)
        i = int(np.argmin(abstand))
        return i if abstand[i] <= radius_px else None

    def feinschliff_ziehen(self, index: int, x: float, y: float) -> None:
        """Während des Ziehens: nur Linie und Marker nachführen, nichts rechnen."""
        w = self._feinschliff_werkzeug()
        if w is None or not 0 <= index < len(w.kontur.segmente):
            return
        self._fs_griff_zeigen(None)
        # mit Achse (Block 142) wandert der Spiegelpunkt mit, Punkte auf der Achse bleiben auf ihr
        self._fs_zug = self.fs_verschieben(w, index, self._in_mm(x, y))
        if self._fs_linie is not None:
            self._fs_linie.setPath(self._pfad(kontur_abtasten(self._fs_zug), self._bild_hoehe()))
        if w.symmetrie is not None:
            self.fs_vorschau(self._fs_zug)
        elif index < len(self._fs_marker):
            self._fs_marker[index].setPos(x, y)

    def feinschliff_loslassen(self) -> None:
        neu, self._fs_zug = self._fs_zug, None
        if neu is None or self._feinschliff_werkzeug() is None:
            return
        if not kontur_gueltig(neu):
            self._anzeige_aktualisieren()
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_kreuzt"))
            return
        self._hand_setzen(self.auswahl, neu, tx("erfassung.verlauf.punkt_verschoben"))

    def feinschliff_einfuegen(self, x: float, y: float, radius_px: float) -> None:
        """Doppelklick auf die Linie: neuen Punkt einfügen (auf einem Bogen bleibt der Bogen erhalten)."""
        w = self._feinschliff_werkzeug()
        if w is None or self.feinschliff_treffer(x, y, radius_px, vorbereiten=False) is not None:
            return
        punkt = self._in_mm(x, y)
        segment, abstand_mm = segment_bei(w.kontur, punkt)
        if abstand_mm * PX_PRO_MM > 1.5 * radius_px:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_linie"))
            return
        self._hand_setzen(self.auswahl, self.fs_einfuegen(w, segment, punkt), tx("erfassung.verlauf.punkt_eingefuegt"))

    def feinschliff_entfernen(self, x: float, y: float, radius_px: float) -> None:
        """Rechtsklick auf einen Punkt: entfernen, die Nachbarn werden mit einer Geraden verbunden."""
        index = self.feinschliff_treffer(x, y, radius_px)
        w = self._feinschliff_werkzeug()
        if w is None or index is None:
            return
        if len(w.kontur.segmente) <= 3:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_drei"))
            return
        neu = self.fs_entfernen(w, index)
        if not kontur_gueltig(neu):
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_ohne_punkt"))
            return
        self._hand_setzen(self.auswahl, neu, tx("erfassung.verlauf.punkt_entfernt"))

    # Bögen von Hand (Block 145): Griff in der Segmentmitte, Ziehen biegt, Rechtsklick macht gerade

    def _fs_bogen_items_leeren(self) -> None:
        """Verweise auf Bogengriff, Radiusschild und Fangmarke vergessen (die Szene ist neu gezeichnet)."""
        self._fs_griff: Bogengriff | None = None
        self._fs_griff_index: int | None = None
        self._fs_schild: Massschild | None = None
        self._fs_fangmarke: Fangmarke | None = None

    def _fs_in_szene(self, item) -> bool:
        # szene.clear() (neues Bild) löscht Items, ohne dass der Python-Verweis davon erfährt
        return item is not None and shiboken6.isValid(item) and item.scene() is self.vorschau.szene

    def _fs_griff_zeigen(self, index: int | None, mitte_px: tuple[float, float] | None = None) -> None:
        """Bogengriff auf Segment `index` setzen (an `mitte_px`, sonst in seiner Mitte); None blendet ihn aus."""
        w = self._feinschliff_werkzeug()
        if index is None or w is None or not 0 <= index < len(w.kontur.segmente):
            if self._fs_in_szene(self._fs_griff):
                self._fs_griff.setVisible(False)
            self._fs_griff_index = None
            return
        if not self._fs_in_szene(self._fs_griff):
            self._fs_griff = Bogengriff()
            self.vorschau.szene.addItem(self._fs_griff)
        if mitte_px is None:
            x, y = mm_nach_px(np.array([bogenmitte(w.kontur.segmente[index])]), self._bild_hoehe())[0]
            mitte_px = (float(x), float(y))
        self._fs_griff.setPos(*mitte_px)
        self._fs_griff.setVisible(True)
        self._fs_griff_index = index

    def feinschliff_griff_treffer(self, x: float, y: float, radius_px: float) -> int | None:
        """Segment, dessen Bogengriff (Segmentmitte) innerhalb von radius_px unter (x, y) liegt, sonst None.
        Eckpunkte haben Vorrang: auf einem Eckpunkt gibt es keinen Griff."""
        w = self._feinschliff_werkzeug()
        if w is None or self.feinschliff_treffer(x, y, radius_px, vorbereiten=False) is not None:
            return None
        mitten = mm_nach_px(np.array([bogenmitte(s) for s in w.kontur.segmente]), self._bild_hoehe())
        abstand = np.hypot(mitten[:, 0] - x, mitten[:, 1] - y)
        i = int(np.argmin(abstand))
        return i if abstand[i] <= radius_px else None

    def feinschliff_hover(self, x: float, y: float, radius_px: float) -> str | None:
        """Zeiger ohne gedrückte Taste: Griff auf dem Segment unter dem Zeiger zeigen, nur dort. Liefert "punkt",
        "griff" oder None (für die Zeigerform)."""
        w = self._feinschliff_werkzeug()
        if w is None:
            self._fs_griff_zeigen(None)
            return None
        if self.feinschliff_treffer(x, y, radius_px, vorbereiten=False) is not None:
            self._fs_griff_zeigen(None)
            return "punkt"
        griff = self.feinschliff_griff_treffer(x, y, radius_px)
        if griff is not None:
            self._fs_griff_zeigen(griff)
            return "griff"
        segment, abstand_mm = segment_bei(w.kontur, self._in_mm(x, y))
        self._fs_griff_zeigen(segment if abstand_mm * PX_PRO_MM <= radius_px else None)
        return None

    def _fs_zug_zeigen(self, w, kontur: Kontur) -> None:
        """Linie (mit Achse beide Hälften und die Marker) während eines Zugs nachführen, nichts rechnen."""
        if self._fs_linie is not None:
            self._fs_linie.setPath(self._pfad(kontur_abtasten(kontur), self._bild_hoehe()))
        if w.symmetrie is not None:
            self.fs_vorschau(kontur)

    def feinschliff_biegen(self, index: int, x: float, y: float, radius_px: float, frei: bool = False) -> None:
        """Während des Biegens: Bogen durch Anfang, Zeiger und Ende des Segments zeigen, Radius neben dem Griff und in
        der Statuszeile, bei knickfreiem Anschluss einen Ring am Eckpunkt. `frei` (Alt): ohne Fang."""
        w = self._feinschliff_werkzeug()
        if w is None or not 0 <= index < len(w.kontur.segmente):
            return
        neu, info = self.fs_biegen(w, index, self._in_mm(x, y), radius_px / PX_PRO_MM, frei)
        self._fs_zug = neu
        self._fs_zug_zeigen(w, neu)
        hoehe = self._bild_hoehe()
        gx, gy = mm_nach_px(np.array([info.mitte]), hoehe)[0]
        self._fs_griff_zeigen(index, (float(gx), float(gy)))
        szene = self.vorschau.szene
        if self._fs_in_szene(self._fs_schild):
            szene.removeItem(self._fs_schild)
        if info.radius > 0:
            wert = zahl(info.radius)
            text = tx("erfassung.bild.bogen_radius", wert=wert)
            status = tx("erfassung.status.feinschliff_bogen_tangente" if info.fang == "tangente"
                        else "erfassung.status.feinschliff_bogen", wert=wert)
        else:
            text = tx("erfassung.bild.bogen_gerade")
            status = tx("erfassung.status.feinschliff_bogen_gerade")
        self._fs_schild = Massschild(text)
        self._fs_schild.setZValue(7)
        self._fs_schild.setPos(float(gx) + 12 / max(self.vorschau.transform().m11(), 1e-6), float(gy))
        szene.addItem(self._fs_schild)
        if info.fang == "tangente" and info.anschluss is not None:
            if not self._fs_in_szene(self._fs_fangmarke):
                self._fs_fangmarke = Fangmarke()
                szene.addItem(self._fs_fangmarke)
            px, py = mm_nach_px(w.kontur.punkte[info.anschluss:info.anschluss + 1], hoehe)[0]
            self._fs_fangmarke.setPos(float(px), float(py))
            self._fs_fangmarke.setVisible(True)
        elif self._fs_in_szene(self._fs_fangmarke):
            self._fs_fangmarke.setVisible(False)
        self.statusBar().melden(BEREICH_ERFASSUNG, status)

    def feinschliff_biegen_loslassen(self) -> None:
        """Biegen beenden: ein Schritt „Segment gebogen“, außer es hat sich nichts geändert oder die Kontur kreuzte
        sich selbst (dann zurück, mit der Meldung wie beim Punktverschieben)."""
        neu, self._fs_zug = self._fs_zug, None
        w = self._feinschliff_werkzeug()
        if neu is None or w is None:
            return
        if _konturen_gleich(neu, w.kontur):
            self._anzeige_aktualisieren()
            return
        if not kontur_gueltig(neu):
            self._anzeige_aktualisieren()
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_bogen_kreuzt"))
            return
        if not _ecken_bleiben(w.kontur, neu):
            # Sicherung: Spiegeln hätte Eckpunkte verschoben (Bogen über die Achse), Endpunkte bleiben aber
            self._anzeige_aktualisieren()
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_bogen_achse"))
            return
        self._hand_setzen(self.auswahl, neu, tx("erfassung.verlauf.segment_gebogen"))

    def feinschliff_zug_abbrechen(self) -> None:
        """Esc während des Biegens: alles wie vor dem Zug, kein Schritt; der Feinschliff bleibt an."""
        self._fs_zug = None
        self._anzeige_aktualisieren()

    def feinschliff_rechtsklick(self, x: float, y: float, radius_px: float) -> None:
        """Rechtsklick ohne Bewegung: auf einem Eckpunkt entfernen, auf dem Bogengriff das Segment gerade machen."""
        if self.feinschliff_treffer(x, y, radius_px) is not None:
            self.feinschliff_entfernen(x, y, radius_px)
            return
        segment = self.feinschliff_griff_treffer(x, y, radius_px)
        if segment is not None:
            self.feinschliff_gerade(segment)

    def feinschliff_gerade(self, index: int) -> None:
        """Segment `index` wieder gerade, als Schritt „Segment gerade“ (mit Achse auch sein Spiegelbild)."""
        w = self._feinschliff_werkzeug()
        if w is None or not 0 <= index < len(w.kontur.segmente):
            return
        if not w.kontur.segmente[index].ist_bogen:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_schon_gerade"))
            return
        neu = self.fs_gerade(w, index)
        if not kontur_gueltig(neu):
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_kreuzt_gerade"))
            return
        self._hand_setzen(self.auswahl, neu, tx("erfassung.verlauf.segment_gerade"))

    def feinschliff_klick(self, x: float, y: float) -> None:
        """Klick im Feinschliff wählt ein Werkzeug (auch im Rand zwischen Fläche und Kontur); Papier ändert nichts."""
        if self.ergebnis is None:
            return
        index = self._werkzeug_bei(x, y)
        if index is None:
            for i, w in enumerate(self.ergebnis.werkzeuge):
                umriss = mm_nach_px(kontur_abtasten(w.kontur), self._bild_hoehe()).astype(np.float32)
                if cv2.pointPolygonTest(umriss.reshape(-1, 1, 2), (float(x), float(y)), False) >= 0:
                    index = i
                    break
        if index is not None and index != self.auswahl:
            self.werkzeug_auswaehlen(index)

    def feinschliff_zuruecksetzen(self) -> None:
        """Hand-Kontur des gewählten Werkzeugs verwerfen, es gilt wieder die gerechnete Kontur."""
        w = self._feinschliff_werkzeug()
        if w is not None and w.hand is not None:
            self._hand_setzen(self.auswahl, None, tx("erfassung.verlauf.kontur_zurueckgesetzt"))

    def _hand_setzen(self, index: int, kontur: Kontur | None, name: str) -> None:
        """Hand-Kontur eines Werkzeugs setzen (None: entfernen), als Schritt im Verlauf."""
        if index == self.auswahl and self.linie_gewaehlt():
            self._linie_hand_setzen(index, kontur, name)
            return
        v = self.vorbereitet
        w = self.ergebnis.werkzeuge[index]
        if kontur is not None and w.symmetrie is not None:
            kontur = self._fs_symmetrisch(w, kontur)        # mit Achse bleibt die Hand-Kontur symmetrisch (Block 142)
        vorher = [h.kopie() for h in v.handkonturen]
        hand = handkontur_fuer(v.handkonturen, w.werkzeug.aussen)
        if kontur is None:
            if hand is None:
                return
            v.handkonturen.remove(hand)
        elif hand is None:
            hand = Handkontur(punkt_im_werkzeug(w.werkzeug.aussen), kontur_kopie(kontur),
                              v.korrektur.stand())
            v.handkonturen.append(hand)
        else:
            # Die bearbeitete Kontur enthält die bisher gemalten Striche schon (Block 95a): neuer Stand.
            hand.kontur = kontur_kopie(kontur)
            if not v.korrektur.stand_gleich(hand.pinsel_stand):
                hand.pinsel_stand = v.korrektur.stand()
        nachher = [h.kopie() for h in v.handkonturen]

        def setzen(stand: list[Handkontur]) -> None:
            v.handkonturen[:] = [h.kopie() for h in stand]

        self._merken(name, lambda: setzen(vorher), lambda: setzen(nachher))
        self.verlauf.abschliessen()
        if kontur is None:
            self.neu_rechnen(Stufe.FEIN)            # die gerechnete Kontur gibt es nur neu gerechnet
        else:
            # Nur dieses Werkzeug ändert sich: direkt eintragen statt neu rechnen.
            w.kontur = kontur_kopie(kontur)
            w.abmessungen = abmessungen(kontur_abtasten(w.kontur))
            w.hand = hand
            self._anzeige_aktualisieren()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_schritt", schritt=name))

    def _linie_hand_setzen(self, index: int, kontur: Kontur | None, name: str) -> None:
        """Hand-Kontur der Linienebene von Werkzeug `index` setzen (None: entfernen), als Schritt im Verlauf
        (Block 144). Die Kontur ist die fertige Linie samt Einzug; ihr Pinselstand gehört zur Linienkorrektur."""
        v = self.vorbereitet
        ebene = self.linienebene_von(index)
        l = self.ergebnis.werkzeuge[index].linie
        if ebene is None:
            return
        if kontur is not None and l is not None and l.symmetrie is not None:
            kontur = self._fs_symmetrisch(l, kontur)
        k = v.linienkorrektur()
        vorher = self._linien_stand()
        if kontur is None:
            if ebene.hand is None:
                return
            ebene.hand = None
        elif ebene.hand is None:
            ebene.hand = Handkontur(ebene.punkt, kontur_kopie(kontur), k.stand())
        else:
            ebene.hand.kontur = kontur_kopie(kontur)
            if not k.stand_gleich(ebene.hand.pinsel_stand):
                ebene.hand.pinsel_stand = k.stand()
        nachher = self._linien_stand()
        self._merken(name, lambda: self._linien_stand_setzen(vorher), lambda: self._linien_stand_setzen(nachher))
        self.verlauf.abschliessen()
        if kontur is None or l is None:
            self.neu_rechnen(Stufe.FEIN)
        else:
            l.kontur = kontur_kopie(kontur)
            l.abmessungen = abmessungen(kontur_abtasten(l.kontur))
            l.hand = ebene.hand
            self._anzeige_aktualisieren()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.feinschliff_schritt", schritt=name))

    # Werkzeugbibliothek (Suite S1, S2, S15)

    def _bibliothek_indizes(self) -> list[int]:
        """Das gewählte Werkzeug, ohne Auswahl alle für den Export gewählten."""
        if self.ergebnis is None:
            return []
        if self.auswahl is not None and 0 <= self.auswahl < len(self.ergebnis.werkzeuge):
            return [self.auswahl]
        return [i for i, w in enumerate(self.ergebnis.werkzeuge) if w.aktiv]

    def in_bibliothek_dialog(self) -> None:
        indizes = self._bibliothek_indizes()
        if not indizes:
            return
        if self.ersetzen_ziel is not None:                   # Neu erfassen: genau ein Werkzeug ersetzt den Eintrag
            if len(indizes) != 1:
                self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.ersetzt_waehlen",
                                                              name=self._ersetzen_name()))
                return
            self.eintrag_ersetzen(indizes[0])
            return
        self._fein_sicherstellen()
        if not self._verwaiste_linien_ok(indizes):
            return
        angaben = self._uebernahme_angaben(indizes)
        if angaben is not None:
            self.in_bibliothek_uebernehmen(indizes, angaben)

    def _uebernahme_angaben(self, indizes: list[int]) -> list[Uebernahmeangaben] | None:
        """Übernahmedialog für diese Werkzeuge, vorbelegt mit den Namensvorschlägen; None bei Abbrechen oder ohne
        Bibliothek."""
        self._fein_sicherstellen()
        bib = self._bibliothek()
        if bib is None:
            QMessageBox.warning(self, tx("erfassung.meldung.bibliothek_fehlt"), "\n".join(self.bibliothek_dienst.fehler))
            return None
        werkzeuge = []
        for i in indizes:
            a = self.ergebnis.werkzeuge[i].abmessungen
            werkzeuge.append((tx("erfassung.liste.kurz", nr=i + 1, laenge=zahl(a.laenge_mm), breite=zahl(a.breite_mm)),
                              namensvorschlag(self.ergebnis, i), self._vorschaubild(i)))
        katalog = Katalogliste.ableiten(bib.eintraege.values(), self.bibliothek_ansicht.kataloge)
        dialog = UebernahmeDialog(self, werkzeuge, bib.kategorien, katalog,
                                  tagliste(bib.eintraege.values(), bib.listen["tag"]), bib,
                                  self.bibliothek_ansicht.listenwert_anlegen)
        return dialog.angaben() if dialog.exec() == QDialog.Accepted else None

    # Aus der Erfassung direkt in einen neuen Einsatz (S72)

    def _erfassung_indizes(self) -> list[int]:
        """Alle für den Export gewählten Werkzeuge der Erfassung, unabhängig von der Auswahl in der Liste."""
        if self.ergebnis is None:
            return []
        return [i for i, w in enumerate(self.ergebnis.werkzeuge) if w.aktiv]

    def einsatz_aus_erfassung(self) -> bool:
        """„Neuer Einsatz aus Erfassung“ (S72). Ein Einsatz verweist auf Einträge der Bibliothek; deshalb läuft zuerst
        die gewohnte Übernahme mit dem Dialog (vorbelegt, ein Klick genügt), dann liegen die übernommenen Werkzeuge
        untereinander in einem neuen, ungespeicherten Einsatz, und der Bereich Einsatz ist offen. Die Rückfrage für
        einen ungespeicherten Einsatz kommt vorher; Abbrechen dort oder im Dialog ändert nichts. Wer beim gleichen
        Namen „Überschreiben“ wählt, bekommt den vorhandenen Eintrag in den Einsatz."""
        if self.ersetzen_ziel is not None:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.erst_abschliessen"))
            return False
        indizes = self._erfassung_indizes()
        if not indizes:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.keine_gewaehlt"))
            return False
        a = self.einsatz_ansicht
        if a.bib is None or a.ablage != self.ablage:
            a.laden(self.ablage, einlesen=False)
        if not a.verwerfen_ok():
            return False
        self._fein_sicherstellen()
        if not self._verwaiste_linien_ok(indizes):
            return False
        angaben = self._uebernahme_angaben(indizes)
        if angaben is None:
            return False
        gespeichert = self.in_bibliothek_uebernehmen(indizes, angaben)
        if not gespeichert:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.kein_einsatz"))
            return False
        meldung = self.statusBar().meldung(BEREICH_ERFASSUNG)
        if not a.neu_aus_werkzeugen([e.kennung for e in gespeichert], fragen=False):
            return False
        self.bereich_setzen(BEREICH_EINSATZ)
        self.statusBar().showMessage(saetze(meldung, a.letzte_meldung))
        return True

    def _verwaiste_linien_ok(self, indizes: list[int]) -> bool:
        """Vor dem Übernehmen (Block 144): Gibt es Linienebenen, deren Anker kein Werkzeug mehr trifft, würde deren
        Linie nicht gespeichert oder aktualisiert. Rückfrage nur, wenn eines der übernommenen Werkzeuge `indizes` das
        nächstgelegene zu so einem Anker ist (`_verwaist_betroffen`); True heißt übernehmen."""
        if self.ergebnis is None or not self.ergebnis.linien_verwaist:
            return True
        if not self._verwaist_betroffen() & set(indizes):
            return True
        n = len(self.ergebnis.linien_verwaist)
        antwort = QMessageBox.question(self, tx("erfassung.meldung.linie_verwaist_titel"),
                                       tx("erfassung.meldung.linie_verwaist", n=n),
                                       QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        return antwort == QMessageBox.Yes

    def _bibliothek(self) -> Bibliothek | None:
        """Die gemeinsame Bibliothek des Hauptordners (S76), bei Bedarf jetzt geladen; None, wenn nicht erreichbar."""
        return self.bibliothek_dienst.sicherstellen(self.ablage)

    def _vorschaubild(self, index: int) -> np.ndarray | None:
        """Freigestellter Bildausschnitt in grober Auflösung (2 px/mm) für die Liste im Übernahmedialog."""
        try:
            return bildausschnitt(self.ergebnis.vorbereitet.entzerrt.bild, self.ergebnis.werkzeuge[index].kontur,
                                  px_pro_mm=2.0)[0]
        except (cv2.error, ValueError):
            return None

    def _fein_sicherstellen(self) -> None:
        """Übernommen wird die feine Kontur, wie beim Export (F56)."""
        if self.ergebnis is not None and (self.ergebnis.stufe is Stufe.GROB or self.veraltet):
            self.neu_rechnen(Stufe.FEIN)

    def _korrektur_sichern(self) -> None:
        """Pinselstriche auf die Platte, bevor die Bibliothek das Foto samt Korrektur nach `Fotos/` kopiert (Block 110)."""
        if self.vorbereitet is not None:
            try:
                self.vorbereitet.korrektur_speichern()
            except OSError:
                pass                                    # ohne Korrektur-Kopie weiter; die Kontur ist gespeichert

    def _in_fotoablage(self, pfad: Path) -> bool:
        """Liegt `pfad` unter Bibliothek/Fotos (eine Kopie, geöffnet zum Weiterbearbeiten, Block 110)?"""
        try:
            relativ = Path(pfad).resolve().relative_to((self.bibliotheksordner / ORDNER_FOTOS).resolve())
        except (ValueError, OSError):
            return False
        return bool(relativ.parts)

    def in_bibliothek_uebernehmen(self, indizes: list[int],
                                  angaben: list[Uebernahmeangaben] | None = None) -> list[Eintrag]:
        """Werkzeuge mit den Angaben aus dem Dialog speichern (Name, Kategorie, Höhe, Katalogdaten); ohne Angaben
        gelten Namensvorschlag und „Ohne Kategorie“, ein leerer Name wird zum Vorschlag.

        Gibt es den Namen schon (Groß/Klein und Leerzeichen egal), fragt `namensrueckfrage`: Überschreiben
        ersetzt Kontur, Bild und Herkunft des vorhandenen Eintrags wie „Neu erfassen“. Ausgefüllte Angaben
        ersetzen dabei die alten Werte (Kategorie außer „Ohne Kategorie“, Höhe, jedes Katalogfeld einzeln),
        leere lassen sie stehen; Name, Kennung und Standard bleiben, Einsätze bekommen die neue Kontur. Als
        neues Werkzeug heißt es „Name (2)“, Abbrechen lässt dieses Werkzeug aus."""
        if self.ergebnis is None or not indizes:
            return []
        self._fein_sicherstellen()
        self._korrektur_sichern()
        angaben = angaben or [Uebernahmeangaben(name=namensvorschlag(self.ergebnis, i)) for i in indizes]
        gespeichert: list[Eintrag] = []
        neu_namen: list[str] = []
        neue_kategorien: list[str] = []
        ueberschrieben: list[str] = []
        uebersprungen: list[str] = []
        linie_weg: list[str] = []                        # Block 144: alte Linie entfernt, weil das Foto neu ist
        dienst = self.bibliothek_dienst
        bib = self._bibliothek()
        if bib is None:
            QMessageBox.warning(self, tx("erfassung.meldung.uebernahme_fehlgeschlagen"), "\n".join(dienst.fehler))
            return []
        try:
            # eine Meldung an alle Ansichten am Ende (S76); die Gruppe „Diese Sitzung“ steht dann schon (S77)
            with bib.sammeln("uebernommen"):
                for a in angaben:                            # Angaben ohne Dialog; im Dialog legt die Rückfrage an (S83)
                    if a.kategorie != OHNE_KATEGORIE and a.kategorie not in bib.kategorien:
                        bib.kategorie_anlegen(a.kategorie)
                        neue_kategorien.append(a.kategorie)
                kandidaten = [(*eintrag_aus_erkennung(self.ergebnis, i, a.name.strip() or None, a.kategorie,
                                                      a.hoehe_mm, a.katalogdaten(), a.tags), a, i)
                              for i, a in zip(indizes, angaben)]
                # Wie viele Namen kollidieren (auch untereinander): danach richtet sich „Für alle weiteren“
                belegt = {namensschluessel(e.name) for e in bib.eintraege.values()}
                offen = 0
                for eintrag, _bild, _angaben, _i in kandidaten:
                    schluessel = namensschluessel(eintrag.name)
                    offen += schluessel in belegt
                    belegt.add(schluessel)
                fuer_alle: str | None = None
                for eintrag, bild, a, i in kandidaten:
                    vorhanden = bib.mit_namen(eintrag.name)
                    if vorhanden is None:
                        gespeichert.append(bib.speichern(eintrag, bild))
                        dienst.sitzung_merken([eintrag.kennung], melden=False)
                        neu_namen.append(eintrag.name)
                        continue
                    offen -= 1
                    antwort = fuer_alle
                    if antwort is None:
                        antwort, alle = self.namensrueckfrage(vorhanden.name, offen > 0)
                        if alle:
                            fuer_alle = antwort
                    if antwort == UEBERSCHREIBEN:
                        entfernt, neues_foto = self._linie_ueberschreiben(vorhanden, eintrag, i)
                        ersetzt = self._ueberschreiben(vorhanden.kennung, eintrag, bild, a, entfernt)
                        if ersetzt is None:
                            uebersprungen.append(eintrag.name)
                        else:
                            bib.eintraege[ersetzt.kennung] = ersetzt
                            gespeichert.append(ersetzt)
                            dienst.sitzung_merken([ersetzt.kennung], melden=False)
                            ueberschrieben.append(ersetzt.name)
                            if neues_foto:
                                linie_weg.append(ersetzt.name)
                    elif antwort == ALS_NEU:
                        eintrag.name = freier_name(eintrag.name, (e.name for e in bib.eintraege.values()))
                        gespeichert.append(bib.speichern(eintrag, bild))
                        dienst.sitzung_merken([eintrag.kennung], melden=False)
                        neu_namen.append(eintrag.name)
                    else:
                        uebersprungen.append(eintrag.name)
        except OSError as fehler:
            QMessageBox.warning(self, tx("erfassung.meldung.uebernahme_fehlgeschlagen"),
                                f"{self.bibliotheksordner}\n{fehler}")
        teile = []
        liste = tx("befunde.trenner").join
        if neue_kategorien:
            teile.append(tx("erfassung.uebernahme.neue_kategorie_status", namen=liste(neue_kategorien)))
        if neu_namen:
            teile.append(tx("erfassung.uebernahme.uebernommen", namen=liste(neu_namen)))
        if ueberschrieben:
            teile.append(tx("erfassung.uebernahme.ueberschrieben", namen=liste(ueberschrieben)))
        if linie_weg:
            teile.append(tx("erfassung.uebernahme.linie_neues_foto", namen=liste(linie_weg)))
        if uebersprungen:
            teile.append(tx("erfassung.uebernahme.nicht_uebernommen", namen=liste(uebersprungen)))
        if teile:
            self.statusBar().melden(BEREICH_ERFASSUNG, saetze(*(satz(t) for t in teile)))
        return gespeichert

    def _ueberschreiben(self, kennung: str, eintrag: Eintrag, bild: np.ndarray | None,
                        angaben: Uebernahmeangaben, linie_entfernt: bool = False) -> Eintrag | None:
        """Vorhandenen Eintrag über den Weg von „Neu erfassen“ ersetzen: ein Schritt im Bibliotheksverlauf.
        Ausgefüllte Angaben gewinnen, leere lassen den alten Wert; „Ohne Kategorie“ zählt als leer."""
        ansicht = self.bibliothek_ansicht
        kategorie = None if angaben.kategorie == OHNE_KATEGORIE else angaben.kategorie
        if ansicht.bib is None or ansicht.ablage != self.ablage:
            ansicht.laden(self.ablage, einlesen=False)   # dieselbe Bibliothek wie die Übernahme (S76)
        if not ansicht.eintrag_ersetzen(kennung, eintrag, bild, kategorie, tx("erfassung.verlauf.ueberschreiben"),
                                        angaben.hoehe_mm, angaben.katalogdaten(), angaben.tags,
                                        art="uebernommen", linie_entfernt=linie_entfernt):
            QMessageBox.warning(self, tx("erfassung.meldung.ueberschreiben_fehlgeschlagen"), ansicht.letzte_meldung)
            return None
        return ansicht.bib.eintraege[kennung]

    def _namensrueckfrage_dialog(self, name: str, weitere: bool) -> tuple[str, bool]:
        box = QMessageBox(QMessageBox.Question, tx("erfassung.uebernahme.titel"),
                          tx("erfassung.uebernahme.schon_da", name=name), parent=self)
        box.setInformativeText(tx("erfassung.uebernahme.schon_da_info"))
        knopf_ueber = box.addButton(tx("erfassung.uebernahme.ueberschreiben"), QMessageBox.AcceptRole)
        knopf_neu = box.addButton(tx("erfassung.uebernahme.als_neu"), QMessageBox.ActionRole)
        knopf_ab = box.addButton(tx("erfassung.uebernahme.abbrechen"), QMessageBox.RejectRole)
        box.setDefaultButton(knopf_neu)
        box.setEscapeButton(knopf_ab)
        kaestchen = None
        if weitere:
            kaestchen = QCheckBox(tx("erfassung.uebernahme.fuer_alle"))
            box.setCheckBox(kaestchen)
        box.exec()
        geklickt = box.clickedButton()
        antwort = UEBERSCHREIBEN if geklickt == knopf_ueber else ALS_NEU if geklickt == knopf_neu else UEBERSPRINGEN
        return antwort, kaestchen is not None and kaestchen.isChecked()

    # Export

    def _export_ziel(self) -> Path:
        """Ordner und Basisname (ohne Endung) für den Export-Dialog: neben dem Bild, gleicher Name (F26). Für ein Foto
        aus der Bibliothek (Block 110) der zuletzt beim Export gewählte Ordner, sonst der letzte Bildordner, sonst
        der Benutzerordner: Exporte gehören nicht nach Bibliothek/Fotos."""
        bild = Path(self.vorbereitet.pfad)
        if not self._in_fotoablage(bild):
            return bild.parent / bild.stem
        gemerkt = self.extra.get(EXPORT_MERKSCHLUESSEL)
        for k in (gemerkt.get("ordner") if isinstance(gemerkt, dict) else None, self.extra.get("letzter_ordner")):
            try:
                if isinstance(k, str) and k.strip() and Path(k).is_dir() and not self._in_fotoablage(Path(k) / "x"):
                    return Path(k) / bild.stem
            except (OSError, ValueError):
                continue
        return Path.home() / bild.stem

    def export_dialog(self) -> list[Path]:
        """„Exportieren …“ (Block 114): Formate DXF/SVG, Ordner und Name im gemeinsamen Export-Dialog. Die Anfangswahl
        kommt aus den Einstellungen und wird nach dem Exportieren dorthin zurückgeschrieben."""
        if self.ergebnis is None or self.vorbereitet is None:
            return []
        self._einstellungen_aus_reglern()
        start = {s for s, an in (("dxf", self.einst.dxf_exportieren), ("svg", self.einst.svg_exportieren)) if an}
        wahl = gui_exportdialog.export_fragen(
            self, tx("erfassung.fuss.export_titel"), gui_exportdialog.FORMATE_ERFASSUNG, self._export_ziel(),
            merk_schluessel=EXPORT_MERKSCHLUESSEL, merker=self.extra, ordner_merken=False,
            formate_start=start or None)
        if wahl is None:
            return []
        self.einst.dxf_exportieren = "dxf" in wahl.formate
        self.einst.svg_exportieren = "svg" in wahl.formate
        return self.exportieren({s: wahl.pfad(s) for s in wahl.formate})

    def exportieren(self, pfade: dict[str, str | Path]) -> list[Path]:
        """Schreibt je Format („dxf“, „svg“) an den fertigen Pfad und legt den Ordner an."""
        if self.ergebnis is None or self.vorbereitet is None:
            return []
        if not pfade:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.kein_format"))
            return []
        if self.ergebnis.stufe is Stufe.GROB or self.veraltet:
            self.neu_rechnen(Stufe.FEIN)            # exportiert wird immer die feine Kontur (F56)
        try:
            for ordner in {Path(p).parent for p in pfade.values()}:
                ordner.mkdir(parents=True, exist_ok=True)
            geschrieben = exportieren(self.ergebnis, pfade)
            self.vorbereitet.korrektur_speichern()
        except OSError as fehler:
            QMessageBox.warning(self, tx("erfassung.meldung.export_fehlgeschlagen"), str(fehler))
            return []
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.status.geschrieben",
                                                      dateien=tx("befunde.trenner").join(
                                                          p.name for p in geschrieben)))
        gui_exportdialog.export_erledigt()             # Spendenhinweis (Block 138)
        return geschrieben


def main() -> int:
    from . import protokoll
    protokoll.einrichten()
    protokoll.log.info("%s %s", programm.NAME, __version__)
    programm.taskleiste_kennung()
    from . import netzdatei
    netzdatei.dateigrenze_anheben()                      # 512 offene Dateiströme reichen in langen Sitzungen nicht sicher
    QApplication.setApplicationName(programm.NAME)       # vor jedem Pfadzugriff über QStandardPaths
    app = QApplication(sys.argv)
    app.setApplicationDisplayName(programm.titel())       # Dialoge zeigen „… - PasstScho 0.8.0“ im Titel
    app.setWindowIcon(QIcon(str(programm.SYMBOL)))
    programm.einstellungen_uebernehmen()                  # erster Start unter dem neuen Namen (Block 119)
    stil_anwenden(app)                       # Inter und kleines Stylesheet vor dem Fensteraufbau (Block 113)
    gui_rad.installieren(app)
    from . import speicherbereinigung
    speicherbereinigung.einrichten(app)      # Zyklen nur im GUI-Thread sammeln (Block 107)
    fenster = Hauptfenster()
    fenster.automatisch_sichern = True                   # nur das echte Programm sichert beim Schließen
    protokoll.meldung_setzen(lambda titel, text: QMessageBox.critical(fenster, titel, text))
    fenster.show()
    fenster.netz_und_hinweise_starten()       # Versionssuche und Hinweise nur im echten Programm (Block 138)
    from .gui_3dmaus import einrichten as maus3d_einrichten
    maus3d = maus3d_einrichten(app)          # 3D-Maus (Block 100), ohne hidapi oder Gerät: None bzw. untätig
    protokoll.waechter_starten(fenster)
    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        fenster.bild_laden(sys.argv[1])
    ergebnis = app.exec()
    if maus3d is not None:
        maus3d.stoppen()
    protokoll.waechter_stoppen()
    from .gui_vorschau3d import rechenprozess_beenden
    rechenprozess_beenden()
    return ergebnis
