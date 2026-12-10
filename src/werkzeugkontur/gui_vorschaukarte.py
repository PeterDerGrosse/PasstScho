# SPDX-License-Identifier: GPL-3.0-or-later
"""Vorschaubilder und Vorschau-Karte in Listen (Block 130, Lastenheft S97).

Kleine Bilder: `BildDelegate` zeichnet vor dem Text eines Eintrags ein kleines Bild. Es wird erst beim Zeichnen
geholt (nur sichtbare Zeilen), `sizeHint` lädt nichts. Die Bilder kommen aus `WerkzeugBilder` (freigestelltes Foto,
sonst Kontur) und `EinsatzBilder` (Draufsicht: das PNG neben der JSON, sonst gerechnet; im hellen Modus immer
gerechnet wie im Reiter Einsätze, S74). Beide merken sich die Bilder nach Pfad, Änderungszeit und Farbmodus.

Vorschau-Karte: `VorschauKarte` hängt sich an eine Liste oder einen Baum (QAbstractItemView). Bleibt die Maus 1 s
auf einem Eintrag, für den der Rückruf `daten(index)` eine `Vorschau` liefert, erscheint neben der Liste eine Karte
im Stil der Hilfe-Karten (UI9): großes Bild, darunter Name und Eckdaten. Sie schließt beim Verlassen, beim Klicken,
Ziehen, Tippen oder Mausrad; danach kommt auf diesem Eintrag keine Karte mehr, bis die Maus ihn verlässt. Über einem
Eintrag mit Karte schluckt der Filter das Tooltip-Ereignis. Keine Karte, solange ein modaler Dialog oder eine
Popup-Liste offen ist, eine Maustaste gedrückt ist oder die Liste zieht. Uhr (`uhr`) und Mausposition (`maus`) lassen
sich zum Testen ersetzen wie bei `HilfeKarte`.
"""

from __future__ import annotations

import html
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import shiboken6
from PySide6.QtCore import QEvent, QModelIndex, QObject, QPersistentModelIndex, QPoint, QPointF, QRect, QRectF, \
    QSize, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QIcon, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QLabel,
    QListView,
    QStyleOptionViewItem,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from . import ablage as ab
from . import einsatzmodell as em
from . import stil
from .geometrie import kontur_abtasten
from .gui_filter import ROLLE_GRUND, GrundZeile
from .sprache import tx
from .stil import FARBEN, SCHRIFT, farbe

RUHE_MS = 1000                   # wie die Hilfe-Karten (UI9, Block 126)
TAKT_MS = 50                     # Prüftakt der Maus, solange sie über der Liste ist
WACKELN_PX = 4
KARTE_BREITE = 300
BILD_HOEHE = 180                 # Bildfläche der Karte (volle Breite)
ABSTAND_PX = 14
BREIT_PX = 400                   # ab dieser Breite steht die Karte neben dem Mauszeiger statt an der Listenkante
BILDER_GRENZE = 2000            # so viele kleine Bilder höchstens je Speicher, danach fängt er neu an
LISTENBILD = QSize(48, 32)       # kleines Bild in der Zeile (Zeile damit etwa 36 px hoch)
ROLLE_BILD = Qt.UserRole + 90    # Schlüssel des kleinen Bilds; Einträge ohne diese Rolle bekommen keins


# Daten der Karte

@dataclass
class Vorschau:
    """Inhalt einer Karte: Titel, Eckdaten als (Text, Farbtoken oder None) und das Bild, das erst beim Zeigen in der
    Größe der Bildfläche gerechnet wird (`bild(groesse)`, Größe in Gerätepixeln)."""
    titel: str
    zeilen: list[tuple[str, str | None]] = field(default_factory=list)
    bild: Callable[[QSize], QPixmap | QImage | None] | None = None

    @property
    def text(self) -> str:
        """Titel und Eckdaten als Text, eine Angabe je Zeile (für Tests und Prüfungen)."""
        return "\n".join([self.titel, *(z for z, _f in self.zeilen)])


