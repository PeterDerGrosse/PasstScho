# SPDX-License-Identifier: GPL-3.0-or-later
"""Werkzeugbibliothek (Lastenheft der Suite S10, S14, S16).

Ablage im Bibliotheksordner, lesbar ohne das Programm:

    <Bibliothek>/
        listen.json        Listen für Kategorie, Hersteller, Artikelnummer, Bezeichnung und Tag (S83)
        <Name>-<Kennung>/
            werkzeug.json      alle Daten eines Eintrags
            bild.png           Bildausschnitt aus dem Foto, freigestellt (Alphakanal)
        Fotos/
            <Prüfsumme>/       die ersten 12 Zeichen von SHA-256 über den Inhalt des Fotos (Block 110)
                <Originalname>             Kopie des Herkunftsfotos, Dateiname wie im Original
                <Stamm>.korrektur.png      Pinselstriche der Erfassung, falls es welche gab
                <Stamm>.korrektur_linie.png  Pinselstriche der Linienebene (Block 144), falls es welche gab

Konturen stehen in mm (Nullpunkt unten links, y nach oben) als Liste von Eckpunkten
mit Bulge, wie `geometrie.Kontur`. Gespeichert wird die Kontur ohne den Offset der
Erkennung; den Abstand zum Werkzeug gibt erst der Einsatz (S23). Eine Hand-Kontur
aus dem Feinschliff (F59) enthält ihren Offset schon, das vermerkt `offset_enthalten_mm`.

Bild (S39a): `bild.png` hat 5 px/mm und ist außerhalb von Kontur plus 2 mm transparent. Lage der
linken unteren Bildecke in mm (Koordinaten der Kontur) und Maßstab stehen unter `bild` in der JSON.
Ältere Einträge haben dort nichts und ein Bild ohne Alphakanal mit 5 mm Rand um die Kontur (mit dem
Offset der Erkennung), höchstens 800 px lang; Lage und Maßstab werden beim Laden zurückgerechnet und
das Bild freigestellt, die Datei bleibt, wie sie ist.

Standard (S38): Formen, Schnittlinien und Zonen eines platzierten Werkzeugs, die beim nächsten Platzieren als Kopie
mitkommen, unter `standard` mit den Schlüsseln und der Schreibweise des Einsatz-JSON (`formen`, `schnittlinien`,
`zonen`, seit Block 57 auch `beschriftungen`, wenn es welche gibt; Koordinaten im Rahmen der Kontur). Fehlt das Feld
oder ist es kein Objekt, hat der Eintrag keinen Standard.
Das Feld wird hier nur durchgereicht; lesen und anwenden kann es `einsatzmodell`.

Tags (S11a, S11b): `tags` ist eine optionale Liste freier Schlagwörter (ohne Rand-Leerzeichen, ohne Groß- und
Kleinschreibung eindeutig, die erste Schreibweise gilt). „neu“ ist nie ein gespeicherter Tag, sondern abgeleitet: es
gilt, solange `herkunft.datum` weniger als 24 Stunden zurückliegt und `neu_ausgeblendet` nicht gesetzt ist
(`ist_neu`). „nicht mehr verwenden“ ist ein reservierter Tag (`TAG_NICHT_VERWENDEN`). Beide Felder stehen nur in der
JSON, wenn sie etwas sagen; ältere Dateien ohne sie bleiben gültig, ältere Programme lesen neuere Dateien weiter.

Originalfotos (Block 110): Beim Speichern kopiert die Bibliothek das Herkunftsfoto nach `Fotos/` und vermerkt es in
`herkunft.bild` relativ zum Bibliotheksordner mit Schrägstrichen (`Fotos/ab12cd34ef56/Zange.jpg`). Gleicher Inhalt
unter gleichem Namen liegt nur einmal da. Ältere Einträge mit absolutem Pfad zieht das Laden einmal nach
(`Bibliothek._foto_nachziehen`); fehlt das Foto, bleibt der Eintrag, wie er ist. Lesen geht immer über
`Eintrag.fotopfad`, absolute Pfade bleiben gültig. Fotos werden nie automatisch gelöscht: Rückgängig nach dem Löschen
eines Werkzeugs braucht sie.

Linienebene (Block 144): `linie` ist ein optionaler Block mit der echten Werkzeugkontur, die der Einsatz als Linie in
den farbigen Boden druckt (`Linie`). Ihre Kontur steht im selben Rahmen wie `aussen` (mm des entzerrten Fotos samt
`herkunft.versatz_mm`), auch wo sie über die Tasche hinausragt; sie hat eigene Regler und eine eigene Symmetrieachse.
Fehlt der Block oder ist er unbrauchbar, hat der Eintrag keine Linie. `FORMAT` bleibt 1: wie `tags` und `symmetrie` ist
der Block ein Zusatz, den ältere Programme überlesen.

Neu erfassen (S13) richtet die neue Kontur über den Flächenschwerpunkt an der alten aus (`angleichen`): die Kontur
steht in mm des Fotos, ohne Ausrichtung lägen Standard und verankerte Elemente der Einsätze um den Versatz des
Werkzeugs auf dem Foto daneben.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import math
import os
import re
import shutil
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Iterator

import cv2
import numpy as np

from . import PX_PRO_MM
from . import dateien
from .anzeigetexte import Texte
from .korrektur import Korrektur
from .sprache import tx
from .geometrie import Kontur, Segment, abmessungen, kontur_abtasten, kontur_kopie

FORMAT = 1                                   # Version des Ablageformats (S62)
DATEI_WERKZEUG = "werkzeug.json"
DATEI_BILD = "bild.png"
DATEI_KATEGORIEN = "kategorien.json"         # nur noch zum Übernehmen beim ersten Laden (Block 76)
DATEI_LISTEN = "listen.json"
LISTEN = ("kategorie", "hersteller", "artikelnummer", "bezeichnung", "tag")
LISTENNAMEN = Texte({"kategorie": lambda: tx("bibliothek.liste.kategorie"),
                     "hersteller": lambda: tx("bibliothek.liste.hersteller"),
                     "artikelnummer": lambda: tx("bibliothek.liste.artikelnummer"),
                     "bezeichnung": lambda: tx("bibliothek.liste.bezeichnung"),
                     "tag": lambda: tx("bibliothek.liste.tag")})
OHNE_KATEGORIE = "Ohne Kategorie"            # fester Schlüssel im Speicher, in werkzeug.json leer; Anzeige:
#                                              kategorie_anzeige() (Block 123)
BILD_PX_PRO_MM = 5.0                         # Maßstab von bild.png (S39a)
BILD_FREI_RAND_MM = 2.0                      # sichtbarer Rand um die Kontur, außerhalb transparent
BILD_RAND_ALT_MM = 5.0                       # Rand alter Bildausschnitte um die Kontur mit Offset
BILD_MAX_PX_ALT = 800                        # längste Seite alter Bildausschnitte
BILD_SEITEN_TOLERANZ = 0.02                  # Maßstab aus Breite und Höhe weicht mehr ab: Ausschnitt beschnitten
STANDARD_SCHLUESSEL = ("formen", "schnittlinien", "zonen")   # wie an einem Werkzeug im Einsatz-JSON
DREHUNG_HINWEIS_GRAD = 5.0                   # Hauptachse nach Neu erfassen weiter gedreht: Hinweis
TAG_NEU = "neu"                              # abgeleiteter Chip, nie gespeichert (S11b)
TAG_NICHT_VERWENDEN = "nicht mehr verwenden"  # reservierter Tag (S11b)
NEU_DAUER = timedelta(hours=24)
ORDNER_FOTOS = "Fotos"                       # Kopien der Herkunftsfotos (Block 110), kein Werkzeugordner
FOTO_PRUEFSUMME_ZEICHEN = 12
FOTO_ENDUNGEN = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp")   # was das Nachziehen anfasst
STARTKATEGORIEN = ["Zangen", "Hämmer", "Schlüssel", "Schraubendreher", "Bits", "Messzeug", "Sägen und Messer",
                   "Sonstiges"]


log = logging.getLogger("werkzeugkontur")


class BibliotheksFehler(Exception):
    """Ungültige Aktion in der Bibliothek (unbekannter Eintrag, Kategorie doppelt …)."""


# Konturen in JSON

def kontur_nach_json(kontur: Kontur) -> list[list[float]]:
    """Eckpunkte mit Bulge: [[x, y, bulge], …]; das Ende eines Segments ist der Start des nächsten."""
    return [[float(s.start[0]), float(s.start[1]), float(s.bulge)] for s in kontur.segmente]


def kontur_aus_json(daten: list) -> Kontur:
    punkte = [(float(x), float(y), float(b)) for x, y, b in daten]
    # Ein Kreis im Geometrie-Modus besteht aus zwei Bögen; ohne Bogen braucht es drei Punkte.
    if len(punkte) < 2 or (len(punkte) == 2 and not any(abs(b) > 1e-9 for *_, b in punkte)):
        raise ValueError(tx("bibliothek.fehler.kontur_punkte"))
    n = len(punkte)
    return Kontur([Segment((punkte[i][0], punkte[i][1]), (punkte[(i + 1) % n][0], punkte[(i + 1) % n][1]),
                           punkte[i][2]) for i in range(n)])


def schwerpunkt_und_achse(kontur: Kontur) -> tuple[tuple[float, float], float | None]:
    """Flächenschwerpunkt in mm und Richtung der Hauptachse in Grad (0 bis 180); None, wenn die Kontur fast rund
    ist und die Achse nichts aussagt."""
    p = kontur_abtasten(kontur).astype(np.float64)
    m = cv2.moments(p.astype(np.float32))
    if abs(m["m00"]) < 1e-9:
        return (float(p[:, 0].mean()), float(p[:, 1].mean())), None
    mitte = (m["m10"] / m["m00"], m["m01"] / m["m00"])
    a, b, c = m["mu20"], m["mu02"], m["mu11"]
    wurzel = math.hypot(a - b, 2 * c)
    gross, klein = (a + b + wurzel) / 2, (a + b - wurzel) / 2
    if klein <= 0 or gross / klein < 1.5:
        return mitte, None
    return mitte, math.degrees(0.5 * math.atan2(2 * c, a - b)) % 180.0


def _verschieben(kontur: Kontur, dx: float, dy: float) -> Kontur:
    return Kontur([Segment((s.start[0] + dx, s.start[1] + dy), (s.ende[0] + dx, s.ende[1] + dy), s.bulge)
                   for s in kontur.segmente])


def angleichen(alt: Kontur, neu: "Eintrag") -> tuple[tuple[float, float], float | None]:
    """Neu erfasste Kontur samt Innenkonturen und Bildlage so verschieben, dass ihr Flächenschwerpunkt auf dem der
    alten liegt; der Versatz ist auf ein Pixel von bild.png gerundet, damit die Bildkanten auf dem Raster bleiben.
    Gedreht wird nicht. Gibt den Versatz und den Winkel zwischen den Hauptachsen (0 bis 90°, None bei fast runder
    Kontur) zurück. Weil ein Werkzeug im Einsatz um die Mitte seines Rahmens gedreht und an seine Position gesetzt
    wird, bleibt die Tasche in vorhandenen Einsätzen, wo sie war; nur was im Rahmen der Kontur liegt (Standard,
    verankerte Mulden, Formen, Linien, Zonen), sitzt danach wieder auf dem Werkzeug."""
    (ax, ay), achse_alt = schwerpunkt_und_achse(alt)
    (nx, ny), achse_neu = schwerpunkt_und_achse(neu.aussen)
    raster = 1.0 / BILD_PX_PRO_MM
    dx, dy = round((ax - nx) / raster) * raster, round((ay - ny) / raster) * raster
    neu.aussen = _verschieben(neu.aussen, dx, dy)
    vx, vy = neu.herkunft.versatz_mm
    neu.herkunft = replace(neu.herkunft, versatz_mm=(vx + dx, vy + dy))   # das Foto liegt weiter, wo es lag
    neu.innen = [_verschieben(k, dx, dy) for k in neu.innen]
    if neu.linie is not None:                        # Block 144: die Linie bleibt deckungsgleich mit der Tasche
        neu.linie = replace(neu.linie, kontur=_verschieben(neu.linie.kontur, dx, dy))
    if neu.bildlage is not None:
        neu.bildlage = Bildlage(round(neu.bildlage.links_mm + dx, 4), round(neu.bildlage.unten_mm + dy, 4),
                                neu.bildlage.px_pro_mm)
    drehung = None
    if achse_alt is not None and achse_neu is not None:
        d = abs(achse_alt - achse_neu) % 180.0
        drehung = min(d, 180.0 - d)
    return (dx, dy), drehung


# Was eine neue Erfassung an einem vorhandenen Eintrag ersetzt (Neu erfassen S13, Weiterbearbeiten Block 95)
ERFASSUNGSFELDER = ("aussen", "innen", "hand", "offset_enthalten_mm", "herkunft", "bildlage", "linie")


def erfassung_uebernehmen(ziel: "Eintrag", neu: "Eintrag", linie_entfernt: bool = False) -> None:
    """Kontur, Innenkonturen, Hand-Vermerk, Herkunft, Bildlage und Linienebene (Block 144) aus `neu` in `ziel`
    (`ERFASSUNGSFELDER`); Name, Kategorie, Höhe, Katalog, Standard, Tags und Kennung bleiben.

    Linie: Bringt `neu` eine, ersetzt sie die alte. Bringt `neu` keine, bleibt die alte, außer die Linienebene wurde in
    der Erfassung ausdrücklich entfernt (`linie_entfernt`). Eine Linienebene, die nichts gefunden hat oder deren Anker
    kein Werkzeug mehr trifft (`pipeline.Ergebnis.linien_verwaist`), löscht so keine gespeicherte Linie."""
    ziel.aussen, ziel.innen = neu.aussen, list(neu.innen)
    ziel.hand, ziel.offset_enthalten_mm = neu.hand, neu.offset_enthalten_mm
    ziel.herkunft, ziel.bildlage = neu.herkunft, neu.bildlage
    if neu.linie is not None or linie_entfernt:
        ziel.linie = neu.linie


def kontur_im_foto(eintrag: "Eintrag") -> Kontur:
    """Außenkontur in mm des entzerrten Herkunftsfotos: die gespeicherte ohne den Versatz vom Angleichen."""
    dx, dy = eintrag.herkunft.versatz_mm
    return kontur_kopie(eintrag.aussen) if not (dx or dy) else _verschieben(eintrag.aussen, -dx, -dy)


def linie_im_foto(eintrag: "Eintrag") -> Kontur | None:
    """Kontur der Linienebene in mm des entzerrten Herkunftsfotos (Block 144), wie `kontur_im_foto`; None ohne Linie."""
    if eintrag.linie is None:
        return None
    dx, dy = eintrag.herkunft.versatz_mm
    k = eintrag.linie.kontur
    return kontur_kopie(k) if not (dx or dy) else _verschieben(k, -dx, -dy)


def _versatz_aus_json(daten) -> tuple[float, float]:
    try:
        dx, dy = (float(v) for v in daten)
    except (TypeError, ValueError):
        return 0.0, 0.0
    return (dx, dy) if np.isfinite([dx, dy]).all() else (0.0, 0.0)


# Tags (S11a, S11b)

def tags_bereinigen(tags) -> list[str]:
    """Tags ohne Rand- und doppelte Leerzeichen, ohne Leere und ohne den abgeleiteten Namen „neu“, eindeutig ohne
    Groß- und Kleinschreibung (die erste Schreibweise gilt, die Reihenfolge bleibt). Der reservierte Tag
    „nicht mehr verwenden“ gilt in seiner festen Schreibweise."""
    if isinstance(tags, str) or not hasattr(tags, "__iter__"):
        return []
    ergebnis: dict[str, str] = {}
    for t in tags:
        if not isinstance(t, str):
            continue
        t = " ".join(t.split())
        schluessel = t.casefold()
        if not t or schluessel == TAG_NEU:
            continue
        if schluessel == TAG_NICHT_VERWENDEN:
            t = TAG_NICHT_VERWENDEN
        ergebnis.setdefault(schluessel, t)
    return list(ergebnis.values())


def tag_schluessel(tag: str) -> str:
    return " ".join(tag.split()).casefold()


def kategorie_anzeige(kategorie: str) -> str:
    """Kategorie für die Anzeige: „Ohne Kategorie“ in der Sprache der Oberfläche, sonst der Name des Nutzers."""
    return tx("bibliothek.ohne_kategorie") if kategorie == OHNE_KATEGORIE else kategorie


def ist_ohne_kategorie(text: str) -> bool:
    """Leer, der feste Schlüssel oder die angezeigte „Ohne Kategorie“ (ohne Groß- und Kleinschreibung)."""
    t = " ".join(str(text).split()).casefold()
    return not t or t in {OHNE_KATEGORIE.casefold(), tx("bibliothek.ohne_kategorie").casefold()}


def ist_ohne_kategorie_schluessel(text: str) -> bool:
    """Leer oder der feste Schlüssel „Ohne Kategorie“, ohne die Übersetzung: zum Filtern beim Lesen der Dateien. Eine
    Kategorie des Nutzers, die zufällig so heißt wie die übersetzte „Ohne Kategorie“, bleibt so erhalten (gesperrt ist
    der übersetzte Name nur bei der Eingabe)."""
    t = " ".join(str(text).split()).casefold()
    return not t or t == OHNE_KATEGORIE.casefold()


def kategorie_aus_anzeige(text: str) -> str:
    """Angezeigte oder eingetippte Kategorie zurück zum Wert im Speicher (leer und „Ohne Kategorie“: der Schlüssel)."""
    return OHNE_KATEGORIE if ist_ohne_kategorie(text) else " ".join(str(text).split())


def _bereinigt(werte, ausser: str = "") -> list[str]:
    """Werte ohne Rand- und doppelte Leerzeichen, ohne Leere und ohne `ausser`, eindeutig ohne Groß- und
    Kleinschreibung (die erste Schreibweise gilt, die Reihenfolge bleibt)."""
    ergebnis: dict[str, str] = {}
    for w in werte:
        w = " ".join(str(w).split())
        if w and w != ausser:
            ergebnis.setdefault(w.casefold(), w)
    return list(ergebnis.values())


def ist_neu(e: "Eintrag", jetzt_: datetime | None = None) -> bool:
    """Abgeleiteter Chip „neu“: `herkunft.datum` liegt weniger als 24 Stunden zurück und das Ausblenden ist nicht
    gesetzt. `jetzt_` ist für Tests einsetzbar. Ein Datum, das fehlt oder nicht lesbar ist, gibt kein „neu“; ein
    Datum bis eine Stunde in der Zukunft (Uhr) zählt als jetzt."""
    if e.neu_ausgeblendet:
        return False
    try:
        datum = datetime.fromisoformat(e.herkunft.datum)
    except (TypeError, ValueError):
        return False
    alter = (jetzt_ or datetime.now(datum.tzinfo)) - datum
    return -timedelta(hours=1) < alter < NEU_DAUER


# Datenmodell

@dataclass
class Katalogdaten:
    """Verknüpfung mit einem Katalogeintrag (S17)."""

    hersteller: str = ""
    artikelnummer: str = ""
    bezeichnung: str = ""
    groesse: str = ""


def name_aus_katalog(bezeichnung: str, groesse: str) -> str:
    """Name eines Werkzeugs aus Katalogdaten: Bezeichnung mit Größe (S17)."""
    return " ".join(t for t in (bezeichnung.strip(), groesse.strip()) if t)


def katalog_zusammenfuehren(alt: Katalogdaten | None, neu: Katalogdaten | None) -> Katalogdaten | None:
    """Beim Überschreiben: jedes ausgefüllte Feld von `neu` ersetzt das alte, leere Felder behalten den alten Wert."""
    if neu is None:
        return alt
    a = alt or Katalogdaten()
    k = Katalogdaten(neu.hersteller or a.hersteller, neu.artikelnummer or a.artikelnummer,
                     neu.bezeichnung or a.bezeichnung, neu.groesse or a.groesse)
    return None if not any((k.hersteller, k.artikelnummer, k.bezeichnung, k.groesse)) else k


@dataclass
class Herkunft:
    """Woher die Kontur stammt: Foto, Zeitpunkt, Bezug und die Regler der Erkennung (S10, S15)."""

    bild: str = ""
    datum: str = ""                          # ISO-Format, Sekunden genau
    bezug: str = ""
    einstellungen: dict = field(default_factory=dict)
    # Verschiebung der gespeicherten Kontur gegenüber dem Foto in mm, vom Angleichen beim Ersetzen (Block 95)
    versatz_mm: tuple[float, float] = (0.0, 0.0)
    # Eigener Maßstab (F60): Bezugsstrecke in Pixeln des Fotos und ihre Länge, damit Weiterbearbeiten das Foto im
    # selben Maßstab vorbereitet. None bei anderem Bezug.
    strecke: tuple[tuple[float, float], tuple[float, float]] | None = None
    strecke_mm: float | None = None
    # Symmetrie (Block 142): Achse in mm des entzerrten Fotos (wie `kontur_im_foto`, ohne Versatz) und die
    # Arbeitsseite (+1/−1, Vorzeichen in mm), damit Weiterbearbeiten wieder spiegelt. None ohne Achse.
    symmetrie: tuple[tuple[float, float], tuple[float, float], int] | None = None


def _symmetrie_aus_json(daten) -> tuple[tuple[float, float], tuple[float, float], int] | None:
    """Achse und Seite aus `herkunft.symmetrie`; alte Dateien ohne den Schlüssel und Unlesbares ergeben None."""
    if not isinstance(daten, dict):
        return None
    achse = _strecke_aus_json(daten.get("achse"))
    seite = daten.get("seite")
    if achse is None or seite not in (1, -1) or math.dist(*achse) < 1e-6:
        return None
    return achse[0], achse[1], int(seite)


def _strecke_aus_json(daten) -> tuple[tuple[float, float], tuple[float, float]] | None:
    try:
        (x0, y0), (x1, y1) = daten
        strecke = ((float(x0), float(y0)), (float(x1), float(y1)))
    except (TypeError, ValueError):
        return None
    return strecke if np.isfinite(np.array(strecke)).all() else None


def _strecke_mm_aus_json(daten) -> float | None:
    try:
        wert = float(daten)
    except (TypeError, ValueError):
        return None
    return wert if np.isfinite(wert) and wert > 0 else None


def _symmetrie_nach_json(symmetrie) -> dict:
    # ungerundet: die gespeicherte Kontur ist an genau dieser Achse symmetrisch
    return {"achse": [[float(x), float(y)] for x, y in symmetrie[:2]], "seite": int(symmetrie[2])}


@dataclass
class Linie:
    """Linienebene eines Werkzeugs (Block 144): die echte Kontur, die der Einsatz als Linie in den Boden druckt.

    `kontur` steht im Rahmen der Außenkontur (`Eintrag.aussen`: mm des entzerrten Fotos samt `herkunft.versatz_mm`)
    und ist die fertige Linie: Der Offset der Linienebene wirkt nach innen und ist schon enthalten, als
    `einzug_enthalten_mm` (positiv: die Linie liegt so weit innerhalb der Werkzeugkante, negativ: außerhalb). Das gilt
    für erkannte und Hand-Konturen (`hand`) gleich; anders als bei der Tasche kommt im Einsatz nur noch der „Abstand“
    nach innen dazu. `einstellungen` sind die Regler der Linienebene (Schreibweise wie `Herkunft.einstellungen`,
    `offset_mm` ist dort der Einzug), `symmetrie` ihre Achse in mm des Fotos ohne Versatz samt Arbeitsseite (wie
    `Herkunft.symmetrie`)."""

    kontur: Kontur
    hand: bool = False
    einzug_enthalten_mm: float = 0.0
    einstellungen: dict = field(default_factory=dict)
    symmetrie: tuple[tuple[float, float], tuple[float, float], int] | None = None

    def nach_json(self) -> dict:
        daten = {"kontur": kontur_nach_json(self.kontur), "hand": self.hand,
                 "einzug_enthalten_mm": self.einzug_enthalten_mm, "einstellungen": copy.deepcopy(self.einstellungen)}
        if self.symmetrie is not None:
            daten["symmetrie"] = _symmetrie_nach_json(self.symmetrie)
        return daten

    @classmethod
    def aus_json(cls, daten) -> "Linie | None":
        """None, wenn der Block fehlt oder unbrauchbar ist: der Eintrag gilt dann als ohne Linie."""
        if not isinstance(daten, dict):
            return None
        try:
            kontur = kontur_aus_json(daten["kontur"])
            offset = float(daten.get("einzug_enthalten_mm", 0.0) or 0.0)
        except (KeyError, TypeError, ValueError):
            return None
        if not np.isfinite(offset) or offset < 0:       # der Einzug wirkt nur nach innen
            return None
        einstellungen = daten.get("einstellungen")
        return cls(kontur, daten.get("hand") is True, offset,
                   copy.deepcopy(einstellungen) if isinstance(einstellungen, dict) else {},
                   _symmetrie_aus_json(daten.get("symmetrie")))


@dataclass
class Bildlage:
    """Wo `bild.png` liegt: linke untere Ecke des Bildes (Pixelkante, nicht Pixelmitte) in mm, in Koordinaten
    der gespeicherten Kontur, und der Maßstab. Pixel (u, v) mit v nach unten deckt x von
    links + u / px_pro_mm bis links + (u + 1) / px_pro_mm ab, y entsprechend von der Oberkante nach unten."""

    links_mm: float
    unten_mm: float
    px_pro_mm: float

    def nach_json(self) -> dict:
        return {"links_mm": round(self.links_mm, 4), "unten_mm": round(self.unten_mm, 4),
                "px_pro_mm": self.px_pro_mm}

    @classmethod
    def aus_json(cls, daten) -> "Bildlage | None":
        """None bei fehlenden oder unbrauchbaren Angaben: dann gilt die Rückrechnung wie bei alten Einträgen."""
        try:
            lage = cls(float(daten["links_mm"]), float(daten["unten_mm"]), float(daten["px_pro_mm"]))
        except (TypeError, KeyError, ValueError):
            return None
        return lage if lage.px_pro_mm > 0 and np.isfinite([lage.links_mm, lage.unten_mm]).all() else None

    def matrix(self, hoehe_px: int) -> np.ndarray:
        """Affine 2 × 3-Matrix von Bildkoordinaten (Pixelkanten, v nach unten) nach mm (y nach oben)."""
        k = 1.0 / self.px_pro_mm
        return np.array([[k, 0.0, self.links_mm], [0.0, -k, self.unten_mm + hoehe_px * k]])


@dataclass
class Eintrag:
    name: str
    aussen: Kontur
    kategorie: str = OHNE_KATEGORIE
    innen: list[Kontur] = field(default_factory=list)
    hoehe_mm: float | None = None            # wird beim ersten Einsatz abgefragt (S22a)
    hand: bool = False                       # Kontur von Hand angepasst (F59)
    offset_enthalten_mm: float = 0.0         # Offset, den die gespeicherte Kontur schon enthält
    herkunft: Herkunft = field(default_factory=Herkunft)
    katalog: Katalogdaten | None = None
    bildlage: Bildlage | None = None         # Lage von bild.png; None bei alten Einträgen (Rückrechnung)
    standard: dict | None = None             # Formen, Schnittlinien, Zonen für neue Platzierungen (S38)
    tags: list[str] = field(default_factory=list)   # freie Schlagwörter (S11a), nie „neu“
    neu_ausgeblendet: bool = False           # Chip „neu“ von Hand vorzeitig ausgeblendet (S11b)
    linie: Linie | None = None               # Linienebene (Block 144), None ohne
    kennung: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    ordner: Path | None = field(default=None, compare=False)   # gesetzt nach Laden oder Speichern

    @property
    def masse(self) -> tuple[float, float]:
        """Länge und Breite in mm (kleinstes umschließendes Rechteck)."""
        a = abmessungen(kontur_abtasten(self.aussen))
        return a.laenge_mm, a.breite_mm

    @property
    def nicht_verwenden(self) -> bool:
        """Mit dem Tag „nicht mehr verwenden“ markiert (S11b)."""
        return any(tag_schluessel(t) == TAG_NICHT_VERWENDEN for t in self.tags)

    def chips(self, jetzt_: datetime | None = None) -> list[str]:
        """Was als Chip erscheint: zuerst das abgeleitete „neu“, dann die Tags."""
        return ([TAG_NEU] if ist_neu(self, jetzt_) else []) + list(self.tags)

    @property
    def bildpfad(self) -> Path | None:
        if self.ordner is None:
            return None
        pfad = self.ordner / DATEI_BILD
        return pfad if pfad.exists() else None

    @property
    def fotopfad(self) -> Path | None:
        """Herkunftsfoto als Pfad (Block 110): relativ vermerkt gilt es gegenüber dem Bibliotheksordner, absolute Pfade
        älterer Einträge bleiben, wie sie sind. None ohne vermerktes Foto oder, bei relativem Pfad, solange der Eintrag
        noch keinen Ordner hat. Ob die Datei da ist, prüft der Aufrufer."""
        return foto_aufloesen(self.herkunft.bild, self.ordner.parent if self.ordner is not None else None)

    def nach_json(self) -> dict:
        laenge, breite = self.masse
        daten = {
            "format": FORMAT,
            "kennung": self.kennung,
            "name": self.name,
            "kategorie": "" if self.kategorie == OHNE_KATEGORIE else self.kategorie,   # Datei sprachunabhängig
            "laenge_mm": round(laenge, 2),       # nur zum Lesen ohne Programm, beim Laden neu gerechnet
            "breite_mm": round(breite, 2),
            "hoehe_mm": self.hoehe_mm,
            "hand": self.hand,
            "offset_enthalten_mm": self.offset_enthalten_mm,
            "aussen": kontur_nach_json(self.aussen),
            "innen": [kontur_nach_json(k) for k in self.innen],
            "herkunft": {"bild": self.herkunft.bild, "datum": self.herkunft.datum, "bezug": self.herkunft.bezug,
                         "einstellungen": self.herkunft.einstellungen,
                         **({"versatz_mm": [round(v, 4) for v in self.herkunft.versatz_mm]}
                            if any(self.herkunft.versatz_mm) else {}),
                         **({"strecke": [[float(x), float(y)] for x, y in self.herkunft.strecke]}   # ungerundet: die
                            # Bildgröße hängt daran, schon 0,001 px kann sie um 1 px kippen (Pinselstriche fehlen dann)
                            if self.herkunft.strecke is not None else {}),
                         **({"strecke_mm": self.herkunft.strecke_mm} if self.herkunft.strecke_mm is not None
                            else {}),
                         **({"symmetrie": _symmetrie_nach_json(self.herkunft.symmetrie)}
                            if self.herkunft.symmetrie is not None else {})},
            "katalog": None if self.katalog is None else {
                "hersteller": self.katalog.hersteller, "artikelnummer": self.katalog.artikelnummer,
                "bezeichnung": self.katalog.bezeichnung, "groesse": self.katalog.groesse},
            "bild": None if self.bildlage is None else self.bildlage.nach_json(),
            "standard": copy.deepcopy(self.standard),
        }
        if self.tags:
            daten["tags"] = list(self.tags)
        if self.neu_ausgeblendet:
            daten["neu_ausgeblendet"] = True
        if self.linie is not None:
            daten["linie"] = self.linie.nach_json()
        return daten

    @property
    def standard_anzahl(self) -> tuple[int, int, int]:
        """Formen, Schnittlinien und Zonen im Standard (0, 0, 0 ohne)."""
        s = self.standard or {}
        return tuple(len(v) if isinstance(v := s.get(k), list) else 0 for k in STANDARD_SCHLUESSEL)

    @property
    def standard_beschriftungen(self) -> int:
        """Beschriftungen im Standard (S27c); eigener Zähler, `standard_anzahl` bleibt bei drei Werten."""
        v = (self.standard or {}).get("beschriftungen")
        return len(v) if isinstance(v, list) else 0

    @property
    def hat_standard(self) -> bool:
        return any(self.standard_anzahl) or self.standard_beschriftungen > 0

    @classmethod
    def aus_json(cls, daten: dict) -> "Eintrag":
        version = int(daten.get("format", 0))
        if version > FORMAT:
            raise ValueError(tx("bibliothek.fehler.format_neuer", version=version, format=FORMAT))
        if not isinstance(daten.get("name"), str) or not daten["name"].strip():
            raise ValueError(tx("bibliothek.fehler.name_fehlt"))
        if not isinstance(daten.get("kennung"), str) or not daten["kennung"]:
            raise ValueError(tx("bibliothek.fehler.kennung_fehlt"))
        herkunft = daten.get("herkunft") or {}
        katalog = daten.get("katalog")
        hoehe = daten.get("hoehe_mm")
        return cls(
            name=daten["name"],
            aussen=kontur_aus_json(daten["aussen"]),
            kategorie=daten.get("kategorie") or OHNE_KATEGORIE,
            innen=[kontur_aus_json(k) for k in daten.get("innen", [])],
            hoehe_mm=None if hoehe is None else float(hoehe),
            hand=bool(daten.get("hand", False)),
            offset_enthalten_mm=float(daten.get("offset_enthalten_mm", 0.0)),
            herkunft=Herkunft(str(herkunft.get("bild", "")), str(herkunft.get("datum", "")),
                              str(herkunft.get("bezug", "")), dict(herkunft.get("einstellungen") or {}),
                              _versatz_aus_json(herkunft.get("versatz_mm")),
                              _strecke_aus_json(herkunft.get("strecke")),
                              _strecke_mm_aus_json(herkunft.get("strecke_mm")),
                              _symmetrie_aus_json(herkunft.get("symmetrie"))),
            katalog=None if not katalog else Katalogdaten(
                str(katalog.get("hersteller", "")), str(katalog.get("artikelnummer", "")),
                str(katalog.get("bezeichnung", "")), str(katalog.get("groesse", ""))),
            bildlage=Bildlage.aus_json(daten.get("bild")) if daten.get("bild") else None,
            standard=copy.deepcopy(daten["standard"]) if isinstance(daten.get("standard"), dict) else None,
            tags=tags_bereinigen(daten.get("tags")),
            neu_ausgeblendet=daten.get("neu_ausgeblendet") is True,
            linie=Linie.aus_json(daten.get("linie")),
            kennung=daten["kennung"],
        )


def jetzt() -> str:
    return datetime.now().isoformat(timespec="seconds")


_VERBOTEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def ordnername(eintrag: Eintrag) -> str:
    """`<Name>-<Kennung>`, ohne Zeichen, die Windows in Dateinamen verbietet."""
    name = _VERBOTEN.sub("_", eintrag.name).strip().rstrip(". ")[:60].rstrip(". ") or "Werkzeug"
    return f"{name}-{eintrag.kennung}"


def namensschluessel(name: str) -> str:
    """Name zum Vergleichen: Groß- und Kleinschreibung egal, Leerzeichen zusammengefasst."""
    return " ".join(name.split()).casefold()


def freier_name(name: str, vorhandene) -> str:
    """„Name (2)“, „Name (3)“ …: der erste Zusatz, den es unter `vorhandene` noch nicht gibt."""
    belegt = {namensschluessel(n) for n in vorhandene}
    name = " ".join(name.split())
    nummer = 2
    while namensschluessel(f"{name} ({nummer})") in belegt:
        nummer += 1
    return f"{name} ({nummer})"


def _json_schreiben(pfad: Path, daten) -> None:
    """Erst in eine Nachbardatei, dann ersetzen: ein Abbruch hinterlässt keine halbe Datei."""
    dateien.schreiben(pfad, json.dumps(daten, indent=2, ensure_ascii=False), endung=".neu")


def bild_schreiben(pfad: Path, bild: np.ndarray) -> None:
    """PNG schreiben, auch bei Umlauten im Pfad (cv2.imwrite kann das unter Windows nicht)."""
    ok, daten = cv2.imencode(".png", bild)
    if not ok:
        raise OSError(tx("bibliothek.fehler.bild_kodieren", pfad=pfad))
    pfad.write_bytes(daten.tobytes())


def bild_lesen(pfad: Path) -> np.ndarray | None:
    """Bild als BGR oder, mit Alphakanal, als BGRA (8 bit); Graustufen werden BGR."""
    try:
        bild = cv2.imdecode(np.fromfile(str(pfad), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    except OSError:
        return None
    if bild is None:
        return None
    if bild.dtype == np.uint16:
        bild = (bild // 257).astype(np.uint8)
    elif bild.dtype != np.uint8:
        bild = np.clip(bild, 0, 255).astype(np.uint8)
    if bild.ndim == 3 and bild.shape[2] == 1:
        bild = bild[:, :, 0]
    if bild.ndim == 2:
        bild = cv2.cvtColor(bild, cv2.COLOR_GRAY2BGR)
    return bild


# Originalfotos in der Ablage (Block 110)

def _ist_absolut(pfad: Path) -> bool:
    """Auch „/foto.jpg“ ohne Laufwerk zählt als absolut: relativ ist nur, was gegen die Bibliothek aufzulösen ist."""
    return pfad.is_absolute() or bool(pfad.anchor)


def _teile(bild: str) -> tuple[str, ...]:
    return tuple(t for t in bild.replace("\\", "/").split("/") if t not in ("", "."))


def ist_abgelegt(bild: str) -> bool:
    """`herkunft.bild` zeigt schon in die Ablage: relativ, erster Teil `Fotos`, ohne `..`. Ein anderer relativer Pfad
    (etwa aus dem Programmstart mit `foto.jpg`) ist ein Foto außerhalb, gemeint gegenüber dem Arbeitsordner."""
    if not bild or _ist_absolut(Path(bild)):
        return False
    teile = _teile(bild)
    return len(teile) > 1 and teile[0].casefold() == ORDNER_FOTOS.casefold() and ".." not in teile


def _fehlend_schluessel(bild: str) -> str:
    """Schreibweisen desselben fehlenden Fotos (Schrägstrich, Groß und klein) nur einmal protokollieren."""
    return os.path.normcase(os.path.normpath(bild))


def foto_aufloesen(bild: str, bibliotheksordner: Path | None) -> Path | None:
    """`herkunft.bild` als Pfad: absolut wie vermerkt, `Fotos/…` gegenüber `bibliotheksordner` (None ohne Ordner),
    ein anderer relativer Pfad wie früher gegenüber dem Arbeitsordner. Relative Pfade mit `..` gelten nicht (None)."""
    if not bild:
        return None
    pfad = Path(bild)
    if _ist_absolut(pfad):
        return pfad
    if ".." in _teile(bild):
        return None
    if ist_abgelegt(bild):
        return bibliotheksordner / pfad if bibliotheksordner is not None else None
    return pfad


def foto_pruefsumme(pfad: Path) -> str:
    """Die ersten 12 Zeichen von SHA-256 über den Inhalt: Name des Ordners unter `Fotos/`."""
    h = hashlib.sha256()
    with open(pfad, "rb") as datei:
        for stueck in iter(lambda: datei.read(1 << 20), b""):
            h.update(stueck)
    return h.hexdigest()[:FOTO_PRUEFSUMME_ZEICHEN]


def _datei_kopieren(quelle: Path, ziel: Path) -> None:
    """Erst in eine Nachbardatei, dann ersetzen: ein Abbruch hinterlässt keine halbe Kopie."""
    zwischen = ziel.with_name(ziel.name + ".tmp")
    try:
        shutil.copyfile(quelle, zwischen)
        dateien.ersetzen(zwischen, ziel)
    except OSError:
        try:
            zwischen.unlink()
        except OSError:
            pass
        raise


def foto_ablegen(bibliotheksordner: Path, bild: str, pruefsummen: dict | None = None,
                 korrektur_immer: bool = True) -> str:
    """Herkunftsfoto `bild` nach `Fotos/<Prüfsumme>/<Originalname>` kopieren und den Pfad relativ zum
    Bibliotheksordner (mit Schrägstrichen) liefern.

    Ein leerer Pfad oder einer, der schon in die Ablage zeigt (`ist_abgelegt`), kommt unverändert zurück, ohne die
    Platte anzufassen. Ein anderer relativer Pfad gilt gegenüber dem Arbeitsordner; mit `..` wirft er ValueError. Liegt
    das Foto schon in `Fotos/` dieser Bibliothek (Weiterbearbeiten öffnet die Kopie), wird nur relativ gemacht: keine
    Prüfsumme, keine Kopie auf sich selbst. Gibt es die Kopie schon, bleibt sie. Die Korrektur daneben
    (`<Stamm>.korrektur.png`) wird überschrieben, wenn das Original eine hat; mit `korrektur_immer=False` (Nachziehen)
    nur, wenn die Fotokopie neu ist oder die Korrektur des Originals jünger. Scheitert nur die Korrektur, zählt das Foto
    trotzdem als abgelegt. Die Korrektur der Linienebene (`<Stamm>.korrektur_linie.png`, Block 144) kommt genauso mit.
    Wirft OSError, wenn das Foto fehlt oder sich nicht kopieren lässt. `pruefsummen` merkt sich
    die Prüfsumme je Quellpfad, Änderungszeit und Größe."""
    if not bild or ist_abgelegt(bild):
        return bild
    quelle = Path(bild)
    if not _ist_absolut(quelle):
        if ".." in _teile(bild):
            raise ValueError(tx("bibliothek.fehler.fotopfad_relativ", pfad=bild))
        quelle = quelle.absolute()
    try:
        relativ = quelle.resolve().relative_to(Path(bibliotheksordner).resolve())
    except (ValueError, OSError):
        relativ = None
    if relativ is not None and ist_abgelegt(relativ.as_posix()):
        return relativ.as_posix()
    return _foto_kopieren(quelle, Path(bibliotheksordner) / ORDNER_FOTOS, pruefsummen, korrektur_immer)


def _foto_kopieren(quelle: Path, fotos: Path, pruefsummen: dict | None, korrektur_immer: bool) -> str:
    if not quelle.is_file():
        raise FileNotFoundError(tx("bibliothek.fehler.foto_fehlt", pfad=quelle))
    st = quelle.stat()
    schluessel = (str(quelle), st.st_mtime_ns, st.st_size)
    summe = pruefsummen.get(schluessel) if pruefsummen is not None else None
    if summe is None:
        summe = foto_pruefsumme(quelle)
        if pruefsummen is not None:
            pruefsummen[schluessel] = summe
    ordner = fotos / summe
    ziel = ordner / quelle.name
    ordner.mkdir(parents=True, exist_ok=True)
    neu = not ziel.exists()
    if neu:
        _datei_kopieren(quelle, ziel)
    for korrektur, korrektur_ziel in zip(Korrektur.dateipfade(quelle), Korrektur.dateipfade(ziel)):
        try:
            if korrektur.is_file() and (korrektur_immer or neu or not korrektur_ziel.exists()
                                        or korrektur.stat().st_mtime_ns > korrektur_ziel.stat().st_mtime_ns):
                _datei_kopieren(korrektur, korrektur_ziel)
        except OSError as fehler:
            log.warning("Bibliothek: Korrektur %s zu %s nicht kopiert: %s", korrektur.name, quelle, fehler)
    return f"{ORDNER_FOTOS}/{summe}/{quelle.name}"


# Unbenutzte Fotos aufräumen (Block 122)

_HASH_ORDNER = re.compile(rf"[0-9a-f]{{{FOTO_PRUEFSUMME_ZEICHEN}}}")


@dataclass
class Fotofund:
    """Ergebnis von `unbenutzte_fotos`: Dateien unter `Fotos/<Prüfsumme>/`, auf die nichts mehr verweist (Fotos und
    ihre Korrekturen), ihre Größe in Bytes und Dateien, die sich nicht lesen ließen. Mit Fehlern darf nichts
    aufgeräumt werden: das Foto eines unlesbaren Eintrags sähe sonst unbenutzt aus."""
    dateien: list[Path] = field(default_factory=list)
    groesse: int = 0
    fehler: list[str] = field(default_factory=list)


def _pfad_schluessel(pfad: Path | str) -> str:
    """Vergleich ohne Rücksicht auf Groß und klein und Schrägstriche (Windows). `realpath` löst Junctions,
    Verknüpfungen und `..` auf, damit Verweise und gefundene Dateien denselben Schlüssel bekommen."""
    return os.path.normcase(os.path.realpath(str(pfad)))


def _verweise_sammeln(daten, bibliotheksordner: Path, ziel: set[str]) -> None:
    """Jeden Text in einer JSON-Struktur, der in die Ablage zeigt (`Fotos/…`) oder ein absoluter Pfad ist, als
    Schlüssel merken. Absichtlich großzügig: auch Stände in Einsätzen (Block 109) oder künftige Felder zählen."""
    if isinstance(daten, dict):
        for wert in daten.values():
            _verweise_sammeln(wert, bibliotheksordner, ziel)
    elif isinstance(daten, list):
        for wert in daten:
            _verweise_sammeln(wert, bibliotheksordner, ziel)
    elif isinstance(daten, str) and daten and (ist_abgelegt(daten) or _ist_absolut(Path(daten))):
        try:
            pfad = foto_aufloesen(daten, bibliotheksordner)
        except (OSError, ValueError):
            pfad = None
        if pfad is not None:
            ziel.add(_pfad_schluessel(pfad))


def _json_verweise(datei: Path, bibliotheksordner: Path, ziel: set[str], fehler: list[str]) -> None:
    try:
        _verweise_sammeln(json.loads(datei.read_text(encoding="utf-8")), bibliotheksordner, ziel)
    except (OSError, ValueError) as grund:
        fehler.append(f"{datei}: {grund}")


def unbenutzte_fotos(bibliotheksordner: Path, weitere_ordner=(), verweise=()) -> Fotofund:
    """Dateien unter `Fotos/<12 Hex-Zeichen>/`, auf die kein Werkzeug der Bibliothek verweist (Block 122).

    Gelesen wird frisch von der Platte: jede `werkzeug.json` der Bibliothek und jede JSON unter `weitere_ordner`
    (Einsätze mit übernommenem Stand, Block 109). `verweise` sind Pfade, die das Programm nur im Speicher hält: Fotos
    aus dem Verlauf (Rückgängig nach dem Löschen legt den Eintrag mit demselben `herkunft.bild` wieder an) und das
    offene Foto der Erfassung. Die Korrekturen `<Stamm>.korrektur.png` und `<Stamm>.korrektur_linie.png` (Block 144)
    folgen ihrem Foto. Dateien direkt in `Fotos/`
    oder in anderen Unterordnern sind fremd und bleiben unberührt."""
    bib = Path(bibliotheksordner)
    fund = Fotofund()
    fotos = bib / ORDNER_FOTOS
    if not fotos.is_dir():
        return fund
    genutzt: set[str] = set()
    try:
        unterordner = sorted(p for p in bib.iterdir() if p.is_dir() and p.name.casefold() != ORDNER_FOTOS.casefold())
    except OSError as grund:
        fund.fehler.append(f"{bib}: {grund}")
        return fund
    for ordner in unterordner:
        datei = ordner / DATEI_WERKZEUG
        if datei.exists():
            _json_verweise(datei, bib, genutzt, fund.fehler)
    def unlesbar(grund: OSError) -> None:
        fund.fehler.append(f"{grund.filename or grund}: {grund.strerror or grund}")
    for ordner in weitere_ordner:
        ordner = Path(ordner)
        if ordner.is_dir():
            # os.walk statt rglob: ein unlesbarer Unterordner wird als Fehler gemeldet, nicht still übersprungen
            for wurzel, namen, dateinamen in os.walk(ordner, onerror=unlesbar):
                namen.sort()
                for name in sorted(dateinamen):
                    if name.casefold().endswith(".json"):
                        _json_verweise(Path(wurzel) / name, bib, genutzt, fund.fehler)
    for v in verweise:
        if v:
            try:
                pfad = foto_aufloesen(str(v), bib)
            except (OSError, ValueError) as grund:
                fund.fehler.append(f"{v}: {grund}")
                continue
            if pfad is not None:
                genutzt.add(_pfad_schluessel(pfad))
    korrekturen = {_pfad_schluessel(k) for p in genutzt for k in Korrektur.dateipfade(p)}
    try:
        hash_ordner = sorted(o for o in fotos.iterdir()
                             if o.is_dir() and _HASH_ORDNER.fullmatch(o.name.casefold()))
    except OSError as grund:
        fund.fehler.append(f"{fotos}: {grund}")
        return fund
    for ordner in hash_ordner:
        try:
            inhalt = sorted(ordner.iterdir())
        except OSError as grund:
            fund.fehler.append(f"{ordner}: {grund}")
            continue
        for datei in inhalt:
            try:
                schluessel = _pfad_schluessel(datei)
                if datei.is_file() and schluessel not in genutzt and schluessel not in korrekturen:
                    fund.groesse += datei.stat().st_size
                    fund.dateien.append(datei)
            except OSError as grund:
                fund.fehler.append(f"{datei}: {grund}")
    return fund


def in_papierkorb(pfad: Path) -> bool:
    """Datei mit `QFile.moveToTrash` in den Papierkorb von Windows verschieben, nicht löschen. False, wenn das nicht
    geht; dann bleibt die Datei liegen."""
    from PySide6.QtCore import QFile
    ergebnis = QFile.moveToTrash(str(pfad))
    return bool(ergebnis[0] if isinstance(ergebnis, tuple) else ergebnis)


def fotos_aufraeumen(dateien, bibliotheksordner: Path,
                     papierkorb: Callable[[Path], bool] | None = None) -> tuple[list[Path], list[str]]:
    """Dateien aus `unbenutzte_fotos` in den Papierkorb verschieben und leere Prüfsummen-Ordner danach entfernen.
    Nur Dateien unter `Fotos/<Prüfsumme>/` werden angefasst. Was nicht in den Papierkorb geht, bleibt liegen (nie
    endgültig löschen). Liefert die verschobenen Dateien und die Fehler."""
    papierkorb = papierkorb or in_papierkorb
    fotos = _pfad_schluessel(Path(bibliotheksordner) / ORDNER_FOTOS)
    verschoben: list[Path] = []
    fehler: list[str] = []
    ordner: set[Path] = set()
    for datei in dateien:
        datei = Path(datei)
        eltern = datei.parent
        if _pfad_schluessel(eltern.parent) != fotos or not _HASH_ORDNER.fullmatch(eltern.name.casefold()):
            fehler.append(tx("bibliothek.fehler.nicht_in_fotos", datei=datei))
            continue
        try:
            if papierkorb(datei):
                verschoben.append(datei)
                ordner.add(eltern)
            else:
                fehler.append(tx("bibliothek.fehler.nicht_im_papierkorb", datei=datei))
        except Exception as grund:                  # noqa: BLE001 – eine Datei hält die übrigen nicht auf
            fehler.append(f"{datei}: {grund}")
    for eltern in sorted(ordner):
        try:
            if eltern.is_dir() and not any(eltern.iterdir()):
                eltern.rmdir()
        except OSError as grund:
            fehler.append(f"{eltern}: {grund}")
    if verschoben:
        log.info("Bibliothek: %d unbenutzte Fotos in den Papierkorb verschoben", len(verschoben))
    return verschoben, fehler


# Bild unter der Kontur (S39a)

def kontur_nach_bild(punkte_mm: np.ndarray, lage: Bildlage, hoehe_px: int) -> np.ndarray:
    """Punkte in mm in Bildkoordinaten mit Pixelmitte auf ganzen Zahlen (wie OpenCV)."""
    p = np.asarray(punkte_mm, dtype=float).reshape(-1, 2)
    u = (p[:, 0] - lage.links_mm) * lage.px_pro_mm - 0.5
    v = hoehe_px - (p[:, 1] - lage.unten_mm) * lage.px_pro_mm - 0.5
    return np.stack([u, v], axis=1)


def freistellen(bild: np.ndarray, kontur: Kontur, lage: Bildlage, rand_mm: float = BILD_FREI_RAND_MM) -> np.ndarray:
    """BGRA-Kopie: deckend innerhalb der Außenkontur plus `rand_mm`, sonst transparent. Ein vorhandener
    Alphakanal bleibt, wo er schon transparent ist (Fläche außerhalb des Fotos)."""
    hoehe, breite = bild.shape[:2]
    maske = np.zeros((hoehe, breite), np.uint8)
    px = kontur_nach_bild(kontur_abtasten(kontur), lage, hoehe)
    cv2.fillPoly(maske, [np.round(px * 16).astype(np.int32)], 255, lineType=cv2.LINE_8, shift=4)
    abstand = cv2.distanceTransform(255 - maske, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    alpha = np.where(abstand <= rand_mm * lage.px_pro_mm, 255, 0).astype(np.uint8)
    if bild.shape[2] == 4:
        ergebnis = bild.copy()
        ergebnis[:, :, 3] = np.minimum(ergebnis[:, :, 3], alpha)
    else:
        ergebnis = cv2.cvtColor(bild, cv2.COLOR_BGR2BGRA)
        ergebnis[:, :, 3] = alpha
    return ergebnis


def bildlage_zurueckrechnen(eintrag: Eintrag, breite_px: int, hoehe_px: int) -> tuple[Bildlage, bool]:
    """Lage und Maßstab eines alten Bildausschnitts (vor S39a) und ob er am Fotorand beschnitten scheint.

    Der alte Ausschnitt lag um die Kontur der Erkennung mit Offset plus 5 mm Rand. Gespeichert ist bei
    erkannten Konturen die Kontur ohne Offset; der Offset steht in den Reglern der Herkunft. Eine Hand-Kontur
    (F59) ist genau die damals verwendete Kontur. War die längste Seite unter 800 px, wurde nicht verkleinert
    und der Maßstab ist der der Erkennung. Sonst zählen Breite und Höhe zusammen. Weichen die Maßstäbe aus Breite
    und Höhe ab, ist eine Seite am Fotorand beschnitten; dann gilt der größere, die beschnittene Seite ergibt nur
    einen zu kleinen. Die Bildmitte liegt auf der Mitte des Rahmens. Die damalige Kontur wurde getrennt
    vereinfacht, ihr Rahmen weicht um einige Zehntel mm ab.
    """
    p = kontur_abtasten(eintrag.aussen)
    rand = BILD_RAND_ALT_MM
    if not eintrag.hand:
        try:
            rand += float(eintrag.herkunft.einstellungen.get("offset_mm", 0.0) or 0.0)
        except (TypeError, ValueError, AttributeError):
            pass
    mini, maxi = p.min(axis=0) - rand, p.max(axis=0) + rand
    soll_b, soll_h = float(maxi[0] - mini[0]), float(maxi[1] - mini[1])
    sx, sy = breite_px / soll_b, hoehe_px / soll_h
    beschnitten = abs(sx / sy - 1.0) > BILD_SEITEN_TOLERANZ
    if max(breite_px, hoehe_px) < BILD_MAX_PX_ALT:
        massstab = float(PX_PRO_MM)
    elif beschnitten:
        massstab = max(sx, sy)
    else:                                    # Summe beider Seiten: die lange zählt mehr, ihr Fehler ist kleiner
        massstab = (breite_px + hoehe_px) / (soll_b + soll_h)
    mitte = (mini + maxi) / 2
    return Bildlage(float(mitte[0] - breite_px / massstab / 2), float(mitte[1] - hoehe_px / massstab / 2),
                    massstab), beschnitten


@dataclass
class Ueberlagerung:
    """Freigestelltes Bild eines Eintrags mit Lage; `hinweis` nennt eine mögliche Ungenauigkeit."""

    bild: np.ndarray                         # BGRA
    lage: Bildlage
    hinweis: str = ""


def bild_fuer_ueberlagerung(eintrag: Eintrag) -> Ueberlagerung | None:
    """Bild des Eintrags freigestellt, mit Lage; None ohne Bild. Alte Einträge werden zurückgerechnet und
    freigestellt, ohne die Datei zu ändern."""
    pfad = eintrag.bildpfad
    bild = bild_lesen(pfad) if pfad is not None else None
    if bild is None or bild.size == 0:
        return None
    hoehe, breite = bild.shape[:2]
    hinweis = ""
    lage = eintrag.bildlage
    if lage is None:
        lage, beschnitten = bildlage_zurueckrechnen(eintrag, breite, hoehe)
        if beschnitten:
            hinweis = tx("bibliothek.hinweis.bild_beschnitten")
    if bild.shape[2] == 3 or eintrag.bildlage is None:
        bild = freistellen(bild, eintrag.aussen, lage)
    return Ueberlagerung(bild, lage, hinweis)


class Bibliothek:
    """Alle Einträge eines Bibliotheksordners. Jede Änderung wird sofort auf die Platte geschrieben.

    Jede Änderung meldet sich bei `beobachter` mit den betroffenen Kennungen und der Art (S76); die Oberfläche
    hängt dort ihr Signal an. Innerhalb von `sammeln` kommt die Meldung einmal am Ende."""

    def __init__(self, ordner: str | Path) -> None:
        self.ordner = Path(ordner)
        self.eintraege: dict[str, Eintrag] = {}
        self.listen: dict[str, list[str]] = {n: [] for n in LISTEN if n != "artikelnummer"}
        self.artikelnummern: dict[str, list[str]] = {}   # gespeicherte Nummern je Hersteller (S83)
        self.fehler: list[str] = []          # beim Laden übersprungene Dateien mit Grund
        self.beobachter: Callable[[list[str], str], None] | None = None
        self._tiefe = 0                      # verschachtelte `sammeln`
        self._gesammelt: list[tuple[list[str], str]] = []
        self._sammelart: str | None = None
        self._fotos_fehlend: set[str] = set()   # schon gemeldete fehlende Herkunftsfotos (Block 110)
        self._pruefsummen: dict[tuple, str] = {}   # (Pfad, Änderungszeit, Größe) -> Prüfsumme
        # Rückruf beim ersten Nachziehen (True) und danach (False), etwa für den Wartecursor; das Modell kennt kein Qt
        self.warten: Callable[[bool], None] | None = None

    @property
    def kategorien(self) -> list[str]:
        """Gespeicherte Kategorien in ihrer Reihenfolge (ohne „Ohne Kategorie“)."""
        return self.listen["kategorie"]

    @kategorien.setter
    def kategorien(self, werte: list[str]) -> None:
        self.listen["kategorie"] = werte

    # Änderungsmeldung (S76)

    def _melden(self, kennungen: list[str], art: str) -> None:
        if self._tiefe:
            self._gesammelt.append((list(kennungen), art))
        elif self.beobachter is not None:
            self.beobachter(list(kennungen), art)

    @contextmanager
    def sammeln(self, art: str | None = None) -> Iterator[None]:
        """Meldungen bündeln: eine Meldung am Ende, auch wenn dazwischen etwas scheitert (was geschrieben ist,
        ist geschrieben). `art` des äußersten Blocks gilt; ohne sie die gemeinsame Art oder „mehrere“."""
        if self._tiefe == 0:
            self._gesammelt = []
            self._sammelart = art
        self._tiefe += 1
        try:
            yield
        finally:
            self._tiefe -= 1
            if self._tiefe == 0 and self._gesammelt:
                kennungen: list[str] = []
                for teil, _art in self._gesammelt:
                    kennungen += [k for k in teil if k not in kennungen]
                arten = {a for _teil, a in self._gesammelt}
                gesamt = self._sammelart or (arten.pop() if len(arten) == 1 else "mehrere")
                self._gesammelt = []
                if self.beobachter is not None:
                    self.beobachter(kennungen, gesamt)

    @classmethod
    def oeffnen(cls, ordner: str | Path) -> "Bibliothek":
        """Ordner öffnen (und bei Bedarf anlegen), Kategorien und alle Einträge laden."""
        bib = cls(ordner)
        bib.ordner.mkdir(parents=True, exist_ok=True)
        bib.laden()
        return bib

    # Laden und Speichern

    def laden(self) -> None:
        """Alles neu von der Platte; meldet sich als „geladen“ ohne Kennungen (alles kann sich geändert haben)."""
        with self.sammeln("geladen"):
            self._einlesen()
            self._melden([], "geladen")

    def _einlesen(self) -> None:
        self.eintraege.clear()
        self.fehler.clear()
        self._listen_laden()
        neue_kategorien = False
        nachgezogen = [0, 0.0]                                # Anzahl, Startzeit (für Wartecursor und Protokoll)
        for unterordner in sorted(p for p in self.ordner.iterdir() if p.is_dir()):
            if unterordner.name.casefold() == ORDNER_FOTOS.casefold():
                continue                                      # Kopien der Herkunftsfotos, kein Werkzeug
            datei = unterordner / DATEI_WERKZEUG
            if not datei.exists():
                continue
            try:
                daten = json.loads(datei.read_text(encoding="utf-8"))
                eintrag = Eintrag.aus_json(daten)
            except (OSError, ValueError, KeyError, TypeError) as fehler:
                self.fehler.append(f"{datei}: {fehler}")
                continue
            if eintrag.kennung in self.eintraege:
                self.fehler.append(tx("bibliothek.fehler.kennung_doppelt", datei=datei, kennung=eintrag.kennung))
                continue
            eintrag.ordner = unterordner
            self.eintraege[eintrag.kennung] = eintrag
            self._foto_nachziehen(eintrag, datei, daten, nachgezogen)
            if eintrag.kategorie not in self.kategorien and eintrag.kategorie != OHNE_KATEGORIE:
                self.kategorien.append(eintrag.kategorie)     # von Hand eingetragene Kategorie übernehmen
                neue_kategorien = True
        if nachgezogen[1]:
            if self.warten is not None:
                self.warten(False)
            if nachgezogen[0]:
                log.info("Bibliothek: %d Fotos nachgezogen in %.1f s", nachgezogen[0],
                         time.monotonic() - nachgezogen[1])
        if neue_kategorien:
            self._listen_speichern()

    def _foto_nachziehen(self, eintrag: Eintrag, datei: Path, daten: dict, nachgezogen: list) -> None:
        """Älterer Eintrag mit Fotopfad außerhalb der Ablage (Block 110): Foto einmal in `Fotos/` kopieren und nur
        `herkunft.bild` in der JSON umschreiben (sicher, über eine Nachbardatei). Kein Umbenennen, keine Meldung, kein
        Verlaufsschritt. Ein Pfad in die Ablage kostet nichts; nur Bilddateien (`FOTO_ENDUNGEN`); ein fehlendes Foto
        wird einmal je Sitzung protokolliert. Die Korrektur kommt nur mit, wenn sie neuer ist als die an der Kopie."""
        bild = eintrag.herkunft.bild
        if (not bild or ist_abgelegt(bild) or Path(bild).suffix.casefold() not in FOTO_ENDUNGEN
                or _fehlend_schluessel(bild) in self._fotos_fehlend):
            return
        if not nachgezogen[1]:
            nachgezogen[1] = time.monotonic()
            if self.warten is not None:
                self.warten(True)
        try:
            relativ = foto_ablegen(self.ordner, bild, self._pruefsummen, korrektur_immer=False)
        except (OSError, ValueError) as fehler:
            self._fotos_fehlend.add(_fehlend_schluessel(bild))
            if isinstance(fehler, FileNotFoundError):
                log.warning("Bibliothek: Herkunftsfoto von „%s“ fehlt, Eintrag unverändert: %s", eintrag.name, bild)
            else:
                log.warning("Bibliothek: Herkunftsfoto von „%s“ nicht übernommen: %s", eintrag.name, fehler)
            return
        if relativ == bild:
            return
        herkunft = daten.get("herkunft")
        daten["herkunft"] = {**(herkunft if isinstance(herkunft, dict) else {}), "bild": relativ}
        try:
            _json_schreiben(datei, daten)
        except OSError as fehler:
            self._fotos_fehlend.add(_fehlend_schluessel(bild))   # nicht bei jedem Neuladen wieder versuchen
            log.warning("Bibliothek: %s nicht umgeschrieben, Foto liegt schon unter %s: %s", datei, relativ, fehler)
            return
        eintrag.herkunft = replace(eintrag.herkunft, bild=relativ)
        nachgezogen[0] += 1
        log.info("Bibliothek: Herkunftsfoto von „%s“ in die Ablage kopiert: %s -> %s", eintrag.name, bild, relativ)

    def foto_uebernehmen(self, eintrag: Eintrag) -> None:
        """Herkunftsfoto eines Eintrags nach `Fotos/` kopieren und `herkunft.bild` relativ setzen (Block 110). Läuft bei
        jedem `speichern`; ein Pfad in die Ablage oder ein schon als fehlend gemerktes Foto kostet nichts (kein Zugriff
        auf die Platte, wichtig bei Netzpfaden). Fehlt das Foto oder scheitert das Kopieren, bleibt der Pfad stehen und
        das Speichern geht weiter."""
        bild = eintrag.herkunft.bild
        if not bild or ist_abgelegt(bild) or _fehlend_schluessel(bild) in self._fotos_fehlend:
            return
        try:
            relativ = foto_ablegen(self.ordner, bild, self._pruefsummen)
        except (OSError, ValueError) as fehler:
            self._fotos_fehlend.add(_fehlend_schluessel(bild))
            log.warning("Bibliothek: Herkunftsfoto von „%s“ nicht übernommen: %s", eintrag.name, fehler)
            return
        if relativ != bild:
            eintrag.herkunft = replace(eintrag.herkunft, bild=relativ)

    def _listen_laden(self) -> None:
        """`listen.json` lesen. Gibt es sie noch nicht, kommen die Kategorien aus `kategorien.json` (oder die
        Startliste) und die Datei wird angelegt; `kategorien.json` bleibt unverändert liegen (Block 76)."""
        datei = self.ordner / DATEI_LISTEN
        self.listen = {n: [] for n in LISTEN if n != "artikelnummer"}
        self.artikelnummern = {}
        if datei.exists():
            try:
                daten = json.loads(datei.read_text(encoding="utf-8"))
                if not isinstance(daten, dict):
                    raise ValueError(tx("bibliothek.fehler.kein_objekt"))
                self._listen_uebernehmen(daten)
            except (OSError, ValueError) as fehler:
                self.fehler.append(tx("bibliothek.fehler.startliste", datei=datei, fehler=fehler))
                self.kategorien = list(STARTKATEGORIEN)
            return
        alt = self.ordner / DATEI_KATEGORIEN
        self.kategorien = list(STARTKATEGORIEN)
        if alt.exists():
            try:
                daten = json.loads(alt.read_text(encoding="utf-8"))
                liste = daten.get("kategorien", []) if isinstance(daten, dict) else daten
                self.kategorien = _bereinigt([str(k) for k in liste if not ist_ohne_kategorie_schluessel(k)])
            except (OSError, ValueError, AttributeError, TypeError) as fehler:
                self.fehler.append(tx("bibliothek.fehler.startliste", datei=alt, fehler=fehler))
        self._listen_speichern()

    def _listen_uebernehmen(self, daten: dict) -> None:
        for name in ("kategorie", "hersteller", "bezeichnung", "tag"):
            roh = daten.get(name, [])
            werte = [str(w) for w in roh] if isinstance(roh, list) else []
            if name == "kategorie":
                self.listen[name] = _bereinigt([w for w in werte if not ist_ohne_kategorie_schluessel(w)])
            elif name == "tag":
                self.listen[name] = tags_bereinigen(werte)
            else:
                self.listen[name] = _bereinigt(werte)
        nummern = daten.get("artikelnummer", {})
        if isinstance(nummern, dict):
            for hersteller, liste in nummern.items():
                h = " ".join(str(hersteller).split())
                if h and isinstance(liste, list):
                    self.artikelnummern[h] = _bereinigt([str(n) for n in liste])

    def _listen_speichern(self) -> None:
        _json_schreiben(self.ordner / DATEI_LISTEN, {
            "format": FORMAT, "kategorie": self.kategorien, "hersteller": self.listen["hersteller"],
            "artikelnummer": self.artikelnummern, "bezeichnung": self.listen["bezeichnung"],
            "tag": self.listen["tag"]})

    def speichern(self, eintrag: Eintrag, bild: np.ndarray | None = None, art: str = "gespeichert") -> Eintrag:
        """Eintrag anlegen oder aktualisieren; der Ordner folgt dem Namen. Mit `bild` wird auch das Bild ersetzt.
        Ein Herkunftsfoto mit absolutem Pfad kommt dabei nach `Fotos/` (`foto_uebernehmen`, Block 110)."""
        if eintrag.kategorie != OHNE_KATEGORIE and eintrag.kategorie not in self.kategorien:
            raise BibliotheksFehler(tx("bibliothek.fehler.kategorie_unbekannt", kategorie=eintrag.kategorie))
        ziel = self.ordner / ordnername(eintrag)
        alt = self.eintraege.get(eintrag.kennung)
        bisher = alt.ordner if alt is not None else eintrag.ordner
        if bisher is not None and bisher.exists() and bisher != ziel:
            dateien.umbenennen(bisher, ziel)
        ziel.mkdir(parents=True, exist_ok=True)
        self.foto_uebernehmen(eintrag)
        _json_schreiben(ziel / DATEI_WERKZEUG, eintrag.nach_json())
        if bild is not None:
            bild_schreiben(ziel / DATEI_BILD, bild)
        eintrag.ordner = ziel
        self.eintraege[eintrag.kennung] = eintrag
        self._melden([eintrag.kennung], art)
        return eintrag

    # Einträge bearbeiten

    def eintrag(self, kennung: str) -> Eintrag:
        try:
            return self.eintraege[kennung]
        except KeyError:
            raise BibliotheksFehler(tx("bibliothek.fehler.kein_eintrag", kennung=kennung)) from None

    def umbenennen(self, kennung: str, name: str) -> Eintrag:
        if not name.strip():
            raise BibliotheksFehler(tx("bibliothek.fehler.name_leer"))
        e = self.eintrag(kennung)
        e.name = name.strip()
        return self.speichern(e, art="umbenannt")

    def kategorie_setzen(self, kennung: str, kategorie: str) -> Eintrag:
        e = self.eintrag(kennung)
        e.kategorie = kategorie
        return self.speichern(e, art="kategorie")

    def tags_setzen(self, kennung: str, tags) -> Eintrag:
        """Tags des Eintrags ersetzen (bereinigt, siehe `tags_bereinigen`)."""
        e = self.eintrag(kennung)
        e.tags = tags_bereinigen(tags)
        return self.speichern(e, art="tags")

    def neu_ausblenden(self, kennung: str, ausgeblendet: bool = True) -> Eintrag:
        """Chip „neu“ vorzeitig aus- oder wieder einblenden (S11b)."""
        e = self.eintrag(kennung)
        e.neu_ausgeblendet = bool(ausgeblendet)
        return self.speichern(e, art="tags")

    def loeschen(self, kennung: str) -> None:
        """Eintrag samt Ordner löschen. Gelöscht wird nur ein Unterordner der Bibliothek."""
        e = self.eintrag(kennung)
        if e.ordner is not None and e.ordner.exists():
            if e.ordner.resolve().parent != self.ordner.resolve():
                raise BibliotheksFehler(tx("bibliothek.fehler.nicht_in_bibliothek", ordner=e.ordner))
            shutil.rmtree(e.ordner)
        del self.eintraege[kennung]
        self._melden([kennung], "geloescht")

    def mit_namen(self, name: str) -> Eintrag | None:
        """Eintrag gleichen Namens (Groß/Klein und Leerzeichen egal); bei mehreren der nach Kennung erste."""
        schluessel = namensschluessel(name)
        treffer = sorted((e for e in self.eintraege.values() if namensschluessel(e.name) == schluessel),
                         key=lambda e: e.kennung)
        return treffer[0] if treffer else None

    def nach_kategorie(self, kategorie: str) -> list[Eintrag]:
        return sorted((e for e in self.eintraege.values() if e.kategorie == kategorie), key=lambda e: e.name.lower())

    # Kategorien (S16)

    def kategorie_anlegen(self, name: str, position: int | None = None) -> None:
        """Neue Kategorie am Ende, mit `position` an dieser Stelle (Rückgängig nach dem Löschen)."""
        name = " ".join(name.split())
        if not name:
            raise BibliotheksFehler(tx("bibliothek.fehler.kategorie_name_leer"))
        if ist_ohne_kategorie(name) or name.casefold() in {k.casefold() for k in self.kategorien}:
            raise BibliotheksFehler(tx("bibliothek.fehler.kategorie_gibt_es", kategorie=name))
        if position is None:
            self.kategorien.append(name)
        else:
            self.kategorien.insert(max(0, min(position, len(self.kategorien))), name)
        self._listen_speichern()
        self._melden([], "kategorie")

    def kategorie_umbenennen(self, alt: str, neu: str) -> int:
        """Benennt die Kategorie um; die Einträge folgen. Gibt die Zahl der betroffenen Einträge zurück."""
        neu = " ".join(neu.split())
        if alt not in self.kategorien:
            raise BibliotheksFehler(tx("bibliothek.fehler.kategorie_gibt_es_nicht", kategorie=alt))
        if (ist_ohne_kategorie(neu)
                or (neu.casefold() in {k.casefold() for k in self.kategorien} and neu.casefold() != alt.casefold())):
            raise BibliotheksFehler(tx("bibliothek.fehler.kategorie_nicht_moeglich", kategorie=neu))
        betroffen = self.nach_kategorie(alt)
        with self.sammeln("kategorie"):
            self.kategorien[self.kategorien.index(alt)] = neu
            self._listen_speichern()
            self._melden([], "kategorie")
            for e in betroffen:
                e.kategorie = neu
                self.speichern(e, art="kategorie")
        return len(betroffen)

    def kategorie_loeschen(self, name: str) -> int:
        """Die Einträge der Kategorie kommen nach „Ohne Kategorie“; gibt ihre Zahl zurück."""
        if name not in self.kategorien:
            raise BibliotheksFehler(tx("bibliothek.fehler.kategorie_gibt_es_nicht", kategorie=name))
        betroffen = self.nach_kategorie(name)
        with self.sammeln("kategorie"):
            for e in betroffen:
                e.kategorie = OHNE_KATEGORIE
                self.speichern(e, art="kategorie")
            self.kategorien.remove(name)
            self._listen_speichern()
            self._melden([], "kategorie")
        return len(betroffen)

    # Listen für Kategorie, Hersteller, Artikelnummer, Bezeichnung und Tag (S83)

    @staticmethod
    def _liste_pruefen(liste: str) -> None:
        if liste not in LISTEN:
            raise BibliotheksFehler(tx("bibliothek.fehler.liste_unbekannt", liste=liste))

    @staticmethod
    def _art(liste: str) -> str:
        return {"kategorie": "kategorie", "tag": "tags"}.get(liste, "katalog")

    @staticmethod
    def _feldwerte(e: Eintrag, liste: str) -> list[str]:
        if liste == "kategorie":
            return [e.kategorie] if e.kategorie != OHNE_KATEGORIE else []
        if liste == "tag":
            return list(e.tags)
        return [getattr(e.katalog, liste)] if e.katalog is not None else []

    def _nummernschluessel(self, hersteller: str) -> str | None:
        """Schlüssel in `artikelnummern`, der zu diesem Hersteller gehört (ohne Groß-/Kleinschreibung)."""
        h = tag_schluessel(hersteller)
        return next((k for k in self.artikelnummern if tag_schluessel(k) == h), None)

    def betroffene(self, liste: str, wert: str, hersteller: str = "") -> list[str]:
        """Kennungen der Werkzeuge, die diesen Wert in dieser Liste haben (ohne Groß-/Kleinschreibung); bei
        Artikelnummer nur die mit diesem Hersteller."""
        self._liste_pruefen(liste)
        w, h = tag_schluessel(wert), tag_schluessel(hersteller)
        treffer = []
        for e in sorted(self.eintraege.values(), key=lambda e: e.kennung):
            if liste == "artikelnummer" and (e.katalog is None or tag_schluessel(e.katalog.hersteller) != h):
                continue
            if any(tag_schluessel(v) == w for v in self._feldwerte(e, liste)):
                treffer.append(e.kennung)
        return treffer

    def listenwert_zaehlen(self, liste: str, wert: str, hersteller: str = "") -> int:
        """Zahl der Werkzeuge, die den Wert verwenden (für die Bestätigung vorab)."""
        return len(self.betroffene(liste, wert, hersteller))

    def listenwerte(self, liste: str, hersteller: str = "") -> list[str]:
        """Gespeicherte Werte vereint mit denen, die Werkzeuge der Bibliothek tragen (ohne die Herstellerkataloge,
        siehe `katalogliste.listenwerte`). Kategorien in gespeicherter Reihenfolge, sonst sortiert; „Tag“ enthält
        immer „nicht mehr verwenden“. Bei Artikelnummer gilt `hersteller`, leer heißt alle."""
        self._liste_pruefen(liste)
        if liste == "kategorie":
            return list(self.kategorien)
        if liste == "artikelnummer":
            h = tag_schluessel(hersteller)
            werte = [*(n for _h, n in self.artikelnummern_gespeichert(hersteller)),
                     *(e.katalog.artikelnummer for e in self.eintraege.values()
                       if e.katalog is not None and (not h or tag_schluessel(e.katalog.hersteller) == h))]
        else:
            werte = [*self.listen[liste], *(v for e in self.eintraege.values() for v in self._feldwerte(e, liste))]
            if liste == "tag":
                werte.append(TAG_NICHT_VERWENDEN)
        return sorted(_bereinigt(werte), key=str.casefold)

    def artikelnummern_gespeichert(self, hersteller: str = "") -> list[tuple[str, str]]:
        """Gespeicherte Nummern als (Hersteller, Nummer); mit `hersteller` nur dessen Nummern."""
        h = tag_schluessel(hersteller)
        return [(k, n) for k, ns in self.artikelnummern.items() if not h or tag_schluessel(k) == h for n in ns]

    def _wert_bereinigen(self, liste: str, wert: str) -> str:
        wert = " ".join(wert.split())
        name = LISTENNAMEN[liste]
        if not wert:
            raise BibliotheksFehler(tx("bibliothek.fehler.wert_leer", liste=name))
        if liste == "kategorie" and ist_ohne_kategorie(wert):
            raise BibliotheksFehler(tx("bibliothek.fehler.keine_eigene_kategorie",
                                      kategorie=kategorie_anzeige(OHNE_KATEGORIE)))
        if liste == "tag" and tag_schluessel(wert) in (TAG_NEU, TAG_NICHT_VERWENDEN):
            raise BibliotheksFehler(tx("bibliothek.fehler.tag_reserviert", tag=wert))
        return wert

    @staticmethod
    def _hersteller_pruefen(liste: str, hersteller: str) -> str:
        hersteller = " ".join(hersteller.split())
        if liste == "artikelnummer" and not hersteller:
            raise BibliotheksFehler(tx("bibliothek.fehler.hersteller_fehlt"))
        return hersteller

    def _bekannt(self, liste: str, wert: str, hersteller: str) -> str | None:
        """Schreibweise des Werts, wenn er in der Liste steht (ohne Groß-/Kleinschreibung), sonst None."""
        w = tag_schluessel(wert)
        return next((v for v in self.listenwerte(liste, hersteller) if tag_schluessel(v) == w), None)

    def listenwert_anlegen(self, liste: str, wert: str, hersteller: str = "") -> None:
        """Neuer Wert; bei Artikelnummer gehört er zu `hersteller`. Doppelte (auch in anderer Schreibweise)
        lehnt es ab."""
        self._liste_pruefen(liste)
        if liste == "kategorie":
            return self.kategorie_anlegen(wert)
        wert = self._wert_bereinigen(liste, wert)
        hersteller = self._hersteller_pruefen(liste, hersteller)
        if self._bekannt(liste, wert, hersteller) is not None:
            raise BibliotheksFehler(tx("bibliothek.fehler.wert_gibt_es", liste=LISTENNAMEN[liste], wert=wert))
        if liste == "artikelnummer":
            self.artikelnummern.setdefault(self._nummernschluessel(hersteller) or hersteller, []).append(wert)
        else:
            self.listen[liste].append(wert)
        self._listen_speichern()
        self._melden([], self._art(liste))

    @staticmethod
    def _im_werkzeug_ersetzen(e: Eintrag, liste: str, alt: str, neu: str | None) -> None:
        """Wert `alt` im Werkzeug durch `neu` ersetzen; None leert das Feld bzw. entfernt den Tag."""
        if liste == "kategorie":
            e.kategorie = neu or OHNE_KATEGORIE
        elif liste == "tag":
            schluessel = tag_schluessel(alt)
            e.tags = tags_bereinigen([neu if tag_schluessel(t) == schluessel else t for t in e.tags
                                      if neu is not None or tag_schluessel(t) != schluessel])
        elif e.katalog is not None:
            setattr(e.katalog, liste, neu or "")
            if not any((e.katalog.hersteller, e.katalog.artikelnummer, e.katalog.bezeichnung, e.katalog.groesse)):
                e.katalog = None                          # alle vier Felder leer: nicht verknüpft (S17)

    def _gespeichert_ersetzen(self, liste: str, alt: str, neu: str | None, hersteller: str) -> None:
        """Wert in der gespeicherten Liste ersetzen (an derselben Stelle) oder entfernen; ein umbenannter oder
        gelöschter Hersteller nimmt seine gespeicherten Artikelnummern mit."""
        if liste == "artikelnummer":
            k = self._nummernschluessel(hersteller)
            werte = self.artikelnummern.get(k) if k is not None else None
        else:
            werte = self.listen[liste]
        if werte is not None:
            a = tag_schluessel(alt)
            for i, v in enumerate(werte):
                if tag_schluessel(v) == a:
                    if neu is None:
                        del werte[i]
                    else:
                        werte[i] = neu
                    break
        if liste == "hersteller":
            k = self._nummernschluessel(alt)
            if k is not None:
                nummern = self.artikelnummern.pop(k)
                if neu is not None:
                    ziel = self._nummernschluessel(neu) or neu
                    self.artikelnummern[ziel] = _bereinigt([*self.artikelnummern.get(ziel, []), *nummern])

    def _listenwert_aendern(self, liste: str, bisher: str, neu: str | None, hersteller: str) -> int:
        betroffen = self.betroffene(liste, bisher, hersteller)
        art = self._art(liste)
        with self.sammeln(art):
            self._gespeichert_ersetzen(liste, bisher, neu, hersteller)
            self._listen_speichern()
            self._melden([], art)
            for kennung in betroffen:
                e = self.eintraege[kennung]
                self._im_werkzeug_ersetzen(e, liste, bisher, neu)
                self.speichern(e, art=art)
        return len(betroffen)

    def listenwert_umbenennen(self, liste: str, alt: str, neu: str, hersteller: str = "") -> int:
        """Wert umbenennen; die Werkzeuge folgen (Kategorie, Katalogfeld oder Tag). Benennt man einen Hersteller um,
        zieht auch der Schlüssel der Artikelnummern mit. Gibt die Zahl der betroffenen Werkzeuge zurück."""
        self._liste_pruefen(liste)
        if liste == "kategorie":
            return self.kategorie_umbenennen(alt, neu)
        neu = self._wert_bereinigen(liste, neu)
        hersteller = self._hersteller_pruefen(liste, hersteller)
        name = LISTENNAMEN[liste]
        bisher = self._bekannt(liste, alt, hersteller)
        if bisher is None:
            raise BibliotheksFehler(tx("bibliothek.fehler.wert_gibt_es_nicht", liste=name, wert=alt))
        if liste == "tag" and tag_schluessel(bisher) == TAG_NICHT_VERWENDEN:
            raise BibliotheksFehler(tx("bibliothek.fehler.tag_reserviert", tag=bisher))
        if tag_schluessel(neu) != tag_schluessel(bisher) and self._bekannt(liste, neu, hersteller) is not None:
            raise BibliotheksFehler(tx("bibliothek.fehler.wert_gibt_es", liste=name, wert=neu))
        return self._listenwert_aendern(liste, bisher, neu, hersteller)

    def listenwert_loeschen(self, liste: str, wert: str, hersteller: str = "") -> int:
        """Wert löschen; bei den Werkzeugen wird das Feld geleert (Kategorie: „Ohne Kategorie“) oder der Tag
        entfernt. Löscht man einen Hersteller, entfallen auch seine gespeicherten Artikelnummern. Gibt die Zahl der
        betroffenen Werkzeuge zurück."""
        self._liste_pruefen(liste)
        if liste == "kategorie":
            return self.kategorie_loeschen(wert)
        hersteller = self._hersteller_pruefen(liste, hersteller)
        bisher = self._bekannt(liste, wert, hersteller)
        if bisher is None:
            raise BibliotheksFehler(tx("bibliothek.fehler.wert_gibt_es_nicht", liste=LISTENNAMEN[liste], wert=wert))
        if liste == "tag" and tag_schluessel(bisher) == TAG_NICHT_VERWENDEN:
            raise BibliotheksFehler(tx("bibliothek.fehler.tag_reserviert", tag=bisher))
        return self._listenwert_aendern(liste, bisher, None, hersteller)

    def listen_sicherung(self, kennungen=(), liste: str | None = None) -> dict:
        """Stand der Liste `liste` (None: alle) und der betroffenen Werkzeuge, für Rückgängig und Wiederholen. Die
        Sicherung hält nur die Liste, die der Schritt anfasst, damit Rückgängig nichts anderes zurückdreht, etwa eine
        Kategorie, die zwischendurch dazukam. Hersteller und Artikelnummer gehören zusammen (Schlüssel der Nummern)."""
        namen = [n for n in LISTEN if n != "artikelnummer"] if liste is None else             [] if liste == "artikelnummer" else [liste]
        eintraege = {}
        for k in kennungen:
            e = self.eintraege.get(k)
            if e is not None:
                eintraege[k] = (e.kategorie, None if e.katalog is None else replace(e.katalog), list(e.tags))
        nummern = liste is None or liste in ("hersteller", "artikelnummer")
        return {"listen": {n: list(self.listen[n]) for n in namen},
                "artikel": copy.deepcopy(self.artikelnummern) if nummern else None, "eintraege": eintraege}

    def listen_wiederherstellen(self, sicherung: dict) -> None:
        """Die gesicherten Listen und die Felder der gesicherten Werkzeuge auf den Stand der Sicherung setzen."""
        with self.sammeln("listen"):
            for name, werte in sicherung["listen"].items():
                self.listen[name] = list(werte)
            if sicherung["artikel"] is not None:
                self.artikelnummern = copy.deepcopy(sicherung["artikel"])
            self._listen_speichern()
            self._melden([], "listen")
            for kennung, (kategorie, katalog, tags) in sicherung["eintraege"].items():
                e = self.eintraege.get(kennung)
                if e is None:
                    continue
                e.kategorie, e.katalog, e.tags = kategorie, None if katalog is None else replace(katalog), list(tags)
                self.speichern(e, art="listen")
