# SPDX-License-Identifier: GPL-3.0-or-later
"""Bereich Schublade (Suite S50 bis S50c, S41b, S41c, S51a, S51b, S52): der Schubladenplaner.

Links die Einsätze mit Suche, in der Mitte die Draufsicht der Schublade mit Feldern, Raster, Wänden und Einsätzen,
rechts die Eigenschaften des gewählten Objekts (Schublade, Feld, Wand, Einsatz). Leiste: Auswählen und Verschieben,
Wand einziehen, Feld umschalten. Das Datenmodell steht in `schubladenplan.py` (Plan) und `platzierung.py` (Plätze).

Bedienung in der Draufsicht (alle Maße in mm, Ursprung vorne links, vorne ist unten):
- Auswählen: Klick wählt Feld oder Wand, Klick daneben die Schublade. Der Griff in der Wandmitte verschiebt die Wand;
  sie rastet, wo ein Gridfinity-Feld daneben genau n ganze Einheiten hat (Fangbereich FANG_PX), sonst in ganzen mm.
  Mit Alt ohne Rasten in ganzen mm. Ein Klick nah an einer Feldkante setzt das Raster dort bündig, ein zweiter Klick
  auf dieselbe Kante wieder mittig. Doppelklick auf eine Wand fragt die genaue Lage ab (Abstand von links bzw. vorne).
- Wand (Block 99): Werkzeug „Wand“ wählen, rechts „Senkrecht“ oder „Waagrecht“ wählen und in das Feld klicken. Die
  Wand läuft durch das ganze Feld und rastet an der Klickstelle wie beim Verschieben (Alt: ganze mm, ohne Rasten);
  beim Überfahren zeigt eine Vorschau die Lage. Danach ist das Werkzeug wieder abgewählt und die neue Wand gewählt,
  sodass sie sich am Griff verschieben lässt.
- Feld umschalten: Klick schaltet ein Feld zwischen Gridfinity und frei.
- „Wand senkrecht hier“ und „Wand waagrecht hier“ (Rechtsklickmenü des Felds): zieht die Wand an der Klickstelle
  ein, gerastet wie oben. Senkrecht läuft von vorne nach hinten (feste Koordinate x, `sp.X`), waagrecht von links
  nach rechts (`sp.Y`). Ein Schritt für Rückgängig, die neue Wand ist danach gewählt.
- Einsätze (S51a): aus der Liste links in die Draufsicht ziehen. Der Einsatz hängt mit seiner Mitte an der Maus, die
  vordere linke Ecke rastet auf eine ganze Rasterzelle des Gridfinity-Felds darunter. Teilzellen nimmt er nicht ein,
  freie Felder nehmen nur flache Einsätze an (siehe unten). R oder Rechtsklick dreht um 90°, auch während des Ziehens. Ein platzierter
  Einsatz lässt sich mit der Maus verschieben (gleiche Rastung, er hängt an der Stelle, an der man ihn gegriffen
  hat). Entf räumt den Platz (das Exemplar bleibt in der Schublade), „Aus der Schublade nehmen“ senkt die Anzahl.
  Rot markiert, aber erlaubt: Überlappung, Ragen über die ganzen Zellen, zu hoch für die nutzbare Höhe.
- Flache Einsätze (Block 146) liegen nur in freien Feldern, frei in mm; Gridfinity-Einsätze nur in Gridfinity-
  Feldern. Über dem falschen Feld hängt ein rot gestrichelter Rahmen mit Etikett an der Maus, Loslassen legt dort
  nichts ab. Flach rastet bündig (ohne Spiel) an Feldkanten und Kanten anderer Einsätze im Fangbereich FANG_PX,
  eine gestrichelte Hilfslinie zeigt fluchtende Kanten; Alt schaltet den Fang ab (ganze mm).
- Restmaß (Block 146): Am gewählten Einsatz stehen Maßlinien in vier Richtungen bis zum nächsten Hindernis
  (`platzierung.restmasse`). Rechtsklick auf eine Linie: „Neuer Einsatz für diese Lücke …“ meldet das Maß über das
  Signal `luecke_einsatz`, das Hauptfenster legt den Einsatz im Designer an.

Gespeichert wird in die Datei der Schublade: Das Programm liest sie frisch, ersetzt Innenmaß, Plan und die Liste der
Einsätze samt Plätzen und lässt alle anderen Felder, wie sie sind. Solange der Bereich eine Schublade offen hat,
gehört ihm die Liste der Einsätze; wer den Bereich mit Änderungen verlässt, speichert oder verwirft sie vorher. Rückgängig gilt im Bereich, ungespeicherte Änderungen fragen beim Wechsel der
Schublade, des Bereichs und beim Schließen nach.

Grundplatte (Block 61, S40 bis S45): In den Eigenschaften der Schublade stehen Variante, Spiel zur Wand und
Mindestbreite einer Teilzelle samt Lochmaßen; sie gehören zum Plan und gehen mit Rückgängig. Die Draufsicht zeigt die
Kacheln nach dem Druckbett aus den Optionen gestrichelt mit Nummer. „Grundplatten exportieren …“ fragt Format und
Ordner und schreibt je Kachel eine Datei samt Druckliste (`kacheln.exportieren`); das geht auch ohne Wände und
Einsätze, für eine Schublade nur mit Innenmaß also ein Feld über alles (S45). Exportiert wird der Stand im Planer,
auch ungespeichert.

Stückliste und Druckauftrag (Block 63, S53, S54): Die Eigenschaften der Schublade zeigen die Stückliste kurz
(Kacheln, Einsätze, Magnete, Schrauben), „Stückliste anzeigen …“ ganz. „Druckauftrag erstellen …“ in der Leiste
schreibt Kacheln, Einsätze und Stückliste in einen Ordner (`stueckliste.py`, `gui_druckauftrag.py`), ebenfalls aus dem
Stand im Planer.

Standard-Bins (S51, S52a) sind seit Block 88 Einsätze mit Fächern und entstehen im Einsatz-Designer („Standard-Bin
…“); der Planer legt sie wie jeden Einsatz aus der Liste. Die eigene Liste der Standard-Bins und „Freie Fläche
füllen …“ sind mit Block 90 entfallen, alte Standard-Bins wandelt `standardbins_umwandeln` beim Laden in Einsätze um.

Die Zeichnung (`plan_zeichnen`) dient auch der kleinen Vorschau im Reiter Schubladen (`plan_bild`).

Texte aus `sprachen/<code>/schublade.toml` (Block 123), beim Aufbau geholt.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Callable

from werkzeugkontur import gui_ansicht
from werkzeugkontur.gui_ansicht import RechtsZiehen, benutzer_bewegt_setzen, vom_benutzer_bewegt
import shiboken6
from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QAction, QBrush, QColor, QFont, QFontMetrics, QImage, QKeySequence,
                           QPainter, QPainterPath, QPen)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGraphicsItem,
    QGraphicsScene,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import ablage as ab
from . import drucker as dr
from . import gridmass as gm
from . import gui_druckauftrag as gd
from . import kacheln as ka
from . import platzierung as pz
from . import schubladen as sb
from . import schubladenplan as sp
from . import stueckliste as st
from . import suche
from . import filter as fl
from .gui_filter import ROLLE_GRUND, FilterKnopf, GrundZeile
from .gui_tags import tag_vorschlaege
from . import gui_kontextmenue as km
from . import gui_exportdialog
from .gui_hilfekarte import HilfeKarte
from .gui_vorschaukarte import ROLLE_BILD, BildDelegate, EinsatzBilder, VorschauKarte, einsatz_vorschau
from .bausteine import (Aktionsleiste, Gruppe, Inspektor, KurzLabel, SchwebendeLeiste, chip, feldzeile, ghost_knopf,
                        hauptaktion)
from .bausteine import (ExpertenLink, experten_hinweise_aktualisieren, experten_melder, expertenmodus_aktiv, huelle,
                        nur_experte)
from . import einsatzmodell as em
from .einsatzmodell import H2D_EINE_DUESE, Druckbett
from .anzeigetexte import Texte, saetze
from .protokoll import schritt
from . import stil
from .sprache import tx
from .stil import farbe, symbol
from .verlauf import Schritt, Verlauf

AUSWAHL = "auswahl"                 # Werkzeuge der Leiste
WAND = "wand"
UMSCHALTEN = "umschalten"
LIVE_MS = 4000                       # so lange steht eine Live-Meldung, danach kommen die Schritte des Werkzeugs zurück
TASTEN = {AUSWAHL: "V", WAND: "W", UMSCHALTEN: "F"}
FANG_PX = 12.0                      # Rastpunkt so nah: Wand springt hin
KANTE_PX = 12.0                     # so nah an einer Kante (von innen): Klick setzt das Raster dort bündig
WAND_PX = 4.0                       # so nah an einer Wand: Klick wählt sie (geht der Kante vor)
GRIFF_PX = 7.0                      # Radius des Griffs in der Wandmitte
ZUG_PX = 6.0                        # weniger Mausweg ist ein Klick
MERK_GRUNDPLATTEN = "schublade.grundplatten"   # Schlüssel im Merker des Export-Dialogs
LISTE_BREITE = 232                  # Einsatzliste links (Block 118, Entwurf Schublade)
PLANLEISTE_RAND = 60               # oben über dem Plan frei für die schwebende Modusleiste (Block 118)
VORSCHAU_HOEHE = 150                # Reiter Schubladen
BILD_RAND_MM = 2.0                  # Rand um den Bin im Vorschaubild des Einsatzes (gui_einsatz._VORSCHAU_RAND_MM)
ART_NAMEN = Texte({sp.GRIDFINITY: lambda: tx("schublade.art.gridfinity"), sp.FREI: lambda: tx("schublade.art.frei")})
VARIANTE_NAMEN = ka.VARIANTEN_NAMEN
AUSRICHTUNG_NAMEN = {sp.X: Texte({sp.ANFANG: lambda: tx("schublade.ausrichtung.x.anfang"),
                                  sp.MITTIG: lambda: tx("schublade.ausrichtung.x.mittig"),
                                  sp.ENDE: lambda: tx("schublade.ausrichtung.x.ende")}),
                     sp.Y: Texte({sp.ANFANG: lambda: tx("schublade.ausrichtung.y.anfang"),
                                  sp.MITTIG: lambda: tx("schublade.ausrichtung.y.mittig"),
                                  sp.ENDE: lambda: tx("schublade.ausrichtung.y.ende")})}

# senkrecht = feste Koordinate x (von vorne nach hinten). Beschriftung der Symbolknöpfe (Block 99)
WAND_KURZ = Texte({sp.X: lambda: tx("schublade.wand.kurz.x"), sp.Y: lambda: tx("schublade.wand.kurz.y")})
WAND_SYMBOLE = {sp.X: "wand_senkrecht", sp.Y: "wand_waagrecht"}
WAND_TIPPS = Texte({sp.X: lambda: tx("schublade.wand.tipp.x"), sp.Y: lambda: tx("schublade.wand.tipp.y")})
WAND_KNOPF_TIPPS = Texte({sp.X: lambda: tx("schublade.wand.knopf_tipp.x"),
                          sp.Y: lambda: tx("schublade.wand.knopf_tipp.y")})
# deutscher Text für Tests (test_trennwand_planer); die Oberfläche nimmt `unterteilen_tipp()`
UNTERTEILEN_TIPP = ("Unterteilen: oben „Wand“ (W) wählen, rechts „Senkrecht“ oder „Waagrecht“ und in das Feld "
                    "klicken (oder Rechtsklick im Feld: „Wand senkrecht hier“ bzw. „Wand waagrecht hier“).")


def leer_text() -> str:
    return tx("schublade.leer.keine_schublade")


def ohne_mass_text() -> str:
    return tx("schublade.leer.ohne_mass")


def platzieren_hinweis() -> str:
    return tx("schublade.liste.platzieren_hinweis")


def menue_drehen() -> str:
    """Eintrag im Kontextmenü der Draufsicht (S79)."""
    return tx("schublade.menue.drehen")


def wand_hinweis() -> str:
    return tx("schublade.wand.hinweis")


def unterteilen_tipp() -> str:
    return tx("schublade.wand.unterteilen_tipp")


def mm(wert: float) -> str:
    return sb.zahl_text(sp.runden(wert))


# Zeichnen (Szene in mm, y nach unten: Szene-y = Tiefe − y)


class Seite(QWidget):
    """Seite in einem `SeitenStapel`. QStackedLayout fragt bei umbrechenden Texten jede Seite nach ihrer Höhe und
    nimmt die größte; eine verdeckte Seite meldet deshalb keine Höhe (Block 118)."""

    def heightForWidth(self, breite: int) -> int:  # noqa: N802
        return super().heightForWidth(breite) if not self.isHidden() else 0


class SeitenStapel(QStackedWidget):
    """Stapel im Inspektor, so hoch wie die sichtbare Seite statt wie die höchste (Block 118). Sonst zieht eine kurze
    Seite ihre Zeilen weit auseinander. Seiten mit umbrechenden Texten sind `Seite`."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.currentChanged.connect(self._anpassen)

    def _anpassen(self, index: int) -> None:
        """Verdeckte Seiten zählen beim Mindestmaß des Layouts nicht mit (Ignored), die sichtbare schon."""
        for i in range(self.count()):
            self.widget(i).setSizePolicy(QSizePolicy.Preferred,
                                         QSizePolicy.Preferred if i == index else QSizePolicy.Ignored)
        self.updateGeometry()

    def addWidget(self, widget: QWidget) -> int:  # noqa: N802
        i = super().addWidget(widget)
        self._anpassen(self.currentIndex())
        return i

    def sizeHint(self):  # noqa: N802
        w = self.currentWidget()
        return w.sizeHint() if w is not None else super().sizeHint()

    def minimumSizeHint(self):  # noqa: N802
        w = self.currentWidget()
        return w.minimumSizeHint() if w is not None else super().minimumSizeHint()


class Zeichenstand:
    """Was außer dem Plan gezeichnet wird: Auswahl, Kante unter der Maus, laufende Wand."""

    def __init__(self) -> None:
        self.auswahl: tuple[str, str] | None = None     # ("feld", id) oder ("wand", id)
        self.kante: tuple[str, str, str] | None = None  # Feld, Achse, ANFANG oder ENDE: Kante unter der Maus
        self.neue_wand: tuple[tuple[float, float], tuple[float, float]] | None = None
        self.gruen = False                              # laufende Wand auf einem Rastpunkt
        self.ziehen: str | None = None                  # id der Wand, die gerade gezogen wird
        self.geist: tuple[str, int] | None = None       # Einsatz (Kennung, Index), der gerade gezogen wird
        self.restmasse = True                           # Restmaße am gewählten Einsatz zeigen (Block 146)
        self.fanglinien: list = []                      # Hilfslinien fluchtender Kanten beim Ziehen (Block 146)
        self.fehl: tuple[sp.Rechteck, str] | None = None    # Einsatz über dem falschen Feld: Rahmen und Etikett


def _stift(name: str, breite: float = 1.0, stil=Qt.SolidLine, alpha: int | None = None) -> QPen:
    stift = QPen(farbe(name, alpha) if alpha is not None else farbe(name), breite, stil)
    stift.setCosmetic(True)
    return stift


def _text(p: QPainter, punkt: QPointF, text: str, groesse: int = 11, farbname: str = "text_hell",
          hinterlegt: bool = True, fett: bool = False, grund: str = "hintergrund", rand: str | None = None) -> None:
    """Text in Bildschirmpixeln, mittig auf `punkt` (Szene); unabhängig vom Zoom."""
    ziel = p.worldTransform().map(punkt)
    p.save()
    p.resetTransform()
    schrift = QFont(p.font())
    schrift.setPixelSize(groesse)
    schrift.setBold(fett)
    p.setFont(schrift)
    fm = QFontMetrics(schrift)
    b, h = fm.horizontalAdvance(text) + 8, fm.height() + 2
    rahmen = QRectF(ziel.x() - b / 2, ziel.y() - h / 2, b, h)
    if hinterlegt:
        p.setPen(_stift(rand, 1.5) if rand else Qt.NoPen)
        p.setBrush(farbe(grund, 210) if grund == "hintergrund" else farbe(grund))
        p.drawRoundedRect(rahmen, 4, 4)
    p.setPen(farbe(farbname))
    p.drawText(rahmen, Qt.AlignCenter, text)
    p.restore()


