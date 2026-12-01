# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 2: Bild laden, Blatt finden, entzerren (Lastenheft F1 bis F6)."""

import cv2
import numpy as np
import pytest

from werkzeugkontur import A4_BREITE_MM, A4_HOEHE_MM, PX_PRO_MM
from werkzeugkontur.entzerrung import (
    KeinQuadratGefunden,
    bild_laden,
    blattecken_finden,
    ecken_sortieren,
    entzerren,
    entzerren_ueber_quadrat,
    laden_und_entzerren,
)


def _synthetisches_foto(ecken, groesse=(1200, 900), mit_quadrat=True):
    """Grüne Matte mit einem weißen Viereck an den gegebenen Ecken (oben links, oben rechts, unten rechts, unten links)."""
    bild = np.full((groesse[1], groesse[0], 3), (60, 140, 70), dtype=np.uint8)
    cv2.fillPoly(bild, [np.array(ecken, dtype=np.int32)], (235, 235, 235))
    if mit_quadrat:
        # Ein dunkles Quadrat, perspektivisch passend zum Blatt: wir setzen es einfach
        # in Blattkoordinaten und transformieren es mit derselben Homographie.
        ziel = np.array(ecken, dtype=np.float32)
        quelle = np.array([[0, 0], [210, 0], [210, 297], [0, 297]], dtype=np.float32)
        h = cv2.getPerspectiveTransform(quelle, ziel)
        q = np.array([[[30, 150]], [[80, 150]], [[80, 200]], [[30, 200]]], dtype=np.float32)
        q_bild = cv2.perspectiveTransform(q, h).reshape(4, 2)
        cv2.fillPoly(bild, [np.round(q_bild).astype(np.int32)], (20, 20, 20))
    return bild


def test_bild_laden_liefert_bgr(beispielbild_pfad):
    bild = bild_laden(beispielbild_pfad)
    assert bild.ndim == 3 and bild.shape[2] == 3
    assert bild.dtype == np.uint8
    assert bild.shape[0] > bild.shape[1]  # Beispielbild ist hochkant


def test_ecken_sortieren():
    ungeordnet = np.array([[500, 400], [100, 100], [500, 100], [100, 400]])
    sortiert = ecken_sortieren(ungeordnet)
    np.testing.assert_array_equal(sortiert, [[100, 100], [500, 100], [500, 400], [100, 400]])


def test_blattecken_synthetisch_genau():
    ecken = [(210, 90), (1010, 130), (980, 820), (170, 790)]
    bild = _synthetisches_foto(ecken)
    gefunden = blattecken_finden(bild)
    assert gefunden is not None
    np.testing.assert_allclose(gefunden, np.array(ecken, dtype=float), atol=1.5)


def test_blattecken_beispielbild(beispielbild_pfad):
    bild = bild_laden(beispielbild_pfad)
    ecken = blattecken_finden(bild)
    assert ecken is not None
    hoehe, breite = bild.shape[:2]
    # Blatt füllt den Großteil des Fotos
    flaeche = cv2.contourArea(ecken.astype(np.float32))
    assert flaeche > 0.5 * hoehe * breite
    # Reihenfolge: oben links, oben rechts, unten rechts, unten links
    ol, or_, ur, ul = ecken
    assert ol[0] < or_[0] and ul[0] < ur[0]
    assert ol[1] < ul[1] and or_[1] < ur[1]


def test_entzerren_hochkant_synthetisch():
    ecken = [(210, 90), (760, 110), (740, 850), (190, 830)]  # schmaler als hoch -> hochkant
    bild = _synthetisches_foto(ecken, groesse=(1000, 1000))
    e = entzerren(bild, np.array(ecken, dtype=float))
    assert (e.breite_mm, e.hoehe_mm) == (A4_BREITE_MM, A4_HOEHE_MM)
    assert e.bild.shape[:2] == (int(A4_HOEHE_MM * PX_PRO_MM), int(A4_BREITE_MM * PX_PRO_MM))
    assert e.quelle == "blatt"


def test_entzerren_quer_synthetisch():
    ecken = [(90, 210), (1110, 190), (1130, 760), (110, 740)]  # breiter als hoch -> quer
    bild = _synthetisches_foto(ecken, groesse=(1200, 900))
    e = entzerren(bild, np.array(ecken, dtype=float))
    assert (e.breite_mm, e.hoehe_mm) == (A4_HOEHE_MM, A4_BREITE_MM)
    assert e.bild.shape[:2] == (int(A4_BREITE_MM * PX_PRO_MM), int(A4_HOEHE_MM * PX_PRO_MM))


def test_entzerren_beispielbild(beispielbild_pfad):
    e = laden_und_entzerren(beispielbild_pfad)
    assert e.quelle == "blatt"
    assert (e.breite_mm, e.hoehe_mm) == (A4_BREITE_MM, A4_HOEHE_MM)
    assert e.bild.shape[:2] == (2970, 2100)
    # Nach der Entzerrung ist das Papier an allen vier Rändern hell
    grau = cv2.cvtColor(e.bild, cv2.COLOR_BGR2GRAY)
    rand = 30
    for streifen in (grau[:rand, :], grau[-rand:, :], grau[:, :rand], grau[:, -rand:]):
        assert np.median(streifen) > 150


def test_rueckfall_ueber_quadrat_synthetisch():
    # Der Rückfall korrigiert nur Drehung und Maßstab, keine Perspektive. Deshalb ein
    # um 5 Grad gedrehtes, sonst unverzerrtes Blatt (550 x 778 px entsprechen 210 x 297 mm).
    winkel = np.deg2rad(5)
    drehung = np.array([[np.cos(winkel), -np.sin(winkel)], [np.sin(winkel), np.cos(winkel)]])
    rechteck = np.array([[0, 0], [550, 0], [550, 778], [0, 778]], dtype=float)
    ecken = (rechteck - rechteck.mean(axis=0)) @ drehung.T + (500, 500)
    bild = _synthetisches_foto(np.round(ecken).astype(int).tolist(), groesse=(1000, 1000))
    e = entzerren_ueber_quadrat(bild, quadrat_mm=50.0)
    assert e.quelle == "quadrat"
    # Das Quadrat muss nach der Entzerrung 500 x 500 Pixel groß sein
    grau = cv2.cvtColor(e.bild, cv2.COLOR_BGR2GRAY)
    dunkel = (grau < 60).astype(np.uint8)
    konturen, _ = cv2.findContours(dunkel, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    groesste = max(konturen, key=cv2.contourArea)
    x, y, b, h = cv2.boundingRect(groesste)
    assert abs(b - 50 * PX_PRO_MM) <= 3 and abs(h - 50 * PX_PRO_MM) <= 3


def test_rueckfall_ohne_quadrat_meldet_fehler():
    bild = _synthetisches_foto([(100, 100), (700, 100), (700, 800), (100, 800)], groesse=(900, 900), mit_quadrat=False)
    with pytest.raises(KeinQuadratGefunden):
        entzerren_ueber_quadrat(bild)
