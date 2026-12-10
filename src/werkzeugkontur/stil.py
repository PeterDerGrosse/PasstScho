# SPDX-License-Identifier: GPL-3.0-or-later
"""Farben, Schriften und Stylesheet der Oberfläche an einer Stelle (Entwurf docs/ui-entwurf).

Alle Farb- und Schriftwerte stehen als Tokens in FARBEN und SCHRIFT. Das Qt-Stylesheet wird
daraus erzeugt; die Zeichenfarben im Bild (Konturen, Auswahl, Quadrat) holt gui.py über
farbe(). Symbole sind die Strichzeichnungen aus dem Entwurf (24er-Raster, Strichstärke 2).
"""

from __future__ import annotations

import tempfile
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFontDatabase, QGuiApplication, QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Werte mit Deckkraft stehen als #AARRGGBB (Qt-Reihenfolge, nicht CSS!). Der Entwurf schreibt #4cc2ff1f, Qt liest
# das als #1f4cc2ff. Im Stylesheet werden sie über css() zu rgba(...).
# Zwei Sätze (Block 120): DUNKEL wie im Entwurf, HELL nach passtscho-hell.svg. FARBEN ist der wirksame Satz und wird
# beim Umschalten an Ort und Stelle getauscht (modus_setzen), damit jeder Verweis auf das Wörterbuch mitwechselt.
DUNKEL = {
    "hintergrund": "#14161a",
    "bildflaeche": "#0f1114",
    "panel": "#1b1e24",
    "karte": "#23272f",
    "karte_hover": "#2a2f38",
    "rahmen": "#2b3039",
    "rahmen_karte": "#2f343d",
    "rahmen_feld": "#3a404b",
    "rahmen_hell": "#4a515c",     # Rand der Hilfe-Karten und Vorschaurahmen (Entwurf .tip)
    "haken_rahmen": "#6b7280",
    "text": "#e8eaed",
    "text_stark": "#ffffff",      # gewählte Segmente, Listeneinträge
    "text_hell": "#c4cad3",
    "text_gedaempft": "#9aa3af",
    "text_aus": "#6b7280",
    "link": "#9ad7f7",
    "kategorie": "#b9a0f0",       # Kategorie-Kopfzeilen, Kategorie und Hersteller in Listen und Karten (Block 130)
    "akzent": "#4cc2ff",
    "akzent_hover": "#6fd0ff",
    "akzent_text": "#4cc2ff",     # Akzent als Schriftfarbe (Schriftzug „Scho“, „geändert“, Fokus der Checkbox)
    "auf_akzent": "#06202e",
    "nav_an_grund": "#1f4cc2ff",  # aktiver Reiter im Kopf: Akzent 12 % (Entwurf .navon #4cc2ff1f)
    "nav_an_rand": "#554cc2ff",   # Akzent 33 % (#4cc2ff55)
    "nav_an_text": "#7fd3ff",
    "schwebe_grund": "#f21b1e24", # schwebende Leisten: Panel 95 % (#1b1e24f2)
    "hinweis_grund": "#ee1b1e24",
    "schatten": "#aa000000",      # Schatten der Hilfe-Karten (box-shadow 0 16px 40px #000a)
    "kontur": "#ffb020",
    "innenkontur": "#ffd27a",     # Innenkonturen in der Erfassung: helleres Orange
    "verlauf_dunkel": "#0b0c0e",  # dunkles Ende des Helligkeitsverlaufs
    "verlauf_hell": "#e8eaed",    # helles Ende des Helligkeitsverlaufs (bis Block 119: text)
    "radierer": "#a0c8c8c8",      # Radierer-Vorschau in der Erfassung (hellgrau, Deckkraft 160)
    "bezugsstrecke": "#ff5cd6",   # Bezugsstrecke des eigenen Maßstabs (Block 134): Magenta, neben Blau, Grün, Orange
    "werkzeughoehe": "#ff5cd6",   # Werkzeughöhe im Querschnitt (Block 146): Magenta, neben Schnitt (Akzent) und Orange
    "gruppe": "#c38bff",          # Rahmen dauerhafter Gruppen im Einsatz (Block 141): Violett, neben Akzentblau
    "linie": "#a8e600",           # Werkzeuglinie/Linienebene (Block 144): Lime, mit dunklem Saum gezeichnet
    "erfolg": "#3ecf8e",
    "erfolg_hell": "#7fe3b5",     # Abzeichen „neu“
    "ausschnitt": "#22e06b",      # Ausschnittkontur in der Einsatz-Draufsicht: kräftiger als erfolg (Block 111)
    "auf_erfolg": "#06241a",
    "warnung": "#ffb020",
    "fehler": "#ff5c5c",          # Unterschreitungen in der Einsatz-Draufsicht
    "gefahr_rand": "#7a3b3b",     # Löschen: rot umrandet (Entwurf, UI3)
    "gefahr_text": "#ff9a9a",
    "tag_rot_text": "#ff9a9a",    # Schrift des Tag-Chips „nicht mehr verwenden“ (Block 132; fehler hatte nur 3,9 : 1)
    "tag_gruen_text": "#7fe3b5",  # Schrift des Tag-Chips „neu“ (Block 132 Spur C; erfolg über karte_hover nur 4,2 : 1)
    "tag_blau_text": "#9ad7f7",   # Schrift gewöhnlicher Tag-Chips, wie link
    # Hinweis-Kasten im Hilfefenster, etwa „Erfahrungswert“ (Block 137, Mockup .praxis): warmes Gelb
    "kasten": "#2a2416",
    "kasten_rand": "#5c4a1e",
    "kasten_text": "#f2e6c9",
    "kasten_marke": "#ffcf6b",    # fetter Anfang („Erfahrungswert:“)
}

# Heller Satz (Block 120): Grund #f4f2ec und Blau #0b7fb8 aus passtscho-hell.svg. Flächen hell auf warmem Grund,
# Karten weiß, Ränder warmgrau. Das Blau als Fläche mit weißer Schrift ist leicht dunkler (#0a7ab1, 4,7 : 1 statt
# 4,4 : 1), als Schrift dunkler (#0a6a9b). Warnung, Fehler, Erfolg und Konturfarben sind für hellen Grund
# abgedunkelt. Kontraste prüft tests/test_farbmodus.py.
HELL = {
    "hintergrund": "#f4f2ec",
    "bildflaeche": "#e8e5dd",
    "panel": "#fbfaf7",
    "karte": "#ffffff",
    "karte_hover": "#f0eee8",
    "rahmen": "#dcd8ce",
    "rahmen_karte": "#e2ded5",
    "rahmen_feld": "#c6c1b5",
    "rahmen_hell": "#b3ad9f",
    "haken_rahmen": "#7d786d",
    "text": "#1d2126",
    "text_stark": "#0b0d10",
    "text_hell": "#3a4048",
    "text_gedaempft": "#5c636c",
    "text_aus": "#9a9ea5",
    "link": "#0a6593",
    "kategorie": "#6440ad",
    "akzent": "#0a7ab1",
    "akzent_hover": "#0a6a9b",
    "akzent_text": "#0a6a9b",
    "auf_akzent": "#ffffff",
    "nav_an_grund": "#1f0b7fb8",
    "nav_an_rand": "#550b7fb8",
    "nav_an_text": "#085a84",
    "schwebe_grund": "#f2fbfaf7",
    "hinweis_grund": "#eefbfaf7",
    "schatten": "#40000000",
    "kontur": "#c45a00",
    "innenkontur": "#9c6a00",
    "verlauf_dunkel": "#0b0c0e",
    "verlauf_hell": "#ffffff",
    "radierer": "#a0c8c8c8",
    "bezugsstrecke": "#b0189a",
    "werkzeughoehe": "#b0189a",
    "gruppe": "#7a32c4",
    "linie": "#4d7300",
    "erfolg": "#136640",
    "erfolg_hell": "#136640",
    "ausschnitt": "#0f8a3e",
    "auf_erfolg": "#ffffff",
    "warnung": "#8f5400",
    "fehler": "#a81e1e",
    "gefahr_rand": "#d99494",
    "gefahr_text": "#b3261e",
    "tag_rot_text": "#a81e1e",
    "tag_gruen_text": "#0f5a38",  # erfolg #136640 über karte_hover nur 4,2 : 1
    "tag_blau_text": "#085a84",   # link #0a6593 über karte_hover nur 4,4 : 1
    "kasten": "#fff6dc",
    "kasten_rand": "#ecd58a",
    "kasten_text": "#4a3600",
    "kasten_marke": "#6b4a00",
}

