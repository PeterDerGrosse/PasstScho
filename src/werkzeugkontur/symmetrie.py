# SPDX-License-Identifier: GPL-3.0-or-later
"""Symmetrie-Modus der Erfassung (Block 142): eine Hälfte bearbeiten, die andere gespiegelt.

Eine Achse teilt das Werkzeug in Arbeitsseite und Spiegelseite. Die Arbeitsseite entsteht wie sonst aus Erkennung,
Pinsel und Feinschliff; die Spiegelseite ersetzt die erkannte Hälfte. Gespiegelt wird ganz am Ende, an der fertigen
Kontur (nach Offset und Vereinfachung), damit das Ergebnis exakt symmetrisch ist. Nur der Außenumriss, Innenkonturen
bleiben wie erkannt. Ohne Qt.

    kontur_spiegeln(kontur, a0, a1, seite)   Kontur an der Achse halbieren, Arbeitsseite spiegeln (mm)
    maske_spiegeln / maske_falten            Masken an der Achse spiegeln (Pixel), Pinsel wirkt symmetrisch
    achse_suchen(kontur_px)                  Achse mit bester Deckung von Umriss und Spiegelbild
    arbeitsseite_waehlen(...)                Seite, deren Kontur besser an echten Bildkanten liegt

Achsen stehen als zwei Punkte da. `seite` ist +1 oder −1: das Vorzeichen des Kreuzprodukts (a1 − a0) × (p − a0) für
Punkte p der Arbeitsseite. Pixel (y nach unten) und mm (y nach oben) haben entgegengesetzte Vorzeichen; `Symmetrie`
rechnet das um.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from . import PX_PRO_MM
from .geometrie import Kontur, Segment, kontur_abtasten, px_nach_mm

# Punkte näher an der Achse gelten als auf ihr (mm)
EPS_ACHSE = 1e-6
# Stoß zweier Hälften auf der Achse: weicht das Stück von dem einen Segment über die Achse (vom Stück zu seinem
# Spiegelbild) um höchstens so viel ab, wird aus beiden Stücken eins (mm). So fein rastert auch der Offset
# (geometrie.OFFSET_PX_PRO_MM = 20); feiner unterscheidet die Kontur ohnehin nicht.
STOSS_GLATT_MM = 0.05
# Ab dieser Deckung von Umriss und Spiegelbild erscheint die Achse als Vorschlag
DECKUNG_VORSCHLAG = 0.90
# Fang beim Ziehen einer eigenen Achse
FANG_WINKEL_GRAD = 1.5


# Achse: Grundfunktionen

def _achse(a0, a1) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ursprung, Richtung (Einheitsvektor) und Normale (Richtung um +90° gedreht)."""
    o = np.asarray(a0, dtype=float)
    d = np.asarray(a1, dtype=float) - o
    laenge = float(np.hypot(*d))
    if laenge < 1e-12:
        raise ValueError("Achse ohne Länge")
    u = d / laenge
    return o, u, np.array([-u[1], u[0]])


def abstand(punkt, a0, a1) -> float:
    """Vorzeichenbehafteter Abstand zur Achse; positiv auf der Seite +1."""
    o, _u, n = _achse(a0, a1)
    return float(np.dot(np.asarray(punkt, dtype=float) - o, n))


def seite_von(punkt, a0, a1, eps: float = EPS_ACHSE) -> int:
    """+1, −1 oder 0 (auf der Achse)."""
    d = abstand(punkt, a0, a1)
    return 0 if abs(d) <= eps else (1 if d > 0 else -1)


def punkt_spiegeln(punkt, a0, a1) -> tuple[float, float]:
    o, _u, n = _achse(a0, a1)
    p = np.asarray(punkt, dtype=float)
    q = p - 2 * float(np.dot(p - o, n)) * n
    return float(q[0]), float(q[1])


def punkte_spiegeln(punkte: np.ndarray, a0, a1) -> np.ndarray:
    o, _u, n = _achse(a0, a1)
    p = np.asarray(punkte, dtype=float).reshape(-1, 2)
    return p - 2 * ((p - o) @ n)[:, None] * n


def auf_achse(punkt, a0, a1) -> tuple[float, float]:
    """Lotfußpunkt auf der Achse."""
    o, _u, n = _achse(a0, a1)
    p = np.asarray(punkt, dtype=float)
    q = p - float(np.dot(p - o, n)) * n
    return float(q[0]), float(q[1])


