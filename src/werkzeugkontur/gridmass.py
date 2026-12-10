# SPDX-License-Identifier: GPL-3.0-or-later
"""Gridfinity-Maße und Parameter eines Bins ohne Geometriekern (Lastenheft der Suite S28 bis S30).

Maße nach der Originalspezifikation von Zack Freedman, siehe `gridfinity`. Dieses Modul lädt
build123d nicht und kann deshalb von der Oberfläche und vom Datenmodell sofort benutzt werden.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from .sprache import tx, zahl

# Raster
RASTER_MM = 42.0                 # Rastermaß einer Einheit
HOEHENEINHEIT_MM = 7.0           # Höhe einer Einheit
SPIEL_MM = 0.5                   # Bin ist um so viel kleiner als sein Raster
ECKRADIUS_MM = 3.75              # Außenradius des Bins oben am Fuß und an der Wand

# Fuß je Einheit: Profil als (Einzug von der Außenkante, Höhe), von unten nach oben.
# Stufen 0,8 mm 45°, 1,8 mm senkrecht, 2,15 mm 45°.
FUSS_PROFIL = ((2.95, 0.0), (2.15, 0.8), (2.15, 2.6), (0.0, 4.75))
FUSS_HOEHE_MM = 4.75

# Stapellippe: Profil der Innenseite als (Einzug von der Außenkante, Höhe über der Wandoberkante).
# Stufen 0,7 mm 45°, 1,8 mm senkrecht, 1,9 mm 45°; oben läuft die Lippe spitz aus.
LIPPE_PROFIL = ((2.6, 0.0), (1.9, 0.7), (1.9, 2.5), (0.0, 4.4))
LIPPE_HOEHE_MM = 4.4

# Löcher im Fuß: vier je Einheit, 8 mm von der Außenkante der Einheit (also ±13 mm von der Mitte)
LOCH_ABSTAND_RAND_MM = 8.0
MAGNET_DURCHMESSER_MM = 6.5
MAGNET_TIEFE_MM = 2.4
SCHRAUBE_DURCHMESSER_MM = 3.0
SCHRAUBE_TIEFE_MM = 6.0

# Boden unter Taschen: über der Oberkante des Fußprofils (darunter sind die Füße getrennt)
BODEN_STANDARD_MM = 2.0

# Bin mit Fächern (S51, S52a, Block 88): hohler Innenraum bis zum Boden, geteilt durch Trennwände
BIN_WAND_MM = 1.2                # Außenwand um den Innenraum
TRENNWAND_MM = 1.2               # Trennwand zwischen zwei Fächern
TRENNWAND_UNTER_LIPPE_MM = 1.0   # mit Lippe enden die Trennwände so weit unter der Wandoberkante
FACH_MIN_MM = 5.0                # Abstand der Mittellinien zweier Wände bzw. Wand zum Innenrand mindestens
FAECHER_STANDARD_HOEHE = 6       # Höhe in Einheiten ohne eigene Angabe (S52a)

# Überstand (S28a, Block 62, Block 69): Seiten eines Bins in der Draufsicht, gegen den Uhrzeigersinn (vorne ist −y)
SEITEN = ("vorne", "rechts", "hinten", "links")
UEBERSTAND_MAX_MM = 41.0         # weniger als eine Einheit: mehr wäre ein größerer Bin
# Unterseite des Überstands je Seite (Block 69): „Fuß“ setzt das Fußmuster im Raster fort und schneidet es am
# Außenrand senkrecht ab, „flach“ endet unten auf der Höhe des Fußprofils (0,1 mm über der Grundplatte)
FUSS = "fuss"
FLACH = "flach"
UNTERSEITEN = (FUSS, FLACH)
UEBERSTAND_FUSS_RUECK_MM = SPIEL_MM / 2   # geschnittener Fuß so weit hinter dem Außenrand (Spiel wie am Bin)
UEBERSTAND_FUSS_MIN_MM = 1.0     # schmaler (oben gemessen) bleibt der geschnittene Fuß weg

# Löcher im Fuß und in der Grundplatte nur mit so viel Wand zum Rand (S30, S43, Block 69)
LOCH_WAND_MM = 1.0

# Bauart (S28c, Block 146): Gridfinity mit Fuß und Raster oder flacher Einsatz mit freiem Maß in mm, glatter Unterseite
# ohne Fuß, ohne Stapellippe und ohne Überstand (für Schubladen ohne Grundplatte)
BAUART_GRIDFINITY = "gridfinity"
BAUART_FLACH = "flach"
BAUARTEN = (BAUART_GRIDFINITY, BAUART_FLACH)
FLACH_FASE_MM = 0.4              # Fase an der Unterkante des flachen Einsatzes gegen den Elefantenfuß
FLACH_MIN_MM = 10.0              # kleinstes Außenmaß und kleinste Höhe eines flachen Einsatzes
FLACH_MAX_MM = 1000.0
FLACH_RAND_MM = 6.0              # Automatik „Kontur + Rand“: so viel Rand um den Inhalt (Standard, einstellbar)
FLACH_RAND_MAX_MM = 50.0

# Magnete (S30a, Block 146): offen von unten eingeklebt oder eingedruckt (geschlossener Hohlraum, Druckpause)
MAGNET_OFFEN = "offen"
MAGNET_EINGEDRUECKT = "eingedrueckt"
MAGNET_ARTEN = (MAGNET_OFFEN, MAGNET_EINGEDRUECKT)
BODEN_UNTER_EINGEDRUECKT_MM = 0.6   # Material unter dem eingedruckten Magneten (Standard)
DECKE_MIN_MM = 0.6               # über dem Hohlraum mindestens so viel Material
SCHICHT_MM = 0.2                 # angenommene Schichthöhe (wie `drucken.SCHICHT_MM`)


def auf_schicht(z_mm: float, schicht_mm: float = SCHICHT_MM) -> float:
    """Auf das Schichtraster aufgerundet (bis 1e-6 darüber gilt als darauf)."""
    return round(math.ceil(z_mm / schicht_mm - 1e-6) * schicht_mm, 4)


def boden_unten_mm(bauart: str) -> float:
    """Höhe, auf der der Boden unter den Taschen beginnt: über dem Fußprofil (Gridfinity) oder auf dem Bett (flach)."""
    return 0.0 if bauart == BAUART_FLACH else FUSS_HOEHE_MM


class Lochmuster(Enum):
    ALLE = "alle"                # vier Löcher je Einheit
    ECKEN = "ecken"              # nur die vier äußersten Löcher des Bins


@dataclass
class Loecher:
    """Magnet- und Schraublöcher im Fuß (S30). Maße frei einstellbar."""

    magnete: bool = False
    schrauben: bool = False
    magnet_durchmesser_mm: float = MAGNET_DURCHMESSER_MM
    magnet_tiefe_mm: float = MAGNET_TIEFE_MM
    schraube_durchmesser_mm: float = SCHRAUBE_DURCHMESSER_MM
    schraube_tiefe_mm: float = SCHRAUBE_TIEFE_MM
    muster: Lochmuster = Lochmuster.ALLE
    # Block 146 (S30a): Magnete offen oder eingedruckt; eingedruckt schließt Schrauben aus (`schrauben_wirksam`)
    magnet_art: str = MAGNET_OFFEN
    boden_unter_magnet_mm: float = BODEN_UNTER_EINGEDRUECKT_MM

    @property
    def eingedrueckt(self) -> bool:
        """Magnete im geschlossenen Hohlraum (eingedruckt, Druckpause)?"""
        return self.magnete and self.magnet_art == MAGNET_EINGEDRUECKT

    @property
    def schrauben_wirksam(self) -> bool:
        """Schraublöcher werden gebaut: nicht bei eingedruckten Magneten (der Hohlraum ist geschlossen)."""
        return self.schrauben and not self.eingedrueckt

    def hohlraum_mm(self) -> tuple[float, float]:
        """Unter- und Oberkante (z) des Hohlraums eines eingedruckten Magneten, beide auf dem Schichtraster: unten
        `boden_unter_magnet_mm` aufgerundet, darüber so hoch wie `magnet_tiefe_mm` (die enthält das Spiel schon,
        2,4 mm für einen 2 mm hohen Magneten), aufgerundet. Standard: 0,6 bis 3,0 mm."""
        unten = auf_schicht(self.boden_unter_magnet_mm)
        return unten, auf_schicht(unten + self.magnet_tiefe_mm)

    def magnet_oberkante_mm(self) -> float:
        """Oberkante (z) des Magnetlochs: offen seine Tiefe, eingedruckt die Oberkante des Hohlraums."""
        return self.hohlraum_mm()[1] if self.eingedrueckt else self.magnet_tiefe_mm

    def loch_oberkante_mm(self) -> float:
        """Oberkante (z) des höchsten gebauten Lochs: Magnet offen seine Tiefe, eingedruckt die Oberkante des
        Hohlraums, Schrauben ihre Tiefe; 0 ohne Löcher."""
        hoehen = []
        if self.magnete:
            hoehen.append(self.magnet_oberkante_mm())
        if self.schrauben_wirksam:
            hoehen.append(self.schraube_tiefe_mm)
        return max(hoehen, default=0.0)


def pause_hoehe_mm(loecher: Loecher | None) -> float | None:
    """Höhe der Druckpause für eingedruckte Magnete (S30a): die Oberkante des Hohlraums auf dem Schichtraster. Die
    Pause kommt nach der Schicht, die dort endet, also vor der ersten Deckschicht (`drucken.pause_print_z`). None ohne
    eingedruckte Magnete."""
    if loecher is None or not loecher.eingedrueckt:
        return None
    return loecher.hohlraum_mm()[1]


def flach_lochpositionen(breite_mm: float, tiefe_mm: float, mitte: tuple[float, float] = (0.0, 0.0),
                         abstand_mm: float = LOCH_ABSTAND_RAND_MM,
                         durchmesser_mm: float = MAGNET_DURCHMESSER_MM) -> list[tuple[float, float]]:
    """Löcher eines flachen Einsatzes (S30a): nur in den vier Ecken, je eines `abstand_mm` von beiden Rändern, auch auf
    langen Seiten keine weiteren (Peter, 10.12.2026). Ist der Einsatz so schmal, dass zwei Ecklöcher
    (`durchmesser_mm`) keine LOCH_WAND_MM zwischen sich hätten, bleibt in dieser Richtung die Mitte."""
    hx, hy = breite_mm / 2 - abstand_mm, tiefe_mm / 2 - abstand_mm

    def stellen(halb: float) -> list[float]:
        if 2 * halb < durchmesser_mm + LOCH_WAND_MM - 1e-6:
            return [0.0]
        return [-halb, halb]

    mx, my = mitte
    return sorted({(round(mx + x, 6), round(my + y, 6)) for x in stellen(hx) for y in stellen(hy)})


@dataclass
class Schale:
    """Parameter eines Bins (S28 bis S30). Bauart flach (S28c, Block 146): Außenmaß `flach_aussen_mm` und Höhe
    `flach_hoehe_mm` frei in mm, ohne Fuß, Lippe und Überstand (beide werden im Konstruktor abgeschaltet); `breite`,
    `tiefe` und `hoehe` bleiben dann bei ihren Werten und zählen nicht."""

    breite: int = 1              # Einheiten in x
    tiefe: int = 1               # Einheiten in y
    hoehe: int = 3               # Einheiten zu 7 mm
    lippe: bool = True
    loecher: Loecher | None = None
    ueberstand: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)   # je Seite in der Reihenfolge SEITEN
    unterseite: tuple[str, str, str, str] = (FUSS, FUSS, FUSS, FUSS)       # je Seite FUSS oder FLACH (Block 69)
    # erhabene Schrift über der Oberkante (Block 70): zählt zur Gesamthöhe, ändert den Körper des Bins nicht
    erhebung_mm: float = field(default=0.0, compare=False)
    bauart: str = BAUART_GRIDFINITY
    flach_aussen_mm: tuple[float, float] = (0.0, 0.0)
    flach_hoehe_mm: float = 0.0

    def __post_init__(self) -> None:
        if self.breite < 1 or self.tiefe < 1 or self.hoehe < 1:
            raise ValueError(tx("schublade.gridmass.mindestens_eine_einheit"))
        if self.flach:
            if min(self.flach_aussen_mm) <= 0 or self.flach_hoehe_mm <= 0:
                raise ValueError(tx("schublade.gridmass.flach_mass"))
            self.lippe = False
            self.ueberstand = (0.0, 0.0, 0.0, 0.0)
            self.flach_aussen_mm = (float(self.flach_aussen_mm[0]), float(self.flach_aussen_mm[1]))
            self.flach_hoehe_mm = float(self.flach_hoehe_mm)
            return
        if self.hoehe * HOEHENEINHEIT_MM <= FUSS_HOEHE_MM:
            raise ValueError(tx("schublade.gridmass.hoeher_als_fuss"))

    @property
    def flach(self) -> bool:
        return self.bauart == BAUART_FLACH

    @property
    def boden_unten_mm(self) -> float:
        """Höhe, auf der der Boden unter den Taschen beginnt (`boden_unten_mm`)."""
        return boden_unten_mm(self.bauart)

    @property
    def aussen_mm(self) -> tuple[float, float]:
        if self.flach:
            return self.flach_aussen_mm
        return self.breite * RASTER_MM - SPIEL_MM, self.tiefe * RASTER_MM - SPIEL_MM

    @property
    def koerper_rahmen(self) -> tuple[float, float, float, float]:
        """Außenumriss samt Überstand als (x0, y0, x1, y1), Bin mittig um den Ursprung."""
        return koerper_rahmen(*self.aussen_mm, self.ueberstand)

    @property
    def mit_ueberstand(self) -> bool:
        return any(u > 0 for u in self.ueberstand)

    @property
    def oberkante_mm(self) -> float:
        """Höhe der Wandoberkante (ohne Lippe)."""
        if self.flach:
            return self.flach_hoehe_mm
        return self.hoehe * HOEHENEINHEIT_MM

    @property
    def gesamthoehe_mm(self) -> float:
        """Höchster Punkt: Oberkante plus Lippe oder erhabene Schrift, was höher ist (S27, S28)."""
        return self.oberkante_mm + max(LIPPE_HOEHE_MM if self.lippe else 0.0, self.erhebung_mm)

    def groesse_name(self, trenner: str = "x") -> str:
        """Größe für Datei- und Titelnamen: Gridfinity „2x1x3“ (Einheiten), flach „84x42x13mm“ (mm, Block 146); mit
        `trenner` " × " (Anzeige) „84 × 42 × 13 mm“, dann mit dem Dezimalzeichen der Sprache („83,5 × 42 × 13 mm“).
        Dateinamen behalten den Punkt („83.5x42x13mm“)."""
        if self.flach:
            b, t = self.aussen_mm
            anzeige = trenner.strip() != trenner
            werte = ((zahl(round(v, 1), 1, kuerzen=True) if anzeige else f"{round(v, 1):g}")
                     for v in (b, t, self.oberkante_mm))
            return trenner.join(werte) + (" mm" if anzeige else "mm")
        return trenner.join(str(v) for v in (self.breite, self.tiefe, self.hoehe))

    def zellmitten(self) -> list[tuple[float, float]]:
        """Mitten der Einheiten, Bin mittig um den Ursprung; flach keine (ohne Fuß)."""
        if self.flach:
            return []
        x0 = -(self.breite - 1) * RASTER_MM / 2
        y0 = -(self.tiefe - 1) * RASTER_MM / 2
        return [(x0 + i * RASTER_MM, y0 + j * RASTER_MM) for i in range(self.breite) for j in range(self.tiefe)]

    def lochpositionen(self) -> list[tuple[float, float]]:
        """Löcher unter den ganzen Einheiten (ohne den geschnittenen Fuß im Überstand); flach nur an den Ecken
        (`flach_lochpositionen`, das Lochmuster zählt dort nicht)."""
        if self.flach:
            l = self.loecher
            d = 0.0 if l is None else max(l.magnet_durchmesser_mm if l.magnete else 0.0,
                                          l.schraube_durchmesser_mm if l.schrauben_wirksam else 0.0)
            return flach_lochpositionen(*self.flach_aussen_mm, durchmesser_mm=d or MAGNET_DURCHMESSER_MM)
        d = RASTER_MM / 2 - LOCH_ABSTAND_RAND_MM
        alle = [(x + sx * d, y + sy * d) for x, y in self.zellmitten() for sx in (-1, 1) for sy in (-1, 1)]
        if self.loecher is None or self.loecher.muster is Lochmuster.ALLE:
            return alle
        xs, ys = [p[0] for p in alle], [p[1] for p in alle]
        return [p for p in alle if p[0] in (min(xs), max(xs)) and p[1] in (min(ys), max(ys))]

    def fuss_seiten(self) -> tuple[bool, bool, bool, bool]:
        """Je Seite (Reihenfolge SEITEN): bekommt der Überstand dort einen geschnittenen Fuß (`fuss_im_ueberstand`)?"""
        return tuple(fuss_im_ueberstand(u, art) for u, art in zip(self.ueberstand, self.unterseite))

    def fuss_rahmen(self) -> tuple[float, float, float, float]:
        """Grenze des geschnittenen Fußes (x0, y0, x1, y1): auf Seiten mit Fuß im Überstand UEBERSTAND_FUSS_RUECK_MM
        hinter dem Außenrand, sonst der Außenumriss."""
        x0, y0, x1, y1 = self.koerper_rahmen
        v, r, h, l = (UEBERSTAND_FUSS_RUECK_MM if f else 0.0 for f in self.fuss_seiten())
        return x0 + l, y0 + v, x1 - r, y1 - h

    def ueberstand_zellen(self) -> list[tuple[float, float]]:
        """Mitten der gedachten Einheiten unter dem Überstand, deren Fuß geschnitten weiterläuft (S28a, Block 69):
        ein Ring um den Bin auf den Seiten mit Fuß, in einer Ecke nur, wenn beide Seiten einen haben."""
        fv, fr, fh, fl = self.fuss_seiten()
        if not (fv or fr or fh or fl):
            return []
        x0 = -(self.breite - 1) * RASTER_MM / 2
        y0 = -(self.tiefe - 1) * RASTER_MM / 2
        spalten = ([-1] if fl else []) + list(range(self.breite)) + ([self.breite] if fr else [])
        zeilen = ([-1] if fv else []) + list(range(self.tiefe)) + ([self.tiefe] if fh else [])
        return [(x0 + i * RASTER_MM, y0 + j * RASTER_MM) for i in spalten for j in zeilen
                if not (0 <= i < self.breite and 0 <= j < self.tiefe)]

    def ueberstand_lochpositionen(self) -> list[tuple[float, float]]:
        """Löcher im geschnittenen Fuß: nur, wo sie ganz im Fuß liegen und LOCH_WAND_MM Wand zum Schnitt haben
        (`loch_drin`, dieselbe Regel wie bei der Grundplatte). Beim Muster „nur Ecken“ keine."""
        l = self.loecher
        if l is None or not (l.magnete or l.schrauben) or l.muster is Lochmuster.ECKEN:
            return []
        r = max(l.magnet_durchmesser_mm / 2 if l.magnete else 0.0,
                l.schraube_durchmesser_mm / 2 if l.schrauben_wirksam else 0.0)
        grenze = self.fuss_rahmen()
        d = RASTER_MM / 2 - LOCH_ABSTAND_RAND_MM
        return [(x + sx * d, y + sy * d) for x, y in self.ueberstand_zellen() for sx in (-1, 1) for sy in (-1, 1)
                if loch_drin(x + sx * d, y + sy * d, r, grenze)]

    def alle_lochpositionen(self) -> list[tuple[float, float]]:
        """Alle Löcher samt denen im geschnittenen Fuß (Stückliste, Körper)."""
        return self.lochpositionen() + self.ueberstand_lochpositionen()


def koerper_rahmen(breite_mm: float, tiefe_mm: float, ueberstand=(0.0, 0.0, 0.0, 0.0)
                   ) -> tuple[float, float, float, float]:
    """Rahmen (x0, y0, x1, y1) eines Bins mittig um den Ursprung mit Überstand je Seite (Reihenfolge SEITEN)."""
    v, r, h, l = ueberstand
    return -breite_mm / 2 - l, -tiefe_mm / 2 - v, breite_mm / 2 + r, tiefe_mm / 2 + h


def fuss_im_ueberstand(ueberstand_mm: float, unterseite: str = FUSS) -> bool:
    """Bekommt ein Überstand einen geschnittenen Fuß? Nur mit „Fuß“ und so breit, dass oben mindestens
    UEBERSTAND_FUSS_MIN_MM Fuß bleibt (der gedachte Fuß beginnt SPIEL_MM vor der Außenkante des Bins)."""
    breit = UEBERSTAND_FUSS_RUECK_MM + SPIEL_MM + UEBERSTAND_FUSS_MIN_MM
    return unterseite == FUSS and ueberstand_mm >= breit - 1e-9


def ueberstand_unterseite_mm() -> float:
    """Höhe der Unterseite des Überstands über dem Fuß und auf flachen Seiten (Block 69): die Oberkante des
    Fußprofils, 0,1 mm über der Oberkante der Grundplatte und ihrer Teilzellen."""
    return FUSS_HOEHE_MM


def loch_drin(x: float, y: float, r: float, grenze: tuple[float, float, float, float],
              wand_mm: float = LOCH_WAND_MM) -> bool:
    """Liegt ein Loch mit Radius `r` um (x, y) ganz im Rechteck `grenze` (x0, y0, x1, y1), mit `wand_mm` Wand zum
    Rand? Gemeinsame Regel für Kacheln der Grundplatte und den geschnittenen Fuß im Überstand."""
    x0, y0, x1, y1 = grenze
    w = r + wand_mm
    return x0 + w - 1e-6 <= x <= x1 - w + 1e-6 and y0 + w - 1e-6 <= y <= y1 - w + 1e-6


def einheiten_fuer(laenge_mm: float) -> int:
    """Kleinste Zahl Einheiten, deren Bin `laenge_mm` aufnimmt."""
    return max(1, math.ceil((laenge_mm + SPIEL_MM) / RASTER_MM - 1e-9))


def hoehe_fuer(taschentiefe_mm: float, boden_mm: float = BODEN_STANDARD_MM) -> int:
    """Kleinste Höhe in Einheiten für eine Tasche dieser Tiefe über einem Boden auf dem Fußprofil (S28)."""
    return max(1, math.ceil((FUSS_HOEHE_MM + boden_mm + taschentiefe_mm) / HOEHENEINHEIT_MM - 1e-9))


# Grundplatte (S40 bis S45): Aufnahmeprofil je Zelle als (Einzug von der Zellkante, Höhe), von unten nach oben.
# Gegenstück zum Fuß nach gridfinity-rebuilt-openscad (Baseplate-Profil): Stufen 0,7 mm 45°, 1,8 mm senkrecht,
# 2,15 mm 45°, zusammen 4,65 mm. Oben ist die Öffnung die volle Zelle von 42 mm mit 4 mm Eckenradius, konzentrisch
# zum Fuß (41,5 mm mit 3,75 mm). Steht der Fuß unten auf, bleiben 0,25 mm je Seite im senkrechten Teil und 0,35 mm
# auf den Schrägen; die Oberkante des Fußprofils (4,75 mm) liegt 0,1 mm über der Platte.
GRUNDPLATTE_PROFIL = ((2.85, 0.0), (2.15, 0.7), (2.15, 2.5), (0.0, 4.65))
GRUNDPLATTE_HOEHE_MM = 4.65
GRUNDPLATTE_ECKRADIUS_MM = 4.0
BODEN_UNTER_MAGNET_MM = 0.8          # Boden der Variante Magnete unter den Magnetlöchern
SENKUNG_DURCHMESSER_MM = 6.0         # Kopf einer Senkschraube M3, 90°
BODEN_SCHRAUBE_MIN_MM = 3.0          # Boden der Variante Schrauben mindestens

SCHLANK = "schlank"                  # Varianten der Grundplatte (S43)
MAGNETE = "magnete"
SCHRAUBEN = "schrauben"
VARIANTEN = (SCHLANK, MAGNETE, SCHRAUBEN)


def _mass(wert, standard: float, lo: float, hi: float) -> float:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not lo <= wert <= hi:
        return standard
    return float(wert)


@dataclass
class Grundplatte:
    """Einstellungen der Grundplatte einer Schublade (S43): Variante, Maße der Magnet- und Schraublöcher wie bei
    den Bins (S30). `extra` hält unbekannte Schlüssel. Die frühere Mindestbreite einer Teilzelle
    (`"teilzelle_min_mm"`, bis Block 73) wird beim Laden überlesen und nicht mehr geschrieben (S41a)."""

    variante: str = SCHLANK
    magnet_durchmesser_mm: float = MAGNET_DURCHMESSER_MM
    magnet_tiefe_mm: float = MAGNET_TIEFE_MM
    schraube_durchmesser_mm: float = SCHRAUBE_DURCHMESSER_MM
    senkung_durchmesser_mm: float = SENKUNG_DURCHMESSER_MM
    extra: dict = field(default_factory=dict)

    @property
    def boden_mm(self) -> float:
        """Boden unter dem Aufnahmeprofil: schlank ohne (unten offen), Magnete unter dem Loch, Schrauben mit Platz
        für die Senkung."""
        if self.variante == MAGNETE:
            return self.magnet_tiefe_mm + BODEN_UNTER_MAGNET_MM
        if self.variante == SCHRAUBEN:
            senkung = max(0.0, self.senkung_durchmesser_mm - self.schraube_durchmesser_mm) / 2
            return max(BODEN_SCHRAUBE_MIN_MM, senkung + 1.0)
        return 0.0

    @property
    def hoehe_mm(self) -> float:
        return self.boden_mm + GRUNDPLATTE_HOEHE_MM

    def nach_json(self) -> dict:
        return {**self.extra, "variante": self.variante,
                "magnet_durchmesser_mm": self.magnet_durchmesser_mm, "magnet_tiefe_mm": self.magnet_tiefe_mm,
                "schraube_durchmesser_mm": self.schraube_durchmesser_mm,
                "senkung_durchmesser_mm": self.senkung_durchmesser_mm}

    @classmethod
    def aus_json(cls, d) -> Grundplatte:
        """Ungültige Werte werden zum Standard; nie ein Fehler."""
        d = d if isinstance(d, dict) else {}
        bekannt = ("variante", "teilzelle_min_mm", "magnet_durchmesser_mm", "magnet_tiefe_mm",
                   "schraube_durchmesser_mm", "senkung_durchmesser_mm")
        schraube = _mass(d.get("schraube_durchmesser_mm"), SCHRAUBE_DURCHMESSER_MM, 1.0, 10.0)
        return cls(d.get("variante") if d.get("variante") in VARIANTEN else SCHLANK,
                   _mass(d.get("magnet_durchmesser_mm"), MAGNET_DURCHMESSER_MM, 1.0, 20.0),
                   _mass(d.get("magnet_tiefe_mm"), MAGNET_TIEFE_MM, 0.5, 10.0),
                   schraube,
                   max(schraube, _mass(d.get("senkung_durchmesser_mm"), SENKUNG_DURCHMESSER_MM, 1.0, 20.0)),
                   {k: v for k, v in d.items() if k not in bekannt})
