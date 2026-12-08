# SPDX-License-Identifier: GPL-3.0-or-later
"""Konturen in Millimeter umrechnen, vereinfachen, Offset anwenden (Lastenheft F18 bis F20, F28).

Koordinatensystem der Ausgabe: Nullpunkt an der Blattecke, die im Foto unten
links liegt, x nach rechts, y nach oben, Einheit Millimeter.

Ablauf je Werkzeug: Pixelkontur -> px_nach_mm -> offset_punkte -> vereinfachen -> Kontur.
Feinschliff (F59): punkt_verschieben, punkt_einfuegen, punkt_entfernen ändern eine fertige Kontur von Hand,
segment_biegen und segment_gerade machen aus einem Segment einen Kreisbogen und zurück (Block 145).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import Enum

import cv2
import numpy as np

from . import GRIDFINITY_RASTER_MM, PX_PRO_MM


class Darstellung(Enum):
    POLYGON = "polygon"       # nur gerade Segmente
    GEOMETRIE = "geometrie"   # Geraden und Kreisbögen, an die Kontur angepasst


@dataclass
class Segment:
    """Ein Konturstück: Gerade oder Kreisbogen zwischen zwei Punkten."""

    start: tuple[float, float]
    ende: tuple[float, float]
    bulge: float = 0.0        # 0 = Gerade, sonst DXF-Bulge = tan(Öffnungswinkel/4), positiv = gegen den Uhrzeigersinn
    # Herkunft im Geometrie-Modus: "gerade", "bogen" oder "rest" (Stück aus Douglas-Peucker); leer beim Polygon
    art: str = field(default="", compare=False)

    @property
    def ist_bogen(self) -> bool:
        return abs(self.bulge) > 1e-9

    def radius(self) -> float:
        """Radius des Bogens, 0 bei einer Geraden."""
        if not self.ist_bogen:
            return 0.0
        sehne = math.dist(self.start, self.ende)
        winkel = 4 * math.atan(abs(self.bulge))
        return sehne / (2 * math.sin(winkel / 2))


@dataclass
class Kontur:
    """Geschlossene Kontur in mm. Das Ende des letzten Segments ist der Start des ersten."""

    segmente: list[Segment]

    @property
    def punkte(self) -> np.ndarray:
        return np.array([s.start for s in self.segmente], dtype=float)

    @property
    def anzahl_boegen(self) -> int:
        return sum(1 for s in self.segmente if s.ist_bogen)

    def anzahl(self, art: str) -> int:
        """Segmente einer Herkunft im Geometrie-Modus: "gerade", "bogen" oder "rest"."""
        return sum(1 for s in self.segmente if s.art == art)


@dataclass
class Abmessungen:
    laenge_mm: float          # längere Seite des kleinsten umschließenden Rechtecks
    breite_mm: float
    winkel_grad: float        # Drehung dieses Rechtecks gegen die x-Achse
    gridfinity_laenge: int    # nötige 42-mm-Einheiten, aufgerundet
    gridfinity_breite: int


def px_nach_mm(kontur_px: np.ndarray, hoehe_px: int) -> np.ndarray:
    """Pixelkoordinaten (OpenCV, y nach unten) in mm (y nach oben, Nullpunkt unten links).

    Konturpixel liegen mit ihrer Mitte bei (x + 0,5, y + 0,5); der Bildrand ist die Blattkante.
    """
    p = np.asarray(kontur_px, dtype=float).reshape(-1, 2)
    x_mm = (p[:, 0] + 0.5) / PX_PRO_MM
    y_mm = (hoehe_px - (p[:, 1] + 0.5)) / PX_PRO_MM
    return np.stack([x_mm, y_mm], axis=1)


def mm_nach_px(punkte_mm: np.ndarray, hoehe_px: int) -> np.ndarray:
    """Umkehrung von px_nach_mm, für die Anzeige über dem entzerrten Bild."""
    p = np.asarray(punkte_mm, dtype=float).reshape(-1, 2)
    x = p[:, 0] * PX_PRO_MM - 0.5
    y = hoehe_px - p[:, 1] * PX_PRO_MM - 0.5
    return np.stack([x, y], axis=1)


def _segmente_aus_punkten(punkte: np.ndarray) -> list[Segment]:
    n = len(punkte)
    return [Segment(tuple(punkte[i]), tuple(punkte[(i + 1) % n])) for i in range(n)]


def vereinfachen_polygon(punkte_mm: np.ndarray, toleranz_mm: float) -> Kontur:
    """Douglas-Peucker-Vereinfachung zu einem geschlossenen Polygonzug."""
    p = np.asarray(punkte_mm, dtype=np.float32).reshape(-1, 1, 2)
    if len(p) < 3:
        return Kontur(_segmente_aus_punkten(p.reshape(-1, 2).astype(float)))
    vereinfacht = cv2.approxPolyDP(p, float(toleranz_mm), True).reshape(-1, 2).astype(float)
    if len(vereinfacht) < 3:
        vereinfacht = p.reshape(-1, 2).astype(float)[[0, len(p) // 3, 2 * len(p) // 3]]
    return Kontur(_segmente_aus_punkten(vereinfacht))


def _kreis_anpassen(punkte: np.ndarray) -> tuple[np.ndarray, float, float] | None:
    """Algebraische Kreisanpassung (Kåsa). Liefert Mittelpunkt, Radius, größte Abweichung."""
    if len(punkte) < 3:
        return None
    x, y = punkte[:, 0], punkte[:, 1]
    a = np.column_stack([x, y, np.ones_like(x)])
    b = x * x + y * y
    try:
        (d, e, f), *_ = np.linalg.lstsq(a, b, rcond=None)
    except np.linalg.LinAlgError:
        return None
    mitte = np.array([d / 2, e / 2])
    r2 = f + mitte @ mitte
    if r2 <= 0:
        return None
    radius = math.sqrt(r2)
    abweichung = float(np.max(np.abs(np.linalg.norm(punkte - mitte, axis=1) - radius)))
    return mitte, radius, abweichung


def _bulge(start: np.ndarray, ende: np.ndarray, mitte: np.ndarray, zwischenpunkt: np.ndarray) -> float:
    """DXF-Bulge für den Bogen von start nach ende um mitte, der durch zwischenpunkt läuft."""
    a_start = math.atan2(*(start - mitte)[::-1])
    a_ende = math.atan2(*(ende - mitte)[::-1])
    a_mitte = math.atan2(*(zwischenpunkt - mitte)[::-1])
    gegen_uhr = (a_ende - a_start) % (2 * math.pi)
    mitte_gegen_uhr = (a_mitte - a_start) % (2 * math.pi)
    if mitte_gegen_uhr < gegen_uhr:
        return math.tan(gegen_uhr / 4)
    return -math.tan((2 * math.pi - gegen_uhr) / 4)


# Bögen mit größerem Radius sind von Geraden nicht zu unterscheiden und bringen nichts.
MAX_BOGENRADIUS_MM = 500.0
# Halbkreise (Langlöcher, Rundungen) müssen in einen Bogen passen; längere Bögen werden geteilt.
MAX_BOGENWINKEL = math.radians(190)


# Kürzere Stücke bleiben Polygon (Douglas-Peucker): Geraden und Bögen darunter sind meist Rauschen.
MIN_SEGMENT_MM = 1.5
# Geraden und Bögen wachsen nur bis zu diesem Anteil der Toleranz. Das gierige Wachsen schöpft die
# Grenze immer aus; danach rücken Ecken in Schnittpunkte und Bögen durch feste Endpunkte, das kostet
# noch einmal etwas. Mit 0,9 bleiben an den Beispielbildern 1 bis 3 % der Punkte über der Toleranz
# (höchstens 0,3 mm bei 0,2 mm), mit 1,0 bis zu 10 %; mit 0,8 kostet es 20 bis 40 % mehr Segmente.
FIT_ANTEIL = 0.9
# Zwei Geraden, die um mehr als diesen Winkel abknicken, treffen sich im Schnittpunkt statt im Konturpunkt.
ECKWINKEL_MIN = math.radians(10)
# Ein Bogen braucht mindestens so viele dichte Punkte (0,4 bis 0,8 mm), sonst ist der Kreisfit Zufall.
_BOGEN_MIN_PUNKTE = 8


def _gerade_anpassen(punkte: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Ausgleichsgerade (Hauptachse): Stützpunkt (Schwerpunkt), Einheitsrichtung, größte Abweichung."""
    stuetz = punkte.mean(axis=0)
    d = punkte - stuetz
    cxx, cxy, cyy = float(d[:, 0] @ d[:, 0]), float(d[:, 0] @ d[:, 1]), float(d[:, 1] @ d[:, 1])
    w = 0.5 * math.atan2(2 * cxy, cxx - cyy)
    richtung = np.array([math.cos(w), math.sin(w)])
    abweichung = float(np.max(np.abs(d[:, 0] * richtung[1] - d[:, 1] * richtung[0]))) if len(d) else 0.0
    return stuetz, richtung, abweichung


