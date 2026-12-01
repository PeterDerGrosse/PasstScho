# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 27: Umriss vereinfachen, Einbuchtungen und Spalte überbrücken (Lastenheft F57)."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from werkzeugkontur import PX_PRO_MM, pipeline
from werkzeugkontur.entzerrung import Referenz
from werkzeugkontur.erkennung import UMRISS_MAX_MM, umriss_schliessen
from werkzeugkontur.korrektur import Korrektur, Ziel

DUNKEL = (30, 30, 30)
# Kamm: vier Stäbe, je 6 mm breit, 2 mm Spalt, unterschiedlich lang (Treppe wie beim Innensechskant-Satz)
STAEBE_MM = [(40, 120), (48, 90), (56, 60), (64, 30)]      # (x, Länge), Oberkante bei y = 20


def _px(mm):
    return int(round(mm * PX_PRO_MM))


def _kamm_maske(spalt_mm=2.0):
    maske = np.zeros((_px(170), _px(120)), np.uint8)
    for i, (_, laenge) in enumerate(STAEBE_MM):
        x = 40 + i * (6 + spalt_mm)
        maske[_px(20):_px(20 + laenge), _px(x):_px(x + 6)] = 255
    return maske


def _flaeche_huelle(maske):
    punkte = cv2.findNonZero(maske)
    return cv2.contourArea(cv2.convexHull(punkte))


def test_null_laesst_die_maske_unveraendert():
    maske = _kamm_maske()
    assert np.array_equal(umriss_schliessen(maske, 0.0), maske)


def test_spalte_zu_treppe_bleibt():
    maske = _kamm_maske()
    neu = umriss_schliessen(maske, 5.0)
    assert np.all(neu[maske > 0] == 255)                       # nur dazu, nie weg
    anzahl, _ = cv2.connectedComponents(neu)
    assert anzahl == 2                                         # Hintergrund und ein Werkzeug
    # Spalt zwischen Stab 1 und 2, mitten in der gemeinsamen Länge: gefüllt
    assert neu[_px(60), _px(47)] == 255
    # Treppe: neben dem kurzen Stab, unterhalb seines Endes, bleibt Papier
    assert neu[_px(100), _px(67)] == 0
    assert neu[_px(130), _px(51)] == 0
    assert cv2.countNonZero(neu) < 0.9 * _flaeche_huelle(maske)


def test_anschlag_ist_die_konvexe_huelle():
    maske = _kamm_maske()
    neu = umriss_schliessen(maske, UMRISS_MAX_MM)
    assert np.all(neu[maske > 0] == 255)
    assert abs(cv2.countNonZero(neu) - _flaeche_huelle(maske)) < 0.02 * _flaeche_huelle(maske)


def test_groesserer_wert_fuellt_mehr():
    maske = _kamm_maske()
    flaechen = [cv2.countNonZero(umriss_schliessen(maske, b)) for b in (0.0, 5.0, 20.0, 40.0, UMRISS_MAX_MM)]
    assert flaechen == sorted(flaechen) and flaechen[0] < flaechen[1] < flaechen[2] < flaechen[-1]


@pytest.mark.parametrize("breite_mm, verschmolzen", [(2.0, False), (5.0, True)])
def test_nahe_teile_verschmelzen(breite_mm, verschmolzen):
    maske = np.zeros((_px(100), _px(100)), np.uint8)
    maske[_px(20):_px(80), _px(20):_px(40)] = 255
    maske[_px(20):_px(80), _px(43):_px(60)] = 255              # 3 mm Abstand
    anzahl, _ = cv2.connectedComponents(umriss_schliessen(maske, breite_mm))
    assert (anzahl == 2) == verschmolzen


def test_maske_am_bildrand():
    maske = np.zeros((_px(60), _px(60)), np.uint8)
    maske[:_px(30), :_px(10)] = 255
    maske[:_px(30), _px(12):_px(22)] = 255
    neu = umriss_schliessen(maske, 5.0)
    assert neu.shape == maske.shape and neu[_px(10), _px(11)] == 255


def _kamm_bild():
    bild = np.full((_px(170), _px(120), 3), 225, np.uint8)
    bild[_kamm_maske() > 0] = DUNKEL
    return bild


