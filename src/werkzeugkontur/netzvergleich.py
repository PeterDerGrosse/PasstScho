# SPDX-License-Identifier: GPL-3.0-or-later
"""Vergleich zweier Körper als Dreiecksnetze (Block 83 im Skript `werkzeug/vergleich_netzkern.py`, seit Block 84
auch für die Vergleichstests Netzkern gegen B-Rep).

- `hausdorff`: Näherung des Hausdorff-Abstands über flächengleich verteilte Stichproben auf beiden Netzen, Abstand
  zum nächsten Dreieck des anderen Netzes (exakt je Kandidat), beide Richtungen; getrennt ohne das Band der Fase.
- `brep_manifold`: build123d-Körper fein tesselliert als Manifold.
"""

from __future__ import annotations

import manifold3d as m3
import numpy as np
from scipy.spatial import cKDTree

from . import netzkern as nk

GRENZE_MM = 0.1
FEIN_MM = 0.01


# Abstand Punkt – Dreiecksnetz

def _naechster_punkt(p: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Nächster Punkt auf den Dreiecken (a, b, c) zu den Punkten p, alles (N, 3) (Ericson, Real-Time Collision
    Detection 5.1.5), vektorisiert."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = np.einsum("ij,ij->i", ab, ap), np.einsum("ij,ij->i", ac, ap)
    bp = p - b
    d3, d4 = np.einsum("ij,ij->i", ab, bp), np.einsum("ij,ij->i", ac, bp)
    cp = p - c
    d5, d6 = np.einsum("ij,ij->i", ab, cp), np.einsum("ij,ij->i", ac, cp)
    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    nenner = va + vb + vc
    nenner = np.where(np.abs(nenner) < 1e-30, 1e-30, nenner)
    v, w = vb / nenner, vc / nenner
    ergebnis = a + ab * v[:, None] + ac * w[:, None]          # innen

    def setze(maske, wert):
        ergebnis[maske] = wert[maske]

    with np.errstate(divide="ignore", invalid="ignore"):
        t_bc = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        setze((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), b + (c - b) * t_bc[:, None])
        t_ac = d2 / (d2 - d6)
        setze((vb <= 0) & (d2 >= 0) & (d6 <= 0), a + ac * t_ac[:, None])
        t_ab = d1 / (d1 - d3)
        setze((vc <= 0) & (d1 >= 0) & (d3 <= 0), a + ab * t_ab[:, None])
    setze((d6 >= 0) & (d5 <= d6), c)
    setze((d3 >= 0) & (d4 <= d3), b)
    setze((d1 <= 0) & (d2 <= 0), a)
    return ergebnis


class Abstandsnetz:
    """Netz für Abstandsabfragen: Dreiecke auf höchstens 1 mm Kantenlänge verfeinert, Mittelpunkte im KD-Baum,
    je Punkt die nächsten Kandidaten exakt geprüft. 96 Kandidaten (Block 102, vorher 24): Große ebene Flächen mit
    langen, schmalen Dreiecken (Netz-Bin) haben Mittelpunkte weit weg vom geprüften Punkt; mit zu wenigen Kandidaten
    kam dort ein Abstand bis 0,8 mm heraus, wo der wahre 0,01 mm ist. Mehr Kandidaten machen den Abstand nur
    genauer, nie größer."""

    def __init__(self, m: m3.Manifold, kante_mm: float = 1.0, kandidaten: int = 96) -> None:
        netz = m.refine_to_length(kante_mm).to_mesh()
        self.ecken = np.asarray(netz.vert_properties, dtype=float)[:, :3]
        self.dreiecke = np.asarray(netz.tri_verts, dtype=np.int64)
        self.baum = cKDTree(self.ecken[self.dreiecke].mean(axis=1))
        self.kandidaten = kandidaten

    def abstand(self, punkte: np.ndarray, block: int = 20000) -> np.ndarray:
        ergebnis = np.empty(len(punkte))
        for s in range(0, len(punkte), block):
            p = punkte[s:s + block]
            _, idx = self.baum.query(p, k=self.kandidaten)
            tri = self.dreiecke[idx.ravel()]
            pp = np.repeat(p, self.kandidaten, axis=0)
            q = _naechster_punkt(pp, self.ecken[tri[:, 0]], self.ecken[tri[:, 1]], self.ecken[tri[:, 2]])
            d = np.linalg.norm(q - pp, axis=1)
            d[~np.isfinite(d)] = np.inf                  # entartete Dreiecke (Fläche 0)
            ergebnis[s:s + block] = d.reshape(len(p), -1).min(axis=1)
        return ergebnis


def stichproben(m: m3.Manifold, anzahl: int, zufall: np.random.Generator) -> np.ndarray:
    netz = m.to_mesh()
    e = np.asarray(netz.vert_properties, dtype=float)[:, :3]
    d = np.asarray(netz.tri_verts, dtype=np.int64)
    a, b, c = e[d[:, 0]], e[d[:, 1]], e[d[:, 2]]
    flaeche = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    wahl = zufall.choice(len(d), size=anzahl, p=flaeche / flaeche.sum())
    u, v = zufall.random(anzahl), zufall.random(anzahl)
    aussen = u + v > 1
    u[aussen], v[aussen] = 1 - u[aussen], 1 - v[aussen]
    return a[wahl] + (b[wahl] - a[wahl]) * u[:, None] + (c[wahl] - a[wahl]) * v[:, None]


def brep_manifold(teil, toleranz_mm: float = FEIN_MM) -> m3.Manifold:
    ecken, dreiecke = nk.brep_netz(teil, toleranz_mm, kopie=True)
    return nk.manifold_aus_netz(ecken, dreiecke)


def hausdorff(netz: m3.Manifold, brep: m3.Manifold, oben: float, fase: float, anzahl: int = 100000,
              kante_mm: float = 1.0) -> dict:
    zufall = np.random.default_rng(83)
    ergebnis = {}
    for name, von, nach in (("netz→brep", netz, brep), ("brep→netz", brep, netz)):
        p = stichproben(von, anzahl, zufall)
        d = Abstandsnetz(nach, kante_mm).abstand(p)
        band = (p[:, 2] <= oben + 0.05) & (p[:, 2] >= oben - fase - 0.2)
        ergebnis[name] = {"max": float(d.max()), "p999": float(np.quantile(d, 0.999)),
                          "max_ohne_fase": float(d[~band].max()) if np.any(~band) else 0.0,
                          "ueber_ohne_fase": int(np.sum(d[~band] > GRENZE_MM))}
    return ergebnis
