# SPDX-License-Identifier: GPL-3.0-or-later
"""Geometrische Hilfen für Vierecke in Pixelkoordinaten (Blatt und Kalibrierquadrat)."""

from __future__ import annotations

import cv2
import numpy as np


def ecken_sortieren(punkte: np.ndarray) -> np.ndarray:
    """Sortiert vier Punkte zu: oben links, oben rechts, unten rechts, unten links (Bildkoordinaten)."""
    p = np.asarray(punkte, dtype=np.float64).reshape(4, 2)
    summe = p.sum(axis=1)
    diff = p[:, 0] - p[:, 1]
    return np.array([
        p[np.argmin(summe)],   # oben links: x + y minimal
        p[np.argmax(diff)],    # oben rechts: x - y maximal
        p[np.argmax(summe)],   # unten rechts
        p[np.argmin(diff)],    # unten links
    ])


def viereck_aus_kontur(kontur: np.ndarray) -> np.ndarray | None:
    """Nähert eine Kontur durch ein Viereck an. Ecken subpixelgenau über Geradenausgleich je Seite."""
    hull = cv2.convexHull(kontur)
    umfang = cv2.arcLength(hull, True)
    naeherung = None
    for faktor in (0.01, 0.02, 0.03, 0.05, 0.08):
        kandidat = cv2.approxPolyDP(hull, faktor * umfang, True)
        if len(kandidat) == 4:
            naeherung = kandidat.reshape(4, 2).astype(np.float64)
            break
    if naeherung is None:
        return None

    ecken = ecken_sortieren(naeherung)
    # Alle Konturpunkte (nicht die Hülle: die hat auf geraden Seiten fast keine Punkte).
    punkte = kontur.reshape(-1, 2).astype(np.float64)

    # Zwei Durchgänge: erst mit breitem Band um die grobe Seite, dann enger um die angepasste Gerade.
    for band in (0.015, 0.005):
        schwerpunkt = ecken.mean(axis=0)
        geraden = []
        for i in range(4):
            a, b = ecken[i], ecken[(i + 1) % 4]
            richtung = b - a
            laenge = np.linalg.norm(richtung)
            if laenge < 1:
                return None
            normale = np.array([-richtung[1], richtung[0]]) / laenge
            abstand = np.abs((punkte - a) @ normale)
            t = ((punkte - a) @ richtung) / (laenge * laenge)
            nah = (abstand < max(2.0, band * laenge)) & (t > 0.05) & (t < 0.95)
            if nah.sum() < 2:
                geraden.append((a, richtung / laenge))
                continue
            vx, vy, x0, y0 = cv2.fitLine(punkte[nah].astype(np.float32), cv2.DIST_L2, 0, 0.01, 0.01).ravel()
            stuetz = np.array([x0, y0], dtype=np.float64)
            # Konturpunkte liegen auf Pixelmitten, die echte Kante ein halbes Pixel weiter außen.
            nach_aussen = normale if (a - schwerpunkt) @ normale > 0 else -normale
            geraden.append((stuetz + 0.5 * nach_aussen, np.array([vx, vy], dtype=np.float64)))

        neue_ecken = []
        for i in range(4):
            p1, d1 = geraden[(i - 1) % 4]
            p2, d2 = geraden[i]
            matrix = np.array([d1, -d2]).T
            if abs(np.linalg.det(matrix)) < 1e-9:
                neue_ecken.append(ecken[i])
                continue
            s = np.linalg.solve(matrix, p2 - p1)
            neue_ecken.append(p1 + s[0] * d1)
        ecken = ecken_sortieren(np.array(neue_ecken))
    return ecken