FARBEN = dict(DUNKEL)

MODUS_DUNKEL, MODUS_HELL, MODUS_SYSTEM = "dunkel", "hell", "system"
MODI = {MODUS_DUNKEL: "Dunkel", MODUS_HELL: "Hell", MODUS_SYSTEM: "Wie Windows"}
_modus = MODUS_DUNKEL           # gewählt (dunkel, hell, system)
_wirksam = MODUS_DUNKEL         # gerade gezeigt (dunkel, hell)
_stand = 0                      # zählt jeden Wechsel des Satzes; Symbole bauen danach neu


def _system_hell() -> bool:
    """Ob Windows hell eingestellt ist (QStyleHints.colorScheme, ab Qt 6.5). Ohne Anwendung oder unbekannt: dunkel."""
    app = QGuiApplication.instance()
    if app is None:
        return False
    try:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light
    except AttributeError:
        return False


def modus() -> str:
    """Gewählter Farbmodus: dunkel, hell oder system."""
    return _modus


def ist_hell() -> bool:
    """Ob gerade der helle Satz gilt."""
    return _wirksam == MODUS_HELL


def modus_setzen(name: str | None) -> bool:
    """Farbmodus wählen (dunkel, hell, system; Unbekanntes gilt als dunkel) und FARBEN an Ort und Stelle tauschen.
    Gibt an, ob sich der wirksame Satz geändert hat. Stylesheets setzt der Aufrufer neu (Hauptfenster.farbmodus_anwenden).

    Hell setzt auch das Farbschema von Qt (QStyleHints.setColorScheme): Es färbt, was das Stylesheet nicht erfasst
    (Titelleiste unter Windows, Dateidialoge, Teile ohne eigene Regel). Dunkel und „system“ lassen es wie bis Block 119
    bei Windows. Das Signal colorSchemeChanged ist dabei gesperrt: Es meldet nur echte Wechsel in Windows, das Ergebnis
    hängt nicht davon ab, wer zuerst darauf reagiert."""
    global _modus, _wirksam, _stand
    _modus = name if isinstance(name, str) and name in MODI else MODUS_DUNKEL
    _schema_hell(_modus == MODUS_HELL)
    if _modus == MODUS_SYSTEM:
        wirksam = MODUS_HELL if _system_hell() else MODUS_DUNKEL
    else:
        wirksam = _modus
    satz = HELL if wirksam == MODUS_HELL else DUNKEL
    geaendert = FARBEN != satz
    if geaendert:
        FARBEN.clear()
        FARBEN.update(satz)
        _stand += 1
    _wirksam = wirksam
    return geaendert


@contextmanager
def dunkler_satz():
    """Für die Dauer des Blocks gilt der dunkle Satz, danach wieder der vorige. Für Bilder, die als Datei bleiben
    (Vorschau-PNG neben dem Einsatz): Sie sehen unabhängig vom Farbmodus beim Speichern gleich aus. Symbole bauen
    dabei nicht neu, im Block also keine Symbole zeichnen."""
    vorher = dict(FARBEN)
    if vorher == DUNKEL:
        yield
        return
    FARBEN.clear()
    FARBEN.update(DUNKEL)
    try:
        yield
    finally:
        FARBEN.clear()
        FARBEN.update(vorher)


def _schema_hell(hell: bool) -> None:
    """Farbschema von Qt auf hell festlegen oder Windows folgen lassen. Ohne Anwendung oder vor Qt 6.8: nichts."""
    if QGuiApplication.instance() is None:
        return
    hints = QGuiApplication.styleHints()
    gesperrt = hints.blockSignals(True)          # eigener Wechsel, kein Windows-Wechsel (Hauptfenster._windows_farbschema)
    try:
        if hell:
            hints.setColorScheme(Qt.ColorScheme.Light)
        else:
            hints.unsetColorScheme()
    except AttributeError:
        pass
    finally:
        hints.blockSignals(gesperrt)


# Reihenfolge beim Umfärben, wenn ein alter Wert zu mehreren Tokens passt (dunkel: warnung = kontur)
_VORRANG = ("warnung", "fehler", "erfolg", "text_hell", "text_gedaempft", "text", "text_aus", "link", "akzent")


def eintraege_umfaerben(alt: dict[str, str]) -> int:
    """Nach einem Wechsel des Farbmodus: Schriftfarben von Listen-, Baum- und Tabelleneinträgen und die Farbe von
    Schatten, die beim Füllen aus einem Token des alten Satzes (`alt`) gesetzt wurden, auf denselben Token im neuen
    Satz umstellen. So müssen die Ansichten ihre Listen nicht neu füllen. Gibt die Zahl der Änderungen zurück."""
    from PySide6.QtWidgets import (QApplication, QGraphicsDropShadowEffect, QListWidget, QTableWidget,
                                   QTreeWidget, QTreeWidgetItemIterator)
    zuordnung: dict[int, QColor] = {}
    for name in _VORRANG + tuple(n for n in alt if n not in _VORRANG):
        if name in alt and name in FARBEN:
            zuordnung.setdefault(QColor(alt[name]).rgba(), QColor(FARBEN[name]))

    def neu(farbe_alt) -> QColor | None:
        ziel = zuordnung.get(farbe_alt.rgba())
        return ziel if ziel is not None and ziel.rgba() != farbe_alt.rgba() else None

    zahl = 0
    for w in QApplication.allWidgets():
        effekt = w.graphicsEffect()
        if isinstance(effekt, QGraphicsDropShadowEffect) and (c := neu(effekt.color())) is not None:
            effekt.setColor(c)
            zahl += 1
        if isinstance(w, QListWidget):
            eintraege = [(w.item(i), None) for i in range(w.count())]
        elif isinstance(w, QTableWidget):
            eintraege = [(w.item(z, sp), None) for z in range(w.rowCount()) for sp in range(w.columnCount())]
        elif isinstance(w, QTreeWidget):
            eintraege = []
            it = QTreeWidgetItemIterator(w)
            while it.value() is not None:
                eintraege += [(it.value(), sp) for sp in range(w.columnCount())]
                it += 1
        else:
            continue
        for item, spalte in eintraege:
            if item is None:
                continue
            wert = item.data(Qt.ForegroundRole) if spalte is None else item.data(spalte, Qt.ForegroundRole)
            if wert is None:
                continue
            c = neu(wert.color() if hasattr(wert, "color") else QColor(wert))
            if c is None:
                continue
            if spalte is None:
                item.setForeground(c)
            else:
                item.setForeground(spalte, c)
            zahl += 1
    return zahl


def css(name: str) -> str:
    """Token als CSS-Farbe für das Stylesheet: #rrggbb oder rgba(r, g, b, a) bei Werten mit Deckkraft."""
    wert = FARBEN[name]
    if len(wert) == 9:
        c = QColor(wert)
        return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"
    return wert


SCHRIFT = {
    "familie": '"Inter", "Segoe UI", system-ui, sans-serif',
    "normal": 14,
    "klein": 13,
    "mini": 12,          # Mindestgröße laut Auftrag
    "titel": 15,
}

HOEHE_BEDIENELEMENT = 36   # Höhe von Knöpfen und Feldern samt Rand (Entwurf .btn, .inp)
HOEHE_HAUPTAKTION = 44     # blaue Hauptaktion und Löschen im Fuß des Inspektors
HOEHE_AKTIONSLEISTE = 52   # Aktionsleiste unter dem Kopf
HOEHE_KOPF = 56
BREITE_INSPEKTOR = 380

