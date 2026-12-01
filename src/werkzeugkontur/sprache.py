# SPDX-License-Identifier: GPL-3.0-or-later
"""Sprachen der Oberfläche (Block 123, Lastenheft UI13): Texttabelle, Sprachwahl, Zahlenformat.

Mechanismus: eine eigene Texttabelle statt Qt-`tr()` (Begründung in AUFGABEN.md, Block 123). Die Texte stehen in
TOML-Dateien unter `sprachen/<code>/<bereich>.toml`, je Sprache ein Ordner, je Bereich eine Datei. Ein Schlüssel ist
`<bereich>.<pfad>`, also der Dateiname ohne Endung und der Pfad der Tabelle darin, z. B. `hilfekarten.offset.titel`.
Deutsch (`de`) ist die Quelle und immer vollständig. Fehlt ein Schlüssel in einer anderen Sprache, kommt der deutsche
Text, fehlt er auch dort, der Schlüssel selbst (der Test `test_sprache.py` fängt beides).

Ein Eintrag ist ein Text oder eine Tabelle mit Mehrzahlformen nach CLDR (`one`, `other`). Welche Form gilt, bestimmt
der Platzhalter `n` (`tx(schluessel, n=3)`). Französisch zählt 0 und 1 als Einzahl, Chinesisch kennt nur `other`.
Platzhalter sind benannt (`{name}`), ohne Formatangabe; Zahlen mit Nachkommastellen kommen fertig aus `zahl()`.

Die Sprache gilt für den ganzen Prozess und wird einmal beim Start bestimmt (`beim_start`):
Umgebungsvariable `PASSTSCHO_SPRACHE` (Tests, Prüfbilder je Sprache), sonst die Wahl in den Einstellungen
(Schlüssel `sprache`), sonst die Anzeigesprache von Windows, sonst Englisch. Umschalten wirkt erst nach einem
Neustart (`waehlen` meldet, ob einer nötig ist). Texte deshalb immer beim Aufbau holen, nie als Konstante auf
Modulebene: Module werden vor `beim_start` importiert.

Das Modul braucht kein Qt; nur `qt_anwenden` lädt PySide6 (Zahlenformat der Eingabefelder, Qt-eigene Texte,
Ausweichschrift für Chinesisch). Dateiinhalte (JSON, DXF, SVG, 3MF) und Kennungen bleiben sprachunabhängig.
"""

from __future__ import annotations

import logging
import os
import re
import string
import sys
import tomllib
from contextlib import contextmanager
from pathlib import Path

log = logging.getLogger(__name__)

SPRACHEN: dict[str, str] = {        # Code: Name in der eigenen Sprache (so steht er in der Auswahl)
    "de": "Deutsch",
    "en": "English",
    "fr": "Français",
    "es": "Español",
    "zh": "中文",
}
QUELLE = "de"
RUECKFALL = "en"                    # ohne Wahl und ohne passende Windows-Sprache
UMGEBUNG = "PASSTSCHO_SPRACHE"
SCHLUESSEL_EINSTELLUNG = "sprache"  # in einstellungen.json; fehlt oder leer: automatisch
ORDNER = Path(__file__).with_name("sprachen")

DEZIMALZEICHEN = {"de": ",", "en": ".", "fr": ",", "es": ",", "zh": "."}
QT_LOCALE = {"de": "de_DE", "en": "en_US", "fr": "fr_FR", "es": "es_ES", "zh": "zh_CN"}
QT_UEBERSETZUNG = {"de": "qtbase_de", "en": "qtbase_en", "fr": "qtbase_fr", "es": "qtbase_es", "zh": "qtbase_zh_CN"}
# Ausweichschriften für chinesische Zeichen (Inter hat keine). Microsoft YaHei liegt jedem Windows 10/11 bei;
# Noto Sans SC nur, falls sie installiert ist (mitgeliefert wird sie nicht, Block 123)
SCHRIFTEN_ZH = ("Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans SC", "SimSun")
FAMILIEN_MIT_AUSWEICHE = ("Inter", "Segoe UI")
MEHRZAHLFORMEN = ("zero", "one", "two", "few", "many", "other")
# Hauptsprache einer Windows-LANGID; Chinesisch traditionell (Taiwan, Hongkong) zählt vorerst als zh
WINDOWS_HAUPTSPRACHE = {0x07: "de", 0x09: "en", 0x0C: "fr", 0x0A: "es", 0x04: "zh"}

