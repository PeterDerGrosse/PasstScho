# SPDX-License-Identifier: GPL-3.0-or-later
"""Zerlegung einer Taschenfläche durch Schnittlinien (S36), ohne Qt und ohne build123d.

Eine Schnittlinie ist ein Linienzug aus geraden Stücken. Für die Rechnung ist sie gültig, wenn Anfang und Ende
außerhalb des Polygons liegen und sie es mindestens einmal durchquert. Gezeichnete Linien bringt `linie_rechnen` vorher
in diese Form (Block 96b): ein Ende auf der Kontur ist der Schnittpunkt, ein Ende innen läuft in Richtung des
Endstücks bis zur ersten Kreuzung, beide werden nur knapp hinausgeführt; Enden außen bleiben. Jedes Stück der
Linie, das zwischen zwei Schnitten mit dem Rand innen liegt (eine Sehne), teilt die Fläche, in der es liegt, in zwei. Mehrere Linien zerlegen so nacheinander:
jede Linie teilt alle Teile, die sie durchquert; kreuzen sich Linien, endet die Sehne der späteren am Rand des Teils,
also an der früheren Linie.

Rechnet mit float64 in numpy; Polygone mit einigen tausend Punkten brauchen je Linie Millisekunden.
"""

from __future__ import annotations

import math

import cv2
import numpy as np

_EPS = 1e-9
_INNEN_MM = 1e-6                 # so weit muss ein Prüfpunkt innen liegen (Punkte auf dem Rand zählen nicht)
_FLAECHE_MIN_MM2 = 1e-4          # kleinere Teile sind Rechenreste


def flaeche(p: np.ndarray) -> float:
    """Vorzeichenbehaftete Fläche (Gauß), gegen den Uhrzeigersinn positiv."""
    x, y = p[:, 0], p[:, 1]
    return float(0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)))


def abstand_innen(punkte, polygon: np.ndarray) -> np.ndarray:
    """Abstand der Punkte zum Rand des Polygons, positiv innen (gerade-ungerade-Regel), in float64."""
    p = np.atleast_2d(np.asarray(punkte, dtype=float))
    a = polygon
    b = np.roll(polygon, -1, axis=0)
    ergebnis = np.empty(len(p))
    for i, (px, py) in enumerate(p):
        d = b - a
        laenge2 = np.maximum((d ** 2).sum(axis=1), _EPS)
        t = np.clip(((px - a[:, 0]) * d[:, 0] + (py - a[:, 1]) * d[:, 1]) / laenge2, 0.0, 1.0)
        naechst = a + d * t[:, None]
        rand = float(np.sqrt(((naechst - (px, py)) ** 2).sum(axis=1).min()))
        kreuzt = (a[:, 1] > py) != (b[:, 1] > py)
        with np.errstate(divide="ignore", invalid="ignore"):
            x_schnitt = a[:, 0] + (py - a[:, 1]) * d[:, 0] / d[:, 1]
        innen = bool(np.count_nonzero(kreuzt & (px < x_schnitt)) % 2)
        ergebnis[i] = rand if innen else -rand
    return ergebnis


def _schnitte(polygon: np.ndarray, linie: np.ndarray) -> list[tuple[float, np.ndarray, int, float]]:
    """Schnittpunkte des Linienzugs mit dem Rand: (Lage auf der Linie als Stück + Anteil, Punkt, Kante, Anteil auf
    der Kante), nach der Lage sortiert. Gleiche Punkte (Linie durch eine Ecke) nur einmal."""
    a = polygon
    d = np.roll(polygon, -1, axis=0) - a
    ergebnis = []
    for k in range(len(linie) - 1):
        p, r = linie[k], linie[k + 1] - linie[k]
        nenner = r[0] * d[:, 1] - r[1] * d[:, 0]
        q = a - p
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (q[:, 0] * d[:, 1] - q[:, 1] * d[:, 0]) / nenner
            u = (q[:, 0] * r[1] - q[:, 1] * r[0]) / nenner
        ok = (np.abs(nenner) > _EPS) & (t >= -_EPS) & (t <= 1 + _EPS) & (u >= -_EPS) & (u <= 1 + _EPS)
        for j in np.flatnonzero(ok):
            tt = float(min(max(t[j], 0.0), 1.0))
            ergebnis.append((k + tt, p + tt * r, int(j), float(min(max(u[j], 0.0), 1.0))))
    ergebnis.sort(key=lambda s: s[0])
    einmal = []
    for s in ergebnis:
        if einmal and np.hypot(*(s[1] - einmal[-1][1])) < 1e-7:
            continue
        einmal.append(s)
    return einmal


