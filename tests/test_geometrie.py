# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 5 und 25: Umrechnung, Vereinfachung, Geometrie-Modus, Offset, Abmessungen (Lastenheft F18 bis F20, F28)."""

import math

import cv2
import numpy as np

from werkzeugkontur import PX_PRO_MM
from werkzeugkontur.geometrie import (
    Darstellung,
    abmessungen,
    mm_nach_px,
    offset_punkte,
    px_nach_mm,
    kontur_abtasten,
    selbstschnitte,
    vereinfachen,
    vereinfachen_geometrie,
    vereinfachen_polygon,
)


def _rechteck_dicht(x0, y0, b, h, schritt=0.1):
    """Dichte Punktfolge eines Rechtecks in mm, gegen den Uhrzeigersinn."""
    punkte = []
    for t in np.arange(0, b, schritt):
        punkte.append((x0 + t, y0))
    for t in np.arange(0, h, schritt):
        punkte.append((x0 + b, y0 + t))
    for t in np.arange(0, b, schritt):
        punkte.append((x0 + b - t, y0 + h))
    for t in np.arange(0, h, schritt):
        punkte.append((x0, y0 + h - t))
    return np.array(punkte)


def _kreis_dicht(mx, my, r, schritt=0.1):
    n = int(2 * math.pi * r / schritt)
    w = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([mx + r * np.cos(w), my + r * np.sin(w)], axis=1)


def _langloch_dicht(x0, y0, laenge, breite, schritt=0.1):
    """Langloch: zwei Geraden und zwei Halbkreise, gegen den Uhrzeigersinn, ab linkem unteren Geradenanfang."""
    r = breite / 2
    gerade = laenge - breite
    punkte = []
    for t in np.arange(0, gerade, schritt):
        punkte.append((x0 + r + t, y0))
    n = int(math.pi * r / schritt)
    for w in np.linspace(-math.pi / 2, math.pi / 2, n, endpoint=False):
        punkte.append((x0 + r + gerade + r * math.cos(w), y0 + r + r * math.sin(w)))
    for t in np.arange(0, gerade, schritt):
        punkte.append((x0 + r + gerade - t, y0 + breite))
    for w in np.linspace(math.pi / 2, 3 * math.pi / 2, n, endpoint=False):
        punkte.append((x0 + r + r * math.cos(w), y0 + r + r * math.sin(w)))
    return np.array(punkte)


def test_px_nach_mm_und_zurueck():
    hoehe_px = 297 * PX_PRO_MM
    px = np.array([[0, hoehe_px - 1], [2099, 0]])       # Pixel unten links und oben rechts
    mm = px_nach_mm(px, hoehe_px)
    np.testing.assert_allclose(mm[0], [0.05, 0.05])
    np.testing.assert_allclose(mm[1], [209.95, 296.95])
    np.testing.assert_allclose(mm_nach_px(mm, hoehe_px), px)


def test_polygon_vereinfachung_rechteck():
    k = vereinfachen_polygon(_rechteck_dicht(10, 20, 40, 30), 0.2)
    assert len(k.segmente) == 4
    assert k.anzahl_boegen == 0
    np.testing.assert_allclose(sorted(map(tuple, k.punkte)), [(10, 20), (10, 50), (50, 20), (50, 50)], atol=0.11)


def test_polygon_toleranz_wirkt():
    kreis = _kreis_dicht(50, 50, 15)
    grob = vereinfachen_polygon(kreis, 1.0)
    fein = vereinfachen_polygon(kreis, 0.05)
    assert 6 <= len(grob.segmente) < len(fein.segmente)


def test_geometrie_kreis():
    k = vereinfachen_geometrie(_kreis_dicht(50, 50, 15), 0.1)
    assert k.anzahl_boegen == len(k.segmente)          # nur Bögen
    assert len(k.segmente) <= 4
    for s in k.segmente:
        assert abs(s.radius() - 15) < 0.1
        assert s.bulge > 0                              # gegen den Uhrzeigersinn


def test_geometrie_langloch():
    k = vereinfachen_geometrie(_langloch_dicht(10, 10, 60, 20), 0.1)
    assert k.anzahl_boegen >= 2
    geraden = [s for s in k.segmente if not s.ist_bogen]
    assert len(geraden) == 2
    for s in geraden:
        assert abs(math.dist(s.start, s.ende) - 40) < 0.3
    for s in k.segmente:
        if s.ist_bogen:
            assert abs(s.radius() - 10) < 0.15
    assert k.anzahl("gerade") == 2