def spiegelmatrix(a0, a1) -> np.ndarray:
    """Affine 2 × 3-Matrix der Spiegelung (für cv2.warpAffine; sie ist ihre eigene Umkehrung)."""
    o, u, _n = _achse(a0, a1)
    r = 2 * np.outer(u, u) - np.eye(2)
    return np.hstack([r, (o - r @ o)[:, None]])


# Kontur halbieren und spiegeln

def _bogen(seg: Segment) -> tuple[np.ndarray, float, float, float] | None:
    """Mittelpunkt, Radius, Startwinkel und vorzeichenbehafteter Öffnungswinkel; None bei Geraden."""
    if not seg.ist_bogen:
        return None
    start, ende = np.asarray(seg.start, float), np.asarray(seg.ende, float)
    sehne = ende - start
    laenge = float(np.hypot(*sehne))
    if laenge < 1e-12:
        return None
    winkel = 4 * math.atan(seg.bulge)
    radius = laenge / (2 * math.sin(abs(winkel) / 2))
    normale = np.array([-sehne[1], sehne[0]]) / laenge
    zentrum = (start + ende) / 2 + normale * radius * math.cos(winkel / 2) * (1 if seg.bulge > 0 else -1)
    a_s = math.atan2(start[1] - zentrum[1], start[0] - zentrum[0])
    return zentrum, radius, a_s, winkel


def _bogenpunkt(zentrum: np.ndarray, radius: float, a: float) -> np.ndarray:
    return zentrum + radius * np.array([math.cos(a), math.sin(a)])


def _schnitte(seg: Segment, o: np.ndarray, n: np.ndarray, eps: float) -> list[float]:
    """Anteile (0 bis 1, aufsteigend) des Segments, an denen es die Achse echt kreuzt."""
    teil = _bogen(seg)
    if teil is None:
        d0 = float(np.dot(np.asarray(seg.start, float) - o, n))
        d1 = float(np.dot(np.asarray(seg.ende, float) - o, n))
        if (d0 > eps and d1 < -eps) or (d0 < -eps and d1 > eps):
            return [d0 / (d0 - d1)]
        return []
    zentrum, radius, a_s, winkel = teil
    dc = float(np.dot(zentrum - o, n))
    if abs(dc) >= radius * (1 - 1e-12):
        return []                                   # berührt höchstens
    phi = math.atan2(n[1], n[0])
    delta = math.acos(-dc / radius)
    anteile = []
    for a in (phi + delta, phi - delta):
        bogen = (a - a_s) % (2 * math.pi) if winkel > 0 else (a_s - a) % (2 * math.pi)
        f = bogen / abs(winkel)
        if 1e-9 < f < 1 - 1e-9:
            p = _bogenpunkt(zentrum, radius, a)
            # echte Kreuzung: Enden des Segments liegen nicht (fast) auf der Achse an dieser Stelle
            if min(math.dist(p, seg.start), math.dist(p, seg.ende)) > eps:
                anteile.append(f)
    return sorted(anteile)


def _teilen(seg: Segment, anteile: list[float], o: np.ndarray, n: np.ndarray) -> list[Segment]:
    """Segment an den Anteilen zerlegen; die Schnittpunkte liegen genau auf der Achse."""
    if not anteile:
        return [seg]

    def auf(p: np.ndarray) -> tuple[float, float]:
        q = p - float(np.dot(p - o, n)) * n
        return float(q[0]), float(q[1])

    teil = _bogen(seg)
    grenzen = [0.0, *anteile, 1.0]
    if teil is None:
        start, ende = np.asarray(seg.start, float), np.asarray(seg.ende, float)
        punkte = [seg.start] + [auf(start + f * (ende - start)) for f in anteile] + [seg.ende]
        return [Segment(punkte[i], punkte[i + 1], 0.0, seg.art) for i in range(len(punkte) - 1)]
    zentrum, radius, a_s, winkel = teil
    punkte = [seg.start] + [auf(_bogenpunkt(zentrum, radius, a_s + winkel * f)) for f in anteile] + [seg.ende]
    return [Segment(punkte[i], punkte[i + 1], math.tan(winkel * (grenzen[i + 1] - grenzen[i]) / 4), seg.art)
            for i in range(len(punkte) - 1)]


def _mitte(seg: Segment) -> np.ndarray:
    teil = _bogen(seg)
    if teil is None:
        return (np.asarray(seg.start, float) + np.asarray(seg.ende, float)) / 2
    zentrum, radius, a_s, winkel = teil
    return _bogenpunkt(zentrum, radius, a_s + winkel / 2)


