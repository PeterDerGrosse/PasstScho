# SPDX-License-Identifier: GPL-3.0-or-later
"""Bausteine der Oberfläche nach dem Entwurf: Akkordeon-Abschnitt, Werkzeugkarten, Bildfläche mit
schwebenden Leisten und das Maßschild im Bild. Farben kommen aus stil.py.

Seit Block 113 außerdem die Bausteine für den Umbau der Seiten (Blöcke 114 bis 118). Ihre Schnittstelle ist
eingefroren: Die Spuren nutzen sie, ohne bausteine.py oder stil.py zu ändern. Neues kommt dazu, nichts wird
umbenannt.

- Gruppe(titel, kurzfassung="", aufgeklappt=False, schluessel=None): einklappbare Gruppe im Inspektor
  (Entwurf .grp/.gh/.s). inhalt_layout, kurz_setzen, titel_setzen, setAufgeklappt, aufgeklappt, umgeschaltet(bool),
  setTrennlinie. Mit schluessel merkt sich gruppen_zustand den Klappzustand (das Hauptfenster speichert ihn).
- Aktionsleiste(): 52 px unter dem Kopf; links()/rechts() liefern die Layouts, links_hinzufuegen/rechts_hinzufuegen,
  trenner(seite), info(text, seite).
- Inspektor(breite=380): fester Rahmen, kopf_layout (z. B. Reiter Einsatz/Auswahl), Scrollinhalt inhalt_layout,
  feste Fußzeile fuss_layout mit fuss_hinzufuegen/fuss_zeile für Auswahl-Aktionen. inhalt_breite_ok(inspektor).
- SchwebendeLeiste(parent_flaeche, ausrichtung, position, abstand): Werkzeugleiste über einer Fläche, knopf(),
  aktion_hinzufuegen(), trenner(), anordnen().
- Knöpfe: hauptaktion(), gefahr_knopf(), ghost_knopf(), knopf(); Rollen im Stylesheet: haupt, gefahr, ghost.
- Kleinteile: feldzeile() (Beschriftung 96 px + Felder, .fr/.fl), sektion_label() (.sec), chip() (.chip),
  zeilenkarte() (Karte einer Liste im Inspektor), Segmente (.seg mit Zähler im Text), infoleiste() (36 px unter
  einer Ansicht), schatten_setzen() (Hilfe-Karten), schmal_machen().
- Expertenmodus (Block 144): nur_experte(element, *, abweichend=None) meldet ein Widget, eine Zeile oder eine QAction
  als „nur im Expertenmodus“ an; expertenmodus_anwenden(an), expertenmodus_aktiv(), experten_hinweise_aktualisieren()
  (nach Wertänderungen; „● angepasst“ im Kopf der Gruppe oder des Abschnitts, wenn ein dort versteckter Wert vom
  Standard abweicht), experten_melder().umgeschaltet(bool) für Seiten mit eigener Sichtbarkeitslogik, huelle() als
  Behälter für Zellen eines Rasters.
"""

from __future__ import annotations

import html
import itertools
from typing import Callable

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QBrush, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractScrollArea,
    QAbstractSpinBox,
    QButtonGroup,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsItem,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

import shiboken6

from .sprache import tx
from . import stil
from .stil import BREITE_INSPEKTOR, HOEHE_AKTIONSLEISTE, farbe, symbol

ROLLE_NAME = Qt.UserRole + 1
ROLLE_MASSE = Qt.UserRole + 2
ROLLE_RASTER = Qt.UserRole + 3