def werkzeug_vorschau(e, bilder: "WerkzeugBilder", designer: bool = True) -> Vorschau:
    """Karte eines Werkzeugs: Foto mit Kontur, Maße und Höhe, Kategorie, Hersteller und Artikelnummer, Tags. Im
    Designer (`designer`) sagen Höhe und „nicht mehr verwenden“, was beim Ablegen passiert; im Reiter Werkzeuge
    stehen kurze Angaben."""
    from .bibliothek import TAG_NEU, kategorie_anzeige
    from .gui_bibliothek import masse_text
    from .sprache import zahl
    zeilen: list[tuple[str, str | None]] = []
    if e.hoehe_mm is not None:
        zeilen.append((tx("einsatz.vorrat.tooltip", masse=masse_text(e),
                          hoehe=tx("einsatz.vorrat.hoehe_mm", hoehe=zahl(e.hoehe_mm))), None))
    else:
        fehlt = tx("einsatz.vorrat.hoehe_fehlt") if designer else tx("vorschaukarte.werkzeug.hoehe_fehlt")
        zeilen.append((tx("einsatz.vorrat.tooltip", masse=masse_text(e), hoehe=fehlt),
                       "warnung"))
    zeilen.append((tx("vorschaukarte.werkzeug.kategorie", kategorie=kategorie_anzeige(e.kategorie)), "kategorie"))
    k = e.katalog
    hersteller, nummer = (k.hersteller.strip(), k.artikelnummer.strip()) if k is not None else ("", "")
    if hersteller and nummer:
        zeilen.append((tx("vorschaukarte.werkzeug.hersteller_nummer", hersteller=hersteller, nummer=nummer),
                       "kategorie"))
    elif hersteller:
        zeilen.append((tx("vorschaukarte.werkzeug.hersteller", hersteller=hersteller), "kategorie"))
    elif nummer:
        zeilen.append((tx("vorschaukarte.werkzeug.artikelnummer", nummer=nummer), "kategorie"))
    chips = e.chips()
    if chips:
        zeilen.append((tx("einsatz.vorrat.tags", tags=tx("befunde.trenner").join(chips)),
                       "erfolg" if chips == [TAG_NEU] else None))
    if e.nicht_verwenden:
        zeilen.append((tx("einsatz.vorrat.nicht_verwenden") if designer
                       else tx("vorschaukarte.werkzeug.nicht_verwenden"), "text_gedaempft"))
    return Vorschau(e.name, zeilen, lambda groesse: bilder.gross(e, groesse))


def einsatz_vorschau(datei: ab.Datei, eintraege: dict, bilder: "EinsatzBilder", grund: str = "") -> Vorschau:
    """Karte eines Einsatzes: Draufsicht, B × T × H in Einheiten, Zahl der Werkzeuge, Überstand, Tags, Datei."""
    from .gui_einsaetze import anzahl_text, ist_flach, masse_text, ueberstand_abzeichen
    einsatz = em.einsatz_aus_daten(datei.daten)
    # flach (Block 146): Maße schon in mm, ohne „Einheiten“
    schluessel = "groesse_flach" if ist_flach(einsatz, datei.daten) else "groesse"
    zeilen: list[tuple[str, str | None]] = [
        (tx(f"vorschaukarte.einsatz.{schluessel}", masse=masse_text(einsatz, eintraege, datei.daten),
            werkzeuge=anzahl_text(len(einsatz.werkzeuge))), None)]
    abzeichen = ueberstand_abzeichen(einsatz)
    if abzeichen:
        zeilen.append((abzeichen, None))
    if einsatz.tags:
        zeilen.append((tx("einsaetze.liste.tags", tags=tx("befunde.trenner").join(einsatz.tags)), None))
    if grund:
        zeilen.append((grund, "akzent_text"))
    zeilen.append((tx("vorschaukarte.einsatz.datei", datei=datei.pfad.name), "text_gedaempft"))
    return Vorschau(datei.name, zeilen, lambda groesse: bilder.bild(datei, max(groesse.width(), groesse.height())))


# Bilder

def _eingepasst(quelle: QPixmap | QImage | None, groesse: QSize, dpr: float = 1.0) -> QPixmap | None:
    """Bild mittig und unverzerrt auf eine durchsichtige Fläche der Größe `groesse` (logische Pixel)."""
    if quelle is None or quelle.isNull():
        return None
    b, h = max(1, round(groesse.width() * dpr)), max(1, round(groesse.height() * dpr))
    pix = QPixmap(b, h)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    try:
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = min(b / quelle.width(), h / quelle.height())
        ziel = QRectF(0, 0, quelle.width() * s, quelle.height() * s)
        ziel.moveCenter(QPointF(b / 2, h / 2))
        if isinstance(quelle, QImage):
            p.drawImage(ziel, quelle, QRectF(quelle.rect()))
        else:
            p.drawPixmap(ziel, quelle, QRectF(quelle.rect()))
    finally:
        p.end()
    pix.setDevicePixelRatio(dpr)
    return pix


class _Runde:
    """Höchstens `JE_RUNDE` neue Bilder je Durchlauf der Ereignisschleife, damit eine große Liste beim ersten
    Zeichnen nicht stockt. Was darüber hinaus fehlt, liefert `None` (Platzhalter), und `nachher` (meist
    `viewport().update`) zeichnet die Liste in der nächsten Runde neu."""

    JE_RUNDE = 3

    def __init__(self) -> None:
        self._gerechnet = 0
        self._geplant = False
        self._wartend: list[Callable[[], None]] = []
        self.gerechnet_gesamt = 0            # für Tests und Messungen

    def _darf(self, nachher: Callable[[], None] | None) -> bool:
        if nachher is not None and self._gerechnet >= self.JE_RUNDE:
            if nachher not in self._wartend:
                self._wartend.append(nachher)
            self._planen()
            return False
        self._gerechnet += 1
        self.gerechnet_gesamt += 1
        self._planen()
        return True

    def _planen(self) -> None:
        if not self._geplant:
            self._geplant = True
            QTimer.singleShot(0, self._neue_runde)

    def _neue_runde(self) -> None:
        self._geplant = False
        self._gerechnet = 0
        wartend, self._wartend = self._wartend, []
        for nachher in wartend:
            try:
                nachher()
            except RuntimeError:                       # Liste inzwischen abgebaut
                pass