# Inter (SIL Open Font License 1.1, Lizenz in schriften/OFL-Inter.txt) aus dem Release v4.1 von rsms/inter.
# Die Schnitte liegen als statische Dateien bei, damit font-weight 400 bis 800 ohne variable Achsen greift.
SCHRIFT_ORDNER = Path(__file__).with_name("schriften")
INTER_DATEIEN = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf", "Inter-Bold.ttf",
                 "Inter-ExtraBold.ttf")
_geladene_familien: list[str] | None = None


def schriften_laden() -> list[str]:
    """Inter einmal je Prozess in die QFontDatabase der Anwendung laden; Rückgabe: geladene Familien.

    Braucht eine QGuiApplication. Ohne Anwendung oder bei fehlenden Dateien bleibt die Liste leer und das
    Stylesheet fällt auf Segoe UI zurück. stylesheet() ruft das selbst auf, damit Programm und Tests gleich rechnen.
    """
    global _geladene_familien
    if _geladene_familien is not None:
        return _geladene_familien
    if QGuiApplication.instance() is None:
        return []
    familien: list[str] = []
    for name in INTER_DATEIEN:
        pfad = SCHRIFT_ORDNER / name
        kennung = QFontDatabase.addApplicationFont(str(pfad)) if pfad.is_file() else -1
        if kennung >= 0:
            for familie in QFontDatabase.applicationFontFamilies(kennung):
                if familie not in familien:
                    familien.append(familie)
    _geladene_familien = familien
    return familien


def farbe(name: str, alpha: int | None = None) -> QColor:
    """Token als QColor, wahlweise mit Deckkraft 0 bis 255."""
    c = QColor(FARBEN[name])
    if alpha is not None:
        c.setAlpha(alpha)
    return c


# Symbole aus dem Entwurf (alle Seiten in docs/ui-entwurf): nur die Pfade, Rahmen und Strich kommen aus symbol().
# „currentColor“ in einem Pfad wird durch die Strichfarbe ersetzt (Füllung der Griffmulde, des Felds).
SYMBOLE = {
    # Kopf
    "logo": '<path d="M4 18 L9 6 L15 14 L20 5"/>',        # altes Strichlogo; der Kopf zeigt bilder/passtscho.svg
    "rueckgaengig": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
    "wiederholen": '<path d="m15 14 5-5-5-5"/><path d="M20 9H10a6 6 0 0 0 0 12h3"/>',
    # Hilfe (Block 133): Kreis mit Fragezeichen
    "hilfe": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.2a2.6 2.6 0 1 1 3.6 2.4c-.7.3-1.1.9-1.1 1.6v.5"/>'
             '<path d="M12 16.8h.01"/>',
    "einstellungen": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1'
                     'a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0'
                     '-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1'
                     'a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9'
                     'a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1'
                     ' 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0'
                     '-1.5 1z"/>',
    "zahnrad": '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    # Erfassung: Aktionsleiste, Werkzeugleiste, schwebende Leiste, Schritte, Öffnen-Fläche
    "ordner": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "bild": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="11" r="2"/><path d="m21 16-5-5-8 8"/>',
    "zeiger": '<path d="m4 4 7 17 2.5-7.5L21 11z"/>',
    "pinsel": '<path d="m14 4 6 6-9 9H5v-6z"/><path d="m12 6 6 6"/>',
    "messen": '<path d="m3 17 14-14 4 4L7 21z"/><path d="m8 10 2 2M11 7l2 2M5 13l2 2"/>',
    "feinschliff": '<circle cx="5" cy="18" r="2"/><circle cx="19" cy="6" r="2"/><path d="M7 17c6-1 4-9 10-10"/>',
    # Symmetrie (Block 142): gestrichelte Achse, links ein Umriss, rechts sein Spiegelbild
    "querschnitt": '<path d="M4 8l8-4 8 4v8l-8 4-8-4z"/><path d="M12 4v16" stroke-dasharray="2 2"/>',  # Block 146
    "symmetrie": '<path d="M12 2v20" stroke-dasharray="2 2.5"/><path d="M9 5 4 18h5z"/><path d="M15 5l5 13h-5z"/>',
    "auge": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "ki": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/>',
    "haken": '<path d="m5 12 5 5 9-10"/>',
    "pipette": '<path d="m2 22 1-1h3l9-9"/><path d="M3 21v-3l9-9"/><path d="m15 6 3.4-3.4a2.1 2.1 0 1 1 3 3L18 9l.4.4a2.1 2.1 0 1 1-3 3l-3.8-3.8a2.1 2.1 0 1 1 3-3z"/>',
    # Pfeile, allgemeine Aktionen
    "pfeil_rechts": '<path d="m9 6 6 6-6 6"/>',
    "pfeil_links": '<path d="m15 6-6 6 6 6"/>',
    "pfeil_unten": '<path d="m6 9 6 6 6-6"/>',
    "pfeil_oben": '<path d="m6 15 6-6 6 6"/>',
    "drehen": '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
    "export": '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
    # Einsatz: senkrechte Zeichenleiste in der Draufsicht
    "auswahl": '<path d="m4 4 7 17 2.5-7.5L21 11z"/>',
    "griffmulde": '<path d="M3 8h18M3 8v10h18V8"/><path d="M8 8a4 4 0 0 0 8 0" fill="currentColor" fill-opacity=".25"/>',
    "kreis": '<circle cx="12" cy="12" r="8"/>',
    "rechteck": '<rect x="3" y="6" width="18" height="12" rx="1"/>',
    "langloch": '<rect x="2" y="8" width="20" height="8" rx="4"/>',
    "sechskant": '<path d="M12 3l7.8 4.5v9L12 21l-7.8-4.5v-9z"/>',
    "raster": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/>',
    "schnitt": '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M13 3v18" stroke-dasharray="3 3"/>',
    "text": '<path d="M5 6V4h14v2M12 4v16M9 20h6"/>',
    "code": '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/>'
            '<rect x="3" y="14" width="7" height="7"/><path d="M14 14h3v3M21 14v7h-4"/>',
    # Zapfen an der Einlage (Block 131): Einlage im Schnitt mit Stift nach unten
    "zapfen": '<rect x="3" y="6" width="18" height="6" rx="1"/><path d="M9 12v6M15 12v6"/>',
    # Einsatz: Leiste „Raster und Ausrichten“ unter der Draufsicht (Block 128)
    "rast_raster": '<path d="M5 5h.01M12 5h.01M19 5h.01M5 12h.01M12 12h.01M19 12h.01M5 19h.01M12 19h.01M19 19h.01"'
                   ' stroke-width="3"/>',
    "rast_fluchten": '<rect x="8" y="4" width="13" height="6" rx="1"/><rect x="8" y="14" width="8" height="6" rx="1"/>'
                     '<path d="M4 2v20" stroke-dasharray="2 2.5"/>',
    "rast_mitte": '<path d="M12 2v20" stroke-dasharray="2 2.5"/><rect x="5" y="8" width="14" height="8" rx="1"/>',
    "rast_abstaende": '<rect x="2" y="5" width="5" height="10" rx="1"/><rect x="9.5" y="5" width="5" height="10" rx="1"/>'
                      '<rect x="17" y="5" width="5" height="10" rx="1"/><path d="M7 19h2.5M14.5 19h2.5"/>',
    # Schublade: schwebende Planleiste (im Entwurf nur Text; Symbole hier im selben Stil ergänzt)
    "auswaehlen": '<path d="m4 4 7 17 2.5-7.5L21 11z"/>',
    "wand": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16" stroke-width="3"/>',
    "feld": '<rect x="3" y="3" width="18" height="18" rx="2"/>'
            '<rect x="7" y="7" width="10" height="10" rx="1" fill="currentColor" fill-opacity=".3"/>',
    "wand_senkrecht": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M12 4v16"/>',
    "wand_waagrecht": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 12h18"/>',
}