def test_geometrie_rechteck_vier_geraden():
    k = vereinfachen_geometrie(_rechteck_dicht(10, 20, 40, 30), 0.2)
    assert k.anzahl_boegen == 0
    assert len(k.segmente) == 4 and k.anzahl("gerade") == 4
    # Ecken als Schnittpunkte der Ausgleichsgeraden: genau auf den Rechteckecken
    for ecke in [(10, 20), (10, 50), (50, 20), (50, 50)]:
        assert np.min(np.linalg.norm(k.punkte - ecke, axis=1)) < 0.02


def test_geometrie_im_uhrzeigersinn_negativer_bulge():
    kreis = _kreis_dicht(50, 50, 15)[::-1]
    k = vereinfachen_geometrie(kreis, 0.1)
    assert k.anzahl_boegen == len(k.segmente)
    assert all(s.bulge < 0 for s in k.segmente)


def test_kontur_ist_geschlossen():
    for darstellung in Darstellung:
        for dicht in (_langloch_dicht(10, 10, 60, 20), _rechteck_dicht(10, 20, 40, 30), _kreis_dicht(50, 50, 15)):
            k = vereinfachen(dicht, 0.1, darstellung)
            for a, b in zip(k.segmente, k.segmente[1:] + k.segmente[:1]):
                assert a.ende == b.start


def test_offset_quadrat_waechst():
    q = _rechteck_dicht(10, 10, 20, 20)
    gross = offset_punkte(q, 1.0)
    assert abs(gross[:, 0].min() - 9.0) < 0.1 and abs(gross[:, 0].max() - 31.0) < 0.1
    assert abs(gross[:, 1].min() - 9.0) < 0.1 and abs(gross[:, 1].max() - 31.0) < 0.1
    # Ecken sind rund: der nächste Konturpunkt zur alten Außenecke (9, 9) liegt auf dem
    # Viertelkreis um (10, 10), also etwa sqrt(2) - 1 = 0,41 mm entfernt statt 0.
    assert np.min(np.linalg.norm(gross - [9, 9], axis=1)) > 0.35


def test_offset_null_und_loch():
    q = _rechteck_dicht(10, 10, 20, 20)
    assert np.array_equal(offset_punkte(q, 0.0), q)
    loch = offset_punkte(q, 1.0, loch=True)
    assert abs(loch[:, 0].min() - 11.0) < 0.1 and abs(loch[:, 0].max() - 29.0) < 0.1
    assert offset_punkte(_rechteck_dicht(10, 10, 2, 2), 1.5, loch=True).shape == (0, 2)


def test_offset_dann_vereinfachen():
    k = vereinfachen_geometrie(offset_punkte(_rechteck_dicht(10, 10, 40, 20), 2.0), 0.1)
    assert k.anzahl_boegen == 4
    assert k.anzahl("gerade") == 4
    for s in k.segmente:
        if s.ist_bogen:
            assert abs(s.radius() - 2.0) < 0.15


def test_abmessungen_und_gridfinity():
    a = abmessungen(_rechteck_dicht(10, 10, 90, 30))
    assert abs(a.laenge_mm - 90) < 0.2 and abs(a.breite_mm - 30) < 0.2
    assert (a.gridfinity_laenge, a.gridfinity_breite) == (3, 1)
    gedreht = _rechteck_dicht(0, 0, 90, 30) @ np.array([[math.cos(0.5), math.sin(0.5)], [-math.sin(0.5), math.cos(0.5)]])
    b = abmessungen(gedreht)
    assert abs(b.laenge_mm - 90) < 0.2 and abs(b.breite_mm - 30) < 0.2
    assert abmessungen(_rechteck_dicht(0, 0, 42, 42)).gridfinity_laenge == 1
    assert abmessungen(_rechteck_dicht(0, 0, 42.5, 42)).gridfinity_laenge == 2


def test_selbstschnitte():
    from werkzeugkontur.geometrie import selbstschnitte
    assert selbstschnitte([(0, 0), (10, 0), (10, 10), (0, 10)]) == []
    assert selbstschnitte([(0, 0), (10, 10), (10, 0), (0, 10)]) == [(0, 2)]     # Schleife (Acht)
    kreis = [(np.cos(a) * 5, np.sin(a) * 5) for a in np.linspace(0, 2 * np.pi, 200, endpoint=False)]
    assert selbstschnitte(kreis) == []


