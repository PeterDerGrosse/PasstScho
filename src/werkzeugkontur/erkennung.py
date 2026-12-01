# SPDX-License-Identifier: GPL-3.0-or-later
"""Kalibrierquadrat und Werkzeuge im entzerrten Bild finden (Lastenheft F7 bis F17).

Arbeitet ausschließlich auf dem entzerrten Bild aus `entzerrung`, in Pixeln
bei PX_PRO_MM. Die Umrechnung in Millimeter übernimmt `geometrie`.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import PX_PRO_MM, QUADRAT_SOLL_MM
from .formen import viereck_aus_kontur
from .korrektur import Korrektur
from .sprache import tx, zahl

# Ab dieser Abweichung vom Sollmaß warnt das Programm (Lastenheft F9).
WARNGRENZE_PROZENT = 2.0


@dataclass
class Quadrat:
    """Erkanntes Kalibrierquadrat im entzerrten Bild."""

    kontur: np.ndarray          # N x 1 x 2 Pixelkoordinaten (OpenCV-Format)
    ecken: np.ndarray           # 4 x 2, oben links, oben rechts, unten rechts, unten links
    seiten_px: np.ndarray       # 4 Kantenlängen in Pixeln
    mitte: tuple[float, float]

    @property
    def kante_px(self) -> float:
        return float(self.seiten_px.mean())

    @property
    def kante_mm(self) -> float:
        return self.kante_px / PX_PRO_MM

    def abweichung_prozent(self, soll_mm: float = QUADRAT_SOLL_MM) -> float:
        """Abweichung der gemessenen Kante vom Sollmaß in Prozent, vorzeichenbehaftet."""
        return (self.kante_mm - soll_mm) / soll_mm * 100

    def warnung(self, soll_mm: float = QUADRAT_SOLL_MM, grenze_prozent: float = WARNGRENZE_PROZENT) -> str | None:
        """Warntext, wenn das Quadrat um mehr als grenze_prozent vom Sollmaß abweicht."""
        abweichung = self.abweichung_prozent(soll_mm)
        if abs(abweichung) <= grenze_prozent:
            return None
        vorzeichen = "+" if abweichung >= 0 else "-"
        return tx("erkennung.warnung.quadrat_misst", ist=zahl(self.kante_mm, 2), soll=zahl(soll_mm, 2),
                  abweichung=vorzeichen + zahl(abs(abweichung), 1))


@dataclass
class Werkzeug:
    """Eine erkannte Werkzeugfläche mit Außen- und Innenkonturen."""

    aussen: np.ndarray                     # N x 2 Pixelkoordinaten
    innen: list[np.ndarray] = field(default_factory=list)
    flaeche_px: float = 0.0
    beruehrt_rand: bool = False
    beruehrt_quadrat: bool = False
    aktiv: bool = True                     # vom Nutzer ein- oder ausgeschlossen


@dataclass
class Parameter:
    """Regler aus der Oberfläche."""

    empfindlichkeit: float = 0.5           # 0 (nur deutliche Kanten und dunkle Flächen) bis 1 (alles, was nicht Papier ist)
    mindestflaeche_mm2: float = 25.0       # fest; kleinere Flecken (Staub, Schatten) werden verworfen
    innenkonturen: bool = False
    luecken_schliessen_mm: float = 0.0     # Kantenlücken bis zu dieser Breite schließen (gegen Spiegelungen)
    helligkeit_von: float = 0.0            # Helligkeitsbereich (Anteil der Papierhelligkeit), der als Werkzeug gilt;
    helligkeit_bis: float = 0.0            # bis = 0 heißt aus (F36, F52)


# Randstreifen, der als Papier gilt: dort liegt nach der Entzerrung oft noch ein Rest Untergrund.
RANDSTREIFEN_MM = 1.5
# Grauwert des Papiers nach dem Ausgleich des Helligkeitsgefälles (papier_ausgleichen).
PAPIER_GRAU = 230
# Papierähnliche Flächen (Farbabstand zum geschätzten Papier unter PAPIER_ABSTAND) ab dieser Größe
# sind Startpunkte der Flutfüllung (werkzeugmaske). 100 cm² ist mehr als jede Chromfläche.
PAPIERFLAECHE_MM2 = 10000.0
PAPIER_ABSTAND = 15.0
# So weit um das Quadrat herum wird nichts als Werkzeug gewertet.
QUADRAT_SPERRZONE_MM = 1.5


def quadrat_kandidaten(grau: np.ndarray) -> list[np.ndarray]:
    """Dunkle, annähernd quadratische Konturen in einem Graubild, beste zuerst.

    Wird von der Quadraterkennung im entzerrten Bild und vom Rückfall in
    `entzerrung` (Original ohne Blatt) gemeinsam genutzt.
    """
    # Die gedruckte Oberfläche ist rau und hat helle Sprenkel; Glätten und Schließen
    # verhindern, dass sie den Rand der Kontur zerfransen.
    glatt = cv2.GaussianBlur(grau, (9, 9), 0)
    otsu, _ = cv2.threshold(glatt, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    # Wie dunkel das Quadrat im Foto ist, hängt von der Belichtung ab: bei Handyfotos liegt es unter 90,
    # bei hell ausgeleuchteten Fotos (Papier nahe 255) ist es mittelgrau (100 bis 125). Deshalb mehrere
    # Schwellen von streng bis Otsu; die strenge trennt das Quadrat von dunklem Untergrund, die lockeren
    # finden das graue Quadrat. Die Güte der Form entscheidet, welcher Treffer vorn steht.
    streng = min(otsu, 90)
    schwellen = sorted({float(streng), float((streng + otsu) / 2), float(otsu)})
    kern_groesse = max(7, int(0.01 * min(grau.shape[:2])) | 1)
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kern_groesse, kern_groesse))
    mindestflaeche = 0.0005 * grau.shape[0] * grau.shape[1]
    treffer: list[tuple[float, np.ndarray]] = []
    for schwelle in schwellen:
        maske = (glatt < schwelle).astype(np.uint8) * 255
        maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, kern)
        maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, kern)
        konturen, hierarchie = cv2.findContours(maske, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        for i, kontur in enumerate(konturen):
            if hierarchie[0][i][3] != -1:       # Loch, kein eigener Kandidat
                continue
            flaeche = cv2.contourArea(kontur)
            if flaeche < mindestflaeche:
                continue
            # Das Quadrat ist voll. Ein dunkler Untergrund rund um das helle Blatt hat zwar einen
            # quadratischen Außenrand, aber ein großes Loch, und scheidet hier aus.
            loecher = 0.0
            kind = hierarchie[0][i][2]
            while kind != -1:
                loecher += cv2.contourArea(konturen[kind])
                kind = hierarchie[0][kind][0]
            if loecher > 0.1 * flaeche:
                continue
            hull = cv2.convexHull(kontur)
            hull_flaeche = cv2.contourArea(hull)
            if hull_flaeche <= 0:
                continue
            solidity = flaeche / hull_flaeche
            (_, (b, h), _) = cv2.minAreaRect(kontur)
            if min(b, h) <= 0:
                continue
            seitenverhaeltnis = min(b, h) / max(b, h)
            rechteck_fuellung = flaeche / (b * h)
            if solidity < 0.9 or seitenverhaeltnis < 0.85 or rechteck_fuellung < 0.85:
                continue
            naeherung = cv2.approxPolyDP(hull, 0.04 * cv2.arcLength(hull, True), True)
            if len(naeherung) != 4:
                continue
            guete = (1 - seitenverhaeltnis) + (1 - solidity) + (1 - rechteck_fuellung)
            treffer.append((guete, kontur))
    treffer.sort(key=lambda t: t[0])
    # Dasselbe Quadrat taucht bei mehreren Schwellen auf: je Stelle nur den besten Treffer behalten.
    eindeutig: list[np.ndarray] = []
    for _, kontur in treffer:
        mitte = kontur.reshape(-1, 2).mean(axis=0)
        if all(cv2.pointPolygonTest(k, (float(mitte[0]), float(mitte[1])), False) < 0 for k in eindeutig):
            eindeutig.append(kontur)
    return [_kontur_verfeinern(grau, k) for k in eindeutig]


def _kontur_verfeinern(grau: np.ndarray, kontur: np.ndarray) -> np.ndarray:
    """Legt die Kante neu auf die Mitte des Hell-Dunkel-Übergangs.

    Der grobe Schwellwert findet das Quadrat, trifft die Kante aber je nach Beleuchtung
    zu weit innen oder außen. Hier wird im Umfeld der Kontur der Schwellwert als Mitte
    zwischen Innen- und Außenhelligkeit gesetzt und die Kontur neu bestimmt.
    """
    x, y, b, h = cv2.boundingRect(kontur)
    rand = max(5, int(0.15 * max(b, h)))
    y0, y1 = max(0, y - rand), min(grau.shape[0], y + h + rand)
    x0, x1 = max(0, x - rand), min(grau.shape[1], x + b + rand)
    ausschnitt = grau[y0:y1, x0:x1]

    innen = np.zeros(ausschnitt.shape, dtype=np.uint8)
    cv2.drawContours(innen, [kontur - (x0, y0)], -1, 255, cv2.FILLED)
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rand // 3 | 1,) * 2)
    innen_kern = cv2.erode(innen, kern)
    aussen_ring = cv2.dilate(innen, kern) & ~innen
    if innen_kern.sum() == 0 or aussen_ring.sum() == 0:
        return kontur
    schwelle = (np.median(ausschnitt[innen_kern > 0]) + np.median(ausschnitt[aussen_ring > 0])) / 2

    glatt = cv2.GaussianBlur(ausschnitt, (3, 3), 0)
    maske = (glatt < schwelle).astype(np.uint8) * 255
    maske &= cv2.dilate(innen, kern)   # nur das Umfeld der Kontur, nicht benachbarte dunkle Flächen
    konturen, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not konturen:
        return kontur
    beste = max(konturen, key=cv2.contourArea)
    return beste + (x0, y0)


def hintergrund_schaetzen(bild: np.ndarray) -> np.ndarray:
    """Schätzt je Pixel die Papierfarbe (BGR, float32), also wie das Bild ohne Werkzeuge aussähe.

    Stark verkleinert, morphologisch geschlossen (dunkle Objekte bis etwa 65 mm Breite
    werden vom umgebenden Papier überdeckt), geglättet, wieder vergrößert. Rechenaufwand
    gering, Ergebnis kann die Oberfläche je Bild zwischenspeichern.
    """
    faktor = 8
    klein = cv2.resize(bild, None, fx=1 / faktor, fy=1 / faktor, interpolation=cv2.INTER_AREA).astype(np.float32)

    # Das morphologische Schließen ist am Bildrand voreingenommen, wenn das Bild ein
    # Helligkeitsgefälle hat. Deshalb wird zuerst das Gefälle als Fläche zweiter Ordnung
    # aus den hellen Pixeln geschätzt und herausgeteilt; das Schließen arbeitet dann auf
    # einem flachen Bild und das Gefälle wird am Ende wieder hineinmultipliziert.
    grau = cv2.cvtColor(klein, cv2.COLOR_BGR2GRAY)
    hoehe, breite = grau.shape
    ys, xs = np.mgrid[0:hoehe, 0:breite]
    xn, yn = xs / breite - 0.5, ys / hoehe - 0.5
    basis = np.stack([xn * xn, yn * yn, xn * yn, xn, yn, np.ones_like(xn)], axis=-1)
    papier = grau >= np.percentile(grau, 60)
    koeff, *_ = np.linalg.lstsq(basis[papier], grau[papier], rcond=None)
    gefaelle = np.maximum(basis @ koeff, 1.0)
    gefaelle /= gefaelle.max()

    flach = klein / gefaelle[:, :, None]
    kern_px = int(65 * PX_PRO_MM / faktor) | 1
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kern_px, kern_px))
    # Schließen in float32 (Block 106): OpenCV braucht für float64 etwa das Siebenfache. Schließen ist nur Maximum
    # und Minimum, das Runden auf float32 ist monoton und vertauscht damit; das Ergebnis ist das gerundete
    # float64-Ergebnis (Abweichung unter 1e-7 relativ).
    geschlossen = cv2.morphologyEx(flach.astype(np.float32), cv2.MORPH_CLOSE, kern).astype(np.float64)
    glatt = cv2.GaussianBlur(geschlossen, (0, 0), kern_px / 6) * gefaelle[:, :, None]
    gross = cv2.resize(glatt, (bild.shape[1], bild.shape[0]), interpolation=cv2.INTER_LINEAR)
    return gross.astype(np.float32)


def papier_ausgleichen(bild: np.ndarray, hintergrund: np.ndarray | None = None) -> np.ndarray:
    """Gleicht das Helligkeitsgefälle des Papiers aus. Ergebnis: Graubild, Papier etwa gleichmäßig bei 230."""
    if hintergrund is None:
        hintergrund = hintergrund_schaetzen(bild)
    grau = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hintergrund_grau = cv2.cvtColor(hintergrund, cv2.COLOR_BGR2GRAY)
    ausgeglichen = grau / np.maximum(hintergrund_grau, 1) * PAPIER_GRAU
    return np.clip(ausgeglichen, 0, 255).astype(np.uint8)


@dataclass
class Hinweise:
    """Karten je Bild, die nicht von der Empfindlichkeit abhängen; einmal in `vorbereiten` gerechnet."""

    grau: np.ndarray            # uint8, papier_ausgleichen (Papier bei PAPIER_GRAU)
    abstand: np.ndarray         # float32, BGR-Abstand zum geschätzten Papier
    chrom: np.ndarray           # float32, Abstand der Chromatizität (Farbe ohne Helligkeit) zum Papier
    textur: np.ndarray          # float32, lokale Streuung von grau im 7 x 7 um den geglätteten Verlauf
    kantenstaerke: np.ndarray   # float32, max(|grad grau|, |grad abstand|) in Grauwerten je Pixel
    textur_papier: np.ndarray | None = None   # float32, typische Textur des Papiers in der Umgebung
    blatt: np.ndarray | None = None           # uint8, 255 auf dem weißen Blatt; None: das ganze Bild ist Blatt


# Fenster der lokalen Standardabweichung (textur).
TEXTUR_FENSTER = 7
# Glättung, deren Rest als Textur zählt (Pixel); größere Strukturen sind Verlauf, nicht Textur.
TEXTUR_SIGMA = 2.0
# Papiertextur (textur_papier): gemittelt über Pixel mit Textur unter dem Deckel (keine Kanten)
# und geglättetem Farbabstand unter TEXTUR_PAPIER_ABSTAND; Umgebung in mm.
TEXTUR_DECKEL = 15.0
TEXTUR_PAPIER_ABSTAND = 10.0
TEXTUR_UMGEBUNG_MM = 30.0
# Grauzuschlag je Kanal für die Chromatizität (siehe hinweise_rechnen).
CHROM_GRAU = 10.0


# Blattfläche (Lastenheft F58): Papier ist heller als dieser Anteil der hellsten Flächen und wenig gesättigt.
BLATT_HELL_ANTEIL = 0.6
BLATT_SAETTIGUNG_MAX = 80
# Untere Canny-Schwelle für die Blattkante; sie trennt das Blatt auch von einem ähnlich hellen Tisch.
BLATT_KANTE = 12
# Kleiner als dieser Anteil des Bildes ist es kein Blatt; fehlt außerhalb weniger als BLATT_REST_MIN
# des Bildes, gilt das ganze Bild als Blatt (ein Werkzeug in der Bildecke kappt sonst die Hülle).
BLATT_ANTEIL_MIN = 0.2
BLATT_REST_MIN = 0.03
# So viel vom Rand der Hülle (ohne Bildrand) muss an der Papierfläche anliegen. Eine Blattkante ist
# gerade und liegt an; trennt dagegen ein Werkzeug das Papier in zwei Teile, liegt die Hülle dort frei.
BLATT_ANLIEGEN_MIN = 0.7
# Liegt außerhalb der Hülle Papier derselben Farbe (Lab-Abstand unter BLATT_GLEICH_LAB) auf mehr als
# BLATT_GLEICH_MAX des Bildes, hat ein Werkzeug das Blatt geteilt; dann gilt das ganze Bild.
# Ein heller Tisch lag im Beispiel (Schraubendreher) bei Abstand 20 bis 28.
BLATT_GLEICH_LAB = 12.0
BLATT_GLEICH_MAX = 0.01
# Rechenbreite der Blattsuche in Pixeln (die Blattkante muss nicht genauer liegen).
BLATT_RECHENBREITE = 800


def blattflaeche(bild: np.ndarray) -> np.ndarray | None:
    """Maske (255) der weißen Fläche, auf der die Werkzeuge liegen; None, wenn sie das ganze Bild füllt.

    Zeigt das Foto mehr als das Blatt (Tisch, Unterlage), dürfen dort keine Werkzeuge erkannt werden
    (Lastenheft F58). Das Blatt ist die größte helle, wenig gesättigte Fläche, die von Kanten begrenzt
    ist; genommen wird ihre konvexe Hülle, damit Werkzeuge auf dem Blatt und an seinem Rand dazugehören.
    Die Hülle ist um RANDSTREIFEN_MM verkleinert, damit Blattkante und ihr Schatten draußen bleiben.
    Im Zweifel (kein klares Blatt, Hülle liegt nicht an einer Kante an) gilt das ganze Bild.
    """
    hoehe, breite = bild.shape[:2]
    faktor = min(1.0, BLATT_RECHENBREITE / max(hoehe, breite))
    klein = cv2.resize(bild, None, fx=faktor, fy=faktor, interpolation=cv2.INTER_AREA) if faktor < 1 else bild
    hsv = cv2.cvtColor(klein, cv2.COLOR_BGR2HSV)
    saettigung, hell = hsv[:, :, 1], hsv[:, :, 2]
    grenze = BLATT_HELL_ANTEIL * float(np.percentile(hell, 95))
    papier = ((hell > grenze) & (saettigung < BLATT_SAETTIGUNG_MAX)).astype(np.uint8) * 255
    kanten = cv2.Canny(cv2.GaussianBlur(cv2.cvtColor(klein, cv2.COLOR_BGR2GRAY), (5, 5), 0), BLATT_KANTE, 3 * BLATT_KANTE)
    papier[cv2.dilate(kanten, np.ones((3, 3), np.uint8)) > 0] = 0
    papier = cv2.morphologyEx(papier, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    anzahl, labels, stats, _ = cv2.connectedComponentsWithStats(papier, connectivity=4)
    if anzahl < 2:
        return None
    nr = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    flaeche = (labels == nr).astype(np.uint8)
    huelle = cv2.convexHull(cv2.findNonZero(flaeche))
    if (stats[nr, cv2.CC_STAT_AREA] < BLATT_ANTEIL_MIN * papier.size
            or cv2.contourArea(huelle) > (1 - BLATT_REST_MIN) * papier.size):
        return None
    # Rand der Hülle abtasten, Bildrand ausgenommen: Er muss an der Papierfläche anliegen.
    umriss = np.zeros_like(flaeche)
    cv2.polylines(umriss, [huelle], True, 1)
    umriss[:3, :] = umriss[-3:, :] = 0
    umriss[:, :3] = umriss[:, -3:] = 0
    nah = cv2.dilate(flaeche, np.ones((9, 9), np.uint8))
    punkte = int(umriss.sum())
    if punkte == 0 or int((umriss & nah).sum()) < BLATT_ANLIEGEN_MIN * punkte:
        return None
    innen = np.zeros_like(flaeche)
    cv2.fillConvexPoly(innen, huelle, 1)
    draussen = (papier > 0) & (innen == 0)
    if draussen.any():
        lab = cv2.cvtColor(klein, cv2.COLOR_BGR2LAB).astype(np.float32)
        gleich = np.linalg.norm(lab[draussen] - np.median(lab[flaeche > 0], axis=0), axis=1) < BLATT_GLEICH_LAB
        if int(gleich.sum()) > BLATT_GLEICH_MAX * papier.size:
            return None
    blatt = np.zeros((hoehe, breite), np.uint8)
    cv2.fillConvexPoly(blatt, np.round(huelle.astype(np.float64) / faktor).astype(np.int32), 255)
    rand = int(RANDSTREIFEN_MM * PX_PRO_MM)
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rand + 1, 2 * rand + 1))
    # Am Bildrand endet das Blatt nicht: dort nicht verkleinern (Rand zählt beim Erodieren als Blatt).
    return cv2.erode(blatt, kern, borderType=cv2.BORDER_CONSTANT, borderValue=255)


def auf_blatt(maske: np.ndarray, hinweise: "Hinweise | None", korrektur: "Korrektur | None" = None) -> np.ndarray:
    """Nimmt alles aus der Maske, was außerhalb des Blatts liegt (F58); von Hand Gemaltes bleibt."""
    if hinweise is None or hinweise.blatt is None:
        return maske
    aussen = hinweise.blatt == 0
    if korrektur is not None:
        aussen &= korrektur.werkzeug == 0
    if not (maske[aussen] > 0).any():
        return maske
    maske = maske.copy()
    maske[aussen] = 0
    return maske


def _chrom(bild_f: np.ndarray, hg: np.ndarray) -> np.ndarray:
    """Abstand der Chromatizität: jeder Kanal geteilt durch die Summe. Ein Schatten macht das Papier nur
    dunkler, die Anteile bleiben; ein farbiger Griff verschiebt sie. Der Zuschlag CHROM_GRAU auf jeden Kanal
    zieht sehr dunkle Pixel zu neutralem Grau, sonst hätte ihr Rauschen beliebige Anteile."""
    eins = np.ones((1, 3), np.float32)
    anteil = cv2.divide(bild_f + CHROM_GRAU, cv2.merge([cv2.transform(bild_f, eins) + 3 * CHROM_GRAU] * 3))
    anteil_hg = cv2.divide(hg + CHROM_GRAU, cv2.merge([cv2.transform(hg, eins) + 3 * CHROM_GRAU] * 3))
    unterschied = cv2.subtract(anteil, anteil_hg)
    return np.sqrt(cv2.transform(cv2.multiply(unterschied, unterschied), eins))


def _textur(g: np.ndarray) -> np.ndarray:
    """Streuung um den geglätteten Verlauf statt um den Mittelwert. Eine Schattenrampe oder ein
    Helligkeitsverlauf auf Chrom hat im 7 x 7 sonst dieselbe Streuung wie Kratzer und Körnung."""
    fein = cv2.subtract(g, cv2.GaussianBlur(g, (0, 0), TEXTUR_SIGMA))
    # blur rechnet mit laufenden Summen und kann knapp unter null landen.
    return np.sqrt(np.maximum(cv2.blur(cv2.multiply(fein, fein), (TEXTUR_FENSTER, TEXTUR_FENSTER)), 0))


def _gradient(karte: np.ndarray) -> np.ndarray:
    glatt = cv2.GaussianBlur(karte, (0, 0), 1.0)
    # Sobel 3 x 3 liefert das Achtfache der Steigung je Pixel.
    gx = cv2.Sobel(glatt, cv2.CV_32F, 1, 0, ksize=3, scale=1 / 8)
    gy = cv2.Sobel(glatt, cv2.CV_32F, 0, 1, ksize=3, scale=1 / 8)
    return cv2.magnitude(gx, gy)


def hinweise_rechnen(bild: np.ndarray, hintergrund: np.ndarray | None = None) -> Hinweise:
    """Rechnet die Karten für `werkzeugmaske` (und später Kantennachzug und Auto-Empfindlichkeit).

    Die Karten hängen nicht voneinander ab und laufen in Threads nebeneinander (Block 106); OpenCV und numpy
    geben dabei die GIL frei. Jede Karte rechnet genau wie zuvor, das Ergebnis ist bitgleich."""
    if hintergrund is None:
        hintergrund = hintergrund_schaetzen(bild)
    with ThreadPoolExecutor(max_workers=4) as pool:
        blatt = pool.submit(blattflaeche, bild)
        bild_f = bild.astype(np.float32)
        hg = hintergrund.astype(np.float32, copy=False)     # meist schon float32: keine Kopie
        chrom = pool.submit(_chrom, bild_f, hg)
        grau = papier_ausgleichen(bild, hintergrund)
        g = grau.astype(np.float32)
        textur = pool.submit(_textur, g)
        kanten_grau = pool.submit(_gradient, g)
        eins = np.ones((1, 3), np.float32)          # cv2.transform summiert damit die Kanäle (schneller als numpy)
        differenz = cv2.subtract(bild_f, hg)
        abstand = np.sqrt(cv2.transform(cv2.multiply(differenz, differenz), eins))
        kanten_abstand = pool.submit(_gradient, abstand)
        textur_papier = pool.submit(_textur_papier, textur.result(), abstand)
        kantenstaerke = np.maximum(kanten_grau.result(), kanten_abstand.result())
        return Hinweise(grau, abstand, chrom.result(), textur.result(), kantenstaerke, textur_papier.result(),
                        blatt.result())


def _textur_papier(textur: np.ndarray, abstand: np.ndarray) -> np.ndarray:
    """Mittlere Textur des Papiers in der Umgebung (etwa 30 mm), als Karte in voller Auflösung.

    Raues Papier unter Streiflicht streut stellenweise so stark wie gebürstetes Chrom auf
    glattem Papier; eine feste Schwelle passt deshalb nicht für beide. Gemittelt wird nur über
    papierähnliche Pixel; wo keine in der Nähe sind, gilt der Median des ganzen Blatts.
    """
    faktor = 8
    # Abstand geglättet: Chrom knapp unter Papierhelligkeit liegt mit seinem Rauschen sonst zur
    # Hälfte unter der Schwelle und würde als Papier mitgemittelt.
    glatt = cv2.blur(abstand, (TEXTUR_FENSTER, TEXTUR_FENSTER))
    papier = ((glatt < TEXTUR_PAPIER_ABSTAND) & (textur < TEXTUR_DECKEL)).astype(np.float32)
    klein_t = cv2.resize(textur * papier, None, fx=1 / faktor, fy=1 / faktor, interpolation=cv2.INTER_AREA)
    klein_p = cv2.resize(papier, None, fx=1 / faktor, fy=1 / faktor, interpolation=cv2.INTER_AREA)
    fenster = int(TEXTUR_UMGEBUNG_MM * PX_PRO_MM / faktor) | 1
    summe_t = cv2.blur(klein_t, (fenster, fenster))
    summe_p = cv2.blur(klein_p, (fenster, fenster))
    gesamt = float(np.median(textur[papier > 0])) if papier.any() else 0.0
    mittel = np.where(summe_p > 0.05, summe_t / np.maximum(summe_p, 1e-6), gesamt).astype(np.float32)
    return cv2.resize(mittel, (textur.shape[1], textur.shape[0]), interpolation=cv2.INTER_LINEAR)


# Hinweise in werkzeugmaske (Startwerte aus dem Plan, an Schere und Schraubendreher justiert):
# dunkel unter (DUNKEL_ANTEIL + 0,15·s) der Papierhelligkeit; schwarze Griffe liegen bei 10 bis 20 %.
DUNKEL_ANTEIL = 0.20
# bunt ab dieser Chromatizitätsdifferenz (+0,04 bei s = 0). Papier und JPEG-Farbrauschen bleiben
# unter 0,02, Schatten auch; orange Griffe liegen bei 0,2 bis 0,3.
BUNT_CHROM = 0.06
# Textur ab TEXTUR_MIN + (TEXTUR_FAKTOR + 1 − s)·Papiertextur der Umgebung. Glattes Papier und
# JPEG-Blöcke liegen bei 0,5 bis 2, raues Papier unter Streiflicht (Schraubendreher) stellenweise
# im Mittel bei 7 mit Spitzen bis 10; leicht gebürstetes Chrom bei 3 bis 5.
TEXTUR_MIN = 1.5
TEXTUR_FAKTOR = 1.5
# Zusammenhängende Texturfläche erst ab diesem Durchmesser (Pixel); schmalere Bänder sind Kanten.
TEXTUR_KERN_PX = 15
# Schattige Umgebung: Chromatizität wie Papier, keine Texturfläche, heller als dieser Anteil.
SCHATTEN_CHROM = 0.06
SCHATTEN_HELLIGKEIT_MIN = 0.55
# Kanten darunter (Grauwerte je Pixel nach Gauß σ = 1) gelten als weich: Halbschatten.
KANTE_WEICH = 8.0
# Kanten darüber sind sicher hart; in ihrer Nähe zählt Textur nicht (siehe werkzeugmaske).
KANTE_HART = 16.0


def _flaechig(maske: np.ndarray) -> np.ndarray:
    """Nur zusammenhängende Flächen ab TEXTUR_KERN_PX Durchmesser einer Bool-Maske (Öffnen)."""
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (TEXTUR_KERN_PX, TEXTUR_KERN_PX))
    return cv2.morphologyEx(maske.astype(np.uint8), cv2.MORPH_OPEN, kern) > 0


def werkzeugmaske(bild: np.ndarray, parameter: Parameter, hintergrund: np.ndarray | None = None,
                  korrektur: "Korrektur | None" = None, hinweise: Hinweise | None = None) -> np.ndarray:
    """Binärmaske (255 = Werkzeug) für das entzerrte Bild, noch ohne Quadrat-Entfernung.

    Vier Hinweise werden kombiniert (Lastenheft F13): dunkel (schwarze Griffe), bunt
    (Chromatizität weicht vom Papier ab, fängt farbige Teile unabhängig von der Helligkeit),
    Textur (gebürstetes Chrom, Kratzer) und Kanten (helle, glatte Teile). Weiche Kanten in
    schattiger Umgebung zählen nicht. Alles, was vom Blattrand aus nicht über Papier
    erreichbar ist, gilt als Werkzeug; so werden helle Flächen innerhalb eines Werkzeugs gefüllt.

    korrektur (Lastenheft 3.8): von Hand als Werkzeug markierte Pixel sperren die
    Flutfüllung und sind immer Werkzeug; als Papier markierte sind nie Werkzeug.
    hinweise: aus `vorbereiten`; ohne werden sie hier gerechnet.
    """
    if hintergrund is None and hinweise is None:
        hintergrund = hintergrund_schaetzen(bild)
    if hinweise is None:
        hinweise = hinweise_rechnen(bild, hintergrund)
    s = float(np.clip(parameter.empfindlichkeit, 0, 1))
    grau, abstand = hinweise.grau, hinweise.abstand

    # Schatten sind grau wie das Papier, nur dunkler, und laufen als Rampe ins Werkzeug aus.
    # Deshalb sperren Helligkeit und Farbe nur, was praktisch schwarz oder farbig ist; die
    # Rampe bleibt für die Flutfüllung passierbar, die Kante am Werkzeug stoppt sie.
    dunkel = grau < (DUNKEL_ANTEIL + 0.15 * s) * PAPIER_GRAU
    bunt = (hinweise.chrom > BUNT_CHROM + 0.04 * (1 - s)) & ~dunkel
    # Textur nur als Fläche: an jeder Kante und jeder Schattenrampe ist die lokale Streuung
    # auch hoch, aber nur in einem Band von der Fensterbreite. Das Öffnen entfernt diese Bänder.
    papier_t = hinweise.textur_papier if hinweise.textur_papier is not None else _textur_papier(hinweise.textur, abstand)
    # Neben einer harten Kante streut auch der Hochpass; das Band wäre je nach Kantenhöhe breiter
    # als der Öffnungskern. Deshalb zählt Textur dort nicht, die Kante selbst ist ja Hinweis genug.
    kern_kante = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * TEXTUR_FENSTER + 1,) * 2)
    nahe_kante = cv2.dilate((hinweise.kantenstaerke > KANTE_HART).astype(np.uint8), kern_kante) > 0
    textur_h = _flaechig((hinweise.textur > TEXTUR_MIN + (TEXTUR_FAKTOR + 1 - s) * papier_t) & ~nahe_kante)
    # Das Fenster der Textur ragt um seine halbe Breite über die raue Fläche hinaus; zurücknehmen.
    kern_fenster = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (TEXTUR_FENSTER, TEXTUR_FENSTER))
    textur_h = cv2.erode(textur_h.astype(np.uint8), kern_fenster) > 0

    kanten_niedrig = 20 + 25 * (1 - s)
    kanten = cv2.Canny(cv2.GaussianBlur(grau, (3, 3), 0), kanten_niedrig, 3 * kanten_niedrig)
    # Schattenkanten streichen: Umgebung grau wie Papier (Chromatizität gleich), glatt und
    # nicht zu dunkel, und die Kante selbst weich (Halbschatten). Harte Kanten bleiben, auch
    # wenn Chrom das Papier spiegelt und deshalb ebenso grau und glatt aussieht.
    schattig = ((hinweise.chrom < SCHATTEN_CHROM) & ~textur_h
                & (grau > SCHATTEN_HELLIGKEIT_MIN * PAPIER_GRAU)).astype(np.float32)
    schattenumfeld = cv2.blur(schattig, (7, 7)) > 0.9
    kanten[schattenumfeld & (hinweise.kantenstaerke < KANTE_WEICH)] = 0
    kanten = cv2.dilate(kanten, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))

    hinweis = ((dunkel | bunt | textur_h).astype(np.uint8) * 255) | kanten
    if parameter.helligkeit_bis > 0:
        # Helligkeitsbereich (F52): Chrom liegt meist bei 50 bis 80 % der Papierhelligkeit,
        # schwarze Griffe unter 30 %, Spiegelungen und Schatten über 80 %.
        von, bis = parameter.helligkeit_von * PAPIER_GRAU, parameter.helligkeit_bis * PAPIER_GRAU
        hinweis |= ((grau >= von) & (grau < bis)).astype(np.uint8) * 255
    kern5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    hinweis = cv2.morphologyEx(hinweis, cv2.MORPH_CLOSE, kern5)
    if parameter.luecken_schliessen_mm > 0:
        # Unterbrochene Kanten (Spiegelung trifft Papierhelligkeit) überbrücken, damit die
        # Flutfüllung nicht ins Werkzeug läuft. Schmale Einschnitte am Werkzeug gehen dabei zu.
        radius = max(1, int(round(parameter.luecken_schliessen_mm * PX_PRO_MM / 2)))
        kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
        hinweis = cv2.morphologyEx(hinweis, cv2.MORPH_CLOSE, kern)

    # Außerhalb des Blatts (Tisch, Unterlage) gibt es keine Werkzeuge (F58); die Flutfüllung läuft dort frei.
    if hinweise.blatt is not None:
        hinweis[hinweise.blatt == 0] = 0

    if korrektur is not None:
        hinweis |= korrektur.werkzeug
        hinweis[korrektur.papier > 0] = 0

    rand = int(RANDSTREIFEN_MM * PX_PRO_MM)
    hinweis[:rand, :] = 0
    hinweis[-rand:, :] = 0
    hinweis[:, :rand] = 0
    hinweis[:, -rand:] = 0

    # Flutfüllung über Papier: was nicht erreicht wird, ist Werkzeug (oder Loch darin). Start sind
    # der Bildrand und jede große papierähnliche Fläche. Ohne die Flächen wäre bei einem Foto, das
    # den Tisch mitzeigt (Bezug Kalibrierquadrat), die Blattkante eine geschlossene Kante und das
    # ganze Blatt ein Werkzeug. Spiegelungen im Werkzeug sind klein und bleiben deshalb gefüllt.
    werkzeug = _nicht_erreichbar(hinweis, abstand)
    werkzeug = cv2.morphologyEx(werkzeug, cv2.MORPH_OPEN, kern5)
    if hinweise.blatt is not None:
        werkzeug[hinweise.blatt == 0] = 0
    if korrektur is not None:
        werkzeug |= korrektur.werkzeug
        werkzeug[korrektur.papier > 0] = 0

    if parameter.innenkonturen:
        # Ein Loch sieht aus wie Papier: geringer Farbabstand, keine Kanten. Ein helles
        # Display sieht genauso aus; deshalb ist das ein Schalter und keine Automatik.
        papierartig = ((abstand < 40) & (hinweis == 0)).astype(np.uint8) * 255
        loecher = papierartig & werkzeug
        loecher = cv2.morphologyEx(loecher, cv2.MORPH_OPEN, kern5)
        mindest_px = parameter.mindestflaeche_mm2 * PX_PRO_MM * PX_PRO_MM
        anzahl, labels, stats, _ = cv2.connectedComponentsWithStats(loecher)
        for i in range(1, anzahl):
            if stats[i, cv2.CC_STAT_AREA] >= mindest_px:
                werkzeug[labels == i] = 0
    return werkzeug


def _nicht_erreichbar(hinweis: np.ndarray, abstand: np.ndarray) -> np.ndarray:
    """Maske (255) aller Pixel, die weder vom Bildrand noch von einer großen papierähnlichen Fläche
    aus über freie Pixel erreichbar sind: Werkzeuge samt ihren Kanten und dunklen Flächen."""
    frei = (hinweis == 0).astype(np.uint8)
    anzahl, labels = cv2.connectedComponents(frei)
    erreicht = np.zeros(anzahl, dtype=bool)
    erreicht[np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))] = True
    papierartig = ((abstand < PAPIER_ABSTAND) & (frei > 0)).astype(np.uint8)
    anzahl_p, labels_p, stats_p, _ = cv2.connectedComponentsWithStats(papierartig)
    gross = stats_p[:, cv2.CC_STAT_AREA] >= PAPIERFLAECHE_MM2 * PX_PRO_MM * PX_PRO_MM
    gross[0] = False
    if gross.any():
        erreicht[np.unique(labels[gross[labels_p]])] = True
    erreicht[0] = False     # gesperrte Pixel (Kanten, dunkle Flächen) gehören zum Werkzeug
    return (~erreicht[labels]).astype(np.uint8) * 255


# Umriss vereinfachen (Lastenheft F57): Einbuchtungen bis zu dieser Breite werden überbrückt.
UMRISS_STANDARD_MM = 5.0
# Am Anschlag des Reglers gilt die konvexe Hülle ("Gummiband").
UMRISS_MAX_MM = 60.0


def umriss_schliessen(maske: np.ndarray, breite_mm: float) -> np.ndarray:
    """Überbrückt Einbuchtungen, Spalte und Abstände bis breite_mm (Lastenheft F57).

    Morphologisches Schließen mit einer Scheibe vom Durchmesser breite_mm: Gefüllt wird, wo die
    Scheibe außen nicht hineinpasst. Es kommt nur Fläche dazu, das Werkzeug bleibt vollständig
    umschlossen. Ab UMRISS_MAX_MM wird jede zusammenhängende Fläche zu ihrer konvexen Hülle.
    Gerechnet über Distanztransformationen, damit die Laufzeit nicht vom Radius abhängt.
    """
    if breite_mm <= 0:
        return maske
    belegt = cv2.findNonZero(maske)
    if belegt is None:
        return maske
    radius = min(breite_mm, UMRISS_MAX_MM) * PX_PRO_MM / 2
    rand = int(np.ceil(radius)) + 2
    x, y, b, h = cv2.boundingRect(belegt)
    # Ausschnitt mit Papier-Rand: außerhalb des Bildes liegt nichts, was eine Brücke stützen könnte.
    feld = np.zeros((h + 2 * rand, b + 2 * rand), np.uint8)
    feld[rand:rand + h, rand:rand + b] = maske[y:y + h, x:x + b]
    zum_werkzeug = cv2.distanceTransform((feld == 0).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    dick = (zum_werkzeug <= radius).astype(np.uint8)
    zum_rest = cv2.distanceTransform(dick, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    geschlossen = ((zum_rest > radius).astype(np.uint8) * 255) | feld
    if breite_mm >= UMRISS_MAX_MM:
        konturen, _ = cv2.findContours(geschlossen, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for kontur in konturen:
            cv2.drawContours(geschlossen, [cv2.convexHull(kontur)], -1, 255, cv2.FILLED)
    ergebnis = maske.copy()
    ergebnis[y:y + h, x:x + b] |= geschlossen[rand:rand + h, rand:rand + b]
    return ergebnis


def quadrat_aus_kontur(kontur: np.ndarray) -> Quadrat | None:
    """Vermisst eine Kontur als Kalibrierquadrat. None, wenn sie sich nicht als Viereck annähern lässt."""
    ecken = viereck_aus_kontur(kontur)
    if ecken is None:
        return None
    seiten = np.array([np.linalg.norm(ecken[(i + 1) % 4] - ecken[i]) for i in range(4)])
    mitte = ecken.mean(axis=0)
    return Quadrat(kontur, ecken, seiten, (float(mitte[0]), float(mitte[1])))


def quadrat_finden(bild: np.ndarray, auswahl_punkt: tuple[float, float] | None = None) -> Quadrat | None:
    """Findet das Kalibrierquadrat im entzerrten Bild.

    Ohne auswahl_punkt wird der beste Kandidat genommen. Mit auswahl_punkt (Klick des
    Nutzers, Lastenheft F10) der Kandidat, der den Punkt enthält; gibt es keinen, None.
    """
    grau = bild if bild.ndim == 2 else cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY)
    kandidaten = quadrat_kandidaten(grau)
    if not kandidaten:
        return None
    if auswahl_punkt is None:
        return quadrat_aus_kontur(kandidaten[0])
    for kontur in kandidaten:
        if cv2.pointPolygonTest(kontur, (float(auswahl_punkt[0]), float(auswahl_punkt[1])), False) >= 0:
            return quadrat_aus_kontur(kontur)
    return None


def werkzeuge_finden(bild: np.ndarray, parameter: Parameter, quadrat: Quadrat | None,
                     hintergrund: np.ndarray | None = None, maske: np.ndarray | None = None,
                     korrektur: "Korrektur | None" = None, hinweise: Hinweise | None = None) -> list[Werkzeug]:
    """Trennt Werkzeuge vom Papier. Das Quadrat wird aus den Treffern entfernt.

    maske kann aus `werkzeugmaske` vorgegeben werden (Oberfläche: Regler ändern sich,
    Maske wird neu gerechnet, der Rest nicht).
    """
    if maske is None:
        maske = werkzeugmaske(bild, parameter, hintergrund, korrektur, hinweise)
    maske = maske.copy()
    hoehe, breite = maske.shape

    sperrzone = None
    ring = None
    if quadrat is not None:
        sperrzone = np.zeros_like(maske)
        cv2.drawContours(sperrzone, [quadrat.kontur], -1, 255, cv2.FILLED)
        radius = int(QUADRAT_SPERRZONE_MM * PX_PRO_MM)
        kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
        sperrzone = cv2.dilate(sperrzone, kern)
        # Ring direkt außerhalb der Sperrzone: Werkzeuge, die hier Pixel haben, berühren das Quadrat.
        ring = cv2.dilate(sperrzone, kern) & ~sperrzone
        maske[sperrzone > 0] = 0

    mindest_px = parameter.mindestflaeche_mm2 * PX_PRO_MM * PX_PRO_MM
    rand = int(RANDSTREIFEN_MM * PX_PRO_MM) + 1
    konturen, hierarchie = cv2.findContours(maske, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    werkzeuge: list[Werkzeug] = []
    if hierarchie is None:
        return werkzeuge
    hierarchie = hierarchie[0]
    for i, kontur in enumerate(konturen):
        if hierarchie[i][3] != -1:      # hat einen Elternteil: Loch, wird beim Elternteil gesammelt
            continue
        flaeche = cv2.contourArea(kontur)
        if flaeche < mindest_px:
            continue
        innen = []
        kind = hierarchie[i][2]
        while kind != -1:
            if cv2.contourArea(konturen[kind]) >= mindest_px:
                innen.append(konturen[kind])
            kind = hierarchie[kind][0]
        x, y, b, h = cv2.boundingRect(kontur)
        beruehrt_rand = x <= rand or y <= rand or x + b >= breite - rand or y + h >= hoehe - rand
        beruehrt_quadrat = False
        if ring is not None:
            eigene = np.zeros_like(maske)
            cv2.drawContours(eigene, [kontur], -1, 255, cv2.FILLED)
            beruehrt_quadrat = bool(np.any(eigene & ring))
        werkzeuge.append(Werkzeug(kontur, innen, flaeche, beruehrt_rand, beruehrt_quadrat))
    werkzeuge.sort(key=lambda w: w.flaeche_px, reverse=True)
    return werkzeuge


# Auto-Empfindlichkeit (Lastenheft F13): Die Empfindlichkeit wird über das ganze Intervall abgetastet.
# Als Startwert gilt die Mitte des längsten Bereichs, in dem Objektzahl und Fläche stabil bleiben.
SCAN_STUETZSTELLEN = np.linspace(0, 1, 11)
SCAN_FLAECHE_TOLERANZ = 0.03
# Würden alle elf Stützstellen länger als dieses Zeitbudget brauchen, gibt es nur fünf (Abstand 0,25),
# bei sehr großen Bildern nur drei, und, soweit das Budget reicht, eine Nachverfeinerung um ±0,1 um den Treffer.
SCAN_STUETZSTELLEN_GROB = np.linspace(0, 1, 5)
SCAN_STUETZSTELLEN_MINIMAL = np.array([0.2, 0.5, 0.8])
SCAN_ZEIT_MAX_S = 1.5
SCAN_VORSCHLAG_STANDARD = 0.5


def _stabiler_lauf(kurve: list[tuple[float, int, float]]) -> float | None:
    """Mitte des längsten Laufs (mindestens zwei Stützstellen) mit gleicher Anzahl > 0 und Flächenänderung <= 3 %."""
    beste: tuple[int, float, float] | None = None       # (Länge, Fläche, Mitte)
    start = 0
    for i in range(1, len(kurve) + 1):
        stabil = (i < len(kurve) and kurve[i][1] == kurve[i - 1][1] and kurve[i][1] > 0
                  and abs(kurve[i][2] - kurve[i - 1][2]) <= SCAN_FLAECHE_TOLERANZ * max(kurve[i][2], kurve[i - 1][2]))
        if stabil:
            continue
        lauf = kurve[start:i]
        if len(lauf) >= 2 and lauf[0][1] > 0:
            kandidat = (len(lauf), float(np.mean([f for _, _, f in lauf])), (lauf[0][0] + lauf[-1][0]) / 2)
            if beste is None or kandidat[:2] > beste[:2]:
                beste = kandidat
        start = i
    return None if beste is None else beste[2]


def empfindlichkeit_schaetzen(bild: np.ndarray, hinweise: Hinweise, korrektur: "Korrektur | None",
                              quadrat: Quadrat | None, mindestflaeche_mm2: float = 25.0,
                              ) -> tuple[float, list[tuple[float, int, float]]]:
    """Startwert für den Empfindlichkeitsregler und die Kurve, aus der er stammt.

    Je Stützstelle zählt Maske plus `werkzeuge_finden` die Objekte (über Mindestfläche) und summiert
    ihre Fläche. Der längste Bereich mit gleicher Anzahl und höchstens 3 % Flächenänderung zwischen
    Nachbarn gilt als stabil, der Vorschlag ist seine Mitte. Bei Gleichstand gewinnt die größere Fläche,
    ohne stabilen Bereich gibt es 0,5. Kurve: (Empfindlichkeit, Anzahl, Fläche in mm²).
    """
    ergebnisse: dict[float, tuple[int, float]] = {}

    def zaehlen(s: float) -> tuple[int, float]:
        parameter = Parameter(empfindlichkeit=s, mindestflaeche_mm2=mindestflaeche_mm2)
        maske = werkzeugmaske(bild, parameter, None, korrektur, hinweise)
        werkzeuge = werkzeuge_finden(bild, parameter, quadrat, None, maske, hinweise=hinweise)
        return len(werkzeuge), sum(w.flaeche_px for w in werkzeuge) / (PX_PRO_MM * PX_PRO_MM)

    def auswerten(*stellen: float) -> None:
        """Stützstellen auswerten, mehrere nebeneinander in Threads (Block 106; jede rechnet wie allein)."""
        neu = []
        for s in stellen:
            s = round(float(s), 4)
            if s not in ergebnisse and s not in neu and 0.0 <= s <= 1.0:
                neu.append(s)
        if len(neu) == 1:
            ergebnisse[neu[0]] = zaehlen(neu[0])
        elif neu:
            with ThreadPoolExecutor(max_workers=min(len(neu), 6)) as pool:
                for s, wert in zip(neu, pool.map(zaehlen, neu)):
                    ergebnisse[s] = wert

    def kurve() -> list[tuple[float, int, float]]:
        return [(s, n, f) for s, (n, f) in sorted(ergebnisse.items())]

    start = time.perf_counter()
    auswerten(SCAN_STUETZSTELLEN[len(SCAN_STUETZSTELLEN) // 2])
    zeit_je_stelle = time.perf_counter() - start
    # Die Auswahl der Stützstellen bleibt wie zuvor an der Zeit einer einzelnen gemessen; nur die Auswertung läuft
    # danach nebeneinander und ist damit früher fertig.
    if zeit_je_stelle * len(SCAN_STUETZSTELLEN) <= SCAN_ZEIT_MAX_S:
        auswerten(*SCAN_STUETZSTELLEN)
    else:
        # Langsames Bild: nur die Mitte und vier weitere Stützstellen, dann ±0,1 um den Treffer,
        # solange das Zeitbudget reicht.
        gewaehlt = SCAN_STUETZSTELLEN_GROB if zeit_je_stelle * len(SCAN_STUETZSTELLEN_GROB) <= SCAN_ZEIT_MAX_S             else SCAN_STUETZSTELLEN_MINIMAL
        auswerten(*gewaehlt)
        treffer = _stabiler_lauf(kurve())
        # beide Nachbarn zusammen dauern nebeneinander so lange wie einer
        if treffer is not None and time.perf_counter() - start + zeit_je_stelle <= SCAN_ZEIT_MAX_S:
            auswerten(treffer - 0.1, treffer + 0.1)
    vorschlag = _stabiler_lauf(kurve())
    return (SCAN_VORSCHLAG_STANDARD if vorschlag is None else float(vorschlag)), kurve()