def _svg(name: str, farbe_hex: str, staerke: float = 2.0) -> bytes:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
            f'stroke="{farbe_hex}" stroke-width="{staerke}" stroke-linecap="round" stroke-linejoin="round">'
            f'{SYMBOLE[name].replace("currentColor", farbe_hex)}</svg>').encode("utf-8")


def _pixmap(name: str, farbe_hex: str, groesse: int, staerke: float = 2.0) -> QPixmap:
    faktor = 2                                    # doppelte Auflösung für scharfe Kanten auf HiDPI
    pix = QPixmap(groesse * faktor, groesse * faktor)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(QByteArray(_svg(name, farbe_hex, staerke))).render(p, QRectF(0, 0, pix.width(), pix.height()))
    p.end()
    pix.setDevicePixelRatio(faktor)
    return pix


def _symbol_fest(name: str, farbe_name: str, farbe_an: str | None, groesse: int, staerke: float) -> QIcon:
    """Symbol mit den Farben des gerade wirksamen Satzes (Pixmaps in doppelter Auflösung wie bis Block 119)."""
    icon = QIcon()
    icon.addPixmap(_pixmap(name, FARBEN[farbe_name], groesse, staerke), QIcon.Normal, QIcon.Off)
    icon.addPixmap(_pixmap(name, FARBEN["text_aus"], groesse, staerke), QIcon.Disabled, QIcon.Off)
    if farbe_an is not None:
        icon.addPixmap(_pixmap(name, FARBEN[farbe_an], groesse, staerke), QIcon.Normal, QIcon.On)
    return icon


class _SymbolEngine(QIconEngine):
    """Symbol, das beim Zeichnen die Farben des wirksamen Satzes nimmt (Block 120): Nach einem Wechsel des
    Farbmodus baut es seine Pixmaps einmal neu. Gezeichnet wird über ein QIcon wie bis Block 119, im dunklen Modus
    also Pixel für Pixel gleich."""

    def __init__(self, name: str, farbe_name: str, farbe_an: str | None, groesse: int, staerke: float) -> None:
        super().__init__()
        self._args = (name, farbe_name, farbe_an, groesse, staerke)
        self._icon: QIcon | None = None
        self._icon_stand = -1

    def _aktuell(self) -> QIcon:
        if self._icon is None or self._icon_stand != _stand:
            self._icon = _symbol_fest(*self._args)
            self._icon_stand = _stand
        return self._icon

    def paint(self, painter, rect, mode, state) -> None:
        self._aktuell().paint(painter, rect, Qt.AlignCenter, mode, state)

    def pixmap(self, size, mode, state) -> QPixmap:
        return self._aktuell().pixmap(size, mode, state)

    def scaledPixmap(self, size, mode, state, scale) -> QPixmap:  # noqa: N802
        return self._aktuell().pixmap(size, scale, mode, state)

    def actualSize(self, size, mode, state):  # noqa: N802
        return self._aktuell().actualSize(size, mode, state)

    def availableSizes(self, mode=QIcon.Normal, state=QIcon.Off):  # noqa: N802
        return self._aktuell().availableSizes(mode, state)

    def isNull(self) -> bool:  # noqa: N802
        return False

    def key(self) -> str:
        return "werkzeugkontur_symbol"

    def clone(self) -> QIconEngine:
        return _SymbolEngine(*self._args)


def symbol(name: str, farbe_name: str = "text_hell", farbe_an: str | None = "auf_akzent",
           groesse: int = 20, staerke: float = 2.0) -> QIcon:
    """Symbol in Tokenfarbe; mit farbe_an bekommt der eingerastete Zustand (Akzentfläche) eine eigene Farbe.
    Die Farben gelten beim Zeichnen, ein Wechsel des Farbmodus färbt also auch schon gesetzte Symbole um."""
    if name not in SYMBOLE:
        raise KeyError(name)
    return QIcon(_SymbolEngine(name, farbe_name, farbe_an, groesse, staerke))


def _symbol_datei(name: str, farbe_name: str, staerke: float = 2.0) -> str:
    """Symbol als SVG-Datei für das Stylesheet (Haken der Checkbox, Pfeile der Felder)."""
    ordner = Path(tempfile.gettempdir()) / "werkzeugkontur_symbole"
    ordner.mkdir(exist_ok=True)
    hell = "_hell" if ist_hell() else ""          # eigener Name je Modus: Qt hält Bilder einer URL im Speicher
    pfad = ordner / f"{name}_{farbe_name}{hell}.svg"
    inhalt = _svg(name, FARBEN[farbe_name], staerke)
    if not pfad.exists() or pfad.read_bytes() != inhalt:
        pfad.write_bytes(inhalt)
    return pfad.as_posix()