def neu_polieren(widget: QWidget) -> None:
    """Nach dem Ändern einer Stylesheet-Eigenschaft das Aussehen neu berechnen."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def trenner(name: str = "trenner", senkrecht: bool = False, laenge: int = 24) -> QWidget:
    linie = QWidget()
    linie.setObjectName(name)
    if senkrecht:
        linie.setFixedSize(1, laenge)
    else:
        linie.setFixedHeight(1)
    return linie


class KurzLabel(QLabel):
    """Einzeiliges Label, das bei Platzmangel mit „…“ kürzt statt das Panel zu verbreitern."""

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(0, super().minimumSizeHint().height())

    def setText(self, text: str) -> None:  # noqa: N802
        super().setText(text)
        self.setToolTip(text)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        text = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width())
        p.setPen(self.palette().color(self.foregroundRole()))
        p.drawText(self.rect(), int(self.alignment()) | Qt.AlignVCenter, text)


DETAIL_BREITE = 380    # Breite des Detailfelds rechts in den Reitern Werkzeuge, Einsätze und Schubladen


class PanelRolle(QScrollArea):
    """Scrollbereich des Panels: verlangt so viel Breite, wie sein Inhalt mindestens braucht.

    Mit ausgeschalteter waagrechter Leiste würde ein zu schmaler Bereich den Inhalt rechts
    abschneiden. So wächst das Panel stattdessen mit, auch wenn sich Texte ändern.
    `zu_schmal` meldet, wenn der Platz nicht mehr reicht (der Teiler reagiert darauf nicht von selbst).
    """

    zu_schmal = Signal()

    def __init__(self, inhalt: QWidget) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidget(inhalt)
        inhalt.installEventFilter(self)

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if objekt is self.widget() and ereignis.type() in (QEvent.LayoutRequest, QEvent.Resize):
            self.updateGeometry()
            if self.minimumSizeHint().width() > self.width():
                self.zu_schmal.emit()
        return super().eventFilter(objekt, ereignis)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        basis = super().minimumSizeHint()
        inhalt = self.widget()
        breite = max(inhalt.minimumSizeHint().width(), inhalt.minimumWidth())             + self.verticalScrollBar().sizeHint().width() + 2 * self.frameWidth()
        return QSize(max(basis.width(), breite), basis.height())


class _Klappbar:
    """Gemeinsame Klappmechanik von Abschnitt und Gruppe. Erwartet self.kopf (Knopf), self.inhalt (Widget) und das
    Signal umgeschaltet(bool) in der Klasse, die davon erbt."""

    aufgeklappt: bool
    _angepasst = False

    def _klappen(self, offen: bool, melden: bool = True) -> None:
        self.aufgeklappt = offen
        self.inhalt.setVisible(offen)
        self._kopf_tipp()
        self.kopf.setAccessibleDescription(tx("bausteine.gruppe.aufgeklappt") if offen
                                           else tx("bausteine.gruppe.zugeklappt"))
        if melden:
            self.umgeschaltet.emit(offen)

    def _kopf_tipp(self) -> None:
        if self._angepasst:
            self.kopf.setToolTip(tx("bausteine.experte.angepasst_tipp"))
        else:
            self.kopf.setToolTip(tx("bausteine.gruppe.zuklappen") if self.aufgeklappt
                                 else tx("bausteine.gruppe.aufklappen"))

    @staticmethod
    def _angepasst_label() -> QLabel:
        label = QLabel(tx("bausteine.experte.angepasst"))
        label.setObjectName("angepasst")
        label.setProperty("rolle", "geaendert")
        label.setProperty("_schmal", True)
        label.setAttribute(Qt.WA_TransparentForMouseEvents)
        label.hide()
        return label

    def angepasst_setzen(self, an: bool) -> None:
        """Expertenmodus (Block 144): „● angepasst“ im Kopf, wenn ein hier versteckter Wert vom Standard abweicht.
        Der Tooltip am Kopf verweist dann auf den Expertenmodus."""
        an = bool(an)
        if an == self._angepasst:
            return
        self._angepasst = an
        self.label_angepasst.setVisible(an)
        self._kopf_tipp()

    @property
    def angepasst(self) -> bool:
        return self._angepasst


class Abschnitt(_Klappbar, QFrame):
    """Akkordeon-Schritt: Kopf mit Nummer, Titel und Kurzinfo; Klick klappt den Inhalt auf und zu."""

    umgeschaltet = Signal(bool)

    def __init__(self, nummer: int, titel: str, offen: bool = True) -> None:
        super().__init__()
        self.setObjectName("abschnitt")
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)

        self.kopf = QPushButton()
        self.kopf.setProperty("rolle", "kopf")
        self.kopf.setAccessibleName(titel)
        zeile = QHBoxLayout(self.kopf)
        zeile.setContentsMargins(14, 0, 14, 0)
        zeile.setSpacing(12)
        self.label_nummer = QLabel(str(nummer))
        self.label_nummer.setObjectName("nummer")
        self.label_nummer.setFixedSize(24, 24)
        self.label_nummer.setAlignment(Qt.AlignCenter)
        self.label_nummer.setProperty("zustand", "offen")
        self.label_titel = KurzLabel(titel)
        self.label_titel.setObjectName("abschnitttitel")
        self.label_info = KurzLabel("")
        self.label_info.setAlignment(Qt.AlignRight)
        self.label_info.setProperty("rolle", "gedaempft")
        for label in (self.label_nummer, self.label_titel, self.label_info):
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.label_angepasst = self._angepasst_label()
        zeile.addWidget(self.label_nummer)
        zeile.addWidget(self.label_titel, 3)
        zeile.addWidget(self.label_angepasst)
        zeile.addWidget(self.label_info, 2)
        self.kopf.setMinimumHeight(52)
        self.kopf.clicked.connect(lambda: self.setAufgeklappt(not self.aufgeklappt))
        spalte.addWidget(self.kopf)

        self.inhalt = QWidget()
        self.inhalt.setAttribute(Qt.WA_StyledBackground, False)
        self.inhalt_layout = QVBoxLayout(self.inhalt)
        self.inhalt_layout.setContentsMargins(14, 0, 14, 14)
        self.inhalt_layout.setSpacing(12)
        spalte.addWidget(self.inhalt)
        self.aufgeklappt = True
        self.setAufgeklappt(offen)

    # Wie QGroupBox, damit bestehender Code die Titel setzen kann
    def title(self) -> str:
        return self.label_titel.text()

    def setTitle(self, text: str) -> None:  # noqa: N802
        self.label_titel.setText(text)

    def info_setzen(self, text: str) -> None:
        self.label_info.setText(text)

    def fertig_setzen(self, fertig: bool) -> None:
        zustand = "fertig" if fertig else "offen"
        if self.label_nummer.property("zustand") != zustand:
            self.label_nummer.setProperty("zustand", zustand)
            neu_polieren(self.label_nummer)

    def setAufgeklappt(self, offen: bool) -> None:  # noqa: N802
        self._klappen(offen)


def _angehakt(index) -> bool:
    """CheckStateRole kommt je nach PySide6-Version als Qt.CheckState oder als Zahl."""
    wert = index.data(Qt.CheckStateRole)
    return wert == Qt.Checked or wert == Qt.Checked.value


class WerkzeugKarte(QStyledItemDelegate):
    """Zeichnet einen Listeneintrag als Karte: Haken (wird exportiert), Name, Maße, Gridfinity-Größe."""

    HOEHE = 64
    ABSTAND = 8

    def sizeHint(self, option, _index) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), self.HOEHE + self.ABSTAND)

    def _karte(self, rect) -> QRectF:
        return QRectF(rect).adjusted(0.5, 0.5, -0.5, -self.ABSTAND - 0.5)

    def _haken(self, rect) -> QRectF:
        karte = self._karte(rect)
        return QRectF(karte.left() + 14, karte.center().y() - 12, 24, 24)

    def paint(self, p: QPainter, option, index) -> None:
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        karte = self._karte(option.rect)
        gewaehlt = bool(option.state & QStyle.State_Selected)
        fokus = bool(option.state & QStyle.State_HasFocus) and option.widget is not None and option.widget.hasFocus()
        p.setPen(QPen(farbe("akzent") if gewaehlt or fokus else farbe("rahmen_karte"), 2 if fokus else 1))
        p.setBrush(farbe("karte_hover") if option.state & QStyle.State_MouseOver else farbe("karte"))
        p.drawRoundedRect(karte, 12, 12)

        box = self._haken(option.rect)
        if _angehakt(index):
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("akzent"))
            p.drawRoundedRect(box, 6, 6)
            haken = QPainterPath(QPointF(box.left() + 6, box.top() + 12))
            haken.lineTo(box.left() + 10.5, box.top() + 16.5)
            haken.lineTo(box.left() + 18, box.top() + 8)
            stift = QPen(farbe("auf_akzent"), 2.6)
            stift.setCapStyle(Qt.RoundCap)
            stift.setJoinStyle(Qt.RoundJoin)
            p.setPen(stift)
            p.setBrush(Qt.NoBrush)
            p.drawPath(haken)
        else:
            p.setPen(QPen(farbe("haken_rahmen"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(box.adjusted(1, 1, -1, -1), 5, 5)

        # Gridfinity-Abzeichen rechts
        raster = index.data(ROLLE_RASTER) or ""
        schrift_klein = QFont(option.font)
        schrift_klein.setPixelSize(12)
        schrift_klein.setBold(True)
        breite_abz = QFontMetricsF(schrift_klein).horizontalAdvance(raster) + 16
        abzeichen = QRectF(karte.right() - 14 - breite_abz, karte.center().y() - 12, breite_abz, 24)
        if raster:
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("panel"))
            p.drawRoundedRect(abzeichen, 6, 6)
            p.setFont(schrift_klein)
            p.setPen(farbe("link"))
            p.drawText(abzeichen, Qt.AlignCenter, raster)

        links = box.right() + 12
        textbreite = abzeichen.left() - 8 - links
        name = QFont(option.font)
        name.setPixelSize(14)
        name.setBold(True)
        p.setFont(name)
        p.setPen(farbe("text"))
        p.drawText(QRectF(links, karte.top() + 11, textbreite, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   index.data(ROLLE_NAME) or index.data(Qt.DisplayRole) or "")
        masse = QFont(option.font)
        masse.setPixelSize(13)
        p.setFont(masse)
        p.setPen(farbe("text_gedaempft"))
        p.drawText(QRectF(links, karte.top() + 33, textbreite, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   index.data(ROLLE_MASSE) or "")
        p.restore()

    def editorEvent(self, event, model, option, index) -> bool:  # noqa: N802
        """Klick auf den Haken oder Leertaste schaltet den Export um; sonst normale Auswahl."""
        if not index.flags() & Qt.ItemIsUserCheckable:
            return False
        umschalten = False
        if event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick):
            if event.button() == Qt.LeftButton and self._haken(option.rect).adjusted(-6, -6, 6, 6).contains(
                    event.position()):
                return True                     # nur beim Loslassen schalten
        elif event.type() == QEvent.MouseButtonRelease:
            umschalten = event.button() == Qt.LeftButton and \
                self._haken(option.rect).adjusted(-6, -6, 6, 6).contains(event.position())
        elif event.type() == QEvent.KeyPress:
            umschalten = event.key() in (Qt.Key_Space, Qt.Key_Select)
        if not umschalten:
            return False
        neu = Qt.Unchecked if _angehakt(index) else Qt.Checked
        return model.setData(index, neu, Qt.CheckStateRole)


class Werkzeugliste(QListWidget):
    """Liste der erkannten Werkzeuge als Karten; wächst mit dem Inhalt, gescrollt wird das ganze Panel."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("werkzeugliste")
        self.setItemDelegate(WerkzeugKarte(self))
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setAccessibleName(tx("bausteine.werkzeugliste.zugang"))
        self.hoehe_anpassen()

    def hoehe_anpassen(self) -> None:
        self.setFixedHeight(max(1, self.count()) * (WerkzeugKarte.HOEHE + WerkzeugKarte.ABSTAND))


class Bildflaeche(QWidget):
    """Hält die Vorschau und legt die schwebenden Leisten darüber (Hinweis oben links, Zoom unten Mitte)."""

    RAND = 16

    def __init__(self, vorschau: QWidget) -> None:
        super().__init__()
        self.vorschau = vorschau
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(vorschau)
        self.hinweise: list[QWidget] = []
        self.unten: QWidget | None = None

    def hinweis_hinzufuegen(self, widget: QWidget) -> None:
        widget.setParent(self)
        widget.hide()
        self.hinweise.append(widget)

    def unten_setzen(self, widget: QWidget) -> None:
        widget.setParent(self)
        self.unten = widget
        self.anordnen()

    def anordnen(self) -> None:
        """Sichtbare Hinweise untereinander oben links; ausgeblendete nehmen keinen Platz. Ein Hinweis, der breiter
        wäre als die Fläche (langer Werkzeugname, Übersetzung), bricht seine Texte um (Block 123)."""
        y = self.RAND
        frei = self.width() - 2 * self.RAND
        for widget in self.hinweise:
            self._einpassen(widget, frei)
            widget.move(self.RAND, y)
            widget.raise_()
            if not widget.isHidden():
                y += widget.height() + 8
        if self.unten is not None:
            self.unten.adjustSize()
            self.unten.move((self.width() - self.unten.width()) // 2, self.height() - self.unten.height() - 20)
            self.unten.raise_()

    @staticmethod
    def _einpassen(widget: QWidget, frei: int) -> None:
        """Natürliche Größe; ist sie breiter als `frei`, brechen die Texte um und der Hinweis wird `frei` breit (so
        hoch, wie die umbrochenen Texte brauchen). Kurze Hinweise bleiben einzeilig wie bisher."""
        texte = [t for t in widget.findChildren(QLabel) if t.text() and t.pixmap().isNull()]
        for t in texte:
            if t.property("_hinweis_umbruch"):
                t.setWordWrap(False)
                t.setProperty("_hinweis_umbruch", False)
                politik = t.sizePolicy()
                politik.setHorizontalPolicy(QSizePolicy.Preferred)
                t.setSizePolicy(politik)
        layout = widget.layout()
        if layout is not None and widget.property("_hinweis_rand") is not None:
            r = layout.contentsMargins()
            layout.setContentsMargins(r.left(), 0, r.right(), 0)
            widget.setProperty("_hinweis_rand", None)
        widget.adjustSize()
        if frei <= 0 or widget.width() <= frei:
            return
        for t in texte:
            if not t.wordWrap():
                t.setWordWrap(True)
                t.setProperty("_hinweis_umbruch", True)
                politik = t.sizePolicy()                 # der Text nimmt den Platz, nicht die Knöpfe daneben
                politik.setHorizontalPolicy(QSizePolicy.Expanding)
                t.setSizePolicy(politik)
        if layout is not None:
            r = layout.contentsMargins()
            if r.top() == 0 and r.bottom() == 0:                 # mehrzeilig: oben und unten etwas Luft
                layout.setContentsMargins(r.left(), 8, r.right(), 8)
                widget.setProperty("_hinweis_rand", True)
            layout.activate()
        hoehe = widget.heightForWidth(frei) if widget.hasHeightForWidth() else widget.sizeHint().height()
        widget.resize(frei, max(hoehe, widget.minimumSizeHint().height(), widget.minimumHeight()))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.anordnen()


def schwebe_rahmen(name: str) -> tuple[QFrame, QHBoxLayout]:
    rahmen = QFrame()
    rahmen.setObjectName(name)
    zeile = QHBoxLayout(rahmen)
    if name == "hinweis":
        zeile.setContentsMargins(14, 0, 14, 0)
        zeile.setSpacing(12)
        rahmen.setMinimumHeight(40)
    else:
        zeile.setContentsMargins(6, 6, 6, 6)
        zeile.setSpacing(6)
    return rahmen, zeile


class Massschild(QGraphicsItem):
    """Beschriftung im Bild mit fester Bildschirmgröße: Akzentfläche mit dunklem Text (Entwurf)."""

    def __init__(self, text: str, hintergrund=None, vordergrund=None, ueber: bool = True) -> None:
        super().__init__()
        self.text = text
        self.hintergrund = hintergrund if hintergrund is not None else farbe("akzent")
        self.vordergrund = vordergrund if vordergrund is not None else farbe("auf_akzent")
        self.ueber = ueber                       # über dem Ankerpunkt statt darunter
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setZValue(5)
        self.schrift = QFont()
        self.schrift.setPixelSize(13)
        self.schrift.setBold(True)

    def _rect(self, breite: float | None = None) -> QRectF:
        if breite is None:
            # Vorab geschätzt und großzügig, damit boundingRect den gezeichneten Text sicher umfasst
            breite = QFontMetricsF(self.schrift).horizontalAdvance(self.text) * 1.5 + 40
        return QRectF(0, -30 if self.ueber else 4, breite, 26)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._rect().adjusted(-1, -1, 1, 1)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self.schrift)
        # Breite mit den Maßen messen, mit denen der Painter wirklich zeichnet
        rect = self._rect(p.fontMetrics().horizontalAdvance(self.text) + 24)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(self.hintergrund))
        p.drawRoundedRect(rect, 6, 6)
        p.setPen(self.vordergrund)
        p.drawText(rect.adjusted(12, 0, -12, 0), Qt.AlignLeft | Qt.AlignVCenter, self.text)


