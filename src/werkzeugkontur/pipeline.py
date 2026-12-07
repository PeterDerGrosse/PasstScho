# SPDX-License-Identifier: GPL-3.0-or-later
"""Verbindet die Module zu einem Durchlauf: Bild -> entzerren -> erkennen -> Geometrie -> Export.

Die Oberfläche ruft nur diese Funktionen. Sie lassen sich ohne Oberfläche testen.
Drei Stufen, damit beim Verstellen eines Reglers nur das Nötige neu gerechnet wird:

    vorbereiten(pfad, referenz=...)     einmal je Bild: laden, entzerren, Hintergrund, Quadrat
    analysieren(vorbereitet, einst.)    bei jeder Reglerbewegung: Werkzeuge, Geometrie
                                        (Stufe GROB beim Ziehen, FEIN mit GrabCut nach dem Loslassen)
    exportieren(ergebnis, pfade)        auf Knopfdruck, je Format ein fertiger Pfad

Linienebene (Block 144): Ein Werkzeug kann neben der Tasche eine zweite Ebene haben, die Linie (`Linienebene`, in
`Vorbereitet.linien`, verankert an einem Punkt im Werkzeug der Tasche). Sie hat eigene Regler, eine eigene
Pinselkorrektur (`Vorbereitet.korrektur_linie`, `<Foto>.korrektur_linie.png`), eine eigene Hand-Kontur und Achse.
Ihr Offset-Regler wirkt nach innen (Einzug, `LINIE_OFFSET_RICHTUNG`).
`analysieren` rechnet sie nach der Tasche mit denselben Schritten und hängt sie als `WerkzeugErgebnis.linie` an das
Werkzeug der Tasche. Zur Linie gehört, was ihre Maske im Bereich des Werkzeugs (`korrektur.werkzeug_bereich`) zeigt und
überwiegend in der Tasche liegt (`LINIE_ANTEIL_MIN`); bleiben danach mehrere Teile, gilt das größte. Ohne Linienebenen
rechnet `analysieren` genau wie vorher.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from typing import NamedTuple
from enum import Enum
from pathlib import Path

import cv2
import numpy as np

from . import PX_PRO_MM, QUADRAT_SOLL_MM
from .entzerrung import (
    Entzerrt,
    KeinQuadratGefunden,
    Referenz,
    Strecke,
    px_pro_mm_im_foto,
    skalieren_ueber_strecke,
    bild_laden,
    blattecken_finden,
    entzerren,
    entzerren_ueber_quadrat,
    skalieren_ueber_quadrat,
)
from .erkennung import (
    QUADRAT_SPERRZONE_MM,
    RANDSTREIFEN_MM,
    UMRISS_STANDARD_MM,
    Hinweise,
    Parameter,
    auf_blatt,
    Quadrat,
    Werkzeug,
    hintergrund_schaetzen,
    empfindlichkeit_schaetzen,
    hinweise_rechnen,
    papier_ausgleichen,
    quadrat_finden,
    umriss_schliessen,
    werkzeuge_finden,
    werkzeugmaske,
)
from .export import ExportInhalt, dxf_schreiben, linien_layer, svg_schreiben
from .geometrie import (
    Abmessungen, Darstellung, Kontur, Segment, abmessungen, kontur_abtasten, kontur_gueltig, kontur_kopie,
    mm_nach_px, offset_punkte, px_nach_mm, selbstschnitte, vereinfachen,
)
from .korrektur import Korrektur, umfeld_maske, werkzeug_bereich, werkzeug_bereich_ausschnitt
from .symmetrie import Symmetrie, kontur_spiegeln, symmetrie_fuer
from . import verfeinerung
from .sprache import tx, zahl


class Stufe(Enum):
    """Wie weit `analysieren` rechnet: GROB ist die Kantenmethode, FEIN zusätzlich GrabCut (F51, F56)."""

    GROB = "grob"
    FEIN = "fein"


TOLERANZ_MIN_MM = 0.1      # feinere Vereinfachung erzeugt Tausende Konturpunkte (3D-Körper hingen daran)


@dataclass
class Einstellungen:
    """Alle Regler und Schalter der Oberfläche (Lastenheft 3.3 bis 3.6, 3.10)."""

    referenz: Referenz = Referenz.A4        # woher Entzerrung und Maßstab kommen
    quadrat_verwenden: bool = True          # Kalibrierquadrat suchen und als Kontrolle messen (bei Referenz QUADRAT immer)
    quadrat_soll_mm: float = QUADRAT_SOLL_MM
    empfindlichkeit: float = 0.5
    mindestflaeche_mm2: float = 25.0
    innenkonturen: bool = False
    luecken_schliessen_mm: float = 0.0
    helligkeit_an: bool = False             # Helligkeitsbereich als Werkzeug werten (F52)
    helligkeit_von: float = 0.0             # Bereich als Anteil der Papierhelligkeit
    helligkeit_bis: float = 0.6
    pinsel_mm: float = 2.0
    toleranz_mm: float = 0.5
    offset_mm: float = 0.0
    umriss_schliessen_mm: float = UMRISS_STANDARD_MM   # Einbuchtungen bis zu dieser Breite überbrücken (F57)
    darstellung: Darstellung = Darstellung.GEOMETRIE
    dxf_exportieren: bool = True
    svg_exportieren: bool = False

    def parameter(self) -> Parameter:
        return WerkzeugEinstellungen.aus(self).parameter(self.mindestflaeche_mm2)


# Regler, die ein Werkzeug für sich allein haben kann (F49).
FELDER_WERKZEUG = ("empfindlichkeit", "luecken_schliessen_mm", "helligkeit_an", "helligkeit_von", "helligkeit_bis",
                   "innenkonturen", "toleranz_mm", "offset_mm", "darstellung", "umriss_schliessen_mm")


@dataclass
class WerkzeugEinstellungen:
    """Regler eines einzelnen Werkzeugs (F49): die Teilmenge der Einstellungen, die je Werkzeug gelten kann."""

    empfindlichkeit: float = 0.5
    luecken_schliessen_mm: float = 0.0
    helligkeit_an: bool = False
    helligkeit_von: float = 0.0
    helligkeit_bis: float = 0.6
    innenkonturen: bool = False
    toleranz_mm: float = 0.5
    offset_mm: float = 0.0
    umriss_schliessen_mm: float = UMRISS_STANDARD_MM   # Einbuchtungen bis zu dieser Breite überbrücken (F57)
    darstellung: Darstellung = Darstellung.GEOMETRIE

    @classmethod
    def aus(cls, einstellungen: Einstellungen) -> "WerkzeugEinstellungen":
        return cls(**{name: getattr(einstellungen, name) for name in FELDER_WERKZEUG})

    def anwenden(self, einstellungen: Einstellungen) -> None:
        for name in FELDER_WERKZEUG:
            setattr(einstellungen, name, getattr(self, name))

    def parameter(self, mindestflaeche_mm2: float) -> Parameter:
        von, bis = (self.helligkeit_von, self.helligkeit_bis) if self.helligkeit_an else (0.0, 0.0)
        return Parameter(self.empfindlichkeit, mindestflaeche_mm2, self.innenkonturen,
                         self.luecken_schliessen_mm, von, bis)


@dataclass
class Profil:
    """Eigene Regler eines Werkzeugs, verankert an einem Punkt darin.

    Werkzeuge werden bei jedem Durchlauf neu gefunden und ihre Reihenfolge kann sich ändern;
    der Punkt findet das Werkzeug wieder. Liegt er in keinem Werkzeug mehr, ruht das Profil.
    """

    punkt: tuple[float, float]
    einstellungen: WerkzeugEinstellungen

    def kopie(self) -> "Profil":
        return Profil(self.punkt, replace(self.einstellungen))


def profil_fuer(profile: list[Profil], kontur: np.ndarray) -> Profil | None:
    """Das erste Profil, dessen Punkt in der Kontur liegt (Rand zählt mit)."""
    for profil in profile:
        if cv2.pointPolygonTest(kontur, (float(profil.punkt[0]), float(profil.punkt[1])), False) >= 0:
            return profil
    return None


@dataclass
class Handkontur:
    """Von Hand angepasste fertige Kontur eines Werkzeugs (Feinschliff, F59), verankert wie ein Profil.

    Sie ersetzt die gerechnete Kontur samt Offset und Vereinfachung; spätere Regler ändern sie nicht.
    Pinselstriche, die nach ihr gemalt sind und sie berühren, kommen dazu (Block 95a): `pinsel_stand`
    ist die Pinselmaske (Korrektur.stand(), im Bezugsraster) zu dem Zeitpunkt, als die Kontur gesetzt wurde; was danach
    gemalt ist, erweitert sie. None: Pinselstriche zählen nicht. Die Maske wird nie verändert, nur ersetzt.
    """

    punkt: tuple[float, float]
    kontur: Kontur
    pinsel_stand: np.ndarray | None = field(default=None, compare=False, repr=False)

    def kopie(self) -> "Handkontur":
        return Handkontur(self.punkt, kontur_kopie(self.kontur), self.pinsel_stand)


# Raster für die Vereinigung von Hand-Kontur und Pinselstrichen: doppelt so fein wie das Bild.
_HAND_RASTER = 2


def handkontur_mit_pinsel(hand: Handkontur, korrektur: Korrektur, hoehe_px: int, offset_mm: float,
                          toleranz_mm: float, darstellung: Darstellung) -> tuple[Kontur, np.ndarray | None]:
    """Hand-Kontur samt den Pinselstrichen, die nach ihr gemalt sind und an sie grenzen (Block 95a).

    Die Striche wachsen um den Offset, den die Hand-Kontur schon enthält (negativ, beim Einzug der Linie: sie
    schrumpfen). Liefert die wirksame Kontur
    und ihren Umriss in Bildpixeln; ohne solche Striche die Hand-Kontur unverändert und None (die Punkte,
    die der Feinschliff über ihren Index anspricht, bleiben dann, wo sie sind).
    """
    # Stand und Maske mit derselben Abtastung aus dem Bezugsraster: gleich bleibt gleich, bei jedem Maßstab (F60)
    stand, pinsel = korrektur.im_raster(hand.pinsel_stand), korrektur.werkzeug
    if stand is None:
        return kontur_kopie(hand.kontur), None
    neu = (pinsel > 0) & (stand == 0)
    belegt = cv2.findNonZero(neu.astype(np.uint8))
    if belegt is None:
        return kontur_kopie(hand.kontur), None
    f = _HAND_RASTER
    umriss = mm_nach_px(kontur_abtasten(hand.kontur), hoehe_px)
    rand = int(np.ceil(max(offset_mm, 0.0) * PX_PRO_MM)) + 2
    sx, sy, sb, sh = cv2.boundingRect(belegt)
    x0 = max(0, int(min(np.floor(umriss[:, 0].min()), sx)) - rand)
    y0 = max(0, int(min(np.floor(umriss[:, 1].min()), sy)) - rand)
    x1 = min(pinsel.shape[1], int(max(np.ceil(umriss[:, 0].max()) + 1, sx + sb)) + rand)
    y1 = min(pinsel.shape[0], int(max(np.ceil(umriss[:, 1].max()) + 1, sy + sh)) + rand)
    ursprung = np.array([x0, y0], dtype=float)
    hand_fl = np.zeros(((y1 - y0) * f, (x1 - x0) * f), np.uint8)
    cv2.fillPoly(hand_fl, [np.round((umriss - ursprung + 0.5) * f - 0.5).astype(np.int32)], 255)
    zusatz = cv2.resize(neu[y0:y1, x0:x1].astype(np.uint8) * 255, (hand_fl.shape[1], hand_fl.shape[0]),
                        interpolation=cv2.INTER_NEAREST)
    if offset_mm > 0:
        r = int(round(offset_mm * PX_PRO_MM * f))
        zusatz = cv2.dilate(zusatz, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    elif offset_mm < 0:                       # Einzug der Linienebene (Block 144): die Striche schrumpfen mit
        r = int(round(-offset_mm * PX_PRO_MM * f))
        zusatz = cv2.erode(zusatz, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    hand_rand = cv2.dilate(hand_fl, np.ones((3, 3), np.uint8))     # Rasterrauschen am Rand zählt nicht
    if not (zusatz & ~hand_rand).any():
        return kontur_kopie(hand.kontur), None
    # Nur Striche, die die Hand-Kontur berühren: das Teilstück, das am meisten von ihr enthält.
    anzahl, teile = cv2.connectedComponents(hand_fl | zusatz, connectivity=8)
    treffer = np.bincount(teile[hand_fl > 0].ravel(), minlength=anzahl)
    treffer[0] = 0
    flaeche = np.where(teile == int(np.argmax(treffer)), 255, 0).astype(np.uint8)
    if not (flaeche & ~hand_rand).any():
        return kontur_kopie(hand.kontur), None
    konturen, _ = cv2.findContours(flaeche, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    groesste = max(konturen, key=cv2.contourArea).reshape(-1, 2).astype(float)
    umriss_px = (groesste + 0.5) / f - 0.5 + ursprung
    toleranz = max(toleranz_mm, TOLERANZ_MIN_MM)
    # Segmente, an die kein Strich reicht, bleiben genau, wie sie sind; nur die berührten ersetzt der neue Umriss.
    # Gefüllt: Überbrückt ein Strich eine Bucht, zählt die eingeschlossene Bucht als dazugekommen.
    gefuellt = np.zeros_like(flaeche)
    cv2.drawContours(gefuellt, [groesste.astype(np.int32).reshape(-1, 1, 2)], -1, 255, cv2.FILLED)
    betroffen = cv2.dilate(gefuellt & ~hand_fl, np.ones((7, 7), np.uint8))

    def unberuehrt(seg: Segment) -> bool:
        p = mm_nach_px(_segment_abtasten(seg), hoehe_px)
        q = np.round((p - ursprung + 0.5) * f - 0.5).astype(int)
        drin = (q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < betroffen.shape[1]) & (q[:, 1] < betroffen.shape[0])
        return not betroffen[q[drin, 1], q[drin, 0]].any()

    kontur = _umriss_einsetzen(hand.kontur, [unberuehrt(seg) for seg in hand.kontur.segmente],
                               px_nach_mm(umriss_px, hoehe_px), toleranz)
    if kontur is None:
        kontur = vereinfachen(px_nach_mm(umriss_px, hoehe_px), toleranz, darstellung)
    return kontur, umriss_px


def _segment_abtasten(seg: Segment, schritt_mm: float = 0.1) -> np.ndarray:
    """Punkte entlang eines Segments samt beider Enden."""
    if seg.ist_bogen:
        punkte = kontur_abtasten(Kontur([seg]), schritt_mm)
        return np.vstack([punkte, [seg.ende]])
    start, ende = np.asarray(seg.start, float), np.asarray(seg.ende, float)
    n = max(2, int(np.linalg.norm(ende - start) / schritt_mm) + 1)
    return start + np.linspace(0.0, 1.0, n)[:, None] * (ende - start)


def _umriss_einsetzen(kontur: Kontur, bleibt: list[bool], umriss_mm: np.ndarray, toleranz_mm: float) -> Kontur | None:
    """Ersetzt jede Folge nicht bleibender Segmente durch das Stück des Umrisses zwischen ihren Enden.

    Der Umriss ist vereinfacht als Polygonzug eingesetzt. None, wenn das nicht sauber geht (alles berührt,
    Selbstschnitt): dann vereinfacht der Aufrufer den ganzen Umriss.
    """
    segmente, n = kontur.segmente, len(kontur.segmente)
    if all(bleibt) or not any(bleibt) or len(umriss_mm) < 3:
        return None
    umriss = np.asarray(umriss_mm, float)

    def flaeche(p: np.ndarray) -> float:
        return float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))

    if (flaeche(kontur_abtasten(kontur)) > 0) != (flaeche(umriss) > 0):
        umriss = umriss[::-1]
    erster = next(i for i in range(n) if bleibt[i])
    neu: list[Segment] = []
    i = 0
    while i < n:
        k = (erster + i) % n
        if bleibt[k]:
            neu.append(replace(segmente[k]))
            i += 1
            continue
        j = i
        while j < n and not bleibt[(erster + j) % n]:
            j += 1
        p_start = np.asarray(segmente[k].start, float)
        p_ende = np.asarray(segmente[(erster + j - 1) % n].ende, float)
        a = int(np.argmin(np.linalg.norm(umriss - p_start, axis=1)))
        b = int(np.argmin(np.linalg.norm(umriss - p_ende, axis=1)))
        stueck = np.roll(umriss, -a, axis=0)[:(b - a) % len(umriss) + 1]
        if len(stueck) < 2:
            return None
        zug = cv2.approxPolyDP(stueck.astype(np.float32).reshape(-1, 1, 2), float(toleranz_mm), False)
        zug = zug.reshape(-1, 2).astype(float)
        zug[0], zug[-1] = p_start, p_ende
        neu.extend(Segment(tuple(map(float, zug[m])), tuple(map(float, zug[m + 1]))) for m in range(len(zug) - 1))
        i = j
    ergebnis = Kontur(neu)
    return ergebnis if kontur_gueltig(ergebnis) else None


@dataclass
class Linienebene:
    """Linienebene eines Werkzeugs (Block 144): eigene Regler, Hand-Kontur und Achse, verankert wie ein Profil an einem
    Punkt im Werkzeug der Tasche (Pixel). `hand.pinsel_stand` gehört zur Linienkorrektur, `symmetrie.punkt` zählt
    nicht: Hand-Kontur und Achse gelten für die Linie des Werkzeugs, in dem `punkt` liegt."""

    punkt: tuple[float, float]
    einstellungen: WerkzeugEinstellungen
    hand: Handkontur | None = None
    symmetrie: Symmetrie | None = None
    # Pixelumriss der zuletzt gerechneten Linie (ohne Einzug). Fällt der Anker später neben jedes Werkzeug, ordnet
    # `_linien_neu_verankern` die Ebene darüber wieder zu. Kein Teil des Zustands im Vergleich.
    zuletzt_px: np.ndarray | None = field(default=None, compare=False, repr=False)

    def kopie(self) -> "Linienebene":
        return Linienebene(self.punkt, replace(self.einstellungen), None if self.hand is None else self.hand.kopie(),
                           None if self.symmetrie is None else self.symmetrie.kopie(),
                           None if self.zuletzt_px is None else self.zuletzt_px.copy())

    def verankern(self, punkt: tuple[float, float]) -> None:
        """Anker (samt Anker von Hand-Kontur und Achse) auf `punkt` setzen."""
        self.punkt = punkt
        if self.hand is not None:
            self.hand.punkt = punkt
        if self.symmetrie is not None:
            self.symmetrie.punkt = punkt


def linie_fuer(linien: list[Linienebene], kontur: np.ndarray) -> Linienebene | None:
    """Die erste Linienebene, deren Punkt in der Pixelkontur des Werkzeugs (der Tasche) liegt."""
    for linie in linien:
        if cv2.pointPolygonTest(kontur, (float(linie.punkt[0]), float(linie.punkt[1])), False) >= 0:
            return linie
    return None


def handkontur_fuer(handkonturen: list[Handkontur], kontur: np.ndarray) -> Handkontur | None:
    """Die erste Handkontur, deren Punkt in der Pixelkontur des Werkzeugs liegt."""
    for hand in handkonturen:
        if cv2.pointPolygonTest(kontur, (float(hand.punkt[0]), float(hand.punkt[1])), False) >= 0:
            return hand
    return None


@dataclass
class Werkzeugname:
    """Eigener Name eines Werkzeugs aus der Erfassung, verankert wie ein Profil."""

    punkt: tuple[float, float]
    name: str


def name_fuer(namen: list[Werkzeugname], kontur: np.ndarray) -> Werkzeugname | None:
    """Der erste Name, dessen Punkt in der Pixelkontur des Werkzeugs liegt."""
    for n in namen:
        if cv2.pointPolygonTest(kontur, (float(n.punkt[0]), float(n.punkt[1])), False) >= 0:
            return n
    return None


def punkt_im_werkzeug(kontur: np.ndarray) -> tuple[float, float]:
    """Ein Punkt sicher im Inneren: der Schwerpunkt, sonst der Punkt mit dem größten Abstand zum Rand."""
    punkte = np.asarray(kontur).reshape(-1, 2)
    mitte = punkte.mean(axis=0)
    if cv2.pointPolygonTest(kontur, (float(mitte[0]), float(mitte[1])), False) > 0:
        return float(mitte[0]), float(mitte[1])
    return pol_im_werkzeug(kontur)


def pol_im_werkzeug(kontur: np.ndarray) -> tuple[float, float]:
    """Der Punkt mit dem größten Abstand zum Rand der Pixelkontur (Pol der Unzugänglichkeit, auf ganze Pixel)."""
    punkte = np.asarray(kontur).reshape(-1, 2)
    x, y, b, h = cv2.boundingRect(punkte.astype(np.int32))
    maske = np.zeros((h + 2, b + 2), dtype=np.uint8)
    cv2.drawContours(maske, [punkte.astype(np.int32) - (x - 1, y - 1)], -1, 255, cv2.FILLED)
    abstand = cv2.distanceTransform(maske, cv2.DIST_L2, 3)
    iy, ix = np.unravel_index(int(np.argmax(abstand)), abstand.shape)
    return float(ix + x - 1), float(iy + y - 1)


@dataclass
class Vorbereitet:
    pfad: Path
    entzerrt: Entzerrt
    erkennungsbild: np.ndarray         # entzerrt.bild
    hintergrund: np.ndarray
    grau: np.ndarray                   # erkennungsbild als Graubild mit ausgeglichenem Papier (PAPIER_GRAU)
    quadrat: Quadrat | None
    korrektur: Korrektur
    warnungen: list[str] = field(default_factory=list)
    profile: list[Profil] = field(default_factory=list)                  # eigene Regler je Werkzeug (F49)
    handkonturen: list[Handkontur] = field(default_factory=list)         # Feinschliff je Werkzeug (F59)
    symmetrien: list[Symmetrie] = field(default_factory=list)            # Spiegelachse je Werkzeug (Block 142)
    namen: list[Werkzeugname] = field(default_factory=list)              # eigene Namen aus der Erfassung
    hinweise: Hinweise | None = None   # Karten für werkzeugmaske; None: werkzeugmaske rechnet sie selbst
    cache_fein: dict = field(default_factory=dict)   # GrabCut-Ergebnisse je Werkzeug (verfeinerung)
    empfindlichkeit_vorschlag: float | None = None   # Startwert aus dem Scan (auto_empfindlichkeit), sonst None
    empfindlichkeit_kurve: list = field(default_factory=list)   # (s, Anzahl, Fläche mm²) des Scans
    scan_laufzeit: float = 0.0         # Sekunden für den Scan
    original: np.ndarray | None = field(default=None, repr=False)   # Foto, nur beim eigenen Maßstab (F60)
    strecke: Strecke | None = None     # eigener Maßstab: Bezugsstrecke in Pixeln des Fotos
    strecke_mm: float | None = None    # und ihre Länge; beides gehört zum Foto (F60)
    foto_form: tuple[int, ...] = ()    # Höhe, Breite (, Kanäle) des Fotos nach der EXIF-Drehung
    # Größe des Bildes beim letzten gültigen Maßstab, None solange es keinen gab (F60)
    raster_form: tuple[int, int] | None = None
    # per Klick gewähltes Quadrat (F10) als Punkt im Foto: bleibt über Maßstabswechsel und „Maßstab fehlt“ (F60)
    quadrat_klick: tuple[float, float] | None = None
    # Linienebene (Block 144): Pinselstriche aller Linien dieses Fotos, None bis zum ersten Gebrauch (`linienkorrektur`)
    korrektur_linie: Korrektur | None = None
    linien: list[Linienebene] = field(default_factory=list)              # Linienebene je Werkzeug
    # Zwischenspeicher je Ebene (Block 144 Teil D): Ergebnis der Taschen und je Linienebene, damit eine Änderung an
    # einer Ebene die andere nicht neu rechnet (`_TaschenStand`, `_LinienStand`)
    cache_ebenen: dict = field(default_factory=dict, repr=False, compare=False)

    def linienkorrektur(self) -> Korrektur:
        """Korrektur der Linienebene; ohne geladene Datei eine leere im Raster der Taschenkorrektur."""
        if self.korrektur_linie is None or self.korrektur_linie.bezug_form != self.korrektur.bezug_form:
            self.korrektur_linie = self.korrektur.leere_kopie()
        return self.korrektur_linie

    @property
    def massstab_fehlt(self) -> bool:
        """Eigener Maßstab ohne Strecke oder Länge (F60): Foto unverändert, keine Erkennung, kein Maß."""
        return self.entzerrt.quelle == "ohne_massstab"

    def korrektur_speichern(self) -> None:
        if self.raster_form is None:
            return                     # noch nie ein Maßstab: nichts gemalt, die Datei bleibt, wie sie ist
        self.korrektur.speichern(Korrektur.dateipfad(self.pfad))
        if self.korrektur_linie is not None:
            self.korrektur_linie.speichern(Korrektur.dateipfad_linie(self.pfad))


@dataclass
class WerkzeugErgebnis:
    werkzeug: Werkzeug
    roh_mm: np.ndarray                 # dichte Außenkontur in mm, ohne Offset
    kontur: Kontur                     # fertig: Offset und Vereinfachung
    rohkontur: Kontur                  # vereinfacht, ohne Offset
    innen: list[Kontur]                # fertige Innenkonturen (nur mit Schalter)
    abmessungen: Abmessungen
    einstellungen: WerkzeugEinstellungen   # die Regler, die für dieses Werkzeug galten
    profil: Profil | None = None           # gesetzt, wenn es eigene Regler sind
    aussen_fein_px: np.ndarray | None = None   # Außenkontur nach dem Kantennachzug (float, Pixel), Grundlage von roh_mm
    hand: Handkontur | None = None             # gesetzt, wenn die Kontur von Hand angepasst ist (F59)
    symmetrie: Symmetrie | None = None         # gesetzt, wenn die Kontur an einer Achse gespiegelt ist (Block 142)
    # Linienebene (Block 144), nur am Werkzeug der Tasche: `linienebene` ist gesetzt, sobald es eine gibt, `linie` ist
    # ihr Ergebnis (None, wenn nichts gefunden wurde). `linie_hinweise` sind Kennungen für die Oberfläche
    # (LINIE_NICHT_GEFUNDEN, LINIE_ZERFALLEN, LINIE_SYMMETRIE, LINIE_SCHLEIFEN); sie stehen nicht in den Warnungen.
    linie: "WerkzeugErgebnis | None" = None
    linienebene: Linienebene | None = None
    linie_hinweise: list[str] = field(default_factory=list)

    @property
    def aktiv(self) -> bool:
        return self.werkzeug.aktiv


@dataclass
class Ergebnis:
    vorbereitet: Vorbereitet
    einstellungen: Einstellungen
    maske: np.ndarray
    werkzeuge: list[WerkzeugErgebnis]
    warnungen: list[str]
    stufe: Stufe = Stufe.FEIN
    laufzeit_fein: float = 0.0         # Sekunden für den Feinabgleich (0 bei GROB)
    laufzeit_nachzug: float = 0.0      # Sekunden für den Kantennachzug (beide Stufen)
    laufzeit_vereinfachen: float = 0.0  # Sekunden für Offset und Vereinfachung aller Konturen
    # Linienebenen, deren Anker in keinem Werkzeug der Tasche mehr liegt (Block 144); die Oberfläche warnt damit
    linien_verwaist: list[Linienebene] = field(default_factory=list)

    @property
    def aktive(self) -> list[WerkzeugErgebnis]:
        return [w for w in self.werkzeuge if w.aktiv]


def vorbereiten(pfad: str | Path, quadrat_soll_mm: float = QUADRAT_SOLL_MM,
                referenz: Referenz = Referenz.A4,
                quadrat_verwenden: bool = True, auto_empfindlichkeit: bool = False,
                strecke: Strecke | None = None, strecke_mm: float | None = None) -> Vorbereitet:
    """Einmal je Bild: laden, entzerren, Hintergrund schätzen, Quadrat suchen.

    referenz bestimmt, woher Entzerrung und Maßstab kommen (Lastenheft 3.10):
    A4: Blattecken, Rückfall auf das Quadrat. QUADRAT: Bild bleibt wie fotografiert, nur der Maßstab aus dem Quadrat.
    EIGEN (F60): nur der Maßstab aus `strecke` (Pixel des Fotos) und `strecke_mm`; fehlt eins, bleibt das Foto
    unverändert und es wird nichts erkannt (`massstab_fehlt`).
    Das Quadrat ist bei A4 und EIGEN eine freiwillige Kontrolle (quadrat_verwenden).
    Gespeicherte Korrekturen werden geladen, wenn sie zur Bildgröße passen.
    auto_empfindlichkeit: tastet die Empfindlichkeit ab und legt den Startwert in
    `empfindlichkeit_vorschlag` (Lastenheft F13); kostet je Bild etwa 1 bis 1,5 s.
    """
    pfad = Path(pfad)
    bild = bild_laden(pfad)
    warnungen: list[str] = []
    if referenz is Referenz.EIGEN:
        entzerrt = _entzerren_ueber_strecke(bild, strecke, strecke_mm)
    else:
        entzerrt = _entzerren_nach_referenz(bild, referenz, quadrat_soll_mm, warnungen)
    hintergrund, grau, quadrat, korrektur = _ohne_erkennung(entzerrt)
    vorbereitet = Vorbereitet(pfad, entzerrt, entzerrt.bild, hintergrund, grau, quadrat, korrektur, warnungen,
                              original=bild if referenz is Referenz.EIGEN else None)
    vorbereitet.foto_form = tuple(bild.shape)
    if referenz is Referenz.EIGEN:
        vorbereitet.strecke, vorbereitet.strecke_mm = strecke, strecke_mm
        # Pinselstriche liegen im Raster des Fotos, unabhängig vom Maßstab (F60)
        vorbereitet.korrektur = Korrektur.laden(Korrektur.dateipfad(pfad), *bild.shape[:2])
        vorbereitet.korrektur_linie = Korrektur.laden(Korrektur.dateipfad_linie(pfad), *bild.shape[:2])
    if vorbereitet.massstab_fehlt:
        return vorbereitet
    vorbereitet.raster_form = tuple(entzerrt.bild.shape[:2])
    _erkennung_vorbereiten(vorbereitet, quadrat_verwenden or referenz is Referenz.QUADRAT)
    if vorbereitet.quadrat is None and referenz is Referenz.QUADRAT:
        warnungen.append(tx("erkennung.warnung.quadrat_nicht_wiedergefunden"))
    hoehe, breite = entzerrt.bild.shape[:2]
    if referenz is Referenz.EIGEN:
        vorbereitet.korrektur.groesse_setzen(hoehe, breite)
        vorbereitet.korrektur_linie.groesse_setzen(hoehe, breite)
    else:
        vorbereitet.korrektur = Korrektur.laden(Korrektur.dateipfad(pfad), hoehe, breite)
        vorbereitet.korrektur_linie = Korrektur.laden(Korrektur.dateipfad_linie(pfad), hoehe, breite)
    if auto_empfindlichkeit:
        empfindlichkeit_scannen(vorbereitet)
    return vorbereitet


def empfindlichkeit_scannen(vorbereitet: Vorbereitet) -> None:
    """Startwert der Empfindlichkeit (F13) nach `empfindlichkeit_vorschlag`."""
    start = time.perf_counter()
    vorbereitet.empfindlichkeit_vorschlag, vorbereitet.empfindlichkeit_kurve = empfindlichkeit_schaetzen(
        vorbereitet.erkennungsbild, vorbereitet.hinweise, vorbereitet.korrektur, vorbereitet.quadrat)
    vorbereitet.scan_laufzeit = time.perf_counter() - start


def _ohne_erkennung(entzerrt: Entzerrt) -> tuple:
    """Platzhalter für Hintergrund, Graubild, Quadrat und Korrektur, solange nichts erkannt wird."""
    hoehe, breite = entzerrt.bild.shape[:2]
    return np.zeros((1, 1), dtype=np.uint8), np.zeros((1, 1), dtype=np.uint8), None, Korrektur(hoehe, breite)


def _erkennung_vorbereiten(v: Vorbereitet, quadrat_suchen: bool) -> None:
    """Hintergrund, Hinweise und Quadrat zum Bild von `v.entzerrt` rechnen."""
    erkennungsbild = v.entzerrt.bild
    # Die Quadratsuche hängt nicht von Hintergrund und Hinweisen ab und läuft nebenher (Block 106)
    with ThreadPoolExecutor(max_workers=1) as pool:
        quadrat_suche = pool.submit(quadrat_finden, erkennungsbild) if quadrat_suchen else None
        hintergrund = hintergrund_schaetzen(erkennungsbild)
        hinweise = hinweise_rechnen(erkennungsbild, hintergrund)
        quadrat = quadrat_suche.result() if quadrat_suche is not None else None
    v.erkennungsbild, v.hintergrund, v.hinweise, v.grau, v.quadrat = (erkennungsbild, hintergrund, hinweise,
                                                                     hinweise.grau, quadrat)
    v.cache_fein.clear()


def _entzerren_ueber_strecke(bild: np.ndarray, strecke: Strecke | None, strecke_mm: float | None) -> Entzerrt:
    entzerrt = skalieren_ueber_strecke(bild, strecke, strecke_mm)
    if entzerrt.quelle == "ohne_massstab":
        entzerrt.info = tx("erkennung.info.ohne_massstab")
    else:
        entzerrt.info = tx("erkennung.info.strecke", laenge=zahl(strecke_mm, 2, kuerzen=True),
                           px_pro_mm=zahl(px_pro_mm_im_foto(strecke, strecke_mm), 2))
    return entzerrt


def neu_skalieren(v: Vorbereitet, strecke: Strecke | None, strecke_mm: float | None,
                  quadrat_verwenden: bool = True) -> float | None:
    """Eigener Maßstab geändert (F60): `v` an Ort und Stelle auf den neuen Maßstab bringen, ohne das Foto neu zu
    laden. Was zum Bild gehört, wandert mit: Pinselstriche samt ihrem Verlauf, Anker der eigenen Regler, Namen und
    Hand-Konturen (ihre mm skalieren mit, sie bleiben auf denselben Stellen des Fotos). Gleiches Objekt, damit
    Schritte im Verlauf, die `v` und `v.korrektur` halten, gültig bleiben.

    Liefert den Faktor neues Bild / altes Bild (x), None beim Übergang von oder zu „Maßstab fehlt“. Wirft
    MassstabUngueltig wie `skalieren_ueber_strecke`; dann bleibt `v` unverändert."""
    if v.original is None:
        raise ValueError("neu_skalieren nur beim eigenen Maßstab")
    neu = _entzerren_ueber_strecke(v.original, strecke, strecke_mm)
    v.strecke, v.strecke_mm = strecke, strecke_mm
    alt = v.raster_form                 # letzter gültiger Maßstab, auch über einen Zustand „Maßstab fehlt“ hinweg
    v.entzerrt = neu
    v.erkennungsbild = neu.bild
    hoehe, breite = neu.bild.shape[:2]
    # Masken und Pinselstände bleiben im Raster des Fotos; nur ihr Anzeigeraster wechselt
    v.korrektur.groesse_setzen(hoehe, breite)
    if v.korrektur_linie is not None:
        v.korrektur_linie.groesse_setzen(hoehe, breite)
    if v.massstab_fehlt:
        v.hintergrund, v.grau, v.quadrat, _leer = _ohne_erkennung(neu)
        v.hinweise = None
        v.cache_fein.clear()
        return None
    klick = v.quadrat_klick if quadrat_verwenden else None
    _erkennung_vorbereiten(v, quadrat_verwenden and klick is None)
    if klick is not None:
        # das per Klick gewählte Quadrat an derselben Stelle des Fotos wiederfinden, sonst das automatische
        fx, fy = breite / v.foto_form[1], hoehe / v.foto_form[0]
        v.quadrat = quadrat_finden(v.erkennungsbild, (klick[0] * fx, klick[1] * fy)) or quadrat_finden(v.erkennungsbild)
    v.raster_form = (hoehe, breite)
    if alt is None:
        return None
    alt_hoehe, alt_breite = alt
    kx, ky = breite / alt_breite, hoehe / alt_hoehe
    if (hoehe, breite) == (alt_hoehe, alt_breite):
        return 1.0

    def punkt(p: tuple[float, float]) -> tuple[float, float]:
        return float(p[0]) * kx, float(p[1]) * ky

    def mm(p: tuple[float, float]) -> tuple[float, float]:
        # mm mit y nach oben: über Pixel des alten Bildes in Pixel des neuen und zurück
        x, y = p
        v_alt = alt_hoehe - y * PX_PRO_MM
        return x * kx, (hoehe - v_alt * ky) / PX_PRO_MM

    for profil in v.profile:
        profil.punkt = punkt(profil.punkt)
    for name in v.namen:
        name.punkt = punkt(name.punkt)
    for hand in v.handkonturen:
        hand.punkt = punkt(hand.punkt)
        hand.kontur = Kontur([replace(seg, start=mm(seg.start), ende=mm(seg.ende)) for seg in hand.kontur.segmente])
    for sym in v.symmetrien:
        sym.punkt, sym.a0, sym.a1 = punkt(sym.punkt), punkt(sym.a0), punkt(sym.a1)
    for linie in v.linien:                          # Linienebene (Block 144) wie die Tasche
        linie.punkt = punkt(linie.punkt)
        if linie.zuletzt_px is not None:
            linie.zuletzt_px = np.round(np.asarray(linie.zuletzt_px, float) * (kx, ky)).astype(np.int32)
        if linie.hand is not None:
            linie.hand.punkt = punkt(linie.hand.punkt)
            linie.hand.kontur = Kontur([replace(seg, start=mm(seg.start), ende=mm(seg.ende))
                                        for seg in linie.hand.kontur.segmente])
        if linie.symmetrie is not None:
            sym = linie.symmetrie
            sym.punkt, sym.a0, sym.a1 = punkt(sym.punkt), punkt(sym.a0), punkt(sym.a1)
    return kx


def _entzerren_nach_referenz(bild: np.ndarray, referenz: Referenz, quadrat_soll_mm: float,
                             warnungen: list[str]) -> Entzerrt:
    if referenz is Referenz.QUADRAT:
        entzerrt = skalieren_ueber_quadrat(bild, quadrat_soll_mm)
        entzerrt.info = tx("erkennung.info.quadrat", soll=zahl(quadrat_soll_mm, 2, kuerzen=True))
        return entzerrt
    ecken = blattecken_finden(bild)
    if ecken is not None:
        entzerrt = entzerren(bild, ecken)
        entzerrt.info = tx("erkennung.info.blatt", breite=zahl(entzerrt.breite_mm, 2, kuerzen=True),
                           hoehe=zahl(entzerrt.hoehe_mm, 2, kuerzen=True))
        return entzerrt
    try:
        entzerrt = entzerren_ueber_quadrat(bild, quadrat_soll_mm)
    except KeinQuadratGefunden as fehler:
        raise KeinQuadratGefunden(tx("erkennung.fehler.weder_blatt_noch_quadrat", fehler=fehler)) from fehler
    warnungen.append(tx("erkennung.warnung.kein_blatt"))
    entzerrt.info = tx("erkennung.info.rueckfall")
    return entzerrt


def quadrat_neu_waehlen(vorbereitet: Vorbereitet, punkt_px: tuple[float, float]) -> bool:
    """Klick des Nutzers im entzerrten Bild: nimmt die angeklickte Kontur als Quadrat (F10)."""
    quadrat = quadrat_finden(vorbereitet.erkennungsbild, punkt_px)
    if quadrat is None:
        return False
    vorbereitet.quadrat = quadrat
    if vorbereitet.foto_form:
        fx = vorbereitet.foto_form[1] / vorbereitet.erkennungsbild.shape[1]
        fy = vorbereitet.foto_form[0] / vorbereitet.erkennungsbild.shape[0]
        vorbereitet.quadrat_klick = (float(punkt_px[0]) * fx, float(punkt_px[1]) * fy)
    return True


def quadrat_umschalten(vorbereitet: Vorbereitet, verwenden: bool) -> None:
    """Kontrolle über das Quadrat ein- oder ausschalten, ohne das Bild neu zu laden."""
    vorbereitet.quadrat = quadrat_finden(vorbereitet.erkennungsbild) if verwenden else None
    vorbereitet.quadrat_klick = None


# Zwischenspeicher je Ebene (Block 144 Teil D): Ändert sich nur die Linienebene, kommen die Taschen aus dem Speicher,
# ändert sich nur die Tasche, die Linie. Ein FEIN-Stand dient auch GROB, sodass die unveränderte Ebene beim
# Reglerziehen nie in einem GROB-Zwischenstand erscheint.

class _Identitaet:
    """Schlüsselteil, der nur bei demselben Objekt gleich ist (Bilder, Pinselstände)."""

    __slots__ = ("objekt",)

    def __init__(self, objekt) -> None:
        self.objekt = objekt

    def __eq__(self, anderes) -> bool:
        return isinstance(anderes, _Identitaet) and anderes.objekt is self.objekt


def _hand_schluessel(hand: Handkontur | None):
    return None if hand is None else (hand.punkt, kontur_kopie(hand.kontur), _Identitaet(hand.pinsel_stand))


def _taschen_schluessel(v: Vorbereitet, einstellungen: Einstellungen) -> tuple:
    """Alles, wovon die Taschen abhängen, außer der Korrektur (die vergleicht `_TaschenStand.passt` direkt)."""
    return (_Identitaet(v.erkennungsbild), _Identitaet(v.hintergrund), _Identitaet(v.quadrat), tuple(v.warnungen),
            replace(einstellungen), [pr.kopie() for pr in v.profile], [_hand_schluessel(h) for h in v.handkonturen],
            [sy.kopie() for sy in v.symmetrien])


def _stufe_reicht(gespeichert: Stufe, verlangt: Stufe) -> bool:
    return gespeichert is Stufe.FEIN or verlangt is gespeichert


def _ergebnis_kopie(r: WerkzeugErgebnis) -> WerkzeugErgebnis:
    """Kopie eines gespeicherten Ergebnisses, die Aufrufer ändern dürfen (aktiv, Linie, Hinweise)."""
    w = r.werkzeug
    return replace(r, werkzeug=Werkzeug(w.aussen, list(w.innen), w.flaeche_px, w.beruehrt_rand, w.beruehrt_quadrat,
                                        w.aktiv),
                   kontur=kontur_kopie(r.kontur), rohkontur=kontur_kopie(r.rohkontur),
                   innen=[kontur_kopie(k) for k in r.innen], linie=None, linienebene=None, linie_hinweise=[])


@dataclass
class _TaschenStand:
    schluessel: tuple | None
    korrektur: tuple[np.ndarray, np.ndarray] | None     # Werkzeug- und Papiermaske der Taschenkorrektur
    stufe: Stufe
    maske: np.ndarray
    ergebnisse: list[WerkzeugErgebnis]                  # unverändert, ohne Linie; ausgegeben werden Kopien
    warnungen: list[str]
    n_vor: int                                          # Werkzeuge, auf die sich `aktiv_vorher` bezieht
    index_vor: list[int]                                # je Ergebnis sein Index dort
    laufzeiten: tuple[float, float, float]              # fein, nachzug, vereinfachen

    def passt(self, schluessel: tuple, korrektur: Korrektur, stufe: Stufe) -> bool:
        return (_stufe_reicht(self.stufe, stufe) and self.schluessel == schluessel and self.korrektur is not None
                and self.korrektur[0].shape == korrektur.werkzeug.shape
                and np.array_equal(self.korrektur[0], korrektur.werkzeug)
                and np.array_equal(self.korrektur[1], korrektur.papier))

    def ausgeben(self, v: Vorbereitet, einstellungen: Einstellungen,
                 aktiv_vorher: dict[int, bool] | None) -> tuple[np.ndarray, list[WerkzeugErgebnis], list[str]]:
        """Maske, Kopien der Ergebnisse (Profil, Hand-Kontur und Achse wieder an die Objekte in `v` gehängt, die der
        Schlüssel als gleich erkannt hat) und Warnungen; `aktiv_vorher` wie in `analysieren`."""
        allgemein = WerkzeugEinstellungen.aus(einstellungen)
        ergebnisse = []
        for r, i in zip(self.ergebnisse, self.index_vor):
            k = _ergebnis_kopie(r)
            aussen = k.werkzeug.aussen
            k.profil = profil_fuer(v.profile, aussen)
            if r.profil is not None and k.profil is not None:
                k.einstellungen = k.profil.einstellungen
            elif r.profil is None:
                k.einstellungen = allgemein
            if r.hand is not None:
                k.hand = handkontur_fuer(v.handkonturen, aussen) or r.hand
            if r.symmetrie is not None:
                k.symmetrie = symmetrie_fuer(v.symmetrien, aussen) or r.symmetrie
            if aktiv_vorher and len(aktiv_vorher) == self.n_vor:
                k.werkzeug.aktiv = aktiv_vorher.get(i, True)
            ergebnisse.append(k)
        return self.maske.copy(), ergebnisse, list(self.warnungen)


def _taschen_rechnen(vorbereitet: Vorbereitet, einstellungen: Einstellungen, stufe: Stufe,
                     warnungen: list[str]) -> tuple["_TaschenStand", Hinweise | None]:
    """Der Teil von `analysieren` für die Taschen: Maske, Werkzeuge, Feinabgleich, Geometrie. Liefert den Stand für
    den Zwischenspeicher (ohne Schlüssel, ohne Auswahl aktiv/aus) und die Hinweise."""
    bild = vorbereitet.erkennungsbild
    hoehe_px = bild.shape[0]
    quadrat = vorbereitet.quadrat
    parameter = einstellungen.parameter()
    hintergrund, korrektur, hinweise = vorbereitet.hintergrund, vorbereitet.korrektur, vorbereitet.hinweise
    allgemein = WerkzeugEinstellungen.aus(einstellungen)

    def wirksam(w: Werkzeug) -> tuple[WerkzeugEinstellungen, Profil | None]:
        profil = profil_fuer(vorbereitet.profile, w.aussen)
        return (profil.einstellungen if profil is not None else allgemein), profil

    maske = werkzeugmaske(bild, parameter, hintergrund, korrektur, hinweise)
    werkzeuge = werkzeuge_finden(bild, parameter, quadrat, hintergrund, maske, hinweise=hinweise)
    # Eigene Regler (F49): im Umfeld eines Werkzeugs gilt die Maske aus seinen Parametern.
    eigene = [(w, profil) for w in werkzeuge for profil in [profil_fuer(vorbereitet.profile, w.aussen)] if profil]
    if eigene:
        maske = maske.copy()
        for w, profil in eigene:
            umfeld = umfeld_maske(w.aussen, maske.shape) > 0
            eigene_maske = werkzeugmaske(bild, profil.einstellungen.parameter(einstellungen.mindestflaeche_mm2),
                                         hintergrund, korrektur, hinweise)
            maske[umfeld] = eigene_maske[umfeld]
        werkzeuge = werkzeuge_finden(bild, parameter, quadrat, hintergrund, maske, hinweise=hinweise)
    laufzeit_fein = 0.0

    def fein(maske: np.ndarray, auswahl: list[Werkzeug]) -> np.ndarray:
        """Feinabgleich für `auswahl`, getrennt nach dem Innenkonturen-Schalter des Werkzeugs (F49)."""
        nonlocal laufzeit_fein
        start = time.perf_counter()
        for innen in (False, True):
            gruppe = [w for w in auswahl if bool(wirksam(w)[0].innenkonturen) == innen]
            if gruppe:
                maske = verfeinerer(bild, maske, gruppe, korrektur, innen, vorbereitet.cache_fein, warnungen)
        laufzeit_fein += time.perf_counter() - start
        return maske

    if stufe is Stufe.FEIN and werkzeuge:
        maske = auf_blatt(fein(maske, werkzeuge), hinweise, korrektur)
        werkzeuge = werkzeuge_finden(bild, parameter, quadrat, hintergrund, maske, hinweise=hinweise)
    # Umriss vereinfachen (F57): Einbuchtungen und Spalte überbrücken, nahe Teile verschmelzen.
    maske, bruecken = _umriss_vereinfachen(maske, werkzeuge, wirksam, allgemein, korrektur, hinweise)
    if bruecken is not None:
        werkzeuge = werkzeuge_finden(bild, parameter, quadrat, hintergrund, maske, hinweise=hinweise)
    n_vor = len(werkzeuge)
    index_vor = {id(w): i for i, w in enumerate(werkzeuge)}

    # Kantennachzug (F18): Konturpunkte auf die nächste Kante, außer an gemalten Stellen (F31),
    # am Quadrat und am Blattrand. Ohne Hinweise (Tests bauen Vorbereitet selbst) hier rechnen.
    if hinweise is None and werkzeuge:
        hinweise = vorbereitet.hinweise = hinweise_rechnen(bild, hintergrund)
    start = time.perf_counter()
    gesperrt = nachzug_gesperrt(korrektur, quadrat, maske.shape, bruecken) if werkzeuge else None
    abstand = _abstand_werkzeuge(maske, werkzeuge)
    laufzeit_nachzug = time.perf_counter() - start

    def nachziehen(kontur_px: np.ndarray) -> np.ndarray:
        nonlocal laufzeit_nachzug
        start = time.perf_counter()
        fein_px = verfeinerung.kante_nachziehen(hinweise.kantenstaerke, kontur_px, gesperrt, abstand)
        laufzeit_nachzug += time.perf_counter() - start
        return fein_px

    # Hand-Konturen samt später gemalten Pinselstrichen (Block 95a). Ein Strich, der über die erkannte Fläche
    # hinaus an die Hand-Kontur grenzt, ergibt sonst ein eigenes Werkzeug: Teile ganz in ihr fallen weg.
    hand_wirksam: dict[int, tuple[Handkontur, Kontur]] = {}
    umrisse: list[np.ndarray] = []
    for w in werkzeuge:
        hand = handkontur_fuer(vorbereitet.handkonturen, w.aussen)
        if hand is not None:
            e, _ = wirksam(w)
            # Auch GROB mit der eingestellten Darstellung: Die Kontur springt sonst beim Feinabgleich.
            kontur, umriss_px = handkontur_mit_pinsel(hand, korrektur, hoehe_px, e.offset_mm, e.toleranz_mm,
                                                      e.darstellung)
            hand_wirksam[id(w)] = hand, kontur
            if umriss_px is not None:
                umrisse.append(umriss_px.astype(np.float32).reshape(-1, 1, 2))
    if umrisse:
        werkzeuge = [w for w in werkzeuge if id(w) in hand_wirksam or not any(
            all(cv2.pointPolygonTest(u, (float(x), float(y)), False) >= 0 for x, y in w.aussen.reshape(-1, 2))
            for u in umrisse)]

    ergebnisse: list[WerkzeugErgebnis] = []
    ergebnis_vor: list[int] = []
    laufzeit_vereinfachen = 0.0
    for nr, w in enumerate(werkzeuge, start=1):
        e, profil = wirksam(w)

        def melden(art: str, **werte) -> None:
            warnungen.append(tx(_SYMMETRIE_WARNUNG[art], nr=nr, **werte))

        ergebnis, dauer = _geometrie(w, e, nachziehen, hoehe_px, stufe, hand_wirksam.get(id(w)),
                                     symmetrie_fuer(vorbereitet.symmetrien, w.aussen), melden)
        ergebnis.profil = profil
        laufzeit_vereinfachen += dauer
        ergebnisse.append(ergebnis)
        if w.beruehrt_rand:
            warnungen.append(tx("erkennung.warnung.blattrand", nr=nr))
        if w.beruehrt_quadrat:
            warnungen.append(tx("erkennung.warnung.quadrat_beruehrt", nr=nr))
        ergebnis_vor.append(index_vor[id(w)])
    return _TaschenStand(None, None, stufe, maske, ergebnisse, warnungen, n_vor, ergebnis_vor,
                         (laufzeit_fein, laufzeit_nachzug, laufzeit_vereinfachen)), hinweise


def analysieren(vorbereitet: Vorbereitet, einstellungen: Einstellungen,
                aktiv_vorher: dict[int, bool] | None = None, stufe: Stufe = Stufe.FEIN) -> Ergebnis:
    """Werkzeuge erkennen und ihre Geometrie rechnen.

    stufe: GROB nur Kantenmethode (live beim Ziehen eines Reglers), FEIN zusätzlich der
    Feinabgleich mit GrabCut (F56).

    aktiv_vorher: Nutzerauswahl aus dem vorigen Durchlauf (Schlüssel: Index), damit ein
    ausgeschlossenes Werkzeug beim Verstellen eines Reglers ausgeschlossen bleibt, sofern
    die Anzahl der Werkzeuge gleich geblieben ist.
    """
    warnungen = list(vorbereitet.warnungen)
    quadrat = vorbereitet.quadrat
    if quadrat is not None:
        warnung = quadrat.warnung(einstellungen.quadrat_soll_mm)
        if warnung:
            warnungen.append(warnung)

    schluessel = _taschen_schluessel(vorbereitet, einstellungen)
    stand = vorbereitet.cache_ebenen.get("tasche")
    hinweise = vorbereitet.hinweise
    if stand is not None and stand.passt(schluessel, vorbereitet.korrektur, stufe):
        laufzeit_fein = laufzeit_nachzug = laufzeit_vereinfachen = 0.0
    else:
        stand, hinweise = _taschen_rechnen(vorbereitet, einstellungen, stufe, list(warnungen))
        stand.schluessel = schluessel
        stand.korrektur = (vorbereitet.korrektur.werkzeug.copy(), vorbereitet.korrektur.papier.copy())
        vorbereitet.cache_ebenen["tasche"] = stand
        laufzeit_fein, laufzeit_nachzug, laufzeit_vereinfachen = stand.laufzeiten
    maske, ergebnisse, warnungen = stand.ausgeben(vorbereitet, einstellungen, aktiv_vorher)
    verwaist: list[Linienebene] = []
    if vorbereitet.linien:
        zeiten, verwaist = _linien_rechnen(vorbereitet, einstellungen, ergebnisse, stufe, hinweise)
        laufzeit_vereinfachen += zeiten.vereinfachen
        laufzeit_nachzug += zeiten.nachzug
        laufzeit_fein += zeiten.fein
    if not ergebnisse:
        warnungen.append(tx("erkennung.warnung.kein_werkzeug"))
    return Ergebnis(vorbereitet, einstellungen, maske, ergebnisse, warnungen, stufe, laufzeit_fein, laufzeit_nachzug,
                    laufzeit_vereinfachen, verwaist)


# Schneidet die Achse den Umriss mehrfach und fällt beim Spiegeln mehr als dieser Flächenanteil weg: Warnung
SCHLEIFEN_WARNUNG_ANTEIL = 0.02
_SYMMETRIE_WARNUNG = {"symmetrie": "erfassung.symmetrie.warnung", "schleifen": "erfassung.symmetrie.warnung_schleifen"}


def _geometrie(w: Werkzeug, e: WerkzeugEinstellungen, nachziehen, hoehe_px: int, stufe: Stufe,
               hand_wirksam: tuple[Handkontur, Kontur] | None, sym: Symmetrie | None,
               melden, richtung: float = 1.0) -> tuple[WerkzeugErgebnis, float]:
    """Geometrie eines Werkzeugs aus seiner Pixelkontur: Kantennachzug, Offset, Vereinfachung, Innenkonturen,
    Hand-Kontur (F59) und Symmetrie (Block 142). Für Tasche und Linie (Block 144) gleich, bis auf die Richtung des
    Offsets: `richtung` +1 schiebt nach außen (Tasche), −1 nach innen (Linie, `e.offset_mm` ist dort der Einzug).
    `melden(art, **werte)` bekommt „symmetrie“ (Spiegeln ging nicht) und „schleifen“ (prozent=…). Liefert das
    Ergebnis (ohne Profil) und die Zeit für Offset und Vereinfachung."""
    laufzeit = 0.0
    offset = richtung * e.offset_mm
    # Die Geometrie-Darstellung braucht 5 bis 70 ms je Kontur; beim Reglerziehen (GROB) genügt das Polygon.
    darstellung = e.darstellung if stufe is Stufe.FEIN else Darstellung.POLYGON
    aussen_px = nachziehen(w.aussen)
    roh_mm = px_nach_mm(aussen_px, hoehe_px)
    start = time.perf_counter()
    versetzt = offset_punkte(roh_mm, offset)
    toleranz = max(e.toleranz_mm, TOLERANZ_MIN_MM)
    kontur = vereinfachen(versetzt, toleranz, darstellung)
    # ohne Offset sind Kontur und Rohkontur gleich; der Geometrie-Modus braucht je Kontur 5 bis 60 ms
    rohkontur = kontur if abs(offset) < 1e-9 else vereinfachen(roh_mm, toleranz, darstellung)
    laufzeit += time.perf_counter() - start
    innen: list[Kontur] = []
    if e.innenkonturen:
        for loch in w.innen:
            loch_mm = offset_punkte(px_nach_mm(nachziehen(loch), hoehe_px), offset, loch=True)
            if len(loch_mm) >= 3:
                start_loch = time.perf_counter()
                innen.append(vereinfachen(loch_mm, toleranz, darstellung))
                laufzeit += time.perf_counter() - start_loch
    masse = abmessungen(versetzt)
    hand = None
    if hand_wirksam is not None:
        # Feinschliff (F59): die Hand-Kontur gilt, unabhängig von Offset, Toleranz und Darstellung.
        hand, kontur = hand_wirksam
        masse = abmessungen(kontur_abtasten(kontur))
    if sym is not None:
        # Symmetrie (Block 142): ganz am Ende an der fertigen Kontur spiegeln, damit sie exakt symmetrisch ist
        # (Kontur und Rohkontur beide oder keine: nie eine ungespiegelte Rohkontur mit Achse in die Bibliothek)
        bericht: dict = {}
        gespiegelt = symmetrisch_machen(kontur, sym, hoehe_px, bericht)
        roh_gespiegelt = symmetrisch_machen(rohkontur, sym, hoehe_px) if gespiegelt is not None else None
        if gespiegelt is None or roh_gespiegelt is None:
            melden("symmetrie")
            sym = None
        else:
            kontur, rohkontur = gespiegelt, roh_gespiegelt
            masse = abmessungen(kontur_abtasten(kontur))
            if bericht.get("verworfen", 0.0) > SCHLEIFEN_WARNUNG_ANTEIL:
                melden("schleifen", prozent=zahl(100 * bericht["verworfen"], 0))
    return WerkzeugErgebnis(w, roh_mm, kontur, rohkontur, innen, masse, e, None, aussen_px, hand, sym), laufzeit


# Linienebene (Block 144)

# Ein Teil der Linienmaske gehört zur Linie eines Werkzeugs, wenn mehr als dieser Anteil seiner Fläche in der Tasche
# (samt LINIE_RAND_MM) liegt. Der Rand fängt ab, dass eine empfindlichere Linie ein wenig über die Tasche greift.
LINIE_ANTEIL_MIN = 0.5
LINIE_RAND_MM = 2.0
# Der Offset-Regler der Linienebene wirkt nach innen (Einzug, Peter 07.12.2026): positiv verkleinert die Linie.
# Nur nach innen: ein negativer Wert gilt als 0 (`linien_einzug`).
LINIE_OFFSET_RICHTUNG = -1.0
# Kennungen in `WerkzeugErgebnis.linie_hinweise`; die Oberfläche übersetzt sie
LINIE_NICHT_GEFUNDEN = "nicht_gefunden"      # die Maske der Linie zeigt im Werkzeug nichts
LINIE_ZERFALLEN = "zerfallen"                # mehrere Teile, nur das größte gilt
LINIE_SYMMETRIE = "symmetrie"                # Spiegeln ging nicht, Linie ohne Spiegelung
LINIE_SCHLEIFEN = "schleifen"                # beim Spiegeln fiel mehr als SCHLEIFEN_WARNUNG_ANTEIL weg
LINIE_VERWAIST = "verwaist"                  # Kennung für `Ergebnis.linien_verwaist` (Anker in keinem Werkzeug)


# Neu verankern: eine verwaiste Ebene geht an das Werkzeug, in dessen Tasche (samt LINIE_RAND_MM) mehr als dieser
# Anteil der Fläche ihrer zuletzt gerechneten oder gespeicherten Linie liegt
LINIE_NEU_ANTEIL_MIN = 0.5


def _linie_bezug_px(ebene: Linienebene, hoehe_px: int) -> np.ndarray | None:
    """Pixelumriss, an dem eine verwaiste Ebene ihr Werkzeug wiederfindet: die zuletzt gerechnete Linie, sonst die
    Hand-Kontur (beim Weiterbearbeiten die gespeicherte Linie). None ohne beides."""
    if ebene.zuletzt_px is not None and len(ebene.zuletzt_px) >= 3:
        return np.asarray(ebene.zuletzt_px).reshape(-1, 2)
    if ebene.hand is not None:
        return mm_nach_px(kontur_abtasten(ebene.hand.kontur), hoehe_px).reshape(-1, 2)
    return None


def _linien_neu_verankern(linien: list[Linienebene], konturen: list[np.ndarray], form: tuple[int, int]) -> None:
    """Verwaiste Linienebenen (Anker in keinem Werkzeug, etwa nach dem Wechsel von Gummiband auf den Umriss, wenn der
    Anker im Spalt landet) wieder zuordnen: an das Werkzeug ohne eigene Linienebene, in dessen Tasche samt
    LINIE_RAND_MM der größte Anteil ihrer Linie liegt, mehr als LINIE_NEU_ANTEIL_MIN. Der Anker geht dauerhaft auf den
    Pol dieses Werkzeugs (`Linienebene.verankern`). Ohne ausreichende Überdeckung bleibt die Ebene verwaist."""
    belegt: set[int] = set()
    zugeordnet: set[int] = set()
    for i, kontur in enumerate(konturen):
        ebene = linie_fuer(linien, kontur)
        if ebene is not None:
            belegt.add(i)
            zugeordnet.add(id(ebene))
    verwaist = [l for l in linien if id(l) not in zugeordnet]
    if not verwaist or len(belegt) == len(konturen):
        return
    rand = int(round(LINIE_RAND_MM * PX_PRO_MM))
    hoehe, breite = form
    kandidaten: list[tuple[float, int, int]] = []
    for n, ebene in enumerate(verwaist):
        bezug = _linie_bezug_px(ebene, hoehe)
        if bezug is None:
            continue
        bezug = np.round(bezug).astype(np.int32)
        x, y, b, h = cv2.boundingRect(bezug)
        x0, y0 = max(0, x - rand - 1), max(0, y - rand - 1)
        x1, y1 = min(breite, x + b + rand + 1), min(hoehe, y + h + rand + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        versatz = np.array([x0, y0], np.int32)
        flaeche = _gefuellt(bezug - versatz, (y1 - y0, x1 - x0)) > 0
        gesamt = int(np.count_nonzero(flaeche))
        if not gesamt:
            continue
        for i, kontur in enumerate(konturen):
            if i in belegt:
                continue
            k = np.asarray(kontur).reshape(-1, 2).astype(np.int32)
            kx, ky, kb, kh = cv2.boundingRect(k)
            if kx > x1 + rand or ky > y1 + rand or kx + kb < x0 - rand or ky + kh < y0 - rand:
                continue
            abstand = cv2.distanceTransform(255 - _gefuellt(k - versatz, flaeche.shape), cv2.DIST_L2,
                                            cv2.DIST_MASK_PRECISE)
            anteil = int(np.count_nonzero(flaeche & (abstand <= rand))) / gesamt
            if anteil > LINIE_NEU_ANTEIL_MIN:
                kandidaten.append((anteil, n, i))
    vergeben: set[int] = set()
    for _anteil, n, i in sorted(kandidaten, key=lambda k: -k[0]):
        if n in vergeben or i in belegt:
            continue
        verwaist[n].verankern(pol_im_werkzeug(konturen[i]))
        vergeben.add(n)
        belegt.add(i)


def linien_einzug(e: WerkzeugEinstellungen) -> float:
    """Wirksamer Einzug der Linie in mm: der Offset-Regler der Linienebene, nach unten auf 0 begrenzt."""
    return max(0.0, float(e.offset_mm))


@dataclass
class _KorrekturTeil:
    """Ausschnitt der beiden Masken einer Korrektur, für Funktionen, die nur `werkzeug` und `papier` lesen."""

    werkzeug: np.ndarray
    papier: np.ndarray


def _hinweise_teil(h: Hinweise, teil: tuple[slice, slice]) -> Hinweise:
    return Hinweise(h.grau[teil], h.abstand[teil], h.chrom[teil], h.textur[teil], h.kantenstaerke[teil],
                    None if h.textur_papier is None else h.textur_papier[teil],
                    None if h.blatt is None else h.blatt[teil])


def _gefuellt(kontur_px: np.ndarray, form: tuple[int, int]) -> np.ndarray:
    flaeche = np.zeros(form, np.uint8)
    cv2.drawContours(flaeche, [np.asarray(kontur_px, dtype=np.int32).reshape(-1, 1, 2)], -1, 255, cv2.FILLED)
    return flaeche


def _anteil_in(w: Werkzeug, bereich: np.ndarray) -> float:
    """Anteil der Fläche von `w`, der in `bereich` (255) liegt."""
    flaeche = _gefuellt(w.aussen, bereich.shape) > 0
    gesamt = int(np.count_nonzero(flaeche))
    return int(np.count_nonzero(flaeche & (bereich > 0))) / gesamt if gesamt else 0.0


def _verschoben(w: Werkzeug, versatz: np.ndarray) -> Werkzeug:
    return Werkzeug(w.aussen + versatz.astype(w.aussen.dtype), [l + versatz.astype(l.dtype) for l in w.innen],
                    w.flaeche_px, w.beruehrt_rand, w.beruehrt_quadrat, w.aktiv)


@dataclass
class _Linienzeiten:
    vereinfachen: float = 0.0
    nachzug: float = 0.0
    fein: float = 0.0


def _linien_inhalt(v: Vorbereitet, ebene: Linienebene, einstellungen: Einstellungen) -> tuple:
    """Eigene Eingaben einer Linienebene für den Zwischenspeicher: Anker, Regler, Hand-Kontur, Achse, dazu Bild und
    Mindestfläche. Die Korrektur und das Umfeld (Tasche, Werkzeugbereich) prüft `_LinienStand.passt`."""
    return (ebene.punkt, replace(ebene.einstellungen), _hand_schluessel(ebene.hand),
            None if ebene.symmetrie is None else ebene.symmetrie.kopie(), einstellungen.mindestflaeche_mm2,
            _Identitaet(v.erkennungsbild), _Identitaet(v.hintergrund), _Identitaet(v.quadrat))


@dataclass
class _LinienStand:
    """Gerechnete Linie einer Ebene samt allem, wovon sie abhing (Block 144 Teil D)."""

    inhalt: tuple
    stufe: Stufe
    aussen: np.ndarray                  # Pixelkontur der Tasche
    rahmen: tuple[int, int, int, int]   # Ausschnitt x0, y0, x1, y1
    bereich: np.ndarray                 # Werkzeugbereich im Ausschnitt
    korrektur_werkzeug: np.ndarray      # Linienkorrektur im Ausschnitt
    korrektur_papier: np.ndarray
    linie: WerkzeugErgebnis | None = None
    hinweise: list[str] = field(default_factory=list)
    zuletzt_px: np.ndarray | None = None

    def passt(self, korrektur: Korrektur, aussen: np.ndarray, bereich: np.ndarray,
              rahmen: tuple[int, int, int, int], stufe: Stufe) -> bool:
        """Gilt der Stand weiter? Die Korrektur der Linie muss im alten Ausschnitt gleich sein. Dann genügt ein
        gleiches Umfeld (Tasche, Ausschnitt, Bereich) bei ausreichender Stufe. Beim Reglerziehen (GROB) bleibt ein
        FEIN-Stand auch bei geändertem Umfeld stehen: die Linie wartet dann auf den Feinabgleich, statt kurz grob
        zu erscheinen."""
        x0, y0, x1, y1 = self.rahmen
        if korrektur.werkzeug.shape[0] < y1 or korrektur.werkzeug.shape[1] < x1:
            return False
        teil = (slice(y0, y1), slice(x0, x1))
        if not (np.array_equal(korrektur.werkzeug[teil], self.korrektur_werkzeug)
                and np.array_equal(korrektur.papier[teil], self.korrektur_papier)):
            return False
        if stufe is Stufe.GROB and self.stufe is Stufe.FEIN:
            return True
        return (_stufe_reicht(self.stufe, stufe) and rahmen == self.rahmen
                and np.array_equal(np.asarray(aussen), self.aussen) and np.array_equal(bereich, self.bereich))

    def ausgeben(self, r: WerkzeugErgebnis, ebene: Linienebene) -> None:
        """Die gespeicherte Linie an `r` hängen (Kopie; Hand-Kontur und Achse sind die der Ebene)."""
        r.linie_hinweise = list(self.hinweise)
        if self.linie is None:
            r.linie = None
            return
        linie = _ergebnis_kopie(self.linie)
        linie.werkzeug.aktiv = r.aktiv
        if linie.hand is not None:
            linie.hand = ebene.hand
        if linie.symmetrie is not None:
            linie.symmetrie = ebene.symmetrie
        r.linie = linie
        ebene.zuletzt_px = self.zuletzt_px


def _linien_rechnen(v: Vorbereitet, einstellungen: Einstellungen, ergebnisse: list[WerkzeugErgebnis], stufe: Stufe,
                    hinweise: Hinweise | None) -> tuple[_Linienzeiten, list[Linienebene]]:
    """Linienebenen aller Werkzeuge rechnen und an ihre Ergebnisse hängen. Liefert die Zeiten und die verwaisten
    Linienebenen (Anker in keinem Werkzeug der Tasche).

    Je Werkzeug mit Linienebene, nur im Ausschnitt um das Werkzeug (Kontur samt Umkreis): Maske aus den Reglern und der
    Korrektur der Linie, beschnitten auf den Bereich des Werkzeugs (`werkzeug_bereich_ausschnitt`: nie in ein
    Nachbarwerkzeug). Teile, die überwiegend in der Tasche liegen, sind die Linie; mit FEIN zusätzlich GrabCut, dann
    Umriss vereinfachen mit dem Wert der Linie. Bleiben mehrere Teile, gilt das größte (Hinweis). Danach dieselbe
    Geometrie wie die Tasche, mit dem Einzug nach innen. Eine Hand-Kontur gilt auch, wenn die Maske nichts zeigt.
    """
    zeiten = _Linienzeiten()
    bild = v.erkennungsbild
    form = bild.shape[:2]
    hoehe_px = form[0]
    korrektur = v.linienkorrektur()
    if hinweise is None and ergebnisse:
        hinweise = v.hinweise = hinweise_rechnen(bild, v.hintergrund)
    konturen = [r.werkzeug.aussen for r in ergebnisse]
    alte: list[_LinienStand] = v.cache_ebenen.get("linien", [])
    inhalt_vor = {id(l): _linien_inhalt(v, l, einstellungen) for l in v.linien} if alte else {}
    _linien_neu_verankern(v.linien, konturen, form)
    for l in v.linien:                  # neu verankert: der Stand gilt weiter, unter dem neuen Anker
        vor = inhalt_vor.get(id(l))
        if vor is not None:
            jetzt = _linien_inhalt(v, l, einstellungen)
            if jetzt != vor:
                for c in alte:
                    if c.inhalt == vor:
                        c.inhalt = jetzt
    rand = int(round(LINIE_RAND_MM * PX_PRO_MM))
    gefunden: set[int] = set()
    neue: list[_LinienStand] = []
    v.cache_ebenen["linien"] = neue
    for index, r in enumerate(ergebnisse):
        ebene = linie_fuer(v.linien, r.werkzeug.aussen)
        if ebene is None:
            continue
        gefunden.add(id(ebene))
        r.linienebene = ebene
        r.linie_hinweise = []
        e = replace(ebene.einstellungen, offset_mm=linien_einzug(ebene.einstellungen))
        parameter = e.parameter(einstellungen.mindestflaeche_mm2)
        bereich, (x0, y0, x1, y1) = werkzeug_bereich_ausschnitt(konturen, index, form)
        inhalt = _linien_inhalt(v, ebene, einstellungen)
        stand = next((c for c in alte if c.inhalt == inhalt), None)
        if stand is not None and stand.passt(korrektur, r.werkzeug.aussen, bereich, (x0, y0, x1, y1), stufe):
            stand.ausgeben(r, ebene)
            neue.append(stand)
            continue
        versatz = np.array([x0, y0])
        teil_sl = (slice(y0, y1), slice(x0, x1))
        stand = _LinienStand(inhalt, stufe, np.asarray(r.werkzeug.aussen).copy(), (x0, y0, x1, y1), bereich.copy(),
                             korrektur.werkzeug[teil_sl].copy(), korrektur.papier[teil_sl].copy())
        # Erst nach fertiger Rechnung in den Cache: wirft die Rechnung, bleibt kein halber Stand ohne Linie zurück
        bild_t = bild[teil_sl]
        hintergrund_t = v.hintergrund[teil_sl] if v.hintergrund.shape[:2] == form else None
        hinweise_t = _hinweise_teil(hinweise, teil_sl)
        korrektur_t = _KorrekturTeil(korrektur.werkzeug[teil_sl], korrektur.papier[teil_sl])
        quadrat_t = None if v.quadrat is None else replace(
            v.quadrat, kontur=np.asarray(v.quadrat.kontur) - versatz.astype(np.asarray(v.quadrat.kontur).dtype))

        def finden(maske: np.ndarray) -> list[Werkzeug]:
            return werkzeuge_finden(bild_t, parameter, quadrat_t, hintergrund_t, maske, hinweise=hinweise_t)

        tasche_abstand = cv2.distanceTransform(
            255 - _gefuellt(r.werkzeug.aussen - versatz.astype(r.werkzeug.aussen.dtype), bereich.shape), cv2.DIST_L2,
            cv2.DIST_MASK_PRECISE)
        tasche = np.where(tasche_abstand <= rand, 255, 0).astype(np.uint8)
        maske = werkzeugmaske(bild_t, parameter, hintergrund_t, korrektur_t, hinweise_t) & bereich

        def eigene(maske: np.ndarray) -> list[Werkzeug]:
            return [t for t in finden(maske) if _anteil_in(t, tasche) > LINIE_ANTEIL_MIN]

        teile = eigene(maske)
        if stufe is Stufe.FEIN and teile:
            start = time.perf_counter()
            maske = auf_blatt(verfeinerer(bild_t, maske, teile, korrektur_t, bool(e.innenkonturen), v.cache_fein, []),
                              hinweise_t, korrektur_t) & bereich
            zeiten.fein += time.perf_counter() - start
            teile = eigene(maske)
        bruecken = None
        if teile:
            auswahl = np.zeros(bereich.shape, np.uint8)
            for t in teile:
                auswahl |= _gefuellt(t.aussen, bereich.shape)
            flaeche = maske & auswahl
            if e.umriss_schliessen_mm > 0:
                neu = flaeche | umriss_schliessen(flaeche, e.umriss_schliessen_mm)
                neu[korrektur_t.papier > 0] = 0
                neu = (auf_blatt(neu, hinweise_t, korrektur_t) & bereich) | flaeche
                if (neu & ~flaeche).any():
                    bruecken = neu & ~flaeche
                flaeche = neu
            teile = finden(flaeche)
            maske = flaeche
        if len(teile) > 1:
            r.linie_hinweise.append(LINIE_ZERFALLEN)
        hand_wirksam = None
        if ebene.hand is not None:
            # Später gemalte Striche bekommen denselben Einzug wie die Hand-Kontur (negativer Offset: sie schrumpfen)
            hand_wirksam = (ebene.hand, handkontur_mit_pinsel(ebene.hand, korrektur, hoehe_px,
                                                              LINIE_OFFSET_RICHTUNG * e.offset_mm, e.toleranz_mm,
                                                              e.darstellung)[0])
        if teile:
            teil = _verschoben(teile[0], versatz)        # werkzeuge_finden sortiert nach Fläche
        elif hand_wirksam is not None:                   # nichts erkannt: die Hand-Kontur trägt die Linie allein
            umriss = mm_nach_px(kontur_abtasten(hand_wirksam[1]), hoehe_px)
            teil = Werkzeug(np.round(umriss).astype(np.int32).reshape(-1, 1, 2))
        else:
            r.linie = None
            r.linie_hinweise.append(LINIE_NICHT_GEFUNDEN)
            stand.hinweise = list(r.linie_hinweise)
            neue.append(stand)
            continue
        teil.aktiv = r.aktiv
        start = time.perf_counter()
        gesperrt = nachzug_gesperrt(korrektur_t, quadrat_t, bereich.shape, bruecken)
        abstand = _abstand_werkzeuge(maske, [_verschoben(teil, -versatz)])
        zeiten.nachzug += time.perf_counter() - start

        def nachziehen(kontur_px: np.ndarray) -> np.ndarray:
            start = time.perf_counter()
            lokal = np.asarray(kontur_px).reshape(-1, 2) - versatz
            fein_px = verfeinerung.kante_nachziehen(hinweise_t.kantenstaerke, lokal, gesperrt, abstand)
            zeiten.nachzug += time.perf_counter() - start
            return np.asarray(fein_px).reshape(-1, 2) + versatz

        def melden(art: str, **_werte) -> None:
            r.linie_hinweise.append(LINIE_SYMMETRIE if art == "symmetrie" else LINIE_SCHLEIFEN)

        r.linie, dauer = _geometrie(teil, e, nachziehen, hoehe_px, stufe, hand_wirksam, ebene.symmetrie, melden,
                                    richtung=LINIE_OFFSET_RICHTUNG)
        ebene.zuletzt_px = np.asarray(teil.aussen).copy()
        zeiten.vereinfachen += dauer
        stand.linie, stand.hinweise, stand.zuletzt_px = _ergebnis_kopie(r.linie), list(r.linie_hinweise), ebene.zuletzt_px
        neue.append(stand)
    return zeiten, [l for l in v.linien if id(l) not in gefunden]


def werkzeug_bereich_px(ergebnis: Ergebnis, index: int) -> np.ndarray:
    """Bereich (255, Anzeigeraster) des Werkzeugs `index`, in dem seine Linienebene die Korrektur kopiert und leert."""
    return werkzeug_bereich([w.werkzeug.aussen for w in ergebnis.werkzeuge], index,
                            ergebnis.vorbereitet.erkennungsbild.shape[:2])


class LinienAenderung(NamedTuple):
    """Ergebnis von `linienebene_anlegen` und `linienebene_entfernen`: die Ebene und ob dabei ein Schritt in der
    Linienkorrektur entstanden ist (nur dann gehört ein Rückgängig-Schritt der Korrektur in den Verlauf)."""

    ebene: Linienebene
    korrekturschritt: bool


def _ohne_offset(kontur: Kontur, offset_mm: float, e: WerkzeugEinstellungen) -> Kontur:
    """Fertige Kontur der Tasche (mit Offset nach außen) um den Offset zurück auf die Werkzeugkante."""
    if abs(offset_mm) < 1e-9:
        return kontur_kopie(kontur)
    return vereinfachen(offset_punkte(kontur_abtasten(kontur), -offset_mm), max(e.toleranz_mm, TOLERANZ_MIN_MM),
                        e.darstellung)


def linienebene_anlegen(ergebnis: Ergebnis, index: int) -> LinienAenderung | None:
    """„+ Linienebene anlegen“ (Block 144): der Stand der Tasche von Werkzeug `index` als Startpunkt der Linie.

    Kopiert die Regler, die das Werkzeug gerade hat, aber mit Einzug 0 (die Linie startet auf der Werkzeugkante), die
    Taschenkorrektur im Bereich des Werkzeugs in die Linienkorrektur (Striche anderer Werkzeuge bleiben), die wirksame
    Hand-Kontur ohne den Offset der Tasche (Pinselstand neu in der Linienkorrektur) und die Achse. Danach sind beide
    Ebenen unabhängig. None, wenn das Werkzeug schon eine Linienebene hat. Erst das nächste `analysieren` rechnet die
    Linie."""
    v = ergebnis.vorbereitet
    w = ergebnis.werkzeuge[index]
    if linie_fuer(v.linien, w.werkzeug.aussen) is not None:
        return None
    korrektur = v.linienkorrektur()
    schritt = korrektur.bereich_uebernehmen(v.korrektur, werkzeug_bereich_px(ergebnis, index))
    anker = punkt_im_werkzeug(w.werkzeug.aussen)
    hoehe_px = v.erkennungsbild.shape[0]
    hand = None
    if w.hand is not None:
        kontur = _ohne_offset(w.kontur, float(w.einstellungen.offset_mm), w.einstellungen)
        if w.symmetrie is not None:
            kontur = symmetrisch_machen(kontur, w.symmetrie, hoehe_px) or kontur
        hand = Handkontur(anker, kontur, korrektur.stand())
    sym = None
    if w.symmetrie is not None:
        sym = w.symmetrie.kopie()
        sym.punkt = anker
    ebene = Linienebene(anker, replace(w.einstellungen, offset_mm=0.0), hand, sym)
    v.linien.append(ebene)
    return LinienAenderung(ebene, schritt)


def linienebene_entfernen(ergebnis: Ergebnis, index: int) -> LinienAenderung | None:
    """„Linienebene entfernen“ (Block 144): Ebene von Werkzeug `index` weg und die Linienkorrektur nur im Bereich
    dieses Werkzeugs leeren. Liefert die entfernte Ebene (für Rückgängig) und ob die Korrektur einen Schritt bekam;
    None ohne Ebene."""
    v = ergebnis.vorbereitet
    ebene = linie_fuer(v.linien, ergebnis.werkzeuge[index].werkzeug.aussen)
    if ebene is None:
        return None
    v.linien[:] = [l for l in v.linien if l is not ebene]
    schritt = v.linienkorrektur().radieren_flaeche(werkzeug_bereich_px(ergebnis, index))
    return LinienAenderung(ebene, schritt)


def _gespiegelt_gueltig(kontur: Kontur) -> bool:
    """Wie `kontur_gueltig`, aber zwei Bögen genügen (Kreis im Geometrie-Modus, wie `kontur_aus_json`)."""
    if len(kontur.segmente) == 2 and any(s.ist_bogen for s in kontur.segmente):
        return not selbstschnitte(kontur_abtasten(kontur))
    return kontur_gueltig(kontur)


def symmetrisch_machen(kontur: Kontur, sym: Symmetrie, hoehe_px: int, bericht: dict | None = None) -> Kontur | None:
    """Kontur an der Achse von `sym` halbieren, die Arbeitsseite spiegeln (Block 142). None, wenn das nicht geht
    (Achse schneidet die Kontur nicht) oder das Ergebnis sich selbst kreuzt. `bericht` wie bei `kontur_spiegeln`."""
    a0, a1, seite = sym.achse_mm(hoehe_px)
    neu = kontur_spiegeln(kontur, a0, a1, seite, bericht=bericht)
    return neu if neu is not None and _gespiegelt_gueltig(neu) else None


def _umriss_vereinfachen(maske: np.ndarray, werkzeuge: list[Werkzeug], wirksam, allgemein: WerkzeugEinstellungen,
                         korrektur: Korrektur, hinweise: Hinweise | None = None) -> tuple[np.ndarray, np.ndarray | None]:
    """Schließt die Flächen der Werkzeuge mit ihrem Reglerwert (F57). Liefert Maske und überbrückte Fläche.

    Werkzeuge ohne eigene Regler werden gemeinsam geschlossen, dabei verschmelzen nahe Teile. Ein
    Werkzeug mit eigenen Reglern (F49) wird für sich mit seinem Wert geschlossen. Flecken unter der
    Mindestfläche und das Quadrat bleiben außen vor. Von Hand als Papier Gemaltes bleibt Papier.
    Ohne Wirkung (alle Werte 0 oder nichts überbrückt) ist die zweite Rückgabe None.
    """
    if not werkzeuge:
        return maske, None
    gemeinsam = np.zeros_like(maske)
    einzeln: list[tuple[np.ndarray, float]] = []
    for w in werkzeuge:
        e, profil = wirksam(w)
        if profil is None:
            cv2.drawContours(gemeinsam, [w.aussen], -1, 255, cv2.FILLED)
        elif e.umriss_schliessen_mm > 0:
            flaeche = np.zeros_like(maske)
            cv2.drawContours(flaeche, [w.aussen], -1, 255, cv2.FILLED)
            einzeln.append((flaeche & maske, e.umriss_schliessen_mm))
    if allgemein.umriss_schliessen_mm <= 0 and not einzeln:
        return maske, None
    neu = maske | umriss_schliessen(gemeinsam & maske, allgemein.umriss_schliessen_mm)
    for flaeche, breite_mm in einzeln:
        neu |= umriss_schliessen(flaeche, breite_mm)
    neu[korrektur.papier > 0] = 0
    neu = auf_blatt(neu, hinweise, korrektur) | maske      # Brücken enden an der Blattkante (F58)
    bruecken = neu & ~maske
    if not bruecken.any():
        return maske, None
    return neu, bruecken


def nachzug_gesperrt(korrektur: Korrektur, quadrat: Quadrat | None, form: tuple[int, int],
                     bruecken: np.ndarray | None = None) -> np.ndarray:
    """Maske (255), in der der Kantennachzug keine Punkte bewegt (F31: gemalte Stellen bleiben).

    Handkorrektur samt NACHZUG_FENSTER_MM Umkreis, Quadrat samt Sperrzone und Fenster,
    Randstreifen samt Fenster: dort soll die Kontur bleiben, wie Maske und Nutzer sie legen.
    bruecken: beim Vereinfachen des Umrisses überbrückte Fläche (F57); dort liegt die Kontur
    über Papier und würde sonst in den Spalt zurückgezogen.
    """
    fenster = int(round(verfeinerung.NACHZUG_FENSTER_MM * PX_PRO_MM))
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * fenster + 1, 2 * fenster + 1))
    gesperrt = np.zeros(form, np.uint8)
    belegt = cv2.findNonZero(bruecken) if bruecken is not None else None
    if belegt is not None:
        x, y, b, h = cv2.boundingRect(belegt)
        ausschnitt = (slice(max(0, y - fenster), y + h + fenster), slice(max(0, x - fenster), x + b + fenster))
        gesperrt[ausschnitt] = cv2.dilate(bruecken[ausschnitt], kern)
    gemalt = cv2.findNonZero(korrektur.werkzeug | korrektur.papier)
    if gemalt is not None:
        # Nur um die gemalten Stellen dilatieren; auf dem ganzen Blatt kostet das 30 ms.
        x, y, b, h = cv2.boundingRect(gemalt)
        ausschnitt = (slice(max(0, y - fenster), y + h + fenster), slice(max(0, x - fenster), x + b + fenster))
        gesperrt[ausschnitt] |= cv2.dilate(korrektur.werkzeug[ausschnitt] | korrektur.papier[ausschnitt], kern)
    if quadrat is not None:
        radius = int(round(QUADRAT_SPERRZONE_MM * PX_PRO_MM)) + fenster
        x, y, b, h = cv2.boundingRect(np.asarray(quadrat.kontur, dtype=np.int32).reshape(-1, 1, 2))
        x0, y0 = max(0, x - radius), max(0, y - radius)
        ausschnitt = (slice(y0, y + h + radius), slice(x0, x + b + radius))
        flaeche = np.zeros_like(gesperrt[ausschnitt])
        cv2.drawContours(flaeche, [np.asarray(quadrat.kontur, dtype=np.int32).reshape(-1, 1, 2) - (x0, y0)], -1, 255,
                         cv2.FILLED)
        gesperrt[ausschnitt] |= cv2.dilate(flaeche, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2))
    rand = int(RANDSTREIFEN_MM * PX_PRO_MM) + fenster
    gesperrt[:rand, :] = 255
    gesperrt[-rand:, :] = 255
    gesperrt[:, :rand] = 255
    gesperrt[:, -rand:] = 255
    return gesperrt


def _abstand_werkzeuge(maske: np.ndarray, werkzeuge: list[Werkzeug]) -> np.ndarray | None:
    """Abstand zum Rand der Werkzeugmaske (distanceTransform), nur um die Konturen herum gerechnet.

    Der Kantennachzug braucht ihn höchstens 2 · NACHZUG_FENSTER_MM tief; auf dem ganzen Blatt
    wäre er bei 8 Mpx zu langsam.
    """
    if not werkzeuge:
        return None
    abstand = np.zeros(maske.shape, np.float32)
    rand = int(round(2 * verfeinerung.NACHZUG_FENSTER_MM * PX_PRO_MM)) + 2
    hoehe, breite = maske.shape
    for w in werkzeuge:
        x, y, b, h = cv2.boundingRect(np.asarray(w.aussen, dtype=np.int32).reshape(-1, 1, 2))
        x0, y0 = max(0, x - rand), max(0, y - rand)
        x1, y1 = min(breite, x + b + rand), min(hoehe, y + h + rand)
        ausschnitt = (slice(y0, y1), slice(x0, x1))
        teil = cv2.distanceTransform(maske[ausschnitt], cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        np.maximum(abstand[ausschnitt], teil, out=abstand[ausschnitt])
    return abstand


# Austauschbar für Tests: Feinabgleich mit der Signatur von verfeinerung.grabcut_verfeinern.
verfeinerer = verfeinerung.grabcut_verfeinern
def export_inhalt(ergebnis: Ergebnis) -> ExportInhalt:
    """Fertige Konturen der exportierten Werkzeuge samt Innenkonturen (Layer „Kontur“), dazu die fertigen Linien
    (Layer „Linie“, Block 144), wenn es welche gibt."""
    konturen: list[Kontur] = []
    for w in ergebnis.aktive:
        konturen.append(w.kontur)
        konturen.extend(w.innen)
    e = ergebnis.vorbereitet.entzerrt
    return ExportInhalt(konturen, blatt_breite_mm=e.breite_mm, blatt_hoehe_mm=e.hoehe_mm,
                        weitere=linien_layer([w.linie.kontur for w in ergebnis.aktive if w.linie is not None]))


EXPORT_SCHREIBER = {"dxf": dxf_schreiben, "svg": svg_schreiben}


def exportieren(ergebnis: Ergebnis, pfade: dict[str, str | Path]) -> list[Path]:
    """Schreibt je Format („dxf“, „svg“) die Kontur an den fertigen Pfad (Block 114: kein `with_suffix`, damit ein
    Name wie „Zange 1.5“ bleibt). Reihenfolge DXF vor SVG. Liefert die geschriebenen Pfade."""
    unbekannt = set(pfade) - set(EXPORT_SCHREIBER)
    if unbekannt:
        raise ValueError(f"Unbekanntes Exportformat: {', '.join(sorted(unbekannt))}")
    inhalt = export_inhalt(ergebnis)
    geschrieben: list[Path] = []
    for schluessel, schreiber in EXPORT_SCHREIBER.items():
        if schluessel in pfade:
            ziel = Path(pfade[schluessel])
            schreiber(inhalt, ziel)
            geschrieben.append(ziel)
    return geschrieben
