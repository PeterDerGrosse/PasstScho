# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 3: Kalibrierquadrat finden und vermessen (Lastenheft F7 bis F11, Abnahme A1)."""

import cv2
import numpy as np
import pytest

from werkzeugkontur import PX_PRO_MM
from werkzeugkontur.entzerrung import laden_und_entzerren
from werkzeugkontur.erkennung import Quadrat, quadrat_finden


@pytest.fixture(scope="module")
def entzerrtes_beispiel(beispielbild_pfad):
    return laden_und_entzerren(beispielbild_pfad)


def _blatt_mit_quadraten(quadrate_mm, groesse_mm=(210, 297), drehung_grad=0.0):
    """Weißes Blatt bei PX_PRO_MM mit dunklen Quadraten (x, y, kante in mm, Mitte oben links gezählt)."""
    bild = np.full((groesse_mm[1] * PX_PRO_MM, groesse_mm[0] * PX_PRO_MM, 3), 225, dtype=np.uint8)
    for x, y, kante in quadrate_mm:
        mitte = ((x + kante / 2) * PX_PRO_MM, (y + kante / 2) * PX_PRO_MM)
        rechteck = cv2.boxPoints((mitte, (kante * PX_PRO_MM, kante * PX_PRO_MM), drehung_grad))
        cv2.fillPoly(bild, [np.round(rechteck).astype(np.int32)], (25, 25, 25))
    return bild


def test_quadrat_synthetisch_genau():
    bild = _blatt_mit_quadraten([(30, 150, 50)])
    q = quadrat_finden(bild)
    assert q is not None
    assert abs(q.kante_mm - 50.0) < 0.15
    assert abs(q.mitte[0] / PX_PRO_MM - 55) < 0.2 and abs(q.mitte[1] / PX_PRO_MM - 175) < 0.2
    assert q.warnung() is None


def test_quadrat_gedreht():
    bild = _blatt_mit_quadraten([(30, 150, 50)], drehung_grad=12)
    q = quadrat_finden(bild)
    assert q is not None
    assert abs(q.kante_mm - 50.0) < 0.2


def test_quadrat_bevorzugt_das_quadratischste():
    # Ein Rechteck 60 x 40 und ein Quadrat 50: das Quadrat gewinnt.
    bild = _blatt_mit_quadraten([(30, 150, 50)])
    cv2.rectangle(bild, (120 * PX_PRO_MM, 40 * PX_PRO_MM), (180 * PX_PRO_MM, 80 * PX_PRO_MM), (25, 25, 25), cv2.FILLED)
    q = quadrat_finden(bild)
    assert q is not None
    assert abs(q.kante_mm - 50.0) < 0.2


def test_quadrat_per_klick_waehlen():
    # Zwei Quadrate, der Klick entscheidet (F10).
    bild = _blatt_mit_quadraten([(30, 150, 50), (120, 40, 48)])
    q = quadrat_finden(bild, auswahl_punkt=(144 * PX_PRO_MM, 64 * PX_PRO_MM))
    assert q is not None
    assert abs(q.kante_mm - 48.0) < 0.2
    assert quadrat_finden(bild, auswahl_punkt=(100 * PX_PRO_MM, 250 * PX_PRO_MM)) is None


def test_warnung_bei_abweichung():
    bild = _blatt_mit_quadraten([(30, 150, 48)])
    q = quadrat_finden(bild)
    assert q is not None
    assert q.warnung(soll_mm=50.0) is not None       # 4 % daneben
    assert q.warnung(soll_mm=48.0) is None
    assert abs(q.abweichung_prozent(soll_mm=50.0) + 4.0) < 0.5


def test_kein_quadrat_auf_leerem_blatt():
    bild = _blatt_mit_quadraten([])
    assert quadrat_finden(bild) is None


def test_quadrat_im_beispielbild_a1(entzerrtes_beispiel):
    q = quadrat_finden(entzerrtes_beispiel.bild)
    assert isinstance(q, Quadrat)
    assert abs(q.kante_mm - 50.0) <= 1.0, f"Quadrat misst {q.kante_mm:.2f} mm"
    assert q.warnung() is None
    # Lage im Foto: links unterhalb der Mitte (etwa 60 mm von links, 160 mm von oben)
    assert 40 < q.mitte[0] / PX_PRO_MM < 80
    assert 140 < q.mitte[1] / PX_PRO_MM < 180


def test_quadrat_grau_auf_hellem_papier():
    # Hell ausgeleuchtetes Foto: Papier fast weiß, das gedruckte Quadrat nur mittelgrau (über der alten Schwelle 90).
    bild = np.full((297 * PX_PRO_MM, 210 * PX_PRO_MM, 3), 248, dtype=np.uint8)
    cv2.rectangle(bild, (120 * PX_PRO_MM, 30 * PX_PRO_MM), (170 * PX_PRO_MM, 80 * PX_PRO_MM), (115, 115, 115), cv2.FILLED)
    # Schwarzes Werkzeug daneben: darf das graue Quadrat nicht verdrängen.
    cv2.rectangle(bild, (30 * PX_PRO_MM, 60 * PX_PRO_MM), (60 * PX_PRO_MM, 260 * PX_PRO_MM), (30, 30, 30), cv2.FILLED)
    q = quadrat_finden(bild)
    assert q is not None
    assert abs(q.kante_mm - 50.0) < 0.2
    assert abs(q.mitte[0] / PX_PRO_MM - 145) < 0.3 and abs(q.mitte[1] / PX_PRO_MM - 55) < 0.3


def test_quadrat_im_hellen_foto():
    """Foto mit Systemkamera, weißem Blatt und guter Beleuchtung: Das Quadrat ist dort grau statt schwarz."""
    from pathlib import Path

    from werkzeugkontur.entzerrung import Referenz
    from werkzeugkontur.pipeline import vorbereiten

    pfad = Path(__file__).parent.parent / "Beispielbild" / "KnipexSeitenschneider.JPG"
    if not pfad.exists():
        pytest.skip(f"Foto fehlt: {pfad.name}")
    vorbereitet = vorbereiten(pfad, referenz=Referenz.QUADRAT)
    q = vorbereitet.quadrat
    assert q is not None
    assert abs(q.kante_mm - 50.0) < 0.2
    # Das Quadrat liegt oben rechts neben der Zange.
    hoehe, breite = vorbereitet.erkennungsbild.shape[:2]
    assert q.mitte[0] > breite / 2 and q.mitte[1] < hoehe / 2