class Eckpunkt(QGraphicsItem):
    """Kleines Quadrat an einer Ecke des Auswahlrahmens, feste Bildschirmgröße."""

    def __init__(self) -> None:
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setZValue(5)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(-5, -5, 10, 10)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        p.fillRect(self.boundingRect(), farbe("akzent"))


class Ziehpunkt(QGraphicsItem):
    """Runder Marker auf einem Eckpunkt der Kontur im Feinschliff (F59), feste Bildschirmgröße."""

    RADIUS = 5

    def __init__(self) -> None:
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setZValue(6)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = self.RADIUS + 1.5
        return QRectF(-r, -r, 2 * r, 2 * r)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(farbe("text_stark"), 1.5))
        p.setBrush(QBrush(farbe("akzent")))
        r = self.RADIUS
        p.drawEllipse(QRectF(-r, -r, 2 * r, 2 * r))


class Bogengriff(QGraphicsItem):
    """Raute in der Mitte des Segments unter dem Zeiger im Feinschliff (Block 145): Ziehen biegt das Segment zum
    Bogen. Dunkel gefüllt mit Akzentrand, damit sie neben den runden, akzentgefüllten Eckpunkten nicht wie
    ein weiterer Punkt aussieht."""

    GROESSE = 6

    def __init__(self) -> None:
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setZValue(6.5)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = self.GROESSE + 2
        return QRectF(-r, -r, 2 * r, 2 * r)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        g = self.GROESSE
        raute = QPainterPath()
        raute.moveTo(0, -g)
        raute.lineTo(g, 0)
        raute.lineTo(0, g)
        raute.lineTo(-g, 0)
        raute.closeSubpath()
        p.setPen(QPen(farbe("akzent"), 2))
        p.setBrush(QBrush(farbe("auf_akzent")))
        p.drawPath(raute)


class Fangmarke(QGraphicsItem):
    """Ring um einen Eckpunkt, solange ein Bogen dort knickfrei anschließt (Feinschliff, Block 145)."""

    RADIUS = 10

    def __init__(self) -> None:
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setZValue(6.4)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = self.RADIUS + 2
        return QRectF(-r, -r, 2 * r, 2 * r)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(farbe("erfolg"), 2))
        p.setBrush(Qt.NoBrush)
        r = self.RADIUS
        p.drawEllipse(QRectF(-r, -r, 2 * r, 2 * r))


# ---------------------------------------------------------------------------------------------------------------
# Bausteine für den Umbau der Seiten (Block 113). Schnittstelle eingefroren, siehe Modul-Docstring.
# ---------------------------------------------------------------------------------------------------------------

FELD_BESCHRIFTUNG = 96     # Breite der Beschriftung in einer Feldzeile (Entwurf .fr: grid 96px 1fr)

gruppen_zustand: dict[str, bool] = {}
"""Gemerkte Klappzustände der Gruppen mit `schluessel`. Das Hauptfenster füllt das Wörterbuch beim Start aus den
Einstellungen (extra["gruppen"]) und schreibt es beim Schließen zurück. Schlüssel frei wählbar, Vorschlag
"seite.gruppe", z. B. "einsatz.fuss"."""


def _fokus_nur_tab(*widgets: QWidget) -> None:
    """Mausklicks nehmen Knöpfen den Fokus nicht; der Fokusrahmen erscheint nur bei Tastaturbedienung."""
    for w in widgets:
        if isinstance(w, QAbstractButton):
            w.setFocusPolicy(Qt.TabFocus)


def _pfeil(offen: bool):
    return symbol("pfeil_unten" if offen else "pfeil_rechts", farbe_name="text_gedaempft", farbe_an=None,
                  groesse=14, staerke=2.2).pixmap(14, 14)


class Gruppe(_Klappbar, QFrame):
    """Einklappbare Gruppe im Inspektor (Entwurf .grp): Kopf mit Pfeil, Titel (14 px, fett) und Kurzfassung rechts
    (13 px, gedämpft, kürzt mit „…“). Darunter `inhalt_layout` (QVBoxLayout, Abstand 10 px).

    Args:
        titel: Text im Kopf.
        kurzfassung: Zusammenfassung rechts im Kopf, steht auch bei aufgeklappter Gruppe (wie im Entwurf).
        aufgeklappt: Anfangszustand, wenn für `schluessel` nichts gemerkt ist.
        schluessel: Mit Schlüssel merkt sich `gruppen_zustand` jedes Auf- und Zuklappen; beim nächsten Aufbau gilt
            der gemerkte Zustand. Ohne Schlüssel wird nichts gemerkt.

    Signal `umgeschaltet(bool)` kommt nur bei echtem Wechsel, nicht beim Aufbau. setAufgeklappt(offen, merken=False)
    klappt, ohne den gemerkten Zustand zu ändern (z. B. automatisch öffnen, wenn etwas gewählt wird). Eine Gruppe hat
    oben eine Trennlinie; die erste Gruppe eines Inspektors schaltet sie mit setTrennlinie(False) ab.
    """

    umgeschaltet = Signal(bool)

    def __init__(self, titel: str, kurzfassung: str = "", aufgeklappt: bool = False,
                 schluessel: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("gruppe")
        self.setProperty("trennlinie", "true")
        self.schluessel = schluessel
        self._sichtbar_gewuenscht = True      # Wunsch der Seite; der Expertenmodus kann die Gruppe zusätzlich ausblenden
        self._nur_experte = False
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 14, 0, 14)
        spalte.setSpacing(10)

        self.kopf = QPushButton()
        self.kopf.setProperty("rolle", "gruppenkopf")
        self.kopf.setAccessibleName(titel)
        self.kopf.setFocusPolicy(Qt.TabFocus)
        zeile = QHBoxLayout(self.kopf)
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.setSpacing(8)
        self.label_pfeil = QLabel()
        self.label_pfeil.setFixedSize(14, 14)
        self.label_titel = QLabel(titel)
        self.label_titel.setObjectName("gruppentitel")
        self.label_titel.setProperty("rolle", "bereich")      # Bereichsüberschrift in Akzentblau (Peter, 28.11.2026)
        self.label_titel.setProperty("_schmal", True)         # Titel bricht nicht um (schmal_machen)
        self.label_kurz = KurzLabel(kurzfassung)
        self.label_kurz.setObjectName("gruppenkurz")
        self.label_kurz.setAlignment(Qt.AlignRight)
        for label in (self.label_pfeil, self.label_titel, self.label_kurz):
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.label_angepasst = self._angepasst_label()
        zeile.addWidget(self.label_pfeil)
        zeile.addWidget(self.label_titel)
        zeile.addWidget(self.label_angepasst)
        zeile.addWidget(self.label_kurz, 1)
        self.kopf.clicked.connect(lambda: self.setAufgeklappt(not self.aufgeklappt))
        spalte.addWidget(self.kopf)

        self.inhalt = QWidget()
        self.inhalt_layout = QVBoxLayout(self.inhalt)
        self.inhalt_layout.setContentsMargins(0, 0, 0, 0)
        self.inhalt_layout.setSpacing(10)
        spalte.addWidget(self.inhalt)
        if schluessel is not None and isinstance(gruppen_zustand.get(schluessel), bool):
            aufgeklappt = gruppen_zustand[schluessel]
        self._klappen(aufgeklappt, melden=False)
        self.label_pfeil.setPixmap(_pfeil(aufgeklappt))

    def setAufgeklappt(self, offen: bool, merken: bool = True) -> None:  # noqa: N802
        """Auf- oder zuklappen; mit `merken` (und Schlüssel) den Zustand merken. `umgeschaltet` nur bei Wechsel."""
        wechsel = offen != self.aufgeklappt
        self._klappen(offen, melden=wechsel)
        self.label_pfeil.setPixmap(_pfeil(offen))
        if merken and self.schluessel is not None:
            gruppen_zustand[self.schluessel] = offen

    def farben_neu(self) -> None:
        """Farbmodus gewechselt (Block 120): Pfeil in der Farbe des neuen Satzes."""
        self.label_pfeil.setPixmap(_pfeil(self.aufgeklappt))

    def setVisible(self, an: bool) -> None:  # noqa: N802
        """Sichtbarkeit nach Wunsch der Seite; ist die Gruppe mit `nur_experte` angemeldet, bleibt sie im einfachen
        Modus trotzdem aus (Block 144). So behält die Seite ihre eigene Regel (etwa „Fächer nur mit Plan“)."""
        self._sichtbar_gewuenscht = bool(an)
        super().setVisible(bool(an) and (not self._nur_experte or _ZUSTAND["experte"]))

    def _experte_anwenden(self, an: bool) -> None:
        sichtbar = self._sichtbar_gewuenscht and an
        if sichtbar and self.parentWidget() is None:
            return                                      # ohne Eltern würde die Gruppe zum eigenen Fenster
        super().setVisible(sichtbar)

    def kurz_setzen(self, text: str) -> None:
        """Kurzfassung rechts im Kopf setzen (leer blendet sie aus)."""
        self.label_kurz.setText(text)

    def kurzfassung(self) -> str:
        return self.label_kurz.text()

    def titel_setzen(self, text: str) -> None:
        self.label_titel.setText(text)
        self.kopf.setAccessibleName(text)

    # wie QGroupBox, damit bestehender Code beim Umbau title()/setTitle() behalten kann
    def title(self) -> str:
        return self.label_titel.text()

    def setTitle(self, text: str) -> None:  # noqa: N802
        self.titel_setzen(text)

    def setTrennlinie(self, an: bool) -> None:  # noqa: N802
        """Trennlinie oben (Standard an); die erste Gruppe im Inspektor hat keine."""
        self.setProperty("trennlinie", "true" if an else "false")
        neu_polieren(self)