class _Geradenfit:
    """Ausgleichsgerade über beliebige Bereiche einer Punktfolge. Die Summen liegen kumuliert vor,
    nur die größte Abweichung kostet einen Durchlauf über den Bereich."""

    def __init__(self, punkte: np.ndarray):
        self.ursprung = punkte.mean(axis=0)
        self.q = punkte - self.ursprung              # zentriert, damit die Summen nicht auslöschen
        x, y = self.q[:, 0], self.q[:, 1]
        self.summen = np.vstack([np.zeros(5), np.cumsum(np.stack([x, y, x * x, x * y, y * y], axis=1), axis=0)])

    def anpassen(self, a: int, b: int) -> tuple[np.ndarray, np.ndarray, float]:
        """Wie _gerade_anpassen für die Punkte a bis b (einschließlich)."""
        n = b - a + 1
        sx, sy, sxx, sxy, syy = (self.summen[b + 1] - self.summen[a]) / n
        w = 0.5 * math.atan2(2 * (sxy - sx * sy), (sxx - sx * sx) - (syy - sy * sy))
        richtung = np.array([math.cos(w), math.sin(w)])
        d = self.q[a:b + 1] - (sx, sy)
        abweichung = float(np.max(np.abs(d[:, 0] * richtung[1] - d[:, 1] * richtung[0])))
        return self.ursprung + (sx, sy), richtung, abweichung


class _Kreisfit:
    """Kreisanpassung nach Kåsa wie _kreis_anpassen, über beliebige Bereiche einer Punktfolge.

    Die Momente bis zur dritten Ordnung liegen kumuliert vor (um den Schwerpunkt aller Punkte,
    damit die Differenzen genau bleiben); je Bereich bleibt ein 2 × 2-System und ein Durchlauf für
    die größte Abweichung.
    """

    def __init__(self, punkte: np.ndarray):
        self.ursprung = punkte.mean(axis=0)
        self.q = punkte - self.ursprung
        x, y = self.q[:, 0], self.q[:, 1]
        momente = np.stack([x, y, x * x, x * y, y * y, x ** 3, x * x * y, x * y * y, y ** 3], axis=1)
        self.summen = np.vstack([np.zeros(9), np.cumsum(momente, axis=0)])

    def anpassen(self, a: int, b: int) -> tuple[np.ndarray, float, float] | None:
        n = b - a + 1
        if n < 3:
            return None
        sx, sy, sxx, sxy, syy, sxxx, sxxy, sxyy, syyy = self.summen[b + 1] - self.summen[a]
        mx, my = sx / n, sy / n
        # Zentrale Momente des Bereichs (u = x - mx, v = y - my)
        suu, suv, svv = sxx - n * mx * mx, sxy - n * mx * my, syy - n * my * my
        suuu = sxxx - 3 * mx * sxx + 2 * n * mx ** 3
        svvv = syyy - 3 * my * syy + 2 * n * my ** 3
        suvv = sxyy - 2 * my * sxy - mx * syy + 2 * n * mx * my * my
        suuv = sxxy - 2 * mx * sxy - my * sxx + 2 * n * mx * mx * my
        det = suu * svv - suv * suv
        if abs(det) < 1e-18:
            return None
        ru, rv = suuu + suvv, suuv + svvv                  # Summe u·(u² + v²), v·(u² + v²)
        d = (ru * svv - rv * suv) / det
        e = (rv * suu - ru * suv) / det
        mitte_lokal = np.array([d / 2, e / 2])
        r2 = (suu + svv) / n + mitte_lokal @ mitte_lokal
        if r2 <= 0:
            return None
        radius = math.sqrt(r2)
        mitte = mitte_lokal + (mx, my)
        abweichung = float(np.max(np.abs(np.linalg.norm(self.q[a:b + 1] - mitte, axis=1) - radius)))
        return mitte + self.ursprung, radius, abweichung