def _gespiegelt_rueckwaerts(seg: Segment, a0, a1) -> Segment:
    """Spiegelbild, rückwärts durchlaufen: Spiegeln kehrt die Wölbrichtung um, Rückwärtslaufen noch einmal."""
    return Segment(punkt_spiegeln(seg.ende, a0, a1), punkt_spiegeln(seg.start, a0, a1), seg.bulge, seg.art)


def _punkte(seg: Segment, anzahl: int) -> np.ndarray:
    """anzahl + 1 Punkte gleichmäßig entlang des Segments."""
    f = np.linspace(0.0, 1.0, anzahl + 1)
    teil = _bogen(seg)
    if teil is None:
        s, e = np.asarray(seg.start, float), np.asarray(seg.ende, float)
        return s + f[:, None] * (e - s)
    zentrum, radius, a_s, winkel = teil
    a = a_s + winkel * f
    return zentrum + radius * np.stack([np.cos(a), np.sin(a)], axis=1)


def _abstand_zum_zug(punkte: np.ndarray, zug: np.ndarray) -> np.ndarray:
    """Abstand jedes Punkts zum Streckenzug."""
    a, b = zug[:-1], zug[1:]
    d = b - a
    laenge2 = np.maximum((d * d).sum(axis=1), 1e-24)
    t = np.clip(((punkte[:, None, :] - a[None]) * d[None]).sum(axis=2) / laenge2[None], 0.0, 1.0)
    naechst = a[None] + t[..., None] * d[None]
    return np.hypot(*(punkte[:, None, :] - naechst).transpose(2, 0, 1)).min(axis=1)


def _verbinden(seg: Segment, a0, a1) -> Segment | None:
    """Ein Stück, das auf der Achse endet (Ende), und sein Spiegelbild als ein Segment über die Achse hinweg; None,
    wenn das Stück davon um mehr als STOSS_GLATT_MM abweicht (dann bleibt ein Eckpunkt auf der Achse)."""
    gegen = punkt_spiegeln(seg.start, a0, a1)
    if math.dist(seg.start, gegen) < 1e-9:
        return None
    if seg.ist_bogen:
        winkel = 4 * math.atan(seg.bulge)
        if abs(winkel) >= math.pi - 1e-6:                  # doppelt wäre ein voller Kreis oder mehr
            return None
        ueber = Segment(seg.start, gegen, math.tan(winkel / 2), seg.art)
    else:
        ueber = Segment(seg.start, gegen, 0.0, seg.art)
    if _abstand_zum_zug(_punkte(seg, 24), _punkte(ueber, 400)).max() > STOSS_GLATT_MM:
        return None
    return ueber


def _flaeche(kontur: Kontur) -> float:
    p = kontur_abtasten(kontur, 0.5)
    if len(p) < 3:
        return 0.0
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _schleife(kette: list[Segment], a0, a1, u: np.ndarray) -> Kontur:
    """Kette auf der Arbeitsseite (von der Achse zur Achse) samt Spiegelbild als geschlossene Kontur."""
    zurueck = [_gespiegelt_rueckwaerts(s, a0, a1) for s in reversed(kette)]
    if len(kette) < 2:
        return Kontur(kette + zurueck)
    mitte = kette[:-1]
    # Stoß am Ende der Kette (Punkt B)
    ueber_b = _verbinden(kette[-1], a0, a1)
    if ueber_b is not None:
        mitte = mitte + [ueber_b]
        zurueck = zurueck[1:]
    else:
        mitte = mitte + [kette[-1]]
    # Stoß am Anfang der Kette (Punkt A): das Stück über A wird das erste Segment
    erstes = kette[0]
    rueck = Segment(erstes.ende, erstes.start, -erstes.bulge, erstes.art)       # endet auf der Achse
    ueber = _verbinden(rueck, a0, a1)                                           # von v1 nach m(v1)
    if ueber is not None:
        ueber = Segment(ueber.ende, ueber.start, -ueber.bulge, ueber.art)       # von m(v1) nach v1
        segmente = [ueber] + mitte[1:] + zurueck[:-1]
    else:
        segmente = mitte + zurueck
    return Kontur(segmente)


