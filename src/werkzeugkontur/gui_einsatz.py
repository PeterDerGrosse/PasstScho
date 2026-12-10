# SPDX-License-Identifier: GPL-3.0-or-later
"""Arbeitsbereich Einsatz (Lastenheft der Suite S20 bis S23, S21a, S22a, S25, S35, S37, S39, S39a, S61, S70, S71).

Links die Bibliothek zum Ziehen, in der Mitte die Draufsicht des Bins mit 42-mm-Raster, rechts
die Eigenschaften des Einsatzes, die Liste der Werkzeuge und das gewählte Werkzeug.

Gezeichnet wird immer aus dem Datenmodell (`einsatzmodell`): nach jeder Änderung werden Taschen
und Prüfungen neu gerechnet und die Szene neu aufgebaut. Die Szene hat 1 Einheit = 1 mm und
y nach unten; ein Punkt (x, y) des Modells liegt in der Szene bei (x, −y).

Jede Änderung am Einsatz ist ein Schritt im eigenen Verlauf. Ein Schritt merkt sich den Einsatz
vorher und nachher als JSON; so braucht keine Aktion eine eigene Umkehrung. Höhen, die beim
Ablegen abgefragt werden, gehen in die Bibliothek und sind ein eigener Schritt.

Das gewählte Werkzeug hat in der Draufsicht einen Drehgriff. Beim Ziehen und Drehen prüft die Ansicht
die vorläufige Lage laufend (Steg, Wand) und färbt das Werkzeug rot; erst beim Loslassen entsteht
ein Schritt und die Szene wird neu aufgebaut. Hilfs-Items (Griff, Schilder) liegen in der Szene und
werden beim Neuaufbau mit gelöscht; Verweise darauf werden vor jeder Benutzung geprüft.

Griffmulden (S25): Im Muldenmodus (G) zieht die Maus eine Mulde von A nach B auf, ein Klick setzt eine runde. Eine
gewählte Mulde hat Griffe (Mitte verschiebt, Spitzen ändern Länge und Richtung); Vorschau beim Ziehen, ein Schritt
beim Loslassen. Beim Aufziehen und an den Spitzen rastet der Winkel der Achse wie der Drehgriff (ganze Grad, Fang an
5°-Vielfachen, mit Umschalt frei), die Länge geht in ganzen mm; ein Schild zeigt beides. Werkzeug und Mulde sind
nie zugleich gewählt. Verankerte Mulden hängen als Kinder am Werkzeug und ziehen und drehen live mit.

Formen (S37, S39): K zieht einen Kreis von der Mitte aus auf, E ein Rechteck von Ecke zu Ecke, ein Klick setzt eine Form in
Standardgröße. Liegt die Mitte über einem Werkzeug, hängt die Form als Kind an ihm und wandert mit, sonst liegt sie frei.
Griffe wie bei der Mulde: Mitte verschiebt, Ecke ändert die Größe (um die Mitte), der Kreis über dem Rechteck dreht es
(rastet wie der Drehgriff). Die Fläche ist nach Tiefe gefärbt (abziehend blau, Sockel grün) und trägt die Stufe als
Zahl; gelb gestrichelt: begrenzt.

Schnittlinien und Zonen (S36): L zeichnet eine Schnittlinie, Klicks setzen Punkte, Doppelklick oder Enter beendet sie,
Esc bricht ab. Sie hängt als Kind am Werkzeug, dessen Tasche sie durchquert; ungültig ist sie rot gestrichelt. Die
gewählte Linie hat Griffe auf ihren Punkten und in der Mitte. Beim Zeichnen und Ziehen rasten Punkte an Ecken,
Bogenenden und Bogenmitten der Taschenkante (grüner Kreis), Stücke nahe waagrecht/senkrecht zur Bin-Kante richten sich
aus (grün, Schild); Alt schaltet beides ab (Block 96). Ziehen an der Linie oder am Mittelgriff verschiebt sie ganz, mit
Umschalt nur in x oder y; quert sie danach eine andere Tasche, wandert sie dorthin. Ist ein Werkzeug (oder eine Linie oder Zone daran) gewählt, wählt ein
Klick ohne Ziehen den Teil der Tasche darunter als Zone (neu mit Stufe 0); Ziehen verschiebt das Werkzeug wie immer,
Esc geht von der Zone oder Linie zurück zum Werkzeug. Zonen sind gefärbt wie Formen, liegen aber unter ihnen und
nehmen keine Maus an.

Beschriftung (S27, S27a, S27c): T schaltet das Werkzeug „Text“, ein Klick setzt einen Text mit dem Namen des Werkzeugs,
in oder neben dessen Tasche er liegt (dann hängt er an ihm), sonst „Text“. Der gewählte Text hat Griffe: Mitte
verschiebt, Ecke ändert die Großbuchstabenhöhe, der Kreis darüber dreht ihn im 15°-Raster (mit Alt frei). Die
Zeichen sind nach ihrer Ebene gefärbt (Oberfläche grau, Boden blau); liegt der Text über einer Kante, ist sein Rahmen
rot und die Zeichen, die im Export wegfallen, sind blass. Text und Größe stehen im Eigenschaftenfeld.

Data-Matrix-Code (S27d, S27e): D schaltet das Werkzeug „Code“; ein Klick in oder neben eine Tasche setzt einen Code
mit den Katalogdaten dieses Werkzeugs (ohne Werkzeug dort geht es nicht). Er hat dieselben Griffe wie ein Text, die
Ecke stellt die Kantenlänge ein. Der Rahmen umfasst die Ruhezone; er ist rot, wenn der Code zu klein ist, über einer
Kante liegt oder eine andere Beschriftung in seiner Ruhezone steht, und gelb, wenn ein gewähltes Feld fehlt.

Bild-Überlagerung (S39a): Das freigestellte Foto eines Werkzeugs hängt als Kind unter seinem `TaschenItem` und
bekommt dieselbe Abbildung wie die Kontur (`Tasche.bild_nach_bin`); so wandert es beim Ziehen, Drehen und Spiegeln
mit. Taste B schaltet alle Bilder, ein Regler stellt die Deckkraft. Beides ist Ansicht, kein Schritt im Verlauf.
Die Bilder liegen je Eintrag zwischengespeichert, solange Datei und Lage gleich bleiben.

Neben der Draufsicht steht die 3D-Vorschau (S32, `gui_vorschau3d`); jede Änderung läuft über
`_anzeigen` und stößt sie an. Sie rechnet im Hintergrund und nur, solange sie sichtbar ist.

Überstand (S28a, S28b, Block 69): Vier Felder stellen den Überstand je Seite in mm ein, vier Auswahlen die Unterseite
je Seite („Fuß“: geschnittener Fuß im Raster, „flach“: auf Höhe der Grundplatte). Die Draufsicht zeigt den Umriss
samt Überstand und die Fläche des Überstands schraffiert; Taschen dürfen in den Überstand reichen und haben dort die
volle Tiefe. Öffnet man einen Einsatz mit Überstand nach den alten Regeln (Fase, Pfeil), nennt die Statuszeile das
einmal. Die Größenautomatik rechnet mit der größeren Fläche. Exportdateien eines Einsatzes mit
Überstand tragen „_Ueberstand“ im Namen (`export_name`).

Beim Speichern entsteht neben der JSON eine Draufsicht als PNG (`draufsicht_bild`, S74); der Reiter Einsätze im
Bereich Bibliotheken zeigt sie als Vorschaubild.

Block 84: Die Vorschau, STL und 3MF kommen aus dem Netzkern (`netzkern`). Das exakte Modell für STEP rechnet
`brep_dienst` nach jeder Änderung unbemerkt in einem eigenen Prozess. Beim Speichern liegt es als STEP neben der JSON
(`ablage.steppfad`, Stand-Schlüssel im Kopf) und ist beim nächsten Öffnen sofort da. Weicht es im Volumen um mehr
als 0,5 % vom Netz ab oder scheitert es, ist STEP gesperrt: Die Statuszeile zeigt rechts einen Hinweis
(`label_hinweis`), der Tooltip des Export-Knopfs auch. Ist es beim Export noch nicht fertig, wartet der Export mit
einem Fortschrittsfenster (STEP überspringen geht). Ist die Rechnung schnell (`VorschauSteuerung.schnell`), folgt
die 3D-Vorschau auch beim Ziehen und Drehen.

Standard-Bin und Fächer (Block 89): „Standard-Bin …“ legt einen Einsatz mit x × y gleichen Fächern in einem Schritt an.
Die Draufsicht zeichnet Trennwände (`WandItem`) und Fächer (`FachItem`) aus `Einsatz.faecher`; Klick wählt eine Wand
samt fluchtenden Stücken (Strg: nur das Stück), Ziehen verschiebt sie gerastet (`faecher.rastpunkte`, Alt frei),
Ziehen vom Innenrand zeichnet eine neue. Die Knöpfe „Wand senkrecht“ und „Wand waagrecht“ (Block 99) wählen
ein Werkzeug: Klick ins Fach setzt die Wand dort (gerastet, Alt frei) und wählt das Werkzeug wieder ab; im
Rechtsklickmenü des Fachs „… hier“ an der Klickstelle. Die Planlogik steht in `faecher.py`, hier nur Anzeige und Bedienung.

build123d wird erst beim Export oder im Rechen-Thread der Vorschau geladen (Import etwa 2 bis 8 s).
"""

from __future__ import annotations

import copy
import html
import logging
import math
import time
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Callable

import numpy as np
import shiboken6
from werkzeugkontur import gui_ansicht
from werkzeugkontur.gui_ansicht import RechtsZiehen, benutzer_bewegt_setzen, vom_benutzer_bewegt
from PySide6.QtCore import QLineF, QMimeData, QPoint, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetricsF,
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
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import ablage as ab
from . import anordnen as an
from . import brep_dienst as bdienst
from . import drucker as dr
from . import einsatzmodell as em
from . import faecher as fc
from . import faecher_elemente as fe
from . import form_scoop as fs
from . import gridmass as gm
from . import rastung as ra
from . import schubladenplan as sp
from . import schrift
from .gui_schrift import SchriftAuswahl
from . import gui_exportdialog as ged
from .gui_hilfekarte import HilfeKarte
from .gui_vorschaukarte import ROLLE_BILD, BildDelegate, VorschauKarte, werkzeug_vorschau
from .bausteine import (FELD_BESCHRIFTUNG, gruppen_zustand, Aktionsleiste, FarbbodenAuswahl, Gruppe, Inspektor, KurzLabel, SchwebendeLeiste, Segmente, chip, gefahr_knopf,
                        ghost_knopf, hauptaktion, infoleiste, sektion_label, trenner)
from .bausteine import (ExpertenLink, experten_abweichend, experten_dialog, experten_hinweise_aktualisieren,
                        experten_melder, expertenmodus_aktiv, huelle, nur_experte)
from .bibliothek import OHNE_KATEGORIE, TAG_NEU, kategorie_anzeige, TAG_NICHT_VERWENDEN, Bibliothek, BibliotheksFehler, Bildlage, Eintrag, bild_fuer_ueberlagerung
from .einsatzmodell import H2D_EINE_DUESE, Einsatz, Platzierung, Tasche
from .geometrie import kontur_abtasten
from .gui_bibliothek import BibliothekDienst, sitzung_titel, passt, qbild
from . import filter as fl
from .gui_filter import FilterKnopf
from .gui_einsatz_farben import FarbenBereich
from .gui_einsatzleiste import EinsatzLeiste
from .gui_drucken import DRUCKEN_TASTE, slicer_text
from .gui_einsatz_stand import stand_dialog
from .gui_einsatz_vorgaben import vorgaben_dialog
from . import gui_kontextmenue as km
from .gui_vorschau3d import VorschauFeld
from . import sprache
from . import stil
from .anzeigetexte import saetze
from .sprache import tx
from .stil import SCHRIFT, farbe, symbol
from .protokoll import schritt
from .verlauf import Schritt, Verlauf

log = logging.getLogger("werkzeugkontur")
MIME_KENNUNG = "application/x-werkzeugkontur-kennung"
ROLLE_KENNUNG = Qt.UserRole + 20
ROLLE_ID = Qt.UserRole + 21

EIGENSCHAFTEN_BREITE = 380      # Inspektor (bausteine.Inspektor, UI5)
VORRAT_BREITE = 232              # Bibliothek links (Entwurf Einsatz.dc.html)
# Linke Leiste (Block 146): Werkzeuge der Bibliothek oder gespeicherte Einsätze, Reihenfolge wie im Umschalter
LEISTE_WERKZEUGE, LEISTE_EINSAETZE = "werkzeuge", "einsaetze"
LEISTEN = (LEISTE_WERKZEUGE, LEISTE_EINSAETZE)
SCHRITT_MM = 1.0                 # Pfeiltaste
SCHRITT_FEIN_MM = 0.1            # Pfeiltaste mit Umschalt
VERSATZ_DUPLIKAT_MM = 10.0       # Kopie liegt so weit rechts unten vom Original
GRIFF_STIEL_PX = 28              # Drehgriff: Stiel über dem Werkzeug, Kreis am Ende
GRIFF_RADIUS_PX = 7
SCHRITT_DREHUNG_GRAD = 1.0       # Drehgriff dreht in ganzen Grad
RASTER_DREHUNG_GRAD = 5.0        # und rastet an Vielfachen davon ein …
FANG_DREHUNG_GRAD = 1.0          # … wenn er so nah daneben liegt; mit Umschalt ohne Einrasten
LIVE_ABSTAND_S = 0.05            # Prüfung beim Ziehen höchstens so oft
MULDE_GRIFF_PX = 6               # Griffe an der gewählten Griffmulde, Größe in Bildschirmpixeln
MULDE_GRIFF_MIN_PX = 3 * MULDE_GRIFF_PX   # Spitzen mindestens so weit von der Mitte, auch bei kleinem Zoom (Block 103)
MULDE_KLICK_MM = 1.0             # kürzer aufgezogen gilt als Klick: runde Mulde
MULDE_BREITE_MIN_MM = 5.0
MULDE_BREITE_MAX_MM = 60.0
MULDE_LAENGE_MAX_MM = 300.0      # Achslänge im Feld „Länge“
DECKKRAFT_STANDARD = 50          # Bild-Überlagerung (S39a), Prozent
FORM_SCHRITT_MM = 0.5            # Maße beim Aufziehen und an den Griffen, mit Umschalt 0,1 mm
FORM_SCHRITT_FEIN_MM = 0.1
FORM_MAX_MM = 300.0


def hoehe_aus_wirkung(erhoehend: bool, tiefe_mm: float) -> float:
    """Anzeigewert mit Vorzeichen (negativ = abziehend/tiefer, positiv = erhöhend). Nicht `relativ_mm` des Modells:
    das zählt umgekehrt (positiv = tiefer)."""
    return tiefe_mm if erhoehend else -tiefe_mm


def wirkung_aus_hoehe(wert: float, minimum: float = 0.0) -> tuple[bool, float]:
    """(erhoehend, tiefe_mm als Betrag) aus dem Wert mit Vorzeichen; 0 ist abziehend mit Stufe 0, der Betrag
    mindestens `minimum`."""
    return wert > 0, round(max(abs(wert), minimum), 4)
FORM_TASTEN = {em.FORM_KREIS: "K", em.FORM_RECHTECK: "E", em.FORM_LANGLOCH: "O", em.FORM_SECHSKANT: "H"}
LINIE_TASTE = "L"                # Schnittlinie zeichnen (S36)
LINIE_FANG_PX = 5.0              # so nah an einer Schnittlinie wählt ein Klick sie
LINIE_RAST_PX = 8.0              # so nah an einem Fangpunkt der Taschenkante rastet ein Punkt der Linie (Block 96)
WAND_SYMBOLE = {sp.X: "wand_senkrecht", sp.Y: "wand_waagrecht"}
KLICK_PX = 3.0                   # weniger Mausweg gilt als Klick (Teil einer Tasche wählen)
WAND_FANG_PX = 5.0               # so nah an einer Trennwand wählt ein Klick sie (Block 89)
RASTER_PUNKTE_MIN_PX = 6.0       # Rasterpunkte (Block 128) mindestens so weit auseinander, sonst nur jeder n-te
WAND_RAST_PX = 8.0               # Rastpunkt einer gezogenen Trennwand so nah: sie springt hin
WAND_KANTE_PX = 6.0              # so nah am Innenrand beginnt Ziehen eine neue Trennwand
OEFFNUNG_KANTE_PX = 6.0          # so nah an der Kante einer Öffnung wählt ein Klick sie (S24); außen mindestens die Fase
FASE_MAX_MM = 5.0                # Fase je Öffnung im Eigenschaftenfeld
TEXT_TASTE = "T"                 # Text setzen (S27a)
TEXT_RASTER_GRAD = 15.0          # Drehgriff am Text rastet so, mit Alt frei in ganzen Grad
TEXT_SCHRITT_MM = 0.5            # Großbuchstabenhöhe am Griff, mit Alt 0,1 mm
CODE_TASTE = "D"                 # Data-Matrix-Code setzen (S27d)
ZAPFEN_MIN_PX = 5.0             # Zapfen in der Draufsicht mindestens so groß (Radius in Pixeln)
ZAPFEN_TASTE = "Z"               # Zapfen an der Einlage setzen (S100, Block 131)
CODE_SCHRITT_MM = 1.0            # Kantenlänge des Codes am Griff, mit Alt 0,1 mm
ZAPFEN_ARTEN = ("zapfen", "zapfen_rand")   # Befunde je Zapfen; nur „zapfen“ macht ihn rot (S100)
CODE_ROT = {"code_klein", "code_ruhe", "scoop"}   # Befunde, die einen Code rot machen; code_feld macht ihn gelb
GROESSE_MITTIG = "mittig"       # Automatik nach Hinzufügen, Drehen, Spiegeln, Offset …
GROESSE_LAGE = "lage"           # Automatik nach Verschieben: Werkzeuge bleiben, wo sie hingezogen wurden
# Befunde, die eine Tasche rot zeichnen. Fehlende Höhe ist kein Platzproblem: sie steht in der Liste.
ROTE_ARTEN = {"steg", "wand", "ausserhalb", "tiefe"}
BREP_ENTPRELLEN_MS = 400        # so lange nach der letzten Änderung, bevor das exakte Modell angestoßen wird
BREP_ABHOLEN_MS = 200           # Takt, in dem der Designer nach dem exakten Modell schaut
EXPORT_REIHENFOLGE = ("stl", "step", "3mf", "dxf", "svg", "pdf", "json")   # Rückgabe und Meldung wie bisher
EXPORT_MERKER = "export_einsatz"   # Schlüssel der gemerkten Wahl im Export-Dialog (Block 116)
# Rechtsklick „PDF 1:1 …“ und „Kopie exportieren …“ merken unter eigenem Schlüssel; sonst öffnete „Exportieren …“
# danach nur mit PDF bzw. der Einsatz-Datei und deren Ordner
EXPORT_MERKER_PDF = "export_einsatz_pdf"
EXPORT_MERKER_KOPIE = "export_einsatz_kopie"
UEBERSTAND_ZUSATZ = "_Ueberstand"   # im Namen der Exportdateien eines Einsatzes mit Überstand (S28b)


# Anzeigetexte (Block 123): beim Aufbau aus der Texttabelle holen, nie auf Modulebene (Module laden vor der Sprachwahl)

def auswahl_hinweis() -> str:
    return tx("einsatz.auswahl.hinweis")


def auswahl_namen() -> dict[str, str]:
    """Name der Auswahl je Art (Reiter „Auswahl · …“, Chips)."""
    return {"nichts": tx("einsatz.auswahl.nichts"), "werkzeug": tx("einsatz.auswahl.werkzeug"),
            "oeffnung": tx("einsatz.auswahl.oeffnung"), "mulde": tx("einsatz.auswahl.mulde"),
            "form": tx("einsatz.auswahl.form"), "zone": tx("einsatz.auswahl.zone"),
            "linie": tx("einsatz.auswahl.linie"),
            "text": tx("einsatz.auswahl.text"), "code": tx("einsatz.auswahl.code"), "wand": tx("einsatz.auswahl.wand"),
            "fach": tx("einsatz.auswahl.fach"), "zapfen": tx("einsatz.auswahl.zapfen"),
            "mehrfach": tx("einsatz.mehrfach.name")}


def wand_namen() -> dict[str, str]:
    """Knöpfe der Wand-Werkzeuge; senkrecht = feste Koordinate x (von vorne nach hinten)."""
    return {sp.X: tx("einsatz.wand.senkrecht"), sp.Y: tx("einsatz.wand.waagrecht")}


def wand_tipps() -> dict[str, str]:
    return {sp.X: tx("einsatz.wand.senkrecht_tipp"), sp.Y: tx("einsatz.wand.waagrecht_tipp")}


def wand_tooltip() -> str:
    return tx("einsatz.wand.tooltip")


def faecher_gesperrt() -> str:
    """Tooltip der Felder, die ein Bin mit Fächern nicht hat."""
    return tx("einsatz.faecher_gesperrt")


def export_tooltip() -> str:
    return tx("einsatz.export_tooltip")


def ueberstand_alt_hinweis() -> str:
    """Satz in der Statuszeile, wenn ein Einsatz mit Überstand nach den alten Regeln geöffnet wird."""
    return tx("einsatz.ueberstand_alt_hinweis")


def _feldnamen() -> dict[str, str]:
    """Namen der Schritte, wenn sich ein Feld des Einsatzes ändert (Verlauf)."""
    return {"name": tx("einsatz.feld.name"), "breite": tx("einsatz.feld.breite"), "tiefe": tx("einsatz.feld.tiefe"),
            "hoehe": tx("einsatz.feld.hoehe"), "lippe": tx("einsatz.feld.lippe"), "boden_mm": tx("einsatz.feld.boden"),
            "tiefe_mm": tx("einsatz.feld.taschentiefe"), "offset_mm": tx("einsatz.feld.offset"),
            "fase_mm": tx("einsatz.feld.fase"), "steg_mm": tx("einsatz.feld.steg"),
            "groesse_automatisch": tx("einsatz.feld.groesse_automatisch"), "magnete": tx("einsatz.feld.magnete"),
            "schrauben": tx("einsatz.feld.schrauben"), "magnet_durchmesser_mm": tx("einsatz.feld.magnet_durchmesser"),
            "magnet_tiefe_mm": tx("einsatz.feld.magnet_tiefe"),
            "schraube_durchmesser_mm": tx("einsatz.feld.schraube_durchmesser"),
            "schraube_tiefe_mm": tx("einsatz.feld.schraube_tiefe"), "muster": tx("einsatz.feld.muster"),
            "schrift": tx("einsatz.feld.schrift"), "schrift_tiefe_mm": tx("einsatz.feld.schrift_tiefe"),
            "schrift_hoehe_mm": tx("einsatz.feld.schrift_hoehe"), "schrift_farbig": tx("einsatz.feld.schrift_farbig"),
            "label_separat": tx("einsatz.feld.label_separat"),
            "werkzeuglinie": tx("einsatz.feld.werkzeuglinie"), "linie_breite_mm": tx("einsatz.feld.linie_breite"),
            "linie_abstand_mm": tx("einsatz.feld.linie_abstand"),
            # Block 146: Rand flach, Einbau der Magnete
            "flach_rand_mm": tx("einsatz.flach.schritt_rand"), "magnet_art": tx("einsatz.magnete.schritt_einbau"),
            "boden_unter_magnet_mm": tx("einsatz.magnete.schritt_boden")}


_ALTE_NAMEN = {"AUSWAHL_HINWEIS": auswahl_hinweis, "AUSWAHL_NAMEN": auswahl_namen, "WAND_NAMEN": wand_namen,
               "WAND_TIPPS": wand_tipps, "WAND_TOOLTIP": wand_tooltip, "FAECHER_GESPERRT": faecher_gesperrt,
               "EXPORT_TOOLTIP": export_tooltip, "UEBERSTAND_ALT_HINWEIS": ueberstand_alt_hinweis,
               "FORM_NAMEN": em.form_namen}


def __getattr__(name):
    """Alte Konstanten (FAECHER_GESPERRT, UEBERSTAND_ALT_HINWEIS …) für Tests und fremde Aufrufer, in der aktiven
    Sprache."""
    if name in _ALTE_NAMEN:
        return _ALTE_NAMEN[name]()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def drehwinkel_rasten(grad: float, frei: bool = False) -> float:
    """Winkel des Drehgriffs: ganze Grad; nahe an 5°-Vielfachen rastet er dort ein (nicht mit `frei`)."""
    grad = round(grad / SCHRITT_DREHUNG_GRAD) * SCHRITT_DREHUNG_GRAD
    if not frei:
        raster = round(grad / RASTER_DREHUNG_GRAD) * RASTER_DREHUNG_GRAD
        if abs(grad - raster) <= FANG_DREHUNG_GRAD + 1e-9:
            grad = raster
    return float(grad)


def text_drehung_rasten(grad: float, frei: bool = False) -> float:
    """Winkel am Drehgriff eines Texts (S27a): Vielfache von 15°, mit `frei` ganze Grad."""
    schritt = SCHRITT_DREHUNG_GRAD if frei else TEXT_RASTER_GRAD
    return float(round(grad / schritt) * schritt) % 360


def zahl(wert: float, stellen: int = 1) -> str:
    """Zahl mit festen Nachkommastellen im Format der Sprache (`sprache.zahl`)."""
    return sprache.zahl(wert, stellen)


def _mm_kurz(wert: float) -> str:
    """Maß eines flachen Einsatzes für die Anzeige (Block 146): eine Nachkommastelle, ohne „,0“."""
    return sprache.zahl(round(float(wert), 1), 1, kuerzen=True)


def _wie_feld(wert: float) -> float:
    """Auf eine Nachkommastelle wie ein QDoubleSpinBox mit einer Stelle: kaufmännisch auf dem binären Wert (7,25 → 7,3, 2,15 → 2,1), nicht wie `round`
    oder `f"{:.1f}"` (7,2)."""
    from decimal import ROUND_HALF_UP, Decimal
    return float(Decimal(float(wert)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def werkzeughoehe_text(hoehen) -> str:
    """Graue Zeile unter einem Tiefenfeld (Nacharbeit Block 146): wirksame Höhe der Werkzeuge (Stand im Einsatz, sonst
    Bibliothek), aus der die Standardtiefe folgt; so sieht man nach einer Änderung der Tiefe, was das Werkzeug braucht.
    Eine Höhe: „Werkzeughöhe 12,0 mm“, verschiedene: kleinste bis größte, fehlende werden gezählt. Verglichen und
    gezeigt wird auf eine Stelle wie im Tiefenfeld. `None` oder ≤ 0 heißt ohne Höhe; leer ergibt einen leeren Text."""
    hoehen = list(hoehen)
    da = sorted({_wie_feld(h) for h in hoehen if h is not None and h > 0})
    ohne = sum(1 for h in hoehen if h is None or h <= 0)
    if not da:
        return tx("einsatz.werkzeughoehe.fehlt") if ohne else ""
    if len(da) == 1:
        text = tx("einsatz.werkzeughoehe.wert", hoehe=zahl(da[0]))
    else:
        text = tx("einsatz.werkzeughoehe.spanne", von=zahl(da[0]), bis=zahl(da[-1]))
    return text + (" · " + tx("einsatz.werkzeughoehe.ohne", n=ohne) if ohne else "")


_NICHT_IN_BIBLIOTHEK = object()


def werkzeug_hoehe_text(wirksam: float | None, bibliothek=_NICHT_IN_BIBLIOTHEK) -> str:
    """Zeile unter der Tiefe eines Werkzeugs: wirksame Höhe (`werkzeughoehe_text`); weicht die Höhe des Eintrags in der
    Bibliothek ab (`bibliothek`, None ohne Höhe) oder fehlt der Eintrag dort, steht das knapp dahinter."""
    text = werkzeughoehe_text([wirksam])
    if bibliothek is _NICHT_IN_BIBLIOTHEK:
        return text + " · " + tx("einsatz.werkzeughoehe.nicht_in_bibliothek")
    def norm(h):
        return None if h is None or h <= 0 else _wie_feld(h)
    if norm(bibliothek) == norm(wirksam):
        return text
    if norm(bibliothek) is None:
        return text + " · " + tx("einsatz.werkzeughoehe.bibliothek_ohne")
    return text + " · " + tx("einsatz.werkzeughoehe.bibliothek", hoehe=zahl(norm(bibliothek)))


def achse_rasten(fest: QPointF, ziel: QPointF, frei: bool = False) -> QPointF:
    """Ende einer Muldenachse von `fest` Richtung `ziel` (Szene, y nach unten): Winkel wie beim Drehgriff gerastet
    (`drehwinkel_rasten`), Länge in ganzen mm. Unter 1 mm bleibt die Mulde rund (Ende = `fest`)."""
    laenge = math.hypot(ziel.x() - fest.x(), ziel.y() - fest.y())
    if laenge < MULDE_KLICK_MM:
        return QPointF(fest)
    r = math.radians(drehwinkel_rasten(math.degrees(math.atan2(fest.y() - ziel.y(), ziel.x() - fest.x())), frei))
    laenge = float(round(laenge))
    return QPointF(fest.x() + laenge * math.cos(r), fest.y() - laenge * math.sin(r))


def achsenwinkel(a, b) -> float:
    """Richtung der Achse a–b (Bin, y nach oben) in ganzen Grad, 0 bis 179; die Richtung a→b zählt nicht."""
    grad = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return float(round(grad % 180) % 180)


def _schildzahl(wert: float) -> str:
    return sprache.zahl(round(wert, 1), 1, kuerzen=True)


def _linien_mitte(punkte: list[QPointF]) -> QPointF:
    """Ort des Mittelgriffs einer Schnittlinie: Mitte ihres längsten Stücks (nie auf einem Punktgriff)."""
    a, b = max(zip(punkte, punkte[1:]), key=lambda s: math.hypot(s[1].x() - s[0].x(), s[1].y() - s[0].y()))
    return (a + b) / 2


def stueck_text(a, b) -> str:
    """Schild zu einem Stück einer Schnittlinie (Bin): „waagrecht · 45 mm“, „senkrecht · 45 mm“ oder „37° · 45 mm“."""
    laenge = math.dist(a, b)
    art = em.ausrichtung(a, b)
    if art:
        richtung = tx("einsatz.richtung.waagrecht") if art == em.WAAGRECHT else tx("einsatz.richtung.senkrecht")
    else:
        richtung = _schildzahl(achsenwinkel(a, b)) + "°"
    return tx("einsatz.linie.stueck", richtung=richtung, laenge=_schildzahl(laenge))


def linien_ausrichtung_text(punkte) -> str:
    """Ausrichtung einer ruhenden Schnittlinie (Bin) für das Seitenfeld: je Stück waagrecht, senkrecht oder Winkel."""
    teile = [stueck_text(a, b) for a, b in zip(punkte, punkte[1:]) if math.dist(a, b) > 1e-9]
    return tx("einsatz.linie.ausrichtung", teile=tx("befunde.trenner").join(teile) if teile else "–")


def _pfad(punkte) -> QPainterPath:
    """Geschlossener Linienzug aus Punkten in mm (y nach oben) in Szenenkoordinaten."""
    pfad = QPainterPath()
    pfad.moveTo(float(punkte[0][0]), -float(punkte[0][1]))
    for x, y in punkte[1:]:
        pfad.lineTo(float(x), -float(y))
    pfad.closeSubpath()
    return pfad


def _umriss_pfad(umrisse) -> QPainterPath:
    """Gesamtumrisse (`einsatzmodell.Umriss`) mit Löchern als ein Pfad in Szenenkoordinaten."""
    pfad = QPainterPath()
    for u in umrisse:
        pfad.addPath(_pfad(u.aussen))
        for loch in u.loecher:
            pfad.addPath(_pfad(loch))
    pfad.setFillRule(Qt.OddEvenFill)
    return pfad


_UMRISSE: dict[tuple, object] = {}             # Taschenumriss je Form und Offset, relativ zur Lage
_UMRISSE_MAX = 256


def _umriss(tasche: Tasche):
    """Umriss der Tasche mit Offset, zwischengespeichert: Verschieben baut die Szene neu auf, die Form bleibt."""
    p = tasche.platzierung
    lage = (p.x_mm, p.y_mm)
    relativ = tasche.punkte - lage
    schluessel = (hash(relativ.round(4).tobytes()), len(relativ), round(tasche.rest_offset_mm, 4))
    umriss = _UMRISSE.get(schluessel)
    if umriss is None:
        if len(_UMRISSE) >= _UMRISSE_MAX:
            _UMRISSE.clear()
        umriss = _UMRISSE[schluessel] = em.offset_umriss(relativ, tasche.rest_offset_mm)
    return umriss + lage


def text_pfad(satz, zeichen_an: list[bool] | None = None) -> QPainterPath:
    """Umrisse eines gesetzten Texts (`schrift.Satz`) um den Ursprung, ungedreht, in Szenenrichtung (y nach unten);
    mit `zeichen_an` nur die Zeichen, bei denen dort True steht."""
    pfad = QPainterPath()
    for i, z in enumerate(satz.zeichen):
        if zeichen_an is not None and (i >= len(zeichen_an) or not zeichen_an[i]):
            continue
        for k in z.konturen:
            p = k.punkte(0.15)
            if len(p) >= 3:
                pfad.addPath(_pfad(p))
    pfad.setFillRule(Qt.OddEvenFill)
    return pfad


def ebene_farbe(x: em.BeschriftungImBin | None, alpha: int = 255):
    """Farbe der Zeichen nach ihrer Ebene (S27c): Oberfläche grau, Boden einer Tasche, Zone oder Form blau."""
    if x is None or x.ebene_mm is None or x.oberflaeche:
        return farbe("text_hell" if x is None or x.ebene_mm is not None else "fehler", alpha)
    return farbe("akzent", alpha)


# Vorschaubild (S74)

VORSCHAU_PX = 512                # längste Seite des PNG neben der JSON
_VORSCHAU_RAND_MM = 2.0


# Farben der Taschen (Block 101): die Werkzeugkontur orange, die Ausschnittkontur (Tasche mit Offset, das, was
# ausgeschnitten wird) grün. Ohne Offset ist die Werkzeugkontur zugleich der Ausschnitt und grün. Rot bleibt rot.
# Block 111: eigenes, satteres Grün und doppelt so dicke Linie, damit der Ausschnitt sich vom Sockelgrün (erfolg)
# abhebt; Sockel, Fang und Wände bleiben bei erfolg.
FARBE_WERKZEUG = "kontur"
FARBE_AUSSCHNITT = "ausschnitt"
LINIE_AUSSCHNITT = 2.4           # Pixel (kosmetisch), bis Block 110 1,2
LINIE_WERKZEUG = 1.0             # Pixel (kosmetisch), Werkzeugkontur ohne Foto
LINIE_BAND = 2 * LINIE_WERKZEUG  # Werkzeuglinie als Mittellinie, doppelt so dick wie die Werkzeugkontur (Block 144f)


def werkzeug_farbe(mit_offset: bool) -> str:
    """Farbname der Werkzeugkontur: orange, ohne Offset grün (dann ist sie der Ausschnitt)."""
    return FARBE_WERKZEUG if mit_offset else FARBE_AUSSCHNITT


def draufsicht_bild(einsatz: Einsatz, eintraege, px: int = VORSCHAU_PX) -> QImage:
    """Draufsicht des Bins als Bild, längste Seite `px`, Hintergrund durchsichtig: Bin mit Raster, Taschen mit
    Werkzeug, Griffmulden und Formen in den Farben der Draufsicht, ohne Auswahl, Griffe, Namen und Fotos.
    Werkzeuge, die in der Bibliothek fehlen, fehlen auch im Bild."""
    b, t = einsatz.aussen_mm
    x0, y0, x1, y1 = einsatz.koerper_rahmen      # mit Überstand größer und nicht mittig (S28a)
    rand = _VORSCHAU_RAND_MM
    massstab = px / (max(x1 - x0, y1 - y0) + 2 * rand)
    bild = QImage(max(1, round((x1 - x0 + 2 * rand) * massstab)), max(1, round((y1 - y0 + 2 * rand) * massstab)),
                  QImage.Format_ARGB32_Premultiplied)
    bild.fill(Qt.transparent)
    liste, _ = em.taschen(einsatz, eintraege)
    mulden = em.mulden_aufloesen(einsatz, liste)
    formen = em.formen_aufloesen(einsatz, liste)
    p = QPainter(bild)
    try:
        p.setRenderHint(QPainter.Antialiasing)
        # Ursprung des Bins: links der Überstand links samt Rand, oben (Szene y nach unten) der Überstand hinten
        p.translate((-x0 + rand) * massstab, (y1 + rand) * massstab)
        p.scale(massstab, massstab)
        linie = 1.5 / massstab                  # etwa 1,5 px breit, unabhängig von der Bildgröße
        umriss = QPainterPath()
        umriss.addRoundedRect(QRectF(-b / 2, -t / 2, b, t), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
        p.setPen(QPen(farbe("text_hell"), linie))
        p.setBrush(farbe("panel"))
        if einsatz.mit_ueberstand:
            p.drawPath(koerper_pfad(einsatz))
            ueberstand_zeichnen(p, einsatz, linie * 0.7)
            p.setPen(QPen(farbe("text_hell"), linie))
            p.setBrush(farbe("panel"))
        p.drawPath(umriss)
        raster = QPen(farbe("rahmen_feld"), linie * 0.7, Qt.DashLine)
        p.setPen(raster)
        rb, rt = einsatz.breite * gm.RASTER_MM, einsatz.tiefe * gm.RASTER_MM
        for i in range(1, einsatz.breite):
            x = -rb / 2 + i * gm.RASTER_MM
            p.drawLine(QPointF(x, -t / 2), QPointF(x, t / 2))
        for j in range(1, einsatz.tiefe):
            y = -rt / 2 + j * gm.RASTER_MM
            p.drawLine(QPointF(-b / 2, y), QPointF(b / 2, y))
        plan = fc.plan_fuer(einsatz)
        if plan is not None:                        # Bin mit Fächern: Innenraum und Trennwände (Block 89)
            p.setPen(QPen(farbe("text_hell"), linie * 0.7))
            p.setBrush(farbe("hintergrund"))
            p.drawPath(innenraum_pfad(einsatz))
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("text_hell"))
            ursprung = faecher_ursprung(einsatz)
            for w in plan.waende():
                p.drawRect(wand_rechteck(plan, ursprung, w))
            p.drawPath(zwickel_pfad(plan, ursprung))
        p.setPen(QPen(farbe(FARBE_AUSSCHNITT), linie * 1.6))     # Ausschnitt grün, Werkzeug orange (Block 101)
        p.setBrush(farbe(FARBE_AUSSCHNITT, 40))
        if mulden:
            for u in em.taschen_umriss_mit_mulden(liste, mulden):
                p.drawPath(_umriss_pfad([u]))
        else:
            for tasche in liste:
                p.drawPath(_pfad(_umriss(tasche)) if tasche.rest_offset_mm > 1e-6 else _pfad(tasche.punkte))
        p.setBrush(farbe(FARBE_WERKZEUG, 130))
        for tasche in liste:
            werkzeug = _pfad(tasche.punkte)
            for k in tasche.innen:
                werkzeug.addPath(_pfad(kontur_abtasten(k)))
            werkzeug.setFillRule(Qt.OddEvenFill)
            p.setPen(QPen(farbe(werkzeug_farbe(tasche.rest_offset_mm > 1e-6)), linie * 0.6))
            p.drawPath(werkzeug)
        for f in formen:
            if f.wirkungslos:
                continue
            p.setPen(QPen(stufen_farbe(f, 255), linie * 0.8))
            p.setBrush(stufen_farbe(f, 150))
            p.drawPath(_pfad(f.umriss()))
        p.setPen(Qt.NoPen)
        for x in em.beschriftungen_aufloesen(einsatz, liste, mulden_liste=mulden):
            p.setBrush(ebene_farbe(x, 230))
            p.save()
            p.translate(x.mitte[0], -x.mitte[1])
            p.rotate(-x.drehung_grad)
            p.drawPath(text_pfad(x.satz, list(x.auf_ebene)))
            p.restore()
    finally:
        p.end()
    return bild


def drucker_hinweise(einsatz: Einsatz, drucker: dr.Drucker, eintraege=None) -> list[str]:
    """Hinweise, wenn der Standarddrucker einfarbig ist und der Einsatz eine zweite Farbe will (S80). Mit `eintraege`
    nennt der Hinweis zur gefüllten Schrift nur Schrift im Bin, nicht die in Einlagen (Block 135, wie
    `drucken.fuer_drucker`)."""
    if drucker.zweifarbig:
        return []
    from . import drucken
    hinweise = []
    if einsatz.schrift == em.SCHRIFT_ZWEIFARBIG and drucken.schrift_im_bin(einsatz, eintraege):
        hinweise.append(tx("einsatz.drucker_hinweise.druckt_einfarbig_gefuellte_schrift", name=drucker.anzeige))
    if einsatz.erhaben and einsatz.schrift_farbig:
        hinweise.append(tx("einsatz.drucker_hinweise.druckt_einfarbig_schrift_oberflaeche", name=drucker.anzeige,
                           farbwechsel_text=drucken.farbwechsel_text(drucker)))
    if einsatz.boden_farbig:
        hinweise.append(tx("einsatz.drucker_hinweise.druckt_einfarbig_ohne_farbschicht", name=drucker.anzeige))
    return hinweise


def export_name(einsatz: Einsatz, schale: gm.Schale) -> str:
    """Stamm der Exportdateien: Dateiname des Einsatzes und Größe, mit Überstand dazu „_Ueberstand“ (S28b)."""
    name = f"{ab.dateiname(einsatz.name)} {schale.groesse_name()}"
    return name + (UEBERSTAND_ZUSATZ if einsatz.mit_ueberstand else "")


def ueberstand_pfad(einsatz: Einsatz) -> QPainterPath:
    """Fläche des Überstands in Szenenkoordinaten: Umriss samt Überstand ohne den Umriss des Bins."""
    b, t = einsatz.aussen_mm
    x0, y0, x1, y1 = einsatz.koerper_rahmen
    aussen = QPainterPath()
    aussen.addRoundedRect(QRectF(x0, -y1, x1 - x0, y1 - y0), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
    innen = QPainterPath()
    innen.addRoundedRect(QRectF(-b / 2, -t / 2, b, t), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
    return aussen.subtracted(innen)


def koerper_pfad(einsatz: Einsatz) -> QPainterPath:
    """Außenumriss samt Überstand in Szenenkoordinaten (y nach unten)."""
    x0, y0, x1, y1 = einsatz.koerper_rahmen
    pfad = QPainterPath()
    pfad.addRoundedRect(QRectF(x0, -y1, x1 - x0, y1 - y0), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
    return pfad


def ueberstand_zeichnen(p: QPainter, einsatz: Einsatz, linie: float | None = None) -> None:
    """Schraffur des Überstands (S28b) mit einem Painter in Szenenkoordinaten; `linie` die Strichbreite in mm
    (None: kosmetisch 1 px)."""
    if not einsatz.mit_ueberstand:
        return
    p.save()
    stift = QPen(farbe("text_hell"), linie or 1.0, Qt.DashLine)
    stift.setCosmetic(linie is None)
    p.setPen(stift)
    p.setBrush(QBrush(farbe("text_hell", 90), Qt.BDiagPattern))
    p.drawPath(ueberstand_pfad(einsatz))
    p.restore()


def vorschau_schreiben(einsatz: Einsatz, eintraege, pfad: Path) -> Path:
    """Draufsicht als PNG neben die JSON (gleicher Dateistamm). Wirft OSError, wenn das Schreiben scheitert."""
    ziel = ab.vorschaupfad(pfad)
    with stil.dunkler_satz():                   # die Datei sieht in beiden Farbmodi gleich aus (Block 120)
        bild = draufsicht_bild(einsatz, eintraege)
    if not bild.save(str(ziel), "PNG"):
        raise OSError(tx("einsatz.vorschau_schreiben.liess_nicht_schreiben", name=ziel.name))
    return ziel


# Bibliothek zum Ziehen

class Werkzeugvorrat(QListWidget):
    """Einträge der Bibliothek nach Kategorie; ein Eintrag lässt sich auf die Draufsicht ziehen."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("vorratliste")
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setFrameShape(QFrame.NoFrame)
        self.setAccessibleName(tx("einsatz.werkzeugvorrat.werkzeuge_bibliothek_ablegen_einsatz"))

    def mimeTypes(self) -> list[str]:  # noqa: N802
        return [MIME_KENNUNG]

    def mimeData(self, items) -> QMimeData:  # noqa: N802
        daten = QMimeData()
        kennungen = [i.data(ROLLE_KENNUNG) for i in items if i.data(ROLLE_KENNUNG)]
        if kennungen:
            daten.setData(MIME_KENNUNG, kennungen[0].encode("utf-8"))
        return daten


# Draufsicht

class TaschenItem(QGraphicsItem):
    """Ein platziertes Werkzeug: Tasche mit Offset (heller), Werkzeug darin (kräftiger), Name in der Mitte.

    Schneiden Griffmulden die Tasche, zeichnet es statt der Tasche den gerundeten Gesamtumriss (`umriss`); gehört
    die Gruppe zu mehreren Werkzeugen, zeichnet ihn ein `GruppenItem` und dieses Item nur das Werkzeug
    (`ohne_tasche`). Verankerte Mulden hängen als Kinder daran und wandern beim Ziehen und Drehen mit, ebenso das
    Foto (`bild`, S39a), das hinter dem Item liegt. Ist es sichtbar, ist das Werkzeug nur leicht gefüllt."""

    def __init__(self, tasche: Tasche, rot: bool, bild: tuple[QPixmap, Bildlage] | None = None,
                 bild_an: bool = True, deckkraft: float = DECKKRAFT_STANDARD / 100) -> None:
        super().__init__()
        self.id = tasche.platzierung.id
        self.rot = rot
        self.umriss: QPainterPath | None = None
        self.band: QGraphicsPathItem | None = None     # Werkzeuglinie (Block 144, `band_setzen`)
        self.ohne_tasche = False
        self.bild: QGraphicsPixmapItem | None = None
        if bild is not None:
            pix, lage = bild
            m = tasche.bild_nach_bin(lage, pix.height())
            # Modell (y nach oben) in die Szene (y nach unten): zweite Zeile negieren
            self.bild = QGraphicsPixmapItem(pix, self)
            self.bild.setTransform(QTransform(m[0, 0], -m[1, 0], m[0, 1], -m[1, 1], m[0, 2], -m[1, 2]))
            self.bild.setTransformationMode(Qt.SmoothTransformation)
            self.bild.setFlag(QGraphicsItem.ItemStacksBehindParent)
            self.bild.setAcceptedMouseButtons(Qt.NoButton)
            self.bild.setAcceptHoverEvents(False)
            self.bild_einstellen(bild_an, deckkraft)
        # Bezugspunkt der Platzierung in der Szene; Items liegen bei pos (0, 0), also auch in Item-Koordinaten
        self.drehpunkt = QPointF(tasche.platzierung.x_mm, -tasche.platzierung.y_mm)
        self.drehung = tasche.platzierung.drehung_grad
        self.setTransformOriginPoint(self.drehpunkt)
        aussen = _pfad(tasche.punkte)
        self.werkzeug = QPainterPath(aussen)
        for k in tasche.innen:
            self.werkzeug.addPath(_pfad(kontur_abtasten(k)))
        self.werkzeug.setFillRule(Qt.OddEvenFill)
        self.mit_offset = tasche.rest_offset_mm > 1e-6
        self.tasche = _pfad(_umriss(tasche)) if self.mit_offset else aussen
        self.rahmen = tasche.rahmen()             # Hüllrechteck der Tasche mit Offset im Bin (Raster, Block 128)
        self.setFlags(QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsMovable)
        self.setZValue(2)
        name = QGraphicsSimpleTextItem(tasche.eintrag.name, self)
        name.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        name.setBrush(farbe("text"))
        mitte = aussen.boundingRect().center()
        name.setPos(mitte)
        breite = name.boundingRect().width()
        name.setTransform(name.transform().translate(-breite / 2, -8))
        name.setAcceptedMouseButtons(Qt.NoButton)
        name.setZValue(5)                           # über den Griffmulden

    def bild_einstellen(self, an: bool, deckkraft: float) -> None:
        """Foto zeigen oder verbergen, Deckkraft 0 bis 1."""
        if self.bild is None:
            return
        self.bild.setVisible(an)
        self.bild.setOpacity(deckkraft)
        self.update()

    @property
    def bild_sichtbar(self) -> bool:
        return self.bild is not None and self.bild.isVisible()

    def umriss_setzen(self, pfad: QPainterPath | None) -> None:
        self.prepareGeometryChange()
        self.umriss = pfad
        self.update()

    def band_setzen(self, zuege: list | None) -> None:
        """Werkzeuglinie (Block 144) als Kind: Mittellinie des Bands in Lime, kosmetisch LINIE_BAND Pixel breit,
        auch gezoomt eine dünne Linie (Block 144f); wandert beim Ziehen und Drehen mit. `zuege`: Linienzüge im Bin
        (mm, y nach oben, `netzkern.linien_mittellinien`), geschlossene wiederholen den ersten Punkt; None oder
        leer: keine Linie."""
        if self.band is not None and shiboken6.isValid(self.band):
            self.band.setParentItem(None)
            if self.band.scene() is not None:
                self.band.scene().removeItem(self.band)
        self.band = None
        if not zuege:
            return
        pfad = QPainterPath()
        for q in zuege:
            if len(q) < 2:
                continue
            pfad.moveTo(float(q[0][0]), -float(q[0][1]))
            for x, y in q[1:]:
                pfad.lineTo(float(x), -float(y))
        self.band = QGraphicsPathItem(pfad, self)
        stift = QPen(farbe("linie"), LINIE_BAND, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        stift.setCosmetic(True)
        self.band.setPen(stift)
        self.band.setBrush(Qt.NoBrush)
        self.band.setAcceptedMouseButtons(Qt.NoButton)
        self.band.setAcceptHoverEvents(False)
        self.band.setZValue(1)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = self.tasche.boundingRect()
        if self.umriss is not None:
            r = r.united(self.umriss.boundingRect())
        return r.adjusted(-1, -1, 1, 1)

    def shape(self) -> QPainterPath:
        return self.tasche

    def stift_ausschnitt(self) -> QPen:
        """Stift der Ausschnittkontur (Tasche): grün, rot bei Befund, Akzent, wenn gewählt."""
        gewaehlt = self.isSelected()
        stift = QPen(farbe("akzent") if gewaehlt else farbe("fehler" if self.rot else FARBE_AUSSCHNITT),
                     max(2.0, LINIE_AUSSCHNITT))         # gewählt mindestens so dick wie ungewählt
        stift.setCosmetic(True)
        return stift

    def stift_werkzeug(self) -> QPen:
        """Stift der Werkzeugkontur: orange, ohne Offset grün (sie ist dann der Ausschnitt), rot bei Befund."""
        stift = QPen(farbe("fehler" if self.rot else werkzeug_farbe(self.mit_offset)),
                     1.2 if self.bild_sichtbar else LINIE_WERKZEUG)
        stift.setCosmetic(True)
        return stift

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        aus = "fehler" if self.rot else FARBE_AUSSCHNITT
        wz = "fehler" if self.rot else FARBE_WERKZEUG
        stift = self.stift_ausschnitt()
        if not self.ohne_tasche:
            p.setPen(stift)
            p.setBrush(farbe(aus, 40))
            p.drawPath(self.umriss if self.umriss is not None else self.tasche)
        elif self.isSelected():
            p.setPen(stift)
            p.setBrush(Qt.NoBrush)
            p.drawPath(self.tasche)
        p.setPen(self.stift_werkzeug())
        # Foto darunter soll sichtbar bleiben: Umriss, kaum Füllung
        p.setBrush(farbe(wz, 25 if self.bild_sichtbar else 130))
        p.drawPath(self.werkzeug)


class GruppenItem(QGraphicsPathItem):
    """Gesamtumriss einer Gruppe aus mehreren Werkzeugen und Griffmulden, die sich schneiden. Nimmt keine Maus an;
    wird beim Ziehen oder Drehen eines ihrer Werkzeuge ausgeblendet, bis die Szene neu aufgebaut ist."""

    def __init__(self, pfad: QPainterPath, ids: list[str], rot: bool, freie_mulde: bool = False) -> None:
        super().__init__(pfad)
        self.ids = list(ids)
        self.freie_mulde = freie_mulde      # eine freie Mulde zieht nicht mit: dann nie mitziehen
        self.veraltet = False
        name = "fehler" if rot else FARBE_AUSSCHNITT        # Gesamtumriss: was ausgeschnitten wird (Block 101)
        stift = QPen(farbe(name), LINIE_AUSSCHNITT)
        stift.setCosmetic(True)
        self.setPen(stift)
        self.setBrush(farbe(name, 40))
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(1)

    def veraltet_setzen(self, an: bool) -> None:
        """Beim Ziehen eines Teils der Gruppe (Block 103): der Umriss bleibt stehen, gestrichelt und ohne Füllung,
        bis der Neuaufbau ihn neu rechnet."""
        if an == self.veraltet:
            return
        self.veraltet = an
        stift = self.pen()
        stift.setStyle(Qt.DashLine if an else Qt.SolidLine)
        self.setPen(stift)
        b = self.brush().color()
        b.setAlpha(0 if an else 40)
        self.setBrush(b)


class MuldeItem(QGraphicsItem):
    """Griffmulde als halbtransparentes Langloch um die Achse a–b (Item-Koordinaten). Verankerte Mulden sind Kinder
    ihres Werkzeugs; solange es ruht, sind Item- und Szenenkoordinaten gleich. `vorschau`: beim Aufziehen."""

    def __init__(self, id: str, a: QPointF, b: QPointF, breite_mm: float, rot: bool = False,
                 platzierung_id: str | None = None, eltern: QGraphicsItem | None = None,
                 vorschau: bool = False) -> None:
        super().__init__(eltern)
        self.id = id
        self.breite = float(breite_mm)
        self.rot = rot
        self.platzierung_id = platzierung_id
        self.vorschau = vorschau
        self.a, self.b = QPointF(a), QPointF(b)
        self.pfad = QPainterPath()
        if vorschau:
            self.setAcceptedMouseButtons(Qt.NoButton)
            self.setZValue(7)
        else:
            self.setFlag(QGraphicsItem.ItemIsSelectable)
            self.setZValue(3)
        self.achse_setzen(a, b)

    def achse_setzen(self, a: QPointF, b: QPointF) -> None:
        self.prepareGeometryChange()
        self.a, self.b = QPointF(a), QPointF(b)
        self.pfad = _pfad(em.langloch((a.x(), -a.y()), (b.x(), -b.y()), self.breite))
        self.update()

    def griffpunkte(self) -> dict[str, QPointF]:
        """Griffe in Item-Koordinaten: Mitte der Achse und die beiden Spitzen des Langlochs (rund: links, rechts).
        Eine längliche Mulde hat dazu den Drehgriff (S95): Fuß am Rand links der Achse a→b (im Bin), bei einer
        Mulde von links nach rechts also oben. Eine runde Mulde hat nichts zu drehen."""
        d = self.b - self.a
        laenge = math.hypot(d.x(), d.y())
        r = self.breite / 2
        e = d / laenge if laenge > 1e-9 else QPointF(1.0, 0.0)
        mitte = (self.a + self.b) / 2
        punkte = {"a": self.a - e * r, "b": self.b + e * r, "mitte": mitte}
        if laenge > 1e-9:
            punkte["drehen"] = mitte + QPointF(e.y(), -e.x()) * r      # links der Achse (Item: y nach unten)
        return punkte

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.pfad.boundingRect().adjusted(-1, -1, 1, 1)

    def shape(self) -> QPainterPath:
        return self.pfad

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        name = "fehler" if self.rot else "link"
        gewaehlt = self.isSelected()
        stift = QPen(farbe("akzent") if gewaehlt else farbe(name), 2.0 if gewaehlt else 1.2)
        stift.setCosmetic(True)
        if self.vorschau:
            stift.setStyle(Qt.DashLine)
        p.setPen(stift)
        p.setBrush(farbe(name, 70))
        p.drawPath(self.pfad)


class MuldenGriff(QGraphicsItem):
    """Griff an der gewählten Griffmulde in Bildschirmpixeln: Quadrat in der Mitte (verschieben), Kreise an den
    Spitzen (Länge und Richtung). Zeichnet nur; die Maus wertet die Draufsicht aus. Basis der Griffe an Formen, Texten
    und Schnittlinien.

    `art` „drehen“ (S95, Block 127): Drehgriff wie am Werkzeug. `punkt` ist der Fuß des Stiels am Rand des Elements,
    `richtung` (Szene, Länge 1) zeigt von der Mitte des Elements weg; der Knauf sitzt GRIFF_STIEL_PX weiter außen.
    `achse`: Spitze einer Mulde, die bei kleinem Zoom von der Mitte wegrückt (Block 103). Sonst sitzt der Griff dort,
    wo er gezeichnet wird. `versatz_px` sagt, wo die Zeichnung relativ zu `pos()` liegt; Zeichnung, shape() und die
    Treffer der Draufsicht nutzen ihn alle."""

    def __init__(self, id: str, art: str, punkt: QPointF, mitte: QPointF | None = None,
                 richtung: QPointF | None = None, achse: bool | None = None) -> None:
        super().__init__()
        self.id = id
        self.art = art
        self.achse = (mitte is not None) if achse is None else bool(achse)
        self.mitte = QPointF(mitte) if mitte is not None else QPointF(punkt)
        self.richtung = QPointF(richtung) if richtung is not None else QPointF(1.0, 0.0)   # von der Mitte weg
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setCursor(self.zeiger())
        self.setZValue(5)
        self.setPos(punkt)

    def zeiger(self) -> Qt.CursorShape:
        """Mauszeiger über dem Griff: verschieben, drehen (offene Hand wie am Werkzeug) oder Größe."""
        return {"mitte": Qt.SizeAllCursor, "drehen": Qt.OpenHandCursor}.get(self.art, Qt.CrossCursor)

    @property
    def reichweite_px(self) -> float:
        """So nah an der gezeichneten Mitte trifft ein Klick den Griff."""
        return (GRIFF_RADIUS_PX if self.art == "drehen" else MULDE_GRIFF_PX) + 4.0

    def versatz_px(self, skala: float | None = None) -> QPointF:
        """Verschiebung der Zeichnung in Pixeln: der Knauf des Drehgriffs am Ende des Stiels; eine Spitze einer Mulde,
        die näher als MULDE_GRIFF_MIN_PX an der Mitte läge (kleine Mulde, kleiner Zoom), rückt in Richtung der Achse
        hinaus. Die Mulde selbst ändert sich nicht. Alle anderen Griffe: keine Verschiebung."""
        if self.art == "drehen":
            return self.richtung * GRIFF_STIEL_PX
        if self.art == "mitte" or not self.achse:
            return QPointF()
        if skala is None:
            sichten = self.scene().views() if self.scene() is not None else []
            skala = sichten[0].transform().m11() if sichten else 1.0
        d = self.pos() - self.mitte
        px = math.hypot(d.x(), d.y()) * abs(skala)
        if px >= MULDE_GRIFF_MIN_PX:
            return QPointF()
        return self.richtung * (MULDE_GRIFF_MIN_PX - px)

    def setPos(self, *args) -> None:  # noqa: N802
        super().setPos(*args)
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802
        if self.art == "drehen":
            r = GRIFF_STIEL_PX + GRIFF_RADIUS_PX + 4
        else:
            r = MULDE_GRIFF_PX + 2 + MULDE_GRIFF_MIN_PX
        return QRectF(-r, -r, 2 * r, 2 * r)

    def shape(self) -> QPainterPath:
        """Nur der gezeichnete Griff (für den Mauszeiger), nicht der ganze Rahmen."""
        pfad = QPainterPath()
        r = (GRIFF_RADIUS_PX + 3) if self.art == "drehen" else (MULDE_GRIFF_PX + 2)
        pfad.addEllipse(self.versatz_px(), r, r)
        return pfad

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        stift = QPen(farbe("akzent"), 2.0)
        r = MULDE_GRIFF_PX
        if self.art == "drehen":                   # Stiel vom Rand des Elements, Knauf am Ende (wie `Drehgriff`)
            stift.setWidthF(1.5)
            p.setPen(stift)
            p.drawLine(QPointF(0, 0), self.richtung * (GRIFF_STIEL_PX - GRIFF_RADIUS_PX))
            stift.setWidthF(2.0)
            p.setPen(stift)
            p.setBrush(farbe("panel"))
            p.drawEllipse(self.versatz_px(), GRIFF_RADIUS_PX, GRIFF_RADIUS_PX)
            return
        p.setPen(stift)
        p.setBrush(farbe("panel"))
        if self.art == "mitte":
            p.drawRect(QRectF(-r + 1, -r + 1, 2 * r - 2, 2 * r - 2))
        else:
            p.drawEllipse(self.versatz_px(), r, r)


def stufen_text(f: em.FormImBin) -> str:
    """Zahl an der Form in der Draufsicht: an einem Werkzeug die Stufe zum Taschenboden mit dem Vorzeichen des Felds
    „Höhe relativ“ („−3,0“ tiefer, „+2,0“ höher, Block 101a), frei die Tiefe ab Oberkante („8,0 tief“)."""
    if f.wirkungslos:
        return tx("einsatz.stufen_text.ohne_wirkung")
    if getattr(f, "im_fach", False):     # Block 136: ab dem Fachboden, mit Vorzeichen wie am Werkzeug
        hoehe = -f.stufe_fach_mm
        return f"{'−' if hoehe < -0.05 else '+'}{zahl(abs(hoehe))}"
    if f.frei:
        return tx("einsatz.stufen_text.tiefe", tiefe=zahl(f.tiefe_mm))
    hoehe = -f.relativ_mm                # relativ_mm zählt tiefer positiv, das Feld höher positiv
    return f"{'−' if hoehe < -0.05 else '+'}{zahl(abs(hoehe))}"


def stufen_farbe(f: em.FormImBin, alpha: int):
    """Füllung nach Tiefe (S39): abziehend blau, je tiefer desto kräftiger; Sockel grün, je höher desto kräftiger."""
    if getattr(f, "im_fach", False):     # Block 136: Sockel grün, vertieft blau (Zonen haben kein Fach)
        anteil = min(abs(f.stufe_fach_mm) / (10.0 if f.erhoehend else 3.0), 1.0)
        c = farbe("erfolg" if f.erhoehend else "akzent")
    elif f.erhoehend and not f.frei:
        anteil = min(abs(f.relativ_mm) / 10.0, 1.0)
        c = farbe("erfolg")
    else:
        anteil = min((f.tiefe_mm if f.frei else max(f.relativ_mm, 0.0)) / 10.0, 1.0)
        c = farbe("akzent")
    c.setAlpha(int(alpha * (0.45 + 0.55 * anteil)))
    return c


class FormItem(QGraphicsItem):
    """Form (S37) als Fläche, gefärbt nach Tiefe, mit der Stufe als Zahl. Mitte und Maße in Szenenkoordinaten;
    verankerte Formen sind Kinder ihres Werkzeugs und wandern beim Ziehen und Drehen mit. `rot`: Wand oder Steg,
    `gelb`: begrenzt oder ohne Wirkung. `vorschau`: beim Aufziehen."""

    def __init__(self, id: str, art: str, mitte: QPointF, drehung_grad: float, breite_mm: float, laenge_mm: float,
                 eckenradius_mm: float = 0.0, text: str = "", fuellung=None, rot: bool = False, gelb: bool = False,
                 platzierung_id: str | None = None, eltern: QGraphicsItem | None = None,
                 vorschau: bool = False) -> None:
        super().__init__(eltern)
        self.id = id
        self.art = art
        self.rot, self.gelb = rot, gelb
        self.entfaellt = False                      # nicht ganz in einem Fach (Block 136): rot gestrichelt
        self.lage0 = (rot, False)                   # Stand der letzten Prüfung (Live-Lage beim Ziehen, Block 136)
        self.platzierung_id = platzierung_id
        self.vorschau = vorschau
        self.seiten_gleich = False                  # Rechteck: Größengriff hält beide Seiten gleich
        self.text_oben = False                      # Zahl am oberen Rand statt in der Mitte (Mitte verdeckt)
        self.fuellung = fuellung if fuellung is not None else farbe("akzent", 80)
        self.eckenradius = float(eckenradius_mm)
        self.pfad = QPainterPath()
        self.mitte, self.drehung, self.breite, self.laenge = QPointF(mitte), 0.0, 1.0, 1.0
        # Scoop am Rechteck (Block 140): Wand im Bin-Rahmen, gewünschter Radius, wirksame Tiefe der Form; die Rampe
        # folgt beim Ziehen, Drehen und Skalieren (`setzen`), ein Klick darauf trifft die Form
        self.scoop: tuple[str, float, float] | None = None
        self.rampe: tuple[QPainterPath, QLineF, QLineF, bool] | None = None
        if vorschau:
            self.setAcceptedMouseButtons(Qt.NoButton)
            self.setZValue(7)
        else:
            self.setFlag(QGraphicsItem.ItemIsSelectable)
            self.setZValue(4)
        self.beschriftung = QGraphicsSimpleTextItem(text, self)
        self.beschriftung.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.beschriftung.setBrush(farbe("warnung") if gelb else farbe("text"))
        self.beschriftung.setAcceptedMouseButtons(Qt.NoButton)
        self.setzen(mitte, drehung_grad, breite_mm, laenge_mm)

    def setzen(self, mitte: QPointF, drehung_grad: float, breite_mm: float, laenge_mm: float) -> None:
        """Lage (Item-Koordinaten, y nach unten), Drehung (Bin, gegen den Uhrzeigersinn) und Maße."""
        self.prepareGeometryChange()
        self.mitte, self.drehung = QPointF(mitte), float(drehung_grad)
        self.breite, self.laenge = float(breite_mm), float(laenge_mm)
        if em.form_einmassig(self.art):
            self.laenge = self.breite
        r = min(self.eckenradius, min(self.breite, self.laenge) / 2)
        self.pfad = _pfad(em.form_umriss(self.art, (self.mitte.x(), -self.mitte.y()), self.drehung, self.breite,
                                         self.laenge, r))
        self._rampe_setzen()
        self._text_setzen()
        self.update()

    def scoop_setzen(self, wand: str | None, gewuenscht_mm: float = 0.0, tiefe_mm: float = 0.0) -> None:
        """Scoop des Rechtecks zeigen (Block 140; `wand` None: keiner). Wand im Bin-Rahmen der Form."""
        self.scoop = None if wand is None else (wand, float(gewuenscht_mm), float(tiefe_mm))
        self._rampe_setzen()
        self.update()

    def _rampe_setzen(self) -> None:
        """Rampe aus Wand, Radius und den aktuellen Maßen: begrenzt wie `form_scoop.lage` (Tiefe, halbe Weite)."""
        if self.scoop is None or self.art != em.FORM_RECHTECK:
            self.rampe = None
            return
        wand, gewuenscht, tiefe = self.scoop
        hb, hl = self.breite / 2, self.laenge / 2
        weite = self.laenge if wand in ("vorne", "hinten") else self.breite
        r = max(min(gewuenscht, tiefe, weite / 2), 0.0)
        ecken = {"vorne": ((-hb, -hl), (hb, -hl), (hb, -hl + r), (-hb, -hl + r)),
                 "hinten": ((-hb, hl), (hb, hl), (hb, hl - r), (-hb, hl - r)),
                 "links": ((-hb, -hl), (-hb, hl), (-hb + r, hl), (-hb + r, -hl)),
                 "rechts": ((hb, -hl), (hb, hl), (hb - r, hl), (hb - r, -hl))}[wand]
        q = [self._punkt(x, y) for x, y in ecken]
        pfad = QPainterPath(q[0])
        for punkt in q[1:]:
            pfad.lineTo(punkt)
        pfad.closeSubpath()
        self.rampe = (pfad, QLineF(q[0], q[1]), QLineF(q[3], q[2]), r >= fc.SCOOP_MIN_MM - 1e-9)

    def rampe_mitte(self) -> QPointF | None:
        """Mitte der Rampe in Item-Koordinaten (für Tests), None ohne Scoop."""
        return None if self.rampe is None else self.rampe[0].boundingRect().center()

    def _text_setzen(self) -> None:
        b = self.beschriftung.boundingRect()
        if self.text_oben:                          # innen an der oberen Kante (im Rahmen der Form)
            self.beschriftung.setPos(self._punkt(0.0, self.laenge / 2))
            self.beschriftung.setTransform(QTransform().translate(-b.width() / 2, 2))
        else:
            self.beschriftung.setPos(self.mitte)
            self.beschriftung.setTransform(QTransform().translate(-b.width() / 2, -b.height() / 2))

    def text_nach_oben(self, an: bool) -> None:
        self.text_oben = bool(an)
        self._text_setzen()

    def _punkt(self, x: float, y: float) -> QPointF:
        """Punkt im Rahmen der Form (x entlang der Breite, y nach oben) in Item-Koordinaten."""
        r = math.radians(self.drehung)
        return self.mitte + QPointF(x * math.cos(r) - y * math.sin(r), -(x * math.sin(r) + y * math.cos(r)))

    def griffpunkte(self) -> dict[str, QPointF]:
        """Mitte (verschieben), Ecke (Größe; Kreis: Rand rechts, Sechskant: rechte Flanke) und außer beim Kreis der
        Drehgriff über der Form: Fuß des Stiels an der oberen Kante, der Knauf sitzt in Pixeln darüber (S95)."""
        if self.art == em.FORM_KREIS:
            return {"mitte": QPointF(self.mitte), "groesse": self._punkt(self.breite / 2, 0.0)}
        if self.art == em.FORM_SECHSKANT:
            oben = em.form_ausdehnung(self.art, self.breite)[1] / 2
            return {"mitte": QPointF(self.mitte), "groesse": self._punkt(self.breite / 2, 0.0),
                    "drehen": self._punkt(0.0, oben)}
        return {"mitte": QPointF(self.mitte), "groesse": self._punkt(self.breite / 2, self.laenge / 2),
                "drehen": self._punkt(0.0, self.laenge / 2)}

    def drehrichtung(self) -> QPointF:
        """Nach außen über der oberen Kante (Item-Koordinaten, Länge 1): Richtung des Stiels am Drehgriff."""
        return self._punkt(0.0, 1.0) - self.mitte

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.pfad.boundingRect().adjusted(-1, -1, 1, 1)

    def shape(self) -> QPainterPath:
        return self.pfad

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        gewaehlt = self.isSelected()
        name = "fehler" if self.rot else ("warnung" if self.gelb else "link")
        stift = QPen(farbe("akzent") if gewaehlt else farbe(name), 2.0 if gewaehlt or self.rot or self.gelb else 1.2)
        stift.setCosmetic(True)
        if self.vorschau or self.gelb or self.entfaellt:
            stift.setStyle(Qt.DashLine)
        p.setPen(stift)
        p.setBrush(self.fuellung)
        p.drawPath(self.pfad)
        if self.rampe is not None:
            p.save()
            p.setClipPath(self.pfad)
            pfad, wand, fuss, wirksam = self.rampe
            rampe_malen(p, pfad, wand, fuss, gewaehlt, wirksam)
            p.restore()


class FormGriff(MuldenGriff):
    """Griff an der gewählten Form: Quadrat in der Mitte (verschieben), Kreise an der Ecke (Größe) und über der Form
    (Drehen, nur Rechteck)."""


class TextItem(QGraphicsItem):
    """Text (S27a) als Umrisse seiner Zeichen mit Rahmen. Mitte in Item-Koordinaten (verankert: Kind des Werkzeugs,
    wandert mit), Drehung im Bin. Zeichen in der Farbe ihrer Ebene, Zeichen neben der Ebene blass; über einer Kante
    ist der Rahmen rot. `hoehe` ist die Großbuchstabenhöhe; der Griff „groesse“ ändert sie."""

    GROESSE_MIN, GROESSE_MAX, GROESSE_SCHRITT = em.TEXT_HOEHE_MIN_MM, em.TEXT_HOEHE_MAX_MM, TEXT_SCHRITT_MM

    def __init__(self, id: str, text: str, mitte: QPointF, drehung_grad: float, hoehe_mm: float,
                 aufgeloest: em.BeschriftungImBin | None = None, platzierung_id: str | None = None,
                 eltern: QGraphicsItem | None = None) -> None:
        super().__init__(eltern)
        self.id = id
        self.text = text
        self.platzierung_id = platzierung_id
        self.aufgeloest = aufgeloest
        # nicht ganz in einem Fach oder auf einem Scoop (Block 136): wird nicht gebaut, rot gestrichelt wie ein
        # entfallender Zapfen
        self.entfaellt = aufgeloest is not None and aufgeloest.grund in em.FACH_GRUENDE
        self.rot = aufgeloest is not None and aufgeloest.ueber_kante or self.entfaellt
        self.lage0 = (self.rot, self.entfaellt)     # Stand der letzten Prüfung (Live-Lage beim Ziehen, Block 136)
        self.mitte, self.drehung, self.hoehe = QPointF(mitte), 0.0, 1.0
        self.pfad_an = self.pfad_weg = QPainterPath()
        self.rahmen_lokal = QRectF()
        self.umriss = QPainterPath()
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setZValue(4.5)
        self.setzen(mitte, drehung_grad, hoehe_mm)

    def setzen(self, mitte: QPointF, drehung_grad: float, hoehe_mm: float) -> None:
        """Lage (Item-Koordinaten, y nach unten), Drehung (Bin, gegen den Uhrzeigersinn) und Großbuchstabenhöhe."""
        self.prepareGeometryChange()
        self.mitte, self.drehung = QPointF(mitte), float(drehung_grad)
        self.hoehe = min(max(float(hoehe_mm), em.TEXT_HOEHE_MIN_MM), em.TEXT_HOEHE_MAX_MM)
        o = self.aufgeloest.objekt if self.aufgeloest else None
        satz = schrift.setzen(self.text, self.hoehe,                       # Systemschrift (Block 105)
                              getattr(o, "schriftart", ""), getattr(o, "schriftdatei", ""))
        an = list(self.aufgeloest.auf_ebene) if self.aufgeloest is not None else None
        gleich = (self.aufgeloest is not None and abs(self.hoehe - self.aufgeloest.objekt.hoehe_mm) < 1e-6
                  and an is not None and len(an) == len(satz.zeichen))
        lage = QTransform().translate(self.mitte.x(), self.mitte.y()).rotate(-self.drehung)
        self.pfad_an = lage.map(text_pfad(satz, an if gleich else None))
        self.pfad_weg = lage.map(text_pfad(satz, [not a for a in an])) if gleich else QPainterPath()
        x0, y0, x1, y1 = satz.rahmen
        self.rahmen_lokal = QRectF(x0, -y1, x1 - x0, y1 - y0).adjusted(-0.5, -0.5, 0.5, 0.5)
        self.umriss = lage.map(self._rechteck(self.rahmen_lokal))
        self.update()

    @staticmethod
    def _rechteck(r: QRectF) -> QPainterPath:
        pfad = QPainterPath()
        pfad.addRect(r)
        return pfad

    def _punkt(self, x: float, y: float) -> QPointF:
        """Punkt im Rahmen des Texts (x nach rechts, y nach unten wie die Szene) in Item-Koordinaten."""
        r = math.radians(self.drehung)
        return self.mitte + QPointF(x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r))

    def griffpunkte(self) -> dict[str, QPointF]:
        """Mitte (verschieben), obere rechte Ecke des Rahmens (Größe) und Drehgriff über dem Rahmen."""
        r = self.rahmen_lokal
        return {"mitte": QPointF(self.mitte), "groesse": self._punkt(r.right(), r.top()),
                "drehen": self._punkt(r.center().x(), r.top())}

    def drehrichtung(self) -> QPointF:
        """Nach außen über dem Rahmen (Item-Koordinaten, Länge 1): Richtung des Stiels am Drehgriff (S95)."""
        return self._punkt(0.0, -1.0) - self._punkt(0.0, 0.0)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.umriss.boundingRect().adjusted(-1, -1, 1, 1)

    def shape(self) -> QPainterPath:
        return self.umriss

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        gewaehlt = self.isSelected()
        p.setPen(Qt.NoPen)
        p.setBrush(ebene_farbe(self.aufgeloest, 230))
        p.drawPath(self.pfad_an)
        if not self.pfad_weg.isEmpty():
            p.setBrush(ebene_farbe(self.aufgeloest, 70))
            p.drawPath(self.pfad_weg)
        name = "fehler" if self.rot else ("akzent" if gewaehlt else "rahmen_feld")
        stift = QPen(farbe(name), 2.0 if gewaehlt or self.rot else 1.0, Qt.SolidLine if (self.rot or gewaehlt)
                     and not self.entfaellt else Qt.DashLine)
        stift.setCosmetic(True)
        p.setPen(stift)
        p.setBrush(Qt.NoBrush)
        p.drawPath(self.umriss)


    def groessen_text(self, groesse: float) -> str:
        """Schild am Griff „groesse“ beim Ziehen."""
        return tx("einsatz.groessen_text.kante", groesse=_schildzahl(groesse))


class CodeItem(TextItem):
    """Data-Matrix-Code (S27d, S27e) als Module mit Rahmen um die Ruhezone. `hoehe` ist hier die Kantenlänge ohne
    Ruhezone; der Griff „groesse“ ändert sie. Rot: zu klein, über einer Kante oder etwas in der Ruhezone; gelb: ein
    gewähltes Feld fehlt. Rot geht vor."""

    GROESSE_MIN, GROESSE_MAX, GROESSE_SCHRITT = em.CODE_KANTE_MIN_MM, em.CODE_KANTE_MAX_MM, CODE_SCHRITT_MM

    def __init__(self, id: str, mitte: QPointF, drehung_grad: float, aufgeloest: em.BeschriftungImBin,
                 rot: bool = False, gelb: bool = False, platzierung_id: str | None = None,
                 eltern: QGraphicsItem | None = None) -> None:
        super().__init__(id, "", mitte, drehung_grad, aufgeloest.objekt.kante, aufgeloest, platzierung_id, eltern)
        self.rot = bool(rot) or aufgeloest.ueber_kante or self.entfaellt
        self.gelb = bool(gelb) and not self.rot
        self.lage0 = (self.rot, self.entfaellt)

    def setzen(self, mitte: QPointF, drehung_grad: float, hoehe_mm: float) -> None:
        self.prepareGeometryChange()
        self.mitte, self.drehung = QPointF(mitte), float(drehung_grad)
        self.hoehe = min(max(float(hoehe_mm), self.GROESSE_MIN), self.GROESSE_MAX)
        x = self.aufgeloest
        satz = em.code_satz(x.objekt.inhalt(x.eintrag), round(self.hoehe, 6))
        lage = QTransform().translate(self.mitte.x(), self.mitte.y()).rotate(-self.drehung)
        self.pfad_an = lage.map(text_pfad(satz))
        self.pfad_weg = QPainterPath()
        x0, y0, x1, y1 = satz.rahmen
        self.rahmen_lokal = QRectF(x0, -y1, x1 - x0, y1 - y0)
        self.umriss = lage.map(self._rechteck(self.rahmen_lokal))
        self.update()

    def groessen_text(self, groesse: float) -> str:
        from . import datamatrix as dm
        n = dm.groesse(self.aufgeloest.objekt.inhalt(self.aufgeloest.eintrag))
        return tx("einsatz.groessen_text.kante_module", groesse=_schildzahl(groesse), n=n,
                  wert=sprache.zahl(groesse / n, 2))

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        gewaehlt = self.isSelected()
        p.setPen(Qt.NoPen)
        p.setBrush(farbe("panel", 160))                 # Ruhezone hell hinterlegt
        p.drawPath(self.umriss)
        p.setBrush(ebene_farbe(self.aufgeloest, 235))
        p.drawPath(self.pfad_an)
        name = ("fehler" if self.rot else "warnung" if self.gelb else "akzent" if gewaehlt else "rahmen_feld")
        markiert = self.rot or self.gelb or gewaehlt
        stift = QPen(farbe(name), 2.0 if markiert else 1.0, Qt.SolidLine if markiert and not self.entfaellt
                     else Qt.DashLine)
        stift.setCosmetic(True)
        p.setPen(stift)
        p.setBrush(Qt.NoBrush)
        p.drawPath(self.umriss)


class TextGriff(MuldenGriff):
    """Griff am gewählten Text: Quadrat in der Mitte (verschieben), Kreise an der Ecke (Größe) und darüber (Drehen)."""


class TextFeld(QPlainTextEdit):
    """Mehrzeiliges Feld für den Inhalt eines Texts; meldet `fertig` beim Verlassen und mit Strg+Enter, nicht bei
    jeder Taste (sonst entstünde je Buchstabe ein Schritt im Verlauf)."""

    fertig = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setTabChangesFocus(True)
        zeile = QFontMetricsF(self.font()).lineSpacing()
        self.setFixedHeight(int(zeile * schrift.MAX_ZEILEN + 14))

    def focusOutEvent(self, event) -> None:  # noqa: N802
        super().focusOutEvent(event)
        self.fertig.emit()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and event.modifiers() & Qt.ControlModifier:
            self.fertig.emit()
            event.accept()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and self.toPlainText().count("\n") >= schrift.MAX_ZEILEN - 1:
            event.accept()                          # höchstens zwei Zeilen (S27a)
            return
        super().keyPressEvent(event)


class LinieItem(QGraphicsItem):
    """Schnittlinie (S36) als Linienzug in Item-Koordinaten; Kind ihres Werkzeugs, wandert mit. Ungültig: rot
    gestrichelt. Nimmt keine Maus an, die Draufsicht wählt sie über den Abstand in Pixeln. `vorschau`: beim Zeichnen.
    Gewählt, beim Zeichnen und beim Ziehen (`bearbeitet`) sind Stücke waagrecht/senkrecht zur Bin-Kante grün."""

    def __init__(self, id: str, punkte: list[QPointF], gueltig: bool = True, platzierung_id: str | None = None,
                 eltern: QGraphicsItem | None = None, vorschau: bool = False) -> None:
        super().__init__(eltern)
        self.id = id
        self.gueltig = gueltig
        self.platzierung_id = platzierung_id
        self.vorschau = vorschau
        self.bearbeitet = False
        self.punkte: list[QPointF] = []
        self.pfad = QPainterPath()
        self.setAcceptedMouseButtons(Qt.NoButton)
        if not vorschau:
            self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setZValue(7 if vorschau else 4.5)
        self.punkte_setzen(punkte)

    def punkte_setzen(self, punkte: list[QPointF]) -> None:
        self.prepareGeometryChange()
        self.punkte = [QPointF(p) for p in punkte]
        self.pfad = QPainterPath()
        if self.punkte:
            self.pfad.moveTo(self.punkte[0])
            for p in self.punkte[1:]:
                self.pfad.lineTo(p)
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.pfad.boundingRect().adjusted(-2, -2, 2, 2)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        gewaehlt = self.isSelected()
        name = "fehler" if not self.gueltig and not self.vorschau else "text"
        stift = QPen(farbe("akzent") if gewaehlt else farbe(name), 2.4 if gewaehlt else 1.8)
        stift.setCosmetic(True)
        if self.vorschau or not self.gueltig:
            stift.setStyle(Qt.DashLine)
        p.setPen(stift)
        p.setBrush(Qt.NoBrush)
        p.drawPath(self.pfad)
        if gewaehlt or self.vorschau or self.bearbeitet:
            # Stücke waagrecht oder senkrecht zur Bin-Kante grün (Block 96); in der Szene geprüft, das Werkzeug kann
            # beim Ziehen gedreht sein
            gruen = QPen(farbe("erfolg"), stift.widthF())
            gruen.setCosmetic(True)
            gruen.setStyle(stift.style())
            p.setPen(gruen)
            for a, b in self.ausgerichtete_stuecke():
                p.drawLine(a, b)

    def ausgerichtete_stuecke(self) -> list[tuple[QPointF, QPointF]]:
        """Stücke (Item-Koordinaten), die in der Szene waagrecht oder senkrecht liegen."""
        ergebnis = []
        for a, b in zip(self.punkte, self.punkte[1:]):
            sa, sb = self.mapToScene(a), self.mapToScene(b)
            if em.ausrichtung((sa.x(), -sa.y()), (sb.x(), -sb.y())) is not None:
                ergebnis.append((a, b))
        return ergebnis


class LinienGriff(MuldenGriff):
    """Griff auf einem Punkt der gewählten Schnittlinie; `art` ist „p0“, „p1“, … oder „mitte“ (ganze Linie, Block 96,
    Index None)."""

    @property
    def index(self) -> int | None:
        return None if self.art == "mitte" else int(self.art[1:])


class FangMarke(QGraphicsItem):
    """Kleiner Kreis mit Kreuz in Erfolgsfarbe am getroffenen Fangpunkt einer Schnittlinie (Block 96), in Pixeln."""

    R = 6.0

    def __init__(self, punkt: QPointF) -> None:
        super().__init__()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(8)
        self.setPos(punkt)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = self.R + 2
        return QRectF(-r, -r, 2 * r, 2 * r)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        p.setPen(QPen(farbe("erfolg"), 2.0))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(0, 0), self.R, self.R)
        p.drawLine(QPointF(-self.R * 0.6, 0), QPointF(self.R * 0.6, 0))
        p.drawLine(QPointF(0, -self.R * 0.6), QPointF(0, self.R * 0.6))


def _modell_rechteck(r: QRectF) -> ra.Rechteck:
    """Rechteck der Szene (y nach unten) im Bin (y nach oben)."""
    return (r.left(), -r.bottom(), r.right(), -r.top())


def _szenenpunkt(p: ra.Punkt) -> QPointF:
    return QPointF(p[0], -p[1])


class RasterPunkte(QGraphicsItem):
    """Feine Punkte des Rasters über dem Bin (S96, Block 128), solange das Raster an ist. Liegt unter den Elementen,
    hat keine Form (Klicks und `itemAt` gehen durch). Rücken die Punkte enger als RASTER_PUNKTE_MIN_PX zusammen,
    zeigt es nur jeden n-ten. Gezeichnet wird eine gekachelte Fläche: eine kleine Kachel mit einem Punkt, im
    Bildschirm einmal je Vergrößerung erzeugt, füllt den sichtbaren Teil (statt Zehntausender einzelner Punkte, die
    beim Ziehen jedes Mal neu entstünden: 1-mm-Raster bei 4-facher Vergrößerung 29 ms je Bild, so unter 2 ms)."""

    def __init__(self, rahmen: QRectF, mitte: QPointF, schritt_mm: float) -> None:
        super().__init__()
        self.rahmen, self.mitte, self.schritt = QRectF(rahmen), QPointF(mitte), float(schritt_mm)
        self._kachel: tuple[tuple, QPixmap] | None = None          # (Schritt in px, Farbe) → Kachel
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setAcceptHoverEvents(False)
        self.setFlag(QGraphicsItem.ItemUsesExtendedStyleOption)
        self.setZValue(-1.4)                        # über Bin und Überstand, unter Zonen und Werkzeugen

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.rahmen

    def shape(self) -> QPainterPath:
        return QPainterPath()

    def schritt_px(self, skala: float) -> float:
        """Abstand der gezeichneten Punkte in px bei dieser Vergrößerung (ausgedünnt)."""
        schritt = self.schritt
        while schritt * skala < RASTER_PUNKTE_MIN_PX:
            schritt += self.schritt
        return schritt * skala

    def _kachel_holen(self, schritt_px: int) -> QPixmap:
        farbe_punkt = farbe("text_gedaempft", 150)
        schluessel = (schritt_px, farbe_punkt.rgba())
        if self._kachel is None or self._kachel[0] != schluessel:
            kachel = QPixmap(schritt_px, schritt_px)
            kachel.fill(Qt.transparent)
            q = QPainter(kachel)
            q.setRenderHint(QPainter.Antialiasing)
            q.setPen(Qt.NoPen)
            q.setBrush(farbe_punkt)
            q.drawEllipse(QPointF(0.0, 0.0), 1.0, 1.0)          # Punkt in der Ecke: vier Viertel ergeben ihn
            q.drawEllipse(QPointF(schritt_px, 0.0), 1.0, 1.0)
            q.drawEllipse(QPointF(0.0, schritt_px), 1.0, 1.0)
            q.drawEllipse(QPointF(schritt_px, schritt_px), 1.0, 1.0)
            q.end()
            self._kachel = (schluessel, kachel)
        return self._kachel[1]

    def paint(self, p: QPainter, option, _widget=None) -> None:
        t = p.worldTransform()
        skala = max(abs(t.m11()), 1e-9)
        r = self.rahmen.intersected(option.exposedRect)
        if r.isEmpty():
            return
        schritt = self.schritt_px(skala)
        ganz = max(int(round(schritt)), 2)
        kachel = self._kachel_holen(ganz)
        ursprung = t.map(self.mitte)
        pinsel = QBrush(kachel)
        # Kachel auf den Nullpunkt des Rasters legen und auf den genauen Abstand strecken (px nicht ganzzahlig)
        f = schritt / ganz
        pinsel.setTransform(QTransform(f, 0, 0, f, ursprung.x(), ursprung.y()))
        p.save()
        p.resetTransform()
        p.setPen(Qt.NoPen)
        p.setBrush(pinsel)
        p.drawRect(t.mapRect(r).adjusted(-1, -1, 1, 1))
        p.restore()


class RastAnzeige(QGraphicsItem):
    """Woran das gezogene Element gerade einrastet (S96, Block 128): gestrichelte Linie vom gezogenen zum
    Bezugselement mit Marken an den Enden (Kreis für Mitte, Quadrat für Kante), bei gleichen Abständen Maßpfeile mit
    dem Wert. Gezeichnet in Bildschirmpixeln, Punkte kommen als `rastung.Treffer` (Koordinaten des Bins)."""

    MARKE_PX = 4.5
    PFEIL_PX = 6.0

    def __init__(self) -> None:
        super().__init__()
        self.treffer: tuple[ra.Treffer, ...] = ()
        self._rahmen = QRectF()
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(9)

    def setzen(self, treffer, rand_mm: float) -> None:
        """Treffer zeigen; `rand_mm`: Platz für Marken und Beschriftung in mm (aus der Vergrößerung)."""
        self.prepareGeometryChange()
        self.treffer = tuple(t for t in treffer if t.linie or t.pfeile)
        punkte = [q for t in self.treffer for q in ((t.linie or ()) + tuple(e for pf in t.pfeile for e in pf))]
        if punkte:
            xs, ys = [q[0] for q in punkte], [-q[1] for q in punkte]
            self._rahmen = QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)).adjusted(
                -rand_mm, -rand_mm, rand_mm, rand_mm)
        else:
            self._rahmen = QRectF()
        self.update()

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._rahmen

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        if not self.treffer:
            return
        t = p.worldTransform()
        p.save()
        p.resetTransform()
        farbe_linie = farbe("erfolg")
        gestrichelt = QPen(farbe_linie, 1.6, Qt.DashLine)      # im hellen Modus sonst kaum zu sehen
        voll = QPen(farbe_linie, 1.2)
        for tr in self.treffer:
            if tr.linie is not None:
                a, b = (t.map(_szenenpunkt(q)) for q in tr.linie)
                p.setPen(gestrichelt)
                p.drawLine(a, b)
            p.setPen(voll)
            p.setBrush(farbe("hintergrund"))
            for q, art in tr.marken:
                m = t.map(_szenenpunkt(q))
                r = self.MARKE_PX
                if art == ra.MARKE_MITTE:
                    p.drawEllipse(m, r, r)
                else:
                    p.drawRect(QRectF(m.x() - r, m.y() - r, 2 * r, 2 * r))
            for i, pf in enumerate(tr.pfeile):
                a, b = (t.map(_szenenpunkt(q)) for q in pf)
                ort = t.map(_szenenpunkt(tr.orte[i])) if i < len(tr.orte) else None
                self._masspfeil(p, a, b, voll, tr.wert, ort)

    def _masspfeil(self, p: QPainter, a: QPointF, b: QPointF, stift: QPen, wert: float | None,
                   aussen: QPointF | None = None) -> None:
        d = b - a
        laenge = math.hypot(d.x(), d.y())
        if laenge < 1e-6:
            return
        e = d / laenge
        n = QPointF(-e.y(), e.x())
        p.setPen(stift)
        p.drawLine(a, b)
        p.setBrush(farbe("erfolg"))
        s = min(self.PFEIL_PX, laenge / 2)
        for spitze, richtung in ((a, e), (b, -e)):
            p.drawPolygon(QPolygonF([spitze, spitze + richtung * s + n * s * 0.45, spitze + richtung * s - n * s * 0.45]))
        if wert is not None:
            text = tx("einsatz.rastung.abstand", wert=_schildzahl(wert))
            mitte = (a + b) / 2
            fm = QFontMetricsF(p.font())
            breite = fm.horizontalAdvance(text)
            waagrecht = abs(e.x()) > abs(e.y())
            if aussen is not None and laenge < (breite if waagrecht else fm.height()) + 8:
                # Lücke zu schmal: Wert außerhalb der Elemente (darüber bzw. rechts daneben)
                mitte = aussen + (QPointF(0, -4) if waagrecht else QPointF(4, 0))
            # waagrechter Pfeil: Wert mittig darüber, senkrechter: rechts daneben
            ort = (QPointF(mitte.x() - breite / 2, mitte.y() - 5) if waagrecht
                   else QPointF(mitte.x() + 6, mitte.y() + fm.ascent() / 2))
            p.setPen(farbe("erfolg"))
            p.drawText(ort, text)


ZONE_MARKE_MM = 2.0              # Zone ohne Teil: kleiner Kreis um den Bezugspunkt


class ZoneItem(QGraphicsItem):
    """Zone (S36) als gefärbte Fläche ihres Teils mit der Stufe als Zahl, wie eine Form; Kind ihres Werkzeugs. Ohne
    Teil (keine gültige Linie, Bezugspunkt außerhalb, verdeckt) ein gelb gestrichelter Kreis um den Bezugspunkt.
    `stufe_null`: Stufe 0, wirkt nicht auf den Körper; dann nur gefüllt, solange gewählt (Block 111), sonst sieht
    der Teil aus wie ohne Zone. Nimmt keine Maus an: Ein Klick geht an das Werkzeug, die Draufsicht meldet ihn als
    Klick auf einen Teil."""

    def __init__(self, id: str, umriss, punkt: QPointF, text: str, fuellung, gelb: bool = False,
                 platzierung_id: str | None = None, eltern: QGraphicsItem | None = None,
                 stufe_null: bool = False) -> None:
        super().__init__(eltern)
        self.id = id
        self.gelb = gelb
        self.stufe_null = stufe_null and umriss is not None and not gelb     # gelbe Marke behält ihre Zahl
        self.platzierung_id = platzierung_id
        self.fuellung = fuellung
        self.ohne_teil = umriss is None
        if umriss is None:
            self.pfad = QPainterPath()
            self.pfad.addEllipse(punkt, ZONE_MARKE_MM, ZONE_MARKE_MM)
        else:
            self.pfad = _pfad(umriss)
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setZValue(2.5)
        self.beschriftung = QGraphicsSimpleTextItem(text, self)
        self.beschriftung.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.beschriftung.setBrush(farbe("warnung") if gelb else farbe("text"))
        self.beschriftung.setAcceptedMouseButtons(Qt.NoButton)
        b = self.beschriftung.boundingRect()
        self.beschriftung.setPos(punkt)
        self.beschriftung.setTransform(QTransform().translate(-b.width() / 2, -b.height() / 2))
        self.beschriftung.setVisible(not self.stufe_null)

    def itemChange(self, change, wert):  # noqa: N802
        # Stufe 0: Zahl nur am gewählten Teil; Qt zeichnet das Item bei Auswahlwechsel selbst neu
        if change == QGraphicsItem.ItemSelectedHasChanged and self.stufe_null:
            self.beschriftung.setVisible(bool(wert))
            self.update()
        return super().itemChange(change, wert)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.pfad.boundingRect().adjusted(-1, -1, 1, 1)

    def shape(self) -> QPainterPath:
        return self.pfad

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        gewaehlt = self.isSelected()
        name = "warnung" if self.gelb else "link"
        stift = QPen(farbe("akzent") if gewaehlt else farbe(name), 2.0 if gewaehlt or self.gelb else 1.0)
        stift.setCosmetic(True)
        if self.gelb or self.ohne_teil:
            stift.setStyle(Qt.DashLine)
        p.setPen(stift if gewaehlt or self.gelb or self.ohne_teil else Qt.NoPen)
        p.setBrush(Qt.NoBrush if self.ohne_teil or (self.stufe_null and not gewaehlt) else self.fuellung)
        p.drawPath(self.pfad)

    def gefuellt(self) -> bool:
        """Wird die Fläche gerade gefüllt gezeichnet? (für Tests, entspricht paint)"""
        return not self.ohne_teil and not (self.stufe_null and not self.isSelected())


class Drehgriff(QGraphicsItem):
    """Runder Griff an einem Stiel über dem gewählten Werkzeug, Größe in Bildschirmpixeln. Zeichnet nur;
    die Maus wertet die Draufsicht aus, damit sich kein Item beim Loslassen selbst löscht."""

    def __init__(self, id: str, drehpunkt: QPointF, anker: QPointF) -> None:
        super().__init__()
        self.id = id
        self.drehpunkt = QPointF(drehpunkt)
        self.anker = QPointF(anker)
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setCursor(Qt.OpenHandCursor)
        self.setZValue(5)
        self.setPos(self.anker)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = GRIFF_RADIUS_PX + 4
        return QRectF(-r, -GRIFF_STIEL_PX - r, 2 * r, GRIFF_STIEL_PX + r + 2)

    def shape(self) -> QPainterPath:
        pfad = QPainterPath()
        r = GRIFF_RADIUS_PX + 3                       # etwas größer als gezeichnet: leichter zu treffen
        pfad.addEllipse(QPointF(0, -GRIFF_STIEL_PX), r, r)
        return pfad

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        stift = QPen(farbe("akzent"), 1.5)
        p.setPen(stift)
        p.drawLine(QPointF(0, 0), QPointF(0, -GRIFF_STIEL_PX + GRIFF_RADIUS_PX))
        stift.setWidthF(2.0)
        p.setPen(stift)
        p.setBrush(farbe("panel"))
        p.drawEllipse(QPointF(0, -GRIFF_STIEL_PX), GRIFF_RADIUS_PX, GRIFF_RADIUS_PX)

    def drehen(self, grad: float) -> None:
        """Um `grad` gegen den Uhrzeigersinn (Modell) um den Drehpunkt mitdrehen."""
        r = math.radians(grad)
        x, y = self.anker.x() - self.drehpunkt.x(), self.drehpunkt.y() - self.anker.y()   # y nach oben
        self.setPos(self.drehpunkt + QPointF(x * math.cos(r) - y * math.sin(r), -(x * math.sin(r) + y * math.cos(r))))
        self.setRotation(-grad)

    def knauf_px(self) -> QPointF:
        """Mitte des Kreises relativ zum Anker in Bildschirmpixeln."""
        r = math.radians(self.rotation())
        return QPointF(GRIFF_STIEL_PX * math.sin(r), -GRIFF_STIEL_PX * math.cos(r))


class Schild(QGraphicsItem):
    """Kurzer Text auf Hintergrund in Bildschirmpixeln: Winkel am Griff, Hinweis beim Ziehen."""

    RAND = 5.0

    def __init__(self, warnung: bool = False) -> None:
        super().__init__()
        self.warnung = warnung
        self.zeilen: list[str] = []
        self.schrift = QFont()
        self.versatz = QPointF()
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(6)

    @property
    def text(self) -> str:
        return "\n".join(self.zeilen)

    def setzen(self, text: str, punkt: QPointF, versatz_px: QPointF) -> None:
        self.prepareGeometryChange()
        self.zeilen = text.split("\n")
        self.versatz = QPointF(versatz_px)
        self.setPos(punkt)
        self.update()

    def _rahmen(self) -> QRectF:
        m = QFontMetricsF(self.schrift)
        breite = max((m.horizontalAdvance(z) for z in self.zeilen), default=0.0)
        return QRectF(self.versatz.x(), self.versatz.y(), breite + 2 * self.RAND,
                      m.height() * len(self.zeilen) + 2 * self.RAND)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._rahmen().adjusted(-1, -1, 1, 1)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        r = self._rahmen()
        p.setPen(QPen(farbe("fehler" if self.warnung else "akzent"), 1.0))
        p.setBrush(farbe("panel", 235))
        p.drawRoundedRect(r, 4, 4)
        p.setFont(self.schrift)
        p.setPen(farbe("fehler" if self.warnung else "text"))
        m = QFontMetricsF(self.schrift)
        for i, z in enumerate(self.zeilen):
            p.drawText(QPointF(r.left() + self.RAND, r.top() + self.RAND + m.ascent() + i * m.height()), z)


# Fächer (Block 89): Trennwände und Fächer in der Draufsicht

def faecher_ursprung(einsatz: Einsatz) -> tuple[float, float]:
    """Innenecke vorne links im Koordinatensystem des Bins: Ursprung des Faecherplans."""
    raum = fc.innenraum(einsatz)
    return raum.x0, raum.y0


def innenraum_pfad(einsatz: Einsatz) -> QPainterPath:
    """Umriss des Innenraums eines Bins mit Fächern in der Szene (y nach unten)."""
    raum = fc.innenraum(einsatz)
    pfad = QPainterPath()
    r = fc.eckradius_mm()
    pfad.addRoundedRect(QRectF(raum.x0, -raum.y1, raum.breite, raum.tiefe), r, r)
    return pfad


def wand_rechteck(plan: fc.Faecherplan, ursprung: tuple[float, float], lage: sp.WandLage) -> QRectF:
    """Trennwand als Rechteck in der Szene: `faecher.wanddicke` dick um die Mittellinie (Block 140)."""
    dx, dy = ursprung
    h = fc.wanddicke(plan) / 2
    r, p = lage.rechteck, lage.wand.pos
    if lage.wand.achse == sp.X:
        return QRectF(dx + p - h, -(dy + r.y1), 2 * h, r.tiefe)
    return QRectF(dx + r.x0, -(dy + p + h), r.breite, 2 * h)


def zwickel_pfad(plan: fc.Faecherplan, ursprung: tuple[float, float]) -> QPainterPath:
    """Rundungen an den Stößen der Trennwände (Block 140) als ein Pfad in der Szene (y nach unten): je Zwickel das
    Quadrat minus Viertelkreis, ein Stück in die Wände verlängert, damit keine Naht bleibt."""
    pfad = QPainterPath()
    pfad.setFillRule(Qt.WindingFill)
    dx, dy = ursprung
    for z in fc.zwickel_im_plan(plan):
        q = z.rechteck(0.05)
        quadrat = QPainterPath()
        quadrat.addRect(QRectF(dx + q.x0, -(dy + q.y1), q.breite, q.tiefe))
        kreis = QPainterPath()
        cx, cy = z.mitte
        kreis.addEllipse(QPointF(dx + cx, -(dy + cy)), z.radius_mm, z.radius_mm)
        pfad.addPath(quadrat.subtracted(kreis))
    return pfad


def fach_rechteck(ursprung: tuple[float, float], lage: sp.FeldLage) -> QRectF:
    dx, dy = ursprung
    r = lage.rechteck
    return QRectF(dx + r.x0, -(dy + r.y1), r.breite, r.tiefe)


class WandItem(QGraphicsItem):
    """Trennwand in der Draufsicht. Nimmt keine Maus an: die Draufsicht wählt Wände über den Abstand in Pixeln.
    Gewählt akzentblau, beim Ziehen auf einem Rastpunkt grün, `vorschau` (neue Wand beim Ziehen) gestrichelt."""

    def __init__(self, id: str, rechteck: QRectF, gewaehlt: bool = False, gruen: bool = False,
                 vorschau: bool = False) -> None:
        super().__init__()
        self.id = id
        self.rechteck = QRectF(rechteck)
        self.gewaehlt = gewaehlt
        self.gruen = gruen
        self.vorschau = vorschau
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(3)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.rechteck.adjusted(-1, -1, 1, 1)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        name = "erfolg" if self.gruen else "akzent" if self.gewaehlt or self.vorschau else "text_hell"
        stift = QPen(farbe(name), 2.0 if self.gewaehlt or self.gruen else 1.0)
        stift.setCosmetic(True)
        if self.vorschau:
            stift.setStyle(Qt.DashLine)
        p.setPen(stift)
        p.setBrush(farbe(name, 120 if self.vorschau else 255))
        p.drawRect(self.rechteck)


class FachItem(QGraphicsItem):
    """Fach in der Draufsicht: lichtes Maß am unteren Rand (seit Block 136, die Mitte gehört Formen und Texten, die
    dort einrasten), gewählt hell hinterlegt. Nimmt keine Maus an."""

    def __init__(self, id: str, rechteck: QRectF, text: str, gewaehlt: bool = False) -> None:
        super().__init__()
        self.id = id
        self.rechteck = QRectF(rechteck)
        self.text = text
        self.gewaehlt = gewaehlt
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(-1)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(self.rechteck)

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        if self.gewaehlt:
            p.setPen(Qt.NoPen)
            p.setBrush(farbe("akzent", 45))
            p.drawRect(self.rechteck)
        # Text in Bildschirmpixeln, nur wenn er ins Fach passt
        abbildung = p.worldTransform()
        r = abbildung.mapRect(self.rechteck)
        m = QFontMetricsF(QFont())
        if m.horizontalAdvance(self.text) + 8 > r.width() or m.height() + 4 > r.height():
            return
        p.save()
        p.resetTransform()
        p.setPen(farbe("text_hell"))
        p.drawText(r.adjusted(4, 2, -4, -4), Qt.AlignHCenter | Qt.AlignBottom, self.text)
        p.restore()


class ScoopItem(QGraphicsItem):
    """Rampe eines Scoops in der Draufsicht (Block 136): schraffiert, an der Wand kräftig, zum Fuß hin heller, der Fuß
    gestrichelt; gewählt (Fach gewählt) akzentblau, entfallen nur gestrichelt umrandet. Nimmt keine Maus an: ein Klick
    auf die Rampe wählt ihr Fach."""

    def __init__(self, feld_id: str, rechteck: QRectF, wand: str, gewaehlt: bool = False,
                 wirksam: bool = True) -> None:
        super().__init__()
        self.id = feld_id
        self.rechteck = QRectF(rechteck)
        self.wand = wand
        self.gewaehlt = gewaehlt
        self.wirksam = wirksam
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setZValue(0)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self.rechteck.adjusted(-1, -1, 1, 1)

    def _linien(self) -> tuple[QLineF, QLineF]:
        """Linie an der Wand und am Fuß der Rampe (Szene, y nach unten: vorne ist unten)."""
        r = self.rechteck
        if self.wand == "vorne":
            return QLineF(r.bottomLeft(), r.bottomRight()), QLineF(r.topLeft(), r.topRight())
        if self.wand == "hinten":
            return QLineF(r.topLeft(), r.topRight()), QLineF(r.bottomLeft(), r.bottomRight())
        if self.wand == "links":
            return QLineF(r.topLeft(), r.bottomLeft()), QLineF(r.topRight(), r.bottomRight())
        return QLineF(r.topRight(), r.bottomRight()), QLineF(r.topLeft(), r.bottomLeft())

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        pfad = QPainterPath()
        pfad.addRect(self.rechteck)
        rampe_malen(p, pfad, *self._linien(), self.gewaehlt, self.wirksam)


def rampe_malen(p: QPainter, pfad: QPainterPath, wand: QLineF, fuss: QLineF, gewaehlt: bool, wirksam: bool) -> None:
    """Rampe eines Scoops zeichnen (Block 136, für Rechtecke Block 140): Fläche `pfad` getönt und schraffiert, an der
    Wand kräftig, zum Fuß hin heller, der Fuß gestrichelt; gewählt akzentblau, entfallen nur gestrichelt umrandet."""
    name = "akzent" if gewaehlt else "text_hell"
    if wirksam:
        verlauf = QLinearGradient(wand.center(), fuss.center())
        verlauf.setColorAt(0.0, farbe(name, 110))
        verlauf.setColorAt(1.0, farbe(name, 15))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(verlauf))
        p.drawPath(pfad)
        p.setBrush(QBrush(farbe(name, 120), Qt.BDiagPattern))
        p.drawPath(pfad)
        stift = QPen(farbe(name), 2.0)
        stift.setCosmetic(True)
        p.setPen(stift)
        p.drawLine(wand)
    stift = QPen(farbe(name), 1.0, Qt.DashLine)
    stift.setCosmetic(True)
    p.setPen(stift)
    p.setBrush(Qt.NoBrush)
    if wirksam:
        p.drawLine(fuss)
    else:
        p.drawPath(pfad)


class Legende(QWidget):
    """Kleine Legende der Farben über der Draufsicht, unten links (Block 101). Liegt auf der View, nicht im
    Viewport und nicht in der Szene: bleibt beim Zoomen und Schieben stehen; nimmt keine Maus an."""

    RAND = 8

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAccessibleName(tx("einsatz.legende.legende_farben"))
        schrift = self.font()
        schrift.setPixelSize(SCHRIFT["mini"])
        self.setFont(schrift)
        self.eintraege: list[tuple[str, str]] = []           # (Farbname, Text)
        self.hide()

    def eintraege_setzen(self, eintraege: list[tuple[str, str]]) -> None:
        self.eintraege = list(eintraege)
        fm = self.fontMetrics()
        breite = max((fm.horizontalAdvance(t) for _f, t in self.eintraege), default=0) + 34
        self.resize(breite, len(self.eintraege) * (fm.height() + 2) + 10)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(farbe("panel", 200))
        p.drawRoundedRect(QRectF(self.rect()), 6, 6)
        fm = self.fontMetrics()
        zeile = fm.height() + 2
        for i, (name, text) in enumerate(self.eintraege):
            y = 5 + i * zeile + zeile / 2
            p.setPen(QPen(farbe(name), 3.0))
            p.drawLine(QPointF(8, y), QPointF(22, y))
            p.setPen(farbe("text_hell"))
            p.drawText(QPointF(28, y + fm.ascent() / 2 - 1), text)
        p.end()


def _gedreht(v, grad: float) -> np.ndarray:
    """Vektor `v` um `grad` gegen den Uhrzeigersinn gedreht (Modell, y nach oben)."""
    a = math.radians(grad)
    c, s_ = math.cos(a), math.sin(a)
    v = np.asarray(v, dtype=float)
    return np.array((c * v[0] - s_ * v[1], s_ * v[0] + c * v[1]))


class ZapfenItem(QGraphicsItem):
    """Zapfen an der Einlage (S100, Block 131): Kreis Ø 2 mm um seine Mitte (Lage des Items, Szene, y nach unten).
    `index` ist die Stelle in `Einsatz.zapfen` (Zapfen haben keine id), `rot`: der Zapfen entfällt (Befund). Gezogen
    wird er von der Draufsicht selbst, nicht über Qt (wie Formen und Texte)."""

    RAND_MM = 0.5                               # Trefferfläche etwas größer als der Zapfen
    STIFT_PX = 3.0                              # Platz für den Rand (kosmetischer Stift bis 2,5 px)

    def __init__(self, index: int, mitte: QPointF, rot: bool = False) -> None:
        super().__init__()
        self.index = index
        self.id = index                         # wie die anderen Items (Farbwechsel merkt die Auswahl über `id`)
        self.rot = rot
        self.r = em.ZAPFEN_DURCHMESSER_MM / 2
        self._skala = 1.0                       # Pixel je mm der Ansicht, nachgeführt beim Zeichnen
        self.setPos(mitte)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setZValue(9)

    def radius(self, skala: float | None = None) -> float:
        """Gezeichneter Radius: weit herausgezoomt wenigstens ZAPFEN_MIN_PX, sonst geht der Zapfen im Bin unter."""
        return max(self.r, ZAPFEN_MIN_PX / (self._skala if skala is None else skala))

    def _treffer_radius(self) -> float:
        return max(self.radius(), self.r + self.RAND_MM)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = self._treffer_radius() + self.STIFT_PX / self._skala
        return QRectF(-r, -r, 2 * r, 2 * r)

    def shape(self) -> QPainterPath:
        pfad = QPainterPath()
        r = self._treffer_radius()
        pfad.addEllipse(QPointF(0, 0), r, r)
        return pfad

    def _skala_setzen(self, skala: float) -> None:
        if shiboken6.isValid(self) and abs(skala - self._skala) > 1e-9:
            self.prepareGeometryChange()
            self._skala = skala
            self.update()

    def paint(self, p: QPainter, _option, _widget=None) -> None:
        gewaehlt = self.isSelected()
        stift = QPen(farbe("akzent") if gewaehlt else farbe("fehler" if self.rot else "text"),
                     2.5 if gewaehlt or self.rot else 1.5)
        stift.setCosmetic(True)
        if self.rot and not gewaehlt:
            stift.setStyle(Qt.DashLine)
        p.setPen(stift)
        p.setBrush(farbe("akzent", 120) if gewaehlt else farbe("hintergrund"))   # hebt sich von der Tasche ab
        skala = max(abs(p.worldTransform().m11()), 1e-6)
        if abs(skala - self._skala) > 1e-9:     # Zoom geändert: Fläche gleich danach anpassen (nicht im Zeichnen)
            QTimer.singleShot(0, lambda: self._skala_setzen(skala))
        r = min(self.radius(skala), self.radius())   # bis dahin nie über die angemeldete Fläche hinaus
        p.drawEllipse(QPointF(0, 0), r, r)
        kreuz = QPen(farbe("text"), 1.0)
        kreuz.setCosmetic(True)
        p.setPen(kreuz)
        d = r * 0.45
        p.drawLine(QPointF(-d, 0), QPointF(d, 0))
        p.drawLine(QPointF(0, -d), QPointF(0, d))


# Mehrfachauswahl (Block 141): Arten, die ein Auswahlrahmen, Strg+Klick und Strg+A gemeinsam wählen. Wände, Fächer,
# Schnittlinien, Zonen und Öffnungen gehören nicht dazu; Linien und Zonen hängen am Werkzeug und reisen mit ihm.
AUSWAHL_ARTEN = ("tasche", "mulde", "form", "text", "zapfen")


def auswahl_paar(item: QGraphicsItem) -> tuple[str, object] | None:
    """Art und Kennung eines Items der Mehrfachauswahl, wie `Draufsicht.element_unter` sie nennt (Zapfen: Index),
    sonst None (Vorschau beim Aufziehen, Linie, Zone, Hilfs-Items)."""
    if isinstance(item, TaschenItem):
        return "tasche", item.id
    if getattr(item, "vorschau", False):
        return None
    if isinstance(item, MuldeItem):
        return "mulde", item.id
    if isinstance(item, FormItem):
        return "form", item.id
    if isinstance(item, TextItem):
        return "text", item.id
    if isinstance(item, ZapfenItem):
        return "zapfen", item.index
    return None


def auswahl_sortiert(paare) -> list[tuple[str, object]]:
    """Paare ohne Doppelte in fester Reihenfolge: nach Art, dann Kennung."""
    return sorted(set(paare), key=lambda p: (AUSWAHL_ARTEN.index(p[0]), str(p[1])))


# Gruppen (Block 141 Spur B): Abstand des Gruppenrahmens um das Hüllrechteck der Mitglieder (mm) und Strichstärken
GRUPPENRAHMEN_ABSTAND_MM = 2.0
GRUPPENRAHMEN_STRICH = 1.2
GRUPPENRAHMEN_STRICH_GEWAEHLT = 2.4


class GruppenRahmen(QGraphicsRectItem):
    """Rahmen einer dauerhaften Gruppe in der Draufsicht (Block 141 Spur B): gestrichelt in der Gruppenfarbe, gewählt
    durchgezogen und dicker. Nur Anzeige: leere Form, damit Klicks, Zeiger und Tooltips durchgehen."""

    def __init__(self, kennung: str) -> None:
        super().__init__()
        self.kennung = kennung
        self.gewaehlt = False
        self.setAcceptedMouseButtons(Qt.NoButton)
        self.setAcceptHoverEvents(False)
        self.setBrush(Qt.NoBrush)
        self.setZValue(19)
        self.gewaehlt_setzen(False)

    def gewaehlt_setzen(self, gewaehlt: bool) -> None:
        self.gewaehlt = bool(gewaehlt)
        stift = QPen(farbe("gruppe"), GRUPPENRAHMEN_STRICH_GEWAEHLT if gewaehlt else GRUPPENRAHMEN_STRICH,
                     Qt.SolidLine if gewaehlt else Qt.DashLine)
        stift.setCosmetic(True)
        self.setPen(stift)

    def shape(self) -> QPainterPath:  # noqa: D102
        return QPainterPath()


class Draufsicht(QGraphicsView):
    """Bin von oben. Nimmt Bibliothekseinträge an, meldet Ziehen und Pfeiltasten an die Ansicht."""

    abgelegt = Signal(str, float, float)        # Kennung, x und y in mm
    gezogen = Signal(list, float, float)        # Platzierungs-ids, Verschiebung in mm (y nach oben)
    pfeil = Signal(float, float)
    gezogen_live = Signal(list, float, float)   # während des Ziehens, wie `gezogen`
    gedreht_live = Signal(str, float)           # während des Drehens am Griff: id, Drehung in Grad
    gedreht = Signal(str, float)                # Griff losgelassen: id, neue Drehung in Grad
    live_ende = Signal()                        # Ziehen oder Drehen vorbei (vor `gezogen` oder `gedreht`)
    # Griffmulden (S25); Punkte in mm, Modell (y nach oben)
    mulde_aufgezogen = Signal(float, float, float, float)        # Muldenmodus: Achse a, b (a = b: rund)
    mulde_gezogen = Signal(str, str, float, float, float, float)  # Griff losgelassen: id, Griff, neue Achse a, b
    mulde_angeklickt = Signal(str)
    mulden_modus_geaendert = Signal(bool)
    # Formen (S37); Punkte in mm, Modell (y nach oben), Drehung im Bin
    form_aufgezogen = Signal(str, float, float, float, float)               # Art, Mitte x, y, Breite, Länge
    form_gezogen = Signal(str, str, float, float, float, float, float)      # id, Griff, Mitte x, y, Drehung, B, L
    form_angeklickt = Signal(str)
    form_modus_geaendert = Signal(str)                                      # Art oder "" (aus)
    # Schnittlinien und Zonen (S36); Punkte in mm, Modell (y nach oben)
    linie_gezeichnet = Signal(list)              # Linienmodus: Punkte [(x, y), …]
    linie_gezogen = Signal(str, list)            # Griff losgelassen: id, neue Punkte
    linie_angeklickt = Signal(str)
    linien_modus_geaendert = Signal(bool)
    # Beschriftung (S27); Punkte in mm, Modell (y nach oben), Drehung im Bin
    text_gesetzt = Signal(float, float)                      # Textmodus: Klick setzt einen Text hier
    text_gezogen = Signal(str, str, float, float, float, float)  # id, Griff, Mitte x, y, Drehung, Höhe
    element_live = Signal(object)               # Form, Text oder Code am Griff bewegt (Live-Lage im Fach, Block 136)
    text_angeklickt = Signal(str)
    text_modus_geaendert = Signal(bool)
    code_gesetzt = Signal(float, float)                      # Codemodus: Klick setzt einen Data-Matrix-Code hier
    code_modus_geaendert = Signal(bool)
    # Zapfen an der Einlage (S100, Block 131); Punkte in mm, Modell (y nach oben), Index in `Einsatz.zapfen`
    zapfen_gesetzt = Signal(float, float)                    # Zapfenmodus: Klick setzt einen Zapfen hier
    zapfen_gezogen = Signal(int, float, float)               # losgelassen: Index, neue Mitte
    zapfen_angeklickt = Signal(int)
    zapfen_modus_geaendert = Signal(bool)
    teil_angeklickt = Signal(str, float, float)  # Klick ohne Ziehen auf ein Werkzeug, das schon in Arbeit ist
    oeffnung_angeklickt = Signal(str, bool)      # Klick auf die Kante einer Öffnung (S24): Kennung, Strg gedrückt
    esc_gedrueckt = Signal()                     # Esc ohne laufenden Modus
    rechtsklick = Signal(QPointF)                # Rechtsklick ohne Ziehen (S88): Punkt im Viewport
    # Fächer (Block 89); Lagen in mm im Faecherplan (Ursprung Innenecke vorne links)
    wand_angeklickt = Signal(str, bool)          # Kennung der Wand, Strg gedrückt (nur dieses Stück)
    fach_angeklickt = Signal(str)                # Kennung des Fachs, "" außerhalb des Innenraums
    wand_gezogen_live = Signal(list, float)      # während des Ziehens: Wände, Lage
    wand_gezogen = Signal(list, float)           # losgelassen: Wände, neue Lage
    wand_gezeichnet = Signal(str, str, float)    # neue Wand vom Rand gezogen oder ins Fach geklickt: Fach, Achse, Lage
    wand_modus_geaendert = Signal(object)        # Werkzeug „Wand“: sp.X (senkrecht), sp.Y (waagrecht) oder None
    wand_doppelklick = Signal(str)
    wand_hinweis = Signal(str)                   # Text für die Statuszeile
    # Mehrfachauswahl (Block 141): Auswahlrahmen losgelassen (Paare (Art, id), Strg: dazu) und gemeinsames Ziehen
    # der Auswahl losgelassen (Versatz in mm, y nach oben)
    auswahl_gerahmt = Signal(list, bool)
    auswahl_gezogen = Signal(float, float)
    # Gruppen (Block 141 Spur B): Auswahl ersetzen (Klick oder Strg+Klick auf ein Mitglied) und Doppelklick auf ein
    # Mitglied einer Gruppe (Paar (Art, id))
    auswahl_gewuenscht = Signal(list)
    gruppe_doppelklick = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.szene = QGraphicsScene(self)
        self.setScene(self.szene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setAcceptDrops(True)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMinimumSize(320, 240)
        self.setAccessibleName(tx("einsatz.draufsicht.draufsicht_einsatzes"))
        # Bewegungen auch ohne gedrückte Taste: Fangmarke und Vorschau der Schnittlinie, Werkzeug „Wand“ (Block 96a).
        # Qt schaltet das sonst erst ein, wenn ein Item mit eigenem Mauszeiger in der Szene liegt.
        self.viewport().setMouseTracking(True)
        self.rahmen = QRectF(-30, -30, 60, 60)
        # Hilfs-Items: s.clear() beim Neuaufbau löscht sie, vor jeder Benutzung `_gueltig` prüfen
        self._griff: Drehgriff | None = None
        self._schild_winkel: Schild | None = None
        self._schild_hinweis: Schild | None = None
        self._drehen: dict | None = None            # laufendes Drehen am Griff
        self._live = False                          # laufendes Ziehen hat Live-Prüfungen ausgelöst
        # Griffmulden: Modus zum Aufziehen, laufendes Aufziehen, laufendes Ziehen an einem Griff
        self.wand_modus: str | None = None          # Werkzeug „Wand“ (Block 99): Achse der Wand, die ein Klick setzt
        self.mulden_modus = False
        self._mulde_neu: dict | None = None
        self._mulde_griff: dict | None = None
        self._mulden_griffe: list[MuldenGriff] = []
        self.gruppen: list[GruppenItem] = []        # setzt die Ansicht beim Aufbau
        # Formen: Modus (Art) zum Aufziehen, laufendes Aufziehen, laufendes Ziehen an einem Griff
        self.form_modus: str | None = None
        self._form_neu: dict | None = None
        self._form_griff: dict | None = None
        self._form_griffe: list[FormGriff] = []
        self._griff_zeiger = False                  # Zeiger eines Griffs gesetzt (S95), sonst der des Modus
        self._geloest: list[GruppenItem] = []       # beim Ziehen ausgeblendete Gruppen
        # Schnittlinien: Modus zum Zeichnen, laufende Linie, laufendes Ziehen an einem Punkt, Klick auf einen Teil
        self.linien_modus = False
        self._linie_neu: dict | None = None
        self._linie_griff: dict | None = None
        self._linien_griffe: list[LinienGriff] = []
        self._linien_mitte: LinienGriff | None = None   # Griff in der Mitte: ganze Linie ziehen (Block 96)
        self._fang_marke: FangMarke | None = None
        self.fang_taschen: list[em.Tasche] = []         # setzt die Ansicht beim Aufbau; liefert die Fangpunkte
        self._fang_gemerkt: tuple[list, np.ndarray] | None = None   # Liste selbst halten: id() kann wiederkehren
        self._klick: dict | None = None
        self._rechts_druck: QPointF | None = None    # Rechtsklick: Menü nur ohne Ziehen (S88)
        self._rechts_ziehen = RechtsZiehen(self, KLICK_PX)   # Rechts-Ziehen verschiebt den Ausschnitt (Block 97)
        self.legende = Legende(self)                 # Farben unten links (Block 101)
        self.linke_leiste: QWidget | None = None     # Zeichenleiste links oben (Block 116), setzt EinsatzAnsicht
        self._mulde_durchgreifen: MuldeItem | None = None   # Alt+Klick auf eine Mulde greift das Werkzeug (103)
        # Texte: Modus zum Setzen, laufendes Ziehen an einem Griff
        self.text_modus = False
        self.text_art = em.BESCHRIFTUNG_TEXT       # was der Modus setzt: Text oder Data-Matrix-Code
        self._text_griff: dict | None = None
        self._text_griffe: list[TextGriff] = []
        self.oeffnungen: list[em.Oeffnung] = []     # setzt die Ansicht beim Aufbau; Kanten sind anklickbar (S24)
        # Zapfen (Block 131): Modus zum Setzen, laufendes Ziehen eines Zapfens
        self.zapfen_modus = False
        self._zapfen_zug: dict | None = None
        # Fächer (Block 89): Plan und Ursprung setzt die Ansicht über `faecher_setzen`
        self.plan: fc.Faecherplan | None = None
        self.ursprung = (0.0, 0.0)
        self.waende_gewaehlt: set[str] = set()
        self.fach_gewaehlt: str | None = None
        self.wand_items: dict[str, WandItem] = {}
        self.fach_items: dict[str, FachItem] = {}
        self.scoop_items: dict[str, ScoopItem] = {}
        self.zwickel_item: QGraphicsPathItem | None = None   # Radius an den Stößen der Wände (Block 140)
        self.fachhoehe: float | None = None         # für die Rampen der Scoops (Block 136), setzt `faecher_setzen`
        self._wand_zug: dict | None = None          # laufendes Verschieben von Wänden
        self._wand_neu: dict | None = None          # laufendes Ziehen einer neuen Wand vom Rand
        self._schild_wand: Schild | None = None
        # Raster und Ausrichten (S96, Block 128): Schalter der Leiste, Körper und Mitte des Bins (Nullpunkt des
        # Rasters, Mittellinien; setzt die Ansicht beim Aufbau), laufendes Rasten beim Ziehen von Werkzeugen
        self.rastung: ra.Einstellungen = ra.standard()
        self.bin_rechteck: ra.Rechteck = (-21.0, -21.0, 21.0, 21.0)
        self.bin_mitte: ra.Punkt = (0.0, 0.0)
        self.ablage_frei = False                    # Alt beim Ablegen aus der Bibliothek: nicht rasten
        self.groesse_automatisch = False            # „Größe automatisch“: Raster und Mittellinien gesperrt
        self.steg_mm = 0.0                          # Mindeststeg: Fluchten über Kreuz zwischen Taschen
        self._rast_zug: dict | None = None
        self._rast_anzeige: RastAnzeige | None = None
        self._raster_punkte: RasterPunkte | None = None
        # Mehrfachauswahl (Block 141): laufender Auswahlrahmen und laufendes gemeinsames Ziehen der Auswahl
        self._auswahlrahmen: dict | None = None
        self._sammel: dict | None = None
        self._strg_druck: dict | None = None        # Strg+Druck auf ein Werkzeug: Klick schaltet, Ziehen zieht alle
        # Gruppen (Block 141 Spur B, setzt die Ansicht aus dem Modell): Kennung -> Paare der sichtbaren Mitglieder in
        # der Szene; `elementgruppen` ohne die Gruppe, in die man per Doppelklick gegangen ist. Nicht zu verwechseln
        # mit `gruppen` (GruppenItem, Taschenumrisse samt Anhang, Block 103)
        self.alle_gruppen: dict[str, frozenset] = {}
        self.elementgruppen: dict[str, frozenset] = {}
        self._gruppen_rahmen: dict[str, GruppenRahmen] = {}
        # Klick ins Leere (ohne Strg, ohne Rahmen): die Ansicht kann ihn abfangen (True), etwa um aus einer
        # betretenen Gruppe wieder die ganze Gruppe zu wählen
        self.leerklick: Callable[[], bool] | None = None

    def oeffnung_unter(self, punkt: QPointF) -> em.Oeffnung | None:
        """Öffnung, deren Kante an diesem Punkt der Szene liegt: auf der Fase außen um die Öffnung (mindestens
        OEFFNUNG_KANTE_PX breit) oder knapp innen an der Kante. Im einfachen Modus keine (Block 144: Fase je Öffnung
        gibt es nur im Expertenmodus)."""
        if not self.oeffnungen or not expertenmodus_aktiv():
            return None
        toleranz = OEFFNUNG_KANTE_PX / max(abs(self.transform().m11()), 1e-9)
        p = np.array([[punkt.x(), -punkt.y()]])
        beste, abstand_beste = None, math.inf
        for o in self.oeffnungen:
            d = float(o.abstand(p)[0])
            if -max(o.fase_mm, toleranz) <= d <= toleranz / 2 and abs(d) < abstand_beste:
                beste, abstand_beste = o, abs(d)
        return beste

    def _gueltig(self, item: QGraphicsItem | None) -> bool:
        return item is not None and shiboken6.isValid(item) and item.scene() is self.szene

    def taschenitem(self, id: str) -> TaschenItem | None:
        return next((i for i in self.szene.items() if isinstance(i, TaschenItem) and i.id == id), None)

    def muldeitem(self, id: str) -> MuldeItem | None:
        return next((i for i in self.szene.items() if isinstance(i, MuldeItem) and not i.vorschau and i.id == id),
                    None)

    def formitem(self, id: str) -> FormItem | None:
        return next((i for i in self.szene.items() if isinstance(i, FormItem) and not i.vorschau and i.id == id),
                    None)

    def linienitem(self, id: str) -> LinieItem | None:
        return next((i for i in self.szene.items() if isinstance(i, LinieItem) and not i.vorschau and i.id == id),
                    None)

    def textitem(self, id: str) -> TextItem | None:
        return next((i for i in self.szene.items() if isinstance(i, TextItem) and i.id == id), None)

    def _bewegte(self) -> list[TaschenItem]:
        return [i for i in self.szene.items() if isinstance(i, TaschenItem) and i.pos() != QPointF(0, 0)]

    def _gruppen_loesen(self, ids, versatz: QPointF | None = None) -> None:
        """Gesamtumrisse der Gruppen mit diesen Werkzeugen beim Ziehen (Block 103): ziehen alle Werkzeuge der Gruppe
        um `versatz` mit (und keine freie Mulde bleibt liegen), zieht der Umriss mit. Sonst bleibt er gestrichelt
        stehen, und die Werkzeuge zeichnen bis zum Neuaufbau ihre eigene Tasche."""
        ids = set(ids)
        for g in self.gruppen:
            if not self._gueltig(g) or not ids & set(g.ids):
                continue
            if g not in self._geloest:
                self._geloest.append(g)
            if versatz is not None and set(g.ids) <= ids and not g.freie_mulde and not g.veraltet:
                g.setPos(versatz)
                continue
            g.setPos(QPointF())
            g.veraltet_setzen(True)
            for i in g.ids:
                t = self.taschenitem(i)
                if t is not None and t.ohne_tasche:
                    t.ohne_tasche = False
                    t.update()

    def _gruppen_zurueck(self) -> None:
        for g in self._geloest:
            if self._gueltig(g):
                g.setPos(QPointF())
                g.veraltet_setzen(False)
                for i in g.ids:
                    t = self.taschenitem(i)
                    if t is not None:
                        t.ohne_tasche = True
                        t.update()
        self._geloest = []

    # Raster und Ausrichten (S96, Block 128)

    def rastung_setzen(self, einstellungen: ra.Einstellungen) -> None:
        """Schalter der Leiste übernehmen; die Rasterpunkte folgen."""
        self.rastung = einstellungen
        self.rasterpunkte_zeigen()

    @property
    def rast_wirksam(self) -> ra.Einstellungen:
        """Was wirklich rastet: mit „Größe automatisch“ ohne Raster und Mittellinien (Peter, 28.11.2026)."""
        return self.rastung.wirksam(self.groesse_automatisch)

    def einsatz_setzen(self, groesse_automatisch: bool, steg_mm: float) -> None:
        """Größenautomatik und Mindeststeg des Einsatzes (setzt die Ansicht beim Aufbau)."""
        self.groesse_automatisch, self.steg_mm = bool(groesse_automatisch), float(steg_mm)
        self.rasterpunkte_zeigen()

    def bin_setzen(self, rechteck: ra.Rechteck, mitte: ra.Punkt = (0.0, 0.0)) -> None:
        """Körper des Bins (Länge der Mittellinien, Fläche der Rasterpunkte) und seine Mitte (Nullpunkt des Rasters,
        Mittellinien), Koordinaten des Bins. Zeichnet die Rasterpunkte neu (nach dem Neuaufbau der Szene)."""
        self.bin_rechteck, self.bin_mitte = tuple(rechteck), tuple(mitte)
        self.rasterpunkte_zeigen()

    def rasterpunkte_zeigen(self) -> None:
        """Feine Rasterpunkte, solange das Raster an ist; seit Block 136 auch im Bin mit Fächern."""
        self._weg("_raster_punkte")
        if not self.rast_wirksam.raster:
            return
        x0, y0, x1, y1 = self.bin_rechteck
        self._raster_punkte = RasterPunkte(QRectF(x0, -y1, x1 - x0, y1 - y0), _szenenpunkt(self.bin_mitte),
                                           self.rastung.schritt_mm)
        self.szene.addItem(self._raster_punkte)

    @property
    def rasterpunkte(self) -> RasterPunkte | None:
        return self._raster_punkte if self._gueltig(self._raster_punkte) else None

    @property
    def rast_anzeige(self) -> RastAnzeige | None:
        return self._rast_anzeige if self._gueltig(self._rast_anzeige) else None

    def _rast_fang_mm(self) -> float:
        return ra.FANG_PX / self._px_je_mm()

    @staticmethod
    def huelle(item: QGraphicsItem) -> ra.Rechteck:
        """Hüllrechteck eines Elements im Bin: beim Werkzeug die Tasche mit Offset (`Tasche.rahmen`, wie Ausrichten und
        Ablegen; um die Lage beim Ziehen verschoben), sonst die Form des Items."""
        if isinstance(item, TaschenItem):
            d = item.scenePos()
            return ra.verschoben(item.rahmen, d.x(), -d.y())
        return _modell_rechteck(item.mapToScene(item.shape()).boundingRect())

    def rast_bezuege(self, ohne=()) -> ra.Bezuege:
        """Hüllrechtecke aller Elemente (Werkzeuge, Formen, Texte, Codes, Griffmulden) außer `ohne` und allem, was
        an diesen hängt; einmal zu Beginn eines Ziehens."""
        ohne = [o for o in ohne if o is not None]
        rechtecke, taschen = [], []
        for i in self.szene.items():
            if not isinstance(i, (TaschenItem, FormItem, TextItem, MuldeItem)) or getattr(i, "vorschau", False):
                continue
            if any(i is o or o.isAncestorOf(i) for o in ohne):
                continue
            r = self.huelle(i)
            if r[2] - r[0] > 0 or r[3] - r[1] > 0:
                rechtecke.append(r)
                taschen.append(isinstance(i, TaschenItem))
        # Bin mit Fächern (Block 136): Fachmitte und Fachrand rasten mit
        faecher = [] if self.plan is None else [(f.lichte.x0, f.lichte.y0, f.lichte.x1, f.lichte.y1)
                                                for f in fe.plan_flaechen(self.plan, self.ursprung)]
        return ra.Bezuege(rechtecke, self.bin_rechteck, self.bin_mitte, taschen=taschen, steg=self.steg_mm,
                          faecher=faecher)

    def _rast_vorbereiten(self, item: QGraphicsItem) -> dict:
        return {"huelle": self.huelle(item), "bezuege": self.rast_bezuege([item])}

    def rasten(self, rechteck: ra.Rechteck, bezuege: ra.Bezuege, frei: bool = False,
               tasche: bool = False) -> ra.Ergebnis:
        """Hüllrechteck rasten und zeigen, woran es einrastet (`tasche`: gezogen werden Werkzeuge)."""
        erg = ra.rasten(rechteck, bezuege, self.rast_wirksam, self._rast_fang_mm(), frei, tasche)
        self._rast_zeigen(erg)
        return erg

    def _zug_rasten(self, rast: dict | None, v: QPointF, frei: bool) -> QPointF:
        """Mausweg `v` (Szene) beim Verschieben eines Elements um das Einrasten seines Hüllrechtecks ergänzt."""
        if rast is None:
            return v
        erg = self.rasten(ra.verschoben(rast["huelle"], v.x(), -v.y()), rast["bezuege"], frei,
                          tasche=bool(rast.get("tasche")))
        return v + QPointF(erg.dx, -erg.dy)

    def punkt_rasten(self, punkt: QPointF, frei: bool = False, bezuege: ra.Bezuege | None = None) -> QPointF:
        """Punkt der Szene beim Anlegen rasten (Mitte eines Texts, Startpunkt einer Form oder Mulde)."""
        if frei or self.rast_wirksam.frei:
            self._weg("_rast_anzeige")
            return QPointF(punkt)
        b = bezuege if bezuege is not None else self.rast_bezuege()
        (x, y), erg = ra.punkt_rasten((punkt.x(), -punkt.y()), b, self.rast_wirksam, self._rast_fang_mm())
        self._rast_zeigen(erg)
        return QPointF(x, -y)

    def _rast_zeigen(self, erg: ra.Ergebnis) -> None:
        sichtbar = [t for t in erg.treffer if t.linie or t.pfeile]
        if not sichtbar:
            self._weg("_rast_anzeige")
            return
        if not self._gueltig(self._rast_anzeige):
            self._rast_anzeige = RastAnzeige()
            self.szene.addItem(self._rast_anzeige)
        self._rast_anzeige.setzen(sichtbar, 80 / self._px_je_mm())

    def _rast_ende(self) -> None:
        self._rast_zug = None
        self._weg("_rast_anzeige")

    def _werkzeuge_rasten(self, bewegt: list[TaschenItem], frei: bool) -> list[TaschenItem]:
        """Gezogene Werkzeuge einrasten (Gruppe: gemeinsames Hüllrechteck). Qt setzt die Lage bei jeder Bewegung aus
        Startlage und Mausweg neu; hier wird sie um den Versatz der Rastung ergänzt. Die Werkzeuge und Bezüge stehen
        ab der ersten Bewegung fest, auch wenn die gerastete Lage wieder die Startlage ist."""
        z = self._rast_zug
        if z is None:
            if not bewegt:
                return bewegt
            # vor dem Ziehen liegen Werkzeuge bei pos (0, 0) ohne Drehung: Item- gleich Szenenkoordinaten
            z = self._rast_zug = {"items": list(bewegt),
                                  "huelle": ra.huelle(i.rahmen for i in bewegt),
                                  "bezuege": self.rast_bezuege(bewegt)}
        items = [i for i in z["items"] if self._gueltig(i)]
        if not items:
            self._rast_ende()
            return bewegt
        roh = items[0].pos()
        if roh == z.get("gerastet"):
            # schon gerastet und seither nicht bewegt (Loslassen, Ereignis ohne Weg): von der ungerasteten Lage aus,
            # sonst finge eine Flucht am Rand des Fangs die schon gerastete Lage noch einmal
            roh = z["roh"]
        erg = self.rasten(ra.verschoben(z["huelle"], roh.x(), -roh.y()), z["bezuege"], frei, tasche=True)
        d = roh + QPointF(erg.dx, -erg.dy)
        z["roh"], z["gerastet"] = QPointF(roh), QPointF(d)
        for i in items:
            if i.pos() != d:
                i.setPos(d)
        return items

    # Drehgriff, Muldengriffe und Schilder

    def griff_aktualisieren(self) -> None:
        """Drehgriff an das einzige gewählte Werkzeug setzen, Muldengriffe an die einzige gewählte Mulde."""
        if (self._drehen is not None or self._mulde_griff is not None or self._form_griff is not None
                or self._linie_griff is not None or self._text_griff is not None):
            return
        if self._gueltig(self._griff):
            self.szene.removeItem(self._griff)
        self._griff = None
        for g in self._mulden_griffe + self._form_griffe + self._linien_griffe + self._text_griffe:
            if self._gueltig(g):
                self.szene.removeItem(g)
        self._weg("_linien_mitte")
        self._mulden_griffe = []
        self._form_griffe = []
        self._linien_griffe = []
        self._text_griffe = []
        if self.gruppe_aktiv():                     # Mehrfachauswahl (Block 141): keine Griffe, Ziehen bewegt alle
            return
        texte = [i for i in self.szene.selectedItems() if isinstance(i, TextItem)]
        if len(texte) == 1:
            t = texte[0]
            self._text_griffe = [self._elementgriff(TextGriff, t, art, p) for art, p in t.griffpunkte().items()]
            for g in self._text_griffe:
                self.szene.addItem(g)
        linien = [i for i in self.szene.selectedItems() if isinstance(i, LinieItem)]
        if len(linien) == 1:
            l = linien[0]
            punkte = [l.mapToScene(q) for q in l.punkte]
            self._linien_griffe = [LinienGriff(l.id, f"p{k}", q) for k, q in enumerate(punkte)]
            for g in self._linien_griffe:
                self.szene.addItem(g)
            if len(punkte) >= 2:
                self._linien_mitte = LinienGriff(l.id, "mitte", _linien_mitte(punkte))
                self.szene.addItem(self._linien_mitte)
        mulden = [i for i in self.szene.selectedItems() if isinstance(i, MuldeItem)]
        if len(mulden) == 1:
            m = mulden[0]
            self._mulden_griffe = self._mulden_griffe_bauen(m)
            for g in self._mulden_griffe:
                self.szene.addItem(g)
        formen = [i for i in self.szene.selectedItems() if isinstance(i, FormItem)]
        if len(formen) == 1:
            f = formen[0]
            self._form_griffe = [self._elementgriff(FormGriff, f, art, p) for art, p in f.griffpunkte().items()]
            for g in self._form_griffe:
                self.szene.addItem(g)
        gewaehlt = [i for i in self.szene.selectedItems() if isinstance(i, TaschenItem)]
        if len(gewaehlt) != 1:
            return
        item = gewaehlt[0]
        punkt = item.mapToScene(item.drehpunkt)
        oben = item.mapRectToScene(item.tasche.boundingRect()).top()
        self._griff = Drehgriff(item.id, punkt, QPointF(punkt.x(), oben))
        self.szene.addItem(self._griff)

    def mulden_griffe(self) -> list[MuldenGriff]:
        return [g for g in self._mulden_griffe if self._gueltig(g)]

    @staticmethod
    def _aussen(item: FormItem | TextItem) -> QPointF:
        """Richtung des Stiels am Drehgriff einer Form oder eines Texts in der Szene (Länge 1, S95)."""
        v = item.mapToScene(item.drehrichtung()) - item.mapToScene(QPointF())
        laenge = math.hypot(v.x(), v.y())
        return v / laenge if laenge > 1e-9 else QPointF(0.0, -1.0)

    def _elementgriff(self, klasse, item: FormItem | TextItem, art: str, punkt: QPointF) -> MuldenGriff:
        """Griff an einer Form oder einem Text: gezeichnet, wo er sitzt; der Drehgriff mit Stiel nach außen."""
        return klasse(item.id, art, item.mapToScene(punkt), richtung=self._aussen(item) if art == "drehen" else None,
                      achse=False)

    def _griffe_nachziehen(self, griffe: list[MuldenGriff], item: FormItem | TextItem) -> None:
        """Griffe beim Ziehen an die neue Lage der Form bzw. des Texts setzen, den Drehgriff samt Stiel."""
        punkte = item.griffpunkte()
        for g in griffe:
            if g.art in punkte:
                if g.art == "drehen":
                    g.richtung = self._aussen(item)
                g.setPos(item.mapToScene(punkte[g.art]))

    def _mulden_griffe_bauen(self, m: MuldeItem) -> list[MuldenGriff]:
        punkte = {art: m.mapToScene(p) for art, p in m.griffpunkte().items()}
        return [MuldenGriff(m.id, art, q, punkte["mitte"], self._richtung(punkte["mitte"], q, m))
                for art, q in punkte.items()]

    @staticmethod
    def _richtung(mitte: QPointF, spitze: QPointF, m: MuldeItem) -> QPointF:
        """Einheitsvektor von der Mitte zur Spitze (Szene); bei gleichem Punkt entlang der Achse."""
        d = spitze - mitte
        laenge = math.hypot(d.x(), d.y())
        if laenge < 1e-9:
            d = m.mapToScene(m.b) - m.mapToScene(m.a)
            laenge = math.hypot(d.x(), d.y())
            if laenge < 1e-9:
                return QPointF(1.0, 0.0)
        return d / laenge

    def _griff_px(self, g: MuldenGriff) -> QPointF:
        """Wo ein Griff gezeichnet ist, im Viewport (Spitzen bei kleinem Zoom hinausgerückt, Block 103; Knauf des
        Drehgriffs am Ende des Stiels, S95). Treffer und die Hilfsfunktionen für Tests rechnen nur hiermit."""
        return self.viewportTransform().map(g.pos()) + g.versatz_px(self.transform().m11())

    def _griff_unter(self, griffe: list[MuldenGriff], punkt: QPointF) -> MuldenGriff | None:
        """Nächster Griff, dessen gezeichnete Mitte in Reichweite des Viewport-Punkts liegt; bei gleichem Abstand der
        erste der Liste."""
        beste, abstand = None, math.inf
        for g in griffe:
            if not g.isVisible():
                continue
            q = self._griff_px(g)
            d = math.hypot(q.x() - punkt.x(), q.y() - punkt.y())
            if d <= g.reichweite_px and d < abstand:
                beste, abstand = g, d
        return beste

    def mulden_griff_punkt(self, art: str) -> QPointF | None:
        """Mitte eines Muldengriffs ("a", "b", "mitte") in Koordinaten des Viewports, wie gezeichnet (für Tests)."""
        g = next((g for g in self.mulden_griffe() if g.art == art), None)
        return None if g is None else self._griff_px(g)

    def _muldengriff_unter(self, punkt: QPointF) -> MuldenGriff | None:
        """Nächster Muldengriff in Reichweite des Viewport-Punkts (Abstand in Pixeln; Schilder dürfen davorliegen)."""
        return self._griff_unter(self.mulden_griffe(), punkt)

    def form_griffe(self) -> list[FormGriff]:
        return [g for g in self._form_griffe if self._gueltig(g)]

    def form_griff_punkt(self, art: str) -> QPointF | None:
        """Mitte eines Formgriffs ("mitte", "groesse", "drehen") in Koordinaten des Viewports, wie gezeichnet (für
        Tests)."""
        g = next((g for g in self.form_griffe() if g.art == art), None)
        return None if g is None else self._griff_px(g)

    def _formgriff_unter(self, punkt: QPointF) -> FormGriff | None:
        return self._griff_unter(self.form_griffe(), punkt)

    def text_griffe(self) -> list[TextGriff]:
        return [g for g in self._text_griffe if self._gueltig(g)]

    def text_griff_punkt(self, art: str) -> QPointF | None:
        """Mitte eines Textgriffs ("mitte", "groesse", "drehen") in Koordinaten des Viewports, wie gezeichnet (für
        Tests)."""
        g = next((g for g in self.text_griffe() if g.art == art), None)
        return None if g is None else self._griff_px(g)

    def _textgriff_unter(self, punkt: QPointF) -> TextGriff | None:
        return self._griff_unter(self.text_griffe(), punkt)

    def _werkzeug_unter_mulde(self, punkt: QPointF, mulde: MuldeItem) -> TaschenItem | None:
        """Werkzeug, dessen Tasche unter der Mulde am Viewport-Punkt liegt. Für den Druck danach nimmt die Mulde bis
        zum Loslassen keine Maus an, damit Qt das Werkzeug wählt und zieht (Block 103)."""
        szene = self.mapToScene(punkt.toPoint())
        for i in self.szene.items(szene):
            if isinstance(i, TaschenItem) and i.shape().contains(i.mapFromScene(szene)):
                mulde.setAcceptedMouseButtons(Qt.NoButton)
                self._mulde_durchgreifen = mulde
                return i
        return None

    def _element_vor_wand(self, maus: QPointF) -> bool:
        """Im Bin mit Fächern (Block 136): liegt unter der Maus ein Griff, eine Form, ein Text oder ein Code? Dann
        geht der Klick an das Element statt an Wand oder Fach."""
        return (self._formgriff_unter(maus) is not None or self._textgriff_unter(maus) is not None
                or isinstance(self._muldenitem_unter(maus), (FormItem, TextItem)))

    def _muldenitem_unter(self, punkt: QPointF) -> MuldeItem | FormItem | TextItem | None:
        """Oberste Mulde, Form oder oberster Text unter dem Viewport-Punkt, wenn kein Werkzeug darüber liegt. Ein
        Text liegt über dem Werkzeug, an dem er hängt, und wird auch dort getroffen."""
        for i in self.items(punkt.toPoint()):
            if isinstance(i, TextItem):
                return i
            if isinstance(i, (MuldeItem, FormItem)) and not i.vorschau:
                return i
            if isinstance(i, TaschenItem):
                return None
        return None

    def linien_griffe(self) -> list[LinienGriff]:
        return [g for g in self._linien_griffe if self._gueltig(g)]

    def linien_griff_punkt(self, index: int) -> QPointF | None:
        """Mitte des Griffs auf Punkt `index` der gewählten Linie in Koordinaten des Viewports (für Tests)."""
        g = next((g for g in self.linien_griffe() if g.index == index), None)
        return None if g is None else self._griff_px(g)

    def _liniengriff_unter(self, punkt: QPointF) -> LinienGriff | None:
        beste, abstand = None, MULDE_GRIFF_PX + 4.0
        mitte = [self._linien_mitte] if self._gueltig(self._linien_mitte) else []
        for g in self.linien_griffe() + mitte:      # Punktgriffe zuerst: bei gleichem Abstand gewinnen sie
            p = self._griff_px(g)
            d = math.hypot(p.x() - punkt.x(), p.y() - punkt.y())
            if d < abstand or (beste is None and d <= abstand):
                beste, abstand = g, d
        return beste

    def _linie_unter(self, punkt: QPointF) -> LinieItem | None:
        """Schnittlinie, die höchstens LINIE_FANG_PX vom Viewport-Punkt entfernt verläuft."""
        beste, abstand = None, LINIE_FANG_PX
        for item in self.szene.items():
            if not isinstance(item, LinieItem) or item.vorschau or not item.isVisible():
                continue
            q = [self.viewportTransform().map(item.mapToScene(p)) for p in item.punkte]
            for a, b in zip(q, q[1:]):
                d = b - a
                laenge2 = d.x() ** 2 + d.y() ** 2
                t = 0.0
                if laenge2 > 1e-9:
                    t = min(max(((punkt - a).x() * d.x() + (punkt - a).y() * d.y()) / laenge2, 0.0), 1.0)
                n = a + d * t
                abst = math.hypot(punkt.x() - n.x(), punkt.y() - n.y())
                if abst <= abstand:
                    beste, abstand = item, abst
        return beste

    def _aktives_werkzeug(self) -> str | None:
        """Werkzeug, an dem gerade gearbeitet wird: das gewählte oder das der gewählten Linie oder Zone."""
        for i in self.szene.selectedItems():
            if isinstance(i, TaschenItem):
                return i.id
            if isinstance(i, (LinieItem, ZoneItem)):
                return i.platzierung_id
        return None

    # Schnittlinien (S36): Modus, Zeichnen, Griffe

    def linien_modus_setzen(self, an: bool) -> None:
        """Linienmodus: Klicks setzen Punkte einer Schnittlinie, Doppelklick, Enter oder ein Rechtsklick ohne Ziehen
        beendet sie (mit weniger als zwei Punkten wie Esc: Abbruch), Esc bricht ab. Rechts ziehen schiebt weiter die
        Ansicht, ein Kontextmenü kommt im Modus nicht. Schließt die anderen Zeichenwerkzeuge aus."""
        an = bool(an)
        if an:
            self.wand_modus_setzen(None)
            self.mulden_modus_setzen(False)
            self.form_modus_setzen(None)
            self.text_modus_setzen(False)
            self.zapfen_modus_setzen(False)
        else:
            self._linie_abbrechen()
        if an == self.linien_modus:
            return
        self.linien_modus = an
        if an:
            self.viewport().setCursor(Qt.CrossCursor)
            self.setFocus()
        else:
            self.viewport().unsetCursor()
        self.linien_modus_geaendert.emit(an)

    def _linie_abbrechen(self) -> None:
        d, self._linie_neu = self._linie_neu, None
        if d is not None and self._gueltig(d["item"]):
            self.szene.removeItem(d["item"])
        self._linien_hilfen_weg()

    def _linien_hilfen_weg(self) -> None:
        self._weg("_schild_winkel")
        self._weg("_fang_marke")

    # Fang und Ausrichtung (Block 96): Punkte rasten an Ecken und Bogenpunkten der Taschenkante, Stücke auf
    # waagrecht/senkrecht; Alt schaltet beides ab

    def linien_fangpunkte(self) -> np.ndarray:
        """Fangpunkte der Taschen (Bin), gemerkt bis zum nächsten Aufbau (`fang_taschen`)."""
        if self._fang_gemerkt is None or self._fang_gemerkt[0] is not self.fang_taschen:
            self._fang_gemerkt = (self.fang_taschen, em.linien_fangpunkte(self.fang_taschen))
        return self._fang_gemerkt[1]

    def _linien_fang_mm(self) -> float:
        return LINIE_RAST_PX / self._px_je_mm()

    def _fang_zeigen(self, treffer: tuple[float, float] | None) -> None:
        if treffer is None:
            self._weg("_fang_marke")
            return
        punkt = QPointF(treffer[0], -treffer[1])
        if not self._gueltig(self._fang_marke):
            self._fang_marke = FangMarke(punkt)
            self.szene.addItem(self._fang_marke)
        self._fang_marke.setPos(punkt)

    def _linienpunkt_rasten(self, punkt: QPointF, frei: bool) -> QPointF:
        """Nächster Punkt der gezeichneten Linie: Fangpunkt hat Vorrang, sonst waagrecht/senkrecht zum letzten."""
        d = self._linie_neu
        bisher = d["punkte"] if d is not None else []
        ziel, treffer = em.punkt_fangen((punkt.x(), -punkt.y()), self.linien_fangpunkte(), self._linien_fang_mm(),
                                        frei)
        if treffer is None and bisher and not frei:
            ziel, _ = em.richtung_rasten((bisher[-1].x(), -bisher[-1].y()), ziel)
        self._fang_zeigen(treffer)
        return QPointF(ziel[0], -ziel[1])

    def _linie_zeigen(self, maus: QPointF | None, frei: bool = False) -> None:
        d = self._linie_neu
        ziel = self._linienpunkt_rasten(maus, frei) if maus is not None else None
        punkte = d["punkte"] + ([ziel] if ziel is not None else [])
        if not self._gueltig(d["item"]):
            d["item"] = LinieItem("", punkte, vorschau=True)
            self.szene.addItem(d["item"])
        d["item"].punkte_setzen(punkte)
        if len(punkte) >= 2:
            a, b = punkte[-2], punkte[-1]
            self._schild("_schild_winkel", False).setzen(stueck_text((a.x(), -a.y()), (b.x(), -b.y())), b,
                                                         QPointF(MULDE_GRIFF_PX + 8, -MULDE_GRIFF_PX - 24))
        else:
            self._weg("_schild_winkel")

    def _linie_beenden(self) -> None:
        """Gezeichnete Linie übergeben (mindestens zwei verschiedene Punkte) und den Modus verlassen. Die Punkte
        bleiben, wie gesetzt: ein Ende auf der Taschenkante ist der Schnittpunkt, ein Ende innen läuft für die Rechnung
        bis zur Kante (Block 96b)."""
        d = self._linie_neu
        self._linie_abbrechen()
        self.linien_modus_setzen(False)
        if d is None:
            return
        punkte = []
        for q in d["punkte"]:
            if not punkte or math.hypot(q.x() - punkte[-1].x(), q.y() - punkte[-1].y()) > 1e-6:
                punkte.append(q)
        if len(punkte) >= 2:
            self.linie_gezeichnet.emit([(q.x(), -q.y()) for q in punkte])

    def _linie_zug_starten(self, item: LinieItem, index: int | None, punkt: QPointF, maus: QPointF) -> None:
        """Ziehen an Punkt `index` der Linie oder (None) an der ganzen Linie beginnen; `punkt` Szene, `maus` Viewport."""
        punkte = [item.mapToScene(q) for q in item.punkte]
        self._linie_griff = {"id": item.id, "item": item, "index": index, "maus": QPointF(punkt),
                             "punkte0": punkte, "punkte": punkte, "start": QPointF(maus), "bewegt": index is not None}

    def _liniengriff_bewegen(self, punkt: QPointF, frei: bool = False, achse_sperren: bool = False,
                             maus: QPointF | None = None) -> None:
        """Punkt oder ganze Linie ziehen, mit Fang (nicht mit `frei`). Ganze Linie: erst nach KLICK_PX Mausweg (sonst
        bleibt es ein Klick), `achse_sperren` (Umschalt) verschiebt nur in x oder y, die größere Bewegung gewinnt."""
        d = self._linie_griff
        item = d["item"]
        if not self._gueltig(item):                 # Szene inzwischen neu aufgebaut
            self._linie_griff = None
            self._linien_hilfen_weg()
            return
        if not d["bewegt"]:
            weg = (maus if maus is not None else self.viewportTransform().map(punkt)) - d["start"]
            if math.hypot(weg.x(), weg.y()) <= KLICK_PX:
                return
            d["bewegt"] = True
        bin0 = [(q.x(), -q.y()) for q in d["punkte0"]]
        roh = punkt - d["maus"]
        fang, fang_mm = self.linien_fangpunkte(), self._linien_fang_mm()
        if d["index"] is None:
            achse = None
            if achse_sperren:
                achse = "x" if abs(roh.x()) >= abs(roh.y()) else "y"
            (vx, vy), treffer = em.linie_versatz_fangen(bin0, (roh.x(), -roh.y()), fang, fang_mm, frei, achse)
            neu = [(x + vx, y + vy) for x, y in bin0]
            text = (f"x {'+' if vx >= 0 else '−'}{_schildzahl(abs(vx))} · "
                    f"y {'+' if vy >= 0 else '−'}{_schildzahl(abs(vy))} mm")
            ort = _linien_mitte([QPointF(x, -y) for x, y in neu])
        else:
            k = d["index"]
            ziel = (bin0[k][0] + roh.x(), bin0[k][1] - roh.y())
            p, treffer = em.linienpunkt_fangen(bin0, k, ziel, fang, fang_mm, frei)
            neu = list(bin0)
            neu[k] = p
            nachbar = neu[k - 1] if k > 0 else neu[k + 1] if k + 1 < len(neu) else p
            text = stueck_text(nachbar, p)
            ort = QPointF(p[0], -p[1])
        punkte = [QPointF(x, -y) for x, y in neu]
        d["punkte"] = punkte
        item.bearbeitet = True
        item.punkte_setzen([item.mapFromScene(q) for q in punkte])
        for g in self.linien_griffe():
            if g.id == d["id"] and g.index < len(punkte):
                g.setPos(punkte[g.index])
        if self._gueltig(self._linien_mitte) and self._linien_mitte.id == d["id"]:
            self._linien_mitte.setPos(_linien_mitte(punkte))
        self._fang_zeigen(treffer)
        self._schild("_schild_winkel", False).setzen(text, ort, QPointF(MULDE_GRIFF_PX + 8, -MULDE_GRIFF_PX - 24))

    def _liniengriff_abbrechen(self) -> None:
        d, self._linie_griff = self._linie_griff, None
        self._linien_hilfen_weg()
        if d is not None and self._gueltig(d["item"]):
            d["item"].bearbeitet = False
            d["item"].punkte_setzen([d["item"].mapFromScene(q) for q in d["punkte0"]])
        self.griff_aktualisieren()

    def linien_mitte_punkt(self) -> QPointF | None:
        """Mitte des Mittelgriffs der gewählten Linie in Koordinaten des Viewports (für Tests)."""
        g = self._linien_mitte
        return self.viewportTransform().map(g.pos()) if self._gueltig(g) else None

    # Werkzeug „Wand“ (Block 99): Knopf wählen, ins Fach klicken

    def wand_modus_setzen(self, achse: str | None) -> None:
        """Werkzeug „Wand“: `sp.X` (senkrecht, von vorne nach hinten) oder `sp.Y` (waagrecht); ein Klick ins Fach setzt
        die Wand dort und wählt das Werkzeug wieder ab. None schaltet aus; schließt die anderen Modi aus."""
        achse = achse or None
        if achse is not None:
            self.mulden_modus_setzen(False)
            self.form_modus_setzen(None)
            self.linien_modus_setzen(False)
            self.text_modus_setzen(False)
            self.zapfen_modus_setzen(False)
            self._wand_abbrechen()
        if achse == self.wand_modus:
            return
        self.wand_modus = achse
        if achse is not None:
            self.viewport().setCursor(Qt.CrossCursor)
            self.setFocus()
        else:
            self.viewport().unsetCursor()
            self._weg("_schild_wand")
            self.wand_hinweis.emit("")
            if self.plan is not None:
                self._faecher_zeichnen(self.plan)
        self.wand_modus_geaendert.emit(achse)

    def _wand_lage(self, maus: QPointF, achse: str, frei: bool) -> tuple[str, float | None, list] | None:
        """Fach unter der Maus, Lage der neuen Wand dort (gerastet auf `faecher.teilungs_rastpunkte`, Alt frei, von
        beiden Kanten mindestens `min_feld_mm`) und die Rastpunkte am Treffer. None ohne Fach; Lage None, wenn das
        Fach für eine Wand zu schmal ist."""
        feld_id = self.fach_unter(maus) if self.plan is not None else None
        if feld_id is None:
            return None
        x, y = self._plan_xy(self._szene(maus))
        lo, hi = self.plan.feld(feld_id).rechteck.spanne(achse)
        grenze = self.plan.min_feld_mm
        if hi - lo < 2 * grenze - 1e-6:
            return feld_id, None, []
        punkte = fc.teilungs_rastpunkte(self.plan, feld_id, achse)
        pos, _treffer = sp.rasten(x if achse == sp.X else y, punkte, WAND_RAST_PX / self._px_je_mm(), frei)
        pos = sp.runden(min(max(pos, lo + grenze), hi - grenze))
        return feld_id, pos, [p for p in punkte if abs(p.pos - pos) < 0.05]

    def wand_einziehen_an(self, achse: str, maus: QPointF, frei: bool = False) -> bool:
        """Wand `achse` in das Fach unter dem Viewport-Punkt setzen (Klick im Werkzeug, Menü „… hier“). Geht es nicht
        (kein Fach, Fach zu schmal), steht der Grund in der Statuszeile und das Werkzeug bleibt."""
        lage = self._wand_lage(maus, achse, frei)
        name = tx("einsatz.wand_einziehen_an.wand_senkrecht") if achse == sp.X else tx("einsatz.wand_einziehen_an.wand_waagrecht")
        if lage is None:
            self.wand_hinweis.emit(tx("einsatz.wand.in_fach_klicken", wand=name))
            return False
        feld_id, pos, _treffer = lage
        if pos is None:
            mindestens = _schildzahl(sp.runden(2 * self.plan.min_feld_mm))
            self.wand_hinweis.emit(tx("einsatz.wand.zu_schmal_senkrecht", mm=mindestens) if achse == sp.X else
                                   tx("einsatz.wand.zu_schmal_waagrecht", mm=mindestens))
            return False
        self.wand_modus_setzen(None)
        self.wand_gezeichnet.emit(feld_id, achse, pos)
        return True

    def _wand_modus_zeigen(self, maus: QPointF, frei: bool) -> None:
        """Vorschau der Wand beim Überfahren eines Fachs im Werkzeug „Wand“."""
        lage = self._wand_lage(maus, self.wand_modus, frei)
        if lage is None or lage[1] is None:
            self._weg("_schild_wand")
            self._faecher_zeichnen(self.plan)
            return
        feld_id, pos, treffer = lage
        live = self.plan.kopie()
        neu = live.teilen(feld_id, self.wand_modus, pos)
        self._faecher_zeichnen(live, gruen=bool(treffer), neu_id=neu)
        text = fc.etikett(live, neu) + (tx("einsatz.wand_modus_zeigen.rastgrund", text=treffer[0].text) if treffer else "")
        self._schild("_schild_wand", False).setzen(text, self._szene(maus), QPointF(14, 10))
        self.wand_hinweis.emit(text)

    # Griffmulden: Modus, Aufziehen, Griffe

    def mulden_modus_setzen(self, an: bool) -> None:
        """Muldenmodus: Ziehen in der Draufsicht legt eine Griffmulde an, ein Klick eine runde."""
        an = bool(an)
        if an:
            self.wand_modus_setzen(None)
            self.form_modus_setzen(None)
            self.linien_modus_setzen(False)
            self.text_modus_setzen(False)
            self.zapfen_modus_setzen(False)
        if not an:
            self._aufziehen_abbrechen()
        if an == self.mulden_modus:
            return
        self.mulden_modus = an
        if an:
            self.viewport().setCursor(Qt.CrossCursor)
            self.setFocus()
        else:
            self.viewport().unsetCursor()
        self.mulden_modus_geaendert.emit(an)

    # Formen (S37): Modus, Aufziehen, Griffe

    def form_modus_setzen(self, art: str | None) -> None:
        """Formmodus: Ziehen legt einen Kreis (Mitte, Radius) oder ein Rechteck (Ecke zu Ecke) an, ein Klick eine Form
        in Standardgröße. None schaltet aus; schließt den Muldenmodus aus."""
        art = art or None
        if art is not None:
            self.wand_modus_setzen(None)
            self.mulden_modus_setzen(False)
            self.linien_modus_setzen(False)
            self.text_modus_setzen(False)
            self.zapfen_modus_setzen(False)
        if art == self.form_modus:
            if art is None:
                self._form_aufziehen_abbrechen()
            return
        self._form_aufziehen_abbrechen()
        self.form_modus = art
        if art is not None:
            self.viewport().setCursor(Qt.CrossCursor)
            self.setFocus()
        else:
            self.viewport().unsetCursor()
        self.form_modus_geaendert.emit(art or "")

    def _form_aufziehen_abbrechen(self) -> None:
        d, self._form_neu = self._form_neu, None
        if d is not None and self._gueltig(d["item"]):
            self.szene.removeItem(d["item"])
        self._weg("_schild_winkel")
        self._weg("_rast_anzeige")

    @staticmethod
    def _rund(wert: float, frei: bool) -> float:
        schritt = FORM_SCHRITT_FEIN_MM if frei else FORM_SCHRITT_MM
        return round(round(min(max(wert, em.FORM_MIN_MM), FORM_MAX_MM) / schritt) * schritt, 4)

    def _form_masse(self, art: str, a: QPointF, b: QPointF, frei: bool,
                    genau: tuple[bool, bool] = (False, False)) -> tuple[QPointF, float, float]:
        """Mitte (Szene), Breite und Länge beim Aufziehen von a nach b; unter 1 mm gilt als Klick: Standardgröße.
        `genau` je Achse (x, y): b ist dort eingerastet (S96), das Maß nicht mehr auf den Schritt runden."""
        dx, dy = b.x() - a.x(), b.y() - a.y()
        if em.form_einmassig(art):                  # Kreis und Sechskant: von der Mitte nach außen
            r = math.hypot(dx, dy)
            klick = em.FORM_DURCHMESSER_MM if art == em.FORM_KREIS else em.FORM_SECHSKANT_MM
            d = klick if r < MULDE_KLICK_MM else self._rund(2 * r, frei)
            return QPointF(a), d, d
        if max(abs(dx), abs(dy)) < MULDE_KLICK_MM:
            return QPointF(a), *(em.FORM_LANGLOCH_MM if art == em.FORM_LANGLOCH else em.FORM_RECHTECK_MM)
        breite, laenge = (round(min(max(abs(w), em.FORM_MIN_MM), FORM_MAX_MM), 4) if g else self._rund(abs(w), frei)
                          for w, g in ((dx, genau[0]), (dy, genau[1])))
        return QPointF(a.x() + math.copysign(breite / 2, dx), a.y() + math.copysign(laenge / 2, dy)), breite, laenge

    def _masse_zeigen(self, art: str, breite: float, laenge: float, ort: QPointF, drehung: float | None = None) -> None:
        if art == em.FORM_KREIS:
            text = tx("einsatz.masse_zeigen.durchmesser", breite=_schildzahl(breite))
        elif art == em.FORM_SECHSKANT:
            text = tx("einsatz.masse_zeigen.schluesselweite", breite=_schildzahl(breite))
        else:
            text = tx("einsatz.masse_zeigen.breite_laenge", breite=_schildzahl(breite), laenge=_schildzahl(laenge))
        if drehung is not None and em.form_drehbar(art):
            text += tx("einsatz.masse_zeigen.drehung", drehung=_schildzahl(drehung))
        self._schild("_schild_winkel", False).setzen(text, ort, QPointF(MULDE_GRIFF_PX + 8, -MULDE_GRIFF_PX - 24))

    def _form_aufziehen_bewegen(self, punkt: QPointF, frei: bool = False, alt: bool = False) -> None:
        d = self._form_neu
        d["ziel"] = QPointF(punkt)
        start = d["start"]
        r = math.hypot(punkt.x() - start.x(), punkt.y() - start.y())
        if em.form_einmassig(d["art"]):
            mitte, breite, laenge = self._form_masse(d["art"], start, punkt, frei)
            if self.rast_wirksam.raster and not alt and r >= MULDE_KLICK_MM:
                # Mitte auf dem Raster (beim Druck), Durchmesser bzw. Schlüsselweite in Rasterschritten; Umschalt:
                # feiner Schritt 0,5 mm (Peter, 28.11.2026)
                breite = laenge = self._mass_im_raster(2 * r, frei)
        else:
            ziel = self.punkt_rasten(punkt, alt, d.get("bezuege"))    # gegenüberliegende Ecke rastet (S96)
            # nur die eingerastete Achse genau, die andere weiter im Schritt
            genau = (abs(ziel.x() - punkt.x()) > 1e-9, abs(ziel.y() - punkt.y()) > 1e-9)
            mitte, breite, laenge = self._form_masse(d["art"], start, ziel, frei, genau=genau)
        d["masse"] = (mitte, breite, laenge)
        if not self._gueltig(d["item"]):
            d["item"] = FormItem("", d["art"], mitte, 0.0, breite, laenge, vorschau=True)
            self.szene.addItem(d["item"])
        d["item"].setzen(mitte, 0.0, breite, laenge)
        self._masse_zeigen(d["art"], breite, laenge, punkt)

    def _formgriff_starten(self, item: FormItem, art: str, maus: QPointF) -> None:
        spitze = item.mapToScene(item.griffpunkte()[art])
        mitte = item.mapToScene(item.mitte)
        self._form_griff = {"id": item.id, "art": art, "item": item, "mitte0": mitte, "drehung0": item.drehung,
                            "breite0": item.breite, "laenge0": item.laenge, "maus": maus, "versatz": spitze - maus,
                            "werte": (mitte, item.drehung, item.breite, item.laenge),
                            "rast": self._rast_vorbereiten(item) if art == "mitte" else None}

    def _mass_im_raster(self, mass: float, fein: bool) -> float:
        """Durchmesser oder Schlüsselweite (Kreis, Sechskant) in Rasterschritten, mit `fein` (Umschalt) im
        Schritt 0,5 mm."""
        if fein:
            return self._rund(mass, False)
        g = self.rastung.schritt_mm
        return round(min(max(round(mass / g) * g, g, em.FORM_MIN_MM), FORM_MAX_MM), 4)

    def _halb_rasten(self, mitte: QPointF, drehung: float, lokal_x: bool, vorzeichen: float, halb: float,
                     alt: bool) -> float | None:
        """Größengriff am Raster (S96): halbe Ausdehnung entlang der Achse x (lokal_x) oder y der Form, so dass die
        Kante auf der Seite des Griffs auf einer Rasterlinie liegt. Nur bei Drehungen um Vielfache von 90°, sonst
        None (dann gilt der Schritt wie bisher)."""
        if alt or not self.rast_wirksam.raster:
            return None
        k = round(drehung / 90.0)
        if abs(drehung - 90.0 * k) > 1e-6:
            return None
        k %= 4
        # Achsen der Form im Bin (y nach oben) bei 0°, 90°, 180°, 270°
        ex = ((1, 0), (0, 1), (-1, 0), (0, -1))[k]
        ey = ((0, 1), (-1, 0), (0, -1), (1, 0))[k]
        e = ex if lokal_x else ey
        achse = 0 if e[0] else 1
        m = (mitte.x(), -mitte.y())[achse]
        richtung = vorzeichen * (e[0] or e[1])
        return ra.kante_rasten(m, halb, self.rastung, self.bin_mitte[achse], em.FORM_MIN_MM / 2,
                               richtung=1.0 if richtung >= 0 else -1.0)

    def _formgriff_bewegen(self, punkt: QPointF, frei: bool = False, alt: bool = False) -> None:
        d = self._form_griff
        item = d["item"]
        if not self._gueltig(item):                 # Szene inzwischen neu aufgebaut
            self._form_griff = None
            self._weg("_schild_winkel")
            self._zeiger_nach_ziehen()
            return
        mitte, drehung, breite, laenge = d["mitte0"], d["drehung0"], d["breite0"], d["laenge0"]
        if d["art"] == "mitte":
            mitte = d["mitte0"] + self._zug_rasten(d.get("rast"), punkt - d["maus"], alt)
        elif d["art"] == "groesse":
            v = punkt + d["versatz"] - d["mitte0"]
            r = math.radians(drehung)
            lx = v.x() * math.cos(r) - v.y() * math.sin(r)            # Rahmen der Form (Szene: y nach unten)
            ly = -v.x() * math.sin(r) - v.y() * math.cos(r)

            raster = self.rast_wirksam.raster and not alt

            def mass(halb: float, lokal_x: bool, vorzeichen: float, vorher: float) -> float:
                # eine Achse, die sich kaum ändert, behält ihr Maß (nur in x gezogen bleibt y, Peter 28.11.2026)
                if abs(2 * halb - vorher) <= FORM_SCHRITT_MM:
                    return vorher
                if raster and frei:                  # Umschalt: feiner Schritt 0,5 mm auch bei Raster an
                    return self._rund(2 * halb, False)
                gerastet = self._halb_rasten(d["mitte0"], drehung, lokal_x, vorzeichen, halb, alt)
                if gerastet is None:
                    return self._rund(2 * halb, frei)
                return round(min(max(2 * gerastet, em.FORM_MIN_MM), FORM_MAX_MM), 4)
            if em.form_einmassig(item.art):          # Kreis: Rand, Sechskant: Flanke; Maß in Rasterschritten
                roh = 2 * (math.hypot(lx, ly) if item.art == em.FORM_KREIS else abs(lx))
                breite = laenge = (self._mass_im_raster(roh, frei) if raster else self._rund(roh, frei))
            else:
                breite = mass(abs(lx), True, 1.0 if lx >= 0 else -1.0, d["breite0"])
                laenge = mass(abs(ly), False, 1.0 if ly >= 0 else -1.0, d["laenge0"])
                if item.seiten_gleich:
                    breite = laenge = max(breite, laenge)
        else:                                       # relativ zum Druck: ein Klick ohne Ziehen dreht nicht
            grad = d["drehung0"] + self._winkel(d["mitte0"], punkt) - self._winkel(d["mitte0"], d["maus"])
            drehung = drehwinkel_rasten(grad, frei) % 360
        d["werte"] = (mitte, drehung, breite, laenge)
        item.setzen(item.mapFromScene(mitte), drehung, breite, laenge)
        self.element_live.emit(item)
        punkte = item.griffpunkte()
        self._griffe_nachziehen(self.form_griffe(), item)
        self._masse_zeigen(item.art, breite, laenge, item.mapToScene(punkte.get(d["art"], punkte["mitte"])),
                           drehung if d["art"] == "drehen" else None)

    def _formgriff_abbrechen(self) -> None:
        d, self._form_griff = self._form_griff, None
        self._weg("_schild_winkel")
        self._rast_ende()
        if d is not None and self._gueltig(d["item"]):
            d["item"].setzen(d["item"].mapFromScene(d["mitte0"]), d["drehung0"], d["breite0"], d["laenge0"])
            self.element_live.emit(d["item"])
        self.griff_aktualisieren()
        self._zeiger_nach_ziehen()

    # Texte (S27a): Modus, Griffe

    def text_modus_setzen(self, an: bool, art: str | None = None) -> None:
        """Textmodus: ein Klick in die Draufsicht setzt einen Text, mit `art` BESCHRIFTUNG_CODE einen Data-Matrix-Code.
        Schließt die anderen Modi aus. Ausschalten mit einer `art`, die gerade nicht läuft, ändert nichts (der Knopf
        des einen Werkzeugs schaltet das andere nicht ab)."""
        an = bool(an)
        if not an and art is not None and art != self.text_art:
            return
        if an:
            self.wand_modus_setzen(None)
            self.mulden_modus_setzen(False)
            self.form_modus_setzen(None)
            self.linien_modus_setzen(False)
            self.zapfen_modus_setzen(False)
        neu_art = (art or em.BESCHRIFTUNG_TEXT) if an else self.text_art
        if an == self.text_modus and neu_art == self.text_art:
            return
        self.text_modus, self.text_art = an, neu_art
        if an:
            self.viewport().setCursor(Qt.CrossCursor if neu_art == em.BESCHRIFTUNG_CODE else Qt.IBeamCursor)
            self.setFocus()
        else:
            self.viewport().unsetCursor()
        self.text_modus_geaendert.emit(an and neu_art == em.BESCHRIFTUNG_TEXT)
        self.code_modus_geaendert.emit(an and neu_art == em.BESCHRIFTUNG_CODE)

    def zapfen_modus_setzen(self, an: bool) -> None:
        """Zapfenmodus (S100, Block 131): jeder Klick in die Draufsicht setzt einen Zapfen, bis Esc oder der Knopf
        das Werkzeug beendet (meist braucht eine Einlage zwei). Schließt die anderen Modi aus."""
        an = bool(an)
        if an:
            self.wand_modus_setzen(None)
            self.mulden_modus_setzen(False)
            self.form_modus_setzen(None)
            self.linien_modus_setzen(False)
            self.text_modus_setzen(False)
        if an == self.zapfen_modus:
            return
        self.zapfen_modus = an
        if an:
            self.viewport().setCursor(Qt.CrossCursor)
            self.setFocus()
        else:
            self.viewport().unsetCursor()
        self.zapfen_modus_geaendert.emit(an)

    def zapfen_unter(self, maus: QPointF) -> ZapfenItem | None:
        """Zapfen unter dem Viewport-Punkt."""
        punkt = self.mapToScene(QPointF(maus).toPoint())
        return next((i for i in self.szene.items(punkt) if isinstance(i, ZapfenItem)), None)

    def _zapfen_zug_abbrechen(self) -> None:
        d, self._zapfen_zug = self._zapfen_zug, None
        self._rast_ende()
        if d is not None and self._gueltig(d["item"]):
            d["item"].setPos(d["start"])

    @property
    def code_modus(self) -> bool:
        return self.text_modus and self.text_art == em.BESCHRIFTUNG_CODE

    def code_modus_setzen(self, an: bool) -> None:
        self.text_modus_setzen(an, em.BESCHRIFTUNG_CODE)

    def _textgriff_starten(self, item: TextItem, art: str, maus: QPointF) -> None:
        spitze = item.mapToScene(item.griffpunkte()[art])
        mitte = item.mapToScene(item.mitte)
        self._text_griff = {"id": item.id, "art": art, "item": item, "mitte0": mitte, "drehung0": item.drehung,
                            "hoehe0": item.hoehe, "maus": maus, "versatz": spitze - maus,
                            "werte": (mitte, item.drehung, item.hoehe),
                            "rast": self._rast_vorbereiten(item) if art == "mitte" else None}

    def _textgriff_bewegen(self, punkt: QPointF, frei: bool = False, alt: bool = False) -> None:
        d = self._text_griff
        item = d["item"]
        if not self._gueltig(item):                 # Szene inzwischen neu aufgebaut
            self._text_griff = None
            self._weg("_schild_winkel")
            self._zeiger_nach_ziehen()
            return
        mitte, drehung, hoehe = d["mitte0"], d["drehung0"], d["hoehe0"]
        text = None
        if d["art"] == "mitte":
            mitte = d["mitte0"] + self._zug_rasten(d.get("rast"), punkt - d["maus"], alt)
        elif d["art"] == "groesse":
            ecke0 = item.mapToScene(item._punkt(item.rahmen_lokal.right(), item.rahmen_lokal.top())) - d["mitte0"]
            v = punkt + d["versatz"] - d["mitte0"]
            faktor = math.hypot(v.x(), v.y()) / max(math.hypot(ecke0.x(), ecke0.y()), 1e-6)
            schritt = 0.1 if frei else item.GROESSE_SCHRITT
            hoehe = round(d["hoehe0"] * faktor / schritt) * schritt
            hoehe = round(min(max(hoehe, item.GROESSE_MIN), item.GROESSE_MAX), 4)
            text = item.groessen_text(hoehe)
        else:                                       # relativ zum Druck, rastet in 15° (S27a)
            grad = d["drehung0"] + self._winkel(d["mitte0"], punkt) - self._winkel(d["mitte0"], d["maus"])
            drehung = text_drehung_rasten(grad, frei)
            text = tx("einsatz.textgriff_bewegen.drehung", drehung=_schildzahl(drehung))
        d["werte"] = (mitte, drehung, hoehe)
        item.setzen(item.mapFromScene(mitte), drehung, hoehe)
        self.element_live.emit(item)
        punkte = item.griffpunkte()
        self._griffe_nachziehen(self.text_griffe(), item)
        if text is not None:
            self._schild("_schild_winkel", False).setzen(text, item.mapToScene(punkte[d["art"]]),
                                                         QPointF(MULDE_GRIFF_PX + 8, -MULDE_GRIFF_PX - 24))

    def _textgriff_abbrechen(self) -> None:
        d, self._text_griff = self._text_griff, None
        self._weg("_schild_winkel")
        self._rast_ende()
        if d is not None and self._gueltig(d["item"]):
            d["item"].setzen(d["item"].mapFromScene(d["mitte0"]), d["drehung0"], d["hoehe0"])
            self.element_live.emit(d["item"])
        self.griff_aktualisieren()
        self._zeiger_nach_ziehen()

    def _aufziehen_abbrechen(self) -> None:
        d, self._mulde_neu = self._mulde_neu, None
        if d is not None and self._gueltig(d["item"]):
            self.szene.removeItem(d["item"])
        self._weg("_schild_winkel")

    def _laenge_zeigen(self, a: QPointF, b: QPointF, ort: QPointF) -> None:
        """Schild am gezogenen Ende: Winkel der Achse im Bin und Achslänge, etwa „90° · 45 mm“."""
        laenge = math.hypot(b.x() - a.x(), b.y() - a.y())
        if laenge < 1e-6:
            text = tx("einsatz.mulde.rund")
        else:
            text = tx("einsatz.laenge_zeigen.winkel_laenge", achsenwinkel=_schildzahl(achsenwinkel((a.x(), -a.y()),
                                                                                             (b.x(), -b.y()))), laenge=_schildzahl(laenge))
        self._schild("_schild_winkel", False).setzen(text, ort, QPointF(MULDE_GRIFF_PX + 8, -MULDE_GRIFF_PX - 24))

    def _aufziehen_bewegen(self, punkt: QPointF, frei: bool = False, alt: bool = False) -> None:
        """Mulde aufziehen: das Ende rastet wie ein Punkt (Raster, Fluchten, Mittellinien); rastet es nirgends, gilt
        die Winkelrastung. Alt: nur die Winkelrastung, Umschalt: ganz frei (wie bisher)."""
        d = self._mulde_neu
        a = d["start"]
        if frei:
            self._weg("_rast_anzeige")
            b = achse_rasten(a, punkt, True)
        else:
            ziel = self.punkt_rasten(punkt, alt, d.setdefault("bezuege", self.rast_bezuege()))
            b = ziel if ziel != punkt else achse_rasten(a, punkt, False)
        d["ziel"] = b
        if not self._gueltig(d["item"]):              # Szene inzwischen neu aufgebaut
            d["item"] = MuldeItem("", a, b, em.MULDE_BREITE_MM, vorschau=True)
            self.szene.addItem(d["item"])
        d["item"].achse_setzen(a, b)
        self._laenge_zeigen(a, b, b)

    def _muldengriff_bewegen(self, punkt: QPointF, frei: bool = False, alt: bool = False) -> None:
        d = self._mulde_griff
        item = d["item"]
        if not self._gueltig(item):                 # Szene inzwischen neu aufgebaut (etwa Strg+Z beim Ziehen)
            self._mulde_griff = None
            self._weg("_schild_winkel")
            self._zeiger_nach_ziehen()
            return
        a, b = QPointF(d["a0"]), QPointF(d["b0"])
        if d["art"] == "mitte":
            v = self._zug_rasten(d.get("rast"), punkt - d["maus"], alt)
            a, b = a + v, b + v
        elif d["art"] == "drehen":                  # um die Mitte, Winkel der Achse rastet wie beim Werkzeug (S95)
            m = (a + b) / 2
            w0 = self._winkel(a, b)
            w = drehwinkel_rasten(w0 + self._winkel(m, punkt) - self._winkel(m, d["maus"]), frei)
            d["winkel"] = round(w % 360, 6) % 360
            r = math.radians(w - w0)
            c, s_ = math.cos(r), math.sin(r)

            def gedreht(q: QPointF) -> QPointF:      # gegen den Uhrzeigersinn im Bin (Szene: y nach unten)
                v = q - m
                return m + QPointF(v.x() * c + v.y() * s_, -v.x() * s_ + v.y() * c)
            a, b = gedreht(a), gedreht(b)
        else:
            spitze = punkt + d["versatz"]
            fest = b if d["art"] == "a" else a
            v = spitze - fest
            laenge = math.hypot(v.x(), v.y())
            r = item.breite / 2
            ziel = QPointF(fest) if laenge <= r + 1e-9 else fest + v * ((laenge - r) / laenge)
            ende = achse_rasten(fest, ziel, frei)
            a, b = (ende, fest) if d["art"] == "a" else (fest, ende)
        d["a"], d["b"] = a, b
        item.achse_setzen(item.mapFromScene(a), item.mapFromScene(b))
        punkte = item.griffpunkte()
        mitte = item.mapToScene(punkte["mitte"])
        for g in self.mulden_griffe():
            g.setVisible(g.art in punkte)           # rund gezogen: kein Drehgriff, bis sie wieder länglich ist
            if g.art not in punkte:
                continue
            g.mitte = mitte
            g.richtung = self._richtung(mitte, item.mapToScene(punkte[g.art]), item)
            g.setPos(item.mapToScene(punkte[g.art]))
        if d["art"] == "drehen":                    # Winkel der Achse im Bin wie am Werkzeug
            self._schild("_schild_winkel", False).setzen(
                _schildzahl(d["winkel"]) + "°", item.mapToScene(punkte.get("drehen", punkte["mitte"])),
                QPointF(MULDE_GRIFF_PX + 8, -MULDE_GRIFF_PX - 24))
        elif d["art"] == "mitte":
            self._laenge_zeigen(a, b, item.mapToScene(punkte["mitte"]))
        else:
            self._laenge_zeigen(fest, ende, item.mapToScene(punkte[d["art"]]))

    def _muldengriff_abbrechen(self) -> None:
        d, self._mulde_griff = self._mulde_griff, None
        self._weg("_schild_winkel")
        self._rast_ende()
        if d is not None and self._gueltig(d["item"]):
            d["item"].achse_setzen(d["item"].mapFromScene(d["a0"]), d["item"].mapFromScene(d["b0"]))
        self.griff_aktualisieren()
        self._zeiger_nach_ziehen()

    def _muldengriff_starten(self, item: MuldeItem, art: str, maus: QPointF) -> None:
        a, b = item.mapToScene(item.a), item.mapToScene(item.b)
        spitze = item.mapToScene(item.griffpunkte()[art])
        self._mulde_griff = {"id": item.id, "art": art, "item": item, "a0": a, "b0": b, "a": a, "b": b,
                             "maus": maus, "versatz": spitze - maus,
                             "rast": self._rast_vorbereiten(item) if art == "mitte" else None}

    @property
    def griff(self) -> Drehgriff | None:
        return self._griff if self._gueltig(self._griff) else None

    def griff_punkt(self) -> QPointF | None:
        """Mitte des Griffs in Koordinaten des Viewports (für Tests)."""
        g = self.griff
        if g is None:
            return None
        return g.deviceTransform(self.viewportTransform()).map(QPointF(0, -GRIFF_STIEL_PX))

    def _schild(self, name: str, warnung: bool) -> Schild:
        schild = getattr(self, name)
        if not self._gueltig(schild):
            schild = Schild(warnung)
            self.szene.addItem(schild)
            setattr(self, name, schild)
        return schild

    def _weg(self, name: str) -> None:
        schild = getattr(self, name)
        if self._gueltig(schild):
            self.szene.removeItem(schild)
        setattr(self, name, None)

    @property
    def hinweis(self) -> str:
        return self._schild_hinweis.text if self._gueltig(self._schild_hinweis) else ""

    @property
    def winkel_text(self) -> str:
        return self._schild_winkel.text if self._gueltig(self._schild_winkel) else ""

    def hinweis_zeigen(self, text: str, item: TaschenItem | None) -> None:
        """Hinweis der Live-Prüfung unter dem Werkzeug; leerer Text blendet ihn aus."""
        if not text or not self._gueltig(item):
            self._weg("_schild_hinweis")
            return
        r = item.sceneBoundingRect()
        self._schild("_schild_hinweis", True).setzen(text, QPointF(r.left(), r.bottom()), QPointF(0, 8))

    @staticmethod
    def _winkel(mitte: QPointF, punkt: QPointF) -> float:
        """Richtung von `mitte` zu `punkt` in Grad, gegen den Uhrzeigersinn wie im Modell (Szene: y nach unten)."""
        return math.degrees(math.atan2(mitte.y() - punkt.y(), punkt.x() - mitte.x()))

    def _drehen_bewegen(self, punkt: QPointF, frei: bool) -> None:
        d = self._drehen
        item = d["item"]
        if not self._gueltig(item):                 # Szene inzwischen neu aufgebaut (etwa Strg+Z beim Ziehen)
            self._drehen = None
            self._weg("_schild_winkel")
            self.live_ende.emit()
            self._zeiger_nach_ziehen()
            return
        grad = d["start"] + self._winkel(d["drehpunkt"], punkt) - d["maus"]
        grad = drehwinkel_rasten(grad, frei)
        grad = round(grad % 360, 6) % 360
        d["grad"] = grad
        sicht = grad - d["start"]
        item.setRotation(-sicht)
        g = self.griff
        if g is not None:
            g.drehen(sicht)
            self._schild("_schild_winkel", False).setzen(
                _schildzahl(grad) + "°", g.pos(), g.knauf_px() + QPointF(GRIFF_RADIUS_PX + 6, -10))
        self._gruppen_loesen([d["id"]])
        self.gedreht_live.emit(d["id"], grad)

    # Fächer (Block 89): Wände zeichnen, wählen, verschieben und neu ziehen

    def faecher_setzen(self, plan: fc.Faecherplan | None, ursprung: tuple[float, float] = (0.0, 0.0),
                       waende: list[str] | set[str] = (), fach: str | None = None,
                       fachhoehe: float | None = None) -> None:
        """Plan der Fächer zeigen (None: Einsatz ohne Fächer) mit den gewählten Wänden bzw. dem gewählten Fach. Die
        Ansicht ruft das nach jedem Neuaufbau und bei jeder Auswahl; ein laufendes Ziehen endet dabei. `fachhoehe`:
        begrenzt die Rampen der Scoops (Block 136); ohne sie zeigt die Draufsicht keine."""
        self.fachhoehe = fachhoehe
        self._wand_zug = None
        self._wand_neu = None
        self._weg("_schild_wand")
        alter, self.plan = self.plan, plan
        self.ursprung = (float(ursprung[0]), float(ursprung[1]))
        self.waende_gewaehlt = set(waende)
        self.fach_gewaehlt = fach
        self._faecher_zeichnen(plan)
        if (alter is None) != (plan is None):
            self.rasterpunkte_zeigen()              # im Bin mit Fächern keine Rasterpunkte (S96)

    def _faecher_zeichnen(self, plan: fc.Faecherplan | None, gruen: bool = False, neu_id: str | None = None) -> None:
        """Wände und Fächer aus `plan` (auch einer Kopie beim Ziehen) neu in die Szene legen. `gruen`: die gezogenen
        Wände liegen auf einem Rastpunkt; `neu_id`: diese Wand ist die neue beim Ziehen vom Rand."""
        for item in [*self.wand_items.values(), *self.fach_items.values(), *self.scoop_items.values(),
                     *([self.zwickel_item] if self.zwickel_item is not None else [])]:
            if self._gueltig(item):
                self.szene.removeItem(item)
        self.wand_items, self.fach_items, self.scoop_items = {}, {}, {}
        self.zwickel_item = None
        if plan is None:
            return
        if self.fachhoehe is not None:
            # Scoops (Block 136) aus demselben Plan, beim Ziehen einer Wand also mitgeführt
            dx, dy = self.ursprung
            for s in fc.scoops_im_plan(plan, self.fachhoehe):
                f = s.flaeche                   # entfallen: der Platz bis zur Grenze, nur gestrichelt
                item = ScoopItem(s.feld_id, QRectF(dx + f.x0, -(dy + f.y1), f.breite, f.tiefe), s.wand,
                                 s.feld_id == self.fach_gewaehlt and neu_id is None, s.wirksam)
                self.szene.addItem(item)
                self.scoop_items[s.feld_id] = item
        for f in plan.felder():
            item = FachItem(f.id, fach_rechteck(self.ursprung, f), fc.fach_text(plan, f.id),
                            f.id == self.fach_gewaehlt and neu_id is None)
            self.szene.addItem(item)
            self.fach_items[f.id] = item
        gezogen = set(self._wand_zug["ids"]) if self._wand_zug is not None else set()
        for w in plan.waende():
            neu = w.id == neu_id
            item = WandItem(w.id, wand_rechteck(plan, self.ursprung, w), w.id in self.waende_gewaehlt,
                            gruen and (neu or w.id in gezogen), vorschau=neu)
            self.szene.addItem(item)
            self.wand_items[w.id] = item
        pfad = zwickel_pfad(plan, self.ursprung)
        if not pfad.isEmpty():          # Radius an den Stößen (Block 140), in der Farbe der Wände
            self.zwickel_item = QGraphicsPathItem(pfad)
            self.zwickel_item.setPen(Qt.NoPen)
            self.zwickel_item.setBrush(farbe("text_hell"))
            self.zwickel_item.setAcceptedMouseButtons(Qt.NoButton)
            self.zwickel_item.setZValue(2.9)
            self.szene.addItem(self.zwickel_item)

    def _px_je_mm(self) -> float:
        return max(abs(self.transform().m11()), 1e-9)

    def _szene(self, maus: QPointF) -> QPointF:
        """Viewport-Punkt in der Szene, ohne auf ganze Pixel zu runden."""
        return self.viewportTransform().inverted()[0].map(QPointF(maus))

    def _plan_xy(self, punkt: QPointF) -> tuple[float, float]:
        """Punkt der Szene im Faecherplan (Ursprung Innenecke vorne links, y nach hinten)."""
        return punkt.x() - self.ursprung[0], -punkt.y() - self.ursprung[1]

    def _plan_nach_viewport(self, x: float, y: float) -> QPointF:
        return self.viewportTransform().map(QPointF(self.ursprung[0] + x, -(self.ursprung[1] + y)))

    def wand_punkt(self, id: str) -> QPointF | None:
        """Mitte der Wand in Koordinaten des Viewports (für Tests)."""
        lage = self.plan.wand(id) if self.plan is not None else None
        return None if lage is None else self._plan_nach_viewport(*lage.mitte)

    def fach_punkt(self, id: str) -> QPointF | None:
        """Mitte des Fachs in Koordinaten des Viewports (für Tests)."""
        lage = self.plan.feld(id) if self.plan is not None else None
        if lage is None:
            return None
        r = lage.rechteck
        return self._plan_nach_viewport((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)

    def scoop_punkt(self, id: str) -> QPointF | None:
        """Mitte der Rampe des Scoops im Fach `id` in Koordinaten des Viewports (für Tests)."""
        if self.plan is None or self.fachhoehe is None:
            return None
        s = next((s for s in fc.scoops_im_plan(self.plan, self.fachhoehe) if s.feld_id == id), None)
        if s is None:
            return None
        f = s.flaeche
        return self._plan_nach_viewport((f.x0 + f.x1) / 2, (f.y0 + f.y1) / 2)

    def plan_punkt(self, x: float, y: float) -> QPointF:
        """Punkt des Faecherplans in Koordinaten des Viewports (für Tests)."""
        return self._plan_nach_viewport(x, y)

    def wand_unter(self, maus: QPointF) -> str | None:
        """Trennwand, deren Mittellinie höchstens WAND_FANG_PX (mindestens die halbe Wanddicke) vom Viewport-Punkt
        entfernt verläuft."""
        if self.plan is None:
            return None
        maus = QPointF(maus)
        beste, abstand = None, max(WAND_FANG_PX, fc.wanddicke(self.plan) / 2 * self._px_je_mm())
        for w in self.plan.waende():
            (ax, ay), (bx, by) = w.linie
            a, b = self._plan_nach_viewport(ax, ay), self._plan_nach_viewport(bx, by)
            d = b - a
            laenge2 = d.x() ** 2 + d.y() ** 2
            t = 0.0
            if laenge2 > 1e-9:
                t = min(max(((maus - a).x() * d.x() + (maus - a).y() * d.y()) / laenge2, 0.0), 1.0)
            n = a + d * t
            abst = math.hypot(maus.x() - n.x(), maus.y() - n.y())
            if abst <= abstand:
                beste, abstand = w.id, abst
        return beste

    def fach_unter(self, maus: QPointF) -> str | None:
        if self.plan is None:
            return None
        x, y = self._plan_xy(self._szene(maus))
        if not (0 <= x <= self.plan.breite and 0 <= y <= self.plan.tiefe):
            return None
        lage = self.plan.feld_an(x, y)
        return lage.id if lage is not None else None

    def _kanten_kandidaten(self, x: float, y: float) -> list[tuple[str, str]]:
        """Fächer, deren Kante (Innenrand oder Wand) nah am Punkt liegt, mit der Achse der neuen Wand: an einer
        senkrechten Kante läuft sie quer (Lage in y), an einer waagerechten längs (Lage in x)."""
        grenze = WAND_KANTE_PX / self._px_je_mm()
        kandidaten = []
        for lage in self.plan.felder():
            r = lage.rechteck
            if r.y0 - grenze <= y <= r.y1 + grenze and (abs(x - r.x0) <= grenze or abs(x - r.x1) <= grenze):
                kandidaten.append((lage.id, sp.Y))
            if r.x0 - grenze <= x <= r.x1 + grenze and (abs(y - r.y0) <= grenze or abs(y - r.y1) <= grenze):
                kandidaten.append((lage.id, sp.X))
        return kandidaten

    def _wand_druck(self, maus: QPointF, strg: bool, umschalt: bool) -> bool:
        """Linksklick in einem Einsatz mit Fächern: Wand wählen und Verschieben beginnen, am Innenrand (oder mit
        Umschalt an einer Wand) eine neue Wand beginnen, sonst Fach wählen. True: der Klick ist verbraucht."""
        x, y = self._plan_xy(self._szene(maus))
        wand = self.wand_unter(maus)
        if wand is not None and not umschalt:
            self.wand_angeklickt.emit(wand, strg)
            lage = self.plan.wand(wand) if self.plan is not None else None
            if lage is None:
                return True
            ids = [wand] if strg else fc.flucht(self.plan, wand)
            achse, pos = lage.wand.achse, lage.wand.pos
            self._wand_zug = {"ids": ids, "achse": achse, "pos0": pos, "pos": pos, "maus": QPointF(maus),
                              "start": x if achse == sp.X else y, "bewegt": False,
                              "punkte": fc.rastpunkte(self.plan, ids), "grenzen": fc.grenzen(self.plan, ids)}
            return True
        innen = -1e-6 <= x <= self.plan.breite + 1e-6 and -1e-6 <= y <= self.plan.tiefe + 1e-6
        kandidaten = self._kanten_kandidaten(x, y) if innen else []
        if kandidaten:
            self._wand_neu = {"kandidaten": kandidaten, "maus": QPointF(maus), "start": (x, y), "feld": None}
            return True
        if not umschalt:                            # Block 141: Klick wählt das Fach beim Loslassen, Ziehen rahmt
            self._rahmen_starten(maus, strg, fach=True)
            return True
        self.fach_angeklickt.emit(self.fach_unter(maus) or "")
        return True

    def _wand_zug_bewegen(self, maus: QPointF, frei: bool) -> None:
        d = self._wand_zug
        if not d["bewegt"]:
            weg = maus - d["maus"]
            if math.hypot(weg.x(), weg.y()) <= KLICK_PX:
                return
            d["bewegt"] = True
        x, y = self._plan_xy(self._szene(maus))
        roh = d["pos0"] + (x if d["achse"] == sp.X else y) - d["start"]
        pos, _treffer = sp.rasten(roh, d["punkte"], WAND_RAST_PX / self._px_je_mm(), frei)
        lo, hi = d["grenzen"]
        pos = sp.runden(min(max(pos, lo), hi))
        treffer = [p for p in d["punkte"] if abs(p.pos - pos) < 0.05]
        live = self.plan.kopie()
        fc.waende_setzen(live, d["ids"], pos)
        d["pos"] = pos
        self._faecher_zeichnen(live, gruen=bool(treffer))
        text = fc.etikett(live, d["ids"][0]) + (tx("einsatz.wand_zug_bewegen.rastgrund",
                                                   text=treffer[0].text) if treffer else "")
        self._schild("_schild_wand", False).setzen(text, self._szene(maus), QPointF(14, 10))
        self.wand_hinweis.emit(text)
        self.wand_gezogen_live.emit(list(d["ids"]), pos)

    def _wand_neu_bewegen(self, maus: QPointF, frei: bool) -> None:
        d = self._wand_neu
        weg = maus - d["maus"]
        if d["feld"] is None and math.hypot(weg.x(), weg.y()) <= KLICK_PX:
            return
        x, y = self._plan_xy(self._szene(maus))
        sx, sy = d["start"]
        passend = [(f, a) for f, a in d["kandidaten"] if self.plan.feld(f).rechteck.enthaelt(x, y)]
        if not passend:
            return
        # die Achse, auf der sich die Maus weniger bewegt hat, ist die Lage der Wand
        feld_id, achse = min(passend, key=lambda t: abs((x - sx) if t[1] == sp.X else (y - sy)))
        lo, hi = self.plan.feld(feld_id).rechteck.spanne(achse)
        if hi - lo < 2 * self.plan.min_feld_mm - 1e-6:
            return
        punkte = fc.teilungs_rastpunkte(self.plan, feld_id, achse)
        pos, _treffer = sp.rasten(x if achse == sp.X else y, punkte, WAND_RAST_PX / self._px_je_mm(), frei)
        pos = sp.runden(min(max(pos, lo + self.plan.min_feld_mm), hi - self.plan.min_feld_mm))
        treffer = [p for p in punkte if abs(p.pos - pos) < 0.05]
        live = self.plan.kopie()
        neu = live.teilen(feld_id, achse, pos)
        d.update(feld=feld_id, achse=achse, pos=pos)
        self._faecher_zeichnen(live, gruen=bool(treffer), neu_id=neu)
        text = fc.etikett(live, neu) + (tx("einsatz.wand_neu_bewegen.rastgrund", text=treffer[0].text) if treffer else "")
        self._schild("_schild_wand", False).setzen(text, self._szene(maus), QPointF(14, 10))
        self.wand_hinweis.emit(text)

    def _wand_abbrechen(self) -> None:
        zug, self._wand_zug, self._wand_neu = self._wand_zug, None, None
        self._weg("_schild_wand")
        self._faecher_zeichnen(self.plan)
        self.wand_hinweis.emit("")
        if zug is not None and zug["bewegt"]:
            self.live_ende.emit()

    def _wand_los(self) -> None:
        zug, neu = self._wand_zug, self._wand_neu
        self._wand_zug = self._wand_neu = None
        self._weg("_schild_wand")
        self.wand_hinweis.emit("")
        if zug is not None:
            if zug["bewegt"]:
                self.live_ende.emit()
            if zug["bewegt"] and abs(zug["pos"] - zug["pos0"]) > 1e-6:
                self.wand_gezogen.emit(list(zug["ids"]), zug["pos"])
            else:
                self._faecher_zeichnen(self.plan)
        elif neu is not None:
            if neu["feld"] is None:                 # nur geklickt: Fach wählen
                self.fach_angeklickt.emit(self.fach_unter(neu["maus"]) or "")
            else:
                self.wand_gezeichnet.emit(neu["feld"], neu["achse"], neu["pos"])

    # Auswahlrahmen und Mehrfachauswahl (Block 141)

    def auswahl_items(self) -> list[QGraphicsItem]:
        """Gewählte Items der Mehrfachauswahl (Werkzeuge, Griffmulden, Formen, Texte, Codes, Zapfen)."""
        return [i for i in self.szene.selectedItems() if auswahl_paar(i) is not None]

    def gruppe_aktiv(self) -> bool:
        """Mehr als ein Element gewählt und nicht nur Werkzeuge oder eine Gruppe dabei: Ziehen eines gewählten bewegt
        alle gemeinsam, ohne Griffe. Mehrere Werkzeuge allein ohne Gruppe zieht weiter Qt (wie bisher)."""
        items = self.auswahl_items()
        if not items:
            return False
        paare = {auswahl_paar(i) for i in items}
        if any(m & paare for m in self.elementgruppen.values()):
            return True                             # auch eine Gruppe mit nur einem sichtbaren Mitglied
        return len(items) > 1 and not all(isinstance(i, TaschenItem) for i in items)

    # Gruppen (Block 141 Spur B)

    def gruppe_von(self, item: QGraphicsItem) -> frozenset | None:
        """Paare der Gruppe, zu der das Item gehört (nicht die betretene), sonst None."""
        paar = auswahl_paar(item) if item is not None else None
        if paar is None:
            return None
        return next((m for m in self.elementgruppen.values() if paar in m), None)

    def _gruppe_greifen(self, item: QGraphicsItem) -> bool:
        """Druck ohne Strg auf ein Mitglied einer Gruppe: die ganze Gruppe wählen (ist das Mitglied schon gewählt,
        bleibt die Auswahl, etwa Gruppe samt weiteren Elementen). True: Mitglied einer Gruppe."""
        m = self.gruppe_von(item)
        if m is None:
            return False
        if not item.isSelected():
            self.auswahl_gewuenscht.emit(list(m))
        return self._gueltig(item) and item.isSelected()

    def _gruppe_umschalten(self, item: QGraphicsItem) -> bool:
        """Strg+Klick auf ein Mitglied: die ganze Gruppe dazu oder weg. True: Mitglied einer Gruppe."""
        m = self.gruppe_von(item)
        if m is None:
            return False
        paare = {auswahl_paar(i) for i in self.auswahl_items()}
        self.auswahl_gewuenscht.emit(list(paare - m if item.isSelected() else paare | m))
        return True

    def _umschalten(self, item: QGraphicsItem) -> None:
        """Strg+Klick: ein Element oder seine ganze Gruppe zur Auswahl hinzu oder heraus."""
        if not self._gruppe_umschalten(item):
            item.setSelected(not item.isSelected())

    def _mitglied_unter(self, maus: QPointF) -> QGraphicsItem | None:
        """Mitglied einer Gruppe unter der Maus (Zapfen, Mulde, Form, Text, Code oder Werkzeug), sonst None. Was an
        einem Werkzeug hängt, ist kein Mitglied: ein Doppelklick darauf trifft das Werkzeug darunter und betritt es
        (so gewollt), liegt keines darunter, gilt er nicht der Gruppe."""
        kandidaten = [self.zapfen_unter(maus), self._muldenitem_unter(maus)]
        punkt = self.mapToScene(maus.toPoint())
        kandidaten += [i for i in self.szene.items(punkt) if isinstance(i, TaschenItem)][:1]
        return next((i for i in kandidaten if i is not None and self.gruppe_von(i) is not None), None)

    def gruppen_rahmen_zeichnen(self, gewaehlt=()) -> None:
        """Rahmen aller Gruppen neu: 2 mm um das Hüllrechteck der sichtbaren Mitglieder (Werkzeug mit Tasche samt
        Offset). Gewählte Gruppen durchgezogen und dicker."""
        for r in self._gruppen_rahmen.values():
            if self._gueltig(r):
                self.szene.removeItem(r)
        self._gruppen_rahmen = {}
        for kennung in self.alle_gruppen:
            r = GruppenRahmen(kennung)
            self.szene.addItem(r)
            self._gruppen_rahmen[kennung] = r
        self.gruppen_rahmen_aktualisieren(gewaehlt)

    def gruppen_rahmen_aktualisieren(self, gewaehlt=None) -> None:
        """Lage der Gruppenrahmen nach den Items (auch beim Ziehen), mit `gewaehlt` auch die Strichart."""
        if not self._gruppen_rahmen:
            return
        items: dict[tuple, QGraphicsItem] = {}
        for i in self.szene.items():
            paar = auswahl_paar(i)
            if paar is not None and i.isVisible() and getattr(i, "platzierung_id", None) is None:
                items[paar] = i
        for kennung, r in self._gruppen_rahmen.items():
            if not self._gueltig(r):
                continue
            pfade = [self._rahmen_pfad(items[p]).boundingRect() for p in self.alle_gruppen.get(kennung, ())
                     if p in items]
            if not pfade:
                r.setVisible(False)
                continue
            rechteck = pfade[0]
            for q in pfade[1:]:
                rechteck = rechteck.united(q)
            a = GRUPPENRAHMEN_ABSTAND_MM
            r.setRect(rechteck.adjusted(-a, -a, a, a))
            r.setVisible(True)
            if gewaehlt is not None:
                r.gewaehlt_setzen(kennung in gewaehlt)

    @property
    def gruppen_rahmen(self) -> dict[str, GruppenRahmen]:
        """Gezeichnete Gruppenrahmen je Kennung (für Tests und Prüfbilder)."""
        return {k: r for k, r in self._gruppen_rahmen.items() if self._gueltig(r)}

    @staticmethod
    def _rahmen_pfad(item: QGraphicsItem) -> QPainterPath:
        """Umriss eines Elements in der Szene für den Auswahlrahmen: Werkzeug mit seiner Tasche samt Offset (`shape`),
        Zapfen mit seinem Kreis (ohne die größere Trefferfläche), sonst die Form des Items."""
        if isinstance(item, ZapfenItem):
            pfad = QPainterPath()
            pfad.addEllipse(item.scenePos(), item.r, item.r)
            return pfad
        return item.mapToScene(item.shape())

    def elemente_im_rahmen(self, rechteck: QRectF, ganz: bool) -> list[tuple[str, object]]:
        """Elemente im Auswahlrahmen (Szene) wie in Fusion 360: `ganz` (von links nach rechts gezogen) nur ganz
        umschlossene, sonst reicht Berührung. Werkzeuge, freie Griffmulden, Formen, Texte, Codes und Zapfen; was an
        einem Werkzeug hängt, reist mit ihm und zählt nicht einzeln."""
        paare = []
        for i in self.szene.items():
            paar = auswahl_paar(i)
            if paar is None or getattr(i, "platzierung_id", None) is not None or not i.isVisible():
                continue
            pfad = self._rahmen_pfad(i)
            if pfad.isEmpty():
                continue
            if rechteck.contains(pfad.boundingRect()) if ganz else pfad.intersects(rechteck):
                paare.append(paar)
        return auswahl_sortiert(paare)

    def _rahmen_starten(self, maus: QPointF, strg: bool, fach: bool = False) -> None:
        """Druck auf die leere Fläche (im Bin mit Fächern: ins Fach): erst Ziehen über KLICK_PX zieht den Rahmen auf,
        ein Klick ohne Ziehen bleibt ein Klick (Fach wählen bzw. Auswahl aufheben)."""
        self._auswahlrahmen = {"druck": QPointF(maus), "anker": self._szene(maus), "strg": bool(strg), "fach": fach,
                               "aktiv": False, "item": None}

    def _rahmen_rechteck(self, maus: QPointF) -> tuple[QRectF, bool]:
        a, b = self._auswahlrahmen["anker"], self._szene(maus)     # Anker in der Szene: Zoom beim Aufziehen
        return QRectF(a, b).normalized(), b.x() >= a.x()

    @property
    def auswahlrahmen(self) -> QGraphicsRectItem | None:
        """Gezeichneter Auswahlrahmen, solange er aufgezogen wird (für Tests und Prüfbilder)."""
        r = self._auswahlrahmen
        return r["item"] if r is not None and self._gueltig(r["item"]) else None

    def _rahmen_bewegen(self, maus: QPointF) -> None:
        r = self._auswahlrahmen
        if not r["aktiv"]:
            d = maus - r["druck"]
            if math.hypot(d.x(), d.y()) <= KLICK_PX:
                return
            r["aktiv"] = True
        rechteck, ganz = self._rahmen_rechteck(maus)
        item = r["item"]
        if not self._gueltig(item):
            item = r["item"] = QGraphicsRectItem()
            item.setZValue(20)
            item.setAcceptedMouseButtons(Qt.NoButton)
            self.szene.addItem(item)
        # von links nach rechts durchgezogen (nur ganz umschlossene), von rechts nach links gestrichelt (Berührung)
        stift = QPen(farbe("akzent"), 1.0, Qt.SolidLine if ganz else Qt.DashLine)
        stift.setCosmetic(True)
        item.setPen(stift)
        item.setBrush(farbe("akzent", 40 if ganz else 24))
        item.setRect(rechteck)

    def _rahmen_abbrechen(self) -> None:
        r, self._auswahlrahmen = self._auswahlrahmen, None
        if r is not None and self._gueltig(r["item"]):
            self.szene.removeItem(r["item"])

    def _rahmen_los(self, maus: QPointF) -> None:
        r = self._auswahlrahmen
        rechteck, ganz = self._rahmen_rechteck(maus)
        self._rahmen_abbrechen()
        if r["aktiv"]:
            self.auswahl_gerahmt.emit(self.elemente_im_rahmen(rechteck, ganz), r["strg"])
        elif not r["strg"] and self.leerklick is not None and self.leerklick():
            pass                                    # abgefangen (Gruppe, Block 141 Spur B)
        elif r["fach"] and self.fach_unter(r["druck"]) is not None:    # nur geklickt: Fach wählen wie bisher
            self.fach_angeklickt.emit(self.fach_unter(r["druck"]))
        elif r["fach"] and not r["strg"]:           # Klick neben den Bin: Auswahl aufheben
            self.fach_angeklickt.emit("")
            self.szene.clearSelection()
        elif not r["strg"]:                         # Klick auf die leere Fläche: Auswahl aufheben (wie Qt)
            self.szene.clearSelection()

    def _sammel_huelle(self, item: QGraphicsItem) -> ra.Rechteck:
        if isinstance(item, ZapfenItem):
            return _modell_rechteck(self._rahmen_pfad(item).boundingRect())
        return self.huelle(item)

    def _sammel_starten(self, treffer: QGraphicsItem, punkt: QPointF, maus: QPointF) -> None:
        """Druck auf ein gewähltes Element einer Mehrfachauswahl: Ziehen bewegt alle gewählten gemeinsam. Gerastet
        wird das Hüllrechteck der ganzen Auswahl (S96), Alt hält frei. Was an einem gewählten Werkzeug hängt, zieht
        als Kind mit."""
        auswahl = self.auswahl_items()
        werkzeuge = [i for i in auswahl if isinstance(i, TaschenItem)]
        items = [i for i in auswahl if not any(w.isAncestorOf(i) for w in werkzeuge)]
        self._sammel = {"items": items, "pos0": [QPointF(i.pos()) for i in items], "maus": self._szene(maus),
                        "druck": QPointF(maus), "bewegt": False, "treffer": treffer, "v": QPointF(),
                        "rast": {"huelle": ra.huelle(self._sammel_huelle(i) for i in items),
                                 "bezuege": self.rast_bezuege(auswahl), "tasche": bool(werkzeuge)}}

    def _sammel_bewegen(self, maus: QPointF, frei: bool) -> None:
        z = self._sammel
        if not z["bewegt"]:
            d = maus - z["druck"]
            if math.hypot(d.x(), d.y()) <= KLICK_PX:
                return
            z["bewegt"] = True
        v = self._zug_rasten(z["rast"], self._szene(maus) - z["maus"], frei)
        z["v"] = v
        ids = []
        for i, p in zip(z["items"], z["pos0"]):
            if self._gueltig(i):
                i.setPos(p + v)
                if isinstance(i, TaschenItem):
                    ids.append(i.id)
        if ids:
            self._gruppen_loesen(ids, v)
        self.gruppen_rahmen_aktualisieren()

    def _sammel_zurueck(self) -> None:
        z, self._sammel = self._sammel, None
        self._rast_ende()
        if z is None:
            return
        for i, p in zip(z["items"], z["pos0"]):
            if self._gueltig(i):
                i.setPos(p)
        self._gruppen_zurueck()
        self.gruppen_rahmen_aktualisieren()

    def _sammel_los(self) -> None:
        z = self._sammel
        v = z["v"]
        if z["bewegt"] and (abs(v.x()) > 1e-6 or abs(v.y()) > 1e-6):
            self._sammel = None
            self._rast_ende()
            self.auswahl_gezogen.emit(v.x(), -v.y())
            return
        self._sammel_zurueck()
        if not z["bewegt"] and self._gueltig(z["treffer"]):
            m = self.gruppe_von(z["treffer"])
            if m is not None:                       # Mitglied einer Gruppe (Spur B): nur noch die Gruppe
                self.auswahl_gewuenscht.emit(list(m))
            else:
                self._nur_waehlen(z["treffer"])     # Klick ohne Ziehen auf ein gewähltes Element: nur noch dieses

    def _zuege_abbrechen(self) -> bool:
        """Laufenden Auswahlrahmen, gemeinsames Ziehen oder Strg+Druck abbrechen (Esc, verlorenes Loslassen).
        True: es lief etwas."""
        lief = self._auswahlrahmen is not None or self._sammel is not None or self._strg_druck is not None
        if lief:
            self._rahmen_abbrechen()
            if self._sammel is not None:
                self._sammel_zurueck()
            self._strg_druck = None
        return lief

    def _strg_bewegen(self, maus: QPointF) -> None:
        """Strg+Druck auf ein Werkzeug (Block 141): erst Ziehen über KLICK_PX nimmt es dazu und zieht die ganze
        Auswahl, gemischt oder nicht, gemeinsam."""
        z = self._strg_druck
        d = maus - z["druck"]
        if math.hypot(d.x(), d.y()) <= KLICK_PX:
            return
        self._strg_druck = None
        item = z["item"]
        if not self._gueltig(item):
            return
        if not item.isSelected():
            self._umschalten(item)                  # mit seiner Gruppe (Spur B)
        if self._gueltig(item) and item.isSelected():
            self._sammel_starten(item, self.mapToScene(z["druck"].toPoint()), z["druck"])
            self._sammel["bewegt"] = True

    def _strg_los(self) -> None:
        """Strg+Klick ohne Ziehen auf ein Werkzeug: zur Auswahl hinzu oder heraus (mit seiner Gruppe)."""
        z, self._strg_druck = self._strg_druck, None
        if self._gueltig(z["item"]):
            self._umschalten(z["item"])

    def _nur_waehlen(self, item: QGraphicsItem) -> None:
        art, id = auswahl_paar(item)
        signal = {"mulde": self.mulde_angeklickt, "form": self.form_angeklickt, "text": self.text_angeklickt,
                  "zapfen": self.zapfen_angeklickt}.get(art)
        if signal is not None:
            signal.emit(id)
        else:
            self.szene.clearSelection()
            item.setSelected(True)

    # Maus

    def element_unter(self, maus: QPointF) -> tuple[str, str] | None:
        """Element unter dem Viewport-Punkt in derselben Reihenfolge wie beim Linksklick, ohne etwas zu wählen:
        ("wand", id), ("fach", id), ("linie", id), ("oeffnung", Kennung), ("text" | "form" | "mulde", id),
        ("zone", id), ("tasche", id) oder None für die leere Fläche (S88)."""
        maus = QPointF(maus)
        zapfen = self.zapfen_unter(maus)
        if zapfen is not None:
            return "zapfen", zapfen.index
        if self.plan is not None:
            # Formen, Texte und Codes im Fach (Block 136) liegen über Wand und Fach
            item = self._muldenitem_unter(maus)
            if isinstance(item, (TextItem, FormItem)):
                return ("text" if isinstance(item, TextItem) else "form"), item.id
            wand = self.wand_unter(maus)
            if wand is not None:
                return "wand", wand
            fach = self.fach_unter(maus)
            if fach is not None:
                return "fach", fach
        punkt = self.mapToScene(maus.toPoint())
        linie = self._linie_unter(maus)
        if linie is not None:
            return "linie", linie.id
        if not any(isinstance(i, (TaschenItem, MuldeItem, FormItem, TextItem, ZoneItem))
                   for i in self.szene.items(punkt)):
            oeffnung = self.oeffnung_unter(punkt)
            if oeffnung is not None:
                return "oeffnung", oeffnung.kennung
        item = self._muldenitem_unter(maus)
        if item is not None:
            return ("text" if isinstance(item, TextItem) else "form" if isinstance(item, FormItem) else "mulde"), item.id
        for i in self.items(maus.toPoint()):
            if isinstance(i, ZoneItem):
                return "zone", i.id
            if isinstance(i, TaschenItem) and not getattr(i, "vorschau", False):
                return "tasche", i.id
        return None

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        event.accept()                          # das Menü öffnet der Rechtsklick ohne Ziehen (`rechtsklick`)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.RightButton and (self._auswahlrahmen is not None or self._sammel is not None):
            event.accept()                          # Rechtsklick während Rahmen oder gemeinsamem Ziehen: nichts
            return
        self._zuege_abbrechen()                     # hängengebliebener Rahmen oder Zug (Loslassen verpasst)
        self._klick = None
        if event.button() == Qt.RightButton:
            # Rechtsklick wählt nichts über die Szene, sonst ginge eine Mehrfachauswahl verloren (S88)
            self._rechts_druck = QPointF(event.position())
            self._rechts_ziehen.druck(event.position())
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            maus = event.position()
            punkt = self.mapToScene(maus.toPoint())
            if self.wand_modus is not None and self.plan is not None:
                self.wand_einziehen_an(self.wand_modus, QPointF(maus), bool(event.modifiers() & Qt.AltModifier))
                event.accept()
                return
            if self.linien_modus:
                # gerastet wie die Vorschau (Block 96), mit Alt frei
                ziel = self._linienpunkt_rasten(self._szene(maus), bool(event.modifiers() & Qt.AltModifier))
                if self._linie_neu is None:
                    self._linie_neu = {"punkte": [], "item": None}
                self._linie_neu["punkte"].append(ziel)
                self._linie_zeigen(None)
                event.accept()
                return
            # Zapfen (Block 131): ein vorhandener wird gezogen, auch im Zapfenmodus; sonst setzt der Modus einen. Der
            # Klick rastet nicht: Raster oder Fluchten schöben ihn leicht aus dem kleinen farbigen Bereich
            zapfen = self.zapfen_unter(maus)
            strg = bool(event.modifiers() & Qt.ControlModifier)
            if zapfen is not None and strg:         # Strg+Klick: zur Auswahl hinzu oder heraus (Block 141)
                self._umschalten(zapfen)
                event.accept()
                return
            if zapfen is not None and self._gruppe_greifen(zapfen):    # ganze Gruppe wählen und ziehen (Spur B)
                self._sammel_starten(zapfen, punkt, QPointF(maus))
                event.accept()
                return
            if zapfen is not None and zapfen.isSelected() and self.gruppe_aktiv():
                self._sammel_starten(zapfen, punkt, QPointF(maus))     # die ganze Auswahl zieht mit (Block 141)
                event.accept()
                return
            if zapfen is not None:
                self.zapfen_angeklickt.emit(zapfen.index)
                if self._gueltig(zapfen):
                    self._zapfen_zug = {"item": zapfen, "index": zapfen.index, "start": zapfen.pos(),
                                        "maus": QPointF(punkt), "druck": QPointF(maus), "bewegt": False,
                                        "rast": self._rast_vorbereiten(zapfen)}
                event.accept()
                return
            if self.zapfen_modus:
                self.zapfen_gesetzt.emit(punkt.x(), -punkt.y())
                event.accept()
                return
            # ein Griff unter der Maus geht vor dem Anlegen eines neuen Elements (S95)
            if ((self.mulden_modus or self.text_modus or self.form_modus is not None)
                    and self._griff_druck(maus, punkt, event.modifiers())):
                event.accept()
                return
            alt = bool(event.modifiers() & Qt.AltModifier)
            if self.mulden_modus:
                self._aufziehen_abbrechen()
                punkt = self.punkt_rasten(punkt, alt)          # Anfang der Mulde rastet (S96)
                item = MuldeItem("", punkt, punkt, em.MULDE_BREITE_MM, vorschau=True)
                self.szene.addItem(item)
                self._mulde_neu = {"start": QPointF(punkt), "ziel": QPointF(punkt), "item": item}
                event.accept()
                return
            if self.text_modus:
                art = self.text_art
                self.text_modus_setzen(False)
                punkt = self.punkt_rasten(punkt, alt)          # Mitte des Texts oder Codes rastet (S96)
                self._rast_ende()
                (self.code_gesetzt if art == em.BESCHRIFTUNG_CODE else self.text_gesetzt).emit(punkt.x(), -punkt.y())
                event.accept()
                return
            if self.form_modus is not None:
                self._form_aufziehen_abbrechen()
                art = self.form_modus
                bezuege = self.rast_bezuege()
                punkt = self.punkt_rasten(punkt, alt, bezuege)     # Anfang (Ecke, beim Kreis die Mitte) rastet (S96)
                mitte, breite, laenge = self._form_masse(art, punkt, punkt, False)
                item = FormItem("", art, mitte, 0.0, breite, laenge, vorschau=True)
                self.szene.addItem(item)
                self._form_neu = {"art": art, "start": QPointF(punkt), "ziel": QPointF(punkt), "item": item,
                                  "masse": (mitte, breite, laenge), "bezuege": bezuege}
                event.accept()
                return
            if self.plan is not None and not self._element_vor_wand(maus):
                mod = event.modifiers()
                self.setFocus()
                if self._wand_druck(QPointF(maus), bool(mod & Qt.ControlModifier), bool(mod & Qt.ShiftModifier)):
                    event.accept()
                    return
            if not strg and self._griff_druck(maus, punkt, event.modifiers()):
                event.accept()
                return
            ueber_griff = self.griff is not None and self.itemAt(maus.toPoint()) is self.griff
            linie = self._linie_unter(maus) if not ueber_griff else None
            if linie is not None:
                # wählt sie; Ziehen verschiebt sie ganz (Block 96), ein Klick ohne Ziehen wählt nur
                id = linie.id
                self.linie_angeklickt.emit(id)
                item = self.linienitem(id)
                if self._gueltig(item):
                    self._linie_zug_starten(item, None, self._szene(maus), maus)
                event.accept()
                return
            # genau an der Form der Items prüfen (Szene), nicht mit dem Pixel der Ansicht: sonst gilt ein Klick knapp
            # neben dem Umriss noch als Klick auf das Werkzeug, und die Kante der Öffnung ist kaum zu treffen
            if not ueber_griff and not any(isinstance(i, (TaschenItem, MuldeItem, FormItem, TextItem, ZoneItem))
                                           for i in self.szene.items(punkt)):
                oeffnung = self.oeffnung_unter(punkt)
                if oeffnung is not None:
                    self.oeffnung_angeklickt.emit(oeffnung.kennung, bool(event.modifiers() & Qt.ControlModifier))
                    event.accept()
                    return
            item = self._muldenitem_unter(maus)
            if (isinstance(item, MuldeItem) and event.modifiers() & Qt.AltModifier
                    and self._werkzeug_unter_mulde(maus, item)):
                item = None                             # Alt: das Werkzeug darunter greifen (Block 103)
            if item is not None and not ueber_griff and strg and not alt:
                self._umschalten(item)                  # Strg+Klick: zur Auswahl hinzu oder heraus (Block 141)
                event.accept()
                return
            if item is not None and not ueber_griff and self._gruppe_greifen(item):
                self._sammel_starten(item, punkt, QPointF(maus))       # ganze Gruppe wählen und ziehen (Spur B)
                event.accept()
                return
            if item is not None and not ueber_griff and item.isSelected() and self.gruppe_aktiv():
                self._sammel_starten(item, punkt, QPointF(maus))       # die ganze Auswahl zieht mit (Block 141)
                event.accept()
                return
            if item is not None and not ueber_griff:
                if isinstance(item, TextItem):
                    self.text_angeklickt.emit(item.id)    # wählt ihn (ohne Neuaufbau), Ziehen verschiebt ihn
                    if self._gueltig(item):
                        self._textgriff_starten(item, "mitte", punkt)
                elif isinstance(item, FormItem):
                    self.form_angeklickt.emit(item.id)    # wählt sie (ohne Neuaufbau), Ziehen verschiebt sie
                    if self._gueltig(item):
                        self._formgriff_starten(item, "mitte", punkt)
                else:
                    self.mulde_angeklickt.emit(item.id)   # wählt sie (ohne Neuaufbau), Ziehen verschiebt sie
                    if self._gueltig(item):
                        self._muldengriff_starten(item, "mitte", punkt)
                event.accept()
                return
        if event.button() == Qt.LeftButton and self._werkzeuggriff_druck(QPointF(event.position())):
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._leer_oder_gruppe(event):
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            self._klick = {"start": QPointF(event.position()), "werkzeug": self._aktives_werkzeug(), "bewegt": False}
        super().mousePressEvent(event)

    def _leer_oder_gruppe(self, event) -> bool:
        """Linksdruck, den sonst Qt bekäme (Block 141): auf ein gewähltes Werkzeug einer gemischten Auswahl beginnt
        das gemeinsame Ziehen, auf die leere Fläche (ohne Umschalt) der Auswahlrahmen. True: verbraucht."""
        mod = event.modifiers()
        maus = QPointF(event.position())
        punkt = self.mapToScene(maus.toPoint())
        treffer = next((i for i in self.szene.items(punkt) if i.flags() & QGraphicsItem.ItemIsSelectable), None)
        if isinstance(treffer, TaschenItem) and not mod & Qt.ControlModifier and self._gruppe_greifen(treffer):
            self._sammel_starten(treffer, punkt, maus)              # ganze Gruppe wählen und ziehen (Spur B)
            return True
        if (isinstance(treffer, TaschenItem) and treffer.isSelected() and not mod & Qt.ControlModifier
                and self.gruppe_aktiv()):
            self._sammel_starten(treffer, punkt, maus)
            return True
        if (isinstance(treffer, TaschenItem) and mod & Qt.ControlModifier
                and (any(not isinstance(i, TaschenItem) for i in self.auswahl_items())
                     or self.gruppe_von(treffer) is not None or self.gruppe_aktiv())):
            # Strg auf ein Werkzeug bei einer Auswahl mit anderen Arten: Qt zöge sonst nur die Werkzeuge
            self._strg_druck = {"item": treffer, "druck": QPointF(maus)}
            return True
        if treffer is None and not mod & Qt.ShiftModifier:
            self._rahmen_starten(maus, bool(mod & Qt.ControlModifier))
            return True
        return False

    def _werkzeuggriff_druck(self, maus: QPointF) -> bool:
        """Druck auf den Drehgriff des gewählten Werkzeugs: Drehen beginnt, geschlossene Hand."""
        g = self.griff
        if g is None or self.itemAt(maus.toPoint()) is not g:
            return False
        item = self.taschenitem(g.id)
        if item is None:
            return False
        drehpunkt = item.mapToScene(item.drehpunkt)
        self._drehen = {"id": g.id, "item": item, "drehpunkt": drehpunkt, "start": item.drehung,
                        "grad": item.drehung, "maus": self._winkel(drehpunkt, self.mapToScene(maus.toPoint()))}
        g.setCursor(Qt.ClosedHandCursor)
        self.viewport().setCursor(Qt.ClosedHandCursor)
        self._griff_zeiger = True
        return True

    def neu_aufgebaut(self) -> None:
        """Die Ansicht hat die Szene neu aufgebaut (etwa Strg+Z mitten im Ziehen): ein laufendes Ziehen an einem Griff
        einer Form, eines Texts oder einer Mulde endet, der Zeiger zeigt sofort wieder, was unter der Maus liegt."""
        self._rast_ende()
        self._zapfen_zug = None
        self._sammel = self._strg_druck = None      # Items der alten Szene (Block 141)
        self._gruppen_rahmen = {}                   # mit der Szene geleert (Spur B)
        if self._form_griff is None and self._text_griff is None and self._mulde_griff is None:
            return
        self._form_griff = self._text_griff = self._mulde_griff = None
        self._weg("_schild_winkel")
        self._zeiger_nach_ziehen()

    def _griff_druck(self, maus: QPointF, punkt: QPointF, tasten) -> bool:
        """Druck auf einen Griff einer Schnittlinie, eines Texts, einer Form oder einer Mulde: Ziehen beginnt. Am
        Drehgriff zeigt der Zeiger die geschlossene Hand bis zum Loslassen (S95)."""
        griff = self._liniengriff_unter(maus)
        item = self.linienitem(griff.id) if griff is not None else None
        if item is not None:
            self._linie_zug_starten(item, griff.index, self._szene(maus), maus)
            return True
        griff = self._textgriff_unter(maus)
        item = self.textitem(griff.id) if griff is not None else None
        if item is not None:
            self._textgriff_starten(item, griff.art, punkt)
            self._zeiger_beim_ziehen(griff)
            return True
        griff = self._formgriff_unter(maus)
        item = self.formitem(griff.id) if griff is not None else None
        if item is not None:
            self._formgriff_starten(item, griff.art, punkt)
            self._zeiger_beim_ziehen(griff)
            return True
        griff = self._muldengriff_unter(maus)
        item = self.muldeitem(griff.id) if griff is not None else None
        if (item is not None and griff.art == "mitte" and tasten & Qt.AltModifier
                and self._werkzeug_unter_mulde(maus, item)):
            item = None                             # Alt: das Werkzeug unter der Mulde (Block 103)
        if item is not None:
            self._muldengriff_starten(item, griff.art, punkt)
            self._zeiger_beim_ziehen(griff)
            return True
        return self._werkzeuggriff_druck(maus)      # im Modus geht auch der Drehgriff des Werkzeugs vor

    # Mauszeiger über den Griffen (S95): eigener Zeiger statt des Moduskreuzes, geschlossene Hand beim Drehen

    def _griff_zeiger_unter(self, maus: QPointF) -> Qt.CursorShape | None:
        for unter in (self._liniengriff_unter, self._textgriff_unter, self._formgriff_unter, self._muldengriff_unter):
            g = unter(maus)
            if g is not None:
                return g.zeiger()
        if self.griff is not None and self.itemAt(maus.toPoint()) is self.griff:
            return Qt.OpenHandCursor
        return None

    def _modus_zeiger(self) -> None:
        """Zeiger des laufenden Modus (Kreuz, beim Text der Textcursor) oder der normale."""
        if self.text_modus:
            self.viewport().setCursor(Qt.CrossCursor if self.text_art == em.BESCHRIFTUNG_CODE else Qt.IBeamCursor)
        elif (self.wand_modus is not None or self.linien_modus or self.mulden_modus or self.form_modus is not None
              or self.zapfen_modus):
            self.viewport().setCursor(Qt.CrossCursor)
        else:
            self.viewport().unsetCursor()

    def _zeiger_setzen(self, maus: QPointF) -> None:
        """Über einem Griff dessen Zeiger, sonst wieder der des Modus (nur, wenn vorher ein Griffzeiger stand)."""
        zeiger = self._griff_zeiger_unter(maus)
        if zeiger is not None:
            self.viewport().setCursor(zeiger)
            self._griff_zeiger = True
        elif self._griff_zeiger:
            self._griff_zeiger = False
            self._modus_zeiger()

    def _zeiger_beim_ziehen(self, griff: MuldenGriff) -> None:
        if griff.art == "drehen":
            self.viewport().setCursor(Qt.ClosedHandCursor)
            self._griff_zeiger = True

    def _zeiger_nach_ziehen(self, maus: QPointF | None = None) -> None:
        """Nach dem Loslassen oder Abbrechen: Zeiger nach dem, was jetzt unter der Maus liegt."""
        if maus is None:
            maus = QPointF(self.viewport().mapFromGlobal(QCursor.pos()))
        self._griff_zeiger = True
        self._zeiger_setzen(maus)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._rechts_druck is not None:
            d = event.position() - self._rechts_druck
            if math.hypot(d.x(), d.y()) > KLICK_PX:
                self._rechts_druck = None           # gezogen: kein Menü mehr
        # Rechts-Ziehen verschiebt den Ausschnitt (Block 97), bei jeder Bewegung bis zum Loslassen (Block 97a)
        if self._rechts_ziehen.aktiv and self._rechts_ziehen.zug(event.position()):
            event.accept()
            return
        if ((self._auswahlrahmen is not None or self._sammel is not None or self._strg_druck is not None)
                and not event.buttons() & Qt.LeftButton):
            self._zuege_abbrechen()                 # Loslassen ging verloren (etwa außerhalb des Fensters)
        if self._strg_druck is not None:            # Strg+Druck auf ein Werkzeug (Block 141)
            self._strg_bewegen(QPointF(event.position()))
            if self._sammel is None:
                event.accept()
                return
        if self._auswahlrahmen is not None:         # Auswahlrahmen (Block 141)
            self._rahmen_bewegen(QPointF(event.position()))
            event.accept()
            return
        if self._sammel is not None:                # Mehrfachauswahl gemeinsam ziehen, Alt frei (Block 141, S96)
            self._sammel_bewegen(QPointF(event.position()), bool(event.modifiers() & Qt.AltModifier))
            event.accept()
            return
        if self._wand_zug is not None:              # Trennwand: Alt rastet frei in ganzen mm
            self._wand_zug_bewegen(QPointF(event.position()), bool(event.modifiers() & Qt.AltModifier))
            return
        if self._wand_neu is not None:
            self._wand_neu_bewegen(QPointF(event.position()), bool(event.modifiers() & Qt.AltModifier))
            return
        if self.wand_modus is not None and self.plan is not None:
            self._wand_modus_zeigen(QPointF(event.position()), bool(event.modifiers() & Qt.AltModifier))
            return
        frei = bool(event.modifiers() & Qt.ShiftModifier)
        alt = bool(event.modifiers() & Qt.AltModifier)       # Raster und Ausrichten aus (S96)
        if self._linie_neu is not None:             # Fang und Ausrichtung, mit Alt frei (Block 96)
            self._linie_zeigen(self._szene(event.position()), bool(event.modifiers() & Qt.AltModifier))
            return
        if self.linien_modus:                       # vor dem ersten Punkt: Fangmarke beim Überfahren (Block 96a)
            self._linienpunkt_rasten(self._szene(event.position()), bool(event.modifiers() & Qt.AltModifier))
            return
        if self._linie_griff is not None:           # Umschalt: nur x oder y
            self._liniengriff_bewegen(self._szene(event.position()), bool(event.modifiers() & Qt.AltModifier),
                                      frei, QPointF(event.position()))
            return
        if self._zapfen_zug is not None:            # Zapfen ziehen: rastet wie die übrigen Elemente, Alt frei (S96)
            z = self._zapfen_zug
            if not self._gueltig(z["item"]):
                self._zapfen_zug = None
                return
            d = event.position() - z["druck"]
            if math.hypot(d.x(), d.y()) > KLICK_PX:
                z["bewegt"] = True
            if z["bewegt"]:
                v = self._zug_rasten(z["rast"], self.mapToScene(event.position().toPoint()) - z["maus"], alt)
                z["item"].setPos(z["start"] + v)
            return
        if self._klick is not None:
            d = event.position() - self._klick["start"]
            if math.hypot(d.x(), d.y()) > KLICK_PX:
                self._klick["bewegt"] = True
        if self._mulde_neu is not None:
            self._aufziehen_bewegen(self.mapToScene(event.position().toPoint()), frei, alt)
            return
        if self._mulde_griff is not None:
            self._muldengriff_bewegen(self.mapToScene(event.position().toPoint()), frei, alt)
            return
        if self._form_neu is not None:
            self._form_aufziehen_bewegen(self.mapToScene(event.position().toPoint()), frei, alt)
            return
        if self._form_griff is not None:
            self._formgriff_bewegen(self.mapToScene(event.position().toPoint()), frei, alt)
            return
        if self._text_griff is not None:              # Text: Alt rastet frei (S27a), Umschalt auch
            self._textgriff_bewegen(self.mapToScene(event.position().toPoint()),
                                    bool(event.modifiers() & (Qt.AltModifier | Qt.ShiftModifier)), alt)
            return
        if self._drehen is not None:
            self._drehen_bewegen(self.mapToScene(event.position().toPoint()),
                                 bool(event.modifiers() & Qt.ShiftModifier))
            return
        super().mouseMoveEvent(event)
        if not event.buttons() & Qt.LeftButton:
            self._zeiger_setzen(QPointF(event.position()))
        if event.buttons() & Qt.LeftButton:
            bewegt = self._bewegte()
            # Raster und Ausrichten, Alt frei (S96); erst nach echtem Ziehen, ein zittriger Klick rastet nicht
            if (bewegt or self._rast_zug is not None) and (self._klick is None or self._klick["bewegt"]):
                bewegt = self._werkzeuge_rasten(bewegt, alt)
            if bewegt:
                d = bewegt[0].pos()
                g = self.griff
                if g is not None and any(i.id == g.id for i in bewegt):
                    g.setPos(g.anker + d)
                self._gruppen_loesen([i.id for i in bewegt], d)
                self._live = True
                self.gezogen_live.emit([i.id for i in bewegt], d.x(), -d.y())
                self.gruppen_rahmen_aktualisieren()  # Gruppenrahmen ziehen mit (Block 141 Spur B)

    def einpassen(self, rahmen: QRectF | None = None) -> None:
        if rahmen is not None:
            self.rahmen = rahmen
        rand = 12.0
        r = self.rahmen.adjusted(-rand, -rand, rand, rand)
        self.szene.setSceneRect(r.adjusted(-2000, -2000, 2000, 2000))
        leiste = getattr(self, "linke_leiste", None)
        links = leiste.width() + 12 if leiste is not None and leiste.isVisibleTo(self) else 0
        vp = self.viewport().rect()
        if links and vp.width() > 2 * links and r.width() > 0 and r.height() > 0:
            # wie fitInView, aber rechts neben der Zeichenleiste mittig (Block 116)
            s = min((vp.width() - links - 4) / r.width(), (vp.height() - 4) / r.height())
            self.resetTransform()
            self.scale(s, s)
            self.centerOn(r.center() - QPointF(links / 2 / s, 0))
        else:
            self.fitInView(r, Qt.KeepAspectRatio)
        benutzer_bewegt_setzen(self, False)

    def legende_setzen(self, zeigen: bool, rot: bool = False) -> None:
        """Legende der Farben (Block 101): Werkzeugkontur, Ausschnitt, dazu Rot nur, wenn etwas rot ist."""
        eintraege = [(FARBE_WERKZEUG, tx("einsatz.legende_setzen.werkzeugkontur")), (FARBE_AUSSCHNITT,
                                                                                     tx("einsatz.legende_setzen.ausschnitt"))]
        if rot:
            eintraege.append(("fehler", tx("einsatz.legende_setzen.knapp")))
        self.legende.eintraege_setzen(eintraege)
        self._legende_platzieren()
        self.legende.setVisible(zeigen)
        self.legende.raise_()

    def _legende_platzieren(self) -> None:
        if getattr(self, "legende", None) is None:   # Größenänderung schon im Konstruktor
            return
        vp = self.viewport().geometry()
        r = Legende.RAND
        x, y = vp.left() + r, vp.bottom() - self.legende.height() - r + 1
        leiste = getattr(self, "linke_leiste", None)
        if leiste is not None and leiste.isVisibleTo(self) and leiste.geometry().bottom() + r > y:
            x = leiste.geometry().right() + r           # neben die Zeichenleiste, wenn sie bis unten reicht
        self.legende.move(x, y)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._legende_platzieren()
        if not vom_benutzer_bewegt(self):           # selbst gezoomt oder geschoben: Ausschnitt behalten (Block 97)
            self.einpassen()

    def wheelEvent(self, event) -> None:  # noqa: N802
        # um die Mausposition: der Punkt unter der Maus bleibt stehen, auch bei knappem sceneRect (Block 97b)
        gui_ansicht.zoomen(self, 1.15 ** (event.angleDelta().y() / 120), event.position())

    # Ablegen aus der Bibliothek (QGraphicsView würde ohne annehmendes Item ablehnen)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasFormat(MIME_KENNUNG):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802
        self.dragEnterEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802
        if not event.mimeData().hasFormat(MIME_KENNUNG):
            event.ignore()
            return
        kennung = bytes(event.mimeData().data(MIME_KENNUNG)).decode("utf-8")
        punkt = self.mapToScene(event.position().toPoint())
        # immer Kopieren: ein Verschieben (Umschalt) würde die Zeile aus der Liste links löschen
        event.setDropAction(Qt.CopyAction)
        event.accept()
        # erst nach dem Ende des Ziehens auswerten: die Höhenabfrage öffnet einen Dialog
        x, y = punkt.x(), -punkt.y()
        self.ablage_frei = bool(event.modifiers() & Qt.AltModifier)    # Alt: nicht rasten (S96)
        QTimer.singleShot(0, lambda: self.abgelegt.emit(kennung, x, y))

    # Verschieben mit der Maus und Drehen am Griff: ein Schritt je Ziehen

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        durch, self._mulde_durchgreifen = self._mulde_durchgreifen, None
        if durch is not None and self._gueltig(durch):    # Alt+Klick durch die Mulde vorbei (Block 103)
            durch.setAcceptedMouseButtons(Qt.AllButtons)
        if event.button() == Qt.LeftButton:
            if self._rast_zug is not None:
                # Rechts-Ziehen während des Ziehens wiederholt die Mausbewegung ungerastet: hier neu rasten
                self._werkzeuge_rasten([], bool(event.modifiers() & Qt.AltModifier))
            self._rast_ende()                       # Rastung und ihre Anzeige gelten nur beim Ziehen (S96)
        if event.button() == Qt.RightButton:
            druck, self._rechts_druck = self._rechts_druck, None
            klick = self._rechts_ziehen.los()
            event.accept()
            if druck is not None and klick:
                d = event.position() - druck
                if math.hypot(d.x(), d.y()) <= KLICK_PX:
                    if self.linien_modus:
                        # Rechtsklick schließt die Schnittlinie ab wie Enter, mit weniger als zwei Punkten wie Esc
                        # (Peter, Block 126); kein Menü, solange das Werkzeug läuft
                        self._linie_beenden()
                    else:
                        self.rechtsklick.emit(QPointF(event.position()))
            return
        if self._strg_druck is not None and event.button() == Qt.LeftButton:
            self._strg_los()
            event.accept()
            return
        if self._auswahlrahmen is not None and event.button() == Qt.LeftButton:
            self._rahmen_los(QPointF(event.position()))
            event.accept()
            return
        if self._sammel is not None and event.button() == Qt.LeftButton:
            self._sammel_los()
            self._zeiger_nach_ziehen(QPointF(event.position()))
            event.accept()
            return
        if self._wand_zug is not None or self._wand_neu is not None:
            self._wand_los()
            event.accept()
            return
        if self._zapfen_zug is not None:
            z, self._zapfen_zug = self._zapfen_zug, None
            self._rast_ende()
            if self._gueltig(z["item"]):
                pos = z["item"].pos()
                if z["bewegt"] and (abs(pos.x() - z["start"].x()) > 1e-6 or abs(pos.y() - z["start"].y()) > 1e-6):
                    self.zapfen_gezogen.emit(z["index"], pos.x(), -pos.y())
            event.accept()
            return
        if self.linien_modus:
            event.accept()                          # der Punkt kam beim Drücken
            return
        if self._text_griff is not None:
            d, self._text_griff = self._text_griff, None
            self._weg("_schild_winkel")
            if self._gueltig(d["item"]):
                mitte, drehung, hoehe = d["werte"]
                if (abs(mitte.x() - d["mitte0"].x()) > 1e-6 or abs(mitte.y() - d["mitte0"].y()) > 1e-6
                        or abs(drehung - d["drehung0"]) > 1e-6 or abs(hoehe - d["hoehe0"]) > 1e-6):
                    self.text_gezogen.emit(d["id"], d["art"], mitte.x(), -mitte.y(), drehung, hoehe)
                else:
                    self.griff_aktualisieren()
            self._zeiger_nach_ziehen(QPointF(event.position()))
            event.accept()
            return
        if self._linie_griff is not None:
            d, self._linie_griff = self._linie_griff, None
            self._linien_hilfen_weg()
            if self._gueltig(d["item"]):
                d["item"].bearbeitet = False
                if any(math.hypot(a.x() - b.x(), a.y() - b.y()) > 1e-6 for a, b in zip(d["punkte"], d["punkte0"])):
                    self.linie_gezogen.emit(d["id"], [(q.x(), -q.y()) for q in d["punkte"]])
                else:
                    self.griff_aktualisieren()
            event.accept()
            return
        if self._mulde_neu is not None:
            d = self._mulde_neu
            self._aufziehen_abbrechen()
            self.mulden_modus_setzen(False)
            a, b = d["start"], d["ziel"]
            self.mulde_aufgezogen.emit(a.x(), -a.y(), b.x(), -b.y())
            event.accept()
            return
        if self._form_neu is not None:
            d = self._form_neu
            self._form_aufziehen_abbrechen()
            art = d["art"]
            self.form_modus_setzen(None)
            mitte, breite, laenge = d["masse"]
            self.form_aufgezogen.emit(art, mitte.x(), -mitte.y(), breite, laenge)
            event.accept()
            return
        if self._form_griff is not None:
            d, self._form_griff = self._form_griff, None
            self._weg("_schild_winkel")
            if self._gueltig(d["item"]):
                mitte, drehung, breite, laenge = d["werte"]
                if (abs(mitte.x() - d["mitte0"].x()) > 1e-6 or abs(mitte.y() - d["mitte0"].y()) > 1e-6
                        or abs(drehung - d["drehung0"]) > 1e-6 or abs(breite - d["breite0"]) > 1e-6
                        or abs(laenge - d["laenge0"]) > 1e-6):
                    self.form_gezogen.emit(d["id"], d["art"], mitte.x(), -mitte.y(), drehung, breite, laenge)
                else:
                    self.griff_aktualisieren()
            self._zeiger_nach_ziehen(QPointF(event.position()))
            event.accept()
            return
        if self._mulde_griff is not None:
            d, self._mulde_griff = self._mulde_griff, None
            self._weg("_schild_winkel")
            if self._gueltig(d["item"]):
                a, b = d["a"], d["b"]
                if max(abs(a.x() - d["a0"].x()), abs(a.y() - d["a0"].y()), abs(b.x() - d["b0"].x()),
                       abs(b.y() - d["b0"].y())) > 1e-6:
                    self.mulde_gezogen.emit(d["id"], d["art"], a.x(), -a.y(), b.x(), -b.y())
                else:
                    self.griff_aktualisieren()
            self._zeiger_nach_ziehen(QPointF(event.position()))
            event.accept()
            return
        if self._drehen is not None:
            d, self._drehen = self._drehen, None
            self._weg("_schild_winkel")
            self._weg("_schild_hinweis")
            self.live_ende.emit()
            if abs((d["grad"] - d["start"] + 180) % 360 - 180) > 1e-6:
                self.gedreht.emit(d["id"], d["grad"])
            else:
                if self._gueltig(d["item"]):
                    d["item"].setRotation(0)
                self._gruppen_zurueck()
                self.griff_aktualisieren()
            self._zeiger_nach_ziehen(QPointF(event.position()))
            event.accept()
            return
        super().mouseReleaseEvent(event)
        bewegt = self._bewegte()
        if self._live:
            self._live = False
            self._weg("_schild_hinweis")
            self.live_ende.emit()
        klick, self._klick = self._klick, None
        if bewegt:
            d = bewegt[0].pos()
            self.gezogen.emit([i.id for i in bewegt], d.x(), -d.y())
            return
        if self._geloest or (klick is not None and klick["bewegt"]):
            # hin und genau zurück gezogen: nichts bewegt, kein Neuaufbau; Gesamtumriss und Griff zurück (Block 101a)
            self._gruppen_zurueck()
            self.griff_aktualisieren()
        if klick is not None and not klick["bewegt"] and klick["werkzeug"] is not None:
            # Klick ohne Ziehen auf das Werkzeug, an dem schon gearbeitet wird: Teil der Tasche wählen
            tasche = next((i for i in self.items(klick["start"].toPoint()) if isinstance(i, TaschenItem)), None)
            if tasche is not None and tasche.id == klick["werkzeug"]:
                punkt = self.mapToScene(klick["start"].toPoint())
                self.teil_angeklickt.emit(tasche.id, punkt.x(), -punkt.y())

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if self.zapfen_modus and event.button() == Qt.LeftButton:
            event.accept()                          # der zweite Klick setzt keinen zweiten Zapfen
            return
        if self.linien_modus and event.button() == Qt.LeftButton:
            self._linie_beenden()                   # der Punkt kam mit dem ersten Klick
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._gruppe_doppelklick(QPointF(event.position())):
            event.accept()
            return
        if self.plan is not None and event.button() == Qt.LeftButton:
            wand = self.wand_unter(QPointF(event.position()))
            if wand is not None:
                self.wand_doppelklick.emit(wand)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _gruppe_doppelklick(self, maus: QPointF) -> bool:
        """Doppelklick auf ein Mitglied einer Gruppe (Spur B): nur dieses wählen („in die Gruppe gehen“). Im Bin mit
        Fächern geht eine Wand unter der Maus vor, außer ein Element liegt davor (wie beim Klick)."""
        if self.plan is not None and self.wand_unter(maus) is not None and not self._element_vor_wand(maus):
            return False
        item = self._mitglied_unter(maus)
        if item is None:
            return False
        self._zuege_abbrechen()
        self.gruppe_doppelklick.emit(auswahl_paar(item))
        return True

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key_Escape and (self._auswahlrahmen is not None or self._sammel is not None
                                             or self._strg_druck is not None):
            self._zuege_abbrechen()
            event.accept()
            return
        if event.key() == Qt.Key_Escape and (self._wand_zug is not None or self._wand_neu is not None):
            self._wand_abbrechen()
            event.accept()
            return
        if event.key() == Qt.Key_Escape and self.wand_modus is not None:
            self.wand_modus_setzen(None)
            event.accept()
            return
        if self.linien_modus and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._linie_beenden()
            event.accept()
            return
        if event.key() == Qt.Key_Escape and (self.linien_modus or self._linie_griff is not None):
            if self._linie_griff is not None:
                self._liniengriff_abbrechen()
            self.linien_modus_setzen(False)
            event.accept()
            return
        if event.key() == Qt.Key_Escape and (self.mulden_modus or self._mulde_griff is not None):
            if self._mulde_griff is not None:
                self._muldengriff_abbrechen()
            self.mulden_modus_setzen(False)
            event.accept()
            return
        if event.key() == Qt.Key_Escape and (self.text_modus or self._text_griff is not None):
            if self._text_griff is not None:
                self._textgriff_abbrechen()
            self.text_modus_setzen(False)
            event.accept()
            return
        if event.key() == Qt.Key_Escape and (self.form_modus is not None or self._form_griff is not None):
            if self._form_griff is not None:
                self._formgriff_abbrechen()
            self.form_modus_setzen(None)
            event.accept()
            return
        if event.key() == Qt.Key_Escape and (self.zapfen_modus or self._zapfen_zug is not None):
            if self._zapfen_zug is not None:
                self._zapfen_zug_abbrechen()
            else:
                self.zapfen_modus_setzen(False)
            event.accept()
            return
        if event.key() == Qt.Key_Escape and self._drehen is None:
            self.esc_gedrueckt.emit()
            event.accept()
            return
        schritt = SCHRITT_FEIN_MM if event.modifiers() & Qt.ShiftModifier else SCHRITT_MM
        richtung = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, 1), Qt.Key_Down: (0, -1)}
        if event.key() in richtung:
            dx, dy = richtung[event.key()]
            self.pfeil.emit(dx * schritt, dy * schritt)
            return
        super().keyPressEvent(event)


# Der Arbeitsbereich

class RasterDialog(QDialog):
    """Raster aus gleichen Formen (S26): Form, Maß, Spiel, Spalten × Reihen und Steg zwischen den Formen. Darunter
    stehen laufend das Maß mit Spiel, der Mittenabstand und die Ausdehnung des ganzen Rasters."""

    def __init__(self, eltern: QWidget | None, werte: dict) -> None:
        super().__init__(eltern)
        self.setWindowTitle(tx("einsatz.raster_dialog.raster_gleichen_formen"))
        raster = QGridLayout(self)
        raster.setHorizontalSpacing(12)
        raster.setVerticalSpacing(8)

        def zahlfeld(name, minimum, maximum, schritt, stellen=2, suffix=" mm") -> QDoubleSpinBox:
            feld = QDoubleSpinBox()
            feld.setAccessibleName(name)
            feld.setRange(minimum, maximum)
            feld.setDecimals(stellen)
            feld.setSingleStep(schritt)
            feld.setSuffix(suffix)
            return feld

        self.auswahl_art = QComboBox()
        self.auswahl_art.setAccessibleName(tx("einsatz.raster_dialog.form_rasters"))
        # im einfachen Modus nur Kreis und Rechteck, Vorgabe Rechteck (Block 144)
        arten = em.FORM_ARTEN if expertenmodus_aktiv() else (em.FORM_KREIS, em.FORM_RECHTECK)
        for art in arten:
            self.auswahl_art.addItem(em.form_namen()[art], art)
        self.feld_breite = zahlfeld(tx("einsatz.raster_dialog.mass_form"), em.FORM_MIN_MM, FORM_MAX_MM, 0.05)
        self.feld_laenge = zahlfeld(tx("einsatz.raster_dialog.laenge_form"), em.FORM_MIN_MM, FORM_MAX_MM, 0.05)
        self.feld_spiel = zahlfeld(tx("einsatz.raster_dialog.spiel"), 0.0, 5.0, 0.05)
        self.feld_spiel.setToolTip(tx("einsatz.raster_dialog.kommt_jedes_mass_dazu_tipp"))
        self.feld_spalten = QSpinBox()
        self.feld_spalten.setAccessibleName(tx("einsatz.raster_dialog.spalten"))
        self.feld_reihen = QSpinBox()
        self.feld_reihen.setAccessibleName(tx("einsatz.raster_dialog.reihen"))
        for feld in (self.feld_spalten, self.feld_reihen):
            feld.setRange(1, em.RASTER_MAX)
        self.feld_steg = zahlfeld(tx("einsatz.raster_dialog.steg_zwischen_formen"), 0.0, 50.0, 0.5)
        self.feld_steg.setToolTip(tx("einsatz.raster_dialog.material_zwischen_zwei_formen_tipp"))
        self.label_breite = QLabel("Ø")
        self.label_laenge = QLabel(tx("einsatz.raster_dialog.laenge"))
        zeilen = [(QLabel(tx("einsatz.raster_dialog.form")), self.auswahl_art), (self.label_breite, self.feld_breite),
                  (self.label_laenge, self.feld_laenge), (QLabel(tx("einsatz.raster_dialog.spiel")), self.feld_spiel)]
        for i, (titel, feld) in enumerate(zeilen):
            raster.addWidget(titel, i, 0)
            raster.addWidget(feld, i, 1)
        anzahl = QHBoxLayout()
        anzahl.addWidget(self.feld_spalten, 1)
        anzahl.addWidget(QLabel("×"))
        anzahl.addWidget(self.feld_reihen, 1)
        n = len(zeilen)
        raster.addWidget(QLabel(tx("einsatz.raster_dialog.spalten_x_reihen")), n, 0)
        raster.addLayout(anzahl, n, 1)
        raster.addWidget(QLabel(tx("einsatz.raster_dialog.steg")), n + 1, 0)
        raster.addWidget(self.feld_steg, n + 1, 1)
        # Farbiger Boden aller Formen (S27b, Block 129); gesperrt mit Grund wie das Kästchen der Form
        self.schalter_farbig = QCheckBox(tx("einsatz.formbereich.farbiger_boden"))
        self.schalter_farbig.setAccessibleName(tx("einsatz.formbereich.farbiger_boden"))
        sperre = werte.get("farbig_sperre")
        self.schalter_farbig.setChecked(bool(werte.get("farbiger_boden")) and not sperre)
        self.schalter_farbig.setEnabled(not sperre)
        self.schalter_farbig.setToolTip(sperre or tx("einsatz.raster_dialog.farbiger_boden_tipp"))
        # Farbiger Boden nur im Expertenmodus (Block 144); im einfachen Modus gilt er nicht
        self.zeile_farbig = huelle(self.schalter_farbig)
        raster.addWidget(self.zeile_farbig, n + 2, 1)
        nur_experte(self.zeile_farbig)
        experten_dialog(self)
        n += 1
        self.label_ergebnis = QLabel("")
        self.label_ergebnis.setWordWrap(True)
        self.label_ergebnis.setProperty("rolle", "hell")
        raster.addWidget(self.label_ergebnis, n + 2, 0, 1, 2)
        knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        knoepfe.button(QDialogButtonBox.Ok).setText(tx("einsatz.raster_dialog.raster_anlegen"))
        knoepfe.button(QDialogButtonBox.Cancel).setText(tx("einsatz.raster_dialog.abbrechen"))
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        raster.addWidget(knoepfe, n + 3, 0, 1, 2)

        index = self.auswahl_art.findData(werte.get("art"))
        if index < 0:
            index = max(self.auswahl_art.findData(em.FORM_RECHTECK), 0)
        self.auswahl_art.setCurrentIndex(index)
        breite = float(werte.get("breite_mm", em.FORM_SECHSKANT_MM))
        self.feld_breite.setValue(breite)
        self.feld_laenge.setValue(float(werte.get("laenge_mm") or breite))
        self.feld_spiel.setValue(float(werte.get("spiel_mm", em.RASTER_SPIEL_MM)))
        self.feld_spalten.setValue(int(werte.get("spalten", 10)))
        self.feld_reihen.setValue(int(werte.get("reihen", 1)))
        self.feld_steg.setValue(float(werte.get("steg_mm", em.STEG_STANDARD_MM)))
        self.auswahl_art.currentIndexChanged.connect(lambda _i: self._aktualisieren())
        for feld in (self.feld_breite, self.feld_laenge, self.feld_spiel, self.feld_steg, self.feld_spalten,
                     self.feld_reihen):
            feld.valueChanged.connect(lambda _v: self._aktualisieren())
        self._aktualisieren()

    def werte(self) -> dict:
        art = self.auswahl_art.currentData()
        return {"art": art, "breite_mm": round(self.feld_breite.value(), 4),
                "laenge_mm": None if em.form_einmassig(art) else round(self.feld_laenge.value(), 4),
                "spiel_mm": round(self.feld_spiel.value(), 4), "spalten": self.feld_spalten.value(),
                "reihen": self.feld_reihen.value(), "steg_mm": round(self.feld_steg.value(), 4),
                "farbiger_boden": (expertenmodus_aktiv() and self.schalter_farbig.isEnabled()
                                   and self.schalter_farbig.isChecked())}

    def _aktualisieren(self) -> None:
        w = self.werte()
        art = w["art"]
        self.label_breite.setText({em.FORM_KREIS: "Ø",
                                   em.FORM_SECHSKANT: tx("einsatz.raster_dialog.schluesselweite")}.get(art, tx("einsatz.raster_dialog.breite")))
        self.feld_laenge.setEnabled(not em.form_einmassig(art))
        self.label_laenge.setEnabled(not em.form_einmassig(art))
        self.label_ergebnis.setText(raster_text(w))


def raster_masse(werte: dict) -> tuple[float, float, float, float, float, float]:
    """Breite und Länge mit Spiel, Mittenabstand in x und y und Ausdehnung des ganzen Rasters aus den Werten des
    Dialogs."""
    art = werte["art"]
    breite = werte["breite_mm"] + werte["spiel_mm"]
    if em.form_einmassig(art) or werte.get("laenge_mm") is None:
        laenge = breite
    else:
        laenge = werte["laenge_mm"] + werte["spiel_mm"]
    dx, dy = em.form_ausdehnung(art, breite, laenge)
    ax, ay = dx + werte["steg_mm"], dy + werte["steg_mm"]
    return breite, laenge, ax, ay, (werte["spalten"] - 1) * ax + dx, (werte["reihen"] - 1) * ay + dy


def _kurz(wert: float) -> str:
    """Bis zu zwei Nachkommastellen, ohne Nullen am Ende: 6,55, 4,2, 10."""
    return sprache.zahl(round(float(wert), 2), 2, kuerzen=True)


def raster_text(werte: dict) -> str:
    """„10 × 1 Sechskant, Schlüsselweite 6,55 mm mit Spiel, Mittenabstand 8,55 mm, zusammen 83,5 × 7,6 mm“."""
    art = werte["art"]
    breite, laenge, ax, ay, gesamt_x, gesamt_y = raster_masse(werte)
    if art == em.FORM_KREIS:
        mass = tx("einsatz.raster_text.durchmesser", breite=_kurz(breite))
    elif art == em.FORM_SECHSKANT:
        mass = tx("einsatz.raster_text.schluesselweite", breite=_kurz(breite))
    else:
        mass = tx("einsatz.raster_text.breite_laenge", breite=_kurz(breite), laenge=_kurz(laenge))
    if werte["reihen"] == 1:
        abstand = tx("einsatz.raster_text.abstand_x", ax=_kurz(ax))
    elif werte["spalten"] == 1:
        abstand = tx("einsatz.raster_text.abstand_y", ay=_kurz(ay))
    else:
        abstand = tx("einsatz.raster_text.abstand_xy", ax=_kurz(ax), ay=_kurz(ay))
    return (tx("einsatz.raster_text.zusammenfassung", spalten=werte['spalten'], reihen=werte['reihen'],
               form=em.form_namen()[art], mass=mass, abstand=abstand, gesamt_x=zahl(gesamt_x), gesamt_y=zahl(gesamt_y)))


STANDARDBIN_FAECHER = "faecher"          # Art des Standard-Bins (Block 127): hohler Bin mit Fächern
STANDARDBIN_VOLL = "voll"                # massiver Einsatz zum Bestücken ohne Foto
STANDARDBIN_VORGABE = {"art": STANDARDBIN_FAECHER, "breite": 2, "tiefe": 1, "hoehe": gm.FAECHER_STANDARD_HOEHE,
                       "faecher_x": 2, "faecher_y": 1, "lippe": True, "magnete": False, "schrauben": False,
                       "muster": gm.Lochmuster.ALLE.value, "ueberstand": {s: 0.0 for s in gm.SEITEN},
                       "unterseite": {s: gm.FUSS for s in gm.SEITEN},
                       "trennwand_mm": gm.TRENNWAND_MM, "trennwand_radius_mm": 0.0}    # Block 140
STANDARDBIN_MAX_HOEHE = 30


def standardbin_name(werte: dict) -> str:
    """Name eines neuen Standard-Bins: „Bin 2×1×6 2×1“ (Breite × Tiefe × Höhe, Fächer), voll „Bin 2×1×6 voll“."""
    if werte.get("art") == STANDARDBIN_VOLL:
        return tx("einsatz.standardbin_name.bin_voll", breite=werte['breite'], tiefe=werte['tiefe'],
                  hoehe=werte['hoehe'])
    return (tx("einsatz.standardbin_name.bin_x_x_x", breite=werte['breite'], tiefe=werte['tiefe'], hoehe=werte['hoehe'],
               faecher_x=werte['faecher_x'], faecher_y=werte['faecher_y']))


def _standardbin_rahmen(werte: dict) -> tuple[float, float]:
    """Breite und Tiefe des Bins samt Überstand in mm (Werte des Dialogs)."""
    u = werte.get("ueberstand") or {}

    def seite(name: str) -> float:              # wie `ueberstand_setzen`: 0 bis UEBERSTAND_MAX_MM, None ist 0
        try:
            return min(max(float(u.get(name) or 0.0), 0.0), gm.UEBERSTAND_MAX_MM)
        except (TypeError, ValueError):
            return 0.0
    b = werte["breite"] * gm.RASTER_MM - gm.SPIEL_MM + seite("links") + seite("rechts")
    t = werte["tiefe"] * gm.RASTER_MM - gm.SPIEL_MM + seite("vorne") + seite("hinten")
    return b, t


def standardbin_text(werte: dict) -> tuple[str, bool]:
    """Lichtes Maß der Fächer für die Werte des Dialogs (samt Überstand, in den die Fächer wachsen) und ob sie
    passen; beim vollen Bin das Außenmaß."""
    aussen_b, aussen_t = _standardbin_rahmen(werte)
    if werte.get("art") == STANDARDBIN_VOLL:
        return tx("einsatz.standardbin_text.voll", b=zahl(aussen_b), t=zahl(aussen_t)), True
    b, t = aussen_b - 2 * gm.BIN_WAND_MM, aussen_t - 2 * gm.BIN_WAND_MM
    x, y = werte["faecher_x"], werte["faecher_y"]
    try:
        plan = fc.gleich_teilen(b, t, x, y, werte.get("trennwand_mm"), werte.get("trennwand_radius_mm"))
    except ValueError as fehler:
        return str(fehler), False
    fx, fy = fc.fach_masse(plan, plan.felder()[0].id)
    anzahl = tx("einsatz.anzahl.faecher", n=x * y)
    text = tx("einsatz.standardbin_text.innenraum_x_mm_etwa", b=zahl(b), t=zahl(t), anzahl=anzahl, fx=zahl(fx),
              fy=zahl(fy))
    hinweis = fc.wandradius_text(plan)       # Radius passt nicht in die Fächer (Block 140): begrenzt, kein Fehler
    return (text + "\n" + hinweis if hinweis else text), True


def wandfelder() -> tuple[QDoubleSpinBox, QDoubleSpinBox]:
    """Felder „Stärke“ und „Radius“ der Trennwände (Block 140) für den Dialog „Standard-Bin …“ und die Gruppe
    „Fächer“: 0,8 bis 3,0 mm in 0,1-mm-Schritten bzw. 0 bis 10 mm (0: ohne Rundung)."""
    staerke = QDoubleSpinBox()
    staerke.setAccessibleName(tx("einsatz.trennwand.staerke_name"))
    staerke.setRange(fc.TRENNWAND_MIN_MM, fc.TRENNWAND_MAX_MM)
    staerke.setDecimals(1)
    staerke.setSingleStep(0.1)
    staerke.setPrefix(tx("einsatz.trennwand.staerke_praefix"))
    staerke.setSuffix(" mm")
    staerke.setToolTip(tx("einsatz.trennwand.staerke_tipp"))
    radius = QDoubleSpinBox()
    radius.setAccessibleName(tx("einsatz.trennwand.radius_name"))
    radius.setRange(0.0, fc.WANDRADIUS_MAX_MM)
    radius.setDecimals(1)
    radius.setSingleStep(0.5)
    radius.setPrefix(tx("einsatz.trennwand.radius_praefix"))
    radius.setSuffix(" mm")
    radius.setToolTip(tx("einsatz.trennwand.radius_tipp"))
    return staerke, radius


class StandardBinDialog(QDialog):
    """Standard-Bin (S51, S52a, Block 89, Block 127): Art „Fächer“ (hohler Bin mit x × y gleichen Fächern) oder
    „voll“ (massiver Einsatz zum Bestücken ohne Foto), Größe in Einheiten, Höhe, Stapellippe, Löcher, Überstand je
    Seite mit Unterseite und „Farbiger Boden“. Die Fächerfelder gelten nur für „Fächer“.

    „Farbiger Boden“ ist die globale Einstellung (S27b, Block 93, seit Block 131 dreistufig): Der Dialog zeigt die
    Stufe der Seitenleiste (`bodenart`), `werte()` liefert sie unter "bodenart", und `standardbin_neu` setzt sie über
    die Seitenleiste (dasselbe Signal wie dort). Bei einfarbigem Standarddrucker (`drucker`) ist „mitgedruckt“
    gesperrt, mit Grund am Eintrag; „als Einlage“ geht immer.

    `nur_faecher`: nur die Fächer, für „Fächer gleich teilen …“ an einem vorhandenen Bin. Darunter steht laufend das
    lichte Maß der Fächer; passen sie nicht, ist OK gesperrt."""

    def __init__(self, eltern: QWidget | None, werte: dict, nur_faecher: bool = False,
                 drucker: dr.Drucker | None = None, bodenart: str | bool = em.BODEN_AUS) -> None:
        super().__init__(eltern)
        self.nur_faecher = nur_faecher
        self.drucker = drucker if drucker is not None else dr.H2D_EIN
        self._werte = {**STANDARDBIN_VORGABE, **werte}
        self.setWindowTitle(tx("einsatz.standardbin_dialog.faecher_gleich_teilen") if nur_faecher else tx("einsatz.standardbin_dialog.standard_bin"))
        raster = QGridLayout(self)
        raster.setHorizontalSpacing(12)
        raster.setVerticalSpacing(8)

        def ganzfeld(name: str, maximum: int, wert: int, suffix: str = "") -> QSpinBox:
            feld = QSpinBox()
            feld.setAccessibleName(name)
            feld.setRange(1, maximum)
            feld.setValue(int(wert))
            feld.setSuffix(suffix)
            feld.valueChanged.connect(lambda _v: self._aktualisieren())
            return feld

        def paar(a: QWidget, b: QWidget) -> QHBoxLayout:
            box = QHBoxLayout()
            box.addWidget(a, 1)
            box.addWidget(QLabel("×"))
            box.addWidget(b, 1)
            return box

        w = self._werte
        self.auswahl_art = Segmente([tx("einsatz.standardbin_dialog.art_faecher"),
                                     tx("einsatz.standardbin_dialog.art_voll")])
        self.auswahl_art.setAccessibleName(tx("einsatz.standardbin_dialog.art"))
        self.auswahl_art.knoepfe[0].setToolTip(tx("einsatz.standardbin_dialog.art_faecher_tipp"))
        self.auswahl_art.knoepfe[1].setToolTip(tx("einsatz.standardbin_dialog.art_voll_tipp"))
        self.auswahl_art.waehlen(1 if w.get("art") == STANDARDBIN_VOLL else 0)
        self.auswahl_art.gewaehlt.connect(lambda _i: self._aktualisieren())
        self.feld_breite = ganzfeld(tx("einsatz.standardbin_dialog.breite_einheiten"), 20, w["breite"])
        self.feld_tiefe = ganzfeld(tx("einsatz.standardbin_dialog.tiefe_einheiten"), 20, w["tiefe"])
        self.feld_hoehe = ganzfeld(tx("einsatz.standardbin_dialog.hoehe_einheiten"), STANDARDBIN_MAX_HOEHE, w["hoehe"],
                                   tx("einsatz.standardbin_dialog.x_7_mm"))
        self.feld_faecher_x = ganzfeld(tx("einsatz.standardbin_dialog.faecher_nebeneinander"), fc.MAX_FAECHER,
                                       w["faecher_x"])
        self.feld_faecher_x.setToolTip(tx("einsatz.standardbin_dialog.faecher_nebeneinander_links_rechts_tipp"))
        self.feld_faecher_y = ganzfeld(tx("einsatz.standardbin_dialog.faecher_hintereinander"), fc.MAX_FAECHER,
                                       w["faecher_y"])
        self.feld_faecher_y.setToolTip(tx("einsatz.standardbin_dialog.faecher_hintereinander_vorne_hinten_tipp"))
        # Stärke und Radius der Trennwände (Block 140), für alle Wände des Bins
        self.feld_wandstaerke, self.feld_wandradius = wandfelder()
        self.feld_wandstaerke.setValue(float(w.get("trennwand_mm", gm.TRENNWAND_MM)))
        self.feld_wandradius.setValue(float(w.get("trennwand_radius_mm", 0.0)))
        for feld in (self.feld_wandstaerke, self.feld_wandradius):
            feld.valueChanged.connect(lambda _v: self._aktualisieren())
        self.schalter_lippe = QCheckBox(tx("einsatz.standardbin_dialog.stapellippe"))
        self.schalter_lippe.setChecked(bool(w["lippe"]))
        self.schalter_magnete = QCheckBox(tx("einsatz.standardbin_dialog.magnetloecher"))
        self.schalter_magnete.setChecked(bool(w["magnete"]))
        self.schalter_schrauben = QCheckBox(tx("einsatz.standardbin_dialog.schraubloecher"))
        self.schalter_schrauben.setChecked(bool(w["schrauben"]))
        self.auswahl_muster = QComboBox()
        self.auswahl_muster.setAccessibleName(tx("einsatz.standardbin_dialog.lochmuster"))
        self.auswahl_muster.addItem(tx("einsatz.standardbin_dialog.vier_je_einheit"), gm.Lochmuster.ALLE.value)
        self.auswahl_muster.addItem(tx("einsatz.standardbin_dialog.ecken_bins"), gm.Lochmuster.ECKEN.value)
        self.auswahl_muster.setCurrentIndex(max(0, self.auswahl_muster.findData(w["muster"])))
        for schalter in (self.schalter_magnete, self.schalter_schrauben):
            schalter.toggled.connect(lambda _an: self._aktualisieren())
        # Überstand je Seite und Unterseite (S28a) wie in der Seitenleiste, mit denselben Texten
        ueberstand = w.get("ueberstand") or {}
        unterseite = w.get("unterseite") or {}
        self.felder_ueberstand: dict[str, QDoubleSpinBox] = {}
        self.auswahl_unterseite: dict[str, QComboBox] = {}
        for seite in gm.SEITEN:
            name = em.seite_name(seite)
            feld = QDoubleSpinBox()
            feld.setAccessibleName(tx("einsatz.eigenschaften.ueberstand", seite=name))
            feld.setRange(0.0, gm.UEBERSTAND_MAX_MM)
            feld.setDecimals(1)
            feld.setSingleStep(0.5)
            feld.setSuffix(" mm")
            feld.setPrefix(tx("einsatz.eigenschaften.ueberstand_praefix", seite=name))
            feld.setToolTip(tx("einsatz.eigenschaften.ueberstand_mm_ragt_bin_tipp", seite=name))
            feld.setValue(float(ueberstand.get(seite, 0.0) or 0.0))
            feld.valueChanged.connect(lambda _v: self._aktualisieren())
            self.felder_ueberstand[seite] = feld
            auswahl = QComboBox()
            auswahl.setAccessibleName(tx("einsatz.eigenschaften.unterseite_seite", seite=name))
            auswahl.addItem(tx("einsatz.eigenschaften.unterseite_fuss", seite=name), gm.FUSS)
            auswahl.addItem(tx("einsatz.eigenschaften.unterseite_flach", seite=name), gm.FLACH)
            auswahl.setToolTip(tx("einsatz.eigenschaften.unterseite_ueberstands_fuss_fussmuster_tipp", seite=name))
            auswahl.setCurrentIndex(max(0, auswahl.findData(unterseite.get(seite, gm.FUSS))))
            self.auswahl_unterseite[seite] = auswahl
        art = em.bodenart_aus(bodenart)           # „mitgedruckt“ auf einfarbigem Drucker: steht da, Warnung darunter
        self.auswahl_farbboden = FarbbodenAuswahl()
        self.auswahl_farbboden.setToolTip(tx("einsatz.standardbin_dialog.boden_farbig_tipp"))
        self.auswahl_farbboden.art_setzen(art)
        self.auswahl_farbboden.drucker_setzen(self.drucker.zweifarbig, tx("einsatz.farbboden_sperren.druckt_einfarbig_kurz",
                                                                          name=self.drucker.anzeige))
        self.label_farbboden = QLabel(tx("einsatz.farbboden.titel"))

        zeile = 0
        if not nur_faecher:
            raster.addWidget(QLabel(tx("einsatz.standardbin_dialog.art")), zeile, 0)
            raster.addWidget(self.auswahl_art, zeile, 1)
            raster.addWidget(QLabel(tx("einsatz.standardbin_dialog.groesse")), zeile + 1, 0)
            raster.addLayout(paar(self.feld_breite, self.feld_tiefe), zeile + 1, 1)
            raster.addWidget(QLabel(tx("einsatz.standardbin_dialog.hoehe")), zeile + 2, 0)
            raster.addWidget(self.feld_hoehe, zeile + 2, 1)
            zeile += 3
        self.label_faecher = QLabel(tx("einsatz.standardbin_dialog.faecher"))
        raster.addWidget(self.label_faecher, zeile, 0)
        raster.addLayout(paar(self.feld_faecher_x, self.feld_faecher_y), zeile, 1)
        self.label_waende = QLabel(tx("einsatz.trennwand.waende"))
        waende = QHBoxLayout()
        waende.addWidget(self.feld_wandstaerke, 1)
        waende.addWidget(self.feld_wandradius, 1)
        raster.addWidget(self.label_waende, zeile + 1, 0)
        raster.addLayout(waende, zeile + 1, 1)
        zeile += 2
        if not nur_faecher:
            raster.addWidget(self.schalter_lippe, zeile, 1)
            loecher = QHBoxLayout()
            loecher.addWidget(self.schalter_magnete)
            loecher.addWidget(self.schalter_schrauben)
            loecher.addStretch(1)
            self.label_loecher = QLabel(tx("einsatz.standardbin_dialog.loecher"))
            raster.addWidget(self.label_loecher, zeile + 1, 0)
            raster.addLayout(loecher, zeile + 1, 1)
            raster.addWidget(self.auswahl_muster, zeile + 2, 1)
            felder = QGridLayout()
            felder.setHorizontalSpacing(8)
            felder.setVerticalSpacing(6)
            for i, seite in enumerate(("vorne", "hinten", "links", "rechts")):
                felder.addWidget(self.felder_ueberstand[seite], i // 2, i % 2)
                felder.addWidget(self.auswahl_unterseite[seite], 2 + i // 2, i % 2)
            felder.setColumnStretch(0, 1)
            felder.setColumnStretch(1, 1)
            self.label_ueberstand = QLabel(tx("einsatz.eigenschaften.ueberstand_kopf"))
            raster.addWidget(self.label_ueberstand, zeile + 3, 0, Qt.AlignTop)
            raster.addLayout(felder, zeile + 3, 1)
            raster.addWidget(self.label_farbboden, zeile + 4, 0)
            raster.addWidget(self.auswahl_farbboden, zeile + 4, 1)
            raster.addWidget(self.auswahl_farbboden.warnung, zeile + 5, 1)
            zeile += 6
        else:                              # nur die Fächer: die übrigen Felder gehören zum Dialog, bleiben aber unsichtbar
            for feld in (self.auswahl_art, self.feld_breite, self.feld_tiefe, self.feld_hoehe, self.schalter_lippe,
                         self.schalter_magnete, self.schalter_schrauben, self.auswahl_muster,
                         self.auswahl_farbboden, self.label_farbboden, *self.felder_ueberstand.values(),
                         *self.auswahl_unterseite.values()):
                feld.setParent(self)
                feld.hide()
        self.label_ergebnis = QLabel("")
        self.label_ergebnis.setWordWrap(True)
        self.label_ergebnis.setProperty("rolle", "hell")
        raster.addWidget(self.label_ergebnis, zeile, 0, 1, 2)
        self.knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.knoepfe.button(QDialogButtonBox.Ok).setText(tx("einsatz.standardbin_dialog.faecher_teilen") if nur_faecher else tx("einsatz.standardbin_dialog.bin_anlegen"))
        self.knoepfe.button(QDialogButtonBox.Cancel).setText(tx("einsatz.standardbin_dialog.abbrechen"))
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        raster.addWidget(self.knoepfe, zeile + 1, 0, 1, 2)
        raster.setColumnStretch(1, 1)
        self._hilfekarten_anmelden()
        self._aktualisieren()

    def showEvent(self, ereignis) -> None:  # noqa: N802
        super().showEvent(ereignis)
        self._hoehe_anpassen()

    def _hoehe_anpassen(self) -> None:
        """Mit Stylesheet rechnet Qt die Höhe über das umbrechende Ergebnis zu knapp (Block 140, eine Zeile mehr, dazu
        der Hinweis zum Radius): nie niedriger als die gewünschte Höhe zeigen. Hat der Dialog selbst vergrößert und
        verschwindet der Hinweis wieder, schrumpft er zurück; von Hand vergrößert bleibt er."""
        if not self.isVisible():
            return
        self.layout().activate()
        hoehe = self.sizeHint().height()
        selbst = getattr(self, "_hoehe_selbst", None)
        if self.height() < hoehe or (selbst is not None and self.height() == selbst and self.height() > hoehe):
            self.resize(self.width(), hoehe)
            self._hoehe_selbst = self.height()

    def _hilfekarten_anmelden(self) -> None:
        """Dieselben Hilfe-Karten wie in der Seitenleiste (Block 117, 127), Karte links vom Dialog. Die Auswahl der
        Unterseite gehört wie dort nicht zur Zeile Überstand, über ihr bleibt der Tooltip."""
        h = self.hilfekarte = HilfeKarte(self)
        h.anmelden("faecher", self.label_faecher, self.feld_faecher_x, self.feld_faecher_y)
        h.anmelden("trennwand", self.label_waende, self.feld_wandstaerke)
        h.anmelden("wandradius", self.feld_wandradius)
        if self.nur_faecher:
            return
        h.anmelden("lippe", self.schalter_lippe)
        h.anmelden("magnete", self.label_loecher, self.schalter_magnete)
        h.anmelden("schrauben", self.schalter_schrauben)
        h.anmelden("lochmuster", self.auswahl_muster)
        h.anmelden("ueberstand", self.label_ueberstand, *self.felder_ueberstand.values())
        h.anmelden("zweifarbig", self.label_farbboden, self.auswahl_farbboden)

    @property
    def art(self) -> str:
        if self.nur_faecher:
            return STANDARDBIN_FAECHER
        return STANDARDBIN_VOLL if self.auswahl_art.index() == 1 else STANDARDBIN_FAECHER

    def art_setzen(self, art: str) -> None:
        """Art wählen wie per Klick."""
        self.auswahl_art.waehlen(1 if art == STANDARDBIN_VOLL else 0)
        self._aktualisieren()

    def werte(self) -> dict:
        w = {k: v for k, v in self._werte.items() if k not in ("boden_farbig", "bodenart")}
        w.update(faecher_x=self.feld_faecher_x.value(), faecher_y=self.feld_faecher_y.value(),
                 trennwand_mm=round(float(self.feld_wandstaerke.value()), 1),
                 trennwand_radius_mm=round(float(self.feld_wandradius.value()), 1))
        if self.nur_faecher:
            w["art"] = STANDARDBIN_FAECHER
        else:
            w.update(art=self.art, breite=self.feld_breite.value(), tiefe=self.feld_tiefe.value(),
                     hoehe=self.feld_hoehe.value(), lippe=self.schalter_lippe.isChecked(),
                     magnete=self.schalter_magnete.isChecked(), schrauben=self.schalter_schrauben.isChecked(),
                     muster=self.auswahl_muster.currentData(),
                     ueberstand={s: float(f.value()) for s, f in self.felder_ueberstand.items()},
                     unterseite={s: str(a.currentData()) for s, a in self.auswahl_unterseite.items()})
            w["bodenart"] = self.auswahl_farbboden.art()
        return w

    def _aktualisieren(self) -> None:
        text, ok = standardbin_text(self.werte())
        self.label_ergebnis.setText(text)
        self._hoehe_anpassen()
        self.knoepfe.button(QDialogButtonBox.Ok).setEnabled(ok)
        self.auswahl_muster.setEnabled(self.schalter_magnete.isChecked() or self.schalter_schrauben.isChecked())
        faecher = self.art == STANDARDBIN_FAECHER
        for feld in (self.label_faecher, self.feld_faecher_x, self.feld_faecher_y, self.label_waende,
                     self.feld_wandstaerke, self.feld_wandradius):
            feld.setEnabled(faecher)
        for seite, feld in self.felder_ueberstand.items():
            self.auswahl_unterseite[seite].setEnabled(feld.value() > 0)


class EinsatzAnsicht(QWidget):
    """Arbeitsbereich Einsatz. Das Hauptfenster lädt die Bibliothek beim Umschalten über `laden(ordner)`."""

    verlauf_geaendert = Signal()
    meldung = Signal(str)
    gespeichert = Signal(str)               # Pfad der JSON, nach jedem Speichern (Reiter Einsätze lädt neu)
    slicer_oeffnen_geaendert = Signal(bool)  # Option „Danach im Slicer öffnen“ im Export-Dialog (S79), in den Optionen
    # Farbiger Boden (Block 93a, seit Block 131 dreistufig): Stufe, Dicke und Spiel, globale Einstellung
    farbboden_geaendert = Signal(str, float, float)
    rastung_geaendert = Signal(object)      # Leiste „Raster und Ausrichten“ (S96): rastung.Einstellungen je Rechner
    vorschau_3d_geaendert = Signal(bool)     # Schalter „3D-Vorschau“ in der Aktionsleiste (Block 130), je Rechner
    vorgaben_gesetzt = Signal(object)       # „Als Standard setzen“ (S93): gewählte Felder, das Hauptfenster speichert
    optionen_gewuenscht = Signal(str)       # Bereich der Optionen öffnen, etwa "drucker" (Gruppe „Farben“, Block 140)
    leiste_geaendert = Signal(str)          # Umschalter „Werkzeuge | Einsätze“ geklickt (Block 146), je Rechner

    def __init__(self, ablage: ab.Ablage | None = None, dienst: BibliothekDienst | None = None) -> None:
        super().__init__()
        self.ablage = ablage                # Hauptordner und seine Unterordner (S66)
        # gemeinsame Bibliothek (S76); ohne Hauptfenster eine eigene
        self.dienst = dienst if dienst is not None else BibliothekDienst(ablage)
        self.dienst.geaendert.connect(self._bib_geaendert)
        self._eigen = 0                     # > 0 während eigener Änderungen an der Bibliothek
        self.ladefehler: list[str] = []
        self.einsatz = em.einsatz_neu()     # mit den Vorgaben (S93)
        self.pfad: Path | None = None
        self._gespeichert = self.einsatz.nach_json()
        self.druckbett = H2D_EINE_DUESE     # aus den Optionen (S35), setzt das Hauptfenster
        self.drucker = dr.H2D_EIN           # Standarddrucker aus den Optionen (S73, S80), setzt das Hauptfenster
        self.mindestmodul_mm = em.MINDESTMODUL_MM   # Data-Matrix-Code, aus den Optionen (S27e, S73)
        self.einsatz_hinweise: list[str] = []   # vom Einlesen des Ordners Einsätze (S67)
        self.verlauf = Verlauf()            # Rückgängig und Wiederholen (S61)
        self.gewaehlt: str | None = None    # id der gewählten Platzierung
        self.mulde_gewaehlt: str | None = None   # id der gewählten Griffmulde; schließt `gewaehlt` aus
        self.form_gewaehlt: str | None = None    # id der gewählten Form; schließt beide anderen aus
        self.linie_gewaehlt: str | None = None   # id der gewählten Schnittlinie; schließt alle anderen aus
        self.zone_gewaehlt: str | None = None    # id der gewählten Zone; schließt alle anderen aus
        self.text_gewaehlt: str | None = None    # id des gewählten Texts; schließt alle anderen aus
        # gewählter Zapfen (Block 131): Index in `einsatz.zapfen`; schließt alle anderen aus
        self.zapfen_gewaehlt: int | None = None
        self.zapfen_items: dict[int, ZapfenItem] = {}
        # Gruppe, in die man per Doppelklick gegangen ist (Block 141 Spur B): ihre Mitglieder gelten einzeln
        self._gruppe_betreten: str | None = None
        # Fächer (Block 89): angeklickte Wand (mit `wand_einzeln` nur dieses Stück, sonst samt fluchtenden Stücken)
        # oder gewähltes Fach; schließen alle anderen aus
        self.wand_gewaehlt: str | None = None
        self.wand_einzeln = False
        self.fach_gewaehlt: str | None = None
        self._menue_maus: QPointF | None = None  # Klickstelle des offenen Rechtsklickmenüs
        self._tooltips: dict[int, str] = {}     # Tooltips der Elemente, die ein Bin mit Fächern sperrt
        self.texte_liste: list[em.BeschriftungImBin] = []
        self.text_items: dict[str, TextItem] = {}
        self.taschen_liste: list[Tasche] = []
        self.mulden_liste: list[em.Mulde] = []
        self.formen_liste: list[em.FormImBin] = []
        self.zonen_liste: list[em.ZoneImBin] = []
        self.linien_gueltig: dict[str, bool] = {}   # je Schnittlinie
        self.befunde: list[em.Befund] = []
        self.oeffnungen_liste: list[em.Oeffnung] = []   # Öffnungen der Oberkante mit ihrer Fase (S24)
        self.oeffnung_ids: set[str] = set()     # Elemente der gewählten Öffnungen; schließt die anderen Auswahlen aus
        self.oeffnung_items: list[QGraphicsPathItem] = []
        self.items: dict[str, TaschenItem] = {}
        self.mulden_items: dict[str, MuldeItem] = {}
        self.form_items: dict[str, FormItem] = {}
        self.linien_items: dict[str, LinieItem] = {}
        self.zonen_items: dict[str, ZoneItem] = {}
        self.letzte_meldung = ""
        self._modus_text_steht = False             # steht gerade der Text des Zeichenwerkzeugs in der Statuszeile?
        self.bilder_an = True               # Bild-Überlagerung (S39a), Ansicht, kein Schritt
        self.deckkraft = DECKKRAFT_STANDARD
        self._bilder: dict[str, tuple[tuple, tuple[QPixmap, Bildlage] | None, str]] = {}
        self._sperre = False
        self._schrittfehler: str | None = None
        self._groesse_angezeigt: tuple | None = None
        self.ueberstand_item: QGraphicsPathItem | None = None     # Schraffur des Überstands in der Draufsicht
        # Live-Prüfung beim Ziehen und Drehen, gedrosselt
        self._live_auftrag: tuple | None = None
        self._live_zuletzt = 0.0
        self._live_text = ""
        self._live_uhr = QTimer(self)
        self._live_uhr.setSingleShot(True)
        self._live_uhr.timeout.connect(self._live_pruefen)
        # Exaktes Modell für STEP im Hintergrund (Block 84)
        self.brep = bdienst.BrepDienst()
        self.brep.fertig.append(self._brep_fertig)
        self._brep_uhr = QTimer(self)
        self._brep_uhr.setSingleShot(True)
        self._brep_uhr.timeout.connect(self._brep_anstossen)
        self._brep_abholen_uhr = QTimer(self)
        self._brep_abholen_uhr.setInterval(BREP_ABHOLEN_MS)
        self._brep_abholen_uhr.timeout.connect(self._brep_abholen)
        self.label_hinweis = QLabel("")             # rechts in der Statuszeile (setzt das Hauptfenster ein)
        self.label_hinweis.setObjectName("brep_hinweis")
        self.label_hinweis.setProperty("rolle", "warnung")
        self.label_hinweis.setVisible(False)
        # Dialoge, für Tests ersetzbar
        self.step_warten: Callable[[str], bdienst.Ergebnis | None] = self._step_warten_dialog
        self.einlagen_step_warten = self._einlagen_step_dialog       # STEP der Einlagen (Block 131), Tests ersetzen
        self.hoehe_abfrage: Callable[[Eintrag], float | None] = self._hoehe_dialog
        self.rueckfrage: Callable[[str, str], bool] = self._rueckfrage_dialog
        self.schliessen_frage: Callable[[str, str], str] = self._schliessen_dialog   # speichern/verwerfen/abbrechen
        # Bibliothek geändert (Block 109): (Name des Einsatzes, Abweichungen) -> zu übernehmende Kennungen
        self.stand_frage: Callable[[str, list], list[str]] = lambda name, liste: stand_dialog(self, name, liste)
        # abgelehnte Übernahmen dieser Sitzung: (Einsatz, Werkzeug) -> Schlüssel der Bibliothek beim Ablehnen; erst
        # ein neuer Stand der Bibliothek fragt wieder
        self._stand_abgelehnt: dict[tuple[str, str], str | None] = {}
        self.fehler_hinweis: Callable[[str, str], None] = self._fehler_dialog
        self.speicher_probleme: list[str] = []      # was beim letzten Speichern neben der JSON fehlte (Block 102b)
        # Rechtsklickmenü (S88): Texte -> gewählter Text oder None; None zeigt das echte Menü, Tests ersetzen es
        self.menue_abfrage: Callable[[list[str]], str | None] | None = None
        # Rückgängig und Wiederholen des Hauptfensters für das Menü der leeren Fläche; setzt das Hauptfenster
        self.verlauf_aktionen: list[QAction] = []
        # Export-Dialog (Block 116): Häkchen „danach im Slicer öffnen“ aus den Optionen (setzt das Hauptfenster),
        # gemerkte Wahl unter EXPORT_MERKER in diesem dict (das Hauptfenster gibt seine Einstellungen `extra`)
        self.slicer_oeffnen = True
        self.export_merker: dict | None = None
        self.druck_dienst = None            # „Drucken …“ (S79), setzt das Hauptfenster (`gui_drucken.DruckDienst`)
        self.name_abfrage: Callable[[str], str | None] = self._name_dialog
        self.import_abfrage: Callable[[Path], Path | None] = self._import_dialog
        self.oeffnen_abfrage: Callable[[Path], Path | None] = self._oeffnen_dialog
        self.raster_abfrage: Callable[[dict], dict | None] = self._raster_dialog
        # Standard-Bin (Block 89): Werte, nur Fächer -> Werte oder None; Lage der Wand: Titel, Text, Wert, von, bis
        self.standardbin_abfrage: Callable[[dict, bool], dict | None] = self._standardbin_dialog
        # „Als Standard setzen“ (Block 129): Einsatz -> gewählte Felder oder None (abgebrochen)
        self.vorgaben_abfrage: Callable[[Einsatz], tuple[str, ...] | None] = lambda e: vorgaben_dialog(self, e)
        self.wand_lage_abfrage: Callable[[str, str, float, float, float], float | None] = self._wand_lage_dialog
        # Radius des Scoops (Block 136): wie die Lage der Wand
        self.scoop_radius_abfrage: Callable[[str, str, float, float, float], float | None] = self._wand_lage_dialog
        self._standardbin_vorgabe: dict = dict(STANDARDBIN_VORGABE)
        self._standardbin_gewaehlt = False      # im Dialog dieser Sitzung schon etwas gewählt (sonst S93-Vorgaben)
        self._raster_vorgabe: dict = {"art": em.FORM_SECHSKANT, "breite_mm": em.FORM_SECHSKANT_MM,
                                      "spiel_mm": em.RASTER_SPIEL_MM, "spalten": 10, "reihen": 1}

        self._hilfe_labels: dict[str, QWidget] = {}   # Beschriftungen der Zeilen mit Hilfe-Karte (Block 117)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        spalte.addWidget(self._leiste())
        unten = QHBoxLayout()
        unten.setContentsMargins(0, 0, 0, 0)
        unten.setSpacing(0)
        unten.addWidget(self._vorrat())
        unten.addWidget(self._flaeche(), 1)
        unten.addWidget(self._eigenschaften())
        spalte.addLayout(unten, 1)
        self._aktionen()
        self._experte_einrichten()
        self._anzeigen()
        self._hilfe_anmelden()

    # Aufbau

    def _experte_einrichten(self) -> None:
        """Expertenmodus (Block 144): Langloch, Sechskant, Schnitt und Code anlegen (Knöpfe und Kürzel), Untermenü
        Scoop und „Kopie exportieren …“ nur im Expertenmodus. Vorhandene Elemente bleiben wählbar, verschiebbar und
        löschbar, ihre Seite im Reiter „Auswahl“ erscheint wie sonst."""
        self.experte_einschalten: Callable[[], None] = self._experte_einschalten_ohne_fenster
        for element in (self.knoepfe_form[em.FORM_LANGLOCH], self.knoepfe_form[em.FORM_SECHSKANT], self.knopf_linie,
                        self._trenner_schnitt, self.knopf_code, self.aktion_langloch, self.aktion_sechskant,
                        self.aktion_linie, self.aktion_code, self.menue_scoop, self.menue_form_scoop,
                        self.aktion_kopie, self.aktion_mulde_tiefe, self.aktion_als_standard):
            nur_experte(element)
        # je Auswahlseite eine Zeile „● angepasst – im Expertenmodus bearbeiten“, solange der gewählte Gegenstand
        # einen ausgeblendeten eigenen Wert hat (nur im einfachen Modus, `_experten_hinweis`)
        self.experten_links: dict[str, ExpertenLink] = {}
        for art in ("werkzeug", "mulde", "form", "oeffnung"):
            link = ExpertenLink(tx("einsatz.experte.element"), tx("einsatz.experte.element_tipp"))
            link.setObjectName(f"expertenlink_{art}")
            self.auswahl_seiten[art].layout().addWidget(link)
            link.setVisible(False)
            self.experten_links[art] = link
        experten_melder().umgeschaltet.connect(self._experte_umgeschaltet)

    @staticmethod
    def _experte_einschalten_ohne_fenster() -> None:
        from .bausteine import expertenmodus_anwenden
        expertenmodus_anwenden(True)

    def _experte_umgeschaltet(self, an: bool) -> None:
        """Nach dem Wechsel des Modus: im einfachen Modus laufende Werkzeuge beenden, die es dort nicht gibt, und eine
        gewählte Öffnung abwählen; dann Hinweise und Seiten nachziehen."""
        if not shiboken6.isValid(self):
            return
        v = self.draufsicht
        if not an:
            if v.form_modus in (em.FORM_LANGLOCH, em.FORM_SECHSKANT):
                v.form_modus_setzen(None)
            if v.linien_modus:
                v.linien_modus_setzen(False)
            if v.text_modus and v.text_art == em.BESCHRIFTUNG_CODE:
                v.text_modus_setzen(False)
            if self.oeffnung_ids:
                self.oeffnung_waehlen(None)
        self.zeichenleiste.anordnen()
        self._experten_hinweis()

    # Eigene Werte je Element, die nur im Expertenmodus einstellbar sind (Block 144)

    @staticmethod
    def _abw_tasche(p: Platzierung | None, linie: bool = True) -> bool:
        """„Tasche dieses Werkzeugs“: eigene Tiefe, eigener Offset oder eigene Werkzeuglinie (Block 144; zählt nur,
        wenn `linie`, also bei mitgedrucktem Farbboden)."""
        return p is not None and (p.tiefe_mm is not None or p.offset_mm is not None
                                  or (linie and p.linie_ueberschrieben))

    def _platzierung_gewaehlt(self) -> Platzierung | None:
        e = getattr(self, "einsatz", None)
        if e is None or not self.gewaehlt:
            return None
        return next((p_ for p_ in e.werkzeuge if p_.id == self.gewaehlt), None)

    @staticmethod
    def _abw_mulde(m) -> bool:
        """Griffmulde: eigene Tiefe oder Rundung abweichend."""
        if m is None:
            return False
        g = m.griffmulde
        return g.tiefe_mm is not None or abs(g.rundung_mm - em.MULDE_RUNDUNG_MM) > 1e-6

    @staticmethod
    def _abw_form(f) -> bool:
        """Form: Ecken (Rechteck), Seiten gleich, Höhe relativ (erhöhend oder andere Stufe als beim Anlegen; im Fach
        nur erhöhend, dort hängt die Vorgabe vom Bin ab) oder Farbiger Boden."""
        if f is None:
            return False
        g = f.form
        if (g.art == em.FORM_RECHTECK and g.eckenradius_mm > 1e-6) or g.seiten_gleich or g.farbiger_boden:
            return True
        if g.erhoehend:
            return True
        if f.im_fach:
            return False
        stufe = em.FORM_TIEFE_FREI_MM if f.frei else em.FORM_STUFE_MM
        return abs(g.tiefe_mm - stufe) > 1e-6

    def _experten_hinweis(self) -> None:
        """„● angepasst“ in den Köpfen, die Zeile „Expertenwerte aktiv: …“ mit allen Gruppen des Reiters, in denen
        ein ausgeblendeter Wert vom Standard abweicht (auch ganz ausgeblendete wie Fuß und Überstand), und den Arten
        von Elementen mit eigenen Werten; dazu die Zeile „● angepasst“ auf der Auswahlseite."""
        experten_hinweise_aktualisieren()
        einfach = not expertenmodus_aktiv()
        namen = []
        e = self.einsatz
        if einfach:
            namen = [g.title() for g in self.gruppen.values() if experten_abweichend(g)]
            for art, abweichend in (
                    ("werkzeugtaschen", any(self._abw_tasche(p_, e.boden_farbig) for p_ in e.werkzeuge)),
                    ("oeffnungen", any(o.eigen for o in getattr(self, "oeffnungen_liste", []))),
                    ("griffmulden", any(self._abw_mulde(m) for m in getattr(self, "mulden_liste", []))),
                    ("formen", any(self._abw_form(f) for f in getattr(self, "formen_liste", [])))):
                if abweichend:
                    namen.append(tx(f"einsatz.experte.{art}"))
        links = getattr(self, "experten_links", None)
        if links:
            p_ = next((p_ for p_ in e.werkzeuge if p_.id == self.gewaehlt), None) if self.gewaehlt else None
            m = next((m for m in self.mulden_liste if m.id == self.mulde_gewaehlt), None)
            f = next((f for f in self.formen_liste if f.id == self.form_gewaehlt), None)
            links["werkzeug"].setVisible(einfach and self._abw_tasche(p_, e.boden_farbig))
            links["mulde"].setVisible(einfach and self._abw_mulde(m))
            links["form"].setVisible(einfach and self._abw_form(f))
            links["oeffnung"].setVisible(einfach and any(o.eigen for o in self.oeffnungen_gewaehlt))
        if namen:
            text = tx("einsatz.experte.hinweis", gruppen=", ".join(namen))
            self.label_expertenwerte.setText(f'<a href="experte" style="color: {stil.css("link")};">'
                                             f'{html.escape(text)}</a>')
        self.zeile_expertenwerte.setVisible(bool(namen))

    def _hilfe_anmelden(self) -> None:
        """Hilfe-Karten (Block 117, UI9): Zeilen im Inspektor (Karte links davon) und Knöpfe der Zeichenleiste (Karte
        rechts davon). Die Texte stehen in `gui_hilfekarte.KARTEN`. Über angemeldeten, freigegebenen Widgets kommt kein
        Tooltip (Block 126)."""
        h = self.hilfekarte = HilfeKarte(self)
        l_ = self._hilfe_labels
        h.anmelden("magnete", self.schalter_magnete, self.feld_magnet_d, self.feld_magnet_t)
        h.anmelden("querschnitt", self.vorschau.knopf_querschnitt)              # Block 146
        h.anmelden("schrauben", self.schalter_schrauben, self.feld_schraube_d, self.feld_schraube_t)
        h.anmelden("lochmuster", l_["lochmuster"], self.auswahl_muster)
        h.anmelden("magnete_eingedrueckt", self.label_einbau, self.auswahl_einbau, self.label_boden_magnet,
                   self.feld_boden_magnet)                     # Block 146
        # die Auswahl der Unterseite (eigene Zeilen darunter) gehört nicht zur Zeile: Über ihr bleibt der Tooltip
        # (Fuß oder flach mit Stützen), den die Karte nicht erklärt (Block 126)
        h.anmelden("ueberstand", l_["ueberstand_0"], *self.felder_ueberstand.values(), l_["ueberstand_3"])
        self.farben.hilfe_anmelden(h)               # Gruppe „Farben“ (Block 140)
        h.anmelden("zweifarbig", l_["farbboden"], self.auswahl_farbboden, l_["farbschicht"], self.feld_farbschicht)
        h.anmelden("spiel", l_["spiel"], self.feld_spiel)
        h.anmelden("label_separat", self.schalter_label_separat)
        h.anmelden("zapfen", self.knopf_zapfen_auto)
        h.anmelden("lippe", self.schalter_lippe)
        h.anmelden("boden", l_["boden"], self.feld_boden)
        h.anmelden("offset", l_["offset"], self.feld_offset)
        h.anmelden("fase", l_["fase"], self.feld_fase)
        h.anmelden("steg", l_["steg"], self.feld_steg)
        h.anmelden("anordnen", self.knopf_anordnen)
        h.anmelden("einsatz_standard", self.knopf_einsatz_standard)
        h.anmelden("faecher", self.knopf_faecher_gleich)
        h.anmelden("trennwand", self.label_waende, self.feld_wandstaerke)
        h.anmelden("wandradius", self.label_wandradius, self.feld_wandradius)
        h.anmelden("scoop", self.label_scoop, self.auswahl_scoop, self.feld_scoop_radius)
        h.anmelden("scoop", self.label_form_scoop, self.auswahl_form_scoop)
        h.anmelden("scoop", self.label_form_scoop_radius, self.feld_form_scoop_radius)
        h.anmelden("lage", l_["lage"], l_["lage_y"], self.feld_x, self.feld_y)
        h.anmelden("drehung", l_["drehung"], self.feld_drehung)
        h.anmelden("drehung", self.knopf_links, self.knopf_rechts)      # eigenes Rechteck, Spiegeln liegt daneben
        h.anmelden("spiegeln", self.knopf_spiegeln)
        h.anmelden("form_hoehe", self.label_form_hoehe, self.feld_form_hoehe)      # Block 136: erhöhende Form
        for schluessel, knopf in (("griffmulde", self.knopf_mulde), ("schnitt", self.knopf_linie),
                                  ("kreis", self.knoepfe_form[em.FORM_KREIS]),
                                  ("rechteck", self.knoepfe_form[em.FORM_RECHTECK]),
                                  ("langloch", self.knoepfe_form[em.FORM_LANGLOCH]),
                                  ("sechskant", self.knoepfe_form[em.FORM_SECHSKANT]),
                                  ("text", self.knopf_text), ("code", self.knopf_code),
                                  ("zapfen", self.knopf_zapfen)):
            h.anmelden(schluessel, knopf, seite="rechts")
        # Leiste „Raster und Ausrichten“ (Block 128): Symbolknöpfe, die Karte nennt die Funktion
        h.anmelden("rast_raster", self.knopf_rast_raster, self.auswahl_rastergroesse, seite="rechts")
        h.anmelden("rast_fluchten", self.knopf_rast_fluchten, seite="rechts")
        h.anmelden("rast_mitte", self.knopf_rast_mitte, seite="rechts")
        h.anmelden("rast_abstaende", self.knopf_rast_abstaende, seite="rechts")
        # Block 146: Umschalter „Werkzeuge | Einsätze“ über der linken Liste, Karte rechts daneben
        h.anmelden("einsatzbibliothek", *self.leiste_umschalter.knoepfe, seite="rechts")

    def _leiste(self) -> QWidget:
        """Aktionsleiste (UI8): links Datei-Aktionen und die Datei-Info, rechts Drucken und die Hauptaktion
        „Exportieren …“. PDF 1:1, Kopie (JSON) und „danach im Slicer öffnen“ stehen im Export-Dialog."""
        leiste = Aktionsleiste()
        self.aktionsleiste = leiste
        self.knopf_neu = ghost_knopf(tx("einsatz.leiste.neu"))
        self.knopf_neu.setToolTip(tx("einsatz.leiste.neuen_leeren_einsatz_beginnen_tipp"))
        self.knopf_neu.clicked.connect(lambda: self.neu())
        self.knopf_oeffnen = ghost_knopf(tx("einsatz.leiste.oeffnen"))
        self.knopf_oeffnen.setToolTip(tx("einsatz.leiste.einsatz_ordner_einsaetze_oeffnen_tipp"))
        self.knopf_oeffnen.clicked.connect(lambda: self.oeffnen())
        self.knopf_speichern = QPushButton(tx("einsatz.leiste.speichern"))
        self.knopf_speichern.setToolTip(tx("einsatz.leiste.einsatz_ordner_einsaetze_hauptordners_tipp"))
        self.knopf_speichern.clicked.connect(lambda: self.aktion_speichern.trigger())
        self.knopf_importieren = ghost_knopf(tx("einsatz.leiste.importieren"))
        self.knopf_importieren.setToolTip(tx("einsatz.leiste.einsatz_datei_ausserhalb_ordner_tipp"))
        self.knopf_importieren.clicked.connect(lambda: self.importieren())
        self.knopf_standardbin = ghost_knopf(tx("einsatz.leiste.standard_bin"))
        self.knopf_standardbin.setToolTip(tx("einsatz.leiste.neuen_bin_gleichen_faechern_tipp"))
        self.knopf_standardbin.clicked.connect(lambda: self.aktion_standardbin.trigger())
        leiste.links_hinzufuegen(self.knopf_neu, self.knopf_oeffnen, self.knopf_speichern, self.knopf_importieren)
        leiste.trenner("links")
        leiste.links_hinzufuegen(self.knopf_standardbin)
        leiste.links().addSpacing(8)
        self.label_datei = KurzLabel("")
        self.label_datei.setProperty("rolle", "gedaempft")
        leiste.links().addWidget(self.label_datei, 1)
        self.knopf_drucken = ghost_knopf(tx("einsatz.leiste.drucken"))
        self.knopf_drucken.setToolTip(tx("einsatz.leiste.aktuellen_stand_3mf_unter_tipp"))
        self.knopf_drucken.clicked.connect(lambda: self.aktion_drucken.trigger())
        self.knopf_export = hauptaktion(tx("einsatz.leiste.exportieren"), "export")
        self.knopf_export.setToolTip(export_tooltip())
        self.knopf_export.clicked.connect(lambda: self.aktion_exportieren.trigger())
        # 3D-Vorschau ein/aus (Block 130): aus gibt der Draufsicht die ganze Breite (kleine Bildschirme)
        self.schalter_vorschau = QCheckBox(tx("einsatz.vorschau_feld.anzeigen_zugang"))
        self.schalter_vorschau.setAccessibleName(tx("einsatz.vorschau_feld.anzeigen_zugang"))
        self.schalter_vorschau.setChecked(True)
        self.schalter_vorschau.setToolTip(tx("einsatz.vorschau_feld.anzeigen_tipp"))
        self.schalter_vorschau.toggled.connect(self._vorschau_geschaltet)
        leiste.rechts_hinzufuegen(self.schalter_vorschau)
        leiste.trenner("rechts")
        leiste.rechts_hinzufuegen(self.knopf_drucken, self.knopf_export)
        return leiste

    def _vorrat(self) -> QWidget:
        flaeche = QWidget()
        flaeche.setObjectName("vorrat")
        flaeche.setAttribute(Qt.WA_StyledBackground, True)
        flaeche.setFixedWidth(VORRAT_BREITE)
        aussen = QVBoxLayout(flaeche)
        aussen.setContentsMargins(16, 16, 16, 16)
        aussen.setSpacing(8)
        # Umschalter „Werkzeuge | Einsätze“ (Block 146) statt der Überschrift; der Stand gilt je Rechner
        self.leiste_umschalter = Segmente([tx("einsatz.vorrat.werkzeuge"), tx("einsatz.vorrat.einsaetze")])
        self.leiste_umschalter.setAccessibleName(tx("einsatz.vorrat.umschalter_zugang"))
        self.leiste_umschalter.knoepfe[0].setToolTip(tx("einsatz.vorrat.werkzeuge_tipp"))
        self.leiste_umschalter.knoepfe[1].setToolTip(tx("einsatz.vorrat.einsaetze_tipp"))
        for knopf in self.leiste_umschalter.knoepfe:
            knopf.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.leiste_umschalter.gewaehlt.connect(lambda i: self.leiste_setzen(LEISTEN[i], melden=True))
        aussen.addWidget(self.leiste_umschalter)
        self.leiste_stapel = QStackedWidget()
        aussen.addWidget(self.leiste_stapel, 1)
        seite = QWidget()
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        self.leiste_stapel.addWidget(seite)
        self.einsatz_leiste = EinsatzLeiste()
        self.einsatz_leiste.eintraege_quelle = self._eintraege
        self.einsatz_leiste.ablage_quelle = lambda: self.ablage
        self.einsatz_leiste.oeffnen_angefordert.connect(self.einsatz_aus_leiste)
        self.leiste_stapel.addWidget(self.einsatz_leiste)
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("einsatz.vorrat.suchen"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.setAccessibleName(tx("einsatz.vorrat.suche_bibliothek"))
        self.feld_suche.textChanged.connect(lambda _t: self._vorrat_fuellen())
        self.feld_suche.setMinimumWidth(60)
        # Filter neben der Suche (S98), Zustand bis zum Programmende
        self.knopf_filter = FilterKnopf(fl.WERKZEUG)
        self.knopf_filter.geaendert.connect(lambda: self._vorrat_fuellen())
        suchzeile = QHBoxLayout()
        suchzeile.setContentsMargins(0, 0, 0, 0)
        suchzeile.setSpacing(6)
        suchzeile.addWidget(self.feld_suche, 1)
        suchzeile.addWidget(self.knopf_filter)
        spalte.addLayout(suchzeile)
        self.vorrat = Werkzeugvorrat()
        self.vorrat.setToolTip(tx("einsatz.vorrat.draufsicht_ziehen_doppelklicken_werkzeug_tipp"))
        # kleines Bild je Werkzeug und Vorschau-Karte nach 1 s (S97); die Karte ersetzt den Tooltip der Einträge
        self.vorrat.setItemDelegate(BildDelegate(self.vorrat, self._vorrat_bild))
        self.vorrat.setWordWrap(True)          # neben dem Bild bleibt wenig Platz: „· Höhe fehlt“ bricht um (S11b)
        self.vorrat_karte = VorschauKarte(self.vorrat, self._vorrat_vorschau, seite="rechts")
        self.vorrat.itemDoubleClicked.connect(self._vorrat_doppelklick)
        spalte.addWidget(self.vorrat, 1)
        self.knopf_hinzufuegen = QPushButton(tx("einsatz.vorrat.hinzufuegen"))
        self.knopf_hinzufuegen.setToolTip(tx("einsatz.vorrat.gewaehltes_werkzeug_mitte_bins_tipp"))
        self.knopf_hinzufuegen.clicked.connect(lambda: self.aktion_hinzufuegen.trigger())
        self.vorrat.setContextMenuPolicy(Qt.CustomContextMenu)
        self.vorrat.customContextMenuRequested.connect(lambda pos: self.vorrat_menue(self.vorrat.itemAt(pos)))
        spalte.addWidget(self.knopf_hinzufuegen)
        return flaeche

    def _draufsicht_feld(self) -> QWidget:
        """Kopfzeile „DRAUFSICHT“ mit „Ansicht zurücksetzen“ wie bei der 3D-Vorschau, darunter die Draufsicht mit der
        senkrechten Zeichenleiste (UI8)."""
        feld = QWidget()
        spalte = QVBoxLayout(feld)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        kopf = QHBoxLayout()
        kopf.setContentsMargins(12, 10, 12, 8)
        kopf.setSpacing(8)
        kopf.addWidget(sektion_label(tx("einsatz.draufsicht_feld.draufsicht")))
        kopf.addStretch(1)
        self.knopf_ansicht_2d = ghost_knopf(tx("einsatz.draufsicht_feld.ansicht_zuruecksetzen"))
        self.knopf_ansicht_2d.setToolTip(tx("einsatz.draufsicht_feld.ganzen_bin_wieder_einpassen_tipp"))
        self.knopf_ansicht_2d.clicked.connect(lambda: self.draufsicht.einpassen())
        kopf.addWidget(self.knopf_ansicht_2d)
        spalte.addLayout(kopf)
        spalte.addWidget(self.draufsicht, 1)
        self._zeichenleiste()
        return feld

    def _rastleiste(self) -> QWidget:
        """Leiste „Raster und Ausrichten“ unten unter der Draufsicht (S96, Block 128), links in der Infoleiste vor den
        Maßen: Raster an/aus mit Größe, je Einrastart ein Schalter; alles aus heißt frei. In der vorhandenen
        Infoleiste, damit die Draufsicht nicht niedriger wird (Zeichenleiste und Legende brauchen die Höhe). Symbol-
        knöpfe ohne Text, damit sie bei kleinster Fensterbreite in jeder Sprache passt; was sie tun, sagt die
        Hilfe-Karte."""
        leiste = QWidget()
        leiste.setObjectName("rastleiste")
        zeile = QHBoxLayout(leiste)
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.setSpacing(2)

        def schalter(symbol_name: str, name: str, tipp: str) -> QToolButton:
            k = QToolButton()
            k.setCheckable(True)
            k.setAutoRaise(True)
            k.setProperty("rolle", "leiste")
            k.setProperty("kompakt", "true")
            k.setToolButtonStyle(Qt.ToolButtonIconOnly)
            k.setIcon(symbol(symbol_name, farbe_name="text_hell", farbe_an="auf_akzent", groesse=20))
            k.setIconSize(QSize(20, 20))
            k.setFixedSize(34, 34)
            k.setFocusPolicy(Qt.TabFocus)
            k.setAccessibleName(name)
            k.setToolTip(tipp)
            k.toggled.connect(lambda _an: self._rastung_aus_leiste())
            zeile.addWidget(k)
            return k
        self.knopf_rast_raster = schalter("rast_raster", tx("einsatz.rastung.raster"),
                                          tx("einsatz.rastung.raster_tipp"))
        self.auswahl_rastergroesse = QComboBox()
        self.auswahl_rastergroesse.setAccessibleName(tx("einsatz.rastung.groesse"))
        self.auswahl_rastergroesse.setToolTip(tx("einsatz.rastung.groesse_tipp"))
        self.auswahl_rastergroesse.setFocusPolicy(Qt.StrongFocus)
        for schluessel, mm in ra.GROESSEN.items():
            text = schluessel if "/" in schluessel else tx("einsatz.rastung.mm", wert=sprache.zahl(mm, 1, kuerzen=True))
            self.auswahl_rastergroesse.addItem(text, schluessel)
        self.auswahl_rastergroesse.currentIndexChanged.connect(lambda _i: self._rastung_aus_leiste())
        zeile.addWidget(self.auswahl_rastergroesse)
        zeile.addSpacing(4)
        linie = QWidget()
        linie.setObjectName("leistentrenner")
        linie.setAttribute(Qt.WA_StyledBackground, True)
        linie.setFixedSize(1, 24)
        zeile.addWidget(linie, 0, Qt.AlignVCenter)
        zeile.addSpacing(4)
        self.knopf_rast_fluchten = schalter("rast_fluchten", tx("einsatz.rastung.fluchten"),
                                            tx("einsatz.rastung.fluchten_tipp"))
        self.knopf_rast_mitte = schalter("rast_mitte", tx("einsatz.rastung.mittellinien"),
                                         tx("einsatz.rastung.mittellinien_tipp"))
        self.knopf_rast_abstaende = schalter("rast_abstaende", tx("einsatz.rastung.abstaende"),
                                             tx("einsatz.rastung.abstaende_tipp"))
        self.rastleiste = leiste
        self.rastung_setzen(self.draufsicht.rastung)
        return leiste

    @property
    def rastung(self) -> ra.Einstellungen:
        return self.draufsicht.rastung

    def rastung_setzen(self, einstellungen: ra.Einstellungen) -> None:
        """Einstellungen (aus den Optionen) in Leiste und Draufsicht übernehmen, ohne `rastung_geaendert`."""
        knoepfe = (self.knopf_rast_raster, self.knopf_rast_fluchten, self.knopf_rast_mitte, self.knopf_rast_abstaende,
                   self.auswahl_rastergroesse)
        for w in knoepfe:
            w.blockSignals(True)
        try:
            self.knopf_rast_raster.setChecked(einstellungen.raster)
            self.knopf_rast_fluchten.setChecked(einstellungen.fluchten)
            self.knopf_rast_mitte.setChecked(einstellungen.mittellinien)
            self.knopf_rast_abstaende.setChecked(einstellungen.abstaende)
            i = self.auswahl_rastergroesse.findData(einstellungen.groesse)
            self.auswahl_rastergroesse.setCurrentIndex(max(i, 0))
        finally:
            for w in knoepfe:
                w.blockSignals(False)
        self.draufsicht.rastung_setzen(einstellungen)

    def _rastleiste_sperren(self) -> None:
        """Schalter sperren, die gerade nicht wirken, mit dem Grund im Tooltip: mit „Größe automatisch“ Raster, Größe
        und Mittellinien (der Bin wächst mit, ein Raster hätte keinen festen Bezug; Peter, 28.11.2026). Im Bin mit
        Fächern seit Block 136 frei (Formen, Texte, Codes; Fachmitte und Fachrand rasten mit). Gesperrte Schalter
        behalten ihren Zustand."""
        auto = self.einsatz.groesse_automatisch
        tipps = ((self.knopf_rast_raster, "einsatz.rastung.raster_tipp", auto),
                 (self.auswahl_rastergroesse, "einsatz.rastung.groesse_tipp", auto),
                 (self.knopf_rast_mitte, "einsatz.rastung.mittellinien_tipp", auto),
                 (self.knopf_rast_fluchten, "einsatz.rastung.fluchten_tipp", False),
                 (self.knopf_rast_abstaende, "einsatz.rastung.abstaende_tipp", False))
        for w, schluessel, gesperrt in tipps:
            if gesperrt:
                w.setEnabled(False)
                w.setToolTip(tx("einsatz.rastung.gesperrt_automatik"))
            else:
                w.setEnabled(True)
                w.setToolTip(tx(schluessel))

    def _rastung_aus_leiste(self) -> None:
        neu = ra.Einstellungen(raster=self.knopf_rast_raster.isChecked(),
                               groesse=self.auswahl_rastergroesse.currentData() or ra.GROESSE_STANDARD,
                               fluchten=self.knopf_rast_fluchten.isChecked(),
                               mittellinien=self.knopf_rast_mitte.isChecked(),
                               abstaende=self.knopf_rast_abstaende.isChecked())
        if neu == self.draufsicht.rastung:
            return
        self.draufsicht.rastung_setzen(neu)
        self.rastung_geaendert.emit(neu)

    def _zeichenleiste(self) -> None:
        """Zeichenwerkzeuge als senkrechte schwebende Leiste über der Draufsicht (UI8): Auswahl, Griffmulde, Kreis,
        Rechteck, Langloch, Sechskant, Raster, Schnitt, Text, Code. Die Knöpfe gehören zu einer exklusiven Gruppe;
        „Auswahl“ ist gewählt, solange kein Werkzeug läuft. Ein Klick schaltet das Werkzeug ein, ein zweiter oder Esc
        wieder aus; den Zustand der Knöpfe stellt `_leiste_zeigen` aus der Draufsicht her."""
        v = self.draufsicht
        leiste = SchwebendeLeiste(v.viewport(), "senkrecht", "oben_links", (12, 12))
        leiste.setAccessibleName(tx("einsatz.zeichenleiste.zeichenwerkzeuge"))
        self.zeichenleiste = leiste
        self.knopf_auswahl = leiste.knopf(tx("einsatz.zeichenleiste.auswahl"), "auswahl",
                                          tooltip=tx("einsatz.zeichenleiste.auswaehlen_verschieben_beendet_laufende_tipp"))
        self.knopf_auswahl.setChecked(True)
        self.knopf_auswahl.clicked.connect(lambda: self._alle_modi_aus())
        leiste.trenner()
        self.knopf_mulde = leiste.knopf(tx("einsatz.zeichenleiste.griffmulde"), "griffmulde", tooltip=(
            tx("einsatz.zeichenleiste.griffmulde_setzen_g_draufsicht_tipp")))
        self.knopf_mulde.clicked.connect(lambda: v.mulden_modus_setzen(not v.mulden_modus))
        leiste.trenner()
        self.knoepfe_form: dict[str, QToolButton] = {}
        # Tooltip kurz (UI14); wie man aufzieht, steht beim laufenden Werkzeug in der Statuszeile (`_modus_status`)
        for art, symbol_name, hinweis in (
                (em.FORM_KREIS, "kreis", tx("einsatz.zeichenleiste.kreis_aufziehen_k_mitte")),
                (em.FORM_RECHTECK, "rechteck", tx("einsatz.zeichenleiste.rechteck_aufziehen_ecke_ecke")),
                (em.FORM_LANGLOCH, "langloch", tx("einsatz.zeichenleiste.langloch_aufziehen_o_ecke")),
                (em.FORM_SECHSKANT, "sechskant", tx("einsatz.zeichenleiste.sechskant_aufziehen_h_mitte"))):
            knopf = leiste.knopf(em.form_namen()[art], symbol_name, tooltip=hinweis)
            knopf.clicked.connect(lambda _c=False, a=art: self._formmodus_umschalten(a))
            self.knoepfe_form[art] = knopf
        self.knopf_raster = leiste.knopf(tx("einsatz.zeichenleiste.raster"), "raster", checkable=False, exklusiv=False,
                                         tooltip=tx("einsatz.zeichenleiste.raster_gleichen_formen_schritt_tipp"))
        self.knopf_raster.clicked.connect(lambda: self.raster_dialog())
        self._trenner_schnitt = leiste.trenner()
        self.knopf_linie = leiste.knopf(tx("einsatz.zeichenleiste.schnitt"), "schnitt", tooltip=(
            tx("einsatz.zeichenleiste.schnittlinie_zeichnen_l_klicks_tipp")))
        self.knopf_linie.setAccessibleName(tx("einsatz.zeichenleiste.schnittlinie"))
        self.knopf_linie.clicked.connect(lambda: v.linien_modus_setzen(not v.linien_modus))
        leiste.trenner()
        self.knopf_text = leiste.knopf(tx("einsatz.zeichenleiste.text"), "text", tooltip=(
            tx("einsatz.zeichenleiste.text_setzen_t_klick_tipp")))
        self.knopf_text.clicked.connect(lambda: self._beschriftungsmodus(em.BESCHRIFTUNG_TEXT))
        self.knopf_code = leiste.knopf(tx("einsatz.zeichenleiste.code"), "code", tooltip=(
            tx("einsatz.zeichenleiste.data_matrix_code_setzen_tipp")))
        self.knopf_code.clicked.connect(lambda: self._beschriftungsmodus(em.BESCHRIFTUNG_CODE))
        # Zapfen (Block 131, S100): nur bei Farbiger Boden „als Einlage“ sichtbar (`_zapfen_sichtbar`)
        self.knopf_zapfen = leiste.knopf(tx("einsatz.zeichenleiste.zapfen"), "zapfen",
                                         tooltip=tx("einsatz.zeichenleiste.zapfen_setzen_tipp"))
        self.knopf_zapfen.clicked.connect(lambda: v.zapfen_modus_setzen(not v.zapfen_modus))
        self.knopf_zapfen.setVisible(False)
        leiste.anordnen()
        for signal in (v.mulden_modus_geaendert, v.form_modus_geaendert, v.linien_modus_geaendert,
                       v.text_modus_geaendert, v.code_modus_geaendert, v.wand_modus_geaendert,
                       v.zapfen_modus_geaendert):
            signal.connect(lambda *_a: self._leiste_zeigen())
            signal.connect(lambda *_a: self._modus_melden())
        self.draufsicht.linke_leiste = leiste          # Bin beim Einpassen nicht unter der Leiste

    def _modus_status(self) -> str:
        """Bedienschritte des laufenden Zeichenwerkzeugs für die Statuszeile (Block 126, UI14); ohne Werkzeug leer."""
        v = getattr(self, "draufsicht", None)
        if v is None:
            return ""
        if v.mulden_modus:
            return tx("einsatz.modus_status.griffmulde")
        if v.form_modus is not None:
            masse = {em.FORM_KREIS: dict(durchmesser=zahl(em.FORM_DURCHMESSER_MM)),
                     em.FORM_RECHTECK: dict(breite=zahl(em.FORM_RECHTECK_MM[0]), laenge=zahl(em.FORM_RECHTECK_MM[1])),
                     em.FORM_LANGLOCH: dict(breite=zahl(em.FORM_LANGLOCH_MM[0]), laenge=zahl(em.FORM_LANGLOCH_MM[1])),
                     em.FORM_SECHSKANT: dict(weite=zahl(em.FORM_SECHSKANT_MM, 2))}
            if v.form_modus not in masse:
                return ""
            return tx(f"einsatz.modus_status.{v.form_modus}", **masse[v.form_modus])
        if v.linien_modus:
            return tx("einsatz.modus_status.schnitt")
        if v.text_modus:
            return tx("einsatz.modus_status.code" if v.text_art == em.BESCHRIFTUNG_CODE else "einsatz.modus_status.text")
        if v.wand_modus is not None:
            return tx("einsatz.wand.in_fach_klicken", wand=wand_namen()[v.wand_modus])
        if v.zapfen_modus:
            return tx("einsatz.modus_status.zapfen")
        return ""

    def _wand_hinweis(self, text: str) -> None:
        """Hinweis der Draufsicht zur Wand. Im Werkzeug „Wand“ bleiben die Schritte dahinter stehen (Block 126): das
        Etikett beim Überfahren eines Fachs ersetzt sie sonst, sobald die Maus im Fach ist."""
        if text and self.draufsicht.wand_modus is not None:
            schritte = self._modus_status()
            if text != schritte and schritte not in text:
                text = tx("einsatz.wand.etikett_schritte", text=text, schritte=schritte)
        self._melden(text or self._wand_status())

    def _modus_melden(self) -> None:
        """Ein Zeichenwerkzeug startet: seine Schritte in die Statuszeile. Endet es, verschwinden sie wieder, sofern
        keine andere Meldung sie schon ersetzt hat."""
        text = self._modus_status()
        if text:
            if text != self.letzte_meldung:
                self._melden(text)
        elif self._modus_text_steht:
            self._melden("")

    def _alle_modi_aus(self) -> None:
        v = self.draufsicht
        v.mulden_modus_setzen(False)
        v.form_modus_setzen(None)
        v.linien_modus_setzen(False)
        v.text_modus_setzen(False)
        v.wand_modus_setzen(None)
        v.zapfen_modus_setzen(False)
        self._leiste_zeigen()

    def _leiste_zeigen(self) -> None:
        """Knöpfe der Zeichenleiste nach dem Werkzeug der Draufsicht: das laufende gewählt, ohne Werkzeug „Auswahl“,
        im Wandmodus (Gruppe Fächer) keiner. In der exklusiven Gruppe wirkt setChecked(False) nicht, deshalb erst
        `abwaehlen()`."""
        v = self.draufsicht
        if v.mulden_modus:
            knopf = self.knopf_mulde
        elif v.form_modus is not None:
            knopf = self.knoepfe_form.get(v.form_modus)
        elif v.linien_modus:
            knopf = self.knopf_linie
        elif v.text_modus:
            knopf = self.knopf_code if v.text_art == em.BESCHRIFTUNG_CODE else self.knopf_text
        elif v.wand_modus is not None:
            knopf = None
        elif v.zapfen_modus:
            knopf = self.knopf_zapfen
        else:
            knopf = self.knopf_auswahl
        if knopf is not None and knopf.isChecked():
            return
        self.zeichenleiste.abwaehlen()
        if knopf is not None:
            knopf.setChecked(True)

    def _flaeche(self) -> QWidget:
        flaeche = QWidget()
        flaeche.setObjectName("einsatzflaeche")
        flaeche.setAttribute(Qt.WA_StyledBackground, True)
        spalte = QVBoxLayout(flaeche)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        self.draufsicht = Draufsicht()
        self.draufsicht.abgelegt.connect(lambda k, x, y: self.hinzufuegen(k, x, y, rasten=True))
        self.draufsicht.gezogen.connect(lambda ids, dx, dy: self.verschieben(ids, dx, dy))
        self.draufsicht.pfeil.connect(self._pfeil)
        self.draufsicht.gezogen_live.connect(lambda ids, dx, dy: self._live_anstossen(("lage", tuple(ids), dx, dy)))
        self.draufsicht.gedreht_live.connect(lambda id, grad: self._live_anstossen(("drehung", (id,), grad)))
        self.draufsicht.gedreht.connect(self._gedreht)
        self.draufsicht.live_ende.connect(self._live_ende)
        self.draufsicht.element_live.connect(self._element_live)
        self.draufsicht.mulde_aufgezogen.connect(lambda ax, ay, bx, by: self.mulde_anlegen((ax, ay), (bx, by)))
        self.draufsicht.mulde_gezogen.connect(
            lambda id, art, ax, ay, bx, by: self.mulde_achse(
                id, (ax, ay), (bx, by), tx("einsatz.schritt.griffmulde_verschieben") if art == "mitte" else
                tx("einsatz.schritt.griffmulde_drehen") if art == "drehen" else tx("einsatz.schritt.griffmulde_aendern")))
        self.draufsicht.mulde_angeklickt.connect(lambda id: self.mulde_waehlen(id))
        self.draufsicht.form_aufgezogen.connect(lambda art, x, y, b, l: self.form_anlegen(art, (x, y), b, l))
        self.draufsicht.form_gezogen.connect(
            lambda id, griff, x, y, grad, b, l: self.form_griff(id, griff, (x, y), grad, b, l))
        self.draufsicht.form_angeklickt.connect(lambda id: self.form_waehlen(id))
        self.draufsicht.linie_gezeichnet.connect(lambda punkte: self.linie_anlegen(punkte))
        self.draufsicht.linie_gezogen.connect(lambda id, punkte: self.linie_setzen(id, punkte))
        self.draufsicht.linie_angeklickt.connect(lambda id: self.linie_waehlen(id))
        self.draufsicht.text_gesetzt.connect(lambda x, y: self.text_anlegen((x, y)))
        self.draufsicht.code_gesetzt.connect(lambda x, y: self.code_anlegen((x, y)))
        self.draufsicht.text_gezogen.connect(
            lambda id, griff, x, y, grad, hoehe: self.text_griff(id, griff, (x, y), grad, hoehe))
        self.draufsicht.text_angeklickt.connect(lambda id: self.text_waehlen(id))
        self.draufsicht.teil_angeklickt.connect(lambda pid, x, y: self.teil_waehlen(pid, (x, y)))
        self.draufsicht.zapfen_gesetzt.connect(lambda x, y: self.zapfen_setzen((x, y)))
        self.draufsicht.zapfen_gezogen.connect(lambda i, x, y: self.zapfen_verschieben(i, (x, y)))
        self.draufsicht.zapfen_angeklickt.connect(lambda i: self.zapfen_waehlen(i))
        self.draufsicht.esc_gedrueckt.connect(self._zurueck_zum_werkzeug)
        self.draufsicht.oeffnung_angeklickt.connect(lambda kennung, mehr: self.oeffnung_waehlen(kennung, mehr))
        self.draufsicht.szene.selectionChanged.connect(self._szene_auswahl)
        self.draufsicht.auswahl_gerahmt.connect(lambda paare, dazu: self._gerahmt(paare, dazu))
        self.draufsicht.auswahl_gewuenscht.connect(lambda paare: self.auswahl_setzen(paare))
        self.draufsicht.gruppe_doppelklick.connect(lambda paar: self.gruppe_betreten(paar))
        self.draufsicht.leerklick = self._leerklick
        self.draufsicht.auswahl_gezogen.connect(lambda dx, dy: self.auswahl_verschieben(dx, dy))
        self.draufsicht.rechtsklick.connect(lambda maus: self.draufsicht_menue(maus))
        self.draufsicht.wand_angeklickt.connect(lambda id, strg: self.wand_waehlen(id, einzeln=strg))
        self.draufsicht.fach_angeklickt.connect(lambda id: self.fach_waehlen(id or None))
        self.draufsicht.wand_gezogen_live.connect(self._wand_live)
        self.draufsicht.wand_gezogen.connect(lambda ids, pos: self.waende_verschieben(ids, pos))
        self.draufsicht.wand_gezeichnet.connect(lambda feld, achse, pos: self.wand_teilen(feld, achse, pos))
        self.draufsicht.wand_doppelklick.connect(lambda id: self.wand_lage_dialog(id))
        self.draufsicht.wand_hinweis.connect(self._wand_hinweis)
        self.vorschau = VorschauFeld(kopf_aussen=True)
        self.vorschau.steuerung.netz_da.connect(self._hinweis_zeigen)
        self.vorschau.ansicht.angeklickt.connect(self._vorschau_angeklickt)
        self.vorschau.ansicht.rechtsklick.connect(self._vorschau_rechtsklick)
        self.teiler = QSplitter(Qt.Horizontal)
        self.teiler.setChildrenCollapsible(False)
        self.teiler.setHandleWidth(1)
        self.teiler.addWidget(self._draufsicht_feld())
        self.vorschau_feld = self._vorschau_feld()
        self.teiler.addWidget(self.vorschau_feld)
        self.teiler.setStretchFactor(0, 3)
        self.teiler.setStretchFactor(1, 2)
        self.teiler.setSizes([3000, 2000])           # Verhältnis 3 : 2, wird auf die echte Breite umgerechnet
        spalte.addWidget(self.teiler, 1)
        self.rahmen_befunde = QFrame()
        self.rahmen_befunde.setObjectName("warnungen")
        z = QHBoxLayout(self.rahmen_befunde)
        z.setContentsMargins(12, 8, 12, 8)
        self.label_befunde = QLabel("")
        self.label_befunde.setProperty("rolle", "warnung")
        self.label_befunde.setWordWrap(True)
        self.label_befunde.setTextInteractionFlags(Qt.TextSelectableByMouse)
        z.addWidget(self.label_befunde)
        self.rahmen_befunde.hide()
        spalte.addWidget(self.rahmen_befunde)
        info, zeile = infoleiste()                   # Maße unter den Ansichten (Entwurf)
        zeile.setContentsMargins(8, 0, 16, 0)
        zeile.addWidget(self._rastleiste())          # Raster und Ausrichten (Block 128) links unter der Draufsicht
        linie = QWidget()
        linie.setObjectName("leistentrenner")
        linie.setAttribute(Qt.WA_StyledBackground, True)
        linie.setFixedSize(1, 24)
        zeile.addWidget(linie, 0, Qt.AlignVCenter)
        self.label_masse = KurzLabel("")
        self.label_masse.setProperty("rolle", "hell")
        zeile.addWidget(self.label_masse, 1)
        spalte.addWidget(info)
        return flaeche

    def _vorschau_feld(self) -> QWidget:
        """3D-Vorschau mit eigenem Kopf: Titel und „Ansicht zurücksetzen“. Der Schalter „3D-Vorschau anzeigen“ steht
        in der Aktionsleiste darüber und blendet die ganze Spalte aus; die Draufsicht bekommt dann die volle Breite,
        die Vorschau rechnet nicht (Block 130, vorher Block 116 im Kopf)."""
        feld = QWidget()
        spalte = QVBoxLayout(feld)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        v = self.vorschau
        v.kopf.setContentsMargins(12, 10, 12, 8)
        v.label_titel.setText(tx("einsatz.vorschau_feld.titel"))
        v.label_titel.setProperty("rolle", "sektion")
        v.knopf_zuruecksetzen.setProperty("rolle", "ghost")
        v.knopf_zuruecksetzen.setText(tx("einsatz.vorschau_feld.zuruecksetzen"))              # kurz, damit das Fenster in 1280 px passt
        v.knopf_zuruecksetzen.setAccessibleName(tx("einsatz.vorschau_feld.zuruecksetzen_zugang"))
        v.knopf_zuruecksetzen.setToolTip(tx("einsatz.vorschau_feld.ansicht_zuruecksetzen_startansicht_schraeg_tipp"))
        # Block 146: nur das Symbol, mit Text bräuchte das Fenster 1322 statt 1279 px (Entwurf: dann nur Symbol)
        v.knopf_querschnitt.setProperty("rolle", "ghost")
        v.knopf_querschnitt.setText("")
        v.knopf_querschnitt.setIconSize(QSize(18, 18))
        v.fenster_start = self._querschnitt_start
        v.rastpunkte_quelle = self._querschnitt_rastpunkte_rechnen
        spalte.addWidget(v.kopf)
        spalte.addWidget(v, 1)
        return feld

    def _querschnitt_start(self, groesse) -> QPoint:
        """Startplatz des 2D-Fensters „Querschnitt“ (Block 146): unten links über der Draufsicht, rechts neben der
        Zeichenleiste."""
        fenster = self.vorschau.window()
        unten_links = self.draufsicht.mapTo(fenster, QPoint(0, self.draufsicht.height()))
        leiste = getattr(self, "zeichenleiste", None)
        links = 24 if leiste is None or not leiste.isVisible() else leiste.geometry().right() + 16
        return QPoint(unten_links.x() + links, unten_links.y() - groesse.height() - 24)

    def _querschnitt_rastpunkte(self) -> None:
        """Nach einer Änderung: Rastziele des Querschnitts veraltet, der Mindeststeg gilt gleich. Gerechnet werden die
        Rastziele erst, wenn der Schieber sie braucht (`_querschnitt_rastpunkte_rechnen`)."""
        self.vorschau.rastpunkte_veraltet(self.einsatz.steg_mm)

    def _querschnitt_rastpunkte_rechnen(self) -> list[tuple[float, float]]:
        """Rastziele des Querschnitts (Block 146): Mitten der Magnetlöcher und der Taschen."""
        punkte = []
        try:
            schale_ = em.schale(self.einsatz, self.taschen_liste)
            if schale_.loecher is not None and schale_.loecher.magnete:
                punkte += schale_.alle_lochpositionen()
        except (ValueError, AttributeError):
            pass
        for t in self.taschen_liste:
            x0, y0, x1, y1 = t.rahmen()
            punkte.append(((x0 + x1) / 2, (y0 + y1) / 2))
        return punkte

    def _vorschau_zeigen(self, an: bool) -> None:
        """Ganze Vorschau-Spalte ein- oder ausblenden; beim Einblenden wieder im Verhältnis 3 : 2."""
        an = bool(an)
        self.vorschau.setVisible(an)                 # ausgeblendet rechnet die Vorschau nicht (Block 116)
        self.vorschau_feld.setVisible(an)
        if an:
            gesamt = max(sum(self.teiler.sizes()), 5)
            self.teiler.setSizes([gesamt * 3 // 5, gesamt - gesamt * 3 // 5])

    def _vorschau_geschaltet(self, an: bool) -> None:
        self._vorschau_zeigen(an)
        self.vorschau_3d_geaendert.emit(bool(an))

    def vorschau_3d_setzen(self, an: bool) -> None:
        """Zustand aus den Optionen übernehmen, ohne `vorschau_3d_geaendert`."""
        self.schalter_vorschau.blockSignals(True)
        self.schalter_vorschau.setChecked(bool(an))
        self.schalter_vorschau.blockSignals(False)
        self._vorschau_zeigen(an)

    def _zahlfeld(self, name: str, minimum: float, maximum: float, schritt: float = 0.5, stellen: int = 1,
                  suffix: str = " mm", sonder: str | None = None) -> QDoubleSpinBox:
        feld = QDoubleSpinBox()
        feld.setAccessibleName(name)
        feld.setRange(minimum, maximum)
        feld.setDecimals(stellen)
        feld.setSingleStep(schritt)
        feld.setSuffix(suffix)
        feld.setKeyboardTracking(False)
        if sonder:
            feld.setSpecialValueText(sonder)
        return feld

    def _ganzfeld(self, name: str, minimum: int, maximum: int, sonder: str | None = None) -> QSpinBox:
        feld = QSpinBox()
        feld.setAccessibleName(name)
        feld.setRange(minimum, maximum)
        feld.setKeyboardTracking(False)
        if sonder:
            feld.setSpecialValueText(sonder)
        return feld

    @staticmethod
    def _raster() -> QGridLayout:
        r = QGridLayout()
        r.setContentsMargins(0, 0, 0, 0)
        r.setHorizontalSpacing(8)
        r.setVerticalSpacing(10)
        r.setColumnMinimumWidth(0, FELD_BESCHRIFTUNG)
        r.setColumnStretch(1, 1)
        return r

    @staticmethod
    def _zeile(raster: QGridLayout, zeile: int, text: str | QWidget, *felder: QWidget) -> QWidget:
        """Zeile Beschriftung + Felder (Entwurf .fr): links Text (13 px, gedämpft) oder ein Widget wie eine Checkbox,
        rechts die Felder nebeneinander. Liefert die Beschriftung."""
        if isinstance(text, QWidget):
            label = text
        else:
            label = QLabel(text)
            label.setObjectName("feldlabel")
        raster.addWidget(label, zeile, 0)
        if len(felder) == 1:
            raster.addWidget(felder[0], zeile, 1)
            return label
        box = QHBoxLayout()
        box.setSpacing(8)
        for f in felder:
            box.addWidget(f, 0 if isinstance(f, (QLabel, QCheckBox)) else 1)
        raster.addLayout(box, zeile, 1)
        return label

    @staticmethod
    def _mit_werkzeughoehe(feld: QWidget) -> tuple[QWidget, QLabel]:
        """Tiefenfeld mit kleiner grauer Zeile darunter, die die Werkzeughöhe aus der Bibliothek nennt (Nacharbeit
        Block 146, `werkzeughoehe_text`). Liefert den Behälter für die Zelle und die Zeile."""
        behaelter = QWidget()
        spalte = QVBoxLayout(behaelter)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(2)
        spalte.addWidget(feld)
        label = QLabel("")
        label.setProperty("rolle", "gedaempft")
        label.setWordWrap(True)
        label.setToolTip(tx("einsatz.werkzeughoehe.tipp"))
        label.hide()                                   # bis `_werkzeughoehen_fuellen` einen Text hat
        spalte.addWidget(label)
        return behaelter, label

    @staticmethod
    def _oben_buendig(raster: QGridLayout, label: QWidget, feld: QWidget) -> None:
        """Beschriftung einer Zeile mit Zusatz unter dem Feld auf Höhe des Felds statt in der Mitte der Zelle."""
        label.setMinimumHeight(feld.sizeHint().height())
        raster.setAlignment(label, Qt.AlignLeft | Qt.AlignTop)

    @staticmethod
    def _zeile_experte(raster: QGridLayout, zeile: int, text: str | QWidget, *felder: QWidget,
                       abweichend=None) -> QWidget:
        """Zeile wie `_zeile`, aber nur im Expertenmodus sichtbar (Block 144): Beschriftung und Felder liegen in je
        einem Behälter, die `nur_experte` ausblendet; die Spalten bleiben bündig. Liefert die Beschriftung."""
        if isinstance(text, QWidget):
            label = text
        else:
            label = QLabel(text)
            label.setObjectName("feldlabel")
        links = huelle(label)
        raster.addWidget(links, zeile, 0)
        nur_experte(links, abweichend=abweichend)
        if felder:
            rechts = huelle(*felder)
            raster.addWidget(rechts, zeile, 1)
            nur_experte(rechts)
        return label

    def _linie_mitgedruckt(self) -> bool:
        """Farbboden „mitgedruckt“: nur dann gibt es die Werkzeuglinie (Block 144, Variante c)."""
        e = getattr(self, "einsatz", None)
        return e is not None and e.boden_farbig

    def _linie_wirkt(self) -> bool:
        """Wirkt die Werkzeuglinie im offenen Einsatz überhaupt (Farbboden mitgedruckt, ein Werkzeug mit Linienebene)?"""
        e = getattr(self, "einsatz", None)
        return (e is not None and e.boden_farbig
                and any(t.linie is not None for t in getattr(self, "taschen_liste", [])))

    def _stand(self, feld: str):
        """Standard eines Felds für „● angepasst“ (Block 144): eingebaute Werte samt den Einsatz-Vorgaben (S93)."""
        return em.einsatz_vorgaben_stand().get(feld)

    def _gruppe(self, seite: QVBoxLayout, titel: str, schluessel: str, aufgeklappt: bool = False) -> Gruppe:
        g = Gruppe(titel, aufgeklappt=aufgeklappt, schluessel=f"einsatz.{schluessel}")
        if seite.count() == 0:
            g.setTrennlinie(False)
        seite.addWidget(g)
        return g

    def _eigenschaften(self) -> QWidget:
        """Inspektor (UI8) mit den Reitern „Einsatz“ (Gruppen mit Kurzfassung) und „Auswahl · <Art>“ (je
        Auswahlzustand eine Seite, `_auswahl_art`). Bei einer neuen Auswahl springt der Reiter auf „Auswahl“, bei
        Abwahl zurück (`_auswahl_seite_zeigen`)."""
        self.inspektor = Inspektor()
        self.inspektor.setObjectName("inspektor")
        self.inspektor_reiter = Segmente([tx("einsatz.eigenschaften.einsatz"),
                                          tx("einsatz.eigenschaften.auswahl_nichts_gewaehlt")])
        self.inspektor_reiter.setAccessibleName(tx("einsatz.eigenschaften.reiter_inspektors"))
        for k in self.inspektor_reiter.knoepfe:
            k.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.inspektor_reiter.gewaehlt.connect(self._reiter_zeigen)
        self.inspektor.kopf_hinzufuegen(self.inspektor_reiter)
        self.seite_einsatz = QWidget()
        einsatz = QVBoxLayout(self.seite_einsatz)
        einsatz.setContentsMargins(0, 0, 0, 0)
        einsatz.setSpacing(0)
        self.seite_auswahl = QWidget()
        auswahl_spalte = QVBoxLayout(self.seite_auswahl)
        auswahl_spalte.setContentsMargins(0, 0, 0, 0)
        auswahl_spalte.setSpacing(0)
        self.inspektor.inhalt_layout.setContentsMargins(16, 4, 16, 16)
        self.inspektor.hinzufuegen(self.seite_einsatz)
        self.inspektor.hinzufuegen(self.seite_auswahl)
        self.seite_auswahl.hide()
        self.gruppen: dict[str, Gruppe] = {}

        # Bauart (S28c, Block 146): Gridfinity oder flach, je Einsatz umschaltbar (`_bauart_feld`)
        g = self.gruppen["bauart"] = self._gruppe(einsatz, tx("einsatz.flach.titel"), "bauart", aufgeklappt=True)
        r = self._raster()
        self.auswahl_bauart = Segmente([tx("einsatz.flach.gridfinity"), tx("einsatz.flach.flach")])
        self.auswahl_bauart.setAccessibleName(tx("einsatz.flach.bauart_zugang"))
        self.auswahl_bauart.setToolTip(tx("einsatz.flach.bauart_tipp"))
        for k in self.auswahl_bauart.knoepfe:
            k.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.auswahl_bauart.gewaehlt.connect(lambda i: self._bauart_feld(gm.BAUARTEN[i]))
        self._zeile(r, 0, tx("einsatz.flach.titel"), self.auswahl_bauart)
        g.inhalt_layout.addLayout(r)

        # Größe und Höhe
        g = self.gruppen["groesse"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.groesse_hoehe"), "groesse",
                                                   aufgeklappt=True)
        r = self._raster()
        self.feld_name = QLineEdit()
        self.feld_name.setAccessibleName(tx("einsatz.eigenschaften.name_einsatzes"))
        self.feld_name.editingFinished.connect(lambda: self._feld("name",
                                                                  self.feld_name.text().strip() or tx("einsatz.eigenschaften.einsatz")))
        self._zeile(r, 0, tx("einsatz.eigenschaften.name"), self.feld_name)
        self.feld_breite = self._ganzfeld(tx("einsatz.eigenschaften.breite_einheiten"), 1, 20)
        self.feld_tiefe = self._ganzfeld(tx("einsatz.eigenschaften.tiefe_einheiten"), 1, 20)
        mal = QLabel("×")
        mal.setObjectName("feldlabel")
        self.feld_breite.valueChanged.connect(lambda v: self._feld("breite", int(v)))
        self.feld_tiefe.valueChanged.connect(lambda v: self._feld("tiefe", int(v)))
        # Gridfinity: Größe in Einheiten; flach: Außenmaß in mm (Block 146, `_bauart_zeigen` blendet um)
        self.huelle_groesse_gf = huelle(self.feld_breite, mal, self.feld_tiefe)
        self.label_groesse_gf = self._zeile(r, 1, tx("einsatz.eigenschaften.groesse"), self.huelle_groesse_gf)
        self.feld_flach_breite = self._zahlfeld(tx("einsatz.flach.breite_zugang"), gm.FLACH_MIN_MM, gm.FLACH_MAX_MM,
                                                1.0)
        self.feld_flach_tiefe = self._zahlfeld(tx("einsatz.flach.tiefe_zugang"), gm.FLACH_MIN_MM, gm.FLACH_MAX_MM,
                                               1.0)
        for feld, achse in ((self.feld_flach_breite, "breite"), (self.feld_flach_tiefe, "tiefe")):
            feld.setToolTip(tx("einsatz.flach.mass_tipp"))
            feld.valueChanged.connect(lambda v, a=achse: self._flach_feld(a, float(v)))
        mal_flach = QLabel("×")
        mal_flach.setObjectName("feldlabel")
        self.huelle_flach_mass = huelle(self.feld_flach_breite, mal_flach, self.feld_flach_tiefe)
        self.label_flach_mass = self._zeile(r, 2, tx("einsatz.flach.aussenmass"), self.huelle_flach_mass)
        self.schalter_groesse = QCheckBox(tx("einsatz.automatisch"))
        self.schalter_groesse.setAccessibleName(tx("einsatz.eigenschaften.groesse_automatisch"))
        self.schalter_groesse.setToolTip(tx("einsatz.eigenschaften.jeder_aenderung_werkzeugen_kleinste_tipp"))
        self.schalter_groesse.toggled.connect(lambda an: self._feld("groesse_automatisch", bool(an)))
        self.knopf_anordnen = QPushButton(tx("einsatz.eigenschaften.anordnen"))
        self.knopf_anordnen.setToolTip(tx("einsatz.eigenschaften.werkzeuge_platzsparend_anordnen_s21b_tipp"))
        self.knopf_anordnen.clicked.connect(lambda: self.aktion_anordnen.trigger())
        self._zeile(r, 3, "", self.schalter_groesse, self.knopf_anordnen)
        # flach: Rand der Automatik „Kontur + Rand“, gesperrt ohne Automatik (dann ist das Maß ein Zielmaß)
        self.feld_flach_rand = self._zahlfeld(tx("einsatz.flach.rand_zugang"), 0.0, gm.FLACH_RAND_MAX_MM, 0.5)
        self.feld_flach_rand.setToolTip(tx("einsatz.flach.rand_tipp"))
        self.feld_flach_rand.valueChanged.connect(lambda v: self._flach_rand_feld(float(v)))
        self.label_flach_rand = self._zeile(r, 4, tx("einsatz.flach.rand"), self.feld_flach_rand)
        self.feld_hoehe = self._ganzfeld(tx("einsatz.eigenschaften.hoehe_einheiten"), 0, 40, tx("einsatz.automatisch"))
        self.feld_hoehe.setSuffix(tx("einsatz.eigenschaften.x_7_mm"))
        self.feld_hoehe.setToolTip(tx("einsatz.eigenschaften.hoehe_7_mm_einheiten_tipp"))
        self.feld_hoehe.valueChanged.connect(lambda v: self._feld("hoehe", None if v == 0 else int(v)))
        self.huelle_hoehe_gf = huelle(self.feld_hoehe)
        self.label_hoehe_gf = self._zeile(r, 5, tx("einsatz.eigenschaften.hoehe"), self.huelle_hoehe_gf)
        # flach: Höhe in mm, ganz unten „automatisch“ (Boden + tiefste Tasche); darunter, woraus sie sich ergibt
        self.feld_flach_hoehe = self._zahlfeld(tx("einsatz.flach.hoehe_zugang"), 0.0, gm.FLACH_MAX_MM, 1.0,
                                               sonder=tx("einsatz.automatisch"))
        self.feld_flach_hoehe.setToolTip(tx("einsatz.flach.hoehe_tipp"))
        self.feld_flach_hoehe.valueChanged.connect(lambda v: self._flach_feld("hoehe", float(v)))
        self.label_flach_hoehe = self._zeile(r, 6, tx("einsatz.eigenschaften.hoehe"), self.feld_flach_hoehe)
        self.label_flach_hoehe_hinweis = QLabel("")
        self.label_flach_hoehe_hinweis.setProperty("rolle", "gedaempft")
        self.label_flach_hoehe_hinweis.setWordWrap(True)
        r.addWidget(self.label_flach_hoehe_hinweis, 7, 1)
        self.schalter_lippe = QCheckBox(tx("einsatz.eigenschaften.stapellippe"))
        self.schalter_lippe.toggled.connect(lambda an: self._feld("lippe", bool(an)))
        self.zeile_lippe = huelle(self.schalter_lippe)          # nur im Expertenmodus (Block 144)
        nur_experte(self.zeile_lippe, abweichend=lambda: not self.einsatz.flach
                    and self.einsatz.lippe != bool(self._stand("lippe")))
        self.huelle_lippe_gf = huelle(self.zeile_lippe)         # äußerer Behälter: bei flach aus (Block 146)
        r.addWidget(self.huelle_lippe_gf, 8, 1)
        # flach: passt der Einsatz aufs Druckbett? (`drucken.flach_bett_befund`, Block 146)
        # zwei Labels mit fester Rolle: Wechselt die Rolle nachträglich, rechnet der Umbruch mit der alten Schrift
        self.label_flach_bett = QLabel("")
        self.label_flach_bett.setProperty("rolle", "gedaempft")
        self.label_flach_bett.setWordWrap(True)
        r.addWidget(self.label_flach_bett, 9, 1)
        self.label_flach_bett_warnung = QLabel("")
        self.label_flach_bett_warnung.setProperty("rolle", "warnung")
        self.label_flach_bett_warnung.setWordWrap(True)
        r.addWidget(self.label_flach_bett_warnung, 10, 1)
        g.inhalt_layout.addLayout(r)

        # Farben (Block 140): Übersicht über Filament 2, spiegelt „Taschen“ und „Beschriftung“ (gui_einsatz_farben)
        g = self.gruppen["farben"] = self._gruppe(einsatz, tx("einsatz.farben.titel"), "farben")
        self.farben = FarbenBereich(self)
        self.farben.gruppe = g
        g.inhalt_layout.addWidget(self.farben)

        # Fuß
        g = self.gruppen["fuss"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.fuss"), "fuss")
        r = self._raster()
        self.schalter_magnete = QCheckBox(tx("einsatz.eigenschaften.magnete"))
        self.schalter_magnete.setAccessibleName(tx("einsatz.eigenschaften.magnetloecher"))
        self.schalter_magnete.setToolTip(tx("einsatz.eigenschaften.magnetloecher_fuss_durchmesser_tiefe_tipp"))
        self.schalter_magnete.toggled.connect(lambda an: self._loch("magnete", bool(an)))
        self.feld_magnet_d = self._zahlfeld(tx("einsatz.eigenschaften.magnetloch_durchmesser"), 1.0, 20.0, 0.1,
                                            suffix=" Ø")
        self.feld_magnet_d.valueChanged.connect(lambda v: self._loch("magnet_durchmesser_mm", float(v)))
        self.feld_magnet_t = self._zahlfeld(tx("einsatz.eigenschaften.magnetloch_tiefe"), 0.2, 10.0, 0.1)
        self.feld_magnet_t.valueChanged.connect(lambda v: self._loch("magnet_tiefe_mm", float(v)))
        self._zeile(r, 0, self.schalter_magnete, self.feld_magnet_d, self.feld_magnet_t)
        # Einbau der Magnete (S30a, Block 146): offen von unten oder eingedruckt (Druckpause); eingedruckt mit dem Boden
        # darunter und der Höhe der Pause, Schrauben dann gesperrt (`_magnetfelder_fuellen`)
        self.auswahl_einbau = Segmente([tx("einsatz.magnete.offen_kurz"), tx("einsatz.magnete.eingedrueckt")])
        self.auswahl_einbau.setAccessibleName(tx("einsatz.magnete.einbau_zugang"))
        for k in self.auswahl_einbau.knoepfe:
            k.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.auswahl_einbau.gewaehlt.connect(lambda i: self._loch("magnet_art", gm.MAGNET_ARTEN[i]))
        self.label_einbau = self._zeile(r, 1, tx("einsatz.magnete.einbau"), self.auswahl_einbau)
        self.feld_boden_magnet = self._zahlfeld(tx("einsatz.magnete.boden_zugang"), 0.2, 3.0, gm.SCHICHT_MM)
        self.feld_boden_magnet.valueChanged.connect(lambda v: self._loch("boden_unter_magnet_mm", float(v)))
        self.label_boden_magnet = self._zeile(r, 2, tx("einsatz.magnete.boden"), self.feld_boden_magnet)
        self.label_pause = QLabel("")
        self.label_pause.setProperty("rolle", "gedaempft")
        self.label_pause.setWordWrap(True)
        r.addWidget(self.label_pause, 3, 0, 1, 2)
        self.schalter_schrauben = QCheckBox(tx("einsatz.eigenschaften.schrauben"))
        self.schalter_schrauben.setAccessibleName(tx("einsatz.eigenschaften.schraubloecher"))
        self.schalter_schrauben.setToolTip(tx("einsatz.eigenschaften.schraubloecher_fuss_durchmesser_tiefe_tipp"))
        self.schalter_schrauben.toggled.connect(lambda an: self._loch("schrauben", bool(an)))
        self.feld_schraube_d = self._zahlfeld(tx("einsatz.eigenschaften.schraubloch_durchmesser"), 1.0, 10.0, 0.1,
                                              suffix=" Ø")
        self.feld_schraube_d.valueChanged.connect(lambda v: self._loch("schraube_durchmesser_mm", float(v)))
        self.feld_schraube_t = self._zahlfeld(tx("einsatz.eigenschaften.schraubloch_tiefe"), 0.5, 20.0, 0.5)
        self.feld_schraube_t.valueChanged.connect(lambda v: self._loch("schraube_tiefe_mm", float(v)))
        self._zeile(r, 4, self.schalter_schrauben, self.feld_schraube_d, self.feld_schraube_t)
        self.auswahl_muster = QComboBox()
        self.auswahl_muster.setAccessibleName(tx("einsatz.eigenschaften.lochmuster"))
        self.auswahl_muster.addItem(tx("einsatz.eigenschaften.vier_je_einheit"), gm.Lochmuster.ALLE.value)
        self.auswahl_muster.addItem(tx("einsatz.eigenschaften.ecken_bins"), gm.Lochmuster.ECKEN.value)
        self.auswahl_muster.activated.connect(
            lambda _i: self._loch("muster", gm.Lochmuster(self.auswahl_muster.currentData())))
        self.auswahl_muster.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.auswahl_muster.setMinimumContentsLength(12)      # lange Namen sollen das Panel nicht verbreitern
        # flach: feste Regel statt Lochmuster (nur die vier Ecken, je 8 mm vom Rand, Block 146)
        self.label_loecher_flach = QLabel("")
        self.label_loecher_flach.setProperty("rolle", "wert")
        self.label_loecher_flach.setWordWrap(True)
        self.label_loecher_flach.setToolTip(tx("einsatz.magnete.loecher_flach_tipp"))
        self._hilfe_labels["lochmuster"] = self._zeile(r, 5, tx("einsatz.eigenschaften.loecher"),
                                                       huelle(self.auswahl_muster, self.label_loecher_flach))
        g.inhalt_layout.addLayout(r)
        # ganze Gruppe nur im Expertenmodus (Block 144); weicht sie ab, nennt sie die Hinweiszeile unten im Reiter
        nur_experte(g, abweichend=lambda: em.einsatz_vorgaben_werte(self.einsatz)["loecher"]
                    != self._stand("loecher"))

        # Taschen
        g = self.gruppen["taschen"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.taschen"), "taschen")
        r = self._raster()
        self.feld_boden = self._zahlfeld(tx("einsatz.eigenschaften.boden"), 0.4, 20.0, 0.2)
        self.feld_boden.setToolTip(tx("einsatz.eigenschaften.boden_unter_taschen_fussprofil_tipp"))
        self.feld_boden.valueChanged.connect(lambda v: self._feld("boden_mm", float(v)))
        # Boden, Mindeststeg, Dicke der Farbschicht und Spiel nur im Expertenmodus (Block 144)
        self._hilfe_labels["boden"] = self._zeile_experte(
            r, 0, tx("einsatz.eigenschaften.boden"), self.feld_boden,
            abweichend=lambda: abs(self.einsatz.boden_mm - self._stand("boden_mm")) > 1e-6)
        self.feld_taschentiefe = self._zahlfeld(tx("einsatz.eigenschaften.taschentiefe"), 0.0, 200.0, 0.5,
                                                sonder=tx("einsatz.eigenschaften.hoehe_1_mm"))
        self.feld_taschentiefe.setToolTip(tx("einsatz.eigenschaften.tiefe_alle_taschen_hoehe_tipp"))
        self.feld_taschentiefe.valueChanged.connect(lambda v: self._feld("tiefe_mm", None if v == 0 else float(v)))
        feld, self.label_taschen_hoehe = self._mit_werkzeughoehe(self.feld_taschentiefe)
        self._oben_buendig(r, self._zeile(r, 1, tx("einsatz.eigenschaften.taschentiefe"), feld), self.feld_taschentiefe)
        self.feld_offset = self._zahlfeld(tx("einsatz.eigenschaften.offset"), 0.0, em.OFFSET_MAX_MM, 0.1)
        self.feld_offset.setToolTip(tx("einsatz.eigenschaften.abstand_tasche_werkzeug_alle_tipp"))
        self.feld_offset.valueChanged.connect(lambda v: self._feld("offset_mm", float(v)))
        self._hilfe_labels["offset"] = self._zeile(r, 2, tx("einsatz.eigenschaften.offset"), self.feld_offset)
        self.feld_fase = self._zahlfeld(tx("einsatz.eigenschaften.fase"), 0.0, 3.0, 0.1)
        self.feld_fase.setToolTip(tx("einsatz.eigenschaften.standard_45grad_fase_oberkante_tipp"))
        self.feld_fase.valueChanged.connect(lambda v: self._feld("fase_mm", float(v)))
        self._hilfe_labels["fase"] = self._zeile(r, 3, tx("einsatz.eigenschaften.fase"), self.feld_fase)
        self.feld_steg = self._zahlfeld(tx("einsatz.eigenschaften.mindeststeg"), 0.0, 10.0, 0.5)
        self.feld_steg.setToolTip(tx("einsatz.eigenschaften.mindeststeg_zwischen_taschen_aussenwand_tipp"))
        self.feld_steg.valueChanged.connect(lambda v: self._feld("steg_mm", float(v)))
        self._hilfe_labels["steg"] = self._zeile_experte(
            r, 4, tx("einsatz.eigenschaften.mindeststeg"), self.feld_steg,
            abweichend=lambda: abs(self.einsatz.steg_mm - self._stand("steg_mm")) > 1e-6)
        # Farbiger Boden (Block 93a, seit Block 131 dreistufig): globale Einstellung wie in den Optionen, das
        # Hauptfenster speichert sie. Spiel nur für „als Einlage“, darunter „Zapfen automatisch“ (S100)
        self.auswahl_farbboden = FarbbodenAuswahl()
        self.auswahl_farbboden.gewaehlt.connect(lambda _art: self._farbboden_melden())
        self.feld_farbschicht = self._zahlfeld(tx("einsatz.eigenschaften.dicke_farbschicht"), em.FARBSCHICHT_MIN_MM,
                                               em.FARBSCHICHT_MAX_MM,
                                               0.1)
        self.feld_farbschicht.setValue(em.FARBSCHICHT_MM)
        self.feld_farbschicht.valueChanged.connect(lambda _v: self._farbboden_melden())
        self._hilfe_labels["farbboden"] = self._zeile(r, 5, tx("einsatz.farbboden.titel"), self.auswahl_farbboden)
        r.addWidget(self.auswahl_farbboden.warnung, 6, 1)     # „mitgedruckt“ auf einfarbigem Drucker
        self._hilfe_labels["farbschicht"] = self._zeile_experte(
            r, 7, tx("einsatz.farbboden.dicke"), self.feld_farbschicht,
            abweichend=lambda: (self.auswahl_farbboden.art() != em.BODEN_AUS
                                and abs(self.feld_farbschicht.value() - em.FARBSCHICHT_MM) > 1e-6))
        self.feld_spiel = self._zahlfeld(tx("einsatz.farbboden.spiel_zugang"), em.EINLAGE_SPIEL_MIN_MM,
                                         em.EINLAGE_SPIEL_MAX_MM, 0.05, stellen=2)
        self.feld_spiel.setValue(em.EINLAGE_SPIEL_MM)
        self.feld_spiel.valueChanged.connect(lambda _v: self._farbboden_melden())
        self.knopf_zapfen_auto = QPushButton(tx("einsatz.aktionen.zapfen_automatisch"))
        self.knopf_zapfen_auto.setToolTip(tx("einsatz.aktionen.zapfen_automatisch_tipp"))
        self.knopf_zapfen_auto.clicked.connect(lambda: self.aktion_zapfen_auto.trigger())
        self._hilfe_labels["spiel"] = self._zeile_experte(
            r, 8, tx("einsatz.farbboden.spiel"), self.feld_spiel,
            abweichend=lambda: (self.auswahl_farbboden.art() == em.BODEN_EINLAGE
                                and abs(self.feld_spiel.value() - em.EINLAGE_SPIEL_MM) > 1e-6))
        r.addWidget(self.knopf_zapfen_auto, 9, 1, Qt.AlignLeft)
        # Werkzeuglinie (Block 144): Standard des Einsatzes, nur im Expertenmodus; wirkt nur auf Werkzeuge mit
        # Linienebene und nur mit farbigem Boden (sonst gesperrt, `_farbboden_sperren`)
        self.schalter_werkzeuglinie = QCheckBox(tx("einsatz.werkzeuglinie.an"))
        self.schalter_werkzeuglinie.setAccessibleName(tx("einsatz.werkzeuglinie.titel"))
        self.schalter_werkzeuglinie.toggled.connect(lambda an: self._feld("werkzeuglinie", bool(an)))
        self.label_linie_anzahl = QLabel("")
        self.label_linie_anzahl.setProperty("rolle", "gedaempft")
        self.label_linie_anzahl.setToolTip(tx("einsatz.werkzeuglinie.anzahl_tipp"))
        self.feld_linie_breite = self._zahlfeld(tx("einsatz.werkzeuglinie.breite_zugang"), em.LINIE_BREITE_MIN_MM,
                                                em.LINIE_BREITE_MAX_MM, 0.1)
        self.feld_linie_breite.valueChanged.connect(lambda v: self._feld("linie_breite_mm", float(v)))
        self.feld_linie_abstand = self._zahlfeld(tx("einsatz.werkzeuglinie.abstand_zugang"), em.LINIE_ABSTAND_MIN_MM,
                                                 em.LINIE_ABSTAND_MAX_MM, 0.1)
        self.feld_linie_abstand.valueChanged.connect(lambda v: self._feld("linie_abstand_mm", float(v)))
        # „● angepasst“ nur, wenn der Wert wirkt: farbiger Boden und ein Werkzeug mit Linienebene
        self._zeile_experte(r, 10, tx("einsatz.werkzeuglinie.titel"), self.schalter_werkzeuglinie,
                            self.label_linie_anzahl,
                            abweichend=lambda: self._linie_wirkt()
                            and self.einsatz.werkzeuglinie != bool(self._stand("werkzeuglinie")))
        self._zeile_experte(r, 11, tx("einsatz.werkzeuglinie.breite"), self.feld_linie_breite,
                            abweichend=lambda: self._linie_wirkt() and abs(
                                self.einsatz.linie_breite_mm - self._stand("linie_breite_mm")) > 1e-6)
        self._zeile_experte(r, 12, tx("einsatz.werkzeuglinie.abstand"), self.feld_linie_abstand,
                            abweichend=lambda: self._linie_wirkt() and abs(
                                self.einsatz.linie_abstand_mm - self._stand("linie_abstand_mm")) > 1e-6)
        self._farbboden_sperren()
        g.inhalt_layout.addLayout(r)

        # Überstand je Seite (S28a) und seine Unterseite (Block 69)
        g = self.gruppen["ueberstand"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.ueberstand_unterseite"),
                                                      "ueberstand")
        r = QGridLayout()                  # je vier Felder zweispaltig über die ganze Breite, sonst kürzt der Text
        r.setContentsMargins(0, 0, 0, 0)
        r.setHorizontalSpacing(8)
        r.setVerticalSpacing(10)
        self.felder_ueberstand = {}
        for seite in gm.SEITEN:
            feld = self._zahlfeld(tx("einsatz.eigenschaften.ueberstand", seite=em.seite_name(seite)), 0.0,
                                  gm.UEBERSTAND_MAX_MM, 0.5)
            feld.setPrefix(tx("einsatz.eigenschaften.ueberstand_praefix", seite=em.seite_name(seite)))
            feld.setToolTip(tx("einsatz.eigenschaften.ueberstand_mm_ragt_bin_tipp", seite=em.seite_name(seite)))
            feld.valueChanged.connect(lambda v, s=seite: self._ueberstand_feld(s, float(v)))
            self.felder_ueberstand[seite] = feld
        for text, zeile in ((tx("einsatz.eigenschaften.ueberstand_kopf"), 0), (tx("einsatz.eigenschaften.unterseite"), 3)):
            label = QLabel(text)
            label.setObjectName("feldlabel")
            self._hilfe_labels[f"ueberstand_{zeile}"] = label
            r.addWidget(label, zeile, 0, 1, 2)
        r.addWidget(self.felder_ueberstand["vorne"], 1, 0)
        r.addWidget(self.felder_ueberstand["hinten"], 1, 1)
        r.addWidget(self.felder_ueberstand["links"], 2, 0)
        r.addWidget(self.felder_ueberstand["rechts"], 2, 1)
        self.auswahl_unterseite = {}
        for seite in gm.SEITEN:
            auswahl = QComboBox()
            auswahl.setAccessibleName(tx("einsatz.eigenschaften.unterseite_seite", seite=em.seite_name(seite)))
            auswahl.addItem(tx("einsatz.eigenschaften.unterseite_fuss", seite=em.seite_name(seite)), gm.FUSS)
            auswahl.addItem(tx("einsatz.eigenschaften.unterseite_flach", seite=em.seite_name(seite)), gm.FLACH)
            auswahl.setToolTip(tx("einsatz.eigenschaften.unterseite_ueberstands_fuss_fussmuster_tipp",
                                  seite=em.seite_name(seite)))
            auswahl.activated.connect(lambda _i, s=seite, a=auswahl: self._unterseite_feld(s, str(a.currentData())))
            self.auswahl_unterseite[seite] = auswahl
        r.addWidget(self.auswahl_unterseite["vorne"], 4, 0)
        r.addWidget(self.auswahl_unterseite["hinten"], 4, 1)
        r.addWidget(self.auswahl_unterseite["links"], 5, 0)
        r.addWidget(self.auswahl_unterseite["rechts"], 5, 1)
        r.setColumnStretch(0, 1)
        r.setColumnStretch(1, 1)
        g.inhalt_layout.addLayout(r)
        nur_experte(g, abweichend=lambda: self.einsatz.mit_ueberstand
                    or any(self.einsatz.unterseite.get(s_, gm.FUSS) != gm.FUSS for s_ in gm.SEITEN))

        # Fächer (Block 89): nur bei einem Bin mit Fächern (Block 144, `_faecherfelder_fuellen`)
        g = self.gruppen["faecher"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.faecher"), "faecher")
        self.label_keine_faecher = QLabel(tx("einsatz.eigenschaften.einsatz_keine_faecher_bin"))
        self.label_keine_faecher.setProperty("rolle", "hell")
        self.label_keine_faecher.setWordWrap(True)
        g.inhalt_layout.addWidget(self.label_keine_faecher)
        g.inhalt_layout.addWidget(self._faecherbereich())

        # Anzeige
        g = self.gruppen["anzeige"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.anzeige"), "anzeige")
        r = self._raster()
        self.label_druckbett = KurzLabel("")
        self.label_druckbett.setAccessibleName(tx("einsatz.eigenschaften.druckbett"))
        self.label_druckbett.setProperty("rolle", "wert")
        self._zeile(r, 0, tx("einsatz.eigenschaften.druckbett"), self.label_druckbett)
        self.schalter_bilder = QCheckBox(tx("einsatz.eigenschaften.fotos"))
        self.schalter_bilder.setAccessibleName(tx("einsatz.eigenschaften.fotos_werkzeuge_zeigen"))
        self.schalter_bilder.setToolTip(tx("einsatz.eigenschaften.fotos_werkzeuge_halbtransparent_unter_tipp"))
        self.schalter_bilder.setChecked(self.bilder_an)
        self.schalter_bilder.toggled.connect(lambda an: self.bilder_zeigen(bool(an)))
        self.regler_deckkraft = QSlider(Qt.Horizontal)
        self.regler_deckkraft.setAccessibleName(tx("einsatz.eigenschaften.deckkraft_fotos"))
        self.regler_deckkraft.setRange(0, 100)
        self.regler_deckkraft.setSingleStep(5)
        self.regler_deckkraft.setPageStep(10)
        self.regler_deckkraft.setValue(self.deckkraft)
        self.regler_deckkraft.setToolTip(tx("einsatz.eigenschaften.deckkraft_fotos_unter_konturen_tipp"))
        self.regler_deckkraft.valueChanged.connect(lambda v: self.deckkraft_setzen(int(v)))
        self.label_deckkraft = QLabel(tx("einsatz.eigenschaften.deckkraft", deckkraft=self.deckkraft))
        self.label_deckkraft.setProperty("rolle", "wert")
        self.label_deckkraft.setProperty("_schmal", True)
        self.label_deckkraft.setMinimumWidth(QFontMetricsF(self.label_deckkraft.font()).horizontalAdvance("100 %") + 4)
        self._zeile(r, 1, self.schalter_bilder, self.regler_deckkraft, self.label_deckkraft)
        g.inhalt_layout.addLayout(r)

        # Beschriftung: Ausführung von Schrift und Code gilt für den ganzen Einsatz (S27, Block 70)
        g = self.gruppen["beschriftung"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.beschriftung"),
                                                        "beschriftung")
        g.inhalt_layout.addWidget(self._schriftbereich())

        # Einsatz-Vorgaben (S93, Block 127): Einstellungen oben als Vorgabe für neue Einsätze
        flaeche_standard = QWidget()
        zeile = QHBoxLayout(flaeche_standard)
        zeile.setContentsMargins(0, 10, 0, 6)
        self.knopf_einsatz_standard = ghost_knopf(tx("einsatz.eigenschaften.einsatz_standard"))
        self.knopf_einsatz_standard.setToolTip(tx("einsatz.eigenschaften.einsatz_standard_tipp"))
        self.knopf_einsatz_standard.clicked.connect(lambda: self.aktion_einsatz_standard.trigger())
        zeile.addWidget(self.knopf_einsatz_standard)
        zeile.addStretch(1)
        einsatz.addWidget(flaeche_standard)

        # Werkzeuge im Einsatz
        g = self.gruppen["werkzeuge"] = self._gruppe(einsatz, tx("einsatz.eigenschaften.werkzeuge_einsatz"),
                                                     "werkzeuge", aufgeklappt=True)
        self.tabelle = QTableWidget(0, 3)
        self.tabelle.setObjectName("einsatztabelle")
        self.tabelle.setHorizontalHeaderLabels([tx("einsatz.eigenschaften.werkzeug"), tx("einsatz.eigenschaften.tiefe"),
                                                tx("einsatz.eigenschaften.offset")])
        self.tabelle.verticalHeader().hide()
        self.tabelle.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tabelle.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tabelle.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tabelle.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabelle.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabelle.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tabelle.setMinimumHeight(150)
        self.tabelle.setAccessibleName(tx("einsatz.eigenschaften.werkzeuge_einsatz"))
        self.tabelle.setToolTip(tx("einsatz.eigenschaften.fett_blau_eigener_wert_tipp"))
        self.tabelle.itemSelectionChanged.connect(self._tabelle_auswahl)
        self.tabelle.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabelle.customContextMenuRequested.connect(lambda pos: self.tabelle_menue(self.tabelle.rowAt(pos.y())))
        g.inhalt_layout.addWidget(self.tabelle)
        # Expertenmodus (Block 144): im einfachen Modus nennt diese Zeile ausgeblendete Gruppen mit eigenen Werten;
        # der Link schaltet den Expertenmodus ein (das Hauptfenster ersetzt `experte_einschalten` und speichert)
        self.label_expertenwerte = QLabel("")
        self.label_expertenwerte.setObjectName("expertenwerte")
        self.label_expertenwerte.setProperty("rolle", "hell")
        self.label_expertenwerte.setWordWrap(True)
        self.label_expertenwerte.setTextFormat(Qt.RichText)
        self.label_expertenwerte.setToolTip(tx("einsatz.experte.hinweis_tipp"))
        self.label_expertenwerte.linkActivated.connect(lambda _link: self.experte_einschalten())
        self.zeile_expertenwerte = huelle(self.label_expertenwerte)
        self.zeile_expertenwerte.setContentsMargins(0, 10, 0, 0)
        self.zeile_expertenwerte.setVisible(False)
        einsatz.addWidget(self.zeile_expertenwerte)
        einsatz.addStretch(1)

        # Reiter „Auswahl“: je Auswahlzustand eine Seite, immer nur eine sichtbar
        self.auswahl_seiten: dict[str, QWidget] = {}

        def seite(art: str) -> QVBoxLayout:
            w = QWidget()
            w.setObjectName(f"auswahl_{art}")
            spalte = QVBoxLayout(w)
            spalte.setContentsMargins(0, 12, 0, 0)
            spalte.setSpacing(10)
            w.hide()
            auswahl_spalte.addWidget(w)
            self.auswahl_seiten[art] = w
            return spalte

        s = seite("nichts")
        self.label_nichts_gewaehlt = QLabel(auswahl_hinweis())
        self.label_nichts_gewaehlt.setProperty("rolle", "gedaempft")
        self.label_nichts_gewaehlt.setWordWrap(True)
        s.addWidget(self.label_nichts_gewaehlt)
        self._werkzeugseite(seite("werkzeug"))
        seite("oeffnung").addLayout(self._fasenbereich())
        seite("mulde").addLayout(self._muldenbereich())
        seite("form").addLayout(self._formbereich())
        seite("zone").addLayout(self._zonenbereich())
        seite("text").addWidget(self._textbereich())
        seite("code").addWidget(self._codebereich())
        seite("wand").addWidget(self._wandbereich())
        seite("zapfen").addLayout(self._zapfenbereich())
        self._mehrfachseite(seite("mehrfach"))
        auswahl_spalte.addStretch(1)
        self._auswahl_schluessel: tuple | None = None
        self._reiter_halten = False            # Auswahl aus der Tabelle: Reiter bleibt (Review 116)
        self._auswahl_seite_setzen("nichts")
        return self.inspektor

    def _mehrfachseite(self, spalte: QVBoxLayout) -> None:
        """Seite „Mehrere“ (Block 141): gemischte Auswahl mit Zahl je Art und den gemeinsamen Aktionen."""
        self.label_mehrfach = KurzLabel("")
        spalte.addLayout(self._kopfzeile(self.label_mehrfach, tx("einsatz.mehrfach.name")))
        self.label_mehrfach_info = QLabel("")
        self.label_mehrfach_info.setWordWrap(True)
        spalte.addWidget(self.label_mehrfach_info)
        zeile = QHBoxLayout()
        zeile.setSpacing(8)
        self.knopf_mehrfach_duplizieren = QPushButton(tx("einsatz.werkzeugseite.duplizieren"))
        self.knopf_mehrfach_duplizieren.setToolTip(tx("einsatz.mehrfach.duplizieren_tipp"))
        self.knopf_mehrfach_duplizieren.clicked.connect(lambda: self.aktion_duplizieren.trigger())
        self.knopf_mehrfach_entfernen = gefahr_knopf(tx("einsatz.werkzeugseite.entfernen"))
        self.knopf_mehrfach_entfernen.setToolTip(tx("einsatz.mehrfach.entfernen_tipp"))
        self.knopf_mehrfach_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        zeile.addWidget(self.knopf_mehrfach_duplizieren, 1)
        zeile.addWidget(self.knopf_mehrfach_entfernen, 1)
        # Gruppen (Block 141 Spur B)
        gruppe = QHBoxLayout()
        gruppe.setSpacing(8)
        self.knopf_gruppieren = QPushButton(tx("einsatz.gruppe.gruppieren"))
        self.knopf_gruppieren.setToolTip(tx("einsatz.gruppe.gruppieren_tipp"))
        self.knopf_gruppieren.clicked.connect(lambda: self.aktion_gruppieren.trigger())
        self.knopf_gruppe_aufloesen = QPushButton(tx("einsatz.gruppe.aufloesen"))
        self.knopf_gruppe_aufloesen.setToolTip(tx("einsatz.gruppe.aufloesen_tipp"))
        self.knopf_gruppe_aufloesen.clicked.connect(lambda: self.aktion_gruppe_aufloesen.trigger())
        gruppe.addWidget(self.knopf_gruppieren, 1)
        gruppe.addWidget(self.knopf_gruppe_aufloesen, 1)
        spalte.addLayout(gruppe)
        spalte.addLayout(zeile)
        hinweis = QLabel(tx("einsatz.mehrfach.hinweis"))
        hinweis.setProperty("rolle", "gedaempft")
        hinweis.setWordWrap(True)
        self.label_mehrfach_hinweis = hinweis
        spalte.addSpacing(6)
        spalte.addWidget(hinweis)

    def _kopfzeile(self, label: QLabel, art: str) -> QHBoxLayout:
        """Name des gewählten Objekts (15 px, fett) mit Abzeichen der Art (Entwurf Einsatz_Auswahl)."""
        zeile = QHBoxLayout()
        zeile.setSpacing(10)
        self._auswahlname(label)
        zeile.addWidget(label, 1)
        zeile.addWidget(chip(art))
        return zeile

    @staticmethod
    def _auswahlname(label: QLabel) -> None:
        label.setProperty("rolle", "auswahlname")
        label.setStyleSheet(f"font-size: {SCHRIFT['titel']}px; font-weight: 600;")    # Entwurf: 15 px, fett

    def _werkzeugseite(self, spalte: QVBoxLayout) -> None:
        """Seite „Werkzeug“: Lage, Drehung, Tasche dieses Werkzeugs, Duplizieren und Entfernen."""
        self.label_gewaehlt = KurzLabel(tx("einsatz.werkzeugseite.kein_werkzeug_gewaehlt"))
        spalte.addLayout(self._kopfzeile(self.label_gewaehlt, tx("einsatz.werkzeugseite.werkzeug")))
        r = self._raster()
        self.feld_x = self._zahlfeld(tx("einsatz.werkzeugseite.lage_x"), -1000.0, 1000.0, 1.0)
        self.feld_y = self._zahlfeld(tx("einsatz.werkzeugseite.lage_y"), -1000.0, 1000.0, 1.0)
        self.feld_x.valueChanged.connect(lambda v: self._lage("x_mm", float(v)))
        self.feld_y.valueChanged.connect(lambda v: self._lage("y_mm", float(v)))
        # x und y in eigenen Zeilen: nebeneinander reichten die 380 px nicht für „−1000,0 mm“ (Block 123)
        self._hilfe_labels["lage"] = self._zeile(r, 0, tx("einsatz.werkzeugseite.lage_x"), self.feld_x)
        self._hilfe_labels["lage_y"] = self._zeile(r, 1, tx("einsatz.werkzeugseite.lage_y"), self.feld_y)
        self.feld_drehung = self._zahlfeld(tx("einsatz.werkzeugseite.drehung"), 0.0, 359.9, 1.0, suffix="°")
        self.feld_drehung.setWrapping(True)
        self.feld_drehung.valueChanged.connect(lambda v: self._lage("drehung_grad", float(v)))
        self._hilfe_labels["drehung"] = self._zeile(r, 2, tx("einsatz.werkzeugseite.drehung"), self.feld_drehung)
        self.knopf_links = QPushButton(tx("einsatz.werkzeugseite.links_90"))
        self.knopf_links.setToolTip(tx("einsatz.werkzeugseite.links_90_tipp"))
        self.knopf_links.clicked.connect(lambda: self.aktion_links.trigger())
        self.knopf_rechts = QPushButton(tx("einsatz.werkzeugseite.rechts_90"))
        self.knopf_rechts.setToolTip(tx("einsatz.werkzeugseite.rechts_90_tipp"))
        self.knopf_rechts.clicked.connect(lambda: self.aktion_rechts.trigger())
        self.knopf_spiegeln = QPushButton(tx("einsatz.werkzeugseite.spiegeln"))
        self.knopf_spiegeln.setToolTip(tx("einsatz.werkzeugseite.werkzeug_spiegeln_werkzeuge_umgedreht_tipp"))
        self.knopf_spiegeln.clicked.connect(lambda: self.aktion_spiegeln.trigger())
        spalte.addLayout(r)
        zeile = QHBoxLayout()
        zeile.setSpacing(8)
        for k in (self.knopf_links, self.knopf_rechts, self.knopf_spiegeln):
            zeile.addWidget(k, 1)
        spalte.addLayout(zeile)

        g = Gruppe(tx("einsatz.werkzeugseite.tasche_werkzeugs"), aufgeklappt=True, schluessel="einsatz.auswahl_tasche")
        self.gruppe_tasche_werkzeug = g                          # nur im Expertenmodus (Block 144)
        r = self._raster()
        self.feld_wz_tiefe = self._zahlfeld(tx("einsatz.werkzeugseite.taschentiefe_werkzeugs"), 0.5, 200.0, 0.5)
        self.feld_wz_tiefe.valueChanged.connect(lambda v: self.tiefe_setzen(self.gewaehlt, float(v)))
        self.feld_wz_offset = self._zahlfeld(tx("einsatz.werkzeugseite.offset_werkzeugs"), 0.0, em.OFFSET_MAX_MM, 0.1)
        self.feld_wz_offset.valueChanged.connect(lambda v: self.offset_setzen(self.gewaehlt, float(v)))
        feld, self.label_wz_hoehe = self._mit_werkzeughoehe(self.feld_wz_tiefe)
        self._oben_buendig(r, self._zeile(r, 0, tx("einsatz.werkzeugseite.tiefe"), feld), self.feld_wz_tiefe)
        self._zeile(r, 1, tx("einsatz.werkzeugseite.offset"), self.feld_wz_offset)
        g.inhalt_layout.addLayout(r)
        # Werkzeuglinie dieses Werkzeugs (Block 144): nur bei einem Werkzeug mit Linienebene sichtbar
        self.bereich_wz_linie = QWidget()
        r = self._raster()
        self.bereich_wz_linie.setLayout(r)
        self.schalter_wz_linie = QCheckBox(tx("einsatz.werkzeuglinie.an"))
        self.schalter_wz_linie.setAccessibleName(tx("einsatz.werkzeuglinie.werkzeug_zugang"))
        self.schalter_wz_linie.toggled.connect(lambda an: self.werkzeug_linie_setzen(self.gewaehlt, "linie", bool(an)))
        self.feld_wz_linie_breite = self._zahlfeld(tx("einsatz.werkzeuglinie.breite_werkzeug_zugang"), em.LINIE_BREITE_MIN_MM,
                                                   em.LINIE_BREITE_MAX_MM, 0.1)
        self.feld_wz_linie_breite.valueChanged.connect(
            lambda v: self.werkzeug_linie_setzen(self.gewaehlt, "linie_breite_mm", float(v)))
        self.feld_wz_linie_abstand = self._zahlfeld(tx("einsatz.werkzeuglinie.abstand_werkzeug_zugang"),
                                                    em.LINIE_ABSTAND_MIN_MM, em.LINIE_ABSTAND_MAX_MM, 0.1)
        self.feld_wz_linie_abstand.valueChanged.connect(
            lambda v: self.werkzeug_linie_setzen(self.gewaehlt, "linie_abstand_mm", float(v)))
        self._zeile(r, 0, tx("einsatz.werkzeuglinie.titel"), self.schalter_wz_linie)
        self._zeile(r, 1, tx("einsatz.werkzeuglinie.breite"), self.feld_wz_linie_breite)
        self._zeile(r, 2, tx("einsatz.werkzeuglinie.abstand"), self.feld_wz_linie_abstand)
        self.label_wz_linie_hinweis = QLabel("")
        self.label_wz_linie_hinweis.setProperty("rolle", "warnung")
        self.label_wz_linie_hinweis.setWordWrap(True)
        self.huelle_wz_linie_hinweis = huelle(self.label_wz_linie_hinweis)
        r.addWidget(self.huelle_wz_linie_hinweis, 3, 0, 1, 2)
        g.inhalt_layout.addWidget(self.bereich_wz_linie)
        r = self._raster()
        self.knopf_standard = QPushButton(tx("einsatz.werkzeugseite.standard"))
        self.knopf_standard.setToolTip(tx("einsatz.werkzeugseite.eigene_tiefe_eigenen_offset_tipp"))
        self.knopf_standard.clicked.connect(lambda: self.aktion_auf_standard.trigger())
        r.addWidget(self.knopf_standard, 0, 1, Qt.AlignLeft)
        g.inhalt_layout.addLayout(r)
        self.knopf_als_standard = QPushButton(tx("einsatz.werkzeugseite.standard_werkzeugs_speichern"))
        self.knopf_als_standard.setToolTip(tx("einsatz.werkzeugseite.formen_schnittlinien_zonen_texte_tipp"))
        self.knopf_als_standard.clicked.connect(lambda: self.aktion_als_standard.trigger())
        g.inhalt_layout.addWidget(self.knopf_als_standard)
        spalte.addWidget(g)
        nur_experte(g, abweichend=lambda: self._abw_tasche(self._platzierung_gewaehlt(),
                                                           self._linie_mitgedruckt()))

        zeile = QHBoxLayout()
        zeile.setSpacing(8)
        self.knopf_duplizieren = QPushButton(tx("einsatz.werkzeugseite.duplizieren"))
        self.knopf_duplizieren.setToolTip(tx("einsatz.werkzeugseite.kopie_daneben_legen_strg_tipp"))
        self.knopf_duplizieren.clicked.connect(lambda: self.aktion_duplizieren.trigger())
        self.knopf_entfernen = gefahr_knopf(tx("einsatz.werkzeugseite.entfernen"))
        self.knopf_entfernen.setToolTip(tx("einsatz.werkzeugseite.werkzeug_einsatz_nehmen_entf_tipp"))
        self.knopf_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        zeile.addWidget(self.knopf_duplizieren, 1)
        zeile.addWidget(self.knopf_entfernen, 1)
        spalte.addLayout(zeile)
        hinweis = QLabel(tx("einsatz.werkzeugseite.waehlst_du_griffmulde_form"))
        hinweis.setProperty("rolle", "gedaempft")
        hinweis.setWordWrap(True)
        spalte.addSpacing(6)
        spalte.addWidget(hinweis)
        self.detail_felder = [self.feld_x, self.feld_y, self.feld_drehung, self.feld_wz_tiefe, self.feld_wz_offset,
                              self.knopf_links, self.knopf_rechts, self.knopf_spiegeln, self.knopf_duplizieren,
                              self.knopf_entfernen, self.knopf_standard, self.schalter_wz_linie,
                              self.feld_wz_linie_breite, self.feld_wz_linie_abstand]

    def _faecherbereich(self) -> QWidget:
        """Fächer (Block 89): nur bei einem Einsatz mit Fächern sichtbar. Gleich teilen und Wand senkrecht und
        waagrecht per Klick ins Fach; Lage und Entfernen der gewählten Wand stehen im Reiter „Auswahl“."""
        self.faecher_panel = QWidget()
        spalte = QVBoxLayout(self.faecher_panel)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(10)
        kopf = QHBoxLayout()
        self.label_faecher = KurzLabel("")
        self.label_faecher.setProperty("rolle", "wert")
        kopf.addWidget(self.label_faecher, 1)
        self.knopf_faecher_gleich = QPushButton(tx("einsatz.faecherbereich.gleich_teilen"))
        self.knopf_faecher_gleich.setAccessibleName(tx("einsatz.faecherbereich.faecher_gleich_teilen"))
        self.knopf_faecher_gleich.setToolTip(tx("einsatz.faecherbereich.innenraum_neu_x_x_tipp"))
        self.knopf_faecher_gleich.clicked.connect(lambda: self.aktion_faecher_gleich.trigger())
        kopf.addWidget(self.knopf_faecher_gleich)
        spalte.addLayout(kopf)
        # Stärke und Radius aller Trennwände (Block 140); Schritte am Feld verschmelzen im Verlauf
        r = self._raster()
        self.feld_wandstaerke, self.feld_wandradius = wandfelder()
        self.feld_wandstaerke.valueChanged.connect(
            lambda v: None if self._sperre else self.wandwerte_setzen(wand_mm=float(v),
                                                                       kennung=("trennwand", "staerke")))
        self.feld_wandradius.valueChanged.connect(
            lambda v: None if self._sperre else self.wandwerte_setzen(radius_mm=float(v),
                                                                       kennung=("trennwand", "radius")))
        for feld in (self.feld_wandstaerke, self.feld_wandradius):     # die Zeile nennt das Feld schon
            feld.setPrefix("")
            feld.setKeyboardTracking(False)      # wie die übrigen Zahlfelder: erst nach der Eingabe ein Schritt
        self.label_waende = self._zeile(r, 0, tx("einsatz.trennwand.staerke"), self.feld_wandstaerke)
        self.label_wandradius = self._zeile(r, 1, tx("einsatz.trennwand.radius"), self.feld_wandradius)
        spalte.addLayout(r)
        self.label_wandradius_hinweis = QLabel("")
        self.label_wandradius_hinweis.setProperty("rolle", "warnung")
        self.label_wandradius_hinweis.setWordWrap(True)
        self.label_wandradius_hinweis.hide()
        spalte.addWidget(self.label_wandradius_hinweis)
        knoepfe = QHBoxLayout()
        knoepfe.setSpacing(8)
        self.knoepfe_wand: dict[str, QToolButton] = {}
        for achse in (sp.X, sp.Y):
            knopf = QToolButton()
            knopf.setCheckable(True)
            knopf.setIcon(symbol(WAND_SYMBOLE[achse], groesse=24))
            knopf.setIconSize(QSize(24, 24))
            knopf.setText(wand_namen()[achse])
            knopf.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            knopf.setToolTip(wand_tipps()[achse])
            knopf.setAccessibleName(wand_namen()[achse])
            knopf.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            knopf.toggled.connect(lambda an, a=achse: self.draufsicht.wand_modus_setzen(a if an else None)
                                  if an or self.draufsicht.wand_modus == a else None)
            self.knoepfe_wand[achse] = knopf
            knoepfe.addWidget(knopf, 1)
        self.draufsicht.wand_modus_geaendert.connect(self._wand_knoepfe_zeigen)
        spalte.addLayout(knoepfe)
        self.label_faecher_hinweis = QLabel(tx("einsatz.faecherbereich.wand_fach_draufsicht_anklicken"))
        self.label_faecher_hinweis.setProperty("rolle", "hell")
        self.label_faecher_hinweis.setWordWrap(True)
        spalte.addWidget(self.label_faecher_hinweis)
        self.faecher_panel.hide()
        return self.faecher_panel

    def _wandbereich(self) -> QWidget:
        """Seite „Wand“ bzw. „Fach“ im Reiter „Auswahl“: lichte Weiten, Lage und Entfernen der gewählten Wand."""
        w = QWidget()
        spalte = QVBoxLayout(w)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(10)
        self.label_wand_titel = KurzLabel(tx("einsatz.wandbereich.wand"))
        self.chip_wand = chip(tx("einsatz.wandbereich.wand"))
        zeile = QHBoxLayout()
        zeile.setSpacing(10)
        self._auswahlname(self.label_wand_titel)
        zeile.addWidget(self.label_wand_titel, 1)
        zeile.addWidget(self.chip_wand)
        spalte.addLayout(zeile)
        self.label_wand = QLabel("")
        self.label_wand.setProperty("rolle", "hell")
        self.label_wand.setWordWrap(True)
        self.label_wand.setToolTip(wand_tooltip())
        spalte.addWidget(self.label_wand)
        zeile = QHBoxLayout()
        zeile.setSpacing(8)
        self.knopf_wand_lage = QPushButton(tx("einsatz.wandbereich.lage_wand"))
        self.knopf_wand_lage.setToolTip(tx("einsatz.wandbereich.lichte_weite_fachs_links_tipp"))
        self.knopf_wand_lage.clicked.connect(lambda: self.aktion_wand_lage.trigger())
        self.knopf_wand_entfernen = gefahr_knopf(tx("einsatz.wandbereich.wand_entfernen"))
        self.knopf_wand_entfernen.setToolTip(tx("einsatz.wandbereich.gewaehlte_wand_samt_fluchtenden_tipp"))
        self.knopf_wand_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        zeile.addWidget(self.knopf_wand_lage, 1)
        zeile.addWidget(self.knopf_wand_entfernen, 1)
        spalte.addLayout(zeile)
        # Scoop des gewählten Fachs (Block 136): Wand und Radius, nur auf der Seite „Fach“
        self.scoop_bereich = QWidget()
        scoop_spalte = QVBoxLayout(self.scoop_bereich)
        scoop_spalte.setContentsMargins(0, 0, 0, 0)
        scoop_spalte.setSpacing(8)
        r = self._raster()
        self.auswahl_scoop = QComboBox()
        self.auswahl_scoop.setAccessibleName(tx("einsatz.scoop.scoop"))
        self.auswahl_scoop.addItem(tx("einsatz.scoop.kein"), None)     # kurz: die Zeile heißt schon „Scoop“
        for wand in fc.SCOOP_WAENDE:
            self.auswahl_scoop.addItem(tx(f"befunde.seite.{wand}"), wand)
        self.auswahl_scoop.setToolTip(tx("einsatz.scoop.wand_tipp"))
        self.auswahl_scoop.currentIndexChanged.connect(
            lambda _i: None if self._sperre else self._scoop_feld_geaendert())
        self.feld_scoop_radius = self._zahlfeld(tx("einsatz.scoop.radius"), fc.SCOOP_MIN_MM, fc.SCOOP_MAX_MM, 0.5)
        self.feld_scoop_radius.setToolTip(tx("einsatz.scoop.radius_tipp"))
        self.feld_scoop_radius.valueChanged.connect(lambda _v: None if self._sperre else self._scoop_feld_geaendert())
        self.label_scoop = self._zeile(r, 0, tx("einsatz.scoop.scoop"), self.auswahl_scoop, self.feld_scoop_radius)
        scoop_spalte.addLayout(r)
        self.label_scoop_hinweis = QLabel("")
        self.label_scoop_hinweis.setProperty("rolle", "warnung")
        self.label_scoop_hinweis.setWordWrap(True)
        self.label_scoop_hinweis.hide()
        scoop_spalte.addWidget(self.label_scoop_hinweis)
        spalte.addWidget(self.scoop_bereich)
        return w

    def _zapfenbereich(self) -> QVBoxLayout:
        """Seite „Auswahl · Zapfen“ (Block 131): Nummer, Maße, Befund und Entfernen. Verschoben wird er in der
        Draufsicht."""
        spalte = QVBoxLayout()
        spalte.setSpacing(10)
        self.label_zapfen = KurzLabel("")
        spalte.addLayout(self._kopfzeile(self.label_zapfen, tx("einsatz.auswahl.zapfen")))
        self.label_zapfen_info = QLabel("")
        self.label_zapfen_info.setProperty("rolle", "hell")
        self.label_zapfen_info.setWordWrap(True)
        spalte.addWidget(self.label_zapfen_info)
        self.label_zapfen_befund = QLabel("")
        self.label_zapfen_befund.setProperty("rolle", "warnung")
        self.label_zapfen_befund.setWordWrap(True)
        self.label_zapfen_befund.hide()
        spalte.addWidget(self.label_zapfen_befund)
        self.knopf_zapfen_entfernen = gefahr_knopf(tx("einsatz.zapfen.entfernen"))
        self.knopf_zapfen_entfernen.setToolTip(tx("einsatz.zapfen.entfernen_tipp"))
        self.knopf_zapfen_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        spalte.addWidget(self.knopf_zapfen_entfernen)
        return spalte

    def _zapfenfelder_fuellen(self) -> None:
        i = self.zapfen_gewaehlt
        if i is None:
            return
        self.label_zapfen.setText(tx("einsatz.zapfen.titel", nummer=i + 1))
        self.label_zapfen_info.setText(tx("einsatz.zapfen.info",
                                          bohrung=zahl(2 * em.bohrung_radius(self.einsatz), 2)))
        befunde = [b.text for b in self.befunde if b.art in ZAPFEN_ARTEN and b.zapfen_index == i]
        self.label_zapfen_befund.setText("\n".join(befunde))
        self.label_zapfen_befund.setVisible(bool(befunde))

    def _fasenbereich(self) -> QVBoxLayout:
        """Fase je Öffnung (S24): Klick auf die Kante wählt die Öffnung, Strg mehrere."""
        spalte = QVBoxLayout()
        spalte.setSpacing(10)
        self.label_oeffnung = KurzLabel(tx("einsatz.fasenbereich.keine_oeffnung_gewaehlt"))
        self.label_oeffnung.setToolTip(tx("einsatz.fasenbereich.kante_tasche_mulde_form_tipp"))
        spalte.addLayout(self._kopfzeile(self.label_oeffnung, tx("einsatz.fasenbereich.oeffnung")))
        r = self._raster()
        self.feld_oeffnung_fase = self._zahlfeld(tx("einsatz.fasenbereich.fase_oeffnung"), 0.0, FASE_MAX_MM, 0.1)
        self.feld_oeffnung_fase.setToolTip(tx("einsatz.fasenbereich.z45grad_fase_ganzen_oberkante_tipp"))
        self.feld_oeffnung_fase.valueChanged.connect(
            lambda v: None if self._sperre else self.oeffnung_fase_setzen(float(v)))
        self.knopf_oeffnung_standard = QPushButton(tx("einsatz.fasenbereich.standard"))
        self.knopf_oeffnung_standard.setToolTip(tx("einsatz.fasenbereich.eigene_fase_verwerfen_wieder_tipp"))
        self.knopf_oeffnung_standard.clicked.connect(lambda: self.aktion_fase_standard.trigger())
        self._zeile(r, 0, tx("einsatz.fasenbereich.fase"), self.feld_oeffnung_fase, self.knopf_oeffnung_standard)
        spalte.addLayout(r)
        return spalte

    def _muldenbereich(self) -> QVBoxLayout:
        """Werte der gewählten Griffmulde (S25); gesetzt wird sie mit „Griffmulde“ in der Zeichenleiste."""
        spalte = QVBoxLayout()
        spalte.setSpacing(10)
        self.label_mulde = KurzLabel(tx("einsatz.muldenbereich.keine_griffmulde_gewaehlt"))
        spalte.addLayout(self._kopfzeile(self.label_mulde, tx("einsatz.muldenbereich.griffmulde")))
        r = self._raster()
        self.feld_mulde_breite = self._zahlfeld(tx("einsatz.muldenbereich.breite_griffmulde"), MULDE_BREITE_MIN_MM,
                                                MULDE_BREITE_MAX_MM, 1.0)
        self.feld_mulde_breite.valueChanged.connect(lambda v: self._mulde_feld("breite_mm", float(v)))
        self._zeile(r, 0, tx("einsatz.muldenbereich.breite"), self.feld_mulde_breite)
        self.feld_mulde_laenge = self._zahlfeld(tx("einsatz.muldenbereich.laenge_griffmulde"), 0.0, MULDE_LAENGE_MAX_MM,
                                                1.0, stellen=0)
        self.feld_mulde_laenge.setToolTip(tx("einsatz.muldenbereich.laenge_achse_mitte_bleibt_tipp"))
        self.feld_mulde_laenge.valueChanged.connect(lambda v: self._mulde_achsfeld(laenge=float(v)))
        self._zeile(r, 1, tx("einsatz.muldenbereich.laenge"), self.feld_mulde_laenge)
        self.feld_mulde_winkel = self._zahlfeld(tx("einsatz.muldenbereich.winkel_griffmulde"), 0.0, 179.0, 1.0,
                                                stellen=0, suffix="°")
        self.feld_mulde_winkel.setWrapping(True)
        self.feld_mulde_winkel.setToolTip(tx("einsatz.muldenbereich.richtung_achse_bin_0grad_tipp"))
        self.feld_mulde_winkel.valueChanged.connect(lambda v: self._mulde_achsfeld(winkel=float(v)))
        self._zeile(r, 2, tx("einsatz.muldenbereich.winkel"), self.feld_mulde_winkel)
        self.feld_mulde_tiefe = self._zahlfeld(tx("einsatz.muldenbereich.tiefe_griffmulde"), 0.0, 200.0, 0.5,
                                               sonder=tx("einsatz.muldenbereich.tasche"))
        self.feld_mulde_tiefe.setToolTip(tx("einsatz.muldenbereich.tasche_taschentiefe_werkzeugs_frei_tipp"))
        self.feld_mulde_tiefe.valueChanged.connect(lambda v: self._mulde_feld("tiefe_mm", None if v == 0 else float(v)))
        self.knopf_mulde_tiefe = QPushButton(tx("einsatz.muldenbereich.zuruecksetzen"))
        self.knopf_mulde_tiefe.setToolTip(tx("einsatz.muldenbereich.eigene_tiefe_verwerfen_wieder_tipp"))
        self.knopf_mulde_tiefe.clicked.connect(lambda: self.aktion_mulde_tiefe.trigger())
        # Zurücksetzen unter dem Feld: daneben reichten die 380 px nicht für „wie Tasche“ (Block 123)
        # Tiefe samt Zurücksetzen und Rundung nur im Expertenmodus (Block 144)
        self._zeile_experte(r, 3, tx("einsatz.muldenbereich.tiefe"), self.feld_mulde_tiefe)
        self.zeile_mulde_tiefe_zurueck = huelle(self.knopf_mulde_tiefe, ausrichtung=Qt.AlignLeft)
        r.addWidget(self.zeile_mulde_tiefe_zurueck, 4, 1)
        nur_experte(self.zeile_mulde_tiefe_zurueck)
        self.feld_mulde_rundung = self._zahlfeld(tx("einsatz.muldenbereich.rundung_griffmulde"), 0.0,
                                                 em.MULDE_RUNDUNG_MAX_MM, 0.5)
        self.feld_mulde_rundung.setToolTip(tx("einsatz.muldenbereich.radius_senkrechten_kanten_wo_tipp"))
        self.feld_mulde_rundung.valueChanged.connect(lambda v: self._mulde_feld("rundung_mm", float(v)))
        self._zeile_experte(r, 5, tx("einsatz.muldenbereich.rundung"), self.feld_mulde_rundung)
        spalte.addLayout(r)
        self.label_mulde_info = QLabel("")
        self.label_mulde_info.setProperty("rolle", "hell")
        self.label_mulde_info.setWordWrap(True)
        spalte.addWidget(self.label_mulde_info)
        self.knopf_mulde_entfernen = gefahr_knopf(tx("einsatz.muldenbereich.griffmulde_entfernen"))
        self.knopf_mulde_entfernen.setToolTip(tx("einsatz.muldenbereich.gewaehlte_griffmulde_entfernen_entf_tipp"))
        self.knopf_mulde_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        spalte.addWidget(self.knopf_mulde_entfernen)
        self.mulden_felder = [self.feld_mulde_breite, self.feld_mulde_laenge, self.feld_mulde_winkel,
                              self.feld_mulde_tiefe, self.knopf_mulde_tiefe,
                              self.feld_mulde_rundung, self.knopf_mulde_entfernen]
        return spalte

    def _formbereich(self) -> QVBoxLayout:
        """Werte der gewählten Form (S37, S26); aufgezogen wird sie mit Kreis, Rechteck, Langloch und Sechskant in
        der Zeichenleiste, ein Raster mit „Raster …“."""
        spalte = QVBoxLayout()
        spalte.setSpacing(10)
        self.label_form = KurzLabel(tx("einsatz.formbereich.keine_form_gewaehlt"))
        spalte.addLayout(self._kopfzeile(self.label_form, tx("einsatz.formbereich.form")))
        r = self._raster()
        self.feld_form_breite = self._zahlfeld(tx("einsatz.formbereich.breite_form"), em.FORM_MIN_MM, FORM_MAX_MM, 0.5)
        self.feld_form_breite.valueChanged.connect(lambda v: self._form_feld("breite_mm", float(v)))
        self.feld_form_laenge = self._zahlfeld(tx("einsatz.formbereich.laenge_form"), em.FORM_MIN_MM, FORM_MAX_MM, 0.5)
        self.feld_form_laenge.valueChanged.connect(lambda v: self._form_feld("laenge_mm", float(v)))
        # Breite und Länge in eigenen Zeilen, „Seiten gleich“ darunter, der Radius allein: in einer Zeile waren die
        # Felder 94 statt 113 px breit, der Radius neben dem Kästchen 97 statt 108 (Block 132 Spur C)
        self.label_form_masse = QLabel(tx("einsatz.formbereich.breite"))
        self.label_form_masse.setObjectName("feldlabel")
        self._zeile(r, 0, self.label_form_masse, self.feld_form_breite)
        # bei Kreis und Sechskant (ein Maß) samt Beschriftung ausgeblendet, siehe _formfelder_fuellen
        self.label_form_laenge = self._zeile(r, 1, tx("einsatz.formbereich.laenge"), self.feld_form_laenge)
        self.feld_form_radius = self._zahlfeld(tx("einsatz.formbereich.eckenradius_form"), 0.0, FORM_MAX_MM / 2, 0.5)
        self.feld_form_radius.setToolTip(tx("einsatz.formbereich.radius_ecken_hoechstens_halbe_tipp"))
        self.feld_form_radius.valueChanged.connect(lambda v: self._form_feld("eckenradius_mm", float(v)))
        self.schalter_form_gleich = QCheckBox(tx("einsatz.formbereich.seiten_gleich"))
        self.schalter_form_gleich.setToolTip(tx("einsatz.formbereich.quadrat_laenge_folgt_breite_tipp"))
        self.schalter_form_gleich.toggled.connect(lambda an: self._form_feld("seiten_gleich", bool(an)))
        # Seiten gleich, Ecken, Höhe relativ und Farbiger Boden nur im Expertenmodus (Block 144)
        self.zeile_form_gleich = huelle(self.schalter_form_gleich, ausrichtung=Qt.AlignLeft)
        r.addWidget(self.zeile_form_gleich, 2, 1)
        nur_experte(self.zeile_form_gleich)
        self._zeile_experte(r, 3, tx("einsatz.formbereich.ecken"), self.feld_form_radius)
        self.feld_form_drehung = self._zahlfeld(tx("einsatz.formbereich.drehung_form"), 0.0, 359.9, 1.0, suffix="°")
        self.feld_form_drehung.setWrapping(True)
        self.feld_form_drehung.setToolTip(tx("einsatz.formbereich.drehung_bin_gegen_uhrzeigersinn_tipp"))
        self.feld_form_drehung.valueChanged.connect(lambda v: self._form_feld("drehung_grad", float(v)))
        self._zeile(r, 4, tx("einsatz.formbereich.drehung"), self.feld_form_drehung)
        self.feld_form_hoehe = self._zahlfeld(tx("einsatz.formbereich.hoehe_form"), -200.0, 200.0, 0.5)
        self.feld_form_hoehe.setToolTip(tx("einsatz.hoehe_tipp"))
        self.feld_form_hoehe.valueChanged.connect(lambda v: self._form_hoehe_feld(float(v)))
        self.label_form_hoehe = QLabel(tx("einsatz.formbereich.hoehe_relativ"))
        self.label_form_hoehe.setObjectName("feldlabel")
        self._zeile_experte(r, 5, self.label_form_hoehe, self.feld_form_hoehe)
        # Farbiger Boden (S27b, Block 129): gilt für alle gewählten Formen, gemischt zeigt es den Zwischenzustand
        self.schalter_form_farbig = QCheckBox(tx("einsatz.formbereich.farbiger_boden"))
        self.schalter_form_farbig.setAccessibleName(tx("einsatz.formbereich.farbiger_boden"))
        self.schalter_form_farbig.clicked.connect(lambda _an: self._form_farbig_geklickt())
        self._zeile_experte(r, 6, self.schalter_form_farbig)
        # Scoop am Rechteck (Block 140): Wand und Radius wie auf der Seite „Fach“, Hinweise in den Befunden darunter
        self.auswahl_form_scoop = QComboBox()
        self.auswahl_form_scoop.setAccessibleName(tx("einsatz.scoop.scoop"))
        self.auswahl_form_scoop.addItem(tx("einsatz.scoop.kein"), None)
        for wand in fc.SCOOP_WAENDE:
            self.auswahl_form_scoop.addItem(tx(f"befunde.seite.{wand}"), wand)
        self.auswahl_form_scoop.setToolTip(tx("einsatz.scoop.form_wand_tipp"))
        self.auswahl_form_scoop.currentIndexChanged.connect(
            lambda _i: None if self._sperre else self._form_scoop_feld_geaendert())
        self.feld_form_scoop_radius = self._zahlfeld(tx("einsatz.scoop.radius"), fc.SCOOP_MIN_MM, fc.SCOOP_MAX_MM,
                                                     0.5)
        self.feld_form_scoop_radius.setToolTip(tx("einsatz.scoop.form_radius_tipp"))
        self.feld_form_scoop_radius.valueChanged.connect(
            lambda _v: None if self._sperre else self._form_scoop_feld_geaendert())
        # Wand und Radius in eigenen Zeilen: nebeneinander waren beide Felder zu schmal (Breitentest)
        self.label_form_scoop = self._zeile(r, 7, tx("einsatz.scoop.scoop"), self.auswahl_form_scoop)
        self.label_form_scoop_radius = self._zeile(r, 8, tx("einsatz.scoop.radius"), self.feld_form_scoop_radius)
        spalte.addLayout(r)
        self.label_form_info = QLabel("")
        self.label_form_info.setProperty("rolle", "hell")
        self.label_form_info.setWordWrap(True)
        spalte.addWidget(self.label_form_info)
        self.knopf_form_entfernen = gefahr_knopf(tx("einsatz.formbereich.form_entfernen"))
        self.knopf_form_entfernen.setToolTip(tx("einsatz.formbereich.gewaehlte_form_entfernen_entf_tipp"))
        self.knopf_form_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        spalte.addWidget(self.knopf_form_entfernen)
        self.form_felder = [self.feld_form_breite, self.feld_form_laenge, self.feld_form_radius,
                            self.schalter_form_gleich, self.feld_form_drehung, self.feld_form_hoehe,
                            self.knopf_form_entfernen]
        return spalte

    def _zonenbereich(self) -> QVBoxLayout:
        """Gewählte Schnittlinie oder Zone (S36); gezeichnet wird mit „Schnitt“ in der Zeichenleiste."""
        spalte = QVBoxLayout()
        spalte.setSpacing(10)
        self.label_zone = KurzLabel(tx("einsatz.zonenbereich.keine_zone_gewaehlt"))
        self.chip_zone = chip(tx("einsatz.zonenbereich.zone"))
        zeile = QHBoxLayout()
        zeile.setSpacing(10)
        self._auswahlname(self.label_zone)
        zeile.addWidget(self.label_zone, 1)
        zeile.addWidget(self.chip_zone)
        spalte.addLayout(zeile)
        r = self._raster()
        self.feld_zone_hoehe = self._zahlfeld(tx("einsatz.zonenbereich.hoehe_zone"), -200.0, 200.0, 0.5)
        self.feld_zone_hoehe.setToolTip(tx("einsatz.hoehe_tipp_zone"))
        self.feld_zone_hoehe.valueChanged.connect(lambda v: self._zone_hoehe_feld(float(v)))
        self._zeile(r, 0, tx("einsatz.zonenbereich.hoehe_relativ"), self.feld_zone_hoehe)
        spalte.addLayout(r)
        self.label_zone_info = QLabel("")
        self.label_zone_info.setProperty("rolle", "hell")
        self.label_zone_info.setWordWrap(True)
        spalte.addWidget(self.label_zone_info)
        knoepfe = QHBoxLayout()
        knoepfe.setSpacing(8)
        self.knopf_zone_entfernen = gefahr_knopf(tx("einsatz.zonenbereich.zone_entfernen"))
        self.knopf_zone_entfernen.setToolTip(tx("einsatz.zonenbereich.gewaehlte_zone_entfernen_teil_tipp"))
        self.knopf_zone_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        self.knopf_linie_entfernen = gefahr_knopf(tx("einsatz.zonenbereich.linie_entfernen"))
        self.knopf_linie_entfernen.setToolTip(tx("einsatz.zonenbereich.gewaehlte_schnittlinie_entfernen_entf_tipp"))
        self.knopf_linie_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        knoepfe.addWidget(self.knopf_zone_entfernen, 1)
        knoepfe.addWidget(self.knopf_linie_entfernen, 1)
        spalte.addLayout(knoepfe)
        self.zonen_felder = [self.feld_zone_hoehe, self.knopf_zone_entfernen]
        return spalte

    def _textbereich(self) -> QWidget:
        """Werte des gewählten Texts (S27a); gesetzt wird er mit „Text“ in der Zeichenleiste."""
        self.text_panel = QWidget()
        text_spalte = QVBoxLayout(self.text_panel)
        text_spalte.setContentsMargins(0, 0, 0, 0)
        text_spalte.setSpacing(10)
        self.label_text = KurzLabel(tx("einsatz.textbereich.kein_text_gewaehlt"))
        text_spalte.addLayout(self._kopfzeile(self.label_text, tx("einsatz.textbereich.text")))
        r = self._raster()
        self.feld_text = TextFeld()
        self.feld_text.setAccessibleName(tx("einsatz.textbereich.inhalt_texts"))
        self.feld_text.setToolTip(tx("einsatz.textbereich.hoechstens_zwei_zeilen_uebernommen_tipp"))
        self.feld_text.fertig.connect(lambda: self._text_feld("text", self.feld_text.toPlainText()))
        self._zeile(r, 0, tx("einsatz.textbereich.text"), self.feld_text)
        self.feld_text_hoehe = self._zahlfeld(tx("einsatz.textbereich.grossbuchstabenhoehe"), em.TEXT_HOEHE_MIN_MM,
                                              em.TEXT_HOEHE_MAX_MM, 0.5)
        self.feld_text_hoehe.setToolTip(tx("einsatz.textbereich.hoehe_grossbuchstaben_4_bis_tipp"))
        self.feld_text_hoehe.valueChanged.connect(lambda v: self._text_feld("hoehe_mm", float(v)))
        self._zeile(r, 1, tx("einsatz.textbereich.groesse"), self.feld_text_hoehe)
        self.feld_text_drehung = self._zahlfeld(tx("einsatz.textbereich.drehung_texts"), 0.0, 359.0, TEXT_RASTER_GRAD,
                                                stellen=0,
                                                suffix="°")
        self.feld_text_drehung.setWrapping(True)
        self.feld_text_drehung.setToolTip(tx("einsatz.textbereich.drehung_bin_gegen_uhrzeigersinn_tipp"))
        self.feld_text_drehung.valueChanged.connect(lambda v: self._text_feld("drehung_grad", float(v)))
        self._zeile(r, 2, tx("einsatz.textbereich.drehung"), self.feld_text_drehung)
        self.auswahl_text_schrift = SchriftAuswahl()                     # Systemschriften (Block 105)
        self.auswahl_text_schrift.gewaehlt.connect(lambda name: self._text_feld("schriftart", name))
        self._zeile(r, 3, tx("einsatz.textbereich.schrift"), self.auswahl_text_schrift)
        text_spalte.addLayout(r)
        self.label_text_ebene = QLabel("")
        self.label_text_ebene.setProperty("rolle", "hell")
        self.label_text_ebene.setWordWrap(True)
        text_spalte.addWidget(self.label_text_ebene)
        text_spalte.addWidget(self._schriftverweis())
        self.knopf_text_entfernen = gefahr_knopf(tx("einsatz.textbereich.text_entfernen"))
        self.knopf_text_entfernen.setToolTip(tx("einsatz.textbereich.gewaehlten_text_entfernen_entf_tipp"))
        self.knopf_text_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        text_spalte.addWidget(self.knopf_text_entfernen)
        self.text_felder = [self.feld_text, self.feld_text_hoehe, self.feld_text_drehung, self.auswahl_text_schrift,
                            self.knopf_text_entfernen]
        return self.text_panel

    def _schriftverweis(self) -> QPushButton:
        """Knopf auf den Seiten Text und Code: Ausführung, Tiefe und Höhe gelten für den ganzen Einsatz und stehen
        im Reiter „Einsatz“, Gruppe Beschriftung; der Knopf springt dorthin."""
        k = QPushButton(tx("einsatz.schriftverweis.ausfuehrung_schrift"))
        k.setProperty("rolle", "link")
        k.setToolTip(tx("einsatz.schriftverweis.ausfuehrung_vertieft_zweifarbig_gefuellt_tipp"))
        k.clicked.connect(self._zur_schrift)
        return k

    def _zur_schrift(self) -> None:
        self._reiter_zeigen(0)
        g = self.gruppen["beschriftung"]
        g.setAufgeklappt(True, merken=False)
        self.inspektor.scroll.ensureWidgetVisible(g)

    def _schriftbereich(self) -> QWidget:
        """Ausführung von Schrift und Code für den ganzen Einsatz (S27, Block 70): vertieft, zweifarbig gefüllt oder
        erhaben, mit Tiefe oder Höhe. Gilt für alle Texte und Codes, sichtbar unabhängig von der Auswahl."""
        self.schrift_panel = QWidget()
        r = QGridLayout(self.schrift_panel)
        r.setContentsMargins(0, 0, 0, 0)
        r.setHorizontalSpacing(12)
        r.setVerticalSpacing(8)
        r.setColumnStretch(1, 1)
        self.auswahl_schrift = QComboBox()
        self.auswahl_schrift.setAccessibleName(tx("einsatz.schriftbereich.ausfuehrung_schrift"))
        self.auswahl_schrift.addItem(tx("einsatz.schriftbereich.vertieft"), em.SCHRIFT_VERTIEFT)
        self.auswahl_schrift.addItem(tx("einsatz.schriftbereich.zweifarbig_gefuellt_buendig"), em.SCHRIFT_ZWEIFARBIG)
        self.auswahl_schrift.addItem(tx("einsatz.schriftbereich.erhaben"), em.SCHRIFT_ERHABEN)
        self.auswahl_schrift.setToolTip(tx("einsatz.schriftbereich.gilt_alle_texte_codes_tipp"))
        self.auswahl_schrift.activated.connect(
            lambda _i: self._feld("schrift", str(self.auswahl_schrift.currentData())))
        self._zeile(r, 0, tx("einsatz.schriftbereich.ausfuehrung"), self.auswahl_schrift)
        self.feld_schrift_tiefe = self._zahlfeld(tx("einsatz.schriftbereich.tiefe_schrift"), em.SCHRIFT_TIEFE_MIN_MM,
                                                 em.SCHRIFT_TIEFE_MAX_MM, 0.1)
        self.feld_schrift_tiefe.setToolTip(tx("einsatz.schriftbereich.tiefe_vertiefung_fuellung_0_tipp"))
        self.feld_schrift_tiefe.valueChanged.connect(lambda v: self._feld("schrift_tiefe_mm", float(v)))
        self.feld_schrift_hoehe = self._zahlfeld(tx("einsatz.schriftbereich.hoehe_schrift"), em.SCHRIFT_HOEHE_MIN_MM,
                                                 em.SCHRIFT_HOEHE_MAX_MM, 0.1)
        self.feld_schrift_hoehe.setToolTip(tx("einsatz.schriftbereich.hoehe_erhabenen_schrift_0_tipp"))
        self.feld_schrift_hoehe.valueChanged.connect(lambda v: self._feld("schrift_hoehe_mm", float(v)))
        self.schalter_schrift_farbig = QCheckBox(tx("einsatz.schriftbereich.zweiter_farbe"))
        self.schalter_schrift_farbig.setAccessibleName(tx("einsatz.schriftbereich.erhabene_schrift_zweiter_farbe"))
        self.schalter_schrift_farbig.setToolTip(tx("einsatz.schriftbereich.erhabene_schrift_codes_eigener_tipp"))
        self.schalter_schrift_farbig.toggled.connect(lambda an: self._feld("schrift_farbig", bool(an)))
        # Label separat (S101, Block 131): für alle Texte und Codes, unabhängig von Ausführung und Farbboden
        self.schalter_label_separat = QCheckBox(tx("einsatz.schriftbereich.label_separat"))
        self.schalter_label_separat.setAccessibleName(tx("einsatz.schriftbereich.label_separat_zugang"))
        self.schalter_label_separat.setToolTip(tx("einsatz.schriftbereich.label_separat_tipp"))
        self.schalter_label_separat.toggled.connect(lambda an: self._feld("label_separat", bool(an)))
        self.label_schrift_mass = QLabel(tx("einsatz.schriftbereich.tiefe"))
        self.label_schrift_mass.setProperty("rolle", "hell")
        r.addWidget(self.label_schrift_mass, 1, 0)
        box = QHBoxLayout()
        box.setSpacing(6)
        box.addWidget(self.feld_schrift_tiefe, 1)
        box.addWidget(self.feld_schrift_hoehe, 1)
        box.addWidget(self.schalter_schrift_farbig, 0)
        r.addLayout(box, 1, 1)
        r.addWidget(self.schalter_label_separat, 2, 1)
        self.label_schrift_hinweis = QLabel("")
        self.label_schrift_hinweis.setProperty("rolle", "warnung")
        self.label_schrift_hinweis.setWordWrap(True)
        self.label_schrift_hinweis.setAccessibleName(tx("einsatz.schriftbereich.hinweis_schrift"))
        self.label_schrift_hinweis.hide()
        r.addWidget(self.label_schrift_hinweis, 3, 0, 1, 2)
        return self.schrift_panel

    def _schriftfelder_fuellen(self) -> None:
        """Ausführung, Tiefe oder Höhe und Hinweise zur begrenzten Tiefe. Läuft unter `_sperre`."""
        e = self.einsatz
        self.auswahl_schrift.setCurrentIndex(max(0, self.auswahl_schrift.findData(e.schrift)))
        self.feld_schrift_tiefe.setValue(e.schrift_tiefe_mm)
        self.feld_schrift_hoehe.setValue(e.schrift_hoehe_mm)
        self.schalter_schrift_farbig.setChecked(e.schrift_farbig)
        self.schalter_label_separat.setChecked(e.label_separat)
        self.feld_schrift_tiefe.setVisible(not e.erhaben)
        self.feld_schrift_hoehe.setVisible(e.erhaben)
        self.schalter_schrift_farbig.setVisible(e.erhaben)
        self.label_schrift_mass.setText(tx("einsatz.schriftfelder_fuellen.hoehe") if e.erhaben else tx("einsatz.schriftfelder_fuellen.tiefe"))
        einfarbig = not self.drucker.zweifarbig
        modell = self.auswahl_schrift.model()
        gefuellt = modell.item(self.auswahl_schrift.findData(em.SCHRIFT_ZWEIFARBIG))
        # bei „Einlage separat“ frei (Block 135, Peter): die Schrift im farbigen Boden kommt zweifarbig in die
        # Einlage, die auf einem mehrfarbigen Drucker laufen kann; der Hinweis steht in den Befunden
        # nur, wenn Schrift überhaupt in eine Einlage kommen kann (wie `em.schrift_im_farbboden`)
        in_einlage = e.boden_einlage and not e.label_separat     # seit Block 136 auch im Bin mit Fächern
        gefuellt.setEnabled(not einfarbig or e.schrift == em.SCHRIFT_ZWEIFARBIG or in_einlage)
        tipp = ""
        if einfarbig:
            tipp = tx("einsatz.schriftfelder_fuellen.druckt_einfarbig_gefuellt_einlage_tipp" if in_einlage
                      else "einsatz.schriftfelder_fuellen.druckt_einfarbig_gefuellte_schrift_tipp",
                      name=self.drucker.anzeige)
        gefuellt.setToolTip(tipp)
        hinweise = [b.text for b in self.befunde if b.art == "schrift_tiefe"]
        hinweise += drucker_hinweise(e, self.drucker, self.bib)
        self.label_schrift_hinweis.setText("\n".join(hinweise))
        self.label_schrift_hinweis.setVisible(bool(hinweise))
        self.farben.schrift_fuellen()               # Gruppe „Farben“ (Block 140)

    def _codebereich(self) -> QWidget:
        """Eigenschaften des gewählten Data-Matrix-Codes (S27d, S27e): Felder, Kantenlänge, Drehung, Module."""
        self.code_panel = QWidget()
        spalte = QVBoxLayout(self.code_panel)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        r = QGridLayout()
        r.setHorizontalSpacing(12)
        r.setVerticalSpacing(8)
        r.setColumnStretch(1, 1)
        self.label_code = KurzLabel(tx("einsatz.codebereich.code"))
        r.addLayout(self._kopfzeile(self.label_code, tx("einsatz.codebereich.code")), 0, 0, 1, 2)
        felder = QGridLayout()
        felder.setHorizontalSpacing(12)
        felder.setVerticalSpacing(4)
        self.code_kaestchen: dict[str, QCheckBox] = {}
        for i, f in enumerate(em.CODE_FELDER):
            k = QCheckBox(em.code_feld_namen()[f])
            k.setAccessibleName(tx("einsatz.codebereich.feld_code", feld=em.code_feld_namen()[f]))
            k.toggled.connect(lambda an, f=f: self._code_feld(f, bool(an)))
            felder.addWidget(k, i // 2, i % 2)
            self.code_kaestchen[f] = k
        inhalt = QLabel(tx("einsatz.codebereich.inhalt"))
        inhalt.setProperty("rolle", "hell")
        r.addWidget(inhalt, 1, 0, Qt.AlignTop)
        r.addLayout(felder, 1, 1)
        self.feld_code_kante = self._zahlfeld(tx("einsatz.codebereich.kantenlaenge_codes"), em.CODE_KANTE_MIN_MM,
                                              em.CODE_KANTE_MAX_MM,
                                              CODE_SCHRITT_MM)
        self.feld_code_kante.setToolTip(tx("einsatz.codebereich.kantenlaenge_ohne_ruhezone_ruhezone_tipp"))
        self.feld_code_kante.valueChanged.connect(lambda v: self._text_feld("kante_mm", float(v)))
        self.kaestchen_code_auto = QCheckBox(tx("einsatz.automatisch"))
        self.kaestchen_code_auto.setAccessibleName(tx("einsatz.codebereich.kante_codes_automatisch"))
        self.kaestchen_code_auto.setToolTip(tx("einsatz.codebereich.kleinste_kante_modul_mindestmodul_tipp"))
        self.kaestchen_code_auto.toggled.connect(lambda an: self._text_feld("kante_auto", bool(an)))
        self._zeile(r, 2, tx("einsatz.codebereich.kante"), self.feld_code_kante, self.kaestchen_code_auto)
        self.feld_code_drehung = self._zahlfeld(tx("einsatz.codebereich.drehung_codes"), 0.0, 359.0, TEXT_RASTER_GRAD,
                                                stellen=0,
                                                suffix="°")
        self.feld_code_drehung.setWrapping(True)
        self.feld_code_drehung.setToolTip(tx("einsatz.codebereich.drehung_bin_gegen_uhrzeigersinn_tipp"))
        self.feld_code_drehung.valueChanged.connect(lambda v: self._text_feld("drehung_grad", float(v)))
        self._zeile(r, 3, tx("einsatz.codebereich.drehung"), self.feld_code_drehung)
        self.label_code_status = QLabel("")
        self.label_code_status.setProperty("rolle", "wert")
        r.addWidget(self.label_code_status, 4, 0, 1, 2)
        self.label_code_info = QLabel("")
        self.label_code_info.setProperty("rolle", "hell")
        self.label_code_info.setWordWrap(True)
        r.addWidget(self.label_code_info, 5, 0, 1, 2)
        spalte.addLayout(r)
        spalte.addWidget(self._schriftverweis())
        self.knopf_code_entfernen = gefahr_knopf(tx("einsatz.codebereich.code_entfernen"))
        self.knopf_code_entfernen.setToolTip(tx("einsatz.codebereich.gewaehlten_code_entfernen_entf_tipp"))
        self.knopf_code_entfernen.clicked.connect(lambda: self.aktion_entfernen.trigger())
        spalte.addWidget(self.knopf_code_entfernen)
        self.code_panel.hide()
        return self.code_panel

    def _beschriftungsmodus(self, art: str) -> None:
        """T und D: das Werkzeug ein- oder ausschalten; vom anderen wechselt es herüber."""
        v = self.draufsicht
        v.text_modus_setzen(not (v.text_modus and v.text_art == art), art)

    def _formmodus_umschalten(self, art: str) -> None:
        self.draufsicht.form_modus_setzen(None if self.draufsicht.form_modus == art else art)

    def _aktionen(self) -> None:
        """Tastenkürzel nur in Draufsicht und Werkzeugliste, damit Entf in Eingabefeldern weiter löscht."""
        def aktion(text: str, taste, wirkung) -> QAction:
            a = QAction(text, self)
            a.setShortcut(QKeySequence(taste))
            a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
            a.triggered.connect(lambda _=False: wirkung())
            self.draufsicht.addAction(a)
            self.tabelle.addAction(a)
            return a
        self.aktion_entfernen = aktion(tx("einsatz.aktionen.entfernen"), QKeySequence.Delete,
                                       lambda: self.auswahl_entfernen() if self._mehrfach_aktiv() else
                                       self.zapfen_entfernen() if self.zapfen_gewaehlt is not None else
                                       self.wand_entfernen() if self.wand_gewaehlt else
                                       self.text_entfernen() if self.text_gewaehlt else
                                       self.mulde_entfernen() if self.mulde_gewaehlt else
                                       self.form_entfernen() if self.form_gewaehlt else
                                       self.linie_entfernen() if self.linie_gewaehlt else
                                       self.zone_entfernen() if self.zone_gewaehlt else self.entfernen())
        self.aktion_linie = aktion(tx("einsatz.aktionen.schnittlinie_zeichnen"), LINIE_TASTE,
                                   lambda: self.draufsicht.linien_modus_setzen(not self.draufsicht.linien_modus))
        self.aktion_text = aktion(tx("einsatz.aktionen.text_setzen"), TEXT_TASTE,
                                  lambda: self._beschriftungsmodus(em.BESCHRIFTUNG_TEXT))
        self.aktion_code = aktion(tx("einsatz.aktionen.data_matrix_code_setzen"), CODE_TASTE,
                                  lambda: self._beschriftungsmodus(em.BESCHRIFTUNG_CODE))
        self.aktion_mulde = aktion(tx("einsatz.aktionen.griffmulde_setzen"), "G",
                                   lambda: self.draufsicht.mulden_modus_setzen(not self.draufsicht.mulden_modus))
        self.aktion_kreis = aktion(tx("einsatz.aktionen.kreis_aufziehen"), FORM_TASTEN[em.FORM_KREIS],
                                   lambda: self._formmodus_umschalten(em.FORM_KREIS))
        self.aktion_rechteck = aktion(tx("einsatz.aktionen.rechteck_aufziehen"), FORM_TASTEN[em.FORM_RECHTECK],
                                      lambda: self._formmodus_umschalten(em.FORM_RECHTECK))
        self.aktion_langloch = aktion(tx("einsatz.aktionen.langloch_aufziehen"), FORM_TASTEN[em.FORM_LANGLOCH],
                                      lambda: self._formmodus_umschalten(em.FORM_LANGLOCH))
        self.aktion_sechskant = aktion(tx("einsatz.aktionen.sechskant_aufziehen"), FORM_TASTEN[em.FORM_SECHSKANT],
                                       lambda: self._formmodus_umschalten(em.FORM_SECHSKANT))
        # Zapfen (Block 131): Werkzeug mit Z, nur bei „als Einlage“ frei (`_zapfen_sichtbar`)
        self.aktion_zapfen = aktion(tx("einsatz.aktionen.zapfen_setzen"), ZAPFEN_TASTE,
                                    lambda: self.draufsicht.zapfen_modus_setzen(not self.draufsicht.zapfen_modus))
        self.aktion_duplizieren = aktion(tx("einsatz.aktionen.duplizieren"), "Ctrl+D",
                                         lambda: self.auswahl_duplizieren() if self._mehrfach_aktiv() else
                                         self.duplizieren())
        # Strg+A (Block 141): alle Werkzeuge, freien Griffmulden, Formen, Texte, Codes und Zapfen
        self.aktion_alle = aktion(tx("einsatz.mehrfach.alle"), QKeySequence.SelectAll, self.alles_waehlen)
        # Gruppen (Block 141 Spur B): Strg+G, Strg+Umschalt+G
        self.aktion_gruppieren = aktion(tx("einsatz.gruppe.gruppieren"), "Ctrl+G", self.gruppieren)
        self.aktion_gruppe_aufloesen = aktion(tx("einsatz.gruppe.aufloesen"), "Ctrl+Shift+G", self.gruppe_aufloesen)
        self.aktion_links = aktion(tx("einsatz.aktionen.drehen_90grad_links"), "R", lambda: self.drehen(90.0))
        self.aktion_rechts = aktion(tx("einsatz.aktionen.drehen_90grad_rechts"), "Shift+R", lambda: self.drehen(-90.0))
        self.aktion_spiegeln = aktion(tx("einsatz.aktionen.spiegeln"), "S", lambda: self.spiegeln())
        self.aktion_bilder = aktion(tx("einsatz.aktionen.fotos_zeigen"), "B",
                                    lambda: self.bilder_zeigen(not self.bilder_an))
        self.aktion_speichern = QAction(tx("einsatz.aktionen.speichern"), self)
        self.aktion_speichern.setShortcut(QKeySequence.Save)
        self.aktion_speichern.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.aktion_speichern.triggered.connect(lambda _=False: self.speichern())
        self.addAction(self.aktion_speichern)
        self.aktion_drucken = QAction(tx("einsatz.aktionen.drucken"), self)                  # S79
        self.aktion_drucken.setShortcut(QKeySequence(DRUCKEN_TASTE))
        self.aktion_drucken.setShortcutContext(Qt.WidgetWithChildrenShortcut)
        self.aktion_drucken.triggered.connect(lambda _=False: self.drucken())
        self.addAction(self.aktion_drucken)
        # Aktionen der Knöpfe und des Rechtsklickmenüs ohne eigenes Kürzel (S88)
        self.aktion_auf_standard = km.aktion(self, tx("einsatz.aktionen.standard"),
                                             lambda: self.auf_standard(self.gewaehlt),
                                             tipp=tx("einsatz.aktionen.eigene_tiefe_eigenen_offset_tipp"))
        self.aktion_als_standard = km.aktion(self, tx("einsatz.aktionen.standard_werkzeugs_speichern"),
                                             lambda: self.als_standard_speichern(self.gewaehlt))
        self.aktion_stand_uebernehmen = km.aktion(
            self, tx("einsatz.aktionen.stand_bibliothek_uebernehmen"), lambda: self.stand_uebernehmen(self._ziel_ids()),
            tipp=tx("einsatz.aktionen.werkzeug_alter_stand_aktuellen_tipp"))
        self.aktion_fase = km.aktion(self, tx("einsatz.aktionen.fase"), self._fase_bearbeiten,
                                     tipp=tx("einsatz.aktionen.feld_fase_gewaehlten_oeffnungen_tipp"))
        self.aktion_fase_standard = km.aktion(self, tx("einsatz.aktionen.fase_standard"),
                                              lambda: self.oeffnung_fase_setzen(None),
                                              tipp=tx("einsatz.aktionen.eigene_fase_verwerfen_wieder_tipp"))
        self.aktion_mulde_tiefe = km.aktion(
            self, tx("einsatz.aktionen.tiefe_zuruecksetzen"), lambda: self.mulde_setzen(self.mulde_gewaehlt, "tiefe_mm",
                                                                                        None,
                                                                  verschmelzen=False),
            tipp=tx("einsatz.aktionen.eigene_tiefe_griffmulde_verwerfen_tipp"))
        self.aktion_anordnen = km.aktion(self, tx("einsatz.aktionen.anordnen"), lambda: self.anordnen())
        self.aktion_exportieren = km.aktion(self, tx("einsatz.aktionen.exportieren"), lambda: self.exportieren())
        self.aktion_pdf = km.aktion(self, tx("einsatz.aktionen.pdf_1_1"), lambda: self.pdf_exportieren())
        self.aktion_kopie = km.aktion(self, tx("einsatz.aktionen.kopie_exportieren"), lambda: self.kopie_exportieren())
        self.aktion_hinzufuegen = km.aktion(self, tx("einsatz.aktionen.hinzufuegen"), self._hinzufuegen_geklickt,
                                            tipp=tx("einsatz.aktionen.gewaehltes_werkzeug_mitte_bins_tipp"))
        self.aktion_zapfen_auto = km.aktion(self, tx("einsatz.aktionen.zapfen_automatisch"),
                                            lambda: self.zapfen_automatisch(),
                                            tipp=tx("einsatz.aktionen.zapfen_automatisch_tipp"))
        self.aktion_bilder.setCheckable(True)
        # Ausrichten und Verteilen bei mehreren gewählten Werkzeugen (S96, Block 128)
        self.aktionen_ausrichten = {
            art: km.aktion(self, text, lambda art=art: self.ausrichten(art))
            for art, text in (("links", tx("einsatz.aktionen.links_buendig")),
                              ("rechts", tx("einsatz.aktionen.rechts_buendig")),
                              ("oben", tx("einsatz.aktionen.oben_buendig")),
                              ("unten", tx("einsatz.aktionen.unten_buendig")),
                              ("mitte_waagrecht", tx("einsatz.aktionen.mitten_gleiche_hoehe")),
                              ("mitte_senkrecht", tx("einsatz.aktionen.mitten_uebereinander")))}
        self.aktionen_verteilen = {
            achse: km.aktion(self, text, lambda achse=achse: self.verteilen(achse),
                             tipp=tx("einsatz.aktionen.verteilen_tipp"))
            for achse, text in (("x", tx("einsatz.aktionen.waagrecht_verteilen")),
                                ("y", tx("einsatz.aktionen.senkrecht_verteilen")))}
        self.menue_ausrichten = km.Untermenue(self, tx("einsatz.aktionen.ausrichten"),
                                              [*self.aktionen_ausrichten.values(), None,
                                               *self.aktionen_verteilen.values()])
        # Standard-Bin und Fächer (Block 89)
        self.aktion_standardbin = km.aktion(self, tx("einsatz.aktionen.standard_bin"), lambda: self.standardbin_neu(),
                                            tipp=tx("einsatz.aktionen.neuen_bin_gleichen_faechern_tipp"))
        self.aktion_einsatz_standard = km.aktion(self, tx("einsatz.aktionen.einsatz_standard"),
                                                 lambda: self.einsatz_als_standard(),
                                                 tipp=tx("einsatz.aktionen.einsatz_standard_tipp"))
        self.aktion_faecher_gleich = km.aktion(self, tx("einsatz.aktionen.faecher_gleich_teilen"),
                                               lambda: self.faecher_gleich_teilen(),
                                               tipp=tx("einsatz.aktionen.innenraum_neu_x_x_tipp"))
        # „Raster …“ im Rechtsklick eines Fachs (Block 136): mittig im gewählten Fach
        self.aktion_raster = km.aktion(self, tx("einsatz.aktionen.raster"), lambda: self.raster_dialog(),
                                       tipp=tx("einsatz.aktionen.raster_tipp"))
        # Form oder Text füllt ein Fach: das Fach dahinter per Rechtsklick wählen (Block 136)
        self.aktion_fach_dahinter = km.aktion(self, tx("einsatz.aktionen.fach_waehlen"), self._fach_dahinter_waehlen,
                                              tipp=tx("einsatz.aktionen.fach_waehlen_tipp"))
        self.aktion_wand_hier = {
            achse: km.aktion(self, tx("einsatz.aktionen.hier", wand=wand_namen()[achse]),
                             lambda achse=achse: self._menue_maus is not None
                             and self.draufsicht.wand_einziehen_an(achse, self._menue_maus),
                             tipp=tx("einsatz.aktionen.klickstelle_ins_fach_setzen_tipp", wand=wand_namen()[achse]))
            for achse in (sp.X, sp.Y)}
        self.aktion_wand_lage = km.aktion(self, tx("einsatz.aktionen.lage_wand"), lambda: self.wand_lage_dialog(),
                                          tipp=tx("einsatz.aktionen.lichte_weite_fachs_links_tipp"))
        self.aktion_wand_flucht = km.aktion(self, tx("einsatz.aktionen.ganze_flucht_waehlen"),
                                            lambda: self.wand_waehlen(
            self.wand_gewaehlt, einzeln=False), tipp=tx("einsatz.aktionen.wand_samt_fluchtenden_stuecken_tipp"))
        self.aktion_wand_stueck = km.aktion(self, tx("einsatz.aktionen.stueck_waehlen"), lambda: self.wand_waehlen(
            self.wand_gewaehlt, einzeln=True), tipp=tx("einsatz.aktionen.angeklickte_stueck_waehlen_strg_tipp"))
        # Scoop des Fachs (Block 136): Untermenü im Rechtsklick des Fachs
        self.aktion_scoop_aus = km.aktion(self, tx("einsatz.scoop.aus"), lambda: self.scoop_setzen(None),
                                          tipp=tx("einsatz.scoop.aus_tipp"))
        self.aktion_scoop_wand = {
            wand: km.aktion(self, tx(f"einsatz.scoop.wand_{wand}"), lambda wand=wand: self.scoop_setzen(wand),
                            tipp=tx("einsatz.scoop.wand_tipp"))
            for wand in fc.SCOOP_WAENDE}
        self.aktion_scoop_radius = km.aktion(self, tx("einsatz.scoop.radius_menue"),
                                             lambda: self.scoop_radius_dialog(), tipp=tx("einsatz.scoop.radius_tipp"))
        for a in (self.aktion_scoop_aus, *self.aktion_scoop_wand.values()):
            a.setCheckable(True)
        self.menue_scoop = km.Untermenue(self, tx("einsatz.scoop.scoop"),
                                         [*self.aktion_scoop_wand.values(), self.aktion_scoop_aus, None,
                                          self.aktion_scoop_radius])
        # Scoop am Rechteck (Block 140): gleiches Untermenü im Rechtsklick der Form
        self.aktion_form_scoop_aus = km.aktion(self, tx("einsatz.scoop.aus"), lambda: self.form_scoop_setzen(None),
                                               tipp=tx("einsatz.scoop.form_aus_tipp"))
        self.aktion_form_scoop_wand = {
            wand: km.aktion(self, tx(f"einsatz.scoop.wand_{wand}"), lambda wand=wand: self.form_scoop_setzen(wand),
                            tipp=tx("einsatz.scoop.form_wand_tipp"))
            for wand in fc.SCOOP_WAENDE}
        self.aktion_form_scoop_radius = km.aktion(self, tx("einsatz.scoop.radius_menue"),
                                                  lambda: self.form_scoop_radius_dialog(),
                                                  tipp=tx("einsatz.scoop.form_radius_tipp"))
        for a in (self.aktion_form_scoop_aus, *self.aktion_form_scoop_wand.values()):
            a.setCheckable(True)
        self.menue_form_scoop = km.Untermenue(self, tx("einsatz.scoop.scoop"),
                                              [*self.aktion_form_scoop_wand.values(), self.aktion_form_scoop_aus,
                                               None, self.aktion_form_scoop_radius])

    # Rechtsklickmenü (S88)

    def _fase_bearbeiten(self) -> None:
        self._auswahl_seite_zeigen()
        self._reiter_zeigen(1)
        self.feld_oeffnung_fase.setFocus()
        self.feld_oeffnung_fase.selectAll()

    def menue_aktionen(self, treffer: tuple[str, str] | None) -> list[QAction | None]:
        """Element wählen, falls es nicht schon gewählt ist, und seine Aktionen liefern (None = Trenner).
        Werkzeug: Drehen, Spiegeln, Duplizieren, Auf Standard, Als Standard des Werkzeugs speichern, Entfernen; bei
        mehreren gewählten nur Drehen, Spiegeln, Duplizieren, Ausrichten und Verteilen (S96), Entfernen. Griffmulde: Tiefe zurücksetzen, Entfernen.
        Form, Text, Code, Schnittlinie, Zone: Entfernen. Öffnung: Fase …, Fase auf Standard. Leere Fläche: Elemente
        setzen, Anordnen, Fotos zeigen, Speichern, Drucken …, Exportieren …, PDF 1:1 …, Kopie exportieren …,
        Rückgängig, Wiederholen."""
        art, id = treffer if treffer is not None else (None, None)
        if art in AUSWAHL_ARTEN and id is not None:
            m = self._gruppe_von_paar((art, id))
            if m is not None and (art, id) not in self.auswahl_paare():
                self.auswahl_setzen(m)              # Rechtsklick auf ein Mitglied wählt die Gruppe (Spur B)
        if art in AUSWAHL_ARTEN and (art, id) in self.auswahl_paare() and self._mehrfach_aktiv():
            # Mehrfachauswahl (Block 141): nur, was für alle gilt; Gruppen (Spur B) auflösen oder neu gruppieren
            gruppe = []
            if self._gruppe_genau() is None:
                gruppe.append(self.aktion_gruppieren)
            if self._gruppen_gewaehlt():
                gruppe.append(self.aktion_gruppe_aufloesen)
            return [*gruppe, None, self.aktion_duplizieren, None, self.aktion_entfernen]
        if art == "zapfen":
            if self.zapfen_gewaehlt != id:
                self.zapfen_waehlen(id)
            return [self.aktion_entfernen]
        if art == "wand":
            if id not in self.wand_ids():
                self.wand_waehlen(id)
            aktionen = [self.aktion_wand_lage, None]
            if len(fc.flucht(self.plan_aktuell(), id)) > 1:
                aktionen += [self.aktion_wand_stueck if not self.wand_einzeln else self.aktion_wand_flucht, None]
            return aktionen + [self.aktion_entfernen]
        if art == "fach":
            if self.fach_gewaehlt != id:
                self.fach_waehlen(id)
            # im Fach liegt die Einlage: dort auch die Zapfen (Block 135)
            zapfen = [None, self.aktion_zapfen, self.aktion_zapfen_auto] if self.einsatz.boden_einlage else []
            return [*self.aktion_wand_hier.values(), None, *self._fach_elemente_aktionen(), None,
                    self.aktion_faecher_gleich, *zapfen, None, self.menue_scoop]
        if art == "tasche":
            ids = self._ziel_ids(melden=False)
            if id not in ids:
                self.waehlen(id)
                ids = [id]
            aktionen: list[QAction | None] = [self.aktion_links, self.aktion_rechts, self.aktion_spiegeln,
                                               self.aktion_duplizieren]
            if len(ids) > 1:                        # Ausrichten und Verteilen (S96), Verteilen ab drei
                for a in self.aktionen_verteilen.values():
                    a.setEnabled(len(ids) >= 3)
                aktionen += [None, self.menue_ausrichten, self.aktion_gruppieren]
            if len(ids) == 1:
                aktionen += [None, self.aktion_auf_standard, self.aktion_als_standard, None, self.aktion_linie]
            if self._alte_kennungen(ids):
                aktionen += [None, self.aktion_stand_uebernehmen]
            return aktionen + [None, self.aktion_entfernen]
        if art == "mulde":
            if self.mulde_gewaehlt != id:
                self.mulde_waehlen(id)
            return [self.aktion_mulde_tiefe, None, self.aktion_entfernen]
        waehlen = {"form": (lambda: self.form_gewaehlt, self.form_waehlen),
                   "text": (lambda: self.text_gewaehlt, self.text_waehlen),
                   "linie": (lambda: self.linie_gewaehlt, self.linie_waehlen),
                   "zone": (lambda: self.zone_gewaehlt, self.zone_waehlen)}
        if art in waehlen:
            gewaehlt, setzen = waehlen[art]
            if gewaehlt() != id:
                setzen(id)
            # Rechteck: Untermenü „Scoop“ (Block 140), bei erhöhenden gesperrt mit Grund im Tooltip
            scoop = []
            if art == "form":
                f = self._form_im_bin(id)
                if f is not None and f.art == em.FORM_RECHTECK:
                    sperre, self._sperre = self._sperre, True
                    try:
                        self._form_scoop_fuellen(f)
                    finally:
                        self._sperre = sperre
                    scoop = [self.menue_form_scoop, None]
            if art in ("form", "text") and self.einsatz.faecher is not None:
                return [*scoop, self.aktion_fach_dahinter, None, self.aktion_entfernen]
            return [*scoop, self.aktion_entfernen]
        if art == "oeffnung":
            o = em.oeffnung_suchen(self.oeffnungen_liste, id)
            if o is None or not (self.oeffnung_ids & set(o.ids)):
                self.oeffnung_waehlen(id)
            return [self.aktion_fase, self.aktion_fase_standard]
        self.aktion_bilder.setChecked(self.bilder_an)
        zapfen = [self.aktion_zapfen, self.aktion_zapfen_auto, None] if self.einsatz.boden_einlage else []
        if self.einsatz.faecher is not None:
            # Werkzeug „Zapfen“ gilt auch im Bin mit Fächern (Block 135; Block 132 hatte es gesperrt), Formen, Texte
            # und Codes seit Block 136
            return [*self._fach_elemente_aktionen(), None, *zapfen, self.aktion_faecher_gleich,
                    self.aktion_standardbin, self.aktion_einsatz_standard, None, self.aktion_alle, None,
                    self.aktion_speichern,
                    self.aktion_drucken, self.aktion_exportieren, self.aktion_pdf, self.aktion_kopie, None,
                    *self.verlauf_aktionen]
        return [self.aktion_mulde, self.aktion_kreis, self.aktion_rechteck, self.aktion_langloch,
                self.aktion_sechskant, self.aktion_text, self.aktion_code, self.aktion_linie, None, *zapfen,
                self.aktion_anordnen, self.aktion_bilder, self.aktion_alle, None, self.aktion_standardbin, self.aktion_einsatz_standard, None,
                self.aktion_speichern, self.aktion_drucken, self.aktion_exportieren, self.aktion_pdf,
                self.aktion_kopie, None, *self.verlauf_aktionen]

    def _fach_dahinter_waehlen(self) -> None:
        """„Fach wählen“ im Menü einer Form oder eines Texts (Block 136): das Fach unter dem Rechtsklick."""
        id = self.draufsicht.fach_unter(self._menue_maus) if self._menue_maus is not None else None
        if id:
            self.fach_waehlen(id)

    def _fach_elemente_aktionen(self) -> list[QAction]:
        """Elemente, die ein Bin mit Fächern aufnimmt (Block 136): Formen, Raster, Text und Code."""
        return [self.aktion_kreis, self.aktion_rechteck, self.aktion_langloch, self.aktion_sechskant,
                self.aktion_raster, self.aktion_text, self.aktion_code]

    def vorrat_menue(self, item: QListWidgetItem | None) -> str | None:
        """Rechtsklick in der Bibliothek links: wählt das Werkzeug, dann „Hinzufügen“ wie der Knopf darunter."""
        if item is None or not item.data(ROLLE_KENNUNG):
            return None
        self.vorrat.setCurrentItem(item)
        return km.zeigen(self.vorrat, [self.aktion_hinzufuegen], self.menue_abfrage)

    def tabelle_menue(self, zeile: int) -> str | None:
        """Rechtsklick in der Liste der Werkzeuge im Einsatz: Menü des Werkzeugs wie in der Draufsicht."""
        item = self.tabelle.item(zeile, 0) if zeile >= 0 else None
        id = item.data(ROLLE_ID) if item is not None else None
        if not id:
            return None
        return km.zeigen(self.tabelle, self.menue_aktionen(("tasche", id)), self.menue_abfrage)

    def draufsicht_menue(self, maus: QPointF) -> str | None:
        """Rechtsklick ohne Ziehen in der Draufsicht (Viewport-Punkt): Menü des Elements darunter."""
        aktionen = self.menue_aktionen(self.draufsicht.element_unter(maus))
        self._menue_maus = QPointF(maus)
        try:
            return km.zeigen(self.draufsicht, aktionen, self.menue_abfrage)
        finally:
            self._menue_maus = None

    def _vorschau_rechtsklick(self, punkt) -> str | None:
        """Rechtsklick ohne Ziehen in der 3D-Vorschau: getroffene Öffnung (wie beim Linksklick) oder leere
        Fläche. `punkt` ist der Treffer im Netz (x, y, z) oder None."""
        try:
            o = self._oeffnung_am_punkt(*punkt) if punkt is not None else None
        except ValueError:
            o = None
        aktionen = self.menue_aktionen(("oeffnung", o.kennung) if o is not None else None)
        return km.zeigen(self.vorschau.ansicht, aktionen, self.menue_abfrage)

    # Laden und Anzeigen

    @property
    def ordner(self) -> Path | None:
        """Ordner der Bibliothek im Hauptordner."""
        return self.ablage.bibliothek if self.ablage is not None else None

    @property
    def bib(self) -> Bibliothek | None:
        """Die gemeinsame Bibliothek (S76); None, solange nicht geladen."""
        return self.dienst.bib

    def laden(self, ablage: ab.Ablage | None = None, einlesen: bool = True) -> None:
        """Bibliothek zeigen und den Ordner Einsätze prüfen; der Einsatz bleibt. `einlesen` liest den
        Bibliotheksordner neu, sonst wird nur geladen, was noch nicht geladen ist.

        Einen anderen Hauptordner setzt `ablage_wechseln`, das auch den Einsatz zurücksetzt."""
        if ablage is not None and ablage != self.ablage:
            if self.ablage is not None:
                self.verlauf.leeren()
                self.verlauf_geaendert.emit()
            self.ablage = ablage
        if self.ordner is None:
            return
        self._einsaetze_pruefen()
        self._eigen += 1
        try:
            if self.dienst.ablage != self.ablage or self.dienst.bib is None:
                self.dienst.sicherstellen(self.ablage)
            elif einlesen:
                self.dienst.laden()
        finally:
            self._eigen -= 1
        self.ladefehler = list(self.dienst.fehler)
        self._vorrat_fuellen()
        self._anzeigen()
        self._leiste_nachziehen(fuellen=True)          # Namen und automatische Höhen hängen an der Bibliothek

    def _bib_geaendert(self, kennungen: list, art: str) -> None:
        """Signal der gemeinsamen Bibliothek (S76): Werkzeugliste und Einsatz neu aufbauen. Ein gelöschtes Werkzeug
        bleibt im Einsatz stehen und erscheint dort als „fehlt in der Bibliothek“."""
        if art == "geladen":
            self.ladefehler = list(self.dienst.fehler)
        if self._eigen or self.ablage is None:
            return
        self._vorrat_fuellen()
        self._anzeigen()
        self._leiste_nachziehen(fuellen=True)          # Namen der Werkzeuge und automatische Höhen (Block 146)

    @contextmanager
    def _eigene_aenderung(self):
        """Eigene Änderung an der Bibliothek: gebündelt melden, die eigene Anzeige baut der Aufrufer auf."""
        bib = self.bib
        self._eigen += 1
        try:
            if bib is None:
                yield
            else:
                with bib.sammeln():
                    yield
        finally:
            self._eigen -= 1

    def einsatzordner(self) -> Path:
        """Ordner Einsätze im Hauptordner (S66)."""
        return self.ablage.einsaetze if self.ablage is not None else Path.home() / ab.EINSAETZE

    def _einsaetze_pruefen(self) -> ab.Verzeichnis:
        """Ordner Einsätze einlesen (S67). Doppelte Kennungen werden dabei aufgelöst; hat die offene Datei eine
        neue Kennung bekommen, übernimmt der offene Einsatz sie, sonst brächte das nächste Speichern die alte zurück."""
        verz = ab.einsaetze(self.ablage) if self.ablage is not None else ab.Verzeichnis([], [])
        self.einsatz_hinweise = list(verz.hinweise)
        if self.pfad is not None:
            datei = next((d for d in verz.dateien if d.pfad == self.pfad), None)
            if datei is not None and datei.kennung != self.einsatz.kennung:
                self.einsatz.kennung = datei.kennung
                self._gespeichert = {**self._gespeichert, "kennung": datei.kennung}
        if verz.hinweise:
            self._melden(tx("einsatz.einsaetze_pruefen.hinweise", hinweise=saetze(*verz.hinweise)))
        return verz

    def einsaetze(self) -> ab.Verzeichnis:
        """Alle Einsätze im Hauptordner mit Kennung, Name und Pfad (für die Liste in Block 52)."""
        return self._einsaetze_pruefen()

    def ablage_wechseln(self, ablage: ab.Ablage) -> bool:
        """Anderer Hauptordner (S66): Ungespeichertes nur nach Rückfrage verwerfen, dann leerer Einsatz, leerer
        Verlauf und, falls schon geladen, die Bibliothek aus dem neuen Ordner. Verschoben wird nichts."""
        if not self._verwerfen_ok():
            return False
        geladen = self.bib is not None
        self.ablage = ablage
        self.ladefehler = []
        self._bilder.clear()
        self.einsatz = em.einsatz_neu()
        self.pfad = None
        self._gespeichert = self.einsatz.nach_json()
        self._auswahl_vergessen()
        self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.linie_gewaehlt = self.zone_gewaehlt = None
        self.text_gewaehlt = self.zapfen_gewaehlt = None
        self.verlauf.leeren()
        self.verlauf_geaendert.emit()
        if geladen:
            self.laden(einlesen=False)          # die gemeinsame Bibliothek wechselt mit dem Hauptordner
        else:
            self._vorrat_fuellen()
            self._anzeigen()
            self._leiste_nachziehen()
        return True

    def drucker_setzen(self, drucker: dr.Drucker) -> None:
        """Standarddrucker aus den Optionen (S73): Druckbett, Mindestmodul und was er farbig kann (S80). Eine
        Einstellung, kein Schritt im Verlauf; der Einsatz selbst bleibt, wie er ist."""
        self.drucker = drucker
        self.druckbett = drucker.bett
        self.mindestmodul_mm = float(drucker.mindestmodul_mm)
        em.farbvorgaben_anwenden(self.einsatz)     # ein einfarbiger Drucker schaltet „mitgedruckt“ aus (Block 93)
        self._farbboden_sperren()
        self._anzeigen()

    def farbboden_zeigen(self, art: str, dicke_mm: float, spiel_mm: float = em.EINLAGE_SPIEL_MM) -> None:
        """Stufe, Dicke und Spiel nach den Optionen (Block 93a, Block 131), ohne etwas zu melden. Steht in den
        Optionen „mitgedruckt“ und druckt der Standarddrucker einfarbig, bleibt der Eintrag stehen (wählbar, weil er
        gewählt ist); er wirkt dann nicht (`em.farbvorgaben_setzen`), überschrieben wird er erst durch eine Wahl."""
        for w in (self.auswahl_farbboden, self.feld_farbschicht, self.feld_spiel):
            w.blockSignals(True)
        try:
            self.auswahl_farbboden.art_setzen(em.bodenart_aus(art))
            self.feld_farbschicht.setValue(float(dicke_mm))
            self.feld_spiel.setValue(float(spiel_mm))
        finally:
            for w in (self.auswahl_farbboden, self.feld_farbschicht, self.feld_spiel):
                w.blockSignals(False)
        self._farbboden_sperren()

    def _farbboden_melden(self) -> None:
        """Stufe, Dicke oder Spiel geändert: an das Hauptfenster, das die Optionen ändert, speichert und verteilt
        (dann kommt `farbvorgaben_neu`). Kein Schritt im Verlauf, die Einstellung gilt für alle Einsätze."""
        self._farbboden_sperren()
        self.farbboden_geaendert.emit(self.auswahl_farbboden.art(), float(self.feld_farbschicht.value()),
                                      float(self.feld_spiel.value()))

    def _farbboden_sperren(self) -> None:
        """„mitgedruckt“ bei einfarbigem Standarddrucker gesperrt, mit Grund am Eintrag; steht es schon da, wirkt es
        nicht (Warnung unter der Zeile, Dicke gesperrt). „als Einlage“ geht immer. Dicke bei jeder wirksamen
        Farbschicht, Spiel bei „als Einlage“ oder „Label separat“, „Zapfen automatisch“ nur bei „als Einlage“ (Grund
        im Tooltip)."""
        self.auswahl_farbboden.drucker_setzen(self.drucker.zweifarbig, tx("einsatz.farbboden_sperren.druckt_einfarbig_kurz",
                                                                          name=self.drucker.anzeige))
        art = self.auswahl_farbboden.art()
        self.auswahl_farbboden.setToolTip(tx("einsatz.farbboden_sperren.oberste_schicht_taschenboeden_eigener"))
        dicke = art != em.BODEN_AUS and not self.auswahl_farbboden.wirkungslos()
        self.feld_farbschicht.setEnabled(dicke)
        self.feld_farbschicht.setToolTip(tx("einsatz.farbboden_sperren.dicke_zweiten_farbe_taschenboden_tipp"))
        einlage = art == em.BODEN_EINLAGE
        grund = tx("einsatz.farbboden.nur_einlage_tipp")
        einsatz = getattr(self, "einsatz", None)
        spiel = einlage or (einsatz is not None and einsatz.label_separat)
        self.feld_spiel.setEnabled(spiel)
        self.feld_spiel.setToolTip(tx("optionen.einsatz.spiel_tipp") if spiel
                                   else tx("einsatz.farbboden.spiel_sperre_tipp"))
        self.knopf_zapfen_auto.setEnabled(einlage)
        self.knopf_zapfen_auto.setToolTip(tx("einsatz.aktionen.zapfen_automatisch_tipp") if einlage else grund)
        # Werkzeuglinie (Block 144) nur mit mitgedrucktem Farbboden; die Werte bleiben stehen
        linie = art == em.BODEN_ZWEIFARBIG and not self.auswahl_farbboden.wirkungslos()
        for feld, tipp in ((self.schalter_werkzeuglinie, "einsatz.werkzeuglinie.titel_tipp"),
                           (self.feld_linie_breite, "einsatz.werkzeuglinie.breite_tipp"),
                           (self.feld_linie_abstand, "einsatz.werkzeuglinie.abstand_tipp")):
            feld.setEnabled(linie)
            feld.setToolTip(tx(tipp) if linie else tx("einsatz.werkzeuglinie.nur_farbig_tipp"))
        self.farben.farbboden_abgleichen(dicke, spiel)      # Gruppe „Farben“ (Block 140)

    def farbvorgaben_neu(self) -> None:
        """Globale Einstellung „Taschenboden zweifarbig“ aus den Optionen (Block 93, `em.farbvorgaben_setzen` ist
        schon gesetzt) auf den offenen Einsatz übertragen und die Vorschau neu rechnen. Kein Schritt im Verlauf."""
        em.farbvorgaben_anwenden(self.einsatz)
        self._anzeigen()

    def druckbett_setzen(self, bett: em.Druckbett) -> None:
        """Druckbett aus den Optionen (S35); eine Einstellung, kein Schritt im Verlauf."""
        self.druckbett = bett
        self._anzeigen()

    def mindestmodul_setzen(self, mm: float) -> None:
        """Mindestmodul des Data-Matrix-Codes aus den Optionen (S27e, S73); eine Einstellung, kein Schritt."""
        self.mindestmodul_mm = float(mm)
        self._anzeigen()

    def _eintraege(self) -> dict:
        return self.bib.eintraege if self.bib is not None else {}

    def _vorrat_fuellen(self) -> None:
        kennung = self._vorrat_kennung()
        self.vorrat.clear()
        if self.bib is None:
            return
        such = self.feld_suche.text()
        passt_ = self._vorrat_filter(such)
        kategorien = [*self.bib.kategorien, OHNE_KATEGORIE]
        kategorien += sorted({e.kategorie for e in self.bib.eintraege.values()} - set(kategorien))
        # oben „Diese Sitzung“ (S77): Neuestes zuerst, darunter nicht noch einmal
        sitzung = [self.bib.eintraege[k] for k in self.dienst.sitzung if k in self.bib.eintraege]
        sitzung = [e for e in sitzung if passt_(e, None)]
        ohne = {e.kennung for e in sitzung}
        gruppen = [(sitzung_titel(), sitzung)] if sitzung else []
        for kat in kategorien:
            gruppen.append((kategorie_anzeige(kat), sorted((e for e in self.bib.eintraege.values()
                                         if e.kennung not in ohne and passt_(e, kat)),
                                        key=lambda e: (e.name.casefold(), e.kennung))))
        self._vorrat_ergebnis(sum(len(t) for _k, t in gruppen))
        for kat, eintraege in gruppen:
            if not eintraege:
                continue
            kopf = QListWidgetItem(kat)
            kopf.setFlags(Qt.NoItemFlags)
            schrift = QFont(self.vorrat.font())
            schrift.setBold(True)
            kopf.setFont(schrift)
            kopf.setForeground(farbe("kategorie"))         # Kategorie in eigener Farbe (S97)
            self.vorrat.addItem(kopf)
            for e in eintraege:
                zusatz = [t for t in e.chips() if t in (TAG_NEU, TAG_NICHT_VERWENDEN)]   # Chips der Liste (S11b)
                if e.hoehe_mm is None:
                    zusatz.append(tx("einsatz.vorrat_fuellen.hoehe_fehlt"))
                text = "  ·  ".join([e.name, *zusatz])
                item = QListWidgetItem(text)
                item.setData(ROLLE_KENNUNG, e.kennung)
                item.setData(ROLLE_BILD, e.kennung)          # Maße, Höhe und Tags zeigt die Vorschau-Karte (S97)
                if e.hoehe_mm is None:
                    item.setForeground(farbe("warnung"))
                if e.nicht_verwenden:                # ausgegraut, aber ziehbar (S11b)
                    item.setForeground(farbe("text_aus"))
                self.vorrat.addItem(item)
                if e.kennung == kennung:
                    self.vorrat.setCurrentItem(item)

    def _vorrat_eintrag(self, index) -> Eintrag | None:
        kennung = index.data(ROLLE_KENNUNG)
        return self._eintraege().get(kennung) if kennung else None

    def _vorrat_bild(self, index, groesse, dpr: float):
        """Kleines Bild eines Werkzeugs in der Liste (S97): freigestelltes Foto, sonst Kontur."""
        e = self._vorrat_eintrag(index)
        return self.dienst.bilder.klein(e, groesse, dpr, self.vorrat.viewport().update) if e is not None else None

    def _vorrat_vorschau(self, index):
        """Inhalt der Vorschau-Karte eines Werkzeugs (S97); None für Kopfzeilen."""
        e = self._vorrat_eintrag(index)
        return werkzeug_vorschau(e, self.dienst.bilder) if e is not None else None

    def _vorrat_filter(self, such: str) -> Callable:
        """Prüfung (Eintrag, Kategorie oder None) für die Bibliotheksliste: Suche (S49) und Filter (S98). Die Werte
        des Filters kommen aus der Bibliothek; „nur unbenutzte“ liest die Einsätze nur, wenn sich der Ordner geändert
        hat (`filter.gelesen`)."""
        self.knopf_filter.werte_setzen(**fl.werkzeug_werte(self.bib))
        z = self.knopf_filter.zustand
        # der offene Einsatz zählt, wie er am Bildschirm steht, auch ungespeichert
        bezuege = fl.bezuege_aus_ablage(self.ablage, offen=self.einsatz) if z.aktiv else None
        self._vorrat_benutzt = self._vorrat_stand()
        return lambda e, kat: passt(e, such, kat) and (not z.aktiv or fl.werkzeug_passt(e, z, bezuege))

    def _vorrat_stand(self) -> tuple:
        """Was „nur unbenutzte“ in der Liste vom offenen Einsatz abhängt: Kennung und Werkzeuge."""
        return (getattr(self.einsatz, "kennung", None), frozenset(p.kennung for p in self.einsatz.werkzeuge))

    def _vorrat_nachziehen(self, immer: bool = False) -> None:
        """Bei „nur unbenutzte“ die Liste neu filtern, wenn ein Werkzeug in den offenen Einsatz kam oder ihn verließ
        (oder `immer`, etwa nach dem Speichern)."""
        if self.bib is None or not self.knopf_filter.zustand.nur_unbenutzt:
            return
        if immer or self._vorrat_stand() != getattr(self, "_vorrat_benutzt", None):
            self._vorrat_fuellen()

    def _vorrat_ergebnis(self, sichtbar: int) -> None:
        """„x von n“ unten im Klappfeld des Filters (S98)."""
        gesamt = len(self.bib.eintraege) if self.bib is not None else 0
        self.knopf_filter.ergebnis_setzen(tx("bibliothek.anzahl.gefiltert", sichtbar=sichtbar, n=gesamt)
                                          if sichtbar != gesamt else tx("bibliothek.anzahl.alle", n=gesamt))

    def _vorrat_kennung(self) -> str | None:
        item = self.vorrat.currentItem()
        return item.data(ROLLE_KENNUNG) if item is not None else None

    def vorrat_waehlen(self, kennung: str) -> bool:
        for i in range(self.vorrat.count()):
            if self.vorrat.item(i).data(ROLLE_KENNUNG) == kennung:
                self.vorrat.setCurrentRow(i)
                return True
        return False

    def rote_ids(self) -> set[str]:
        """Platzierungen, deren Tasche rot gezeichnet wird (Steg, Wand, außerhalb, zu tief). Befunde einer Griffmulde
        färben nur die Mulde."""
        return {i for b in self.befunde if b.art in ROTE_ARTEN and b.mulde_id is None and b.form_id is None
                for i in b.ids}

    def _rot_in_3d(self) -> None:
        """Rote Taschen auch in der 3D-Vorschau rot (Block 102): Wände, Boden und Fase innerhalb des Taschenumrisses
        samt Offset und Fase, vom tiefsten möglichen Boden bis knapp unter die Oberkante (Füße bleiben grau)."""
        rot = self.rote_ids()
        bereiche = []
        if rot:
            try:
                oben = em.schale(self.einsatz, self.taschen_liste).oberkante_mm
            except ValueError:
                oben = None
            if oben is not None:
                rand = em.fase_groesste(self.einsatz) + 0.5
                unten = oben - max(em.platz_mm(self.einsatz, self.taschen_liste), 0.0) - 0.5   # tiefster Boden
                bereiche = [(t.punkte, t.rest_offset_mm + rand, min(unten, oben - t.tiefe_mm - 0.5), oben - 0.01)
                            for t in self.taschen_liste if t.platzierung.id in rot]
        self.vorschau.ansicht.rot_setzen(bereiche)

    def rote_mulden(self) -> set[str]:
        """Griffmulden mit Befund (Wand, außerhalb, zu tief und begrenzt); „angehoben“ ist nur ein Hinweis."""
        return {b.mulde_id for b in self.befunde if b.mulde_id is not None and b.art != "mulde_angehoben"}

    def rote_formen(self) -> set[str]:
        """Formen mit Befund Wand, außerhalb, Steg oder auf einem Scoop (Block 136), dazu im Bin mit Fächern jede
        Form, die nicht gebaut wird, auch ohne Platz im Fachboden (nur „ohne Wirkung“ bleibt gelb)."""
        return {b.form_id for b in self.befunde
                if b.form_id is not None and (b.art in ROTE_ARTEN or b.art == "scoop")} | self._fach_formen_weg()

    def gelbe_formen(self) -> set[str]:
        """Formen, die auf den Platz über dem Boden oder die Oberkante begrenzt sind oder nicht wirken (S39)."""
        return {b.form_id for b in self.befunde       # Block 140: auch ein Rechteck mit begrenztem Scoop
                if b.form_id is not None and b.art in ("form", "scoop_begrenzt")} - self._fach_formen_weg()

    def _fach_formen_weg(self) -> set[str]:
        return {f.id for f in getattr(self, "formen_liste", []) if f.im_fach and not f.gebaut and not f.wirkungslos}

    def _linien_baender(self, stufen) -> dict[str, list]:
        """Werkzeuglinie je Platzierung für die Draufsicht (Block 144): Mittellinien des fertigen Bands als
        Linienzüge im Bin (Block 144f, `netzkern.linien_mittellinien`); leer ohne farbigen Boden oder wenn der
        Geometriekern scheitert."""
        if not any(em.linie_wirksam(self.einsatz, t) for t in self.taschen_liste):
            return {}
        try:
            from . import netzkern as nk
            baender = nk.linien_baender(self.einsatz, self.taschen_liste, stufen, self.texte_liste)
            return nk.linien_mittellinien(self.taschen_liste, baender)
        except Exception:                                # noqa: BLE001 – nur Anzeige, der Körper meldet selbst
            log.exception("Werkzeuglinie für die Draufsicht")
            return {}

    def _anzeigen(self) -> None:
        """Taschen und Prüfungen neu rechnen, Szene, Liste und Felder neu aufbauen."""
        self._vorrat_nachziehen()
        self.einsatz_leiste.offen_setzen(self.pfad)     # Markierung in der Leiste Einsätze (Block 146), billig
        eintraege = self._eintraege()
        em.codes_kante_anpassen(self.einsatz, eintraege, self.mindestmodul_mm)   # Codes mit Automatik (Block 94)
        self.taschen_liste, _ = em.taschen(self.einsatz, eintraege)
        self.mulden_liste = em.mulden_aufloesen(self.einsatz, self.taschen_liste)
        self.formen_liste = em.formen_aufloesen(self.einsatz, self.taschen_liste)
        self.zonen_liste = em.zonen_aufloesen(self.einsatz, self.taschen_liste)
        self.linien_gueltig = {l.id: g for t in self.taschen_liste if t.platzierung.linien
                               for l in t.platzierung.linien for g in [em.zerlegung(t).gueltig[l.id]]}
        stufen = em.stufen(self.einsatz, self.taschen_liste, self.formen_liste, self.zonen_liste)
        self.texte_liste = em.beschriftungen_aufloesen(self.einsatz, self.taschen_liste, stufen, self.mulden_liste)
        self.linien_baender = self._linien_baender(stufen)
        self.befunde = em.pruefen(self.einsatz, eintraege, self.druckbett, self.mindestmodul_mm)
        if self.einsatz.flach:                       # Block 146: flach mit eigenem Text, ohne Teilungsvorschlag
            from . import drucken
            bett = drucken.flach_bett_befund(self.einsatz, self.drucker)
            self.befunde = [b for b in self.befunde if b.art != "druckbett"] + ([bett] if bett is not None else [])
        self._rot_in_3d()
        try:
            self.oeffnungen_liste = em.oeffnungen(self.einsatz, self.taschen_liste, self.mulden_liste,
                                                  self.formen_liste)
        except ValueError:
            self.oeffnungen_liste = []
        self.draufsicht.oeffnungen = self.oeffnungen_liste
        self.draufsicht.fang_taschen = self.taschen_liste     # Fangpunkte der Schnittlinien (Block 96)
        rote = self.rote_ids()
        self.draufsicht.legende_setzen(bool(self.taschen_liste),
                                       any(t.platzierung.id in rote for t in self.taschen_liste))
        self.oeffnung_ids &= {i for o in self.oeffnungen_liste for i in o.ids}
        if self.zapfen_gewaehlt is not None and not (self.einsatz.boden_einlage
                                                     and 0 <= self.zapfen_gewaehlt < len(self.einsatz.zapfen)):
            self.zapfen_gewaehlt = None
        self._zapfen_sichtbar()
        self._farbboden_sperren()                   # Spiel hängt auch an „Label separat“
        if self.text_gewaehlt is not None and all(x.id != self.text_gewaehlt for x in self.texte_liste):
            self.text_gewaehlt = None
        if self.gewaehlt is not None and all(p.id != self.gewaehlt for p in self.einsatz.werkzeuge):
            self.gewaehlt = None
        if self.mulde_gewaehlt is not None and all(m.id != self.mulde_gewaehlt for m in self.mulden_liste):
            self.mulde_gewaehlt = None
        if self.form_gewaehlt is not None and all(f.id != self.form_gewaehlt for f in self.formen_liste):
            self.form_gewaehlt = None
        if self.linie_gewaehlt is not None and self.linie_gewaehlt not in self.linien_gueltig:
            self.linie_gewaehlt = None
        if self.zone_gewaehlt is not None and all(z.id != self.zone_gewaehlt for z in self.zonen_liste):
            self.zone_gewaehlt = None
        plan = self.plan_aktuell()
        if self.wand_gewaehlt is not None and (plan is None or plan.wand(self.wand_gewaehlt) is None):
            self.wand_gewaehlt = None
            self.wand_einzeln = False
        if self.fach_gewaehlt is not None and (plan is None or plan.feld(self.fach_gewaehlt) is None):
            self.fach_gewaehlt = None
        self._szene_fuellen()
        self._tabelle_fuellen()
        self._felder_fuellen()
        self._befunde_zeigen()
        self.knopf_hinzufuegen.setEnabled(self.bib is not None)
        self._faecher_sperren()
        # zentraler Punkt nach jeder Änderung (Bedienschritte, Rückgängig, Eigenschaften, Bibliothek geladen)
        self.vorschau.anstossen(self.einsatz, eintraege)
        self._querschnitt_rastpunkte()
        if self.bib is not None:
            self._brep_uhr.start(BREP_ENTPRELLEN_MS)

    def beenden(self) -> None:
        """Beim Schließen des Hauptfensters: Vorschau rechnet nicht mehr nach, der Prozess des exakten Modells endet."""
        self.vorschau.beenden()
        self._live_uhr.stop()
        self._brep_uhr.stop()
        self._brep_abholen_uhr.stop()
        self.brep.beenden()

    # Exaktes Modell im Hintergrund (Block 84)

    def _schnappschuss(self) -> tuple[Einsatz, dict]:
        """Einsatz und benutzte Einträge als Kopie: der Hintergrund liest nie den lebenden Einsatz."""
        benutzt = em.wirksame_eintraege(self.einsatz, self._eintraege())    # mit übernommenem Stand (Block 109)
        return Einsatz.aus_json(self.einsatz.nach_json()), copy.deepcopy(benutzt)

    def stand_schluessel(self) -> str:
        """Stand-Schlüssel des offenen Einsatzes (`brep_dienst.stand_schluessel`)."""
        return bdienst.stand_schluessel(self.einsatz, self._eintraege())

    def _brep_anstossen(self) -> None:
        if self.bib is None:
            return
        if self.pfad is not None and not self.geaendert and self.brep.ergebnis(self.stand_schluessel()) is None:
            self._step_beim_oeffnen()                   # gespeicherte STEP passt: nichts zu rechnen
        einsatz, eintraege = self._schnappschuss()
        self.brep.anstossen(einsatz, eintraege)
        if self.brep.rechnet and bdienst.AKTIV:
            self._brep_abholen_uhr.start()
        self._hinweis_zeigen()

    def _brep_abholen(self) -> None:
        self.brep.abholen()
        if not self.brep.rechnet:
            self._brep_abholen_uhr.stop()

    def _brep_fertig(self, erg: bdienst.Ergebnis) -> None:
        """Ein exaktes Modell ist fertig: Hinweis nachziehen; passt es zum gespeicherten Stand, als STEP neben die
        JSON legen."""
        if erg.schluessel != self.brep.schluessel:
            return
        self._hinweis_zeigen()
        if erg.step_ok and self.pfad is not None and not self.geaendert:
            self._step_ablegen(erg)

    def _step_ablegen(self, erg: bdienst.Ergebnis) -> Path | None:
        """STEP des gespeicherten Stands neben die JSON (`ablage.steppfad`). Fehler bleiben still: beim nächsten
        Öffnen rechnet der Hintergrund eben neu."""
        ziel = ab.steppfad(self.pfad)
        if erg.step is None or not erg.step.exists():
            return None
        if bdienst.schluessel_lesen(ziel) == erg.schluessel:
            return ziel
        try:
            return bdienst.step_mit_stand(erg.step, ziel, erg.schluessel)
        except OSError:
            return None

    def step_hinweis(self) -> str:
        """Hinweis zum exakten Modell des offenen Stands; leer, wenn STEP geht oder noch rechnet."""
        erg = self.brep.ergebnis(self.brep.schluessel)
        return erg.hinweis if erg is not None else ""

    def _hinweis_zeigen(self) -> None:
        """Rechts in der Statuszeile: STEP gesperrt (stille Kontrolle) und Rückfall der Vorschau aufs B-Rep."""
        teile = []
        e = self.vorschau.steuerung.ergebnis
        if e is not None and e.rueckfall:
            teile.append(tx("einsatz.hinweis_zeigen.vorschau_exakten_modell_netzkern"))
        step = self.step_hinweis()
        if step:
            teile.append(step)
        text = saetze(*teile)
        self.label_hinweis.setText(text)
        self.label_hinweis.setToolTip(text)
        self.label_hinweis.setVisible(bool(text))
        self.knopf_export.setToolTip(export_tooltip() + (f"\n\n{step}" if step else ""))

    def _einlagen_step_dialog(self, einsatz, eintraege, ziel: Path) -> tuple[Path | None, int] | None:
        """STEP der Einlagen in einem eigenen Faden rechnen (unter `gridfinity.GEOMETRIE_SPERRE`), solange ein
        Fortschritt wie beim Warten auf das exakte Modell läuft. Erst in eine Zwischendatei, umbenannt nur, wenn nicht
        abgebrochen. Liefert (Pfad, Zahl) wie `drucken.einlagen_step_schreiben`, None bei „Überspringen“; Fehler im
        Faden gehen hier durch."""
        import os
        import threading
        import uuid
        from . import drucken
        from . import gridfinity as g
        zwischen = ziel.with_name(f".passtscho_{uuid.uuid4().hex}.step.tmp")
        ergebnis: dict = {}
        abgebrochen = threading.Event()

        def rechnen() -> None:
            try:
                with g.GEOMETRIE_SPERRE:
                    ergebnis["wert"] = drucken.einlagen_step_schreiben(einsatz, eintraege, zwischen, self.drucker)
            except BaseException as fehler:            # noqa: BLE001 – im Hauptfaden gemeldet
                ergebnis["fehler"] = fehler
            if abgebrochen.is_set():
                zwischen.unlink(missing_ok=True)

        faden = threading.Thread(target=rechnen, name="einlagen_step", daemon=True)
        faden.start()
        dialog = QProgressDialog(tx("einsatz.step_warten_dialog.einlagen_step"),
                                 tx("einsatz.step_warten_dialog.step_ueberspringen"), 0, 0, self)
        dialog.setWindowTitle(tx("einsatz.step_warten_dialog.einsatz_exportieren"))
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setMinimumDuration(500)
        try:
            while faden.is_alive():
                if dialog.wasCanceled():
                    abgebrochen.set()
                    return None
                QApplication.processEvents()
                faden.join(0.03)
        finally:
            dialog.close()
        if "fehler" in ergebnis:
            zwischen.unlink(missing_ok=True)
            raise ergebnis["fehler"]
        pfad, n = ergebnis["wert"]
        if pfad is None:
            return None, 0
        os.replace(zwischen, ziel)
        return ziel, n

    def _step_warten_dialog(self, schluessel: str) -> bdienst.Ergebnis | None:
        """Auf das exakte Modell warten, mit Fortschritt; „STEP überspringen“ bricht nur das Warten ab."""
        dialog = QProgressDialog(tx("einsatz.step_warten_dialog.exaktes_modell_step_gerechnet"),
                                 tx("einsatz.step_warten_dialog.step_ueberspringen"), 0, 0, self)
        dialog.setWindowTitle(tx("einsatz.step_warten_dialog.einsatz_exportieren"))
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.show()
        start = time.perf_counter()
        try:
            while not dialog.wasCanceled():
                self.brep.abholen()
                erg = self.brep.ergebnis(schluessel)
                if erg is not None:
                    return erg
                dialog.setLabelText(tx("einsatz.step_warten_dialog.fortschritt_sekunden",
                                       wert=sprache.zahl(time.perf_counter() - start, 0)))
                QApplication.processEvents()
                time.sleep(0.03)
            return None
        finally:
            dialog.close()

    def farben_neu(self) -> None:
        """Farbmodus gewechselt (Block 120): Die Szene setzt einige Stifte beim Aufbau (Raster, Bin, Schraffur,
        Beschriftungen), deshalb neu aufbauen. Die Auswahl bleibt, auch eine Mehrfachauswahl (`_szene_fuellen`), und
        eine ausstehende Live-Prüfung läuft danach weiter."""
        auftrag = self._live_auftrag
        self._szene_fuellen()
        if auftrag is not None:
            self._live_anstossen(auftrag)
        self._experten_hinweis()                    # Linkfarbe der Zeile „Expertenwerte aktiv“ (Block 144)
        self.einsatz_leiste.farben_neu()            # Zeilen der Einsätze links (Block 146)

    def _szene_fuellen(self) -> None:
        s = self.draufsicht.szene
        # eine Mehrfachauswahl übersteht den Neuaufbau (Block 141: zweiter Pfeil, Duplikat, Rückgängig); was es nicht
        # mehr gibt, fällt heraus. Einzelne Auswahlen stellen die Felder `*_gewaehlt` wieder her.
        markiert = set(self.auswahl_paare()) if shiboken6.isValid(s) else set()
        zapfen_vorher, self._zapfen_anzahl = getattr(self, "_zapfen_anzahl", None), len(self.einsatz.zapfen)
        if zapfen_vorher != self._zapfen_anzahl:    # Zapfen haben nur ihren Index: nach Setzen oder Löschen falsch
            markiert = {p for p in markiert if p[0] != "zapfen"}
        self._live_uhr.stop()                       # eine ausstehende Live-Prüfung gehört zur alten Szene
        self._live_auftrag = None
        if self._live_text:                         # Lagehinweis vom Ziehen einer Form oder eines Texts (Block 136)
            self._live_text = ""
            self._melden("")
        self._sperre = True
        try:
            s.clear()
            self.draufsicht.neu_aufgebaut()
            self.items = {}
            e = self.einsatz
            b, t = e.aussen_mm
            # Raster der Grundplatte: Einheiten zu 42 mm, Bin 0,25 mm kleiner auf jeder Seite
            rb, rt = e.breite * gm.RASTER_MM, e.tiefe * gm.RASTER_MM
            raster = QPen(farbe("rahmen_feld"), 1.0, Qt.DashLine)
            raster.setCosmetic(True)
            for i in range(1, e.breite):
                x = -rb / 2 + i * gm.RASTER_MM
                s.addLine(x, -t / 2, x, t / 2, raster)
            for j in range(1, e.tiefe):
                y = -rt / 2 + j * gm.RASTER_MM
                s.addLine(-b / 2, y, b / 2, y, raster)
            umriss = QPainterPath()
            umriss.addRoundedRect(QRectF(-b / 2, -t / 2, b, t), gm.ECKRADIUS_MM, gm.ECKRADIUS_MM)
            stift = QPen(farbe("text_hell"), 1.5)
            stift.setCosmetic(True)
            if e.mit_ueberstand:
                # Umriss samt Überstand darunter, die Fläche des Überstands schraffiert (S28a)
                aussen = QGraphicsPathItem(koerper_pfad(e))
                aussen.setPen(stift)
                aussen.setBrush(farbe("panel"))
                aussen.setZValue(-3)
                s.addItem(aussen)
                schraffur = QGraphicsPathItem(ueberstand_pfad(e))
                schraffur.setPen(Qt.NoPen)
                schraffur.setBrush(QBrush(farbe("text_hell", 90), Qt.BDiagPattern))
                schraffur.setZValue(-1.5)
                schraffur.setToolTip(tx("einsatz.szene.ueberstand", werte=em.ueberstand_text(e.ueberstand)))
                s.addItem(schraffur)
                self.ueberstand_item = schraffur
            else:
                self.ueberstand_item = None
            bin_item = QGraphicsPathItem(umriss)
            bin_item.setPen(stift)
            bin_item.setBrush(Qt.NoBrush if e.mit_ueberstand else farbe("panel"))
            bin_item.setZValue(-2)
            s.addItem(bin_item)
            if e.faecher is not None:               # Innenraum eines Bins mit Fächern (Block 89)
                innen = QGraphicsPathItem(innenraum_pfad(e))
                stift_innen = QPen(farbe("text_hell"), 1.0)
                stift_innen.setCosmetic(True)
                innen.setPen(stift_innen)
                innen.setBrush(farbe("hintergrund"))
                innen.setZValue(-1.8)
                innen.setToolTip(wand_tooltip())
                s.addItem(innen)
            rote = self.rote_ids()
            for tasche in self.taschen_liste:
                bild, hinweis = self._bild(tasche.eintrag)
                item = TaschenItem(tasche, tasche.platzierung.id in rote, bild, self.bilder_an, self.deckkraft / 100)
                item.band_setzen(getattr(self, "linien_baender", {}).get(item.id))   # Werkzeuglinie (Block 144)
                if hinweis:
                    item.setToolTip(hinweis)
                s.addItem(item)
                self.items[item.id] = item
                if item.id == self.gewaehlt:
                    item.setSelected(True)
            self._mulden_zeichnen(rote)
            self._formen_zeichnen()
            self._zonen_zeichnen()
            self._texte_zeichnen()
            self._zapfen_zeichnen()
            self.oeffnung_items = []
            self._oeffnungen_zeichnen()
            self._faecher_zeigen()
            # Raster und Mittellinien (S96): Nullpunkt in der Mitte des Bins (auch mit Überstand die Mitte des Rasters
            # der Grundplatte), Rasterpunkte über dem ganzen Körper
            self.draufsicht.bin_setzen(e.koerper_rahmen, (0.0, 0.0))
            self.draufsicht.einsatz_setzen(e.groesse_automatisch, e.steg_mm)
            self._rastleiste_sperren()
            if len(markiert) > 1:
                for i in s.items():
                    if auswahl_paar(i) in markiert:
                        i.setSelected(True)
                self._felder_aus_auswahl()
            # Gruppen (Block 141 Spur B): aus dem Modell, Rahmen immer sichtbar, die Auswahl umfasst ganze Gruppen
            self._gruppen_an_draufsicht()
            self.draufsicht.gruppen_rahmen_zeichnen()
            if self._gruppen_ergaenzen():
                self._felder_aus_auswahl()
            self._gruppen_rahmen_stil()
        finally:
            self._sperre = False
        self.draufsicht.griff_aktualisieren()
        if self._groesse_angezeigt != (e.breite, e.tiefe, e.ueberstand_tupel):
            self._groesse_angezeigt = (e.breite, e.tiefe, e.ueberstand_tupel)
            x0, y0, x1, y1 = e.koerper_rahmen
            self.draufsicht.einpassen(QRectF(x0, -y1, x1 - x0, y1 - y0))

    def _bild(self, e: Eintrag) -> tuple[tuple[QPixmap, Bildlage] | None, str]:
        """Freigestelltes Foto eines Eintrags mit Lage und Hinweis, gemerkt nach Datei, Änderungszeit und Lage."""
        pfad = e.bildpfad
        try:
            mtime = pfad.stat().st_mtime_ns if pfad is not None else None
        except OSError:
            mtime = None
        lage = e.bildlage
        schluessel = (str(pfad), mtime, None if lage is None else (lage.links_mm, lage.unten_mm, lage.px_pro_mm),
                      e.hand, len(e.aussen.segmente))
        gemerkt = self._bilder.get(e.kennung)
        if gemerkt is not None and gemerkt[0] == schluessel:
            return gemerkt[1], gemerkt[2]
        ueber = bild_fuer_ueberlagerung(e) if mtime is not None else None
        bild = None if ueber is None else (QPixmap.fromImage(qbild(ueber.bild)), ueber.lage)
        hinweis = "" if ueber is None else ueber.hinweis
        self._bilder[e.kennung] = (schluessel, bild, hinweis)
        return bild, hinweis

    def bilder_zeigen(self, an: bool) -> None:
        """Fotos aller Werkzeuge ein- oder ausblenden (Taste B). Ansicht, kein Schritt im Verlauf."""
        self.bilder_an = bool(an)
        if self.schalter_bilder.isChecked() != self.bilder_an:
            self.schalter_bilder.blockSignals(True)
            self.schalter_bilder.setChecked(self.bilder_an)
            self.schalter_bilder.blockSignals(False)
        for item in self.items.values():
            item.bild_einstellen(self.bilder_an, self.deckkraft / 100)
        self._kurzfassungen_setzen()
        schritt("Einsatz", f"Fotos {'ein' if self.bilder_an else 'aus'}")

    def deckkraft_setzen(self, prozent: int) -> None:
        """Deckkraft der Fotos in Prozent (0 bis 100)."""
        self.deckkraft = max(0, min(100, int(prozent)))
        if self.regler_deckkraft.value() != self.deckkraft:
            self.regler_deckkraft.blockSignals(True)
            self.regler_deckkraft.setValue(self.deckkraft)
            self.regler_deckkraft.blockSignals(False)
        self.label_deckkraft.setText(tx("einsatz.deckkraft_setzen.deckkraft", deckkraft=self.deckkraft))
        for item in self.items.values():
            item.bild_einstellen(self.bilder_an, self.deckkraft / 100)
        self._kurzfassungen_setzen()

    def _mulden_zeichnen(self, rote: set[str]) -> None:
        """Gesamtumrisse der Taschen mit Griffmulden und die Mulden selbst. Ohne Mulden bleibt alles wie bisher."""
        s = self.draufsicht.szene
        self.mulden_items = {}
        self.draufsicht.gruppen = []
        self.draufsicht._geloest = []
        if not self.mulden_liste:
            return
        gruppen: dict[tuple, list] = {}
        for u in em.taschen_umriss_mit_mulden(self.taschen_liste, self.mulden_liste):   # gemerkt, wenn unverändert
            gruppen.setdefault(u.ids, []).append(u)
        for ids, umrisse in gruppen.items():
            werkzeuge = [i for i in ids if i in self.items]
            if len(werkzeuge) == len(ids):
                continue                            # Tasche ohne Mulde: wie bisher
            pfad = _umriss_pfad(umrisse)
            if len(werkzeuge) == 1:                 # zieht und dreht mit dem Werkzeug
                self.items[werkzeuge[0]].umriss_setzen(pfad)
                continue
            frei = {m.id for m in self.mulden_liste if m.platzierung_id is None}
            gruppe = GruppenItem(pfad, werkzeuge, any(i in rote for i in werkzeuge), bool(frei & set(ids)))
            s.addItem(gruppe)
            self.draufsicht.gruppen.append(gruppe)
            for i in werkzeuge:
                self.items[i].ohne_tasche = True
        rot = self.rote_mulden()
        for m in self.mulden_liste:
            eltern = self.items.get(m.platzierung_id) if m.platzierung_id is not None else None
            item = MuldeItem(m.id, QPointF(m.a[0], -m.a[1]), QPointF(m.b[0], -m.b[1]), m.breite_mm, m.id in rot,
                             m.platzierung_id, eltern)
            if eltern is None:
                s.addItem(item)
            item.setToolTip(self._mulde_text(m))
            self.mulden_items[m.id] = item
            if m.id == self.mulde_gewaehlt:
                item.setSelected(True)

    def _formen_zeichnen(self) -> None:
        """Formen über Taschen und Mulden, gefärbt nach Tiefe mit der Stufe als Zahl (S39). Verankerte hängen am
        Werkzeug."""
        s = self.draufsicht.szene
        self.form_items = {}
        rot, gelb = self.rote_formen(), self.gelbe_formen()
        for f in self.formen_liste:
            eltern = self.items.get(f.platzierung_id) if f.platzierung_id is not None else None
            item = FormItem(f.id, f.art, QPointF(f.mitte[0], -f.mitte[1]), f.drehung_grad, f.breite_mm, f.laenge_mm,
                            f.eckenradius_mm, stufen_text(f), stufen_farbe(f, 150), f.id in rot, f.id in gelb,
                            f.platzierung_id, eltern)
            item.seiten_gleich = f.form.seiten_gleich
            # außerhalb eines Fachs, auf einem Scoop oder ohne Platz; im Taschen-Bin auf der Rampe eines Rechtecks
            item.entfaellt = (f.im_fach and not f.gebaut) or (not f.im_fach and f.fach_grund is not None)
            if f.form.scoop is not None and fs.sperrgrund(f) is None and fs.gebaut(f):   # nicht an roten Formen
                item.scoop_setzen(fs.wand_im_bin(f.form.scoop.wand, f.gespiegelt), f.form.scoop.radius_mm,
                                  fs.grenz_tiefe(f)[0])
            item.lage0 = (item.rot, item.entfaellt)
            flaeche = f.breite_mm * f.laenge_mm
            if any(g is not f and g.breite_mm * g.laenge_mm < flaeche and
                   em._abstaende(np.array([f.mitte]), g.umriss(), 0.0)[0] > -2.0 for g in self.formen_liste):
                item.text_nach_oben(True)               # eine kleinere Form verdeckt die Mitte: Zahl an den Rand
            if eltern is None:
                s.addItem(item)
            item.setToolTip(self._form_text(f))
            self.form_items[f.id] = item
            if f.id == self.form_gewaehlt:
                item.setSelected(True)

    def _texte_zeichnen(self) -> None:
        """Texte über allem, die Zeichen in der Farbe ihrer Ebene (S27c); verankerte hängen am Werkzeug."""
        s = self.draufsicht.szene
        self.text_items = {}
        for x in self.texte_liste:
            eltern = self.items.get(x.platzierung_id) if x.platzierung_id is not None else None
            if x.code:
                arten = {b.art for b in self.befunde if b.beschriftung_id == x.id}
                item = CodeItem(x.id, QPointF(x.mitte[0], -x.mitte[1]), x.drehung_grad, x, bool(arten & CODE_ROT),
                                "code_feld" in arten, x.platzierung_id, eltern)
            else:
                item = TextItem(x.id, x.objekt.text, QPointF(x.mitte[0], -x.mitte[1]), x.drehung_grad,
                                x.objekt.hoehe_mm, x, x.platzierung_id, eltern)
            if eltern is None:
                s.addItem(item)
            item.setToolTip(self._text_tooltip(x))
            self.text_items[x.id] = item
            if x.id == self.text_gewaehlt:
                item.setSelected(True)

    def _zapfen_zeichnen(self) -> None:
        """Zapfen über allem (Block 131), nur bei „als Einlage“; sonst bleiben sie im Modell, aber unsichtbar (S100).
        Entfällt einer (Befund), ist er rot gestrichelt."""
        s = self.draufsicht.szene
        self.zapfen_items = {}
        if not self.einsatz.boden_einlage:
            return
        rot = {b.zapfen_index for b in self.befunde if b.art == "zapfen"}   # „zapfen_rand“ ist nur ein Hinweis
        rand = {b.zapfen_index for b in self.befunde if b.art == "zapfen_rand"}
        for i, (x, y) in enumerate(self.einsatz.zapfen):
            item = ZapfenItem(i, QPointF(x, -y), i in rot)
            # kurz (höchstens 90 Zeichen), der ganze Befund steht auf der Auswahlseite des Zapfens
            schluessel = "tooltip_entfaellt" if i in rot else "tooltip_rand" if i in rand else "tooltip"
            item.setToolTip(tx(f"einsatz.zapfen.{schluessel}", nummer=i + 1))
            s.addItem(item)
            self.zapfen_items[i] = item
            if i == self.zapfen_gewaehlt:
                item.setSelected(True)

    def _zapfen_sichtbar(self) -> None:
        """Werkzeug „Zapfen“ und seine Aktionen nur bei Farbiger Boden „als Einlage“ (S100); sonst ausgeblendet, ein
        laufender Zapfenmodus endet. Seit Block 135 auch im Bin mit Fächern frei (Block 132 hatte es dort gesperrt),
        wie „Zapfen automatisch“."""
        an = self.einsatz.boden_einlage
        if self.knopf_zapfen.isHidden() == an:
            self.knopf_zapfen.setVisible(an)
            self.zeichenleiste.anordnen()
        self.knopf_zapfen.setEnabled(an)
        self.knopf_zapfen.setToolTip(tx("einsatz.zeichenleiste.zapfen_setzen_tipp"))
        self.aktion_zapfen.setEnabled(an)
        self.aktion_zapfen_auto.setEnabled(an)
        if not an and self.draufsicht.zapfen_modus:
            self.draufsicht.zapfen_modus_setzen(False)

    def _text_tooltip(self, x: em.BeschriftungImBin) -> str:
        if x.code:
            stand = em.code_stand(x.objekt, x.eintrag, self.mindestmodul_mm)
            zeilen = [tx("einsatz.text_tooltip.code", beschriftung_name=em.beschriftung_name(x),
                         kante=zahl(x.objekt.kante), status=stand.status, ebene_text=em.ebene_text(x))]
            if stand.inhalt:
                zeilen.append(tx("einsatz.text_tooltip.inhalt") + stand.inhalt.replace("\n", " | "))
            return "\n".join(zeilen + [b.text for b in self.befunde if b.beschriftung_id == x.id])
        zeilen = [tx("einsatz.text_tooltip.text", beschriftung_name=em.beschriftung_name(x),
                     hoehe=zahl(x.objekt.hoehe_mm), ebene_text=em.ebene_text(x))]
        return "\n".join(zeilen + [b.text for b in self.befunde if b.beschriftung_id == x.id])

    def gelbe_zonen(self) -> set[str]:
        """Zonen, die begrenzt sind oder mit Stufe nicht wirken."""
        return {b.zone_id for b in self.befunde if b.zone_id is not None}

    def _zonen_zeichnen(self) -> None:
        """Zonen als gefärbte Teile (unter Mulden und Formen) und Schnittlinien darüber; beide hängen am Werkzeug."""
        self.zonen_items = {}
        self.linien_items = {}
        gelb = self.gelbe_zonen()
        for z in self.zonen_liste:
            eltern = self.items.get(z.platzierung_id)
            if eltern is None:
                continue
            x, y = z.punkt
            for f in self.formen_liste:                 # eine Form verdeckt die Zahl: über die Form rücken
                u = f.umriss()
                if em._abstaende(np.array([[x, y]]), u, 0.0)[0] > -2.0:
                    oben = (x, float(u[:, 1].max()) + 3.0)
                    if z.umriss is not None and em.zg.abstand_innen(oben, z.umriss)[0] > 1.0:
                        x, y = oben
                    break
            item = ZoneItem(z.id, z.umriss, QPointF(x, -y), stufen_text(z), stufen_farbe(z, 150),
                            z.id in gelb or (z.wirkungslos and z.zone.tiefe_mm > 1e-6), z.platzierung_id, eltern,
                            stufe_null=z.zone.tiefe_mm <= 1e-6)
            item.setToolTip(self._zone_text(z))
            self.zonen_items[z.id] = item
            if z.id == self.zone_gewaehlt:
                item.setSelected(True)
        for t in self.taschen_liste:
            eltern = self.items.get(t.platzierung.id)
            for l in t.platzierung.linien:
                punkte = t.nach_bin(np.array(l.punkte))
                gueltig = self.linien_gueltig.get(l.id, False)
                item = LinieItem(l.id, [QPointF(x, -y) for x, y in punkte], gueltig, t.platzierung.id, eltern)
                item.setToolTip(tx("einsatz.zonen_zeichnen.schnittlinie_tipp",
                                   name=t.eintrag.name) + ("" if gueltig else
                                tx("einsatz.zonen_zeichnen.durchquert_tasche_nicht_ohne_tipp")) + "\n"
                                + linien_ausrichtung_text([(float(x), float(y)) for x, y in punkte]))
                self.linien_items[l.id] = item
                if l.id == self.linie_gewaehlt:
                    item.setSelected(True)

    def _zone_tiefe_text(self, z: em.ZoneImBin) -> str:
        if z.wirkungslos:
            return {"keine_linie": tx("einsatz.zone_tiefe_text.ohne_wirkung_keine_gueltige"),
                    "ausserhalb": tx("einsatz.zone_tiefe_text.ohne_wirkung_bezugspunkt_nicht"),
                    "verdeckt": tx("einsatz.zone_tiefe_text.ohne_wirkung_selben_teil")}[z.grund]
        text = tx("einsatz.zone_tiefe_text.stufe_mm_taschenboden_mm", stufen_text=stufen_text(z),
                  tiefe=zahl(z.tiefe_mm))
        if z.begrenzt:
            text += (tx("einsatz.zone_tiefe_text.oberkante_begrenzt") if z.tiefe_gewuenscht_mm < 0 else
                     tx("einsatz.zone_tiefe_text.begrenzt_gewuenscht_mm", tiefe_gewuenscht=zahl(z.tiefe_gewuenscht_mm)))
        return text

    def _zone_text(self, z: em.ZoneImBin) -> str:
        zeilen = [tx("einsatz.zone_text.zone", zone_name=em.zone_name(z), zone_tiefe_text=self._zone_tiefe_text(z))]
        return "\n".join(zeilen + [b.text for b in self.befunde if b.zone_id == z.id])

    def _form_masse_text(self, f: em.FormImBin) -> str:
        if f.art == em.FORM_KREIS:
            return tx("einsatz.form_masse_text.durchmesser", breite=zahl(f.breite_mm))
        if f.art == em.FORM_SECHSKANT:
            return tx("einsatz.form_masse_text.schluesselweite", breite=zahl(f.breite_mm, 2))
        text = tx("einsatz.form_masse_text.breite_laenge", breite=zahl(f.breite_mm), laenge=zahl(f.laenge_mm))
        if f.art == em.FORM_LANGLOCH:
            return text
        return text + (tx("einsatz.form_masse_text.ecken_mm",
                          eckenradius=zahl(f.eckenradius_mm)) if f.eckenradius_mm > 0 else "")

    def _form_tiefe_text(self, f: em.FormImBin) -> str:
        if f.im_fach:                               # Block 136: Stufe zum Fachboden, Begrenzung steht im Befund
            if f.wirkungslos:
                return tx("einsatz.stufen_text.ohne_wirkung")
            return tx("einsatz.form_tiefe_text.fach", stufen_text=stufen_text(f))
        if f.wirkungslos:
            return tx("einsatz.form_tiefe_text.ohne_wirkung_frei_liegende")
        if f.frei:
            text = tx("einsatz.form_tiefe_text.mm_ab_oberkante_oben", tiefe=zahl(f.tiefe_mm))
        else:
            text = tx("einsatz.form_tiefe_text.stufe_mm_taschenboden_mm", stufen_text=stufen_text(f),
                      tiefe=zahl(f.tiefe_mm))
        if f.begrenzt:
            text += (tx("einsatz.form_tiefe_text.oberkante_begrenzt") if f.tiefe_gewuenscht_mm < 0 else
                     tx("einsatz.form_tiefe_text.begrenzt_gewuenscht_mm", tiefe_gewuenscht=zahl(f.tiefe_gewuenscht_mm)))
        return text

    def _form_text(self, f: em.FormImBin) -> str:
        """Beschreibung einer Form mit ihren Befunden (Hinweis beim Darüberfahren)."""
        zeilen = [tx("einsatz.form_text.form", form_name=em.form_name(f), form_masse_text=self._form_masse_text(f),
                     form_tiefe_text=self._form_tiefe_text(f))]
        return "\n".join(zeilen + [b.text for b in self.befunde if b.form_id == f.id])

    def _mulde_text(self, m: em.Mulde, befunde: bool = True) -> str:
        """Beschreibung einer Griffmulde mit ihren Befunden (Hinweis beim Darüberfahren, Eigenschaften)."""
        wo = tx("einsatz.mulde_text.an_werkzeug", name=m.name) if m.name else tx("einsatz.mulde_text.frei")
        laenge = tx("einsatz.mulde.rund") if m.achslaenge_mm < 1e-6 else tx("einsatz.mulde_text.achse_mm",
                                                                            achslaenge=zahl(m.achslaenge_mm))
        zeilen = [tx("einsatz.mulde_text.griffmulde_mm_breit_mm", wo=wo, breite=zahl(m.breite_mm),
                     tiefe=zahl(m.tiefe_mm), laenge=laenge)]
        if befunde:
            zeilen += [b.text for b in self.befunde if b.mulde_id == m.id]
        return "\n".join(zeilen)

    def _tabelle_fuellen(self) -> None:
        taschen = {t.platzierung.id: t for t in self.taschen_liste}
        self._sperre = True
        try:
            self.tabelle.setRowCount(len(self.einsatz.werkzeuge))
            fett = QFont(self.tabelle.font())
            fett.setBold(True)
            for zeile, p in enumerate(self.einsatz.werkzeuge):
                t = taschen.get(p.id)
                if t is None:
                    zellen = [QTableWidgetItem(tx("einsatz.tabelle_fuellen.fehlt_bibliothek", kennung=p.kennung)),
                              QTableWidgetItem("–"),
                              QTableWidgetItem("–")]
                    zellen[0].setForeground(farbe("warnung"))
                else:
                    offset = self.einsatz.offset_mm if p.offset_mm is None else p.offset_mm
                    name = tx("einsatz.tabelle_fuellen.hoehe_fehlt",
                              name=t.eintrag.name) if t.hoehe_fehlt else t.eintrag.name
                    alt = em.ist_alter_stand(t.eintrag)
                    if alt:
                        name += tx("einsatz.tabelle_fuellen.alter_stand")
                    zellen = [QTableWidgetItem(name), QTableWidgetItem(tx("einsatz.tabelle_fuellen.tiefe",
                                                                          tiefe=zahl(t.tiefe_mm))),
                              QTableWidgetItem(tx("einsatz.tabelle_fuellen.offset", offset=zahl(offset)))]
                    if alt:                                 # Block 109
                        zellen[0].setForeground(farbe("warnung"))
                        zellen[0].setToolTip(tx("einsatz.tabelle_fuellen.fehlt_bibliothek_einsatz_rechnet_tipp")
                                             if getattr(t.eintrag, "_fehlt", False) else
                                             tx("einsatz.tabelle_fuellen.bibliothek_geaendert_nicht_uebernommen_tipp"))
                    if t.hoehe_fehlt:
                        zellen[0].setForeground(farbe("warnung"))
                        zellen[0].setToolTip(tx("einsatz.tabelle_fuellen.hoehe_fehlt_taschentiefe_mm_tipp",
                                                tiefe_ohne_hoehe=zahl(em.TIEFE_OHNE_HOEHE_MM)))
                    for zelle, eigen in ((zellen[1], t.tiefe_ueberschrieben), (zellen[2], t.offset_ueberschrieben)):
                        if eigen:
                            zelle.setFont(fett)
                            zelle.setForeground(farbe("akzent"))
                            zelle.setToolTip(tx("einsatz.tabelle_fuellen.eigener_wert_standard_setzt_tipp"))
                for spalte, zelle in enumerate(zellen):
                    zelle.setData(ROLLE_ID, p.id)
                    self.tabelle.setItem(zeile, spalte, zelle)
            self.tabelle.clearSelection()
            for zeile, p in enumerate(self.einsatz.werkzeuge):
                if p.id == self.gewaehlt:
                    self.tabelle.selectRow(zeile)
        finally:
            self._sperre = False

    def _felder_fuellen(self) -> None:
        e = self.einsatz
        l = e.loecher or gm.Loecher(magnete=False, schrauben=False)
        self._sperre = True
        try:
            self.feld_name.setText(e.name)
            self.feld_breite.setValue(e.breite)
            self.feld_tiefe.setValue(e.tiefe)
            self.schalter_groesse.setChecked(e.groesse_automatisch)
            self.feld_hoehe.setValue(e.hoehe or 0)
            self.schalter_lippe.setChecked(e.lippe)
            self.schalter_magnete.setChecked(l.magnete)
            self.feld_magnet_d.setValue(l.magnet_durchmesser_mm)
            self.feld_magnet_t.setValue(l.magnet_tiefe_mm)
            self.schalter_schrauben.setChecked(l.schrauben)
            self.feld_schraube_d.setValue(l.schraube_durchmesser_mm)
            self.feld_schraube_t.setValue(l.schraube_tiefe_mm)
            for f in (self.feld_magnet_d, self.feld_magnet_t):
                f.setEnabled(l.magnete)
            for f in (self.feld_schraube_d, self.feld_schraube_t):
                f.setEnabled(l.schrauben)
            self.auswahl_muster.setCurrentIndex(max(0, self.auswahl_muster.findData(l.muster.value)))
            self.auswahl_muster.setEnabled(l.magnete or l.schrauben_wirksam)
            self._magnetfelder_fuellen(l)                   # Einbau, Boden darunter, Pause (Block 146)
            self._bauart_fuellen()
            self.feld_boden.setValue(e.boden_mm)
            self.feld_taschentiefe.setValue(e.tiefe_mm or 0.0)
            self.feld_offset.setValue(e.offset_mm)
            self.feld_fase.setValue(e.fase_mm)
            self.feld_steg.setValue(e.steg_mm)
            self.schalter_werkzeuglinie.setChecked(e.werkzeuglinie)        # Block 144
            self.feld_linie_breite.setValue(e.linie_breite_mm)
            self.feld_linie_abstand.setValue(e.linie_abstand_mm)
            mit_linie = sum(1 for t_ in self.taschen_liste if t_.linie is not None)
            self.label_linie_anzahl.setText(tx("einsatz.werkzeuglinie.anzahl", anzahl=mit_linie, n=len(self.taschen_liste)))
            self._schriftfelder_fuellen()
            for seite, u in zip(gm.SEITEN, e.ueberstand_tupel):
                self.felder_ueberstand[seite].setValue(u)
            for seite, u, art in zip(gm.SEITEN, e.ueberstand_tupel, e.unterseite_tupel):
                auswahl = self.auswahl_unterseite[seite]
                auswahl.setCurrentIndex(max(0, auswahl.findData(art)))
                auswahl.setEnabled(u > 0)
            bett = self.druckbett
            self.label_druckbett.setText(tx("einsatz.felder_fuellen.druckbett", breite=sprache.zahl(bett.breite_mm, 3,
                                                                                               kuerzen=True),
                                            tiefe=sprache.zahl(bett.tiefe_mm, 3, kuerzen=True)))
            self.label_druckbett.setToolTip(tx("einsatz.felder_fuellen.einstellen_optionen_zahnrad_oben_tipp",
                                               name=dr.anzeigename(bett.name)))

            p = e.platzierung(self.gewaehlt) if self.gewaehlt else None
            t = next((t for t in self.taschen_liste if p is not None and t.platzierung.id == p.id), None)
            for w in self.detail_felder:
                w.setEnabled(p is not None)
            if p is None:
                self.label_gewaehlt.setText(tx("einsatz.felder_fuellen.kein_werkzeug_gewaehlt"))
            else:
                self.label_gewaehlt.setText(t.eintrag.name if t is not None else tx("einsatz.felder_fuellen.fehlt",
                                                                                    kennung=p.kennung))
                self.feld_x.setValue(p.x_mm)
                self.feld_y.setValue(p.y_mm)
                self.feld_drehung.setValue(p.drehung_grad % 360)
                self.feld_wz_tiefe.setValue(t.tiefe_mm if t is not None else (p.tiefe_mm or 0.5))
                self.feld_wz_offset.setValue(e.offset_mm if p.offset_mm is None else p.offset_mm)
                self.feld_wz_tiefe.setEnabled(t is not None)
                self.feld_wz_offset.setEnabled(t is not None)
                self.knopf_standard.setEnabled(self._abw_tasche(p))
            self._werkzeughoehen_fuellen(t)
            self._linienfelder_fuellen(p, t)
            self.knopf_als_standard.setEnabled(p is not None and t is not None
                                               and bool(p.formen or p.linien or p.zonen or p.beschriftungen))
            # eigener Wert fett wie in der Liste
            for feld, eigen in ((self.feld_wz_tiefe, p is not None and p.tiefe_mm is not None),
                                (self.feld_wz_offset, p is not None and p.offset_mm is not None),
                                (self.schalter_wz_linie, p is not None and p.linie is not None),
                                (self.feld_wz_linie_breite, p is not None and p.linie_breite_mm is not None),
                                (self.feld_wz_linie_abstand, p is not None and p.linie_abstand_mm is not None)):
                schrift = QFont(feld.font())
                schrift.setBold(eigen)
                feld.setFont(schrift)
            self._fasenfelder_fuellen()
            self._muldenfelder_fuellen()
            self._formfelder_fuellen()
            self._zonenfelder_fuellen()
            self._textfelder_fuellen()
            self._zapfenfelder_fuellen()
            self.knopf_export.setEnabled(True)
            self._faecherfelder_fuellen()
            self._faecher_sperren()
            self._kurzfassungen_setzen()
            self._auswahl_seite_zeigen()
        finally:
            self._sperre = False

    def _werkzeughoehen_fuellen(self, t: Tasche | None) -> None:
        """Graue Zeilen unter den Tiefenfeldern (Nacharbeit Block 146): in „Taschen“ die wirksamen Höhen aller Werkzeuge
        des Einsatzes, im Reiter „Auswahl“ die des gewählten Werkzeugs (`t`, die Tasche, mit der es aufgelöst wurde),
        dazu die abweichende Höhe der Bibliothek."""
        alle = werkzeughoehe_text(getattr(x.eintrag, "hoehe_mm", None) for x in self.taschen_liste)
        self.label_taschen_hoehe.setText(alle)
        self.label_taschen_hoehe.setVisible(bool(alle))
        einzeln = ""
        if t is not None:
            bib = self._eintraege().get(t.platzierung.kennung)
            einzeln = werkzeug_hoehe_text(getattr(t.eintrag, "hoehe_mm", None),
                                          *(() if bib is None else (bib.hoehe_mm,)))
        self.label_wz_hoehe.setText(einzeln)
        self.label_wz_hoehe.setVisible(bool(einzeln))

    # Inspektor: Reiter und Seiten (Block 116)

    def _reiter_zeigen(self, index: int) -> None:
        """Reiter 0 „Einsatz“ oder 1 „Auswahl“ zeigen (Segmente.waehlen sendet nichts, deshalb hier beides)."""
        self.inspektor_reiter.waehlen(index)
        weg = self.seite_auswahl if index == 0 else self.seite_einsatz
        fokus = QApplication.focusWidget()
        fokus_weg = fokus is not None and (fokus is weg or weg.isAncestorOf(fokus))
        self.seite_einsatz.setVisible(index == 0)
        self.seite_auswahl.setVisible(index == 1)
        if fokus_weg:                  # der Fokus läge sonst auf einem versteckten Feld bzw. spränge in den Kopf
            self.draufsicht.setFocus()

    def _auswahl_art(self) -> tuple[str, object]:
        """Art und Kennung der Auswahl, in derselben Reihenfolge wie Entfernen; die Art wählt die Seite im Reiter
        „Auswahl“ (mehrfach, wand, fach, oeffnung, text, code, mulde, form, linie, zone, werkzeug, nichts)."""
        if self._mehrfach_aktiv():                  # auch mehrere gleicher Art, nur nicht Werkzeuge allein
            return "mehrfach", tuple(self.auswahl_paare())
        if self.wand_gewaehlt is not None and self.wand_ids():
            return "wand", (self.wand_gewaehlt, self.wand_einzeln)
        if self.fach_gewaehlt is not None and self.plan_aktuell() is not None:
            return "fach", self.fach_gewaehlt
        if self.oeffnung_ids:
            return "oeffnung", frozenset(self.oeffnung_ids)
        if self.text_gewaehlt is not None:
            x = next((x for x in self.texte_liste if x.id == self.text_gewaehlt), None)
            return ("code" if x is not None and x.code else "text"), self.text_gewaehlt
        if self.mulde_gewaehlt is not None:
            return "mulde", self.mulde_gewaehlt
        if self.form_gewaehlt is not None:
            return "form", self.form_gewaehlt
        if self.linie_gewaehlt is not None:
            return "linie", self.linie_gewaehlt
        if self.zone_gewaehlt is not None:
            return "zone", self.zone_gewaehlt
        if self.zapfen_gewaehlt is not None:
            return "zapfen", self.zapfen_gewaehlt
        if self.gewaehlt is not None:
            return "werkzeug", self.gewaehlt
        return "nichts", None

    def _auswahl_seite_setzen(self, art: str) -> None:
        seite = {"fach": "wand", "linie": "zone"}.get(art, art)
        for name, w in self.auswahl_seiten.items():
            w.setVisible(name == seite)
        self.inspektor_reiter.text_setzen(1, tx("einsatz.auswahl_seite_setzen.auswahl", auswahl=auswahl_namen()[art]))

    def _auswahl_seite_zeigen(self) -> None:
        """Seite des Reiters „Auswahl“ nach der Auswahl. Wechselt die Auswahl, springt der Reiter auf „Auswahl“, bei
        Abwahl zurück auf „Einsatz“; sonst bleibt der Reiter, den der Nutzer gewählt hat."""
        art, kennung = self._auswahl_art()
        self._auswahl_seite_setzen(art)
        if art == "wand":
            self.label_wand_titel.setText(tx("einsatz.auswahl_seite_zeigen.wand"))
        elif art == "fach":
            self.label_wand_titel.setText(tx("einsatz.auswahl_seite_zeigen.fach"))
        self.scoop_bereich.setVisible(art == "fach")
        if art == "mehrfach":
            self._mehrfach_fuellen(kennung)
        namen = auswahl_namen()
        self.chip_wand.setText(namen[art] if art in ("wand", "fach") else namen["wand"])
        self.chip_zone.setText(namen[art] if art in ("zone", "linie") else namen["zone"])
        schluessel = (art, kennung)
        if schluessel != self._auswahl_schluessel:
            self._auswahl_schluessel = schluessel
            if not self._reiter_halten:
                self._reiter_zeigen(0 if art == "nichts" else 1)

    def _kurzfassungen_setzen(self) -> None:
        """Kurzfassung rechts im Kopf jeder Gruppe des Reiters „Einsatz“."""
        e = self.einsatz
        l = e.loecher or gm.Loecher(magnete=False, schrauben=False)
        g = self.gruppen
        hoehe = tx("einsatz.kurzfassungen_setzen.hoehe_automatisch") if e.hoehe is None else tx("einsatz.kurzfassungen_setzen.hoehe", hoehe=e.hoehe)
        g["bauart"].kurz_setzen(tx("einsatz.flach.flach") if e.flach else tx("einsatz.flach.gridfinity"))
        if e.flach:                                 # Block 146: Außenmaß und Höhe in mm
            b, t_ = e.aussen_mm
            g["groesse"].kurz_setzen(tx("einsatz.flach.groesse_kurz" + ("_auto" if e.groesse_automatisch else ""),
                                        breite=_mm_kurz(b), tiefe=_mm_kurz(t_),
                                        hoehe=_mm_kurz(em.oberkante_mm(e, self.taschen_liste))))
        else:
            g["groesse"].kurz_setzen(tx("einsatz.kurzfassungen_setzen.groesse", breite=e.breite, tiefe=e.tiefe,
                                        hoehe=hoehe))
        self.farben.aktualisieren()                 # Gruppe „Farben“: Zähler der Formen und Kurzfassung (Block 140)
        an, aus = tx("einsatz.kurz.an"), tx("einsatz.kurz.aus")
        if l.eingedrueckt:                          # Block 146: eingedruckt mit der Höhe der Pause
            from . import drucken
            pause = zahl(drucken.pause_print_z(l))
            if e.flach:
                n = len(em.schale(e, self.taschen_liste).lochpositionen())
                g["fuss"].kurz_setzen(tx("einsatz.magnete.kurz_flach", n=n, hoehe=pause))
            else:
                g["fuss"].kurz_setzen(tx("einsatz.magnete.kurz", hoehe=pause))
        else:
            g["fuss"].kurz_setzen(tx("einsatz.kurz.loecher", magnete=an if l.magnete else aus,
                                     schrauben=an if l.schrauben else aus))
        g["taschen"].kurz_setzen(tx("einsatz.kurzfassungen_setzen.offset_fase_steg", offset=zahl(e.offset_mm),
                                    fase=zahl(e.fase_mm), steg=zahl(e.steg_mm)))
        g["ueberstand"].kurz_setzen(em.ueberstand_text(e.ueberstand) if e.mit_ueberstand else tx("einsatz.kurzfassungen_setzen.kein_ueberstand"))
        plan = self.plan_aktuell()
        if plan is None:
            g["faecher"].kurz_setzen(tx("einsatz.kurzfassungen_setzen.keine_faecher"))
        else:
            n = len(plan.felder())
            g["faecher"].kurz_setzen(tx("einsatz.anzahl.faecher", n=n))
        bett = self.druckbett
        fotos = tx("einsatz.kurz.fotos", deckkraft=self.deckkraft) if self.bilder_an else tx("einsatz.kurz.fotos_aus")
        g["anzeige"].kurz_setzen(tx("einsatz.kurzfassungen_setzen.druckbett_x_mm",
                                    breite=sprache.zahl(bett.breite_mm, 3, kuerzen=True),
                                    tiefe=sprache.zahl(bett.tiefe_mm, 3, kuerzen=True), fotos=fotos))
        g["beschriftung"].kurz_setzen(self.auswahl_schrift.currentText())
        g["werkzeuge"].kurz_setzen(str(len(e.werkzeuge)))
        self._experten_hinweis()                    # „● angepasst“ und Hinweiszeile (Block 144)

    def _linienfelder_fuellen(self, p: Platzierung | None, t: Tasche | None) -> None:
        """Werkzeuglinie des gewählten Werkzeugs (Block 144): Zeilen nur bei einem Werkzeug mit Linienebene, gesperrt
        ohne mitgedruckten Farbboden, gelber Hinweis bei einer Breite unter dem Mindestmodul des Druckers."""
        hat = p is not None and t is not None and t.linie is not None
        self.bereich_wz_linie.setVisible(hat)
        if not hat:
            self.huelle_wz_linie_hinweis.setVisible(False)
            return
        e = self.einsatz
        an, breite, abstand = em.linie_werte(e, p)
        self.schalter_wz_linie.setChecked(an)
        self.feld_wz_linie_breite.setValue(breite)
        self.feld_wz_linie_abstand.setValue(abstand)
        farbig = e.boden_farbig
        for feld, tipp in ((self.schalter_wz_linie, "einsatz.werkzeuglinie.werkzeug_tipp"),
                           (self.feld_wz_linie_breite, "einsatz.werkzeuglinie.breite_tipp"),
                           (self.feld_wz_linie_abstand, "einsatz.werkzeuglinie.abstand_tipp")):
            feld.setEnabled(farbig)
            feld.setToolTip(tx(tipp) if farbig else tx("einsatz.werkzeuglinie.nur_farbig_tipp"))
        schmal = farbig and an and breite < self.mindestmodul_mm - 1e-9
        if schmal:
            self.label_wz_linie_hinweis.setText(tx("einsatz.werkzeuglinie.schmal", breite=zahl(breite),
                                                   mindest=zahl(self.mindestmodul_mm)))
        self.huelle_wz_linie_hinweis.setVisible(schmal)

    def _fasenfelder_fuellen(self) -> None:
        """Fase der gewählten Öffnungen; eigener Wert fett. Läuft unter `_sperre`."""
        gewaehlt = self.oeffnungen_gewaehlt
        self.feld_oeffnung_fase.setEnabled(bool(gewaehlt))
        self.knopf_oeffnung_standard.setEnabled(any(o.eigen for o in gewaehlt))
        if not gewaehlt:
            self.label_oeffnung.setText(tx("einsatz.fasenfelder_fuellen.keine_oeffnung_gewaehlt"))
        elif len(gewaehlt) == 1:
            self.label_oeffnung.setText(tx("einsatz.fasenfelder_fuellen.oeffnung", name=gewaehlt[0].name))
        else:
            self.label_oeffnung.setText(tx("einsatz.anzahl.oeffnungen", n=len(gewaehlt)))
        self.feld_oeffnung_fase.setValue(gewaehlt[0].fase_mm if gewaehlt else self.einsatz.fase_mm)
        schrift = QFont(self.feld_oeffnung_fase.font())
        schrift.setBold(any(o.eigen for o in gewaehlt))
        self.feld_oeffnung_fase.setFont(schrift)

    def _muldenfelder_fuellen(self) -> None:
        """Werte der gewählten Griffmulde; wirksame Tiefe und Befunde darunter. Läuft unter `_sperre`."""
        m = next((m for m in self.mulden_liste if m.id == self.mulde_gewaehlt), None)
        for w in self.mulden_felder:
            w.setEnabled(m is not None)
        eigen = m is not None and m.griffmulde.tiefe_mm is not None
        if m is None:
            self.label_mulde.setText(tx("einsatz.muldenfelder_fuellen.keine_griffmulde_gewaehlt"))
            self.label_mulde_info.setText("")
        else:
            g = m.griffmulde
            self.label_mulde.setText(tx("einsatz.muldenfelder_fuellen.griffmulde",
                                        name=m.name) if m.name else tx("einsatz.muldenfelder_fuellen.griffmulde_frei"))
            self.feld_mulde_breite.setValue(g.breite_mm)
            self.feld_mulde_laenge.setValue(round(m.achslaenge_mm))
            self.feld_mulde_winkel.setValue(achsenwinkel(m.a, m.b))
            self.feld_mulde_winkel.setEnabled(m.achslaenge_mm >= 1e-6)    # runde Mulde: kein Winkel
            self.feld_mulde_tiefe.setValue(g.tiefe_mm or 0.0)
            self.feld_mulde_rundung.setValue(g.rundung_mm)
            self.knopf_mulde_tiefe.setEnabled(eigen)
            text = tx("einsatz.muldenfelder_fuellen.wirksam_mm_tief", tiefe=zahl(m.tiefe_mm))
            zu_tief = any(b.art == "mulde" and b.mulde_id == m.id for b in self.befunde)
            if m.begrenzt and zu_tief:              # sonst hebt die Farbschicht sie an (Block 132, Hinweis darunter)
                text += tx("einsatz.muldenfelder_fuellen.begrenzt_gewuenscht_mm",
                           tiefe_gewuenscht=zahl(m.tiefe_gewuenscht_mm))
            text += tx("einsatz.muldenfelder_fuellen.rund") if m.achslaenge_mm < 1e-6 else tx("einsatz.muldenfelder_fuellen.achse_mm", achslaenge=zahl(m.achslaenge_mm))
            zeilen = [text] + [b.text for b in self.befunde if b.mulde_id == m.id]
            self.label_mulde_info.setText("\n".join(zeilen))
        schrift = QFont(self.feld_mulde_tiefe.font())
        schrift.setBold(eigen)
        self.feld_mulde_tiefe.setFont(schrift)

    def _formfelder_fuellen(self) -> None:
        """Werte der gewählten Form; Stufe, absolute Tiefe und Befunde darunter. Läuft unter `_sperre`."""
        f = next((f for f in self.formen_liste if f.id == self.form_gewaehlt), None)
        for w in self.form_felder:
            w.setEnabled(f is not None)
        self._form_farbig_fuellen()
        if f is None:
            for w in (self.label_form_laenge, self.feld_form_laenge):
                w.setVisible(True)
            self.label_form.setText(tx("einsatz.formfelder_fuellen.keine_form_gewaehlt"))
            self.label_form_info.setText("")
            self._form_scoop_fuellen(None)
            return
        g = f.form
        rechteck = f.art == em.FORM_RECHTECK
        zwei_masse = not em.form_einmassig(f.art)
        self.label_form.setText(em.form_name(f))
        self.label_form_masse.setText({em.FORM_KREIS: "Ø",
                                       em.FORM_SECHSKANT: tx("einsatz.formfelder_fuellen.sw")}.get(f.art,
                                                                                                   tx("einsatz.formbereich.breite")))
        self.feld_form_breite.setValue(g.breite_mm)
        self.feld_form_laenge.setValue(f.laenge_mm)
        self.feld_form_laenge.setEnabled(zwei_masse and not g.seiten_gleich)
        for w in (self.label_form_laenge, self.feld_form_laenge):
            w.setVisible(zwei_masse)
        self.feld_form_radius.setValue(f.eckenradius_mm if f.art == em.FORM_LANGLOCH else g.eckenradius_mm)
        self.schalter_form_gleich.setChecked(g.seiten_gleich)
        self.feld_form_drehung.setValue(round(f.drehung_grad, 1) % 360)
        for w in (self.feld_form_radius, self.schalter_form_gleich):
            w.setEnabled(rechteck)
        self.feld_form_drehung.setEnabled(em.form_drehbar(f.art))
        if f.im_fach:                               # Block 136: ab dem Fachboden, vertieft oder erhöhend
            self.feld_form_hoehe.setRange(-200.0, 200.0)
            self.feld_form_hoehe.setToolTip(tx("einsatz.formfelder_fuellen.fach_hoehe_tipp"))
            self.feld_form_hoehe.setValue(hoehe_aus_wirkung(g.erhoehend, g.tiefe_mm))
        elif f.frei:
            self.feld_form_hoehe.setRange(-200.0, -0.1)
            self.feld_form_hoehe.setToolTip(tx("einsatz.formfelder_fuellen.frei_liegende_formen_wirken_tipp"))
            self.feld_form_hoehe.setValue(-g.tiefe_mm)
        else:
            self.feld_form_hoehe.setRange(-200.0, 200.0)
            self.feld_form_hoehe.setToolTip(tx("einsatz.hoehe_tipp_form"))
            self.feld_form_hoehe.setValue(hoehe_aus_wirkung(g.erhoehend, g.tiefe_mm))
        zeilen = [self._form_tiefe_text(f)] + [b.text for b in self.befunde if b.form_id == f.id]
        self.label_form_info.setText("\n".join(zeilen))
        self._form_scoop_fuellen(f)

    def _textfelder_fuellen(self) -> None:
        """Werte des gewählten Texts mit Ebene und Befunden. Läuft unter `_sperre`."""
        x = next((x for x in self.texte_liste if x.id == self.text_gewaehlt), None)
        code = x is not None and x.code
        self.text_panel.setVisible(not code)
        self.code_panel.setVisible(code)
        if code:
            self._codefelder_fuellen(x)
            x = None                                # Textfelder leer und gesperrt
        for w in self.text_felder:
            w.setEnabled(x is not None)
        if x is None:
            self.label_text.setText(tx("einsatz.textfelder_fuellen.kein_text_gewaehlt"))
            self.label_text_ebene.setText("")
            if not self.feld_text.hasFocus():
                self.feld_text.setPlainText("")
            return
        self.label_text.setText(em.beschriftung_name(x))
        if self.feld_text.toPlainText() != x.objekt.text and not self.feld_text.hasFocus():
            self.feld_text.setPlainText(x.objekt.text)
        self.feld_text_hoehe.setValue(x.objekt.hoehe_mm)
        self.feld_text_drehung.setValue(round(x.drehung_grad) % 360)
        self.auswahl_text_schrift.wert_setzen(x.objekt.schriftart, getattr(x.objekt, "schriftdatei", ""))
        zeilen = [tx("einsatz.textfelder_fuellen.ebene",
                     ebene_text=em.ebene_text(x))] + [b.text for b in self.befunde if b.beschriftung_id == x.id]
        self.label_text_ebene.setText("\n".join(zeilen))

    def _codefelder_fuellen(self, x: em.BeschriftungImBin) -> None:
        """Felder, Kante, Drehung und Module des gewählten Codes, dazu Ebene und Befunde. Läuft unter `_sperre`."""
        stand = em.code_stand(x.objekt, x.eintrag, self.mindestmodul_mm)
        self.label_code.setText(em.beschriftung_name(x))
        for f, k in self.code_kaestchen.items():
            k.setChecked(f in x.objekt.felder)
        self.feld_code_kante.setValue(x.objekt.kante)
        self.kaestchen_code_auto.setChecked(x.objekt.kante_auto)
        self.feld_code_drehung.setValue(round(x.drehung_grad) % 360)
        self.label_code_status.setText(stand.status)
        rot = any(b.art in CODE_ROT for b in self.befunde if b.beschriftung_id == x.id) or x.ueber_kante
        self.label_code_status.setProperty("rolle", "fehler" if rot else "warnung" if stand.fehlt_text else "wert")
        self.label_code_status.style().unpolish(self.label_code_status)
        self.label_code_status.style().polish(self.label_code_status)
        zeilen = [tx("einsatz.codefelder_fuellen.ebene",
                     ebene_text=em.ebene_text(x))] + [b.text for b in self.befunde if b.beschriftung_id == x.id]
        if stand.inhalt:
            zeilen.append(tx("einsatz.codefelder_fuellen.inhalt") + stand.inhalt.replace("\n", " | "))
        self.label_code_info.setText("\n".join(zeilen))

    def _zonenfelder_fuellen(self) -> None:
        """Werte der gewählten Zone oder Angaben zur gewählten Linie. Läuft unter `_sperre`."""
        z = next((z for z in self.zonen_liste if z.id == self.zone_gewaehlt), None)
        for w in self.zonen_felder:
            w.setEnabled(z is not None)
        self.knopf_linie_entfernen.setEnabled(self.linie_gewaehlt is not None)
        if z is None:
            if self.linie_gewaehlt is not None:
                gueltig = self.linien_gueltig.get(self.linie_gewaehlt, False)
                self.label_zone.setText(tx("einsatz.zonenfelder_fuellen.schnittlinie"))
                hinweis = (tx("einsatz.zonenfelder_fuellen.teilt_tasche_punkte_griffen") if gueltig else
                           tx("einsatz.zonenfelder_fuellen.erreicht_tasche_nicht_ohne"))
                punkte = self._linie_im_bin(self.linie_gewaehlt)
                self.label_zone_info.setText(hinweis + ("\n" + linien_ausrichtung_text(punkte) if punkte else ""))
            else:
                self.label_zone.setText(tx("einsatz.zonenfelder_fuellen.keine_zone_gewaehlt"))
                self.label_zone_info.setText("")
            return
        self.label_zone.setText(em.zone_name(z))
        self.feld_zone_hoehe.setValue(hoehe_aus_wirkung(z.zone.erhoehend, z.zone.tiefe_mm))
        zeilen = [self._zone_tiefe_text(z)] + [b.text for b in self.befunde if b.zone_id == z.id]
        self.label_zone_info.setText("\n".join(zeilen))

    def _befunde_zeigen(self) -> None:
        e = self.einsatz
        liste = self.taschen_liste
        s = em.schale(e, liste)
        b, t = e.aussen_mm
        hoehe = (tx("einsatz.befunde.hoehe_automatisch", hoehe=s.hoehe) if e.hoehe is None else
                 tx("einsatz.befunde.hoehe", hoehe=s.hoehe))
        ueber = tx("einsatz.befunde_zeigen.ueberstand",
                   ueberstand_text=em.ueberstand_text(e.ueberstand)) if e.mit_ueberstand else ""
        inhalt = tx("einsatz.anzahl.werkzeuge", n=len(e.werkzeuge))
        if e.faecher is not None:
            inhalt = tx("einsatz.anzahl.faecher", n=len(e.faecher.felder()))
        if e.flach:                                 # Block 146: Maße in mm, ohne Einheiten und Überstand
            self.label_masse.setText(tx("einsatz.flach.masse" + ("_auto" if e.flach_hoehe_mm is None else ""),
                                        b=_mm_kurz(b), t=_mm_kurz(t), hoehe=_mm_kurz(s.oberkante_mm),
                                        gesamthoehe=_mm_kurz(s.gesamthoehe_mm), inhalt=inhalt))
        else:
            self.label_masse.setText(tx("einsatz.befunde.masse", breite=e.breite, tiefe=e.tiefe, b=zahl(b), t=zahl(t),
                                        hoehe=hoehe, gesamthoehe=zahl(s.gesamthoehe_mm), inhalt=inhalt) + ueber)
        teile = [f"• {b.text}" for b in self.befunde]
        if self.ladefehler:
            teile.append("• " + tx("einsatz.befunde.ladefehler", n=len(self.ladefehler)))
        self.label_befunde.setText("\n".join(teile))
        self.rahmen_befunde.setVisible(bool(teile))
        name = self.pfad.name if self.pfad is not None else tx("einsatz.befunde.nicht_gespeichert")
        self.label_datei.setText(tx("einsatz.befunde.datei_geaendert" if self.geaendert else "einsatz.befunde.datei",
                                    name=e.name, datei=name))

    @property
    def geaendert(self) -> bool:
        return self.einsatz.nach_json() != self._gespeichert

    # Auswahl

    def _auswahl_zeigen(self) -> None:
        """`gewaehlt` und `mulde_gewaehlt` in die Szene übernehmen, Griffe, Liste und Felder nachziehen. Ist etwas
        anderes gewählt, gilt ein gewählter Zapfen nicht mehr (Block 131; `zapfen_waehlen` wählt alles andere ab)."""
        if self.oeffnung_ids or any(x is not None for x in (
                self.gewaehlt, self.mulde_gewaehlt, self.form_gewaehlt, self.linie_gewaehlt, self.zone_gewaehlt,
                self.text_gewaehlt, self.wand_gewaehlt, self.fach_gewaehlt)):
            self.zapfen_gewaehlt = None
        self._sperre = True
        try:
            for index, item in self.zapfen_items.items():
                item.setSelected(index == self.zapfen_gewaehlt)
            for gewaehlt, items in ((self.gewaehlt, self.items), (self.mulde_gewaehlt, self.mulden_items),
                                    (self.form_gewaehlt, self.form_items), (self.linie_gewaehlt, self.linien_items),
                                    (self.zone_gewaehlt, self.zonen_items), (self.text_gewaehlt, self.text_items)):
                for item_id, item in items.items():
                    item.setSelected(item_id == gewaehlt)
            if self._gruppen_ergaenzen():           # ein Mitglied gewählt: die ganze Gruppe (Spur B)
                self._felder_aus_auswahl()
            self._gruppen_rahmen_stil()
        finally:
            self._sperre = False
        self._oeffnungen_zeichnen()
        self._faecher_zeigen()
        self.draufsicht.griff_aktualisieren()
        self._tabelle_fuellen()
        self._felder_fuellen()

    @property
    def oeffnungen_gewaehlt(self) -> list[em.Oeffnung]:
        return [o for o in self.oeffnungen_liste if self.oeffnung_ids & set(o.ids)]

    def oeffnung_waehlen(self, kennung: str | None, mehrfach: bool = False) -> None:
        """Öffnung wählen, zu der das Element mit dieser id gehört (Kante angeklickt, S24); `mehrfach` (Strg) nimmt
        sie zur Auswahl hinzu oder wieder heraus. Andere Auswahlen gelten dann nicht mehr."""
        o = em.oeffnung_suchen(self.oeffnungen_liste, kennung) if kennung else None
        if not expertenmodus_aktiv():               # Block 144: Öffnungen nur im Expertenmodus wählbar
            o = None
        if o is None:
            if not mehrfach:
                self.oeffnung_ids = set()
        elif mehrfach and self.oeffnung_ids & set(o.ids):
            self.oeffnung_ids -= set(o.ids)
        elif mehrfach:
            self.oeffnung_ids |= set(o.ids)
        else:
            self.oeffnung_ids = set(o.ids)
        if self.oeffnung_ids:
            self._faecher_abwaehlen()
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = None
            self.linie_gewaehlt = self.zone_gewaehlt = self.text_gewaehlt = None
        self._auswahl_zeigen()

    def _oeffnungen_zeichnen(self) -> None:
        """Gewählte Öffnungen hervorheben: Umriss in der Draufsicht, Kante in der 3D-Vorschau."""
        s = self.draufsicht.szene
        for item in self.oeffnung_items:
            if shiboken6.isValid(item) and item.scene() is s:
                s.removeItem(item)
        self.oeffnung_items = []
        stift = QPen(farbe("akzent"), 3.0)
        stift.setCosmetic(True)
        linien = []
        oben = None
        gewaehlt = self.oeffnungen_gewaehlt
        if gewaehlt:
            try:
                oben = em.schale(self.einsatz, self.taschen_liste).oberkante_mm
            except ValueError:
                oben = None
        for o in gewaehlt:
            for aussen, loecher in o.umrisse:
                for umriss in [aussen] + list(loecher):
                    pfad = _pfad(umriss)
                    pfad.closeSubpath()
                    item = QGraphicsPathItem(pfad)
                    item.setPen(stift)
                    item.setBrush(Qt.NoBrush)
                    item.setZValue(8)
                    item.setAcceptedMouseButtons(Qt.NoButton)
                    s.addItem(item)
                    self.oeffnung_items.append(item)
                    if oben is not None:
                        u = np.asarray(umriss, dtype=float)
                        linien.append(np.column_stack([u, np.full(len(u), oben)]))
        self.vorschau.ansicht.markierungen_setzen(linien)

    def _oeffnung_am_punkt(self, x: float, y: float, z: float) -> em.Oeffnung | None:
        """Öffnung, an deren Kante der Punkt im Netz liegt (nahe der Oberkante), sonst None. ValueError, wenn sich
        die Schale nicht rechnen lässt. Im einfachen Modus keine (Block 144)."""
        if not expertenmodus_aktiv():
            return None
        oben = em.schale(self.einsatz, self.taschen_liste).oberkante_mm
        beste = None
        if self.oeffnungen_liste and oben - em.fase_groesste(self.einsatz) - 1.0 <= z <= oben + 0.5:
            p = np.array([[x, y]])
            abstand_beste = math.inf
            for o in self.oeffnungen_liste:
                d = float(o.abstand(p)[0])
                if -max(o.fase_mm, 1.0) - 0.5 <= d <= 1.0 and abs(d) < abstand_beste:
                    beste, abstand_beste = o, abs(d)
        return beste

    def _vorschau_angeklickt(self, x: float, y: float, z: float, mehrfach: bool) -> None:
        """Klick in der 3D-Vorschau: getroffener Punkt im Netz; liegt er nahe der Oberkante an einer Öffnung, wählt er
        sie (S24)."""
        try:
            beste = self._oeffnung_am_punkt(x, y, z)
        except ValueError:
            return
        if beste is None and mehrfach:
            return
        self.oeffnung_waehlen(beste.kennung if beste is not None else None, mehrfach)

    def oeffnung_fase_setzen(self, wert_mm: float | None) -> bool:
        """Fase der gewählten Öffnungen setzen (None: Standard des Einsatzes), ein Schritt im Verlauf."""
        gewaehlt = self.oeffnungen_gewaehlt
        if not gewaehlt:
            return False
        wert = None if wert_mm is None else min(max(float(wert_mm), 0.0), FASE_MAX_MM)

        def wirkung(e: Einsatz) -> None:
            for o in gewaehlt:
                em.oeffnung_fase_setzen(e, o, wert)

        return self._aendern(tx("einsatz.schritt.fase_standard") if wert is None else tx("einsatz.schritt.fase_aendern"), wirkung)

    def waehlen(self, id: str | None) -> None:
        """Werkzeug wählen; eine gewählte Griffmulde oder Form ist dann nicht mehr gewählt."""
        if id is not None and all(p.id != id for p in self.einsatz.werkzeuge):
            id = None
        if id is not None:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
        self.gewaehlt = id
        self.mulde_gewaehlt = None
        self.form_gewaehlt = None
        self.linie_gewaehlt = None
        self.zone_gewaehlt = None
        self.text_gewaehlt = None
        self._auswahl_zeigen()

    def mulde_waehlen(self, id: str | None) -> None:
        """Griffmulde wählen; Werkzeuge und Formen sind dann nicht mehr gewählt."""
        if id is not None and all(m.id != id for m in self.mulden_liste):
            id = None
        self.mulde_gewaehlt = id
        if id is not None:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
            self.gewaehlt = None
            self.form_gewaehlt = None
            self.linie_gewaehlt = None
            self.zone_gewaehlt = None
            self.text_gewaehlt = None
        self._auswahl_zeigen()

    def form_waehlen(self, id: str | None) -> None:
        """Form wählen; Werkzeuge und Griffmulden sind dann nicht mehr gewählt."""
        if id is not None and all(f.id != id for f in self.formen_liste):
            id = None
        self.form_gewaehlt = id
        if id is not None:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
            self.gewaehlt = None
            self.mulde_gewaehlt = None
            self.linie_gewaehlt = None
            self.zone_gewaehlt = None
            self.text_gewaehlt = None
        self._auswahl_zeigen()

    def linie_waehlen(self, id: str | None) -> None:
        """Schnittlinie wählen; alles andere ist dann nicht mehr gewählt."""
        if id is not None and id not in self.linien_gueltig:
            id = None
        self.linie_gewaehlt = id
        if id is not None:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.zone_gewaehlt = self.text_gewaehlt = None
        self._auswahl_zeigen()

    def zone_waehlen(self, id: str | None) -> None:
        """Zone wählen; alles andere ist dann nicht mehr gewählt."""
        if id is not None and all(z.id != id for z in self.zonen_liste):
            id = None
        self.zone_gewaehlt = id
        if id is not None:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.linie_gewaehlt = self.text_gewaehlt = None
        self._auswahl_zeigen()

    def text_waehlen(self, id: str | None) -> None:
        """Text wählen; alles andere ist dann nicht mehr gewählt."""
        if id is not None and all(x.id != id for x in self.texte_liste):
            id = None
        self.text_gewaehlt = id
        if id is not None:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.linie_gewaehlt = self.zone_gewaehlt = None
        self._auswahl_zeigen()

    def zapfen_waehlen(self, index: int | None) -> None:
        """Zapfen wählen (Block 131); alles andere ist dann nicht mehr gewählt."""
        if index is not None and not (self.einsatz.boden_einlage and 0 <= index < len(self.einsatz.zapfen)):
            index = None
        if index is not None:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.linie_gewaehlt = None
            self.zone_gewaehlt = self.text_gewaehlt = None
        self.zapfen_gewaehlt = index
        self._auswahl_zeigen()

    def _zurueck_zum_werkzeug(self) -> None:
        """Esc: von der gewählten Zone oder Linie zurück zu ihrem Werkzeug; gewählte Öffnungen, Wand oder Fach
        abwählen; aus einer betretenen Gruppe heraus wieder die ganze Gruppe wählen (Block 141 Spur B)."""
        if self._gruppe_betreten is not None:
            kennung = self._gruppe_betreten
            self._gruppe_betreten = None
            self._gruppen_an_draufsicht()
            self.auswahl_setzen(self.draufsicht.alle_gruppen.get(kennung, ()))
            return
        if self.wand_gewaehlt is not None or self.fach_gewaehlt is not None:
            self._faecher_abwaehlen()
            self._auswahl_zeigen()
            return
        if self.oeffnung_ids:
            self.oeffnung_waehlen(None)
            return
        pid = None
        if self.zone_gewaehlt is not None:
            pid = next((z.platzierung_id for z in self.zonen_liste if z.id == self.zone_gewaehlt), None)
        elif self.linie_gewaehlt is not None:
            pid = next((t.platzierung.id for t in self.taschen_liste
                        if any(l.id == self.linie_gewaehlt for l in t.platzierung.linien)), None)
        if pid is not None:
            self.waehlen(pid)

    def _szene_auswahl(self) -> None:
        if self._sperre or not shiboken6.isValid(self.draufsicht.szene):   # Szene meldet sich auch beim Abbau
            return
        self._gruppen_ergaenzen()                   # ein Mitglied gewählt: die ganze Gruppe (Spur B)
        auswahl = self.draufsicht.szene.selectedItems()
        arten = {"tasche": [i.id for i in auswahl if isinstance(i, TaschenItem)],
                 "mulde": [i.id for i in auswahl if isinstance(i, MuldeItem)],
                 "form": [i.id for i in auswahl if isinstance(i, FormItem)],
                 "linie": [i.id for i in auswahl if isinstance(i, LinieItem)],
                 "zone": [i.id for i in auswahl if isinstance(i, ZoneItem)],
                 "text": [i.id for i in auswahl if isinstance(i, TextItem)],
                 "zapfen": [i.index for i in auswahl if isinstance(i, ZapfenItem)]}
        vorher = {"tasche": self.gewaehlt, "mulde": self.mulde_gewaehlt, "form": self.form_gewaehlt,
                  "linie": self.linie_gewaehlt, "zone": self.zone_gewaehlt, "text": self.text_gewaehlt,
                  "zapfen": self.zapfen_gewaehlt}
        belegt = [k for k, v in arten.items() if v]
        # Block 141: Werkzeuge, Griffmulden, Formen, Texte, Codes und Zapfen lassen sich gemischt wählen
        gemischt = len(belegt) > 1 and set(belegt) <= set(AUSWAHL_ARTEN)
        faecher_vorher = self.wand_gewaehlt is not None or self.fach_gewaehlt is not None
        if belegt:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
            if faecher_vorher:
                self._faecher_zeigen()
        if len(belegt) > 1 and not gemischt:        # schließen sich aus: das neu Hinzugekommene gilt
            neu = [k for k in belegt if vorher[k] not in arten[k]] or belegt[:1]
            for k in belegt:
                if k != neu[0]:
                    arten[k] = []
        taschen, mulden, formen = arten["tasche"], arten["mulde"], arten["form"]
        self.gewaehlt = taschen[0] if taschen else None
        self.mulde_gewaehlt = mulden[0] if mulden else None
        self.form_gewaehlt = formen[0] if formen else None
        self.linie_gewaehlt = arten["linie"][0] if arten["linie"] else None
        self.zone_gewaehlt = arten["zone"][0] if arten["zone"] else None
        self.text_gewaehlt = arten["text"][0] if arten["text"] else None
        self.zapfen_gewaehlt = arten["zapfen"][0] if arten["zapfen"] else None
        if gemischt:                                # Seite „Mehrere“, keine Felder eines einzelnen Elements
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.text_gewaehlt = None
            self.zapfen_gewaehlt = None
        self._sperre = True
        try:
            for item in auswahl:
                if isinstance(item, ZapfenItem) and item.index not in arten["zapfen"]:
                    item.setSelected(False)
                if isinstance(item, MuldeItem) and item.id not in mulden:
                    item.setSelected(False)
                elif isinstance(item, FormItem) and item.id not in formen:
                    item.setSelected(False)
                elif isinstance(item, TaschenItem) and item.id not in taschen:
                    item.setSelected(False)
                elif isinstance(item, LinieItem) and item.id not in arten["linie"]:
                    item.setSelected(False)
                elif isinstance(item, ZoneItem) and item.id not in arten["zone"]:
                    item.setSelected(False)
                elif isinstance(item, TextItem) and item.id not in arten["text"]:
                    item.setSelected(False)
        finally:
            self._sperre = False
        self._gruppen_rahmen_stil()
        self._oeffnungen_zeichnen()
        self.draufsicht.griff_aktualisieren()
        self._tabelle_fuellen()
        self._felder_fuellen()

    def _tabelle_auswahl(self) -> None:
        if self._sperre:
            return
        zeilen = self.tabelle.selectionModel().selectedRows()
        if zeilen:
            # die Tabelle steht im Reiter „Einsatz“: hier gewählt, bleibt der Reiter (sonst verschwände die Tabelle
            # samt Fokus, Entf/R/S wirkten nicht mehr)
            self._reiter_halten = True
            try:
                self.waehlen(self.tabelle.item(zeilen[0].row(), 0).data(ROLLE_ID))
            finally:
                self._reiter_halten = False

    def _ziel_ids(self, melden: bool = True) -> list[str]:
        """Gewählte Platzierungen: in der Szene markierte, sonst die eine gewählte. Bei einer Mehrfachauswahl mit
        anderen Arten (Block 141) keine: Drehen, Spiegeln, Ausrichten und Co. gelten nur für Werkzeuge allein."""
        if self._mehrfach_aktiv():
            if melden:
                self._melden(tx("einsatz.gruppe.nur_einzeln") if self._gruppen_gewaehlt()
                             else tx("einsatz.mehrfach.nur_werkzeuge"))
            return []
        ids = [i.id for i in self.draufsicht.szene.selectedItems() if isinstance(i, TaschenItem)]
        if not ids and self.gewaehlt is not None:
            ids = [self.gewaehlt]
        return ids

    # Mehrfachauswahl (Block 141): Auswahlrahmen, Strg+Klick, Strg+A, gemeinsam Verschieben, Entfernen, Duplizieren

    def auswahl_paare(self) -> list[tuple[str, object]]:
        """Zentrale Liste der Auswahl: gewählte Werkzeuge, Griffmulden, Formen, Texte, Codes und Zapfen der Draufsicht
        als (Art, id) mit Art aus `AUSWAHL_ARTEN` (Zapfen: Index). Wände, Fächer, Linien, Zonen und Öffnungen stehen
        nicht darin. Gruppen (Spur b141b) setzen hierauf auf."""
        return auswahl_sortiert(p for i in self.draufsicht.szene.selectedItems() if (p := auswahl_paar(i)) is not None)

    def _felder_aus_auswahl(self) -> None:
        """`*_gewaehlt` nach der Auswahl der Szene (nach dem Wiederherstellen einer Mehrfachauswahl, von der etwas
        weggefallen sein kann): gemischt alle None, sonst das bisherige Element, wenn es noch gewählt ist, oder das
        erste. Linien und Zonen gehören nie zu einer Mehrfachauswahl."""
        paare = self.auswahl_paare()
        gemischt = len({art for art, _id in paare}) > 1
        felder = {"tasche": "gewaehlt", "mulde": "mulde_gewaehlt", "form": "form_gewaehlt", "text": "text_gewaehlt",
                  "zapfen": "zapfen_gewaehlt"}
        for art, feld in felder.items():
            ids = [id for a, id in paare if a == art]
            setattr(self, feld, None if gemischt or not ids else getattr(self, feld) if getattr(self, feld) in ids
                    else ids[0])
        self.linie_gewaehlt = self.zone_gewaehlt = None

    def _mehrfach_aktiv(self) -> bool:
        """Gemeinsame Aktionen (Pfeile, Entf, Strg+D, Menü): mindestens zwei Elemente, nicht nur Werkzeuge oder eine
        Gruppe dabei (Spur B, auch aus Werkzeugen allein). Mehrere Werkzeuge allein ohne Gruppe laufen wie bisher über
        ihre eigenen Wege (Drehen, Spiegeln, Ausrichten …)."""
        paare = self.auswahl_paare()
        if paare and self._gruppen_gewaehlt():      # auch mit nur einem sichtbaren Mitglied (versteckte Zapfen)
            return True
        return len(paare) > 1 and any(art != "tasche" for art, _id in paare)

    def _auswahl_vergessen(self) -> None:
        """Auswahl der Szene aufheben, ohne Felder nachzuziehen (neuer Einsatz, Entfernen)."""
        self._sperre = True
        try:
            self.draufsicht.szene.clearSelection()
        finally:
            self._sperre = False
        self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.text_gewaehlt = self.zapfen_gewaehlt = None
        self._gruppe_betreten = None

    def auswahl_setzen(self, paare, hinzu: bool = False) -> None:
        """Mehrfachauswahl setzen (Auswahlrahmen, Strg+A, Duplikat): `hinzu` (Strg) nimmt dazu, sonst ersetzt sie die
        Auswahl samt Wand, Fach und Öffnungen. Linien und Zonen fallen immer heraus."""
        vorhanden = {p for i in self.draufsicht.szene.items() if (p := auswahl_paar(i)) is not None}
        ziel = {tuple(p) for p in paare if tuple(p) in vorhanden}
        if hinzu:
            ziel |= set(self.auswahl_paare())
        else:
            self.oeffnung_ids = set()
            self._faecher_abwaehlen()
        self._sperre = True
        try:
            for i in self.draufsicht.szene.items():
                paar = auswahl_paar(i)
                if paar is not None or i.isSelected():
                    i.setSelected(paar in ziel)
        finally:
            self._sperre = False
        if not ziel:
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = self.text_gewaehlt = None
            self.linie_gewaehlt = self.zone_gewaehlt = self.zapfen_gewaehlt = None
        self._szene_auswahl()
        self._faecher_zeigen()

    def alles_waehlen(self) -> None:
        """Strg+A: alle Werkzeuge, freien Griffmulden, Formen, Texte, Codes und Zapfen; keine Wände und Fächer, und was
        an einem Werkzeug hängt, reist mit ihm."""
        paare = [p for i in self.draufsicht.szene.items()
                 if (p := auswahl_paar(i)) is not None and getattr(i, "platzierung_id", None) is None and i.isVisible()]
        self.auswahl_setzen(paare)

    def _auswahl_normiert(self, paare=None) -> list[tuple[str, object]]:
        """Auswahl ohne Griffmulden, Formen und Texte, die an einem ebenfalls gewählten Werkzeug hängen: sie reisen mit
        dem Werkzeug und würden sonst doppelt verschoben oder kopiert. Zapfen außerhalb der Liste fallen weg."""
        paare = auswahl_sortiert(self.auswahl_paare() if paare is None else (tuple(p) for p in paare))
        # versteckte Zapfen einer gewählten Gruppe (Farbboden nicht „als Einlage“) gehören dazu (Block 141 Spur B)
        dazu = {p for k, m in getattr(self, "_gruppen_voll", {}).items()
                if k != self._gruppe_betreten and m & set(paare) for p in m if p[0] == "zapfen"}
        if dazu - set(paare):
            paare = auswahl_sortiert([*paare, *dazu])
        werkzeuge = {id for art, id in paare if art == "tasche"}
        haengt = ({("mulde", m.id): m.platzierung_id for m in self.mulden_liste}
                  | {("form", f.id): f.platzierung_id for f in self.formen_liste}
                  | {("text", x.id): x.platzierung_id for x in self.texte_liste})
        return [(art, id) for art, id in paare
                if not (art == "zapfen" and not 0 <= id < len(self.einsatz.zapfen))
                and (haengt.get((art, id)) is None or haengt[(art, id)] not in werkzeuge)]

    def _auswahl_teile(self, paare) -> tuple[set, list, list, list, set]:
        auswahl = set(paare)
        return ({id for art, id in paare if art == "tasche"},
                [m for m in self.mulden_liste if ("mulde", m.id) in auswahl],
                [f for f in self.formen_liste if ("form", f.id) in auswahl],
                [x for x in self.texte_liste if ("text", x.id) in auswahl],
                {id for art, id in paare if art == "zapfen"})

    def auswahl_verschieben(self, dx_mm: float, dy_mm: float, paare=None, kennung: object = None) -> bool:
        """Ganze Mehrfachauswahl um (dx, dy) mm verschieben, ein Schritt im Verlauf (Ziehen, Pfeiltasten). Zapfen in
        bewegten Taschen und Formen wandern mit, gewählte Zapfen um denselben Versatz."""
        paare = self._auswahl_normiert(paare)
        if not paare or (abs(dx_mm) < 1e-9 and abs(dy_mm) < 1e-9):
            self._anzeigen()
            return False
        eintraege = self._eintraege()
        werkzeuge, mulden, formen, texte, zapfen = self._auswahl_teile(paare)
        traeger = {i: t for i, t in self._zapfen_traeger().items() if i not in zapfen} if zapfen else {}

        def verschoben(punkt) -> tuple[float, float]:
            return punkt[0] + dx_mm, punkt[1] + dy_mm

        def wirkung(e: Einsatz) -> None:
            # erst was am Werkzeug hängen kann (rechnet mit dessen alter Lage), dann die Werkzeuge
            for m in mulden:
                em.mulde_achse_setzen(e, eintraege, m.id, verschoben(m.a), verschoben(m.b))
            for f in formen:
                em.form_lage_setzen(e, eintraege, f.id, verschoben(f.mitte))
            for x in texte:
                em.beschriftung_lage_setzen(e, eintraege, x.id, verschoben(x.mitte))
            for p in e.werkzeuge:
                if p.id in werkzeuge:
                    p.x_mm = round(p.x_mm + dx_mm, 3)
                    p.y_mm = round(p.y_mm + dy_mm, 3)
            if zapfen:                              # `_aendern` führt nur nach, wenn kein Zapfen selbst geändert ist
                self._zapfen_nachfuehren(e, traeger)
                e.zapfen = [(round(z[0] + dx_mm, 3), round(z[1] + dy_mm, 3)) if i in zapfen else z
                            for i, z in enumerate(e.zapfen)]
        if not self._aendern(tx("einsatz.mehrfach.schritt_verschieben"), wirkung, kennung, GROESSE_LAGE):
            self._anzeigen()                        # Items zurück an ihren Platz
            return False
        return True

    def auswahl_entfernen(self, paare=None) -> bool:
        """Ganze Mehrfachauswahl entfernen, ein Schritt; Zapfen in entfernten Taschen gehen mit (wie `entfernen`)."""
        paare = self._auswahl_normiert(paare)
        if not paare:
            return False
        werkzeuge, mulden, formen, texte, zapfen = self._auswahl_teile(paare)
        if werkzeuge:
            zapfen |= {i for i, (_art, _tid, pid, _l) in self._zapfen_traeger().items() if pid in werkzeuge}

        def wirkung(e: Einsatz) -> None:
            for m in mulden:
                em.mulde_entfernen(e, m.id)
            for f in formen:
                em.form_entfernen(e, f.id)
            for x in texte:
                em.beschriftung_entfernen(e, x.id)
            e.werkzeuge = [p for p in e.werkzeuge if p.id not in werkzeuge]
            if zapfen:
                e.zapfen = [z for i, z in enumerate(e.zapfen) if i not in zapfen]
        if self._aendern(tx("einsatz.mehrfach.schritt_entfernen"), wirkung,
                         groesse=GROESSE_MITTIG if werkzeuge else GROESSE_LAGE):
            self._auswahl_vergessen()               # erst nach dem Schritt: scheitert er, bleibt die Auswahl
            self._auswahl_zeigen()
            self._melden(tx("einsatz.mehrfach.entfernt", n=len(paare)))
            return True
        return False

    def auswahl_duplizieren(self, paare=None) -> list[tuple[str, object]]:
        """Kopie der ganzen Mehrfachauswahl, um VERSATZ_DUPLIKAT_MM nach rechts unten versetzt, ein Schritt. Kopien
        hängen, wo die Originale hängen; danach ist die Kopie gewählt."""
        paare = self._auswahl_normiert(paare)
        if not paare:
            return []
        eintraege = self._eintraege()
        werkzeuge, mulden, formen, texte, zapfen = self._auswahl_teile(paare)
        v = (VERSATZ_DUPLIKAT_MM, -VERSATZ_DUPLIKAT_MM)
        kopien = [self.einsatz.platzierung(i).kopie(x_mm=self.einsatz.platzierung(i).x_mm + v[0],
                                                    y_mm=self.einsatz.platzierung(i).y_mm + v[1])
                  for i in sorted(werkzeuge, key=lambda i: [p.id for p in self.einsatz.werkzeuge].index(i))]
        # Zapfen gehen nur mit ihrem Träger mit (Tasche oder Form, die mitkopiert wird), freie gewählte für sich;
        # Zapfen in kopierten Taschen und Formen kommen mit, auch ungewählt
        traeger = self._zapfen_traeger()
        form_ids = {f.id for f in formen}
        # Zapfen einer mitkopierten Gruppe kommen immer mit, das Duplikat ist wieder eine Gruppe (Block 141 Spur B)
        paarmenge = set(paare)
        in_gruppe = {k for g, m in getattr(self, "_gruppen_voll", {}).items()
                     if g != self._gruppe_betreten and m <= paarmenge for art, k in m if art == "zapfen"}

        def mit(i: int) -> bool:
            if i in in_gruppe:
                return True
            t = traeger.get(i)
            if t is None:
                return i in zapfen
            art, tid, pid, _lage = t
            return pid in werkzeuge or (art == "form" and tid in form_ids)
        punkte = [(i, self.einsatz.zapfen[i], i in zapfen) for i in range(len(self.einsatz.zapfen)) if mit(i)]
        neu: list[tuple[str, object]] = []
        originale = set(self._mitglieder_modell(paare))
        werkzeug_kopien = [(i, k) for i, k in zip(sorted(werkzeuge, key=lambda i: [p.id for p in
                                                                                  self.einsatz.werkzeuge].index(i)),
                                                  kopien)]

        def versetzt(punkt) -> tuple[float, float]:
            return punkt[0] + v[0], punkt[1] + v[1]

        def wirkung(e: Einsatz) -> None:
            neu.clear()
            abbild: dict[tuple[str, str], tuple[str, str]] = {}     # Gruppen (Spur B): Original -> Kopie
            for m in mulden:
                g, p = em.mulde_suchen(e, m.id)
                k = g.kopie()
                (e.mulden if p is None else p.mulden).append(k)
                em.mulde_achse_setzen(e, eintraege, k.id, versetzt(m.a), versetzt(m.b))
                neu.append(("mulde", k.id))
                abbild[("mulde", m.id)] = ("mulde", k.id)
            for f in formen:
                g, p = em.form_suchen(e, f.id)
                k = g.kopie()
                (e.formen if p is None else p.formen).append(k)
                em.form_lage_setzen(e, eintraege, k.id, versetzt(f.mitte))
                neu.append(("form", k.id))
                abbild[("form", f.id)] = ("form", k.id)
            for x in texte:
                g, p = em.beschriftung_suchen(e, x.id)
                k = g.kopie()
                (e.beschriftungen if p is None else p.beschriftungen).append(k)
                em.beschriftung_lage_setzen(e, eintraege, k.id, versetzt(x.mitte))
                neu.append(("text", k.id))
                abbild[("text", x.id)] = ("text", k.id)
            for i, k in werkzeug_kopien:
                e.werkzeuge.append(replace(k))
                neu.append(("tasche", k.id))
                abbild[("tasche", i)] = ("tasche", k.id)
            em.zapfen_ids_abgleichen(e)
            z_vorher, ids_vorher = list(e.zapfen), list(e.zapfen_ids)
            for _i, punkt, gewaehlt in punkte:
                if gewaehlt:
                    neu.append(("zapfen", len(e.zapfen)))
                e.zapfen.append((round(punkt[0] + v[0], 3), round(punkt[1] + v[1], 3)))
            em.zapfen_ids_abgleichen(e, z_vorher, ids_vorher)
            for n, (i, _punkt, _g) in enumerate(punkte):
                abbild[("zapfen", ids_vorher[i])] = ("zapfen", e.zapfen_ids[len(z_vorher) + n])
            # Duplikat einer Gruppe ist wieder eine Gruppe (Block 141 Spur B)
            for g in list(e.gruppen):
                if g.mitglieder and all(m in originale for m in g.mitglieder):
                    kopie = [abbild[m] for m in g.mitglieder if m in abbild]
                    if len(kopie) >= 2:
                        e.gruppen.append(em.Elementgruppe(kopie))
        if not self._aendern(tx("einsatz.mehrfach.schritt_duplizieren"), wirkung, groesse=GROESSE_LAGE):
            return []
        self.auswahl_setzen(neu)
        self._melden(tx("einsatz.mehrfach.dupliziert", n=len(neu)))
        return list(neu)

    def _mehrfach_fuellen(self, paare) -> None:
        """Seite „Mehrere“: Zahl der gewählten Elemente je Art (Block 141)."""
        paare = list(paare or ())
        n = {art: sum(1 for a, _id in paare if a == art) for art in AUSWAHL_ARTEN}
        codes = sum(1 for a, id in paare if a == "text" and any(x.id == id and x.code for x in self.texte_liste))
        teile = [tx("einsatz.anzahl.werkzeuge", n=n["tasche"]) if n["tasche"] else "",
                 tx("einsatz.mehrfach.mulden", n=n["mulde"]) if n["mulde"] else "",
                 tx("einsatz.anzahl.formen", n=n["form"]) if n["form"] else "",
                 tx("einsatz.anzahl.texte", n=n["text"] - codes) if n["text"] - codes else "",
                 tx("einsatz.anzahl.codes", n=codes) if codes else "",
                 tx("einsatz.mehrfach.zapfen", n=n["zapfen"]) if n["zapfen"] else ""]
        genau = self._gruppe_genau()
        self.label_mehrfach.setText(tx("einsatz.gruppe.titel", n=len(paare)) if genau is not None
                                    else tx("einsatz.mehrfach.titel", n=len(paare)))
        self.label_mehrfach_info.setText(tx("befunde.trenner").join(t for t in teile if t))
        # Gruppen (Block 141 Spur B): „Gruppieren“ ohne genau eine Gruppe, „Gruppe auflösen“, wenn eine dabei ist
        self.knopf_gruppieren.setVisible(genau is None)
        self.knopf_gruppe_aufloesen.setVisible(bool(self._gruppen_gewaehlt()))
        self.label_mehrfach_hinweis.setText(tx("einsatz.gruppe.hinweis") if genau is not None
                                            else tx("einsatz.mehrfach.hinweis"))

    # Gruppen (Block 141 Spur B): dauerhaft im Modell (`Einsatz.gruppen`), die Auswahl folgt daraus

    def _gruppen_szene(self) -> dict[str, frozenset]:
        """Gruppen des Modells als Paare der sichtbaren Mitglieder in der Szene (Zapfen über ihren Index). Eine Gruppe
        gilt, wenn sie mindestens zwei Mitglieder hat, die es gibt (versteckte Zapfen zählen, ein in der Bibliothek
        fehlendes Werkzeug nicht), und eines davon sichtbar ist. `_gruppen_voll`: mit den versteckten Zapfen."""
        em.zapfen_ids_abgleichen(self.einsatz)
        index = {k: i for i, k in enumerate(self.einsatz.zapfen_ids)}
        da = {p for i in self.draufsicht.szene.items() if (p := auswahl_paar(i)) is not None and i.isVisible()
              and getattr(i, "platzierung_id", None) is None}
        gruppen, self._gruppen_voll = {}, {}
        for g in self.einsatz.gruppen:
            # Gruppenstatus nach dem Modell: Zapfen zählen auch versteckt, Werkzeuge ohne Bild (fehlen in der
            # Bibliothek) nicht; gewählt und gerahmt wird, was sichtbar ist (auch nur ein Mitglied)
            voll = frozenset(p for art, k in g.mitglieder
                             for p in [("zapfen", index.get(k)) if art == "zapfen" else (art, k)]
                             if p in da or (art == "zapfen" and p[1] is not None))
            if len(voll) >= 2 and voll & da:
                gruppen[g.id] = voll & da
                self._gruppen_voll[g.id] = voll
        return gruppen

    def _gruppen_an_draufsicht(self) -> None:
        """Gruppen an die Draufsicht; eine betretene Gruppe, die es nicht mehr gibt, ist verlassen."""
        gruppen = self._gruppen_szene()
        if self._gruppe_betreten not in gruppen:
            self._gruppe_betreten = None
        self.draufsicht.alle_gruppen = gruppen
        self.draufsicht.elementgruppen = {k: m for k, m in gruppen.items() if k != self._gruppe_betreten}

    def _gruppe_von_paar(self, paar) -> frozenset | None:
        return next((m for m in self.draufsicht.elementgruppen.values() if tuple(paar) in m), None)

    def _gruppen_ergaenzen(self) -> bool:
        """Auswahl auf ganze Gruppen erweitern: ist ein Mitglied gewählt, sind es alle (außer in der betretenen Gruppe).
        Verlässt die Auswahl die betretene Gruppe (oder ist leer), gilt sie wieder als Ganzes. True: erweitert."""
        paare = set(self.auswahl_paare())
        if self._gruppe_betreten is not None:
            m = self.draufsicht.alle_gruppen.get(self._gruppe_betreten)
            if m is None or not paare or not paare <= m:
                self._gruppe_betreten = None
                self.draufsicht.elementgruppen = dict(self.draufsicht.alle_gruppen)
        ziel = set(paare)
        for m in self.draufsicht.elementgruppen.values():
            if m & paare:
                ziel |= m
        if ziel == paare:
            return False
        sperre, self._sperre = self._sperre, True
        try:
            for i in self.draufsicht.szene.items():
                if auswahl_paar(i) in ziel and not i.isSelected():
                    i.setSelected(True)
        finally:
            self._sperre = sperre
        return True

    def _gruppen_gewaehlt(self) -> list[str]:
        """Kennungen der gewählten Gruppen (alle Mitglieder gewählt, nicht die betretene)."""
        paare = set(self.auswahl_paare())
        return [k for k, m in self.draufsicht.elementgruppen.items() if m <= paare]

    def _gruppe_genau(self) -> str | None:
        """Kennung der Gruppe, wenn die Auswahl genau eine Gruppe ist, sonst None."""
        paare = set(self.auswahl_paare())
        return next((k for k, m in self.draufsicht.elementgruppen.items() if m == paare), None)

    def _gruppen_rahmen_stil(self) -> None:
        self.draufsicht.gruppen_rahmen_aktualisieren(set(self._gruppen_gewaehlt()))

    def _mitglieder_modell(self, paare) -> list[tuple[str, str]]:
        """Paare der Szene als Mitglieder im Modell (Zapfen: Index -> stabile Kennung)."""
        em.zapfen_ids_abgleichen(self.einsatz)
        ids = self.einsatz.zapfen_ids
        return [("zapfen", ids[k]) if art == "zapfen" else (art, k) for art, k in paare
                if art != "zapfen" or 0 <= k < len(ids)]

    def _leerklick(self) -> bool:
        """Klick ins Leere bei betretener Gruppe: wieder die ganze Gruppe wählen (Peter, 04.12.2026); erst der nächste
        Klick ins Leere hebt die Auswahl auf."""
        if self._gruppe_betreten is None:
            return False
        kennung = self._gruppe_betreten
        self._gruppe_betreten = None
        self._gruppen_an_draufsicht()
        self.auswahl_setzen(self.draufsicht.alle_gruppen.get(kennung, ()))
        return True

    def _gerahmt(self, paare, dazu: bool) -> None:
        """Auswahlrahmen losgelassen: ein Rahmen verlässt eine betretene Gruppe und fängt Gruppen ganz."""
        if self._gruppe_betreten is not None:
            self._gruppe_betreten = None
            self._gruppen_an_draufsicht()
        self.auswahl_setzen(paare, dazu)

    def gruppieren(self, paare=None) -> str | None:
        """Strg+G: aus der Auswahl eine Gruppe anlegen, ein Schritt. Enthaltene Gruppen gehen darin auf (flach); was an
        einem gewählten Werkzeug hängt, reist mit ihm und ist kein eigenes Mitglied. Danach ist die Gruppe gewählt."""
        paare = self._auswahl_normiert(paare)
        vorhanden = em.gruppen_vorhanden(self.einsatz)          # Angehängtes ist kein Mitglied
        mitglieder = [m for m in self._mitglieder_modell(paare) if m in vorhanden]
        if len(mitglieder) < 2:
            self._melden(tx("einsatz.gruppe.zu_wenig"))
            return None
        if any(set(mitglieder) <= set(g.mitglieder) for g in self.einsatz.gruppen):
            self._melden(tx("einsatz.gruppe.schon"))    # schon (in) einer Gruppe: kein leerer Schritt
            return None
        neu: list[str] = []

        def wirkung(e: Einsatz) -> None:
            neu.clear()
            g = em.gruppe_anlegen(e, mitglieder)
            if g is not None:
                neu.append(g.id)
        if not self._aendern(tx("einsatz.gruppe.schritt_gruppieren"), wirkung) or not neu:
            return None
        self._gruppe_betreten = None
        self._gruppen_an_draufsicht()
        self.auswahl_setzen(self.draufsicht.alle_gruppen.get(neu[0], paare))
        self._melden(tx("einsatz.gruppe.gruppiert", n=len(self.draufsicht.alle_gruppen.get(neu[0], paare))))
        return neu[0]

    def gruppe_aufloesen(self, kennungen=None) -> bool:
        """Strg+Umschalt+G: gewählte Gruppen auflösen (auch die betretene), ein Schritt. Die Elemente bleiben gewählt."""
        kennungen = list(kennungen or self._gruppen_gewaehlt()
                         or ([self._gruppe_betreten] if self._gruppe_betreten else []))
        if not kennungen:
            self._melden(tx("einsatz.gruppe.keine"))
            return False
        paare = set(self.auswahl_paare())
        for k in kennungen:
            paare |= set(self.draufsicht.alle_gruppen.get(k, ()))

        def wirkung(e: Einsatz) -> None:
            for k in kennungen:
                em.gruppe_aufloesen(e, k)
        if not self._aendern(tx("einsatz.gruppe.schritt_aufloesen"), wirkung):
            return False
        self._gruppe_betreten = None
        self._gruppen_an_draufsicht()
        self.auswahl_setzen(paare)
        self._melden(tx("einsatz.gruppe.aufgeloest", n=len(kennungen)))
        return True

    def gruppe_betreten(self, paar) -> bool:
        """Doppelklick auf ein Mitglied: nur dieses wählen; Griffe, Ziehen und Menü gelten dann für das Element allein,
        bis Esc oder ein Klick außerhalb der Gruppe."""
        paar = tuple(paar)
        kennung = next((k for k, m in self.draufsicht.elementgruppen.items() if paar in m), None)
        if kennung is None:
            return False
        self._gruppe_betreten = kennung
        self._gruppen_an_draufsicht()
        art, id = paar
        {"tasche": self.waehlen, "mulde": self.mulde_waehlen, "form": self.form_waehlen, "text": self.text_waehlen,
         "zapfen": self.zapfen_waehlen}[art](id)
        self._melden(tx("einsatz.gruppe.betreten"))
        return True

    @property
    def gruppe_betreten_kennung(self) -> str | None:
        """Kennung der per Doppelklick betretenen Gruppe (für Tests)."""
        return self._gruppe_betreten

    # Live-Prüfung beim Ziehen und Drehen

    def _live_anstossen(self, auftrag: tuple) -> None:
        """Höchstens alle LIVE_ABSTAND_S prüfen; dazwischen gilt der jeweils letzte Auftrag."""
        self._live_auftrag = auftrag
        if self._live_uhr.isActive():
            return
        rest = LIVE_ABSTAND_S - (time.monotonic() - self._live_zuletzt)
        if rest > 0:
            self._live_uhr.start(max(1, int(rest * 1000)))
        else:
            self._live_pruefen()

    def _live_pruefen(self) -> None:
        """Vorläufige Lage prüfen: Steg zu den anderen Werkzeugen, ohne Automatik auch Wand und Rand (mit
        Automatik wächst der Bin erst beim Loslassen). Färbt die Werkzeuge und zeigt den Hinweis."""
        auftrag, self._live_auftrag = self._live_auftrag, None
        if auftrag is None:
            return
        self._live_zuletzt = time.monotonic()
        art, ids, *werte = auftrag
        if art == "wand":
            self._wand_vorschau(list(ids), werte[0])
            return
        ids = {t.platzierung.id for t in self.taschen_liste} & set(ids)
        if not ids:
            return
        liste = []
        for t in self.taschen_liste:
            p = t.platzierung
            if p.id in ids:
                p = (replace(p, x_mm=p.x_mm + werte[0], y_mm=p.y_mm + werte[1]) if art == "lage"
                     else replace(p, drehung_grad=werte[0]))
                t = em.tasche_aufloesen(self.einsatz, p, t.eintrag)
            liste.append(t)
        self._vorschau_live(art, ids, werte)
        befunde = em.lage_pruefen(self.einsatz, liste, ids, wand=not self.einsatz.groesse_automatisch)
        namen = {t.platzierung.id: t.eintrag.name for t in liste}
        steg = sprache.zahl(self.einsatz.steg_mm, 3, kuerzen=True)
        texte, rot, rote_mulden, bei = [], set(), set(), None
        for b in befunde:
            if b.mulde_id is not None:
                rote_mulden.add(b.mulde_id)
            else:
                rot.update(b.ids)
            wer = next((i for i in b.ids if i in ids), b.ids[0])
            if b.art == "steg":
                andere = next((i for i in b.ids if i != wer), wer)
                text = (tx("einsatz.live_pruefen.ueberlappt", namen=namen[andere]) if not b.wert_mm else
                        tx("einsatz.live_pruefen.steg_mm_mindestens_mm", namen=namen[andere], wert=zahl(b.wert_mm),
                           steg=steg))
            elif b.art == "wand":
                text = tx("einsatz.live_pruefen.wand_mm_mindestens_mm", wert=zahl(b.wert_mm), steg=steg)
            else:
                text = tx("einsatz.live_pruefen.ragt_rand")
            if b.mulde_id is not None:
                text = tx("einsatz.live_pruefen.griffmulde", text=text)
            texte.append(tx("einsatz.live_pruefen.werkzeug_befund", namen=namen[wer], text=text) if len(ids) > 1 else text)
            bei = bei or wer
        # rot: die bewegten nach der Live-Prüfung (zu tief bleibt), die anderen wie bisher ohne Stege zu den bewegten
        bleibt = {i for b in self.befunde if b.art in ROTE_ARTEN and b.mulde_id is None and b.form_id is None
                  and not (b.art == "steg" and ids & set(b.ids)) for i in b.ids}
        tief = {i for b in self.befunde if b.art == "tiefe" for i in b.ids}
        for id, item in self.items.items():
            if not shiboken6.isValid(item):
                continue
            neu = (id in rot or id in tief) if id in ids else (id in bleibt or id in rot)
            if item.rot != neu:
                item.rot = neu
                item.update()
        begrenzt = {b.mulde_id for b in self.befunde if b.art == "mulde"}
        for id, item in self.mulden_items.items():
            if shiboken6.isValid(item) and item.platzierung_id in ids:
                neu = id in rote_mulden or id in begrenzt
                if item.rot != neu:
                    item.rot = neu
                    item.update()
        self.draufsicht.hinweis_zeigen("\n".join(texte), self.items.get(bei) if bei else None)
        text = " · ".join(texte)
        if text != self._live_text:
            self._live_text = text
            self._melden(text)

    def _vorschau_live(self, art: str, ids: set[str], werte: list) -> None:
        """Beim Ziehen und Drehen: ist die Rechnung schnell (unter 50 ms), bekommt die 3D-Vorschau den vorläufigen
        Stand, gedrosselt wie die Live-Prüfung. Das exakte Modell bleibt beim letzten echten Stand."""
        s = self.vorschau.steuerung
        if not (self.vorschau.isVisible() and s.schnell):
            return
        kopie = Einsatz.aus_json(self.einsatz.nach_json())
        for p in kopie.werkzeuge:
            if p.id in ids:
                if art == "lage":
                    p.x_mm, p.y_mm = p.x_mm + werte[0], p.y_mm + werte[1]
                else:
                    p.drehung_grad = werte[0]
        s.anstossen(kopie, self._eintraege())

    def _element_live(self, item) -> None:
        """Lage einer Form, eines Texts oder Codes beim Ziehen am Griff sofort prüfen (Block 136, Bin mit Fächern):
        nicht ganz in einem Fach oder auf der Rampe eines Scoops wird das Element rot gestrichelt und die Statuszeile
        nennt den Grund; liegt es wieder richtig, gilt bei einer Form der Stand der letzten Prüfung (ohne Lagegrund ohne
        Rot), ein Text oder Code ist rot, wenn er auf einer gebauten Form liegt (seine Zeichen entfallen dort), ein Code
        auch, wenn er zu klein ist. Die volle Prüfung folgt beim Loslassen."""
        e = self.einsatz
        if e.faecher is None or not shiboken6.isValid(item) or item.parentItem() is not None:
            return
        m = item.mapToScene(item.mitte)
        mitte = (m.x(), -m.y())
        if isinstance(item, FormItem):
            f = next((x for x in self.formen_liste if x.id == item.id), None)
            if f is None:
                return
            # derselbe Umriss wie in der Prüfung (`FormImBin.umriss`), mit Lage und Maßen am Griff
            neu = replace(f, form=replace(f.form, breite_mm=item.breite, laenge_mm=item.laenge), mitte=mitte,
                          drehung_grad=item.drehung % 360)
            umriss, erhoehend, lagegrund, wer = neu.umriss(), f.erhoehend, f.fach_grund is not None, em.form_name(f)
        elif isinstance(item, TextItem) and item.aufgeloest is not None:
            x = item.aufgeloest
            # derselbe Rahmen wie in der Prüfung (`BeschriftungImBin.umriss`, der gezeichnete hat Rand)
            groesse = {"kante_mm": item.hoehe} if x.code else {"hoehe_mm": item.hoehe}
            neu = replace(x, objekt=replace(x.objekt, **groesse), mitte=mitte, drehung_grad=item.drehung % 360)
            umriss, erhoehend, lagegrund, wer = neu.umriss(), False, x.grund in em.FACH_GRUENDE, em.beschriftung_name(x)
        else:
            return
        if len(umriss) < 3:
            return
        # Rampen der Rechtecke mit Scoop zählen mit (Block 140), die eigene nicht
        rampen = fe.scoop_rampen(e) + [r for r in fs.rampen(e, [f for f in self.formen_liste if f.gebaut])
                                       if r.form_id != item.id]
        _fach, grund = fe.lage_pruefen(e, mitte, umriss, erhoehend, rampen=rampen)
        if grund is not None:
            rot, weg = True, True
        elif isinstance(item, TextItem):
            auf_form = any(f.gebaut and fe.ueberlappt(umriss, f.umriss()) for f in self.formen_liste)
            klein = x.code and any(b.art == "code_klein" and b.beschriftung_id == x.id for b in self.befunde)
            rot, weg = auf_form or klein, False
        elif lagegrund:
            rot, weg = False, False
        else:
            rot, weg = item.lage0
        if (item.rot, item.entfaellt) != (rot, weg):
            item.rot, item.entfaellt = rot, weg
            item.update()
        text = ("" if grund is None else tx("befunde.scoop.liegt_auf", wer=wer) if grund == fe.SCOOP
                else tx(f"befunde.faecher_elemente.{grund}", wer=wer))
        if text != self._live_text:
            self._live_text = text
            self._melden(text)

    def _live_ende(self) -> None:
        """Ziehen oder Drehen vorbei: wieder die normale Anzeige (ein folgender Schritt baut ohnehin neu auf). Die
        Vorschau bekommt den echten Stand zurück, falls das Ziehen ohne Änderung endet (Block 84)."""
        self.vorschau.anstossen(self.einsatz, self._eintraege())
        self._live_uhr.stop()
        self._live_auftrag = None
        self._live_zuletzt = 0.0
        if self._live_text:
            self._live_text = ""
            self._melden("")
        rote = self.rote_ids()
        for id, item in self.items.items():
            if shiboken6.isValid(item) and item.rot != (id in rote):
                item.rot = id in rote
                item.update()
        rote = self.rote_mulden()
        for id, item in self.mulden_items.items():
            if shiboken6.isValid(item) and item.rot != (id in rote):
                item.rot = id in rote
                item.update()
        self.draufsicht.griff_aktualisieren()

    def _gedreht(self, id: str, grad: float) -> None:
        if not self.drehung_setzen(id, grad):
            self._anzeigen()                        # Werkzeug und Griff zurück an ihren Platz

    # Ändern und Verlauf

    def _melden(self, text: str) -> None:
        if not text:
            text = self._modus_status()             # nach einer Live-Meldung wieder die Schritte des Werkzeugs
        self._modus_text_steht = bool(text) and text == self._modus_status()
        self.letzte_meldung = text
        self.meldung.emit(text)

    def _stand_setzen(self, daten: dict) -> None:
        """Rückgängig/Wiederholen. Ein gewählter Zapfen bleibt nur gewählt, wenn er an derselben Stelle wieder da ist
        (Zapfen haben keine id, an seiner Stelle in der Liste kann jetzt ein anderer stehen)."""
        i = self.zapfen_gewaehlt
        lage = self.einsatz.zapfen[i] if i is not None and 0 <= i < len(self.einsatz.zapfen) else None
        self.einsatz = Einsatz.aus_json(daten)
        self.zapfen_gewaehlt = None if lage is None else next(
            (j for j, z in enumerate(self.einsatz.zapfen) if abs(z[0] - lage[0]) < 1e-6 and abs(z[1] - lage[1]) < 1e-6),
            None)
        self._anzeigen()

    def _aendern(self, name: str, wirkung: Callable[[Einsatz], None], kennung: object = None,
                 groesse: str | None = None) -> bool:
        """Änderung am Einsatz ausführen und als Schritt merken (Stand vorher und nachher als JSON).

        `groesse` bei Änderungen an den Werkzeugen: mit eingeschalteter Automatik danach die kleinste Größe
        setzen, im selben Schritt. GROESSE_MITTIG rückt die Werkzeuge in die Mitte, GROESSE_LAGE (Verschieben)
        nur, wenn sich die Größe ändert oder sie sonst nicht in den Bin passen.
        """
        vorher = self.einsatz.nach_json()
        em.zapfen_ids_abgleichen(self.einsatz)
        zapfen_vorher, ids_vorher = list(self.einsatz.zapfen), list(self.einsatz.zapfen_ids)
        traeger = self._zapfen_traeger() if zapfen_vorher else {}
        wirkung(self.einsatz)
        if traeger and self.einsatz.zapfen == zapfen_vorher:     # Zapfen selbst geändert: die Wirkung gilt
            self._zapfen_nachfuehren(self.einsatz, traeger)
        # Gruppen (Block 141 Spur B): Kennungen der Zapfen nachziehen, Weggefallenes aus den Gruppen, unter zwei
        # Mitgliedern auflösen, im selben Schritt
        em.zapfen_ids_abgleichen(self.einsatz, zapfen_vorher, ids_vorher)
        em.gruppen_bereinigen(self.einsatz)
        em.staende_ergaenzen(self.einsatz, self._eintraege())     # neue Platzierungen bekommen ihren Stand (Block 109)
        if groesse is not None and self.einsatz.groesse_automatisch:
            em.groesse_anpassen(self.einsatz, self._eintraege(), mittig=groesse == GROESSE_MITTIG)
        em.codes_kante_anpassen(self.einsatz, self._eintraege(), self.mindestmodul_mm)
        nachher = self.einsatz.nach_json()
        if vorher == nachher:
            return False
        schritt("Einsatz", name)
        self.verlauf.merken(Schritt(name, lambda: self._stand_setzen(vorher), lambda: self._stand_setzen(nachher),
                                    kennung))
        self.verlauf_geaendert.emit()
        self._anzeigen()
        return True

    def anordnen(self) -> bool:
        """Auto-Anordnen (S21b) als ein Schritt im Verlauf; die Meldung nennt die Größe vorher und nachher."""
        if self.bib is None:
            self._melden(tx("einsatz.anordnen.bibliothek_nicht_geladen"))
            return False
        ergebnis: list[an.Ergebnis] = []

        def wirkung(e: Einsatz) -> None:
            # Gruppen (Block 141 Spur B) bleiben starr: freie Zapfen einer Gruppe wandern um deren Versatz mit
            bezug = self._gruppen_bezug(e)
            traeger = self._zapfen_traeger() if e.zapfen else {}
            ergebnis.append(an.anordnen(e, self._eintraege(), self.druckbett))
            versatz = {k: (b[0] - bezug[k][0], b[1] - bezug[k][1]) for k, b in self._gruppen_bezug(e).items()
                       if k in bezug}
            em.zapfen_ids_abgleichen(e)
            index = {z: i for i, z in enumerate(e.zapfen_ids)}
            schieben = {}
            for g in e.gruppen:
                d = versatz.get(g.id)
                for art, k in g.mitglieder:
                    if art == "zapfen" and d is not None and k in index and index[k] not in traeger:
                        schieben[index[k]] = d
            if any(abs(d[0]) > 1e-9 or abs(d[1]) > 1e-9 for d in schieben.values()):
                self._zapfen_nachfuehren(e, traeger)    # `_aendern` führt nicht mehr nach, die Zapfen ändern sich
                e.zapfen = [(round(z[0] + schieben[i][0], 3), round(z[1] + schieben[i][1], 3)) if i in schieben
                            else z for i, z in enumerate(e.zapfen)]
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            geaendert = self._aendern(tx("einsatz.schritt.anordnen"), wirkung)
        finally:
            QApplication.restoreOverrideCursor()
        self._melden(ergebnis[0].text if ergebnis else tx("einsatz.anordnen.nichts_angeordnet"))
        return geaendert

    @staticmethod
    def _gruppen_bezug(e: Einsatz) -> dict[str, tuple[float, float]]:
        """Je Gruppe die Lage ihres ersten Mitglieds, das kein Zapfen ist (Anordnen verschiebt die Gruppe starr)."""
        lagen = {("tasche", p.id): (p.x_mm, p.y_mm) for p in e.werkzeuge}
        lagen |= {("mulde", m.id): (m.x1_mm, m.y1_mm) for m in e.mulden}
        lagen |= {(("form", o.id)): (o.x_mm, o.y_mm) for o in e.formen}
        lagen |= {("text", o.id): (o.x_mm, o.y_mm) for o in e.beschriftungen}
        bezug = {}
        for g in e.gruppen:
            erstes = next((lagen[m] for m in g.mitglieder if m in lagen), None)
            if erstes is not None:
                bezug[g.id] = erstes
        return bezug

    def rueckgaengig(self) -> Schritt | None:
        return self._schritt(self.verlauf.rueckgaengig, tx("einsatz.rueckgaengig.rueckgaengig"),
                             tx("einsatz.rueckgaengig.nichts_rueckgaengig_machen"))

    def wiederholen(self) -> Schritt | None:
        return self._schritt(self.verlauf.wiederholen, tx("einsatz.wiederholen.wiederholt"),
                             tx("einsatz.wiederholen.nichts_wiederholen"))

    def _schritt(self, ausfuehren, wort: str, nichts: str) -> Schritt | None:
        self._schrittfehler = None
        schritt = ausfuehren()
        self.verlauf_geaendert.emit()
        if schritt is None:
            self._melden(nichts)
        else:
            self._melden(self._schrittfehler or tx("einsatz.meldung.schritt", wort=wort, name=schritt.name))
        return schritt

    # Einsatz-Eigenschaften

    def _feld(self, feld: str, wert) -> bool:
        if self._sperre:
            return False
        return self.eigenschaft_setzen(feld, wert)

    def eigenschaft_setzen(self, feld: str, wert) -> bool:
        """Eine Eigenschaft des Einsatzes setzen (Name, Größe, Automatik, Höhe, Lippe, Boden, Tiefe, Offset, Fase,
        Steg). Breite oder Tiefe von Hand schaltet die Automatik aus; Einschalten passt die Größe gleich an."""
        if feld == "offset_mm":
            wert = min(max(float(wert), 0.0), em.OFFSET_MAX_MM)
        elif feld == "linie_breite_mm":                     # Block 144
            wert = em.linie_breite_begrenzt(wert)
        elif feld == "linie_abstand_mm":
            wert = em.linie_abstand_begrenzt(wert)
        elif feld == "werkzeuglinie":
            wert = bool(wert)

        hinweise: list[str] = []

        def wirkung(e: Einsatz) -> None:
            setattr(e, feld, wert)
            if feld in ("breite", "tiefe"):
                e.groesse_automatisch = False
                if e.faecher is not None:           # Fächer auf das neue Innenmaß (Block 89)
                    vorher = len(e.faecher.hinweise)
                    e.faecher = fc.plan_fuer(e)
                    hinweise.extend(e.faecher.hinweise[vorher:])
                    e.faecher.hinweise = []
        groesse = GROESSE_MITTIG if feld in ("groesse_automatisch", "offset_mm", "steg_mm", "flach_rand_mm") else None
        geaendert = self._aendern(_feldnamen().get(feld, feld), wirkung, ("einsatz", feld), groesse)
        if hinweise:
            self._melden(saetze(*hinweise))
        return geaendert

    def _loch(self, feld: str, wert) -> bool:
        if self._sperre:
            return False
        return self.loecher_setzen(feld, wert)

    def _ueberstand_feld(self, seite: str, wert: float) -> bool:
        if self._sperre:
            return False
        return self.ueberstand_setzen({seite: wert})

    def _unterseite_feld(self, seite: str, art: str) -> bool:
        if self._sperre:
            return False
        return self.unterseite_setzen(seite, art)

    def unterseite_setzen(self, seite: str, art: str) -> bool:
        """Unterseite des Überstands auf einer Seite setzen (Block 69): `gridmass.FUSS` oder `gridmass.FLACH`, ein
        Schritt im Verlauf."""
        if seite not in gm.SEITEN or art not in gm.UNTERSEITEN:
            return False

        def wirkung(e: Einsatz) -> None:
            e.unterseite = {**e.unterseite, seite: art}
        return self._aendern(tx("einsatz.schritt.unterseite", seite=em.seite_name(seite)), wirkung,
                             ("einsatz", "unterseite", seite))

    def ueberstand_setzen(self, werte: dict[str, float], name: str | None = None) -> bool:
        """Überstand je Seite in mm setzen (S28a), ein Schritt; fehlende Seiten bleiben. Mit eingeschalteter
        Größenautomatik passt sich die Größe an (die Fläche für die Taschen wächst um den Überstand). Bei einem Bin
        mit Fächern wächst der Innenraum mit (Block 127): Gleich geteilte Fächer werden neu gleich geteilt, sonst
        bleiben die Wände im Bin stehen und die äußeren Fächer werden größer oder kleiner."""
        hinweise: list[str] = []

        def wirkung(e: Einsatz) -> None:
            neu = dict(e.ueberstand)
            for seite, wert in werte.items():
                if seite in gm.SEITEN:
                    neu[seite] = round(min(max(float(wert), 0.0), gm.UEBERSTAND_MAX_MM), 3)
            plan, alt = fc.plan_fuer(e), fc.innenraum(e)
            e.ueberstand = neu
            if plan is not None:
                vorher = len(plan.hinweise)
                e.faecher = fc.plan_verschieben(plan, alt, fc.innenraum(e))
                hinweise.extend(e.faecher.hinweise[vorher:])
                e.faecher.hinweise = []
        geaendert = self._aendern(name or tx("einsatz.schritt.ueberstand"), wirkung, ("einsatz", "ueberstand"),
                                  GROESSE_MITTIG)
        if hinweise:
            self._melden(saetze(*hinweise))
        return geaendert

    def loecher_setzen(self, feld: str, wert) -> bool:
        def wirkung(e: Einsatz) -> None:
            e.loecher = replace(e.loecher or gm.Loecher(magnete=False, schrauben=False), **{feld: wert})
        return self._aendern(_feldnamen().get(feld, feld), wirkung, ("loecher", feld))

    # Bauart flach und eingedruckte Magnete (S28c, S30a, Block 146)

    def _bauart_feld(self, bauart: str) -> bool:
        if self._sperre:
            return False
        if (bauart == gm.BAUART_FLACH) == self.einsatz.flach:     # Klick auf die schon gewählte Bauart
            return False
        return self.bauart_setzen(bauart)

    def bauart_setzen(self, bauart: str) -> bool:
        """Bauart Gridfinity oder flach, ein Schritt im Verlauf (`einsatzmodell.bauart_setzen`): Nach flach bleibt das
        Maß (Außenmaß samt Überstand) als festes Zielmaß, die Automatik „Kontur + Rand“ geht aus; nach Gridfinity
        wird auf Einheiten und 7-mm-Stufen aufgerundet. Ein Bin mit Fächern bleibt Gridfinity (Meldung, nichts ändert
        sich)."""
        if bauart not in gm.BAUARTEN:
            return False
        if bauart == gm.BAUART_FLACH and self.einsatz.faecher is not None:
            self._melden(tx("befunde.bauart.faecher_nur_gridfinity"))
            self._felder_fuellen()
            return False
        eintraege = self._eintraege()

        def wirkung(e: Einsatz) -> None:
            if em.bauart_setzen(e, bauart, eintraege) and bauart == gm.BAUART_FLACH:
                e.groesse_automatisch = False       # das Maß bleibt, die nächste Änderung springt nicht um
        geaendert = self._aendern(tx("einsatz.flach.schritt_bauart"), wirkung)
        if not geaendert:
            self._felder_fuellen()
        return geaendert

    def _flach_feld(self, art: str, wert: float) -> bool:
        if self._sperre:
            return False
        if art == "hoehe":
            # unter dem kleinsten Maß: Automatik (Pfeil runter von 10 mm); aus der Automatik nach oben: 10 mm
            if wert < gm.FLACH_MIN_MM:
                if wert > 0 and self.einsatz.flach_hoehe_mm is None:
                    return self.flach_werte_setzen(hoehe_mm=gm.FLACH_MIN_MM)
                return self.flach_werte_setzen(hoehe_automatisch=True)
            return self.flach_werte_setzen(hoehe_mm=wert)
        return self.flach_werte_setzen(**{f"{art}_mm": wert})

    def flach_werte_setzen(self, breite_mm: float | None = None, tiefe_mm: float | None = None,
                           hoehe_mm: float | None = None, hoehe_automatisch: bool = False) -> bool:
        """Außenmaß und Höhe eines flachen Einsatzes von Hand (S28c), auf ganze mm aufgerundet
        (`einsatzmodell.flach_werte_setzen`), ein Schritt. Breite oder Tiefe von Hand ist ein Zielmaß und schaltet die
        Automatik „Kontur + Rand“ aus, der Inhalt bleibt, wo er ist. Ändert sich nichts (schon aufgerundet), zeigen
        die Felder wieder den Wert des Einsatzes."""
        mass = breite_mm is not None or tiefe_mm is not None

        def wirkung(e: Einsatz) -> None:
            em.flach_werte_setzen(e, breite_mm, tiefe_mm, hoehe_mm, hoehe_automatisch)
            if mass:
                e.groesse_automatisch = False
        name = tx("einsatz.flach.schritt_mass") if mass else tx("einsatz.flach.schritt_hoehe")
        geaendert = self._aendern(name, wirkung, ("einsatz", "flach_mass" if mass else "flach_hoehe"))
        if not geaendert:
            self._felder_fuellen()
        return geaendert

    def _flach_rand_feld(self, wert: float) -> bool:
        if self._sperre:
            return False
        return self.eigenschaft_setzen("flach_rand_mm", em.flach_rand_begrenzt(wert))

    def _bauart_fuellen(self) -> None:
        """Gruppe „Bauart“ und die Zeilen, die von ihr abhängen (Block 146): Gridfinity zeigt Größe in Einheiten,
        Höhe in 7-mm-Stufen, Stapellippe und Überstand; flach Außenmaß und Höhe in mm, Rand der Automatik, Druckbett.
        Die Gruppe „Fuß“ heißt bei flach „Magnete“. Teil von `_felder_fuellen` (unter `_sperre`)."""
        e = self.einsatz
        flach = e.flach
        self.auswahl_bauart.waehlen(1 if flach else 0)
        faecher = e.faecher is not None                 # ein Bin mit Fächern bleibt Gridfinity
        knopf_flach = self.auswahl_bauart.knoepfe[1]
        knopf_flach.setEnabled(not faecher)
        knopf_flach.setToolTip(tx("einsatz.flach.faecher_gesperrt_tipp") if faecher else "")
        for w in (self.label_groesse_gf, self.huelle_groesse_gf, self.label_hoehe_gf, self.huelle_hoehe_gf,
                  self.huelle_lippe_gf):
            w.setVisible(not flach)
        for w in (self.label_flach_mass, self.huelle_flach_mass, self.label_flach_rand, self.feld_flach_rand,
                  self.label_flach_hoehe, self.feld_flach_hoehe, self.label_flach_hoehe_hinweis, self.label_flach_bett,
                  self.label_flach_bett_warnung):
            w.setVisible(flach)
        self.gruppen["ueberstand"].setVisible(not flach)
        self.gruppen["fuss"].label_titel.setText(tx("einsatz.magnete.titel_flach") if flach
                                                 else tx("einsatz.eigenschaften.fuss"))
        b, t = e.flach_mass_mm
        self.feld_flach_breite.setValue(b)
        self.feld_flach_tiefe.setValue(t)
        self.feld_flach_rand.setValue(e.flach_rand_mm)
        self.feld_flach_rand.setEnabled(e.groesse_automatisch)
        self.feld_flach_hoehe.setValue(e.flach_hoehe_mm or 0.0)
        if not flach:
            return
        liste = self.taschen_liste
        auto = em.flach_hoehe_automatisch(e, liste)
        werte = {"auto": _mm_kurz(auto), "boden": _mm_kurz(em.flach_boden_mm(e)),
                 "tasche": _mm_kurz(em._tiefste_mm(e, liste))}
        self.label_flach_hoehe_hinweis.setText(tx("einsatz.flach.hoehe_hinweis_auto" if e.flach_hoehe_mm is None
                                                  else "einsatz.flach.hoehe_hinweis_hand", **werte))
        from . import drucken
        befund = drucken.flach_bett_befund(e, self.drucker)
        bett = self.drucker.bett
        if befund is None:
            text = tx("einsatz.flach.bett_passt", drucker=self.drucker.anzeige,
                      breite=sprache.zahl(bett.breite_mm, 3, kuerzen=True),
                      tiefe=sprache.zahl(bett.tiefe_mm, 3, kuerzen=True))
        else:
            b_, t_ = e.aussen_mm                      # kurz; den ganzen Befund nennt die Liste unter der Draufsicht
            text = tx("einsatz.flach.bett_warnung", b=_mm_kurz(b_), t=_mm_kurz(t_), drucker=self.drucker.anzeige)
        self.label_flach_bett.setVisible(befund is None)
        self.label_flach_bett_warnung.setVisible(befund is not None)
        (self.label_flach_bett if befund is None else self.label_flach_bett_warnung).setText(text)

    def _magnetfelder_fuellen(self, l: gm.Loecher) -> None:
        """Einbau der Magnete (S30a, Block 146): „eingedruckt“ zeigt den Boden darunter und die Höhe der Druckpause
        und sperrt die Schrauben (Tooltip mit Grund; die Werte bleiben stehen). Bei flach statt des Lochmusters die
        feste Regel mit der Zahl der Löcher. Teil von `_felder_fuellen` (unter `_sperre`)."""
        from . import drucken
        e = self.einsatz
        self.auswahl_einbau.waehlen(1 if l.magnet_art == gm.MAGNET_EINGEDRUECKT else 0)
        self.auswahl_einbau.setEnabled(l.magnete)
        self.feld_boden_magnet.setValue(l.boden_unter_magnet_mm)
        for w in (self.label_boden_magnet, self.feld_boden_magnet, self.label_pause):
            w.setVisible(l.eingedrueckt)
        if l.eingedrueckt:
            self.label_pause.setText(tx("einsatz.magnete.pause", hoehe=zahl(drucken.pause_print_z(l))))
        gesperrt = l.eingedrueckt
        self.schalter_schrauben.setEnabled(not gesperrt)
        self.schalter_schrauben.setToolTip(tx("einsatz.magnete.schrauben_gesperrt_tipp") if gesperrt
                                           else tx("einsatz.eigenschaften.schraubloecher_fuss_durchmesser_tiefe_tipp"))
        for f in (self.feld_schraube_d, self.feld_schraube_t):
            f.setEnabled(l.schrauben and not gesperrt)
        flach = e.flach
        self.auswahl_muster.setVisible(not flach)
        self.label_loecher_flach.setVisible(flach)
        if flach:
            n = len(em.schale(e, self.taschen_liste).lochpositionen()) if (l.magnete or l.schrauben_wirksam) else 0
            self.label_loecher_flach.setText(tx("einsatz.magnete.loecher_flach", n=n))

    # Standard-Bin und Fächer (Block 89)

    def plan_aktuell(self) -> fc.Faecherplan | None:
        """Plan der Fächer auf dem aktuellen Innenmaß, None ohne Fächer."""
        return fc.plan_fuer(self.einsatz)

    def wand_ids(self) -> list[str]:
        """Gewählte Wände: die angeklickte samt fluchtenden Stücken, mit `wand_einzeln` nur sie."""
        plan = self.plan_aktuell()
        if self.wand_gewaehlt is None or plan is None or plan.wand(self.wand_gewaehlt) is None:
            return []
        return [self.wand_gewaehlt] if self.wand_einzeln else fc.flucht(plan, self.wand_gewaehlt)

    def _faecher_abwaehlen(self) -> None:
        self.wand_gewaehlt = None
        self.wand_einzeln = False
        self.fach_gewaehlt = None

    def _faecher_zeigen(self) -> None:
        plan = self.plan_aktuell()
        self.draufsicht.faecher_setzen(plan, faecher_ursprung(self.einsatz) if plan is not None else (0.0, 0.0),
                                       self.wand_ids(), self.fach_gewaehlt,
                                       fc.fachhoehe_mm(self.einsatz) if plan is not None else None)

    def _ziel_fach(self) -> str | None:
        """Fach, auf das sich der Abschnitt FÄCHER bezieht: das gewählte, bei nur einem Fach dieses."""
        plan = self.plan_aktuell()
        if plan is None:
            return None
        if self.fach_gewaehlt is not None and plan.feld(self.fach_gewaehlt) is not None:
            return self.fach_gewaehlt
        felder = plan.felder()
        return felder[0].id if len(felder) == 1 else None

    def _wand_status(self) -> str:
        """Statustext zur gewählten Wand: lichte Weiten und was Klick, Strg, Alt und Entf tun."""
        ids = self.wand_ids()
        plan = self.plan_aktuell()
        if not ids or plan is None:
            return ""
        richtung = tx("einsatz.richtung.senkrecht") if plan.wand(ids[0]).wand.achse == sp.X else \
            tx("einsatz.richtung.waagrecht")
        teile = len(fc.flucht(plan, ids[0]))
        etikett = fc.etikett(plan, ids[0])
        if len(ids) > 1:
            return tx("einsatz.wand_status.fluchtend", n=len(ids), richtung=richtung, etikett=etikett)
        if teile > 1:
            return tx("einsatz.wand_status.einzeln", teile=teile, richtung=richtung, etikett=etikett)
        return tx("einsatz.wand_status.meldung", richtung=richtung, etikett=etikett)

    def wand_waehlen(self, id: str | None, einzeln: bool = False) -> None:
        """Trennwand wählen (Block 89): ohne `einzeln` samt der Stücke, die mit ihr fluchten (Querwand eines
        Rasters), mit `einzeln` (Strg) nur sie. Alles andere ist dann nicht mehr gewählt."""
        plan = self.plan_aktuell()
        if id is not None and (plan is None or plan.wand(id) is None):
            id = None
        self.wand_gewaehlt = id
        self.wand_einzeln = bool(einzeln) and id is not None
        self.fach_gewaehlt = None
        if id is not None:
            self.oeffnung_ids = set()
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = None
            self.linie_gewaehlt = self.zone_gewaehlt = self.text_gewaehlt = None
        self._auswahl_zeigen()
        if id is not None:
            self._melden(self._wand_status())

    def fach_waehlen(self, id: str | None) -> None:
        """Fach wählen; None wählt Wand und Fach ab."""
        plan = self.plan_aktuell()
        if id is not None and (plan is None or plan.feld(id) is None):
            id = None
        self.wand_gewaehlt = None
        self.wand_einzeln = False
        self.fach_gewaehlt = id
        if id is not None:
            self.oeffnung_ids = set()
            self.gewaehlt = self.mulde_gewaehlt = self.form_gewaehlt = None
            self.linie_gewaehlt = self.zone_gewaehlt = self.text_gewaehlt = None
        self._auswahl_zeigen()

    def _faecherfelder_fuellen(self) -> None:
        """Gruppe Fächer und Seite Wand/Fach nach Plan und Auswahl. Läuft unter `_sperre`. Kommt ein Plan dazu,
        klappt die Gruppe auf (ohne den gemerkten Zustand zu ändern)."""
        plan = self.plan_aktuell()
        self.faecher_panel.setVisible(plan is not None)
        self.label_keine_faecher.setVisible(plan is None)
        g = self.gruppen["faecher"]
        g.setVisible(plan is not None)       # Block 144: Gruppe nur bei einem Bin mit Fächern (Standard-Bin „Fächer“)
        if plan is not None and not getattr(self, "_faecher_auf", False):
            g.setAufgeklappt(True, merken=False)
        elif plan is None and getattr(self, "_faecher_auf", False):     # Fächer weg: gemerkter Zustand gilt wieder
            g.setAufgeklappt(bool(gruppen_zustand.get(g.schluessel, False)), merken=False)
        self._faecher_auf = plan is not None
        ids = self.wand_ids()
        for a, knopf, an in ((self.aktion_wand_hier[sp.X], self.knoepfe_wand[sp.X], plan is not None),
                             (self.aktion_wand_hier[sp.Y], self.knoepfe_wand[sp.Y], plan is not None),
                             (self.aktion_wand_lage, self.knopf_wand_lage, bool(ids)),
                             (None, self.knopf_wand_entfernen, bool(ids)),
                             (self.aktion_faecher_gleich, self.knopf_faecher_gleich, plan is not None)):
            knopf.setEnabled(an)
            if a is not None:
                a.setEnabled(an)
        if plan is None:
            return
        n = len(plan.felder())
        gleich = fc.gleich_geteilt(plan)
        text = tx("einsatz.anzahl.faecher", n=n)
        if gleich is not None and n > 1:
            text += tx("einsatz.faecherfelder_fuellen.gleich_geteilt", x=gleich[0], y=gleich[1])
        self.label_faecher.setText(text)
        self.feld_wandstaerke.setValue(fc.wanddicke(plan))
        self.feld_wandradius.setValue(fc.wandradius(plan))
        hinweis = next((b.text for b in self.befunde if b.art == "wandradius_begrenzt"), "")
        self.label_wandradius_hinweis.setText(hinweis)
        self.label_wandradius_hinweis.setVisible(bool(hinweis))
        if ids:
            richtung = tx("einsatz.richtung.senkrecht") if plan.wand(ids[0]).wand.achse == sp.X else \
                tx("einsatz.richtung.waagrecht")
            stuecke = tx("einsatz.faecherfelder_fuellen.stuecke", n=len(ids)) if len(ids) > 1 else ""
            self.label_wand.setText(tx("einsatz.faecherfelder_fuellen.wand", richtung=richtung, stuecke=stuecke,
                                       etikett=fc.etikett(plan, ids[0])))
        elif self.fach_gewaehlt is not None and plan.feld(self.fach_gewaehlt) is not None:
            self.label_wand.setText(tx("einsatz.faecherfelder_fuellen.fach_lichte_weite",
                                       fach_text=fc.fach_text(plan, self.fach_gewaehlt)))
        else:
            self.label_wand.setText("")
        self._scoopfelder_fuellen(plan)

    def _scoopfelder_fuellen(self, plan: fc.Faecherplan) -> None:
        """Wand, Radius und Hinweis des Scoops im gewählten Fach (Block 136). Läuft unter `_sperre`."""
        fach = self.fach_gewaehlt if self.fach_gewaehlt is not None and plan.feld(self.fach_gewaehlt) else None
        s = fc.scoop(plan, fach) if fach is not None else None
        for a in (*self.aktion_scoop_wand.values(), self.aktion_scoop_aus):
            a.setEnabled(fach is not None)
        for wand, a in self.aktion_scoop_wand.items():
            a.setChecked(s is not None and s.wand == wand)
        self.aktion_scoop_aus.setChecked(s is None)
        self.aktion_scoop_radius.setEnabled(s is not None)
        self.auswahl_scoop.setCurrentIndex(self.auswahl_scoop.findData(s.wand) if s is not None else 0)
        self.feld_scoop_radius.setEnabled(s is not None)
        self.feld_scoop_radius.setValue(s.radius_mm if s is not None else fc.SCOOP_STANDARD_MM)
        hinweis = ""
        if fach is not None:
            hinweis = next((b.text for b in self.befunde if b.art == "scoop_begrenzt" and b.fach_id == fach), "")
        self.label_scoop_hinweis.setText(hinweis)
        self.label_scoop_hinweis.setVisible(bool(hinweis))

    def _faecher_sperren(self) -> None:
        """Bei einem Bin mit Fächern alles sperren, was er nicht hat, mit Hinweis im Tooltip. Ohne Fächer bekommen
        die Elemente ihren Tooltip zurück; Elemente mit eigener Freigabe bleiben, wie `_felder_fuellen` sie setzt."""
        an = self.einsatz.faecher is not None
        # frei seit Block 136: Kreis, Rechteck, Langloch, Sechskant, „Raster …“, Text und Code (im Fach)
        immer = [self.knopf_anordnen, self.schalter_groesse, self.feld_taschentiefe, self.feld_offset, self.feld_fase,
                 self.feld_steg, self.knopf_mulde, self.knopf_linie,
                 self.tabelle, self.aktion_mulde, self.aktion_linie, self.aktion_anordnen,
                 self.aktion_hinzufuegen, self.aktion_fase, self.aktion_fase_standard]
        # Überstand und Unterseite bleiben frei (Block 127): die Fächer wachsen in den Überstand
        bedingt = [self.knopf_hinzufuegen, self.feld_oeffnung_fase, self.knopf_oeffnung_standard]
        immer_ids = {id(w) for w in immer}
        for w in immer + bedingt:
            schluessel = id(w)
            if an:
                if schluessel not in self._tooltips:
                    self._tooltips[schluessel] = w.toolTip()
                w.setEnabled(False)
                w.setToolTip(faecher_gesperrt())
            else:
                if schluessel in self._tooltips:
                    w.setToolTip(self._tooltips.pop(schluessel))
                if schluessel in immer_ids:
                    w.setEnabled(True)
        if an:
            v = self.draufsicht
            v.wand_modus_setzen(None)
            v.mulden_modus_setzen(False)
            v.linien_modus_setzen(False)
            # Form-, Text- und Zapfenmodus bleiben: die Werkzeuge gelten im Bin mit Fächern (Blöcke 135, 136)

    def _standardbin_dialog(self, werte: dict, nur_faecher: bool) -> dict | None:
        dialog = StandardBinDialog(self, werte, nur_faecher, self.drucker, self.auswahl_farbboden.art())
        try:
            return dialog.werte() if dialog.exec() == QDialog.Accepted else None
        finally:
            dialog.deleteLater()

    def _wand_lage_dialog(self, titel: str, text: str, wert: float, von: float, bis: float) -> float | None:
        zahl_, ok = QInputDialog.getDouble(self, titel, text, wert, von, bis, 1)
        return float(zahl_) if ok else None

    def standardbin_neu(self, werte: dict | None = None, fragen: bool = True) -> bool:
        """Standard-Bin (S51, S52a, Block 127): fragt Art, Größe, Höhe, Fächer, Lippe, Löcher, Überstand und
        „Taschenboden zweifarbig“ ab, beginnt einen neuen Einsatz (Rückfrage bei ungespeicherten Änderungen) und legt
        den Bin in einem Schritt an. „Fächer“ gibt einen Bin mit gleichen Fächern, „voll“ einen massiven Einsatz mit
        fester Größe und Höhe, in den sofort Werkzeuge, Formen und Raster gesetzt werden können. Ungespeichert; der
        Name („Bin 2×1×6 2×1“, „Bin 2×1×6 voll“) ist der Vorschlag beim Speichern. Steht "bodenart" in den Werten
        (Block 131, eine Stufe aus `em.BODEN_ARTEN`; früher "boden_farbig" als Wahrheitswert), setzt das die globale
        Einstellung wie die Auswahl der Seitenleiste; fehlt der Schlüssel, bleibt sie."""
        start = self._standardbin_start()
        if werte is None:
            werte = self.standardbin_abfrage(dict(start), False)
            if werte is None:
                return False
        werte = {**start, **werte}
        voll = werte.get("art") == STANDARDBIN_VOLL
        text, ok = standardbin_text(werte)
        if not ok:
            self._melden(tx("einsatz.standardbin_neu.kein_standard_bin_angelegt", text=text))
            return False
        if not self.neu(fragen):
            return False
        self._standardbin_vorgabe = {k: v for k, v in werte.items() if k not in ("boden_farbig", "bodenart")}
        self._standardbin_gewaehlt = True
        art = werte.get("bodenart", werte.get("boden_farbig"))
        if art is not None:
            art = em.bodenart_aus(art)
            # verglichen mit der Seitenleiste, die wie der Dialog die eingestellte Stufe zeigt (auch ein auf dem
            # Drucker wirkungsloses „mitgedruckt“): unverändert übernommen, bleibt die Einstellung
            if art != self.auswahl_farbboden.art():
                self.auswahl_farbboden.art_setzen(art)      # globale Einstellung wie in der Seitenleiste
                self._farbboden_melden()

        def wirkung(e: Einsatz) -> None:
            e.name = standardbin_name(werte)
            e.bauart = gm.BAUART_GRIDFINITY        # auch wenn die Einsatz-Vorgaben über `neu()` flach setzen
            e.breite, e.tiefe, e.hoehe = int(werte["breite"]), int(werte["tiefe"]), int(werte["hoehe"])
            e.groesse_automatisch = False
            e.lippe = bool(werte["lippe"])
            # Maße der Löcher aus den Einsatz-Vorgaben (S93, über `neu()`), Schalter und Muster aus dem Dialog
            e.loecher = replace(e.loecher or gm.Loecher(), magnete=bool(werte["magnete"]),
                                schrauben=bool(werte["schrauben"]), muster=gm.Lochmuster(werte["muster"]))
            ueberstand = werte.get("ueberstand") or {}
            unterseite = werte.get("unterseite") or {}
            e.ueberstand = {s: round(min(max(float(ueberstand.get(s, 0.0) or 0.0), 0.0), gm.UEBERSTAND_MAX_MM), 3)
                            for s in gm.SEITEN}
            e.unterseite = {s: gm.FLACH if unterseite.get(s) == gm.FLACH else gm.FUSS for s in gm.SEITEN}
            if not voll:
                fc.faecher_gleich(e, int(werte["faecher_x"]), int(werte["faecher_y"]),
                                  werte.get("trennwand_mm", gm.TRENNWAND_MM), werte.get("trennwand_radius_mm", 0.0))
        self._aendern(tx("einsatz.schritt.standard_bin"), wirkung)
        schluessel = ("einsatz.standardbin_neu.neuer_voller_bin" if voll
                      else "einsatz.standardbin_neu.neuer_standard_bin_waende")
        self._melden(tx(schluessel, name=self.einsatz.name, text=text))
        return True

    def _standardbin_start(self) -> dict:
        """Startwerte des Standard-Bin-Dialogs: bis zur ersten Wahl in dieser Sitzung Stapellippe und Löcher aus den
        Einsatz-Vorgaben (S93), danach das zuletzt Gewählte."""
        start = {**STANDARDBIN_VORGABE, **self._standardbin_vorgabe}
        if self._standardbin_gewaehlt:
            return start
        v = em.einsatz_vorgaben()
        if "lippe" in v:
            start["lippe"] = v["lippe"]
        if "loecher" in v:
            l = v["loecher"] or {}
            start["magnete"] = bool(l.get("magnete", False))
            start["schrauben"] = bool(l.get("schrauben", False))
            start["muster"] = l.get("muster", gm.Lochmuster.ALLE.value)
        for k in ("trennwand_mm", "trennwand_radius_mm"):     # Block 140
            if k in v:
                start[k] = v[k]
        return start

    def faecher_gleich_teilen(self, x: int | None = None, y: int | None = None) -> bool:
        """Fächer des offenen Bins neu in x × y gleiche Fächer teilen, ein Schritt. Ohne x und y fragt der Dialog.
        Wurden Wände verschoben, entfernt oder ergänzt, fragt es vorher nach."""
        e = self.einsatz
        plan = self.plan_aktuell()
        if plan is None:
            self._melden(tx("einsatz.faecher_gleich_teilen.bin_faechern_laesst_faecher"))
            return False
        if x is None or y is None:
            vorgabe = {**self._standardbin_vorgabe, "art": STANDARDBIN_FAECHER, "breite": e.breite,
                       "tiefe": e.tiefe, "hoehe": e.hoehe or 0, "ueberstand": dict(e.ueberstand),
                       "trennwand_mm": fc.wanddicke(plan), "trennwand_radius_mm": fc.wandradius(plan)}
            gleich = fc.gleich_geteilt(plan)
            if gleich is not None:
                vorgabe["faecher_x"], vorgabe["faecher_y"] = gleich
            werte = self.standardbin_abfrage(vorgabe, True)
            if werte is None:
                return False
            x, y = int(werte["faecher_x"]), int(werte["faecher_y"])
            wand = werte.get("trennwand_mm", fc.wanddicke(plan))
            radius = werte.get("trennwand_radius_mm", fc.wandradius(plan))
        else:
            wand, radius = fc.wanddicke(plan), fc.wandradius(plan)
        try:
            neu = fc.gleich_teilen(*fc.innenmass(e), x, y, wand, radius)
        except ValueError as fehler:
            self._melden(str(fehler))
            return False
        gleich_vorher = fc.gleich_geteilt(plan)
        behalten = gleich_vorher == (x, y)
        if behalten:
            # dieselbe Teilung, nur Stärke oder Radius neu (Block 140): wie in der Gruppe „Fächer“, die Scoops bleiben
            neu = fc.wandwerte_aendern(plan, wand, radius)
        if gleich_vorher is None and not self.rueckfrage(
                tx("einsatz.faecher_gleich_teilen.faecher_gleich_teilen"),
                tx("einsatz.faecher_gleich_teilen.waende_wurden_hand_geaendert", x=x, y=y)
                + (tx("einsatz.faecher_gleich_teilen.scoops_zusatz") if fc.hat_scoops(plan) else "")):
            return False
        # die Scoops fallen weg (Block 136); nach Wänden von Hand hat die Rückfrage oben das schon gesagt
        if fc.hat_scoops(plan) and gleich_vorher is not None and not behalten and not self.rueckfrage(
                tx("einsatz.faecher_gleich_teilen.faecher_gleich_teilen"),
                tx("einsatz.faecher_gleich_teilen.scoops_fallen_weg", x=x, y=y)):
            return False
        self._faecher_abwaehlen()
        if not self._aendern(tx("einsatz.schritt.faecher_gleich_teilen"), lambda ein: setattr(ein, "faecher", neu)):
            self._melden(tx("einsatz.faecher_gleich_teilen.faecher_sind_schon_x", x=x, y=y))
            return False
        self._melden(tx("einsatz.faecher_gleich_teilen.faecher_gleich_geteilt_x", x=x, y=y,
                        fach_text=fc.fach_text(neu, neu.felder()[0].id)))
        return True

    def waende_verschieben(self, ids: list[str], pos: float) -> bool:
        """Wände (gleiche Achse und Lage) auf die Lage `pos` im Plan setzen, begrenzt auf das Mindestfach; ein
        Schritt."""
        plan = self.plan_aktuell()
        ids = list(ids)
        if plan is None or not ids or any(plan.wand(i) is None for i in ids):
            return False
        name = tx("einsatz.schritt.wand_verschieben") if len(ids) == 1 else tx("einsatz.schritt.waende_verschieben")

        def wirkung(e: Einsatz) -> None:
            e.faecher = fc.plan_fuer(e)
            fc.waende_setzen(e.faecher, ids, pos)
        if not self._aendern(name, wirkung):
            self._faecher_zeigen()                  # Vorschau des Ziehens zurücknehmen
            return False
        self._melden(tx("einsatz.waende_verschieben.meldung", name=name, etikett=fc.etikett(self.einsatz.faecher, ids[0])))
        return True

    def wand_entfernen(self, ids: list[str] | None = None) -> bool:
        """Gewählte Wand samt fluchtenden Stücken (oder `ids`) entfernen, ein Schritt. Trägt eine Wand auf beiden
        Seiten weitere Wände, bleibt sie, und die Meldung sagt warum."""
        ids = list(ids) if ids else self.wand_ids()
        plan = self.plan_aktuell()
        if plan is None or not ids:
            return False
        grund = fc.entfernen_grund(plan, ids)
        if grund:
            self._melden(tx("einsatz.wand_entfernen.wand_nicht_entfernt", grund=grund))
            return False
        self._faecher_abwaehlen()

        verloren = []

        def wirkung(e: Einsatz) -> None:
            e.faecher = fc.plan_fuer(e)
            verloren.append(fc.waende_entfernen(e.faecher, ids))
        ok = self._aendern(tx("einsatz.schritt.wand_entfernen") if len(ids) == 1 else
                           tx("einsatz.schritt.waende_entfernen"), wirkung)
        if ok:
            n = len(self.einsatz.faecher.felder())
            weg = verloren[-1] if verloren else 0
            self._melden(tx("einsatz.wand_entfernen.entfernt", faecher=tx("einsatz.anzahl.faecher", n=n))
                         + (tx("einsatz.scoop.weg_mit_wand", n=weg) if weg else ""))
        return ok

    def _wand_knoepfe_zeigen(self, achse) -> None:
        """Knöpfe „Wand senkrecht/waagrecht“ folgen dem Werkzeug der Draufsicht."""
        for a, knopf in self.knoepfe_wand.items():
            if knopf.isChecked() != (a == achse):
                knopf.blockSignals(True)
                knopf.setChecked(a == achse)
                knopf.blockSignals(False)

    def wand_teilen(self, feld: str, achse: str, pos: float) -> str | None:
        """Neue Wand im Fach `feld` bei `pos` (vom Rand gezogen oder ins Fach geklickt), ein Schritt; danach
        gewählt."""
        plan = self.plan_aktuell()
        if plan is None:
            return None
        probe = plan.kopie()
        try:
            wand = probe.teilen(feld, achse, pos)
        except ValueError as fehler:
            self._melden(str(fehler))
            self._faecher_zeigen()
            return None

        def wirkung(e: Einsatz) -> None:
            e.faecher = fc.plan_fuer(e)
            e.faecher.teilen(feld, achse, pos)
        self._aendern(tx("einsatz.schritt.wand_einziehen"), wirkung)
        self.wand_waehlen(wand, einzeln=True)
        return wand

    def wand_lage_dialog(self, id: str | None = None) -> bool:
        """„Lage der Wand …“ und Doppelklick: lichte Weite des Fachs links bzw. vorne der Wand abfragen und die
        gewählten Wände so setzen (in den Grenzen des Mindestfachs)."""
        if id is not None and id not in self.wand_ids():
            self.wand_waehlen(id)
        ids = self.wand_ids()
        plan = self.plan_aktuell()
        if not ids or plan is None:
            self._melden(tx("einsatz.wand_lage_dialog.erst_wand_anklicken"))
            return False
        lage = plan.wand(ids[0])
        links, _rechts = fc.lichte_weiten(plan, ids[0])
        lo, hi = fc.grenzen(plan, ids)
        von, bis = links + lo - lage.wand.pos, links + hi - lage.wand.pos
        seite = sp.seiten(lage.wand.achse)[0]
        wert = self.wand_lage_abfrage(tx("einsatz.wand_lage_dialog.lage_wand"),
                                      tx("einsatz.wand_lage_dialog.lichte_weite_fachs_mm", seite=seite,
                                         von=zahl(von), bis=zahl(bis)), round(links, 1), round(von, 1),
                                      round(bis, 1))
        if wert is None:
            return False
        return self.waende_verschieben(ids, fc.lage_fuer_weite(plan, ids[0], wert))

    def scoop_setzen(self, wand: str | None, radius_mm: float | None = None, fach: str | None = None,
                     kennung: object = None) -> bool:
        """Scoop im gewählten Fach (oder `fach`) an die Wand `wand` setzen bzw. mit None abschalten, ein Schritt
        (Block 136). Ohne `radius_mm` bleibt der bisherige Radius, beim neuen Scoop der Standard. Wird der Radius
        durch das Fach begrenzt, nennt die Statuszeile den Grund (gelber Hinweis auf der Seite des Fachs)."""
        fach = fach if fach is not None else self.fach_gewaehlt
        plan = self.plan_aktuell()
        if plan is None or fach is None or plan.feld(fach) is None:
            self._melden(tx("einsatz.scoop.erst_fach"))
            return False

        def wirkung(e: Einsatz) -> None:
            e.faecher = fc.plan_fuer(e)
            fc.scoop_setzen(e.faecher, fach, wand, radius_mm)
        if self.fach_gewaehlt != fach:
            self.fach_waehlen(fach)
        if not self._aendern(tx("einsatz.schritt.scoop"), wirkung, kennung):
            return False
        hinweis = next((b.text for b in self.befunde if b.art == "scoop_begrenzt" and b.fach_id == fach), None)
        if wand is None:
            self._melden(tx("einsatz.scoop.entfernt"))
        else:
            s = fc.scoop(self.einsatz.faecher, fach)
            self._melden(hinweis or tx("einsatz.scoop.gesetzt", wand=tx(f"befunde.seite.{wand}"),
                                       radius=zahl(s.radius_mm)))
        return True

    def wandwerte_setzen(self, wand_mm: float | None = None, radius_mm: float | None = None,
                         kennung: object = None) -> bool:
        """Stärke und/oder Radius aller Trennwände (Block 140), ein Schritt; `kennung`: schnelle Änderungen desselben
        Felds verschmelzen. Die Wände bleiben auf ihrer Mittellinie, gleich geteilte Fächer werden mit der neuen Stärke
        wieder gleich geteilt (`faecher.wandwerte_aendern`)."""
        if self.plan_aktuell() is None:
            self._melden(tx("einsatz.faecher_gleich_teilen.bin_faechern_laesst_faecher"))
            return False

        def wirkung(e: Einsatz) -> None:
            e.faecher = fc.wandwerte_aendern(fc.plan_fuer(e), wand_mm, radius_mm)
        if not self._aendern(tx("einsatz.schritt.trennwand"), wirkung, kennung):
            return False
        plan = self.plan_aktuell()
        hinweis = next((b.text for b in self.befunde if b.art == "wandradius_begrenzt"), None)
        self._melden(hinweis or tx("einsatz.trennwand.gesetzt", staerke=zahl(fc.wanddicke(plan)),
                                   radius=zahl(fc.wandradius(plan))))
        return True

    def _scoop_feld_geaendert(self) -> None:
        """Auswahl der Wand oder Radius auf der Seite des Fachs geändert."""
        wand = self.auswahl_scoop.currentData()
        radius = float(self.feld_scoop_radius.value()) if wand is not None else None
        # Schritte am Radiusfeld (Pfeile, Rad) verschmelzen zu einem Schritt im Verlauf, wie bei anderen Zahlfeldern
        kennung = ("scoop", "radius", self.fach_gewaehlt) if wand is not None and wand == self._scoop_wand() else None
        self.scoop_setzen(wand, radius, kennung=kennung)

    def _scoop_wand(self) -> str | None:
        plan = self.plan_aktuell()
        fach = self.fach_gewaehlt
        s = fc.scoop(plan, fach) if plan is not None and fach is not None and plan.feld(fach) else None
        return s.wand if s is not None else None

    def scoop_radius_dialog(self, fach: str | None = None) -> bool:
        """„Radius …“ im Rechtsklick des Fachs: Radius des Scoops abfragen (3 mm bis `SCOOP_MAX_MM`; durch Fachhöhe
        und halbe Fachweite begrenzt wird beim Bauen, mit Hinweis)."""
        fach = fach if fach is not None else self.fach_gewaehlt
        plan = self.plan_aktuell()
        s = fc.scoop(plan, fach) if plan is not None and fach is not None and plan.feld(fach) else None
        if s is None:
            self._melden(tx("einsatz.scoop.erst_scoop"))
            return False
        wert = self.scoop_radius_abfrage(tx("einsatz.scoop.radius_titel"),
                                         tx("einsatz.scoop.radius_frage", von=zahl(fc.SCOOP_MIN_MM),
                                            bis=zahl(fc.SCOOP_MAX_MM)), round(s.radius_mm, 1), fc.SCOOP_MIN_MM,
                                         fc.SCOOP_MAX_MM)
        if wert is None:
            return False
        return self.scoop_setzen(s.wand, wert, fach)

    # Scoop am Rechteck (Block 140): Seite „Auswahl · Form“ und Untermenü im Rechtsklick der Form. Die Wand steht in
    # der Datei im Rahmen der Form; angezeigt und gewählt wird sie, wie sie im Bin erscheint (an einer gespiegelten
    # Tasche tauschen links und rechts, `form_scoop.wand_im_bin`).

    def _form_im_bin(self, id: str | None) -> em.FormImBin | None:
        return next((f for f in self.formen_liste if f.id == id), None) if id is not None else None

    def _form_scoop_sperre(self, f: em.FormImBin | None) -> str | None:
        """Warum die Form keinen Scoop bekommt (Tooltip der gesperrten Felder), None: möglich."""
        if f is None:
            return tx("einsatz.scoop.erst_form")
        grund = fs.sperrgrund(f)
        if grund == "art":
            return tx("einsatz.scoop.form_nur_rechteck")
        if grund == "erhoehend":
            return tx("einsatz.scoop.form_nicht_erhoehend")
        return None

    def form_scoop_setzen(self, wand: str | None, radius_mm: float | None = None, id: str | None = None,
                          kennung: object = None) -> bool:
        """Scoop des gewählten Rechtecks (oder `id`) an die Seite `wand` (wie im Bin zu sehen) setzen bzw. mit None
        abschalten, ein Schritt „Scoop ändern“. Ohne `radius_mm` bleibt der bisherige Radius, beim neuen Scoop der
        Standard; Eingabe 3 bis 200 mm, begrenzt wird beim Bauen (gelber Hinweis)."""
        id = id if id is not None else self.form_gewaehlt
        f = self._form_im_bin(id)
        grund = self._form_scoop_sperre(f)
        # einen gespeicherten Scoop an einem erhöhenden Rechteck darf man abschalten
        if grund is not None and not (wand is None and fs.sperrgrund(f) == "erhoehend"):
            self._melden(grund)
            return False
        alt = f.form.scoop
        if wand is None:
            neu = None
        else:
            if wand not in fc.SCOOP_WAENDE:
                raise ValueError(tx("befunde.scoop.wand_unbekannt", wand=repr(wand)))
            r = radius_mm if radius_mm is not None else alt.radius_mm if alt is not None else fc.SCOOP_STANDARD_MM
            neu = fc.Scoop(fs.wand_im_bin(wand, f.gespiegelt), fc._radius_lesen(r))

        def wirkung(e: Einsatz) -> None:
            em.form_suchen(e, id)[0].scoop = neu
        if not self._aendern(tx("einsatz.schritt.scoop"), wirkung, kennung):
            return False
        if wand is None:
            self._melden(tx("einsatz.scoop.entfernt"))
        else:
            hinweis = next((b.text for b in self.befunde if b.art == "scoop_begrenzt" and b.form_id == id), None)
            self._melden(hinweis or tx("einsatz.scoop.gesetzt", wand=tx(f"befunde.seite.{wand}"),
                                       radius=zahl(neu.radius_mm)))
        return True

    def _form_scoop_wand(self, f: em.FormImBin | None) -> str | None:
        """Wand des Scoops, wie sie im Bin erscheint, oder None."""
        if f is None or f.form.scoop is None:
            return None
        return fs.wand_im_bin(f.form.scoop.wand, f.gespiegelt)

    def _form_scoop_feld_geaendert(self) -> None:
        """Auswahl der Wand oder Radius auf der Seite der Form geändert; Schritte am Radiusfeld verschmelzen."""
        f = self._form_im_bin(self.form_gewaehlt)
        wand = self.auswahl_form_scoop.currentData()
        radius = float(self.feld_form_scoop_radius.value()) if wand is not None else None
        kennung = (("scoop", "radius", self.form_gewaehlt) if wand is not None and wand == self._form_scoop_wand(f)
                   else None)
        if not self.form_scoop_setzen(wand, radius, kennung=kennung):
            self._sperre = True
            try:
                self._form_scoop_fuellen(f)
            finally:
                self._sperre = False

    def form_scoop_radius_dialog(self, id: str | None = None) -> bool:
        """„Radius …“ im Rechtsklick des Rechtecks: Radius des Scoops abfragen (3 mm bis `SCOOP_MAX_MM`)."""
        id = id if id is not None else self.form_gewaehlt
        f = self._form_im_bin(id)
        wand = self._form_scoop_wand(f)
        if wand is None or self._form_scoop_sperre(f) is not None:
            self._melden(tx("einsatz.scoop.form_erst_scoop"))
            return False
        wert = self.scoop_radius_abfrage(tx("einsatz.scoop.radius_titel"),
                                         tx("einsatz.scoop.form_radius_frage", von=zahl(fc.SCOOP_MIN_MM),
                                            bis=zahl(fc.SCOOP_MAX_MM)), round(f.form.scoop.radius_mm, 1),
                                         fc.SCOOP_MIN_MM, fc.SCOOP_MAX_MM)
        if wert is None:
            return False
        return self.form_scoop_setzen(wand, wert, id)

    def _form_scoop_fuellen(self, f: em.FormImBin | None) -> None:
        """Zeile „Scoop“ der Form und Haken im Untermenü: Wand, Radius, gesperrt mit Grund. Läuft unter `_sperre`."""
        grund = self._form_scoop_sperre(f)
        wand = self._form_scoop_wand(f)
        frei = grund is None
        # erhöhend mit gespeichertem Scoop: nur „keiner“ wählbar (abschalten), Wände und Radius gesperrt
        nur_aus = f is not None and fs.sperrgrund(f) == "erhoehend" and wand is not None
        self.auswahl_form_scoop.setCurrentIndex(self.auswahl_form_scoop.findData(wand) if wand is not None else 0)
        self.auswahl_form_scoop.setEnabled(frei or nur_aus)
        modell = self.auswahl_form_scoop.model()
        for i in range(1, self.auswahl_form_scoop.count()):
            if hasattr(modell, "item") and modell.item(i) is not None:
                modell.item(i).setEnabled(frei)
        self.feld_form_scoop_radius.setEnabled(frei and wand is not None)
        self.feld_form_scoop_radius.setValue(f.form.scoop.radius_mm if f is not None and f.form.scoop is not None
                                             else fc.SCOOP_STANDARD_MM)
        self.auswahl_form_scoop.setToolTip(grund if grund is not None and f is not None
                                           else tx("einsatz.scoop.form_wand_tipp"))
        self.feld_form_scoop_radius.setToolTip(grund if grund is not None and f is not None
                                               else tx("einsatz.scoop.form_radius_tipp"))
        for w, a in self.aktion_form_scoop_wand.items():
            a.setEnabled(frei)
            a.setChecked(wand == w)
            a.setToolTip(grund or tx("einsatz.scoop.form_wand_tipp"))
        self.aktion_form_scoop_aus.setEnabled(frei or nur_aus)
        self.aktion_form_scoop_aus.setChecked(wand is None)
        self.aktion_form_scoop_aus.setToolTip(grund or tx("einsatz.scoop.form_aus_tipp"))
        self.aktion_form_scoop_radius.setEnabled(frei and wand is not None)
        self.aktion_form_scoop_radius.setToolTip(grund or tx("einsatz.scoop.form_radius_tipp"))

    def _wand_live(self, ids: list, pos: float) -> None:
        self._live_anstossen(("wand", tuple(ids), pos))

    def _wand_vorschau(self, ids: list[str], pos: float) -> None:
        """Beim Ziehen einer Wand: ist die Rechnung schnell (unter 50 ms), bekommt die 3D-Vorschau den vorläufigen
        Stand (gedrosselt wie die Live-Prüfung)."""
        s = self.vorschau.steuerung
        if not (self.vorschau.isVisible() and s.schnell):
            return
        kopie = Einsatz.aus_json(self.einsatz.nach_json())
        if kopie.faecher is None or any(kopie.faecher.wand(i) is None for i in ids):
            return
        fc.waende_setzen(kopie.faecher, ids, pos)
        s.anstossen(kopie, self._eintraege())

    # Werkzeuge platzieren und bearbeiten (S20)

    def _vorrat_doppelklick(self, item: QListWidgetItem) -> None:
        kennung = item.data(ROLLE_KENNUNG)
        if kennung:
            self.hinzufuegen(kennung)

    def _hinzufuegen_geklickt(self) -> None:
        kennung = self._vorrat_kennung()
        if kennung:
            self.hinzufuegen(kennung)
        else:
            self._melden(tx("einsatz.hinzufuegen_geklickt.erst_links_werkzeug_waehlen"))

    def hinzufuegen(self, kennung: str, x_mm: float = 0.0, y_mm: float = 0.0, rasten: bool = False) -> str | None:
        """Werkzeug aus der Bibliothek ablegen. Fehlt seine Höhe, wird sie abgefragt und in der Bibliothek
        gespeichert (S22a); Abbrechen lässt sie leer: 15 mm Taschentiefe, in der Liste markiert. Ein Bin mit Fächern
        nimmt keine Werkzeuge auf (Block 89). `rasten` (Ablegen mit der Maus): die Tasche rastet wie beim Ziehen
        (S96), mit Alt beim Ablegen nicht."""
        if self.einsatz.faecher is not None:
            self._melden(tx("einsatz.hinzufuegen.bin_faechern_nimmt_keine"))
            return None
        if self._eintraege().get(kennung) is None:
            self._melden(tx("einsatz.hinzufuegen.werkzeug_gibt_bibliothek_nicht", kennung=kennung))
            return None
        e = self._wirksam(kennung)
        hinweis = tx("einsatz.hinzufuegen.alter_stand_anderen_einsatz") if em.ist_alter_stand(e) else ""
        if e.nicht_verwenden:                    # nur ein Hinweis, verboten ist es nicht (S11b)
            hinweis = tx("einsatz.hinzufuegen.achtung_markiert", name=e.name)
        if e.hoehe_mm is None:
            hoehe = self.hoehe_abfrage(e)
            if hoehe is not None and hoehe > 0:
                self.hoehe_eintragen(kennung, hoehe)
                e = self._wirksam(kennung)
            else:
                hinweis += tx("einsatz.hinzufuegen.hoehe_fehlt_taschentiefe_mm",
                              tiefe_ohne_hoehe=zahl(em.TIEFE_OHNE_HOEHE_MM))
        p = Platzierung(kennung, float(x_mm), float(y_mm))
        if rasten and not self.draufsicht.ablage_frei:
            self._ablage_rasten(p, e)
        try:                                     # Standard des Eintrags als Kopie mit neuen ids (S38)
            if em.standard_anwenden(p, e.standard):
                hinweis += tx("einsatz.hinzufuegen.standard_formen_schnittlinien_zonen")
        except ValueError as fehler:
            hinweis += tx("einsatz.hinzufuegen.ohne_standard_abgelegt", fehler=fehler)
        self._aendern(tx("einsatz.schritt.hinzufuegen"), lambda ein: ein.werkzeuge.append(p), groesse=GROESSE_MITTIG)
        self.waehlen(p.id)
        self._melden(tx("einsatz.hinzufuegen.abgelegt", name=e.name, hinweis=hinweis))
        return p.id

    def _ablage_rasten(self, p: Platzierung, eintrag) -> None:
        """Lage eines abgelegten Werkzeugs um das Einrasten seiner Tasche (mit Offset) ergänzen (S96)."""
        v = self.draufsicht
        try:
            rahmen = em.tasche_aufloesen(self.einsatz, p, eintrag).rahmen()
        except (ValueError, AttributeError, IndexError):
            return
        erg = ra.rasten(rahmen, v.rast_bezuege(), v.rast_wirksam, v._rast_fang_mm(), tasche=True)
        p.x_mm, p.y_mm = round(p.x_mm + erg.dx, 3), round(p.y_mm + erg.dy, 3)

    # Ausrichten und Verteilen bei mehreren gewählten Werkzeugen (S96, Block 128)

    def _werkzeug_huelle(self, id: str) -> ra.Rechteck | None:
        t = next((t for t in self.taschen_liste if t.platzierung.id == id), None)
        return t.rahmen() if t is not None else None

    def _einzeln_verschieben(self, name: str, versatz: dict[str, tuple[float, float]]) -> bool:
        """Jedes Werkzeug um seinen eigenen Versatz, ein Schritt im Verlauf."""
        versatz = {i: v for i, v in versatz.items() if abs(v[0]) > 1e-9 or abs(v[1]) > 1e-9}
        if not versatz:
            self._melden(tx("einsatz.ausrichten.schon"))
            return False

        def wirkung(e: Einsatz) -> None:
            for p in e.werkzeuge:
                if p.id in versatz:
                    dx, dy = versatz[p.id]
                    p.x_mm = round(p.x_mm + dx, 3)
                    p.y_mm = round(p.y_mm + dy, 3)
        return self._aendern(name, wirkung, groesse=GROESSE_LAGE)

    def _huellen(self, ids: list[str] | None) -> tuple[list[str], list[ra.Rechteck]]:
        ids = list(ids if ids is not None else self._ziel_ids())
        paare = [(i, self._werkzeug_huelle(i)) for i in ids]
        paare = [(i, r) for i, r in paare if r is not None]
        return [i for i, _r in paare], [r for _i, r in paare]

    def ausrichten(self, art: str, ids: list[str] | None = None) -> bool:
        """Gewählte Werkzeuge bündig ausrichten (`rastung.AUSRICHTEN`) an ihren Hüllrechtecken (Tasche mit Offset)."""
        ids, rechtecke = self._huellen(ids)
        if len(ids) < 2:
            return False
        versatz = ra.ausrichten(rechtecke, art)
        return self._einzeln_verschieben(tx("einsatz.schritt.ausrichten"), dict(zip(ids, versatz)))

    def verteilen(self, achse: str, ids: list[str] | None = None) -> bool:
        """Gewählte Werkzeuge (mindestens drei) waagrecht ("x") oder senkrecht ("y") mit gleichen Abständen."""
        ids, rechtecke = self._huellen(ids)
        if len(ids) < 3:
            return False
        versatz = ra.verteilen(rechtecke, achse)
        return self._einzeln_verschieben(tx("einsatz.schritt.verteilen"), dict(zip(ids, versatz)))

    def als_standard_speichern(self, platzierung_id: str | None) -> bool:
        """Formen, Schnittlinien und Zonen der Platzierung als Standard ihres Bibliothekseintrags speichern (S38).
        Ein vorhandener Standard wird nach Rückfrage ersetzt. Ein eigener Schritt im Verlauf des Einsatzes; der
        Einsatz selbst und andere Einsätze ändern sich nicht."""
        if platzierung_id is None:
            return False
        try:
            p = self.einsatz.platzierung(platzierung_id)
        except KeyError:
            return False
        e = self._eintraege().get(p.kennung)
        neu = em.standard_aus_platzierung(p)
        if e is None or neu is None:
            self._melden(tx("einsatz.als_standard_speichern.keine_formen_schnittlinien_zonen") if e is not None
                         else tx("einsatz.als_standard_speichern.werkzeug_gibt_bibliothek_nicht", kennung=p.kennung))
            return False
        if e.hat_standard and not self.rueckfrage(
                tx("einsatz.als_standard_speichern.standard_ersetzen"),
                                                  tx("einsatz.als_standard_speichern.schon_standard_durch_formen",
                                                     name=e.name)):
            return False
        return self._standard_setzen(p.kennung, e.name, neu)

    def _standard_setzen(self, kennung: str, name: str, neu: dict) -> bool:
        """Standard eines Eintrags setzen und speichern; ein Schritt im Verlauf (Rückgängig setzt den alten)."""
        alt = self._eintraege()[kennung].standard

        def setzen(wert: dict | None) -> None:
            if self.bib is None:
                raise BibliotheksFehler(tx("einsatz.bibliothek.nicht_geladen"))
            with self._eigene_aenderung():             # die anderen Ansichten bekommen das Signal (S76)
                eintrag = self.bib.eintrag(kennung)    # nach dem Neuladen ein anderes Objekt
                vorher = em.eintrag_schluessel(eintrag)
                eintrag.standard = wert
                self.bib.speichern(eintrag)
            # der Stand dieses Einsatzes zieht im selben Schritt nach (Block 109)
            em.stand_nachziehen(self.einsatz, kennung, vorher, eintrag, ("standard",))

        def schritt(wert: dict | None) -> Callable[[], None]:
            def laeuft() -> None:
                try:
                    setzen(wert)
                except (BibliotheksFehler, OSError, ValueError) as fehler:
                    self._schrittfehler = tx("einsatz.standard_setzen.ging_nicht", fehler=fehler)
                self._anzeigen()
            return laeuft
        try:
            setzen(neu)
        except (BibliotheksFehler, OSError, ValueError) as fehler:
            self._melden(tx("einsatz.standard_setzen.standard_liess_nicht_speichern", fehler=fehler))
            return False
        self.verlauf.merken(Schritt(tx("einsatz.standard_setzen.standard", name=name), schritt(alt), schritt(neu)))
        self.verlauf_geaendert.emit()
        self._anzeigen()
        f, l, z, b = (len(neu.get(k) or []) for k in ("formen", "schnittlinien", "zonen", "beschriftungen"))
        codes = sum(1 for d in neu.get("beschriftungen") or [] if d.get("art") == em.BESCHRIFTUNG_CODE)
        teile = [tx("einsatz.anzahl.formen", n=f), tx("einsatz.anzahl.schnittlinien", n=l), tx("einsatz.anzahl.zonen",
                                                                                               n=z)]
        if b - codes:
            teile.append(tx("einsatz.anzahl.texte", n=b - codes))
        if codes:
            teile.append(tx("einsatz.anzahl.codes", n=codes))
        self._melden(tx("einsatz.standard_setzen.gespeichert", name=name, inhalt=tx("befunde.trenner").join(teile)))
        return True

    def _wirksam(self, kennung: str):
        """Eintrag, mit dem dieser Einsatz für das Werkzeug rechnet (Block 109): der Stand einer vorhandenen
        Platzierung, sonst die Bibliothek."""
        p = next((p for p in self.einsatz.werkzeuge if p.kennung == kennung), None)
        return em.wirksamer_eintrag(p, self._eintraege()) if p is not None else self._eintraege().get(kennung)

    def hoehe_eintragen(self, kennung: str, hoehe_mm: float | None) -> bool:
        """Höhe eines Bibliothekseintrags setzen und speichern; ein eigener Schritt im Verlauf. Verglichen wird mit
        der Höhe, mit der der Einsatz rechnet (Block 109); der Stand des Einsatzes zieht nach."""
        e = self._eintraege().get(kennung)
        neu = None if hoehe_mm is None or hoehe_mm <= 0 else round(float(hoehe_mm), 2)
        wirksam = self._wirksam(kennung)
        if e is None or (e.hoehe_mm == neu and (wirksam is None or wirksam.hoehe_mm == neu)):
            return False
        alt = e.hoehe_mm

        def setzen(wert: float | None) -> None:
            if self.bib is None:
                raise BibliotheksFehler(tx("einsatz.bibliothek.nicht_geladen"))
            with self._eigene_aenderung():
                eintrag = self.bib.eintrag(kennung)    # nach dem Neuladen ein anderes Objekt
                vorher = em.eintrag_schluessel(eintrag)
                eintrag.hoehe_mm = wert
                self.bib.speichern(eintrag)
            em.stand_nachziehen(self.einsatz, kennung, vorher, eintrag, ("hoehe_mm",))   # Block 109

        def schritt(wert: float | None) -> Callable[[], None]:
            def laeuft() -> None:
                try:
                    setzen(wert)
                except (BibliotheksFehler, OSError, ValueError) as fehler:
                    self._schrittfehler = tx("einsatz.hoehe_eintragen.ging_nicht", fehler=fehler)
                self._vorrat_fuellen()
                self._anzeigen()
            return laeuft
        try:
            setzen(neu)
        except (BibliotheksFehler, OSError, ValueError) as fehler:
            self._melden(tx("einsatz.hoehe_eintragen.hoehe_liess_nicht_speichern", fehler=fehler))
            return False
        self.verlauf.merken(Schritt(tx("einsatz.hoehe_eintragen.hoehe", name=e.name), schritt(alt), schritt(neu)))
        self.verlauf_geaendert.emit()
        self._vorrat_fuellen()
        self._anzeigen()
        return True

    def _zapfen_traeger(self) -> dict[int, tuple]:
        """Je Zapfen sein Träger vor einer Änderung (S100: Zapfen wandern wie andere Elemente mit): die Form, in der
        er liegt (zuerst), sonst die Tasche mit Offset (`em._in_tasche`); freie bleiben, wo sie sind. Werte: (Art,
        Träger-id, Platzierungs-id oder None, Lage im Rahmen des Trägers). In jeder Stufe des farbigen Bodens."""
        punkte = np.asarray(self.einsatz.zapfen, dtype=float).reshape(-1, 2)
        taschen_ = {t.platzierung.id: t for t in self.taschen_liste}
        frei = np.ones(len(punkte), dtype=bool)
        traeger: dict[int, tuple] = {}
        for f in self.formen_liste:
            if f.wirkungslos or not frei.any():
                continue
            t = taschen_.get(f.platzierung_id) if f.platzierung_id is not None else None
            if f.platzierung_id is not None and t is None:
                continue
            drin = frei & (em._abstaende(punkte, f.umriss(), 0.0) > 0)
            for i in np.flatnonzero(drin):
                lokal = t.nach_werkzeug(punkte[i]) if t is not None else punkte[i]
                rel = _gedreht(np.asarray(lokal) - (f.form.x_mm, f.form.y_mm), -f.form.drehung_grad)
                traeger[int(i)] = ("form", f.id, f.platzierung_id, rel)
                frei[i] = False
        for pid, t in taschen_.items():
            if not frei.any():
                break
            drin = frei & em._in_tasche(punkte, t)
            for i in np.flatnonzero(drin):
                traeger[int(i)] = ("werkzeug", pid, pid, np.asarray(t.nach_werkzeug(punkte[i])))
                frei[i] = False
        return traeger

    def _zapfen_nachfuehren(self, e: Einsatz, traeger: dict[int, tuple]) -> None:
        """Nach der Änderung jeden Zapfen aus der Lage in seinem Träger zurückrechnen (Lage, Drehung, Spiegeln des
        Werkzeugs, Lage und Drehung der Form). Ist der Träger weg, bleibt der Zapfen stehen."""
        taschen_ = {t.platzierung.id: t for t in self.taschen_liste}    # Drehpunkt (`bezug`) bleibt je Werkzeug
        neu = list(e.zapfen)
        for i, (art, tid, pid, lokal) in traeger.items():
            p = next((p for p in e.werkzeuge if p.id == pid), None) if pid is not None else None
            if pid is not None and (p is None or pid not in taschen_):
                continue
            if art == "form":
                try:
                    f, _p = em.form_suchen(e, tid)
                except KeyError:
                    continue
                lokal = np.asarray((f.x_mm, f.y_mm)) + _gedreht(lokal, f.drehung_grad)
            punkt = replace(taschen_[pid], platzierung=p).nach_bin(lokal) if p is not None else lokal
            x, y = round(float(punkt[0]), 3), round(float(punkt[1]), 3)
            if abs(x - neu[i][0]) > 1e-3 or abs(y - neu[i][1]) > 1e-3:   # ohne Bewegung kein Rundungsrauschen
                neu[i] = (x, y)
        e.zapfen = neu

    def verschieben(self, ids: list[str], dx_mm: float, dy_mm: float, kennung: object = None) -> bool:
        ids = set(ids)

        def wirkung(e: Einsatz) -> None:
            for p in e.werkzeuge:
                if p.id in ids:
                    p.x_mm = round(p.x_mm + dx_mm, 3)
                    p.y_mm = round(p.y_mm + dy_mm, 3)
        if not self._aendern(tx("einsatz.schritt.verschieben"), wirkung, kennung, GROESSE_LAGE):
            self._anzeigen()                            # Item zurück an seinen Platz
            return False
        return True

    def _pfeil(self, dx_mm: float, dy_mm: float) -> None:
        """Pfeiltasten verschieben, was gewählt ist: Werkzeuge oder die Griffmulde (eine verankerte bleibt am
        Werkzeug und rückt auf ihm) oder den gewählten Zapfen; eine Mehrfachauswahl gemeinsam (Block 141)."""
        if self._mehrfach_aktiv():
            paare = self.auswahl_paare()
            self.auswahl_verschieben(dx_mm, dy_mm, paare, ("pfeil_auswahl", tuple(map(str, paare))))
            return
        i = self.zapfen_gewaehlt
        if i is not None and 0 <= i < len(self.einsatz.zapfen):
            x, y = self.einsatz.zapfen[i]
            self.zapfen_verschieben(i, (x + dx_mm, y + dy_mm), ("pfeil_zapfen", i))
            return
        m = next((m for m in self.mulden_liste if m.id == self.mulde_gewaehlt), None)
        if m is not None:
            self.mulde_achse(m.id, (m.a[0] + dx_mm, m.a[1] + dy_mm), (m.b[0] + dx_mm, m.b[1] + dy_mm),
                             tx("einsatz.schritt.griffmulde_verschieben"), ("pfeil_mulde", m.id))
            return
        f = next((f for f in self.formen_liste if f.id == self.form_gewaehlt), None)
        if f is not None:
            self._aendern(tx("einsatz.schritt.form_verschieben"), lambda e: em.form_lage_setzen(
                e, self._eintraege(), f.id, (f.mitte[0] + dx_mm, f.mitte[1] + dy_mm)), ("pfeil_form", f.id),
                GROESSE_LAGE)
            return
        x = next((x for x in self.texte_liste if x.id == self.text_gewaehlt), None)
        if x is not None:
            self._aendern(tx("einsatz.schritt.code_verschieben") if x.code else tx("einsatz.schritt.text_verschieben"),
                          lambda e: em.beschriftung_lage_setzen(
                e, self._eintraege(), x.id, (x.mitte[0] + dx_mm, x.mitte[1] + dy_mm)), ("pfeil_text", x.id),
                GROESSE_LAGE)
            return
        ids = self._ziel_ids()
        if ids:
            self.verschieben(ids, dx_mm, dy_mm, ("pfeil", tuple(sorted(ids))))

    def _lage(self, feld: str, wert: float) -> bool:
        if self._sperre or self.gewaehlt is None:
            return False
        id = self.gewaehlt
        name, groesse = (tx("einsatz.schritt.drehen"),
                         GROESSE_MITTIG) if feld == "drehung_grad" else (tx("einsatz.schritt.verschieben"), GROESSE_LAGE)
        return self._aendern(name, lambda e: setattr(e.platzierung(id), feld, float(wert)), ("lage", feld, id),
                             groesse)

    def drehen(self, grad: float, ids: list[str] | None = None) -> bool:
        """Um `grad` gegen den Uhrzeigersinn drehen (90°-Schritte über Taste und Knopf)."""
        ids = set(ids if ids is not None else self._ziel_ids())
        if not ids:
            return False

        def wirkung(e: Einsatz) -> None:
            for p in e.werkzeuge:
                if p.id in ids:
                    p.drehung_grad = round((p.drehung_grad + grad) % 360, 6)
        return self._aendern(tx("einsatz.schritt.drehen"), wirkung, groesse=GROESSE_MITTIG)

    def drehung_setzen(self, id: str, grad: float) -> bool:
        if all(p.id != id for p in self.einsatz.werkzeuge):
            return False
        return self._aendern(tx("einsatz.schritt.drehen"), lambda e: setattr(e.platzierung(id), "drehung_grad",
                                                                             float(grad) % 360),
                             groesse=GROESSE_MITTIG)

    def spiegeln(self, ids: list[str] | None = None) -> bool:
        ids = set(ids if ids is not None else self._ziel_ids())
        if not ids:
            return False

        def wirkung(e: Einsatz) -> None:
            for p in e.werkzeuge:
                if p.id in ids:
                    p.gespiegelt = not p.gespiegelt
        return self._aendern(tx("einsatz.schritt.spiegeln"), wirkung, groesse=GROESSE_MITTIG)

    def duplizieren(self, ids: list[str] | None = None) -> list[str]:
        """Kopien mit neuer id (Griffmulden mit), etwas versetzt; die Kopie wird gewählt."""
        ids = list(ids if ids is not None else self._ziel_ids())
        if not ids:
            return []
        kopien = [self.einsatz.platzierung(i).kopie(x_mm=self.einsatz.platzierung(i).x_mm + VERSATZ_DUPLIKAT_MM,
                                                    y_mm=self.einsatz.platzierung(i).y_mm - VERSATZ_DUPLIKAT_MM)
                  for i in ids]
        self._aendern(tx("einsatz.schritt.duplizieren"), lambda e: e.werkzeuge.extend(replace(k) for k in kopien),
                      groesse=GROESSE_MITTIG)
        self.waehlen(kopien[-1].id)
        return [k.id for k in kopien]

    def entfernen(self, ids: list[str] | None = None) -> bool:
        ids = set(ids if ids is not None else self._ziel_ids())
        if not ids:
            return False

        weg = {i for i, (_art, _tid, pid, _l) in self._zapfen_traeger().items() if pid in ids}
        if weg:
            self.zapfen_gewaehlt = None

        def wirkung(e: Einsatz) -> None:
            e.werkzeuge = [p for p in e.werkzeuge if p.id not in ids]
            if weg:                                 # Zapfen in der Tasche gehen mit (im selben Schritt)
                e.zapfen = [z for i, z in enumerate(e.zapfen) if i not in weg]
        if self._aendern(tx("einsatz.schritt.entfernen"), wirkung, groesse=GROESSE_MITTIG):
            self._melden(tx("einsatz.entfernen.entfernt_rueckgaengig_strg_z"))
            return True
        return False

    def tiefe_setzen(self, id: str | None, tiefe_mm: float | None) -> bool:
        """Eigene Taschentiefe; None heißt Standard (S22)."""
        if self._sperre or id is None:
            return False
        return self._aendern(tx("einsatz.schritt.tiefe"), lambda e: setattr(e.platzierung(id), "tiefe_mm", tiefe_mm),
                             ("tiefe", id))

    def offset_setzen(self, id: str | None, offset_mm: float | None) -> bool:
        """Eigener Offset 0 bis 5 mm; None heißt Standard (S23)."""
        if self._sperre or id is None:
            return False
        if offset_mm is not None:
            offset_mm = min(max(float(offset_mm), 0.0), em.OFFSET_MAX_MM)
        return self._aendern(tx("einsatz.schritt.offset"), lambda e: setattr(e.platzierung(id), "offset_mm", offset_mm),
                             ("offset", id),
                             GROESSE_MITTIG)

    def auf_standard(self, id: str | None) -> bool:
        if id is None:
            return False

        def wirkung(e: Einsatz) -> None:
            p = e.platzierung(id)
            p.tiefe_mm = None
            p.offset_mm = None
            p.linie = p.linie_breite_mm = p.linie_abstand_mm = None     # Block 144
        return self._aendern(tx("einsatz.schritt.standard"), wirkung, groesse=GROESSE_MITTIG)

    def werkzeug_linie_setzen(self, id: str | None, feld: str, wert) -> bool:
        """Eigene Werkzeuglinie eines Werkzeugs (Block 144): `feld` ist „linie“ (an/aus), „linie_breite_mm“ oder
        „linie_abstand_mm“; None heißt Standard des Einsatzes. Breite und Abstand begrenzt (Abstand ≥ 0,1 mm)."""
        if self._sperre or id is None or feld not in ("linie", "linie_breite_mm", "linie_abstand_mm"):
            return False
        if wert is not None:
            wert = {"linie": bool, "linie_breite_mm": em.linie_breite_begrenzt,
                    "linie_abstand_mm": em.linie_abstand_begrenzt}[feld](wert)
        return self._aendern(tx("einsatz.schritt.werkzeuglinie"),
                             lambda e: setattr(e.platzierung(id), feld, wert), (feld, id))

    # Griffmulden (S25)

    def mulde_anlegen(self, a: tuple[float, float], b: tuple[float, float]) -> str | None:
        """Griffmulde mit der Achse a–b (mm, Bin) anlegen; über einem Werkzeug hängt sie an ihm. Wird gewählt."""
        neu: list[tuple] = []

        def wirkung(e: Einsatz) -> None:
            neu.append(em.mulde_anlegen(e, self._eintraege(), a, b))
        if not self._aendern(tx("einsatz.schritt.griffmulde"), wirkung, groesse=GROESSE_LAGE):
            return None
        g, p = neu[0]
        self.mulde_waehlen(g.id)
        t = next((t for t in self.taschen_liste if p is not None and t.platzierung.id == p.id), None)
        self._melden(tx("einsatz.mulde_anlegen.griffmulde_gesetzt",
                        name=t.eintrag.name) if t is not None else tx("einsatz.mulde_anlegen.freie_griffmulde_gesetzt"))
        return g.id

    def mulde_achse(self, id: str, a: tuple[float, float], b: tuple[float, float], name: str | None = None,
                    kennung: object = None) -> bool:
        """Achse einer Griffmulde in Koordinaten des Bins setzen (Griffe, Pfeiltasten); sie bleibt, wo sie hängt."""
        if all(m.id != id for m in self.mulden_liste):
            self._anzeigen()
            return False

        def wirkung(e: Einsatz) -> None:
            em.mulde_achse_setzen(e, self._eintraege(), id, a, b)
        if not self._aendern(name or tx("einsatz.schritt.griffmulde_aendern"), wirkung, kennung, GROESSE_LAGE):
            self._anzeigen()                        # Vorschau zurück an ihren Platz
            return False
        return True

    def _mulde_feld(self, feld: str, wert) -> bool:
        if self._sperre:
            return False
        return self.mulde_setzen(self.mulde_gewaehlt, feld, wert)

    def _mulde_achsfeld(self, winkel: float | None = None, laenge: float | None = None) -> bool:
        if self._sperre:
            return False
        return self.mulde_ausrichten(self.mulde_gewaehlt, winkel, laenge)

    def mulde_ausrichten(self, id: str | None, winkel: float | None = None, laenge: float | None = None) -> bool:
        """Achse einer Griffmulde um ihre Mitte drehen (`winkel` in Grad, Bin, 0° waagerecht) oder strecken
        (`laenge`, 0: rund). Eine runde Mulde hat keinen Winkel; länger gemacht liegt sie waagerecht."""
        m = next((m for m in self.mulden_liste if m.id == id), None)
        if m is None:
            return False
        (ax, ay), (bx, by) = m.a, m.b
        mx, my = (ax + bx) / 2, (ay + by) / 2
        alt = m.achslaenge_mm
        richtung = math.atan2(by - ay, bx - ax) if alt >= 1e-6 else 0.0
        if winkel is not None and alt >= 1e-6:
            neu = math.radians(float(winkel) % 180)
            if math.cos(neu - richtung) < 0:           # Richtung a→b möglichst behalten
                neu += math.pi
            richtung = neu
        if laenge is not None:
            alt = min(max(float(laenge), 0.0), MULDE_LAENGE_MAX_MM)
        h = alt / 2
        a = (mx - h * math.cos(richtung), my - h * math.sin(richtung))
        b = (mx + h * math.cos(richtung), my + h * math.sin(richtung))
        feld = "winkel" if laenge is None else "laenge"
        name = tx("einsatz.mulde_ausrichten.winkel_griffmulde") if laenge is None else tx("einsatz.mulde_ausrichten.laenge_griffmulde")
        return self._aendern(name, lambda e: em.mulde_achse_setzen(e, self._eintraege(), id, a, b),
                             ("mulde", feld, id), GROESSE_LAGE)

    def mulde_setzen(self, id: str | None, feld: str, wert, verschmelzen: bool = True) -> bool:
        """Breite (5 bis 60 mm), Tiefe (None: wie die Tasche) oder Rundung (0 bis 10 mm) einer Griffmulde.
        `verschmelzen`: schnelle Änderungen desselben Felds sind ein Schritt (Zahlfeld ziehen)."""
        if id is None or all(m.id != id for m in self.mulden_liste):
            return False
        if feld == "breite_mm":
            wert = min(max(float(wert), MULDE_BREITE_MIN_MM), MULDE_BREITE_MAX_MM)
        elif feld == "rundung_mm":
            wert = min(max(float(wert), 0.0), em.MULDE_RUNDUNG_MAX_MM)
        elif wert is not None:
            wert = max(float(wert), 0.1)
        namen = {"breite_mm": tx("einsatz.mulde_setzen.breite_griffmulde"),
                 "tiefe_mm": tx("einsatz.mulde_setzen.tiefe_griffmulde"),
                 "rundung_mm": tx("einsatz.mulde_setzen.rundung_griffmulde")}
        return self._aendern(namen[feld], lambda e: setattr(em.mulde_suchen(e, id)[0], feld, wert),
                             ("mulde", feld, id) if verschmelzen else None, GROESSE_LAGE)

    def mulde_entfernen(self, id: str | None = None) -> bool:
        id = id if id is not None else self.mulde_gewaehlt
        if id is None:
            return False
        if self._aendern(tx("einsatz.schritt.griffmulde_entfernen"), lambda e: em.mulde_entfernen(e, id),
                         groesse=GROESSE_LAGE):
            self._melden(tx("einsatz.mulde_entfernen.griffmulde_entfernt_rueckgaengig_strg"))
            return True
        return False

    # Formen (S37)

    def form_anlegen(self, art: str, mitte: tuple[float, float], breite_mm: float,
                     laenge_mm: float | None = None) -> str | None:
        """Kreis oder Rechteck mit Mitte (mm, Bin) anlegen; über einem Werkzeug hängt die Form an ihm. Wird gewählt."""
        neu: list[tuple] = []

        def wirkung(e: Einsatz) -> None:
            neu.append(em.form_anlegen(e, self._eintraege(), art, mitte, breite_mm, laenge_mm))
        if not self._aendern(em.form_namen().get(art, tx("einsatz.form_anlegen.form")), wirkung, groesse=GROESSE_LAGE):
            return None
        f, _p = neu[0]
        self.form_waehlen(f.id)
        aufgeloest = next((x for x in self.formen_liste if x.id == f.id), None)
        self._melden(tx("einsatz.form_anlegen.gesetzt",
                        form_name=em.form_name(aufgeloest)) if aufgeloest is not None else tx("einsatz.form_anlegen.form_gesetzt"))
        return f.id

    def form_griff(self, id: str, griff: str, mitte: tuple[float, float], drehung_grad: float, breite_mm: float,
                   laenge_mm: float) -> bool:
        """Ergebnis eines Griffs übernehmen: Mitte und Drehung im Bin, Breite und Länge. Ein Schritt je Ziehen."""
        if all(f.id != id for f in self.formen_liste):
            self._anzeigen()
            return False
        name = {"mitte": tx("einsatz.form_griff.form_verschieben"), "groesse": tx("einsatz.form_griff.groesse_form"),
                "drehen": tx("einsatz.form_griff.form_drehen")}.get(griff, tx("einsatz.form_griff.form"))

        def wirkung(e: Einsatz) -> None:
            em.form_lage_setzen(e, self._eintraege(), id, mitte, drehung_grad)
            f = em.form_suchen(e, id)[0]
            f.breite_mm = round(float(breite_mm), 4)
            f.laenge_mm = f.breite_mm if em.form_einmassig(f.art) else round(float(laenge_mm), 4)
        if not self._aendern(name, wirkung, None, GROESSE_LAGE):
            self._anzeigen()                        # Vorschau zurück
            return False
        return True

    def _form_feld(self, feld: str, wert) -> bool:
        if self._sperre:
            return False
        return self.form_setzen(self.form_gewaehlt, feld, wert)

    def form_setzen(self, id: str | None, feld: str, wert, verschmelzen: bool = True) -> bool:
        """Ein Maß oder die Wirkung einer Form setzen: breite_mm, laenge_mm, eckenradius_mm, seiten_gleich,
        drehung_grad (im Bin), erhoehend, tiefe_mm (Betrag; an einem Werkzeug die Stufe, frei ab Oberkante).
        Freie Formen wirken nur abziehend. `verschmelzen`: schnelle Änderungen desselben Felds sind ein Schritt."""
        f = next((f for f in self.formen_liste if f.id == id), None)
        if f is None:
            return False
        if feld in ("breite_mm", "laenge_mm"):
            wert = round(min(max(float(wert), em.FORM_MIN_MM), FORM_MAX_MM), 4)
        elif feld == "eckenradius_mm":
            wert = round(max(float(wert), 0.0), 4)
        elif feld == "tiefe_mm":
            wert = round(max(float(wert), 0.1 if f.frei else 0.0), 4)
        elif feld in ("erhoehend", "seiten_gleich"):
            wert = bool(wert)
            if feld == "erhoehend" and f.frei and wert and not f.im_fach:     # im Fach erlaubt (Block 136)
                self._melden(tx("einsatz.form_setzen.frei_liegende_formen_wirken"))
                self._anzeigen()
                return False
        namen = {"breite_mm": tx("einsatz.form_setzen.breite_form"), "laenge_mm": tx("einsatz.form_setzen.laenge_form"),
                 "eckenradius_mm": tx("einsatz.form_setzen.eckenradius"),
                 "seiten_gleich": tx("einsatz.form_setzen.seiten_gleich"),
                 "drehung_grad": tx("einsatz.form_setzen.drehung_form"),
                 "erhoehend": tx("einsatz.form_setzen.wirkung_form"),
                 "tiefe_mm": tx("einsatz.form_setzen.tiefe_form")}

        def wirkung(e: Einsatz) -> None:
            form = em.form_suchen(e, id)[0]
            if feld == "drehung_grad":
                em.form_lage_setzen(e, self._eintraege(), id, f.mitte, float(wert))
                return
            setattr(form, feld, wert)
            if em.form_einmassig(form.art) or form.seiten_gleich:
                form.laenge_mm = form.breite_mm
            if feld == "laenge_mm" and form.seiten_gleich:
                form.breite_mm = form.laenge_mm = wert
        return self._aendern(namen.get(feld, feld), wirkung, ("form", feld, id) if verschmelzen else None,
                             GROESSE_LAGE)

    def form_hoehe_setzen(self, id: str | None, wert: float, verschmelzen: bool = True) -> bool:
        """Höhe relativ einer Form mit Vorzeichen (negativ tiefer/abziehend, positiv höher/erhöhend) als ein Schritt.
        Freie Formen wirken nur abziehend: positive Werte sind gesperrt."""
        f = next((f for f in self.formen_liste if f.id == id), None)
        if f is None:
            return False
        wert = float(wert)
        if f.frei and wert > 0 and not f.im_fach:   # im Bin mit Fächern erhöhend erlaubt (Block 136)
            self._melden(tx("einsatz.form_hoehe_setzen.frei_liegende_formen_wirken"))
            self._anzeigen()
            return False
        erhoehend, tiefe = wirkung_aus_hoehe(wert, 0.1 if f.frei else 0.0)

        def wirkung(e: Einsatz) -> None:
            form = em.form_suchen(e, id)[0]
            form.erhoehend, form.tiefe_mm = erhoehend, tiefe
        return self._aendern(tx("einsatz.schritt.hoehe_form"), wirkung, ("form", "hoehe", id) if verschmelzen else None,
                             GROESSE_LAGE)

    def _formen_gewaehlt_ids(self) -> list[str]:
        """Ids der gewählten Formen: alle markierten in der Draufsicht (Mehrfachauswahl), sonst die eine gewählte."""
        if self.form_gewaehlt is None:
            return []
        bekannt = {f.id for f in self.formen_liste}
        ids = [i.id for i in self.draufsicht.szene.selectedItems()
               if isinstance(i, FormItem) and not i.vorschau and i.id in bekannt]
        ids = list(dict.fromkeys(ids))
        if self.form_gewaehlt not in ids and self.form_gewaehlt in bekannt:
            ids.insert(0, self.form_gewaehlt)
        return ids

    def _form_farbig_sperrgrund(self) -> str | None:
        """Grund, aus dem „Farbiger Boden“ nicht wirkt (einfarbiger Drucker, Taschenboden global aus), sonst None.
        Gilt für das Kästchen der Form und das im Raster-Dialog. Die Einlage (Block 131) wirkt auf jedem Drucker."""
        if self.einsatz.boden_einlage:
            return None
        if not self.drucker.zweifarbig:
            return tx("einsatz.farbboden_sperren.druckt_einfarbig_kurz", name=self.drucker.anzeige)
        if not self.einsatz.boden_farbig:
            return tx("einsatz.formbereich.farbiger_boden_global_aus_tipp")
        return None

    def _formen_vertiefend(self, ids) -> list[em.Form]:
        """Gewählte Formen, die eine Vertiefung bilden; Sockel bekommen keine Farbschicht und zählen nicht mit."""
        ids = set(ids)
        return [f.form for f in self.formen_liste if f.id in ids and not f.form.erhoehend]

    def _form_farbig_fuellen(self) -> None:
        """Kästchen „Farbiger Boden“ nach den gewählten vertiefenden Formen: an, aus oder gemischt (Zwischenzustand).
        Gesperrt mit Grund im Tooltip, wenn der Drucker einfarbig druckt, der Taschenboden global aus ist oder nur
        Sockel gewählt sind (S27b, Block 129)."""
        k = self.schalter_form_farbig
        ids = self._formen_gewaehlt_ids()
        formen = self._formen_vertiefend(ids)
        an = [f.farbiger_boden for f in formen]
        gemischt = any(an) and not all(an)
        k.blockSignals(True)
        try:
            k.setTristate(gemischt)
            k.setCheckState(Qt.PartiallyChecked if gemischt else Qt.Checked if an and all(an) else Qt.Unchecked)
        finally:
            k.blockSignals(False)
        grund = self._form_farbig_sperrgrund() if ids else None
        if not ids:
            text = tx("einsatz.formbereich.farbiger_boden_tipp")
        elif grund is not None:
            text = grund
        elif not formen:
            text = tx("einsatz.formbereich.farbiger_boden_sockel_tipp")
        else:
            text = tx("einsatz.formbereich.farbiger_boden_tipp")
        k.setEnabled(bool(ids) and grund is None and bool(formen))
        k.setToolTip(text)

    def _form_farbig_geklickt(self) -> None:
        """Klick auf „Farbiger Boden“: gemischt oder aus schaltet alle gewählten vertiefenden Formen an, sonst aus."""
        if self._sperre:
            return
        formen = self._formen_vertiefend(self._formen_gewaehlt_ids())
        if not formen or not self.formen_farbig_setzen([f.id for f in formen],
                                                       not all(f.farbiger_boden for f in formen)):
            self._form_farbig_fuellen()

    def formen_farbig_setzen(self, ids: list[str] | None, an: bool, name: str | None = None) -> bool:
        """Kästchen „Farbiger Boden“ (S27b, Block 129) für alle vertiefenden Formen in `ids` setzen, ein Schritt im
        Verlauf; Sockel werden übersprungen. Eine Mehrfachauswahl bleibt nach dem Neuaufbau der Szene stehen.
        `ids` None: alle Formen des Einsatzes, auch im Fach und an fehlenden Werkzeugen („alle an/aus“ der Gruppe
        „Farben“, Block 140); `name`: Name des Schritts, sonst „Farbiger Boden der Form“."""
        if ids is None:
            ids = [f.id for f in [*self.einsatz.formen, *(f for p in self.einsatz.werkzeuge for f in p.formen)]
                   if not f.erhoehend]
        else:
            ids = [f.id for f in self._formen_vertiefend(ids)]
        markiert = {i.id for i in self.draufsicht.szene.selectedItems() if isinstance(i, FormItem) and not i.vorschau}

        def wirkung(e: Einsatz) -> None:
            for id in ids:
                try:
                    form = em.form_suchen(e, id)[0]
                except KeyError:
                    continue
                if not form.erhoehend:
                    form.farbiger_boden = bool(an)
        if not self._aendern(name or tx("einsatz.schritt.farbiger_boden_form"), wirkung):
            return False
        if len(markiert) > 1:
            self._sperre = True
            try:
                for i in markiert:
                    if i in self.form_items:
                        self.form_items[i].setSelected(True)
            finally:
                self._sperre = False
            self._form_farbig_fuellen()
        return True

    def _form_hoehe_feld(self, wert: float) -> None:
        if not self._sperre and self.form_gewaehlt is not None:
            self.form_hoehe_setzen(self.form_gewaehlt, wert)

    def form_entfernen(self, id: str | None = None) -> bool:
        id = id if id is not None else self.form_gewaehlt
        if id is None:
            return False
        if self._aendern(tx("einsatz.schritt.form_entfernen"), lambda e: em.form_entfernen(e, id),
                         groesse=GROESSE_LAGE):
            self._melden(tx("einsatz.form_entfernen.form_entfernt_rueckgaengig_strg"))
            return True
        return False

    def raster_dialog(self) -> list[str]:
        """Dialog „Raster aus gleichen Formen“ (S26), dann `raster_anlegen`. Der Dialog merkt sich die letzten Werte
        bis zum Neustart; der Steg ist der des Einsatzes."""
        werte = self.raster_abfrage(dict(self._raster_vorgabe, steg_mm=self.einsatz.steg_mm,
                                         farbig_sperre=self._form_farbig_sperrgrund()))
        if not werte:
            return []
        self._raster_vorgabe = {k: v for k, v in werte.items() if k not in ("steg_mm", "farbig_sperre")}
        return self.raster_anlegen(werte["art"], werte["breite_mm"], werte.get("laenge_mm"), werte["spalten"],
                                   werte["reihen"], werte["steg_mm"], werte["spiel_mm"], mitte=self._fach_mitte(),
                                   farbiger_boden=bool(werte.get("farbiger_boden")))

    def _fach_mitte(self) -> tuple[float, float] | None:
        """Mitte der lichten Fläche des gewählten Fachs im Bin (Block 136: dort entsteht ein Raster); sonst None."""
        fach = self._ziel_fach()
        if fach is None:
            return None
        f = next((f for f in fe.flaechen(self.einsatz) if f.id == fach), None)
        if f is None:
            return None
        return round((f.lichte.x0 + f.lichte.x1) / 2, 4), round((f.lichte.y0 + f.lichte.y1) / 2, 4)

    def raster_anlegen(self, art: str, breite_mm: float, laenge_mm: float | None = None, spalten: int = 1,
                       reihen: int = 1, steg_mm: float | None = None, spiel_mm: float = em.RASTER_SPIEL_MM,
                       mitte: tuple[float, float] | None = None, farbiger_boden: bool = False) -> list[str]:
        """Raster aus `spalten` × `reihen` gleichen Formen anlegen, ein Schritt. Jedes Maß bekommt das Spiel dazu,
        der Mittenabstand ist die Ausdehnung plus `steg_mm` (Standard: Steg des Einsatzes). Ohne `mitte` liegt das
        Raster in einem leeren Einsatz mittig, sonst rechts neben dem Inhalt. `farbiger_boden`: Kästchen jeder Form
        (Block 129). Danach sind alle Formen des Rasters gewählt; es bleiben eigene Formen, ab zwei freien bilden sie eine
        Gruppe (Block 141 Spur B), die sich auflösen lässt."""
        if self.bib is None:
            self._melden(tx("einsatz.raster_anlegen.bibliothek_nicht_geladen"))
            return []
        steg = self.einsatz.steg_mm if steg_mm is None else float(steg_mm)
        werte = {"art": art, "breite_mm": float(breite_mm), "laenge_mm": laenge_mm, "spiel_mm": float(spiel_mm),
                 "spalten": int(spalten), "reihen": int(reihen), "steg_mm": steg}
        try:
            _b, _l, ax, ay, gesamt_x, gesamt_y = raster_masse(werte)
        except (KeyError, TypeError) as fehler:
            self._melden(tx("einsatz.raster_anlegen.raster_nicht_angelegt", fehler=fehler))
            return []
        neu: list = []

        def wirkung(e: Einsatz) -> None:
            m = mitte if mitte is not None else em.raster_mitte_vorschlagen(e, self._eintraege(), gesamt_x, gesamt_y)
            neu.extend(em.raster_anlegen(e, self._eintraege(), art, breite_mm, laenge_mm, spalten, reihen, ax, ay,
                                         spiel_mm, m, farbiger_boden=bool(farbiger_boden)))
            frei = [("form", f.id) for f, p in neu if p is None]
            if len(frei) >= 2:                      # ein neues Raster ist eine Gruppe (Block 141 Spur B)
                em.gruppe_anlegen(e, frei)
        try:
            geaendert = self._aendern(tx("einsatz.schritt.raster", spalten=spalten, reihen=reihen,
                                         form=em.form_namen().get(art, tx("einsatz.form_anlegen.form"))), wirkung,
                                      groesse=GROESSE_MITTIG)
        except ValueError as fehler:
            self._melden(tx("einsatz.raster_anlegen.raster_nicht_angelegt", fehler=fehler))
            return []
        if not geaendert:
            return []
        ids = [f.id for f, _p in neu]
        self.form_waehlen(ids[0])
        self._sperre = True                         # alle Formen des Rasters gewählt (Block 129), die erste vorn
        try:
            for i in ids[1:]:
                if i in self.form_items:
                    self.form_items[i].setSelected(True)
        finally:
            self._sperre = False
        self._form_farbig_fuellen()
        self._melden(tx("einsatz.raster_anlegen.raster_angelegt_schritt_strg", raster_text=raster_text(werte)))
        return ids

    def _raster_dialog(self, werte: dict) -> dict | None:
        dialog = RasterDialog(self, werte)
        return dialog.werte() if dialog.exec() == QDialog.Accepted else None

    # Schnittlinien und Zonen (S36)

    def linie_anlegen(self, punkte: list[tuple[float, float]]) -> str | None:
        """Schnittlinie mit Punkten (mm, Bin) anlegen; sie hängt am Werkzeug, dessen Tasche sie durchquert. Wird
        gewählt."""
        neu: list = []

        def wirkung(e: Einsatz) -> None:
            neu.append(em.linie_anlegen(e, self._eintraege(), punkte))
        if not self._aendern(tx("einsatz.schritt.schnittlinie"), wirkung) or neu[0] is None:
            self._melden(tx("einsatz.linie_anlegen.schnittlinie_liegt_keinem_werkzeug"))
            return None
        l, p = neu[0]
        self.linie_waehlen(l.id)
        name = next((t.eintrag.name for t in self.taschen_liste if t.platzierung.id == p.id), p.kennung)
        if self.linien_gueltig.get(l.id):
            self._melden(tx("einsatz.linie_anlegen.schnittlinie_gesetzt_klick_teil", name=name))
        else:
            self._melden(tx("einsatz.linie_anlegen.schnittlinie_durchquert_tasche_nicht", name=name))
        return l.id

    def linie_setzen(self, id: str, punkte: list[tuple[float, float]]) -> bool:
        """Punkte einer Schnittlinie aus Koordinaten des Bins setzen (Griffe, ganze Linie ziehen). Ein Schritt je
        Ziehen. Quert sie danach nur noch die Tasche eines anderen Werkzeugs, wandert sie dorthin (Block 96)."""
        if id not in self.linien_gueltig:
            self._anzeigen()
            return False
        vorher = next((p.id for p in self.einsatz.werkzeuge if any(l.id == id for l in p.linien)), None)
        nachher: list = []
        if not self._aendern(tx("einsatz.schritt.schnittlinie_aendern"),
                             lambda e: nachher.append(em.linie_punkte_setzen(e, self._eintraege(), id, punkte))):
            self._anzeigen()
            return False
        if nachher and nachher[0].id != vorher:
            name = next((t.eintrag.name for t in self.taschen_liste if t.platzierung.id == nachher[0].id),
                        nachher[0].kennung)
            self._melden(tx("einsatz.linie_setzen.schnittlinie_haengt_jetzt", name=name))
        return True

    def _linie_im_bin(self, id: str) -> list[tuple[float, float]]:
        """Punkte einer Schnittlinie in Koordinaten des Bins (leer, wenn es sie nicht gibt)."""
        for t in self.taschen_liste:
            for l in t.platzierung.linien:
                if l.id == id:
                    return [(float(x), float(y)) for x, y in t.nach_bin(np.array(l.punkte))]
        return []

    def linie_entfernen(self, id: str | None = None) -> bool:
        id = id if id is not None else self.linie_gewaehlt
        if id is None:
            return False
        if self._aendern(tx("einsatz.schritt.schnittlinie_entfernen"), lambda e: em.linie_entfernen(e, id)):
            self._melden(tx("einsatz.linie_entfernen.schnittlinie_entfernt_rueckgaengig_strg"))
            return True
        return False

    def teil_waehlen(self, platzierung_id: str, punkt: tuple[float, float]) -> str | None:
        """Teil der Tasche unter `punkt` als Zone wählen; gibt es dort noch keine, entsteht eine mit Stufe 0 (ein
        Schritt). Ohne gültige Schnittlinie bleibt das Werkzeug gewählt."""
        t = next((t for t in self.taschen_liste if t.platzierung.id == platzierung_id), None)
        if t is None or not em.zerlegung(t).geteilt:
            return None
        ergebnis: list = []

        def wirkung(e: Einsatz) -> None:
            ergebnis.append(em.zone_anlegen(e, self._eintraege(), platzierung_id, punkt))
        self._aendern(tx("einsatz.schritt.zone"), wirkung)
        if not ergebnis or ergebnis[0] is None:
            return None
        zone, neu = ergebnis[0]
        self.zone_waehlen(zone.id)
        if neu:
            self._melden(tx("einsatz.teil_waehlen.zone_gewaehlt_stufe_0", name=t.eintrag.name))
        return zone.id

    def _zone_feld(self, feld: str, wert) -> bool:
        if self._sperre:
            return False
        return self.zone_setzen(self.zone_gewaehlt, feld, wert)

    def zone_setzen(self, id: str | None, feld: str, wert, verschmelzen: bool = True) -> bool:
        """Wirkung (`erhoehend`) oder Stufe (`tiefe_mm`, Betrag) einer Zone. `verschmelzen`: schnelle Änderungen
        desselben Felds sind ein Schritt."""
        if id is None or all(z.id != id for z in self.zonen_liste):
            return False
        wert = bool(wert) if feld == "erhoehend" else round(max(float(wert), 0.0), 4)
        namen = {"erhoehend": tx("einsatz.zone_setzen.wirkung_zone"), "tiefe_mm": tx("einsatz.zone_setzen.stufe_zone")}
        return self._aendern(namen.get(feld, feld), lambda e: em.zone_setzen(e, id, feld, wert),
                             ("zone", feld, id) if verschmelzen else None)

    def zone_hoehe_setzen(self, id: str | None, wert: float, verschmelzen: bool = True) -> bool:
        """Höhe relativ einer Zone mit Vorzeichen (negativ tiefer/abziehend, positiv höher/erhöhend), ein Schritt."""
        if id is None or all(z.id != id for z in self.zonen_liste):
            return False
        erhoehend, tiefe = wirkung_aus_hoehe(float(wert))

        def wirkung(e: Einsatz) -> None:
            em.zone_setzen(e, id, "erhoehend", erhoehend)
            em.zone_setzen(e, id, "tiefe_mm", tiefe)
        return self._aendern(tx("einsatz.schritt.hoehe_zone"), wirkung, ("zone", "hoehe", id) if verschmelzen else None)

    def _zone_hoehe_feld(self, wert: float) -> None:
        if not self._sperre and self.zone_gewaehlt is not None:
            self.zone_hoehe_setzen(self.zone_gewaehlt, wert)

    # Beschriftung (S27)

    def text_anlegen(self, mitte: tuple[float, float], text: str | None = None) -> str | None:
        """Text mit Mitte (mm, Bin) setzen: in oder neben einer Tasche an dem Werkzeug; sonst frei, mit dem Namen des nächsten Werkzeugs („Text“ ohne Werkzeuge). Wird gewählt und zum
        Tippen fokussiert."""
        neu: list[tuple] = []

        def wirkung(e: Einsatz) -> None:
            neu.append(em.text_anlegen(e, self._eintraege(), mitte, text))
        if not self._aendern(tx("einsatz.schritt.text"), wirkung, groesse=GROESSE_LAGE):
            return None
        t, _p = neu[0]
        self.text_waehlen(t.id)
        self.feld_text.setFocus()                   # sofort tippen können, Vorgabe überschreiben (Block 91)
        self.feld_text.selectAll()
        x = next((x for x in self.texte_liste if x.id == t.id), None)
        self._melden(tx("einsatz.text_anlegen.gesetzt_ebene", beschriftung_name=em.beschriftung_name(x),
                        ebene_text=em.ebene_text(x)) if x is not None
                     else tx("einsatz.text_anlegen.text_gesetzt"))
        return t.id

    def code_anlegen(self, mitte: tuple[float, float]) -> str | None:
        """Data-Matrix-Code mit Mitte (mm, Bin) setzen, verankert am Werkzeug in oder neben dessen Tasche; ohne Werkzeug
        dort nur eine Meldung. Wird gewählt."""
        neu: list[tuple] = []
        fehler: list[str] = []

        def wirkung(e: Einsatz) -> None:
            try:
                neu.append(em.code_anlegen(e, self._eintraege(), mitte))
            except ValueError as f:                  # kein Werkzeug dort: nichts geändert, kein Schritt
                fehler.append(str(f))
        if not self._aendern(tx("einsatz.schritt.code"), wirkung, groesse=GROESSE_LAGE) or not neu:
            self._melden((fehler[0] + ".") if fehler else tx("einsatz.code_anlegen.code_nicht_gesetzt"))
            return None
        c, _p = neu[0]
        self.text_waehlen(c.id)
        x = next((x for x in self.texte_liste if x.id == c.id), None)
        if x is None:
            return c.id
        stand = em.code_stand(x.objekt, x.eintrag, self.mindestmodul_mm)
        zusatz = [t for t in (stand.zu_klein and stand.befund_text(tx("befunde.namen.code")),
                              stand.fehlt_text) if t]
        self._melden(tx("einsatz.code_anlegen.gesetzt", beschriftung_name=em.beschriftung_name(x),
                        status=stand.status) + "".join(f" {t}." for t in zusatz))
        return c.id

    def text_griff(self, id: str, griff: str, mitte: tuple[float, float], drehung_grad: float,
                   hoehe_mm: float) -> bool:
        """Ergebnis eines Griffs übernehmen: Mitte und Drehung im Bin, Großbuchstabenhöhe (beim Code die
        Kantenlänge). Ein Schritt je Ziehen."""
        x = next((x for x in self.texte_liste if x.id == id), None)
        if x is None:
            self._anzeigen()
            return False
        wer = tx("einsatz.text_griff.code") if x.code else tx("einsatz.text_griff.text")
        name = {"mitte": tx("einsatz.text_griff.verschieben", wer=wer),
                "groesse": tx("einsatz.text_griff.groesse_codes") if x.code else tx("einsatz.text_griff.groesse_texts"),
                "drehen": tx("einsatz.text_griff.drehen", wer=wer)}.get(griff, wer)

        def wirkung(e: Einsatz) -> None:
            em.beschriftung_lage_setzen(e, self._eintraege(), id, mitte, drehung_grad)
            b = em.beschriftung_suchen(e, id)[0]
            if b.art == em.BESCHRIFTUNG_CODE:
                kante = round(min(max(float(hoehe_mm), em.CODE_KANTE_MIN_MM), em.CODE_KANTE_MAX_MM), 4)
                if abs(kante - b.kante_mm) > 1e-6:          # von Hand geändert: Automatik aus (Block 94)
                    b.kante_mm, b.kante_auto = kante, False
            else:
                b.hoehe_mm = round(min(max(float(hoehe_mm), em.TEXT_HOEHE_MIN_MM), em.TEXT_HOEHE_MAX_MM), 4)
        if not self._aendern(name, wirkung, None, GROESSE_LAGE):
            self._anzeigen()                        # Vorschau zurück
            return False
        return True

    def _text_feld(self, feld: str, wert) -> bool:
        if self._sperre:
            return False
        return self.text_setzen(self.text_gewaehlt, feld, wert)

    def _code_feld(self, feld: str, an: bool) -> bool:
        """Kästchen eines Felds im Code umgeschaltet."""
        if self._sperre:
            return False
        x = next((x for x in self.texte_liste if x.id == self.text_gewaehlt), None)
        if x is None or not x.code:
            return False
        felder = set(x.objekt.felder) | {feld} if an else set(x.objekt.felder) - {feld}
        return self.text_setzen(x.id, "felder", em.code_felder_ordnen(felder), verschmelzen=False)

    def text_setzen(self, id: str | None, feld: str, wert, verschmelzen: bool = True) -> bool:
        """Inhalt (`text`, höchstens zwei Zeilen), Großbuchstabenhöhe (`hoehe_mm`, 4 bis 20 mm) oder Drehung im Bin
        (`drehung_grad`) eines Texts setzen; beim Code die Felder (`felder`) und die Kantenlänge (`kante_mm`).
        `verschmelzen`: schnelle Änderungen desselben Felds sind ein Schritt."""
        x = next((x for x in self.texte_liste if x.id == id), None)
        if x is None:
            return False
        if feld == "text":
            wert = "\n".join(schrift.zeilen(str(wert)))
        elif feld == "hoehe_mm":
            wert = round(min(max(float(wert), em.TEXT_HOEHE_MIN_MM), em.TEXT_HOEHE_MAX_MM), 4)
        elif feld == "kante_mm":
            wert = round(min(max(float(wert), em.CODE_KANTE_MIN_MM), em.CODE_KANTE_MAX_MM), 4)
        elif feld == "felder":
            wert = em.code_felder_ordnen(wert)
        elif feld == "kante_auto":
            wert = bool(wert)
        elif feld == "schriftart":                              # Atkinson ist die Vorgabe: leer (Block 105)
            wert = " ".join(str(wert or "").split())
            wert = "" if wert.casefold() == schrift.SCHRIFT_NAME.casefold() else wert
        namen = {"text": tx("einsatz.text_setzen.text_aendern"), "hoehe_mm": tx("einsatz.text_setzen.groesse_texts"),
                 "drehung_grad": tx("einsatz.text_setzen.text_drehen"),
                 "schriftart": tx("einsatz.text_setzen.schrift_texts"),
                 "felder": tx("einsatz.text_setzen.inhalt_codes"), "kante_mm": tx("einsatz.text_setzen.groesse_codes"),
                 "kante_auto": tx("einsatz.text_setzen.groesse_codes_automatisch")}
        if x.code and feld == "drehung_grad":
            namen["drehung_grad"] = tx("einsatz.text_setzen.code_drehen")

        def wirkung(e: Einsatz) -> None:
            if feld == "drehung_grad":
                em.beschriftung_lage_setzen(e, self._eintraege(), id, x.mitte, float(wert))
                return
            b = em.beschriftung_suchen(e, id)[0]
            setattr(b, feld, wert)
            if feld == "schriftart":
                b.schriftdatei = schrift.datei_hinweis(wert)    # nur über die Suche gefunden: Pfad mit (Block 102b)
            if feld == "kante_mm":
                b.kante_auto = False                        # von Hand geändert: Automatik aus (Block 94)
        return self._aendern(namen.get(feld, feld), wirkung, ("text", feld, id) if verschmelzen else None,
                             GROESSE_LAGE)

    # Zapfen an der Einlage (S100, Block 131)

    def zapfen_setzen(self, mitte: tuple[float, float]) -> int | None:
        """Zapfen an dieser Stelle (mm im Bin) setzen, ein Schritt. Nur bei „als Einlage“ und nur, wo er wirken kann
        (`einsatzmodell.zapfen_pruefen`: Bohrung ganz in einem farbigen Bereich, nicht in ausgesparter oder vertiefter
        Schrift, kein Loch, genug Boden darunter); sonst setzt der Klick nichts und die
        Statuszeile nennt sofort den Grund (Block 135, auch im Bin mit Fächern). Nah am Rand ist erlaubt (Hinweis).
        Wer einen gesetzten Zapfen an eine solche Stelle zieht, bekommt wie bisher einen Befund."""
        if not self.einsatz.boden_einlage:
            return None
        x, y = round(float(mitte[0]), 3), round(float(mitte[1]), 3)
        try:
            geprueft = em.zapfen_pruefen(self.einsatz, [(x, y)], self.taschen_liste)
        except ValueError:
            geprueft = []
        grund = geprueft[0].grund if geprueft else "ausserhalb"
        if grund is not None:
            self._melden(tx("einsatz.zapfen.ausserhalb" if grund == "ausserhalb" else f"einsatz.zapfen.kein_{grund}"))
            return None
        index = len(self.einsatz.zapfen)
        if not self._aendern(tx("einsatz.schritt.zapfen"), lambda e: e.zapfen.append((x, y))):
            return None
        self.zapfen_waehlen(index)
        befunde = [b.text for b in self.befunde if b.art in ZAPFEN_ARTEN and b.zapfen_index == index]
        self._melden(befunde[0] if befunde else tx("einsatz.zapfen.gesetzt", nummer=index + 1))
        return index

    def zapfen_verschieben(self, index: int, mitte: tuple[float, float], kennung: object = None) -> bool:
        """Zapfen an eine neue Stelle ziehen (ein Schritt). Liegt er danach außerhalb, bleibt er dort und der Befund
        nennt es, wie beim Verschieben anderer Elemente."""
        if not (0 <= index < len(self.einsatz.zapfen)):
            return False
        x, y = round(float(mitte[0]), 3), round(float(mitte[1]), 3)

        def wirkung(e: Einsatz) -> None:
            e.zapfen[index] = (x, y)

        geaendert = self._aendern(tx("einsatz.schritt.zapfen_verschieben"), wirkung, kennung)
        if not geaendert:
            self._anzeigen()                        # Item zurück an seinen Platz
        self.zapfen_waehlen(index)
        befunde = [b.text for b in self.befunde if b.art in ZAPFEN_ARTEN and b.zapfen_index == index]
        if befunde:
            self._melden(befunde[0])
        return geaendert

    def zapfen_entfernen(self, index: int | None = None) -> bool:
        index = self.zapfen_gewaehlt if index is None else index
        if index is None or not (0 <= index < len(self.einsatz.zapfen)):
            return False
        self.zapfen_gewaehlt = None
        geaendert = self._aendern(tx("einsatz.schritt.zapfen_entfernen"), lambda e: e.zapfen.pop(index))
        if geaendert:
            self._auswahl_zeigen()
            self._melden(tx("einsatz.zapfen.entfernt"))
        return geaendert

    def zapfen_automatisch(self) -> int:
        """„Zapfen automatisch“ (S100): je Einlage zwei Zapfen möglichst weit auseinander (`einlage.zapfen_automatisch`,
        rechnet die Einlagen mit dem Netzkern), ersetzt die vorhandenen in einem Schritt. Liefert die Zahl."""
        if not self.einsatz.boden_einlage or self.bib is None:
            return 0
        from . import einlage
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            punkte = einlage.zapfen_automatisch(self.einsatz, self._eintraege())
        except Exception as fehler:                     # noqa: BLE001 – Geometrie: Meldung statt Absturz
            QApplication.restoreOverrideCursor()
            self._melden(tx("einsatz.zapfen.fehler", fehler=fehler))
            return 0
        QApplication.restoreOverrideCursor()
        if not punkte:
            self._melden(tx("einsatz.zapfen.keine_stelle"))
            return 0

        def wirkung(e: Einsatz) -> None:
            neu = [(float(x), float(y)) for x, y in punkte]
            if neu != e.zapfen:                     # neue Zapfen, neue Kennungen: Gruppen verlieren die alten
                e.zapfen = neu
                e.zapfen_ids = [em._neue_id() for _ in neu]

        if not self._aendern(tx("einsatz.schritt.zapfen_automatisch"), wirkung):
            self._melden(tx("einsatz.zapfen.automatisch_schon"))
            return len(punkte)
        self.zapfen_gewaehlt = None
        befunde = [b.text for b in self.befunde if b.art == "zapfen"]
        self._melden(saetze(tx("einsatz.zapfen.automatisch", n=len(punkte)), *befunde))
        return len(punkte)

    def text_entfernen(self, id: str | None = None) -> bool:
        id = id if id is not None else self.text_gewaehlt
        if id is None:
            return False
        x = next((x for x in self.texte_liste if x.id == id), None)
        wer = tx("einsatz.text_entfernen.code") if x is not None and x.code else tx("einsatz.text_entfernen.text")
        if self._aendern(tx("einsatz.schritt.wer_entfernen", wer=wer), lambda e: em.beschriftung_entfernen(e, id),
                         groesse=GROESSE_LAGE):
            self._melden(tx("einsatz.text_entfernen.entfernt_rueckgaengig_strg_z", wer=wer))
            return True
        return False

    def zone_entfernen(self, id: str | None = None) -> bool:
        id = id if id is not None else self.zone_gewaehlt
        if id is None:
            return False
        if self._aendern(tx("einsatz.schritt.zone_entfernen"), lambda e: em.zone_entfernen(e, id)):
            self._melden(tx("einsatz.zone_entfernen.zone_entfernt_rueckgaengig_strg"))
            return True
        return False

    # Linke Leiste: Werkzeuge oder Einsätze (Block 146)

    def leiste_ansicht(self) -> str:
        """LEISTE_WERKZEUGE oder LEISTE_EINSAETZE."""
        return LEISTEN[self.leiste_stapel.currentIndex()]

    def leiste_setzen(self, ansicht: str, melden: bool = False) -> None:
        """Linke Liste umschalten. Aus den Optionen ohne `melden`; ein Klick auf den Umschalter meldet
        `leiste_geaendert`, das Hauptfenster speichert den Stand."""
        if ansicht not in LEISTEN:
            ansicht = LEISTE_WERKZEUGE
        i = LEISTEN.index(ansicht)
        self.leiste_umschalter.waehlen(i)
        self.leiste_stapel.setCurrentIndex(i)
        if ansicht == LEISTE_EINSAETZE:
            self._leiste_nachziehen(fuellen=self.einsatz_leiste.veraltet)
        if melden:
            self.leiste_geaendert.emit(ansicht)

    def _leiste_nachziehen(self, fuellen: bool = False) -> None:
        """Einsätze der Leiste mit dem Ordner und dem offenen Einsatz abgleichen; gelesen und gefüllt wird nur,
        solange die Seite gewählt ist (sonst beim Umschalten). Ein anderer Hauptordner liefert beim Lesen eine andere
        Liste und füllt damit von selbst neu."""
        leiste = self.einsatz_leiste
        leiste.offen_setzen(self.pfad)
        if self.leiste_stapel.currentWidget() is not leiste:
            if fuellen:
                leiste.veraltet = True              # beim Umschalten neu füllen (Zeilentexte hängen an der Bibliothek)
            return
        if fuellen:
            leiste.fuellen()
        else:
            leiste.nachziehen()

    def einsatz_aus_leiste(self, pfad: str | Path) -> bool:
        """Doppelklick oder „Öffnen“ in der Leiste (Block 146): wie „Öffnen …“, also mit der Rückfrage bei
        ungespeicherten Änderungen und der Prüfung auf einen neuen Stand der Bibliothek. Der schon offene Einsatz
        bleibt, wie er ist."""
        pfad = Path(pfad)
        if self.pfad is not None and ab.gleicher_pfad(self.pfad, pfad):
            return True
        ok = self.oeffnen(pfad)
        self._leiste_nachziehen()
        return ok

    # Speichern, Öffnen, Neu (S60)

    def _verwerfen_ok(self) -> bool:
        if not self.geaendert or not (self.einsatz.werkzeuge or self.einsatz.faecher is not None):
            return True
        return self.rueckfrage(tx("einsatz.verwerfen_ok.einsatz_nicht_gespeichert"),
                               tx("einsatz.verwerfen_ok.ungespeicherte_aenderungen_verwerfen", name=self.einsatz.name))

    def verwerfen_ok(self) -> bool:
        """Darf der offene Einsatz ersetzt werden? Fragt bei ungespeicherten Änderungen nach."""
        return self._verwerfen_ok()

    def schliessen_ok(self) -> bool:
        """Beim Schließen des Hauptfensters (Block 102): ungespeicherte Änderungen speichern oder verwerfen wie im
        Planer; False bei Abbrechen oder wenn das Speichern scheitert (auch abgebrochene Namensfrage)."""
        return self.schliessen_ausfuehren(self.schliessen_antwort())

    def schliessen_antwort(self) -> str:
        """Nur fragen, noch nichts tun (Block 102b): "ok" ohne Änderungen, sonst "speichern", "verwerfen" oder
        "abbrechen"."""
        if not self.geaendert or not (self.einsatz.werkzeuge or self.einsatz.faecher is not None):
            return "ok"
        return self.schliessen_frage(tx("einsatz.schliessen_antwort.einsatz_nicht_gespeichert"),
                                     tx("einsatz.schliessen_antwort.ungespeicherte_aenderungen_speichern",
                                        name=self.einsatz.name))

    def schliessen_ausfuehren(self, antwort: str) -> bool:
        """Antwort aus `schliessen_antwort` umsetzen. Beim Speichern führt jeder Fehler (JSON, Vorschaubild, STEP) zu
        einer Meldung und False: das Fenster bleibt offen (Block 102b)."""
        if antwort != "speichern":
            return antwort in ("ok", "verwerfen")
        try:
            pfad = self.speichern()
        except Exception as fehler:                         # noqa: BLE001 – lieber offen bleiben als Daten verlieren
            log.warning("Speichern beim Schließen gescheitert", exc_info=fehler)
            self.fehler_hinweis(tx("einsatz.schliessen_ausfuehren.speichern_fehlgeschlagen"),
                                tx("einsatz.schliessen_ausfuehren.einsatz_wurde_nicht_gespeichert", fehler=fehler))
            return False
        if pfad is None:                                    # Namensfrage abgebrochen oder JSON nicht geschrieben
            if self.speicher_probleme:
                self.fehler_hinweis(tx("einsatz.schliessen_ausfuehren.speichern_fehlgeschlagen"),
                                    "\n".join(self.speicher_probleme))
            return False
        if self.speicher_probleme:
            self.fehler_hinweis(tx("einsatz.schliessen_ausfuehren.speichern_unvollstaendig"),
                                tx("einsatz.schliessen_ausfuehren.gespeichert",
                                   pfad=pfad) + "\n".join(self.speicher_probleme))
            return False
        return True

    def _fehler_dialog(self, titel: str, text: str) -> None:
        QMessageBox.warning(self, titel, text)

    def _schliessen_dialog(self, titel: str, text: str) -> str:
        box = QMessageBox(QMessageBox.Question, titel, text, parent=self)
        speichern = box.addButton(tx("einsatz.schliessen_dialog.speichern"), QMessageBox.AcceptRole)
        verwerfen = box.addButton(tx("einsatz.schliessen_dialog.verwerfen"), QMessageBox.DestructiveRole)
        abbrechen = box.addButton(tx("einsatz.schliessen_dialog.abbrechen"), QMessageBox.RejectRole)
        box.setDefaultButton(speichern)
        box.setEscapeButton(abbrechen)
        box.exec()
        return {speichern: "speichern", verwerfen: "verwerfen"}.get(box.clickedButton(), "abbrechen")

    def neu(self, fragen: bool = True, einsatz: Einsatz | None = None) -> bool:
        """Leerer Einsatz. `fragen` False: die Rückfrage bei ungespeicherten Änderungen ist schon gestellt.
        `einsatz`: dieser statt eines mit den Vorgaben (Block 146: Einsatz für eine Lücke im Planer)."""
        if fragen and not self._verwerfen_ok():
            return False
        # mit den Vorgaben (S93); Standard-Bin und Einsatz aus Werkzeugen auch
        self.einsatz = einsatz if einsatz is not None else em.einsatz_neu()
        self.pfad = None
        self._gespeichert = self.einsatz.nach_json()
        self._auswahl_vergessen()
        self.gewaehlt = self.zapfen_gewaehlt = None
        self._faecher_abwaehlen()
        self.verlauf.leeren()
        self.verlauf_geaendert.emit()
        self._anzeigen()
        self._melden(tx("einsatz.neu.neuer_einsatz"))
        return True

    def einsatz_als_standard(self, fragen: bool = True, felder=None) -> bool:
        """„Als Standard setzen“ (S93, Block 127, 129): Der Dialog (`vorgaben_abfrage`) zeigt je Einstellung, die nicht
        an einem Werkzeug hängt, ein Kästchen; die angehakten werden Vorgabe für neue Einsätze, der übrige Standard
        bleibt. `fragen` False: ohne Dialog `felder` (None: alle). Das Hauptfenster speichert sie in den Optionen
        (`vorgaben_gesetzt`); ohne Hauptfenster gelten sie bis zum Ende des Programms. Der Einsatz ändert sich nicht."""
        if fragen:
            felder = self.vorgaben_abfrage(self.einsatz)
            if felder is None:
                return False
        em.einsatz_vorgaben_setzen(em.einsatz_vorgaben_aus(self.einsatz, em.einsatz_vorgaben(), felder))
        self.vorgaben_gesetzt.emit(None if felder is None else tuple(felder))
        self._melden(tx("einsatz.vorgaben.gesetzt"))
        return True

    def neu_aus_werkzeugen(self, kennungen: list[str], fragen: bool = True) -> list[str]:
        """Neuer Einsatz mit diesen Werkzeugen der Bibliothek (S72): untereinander, lange Seite waagerecht, Größe
        automatisch. Das Ablegen ist der erste Schritt im Verlauf (Strg+Z gibt den leeren Einsatz), der Einsatz ist
        ungespeichert. Fehlende Höhen werden nicht abgefragt, die Liste markiert sie. Liefert die ids der
        Platzierungen."""
        if self.bib is None:
            self._melden(tx("einsatz.neu_aus_werkzeugen.bibliothek_nicht_geladen"))
            return []
        if not self.neu(fragen):
            return []
        neu: list[Platzierung] = []

        def wirkung(e: Einsatz) -> None:
            neu.extend(em.untereinander_legen(e, self._eintraege(), kennungen))
        self._aendern(tx("einsatz.schritt.erfassung"), wirkung, groesse=GROESSE_MITTIG)
        if not neu:
            self._melden(tx("einsatz.neu_aus_werkzeugen.keines_werkzeuge_bibliothek"))
            return []
        eintraege = self._eintraege()
        namen = [eintraege[p.kennung].name for p in neu]
        ohne_hoehe = [n for p, n in zip(neu, namen) if eintraege[p.kennung].hoehe_mm is None]
        text = tx("einsatz.neu_aus_werkzeugen.neu", n=len(neu), namen=tx("befunde.trenner").join(namen))
        if ohne_hoehe:
            text += (tx("einsatz.neu_aus_werkzeugen.hoehe_fehlt_taschentiefe_mm", namen=tx("befunde.trenner").join(ohne_hoehe),
                        tiefe_ohne_hoehe=zahl(em.TIEFE_OHNE_HOEHE_MM)))
        self._melden(text)
        return [p.id for p in neu]

    def _dateiname(self) -> str:
        return ab.dateiname(self.einsatz.name)

    def speichern(self, pfad: str | Path | None = None) -> Path | None:
        """Im Ordner Einsätze speichern (S67), ohne Dateidialog. Ein neuer Einsatz fragt nach dem Namen und wird
        `Name.json`, bei belegtem Namen mit Zähler. Eine offene Datei bleibt, wie sie heißt."""
        self.speicher_probleme = []
        if pfad is None and self.pfad is not None and ab.liegt_in(self.pfad, self.einsatzordner()):
            pfad = self.pfad
        if pfad is None:
            name = self.name_abfrage(self.einsatz.name)
            if name is None:
                return None
            name = " ".join(name.split()) or self.einsatz.name
            if name != self.einsatz.name:
                self.eigenschaft_setzen("name", name)
            pfad = ab.freier_pfad(self.einsatzordner(), ab.dateiname(name))
        pfad = Path(pfad)
        try:
            em.speichern(self.einsatz, pfad)
        except Exception as fehler:                         # noqa: BLE001 – jeder Fehler: nicht gespeichert
            if not isinstance(fehler, OSError):
                log.warning("Einsatz nicht gespeichert", exc_info=fehler)
            self.speicher_probleme.append(tx("einsatz.speichern.nicht_gespeichert", fehler=fehler))
            self._melden(tx("einsatz.speichern.speichern_fehlgeschlagen", fehler=fehler))
            return None
        self.pfad = pfad
        self._gespeichert = self.einsatz.nach_json()
        self._befunde_zeigen()
        text = tx("einsatz.speichern.gespeichert", pfad=pfad)
        try:
            vorschau_schreiben(self.einsatz, self._eintraege(), pfad)   # Vorschaubild für den Reiter Einsätze (S74)
        except Exception as fehler:                         # noqa: BLE001 – die JSON ist gespeichert
            if not isinstance(fehler, OSError):
                log.warning("Vorschaubild nicht geschrieben", exc_info=fehler)
            self.speicher_probleme.append(tx("einsatz.speichern.ohne_vorschaubild", fehler=fehler))
            text += tx("einsatz.speichern.ohne_vorschaubild_anhang", fehler=fehler)
        try:
            self._step_beim_speichern()
        except Exception as fehler:                         # noqa: BLE001 – die JSON ist gespeichert
            log.warning("STEP beim Speichern gescheitert", exc_info=fehler)
            self.speicher_probleme.append(tx("einsatz.speichern.ohne_step", fehler=fehler))
            text += tx("einsatz.speichern.ohne_step_anhang", fehler=fehler)
        self._melden(text)
        self.gespeichert.emit(str(pfad))
        self._vorrat_nachziehen(immer=True)
        self._leiste_nachziehen()                       # neuer Name, neues Bild oder neue Datei links (Block 146)
        return pfad

    def _step_beim_speichern(self) -> None:
        """Exaktes Modell neben die JSON (Block 84): ist es für diesen Stand fertig, gleich; sonst legt `_brep_fertig`
        es ab, sobald es kommt. Eine STEP eines anderen Stands wird entfernt, sie passt nicht mehr."""
        schluessel = self.stand_schluessel()
        erg = self.brep.ergebnis(schluessel)
        if erg is not None and erg.step_ok:
            self._step_ablegen(erg)
            return
        alt = ab.steppfad(self.pfad)
        if alt.exists() and bdienst.schluessel_lesen(alt) != schluessel:
            try:
                alt.unlink()
            except OSError:
                pass

    def datei_geaendert(self, pfad: Path, felder: dict) -> None:
        """Felder (Name, Bemerkung) wurden im Reiter Einsätze direkt in die Datei geschrieben. Ist es die offene
        Datei, übernimmt der Einsatz sie, auch in den gespeicherten Stand; sonst schriebe das nächste Speichern die
        alten Werte zurück. Ungespeicherte Änderungen bleiben ungespeichert."""
        if self.pfad is None or not ab.gleicher_pfad(self.pfad, pfad):
            return
        for feld, wert in felder.items():
            if hasattr(self.einsatz, feld):
                setattr(self.einsatz, feld, wert)
            self._gespeichert = {**self._gespeichert, feld: wert}
            if feld == "tags" and not wert:                # leere Tags stehen nicht im JSON (Block 104)
                self._gespeichert.pop("tags")
        self._anzeigen()

    def datei_entfernt(self, pfad: Path) -> None:
        """Die offene Datei wurde im Reiter Einsätze gelöscht: Der Einsatz bleibt offen, gilt aber als neu und
        ungespeichert. Speichern fragt wieder nach dem Namen."""
        if self.pfad is None or not ab.gleicher_pfad(self.pfad, pfad):
            return
        self.pfad = None
        self._gespeichert = {}
        self._anzeigen()
        self._leiste_nachziehen()

    def kopie_exportieren(self, ziel: str | Path | None = None) -> Path | None:
        """Kopie als JSON an einen anderen Ort (S67). Sie gehört nicht zu den Einsätzen; der offene Einsatz bleibt
        die Datei im Hauptordner. Ohne `ziel` öffnet der Export-Dialog mit der Einsatz-Datei als Anfangswahl
        (Rechtsklick „Kopie exportieren …“, Block 116)."""
        if ziel is None:
            # eigener Merker; Vorschlag außerhalb des Ordners Einsätze (dort wäre die Kopie gesperrt)
            pfade = self.exportieren({"json"}, merk_schluessel=EXPORT_MERKER_KOPIE, ordner=Path.home())
            return next((p for p in pfade if p.suffix == ".json"), None)
        ziel = Path(ziel)
        if ab.liegt_in(ziel, self.einsatzordner()):
            self._melden(tx("einsatz.kopie_exportieren.kopie_ordner_einsaetze_haette"))
            return None
        try:
            em.speichern(self.einsatz, ziel)
        except OSError as fehler:
            self._melden(tx("einsatz.kopie_exportieren.exportieren_fehlgeschlagen", fehler=fehler))
            return None
        self._melden(tx("einsatz.kopie_exportieren.kopie_geschrieben", ziel=ziel))
        return ziel

    def importieren(self, quelle: str | Path | None = None) -> bool:
        """Datei von außerhalb in den Ordner Einsätze kopieren und öffnen (S67). Eine schon vergebene Kennung
        ersetzt die Kopie durch eine neue."""
        if not self._verwerfen_ok():
            return False
        if quelle is None:
            quelle = self.import_abfrage(Path.home())
        if quelle is None:
            return False
        return self._oeffnen_oder_importieren(Path(quelle))

    def oeffnen(self, pfad: str | Path | None = None, pruefen: bool = True) -> bool:
        """Einsatz aus dem Ordner Einsätze laden; eine Datei von anderswo wird dabei importiert. Einträge, die in
        der Bibliothek fehlen, werden gemeldet und bleiben im Einsatz. `pruefen`: danach fragen, ob ein geänderter
        Stand der Bibliothek übernommen wird (Block 109); das Hauptfenster prüft selbst beim Bereichswechsel."""
        if not self._verwerfen_ok():
            return False
        if pfad is None:
            pfad = self.oeffnen_abfrage(self.einsatzordner())
        if pfad is None:
            return False
        if not self._oeffnen_oder_importieren(Path(pfad)):
            return False
        self.ablehnungen_vergessen()                    # ausdrücklich geöffnet: wieder fragen (Block 109)
        if pruefen:
            self.stand_pruefen()
        return True

    def ablehnungen_vergessen(self) -> None:
        """Abgelehnte Übernahmen des offenen Einsatzes vergessen; die nächste Prüfung fragt wieder."""
        k = self.einsatz.kennung
        for schluessel in [s for s in self._stand_abgelehnt if s[0] == k]:
            del self._stand_abgelehnt[schluessel]

    def _oeffnen_oder_importieren(self, pfad: Path) -> bool:
        if ab.liegt_in(pfad, self.einsatzordner()):
            return self._oeffnen(pfad, tx("einsatz.oeffnen_oder_importieren.geoeffnet"))
        try:
            kopie, hinweis = ab.einsatz_importieren(self.ablage or ab.Ablage(self.einsatzordner().parent), pfad)
        except (ValueError, OSError) as fehler:
            self._melden(tx("einsatz.oeffnen_oder_importieren.importieren_fehlgeschlagen", fehler=fehler))
            return False
        return self._oeffnen(kopie, tx("einsatz.oeffnen_oder_importieren.importiert",
                                       name=kopie.name) + (tx("einsatz.oeffnen_oder_importieren.hinweis",
                                                              hinweis=hinweis) if hinweis else ""))

    def _oeffnen(self, pfad: Path, wie: str) -> bool:
        try:
            einsatz = em.laden(pfad)
        except ValueError as fehler:
            self._melden(str(fehler))
            return False
        self.einsatz = einsatz
        self.pfad = pfad
        self._auswahl_vergessen()
        # alte Einsätze ohne übernommenen Stand (Block 109): still mit dem aktuellen füllen, gilt nicht als Änderung
        em.staende_ergaenzen(einsatz, self._eintraege())
        self._gespeichert = einsatz.nach_json()
        self.gewaehlt = self.zapfen_gewaehlt = None
        self._faecher_abwaehlen()
        self.verlauf.leeren()
        self.verlauf_geaendert.emit()
        self._step_beim_oeffnen()
        self._anzeigen()
        eintraege = self._eintraege()
        fehlen = sorted({p.kennung for p in einsatz.werkzeuge if em.wirksamer_eintrag(p, eintraege) is None})
        kopie = sorted({p.stand.daten.get("name") or p.kennung for p in einsatz.werkzeuge
                        if p.stand is not None and p.kennung not in eintraege})
        text = tx("einsatz.oeffnen.geoeffnet", wie=wie, datei=pfad.name,
                  werkzeuge=tx("einsatz.anzahl.werkzeuge", n=len(einsatz.werkzeuge)))
        if fehlen:
            text += tx("einsatz.oeffnen.fehlen", namen=tx("befunde.trenner").join(fehlen))
        if kopie:
            text += tx("einsatz.oeffnen.geloescht", namen=tx("befunde.trenner").join(kopie))
        if einsatz.ueberstand_alt:
            text += " " + ueberstand_alt_hinweis()
        self._melden(text)
        return True

    # Übernommener Stand der Bibliothek (Block 109)

    def _alte_kennungen(self, ids) -> list[str]:
        """Werkzeuge der Platzierungen `ids`, die mit einem alten Stand rechnen und in der Bibliothek noch da sind."""
        eintraege = self._eintraege()
        kennungen: list[str] = []
        for p in self.einsatz.werkzeuge:
            if p.id in ids and p.kennung in eintraege and not em.stand_aktuell(p, eintraege) \
                    and p.kennung not in kennungen:
                kennungen.append(p.kennung)
        return kennungen

    def stand_uebernehmen(self, ids) -> bool:
        """Rechtsklick „Stand der Bibliothek übernehmen“: für die Werkzeuge der Platzierungen, ein Schritt."""
        kennungen = self._alte_kennungen(set(ids or []))
        if not kennungen:
            return False
        for kennung in kennungen:
            self._stand_abgelehnt.pop((self.einsatz.kennung, kennung), None)
        ok = self._aendern(tx("einsatz.schritt.stand_bibliothek_uebernehmen"),
                           lambda e: em.stand_uebernehmen(e, self._eintraege(), kennungen), groesse=GROESSE_LAGE)
        namen = [self._eintraege()[k].name for k in kennungen]
        self._melden(tx("einsatz.stand_uebernehmen.neuer_stand_bibliothek_uebernommen", namen=tx("befunde.trenner").join(namen)))
        return ok

    def _staende_migrieren(self) -> None:
        """Platzierungen ohne Stand ergänzen (Bibliothek erst nach dem Öffnen geladen); gilt nicht als Änderung,
        wenn der Einsatz bis dahin unverändert war."""
        unveraendert = not self.geaendert
        if em.staende_ergaenzen(self.einsatz, self._eintraege()) and unveraendert:
            self._gespeichert = self.einsatz.nach_json()

    def _staende_sichern(self) -> None:
        """Ein alter Einsatz, dessen Stände nur im Speicher ergänzt sind, behält einen alten Stand: die Stände still
        in die Datei schreiben (nur das Feld „stand“), sonst nähme das nächste Öffnen den neuen Stand der
        Bibliothek. Andere ungespeicherte Änderungen bleiben ungespeichert."""
        if self.pfad is None or not Path(self.pfad).is_file():
            return
        war_geaendert = self.geaendert
        try:
            if not em.staende_in_datei(self.pfad, self.einsatz):
                return
        except (OSError, ValueError) as fehler:
            log.warning("Stände nicht in die Datei geschrieben", exc_info=fehler)
            self._gespeichert = {}                          # gilt als geändert: Speichern sichert den Stand
            return
        self._gespeichert = self.einsatz.nach_json() if not war_geaendert else em.laden(self.pfad).nach_json()

    def stand_pruefen(self) -> bool:
        """Hat sich die Bibliothek für Werkzeuge dieses Einsatzes geändert, fragt `stand_frage` mit der Liste der
        Änderungen. Angehakte übernehmen den neuen Stand als ein Schritt (der Einsatz gilt danach als geändert),
        die übrigen rechnen mit dem alten weiter. Abgelehntes fragt erst wieder, wenn sich der Stand der Bibliothek
        erneut ändert (in dieser Sitzung). True, wenn etwas übernommen wurde."""
        if self.bib is None or not self.einsatz.werkzeuge:
            return False
        self._staende_migrieren()
        k = self.einsatz.kennung
        offen = [a for a in em.stand_abweichungen(self.einsatz, self._eintraege())
                 if (k, a.kennung) not in self._stand_abgelehnt
                 or self._stand_abgelehnt[(k, a.kennung)] != a.bib_schluessel]
        if not offen:
            return False
        schritt("Einsatz", "Bibliothek geändert")
        antwort = set(self.stand_frage(self.einsatz.name, offen) or [])
        gewaehlt = [a.kennung for a in offen if a.kennung in antwort and not a.fehlt]
        for a in offen:
            if a.kennung not in gewaehlt:
                self._stand_abgelehnt[(k, a.kennung)] = a.bib_schluessel
        if len(gewaehlt) < len(offen):
            self._staende_sichern()
        if not gewaehlt:
            self._melden(tx("einsatz.stand_pruefen.alter_stand_behalten_einsatz"))
            return False
        for kennung in gewaehlt:
            self._stand_abgelehnt.pop((k, kennung), None)
        self._aendern(tx("einsatz.schritt.stand_bibliothek_uebernehmen"),
                      lambda e: em.stand_uebernehmen(e, self._eintraege(), gewaehlt), groesse=GROESSE_LAGE)
        namen = [a.name for a in offen if a.kennung in gewaehlt]
        self._melden(tx("einsatz.stand_pruefen.neuer_stand_bibliothek_uebernommen", namen=tx("befunde.trenner").join(namen)))
        return True

    def _step_beim_oeffnen(self) -> bool:
        """Liegt neben der JSON eine STEP mit passendem Stand-Schlüssel, ist das exakte Modell sofort da (Block 84)."""
        step = ab.steppfad(self.pfad)
        if self.bib is None or not step.exists():
            return False
        schluessel = self.stand_schluessel()
        if bdienst.schluessel_lesen(step) != schluessel:
            return False
        try:
            self.brep.vorhanden(schluessel, step)
        except OSError:
            return False
        return True

    # Export (S33, S35)

    def exportieren(self, formate_start: set[str] | None = None, *, befunde_fragen: bool = True,
                    merk_schluessel: str = EXPORT_MERKER, ordner: Path | None = None) -> list[Path]:
        """Prüfen, bei Befunden nachfragen, dann im Export-Dialog Formate und Ziel wählen (Block 116) und schreiben.
        `formate_start`: Anfangswahl im Dialog; `befunde_fragen`, `merk_schluessel` und `ordner` (Vorschlag) setzen
        die Rechtsklick-Wege „PDF 1:1 …“ und „Kopie exportieren …“ anders."""
        if self.bib is None:
            self._melden(tx("einsatz.exportieren.bibliothek_nicht_geladen"))
            return []
        if befunde_fragen and not self._befunde_ok():
            return []
        liste, _ = em.taschen(self.einsatz, self.bib)
        s = em.schale(self.einsatz, liste)
        einsatzordner = self.einsatzordner()

        def pruefen(w: ged.ExportWahl) -> str | None:
            if "json" in w.formate and ab.liegt_in(w.pfad("json"), einsatzordner):
                return (tx("einsatz.exportieren.einsatz_datei_im_ordner"))
            return None
        weitere = {"pruefen": pruefen, "optionen_start": {"slicer": bool(self.slicer_oeffnen)}}
        if self._hat_einlagen():                     # Dateiliste mit `<name>_einlagen.<format>` (S102)
            weitere["dateien"] = ged.einsatz_dateien
        if formate_start is not None:
            weitere["formate_start"] = set(formate_start)
        pause = self.export_pause_hinweis()          # eingedruckte Magnete: Höhe der Pause (Block 146)
        if pause:
            weitere["hinweise"] = [pause]
        # Einsatz-Datei (JSON) nur im Expertenmodus (Block 144)
        formate = [f for f in ged.FORMATE_EINSATZ if expertenmodus_aktiv() or f.schluessel != "json"]
        wahl = ged.export_fragen(self, tx("einsatz.exportieren.einsatz_exportieren"), formate,
                                 (ordner or einsatzordner) / export_name(self.einsatz, s),
                                 optionen=ged.OPTIONEN_EINSATZ, merk_schluessel=merk_schluessel,
                                 merker=self.export_merker, **weitere)
        if wahl is None:
            return []
        if "3mf" in wahl.formate:                 # ohne 3MF ist die Option gesperrt: Einstellung nicht ändern
            an = bool(wahl.optionen.get("slicer", False))
            if an != self.slicer_oeffnen:
                self.slicer_oeffnen = an
                self.slicer_oeffnen_geaendert.emit(an)
        return self.export_schreiben(wahl)

    def export_pause_hinweis(self) -> str:
        """Hinweis im Export-Dialog bei eingedruckten Magneten (S30a, Block 146): Höhe der Pause für den
        Standarddrucker, bei Bambu Studio ausdrücklich „von Hand setzen“ (`drucken.pause_text`); sonst leer. Die Höhe
        zählt ab der Unterseite des Bins wie im Export (`drucken.pause_print_z`)."""
        from . import drucken
        pause = drucken.pause_print_z(self.einsatz.loecher)
        return "" if pause is None else drucken.pause_text(self.drucker, pause)

    def _hat_einlagen(self) -> bool:
        """Hat der Einsatz Einlagen oder Labels (Block 131)? Schnell, ohne Geometrie (`einlage.hat_einlagen`). Ein
        Fehler zählt als ja: dann stehen die Einlagen-Dateien in der Liste, und der Export meldet den Fehler."""
        from . import drucken
        try:
            return drucken.hat_einlagen(self.einsatz, self.bib)
        except Exception:                              # noqa: BLE001
            return True

    def _befunde_ok(self) -> bool:
        """Befund-Rückfrage vor dem Export (Prüfung und Druckbett); False, wenn der Nutzer abbricht."""
        from . import drucken
        befunde = em.pruefen(self.einsatz, self.bib, self.druckbett, self.mindestmodul_mm)
        texte = [b.text for b in befunde if b.art != "druckbett"]
        bett = drucken.einsatz_bett_warnung(self.einsatz, self.bib, self.drucker)      # mit Teilungsvorschlag (S35)
        if bett:
            texte.append(bett)
        if texte and not self.rueckfrage(
                tx("einsatz.befunde_ok.einsatz_exportieren"),
                tx("einsatz.befunde_ok.frage", befunde="\n".join(f"• {t}" for t in texte))):
            self._melden(tx("einsatz.befunde_ok.nicht_exportiert"))
            return False
        return True

    def export_schreiben(self, wahl: ged.ExportWahl) -> list[Path]:
        """Die gewählten Formate an ihre fertigen Pfade (`wahl.pfad`) schreiben; liefert die Pfade in der Reihenfolge
        `EXPORT_REIHENFOLGE` (wie vor Block 116). STL und 3MF aus dem Netzkern, STEP aus dem exakten Modell (rechnet im Hintergrund)."""
        from . import drucken
        f = wahl.formate
        k = objekt = None
        n_einlagen = 0
        druckhinweise: list[str] = []
        geschrieben: dict[str, Path] = {}
        texte: list[str] = []
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            wahl.ordner.mkdir(parents=True, exist_ok=True)
            if f & {"stl", "3mf"}:
                from . import netzdatei as nd
                from .netzkern import einsatz_netz
                liste, _ = em.taschen(self.einsatz, self.bib)
                s = em.schale(self.einsatz, liste)
                name = f"{self.einsatz.name} {s.groesse_name()}"
                if self.einsatz.mit_ueberstand:
                    name += UEBERSTAND_ZUSATZ
                # STL und 3MF aus dem Netzkern (Block 84): STL mit vertiefter Schrift, die 3MF mit zweitem Körper,
                # wenn der Einsatz zwei Farben hat (S27). Ein einfarbiger Standarddrucker (S80) bekommt den Einsatz
                # ohne Farbschicht und gefüllte Schrift vertieft; erhabene Schrift in der zweiten Farbe einteilig
                # mit Farbwechsel M600 in der 3MF.
                einsatz, druckhinweise = drucken.fuer_drucker(self.einsatz, self.drucker, self.bib)
                # mit Einlagen gleich mitgebaut, `einlagen_druck` nimmt den Körper (Block 131)
                k = einsatz_netz(einsatz, self.bib, farben=None, einlagen=drucken.hat_einlagen(einsatz, self.bib))
                objekt, mehr = drucken.objekt_aus_koerper(k, einsatz, self.drucker, name)
                druckhinweise += mehr
                if "stl" in f:
                    geschrieben["stl"] = nd.stl_schreiben(k.teil, wahl.pfad("stl"))
                if "3mf" in f:
                    dreimf = wahl.pfad("3mf")
                    if drucken.turm_fuer([objekt], self.drucker) is not None:
                        # S94: Bambu Studio legt den Bin in die Plattenmitte; gedreht, wenn der Turm dann frei ist
                        # schreibt Farbwechsel und Druckpause selbst (`objekte_schreiben`)
                        turm = drucken.objekte_fuer_drucker([objekt], dreimf, self.drucker, objekt.farbwechsel_mm)
                        if turm:
                            druckhinweise.append(turm)
                    else:
                        if objekt.zweifarbig:
                            nd.dreimf_zweifarbig(name, k.grund, k.farbe, dreimf, slicer=self.drucker.slicer)
                        else:
                            nd.dreimf_einfach(name, k.teil, dreimf, slicer=self.drucker.slicer)
                        # Farbwechsel M600 und Druckpause M601 für eingedruckte Magnete (Block 146)
                        drucken.farbwechsel_fuer_drucker(dreimf, objekt.farbwechsel_mm, self.drucker,
                                                         drucken.pausen_fuer([objekt]))
                    geschrieben["3mf"] = dreimf
                # Einlagen und Labels in eine zweite Datei neben dem Bin (S102, Block 131); ein Fehler dort nimmt
                # den Bin und die übrigen Formate nicht mit
                try:
                    einlagen = drucken.einlagen_druck(einsatz, self.bib, self.drucker, koerper=k)
                    if einlagen is not None:
                        n_einlagen = len(einlagen.objekte)
                        if "stl" in f:
                            geschrieben["stl_einlagen"] = drucken.einlagen_stl_schreiben(
                                einlagen.objekte, drucken.einlagen_pfad(wahl.pfad("stl")), self.drucker)
                        if "3mf" in f:
                            ziel = drucken.einlagen_pfad(wahl.pfad("3mf"))
                            druckhinweise += drucken.einlagen_3mf_schreiben(einlagen, ziel, self.drucker)
                            geschrieben["3mf_einlagen"] = ziel
                except Exception as fehler:            # noqa: BLE001 – Geometriekern und Dateisystem
                    texte.append(tx("einsatz.export_schreiben.einlagen_fehler", fehler=fehler))
            if f & {"dxf", "svg"}:                   # Draufsicht (S33)
                from .einsatz_export import dxf_schreiben, export_inhalt, svg_schreiben
                inhalt = export_inhalt(self.einsatz, self.bib)
                if "dxf" in f:
                    dxf_schreiben(inhalt, wahl.pfad("dxf"))
                    geschrieben["dxf"] = wahl.pfad("dxf")
                if "svg" in f:
                    svg_schreiben(inhalt, wahl.pfad("svg"))
                    geschrieben["svg"] = wahl.pfad("svg")
            # PDF und Einsatz-Datei je für sich: Ein offenes PDF im Viewer (PermissionError) soll STL, 3MF, STEP und
            # den Slicer nicht mitreißen
            if "pdf" in f:
                try:
                    texte.append(self._pdf_schreiben(wahl.pfad("pdf")))
                    geschrieben["pdf"] = wahl.pfad("pdf")
                except Exception as fehler:            # noqa: BLE001
                    texte.append(tx("einsatz.export_schreiben.pdf_nicht_geschrieben", fehler=fehler))
            if "json" in f:
                try:
                    em.speichern(self.einsatz, wahl.pfad("json"))
                    geschrieben["json"] = wahl.pfad("json")
                    texte.append(tx("einsatz.export_schreiben.einsatz_datei_kopie_gehoert"))
                except OSError as fehler:
                    texte.append(tx("einsatz.export_schreiben.einsatz_datei_nicht_geschrieben", fehler=fehler))
        except Exception as fehler:                    # noqa: BLE001 – Geometriekern meldet vieles
            self._melden(tx("einsatz.export_schreiben.export_fehlgeschlagen", fehler=fehler))
            return []
        finally:
            QApplication.restoreOverrideCursor()
        step_text = ""
        if "step" in f:
            step, step_text = self._step_exportieren(wahl.pfad("step"))
            if step is not None:
                geschrieben["step"] = step
            satz, n_step = self._einlagen_step(wahl.pfad("step"), geschrieben)
            step_text, n_einlagen = saetze(step_text, satz), n_einlagen or n_step
        pfade = [geschrieben[y] for x in EXPORT_REIHENFOLGE for y in (x, f"{x}_einlagen") if y in geschrieben]
        dateien = tx("befunde.trenner").join(p.name for p in pfade)
        if k is not None:
            sk = k.schale
            if sk.flach:                              # Block 146: flach in mm statt Einheiten
                b_, t_ = sk.aussen_mm
                text = tx("einsatz.flach.export", breite=_mm_kurz(b_), tiefe=_mm_kurz(t_),
                          hoehe=_mm_kurz(sk.oberkante_mm), gesamthoehe=_mm_kurz(sk.gesamthoehe_mm),
                          taschen=tx("einsatz.anzahl.taschen", n=len(k.taschen)), dateien=dateien)
            else:
                text = tx("einsatz.export_schreiben.einsatz", breite=sk.breite, tiefe=sk.tiefe, hoehe=sk.hoehe,
                          gesamthoehe=zahl(sk.gesamthoehe_mm),
                          taschen=tx("einsatz.anzahl.taschen", n=len(k.taschen)), dateien=dateien)
            if objekt.zweifarbig and "3mf" in geschrieben:
                from . import netzdatei as nd
                text += tx("einsatz.export_schreiben.zweifarbig", grund=nd.teilname_anzeige(nd.TEIL_GRUND),
                           farbe=nd.teilname_anzeige(nd.TEIL_FARBE))
        elif dateien:
            text = tx("einsatz.export_schreiben.einsatz_exportiert", dateien=dateien)
        else:
            text = tx("einsatz.export_schreiben.nichts_exportiert")
        if self.einsatz.mit_ueberstand:
            text += tx("einsatz.export_schreiben.ueberstand",
                       ueberstand_text=em.ueberstand_text(self.einsatz.ueberstand))
        einlagen_dateien = [geschrieben[y] for y in ("stl_einlagen", "step_einlagen", "3mf_einlagen")
                            if y in geschrieben]
        einlagen_satz = drucken.einlagen_text(einlagen_dateien, n_einlagen) if einlagen_dateien else ""
        slicer = ""
        if "3mf" in geschrieben and wahl.optionen.get("slicer"):
            # Bin, dann Einlagen: je Datei ein Start, sonst lädt der Slicer beide auf eine Platte (S102)
            fuer_slicer = [geschrieben[y] for y in ("3mf", "3mf_einlagen") if y in geschrieben]
            slicer = slicer_text(self.drucker, fuer_slicer, nacheinander=len(fuer_slicer) > 1)
        self._melden(saetze(text, einlagen_satz, step_text, *texte, *druckhinweise,
                            *(k.warnungen if k is not None else []), slicer).strip())
        if set(geschrieben) - {"json"}:                 # Spendenhinweis (Block 138): nur Geschriebenes zählt,
            ged.export_erledigt()                       # „Kopie exportieren“ (nur JSON) nicht
        return pfade

    def _einlagen_step(self, ziel: Path, geschrieben: dict) -> tuple[str, int]:
        """Einlagen und Labels als zweite STEP neben `ziel` (Block 131), aus dem gespeicherten Stand wie die STEP des
        Bins. Trägt den Pfad unter „step_einlagen“ in `geschrieben` ein; liefert einen Satz für die Meldung (oder "")
        und die Zahl der Teile. Ohne Einlagen kein Zugriff auf das B-Rep-Modul (lädt sonst build123d in die
        Oberfläche)."""
        from . import drucken
        if not self._hat_einlagen():
            return "", 0
        try:
            erg = self.einlagen_step_warten(self.einsatz, self.bib, drucken.einlagen_pfad(ziel))
            if erg is None:
                return tx("einsatz.export_schreiben.einlagen_step_uebersprungen"), 0
            pfad, n = erg
        except Exception as fehler:                    # noqa: BLE001 – Geometriekern und Dateisystem
            return tx("einsatz.export_schreiben.einlagen_step_fehler", fehler=fehler), 0
        if pfad is not None:
            geschrieben["step_einlagen"] = pfad
            return "", n
        return tx("einsatz.export_schreiben.einlagen_step_fehlt"), 0

    def _step_exportieren(self, ziel: Path) -> tuple[Path | None, str]:
        """STEP aus dem exakten Modell (Block 84). Fertig: kopieren. Rechnet es noch: warten mit Fortschritt (ohne
        Hintergrund, `brep_dienst.AKTIV` aus, wie früher im eigenen Prozess). Gesperrt: keine STEP, ein Hinweis.
        Liefert den Pfad oder None und einen Satz für die Meldung."""
        einsatz, eintraege = self._schnappschuss()
        schluessel = bdienst.stand_schluessel(einsatz, eintraege)
        self._brep_uhr.stop()
        self.brep.anstossen(einsatz, eintraege, schluessel)
        erg = self.brep.ergebnis(schluessel)
        if erg is None and not bdienst.AKTIV:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                erg = self.brep.jetzt_rechnen(einsatz, eintraege, schluessel)
            finally:
                QApplication.restoreOverrideCursor()
        elif erg is None:
            self.brep.starten()
            erg = self.step_warten(schluessel)
        self._hinweis_zeigen()
        if erg is None:
            return None, tx("einsatz.step_exportieren.step_uebersprungen_exakte_modell")
        if not erg.step_ok:
            return None, erg.hinweis
        try:
            return bdienst.step_mit_stand(erg.step, ziel, schluessel), ""
        except OSError as fehler:
            return None, tx("einsatz.step_exportieren.step_nicht_geschrieben", fehler=fehler)

    def drucken(self):
        """„Drucken …“ (S79): den aktuellen Stand, auch ungespeichert, als 3MF unter Druckauftraege/Schnelldruck
        schreiben und im Slicer öffnen. Liefert das Ergebnis (`drucken.Schnelldruck`) oder None."""
        if self.bib is None:
            self._melden(tx("einsatz.drucken.bibliothek_nicht_geladen"))
            return None
        if self.druck_dienst is None:
            self._melden(tx("einsatz.drucken.drucken_geht_hauptfenster"))
            return None
        from .drucken import Druckteil
        einsatz = Einsatz.aus_json(self.einsatz.nach_json())
        return self.druck_dienst.drucken([Druckteil(self.einsatz.name, einsatz, self.bib)], self)

    def pdf_exportieren(self, ziel: str | Path | None = None) -> Path | None:
        """Draufsicht als PDF im Maßstab 1:1 mit Prüflinealen auf A4-Seiten (S34). Ohne `ziel` öffnet der
        Export-Dialog mit PDF 1:1 als Anfangswahl (Rechtsklick „PDF 1:1 …“). Mit `ziel` ohne Rückfrage zu Befunden:
        Das PDF dient gerade dazu, die Passform vor dem Druck zu prüfen."""
        if ziel is None:                       # ohne Befund-Rückfrage wie vor Block 116, eigener Merker
            pfade = self.exportieren({"pdf"}, befunde_fragen=False, merk_schluessel=EXPORT_MERKER_PDF)
            return next((p for p in pfade if p.name.endswith(".pdf")), None)
        if self.bib is None:
            self._melden(tx("einsatz.pdf_exportieren.bibliothek_nicht_geladen"))
            return None
        ziel = Path(ziel)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ziel.parent.mkdir(parents=True, exist_ok=True)
            text = self._pdf_schreiben(ziel)
        except OSError as fehler:
            self._melden(tx("einsatz.pdf_exportieren.pdf_nicht_geschrieben", fehler=fehler))
            return None
        finally:
            QApplication.restoreOverrideCursor()
        self._melden(text)
        return ziel

    def _pdf_schreiben(self, ziel: Path) -> str:
        """PDF 1:1 an `ziel` schreiben (fertiger Pfad); liefert den Satz für die Meldung. OSError geht durch."""
        from . import einsatz_pdf
        plan = einsatz_pdf.plan(self.einsatz, self.bib)
        seiten = einsatz_pdf.pdf_schreiben(plan, ziel)
        lage = tx("einsatz.pdf.hochkant") if plan.hochkant else tx("einsatz.pdf.quer")
        aufteilung = tx("einsatz.pdf.seiten", n=seiten, lage=lage)
        if seiten > 1:
            aufteilung = tx("einsatz.pdf.mehrere_seiten", seiten=aufteilung, reihen=plan.reihen, spalten=plan.spalten)
        return tx("einsatz.pdf.geschrieben", datei=ziel.name, aufteilung=aufteilung)

    # Dialoge

    def _hoehe_dialog(self, e: Eintrag) -> float | None:
        wert, ok = QInputDialog.getDouble(
            self, tx("einsatz.hoehe_dialog.hoehe_werkzeugs"),
            tx("einsatz.hoehe_dialog.hoch_dicksten_stelle_mm", name=e.name), 15.0, 0.5, 200.0, 1)
        return wert if ok else None

    def _rueckfrage_dialog(self, titel: str, text: str) -> bool:
        antwort = QMessageBox.question(self, titel, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return antwort == QMessageBox.Yes

    def _name_dialog(self, vorschlag: str) -> str | None:
        name, ok = QInputDialog.getText(self, tx("einsatz.name_dialog.einsatz_speichern"),
                                        tx("einsatz.name_dialog.name_einsatzes"), text=vorschlag)
        return name if ok and name.strip() else None

    def _import_dialog(self, ordner: Path) -> Path | None:
        pfad, _ = QFileDialog.getOpenFileName(self, tx("einsatz.import_dialog.einsatz_importieren"), str(ordner),
                                              tx("einsatz.import_dialog.einsatz_json"))
        return Path(pfad) if pfad else None

    def _oeffnen_dialog(self, ordner: Path) -> Path | None:
        pfad, _ = QFileDialog.getOpenFileName(self, tx("einsatz.oeffnen_dialog.einsatz_oeffnen"), str(ordner),
                                              tx("einsatz.oeffnen_dialog.einsatz_json"))
        return Path(pfad) if pfad else None
