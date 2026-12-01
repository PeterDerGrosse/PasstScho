# SPDX-License-Identifier: GPL-3.0-or-later
"""Inhalt der Bedienhilfe (Block 133, Lastenheft S103), ohne Qt.

Quellen sind Markdown-Dateien unter `hilfe/<sprache>/<kapitel>.md`, eine je Kapitel und Sprache, mit festen Namen
(`KAPITEL`, Reihenfolge = Inhaltsverzeichnis). Die erste Zeile ist `# Titel`. Fehlt ein Kapitel in einer Sprache, gilt
die deutsche Fassung (`quelle` meldet das, das Fenster zeigt einen Hinweis).

Erweiterungen des Markdowns (Schnittstelle der Spuren A, B, C):
- Anker an einer Überschrift: `## Spiel {#spiel}` (Kleinbuchstaben, Ziffern, `_`). Für jede Hilfe-Karte ist der Anker
  der Kartenschlüssel.
- Kartentext-Einschub: eigene Zeile `{{karte:<key>}}`, beim Anzeigen Titel und Satz der Karte aus der Sprachdatei.
- Bild: `![Text](bild:<name>)`, aufgelöst über `bild_pfad` (SVG der Foto-Tipps, sonst Bildschirmfoto der Sprache,
  sonst das deutsche; fehlt alles, ein Platzhalter).
- Hinweis-Kasten (Block 137): Absatz als Zitat `> **Erfahrungswert:** …`; das Fenster setzt ihn in einen Kasten.
- Links zwischen Kapiteln `[Text](12_einsatz.md#spiel)` oder `#anker` im selben Kapitel; `<kbd>F1</kbd>` für Tasten.

`vorbereiten` macht daraus gewöhnliches Markdown für `QTextDocument.setMarkdown` und setzt für alles, was Qt nicht
kennt, Marken (`@@karte:key@@`, `@@bildfehlt@@`, `@@rueckfall@@`), die das Fenster nach dem Laden ersetzt. Die Anker
der Überschriften gibt es als Liste in Reihenfolge dazu; Überschriften ohne Anker bekommen `abschnitt_<n>`, damit
Inhaltsverzeichnis und Suche sie anspringen können.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

QUELLE = "de"
ORDNER = Path(__file__).with_name("hilfe")                    # für Tests ersetzbar
# Bildschirmfotos (Spur C): im Paket unter hilfe/screenshots, im Repo unter build/hilfe_bilder (nicht eingecheckt)
BUILD_BILDER = Path(__file__).resolve().parents[2] / "build" / "hilfe_bilder"

KAPITEL = (
    "01_erste_schritte.md",
    "02_gridfinity.md",
    "03_fotografieren.md",
    "10_erfassung.md",
    "11_bibliotheken.md",
    "12_einsatz.md",
    "13_schublade.md",
    "14_grundplatte.md",
    "15_export_drucken.md",
    "16_optionen.md",
    "20_tastenkuerzel.md",
    "21_begriffe.md",
    "22_probleme.md",
)
ERSTE_SCHRITTE = KAPITEL[0]
BEGRIFFE = "21_begriffe.md"             # Begriffsliste: das Fenster setzt eine Buchstabenleiste darüber (Block 137)

# Gruppen im Inhaltsverzeichnis (Block 137) nach der Nummer vor dem Kapitelnamen: Schlüssel unter hilfe.fenster.gruppe_*
GRUPPEN = (("start", ("0",)), ("grundlagen", ("02", "03")), ("bereiche", ("1",)), ("nachschlagen", ("2",)))

BILDSCHIRMFOTOS = (
    "erfassung_start", "erfassung_bezug", "erfassung_erkannt", "erfassung_kontur", "uebernahme_dialog",
    "bibliothek_werkzeuge", "bibliothek_einsaetze", "bibliothek_schubladen", "einsatz_leer", "einsatz_zange",
    "einsatz_3d", "export_dialog", "schublade_planer", "grundplatte", "optionen", "hilfe_fenster", "massstab_eigener",
)
FOTO_TIPPS = ("foto_senkrecht", "foto_licht", "foto_schatten", "foto_untergrund", "foto_bezug", "foto_lineal")
DIAGRAMME = ("offset",)                 # schematische Skizzen ohne Text (werkzeug/hilfe_diagramme.py, Block 137)
BILDNAMEN = BILDSCHIRMFOTOS + FOTO_TIPPS + DIAGRAMME
MODI = ("dunkel", "hell")

ANKER_NAME = re.compile(r"^[a-z0-9_]+$")
_UEBERSCHRIFT = re.compile(r"^ {0,3}(#{1,6})(?:\s+(.*?))?\s*#*\s*$")   # wie CommonMark: bis 3 Leerzeichen davor
_ANKER = re.compile(r"\s*\{#([^}]*)\}\s*$")
_ZAUN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_KARTE = re.compile(r"^\s*\{\{karte:([^}]*)\}\}\s*$")
_BILD = re.compile(r"!\[([^\]]*)\]\(bild:([^)\s]*)\)")
_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_KBD = re.compile(r"<kbd>(.*?)</kbd>", re.IGNORECASE)

MARKE_KARTE = "@@karte:{}@@"
MARKE_BILD_FEHLT = "@@bildfehlt@@"
MARKE_RUECKFALL = "@@rueckfall@@"


# Dateien

def kapitel_pfad(datei: str, sprache: str, ordner: Path | None = None) -> Path:
    return (ordner or ORDNER) / sprache / datei


def quelle(datei: str, sprache: str, ordner: Path | None = None) -> tuple[str, str]:
    """Text eines Kapitels und die Sprache, aus der er kommt (Rückfall auf Deutsch). Fehlt auch das, leer."""
    for code in dict.fromkeys((sprache, QUELLE)):
        pfad = kapitel_pfad(datei, code, ordner)
        try:
            return pfad.read_text(encoding="utf-8"), code
        except OSError:
            continue
    return "", QUELLE


def titel(text: str) -> str:
    """Titel des Kapitels: erste Überschrift der Ebene 1 (ohne Anker)."""
    for ebene, name, _anker in ueberschriften(text):
        if ebene == 1:
            return name
    return ""


def gruppe(datei: str) -> str:
    """Gruppe des Kapitels im Inhaltsverzeichnis; die längste passende Vorsilbe gewinnt (01 → start, 02 → grundlagen)."""
    beste, laenge = "", -1
    for name, vorsilben in GRUPPEN:
        for v in vorsilben:
            if datei.startswith(v) and len(v) > laenge:
                beste, laenge = name, len(v)
    return beste


def kapitel_titel(datei: str, sprache: str, ordner: Path | None = None) -> str:
    return titel(quelle(datei, sprache, ordner)[0]) or datei


# Bestandteile

def zeilen(text: str):
    """Zeilen mit Nummer und Art: "zaun" (Zeile ``` bzw. ~~~), "code" (im Codeblock) oder "text". Ein Codeblock
    endet nur mit einem Zaun aus demselben Zeichen, mindestens so lang wie der öffnende (CommonMark)."""
    offen = ""
    for nr, zeile in enumerate(text.splitlines(), 1):
        m = _ZAUN.match(zeile)
        if m and not offen:
            offen = m.group(1)
            yield nr, zeile, "zaun"
        elif m and m.group(1)[0] == offen[0] and len(m.group(1)) >= len(offen) and not zeile.strip(" `~"):
            offen = ""
            yield nr, zeile, "zaun"
        else:
            yield nr, zeile, "code" if offen else "text"


def _zeilen_ohne_code(text: str):
    """Zeilen mit Nummer, ohne die in Codeblöcken (dort gilt keine Erweiterung)."""
    for nr, zeile, art in zeilen(text):
        if art == "text":
            yield nr, zeile


def ueberschriften(text: str) -> list[tuple[int, str, str | None]]:
    """Überschriften (ATX) in Reihenfolge: Ebene, Text ohne Anker, Anker oder None."""
    liste = []
    for _nr, zeile in _zeilen_ohne_code(text):
        m = _UEBERSCHRIFT.match(zeile)
        if not m:
            continue
        name = m.group(2) or ""
        a = _ANKER.search(name)
        anker = a.group(1) if a else None
        if a:
            name = name[:a.start()].rstrip()
        liste.append((len(m.group(1)), name, anker))
    return liste


def anker_liste(text: str) -> list[str]:
    """Anker je Überschrift in Reihenfolge; ohne eigenen Anker `abschnitt_<n>` (n zählt alle Überschriften)."""
    return [a if a else f"abschnitt_{i}" for i, (_e, _n, a) in enumerate(ueberschriften(text))]


def anker(text: str) -> set[str]:
    """Selbst gesetzte Anker eines Kapitels."""
    return {a for _e, _n, a in ueberschriften(text) if a}


def links(text: str) -> list[tuple[int, str, str]]:
    """Links (keine Bilder) mit Zeilennummer: (zeile, text, ziel)."""
    return [(nr, m.group(1), m.group(2)) for nr, z in _zeilen_ohne_code(text) for m in _LINK.finditer(z)]


def bilder(text: str) -> list[tuple[int, str]]:
    return [(nr, m.group(2)) for nr, z in _zeilen_ohne_code(text) for m in _BILD.finditer(z)]


def karten(text: str) -> list[tuple[int, str]]:
    return [(nr, m.group(1)) for nr, z in _zeilen_ohne_code(text) if (m := _KARTE.match(z))]


def ist_extern(ziel: str) -> bool:
    return bool(re.match(r"^[a-z][a-z0-9+.-]*:", ziel, re.IGNORECASE)) and not ziel.startswith("bild:")


def ziel_zerlegen(ziel: str, datei: str) -> tuple[str, str]:
    """Link `12_einsatz.md#spiel` oder `#spiel` in (Kapitel, Anker); Anker leer heißt Anfang des Kapitels."""
    teil, _, frag = ziel.partition("#")
    return (Path(teil).name if teil else datei), frag


def kapitel_mit_anker(name: str, sprache: str, ordner: Path | None = None) -> str | None:
    """Kapitel, in dem der Anker steht (sucht über alle Kapitel der Sprache, mit Rückfall auf Deutsch)."""
    for datei in KAPITEL:
        if name in anker(quelle(datei, sprache, ordner)[0]):
            return datei
    return None


# Bilder

def bild_pfad(name: str, sprache: str, modus: str, ordner: Path | None = None,
              bildschirmfotos: tuple[Path, ...] | None = None) -> Path | None:
    """Datei zu `bild:<name>`: SVG `<name>_<modus>.svg`, dann Bildschirmfoto der Sprache, dann das deutsche."""
    ordner = ordner or ORDNER
    svg = ordner / "bilder" / f"{name}_{modus}.svg"
    if svg.is_file():
        return svg
    orte = bildschirmfotos if bildschirmfotos is not None else (ordner / "screenshots", BUILD_BILDER)
    for code in dict.fromkeys((sprache, QUELLE)):
        for ort in orte:
            png = ort / code / modus / f"{name}.png"
            if png.is_file():
                return png
    return None


# Aufbereitung für Qt

def vorbereiten(text: str, sprache: str, modus: str, rueckfall: bool = False, ordner: Path | None = None,
                bildschirmfotos: tuple[Path, ...] | None = None) -> str:
    """Markdown für `QTextDocument.setMarkdown`: Anker aus den Überschriften genommen, Karten- und Bildmarken
    gesetzt, Tasten als Code. Bei `rueckfall` steht nach dem Titel die Marke für den Hinweis."""
    aus: list[str] = []
    hinweis_offen = rueckfall
    for _nr, zeile, art in zeilen(text):
        if art != "text":
            aus.append(zeile)
            continue
        m = _UEBERSCHRIFT.match(zeile)
        if m:
            name = _ANKER.sub("", m.group(2) or "")
            aus.append(f"{m.group(1)} {name}")
            if hinweis_offen and len(m.group(1)) == 1:
                aus += ["", MARKE_RUECKFALL, ""]
                hinweis_offen = False
            continue
        k = _KARTE.match(zeile)
        if k:
            aus += ["", MARKE_KARTE.format(k.group(1)), ""]
            continue

        def bild(mb: re.Match) -> str:
            pfad = bild_pfad(mb.group(2), sprache, modus, ordner, bildschirmfotos)
            if pfad is None:
                return MARKE_BILD_FEHLT
            return f"![{mb.group(1)}]({pfad.resolve().as_uri()})"

        zeile = _BILD.sub(bild, zeile)
        zeile = _KBD.sub(lambda mk: f"`{mk.group(1)}`", zeile)
        aus.append(zeile)
    if hinweis_offen:
        aus = [MARKE_RUECKFALL, ""] + aus
    return "\n".join(aus) + "\n"


# Suche

@dataclass(frozen=True)
class Treffer:
    datei: str
    anker: str              # Abschnitt (Anker der Überschrift davor), leer: Anfang des Kapitels
    kapitel: str            # Titel des Kapitels
    abschnitt: str          # Text der Überschrift davor
    ausschnitt: str         # Textstelle um den Treffer


def klartext(zeile: str, karte_text: Callable[[str], str] | None = None) -> str:
    """Zeile ohne Markdown-Zeichen, für die Suche."""
    k = _KARTE.match(zeile)
    if k:
        return karte_text(k.group(1)) if karte_text else ""
    zeile = _BILD.sub(lambda m: m.group(1), zeile)
    zeile = _LINK.sub(lambda m: m.group(1), zeile)
    zeile = _KBD.sub(lambda m: m.group(1), zeile)
    zeile = re.sub(r"</?(?:b|i|em|strong|br|span|sub|sup)\b[^>]*>", "", zeile, flags=re.IGNORECASE)   # `<name>` bleibt
    zeile = re.sub(r"^\s*(?:[-*+]|\d+[.)]|>)\s+", "", zeile)
    zeile = re.sub(r"[*`|]+|(?<!\S)_+|_+(?!\S)", " ", zeile)        # `_` im Wort (rast_raster) bleibt
    return re.sub(r"\s+", " ", zeile).strip()


def abschnitte(text: str, karte_text: Callable[[str], str] | None = None) -> list[tuple[str, str, str]]:
    """Kapitel in Abschnitte zerlegt: (Anker, Überschrift, Klartext). Der Teil vor der ersten Überschrift hat den
    Anker "" und keine Überschrift."""
    teile: list[tuple[str, str, list[str]]] = [("", "", [])]
    namen = anker_liste(text)
    i = 0
    for _nr, zeile, art in zeilen(text):
        if art == "zaun":
            continue
        m = _UEBERSCHRIFT.match(zeile) if art == "text" else None
        if m:
            name = _ANKER.sub("", m.group(2) or "")
            teile.append((namen[i], name, [name]))
            i += 1
        else:
            teile[-1][2].append(zeile if art == "code" else klartext(zeile, karte_text))
    return [(a, u, " ".join(t for t in z if t)) for a, u, z in teile if any(z)]


def suchen(begriff: str, sprache: str, ordner: Path | None = None,
           karte_text: Callable[[str], str] | None = None, umfeld: int = 40) -> list[Treffer]:
    """Volltextsuche über alle Kapitel der Sprache (mit Rückfall). Alle Wörter des Begriffs müssen im Abschnitt
    stehen, Groß- und Kleinschreibung zählt nicht. Ein Treffer je Abschnitt."""
    woerter = [w.casefold() for w in begriff.split() if w]
    if not woerter:
        return []
    treffer = []
    for datei in KAPITEL:
        text = quelle(datei, sprache, ordner)[0]
        if not text:
            continue
        kap = titel(text) or datei
        for a, ueber, inhalt in abschnitte(text, karte_text):
            klein = inhalt.casefold()
            if not all(w in klein for w in woerter):
                continue
            # Stelle im Original suchen: casefold ändert Längen (ß → ss), die Position in `klein` passte dann nicht
            m = re.search(re.escape(woerter[0]), inhalt, re.IGNORECASE)
            pos = m.start() if m else 0
            von, bis = max(0, pos - umfeld), min(len(inhalt), pos + len(woerter[0]) + umfeld)
            stelle = ("…" if von else "") + inhalt[von:bis].strip() + ("…" if bis < len(inhalt) else "")
            treffer.append(Treffer(datei, a, kap, ueber or kap, stelle))
    return treffer