def kontur_spiegeln(kontur: Kontur, a0, a1, seite: int, eps: float = EPS_ACHSE,
                    bericht: dict | None = None) -> Kontur | None:
    """Kontur an der Achse halbieren und die Arbeitsseite (`seite`, Vorzeichen wie bei `abstand`) spiegeln.

    Bögen, die die Achse kreuzen, werden geteilt und bleiben Bögen; das Spiegelbild hat den Bulge mit gleichem
    Vorzeichen, weil es rückwärts läuft. Schneidet die Kontur die Achse öfter als zweimal, ergibt jedes Stück auf der
    Arbeitsseite mit seinem Spiegelbild eine eigene Schleife; die größte ist der Umriss (die übrigen lägen in ihm oder
    getrennt daneben); `bericht["verworfen"]` bekommt dann den Flächenanteil der übrigen (0 bis 1). Glatte Stöße
    auf der Achse (Abweichung bis STOSS_GLATT_MM) werden zu einem Segment. Auf einer symmetrischen Kontur ändert sich
    nichts (gleiche Punkte in gleicher Reihenfolge). None, wenn die Kontur die Achse nicht kreuzt oder auf der
    Arbeitsseite nichts liegt."""
    if seite not in (1, -1) or len(kontur.segmente) < 2:
        return None
    o, u, n = _achse(a0, a1)
    teile: list[Segment] = []
    for seg in kontur.segmente:
        if math.dist(seg.start, seg.ende) < 1e-12:
            continue
        teile.extend(_teilen(seg, _schnitte(seg, o, n, eps), o, n))
    behalten = [float(np.dot(_mitte(s) - o, n)) * seite > eps for s in teile]
    if not any(behalten) or all(behalten):
        return None
    # Ketten aufeinanderfolgender Stücke auf der Arbeitsseite, beginnend nach einem Stück der anderen Seite
    anzahl = len(teile)
    anfang = next(i for i in range(anzahl) if behalten[i] and not behalten[i - 1])
    ketten: list[list[Segment]] = []
    kette: list[Segment] = []
    for k in range(anzahl):
        i = (anfang + k) % anzahl
        if behalten[i]:
            kette.append(teile[i])
        elif kette:
            ketten.append(kette)
            kette = []
    if kette:
        ketten.append(kette)
    schleifen = []
    for kette in ketten:
        # Enden liegen auf der Achse (Schnittpunkt oder Eckpunkt dort); genau darauf setzen
        a, b = kette[0].start, kette[-1].ende
        if abs(abstand(a, a0, a1)) > 1e-4 or abs(abstand(b, a0, a1)) > 1e-4:
            return None
        kette = list(kette)
        kette[0] = Segment(auf_achse(a, a0, a1), kette[0].ende, kette[0].bulge, kette[0].art)
        kette[-1] = Segment(kette[-1].start, auf_achse(kette[-1].ende, a0, a1), kette[-1].bulge, kette[-1].art)
        if len(kette) == 1 and math.dist(kette[0].start, kette[0].ende) < 1e-9:
            continue
        schleifen.append(_schleife(kette, a0, a1, u))
    if not schleifen:
        return None
    flaechen = [abs(_flaeche(k)) for k in schleifen]
    beste = int(np.argmax(flaechen))
    if bericht is not None:
        summe = sum(flaechen)
        bericht["verworfen"] = (summe - flaechen[beste]) / summe if summe > 0 else 0.0
    return schleifen[beste]


def ist_symmetrisch(kontur: Kontur, a0, a1, toleranz: float = 1e-6) -> bool:
    """Liegt zu jedem Eckpunkt sein Spiegelbild (bis auf `toleranz`) wieder auf einem Eckpunkt?"""
    p = kontur.punkte
    q = punkte_spiegeln(p, a0, a1)
    d = np.hypot(p[:, None, 0] - q[None, :, 0], p[:, None, 1] - q[None, :, 1])
    return bool(d.min(axis=0).max() <= toleranz)


def partner(kontur: Kontur, index: int, a0, a1, toleranz: float = 1e-4) -> int | None:
    """Index des Eckpunkts, der dem Eckpunkt `index` gespiegelt gegenüberliegt (sich selbst auf der Achse)."""
    p = kontur.punkte
    q = punkt_spiegeln(p[index], a0, a1)
    d = np.hypot(p[:, 0] - q[0], p[:, 1] - q[1])
    j = int(np.argmin(d))
    return j if d[j] <= toleranz else None


# Masken