def feldzeile(beschriftung: str | QWidget, *felder: QWidget | QLayout, breite: int = FELD_BESCHRIFTUNG) -> QWidget:
    """Zeile Beschriftung + Felder (Entwurf .fr/.fl): links `breite` px Beschriftung (bricht um), rechts die Felder
    nebeneinander mit 8 px Abstand, die sich den Platz teilen. Eine Checkbox oder ein anderes Widget kann statt
    des Texts links stehen; leerer Text lässt die Spalte frei. Rückgabe: Widget mit `.beschriftung` (QLabel oder
    das übergebene Widget) und `.felder_layout`."""
    zeile = QWidget()
    layout = QHBoxLayout(zeile)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    if isinstance(beschriftung, QWidget):
        links = beschriftung
    else:
        links = QLabel(beschriftung)
        links.setObjectName("feldlabel")
        links.setWordWrap(True)
    links.setFixedWidth(breite)
    layout.addWidget(links)
    felder_layout = QHBoxLayout()
    felder_layout.setSpacing(8)
    for feld in felder:
        if isinstance(feld, QLayout):
            felder_layout.addLayout(feld, 1)
        else:
            felder_layout.addWidget(feld, 1)
            _fokus_nur_tab(feld)
    layout.addLayout(felder_layout, 1)
    zeile.beschriftung = links
    zeile.felder_layout = felder_layout
    return zeile


def sektion_label(text: str) -> QLabel:
    """Abschnittsüberschrift in Großbuchstaben (Entwurf .sec: 12 px, fett, gedämpft)."""
    label = QLabel(text.upper())
    label.setProperty("rolle", "sektion")
    label.setProperty("_schmal", True)
    label.setAccessibleName(text)
    return label


def chip(text: str, neu: bool = False) -> QLabel:
    """Kleines Abzeichen (Entwurf .chip, 24 px hoch); `neu` in Grün wie „neu“ in den Listen."""
    label = QLabel(text)
    label.setProperty("rolle", "chip_neu" if neu else "chip")
    label.setProperty("_schmal", True)                         # feste Höhe 24 px: nicht umbrechen
    return label


def zeilenkarte(*inhalt: QWidget | str) -> QFrame:
    """Karte für eine Zeile im Inspektor („Verwendet in“, Werkzeuge im Einsatz): Grund karte, Ecken 8 px, 8/10 px
    Polster. Texte werden zu umbrechenden Labels."""
    rahmen = QFrame()
    rahmen.setObjectName("zeilenkarte")
    zeile = QHBoxLayout(rahmen)
    zeile.setContentsMargins(10, 8, 10, 8)
    zeile.setSpacing(8)
    for teil in inhalt:
        if isinstance(teil, str):
            label = QLabel(teil)
            label.setWordWrap(True)
            zeile.addWidget(label, 1)
        else:
            zeile.addWidget(teil)
    return rahmen