_aktiv = QUELLE
_dezimal_vorgabe: str | None = None     # nur während `dezimalzeichen_fuer`
_tabellen: dict[str, dict[str, str | dict[str, str]]] = {}
_gemeldet: set[tuple[str, str]] = set()
_neu_geladen = 0                    # Zähler für `stand`
_qt_angewendet: tuple[str, int] | None = None     # (Sprache, id der QCoreApplication)
_qt_uebersetzer = None


# Texttabelle

def _flach(tabelle: dict, vorne: str, ziel: dict) -> None:
    for name, wert in tabelle.items():
        schluessel = f"{vorne}.{name}"
        if isinstance(wert, dict) and not ist_mehrzahl(wert):
            _flach(wert, schluessel, ziel)
        else:
            ziel[schluessel] = wert


def ist_mehrzahl(wert) -> bool:
    """Tabelle mit Mehrzahlformen (nur CLDR-Namen, `other` dabei) statt einer Gruppe von Schlüsseln."""
    return isinstance(wert, dict) and "other" in wert and all(k in MEHRZAHLFORMEN for k in wert)


def tabelle_laden(code: str, ordner: Path | None = None) -> dict[str, str | dict[str, str]]:
    """Alle Texte einer Sprache als {Schlüssel: Text oder Mehrzahlformen}; ohne Ordner leer. Eine Datei, die sich
    nicht lesen lässt (Syntaxfehler, kein UTF-8), fehlt mit Warnung im Protokoll; ihre Texte kommen dann deutsch.
    Ein BOM am Anfang (Windows-Editoren) stört nicht."""
    ziel: dict[str, str | dict[str, str]] = {}
    basis = (ordner or ORDNER) / code
    for datei in sorted(basis.glob("*.toml")):
        try:
            daten = tomllib.loads(datei.read_bytes().decode("utf-8-sig"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as fehler:
            log.warning("Texttabelle %s nicht lesbar: %s", datei, fehler)
            continue
        _flach(daten, datei.stem, ziel)
    return ziel


def tabelle(code: str) -> dict[str, str | dict[str, str]]:
    """Texttabelle einer Sprache, einmal je Prozess gelesen."""
    if code not in _tabellen:
        _tabellen[code] = tabelle_laden(code)
    return _tabellen[code]


def neu_laden() -> None:
    """Zwischenspeicher leeren (Tests, die Dateien ändern)."""
    global _neu_geladen
    _tabellen.clear()
    _gemeldet.clear()
    _neu_geladen += 1


def stand() -> tuple:
    """Schlüssel für Zwischenspeicher fertiger Texte: aktive Sprache und Stand ihrer Tabelle. Ändert sich bei
    `setzen`, `neu_laden` und wenn ein Test eine Tabelle austauscht."""
    return _aktiv, _neu_geladen, id(tabelle(_aktiv))


def mehrzahlform(code: str, n) -> str:
    """CLDR-Kategorie für die Anzahl `n` (nur ganze Zahlen kommen vor)."""
    try:
        zahl_ = abs(float(n))
    except (TypeError, ValueError):
        return "other"
    if code == "zh":
        return "other"
    if code == "fr":
        return "one" if zahl_ < 2 and zahl_ == int(zahl_) else "other"
    return "one" if zahl_ == 1 else "other"


def _leer(wert) -> bool:
    """Leerer Text (oder Mehrzahl ohne `other`) gilt als fehlend."""
    if isinstance(wert, dict):
        wert = wert.get("other")
    return not isinstance(wert, str) or not wert.strip()


def _eintrag(schluessel: str) -> tuple[str, str | dict[str, str] | None]:
    for code in (_aktiv, QUELLE):
        wert = tabelle(code).get(schluessel)
        if wert is not None and not _leer(wert):
            return code, wert
    return QUELLE, None


def _einmal_warnen(art: str, schluessel: str, text: str, *argumente) -> None:
    if (art, schluessel, _aktiv) not in _gemeldet:
        _gemeldet.add((art, schluessel, _aktiv))
        log.warning(text, *argumente)


class _Formatierer(string.Formatter):
    """str.format mit benannten Platzhaltern; ein fehlender Wert bleibt als {name} stehen statt abzubrechen."""

    schluessel = ""                     # für die Warnung: welcher Text gerade formatiert wird

    def get_value(self, key, args, kwargs):  # noqa: D102
        if isinstance(key, str):
            if key in kwargs:
                return kwargs[key]
            _einmal_warnen(f"platzhalter:{key}", self.schluessel, "Platzhalter {%s} ohne Wert in %s", key,
                           self.schluessel)
            return "{" + key + "}"
        return super().get_value(key, args, kwargs)


_FORMAT = _Formatierer()


def tx(schluessel: str, **werte) -> str:
    """Text zum Schlüssel in der aktiven Sprache, Platzhalter ersetzt. Mehrzahl über `n`."""
    code, wert = _eintrag(schluessel)
    if wert is None:
        _einmal_warnen("fehlt", schluessel, "Text fehlt: %s", schluessel)
        return schluessel
    if isinstance(wert, dict):
        form = wert.get(mehrzahlform(code, werte.get("n")))
        wert = form if isinstance(form, str) and form.strip() else wert["other"]
    if "{" not in wert and "}" not in wert:
        return wert
    _FORMAT.schluessel = schluessel
    try:
        return _FORMAT.vformat(wert, (), werte)
    except (ValueError, IndexError, KeyError, AttributeError, TypeError) as fehler:
        # verirrte Klammer, {} oder {0}, {n.x}: lieber den Rohtext zeigen als abstürzen
        _einmal_warnen("format", schluessel, "Text %s nicht formatierbar (%s): %r", schluessel, fehler, wert)
        return wert


_PLATZHALTER = re.compile(r"(?<!\{)\{([^{}]*)\}(?!\})")


def platzhalter(text: str) -> set[str]:
    """Namen der Platzhalter in einem Text (doppelte Klammern zählen nicht)."""
    return set(_PLATZHALTER.findall(text))


# Sprachwahl

def aktiv() -> str:
    return _aktiv


def setzen(code: str) -> str:
    """Aktive Sprache festlegen (unbekannte Codes: Rückfall Englisch); Rückgabe: der gültige Code."""
    global _aktiv
    _aktiv = code if code in SPRACHEN else RUECKFALL
    return _aktiv


def _code(roh) -> str | None:
    """`de_DE`, `de-AT`, `zh-Hans`, `ZH` … auf einen unserer Codes; sonst None."""
    if not roh:
        return None
    kurz = re.split(r"[-_.@]", str(roh).strip().lower())[0]
    return kurz if kurz in SPRACHEN else None


def windows_sprache() -> str | None:
    """Anzeigesprache von Windows (nicht das Regionsformat), als unser Code; sonst None."""
    if sys.platform == "win32":
        try:
            import ctypes
            kennung = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            # Hauptsprache aus der LANGID (untere 10 Bit): deckt alle Varianten ab (de-AT, es-419, zh-TW …)
            return WINDOWS_HAUPTSPRACHE.get(kennung & 0x3FF)
        except Exception:  # noqa: BLE001 - ohne Windows-API wie andere Systeme
            pass
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        code = _code(os.environ.get(name))
        if code:
            return code
    return None


def gewaehlt(extra: dict) -> str:
    """Gespeicherte Wahl: ein Code oder "" für automatisch."""
    return _code(extra.get(SCHLUESSEL_EINSTELLUNG)) or ""


def verfuegbar(code: str) -> bool:
    """Sprache wählbar: Deutsch immer, sonst nur mit nicht leerer Texttabelle. Bis die Übersetzungen da sind (Stufe 2),
    gäbe eine leere Sprache deutsche Texte mit fremden Qt-Knöpfen und fremdem Zahlenformat (aus 1,5 würde 15)."""
    return code == QUELLE or (code in SPRACHEN and bool(tabelle(code)))


def bestimmen(extra: dict | None = None) -> str:
    """Sprache für diesen Start: Umgebungsvariable, Einstellung, Windows, Englisch. Ist die so gefundene Sprache noch
    nicht übersetzt (`verfuegbar`), gilt Deutsch."""
    code = _code(os.environ.get(UMGEBUNG)) or gewaehlt(extra or {}) or windows_sprache() or RUECKFALL
    return code if verfuegbar(code) else QUELLE


def waehlen(extra: dict, code: str) -> bool:
    """Wahl in die Einstellungen schreiben ("" oder None: automatisch). Rückgabe: Neustart nötig, weil die neue Wahl
    eine andere Sprache ergibt als die laufende. Speichern muss der Aufrufer (`einstellungen_speichern`)."""
    code = _code(code) or ""
    if code:
        extra[SCHLUESSEL_EINSTELLUNG] = code
    else:
        extra.pop(SCHLUESSEL_EINSTELLUNG, None)
    return bestimmen(extra) != _aktiv


def auswahl() -> list[tuple[str, str]]:
    """Einträge für die Auswahl in den Optionen: ("", „Wie Windows“) und je wählbare Sprache (Code, eigener Name)."""
    return [("", tx("allgemein.sprache.automatisch")), *((c, n) for c, n in SPRACHEN.items() if verfuegbar(c))]


def beim_start(extra: dict | None = None, app=None) -> str:
    """Sprache bestimmen und setzen, bei laufender QApplication auch für Qt. Einmal vor dem Fensteraufbau."""
    code = setzen(bestimmen(extra))
    qt_anwenden(app)
    return code


# Zahlen

def dezimalzeichen(code: str | None = None) -> str:
    if code is None and _dezimal_vorgabe:
        return _dezimal_vorgabe
    return DEZIMALZEICHEN.get(code or _aktiv, ".")


def datum_zeit_werte(zeit) -> dict[str, str]:
    """Teile eines Zeitpunkts für Texte mit {tag}, {monat}, {jahr}, {stunde}, {minute} (zweistellig, Jahr
    vierstellig). Statt strftime-Mustern aus der Tabelle, die Übersetzer nicht prüfen können."""
    return {"tag": f"{zeit.day:02d}", "monat": f"{zeit.month:02d}", "jahr": f"{zeit.year:04d}",
            "stunde": f"{zeit.hour:02d}", "minute": f"{zeit.minute:02d}"}


@contextmanager
def dezimalzeichen_fuer(zeichen: str):
    """Solange der Block läuft, liefern `dezimalzeichen()` und `zahl` dieses Zeichen statt dem der Sprache. Für
    CSV-Dateien, deren Zahlen zur Windows-Region passen sollen (`anzeigetexte.csv_format`)."""
    global _dezimal_vorgabe
    vorher, _dezimal_vorgabe = _dezimal_vorgabe, zeichen
    try:
        yield
    finally:
        _dezimal_vorgabe = vorher


def zahl(wert, stellen: int = 1, kuerzen: bool = False) -> str:
    """Zahl für die Anzeige mit `stellen` Nachkommastellen und dem Dezimalzeichen der Sprache; `kuerzen` lässt
    Nullen am Ende weg (2,50 → 2,5; 3,0 → 3). Nie für Dateiinhalte."""
    text = f"{float(wert):.{max(0, int(stellen))}f}"
    if kuerzen and "." in text:
        text = text.rstrip("0").rstrip(".")
    if re.fullmatch(r"-0(\.0+)?", text):
        text = text[1:]
    return text.replace(".", dezimalzeichen())


# Qt

def ausweichschriften(code: str | None = None) -> tuple[str, ...]:
    """Schriften, die Qt nach Inter fragen soll (nur Chinesisch braucht welche)."""
    return SCHRIFTEN_ZH if (code or _aktiv) == "zh" else ()


def schrift_ausweiche_setzen(code: str | None = None) -> None:
    """Ausweichschriften für Inter und Segoe UI eintragen (QFont.insertSubstitutions, gilt auch für QPainter und
    QPdfWriter) bzw. für Sprachen ohne Bedarf entfernen. Deutsch zeichnet so genau wie vorher.

    Ohne Eintrag nimmt Qt unter Windows für chinesische Zeichen SimSun und teils MS UI Gothic (japanische Formen).
    Kennt die Schriftdatenbank YaHei nicht (offscreen liest keine .ttc aus dem Fonts-Ordner), wird sie aus
    `%WINDIR%\\Fonts` nachgeladen, damit Prüfbilder und Breitentest wie im Programm rechnen."""
    from PySide6.QtGui import QFont, QFontDatabase
    schriften = list(ausweichschriften(code))
    if schriften and SCHRIFTEN_ZH[0] not in QFontDatabase.families():
        fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        for datei in ("msyh.ttc", "msyhbd.ttc"):
            if (fonts / datei).is_file():
                QFontDatabase.addApplicationFont(str(fonts / datei))
    for familie in FAMILIEN_MIT_AUSWEICHE:
        QFont.removeSubstitutions(familie)
        if schriften:
            QFont.insertSubstitutions(familie, schriften)


def qt_anwenden(app=None) -> None:
    """Zahlenformat der Eingabefelder (QLocale), Qt-eigene Texte (qtbase-Übersetzung aus PySide6) und
    Ausweichschrift für die aktive Sprache. Ohne QCoreApplication nur das Zahlenformat."""
    global _qt_angewendet, _qt_uebersetzer
    from PySide6.QtCore import QCoreApplication, QLocale
    QLocale.setDefault(qt_locale())
    app = app or QCoreApplication.instance()
    if app is None or _qt_angewendet == (_aktiv, id(app)):
        return
    if _qt_uebersetzer is not None:
        try:
            app.removeTranslator(_qt_uebersetzer)
        except RuntimeError:                 # Übersetzer gehörte einer früheren QApplication
            pass
        _qt_uebersetzer = None
    uebersetzer = qt_uebersetzer_laden(app)
    if uebersetzer is not None:
        app.installTranslator(uebersetzer)
        _qt_uebersetzer = uebersetzer
    schrift_ausweiche_setzen()
    _qt_angewendet = (_aktiv, id(app))


def qt_locale():
    """QLocale der aktiven Sprache. Das Systemformat gilt, wenn es dieselbe Sprache und dasselbe Dezimalzeichen hat
    (de_AT ja, de_CH mit Punkt nein), damit Eingabefelder und `zahl()` gleich schreiben."""
    from PySide6.QtCore import QLocale
    system = QLocale.system()
    if _code(system.name()) == _aktiv and system.decimalPoint() == dezimalzeichen():
        return system
    return QLocale(QT_LOCALE[_aktiv])


def qt_uebersetzer_laden(app):
    """`qtbase_<code>.qm` aus dem Übersetzungsordner von Qt, sonst aus `PySide6/translations` (so in der exe).
    Scheitert beides: Warnung im Protokoll und None, Qt-eigene Texte bleiben dann englisch."""
    import PySide6
    from PySide6.QtCore import QLibraryInfo, QTranslator
    name = QT_UEBERSETZUNG[_aktiv]
    uebersetzer = QTranslator(app)
    ordner = (QLibraryInfo.path(QLibraryInfo.TranslationsPath), str(Path(PySide6.__file__).parent / "translations"))
    for o in ordner:
        if uebersetzer.load(name, o):
            return uebersetzer
    log.warning("Qt-Übersetzung %s nicht gefunden in %s (Qt-eigene Texte bleiben englisch)", name, ordner)
    return None