def _bogen_durch(punkte: np.ndarray, start: np.ndarray, ende: np.ndarray, mitte: np.ndarray, radius: float,
                 toleranz_mm: float) -> float:
    """Bulge des Bogens von start nach ende, der am besten zu den Punkten passt.

    Start und Ende liegen fest (Ecken der Kontur), frei ist nur die Pfeilhöhe h. Startwert aus dem
    freien Kreisfit (mitte, radius), dann Goldener Schnitt auf h ± 2 · Toleranz, Ziel ist die
    mittlere quadratische Abweichung. Ein flacher Bogen reagiert stark auf eine verschobene Ecke,
    deshalb nicht einfach den alten Mittelpunkt übernehmen.
    """
    sehne = ende - start
    laenge = float(np.hypot(*sehne))
    zwischen = punkte[len(punkte) // 2]
    if laenge < 1e-9:
        return _bulge(start, ende, mitte, zwischen)
    halb = laenge / 2
    mitte_sehne = (start + ende) / 2
    normale = np.array([-sehne[1], sehne[0]]) / laenge

    def zentrum(h: float) -> tuple[np.ndarray, float]:
        r = (h * h + halb * halb) / (2 * abs(h))
        return mitte_sehne + normale * (h - math.copysign(r, h)), r

    def fehler(h: float) -> float:
        if abs(h) < 1e-6:
            return float(np.mean(((punkte - mitte_sehne) @ normale) ** 2))
        c, r = zentrum(h)
        return float(np.mean((np.linalg.norm(punkte - c, axis=1) - r) ** 2))

    scheitel = mitte + radius * (zwischen - mitte) / max(1e-12, float(np.hypot(*(zwischen - mitte))))
    h0 = float((scheitel - mitte_sehne) @ normale)
    lo, hi = h0 - 2 * toleranz_mm, h0 + 2 * toleranz_mm
    g = (math.sqrt(5) - 1) / 2
    x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo)
    f1, f2 = fehler(x1), fehler(x2)
    for _ in range(30):
        if f1 < f2:
            hi, x2, f2 = x2, x1, f1
            x1 = hi - g * (hi - lo)
            f1 = fehler(x1)
        else:
            lo, x1, f1 = x1, x2, f2
            x2 = lo + g * (hi - lo)
            f2 = fehler(x2)
    h = (lo + hi) / 2
    if abs(h) < 1e-6:
        return 0.0
    c, _ = zentrum(h)
    return _bulge(start, ende, c, mitte_sehne + h * normale)


def _laengster_bereich(passt, a: int, grenze: int, erster: int) -> int | None:
    """Größtes b in [a + erster, grenze], für das passt(b) gilt: Schritt verdoppeln, dann halbieren.

    Setzt voraus, dass ein Primitiv, das bis b passt, auch kürzer passt. Für Geraden und Bögen
    innerhalb einer Toleranz ist das praktisch immer so.
    """
    b = min(a + erster, grenze)
    if b <= a or not passt(b):
        return None
    gut, schritt, schlecht = b, erster, None
    while gut < grenze:
        schritt *= 2
        b = min(a + schritt, grenze)
        if passt(b):
            gut = b
        else:
            schlecht = b
            break
    if schlecht is None:
        return gut
    while schlecht - gut > 1:
        m = (gut + schlecht) // 2
        if passt(m):
            gut = m
        else:
            schlecht = m
    return gut


@dataclass
class _Primitiv:
    art: str                      # "gerade", "bogen", "rest"
    a: int                        # Bereich in der dreifachen Punktfolge, a und b eingeschlossen
    b: int
    stuetz: np.ndarray | None = None
    richtung: np.ndarray | None = None
    mitte: np.ndarray | None = None
    radius: float = 0.0
    kurz: bool = False            # kürzer als MIN_SEGMENT_MM

    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        """Abstand der Punkte von der Geraden oder dem Kreis."""
        if self.art == "gerade":
            d = punkte - self.stuetz
            return np.abs(d[:, 0] * self.richtung[1] - d[:, 1] * self.richtung[0])
        return np.abs(np.linalg.norm(punkte - self.mitte, axis=1) - self.radius)


def _schnittpunkt(s1: np.ndarray, r1: np.ndarray, s2: np.ndarray, r2: np.ndarray) -> np.ndarray | None:
    nenner = r1[0] * r2[1] - r1[1] * r2[0]
    if abs(nenner) < 1e-12:
        return None
    d = s2 - s1
    t = (d[0] * r2[1] - d[1] * r2[0]) / nenner
    return s1 + t * r1