def _punkt_auf(linie: np.ndarray, lage: float) -> np.ndarray:
    k = min(int(math.floor(lage)), len(linie) - 2)
    return linie[k] + (lage - k) * (linie[k + 1] - linie[k])


def _innen_zwischen(polygon: np.ndarray, linie: np.ndarray, l0: float, l1: float) -> bool:
    """Liegt der Linienzug zwischen den Lagen l0 und l1 (zwei aufeinanderfolgende Kreuzungen) innen?"""
    return l1 - l0 >= 1e-9 and abstand_innen(_punkt_auf(linie, (l0 + l1) / 2), polygon)[0] > _INNEN_MM


def sehnen(polygon: np.ndarray, linie: np.ndarray) -> list[tuple[np.ndarray, tuple[int, float], tuple[int, float]]]:
    """Stücke des Linienzugs, die innen von Rand zu Rand laufen: (Punkte, (Kante, Anteil) am Anfang, am Ende)."""
    s = _schnitte(polygon, linie)
    ergebnis = []
    for (l0, p0, k0, u0), (l1, p1, k1, u1) in zip(s, s[1:]):
        if not _innen_zwischen(polygon, linie, l0, l1):
            continue
        zwischen = [linie[i] for i in range(int(math.floor(l0)) + 1, int(math.ceil(l1))) if l0 < i < l1]
        ergebnis.append((np.array([p0, *zwischen, p1]), (k0, u0), (k1, u1)))
    return ergebnis


def gueltig(polygon: np.ndarray, linie) -> bool:
    """Durchquert der Linienzug das Polygon ganz: Anfang und Ende außen, mindestens eine Sehne?"""
    linie = np.asarray(linie, dtype=float)
    if len(linie) < 2 or len(polygon) < 3:
        return False
    if np.any(abstand_innen(linie[[0, -1]], polygon) > -_INNEN_MM):
        return False
    return bool(sehnen(polygon, linie))


KANTE_MM = 0.05                  # ein Linienende so nah an der Kontur liegt auf ihr (gefangene Punkte genau)
HINAUS_MM = 0.02                 # so weit wird ein Ende auf der Kontur für die Rechnung hinausgeführt
ENGSTELLE_TIEFE_MM = 0.25        # so tief muss eine Linie über eine Engstelle nahe dem Ende innen laufen, damit sie dort schneidet
ENDE_NAHE_MM = 1.0               # Kreuzungen des Endstücks so nah am Ende auf der Kontur gelten als dieselbe (Raster-Treppe, flach angeschnitten)


def _naechster_randpunkt(polygon: np.ndarray, p: np.ndarray) -> np.ndarray:
    a = polygon
    d = np.roll(polygon, -1, axis=0) - a
    t = np.clip(((p - a) * d).sum(axis=1) / np.maximum((d ** 2).sum(axis=1), _EPS), 0.0, 1.0)
    q = a + d * t[:, None]
    return q[int(np.argmin(np.hypot(*(q - p).T)))]