def stylesheet() -> str:
    """Das zentrale Qt-Stylesheet, vollständig aus den Tokens erzeugt. Hängt an der QApplication (anwenden()),
    damit auch Dialoge und Menüs es bekommen.

    Höhen: min-height zählt in Qt ohne Rand. Knöpfe und Felder haben 1 px Rand, also min-height 34 px für 36 px
    gesamt; mit Fokus 2 px Rand und 32 px, damit nichts springt.
    """
    schriften_laden()
    f = {name: css(name) for name in FARBEN}
    s, h = SCHRIFT, HOEHE_BEDIENELEMENT
    hi, hf = h - 2, h - 4                      # Inhalt bei 1 px bzw. 2 px Rand
    hh = HOEHE_HAUPTAKTION - 2
    haken = _symbol_datei("haken", "auf_akzent", 3.5)
    runter = _symbol_datei("pfeil_unten", "text_hell", 2.4)
    hoch = _symbol_datei("pfeil_oben", "text_hell", 2.4)
    return f"""
* {{ font-family: {s["familie"]}; font-size: {s["normal"]}px; color: {f["text"]}; }}
QMainWindow, QWidget#wurzel {{ background: {f["hintergrund"]}; }}
QToolTip {{ background: {f["karte"]}; color: {f["text"]}; border: 1px solid {f["rahmen_feld"]};
            padding: 6px 8px; font-size: {s["klein"]}px; }}
QMenu {{ background: {f["karte"]}; border: 1px solid {f["rahmen_feld"]}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 6px; color: {f["text"]}; }}
QMenu::item:selected {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; }}
QMenu::item:disabled {{ color: {f["text_aus"]}; }}
QMenu::separator {{ height: 1px; background: {f["rahmen"]}; margin: 4px 8px; }}
QMessageBox, QInputDialog, QProgressDialog {{ background: {f["hintergrund"]}; }}

/* Kopfleiste, Werkzeugleiste, Panel, Statuszeile */
QWidget#kopfleiste {{ background: {f["panel"]}; border-bottom: 1px solid {f["rahmen"]}; }}
QWidget#werkzeugleiste {{ background: {f["panel"]}; border-right: 1px solid {f["rahmen"]}; }}
QWidget#panel {{ background: {f["panel"]}; border-left: 1px solid {f["rahmen"]}; }}
QWidget#panelinhalt {{ background: {f["panel"]}; }}
QWidget#exportleiste {{ background: {f["panel"]}; border-top: 1px solid {f["rahmen"]}; }}
QWidget#trenner {{ background: {f["rahmen"]}; }}
QWidget#trenner_karte {{ background: {f["rahmen_karte"]}; }}
QScrollArea {{ border: none; background: transparent; }}
QSplitter#teiler::handle {{ background: {f["rahmen"]}; }}
QSplitter#teiler::handle:hover, QSplitter#teiler::handle:pressed {{ background: {f["akzent"]}; }}
QStatusBar {{ background: {f["panel"]}; border-top: 1px solid {f["rahmen"]}; min-height: 28px; }}
QStatusBar::item {{ border: none; }}
QLabel#statustext {{ color: {f["text_gedaempft"]}; font-size: {s["mini"]}px; }}
QLabel#logo {{ background: transparent; }}
QLabel#appname {{ font-weight: 600; font-size: {s["titel"]}px; }}
QLabel#marke_passt {{ font-weight: 500; font-size: 17px; color: {f["text"]}; }}
QLabel#marke_scho {{ font-weight: 800; font-size: 17px; color: {f["akzent_text"]}; }}

/* Reiter im Kopf (Entwurf .nav/.navon): Ziffer als eigenes Label links im Polster */
QPushButton[rolle="nav"] {{ min-height: {hi}px; padding: 0 14px 0 30px; border-radius: 8px;
    border: 1px solid transparent; background: transparent; color: {f["text_hell"]}; font-weight: 500; }}
QPushButton[rolle="nav"]:hover {{ background: {f["karte"]}; }}
QPushButton[rolle="nav"]:checked {{ background: {f["nav_an_grund"]}; border: 1px solid {f["nav_an_rand"]};
    color: {f["nav_an_text"]}; font-weight: 600; }}
QLabel#navziffer {{ background: transparent; color: {f["text_gedaempft"]}; font-weight: 500; }}
QLabel#navziffer[an="true"] {{ color: {f["nav_an_text"]}; font-weight: 600; }}

/* Aktionsleiste, Inspektor, Gruppen (Bausteine Block 113) */
QWidget#aktionsleiste {{ background: {f["hintergrund"]}; border-bottom: 1px solid {f["rahmen"]}; }}
QFrame#inspektor {{ background: {f["panel"]}; border: none; border-left: 1px solid {f["rahmen"]}; }}
QWidget#inspektorkopf, QWidget#inspektorinhalt {{ background: {f["panel"]}; }}
QWidget#inspektorfuss {{ background: {f["panel"]}; border-top: 1px solid {f["rahmen"]}; }}
QFrame#gruppe {{ background: transparent; border: none; border-top: 1px solid {f["rahmen"]}; }}
QFrame#gruppe[trennlinie="false"] {{ border-top: none; }}
QFrame#gruppe QLabel {{ background: transparent; }}
QPushButton[rolle="gruppenkopf"] {{ background: transparent; border: none; border-radius: 0; padding: 0;
    min-height: 28px; text-align: left; }}
QLabel#gruppentitel {{ color: {f["text"]}; font-size: {s["normal"]}px; font-weight: 600; }}
QLabel#gruppentitel[rolle="bereich"] {{ color: {f["akzent_text"]}; }}
QLabel#gruppenkurz {{ color: {f["text_gedaempft"]}; font-size: {s["klein"]}px; }}
QLabel#feldlabel {{ color: {f["text_gedaempft"]}; font-size: {s["klein"]}px; }}
QLabel[rolle="sektion"] {{ color: {f["text_gedaempft"]}; font-size: {s["mini"]}px; font-weight: 600;
    letter-spacing: 0.7px; }}
QLabel[rolle="chip"] {{ background: {f["panel"]}; color: {f["link"]}; font-size: {s["mini"]}px; font-weight: 600;
    border-radius: 6px; padding: 0 8px; min-height: 24px; max-height: 24px; }}
QLabel[rolle="chip_neu"] {{ background: {f["panel"]}; color: {f["erfolg_hell"]}; font-size: {s["mini"]}px;
    font-weight: 600; border-radius: 6px; padding: 0 8px; min-height: 24px; max-height: 24px; }}
QFrame#karte {{ background: {f["karte"]}; border: 1px solid {f["rahmen"]}; border-radius: 12px; }}
QFrame#karte QLabel {{ background: transparent; }}
QFrame#zeilenkarte {{ background: {f["karte"]}; border: none; border-radius: 8px; }}
QFrame#zeilenkarte QLabel {{ background: transparent; color: {f["text_hell"]}; font-size: {s["klein"]}px; }}
QFrame#seg {{ background: {f["hintergrund"]}; border: none; border-radius: 10px; }}
QFrame#ablageflaeche {{ background: transparent; border: 2px dashed {f["rahmen_feld"]}; border-radius: 16px; }}
QFrame#ablageflaeche[aktiv="true"] {{ border-color: {f["akzent"]}; background: {f["nav_an_grund"]}; }}
QFrame#ablageflaeche QLabel {{ background: transparent; }}
QWidget#startflaeche {{ background: {f["bildflaeche"]}; }}
QFrame#ablageflaeche QLabel#ablagesymbol {{ background: {f["karte"]}; border-radius: 16px; }}
QWidget#infoleiste {{ background: {f["panel"]}; border-top: 1px solid {f["rahmen"]}; }}
QWidget#rastleiste QComboBox {{ min-height: 24px; max-height: 24px; }}
QWidget#rastleiste QComboBox:focus {{ min-height: 22px; max-height: 22px; }}
/* gesperrte Schalter (Fächer, „Größe automatisch“): Zustand gedämpft statt kräftig blau */
QWidget#rastleiste QToolButton:disabled {{ background: transparent; }}
QWidget#rastleiste QToolButton:checked:disabled {{ background: {f["rahmen"]}; }}
QWidget#infoleiste QLabel {{ color: {f["text_hell"]}; font-size: {s["klein"]}px; }}

/* Texte */
QLabel[rolle="gedaempft"] {{ color: {f["text_gedaempft"]}; font-size: {s["klein"]}px; }}
QLabel[rolle="hell"] {{ color: {f["text_hell"]}; font-size: {s["klein"]}px; }}
QLabel[rolle="wert"] {{ color: {f["text"]}; font-size: {s["klein"]}px; }}
QLabel[rolle="ueberschrift"] {{ color: {f["text_hell"]}; font-size: {s["klein"]}px; font-weight: 600;
                                letter-spacing: 0.5px; }}
QLabel[rolle="warnung"] {{ color: {f["warnung"]}; font-size: {s["klein"]}px; }}
QLabel[rolle="fehler"] {{ color: {f["fehler"]}; font-size: {s["klein"]}px; }}
QLabel[rolle="erfolg"] {{ color: {f["erfolg"]}; font-size: {s["klein"]}px; font-weight: 600; }}
QLabel[rolle="geaendert"] {{ color: {f["akzent_text"]}; font-size: {s["klein"]}px; font-weight: 600; }}
QLabel[rolle="hinweis_neu"] {{ color: {f["akzent_text"]}; font-size: {s["mini"]}px; font-weight: 600; }}
QLabel[rolle="abzeichen"] {{ color: {f["warnung"]}; font-size: {s["klein"]}px; font-weight: 600;
    border: 1px solid {f["warnung"]}; border-radius: 6px; padding: 2px 8px; }}

/* Knöpfe */
QPushButton {{ min-height: {hi}px; padding: 0 14px; border-radius: 8px; border: 1px solid {f["rahmen_feld"]};
               background: {f["karte"]}; color: {f["text"]}; font-weight: 500; }}
QPushButton:hover {{ background: {f["karte_hover"]}; }}
QPushButton:checked {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; border-color: {f["akzent"]};
                       font-weight: 600; }}
QPushButton:disabled {{ color: {f["text_aus"]}; border-color: {f["rahmen"]}; background: transparent; }}
QPushButton[rolle="randlos"] {{ background: transparent; }}
QPushButton[rolle="randlos"]:checked {{ background: {f["akzent"]}; }}   /* sonst dunkle Schrift auf leerem Grund */
QPushButton[rolle="flach"] {{ background: transparent; border: 1px solid transparent; color: {f["text_hell"]}; }}
QPushButton[rolle="flach"]:hover {{ background: {f["karte"]}; }}
QPushButton[rolle="akzent"] {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; border: 2px solid transparent;
                               border-radius: 10px; min-height: 36px; padding: 0 18px; font-weight: 600; }}
QPushButton[rolle="akzent"]:hover {{ background: {f["akzent_hover"]}; }}
QPushButton[rolle="akzent"]:disabled {{ background: {f["rahmen_feld"]}; color: {f["text_gedaempft"]}; }}
QPushButton[rolle="export"] {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; border: 2px solid transparent;
                               border-radius: 10px; min-height: 40px; padding: 0 12px; font-size: {s["titel"]}px;
                               font-weight: 600; }}
QPushButton[rolle="export"]:hover {{ background: {f["akzent_hover"]}; }}
QPushButton[rolle="export"]:disabled {{ background: {f["rahmen_feld"]}; color: {f["text_gedaempft"]}; }}
QPushButton[rolle="chip"] {{ padding: 0 18px; font-weight: 600; background: transparent; color: {f["text_hell"]}; }}
QPushButton[rolle="chip"]:checked {{ background: {f["rahmen_feld"]}; color: {f["text_stark"]}; border: 1px solid {f["akzent"]}; }}
QPushButton[rolle="segment"] {{ min-height: 30px; padding: 0 12px; border: 2px solid transparent; border-radius: 6px;
                                background: transparent;
                                color: {f["text_hell"]}; font-size: {s["klein"]}px; }}
QPushButton[rolle="segment"]:checked {{ background: {f["rahmen_feld"]}; color: {f["text_stark"]}; font-weight: 600; }}
QPushButton[rolle="seg"] {{ min-height: 26px; padding: 0 12px; border: 2px solid transparent; border-radius: 8px;
                            background: transparent;
                            color: {f["text_hell"]}; font-weight: 500; }}
QPushButton[rolle="seg"]:checked {{ background: {f["rahmen_feld"]}; color: {f["text_stark"]}; font-weight: 600; }}
/* Rollen aus dem Entwurf: haupt (.pri, 44 px), gefahr (Löschen rot umrandet), ghost (.ghost) */
QPushButton[rolle="haupt"] {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; border: 1px solid {f["akzent"]};
                              min-height: {hh}px; font-size: {s["titel"]}px; font-weight: 600; }}
QPushButton[rolle="haupt"]:hover {{ background: {f["akzent_hover"]}; border-color: {f["akzent_hover"]}; }}
QPushButton[rolle="haupt"]:disabled {{ background: {f["rahmen_feld"]}; border-color: {f["rahmen_feld"]};
                                       color: {f["text_gedaempft"]}; }}
QPushButton[rolle="gefahr"] {{ background: {f["karte"]}; border: 1px solid {f["gefahr_rand"]}; color: {f["gefahr_text"]}; }}
QPushButton[rolle="gefahr"]:hover {{ background: {f["karte_hover"]}; border-color: {f["fehler"]}; }}
QPushButton[rolle="gefahr"]:disabled {{ background: transparent; border-color: {f["rahmen"]}; color: {f["text_aus"]}; }}
QPushButton[rolle="gefahr"][hoch="true"] {{ min-height: {hh}px; }}
QPushButton[rolle="ghost"] {{ background: transparent; border: 1px solid transparent; color: {f["text_hell"]}; }}
QPushButton[rolle="ghost"]:hover {{ background: {f["karte"]}; color: {f["text"]}; }}
QPushButton[rolle="ghost"]:disabled {{ background: transparent; border-color: transparent; color: {f["text_aus"]}; }}
QPushButton[rolle="ghost"]:checked {{ background: {f["akzent"]}; border-color: {f["akzent"]}; color: {f["auf_akzent"]};
                                     font-weight: 500; }}   /* gleich breit wie ungedrückt (Block 146) */
QPushButton[rolle="link"] {{ background: transparent; border: 2px solid transparent; color: {f["link"]};
                             font-size: {s["klein"]}px; padding: 0 6px 0 0; text-align: left; min-height: 24px; }}
QPushButton[rolle="link"]:hover {{ color: {f["akzent_text"]}; }}
/* aufgeklappt bleibt die Schrift wie zu, sonst wird der Text breiter als der Knopf; der Pfeil zeigt den Zustand */
QPushButton[rolle="link"]:checked {{ background: transparent; border: 2px solid transparent; color: {f["link"]}; font-weight: 500; }}
QPushButton[rolle="link"]:checked:hover {{ color: {f["akzent_text"]}; }}
QPushButton[rolle="kopf"] {{ background: transparent; border: 2px solid transparent; border-radius: 0; text-align: left;
                             padding: 0; min-height: 48px; }}
QPushButton[rolle="karte_klein"] {{ min-height: 32px; font-size: {s["klein"]}px; padding: 0 10px; background: transparent; }}

QToolButton {{ border: 1px solid transparent; border-radius: 8px; background: transparent; color: {f["text_hell"]};
               min-width: {h}px; min-height: {h}px; }}
QToolButton:hover {{ background: {f["karte"]}; }}
QToolButton:checked {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; font-weight: 600; }}
QToolButton:disabled {{ color: {f["text_aus"]}; }}
QToolButton[rolle="werkzeug"] {{ border-radius: 12px; font-size: {s["mini"]}px;
                                 min-width: 54px; max-width: 54px; min-height: 54px; max-height: 54px; }}  /* + 1 px Rand = 56 */
QToolButton[rolle="text"] {{ padding: 0 14px; font-weight: 500; }}
QToolButton[rolle="schwebe"] {{ padding: 0 14px; font-size: {s["klein"]}px; font-weight: 600; }}
QToolButton[rolle="zoom"] {{ color: {f["text"]}; font-size: 20px; }}
QToolButton[rolle="zoomwert"] {{ color: {f["text"]}; font-size: {s["klein"]}px; min-width: 56px; }}
/* Schwebende Leiste (Entwurf .rt, Schublade): Symbol über Text 64 × 52 (Entwurf 56: „Griffmulde“ und
   „Sechskant“ passen in Inter 12 px nicht hinein), oder nur Text 34 hoch */
QToolButton[rolle="leiste"] {{ border: none; border-radius: 10px; font-size: {s["mini"]}px; color: {f["text_hell"]};
    min-width: 64px; max-width: 64px; min-height: 52px; max-height: 52px; padding: 0; }}
QToolButton[rolle="leiste"]:hover {{ background: {f["karte"]}; color: {f["text"]}; }}
QToolButton[rolle="leiste"]:checked {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; font-weight: 600; }}
QToolButton[rolle="leiste"]:focus {{ border: 2px solid {f["akzent"]}; }}
QToolButton[rolle="leiste"][kompakt="true"] {{ min-width: 34px; max-width: 34px; min-height: 34px; max-height: 34px; }}
QToolButton[rolle="leiste_text"] {{ border: 1px solid transparent; border-radius: 8px; padding: 0 14px;
    min-height: 32px; max-height: 32px; color: {f["text_hell"]}; font-weight: 500; }}
QToolButton[rolle="leiste_text"]:hover {{ background: {f["karte"]}; color: {f["text"]}; }}
QToolButton[rolle="leiste_text"]:checked {{ background: {f["akzent"]}; border-color: {f["akzent"]};
    color: {f["auf_akzent"]}; font-weight: 600; }}
QWidget#leistentrenner {{ background: {f["rahmen"]}; }}

/* Fokus sichtbar (nur per Tastatur, Mausklicks nehmen den Fokus nicht) */
QPushButton:focus, QToolButton:focus {{ border: 2px solid {f["akzent"]}; }}
QPushButton:focus {{ min-height: {hf}px; padding: 0 13px; }}
QToolButton:focus {{ min-width: {hi}px; min-height: {hi}px; }}
/* Fokus je Rolle, nach der allgemeinen Regel, damit sie gewinnt: Größe und Textlage bleiben gleich */
QPushButton[rolle="nav"]:focus {{ border: 2px solid {f["akzent"]}; min-height: {hf}px; padding: 0 13px 0 29px; }}
QPushButton[rolle="gruppenkopf"]:focus {{ border: none; background: {f["karte"]}; min-height: 28px; padding: 0; }}
QPushButton[rolle="haupt"]:focus {{ border: 2px solid {f["text_stark"]}; min-height: {hh - 2}px; padding: 0 13px; }}
QPushButton[rolle="gefahr"][hoch="true"]:focus {{ min-height: {hh - 2}px; }}
QPushButton[rolle="akzent"]:focus {{ border: 2px solid {f["text_stark"]}; min-height: 36px; padding: 0 18px; }}
QPushButton[rolle="export"]:focus {{ border: 2px solid {f["text_stark"]}; min-height: 40px; padding: 0 12px; }}
QPushButton[rolle="segment"]:focus {{ border: 2px solid {f["akzent"]}; min-height: 30px; padding: 0 12px; }}
QPushButton[rolle="seg"]:focus {{ border: 2px solid {f["akzent"]}; min-height: 26px; padding: 0 12px; }}
QPushButton[rolle="link"]:focus {{ border: 2px solid {f["akzent"]}; min-height: 24px; padding: 0 6px 0 0; }}
QPushButton[rolle="kopf"]:focus {{ border: 2px solid {f["akzent"]}; min-height: 48px; padding: 0; }}
QPushButton[rolle="chip"]:focus {{ padding: 0 17px; }}
QPushButton[rolle="karte_klein"]:focus {{ min-height: 30px; padding: 0 9px; }}
QToolButton[rolle="text"]:focus, QToolButton[rolle="schwebe"]:focus {{ padding: 0 13px; }}
QToolButton[rolle="leiste_text"]:focus {{ padding: 0 13px; min-height: 32px; }}
QToolButton[rolle="leiste"]:focus {{ min-width: 64px; min-height: 52px; }}
QToolButton[rolle="leiste"][kompakt="true"]:focus {{ min-width: 34px; min-height: 34px; }}
QToolButton[rolle="werkzeug"]:focus {{ min-width: 54px; min-height: 54px; }}
QToolButton[rolle="zoomwert"]:focus {{ min-width: 56px; }}
QComboBox:focus {{ border: 2px solid {f["akzent"]}; min-height: {hf}px; padding: 0 9px; }}
QAbstractSpinBox:focus {{ border: 2px solid {f["akzent"]}; min-height: {hf - 4}px; padding: 0 9px; }}
QCheckBox:focus {{ color: {f["akzent_text"]}; }}
QSlider::handle:horizontal:focus {{ background: {f["text_stark"]}; border: 2px solid {f["akzent"]}; }}

/* Eingabefelder */
QComboBox, QAbstractSpinBox {{ min-height: {hi}px; border-radius: 8px; border: 1px solid {f["rahmen_feld"]};
                               background: {f["panel"]}; padding: 0 10px; color: {f["text"]}; }}
QAbstractSpinBox {{ min-height: {hi - 4}px; }}  /* Qt rechnet beim Drehfeld 4 px dazu: 30 + 4 + Rand = 36 */
QComboBox:disabled, QAbstractSpinBox:disabled {{ color: {f["text_aus"]}; border-color: {f["rahmen"]}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url({runter}); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ background: {f["karte"]}; border: 1px solid {f["rahmen_feld"]};
                               selection-background-color: {f["akzent"]}; selection-color: {f["auf_akzent"]};
                               outline: none; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ border: none; width: 22px; background: transparent; }}
QAbstractSpinBox::up-arrow {{ image: url({hoch}); width: 12px; height: 12px; }}
QAbstractSpinBox::down-arrow {{ image: url({runter}); width: 12px; height: 12px; }}

QLineEdit {{ min-height: {hi}px; border-radius: 8px; border: 1px solid {f["rahmen_feld"]}; background: {f["panel"]};
             padding: 0 10px; color: {f["text"]}; selection-background-color: {f["akzent"]};
             selection-color: {f["auf_akzent"]}; }}
QLineEdit:focus {{ border: 2px solid {f["akzent"]}; min-height: {hf}px; padding: 0 9px; }}
QLineEdit:disabled {{ color: {f["text_aus"]}; border-color: {f["rahmen"]}; }}
QPlainTextEdit {{ border-radius: 8px; border: 1px solid {f["rahmen_feld"]}; background: {f["panel"]}; padding: 4px 6px;
                  color: {f["text"]}; selection-background-color: {f["akzent"]}; selection-color: {f["auf_akzent"]}; }}
QPlainTextEdit:focus {{ border: 2px solid {f["akzent"]}; }}
QPlainTextEdit:disabled {{ color: {f["text_aus"]}; border-color: {f["rahmen"]}; }}

QCheckBox {{ spacing: 8px; color: {f["text_hell"]}; font-size: {s["klein"]}px; min-height: 28px; }}
QCheckBox[rolle="stark"] {{ color: {f["text"]}; font-size: {s["normal"]}px; font-weight: 500; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 2px solid {f["haken_rahmen"]};
                        background: transparent; }}
QCheckBox::indicator:checked {{ background: {f["akzent"]}; border-color: {f["akzent"]}; image: url({haken}); }}
QCheckBox::indicator:disabled {{ border-color: {f["rahmen"]}; }}

QSlider {{ min-height: 24px; }}
QSlider::groove:horizontal {{ height: 4px; background: {f["rahmen_feld"]}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {f["akzent"]}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {f["akzent"]}; width: 16px; height: 16px; margin: -6px 0;
                              border-radius: 8px; }}
QSlider::handle:horizontal:disabled {{ background: {f["text_aus"]}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {f["rahmen_feld"]}; border-radius: 5px; min-height: 32px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {f["rahmen_feld"]}; border-radius: 5px; min-width: 32px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* Akkordeon und Karten */
QFrame#abschnitt {{ background: {f["karte"]}; border: 1px solid {f["rahmen_karte"]}; border-radius: 12px; }}
QFrame#abschnitt QLabel {{ background: transparent; }}
QFrame#erweitert, QFrame#kontrollzeile, QFrame#segmente {{ background: {f["panel"]}; border: none;
                                                            border-radius: 8px; }}
QFrame#warnungen {{ background: {f["karte"]}; border: 1px solid {f["warnung"]}; border-radius: 8px; }}
QLabel#nummer {{ border-radius: 12px; font-size: {s["mini"]}px; font-weight: 700; }}
QLabel#nummer[zustand="offen"] {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; }}
QLabel#nummer[zustand="fertig"] {{ background: {f["erfolg"]}; color: {f["auf_erfolg"]}; }}
QLabel#abschnitttitel {{ font-weight: 600; }}
QListWidget#werkzeugliste {{ background: transparent; border: none; outline: none; }}

/* Arbeitsbereich Bibliothek und Dialoge */
QDialog {{ background: {f["hintergrund"]}; }}
QWidget#bibliothekleiste, QWidget#einsatzleiste {{ background: {f["panel"]}; border-bottom: 1px solid {f["rahmen"]}; }}
QListWidget#bibliotheksliste {{ background: {f["bildflaeche"]}; border: none; outline: none; }}
QWidget#reiterleiste {{ background: {f["hintergrund"]}; border-bottom: 1px solid {f["rahmen"]}; }}
QListWidget#einsatzliste {{ background: {f["bildflaeche"]}; border: none; outline: none; }}
QListWidget#einsatzliste::item {{ padding: 6px; border-radius: 8px; }}
QListWidget#einsatzliste::item:selected {{ background: {f["rahmen_feld"]}; color: {f["text_stark"]}; }}
QListWidget#einsatzwerkzeuge, QListWidget#einsatzfundorte, QListWidget#verwendetin,
QListWidget#schubladeninhalt {{ background: {f["panel"]};
                                border: 1px solid {f["rahmen_feld"]}; border-radius: 8px; outline: none; padding: 4px; }}
QListWidget#einsatzwerkzeuge::item, QListWidget#einsatzfundorte::item, QListWidget#verwendetin::item,
QListWidget#schubladeninhalt::item {{
                                min-height: 26px; padding: 0 6px; border-radius: 6px; }}
QListWidget#einsatzwerkzeuge::item:hover, QListWidget#einsatzfundorte::item:hover,
QListWidget#verwendetin::item:hover, QListWidget#schubladeninhalt::item:hover {{ background: {f["rahmen_feld"]}; }}
QListWidget#kategorienliste, QListWidget#druckerliste {{ background: {f["panel"]}; border: 1px solid {f["rahmen_feld"]}; border-radius: 8px;
                               outline: none; padding: 4px; }}
QListWidget#kategorienliste::item, QListWidget#druckerliste::item {{ min-height: 30px; padding: 0 8px; border-radius: 6px; }}
QListWidget#kategorienliste::item:selected, QListWidget#druckerliste::item:selected {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; }}
QTableWidget#katalogtabelle, QTableWidget#einsatztabelle {{ background: {f["panel"]}; border: 1px solid {f["rahmen_feld"]}; border-radius: 8px;
                                outline: none; selection-background-color: {f["akzent"]};
                                selection-color: {f["auf_akzent"]}; }}
QTableWidget#katalogtabelle::item, QTableWidget#einsatztabelle::item {{ padding: 0 8px; min-height: 30px; }}
QHeaderView::section {{ background: {f["karte"]}; color: {f["text_hell"]}; border: none;
                        border-bottom: 1px solid {f["rahmen"]}; padding: 6px 8px; font-weight: 600;
                        font-size: {s["klein"]}px; }}
QTableCornerButton::section {{ background: {f["karte"]}; border: none; }}
QFrame#bereichwahl {{ background: {f["hintergrund"]}; border: 1px solid {f["rahmen"]}; border-radius: 10px; }}
QWidget#bibliotheksflaeche, QWidget#einsatzflaeche {{ background: {f["bildflaeche"]}; }}
QWidget#vorrat {{ background: {f["panel"]}; border-right: 1px solid {f["rahmen"]}; }}
QListWidget#vorratliste {{ background: transparent; border: none; outline: none; }}
QListWidget#vorratliste::item {{ min-height: 30px; padding: 0 6px; border-radius: 6px; }}
QListWidget#vorratliste::item:selected {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; }}
QTreeWidget#schubladenbaum {{ background: {f["bildflaeche"]}; border: none; outline: none; }}
QTreeWidget#schubladenbaum::item {{ min-height: 28px; padding: 0 4px; border-radius: 6px; }}
QTreeWidget#schubladenbaum::item:selected {{ background: {f["rahmen_feld"]}; color: {f["text_stark"]}; }}
QTreeWidget#standliste {{ background: {f["bildflaeche"]}; border: 1px solid {f["rahmen"]}; border-radius: 8px;
                          outline: none; padding: 4px; }}
QTreeWidget#standliste::item {{ min-height: 22px; padding: 0 4px; }}
QLabel#bildfeld {{ background: {f["bildflaeche"]}; border: 1px solid {f["rahmen_karte"]}; border-radius: 8px; }}
QLabel#leerhinweis {{ color: {f["text_gedaempft"]}; font-size: {s["normal"]}px; }}

/* Schwebende Leisten über dem Bild */
QFrame#schwebeleiste {{ background: {f["schwebe_grund"]}; border: 1px solid {f["rahmen"]}; border-radius: 12px; }}
QFrame#schwebeleiste[ausrichtung="senkrecht"] {{ border-radius: 14px; }}
QFrame#hinweis {{ background: {f["hinweis_grund"]}; border: 1px solid {f["rahmen"]}; border-radius: 10px; }}
QFrame#hinweis QLabel, QFrame#schwebeleiste QLabel {{ background: transparent; }}
/* 2D-Fenster „Querschnitt“ der 3D-Vorschau (Block 146) */
QFrame#querschnittfenster {{ background: {f["panel"]}; border: 1px solid {f["rahmen_hell"]}; border-radius: 12px; }}
QWidget#querschnittkopf {{ background: transparent; border-bottom: 1px solid {f["rahmen"]};
                          font-weight: 600; }}
QWidget#querschnittkopf QLabel {{ background: transparent; font-weight: 600; }}
QWidget#querschnittkopf QLabel[rolle="hell"] {{ font-weight: 400; }}
QWidget#querschnittfuss {{ background: transparent; border-top: 1px solid {f["rahmen"]}; }}
QWidget#querschnittfuss QLabel {{ background: transparent; }}
QGraphicsView {{ background: {f["bildflaeche"]}; border: none; }}
"""