def maske_spiegeln(maske: np.ndarray, a0, a1) -> np.ndarray:
    """Maske an der Achse (Pixel) gespiegelt; was über den Rand fällt, entfällt."""
    hoehe, breite = maske.shape[:2]
    return cv2.warpAffine(maske, spiegelmatrix(a0, a1), (breite, hoehe), flags=cv2.INTER_NEAREST,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def halbebene(form: tuple[int, int], a0, a1, seite: int) -> np.ndarray:
    """Bool-Maske der Pixel auf der Seite `seite` samt der Achse selbst."""
    o, _u, n = _achse(a0, a1)
    ys, xs = np.mgrid[0:form[0], 0:form[1]]
    return ((xs - o[0]) * n[0] + (ys - o[1]) * n[1]) * seite >= 0


def maske_falten(maske: np.ndarray, a0, a1, seite: int) -> np.ndarray:
    """Was auf der Spiegelseite liegt, kommt gespiegelt auf die Arbeitsseite; die Arbeitsseite bleibt.

    Für einen Pinselstrich (255 = getroffen): Malen auf der Spiegelseite wirkt auf der Arbeitsseite. Gerechnet wird
    nur im Rahmen der Maske samt ihrem Spiegelbild."""
    belegt = cv2.findNonZero((maske > 0).astype(np.uint8))
    if belegt is None:
        return np.zeros_like(maske)
    hoehe, breite = maske.shape[:2]
    x, y, b, h = cv2.boundingRect(belegt)
    ecken = np.array([[x, y], [x + b, y], [x, y + h], [x + b, y + h]], dtype=float)
    alle = np.vstack([ecken, punkte_spiegeln(ecken, a0, a1)])
    x0, y0 = (max(0, int(math.floor(v)) - 2) for v in alle.min(axis=0))
    x1, y1 = min(breite, int(math.ceil(alle[:, 0].max())) + 3), min(hoehe, int(math.ceil(alle[:, 1].max())) + 3)
    teil = maske[y0:y1, x0:x1]
    v0 = (a0[0] - x0, a0[1] - y0)
    v1 = (a1[0] - x0, a1[1] - y0)
    arbeit = halbebene(teil.shape[:2], v0, v1, seite)
    spiegel = np.where(arbeit, 0, teil).astype(maske.dtype)
    neu = np.where(arbeit, teil, 0).astype(maske.dtype) | maske_spiegeln(spiegel, v0, v1)
    ergebnis = np.zeros_like(maske)
    ergebnis[y0:y1, x0:x1] = neu
    return ergebnis


# Achssuche

@dataclass
class Vorschlag:
    """Achse mit bester Deckung von Umriss und Spiegelbild (Pixel), Deckung als IoU (0 bis 1)."""

    a0: tuple[float, float]
    a1: tuple[float, float]
    deckung: float


class _Deckung:
    """IoU zwischen der gefüllten Kontur und ihrem Spiegelbild, in einem verkleinerten Ausschnitt.

    Die Vereinigung ist 2 · |A| − |A ∩ R(A)|, weil Spiegeln die Fläche erhält; was über den Ausschnitt fällt,
    verfälscht so nichts."""

    def __init__(self, kontur_px: np.ndarray, zielgroesse: int) -> None:
        p = np.asarray(kontur_px, dtype=float).reshape(-1, 2)
        lo, hi = p.min(axis=0), p.max(axis=0)
        groesse = float(max(hi - lo)) + 1.0
        rand = 0.15 * groesse + 2
        self.s = min(1.0, zielgroesse / (groesse + 2 * rand))
        self.ursprung = lo - rand
        breite, hoehe = (np.ceil((hi - lo + 2 * rand) * self.s).astype(int) + 1)
        self.maske = np.zeros((int(hoehe), int(breite)), np.uint8)
        cv2.fillPoly(self.maske, [np.round((p - self.ursprung) * self.s).astype(np.int32)], 255)
        self.flaeche = int(np.count_nonzero(self.maske))

    def wert(self, punkt, winkel_grad: float) -> float:
        if self.flaeche == 0:
            return 0.0
        r = math.radians(winkel_grad)
        q = (np.asarray(punkt, dtype=float) - self.ursprung) * self.s
        m = spiegelmatrix(q, q + np.array([math.cos(r), math.sin(r)]))
        bild = cv2.warpAffine(self.maske, m, (self.maske.shape[1], self.maske.shape[0]), flags=cv2.INTER_NEAREST)
        schnitt = int(np.count_nonzero(cv2.bitwise_and(self.maske, bild)))
        return schnitt / max(1, 2 * self.flaeche - schnitt)


class _Randtreffer:
    """Wie gut liegt die gespiegelte Kontur auf der Kontur? Mittel von exp(−(d/σ)²) über die Konturpunkte, d der
    Abstand des Spiegelpunkts zur Konturlinie (Pixel).

    Anders als die IoU zählt ein Schatten oder ein Fleck an einer Seite hier nur als fehlender Treffer und zieht die
    Achse nicht schräg: Die übrigen Kanten passen nur an der richtigen Achse genau aufeinander."""

    def __init__(self, kontur_px: np.ndarray, max_punkte: int = 4000) -> None:
        p = np.asarray(kontur_px, dtype=float).reshape(-1, 2)
        lo, hi = p.min(axis=0), p.max(axis=0)
        rand = 0.3 * float(max(hi - lo)) + 4
        self.ursprung = lo - rand
        breite, hoehe = (np.ceil(hi - lo + 2 * rand).astype(int) + 1)
        linie = np.full((int(hoehe), int(breite)), 255, np.uint8)
        cv2.polylines(linie, [np.round(p - self.ursprung).astype(np.int32)], True, 0, 1)
        self.abstand = cv2.distanceTransform(linie, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        schritt = max(1, len(p) // max_punkte)
        self.punkte = p[::schritt]

    def wert(self, punkt, winkel_grad: float, sigma: float) -> float:
        r = math.radians(winkel_grad)
        o = np.asarray(punkt, dtype=float)
        u = np.array([math.cos(r), math.sin(r)])
        n = np.array([-u[1], u[0]])
        q = self.punkte - 2 * ((self.punkte - o) @ n)[:, None] * n - self.ursprung
        xi, yi = np.round(q[:, 0]).astype(int), np.round(q[:, 1]).astype(int)
        hoehe, breite = self.abstand.shape
        drin = (xi >= 0) & (yi >= 0) & (xi < breite) & (yi < hoehe)
        d = np.full(len(q), 1e6, dtype=float)
        d[drin] = self.abstand[yi[drin], xi[drin]]
        return float(np.exp(-(d / sigma) ** 2).mean())


def _verschoben(c: np.ndarray, winkel_grad: float, t: float) -> np.ndarray:
    r = math.radians(winkel_grad)
    return c + t * np.array([-math.sin(r), math.cos(r)])


def _gitter(bewerten, w0: float, t0: float, dw: float, nw: int, dt: float, nt: int) -> tuple[float, float, float]:
    """Bestes (Wert, Winkel, Querlage) im Gitter um (w0, t0); bei Gleichstand bleibt der Startwert."""
    bester = (bewerten(w0, t0), w0, t0)
    for w in w0 + dw * np.arange(-nw, nw + 1):
        for t in t0 + dt * np.arange(-nt, nt + 1):
            wert = bewerten(float(w), float(t))
            if wert > bester[0] + 1e-12:
                bester = (wert, float(w), float(t))
    return bester


def achse_suchen(kontur_px: np.ndarray, schwerpunkt_px: tuple[float, float] | None = None,
                 winkel_px: float | None = None) -> Vorschlag:
    """Achse mit bester Deckung von gefüllter Kontur und Spiegelbild.

    Start ist `schwerpunkt_px` mit `winkel_px` (Hauptachse aus `bibliothek.schwerpunkt_und_achse`, in Pixel
    umgerechnet) und die Senkrechte dazu; dazu immer eine Winkelsuche über 0 bis 180° durch den Schwerpunkt (ohne
    Hauptachse, bei fast runder Kontur, die einzige Quelle). Die drei besten Winkel werden über die Deckung (IoU) in
    Winkel und Querlage verfeinert; das findet den richtigen Bereich. Genau gesetzt wird die Achse danach über die
    Kanten (`_Randtreffer`), weil ein Schatten an einer Seite die IoU schräg zieht. `deckung` ist die IoU an der
    gefundenen Achse. Die Endpunkte liegen 3 mm über den Umriss hinaus."""
    p = np.asarray(kontur_px, dtype=float).reshape(-1, 2)
    grob = _Deckung(p, 240)
    if schwerpunkt_px is None:
        m = cv2.moments(p.astype(np.float32))
        schwerpunkt_px = (m["m10"] / m["m00"], m["m01"] / m["m00"]) if abs(m["m00"]) > 1e-9 else tuple(p.mean(0))
    c = np.asarray(schwerpunkt_px, dtype=float)
    kandidaten = {round(w % 180.0, 3) for w in np.arange(0.0, 180.0, 3.0)}
    if winkel_px is not None:
        kandidaten |= {round(winkel_px % 180.0, 3), round((winkel_px + 90.0) % 180.0, 3)}
    bewertet = sorted(((grob.wert(c, w), w) for w in kandidaten), reverse=True)
    ausdehnung = float(max(p.max(axis=0) - p.min(axis=0)))
    bereich = 0.08 * ausdehnung

    def iou(w: float, t: float) -> float:
        return grob.wert(_verschoben(c, w, t), w)

    _wert, w, t = max(_gitter(iou, w0, 0.0, 0.75, 4, bereich / 8, 8) for _w, w0 in bewertet[:3])
    rand = _Randtreffer(p)
    for sigma, dw, nw, dt, nt in ((0.8 * PX_PRO_MM, 0.25, 12, bereich / 40, 10),
                                  (0.25 * PX_PRO_MM, 0.05, 6, bereich / 400, 10)):
        _wert, w, t = _gitter(lambda w_, t_, s=sigma: rand.wert(_verschoben(c, w_, t_), w_, s), w, t, dw, nw, dt, nt)
    punkt = _verschoben(c, w, t)
    r = math.radians(w)
    richtung = np.array([math.cos(r), math.sin(r)])
    lage = (p - punkt) @ richtung
    ueberstand = 3.0 * PX_PRO_MM
    a0 = punkt + (float(lage.min()) - ueberstand) * richtung
    a1 = punkt + (float(lage.max()) + ueberstand) * richtung
    deckung_iou = _Deckung(p, 900).wert(punkt, w)
    return Vorschlag((float(a0[0]), float(a0[1])), (float(a1[0]), float(a1[1])), float(deckung_iou))


def deckung(kontur_px: np.ndarray, a0, a1) -> float:
    """Deckung (IoU) der gefüllten Kontur mit ihrem Spiegelbild an der gegebenen Achse."""
    o, u, _n = _achse(a0, a1)
    return _Deckung(kontur_px, 900).wert(o, math.degrees(math.atan2(u[1], u[0])))


def arbeitsseite_waehlen(kantenstaerke: np.ndarray, kontur_px: np.ndarray, a0, a1,
                         abstand_min_px: float = 2.0 * PX_PRO_MM) -> tuple[int, float, float]:
    """Seite (+1/−1), deren Halbkontur im Mittel an stärkeren Bildkanten liegt, und beide Mittelwerte.

    Punkte näher als `abstand_min_px` an der Achse zählen nicht (dort laufen beide Hälften zusammen). Ein Schatten
    hat eine weiche Kante; die Kontur auf seiner Seite liegt an schwachen Gradienten."""
    p = np.asarray(kontur_px, dtype=float).reshape(-1, 2)
    if len(p) == 0:
        return 1, 0.0, 0.0
    o, _u, n = _achse(a0, a1)
    d = (p - o) @ n
    hoehe, breite = kantenstaerke.shape[:2]
    xi = np.clip(np.round(p[:, 0]).astype(int), 0, breite - 1)
    yi = np.clip(np.round(p[:, 1]).astype(int), 0, hoehe - 1)
    werte = kantenstaerke[yi, xi].astype(float)
    plus, minus = werte[d > abstand_min_px], werte[d < -abstand_min_px]
    mittel_plus = float(plus.mean()) if len(plus) else 0.0
    mittel_minus = float(minus.mean()) if len(minus) else 0.0
    return (1 if mittel_plus >= mittel_minus else -1), mittel_plus, mittel_minus


def achse_fangen(p0, p1, schwerpunkt, fang: float, bewegt: int | None = 1, frei: bool = False,
                 gegenpunkt_fest: bool = False) -> tuple[tuple[float, float], tuple[float, float]]:
    """Fang einer gezogenen Achse (Pixel): Winkel auf 0° oder 90°, wenn er weniger als FANG_WINKEL_GRAD davon
    abweicht (der Punkt `bewegt` dreht um den anderen, None: beide um die Mitte); läuft die Achse dann näher als `fang`
    am Schwerpunkt vorbei, wird sie parallel durch ihn geschoben. Mit `frei` (Alt) gibt es keinen Fang.

    Mit `gegenpunkt_fest` (Ziehen eines Endpunkts, Block 145) bleibt der andere Punkt immer liegen: Rastet der Winkel,
    gilt nur das. Sonst dreht der Schwerpunkt-Fang den Punkt `bewegt` um den festen auf die Gerade durch den
    Schwerpunkt, bei gleicher Länge, wenn er dort näher als `fang` an seiner Rastlage ist. Liegt der Schwerpunkt näher
    als `fang` am festen Punkt, gibt es keinen Schwerpunkt-Fang."""
    a, b = np.asarray(p0, dtype=float), np.asarray(p1, dtype=float)
    d = b - a
    laenge = float(np.hypot(*d))
    if laenge < 1e-9 or frei:
        return (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))
    if gegenpunkt_fest and bewegt in (0, 1):
        return _fangen_um_festen_punkt(a, b, bewegt, schwerpunkt, fang, laenge)
    winkel = math.degrees(math.atan2(d[1], d[0]))
    ziel = round(winkel / 90.0) * 90.0
    if abs(winkel - ziel) < FANG_WINKEL_GRAD:
        r = math.radians(ziel)
        neu = laenge * np.array([math.cos(r), math.sin(r)])
        if bewegt == 0:
            a = b - neu
        elif bewegt == 1:
            b = a + neu
        else:
            m = (a + b) / 2
            a, b = m - neu / 2, m + neu / 2
    if schwerpunkt is not None:
        dist = abstand(schwerpunkt, a, b)
        if abs(dist) < fang:
            _o, _u, n = _achse(a, b)
            a, b = a + dist * n, b + dist * n
    return (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))


def _fangen_um_festen_punkt(a: np.ndarray, b: np.ndarray, bewegt: int, schwerpunkt, fang: float,
                            laenge: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """Fang für `achse_fangen(..., gegenpunkt_fest=True)`: nur der Punkt `bewegt` ändert sich, der andere bleibt."""
    f, m = (b, a) if bewegt == 0 else (a, b)
    d = m - f
    winkel = math.degrees(math.atan2(d[1], d[0]))
    ziel = round(winkel / 90.0) * 90.0
    if abs(winkel - ziel) < FANG_WINKEL_GRAD:
        r = math.radians(ziel)
        m = f + laenge * np.array([math.cos(r), math.sin(r)])
    elif schwerpunkt is not None:
        zum_schwerpunkt = np.asarray(schwerpunkt, dtype=float) - f
        r_schwer = float(np.hypot(*zum_schwerpunkt))
        if r_schwer >= fang:
            richtung = zum_schwerpunkt / r_schwer
            if float(np.dot(d, richtung)) < 0:                # Rastlage auf der Seite des bewegten Punkts
                richtung = -richtung
            z = f + laenge * richtung
            if float(np.hypot(*(z - m))) < fang:
                m = z
    a, b = (m, f) if bewegt == 0 else (f, m)
    return (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))


def achse_schieben(a0, a1, versatz: float, schwerpunkt, fang: float, frei: bool = False) -> tuple[
        tuple[float, float], tuple[float, float]]:
    """Achse parallel um `versatz` (Pixel, entlang der Normalen) verschieben; Winkel und Länge bleiben. Läuft sie
    dann näher als `fang` am Schwerpunkt vorbei, geht sie durch ihn; mit `frei` (Alt) ohne diesen Fang."""
    a, b = np.asarray(a0, dtype=float), np.asarray(a1, dtype=float)
    if float(np.hypot(*(b - a))) < 1e-9:
        return (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))
    _o, _u, n = _achse(a, b)
    a, b = a + versatz * n, b + versatz * n
    if schwerpunkt is not None and not frei:
        dist = abstand(schwerpunkt, a, b)
        if abs(dist) < fang:
            a, b = a + dist * n, b + dist * n
    return (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))