def _hinaus(polygon: np.ndarray, q: np.ndarray, richtung: np.ndarray, schritt: float) -> np.ndarray | None:
    """Punkt knapp außerhalb des Polygons, von `q` auf dem Rand aus ohne weitere Kreuzung erreichbar: möglichst in
    `richtung` (Verlängerung des Endstücks), sonst so wenig wie nötig davon weggedreht. So läuft die Rechenlinie nie
    wieder in die Fläche, auch nicht an einer Innenecke, an der die Verlängerung im anderen Schenkel läge."""
    for grad in [0.0] + [s * g for g in range(5, 181, 5) for s in (1, -1)]:
        w = math.radians(grad)
        c, s = math.cos(w), math.sin(w)
        o = q + schritt * np.array([c * richtung[0] - s * richtung[1], s * richtung[0] + c * richtung[1]])
        if abstand_innen(o, polygon)[0] > -schritt / 4:
            continue
        if any(np.hypot(*(x[1] - q)) > 1e-7 for x in _schnitte(polygon, np.array([q, o]))):
            continue
        return o
    return None


def linie_rechnen(polygon: np.ndarray, linie, toleranz: float = KANTE_MM, schritt: float = HINAUS_MM) -> np.ndarray:
    """Linienzug für die Rechnung (Block 96b), die gespeicherten Punkte bleiben, wie sie gesetzt wurden. Ein Ende auf
    dem Rand (höchstens `toleranz` daneben) ist der Schnittpunkt: es wird auf den Rand gelegt und um `schritt` hinaus
    geführt. Ein Ende innen läuft in Richtung des Endstücks bis zur ersten Kreuzung mit dem Rand und ebenso knapp
    darüber. Eine zweite Kreuzung entsteht so nicht. Enden außen bleiben."""
    linie = np.asarray(linie, dtype=float)
    if len(linie) < 2 or len(polygon) < 3:
        return linie
    pts = [p.copy() for p in linie]
    tiefe = abstand_innen(linie[[0, -1]], polygon)
    vorne = hinten = None
    for k, (ende, nachbar) in enumerate(((0, 1), (len(linie) - 1, len(linie) - 2))):
        if tiefe[k] <= -toleranz:
            continue
        p = linie[ende]
        r = p - linie[nachbar]
        laenge = float(np.hypot(*r))
        if laenge < _EPS:
            continue
        r = r / laenge
        if tiefe[k] > toleranz:
            weit = float(np.hypot(*(polygon.max(axis=0) - polygon.min(axis=0)))) + 1.0
            s = _schnitte(polygon, np.array([p, p + r * weit]))
            if not s:
                continue
            q = s[0][1]
        else:
            # an einer Kante im Raster (Treppe) kann das Endstück kurz vor dem Ende schon hinauslaufen: dann gilt
            # diese erste Kreuzung nahe dem Ende, sonst bliebe ein Splitter als eigener Teil. Ausnahme (Block 101a):
            # tritt die Linie dort ein und läuft innen bis zum Ende, und zwar mehr als ENGSTELLE_TIEFE_MM tief, ist
            # das eine Sehne über eine Engstelle unter ENDE_NAHE_MM, dann bleibt das Ende der Schnittpunkt. Flach
            # an einer Ecke angeschnitten bleibt es bei der Kreuzung (sonst ein Splitter an der Ecke)
            stueck = np.array([linie[nachbar], p])
            alle = _schnitte(polygon, stueck)
            nahe = [i for i, x in enumerate(alle) if float(np.hypot(*(x[1] - p))) <= ENDE_NAHE_MM]
            q = _naechster_randpunkt(polygon, p)
            if nahe:
                i = nahe[0]
                davor = alle[i - 1][0] if i > 0 else 0.0
                danach = [x for x in alle[i + 1:] if float(np.hypot(*(x[1] - p))) > toleranz]
                eintritt = not _innen_zwischen(polygon, stueck, davor, alle[i][0]) and _innen_zwischen(
                    polygon, stueck, alle[i][0], alle[i + 1][0] if i + 1 < len(alle) else 1.0)
                if eintritt and not danach:
                    proben = alle[i][1] + np.linspace(0.1, 0.9, 9)[:, None] * (p - alle[i][1])
                    eintritt = float(abstand_innen(proben, polygon).max()) > ENGSTELLE_TIEFE_MM
                if not (eintritt and not danach):
                    q = alle[i][1]
        o = _hinaus(polygon, q, r, schritt)
        if o is None:
            continue
        pts[ende] = q
        if k == 0:
            vorne = o
        else:
            hinten = o
    return np.array([*([vorne] if vorne is not None else []), *pts, *([hinten] if hinten is not None else [])])