def stylesheet_anwendung() -> str:
    """Kleines Stylesheet für die QApplication: nur, was Fenster ohne Eltern brauchen (Menüs, Tooltips, Rückfragen,
    Dialoge ohne Elternfenster). Das volle Stylesheet hängt am Hauptfenster; an der Anwendung würde es jeden
    Fensteraufbau rund dreimal so langsam machen (Review Block 113)."""
    schriften_laden()
    f = {name: css(name) for name in FARBEN}
    s, hi = SCHRIFT, HOEHE_BEDIENELEMENT - 2
    return f"""
QToolTip {{ font-family: {s["familie"]}; background: {f["karte"]}; color: {f["text"]};
            border: 1px solid {f["rahmen_feld"]}; padding: 6px 8px; font-size: {s["klein"]}px; }}
QMenu {{ font-family: {s["familie"]}; font-size: {s["normal"]}px; background: {f["karte"]};
         border: 1px solid {f["rahmen_feld"]}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 6px; color: {f["text"]}; }}
QMenu::item:selected {{ background: {f["akzent"]}; color: {f["auf_akzent"]}; }}
QMenu::item:disabled {{ color: {f["text_aus"]}; }}
QMenu::separator {{ height: 1px; background: {f["rahmen"]}; margin: 4px 8px; }}
QDialog, QMessageBox, QInputDialog, QProgressDialog {{ background: {f["hintergrund"]}; }}
QDialog QLabel, QDialog QCheckBox {{ font-family: {s["familie"]}; font-size: {s["normal"]}px; color: {f["text"]}; }}
QDialog QPushButton {{ font-family: {s["familie"]}; font-size: {s["normal"]}px; min-height: {hi}px; padding: 0 14px;
    border-radius: 8px; border: 1px solid {f["rahmen_feld"]}; background: {f["karte"]}; color: {f["text"]}; }}
QDialog QPushButton:hover {{ background: {f["karte_hover"]}; }}
QDialog QPushButton:focus {{ border: 2px solid {f["akzent"]}; min-height: {hi - 2}px; padding: 0 13px; }}
QDialog QLineEdit, QDialog QComboBox {{ font-family: {s["familie"]}; font-size: {s["normal"]}px; min-height: {hi}px;
    border-radius: 8px; border: 1px solid {f["rahmen_feld"]}; background: {f["panel"]}; color: {f["text"]};
    padding: 0 10px; }}
"""