# Symmetrie eines Werkzeugs, verankert wie eine Hand-Kontur

@dataclass
class Symmetrie:
    """Achse eines Werkzeugs (Block 142), verankert an einem Punkt darin wie eine Hand-Kontur (F59).

    `a0`, `a1` und `punkt` in Pixeln des entzerrten Bildes, `seite` nach dem Vorzeichen in Pixeln. `deckung` ist die
    IoU zur Zeit des Setzens (nur Anzeige)."""

    punkt: tuple[float, float]
    a0: tuple[float, float]
    a1: tuple[float, float]
    seite: int = 1
    deckung: float | None = None

    def kopie(self) -> "Symmetrie":
        return Symmetrie(self.punkt, self.a0, self.a1, self.seite, self.deckung)

    def achse_mm(self, hoehe_px: int) -> tuple[tuple[float, float], tuple[float, float], int]:
        """Achse in mm (y nach oben) samt der Seite in diesem System (Vorzeichen kehrt sich um)."""
        a = px_nach_mm(np.array([self.a0, self.a1], dtype=float), hoehe_px)
        return (float(a[0, 0]), float(a[0, 1])), (float(a[1, 0]), float(a[1, 1])), -self.seite


def symmetrie_fuer(symmetrien: list[Symmetrie], kontur_px: np.ndarray) -> Symmetrie | None:
    """Die erste Symmetrie, deren Punkt in der Pixelkontur des Werkzeugs liegt."""
    for s in symmetrien:
        if cv2.pointPolygonTest(kontur_px, (float(s.punkt[0]), float(s.punkt[1])), False) >= 0:
            return s
    return None


def seite_aus_mm(seite_mm: int) -> int:
    """Seite im mm-System (y nach oben) als Seite in Pixeln."""
    return -seite_mm