def _schaft_pixelkontur(breite_mm, laenge_mm, winkel_grad, mitte_mm=(80.0, 60.0), hoehe_px=1200):
    """Gedrehtes Rechteck als Pixelmaske (10 px/mm), Kontur über findContours, zurück in mm."""
    w = math.radians(winkel_grad)
    achse, quer = np.array([math.cos(w), math.sin(w)]), np.array([-math.sin(w), math.cos(w)])
    m = np.array(mitte_mm)
    ecken_mm = [m + sa * laenge_mm / 2 * achse + sq * breite_mm / 2 * quer for sa, sq in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ecken_px = mm_nach_px(np.array(ecken_mm), hoehe_px)
    maske = np.zeros((hoehe_px, 1600), np.uint8)
    cv2.fillPoly(maske, [np.round(ecken_px * 16).astype(np.int32)], 255, cv2.LINE_8, 4)
    konturen, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return px_nach_mm(max(konturen, key=cv2.contourArea), hoehe_px), np.array(ecken_mm)


def test_geometrie_schmaler_schaft_vier_geraden():
    dicht, _ = _schaft_pixelkontur(1.0, 60.0, 7.0)
    k = vereinfachen_geometrie(dicht, 0.2)
    assert len(k.segmente) == 4
    assert k.anzahl("gerade") == 4 and k.anzahl_boegen == 0
    laengen = sorted(math.dist(s.start, s.ende) for s in k.segmente)
    assert abs(laengen[-1] - 60) < 0.3 and abs(laengen[-2] - 60) < 0.3
    assert not selbstschnitte(kontur_abtasten(k))


def test_geometrie_fase_wird_ecke():
    # Rechteck, an einer Ecke 0,3 mm abgefast: Douglas-Peucker behält die Fase (Abweichung 0,21 mm),
    # der Geometrie-Modus setzt die Ecke in den Schnittpunkt der beiden Kanten.
    dicht = _rechteck_dicht(10, 20, 40, 30, schritt=0.05)
    fase = 0.3
    ecke = np.array([50.0, 50.0])
    abstand = np.abs(dicht - ecke).sum(axis=1)
    weg = abstand < fase
    dicht = dicht[~weg | (abstand < 1e-9)].copy()
    i = int(np.argmin(np.linalg.norm(dicht - ecke, axis=1)))
    dicht = np.vstack([dicht[:i], [(50.0, 50.0 - fase), (50.0 - fase, 50.0)], dicht[i + 1:]])
    assert len(vereinfachen_polygon(dicht, 0.2).segmente) == 5
    k = vereinfachen_geometrie(dicht, 0.2)
    assert len(k.segmente) == 4
    assert np.min(np.linalg.norm(k.punkte - ecke, axis=1)) < 0.05


def test_geometrie_laufzeit_viele_punkte():
    # 20 000 dichte Punkte, 200 Ecken (Zickzack-Stern): muss unkritisch schnell bleiben.
    import time
    winkel = np.linspace(0, 2 * math.pi, 200, endpoint=False)
    radien = np.where(np.arange(200) % 2 == 0, 100.0, 92.0)
    ecken = np.stack([radien * np.cos(winkel), radien * np.sin(winkel)], axis=1)
    dicht = np.vstack([np.linspace(ecken[i], ecken[(i + 1) % 200], 100, endpoint=False) for i in range(200)])
    t = time.perf_counter()
    k = vereinfachen_geometrie(dicht, 0.2)
    assert time.perf_counter() - t < 2.0
    assert len(k.segmente) == 200 and k.anzahl("gerade") == 200


def test_kreisfit_kumuliert_wie_kasa():
    from werkzeugkontur.geometrie import _kreis_anpassen, _Kreisfit
    rng = np.random.default_rng(1)
    punkte = _kreis_dicht(120, 80, 7.5) + rng.normal(0, 0.03, (471, 2))
    fit = _Kreisfit(np.vstack([_rechteck_dicht(0, 0, 200, 150), punkte]))
    versatz = len(_rechteck_dicht(0, 0, 200, 150))
    for a, b in ((0, 40), (100, 300), (0, 470)):
        m1, r1, d1 = _kreis_anpassen(punkte[a:b + 1])
        m2, r2, d2 = fit.anpassen(versatz + a, versatz + b)
        np.testing.assert_allclose(m1, m2, atol=1e-6)
        assert abs(r1 - r2) < 1e-6 and abs(d1 - d2) < 1e-6


def test_geometrie_unabhaengig_vom_startpunkt():
    # Die Naht (Anfang der Punktfolge) darf weder eine Gerade teilen noch eine Ecke verschieben.
    rechteck = _rechteck_dicht(10, 20, 40, 30)
    for verschiebung in range(0, len(rechteck), 97):
        for dicht in (np.roll(rechteck, -verschiebung, axis=0), np.roll(rechteck, -verschiebung, axis=0)[::-1]):
            k = vereinfachen_geometrie(dicht, 0.2)
            assert len(k.segmente) == 4 and k.anzahl("gerade") == 4
            for ecke in [(10, 20), (10, 50), (50, 20), (50, 50)]:
                assert np.min(np.linalg.norm(k.punkte - ecke, axis=1)) < 0.02
            for a, b in zip(k.segmente, k.segmente[1:] + k.segmente[:1]):
                assert a.ende == b.start
