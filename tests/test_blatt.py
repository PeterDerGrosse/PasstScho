# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 28: Werkzeuge nur auf der weißen Fläche erkennen (Lastenheft F58)."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from werkzeugkontur import PX_PRO_MM, pipeline
from werkzeugkontur.entzerrung import Referenz
from werkzeugkontur.erkennung import blattflaeche
from werkzeugkontur.korrektur import Korrektur, Ziel

DUNKEL = (30, 30, 30)
BILDER = Path(__file__).parent.parent / "Beispielbild"


def _px(mm):
    return int(round(mm * PX_PRO_MM))


def _foto(tisch=(60, 60, 60), blatt_bis_mm=(150, 200)):
    """Bild 200 x 260 mm: Blatt oben links bis blatt_bis_mm, rechts und unten Tisch. Ein Stab liegt
    auf dem Blatt, ein gleicher auf dem Tisch."""
    bild = np.full((_px(260), _px(200), 3), tisch, np.uint8)
    bild[:_px(blatt_bis_mm[1]), :_px(blatt_bis_mm[0])] = 235
    bild[_px(40):_px(140), _px(60):_px(75)] = DUNKEL           # auf dem Blatt
    farbe = (200, 200, 200) if sum(tisch) < 300 else DUNKEL
    bild[_px(210):_px(225), _px(40):_px(140)] = farbe          # auf dem Tisch
    return bild


def _vorbereitet(bild):
    hintergrund = pipeline.hintergrund_schaetzen(bild)
    return pipeline.Vorbereitet(None, type("E", (), {"bild": bild, "info": ""})(), bild, hintergrund,
                                pipeline.papier_ausgleichen(bild), None, Korrektur(*bild.shape[:2]),
                                hinweise=pipeline.hinweise_rechnen(bild, hintergrund))


@pytest.fixture
def ohne_feinabgleich(monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)


def test_blatt_auf_dunklem_tisch():
    blatt = blattflaeche(_foto())
    assert blatt is not None
    assert blatt[_px(100), _px(70)] == 255 and blatt[_px(100), _px(20)] == 255      # Stab und Papier
    assert blatt[_px(220), _px(100)] == 0 and blatt[_px(100), _px(180)] == 0        # Tisch unten und rechts
    assert blatt[_px(5), _px(5)] == 255                                              # Bildrand gehört zum Blatt
    anteil = np.count_nonzero(blatt) / blatt.size
    assert abs(anteil - 150 * 200 / (200 * 260)) < 0.03


def test_blatt_auf_hellem_tisch_ueber_die_kante():
    # Tisch fast so hell wie das Papier: Die Blattkante trennt.
    blatt = blattflaeche(_foto(tisch=(205, 208, 210)))
    assert blatt is not None
    assert blatt[_px(100), _px(70)] == 255 and blatt[_px(220), _px(100)] == 0


def test_ganzes_bild_ist_blatt():
    bild = np.full((_px(297), _px(210), 3), 230, np.uint8)
    bild[_px(40):_px(240), _px(90):_px(110)] = DUNKEL
    assert blattflaeche(bild) is None
    # Werkzeug in der Bildecke: Die Hülle des Papiers wäre gekappt, es bleibt beim ganzen Bild.
    bild[:_px(30), :_px(40)] = DUNKEL
    assert blattflaeche(bild) is None


def test_werkzeug_von_rand_zu_rand_teilt_das_blatt_nicht():
    bild = np.full((_px(297), _px(210), 3), 230, np.uint8)
    cv2.line(bild, (_px(120), 0), (_px(60), _px(297) - 1), DUNKEL, _px(12))         # schräg durch das ganze Bild
    bild[_px(100):_px(160), _px(150):_px(170)] = DUNKEL
    assert blattflaeche(bild) is None


def test_pipeline_nur_auf_dem_blatt(ohne_feinabgleich):
    for tisch in ((60, 60, 60), (205, 208, 210)):
        v = _vorbereitet(_foto(tisch))
        for stufe in (pipeline.Stufe.GROB, pipeline.Stufe.FEIN):
            e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=stufe)
            assert len(e.werkzeuge) == 1, (tisch, stufe)
            w = e.werkzeuge[0]
            assert abs(w.abmessungen.laenge_mm - 100) < 0.5 and abs(w.abmessungen.breite_mm - 15) < 0.5
            assert not e.maske[v.hinweise.blatt == 0].any()


def test_gemaltes_ausserhalb_des_blatts_bleibt(ohne_feinabgleich):
    v = _vorbereitet(_foto())
    v.korrektur.pinsel([(_px(60), _px(240)), (_px(120), _px(240))], 8.0, Ziel.WERKZEUG)
    e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert len(e.werkzeuge) == 2


def test_umriss_bruecke_endet_an_der_blattkante(ohne_feinabgleich):
    # Zwei Stäbe ragen bis an die Blattkante; die Brücke dazwischen darf nicht auf den Tisch laufen.
    bild = np.full((_px(260), _px(200), 3), (60, 60, 60), np.uint8)
    bild[:_px(200), :_px(150)] = 235
    bild[_px(120):_px(200), _px(60):_px(70)] = DUNKEL
    bild[_px(120):_px(200), _px(73):_px(83)] = DUNKEL
    v = _vorbereitet(bild)
    e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert len(e.werkzeuge) == 1
    assert not e.maske[v.hinweise.blatt == 0].any()


@pytest.mark.parametrize("name, anzahl", [("Abisolierzange.JPG", 1), ("Schraubendreher.jpg", None)])
def test_fotos_mit_tisch(name, anzahl):
    """Fotos mit Bezug Quadrat, Tisch im Bild: kein Objekt außerhalb des Blatts."""
    if not (BILDER / name).exists():
        pytest.skip(f"Foto fehlt: {name}")
    v = pipeline.vorbereiten(BILDER / name, referenz=Referenz.QUADRAT)
    assert v.hinweise.blatt is not None
    e = pipeline.analysieren(v, pipeline.Einstellungen(referenz=Referenz.QUADRAT, empfindlichkeit=0.5 if anzahl else 0.35))
    assert not e.maske[v.hinweise.blatt == 0].any()
    for w in e.werkzeuge:
        p = w.werkzeug.aussen.reshape(-1, 2)
        assert v.hinweise.blatt[p[:, 1], p[:, 0]].all()
    if anzahl:
        assert len(e.werkzeuge) == anzahl
    else:
        assert len([w for w in e.werkzeuge if w.abmessungen.laenge_mm > 100]) == 6      # sechs Schraubendreher