class _Lru(OrderedDict):
    """Kleiner Speicher mit fester Zahl von Einträgen; das zuletzt Benutzte bleibt."""

    def __init__(self, grenze: int) -> None:
        super().__init__()
        self.grenze = grenze

    def holen(self, schluessel):
        if schluessel in self:
            self.move_to_end(schluessel)
            return True, self[schluessel]
        return False, None

    def setzen(self, schluessel, wert) -> None:
        self[schluessel] = wert
        self.move_to_end(schluessel)
        while len(self) > self.grenze:
            self.popitem(last=False)


def _bytes(pix: QPixmap | QImage | None) -> int:
    if pix is None or pix.isNull():
        return 0
    return pix.width() * pix.height() * max(1, pix.depth() // 8)


class WerkzeugBilder(_Runde):
    """Bilder der Werkzeuge für Listen und Karten, gemeinsam für alle Ansichten (hängt am `BibliothekDienst`).

    Die Liste merkt sich nur das fertige kleine Bild (je Werkzeug, Farbmodus und Größe, höchstens `BILDER_GRENZE`).
    Volle Fotos hält nur ein kleiner Speicher für die letzten `FOTOS` Werkzeuge (Karte, Nachrechnen), große Bilder
    der Karte die letzten `GROSS`. Im Zeichnen gibt es keinen Dateizugriff: `leeren()` verwirft alles, wenn sich die
    Bibliothek meldet (S76, auch nach Änderungen von außen über den Ablage-Beobachter) oder der Hauptordner wechselt."""

    FOTOS = 3
    GROSS = 4

    def __init__(self) -> None:
        super().__init__()
        self._fotos = _Lru(self.FOTOS)
        self._gross = _Lru(self.GROSS)
        self._klein: dict[tuple, QPixmap | None] = {}

    def leeren(self) -> None:
        self._fotos.clear()
        self._gross.clear()
        self._klein.clear()

    def speicher(self) -> tuple[int, int]:
        """(Zahl der gemerkten Bilder, Bytes) für Tests und Messungen."""
        alle = [b for _s, (b, _l) in self._fotos.items() if b is not None] + list(self._gross.values()) \
            + list(self._klein.values())
        return len([b for b in alle if b is not None]), sum(_bytes(b) for b in alle)

    def foto(self, e) -> tuple[QImage, object] | None:
        """Freigestelltes Foto mit Bildlage; None ohne Foto. Nur die letzten `FOTOS` bleiben im Speicher."""
        da, gemerkt = self._fotos.holen(e.kennung)
        if da:
            return gemerkt if gemerkt[0] is not None else None
        from .bibliothek import bild_fuer_ueberlagerung
        from .gui_bibliothek import qbild
        try:
            ueber = bild_fuer_ueberlagerung(e)
        except Exception:                              # noqa: BLE001 – kaputtes Foto: dann die Kontur
            ueber = None
        bild = qbild(ueber.bild) if ueber is not None else None
        if bild is not None and bild.isNull():
            bild = None
        self._fotos.setzen(e.kennung, (bild, ueber.lage if ueber is not None else None))
        return (bild, ueber.lage) if bild is not None else None

    def klein(self, e, groesse: QSize = LISTENBILD, dpr: float = 1.0,
              nachher: Callable[[], None] | None = None) -> QPixmap | None:
        """Kleines Bild für die Liste: das freigestellte Foto, sonst die Kontur. Mit `nachher` höchstens
        `JE_RUNDE` neue Bilder je Runde, der Rest kommt danach."""
        schluessel = (e.kennung, id(e), stil.ist_hell(), groesse.width(), groesse.height(), dpr)
        if schluessel in self._klein:
            return self._klein[schluessel]
        if not self._darf(nachher):
            return None
        if len(self._klein) >= BILDER_GRENZE:
            self._klein.clear()
        self._klein[schluessel] = self._malen(e, groesse, dpr, kontur_ueber_foto=False)
        return self._klein[schluessel]

    def gross(self, e, groesse: QSize) -> QPixmap | None:
        """Großes Bild für die Karte: Foto mit Kontur darüber, ohne Foto nur die Kontur (Größe in Gerätepixeln)."""
        schluessel = (e.kennung, id(e), stil.ist_hell(), groesse.width(), groesse.height())
        da, pix = self._gross.holen(schluessel)
        if not da:
            pix = self._malen(e, groesse, 1.0, kontur_ueber_foto=True)
            self._gross.setzen(schluessel, pix)
        return pix

    def _malen(self, e, groesse: QSize, dpr: float, kontur_ueber_foto: bool) -> QPixmap | None:
        try:
            aussen = kontur_abtasten(e.aussen)
            innen = [kontur_abtasten(k) for k in e.innen]
        except Exception:                              # noqa: BLE001 – ohne Kontur kein Bild
            return None
        if aussen is None or len(aussen) < 2:
            return None
        foto = self.foto(e)
        b, h = max(1, round(groesse.width() * dpr)), max(1, round(groesse.height() * dpr))
        pix = QPixmap(b, h)
        pix.fill(Qt.transparent)
        x0, y0 = aussen.min(axis=0)
        x1, y1 = aussen.max(axis=0)
        rand = max(x1 - x0, y1 - y0) * 0.03
        x0, y0, x1, y1 = x0 - rand, y0 - rand, x1 + rand, y1 + rand
        s = min(b / max(x1 - x0, 1e-6), h / max(y1 - y0, 1e-6))
        dx = (b - (x1 - x0) * s) / 2
        dy = (h - (y1 - y0) * s) / 2

        def punkt(x: float, y: float) -> QPointF:
            return QPointF(dx + (x - x0) * s, dy + (y1 - y) * s)          # y nach oben

        def pfad(punkte) -> QPainterPath:
            pf = QPainterPath()
            for i, (x, y) in enumerate(punkte):
                pf.moveTo(punkt(x, y)) if i == 0 else pf.lineTo(punkt(x, y))
            pf.closeSubpath()
            return pf

        gesamt = pfad(aussen)
        for k in innen:
            gesamt.addPath(pfad(k))
        gesamt.setFillRule(Qt.OddEvenFill)
        p = QPainter(pix)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            if foto is not None:
                bild, lage = foto
                breite_mm, hoehe_mm = bild.width() / lage.px_pro_mm, bild.height() / lage.px_pro_mm
                oben_links = punkt(lage.links_mm, lage.unten_mm + hoehe_mm)
                p.drawImage(QRectF(oben_links.x(), oben_links.y(), breite_mm * s, hoehe_mm * s), bild,
                            QRectF(bild.rect()))
                if kontur_ueber_foto:
                    p.setPen(QPen(farbe("kontur"), max(1.2, 1.6 * dpr)))
                    p.setBrush(Qt.NoBrush)
                    p.drawPath(gesamt)
            else:
                p.setPen(QPen(farbe("kontur"), max(1.0, (1.2 if groesse.height() < 80 else 1.8) * dpr)))
                p.setBrush(farbe("kontur", 60))
                p.drawPath(gesamt)
        finally:
            p.end()
        pix.setDevicePixelRatio(dpr)
        return pix


class EinsatzBilder(_Runde):
    """Draufsicht der Einsätze für Listen, Karten und den Reiter Einsätze (S74), eine Instanz für alle Ansichten
    (das Hauptfenster setzt sie). Quelle ist das PNG neben der JSON, sonst die Draufsicht aus der JSON; das PNG hat
    die Farben des dunklen Modus, im hellen Modus wird deshalb immer gerechnet (Block 120).

    Listen bekommen nur kleine Bilder, gerechnet bzw. gelesen gleich in kleiner Größe (`klein`). Große Bilder
    (Karte, Detail im Reiter Einsätze) hält ein kleiner Speicher für die letzten `GROSS`. Der Stand einer Datei
    (Änderungszeit von JSON und PNG) wird einmal geprüft und gemerkt; neu geprüft wird erst nach `pruefen()`
    (Ordner neu gelesen, Ablage-Beobachter), `bibliothek_geaendert()` oder `leeren()` (Hauptordner, Farbmodus).
    So greift das Zeichnen nicht auf die Platte zu, auch wenn der Hauptordner auf einer Netzfreigabe liegt."""

    GROSS = 4

    def __init__(self, eintraege_quelle: Callable[[], dict]) -> None:
        super().__init__()
        self.eintraege_quelle = eintraege_quelle
        self._staende: dict[str, tuple[tuple, Path, bool]] = {}
        self._gross = _Lru(self.GROSS)
        self._klein: dict[tuple, QPixmap | None] = {}
        self.bib_stand = 0

    def leeren(self) -> None:
        self._staende.clear()
        self._gross.clear()
        self._klein.clear()

    def pruefen(self) -> None:
        """Dateien beim nächsten Abruf neu prüfen (Ordner neu gelesen); fertige Bilder mit gleichem Stand bleiben."""
        self._staende.clear()

    def vergessen(self, pfad: Path) -> None:
        self._staende.pop(str(pfad), None)

    def bibliothek_geaendert(self) -> None:
        self.bib_stand += 1
        self._staende.clear()

    def speicher(self) -> tuple[int, int]:
        alle = [b for b in [*self._gross.values(), *self._klein.values()] if b is not None]
        return len(alle), sum(_bytes(b) for b in alle)

    def _stand(self, datei: ab.Datei) -> tuple[tuple, Path, bool]:
        """(Stand, Pfad des PNG, PNG benutzen); gemerkt je Datei bis `pruefen`."""
        gemerkt = self._staende.get(str(datei.pfad))
        if gemerkt is not None:
            return gemerkt
        png = ab.vorschaupfad(datei.pfad)
        hell = stil.ist_hell()
        try:
            da = png.is_file()
            # ohne PNG (und im hellen Modus) hängt das gerechnete Bild auch an der Bibliothek
            stand = ((datei.pfad.stat().st_mtime_ns, png.stat().st_mtime_ns, hell) if da and not hell
                     else (datei.pfad.stat().st_mtime_ns, "bibliothek", self.bib_stand, hell))
        except OSError:
            da, stand = False, (0, 0, hell)
        ergebnis = (stand, png, da and not hell)
        self._staende[str(datei.pfad)] = ergebnis
        return ergebnis

    def _rechnen(self, datei: ab.Datei, laengste_px: int) -> QImage | None:
        """Bild mit der längsten Seite `laengste_px`: das PNG verkleinert gelesen, sonst die Draufsicht gerechnet."""
        _stand, png, png_benutzen = self._stand(datei)
        bild = QImage()
        if png_benutzen:
            leser = QImageReader(str(png))
            g = leser.size()
            if g.isValid() and max(g.width(), g.height()) > laengste_px:
                leser.setScaledSize(g.scaled(laengste_px, laengste_px, Qt.KeepAspectRatio))
            bild = leser.read()
        if bild.isNull():
            try:
                from .gui_einsatz import draufsicht_bild
                bild = draufsicht_bild(em.einsatz_aus_daten(datei.daten), self.eintraege_quelle(), laengste_px)
            except Exception:                           # noqa: BLE001 – Platzhalter statt Absturz in der Liste
                return None
        return None if bild.isNull() else bild

    def bild(self, datei: ab.Datei, laengste_px: int = 512) -> QPixmap | None:
        """Großes Bild (Karte, Detail im Reiter Einsätze); nur die letzten `GROSS` bleiben im Speicher."""
        stand = self._stand(datei)[0]
        schluessel = (str(datei.pfad), stand, laengste_px)
        da, pix = self._gross.holen(schluessel)
        if not da:
            bild = self._rechnen(datei, laengste_px)
            pix = QPixmap.fromImage(bild) if bild is not None else None
            self._gross.setzen(schluessel, pix)
        return pix

    def klein(self, datei: ab.Datei, groesse: QSize = LISTENBILD, dpr: float = 1.0,
              nachher: Callable[[], None] | None = None) -> QPixmap | None:
        """Kleines Bild für die Liste, mittig auf `groesse` eingepasst und gleich klein gerechnet. Mit `nachher`
        höchstens `JE_RUNDE` neue Bilder je Runde, der Rest kommt danach."""
        stand = self._stand(datei)[0]
        schluessel = (str(datei.pfad), stand, groesse.width(), groesse.height(), dpr)
        if schluessel in self._klein:
            return self._klein[schluessel]
        if not self._darf(nachher):
            return None
        if len(self._klein) >= BILDER_GRENZE:
            self._klein.clear()
        laengste = max(16, round(max(groesse.width(), groesse.height()) * dpr * 2))   # Rand des Bins mitgedacht
        self._klein[schluessel] = _eingepasst(self._rechnen(datei, laengste), groesse, dpr)
        return self._klein[schluessel]


class BildDelegate(GrundZeile):
    """Kleines Bild vor dem Text eines Eintrags (S97). Nur Einträge mit `ROLLE_BILD` bekommen eins; das Bild holt
    `quelle(index, groesse, dpr)` erst beim Zeichnen. Für die Zeilenhöhe zählt nur die Größe. Ein Grund der Suche
    (`ROLLE_GRUND`, S98) steht wie bei `GrundZeile` gedämpft unter dem Namen, neben dem Bild."""

    def __init__(self, liste: QAbstractItemView, quelle: Callable[[QModelIndex, QSize, float], QPixmap | None],
                 groesse: QSize = LISTENBILD) -> None:
        super().__init__(liste)
        self.liste = liste
        self.quelle = quelle
        self.groesse = QSize(groesse)
        self._messen = False
        self._leer = QPixmap(self.groesse)
        self._leer.fill(Qt.transparent)

    def initStyleOption(self, option: QStyleOptionViewItem, index: QModelIndex) -> None:  # noqa: N802
        super().initStyleOption(option, index)
        if index.data(ROLLE_BILD) is None:
            return
        option.features |= QStyleOptionViewItem.HasDecoration
        option.decorationSize = self.groesse
        pix = None if self._messen else self.quelle(index, self.groesse, self.liste.devicePixelRatioF())
        if pix is None or pix.isNull():
            pix = self._leer
        symbol_ = QIcon(pix)
        symbol_.addPixmap(pix, QIcon.Selected)              # gewählt nicht blau eingefärbt
        option.icon = symbol_

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        self._messen = True
        try:
            groesse = super().sizeHint(option, index)
        finally:
            self._messen = False
        # der Grund bricht neben dem Bild um, also schmaler als GrundZeile rechnet: fehlende Zeilen dazu
        grund = index.data(ROLLE_GRUND)
        if grund and index.data(ROLLE_BILD) is not None:
            fm = option.fontMetrics
            voll = max(60, self.liste.viewport().width() - 16)
            schmal = max(40, voll - self.groesse.width() - 12)
            mehr = (fm.boundingRect(0, 0, schmal, 10_000, Qt.TextWordWrap, grund).height()
                    - fm.boundingRect(0, 0, voll, 10_000, Qt.TextWordWrap, grund).height())
            groesse.setHeight(groesse.height() + max(0, mehr))
        # nicht breiter als die Liste: Langer Text wird gekürzt statt waagrecht zu scrollen (schmale Listen, 232 px)
        breite = self.liste.viewport().width()
        if breite > 0 and groesse.width() > breite:
            groesse.setWidth(breite)
        return groesse


# Karte

class VorschauFenster(QFrame):
    """Die sichtbare Karte: Bild auf der Bildfläche, darunter Titel (14 px, fett) und Eckdaten (13 px)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        # Tool wie die Hilfe-Karte: bleibt über dem eigenen Fenster, nicht über fremden
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
                         | Qt.NoDropShadowWindowHint)
        self.setObjectName("vorschaukarte")
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(KARTE_BREITE)
        self.farben_neu()
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(1, 1, 1, 1)
        spalte.setSpacing(0)
        self.bildflaeche = _BildFlaeche(self)
        spalte.addWidget(self.bildflaeche)
        text = QWidget()
        innen = QVBoxLayout(text)
        innen.setContentsMargins(14, 12, 14, 14)
        innen.setSpacing(4)
        self.label_titel = QLabel()
        self.label_titel.setObjectName("kartentitel")
        self.label_titel.setWordWrap(True)
        self.label_zeilen = QLabel()
        self.label_zeilen.setObjectName("kartensatz")
        self.label_zeilen.setWordWrap(True)
        self.label_zeilen.setTextFormat(Qt.RichText)
        innen.addWidget(self.label_titel)
        innen.addWidget(self.label_zeilen)
        spalte.addWidget(text)
        self.vorschau: Vorschau | None = None
        self.pixmap: QPixmap | None = None

    def farben_neu(self) -> None:
        """Schrift in den Farben des Farbmodus; eine offene Karte schließt beim Wechsel (ihr Bild ist veraltet)."""
        self.setStyleSheet(
            "QLabel { background: transparent; border: none; }"
            f"QLabel#kartentitel {{ color: {FARBEN['text']}; font-size: {SCHRIFT['normal']}px; font-weight: 600; }}"
            f"QLabel#kartensatz {{ color: {FARBEN['text_hell']}; font-size: {SCHRIFT['klein']}px; }}")
        if self.isVisible():
            self.hide()

    def paintEvent(self, _ereignis) -> None:  # noqa: N802
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setPen(QPen(QColor(FARBEN["rahmen_hell"]), 1))
            p.setBrush(QColor(FARBEN["karte"]))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        finally:
            p.end()

    @staticmethod
    def zeilen_html(zeilen: list[tuple[str, str | None]]) -> str:
        teile = []
        for text, token in zeilen:
            t = html.escape(text).replace("\n", "<br>")
            teile.append(f'<span style="color:{FARBEN[token]}">{t}</span>' if token in FARBEN else t)
        return "<br>".join(teile)

    def zeigen_fuer(self, vorschau: Vorschau) -> None:
        self.vorschau = vorschau
        self.label_titel.setText(vorschau.titel)
        self.label_zeilen.setText(self.zeilen_html(vorschau.zeilen))
        self.label_zeilen.setVisible(bool(vorschau.zeilen))
        dpr = self.devicePixelRatioF() or 1.0
        flaeche = self.bildflaeche.innen()
        bild = None
        if vorschau.bild is not None:
            try:
                bild = vorschau.bild(QSize(round(flaeche.width() * dpr), round(flaeche.height() * dpr)))
            except Exception:                           # noqa: BLE001 – ohne Bild statt Absturz über der Liste
                bild = None
        self.pixmap = _eingepasst(bild, flaeche.size(), dpr)
        breite = KARTE_BREITE - 2 - 28
        self.label_titel.ensurePolished()
        self.label_zeilen.ensurePolished()
        hoehe = 2 + BILD_HOEHE + 12 + self.label_titel.heightForWidth(breite) + 14
        if vorschau.zeilen:
            hoehe += 4 + self.label_zeilen.heightForWidth(breite)
        self.setFixedHeight(hoehe)
        self.bildflaeche.update()


class _BildFlaeche(QWidget):
    """Bildfläche der Karte (oben gerundet), Grund in der Farbe der Bildflächen des Farbmodus."""

    RAND = 10

    def __init__(self, fenster: VorschauFenster) -> None:
        super().__init__(fenster)
        self.fenster = fenster
        self.setFixedHeight(BILD_HOEHE)

    def innen(self) -> QRect:
        return QRect(self.RAND, self.RAND, KARTE_BREITE - 2 - 2 * self.RAND, BILD_HOEHE - 2 * self.RAND)

    def paintEvent(self, _ereignis) -> None:  # noqa: N802
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            r = QRectF(self.rect())
            grund = QPainterPath()
            grund.addRoundedRect(r.adjusted(0, 0, 0, 14), 13, 13)
            clip = QPainterPath()
            clip.addRect(r)
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("bildflaeche"))
            p.drawPath(grund.intersected(clip))
            pix = self.fenster.pixmap
            if pix is not None and not pix.isNull():
                p.drawPixmap(self.innen().topLeft(), pix)
            else:
                p.setPen(farbe("text_gedaempft"))
                p.drawText(r, Qt.AlignCenter, tx("vorschaukarte.kein_bild"))
        finally:
            p.end()


class VorschauKarte(QObject):
    """Ereignisfilter einer Liste oder eines Baums (siehe Modul-Docstring). `seite`: Karte rechts (Listen links im
    Fenster) oder links (Listen rechts) neben der Liste; in der Kachelansicht neben der Kachel."""

    def __init__(self, ansicht: QAbstractItemView, daten: Callable[[QModelIndex], Vorschau | None],
                 seite: str = "rechts", ruhe_ms: int = RUHE_MS) -> None:
        super().__init__(ansicht)
        self.ansicht = ansicht
        self.daten = daten
        self.seite = seite
        self.ruhe_ms = ruhe_ms
        self.maus: Callable[[], QPoint] = QCursor.pos        # für Tests ersetzbar
        self.uhr: Callable[[], float] = time.monotonic
        self.zieht: Callable[[], bool] = lambda: False      # eigene Zieh-Logik einer Liste (Planer)
        self.fenster = VorschauFenster(ansicht)
        self.fenster.hide()
        self._eintrag: QPersistentModelIndex | None = None   # Eintrag unter der Maus
        self._vorschau: Vorschau | None = None
        self._bedient: QPersistentModelIndex | None = None   # Eintrag unter der Maus beim Klicken, Tippen, Rad
        self._ruhe_seit = 0.0
        self._ruhe_punkt: QPoint | None = None
        self.takt = QTimer(self)
        self.takt.setInterval(TAKT_MS)
        self.takt.timeout.connect(self.pruefen)
        ansicht.viewport().installEventFilter(self)
        ansicht.installEventFilter(self)

    # Ereignisse

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if not self._lebt():                                   # Liste oder Karte wird gerade abgebaut
            return False
        art = ereignis.type()
        viewport = self.ansicht.viewport()
        if objekt is self.ansicht and art == QEvent.Hide:
            self.takt.stop()
            self.schliessen()
            return False
        if art == QEvent.Enter and objekt is viewport:
            if not self.takt.isActive():
                self.takt.start()
            self.pruefen()
        elif art == QEvent.Leave and objekt is viewport:
            self.pruefen()
        elif art in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.Wheel, QEvent.KeyPress) and (
                objekt is viewport or objekt is self.ansicht):
            # Bedienen beendet die Ruhe; auf diesem Eintrag keine Karte mehr, bis die Maus ihn verlässt
            self.schliessen()
            self._ruhe_seit = self.uhr()
            unter = self.index_unter(self.maus())
            if unter is not None:
                self._bedient = QPersistentModelIndex(unter)
        elif art == QEvent.ToolTip and objekt is viewport:
            index = self.ansicht.indexAt(ereignis.pos())
            if index.isValid() and self.daten(index) is not None:
                return True                                # Karte statt Tooltip (S97)
        return False

    # Zustand

    def _frei(self, punkt: QPoint) -> bool:
        """Liegt am Punkt die Liste selbst (kein Dialog, keine Leiste darüber)?"""
        viewport = self.ansicht.viewport()
        w = QApplication.widgetAt(punkt)
        if w is None or w.window() is self.fenster:          # offscreen kennt widgetAt keine Fenster
            fenster = self.ansicht.window()
            w = fenster.childAt(fenster.mapFromGlobal(punkt))
            if w is None:
                return True
        return w is viewport or viewport.isAncestorOf(w)

    def index_unter(self, punkt: QPoint) -> QModelIndex | None:
        """Eintrag unter dem Punkt (global), nur im sichtbaren Teil der Liste; None über freier Fläche."""
        viewport = self.ansicht.viewport()
        if not shiboken6.isValid(viewport) or not viewport.isVisible():
            return None
        lokal = viewport.mapFromGlobal(punkt)
        if not viewport.rect().contains(lokal) or viewport.visibleRegion().isEmpty():
            return None
        index = self.ansicht.indexAt(lokal)
        if not index.isValid() or not self._frei(punkt):
            return None
        return index

    def _bereit(self) -> bool:
        """Karten nur, solange das Fenster der Liste aktiv ist, kein modaler Dialog und keine Popup-Liste offen ist,
        keine Maustaste gedrückt ist und die Liste nicht zieht."""
        if not self.ansicht.isVisible():
            return False
        if QApplication.mouseButtons() != Qt.NoButton or self.zieht():
            return False
        if self.ansicht.state() == QAbstractItemView.DraggingState:
            return False
        modal = QApplication.activeModalWidget()
        if (modal is not None and modal is not self.ansicht.window()) or QApplication.activePopupWidget() is not None:
            return False
        aktiv = QApplication.activeWindow()
        if isinstance(aktiv, VorschauFenster) and aktiv.parentWidget() is not None:
            aktiv = aktiv.parentWidget().window()          # eine Karte desselben Fensters zählt wie das Fenster
        return aktiv is not None and aktiv is self.ansicht.window()

    @staticmethod
    def _gleich(gemerkt: QPersistentModelIndex | None, index: QModelIndex) -> bool:
        return gemerkt is not None and gemerkt.isValid() and gemerkt == index

    def pruefen(self) -> None:
        """Takt: Eintrag unter der Maus bestimmen, Ruhezeit zählen, Karte zeigen oder schließen."""
        if not self._lebt():
            return
        jetzt = self.uhr()
        punkt = self.maus()
        viewport = self.ansicht.viewport()
        drin = viewport.isVisible() and viewport.rect().contains(viewport.mapFromGlobal(punkt))
        if not self._bereit():
            # Taste gedrückt, Dialog, Menü, anderes Fenster: keine Karte, aber über der Liste weiterzählen, sonst
            # kommt ohne neues Enter keine mehr; die Sperre des bedienten Eintrags bleibt
            self.schliessen()
            self._eintrag = self._vorschau = None
            if not drin:
                self._bedient = None
                self.takt.stop()
            return
        index = self.index_unter(punkt)
        if index is None:
            self.schliessen()
            self._eintrag = self._vorschau = None
            self._bedient = None
            if not drin:
                self.takt.stop()                           # über der Liste weiterzählen: Kopfzeile → Eintrag
            return
        if self._bedient is not None and not self._gleich(self._bedient, index):
            self._bedient = None                           # bedienten Eintrag verlassen: Karten wieder frei
        if not self._gleich(self._eintrag, index):
            self.schliessen()
            self._eintrag = QPersistentModelIndex(index)
            self._vorschau = self.daten(index)
            self._ruhe_seit, self._ruhe_punkt = jetzt, punkt
        elif self._ruhe_punkt is not None and (punkt - self._ruhe_punkt).manhattanLength() > WACKELN_PX:
            if not self.fenster.isVisible():
                self._ruhe_seit = jetzt
            self._ruhe_punkt = punkt
        if self._vorschau is None or self._bedient is not None:
            self.schliessen()
            return
        if not self.fenster.isVisible() and (jetzt - self._ruhe_seit) * 1000 >= self.ruhe_ms:
            self.zeigen(index, self._vorschau)

    def zeigen(self, index: QModelIndex, vorschau: Vorschau) -> None:
        viewport = self.ansicht.viewport()
        liste = QRect(viewport.mapToGlobal(QPoint(0, 0)), viewport.size())
        eintrag = self.ansicht.visualRect(index)
        eintrag = QRect(viewport.mapToGlobal(eintrag.topLeft()), eintrag.size()).intersected(liste)
        QToolTip.hideText()
        self.fenster.zeigen_fuer(vorschau)
        groesse = QSize(KARTE_BREITE, self.fenster.height())
        bildschirm = (QApplication.screenAt(eintrag.center()) or QApplication.primaryScreen()).availableGeometry()
        x, y = self.lage(liste, eintrag, self.maus(), groesse, bildschirm)
        self.fenster.move(x, y)
        self.fenster.show()
        self.fenster.raise_()

    def lage(self, liste: QRect, eintrag: QRect, maus: QPoint, groesse: QSize, bildschirm: QRect) -> tuple[int, int]:
        """Linke obere Ecke der Karte (global). Neben der Liste (`seite`), in der Kachelansicht neben der Kachel, in
        breiten Listen (ab `BREIT_PX`) neben dem Mauszeiger, weil die Listenkante dort weit weg vom Eintrag liegt. Auf
        den Bildschirm begrenzt und nie unter dem Mauszeiger."""
        kachel = isinstance(self.ansicht, QListView) and self.ansicht.viewMode() == QListView.IconMode
        if kachel:
            basis = eintrag
        elif liste.width() >= BREIT_PX:
            basis = QRect(maus.x() - ABSTAND_PX, eintrag.top(), 2 * ABSTAND_PX, eintrag.height())
        else:
            basis = liste
        rechts = basis.right() + ABSTAND_PX
        links = basis.left() - groesse.width() - ABSTAND_PX
        if self.seite == "rechts":
            x = rechts if rechts + groesse.width() <= bildschirm.right() else links
        else:
            x = links if links >= bildschirm.left() else rechts
        y = eintrag.top() - 40
        x = max(bildschirm.left(), min(x, bildschirm.right() - groesse.width()))
        y = max(bildschirm.top(), min(y, bildschirm.bottom() - groesse.height()))
        karte = QRect(QPoint(x, y), groesse)
        if karte.adjusted(-4, -4, 4, 4).contains(maus):
            # am Rand geklemmt über die Maus gerutscht: auf die andere Seite des Zeigers, sonst darunter oder darüber
            if maus.x() - ABSTAND_PX - groesse.width() >= bildschirm.left():
                x = maus.x() - ABSTAND_PX - groesse.width()
            elif maus.x() + ABSTAND_PX + groesse.width() <= bildschirm.right():
                x = maus.x() + ABSTAND_PX
            elif maus.y() + ABSTAND_PX + groesse.height() <= bildschirm.bottom():
                y = maus.y() + ABSTAND_PX
            else:
                y = max(bildschirm.top(), maus.y() - ABSTAND_PX - groesse.height())
        return x, y

    def _lebt(self) -> bool:
        return shiboken6.isValid(self) and shiboken6.isValid(self.ansicht) and shiboken6.isValid(self.fenster)

    def schliessen(self) -> None:
        if shiboken6.isValid(self.fenster) and self.fenster.isVisible():
            self.fenster.hide()

    @property
    def sichtbar(self) -> Vorschau | None:
        """Inhalt der offenen Karte; None, wenn keine offen ist."""
        return self.fenster.vorschau if shiboken6.isValid(self.fenster) and self.fenster.isVisible() else None

    def fuer_item(self, item) -> Vorschau | None:
        """Inhalt der Karte für einen Listen- oder Baumeintrag (für Tests und Prüfbilder)."""
        index = self.ansicht.indexFromItem(item)
        return self.daten(index) if index.isValid() else None
