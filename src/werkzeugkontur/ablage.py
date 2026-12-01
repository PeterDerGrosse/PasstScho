# SPDX-License-Identifier: GPL-3.0-or-later
"""Ablage der Suite (S66, S67): der Hauptordner und die Dateien darunter.

Unter dem Hauptordner liegen immer `Bibliothek/`, `Einsätze/` und `Schubladen/`. Die Ordner entstehen erst,
wenn etwas hineingeschrieben wird; Einlesen und Auflösen legen nichts an.

In `Einsätze/` und `Schubladen/` (dort außer `schraenke.json`) zählt jede JSON-Datei, erkannt an der Kennung in der Datei.
Der Dateiname ist frei. Taucht eine Kennung doppelt auf, bekommt die jüngere Datei beim Einlesen eine neue.
Geschrieben wird dabei nur das Feld `kennung` im Rohinhalt, damit unbekannte Felder erhalten bleiben.

Das Modul kennt kein Qt: Den Ordner „Dokumente“ gibt der Aufrufer herein.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import dateien

HAUPTORDNER_NAME = "Werkzeugkontur"
BIBLIOTHEK = "Bibliothek"
EINSAETZE = "Einsätze"
SCHUBLADEN = "Schubladen"

SCHLUESSEL_HAUPTORDNER = "hauptordner"            # in den Einstellungen (extra)
SCHLUESSEL_ALT_BIBLIOTHEK = "bibliothek_ordner"   # bis Block 49: Ordner der Bibliothek allein


@dataclass(frozen=True)
class Ablage:
    hauptordner: Path

    @property
    def bibliothek(self) -> Path:
        return self.hauptordner / BIBLIOTHEK

    @property
    def einsaetze(self) -> Path:
        return self.hauptordner / EINSAETZE

    @property
    def schubladen(self) -> Path:
        return self.hauptordner / SCHUBLADEN


def standard_hauptordner(dokumente: Path) -> Path:
    return Path(dokumente) / HAUPTORDNER_NAME


def hauptordner_aus_einstellungen(extra: dict, dokumente: Path) -> tuple[Path, str | None]:
    """Hauptordner aus den Einstellungen, mit Übernahme des alten Bibliotheksordners.

    Ändert `extra`: Der alte Schlüssel fällt weg, der Hauptordner steht danach unter `hauptordner`, damit die
    Übernahme nur einmal läuft. Liefert den Hauptordner und gegebenenfalls einen Hinweis für den Nutzer.
    """
    alt = extra.pop(SCHLUESSEL_ALT_BIBLIOTHEK, None)
    gesetzt = extra.get(SCHLUESSEL_HAUPTORDNER)
    if isinstance(gesetzt, str) and gesetzt:
        return Path(gesetzt), None
    hinweis = None
    if isinstance(alt, str) and alt:
        alt_pfad = Path(alt)
        if alt_pfad.name.casefold() == BIBLIOTHEK.casefold():
            haupt = alt_pfad.parent
        else:
            haupt = standard_hauptordner(dokumente)
            hinweis = (f"Der bisherige Bibliotheksordner\n{alt_pfad}\nheißt nicht „{BIBLIOTHEK}“ und wird deshalb "
                       f"nicht übernommen. Hauptordner ist jetzt\n{haupt}\n\nDie Werkzeuge erscheinen wieder, wenn du "
                       f"sie in dessen Unterordner „{BIBLIOTHEK}“ verschiebst oder in den Optionen (Zahnrad) einen "
                       "anderen Hauptordner wählst.")
    else:
        haupt = standard_hauptordner(dokumente)
    extra[SCHLUESSEL_HAUPTORDNER] = str(haupt)
    return haupt, hinweis


# Dateien, erkannt an der Kennung (S67)

def neue_kennung() -> str:
    return uuid.uuid4().hex[:8]


@dataclass(frozen=True)
class Datei:
    """Eine JSON-Datei mit Kennung. `daten` ist der Rohinhalt."""
    kennung: str
    name: str
    pfad: Path
    daten: dict


@dataclass(frozen=True)
class Verzeichnis:
    dateien: list[Datei]
    hinweise: list[str]

    def kennungen(self) -> set[str]:
        return {d.kennung for d in self.dateien}

    def finden(self, kennung: str) -> Datei | None:
        return next((d for d in self.dateien if d.kennung == kennung), None)


def json_schreiben(daten: dict, pfad: Path) -> Path:
    """Als JSON schreiben, erst in eine Zwischendatei, dann ersetzen."""
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    return dateien.schreiben(pfad, dateien.json_text(daten))


def _lesen(pfad: Path) -> dict:
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as fehler:
        raise ValueError(f"{pfad.name} lässt sich nicht lesen: {fehler}") from fehler
    if not isinstance(daten, dict):
        raise ValueError(f"{pfad.name} enthält kein Objekt")
    return daten


def lesen(pfad: Path) -> dict:
    """Rohinhalt einer JSON-Datei; ValueError, wenn sie sich nicht lesen lässt oder kein Objekt enthält."""
    return _lesen(Path(pfad))


def einlesen(ordner: Path, pruefen: Callable[[dict], object] | None = None, ausser: tuple[str, ...] = ()) -> Verzeichnis:
    """Alle JSON-Dateien des Ordners mit Kennung. Ein fehlender Ordner ist leer und wird nicht angelegt.

    Dateien, deren Name in `ausser` steht (Groß und klein gleich), bleiben unberührt, zum Beispiel
    `schraenke.json` im Ordner Schubladen.

    `pruefen` wirft ValueError, wenn der Inhalt nicht passt (zum Beispiel ein zu neues Format); solche Dateien
    erscheinen als Hinweis. Doppelte Kennung: Die ältere Datei (Änderungszeit, bei Gleichstand der Dateiname)
    behält sie, jede jüngere bekommt eine neue, zurückgeschrieben in die Datei.
    """
    ordner = Path(ordner)
    hinweise: list[str] = []
    gelesen: list[tuple[float, str, Path, dict]] = []
    try:
        auslassen = {n.casefold() for n in ausser}
        pfade = sorted(p for p in ordner.glob("*.json") if p.is_file() and p.name.casefold() not in auslassen)
    except OSError as fehler:
        return Verzeichnis([], [f"{ordner} ist nicht erreichbar: {fehler}"])
    for pfad in pfade:
        try:
            daten = _lesen(pfad)
            if pruefen is not None:
                pruefen(daten)
            zeit = pfad.stat().st_mtime
        except (ValueError, OSError) as fehler:
            text = str(fehler)
            hinweise.append(text if pfad.name in text else f"{pfad.name}: {text}")
            continue
        gelesen.append((zeit, pfad.name.casefold(), pfad, daten))
    gelesen.sort(key=lambda t: (t[0], t[1]))
    vergeben: dict[str, Path] = {}
    dateien: list[Datei] = []
    for _zeit, _name, pfad, daten in gelesen:
        kennung = daten.get("kennung")
        if not isinstance(kennung, str) or not kennung or kennung in vergeben:
            neu = neue_kennung()
            while neu in vergeben:
                neu = neue_kennung()
            daten = {**daten, "kennung": neu}
            try:
                json_schreiben(daten, pfad)
            except OSError as fehler:
                hinweise.append(f"{pfad.name}: neue Kennung ließ sich nicht schreiben: {fehler}")
                continue
            if isinstance(kennung, str) and kennung:
                hinweise.append(f"{pfad.name} hatte dieselbe Kennung wie {vergeben[kennung].name} "
                                f"und hat die neue Kennung {neu} bekommen.")
            kennung = neu
        vergeben[kennung] = pfad
        dateien.append(Datei(kennung, str(daten.get("name") or pfad.stem), pfad, daten))
    dateien.sort(key=lambda d: (d.name.casefold(), d.pfad.name.casefold()))
    return Verzeichnis(dateien, hinweise)


def dateiname(name: str, ersatz: str = "Einsatz") -> str:
    """Name als Dateistamm ohne Zeichen, die Windows nicht erlaubt."""
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip().rstrip(".") or ersatz


def freier_pfad(ordner: Path, stamm: str, endung: str = ".json") -> Path:
    """`stamm.json`, bei Belegung `stamm (2).json`, `stamm (3).json` usw. (Groß und klein gelten als gleich)."""
    belegt = {p.name.casefold() for p in Path(ordner).glob(f"*{endung}")} if Path(ordner).is_dir() else set()
    kandidat, n = f"{stamm}{endung}", 2
    while kandidat.casefold() in belegt:
        kandidat, n = f"{stamm} ({n}){endung}", n + 1
    return Path(ordner) / kandidat


def liegt_in(pfad: Path, ordner: Path) -> bool:
    """Liegt die Datei direkt im Ordner (nicht in einem Unterordner)?"""
    try:
        return Path(os.path.normcase(Path(pfad).resolve().parent)) == Path(os.path.normcase(Path(ordner).resolve()))
    except OSError:
        return False


def gleicher_pfad(a: Path, b: Path) -> bool:
    """Dieselbe Datei, auch bei anderer Schreibweise des Pfads?"""
    try:
        return Path(os.path.normcase(Path(a).resolve())) == Path(os.path.normcase(Path(b).resolve()))
    except OSError:
        return Path(a) == Path(b)


def importieren(quelle: Path, ordner: Path, pruefen: Callable[[dict], object] | None = None) -> tuple[Path, str | None]:
    """Datei von außerhalb als Kopie in den Ordner legen, unter ihrem Namen (bei Belegung mit Zähler).

    Ist ihre Kennung im Ordner schon vergeben, bekommt die Kopie eine neue; der Hinweis sagt das.
    Wirft ValueError, wenn sich die Quelle nicht lesen lässt oder nicht passt.
    """
    quelle = Path(quelle)
    daten = _lesen(quelle)
    if pruefen is not None:
        pruefen(daten)
    vorhanden = einlesen(ordner).kennungen()
    kennung = daten.get("kennung")
    hinweis = None
    if not isinstance(kennung, str) or not kennung or kennung in vorhanden:
        neu = neue_kennung()
        while neu in vorhanden:
            neu = neue_kennung()
        if isinstance(kennung, str) and kennung:
            hinweis = f"Die Kennung {kennung} gab es schon, die Kopie hat die neue Kennung {neu}."
        daten = {**daten, "kennung": neu}
    ziel = freier_pfad(ordner, dateiname(quelle.stem))
    return json_schreiben(daten, ziel), hinweis


def einsaetze(ablage: Ablage) -> Verzeichnis:
    """Alle Einsätze im Ordner `Einsätze/` (S67). Dateien, die kein lesbarer Einsatz sind, stehen als Hinweis da."""
    from .einsatzmodell import Einsatz
    return einlesen(ablage.einsaetze, Einsatz.aus_json)


def vorschaupfad(pfad: Path) -> Path:
    """Vorschaubild eines Einsatzes (S74): Draufsicht als PNG neben der JSON, gleicher Dateistamm."""
    return Path(pfad).with_suffix(".png")


def steppfad(pfad: Path) -> Path:
    """Exaktes Modell eines Einsatzes (Block 84): STEP neben der JSON, gleicher Dateistamm. Der Stand-Schlüssel steht
    im Kopf der Datei (`brep_dienst.schluessel_lesen`)."""
    return Path(pfad).with_suffix(".step")


def einsatz_importieren(ablage: Ablage, quelle: Path) -> tuple[Path, str | None]:
    """Wie `importieren`; ein Vorschaubild neben der Quelle kommt mit (S74)."""
    from .einsatzmodell import Einsatz
    ziel, hinweis = importieren(quelle, ablage.einsaetze, Einsatz.aus_json)
    bild = vorschaupfad(quelle)
    if bild.is_file():
        try:
            vorschaupfad(ziel).write_bytes(bild.read_bytes())
        except OSError:
            pass                        # ohne Bild zeigt die Liste einen Platzhalter
    return ziel, hinweis
