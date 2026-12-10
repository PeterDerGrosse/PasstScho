# SPDX-License-Identifier: GPL-3.0-or-later
"""Netz und Kamera der 3D-Vorschau, ohne Qt und ohne Geometriekern (Lastenheft der Suite S32).

Das Netz kommt aus `teil.tessellate` von build123d: Ecken in mm, Dreiecke als Indizes. Gezeichnet
wird flach schattiert; dafür bekommt jedes Dreieck eigene Ecken mit der Normale des Dreiecks.

Koordinaten wie im Bin: mm, z nach oben, Bin mittig um den Ursprung, Unterseite bei z = 0.
Die Kamera kreist um einen Zielpunkt (Orbit), ihre Lage ist eine Drehmatrix (Block 112), Matrizen in der Form
von OpenGL (Spaltenvektoren).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import sprache
from .gridmass import SEITEN, Schale
from .sprache import tx

VORSCHAU_TOLERANZ_MM = 0.2       # Sehnenfehler der Tessellierung; feiner bringt im Bild nichts
VORSCHAU_WINKEL_RAD = 0.5
BODEN_STUFE_MIN = 0.05           # flachster Boden: noch erkennbar gefärbt


def _zahl(wert: float) -> str:
    return sprache.zahl(wert, 1)


def _seite(seite: str) -> str:
    return {"vorne": tx("befunde.seite.vorne"), "rechts": tx("befunde.seite.rechts"),
            "hinten": tx("befunde.seite.hinten"), "links": tx("befunde.seite.links")}.get(seite, seite)


def beschriftung(schale: Schale) -> str:
    """Einblendung der Vorschau, z. B. „3 × 2 × 4 · 125,5 × 83,5 mm · 32,4 mm hoch“."""
    b, t = schale.aussen_mm
    text = tx("vorschau3d.beschriftung.mass", breite=schale.breite, tiefe=schale.tiefe, hoehe=schale.hoehe,
              aussen_breite=_zahl(b), aussen_tiefe=_zahl(t), gesamthoehe=_zahl(schale.gesamthoehe_mm))
    if schale.mit_ueberstand:              # S28b
        seiten = tx("befunde.trenner").join(tx("vorschau3d.beschriftung.seite", seite=_seite(s), mm=_zahl(u))
                                            for s, u in zip(SEITEN, schale.ueberstand) if u > 0)
        text = tx("vorschau3d.beschriftung.mit_ueberstand", text=text, seiten=seiten)
    return text


FARBIG = -1.0                    # Stufe der Dreiecke in der zweiten Farbe (S27b)
ROT = -2.0                       # Stufe der Dreiecke in einer fehlerhaften Tasche (Block 102)
ROT_RASTER_MM = 0.25             # Auflösung der Maske, mit der Dreiecke den roten Taschen zugeordnet werden


@dataclass
class Netz:
    """Dreiecksnetz: Ecken (N, 3) in mm, Dreiecke (M, 3) als Indizes in die Ecken. `farbig` (M,) markiert Dreiecke
    des Körpers in der zweiten Farbe (S27); None: keine."""

    ecken: np.ndarray
    dreiecke: np.ndarray
    farbig: np.ndarray | None = None

    def __post_init__(self) -> None:
        self.ecken = np.asarray(self.ecken, dtype=np.float32).reshape(-1, 3)
        self.dreiecke = np.asarray(self.dreiecke, dtype=np.uint32).reshape(-1, 3)
        if self.farbig is not None:
            self.farbig = np.asarray(self.farbig, dtype=bool).reshape(-1)

    @property
    def leer(self) -> bool:
        return len(self.dreiecke) == 0

    def rahmen(self) -> tuple[np.ndarray, np.ndarray]:
        """Kleinste und größte Ecke (achsparalleler Rahmen)."""
        if len(self.ecken) == 0:
            return np.zeros(3), np.zeros(3)
        return self.ecken.min(axis=0).astype(float), self.ecken.max(axis=0).astype(float)

    def normalen(self) -> np.ndarray:
        """Einheitsnormale je Dreieck (M, 3) nach der Windungsrichtung; entartete Dreiecke bekommen (0, 0, 1)."""
        p = self.ecken[self.dreiecke].astype(np.float64)
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        laenge = np.linalg.norm(n, axis=1)
        n[laenge < 1e-12] = (0.0, 0.0, 1.0)
        laenge[laenge < 1e-12] = 1.0
        return (n / laenge[:, None]).astype(np.float32)

    def treffer(self, anfang, richtung, ebene: tuple[np.ndarray, float] | None = None) -> np.ndarray | None:
        """Nächster Schnittpunkt des Strahls mit dem Netz (Möller-Trumbore, alle Dreiecke auf einmal); None ohne.
        Mit `ebene` (n, d) zählen nur Treffer mit n · p ≤ d (Querschnitt, Block 146: die weggeschnittene Seite nicht)."""
        if len(self.dreiecke) == 0:
            return None
        o, d = np.asarray(anfang, dtype=np.float64), np.asarray(richtung, dtype=np.float64)
        p = self.ecken[self.dreiecke].astype(np.float64)
        e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
        h = np.cross(d, e2)
        a = np.einsum("ij,ij->i", e1, h)
        gueltig = np.abs(a) > 1e-12
        f = np.where(gueltig, 1.0 / np.where(gueltig, a, 1.0), 0.0)
        s = o - p[:, 0]
        u = f * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, e1)
        v = f * (q @ d)
        t = f * np.einsum("ij,ij->i", e2, q)
        getroffen = gueltig & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-9)
        if ebene is not None:
            n_, d_ = np.asarray(ebene[0], dtype=np.float64), float(ebene[1])
            getroffen &= (o @ n_ + t * float(d @ n_)) <= d_
        if not getroffen.any():
            return None
        return o + d * float(t[getroffen].min())

    def flach(self) -> np.ndarray:
        """Ecken je Dreieck mit Dreiecksnormale, verschränkt (3M, 6): x, y, z, nx, ny, nz – für glDrawArrays."""
        lage = self.ecken[self.dreiecke].reshape(-1, 3)
        normale = np.repeat(self.normalen(), 3, axis=0)
        return np.ascontiguousarray(np.hstack([lage, normale]), dtype=np.float32)

    def stufen(self, oben_mm: float, tiefste_mm: float | None = None) -> np.ndarray:
        """Tiefe je Dreieck für die Farbe der Böden (S39): waagerechte, nach oben zeigende Flächen unter der Oberkante
        bekommen ihre Tiefe ab Oberkante geteilt durch die tiefste (0 bis 1, mindestens BODEN_STUFE_MIN), alle
        anderen 0. So sind Taschenboden, Sockel und tiefere Formen in der Vorschau farblich abgestuft."""
        if len(self.dreiecke) == 0:
            return np.zeros(0, np.float32)
        z = self.ecken[self.dreiecke][:, :, 2].mean(axis=1)
        tiefe = oben_mm - z
        boden = (self.normalen()[:, 2] > 0.9) & (tiefe > 0.05)
        if tiefste_mm is None:
            tiefste_mm = float(tiefe[boden].max()) if boden.any() else 1.0
        wert = np.clip(tiefe / max(tiefste_mm, 1e-6), BODEN_STUFE_MIN, 1.0)
        stufe = np.where(boden, wert, 0.0).astype(np.float32)
        if self.farbig is not None:
            stufe[self.farbig] = FARBIG
        return stufe

    def flach_mit_stufen(self, oben_mm: float | None) -> np.ndarray:
        """Wie `flach`, dazu je Ecke die Stufe ihres Dreiecks (3M, 7); ohne Oberkante überall 0."""
        if oben_mm is None:
            stufe = np.zeros(len(self.dreiecke), np.float32)
            if self.farbig is not None:
                stufe[self.farbig] = FARBIG
        else:
            stufe = self.stufen(oben_mm)
        return np.ascontiguousarray(np.hstack([self.flach(), np.repeat(stufe, 3)[:, None]]), dtype=np.float32)

    def in_bereichen(self, bereiche: list[tuple[np.ndarray, float, float, float]]) -> np.ndarray:
        """Maske (M,) der Dreiecke, deren Mittelpunkt in einem der Bereiche liegt (Block 102). Ein Bereich ist
        (Umriss (K, 2) in mm, Rand in mm, z von, z bis): innerhalb des Umrisses oder höchstens `Rand` davon entfernt
        und zwischen den Höhen. Gerastert mit ROT_RASTER_MM, so genau wie nötig für eine Färbung."""
        import cv2
        treffer = np.zeros(len(self.dreiecke), bool)
        if not bereiche or len(self.dreiecke) == 0:
            return treffer
        mitte = self.ecken[self.dreiecke].mean(axis=1)
        for umriss, rand, z0, z1 in bereiche:
            u = np.asarray(umriss, dtype=float)
            if len(u) < 3:
                continue
            lo, hi = u.min(axis=0) - rand - 1.0, u.max(axis=0) + rand + 1.0
            wahl = ((mitte[:, 2] >= z0) & (mitte[:, 2] <= z1) & np.all(mitte[:, :2] >= lo, axis=1)
                    & np.all(mitte[:, :2] <= hi, axis=1))
            if not wahl.any():
                continue
            groesse = np.ceil((hi - lo) / ROT_RASTER_MM).astype(int) + 1
            maske = np.zeros((groesse[1], groesse[0]), np.uint8)
            cv2.fillPoly(maske, [np.round((u - lo) / ROT_RASTER_MM).astype(np.int32)], 1)
            r = int(math.ceil(rand / ROT_RASTER_MM))
            if r > 0:
                maske = cv2.dilate(maske, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
            idx = np.flatnonzero(wahl)
            ij = np.clip(np.round((mitte[idx, :2] - lo) / ROT_RASTER_MM).astype(int), 0, groesse - 1)
            treffer[idx[maske[ij[:, 1], ij[:, 0]] > 0]] = True
        return treffer


def netz_aus_teil(teil, toleranz_mm: float = VORSCHAU_TOLERANZ_MM, winkel_rad: float = VORSCHAU_WINKEL_RAD) -> Netz:
    """Netz eines build123d-Körpers. Das Modul selbst lädt build123d nicht."""
    ecken, dreiecke = teil.tessellate(toleranz_mm, winkel_rad)
    return Netz(np.array([(v.X, v.Y, v.Z) for v in ecken], dtype=np.float32).reshape(-1, 3),
                np.array(dreiecke, dtype=np.uint32).reshape(-1, 3))


def netz_vereinigen(grund: Netz, farbe: Netz) -> Netz:
    """Beide Körper in einem Netz; die Dreiecke von `farbe` sind als zweite Farbe markiert."""
    ecken = np.vstack([grund.ecken, farbe.ecken])
    dreiecke = np.vstack([grund.dreiecke, farbe.dreiecke + len(grund.ecken)])
    farbig = np.concatenate([np.zeros(len(grund.dreiecke), bool) if grund.farbig is None else grund.farbig,
                             np.ones(len(farbe.dreiecke), bool)])
    return Netz(ecken, dreiecke, farbig)


# Kamera

def _normiert(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else v


def blickmatrix(auge: np.ndarray, ziel: np.ndarray, oben: np.ndarray) -> np.ndarray:
    """Welt → Kamera wie gluLookAt (Kamera schaut entlang −z)."""
    vorne = _normiert(ziel - auge)
    rechts = _normiert(np.cross(vorne, oben))
    hoch = np.cross(rechts, vorne)
    m = np.identity(4)
    m[0, :3], m[1, :3], m[2, :3] = rechts, hoch, -vorne
    m[:3, 3] = -m[:3, :3] @ auge
    return m


def perspektive(sichtwinkel_grad: float, seitenverhaeltnis: float, nah: float, fern: float) -> np.ndarray:
    """Projektion wie gluPerspective; Sichtwinkel senkrecht."""
    f = 1.0 / math.tan(math.radians(sichtwinkel_grad) / 2)
    m = np.zeros((4, 4))
    m[0, 0] = f / seitenverhaeltnis
    m[1, 1] = f
    m[2, 2] = (fern + nah) / (nah - fern)
    m[2, 3] = 2 * fern * nah / (nah - fern)
    m[3, 2] = -1.0
    return m


def _drehung(achse, winkel_grad: float) -> np.ndarray:
    """Drehmatrix (3, 3) um eine Achse (wird normiert) nach der Rechte-Hand-Regel."""
    achse = _normiert(np.asarray(achse, dtype=float))
    w = math.radians(winkel_grad)
    x, y, z = achse
    k = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    return np.identity(3) + math.sin(w) * k + (1 - math.cos(w)) * (k @ k)


def _lage_aus_winkeln(azimut_grad: float, hoehe_grad: float) -> np.ndarray:
    """Lage ohne Rollen: Spalten rechts, hoch, hinten (vom Ziel zum Auge) in Weltkoordinaten."""
    a, h = math.radians(azimut_grad), math.radians(hoehe_grad)
    hinten = np.array([math.cos(h) * math.cos(a), math.cos(h) * math.sin(a), math.sin(h)])
    rechts = _normiert(np.cross(-hinten, np.array([0.0, 0.0, 1.0])))
    hoch = np.cross(hinten, rechts)
    return np.column_stack([rechts, hoch, hinten])


@dataclass
class Kamera:
    """Orbit-Kamera: kreist im Abstand `abstand` um `ziel`. Die Lage steht als Drehmatrix in `lage` (Spalten:
    Bildschirm rechts, Bildschirm hoch, hinten = vom Ziel zum Auge, in Weltkoordinaten), damit die 3D-Maus frei um
    die Bildschirmachsen drehen und rollen kann (Block 112). `azimut_grad` (von der x-Achse gegen den Uhrzeigersinn)
    und `hoehe_grad` (über der xy-Ebene) beschreiben die Blickrichtung und werden mitgeführt; nach freiem Drehen
    aus der Matrix zurückgerechnet. Startansicht: schräg von vorne rechts oben, ohne Rollen."""

    START_AZIMUT = -60.0
    START_HOEHE = 30.0
    HOEHE_GRENZE = 89.0              # Maus-Ziehen: nicht über die Pole kippen

    azimut_grad: float = START_AZIMUT
    hoehe_grad: float = START_HOEHE
    abstand: float = 200.0
    ziel: np.ndarray = field(default_factory=lambda: np.zeros(3))
    sichtwinkel_grad: float = 30.0
    seitenverhaeltnis: float = 1.0
    radius: float = 50.0             # Radius der Kugel um das Netz, für Zoomgrenzen und Tiefenbereich
    lage: np.ndarray | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.lage is None:
            self.lage = _lage_aus_winkeln(self.azimut_grad, self.hoehe_grad)

    def winkel_setzen(self, azimut_grad: float, hoehe_grad: float) -> None:
        """Blickrichtung aus Winkeln, ohne Rollen."""
        self.azimut_grad, self.hoehe_grad = azimut_grad, hoehe_grad
        self.lage = _lage_aus_winkeln(azimut_grad, hoehe_grad)

    def ohne_rollen(self) -> bool:
        """Bildschirm-x waagrecht und oben oben: die Lage folgt allein aus Azimut und Höhe."""
        return abs(self.lage[2, 0]) < 1e-6 and self.lage[2, 1] > 0

    def auge(self) -> np.ndarray:
        return self.ziel + self.abstand * self.lage[:, 2]

    def ansicht(self) -> np.ndarray:
        """Welt → Kamera (Kamera schaut entlang −z), aus der Lage."""
        m = np.identity(4)
        m[:3, :3] = self.lage.T
        m[:3, 3] = -self.lage.T @ self.auge()
        return m

    def projektion(self) -> np.ndarray:
        nah = max(self.abstand - 3 * self.radius, self.abstand / 100, 0.1)
        fern = self.abstand + 3 * self.radius
        return perspektive(self.sichtwinkel_grad, self.seitenverhaeltnis, nah, fern)

    def matrix(self) -> np.ndarray:
        return self.projektion() @ self.ansicht()

    def projizieren(self, punkte) -> np.ndarray:
        """Punkte (N, 3) in normierte Bildkoordinaten (N, 3), sichtbar ist −1 bis 1."""
        p = np.atleast_2d(np.asarray(punkte, dtype=float))
        h = np.hstack([p, np.ones((len(p), 1))]) @ self.matrix().T
        return h[:, :3] / h[:, 3:4]

    def einpassen(self, kleinste, groesste, rand: float = 1.1) -> None:
        """Ziel in die Mitte des Rahmens, Abstand so, dass die umhüllende Kugel ins Bild passt. Winkel bleiben."""
        kleinste, groesste = np.asarray(kleinste, dtype=float), np.asarray(groesste, dtype=float)
        self.ziel = (kleinste + groesste) / 2
        self.radius = max(float(np.linalg.norm(groesste - kleinste)) / 2, 1.0)
        halb = math.radians(self.sichtwinkel_grad) / 2
        if self.seitenverhaeltnis < 1:            # schmales Bild: der waagrechte Winkel ist der kleinere
            halb = math.atan(math.tan(halb) * self.seitenverhaeltnis)
        self.abstand = self.radius * rand / math.sin(halb)

    def zuruecksetzen(self, kleinste, groesste) -> None:
        """Startlage ohne Rollen, dann einpassen."""
        self.winkel_setzen(self.START_AZIMUT, self.START_HOEHE)
        self.einpassen(kleinste, groesste)

    def drehen(self, d_azimut_grad: float, d_hoehe_grad: float) -> None:
        """Orbit wie mit der Maus: links/rechts um die Welt-Hochachse z, auf/ab um die Bildschirm-x-Achse. Ohne
        Rollen wie bisher über die Winkel, Höhe auf ±HOEHE_GRENZE begrenzt; steht sie schon darüber (3D-Maus), geht
        es nur zurück, ohne Sprung. Mit Rollen (oder kopfüber) frei über die Matrix, ohne Grenze: dort hat die
        Höhe keine feste Richtung im Bild, eine Grenze würde eine Zugrichtung sperren."""
        if self.ohne_rollen():
            grenze, h = self.HOEHE_GRENZE, self.hoehe_grad
            neu = h + d_hoehe_grad
            if d_hoehe_grad > 0 and neu > grenze:
                neu = max(grenze, h)
            elif d_hoehe_grad < 0 and neu < -grenze:
                neu = min(-grenze, h)
            self.winkel_setzen((self.azimut_grad + d_azimut_grad) % 360, neu)
            return
        lage = _drehung((0.0, 0.0, 1.0), d_azimut_grad) @ self.lage
        # Kippen um Bildschirm-x; positiv hebt den Blick wie im Pfad ohne Rollen
        self._lage_setzen(_drehung(lage[:, 0], -d_hoehe_grad) @ lage)

    def drehen_bild(self, rx_grad: float, ry_grad: float, rz_grad: float) -> None:
        """Das Teil um die Bildschirmachsen drehen (3D-Maus im Objektmodus, Block 112): rx um Bildschirm-x
        (rechts), ry um Bildschirm-y (hoch), rz um die Blickachse (zum Betrachter), Rechte-Hand-Regel. Die Kamera
        dreht dafür gegensinnig um das Ziel."""
        w = np.array([rx_grad, ry_grad, rz_grad], dtype=float)
        betrag = float(np.linalg.norm(w))
        if betrag < 1e-12:
            return
        self._lage_setzen(self.lage @ _drehung(w, -betrag))

    def _lage_setzen(self, lage: np.ndarray) -> None:
        """Lage übernehmen, orthonormal halten (läuft mit 120 Hz) und Azimut und Höhe nachführen."""
        u, _s, vt = np.linalg.svd(lage)
        lage = u @ vt
        if np.linalg.det(lage) < 0:          # kann bei Rundung nicht passieren, sicher ist sicher
            lage[:, 0] = -lage[:, 0]
        self.lage = lage
        hinten = lage[:, 2]
        self.hoehe_grad = math.degrees(math.asin(max(-1.0, min(1.0, float(hinten[2])))))
        if math.hypot(hinten[0], hinten[1]) > 1e-9:
            self.azimut_grad = math.degrees(math.atan2(hinten[1], hinten[0])) % 360

    def zoomen(self, stufen: float) -> None:
        """Positive Stufen fahren heran; je Stufe 15 %."""
        self.abstand = min(self.radius * 30, max(self.radius * 0.3, self.abstand * 0.85 ** stufen))

    def strahl(self, x_px: float, y_px: float, breite_px: int, hoehe_px: int) -> tuple[np.ndarray, np.ndarray]:
        """Sehstrahl durch einen Bildpunkt (y nach unten): Anfang und Richtung (Einheitsvektor) in mm. Für das
        Anklicken der Kanten in der 3D-Vorschau (S24)."""
        x = 2 * x_px / max(breite_px, 1) - 1
        y = 1 - 2 * y_px / max(hoehe_px, 1)
        umkehr = np.linalg.inv(self.matrix())
        nah, fern = (umkehr @ np.array([x, y, z, 1.0]) for z in (-1.0, 1.0))
        nah, fern = nah[:3] / nah[3], fern[:3] / fern[3]
        richtung = fern - nah
        return nah, richtung / np.linalg.norm(richtung)

    def verschieben(self, dx_px: float, dy_px: float, hoehe_px: int) -> None:
        """Ziel in der Bildebene mitziehen, sodass der Punkt im Ziel der Maus folgt (y der Maus nach unten)."""
        m = self.ansicht()
        rechts, hoch = m[0, :3], m[1, :3]
        mm_je_px = 2 * self.abstand * math.tan(math.radians(self.sichtwinkel_grad) / 2) / max(hoehe_px, 1)
        self.ziel = self.ziel - rechts * dx_px * mm_je_px + hoch * dy_px * mm_je_px