class Segmente(QFrame):
    """Umschalter aus Segmenten (Entwurf .seg), z. B. Unterreiter „Werkzeuge · 4“ oder Kacheln/Liste. Genau eines
    ist gewählt. Signal `gewaehlt(int)` beim Umschalten; `text_setzen(i, text)` für Zähler im Text."""

    gewaehlt = Signal(int)

    def __init__(self, texte: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("seg")
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(3, 3, 3, 3)
        zeile.setSpacing(2)
        self.gruppe = QButtonGroup(self)
        self.gruppe.setExclusive(True)
        self.knoepfe: list[QPushButton] = []
        for i, text in enumerate(texte):
            k = QPushButton(text)
            k.setCheckable(True)
            k.setProperty("rolle", "seg")
            k.setFocusPolicy(Qt.TabFocus)
            self.gruppe.addButton(k, i)
            zeile.addWidget(k)
            self.knoepfe.append(k)
        if self.knoepfe:
            self.knoepfe[0].setChecked(True)
        self.gruppe.idClicked.connect(self.gewaehlt.emit)

    def index(self) -> int:
        return self.gruppe.checkedId()

    def waehlen(self, index: int) -> None:
        """Segment wählen, ohne `gewaehlt` zu senden."""
        self.knoepfe[index].setChecked(True)

    def text_setzen(self, index: int, text: str) -> None:
        self.knoepfe[index].setText(text)


class FarbbodenAuswahl(QComboBox):
    """Farbiger Boden in drei Stufen (S99, Block 131): aus, mitgedruckt (zweifarbig im Bin), als Einlage. Daten der
    Einträge sind die Stufen aus `einsatzmodell.BODEN_ARTEN`. `gewaehlt` meldet eine Wahl des Nutzers mit der Stufe;
    `art_setzen` setzt sie still. „mitgedruckt“ sperrt `drucker_setzen` bei einfarbigem Drucker, mit dem Grund am
    Eintrag (wie „zweifarbig gefüllt“ in der Ausführung der Schrift); steht es schon da, bleibt es wählbar. Dann wirkt
    es nicht: `warnung` (Rolle „warnung“, vom Aufrufer unter die Zeile gesetzt) nennt den Grund, `wirkungslos()` ist
    True."""

    gewaehlt = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        from .einsatzmodell import BODEN_AUS, BODEN_EINLAGE, BODEN_ZWEIFARBIG
        self.setAccessibleName(tx("einsatz.farbboden.zugang"))
        self.addItem(tx("einsatz.farbboden.aus"), BODEN_AUS)
        self.addItem(tx("einsatz.farbboden.zweifarbig"), BODEN_ZWEIFARBIG)
        self.addItem(tx("einsatz.farbboden.einlage"), BODEN_EINLAGE)
        self._zweifarbig = BODEN_ZWEIFARBIG
        self._kann_zweifarbig = True
        self._grund = ""
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(8)
        self.activated.connect(lambda _i: self.gewaehlt.emit(self.art()))
        self.warnung = QLabel(self)                 # Kind, bis der Aufrufer es ins Layout setzt (nie eigenes Fenster)
        self.warnung.setProperty("rolle", "warnung")
        self.warnung.setWordWrap(True)
        self.warnung.setVisible(False)

    def art(self) -> str:
        return str(self.currentData())

    def art_setzen(self, art: str) -> None:
        self.blockSignals(True)
        try:
            self.setCurrentIndex(max(0, self.findData(art)))
        finally:
            self.blockSignals(False)
        self._eintrag_sperren()

    def drucker_setzen(self, zweifarbig: bool, grund: str = "") -> None:
        self._kann_zweifarbig, self._grund = bool(zweifarbig), grund
        self._eintrag_sperren()

    def wirkungslos(self) -> bool:
        """„mitgedruckt“ steht da, der Drucker druckt aber einfarbig: es gibt keine Farbschicht."""
        return self.art() == self._zweifarbig and not self._kann_zweifarbig

    def mitgedruckt_frei(self) -> bool:
        """Lässt sich „mitgedruckt“ gerade wählen?"""
        return self.model().item(self.findData(self._zweifarbig)).isEnabled()

    def _eintrag_sperren(self) -> None:
        eintrag = self.model().item(self.findData(self._zweifarbig))
        eintrag.setEnabled(self._kann_zweifarbig or self.art() == self._zweifarbig)
        eintrag.setToolTip("" if self._kann_zweifarbig else self._grund)
        self.warnung.setText(self._grund)
        self.warnung.setVisible(self.wirkungslos())


def knopf(text: str, symbol_name: str | None = None, rolle: str | None = None) -> QPushButton:
    """Knopf im Stil des Entwurfs (.btn, 36 px, Grund karte), wahlweise mit Symbol (16 px) und Rolle."""
    k = QPushButton(text)
    if symbol_name is not None:
        farbe_name = "auf_akzent" if rolle == "haupt" else "text"
        k.setIcon(symbol(symbol_name, farbe_name=farbe_name, farbe_an=None, groesse=16))
        k.setIconSize(QSize(16, 16))
    if rolle is not None:
        k.setProperty("rolle", rolle)
    k.setFocusPolicy(Qt.TabFocus)
    return k


def hauptaktion(text: str, symbol_name: str | None = None) -> QPushButton:
    """Die blaue Hauptaktion einer Seite (Entwurf .pri, 44 px, 15 px fett), je Seite genau eine (UI3)."""
    return knopf(text, symbol_name, "haupt")


def gefahr_knopf(text: str, hoch: bool = False) -> QPushButton:
    """Löschen und Ähnliches: rot umrandet (UI3). `hoch` macht ihn 44 px hoch, passend neben der Hauptaktion."""
    k = knopf(text, None, "gefahr")
    if hoch:
        k.setProperty("hoch", "true")
    return k


def ghost_knopf(text: str, symbol_name: str | None = None) -> QPushButton:
    """Randloser Knopf (Entwurf .ghost) für Nebenaktionen in Aktionsleisten."""
    return knopf(text, symbol_name, "ghost")


class Aktionsleiste(QWidget):
    """Leiste der Seite unter dem Kopf (Entwurf: 52 px, Polster 16 px, Rand unten). Links Datei-Aktionen und eine
    Info, rechts Ausgabe-Aktionen; dazwischen dehnt sich ein Abstand.

    links()/rechts() liefern die QHBoxLayouts (8 px Abstand); links_hinzufuegen/rechts_hinzufuegen hängen Widgets
    an und setzen bei Knöpfen den Tab-Fokus. trenner(seite) setzt eine senkrechte Linie, info(text, seite) ein
    gedämpftes Label (13 px), z. B. „Schraubendreher.jpg · 4032 × 3024 px“.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("aktionsleiste")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(HOEHE_AKTIONSLEISTE)
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(16, 0, 16, 0)
        zeile.setSpacing(8)
        self.links_layout = QHBoxLayout()
        self.links_layout.setSpacing(8)
        self.rechts_layout = QHBoxLayout()
        self.rechts_layout.setSpacing(8)
        zeile.addLayout(self.links_layout)
        zeile.addStretch(1)
        zeile.addLayout(self.rechts_layout)

    def links(self) -> QHBoxLayout:
        return self.links_layout

    def rechts(self) -> QHBoxLayout:
        return self.rechts_layout

    def links_hinzufuegen(self, *widgets: QWidget) -> None:
        for w in widgets:
            self.links_layout.addWidget(w)
        _fokus_nur_tab(*widgets)

    def rechts_hinzufuegen(self, *widgets: QWidget) -> None:
        for w in widgets:
            self.rechts_layout.addWidget(w)
        _fokus_nur_tab(*widgets)

    def trenner(self, seite: str = "links") -> QWidget:
        linie = trenner(senkrecht=True)
        (self.links_layout if seite == "links" else self.rechts_layout).addWidget(linie)
        return linie

    def info(self, text: str = "", seite: str = "links") -> QLabel:
        label = QLabel(text)
        label.setProperty("rolle", "gedaempft")
        (self.links_layout if seite == "links" else self.rechts_layout).addWidget(label)
        return label


def schmal_machen(wurzel: QWidget) -> None:
    """Widgets unter `wurzel` so einstellen, dass sie in eine feste Breite passen (UI5): Labels brechen um,
    Auswahlfelder richten sich nicht nach dem längsten Eintrag (Mindestbreite 64 px), Zahlen- und Textfelder dürfen auf
    48 px schrumpfen, Zahlenfelder mit Sondertext nur bis zu ihrem minimumSizeHint (Sondertext bleibt lesbar).
    Jedes Widget wird nur einmal angefasst. Unverändert bleiben KurzLabel (kürzt selbst), Labels mit Bild, mit fester
    Höhe, mit Rolle chip/chip_neu/sektion, der Gruppentitel und alles mit der Eigenschaft `_schmal` = True.
    Knöpfe und Checkboxen brechen in Qt nicht um, ihre Texte müssen kurz bleiben."""
    for w in wurzel.findChildren(QWidget):
        if w.property("_schmal"):
            continue
        w.setProperty("_schmal", True)
        if isinstance(w, QLabel):
            fest = w.minimumHeight() > 0 and w.minimumHeight() == w.maximumHeight()
            if (not isinstance(w, KurzLabel) and w.pixmap().isNull() and not w.wordWrap() and w.text() and not fest
                    and w.property("rolle") not in ("chip", "chip_neu", "sektion")
                    and w.objectName() != "gruppentitel"):
                w.setWordWrap(True)
        elif isinstance(w, QComboBox):
            # mit Stylesheet richtet sich minimumSizeHint trotz Policy nach dem längsten Eintrag: Mindestbreite setzen
            if w.sizeAdjustPolicy() != QComboBox.AdjustToMinimumContentsLengthWithIcon:
                w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(4)
            if w.minimumWidth() == 0:
                w.setMinimumWidth(64)
        elif isinstance(w, QAbstractSpinBox) and w.specialValueText():
            # Drehfeld mit Sondertext („leer“, „wie Tasche“): schrumpft nur bis zu seinem minimumSizeHint, der den
            # Sondertext in der Schrift des Stylesheets einrechnet; so bleibt er lesbar, auch übersetzt (Block 123).
            # Qt gibt Drehfeldern die Policy Minimum (nie unter sizeHint); Preferred erlaubt minimumSizeHint.
            politik = w.sizePolicy()
            if politik.horizontalPolicy() == QSizePolicy.Minimum:
                politik.setHorizontalPolicy(QSizePolicy.Preferred)
                w.setSizePolicy(politik)
        elif isinstance(w, (QAbstractSpinBox, QLineEdit)):
            if w.minimumWidth() == 0:
                w.setMinimumWidth(48)


class Inspektor(QFrame):
    """Rechte Spalte einer Seite (UI1, UI5): feste Breite, oben optional `kopf_layout`, dazwischen ein senkrecht
    scrollender Inhalt `inhalt_layout` (Polster 16 px, Abstand 12 px, oben bündig), unten eine feste Fußzeile
    `fuss_layout` für die Aktionen auf die Auswahl (UI3).

    Der Inhalt wird auf die Breite gezwungen: Es gibt keine waagrechte Leiste, neu hinzukommende Widgets laufen
    durch schmal_machen() (Labels brechen um, Felder schrumpfen). Ob trotzdem etwas zu breit ist, sagt
    inhalt_breite_ok(inspektor).

    kopf_hinzufuegen(w) und fuss_hinzufuegen(w) blenden Kopf bzw. Fuß ein; fuss_zeile() liefert eine neue
    waagrechte Zeile im Fuß (z. B. Duplizieren · Stückliste · Löschen). Wer kopf_layout oder fuss_layout direkt
    benutzt, ruft danach kopf.show() bzw. fuss.show().
    """

    def __init__(self, breite: int = BREITE_INSPEKTOR, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("inspektor")
        self.breite = breite
        self.setFixedWidth(breite)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(1, 0, 0, 0)          # 1 px für den Rand links aus dem Stylesheet
        spalte.setSpacing(0)

        self.kopf = QWidget()
        self.kopf.setObjectName("inspektorkopf")
        self.kopf.setAttribute(Qt.WA_StyledBackground, True)
        self.kopf_layout = QVBoxLayout(self.kopf)
        self.kopf_layout.setContentsMargins(16, 12, 16, 0)
        self.kopf_layout.setSpacing(8)
        self.kopf.hide()
        spalte.addWidget(self.kopf)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.inhalt = QWidget()
        self.inhalt.setObjectName("inspektorinhalt")
        self.inhalt.setAttribute(Qt.WA_StyledBackground, True)
        aussen = QVBoxLayout(self.inhalt)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.setSpacing(0)
        self.koerper = QWidget()
        self.inhalt_layout = QVBoxLayout(self.koerper)
        self.inhalt_layout.setContentsMargins(16, 16, 16, 16)
        self.inhalt_layout.setSpacing(12)
        aussen.addWidget(self.koerper)
        aussen.addStretch(1)
        self.scroll.setWidget(self.inhalt)
        spalte.addWidget(self.scroll, 1)

        self.fuss = QWidget()
        self.fuss.setObjectName("inspektorfuss")
        self.fuss.setAttribute(Qt.WA_StyledBackground, True)
        self.fuss_layout = QVBoxLayout(self.fuss)
        self.fuss_layout.setContentsMargins(16, 14, 16, 16)
        self.fuss_layout.setSpacing(8)
        self.fuss.hide()
        spalte.addWidget(self.fuss)

        # Kind-Timer: stirbt der Inspektor vorher, stirbt der Timer mit (kein Aufruf auf ein gelöschtes Objekt)
        self._einpass_timer = QTimer(self)
        self._einpass_timer.setSingleShot(True)
        self._einpass_timer.setInterval(0)
        self._einpass_timer.timeout.connect(self._einpassen)
        self.koerper.installEventFilter(self)

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if objekt is self.koerper and ereignis.type() in (QEvent.ChildAdded, QEvent.LayoutRequest) \
                and not self._einpass_timer.isActive():
            self._einpass_timer.start()
        return super().eventFilter(objekt, ereignis)

    def _einpassen(self) -> None:
        if not shiboken6.isValid(self) or not shiboken6.isValid(self.koerper):
            return
        schmal_machen(self.koerper)
        schmal_machen(self.fuss)

    def showEvent(self, ereignis) -> None:  # noqa: N802
        self._einpassen()
        super().showEvent(ereignis)

    def hinzufuegen(self, widget: QWidget) -> QWidget:
        """Widget unten an den Scrollinhalt hängen (gleich inhalt_layout.addWidget)."""
        self.inhalt_layout.addWidget(widget)
        _fokus_nur_tab(widget)
        return widget

    def kopf_hinzufuegen(self, widget: QWidget) -> QWidget:
        self.kopf_layout.addWidget(widget)
        self.kopf.show()
        return widget

    def fuss_hinzufuegen(self, widget: QWidget) -> QWidget:
        self.fuss_layout.addWidget(widget)
        _fokus_nur_tab(widget)
        self.fuss.show()
        return widget

    def fuss_zeile(self) -> QHBoxLayout:
        zeile = QHBoxLayout()
        zeile.setSpacing(8)
        self.fuss_layout.addLayout(zeile)
        self.fuss.show()
        return zeile

    def nutzbare_breite(self) -> int:
        """Breite für den Inhalt bei sichtbarer Scrollleiste: Breite − Rand − Scrollleiste."""
        return self.breite - 1 - self.scroll.verticalScrollBar().sizeHint().width()


def inhalt_breite_ok(inspektor: Inspektor, alle_gruppen_auf: bool = True) -> bool:
    """Passt der Inhalt des Inspektors in seine Breite (UI5)? Vergleicht minimumSizeHint des Inhalts mit der
    nutzbaren Breite bei sichtbarer Scrollleiste und den des Fußes mit der Breite ohne Rand. Mit `alle_gruppen_auf` werden zugeklappte Gruppen dafür kurz
    geöffnet (ohne Signal, ohne Merken), sonst zählen nur sichtbare Teile. Ausgeblendete Widgets zählen nie."""
    zu = [g for g in inspektor.koerper.findChildren(Gruppe) if not g.aufgeklappt] if alle_gruppen_auf else []
    for g in zu:
        g._klappen(True, melden=False)
    try:
        inspektor._einpassen()
        for w in (inspektor.koerper, inspektor.fuss):
            if w.layout() is not None:
                w.layout().activate()
        ok = inspektor.koerper.minimumSizeHint().width() <= inspektor.nutzbare_breite()
        if not inspektor.fuss.isHidden():
            ok = ok and inspektor.fuss.minimumSizeHint().width() <= inspektor.breite - 1
        return ok
    finally:
        for g in zu:
            g._klappen(False, melden=False)


class SchwebendeLeiste(QFrame):
    """Werkzeugleiste, die über einer Fläche schwebt (Entwurf: senkrechte Zeichenleiste im Einsatz, Planleiste der
    Schublade, Zoomleiste der Erfassung). Folgt Größenänderungen der Fläche selbst; Klicks auf ihren Rand gehen
    nicht an die Fläche darunter.

    Args:
        parent_flaeche: Widget, über dem die Leiste liegt (wird ihr Elternteil).
        ausrichtung: "waagrecht" oder "senkrecht".
        position: "oben_links", "oben_mitte", "oben_rechts", "unten_links", "unten_mitte", "unten_rechts",
            "links_mitte", "rechts_mitte". Vorgabe: senkrecht oben links, waagrecht oben Mitte.
        abstand: (x, y) Abstand in px zu den Rändern, an denen die Leiste hängt (Entwurf Einsatz: (12, 52),
            Schublade: (0, 14)).

    knopf(text, symbol_name) legt einen QToolButton an: mit Symbol 64 × 52 (Symbol über Text, Entwurf .rt mit 56 px;
    breiter, weil „Griffmulde“ in Inter 12 px sonst gekürzt würde), ohne
    Symbol ein Textknopf 34 px hoch (Schublade). Mit exklusiv=True (Vorgabe) gehört er zu `gruppe`, einer
    exklusiven QButtonGroup. In einer exklusiven Gruppe wirkt setChecked(False) nicht: abwaehlen() nimmt die Wahl
    weg. aktion_hinzufuegen(aktion, symbol_name) nimmt eine QAction; der Knopf folgt deren Sichtbarkeit.
    trenner() setzt eine Linie (Entwurf .rsep).

    Ist parent_flaeche der Viewport einer Scrollfläche (QGraphicsView usw.), hängt die Leiste an der Ansicht selbst,
    sonst würde sie beim Scrollen mitwandern. Passt die Leiste nicht in die Fläche, wird sie kompakt: nur Symbole,
    niedrigere Knöpfe (34 px), der Text steht im Tooltip. Reicht auch das nicht, gibt sie den Abstand auf.
    """

    POSITIONEN = ("oben_links", "oben_mitte", "oben_rechts", "unten_links", "unten_mitte", "unten_rechts",
                  "links_mitte", "rechts_mitte")

    def __init__(self, parent_flaeche: QWidget, ausrichtung: str = "waagrecht", position: str | None = None,
                 abstand: tuple[int, int] = (12, 12)) -> None:
        ansicht = parent_flaeche.parentWidget()
        if isinstance(ansicht, QAbstractScrollArea) and ansicht.viewport() is parent_flaeche:
            parent_flaeche = ansicht                   # am Viewport würde die Leiste mitscrollen
        super().__init__(parent_flaeche)
        if ausrichtung not in ("waagrecht", "senkrecht"):
            raise ValueError(f"ausrichtung {ausrichtung!r}")
        position = position or ("oben_links" if ausrichtung == "senkrecht" else "oben_mitte")
        if position not in self.POSITIONEN:
            raise ValueError(f"position {position!r}")
        self.setObjectName("schwebeleiste")
        self.setProperty("ausrichtung", ausrichtung)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_NoMousePropagation, True)
        self.ausrichtung, self.position, self.abstand = ausrichtung, position, abstand
        self.flaeche = parent_flaeche
        layout = QVBoxLayout(self) if ausrichtung == "senkrecht" else QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(0 if ausrichtung == "senkrecht" else 2)
        self.leisten_layout = layout
        self.gruppe = QButtonGroup(self)
        self.gruppe.setExclusive(True)
        self.knoepfe: list[QToolButton] = []
        self.kompakt = False
        parent_flaeche.installEventFilter(self)

    def _knopf_einrichten(self, k: QToolButton, text: str, symbol_name: str | None, exklusiv: bool) -> QToolButton:
        if symbol_name is not None:
            k.setProperty("rolle", "leiste")
            k.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            k.setIcon(symbol(symbol_name, farbe_name="text_hell", farbe_an="auf_akzent", groesse=20))
            k.setIconSize(QSize(20, 20))
            k.setFixedSize(64, 52)
        else:
            k.setProperty("rolle", "leiste_text")
            k.setToolButtonStyle(Qt.ToolButtonTextOnly)
        k.setAutoRaise(True)
        k.setFocusPolicy(Qt.TabFocus)
        k.setAccessibleName(text)
        k.setProperty("_text", text)
        if self.kompakt:
            self._knopf_kompakt(k, True)
        if exklusiv and k.isCheckable():
            self.gruppe.addButton(k)
        if self.ausrichtung == "senkrecht":
            self.leisten_layout.addWidget(k, 0, Qt.AlignHCenter)
        else:
            self.leisten_layout.addWidget(k)
        self.knoepfe.append(k)
        self.anordnen()
        return k

    def knopf(self, text: str, symbol_name: str | None = None, checkable: bool = True, exklusiv: bool = True,
              tooltip: str = "") -> QToolButton:
        """Neuen Knopf anhängen (siehe Klassen-Docstring) und zurückgeben."""
        k = QToolButton()
        k.setText(text)
        k.setCheckable(checkable)
        if tooltip:
            k.setToolTip(tooltip)
        return self._knopf_einrichten(k, text, symbol_name, exklusiv)

    def aktion_hinzufuegen(self, aktion: QAction, symbol_name: str | None = None,
                           exklusiv: bool = False) -> QToolButton:
        """Knopf für eine QAction (Text, Tooltip, Kürzel, Haken kommen aus der Aktion). Exklusivität regelt dann
        meist eine QActionGroup, deshalb ist exklusiv hier aus. Mit symbol_name bekommt die Aktion das Symbol."""
        k = QToolButton()
        if symbol_name is not None:
            aktion.setIcon(symbol(symbol_name, farbe_name="text_hell", farbe_an="auf_akzent", groesse=20))
        k.setDefaultAction(aktion)
        k = self._knopf_einrichten(k, aktion.text(), symbol_name, exklusiv)

        def folgen() -> None:
            if shiboken6.isValid(k):
                k.setVisible(aktion.isVisible())
                self.anordnen()
        aktion.changed.connect(folgen)
        k.setVisible(aktion.isVisible())
        return k

    def abwaehlen(self) -> None:
        """Gewählten Knopf der exklusiven Gruppe abwählen (setChecked(False) wirkt dort nicht)."""
        self.gruppe.setExclusive(False)
        for k in self.gruppe.buttons():
            k.setChecked(False)
        self.gruppe.setExclusive(True)

    def _knopf_kompakt(self, k: QToolButton, an: bool) -> None:
        if k.property("rolle") != "leiste":
            return
        text = k.property("_text") or k.text()
        if an:
            k.setToolButtonStyle(Qt.ToolButtonIconOnly)
            k.setProperty("kompakt", "true")
            k.setFixedSize(34, 34)
            if not k.toolTip() or k.toolTip() == text:
                k.setToolTip(text)
        else:
            k.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            k.setProperty("kompakt", "false")
            k.setFixedSize(64, 52)
        neu_polieren(k)

    def _kompakt_setzen(self, an: bool) -> None:
        if an == self.kompakt:
            return
        self.kompakt = an
        for k in self.knoepfe:
            self._knopf_kompakt(k, an)
        for linie in self.findChildren(QWidget, "leistentrenner"):
            if self.ausrichtung == "senkrecht":
                linie.setFixedSize(32 if an else 52, 1)

    def trenner(self) -> QWidget:
        linie = QWidget()
        linie.setObjectName("leistentrenner")
        linie.setAttribute(Qt.WA_StyledBackground, True)
        if self.ausrichtung == "senkrecht":
            linie.setFixedSize(52, 1)
            self.leisten_layout.addSpacing(4)
            self.leisten_layout.addWidget(linie, 0, Qt.AlignHCenter)
            self.leisten_layout.addSpacing(4)
        else:
            linie.setFixedSize(1, 24)
            self.leisten_layout.addSpacing(4)
            self.leisten_layout.addWidget(linie, 0, Qt.AlignVCenter)
            self.leisten_layout.addSpacing(4)
        self.anordnen()
        return linie

    def _laenge(self) -> int:
        self.adjustSize()
        return self.height() if self.ausrichtung == "senkrecht" else self.width()

    def anordnen(self) -> None:
        """Größe an den Inhalt anpassen und an die gewählte Stelle der Fläche setzen. Zu lang für die Fläche: erst
        kompakt (nur Symbole), dann ohne Abstand an der Längsseite."""
        fb, fh = self.flaeche.width(), self.flaeche.height()
        ax, ay = self.abstand
        platz = fh - 2 * min(ay, 12) if self.ausrichtung == "senkrecht" else fb - 2 * min(ax, 12)
        if self.kompakt:
            self._kompakt_setzen(False)
        if self._laenge() > platz - (ay if self.ausrichtung == "senkrecht" else 0):
            self._kompakt_setzen(True)
        self.adjustSize()
        w, h = self.width(), self.height()
        if self.ausrichtung == "senkrecht" and ay + h > fh:
            ay = max(0, fh - h)                         # Abstand aufgeben, damit alle Knöpfe in der Fläche liegen
        if self.ausrichtung == "waagrecht" and ax + w > fb:
            ax = 0
        erster, zweiter = self.position.split("_")
        if zweiter == "mitte" and erster in ("links", "rechts"):
            x = ax if erster == "links" else fb - w - ax
            y = (fh - h) // 2 + ay
        else:
            y = ay if erster == "oben" else fh - h - ay
            x = {"links": ax, "mitte": (fb - w) // 2 + ax, "rechts": fb - w - ax}[zweiter]
        self.move(x, y)
        self.raise_()

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if objekt is self.flaeche and ereignis.type() in (QEvent.Resize, QEvent.Show):
            self.anordnen()
        return super().eventFilter(objekt, ereignis)

    def showEvent(self, ereignis) -> None:  # noqa: N802
        super().showEvent(ereignis)
        self.anordnen()


def infoleiste() -> tuple[QWidget, QHBoxLayout]:
    """Schmale Leiste unter einer Ansicht (Entwurf Einsatz: „Bin 3 × 5 × 5 · 124,5 × 207,5 mm …“, 36 px, Grund
    panel, Rand oben). Rückgabe: Widget und Zeile (16 px Polster, 16 px Abstand) für Labels."""
    leiste = QWidget()
    leiste.setObjectName("infoleiste")
    leiste.setAttribute(Qt.WA_StyledBackground, True)
    leiste.setFixedHeight(36)
    zeile = QHBoxLayout(leiste)
    zeile.setContentsMargins(16, 0, 16, 0)
    zeile.setSpacing(16)
    return leiste, zeile


def schatten_setzen(widget: QWidget, unschaerfe: int = 40, versatz: int = 16) -> QGraphicsDropShadowEffect:
    """Schatten wie im Entwurf der Hilfe-Karten (box-shadow 0 16px 40px #000a), Farbe aus dem Token schatten."""
    effekt = QGraphicsDropShadowEffect(widget)
    effekt.setBlurRadius(unschaerfe)
    effekt.setOffset(0, versatz)
    effekt.setColor(farbe("schatten"))
    widget.setGraphicsEffect(effekt)
    return effekt


# Expertenmodus (Block 144) ----------------------------------------------------------------------------------------
# Ein globaler Schalter: Im einfachen Modus sind die angemeldeten Elemente ausgeblendet, ihre Werte wirken weiter.
# Die Anmeldung hält das Element bis zu seinem `destroyed`; `abweichend` (ohne Argumente → bool) sagt, ob ein
# versteckter Wert vom Standard abweicht. Das Hauptfenster stellt den Modus beim Start aus den Optionen ein, bevor die
# Seiten entstehen; Elemente, die später entstehen (Dialoge), bekommen den Zustand bei der Anmeldung.

_ZUSTAND: dict = {"experte": False, "einschalten": None}
_EXPERTEN: dict[int, tuple[object, "Callable[[], bool] | None"]] = {}
_ZAEHLER = itertools.count()


class _ExpertenMelder(QObject):
    """Meldet den Wechsel des Modus an Seiten mit eigener Sichtbarkeitslogik (z. B. Knöpfe, die nur mit Auswahl
    erscheinen). `umgeschaltet` kommt, nachdem die angemeldeten Elemente umgeschaltet sind."""
    umgeschaltet = Signal(bool)


_MELDER: list[_ExpertenMelder] = []


def experten_melder() -> _ExpertenMelder:
    if not _MELDER or not shiboken6.isValid(_MELDER[0]):
        _MELDER[:] = [_ExpertenMelder()]
    return _MELDER[0]


def expertenmodus_aktiv() -> bool:
    """Ist der Expertenmodus an? Standard ist der einfache Modus."""
    return _ZUSTAND["experte"]


def experten_einschalter_setzen(funktion: "Callable[[], None] | None") -> None:
    """Wie Links „… im Expertenmodus“ den Modus einschalten: das Hauptfenster meldet hier seinen Weg an (schaltet um,
    stellt den Schnellschalter und speichert). Ohne Anmeldung schaltet `experten_einschalten` nur um."""
    _ZUSTAND["einschalten"] = funktion


def experten_einschalten() -> None:
    """Expertenmodus einschalten, über den angemeldeten Weg des Hauptfensters (`experten_einschalter_setzen`)."""
    funktion = _ZUSTAND.get("einschalten")
    if funktion is not None:
        funktion()
    else:
        expertenmodus_anwenden(True)


class ExpertenLink(QLabel):
    """Kleine Zeile mit Link, die den Expertenmodus einschaltet (Block 144), z. B. „● angepasst – im Expertenmodus
    bearbeiten“. Die Linkfarbe folgt dem Farbmodus (`farben_neu`); die Sichtbarkeit regelt die Seite."""

    def __init__(self, text: str = "", tipp: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("expertenlink")
        self.setProperty("rolle", "hell")
        self.setWordWrap(True)
        self.setTextFormat(Qt.RichText)
        self.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
        if tipp:
            self.setToolTip(tipp)
        self._klartext = ""
        self.linkActivated.connect(lambda _ziel: experten_einschalten())
        self.text_setzen(text)

    def text_setzen(self, text: str) -> None:
        self._klartext = text
        self.setText(f'<a href="experte" style="color: {stil.css("link")}; text-decoration: none;">'
                     f'{html.escape(text)}</a>' if text else "")
        self.setAccessibleName(text)

    def klartext(self) -> str:
        return self._klartext

    def farben_neu(self) -> None:
        """Farbmodus gewechselt: Link in der neuen Farbe."""
        self.text_setzen(self._klartext)


class Kippschalter(QAbstractButton):
    """Kleiner Umschalter mit Text (Entwurf Block 144, „Experte“ in der Kopfleiste): Bahn 34 × 20 px mit Knopf,
    daneben der Text. Aus grau, an Akzentblau mit dunklem Knopf und hellblauem, fettem Text. Die Farben liest er beim
    Zeichnen aus dem Farbmodus. Leertaste schaltet, der Fokus zeigt einen Rahmen."""

    BAHN = QSize(34, 20)

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setAccessibleName(text)

    def _schrift(self, fett: bool) -> QFont:
        schrift = QFont(self.font())
        schrift.setPixelSize(13)
        schrift.setBold(fett)
        return schrift

    def sizeHint(self) -> QSize:  # noqa: N802
        breite = QFontMetricsF(self._schrift(True)).horizontalAdvance(self.text())
        return QSize(int(4 + self.BAHN.width() + 8 + breite + 6 + 0.999), 36)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()

    def paintEvent(self, _ereignis) -> None:  # noqa: N802
        an = self.isChecked()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        bahn = QRectF(4, (h - self.BAHN.height()) / 2, self.BAHN.width(), self.BAHN.height())
        if self.hasFocus():
            p.setPen(QPen(farbe("akzent"), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(farbe("akzent" if an else "rahmen_feld"))
        p.drawRoundedRect(bahn, bahn.height() / 2, bahn.height() / 2)
        knopf = 14
        x = bahn.right() - 3 - knopf if an else bahn.left() + 3
        p.setBrush(farbe("auf_akzent" if an else "text_hell"))
        p.drawEllipse(QRectF(x, bahn.top() + 3, knopf, knopf))
        p.setPen(farbe("nav_an_text" if an else "text_hell"))
        p.setFont(self._schrift(an))
        text = QRectF(bahn.right() + 8, 0, self.width() - bahn.right() - 8, h)
        p.drawText(text, int(Qt.AlignVCenter | Qt.AlignLeft), self.text())
        p.end()

    def farben_neu(self) -> None:
        self.update()


def _schwebeleiste_ordnen(widget: QWidget) -> None:
    w = widget.parentWidget()
    while w is not None:
        if isinstance(w, SchwebendeLeiste):
            w.anordnen()
            return
        w = w.parentWidget()


def _element_anwenden(element, an: bool) -> None:
    if not shiboken6.isValid(element):
        return
    if isinstance(element, Gruppe):
        element._experte_anwenden(an)
    elif isinstance(element, QWidget):
        if not an:
            element.setVisible(False)
        elif element.parentWidget() is not None:       # ohne Eltern würde es zum eigenen Fenster
            element.setVisible(True)
        else:
            return
        _schwebeleiste_ordnen(element)
    elif isinstance(element, QAction):
        element.setVisible(an)          # unsichtbare Aktionen fehlen im Menü, ihr Kürzel greift nicht


def nur_experte(element, *, abweichend: "Callable[[], bool] | None" = None):
    """Element (QWidget, Zeile/Behälter oder QAction) nur im Expertenmodus zeigen. Lieber den Behälter einer Zeile
    anmelden als das einzelne Feld (`huelle`). `abweichend`: Funktion ohne Argumente, True, wenn der versteckte Wert
    vom Standard abweicht; dann zeigt im einfachen Modus die Gruppe darüber „● angepasst“. Liefert das Element.

    Im Expertenmodus zeigt das Umschalten das Element wieder; hat es eine eigene Regel für seine Sichtbarkeit, muss
    die Seite sie nach `experten_melder().umgeschaltet` erneut anwenden (Gruppen merken sich den Wunsch selbst)."""
    schluessel = next(_ZAEHLER)
    _EXPERTEN[schluessel] = (element, abweichend)
    try:
        element.destroyed.connect(lambda *_a, k=schluessel: _EXPERTEN.pop(k, None))
    except (AttributeError, RuntimeError):
        pass
    if isinstance(element, Gruppe):
        element._nur_experte = True
    if isinstance(element, QObject):
        element.setProperty("_nur_experte", True)
    if not _ZUSTAND["experte"]:
        _element_anwenden(element, False)
    return element


def _kopf_ueber(element) -> "QWidget | None":
    """Nächste Gruppe oder nächster Abschnitt über dem Element (nicht das Element selbst)."""
    w = element.parentWidget() if isinstance(element, QWidget) else None
    while w is not None:
        if isinstance(w, (Gruppe, Abschnitt)):
            return w
        w = w.parentWidget()
    return None


def experten_abweichend(element) -> bool:
    """Weicht ein mit `nur_experte` angemeldetes Element (oder eines darin) vom Standard ab? Unabhängig vom Modus."""
    for e, abweichend in list(_EXPERTEN.values()):
        if abweichend is None or not shiboken6.isValid(e):
            continue
        if e is element or (isinstance(e, QWidget) and isinstance(element, QWidget) and element.isAncestorOf(e)):
            try:
                if abweichend():
                    return True
            except Exception:                           # Seite schon im Abbau oder ohne Daten
                continue
    return False


def experten_hinweise_aktualisieren() -> None:
    """„● angepasst“ in den Köpfen nachziehen: im einfachen Modus an jeder Gruppe (bzw. jedem Abschnitt), in der ein
    verstecktes Element vom Standard abweicht. Seiten rufen das nach Wertänderungen."""
    koepfe: dict[int, list] = {}
    for schluessel, (e, abweichend) in list(_EXPERTEN.items()):
        if not shiboken6.isValid(e):
            _EXPERTEN.pop(schluessel, None)
            continue
        if abweichend is None or not isinstance(e, QWidget):
            continue
        kopf = _kopf_ueber(e)
        if kopf is None:
            continue
        eintrag = koepfe.setdefault(id(kopf), [kopf, False])
        if not _ZUSTAND["experte"] and not eintrag[1]:
            try:
                eintrag[1] = bool(abweichend())
            except Exception:
                pass
    for kopf, an in koepfe.values():
        if shiboken6.isValid(kopf):
            kopf.angepasst_setzen(an)


def experten_abmelden(fenster: QWidget) -> None:
    """Alle angemeldeten Elemente in diesem Fenster (Dialog) abmelden, damit geschlossene, noch nicht gelöschte
    Dialoge die Anmeldung nicht wachsen lassen. Aktionen zählen über ihr Eltern-Widget."""
    for schluessel, (e, _abw) in list(_EXPERTEN.items()):
        if not shiboken6.isValid(e):
            _EXPERTEN.pop(schluessel, None)
            continue
        w = e if isinstance(e, QWidget) else e.parent() if isinstance(e, QObject) else None
        if isinstance(w, QWidget) and (w is fenster or fenster.isAncestorOf(w)):
            _EXPERTEN.pop(schluessel, None)


class _DialogWache(QObject):
    """Meldet die Elemente eines Dialogs ab, sobald er geschlossen oder ausgeblendet wird (`experten_dialog`)."""

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if ereignis.type() in (QEvent.Close, QEvent.Hide) and isinstance(objekt, QWidget) and objekt.isWindow():
            experten_abmelden(objekt)
        return False


def experten_dialog(dialog: QWidget) -> None:
    """Dialog mit angemeldeten Elementen: beim Schließen (auch ohne je gezeigt zu sein) oder Ausblenden nach
    „OK“/„Abbrechen“ meldet er seine Elemente ab. Dialoge entstehen bei jedem Öffnen neu."""
    wache = _DialogWache(dialog)
    dialog.installEventFilter(wache)
    dialog._experten_wache = wache


def expertenmodus_anwenden(an: bool) -> None:
    """Modus setzen und alle angemeldeten Elemente umschalten, danach `experten_melder().umgeschaltet` und die
    Hinweise „● angepasst“. Speichert nichts (das macht das Hauptfenster)."""
    an = bool(an)
    _ZUSTAND["experte"] = an
    for schluessel, (e, _abw) in list(_EXPERTEN.items()):
        if not shiboken6.isValid(e):
            _EXPERTEN.pop(schluessel, None)
            continue
        _element_anwenden(e, an)
    experten_melder().umgeschaltet.emit(an)
    experten_hinweise_aktualisieren()


def huelle(*inhalt, abstand: int = 8, ausrichtung=None) -> QWidget:
    """Behälter ohne Rand für eine Zelle oder Zeile, damit `nur_experte` den Behälter statt des Felds ausblendet
    (das Inventar meldet `hide()` am Feld selbst). Labels und Checkboxen behalten ihre Breite, andere Felder teilen
    sich den Platz; mit `ausrichtung` (z. B. Qt.AlignLeft) behält jedes Feld seine Breite."""
    w = QWidget()
    zeile = QHBoxLayout(w)
    zeile.setContentsMargins(0, 0, 0, 0)
    zeile.setSpacing(abstand)
    for teil in inhalt:
        if isinstance(teil, QLayout):
            zeile.addLayout(teil, 1)
        elif ausrichtung is not None:
            zeile.addWidget(teil, 0)
        else:
            schmal = isinstance(teil, QLabel) or (isinstance(teil, QAbstractButton) and teil.isCheckable()
                                                  and not isinstance(teil, QPushButton))
            zeile.addWidget(teil, 0 if schmal else 1)
    if ausrichtung is not None:
        zeile.addStretch(1)
    return w