def anwenden(app: QGuiApplication | None = None) -> None:
    """Schrift laden und das kleine Stylesheet an die QApplication hängen (Menüs, Tooltips, Rückfragen und Dialoge
    ohne Elternfenster). Das volle Stylesheet setzt das Hauptfenster selbst (setStyleSheet(stylesheet())); Dialoge
    mit Elternfenster erben es von dort. Gesetzt wird nur, wenn sich der Text ändert."""
    app = app or QGuiApplication.instance()
    if app is None or not hasattr(app, "setStyleSheet"):
        return
    schriften_laden()
    text = stylesheet_anwendung()
    if app.styleSheet() != text:
        app.setStyleSheet(text)


BILDER_ORDNER = Path(__file__).with_name("bilder")


def logo_pixmap(groesse: int = 28, hell: bool | None = None) -> QPixmap:
    """Logo PasstScho (bilder/passtscho.svg, hell: passtscho-hell.svg) in doppelter Auflösung; ohne Angabe passend
    zum Farbmodus. Fehlt die Datei, kommt ein leeres Bild zurück, das Programm läuft weiter."""
    if hell is None:
        hell = ist_hell()
    faktor = 2
    pix = QPixmap(groesse * faktor, groesse * faktor)
    pix.fill(Qt.transparent)
    datei = BILDER_ORDNER / ("passtscho-hell.svg" if hell else "passtscho.svg")
    renderer = QSvgRenderer(str(datei)) if datei.is_file() else None
    if renderer is not None and renderer.isValid():
        p = QPainter(pix)
        renderer.render(p, QRectF(0, 0, pix.width(), pix.height()))
        p.end()
    pix.setDevicePixelRatio(faktor)
    return pix