def plan_zeichnen(p: QPainter, plan: sp.Plan, stand: Zeichenstand | None = None, beschriften: bool = True,
                  belegung: list[pz.Belegt] | None = None, bilder: Callable[[str], QImage | None] | None = None,
                  namen: Callable[[str], str] | None = None, kacheln: ka.Kachelung | None = None) -> None:
    """Schublade mit Feldern, Raster, Teilzellen, Einsätzen und Wänden in Szenen-mm zeichnen. `belegung` sind die
    platzierten Einsätze, `bilder` liefert je Kennung das Vorschaubild (sonst nur Rahmen und Name). `kacheln`: Grenzen
    der Kacheln der Grundplatte gestrichelt mit Nummer (S42)."""
    stand = stand or Zeichenstand()
    belegung = belegung or []
    t = plan.tiefe

    def r(rechteck: sp.Rechteck) -> QRectF:
        return QRectF(rechteck.x0, t - rechteck.y1, rechteck.breite, rechteck.tiefe)

    def q(x: float, y: float) -> QPointF:
        return QPointF(x, t - y)

    p.save()
    p.setRenderHint(QPainter.Antialiasing, False)
    p.setPen(Qt.NoPen)
    p.setBrush(farbe("panel"))
    p.drawRect(r(plan.rechteck))
    teil_farbe = farbe("akzent", 70)
    for lage in plan.felder():
        rr = r(lage.rechteck)
        raster = sp.raster(lage, plan.spiel_mm)
        if raster is None:
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("karte"))
            p.drawRect(rr)
            schraffur = QBrush(farbe("rahmen_feld"), Qt.BDiagPattern)
            schraffur.setTransform(p.worldTransform().inverted()[0])  # Muster in Bildschirmpixeln
            p.setBrush(schraffur)
            p.drawRect(rr)
            continue
        for z in raster.zellen():
            if z.art != sp.GANZ:
                p.setPen(Qt.NoPen)
                p.setBrush(teil_farbe)
                p.drawRect(r(z.rechteck))
        # Rasterlinien am Boden: alle Zellgrenzen innerhalb des Spiels
        p.setBrush(Qt.NoBrush)
        p.setPen(_stift("haken_rahmen", 1.0, Qt.DashLine))
        teile_x, teile_y = raster.x.teile(), raster.y.teile()
        if teile_x and teile_y:
            y0, y1 = teile_y[0][0], teile_y[-1][0] + teile_y[-1][1]
            x0, x1 = teile_x[0][0], teile_x[-1][0] + teile_x[-1][1]
            for x in sorted({a for a, _b, _k in teile_x} | {x1}):
                p.drawLine(q(x, y0), q(x, y1))
            for y in sorted({a for a, _b, _k in teile_y} | {y1}):
                p.drawLine(q(x0, y), q(x1, y))
    # Ausrichtung: bündige Kanten markiert
    for lage in plan.felder():
        if lage.feld.art != sp.GRIDFINITY:
            continue
        for achse in sp.ACHSEN:
            wo = lage.feld.ausrichtung[achse]
            if wo != sp.MITTIG:
                p.setPen(_stift("akzent", 3.0))
                p.drawLine(*_kantenlinie(lage.rechteck, achse, wo, q))
    if stand.kante is not None and plan.feld(stand.kante[0]) is not None:
        p.setPen(_stift("akzent", 3.0, Qt.DotLine))
        p.drawLine(*_kantenlinie(plan.feld(stand.kante[0]).rechteck, stand.kante[1], stand.kante[2], q))
    # Gewähltes Feld
    if stand.auswahl and stand.auswahl[0] == "feld" and plan.feld(stand.auswahl[1]) is not None:
        p.setPen(_stift("akzent", 2.0))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r(plan.feld(stand.auswahl[1]).rechteck))
    # Kacheln der Grundplatte (S42): Umriss der Platten dünn, Schnitte gestrichelt
    if kacheln is not None:
        p.setBrush(Qt.NoBrush)
        for platte in kacheln.platten:
            p.setPen(_stift("text_gedaempft", 1.0))
            p.drawRect(r(platte.rechteck))
            p.setPen(_stift("akzent", 2.0, Qt.DashLine))
            u = platte.rechteck
            for _a, b in platte.spalten[:-1]:
                p.drawLine(q(b, u.y0), q(b, u.y1))
            for _a, b in platte.zeilen[:-1]:
                p.drawLine(q(u.x0, b), q(u.x1, b))
    # Einsätze (S51a)
    for b in belegung:
        gewaehlt = stand.auswahl == ("einsatz", b.kennung, b.index)
        _einsatz_zeichnen(p, b, t, bilder(b.kennung) if bilder else None,
                          namen(b.kennung) if namen and beschriften else "", gewaehlt, stand.geist == b.schluessel)
    # Außenwand
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(_stift("text_hell", 2.0))
    p.setBrush(Qt.NoBrush)
    p.drawRect(r(plan.rechteck))
    # Wände mit Griff
    for w in plan.waende():
        gewaehlt = stand.auswahl == ("wand", w.id)
        name = "erfolg" if stand.ziehen == w.id and stand.gruen else "akzent" if gewaehlt else "text"
        p.setPen(_stift(name, 3.0))
        (ax, ay), (bx, by) = w.linie
        p.drawLine(q(ax, ay), q(bx, by))
        if beschriften:
            mitte = p.worldTransform().map(q(*w.mitte))
            p.save()
            p.resetTransform()
            p.setPen(_stift(name, 1.5))
            p.setBrush(farbe("hintergrund"))
            p.drawEllipse(mitte, GRIFF_PX, GRIFF_PX)
            p.restore()
    if stand.neue_wand is not None:
        (ax, ay), (bx, by) = stand.neue_wand
        p.setPen(_stift("erfolg" if stand.gruen else "akzent", 3.0, Qt.DashLine))
        p.drawLine(q(ax, ay), q(bx, by))
    # Beschriftung: Einheiten je Feld, Maße der Teilzellen
    if beschriften:
        frei = pz.freie_flaeche(plan, belegung)
        for lage in plan.felder():
            rr = r(lage.rechteck)
            raster = sp.raster(lage, plan.spiel_mm)
            if raster is None:          # oben im Feld (Entwurf Block 146), in der Mitte liegen flache Einsätze
                oben = p.worldTransform().map(QPointF(rr.center().x(), rr.top()))
                _text(p, p.worldTransform().inverted()[0].map(QPointF(oben.x(), oben.y() + 14)),
                      tx("schublade.zeichnung.frei", breite=mm(lage.rechteck.breite), tiefe=mm(lage.rechteck.tiefe)),
                      farbname="text_gedaempft")
                continue
            if any(b.abdruck.feld == lage.id for b in belegung):         # S52
                einheiten = tx("schublade.zeichnung.einheiten_frei", nx=raster.nx, ny=raster.ny,
                               frei=frei[lage.id][0])
            else:
                einheiten = tx("schublade.zeichnung.einheiten", nx=raster.nx, ny=raster.ny)
            _text(p, rr.center(), einheiten, 12, "text", fett=True)
            for achse, ar in ((sp.X, raster.x), (sp.Y, raster.y)):
                for rest, anfang in ((ar.rest_anfang, True), (ar.rest_ende, False)):
                    if rest <= 1e-6:
                        continue
                    mitte_achse = (ar.start + ar.spiel + rest / 2 if anfang else ar.ende - ar.spiel - rest / 2)
                    if achse == sp.X:
                        punkt = q(mitte_achse, (lage.rechteck.y0 + lage.rechteck.y1) / 2)
                    else:
                        punkt = q((lage.rechteck.x0 + lage.rechteck.x1) / 2, mitte_achse)
                    _text(p, punkt, mm(rest), 10, "text_hell")
        if kacheln is not None and len(kacheln.kacheln) > 1:
            for k in kacheln.kacheln:
                kr = k.rechteck
                _text(p, q(kr.x0 + 14, kr.y0 + 10), tx("schublade.zeichnung.kachel", nummer=k.nummer), 11,
                      "akzent" if k.passt else "fehler", fett=True)
    # Hilfslinien fluchtender Kanten, Restmaße am gewählten Einsatz, falscher Feldtyp (Block 146)
    p.setRenderHint(QPainter.Antialiasing, True)
    for (ax, ay), (bx, by) in stand.fanglinien:
        ueber = 8.0                                         # über die Körper hinaus, sonst deckt der Rand sie zu
        dx, dy = (ueber, 0.0) if ay == by else (0.0, ueber)
        p.setPen(_stift("akzent", 1.0, Qt.DashLine))
        p.drawLine(q(ax - dx, ay - dy), q(bx + dx, by + dy))
    if beschriften and stand.restmasse:
        b = gewaehlter_belegt(stand, belegung)
        if b is not None:
            for rm in pz.restmasse(b, belegung):
                _restmass_zeichnen(p, rm, q)
    if stand.fehl is not None:
        rechteck, grund = stand.fehl
        p.setPen(_stift("fehler", 2.5, Qt.DashLine))
        p.setBrush(farbe("fehler", 40))
        p.drawRoundedRect(r(rechteck), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
        mitte = q((rechteck.x0 + rechteck.x1) / 2, rechteck.y1)
        oben = p.worldTransform().map(mitte)
        _text(p, p.worldTransform().inverted()[0].map(QPointF(oben.x(), oben.y() - 16)), grund, 12, "fehler",
              fett=True, grund="karte", rand="fehler")
    p.restore()


def gewaehlter_belegt(stand: Zeichenstand, belegung: list[pz.Belegt]) -> pz.Belegt | None:
    """Der gewählte Einsatz in der gezeichneten Belegung (beim Ziehen an seiner neuen Stelle)."""
    a = stand.auswahl
    if a is None or a[0] != "einsatz":
        return None
    return next((b for b in belegung if b.schluessel == (a[1], a[2])), None)


def restmass_text(rm: pz.Restmass) -> str:
    """Etikett einer Maßlinie: „114 mm“, im Gridfinity-Feld „253 mm · 6 E“."""
    if rm.einheiten is None:
        return tx("schublade.zeichnung.restmass", mm=mm(rm.mm))
    return tx("schublade.zeichnung.restmass_einheiten", mm=mm(rm.mm), n=rm.einheiten)


def _restmass_zeichnen(p: QPainter, rm: pz.Restmass, q) -> None:
    """Maßlinie mit Endstrichen (Bildschirmpixel) und Etikett in der Mitte."""
    (ax, ay), (bx, by) = rm.linie
    a, b = p.worldTransform().map(q(ax, ay)), p.worldTransform().map(q(bx, by))
    p.save()
    p.resetTransform()
    p.setPen(_stift("akzent", 1.5))
    p.drawLine(a, b)
    senkrecht = abs(a.x() - b.x()) < abs(a.y() - b.y())
    for e in (a, b):
        if senkrecht:
            p.drawLine(QPointF(e.x() - 5, e.y()), QPointF(e.x() + 5, e.y()))
        else:
            p.drawLine(QPointF(e.x(), e.y() - 5), QPointF(e.x(), e.y() + 5))
    p.restore()
    _text(p, q((ax + bx) / 2, (ay + by) / 2), restmass_text(rm), 11, "auf_akzent", fett=True, grund="akzent")


def _einsatz_zeichnen(p: QPainter, b: pz.Belegt, t: float, bild: QImage | None, name: str, gewaehlt: bool,
                      geist: bool) -> None:
    """Ein platzierter Einsatz: Körper als abgerundetes Rechteck, darin das Vorschaubild, gedreht wie der Einsatz;
    ein Überstand (S28b) schraffiert. Rot bei Überlappung, Ragen über das Raster oder das Feld oder zu hoch; gelb,
    wenn es den Einsatz nicht mehr gibt."""
    k = b.abdruck.koerper
    rr = QRectF(k.x0, t - k.y1, k.breite, k.tiefe)
    g0 = b.abdruck.grundkoerper
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    if geist:
        p.setOpacity(0.7)
    p.setPen(Qt.NoPen)
    p.setBrush(farbe("karte"))
    p.drawRoundedRect(rr, gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
    if bild is not None and not bild.isNull():
        # Das Bild zeigt den Bin ungedreht samt Überstand und Rand (`gui_einsatz.draufsicht_bild`); Drehung gegen
        # den Uhrzeigersinn, in der Szene ist y unten
        if b.groesse.flach_mm is not None:        # flach (Block 146): Außenmaß in mm, ohne Überstand
            bo, to = b.groesse.flach_mm
        else:
            bo, to = b.groesse.breite * gm.RASTER_MM - gm.SPIEL_MM, b.groesse.tiefe * gm.RASTER_MM - gm.SPIEL_MM
        u = dict(b.groesse.ueberstand)
        uv, ur, uh, ul = (u.get(seite, 0.0) for seite in gm.SEITEN)
        f = b.abdruck.fuss
        mitte = QPointF((f.x0 + f.x1) / 2, t - (f.y0 + f.y1) / 2)
        p.save()
        umriss = QPainterPath()
        umriss.addRoundedRect(rr, gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
        p.setClipPath(umriss, Qt.IntersectClip)            # das Bild bleibt im Körper
        p.translate(mitte)
        p.rotate(-b.platz.drehung)
        rand = BILD_RAND_MM
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRectF(-bo / 2 - ul - rand, -to / 2 - uh - rand, bo + ul + ur + 2 * rand,
                           to + uv + uh + 2 * rand), bild)
        p.restore()
    if b.abdruck.mit_ueberstand:
        ueber = QPainterPath()
        ueber.addRoundedRect(rr, gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
        grund = QPainterPath()
        grund.addRoundedRect(QRectF(g0.x0, t - g0.y1, g0.breite, g0.tiefe), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
        p.setBrush(QBrush(farbe("text_hell", 140), Qt.BDiagPattern))
        p.drawPath(ueber.subtracted(grund))
        p.setPen(_stift("text_hell", 1.0, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawPath(grund)
        p.setPen(Qt.NoPen)
    if b.rot:
        p.setBrush(farbe("fehler", 70))
        p.drawRoundedRect(rr, gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
    rahmen = ("fehler" if b.rot else "warnung" if b.gelb
              else "akzent" if gewaehlt else "text_hell")
    p.setPen(_stift(rahmen, 3.0 if gewaehlt or b.rot else 1.5, Qt.DashLine if geist else Qt.SolidLine))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(rr, gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
    if gewaehlt and b.rot:
        p.setPen(_stift("akzent", 1.5))
        p.drawRoundedRect(rr.adjusted(2, 2, -2, -2), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
    if name and (bild is None or bild.isNull()):
        _text(p, rr.center(), name, 10, "text")
    p.restore()


def _kantenlinie(rechteck: sp.Rechteck, achse: str, wo: str, q) -> tuple[QPointF, QPointF]:
    """Kante eines Felds: auf der Achse `achse` am Anfang oder Ende, etwas eingerückt."""
    rand = 1.5
    if achse == sp.X:
        x = rechteck.x0 + rand if wo == sp.ANFANG else rechteck.x1 - rand
        return q(x, rechteck.y0 + rand), q(x, rechteck.y1 - rand)
    y = rechteck.y0 + rand if wo == sp.ANFANG else rechteck.y1 - rand
    return q(rechteck.x0 + rand, y), q(rechteck.x1 - rand, y)


def plan_bild(plan: sp.Plan, breite_px: int, hoehe_px: int, belegung: list[pz.Belegt] | None = None,
              bilder: Callable[[str], QImage | None] | None = None) -> QImage:
    """Kleines Bild des Plans für den Reiter Schubladen, eingepasst mit Rand, mit den platzierten Einsätzen."""
    bild = QImage(max(1, breite_px), max(1, hoehe_px), QImage.Format_ARGB32_Premultiplied)
    bild.fill(Qt.transparent)
    rand = 4.0
    skala = min((breite_px - 2 * rand) / plan.breite, (hoehe_px - 2 * rand) / plan.tiefe)
    p = QPainter(bild)
    p.translate((breite_px - plan.breite * skala) / 2, (hoehe_px - plan.tiefe * skala) / 2)
    p.scale(skala, skala)
    plan_zeichnen(p, plan, beschriften=False, belegung=belegung, bilder=bilder)
    p.end()
    return bild


class PlanItem(QGraphicsItem):
    """Ein Item für den ganzen Plan; die Ansicht hält Plan und Zeichenstand."""

    def __init__(self, ansicht: SchubladeAnsicht) -> None:
        super().__init__()
        self.ansicht = ansicht

    def boundingRect(self) -> QRectF:  # noqa: N802
        plan = self.ansicht.anzeige_plan()
        if plan is None:
            return QRectF()
        return QRectF(-50, -50, plan.breite + 100, plan.tiefe + 100)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        plan = self.ansicht.anzeige_plan()
        if plan is not None:
            plan_zeichnen(p, plan, self.ansicht.zeichenstand, belegung=self.ansicht.anzeige_belegung(),
                          bilder=self.ansicht.bild, namen=self.ansicht.einsatz_name,
                          kacheln=self.ansicht.anzeige_kacheln())


class PlanSicht(QGraphicsView):
    """Draufsicht; gibt Mausereignisse in mm (x nach rechts, y nach hinten) an die Ansicht weiter."""

    def __init__(self, ansicht: SchubladeAnsicht) -> None:
        super().__init__()
        self.ansicht = ansicht
        self.szene = QGraphicsScene(self)
        self.setScene(self.szene)
        self.item = PlanItem(ansicht)
        self.szene.addItem(self.item)
        self.setRenderHint(QPainter.Antialiasing)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumSize(320, 240)
        self.setViewportMargins(0, PLANLEISTE_RAND, 0, 0)    # Platz für die Modusleiste, sie deckt den Plan nicht zu
        self.setAccessibleName(tx("schublade.zugang.draufsicht"))
        self.rahmen = QRectF(0, 0, 100, 100)
        self._rechts = RechtsZiehen(self, 3.0)          # Rechts-Ziehen verschiebt, Klick öffnet das Menü (Block 97)
        self._rechts_pos = (0.0, 0.0)

    def einpassen(self, rahmen: QRectF | None = None) -> None:
        if rahmen is not None:
            self.rahmen = rahmen
        r = self.rahmen.adjusted(-12, -12, 12, 12)
        self.szene.setSceneRect(r.adjusted(-2000, -2000, 2000, 2000))
        self.fitInView(r, Qt.KeepAspectRatio)
        benutzer_bewegt_setzen(self, False)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if not vom_benutzer_bewegt(self):           # selbst gezoomt oder geschoben: Ausschnitt behalten (Block 97)
            self.einpassen()

    def wheelEvent(self, event) -> None:  # noqa: N802
        # um die Mausposition: der Punkt unter der Maus bleibt stehen, auch bei knappem sceneRect (Block 97b)
        gui_ansicht.zoomen(self, 1.15 ** (event.angleDelta().y() / 120), event.position())

    def mm_pro_px(self) -> float:
        skala = self.transform().m11()
        return 1.0 / skala if skala > 0 else 1.0

    def _mm(self, event) -> tuple[float, float]:
        return self.mm_an(event.position().toPoint())

    def mm_an(self, punkt: QPoint) -> tuple[float, float]:
        """Punkt im Viewport in mm (x nach rechts, y nach hinten)."""
        szene = self.mapToScene(punkt)
        plan = self.ansicht.anzeige_plan()
        tiefe = plan.tiefe if plan is not None else 0.0
        return szene.x(), tiefe - szene.y()

    def mm_global(self, punkt: QPoint) -> tuple[float, float] | None:
        """Bildschirmpunkt in mm; None, wenn er nicht über der Draufsicht liegt."""
        lokal = self.viewport().mapFromGlobal(punkt)
        if not self.isVisible() or not self.viewport().rect().contains(lokal):
            return None
        return self.mm_an(lokal)

    @staticmethod
    def _alt(event) -> bool:
        return bool(event.modifiers() & Qt.AltModifier)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.ansicht.maus_druck(*self._mm(event), self._alt(event))
            return
        if event.button() == Qt.RightButton:
            if self.ansicht.rechts_dreht():             # Einsatz am Ziehen: Drehen sofort beim Druck wie bisher
                self.ansicht.maus_rechts(*self._mm(event))
                return
            self._rechts_pos = self._mm(event)          # sonst Menü erst beim Loslassen ohne Bewegung
            self._rechts.druck(event.position())
            return
        super().mousePressEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        event.accept()                          # das Kontextmenü öffnet `maus_rechts` (S79)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._rechts.zug(event.position()):
            return
        self.ansicht.maus_zug(*self._mm(event), self._alt(event), bool(event.buttons() & Qt.LeftButton))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.RightButton and self._rechts.aktiv:
            if self._rechts.los():
                self.ansicht.maus_rechts(*self._rechts_pos)
            return
        if event.button() == Qt.LeftButton:
            self.ansicht.maus_los(*self._mm(event), self._alt(event))
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.ansicht.maus_doppel(*self._mm(event))
            return
        super().mouseDoubleClickEvent(event)


class Einsatzliste(QListWidget):
    """Liste der Einsätze links. Ziehen geht ohne QDrag: Die Liste behält die Maus (wie jedes Widget, solange die
    Taste gedrückt ist) und meldet die Lage über der Draufsicht an die Ansicht. So kommen R und Rechtsklick während
    des Ziehens an; ein natives Ziehen unter Windows würde sie verschlucken."""

    def __init__(self, ansicht: SchubladeAnsicht) -> None:
        super().__init__()
        self.ansicht = ansicht
        self._druck: tuple[QPoint, str] | None = None
        self.zieht = False

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.RightButton and self.zieht:
            self.ansicht.drehen()
            return
        super().mousePressEvent(event)
        if event.button() == Qt.LeftButton:
            item = self.itemAt(event.position().toPoint())
            kennung = item.data(Qt.UserRole) if item is not None else None
            self._druck = (event.globalPosition().toPoint(), kennung) if kennung else None

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._druck is None or not event.buttons() & Qt.LeftButton:
            super().mouseMoveEvent(event)
            return
        punkt = event.globalPosition().toPoint()
        if not self.zieht:
            if (punkt - self._druck[0]).manhattanLength() < QApplication.startDragDistance():
                return
            self.zieht = True
            self.setCursor(Qt.ClosedHandCursor)
        lage = self.ansicht.sicht.mm_global(punkt)
        self.ansicht.liste_zug(self._druck[1], *(lage if lage is not None else (None, None)))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self.zieht:
            self._ende()
            self.ansicht.liste_los()
            return
        if event.button() == Qt.LeftButton:
            self._druck = None
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if self.zieht and event.key() == Qt.Key_R:
            self.ansicht.drehen()
            return
        if self.zieht and event.key() == Qt.Key_Escape:
            self._ende()
            self.ansicht.liste_abbrechen()
            return
        super().keyPressEvent(event)

    def _ende(self) -> None:
        self.zieht = False
        self._druck = None
        self.unsetCursor()


# Bereich

class SchubladeAnsicht(QWidget):
    """Arbeitsbereich Schublade. Das Hauptfenster ruft beim Umschalten `laden(ablage)` und öffnet eine Schublade mit
    `oeffnen(kennung)`."""

    verlauf_geaendert = Signal()
    meldung = Signal(str)
    gespeichert = Signal(str)               # Kennung der Schublade, nach jedem Speichern
    einsatz_oeffnen = Signal(str)           # Pfad der Datei: Einsatz im Bereich Einsatz öffnen
    ueberstand_uebernehmen = Signal(str, dict)   # Pfad und Überstand je Seite: im Designer übernehmen (S28a)
    luecke_einsatz = Signal(dict)           # Maß für einen neuen Einsatz in einer Lücke (Block 146), siehe luecke_werte

    def __init__(self, ablage: ab.Ablage | None = None) -> None:
        super().__init__()
        self.ablage = ablage
        self.bestand = sb.Bestand()
        self.einsaetze = ab.Verzeichnis([], [])
        self.schublade: sb.Schublade | None = None
        self.plan: sp.Plan | None = None
        self._gespeichert: dict | None = None
        self.verlauf = Verlauf()
        self.werkzeug = AUSWAHL
        self.wand_achse: str | None = None  # Symbolknopf des Werkzeugs Wand (sp.X senkrecht, sp.Y waagrecht)
        self.zeichenstand = Zeichenstand()
        self.letzte_meldung = ""
        self._modus_text_steht = False      # Statuszeile zeigt gerade die Schritte des Werkzeugs
        self.etikett = ""                   # Etikett der laufenden Wand
        self._ziehen: dict | None = None    # laufende Aktion mit der Maus
        self._live: sp.Plan | None = None   # Plan während des Ziehens
        self._live_schublade: sb.Schublade | None = None    # Schublade mit dem Einsatz, der gerade gezogen wird
        self._liste_zug: dict | None = None  # Einsatz aus der Liste, der gerade gezogen wird
        self._sperre = False
        self.eintraege_quelle: Callable[[], dict] = dict    # Bibliothek, für die Höhe der Einsätze
        self._groessen: dict[str, pz.Groesse | None] = {}
        self._hoehen_einheiten: dict[str, int | None] = {}    # automatische Höhe für den Filter (S98)
        self.treffer: dict[str, str] = {}   # Einsatzliste: Kennung -> Grund der Suche (S49)
        self._bilder: dict[str, QImage | None] = {}
        self.einsatzbilder = EinsatzBilder(lambda: self.eintraege_quelle())   # Liste und Karte (S97)
        self._einsatz_infos: dict[str, dict] = {}            # Größe und Löcher je Einsatz für die Stückliste
        self.druckbett: Druckbett = H2D_EINE_DUESE      # aus den Optionen (S35), setzt das Hauptfenster
        # Dialoge, für Tests ersetzbar
        self.frage: Callable[[str, str], str] = self._frage_dialog          # "speichern", "verwerfen", "abbrechen"
        self.wert_abfrage: Callable[[str, str, float, float, float], float | None] = self._wert_dialog
        # gemerkte Wahl des Export-Dialogs (Block 118) unter MERK_GRUNDPLATTEN; das Hauptfenster setzt das gemeinsame
        # dict aus den Einstellungen (extra["export"])
        self.export_merker: dict = {}
        # Rechtsklickmenü der Draufsicht (S79, S88): Texte -> gewählter Text oder None; None zeigt das echte Menü
        self.menue_abfrage: Callable[[list[str]], str | None] | None = None
        self._menue_punkt: tuple[float, float] | None = None    # Punkt des Rechtsklicks für „Drucken …“
        self._menue_kante: tuple[str, str, str] | None = None   # Kante beim Rechtsklick für „Bündig an dieser Kante“
        self._menue_restmass: pz.Restmass | None = None         # Maßlinie beim Rechtsklick (Block 146)
        # Rückgängig und Wiederholen des Hauptfensters für das Menü der leeren Fläche; setzt das Hauptfenster
        self.verlauf_aktionen: list[QAction] = []
        self.druck_dienst = None            # „Drucken …“ (S79), setzt das Hauptfenster
        # nach dem Druckauftrag: Dateiliste mit „Im Slicer öffnen“ (S79), für Tests ersetzbar
        self.auftrag_ergebnis: Callable[[Path, st.Ergebnis], None] = lambda o, e: gd.ergebnis_zeigen(self, o, e)
        self.bestaetigung: Callable[[str, str], bool] = self._ja_dialog
        # Optionen des Hauptfensters (Druckerliste, S73), setzt das Hauptfenster; None: nur nach Druckbett
        self.optionen_quelle: Callable[[], object] | None = None
        self.druckauftrag_abfrage: Callable[[Path], tuple | None] = lambda v: gd.auftrag_dialog(
            self, v, self.optionen_quelle() if self.optionen_quelle else None)
        self.stueckliste_anzeige: Callable[[st.Stueckliste], bool] = lambda stl: gd.stueckliste_zeigen(self, stl)

        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        spalte.addWidget(self._leiste())
        unten = QHBoxLayout()
        unten.setContentsMargins(0, 0, 0, 0)
        unten.setSpacing(0)
        unten.addWidget(self._liste())
        unten.addWidget(self._flaeche(), 1)
        unten.addWidget(self._eigenschaften())
        spalte.addLayout(unten, 1)
        self._aktionen()
        self.hilfekarte = HilfeKarte(self)          # Block 146: Karte an der Zeile „Restmaß“ im Inspektor
        self.hilfekarte.anmelden("schublade_restmass", self.label_e_restmass_titel, self.label_e_restmass)
        self._anzeigen()

    # Aufbau

    def _leiste(self) -> QWidget:
        """Aktionsleiste (Block 118, UI10): links Schubladenwahl, Speichern und der Name, rechts „Exportieren …“
        (Grundplatten über den Export-Dialog) und blau „Druckauftrag erstellen …“."""
        leiste = Aktionsleiste()
        self.aktionsleiste = leiste
        self.wahl_schublade = QComboBox()
        self.wahl_schublade.setAccessibleName(tx("schublade.leiste.wahl_zugang"))
        self.wahl_schublade.setToolTip(tx("schublade.leiste.wahl_tipp"))
        self.wahl_schublade.setMinimumWidth(300)
        self.wahl_schublade.activated.connect(self._schublade_gewaehlt)
        self.knopf_speichern = QPushButton(tx("schublade.leiste.speichern"))
        self.knopf_speichern.setToolTip(tx("schublade.leiste.speichern_tipp"))
        self.knopf_speichern.clicked.connect(lambda: self.aktion_speichern.trigger())
        leiste.links_hinzufuegen(self.wahl_schublade, self.knopf_speichern)
        self.label_datei = KurzLabel("")
        self.label_datei.setProperty("rolle", "gedaempft")
        leiste.links().addWidget(self.label_datei, 1)
        self.knopf_grundplatten = ghost_knopf(tx("schublade.leiste.exportieren"), "export")
        self.knopf_grundplatten.setToolTip(tx("schublade.leiste.exportieren_tipp"))
        self.knopf_grundplatten.clicked.connect(lambda: self.aktion_grundplatten.trigger())
        self.knopf_druckauftrag = hauptaktion(tx("schublade.leiste.druckauftrag"))
        self.knopf_druckauftrag.setToolTip(tx("schublade.leiste.druckauftrag_tipp"))
        self.knopf_druckauftrag.clicked.connect(lambda: self.aktion_druckauftrag.trigger())
        leiste.rechts_hinzufuegen(self.knopf_grundplatten, self.knopf_druckauftrag)
        return leiste

    def _modusleiste(self) -> None:
        """Modi Auswählen, Wand, Feld umschalten als schwebende Leiste über dem Plan (Block 118, UI10)."""
        self.planleiste = SchwebendeLeiste(self.sicht.viewport(), "waagrecht", "oben_mitte", abstand=(0, 12))
        self.werkzeug_gruppe = self.planleiste.gruppe
        self.werkzeug_knoepfe: dict[str, QToolButton] = {}
        for art, text, tipp in (
                (AUSWAHL, tx("schublade.modus.auswahl"), tx("schublade.modus.auswahl_tipp")),
                (WAND, tx("schublade.modus.wand"), tx("schublade.modus.wand_tipp")),
                (UMSCHALTEN, tx("schublade.modus.umschalten"), tx("schublade.modus.umschalten_tipp"))):
            knopf = self.planleiste.knopf(text, None, checkable=True, exklusiv=True, tooltip=tipp)
            knopf.clicked.connect(lambda _an=False, a=art: self.werkzeug_setzen(a, melden=True))
            self.werkzeug_knoepfe[art] = knopf
        self.werkzeug_knoepfe[AUSWAHL].setChecked(True)

    def _liste(self) -> QWidget:
        flaeche = QWidget()
        flaeche.setObjectName("vorrat")
        flaeche.setAttribute(Qt.WA_StyledBackground, True)
        flaeche.setFixedWidth(LISTE_BREITE)
        spalte = QVBoxLayout(flaeche)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(8)
        titel = QLabel(tx("schublade.liste.titel"))
        titel.setProperty("rolle", "ueberschrift")
        spalte.addWidget(titel)
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("schublade.liste.suchen"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.setAccessibleName(tx("schublade.liste.suchen_zugang"))
        self.feld_suche.textChanged.connect(lambda _t: self._liste_fuellen())
        self.feld_suche.setMinimumWidth(60)
        # Filter neben der Suche (S98): Größe, Tags, unbenutzte, Fächer; Zustand bis zum Programmende
        self.knopf_filter = FilterKnopf(fl.EINSATZ)
        self.knopf_filter.geaendert.connect(lambda: self._liste_fuellen())
        suchzeile = QHBoxLayout()
        suchzeile.setContentsMargins(0, 0, 0, 0)
        suchzeile.setSpacing(6)
        suchzeile.addWidget(self.feld_suche, 1)
        suchzeile.addWidget(self.knopf_filter)
        spalte.addLayout(suchzeile)
        self.einsatzliste = Einsatzliste(self)
        self.einsatzliste.setObjectName("vorratliste")
        self.einsatzliste.setAccessibleName(tx("schublade.liste.zugang"))
        self.einsatzliste.setToolTip(platzieren_hinweis())
        self.einsatzliste.setDragEnabled(False)
        self.einsatzliste.setWordWrap(True)                # schmale Liste (232 px): „· 1 von 2 platziert“ bricht um
        # kleines Bild der Draufsicht und Vorschau-Karte nach 1 s statt Tooltip (S97);
        # der Delegate zeichnet auch den Grund der Suche gedämpft darunter (GrundZeile, S98)
        self.einsatzliste.setItemDelegate(BildDelegate(self.einsatzliste, self._listenbild))
        self.einsatzliste_karte = VorschauKarte(self.einsatzliste, self._karte_daten, seite="rechts")
        self.einsatzliste_karte.zieht = lambda: self.einsatzliste.zieht
        spalte.addWidget(self.einsatzliste, 1)
        hinweis = QLabel(platzieren_hinweis())
        hinweis.setProperty("rolle", "gedaempft")
        hinweis.setWordWrap(True)
        spalte.addWidget(hinweis)
        return flaeche

    def _flaeche(self) -> QWidget:
        flaeche = QWidget()
        flaeche.setObjectName("einsatzflaeche")
        flaeche.setAttribute(Qt.WA_StyledBackground, True)
        spalte = QVBoxLayout(flaeche)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(12)
        self.mitte = QStackedWidget()
        self.sicht = PlanSicht(self)
        self.mitte.addWidget(self.sicht)
        self.label_leer = QLabel(leer_text())
        self.label_leer.setObjectName("leerhinweis")
        self.label_leer.setAlignment(Qt.AlignCenter)
        self.label_leer.setWordWrap(True)
        self.mitte.addWidget(self.label_leer)
        spalte.addWidget(self.mitte, 1)
        self.label_status = QLabel("")
        self.label_status.setProperty("rolle", "wert")
        spalte.addWidget(self.label_status)
        self.rahmen_hinweise = QFrame()
        self.rahmen_hinweise.setObjectName("warnungen")
        z = QHBoxLayout(self.rahmen_hinweise)
        z.setContentsMargins(12, 8, 12, 8)
        self.label_hinweise = QLabel("")
        self.label_hinweise.setProperty("rolle", "warnung")
        self.label_hinweise.setWordWrap(True)
        z.addWidget(self.label_hinweise)
        self.rahmen_hinweise.hide()
        spalte.addWidget(self.rahmen_hinweise)
        self._modusleiste()
        return flaeche

    @staticmethod
    def _hell(text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("rolle", "hell")
        return label

    @staticmethod
    def _wert() -> QLabel:
        label = QLabel("")
        label.setProperty("rolle", "wert")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        return label

    @staticmethod
    def _raster() -> QGridLayout:
        r = QGridLayout()
        r.setHorizontalSpacing(12)
        r.setVerticalSpacing(8)
        r.setColumnStretch(1, 1)
        return r

    def _eigenschaften(self) -> QWidget:
        """Inspektor (Block 118, 380 px): Titel und je Auswahl eine Seite im Stapel, Reihenfolge wie bisher
        (0 Schublade, 1 Feld, 2 Wand, 3 Einsatz, 4 Werkzeug Wand)."""
        insp = Inspektor()
        self.inspektor = insp
        self.label_titel = QLabel(tx("schublade.titel.schublade"))
        self.label_titel.setProperty("rolle", "ueberschrift")
        self.label_titel.setWordWrap(True)
        insp.hinzufuegen(self.label_titel)
        self.seiten = SeitenStapel()
        self.seiten.addWidget(self._schubladenseite())
        self.seiten.addWidget(self._feldseite())
        self.seiten.addWidget(self._wandseite())
        self.seiten.addWidget(self._einsatzseite())
        self.seiten.addWidget(self._wandwerkzeugseite())
        insp.hinzufuegen(self.seiten)
        return insp

    def _schubladenseite(self) -> QWidget:
        """Seite 0: Block Schublade (Ort, Schrank, Nummer nur lesend, Innenmaß), Gruppe Grundplatte (Variante, Spiel,
        Magnet- und Schraubenzeilen, Kacheln) und Gruppe Stückliste (Text, Chips, Knopf)."""
        seite = Seite()
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        self.label_ort, self.label_schrank, self.label_nummer = self._wert(), self._wert(), self._wert()
        for text, label in ((tx("schublade.schublade.ort"), self.label_ort),
                            (tx("schublade.schublade.schrank"), self.label_schrank),
                            (tx("schublade.schublade.nummer"), self.label_nummer)):
            spalte.addWidget(feldzeile(text, label))
        tipp = QLabel(tx("schublade.schublade.platz_tipp"))
        tipp.setProperty("rolle", "gedaempft")
        tipp.setWordWrap(True)
        spalte.addWidget(tipp)
        spalte.addWidget(self._hell(tx("schublade.schublade.innenmass")))
        # je Maß eine Zeile: nebeneinander (Entwurf) reichten die 380 px nicht für „2000,0“ bzw. „leer“ (Block 123)
        self.felder_mass: dict[str, QDoubleSpinBox] = {}
        for schluessel, kurz, zugang, tipp in (
                ("breite", tx("schublade.schublade.breite"), tx("schublade.schublade.breite_zugang"),
                 tx("schublade.schublade.breite_tipp")),
                ("tiefe", tx("schublade.schublade.tiefe"), tx("schublade.schublade.tiefe_zugang"),
                 tx("schublade.schublade.tiefe_tipp")),
                ("hoehe", tx("schublade.schublade.hoehe"), tx("schublade.schublade.hoehe_zugang"),
                 tx("schublade.schublade.hoehe_tipp"))):
            f = QDoubleSpinBox()
            f.setRange(0.0, 2000.0)
            f.setDecimals(1)
            f.setSingleStep(1.0)
            f.setSpecialValueText(tx("schublade.schublade.leer"))
            f.setKeyboardTracking(False)
            f.setAccessibleName(zugang)
            f.setToolTip(tipp)
            f.editingFinished.connect(self._mass_fertig)
            self.felder_mass[schluessel] = f
            spalte.addWidget(feldzeile(kurz, f, breite=110))     # bündig mit der Gruppe Grundplatte
        self.label_schublade_info = self._wert()
        spalte.addWidget(self.label_schublade_info)

        self.gruppe_grundplatte = Gruppe(tx("schublade.grundplatte.titel"), aufgeklappt=True,
                                         schluessel="schublade.grundplatte")
        g = self.gruppe_grundplatte.inhalt_layout
        self.wahl_variante = QComboBox()
        self.wahl_variante.setAccessibleName(tx("schublade.grundplatte.variante_zugang"))
        self.wahl_variante.setToolTip(tx("schublade.grundplatte.variante_tipp"))
        for v in gm.VARIANTEN:
            self.wahl_variante.addItem(VARIANTE_NAMEN[v], v)
        self.wahl_variante.activated.connect(lambda _i: self._grundplatte_fertig())
        g.addWidget(feldzeile(tx("schublade.grundplatte.variante"), self.wahl_variante, breite=110))

        def feld(name: str, tipp: str, lo: float, hi: float, schritt: float = 0.1) -> QDoubleSpinBox:
            f = QDoubleSpinBox()
            f.setRange(lo, hi)
            f.setDecimals(1)
            f.setSingleStep(schritt)
            f.setSuffix(" mm")
            f.setKeyboardTracking(False)
            f.setAccessibleName(name)
            f.setToolTip(tipp)
            f.editingFinished.connect(self._grundplatte_fertig)
            return f
        self.feld_spiel = feld(tx("schublade.grundplatte.spiel"), tx("schublade.grundplatte.spiel_tipp"), 0.0,
                               sp.SPIEL_MAX_MM)
        # Spiel zur Wand, Magnet- und Schraubenmaße nur im Expertenmodus (Block 144); die Werte gelten weiter
        self.zeile_spiel = feldzeile(tx("schublade.grundplatte.spiel"), self.feld_spiel, breite=110)
        g.addWidget(self.zeile_spiel)
        nur_experte(self.zeile_spiel, abweichend=lambda: self.plan is not None
                    and abs(self.plan.spiel_mm - sp.WANDSPIEL_MM) > 1e-6)
        self.feld_magnet_d = feld(tx("schublade.grundplatte.magnet_d"), tx("schublade.grundplatte.magnet_d_tipp"),
                                  1.0, 20.0)
        self.feld_magnet_t = feld(tx("schublade.grundplatte.magnet_t"), tx("schublade.grundplatte.magnet_t_tipp"),
                                  0.5, 10.0)
        self.feld_schraube_d = feld(tx("schublade.grundplatte.schraube_d"),
                                    tx("schublade.grundplatte.schraube_d_tipp"), 1.0, 10.0)
        self.feld_senkung_d = feld(tx("schublade.grundplatte.senkung_d"), tx("schublade.grundplatte.senkung_d_tipp"),
                                   1.0, 20.0)
        self.label_magnet = self._hell(tx("schublade.grundplatte.magnet"))
        self.label_schraube = self._hell(tx("schublade.grundplatte.schraube"))
        self.zeile_magnet, self.zeile_schraube = QWidget(), QWidget()
        for zeile_w, felder in ((self.zeile_magnet, (self.feld_magnet_d, self.feld_magnet_t)),
                                (self.zeile_schraube, (self.feld_schraube_d, self.feld_senkung_d))):
            z = QHBoxLayout(zeile_w)
            z.setContentsMargins(0, 0, 0, 0)
            z.setSpacing(6)
            for f in felder:
                z.addWidget(f, 1)
        def _abweichend(variante: str, felder) -> bool:
            if self.plan is None or self.plan.grundplatte.variante != variante:
                return False
            gp, vorgabe = self.plan.grundplatte, gm.Grundplatte()
            return any(abs(getattr(gp, f) - getattr(vorgabe, f)) > 1e-6 for f in felder)
        self.zeilen_loecher_experte = []
        for label, zeile_w, variante, felder in (
                (self.label_magnet, self.zeile_magnet, gm.MAGNETE, ("magnet_durchmesser_mm", "magnet_tiefe_mm")),
                (self.label_schraube, self.zeile_schraube, gm.SCHRAUBEN,
                 ("schraube_durchmesser_mm", "senkung_durchmesser_mm"))):
            label.setWordWrap(True)
            zeile_aussen = feldzeile(label, zeile_w, breite=110)
            g.addWidget(zeile_aussen)
            nur_experte(zeile_aussen, abweichend=lambda v=variante, f=felder: _abweichend(v, f))
            self.zeilen_loecher_experte.append(zeile_aussen)
        self.label_kacheln = self._wert()
        self.karte_kacheln = QFrame()
        self.karte_kacheln.setObjectName("zeilenkarte")
        k = QVBoxLayout(self.karte_kacheln)
        k.setContentsMargins(12, 10, 12, 10)
        k.addWidget(self.label_kacheln)
        g.addWidget(self.karte_kacheln)
        spalte.addWidget(self.gruppe_grundplatte)

        self.gruppe_stueckliste = Gruppe(tx("schublade.stueckliste.titel"), aufgeklappt=True,
                                         schluessel="schublade.stueckliste")
        s = self.gruppe_stueckliste.inhalt_layout
        self.label_stueckliste = self._wert()
        s.addWidget(self.label_stueckliste)
        self.chips_stueckliste: list[QLabel] = []
        chips = QGridLayout()
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setHorizontalSpacing(6)
        chips.setVerticalSpacing(6)
        for i in range(4):                                  # Kacheln, Einsätze, Magnete, Schrauben (2 × 2)
            c = chip("")
            c.setAlignment(Qt.AlignCenter)
            self.chips_stueckliste.append(c)
            chips.addWidget(c, i // 2, i % 2)
        s.addLayout(chips)
        self.knopf_stueckliste = QPushButton(tx("schublade.stueckliste.anzeigen"))
        self.knopf_stueckliste.setToolTip(tx("schublade.stueckliste.anzeigen_tipp"))
        self.knopf_stueckliste.clicked.connect(lambda: self.aktion_stueckliste.trigger())
        s.addWidget(self.knopf_stueckliste)
        spalte.addWidget(self.gruppe_stueckliste)
        return seite

    def _feldseite(self) -> QWidget:
        seite = Seite()
        r = self._raster()
        r.setContentsMargins(0, 0, 0, 0)
        seite.setLayout(r)
        self.wahl_art = QComboBox()
        self.wahl_art.setAccessibleName(tx("schublade.feld.art_zugang"))
        for art in sp.ARTEN:
            self.wahl_art.addItem(ART_NAMEN[art], art)
        self.wahl_art.activated.connect(lambda _i: self._feld_art_gewaehlt())
        self.wahl_ausrichtung: dict[str, QComboBox] = {}
        r.addWidget(self._hell(tx("schublade.feld.art")), 0, 0)
        r.addWidget(self.wahl_art, 0, 1)
        for zeile, achse, text in ((1, sp.X, tx("schublade.feld.raster_x")), (2, sp.Y, tx("schublade.feld.raster_y"))):
            wahl = QComboBox()
            wahl.setAccessibleName(text)
            for wo in (sp.ANFANG, sp.MITTIG, sp.ENDE):
                wahl.addItem(AUSRICHTUNG_NAMEN[achse][wo], wo)
            wahl.activated.connect(lambda _i, a=achse: self._ausrichtung_gewaehlt(a))
            self.wahl_ausrichtung[achse] = wahl
            # Raster links–rechts und vorne–hinten nur im Expertenmodus (Block 144)
            for spalte_, w in ((0, huelle(self._hell(text))), (1, huelle(wahl))):
                r.addWidget(w, zeile, spalte_)
                nur_experte(w)
        self.label_feld_groesse, self.label_feld_einheiten, self.label_teilzellen = (
            self._wert(), self._wert(), self._wert())
        self.label_feld_frei = self._wert()
        for zeile, (text, label) in enumerate(((tx("schublade.feld.groesse"), self.label_feld_groesse),
                                               (tx("schublade.feld.einheiten"), self.label_feld_einheiten),
                                               (tx("schublade.feld.teilzellen"), self.label_teilzellen),
                                               (tx("schublade.feld.frei"), self.label_feld_frei)), start=3):
            r.addWidget(self._hell(text), zeile, 0, Qt.AlignTop)
            r.addWidget(label, zeile, 1)
        self.label_feld_tipp = QLabel("")
        self.label_feld_tipp.setProperty("rolle", "gedaempft")
        self.label_feld_tipp.setWordWrap(True)
        r.addWidget(self.label_feld_tipp, 7, 0, 1, 2)
        # einfacher Modus (Block 144): Raster nicht wie Standard (mittig) ausgerichtet → Link in den Expertenmodus
        self.label_feld_experte = ExpertenLink(tx("schublade.feld.experte"), tx("schublade.feld.experte_tipp"))
        r.addWidget(self.label_feld_experte, 8, 0, 1, 2)
        self.label_feld_experte.setVisible(False)
        self._feld_lage: sp.FeldLage | None = None
        experten_melder().umgeschaltet.connect(lambda _an: self._feld_experte())
        return seite

    def _feld_experte(self) -> None:
        """Zeile „● angepasst“ auf der Seite Feld: im einfachen Modus, wenn das Raster in einer Richtung nicht wie
        der Standard mittig ausgerichtet ist (`Feld.ausrichtung`)."""
        if not shiboken6.isValid(self) or not hasattr(self, "label_feld_experte"):
            return
        lage = self._feld_lage
        abweichend = lage is not None and any(lage.feld.ausrichtung.get(a, sp.MITTIG) != sp.MITTIG
                                              for a in (sp.X, sp.Y))
        self.label_feld_experte.setVisible(abweichend and not expertenmodus_aktiv())

    def _wandwerkzeugseite(self) -> QWidget:
        """Seite 4: Werkzeug „Wand“, die Symbolknöpfe „Senkrecht“ und „Waagrecht“ (Block 99)."""
        seite = Seite()
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        zeile = QHBoxLayout()
        zeile.setSpacing(6)
        self.knoepfe_wand: dict[str, QToolButton] = {}
        for achse in (sp.X, sp.Y):
            knopf = QToolButton()
            knopf.setCheckable(True)
            knopf.setIcon(symbol(WAND_SYMBOLE[achse], groesse=28))
            knopf.setIconSize(QSize(28, 28))
            knopf.setText(WAND_KURZ[achse])
            knopf.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            knopf.setToolTip(WAND_KNOPF_TIPPS[achse])     # kurz; die Schritte zeigt label_wand_hinweis
            knopf.setAccessibleName(WAND_KURZ[achse])
            knopf.setMinimumHeight(64)
            knopf.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            knopf.clicked.connect(lambda _an=False, a=achse: self.wand_achse_waehlen(a))
            self.knoepfe_wand[achse] = knopf
            zeile.addWidget(knopf, 1)
        spalte.addLayout(zeile)
        self.label_wand_hinweis = QLabel("")
        self.label_wand_hinweis.setProperty("rolle", "gedaempft")
        self.label_wand_hinweis.setWordWrap(True)
        spalte.addWidget(self.label_wand_hinweis)
        return seite

    def _wandseite(self) -> QWidget:
        seite = Seite()
        r = self._raster()
        r.setContentsMargins(0, 0, 0, 0)
        seite.setLayout(r)
        self.label_wand_richtung = self._wert()
        r.addWidget(self._hell(tx("schublade.wand.verlauf")), 0, 0)
        r.addWidget(self.label_wand_richtung, 0, 1)
        self.label_wand_lage = self._hell(tx("schublade.wand.abstand"))
        self.feld_wand = QDoubleSpinBox()
        self.feld_wand.setAccessibleName(tx("schublade.wand.lage_zugang"))
        self.feld_wand.setDecimals(1)
        self.feld_wand.setSingleStep(1.0)
        self.feld_wand.setSuffix(" mm")
        self.feld_wand.setKeyboardTracking(False)
        self.feld_wand.editingFinished.connect(self._wand_feld_fertig)
        r.addWidget(self.label_wand_lage, 1, 0)
        r.addWidget(self.feld_wand, 1, 1)
        self.label_wand_seiten = self._wert()
        r.addWidget(self._hell(tx("schublade.wand.felder")), 2, 0, Qt.AlignTop)
        r.addWidget(self.label_wand_seiten, 2, 1)
        self.knopf_wand_entfernen = QPushButton(tx("schublade.wand.entfernen"))
        self.knopf_wand_entfernen.setToolTip(tx("schublade.wand.entfernen_tipp"))
        self.knopf_wand_entfernen.clicked.connect(lambda: self.aktion_wand_entfernen.trigger())
        r.addWidget(self.knopf_wand_entfernen, 3, 0, 1, 2)
        return seite

    def _einsatzseite(self) -> QWidget:
        seite = Seite()
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        r = self._raster()
        (self.label_e_groesse, self.label_e_hoehe, self.label_e_drehung, self.label_e_lage, self.label_e_zahl,
         self.label_e_ueberstand, self.label_e_restmass) = (self._wert(), self._wert(), self._wert(), self._wert(),
                                                            self._wert(), self._wert(), self._wert())
        self.label_e_ueberstand.setWordWrap(True)
        self.label_e_lage.setWordWrap(True)        # Restmaß: je Seite eine Zeile, ohne Umbruch (feste Höhe)
        self.label_e_restmass_titel = self._hell(tx("schublade.einsatz.restmass"))
        self.label_e_restmass_titel.setToolTip(tx("schublade.einsatz.restmass_tipp"))
        for zeile, (text, label) in enumerate(((tx("schublade.einsatz.groesse"), self.label_e_groesse),
                                               (tx("schublade.einsatz.hoehe"), self.label_e_hoehe),
                                               (tx("schublade.einsatz.drehung"), self.label_e_drehung),
                                               (tx("schublade.einsatz.lage"), self.label_e_lage),
                                               (tx("schublade.einsatz.anzahl"), self.label_e_zahl),
                                               (tx("schublade.einsatz.ueberstand"), self.label_e_ueberstand))):
            r.addWidget(self._hell(text), zeile, 0, Qt.AlignTop)
            r.addWidget(label, zeile, 1)
        r.addWidget(self.label_e_restmass_titel, 6, 0, Qt.AlignTop)
        r.addWidget(self.label_e_restmass, 6, 1)
        spalte.addLayout(r)
        self.label_e_befunde = QLabel("")
        self.label_e_befunde.setProperty("rolle", "fehler")
        self.label_e_befunde.setWordWrap(True)
        spalte.addWidget(self.label_e_befunde)
        self.knopf_drehen = QPushButton(tx("schublade.einsatz.drehen"))
        self.knopf_drehen.setToolTip(tx("schublade.einsatz.drehen_tipp"))
        self.knopf_drehen.clicked.connect(lambda: self.aktion_drehen.trigger())
        self.knopf_designer = QPushButton(tx("schublade.einsatz.designer"))
        self.knopf_designer.setToolTip(tx("schublade.einsatz.designer_tipp"))
        self.knopf_designer.clicked.connect(lambda: self.aktion_designer.trigger())
        self.knopf_ueberstand = QPushButton(tx("schublade.einsatz.ueberstand_vorschlagen"))
        self.knopf_ueberstand.setToolTip(tx("schublade.einsatz.ueberstand_tipp"))
        self.knopf_ueberstand.clicked.connect(lambda: self.aktion_ueberstand.trigger())
        self.knopf_raeumen = QPushButton(tx("schublade.einsatz.raeumen"))
        self.knopf_raeumen.setToolTip(tx("schublade.einsatz.raeumen_tipp"))
        self.knopf_raeumen.clicked.connect(lambda: self.aktion_raeumen.trigger())
        self.knopf_heraus = QPushButton(tx("schublade.einsatz.heraus"))
        self.knopf_heraus.setToolTip(tx("schublade.einsatz.heraus_tipp"))
        self.knopf_heraus.clicked.connect(lambda: self.aktion_heraus.trigger())
        # „Überstand vorschlagen …“ nur im Expertenmodus (Block 144), Knopf in einem Behälter
        self.zeile_ueberstand = huelle(self.knopf_ueberstand)
        nur_experte(self.zeile_ueberstand)
        for knopf in (self.knopf_drehen, self.knopf_designer, self.zeile_ueberstand, self.knopf_raeumen,
                      self.knopf_heraus):
            spalte.addWidget(knopf)
        return seite

    def _aktionen(self) -> None:
        def aktion(text: str, taste, wirkung) -> QAction:
            a = QAction(text, self)
            a.setShortcut(QKeySequence(taste))
            a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
            a.triggered.connect(lambda _=False: wirkung())
            self.sicht.addAction(a)
            return a
        for art, taste in TASTEN.items():
            aktion(art, taste, lambda a=art: self.werkzeug_setzen(a, melden=True))
        self.aktion_entfernen = aktion(tx("schublade.menue.entfernen"), QKeySequence.Delete, lambda: self.entfernen())
        self.aktion_drehen = aktion(menue_drehen(), "R", lambda: self.drehen())
        aktion(tx("schublade.menue.abbrechen"), "Esc", self._esc)
        self.aktion_speichern = QAction(tx("schublade.leiste.speichern"), self)
        self.aktion_speichern.setShortcut(QKeySequence.Save)
        self.aktion_speichern.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.aktion_speichern.triggered.connect(lambda _=False: self.speichern())
        self.addAction(self.aktion_speichern)
        # Aktionen der Knöpfe und des Rechtsklickmenüs (S88). Entf steht als Kürzel daneben; ausgelöst wird die
        # Taste über `aktion_entfernen`, das je nach Auswahl räumt, herausnimmt oder die Wand entfernt.
        entf = QKeySequence(QKeySequence.Delete)
        self.aktion_designer = km.aktion(self, tx("schublade.einsatz.designer"), lambda: self.im_designer_oeffnen())
        self.aktion_ueberstand = km.aktion(self, tx("schublade.einsatz.ueberstand_vorschlagen"),
                                           lambda: self.ueberstand_vorschlagen())
        nur_experte(self.aktion_ueberstand)         # Block 144
        self.aktion_raeumen = km.aktion(self, tx("schublade.einsatz.raeumen"), lambda: self.entfernen(), entf)
        self.aktion_heraus = km.aktion(self, tx("schublade.einsatz.heraus"), lambda: self.herausnehmen())
        self.aktion_drucken_hier = km.aktion(self, tx("schublade.menue.drucken"), lambda: self._menue_punkt is not None
                                             and self.drucken_an(*self._menue_punkt))
        self.aktion_wand_entfernen = km.aktion(self, tx("schublade.wand.entfernen"), lambda: self.wand_entfernen(),
                                               entf)
        self.aktion_wand_lage = km.aktion(self, tx("schublade.menue.wand_lage"),
                                          lambda: self._gewaehlte_wand() is not None
                                          and self.genaues_mass(self._gewaehlte_wand()))
        self.aktion_feld_art: dict[str, QAction] = {}
        for art in sp.ARTEN:
            a = km.aktion(self, tx("schublade.menue.feld_art", art=ART_NAMEN[art]),
                          lambda art=art: self._gewaehltes_feld() is not None
                          and self.feld_art_setzen(self._gewaehltes_feld(), art))
            a.setCheckable(True)
            self.aktion_feld_art[art] = a
        self.aktion_ausrichtung: dict[tuple[str, str], QAction] = {}
        raster_texte = {(sp.X, sp.ANFANG): tx("schublade.menue.raster.x.anfang"),
                        (sp.X, sp.MITTIG): tx("schublade.menue.raster.x.mittig"),
                        (sp.X, sp.ENDE): tx("schublade.menue.raster.x.ende"),
                        (sp.Y, sp.ANFANG): tx("schublade.menue.raster.y.anfang"),
                        (sp.Y, sp.MITTIG): tx("schublade.menue.raster.y.mittig"),
                        (sp.Y, sp.ENDE): tx("schublade.menue.raster.y.ende")}
        for achse in (sp.X, sp.Y):
            for wo in (sp.ANFANG, sp.MITTIG, sp.ENDE):
                text = raster_texte[(achse, wo)]
                a = km.aktion(self, text, lambda achse=achse, wo=wo: self._gewaehltes_feld() is not None
                              and self.ausrichtung_setzen(self._gewaehltes_feld(), achse, wo))
                a.setCheckable(True)
                self.aktion_ausrichtung[(achse, wo)] = a
        self.aktion_buendig_hier = km.aktion(self, tx("schublade.menue.buendig_hier"),
                                             lambda: self._menue_kante is not None
                                             and self.buendig_hier(*self._menue_kante))
        wand_hier = {sp.X: tx("schublade.menue.wand_hier.x"), sp.Y: tx("schublade.menue.wand_hier.y")}
        self.aktion_wand_hier = {achse: km.aktion(self, wand_hier[achse],
                                                  lambda achse=achse: self._menue_punkt is not None
                                                  and self.wand_einziehen(achse, *self._menue_punkt))
                                 for achse in (sp.X, sp.Y)}
        self.aktion_grundplatten = km.aktion(self, tx("schublade.menue.grundplatten"),
                                             lambda: self.grundplatten_exportieren())
        self.aktion_druckauftrag = km.aktion(self, tx("schublade.leiste.druckauftrag"),
                                             lambda: self.druckauftrag_erstellen())
        self.aktion_stueckliste = km.aktion(self, tx("schublade.stueckliste.anzeigen"),
                                            lambda: self.stueckliste_anzeigen())
        # Restmaß (Block 146): neuer Einsatz für die Lücke, das Maß als graue Zeile darunter, Restmaße ein und aus
        self.aktion_luecke = km.aktion(self, tx("schublade.menue.luecke"),
                                       lambda: self._menue_restmass is not None
                                       and self.luecke_einsatz_anlegen(self._menue_restmass))
        self.aktion_luecke_mass = km.aktion(self, "")
        self.aktion_luecke_mass.setEnabled(False)
        self.aktion_restmasse = km.aktion(self, tx("schublade.menue.restmasse_aus"),
                                          lambda: self.restmasse_zeigen(not self.zeichenstand.restmasse))

    # Laden

    @property
    def ordner(self):
        return self.ablage.schubladen if self.ablage is not None else None

    @property
    def kennung(self) -> str | None:
        return self.schublade.kennung if self.schublade is not None else None

    def laden(self, ablage: ab.Ablage | None = None) -> None:
        """Ordner Schubladen und Einsätze lesen (beim Zeigen des Bereichs). Ohne ungespeicherte Änderungen kommt
        die offene Schublade frisch aus der Datei, damit Änderungen aus dem Reiter Schubladen gelten."""
        if ablage is not None and ablage != self.ablage:
            self.ablage = ablage
            self._schliessen()
            self.einsatzbilder.leeren()
        self.bestand = sb.lesen(self.ordner)
        self.einsaetze = ab.einsaetze(self.ablage) if self.ablage is not None else ab.Verzeichnis([], [])
        self.einsaetze_geaendert()
        if self.schublade is not None and not self.geaendert:
            s = self.bestand.finden(self.schublade.kennung)
            if s is None:
                self._schliessen()
            elif s != self.schublade:
                self._uebernehmen(s)
        self._anzeigen()

    def farben_neu(self) -> None:
        """Farbmodus gewechselt (Block 120): Vorschaubilder der Einsätze neu, Plan neu zeichnen."""
        self.einsaetze_geaendert()

    def einsaetze_geaendert(self, *_args) -> None:
        """Größe, Höhe und Vorschaubild der Einsätze neu bestimmen (nach dem Einlesen und wenn sich die Bibliothek
        ändert, denn die Höhe hängt bei automatischer Höhe an den Werkzeugen)."""
        self._groessen.clear()
        self._hoehen_einheiten.clear()
        self._bilder.clear()
        self.einsatzbilder.bibliothek_geaendert()
        self.einsatzliste.viewport().update()              # kleine Bilder neu (S97)
        self._einsatz_infos.clear()
        self.sicht.viewport().update()

    def ablage_wechseln(self, ablage: ab.Ablage) -> bool:
        """Anderer Hauptordner (S66): vorher speichern oder verwerfen."""
        if not self.verlassen_ok():
            return False
        self.ablage = ablage
        self._schliessen()
        if self.isVisible():
            self.laden()
        return True

    def _schliessen(self) -> None:
        self.schublade = None
        self.plan = None
        self._gespeichert = None
        self.zeichenstand = Zeichenstand()
        self.verlauf.leeren()
        self.verlauf_geaendert.emit()

    def _uebernehmen(self, s: sb.Schublade) -> None:
        """Schublade aus der Datei als gespeicherten Stand übernehmen."""
        self.schublade = copy.deepcopy(s)
        self.plan = sp.plan_fuer(self.schublade)
        self._gespeichert = self._stand()
        self.zeichenstand = Zeichenstand()
        self._ziehen = None
        self._live = None
        self._live_schublade = None
        self._liste_zug = None
        self.verlauf.leeren()
        self.verlauf_geaendert.emit()
        self._einpassen()

    def oeffnen(self, kennung: str) -> bool:
        """Schublade öffnen; bei ungespeicherten Änderungen an einer anderen erst fragen."""
        if self.ablage is None:
            return False
        if kennung == self.kennung:
            self._anzeigen()
            return True
        if not self.verlassen_ok():
            self._anzeigen()
            return False
        self.bestand = sb.lesen(self.ordner)
        s = self.bestand.finden(kennung)
        if s is None:
            self._melden(tx("schublade.meldung.schublade_fehlt"))
            self._anzeigen()
            return False
        schritt("Schublade", f"öffnen {kennung}")
        self._uebernehmen(s)
        self._anzeigen()
        self._melden_live(tx("schublade.meldung.geoeffnet", schublade=self.bestand.anzeige(s)))
        return True

    def _schublade_gewaehlt(self, index: int) -> None:
        kennung = self.wahl_schublade.itemData(index)
        if kennung and not self.oeffnen(kennung):
            self._wahl_fuellen()

    # Stand und Verlauf

    def _stand(self) -> dict | None:
        if self.schublade is None:
            return None
        return {"innenmass": self.schublade.innenmass.nach_json(),
                "plan": self.plan.nach_json() if self.plan is not None else self.schublade.extra.get(sp.SCHLUESSEL),
                "einsaetze": [p.nach_json() for p in self.schublade.einsaetze]}

    def _stand_setzen(self, stand: dict) -> None:
        self.schublade.innenmass = sb.Innenmass.aus_json(stand["innenmass"])
        self.schublade.einsaetze = [sb.Posten.aus_json(d) for d in stand["einsaetze"]]
        if stand["plan"] is None:
            self.schublade.extra.pop(sp.SCHLUESSEL, None)
        else:
            self.schublade.extra[sp.SCHLUESSEL] = copy.deepcopy(stand["plan"])
        nur_lesen = self.plan is not None and self.plan.nur_lesen
        self.plan = sp.plan_fuer(self.schublade)
        if self.plan is not None and nur_lesen:
            self.plan.nur_lesen = True
        self._auswahl_pruefen()
        self._anzeigen()

    @property
    def geaendert(self) -> bool:
        return self.schublade is not None and self._stand() != self._gespeichert

    def _aendern(self, name: str, wirkung: Callable[[], object], kennung: object = None) -> bool:
        """Änderung als ein Schritt (Stand vorher und nachher). ValueError aus `wirkung` ist eine Meldung."""
        if self.schublade is None:
            return False
        vorher = self._stand()
        try:
            wirkung()
        except ValueError as fehler:
            self._stand_setzen(vorher)
            self._melden(str(fehler))
            return False
        nachher = self._stand()
        if vorher == nachher:
            self._anzeigen()
            return False
        schritt("Schublade", name)
        self.verlauf.merken(Schritt(name, lambda: self._stand_setzen(vorher), lambda: self._stand_setzen(nachher),
                                    kennung))
        self.verlauf_geaendert.emit()
        self._auswahl_pruefen()
        self._anzeigen()
        return True

    def rueckgaengig(self) -> Schritt | None:
        return self._schritt(self.verlauf.rueckgaengig,
                             lambda name: tx("schublade.meldung.rueckgaengig", schritt=name),
                             lambda: tx("schublade.meldung.nichts_rueckgaengig"))

    def wiederholen(self) -> Schritt | None:
        return self._schritt(self.verlauf.wiederholen,
                             lambda name: tx("schublade.meldung.wiederholt", schritt=name),
                             lambda: tx("schublade.meldung.nichts_wiederholen"))

    def _schritt(self, ausfuehren, gemacht: Callable[[str], str], nichts: Callable[[], str]) -> Schritt | None:
        s = ausfuehren()
        self.verlauf_geaendert.emit()
        self._melden(nichts() if s is None else gemacht(s.name))
        return s

    def _modus_status(self) -> str:
        """Bedienschritte des gewählten Werkzeugs für die Statuszeile (Block 126, UI14)."""
        return tx(f"schublade.modus_status.{self.werkzeug}")

    def _melden(self, text: str) -> None:
        """Meldung in die Statuszeile; leer heißt: die Schritte des Werkzeugs."""
        if not text:
            text = self._modus_status()
        self._modus_text_steht = text == self._modus_status()
        self.letzte_meldung = text
        self.meldung.emit(text)

    def _melden_live(self, text: str) -> None:
        """Meldung aus dem laufenden Bedienen (Öffnen, Etikett nach dem Ziehen, Grund im Werkzeug „Wand“). Steht
        nach LIVE_MS noch dieselbe Meldung, kommen die Schritte des Werkzeugs zurück, wie im Einsatz nach dem
        Überfahren eines Fachs."""
        self._melden(text)
        QTimer.singleShot(LIVE_MS, self, lambda t=text: self._live_zurueck(t))

    def _live_zurueck(self, text: str) -> None:
        if self.letzte_meldung == text and not self._modus_text_steht:
            self._melden("")

    # Speichern und Rückfrage

    def speichern(self) -> bool:
        """Innenmaß, Plan und die Einsätze samt Plätzen in die Datei der Schublade; die Datei wird frisch gelesen,
        alles andere bleibt (Bemerkung, lose Werkzeuge, unbekannte Felder)."""
        if self.schublade is None or self.ablage is None:
            return False
        if self.plan is not None and self.plan.nur_lesen:
            self._melden(tx("schublade.meldung.nicht_gespeichert_neuer"))
            return False
        alt = sb.lesen(self.ordner)
        vorhanden = alt.finden(self.schublade.kennung)
        if vorhanden is None:
            self._melden(tx("schublade.meldung.nicht_gespeichert_fehlt"))
            return False
        neu = alt.kopie()
        s = sb.Schublade.aus_json(vorhanden.nach_json())
        s.kennung = vorhanden.kennung
        s.innenmass = copy.deepcopy(self.schublade.innenmass)
        s.einsaetze = copy.deepcopy(self.schublade.einsaetze)
        if self.plan is not None:
            sp.plan_setzen(s, self.plan)
        try:
            neu.ersetzen(s)
            sb.aenderung(self.ordner, alt, neu).anwenden()
        except (ValueError, OSError) as fehler:
            self._melden(tx("schublade.meldung.speichern_fehler", fehler=fehler))
            return False
        self.bestand = neu
        self.schublade = copy.deepcopy(neu.finden(s.kennung))
        self._gespeichert = self._stand()
        self._anzeigen()
        self._melden(tx("schublade.meldung.gespeichert", schublade=neu.anzeige(s)))
        self.gespeichert.emit(s.kennung)
        return True

    def verwerfen(self) -> None:
        """Zurück zum gespeicherten Stand aus der Datei."""
        if self.schublade is None:
            return
        s = sb.lesen(self.ordner).finden(self.schublade.kennung) if self.ablage is not None else None
        if s is None:
            self._schliessen()
        else:
            self._uebernehmen(s)
        self._anzeigen()

    def verlassen_ok(self) -> bool:
        """Vor Schubladen-, Bereichs- oder Ordnerwechsel und beim Schließen: ungespeicherte Änderungen speichern
        oder verwerfen; False bei Abbrechen (oder wenn das Speichern scheitert)."""
        return self.verlassen_ausfuehren(self.verlassen_antwort())

    def verlassen_antwort(self) -> str:
        """Nur fragen, noch nichts tun (Block 102b: das Hauptfenster holt beim Schließen erst alle Antworten ein):
        "ok" ohne Änderungen, sonst "speichern", "verwerfen" oder "abbrechen"."""
        if not self.geaendert:
            return "ok"
        name = (self.bestand.anzeige(self.schublade) if self.bestand.finden(self.schublade.kennung)
                else tx("schublade.name_ohne_platz"))
        return self.frage(tx("schublade.rueckfrage.ungespeichert_titel"),
                          tx("schublade.rueckfrage.ungespeichert", schublade=name))

    def verlassen_ausfuehren(self, antwort: str) -> bool:
        """Antwort aus `verlassen_antwort` umsetzen; False bei Abbrechen oder wenn das Speichern scheitert."""
        if antwort == "speichern":
            return self.speichern()
        if antwort == "verwerfen":
            self.verwerfen()
            return True
        return antwort == "ok"

    def _frage_dialog(self, titel: str, text: str) -> str:
        box = QMessageBox(QMessageBox.Question, titel, text, parent=self)
        speichern = box.addButton(tx("schublade.rueckfrage.speichern"), QMessageBox.AcceptRole)
        verwerfen = box.addButton(tx("schublade.rueckfrage.verwerfen"), QMessageBox.DestructiveRole)
        abbrechen = box.addButton(tx("schublade.rueckfrage.abbrechen"), QMessageBox.RejectRole)
        box.setDefaultButton(speichern)
        box.setEscapeButton(abbrechen)
        box.exec()
        return {speichern: "speichern", verwerfen: "verwerfen"}.get(box.clickedButton(), "abbrechen")

    def _ja_dialog(self, titel: str, text: str) -> bool:
        return QMessageBox.question(self, titel, text) == QMessageBox.Yes

    def _wert_dialog(self, titel: str, text: str, wert: float, lo: float, hi: float) -> float | None:
        neu, ok = QInputDialog.getDouble(self, titel, text, wert, lo, hi, 1)
        return neu if ok else None

    # Änderungen

    def innenmass_setzen(self, breite: float | None, tiefe: float | None, hoehe: float | None) -> bool:
        """Innenmaß in mm, 0 oder None leer. Wände, die nicht mehr passen, fallen weg."""
        def wirkung() -> None:
            alt_plan = self.plan.nach_json() if self.plan is not None else self.schublade.extra.get(sp.SCHLUESSEL)
            self.schublade.innenmass = sb.Innenmass(*(w if w else None for w in (breite, tiefe, hoehe)))
            if alt_plan is not None:
                self.schublade.extra[sp.SCHLUESSEL] = alt_plan
            self.plan = sp.plan_fuer(self.schublade)
        neu_eingepasst = self.plan is None
        ok = self._aendern(tx("schublade.schritt.innenmass"), wirkung)
        if ok and (neu_eingepasst or self.plan is not None):
            self._einpassen()
            if self.plan is not None and self.plan.hinweise:
                self._melden(saetze(*self.plan.hinweise))
        return ok

    def grundplatte_setzen(self, **werte) -> bool:
        """Einstellungen der Grundplatte ändern (Felder von `gridmass.Grundplatte`, dazu `spiel_mm`)."""
        if self.plan is None:
            return False

        def wirkung() -> None:
            if "spiel_mm" in werte:
                self.plan.spiel_setzen(werte["spiel_mm"])
            neu = {k: v for k, v in werte.items() if k != "spiel_mm"}
            if neu.get("variante", gm.SCHLANK) not in gm.VARIANTEN:
                raise ValueError(tx("schublade.meldung.variante_unbekannt", variante=repr(neu["variante"])))
            d = {**self.plan.grundplatte.nach_json(), **neu}
            self.plan.grundplatte = gm.Grundplatte.aus_json(d)
        return self._aendern(tx("schublade.schritt.grundplatte"), wirkung)

    def anzeige_kacheln(self) -> ka.Kachelung | None:
        plan = self.anzeige_plan()
        return ka.kachelung(plan, self.druckbett) if plan is not None else None

    def druckbett_setzen(self, bett: Druckbett) -> None:
        """Druckbett aus den Optionen (S35): bestimmt die Kacheln."""
        self.druckbett = bett
        self._anzeigen()

    def grundplatten_exportieren(self) -> list[Path]:
        """Format und Ordner abfragen, dann je Kachel eine Datei und die Druckliste schreiben (S44, S45)."""
        if self.plan is None:
            self._melden(tx("schublade.meldung.ohne_mass_keine_grundplatte"))
            return []
        k = ka.kachelung(self.plan, self.druckbett)
        if not k.kacheln:
            self._melden(tx("schublade.kacheln.keine_grundplatte"))
            return []
        vorne = ka.praefix(self.schublade)
        basis = self.ablage.hauptordner / "Grundplatten" if self.ablage is not None else Path.home()
        # Export-Dialog (Block 118): ein Format je Kachel, Ordner wie bisher basis/vorne, Name = Präfix der Dateien
        wahl = gui_exportdialog.export_fragen(
            self, tx("schublade.export.titel"), gui_exportdialog.FORMATE_GRUNDPLATTE, basis / vorne / vorne,
            merk_schluessel=MERK_GRUNDPLATTEN, merker=self.export_merker, ordner_merken=False,
            dateien=gui_exportdialog.grundplatten_dateien(
                lambda w: [ka.dateiname(w.name, kachel, next(iter(w.formate))) for kachel in k.kacheln]))
        if wahl is None or not wahl.formate:
            return []
        ordner, endung, vorne = Path(wahl.ordner), next(iter(wahl.formate)), wahl.name
        try:
            ordner.mkdir(parents=True, exist_ok=True)       # der Dialog legt keinen Ordner an
        except OSError as fehler:
            self._melden(tx("schublade.export.fehlgeschlagen", fehler=fehler))
            return []
        fortschritt = QProgressDialog(tx("schublade.export.rechnet"), tx("schublade.export.abbrechen"), 0,
                                      len(k.kacheln), self)
        fortschritt.setWindowTitle(tx("schublade.export.titel"))
        fortschritt.setWindowModality(Qt.WindowModal)
        fortschritt.setMinimumDuration(500)

        def melden(i: int, n: int) -> bool:
            fortschritt.setValue(i)
            if i < n:
                fortschritt.setLabelText(tx("schublade.export.kachel_rechnet", nummer=i + 1, n=n))
            QApplication.processEvents()
            return not fortschritt.wasCanceled()
        schritt("Schublade", f"Grundplatten exportieren {endung}")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pfade = ka.exportieren(self.plan, self.druckbett, ordner, endung, vorne, melden)
        except Exception as fehler:                    # noqa: BLE001 – Geometriekern meldet vieles
            self._melden(tx("schublade.export.fehlgeschlagen", fehler=fehler))
            return []
        finally:
            QApplication.restoreOverrideCursor()
            fortschritt.close()
        n = len(k.kacheln)
        if len(pfade) <= n and not any(p.suffix == ".csv" for p in pfade):
            self._melden(tx("schublade.export.abgebrochen", fertig=len(pfade), n=n))
            return pfade
        text = tx("schublade.export.fertig", variante=VARIANTE_NAMEN[self.plan.grundplatte.variante],
                  kacheln=ka.kachel_text(k), format=ka.FORMAT_NAMEN[endung], ordner=ordner)
        self._melden(saetze(text, *k.hinweise))
        gui_exportdialog.export_erledigt()             # Spendenhinweis (Block 138)
        return pfade

    # Stückliste und Druckauftrag (S53, S54)

    def stueckliste(self, bett=None) -> st.Stueckliste | None:
        """Stückliste des bearbeiteten Stands (auch ungespeichert); None ohne offene Schublade. `bett`: Kacheln für
        dieses Druckbett statt des Standards (Druckauftrag mit anderem Drucker, Block 71)."""
        if self.schublade is None:
            return None
        return st.erstellen([(self.schublade, self.plan)], bett or self.druckbett, self.einsaetze, self.eintraege_quelle(),
                            self.bestand if self.bestand.finden(self.schublade.kennung) else None,
                            zwischenspeicher=self._einsatz_infos)

    def stueckliste_anzeigen(self) -> list[Path]:
        """Stückliste im Dialog; wählt man dort den Druckauftrag, wird er erstellt."""
        stl = self.stueckliste()
        if stl is None:
            self._melden(tx("schublade.meldung.keine_offen"))
            return []
        if self.stueckliste_anzeige(stl):
            return self.druckauftrag_erstellen(stl)
        return []

    def druckauftrag_erstellen(self, stl: st.Stueckliste | None = None) -> list[Path]:
        """Ordner abfragen, dann Kacheln, Einsätze und Stückliste schreiben (S54)."""
        stl = stl or self.stueckliste()
        if stl is None:
            self._melden(tx("schublade.meldung.keine_offen"))
            return []
        if st.schritte(stl) == 0:
            self._melden(tx("schublade.meldung.nichts_zu_drucken", probleme=saetze(*stl.probleme)))
            return []
        antwort = gd.ausfuehren(self, stl, self.ablage.hauptordner if self.ablage is not None else None,
                                self.eintraege_quelle(), self.druckbett, self.druckauftrag_abfrage,
                                self._standard_drucker(), lambda b: self.stueckliste(b) or stl)
        if antwort is None:
            return []
        ordner, erg = antwort
        self._melden(erg.text(ordner))
        self.auftrag_ergebnis(ordner, erg)
        return erg.pfade

    def _standard_drucker(self):
        return self.optionen_quelle().standard_drucker if self.optionen_quelle else None

    def teilen(self, feld_id: str, achse: str, pos: float) -> str | None:
        """Neue Wand in einem Feld; liefert ihre Kennung."""
        if self.plan is None:
            return None
        ergebnis: list[str] = []
        if not self._aendern(tx("schublade.schritt.wand_einziehen"),
                             lambda: ergebnis.append(self.plan.teilen(feld_id, achse, pos))):
            return None
        self.waehlen(("wand", ergebnis[0]))
        self._melden(tx("schublade.meldung.wand_eingezogen", etikett=sp.etikett(self.plan, ergebnis[0])))
        return ergebnis[0]

    def wand_grund(self, feld_id: str | None, achse: str) -> str | None:
        """Warum die Wand (`achse` X senkrecht, Y waagrecht) im Feld nicht geht; None, wenn sie geht."""
        if self.plan is None or feld_id is None or self.plan.feld(feld_id) is None:
            return tx("schublade.wand.grund.kein_feld")
        if self.plan.nur_lesen:
            return tx("schublade.wand.grund.nur_lesen")
        lo, hi = self.plan.feld(feld_id).rechteck.spanne(achse)
        if hi - lo < 2 * self.plan.min_feld_mm - 1e-6:
            werte = {"mm": mm(self.plan.min_feld_mm), "feld_mm": mm(2 * self.plan.min_feld_mm)}
            if achse == sp.X:
                return tx("schublade.wand.grund.zu_schmal_x", **werte)
            return tx("schublade.wand.grund.zu_schmal_y", **werte)
        return None

    def wand_lage(self, feld_id: str, achse: str, x: float, y: float, alt: bool = False) -> tuple[float, bool]:
        """Lage der neuen Wand aus der Mausstelle: gerastet auf die Teilungs-Rastpunkte des Felds (Fang FANG_PX,
        Alt: ganze mm), von beiden Kanten mindestens `min_feld_mm` entfernt. Liefert (Lage, gerastet?)."""
        punkte = sp.teilungs_rastpunkte(self.plan, feld_id, achse)
        pos, _treffer = sp.rasten(x if achse == sp.X else y, punkte, self._fang(FANG_PX), alt)
        lo, hi = self.plan.feld(feld_id).rechteck.spanne(achse)
        grenze = self.plan.min_feld_mm
        pos = sp.runden(min(max(pos, lo + grenze), hi - grenze))
        return pos, any(abs(p.pos - pos) < 0.05 for p in punkte)

    def wand_einziehen(self, achse: str, x: float, y: float, alt: bool = False) -> str | None:
        """Wand `achse` (X senkrecht, Y waagrecht) in das Feld unter dem Punkt, gerastet wie beim Verschieben. Geht
        es nicht, steht der Grund in der Statuszeile und das Werkzeug bleibt. Sonst ist das Werkzeug abgewählt und
        die neue Wand gewählt; ein Schritt für Rückgängig. Liefert die Kennung der neuen Wand."""
        lage = self.plan.feld_an(x, y) if self.plan is not None else None
        if lage is None:
            self._melden_live(tx("schublade.meldung.in_feld_klicken"))
            return None
        grund = self.wand_grund(lage.id, achse)
        if grund is not None:
            self._melden_live(tx("schublade.meldung.keine_wand_x", grund=grund) if achse == sp.X
                              else tx("schublade.meldung.keine_wand_y", grund=grund))
            return None
        pos, _gerastet = self.wand_lage(lage.id, achse, x, y, alt)
        self.werkzeug_setzen(AUSWAHL)
        return self.teilen(lage.id, achse, pos)

    def wand_achse_waehlen(self, achse: str | None) -> None:
        """Symbolknopf „Senkrecht“ oder „Waagrecht“ des Werkzeugs „Wand“; ein zweiter Klick auf den gedrückten Knopf
        löst ihn wieder."""
        if achse == self.wand_achse:
            achse = None
        self.wand_achse = achse
        for a, knopf in self.knoepfe_wand.items():
            knopf.setChecked(a == achse)
        self.zeichenstand.neue_wand = None
        self.label_wand_hinweis.setText(WAND_TIPPS[achse] if achse is not None else wand_hinweis())
        self.sicht.viewport().update()

    def _wand_hier_freigeben(self, feld_id: str | None) -> None:
        """Menüeinträge „Wand senkrecht/waagrecht hier“ für das Feld an- oder ausschalten, mit Grund im Tooltip."""
        for achse in (sp.X, sp.Y):
            grund = self.wand_grund(feld_id, achse)
            if achse == sp.X:
                tipp = (tx("schublade.menue.wand_hier_tipp.x") if grund is None
                        else tx("schublade.menue.wand_hier_geht_nicht.x", grund=grund))
            else:
                tipp = (tx("schublade.menue.wand_hier_tipp.y") if grund is None
                        else tx("schublade.menue.wand_hier_geht_nicht.y", grund=grund))
            self.aktion_wand_hier[achse].setEnabled(grund is None)
            self.aktion_wand_hier[achse].setToolTip(tipp)

    def wand_setzen(self, wand_id: str, pos: float, name: str | None = None) -> bool:
        """`name`: Name des Schritts für Rückgängig, ohne Angabe „Wand verschieben“."""
        if self.plan is None or self.plan.wand(wand_id) is None:
            return False
        return self._aendern(name or tx("schublade.schritt.wand_verschieben"),
                             lambda: self.plan.wand_setzen(wand_id, pos))

    def wand_entfernen(self, wand_id: str | None = None) -> bool:
        if wand_id is None:
            auswahl = self.zeichenstand.auswahl
            wand_id = auswahl[1] if auswahl and auswahl[0] == "wand" else None
        if self.plan is None or wand_id is None:
            return False
        bleibt: list[str] = []
        if not self._aendern(tx("schublade.schritt.wand_entfernen"),
                             lambda: bleibt.append(self.plan.wand_entfernen(wand_id))):
            return False
        self.waehlen(("feld", bleibt[0]))
        return True

    def feld_art_setzen(self, feld_id: str, art: str) -> bool:
        if self.plan is None:
            return False
        return self._aendern(tx("schublade.schritt.feld_umschalten"), lambda: self.plan.feld_setzen(feld_id, art=art))

    def feld_umschalten(self, feld_id: str) -> bool:
        lage = self.plan.feld(feld_id) if self.plan is not None else None
        if lage is None:
            return False
        neu = sp.FREI if lage.feld.art == sp.GRIDFINITY else sp.GRIDFINITY
        if self.feld_art_setzen(feld_id, neu):
            self._melden_live(tx("schublade.meldung.feld_jetzt", art=ART_NAMEN[neu]))
            return True
        return False

    def ausrichtung_setzen(self, feld_id: str, achse: str, wo: str) -> bool:
        if self.plan is None:
            return False
        return self._aendern(tx("schublade.schritt.ausrichtung"),
                             lambda: self.plan.feld_setzen(feld_id, achse=achse, ausrichtung=wo))

    def buendig_hier(self, feld_id: str, achse: str, wo: str) -> bool:
        """Klick auf eine Kante: Raster dort bündig, ist es das schon, wieder mittig."""
        lage = self.plan.feld(feld_id) if self.plan is not None else None
        if lage is None or lage.feld.art != sp.GRIDFINITY:
            return False
        neu = sp.MITTIG if lage.feld.ausrichtung[achse] == wo else wo
        if self.ausrichtung_setzen(feld_id, achse, neu):
            self._melden_live(tx("schublade.meldung.raster", ausrichtung=AUSRICHTUNG_NAMEN[achse][neu]))
            return True
        return False

    # Einsätze (S51a, S51b)

    def einsatz_name(self, kennung: str) -> str:
        d = self.einsaetze.finden(kennung)
        return str(d.daten.get("name") or d.pfad.stem) if d is not None else kennung

    def groesse(self, kennung: str) -> pz.Groesse | None:
        """Größe und Höhe eines Einsatzes; None, wenn es ihn nicht gibt."""
        if kennung not in self._groessen:
            d = self.einsaetze.finden(kennung)
            self._groessen[kennung] = (None if d is None else pz.Groesse.aus_daten(
                d.daten, sb.einsatz_hoehe_mm(d.daten, self.eintraege_quelle())))
        return self._groessen[kennung]

    def bild(self, kennung: str) -> QImage | None:
        """Vorschaubild neben der JSON des Einsatzes (S74); None ohne Bild. Das PNG hat die Farben des dunklen Modus;
        im hellen Modus wird das Bild statt des PNG aus der JSON gerechnet, aber nur, wenn es ein PNG gibt (Block 120)."""
        if kennung not in self._bilder:
            d = self.einsaetze.finden(kennung)
            pfad = ab.vorschaupfad(d.pfad) if d is not None else None
            da = pfad is not None and pfad.is_file()
            bild = QImage(str(pfad)) if da and not stil.ist_hell() else None
            if da and stil.ist_hell():
                try:
                    from .gui_einsatz import draufsicht_bild
                    bild = draufsicht_bild(em.einsatz_aus_daten(d.daten), self.eintraege_quelle())
                except Exception:                       # noqa: BLE001 – dann ohne Bild wie ohne PNG
                    bild = None
            self._bilder[kennung] = bild if bild is not None and not bild.isNull() else None
        return self._bilder[kennung]

    def anzeige_schublade(self) -> sb.Schublade | None:
        return self._live_schublade if self._live_schublade is not None else self.schublade

    def anzeige_belegung(self) -> list[pz.Belegt]:
        """Was die Draufsicht zeigt, samt dem Einsatz, der gerade gezogen wird."""
        s, plan = self.anzeige_schublade(), self.anzeige_plan()
        if s is None or plan is None:
            return []
        return pz.belegung(s, plan, self.groesse)

    def belegung(self) -> list[pz.Belegt]:
        """Platzierte Einsätze im bearbeiteten Stand (ohne laufendes Ziehen)."""
        if self.schublade is None or self.plan is None:
            return []
        return pz.belegung(self.schublade, self.plan, self.groesse)

    def belegt(self, kennung: str, index: int) -> pz.Belegt | None:
        return next((b for b in self.belegung() if b.schluessel == (kennung, index)), None)

    def zaehlung(self, kennung: str) -> tuple[int, int]:
        """(platziert, Anzahl) eines Einsatzes in der offenen Schublade."""
        if self.schublade is None:
            return 0, 0
        return pz.zaehlung(self.schublade, self.plan, kennung)

    def einsatz_an(self, x: float, y: float) -> tuple[str, int] | None:
        """Platzierter Einsatz unter dem Punkt (der zuletzt gezeichnete zuerst)."""
        for b in reversed(self.belegung()):
            k = b.abdruck.koerper
            if k.x0 <= x <= k.x1 and k.y0 <= y <= k.y1:
                return b.schluessel
        return None

    def _fang_mm(self, alt: bool = False) -> float:
        """Fangbereich flacher Einsätze in mm (Block 146); 0 mit Alt."""
        return 0.0 if alt else self._fang(FANG_PX)

    def ablegen_bei(self, kennung: str, x: float, y: float, drehung: int = 0, alt: bool = False) -> int | None:
        """Einsatz aus der Liste bei (x, y) in mm ablegen, die Mitte an der Maus. Liefert den Index des neuen Platzes;
        None, wenn er hier nicht liegen kann (die Meldung nennt den Grund). Flach mit Fang, außer mit `alt`."""
        if self.schublade is None or self.plan is None:
            return None
        g = self.groesse(kennung)
        if g is None:
            self._melden(tx("schublade.meldung.einsatz_fehlt"))
            return None
        platz, grund = pz.einrasten(self.plan, x, y, g, drehung, belegt=self.belegung(), fang_mm=self._fang_mm(alt))
        if platz is None:
            self._melden(tx("schublade.meldung.nicht_platziert", grund=grund))
            return None
        index: list[int] = []
        if not self._aendern(tx("schublade.schritt.einsatz_platzieren"),
                             lambda: index.append(pz.hinzufuegen(self.schublade, self.plan, kennung, platz))):
            return None
        self.waehlen(("einsatz", kennung, index[0]))
        n, m = self.zaehlung(kennung)
        self._melden(tx("schublade.meldung.platziert", name=self.einsatz_name(kennung), zaehlung=pz.zaehl_text(n, m)))
        return index[0]

    def liste_zug(self, kennung: str, x: float | None, y: float | None) -> None:
        """Einsatz aus der Liste über der Draufsicht (x, y in mm; None: nicht über der Draufsicht). Zeigt, wo er
        einrasten würde."""
        if self.plan is None:
            return
        if self._liste_zug is None or self._liste_zug["kennung"] != kennung:
            self._liste_zug = {"kennung": kennung, "drehung": 0, "lage": None}
        self._liste_zug["lage"] = None if x is None else (x, y)
        self._liste_zug["alt"] = bool(QApplication.keyboardModifiers() & Qt.AltModifier)
        self._geist_zeigen(kennung, self._liste_zug["lage"], self._liste_zug["drehung"],
                           alt=self._liste_zug["alt"])

    def _geist_zeigen(self, kennung: str, lage: tuple[float, float] | None, drehung: int,
                      griff: tuple[float, float] = (0.5, 0.5), index: int | None = None,
                      alt: bool = False) -> pz.Platz | None:
        """Einsatz, der gerade gezogen wird, an der eingerasteten Stelle zeigen (`index` None: neu aus der Liste,
        sonst der verschobene Platz). Liefert den Platz; None, wenn er hier nicht liegen kann. Über einem Feld der
        falschen Art hängt ein roter Rahmen an der Maus (Block 146)."""
        self._live_schublade = None
        self.zeichenstand.geist = None
        self.zeichenstand.fanglinien = []
        self.zeichenstand.fehl = None
        self.etikett = ""
        g = self.groesse(kennung)
        platz = None
        if lage is not None and g is not None:
            platz, grund = pz.einrasten(self.plan, *lage, g, drehung, griff, belegt=self.belegung(),
                                        fang_mm=self._fang_mm(alt), ausser=None if index is None else (kennung, index))
            if platz is None:
                self.etikett = grund
                if pz.falscher_typ(self.plan, *lage, g):
                    b, t = pz.masse_mm(g, drehung)
                    x0, y0 = lage[0] - griff[0] * b, lage[1] - griff[1] * t
                    self.zeichenstand.fehl = (sp.Rechteck(x0, y0, x0 + b, y0 + t), grund)
            else:
                self._live_schublade = copy.deepcopy(self.schublade)
                if index is None:
                    index = pz.hinzufuegen(self._live_schublade, self.plan, kennung, platz)
                else:
                    pz.setzen(self._live_schublade, kennung, index, platz)
                self.zeichenstand.geist = (kennung, index)
                self.etikett = self._geist_text(kennung, index)
                live = pz.belegung(self._live_schublade, self.plan, self.groesse)
                b = next((x for x in live if x.schluessel == (kennung, index)), None)
                self.zeichenstand.fanglinien = pz.fanglinien(b, live) if b is not None else []
        self._status_zeigen()
        self.sicht.viewport().update()
        return platz

    def _geist_text(self, kennung: str, index: int) -> str:
        b = next((x for x in pz.belegung(self._live_schublade, self.plan, self.groesse)
                  if x.schluessel == (kennung, index)), None)
        if b is None:
            return ""
        if b.platz.frei:
            teile = [tx("schublade.status.geist_frei", name=self.einsatz_name(kennung), feld=b.platz.feld.upper(),
                        x=mm(b.platz.mm[0]), y=mm(b.platz.mm[1])), f"{b.platz.drehung}°"]
        else:
            teile = [tx("schublade.status.geist", name=self.einsatz_name(kennung), feld=b.platz.feld.upper(),
                        i=b.platz.i + 1, j=b.platz.j + 1), f"{b.platz.drehung}°"]
        if b.befunde:
            teile.append(pz.befund_text(b))
        return " · ".join(teile)

    def liste_los(self) -> int | None:
        """Ziehen aus der Liste endet: dort ablegen, wo der Einsatz eingerastet ist."""
        z = self._liste_zug
        self.liste_abbrechen()
        if z is None or z["lage"] is None:
            return None
        return self.ablegen_bei(z["kennung"], *z["lage"], z["drehung"], z.get("alt", False))

    def liste_abbrechen(self) -> None:
        self._liste_zug = None
        self._live_schublade = None
        self.zeichenstand.geist = None
        self.zeichenstand.fanglinien = []
        self.zeichenstand.fehl = None
        self.etikett = ""
        self._status_zeigen()
        self.sicht.viewport().update()

    def platz_setzen(self, kennung: str, index: int, platz: pz.Platz, name: str | None = None) -> bool:
        """`name`: Name des Schritts für Rückgängig, ohne Angabe „Einsatz verschieben“."""
        if self.schublade is None:
            return False
        if self._aendern(name or tx("schublade.schritt.einsatz_verschieben"),
                         lambda: pz.setzen(self.schublade, kennung, index, platz)):
            self.waehlen(("einsatz", kennung, index))
            return True
        return False

    def _gewaehlter_einsatz(self) -> tuple[str, int] | None:
        a = self.zeichenstand.auswahl
        return (a[1], a[2]) if a is not None and a[0] == "einsatz" else None

    def drehen(self, kennung: str | None = None, index: int | None = None) -> bool:
        """Um 90° gegen den Uhrzeigersinn drehen: den Einsatz, der gerade aus der Liste oder in der Draufsicht
        gezogen wird, sonst den gewählten (oder den angegebenen)."""
        if self._liste_zug is not None:
            self._liste_zug["drehung"] = (self._liste_zug["drehung"] + 90) % 360
            self._geist_zeigen(self._liste_zug["kennung"], self._liste_zug["lage"], self._liste_zug["drehung"],
                               alt=self._liste_zug.get("alt", False))
            return True
        z = self._ziehen
        if z is not None and z.get("art") == "einsatz":
            z["drehung"] = (z["drehung"] + 90) % 360
            gx, gy = z["griff"]
            z["griff"] = (1.0 - gy, gx)                 # der Griffpunkt dreht mit dem Einsatz
            z["bewegt"] = True
            z["platz"] = self._geist_zeigen(z["kennung"], z["lage"], z["drehung"], z["griff"], z["index"],
                                            z.get("alt", False))
            return True
        if kennung is None:
            gewaehlt = self._gewaehlter_einsatz()
            if gewaehlt is None:
                return False
            kennung, index = gewaehlt
        b = self.belegt(kennung, index)
        if b is None:
            return False
        neu = pz.gedreht(self.plan, b.platz, b.groesse)
        if self.platz_setzen(kennung, index, neu, tx("schublade.schritt.einsatz_drehen")):
            self._melden(tx("schublade.meldung.gedreht", name=self.einsatz_name(kennung), drehung=neu.drehung))
            return True
        return False

    def platz_raeumen(self, kennung: str, index: int) -> bool:
        """Platz räumen; das Exemplar bleibt in der Schublade (Anzahl bleibt)."""
        if self.schublade is None:
            return False
        if not self._aendern(tx("schublade.schritt.platz_raeumen"), lambda: pz.raeumen(self.schublade, kennung, index)):
            return False
        self.waehlen(None)
        n, m = self.zaehlung(kennung)
        self._melden(tx("schublade.meldung.geraeumt", name=self.einsatz_name(kennung), zaehlung=pz.zaehl_text(n, m)))
        return True

    def herausnehmen(self, kennung: str | None = None, index: int | None = None) -> bool:
        """Exemplar aus der Schublade nehmen: Platz weg, Anzahl eins weniger."""
        if kennung is None:
            gewaehlt = self._gewaehlter_einsatz()
            if gewaehlt is None:
                return False
            kennung, index = gewaehlt
        if self.schublade is None:
            return False
        if not self._aendern(tx("schublade.schritt.herausnehmen"),
                             lambda: pz.herausnehmen(self.schublade, kennung, index)):
            return False
        self.waehlen(None)
        self._melden(tx("schublade.meldung.herausgenommen", name=self.einsatz_name(kennung),
                        anzahl=self.zaehlung(kennung)[1]))
        return True

    def entfernen(self) -> bool:
        """Entf: gewählten Einsatz vom Platz räumen oder gewählte Wand entfernen."""
        gewaehlt = self._gewaehlter_einsatz()
        if gewaehlt is not None:
            return self.platz_raeumen(*gewaehlt)
        return self.wand_entfernen()

    def im_designer_oeffnen(self) -> bool:
        """Gewählten Einsatz im Bereich Einsatz öffnen (Signal `einsatz_oeffnen`)."""
        gewaehlt = self._gewaehlter_einsatz()
        d = self.einsaetze.finden(gewaehlt[0]) if gewaehlt is not None else None
        if d is None:
            return False
        self.einsatz_oeffnen.emit(str(d.pfad))
        return True

    def ueberstand_vorschlag(self, kennung: str | None = None) -> dict[str, float] | None:
        """Vorschlag je Seite des Einsatzes für alle seine Plätze in dieser Schublade (`platzierung`)."""
        if kennung is None:
            gewaehlt = self._gewaehlter_einsatz()
            kennung = gewaehlt[0] if gewaehlt is not None else None
        if kennung is None or self.plan is None:
            return None
        return pz.ueberstand_vorschlag(self.belegung(), kennung)

    def ueberstand_vorschlagen(self, kennung: str | None = None) -> dict[str, float] | None:
        """„Überstand vorschlagen …“ (S28a): Vorschlag zeigen und nach Rückfrage im Einsatz-Designer übernehmen
        (Signal `ueberstand_uebernehmen`). Dort entstehen Körper und Rückgängig; gespeichert wird im Designer. Der
        Vorschlag ersetzt alle vier Seiten. Liefert den übernommenen Vorschlag, sonst None."""
        if kennung is None:
            gewaehlt = self._gewaehlter_einsatz()
            kennung = gewaehlt[0] if gewaehlt is not None else None
        d = self.einsaetze.finden(kennung) if kennung is not None else None
        vorschlag = self.ueberstand_vorschlag(kennung)
        if d is None or vorschlag is None:
            self._melden(tx("schublade.ueberstand.erst_waehlen"))
            return None
        name = self.einsatz_name(kennung)
        text = em.ueberstand_text(vorschlag)
        jetzt = em.ueberstand_text(em.ueberstand_aus_json(d.daten.get("ueberstand")))
        if not text:
            self._melden(tx("schublade.ueberstand.nicht_moeglich", name=name))
            return None
        frage = tx("schublade.ueberstand.frage", name=name, vorschlag=text,
                   bisher=jetzt or tx("schublade.ueberstand.kein"))
        if not self.bestaetigung(tx("schublade.ueberstand.titel"), frage):
            return None
        self.ueberstand_uebernehmen.emit(str(d.pfad), vorschlag)
        return vorschlag

    def _gewaehltes_feld(self) -> str | None:
        a = self.zeichenstand.auswahl
        return a[1] if a is not None and a[0] == "feld" else None

    # Auswahl und Werkzeuge

    def werkzeug_setzen(self, art: str, melden: bool = False) -> None:
        """Werkzeug der Leiste setzen; `melden` (Knopf oder Taste): seine Bedienschritte in die Statuszeile (Block
        126, UI14). Ohne `melden` (Esc, Rücksprung nach einer Wand) wechseln die Schritte nur mit, wenn sie gerade
        in der Statuszeile stehen; eine Meldung wie das Ergebnis der Wand bleibt."""
        steht = self._modus_text_steht
        self.werkzeug = art
        if melden or steht:
            self._melden("")
        knopf = self.werkzeug_knoepfe[art]
        if not knopf.isChecked():
            knopf.setChecked(True)
        self._ziehen = None
        self._live = None
        self._live_schublade = None
        self.zeichenstand.neue_wand = None
        self.zeichenstand.kante = None
        self.zeichenstand.geist = None
        self.zeichenstand.fanglinien = []
        self.zeichenstand.fehl = None
        self.etikett = ""
        self.wand_achse = None
        for k in self.knoepfe_wand.values():
            k.setChecked(False)
        self.label_wand_hinweis.setText(wand_hinweis())
        self._eigenschaften_fuellen()
        self.sicht.viewport().update()

    def waehlen(self, auswahl: tuple | None) -> None:
        """("feld", id), ("wand", id), ("einsatz", Kennung, Index) oder None für die Schublade."""
        self.zeichenstand.auswahl = auswahl
        self._auswahl_pruefen()
        self._eigenschaften_fuellen()
        self.sicht.viewport().update()

    def _auswahl_pruefen(self) -> None:
        a = self.zeichenstand.auswahl
        if a is None:
            return
        if self.plan is None or (a[0] == "feld" and self.plan.feld(a[1]) is None) or (
                a[0] == "wand" and self.plan.wand(a[1]) is None) or (
                a[0] == "einsatz" and self.belegt(a[1], a[2]) is None):
            self.zeichenstand.auswahl = None

    def _esc(self) -> None:
        if self._liste_zug is not None:
            self.einsatzliste._ende()
            self.liste_abbrechen()
        elif self._ziehen is not None or self.werkzeug != AUSWAHL:
            self.werkzeug_setzen(AUSWAHL)
        else:
            self.waehlen(None)

    # Maus (mm)

    def anzeige_plan(self) -> sp.Plan | None:
        return self._live if self._live is not None else self.plan

    def _fang(self, px: float) -> float:
        return px * self.sicht.mm_pro_px()

    def wand_am_griff(self, x: float, y: float) -> str | None:
        if self.plan is None:
            return None
        grenze = self._fang(GRIFF_PX + 3)
        for w in self.plan.waende():
            mx, my = w.mitte
            if (mx - x) ** 2 + (my - y) ** 2 <= grenze ** 2:
                return w.id
        return None

    def wand_an(self, x: float, y: float) -> str | None:
        if self.plan is None:
            return None
        grenze = self._fang(WAND_PX)
        for w in self.plan.waende():
            (ax, ay), (bx, by) = w.linie
            if w.wand.achse == sp.X and abs(x - ax) <= grenze and ay - grenze <= y <= by + grenze:
                return w.id
            if w.wand.achse == sp.Y and abs(y - ay) <= grenze and ax - grenze <= x <= bx + grenze:
                return w.id
        return None

    def kante_an(self, x: float, y: float) -> tuple[str, str, str] | None:
        """Kante eines Felds nah am Punkt, von innen: (Feld, Achse, ANFANG oder ENDE)."""
        lage = self.plan.feld_an(x, y) if self.plan is not None else None
        if lage is None:
            return None
        r = lage.rechteck
        grenze = self._fang(KANTE_PX)
        abstaende = [(x - r.x0, sp.X, sp.ANFANG), (r.x1 - x, sp.X, sp.ENDE),
                     (y - r.y0, sp.Y, sp.ANFANG), (r.y1 - y, sp.Y, sp.ENDE)]
        d, achse, wo = min(abstaende)
        return (lage.id, achse, wo) if d <= grenze else None

    def maus_druck(self, x: float, y: float, alt: bool = False) -> None:
        if self.plan is None:
            return
        self.sicht.setFocus()
        if self.werkzeug == UMSCHALTEN:
            lage = self.plan.feld_an(x, y)
            if lage is not None:
                self.waehlen(("feld", lage.id))
                self.feld_umschalten(lage.id)
            return
        if self.werkzeug == WAND:
            if self.wand_achse is None:
                self._melden_live(tx("schublade.meldung.richtung_waehlen"))
            else:
                self.wand_einziehen(self.wand_achse, x, y, alt)
            return
        wand = self.wand_am_griff(x, y)
        einsatz = self.einsatz_an(x, y) if wand is None else None
        if einsatz is not None:
            self.waehlen(("einsatz", *einsatz))
            b = self.belegt(*einsatz)
            self._ziehen = {"art": "einsatz", "kennung": einsatz[0], "index": einsatz[1], "start": (x, y),
                            "bewegt": False, "griff": pz.griff_an(b.abdruck, x, y), "drehung": b.platz.drehung,
                            "lage": (x, y), "platz": None}
            return
        if wand is not None:
            self.waehlen(("wand", wand))
            lo, hi = self.plan.wand_grenzen(wand)
            self._ziehen = {"art": "verschieben", "wand": wand, "start": (x, y), "bewegt": False,
                            "punkte": sp.rastpunkte(self.plan, wand), "grenzen": (lo, hi),
                            "pos": self.plan.wand(wand).wand.pos}
            return
        wand = self.wand_an(x, y)
        if wand is not None:
            self.waehlen(("wand", wand))
            return
        kante = self.kante_an(x, y)
        if kante is not None and self.plan.feld(kante[0]).feld.art == sp.GRIDFINITY:
            self._ziehen = {"art": "kante", "kante": kante, "start": (x, y)}
            self.waehlen(("feld", kante[0]))
            return
        lage = self.plan.feld_an(x, y)
        self.waehlen(("feld", lage.id) if lage is not None else None)

    def maus_zug(self, x: float, y: float, alt: bool = False, gedrueckt: bool = True) -> None:
        if self.plan is None:
            return
        z = self._ziehen
        if self.werkzeug == WAND and z is None:
            self._wand_vorschau(x, y, alt)
            return
        if z is None or not gedrueckt:
            frei = self.werkzeug == AUSWAHL and self.wand_am_griff(x, y) is None and self.wand_an(x, y) is None
            kante = self.kante_an(x, y) if frei else None
            if kante is not None and self.plan.feld(kante[0]).feld.art != sp.GRIDFINITY:
                kante = None
            if kante != self.zeichenstand.kante:
                self.zeichenstand.kante = kante
                self.sicht.viewport().update()
            return
        sx, sy = z["start"]
        bewegt = ((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 >= self._fang(ZUG_PX)
        if z["art"] == "einsatz":
            z["lage"] = (x, y)
            if not bewegt and not z["bewegt"]:
                return
            z["bewegt"] = True
            z["alt"] = alt
            z["platz"] = self._geist_zeigen(z["kennung"], (x, y), z["drehung"], z["griff"], z["index"], alt)
        elif z["art"] == "verschieben":
            if not bewegt and not z["bewegt"]:
                return
            z["bewegt"] = True
            w = self.plan.wand(z["wand"]).wand
            roh = x if w.achse == sp.X else y
            pos, treffer = sp.rasten(roh, z["punkte"], self._fang(FANG_PX), alt)
            lo, hi = z["grenzen"]
            pos = sp.runden(min(max(pos, lo), hi))
            treffer = [p for p in z["punkte"] if abs(p.pos - pos) < 0.05]
            self._live = self.plan.kopie()
            self._live.wand_setzen(z["wand"], pos)
            z["pos"] = pos
            self.zeichenstand.ziehen = z["wand"]
            self.zeichenstand.gruen = bool(treffer)
            self.etikett = sp.etikett(self._live, z["wand"])
            self._status_zeigen()
            self.sicht.viewport().update()

    def _wand_vorschau(self, x: float, y: float, alt: bool) -> None:
        """Werkzeug „Wand“ mit gewähltem Symbol: beim Überfahren eines Felds die Wand an der Klickstelle zeigen."""
        linie, gruen, etikett = None, False, ""
        lage = self.plan.feld_an(x, y) if self.wand_achse is not None else None
        if lage is not None and self.wand_grund(lage.id, self.wand_achse) is None:
            pos, gruen = self.wand_lage(lage.id, self.wand_achse, x, y, alt)
            probe = self.plan.kopie()
            wand = probe.teilen(lage.id, self.wand_achse, pos)
            linie, etikett = probe.wand(wand).linie, sp.etikett(probe, wand)
        if linie != self.zeichenstand.neue_wand or gruen != self.zeichenstand.gruen:
            self.zeichenstand.neue_wand = linie
            self.zeichenstand.gruen = gruen
            self.etikett = etikett
            self._status_zeigen()
            self.sicht.viewport().update()

    def maus_los(self, x: float, y: float, alt: bool = False) -> None:
        z, self._ziehen = self._ziehen, None
        self._live = None
        self._live_schublade = None
        self.zeichenstand.neue_wand = None
        self.zeichenstand.ziehen = None
        self.zeichenstand.gruen = False
        self.zeichenstand.geist = None
        self.zeichenstand.fanglinien = []
        self.zeichenstand.fehl = None
        grund = self.etikett
        self.etikett = ""
        if z is None or self.plan is None:
            self._anzeigen()
            return
        if z["art"] == "einsatz" and z["bewegt"]:
            if z["platz"] is None:
                self._melden_live(tx("schublade.meldung.nicht_verschoben",
                                     grund=grund or tx("schublade.meldung.kann_nicht_liegen")))
            elif self.platz_setzen(z["kennung"], z["index"], z["platz"],
                                   tx("schublade.schritt.einsatz_verschieben") if z["drehung"] == self.belegt(
                                       z["kennung"], z["index"]).platz.drehung
                                   else tx("schublade.schritt.einsatz_verschieben_drehen")):
                self._melden_live(self._platz_text(z["kennung"], z["index"]))
        elif z["art"] == "verschieben" and z["bewegt"]:
            self.wand_setzen(z["wand"], z["pos"])
            self._melden_live(sp.etikett(self.plan, z["wand"]))
        elif z["art"] == "kante":
            sx, sy = z["start"]
            if ((x - sx) ** 2 + (y - sy) ** 2) ** 0.5 < self._fang(ZUG_PX):
                self.buendig_hier(*z["kante"])
        self._anzeigen()

    def rechts_dreht(self) -> bool:
        """Dreht ein Rechtsklick gerade (Einsatz wird gezogen)? Dann sofort beim Druck, ohne Menü und ohne Schieben."""
        return self.plan is not None and (
            self._liste_zug is not None or (self._ziehen is not None and self._ziehen.get("art") == "einsatz"))

    def maus_rechts(self, x: float, y: float) -> str | None:
        """Rechtsklick dreht den Einsatz, der gerade gezogen wird. Sonst wählt er das Element unter der Maus und öffnet
        dessen Rechtsklickmenü (S79, S88), siehe `menue_aktionen`. Liefert den gewählten Eintrag."""
        if self.plan is None:
            return None
        if self._liste_zug is not None or (self._ziehen is not None and self._ziehen.get("art") == "einsatz"):
            self.drehen()
            return self.aktion_drehen.text()
        if self.werkzeug != AUSWAHL:
            return None
        aktionen = self.menue_aktionen(x, y)
        self._menue_punkt = (x, y)
        try:
            return km.zeigen(self.sicht, aktionen, self.menue_abfrage)
        finally:
            self._menue_punkt = None
            self._menue_kante = None

    def menue_aktionen(self, x: float, y: float) -> list[QAction | None]:
        """Element unter dem Punkt wählen und seine Aktionen liefern (None = Trenner).
        Einsatz: Drehen 90°, Im Einsatz-Designer öffnen, Überstand vorschlagen …, Drucken …, Platz räumen, Aus der
        Schublade nehmen. Wand: Lage der Wand …, Wand entfernen. Feld: Art, Ausrichtung je Achse, nah an einer Kante
        „Bündig an dieser Kante“, Wand senkrecht hier und Wand waagrecht hier, auf einer Kachel der Grundplatte Drucken …, Grundplatten
        exportieren …. Außerhalb der Felder die Aktionen der Schublade (Grundplatten, Druckauftrag, Stückliste,
        Speichern, Rückgängig)."""
        self._menue_kante = None
        self._menue_restmass = rm = self.restmass_an(x, y)
        if rm is not None:                      # Maßlinie (Block 146): Auswahl bleibt, sonst wären die Linien weg
            mass = pz.luecke_mass(rm)
            self.aktion_luecke.setEnabled(mass is not None)
            if mass is None:
                self.aktion_luecke_mass.setText(tx("schublade.menue.luecke_passt_nicht"))
            elif rm.flach:
                self.aktion_luecke_mass.setText(tx("schublade.menue.luecke_flach", breite=mm(mass[0]),
                                                   tiefe=mm(mass[1])))
            else:
                self.aktion_luecke_mass.setText(tx("schublade.menue.luecke_gridfinity", breite=mass[0],
                                                   tiefe=mass[1]))
            self._restmasse_text()
            return [self.aktion_luecke, self.aktion_luecke_mass, None, self.aktion_restmasse]
        einsatz = self.einsatz_an(x, y)
        if einsatz is not None:
            self.waehlen(("einsatz", *einsatz))
            self.aktion_drucken_hier.setEnabled(self.druckteil_an(x, y) is not None)
            vorhanden = self.einsaetze.finden(einsatz[0]) is not None
            self.aktion_designer.setEnabled(vorhanden)
            self.aktion_ueberstand.setEnabled(vorhanden)
            b = self.belegt(*einsatz)
            if b is not None and b.groesse.ist_flach:
                self.aktion_ueberstand.setEnabled(False)        # flach ohne Überstand (Block 146)
            self._restmasse_text()
            return [self.aktion_drehen, self.aktion_designer, self.aktion_ueberstand, self.aktion_drucken_hier, None,
                    self.aktion_raeumen, self.aktion_heraus, None, self.aktion_restmasse]
        wand = self.wand_am_griff(x, y) or self.wand_an(x, y)
        if wand is not None:
            self.waehlen(("wand", wand))
            return [self.aktion_wand_lage, None, self.aktion_wand_entfernen]
        lage = self.plan.feld_an(x, y)
        if lage is not None:
            self.waehlen(("feld", lage.id))
            grid = lage.feld.art == sp.GRIDFINITY
            for art, a in self.aktion_feld_art.items():
                a.setChecked(lage.feld.art == art)
            for (achse, wo), a in self.aktion_ausrichtung.items():
                a.setChecked(lage.feld.ausrichtung[achse] == wo)
                a.setEnabled(grid)
            aktionen: list[QAction | None] = [*self.aktion_feld_art.values(), None,
                                               *self.aktion_ausrichtung.values()]
            kante = self.kante_an(x, y)
            if kante is not None and kante[0] == lage.id and grid:
                self._menue_kante = kante
                aktionen.append(self.aktion_buendig_hier)
            self._wand_hier_freigeben(lage.id)
            aktionen += [None, *self.aktion_wand_hier.values()]
            if self.kachel_an(x, y) is not None:
                self.aktion_drucken_hier.setEnabled(self.druckteil_an(x, y) is not None)
                aktionen.append(self.aktion_drucken_hier)
            aktionen.append(self.aktion_grundplatten)
            return aktionen
        self.waehlen(None)
        return [self.aktion_grundplatten, self.aktion_druckauftrag, self.aktion_stueckliste, None,
                self.aktion_speichern, *self.verlauf_aktionen]

    # Restmaß und Lücke (Block 146)

    def restmasse(self) -> list[pz.Restmass]:
        """Restmaße des gewählten Einsatzes, wie die Draufsicht sie zeigt (ab RESTMASS_MIN_MM)."""
        gewaehlt = self._gewaehlter_einsatz()
        if gewaehlt is None or not self.zeichenstand.restmasse:
            return []
        belegt = self.belegung()
        b = next((x for x in belegt if x.schluessel == gewaehlt), None)
        return pz.restmasse(b, belegt) if b is not None else []

    def restmass_an(self, x: float, y: float) -> pz.Restmass | None:
        """Maßlinie unter dem Punkt (bis 6 px daneben)."""
        grenze = self._fang(6.0)
        for rm in self.restmasse():
            (ax, ay), (bx, by) = rm.linie
            if ay == by:
                if min(ax, bx) - grenze <= x <= max(ax, bx) + grenze and abs(y - ay) <= grenze:
                    return rm
            elif min(ay, by) - grenze <= y <= max(ay, by) + grenze and abs(x - ax) <= grenze:
                return rm
        return None

    def restmasse_zeigen(self, an: bool) -> None:
        self.zeichenstand.restmasse = an
        self._restmasse_text()
        self.sicht.viewport().update()

    def _restmasse_text(self) -> None:
        self.aktion_restmasse.setText(tx("schublade.menue.restmasse_aus") if self.zeichenstand.restmasse
                                      else tx("schublade.menue.restmasse_ein"))

    def luecke_werte(self, rm: pz.Restmass) -> dict | None:
        """Maß für einen neuen Einsatz in der Lücke hinter der Maßlinie, ohne Abzug für Spiel: flach
        {"bauart": "flach", "mass_mm": [B, T], "hoehe_mm": …}, Gridfinity {"bauart": "gridfinity", "breite": B,
        "tiefe": T, "hoehe": …}. Die Höhe kommt vom gewählten Einsatz (None: automatisch). None, wenn nichts passt."""
        mass = pz.luecke_mass(rm)
        if mass is None:
            return None
        gewaehlt = self._gewaehlter_einsatz()
        d = self.einsaetze.finden(gewaehlt[0]) if gewaehlt is not None else None
        daten = d.daten if d is not None else {}
        if rm.flach:
            hoehe = daten.get("flach_hoehe_mm") if daten.get("bauart") == gm.BAUART_FLACH else None
            return {"bauart": gm.BAUART_FLACH, "mass_mm": [float(mass[0]), float(mass[1])],
                    "hoehe_mm": hoehe if isinstance(hoehe, (int, float)) and not isinstance(hoehe, bool) else None}
        hoehe = daten.get("hoehe") if daten.get("bauart", gm.BAUART_GRIDFINITY) == gm.BAUART_GRIDFINITY else None
        return {"bauart": gm.BAUART_GRIDFINITY, "breite": int(mass[0]), "tiefe": int(mass[1]),
                "hoehe": hoehe if isinstance(hoehe, int) and not isinstance(hoehe, bool) and hoehe >= 1 else None}

    def luecke_einsatz_anlegen(self, rm: pz.Restmass) -> dict | None:
        """„Neuer Einsatz für diese Lücke …“: Maß über das Signal `luecke_einsatz` an das Hauptfenster, das einen
        leeren Einsatz in diesem Maß im Designer öffnet. Liefert die Werte, None, wenn nichts hineinpasst."""
        werte = self.luecke_werte(rm)
        if werte is None:
            self._melden(tx("schublade.meldung.luecke_passt_nicht"))
            return None
        self.luecke_einsatz.emit(werte)
        return werte

    def _gewaehlte_wand(self) -> str | None:
        a = self.zeichenstand.auswahl
        return a[1] if a is not None and a[0] == "wand" else None

    def kachel_an(self, x: float, y: float):
        """Kachel der Grundplatte unter dem Punkt (Schnitt nach dem Standarddrucker) oder None."""
        k = self.anzeige_kacheln()
        if k is None:
            return None
        return next((c for c in k.kacheln if c.rechteck.x0 <= x <= c.rechteck.x1 and c.rechteck.y0 <= y <= c.rechteck.y1),
                    None)

    def druckteil_an(self, x: float, y: float):
        """Was „Drucken …“ an diesem Punkt druckt (`drucken.Druckteil`): der Einsatz darunter, sonst die Kachel;
        None, wenn dort nichts liegt oder der Einsatz fehlt."""
        from .drucken import Druckteil
        from .einsatzmodell import Einsatz
        einsatz = self.einsatz_an(x, y)
        if einsatz is not None:
            kennung = einsatz[0]
            d = self.einsaetze.finden(kennung)
            if d is None:
                return None
            return Druckteil(self.einsatz_name(kennung), em.einsatz_aus_daten(d.daten), self.eintraege_quelle())
        c = self.kachel_an(x, y)
        if c is not None:
            return Druckteil(ka.praefix(self.schublade), plan=self.plan, punkt=(x, y))
        return None

    def drucken_an(self, x: float, y: float):
        """„Drucken …“ für das Element am Punkt (S79). Liefert `drucken.Schnelldruck` oder None."""
        teil = self.druckteil_an(x, y)
        if teil is None:
            self._melden(tx("schublade.meldung.nichts_druckbar"))
            return None
        if self.druck_dienst is None:
            self._melden(tx("schublade.meldung.drucken_nur_hauptfenster"))
            return None
        return self.druck_dienst.drucken([teil], self)

    def _platz_text(self, kennung: str, index: int) -> str:
        b = self.belegt(kennung, index)
        if b is None:
            return ""
        if b.platz.frei:
            werte = {"name": self.einsatz_name(kennung), "feld": b.platz.feld.upper(), "x": mm(b.platz.mm[0]),
                     "y": mm(b.platz.mm[1]), "drehung": b.platz.drehung}
            if b.befunde:
                return tx("schublade.meldung.platz_frei_befund", befund=pz.befund_text(b), **werte)
            return tx("schublade.meldung.platz_frei", **werte)
        werte = {"name": self.einsatz_name(kennung), "feld": b.platz.feld.upper(), "i": b.platz.i + 1,
                 "j": b.platz.j + 1, "drehung": b.platz.drehung}
        if b.befunde:
            return tx("schublade.meldung.platz_befund", befund=pz.befund_text(b), **werte)
        return tx("schublade.meldung.platz", **werte)

    def maus_doppel(self, x: float, y: float) -> None:
        if self.plan is None or self.werkzeug != AUSWAHL:
            return
        wand = self.wand_am_griff(x, y) or self.wand_an(x, y)
        if wand is not None:
            self._ziehen = None
            self.waehlen(("wand", wand))
            self.genaues_mass(wand)

    def genaues_mass(self, wand_id: str) -> bool:
        """Doppelklick auf eine Wand: Abstand von links bzw. vorne eingeben."""
        lage = self.plan.wand(wand_id)
        lo, hi = self.plan.wand_grenzen(wand_id)
        frage = (tx("schublade.wand.abfrage_x", von=mm(lo), bis=mm(hi)) if lage.wand.achse == sp.X
                 else tx("schublade.wand.abfrage_y", von=mm(lo), bis=mm(hi)))
        wert = self.wert_abfrage(tx("schublade.wand.lage_titel"), frage, lage.wand.pos, lo, hi)
        if wert is None:
            return False
        return self.wand_setzen(wand_id, wert, tx("schublade.schritt.wand_genau"))

    # Eigenschaften

    def _mass_fertig(self) -> None:
        if self._sperre or self.schublade is None:
            return
        werte = [self.felder_mass[k].value() or None for k in ("breite", "tiefe", "hoehe")]
        m = self.schublade.innenmass
        if werte != [m.breite, m.tiefe, m.hoehe]:
            self.innenmass_setzen(*werte)

    def _grundplatte_fertig(self) -> None:
        if self._sperre or self.plan is None:
            return
        g = self.plan.grundplatte
        werte = {"variante": self.wahl_variante.currentData(),
                 "magnet_durchmesser_mm": self.feld_magnet_d.value(), "magnet_tiefe_mm": self.feld_magnet_t.value(),
                 "schraube_durchmesser_mm": self.feld_schraube_d.value(),
                 "senkung_durchmesser_mm": self.feld_senkung_d.value()}
        alt = {k: getattr(g, k) for k in werte}
        geaendert = {k: v for k, v in werte.items() if v != alt[k] and not (isinstance(v, float)
                                                                          and abs(v - alt[k]) < 1e-6)}
        if abs(self.feld_spiel.value() - self.plan.spiel_mm) > 1e-6:
            geaendert["spiel_mm"] = self.feld_spiel.value()
        if geaendert:
            self.grundplatte_setzen(**geaendert)

    def _feld_art_gewaehlt(self) -> None:
        a = self.zeichenstand.auswahl
        if not self._sperre and a and a[0] == "feld":
            self.feld_art_setzen(a[1], self.wahl_art.currentData())

    def _ausrichtung_gewaehlt(self, achse: str) -> None:
        a = self.zeichenstand.auswahl
        if not self._sperre and a and a[0] == "feld":
            self.ausrichtung_setzen(a[1], achse, self.wahl_ausrichtung[achse].currentData())

    def _wand_feld_fertig(self) -> None:
        a = self.zeichenstand.auswahl
        if not self._sperre and a and a[0] == "wand" and self.plan is not None and self.plan.wand(a[1]):
            if abs(self.feld_wand.value() - self.plan.wand(a[1]).wand.pos) > 1e-6:
                self.wand_setzen(a[1], self.feld_wand.value(), tx("schublade.schritt.wand_genau"))

    # Anzeige

    def _einpassen(self) -> None:
        if self.plan is not None:
            self.sicht.item.prepareGeometryChange()
            self.sicht.einpassen(QRectF(0, 0, self.plan.breite, self.plan.tiefe))

    def _anzeigen(self) -> None:
        self._wahl_fuellen()
        self._liste_fuellen()
        offen = self.schublade is not None
        self.mitte.setCurrentWidget(self.sicht if self.plan is not None else self.label_leer)
        self.label_leer.setText(ohne_mass_text() if offen else leer_text())
        for knopf in self.werkzeug_knoepfe.values():
            knopf.setEnabled(self.plan is not None)
        self.knopf_speichern.setEnabled(offen)
        self.aktion_speichern.setEnabled(self.knopf_speichern.isEnabled())
        self.knopf_grundplatten.setEnabled(self.plan is not None)
        self.aktion_grundplatten.setEnabled(self.knopf_grundplatten.isEnabled())
        self.knopf_druckauftrag.setEnabled(offen)
        self.aktion_druckauftrag.setEnabled(self.knopf_druckauftrag.isEnabled())
        if offen:
            name = (self.bestand.anzeige(self.schublade) if self.bestand.finden(self.kennung)
                    else tx("schublade.name_ohne_platz"))
            self.label_datei.setText(tx("schublade.leiste.geaendert", schublade=name) if self.geaendert else name)
        else:
            self.label_datei.setText("")
        hinweise = list(self.plan.hinweise) if self.plan is not None else []
        if offen and self.plan is None:
            hinweise.append(tx("schublade.meldung.ohne_mass_nicht_planbar"))
        self.label_hinweise.setText("\n".join(hinweise))
        self.rahmen_hinweise.setVisible(bool(hinweise))
        self.sicht.item.prepareGeometryChange()
        self.sicht.item.update()
        self._eigenschaften_fuellen()
        self._status_zeigen()

    def _wahl_fuellen(self) -> None:
        self.wahl_schublade.blockSignals(True)
        try:
            self.wahl_schublade.clear()
            if not self.bestand.schubladen:
                self.wahl_schublade.addItem(tx("schublade.leiste.keine_schubladen"), None)
            for _ort, schraenke in self.bestand.baum():
                for _nr, _bem, liste in schraenke:
                    for s in liste:
                        self.wahl_schublade.addItem(self.bestand.anzeige(s), s.kennung)
            if self.schublade is None and self.bestand.schubladen:
                self.wahl_schublade.insertItem(0, tx("schublade.leiste.schublade_waehlen"), None)
            i = self.wahl_schublade.findData(self.kennung) if self.kennung else 0
            self.wahl_schublade.setCurrentIndex(max(0, i))
        finally:
            self.wahl_schublade.blockSignals(False)

    def sichtbare(self) -> list[ab.Datei]:
        """Einsätze der Liste, die zur Suche (S49, wie in den Reitern auch nach enthaltenen Werkzeugen) und zum Filter
        (S98) passen, natürlich sortiert. Füllt `treffer` mit dem Grund je Einsatz."""
        self.knopf_filter.werte_setzen(tags=tag_vorschlaege(suche.datei_tags(d) for d in self.einsaetze.dateien))
        z = self.knopf_filter.zustand
        dateien = sorted(self.einsaetze.dateien, key=lambda d: sb.natuerlich(str(d.daten.get("name") or "")))
        if z.aktiv:
            # die offene Schublade zählt, wie sie am Bildschirm steht, auch ungespeichert
            bezuege = fl.Bezuege(einsaetze_benutzt=lambda: fl.einsaetze_benutzt(self.bestand, self.schublade),
                                 hoehe=self._hoehe_einheiten)
            dateien = [d for d in dateien if fl.einsatz_passt(d, z, bezuege)]
        text = self.feld_suche.text()
        self.treffer = suche.einsaetze(dateien, self.eintraege_quelle(), text) if suche.woerter(text) else {}
        if suche.woerter(text):
            dateien = [d for d in dateien if d.kennung in self.treffer]
        n = len(self.einsaetze.dateien)
        anzahl = tx("einsaetze.liste.anzahl", n=n)
        self.knopf_filter.ergebnis_setzen(anzahl if len(dateien) == n
                                          else tx("einsaetze.liste.gefiltert", gezeigt=len(dateien), gesamt=anzahl))
        return dateien

    def _hoehe_einheiten(self, d: ab.Datei) -> int | None:
        """Automatische Höhe eines Einsatzes in Einheiten, für den Filter; gemerkt bis `einsaetze_geaendert`."""
        if d.kennung not in self._hoehen_einheiten:
            e = em.einsatz_aus_daten(d.daten)
            self._hoehen_einheiten[d.kennung] = em.hoehe_fuer_taschen(e, em.taschen(e, self.eintraege_quelle())[0])
        return self._hoehen_einheiten[d.kennung]

    def _liste_fuellen(self) -> None:
        self.einsatzliste.clear()
        for d in self.sichtbare():
            name = str(d.daten.get("name") or d.pfad.stem)
            n, m = self.zaehlung(d.kennung)
            grund = self.treffer.get(d.kennung, "")
            item = QListWidgetItem(tx("schublade.liste.eintrag", name=name, zaehlung=pz.zaehl_text(n, m)) if m
                                   else name)
            item.setData(Qt.UserRole, d.kennung)
            item.setData(ROLLE_GRUND, grund)                    # zweite Zeile, gedämpft (GrundZeile)
            item.setData(ROLLE_BILD, d.kennung)               # Größe und Werkzeuge zeigt die Vorschau-Karte (S97)
            self.einsatzliste.addItem(item)

    def _listenbild(self, index, groesse, dpr: float):
        d = self.einsaetze.finden(index.data(Qt.UserRole))
        return self.einsatzbilder.klein(d, groesse, dpr, self.einsatzliste.viewport().update) if d is not None else None

    def _karte_daten(self, index):
        """Inhalt der Vorschau-Karte eines Einsatzes (S97): Draufsicht, B × T × H, Werkzeuge, Tags, Grund der Suche."""
        d = self.einsaetze.finden(index.data(Qt.UserRole))
        if d is None:
            return None
        return einsatz_vorschau(d, self.eintraege_quelle(), self.einsatzbilder, index.data(ROLLE_GRUND) or "")

    def listentexte(self) -> list[str]:
        return [self.einsatzliste.item(i).text() for i in range(self.einsatzliste.count())]

    def listengruende(self) -> list[str]:
        """Grund der Suche je Eintrag (leer bei direktem Treffer), für Tests."""
        return [self.einsatzliste.item(i).data(ROLLE_GRUND) or "" for i in range(self.einsatzliste.count())]

    def _status_zeigen(self) -> None:
        if self.etikett:
            self.label_status.setText(self.etikett)
            return
        if self.plan is None:
            self.label_status.setText("")
            return
        felder = self.plan.felder()
        grid = [f for f in felder if f.feld.art == sp.GRIDFINITY]
        teile = [tx("schublade.status.felder", n=len(felder))]
        if grid and len(grid) != len(felder):
            teile.append(tx("schublade.status.gridfinity_frei", gridfinity=len(grid), frei=len(felder) - len(grid)))
        if grid:
            kacheln = ka.kachel_text(ka.kachelung(self.plan, self.druckbett))
            teile.append(tx("schublade.status.grundplatte", kacheln=kacheln))
        einheiten = sum(r.nx * r.ny for f in grid for r in [sp.raster(f, self.plan.spiel_mm)])
        belegt = self.belegung()
        if belegt:
            frei = sum(f for f, _g in pz.freie_flaeche(self.plan, belegt).values())
            teile.append(tx("schublade.status.einheiten_frei", n=einheiten, frei=frei))
            teile.append(tx("schublade.status.platziert", n=len(belegt)))
            rot = sum(1 for b in belegt if b.rot)
            if rot:
                teile.append(tx("schublade.status.rot", n=rot))
        else:
            teile.append(tx("schublade.status.einheiten", n=einheiten))
        teile.append(tx("schublade.status.spiel", mm=mm(self.plan.spiel_mm)))
        self.label_status.setText(" · ".join(teile))

    def _eigenschaften_fuellen(self) -> None:
        self._sperre = True
        try:
            a = self.zeichenstand.auswahl
            if self.werkzeug == WAND:
                self.label_titel.setText(tx("schublade.titel.wand_werkzeug"))
                self.seiten.setCurrentIndex(4)
            elif self.plan is not None and a is not None and a[0] == "feld" and self.plan.feld(a[1]) is not None:
                self._feld_fuellen(self.plan.feld(a[1]))
            elif self.plan is not None and a is not None and a[0] == "wand" and self.plan.wand(a[1]) is not None:
                self._wand_fuellen(self.plan.wand(a[1]))
            elif a is not None and a[0] == "einsatz" and self.belegt(a[1], a[2]) is not None:
                self._einsatz_fuellen(self.belegt(a[1], a[2]))
            else:
                self._schublade_fuellen()
        finally:
            self._sperre = False

    def _schublade_fuellen(self) -> None:
        self.label_titel.setText(tx("schublade.titel.schublade"))
        self.seiten.setCurrentIndex(0)
        s = self.schublade
        for label, wert in ((self.label_ort, s.ort if s else "–"), (self.label_schrank, str(s.schrank) if s else "–"),
                            (self.label_nummer, str(s.nummer) if s else "–")):
            label.setText(wert)
        for schluessel, f in self.felder_mass.items():
            f.setEnabled(s is not None)
            f.setValue((getattr(s.innenmass, schluessel) or 0.0) if s else 0.0)
        self._grundplatte_fuellen()
        stl = self.stueckliste()
        self.label_stueckliste.setText(stl.kurztext() if stl is not None else "–")
        teile = stl.kurztext_teile() if stl is not None else []
        for i, c in enumerate(self.chips_stueckliste):              # Chips zusätzlich zum Text (Block 118)
            c.setText(teile[i] if i < len(teile) else "")
            c.setVisible(i < len(teile))
        self.gruppe_stueckliste.kurz_setzen(teile[0] if teile else "")
        self.knopf_stueckliste.setEnabled(stl is not None)
        self.aktion_stueckliste.setEnabled(self.knopf_stueckliste.isEnabled())
        if s is None:
            self.label_schublade_info.setText("")
        elif self.plan is None:
            self.label_schublade_info.setText(tx("schublade.schublade.info_ohne_mass"))
        else:
            n = sum(self.zaehlung(p.kennung)[0] for p in s.einsaetze)
            m = sum(p.anzahl for p in s.einsaetze)
            felder, waende = len(self.plan.felder()), len(self.plan.waende())
            text = tx("schublade.schublade.info", felder=tx("schublade.schublade.anzahl_felder", n=felder),
                      waende=tx("schublade.schublade.anzahl_waende", n=waende), zaehlung=pz.zaehl_text(n, m))
            self.label_schublade_info.setText(text + ("\n\n" + unterteilen_tipp() if not waende else ""))

    def _grundplatte_fuellen(self) -> None:
        plan = self.plan
        bearbeitbar = plan is not None and not plan.nur_lesen
        g = plan.grundplatte if plan is not None else gm.Grundplatte()
        self.wahl_variante.setCurrentIndex(self.wahl_variante.findData(g.variante))
        for f, wert in ((self.feld_spiel, plan.spiel_mm if plan is not None else sp.WANDSPIEL_MM),
                        (self.feld_magnet_d, g.magnet_durchmesser_mm),
                        (self.feld_magnet_t, g.magnet_tiefe_mm), (self.feld_schraube_d, g.schraube_durchmesser_mm),
                        (self.feld_senkung_d, g.senkung_durchmesser_mm)):
            f.setValue(wert)
        for w in (self.wahl_variante, self.feld_spiel, self.zeile_magnet, self.zeile_schraube):
            w.setEnabled(bearbeitbar)
        for w, an in ((self.label_magnet, g.variante == gm.MAGNETE), (self.zeile_magnet, g.variante == gm.MAGNETE),
                      (self.label_schraube, g.variante == gm.SCHRAUBEN),
                      (self.zeile_schraube, g.variante == gm.SCHRAUBEN)):
            w.setVisible(an)
        experten_hinweise_aktualisieren()         # „● angepasst“ an der Grundplatte (Block 144)
        if plan is None:
            self.label_kacheln.setText("–")
            self.gruppe_grundplatte.kurz_setzen("")
            return
        k = ka.kachelung(plan, self.druckbett)
        self.gruppe_grundplatte.kurz_setzen(f"{VARIANTE_NAMEN[g.variante]} · {ka.kachel_text(k)}")
        bett = tx("schublade.mass", breite=mm(self.druckbett.breite_mm), tiefe=mm(self.druckbett.tiefe_mm))
        zeilen = [tx("schublade.grundplatte.zusammenfassung", kacheln=ka.kachel_text(k),
                     hoehe=ka.hundertstel(g.hoehe_mm), bett=bett)]
        zeilen += [tx("schublade.grundplatte.kachel_zeile", nummer=t.nummer, einheiten=t.einheiten_text,
                      mass=t.mass_text) for t in k.kacheln[:8]]
        if len(k.kacheln) > 8:
            zeilen.append("…")
        zeilen += list(k.hinweise)
        self.label_kacheln.setText("\n".join(zeilen))
        self.label_kacheln.setToolTip(tx("schublade.grundplatte.bett_tipp", drucker=dr.anzeigename(self.druckbett.name)))

    def _feld_fuellen(self, lage: sp.FeldLage) -> None:
        self.label_titel.setText(tx("schublade.titel.feld", feld=lage.id.upper()))
        self.seiten.setCurrentIndex(1)
        self.wahl_art.setCurrentIndex(self.wahl_art.findData(lage.feld.art))
        grid = lage.feld.art == sp.GRIDFINITY
        for achse, wahl in self.wahl_ausrichtung.items():
            wahl.setCurrentIndex(wahl.findData(lage.feld.ausrichtung[achse]))
            wahl.setEnabled(grid)
        r = lage.rechteck
        self.label_feld_groesse.setText(tx("schublade.mass", breite=mm(r.breite), tiefe=mm(r.tiefe)))
        raster = sp.raster(lage, self.plan.spiel_mm)
        if raster is None:
            self.label_feld_einheiten.setText(tx("schublade.feld.frei_ohne_raster"))
            self.label_teilzellen.setText("–")
            self.label_feld_frei.setText(tx("schublade.feld.keine_einsaetze"))
        else:
            self.label_feld_einheiten.setText(tx("schublade.feld.ganze_einheiten", nx=raster.nx, ny=raster.ny))
            self.label_teilzellen.setText(raster.teilzellen_text().replace(" · ", "\n"))
            frei, gesamt = pz.freie_flaeche(self.plan, self.belegung()).get(lage.id, (0, 0))
            self.label_feld_frei.setText(pz.frei_text(frei, gesamt))
        self.label_feld_tipp.setText(tx("schublade.feld.tipp"))
        self._feld_lage = lage
        self._feld_experte()

    def _wand_fuellen(self, lage: sp.WandLage) -> None:
        self.label_titel.setText(tx("schublade.titel.wand", wand=lage.id.upper()))
        self.seiten.setCurrentIndex(2)
        w = lage.wand
        self.label_wand_richtung.setText(tx("schublade.wand.verlauf_x") if w.achse == sp.X
                                         else tx("schublade.wand.verlauf_y"))
        self.label_wand_lage.setText(tx("schublade.wand.abstand_x") if w.achse == sp.X
                                     else tx("schublade.wand.abstand_y"))
        lo, hi = self.plan.wand_grenzen(lage.id)
        self.feld_wand.setRange(lo, hi)
        self.feld_wand.setValue(w.pos)
        self.label_wand_seiten.setText(sp.etikett(self.plan, lage.id).replace(" | ", "\n"))
        self.knopf_wand_entfernen.setEnabled(isinstance(w.a, sp.Feld) and isinstance(w.b, sp.Feld))
        self.aktion_wand_entfernen.setEnabled(self.knopf_wand_entfernen.isEnabled())

    def _einsatz_fuellen(self, b: pz.Belegt) -> None:
        self.label_titel.setText(self.einsatz_name(b.kennung).upper())
        self.seiten.setCurrentIndex(3)
        g, a = b.groesse, b.abdruck
        if g.flach_mm is not None:
            aussen = tx("schublade.mass", breite=mm(g.flach_mm[0]), tiefe=mm(g.flach_mm[1]))
            groesse = tx("schublade.einsatz.groesse_flach", aussen=aussen)
        else:
            aussen = tx("schublade.mass", breite=mm(g.breite * gm.RASTER_MM - gm.SPIEL_MM),
                        tiefe=mm(g.tiefe * gm.RASTER_MM - gm.SPIEL_MM))
            groesse = tx("schublade.einsatz.groesse_wert", breite=g.breite, tiefe=g.tiefe, aussen=aussen)
        self.label_e_groesse.setText(groesse if pz.FEHLT not in b.befunde else tx("schublade.einsatz.unbekannt"))
        grenze = self.schublade.innenmass.hoehe
        self.label_e_hoehe.setText(tx("schublade.einsatz.hoehe_nutzbar", hoehe=pz.hoehe_text(g), mm=mm(grenze))
                                   if grenze else pz.hoehe_text(g))
        self.label_e_drehung.setText(tx("schublade.einsatz.drehung_getauscht", drehung=b.platz.drehung)
                                     if b.platz.drehung % 180 else f"{b.platz.drehung}°")
        if b.platz.frei:
            self.label_e_lage.setText(tx("schublade.einsatz.lage_frei", feld=b.platz.feld.upper(),
                                         x=mm(b.platz.mm[0]), y=mm(b.platz.mm[1])))
        else:
            self.label_e_lage.setText(tx("schublade.einsatz.lage_wert", feld=b.platz.feld.upper(), i=b.platz.i + 1,
                                         j=b.platz.j + 1, nb=a.nb, nt=a.nt))
        namen = dict(zip(pz.SEITEN, (tx("schublade.seite.vorne"), tx("schublade.seite.rechts"),
                                     tx("schublade.seite.hinten"), tx("schublade.seite.links"))))
        werte = {rm.seite: rm for rm in pz.restmasse(b, self.belegung(), min_mm=0.0)}
        zeilen = []
        for seite in ("links", "rechts", "vorne", "hinten"):
            rm = werte.get(seite)
            if rm is None:
                continue
            zeilen.append(tx("schublade.einsatz.restmass_seite", seite=namen[seite], mm=mm(rm.mm))
                          if rm.einheiten is None else
                          tx("schublade.einsatz.restmass_seite_einheiten", seite=namen[seite], mm=mm(rm.mm),
                             n=rm.einheiten))
        self.label_e_restmass.setText("\n".join(zeilen))
        self.label_e_zahl.setText(pz.zaehl_text(*self.zaehlung(b.kennung)))
        ueber = em.ueberstand_text(dict(g.ueberstand))
        self.label_e_ueberstand.setText(tx("schublade.einsatz.ueberstand_wert", ueberstand=ueber) if ueber
                                        else tx("schublade.einsatz.ueberstand_keiner"))
        self.knopf_ueberstand.setEnabled(self.einsaetze.finden(b.kennung) is not None and not g.ist_flach)
        self.aktion_ueberstand.setEnabled(self.knopf_ueberstand.isEnabled())
        befunde = pz.befund_text(b)
        if befunde:
            befunde = befunde[0].upper() + befunde[1:]
            # nur Warnungen (Block 69): gelb
            self.label_e_befunde.setText(tx("schublade.einsatz.befund_rot", befunde=befunde) if b.rot
                                         else tx("schublade.einsatz.befund_hinweis", befunde=befunde))
        else:
            self.label_e_befunde.setText("")
        self.label_e_befunde.setVisible(bool(befunde))
        self.knopf_designer.setEnabled(self.einsaetze.finden(b.kennung) is not None)
        self.aktion_designer.setEnabled(self.knopf_designer.isEnabled())
