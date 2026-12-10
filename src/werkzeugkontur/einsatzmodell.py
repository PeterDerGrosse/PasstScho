# SPDX-License-Identifier: GPL-3.0-or-later
"""Einsatz als Datenmodell: Bin mit mehreren platzierten Werkzeugen (Lastenheft der Suite S20 bis S23, S21a, S25, S35,
S60).

Ein Einsatz speichert nur Verweise auf die Bibliothek (Kennung) und die Lage jedes Werkzeugs. Die
Kontur kommt beim Rechnen frisch aus der Bibliothek; wird ein Eintrag neu erfasst, folgt die Tasche
ohne weiteres Zutun (B5).

Koordinaten in mm, y nach oben, Bin mittig um den Ursprung wie in `gridmass.Schale`. Ein Werkzeug
wird um die Mitte des achsparallelen Rahmens seiner Bibliothekskontur gespiegelt (an der y-Achse),
dann gedreht (gegen den Uhrzeigersinn) und an seine Position (`x_mm`, `y_mm`) geschoben.

Griffmulden (S25), Formen (S37), Schnittlinien und Zonen (S36) hängen an einem Werkzeug und liegen dann in dessen
Rahmen (Koordinaten der Bibliothekskontur, vor Spiegeln, Drehen, Schieben); so wandern sie mit. Freie Mulden und Formen liegen in Koordinaten
des Bins. Wie Formen und Zonen die Bodentiefe bestimmen, beschreibt der Abschnitt „Formen und Höhenmodell“.

Dieses Modul lädt build123d nicht; die Prüfungen arbeiten mit abgetasteten Konturen.
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
import weakref
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache
from pathlib import Path

import cv2
import numpy as np

from . import gridmass as gm
from . import sprache
from . import dateien
from . import zonen as zg
from . import faecher as fc
from .faecher import Faecherplan, faecher_gleich, fachwaende, innenraum  # noqa: F401 – Schnittstelle
from .bibliothek import tags_bereinigen
from .geometrie import Kontur, Segment, kontur_abtasten
from .sprache import tx

FORMAT = 1                       # Version des Einsatz-Formats (S62)
UEBERSTAND_REGEL = 2             # Regeln des Überstands in der Datei: 2 geschnittener Fuß (Block 69), fehlt: Fase

OFFSET_STANDARD_MM = 0.5         # Abstand Tasche zum Werkzeug (S23, bis 10.12.2026: 1 mm)
OFFSET_MAX_MM = 5.0
TIEFE_OHNE_HOEHE_MM = 15.0       # wenn die Höhe fehlt und nicht abgefragt wurde (S22a)
FASE_STANDARD_MM = 0.5           # Fase an der Oberkante der Tasche (S24)
STEG_STANDARD_MM = 2.0           # Mindeststeg zwischen Taschen und zur Außenwand (S21a)
MULDE_BREITE_MM = 20.0           # Griffmulde (S25)
MULDE_RUNDUNG_MM = 3.0           # Radius der senkrechten Kanten, wo Mulde und Tasche sich treffen
MULDE_RUNDUNG_MAX_MM = 10.0
MULDE_TIEFE_FREI_MM = 10.0       # freie Mulde in einem Bin ohne Taschen
FORM_KREIS = "kreis"             # Formen (S37)
FORM_RECHTECK = "rechteck"
FORM_LANGLOCH = "langloch"       # Grundformen ohne Foto (S26): Rechteck mit halber kurzer Seite als Eckenradius
FORM_SECHSKANT = "sechskant"     # Breite ist die Schlüsselweite, Flanken links und rechts
FORM_ARTEN = (FORM_KREIS, FORM_RECHTECK, FORM_LANGLOCH, FORM_SECHSKANT)
FORM_STUFE_MM = 3.0              # neue Form an einem Werkzeug: so viel tiefer als die Tasche
FORM_TIEFE_FREI_MM = 10.0        # neue freie Form: so tief ab Oberkante
FORM_DURCHMESSER_MM = 10.0       # Kreis per Klick
FORM_RECHTECK_MM = (20.0, 10.0)  # Rechteck per Klick
FORM_LANGLOCH_MM = (20.0, 8.0)   # Langloch per Klick
FORM_SECHSKANT_MM = 6.35         # Sechskant per Klick: 1/4"-Bit
RASTER_SPIEL_MM = 0.2            # Raster aus gleichen Formen (S26): Spiel kommt auf jedes Maß
FORM_MIN_MM = 1.0
FACH_STUFE_MIN_MM = 0.01       # Form im Fach mit weniger wirksamer Tiefe bzw. Höhe wird nicht gebaut (Block 136)
TEXT_HOEHE_MM = 6.0              # Großbuchstabenhöhe
TEXT_HOEHE_MIN_MM = 4.0
TEXT_HOEHE_MAX_MM = 20.0
TEXT_NEBEN_MM = 10.0             # so weit neben einer Tasche hängt eine Beschriftung noch am Werkzeug (S27c)
BESCHRIFTUNG_TEXT = "text"       # Arten der Beschriftung
BESCHRIFTUNG_CODE = "datamatrix"  # Data-Matrix-Code (S27d)
CODE_FELDER = ("hersteller", "artikelnummer", "bezeichnung", "groesse", "name")   # Reihenfolge im Code
CODE_FELDER_STANDARD = ("hersteller", "artikelnummer")
CODE_FELDER_FACH = ("name",)     # Code im Bin mit Fächern: der Name des Einsatzes (Block 136)
CODE_KANTE_MM = 15.0             # Kantenlänge ohne Ruhezone (S27e)
CODE_KANTE_MIN_MM = 5.0
CODE_KANTE_MAX_MM = 60.0
CODE_RUHEZONE_MODULE = 1         # Ruhezone ringsum, zählt bei Ebene, Kollision und Größe des Bins
CODE_FELD_MAX_ZEICHEN = 100      # längere Felder werden im Code gekürzt
CODE_SPALT_MM = 0.02             # Module im Körper so weit auseinander: keine Kanten, an denen sich nur Ecken berühren
MINDESTMODUL_MM = 1.0            # kleinstes druckbares Modul, Optionen › Drucker (S27e, S73)
MINDESTMODUL_MIN_MM = 0.6
MINDESTMODUL_MAX_MM = 2.0
SCHRIFT_VERTIEFT = "vertieft"    # Ausführung von Schrift und Code je Einsatz (S27)
SCHRIFT_ZWEIFARBIG = "zweifarbig"  # zweifarbig gefüllt, bündig
SCHRIFT_ERHABEN = "erhaben"      # Prismen auf der Ebene nach oben (Block 70)
SCHRIFT_ARTEN = (SCHRIFT_VERTIEFT, SCHRIFT_ZWEIFARBIG, SCHRIFT_ERHABEN)
SCHRIFT_TIEFE_MM = 0.2           # Tiefe der Vertiefung und der Füllung (Vorgabe neuer Einsätze, Block 91)
SCHRIFT_TIEFE_ALT_MM = 0.6       # Tiefe in Dateien ohne Angabe (vor Block 91)
SCHRIFT_TIEFE_MIN_MM = 0.2
SCHRIFT_TIEFE_MAX_MM = 3.0
SCHRIFT_HOEHE_MM = 0.6           # Höhe der erhabenen Schrift
SCHRIFT_HOEHE_MIN_MM = 0.2
SCHRIFT_HOEHE_MAX_MM = 2.0
REST_UNTER_SCHRIFT_MM = 0.4      # so viel Material bleibt mindestens unter einer Vertiefung über dem Fuß
FARBSCHICHT_MM = 0.6             # oberste Schicht des Taschenbodens in der zweiten Farbe (S27b)
FARBSCHICHT_MIN_MM = 0.2
FARBSCHICHT_MAX_MM = 3.0
# Farbboden in drei Stufen (S27b, S99, Block 131): aus, zweifarbig mitgedruckt, Einlage separat
BODEN_AUS = "aus"
BODEN_ZWEIFARBIG = "zweifarbig"
BODEN_EINLAGE = "einlage"
BODEN_ARTEN = (BODEN_AUS, BODEN_ZWEIFARBIG, BODEN_EINLAGE)
EINLAGE_SPIEL_MM = 0.1           # Einlage und Label umlaufend so viel kleiner als ihre Vertiefung (S99, S101)
EINLAGE_SPIEL_MIN_MM = 0.0
EINLAGE_SPIEL_MAX_MM = 0.5
ZAPFEN_DURCHMESSER_MM = 2.0      # Zapfen an der Unterseite der Einlage (S100)
ZAPFEN_HOEHE_MM = 1.0
BOHRUNG_TIEFE_MM = 1.2           # Bohrung im Bin ab Unterkante der Farbschicht, Ø Zapfen plus zweimal Spiel
ZAPFEN_RAND_MM = 2.5             # Mittelpunkt so weit vom Rand der Einlage (nach Spiel)
ZAPFEN_ABSTAND_MIN_MM = 5.0      # zwei automatische Zapfen mindestens so weit auseinander, sonst einer
LABEL_RAND_MM = 1.0              # Label-Tasche: Rand um Text oder Code, zugleich Radius der Ecken (S101)
LABEL_DICKE_MM = 1.2             # Tiefe der Label-Tasche und Stärke der Platte
# Werkzeuglinie im farbigen Taschenboden (Block 144): Band aus der Linienebene des Werkzeugs, Breite nach innen ab
# „Abstand“ innerhalb der Linienkontur. Abstand mindestens 0,1 mm; wo das Band keinen Platz hat, fällt es weg
LINIE_STANDARD = True
LINIE_BREITE_MM = 1.0
LINIE_BREITE_MIN_MM = 0.2
LINIE_BREITE_MAX_MM = 5.0
LINIE_ABSTAND_MM = 1.0
LINIE_ABSTAND_MIN_MM = 0.1
LINIE_ABSTAND_MAX_MM = 10.0
LINIE_REST_MM = 3.0              # Reststücke des Bands mit kleinerer größter Ausdehnung entfallen
LINIE_TEXT_RAND_MM = 0.5         # Text unterbricht das Band mit so viel Luft um seinen Rahmen
# Schrift im farbigen Boden bei „Einlage separat“ (S99, Block 135): Art je Einsatz (`einlage_schrift_art`)
EINLAGE_SCHRIFT_FARBIG = "farbig"        # zweifarbige Einlage: Schrift in der Grundfarbe bündig über die volle Dicke
EINLAGE_SCHRIFT_VERTIEFT = "vertieft"    # in die Einlage vertieft, von der Sichtseite her
EINLAGE_SCHRIFT_AUSGESPART = "ausgespart"  # aus der Einlage ausgespart, der Bin füllt bündig (erhaben, zu dünn)
EINLAGE_REST_MM = 0.2                    # unter vertiefter Schrift bleibt so viel von der Einlage stehen


# Anzeigenamen (Block 123): beim Aufruf aus der Texttabelle, nie auf Modulebene (Module laden vor der Sprachwahl)

def form_namen() -> dict[str, str]:
    """Anzeigenamen der Formen je Art."""
    return {FORM_KREIS: tx("befunde.form.kreis"), FORM_RECHTECK: tx("befunde.form.rechteck"),
            FORM_LANGLOCH: tx("befunde.form.langloch"), FORM_SECHSKANT: tx("befunde.form.sechskant")}


def code_feld_namen() -> dict[str, str]:
    """Anzeigenamen der Felder eines Data-Matrix-Codes (Schlüssel aus CODE_FELDER)."""
    return {"hersteller": tx("befunde.code.feld.hersteller"), "artikelnummer": tx("befunde.code.feld.artikelnummer"),
            "bezeichnung": tx("befunde.code.feld.bezeichnung"), "groesse": tx("befunde.code.feld.groesse"),
            "name": tx("befunde.code.feld.name")}


def text_standard() -> str:
    """Inhalt einer neuen Beschriftung ohne Werkzeug darunter oder daneben (S27a); danach Inhalt des Einsatzes."""
    return tx("befunde.text_standard")


def seite_name(seite: str) -> str:
    """Anzeigename einer Seite aus `gridmass.SEITEN` („vorne“, „rechts“ …); Unbekanntes bleibt, wie es ist."""
    return {"vorne": tx("befunde.seite.vorne"), "rechts": tx("befunde.seite.rechts"),
            "hinten": tx("befunde.seite.hinten"), "links": tx("befunde.seite.links")}.get(seite, seite)


_ALTE_NAMEN = {"FORM_NAMEN": form_namen, "CODE_FELD_NAMEN": code_feld_namen, "TEXT_STANDARD": text_standard}


def __getattr__(name):
    """Alte Konstanten (`em.FORM_NAMEN`, `em.TEXT_STANDARD` …) für Tests und fremde Aufrufer, in der aktiven Sprache."""
    if name in _ALTE_NAMEN:
        return _ALTE_NAMEN[name]()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def bodenart_aus(wert) -> str:
    """Stufe des Farbbodens aus einem Wert der Einstellungen: True (bis Block 130 ein Kästchen) ist „zweifarbig“,
    ein bekannter Text gilt, alles andere ist „aus“."""
    if wert is True:
        return BODEN_ZWEIFARBIG
    if isinstance(wert, str) and wert in BODEN_ARTEN:
        return wert
    return BODEN_AUS


def linie_breite_begrenzt(wert) -> float:
    """Breite des Linienbands in den Grenzen; Ungültiges ergibt den Standard (Block 144)."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(float(wert)):
        return LINIE_BREITE_MM
    return min(max(float(wert), LINIE_BREITE_MIN_MM), LINIE_BREITE_MAX_MM)


def linie_abstand_begrenzt(wert) -> float:
    """Abstand des Linienbands zur Linienkontur, mindestens 0,1 mm (Block 144); Ungültiges ergibt den Standard."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(float(wert)):
        return LINIE_ABSTAND_MM
    return min(max(float(wert), LINIE_ABSTAND_MIN_MM), LINIE_ABSTAND_MAX_MM)


def einlage_spiel_begrenzt(wert) -> float:
    """Spiel der Einlage in den Grenzen 0 bis 0,5 mm; Ungültiges ergibt die Vorgabe."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(float(wert)):
        return EINLAGE_SPIEL_MM
    return min(max(float(wert), EINLAGE_SPIEL_MIN_MM), EINLAGE_SPIEL_MAX_MM)


@dataclass
class _Farbvorgaben:
    """Globale Einstellung aus den Optionen (Block 93): Farbboden (seit Block 131 dreistufig) und Vorgaben der
    Schrift."""
    bodenart: str = BODEN_AUS
    farbschicht_mm: float = FARBSCHICHT_MM
    einlage_spiel_mm: float = EINLAGE_SPIEL_MM
    schrift: str = SCHRIFT_ZWEIFARBIG
    schrift_tiefe_mm: float = SCHRIFT_TIEFE_MM
    zweifarbig: bool = True                       # Standarddrucker druckt zweifarbig (Block 127)

    @property
    def boden_farbig(self) -> bool:
        """Farbschicht zweifarbig mitgedruckt (wie `Einsatz.boden_farbig`)."""
        return self.bodenart == BODEN_ZWEIFARBIG

    @property
    def boden_einlage(self) -> bool:
        """Farbschicht als separat gedruckte Einlage (S99)."""
        return self.bodenart == BODEN_EINLAGE

    @property
    def farbschicht_vorhanden(self) -> bool:
        return self.bodenart != BODEN_AUS


_VORGABEN = _Farbvorgaben()


def farbvorgaben_setzen(boden, farbschicht_mm: float = FARBSCHICHT_MM, drucker_zweifarbig: bool = True,
                        einlage_spiel_mm: float = EINLAGE_SPIEL_MM) -> None:
    """Globale Stufe des Farbbodens samt Dicke und Spiel setzen. `boden`: eine Stufe aus BODEN_ARTEN oder, wie bis
    Block 130, ein Wahrheitswert (True = zweifarbig). „Zweifarbig“ wirkt nur mit zweifarbigem Standarddrucker, „Einlage“
    auf jedem (S99). Ein einfarbiger Standarddrucker gibt neuen Einsätzen die Schrift „vertieft“ in sichtbarer Tiefe.
    Gilt für jeden Einsatz, der danach angelegt oder geladen wird; offene Einsätze setzt die Ansicht selbst
    (`farbvorgaben_anwenden`)."""
    art = bodenart_aus(boden)
    if art == BODEN_ZWEIFARBIG and not drucker_zweifarbig:
        art = BODEN_AUS
    _VORGABEN.bodenart = art
    _VORGABEN.farbschicht_mm = min(max(float(farbschicht_mm), FARBSCHICHT_MIN_MM), FARBSCHICHT_MAX_MM)
    _VORGABEN.einlage_spiel_mm = einlage_spiel_begrenzt(einlage_spiel_mm)
    _VORGABEN.schrift = SCHRIFT_ZWEIFARBIG if drucker_zweifarbig else SCHRIFT_VERTIEFT
    _VORGABEN.schrift_tiefe_mm = SCHRIFT_TIEFE_MM if drucker_zweifarbig else SCHRIFT_TIEFE_ALT_MM
    _VORGABEN.zweifarbig = bool(drucker_zweifarbig)


def farbvorgaben() -> _Farbvorgaben:
    """Gesetzte globale Einstellung (Kopie)."""
    return replace(_VORGABEN)


def farbvorgaben_anwenden(einsatz: Einsatz) -> None:
    """Globale Einstellung auf einen vorhandenen Einsatz übertragen (Laufzeitwerte)."""
    einsatz.bodenart = _VORGABEN.bodenart
    einsatz.farbschicht_mm = _VORGABEN.farbschicht_mm
    einsatz.einlage_spiel_mm = _VORGABEN.einlage_spiel_mm


# Einsatz-Vorgaben (S93, Block 127): Einstellungen, die nicht an einem Werkzeug hängen, als Vorgabe für neue Einsätze.
# Gespeichert je Rechner in den Optionen (`optionen.Optionen.einsatz_vorgaben`), leer: eingebaute Vorgaben. Taschenboden
# zweifarbig und Farbschicht sind keine Vorgabe, sie gelten global für alle Einsätze (`farbvorgaben_setzen`).
# Größe, Höhe, Überstand samt Unterseite und Name gehören zum einzelnen Einsatz und sind keine Vorgabe.

# Stärke und Radius der Trennwände (Block 140): nur ein Bin mit Fächern gibt sie weiter, sie gelten für neue
# Standard-Bins (Startwerte des Dialogs „Standard-Bin …“)
EINSATZ_VORGABE_FELDER_WAENDE = ("trennwand_mm", "trennwand_radius_mm")
# ein Bin mit Fächern gibt nur diese weiter, seine übrigen Werte setzt `faecher_gleich` zurück (Block 127)
EINSATZ_VORGABE_FELDER_FAECHER = ("lippe", "loecher", "boden_mm", *EINSATZ_VORGABE_FELDER_WAENDE)
# ein Einsatz ohne Fächer gibt diese weiter
EINSATZ_VORGABE_FELDER = ("lippe", "loecher", "boden_mm", "tiefe_mm", "offset_mm", "fase_mm",
                          "steg_mm", "schrift", "schrift_tiefe_mm", "schrift_hoehe_mm", "schrift_farbig",
                          "label_separat", "werkzeuglinie", "linie_breite_mm", "linie_abstand_mm", "flach_rand_mm")
EINSATZ_VORGABE_LINIE = ("werkzeuglinie", "linie_breite_mm", "linie_abstand_mm")   # Block 144
EINSATZ_VORGABE_ALLE = EINSATZ_VORGABE_FELDER + EINSATZ_VORGABE_FELDER_WAENDE
# Zeilen des Dialogs „Als Standard setzen“ (Block 129): je Zeile ein Kästchen und die Felder, die es übernimmt. Die
# Schrift ist eine Zeile, denn Ausführung, Tiefe, Höhe und Farbe hängen voneinander ab
EINSATZ_VORGABE_ZEILEN = (("lippe", ("lippe",)), ("loecher", ("loecher",)), ("boden", ("boden_mm",)),
                          ("tiefe", ("tiefe_mm",)), ("offset", ("offset_mm",)),
                          ("fase", ("fase_mm",)), ("steg", ("steg_mm",)),
                          ("flach_rand", ("flach_rand_mm",)),          # Rand „Kontur + Rand“, flach (Block 146)
                          ("schrift", ("schrift", "schrift_tiefe_mm", "schrift_hoehe_mm", "schrift_farbig")),
                          ("label_separat", ("label_separat",)),      # eigene Zeile (Block 131, S101)
                          ("werkzeuglinie", EINSATZ_VORGABE_LINIE),    # Schalter, Breite, Abstand (Block 144)
                          ("trennwand", EINSATZ_VORGABE_FELDER_WAENDE))   # nur Bin mit Fächern (Block 140)
_ZAHL_GRENZEN = {"boden_mm": (0.4, 20.0), "offset_mm": (0.0, OFFSET_MAX_MM), "fase_mm": (0.0, 3.0),
                 "steg_mm": (0.0, 10.0), "schrift_tiefe_mm": (SCHRIFT_TIEFE_MIN_MM, SCHRIFT_TIEFE_MAX_MM),
                 "schrift_hoehe_mm": (SCHRIFT_HOEHE_MIN_MM, SCHRIFT_HOEHE_MAX_MM),
                 "trennwand_mm": (fc.TRENNWAND_MIN_MM, fc.TRENNWAND_MAX_MM),
                 "trennwand_radius_mm": (0.0, fc.WANDRADIUS_MAX_MM),
                 "linie_breite_mm": (LINIE_BREITE_MIN_MM, LINIE_BREITE_MAX_MM),
                 "linie_abstand_mm": (LINIE_ABSTAND_MIN_MM, LINIE_ABSTAND_MAX_MM),
                 "flach_rand_mm": (0.0, gm.FLACH_RAND_MAX_MM)}
_TASCHENTIEFE_MAX_MM = 200.0
_LOCH_GRENZEN = {"magnet_durchmesser_mm": (1.0, 20.0), "magnet_tiefe_mm": (0.2, 10.0),
                 "schraube_durchmesser_mm": (1.0, 10.0), "schraube_tiefe_mm": (0.5, 20.0),
                 "boden_unter_magnet_mm": (0.2, 3.0)}      # eingedruckte Magnete (Block 146)
_EINSATZ_VORGABEN: dict = {}


def _zahl(wert, grenzen: tuple[float, float]) -> float | None:
    """Zahl in den Grenzen; Wahrheitswerte, Texte, NaN, Unendlich und zu große ganze Zahlen gelten nicht."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return None
    try:
        z = float(wert)
    except OverflowError:
        return None
    if not math.isfinite(z):
        return None
    return min(max(z, grenzen[0]), grenzen[1])


def _loecher_pruefen(roh) -> dict | None:
    """Löcher aus den Vorgaben: Schalter, Maße in den Grenzen der Felder, Muster; Ungültiges nimmt die Vorgabe."""
    if not isinstance(roh, dict):
        raise ValueError
    s = _loecher_nach_json(gm.Loecher())
    d = dict(s)
    for k in ("magnete", "schrauben"):
        if isinstance(roh.get(k), bool):
            d[k] = roh[k]
    for k, grenzen in _LOCH_GRENZEN.items():
        z = _zahl(roh.get(k), grenzen)
        if z is not None:
            d[k] = z
    if isinstance(roh.get("muster"), str) and roh["muster"] in {m.value for m in gm.Lochmuster}:
        d["muster"] = roh["muster"]
    if roh.get("magnet_art") in gm.MAGNET_ARTEN:
        d["magnet_art"] = roh["magnet_art"]
    if d.get("magnet_art") == gm.MAGNET_OFFEN:
        d.pop("magnet_art")
    return d


def einsatz_vorgaben_pruefen(roh) -> dict:
    """Vorgaben aus den Einstellungen bereinigen: unbekannte Schlüssel und ungültige Werte fallen weg, Zahlen werden auf
    die Grenzen der Felder begrenzt. Nie ein Fehler; kein Wörterbuch ergibt keine Vorgaben."""
    if not isinstance(roh, dict):
        return {}
    d: dict = {}
    for k in ("lippe", "schrift_farbig", "label_separat", "werkzeuglinie"):
        if isinstance(roh.get(k), bool):
            d[k] = roh[k]
    for k, grenzen in _ZAHL_GRENZEN.items():
        z = _zahl(roh.get(k), grenzen)
        if z is not None:
            d[k] = z
    if "tiefe_mm" in roh:                         # None heißt Werkzeughöhe (S22), fehlt: keine Vorgabe
        if roh["tiefe_mm"] is None:
            d["tiefe_mm"] = None
        else:
            z = _zahl(roh["tiefe_mm"], (0.0, _TASCHENTIEFE_MAX_MM))
            if z is not None:
                d["tiefe_mm"] = z if z > 0 else None
    if "loecher" in roh:                          # None heißt ohne Löcher, fehlt: keine Vorgabe
        if roh["loecher"] is None:
            d["loecher"] = None
        else:
            try:
                d["loecher"] = _loecher_pruefen(roh["loecher"])
            except ValueError:
                pass
    if isinstance(roh.get("schrift"), str) and roh["schrift"] in SCHRIFT_ARTEN:
        d["schrift"] = roh["schrift"]
    if roh.get("bauart") in gm.BAUARTEN:          # Block 146, nur über die Optionen (`bauart_vorgabe_setzen`)
        d["bauart"] = roh["bauart"]
    return d


def bauart_vorgabe_setzen(vorgaben: dict | None, bauart: str | None = None, magnet_art: str | None = None) -> dict:
    """Vorgaben mit Bauart und Art der Magnete für neue Einsätze (Block 146); None lässt den Wert. Die Art der Magnete
    steht in den Löchern der Vorgabe (ohne Löcher-Vorgabe ausgehend von den eingebauten Löchern). Bereinigt. Der
    eingebaute Wert ist keine eigene Vorgabe: Gridfinity entfernt den Eintrag, „offen“ legt keine Löcher-Vorgabe an,
    die es vorher nicht gab."""
    d = einsatz_vorgaben_pruefen(vorgaben)
    if bauart is not None:
        if bauart not in gm.BAUARTEN:
            raise ValueError(bauart)
        if bauart == gm.BAUART_GRIDFINITY:
            d.pop("bauart", None)
        else:
            d["bauart"] = bauart
    if magnet_art is not None:
        if magnet_art not in gm.MAGNET_ARTEN:
            raise ValueError(magnet_art)
        eigene_loecher = "loecher" in d
        loecher = d.get("loecher")
        loecher = dict(_loecher_nach_json(gm.Loecher()) if loecher is None else loecher)
        loecher["magnet_art"] = magnet_art
        d["loecher"] = loecher
        if magnet_art == gm.MAGNET_OFFEN and (not eigene_loecher or _loecher_pruefen(loecher) == _loecher_pruefen(_loecher_nach_json(gm.Loecher()))):
            d.pop("loecher")                          # wieder die eingebauten Löcher: keine eigene Vorgabe
    return einsatz_vorgaben_pruefen(d)


def einsatz_vorgaben_werte(einsatz: Einsatz) -> dict:
    """Alle Felder aus EINSATZ_VORGABE_ALLE mit den Werten dieses Einsatzes (bereinigt), auch bei einem Bin mit
    Fächern; ohne Fächer Stärke und Radius der Trennwände mit dem Standard."""
    return einsatz_vorgaben_pruefen({
        "lippe": einsatz.lippe, "loecher": _loecher_nach_json(einsatz.loecher), "boden_mm": einsatz.boden_mm,
        "tiefe_mm": einsatz.tiefe_mm, "offset_mm": einsatz.offset_mm,
        "fase_mm": einsatz.fase_mm, "steg_mm": einsatz.steg_mm, "schrift": einsatz.schrift,
        "schrift_tiefe_mm": einsatz.schrift_tiefe_mm, "schrift_hoehe_mm": einsatz.schrift_hoehe_mm,
        "schrift_farbig": einsatz.schrift_farbig, "label_separat": einsatz.label_separat,
        "werkzeuglinie": einsatz.werkzeuglinie, "linie_breite_mm": einsatz.linie_breite_mm,
        "linie_abstand_mm": einsatz.linie_abstand_mm, "flach_rand_mm": einsatz.flach_rand_mm,
        "trennwand_mm": fc.wanddicke(einsatz.faecher), "trennwand_radius_mm": fc.wandradius(einsatz.faecher)})


def einsatz_vorgaben_stand(vorgaben: dict | None = None) -> dict:
    """Der Standard, mit dem neue Einsätze beginnen, Feld für Feld: die eingebauten Werte, darüber `vorgaben` (None:
    die gesetzten). Ohne die Anpassung an einen einfarbigen Drucker (`einsatz_vorgaben_anwenden`)."""
    return {**einsatz_vorgaben_werte(Einsatz()),
            **einsatz_vorgaben_pruefen(_EINSATZ_VORGABEN if vorgaben is None else vorgaben)}


def einsatz_vorgaben_einfarbig(werte: dict) -> dict:
    """Vorgaben Feld für Feld, wie ein neuer Einsatz sie bekommt, wenn der Standarddrucker einfarbig druckt
    (siehe `einsatz_vorgaben_anwenden`): zweifarbige Schrift vertieft, mindestens SCHRIFT_TIEFE_ALT_MM tief, erhabene
    Schrift einfarbig. Bei zweifarbigem Drucker unverändert."""
    d = dict(werte)
    if not _VORGABEN.zweifarbig:
        if d.get("schrift") == SCHRIFT_ZWEIFARBIG:
            d["schrift"] = SCHRIFT_VERTIEFT
        if "schrift_tiefe_mm" in d:
            d["schrift_tiefe_mm"] = max(d["schrift_tiefe_mm"], SCHRIFT_TIEFE_ALT_MM)
        d["schrift_farbig"] = False
    return d


def einsatz_vorgaben_felder(einsatz: Einsatz) -> tuple[str, ...]:
    """Felder, die dieser Einsatz als Vorgabe weitergeben kann: alle außer den Trennwänden, bei einem Bin mit Fächern
    nur Stapellippe, Löcher, Boden und die Trennwände (seine übrigen Werte setzt `faecher_gleich` zurück)."""
    return EINSATZ_VORGABE_FELDER if einsatz.faecher is None else EINSATZ_VORGABE_FELDER_FAECHER


def einsatz_vorgaben_aus(einsatz: Einsatz, bisher: dict | None = None, felder=None) -> dict:
    """Die Einstellungen eines Einsatzes, die Vorgabe werden können (`einsatz_vorgaben_felder`), als JSON-fähiges
    Wörterbuch über den Vorgaben `bisher`. `felder` (Block 129): nur diese Felder übernehmen, die übrigen Vorgaben
    bleiben aus `bisher`; None: alle. Ein Bin mit Fächern gibt nur Stapellippe, Löcher, Boden und die Trennwände
    weiter (EINSATZ_VORGABE_FELDER_FAECHER), auch wenn `felder` mehr nennt."""
    werte = einsatz_vorgaben_werte(einsatz)
    erlaubt = einsatz_vorgaben_felder(einsatz)
    gewaehlt = erlaubt if felder is None else tuple(k for k in erlaubt if k in set(felder))
    return einsatz_vorgaben_pruefen({**einsatz_vorgaben_pruefen(bisher),
                                     **{k: werte[k] for k in gewaehlt if k in werte}})


def einsatz_vorgaben_setzen(vorgaben) -> None:
    """Vorgaben für neue Einsätze setzen (bereinigt); leer: eingebaute Vorgaben. Offene und geladene Einsätze bleiben."""
    _EINSATZ_VORGABEN.clear()
    _EINSATZ_VORGABEN.update(einsatz_vorgaben_pruefen(vorgaben))


def einsatz_vorgaben() -> dict:
    """Gesetzte Vorgaben (Kopie)."""
    return json.loads(json.dumps(_EINSATZ_VORGABEN))


def einsatz_vorgaben_anwenden(einsatz: Einsatz) -> None:
    """Vorgaben auf einen neuen Einsatz übertragen, danach die Farbvorgaben (Taschenboden zweifarbig, Farbschicht).
    Druckt der Standarddrucker einfarbig, wird zweifarbige Schrift vertieft, mindestens SCHRIFT_TIEFE_ALT_MM tief,
    und erhabene Schrift einfarbig (wie `farbvorgaben_setzen`)."""
    v = _EINSATZ_VORGABEN
    for k in ("lippe", "boden_mm", "tiefe_mm", "offset_mm", "fase_mm", "steg_mm", "schrift",
              "schrift_tiefe_mm", "schrift_hoehe_mm", "schrift_farbig", "label_separat", *EINSATZ_VORGABE_LINIE,
              "flach_rand_mm"):
        if k in v:
            setattr(einsatz, k, v[k])
    if v.get("bauart") in gm.BAUARTEN:                # Block 146
        einsatz.bauart = v["bauart"]
    if "loecher" in v:
        einsatz.loecher = _loecher_aus_json(v["loecher"])
    farbvorgaben_anwenden(einsatz)
    if not _VORGABEN.zweifarbig:
        if einsatz.schrift == SCHRIFT_ZWEIFARBIG:
            einsatz.schrift = SCHRIFT_VERTIEFT
        einsatz.schrift_tiefe_mm = max(einsatz.schrift_tiefe_mm, SCHRIFT_TIEFE_ALT_MM)
        einsatz.schrift_farbig = False


def einsatz_neu() -> Einsatz:
    """Neuer, leerer Einsatz mit den Vorgaben (S93)."""
    einsatz = Einsatz()
    einsatz_vorgaben_anwenden(einsatz)
    return einsatz


def einsatz_fuer_luecke(werte: dict) -> Einsatz:
    """Leerer Einsatz für eine Lücke im Schubladenplaner (Block 146, `gui_schublade.luecke_werte`): Bauart wie das
    Feld, unabhängig von der Vorgabe, Größe fest. Flach genau im Maß `mass_mm` ohne Abzug für Spiel und ohne
    Aufrunden (sonst passte er nicht mehr), nur auf FLACH_MIN_MM … FLACH_MAX_MM begrenzt; Höhe `hoehe_mm` (None:
    automatisch). Gridfinity `breite` × `tiefe` Einheiten, Höhe `hoehe` in Einheiten (None: automatisch)."""
    einsatz = einsatz_neu()
    einsatz.groesse_automatisch = False
    if werte.get("bauart") == gm.BAUART_FLACH:
        b, t = (round(min(max(float(v), gm.FLACH_MIN_MM), gm.FLACH_MAX_MM), 3) for v in werte["mass_mm"])
        einsatz.bauart = gm.BAUART_FLACH
        einsatz.flach_mass_mm = (b, t)
        h = werte.get("hoehe_mm")
        einsatz.flach_hoehe_mm = None if h is None else round(min(max(float(h), gm.FLACH_MIN_MM), gm.FLACH_MAX_MM), 3)
        return einsatz
    einsatz.bauart = gm.BAUART_GRIDFINITY
    einsatz.breite, einsatz.tiefe = max(1, int(werte["breite"])), max(1, int(werte["tiefe"]))
    h = werte.get("hoehe")
    einsatz.hoehe = None if h is None else max(1, int(h))
    return einsatz


ZONE_ZUGABE_MM = 0.25            # Umriss einer Zone für den Körper so viel größer als die Tasche der Draufsicht
_TOLERANZ_MM = 0.01
_BERUEHRT_MM = 1e-4             # Ränder so nah gelten als berührt


def form_einmassig(art: str) -> bool:
    """Kreis und Sechskant haben ein Maß (Durchmesser, Schlüsselweite); die Länge folgt der Breite."""
    return art in (FORM_KREIS, FORM_SECHSKANT)


def form_drehbar(art: str) -> bool:
    """Alles außer dem Kreis hat eine Drehung."""
    return art != FORM_KREIS


# Druckbett (S35)

@dataclass(frozen=True)
class Druckbett:
    name: str
    breite_mm: float
    tiefe_mm: float

    def passt(self, breite_mm: float, tiefe_mm: float) -> bool:
        """Passt ein Teil mit diesem Grundriss aufs Bett, gerade oder um 90° gedreht?"""
        b, t = breite_mm - _TOLERANZ_MM, tiefe_mm - _TOLERANZ_MM
        return (b <= self.breite_mm and t <= self.tiefe_mm) or (b <= self.tiefe_mm and t <= self.breite_mm)


H2D_EINE_DUESE = Druckbett("Bambu Lab H2D, eine Düse", 325.0, 320.0)
H2D_ZWEI_DUESEN = Druckbett("Bambu Lab H2D, zwei Düsen", 300.0, 320.0)
MK3S = Druckbett("Prusa MK3S", 250.0, 210.0)          # S73, Block 71
# S73, Block 127: `printable_area` 330 × 320 im Maschinenprofil „Bambu Lab H3C 0.4 nozzle“ von Bambu Studio
H3C = Druckbett("Bambu Lab H3C", 330.0, 320.0)
DRUCKBETTEN = (H2D_EINE_DUESE, H2D_ZWEI_DUESEN, MK3S, H3C)


# Datenmodell

def _neue_id() -> str:
    return uuid.uuid4().hex[:8]


def _fase_json(objekt) -> dict:
    """Eigene Fase einer Öffnung (S24) nur, wenn sie vom Standard des Einsatzes abweicht."""
    return {} if objekt.fase_mm is None else {"fase_mm": objekt.fase_mm}


def _fase_aus_json(d: dict) -> float | None:
    return None if d.get("fase_mm") is None else max(float(d["fase_mm"]), 0.0)


def _farbschicht_json(objekt) -> dict:
    """Seit Block 93 gibt es kein Kästchen „Farbschicht“ je Element mehr: nichts wird geschrieben."""
    return {}


def _farbschicht_aus_json(d: dict) -> bool | None:
    """Alte Dateien (Block 70) können ein „farbschicht“ je Element haben; es gilt nicht mehr (Block 93)."""
    return None


def _linie_json(p) -> dict:
    """Eigene Werte der Werkzeuglinie einer Platzierung (Block 144), nur die gesetzten: ältere Dateien bleiben gleich."""
    d = {}
    if p.linie is not None:
        d["linie"] = bool(p.linie)
    if p.linie_breite_mm is not None:
        d["linie_breite_mm"] = float(p.linie_breite_mm)
    if p.linie_abstand_mm is not None:
        d["linie_abstand_mm"] = float(p.linie_abstand_mm)
    return d


def _linie_aus_json(d: dict) -> dict:
    """Gegenstück zu `_linie_json`; Ungültiges gilt als Standard (None), Zahlen in den Grenzen."""
    def zahl(schluessel: str, begrenzt) -> float | None:
        wert = d.get(schluessel)
        if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(float(wert)):
            return None
        return begrenzt(wert)
    return {"linie": d["linie"] if isinstance(d.get("linie"), bool) else None,
            "linie_breite_mm": zahl("linie_breite_mm", linie_breite_begrenzt),
            "linie_abstand_mm": zahl("linie_abstand_mm", linie_abstand_begrenzt)}


@dataclass
class Griffmulde:
    """Nut quer über ein Werkzeug (S25), in der Draufsicht ein Langloch um die Achse (x1, y1)–(x2, y2).
    Achse gleich Punkt: runde Mulde. `tiefe_mm` None: Taschentiefe des Werkzeugs, frei die tiefste Tasche."""

    x1_mm: float
    y1_mm: float
    x2_mm: float
    y2_mm: float
    breite_mm: float = MULDE_BREITE_MM
    tiefe_mm: float | None = None
    rundung_mm: float = MULDE_RUNDUNG_MM
    id: str = field(default_factory=_neue_id)
    fase_mm: float | None = None         # Fase der Öffnung (S24); None: Standard des Einsatzes
    farbschicht: bool | None = None      # Farbschicht im Boden (S27b); None: Standard nach Art (aus)

    def nach_json(self) -> dict:
        return ({"id": self.id, "x1_mm": self.x1_mm, "y1_mm": self.y1_mm, "x2_mm": self.x2_mm, "y2_mm": self.y2_mm,
                 "breite_mm": self.breite_mm, "tiefe_mm": self.tiefe_mm, "rundung_mm": self.rundung_mm}
                | _fase_json(self) | _farbschicht_json(self))

    @classmethod
    def aus_json(cls, d: dict) -> "Griffmulde":
        try:
            achse = [float(d[k]) for k in ("x1_mm", "y1_mm", "x2_mm", "y2_mm")]
        except (KeyError, TypeError, ValueError) as fehler:
            raise ValueError(tx("befunde.datei.griffmulde_ohne_achse")) from fehler
        return cls(*achse, float(d.get("breite_mm", MULDE_BREITE_MM)),
                   None if d.get("tiefe_mm") is None else float(d["tiefe_mm"]),
                   float(d.get("rundung_mm", MULDE_RUNDUNG_MM)), str(d.get("id") or _neue_id()), _fase_aus_json(d),
                   _farbschicht_aus_json(d))

    def kopie(self) -> "Griffmulde":
        """Gleiche Mulde mit neuer id."""
        return replace(self, id=_neue_id())


def _scoop_aus_json(roh) -> fc.Scoop | None:
    """Scoop einer Form aus der Datei (Block 140): unlesbare Angaben gelten als kein Scoop bzw. Standardradius."""
    if not isinstance(roh, dict) or roh.get("wand") not in fc.SCOOP_WAENDE:
        return None
    return fc.Scoop(roh["wand"], fc._radius_lesen(roh.get("radius_mm")))


@dataclass
class Form:
    """Kreis, Rechteck, Langloch oder Sechskant mit eigener Bodentiefe (S37, S26). Mitte und Drehung im Rahmen des
    Werkzeugs, an dem sie hängt, sonst in Koordinaten des Bins. Kreis: `breite_mm` ist der Durchmesser, `laenge_mm`
    gleich. Langloch: Rechteck `breite_mm` × `laenge_mm` mit der halben kürzeren Seite als Eckenradius. Sechskant:
    `breite_mm` ist die Schlüsselweite (Flanken senkrecht zur x-Achse der Form), `laenge_mm` gleich.

    Tiefe als Betrag mit Wirkung statt mit Vorzeichen: an einem Werkzeug ist `tiefe_mm` die Stufe relativ zum Boden
    der Grundtasche, abziehend tiefer, `erhoehend` als Sockel darüber (relativ also −tiefe). Auch 0 ist sinnvoll: eine
    abziehende Form mit 0 mm verbreitert nur die Tasche. Freie Formen messen ab der Oberkante und wirken nur
    abziehend."""

    art: str                             # FORM_KREIS, FORM_RECHTECK, FORM_LANGLOCH, FORM_SECHSKANT
    x_mm: float
    y_mm: float
    breite_mm: float = 10.0
    laenge_mm: float = 10.0
    drehung_grad: float = 0.0
    eckenradius_mm: float = 0.0
    seiten_gleich: bool = False
    erhoehend: bool = False
    tiefe_mm: float = 3.0
    id: str = field(default_factory=_neue_id)
    fase_mm: float | None = None         # Fase der Öffnung (S24); None: Standard des Einsatzes
    farbschicht: bool | None = None      # alter Wert aus Block 70, wird ignoriert (Block 93)
    farbiger_boden: bool = False         # Kästchen „Farbiger Boden“ (S27b, Block 129), nur bei Vertiefung wirksam
    # Scoop an einem Rechteck (Block 140, `form_scoop`): Wand im Rahmen der Form und gewünschter Radius; None: keiner
    scoop: fc.Scoop | None = None

    @property
    def relativ_mm(self) -> float:
        """Stufe mit Vorzeichen: positiv tiefer, negativ Sockel."""
        return -self.tiefe_mm if self.erhoehend else self.tiefe_mm

    def nach_json(self) -> dict:
        return {"id": self.id, "art": self.art, "x_mm": self.x_mm, "y_mm": self.y_mm, "breite_mm": self.breite_mm,
                "laenge_mm": self.laenge_mm, "drehung_grad": self.drehung_grad,
                "eckenradius_mm": self.eckenradius_mm, "seiten_gleich": self.seiten_gleich,
                "wirkung": "erhoehend" if self.erhoehend else "abziehend", "tiefe_mm": self.tiefe_mm} \
            | _fase_json(self) | _farbschicht_json(self) | ({"farbiger_boden": True} if self.farbiger_boden else {}) \
            | ({"scoop": {"wand": self.scoop.wand, "radius_mm": round(float(self.scoop.radius_mm), 3)}}
               if self.scoop is not None else {})

    @classmethod
    def aus_json(cls, d: dict) -> "Form":
        art = d.get("art")
        if art not in FORM_ARTEN:
            raise ValueError(tx("befunde.datei.unbekannte_form", art=repr(art)))
        try:
            x, y = float(d["x_mm"]), float(d["y_mm"])
        except (KeyError, TypeError, ValueError) as fehler:
            raise ValueError(tx("befunde.datei.form_ohne_lage")) from fehler
        breite = float(d.get("breite_mm", 10.0))
        return cls(art, x, y, breite, float(d.get("laenge_mm", breite)), float(d.get("drehung_grad", 0.0)),
                   float(d.get("eckenradius_mm", 0.0)), bool(d.get("seiten_gleich", False)),
                   d.get("wirkung") == "erhoehend", abs(float(d.get("tiefe_mm", FORM_STUFE_MM))),
                   str(d.get("id") or _neue_id()), _fase_aus_json(d), _farbschicht_aus_json(d),
                   d.get("farbiger_boden") is True, _scoop_aus_json(d.get("scoop")))

    def kopie(self) -> "Form":
        return replace(self, id=_neue_id())


@dataclass
class Schnittlinie:
    """Linienzug aus geraden Stücken quer über eine Tasche (S36), Punkte im Rahmen des Werkzeugs."""

    punkte: list[tuple[float, float]]
    id: str = field(default_factory=_neue_id)

    def nach_json(self) -> dict:
        return {"id": self.id, "punkte": [[x, y] for x, y in self.punkte]}

    @classmethod
    def aus_json(cls, d: dict) -> "Schnittlinie":
        try:
            punkte = [(float(x), float(y)) for x, y in d["punkte"]]
        except (KeyError, TypeError, ValueError) as fehler:
            raise ValueError(tx("befunde.datei.schnittlinie_ohne_punkte")) from fehler
        if len(punkte) < 2:
            raise ValueError(tx("befunde.datei.schnittlinie_weniger_zwei_punkten"))
        return cls(punkte, str(d.get("id") or _neue_id()))

    def kopie(self) -> "Schnittlinie":
        return replace(self, punkte=list(self.punkte), id=_neue_id())


@dataclass
class Zone:
    """Teil einer Tasche zwischen Schnittlinien mit eigener Bodentiefe (S36). Der Teil wird über einen Bezugspunkt im
    Rahmen des Werkzeugs gefunden: die Zone ist der Teil, der ihn enthält. Tiefe wie bei `Form` als Betrag mit
    Wirkung, relativ zum Boden der Grundtasche; neu 0."""

    x_mm: float
    y_mm: float
    erhoehend: bool = False
    tiefe_mm: float = 0.0
    id: str = field(default_factory=_neue_id)
    farbschicht: bool | None = None      # Farbschicht im Boden (S27b); None: wie die Tasche des Werkzeugs

    @property
    def relativ_mm(self) -> float:
        return -self.tiefe_mm if self.erhoehend else self.tiefe_mm

    def nach_json(self) -> dict:
        return {"id": self.id, "x_mm": self.x_mm, "y_mm": self.y_mm,
                "wirkung": "erhoehend" if self.erhoehend else "abziehend", "tiefe_mm": self.tiefe_mm} \
            | _farbschicht_json(self)

    @classmethod
    def aus_json(cls, d: dict) -> "Zone":
        try:
            x, y = float(d["x_mm"]), float(d["y_mm"])
        except (KeyError, TypeError, ValueError) as fehler:
            raise ValueError(tx("befunde.datei.zone_ohne_bezugspunkt")) from fehler
        return cls(x, y, d.get("wirkung") == "erhoehend", abs(float(d.get("tiefe_mm", 0.0))),
                   str(d.get("id") or _neue_id()), _farbschicht_aus_json(d))

    def kopie(self) -> "Zone":
        return replace(self, id=_neue_id())


@dataclass
class Text:
    """Beschriftung als Text (S27a): ein- oder zweizeilig, Großbuchstabenhöhe `hoehe_mm`. Mitte und Drehung im
    Rahmen des Werkzeugs, an dem sie hängt, sonst in Koordinaten des Bins (wie `Form`). Die Zeichen selbst werden nie
    gespiegelt, auch nicht an einem gespiegelten Werkzeug.

    Schnittstelle jeder Beschriftung (Block 58 bringt den Data-Matrix-Code dazu): `art`, `x_mm`, `y_mm`,
    `drehung_grad`, `id`, `nach_json`, `aus_json`, `kopie` und `teile()`: die Teile um den Ursprung, ungedreht, als
    `schrift.Satz` (Zeichen mit Umrissen, dazu der Rahmen des Blocks)."""

    text: str = field(default_factory=lambda: text_standard())
    x_mm: float = 0.0
    y_mm: float = 0.0
    drehung_grad: float = 0.0
    hoehe_mm: float = TEXT_HOEHE_MM
    id: str = field(default_factory=_neue_id)
    # Systemschrift (Block 105): voller Name wie „Arial Bold“; leer ist die Vorgabe Atkinson Hyperlegible Bold. Fehlt
    # die Schrift auf diesem Rechner, wird mit Atkinson gesetzt, der Name bleibt (Befund „schrift_fehlt“)
    schriftart: str = ""
    # Pfad der Schrift als Hinweis (Block 102b), nur wenn sie über die Suche gewählt wurde und nicht in der Registry
    # steht (`schrift.datei_hinweis`); so muss niemand alle Schriften durchsuchen, um sie wiederzufinden
    schriftdatei: str = ""

    art = BESCHRIFTUNG_TEXT
    als_ganzes = False           # Zeichen über einer Kante fallen einzeln weg

    def teile(self, eintrag=None):
        """`eintrag` (Werkzeug, an dem sie hängt) braucht nur der Data-Matrix-Code."""
        from . import schrift
        return schrift.setzen(self.text, min(max(self.hoehe_mm, TEXT_HOEHE_MIN_MM), TEXT_HOEHE_MAX_MM),
                              self.schriftart, self.schriftdatei)

    def nach_json(self) -> dict:
        d = {"id": self.id, "art": self.art, "text": self.text, "x_mm": self.x_mm, "y_mm": self.y_mm,
             "drehung_grad": self.drehung_grad, "hoehe_mm": self.hoehe_mm}
        if self.schriftart:                  # nur, wenn nicht die Vorgabe (Block 105)
            d["schriftart"] = self.schriftart
            if self.schriftdatei:
                d["schriftdatei"] = self.schriftdatei
        return d

    @classmethod
    def aus_json(cls, d: dict) -> "Text":
        try:
            x, y = float(d["x_mm"]), float(d["y_mm"])
        except (KeyError, TypeError, ValueError) as fehler:
            raise ValueError(tx("befunde.datei.text_ohne_lage")) from fehler
        text = d.get("text")
        schriftart = d.get("schriftart")
        schriftart = " ".join(schriftart.split()) if isinstance(schriftart, str) else ""
        datei = d.get("schriftdatei")
        return cls(text_standard() if text is None else str(text), x, y, float(d.get("drehung_grad", 0.0)),
                   float(d.get("hoehe_mm", TEXT_HOEHE_MM)), str(d.get("id") or _neue_id()), schriftart,
                   datei.strip() if isinstance(datei, str) and schriftart else "")

    def kopie(self) -> "Text":
        return replace(self, id=_neue_id())


def code_felder_ordnen(felder) -> tuple[str, ...]:
    """Bekannte Felder ohne Doppelte in der Reihenfolge von CODE_FELDER."""
    gewaehlt = {str(f) for f in felder}
    return tuple(f for f in CODE_FELDER if f in gewaehlt)


def werkzeug_daten(eintrag) -> dict[str, str]:
    """Felder für den Data-Matrix-Code aus dem Eintrag der Bibliothek (Katalogdaten und Name); fehlt etwas, leer."""
    if eintrag is None:
        return {f: "" for f in CODE_FELDER}
    k = getattr(eintrag, "katalog", None)
    daten = {f: str(getattr(k, f, "") or "") for f in CODE_FELDER if f != "name"}
    daten["name"] = str(getattr(eintrag, "name", "") or "")
    # Zeilenumbrüche im Feld würden Zeilen vortäuschen; die Länge hält jeden Inhalt weit unter 144 × 144
    return {f: " ".join(v.split())[:CODE_FELD_MAX_ZEICHEN] for f, v in daten.items()}


def code_inhalt(felder, eintrag) -> tuple[str, tuple[str, ...]]:
    """Inhalt des Codes (ein gewähltes Feld je Zeile, leere fehlen) und die gewählten Felder ohne Wert."""
    daten = werkzeug_daten(eintrag)
    felder = code_felder_ordnen(felder)
    return "\n".join(daten[f] for f in felder if daten[f]), tuple(f for f in felder if not daten[f])


@lru_cache(maxsize=256)
def code_satz(inhalt: str, kante_mm: float):
    """Module als Rechtecke (Läufe einer Zeile, gleiche Läufe darunter zusammengefasst), um die Mitte, y nach oben.
    Jedes Rechteck ist ein `Zeichen`; der Rahmen schließt die Ruhezone ein."""
    from . import datamatrix as dm
    from . import schrift
    m = dm.matrix(inhalt)
    n = len(m)
    modul = kante_mm / n
    laeufe: dict[tuple[int, int], list[int]] = {}                  # (Spalte von, bis) -> Zeilen
    for r, zeile in enumerate(m):
        c = 0
        while c < n:
            if not zeile[c]:
                c += 1
                continue
            c0 = c
            while c < n and zeile[c]:
                c += 1
            laeufe.setdefault((c0, c), []).append(r)
    rechtecke = []
    for (c0, c1), zeilen in laeufe.items():
        start = zeilen[0]
        for i, r in enumerate(zeilen):
            if i + 1 == len(zeilen) or zeilen[i + 1] != r + 1:
                rechtecke.append((c0, start, c1, r + 1))
                if i + 1 < len(zeilen):
                    start = zeilen[i + 1]
    halb, spalt = kante_mm / 2, CODE_SPALT_MM / 2
    zeichen = []
    for c0, r0, c1, r1 in sorted(rechtecke, key=lambda q: (q[1], q[0])):
        x0, x1 = -halb + c0 * modul + spalt, -halb + c1 * modul - spalt
        y1, y0 = halb - r0 * modul - spalt, halb - r1 * modul + spalt
        ecken = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        segmente = tuple(("linie", ecken[i], ecken[(i + 1) % 4]) for i in range(4))
        zeichen.append(schrift.Zeichen("■", (schrift.Kontur(segmente),)))
    rand = halb + CODE_RUHEZONE_MODULE * modul
    return schrift.Satz(tuple(zeichen), kante_mm, kante_mm, (-rand, -rand, rand, rand))


@dataclass
class DataMatrix:
    """Data-Matrix-Code (S27d bis S27f): Mitte und Drehung wie `Text`, Kantenlänge ohne Ruhezone. Gespeichert werden
    nur die gewählten Felder; der Inhalt kommt bei jedem Rechnen frisch aus dem Werkzeug, an dem der Code hängt
    (`teile(eintrag)`). Er gilt als Ganzes: über einer Kante bleibt er vollständig auf der Ebene seiner Mitte."""

    felder: tuple[str, ...] = CODE_FELDER_STANDARD
    x_mm: float = 0.0
    y_mm: float = 0.0
    drehung_grad: float = 0.0
    kante_mm: float = CODE_KANTE_MM
    id: str = field(default_factory=_neue_id)
    kante_auto: bool = False             # Kante folgt dem Inhalt und dem Mindestmodul (Block 94)

    art = BESCHRIFTUNG_CODE
    als_ganzes = True

    def __post_init__(self) -> None:
        self.felder = code_felder_ordnen(self.felder)

    @property
    def kante(self) -> float:
        return min(max(float(self.kante_mm), CODE_KANTE_MIN_MM), CODE_KANTE_MAX_MM)

    def inhalt(self, eintrag) -> str:
        return code_inhalt(self.felder, eintrag)[0]

    def teile(self, eintrag=None):
        return code_satz(self.inhalt(eintrag), round(self.kante, 6))

    def nach_json(self) -> dict:
        return {"id": self.id, "art": self.art, "felder": list(self.felder), "x_mm": self.x_mm, "y_mm": self.y_mm,
                "drehung_grad": self.drehung_grad, "kante_mm": self.kante_mm,
                **({"kante_auto": True} if self.kante_auto else {})}

    @classmethod
    def aus_json(cls, d: dict) -> "DataMatrix":
        try:
            x, y = float(d["x_mm"]), float(d["y_mm"])
        except (KeyError, TypeError, ValueError) as fehler:
            raise ValueError(tx("befunde.datei.data_matrix_code_ohne")) from fehler
        felder = d.get("felder")
        felder = CODE_FELDER_STANDARD if not isinstance(felder, list) else tuple(str(f) for f in felder)
        return cls(felder, x, y, float(d.get("drehung_grad", 0.0)), float(d.get("kante_mm", CODE_KANTE_MM)),
                   str(d.get("id") or _neue_id()), d.get("kante_auto") is True)

    def kopie(self) -> "DataMatrix":
        return replace(self, id=_neue_id())


BESCHRIFTUNG_KLASSEN = {BESCHRIFTUNG_TEXT: Text, BESCHRIFTUNG_CODE: DataMatrix}


def beschriftung_aus_json(d: dict):
    """Beschriftung nach ihrer Art lesen; eine unbekannte Art ist ein Fehler wie eine unbekannte Form."""
    if not isinstance(d, dict):
        raise ValueError(tx("befunde.datei.beschriftung_kein_objekt"))
    klasse = BESCHRIFTUNG_KLASSEN.get(d.get("art", BESCHRIFTUNG_TEXT))
    if klasse is None:
        raise ValueError(tx("befunde.datei.unbekannte_beschriftung", art=repr(d.get('art'))))
    return klasse.aus_json(d)


@dataclass
class Platzierung:
    """Ein Werkzeug im Einsatz. `tiefe_mm` und `offset_mm` sind None, solange der Standard gilt (S22, S23)."""

    kennung: str                         # Eintrag der Bibliothek
    x_mm: float = 0.0
    y_mm: float = 0.0
    drehung_grad: float = 0.0
    gespiegelt: bool = False
    tiefe_mm: float | None = None
    offset_mm: float | None = None
    id: str = field(default_factory=_neue_id)   # unterscheidet Duplikate desselben Werkzeugs
    mulden: list[Griffmulde] = field(default_factory=list)   # im Rahmen des Werkzeugs (S25)
    formen: list[Form] = field(default_factory=list)         # im Rahmen des Werkzeugs (S37, S38)
    linien: list[Schnittlinie] = field(default_factory=list)  # im Rahmen des Werkzeugs (S36, S38)
    zonen: list[Zone] = field(default_factory=list)          # Bezugspunkte im Rahmen; später in der Liste gewinnt
    beschriftungen: list = field(default_factory=list)       # Text (S27), im Rahmen des Werkzeugs
    fase_mm: float | None = None         # Fase der Öffnung (S24); None: Standard des Einsatzes
    farbschicht: bool | None = None      # Farbschicht im Taschenboden (S27b); None: Standard (an)
    # übernommener Stand des Bibliothekseintrags (Block 109, `Werkzeugstand`); None bei alten Dateien, bis der
    # Designer ihn beim Öffnen ergänzt. Wird von Kopien geteilt, nie verändert
    stand: "Werkzeugstand | None" = None
    # Werkzeuglinie dieses Werkzeugs (Block 144): None heißt Standard des Einsatzes. Wirkt nur mit Linienebene
    linie: bool | None = None
    linie_breite_mm: float | None = None
    linie_abstand_mm: float | None = None

    @property
    def linie_ueberschrieben(self) -> bool:
        """Eigener Wert für Schalter, Breite oder Abstand der Werkzeuglinie (Block 144)."""
        return self.linie is not None or self.linie_breite_mm is not None or self.linie_abstand_mm is not None

    def nach_json(self) -> dict:
        d = {"id": self.id, "kennung": self.kennung, "x_mm": self.x_mm, "y_mm": self.y_mm,
             "drehung_grad": self.drehung_grad, "gespiegelt": self.gespiegelt,
             "tiefe_mm": self.tiefe_mm, "offset_mm": self.offset_mm,
             "mulden": [m.nach_json() for m in self.mulden], "formen": [f.nach_json() for f in self.formen],
             "schnittlinien": [l.nach_json() for l in self.linien], "zonen": [z.nach_json() for z in self.zonen]}
        if self.beschriftungen:                 # nur, wenn es welche gibt: ältere Dateien bleiben gleich
            d["beschriftungen"] = [b.nach_json() for b in self.beschriftungen]
        if self.stand is not None:              # Block 109: Schlüssel, die Daten stehen einmal unter „staende“
            d["stand"] = self.stand.schluessel
        return d | _fase_json(self) | _farbschicht_json(self) | _linie_json(self)

    def kopie(self, **aenderungen) -> "Platzierung":
        """Duplikat mit neuer id; Mulden, Formen, Schnittlinien, Zonen und Beschriftungen kommen als eigene Kopien mit
        neuen ids mit."""
        return replace(self, **({"id": _neue_id()} | aenderungen), mulden=[m.kopie() for m in self.mulden],
                       formen=[f.kopie() for f in self.formen], linien=[l.kopie() for l in self.linien],
                       zonen=[z.kopie() for z in self.zonen], beschriftungen=[b.kopie() for b in self.beschriftungen])

    @classmethod
    def aus_json(cls, d: dict, staende: dict | None = None) -> "Platzierung":
        """`staende`: Schlüssel -> Daten aus „staende“ des Einsatzes (Block 109)."""
        if not isinstance(d.get("kennung"), str) or not d["kennung"]:
            raise ValueError(tx("befunde.datei.werkzeug_ohne_kennung"))

        def zahl(schluessel: str) -> float | None:
            return None if d.get(schluessel) is None else float(d[schluessel])

        return cls(d["kennung"], float(d.get("x_mm", 0.0)), float(d.get("y_mm", 0.0)),
                   float(d.get("drehung_grad", 0.0)), bool(d.get("gespiegelt", False)),
                   zahl("tiefe_mm"), zahl("offset_mm"), str(d.get("id") or _neue_id()),
                   [Griffmulde.aus_json(m) for m in d.get("mulden") or []],
                   [Form.aus_json(f) for f in d.get("formen") or []],
                   [Schnittlinie.aus_json(l) for l in d.get("schnittlinien") or []],
                   [Zone.aus_json(z) for z in d.get("zonen") or []],
                   [beschriftung_aus_json(b) for b in d.get("beschriftungen") or []], _fase_aus_json(d),
                   _farbschicht_aus_json(d), Werkzeugstand.aus_json(d.get("stand"), staende),
                   **_linie_aus_json(d))


# Standard eines Bibliothekseintrags (S38)

def standard_aus_platzierung(p: Platzierung) -> dict | None:
    """Formen, Schnittlinien, Zonen und Beschriftungen (S27c) der Platzierung als Standard für
    `bibliothek.Eintrag.standard`, in der Schreibweise des Einsatz-JSON; None, wenn die Platzierung nichts davon hat.
    `beschriftungen` steht nur drin, wenn es welche gibt. Griffmulden gehören nicht dazu."""
    if not (p.formen or p.linien or p.zonen or p.beschriftungen):
        return None
    d = p.nach_json()
    standard = {"formen": d["formen"], "schnittlinien": d["schnittlinien"], "zonen": d["zonen"]}
    if p.beschriftungen:
        standard["beschriftungen"] = d["beschriftungen"]
    return standard


def standard_anwenden(p: Platzierung, standard: dict | None) -> int:
    """Standard als Kopie mit neuen ids an die Platzierung hängen (ersetzt deren Formen, Linien, Zonen und
    Beschriftungen); die Reihenfolge der Zonen bleibt (die spätere gewinnt). Gibt die Zahl der Elemente zurück.
    ValueError bei unbrauchbarem Standard; die Platzierung bleibt dann unverändert."""
    if not standard:
        return 0
    try:
        formen = [Form.aus_json(f).kopie() for f in standard.get("formen") or []]
        linien = [Schnittlinie.aus_json(l).kopie() for l in standard.get("schnittlinien") or []]
        zonen = [Zone.aus_json(z).kopie() for z in standard.get("zonen") or []]
        beschriftungen = [beschriftung_aus_json(b).kopie() for b in standard.get("beschriftungen") or []]
    except (AttributeError, TypeError, ValueError) as fehler:
        raise ValueError(tx("befunde.datei.standard_unbrauchbar", fehler=fehler)) from fehler
    p.formen, p.linien, p.zonen, p.beschriftungen = formen, linien, zonen, beschriftungen
    return len(formen) + len(linien) + len(zonen) + len(beschriftungen)


# Übernommener Stand eines Werkzeugs (Block 109)
#
# Jede Platzierung trägt eine Kopie der Felder, die der Einsatz aus dem Bibliothekseintrag nutzt, samt SHA-256 über
# genau diese Felder. Solange der Schlüssel zum Eintrag der Bibliothek passt, rechnet der Einsatz mit dem Eintrag;
# sonst (geändert oder gelöscht) mit der Kopie, bis der neue Stand übernommen wird. So wandert keine Änderung der
# Bibliothek still in einen Einsatz. Herkunft, Bild-Bytes, Tags, Katalog und Kategorie gehören nicht zum Stand;
# sie kommen immer aus der Bibliothek (der Katalog auch für Data-Matrix-Codes).

STAND_FELDER = ("name", "aussen", "innen", "hand", "offset_enthalten_mm", "hoehe_mm", "standard", "bild")
# Linienebene (Block 144): zählt nur zum Schlüssel, wenn es sie gibt; Stände ohne Linie behalten ihren alten Schlüssel
STAND_FELD_LINIE = "linie"


def linie_stand_daten(linie) -> dict | None:
    """Die Felder der Linienebene, die der Einsatz nutzt (Kontur, Hand-Vermerk, enthaltener Einzug), ohne Regler und
    Achse; None ohne Linie."""
    if linie is None:
        return None
    from .bibliothek import kontur_nach_json
    return {"kontur": kontur_nach_json(linie.kontur), "hand": bool(linie.hand),
            "einzug_enthalten_mm": float(linie.einzug_enthalten_mm)}


def _zahl_oder_none(wert) -> float | None:
    return None if wert is None else float(wert)


def stand_daten(eintrag) -> dict:
    """Die Felder des Stands in der Schreibweise des JSON: Zahlen als float (12 und 12.0 geben denselben
    Schlüssel), Konturen als Punktlisten, die Lage von bild.png wie in werkzeug.json."""
    from .bibliothek import kontur_nach_json
    lage = getattr(eintrag, "bildlage", None)
    return {"name": str(eintrag.name), "aussen": kontur_nach_json(eintrag.aussen),
            "innen": [kontur_nach_json(k) for k in eintrag.innen], "hand": bool(eintrag.hand),
            "offset_enthalten_mm": float(eintrag.offset_enthalten_mm),
            "hoehe_mm": _zahl_oder_none(eintrag.hoehe_mm),
            "standard": json.loads(json.dumps(eintrag.standard)) if eintrag.standard else None,
            "bild": None if lage is None else {k: float(v) for k, v in lage.nach_json().items()},
            **({STAND_FELD_LINIE: linie} if (linie := linie_stand_daten(getattr(eintrag, "linie", None))) else {}),
            # Rückfall für den Data-Matrix-Code eines gelöschten Werkzeugs; nicht im Schlüssel (der Katalog wirkt ohne
            # Rückfrage)
            "code": werkzeug_daten(eintrag)}


def stand_schluessel_aus(daten: dict) -> str:
    """SHA-256 über die Felder des Stands (sortiert, kompakt)."""
    felder = STAND_FELDER + ((STAND_FELD_LINIE,) if daten.get(STAND_FELD_LINIE) is not None else ())
    text = json.dumps({k: daten.get(k) for k in felder}, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Werkzeugstand:
    """Kopie eines Eintrags im Einsatz. `daten` wird nie verändert: Einsatz-JSON, Rückgängig-Stände und Kopien
    teilen sich dasselbe Objekt, Vergleiche bleiben so billig. Gleich heißt gleicher Schlüssel."""

    schluessel: str
    daten: dict = field(compare=False, repr=False)

    @classmethod
    def aus_json(cls, d, staende: dict | None = None) -> "Werkzeugstand | None":
        """Aus dem Schlüssel einer Platzierung und „staende“ des Einsatzes; auch die erste Schreibweise mit den Daten
        an jeder Platzierung ({"schluessel", "daten"}). Ohne brauchbare Angaben None (die Platzierung gilt dann als
        alt und wird beim Öffnen ergänzt)."""
        if isinstance(d, str):
            daten = (staende or {}).get(d)
            return cls(d, daten) if isinstance(daten, dict) else None
        if not isinstance(d, dict) or not isinstance(d.get("daten"), dict) or not isinstance(d.get("schluessel"), str):
            return None
        return cls(d["schluessel"], d["daten"])

    @classmethod
    def aus_eintrag(cls, eintrag) -> "Werkzeugstand":
        daten = stand_daten(eintrag)
        return cls(stand_schluessel_aus(daten), daten)

    def geprueft(self) -> "Werkzeugstand | None":
        """Schlüssel passt zu den Daten (von Hand geänderte Datei); sonst None."""
        try:
            return self if stand_schluessel_aus(self.daten) == self.schluessel else None
        except (TypeError, ValueError):
            return None


_SCHLUESSEL_GEMERKT: dict[int, tuple] = {}     # id(Eintrag) -> (weakref, Fingerabdruck, Schlüssel)
_KONTUREN_GEMERKT: dict[str, tuple] = {}       # Schlüssel -> (aussen, innen, Linie) als Kontur, aus `daten`
_BILD_PASST: dict[tuple[str, str], bool] = {}  # (Stand, Eintrag) -> Bild der Bibliothek passt zur Kopie


def _fingerabdruck(eintrag) -> tuple:
    """Billiger Vergleichswert: Konturen werden beim Ersetzen als neue Objekte gesetzt, nie an Ort und Stelle
    geändert; die Kontur-Objekte selbst (auch die der Linie, Block 144) werden gehalten und mit `is` verglichen
    (`_gleicher_abdruck`), die übrigen Felder sind klein."""
    lage = getattr(eintrag, "bildlage", None)
    linie = getattr(eintrag, "linie", None)
    return (eintrag.aussen, tuple(eintrag.innen), None if linie is None else linie.kontur, eintrag.name, eintrag.hand,
            eintrag.offset_enthalten_mm, eintrag.hoehe_mm, json.dumps(eintrag.standard, sort_keys=True),
            None if lage is None else (lage.links_mm, lage.unten_mm, lage.px_pro_mm),
            None if linie is None else (bool(linie.hand), float(linie.einzug_enthalten_mm)))


def _gleicher_abdruck(a: tuple, b: tuple) -> bool:
    return (a[0] is b[0] and a[2] is b[2] and len(a[1]) == len(b[1]) and all(x is y for x, y in zip(a[1], b[1]))
            and a[3:] == b[3:])


def eintrag_schluessel(eintrag) -> str:
    """Schlüssel des Stands, den ein Eintrag gerade hat; gemerkt je Eintrag, bis sich eines seiner Felder ändert."""
    fest = getattr(eintrag, "_stand_schluessel", None)        # Eintrag aus einer Kopie (`wirksamer_eintrag`)
    if fest is not None:
        return fest
    abdruck = _fingerabdruck(eintrag)
    gemerkt = _SCHLUESSEL_GEMERKT.get(id(eintrag))
    if gemerkt is not None and gemerkt[0]() is eintrag and _gleicher_abdruck(gemerkt[1], abdruck):
        return gemerkt[2]
    schluessel = stand_schluessel_aus(stand_daten(eintrag))
    if len(_SCHLUESSEL_GEMERKT) > 4096:
        _SCHLUESSEL_GEMERKT.clear()
    try:
        _SCHLUESSEL_GEMERKT[id(eintrag)] = (weakref.ref(eintrag), abdruck, schluessel)
    except TypeError:                                           # Attrappen ohne weakref
        pass
    return schluessel


def stand_aktuell(p: Platzierung, eintraege) -> bool:
    """Rechnet die Platzierung mit dem Eintrag der Bibliothek (ohne Stand oder mit passendem Schlüssel)?"""
    e = getattr(eintraege, "eintraege", eintraege).get(p.kennung)
    return p.stand is None or (e is not None and eintrag_schluessel(e) == p.stand.schluessel)


def _konturen(stand: Werkzeugstand) -> tuple:
    from .bibliothek import kontur_aus_json
    gemerkt = _KONTUREN_GEMERKT.get(stand.schluessel)
    if gemerkt is None:
        linie = stand.daten.get(STAND_FELD_LINIE)
        gemerkt = (kontur_aus_json(stand.daten["aussen"]), [kontur_aus_json(k) for k in stand.daten.get("innen") or []],
                   kontur_aus_json(linie["kontur"]) if isinstance(linie, dict) else None)
        if len(_KONTUREN_GEMERKT) > 512:
            _KONTUREN_GEMERKT.clear()
        _KONTUREN_GEMERKT[stand.schluessel] = gemerkt
    return gemerkt


def eintrag_aus_stand(stand: Werkzeugstand, kennung: str, aktuell=None):
    """Eintrag aus der Kopie: die Felder des Stands, alles andere (Katalog, Kategorie, Tags, Herkunft) vom aktuellen
    Eintrag, falls es ihn noch gibt. Das Bild der Bibliothek zeigt er nur, wenn Kontur und Bildlage noch passen;
    sonst läge es falsch und bleibt weg. Erkennbar an `ist_alter_stand`."""
    from .bibliothek import Bildlage, Eintrag, Linie
    d = stand.daten
    aussen, innen, linie_kontur = _konturen(stand)
    bild = Bildlage.aus_json(d["bild"]) if d.get("bild") else None
    linie = None
    if linie_kontur is not None:                     # Regler und Achse gehören nicht zum Stand (Block 144)
        ld = d[STAND_FELD_LINIE]
        linie = Linie(linie_kontur, bool(ld.get("hand")), float(ld.get("einzug_enthalten_mm") or 0.0))
    felder = dict(name=d.get("name") or kennung, aussen=aussen, innen=list(innen), hand=bool(d.get("hand")),
                  offset_enthalten_mm=float(d.get("offset_enthalten_mm") or 0.0),
                  hoehe_mm=_zahl_oder_none(d.get("hoehe_mm")),
                  standard=json.loads(json.dumps(d["standard"])) if d.get("standard") else None, bildlage=bild,
                  linie=linie)
    if aktuell is not None:
        zu = (stand.schluessel, eintrag_schluessel(aktuell))
        passt = _BILD_PASST.get(zu)
        if passt is None:
            jetzt = stand_daten(aktuell)
            passt = jetzt["aussen"] == d["aussen"] and jetzt["bild"] == d.get("bild")
            if len(_BILD_PASST) > 4096:
                _BILD_PASST.clear()
            _BILD_PASST[zu] = passt
        e = replace(aktuell, **felder, ordner=aktuell.ordner if passt else None)
    else:
        from .bibliothek import Katalogdaten
        code = d.get("code") or {}                     # gelöscht: Katalog für den Code aus dem Rückfall
        k = [str(code.get(f) or "") for f in ("hersteller", "artikelnummer", "bezeichnung", "groesse")]
        e = Eintrag(kennung=kennung, katalog=Katalogdaten(*k) if any(k) else None, **felder)
    e._stand_schluessel = stand.schluessel
    e._alter_stand = True
    e._fehlt = aktuell is None
    return e


def ist_alter_stand(eintrag) -> bool:
    """Eintrag aus der Kopie einer Platzierung (Bibliothek geändert und nicht übernommen, oder Werkzeug gelöscht)."""
    return bool(getattr(eintrag, "_alter_stand", False))


def wirksamer_eintrag(p: Platzierung, eintraege):
    """Eintrag, mit dem der Einsatz für diese Platzierung rechnet: ohne Stand oder mit passendem Schlüssel der der
    Bibliothek, sonst (geändert oder gelöscht) der aus der Kopie. None nur ohne Stand und ohne Eintrag."""
    e = getattr(eintraege, "eintraege", eintraege).get(p.kennung)
    s = p.stand
    if s is None or (e is not None and eintrag_schluessel(e) == s.schluessel):
        return e
    return eintrag_aus_stand(s, p.kennung, e)


def wirksame_eintraege(einsatz: Einsatz, eintraege) -> dict:
    """Kennung -> wirksamer Eintrag für alle Werkzeuge des Einsatzes (Namen, Höhen, Vorschau). Alle Platzierungen
    eines Werkzeugs teilen sich einen Stand (`staende_ergaenzen`); es zählt die erste."""
    ergebnis = {}
    for p in einsatz.werkzeuge:
        if p.kennung not in ergebnis:
            e = wirksamer_eintrag(p, eintraege)
            if e is not None:
                ergebnis[p.kennung] = e
    return ergebnis


def staende_ergaenzen(einsatz: Einsatz, eintraege) -> int:
    """Platzierungen ohne Stand bekommen einen: den einer anderen Platzierung desselben Werkzeugs im Einsatz (alle
    teilen sich einen Stand), sonst den aktuellen der Bibliothek. Ohne Eintrag bleibt es ohne. Ändert den Einsatz;
    gibt die Zahl der ergänzten Platzierungen zurück."""
    quelle = getattr(eintraege, "eintraege", eintraege)
    vorhanden = {p.kennung: p.stand for p in einsatz.werkzeuge if p.stand is not None}
    n = 0
    for p in einsatz.werkzeuge:
        if p.stand is not None:
            continue
        s = vorhanden.get(p.kennung)
        if s is None:
            e = quelle.get(p.kennung)
            if e is None:
                continue
            s = vorhanden[p.kennung] = Werkzeugstand.aus_eintrag(e)
        p.stand = s
        n += 1
    return n


def stand_setzen(einsatz: Einsatz, kennung: str, stand: Werkzeugstand) -> bool:
    """Stand aller Platzierungen eines Werkzeugs setzen. Ändert den Einsatz; True, wenn sich etwas änderte."""
    geaendert = False
    for p in einsatz.werkzeuge:
        if p.kennung == kennung and p.stand != stand:
            p.stand = stand
            geaendert = True
    return geaendert


def stand_nachziehen(einsatz: Einsatz, kennung: str, vorher_schluessel: str | None, eintrag, felder) -> bool:
    """Höhe oder Standard aus dem Einsatz heraus in die Bibliothek geschrieben (Block 109): Platzierungen, die mit
    dem Eintrag gerechnet haben (`vorher_schluessel`), bekommen den neuen Stand ganz; die mit einem alten Stand nur
    die genannten Felder, ihre übrigen nicht übernommenen Änderungen bleiben abgelehnt. Ändert den Einsatz."""
    neu = Werkzeugstand.aus_eintrag(eintrag)
    geaendert = False
    for p in einsatz.werkzeuge:
        if p.kennung != kennung or p.stand is None:
            continue
        if p.stand.schluessel == vorher_schluessel:
            s = neu
        else:
            daten = dict(p.stand.daten)
            for f in (*felder, "code"):
                daten[f] = neu.daten[f]
            s = Werkzeugstand(stand_schluessel_aus(daten), daten)
        if s != p.stand:
            p.stand = s
            geaendert = True
    return geaendert


@dataclass
class StandAbweichung:
    """Ein Werkzeug, dessen Stand im Einsatz nicht mehr zur Bibliothek passt."""

    kennung: str
    name: str                            # Name im Einsatz (alter Stand)
    zeilen: list[str]                    # was sich geändert hat, für die Rückfrage
    fehlt: bool                          # in der Bibliothek gelöscht: nicht übernehmbar
    bib_schluessel: str | None           # Schlüssel der Bibliothek beim Prüfen (None, wenn es fehlt)


def _stand_flaeche(punkte: list) -> float:
    """Fläche einer Kontur aus `stand_daten` in mm²."""
    from .bibliothek import kontur_aus_json
    return abs(_flaeche(kontur_abtasten(kontur_aus_json(punkte))))


def _mm(wert, einheit: bool = True) -> str:
    if wert is None:
        return tx("befunde.stand.leer")
    zahl = sprache.zahl(round(float(wert), 2), 3, kuerzen=True)
    return tx("befunde.stand.mm", wert=zahl) if einheit else zahl


def stand_unterschiede(alt: dict, neu: dict) -> list[str]:
    """Änderungszeilen zwischen zwei Ständen (`stand_daten`), z. B. „Name: A → B“, „Kontur geändert (Fläche
    +3,2 %)“."""
    zeilen = []
    if alt.get("name") != neu.get("name"):
        zeilen.append(tx("befunde.stand.name", alt=alt.get('name'), neu=neu.get('name')))
    if alt.get("hoehe_mm") != neu.get("hoehe_mm"):
        a, b = alt.get("hoehe_mm"), neu.get("hoehe_mm")
        if a is not None and b is not None:
            zeilen.append(tx("befunde.stand.hoehe", alt=_mm(a, einheit=False), neu=_mm(b)))
        else:
            zeilen.append(tx("befunde.stand.hoehe", alt=_mm(a), neu=_mm(b)))
    if alt.get("aussen") != neu.get("aussen"):
        try:
            fa, fb = _stand_flaeche(alt["aussen"]), _stand_flaeche(neu["aussen"])
            prozent = (fb - fa) / fa * 100 if fa > 0 else 0.0
            zeilen.append(tx("befunde.stand.kontur_flaeche",
                             prozent=f"{prozent:+.1f}".replace(".", sprache.dezimalzeichen())))
        except (KeyError, TypeError, ValueError):
            zeilen.append(tx("befunde.stand.kontur_geaendert"))
    ai, ni = alt.get("innen") or [], neu.get("innen") or []
    if len(ai) != len(ni):
        zeilen.append(tx("befunde.stand.innenkonturen", alt=len(ai), neu=len(ni)))
    elif ai != ni:
        zeilen.append(tx("befunde.stand.innenkonturen_geaendert"))
    if alt.get("hand") != neu.get("hand"):
        zeilen.append(tx("befunde.stand.hand_ja_nein") if alt.get("hand") else tx("befunde.stand.hand_nein_ja"))
    if alt.get("offset_enthalten_mm") != neu.get("offset_enthalten_mm"):
        zeilen.append(tx("befunde.stand.offset_kontur", alt=_mm(alt.get('offset_enthalten_mm')),
                         neu=_mm(neu.get('offset_enthalten_mm'))))
    if alt.get("standard") != neu.get("standard"):
        zeilen.append(tx("befunde.stand.standard_entfernt") if not neu.get("standard") else tx("befunde.stand.standard_geaendert"))
    if alt.get("bild") != neu.get("bild") and alt.get("aussen") == neu.get("aussen"):
        zeilen.append(tx("befunde.stand.bild_neu_ausgerichtet"))
    if alt.get(STAND_FELD_LINIE) != neu.get(STAND_FELD_LINIE):      # Block 144
        if not neu.get(STAND_FELD_LINIE):
            zeilen.append(tx("befunde.stand.linie_entfernt"))
        elif not alt.get(STAND_FELD_LINIE):
            zeilen.append(tx("befunde.stand.linie_neu"))
        else:
            zeilen.append(tx("befunde.stand.linie_geaendert"))
    return zeilen or [tx("befunde.stand.stand_geaendert")]


def stand_abweichungen(einsatz: Einsatz, eintraege) -> list[StandAbweichung]:
    """Werkzeuge des Einsatzes, deren Stand nicht mehr zur Bibliothek passt, in der Reihenfolge im Einsatz; je
    Werkzeug einmal (alle Platzierungen teilen sich einen Stand)."""
    quelle = getattr(eintraege, "eintraege", eintraege)
    ergebnis: list[StandAbweichung] = []
    gesehen: set[str] = set()
    for p in einsatz.werkzeuge:
        if p.stand is None or p.kennung in gesehen:
            continue
        gesehen.add(p.kennung)
        e = quelle.get(p.kennung)
        name = p.stand.daten.get("name") or p.kennung
        if e is None:
            ergebnis.append(StandAbweichung(p.kennung, name, [tx("befunde.stand.fehlt_bibliothek_alter_stand")],
                                            True, None))
            continue
        schluessel = eintrag_schluessel(e)
        if schluessel != p.stand.schluessel:
            ergebnis.append(StandAbweichung(p.kennung, name, stand_unterschiede(p.stand.daten, stand_daten(e)),
                                            False, schluessel))
    return ergebnis


def stand_uebernehmen(einsatz: Einsatz, eintraege, kennungen) -> int:
    """Aktuellen Stand der Bibliothek für diese Werkzeuge übernehmen (fehlende bleiben). Ändert den Einsatz; gibt
    die Zahl der übernommenen Werkzeuge zurück."""
    quelle = getattr(eintraege, "eintraege", eintraege)
    n = 0
    for k in kennungen:
        e = quelle.get(k)
        if e is not None and stand_setzen(einsatz, k, Werkzeugstand.aus_eintrag(e)):
            n += 1
    return n


def _loecher_nach_json(l: gm.Loecher | None) -> dict | None:
    if l is None:
        return None
    return {"magnete": l.magnete, "schrauben": l.schrauben,
            "magnet_durchmesser_mm": l.magnet_durchmesser_mm, "magnet_tiefe_mm": l.magnet_tiefe_mm,
            "schraube_durchmesser_mm": l.schraube_durchmesser_mm, "schraube_tiefe_mm": l.schraube_tiefe_mm,
            "muster": l.muster.value} | _magnet_art_json(l)


def _magnet_art_json(l: gm.Loecher) -> dict:
    """Art der Magnete und Boden darunter (Block 146) nur, wenn sie vom Standard abweichen: ältere Dateien und
    Vorgaben bleiben Zeichen für Zeichen gleich."""
    d = {}
    if l.magnet_art != gm.MAGNET_OFFEN:
        d["magnet_art"] = l.magnet_art
    if abs(l.boden_unter_magnet_mm - gm.BODEN_UNTER_EINGEDRUECKT_MM) > 1e-9:
        d["boden_unter_magnet_mm"] = l.boden_unter_magnet_mm
    return d


def _loecher_aus_json(d: dict | None) -> gm.Loecher | None:
    if d is None:
        return None
    s = gm.Loecher()
    # fehlt der Schlüssel, ist die Datei älter als Block 91 (damals Vorgabe mit Magneten)
    return gm.Loecher(bool(d.get("magnete", True)), bool(d.get("schrauben", s.schrauben)),
                      float(d.get("magnet_durchmesser_mm", s.magnet_durchmesser_mm)),
                      float(d.get("magnet_tiefe_mm", s.magnet_tiefe_mm)),
                      float(d.get("schraube_durchmesser_mm", s.schraube_durchmesser_mm)),
                      float(d.get("schraube_tiefe_mm", s.schraube_tiefe_mm)),
                      gm.Lochmuster(d.get("muster", s.muster.value)),
                      d.get("magnet_art") if d.get("magnet_art") in gm.MAGNET_ARTEN else gm.MAGNET_OFFEN,
                      _zahl(d.get("boden_unter_magnet_mm"), _LOCH_GRENZEN["boden_unter_magnet_mm"])
                      or s.boden_unter_magnet_mm)


@dataclass
class Einsatz:
    """Bin mit Werkzeugtaschen. `hoehe` None: kleinste Höhe für die tiefste Tasche (S28).
    `tiefe_mm` None: je Werkzeug seine Höhe (S22). `groesse_automatisch`: nach jeder Änderung an den
    Werkzeugen die kleinste Größe setzen (S21)."""

    name: str = field(default_factory=lambda: tx("befunde.einsatz.name_vorgabe"))
    breite: int = 1
    tiefe: int = 1
    hoehe: int | None = None
    lippe: bool = True
    loecher: gm.Loecher | None = field(default_factory=gm.Loecher)
    boden_mm: float = gm.BODEN_STANDARD_MM
    tiefe_mm: float | None = None
    offset_mm: float = OFFSET_STANDARD_MM
    fase_mm: float = FASE_STANDARD_MM
    steg_mm: float = STEG_STANDARD_MM
    groesse_automatisch: bool = True
    werkzeuge: list[Platzierung] = field(default_factory=list)
    kennung: str = field(default_factory=_neue_id)
    mulden: list[Griffmulde] = field(default_factory=list)      # freie Mulden, Koordinaten des Bins (S25)
    formen: list[Form] = field(default_factory=list)            # freie Formen, Koordinaten des Bins (S37)
    bemerkung: str = ""                                          # Freitext (S74), optional im JSON
    beschriftungen: list = field(default_factory=list)          # freie Beschriftungen, Koordinaten des Bins (S27)
    schrift: str = field(default_factory=lambda: _VORGABEN.schrift)   # vertieft, zweifarbig gefüllt, erhaben (S27)
    schrift_tiefe_mm: float = field(default_factory=lambda: _VORGABEN.schrift_tiefe_mm)   # vertieft und gefüllt
    schrift_hoehe_mm: float = SCHRIFT_HOEHE_MM                   # erhaben
    schrift_farbig: bool = False                                 # erhaben in der zweiten Farbe
    # farbiger Taschenboden (S27b, S99): seit Block 93 globale Einstellung der Optionen (`farbvorgaben_setzen`), hier
    # nur die Laufzeitwerte; werden nicht gespeichert. `boden_farbig`: zweifarbig mitgedruckt, `boden_einlage`
    # (Block 131): Farbschicht als separat gedruckte Einlage; nie beide (`bodenart`)
    boden_farbig: bool = field(default_factory=lambda: _VORGABEN.boden_farbig)
    farbschicht_mm: float = field(default_factory=lambda: _VORGABEN.farbschicht_mm)
    boden_einlage: bool = field(default_factory=lambda: _VORGABEN.boden_einlage)
    einlage_spiel_mm: float = field(default_factory=lambda: _VORGABEN.einlage_spiel_mm)
    # Zapfen an den Einlagen (S100, Block 131): Mittelpunkte in Koordinaten des Bins (mm). Wirken nur bei
    # `boden_einlage`, sonst bleiben sie unverändert im Modell. Nur im JSON, wenn es welche gibt
    zapfen: list[tuple[float, float]] = field(default_factory=list)
    # Texte und Codes als separat gedruckte Labels in flachen Taschen (S101, Block 131). Nur im JSON, wenn an
    label_separat: bool = False
    # Block 135: Schrift in der Einlage zweifarbig, auch wenn `drucken.fuer_drucker` die Schrift im Bin für einen
    # einfarbigen Drucker vertieft (die Einlage folgt der Wahl des Nutzers, S99). None: folgt `schrift`. Laufzeitwert,
    # wird nicht gespeichert. Achtung: compare=False und nicht in `nach_json`, zählt also weder beim Vergleich noch
    # in Schlüsseln aus `nach_json` (`brep_dienst.stand_schluessel`); ein künftiger Zwischenspeicher für Körper aus
    # einem Einsatz nach `fuer_drucker` muss das Feld selbst in seinen Schlüssel nehmen
    einlage_schrift_farbig: bool | None = field(default=None, compare=False, repr=False)
    ueberstand: dict[str, float] = field(default_factory=lambda: {s: 0.0 for s in gm.SEITEN})   # mm je Seite (S28a)
    # Unterseite des Überstands je Seite (Block 69): `gridmass.FUSS` (geschnittener Fuß) oder `gridmass.FLACH`
    unterseite: dict[str, str] = field(default_factory=lambda: {s: gm.FUSS for s in gm.SEITEN})
    # Werkzeuglinie (Block 144): Standard des Einsatzes, je Werkzeug überschreibbar (`Platzierung.linie` …). Im JSON
    # nur, wenn vom eingebauten Standard abweichend; ältere Dateien laden mit dem Standard
    werkzeuglinie: bool = LINIE_STANDARD
    linie_breite_mm: float = LINIE_BREITE_MM
    linie_abstand_mm: float = LINIE_ABSTAND_MM
    # Bin mit Fächern (S51, Block 88): hohler Innenraum mit Trennwänden, Regeln in `faecher`; None: Einsatz mit Taschen
    faecher: Faecherplan | None = None
    # Kennung des alten Standard-Bins („std:2x1x3:f2x1“), aus dem der Einsatz umgewandelt wurde (Block 90,
    # `standardbins_umwandeln`); leer sonst. Nur im JSON, wenn gesetzt
    herkunft: str = ""
    # freie Schlagwörter wie bei den Werkzeugen (Block 104, `bibliothek.tags_bereinigen`). Nur im JSON, wenn gesetzt;
    # fehlt der Schlüssel, hat der Einsatz keine Tags
    tags: list[str] = field(default_factory=list)
    # geladen aus einer Datei mit Überstand nach den alten Regeln (Fase, Pfeil); nur für den Hinweis beim Öffnen,
    # wird nicht geschrieben
    ueberstand_alt: bool = field(default=False, compare=False, repr=False)
    # dauerhafte Gruppen (Block 141 Spur B, `Elementgruppe`): flach, jedes Element höchstens in einer. Nur im JSON,
    # wenn es welche gibt; ändern die Geometrie nicht (fallen aus den Schlüsseln der Körper)
    gruppen: list["Elementgruppe"] = field(default_factory=list)
    # stabile Kennung je Zapfen, gleich lang wie `zapfen` (Block 141 Spur B: Gruppen verweisen darauf). Im JSON nur,
    # wenn eine Gruppe einen Zapfen enthält; fehlt sie, gilt „z1“, „z2“ … nach der Reihenfolge
    zapfen_ids: list[str] = field(default_factory=list, compare=False, repr=False)
    # Bauart (S28c, Block 146): `gridmass.BAUART_GRIDFINITY` oder `gridmass.BAUART_FLACH`. Flach: Außenmaß
    # `flach_mass_mm` (Breite, Tiefe) frei in mm, mit `groesse_automatisch` Kontur plus Steg (`groesse_anpassen`),
    # Höhe `flach_hoehe_mm` frei in mm, None: Automatik (`oberkante_mm`). `breite`, `tiefe` und `hoehe` bleiben
    # stehen und zählen erst wieder nach dem Umschalten (`bauart_setzen`). Im JSON nur bei Bauart flach
    bauart: str = gm.BAUART_GRIDFINITY
    flach_mass_mm: tuple[float, float] = (gm.RASTER_MM - gm.SPIEL_MM, gm.RASTER_MM - gm.SPIEL_MM)
    flach_hoehe_mm: float | None = None
    # Rand der Automatik „Kontur + Rand“ (Block 146 Spur A-UI): mindestens so viel um den Inhalt; im JSON nur, wenn
    # er vom Standard abweicht (gilt auch, solange der Einsatz Gridfinity ist, für das spätere Umschalten)
    flach_rand_mm: float = gm.FLACH_RAND_MM

    def __post_init__(self) -> None:
        zapfen_ids_abgleichen(self)

    @property
    def flach(self) -> bool:
        """Bauart flach (S28c, Block 146)? Ein Bin mit Fächern ist immer Gridfinity (die gespeicherte Bauart bleibt)."""
        return self.bauart == gm.BAUART_FLACH and self.faecher is None

    @property
    def lippe_wirksam(self) -> bool:
        """Stapellippe wird gebaut: flach nie."""
        return self.lippe and not self.flach

    @property
    def zweifarbig(self) -> bool:
        """Braucht der Bin eine zweite Farbe (zweiter Körper in der 3MF)? Einlagen und Labels (Block 131) sind eigene
        Teile und zählen nicht; mit „Label separat“ steht keine Schrift im Bin."""
        return (self.boden_farbig or (not self.label_separat and (
            self.schrift == SCHRIFT_ZWEIFARBIG or (self.schrift == SCHRIFT_ERHABEN and self.schrift_farbig))))

    @property
    def bodenart(self) -> str:
        """Stufe des Farbbodens (S99): BODEN_AUS, BODEN_ZWEIFARBIG oder BODEN_EINLAGE."""
        if self.boden_einlage:
            return BODEN_EINLAGE
        return BODEN_ZWEIFARBIG if self.boden_farbig else BODEN_AUS

    @bodenart.setter
    def bodenart(self, wert) -> None:
        art = bodenart_aus(wert)
        self.boden_farbig = art == BODEN_ZWEIFARBIG
        self.boden_einlage = art == BODEN_EINLAGE

    @property
    def farbschicht_vorhanden(self) -> bool:
        """Gibt es die Farbschicht unter den farbigen Böden, mitgedruckt oder als Einlage?"""
        return self.boden_farbig or self.boden_einlage

    @property
    def erhaben(self) -> bool:
        """Schrift und Code erhaben (Block 70)."""
        return self.schrift == SCHRIFT_ERHABEN

    @property
    def aussen_mm(self) -> tuple[float, float]:
        """Außenmaß des Bins auf dem Raster, ohne Überstand; flach das freie Maß in mm."""
        if self.flach:
            return float(self.flach_mass_mm[0]), float(self.flach_mass_mm[1])
        return self.breite * gm.RASTER_MM - gm.SPIEL_MM, self.tiefe * gm.RASTER_MM - gm.SPIEL_MM

    @property
    def ueberstand_tupel(self) -> tuple[float, float, float, float]:
        """Überstand je Seite in der Reihenfolge `gridmass.SEITEN`; flach keiner (die Werte bleiben im Modell)."""
        if self.flach:
            return (0.0, 0.0, 0.0, 0.0)
        return tuple(float(self.ueberstand.get(s, 0.0) or 0.0) for s in gm.SEITEN)

    @property
    def mit_ueberstand(self) -> bool:
        return any(u > 0 for u in self.ueberstand_tupel)

    @property
    def unterseite_tupel(self) -> tuple[str, str, str, str]:
        """Unterseite des Überstands je Seite in der Reihenfolge `gridmass.SEITEN` (Block 69)."""
        return tuple(gm.FLACH if self.unterseite.get(s) == gm.FLACH else gm.FUSS for s in gm.SEITEN)

    @property
    def koerper_rahmen(self) -> tuple[float, float, float, float]:
        """Außenumriss samt Überstand (x0, y0, x1, y1): die Fläche, in der Taschen liegen dürfen."""
        return gm.koerper_rahmen(*self.aussen_mm, self.ueberstand_tupel)

    def platzierung(self, id: str) -> Platzierung:
        for p in self.werkzeuge:
            if p.id == id:
                return p
        raise KeyError(id)

    def nach_json(self) -> dict:
        return {"format": FORMAT, "kennung": self.kennung, "name": self.name,
                "breite": self.breite, "tiefe": self.tiefe, "hoehe": self.hoehe, "lippe": self.lippe,
                "loecher": _loecher_nach_json(self.loecher), "boden_mm": self.boden_mm,
                "tiefe_mm": self.tiefe_mm, "offset_mm": self.offset_mm, "fase_mm": self.fase_mm,
                "steg_mm": self.steg_mm, "groesse_automatisch": self.groesse_automatisch,
                "werkzeuge": [p.nach_json() for p in self.werkzeuge],
                "mulden": [m.nach_json() for m in self.mulden], "formen": [f.nach_json() for f in self.formen],
                "bemerkung": self.bemerkung} | self._beschriftung_json() | self._staende_json()

    def _staende_json(self) -> dict:
        """Übernommene Stände (Block 109) einmal je Einsatz: Schlüssel -> Daten; nur, wenn es welche gibt."""
        staende = {}
        for p in self.werkzeuge:
            if p.stand is not None and p.stand.schluessel not in staende:
                staende[p.stand.schluessel] = p.stand.daten
        return {"staende": staende} if staende else {}

    def _beschriftung_json(self) -> dict:
        """Beschriftung und Farben (S27) nur, wenn sie etwas sagen: ältere Einsätze bleiben Zeichen für Zeichen
        gleich, ältere Programme lesen neuere Dateien weiter (sie übergehen die Felder)."""
        d = {}
        if self.beschriftungen:
            d["beschriftungen"] = [b.nach_json() for b in self.beschriftungen]
        # seit Block 91 immer geschrieben: fehlt der Schlüssel, ist die Datei älter („vertieft“, 0,6 mm)
        d["schrift"] = self.schrift
        d["schrift_tiefe_mm"] = self.schrift_tiefe_mm
        if self.schrift_hoehe_mm != SCHRIFT_HOEHE_MM:
            d["schrift_hoehe_mm"] = self.schrift_hoehe_mm
        if self.schrift_farbig:
            d["schrift_farbig"] = True
        ueberstand = {s: u for s, u in zip(gm.SEITEN, self.ueberstand_tupel) if u > 0}
        if ueberstand:                      # gleiches Format liest der Planer (`platzierung.Groesse.aus_daten`)
            d["ueberstand"] = ueberstand
            # Regeln des Überstands: 2 = geschnittener Fuß (Block 69); fehlt die Angabe, ist die Datei älter (Fase)
            d["ueberstand_regel"] = UEBERSTAND_REGEL
            flach = {s: gm.FLACH for s, u, art in zip(gm.SEITEN, self.ueberstand_tupel, self.unterseite_tupel)
                     if u > 0 and art == gm.FLACH}
            if flach:                       # nur Abweichungen vom Standard „Fuß“
                d["ueberstand_unterseite"] = flach
        if self.faecher is not None:
            d[fc.SCHLUESSEL] = fc.plan_nach_json(self)
        if self.herkunft:
            d["herkunft"] = self.herkunft
        if tags_bereinigen(self.tags):
            d["tags"] = tags_bereinigen(self.tags)
        if self.zapfen:
            d["zapfen"] = [[round(float(x), 3), round(float(y), 3)] for x, y in self.zapfen]
        if self.label_separat:
            d["label_separat"] = True
        if self.werkzeuglinie != LINIE_STANDARD:
            d["werkzeuglinie"] = bool(self.werkzeuglinie)
        if abs(self.linie_breite_mm - LINIE_BREITE_MM) > 1e-9:
            d["linie_breite_mm"] = float(self.linie_breite_mm)
        if abs(self.linie_abstand_mm - LINIE_ABSTAND_MM) > 1e-9:
            d["linie_abstand_mm"] = float(self.linie_abstand_mm)
        d |= gruppen_nach_json(self)
        if self.bauart == gm.BAUART_FLACH:  # Block 146: nur bei flach, ältere Dateien bleiben Zeichen für Zeichen
            d["bauart"] = self.bauart
            d["flach_mass_mm"] = [round(float(v), 3) for v in self.flach_mass_mm]
            d["flach_hoehe_mm"] = None if self.flach_hoehe_mm is None else round(float(self.flach_hoehe_mm), 3)
        if abs(self.flach_rand_mm - gm.FLACH_RAND_MM) > 1e-9:
            d["flach_rand_mm"] = round(float(self.flach_rand_mm), 3)
        return d

    @classmethod
    def aus_json(cls, d: dict) -> "Einsatz":
        version = int(d.get("format", 0))
        if version > FORMAT:
            raise ValueError(tx("befunde.datei.format_neuer_programm_kann", version=version, format=FORMAT))
        s = cls()
        e = cls(name=str(d.get("name") or s.name), breite=int(d.get("breite", 1)), tiefe=int(d.get("tiefe", 1)),
                hoehe=None if d.get("hoehe") is None else int(d["hoehe"]), lippe=bool(d.get("lippe", True)),
                loecher=_loecher_aus_json(d["loecher"]) if "loecher" in d else gm.Loecher(magnete=True),
                boden_mm=float(d.get("boden_mm", s.boden_mm)),
                tiefe_mm=None if d.get("tiefe_mm") is None else float(d["tiefe_mm"]),
                offset_mm=float(d.get("offset_mm", s.offset_mm)), fase_mm=float(d.get("fase_mm", s.fase_mm)),
                steg_mm=float(d.get("steg_mm", s.steg_mm)),
                # ältere Dateien ohne das Feld: aus, sonst rückte die erste Änderung ein von Hand gelegtes Layout
                groesse_automatisch=bool(d.get("groesse_automatisch", False)),
                werkzeuge=[Platzierung.aus_json(p, d.get("staende") if isinstance(d.get("staende"), dict) else None)
                           for p in d.get("werkzeuge", [])],
                kennung=str(d.get("kennung") or s.kennung),
                mulden=[Griffmulde.aus_json(m) for m in d.get("mulden") or []],
                formen=[Form.aus_json(f) for f in d.get("formen") or []],
                bemerkung=str(d.get("bemerkung") or ""),
                beschriftungen=[beschriftung_aus_json(b) for b in d.get("beschriftungen") or []],
                schrift=d.get("schrift") if d.get("schrift") in SCHRIFT_ARTEN else SCHRIFT_VERTIEFT,
                schrift_tiefe_mm=float(d.get("schrift_tiefe_mm", SCHRIFT_TIEFE_ALT_MM)),
                schrift_hoehe_mm=float(d.get("schrift_hoehe_mm", SCHRIFT_HOEHE_MM)),
                schrift_farbig=bool(d.get("schrift_farbig", False)),
                boden_farbig=_VORGABEN.boden_farbig,        # globale Einstellung, nicht aus der Datei (Block 93)
                farbschicht_mm=_VORGABEN.farbschicht_mm,
                boden_einlage=_VORGABEN.boden_einlage, einlage_spiel_mm=_VORGABEN.einlage_spiel_mm,
                zapfen=zapfen_aus_json(d.get("zapfen")), label_separat=d.get("label_separat") is True,
                ueberstand=ueberstand_aus_json(d.get("ueberstand")),
                unterseite=unterseite_aus_json(d.get("ueberstand_unterseite")),
                herkunft=str(d.get("herkunft") or ""), tags=tags_bereinigen(d.get("tags")),
                werkzeuglinie=d["werkzeuglinie"] if isinstance(d.get("werkzeuglinie"), bool) else LINIE_STANDARD,
                linie_breite_mm=linie_breite_begrenzt(d.get("linie_breite_mm", LINIE_BREITE_MM)),
                linie_abstand_mm=linie_abstand_begrenzt(d.get("linie_abstand_mm", LINIE_ABSTAND_MM)))
        # ein gespeicherter Schalter „pfeil“ (Block 62) wird übergangen und nicht wieder geschrieben (S28b)
        e.ueberstand_alt = e.mit_ueberstand and d.get("ueberstand_regel") != UEBERSTAND_REGEL
        if e.breite < 1 or e.tiefe < 1 or (e.hoehe is not None and e.hoehe < 1):
            raise ValueError(tx("befunde.datei.breite_tiefe_hoehe_muessen"))
        if d.get(fc.SCHLUESSEL) is not None:
            e.faecher = fc.plan_aus_json(d[fc.SCHLUESSEL], e)
        roh_ids = d.get("zapfen_ids")
        if (isinstance(roh_ids, list) and len(roh_ids) == len(e.zapfen) and all(isinstance(i, str) and i for i in roh_ids)
                and len(set(roh_ids)) == len(roh_ids)):
            e.zapfen_ids = list(roh_ids)
        e.gruppen = gruppen_aus_json(d.get("gruppen"))
        gruppen_bereinigen(e)
        e.bauart, e.flach_mass_mm, e.flach_hoehe_mm = flach_aus_json(d)
        e.flach_rand_mm = flach_rand_begrenzt(d.get("flach_rand_mm", gm.FLACH_RAND_MM))
        return e


def _flach_mm(wert) -> float | None:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
        return None
    return round(min(max(float(wert), gm.FLACH_MIN_MM), gm.FLACH_MAX_MM), 3)


def flach_rand_begrenzt(wert) -> float:
    """Rand der Automatik „Kontur + Rand“ (Block 146) auf 0 … FLACH_RAND_MAX_MM begrenzt; Ungültiges gibt den
    Standard FLACH_RAND_MM."""
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
        return gm.FLACH_RAND_MM
    return round(min(max(float(wert), 0.0), gm.FLACH_RAND_MAX_MM), 3)


def flach_aus_json(d: dict) -> tuple[str, tuple[float, float], float | None]:
    """Bauart, Außenmaß und Höhe (Block 146) aus der Datei: fehlt die Bauart oder ist sie unbekannt, gilt Gridfinity
    (ältere Dateien); Maße außerhalb FLACH_MIN_MM … FLACH_MAX_MM werden begrenzt, ungültige nehmen den Standard.
    Nie ein Fehler."""
    s = Einsatz.__dataclass_fields__
    mass, hoehe = s["flach_mass_mm"].default, None
    bauart = d.get("bauart") if d.get("bauart") in gm.BAUARTEN else gm.BAUART_GRIDFINITY
    roh = d.get("flach_mass_mm")
    if isinstance(roh, (list, tuple)) and len(roh) == 2:
        b, t = _flach_mm(roh[0]), _flach_mm(roh[1])
        if b is not None and t is not None:
            mass = (b, t)
    hoehe = _flach_mm(d.get("flach_hoehe_mm"))
    return bauart, mass, hoehe


def ueberstand_aus_json(roh) -> dict[str, float]:
    """Überstand je Seite aus der Datei: unbekannte Seiten und ungültige Werte fallen weg, zu große werden auf
    `gridmass.UEBERSTAND_MAX_MM` begrenzt. Nie ein Fehler."""
    ergebnis = {s: 0.0 for s in gm.SEITEN}
    if not isinstance(roh, dict):
        return ergebnis
    for s in gm.SEITEN:
        wert = roh.get(s)
        if isinstance(wert, (int, float)) and not isinstance(wert, bool) and math.isfinite(wert) and wert > 0:
            ergebnis[s] = round(min(float(wert), gm.UEBERSTAND_MAX_MM), 3)
    return ergebnis


def zapfen_aus_json(roh) -> list[tuple[float, float]]:
    """Zapfen aus der Datei (Block 131): Paare endlicher Zahlen; anderes fällt weg. Nie ein Fehler."""
    if not isinstance(roh, list):
        return []
    ergebnis = []
    for p in roh:
        if (isinstance(p, (list, tuple)) and len(p) == 2
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in p)):
            ergebnis.append((float(p[0]), float(p[1])))
    return ergebnis


# Gruppen im Einsatz (Block 141 Spur B)

GRUPPEN_ARTEN = ("tasche", "mulde", "form", "text", "zapfen")     # wie `gui_einsatz.AUSWAHL_ARTEN`
GRUPPEN_SCHLUESSEL = ("gruppen", "zapfen_ids")                   # ändern die Geometrie nicht


@dataclass
class Elementgruppe:
    """Dauerhafte Gruppe im Einsatz (Block 141 Spur B): Mitglieder als (Art, Kennung) mit Art aus GRUPPEN_ARTEN,
    Werkzeuge über die id der Platzierung, freie Griffmulden, Formen, Texte und Codes über ihre id, Zapfen über
    `Einsatz.zapfen_ids`. Was an einem Werkzeug hängt, ist kein eigenes Mitglied."""

    mitglieder: list[tuple[str, str]] = field(default_factory=list)
    id: str = field(default_factory=_neue_id)

    def nach_json(self) -> dict:
        return {"id": self.id, "mitglieder": [[art, kennung] for art, kennung in self.mitglieder]}


def gruppen_aus_json(roh) -> list[Elementgruppe]:
    """Gruppen aus der Datei: unlesbare Einträge fallen still weg (prüft `gruppen_bereinigen` weiter)."""
    gruppen = []
    for g in roh if isinstance(roh, list) else []:
        if not isinstance(g, dict) or not isinstance(g.get("mitglieder"), list):
            continue
        mitglieder = [(m[0], m[1]) for m in g["mitglieder"]
                      if isinstance(m, (list, tuple)) and len(m) == 2 and m[0] in GRUPPEN_ARTEN
                      and isinstance(m[1], str) and m[1]]
        kennung = g.get("id")
        gruppen.append(Elementgruppe(mitglieder, kennung) if isinstance(kennung, str) and kennung
                       else Elementgruppe(mitglieder))
    return gruppen


def gruppen_nach_json(e: Einsatz) -> dict:
    """„gruppen“ nur, wenn es welche gibt, „zapfen_ids“ nur, wenn eine Gruppe einen Zapfen enthält: ältere Dateien
    bleiben Zeichen für Zeichen gleich."""
    if not e.gruppen:
        return {}
    d = {"gruppen": [g.nach_json() for g in e.gruppen]}
    if any(art == "zapfen" for g in e.gruppen for art, _k in g.mitglieder):
        zapfen_ids_abgleichen(e)
        d["zapfen_ids"] = list(e.zapfen_ids)
    return d


def zapfen_ids_abgleichen(e: Einsatz, vorher: list | None = None, ids_vorher: list[str] | None = None) -> None:
    """`zapfen_ids` passend zu `zapfen` halten. Mit dem Stand vor einer Änderung (`vorher`, `ids_vorher`): gleiche
    Zahl behält die Kennungen nach der Stelle (Verschieben), sonst gehen sie der Reihe nach an Zapfen an derselben
    Stelle (Entfernen, Anhängen), übrige bekommen neue. Ohne Vorstand nur ergänzen oder kürzen."""
    n = len(e.zapfen)
    if vorher is not None and ids_vorher is not None and len(ids_vorher) == len(vorher):
        if e.zapfen_ids != ids_vorher and len(e.zapfen_ids) == n:
            pass                                    # die Änderung hat die Kennungen selbst gesetzt
        elif n == len(vorher):
            e.zapfen_ids = list(ids_vorher)
        else:
            ids, j = [], 0
            for p in e.zapfen:
                k = next((k for k in range(j, len(vorher))
                          if abs(vorher[k][0] - p[0]) < 1e-6 and abs(vorher[k][1] - p[1]) < 1e-6), None)
                if k is None:
                    ids.append(None)
                else:
                    ids.append(ids_vorher[k])
                    j = k + 1
            e.zapfen_ids = ids
    ids = list(e.zapfen_ids[:n])
    vergeben = {i for i in ids if i}
    for k in range(n):
        if k >= len(ids):
            ids.append(None)
        if not ids[k] or ids.count(ids[k]) > 1 and ids.index(ids[k]) != k:
            neu = f"z{k + 1}"
            while neu in vergeben:
                neu = _neue_id()
            ids[k] = neu
            vergeben.add(neu)
    e.zapfen_ids = ids


def gruppen_vorhanden(e: Einsatz) -> set[tuple[str, str]]:
    """Alle Elemente, die Mitglied einer Gruppe sein können: Werkzeuge, freie Griffmulden, Formen, Texte und Codes,
    Zapfen."""
    zapfen_ids_abgleichen(e)
    return ({("tasche", p.id) for p in e.werkzeuge} | {("mulde", m.id) for m in e.mulden}
            | {("form", f.id) for f in e.formen} | {("text", b.id) for b in e.beschriftungen}
            | {("zapfen", i) for i in e.zapfen_ids})


def gruppen_bereinigen(e: Einsatz) -> None:
    """Nach jeder Änderung: Mitglieder, die es nicht mehr gibt (entfernt, an ein Werkzeug gehängt), fallen still weg;
    jedes Element bleibt nur in der ersten Gruppe; Gruppen unter zwei Mitgliedern lösen sich auf."""
    vorhanden = gruppen_vorhanden(e)
    belegt: set[tuple[str, str]] = set()
    neu = []
    ids: set[str] = set()
    for g in e.gruppen:
        mitglieder = []
        for m in g.mitglieder:
            m = (m[0], m[1])
            if m in vorhanden and m not in belegt:
                mitglieder.append(m)
                belegt.add(m)
        if len(mitglieder) >= 2:
            if g.id in ids:
                g.id = _neue_id()
            ids.add(g.id)
            g.mitglieder = mitglieder
            neu.append(g)
    e.gruppen = neu


def gruppe_von(e: Einsatz, art: str, kennung: str) -> Elementgruppe | None:
    return next((g for g in e.gruppen if (art, kennung) in g.mitglieder), None)


def gruppe_anlegen(e: Einsatz, mitglieder) -> Elementgruppe | None:
    """Neue flache Gruppe aus `mitglieder`: Gruppen, die eines davon enthalten, gehen ganz in ihr auf. None, wenn
    weniger als zwei gültige Mitglieder bleiben."""
    vorhanden = gruppen_vorhanden(e)
    wahl = [m for m in dict.fromkeys((a, k) for a, k in mitglieder) if m in vorhanden]
    alte = [g for g in e.gruppen if any(m in g.mitglieder for m in wahl)]
    for g in alte:
        wahl += [m for m in g.mitglieder if m not in wahl and m in vorhanden]
    if len(wahl) < 2:
        return None
    e.gruppen = [g for g in e.gruppen if g not in alte]
    g = Elementgruppe(wahl)
    e.gruppen.append(g)
    return g


def gruppe_aufloesen(e: Einsatz, kennung: str) -> bool:
    vorher = len(e.gruppen)
    e.gruppen = [g for g in e.gruppen if g.id != kennung]
    return len(e.gruppen) != vorher


def unterseite_aus_json(roh) -> dict[str, str]:
    """Unterseite des Überstands je Seite aus der Datei (Block 69): nur „flach“ zählt, alles andere ist „Fuß“."""
    roh = roh if isinstance(roh, dict) else {}
    return {s: gm.FLACH if roh.get(s) == gm.FLACH else gm.FUSS for s in gm.SEITEN}


def ueberstand_text(ueberstand, trenner: str = ", ") -> str:
    """„rechts 17,5 mm, vorne 3 mm“ (Reihenfolge `gridmass.SEITEN`) aus einem dict oder Tupel; leer ohne
    Überstand."""
    werte = ueberstand if isinstance(ueberstand, dict) else dict(zip(gm.SEITEN, ueberstand))
    teile = []
    for s in gm.SEITEN:
        u = werte.get(s) or 0.0
        if isinstance(u, (int, float)) and not isinstance(u, bool) and u > 0:
            teile.append(tx("befunde.ueberstand.seite_mm", seite=seite_name(s), u=sprache.zahl(round(u, 2), 3,
                                                                                               kuerzen=True)))
    return trenner.join(teile)


def speichern(einsatz: Einsatz, pfad: str | Path) -> Path:
    """Als JSON schreiben, erst in eine Zwischendatei, dann ersetzen."""
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    return dateien.schreiben(pfad, dateien.json_text(einsatz.nach_json()))


def laden(pfad: str | Path) -> Einsatz:
    """Einsatz aus der Datei. Ein Stand, dessen Schlüssel nicht zu seinen Daten passt (von Hand geändert), fällt weg
    und wird wie bei alten Dateien beim Öffnen neu ergänzt."""
    pfad = Path(pfad)
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as fehler:
        raise ValueError(tx("befunde.datei.laesst_nicht_lesen", name=pfad.name, fehler=fehler)) from fehler
    return einsatz_aus_daten(daten)


def einsatz_aus_daten(daten: dict) -> Einsatz:
    """`Einsatz.aus_json` für Daten aus einer Datei: Stände, deren Schlüssel nicht zu den Daten passt (von Hand
    geändert), fallen weg (Block 109). Jeder Stand wird einmal geprüft."""
    einsatz = Einsatz.aus_json(daten)
    geprueft: dict[str, Werkzeugstand | None] = {}
    for p in einsatz.werkzeuge:
        if p.stand is not None:
            if p.stand.schluessel not in geprueft:
                geprueft[p.stand.schluessel] = p.stand.geprueft()
            p.stand = geprueft[p.stand.schluessel]
    return einsatz


def staende_in_datei(pfad: str | Path, einsatz: Einsatz) -> bool:
    """Platzierungen der Datei ohne Stand (alte Einsätze, nur im Speicher ergänzt) bekommen den Stand der
    Platzierung gleicher id (Block 109): „staende“ und der Schlüssel; alles andere bleibt, wie es in der Datei steht.
    True, wenn geschrieben wurde."""
    pfad = Path(pfad)
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    nach_id = {p.id: p.stand for p in einsatz.werkzeuge if p.stand is not None}
    staende = dict(daten.get("staende") or {}) if isinstance(daten.get("staende"), dict) else {}
    geaendert = False
    for w in daten.get("werkzeuge") or []:
        s = nach_id.get(w.get("id")) if isinstance(w, dict) and not w.get("stand") else None
        if s is not None:
            w["stand"] = s.schluessel
            staende[s.schluessel] = s.daten
            geaendert = True
    if not geaendert:
        return False
    daten["staende"] = staende
    dateien.schreiben(pfad, dateien.json_text(daten))
    return True


# Taschen: Platzierung plus Bibliothekseintrag

def kontur_transformieren(kontur: Kontur, bezug: tuple[float, float], drehung_grad: float, gespiegelt: bool,
                          ziel: tuple[float, float]) -> Kontur:
    """Kontur um `bezug` spiegeln (an der senkrechten Achse) und drehen, dann nach `ziel` schieben.
    Bögen bleiben Bögen; Spiegeln kehrt die Wölbrichtung um. Gleiche Abbildung wie `punkte_transformieren`."""
    r = math.radians(drehung_grad)
    c, s = math.cos(r), math.sin(r)
    bx, by = bezug
    zx, zy = ziel

    def punkt(p: tuple[float, float]) -> tuple[float, float]:
        x, y = p[0] - bx, p[1] - by
        if gespiegelt:
            x = -x
        return (zx + c * x - s * y, zy + s * x + c * y)

    return Kontur([Segment(punkt(seg.start), punkt(seg.ende), -seg.bulge if gespiegelt else seg.bulge)
                   for seg in kontur.segmente])


def punkte_transformieren(punkte: np.ndarray, bezug: tuple[float, float], drehung_grad: float, gespiegelt: bool,
                          ziel: tuple[float, float], umkehren: bool = False) -> np.ndarray:
    """Punkte (N × 2 oder ein Punkt) wie `kontur_transformieren` abbilden; `umkehren`: zurück in den Rahmen."""
    r = math.radians(drehung_grad)
    c, s = math.cos(r), math.sin(r)
    p = np.asarray(punkte, dtype=float)
    if umkehren:
        d = p - ziel
        x, y = c * d[..., 0] + s * d[..., 1], -s * d[..., 0] + c * d[..., 1]
        if gespiegelt:
            x = -x
        return np.stack([x + bezug[0], y + bezug[1]], axis=-1)
    x, y = p[..., 0] - bezug[0], p[..., 1] - bezug[1]
    if gespiegelt:
        x = -x
    return np.stack([ziel[0] + c * x - s * y, ziel[1] + s * x + c * y], axis=-1)


def bezugspunkt(kontur: Kontur) -> tuple[float, float]:
    """Mitte des achsparallelen Rahmens der Kontur: um diesen Punkt wird ein Werkzeug gedreht."""
    p = kontur_abtasten(kontur)
    mini, maxi = p.min(axis=0), p.max(axis=0)
    return float((mini[0] + maxi[0]) / 2), float((mini[1] + maxi[1]) / 2)


@dataclass
class Tasche:
    """Eine Platzierung mit aufgelöstem Bibliothekseintrag, in Koordinaten des Bins."""

    platzierung: Platzierung
    eintrag: object                      # bibliothek.Eintrag
    aussen: Kontur                       # Werkzeugkontur, enthält schon `offset_enthalten_mm` des Eintrags
    innen: list[Kontur]
    rest_offset_mm: float                # wird beim Bau der Tasche noch aufgeschlagen
    tiefe_mm: float
    hoehe_fehlt: bool
    tiefe_ueberschrieben: bool
    offset_ueberschrieben: bool
    bezug: tuple[float, float] = (0.0, 0.0)      # Drehpunkt im Rahmen des Werkzeugs (`bezugspunkt`)
    # Linienebene (Block 144) in Koordinaten des Bins, mit derselben Abbildung wie `aussen` (Drehpunkt der Tasche).
    # Fertige Linie: liegt schon `linie_einzug_enthalten_mm` innerhalb der Werkzeugkante (positiv nach innen); der
    # „Abstand“ des Einsatzes kommt nach innen dazu. None ohne Linienebene. Das Band rechnet `netzkern.linien_baender`.
    linie: Kontur | None = None
    linie_einzug_enthalten_mm: float = 0.0
    # wirksame Werte der Werkzeuglinie (Block 144): Schalter, Breite, Abstand (≥ 0,1 mm), aus Platzierung oder Einsatz
    linie_an: bool = False
    linie_breite_mm: float = LINIE_BREITE_MM
    linie_abstand_mm: float = LINIE_ABSTAND_MM
    _punkte: np.ndarray | None = field(default=None, repr=False)

    def nach_bin(self, punkte) -> np.ndarray:
        """Punkte aus dem Rahmen des Werkzeugs (Bibliothekskontur) in Koordinaten des Bins."""
        p = self.platzierung
        return punkte_transformieren(punkte, self.bezug, p.drehung_grad, p.gespiegelt, (p.x_mm, p.y_mm))

    def nach_werkzeug(self, punkte) -> np.ndarray:
        """Punkte aus Koordinaten des Bins in den Rahmen des Werkzeugs (Umkehrung von `nach_bin`)."""
        p = self.platzierung
        return punkte_transformieren(punkte, self.bezug, p.drehung_grad, p.gespiegelt, (p.x_mm, p.y_mm), True)

    def bild_nach_bin(self, lage, hoehe_px: int) -> np.ndarray:
        """Affine 2 × 3-Matrix von Pixeln des Bibliotheksbilds (`bibliothek.Bildlage`, Pixelkanten, v nach unten)
        in Koordinaten des Bins: dieselbe Abbildung wie die Kontur, Spiegeln eingeschlossen (S39a)."""
        m = lage.matrix(hoehe_px)
        ecken = np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
        bin_ = self.nach_bin(ecken @ m[:, :2].T + m[:, 2])
        return np.column_stack([bin_[1] - bin_[0], bin_[2] - bin_[0], bin_[0]])

    @property
    def punkte(self) -> np.ndarray:
        """Abgetastete Außenkontur des Werkzeugs (ohne Rest-Offset)."""
        if self._punkte is None:
            self._punkte = kontur_abtasten(self.aussen)
        return self._punkte

    def rahmen(self) -> tuple[float, float, float, float]:
        """Achsparalleler Rahmen der Tasche (mit Offset): x_min, y_min, x_max, y_max."""
        p, o = self.punkte, self.rest_offset_mm
        return (float(p[:, 0].min() - o), float(p[:, 1].min() - o), float(p[:, 0].max() + o),
                float(p[:, 1].max() + o))


def tasche_aufloesen(einsatz: Einsatz, p: Platzierung, eintrag) -> Tasche:
    if p.tiefe_mm is not None:
        tiefe, fehlt = p.tiefe_mm, False
    elif einsatz.tiefe_mm is not None:
        tiefe, fehlt = einsatz.tiefe_mm, False
    elif eintrag.hoehe_mm is not None and eintrag.hoehe_mm > 0:
        tiefe, fehlt = eintrag.hoehe_mm, False      # Standard: Werkzeughöhe (S22, bis 10.12.2026 plus 1 mm)
    else:
        tiefe, fehlt = TIEFE_OHNE_HOEHE_MM, True
    offset = einsatz.offset_mm if p.offset_mm is None else p.offset_mm
    bezug = bezugspunkt(eintrag.aussen)
    ziel = (p.x_mm, p.y_mm)

    def t(k: Kontur) -> Kontur:
        return kontur_transformieren(k, bezug, p.drehung_grad, p.gespiegelt, ziel)

    linie = getattr(eintrag, "linie", None)          # Attrappen in Tests haben keine
    an, breite, abstand = linie_werte(einsatz, p)
    return Tasche(p, eintrag, t(eintrag.aussen), [t(k) for k in eintrag.innen],
                  offset - eintrag.offset_enthalten_mm, float(tiefe), fehlt,
                  p.tiefe_mm is not None, p.offset_mm is not None, bezug,
                  None if linie is None else t(linie.kontur),
                  0.0 if linie is None else float(linie.einzug_enthalten_mm),
                  linie_an=linie is not None and an, linie_breite_mm=breite, linie_abstand_mm=abstand)


def linie_werte(einsatz: Einsatz, p: Platzierung) -> tuple[bool, float, float]:
    """Wirksame Werkzeuglinie einer Platzierung (Block 144): Schalter, Breite und Abstand, eigener Wert vor dem
    Standard des Einsatzes; Breite und Abstand begrenzt (Abstand mindestens 0,1 mm)."""
    an = einsatz.werkzeuglinie if p.linie is None else p.linie
    breite = einsatz.linie_breite_mm if p.linie_breite_mm is None else p.linie_breite_mm
    abstand = einsatz.linie_abstand_mm if p.linie_abstand_mm is None else p.linie_abstand_mm
    return bool(an), linie_breite_begrenzt(breite), linie_abstand_begrenzt(abstand)


def linie_wirksam(einsatz: Einsatz, t: Tasche) -> bool:
    """Bekommt die Tasche ein Linienband (Block 144)? Nur mit Linienebene, Schalter an und Farbboden „mitgedruckt“
    (bei „als Einlage“ keine Linie, Peter: Variante c), nicht im Bin mit Fächern."""
    return t.linie is not None and t.linie_an and einsatz.boden_farbig and einsatz.faecher is None


@dataclass
class Befund:
    """Ergebnis einer Prüfung. `art`: fehlt, hoehe, steg, wand, ausserhalb, tiefe, mulde, form, zone, linie,
    beschriftung, druckbett, mulde_angehoben (Hinweis, Block 132: gebaut flacher, sonst in der Farbschicht); beim Data-Matrix-Code code_klein und code_ruhe (rot), code_feld (gelb); schrift_tiefe
    (gelb): Tiefe der Schrift über dem Fuß begrenzt; schrift_fehlt (Hinweis, Block 105): Systemschrift nicht
    installiert, gesetzt mit Atkinson; stand_fehlt (Hinweis, Block 109): Werkzeug in der Bibliothek gelöscht, der
    Einsatz rechnet mit seiner Kopie; zapfen (Block 131): Zapfen außerhalb der Farbbereiche oder seine Bohrung trifft
    ein Loch oder hat zu wenig Boden darunter, er entfällt; scoop (Block 136, rot): Form, Text
    oder Code liegt auf der Rampe eines Scoops; scoop_begrenzt (gelb): Radius eines Scoops begrenzt oder Scoop
    entfällt; wandradius_begrenzt (gelb, Block 140): Radius der Trennwände in schmalen Fächern begrenzt;
    loch_rest (gelb, Block 136): über Magnet- oder Schraublöchern bleiben weniger als 0,8 mm Material oder
    sie sind nach oben offen."""

    art: str
    text: str
    ids: tuple[str, ...] = ()            # betroffene Platzierungen
    wert_mm: float | None = None
    mulde_id: str | None = None          # betroffene Griffmulde (wand, ausserhalb, mulde)
    form_id: str | None = None           # betroffene Form (form, wand, ausserhalb, steg)
    zone_id: str | None = None           # betroffene Zone (zone)
    linie_id: str | None = None          # betroffene Schnittlinie (linie)
    beschriftung_id: str | None = None   # betroffene Beschriftung (beschriftung)
    zapfen_index: int | None = None      # betroffener Zapfen, Index in `Einsatz.zapfen` (zapfen, Block 131)
    fach_id: str | None = None           # betroffenes Fach (scoop_begrenzt, Block 136)


def taschen(einsatz: Einsatz, bibliothek) -> tuple[list[Tasche], list[Befund]]:
    """Platzierungen mit ihren wirksamen Einträgen auflösen (`wirksamer_eintrag`, Block 109). Fehlt ein Eintrag
    ohne Stand, wird er gemeldet und übersprungen; mit Stand gilt die Kopie, gemeldet als Hinweis."""
    ergebnis: list[Tasche] = []
    befunde: list[Befund] = []
    eintraege = getattr(bibliothek, "eintraege", bibliothek)
    for p in einsatz.werkzeuge:
        e = wirksamer_eintrag(p, eintraege)
        if e is None:
            befunde.append(Befund("fehlt", tx("befunde.taschen.werkzeug_fehlt_bibliothek", kennung=p.kennung), (p.id,)))
            continue
        if getattr(e, "_fehlt", False):
            befunde.append(Befund("stand_fehlt", tx("befunde.taschen.fehlt_bibliothek_alter_stand", name=e.name),
                                  (p.id,)))
        ergebnis.append(tasche_aufloesen(einsatz, p, e))
    return ergebnis, befunde


def fuss_mm(einsatz: Einsatz) -> float:
    """Höhe, auf der der Boden unter den Taschen beginnt: Oberkante des Fußprofils, flach 0 (Block 146)."""
    return gm.boden_unten_mm(gm.BAUART_FLACH if getattr(einsatz, "flach", False) else gm.BAUART_GRIDFINITY)


def _tiefste_mm(einsatz: Einsatz, liste: list[Tasche]) -> float:
    """Tiefste Tasche, Form, Zone oder Griffmulde (gebaute Tiefe, ohne Begrenzung durch die Höhe) ab Oberkante."""
    ohne_mulden = max([t.tiefe_mm for t in liste] + [tiefe for _, _, tiefe in _formen_roh(einsatz, liste)]
                      + [tiefe for _, _, tiefe in _zonen_roh(einsatz, liste)], default=0.0)
    mulden_roh = [tiefe for _, _, tiefe in _mulden_roh(einsatz, liste)]
    if not mulden_roh or max(mulden_roh) <= ohne_mulden:
        return ohne_mulden
    hoch = ohne_grenze(einsatz)
    return max([ohne_mulden] + mulden_tiefen(hoch, liste, mulden_aufloesen(hoch, liste)))


def flach_mm_aufrunden(wert_mm: float) -> float:
    """Maß oder Höhe eines flachen Einsatzes (S28c): auf ganze mm aufgerundet (bis 1e-6 darüber gilt als ganz) und
    auf FLACH_MIN_MM … FLACH_MAX_MM begrenzt. Für Automatik, Vorschlag und von Hand eingegebene Werte."""
    return float(min(max(math.ceil(wert_mm - 1e-6), gm.FLACH_MIN_MM), gm.FLACH_MAX_MM))


def flach_boden_mm(einsatz: Einsatz) -> float:
    """Boden eines flachen Einsatzes für die Höhenautomatik: der eingestellte, mit eingedruckten Magneten (S30a)
    mindestens Oberkante des Hohlraums plus DECKE_MIN_MM (Standard 0,6 + 2,4 + 0,6 = 3,6 mm)."""
    l = einsatz.loecher
    if l is not None and l.eingedrueckt:
        return max(einsatz.boden_mm, l.hohlraum_mm()[1] + gm.DECKE_MIN_MM)
    return einsatz.boden_mm


def flach_hoehe_automatisch(einsatz: Einsatz, liste: list[Tasche]) -> float:
    """Höhe eines flachen Einsatzes ohne eigene Angabe (S28c, Block 146): Boden (`flach_boden_mm`, mit eingedruckten
    Magneten angehoben) plus tiefste Tasche, Form, Zone oder Mulde, auf ganze mm aufgerundet, mindestens
    FLACH_MIN_MM."""
    return flach_mm_aufrunden(flach_boden_mm(einsatz) + _tiefste_mm(einsatz, liste))


def oberkante_mm(einsatz: Einsatz, liste: list[Tasche]) -> float:
    """Höhe der Wandoberkante (z, ohne Lippe): Gridfinity `hoehe_fuer_taschen` Einheiten zu 7 mm, flach die
    eingestellte Höhe oder `flach_hoehe_automatisch`."""
    if einsatz.flach:
        if einsatz.flach_hoehe_mm is not None:
            return float(einsatz.flach_hoehe_mm)
        return flach_hoehe_automatisch(einsatz, liste)
    return hoehe_fuer_taschen(einsatz, liste) * gm.HOEHENEINHEIT_MM


def ohne_grenze(einsatz: Einsatz) -> Einsatz:
    """Kopie ohne Begrenzung durch die Höhe (für die gebauten Muldentiefen): HOEHE_OHNE_GRENZE Einheiten bzw. so
    viele mm."""
    if einsatz.flach:
        return replace(einsatz, flach_hoehe_mm=HOEHE_OHNE_GRENZE * gm.HOEHENEINHEIT_MM)
    return replace(einsatz, hoehe=HOEHE_OHNE_GRENZE)


def hoehe_fuer_taschen(einsatz: Einsatz, liste: list[Tasche]) -> int:
    """Höhe in Einheiten: fest eingestellt oder die kleinste für die tiefste Tasche, Griffmulde, Form oder Zone.
    Flach (Block 146) zählt die Höhe in mm (`oberkante_mm`); hier dann die Einheiten, die sie aufnehmen."""
    if einsatz.flach:
        return max(1, math.ceil(oberkante_mm(einsatz, liste) / gm.HOEHENEINHEIT_MM - 1e-9))
    if einsatz.hoehe is not None:
        return einsatz.hoehe
    if einsatz.faecher is not None:
        return gm.FAECHER_STANDARD_HOEHE
    ohne_mulden = max([t.tiefe_mm for t in liste] + [tiefe for _, _, tiefe in _formen_roh(einsatz, liste)]
                      + [tiefe for _, _, tiefe in _zonen_roh(einsatz, liste)], default=0.0)
    mulden_roh = [tiefe for _, _, tiefe in _mulden_roh(einsatz, liste)]
    # Der Überstand braucht keine eigene Höhe (Block 69): Er ist über dem Fuß voll, Taschen darin haben den Boden
    # auf derselben Höhe wie im übrigen Einsatz
    hoehe = gm.hoehe_fuer(max([ohne_mulden] + mulden_roh), einsatz.boden_mm)
    if not mulden_roh or hoehe == gm.hoehe_fuer(ohne_mulden, einsatz.boden_mm):
        return hoehe
    # Eine Mulde verlangt mehr Höhe: es zählt ihre gebaute Tiefe (Block 132, `mulden_tiefen`), sonst wüchse der Bin
    # für eine Mulde, die über einen farbigen Boden rückt. Gerechnet ohne Begrenzung durch die Höhe.
    hoch = ohne_grenze(einsatz)
    gebaut = mulden_tiefen(hoch, liste, mulden_aufloesen(hoch, liste))
    return gm.hoehe_fuer(max([ohne_mulden] + gebaut), einsatz.boden_mm)


HOEHE_OHNE_GRENZE = 100     # Höheneinheiten, nur für die gebauten Muldentiefen ohne Begrenzung (`hoehe_fuer_taschen`)


def bauform(einsatz: Einsatz) -> Einsatz:
    """Einsatz so, wie er gebaut wird: Mit Fächern (Block 88) fällt alles weg, was ein solcher Einsatz nicht hat
    (`faecher.regelverstoesse`), damit B-Rep und Netzkern dasselbe bauen; sonst der Einsatz selbst. Überstand und
    zweifarbiger Boden bleiben seit Block 127, freie Formen, Texte und Codes seit Block 136. Ändert ihn nie."""
    if einsatz.faecher is None or not fc.regelverstoesse(einsatz):
        return einsatz
    return replace(einsatz, werkzeuge=[], mulden=[])


def schale(einsatz: Einsatz, liste: list[Tasche]) -> gm.Schale:
    """Parameter des Bins. Ohne Stapellippe zählt erhabene Schrift über der Oberkante zur Gesamthöhe (Block 70); mit
    Lippe ist diese immer höher (4,4 mm gegen höchstens 2 mm), dann bleibt die Rechnung aus."""
    erhebung = 0.0 if einsatz.lippe_wirksam else erhebung_mm(einsatz, liste)
    if einsatz.flach:                                  # Block 146: Maße in mm, ohne Fuß, Lippe und Überstand
        return gm.Schale(einsatz.breite, einsatz.tiefe, 1, False, einsatz.loecher, erhebung_mm=erhebung,
                         bauart=gm.BAUART_FLACH, flach_aussen_mm=einsatz.aussen_mm,
                         flach_hoehe_mm=oberkante_mm(einsatz, liste))
    return gm.Schale(einsatz.breite, einsatz.tiefe, hoehe_fuer_taschen(einsatz, liste), einsatz.lippe,
                     einsatz.loecher, einsatz.ueberstand_tupel, einsatz.unterseite_tupel, erhebung)


# Überstand (S28a, S28b, Block 69)
#
# Ein Einsatz darf je Seite über seine Grundfläche hinausragen. Unter dem Überstand läuft das Fußmuster geschnitten
# weiter oder die Unterseite ist flach (`gridfinity._ueberhang`); darüber ist der Körper voll. Taschen, Mulden und
# Formen im Überstand behandelt die Prüfung wie im übrigen Einsatz (Wand gegen den Umriss samt Überstand). Der Pfeil
# am Teil ist am 21. November 2026 entfallen.


def platz_mm(einsatz: Einsatz, liste: list[Tasche]) -> float:
    """Tiefe, die die Höhe des Bins über dem Boden lässt."""
    return oberkante_mm(einsatz, liste) - fuss_mm(einsatz) - einsatz.boden_mm


# Griffmulden (S25)

@dataclass
class Mulde:
    """Griffmulde mit aufgelöster Lage und Tiefe, in Koordinaten des Bins.

    Querschnitt: runder Boden mit Radius `radius_mm`, Achse `tiefe_mm − radius_mm` unter der Oberkante. Ist die
    Mulde tiefer als die halbe Breite, gehen darüber senkrechte Wände bis oben (`wandtiefe_mm`), sonst ist sie
    eine flache Schale, oben trotzdem `breite_mm` breit. Die Enden sind halbkugelig.
    """

    griffmulde: Griffmulde
    a: tuple[float, float]               # Achse in Koordinaten des Bins
    b: tuple[float, float]
    tiefe_mm: float                      # wirksam: auf den Platz über dem Boden begrenzt
    breite_mm: float
    rundung_mm: float
    platzierung_id: str | None           # Werkzeug, an dem sie hängt; None: frei
    name: str | None = None              # Name dieses Werkzeugs
    tiefe_gewuenscht_mm: float = 0.0     # vor der Begrenzung

    @property
    def id(self) -> str:
        return self.griffmulde.id

    @property
    def begrenzt(self) -> bool:
        return self.tiefe_gewuenscht_mm > self.tiefe_mm + _TOLERANZ_MM

    @property
    def radius_mm(self) -> float:
        return muldenradius(self.breite_mm, self.tiefe_mm)

    @property
    def wandtiefe_mm(self) -> float:
        """Höhe der senkrechten Wände; 0 bei einer flachen Mulde."""
        return max(self.tiefe_mm - self.radius_mm, 0.0)

    @property
    def achslaenge_mm(self) -> float:
        return math.dist(self.a, self.b)


def muldenradius(breite_mm: float, tiefe_mm: float) -> float:
    """Radius des Muldenbodens: halbe Breite, bei einer flachen Mulde der Bogen durch Rand und tiefsten Punkt."""
    h = breite_mm / 2
    return h if tiefe_mm > h else (h * h + tiefe_mm * tiefe_mm) / (2 * tiefe_mm)


def _mulden_roh(einsatz: Einsatz, liste: list[Tasche]) -> list[tuple[Griffmulde, Tasche | None, float]]:
    """Mulden mit ihrer Tasche und der gewünschten Tiefe (Standard: Taschentiefe, frei die tiefste Tasche)."""
    ergebnis = []
    for t in liste:
        for g in t.platzierung.mulden:
            ergebnis.append((g, t, t.tiefe_mm if g.tiefe_mm is None else g.tiefe_mm))
    tiefste = max((t.tiefe_mm for t in liste), default=MULDE_TIEFE_FREI_MM)
    for g in einsatz.mulden:
        ergebnis.append((g, None, tiefste if g.tiefe_mm is None else g.tiefe_mm))
    return [(g, t, max(float(tiefe), 0.1)) for g, t, tiefe in ergebnis]


def mulden_aufloesen(einsatz: Einsatz, liste: list[Tasche]) -> list[Mulde]:
    """Mulden der Taschen in `liste` (in deren aktueller Lage) und die freien Mulden, Tiefe begrenzt."""
    platz = platz_mm(einsatz, liste)
    ergebnis = []
    for g, t, tiefe in _mulden_roh(einsatz, liste):
        achse = np.array([[g.x1_mm, g.y1_mm], [g.x2_mm, g.y2_mm]])
        if t is not None:
            achse = t.nach_bin(achse)
        ergebnis.append(Mulde(g, (float(achse[0, 0]), float(achse[0, 1])), (float(achse[1, 0]), float(achse[1, 1])),
                              max(min(tiefe, platz), 0.1), max(g.breite_mm, 1.0),
                              min(max(g.rundung_mm, 0.0), MULDE_RUNDUNG_MAX_MM),
                              None if t is None else t.platzierung.id, None if t is None else t.eintrag.name, tiefe))
    return ergebnis


def mulden(einsatz: Einsatz, bibliothek) -> list[Mulde]:
    """Alle Griffmulden des Einsatzes in Koordinaten des Bins; Mulden an fehlenden Werkzeugen fallen weg."""
    return mulden_aufloesen(einsatz, taschen(einsatz, bibliothek)[0])


def langloch(a, b, breite_mm: float, schritt_mm: float = 0.5) -> np.ndarray:
    """Umriss eines Langlochs um die Achse a–b (gegen den Uhrzeigersinn); a = b: Kreis."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    r = breite_mm / 2
    d = b - a
    laenge = float(np.hypot(*d))
    n = max(16, math.ceil(math.pi * r / schritt_mm))
    if laenge < 1e-9:
        w = np.linspace(0, 2 * math.pi, 2 * n, endpoint=False)
        return a + r * np.column_stack([np.cos(w), np.sin(w)])
    w = math.atan2(d[1], d[0]) + np.linspace(-math.pi / 2, math.pi / 2, n + 1)
    return np.vstack([b + r * np.column_stack([np.cos(w), np.sin(w)]),
                      a + r * np.column_stack([np.cos(w + math.pi), np.sin(w + math.pi)])])


def mulde_umriss(m: Mulde) -> np.ndarray:
    """Umriss der Mulde in der Draufsicht (Langloch in der oberen Breite)."""
    return langloch(m.a, m.b, m.breite_mm)


MULDE_ABSTAND_MM = 0.05     # Muldenboden nie auf einem anderen Boden (Taschen, Formen, Zonen, Mulden)


def _punkt_strecke(p: np.ndarray, s0: np.ndarray, s1: np.ndarray) -> np.ndarray:
    """Abstände der Punkte `p` zu den Strecken s0–s1, paarweise."""
    d = s1 - s0
    laenge2 = np.einsum("ij,ij->i", d, d)
    t = np.clip(np.einsum("ij,ij->i", p - s0, d) / np.where(laenge2 > 1e-18, laenge2, 1.0), 0.0, 1.0)
    return np.hypot(*(s0 + t[:, None] * d - p).T)


MULDE_PROBE_MM = 0.25       # Abstand der Proben in der Draufsicht, an denen `mulden_tiefen` die Böden prüft
MULDE_RASTER_MM = 1.0       # grobes Raster; fein (MULDE_PROBE_MM) nur in Zellen, deren Ecken verschiedene Böden haben


def _mulde_boeden(m: Mulde, streifen_mm: float, rahmen: list[tuple[float, float, float, float]], einsatz: Einsatz,
                  liste: list[Tasche], stufen_liste: list[Stufe]) -> tuple[np.ndarray, np.ndarray]:
    """Farbige Böden unter der Mulde als (Bodentiefe, Abstand zur Achse) je Probe, im Streifen `streifen_mm` um die
    Achse (höchstens die halbe obere Breite). Erst ein grobes Raster (MULDE_RASTER_MM) entlang der Achse, mit
    Rasterlinien auf der Achse und an ihren Enden; wo die vier Ecken einer Zelle nicht denselben Boden haben (Ränder
    von Taschen, Formen, Zonen), dort fein (MULDE_PROBE_MM). In einer Zelle mit gleichen Ecken liegt der kleinste
    Abstand zur Achse an einer Ecke. Ein Boden, der ganz in eine Zelle passt, ohne eine Ecke zu treffen, bleibt
    unbemerkt.
    Nur Proben in einem der Rahmen (x0, y0, x1, y1) der Böden werden gerechnet, die übrigen haben keinen Boden."""
    r = min(streifen_mm, m.breite_mm / 2)
    a, b = np.asarray(m.a, dtype=float), np.asarray(m.b, dtype=float)
    laenge = float(np.hypot(*(b - a)))
    richtung = (b - a) / laenge if laenge > 1e-9 else np.array([1.0, 0.0])
    quer = np.array([-richtung[1], richtung[0]])

    def punkte(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        return a + u.reshape(-1, 1) * richtung + v.reshape(-1, 1) * quer

    def auswerten(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        boden = np.zeros(len(p))
        farbig = np.zeros(len(p), bool)
        im_rahmen = np.zeros(len(p), bool)
        for x0, y0, x1, y1 in rahmen:
            im_rahmen |= (p[:, 0] >= x0) & (p[:, 0] <= x1) & (p[:, 1] >= y0) & (p[:, 1] <= y1)
        if im_rahmen.any():
            q = p[im_rahmen]
            bq = boden_tiefe(q, liste, stufen_liste)
            boden[im_rahmen] = bq
            farbig[im_rahmen] = farbig_an(einsatz, q, liste, stufen_liste, boden=bq) & (bq > _TOLERANZ_MM)
        return boden, farbig

    def linien(stuecke: list[tuple[float, float]]) -> np.ndarray:
        """Rasterlinien höchstens MULDE_RASTER_MM auseinander, genau auf den Grenzen der Stücke."""
        teile = [np.linspace(x0, x1, max(1, math.ceil((x1 - x0) / MULDE_RASTER_MM)) + 1)[:-1]
                 for x0, x1 in stuecke if x1 - x0 > 1e-9]
        return np.concatenate(teile + [np.array([stuecke[-1][1]])])

    # Rasterlinien auf der Achse (v = 0) und an ihren Enden (u = 0, u = Länge): so liegt in jeder Zelle der kleinste
    # Abstand zur Achse an einer Ecke (gerader Teil: |v|, Enden: Abstand zum Endpunkt, je Viertel monoton)
    u = linien([(-r, 0.0), (0.0, laenge), (laenge, laenge + r)])
    v = linien([(-r, 0.0), (0.0, r)])
    nu, nv = len(u) - 1, len(v) - 1
    uu, vv = np.meshgrid(u, v, indexing="ij")
    grob = punkte(uu, vv)
    boden, farbig = auswerten(grob)
    wert = np.where(farbig, boden, -1.0).reshape(nu + 1, nv + 1)
    ecken = np.stack([wert[:-1, :-1], wert[1:, :-1], wert[:-1, 1:], wert[1:, 1:]])
    rand = np.argwhere(np.ptp(ecken, axis=0) > 1e-6)
    alle_p, alle_b, alle_f = [grob], [boden], [farbig]
    if len(rand):
        # je Zelle ein feines Raster samt Rand (die Kanten zu Nachbarzellen mit gleichen Ecken gehören dazu)
        n = max(2, math.ceil(MULDE_RASTER_MM / MULDE_PROBE_MM))
        t = np.linspace(0.0, 1.0, n + 1)
        tu, tv = np.meshgrid(t, t, indexing="ij")
        u0, v0 = u[rand[:, 0]][:, None], v[rand[:, 1]][:, None]
        su, sv = (u[rand[:, 0] + 1] - u[rand[:, 0]])[:, None], (v[rand[:, 1] + 1] - v[rand[:, 1]])[:, None]
        fein = punkte((u0 + tu.reshape(1, -1) * su).reshape(-1), (v0 + tv.reshape(1, -1) * sv).reshape(-1))
        fb, ff = auswerten(fein)
        alle_p.append(fein)
        alle_b.append(fb)
        alle_f.append(ff)
    p, boden, farbig = np.vstack(alle_p), np.concatenate(alle_b), np.concatenate(alle_f)
    n = len(p)
    abstand = _punkt_strecke(p, np.repeat(a[None], n, 0), np.repeat(b[None], n, 0))
    behalten = farbig & (abstand <= r)
    return boden[behalten], abstand[behalten]


_MULDEN_BOEDEN: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}


_MULDEN_TIEFEN: dict[tuple, list[tuple[float, bool]]] = {}
_MULDEN_TIEFEN_MAX = 64


def _flaechen_schluessel(p: np.ndarray) -> tuple:
    p = np.ascontiguousarray(p, dtype=float)
    return hash(p.round(4).tobytes()), len(p)


def mulden_tiefen(einsatz: Einsatz, liste: list[Tasche], mulden_liste: list[Mulde],
                  stufen_liste: list[Stufe] | None = None) -> list[float]:
    """Gebaute Tiefe jeder Griffmulde, siehe `mulden_tiefen_gruende`."""
    return [tiefe for tiefe, _farbe in mulden_tiefen_gruende(einsatz, liste, mulden_liste, stufen_liste)]


def mulden_tiefen_gruende(einsatz: Einsatz, liste: list[Tasche], mulden_liste: list[Mulde],
                          stufen_liste: list[Stufe] | None = None) -> list[tuple[float, bool]]:
    """Gebaute Tiefe jeder Griffmulde (Reihenfolge wie `mulden_liste`), für beide Kerne, die Einlagen, die
    Zapfenprüfung und die Höhe des Bins gleich. Die Tiefe sinkt in Schritten von MULDE_ABSTAND_MM, bis

    - der Muldenboden mindestens MULDE_ABSTAND_MM von jedem anderen Boden weg ist: Taschen, Formen und Zonen (Block
      132) und frühere Mulden. Ein Boden, den die Mulde nur berührt (Zylinder auf Ebene), ergibt Splitterflächen;
    - die Mulde nicht in der Farbschicht eines farbigen Bodens endet (Block 132). Reicht sie an einer Stelle weniger
      als Schichtdicke plus MULDE_ABSTAND_MM unter den Boden, der dort wirkt und farbig ist, rückt sie über ihn;
      sonst bliebe unter dem Muldenboden ein dünner, gewölbter Rest der Schicht. Tiefere Mulden schneiden die Schicht
      ganz durch und bleiben, ebenso Mulden, die den Boden nicht erreichen.

    Geprüft wird an Proben in der Draufsicht der Mulde mit derselben Regel wie der Körper: wirksame Bodentiefe
    (`boden_tiefe`, Zonen und Formen ersetzen den Taschenboden) und Farbe (`farbig_an`), nur wenn der Einsatz eine
    Farbschicht hat (mitgedruckt oder als Einlage). Eine Probe zählt, wo die Mulde in der Höhe des Bodens so breit
    ist, dass sie die Probe erreicht. Die Tiefe wird nie größer als die wirksame (der Platz über dem Boden bleibt).

    Je Mulde (Tiefe, angehoben): `angehoben` True, wenn die Farbschicht sie angehoben hat (Hinweis in `pruefen`); die
    kleinen Schritte gegen berührende Böden zählen nicht."""
    if not mulden_liste:
        return []
    if stufen_liste is None:
        stufen_liste = stufen(einsatz, liste)
    farbe = einsatz.farbschicht_vorhanden and einsatz.faecher is None and bool(liste or stufen_liste)
    # je Stand gemerkt (wie `_UMRISSE`): `pruefen` und die Höhe fragen mehrmals
    schluessel = (farbe, round(float(einsatz.farbschicht_mm), 4),
                  tuple(sorted(farbwerte(einsatz).items())) if farbe else (),
                  tuple((t.platzierung.id, *_flaechen_schluessel(t.punkte), round(t.rest_offset_mm, 4),
                         round(t.tiefe_mm, 4)) for t in liste),
                  tuple((s_.id, s_.rang, *_flaechen_schluessel(s_.umriss), round(s_.tiefe_mm, 4), s_.tasche_id,
                         s_.nur_in_tasche) for s_ in stufen_liste),
                  tuple((m.id, m.a, m.b, round(m.breite_mm, 4), round(m.tiefe_mm, 4)) for m in mulden_liste))
    boden_schluessel = schluessel[:5]
    gemerkt = _MULDEN_TIEFEN.get(schluessel)
    if gemerkt is not None:
        return list(gemerkt)
    belegt = [t.tiefe_mm for t in liste] + [s.tiefe_mm for s in stufen_liste if s.tiefe_mm > _TOLERANZ_MM]
    band = max(einsatz.farbschicht_mm, 0.1) + MULDE_ABSTAND_MM
    rahmen: list[tuple[float, float, float, float]] = []
    flachster = 0.1
    if farbe:
        for t in liste:
            u = _offset_umriss_gemerkt(t)
            rahmen.append((*u.min(axis=0), *u.max(axis=0)))
        for s_ in stufen_liste:
            if s_.tiefe_mm > _TOLERANZ_MM:
                rahmen.append((*s_.umriss.min(axis=0), *s_.umriss.max(axis=0)))
        flachster = max(min([t.tiefe_mm for t in liste] + [s_.tiefe_mm for s_ in stufen_liste
                                                            if s_.tiefe_mm > _TOLERANZ_MM]), 0.1)
    tiefen: list[tuple[float, bool]] = []
    for m in mulden_liste:
        boden = abstand = None
        if farbe:
            # Breite der Mulde eine Bandhöhe über ihrem Boden, mit dem größten Radius (flachste mögliche Tiefe):
            # weiter außen erreicht sie keine Schicht mehr
            r_max = muldenradius(m.breite_mm, flachster)
            streifen = math.sqrt(2 * r_max * band) + MULDE_PROBE_MM
            # die Böden unter der Mulde hängen nicht an ihrer Tiefe: je Lage gemerkt (begrenzt und unbegrenzt gleich)
            k = (boden_schluessel, m.a, m.b, round(m.breite_mm, 4))
            gemerkt_boeden = _MULDEN_BOEDEN.get(k)      # erst lokal: ein anderer Thread kann leeren
            if gemerkt_boeden is None:
                gemerkt_boeden = _mulde_boeden(m, streifen, rahmen, einsatz, liste, stufen_liste)
                if len(_MULDEN_BOEDEN) >= _MULDEN_TIEFEN_MAX:
                    _MULDEN_BOEDEN.clear()
                _MULDEN_BOEDEN[k] = gemerkt_boeden
            boden, abstand = gemerkt_boeden

        def in_schicht(tiefe: float) -> bool:
            if boden is None or not len(boden):
                return False
            h = tiefe - boden
            nah = (h > 1e-9) & (h < band - 1e-9)
            if not nah.any():
                return False
            r = muldenradius(m.breite_mm, tiefe)
            h = h[nah]
            breite = np.where(h >= r, r, np.sqrt(np.maximum(r * r - (r - h) ** 2, 0.0)))
            return bool(np.any(abstand[nah] < np.minimum(breite, m.breite_mm / 2)))

        tiefe, angehoben = m.tiefe_mm, False
        while tiefe > 2 * MULDE_ABSTAND_MM:
            if in_schicht(tiefe):
                angehoben = True
            elif not any(abs(tiefe - b) < MULDE_ABSTAND_MM - 1e-9 for b in belegt):
                break
            tiefe -= MULDE_ABSTAND_MM
        tiefen.append((tiefe, angehoben))
        belegt.append(tiefe)
    if len(_MULDEN_TIEFEN) >= _MULDEN_TIEFEN_MAX:
        _MULDEN_TIEFEN.clear()
    _MULDEN_TIEFEN[schluessel] = list(tiefen)
    return tiefen


def _streckenpunkte(a, b, schritt_mm: float = 0.25) -> np.ndarray:
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    n = max(2, math.ceil(math.dist(a, b) / schritt_mm) + 1)
    return a + np.linspace(0.0, 1.0, n)[:, None] * (b - a)


def werkzeug_unter_linie(einsatz: Einsatz, bibliothek, a, b, liste: list[Tasche] | None = None) -> Platzierung | None:
    """Werkzeug, dessen Tasche (mit Offset) die Linie a–b schneidet oder den Punkt a = b enthält; bei mehreren das
    mit der längsten Schnittstrecke. `liste`: schon aufgelöste Taschen (spart das Auflösen)."""
    if liste is None:
        liste = taschen(einsatz, bibliothek)[0]
    punkte = _streckenpunkte(a, b)
    laenge = max(math.dist(punkte[0], punkte[-1]), 1e-9)
    bester, beste_laenge = None, 0.0
    for t in liste:
        x0, y0, x1, y1 = t.rahmen()
        im_rahmen = (punkte[:, 0] >= x0) & (punkte[:, 0] <= x1) & (punkte[:, 1] >= y0) & (punkte[:, 1] <= y1)
        if not im_rahmen.any():
            continue
        d = _abstaende(punkte, t.punkte, t.rest_offset_mm + 1.0)
        anteil = float(np.mean(d > -t.rest_offset_mm))
        if anteil > 0 and anteil * laenge >= beste_laenge:
            bester, beste_laenge = t.platzierung, anteil * laenge
    return bester


def mulde_suchen(einsatz: Einsatz, id: str) -> tuple[Griffmulde, Platzierung | None]:
    """Griffmulde nach id und das Werkzeug, an dem sie hängt (None: frei)."""
    for g in einsatz.mulden:
        if g.id == id:
            return g, None
    for p in einsatz.werkzeuge:
        for g in p.mulden:
            if g.id == id:
                return g, p
    raise KeyError(id)


def _tasche_zu(einsatz: Einsatz, bibliothek, p: Platzierung) -> Tasche:
    e = wirksamer_eintrag(p, bibliothek)
    if e is None:
        raise KeyError(p.kennung)
    return tasche_aufloesen(einsatz, p, e)


def mulde_anlegen(einsatz: Einsatz, bibliothek, a, b, **werte) -> tuple[Griffmulde, Platzierung | None]:
    """Mulde mit der Achse a–b (Koordinaten des Bins) anlegen. Sie hängt am Werkzeug unter der Linie
    (`werkzeug_unter_linie`), sonst ist sie frei. `werte`: breite_mm, tiefe_mm, rundung_mm. Ändert den Einsatz."""
    p = werkzeug_unter_linie(einsatz, bibliothek, a, b)
    achse = np.array([a, b], dtype=float)
    if p is not None:
        achse = _tasche_zu(einsatz, bibliothek, p).nach_werkzeug(achse)
    g = Griffmulde(*(round(float(v), 4) for v in achse.reshape(-1)), **werte)
    (einsatz.mulden if p is None else p.mulden).append(g)
    return g, p


def mulde_achse_setzen(einsatz: Einsatz, bibliothek, id: str, a, b) -> None:
    """Achse einer Mulde aus Koordinaten des Bins setzen (Griffe ziehen); sie bleibt, wo sie hängt."""
    g, p = mulde_suchen(einsatz, id)
    achse = np.array([a, b], dtype=float)
    if p is not None:
        achse = _tasche_zu(einsatz, bibliothek, p).nach_werkzeug(achse)
    g.x1_mm, g.y1_mm, g.x2_mm, g.y2_mm = (round(float(v), 4) for v in achse.reshape(-1))


def mulde_entfernen(einsatz: Einsatz, id: str) -> bool:
    try:
        g, p = mulde_suchen(einsatz, id)
    except KeyError:
        return False
    (einsatz.mulden if p is None else p.mulden).remove(g)
    return True


# Formen und Höhenmodell (S37, S37a, S39)
#
# Höhenmodell: An jeder Stelle gilt eine Bodentiefe ab Oberkante. Grundlage ist die Tasche (Rang 0), darüber liegen
# `Stufe`n mit Rang: Zonen (Rang 1, Block 45) und Formen (Rang 2). Der höhere Rang gilt vor dem niedrigeren, im
# selben Rang gewinnt die tiefste Stufe. Eine Stufe an einer Tasche ersetzt deren Tiefe innerhalb der Tasche (auch
# nach oben: Sockel, flachere Zone), außerhalb der Tasche schneidet sie nur (eine abziehende Form verbreitert die
# Tasche). Freie Formen schneiden nur. Griffmulden liegen außerhalb dieses Modells und werden danach geschnitten.

RANG_TASCHE, RANG_ZONE, RANG_FORM = 0, 1, 2


def form_umriss(art: str, mitte, drehung_grad: float, breite_mm: float, laenge_mm: float, eckenradius_mm: float,
                aufweitung_mm: float = 0.0, schritt_mm: float = 0.5) -> np.ndarray:
    """Umriss eines Kreises, (abgerundeten) Rechtecks, Langlochs oder Sechskants gegen den Uhrzeigersinn, um
    `aufweitung_mm` nach außen versetzt (negativ: nach innen). Das Rechteck hat `breite_mm` entlang seiner x-Achse,
    um `drehung_grad` gedreht; das Langloch ist ein Rechteck mit der halben kürzeren Seite als Eckenradius. Der
    Sechskant hat die Schlüsselweite `breite_mm` entlang seiner x-Achse (Flanken links und rechts, Ecken oben und
    unten); versetzt wird an den Flanken, die Ecken bleiben spitz."""
    mx, my = float(mitte[0]), float(mitte[1])
    if art == FORM_KREIS:
        r = max(breite_mm / 2 + aufweitung_mm, 0.01)
        n = 4 * max(12, math.ceil(math.pi / 2 * r / schritt_mm))      # Vielfaches von 4: symmetrisch
        w = np.linspace(0, 2 * math.pi, n, endpoint=False)
        return np.column_stack([mx + r * np.cos(w), my + r * np.sin(w)])
    if art == FORM_SECHSKANT:
        apothem = max(breite_mm / 2 + aufweitung_mm, 0.01)
        r_ecke = apothem / math.cos(math.pi / 6)
        ecken = [(r_ecke * math.cos(w), r_ecke * math.sin(w)) for w in np.radians(np.arange(-90, 270, 60))]
        k = max(11, math.ceil(r_ecke / schritt_mm))   # Punkte je Flanke: 6 · k ≥ 64, die Ecken bleiben Punkte
        punkte = []
        for i in range(6):
            a, b = np.array(ecken[i]), np.array(ecken[(i + 1) % 6])
            punkte += [tuple(a + (b - a) * t) for t in np.linspace(0, 1, k, endpoint=False)]
        p = np.array(punkte)
    else:
        hb, hl = max(breite_mm / 2 + aufweitung_mm, 0.01), max(laenge_mm / 2 + aufweitung_mm, 0.01)
        rr = min(hb, hl) if art == FORM_LANGLOCH else min(max(eckenradius_mm + aufweitung_mm, 0.0), hb, hl)
        k = max(1, math.ceil(math.pi / 2 * rr / schritt_mm))
        punkte = []
        for i, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
            cx, cy = sx * (hb - rr), sy * (hl - rr)
            w0 = -math.pi / 2 + i * math.pi / 2
            for w in np.linspace(w0, w0 + math.pi / 2, k + 1) if rr > 1e-9 else [w0 + math.pi / 4]:
                punkte.append((cx + rr * math.cos(w), cy + rr * math.sin(w)) if rr > 1e-9 else (sx * hb, sy * hl))
        p = np.array(punkte)
        if art == FORM_LANGLOCH:              # an den Enden fallen Bogenende und nächster Bogenanfang zusammen
            p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-9]]
            if len(p) > 1 and np.linalg.norm(p[0] - p[-1]) < 1e-9:
                p = p[:-1]
    r = math.radians(drehung_grad)
    c, s = math.cos(r), math.sin(r)
    return np.column_stack([mx + c * p[:, 0] - s * p[:, 1], my + s * p[:, 0] + c * p[:, 1]])


@dataclass
class FormImBin:
    """Form mit aufgelöster Lage und Tiefe, in Koordinaten des Bins."""

    form: Form
    mitte: tuple[float, float]
    drehung_grad: float                  # im Bin
    platzierung_id: str | None           # Werkzeug, an dem sie hängt; None: frei
    name: str | None                     # Name dieses Werkzeugs
    basis_mm: float                      # Tiefe der Grundtasche (frei: 0)
    tiefe_gewuenscht_mm: float           # ab Oberkante, vor der Begrenzung (Sockel über der Oberkante: negativ)
    tiefe_mm: float                      # ab Oberkante, wirksam: 0 bis zum Platz über dem Boden
    # Bin mit Fächern (Block 136): Tiefe und Höhe zählen ab dem Fachboden (`basis_mm` ist dann seine Tiefe ab
    # Oberkante), erhöhend wirkt. `fach_id`: Fach, in dem die Form liegt; `fach_grund`: warum sie nicht gebaut wird
    # (`faecher_elemente.AUSSERHALB`, `RAND`), sonst None
    im_fach: bool = False
    fach_id: str | None = None
    fach_grund: str | None = None
    # an einer gespiegelten Tasche (Block 140): links und rechts eines Scoops tauschen (`form_scoop.wand_im_bin`). Im
    # Taschen-Bin steht in `fach_grund` `faecher_elemente.SCOOP`, wenn die Form auf der Rampe eines Rechtecks liegt
    gespiegelt: bool = False

    @property
    def id(self) -> str:
        return self.form.id

    @property
    def art(self) -> str:
        return self.form.art

    @property
    def frei(self) -> bool:
        return self.platzierung_id is None

    @property
    def erhoehend(self) -> bool:
        return self.form.erhoehend

    @property
    def wirkungslos(self) -> bool:
        """Freie Form, die erhöhen soll: gibt es nicht (S37), sie bleibt ohne Wirkung. Im Bin mit Fächern (Block 136)
        wirkt sie erhöhend; ohne Wirkung ist dort nur eine Form mit 0 mm."""
        if self.im_fach:
            return self.form.tiefe_mm <= 1e-6
        return self.frei and (self.form.erhoehend or self.form.tiefe_mm <= 0)

    @property
    def gebaut(self) -> bool:
        """Im Bin mit Fächern: wird die Form gebaut (wirkt, liegt ganz in einem Fach und hat Platz)? Bleibt nach der
        Begrenzung keine Tiefe, wird sie nicht gebaut (sonst nähme sie ihre Fläche aus der Farbschicht)."""
        return (self.im_fach and not self.wirkungslos and self.fach_grund is None
                and abs(self.stufe_fach_mm) >= FACH_STUFE_MIN_MM)

    @property
    def stufe_fach_mm(self) -> float:
        """Im Bin mit Fächern: wirksame Tiefe unter (positiv) bzw. Höhe über dem Fachboden (negativ)."""
        return self.tiefe_mm - self.basis_mm

    @property
    def relativ_mm(self) -> float | None:
        """Stufe zum Boden der Grundtasche mit Vorzeichen (wirksam); frei None."""
        return None if self.frei else self.tiefe_mm - self.basis_mm

    @property
    def begrenzt(self) -> bool:
        return not self.wirkungslos and abs(self.tiefe_gewuenscht_mm - self.tiefe_mm) > _TOLERANZ_MM

    @property
    def breite_mm(self) -> float:
        return max(self.form.breite_mm, FORM_MIN_MM)

    @property
    def laenge_mm(self) -> float:
        if form_einmassig(self.form.art) or self.form.seiten_gleich:
            return self.breite_mm
        return max(self.form.laenge_mm, FORM_MIN_MM)

    @property
    def eckenradius_mm(self) -> float:
        """Kreis: Radius, Langloch: halbe kürzere Seite, Sechskant: 0 (spitze Ecken)."""
        if self.form.art == FORM_KREIS:
            return self.breite_mm / 2
        if self.form.art == FORM_SECHSKANT:
            return 0.0
        if self.form.art == FORM_LANGLOCH:
            return min(self.breite_mm, self.laenge_mm) / 2
        return min(max(self.form.eckenradius_mm, 0.0), min(self.breite_mm, self.laenge_mm) / 2)

    def umriss(self, aufweitung_mm: float = 0.0, schritt_mm: float = 0.5) -> np.ndarray:
        return form_umriss(self.art, self.mitte, self.drehung_grad, self.breite_mm, self.laenge_mm,
                           self.eckenradius_mm, aufweitung_mm, schritt_mm)


def _formen_roh(einsatz: Einsatz, liste: list[Tasche]) -> list[tuple[Form, Tasche | None, float]]:
    """Formen mit ihrer Tasche und der gewünschten Tiefe ab Oberkante (ohne Platz und Begrenzung)."""
    ergebnis = [(f, t, t.tiefe_mm + f.relativ_mm) for t in liste for f in t.platzierung.formen]
    ergebnis += [(f, None, 0.0 if f.erhoehend else f.tiefe_mm) for f in einsatz.formen]
    return ergebnis


def formen_aufloesen(einsatz: Einsatz, liste: list[Tasche]) -> list[FormImBin]:
    """Formen der Taschen in `liste` (in deren aktueller Lage) und die freien Formen, Tiefe begrenzt: abziehend
    höchstens bis zum Platz über dem Boden, ein Sockel höchstens bis zur Oberkante. Im Bin mit Fächern nach den Regeln
    von `faecher_elemente` (`_formen_im_fach`)."""
    if einsatz.faecher is not None:
        return _formen_im_fach(einsatz, liste)
    platz = platz_mm(einsatz, liste)
    ergebnis = []
    for f, t, tiefe in _formen_roh(einsatz, liste):
        if t is None:
            mitte, drehung, pid, name, basis = (f.x_mm, f.y_mm), f.drehung_grad, None, None, 0.0
        else:
            p = t.platzierung
            mitte = tuple(float(v) for v in t.nach_bin(np.array([f.x_mm, f.y_mm])))
            drehung = p.drehung_grad + (-f.drehung_grad if p.gespiegelt else f.drehung_grad)
            pid, name, basis = p.id, t.eintrag.name, t.tiefe_mm
        ergebnis.append(FormImBin(f, (float(mitte[0]), float(mitte[1])), drehung % 360, pid, name, basis, tiefe,
                                  min(max(tiefe, 0.0), max(platz, 0.0)),
                                  gespiegelt=t is not None and t.platzierung.gespiegelt))
    _formen_auf_rampen(einsatz, ergebnis)
    return ergebnis


def _formen_auf_rampen(einsatz: Einsatz, formen_liste: list[FormImBin]) -> None:
    """Formen auf der Rampe eines Rechtecks mit Scoop (Block 140) bekommen den Grund `faecher_elemente.SCOOP`: rot,
    sie werden nicht gebaut. Die eigene Rampe zählt nicht; die Rampen stammen von den Formen, die bis hier gebaut
    würden (ein Durchgang, keine Kette)."""
    if not any(f.form.scoop is not None for f in formen_liste):
        return
    from . import faecher_elemente as fe
    from . import form_scoop as fs
    rampen = fs.rampen(einsatz, formen_liste)
    if not rampen:
        return
    for f in formen_liste:
        if f.fach_grund is None and not f.wirkungslos and fs.auf_fremder_rampe(f.umriss(), rampen, f.id):
            f.fach_grund = fe.SCOOP


def _formen_im_fach(einsatz: Einsatz, liste: list[Tasche]) -> list[FormImBin]:
    """Freie Formen im Bin mit Fächern (Block 136): Tiefe und Höhe ab dem Fachboden (`basis_mm`, ab Oberkante),
    vertieft höchstens `faecher_elemente.boden_frei_mm`, erhöhend höchstens bis zur Oberkante der Trennwände; dazu
    Fach und Grund aus `faecher_elemente.lage_pruefen`."""
    from . import faecher_elemente as fe
    oben = oberkante_mm(einsatz, liste)
    basis = fe.fachboden_tiefe(einsatz, oben)
    faecher, rampen = fe.flaechen(einsatz), fe.scoop_rampen(einsatz)
    hoch = max(fe.hoehe_frei_mm(einsatz, oben), 0.0)
    kreise = fe.loch_kreise(einsatz)
    ergebnis = []
    for f in einsatz.formen:
        x = FormImBin(f, (float(f.x_mm), float(f.y_mm)), f.drehung_grad % 360, None, None, basis, basis, basis,
                      im_fach=True)
        if f.erhoehend:
            x.tiefe_gewuenscht_mm, x.tiefe_mm = basis - f.tiefe_mm, basis - min(f.tiefe_mm, hoch)
        else:
            # über einem Magnet- oder Schraubloch bleibt der Rest über dessen Oberkante (`untergrenze_z`)
            frei = max(fe.boden_frei_mm(einsatz, f.farbiger_boden and einsatz.farbschicht_vorhanden, x.umriss(),
                                        kreise), 0.0)
            x.tiefe_gewuenscht_mm, x.tiefe_mm = basis + f.tiefe_mm, basis + min(f.tiefe_mm, frei)
        x.fach_id, x.fach_grund = fe.lage_pruefen(einsatz, x.mitte, x.umriss(), f.erhoehend, faecher, rampen)
        ergebnis.append(x)
    _formen_auf_rampen(einsatz, ergebnis)
    return ergebnis


def formen(einsatz: Einsatz, bibliothek) -> list[FormImBin]:
    """Alle Formen des Einsatzes in Koordinaten des Bins; Formen an fehlenden Werkzeugen fallen weg."""
    return formen_aufloesen(einsatz, taschen(einsatz, bibliothek)[0])


@dataclass
class Stufe:
    """Fläche mit eigener Bodentiefe im Höhenmodell (S37a). Block 45 hängt Zonen mit `RANG_ZONE` ein: Umriss der
    Zone (in der Tasche), Tiefe ab Oberkante, `tasche_id` und `nur_in_tasche` True. `form` ist gesetzt, wenn die
    Stufe eine Form ist; der Körper baut sie dann mit echten Kreisen und Bögen."""

    id: str
    rang: int
    umriss: np.ndarray                   # Polygon in Koordinaten des Bins
    tiefe_mm: float                      # Boden ab Oberkante, wirksam
    tasche_id: str | None                # Grundtasche, deren Tiefe sie ersetzt; None: schneidet nur
    nur_in_tasche: bool                  # Fläche auf die Tasche beschnitten (Sockel, Zonen)
    form: FormImBin | None = None


def stufen(einsatz: Einsatz, liste: list[Tasche], formen_liste: list[FormImBin] | None = None,
           zonen_liste: list["ZoneImBin"] | None = None) -> list[Stufe]:
    """Stufen des Höhenmodells: Formen (Rang 2) und Zonen (Rang 1). Freie Formen ohne Wirkung fallen weg, ebenso
    Zonen ohne Wirkung oder mit Stufe 0 (sie ändern nichts)."""
    if formen_liste is None:
        formen_liste = formen_aufloesen(einsatz, liste)
    if zonen_liste is None:
        zonen_liste = zonen_aufloesen(einsatz, liste)
    # Formen im Bin mit Fächern sind keine Stufen (Block 136): sie stehen auf dem Fachboden, nicht in einer Tasche,
    # und die Kerne bauen sie im Schritt der Fächer
    ergebnis = [Stufe(f.id, RANG_FORM, f.umriss(), f.tiefe_mm, f.platzierung_id, f.erhoehend, f)
                for f in formen_liste if not f.wirkungslos and not f.im_fach and f.fach_grund is None]
    ergebnis += [Stufe(z.id, RANG_ZONE, z.umriss_koerper, z.tiefe_mm, z.platzierung_id, True)
                 for z in zonen_liste if not z.wirkungslos and abs(z.tiefe_mm - z.basis_mm) > 1e-6]
    return ergebnis


def _in_tasche(punkte: np.ndarray, t: Tasche) -> np.ndarray:
    return _abstaende(punkte, t.punkte, t.rest_offset_mm + 1.0) > -t.rest_offset_mm


def boden_tiefe(punkte, liste: list[Tasche], stufen_liste: list[Stufe]) -> np.ndarray:
    """Bodentiefe ab Oberkante an den Punkten (0: kein Hohlraum), ohne Fase und Griffmulden: dieselbe Regel, nach
    der der Körper gebaut wird."""
    p = np.atleast_2d(np.asarray(punkte, dtype=float))
    tiefe = np.zeros(len(p))
    in_tasche = {}
    for t in liste:
        drin = _in_tasche(p, t)
        in_tasche[t.platzierung.id] = drin
        tiefe = np.where(drin, np.maximum(tiefe, t.tiefe_mm), tiefe)
    for rang in sorted({s.rang for s in stufen_liste}):
        ersetzt = np.full(len(p), -np.inf)               # Stufen, die die Tiefe ihrer Tasche ersetzen
        schnitt = np.full(len(p), -np.inf)               # Stufen, die nur schneiden
        for s in (s for s in stufen_liste if s.rang == rang):
            drin = _abstaende(p, s.umriss, 0.0) > 0
            eigene = in_tasche.get(s.tasche_id, np.zeros(len(p), bool)) if s.tasche_id is not None else None
            if s.nur_in_tasche:
                drin &= eigene
            if eigene is not None:
                ersetzt = np.where(drin & eigene, np.maximum(ersetzt, s.tiefe_mm), ersetzt)
                drin &= ~eigene
            schnitt = np.where(drin, np.maximum(schnitt, s.tiefe_mm), schnitt)
        tiefe = np.where(np.isfinite(ersetzt), ersetzt, tiefe)
        tiefe = np.maximum(tiefe, schnitt)
    return tiefe


# Farbschicht je Element (S27b, Block 70, Block 129)
#
# Die Farbschicht liegt im Boden der Taschen aus Werkzeugkonturen. Regel: Werkzeugtasche an; eine Zone ist ein Teil
# der Werkzeugtasche und übernimmt deren Wert; eine Form (frei oder am Werkzeug) nur mit dem Kästchen „Farbiger
# Boden“ und nur, wenn sie vertieft (ein Sockel bleibt in der Grundfarbe, Block 129); Griffmulden sind aus. Ob die
# Farbschicht überhaupt gilt, bestimmt die globale Einstellung in den Optionen (Block 93, `farbvorgaben_setzen`).
# Welcher Boden an einer Stelle farbig ist, entscheidet der Reihe nach: Taschen, dann Stufen nach Rang und Tiefe
# (wie `boden_tiefe`), zuletzt Griffmulden, aber nur außerhalb von Taschen und Stufen (eine Mulde in der Tasche
# endet knapp über deren Boden, der Boden gehört dort der Tasche).

def farbschicht_standard(element, platzierung: Platzierung | None = None) -> bool:
    """Farbschicht nach Art: Werkzeugtasche an, Zone wie ihre Tasche, vertiefende Form mit „Farbiger Boden“ an,
    sonst aus."""
    if isinstance(element, Platzierung):
        return True
    if isinstance(element, Zone):
        return farbschicht_wirksam(platzierung) if platzierung is not None else True
    if isinstance(element, Form):
        return element.farbiger_boden and not element.erhoehend
    return False


def farbschicht_wirksam(element, platzierung: Platzierung | None = None) -> bool:
    """Ob das Element die Farbschicht bekommt: Taschen und Zonen ja, vertiefende Formen mit „Farbiger Boden“
    (Block 129), Mulden nie. Alte Werte „farbschicht“ aus Dateien (Block 70) gelten nicht mehr (Block 93)."""
    return farbschicht_standard(element, platzierung)


def farbwerte(einsatz: Einsatz) -> dict[str, bool]:
    """Wirksamer Wert des Kästchens je id: Platzierungen, Formen, Zonen und Griffmulden."""
    werte: dict[str, bool] = {}
    for p in einsatz.werkzeuge:
        werte[p.id] = farbschicht_wirksam(p)
        for x in (*p.formen, *p.mulden, *p.zonen):
            werte[x.id] = farbschicht_wirksam(x, p)
    for x in (*einsatz.formen, *einsatz.mulden):
        werte[x.id] = farbschicht_wirksam(x)
    return werte


def stufen_farbfolge(stufen_liste: list[Stufe]) -> list[Stufe]:
    """Reihenfolge, in der Stufen den Boden übernehmen: nach Rang, im Rang die tiefere später (sie gewinnt)."""
    return sorted(stufen_liste, key=lambda s: (s.rang, s.tiefe_mm))


def farbig_an(einsatz: Einsatz, punkte, liste: list[Tasche], stufen_liste: list[Stufe],
              mulden_liste: list[Mulde] | None = None, boden: np.ndarray | None = None) -> np.ndarray:
    """Liegt der Boden an den Punkten unter der Farbschicht (ohne Rücksicht auf `boden_farbig`)? Dieselbe Regel wie
    der Körper (`einsatz.farbschicht`): ein Element färbt seine Fläche, soweit sein Boden dort höchstens eine
    Schichtdicke von der wirksamen Bodentiefe entfernt liegt. `boden`: schon gerechnete `boden_tiefe` der Punkte."""
    p = np.atleast_2d(np.asarray(punkte, dtype=float))
    if einsatz.faecher is not None:
        return _farbig_im_fach(einsatz, p, liste)
    werte = farbwerte(einsatz)
    dicke = max(einsatz.farbschicht_mm, 0.1)
    if boden is None:
        boden = boden_tiefe(p, liste, stufen_liste)
    farbig = np.zeros(len(p), bool)
    belegt = np.zeros(len(p), bool)
    in_tasche = {}
    for t in liste:
        drin = _in_tasche(p, t)
        in_tasche[t.platzierung.id] = drin
        belegt |= drin
        nah = drin & (np.abs(boden - t.tiefe_mm) < dicke)
        farbig = np.where(nah, werte.get(t.platzierung.id, True), farbig)
    for s in stufen_farbfolge(stufen_liste):
        drin = _abstaende(p, s.umriss, 0.0) > 0
        if s.nur_in_tasche:
            drin &= in_tasche.get(s.tasche_id, np.zeros(len(p), bool))
        belegt |= drin
        nah = drin & (np.abs(boden - s.tiefe_mm) < dicke)
        farbig = np.where(nah, werte.get(s.id, False), farbig)
    for m in mulden_liste or []:
        drin = (_abstaende(p, mulde_umriss(m), 0.0) > 0) & ~belegt
        farbig = np.where(drin, werte.get(m.id, False), farbig)
    return farbig & ~_auf_form_rampen(einsatz, p, [s.form for s in stufen_liste if s.form is not None])


def _auf_form_rampen(einsatz: Einsatz, p: np.ndarray, formen_liste: list[FormImBin]) -> np.ndarray:
    """Liegen die Punkte im Grundriss des Füllkörpers eines Rechtecks mit Scoop (Block 140)? Dort ist keine
    Farbschicht."""
    weg = np.zeros(len(p), bool)
    if not any(f.form.scoop is not None for f in formen_liste):
        return weg
    from . import form_scoop as fs
    for x in fs.rampen(einsatz, formen_liste):
        weg |= _in_umriss(p, x.grundriss)
    return weg


def _in_umriss(p: np.ndarray, umriss: np.ndarray) -> np.ndarray:
    return _abstaende(p, umriss, 0.0) > 0


def _farbig_im_fach(einsatz: Einsatz, p: np.ndarray, liste: list[Tasche]) -> np.ndarray:
    """`farbig_an` im Bin mit Fächern (Block 136): der ganze Fachboden ohne die Trennwände; eine gebaute Form nimmt
    ihre Fläche heraus (erhöhend in der Grundfarbe, vertieft ohne „Farbiger Boden“ mit Boden in der Grundfarbe)."""
    drin = _faecher_innen(einsatz, p)
    for f in _formen_im_fach(einsatz, liste):
        if f.gebaut and (f.erhoehend or not f.form.farbiger_boden):    # wie `faecher_elemente.farbschicht_ohne`
            drin &= ~_in_umriss(p, f.umriss())
    return drin & ~_auf_form_rampen(einsatz, p, [f for f in _formen_im_fach(einsatz, liste) if f.gebaut])


def fach_formen_gebaut(einsatz: Einsatz, liste: list[Tasche]) -> list[FormImBin]:
    """Im Bin mit Fächern die Formen, die gebaut werden (Block 136); sonst leer."""
    if einsatz.faecher is None:
        return []
    return [f for f in _formen_im_fach(einsatz, liste) if f.gebaut]


def _fach_formen_farbig(einsatz: Einsatz, formen_liste: list[FormImBin]) -> list[FormImBin]:
    """Gebaute vertiefte Formen im Fach mit eigener Farbschicht am Boden („Farbiger Boden“, Block 136)."""
    if not einsatz.farbschicht_vorhanden:
        return []
    return [f for f in formen_liste if f.gebaut and not f.erhoehend and f.form.farbiger_boden]


def _fach_formen_pruefen(einsatz: Einsatz, alle: list[FormImBin]) -> list[Befund]:
    """Formen im Bin mit Fächern (Block 136): nicht ganz in einem Fach (rot, wird nicht gebaut), ohne Wirkung oder
    begrenzt (gelb, mit dem nötigen Boden bzw. der Oberkante der Trennwände)."""
    from . import faecher_elemente as fe
    befunde = []
    for f in alle:
        wer = form_name(f)
        if f.fach_grund == fe.SCOOP:            # auf der Rampe eines Scoops: rot, wird nicht gebaut
            befunde.append(Befund("scoop", tx("befunde.scoop.liegt_auf", wer=wer), form_id=f.id))
            continue
        if f.fach_grund is not None:
            befunde.append(Befund("ausserhalb", tx(f"befunde.faecher_elemente.{f.fach_grund}", wer=wer), (), None,
                                  None, f.id))
            continue
        if f.wirkungslos:
            befunde.append(Befund("form", tx("befunde.faecher_elemente.form_null", wer=wer), (), None, None, f.id))
            continue
        if not f.begrenzt:
            continue
        gewuenscht, wirksam = abs(f.tiefe_gewuenscht_mm - f.basis_mm), abs(f.stufe_fach_mm)
        if f.erhoehend:
            text = tx("befunde.faecher_elemente.form_wand", wer=wer, hoehe=sprache.zahl(wirksam, 1),
                      hoehe_gewuenscht=sprache.zahl(gewuenscht, 1))
        else:
            farbig = f.form.farbiger_boden and einsatz.farbschicht_vorhanden
            boden = sprache.zahl(fe.boden_noetig_mm(einsatz, gewuenscht, farbig, f.umriss()), 1)
            text = (tx("befunde.faecher_elemente.form_boden", wer=wer, tiefe=sprache.zahl(fe.abgerundet(wirksam), 1),
                       tiefe_gewuenscht=sprache.zahl(gewuenscht, 1), boden=boden) if f.gebaut else
                    tx("befunde.faecher_elemente.form_kein_platz", wer=wer, boden=boden))
        befunde.append(Befund("form", text, (), gewuenscht - wirksam, None, f.id))
    return befunde


def form_suchen(einsatz: Einsatz, id: str) -> tuple[Form, Platzierung | None]:
    """Form nach id und das Werkzeug, an dem sie hängt (None: frei)."""
    for f in einsatz.formen:
        if f.id == id:
            return f, None
    for p in einsatz.werkzeuge:
        for f in p.formen:
            if f.id == id:
                return f, p
    raise KeyError(id)


def _drehung_nach_werkzeug(p: Platzierung, grad_bin: float) -> float:
    grad = grad_bin - p.drehung_grad
    return round((-grad if p.gespiegelt else grad) % 360, 4) % 360


def form_anlegen(einsatz: Einsatz, bibliothek, art: str, mitte, breite_mm: float, laenge_mm: float | None = None,
                 drehung_grad: float = 0.0, **werte) -> tuple[Form, Platzierung | None]:
    """Form mit Mitte und Drehung in Koordinaten des Bins anlegen. Liegt die Mitte über einer Tasche, hängt sie an
    diesem Werkzeug (Stufe Standard FORM_STUFE_MM tiefer als die Tasche), sonst ist sie frei (Standard
    FORM_TIEFE_FREI_MM ab Oberkante). `werte`: weitere Felder von `Form`. Ändert den Einsatz."""
    if art not in FORM_ARTEN:
        raise ValueError(tx("befunde.formen.unbekannte_form", art=repr(art)))
    p = werkzeug_unter_linie(einsatz, bibliothek, mitte, mitte)
    m = np.asarray(mitte, dtype=float)
    drehung = float(drehung_grad) % 360
    if p is not None:
        m = _tasche_zu(einsatz, bibliothek, p).nach_werkzeug(m)
        drehung = _drehung_nach_werkzeug(p, drehung)
    if laenge_mm is None or form_einmassig(art):
        laenge_mm = breite_mm
    if einsatz.faecher is not None:
        # Bin mit Fächern (Block 136): ab dem Fachboden so tief, wie er hergibt; erhöhend erlaubt
        from . import faecher_elemente as fe
        werte.setdefault("tiefe_mm", fe.tiefe_neu_mm(einsatz))
    werte.setdefault("tiefe_mm", FORM_STUFE_MM if p is not None else FORM_TIEFE_FREI_MM)
    if p is None and einsatz.faecher is None:
        werte["erhoehend"] = False
    f = Form(art, round(float(m[0]), 4), round(float(m[1]), 4), float(breite_mm), float(laenge_mm),
             drehung if form_drehbar(art) else 0.0, **werte)
    (einsatz.formen if p is None else p.formen).append(f)
    return f, p


def form_lage_setzen(einsatz: Einsatz, bibliothek, id: str, mitte, drehung_grad: float | None = None) -> None:
    """Mitte (und Drehung) einer Form aus Koordinaten des Bins setzen; sie bleibt, wo sie hängt."""
    f, p = form_suchen(einsatz, id)
    m = np.asarray(mitte, dtype=float)
    if p is not None:
        m = _tasche_zu(einsatz, bibliothek, p).nach_werkzeug(m)
    f.x_mm, f.y_mm = round(float(m[0]), 4), round(float(m[1]), 4)
    if drehung_grad is not None and form_drehbar(f.art):
        f.drehung_grad = _drehung_nach_werkzeug(p, drehung_grad) if p is not None else round(drehung_grad % 360, 4)


def form_entfernen(einsatz: Einsatz, id: str) -> bool:
    try:
        f, p = form_suchen(einsatz, id)
    except KeyError:
        return False
    (einsatz.formen if p is None else p.formen).remove(f)
    return True


# Raster aus gleichen Formen (S26)

RASTER_MAX = 50                  # höchstens so viele Spalten und Reihen


def form_ausdehnung(art: str, breite_mm: float, laenge_mm: float | None = None) -> tuple[float, float]:
    """Achsparallele Ausdehnung einer ungedrehten Form: Sechskant über die Flanken mal über die Ecken."""
    if laenge_mm is None or form_einmassig(art):
        laenge_mm = breite_mm
    if art == FORM_SECHSKANT:
        return float(breite_mm), float(breite_mm) / math.cos(math.pi / 6)
    return float(breite_mm), float(laenge_mm)


def raster_mitten(spalten: int, reihen: int, abstand_x_mm: float, abstand_y_mm: float,
                  mitte=(0.0, 0.0)) -> list[tuple[float, float]]:
    """Mitten eines Rasters mit `spalten` × `reihen` Formen im Mittenabstand, mittig um `mitte`. Reihenfolge: hinten
    links beginnend, Reihe für Reihe nach vorne, in jeder Reihe von links nach rechts."""
    mx, my = float(mitte[0]), float(mitte[1])
    x0 = mx - (spalten - 1) * abstand_x_mm / 2
    y0 = my + (reihen - 1) * abstand_y_mm / 2
    return [(round(x0 + i * abstand_x_mm, 4), round(y0 - j * abstand_y_mm, 4))
            for j in range(reihen) for i in range(spalten)]


def raster_mitte_vorschlagen(einsatz: Einsatz, bibliothek, breite_mm: float, tiefe_mm: float) -> tuple[float, float]:
    """Mitte für ein neues Raster der Größe `breite_mm` × `tiefe_mm` (Ausdehnung über alle Formen): in einem leeren
    Einsatz die Mitte des Bins, sonst rechts neben allem, was schon liegt, mit dem Steg dazwischen und auf halber
    Höhe. So hängt keine Form des Rasters ungewollt an einem Werkzeug. Im Bin mit Fächern (Block 136) die Mitte des
    ersten Fachs ohne Formen und Beschriftungen, sonst des ersten Fachs."""
    if einsatz.faecher is not None:
        return _fach_mitte_vorschlagen(einsatz)
    liste, _ = taschen(einsatz, bibliothek)
    mulden_liste = mulden_aufloesen(einsatz, liste)
    formen_liste = [f for f in formen_aufloesen(einsatz, liste) if not f.erhoehend and not f.wirkungslos]
    schilder = [x.umriss() for x in beschriftungen_aufloesen(einsatz, liste, ebenen=False)]
    if not liste and not mulden_liste and not formen_liste and not schilder:
        return 0.0, 0.0
    x0, y0, x1, y1 = _gruppe(liste, mulden_liste, formen_liste, schilder)
    return round(float(x1 + einsatz.steg_mm + breite_mm / 2), 4), round(float((y0 + y1) / 2), 4)


def _fach_mitte_vorschlagen(einsatz: Einsatz) -> tuple[float, float]:
    from . import faecher_elemente as fe
    faecher = fe.flaechen(einsatz)
    if not faecher:
        return 0.0, 0.0
    belegt = [(f.x_mm, f.y_mm) for f in einsatz.formen] + [(b.x_mm, b.y_mm) for b in einsatz.beschriftungen]
    leer = [f for f in faecher if not any(f.lichte.enthaelt(x, y) for x, y in belegt)]
    r = (leer or faecher)[0].lichte
    return round((r.x0 + r.x1) / 2, 4), round((r.y0 + r.y1) / 2, 4)


def raster_anlegen(einsatz: Einsatz, bibliothek, art: str, breite_mm: float, laenge_mm: float | None = None,
                   spalten: int = 1, reihen: int = 1, abstand_x_mm: float | None = None,
                   abstand_y_mm: float | None = None, spiel_mm: float = RASTER_SPIEL_MM, mitte=(0.0, 0.0),
                   **werte) -> list[tuple[Form, Platzierung | None]]:
    """Raster aus gleichen Formen anlegen: jedes Maß um `spiel_mm` größer (6,35 mm + 0,2 mm Spiel ergibt 6,55 mm),
    Mittenabstand ohne Angabe die Ausdehnung plus der Steg des Einsatzes. Jede Form ist eine eigene Form nach
    `form_anlegen` (über einem Werkzeug hängt sie an ihm). Ändert den Einsatz."""
    if art not in FORM_ARTEN:
        raise ValueError(tx("befunde.formen.unbekannte_form", art=repr(art)))
    spalten, reihen = int(spalten), int(reihen)
    if not (1 <= spalten <= RASTER_MAX and 1 <= reihen <= RASTER_MAX):
        raise ValueError(tx("befunde.formen.spalten_reihen_muessen_zwischen", raster_max=RASTER_MAX))
    breite = round(float(breite_mm) + float(spiel_mm), 4)
    laenge = breite if laenge_mm is None or form_einmassig(art) else round(float(laenge_mm) + float(spiel_mm), 4)
    if min(breite, laenge) < FORM_MIN_MM:
        raise ValueError(tx("befunde.formen.formen_brauchen_mindestens_mm", form_min=sprache.zahl(FORM_MIN_MM, 3,
                                                                                                  kuerzen=True)))
    dx, dy = form_ausdehnung(art, breite, laenge)
    ax = dx + einsatz.steg_mm if abstand_x_mm is None else float(abstand_x_mm)
    ay = dy + einsatz.steg_mm if abstand_y_mm is None else float(abstand_y_mm)
    return [form_anlegen(einsatz, bibliothek, art, m, breite, laenge, **werte)
            for m in raster_mitten(spalten, reihen, ax, ay, mitte)]


def form_name(f: FormImBin) -> str:
    """„Kreis an „Stab““, „Freies Rechteck“, „Freier Sechskant“, „Freies Langloch“."""
    if f.frei:
        frei = {FORM_KREIS: tx("befunde.form.frei_kreis"), FORM_RECHTECK: tx("befunde.form.frei_rechteck"),
                FORM_LANGLOCH: tx("befunde.form.frei_langloch"), FORM_SECHSKANT: tx("befunde.form.frei_sechskant")}
        return frei.get(f.art, tx("befunde.form.frei_form"))
    return tx("befunde.form.an_werkzeug", form=form_namen().get(f.art, tx("befunde.form.form")), name=f.name)


def _formen_pruefen(liste: list[Tasche], alle: list[FormImBin], rahmen: tuple[float, float, float, float],
                    steg: float) -> list[Befund]:
    """Begrenzung, Wand zur Außenseite und Steg zu anderen Taschen. Wand und Steg nur für abziehende Formen, soweit
    sie über ihre Tasche hinausragen oder frei liegen; eine Form in ihrer Tasche ändert deren Umriss nicht."""
    befunde = []
    taschen_nach_id = {t.platzierung.id: t for t in liste}
    for f in alle:
        ids = () if f.frei else (f.platzierung_id,)
        wer = form_name(f)
        if f.wirkungslos:
            befunde.append(Befund("form", tx("befunde.formen.frei_liegende_formen_wirken", wer=wer), ids,
                                  None, None, f.id))
            continue
        if f.fach_grund is not None:           # auf der Rampe eines Rechtecks (Block 140): rot, wird nicht gebaut
            befunde.append(Befund("scoop", tx("befunde.scoop.liegt_auf", wer=wer), ids, form_id=f.id))
            continue
        if f.begrenzt:
            if f.tiefe_gewuenscht_mm < 0:
                text = tx("befunde.formen.sockel_reicht_oberkante_oberkante", wer=wer)
            else:
                text = (tx("befunde.formen.tief_mm_ab_oberkante", wer=wer,
                           tiefe_gewuenscht=sprache.zahl(f.tiefe_gewuenscht_mm, 3, kuerzen=True),
                           tiefe=sprache.zahl(f.tiefe_mm, 3, kuerzen=True)))
            befunde.append(Befund("form", text, ids,
                                  abs(f.tiefe_gewuenscht_mm - f.tiefe_mm), None, f.id))
        if f.erhoehend:
            continue
        umriss = f.umriss()
        eigene = taschen_nach_id.get(f.platzierung_id)
        abstand = wandabstand(umriss, *_rahmen_masse(rahmen))
        grenze = steg
        if eigene is not None:
            grenze = min(steg, wandabstand(eigene.punkte, *_rahmen_masse(rahmen)) - eigene.rest_offset_mm)
        if abstand <= 0:
            befunde.append(Befund("ausserhalb", tx("befunde.formen.ragt_rand_bins", wer=wer), ids, abstand, None, f.id))
        elif abstand < grenze - _TOLERANZ_MM:
            befunde.append(Befund("wand", tx("befunde.formen.wand_mm_mindestens_mm", wer=wer,
                                             abstand=sprache.zahl(abstand, 1), steg=sprache.zahl(steg, 3,
                                                                                                 kuerzen=True)), ids, abstand, None, f.id))
        x0, y0 = umriss.min(axis=0)
        x1, y1 = umriss.max(axis=0)
        for t in liste:
            if t is eigene:
                continue
            r = t.rahmen()
            if r[0] - steg > x1 or x0 - steg > r[2] or r[1] - steg > y1 or y0 - steg > r[3]:
                continue
            roh = randabstand(umriss, t.punkte, steg + t.rest_offset_mm + 1.0)
            abstand = roh - t.rest_offset_mm if roh > 0 else -1.0
            if abstand < steg - _TOLERANZ_MM:
                text = (tx("befunde.formen.ueberlappt", wer=wer, name=t.eintrag.name) if abstand <= 0 else
                        tx("befunde.formen.steg_zwischen_mm_mindestens", wer=wer, name=t.eintrag.name,
                           abstand=sprache.zahl(abstand, 1), steg=sprache.zahl(steg, 3, kuerzen=True)))
                befunde.append(Befund("steg", text, (*ids, t.platzierung.id), max(abstand, 0.0),
                                      None, f.id))
    return befunde


# Beschriftung (S27, S27c)
#
# Eine Beschriftung (Text, in Block 58 auch der Data-Matrix-Code) liegt wie eine Form frei im Bin oder hängt an einem
# Werkzeug, wenn sie in dessen Tasche oder bis TEXT_NEBEN_MM daneben gesetzt wird; dann wandert sie mit. Ihre Ebene ist
# die Bodentiefe unter ihrer Mitte nach `boden_tiefe` (0: Oberfläche, sonst Boden einer Tasche, Zone oder Form). Ein
# Zeichen liegt auf der Ebene, wenn alle Punkte seines Umrisses dort dieselbe Tiefe haben, nicht in einer Griffmulde
# und, auf der Oberfläche, nicht in der Fase einer Tasche liegen. Zeichen daneben fallen im Körper als Ganzes weg
# (schwebende Buchstaben); die Beschriftung liegt dann über einer Kante und bekommt einen roten Rahmen.

EBENE_TOLERANZ_MM = 0.01
FACH_GRUENDE = ("fach_ausserhalb", "fach_rand", "fach_scoop")  # `faecher_elemente.AUSSERHALB`, `RAND`, `SCOOP`
_PROBE_MM = 0.3                  # Punktabstand der Umrisse für die Ebenenprüfung


@dataclass
class BeschriftungImBin:
    """Beschriftung mit aufgelöster Lage und Ebene, in Koordinaten des Bins. Daraus zeichnen Draufsicht, Export und
    Körper; für den Data-Matrix-Code liefert `objekt.teile(eintrag)` die Module."""

    objekt: object                       # Text oder DataMatrix
    mitte: tuple[float, float]
    drehung_grad: float                  # im Bin
    platzierung_id: str | None           # Werkzeug, an dem sie hängt; None: frei
    name: str | None                     # Name dieses Werkzeugs
    ebene_mm: float | None = None        # Tiefe der Fläche unter der Mitte ab Oberkante; None: keine Ebene
    auf_ebene: tuple[bool, ...] = ()     # je Zeichen: ganz auf der Ebene
    grund: str | None = None             # ohne Ebene: "ausserhalb", "mulde"
    eintrag: object = None               # Eintrag des Werkzeugs, an dem sie hängt (Inhalt des Codes)
    kante: bool = False                  # Code samt Ruhezone nicht ganz auf der Ebene (bleibt trotzdem ganz)

    @property
    def id(self) -> str:
        return self.objekt.id

    @property
    def art(self) -> str:
        return self.objekt.art

    @property
    def frei(self) -> bool:
        return self.platzierung_id is None

    @cached_property
    def satz(self):
        return self.objekt.teile(self.eintrag)

    @property
    def code(self) -> bool:
        return self.objekt.art == BESCHRIFTUNG_CODE

    @cached_property
    def zeichen(self) -> list[list]:
        """Je Zeichen seine Umrisse (`schrift.Kontur`) im Bin, gedreht und verschoben, nie gespiegelt."""
        from . import schrift
        return [[schrift.Kontur(tuple(schrift.transformieren(s, self.mitte, self.drehung_grad) for s in k.segmente),
                                k.loch) for k in z.konturen] for z in self.satz.zeichen]

    @property
    def oberflaeche(self) -> bool:
        return self.ebene_mm is not None and self.ebene_mm < EBENE_TOLERANZ_MM

    @property
    def ueber_kante(self) -> bool:
        """Keine Ebene oder mindestens ein Zeichen (beim Code: ein Teil samt Ruhezone) nicht ganz darauf (roter
        Rahmen)."""
        return self.ebene_mm is None or not all(self.auf_ebene) or self.kante

    @property
    def weg(self) -> int:
        """Zahl der Zeichen, die im Körper wegfallen."""
        return len(self.zeichen) if self.ebene_mm is None else sum(not a for a in self.auf_ebene)

    def umriss(self, aufweitung_mm: float = 0.0) -> np.ndarray:
        """Rahmen aus Block und Umrissen als gedrehtes Rechteck im Bin, gegen den Uhrzeigersinn."""
        x0, y0, x1, y1 = self.satz.rahmen
        a = aufweitung_mm
        ecken = np.array([[x0 - a, y0 - a], [x1 + a, y0 - a], [x1 + a, y1 + a], [x0 - a, y1 + a]])
        r = math.radians(self.drehung_grad)
        c, s = math.cos(r), math.sin(r)
        return np.column_stack([self.mitte[0] + c * ecken[:, 0] - s * ecken[:, 1],
                                self.mitte[1] + s * ecken[:, 0] + c * ecken[:, 1]])


def _beschriftungen_roh(einsatz: Einsatz, liste: list[Tasche]) -> list[BeschriftungImBin]:
    """Beschriftungen der Taschen in `liste` (in deren aktueller Lage) und die freien, ohne Ebene."""
    ergebnis = []
    for t in liste:
        p = t.platzierung
        for b in p.beschriftungen:
            mitte = t.nach_bin(np.array([b.x_mm, b.y_mm]))
            drehung = p.drehung_grad + (-b.drehung_grad if p.gespiegelt else b.drehung_grad)
            ergebnis.append(BeschriftungImBin(b, (float(mitte[0]), float(mitte[1])), drehung % 360, p.id,
                                              t.eintrag.name, eintrag=t.eintrag))
    # im Bin mit Fächern trägt ein Code die Daten des Einsatzes (Block 136)
    daten = EinsatzDaten.von(einsatz) if einsatz.faecher is not None else None
    ergebnis += [BeschriftungImBin(b, (b.x_mm, b.y_mm), b.drehung_grad % 360, None, None, eintrag=daten)
                 for b in einsatz.beschriftungen]
    return ergebnis


@dataclass(frozen=True)
class EinsatzDaten:
    """Daten eines Codes im Bin mit Fächern (Block 136): Er hängt an keinem Werkzeug und trägt den Namen des
    Einsatzes im Feld „name“ (`werkzeug_daten` liest `name` und `katalog` wie bei einem Eintrag)."""
    name: str
    katalog: None = None

    @classmethod
    def von(cls, einsatz: Einsatz) -> "EinsatzDaten":
        return cls(str(einsatz.name or ""))


def ebenen_bestimmen(einsatz: Einsatz, liste: list[Tasche], beschriftungen: list[BeschriftungImBin],
                     stufen_liste: list[Stufe] | None = None, mulden_liste: list[Mulde] | None = None) -> None:
    """Ebene und Zeichen auf der Ebene jeder Beschriftung setzen (S27c), nach der Regel des Körpers."""
    if not beschriftungen:
        return
    if einsatz.faecher is not None:
        _ebenen_im_fach(einsatz, liste, beschriftungen)
        return
    if stufen_liste is None:
        stufen_liste = stufen(einsatz, liste)
    if mulden_liste is None:
        mulden_liste = mulden_aufloesen(einsatz, liste)
    masse = _rahmen_masse(einsatz.koerper_rahmen)
    mulden_umrisse = [mulde_umriss(m) for m in mulden_liste]
    fase = fase_groesste(einsatz)          # Fase je Öffnung (S24): sicher mit der größten

    def in_mulde(p: np.ndarray) -> bool:
        return any(np.any(_abstaende(p, u, 1.0) > -_BERUEHRT_MM) for u in mulden_umrisse)

    def in_fase(p: np.ndarray) -> bool:
        return (any(np.any(_abstaende(p, t.punkte, t.rest_offset_mm + fase + 1.0) > -(t.rest_offset_mm + fase))
                    for t in liste)
                or (fase > 0 and any(np.any(_abstaende(p, u, fase + 1.0) > -fase) for u in mulden_umrisse)))

    # erhabene Schrift auf der Oberfläche ragt nicht in die Stapellippe (Block 70): Abstand zum Rand mindestens der
    # Einzug der Lippe an ihrem Fuß
    rand = gm.LIPPE_PROFIL[0][0] if einsatz.erhaben and einsatz.lippe_wirksam else 0.0

    def auf_der_ebene(p: np.ndarray, ebene: float) -> bool:
        return (wandabstand(p, *masse) > (rand if ebene < EBENE_TOLERANZ_MM else 0.0)
                and bool(np.all(np.abs(boden_tiefe(p, liste, stufen_liste) - ebene) < EBENE_TOLERANZ_MM))
                and not in_mulde(p) and not (ebene < EBENE_TOLERANZ_MM and in_fase(p)))

    # Rampen der Rechtecke mit Scoop (Block 140): ein Text oder Code darauf wird nicht gebaut, rot wie im Fach
    from . import form_scoop as fs
    rampen = fs.rampen(einsatz, [s.form for s in stufen_liste if s.form is not None])
    for x in beschriftungen:
        c = np.array([x.mitte], dtype=float)
        x.ebene_mm, x.grund, x.kante = None, None, False
        if wandabstand(c, *masse) <= 0:
            x.grund = "ausserhalb"
        elif in_mulde(c):
            x.grund = "mulde"
        elif rampen and fs.auf_fremder_rampe(x.umriss(LABEL_RAND_MM) if einsatz.label_separat else x.umriss(),
                                             rampen):
            x.grund = "fach_scoop"                  # bei „Label separat“ samt Rand der Label-Tasche
        if x.grund is not None:
            x.auf_ebene = tuple(False for _ in x.zeichen)
            continue
        ebene = float(boden_tiefe(c, liste, stufen_liste)[0])
        x.ebene_mm = ebene
        if getattr(x.objekt, "als_ganzes", False):          # Code: die ganze Fläche samt Ruhezone prüfen
            x.kante = not auf_der_ebene(_flaechenproben(x.umriss()), ebene)
            x.auf_ebene = tuple(True for _ in x.zeichen)
            continue
        x.auf_ebene = tuple(auf_der_ebene(np.vstack([k.punkte(_PROBE_MM) for k in z]), ebene) for z in x.zeichen)


def _ebenen_im_fach(einsatz: Einsatz, liste: list[Tasche], beschriftungen: list[BeschriftungImBin]) -> None:
    """Ebenen im Bin mit Fächern (Block 136): der Fachboden, wenn der Rahmen ganz in einem Fach liegt
    (`faecher_elemente.lage_pruefen`), sonst keine Ebene mit dem Grund. Zeichen auf einer gebauten Form liegen nicht
    auf der Ebene und fallen weg (beim Code: Kante)."""
    from . import faecher_elemente as fe
    oben = oberkante_mm(einsatz, liste)
    ebene = fe.fachboden_tiefe(einsatz, oben)
    from . import form_scoop as fs
    gebaute = [f for f in _formen_im_fach(einsatz, liste) if f.gebaut]
    faecher, rampen = fe.flaechen(einsatz), fe.scoop_rampen(einsatz) + fs.rampen(einsatz, gebaute)
    formen = [f.umriss() for f in gebaute]

    def auf_form(p: np.ndarray) -> bool:
        return any(np.any(_abstaende(p, u, 1.0) > -_BERUEHRT_MM) for u in formen)

    for x in beschriftungen:
        x.ebene_mm, x.grund, x.kante = None, None, False
        _fach, grund = fe.lage_pruefen(einsatz, x.mitte, x.umriss(), False, faecher, rampen)
        if grund is not None:
            x.grund = grund
            x.auf_ebene = tuple(False for _ in x.zeichen)
            continue
        x.ebene_mm = ebene
        if getattr(x.objekt, "als_ganzes", False):
            x.kante = auf_form(_flaechenproben(x.umriss()))
            x.auf_ebene = tuple(True for _ in x.zeichen)
            continue
        x.auf_ebene = tuple(not auf_form(np.vstack([k.punkte(_PROBE_MM) for k in z])) for z in x.zeichen)


def _flaechenproben(umriss: np.ndarray, raster_mm: float = 1.0) -> np.ndarray:
    """Punkte auf dem Rand (alle _PROBE_MM) und im Inneren (Raster) eines Vierecks aus `BeschriftungImBin.umriss`."""
    a, b, _c, d = umriss
    u, v = b - a, d - a
    nu = max(int(math.ceil(np.linalg.norm(u) / raster_mm)), 1)
    nv = max(int(math.ceil(np.linalg.norm(v) / raster_mm)), 1)
    s, t = np.meshgrid(np.linspace(0.0, 1.0, nu + 1), np.linspace(0.0, 1.0, nv + 1))
    innen = a + np.outer(s.ravel(), u) + np.outer(t.ravel(), v)
    rand = [np.linspace(umriss[i], umriss[(i + 1) % 4], max(int(np.linalg.norm(umriss[(i + 1) % 4] - umriss[i])
                                                                 / _PROBE_MM), 1) + 1) for i in range(4)]
    return np.vstack([innen, *rand])


def beschriftungen_aufloesen(einsatz: Einsatz, liste: list[Tasche], stufen_liste: list[Stufe] | None = None,
                             mulden_liste: list[Mulde] | None = None, ebenen: bool = True) -> list[BeschriftungImBin]:
    """Alle Beschriftungen in Koordinaten des Bins; mit `ebenen` auch Ebene und Zeichen auf der Ebene."""
    ergebnis = _beschriftungen_roh(einsatz, liste)
    if ebenen:
        ebenen_bestimmen(einsatz, liste, ergebnis, stufen_liste, mulden_liste)
    return ergebnis


def beschriftungen(einsatz: Einsatz, bibliothek) -> list[BeschriftungImBin]:
    """Alle Beschriftungen mit Ebene; Beschriftungen an fehlenden Werkzeugen fallen weg."""
    return beschriftungen_aufloesen(einsatz, taschen(einsatz, bibliothek)[0])


def schrift_hoehe(einsatz: Einsatz) -> float:
    """Höhe der erhabenen Schrift, auf 0,2 bis 2 mm begrenzt (S27)."""
    return min(max(einsatz.schrift_hoehe_mm, SCHRIFT_HOEHE_MIN_MM), SCHRIFT_HOEHE_MAX_MM)


def schrift_tiefe_begrenzt(z_ebene: float, tiefe_mm: float, einsatz: Einsatz | None = None,
                           umriss: np.ndarray | None = None) -> float:
    """Tiefe einer Vertiefung auf der Ebene in der Höhe `z_ebene` (über der Unterseite), höchstens so, dass über dem
    Fuß REST_UNTER_SCHRIFT_MM bleiben. Im Bin mit Fächern (Block 136) bleiben unter der Schrift im Fachboden
    `gridmass.BODEN_UNTER_MAGNET_MM`, über einem Magnet- oder Schraubloch unter `umriss` gemessen ab dessen
    Oberkante (`faecher_elemente.untergrenze_z`)."""
    if einsatz is not None and einsatz.faecher is not None:
        from . import faecher_elemente as fe
        return max(min(tiefe_mm, z_ebene - fe.untergrenze_z(einsatz, umriss)), 0.0)
    fuss = gm.FUSS_HOEHE_MM if einsatz is None else fuss_mm(einsatz)
    return max(min(tiefe_mm, z_ebene - fuss - REST_UNTER_SCHRIFT_MM), 0.0)


def _hat_beschriftung(einsatz: Einsatz, liste: list[Tasche]) -> bool:
    return bool(einsatz.beschriftungen) or any(t.platzierung.beschriftungen for t in liste)


def erhebung_mm(einsatz: Einsatz, liste: list[Tasche], schilder: list[BeschriftungImBin] | None = None) -> float:
    """So weit ragt erhabene Schrift über die Oberkante (Block 70); 0 ohne erhabene Schrift. Zählt nur Zeichen auf
    ihrer Ebene, auch auf einem Sockel knapp unter der Oberkante."""
    if einsatz.label_separat:
        # Label separat (S101): Schrift steht um die Schrifttiefe über der Platte, die bündig in ihrer Tasche liegt
        if not _hat_beschriftung(einsatz, liste):
            return 0.0
        if schilder is None:
            schilder = beschriftungen_aufloesen(einsatz, liste)
        h = label_schrift_mm(einsatz)
        return max([h - x.ebene_mm for x in schilder if x.ebene_mm is not None] + [0.0])
    if not einsatz.erhaben or not _hat_beschriftung(einsatz, liste):
        return 0.0
    if schilder is None:
        schilder = beschriftungen_aufloesen(einsatz, liste)
    h = schrift_hoehe(einsatz)
    return max([h - x.ebene_mm for x in schilder if x.ebene_mm is not None and any(x.auf_ebene)] + [0.0])


def _schrift_pruefen(einsatz: Einsatz, liste: list[Tasche], schilder: list[BeschriftungImBin],
                     stufen_liste: list[Stufe], mulden_liste: list[Mulde]) -> list[Befund]:
    """Begrenzte Tiefe der Schrift (Block 70, gelb): Unter einer Vertiefung bleiben über dem Fuß mindestens
    REST_UNTER_SCHRIFT_MM. Statt still zu kappen, nennt ein Befund die wirksame Tiefe."""
    if einsatz.erhaben or einsatz.label_separat or not schilder:
        return []
    oben = oberkante_mm(einsatz, liste)
    befunde = []
    for x in schilder:
        if x.ebene_mm is None:
            continue
        if einsatz.farbschicht_vorhanden and not x.oberflaeche and bool(
                farbig_an(einsatz, [x.mitte], liste, stufen_liste, mulden_liste)[0]):
            continue                        # im farbigen Boden ausgespart: Tiefe der Farbschicht
        tiefe = schrift_tiefe_begrenzt(oben - x.ebene_mm, einsatz.schrift_tiefe_mm, einsatz, x.umriss())
        if tiefe < einsatz.schrift_tiefe_mm - _TOLERANZ_MM:
            wer = beschriftung_name(x)
            if einsatz.faecher is not None:     # Block 136: „nicht tiefer, Boden zu dünn“ mit dem nötigen Boden
                from . import faecher_elemente as fe
                boden = sprache.zahl(fe.boden_noetig_mm(einsatz, einsatz.schrift_tiefe_mm, umriss=x.umriss()), 1)
                if tiefe <= 0.01:               # über einem Loch oder zu dünner Boden: gar nicht vertieft
                    text = tx("befunde.faecher_elemente.schrift_kein_platz", wer=wer, boden=boden)
                else:                           # unter 0,1 mm mit zwei Stellen, nie „0,0 mm tief“
                    wert = (sprache.zahl(fe.abgerundet(tiefe), 1) if tiefe >= 0.1 - 1e-9 else
                            sprache.zahl(math.floor(tiefe * 100 + 1e-6) / 100, 2))
                    text = tx("befunde.faecher_elemente.schrift_boden", wer=wer, tiefe=wert, boden=boden)
                befunde.append(Befund("schrift_tiefe", text, (), einsatz.schrift_tiefe_mm - tiefe,
                                      beschriftung_id=x.id))
                continue
            text = (tx("befunde.schrift.tiefe_mm_begrenzt_darunter", wer=wer, tiefe=sprache.zahl(tiefe, 1),
                       rest_unter_schrift=sprache.zahl(REST_UNTER_SCHRIFT_MM, 3, kuerzen=True)) if tiefe > 0.01 else
                    tx("befunde.schrift.kein_platz_vertiefung_fuss", wer=wer))
            befunde.append(Befund("schrift_tiefe", text, () if x.frei else (x.platzierung_id,),
                                  einsatz.schrift_tiefe_mm - tiefe, beschriftung_id=x.id))
    return befunde


def schriften_fehlend(schilder: list[BeschriftungImBin]) -> list[Befund]:
    """Texte mit einer Systemschrift, die hier nicht installiert ist (Block 105): ein Hinweis je Text. Gesetzt wird
    mit Atkinson Hyperlegible Bold, der Name bleibt im Einsatz."""
    from . import schrift
    befunde = []
    for x in schilder:
        name = getattr(x.objekt, "schriftart", "")
        if name and not schrift.vorhanden(name, getattr(x.objekt, "schriftdatei", "")):
            befunde.append(Befund("schrift_fehlt", tx("befunde.schrift.schrift_nicht_installiert_gesetzt",
                                                      beschriftung_name=beschriftung_name(x), name=name, schrift_name=schrift.SCHRIFT_NAME), () if x.frei else (x.platzierung_id,),
                                  beschriftung_id=x.id))
    return befunde


def werkzeug_bei(einsatz: Einsatz, bibliothek, punkt, liste: list[Tasche] | None = None,
                 neben_mm: float = TEXT_NEBEN_MM) -> Platzierung | None:
    """Werkzeug, in dessen Tasche der Punkt liegt, sonst das nächste, dessen Tasche höchstens `neben_mm` entfernt ist
    (S27c: „in oder neben einer Tasche“)."""
    if liste is None:
        liste = taschen(einsatz, bibliothek)[0]
    p = werkzeug_unter_linie(einsatz, bibliothek, punkt, punkt, liste)
    if p is not None:
        return p
    q = np.array([punkt], dtype=float)
    bester, abstand = None, neben_mm + _TOLERANZ_MM
    for t in liste:
        d = -float(_abstaende(q, t.punkte, neben_mm + t.rest_offset_mm + 1.0)[0]) - t.rest_offset_mm
        if d <= abstand:
            bester, abstand = t.platzierung, d
    return bester


def beschriftung_suchen(einsatz: Einsatz, id: str):
    """Beschriftung nach id und das Werkzeug, an dem sie hängt (None: frei)."""
    for b in einsatz.beschriftungen:
        if b.id == id:
            return b, None
    for p in einsatz.werkzeuge:
        for b in p.beschriftungen:
            if b.id == id:
                return b, p
    raise KeyError(id)


def _beschriftung_ablegen(einsatz: Einsatz, bibliothek, objekt, mitte, drehung_grad: float,
                          p: Platzierung | None) -> None:
    """Lage in Koordinaten des Bins setzen (am Werkzeug in dessen Rahmen) und die Beschriftung einhängen."""
    m = np.asarray(mitte, dtype=float)
    drehung = float(drehung_grad) % 360
    if p is not None:
        m = _tasche_zu(einsatz, bibliothek, p).nach_werkzeug(m)
        drehung = _drehung_nach_werkzeug(p, drehung)
    objekt.x_mm, objekt.y_mm = round(float(m[0]), 4), round(float(m[1]), 4)
    objekt.drehung_grad = round(drehung, 4) % 360
    (einsatz.beschriftungen if p is None else p.beschriftungen).append(objekt)


def code_kante_auto(inhalt: str, mindestmodul_mm: float = MINDESTMODUL_MM) -> float:
    """Kleinste Kante in ganzen mm (ohne Ruhezone), bei der das Modul mindestens `mindestmodul_mm` misst; begrenzt auf
    CODE_KANTE_MIN_MM bis CODE_KANTE_MAX_MM (Block 94). Reicht auch das Maximum nicht, bleibt es dabei: `code_stand`
    meldet dann „zu klein“ mit den Auswegen."""
    from . import datamatrix as dm
    mindest = min(max(float(mindestmodul_mm), MINDESTMODUL_MIN_MM), MINDESTMODUL_MAX_MM)
    noetig = float(math.ceil(dm.groesse(inhalt) * mindest - 1e-9))
    return min(max(noetig, CODE_KANTE_MIN_MM), CODE_KANTE_MAX_MM)


def codes_kante_anpassen(einsatz: Einsatz, bibliothek, mindestmodul_mm: float = MINDESTMODUL_MM) -> bool:
    """Kante aller Codes mit `kante_auto` neu bestimmen (Inhalt, Werkzeugdaten, Mindestmodul). True, wenn sich etwas
    änderte. Ändert den Einsatz."""
    geaendert = False
    for x in beschriftungen(einsatz, bibliothek):
        o = x.objekt
        if o.art != BESCHRIFTUNG_CODE or not o.kante_auto:
            continue
        kante = code_kante_auto(o.inhalt(x.eintrag), mindestmodul_mm)
        if abs(kante - o.kante_mm) > 1e-9:
            o.kante_mm, geaendert = kante, True
    return geaendert


def code_anlegen(einsatz: Einsatz, bibliothek, mitte, felder=CODE_FELDER_STANDARD, kante_mm: float | None = None,
                 drehung_grad: float = 0.0, mindestmodul_mm: float = MINDESTMODUL_MM) -> tuple[DataMatrix, Platzierung]:
    """Data-Matrix-Code mit Mitte und Drehung in Koordinaten des Bins anlegen, verankert am Werkzeug, in oder neben
    dessen Tasche er liegt. Ohne Werkzeug dort ValueError: der Code trägt dessen Daten. Ändert den Einsatz.

    „Neben“ heißt hier: der Rand des Codes (mit Ruhezone, höchstens ein Zehntel der Kante) liegt höchstens
    TEXT_NEBEN_MM neben der Tasche; die Mitte darf entsprechend weiter weg sein als bei einem Text.

    Ohne `kante_mm` wählt der Code seine Kante selbst (`kante_auto`, Block 94)."""
    kante = CODE_KANTE_MM if kante_mm is None else min(max(float(kante_mm), CODE_KANTE_MIN_MM), CODE_KANTE_MAX_MM)
    if einsatz.faecher is not None:
        # Bin mit Fächern (Block 136): ohne Werkzeug, der Code trägt den Namen des Einsatzes (`EinsatzDaten`)
        if tuple(felder) == CODE_FELDER_STANDARD:
            felder = CODE_FELDER_FACH
        objekt = DataMatrix(tuple(felder), kante_mm=round(kante, 4), kante_auto=kante_mm is None)
        if objekt.kante_auto:
            objekt.kante_mm = code_kante_auto(objekt.inhalt(EinsatzDaten.von(einsatz)), mindestmodul_mm)
        _beschriftung_ablegen(einsatz, bibliothek, objekt, mitte, drehung_grad, None)
        return objekt, None
    p = werkzeug_bei(einsatz, bibliothek, mitte, neben_mm=TEXT_NEBEN_MM + 0.6 * kante)
    if p is None:
        raise ValueError(tx("befunde.code.code_neben_tasche_setzen"))
    objekt = DataMatrix(tuple(felder), kante_mm=round(kante, 4), kante_auto=kante_mm is None)
    if objekt.kante_auto:
        objekt.kante_mm = code_kante_auto(objekt.inhalt(wirksamer_eintrag(p, bibliothek)), mindestmodul_mm)
    _beschriftung_ablegen(einsatz, bibliothek, objekt, mitte, drehung_grad, p)
    return objekt, p


def text_anlegen(einsatz: Einsatz, bibliothek, mitte, text: str | None = None, hoehe_mm: float = TEXT_HOEHE_MM,
                 drehung_grad: float = 0.0) -> tuple[Text, Platzierung | None]:
    """Text mit Mitte und Drehung in Koordinaten des Bins anlegen. In oder neben einer Tasche hängt er an diesem
    Werkzeug, sonst liegt er frei. Ohne `text` trägt er den Namen des nächstgelegenen Werkzeugs, ohne Werkzeuge
    heißt er `text_standard()`. Ändert den Einsatz."""
    liste = taschen(einsatz, bibliothek)[0]
    p = werkzeug_bei(einsatz, bibliothek, mitte, liste)
    if text is None:
        # der Name kommt vom nächstgelegenen Werkzeug, auch weit weg; verankert wird nur innerhalb TEXT_NEBEN_MM
        n = werkzeug_bei(einsatz, bibliothek, mitte, liste, neben_mm=1e6) if liste else None
        t = next((t for t in liste if n is not None and t.platzierung.id == n.id), None)
        text = t.eintrag.name if t is not None and t.eintrag.name else text_standard()
    hoehe = min(max(float(hoehe_mm), TEXT_HOEHE_MIN_MM), TEXT_HOEHE_MAX_MM)
    objekt = Text(str(text), hoehe_mm=hoehe)
    _beschriftung_ablegen(einsatz, bibliothek, objekt, mitte, drehung_grad, p)
    return objekt, p


def beschriftung_lage_setzen(einsatz: Einsatz, bibliothek, id: str, mitte, drehung_grad: float | None = None) -> None:
    """Mitte (und Drehung) einer Beschriftung aus Koordinaten des Bins setzen; sie bleibt, wo sie hängt."""
    b, p = beschriftung_suchen(einsatz, id)
    m = np.asarray(mitte, dtype=float)
    if p is not None:
        m = _tasche_zu(einsatz, bibliothek, p).nach_werkzeug(m)
    b.x_mm, b.y_mm = round(float(m[0]), 4), round(float(m[1]), 4)
    if drehung_grad is not None:
        b.drehung_grad = (_drehung_nach_werkzeug(p, drehung_grad) if p is not None
                          else round(float(drehung_grad) % 360, 4) % 360)


def beschriftung_entfernen(einsatz: Einsatz, id: str) -> bool:
    try:
        b, p = beschriftung_suchen(einsatz, id)
    except KeyError:
        return False
    (einsatz.beschriftungen if p is None else p.beschriftungen).remove(b)
    return True


def beschriftung_name(x: BeschriftungImBin) -> str:
    """„Text „Zange 10“ an „Zange““, „Text „Fach A““ (erste Zeile, gekürzt), „Code an „Zange““."""
    if x.code:
        return tx("befunde.namen.code") if x.frei or not x.name else tx("befunde.namen.code_an", name=x.name)
    inhalt = str(getattr(x.objekt, "text", "")).split("\n")[0].strip() or tx("befunde.namen.leer")
    if len(inhalt) > 24:
        inhalt = inhalt[:23] + "…"
    wer = tx("befunde.namen.text", inhalt=inhalt)
    return wer if x.frei or not x.name else tx("befunde.namen.text_an", wer=wer, name=x.name)


def ebene_text(x: BeschriftungImBin) -> str:
    """„Oberfläche“, „Boden 12,0 mm tief“, „keine Ebene (außerhalb des Bins)“."""
    if x.ebene_mm is None:
        if x.grund == "ausserhalb":
            return tx("befunde.namen.keine_ebene_ausserhalb")
        if x.grund == "fach_scoop":
            return tx("befunde.namen.keine_ebene_scoop")
        if x.grund in FACH_GRUENDE:
            return tx("befunde.namen.keine_ebene_fach")
        return tx("befunde.namen.keine_ebene_mulde")
    if x.oberflaeche:
        return tx("befunde.namen.oberflaeche")
    return tx("befunde.namen.boden_mm_tief", ebene=sprache.zahl(x.ebene_mm, 1))


@dataclass(frozen=True)
class CodeStand:
    """Was ein Data-Matrix-Code trägt und ob er sich drucken lässt (S27d, S27e)."""

    inhalt: str
    module: int                          # Module je Seite ohne Ruhezone
    modul_mm: float
    mindestmodul_mm: float
    fehlend: tuple[str, ...]             # gewählte Felder ohne Wert (Schlüssel aus CODE_FELDER)
    ohne_werkzeug: bool
    kante_noetig_mm: float               # ganze mm, ab der das Mindestmodul erreicht ist
    weglassen: str | None                # Feld, ohne das der Code bei dieser Kante groß genug wäre

    @property
    def zu_klein(self) -> bool:
        return self.modul_mm < self.mindestmodul_mm - 1e-9

    @property
    def status(self) -> str:
        """„16 × 16 Module · 0,94 mm“."""
        return tx("befunde.code.status_module", module=self.module, modul=sprache.zahl(self.modul_mm, 2))

    def _zu_klein_werte(self) -> dict:
        werte = dict(modul=sprache.zahl(self.modul_mm, 2), mindestens=sprache.zahl(self.mindestmodul_mm, 1),
                     kante=sprache.zahl(self.kante_noetig_mm, 3, kuerzen=True))
        if self.weglassen:
            werte["feld"] = code_feld_namen()[self.weglassen]
        return werte

    @property
    def meldung(self) -> str | None:
        """Zu klein: Modul, Mindestmodul und beide Auswege, sonst None."""
        if not self.zu_klein:
            return None
        if self.weglassen:
            return tx("befunde.code.zu_klein_weglassen", **self._zu_klein_werte())
        return tx("befunde.code.zu_klein", **self._zu_klein_werte())

    def befund_text(self, wer: str) -> str:
        """Ganzer Satz für die Befundliste: „Code an „Zange“ ist zu klein (…): Code auf … vergrößern“."""
        if self.weglassen:
            return tx("befunde.code.befund_zu_klein_weglassen", wer=wer, **self._zu_klein_werte())
        return tx("befunde.code.befund_zu_klein", wer=wer, **self._zu_klein_werte())

    @property
    def fehlt_text(self) -> str | None:
        """„Hersteller fehlt“, „Hersteller und Größe fehlen“, „kein Werkzeug“; None, wenn alles da ist."""
        if self.ohne_werkzeug:
            return tx("befunde.code.kein_werkzeug")
        if not self.fehlend:
            return None
        namen = [code_feld_namen()[f] for f in self.fehlend]
        if len(namen) == 1:
            return tx("befunde.code.feld_fehlt", feld=namen[0])
        return tx("befunde.code.felder_fehlen", felder=tx("befunde.trenner").join(namen[:-1]), letztes=namen[-1])


def code_stand(objekt: DataMatrix, eintrag, mindestmodul_mm: float = MINDESTMODUL_MM) -> CodeStand:
    """Inhalt, Module und Modulgröße eines Codes am Werkzeug `eintrag` (None: frei), dazu die Auswege, wenn das Modul
    kleiner ist als `mindestmodul_mm`: die Kantenlänge, die reicht, und ein Feld, dessen Weglassen reicht."""
    from . import datamatrix as dm
    mindest = min(max(float(mindestmodul_mm), MINDESTMODUL_MIN_MM), MINDESTMODUL_MAX_MM)
    inhalt, fehlend = code_inhalt(objekt.felder, eintrag)
    n = dm.groesse(inhalt)
    kante = objekt.kante
    noetig = float(math.ceil(n * mindest - 1e-9))
    weglassen, beste = None, n
    if kante / n < mindest - 1e-9:
        daten = werkzeug_daten(eintrag)
        for f in objekt.felder:
            if not daten[f]:
                continue
            rest = code_inhalt([g for g in objekt.felder if g != f], eintrag)[0]
            if not rest:                                            # das einzige Feld wegzulassen hilft nicht
                continue
            m = dm.groesse(rest)
            if kante / m >= mindest - 1e-9 and m <= beste:        # bei Gleichstand das spätere Feld
                weglassen, beste = f, m
    return CodeStand(inhalt, n, kante / n, mindest, fehlend, eintrag is None, noetig, weglassen)


def _vierecke_ueberlappen(a: np.ndarray, b: np.ndarray) -> bool:
    """Überlappen sich zwei konvexe Vierecke (Trennachsensatz)? Berühren zählt nicht."""
    for poly in (a, b):
        for i in range(len(poly)):
            kante = poly[(i + 1) % len(poly)] - poly[i]
            achse = np.array([-kante[1], kante[0]])
            pa, pb = a @ achse, b @ achse
            if pa.max() <= pb.min() + 1e-9 or pb.max() <= pa.min() + 1e-9:
                return False
    return True


def _beschriftungen_pruefen(alle: list[BeschriftungImBin], mindestmodul_mm: float = MINDESTMODUL_MM) -> list[Befund]:
    befunde = []
    for x in alle:
        ids = () if x.frei else (x.platzierung_id,)
        wer = beschriftung_name(x)
        if x.code:
            befunde += _code_pruefen(x, alle, ids, mindestmodul_mm)
        if x.ebene_mm is None and x.grund == "fach_scoop":     # Block 136: auf der Rampe eines Scoops
            befunde.append(Befund("scoop", tx("befunde.scoop.liegt_auf", wer=wer), ids, beschriftung_id=x.id))
        elif x.ebene_mm is None:
            text = (tx("befunde.beschriftung.liegt_ausserhalb_bins", wer=wer) if x.grund == "ausserhalb" else
                    tx(f"befunde.faecher_elemente.{x.grund}", wer=wer) if x.grund in FACH_GRUENDE else
                    tx("befunde.beschriftung.liegt_griffmulde", wer=wer))
            befunde.append(Befund("beschriftung", text, ids, beschriftung_id=x.id))
        elif x.kante:
            befunde.append(Befund("beschriftung", tx("befunde.beschriftung.liegt_samt_ruhezone_kante", wer=wer), ids,
                                  beschriftung_id=x.id))
        elif x.ueber_kante:
            befunde.append(Befund("beschriftung", tx("befunde.beschriftung.liegt_kante_zeichen_fallen", wer=wer,
                                                     weg=x.weg, n=len(x.zeichen)), ids, beschriftung_id=x.id))
    return befunde


def _code_pruefen(x: BeschriftungImBin, alle: list[BeschriftungImBin], ids: tuple, mindestmodul_mm: float
                  ) -> list[Befund]:
    """Druckbarkeit (rot), fehlende Felder (gelb) und andere Beschriftungen in der Ruhezone (rot)."""
    befunde = []
    wer = beschriftung_name(x)
    stand = code_stand(x.objekt, x.eintrag, mindestmodul_mm)
    if stand.zu_klein:
        befunde.append(Befund("code_klein", stand.befund_text(wer), ids,
                              beschriftung_id=x.id))
    if stand.fehlt_text:
        befunde.append(Befund("code_feld", tx("befunde.code.fehlt", wer=wer, fehlt_text=stand.fehlt_text), ids,
                              beschriftung_id=x.id))
    eigen = x.umriss()
    for y in alle:
        if y is not x and _vierecke_ueberlappen(eigen, y.umriss()):
            befunde.append(Befund("code_ruhe", tx("befunde.code.liegt_ruhezone", beschriftung_name=beschriftung_name(y),
                                                  wer=wer), ids,
                                  beschriftung_id=x.id))
    return befunde


# Schnittlinien und Zonen (S36)
#
# Die Tasche eines Werkzeugs (Kontur mit Offset wie in der Draufsicht) wird im Rahmen des Werkzeugs durch seine
# gültigen Schnittlinien in Teile zerlegt (`zonen.zerlegen`). Eine Zone ist der Teil, der ihren Bezugspunkt enthält;
# liegen zwei Zonen im selben Teil, gilt die spätere in `Platzierung.zonen` (die zuletzt geänderte rückt ans Ende),
# die andere bleibt gespeichert, aber ohne Wirkung. Für den Körper wird ein zweites Mal zerlegt, mit einer um
# ZONE_ZUGABE_MM größeren Tasche und bis über deren Kante geführten Linien: so deckt die Zone die Tasche des Körpers sicher ab (die
# weicht im Raster um Zehntel ab), der Überstand wird mit der Tasche beschnitten (`nur_in_tasche`).
# Gespeichert bleiben die Punkte, wie sie gesetzt wurden. Für die Rechnung gilt ein Ende auf der Kante (gefangen)
# als Schnittpunkt, ein Ende innen läuft bis zur ersten Kreuzung (`zonen.linie_rechnen`, Block 96b).

@dataclass
class Zerlegung:
    """Tasche eines Werkzeugs, durch seine Schnittlinien in Teile zerlegt, im Rahmen des Werkzeugs."""

    umriss: np.ndarray                   # Tasche mit Offset wie in der Draufsicht
    gueltig: dict[str, bool]             # je Schnittlinie: durchquert sie die Tasche ganz?
    teile: list[np.ndarray]              # Anzeige, Auswahl, Export
    teile_koerper: list[np.ndarray]      # um ZONE_ZUGABE_MM größer, für den Körper

    @property
    def geteilt(self) -> bool:
        return any(self.gueltig.values())


_ZERLEGUNGEN: dict[tuple, Zerlegung] = {}
_ZERLEGUNGEN_MAX = 64


def zerlegung(t: Tasche) -> Zerlegung:
    """Teile der Tasche im Rahmen des Werkzeugs; gemerkt je Kontur, Offset und Linien (Verschieben, Drehen und
    Spiegeln rechnen nicht neu)."""
    e = t.eintrag
    linien = t.platzierung.linien
    schluessel = (hash(tuple((sg.start, sg.ende, sg.bulge) for sg in e.aussen.segmente)), round(t.rest_offset_mm, 4),
                  tuple((l.id, tuple(l.punkte)) for l in linien))
    z = _ZERLEGUNGEN.get(schluessel)
    if z is not None:
        return z
    kontur = kontur_abtasten(e.aussen)
    rest = t.rest_offset_mm
    umriss = offset_umriss(kontur, rest) if rest > 1e-6 else kontur
    # Enden auf der Kante oder innen nur für die Rechnung bis knapp über die Kante (Block 96b)
    rechen = {l.id: zg.linie_rechnen(umriss, l.punkte) for l in linien}
    gueltig = {l.id: zg.gueltig(umriss, rechen[l.id]) for l in linien}
    gute = [rechen[l.id] for l in linien if gueltig[l.id]]
    teile = zg.zerlegen(umriss, gute) if gute else [umriss]
    gross = offset_umriss(kontur, max(rest, 0.0) + ZONE_ZUGABE_MM)
    # für den Körper mit denselben Sehnen bis über die größere Tasche (`zonen.linie_koerper`, Block 101a), so entsteht
    # auch dort kein zusätzlicher Teil
    weiter = [zg.linie_koerper(umriss, gross, l.punkte) for l in linien if gueltig[l.id]]
    koerper = None
    if all(zg.gueltig(gross, l) for l in weiter):
        koerper = zg.zerlegen(gross, weiter) if gute else [gross]
    if koerper is None or len(koerper) != len(teile):
        koerper = teile                  # Linie endet zu knapp an der Tasche o. Ä.: dann die Teile der Anzeige
    z = _ZERLEGUNGEN[schluessel] = Zerlegung(umriss, gueltig, teile, koerper)
    if len(_ZERLEGUNGEN) > _ZERLEGUNGEN_MAX:
        _ZERLEGUNGEN.pop(next(iter(_ZERLEGUNGEN)))
    return z


@dataclass
class ZoneImBin:
    """Zone mit aufgelöstem Teil und Tiefe, in Koordinaten des Bins. Felder wie `FormImBin`, damit Farbe und Zahl
    der Draufsicht für beide gleich sind."""

    zone: Zone
    platzierung_id: str
    name: str
    basis_mm: float                      # Tiefe der Grundtasche
    punkt: tuple[float, float]           # Bezugspunkt im Bin
    umriss: np.ndarray | None            # Teil im Bin (Anzeige); None: kein Teil
    umriss_koerper: np.ndarray | None    # Teil für den Körper, etwas größer als die Tasche
    tiefe_gewuenscht_mm: float           # ab Oberkante, vor der Begrenzung
    tiefe_mm: float                      # ab Oberkante, wirksam
    grund: str | None = None             # ohne Wirkung: "keine_linie", "ausserhalb", "verdeckt"

    frei = False                         # wie `FormImBin.frei`: Zonen hängen immer an einem Werkzeug

    @property
    def id(self) -> str:
        return self.zone.id

    @property
    def erhoehend(self) -> bool:
        return self.zone.erhoehend

    @property
    def wirkungslos(self) -> bool:
        return self.grund is not None

    @property
    def relativ_mm(self) -> float:
        """Stufe zum Boden der Grundtasche mit Vorzeichen (wirksam)."""
        return self.tiefe_mm - self.basis_mm

    @property
    def begrenzt(self) -> bool:
        return not self.wirkungslos and abs(self.tiefe_gewuenscht_mm - self.tiefe_mm) > _TOLERANZ_MM


def _zonen_zuordnen(t: Tasche) -> list[tuple[Zone, int | None, str | None]]:
    """Zonen eines Werkzeugs mit ihrem Teil (Index in `zerlegung(t).teile`) und dem Grund, wenn sie nicht wirken."""
    p = t.platzierung
    if not p.zonen:
        return []
    z = zerlegung(t)
    ergebnis: list[list] = []
    belegt: dict[int, int] = {}
    for zone in p.zonen:
        if not z.geteilt:
            ergebnis.append([zone, None, "keine_linie"])
            continue
        teil = zg.teil_an(z.teile, (zone.x_mm, zone.y_mm))
        if teil is None:
            ergebnis.append([zone, None, "ausserhalb"])
            continue
        if teil in belegt:                       # die spätere gilt
            ergebnis[belegt[teil]][2] = "verdeckt"
        belegt[teil] = len(ergebnis)
        ergebnis.append([zone, teil, None])
    return [tuple(x) for x in ergebnis]


def _zonen_roh(einsatz: Einsatz, liste: list[Tasche]) -> list[tuple[Zone, Tasche, float]]:
    """Wirksame Zonen mit ihrer Tasche und der gewünschten Tiefe ab Oberkante (ohne Platz und Begrenzung)."""
    return [(zone, t, t.tiefe_mm + zone.relativ_mm) for t in liste for zone, _teil, grund in _zonen_zuordnen(t)
            if grund is None]


def zonen_aufloesen(einsatz: Einsatz, liste: list[Tasche]) -> list[ZoneImBin]:
    """Zonen der Taschen in `liste` (in deren aktueller Lage), Tiefe begrenzt wie bei Formen: abziehend höchstens bis
    zum Platz über dem Boden, ein Sockel höchstens bis zur Oberkante."""
    if not any(t.platzierung.zonen for t in liste):
        return []
    platz = platz_mm(einsatz, liste)
    ergebnis = []
    for t in liste:
        zuordnung = _zonen_zuordnen(t)
        if not zuordnung:
            continue
        z = zerlegung(t)
        for zone, teil, grund in zuordnung:
            punkt = t.nach_bin(np.array([zone.x_mm, zone.y_mm]))
            umriss = koerper = None
            if teil is not None:
                umriss = t.nach_bin(z.teile[teil])
                k = zg.teil_an(z.teile_koerper, (zone.x_mm, zone.y_mm))
                koerper = t.nach_bin(z.teile_koerper[k]) if k is not None else umriss
            gewuenscht = t.tiefe_mm + zone.relativ_mm
            ergebnis.append(ZoneImBin(zone, t.platzierung.id, t.eintrag.name, t.tiefe_mm,
                                      (float(punkt[0]), float(punkt[1])), umriss, koerper, gewuenscht,
                                      min(max(gewuenscht, 0.0), max(platz, 0.0)), grund))
    return ergebnis


def zonen(einsatz: Einsatz, bibliothek) -> list[ZoneImBin]:
    """Alle Zonen des Einsatzes in Koordinaten des Bins; Zonen an fehlenden Werkzeugen fallen weg."""
    return zonen_aufloesen(einsatz, taschen(einsatz, bibliothek)[0])


def teile_im_bin(t: Tasche) -> list[np.ndarray]:
    """Teile der Tasche in Koordinaten des Bins; ohne gültige Schnittlinie leer."""
    z = zerlegung(t)
    return [t.nach_bin(teil) for teil in z.teile] if z.geteilt else []


def _zonen_pruefen(liste: list[Tasche], alle: list[ZoneImBin]) -> list[Befund]:
    """Ungültige Schnittlinien, Zonen ohne Wirkung (nur mit Stufe; eine Zone mit 0 ändert ohnehin nichts) und
    begrenzte Zonen."""
    befunde = []
    for t in liste:
        if not t.platzierung.linien:
            continue
        z = zerlegung(t)
        for l in t.platzierung.linien:
            if not z.gueltig[l.id]:
                befunde.append(Befund("linie", tx("befunde.zonen.schnittlinie_durchquert_tasche_nicht",
                                                  name=t.eintrag.name), (t.platzierung.id,), linie_id=l.id))
    texte = {"keine_linie": tx("befunde.zonen.keine_gueltige_schnittlinie"),
             "ausserhalb": tx("befunde.zonen.bezugspunkt_nicht_mehr_tasche"),
             "verdeckt": tx("befunde.zonen.selben_teil_spaeter_geaenderte")}
    for zone in alle:
        wer = tx("befunde.zonen.zone", name=zone.name)
        if zone.wirkungslos:
            if zone.zone.tiefe_mm > 1e-6:
                befunde.append(Befund("zone", tx("befunde.zonen.ohne_wirkung", wer=wer, texte=texte[zone.grund]),
                                      (zone.platzierung_id,),
                                      zone_id=zone.id))
            continue
        if zone.begrenzt:
            text = (tx("befunde.zonen.sockel_reicht_oberkante_oberkante", wer=wer)
                    if zone.tiefe_gewuenscht_mm < 0 else
                    tx("befunde.zonen.tief_mm_ab_oberkante", wer=wer,
                       tiefe_gewuenscht=sprache.zahl(zone.tiefe_gewuenscht_mm, 3, kuerzen=True),
                       tiefe=sprache.zahl(zone.tiefe_mm, 3, kuerzen=True)))
            befunde.append(Befund("zone", text, (zone.platzierung_id,),
                                  abs(zone.tiefe_gewuenscht_mm - zone.tiefe_mm), zone_id=zone.id))
    return befunde


def zone_name(z: ZoneImBin) -> str:
    return tx("befunde.namen.zone", name=z.name)


def linie_suchen(einsatz: Einsatz, id: str) -> tuple[Schnittlinie, Platzierung]:
    for p in einsatz.werkzeuge:
        for l in p.linien:
            if l.id == id:
                return l, p
    raise KeyError(id)


def zone_suchen(einsatz: Einsatz, id: str) -> tuple[Zone, Platzierung]:
    for p in einsatz.werkzeuge:
        for z in p.zonen:
            if z.id == id:
                return z, p
    raise KeyError(id)


def _rund4(punkte: np.ndarray) -> list[tuple[float, float]]:
    return [(round(float(x), 4), round(float(y), 4)) for x, y in punkte]


def _linie_gueltig(umriss: np.ndarray, punkte) -> bool:
    """Teilt die Linie (Rahmen des Werkzeugs) die Tasche, mit Enden auf der Kante oder innen wie in `zerlegung`?"""
    return zg.gueltig(umriss, zg.linie_rechnen(umriss, punkte))


def linie_anlegen(einsatz: Einsatz, bibliothek, punkte) -> tuple[Schnittlinie, Platzierung] | None:
    """Schnittlinie mit Punkten in Koordinaten des Bins anlegen. Sie hängt am ersten Werkzeug, dessen Tasche sie ganz
    durchquert, sonst an einem, dessen Tasche sie berührt (dann ungültig); liegt sie über keinem, None. Ändert den
    Einsatz."""
    pts = np.asarray(punkte, dtype=float)
    if len(pts) < 2:
        return None
    liste, _ = taschen(einsatz, bibliothek)
    ziel = None
    # zuerst eine Tasche, die sie wie gezeichnet ganz durchquert, dann eine, die sie mit Enden auf der Kante oder
    # innen teilt (Block 96b): ein Ende in der Nachbartasche zieht sie nicht dorthin
    for pruefen in (zg.gueltig, _linie_gueltig):
        for t in liste:
            rahmen = t.nach_werkzeug(pts)
            if pruefen(zerlegung(t).umriss, rahmen):
                ziel = (t, rahmen)
                break
        if ziel is not None:
            break
    if ziel is None:
        for t in liste:
            rahmen = t.nach_werkzeug(pts)
            umriss = zerlegung(t).umriss
            if zg.sehnen(umriss, rahmen) or np.any(zg.abstand_innen(rahmen, umriss) > 0):
                ziel = (t, rahmen)
                break
    if ziel is None:
        return None
    t, rahmen = ziel
    l = Schnittlinie(_rund4(rahmen))
    t.platzierung.linien.append(l)
    return l, t.platzierung


def linie_punkte_setzen(einsatz: Einsatz, bibliothek, id: str, punkte) -> Platzierung:
    """Punkte einer Schnittlinie aus Koordinaten des Bins setzen. Sie bleibt an ihrem Werkzeug, solange sie dessen
    Tasche ganz durchquert oder keine andere; sonst wandert sie (mit ihrer id) an das erste Werkzeug, dessen Tasche
    sie ganz durchquert (Block 96). Liefert die Platzierung, an der sie danach hängt."""
    l, p = linie_suchen(einsatz, id)
    pts = np.asarray(punkte, dtype=float)
    liste, _ = taschen(einsatz, bibliothek)
    eigene = next((t for t in liste if t.platzierung is p), None) or _tasche_zu(einsatz, bibliothek, p)
    rahmen = eigene.nach_werkzeug(pts)
    if not _linie_gueltig(zerlegung(eigene).umriss, rahmen):
        for t in liste:
            if t.platzierung is p:
                continue
            anderer = t.nach_werkzeug(pts)
            if _linie_gueltig(zerlegung(t).umriss, anderer):
                p.linien.remove(l)
                l.punkte = _rund4(anderer)
                t.platzierung.linien.append(l)
                return t.platzierung
    l.punkte = _rund4(rahmen)
    return p


def linie_entfernen(einsatz: Einsatz, id: str) -> bool:
    try:
        l, p = linie_suchen(einsatz, id)
    except KeyError:
        return False
    p.linien.remove(l)
    return True


# Fang und Ausrichtung beim Zeichnen und Ziehen von Schnittlinien (Block 96)
#
# Fangpunkte liegen auf der sichtbaren Taschenkante (Werkzeugkontur mit Rest-Offset, wie in der Draufsicht und in
# `zerlegung`): auf dieser Kante wirkt die Schnittlinie, dort muss sie ansetzen. Gesucht werden sie an der
# Werkzeugkontur, deren Segmente die Geometrie noch kennen (Ecken, Bögen), und dann auf die Kante übertragen:
# um den Offset entlang der Normalen der anliegenden Segmente (Anfang und Ende der Rundung einer Außenecke, Bogenenden)
# und als nächster Punkt der Kante (Mitte der Rundung, Spitze einer Innenecke). Erkannte Konturen haben oft viele
# kurze Stücke: Ecken zählen erst ab FANG_KNICK_GRAD Knick, Bögen erst ab FANG_BOGEN_GRAD Öffnung.

FANG_KNICK_GRAD = 20.0           # so stark muss die Kontur abknicken, damit der Punkt als Ecke zählt
FANG_BOGEN_GRAD = 20.0           # kürzere Bögen liefern keine Fangpunkte (Bogenstücke erkannter Konturen)
FANG_BOGEN_MIN_MM = 1.0          # und Bögen, die kürzer als das sind
FANG_KANTE_MM = 0.15             # auf die Normale geschobene Punkte so nah an der Kante zählen (Raster ±0,1 mm)
FANG_DOPPELT_MM = 0.3            # näher beieinander liegende Fangpunkte werden einer
FANG_WINKEL_GRAD = 2.0           # Stück so nah an waagrecht/senkrecht rastet dort ein
AUSRICHTUNG_GRAD = 0.1           # so genau gilt ein ruhendes Stück als waagrecht/senkrecht
WAAGRECHT, SENKRECHT = "waagrecht", "senkrecht"


def _drehen(v: np.ndarray, rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


def _tangenten(sg: Segment) -> tuple[np.ndarray, np.ndarray] | None:
    """Richtung am Anfang und am Ende des Segments (Einheitsvektoren); None bei Länge null."""
    a, b = np.asarray(sg.start, dtype=float), np.asarray(sg.ende, dtype=float)
    sehne = b - a
    laenge = float(np.hypot(*sehne))
    if laenge < 1e-9:
        return None
    c = sehne / laenge
    if not sg.ist_bogen:
        return c, c
    halb = 2 * math.atan(sg.bulge)                 # halber Öffnungswinkel mit Vorzeichen
    return _drehen(c, -halb), _drehen(c, halb)


def _bogenmitte(sg: Segment) -> np.ndarray:
    a, b = np.asarray(sg.start, dtype=float), np.asarray(sg.ende, dtype=float)
    sehne = b - a
    rechts = np.array([sehne[1], -sehne[0]])       # Länge der Sehne
    return (a + b) / 2 + sg.bulge * rechts / 2


def _naechste_auf_rand(punkte: np.ndarray, rand: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Je Punkt der nächste Punkt auf dem geschlossenen Linienzug `rand` und der Abstand dorthin."""
    a = rand
    d = np.roll(rand, -1, axis=0) - a
    l2 = np.maximum((d ** 2).sum(axis=1), 1e-18)
    naechste = np.empty_like(punkte)
    abstand = np.empty(len(punkte))
    for i, p in enumerate(punkte):
        t = np.clip(((p - a) * d).sum(axis=1) / l2, 0.0, 1.0)
        q = a + d * t[:, None]
        r = np.hypot(*(q - p).T)
        k = int(np.argmin(r))
        naechste[i], abstand[i] = q[k], r[k]
    return naechste, abstand


def _kontur_fangpunkte(t: Tasche) -> np.ndarray:
    """Ecken, Bogenenden und Bogenmitten der Tasche `t` auf der sichtbaren Kante, in Koordinaten des Bins."""
    segmente = [sg for sg in t.aussen.segmente if math.dist(sg.start, sg.ende) > 1e-9]
    n = len(segmente)
    if n == 0:
        return np.zeros((0, 2))
    tangenten = [_tangenten(sg) for sg in segmente]
    kandidaten: list[tuple[np.ndarray, list[np.ndarray]]] = []      # Punkt auf der Kontur, Richtungen dort

    def bogen_zaehlt(sg: Segment) -> bool:
        winkel = 4 * math.atan(abs(sg.bulge))
        return (sg.ist_bogen and math.degrees(winkel) >= FANG_BOGEN_GRAD
                and sg.radius() * winkel >= FANG_BOGEN_MIN_MM)

    for i, sg in enumerate(segmente):
        vor = segmente[i - 1]
        ein, aus = tangenten[i - 1][1], tangenten[i][0]
        knick = math.degrees(math.acos(float(np.clip(np.dot(ein, aus), -1.0, 1.0))))
        if knick > FANG_KNICK_GRAD or bogen_zaehlt(vor) or bogen_zaehlt(sg):
            kandidaten.append((np.asarray(sg.start, dtype=float), [ein, aus]))
        if bogen_zaehlt(sg):
            mitte = _bogenmitte(sg)
            sehne = np.asarray(sg.ende, dtype=float) - np.asarray(sg.start, dtype=float)
            kandidaten.append((mitte, [sehne / float(np.hypot(*sehne))]))
    if not kandidaten:
        return np.zeros((0, 2))
    rest = t.rest_offset_mm
    kante = t.nach_bin(zerlegung(t).umriss)
    if rest <= 1e-6:
        return _naechste_auf_rand(np.array([k for k, _ in kandidaten]), kante)[0]
    ccw = zg.flaeche(t.punkte) > 0
    ergebnis = []
    for k, richtungen in kandidaten:
        normalen = [np.array([r[1], -r[0]]) if ccw else np.array([-r[1], r[0]]) for r in richtungen]   # nach außen
        punkte = [k + rest * n for n in normalen]       # Anfang und Ende der Rundung, Bogenpunkte
        if len(normalen) == 2:
            summe = normalen[0] + normalen[1]
            betrag = float(np.hypot(*summe))
            if betrag > 1e-9:
                punkte.append(k + rest * summe / betrag)                            # Mitte der Rundung (außen)
                punkte.append(k + rest * summe / (1 + float(np.dot(*normalen))))   # Spitze (innen)
        punkte = np.array(punkte)
        _, abstand = _naechste_auf_rand(punkte, kante)
        auf_kante = punkte[abstand <= FANG_KANTE_MM]
        if len(auf_kante):
            ergebnis.extend(auf_kante)
        else:                                          # Kante weicht ab (Raster): nächster Punkt der Kante
            ergebnis.extend(_naechste_auf_rand(k[None, :], kante)[0])
    # genau auf die Kante, auf der die Zerlegung rechnet: ein gefangenes Linienende liegt dann auf ihr und gilt als
    # Schnittpunkt (Block 96b); die Kante weicht im Raster bis FANG_KANTE_MM von der Normalen ab
    return _naechste_auf_rand(np.array(ergebnis).reshape(-1, 2), kante)[0]


_FANGPUNKTE: dict[tuple, np.ndarray] = {}


def linien_fangpunkte(liste: list[Tasche]) -> np.ndarray:
    """Fangpunkte aller Taschen für Schnittlinien (n × 2, Bin), ohne doppelte; gemerkt je Kontur, Lage und Offset."""
    alle = []
    for t in liste:
        p = t.platzierung
        schluessel = (hash(tuple((sg.start, sg.ende, sg.bulge) for sg in t.aussen.segmente)),
                      round(t.rest_offset_mm, 4), p.x_mm, p.y_mm, p.drehung_grad, p.gespiegelt)
        punkte = _FANGPUNKTE.get(schluessel)
        if punkte is None:
            punkte = _FANGPUNKTE[schluessel] = _kontur_fangpunkte(t)
            if len(_FANGPUNKTE) > 256:
                _FANGPUNKTE.pop(next(iter(_FANGPUNKTE)))
        alle.extend(punkte)
    ergebnis: list[np.ndarray] = []
    for q in alle:
        if all(math.dist(q, r) > FANG_DOPPELT_MM for r in ergebnis):
            ergebnis.append(np.asarray(q, dtype=float))
    return np.array(ergebnis).reshape(-1, 2)


def punkt_fangen(punkt, fangpunkte: np.ndarray, fang_mm: float, frei: bool = False
                 ) -> tuple[tuple[float, float], tuple[float, float] | None]:
    """Punkt zum nächsten Fangpunkt im Umkreis `fang_mm` ziehen (nicht mit `frei`). Liefert den Punkt und den
    getroffenen Fangpunkt (None: nicht gefangen)."""
    x, y = float(punkt[0]), float(punkt[1])
    if frei or len(fangpunkte) == 0:
        return (x, y), None
    d = np.hypot(fangpunkte[:, 0] - x, fangpunkte[:, 1] - y)
    k = int(np.argmin(d))
    if d[k] > fang_mm:
        return (x, y), None
    f = (float(fangpunkte[k, 0]), float(fangpunkte[k, 1]))
    return f, f


def ausrichtung(a, b, toleranz_grad: float = AUSRICHTUNG_GRAD) -> str | None:
    """WAAGRECHT oder SENKRECHT, wenn das Stück a–b (Bin) so genau parallel zu einer Bin-Kante liegt, sonst None."""
    dx, dy = float(b[0]) - float(a[0]), float(b[1]) - float(a[1])
    if math.hypot(dx, dy) < 1e-9:
        return None
    grad = math.degrees(math.atan2(abs(dy), abs(dx)))        # 0 … 90
    if grad <= toleranz_grad:
        return WAAGRECHT
    if grad >= 90 - toleranz_grad:
        return SENKRECHT
    return None


def richtung_rasten(fest, ziel, frei: bool = False, toleranz_grad: float = FANG_WINKEL_GRAD
                    ) -> tuple[tuple[float, float], str | None]:
    """Ende `ziel` eines Stücks von `fest` aus auf waagrecht oder senkrecht ziehen, wenn es höchstens
    `toleranz_grad` davon abweicht (nicht mit `frei`). Liefert das Ende und die Ausrichtung danach."""
    x, y = float(ziel[0]), float(ziel[1])
    art = None if frei else ausrichtung(fest, (x, y), toleranz_grad)
    if art == WAAGRECHT:
        y = float(fest[1])
    elif art == SENKRECHT:
        x = float(fest[0])
    return (x, y), ausrichtung(fest, (x, y))


def linienpunkt_fangen(punkte, index: int, ziel, fangpunkte: np.ndarray, fang_mm: float, frei: bool = False
                       ) -> tuple[tuple[float, float], tuple[float, float] | None]:
    """Punkt `index` der Linie `punkte` (Bin) nach `ziel` setzen: zuerst auf einen Fangpunkt (Vorrang, die Ecke ist
    das genauere Ziel), sonst je Nachbar auf waagrecht/senkrecht, x und y getrennt (so kann der Punkt zugleich
    waagrecht zum einen und senkrecht zum anderen Nachbarn liegen). Liefert den Punkt und den Fangpunkt."""
    p, treffer = punkt_fangen(ziel, fangpunkte, fang_mm, frei)
    if treffer is not None or frei:
        return p, treffer
    x, y = p
    bester_x = bester_y = None                       # (Abweichung in Grad, Wert)
    for k in (index - 1, index + 1):
        if not 0 <= k < len(punkte):
            continue
        n = punkte[k]
        dx, dy = x - float(n[0]), y - float(n[1])
        if math.hypot(dx, dy) < 1e-9:
            continue
        grad = math.degrees(math.atan2(abs(dy), abs(dx)))
        if grad <= FANG_WINKEL_GRAD and (bester_y is None or grad < bester_y[0]):
            bester_y = (grad, float(n[1]))
        elif grad >= 90 - FANG_WINKEL_GRAD and (bester_x is None or 90 - grad < bester_x[0]):
            bester_x = (90 - grad, float(n[0]))
    return (bester_x[1] if bester_x else x, bester_y[1] if bester_y else y), None


def linie_versatz_fangen(punkte, versatz, fangpunkte: np.ndarray, fang_mm: float, frei: bool = False,
                         achse: str | None = None) -> tuple[tuple[float, float], tuple[float, float] | None]:
    """Versatz für das Ziehen der ganzen Linie `punkte` (Bin). Ohne `frei` wird er so angepasst, dass die Linie
    durch den nächsten Fangpunkt läuft, der höchstens `fang_mm` von ihr entfernt ist (es zählt der ganze Linienzug,
    nicht nur seine Punkte: die liegen bei einer gültigen Linie außerhalb der Tasche). `achse` „x“ oder „y“: nur in
    dieser Richtung verschieben, auch beim Fangen. Liefert den Versatz und den Fangpunkt."""
    vx, vy = float(versatz[0]), float(versatz[1])
    if achse == "x":
        vy = 0.0
    elif achse == "y":
        vx = 0.0
    pts = np.asarray(punkte, dtype=float)
    if frei or len(fangpunkte) == 0 or len(pts) < 2:
        return (vx, vy), None
    a = pts[:-1] + (vx, vy)
    d = pts[1:] - pts[:-1]
    beste = None                                     # (Weg, Korrektur, Fangpunkt)
    for f in fangpunkte:
        if achse is None:
            l2 = np.maximum((d ** 2).sum(axis=1), 1e-18)
            t = np.clip(((f - a) * d).sum(axis=1) / l2, 0.0, 1.0)
            q = a + d * t[:, None]
            r = np.hypot(*(f - q).T)
            k = int(np.argmin(r))
            kandidat = (float(r[k]), f - q[k])
        else:
            e = np.array([1.0, 0.0]) if achse == "x" else np.array([0.0, 1.0])
            kandidat = None
            for ak, dk in zip(a, d):
                # f − s·e liegt auf dem Stück: ak + u·dk = f − s·e
                nenner = dk[0] * e[1] - dk[1] * e[0]
                if abs(nenner) < 1e-12:
                    continue
                w = f - ak
                u = (w[0] * e[1] - w[1] * e[0]) / nenner
                if not -1e-9 <= u <= 1 + 1e-9:
                    continue
                s = (dk[0] * w[1] - dk[1] * w[0]) / nenner
                if kandidat is None or abs(s) < kandidat[0]:
                    kandidat = (abs(s), s * e)
            if kandidat is None:
                continue
        if kandidat[0] <= fang_mm and (beste is None or kandidat[0] < beste[0]):
            beste = (kandidat[0], kandidat[1], (float(f[0]), float(f[1])))
    if beste is None:
        return (vx, vy), None
    return (vx + float(beste[1][0]), vy + float(beste[1][1])), beste[2]


def zone_anlegen(einsatz: Einsatz, bibliothek, platzierung_id: str, punkt) -> tuple[Zone, bool] | None:
    """Teil der Tasche unter `punkt` (Bin) als Zone wählen. Hat der Teil schon eine wirksame Zone, kommt sie zurück
    (False), sonst eine neue mit Stufe 0 und dem innersten Punkt des Teils als Bezugspunkt (True). None: kein Teil
    (keine gültige Schnittlinie, oder der Punkt liegt auf einer Linie oder außerhalb). Ändert den Einsatz."""
    p = einsatz.platzierung(platzierung_id)
    t = _tasche_zu(einsatz, bibliothek, p)
    z = zerlegung(t)
    if not z.geteilt:
        return None
    teil = zg.teil_an(z.teile, t.nach_werkzeug(np.asarray(punkt, dtype=float)))
    if teil is None:
        return None
    for zone, i, grund in reversed(_zonen_zuordnen(t)):
        if i == teil and grund is None:
            return zone, False
    x, y = zg.innerster_punkt(z.teile[teil])
    zone = Zone(round(x, 4), round(y, 4))
    p.zonen.append(zone)
    return zone, True


def zone_setzen(einsatz: Einsatz, id: str, feld: str, wert) -> None:
    """Wirkung (`erhoehend`) oder Stufe (`tiefe_mm`, Betrag) setzen. Die Zone rückt ans Ende der Liste und gewinnt so,
    wenn sie sich später einen Teil mit einer anderen teilen muss."""
    zone, p = zone_suchen(einsatz, id)
    if getattr(zone, feld) == wert:
        return
    setattr(zone, feld, wert)
    p.zonen.remove(zone)
    p.zonen.append(zone)


def zone_entfernen(einsatz: Einsatz, id: str) -> bool:
    try:
        zone, p = zone_suchen(einsatz, id)
    except KeyError:
        return False
    p.zonen.remove(zone)
    return True


# Geometrische Prüfungen

def _strecken(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return p, np.roll(p, -1, axis=0)


def _kreuzen(a1: np.ndarray, a2: np.ndarray, b1: np.ndarray, b2: np.ndarray) -> bool:
    """Kreuzt eine der Strecken a1[i]→a2[i] eine der Strecken b1[j]→b2[j]?"""
    def kreuz(o, u, v):  # Vorzeichen von (u − o) × (v − o), mit Rundfunk über (N, M)
        return (u[..., 0] - o[..., 0]) * (v[..., 1] - o[..., 1]) - (u[..., 1] - o[..., 1]) * (v[..., 0] - o[..., 0])

    A1, A2 = a1[:, None], a2[:, None]
    B1, B2 = b1[None], b2[None]
    d1 = kreuz(B1, B2, A1)
    d2 = kreuz(B1, B2, A2)
    d3 = kreuz(A1, A2, B1)
    d4 = kreuz(A1, A2, B2)
    return bool(np.any((d1 * d2 < 0) & (d3 * d4 < 0)))


def _innen(punkt: np.ndarray, polygon: np.ndarray) -> bool:
    kontur = polygon.astype(np.float32).reshape(-1, 1, 2)
    return cv2.pointPolygonTest(kontur, (float(punkt[0]), float(punkt[1])), False) > 0


def _abstaende(p: np.ndarray, q: np.ndarray, grenze: float) -> np.ndarray:
    """Abstand jedes Punkts von p zum Rand von q, positiv innerhalb von q (OpenCV, je Punkt in C).

    Punkte weiter als `grenze` vom Rahmen von q bekommen nur eine untere Schranke (−Abstand zum Rahmen):
    sie liegen sicher außerhalb, und ihr genauer Abstand interessiert nicht.
    """
    mini, maxi = q.min(axis=0), q.max(axis=0)
    zum_rahmen = np.linalg.norm(np.maximum(np.maximum(mini - p, p - maxi), 0.0), axis=1)
    werte = -zum_rahmen
    kontur = q.astype(np.float32).reshape(-1, 1, 2)
    for i in np.flatnonzero(zum_rahmen <= grenze):
        werte[i] = cv2.pointPolygonTest(kontur, (float(p[i, 0]), float(p[i, 1])), True)
    return werte


def _kandidaten(p: np.ndarray, d: np.ndarray) -> np.ndarray:
    """Strecken von p, die den Rand des anderen Polygons überhaupt erreichen können: Kreuzt die Strecke a→b
    den Rand, gilt |d(a)| + |d(b)| ≤ |ab| (Dreiecksungleichung)."""
    a, b = _strecken(p)
    laenge = np.linalg.norm(b - a, axis=1)
    return np.flatnonzero(np.abs(d) + np.abs(np.roll(d, -1)) <= laenge + 1e-3)


def randabstand(p: np.ndarray, q: np.ndarray, grenze: float = math.inf) -> float:
    """Kleinster Abstand zwischen den Rändern zweier Polygone; 0, wenn sie sich überlappen oder enthalten.

    Mit `grenze` werden Abstände darüber nur als `grenze` gemeldet; ferne Teile der Konturen kosten dann nichts.
    Rechnet je Punkt in OpenCV statt aller Paare auf einmal: Konturen mit einigen tausend Punkten bleiben
    im Bereich von Millisekunden (vorher Sekunden und Hunderte MB).
    """
    dp = _abstaende(p, q, grenze)
    if np.any(dp > -_BERUEHRT_MM):              # innen oder auf dem Rand (etwa zwei gleich liegende Werkzeuge)
        return 0.0
    dq = _abstaende(q, p, grenze)
    if np.any(dq > -_BERUEHRT_MM):
        return 0.0
    ip, iq = _kandidaten(p, dp), _kandidaten(q, dq)
    if len(ip) and len(iq):
        a1, a2 = _strecken(p)
        b1, b2 = _strecken(q)
        for i in range(0, len(ip), 512):        # in Blöcken: Speicher bleibt klein
            teil = ip[i:i + 512]
            if _kreuzen(a1[teil], a2[teil], b1[iq], b2[iq]):
                return 0.0
    return float(min(grenze, np.abs(dp).min(), np.abs(dq).min()))


def offset_umriss(punkte: np.ndarray, offset_mm: float, raster_mm: float = 0.1) -> np.ndarray:
    """Außenumriss der Kontur, um `offset_mm` vergrößert, für die Anzeige (genau auf etwa ±`raster_mm`).

    Über Rastern und Dilatation statt Bool-Operationen auf Pfaden: Qt brauchte für eine Kontur mit
    3000 Punkten fast eine Sekunde (QPainterPath.united), dies hier Millisekunden.
    """
    mini = punkte.min(axis=0) - offset_mm - 2 * raster_mm
    groesse = np.ceil((punkte.max(axis=0) + offset_mm + 2 * raster_mm - mini) / raster_mm).astype(int) + 1
    bild = np.zeros((groesse[1], groesse[0]), np.uint8)
    teile = 16                                   # Unterpixel für fillPoly (shift 4)
    q = np.round((punkte - mini) / raster_mm * teile).astype(np.int32)
    cv2.fillPoly(bild, [q.reshape(-1, 1, 2)], 255, cv2.LINE_8, 4)
    k = int(round(offset_mm / raster_mm))
    if k > 0:
        bild = cv2.dilate(bild, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1)))
    konturen, _ = cv2.findContours(bild, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not konturen:
        return punkte.copy()
    groesste = max(konturen, key=cv2.contourArea)
    return cv2.approxPolyDP(groesste, 0.5, True).reshape(-1, 2).astype(float) * raster_mm + mini


def wandabstand(punkte: np.ndarray, breite_mm: float, tiefe_mm: float, radius_mm: float = gm.ECKRADIUS_MM,
                mitte: tuple[float, float] = (0.0, 0.0)) -> float:
    """Kleinster Abstand der Punkte zur Außenkante des Bins (abgerundetes Rechteck um `mitte`, ohne Angabe der
    Ursprung). Negativ, wenn ein Punkt außerhalb liegt."""
    halb = np.array([breite_mm / 2 - radius_mm, tiefe_mm / 2 - radius_mm])
    q = np.abs(np.asarray(punkte, dtype=float) - np.asarray(mitte, dtype=float)) - halb
    aussen = np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(axis=1), 0.0) - radius_mm
    return float(-aussen.max())


def _rahmen_masse(rahmen: tuple[float, float, float, float]) -> tuple[float, float, float, tuple[float, float]]:
    """Argumente für `wandabstand` zum Umriss samt Überstand: Breite, Tiefe, Radius, Mitte."""
    x0, y0, x1, y1 = rahmen
    return x1 - x0, y1 - y0, gm.ECKRADIUS_MM, ((x0 + x1) / 2, (y0 + y1) / 2)


def _stege(liste: list[Tasche], steg: float, ids: set[str] | None = None) -> list[Befund]:
    """Steg zwischen je zwei Taschen; mit `ids` nur Paare, an denen eines dieser Werkzeuge beteiligt ist."""
    befunde = []
    for i, a in enumerate(liste):
        for b in liste[i + 1:]:
            if ids is not None and a.platzierung.id not in ids and b.platzierung.id not in ids:
                continue
            ra, rb = a.rahmen(), b.rahmen()
            # schneller Ausschluss über die Rahmen
            if ra[0] - steg > rb[2] or rb[0] - steg > ra[2] or ra[1] - steg > rb[3] or rb[1] - steg > ra[3]:
                continue
            roh = randabstand(a.punkte, b.punkte, steg + a.rest_offset_mm + b.rest_offset_mm + 1.0)
            abstand = roh - a.rest_offset_mm - b.rest_offset_mm if roh > 0 else -1.0
            if abstand < steg - _TOLERANZ_MM:
                text = (tx("befunde.taschen.ueberlappen", name=a.eintrag.name,
                           name2=b.eintrag.name) if abstand <= 0 else
                        tx("befunde.taschen.steg_zwischen_mm_mindestens", name=a.eintrag.name, name2=b.eintrag.name,
                           abstand=sprache.zahl(abstand, 1), steg=sprache.zahl(steg, 3, kuerzen=True)))
                befunde.append(Befund("steg", text, (a.platzierung.id, b.platzierung.id),
                                      max(abstand, 0.0)))
    return befunde


def _waende(liste: list[Tasche], rahmen: tuple[float, float, float, float], steg: float) -> list[Befund]:
    """Wand zwischen Tasche und Außenseite des Bins samt Überstand (`rahmen`, siehe `Einsatz.koerper_rahmen`)."""
    befunde = []
    for t in liste:
        abstand = wandabstand(t.punkte, *_rahmen_masse(rahmen)) - t.rest_offset_mm
        if abstand <= 0:
            befunde.append(Befund("ausserhalb", tx("befunde.taschen.ragt_rand_bins", name=t.eintrag.name),
                                  (t.platzierung.id,), abstand))
        elif abstand < steg - _TOLERANZ_MM:
            befunde.append(Befund("wand", tx("befunde.taschen.wand_mm_mindestens_mm", name=t.eintrag.name,
                                             abstand=sprache.zahl(abstand, 1), steg=sprache.zahl(steg, 3,
                                                                                                 kuerzen=True)), (t.platzierung.id,), abstand))
    return befunde


def _mulden_waende(liste: list[Mulde], rahmen: tuple[float, float, float, float], steg: float) -> list[Befund]:
    """Wand zwischen Griffmulde und Außenseite des Bins samt Überstand; ids: das Werkzeug, an dem sie hängt."""
    befunde = []
    for m in liste:
        abstand = wandabstand(mulde_umriss(m), *_rahmen_masse(rahmen))
        ids = () if m.platzierung_id is None else (m.platzierung_id,)
        wer = tx("befunde.namen.griffmulde", name=m.name) if m.name else tx("befunde.namen.griffmulde_ohne_name")
        if abstand <= 0:
            befunde.append(Befund("ausserhalb", tx("befunde.mulden.ragt_rand_bins", wer=wer), ids, abstand, m.id))
        elif abstand < steg - _TOLERANZ_MM:
            befunde.append(Befund("wand", tx("befunde.mulden.wand_mm_mindestens_mm", wer=wer,
                                             abstand=sprache.zahl(abstand, 1), steg=sprache.zahl(steg, 3,
                                                                                                 kuerzen=True)), ids, abstand, m.id))
    return befunde


def lage_pruefen(einsatz: Einsatz, liste: list[Tasche], ids: set[str], wand: bool = True) -> list[Befund]:
    """Schnelle Prüfung beim Ziehen und Drehen: Steg der Werkzeuge `ids` zu allen anderen, mit `wand` auch
    Wand und Rand, ebenso für die Griffmulden an diesen Werkzeugen. `liste` enthält die Taschen in der
    vorläufigen Lage."""
    befunde = _stege(liste, einsatz.steg_mm, ids)
    if wand:
        befunde += _waende([t for t in liste if t.platzierung.id in ids], einsatz.koerper_rahmen, einsatz.steg_mm)
        if any(t.platzierung.mulden for t in liste if t.platzierung.id in ids):
            bewegt = [m for m in mulden_aufloesen(einsatz, liste) if m.platzierung_id in ids]
            befunde += _mulden_waende(bewegt, einsatz.koerper_rahmen, einsatz.steg_mm)
    return befunde


def pruefen(einsatz: Einsatz, bibliothek, druckbett: Druckbett = H2D_EINE_DUESE,
            mindestmodul_mm: float = MINDESTMODUL_MM) -> list[Befund]:
    """Alle Prüfungen vor dem Export (S21a, S22a, S25, S35, S39): Einträge, Höhe, Stege, Lage im Bin, Tiefe,
    Griffmulden, Formen, Druckbett. Griffmulden dürfen Taschen und andere Mulden schneiden (sie werden vereinigt); geprüft werden ihre
    Wand zur Außenseite und ihre Tiefe."""
    liste, befunde = taschen(einsatz, bibliothek)
    verstoesse = fc.regelverstoesse(einsatz)
    if verstoesse:
        befunde.append(Befund("faecher", tx("befunde.pruefen.faecher_verstoesse",
                                            liste=tx("befunde.trenner").join(verstoesse))))
    steg = einsatz.steg_mm
    for t in liste:
        if t.hoehe_fehlt:
            befunde.append(Befund("hoehe", tx("befunde.pruefen.hoehe_fehlt_taschentiefe_mm", name=t.eintrag.name,
                                              tiefe_ohne_hoehe=sprache.zahl(TIEFE_OHNE_HOEHE_MM, 3, kuerzen=True)),
                                  (t.platzierung.id,)))
    befunde += _stege(liste, steg)
    rahmen = einsatz.koerper_rahmen
    befunde += _waende(liste, rahmen, steg)
    if einsatz.hoehe is not None and not einsatz.flach:
        platz = einsatz.hoehe * gm.HOEHENEINHEIT_MM - gm.FUSS_HOEHE_MM - einsatz.boden_mm
        for t in liste:
            if t.tiefe_mm > platz + _TOLERANZ_MM:
                befunde.append(Befund("tiefe", tx("befunde.pruefen.tasche_mm_tief_hoehe", name=t.eintrag.name,
                                                  tiefe=sprache.zahl(t.tiefe_mm, 3, kuerzen=True), hoehe=einsatz.hoehe,
                                                  platz=sprache.zahl(platz, 3, kuerzen=True)),
                                      (t.platzierung.id,), t.tiefe_mm - platz))
    if einsatz.flach and einsatz.flach_hoehe_mm is not None:      # Block 146: Höhe in mm
        platz = einsatz.flach_hoehe_mm - einsatz.boden_mm
        for t in liste:
            if t.tiefe_mm > platz + _TOLERANZ_MM:
                befunde.append(Befund("tiefe", tx("befunde.pruefen.tasche_tief_flach", name=t.eintrag.name,
                                                  tiefe=sprache.zahl(t.tiefe_mm, 3, kuerzen=True),
                                                  hoehe=sprache.zahl(einsatz.flach_hoehe_mm, 3, kuerzen=True),
                                                  platz=sprache.zahl(platz, 3, kuerzen=True)),
                                      (t.platzierung.id,), t.tiefe_mm - platz))
    alle_mulden = mulden_aufloesen(einsatz, liste)
    gebaut = mulden_tiefen_gruende(einsatz, liste, alle_mulden)
    # dieselben Mulden ohne Begrenzung durch die Höhe (wie `hoehe_fuer_taschen`): passt die angehobene Mulde in den
    # Platz, ist die Farbschicht der Grund, nicht die Höhe
    hoch = ohne_grenze(einsatz)
    unbegrenzt = (mulden_tiefen_gruende(hoch, liste, mulden_aufloesen(hoch, liste))
                  if any(m.begrenzt for m in alle_mulden) else gebaut)
    for m, (tiefe, angehoben), (tiefe_u, angehoben_u) in zip(alle_mulden, gebaut, unbegrenzt):
        wer = tx("befunde.namen.griffmulde", name=m.name) if m.name else tx("befunde.namen.griffmulde_ohne_name")
        ids = () if m.platzierung_id is None else (m.platzierung_id,)
        farbschicht_reicht = angehoben_u and tiefe_u <= m.tiefe_mm + _TOLERANZ_MM
        if m.begrenzt and not farbschicht_reicht:
            befunde.append(Befund("mulde", tx("befunde.pruefen.tief_mm_mm_begrenzt", wer=wer,
                                              tiefe_gewuenscht=sprache.zahl(m.tiefe_gewuenscht_mm, 3, kuerzen=True),
                                              tiefe=sprache.zahl(m.tiefe_mm, 3, kuerzen=True)),
                                  ids, m.tiefe_gewuenscht_mm - m.tiefe_mm, m.id))
        if angehoben or (m.begrenzt and farbschicht_reicht):
            # Hinweis (Block 132), macht die Mulde nicht rot; ersetzt „begrenzt“, wenn die angehobene Mulde auch
            # unbegrenzt gerechnet in den Platz passt
            befunde.append(Befund("mulde_angehoben", tx("befunde.pruefen.mulde_angehoben", wer=wer,
                                                        tiefe=sprache.zahl(tiefe, 2, kuerzen=True)),
                                  ids, m.tiefe_gewuenscht_mm - tiefe, m.id))
    befunde += _mulden_waende(alle_mulden, rahmen, steg)
    alle_formen, alle_zonen = formen_aufloesen(einsatz, liste), zonen_aufloesen(einsatz, liste)
    if einsatz.faecher is not None:
        befunde += _fach_formen_pruefen(einsatz, alle_formen)
    else:
        befunde += _formen_pruefen(liste, alle_formen, rahmen, steg)
    befunde += _zonen_pruefen(liste, alle_zonen)
    schilder = []
    if einsatz.beschriftungen or any(t.platzierung.beschriftungen for t in liste):
        schilder = beschriftungen_aufloesen(einsatz, liste, stufen(einsatz, liste, alle_formen, alle_zonen),
                                            alle_mulden)
        befunde += _beschriftungen_pruefen(schilder, mindestmodul_mm)
        befunde += _schrift_pruefen(einsatz, liste, schilder, stufen(einsatz, liste, alle_formen, alle_zonen),
                                    alle_mulden)
        befunde += schriften_fehlend(schilder)
    if einsatz.faecher is not None:
        befunde += scoop_befunde(einsatz)
        befunde += wandradius_befunde(einsatz)
    befunde += form_scoop_befunde(einsatz, alle_formen)
    if einsatz.loecher is not None and einsatz.loecher.schrauben and einsatz.loecher.eingedrueckt:
        befunde.append(Befund("schrauben_aus", schrauben_aus_grund(einsatz.loecher)))     # Block 146, Hinweis
    if einsatz.loecher is not None and (einsatz.loecher.magnete or einsatz.loecher.schrauben):
        befunde += loch_rest_befunde(einsatz, liste, None if einsatz.faecher is not None else
                                     stufen(einsatz, liste, alle_formen, alle_zonen), alle_mulden,
                                     [tiefe for tiefe, _farbe in gebaut], alle_formen)
    if einsatz.boden_einlage:
        st = stufen(einsatz, liste, alle_formen, alle_zonen)
        if einsatz.zapfen:
            befunde += zapfen_befunde(zapfen_aufloesen(einsatz, liste, None, st, alle_mulden, schilder))
        befunde += einlage_boden_befunde(einsatz, liste, None, st)
        if schilder:
            befunde += einlage_schrift_befunde(einsatz, liste, schilder, st, alle_mulden)
    befunde += linie_befunde(einsatz, liste, mindestmodul_mm)
    if einsatz.label_separat and schilder:
        befunde += label_befunde(einsatz, liste, schilder, stufen(einsatz, liste, alle_formen, alle_zonen))
    b_mm, t_mm = rahmen[2] - rahmen[0], rahmen[3] - rahmen[1]
    if not druckbett.passt(b_mm, t_mm):
        befunde.append(Befund("druckbett", tx("befunde.pruefen.druckbett_zu_klein", b=sprache.zahl(b_mm, 3,
                                                                                                  kuerzen=True),
                                              t=sprache.zahl(t_mm, 3, kuerzen=True), name=_bett_anzeige(druckbett),
                                              breite=sprache.zahl(druckbett.breite_mm, 3, kuerzen=True),
                                              tiefe=sprache.zahl(druckbett.tiefe_mm, 3, kuerzen=True))))
    return befunde


def linie_befunde(einsatz: Einsatz, liste: list[Tasche], mindestmodul_mm: float = MINDESTMODUL_MM) -> list[Befund]:
    """Werkzeuglinie schmaler als das Mindestmodul des Druckers (Block 144): gelber Hinweis je Werkzeug, gedruckt wird
    trotzdem. Nur für Taschen, die ein Band bekommen."""
    mindest = min(max(float(mindestmodul_mm), MINDESTMODUL_MIN_MM), MINDESTMODUL_MAX_MM)
    befunde = []
    for t in liste:
        if linie_wirksam(einsatz, t) and t.linie_breite_mm < mindest - 1e-9:
            befunde.append(Befund("linie_breite", tx("befunde.pruefen.linie_schmal", name=t.eintrag.name,
                                                     breite=sprache.zahl(t.linie_breite_mm, 2, kuerzen=True),
                                                     mindest=sprache.zahl(mindest, 2, kuerzen=True)),
                                  (t.platzierung.id,), mindest - t.linie_breite_mm))
    return befunde


def _gruppe(liste: list[Tasche], mulden_liste: list[Mulde] = (),
            formen_liste: list[FormImBin] = (), weitere: list[np.ndarray] = ()) -> tuple[float, float, float, float]:
    """Rahmen aller Taschen (mit Offset), Griffmulden, abziehenden Formen und `weitere` Umrisse (Beschriftungen):
    x_min, y_min, x_max, y_max."""
    rahmen = [t.rahmen() for t in liste]
    umrisse = [mulde_umriss(m) for m in mulden_liste]
    umrisse += [f.umriss() for f in formen_liste if not f.erhoehend and not f.wirkungslos]
    umrisse += list(weitere)
    for u in umrisse:
        rahmen.append((*u.min(axis=0), *u.max(axis=0)))
    rahmen = np.array(rahmen)
    return rahmen[:, 0].min(), rahmen[:, 1].min(), rahmen[:, 2].max(), rahmen[:, 3].max()


def untereinander_legen(einsatz: Einsatz, bibliothek, kennungen) -> list[Platzierung]:
    """Werkzeuge neu in den Einsatz legen (S72, aus der Erfassung): jedes mit der langen Seite waagerecht, eines unter
    dem anderen in der Reihenfolge von `kennungen`, die Rahmen der Taschen um den Steg des Einsatzes auseinander und
    waagerecht mittig. Der Standard eines Eintrags (S38) gilt wie beim Ablegen. Größe und Lage im Bin setzt danach
    `groesse_anpassen`. Fehlende Einträge fallen weg. Ändert den Einsatz."""
    eintraege = getattr(bibliothek, "eintraege", bibliothek)
    neu: list[Platzierung] = []
    oben = 0.0
    for kennung in kennungen:
        eintrag = eintraege.get(kennung)
        if eintrag is None:
            continue
        p = Platzierung(kennung, 0.0, 0.0)
        x0, y0, x1, y1 = tasche_aufloesen(einsatz, p, eintrag).rahmen()
        if y1 - y0 > x1 - x0 + 1e-6:
            p.drehung_grad = 90.0
            x0, y0, x1, y1 = tasche_aufloesen(einsatz, p, eintrag).rahmen()
        p.x_mm = round(-(x0 + x1) / 2, 4)
        p.y_mm = round(oben - y1, 4)
        oben -= (y1 - y0) + einsatz.steg_mm
        try:
            standard_anwenden(p, eintrag.standard)
        except ValueError:
            pass                                     # unlesbarer Standard: ohne ablegen wie im Designer
        einsatz.werkzeuge.append(p)
        neu.append(p)
    return neu


def groesse_vorschlagen(einsatz: Einsatz, bibliothek) -> tuple[int, int, float, float]:
    """Kleinste Größe für alle Taschen, Griffmulden und abziehenden Formen mit Steg zur Wand (S21) und die
    Verschiebung, die sie mittig setzt.

    Ergebnis: Einheiten in x und y, Verschiebung dx, dy für alle Werkzeuge, freien Mulden und freien Formen. Ohne
    all das 1 × 1.
    """
    liste, _ = taschen(einsatz, bibliothek)
    alle_mulden = mulden_aufloesen(einsatz, liste)
    alle_formen = [f for f in formen_aufloesen(einsatz, liste) if not f.erhoehend and not f.wirkungslos]
    schilder = [x.umriss() for x in beschriftungen_aufloesen(einsatz, liste, ebenen=False)]
    if not liste and not alle_mulden and not alle_formen and not schilder:
        return 1, 1, 0.0, 0.0
    x0, y0, x1, y1 = _gruppe(liste, alle_mulden, alle_formen, schilder)
    steg = einsatz.steg_mm
    # Mit Überstand (S28a) ist die Fläche für die Taschen um ihn größer und nicht mehr mittig um den Bin: Die Mitte
    # der Gruppe kommt auf die Mitte dieser Fläche
    v, r, h, l = einsatz.ueberstand_tupel
    return (gm.einheiten_fuer(x1 - x0 + 2 * steg - l - r), gm.einheiten_fuer(y1 - y0 + 2 * steg - v - h),
            float(-(x0 + x1) / 2 + (r - l) / 2), float(-(y0 + y1) / 2 + (h - v) / 2))


def _hinein(a: float, b: float, rand: float) -> float:
    """Kleinste Verschiebung, die die Strecke a..b in −rand..rand bringt (mittig, wenn sie nicht passt)."""
    if b - a > 2 * rand:
        return -(a + b) / 2
    return max(-rand - a, 0.0) + min(rand - b, 0.0)


def groesse_anpassen(einsatz: Einsatz, bibliothek, mittig: bool = True) -> bool:
    """Kleinste Größe setzen und die Werkzeuge, freien Mulden und freien Formen rücken (S21, Automatik). Ändert den Einsatz, True
    bei Änderung.

    `mittig` False (Verschieben): bleibt die Größe, rücken die Werkzeuge nur so weit, dass alle mit Steg in den
    Bin passen; sonst bliebe ein einzelnes Werkzeug, das über den Rand gezogen wurde, draußen. Fehlt ein Eintrag
    in der Bibliothek, bleibt alles, wie es ist: seine Tasche ist unbekannt.
    """
    liste, befunde = taschen(einsatz, bibliothek)
    if any(b.art == "fehlt" for b in befunde):
        return False
    if einsatz.flach:                                # Block 146: Maß in mm statt Einheiten
        n, m, dx, dy = flach_mass_vorschlagen(einsatz, bibliothek)
        aktuell = tuple(einsatz.flach_mass_mm)
    else:
        n, m, dx, dy = groesse_vorschlagen(einsatz, bibliothek)
        aktuell = (einsatz.breite, einsatz.tiefe)
    if not mittig and (n, m) == aktuell and (liste or einsatz.mulden or einsatz.formen
                                                                     or einsatz.beschriftungen):
        x0, y0, x1, y1 = _gruppe(liste, mulden_aufloesen(einsatz, liste), formen_aufloesen(einsatz, liste),
                                 [x.umriss() for x in beschriftungen_aufloesen(einsatz, liste, ebenen=False)])
        steg = einsatz.steg_mm
        rx0, ry0, rx1, ry1 = einsatz.koerper_rahmen
        mx, my = (rx0 + rx1) / 2, (ry0 + ry1) / 2
        dx = _hinein(x0 - steg - mx, x1 + steg - mx, (rx1 - rx0) / 2)
        dy = _hinein(y0 - steg - my, y1 + steg - my, (ry1 - ry0) / 2)
    def stand() -> tuple:
        return (einsatz.breite, einsatz.tiefe, tuple(einsatz.flach_mass_mm),
                [(p.x_mm, p.y_mm) for p in einsatz.werkzeuge],
                [(g.x1_mm, g.y1_mm, g.x2_mm, g.y2_mm) for g in einsatz.mulden],
                [(f.x_mm, f.y_mm) for f in einsatz.formen], [(b.x_mm, b.y_mm) for b in einsatz.beschriftungen],
                list(einsatz.zapfen))

    vorher = stand()
    if einsatz.flach:
        einsatz.flach_mass_mm = (n, m)
    else:
        einsatz.breite, einsatz.tiefe = n, m
    inhalt_verschieben(einsatz, dx, dy)
    return vorher != stand()


def inhalt_verschieben(einsatz: Einsatz, dx: float, dy: float) -> None:
    """Werkzeuge, freie Mulden, Formen, Beschriftungen und Zapfen um (dx, dy) rücken (auf 0,001 mm gerundet)."""
    for p in einsatz.werkzeuge:
        if abs(dx) > 1e-6:
            p.x_mm = round(p.x_mm + dx, 3)
        if abs(dy) > 1e-6:
            p.y_mm = round(p.y_mm + dy, 3)
    for g in einsatz.mulden:
        if abs(dx) > 1e-6:
            g.x1_mm, g.x2_mm = round(g.x1_mm + dx, 3), round(g.x2_mm + dx, 3)
        if abs(dy) > 1e-6:
            g.y1_mm, g.y2_mm = round(g.y1_mm + dy, 3), round(g.y2_mm + dy, 3)
    for f in [*einsatz.formen, *einsatz.beschriftungen]:
        if abs(dx) > 1e-6:
            f.x_mm = round(f.x_mm + dx, 3)
        if abs(dy) > 1e-6:
            f.y_mm = round(f.y_mm + dy, 3)
    if abs(dx) > 1e-6 or abs(dy) > 1e-6:          # Zapfen liegen im Bin wie freie Formen (Block 131)
        einsatz.zapfen = [(round(x + dx, 3), round(y + dy, 3)) for x, y in einsatz.zapfen]


def flach_mass_vorschlagen(einsatz: Einsatz, bibliothek) -> tuple[float, float, float, float]:
    """Außenmaß eines flachen Einsatzes (S28c, Block 146) wie `groesse_vorschlagen`, aber in mm ohne Raster: Rahmen
    aller Taschen, Mulden, abziehenden Formen und Beschriftungen plus Rand je Seite (`flach_rand_mm`, mindestens der
    Steg samt Zugabe an den runden Ecken), auf ganze mm aufgerundet,
    mindestens FLACH_MIN_MM, und die Verschiebung, die die Gruppe mittig setzt. Ohne all das bleibt das Maß."""
    liste, _ = taschen(einsatz, bibliothek)
    alle_mulden = mulden_aufloesen(einsatz, liste)
    alle_formen = [f for f in formen_aufloesen(einsatz, liste) if not f.erhoehend and not f.wirkungslos]
    schilder = [x.umriss() for x in beschriftungen_aufloesen(einsatz, liste, ebenen=False)]
    if not liste and not alle_mulden and not alle_formen and not schilder:
        return float(einsatz.flach_mass_mm[0]), float(einsatz.flach_mass_mm[1]), 0.0, 0.0
    x0, y0, x1, y1 = _gruppe(liste, alle_mulden, alle_formen, schilder)
    # Rand je Seite: der Steg, an den runden Ecken des Körpers (ECKRADIUS_MM) so viel mehr, dass auch eine spitze
    # Ecke des Rahmens den Steg zur Rundung behält (sonst meldet die Prüfung eine zu dünne Wand)
    steg, r = einsatz.steg_mm, gm.ECKRADIUS_MM
    rand = max(steg, r - (r - steg) / math.sqrt(2)) if steg < r else steg
    rand = max(rand, einsatz.flach_rand_mm)          # Rand der Automatik „Kontur + Rand“ (Standard 6 mm)

    def mass(laenge: float) -> float:
        return flach_mm_aufrunden(laenge + 2 * rand)

    return mass(x1 - x0), mass(y1 - y0), float(-(x0 + x1) / 2), float(-(y0 + y1) / 2)


def flach_werte_setzen(einsatz: Einsatz, breite_mm: float | None = None, tiefe_mm: float | None = None,
                       hoehe_mm: float | None = None, hoehe_automatisch: bool = False) -> None:
    """Von Hand eingegebenes Maß und Höhe eines flachen Einsatzes übernehmen (S28c): auf ganze mm aufgerundet
    (`flach_mm_aufrunden`). None lässt den Wert, wie er ist; `hoehe_automatisch` schaltet die Höhe auf Automatik."""
    b, t = einsatz.flach_mass_mm
    if breite_mm is not None:
        b = flach_mm_aufrunden(breite_mm)
    if tiefe_mm is not None:
        t = flach_mm_aufrunden(tiefe_mm)
    einsatz.flach_mass_mm = (b, t)
    if hoehe_automatisch:
        einsatz.flach_hoehe_mm = None
    elif hoehe_mm is not None:
        einsatz.flach_hoehe_mm = flach_mm_aufrunden(hoehe_mm)


def bauart_setzen(einsatz: Einsatz, bauart: str, bibliothek=None) -> bool:
    """Bauart umschalten (S28c, Block 146). Ändert den Einsatz, True bei Änderung.

    - Nach flach: Das Maß bleibt, wie es ist: Außenmaß samt Überstand (`koerper_rahmen`) wird `flach_mass_mm`, die
      Mitte des Rahmens rückt mit allem Inhalt auf den Ursprung; eine feste Höhe in Einheiten wird zur Höhe der
      Oberkante in mm (ohne Lippe), Automatik bleibt Automatik.
    - Nach Gridfinity: auf ganze Einheiten aufgerundet (`gridmass.einheiten_fuer`, der Überstand zählt mit) und die
      feste Höhe auf 7-mm-Stufen aufgerundet, mindestens so hoch, dass Fuß, Boden und die tiefste Tasche, Form, Zone
      oder Mulde hineinpassen (`gridmass.hoehe_fuer`; Taschen nur mit `bibliothek`); der Inhalt rückt auf die Mitte
      des neuen Rahmens.

    Ein Bin mit Fächern bleibt Gridfinity: ValueError."""
    if bauart not in gm.BAUARTEN:
        raise ValueError(bauart)
    if bauart == gm.BAUART_FLACH and einsatz.faecher is not None:
        raise ValueError(tx("befunde.bauart.faecher_nur_gridfinity"))
    if bauart == einsatz.bauart:
        return False
    if bauart == gm.BAUART_FLACH:
        x0, y0, x1, y1 = einsatz.koerper_rahmen
        einsatz.flach_mass_mm = (round(x1 - x0, 3), round(y1 - y0, 3))
        einsatz.flach_hoehe_mm = (None if einsatz.hoehe is None
                                  else max(gm.FLACH_MIN_MM, einsatz.hoehe * gm.HOEHENEINHEIT_MM))
        einsatz.bauart = gm.BAUART_FLACH
        inhalt_verschieben(einsatz, -(x0 + x1) / 2, -(y0 + y1) / 2)
        return True
    b, t = einsatz.flach_mass_mm
    v, r, h, l = (float(einsatz.ueberstand.get(s, 0.0) or 0.0) for s in gm.SEITEN)
    tiefste = 0.0
    if einsatz.flach_hoehe_mm is not None:           # vor dem Umschalten: Taschentiefen ohne Fuß gemessen
        liste = taschen(einsatz, bibliothek)[0] if bibliothek is not None else []
        tiefste = _tiefste_mm(einsatz, liste)
    einsatz.bauart = gm.BAUART_GRIDFINITY
    einsatz.breite, einsatz.tiefe = gm.einheiten_fuer(b - l - r), gm.einheiten_fuer(t - v - h)
    if einsatz.flach_hoehe_mm is not None:
        einsatz.hoehe = max(1, math.ceil(einsatz.flach_hoehe_mm / gm.HOEHENEINHEIT_MM - 1e-9),
                            gm.hoehe_fuer(tiefste, einsatz.boden_mm))
    else:
        einsatz.hoehe = None
    x0, y0, x1, y1 = einsatz.koerper_rahmen
    inhalt_verschieben(einsatz, (x0 + x1) / 2, (y0 + y1) / 2)
    return True


# Rundung, wo Griffmulde und Tasche sich treffen (S25)

RUNDUNG_RASTER_MM = 0.1          # Raster der Draufsicht; der Körper rechnet feiner
_UMRISSE: dict[tuple, object] = {}
_UMRISSE_MAX = 64


@dataclass
class Umriss:
    """Gerundeter Gesamtumriss einer Tasche oder einer Gruppe aus Taschen und Mulden, die sich schneiden."""

    aussen: np.ndarray
    loecher: list[np.ndarray]
    ids: tuple[str, ...]                 # Platzierungen und Mulden der Gruppe


class _Raster:
    """Ausschnitt in mm als Bild; Masken sind uint8 mit 0 und 255."""

    def __init__(self, x0: float, y0: float, x1: float, y1: float, raster_mm: float) -> None:
        self.raster = raster_mm
        self.ursprung = np.array([math.floor(x0 / raster_mm), math.floor(y0 / raster_mm)]) * raster_mm
        self.form = (int(math.ceil((y1 - self.ursprung[1]) / raster_mm)) + 2,
                     int(math.ceil((x1 - self.ursprung[0]) / raster_mm)) + 2)

    def leer(self) -> np.ndarray:
        return np.zeros(self.form, np.uint8)

    def fuellen(self, maske: np.ndarray, punkte: np.ndarray) -> np.ndarray:
        q = np.round((np.asarray(punkte) - self.ursprung) / self.raster * 16).astype(np.int32)
        cv2.fillPoly(maske, [q.reshape(-1, 1, 2)], 255, cv2.LINE_8, 4)
        return maske

    def polygone(self, maske: np.ndarray, loecher: bool = False, genau_px: float = 0.5):
        """Konturen der Maske in mm; mit `loecher` als (außen, [löcher]) je Außenkontur."""
        modus = cv2.RETR_CCOMP if loecher else cv2.RETR_EXTERNAL
        konturen, hierarchie = cv2.findContours(maske, modus, cv2.CHAIN_APPROX_SIMPLE)

        def mm(k) -> np.ndarray:
            return cv2.approxPolyDP(k, genau_px, True).reshape(-1, 2).astype(float) * self.raster + self.ursprung

        gueltig = [i for i, k in enumerate(konturen) if len(k) >= 3 and cv2.contourArea(k) >= 4]
        if not loecher:
            return [mm(konturen[i]) for i in gueltig]
        ergebnis = []
        for i in gueltig:
            if hierarchie[0][i][3] < 0:
                innen = [mm(konturen[j]) for j in gueltig if hierarchie[0][j][3] == i]
                ergebnis.append((mm(konturen[i]), innen))
        return ergebnis


def _wachsen(maske: np.ndarray, px: float) -> np.ndarray:
    """Maske um `px` Pixel wachsen lassen (negativ: schrumpfen). Über die Distanztransformation: die Laufzeit
    hängt nicht vom Radius ab, anders als bei der Dilatation mit einer großen Kreisscheibe."""
    if abs(px) < 1e-9:
        return maske
    if px > 0:
        return cv2.compare(_abstand(maske), float(px), cv2.CMP_LE)
    return cv2.compare(cv2.distanceTransform(maske, cv2.DIST_L2, cv2.DIST_MASK_PRECISE), float(-px), cv2.CMP_GT)


def _abstand(maske: np.ndarray) -> np.ndarray:
    """Abstand jedes Pixels zur Maske in Pixeln (0 in der Maske)."""
    return cv2.distanceTransform(cv2.bitwise_not(maske), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)


def _taschenmaske(r: _Raster, t: Tasche) -> np.ndarray:
    return _wachsen(r.fuellen(r.leer(), t.punkte), t.rest_offset_mm / r.raster)


def _flaeche(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)) / 2


def _ueberlappen(a: tuple, b: tuple) -> bool:
    return not (a[0] > b[2] or b[0] > a[2] or a[1] > b[3] or b[1] > a[3])


@dataclass
class _Rundung:
    raster: _Raster
    vereinigung: np.ndarray              # Mulde mit allen Taschen und Mulden, die sie schneidet
    zusatz: np.ndarray                   # Fläche der Rundung: Material, das zusätzlich weg muss
    beteiligt: list[str]                 # ids aller geschnittenen Taschen und Mulden (Gruppen der Draufsicht)
    gegenstuecke: list[str]              # davon die, zu denen diese Mulde die Rundung rechnet


def _rundung(liste: list[Tasche], alle: list[Mulde], i: int, raster_mm: float) -> _Rundung:
    """Rundung der senkrechten Kanten zwischen Mulde `i` und den Taschen und Mulden, die sie schneidet.

    Zusatzfläche = Schließung(Vereinigung, Radius r) − Vereinigung, aber nur mit den Formen, die die Mulde
    tatsächlich schneidet, nur in Reichweite r von Mulde und Gegenstück und nur Teile, die an einer Ecke hängen
    (dort, wo sich die Ränder kreuzen). Sonst schlösse die Schließung auch Stege zwischen Taschen und schmale
    Zungen im Werkzeugumriss, die schmaler als 2 r sind. Gegenstücke sind die Taschen und die Mulden vor `i`:
    die Ecke zwischen zwei Mulden rechnet nur die spätere, sonst lägen zwei gleiche Flächen übereinander.
    Flache Mulden (ohne senkrechte Wand) und Rundung 0 ergeben keine Zusatzfläche.
    """
    m = alle[i]
    umriss = mulde_umriss(m)
    rand = 3 * m.rundung_mm + 1.0
    x0, y0 = umriss.min(axis=0) - rand
    x1, y1 = umriss.max(axis=0) + rand
    r = _Raster(x0, y0, x1, y1, raster_mm)
    fenster = (x0, y0, x1, y1)
    mulde = r.fuellen(r.leer(), umriss)
    vereinigung = mulde.copy()
    gegen = r.leer()
    beteiligt, gegenstuecke = [], []
    for t in liste:
        if not _ueberlappen(t.rahmen(), fenster):
            continue
        maske = _taschenmaske(r, t)
        if np.any(maske & mulde):
            vereinigung |= maske
            gegen |= maske
            beteiligt.append(t.platzierung.id)
            gegenstuecke.append(t.platzierung.id)
    for j, n in enumerate(alle):
        u = mulde_umriss(n)
        if j == i or not _ueberlappen((*u.min(axis=0), *u.max(axis=0)), fenster):
            continue
        maske = r.fuellen(r.leer(), u)
        if np.any(maske & mulde):
            vereinigung |= maske
            beteiligt.append(n.id)
            if j < i:
                gegen |= maske
                gegenstuecke.append(n.id)
    zusatz = r.leer()
    rp = m.rundung_mm / raster_mm
    if gegenstuecke and rp >= 1 and m.wandtiefe_mm > 0:
        zur_mulde, zum_gegen = _abstand(mulde), _abstand(gegen)
        geschlossen = _wachsen(_wachsen(vereinigung, rp), -rp)
        nah = cv2.compare(cv2.max(zur_mulde, zum_gegen), rp, cv2.CMP_LE)      # in Reichweite r von beiden
        zusatz = geschlossen & cv2.bitwise_not(vereinigung) & nah
        if np.any(zusatz):
            ecken = cv2.compare(cv2.max(zur_mulde, zum_gegen), 2.0, cv2.CMP_LE)
            _, etiketten = cv2.connectedComponents(zusatz)
            behalten = np.unique(etiketten[(ecken > 0) & (zusatz > 0)])
            zusatz = np.where(np.isin(etiketten, behalten[behalten > 0]), 255, 0).astype(np.uint8)
    return _Rundung(r, vereinigung, zusatz, beteiligt, gegenstuecke)


def steg_abtrag(liste: list[Tasche], alle: list[Mulde], raster_mm: float = 0.05,
                ueberstand_mm: float = 0.2) -> list[tuple[list[np.ndarray], list[str]]]:
    """Schmale Stege neben einer Mulde (Block 103): ein Steg zwischen zwei Taschen, die die Mulde schneidet, der
    schmaler als 2 × Rundung ist, hat keinen Platz für zwei Rundungen. Er fällt neben der Mulde auf Länge der Rundung
    ganz weg, gerade abgeschnitten wie in der Draufsicht (`_rundung` schließt ihn dort), statt halbrund zu enden.
    Je Mulde (Reihenfolge wie `alle`) die Flächen als Polygone im Bin und die ids der Taschen daran; die Flächen
    ragen `ueberstand_mm` in die Taschen, damit keine fast deckungsgleichen Wände entstehen."""
    ergebnis = []
    for m in alle:
        rp = m.rundung_mm / raster_mm
        if rp < 1 or m.wandtiefe_mm <= 0:
            ergebnis.append(([], []))
            continue
        umriss = mulde_umriss(m)
        rand = 3 * m.rundung_mm + 1.0
        x0, y0 = umriss.min(axis=0) - rand
        x1, y1 = umriss.max(axis=0) + rand
        r = _Raster(x0, y0, x1, y1, raster_mm)
        mulde = r.fuellen(r.leer(), umriss)
        masken, ids = [], []
        for t in liste:
            if not _ueberlappen(t.rahmen(), (x0, y0, x1, y1)):
                continue
            maske = _taschenmaske(r, t)
            if np.any(maske & mulde):
                masken.append(maske)
                ids.append(t.platzierung.id)
        if len(masken) < 2:
            ergebnis.append(([], []))
            continue
        alle_taschen = r.leer()
        for maske in masken:
            alle_taschen |= maske
        luecke = _wachsen(_wachsen(alle_taschen, rp), -rp) & cv2.bitwise_not(alle_taschen)
        luecke &= cv2.compare(_abstand(mulde), rp, cv2.CMP_LE)
        if not np.any(luecke):
            ergebnis.append(([], []))
            continue
        # nur Stücke, die an der Mulde und an mindestens zwei Taschen liegen (ein Steg, keine Zunge)
        _, etiketten = cv2.connectedComponents(luecke)
        nah = [cv2.compare(_abstand(x), 2.0, cv2.CMP_LE) > 0 for x in masken]
        an_mulde = cv2.compare(_abstand(mulde), 2.0, cv2.CMP_LE) > 0
        behalten = []
        for k in np.unique(etiketten[luecke > 0]):
            teil = etiketten == k
            if np.any(teil & an_mulde) and sum(bool(np.any(teil & n)) for n in nah) >= 2:
                behalten.append(k)
        steg = np.where(np.isin(etiketten, behalten), 255, 0).astype(np.uint8)
        if not np.any(steg):
            ergebnis.append(([], []))
            continue
        steg = _wachsen(steg, ueberstand_mm / raster_mm) & (steg | alle_taschen | mulde)
        ergebnis.append((r.polygone(steg), ids))
    return ergebnis


def rundungsflaechen(liste: list[Tasche], alle: list[Mulde], raster_mm: float = 0.05,
                     ueberstand_mm: float = 0.2) -> list[tuple[list[np.ndarray], list[str]]]:
    """Zusatzflächen der Rundung je Mulde (Reihenfolge wie `alle`) als Polygone in Koordinaten des Bins, für den
    Körper, mit den ids der Gegenstücke (Taschen, Mulden): tiefer als deren Wand darf die Rundung nicht reichen.
    Splitter dünner als 0,2 mm fallen weg; die Flächen ragen `ueberstand_mm` in Tasche und Mulde hinein, nie
    nach außen ins Material, damit keine fast deckungsgleichen Wände entstehen."""
    ergebnis = []
    for i in range(len(alle)):
        rd = _rundung(liste, alle, i, raster_mm)
        if not np.any(rd.zusatz):
            ergebnis.append(([], rd.gegenstuecke))
            continue
        splitter = 0.1 / raster_mm
        z = _wachsen(_wachsen(rd.zusatz, -splitter), splitter)
        z = _wachsen(z, ueberstand_mm / raster_mm) & (rd.zusatz | rd.vereinigung)
        ergebnis.append((rd.raster.polygone(z), rd.gegenstuecke))
    return ergebnis


def _offset_umriss_gemerkt(t: Tasche) -> np.ndarray:
    p = t.platzierung
    lage = np.array([p.x_mm, p.y_mm])
    relativ = t.punkte - lage
    schluessel = ("tasche", hash(relativ.round(4).tobytes()), len(relativ), round(t.rest_offset_mm, 4))
    umriss = _UMRISSE.get(schluessel)
    if umriss is None:
        if len(_UMRISSE) >= _UMRISSE_MAX:
            _UMRISSE.clear()
        umriss = _UMRISSE[schluessel] = offset_umriss(relativ, t.rest_offset_mm)
    return umriss + lage


def taschen_umriss_mit_mulden(liste: list[Tasche], alle: list[Mulde],
                              raster_mm: float = RUNDUNG_RASTER_MM) -> list[Umriss]:
    """Umrisse für die Draufsicht in Koordinaten des Bins: je Tasche ohne Mulde der Offset-Umriss, je Gruppe aus
    Taschen und Mulden, die sich schneiden, die Vereinigung samt Rundungen (wie im Körper). Eine Mulde ohne Schnitt
    steht allein. Genau auf etwa ±`raster_mm`; das Ergebnis wird je Formen und Lagen zwischengespeichert."""
    schluessel = ("umriss", raster_mm,
                  tuple((t.platzierung.id, hash(t.punkte.tobytes()), len(t.punkte), round(t.rest_offset_mm, 4))
                        for t in liste),
                  tuple((m.id, m.a, m.b, m.breite_mm, m.tiefe_mm, m.rundung_mm) for m in alle))
    gemerkt = _UMRISSE.get(schluessel)
    if gemerkt is not None:
        return gemerkt
    rundungen = [_rundung(liste, alle, i, raster_mm) for i in range(len(alle))]
    eltern: dict[str, str] = {}

    def wurzel(x: str) -> str:
        while eltern.setdefault(x, x) != x:
            x = eltern[x]
        return x

    for m, rd in zip(alle, rundungen):
        for b in rd.beteiligt:
            eltern[wurzel(b)] = wurzel(m.id)
    gruppen: dict[str, list[str]] = {}
    for t in liste:
        gruppen.setdefault(wurzel(t.platzierung.id), []).append(t.platzierung.id)
    for m in alle:
        gruppen.setdefault(wurzel(m.id), []).append(m.id)
    taschen_nach_id = {t.platzierung.id: t for t in liste}
    mulden_nach_id = {m.id: (m, rd) for m, rd in zip(alle, rundungen)}
    ergebnis = []
    for ids in gruppen.values():
        if len(ids) == 1 and ids[0] in taschen_nach_id:
            ergebnis.append(Umriss(_offset_umriss_gemerkt(taschen_nach_id[ids[0]]), [], tuple(ids)))
            continue
        flaechen = [_offset_umriss_gemerkt(taschen_nach_id[i]) for i in ids if i in taschen_nach_id]
        flaechen += [mulde_umriss(mulden_nach_id[i][0]) for i in ids if i in mulden_nach_id]
        alles = np.vstack(flaechen)
        x0, y0 = alles.min(axis=0) - 1.0
        x1, y1 = alles.max(axis=0) + 1.0
        r = _Raster(x0, y0, x1, y1, raster_mm)
        maske = r.leer()
        for f in flaechen:
            r.fuellen(maske, f)
        # Ausschnitte der Mulden direkt einsetzen (gleiches Raster): Polygone ließen an den Nahtstellen Spalte
        for i in ids:
            if i in mulden_nach_id:
                rd = mulden_nach_id[i][1]
                dx, dy = np.round((rd.raster.ursprung - r.ursprung) / raster_mm).astype(int)
                teil = rd.vereinigung | rd.zusatz
                h, w = teil.shape
                ay, ax = max(dy, 0), max(dx, 0)
                by, bx = min(dy + h, maske.shape[0]), min(dx + w, maske.shape[1])
                if by > ay and bx > ax:
                    maske[ay:by, ax:bx] |= teil[ay - dy:by - dy, ax - dx:bx - dx]
        for aussen, loecher in r.polygone(maske, loecher=True):
            loecher = [q for q in loecher if abs(_flaeche(q)) >= 1.0]       # Rasterreste an Nahtstellen
            ergebnis.append(Umriss(aussen, loecher, tuple(ids)))
    if len(_UMRISSE) >= _UMRISSE_MAX:
        _UMRISSE.clear()
    _UMRISSE[schluessel] = ergebnis
    return ergebnis


# Öffnungen in der Oberkante und ihre Fase (S24, Block 68)

OEFFNUNG_TOLERANZ_MM = 0.15      # Punkte so nah außerhalb des Rasterumrisses zählen noch zur Öffnung


@dataclass
class Oeffnung:
    """Gemeinsamer Umriss von Werkzeugtaschen, Griffmulden und abziehenden Formen auf der Oberkante, die sich
    schneiden. Die Öffnung hat keine eigene Kennung: sie wird über ihre Elemente erkannt, so übersteht ihr Wert das
    Verschieben. Die Fase steht an den Elementen (`fase_mm`, None: Standard des Einsatzes); es gilt der erste
    gesetzte Wert in der Reihenfolge Taschen, Mulden, Formen."""

    taschen: tuple[str, ...]             # ids der Platzierungen
    mulden: tuple[str, ...]
    formen: tuple[str, ...]
    umrisse: list[tuple[np.ndarray, list[np.ndarray]]]    # (außen, Löcher) in Koordinaten des Bins
    fase_mm: float
    eigen: bool                          # Wert weicht vom Standard des Einsatzes ab
    name: str

    @property
    def ids(self) -> tuple[str, ...]:
        return self.taschen + self.mulden + self.formen

    @property
    def kennung(self) -> str:
        """Erstes Element; daran merkt sich die Oberfläche die Auswahl."""
        return self.ids[0]

    def abstand(self, punkte) -> np.ndarray:
        """Vorzeichenbehafteter Abstand zum Rand, positiv in der Öffnung (Inseln zählen nicht dazu)."""
        p = np.atleast_2d(np.asarray(punkte, dtype=float))
        best = np.full(len(p), -np.inf)
        for aussen, loecher in self.umrisse:
            d = _abstaende(p, aussen, 10.0)
            for loch in loecher:
                d = np.minimum(d, -_abstaende(p, loch, 10.0))
            best = np.maximum(best, d)
        return best


def _bett_anzeige(druckbett: Druckbett) -> str:
    """Name des Druckbetts für Meldungen: Vorgaben übersetzt (`drucker.anzeigename`, dort wegen des Imports erst hier)."""
    from .drucker import anzeigename
    return anzeigename(druckbett.name)


def _oeffnung_name(taschen: list[Tasche], mulden_liste: list[Mulde], formen_liste: list[FormImBin]) -> str:
    """Name der Öffnung im Nominativ für Meldungen wie „Fase ({name}) auf … begrenzt“."""
    if taschen:
        return tx("befunde.namen.werkzeug", name=taschen[0].eintrag.name)
    if mulden_liste:
        m = mulden_liste[0]
        return tx("befunde.namen.griffmulde", name=m.name) if m.name else tx("befunde.namen.freie_griffmulde")
    return form_name(formen_liste[0]) if formen_liste else tx("befunde.namen.oeffnung")


def _flaechen_ueberlappen(a: tuple[np.ndarray, list[np.ndarray]], b: tuple[np.ndarray, list[np.ndarray]]) -> bool:
    """Zwei Flächen (außen, Löcher) überlappen oder berühren sich; liegt eine ganz in einem Loch (einer Insel) der
    anderen, nicht."""
    if randabstand(a[0], b[0], 1.0) > 0.0:
        return False
    for innen, aussen in ((a[0], b), (b[0], a)):
        for loch in aussen[1]:
            if np.all(_abstaende(innen, loch, 1.0) > _BERUEHRT_MM):
                return False
    return True


def oeffnungen(einsatz: Einsatz, liste: list[Tasche], mulden_liste: list[Mulde] | None = None,
               formen_liste: list[FormImBin] | None = None, raster_mm: float = RUNDUNG_RASTER_MM) -> list[Oeffnung]:
    """Öffnungen der Oberkante: Gruppen aus Taschen und Mulden (`taschen_umriss_mit_mulden`), dazu abziehende Formen,
    die eine Gruppe oder einander überlappen. Reihenfolge: nach der ersten Tasche, dann Mulden, dann Formen."""
    if einsatz.faecher is not None:
        return []                       # Bin mit Fächern: keine Fase, Formen im Fach sind keine Öffnungen (Block 136)
    if mulden_liste is None:
        mulden_liste = mulden_aufloesen(einsatz, liste)
    if formen_liste is None:
        formen_liste = formen_aufloesen(einsatz, liste)
    gruppen = taschen_umriss_mit_mulden(liste, mulden_liste)
    formen_ab = [f for f in formen_liste if not f.erhoehend and not f.wirkungslos and f.fach_grund is None]
    knoten: list[tuple[list[str], list[tuple[np.ndarray, list[np.ndarray]]]]] = []
    for u in gruppen:
        for ids, flaechen in knoten:
            if set(ids) & set(u.ids):
                flaechen.append((u.aussen, u.loecher))
                break
        else:
            knoten.append((list(u.ids), [(u.aussen, u.loecher)]))
    erster_form = len(knoten)
    for f in formen_ab:
        knoten.append(([f.id], [(f.umriss(), [])]))
    eltern = list(range(len(knoten)))

    def wurzel(i: int) -> int:
        while eltern[i] != i:
            i = eltern[i]
        return i

    for i in range(len(knoten)):        # sich überlappende Gruppen und Formen bilden eine Öffnung (ein Rand im Bin)
        for j in range(i + 1, len(knoten)):
            if wurzel(i) != wurzel(j) and any(_flaechen_ueberlappen(a, b) for a in knoten[i][1] for b in knoten[j][1]):
                eltern[wurzel(i)] = wurzel(j)
    zusammen: dict[int, list[int]] = {}
    for i in range(len(knoten)):
        zusammen.setdefault(wurzel(i), []).append(i)
    taschen_nach_id = {t.platzierung.id: t for t in liste}
    mulden_nach_id = {m.id: m for m in mulden_liste}
    formen_nach_id = {f.id: f for f in formen_ab}
    reihe = {t.platzierung.id: k for k, t in enumerate(liste)}
    reihe |= {m.id: len(liste) + k for k, m in enumerate(mulden_liste)}
    reihe |= {f.id: len(liste) + len(mulden_liste) + k for k, f in enumerate(formen_ab)}
    ergebnis = []
    for teile in zusammen.values():
        ids = sorted({i for k in teile for i in knoten[k][0]}, key=lambda i: reihe.get(i, 1 << 30))
        taschen = [taschen_nach_id[i] for i in ids if i in taschen_nach_id]
        mulden = [mulden_nach_id[i] for i in ids if i in mulden_nach_id]
        formen_ = [formen_nach_id[i] for i in ids if i in formen_nach_id]
        if not (taschen or mulden or formen_):
            continue
        flaechen = [fl for k in teile for fl in knoten[k][1]]
        if len(flaechen) > 1:
            alles = np.vstack([a for a, _ in flaechen])
            r = _Raster(*(alles.min(axis=0) - 1.0), *(alles.max(axis=0) + 1.0), raster_mm)
            maske = r.leer()
            for aussen, loecher in flaechen:
                teil = r.fuellen(r.leer(), aussen)
                for loch in loecher:
                    teil &= cv2.bitwise_not(r.fuellen(r.leer(), loch))
                maske |= teil
            flaechen = [(a, [q for q in l if abs(_flaeche(q)) >= 1.0]) for a, l in r.polygone(maske, loecher=True)]
        werte = ([t.platzierung.fase_mm for t in taschen] + [m.griffmulde.fase_mm for m in mulden]
                 + [f.form.fase_mm for f in formen_])
        eigen = next((w for w in werte if w is not None), None)
        ergebnis.append(Oeffnung(tuple(t.platzierung.id for t in taschen), tuple(m.id for m in mulden),
                                 tuple(f.id for f in formen_), flaechen,
                                 max(einsatz.fase_mm if eigen is None else eigen, 0.0),
                                 eigen is not None and abs(eigen - einsatz.fase_mm) > 1e-9,
                                 _oeffnung_name(taschen, mulden, formen_)))
    ergebnis.sort(key=lambda o: reihe.get(o.kennung, 1 << 30))
    return ergebnis


def oeffnung_zuordnen(liste: list[Oeffnung], punkte) -> np.ndarray:
    """Index der Öffnung je Punkt (−1: keine). Punkte knapp außerhalb des gerasterten Umrisses zählen mit."""
    p = np.atleast_2d(np.asarray(punkte, dtype=float))
    if not liste:
        return np.full(len(p), -1)
    abstand = np.vstack([o.abstand(p) for o in liste])
    beste = np.argmax(abstand, axis=0)
    return np.where(abstand[beste, np.arange(len(p))] > -OEFFNUNG_TOLERANZ_MM, beste, -1)


def oeffnung_suchen(liste: list[Oeffnung], kennung: str) -> Oeffnung | None:
    """Öffnung, zu der das Element mit dieser id gehört."""
    return next((o for o in liste if kennung in o.ids), None)


def oeffnung_fase_setzen(einsatz: Einsatz, oeffnung: Oeffnung, wert_mm: float | None) -> None:
    """Fase einer Öffnung an allen ihren Elementen setzen; gleich dem Standard oder None: Standard (kein Feld im
    JSON)."""
    wert = None if wert_mm is None or abs(wert_mm - einsatz.fase_mm) < 1e-9 else max(float(wert_mm), 0.0)
    for p in einsatz.werkzeuge:
        if p.id in oeffnung.taschen:
            p.fase_mm = wert
    for i in oeffnung.mulden:
        try:
            mulde_suchen(einsatz, i)[0].fase_mm = wert
        except KeyError:
            pass
    for i in oeffnung.formen:
        try:
            form_suchen(einsatz, i)[0].fase_mm = wert
        except KeyError:
            pass


def fase_groesste(einsatz: Einsatz) -> float:
    """Größte Fase im Einsatz (Standard und eigene Werte), für Prüfungen, die die Öffnung nicht kennen müssen."""
    werte = [einsatz.fase_mm]
    for p in einsatz.werkzeuge:
        werte += [p.fase_mm] + [m.fase_mm for m in p.mulden] + [f.fase_mm for f in p.formen]
    werte += [m.fase_mm for m in einsatz.mulden] + [f.fase_mm for f in einsatz.formen]
    return max(max((w for w in werte if w is not None), default=0.0), 0.0)


def sockel_umrisse(stufen_liste: list[Stufe]) -> list[np.ndarray]:
    """Umrisse von Stufen, deren Boden auf der Oberkante liegt (Sockel bis oben): ihr Rand bleibt ohne Fase."""
    return [s.umriss for s in stufen_liste if s.tasche_id is not None and s.tiefe_mm < 0.01]


# Einlage, Zapfen und Label (S99 bis S101, Block 131)
#
# Gemeinsame Regeln beider Geometriekerne (`netzkern`, `einsatz`), damit beide dieselben Bohrungen und Taschen
# schneiden. Die Körper selbst bauen `einlage` (Netzkern) und `einsatz` (B-Rep).

ZAPFEN_PROBEN = 16               # Punkte auf dem Rand der Bohrung für die Prüfung
EINLAGE_MIN_RADIUS_MM = 1.0      # eine Einlage fasst mindestens einen Kreis von Ø 2 mm, sonst bleibt Grundfarbe


@dataclass
class ZapfenImBin:
    """Ein Zapfen mit aufgelöster Lage: `z_unten` Unterkante der Farbschicht an der Stelle (Oberkante der Bohrung),
    `grund` None, wenn er wirkt, sonst „ausserhalb“, „schrift“, „loch“, „boden“ oder „scoop“."""
    index: int
    x: float
    y: float
    z_unten: float | None = None
    grund: str | None = None
    rand_knapp: bool = False             # wirksam, aber näher als ZAPFEN_RAND_MM am Rand der Einlage (Hinweis)

    @property
    def wirksam(self) -> bool:
        return self.grund is None

    @property
    def mitte(self) -> tuple[float, float]:
        return (self.x, self.y)


def bohrung_radius(einsatz: Einsatz) -> float:
    """Radius der Bohrung im Bin: Zapfen plus Spiel (S100)."""
    return ZAPFEN_DURCHMESSER_MM / 2 + max(einsatz.einlage_spiel_mm, 0.0)


def _kreisproben(mitten: np.ndarray, r: float) -> np.ndarray:
    """Je Mitte die Mitte und ZAPFEN_PROBEN Punkte auf dem Kreis mit Radius r: (N, ZAPFEN_PROBEN + 1, 2)."""
    w = np.linspace(0.0, 2 * math.pi, ZAPFEN_PROBEN, endpoint=False)
    ring = np.stack([np.cos(w), np.sin(w)], axis=1) * r
    m = np.asarray(mitten, dtype=float).reshape(-1, 1, 2)
    return np.concatenate([m, m + ring[None, :, :]], axis=1)


def _faecher_innen(einsatz: Einsatz, p: np.ndarray) -> np.ndarray:
    """Liegen die Punkte im Innenraum eines Bins mit Fächern, außerhalb der Trennwände und nicht unter der Rampe eines
    Scoops (Fläche der Farbschicht, Block 136)?"""
    r = fc.innenraum(einsatz)
    ecke = fc.eckradius_mm()
    cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
    hx, hy = (r.x1 - r.x0) / 2 - ecke, (r.y1 - r.y0) / 2 - ecke
    dx = np.maximum(np.abs(p[:, 0] - cx) - hx, 0.0)
    dy = np.maximum(np.abs(p[:, 1] - cy) - hy, 0.0)
    drin = np.hypot(dx, dy) < ecke
    for w in fc.fachwaende(einsatz, 0.0):
        drin &= ~((p[:, 0] > w.x0) & (p[:, 0] < w.x1) & (p[:, 1] > w.y0) & (p[:, 1] < w.y1))
    drin &= ~fc.in_zwickeln(fc.zwickel(einsatz), p)        # Rundung an den Stößen der Wände (Block 140)
    for w in fc.farbschicht_ohne(einsatz):
        drin &= ~((p[:, 0] > w.x0) & (p[:, 0] < w.x1) & (p[:, 1] > w.y0) & (p[:, 1] < w.y1))
    return drin


EBENE_GLEICH_MM = 0.003          # Bodenhöhen näher beieinander sind eine Ebene der Einlage


@dataclass
class EinlageEbene:
    """Eine Bodenhöhe, auf der Einlagen liegen können (Block 131): `z` Oberkante des Bodens, `unter` und `ueber` die
    Schnitthöhen knapp darunter (0,01 mm) und darüber (0,03 mm: über den Bändern der Farbschicht, die im Netzkern
    bis 0,02 mm über den Boden reichen), höchstens bis zur Mitte zur Nachbarebene."""
    z: float
    unter: float
    ueber: float


def einlage_ebenen(einsatz: Einsatz, liste: list[Tasche], stufen_liste: list[Stufe] | None,
                   schale_: gm.Schale) -> list[EinlageEbene]:
    """Bodenhöhen für die Einlagen aus dem Modell, für beide Kerne gleich (statt aus den Ecken der Netze, Fable
    28.11.2026): beim Bin mit Fächern der Fachboden, sonst Oberkante minus Tiefe jeder Tasche und jeder Stufe (Formen,
    Zonen) unter der Oberkante. Ob ein Boden farbig ist, entscheidet die Farbschicht selbst: ohne Schicht ist der
    Schnitt leer."""
    if einsatz.faecher is not None:
        hoehen = [fc.farbschicht_z(einsatz)[1]]
        # Formen im Fach mit „Farbiger Boden“ (Block 136): eigene Einlage am Boden der Form
        hoehen += [schale_.oberkante_mm - f.tiefe_mm
                   for f in _fach_formen_farbig(einsatz, formen_aufloesen(einsatz, liste))]
    else:
        oben = schale_.oberkante_mm
        hoehen = [oben - t.tiefe_mm for t in liste]
        hoehen += [oben - s_.tiefe_mm for s_ in (stufen_liste or []) if s_.tiefe_mm > _TOLERANZ_MM]
    zs: list[float] = []
    for h in sorted(hoehen):
        if not zs or h - zs[-1] > EBENE_GLEICH_MM:
            zs.append(float(h))
    ergebnis = []
    for i, z in enumerate(zs):
        unten = (z - zs[i - 1]) / 2 if i else 1.0
        oben_ = (zs[i + 1] - z) / 2 if i + 1 < len(zs) else 1.0
        ergebnis.append(EinlageEbene(z, z - min(0.01, unten), z + min(0.03, oben_)))
    return ergebnis


def einlage_mulden(einsatz: Einsatz, mulden_liste: list[Mulde] | None, schale_: gm.Schale,
                   tiefen: list[float] | None = None) -> list[tuple[np.ndarray, float]]:
    """Griffmulden als (Umriss, Höhe ihres tiefsten Punkts). Wo eine Mulde tiefer als ein Boden reicht, bekommt dieser
    Boden in ihrem Umriss keine Einlage (gewölbt, nicht flach druckbar): Grundfarbe, keine Vertiefung. `tiefen`: die
    gebauten Tiefen der Kerne (`mulden_tiefen`, Block 132); ohne sie die wirksamen."""
    if einsatz.faecher is not None or not mulden_liste:
        return []
    oben = schale_.oberkante_mm
    if tiefen is None:
        tiefen = [m.tiefe_mm for m in mulden_liste]
    return [(mulde_umriss(m), oben - t) for m, t in zip(mulden_liste, tiefen)]


def lippe_oeffnung(schale_: gm.Schale) -> tuple[float, float, float, float, float] | None:
    """Lichte Öffnung der Stapellippe an ihrer engsten Stelle (Fuß der Lippe, Einzug LIPPE_PROFIL[0][0]) als
    (Mitte x, Mitte y, Breite, Tiefe, Eckenradius); None ohne Lippe. Eine Einlage muss gerade von oben hindurch
    (Peter, 28.11.2026)."""
    if not schale_.lippe:
        return None
    x0, y0, x1, y1 = schale_.koerper_rahmen
    e = gm.LIPPE_PROFIL[0][0]
    return ((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 - 2 * e, y1 - y0 - 2 * e, max(gm.ECKRADIUS_MM - e, 0.0))


def _in_rechteck_rund(p: np.ndarray, o: tuple[float, float, float, float, float], rand: float) -> np.ndarray:
    """Liegen die Punkte im abgerundeten Rechteck `o` (wie `lippe_oeffnung`), mindestens `rand` vom Rand?"""
    cx, cy, b, t, r = o
    hx, hy = b / 2 - r, t / 2 - r
    dx = np.maximum(np.abs(p[:, 0] - cx) - hx, 0.0)
    dy = np.maximum(np.abs(p[:, 1] - cy) - hy, 0.0)
    innen = (np.abs(p[:, 0] - cx) <= b / 2 - rand) & (np.abs(p[:, 1] - cy) <= t / 2 - rand)
    return innen & (np.hypot(dx, dy) <= r - rand + 1e-9)


def _schrift_sperren(einsatz: Einsatz, schilder: list[BeschriftungImBin], liste: list[Tasche],
                     stufen_liste: list[Stufe], mulden_liste: list[Mulde]) -> list[np.ndarray]:
    """Flächen, in denen kein Zapfen tragen kann: bei „Label separat“ die Label-Taschen samt Rand; sonst der Rahmen
    der Schrift im farbigen Boden, wenn sie ausgespart (Punzen bleiben Grundfarbe) oder in die Einlage vertieft ist
    (Block 135: dort trägt nur die Restschicht von EINLAGE_REST_MM, und der Zapfen säße beim Druck auf der Brücke über
    der Vertiefung). Zweifarbige Schrift geht durch die volle Dicke der Einlage und trägt: keine Sperre."""
    if einsatz.label_separat:
        return [x.umriss(LABEL_RAND_MM) for x in schilder if x.ebene_mm is not None]
    if einlage_schrift_art(einsatz) == EINLAGE_SCHRIFT_FARBIG:
        return []
    im_boden = schrift_im_farbboden(einsatz, schilder, liste, stufen_liste, mulden_liste)
    return [x.umriss() for x in schilder if x.id in im_boden]


def zapfen_pruefen(einsatz: Einsatz, punkte, liste: list[Tasche], schale_: gm.Schale | None = None,
                   stufen_liste: list[Stufe] | None = None, mulden_liste: list[Mulde] | None = None,
                   schilder: list[BeschriftungImBin] | None = None) -> list[ZapfenImBin]:
    """Zapfen an den Punkten prüfen (Block 131, S100), ohne Rücksicht auf `boden_einlage`. Ein Zapfen wirkt, wenn
    seine Bohrung ganz in einem farbigen Bereich mit einem Boden liegt, innerhalb der lichten Öffnung der Lippe minus
    Spiel, nicht in ausgesparter Schrift oder unter einer Label-Tasche, mit REST_UNTER_SCHRIFT_MM Abstand zu jedem
    Magnet- und Schraubloch und mit genug Boden darunter. `schilder`: aufgelöste Beschriftungen, sonst löst die
    Prüfung sie selbst auf. `rand_knapp` sagt bei wirksamen Zapfen, ob die Mitte näher als ZAPFEN_RAND_MM am Rand der
    Einlage liegt (Hinweis)."""
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    if not len(p):
        return []
    e = bauform(einsatz)
    if schale_ is None:
        schale_ = schale(e, liste)
    oben = schale_.oberkante_mm
    dicke = max(e.farbschicht_mm, 0.1)
    spiel = max(e.einlage_spiel_mm, 0.0)
    rb = bohrung_radius(e)
    # Hinweis „zu nah am Rand“: Mitte näher als ZAPFEN_RAND_MM am Rand der Einlage (Fläche minus Spiel); etwas
    # kleiner geprüft, damit genau auf den Rand gesetzte (`einlage.zapfen_automatisch`) nicht gemeldet werden
    rand = ZAPFEN_RAND_MM + spiel - 0.05
    proben = _kreisproben(p, rb)
    weit = _kreisproben(p, rand)
    n = proben.shape[1]
    flach = np.vstack([proben.reshape(-1, 2), weit.reshape(-1, 2)])
    if e.faecher is not None:
        f = _faecher_innen(e, flach)
        # gebaute Formen im Fach (Block 136): dort liegt keine Einlage auf dem Fachboden
        for form in fach_formen_gebaut(e, liste):
            f &= ~(_abstaende(flach, form.umriss(), 1.0) > -_BERUEHRT_MM)
        drin = f[:len(p) * n].reshape(-1, n).all(axis=1)
        knapp = ~f[len(p) * n:].reshape(-1, n).all(axis=1)
        z_unten = np.full(len(p), fc.farbschicht_z(e)[0])
        if schilder is None and e.beschriftungen:
            schilder = beschriftungen_aufloesen(e, liste)
        sperren = _schrift_sperren(e, schilder or [], liste, [], [])
    else:
        if stufen_liste is None:
            stufen_liste = stufen(e, liste)
        if mulden_liste is None:
            mulden_liste = mulden_aufloesen(e, liste)
        farbig = farbig_an(e, flach, liste, stufen_liste, mulden_liste)
        tiefe = boden_tiefe(flach, liste, stufen_liste)
        f_in, t_in = farbig[:len(p) * n].reshape(-1, n), tiefe[:len(p) * n].reshape(-1, n)
        f_w, t_w = farbig[len(p) * n:].reshape(-1, n), tiefe[len(p) * n:].reshape(-1, n)
        drin = f_in.all(axis=1) & (np.ptp(t_in, axis=1) < _TOLERANZ_MM) & (t_in[:, 0] > _TOLERANZ_MM)
        knapp = ~(f_w.all(axis=1) & (np.abs(t_w - t_in[:, :1]) < _TOLERANZ_MM).all(axis=1))
        z_unten = oben - t_in[:, 0] - dicke
        # Griffmulden tiefer als der Boden (gebaute Tiefe, `mulden_tiefen`): in ihrem Umriss keine Einlage
        # (`einlage_mulden`), also auch kein Zapfen
        for m, tiefe_m in zip(mulden_liste, mulden_tiefen(e, liste, mulden_liste, stufen_liste)):
            umriss = mulde_umriss(m)
            for i in range(len(p)):
                if tiefe_m > t_in[i, 0] + 1e-3:
                    if _kreis_trifft(proben[i], umriss):
                        drin[i] = False
                    elif _kreis_trifft(weit[i], umriss):
                        knapp[i] = True
        if schilder is None and (e.beschriftungen or any(t.platzierung.beschriftungen for t in liste)):
            schilder = beschriftungen_aufloesen(e, liste, stufen_liste, mulden_liste)
        sperren = _schrift_sperren(e, schilder or [], liste, stufen_liste, mulden_liste)
    lippe = lippe_oeffnung(schale_)
    if lippe is not None:
        in_lippe = _in_rechteck_rund(proben.reshape(-1, 2), lippe, 0.0).reshape(-1, n).all(axis=1)
        # `weit` enthält das Spiel schon: die Einlage endet an der Lippe minus Spiel
        knapp |= ~_in_rechteck_rund(weit.reshape(-1, 2), lippe, 0.0).reshape(-1, n).all(axis=1)
    else:
        in_lippe = np.ones(len(p), bool)
    ergebnis = [ZapfenImBin(i, float(x), float(y), float(z)) for i, ((x, y), z) in enumerate(zip(p, z_unten))]
    z_bohrung = z_unten - BOHRUNG_TIEFE_MM
    l = schale_.loecher
    loecher = []
    if l is not None and (l.magnete or l.schrauben):
        for x, y in schale_.alle_lochpositionen():
            if l.magnete:
                loecher.append((x, y, l.magnet_durchmesser_mm / 2, l.magnet_oberkante_mm()))
            if l.schrauben_wirksam:
                loecher.append((x, y, l.schraube_durchmesser_mm / 2, l.schraube_tiefe_mm))
    rest = REST_UNTER_SCHRIFT_MM
    rampen = fc.scoop_flaechen(e) if e.faecher is not None else []      # Block 136
    rampen += form_scoop_flaechen(e, liste)                             # Block 140: Rechtecke mit Scoop
    for z, ring in zip(ergebnis, proben):
        i = z.index
        if any(_kreis_trifft(ring, u) for u in rampen):
            z.grund = "scoop"
            continue
        if not drin[i] or not in_lippe[i]:
            z.grund = "ausserhalb"
            continue
        if any(_kreis_trifft(ring, u) for u in sperren):
            z.grund = "schrift"
            continue
        if any(math.hypot(z.x - lx, z.y - ly) < rb + lr + rest and z_bohrung[i] < lt + rest
               for lx, ly, lr, lt in loecher):
            z.grund = "loch"
            continue
        if not _boden_unter_bohrung(schale_, z.x, z.y, rb, z_bohrung[i]):
            z.grund = "boden"
            continue
        z.rand_knapp = bool(knapp[i])
    return ergebnis


def _kreis_trifft(ring: np.ndarray, viereck: np.ndarray) -> bool:
    """Liegt ein Punkt des Kreises (Mitte und Rand) im Viereck, oder eine Ecke des Vierecks im Kreis?"""
    if any(_innen(q, viereck) for q in ring):
        return True
    r = float(np.linalg.norm(ring[1] - ring[0]))
    return bool(np.any(np.linalg.norm(viereck - ring[0], axis=1) < r))


def _boden_unter_bohrung(schale_: gm.Schale, x: float, y: float, r: float, z_bohrung: float) -> bool:
    """Bleibt unter der Bohrung Material? Über dem Fuß braucht sie REST_UNTER_SCHRIFT_MM; reicht sie in den Fuß, muss
    sie innerhalb der Unterseite eines Fußes liegen (dort ist er voll), mit demselben Rest zum Rand."""
    if z_bohrung >= schale_.boden_unten_mm + REST_UNTER_SCHRIFT_MM:
        return True
    if z_bohrung < REST_UNTER_SCHRIFT_MM:
        return False
    halb = (gm.RASTER_MM - gm.SPIEL_MM) / 2 - gm.FUSS_PROFIL[0][0] - REST_UNTER_SCHRIFT_MM - r
    return any(abs(x - cx) <= halb and abs(y - cy) <= halb for cx, cy in schale_.zellmitten())


def zapfen_aufloesen(einsatz: Einsatz, liste: list[Tasche], schale_: gm.Schale | None = None,
                     stufen_liste: list[Stufe] | None = None, mulden_liste: list[Mulde] | None = None,
                     schilder: list[BeschriftungImBin] | None = None) -> list[ZapfenImBin]:
    """Die Zapfen des Einsatzes geprüft (`zapfen_pruefen`); leer ohne „Einlage separat“ (dann wirken sie nicht und
    bleiben nur im Modell)."""
    if not einsatz.boden_einlage or not einsatz.zapfen:
        return []
    return zapfen_pruefen(einsatz, einsatz.zapfen, liste, schale_, stufen_liste, mulden_liste, schilder)


def flaeche_im_rechteck(umriss: np.ndarray, x0: float, y0: float, x1: float, y1: float) -> float:
    """Fläche des Polygons innerhalb des achsparallelen Rechtecks (`faecher_elemente.flaeche_im_rechteck`)."""
    from . import faecher_elemente as fe
    return fe.flaeche_im_rechteck(umriss, x0, y0, x1, y1)


def scoop_befunde(einsatz: Einsatz) -> list[Befund]:
    """Prüfung der Scoops eines Bins mit Fächern (Block 136): je begrenztem oder entfallenem Scoop ein gelber Hinweis
    (`scoop_begrenzt`, mit `fach_id`). Formen, Texte und Codes auf einer Rampe meldet die Lageprüfung im Fach
    (`faecher_elemente.lage_pruefen`, Grund `SCOOP`, Befund `scoop` rot), Zapfen `zapfen_pruefen` (Grund „scoop“)."""
    if einsatz.faecher is None:
        return []
    befunde = []
    for s in fc.scoops_aufloesen(einsatz):
        text = fc.scoop_text(einsatz, s)
        if text:
            befunde.append(Befund("scoop_begrenzt", text, wert_mm=s.gewuenscht_mm - s.radius_mm, fach_id=s.feld_id))
    return befunde


def wandradius_befunde(einsatz: Einsatz) -> list[Befund]:
    """Radius der Trennwände (Block 140) passt nicht in alle Fächer: ein gelber Hinweis `wandradius_begrenzt`, der
    Radius ist dort auf die halbe lichte Weite begrenzt."""
    plan = fc.plan_fuer(einsatz)
    text = fc.wandradius_text(plan)
    if not text:
        return []
    kleinster = min(r for _id, r in fc.wandradius_begrenzt(plan))
    return [Befund("wandradius_begrenzt", text, wert_mm=fc.wandradius(plan) - kleinster)]


def form_scoop_befunde(einsatz: Einsatz, formen_liste: list[FormImBin]) -> list[Befund]:
    """Scoops an Rechtecken (Block 140): je begrenztem oder entfallenem Scoop ein gelber Hinweis (`scoop_begrenzt`
    mit `form_id`), ebenso, wenn das Rechteck erhöhend ist (gespeichert, wird nicht gebaut)."""
    from . import form_scoop as fs
    befunde = []
    for f in formen_liste:
        if f.form.scoop is None:
            continue
        ids = () if f.frei else (f.platzierung_id,)
        if fs.sperrgrund(f) == "erhoehend":
            befunde.append(Befund("scoop_begrenzt", tx("befunde.scoop.form_erhoehend", wer=form_name(f)), ids,
                                  form_id=f.id))
            continue
        x = fs.lage(f, fs.fase_fuer(einsatz, f))
        text = fs.text(f, x) if x is not None else None
        if text:
            befunde.append(Befund("scoop_begrenzt", text, ids, x.gewuenscht_mm - x.radius_mm, form_id=f.id))
    return befunde


def form_scoop_flaechen(einsatz: Einsatz, liste: list[Tasche]) -> list[np.ndarray]:
    """Rampen der gebauten Scoops an Rechtecken (Block 140) als Polygone im Bin (Prüfung der Zapfen)."""
    from . import form_scoop as fs
    formen_liste = formen_aufloesen(einsatz, liste)
    if not any(f.form.scoop is not None for f in formen_liste):
        return []
    return [x.flaeche for x in fs.rampen(einsatz, formen_liste)]


LOCH_REST_MIN_MM = gm.BODEN_UNTER_MAGNET_MM      # so viel Material soll über einem Magnet- oder Schraubloch bleiben


def _lochproben(kreise) -> np.ndarray:
    """Je Loch Mitte und zwei Ringe (halber und voller Radius), alle Löcher hintereinander (je 25 Punkte)."""
    w = np.linspace(0.0, 2 * math.pi, 12, endpoint=False)
    ring = np.concatenate([[(0.0, 0.0)], np.column_stack([0.5 * np.cos(w), 0.5 * np.sin(w)]),
                           np.column_stack([np.cos(w), np.sin(w)])])
    k = np.asarray([(x, y, r) for x, y, r, *_ in kreise], dtype=float)
    return (k[:, None, :2] + k[:, None, 2:3] * ring[None]).reshape(-1, 2)


def _boden_z_fach(einsatz: Einsatz, p: np.ndarray, formen_liste: list[FormImBin]) -> tuple[np.ndarray, np.ndarray]:
    """Oberkante des Materials im Bin mit Fächern an den Punkten: der Fachboden (bei „Einlage separat“ ihre
    Vertiefung), eine vertiefte Form ihr Boden; inf, wo eine Wand, ein Sockel oder die Außenwand darüber steht. Dazu
    je Punkt, wie weit eine Einlagen-Vertiefung den Boden absenkt."""
    from . import faecher_elemente as fe
    z = np.full(len(p), fc.boden_z(einsatz))
    abzug = np.zeros(len(p))
    if einsatz.boden_einlage:
        abzug = np.where(_faecher_innen(einsatz, p), fc.boden_z(einsatz) - fc.farbschicht_z(einsatz)[0], 0.0)
        z = z - abzug
    oben = oberkante_mm(einsatz, [])
    for f in formen_liste:
        if not f.gebaut:
            continue
        drin = _in_umriss(p, f.umriss())
        z = np.where(drin, np.inf if f.erhoehend else np.minimum(z, oben - f.tiefe_mm), z)
    z = np.where(fe._im_innenraum(einsatz, p), z, np.inf)
    for w in fc.fachwaende(einsatz, 0.0):
        z = np.where((p[:, 0] > w.x0) & (p[:, 0] < w.x1) & (p[:, 1] > w.y0) & (p[:, 1] < w.y1), np.inf, z)
    z = np.where(fc.in_zwickeln(fc.zwickel(einsatz), p), np.inf, z)      # Rundung an den Stößen (Block 140)
    return z, abzug


def _boden_z_voll(einsatz: Einsatz, p: np.ndarray, liste: list[Tasche], stufen_liste: list[Stufe],
                  mulden_liste: list[Mulde], mulden_gebaut: list[float]) -> tuple[np.ndarray, np.ndarray]:
    """Oberkante des Materials im vollen Bin an den Punkten: Böden der Taschen, Formen und Zonen (`boden_tiefe`,
    höchstens bis zum Boden), Griffmulden mit ihrer gebauten Tiefe, bei „Einlage separat“ deren Vertiefung (als
    Abzug je Punkt mitgeliefert)."""
    oben = oberkante_mm(einsatz, liste)
    platz = oben - fuss_mm(einsatz) - einsatz.boden_mm
    tiefe = np.minimum(boden_tiefe(p, liste, stufen_liste), platz)
    for m, gebaut in zip(mulden_liste, mulden_gebaut):
        if gebaut <= _TOLERANZ_MM:
            continue
        r = muldenradius(m.breite_mm, gebaut)
        a, b = np.asarray(m.a, float), np.asarray(m.b, float)
        ab = b - a
        s = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        d = np.linalg.norm(p - (a + s[:, None] * ab), axis=1)
        drin = d < min(r, m.breite_mm / 2)
        t_m = (gebaut - r) + np.sqrt(np.maximum(r * r - d * d, 0.0))
        tiefe = np.where(drin, np.maximum(tiefe, np.minimum(t_m, platz)), tiefe)
    abzug = np.zeros(len(p))
    if einsatz.boden_einlage:
        farbig = farbig_an(einsatz, p, liste, stufen_liste, mulden_liste) & (tiefe > _TOLERANZ_MM)
        abzug = np.where(farbig, max(einsatz.farbschicht_mm, 0.1), 0.0)
    return oben - tiefe - abzug, abzug


def schrauben_aus_grund(loecher: gm.Loecher | None) -> str | None:
    """Grund, warum Schraublöcher nicht gebaut werden (Block 146, für Befund und Tooltip): eingedruckte Magnete sitzen
    in einem geschlossenen Hohlraum. None, wenn Schrauben möglich sind."""
    if loecher is None or not loecher.eingedrueckt:
        return None
    return tx("befunde.loecher.schrauben_eingedrueckt")


def loch_rest_befunde(einsatz: Einsatz, liste: list[Tasche], stufen_liste: list[Stufe] | None = None,
                      mulden_liste: list[Mulde] | None = None,
                      mulden_gebaut: list[float] | None = None,
                      formen_liste: list[FormImBin] | None = None) -> list[Befund]:
    """Material über den Magnet- und Schraublöchern (Block 136, gelber Hinweis, nichts gesperrt): je Lochart ein
    Befund `loch_rest`, wenn über einem Loch weniger als LOCH_REST_MIN_MM bleiben; bei 0 mm oder weniger ist das Loch
    nach oben offen. Gemessen am tiefsten Boden über der Lochfläche (Fächer: Fachboden, volle Bins: Taschen, Formen,
    Zonen und Griffmulden); unter einer Wand oder einem Sockel bleibt genug. Der empfohlene Boden ist direkt
    gerechnet: Oberkante des Lochs plus LOCH_REST_MIN_MM über dem Fuß, dazu die Vertiefung einer Einlage, wo sie über
    dem Loch liegt (tiefer als bis zum Boden reicht keine Tasche). Alle Proben in einem Aufruf."""
    from . import faecher_elemente as fe
    kreise = fe.loch_kreise(einsatz, mit_art=True)
    if not kreise:
        return []
    p = _lochproben(kreise)
    if einsatz.faecher is not None:
        z, abzug = _boden_z_fach(einsatz, p, formen_aufloesen(einsatz, liste) if formen_liste is None
                                 else formen_liste)
    else:
        if stufen_liste is None:
            stufen_liste = stufen(einsatz, liste)
        if mulden_liste is None:
            mulden_liste = mulden_aufloesen(einsatz, liste)
        if mulden_gebaut is None:
            mulden_gebaut = mulden_tiefen(einsatz, liste, mulden_liste, stufen_liste) if mulden_liste else []
        z, abzug = _boden_z_voll(einsatz, p, liste, stufen_liste, mulden_liste, mulden_gebaut)
    z, abzug = z.reshape(len(kreise), -1), abzug.reshape(len(kreise), -1)
    tiefste = z.argmin(axis=1)
    rest = z[np.arange(len(kreise)), tiefste] - np.array([k[3] for k in kreise])
    befunde = []
    eingedrueckt = einsatz.loecher is not None and einsatz.loecher.eingedrueckt
    for art in ("schrauben", "magnete"):
        # eingedruckte Magnete (Block 146): Decke über dem Hohlraum mindestens DECKE_MIN_MM, eigener Text
        name, minimum = (("eingedrueckt", gm.DECKE_MIN_MM) if art == "magnete" and eingedrueckt
                         else (art, LOCH_REST_MIN_MM))
        knapp = [i for i, k in enumerate(kreise) if k[4] == art and rest[i] < minimum - _TOLERANZ_MM]
        if not knapp:
            continue
        r_min = float(min(rest[i] for i in knapp))
        noetig = max(kreise[i][3] + minimum - fuss_mm(einsatz) + float(abzug[i, tiefste[i]]) for i in knapp)
        boden = sprache.zahl(fe.aufgerundet(noetig), 1)
        if r_min <= _TOLERANZ_MM:
            text = tx(f"befunde.loecher.{name}_offen", boden=boden)
        else:
            text = tx(f"befunde.loecher.{name}_duenn", rest=sprache.zahl(math.floor(r_min * 100 + 1e-6) / 100, 2,
                                                                          kuerzen=True), boden=boden,
                      minimum=sprache.zahl(minimum, 1))
        befunde.append(Befund("loch_rest", text, wert_mm=minimum - r_min))
    return befunde


def zapfen_befunde(zapfen: list[ZapfenImBin]) -> list[Befund]:
    """Je entfallenem Zapfen ein Befund „zapfen“, je wirksamem näher als ZAPFEN_RAND_MM am Rand der Einlage ein
    Hinweis „zapfen_rand“ (S100: erlaubt, nicht empfohlen)."""
    befunde = []
    for z in zapfen:
        if z.grund is not None:
            befunde.append(Befund("zapfen", tx(f"befunde.zapfen.{z.grund}", nummer=z.index + 1),
                                  zapfen_index=z.index))
        elif z.rand_knapp:
            befunde.append(Befund("zapfen_rand", tx("befunde.zapfen.rand", nummer=z.index + 1,
                                                    rand=sprache.zahl(ZAPFEN_RAND_MM, 1)), zapfen_index=z.index))
    return befunde


def einlage_boden_befunde(einsatz: Einsatz, liste: list[Tasche], schale_: gm.Schale | None = None,
                          stufen_liste: list[Stufe] | None = None) -> list[Befund]:
    """Bei „Einlage separat“: bleiben unter der Vertiefung weniger als REST_UNTER_SCHRIFT_MM über dem Fuß (dicke
    Farbschicht, feste Höhe)? Ein Befund mit dem knappsten Rest (Block 131)."""
    if not einsatz.boden_einlage:
        return []
    e = bauform(einsatz)
    if schale_ is None:
        schale_ = schale(e, liste)
    dicke = max(e.farbschicht_mm, 0.1)
    if e.faecher is not None:
        unten = [fc.farbschicht_z(e)[0]]
        unten += [schale_.oberkante_mm - f.tiefe_mm - dicke
                  for f in _fach_formen_farbig(e, formen_aufloesen(e, liste))]
    else:
        if stufen_liste is None:
            stufen_liste = stufen(e, liste)
        werte = farbwerte(e)
        oben = schale_.oberkante_mm
        unten = [oben - t.tiefe_mm - dicke for t in liste if werte.get(t.platzierung.id, True)]
        unten += [oben - s.tiefe_mm - dicke for s in stufen_liste if werte.get(s.id, False) and s.tiefe_mm > 0.01]
    if not unten:
        return []
    rest = min(unten) - fuss_mm(e)
    if rest >= REST_UNTER_SCHRIFT_MM - _TOLERANZ_MM:
        return []
    return [Befund("einlage_boden", tx("befunde.einlage.boden_duenn", rest=sprache.zahl(max(rest, 0.0), 2),
                                       minimum=sprache.zahl(REST_UNTER_SCHRIFT_MM, 1)), wert_mm=rest)]


def label_befunde(einsatz: Einsatz, liste: list[Tasche], schilder: list[BeschriftungImBin],
                  stufen_liste: list[Stufe]) -> list[Befund]:
    """Bei „Label separat“: Label-Taschen, die in die Stapellippe oder eine Wand ragen (nicht ganz auf ihrer Ebene oder
    auf der Oberfläche näher als der Einzug der Lippe am Rand), Block 131."""
    if not einsatz.label_separat:
        return []
    if einsatz.faecher is not None:
        return _label_befunde_fach(einsatz, liste, schilder)
    masse = _rahmen_masse(einsatz.koerper_rahmen)
    befunde = []
    for x in schilder:
        if x.ebene_mm is None:
            continue
        proben = _flaechenproben(x.umriss(LABEL_RAND_MM))
        rand = gm.LIPPE_PROFIL[0][0] if einsatz.lippe_wirksam and x.oberflaeche else 0.0
        frei = (wandabstand(proben, *masse) > rand
                and bool(np.all(np.abs(boden_tiefe(proben, liste, stufen_liste) - x.ebene_mm) < EBENE_TOLERANZ_MM)))
        if not frei:
            befunde.append(Befund("label", tx("befunde.einlage.label_rand", wer=beschriftung_name(x)),
                                  () if x.frei else (x.platzierung_id,), beschriftung_id=x.id))
    return befunde


def label_boden_zu_duenn(einsatz: Einsatz, umriss: np.ndarray | None = None) -> bool:
    """Im Bin mit Fächern: lässt der Fachboden unter einer Label-Tasche (mit Umriss `umriss`) weniger als
    `BODEN_UNTER_MAGNET_MM` über dem Fuß bzw. über einem Magnet- oder Schraubloch (Block 136)? Dann entfällt sie."""
    if einsatz.faecher is None:
        return False
    from . import faecher_elemente as fe
    return fc.boden_z(einsatz) - LABEL_DICKE_MM < fe.untergrenze_z(einsatz, umriss) - _TOLERANZ_MM


def _label_grund_fach(einsatz: Einsatz, x: BeschriftungImBin, faecher, formen: list[np.ndarray],
                      rampen=None) -> str | None:
    """Warum die Label-Tasche im Bin mit Fächern nicht gebaut wird (Block 136): "boden" (Fachboden zu dünn, auch über
    einem Loch), "scoop" (reicht auf die Rampe eines Scoops), "rand" (nicht ganz in einem Fach oder auf einer gebauten
    Form); None: sie wird gebaut."""
    from . import faecher_elemente as fe
    u = x.umriss(LABEL_RAND_MM)
    if label_boden_zu_duenn(einsatz, u):
        return "boden"
    proben = _flaechenproben(u)
    lage = fe.lage_pruefen(einsatz, x.mitte, u, False, faecher, rampen)[1]
    if lage == fe.SCOOP:
        return "scoop"
    if lage is not None or any(
            np.any(_abstaende(proben, f, 1.0) > -_BERUEHRT_MM) for f in formen):
        return "rand"
    return None


def _label_befunde_fach(einsatz: Einsatz, liste: list[Tasche], schilder: list[BeschriftungImBin]) -> list[Befund]:
    """Label im Bin mit Fächern (Block 136): Tasche samt Rand ganz in einem Fach und nicht auf einer Form, genug
    Fachboden darunter. Eine solche Tasche wird nicht gebaut (`label_taschen`)."""
    from . import faecher_elemente as fe
    from . import form_scoop as fs
    gebaute = fach_formen_gebaut(einsatz, liste)
    faecher, rampen = fe.flaechen(einsatz), fe.scoop_rampen(einsatz) + fs.rampen(einsatz, gebaute)
    formen = [f.umriss() for f in gebaute]
    befunde = []
    for x in schilder:
        if x.ebene_mm is None:
            continue
        wer = beschriftung_name(x)
        grund = _label_grund_fach(einsatz, x, faecher, formen, rampen)
        if grund == "boden":
            noetig = fe.aufgerundet(LABEL_DICKE_MM + fe.untergrenze_z(einsatz, x.umriss(LABEL_RAND_MM))
                                    - fuss_mm(einsatz))
            text = tx("befunde.faecher_elemente.label_boden", wer=wer, boden=sprache.zahl(noetig, 1))
            befunde.append(Befund("label", text, (), beschriftung_id=x.id))
        elif grund == "scoop":
            befunde.append(Befund("label", tx("befunde.faecher_elemente.label_scoop", wer=wer), (),
                                  beschriftung_id=x.id))
        elif grund == "rand":
            befunde.append(Befund("label", tx("befunde.einlage.label_rand", wer=wer), (), beschriftung_id=x.id))
    return befunde


def label_schrift_mm(einsatz: Einsatz) -> float:
    """So hoch steht die Schrift eines Labels über seiner Platte: die Schrifttiefe (S101)."""
    return min(max(einsatz.schrift_tiefe_mm, SCHRIFT_TIEFE_MIN_MM), SCHRIFT_TIEFE_MAX_MM)


@dataclass
class LabelTasche:
    """Tasche eines Labels im Bin (S101): Rechteck aus dem Rahmen der Beschriftung (`satz.rahmen`, um ihre Mitte, vor
    der Drehung) samt LABEL_RAND_MM, Ecken mit diesem Radius gerundet, gedreht und an die Mitte geschoben. `z_oben`:
    Höhe der Ebene, auf der die Beschriftung steht; die Tasche ist LABEL_DICKE_MM tief."""
    schild: BeschriftungImBin
    mitte_lokal: tuple[float, float]     # Mitte des Rahmens vor der Drehung, bezogen auf `schild.mitte`
    breite_mm: float                     # Rahmen ohne Rand
    hoehe_mm: float
    z_oben: float

    @property
    def drehung_grad(self) -> float:
        return self.schild.drehung_grad

    @property
    def mitte(self) -> tuple[float, float]:
        """Mitte des Rechtecks im Bin."""
        r = math.radians(self.drehung_grad)
        c, s = math.cos(r), math.sin(r)
        lx, ly = self.mitte_lokal
        return (self.schild.mitte[0] + c * lx - s * ly, self.schild.mitte[1] + s * lx + c * ly)


def label_taschen(einsatz: Einsatz, schilder: list[BeschriftungImBin], schale_: gm.Schale) -> list[LabelTasche]:
    """Taschen der Labels: je Beschriftung (Text oder Code) mit Ebene eine; leer ohne „Label separat“."""
    if not einsatz.label_separat:
        return []
    if einsatz.faecher is not None:
        # Bin mit Fächern (Block 136): Taschen mit Befund (Boden zu dünn, außerhalb, auf einer Form) entfallen
        from . import faecher_elemente as fe
        from . import form_scoop as fs
        gebaute = fach_formen_gebaut(einsatz, [])
        faecher, rampen = fe.flaechen(einsatz), fe.scoop_rampen(einsatz) + fs.rampen(einsatz, gebaute)
        formen = [f.umriss() for f in gebaute]
        schilder = [x for x in schilder if x.ebene_mm is not None
                    and _label_grund_fach(einsatz, x, faecher, formen, rampen) is None]
    ergebnis = []
    for x in schilder:
        if x.ebene_mm is None:
            continue
        x0, y0, x1, y1 = x.satz.rahmen
        if x1 - x0 <= 0 or y1 - y0 <= 0:
            continue
        ergebnis.append(LabelTasche(x, ((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0, y1 - y0,
                                    schale_.oberkante_mm - x.ebene_mm))
    return ergebnis


def schrift_im_farbboden(einsatz: Einsatz, schilder: list[BeschriftungImBin], liste: list[Tasche],
                         stufen_liste: list[Stufe], mulden_liste: list[Mulde]) -> set[str]:
    """Bei „Einlage separat“ ohne „Label separat“: ids der Beschriftungen in einem farbigen Boden (Mitte im farbigen
    Bereich, nicht auf der Oberfläche). Was mit ihnen geschieht, sagt `einlage_schrift_art`."""
    if not einsatz.boden_einlage or einsatz.label_separat:
        return set()
    # im Bin mit Fächern seit Block 136 auch: der Fachboden ist farbig (`farbig_an`)
    kandidaten = [x for x in schilder if x.ebene_mm is not None and not x.oberflaeche]
    if not kandidaten:
        return set()
    farbig = farbig_an(einsatz, [x.mitte for x in kandidaten], liste, stufen_liste, mulden_liste)
    return {x.id for x, f in zip(kandidaten, farbig) if f}


def einlage_schrift_tiefe(einsatz: Einsatz) -> float:
    """Tiefe vertiefter Schrift in der Einlage (Block 135): die eingestellte Schrifttiefe, höchstens Farbschicht minus
    EINLAGE_REST_MM; kann kleiner als SCHRIFT_TIEFE_MIN_MM werden (dann `einlage_schrift_art` „ausgespart“)."""
    dicke = max(einsatz.farbschicht_mm, 0.1)
    return max(min(max(einsatz.schrift_tiefe_mm, SCHRIFT_TIEFE_MIN_MM), dicke - EINLAGE_REST_MM), 0.0)


def einlage_einfarbig_tiefe(einsatz: Einsatz) -> float:
    """Tiefe der Schrift in der einfarbigen Fassung einer zweifarbigen Einlage (STL, STEP, Block 135): wie
    `drucken.fuer_drucker` beim Bin mindestens SCHRIFT_TIEFE_ALT_MM (flacher sähe man sie nicht), höchstens
    Farbschicht minus EINLAGE_REST_MM; gleich für jeden Drucker, damit STL und STEP dieselbe Einlage zeigen. Bei
    dünner Farbschicht entsprechend flacher (0,3 mm: 0,1 mm), bis 0,2 mm Farbschicht ohne Schrift."""
    dicke = max(einsatz.farbschicht_mm, 0.1)
    return max(min(max(einsatz.schrift_tiefe_mm, SCHRIFT_TIEFE_ALT_MM), dicke - EINLAGE_REST_MM), 0.0)


def einlage_schrift_farbig(einsatz: Einsatz) -> bool:
    """Ist Schrift in der Einlage zweifarbig gewollt? „zweifarbig gefüllt“, oder schon vor `drucken.fuer_drucker` so
    gewählt (`Einsatz.einlage_schrift_farbig`). Erhabene Schrift nie."""
    if einsatz.erhaben:
        return False
    if einsatz.einlage_schrift_farbig is not None:
        return bool(einsatz.einlage_schrift_farbig)
    return einsatz.schrift == SCHRIFT_ZWEIFARBIG


def einlage_schrift_art(einsatz: Einsatz) -> str:
    """Wie Schrift und Codes in einem farbigen Boden bei „Einlage separat“ gebaut werden (S99, Block 135), für den
    ganzen Einsatz gleich: EINLAGE_SCHRIFT_FARBIG bei „zweifarbig gefüllt“ (zweifarbige Einlage, die Schrift ist ein
    eigener Körper der Einlage in der Grundfarbe), EINLAGE_SCHRIFT_VERTIEFT bei „vertieft“ (in die Einlage vertieft,
    `einlage_schrift_tiefe`), EINLAGE_SCHRIFT_AUSGESPART bei erhabener Schrift (sie steht auf der ausgesparten Fläche
    im Bin) und als Rückfall, wenn die Einlage für vertiefte Schrift zu dünn ist (Befund „einlage_schrift_duenn“).
    Beide Geometriekerne, die Zapfenprüfung und die Befunde lesen nur diese Regel."""
    if einsatz.erhaben:
        return EINLAGE_SCHRIFT_AUSGESPART
    if einlage_schrift_farbig(einsatz):
        return EINLAGE_SCHRIFT_FARBIG
    if einlage_schrift_tiefe(einsatz) >= SCHRIFT_TIEFE_MIN_MM - _TOLERANZ_MM:
        return EINLAGE_SCHRIFT_VERTIEFT
    return EINLAGE_SCHRIFT_AUSGESPART


def schrift_ausgespart(einsatz: Einsatz, schilder: list[BeschriftungImBin], liste: list[Tasche],
                       stufen_liste: list[Stufe], mulden_liste: list[Mulde]) -> set[str]:
    """Bei „Einlage separat“: ids der Beschriftungen in einem farbigen Boden, die aus der Einlage ausgespart sind
    (Grundfarbe bündig wie beim zweifarbigen Druck; erhabene Schrift steht auf der ausgesparten Fläche). Seit Block 135
    nur noch bei erhabener Schrift und als Rückfall bei zu dünner Einlage (`einlage_schrift_art`); sonst steht die
    Schrift in der Einlage (`schrift_in_einlage`)."""
    if einlage_schrift_art(einsatz) != EINLAGE_SCHRIFT_AUSGESPART:
        return set()
    return schrift_im_farbboden(einsatz, schilder, liste, stufen_liste, mulden_liste)


def schrift_in_einlage(einsatz: Einsatz, schilder: list[BeschriftungImBin], liste: list[Tasche],
                       stufen_liste: list[Stufe], mulden_liste: list[Mulde]) -> set[str]:
    """Bei „Einlage separat“: ids der Beschriftungen in einem farbigen Boden, die Teil der Einlage sind (zweifarbig
    oder vertieft, Block 135); im Bin stehen sie nicht."""
    if einlage_schrift_art(einsatz) == EINLAGE_SCHRIFT_AUSGESPART:
        return set()
    return schrift_im_farbboden(einsatz, schilder, liste, stufen_liste, mulden_liste)


def einlage_schrift_befunde(einsatz: Einsatz, liste: list[Tasche], schilder: list[BeschriftungImBin],
                            stufen_liste: list[Stufe], mulden_liste: list[Mulde],
                            drucker_zweifarbig: bool | None = None) -> list[Befund]:
    """Hinweise zur Schrift in der Einlage (Block 135), nie rot: „einlage_zweifarbig“, wenn die Einlage zweifarbig
    wird und der Drucker (None: der Standarddrucker) einfarbig druckt; „einlage_schrift_duenn“, wenn vertiefte Schrift
    in der Einlage keinen Platz hat und deshalb ausgespart wird."""
    im_boden = schrift_im_farbboden(einsatz, schilder, liste, stufen_liste, mulden_liste)
    if not im_boden:
        return []
    zwei = _VORGABEN.zweifarbig if drucker_zweifarbig is None else drucker_zweifarbig
    art = einlage_schrift_art(einsatz)
    if art == EINLAGE_SCHRIFT_FARBIG and not zwei:
        return [Befund("einlage_zweifarbig", tx("befunde.einlage.zweifarbig"))]
    if art == EINLAGE_SCHRIFT_AUSGESPART and not einsatz.erhaben:
        return [Befund("einlage_schrift_duenn", tx(
            "befunde.einlage.schrift_duenn", dicke=sprache.zahl(max(einsatz.farbschicht_mm, 0.1), 2, kuerzen=True),
            minimum=sprache.zahl(SCHRIFT_TIEFE_MIN_MM + EINLAGE_REST_MM, 2, kuerzen=True)))]
    return []
