# SPDX-License-Identifier: GPL-3.0-or-later
"""Bild laden, A4-Blatt finden und perspektivisch entzerren (Lastenheft F1 bis F6).

Ergebnis ist ein Bild mit fester Auflösung PX_PRO_MM, in dem das Blatt
genau 210 x 297 mm (oder 297 x 210 mm, wenn quer fotografiert) einnimmt.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import A4_BREITE_MM, A4_HOEHE_MM, PX_PRO_MM, QUADRAT_SOLL_MM
from .erkennung import quadrat_kandidaten
from .formen import ecken_sortieren, viereck_aus_kontur
from .sprache import tx


class Referenz(Enum):
    """Woher Maßstab und Entzerrung kommen (Lastenheft 3.10)."""

    A4 = "a4"                            # weißes DIN-A4-Blatt: Perspektive und Maßstab aus den Blattecken
    QUADRAT = "quadrat"                  # nur Maßstab aus dem Kalibrierquadrat, Bild bleibt wie fotografiert
    EIGEN = "eigen"                      # nur Maßstab aus einer Bezugsstrecke mit bekannter Länge (F60)


@dataclass
class Entzerrt:
    """Entzerrtes Blatt samt Herkunft der Entzerrung."""

    bild: np.ndarray            # BGR, Höhe x Breite x 3
    breite_mm: float            # 210 oder 297, je nach Blattlage
    hoehe_mm: float
    ecken_original: np.ndarray  # 4 x 2, Referenzecken im Originalbild (oben links, oben rechts, unten rechts, unten links)
    quelle: str                 # "blatt", "quadrat" (Rückfall), "skaliert" (nur Maßstab), "strecke" (F60) oder
                                # "ohne_massstab" (eigener Maßstab, Strecke oder Länge fehlt: Foto unverändert)
    info: str = ""              # kurze Angabe für die Oberfläche, z. B. Blattgröße
    # Abbildung Foto -> Bild als 3 × 3-Matrix in Pixelkanten (Pixel (u, v) deckt u bis u + 1 ab); None: unbekannt
    nach_bild: np.ndarray | None = None

    def ins_foto(self, punkt: tuple[float, float]) -> tuple[float, float] | None:
        """Punkt des Bildes in Pixeln des Fotos (Umkehrung von `nach_bild`), None ohne Abbildung."""
        if self.nach_bild is None:
            return None
        x, y, w = np.linalg.inv(self.nach_bild) @ np.array([punkt[0], punkt[1], 1.0])
        return float(x / w), float(y / w)

    def ins_bild(self, punkt: tuple[float, float]) -> tuple[float, float] | None:
        """Punkt des Fotos in Pixeln des Bildes, None ohne Abbildung."""
        if self.nach_bild is None:
            return None
        x, y, w = self.nach_bild @ np.array([punkt[0], punkt[1], 1.0])
        return float(x / w), float(y / w)


# Außerhalb des Fotos wird mit Weiß gefüllt, damit der Rand wie Papier aussieht.
WEISS = (255, 255, 255)


class KeinBlattGefunden(Exception):
    pass


class KeinQuadratGefunden(Exception):
    pass


def bild_laden(pfad: str | Path) -> np.ndarray:
    """Lädt ein JPEG/PNG als BGR-Array und wendet die EXIF-Ausrichtung an.

    Pillow statt cv2.imread, weil cv2.imread unter Windows an Umlauten im Pfad scheitert.
    """
    with Image.open(pfad) as im:
        # in_place: ohne EXIF-Drehung keine Kopie des ganzen Bildes; convert nur, wenn es nicht schon RGB ist (Block 106)
        ImageOps.exif_transpose(im, in_place=True)
        rgb = np.asarray(im if im.mode == "RGB" else im.convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def blattecken_finden(bild: np.ndarray) -> np.ndarray | None:
    """Sucht die vier Ecken des weißen A4-Blatts. None, wenn kein Blatt gefunden wird.

    Das Blatt ist die größte helle, wenig gesättigte Fläche. Werkzeuge auf dem Blatt
    sind egal, weil nur die Außenkontur der Fläche genutzt wird.
    """
    hsv = cv2.cvtColor(bild, cv2.COLOR_BGR2HSV)
    sattigung, helligkeit = hsv[:, :, 1], hsv[:, :, 2]
    # Otsu auf der Helligkeit trennt Papier vom Untergrund; die Sättigung schließt
    # helle, aber bunte Flächen (z. B. eine grüne Schneidmatte unter starkem Licht) aus.
    schwelle, _ = cv2.threshold(helligkeit, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    maske = ((helligkeit > schwelle) & (sattigung < 80)).astype(np.uint8) * 255

    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, kern)
    maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, kern)

    konturen, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not konturen:
        return None
    groesste = max(konturen, key=cv2.contourArea)
    if cv2.contourArea(groesste) < 0.2 * bild.shape[0] * bild.shape[1]:
        return None
    return viereck_aus_kontur(groesste)


def _blattlage(ecken: np.ndarray) -> tuple[float, float]:
    """Breite und Höhe in mm, je nachdem, ob das Blatt hoch oder quer im Bild liegt."""
    ol, or_, ur, ul = ecken
    breite_px = (np.linalg.norm(or_ - ol) + np.linalg.norm(ur - ul)) / 2
    hoehe_px = (np.linalg.norm(ul - ol) + np.linalg.norm(ur - or_)) / 2
    if breite_px < hoehe_px:
        return A4_BREITE_MM, A4_HOEHE_MM
    return A4_HOEHE_MM, A4_BREITE_MM


def entzerren(bild: np.ndarray, ecken: np.ndarray) -> Entzerrt:
    """Entzerrt das Bild über vier Blattecken auf 210 x 297 mm bei PX_PRO_MM."""
    ecken = ecken_sortieren(ecken)
    breite_mm, hoehe_mm = _blattlage(ecken)
    breite_px = int(round(breite_mm * PX_PRO_MM))
    hoehe_px = int(round(hoehe_mm * PX_PRO_MM))
    ziel = np.array([[0, 0], [breite_px, 0], [breite_px, hoehe_px], [0, hoehe_px]], dtype=np.float32)
    h = cv2.getPerspectiveTransform(ecken.astype(np.float32), ziel)
    entzerrt = cv2.warpPerspective(bild, h, (breite_px, hoehe_px), flags=cv2.INTER_LINEAR, borderValue=WEISS)
    return Entzerrt(entzerrt, breite_mm, hoehe_mm, ecken, "blatt", nach_bild=_kanten(h))


def entzerren_ueber_quadrat(bild: np.ndarray, quadrat_mm: float = QUADRAT_SOLL_MM) -> Entzerrt:
    """Rückfall ohne Blatt: Maßstab und Drehung über die vier Ecken des Kalibrierquadrats.

    Bewusst keine Perspektivkorrektur: Ein 50-mm-Quadrat ist als Bezug zu klein, kleine
    Kantenfehler würden beim Hochrechnen auf das ganze Bild zu Prozenten. Es wird eine
    Ähnlichkeitstransformation (Drehung, gleichmäßiger Maßstab, Verschiebung) geschätzt,
    das Quadrat misst danach quadrat_mm x quadrat_mm bei PX_PRO_MM. Die Ausgabegröße
    ergibt sich aus dem transformierten Bildrand.
    """
    grau = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY)
    kandidaten = quadrat_kandidaten(grau)
    if not kandidaten:
        raise KeinQuadratGefunden(tx("erkennung.fehler.kein_quadrat"))
    ecken = viereck_aus_kontur(kandidaten[0])
    if ecken is None:
        raise KeinQuadratGefunden(tx("erkennung.fehler.kein_viereck"))

    seite_px = quadrat_mm * PX_PRO_MM
    ziel = np.array([[0, 0], [seite_px, 0], [seite_px, seite_px], [0, seite_px]], dtype=np.float32)
    m, _ = cv2.estimateAffinePartial2D(ecken.astype(np.float32), ziel, method=cv2.LMEDS)
    if m is None:
        raise KeinQuadratGefunden(tx("erkennung.fehler.transformation"))

    hoehe, breite = bild.shape[:2]
    rand = np.array([[[0, 0]], [[breite, 0]], [[breite, hoehe]], [[0, hoehe]]], dtype=np.float32)
    rand_neu = cv2.transform(rand, m).reshape(4, 2)
    x_min, y_min = np.floor(rand_neu.min(axis=0))
    x_max, y_max = np.ceil(rand_neu.max(axis=0))
    m[:, 2] -= (x_min, y_min)
    groesse = (int(x_max - x_min), int(y_max - y_min))
    entzerrt = cv2.warpAffine(bild, m, groesse, flags=cv2.INTER_LINEAR, borderValue=WEISS)
    return Entzerrt(entzerrt, groesse[0] / PX_PRO_MM, groesse[1] / PX_PRO_MM, ecken, "quadrat",
                    nach_bild=_kanten(np.vstack([m, [0.0, 0.0, 1.0]])))


def skalieren_ueber_quadrat(bild: np.ndarray, quadrat_mm: float = QUADRAT_SOLL_MM) -> Entzerrt:
    """Entzerrung ausgeschaltet: nur der Maßstab wird über das Kalibrierquadrat gesetzt.

    Das Bild wird gleichmäßig so skaliert, dass die mittlere Kantenlänge des Quadrats
    quadrat_mm bei PX_PRO_MM misst. Keine Drehung, keine Perspektive. Gedacht für Fotos,
    die das Handy schon auf das Blatt beschnitten und begradigt hat.
    """
    grau = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY)
    kandidaten = quadrat_kandidaten(grau)
    if not kandidaten:
        raise KeinQuadratGefunden(tx("erkennung.fehler.kein_quadrat"))
    ecken = viereck_aus_kontur(kandidaten[0])
    if ecken is None:
        raise KeinQuadratGefunden(tx("erkennung.fehler.kein_viereck"))
    seiten = [np.linalg.norm(ecken[(i + 1) % 4] - ecken[i]) for i in range(4)]
    faktor = quadrat_mm * PX_PRO_MM / float(np.mean(seiten))
    hoehe, breite = bild.shape[:2]
    groesse = (int(round(breite * faktor)), int(round(hoehe * faktor)))
    interpolation = cv2.INTER_AREA if faktor < 1 else cv2.INTER_LINEAR
    skaliert = cv2.resize(bild, groesse, interpolation=interpolation)
    return Entzerrt(skaliert, groesse[0] / PX_PRO_MM, groesse[1] / PX_PRO_MM, ecken, "skaliert",
                    nach_bild=np.diag([groesse[0] / breite, groesse[1] / hoehe, 1.0]))


def _kanten(m: np.ndarray) -> np.ndarray:
    """Matrix von OpenCV (Pixelmitten) in Pixelkanten umrechnen: Kante = Mitte + 0,5."""
    schieben = np.array([[1.0, 0.0, 0.5], [0.0, 1.0, 0.5], [0.0, 0.0, 1.0]])
    return schieben @ m @ np.linalg.inv(schieben)


# Eigener Maßstab (F60): gleichmäßig aus einer Bezugsstrecke im Foto und ihrer Länge, ohne Entzerrung und Drehung.
# Strecken in Pixeln des Fotos (nach der EXIF-Drehung), Pixelkanten wie `Entzerrt.nach_bild`.

Strecke = tuple[tuple[float, float], tuple[float, float]]

STRECKE_MIN_PX = 10.0              # kürzer ist keine brauchbare Bezugsstrecke
BILD_MAX_PIXEL = 80_000_000        # größer wird das skalierte Bild nicht (Länge vertippt?)
BILD_MIN_KANTE_PX = 200            # kleiner auch nicht


class MassstabUngueltig(ValueError):
    pass


def strecke_px(strecke: Strecke | None) -> float:
    """Länge der Strecke in Pixeln des Fotos, 0 ohne Strecke."""
    if strecke is None:
        return 0.0
    (x0, y0), (x1, y1) = strecke
    return float(np.hypot(x1 - x0, y1 - y0))


def massstab_faktor(strecke: Strecke | None, laenge_mm: float | None) -> float | None:
    """Faktor Foto -> Bild bei PX_PRO_MM: Länge mm / Streckenlänge px · PX_PRO_MM. None, solange Strecke oder Länge
    fehlen oder unbrauchbar sind."""
    px = strecke_px(strecke)
    if px < STRECKE_MIN_PX or laenge_mm is None or not np.isfinite(laenge_mm) or laenge_mm <= 0:
        return None
    return float(laenge_mm) * PX_PRO_MM / px


def px_pro_mm_im_foto(strecke: Strecke | None, laenge_mm: float | None) -> float | None:
    """Maßstab des Fotos in px/mm (Streckenlänge px / Länge mm), None wie bei `massstab_faktor`."""
    faktor = massstab_faktor(strecke, laenge_mm)
    return None if faktor is None else PX_PRO_MM / faktor


def unsicherheit_prozent(strecke: Strecke | None) -> float | None:
    """Unsicherheit des Maßstabs in %, wenn ein Endpunkt um 1 px danebenliegt: 1 px bezogen auf die Streckenlänge."""
    px = strecke_px(strecke)
    return None if px <= 0 else 100.0 / px


def strecke_zu_kurz(strecke: Strecke | None, bildbreite_px: int) -> bool:
    """Kürzer als ein Drittel der Bildbreite: der Maßstab wird ungenau („längere Strecke wählen“)."""
    return strecke is not None and strecke_px(strecke) < bildbreite_px / 3.0


def massstab_plausibel(form: tuple[int, ...], strecke: Strecke | None, laenge_mm: float | None) -> bool:
    """Das skalierte Bild bliebe in vernünftiger Größe (Foto der Form `form`, Höhe × Breite). Ohne Maßstab True: dann
    bleibt das Foto, wie es ist."""
    faktor = massstab_faktor(strecke, laenge_mm)
    if faktor is None:
        return True
    breite, hoehe = int(round(form[1] * faktor)), int(round(form[0] * faktor))
    return breite * hoehe <= BILD_MAX_PIXEL and min(breite, hoehe) >= BILD_MIN_KANTE_PX


def skalieren_ueber_strecke(bild: np.ndarray, strecke: Strecke | None, laenge_mm: float | None) -> Entzerrt:
    """Eigener Maßstab (F60): das Foto gleichmäßig skalieren, sodass die Strecke `laenge_mm` bei PX_PRO_MM misst.
    Keine Drehung, keine Perspektive. Ohne brauchbare Strecke oder Länge bleibt das Foto unverändert
    (`quelle` "ohne_massstab"); ein unplausibler Maßstab (riesiges oder winziges Bild) löst MassstabUngueltig aus."""
    hoehe, breite = bild.shape[:2]
    faktor = massstab_faktor(strecke, laenge_mm)
    leer = np.zeros((4, 2), dtype=np.float32)
    if faktor is None:
        return Entzerrt(bild, breite / PX_PRO_MM, hoehe / PX_PRO_MM, leer, "ohne_massstab",
                        nach_bild=np.eye(3))
    groesse = (int(round(breite * faktor)), int(round(hoehe * faktor)))
    if not massstab_plausibel(bild.shape, strecke, laenge_mm):
        raise MassstabUngueltig(tx("erkennung.fehler.massstab_unplausibel"))
    interpolation = cv2.INTER_AREA if faktor < 1 else cv2.INTER_LINEAR
    skaliert = cv2.resize(bild, groesse, interpolation=interpolation)
    return Entzerrt(skaliert, groesse[0] / PX_PRO_MM, groesse[1] / PX_PRO_MM, leer, "strecke",
                    nach_bild=np.diag([groesse[0] / breite, groesse[1] / hoehe, 1.0]))


def laden_und_entzerren(pfad: str | Path, quadrat_mm: float = QUADRAT_SOLL_MM) -> Entzerrt:
    """Komfortfunktion: Bild laden, Blatt suchen, sonst über das Quadrat entzerren."""
    bild = bild_laden(pfad)
    ecken = blattecken_finden(bild)
    if ecken is not None:
        return entzerren(bild, ecken)
    return entzerren_ueber_quadrat(bild, quadrat_mm)