class _Zerlegung:
    """Dichte, geschlossene Punktfolge, dreifach abgelegt: Bereiche dürfen über das Ende laufen."""

    def __init__(self, dicht: np.ndarray, toleranz_mm: float):
        self.n = len(dicht)
        self.toleranz = toleranz_mm
        self.fit_toleranz = toleranz_mm * FIT_ANTEIL
        self.ext = np.vstack([dicht, dicht, dicht, dicht[:1]])   # Index n ist wieder Punkt 0
        self.laenge = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(self.ext, axis=0), axis=1))])
        self.fit = _Geradenfit(self.ext)
        self.kreisfit = _Kreisfit(self.ext)
        self._naechstes: dict[int, tuple[int, int | None]] = {}

    def gerade(self, a: int, b: int) -> _Primitiv | None:
        stuetz, richtung, abweichung = self.fit.anpassen(a, b)
        if abweichung > self.fit_toleranz:
            return None
        return _Primitiv("gerade", a, b, stuetz, richtung)

    def bogen(self, a: int, b: int) -> _Primitiv | None:
        """Kreisbogen durch die Punkte a bis b, wenn Abweichung, Radius und Winkel passen."""
        if b - a + 1 < _BOGEN_MIN_PUNKTE or b - a >= self.n:
            return None
        anpassung = self.kreisfit.anpassen(a, b)
        if anpassung is None:
            return None
        mitte, radius, abweichung = anpassung
        if abweichung > self.fit_toleranz or radius > MAX_BOGENRADIUS_MM:
            return None
        if 4 * math.atan(abs(_bulge(self.ext[a], self.ext[b], mitte, self.ext[(a + b) // 2]))) > MAX_BOGENWINKEL:
            return None
        return _Primitiv("bogen", a, b, mitte=mitte, radius=radius)

    def primitiv(self, a: int, b: int) -> _Primitiv | None:
        """Gerade oder Bogen über a bis b, falls eines passt (Gerade zuerst)."""
        return self.gerade(a, b) or self.bogen(a, b)

    def enden(self, a: int) -> tuple[int, int | None]:
        """Wie weit Gerade und Bogen ab a wachsen können (höchstens eine Runde)."""
        if a not in self._naechstes:
            grenze = min(a + self.n, 3 * self.n)
            ende_gerade = _laengster_bereich(lambda b: self.gerade(a, b) is not None, a, grenze, 1)
            ende_bogen = _laengster_bereich(lambda b: self.bogen(a, b) is not None, a, grenze, _BOGEN_MIN_PUNKTE - 1)
            self._naechstes[a] = (ende_gerade, ende_bogen)
        return self._naechstes[a]

    def gierig(self, start: int) -> list[_Primitiv]:
        """Stück für Stück von start bis start + n. Gerade oder Bogen: was zusammen mit dem
        folgenden Stück weiter reicht; bei Gleichstand die Gerade. So ersetzt kein Bogen eine
        scharfe Ecke (Schaftspitze), nur weil er ein paar Punkte mehr deckt."""
        ziel = start + self.n
        teile: list[_Primitiv] = []
        a = start
        while a < ziel:
            ende_gerade, ende_bogen = self.enden(a)
            ende_gerade = min(ende_gerade, ziel)
            ende = ende_gerade
            if ende_bogen is not None and ende_bogen > ende_gerade:
                ende_bogen = min(ende_bogen, ziel)

                def weiter(e: int) -> int:
                    return e if e >= ziel else max(x for x in self.enden(e) if x is not None)

                if weiter(ende_bogen) > weiter(ende_gerade):
                    ende = ende_bogen
            p = (self.bogen(a, ende) if ende != ende_gerade else None) or self.gerade(a, ende_gerade)
            if p is None:                                 # nur bei sehr ungleichmäßigen Punkten
                p = _Primitiv("rest", a, ende_gerade)
            p.kurz = self.laenge[p.b] - self.laenge[p.a] < MIN_SEGMENT_MM
            teile.append(p)
            a = p.b
        # Kurze Stücke: folgen mehrere aufeinander oder ist es ein Bogen, werden sie ein Rest.
        # Eine einzelne kurze Gerade zwischen langen Stücken bleibt (Stirnseite eines Schafts).
        ergebnis: list[_Primitiv] = []
        for p in teile:
            if p.kurz and ergebnis and ergebnis[-1].kurz:
                ergebnis[-1] = _Primitiv("rest", ergebnis[-1].a, p.b, kurz=True)
            else:
                ergebnis.append(p)
        return [_Primitiv("rest", p.a, p.b, kurz=True) if p.kurz and p.art == "bogen" else p for p in ergebnis]

    def verschmelzen(self, teile: list[_Primitiv]) -> list[_Primitiv]:
        """Nachbarn verschmelzen, die zusammen in eine Gerade oder einen Bogen passen. Der Nachbar
        des letzten Stücks ist das erste; das vereinte Stück reicht dann über die Runde hinaus."""
        geaendert = True
        while geaendert and len(teile) > 2:
            geaendert = False
            k = 0
            while k < len(teile) and len(teile) > 2:
                naechstes = (k + 1) % len(teile)
                p, q = teile[k], teile[naechstes]
                b = q.b if naechstes else q.b + self.n
                vereint = self.primitiv(p.a, b) if b <= 3 * self.n else None
                if vereint is not None and self.laenge[b] - self.laenge[p.a] >= MIN_SEGMENT_MM:
                    if naechstes:
                        teile[k:k + 2] = [vereint]
                    else:
                        teile = teile[1:-1] + [vereint]
                    geaendert = True
                else:
                    k += 1
        return teile

    def reste_zerlegen(self, teile: list[_Primitiv]) -> list[_Primitiv]:
        """Reste in Douglas-Peucker-Stücke zerlegen; ein Rest aus einem einzigen Stück ist eine Gerade."""
        stuecke: list[_Primitiv] = []
        for p in teile:
            if p.art != "rest":
                stuecke.append(p)
                continue
            bereich = self.ext[p.a:p.b + 1]
            dp = cv2.approxPolyDP(bereich.astype(np.float32).reshape(-1, 1, 2), float(self.toleranz), False)
            idx = {p.a + int(np.argmin(np.linalg.norm(bereich - e, axis=1))) for e in dp.reshape(-1, 2)}
            idx = sorted(idx | {p.a, p.b})
            if len(idx) == 2:
                stuetz, richtung, _ = self.fit.anpassen(p.a, p.b)
                stuecke.append(_Primitiv("gerade", p.a, p.b, stuetz, richtung))
            else:
                stuecke.extend(_Primitiv("rest", i, j) for i, j in zip(idx, idx[1:]))
        return stuecke

    def grenzen_schieben(self, stuecke: list[_Primitiv], runden: int = 3) -> list[_Primitiv]:
        """Übergänge zwischen zwei angepassten Stücken dorthin legen, wo die Punkte besser zum
        Nachbarn passen, und neu anpassen. Ein Stück wächst gierig bis zu einer Toleranz über den
        Übergang hinaus (in einen Bogen hinein, um eine Ecke herum) und verbiegt dabei den Fit des
        Nachbarn. Verletzt ein Stück danach die Toleranz, bleibt die vorige Runde."""
        m = len(stuecke)
        if m < 2:
            return stuecke
        for _ in range(runden):
            neu = [_Primitiv(p.art, p.a, p.b, p.stuetz, p.richtung, p.mitte, p.radius) for p in stuecke]
            for k in range(m):
                p, q = neu[k], neu[(k + 1) % m]
                if p.art == "rest" or q.art == "rest":
                    continue
                verschiebung = p.b - q.a                       # Vielfaches von n an der Naht
                q_ende = q.b + verschiebung
                min_p = _BOGEN_MIN_PUNKTE if p.art == "bogen" else 2
                min_q = _BOGEN_MIN_PUNKTE if q.art == "bogen" else 2
                fenster = max(5, min((p.b - p.a) // 2, (q.b - q.a) // 2, 40))
                lo, hi = max(p.a + min_p, p.b - fenster), min(q_ende - min_q, p.b + fenster)
                if hi <= lo or q_ende > 3 * self.n:
                    continue
                punkte = self.ext[lo:hi + 1]
                fp, fq = p.abstand(punkte) ** 2, q.abstand(punkte) ** 2
                kosten = np.cumsum(fp) + np.cumsum(fq[::-1])[::-1]
                j = lo + int(np.argmin(kosten))
                p.b, q.a = j, j - verschiebung
            for k, p in enumerate(neu):
                if p.a >= self.n:
                    p.a, p.b = p.a - self.n, p.b - self.n
                elif p.a < 0:
                    p.a, p.b = p.a + self.n, p.b + self.n
                if p.art != "rest":
                    passend = self.gerade(p.a, p.b) if p.art == "gerade" else self.bogen(p.a, p.b)
                    if passend is None:
                        return stuecke
                    neu[k] = passend
            stuecke = neu
        return stuecke

    def kurz(self, p: _Primitiv) -> bool:
        return self.laenge[p.b] - self.laenge[p.a] < MIN_SEGMENT_MM

    def ecke(self, p: _Primitiv, q: _Primitiv, anfang: np.ndarray) -> np.ndarray | None:
        """Schnittpunkt der Geraden p und q (q folgt auf p, ihre Bereiche decken die Punkte
        dazwischen), wenn sie um mehr als ECKWINKEL_MIN abknicken, er weniger als 2 · Toleranz von
        der Kontur liegt und hinter dem Anfang von p und vor dem Ende von q."""
        if p.art != "gerade" or q.art != "gerade":
            return None
        ext = self.ext
        r1 = p.richtung if p.richtung @ (ext[p.b] - ext[p.a]) >= 0 else -p.richtung
        r2 = q.richtung if q.richtung @ (ext[q.b] - ext[q.a]) >= 0 else -q.richtung
        if math.acos(max(-1.0, min(1.0, float(r1 @ r2)))) <= ECKWINKEL_MIN:
            return None
        x = _schnittpunkt(p.stuetz, r1, q.stuetz, r2)
        if x is None:
            return None
        umgebung = np.vstack([ext[p.a:p.b + 1], ext[q.a:q.b + 1]])
        if np.min(np.linalg.norm(umgebung - x, axis=1)) >= 2 * self.toleranz:
            return None
        if (x - anfang) @ r1 <= 0 or (ext[q.b] - x) @ r2 <= 0:
            return None
        return x

    def ecken_schliessen(self, stuecke: list[_Primitiv]) -> list[_Primitiv]:
        """Kurze Stücke (zusammen unter MIN_SEGMENT_MM) zwischen zwei langen Geraden fallen weg, wenn
        sich die Geraden nahe der Kontur schneiden: Fase oder kleine Rundung an einer Ecke."""
        stuecke = list(stuecke)
        geaendert = True
        while geaendert and len(stuecke) > 4:
            geaendert = False
            m = len(stuecke)
            for k, p in enumerate(stuecke):
                if p.art != "gerade" or self.kurz(p):
                    continue
                lauf, laenge, j = [], 0.0, (k + 1) % m
                while self.kurz(stuecke[j]) and j != k:
                    lauf.append(j)
                    laenge += self.laenge[stuecke[j].b] - self.laenge[stuecke[j].a]
                    j = (j + 1) % m
                q = stuecke[j]
                if not lauf or j == k or laenge >= MIN_SEGMENT_MM or q.art != "gerade" or self.kurz(q):
                    continue
                q_neu = _Primitiv(q.art, stuecke[lauf[0]].a, q.b, q.stuetz, q.richtung)
                if q_neu.a > q_neu.b:
                    q_neu.a -= self.n
                if q_neu.a < 0:
                    q_neu.a, q_neu.b = q_neu.a + self.n, q_neu.b + self.n
                if self.ecke(p, q_neu, self.ext[p.a]) is None:
                    continue
                stuecke[j] = q_neu
                stuecke = [s for i, s in enumerate(stuecke) if i not in lauf]
                geaendert = True
                break
        return stuecke

    def kontur(self, stuecke: list[_Primitiv], schnittpunkte: bool) -> Kontur:
        """Segmente aus den Stücken. Ecken: Schnittpunkt zweier Geraden (siehe ecke), sonst der
        Konturpunkt, auf beide angrenzenden Primitive gezogen, damit Gerade und Bogen ihrem Fit
        folgen. Ein Bogen läuft genau durch seine beiden Ecken; seine Pfeilhöhe wird dafür neu
        angepasst (_bogen_durch)."""
        ext, m = self.ext, len(stuecke)

        def projektion(g: _Primitiv, x: np.ndarray) -> np.ndarray:
            if g.art == "gerade":
                return g.stuetz + ((x - g.stuetz) @ g.richtung) * g.richtung
            d = x - g.mitte
            return g.mitte + g.radius * d / max(1e-12, float(np.hypot(*d)))

        ecken = []
        for k, q in enumerate(stuecke):
            p, x = stuecke[k - 1], ext[q.a].copy()
            if p.art != "rest" and q.art != "rest":
                # Abwechselnd auf beide Primitive ziehen: landet im Schnittpunkt oder, wenn sie sich
                # nur fast berühren, zwischen den nächsten Punkten. Bleibt der Konturpunkt, wenn das
                # weiter als die Toleranz von ihm wegführt (schleifender Schnitt zweier Geraden).
                y = x
                for _ in range(8):
                    y_p = projektion(p, y)
                    y = projektion(q, y_p)
                y = (y + y_p) / 2
                if float(np.hypot(*(y - x))) <= self.toleranz:
                    x = y
            ecken.append(x)
        if schnittpunkte:
            for k in range(m):
                x = self.ecke(stuecke[k], stuecke[(k + 1) % m], ecken[k])
                if x is not None:
                    ecken[(k + 1) % m] = x
        punkte = [(float(e[0]), float(e[1])) for e in ecken]
        segmente = []
        for k, p in enumerate(stuecke):
            s, e = punkte[k], punkte[(k + 1) % m]
            bulge = 0.0
            if p.art == "bogen":
                bulge = _bogen_durch(ext[p.a:p.b + 1], np.array(s), np.array(e), p.mitte, p.radius, self.toleranz)
            segmente.append(Segment(s, e, bulge, art=p.art))
        return Kontur(segmente)


def vereinfachen_geometrie(punkte_mm: np.ndarray, toleranz_mm: float) -> Kontur:
    """Vereinfachung zu Geraden und Kreisbögen, die an die dichten Punkte angepasst sind.

    Douglas-Peucker liefert die Ecken, ein erster Durchlauf beginnt an der schärfsten. Von dort
    wächst eine Ausgleichsgerade, solange alle dichten Punkte innerhalb der Toleranz liegen. Sie darf
    über Polygonecken hinweglaufen, ein gerader Schaft wird so eine Linie je Seite. Daneben wächst
    ein Bogen (Radius bis MAX_BOGENRADIUS_MM, Winkel bis MAX_BOGENWINKEL). Der Bogen gewinnt, wenn
    er mehr Punkte deckt und das folgende Stück dadurch weiter reicht. Das nächste Stück beginnt am
    Ende des vorigen. Stücke unter MIN_SEGMENT_MM werden zu Douglas-Peucker-Resten. Der zweite,
    gültige Durchlauf beginnt am Ende des ersten Stücks, also an einem echten Übergang.

    Danach: Nachbarn verschmelzen, die zusammen in ein Primitiv passen; Übergänge auf die Stelle
    schieben, an der die Punkte zum Nachbarn wechseln, und neu anpassen. Ecken: knicken zwei Geraden
    um mehr als ECKWINKEL_MIN ab, liegt die Ecke im Schnittpunkt der Ausgleichsgeraden, sofern er
    weniger als 2 · Toleranz von der Kontur entfernt ist. Sonst und an Bögen bleibt der Konturpunkt.
    Parallelität oder Symmetrie werden nicht erzwungen. Schneidet sich das Ergebnis selbst, gelten
    die Konturpunkte, notfalls das Polygon.
    """
    dicht = np.asarray(punkte_mm, dtype=float).reshape(-1, 2)
    polygon = vereinfachen_polygon(dicht, toleranz_mm)
    if len(dicht) < 6 or len(polygon.segmente) < 3:
        return polygon

    ecken = polygon.punkte
    davor, danach = np.roll(ecken, 1, axis=0) - ecken, np.roll(ecken, -1, axis=0) - ecken
    innenwinkel = np.abs(np.arctan2(davor[:, 0] * danach[:, 1] - davor[:, 1] * danach[:, 0],
                                    (davor * danach).sum(axis=1)))
    start = int(np.argmin(np.linalg.norm(dicht - ecken[int(np.argmin(innenwinkel))], axis=1)))
    z = _Zerlegung(dicht, toleranz_mm)
    erster = z.gierig(start)
    if len(erster) > 1:
        start = erster[0].b % z.n
    stuecke = z.reste_zerlegen(z.verschmelzen(z.gierig(start)))
    stuecke = z.grenzen_schieben(stuecke)
    for teile, schnittpunkte in ((z.ecken_schliessen(stuecke), True), (stuecke, True), (stuecke, False)):
        kontur = z.kontur(teile, schnittpunkte)
        if len(kontur.segmente) >= 2 and not selbstschnitte(kontur_abtasten(kontur)):
            return kontur
    return polygon


def vereinfachen(punkte_mm: np.ndarray, toleranz_mm: float, darstellung: Darstellung) -> Kontur:
    if darstellung is Darstellung.GEOMETRIE:
        return vereinfachen_geometrie(punkte_mm, toleranz_mm)
    return vereinfachen_polygon(punkte_mm, toleranz_mm)


def kontur_abtasten(kontur: Kontur, schritt_mm: float = 0.5) -> np.ndarray:
    """Kontur als dichte Punktfolge, Bögen in Stücke von etwa schritt_mm zerlegt (für die Anzeige)."""
    punkte: list[tuple[float, float]] = []
    for s in kontur.segmente:
        punkte.append(s.start)
        if not s.ist_bogen:
            continue
        start, ende = np.array(s.start), np.array(s.ende)
        winkel = 4 * math.atan(s.bulge)              # vorzeichenbehaftet
        radius = s.radius()
        sehne = ende - start
        mitte_sehne = (start + ende) / 2
        # Abstand Mittelpunkt zur Sehne; Richtung senkrecht zur Sehne, Seite nach Bulge-Vorzeichen
        laenge = np.linalg.norm(sehne)
        if laenge < 1e-9:
            continue
        normale = np.array([-sehne[1], sehne[0]]) / laenge
        abstand = radius * math.cos(winkel / 2)
        zentrum = mitte_sehne + normale * abstand * (1 if s.bulge > 0 else -1)
        a0 = math.atan2(*(start - zentrum)[::-1])
        schritte = max(2, int(abs(winkel) * radius / schritt_mm))
        for k in range(1, schritte):
            a = a0 + winkel * k / schritte
            punkte.append((zentrum[0] + radius * math.cos(a), zentrum[1] + radius * math.sin(a)))
    return np.array(punkte, dtype=float)


def _bogen_zentrum(s: Segment) -> tuple[np.ndarray, float] | None:
    """Mittelpunkt und Radius eines Bogensegments (None bei Geraden oder entarteter Sehne)."""
    if not s.ist_bogen:
        return None
    start, ende = np.array(s.start), np.array(s.ende)
    sehne = ende - start
    laenge = float(np.linalg.norm(sehne))
    if laenge < 1e-9:
        return None
    winkel = 4 * math.atan(s.bulge)
    radius = s.radius()
    normale = np.array([-sehne[1], sehne[0]]) / laenge
    zentrum = (start + ende) / 2 + normale * radius * math.cos(winkel / 2) * (1 if s.bulge > 0 else -1)
    return zentrum, radius


def kontur_kopie(kontur: Kontur) -> Kontur:
    return Kontur([replace(s) for s in kontur.segmente])


def punkt_verschieben(kontur: Kontur, index: int, punkt: tuple[float, float]) -> Kontur:
    """Neue Kontur mit Eckpunkt `index` an `punkt` (mm). Bögen behalten ihren Bulge, laufen also mit."""
    neu = kontur_kopie(kontur)
    n = len(neu.segmente)
    p = (float(punkt[0]), float(punkt[1]))
    neu.segmente[index % n].start = p
    neu.segmente[(index - 1) % n].ende = p
    return neu


def punkt_einfuegen(kontur: Kontur, segment: int, punkt: tuple[float, float]) -> Kontur:
    """Teilt Segment `segment` an der Stelle, die `punkt` am nächsten liegt; ein Bogen bleibt ein Bogen."""
    neu = kontur_kopie(kontur)
    s = neu.segmente[segment]
    start, ende, q = np.array(s.start), np.array(s.ende), np.array(punkt, dtype=float)
    teil = _bogen_zentrum(s)
    b1 = b2 = 0.0
    if teil is not None:
        zentrum, radius = teil
        winkel = 4 * math.atan(s.bulge)
        a_s = math.atan2(*(start - zentrum)[::-1])
        a_q = math.atan2(*(q - zentrum)[::-1])
        w1 = (a_q - a_s) % (2 * math.pi) if winkel > 0 else -((a_s - a_q) % (2 * math.pi))
        if 0 < abs(w1) < abs(winkel):
            a = a_s + w1
            mitte = zentrum + radius * np.array([math.cos(a), math.sin(a)])
            b1, b2 = math.tan(w1 / 4), math.tan((winkel - w1) / 4)
        else:
            teil = None
    if teil is None:
        d = ende - start
        t = float(np.clip(np.dot(q - start, d) / max(float(np.dot(d, d)), 1e-12), 0.0, 1.0))
        mitte = start + t * d
        b1 = b2 = 0.0
    m = (float(mitte[0]), float(mitte[1]))
    neu.segmente[segment:segment + 1] = [Segment(s.start, m, b1, s.art), Segment(m, s.ende, b2, s.art)]
    return neu


def punkt_entfernen(kontur: Kontur, index: int) -> Kontur:
    """Eckpunkt `index` entfernen; die beiden angrenzenden Segmente werden eine Gerade. Mindestens drei Punkte bleiben."""
    n = len(kontur.segmente)
    if n <= 3:
        return kontur_kopie(kontur)
    neu = kontur_kopie(kontur)
    i = index % n
    vor = neu.segmente[(i - 1) % n]
    neu.segmente[(i - 1) % n] = Segment(vor.start, neu.segmente[i].ende, 0.0, vor.art)
    del neu.segmente[i]
    return neu


# Von Hand gebogene Segmente (Block 145): höchstens ein Halbkreis
MAX_BULGE_HAND = 1.0


@dataclass
class Biegung:
    """Was segment_biegen getan hat: Bulge und Radius (0 bei einer Geraden), welcher Fang gegriffen hat ("",
    "gerade" oder "tangente"), an welchem Eckpunkt der Bogen tangential anschließt und wo der Griff sitzt."""

    bulge: float
    radius: float
    fang: str = ""
    anschluss: int | None = None
    mitte: tuple[float, float] = (0.0, 0.0)


def bogenmitte(s: Segment) -> tuple[float, float]:
    """Punkt in der Mitte des Segments: bei einer Geraden die Sehnenmitte, bei einem Bogen der Scheitel (auf der
    Mittelsenkrechten der Sehne, Pfeilhöhe = Bulge · halbe Sehne; positiver Bulge wölbt nach rechts)."""
    start, ende = np.array(s.start, dtype=float), np.array(s.ende, dtype=float)
    sehne = ende - start
    laenge = float(np.hypot(*sehne))
    mitte = (start + ende) / 2
    if laenge < 1e-12 or not s.ist_bogen:
        return float(mitte[0]), float(mitte[1])
    links = np.array([-sehne[1], sehne[0]]) / laenge
    m = mitte - links * s.bulge * laenge / 2
    return float(m[0]), float(m[1])


def _richtung(v) -> float:
    return math.atan2(float(v[1]), float(v[0]))


def _winkel_normal(w: float) -> float:
    """Winkel auf (−π, π]."""
    w = math.fmod(w + math.pi, 2 * math.pi)
    if w <= 0:
        w += 2 * math.pi
    return w - math.pi


def _tangente(s: Segment, am_ende: bool) -> float | None:
    """Laufrichtung des Segments an seinem Anfang oder Ende (Winkel); ein Bogen dreht gegenüber der Sehne um den
    halben Öffnungswinkel. None bei einem Segment ohne Länge."""
    sehne = np.subtract(s.ende, s.start)
    if float(np.hypot(*sehne)) < 1e-9:
        return None
    halb = 2 * math.atan(s.bulge)
    return _richtung(sehne) + (halb if am_ende else -halb)


def _bulge_durch_punkt(start, ende, punkt) -> float:
    """Bulge des Bogens von start nach ende durch punkt (Umfangswinkel): tan((π − ∠start·punkt·ende) / 2), positiv,
    wenn punkt rechts der Laufrichtung liegt. Liegt punkt auf der Verlängerung der Sehne, ±inf."""
    a, e, p = (np.asarray(x, dtype=float) for x in (start, ende, punkt))
    v1, v2 = a - p, e - p
    kreuz = float(v1[0] * v2[1] - v1[1] * v2[0])
    umfang = math.atan2(abs(kreuz), float(v1 @ v2))           # 0 bis π
    d, q = e - a, p - a
    seite = float(d[0] * q[1] - d[1] * q[0])
    if abs(seite) < 1e-12:
        return 0.0 if umfang > math.pi / 2 else math.inf
    b = math.tan((math.pi - umfang) / 2) if umfang > 1e-12 else math.inf
    return b if seite < 0 else -b


def _abstand_zum_segment(s: Segment, punkt) -> float:
    """Abstand von punkt zum Kreis des Bogens bzw. zur Geraden durch die Sehne."""
    p = np.asarray(punkt, dtype=float)
    teil = _bogen_zentrum(s)
    if teil is None:
        a, e = np.array(s.start, dtype=float), np.array(s.ende, dtype=float)
        d = e - a
        laenge = float(np.hypot(*d))
        if laenge < 1e-12:
            return float(np.hypot(*(p - a)))
        return abs(float(d[0] * (p - a)[1] - d[1] * (p - a)[0])) / laenge
    zentrum, radius = teil
    return abs(float(np.hypot(*(p - zentrum))) - radius)


def segment_biegen(kontur: Kontur, index: int, punkt: tuple[float, float], fang: float = 0.0,
                   frei: bool = False, bereich: tuple[float, float] | None = None) -> tuple[Kontur, Biegung]:
    """Segment `index` zum Kreisbogen durch seine Endpunkte und `punkt` (mm) biegen (Feinschliff, Block 145).

    Höchstens ein Halbkreis (|Bulge| ≤ MAX_BULGE_HAND). Fang mit Radius `fang` (mm), außer bei `frei`: zuerst die
    Gerade (punkt nahe der Sehne oder ihrer Verlängerung), dann der knickfreie Anschluss an das vorige oder das
    folgende Segment. Ein Anschluss, der mehr als einen Halbkreis bräuchte, fängt nicht. Die Endpunkte bleiben.
    `bereich` (untere, obere Grenze) engt den Bulge weiter ein, etwa an der Spiegelachse; ein Anschluss außerhalb
    fängt nicht."""
    neu = kontur_kopie(kontur)
    n = len(neu.segmente)
    i = index % n
    s = neu.segmente[i]
    a, e = np.array(s.start, dtype=float), np.array(s.ende, dtype=float)
    sehne = e - a
    if float(np.hypot(*sehne)) < 1e-9:
        return neu, Biegung(s.bulge, s.radius(), mitte=bogenmitte(s))
    roh = _bulge_durch_punkt(a, e, punkt)
    unten, oben = -MAX_BULGE_HAND, MAX_BULGE_HAND
    if bereich is not None:
        unten, oben = max(unten, bereich[0]), min(oben, bereich[1])
    bulge = max(unten, min(oben, roh))
    art, anschluss = "", None
    if not frei and fang > 0:
        if _abstand_zum_segment(Segment(s.start, s.ende), punkt) <= fang:
            bulge, art = 0.0, "gerade"
        else:
            sehne_w = _richtung(sehne)
            kandidaten = []
            davor = _tangente(neu.segmente[(i - 1) % n], am_ende=True)
            if davor is not None:
                kandidaten.append((2 * _winkel_normal(sehne_w - davor), i))
            danach = _tangente(neu.segmente[(i + 1) % n], am_ende=False)
            if danach is not None:
                kandidaten.append((2 * _winkel_normal(danach - sehne_w), (i + 1) % n))
            bester = None
            for winkel, ecke in kandidaten:
                b = math.tan(winkel / 4)
                # nur auf der Seite der Sehne, auf der der Zeiger liegt: der Abstand zählt zum ganzen Kreis, sonst
                # finge auch ein Zeiger am Gegenbogen
                if abs(b) < 1e-9 or not unten - 1e-9 <= b <= oben + 1e-9 or b * roh <= 0:
                    continue
                abstand = _abstand_zum_segment(Segment(s.start, s.ende, b), punkt)
                if abstand <= fang and (bester is None or abstand < bester[0]):
                    bester = (abstand, b, ecke)
            if bester is not None:
                _abstand, bulge, anschluss = bester
                bulge = max(unten, min(oben, bulge))
                art = "tangente"
    if abs(bulge) < 1e-12:
        bulge = 0.0
    neu.segmente[i] = Segment(s.start, s.ende, bulge, "bogen" if bulge else "gerade")
    return neu, Biegung(bulge, neu.segmente[i].radius(), art, anschluss, bogenmitte(neu.segmente[i]))


def segment_gerade(kontur: Kontur, index: int) -> Kontur:
    """Segment `index` wieder als Gerade; die Endpunkte bleiben."""
    neu = kontur_kopie(kontur)
    i = index % len(neu.segmente)
    s = neu.segmente[i]
    neu.segmente[i] = Segment(s.start, s.ende, 0.0, "gerade")
    return neu


def segment_bei(kontur: Kontur, punkt: tuple[float, float]) -> tuple[int, float]:
    """Index des Segments, das `punkt` am nächsten liegt, und der Abstand in mm."""
    bester, abstand = 0, math.inf
    for i, s in enumerate(kontur.segmente):
        dist = segment_abstand(s, punkt)
        if dist < abstand:
            bester, abstand = i, dist
    return bester, abstand


def segment_abstand(s: Segment, punkt: tuple[float, float]) -> float:
    """Kürzester Abstand von `punkt` zum Segment (Strecke oder Bogen), exakt gerechnet. Schnell genug für jede
    Mausbewegung (Block 145; vorher über die abgetastete Kontur)."""
    q = np.asarray(punkt, dtype=float)
    a, e = np.array(s.start, dtype=float), np.array(s.ende, dtype=float)
    teil = _bogen_zentrum(s)
    if teil is not None:
        zentrum, radius = teil
        winkel = 4 * math.atan(s.bulge)
        a_s = math.atan2(*(a - zentrum)[::-1])
        a_q = math.atan2(*(q - zentrum)[::-1])
        w = (a_q - a_s) % (2 * math.pi) if winkel > 0 else -((a_s - a_q) % (2 * math.pi))
        if abs(w) <= abs(winkel):
            return abs(float(np.hypot(*(q - zentrum))) - radius)
        return min(float(np.hypot(*(q - a))), float(np.hypot(*(q - e))))
    d = e - a
    t = float(np.clip(np.dot(q - a, d) / max(float(np.dot(d, d)), 1e-12), 0.0, 1.0))
    return float(np.hypot(*(q - (a + t * d))))


def kontur_gueltig(kontur: Kontur) -> bool:
    """Geschlossen ohne Selbstschnitt (Fusion 360 baut sonst kein Profil daraus)."""
    if len(kontur.segmente) < 3:
        return False
    return not selbstschnitte(kontur_abtasten(kontur))


# Rasterauflösung für den Offset: 0,05 mm, deutlich feiner als die Toleranz.
OFFSET_PX_PRO_MM = 20


def offset_punkte(punkte_mm: np.ndarray, abstand_mm: float, loch: bool = False) -> np.ndarray:
    """Verschiebt eine geschlossene Kontur um abstand_mm nach außen (Werkzeug wächst).

    Für ein Loch (loch=True) schrumpft die Öffnung entsprechend. Gerechnet wird im Raster:
    Kontur füllen, mit einer Kreisscheibe dilatieren bzw. erodieren, Kontur neu abnehmen.
    Ecken werden dabei wie beim echten Offset rund. abstand 0 gibt die Punkte unverändert
    zurück; ein verschwindendes Loch liefert ein leeres Array.
    """
    punkte = np.asarray(punkte_mm, dtype=float).reshape(-1, 2)
    if abs(abstand_mm) < 1e-9 or len(punkte) < 3:
        return punkte
    radius_px = int(round(abs(abstand_mm) * OFFSET_PX_PRO_MM))
    rand = radius_px + 4
    ursprung = punkte.min(axis=0) - rand / OFFSET_PX_PRO_MM
    groesse = np.ceil((punkte.max(axis=0) - ursprung) * OFFSET_PX_PRO_MM).astype(int) + rand
    maske = np.zeros((groesse[1], groesse[0]), dtype=np.uint8)
    raster = np.round((punkte - ursprung) * OFFSET_PX_PRO_MM).astype(np.int32)
    cv2.fillPoly(maske, [raster], 255)

    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius_px + 1, 2 * radius_px + 1))
    waechst = (abstand_mm > 0) != loch
    maske = cv2.dilate(maske, kern) if waechst else cv2.erode(maske, kern)

    konturen, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not konturen:
        return np.zeros((0, 2))
    groesste = max(konturen, key=cv2.contourArea).reshape(-1, 2).astype(float)
    return groesste / OFFSET_PX_PRO_MM + ursprung


def abmessungen(punkte_mm: np.ndarray) -> Abmessungen:
    """Kleinstes umschließendes Rechteck in mm und nötige Gridfinity-Einheiten (aufgerundet)."""
    p = np.asarray(punkte_mm, dtype=np.float32).reshape(-1, 1, 2)
    (_, (b, h), winkel) = cv2.minAreaRect(p)
    laenge, breite = (b, h) if b >= h else (h, b)
    if b < h:
        winkel += 90
    return Abmessungen(
        laenge_mm=float(laenge),
        breite_mm=float(breite),
        winkel_grad=float(winkel % 180),
        gridfinity_laenge=max(1, math.ceil(laenge / GRIDFINITY_RASTER_MM - 1e-6)),
        gridfinity_breite=max(1, math.ceil(breite / GRIDFINITY_RASTER_MM - 1e-6)),
    )


def selbstschnitte(punkte: np.ndarray) -> list[tuple[int, int]]:
    """Paare (i, j) sich kreuzender Seiten eines geschlossenen Polygons; Seite i läuft von Punkt i nach i + 1.

    Benachbarte Seiten (gemeinsamer Eckpunkt) zählen nicht. Für vereinfachte Konturen mit einigen
    hundert Seiten gedacht: alle Paare auf einmal, ohne Schleife.
    """
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    n = len(p)
    if n < 4:
        return []
    a, b = p, np.roll(p, -1, axis=0)
    d = b - a

    def kreuz(u: np.ndarray, v: np.ndarray) -> np.ndarray:
        return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]

    # Seite j relativ zu Seite i: liegen ihre Endpunkte auf verschiedenen Seiten und umgekehrt?
    s1 = kreuz(d[:, None], a[None, :] - a[:, None])
    s2 = kreuz(d[:, None], b[None, :] - a[:, None])
    t1 = kreuz(d[None, :], a[:, None] - a[None, :])
    t2 = kreuz(d[None, :], b[:, None] - a[None, :])
    schnitt = (s1 * s2 < 0) & (t1 * t2 < 0)
    i, j = np.nonzero(np.triu(schnitt, k=2))
    nachbar = (i == 0) & (j == n - 1)
    return [(int(x), int(y)) for x, y in zip(i[~nachbar], j[~nachbar])]