def _abschnitt(linie: np.ndarray, von: float, bis: float) -> np.ndarray:
    """Stück des Linienzugs zwischen zwei Lagen (Stück + Anteil)."""
    zwischen = [linie[i] for i in range(int(math.floor(von)) + 1, int(math.ceil(bis))) if von < i < bis]
    return np.array([_punkt_auf(linie, von), *zwischen, _punkt_auf(linie, bis)])


def linie_koerper(umriss: np.ndarray, gross: np.ndarray, linie, toleranz: float = KANTE_MM,
                  schritt: float = HINAUS_MM) -> np.ndarray:
    """Linienzug für die Zerlegung der größeren Tasche `gross` des Körpers (Block 101a), passend zur Zerlegung von
    `umriss` mit `linie_rechnen(umriss, linie)`: dieselben Sehnen, nur bis über die größere Kante geführt.

    Ein Ende, das `linie_rechnen` geändert hat (auf der Kante oder innen), endet an der ersten Kreuzung mit `gross`
    nach der letzten Sehne durch `umriss` (vorne vor der ersten). Ohne das liefe eine Linie, die den Umriss am Ende
    nur von außen berührt, ins Band zwischen den Taschen hinein und wieder hinaus und schnitte dort einen Splitter
    ab, den die Anzeige nicht hat. Reicht die Linie nicht bis `gross`, verlängert `linie_rechnen(gross, …)` sie wie
    bisher. Enden außerhalb des Umrisses bleiben, wie sie sind (alte Linien rechnen wie vorher)."""
    linie = np.asarray(linie, dtype=float)
    rechen = linie_rechnen(umriss, linie, toleranz, schritt)
    if len(linie) < 2 or len(umriss) < 3:
        return rechen
    s = _schnitte(umriss, rechen)
    innen = [(a[0], b[0]) for a, b in zip(s, s[1:]) if _innen_zwischen(umriss, rechen, a[0], b[0])]
    if innen:
        tiefe = abstand_innen(linie[[0, -1]], umriss)
        kreuzungen = [x[0] for x in _schnitte(gross, rechen)]
        von, bis = 0.0, float(len(rechen) - 1)
        if tiefe[0] > -toleranz:
            vor = [l for l in kreuzungen if l < innen[0][0] - 1e-9]
            von = vor[-1] if vor else von
        if tiefe[1] > -toleranz:
            nach = [l for l in kreuzungen if l > innen[-1][1] + 1e-9]
            bis = nach[0] if nach else bis
        if von > 0.0 or bis < len(rechen) - 1:
            rechen = _abschnitt(rechen, von, bis)
    return linie_rechnen(gross, rechen, toleranz, schritt)


def _ohne_doppelte(p: np.ndarray) -> np.ndarray:
    weiter = np.hypot(*(p - np.roll(p, -1, axis=0)).T) > 1e-9
    return p[weiter] if weiter.any() else p[:1]


def _rand_vorwaerts(polygon: np.ndarray, von: tuple[int, float], bis: tuple[int, float]) -> list[np.ndarray]:
    """Ecken des Polygons auf dem Rand vom Punkt `von` vorwärts bis `bis` (beide als Kante und Anteil)."""
    n = len(polygon)
    i, ui = von
    j, uj = bis
    if i == j and ui <= uj:
        return []
    ecken = []
    k = (i + 1) % n
    while True:
        ecken.append(polygon[k])
        if k == j:
            break
        k = (k + 1) % n
    return ecken