def _vorbereitet(bild):
    return pipeline.Vorbereitet(None, type("E", (), {"bild": bild, "info": ""})(), bild,
                                pipeline.hintergrund_schaetzen(bild), pipeline.papier_ausgleichen(bild), None,
                                Korrektur(*bild.shape[:2]))


@pytest.fixture
def ohne_feinabgleich(monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)


def _im_umriss(w, x_mm, y_mm):
    return cv2.pointPolygonTest(w.werkzeug.aussen, (float(_px(x_mm)), float(_px(y_mm))), False) > 0


def test_pipeline_standard_schliesst_spalte(ohne_feinabgleich):
    v = _vorbereitet(_kamm_bild())
    for stufe in (pipeline.Stufe.GROB, pipeline.Stufe.FEIN):
        aus = pipeline.analysieren(v, pipeline.Einstellungen(umriss_schliessen_mm=0.0), stufe=stufe)
        assert len(aus.werkzeuge) == 4, stufe
        e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=stufe)          # Standard 5 mm
        assert len(e.werkzeuge) == 1, stufe
        w = e.werkzeuge[0]
        assert _im_umriss(w, 47, 60) and not _im_umriss(w, 67, 100)
        # Der Kantennachzug darf die Brücke nicht in den Spalt zurückziehen: Die fertige Kontur
        # läuft am Spalt (x = 46 bis 48 mm) nicht tiefer als 1 mm unter die Oberkante (y = 20 mm).
        p = w.aussen_fein_px
        oben = p[(p[:, 0] > _px(46.3)) & (p[:, 0] < _px(47.7)) & (p[:, 1] < _px(40))]
        assert len(oben) and oben[:, 1].max() < _px(21), stufe
        # Abmessungen bleiben die des Kamms
        assert abs(w.abmessungen.laenge_mm - 120) < 0.5 and abs(w.abmessungen.breite_mm - 30) < 0.5


def test_pipeline_gemalter_trennstrich_bleibt_offen(ohne_feinabgleich):
    v = _vorbereitet(_kamm_bild())
    # Papierstrich durch den ersten Spalt, über die ganze Länge
    v.korrektur.pinsel([(_px(47), _px(15)), (_px(47), _px(145))], 1.0, Ziel.PAPIER)
    e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert len(e.werkzeuge) == 2
    assert e.maske[_px(60), _px(47)] == 0


def test_pipeline_eigener_wert_je_werkzeug(ohne_feinabgleich):
    bild = _kamm_bild()
    bild[_px(20):_px(60), _px(90):_px(96)] = DUNKEL            # zwei Stäbe weit rechts, 2 mm Spalt
    bild[_px(20):_px(60), _px(98):_px(104)] = DUNKEL
    v = _vorbereitet(bild)
    eigen = pipeline.WerkzeugEinstellungen(umriss_schliessen_mm=0.0)
    v.profile.append(pipeline.Profil((float(_px(93)), float(_px(40))), eigen))
    e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    # Kamm verschmilzt (allgemein 5 mm), der Stab mit eigenem Wert 0 bleibt für sich, sein Nachbar auch
    assert len(e.werkzeuge) == 3
    assert e.maske[_px(40), _px(97)] == 0


def test_inbus_foto_ein_umriss():
    """Innensechskant-Satz: Mit dem Standardwert ein Werkzeug, die Spalte zwischen den Schlüsseln sind zu."""
    pfad = Path(__file__).parent.parent / "Beispielbild" / "InnensechskantschluesselLang.JPG"
    if not pfad.exists():
        pytest.skip(f"Foto fehlt: {pfad.name}")
    v = pipeline.vorbereiten(pfad, referenz=Referenz.QUADRAT)
    aus = pipeline.analysieren(v, pipeline.Einstellungen(referenz=Referenz.QUADRAT, umriss_schliessen_mm=0.0))
    e = pipeline.analysieren(v, pipeline.Einstellungen(referenz=Referenz.QUADRAT))
    assert len(e.werkzeuge) == 1 and not e.werkzeuge[0].innen
    assert np.all(e.maske[aus.maske > 0] == 255)
    flaeche_aus = sum(w.werkzeug.flaeche_px for w in aus.werkzeuge)
    assert e.werkzeuge[0].werkzeug.flaeche_px > 1.03 * flaeche_aus
    assert abs(e.werkzeuge[0].abmessungen.laenge_mm - aus.werkzeuge[0].abmessungen.laenge_mm) < 0.5