def teilen(polygon: np.ndarray, sehne) -> tuple[np.ndarray, np.ndarray]:
    """Polygon entlang einer Sehne (Punkte A … B, A auf Kante i, B auf Kante j) in zwei Polygone teilen."""
    punkte, a, b = sehne
    pa, pb = punkte[0], punkte[-1]
    innen = list(punkte[1:-1])
    eins = np.array([pa, *_rand_vorwaerts(polygon, a, b), pb, *innen[::-1]])
    zwei = np.array([pb, *_rand_vorwaerts(polygon, b, a), pa, *innen])
    return _ohne_doppelte(eins), _ohne_doppelte(zwei)


def _zerteilen(teil: np.ndarray, linie: np.ndarray, tiefe: int = 0) -> list[np.ndarray]:
    s = sehnen(teil, linie)
    if not s or tiefe > 200:
        return [teil]
    ergebnis = []
    for t in teilen(teil, s[0]):
        if len(t) >= 3 and abs(flaeche(t)) >= _FLAECHE_MIN_MM2:
            ergebnis += _zerteilen(t, linie, tiefe + 1)
    return ergebnis


def zerlegen(polygon: np.ndarray, linien) -> list[np.ndarray]:
    """Polygon durch die Linienzüge zerlegen; ungültige Linien bleiben ohne Wirkung. Ohne gültige Linie: ein Teil.
    Die Reihenfolge der Teile ist fest (gleiche Eingabe, gleiche Reihenfolge), sagt aber sonst nichts."""
    teile = [np.asarray(polygon, dtype=float)]
    for linie in linien:
        linie = np.asarray(linie, dtype=float)
        if not gueltig(polygon, linie):
            continue
        teile = [t for teil in teile for t in _zerteilen(teil, linie)]
    return teile


def verlaengert(linie, laenge_mm: float) -> np.ndarray:
    """Linienzug, an beiden Enden in Richtung des ersten und letzten Stücks um `laenge_mm` verlängert."""
    p = np.asarray(linie, dtype=float).copy()
    for ende, nachbar in ((0, 1), (-1, -2)):
        r = p[ende] - p[nachbar]
        n = float(np.hypot(*r))
        if n > _EPS:
            p[ende] = p[ende] + r / n * laenge_mm
    return p


def teil_an(teile: list[np.ndarray], punkt) -> int | None:
    """Index des Teils, in dem der Punkt liegt (Punkte auf einer Linie: keiner)."""
    for i, t in enumerate(teile):
        if abstand_innen(punkt, t)[0] > _INNEN_MM:
            return i
    return None


def innerster_punkt(polygon: np.ndarray, raster_mm: float = 0.25) -> tuple[float, float]:
    """Punkt mit dem größten Abstand zum Rand (Distanztransformation im Raster): bleibt im Teil, auch wenn eine
    Linie danach etwas verschoben wird."""
    mini = polygon.min(axis=0) - 2 * raster_mm
    groesse = np.ceil((polygon.max(axis=0) + 2 * raster_mm - mini) / raster_mm).astype(int) + 1
    raster = max(raster_mm, float(max(groesse)) * raster_mm / 2000)          # höchstens 2000 Pixel je Seite
    groesse = np.ceil((polygon.max(axis=0) + 2 * raster - mini) / raster).astype(int) + 1
    bild = np.zeros((groesse[1], groesse[0]), np.uint8)
    q = np.round((polygon - mini) / raster * 16).astype(np.int32)
    cv2.fillPoly(bild, [q.reshape(-1, 1, 2)], 255, cv2.LINE_8, 4)
    abstand = cv2.distanceTransform(bild, cv2.DIST_L2, 5)
    y, x = np.unravel_index(int(np.argmax(abstand)), abstand.shape)
    punkt = (float(x * raster + mini[0]), float(y * raster + mini[1]))
    if abstand[y, x] <= 0 or abstand_innen(punkt, polygon)[0] <= _INNEN_MM:     # sehr schmal: Schwerpunkt der Ecken
        return float(polygon[:, 0].mean()), float(polygon[:, 1].mean())
    return punkt
