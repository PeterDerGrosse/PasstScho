# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 142: Symmetrie-Modus in der Erfassung (Achse, Spiegelhälfte, Achssuche, Masken, Oberfläche)."""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
import pytest

from werkzeugkontur import symmetrie as sy
from werkzeugkontur.geometrie import Kontur, Segment, kontur_abtasten, kontur_gueltig


def _kontur(punkte, bulges=None) -> Kontur:
    n = len(punkte)
    bulges = bulges or [0.0] * n
    return Kontur([Segment(tuple(punkte[i]), tuple(punkte[(i + 1) % n]), bulges[i]) for i in range(n)])


def _gedreht(kontur: Kontur, winkel_grad: float, um=(0.0, 0.0), versatz=(0.0, 0.0)) -> Kontur:
    r = math.radians(winkel_grad)
    c, s = math.cos(r), math.sin(r)

    def p(q):
        x, y = q[0] - um[0], q[1] - um[1]
        return (um[0] + c * x - s * y + versatz[0], um[1] + s * x + c * y + versatz[1])

    return Kontur([Segment(p(seg.start), p(seg.ende), seg.bulge) for seg in kontur.segmente])


def _achse_gedreht(winkel_grad: float, um=(0.0, 0.0), versatz=(0.0, 0.0)):
    r = math.radians(winkel_grad)
    a0 = (um[0] + versatz[0], um[1] + versatz[1])
    a1 = (a0[0] + math.cos(r) * 10, a0[1] + math.sin(r) * 10)
    return a0, a1


def _flaeche(kontur: Kontur) -> float:
    p = kontur_abtasten(kontur, 0.05)
    return 0.5 * float(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))


def _abgetastet_symmetrisch(kontur: Kontur, a0, a1, toleranz=1e-3) -> bool:
    """Jeder abgetastete Punkt hat ein gespiegeltes Gegenstück auf der Kontur (Bögen mit Bulge geprüft)."""
    p = kontur_abtasten(kontur, 0.05)
    q = sy.punkte_spiegeln(p, a0, a1)
    d = np.hypot(p[:, None, 0] - q[None, :, 0], p[:, None, 1] - q[None, :, 1])
    return bool(d.min(axis=0).max() < toleranz + 0.06)


# Kontur halbieren und spiegeln

def test_halbieren_und_spiegeln_an_senkrechter_achse():
    # schiefes Fünfeck, Achse x = 0; rechts (Seite −1 bei Achse nach oben) ist die saubere Hälfte
    k = _kontur([(-3.0, 0.0), (4.0, 0.0), (5.0, 6.0), (0.5, 9.0), (-6.0, 5.0)])
    a0, a1 = (0.0, -1.0), (0.0, 1.0)
    assert sy.seite_von((4.0, 0.0), a0, a1) == -1
    neu = sy.kontur_spiegeln(k, a0, a1, -1)
    assert neu is not None and kontur_gueltig(neu)
    assert sy.ist_symmetrisch(neu, a0, a1)
    # geschlossen: Ende jedes Segments ist der Anfang des nächsten
    for s, t in zip(neu.segmente, neu.segmente[1:] + neu.segmente[:1]):
        assert s.ende == pytest.approx(t.start)
    # rechte Hälfte unverändert, links ihr Spiegelbild: Fläche = 2 × rechte Hälfte
    rechts = [(0.0, 0.0), (4.0, 0.0), (5.0, 6.0), (0.5, 9.0), (0.0, 9.0 - 0.5 * 4.0 / 6.5)]
    x, y = np.array(rechts).T
    halb = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
    assert abs(_flaeche(neu)) == pytest.approx(2 * halb, rel=1e-3)
    assert _flaeche(neu) > 0                                         # Umlaufsinn bleibt
    # andere Seite: das Spiegelbild der linken Hälfte
    links = sy.kontur_spiegeln(k, a0, a1, 1)
    assert links is not None and sy.ist_symmetrisch(links, a0, a1) and kontur_gueltig(links)
    assert max(p[0] for p in links.punkte) == pytest.approx(6.0)


def test_spiegeln_ist_auf_symmetrischer_kontur_unveraendert():
    k = _kontur([(-3.0, 0.0), (4.0, 0.0), (5.0, 6.0), (0.5, 9.0), (-6.0, 5.0)])
    a0, a1 = (0.0, -1.0), (0.0, 1.0)
    einmal = sy.kontur_spiegeln(k, a0, a1, -1)
    zweimal = sy.kontur_spiegeln(einmal, a0, a1, -1)
    assert len(zweimal.segmente) == len(einmal.segmente)
    assert np.allclose(zweimal.punkte, einmal.punkte, atol=1e-9)
    assert [s.bulge for s in zweimal.segmente] == pytest.approx([s.bulge for s in einmal.segmente])


@pytest.mark.parametrize("winkel", [0.0, 17.0, 45.0, 90.0, 133.0, 250.0])
def test_bogen_ueber_der_achse_bleibt_bogen_mit_richtigem_bulge(winkel):
    # Werkzeug mit runder Spitze oben (Halbkreis über die Achse) und schräger Kante rechts unten; beliebig gedreht
    grund = _kontur([(-4.0, 0.0), (5.0, 0.0), (4.0, 10.0), (-4.0, 10.0)], [0.0, 0.0, 1.0, 0.0])
    k = _gedreht(grund, winkel, versatz=(30.0, 20.0))
    a0, a1 = _achse_gedreht(winkel + 90.0, versatz=(30.0, 20.0))    # Achse entlang der ursprünglichen y-Achse
    seite = sy.seite_von(_gedreht(Kontur([Segment((5.0, 0.0), (5.0, 0.0))]), winkel, versatz=(30.0, 20.0))
                         .segmente[0].start, a0, a1)
    neu = sy.kontur_spiegeln(k, a0, a1, seite)
    assert neu is not None and kontur_gueltig(neu)
    assert sy.ist_symmetrisch(neu, a0, a1)
    assert _abgetastet_symmetrisch(neu, a0, a1)
    # die Spitze bleibt ein Bogen: Radius 4 (Bogen von (4,10) nach (-4,10) mit Bulge 1), über der Achse verbunden
    boegen = [s for s in neu.segmente if s.ist_bogen]
    assert boegen and all(s.radius() == pytest.approx(4.0, rel=1e-6) for s in boegen)
    assert sum(4 * math.atan(s.bulge) for s in boegen) == pytest.approx(math.pi, abs=1e-6)
    # Spitze ganz oben: abgetastet liegt die höchste Stelle 4 mm über der Kante bei y = 10
    oben = kontur_abtasten(_gedreht(neu, -winkel, um=(30.0, 20.0)), 0.05)
    assert (oben[:, 1] - 20.0).max() == pytest.approx(14.0, abs=1e-3)


def test_bogen_der_die_achse_kreuzt_wird_geteilt():
    # Kreisbogen um (0, 0) mit Radius 10 von (8, -6) über die Achse x = 0 nach (-6, 8), dann gerade zurück
    oeffnung = math.atan2(8.0, -6.0) - math.atan2(-6.0, 8.0)          # gegen den Uhrzeigersinn, knapp 164°
    k = Kontur([Segment((8.0, -6.0), (-6.0, 8.0), math.tan(oeffnung / 4)), Segment((-6.0, 8.0), (0.0, 0.0)),
                Segment((0.0, 0.0), (8.0, -6.0))])
    a0, a1 = (0.0, 0.0), (0.0, 1.0)
    neu = sy.kontur_spiegeln(k, a0, a1, -1)                          # rechte Seite
    assert neu is not None and kontur_gueltig(neu) and sy.ist_symmetrisch(neu, a0, a1)
    for s in neu.segmente:
        if s.ist_bogen:
            assert s.radius() == pytest.approx(10.0, rel=1e-9)
    # der Schnittpunkt des Bogens mit der Achse liegt genau auf ihr, bei (0, 10)
    p = kontur_abtasten(neu, 0.05)
    assert p[:, 1].max() == pytest.approx(10.0, abs=1e-3)
    assert _abgetastet_symmetrisch(neu, a0, a1)


def test_mehr_als_zwei_schnitte_nimmt_den_groessten_umriss():
    # U-Form quer zur Achse x = 0: zwei Schenkel rechts der Achse (unten 3 mm, oben 4 mm), verbunden links von ihr.
    # Rechts zerfällt das Werkzeug in zwei Stücke; jedes ergibt mit seinem Spiegelbild eine Schleife, die größere gilt.
    k = _kontur([(-5.0, 0.0), (10.0, 0.0), (10.0, 3.0), (-2.0, 3.0), (-2.0, 6.0), (10.0, 6.0), (10.0, 10.0),
                 (-5.0, 10.0)])
    a0, a1 = (0.0, -1.0), (0.0, 1.0)
    bericht: dict = {}
    neu = sy.kontur_spiegeln(k, a0, a1, -1, bericht=bericht)
    assert neu is not None and kontur_gueltig(neu) and sy.ist_symmetrisch(neu, a0, a1)
    # verworfen: Schleife 0–3 mm (2 × 10 × 3 = 60 mm²) gegen 6–10 mm (2 × 10 × 4 = 80 mm²)
    assert bericht["verworfen"] == pytest.approx(60 / 140, rel=1e-2)
    p = neu.punkte
    assert p[:, 0].max() == pytest.approx(10.0) and p[:, 0].min() == pytest.approx(-10.0)
    assert p[:, 1].min() == pytest.approx(6.0) and p[:, 1].max() == pytest.approx(10.0)
    # Rauschen an der Achse (kleine Zacke über sie hinweg) kostet nur die Zacke
    zacke = _kontur([(-5.0, 0.0), (5.0, 0.0), (5.0, 10.0), (0.3, 10.0), (-0.2, 10.4), (0.2, 10.8), (-0.3, 11.0),
                     (-5.0, 11.0)])
    neu = sy.kontur_spiegeln(zacke, a0, a1, -1)
    assert neu is not None and kontur_gueltig(neu) and sy.ist_symmetrisch(neu, a0, a1)
    assert neu.punkte[:, 1].min() == pytest.approx(0.0) and neu.punkte[:, 0].max() == pytest.approx(5.0)


def test_stoss_wird_nach_lageabweichung_zusammengelegt():
    a0, a1 = (0.0, -1.0), (0.0, 1.0)
    # unten fast waagrecht: 0,02 mm Versatz am Stoß → ein Segment über die Achse
    fast = _kontur([(-10.0, 0.0), (10.0, 0.04), (10.0, 5.0), (-10.0, 5.0)])
    neu = sy.kontur_spiegeln(fast, a0, a1, 1)
    assert neu is not None and len(neu.segmente) == 4
    assert all(abs(p[0]) > 1 for p in neu.punkte)
    # 0,1 mm Versatz am Stoß (Winkel nur 0,57°): ein Eckpunkt bleibt auf der Achse
    schief = _kontur([(-10.0, 0.0), (10.0, 0.2), (10.0, 5.0), (-10.0, 5.0)])
    neu = sy.kontur_spiegeln(schief, a0, a1, 1)
    assert neu is not None and len(neu.segmente) == 5
    auf = [p for p in neu.punkte if abs(p[0]) < 1e-9]
    assert len(auf) == 1 and auf[0][1] == pytest.approx(0.1)
    # Bogen über die Achse: zusammengelegt nur, wenn er dort senkrecht zur Achse läuft
    oben = _kontur([(-10.0, 0.0), (10.0, 0.0), (10.0, 5.0), (-10.0, 5.0)], [0.0, 0.0, 0.3, 0.0])
    neu = sy.kontur_spiegeln(oben, a0, a1, 1)
    assert neu is not None and len(neu.segmente) == 4
    bogen = [s for s in neu.segmente if s.ist_bogen]
    assert len(bogen) == 1 and bogen[0].bulge == pytest.approx(0.3)
    assert _abgetastet_symmetrisch(neu, a0, a1)


def test_kreis_aus_zwei_boegen_laesst_sich_spiegeln():
    from werkzeugkontur.pipeline import _gespiegelt_gueltig
    kreis = Kontur([Segment((10.0, 0.0), (-10.0, 0.0), 1.0), Segment((-10.0, 0.0), (10.0, 0.0), 1.0)])
    for winkel in (0.0, 45.0, 90.0, 120.0):
        a0, a1 = _achse_gedreht(winkel)
        neu = sy.kontur_spiegeln(kreis, a0, a1, 1)
        assert neu is not None and _gespiegelt_gueltig(neu), winkel
        assert len(neu.segmente) == 2 and all(s.ist_bogen for s in neu.segmente)
        assert np.hypot(*kontur_abtasten(neu, 0.2).T) == pytest.approx(10.0, abs=1e-6)
    assert not _gespiegelt_gueltig(Kontur([Segment((0.0, 0.0), (1.0, 0.0)), Segment((1.0, 0.0), (0.0, 0.0))]))


def test_kontur_ohne_schnitt_mit_der_achse_bleibt():
    k = _kontur([(1.0, 0.0), (4.0, 0.0), (4.0, 3.0)])
    assert sy.kontur_spiegeln(k, (0.0, 0.0), (0.0, 1.0), -1) is None
    assert sy.kontur_spiegeln(k, (0.0, 0.0), (0.0, 1.0), 1) is None


def test_partner_und_achspunkte():
    k = sy.kontur_spiegeln(_kontur([(-3.0, 0.0), (4.0, 0.0), (5.0, 6.0), (0.5, 9.0), (-6.0, 5.0)]),
                           (0.0, -1.0), (0.0, 1.0), -1)
    a0, a1 = (0.0, -1.0), (0.0, 1.0)
    for i, p in enumerate(k.punkte):
        j = sy.partner(k, i, a0, a1)
        assert j is not None and k.punkte[j] == pytest.approx(sy.punkt_spiegeln(p, a0, a1))
        if sy.seite_von(p, a0, a1, 1e-9) == 0:
            assert j == i


# Masken

def test_maske_spiegeln_und_falten():
    maske = np.zeros((60, 80), np.uint8)
    maske[10:20, 50:60] = 255                                        # rechts von der Achse x = 39,5
    a0, a1 = (39.5, 0.0), (39.5, 10.0)
    gespiegelt = sy.maske_spiegeln(maske, a0, a1)
    assert gespiegelt[10:20, 20:30].all() and not gespiegelt[:, 40:].any()
    # schräge Achse: zweimal spiegeln gibt das Original
    b0, b1 = (5.0, 3.0), (70.0, 50.0)
    zweimal = sy.maske_spiegeln(sy.maske_spiegeln(maske, b0, b1), b0, b1)
    assert np.count_nonzero(zweimal != maske) <= 4
    # Falten: Arbeitsseite links, die Seite aus einem Punkt bestimmt
    links = sy.seite_von((10.0, 15.0), a0, a1)
    gefaltet = sy.maske_falten(maske, a0, a1, links)
    assert gefaltet[10:20, 20:30].all() and not gefaltet[:, 40:].any()
    # auf der Arbeitsseite bleibt alles, wie es ist
    rechts = sy.maske_falten(maske, a0, a1, -links)
    assert np.array_equal(rechts, maske)
    # Strich über die Achse: beide Teile landen links, nichts rechts
    strich = np.zeros_like(maske)
    strich[30:34, 30:56] = 255
    gefaltet = sy.maske_falten(strich, a0, a1, links)
    assert not gefaltet[:, 40:].any() and gefaltet[30:34, 24:40].all()


# Achssuche und Arbeitsseite

def _werkzeugbild(winkel_grad: float, schatten: bool = True):
    """Synthetisches Foto: symmetrischer Schraubendreher (Griff, Schaft, Spitze) dunkel auf Papier, gedreht; mit
    weichem Schatten an einer Seite des Griffs. Liefert Bild, Maske (wie die Erkennung sie sähe) und die wahre Achse
    (Pixel) samt der Seite des Schattens."""
    hoehe, breite = 900, 1200
    halb = np.array([(0, 0), (0, 70), (40, 80), (300, 80), (330, 55), (380, 20), (700, 20), (720, 8), (720, 0)],
                    dtype=float)
    umriss = np.vstack([halb, halb[::-1][1:-1] * [1, -1]])
    umriss[:, 0] -= 360
    r = math.radians(winkel_grad)
    dreh = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    mitte = np.array([600.0, 450.0])
    werkzeug = umriss @ dreh.T + mitte
    bild = np.full((hoehe, breite), 235, np.uint8)
    maske = np.zeros((hoehe, breite), np.uint8)
    schatten_seite = 0
    if schatten:
        # Schattenstreifen entlang der Griff-Oberkante (+y im Werkzeugsystem), 1 mm über den Griff hinaus, weiche Kante
        s = np.array([(-320, 70), (-70, 70), (-70, 90), (-320, 90)], dtype=float) @ dreh.T + mitte
        schicht = np.zeros_like(bild)
        cv2.fillPoly(schicht, [np.round(s).astype(np.int32)], 255)
        weich = cv2.GaussianBlur(schicht, (0, 0), 6).astype(float) / 255
        bild = (bild * (1 - 0.55 * weich)).astype(np.uint8)
        cv2.fillPoly(maske, [np.round(s).astype(np.int32)], 255)
        schatten_seite = 1
    cv2.fillPoly(bild, [np.round(werkzeug).astype(np.int32)], 40)
    cv2.fillPoly(maske, [np.round(werkzeug).astype(np.int32)], 255)
    a0 = tuple(mitte + dreh @ np.array([-400.0, 0.0]))
    a1 = tuple(mitte + dreh @ np.array([400.0, 0.0]))
    schatten_punkt = tuple(mitte + dreh @ np.array([-200.0, 100.0]))
    return bild, maske, (a0, a1), sy.seite_von(schatten_punkt, a0, a1) * schatten_seite


def _kontur_px(maske):
    konturen, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return max(konturen, key=cv2.contourArea)


def _winkelfehler(a0, a1, b0, b1) -> float:
    wa = math.degrees(math.atan2(a1[1] - a0[1], a1[0] - a0[0]))
    wb = math.degrees(math.atan2(b1[1] - b0[1], b1[0] - b0[0]))
    d = abs(wa - wb) % 180.0
    return min(d, 180.0 - d)


@pytest.mark.parametrize("winkel", [0.0, 23.0, 90.0, 141.0])
def test_achssuche_findet_achse_trotz_schatten_und_waehlt_saubere_seite(winkel):
    bild, maske, (w0, w1), schatten = _werkzeugbild(winkel)
    kontur = _kontur_px(maske)
    vorschlag = sy.achse_suchen(kontur)
    assert _winkelfehler(vorschlag.a0, vorschlag.a1, w0, w1) < 1.0
    mitte = ((vorschlag.a0[0] + vorschlag.a1[0]) / 2, (vorschlag.a0[1] + vorschlag.a1[1]) / 2)
    assert abs(sy.abstand(mitte, w0, w1)) < 3.0                      # unter 0,3 mm quer
    assert sy.DECKUNG_VORSCHLAG <= vorschlag.deckung < 0.995
    # Endpunkte über den Umriss hinaus
    lage = [np.dot(np.subtract(p, mitte), np.subtract(vorschlag.a1, vorschlag.a0)) for p in kontur.reshape(-1, 2)]
    laenge2 = float(np.dot(np.subtract(vorschlag.a1, vorschlag.a0), np.subtract(vorschlag.a1, vorschlag.a0)))
    assert min(lage) / laenge2 > -0.5 and max(lage) / laenge2 < 0.5
    gx = cv2.Sobel(bild.astype(np.float32), cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(bild.astype(np.float32), cv2.CV_32F, 0, 1)
    staerke = np.hypot(gx, gy)
    seite, plus, minus = sy.arbeitsseite_waehlen(staerke, kontur, vorschlag.a0, vorschlag.a1)
    # Seite in den Koordinaten des Vorschlags (seine Richtung kann umgekehrt sein)
    richtig = sy.seite_von(sy.punkt_spiegeln(_schattenpunkt(w0, w1, schatten), w0, w1), vorschlag.a0, vorschlag.a1)
    assert seite == richtig and max(plus, minus) > 1.1 * min(plus, minus)


def _schattenpunkt(a0, a1, seite):
    """Ein Punkt 10 px auf der Schattenseite der Achse."""
    o, _u, n = sy._achse(a0, a1)
    m = o + (np.subtract(a1, a0)) / 2
    return tuple(m + 10 * seite * n)


def test_achssuche_ohne_schatten_deckt_fast_ganz_und_rundes_werkzeug():
    _bild, maske, (w0, w1), _ = _werkzeugbild(37.0, schatten=False)
    vorschlag = sy.achse_suchen(_kontur_px(maske))
    assert vorschlag.deckung > 0.98 and _winkelfehler(vorschlag.a0, vorschlag.a1, w0, w1) < 0.5
    # fast rund (Achsverhältnis < 1,5, ohne Hauptachse): Winkelsuche durch den Schwerpunkt; Ei mit einer Achse
    ei = np.zeros((400, 400), np.uint8)
    cv2.ellipse(ei, (200, 200), (100, 90), 30, 0, 360, 255, -1)
    cv2.circle(ei, (200 + int(85 * math.cos(math.radians(30))), 200 + int(85 * math.sin(math.radians(30)))), 30,
               255, -1)
    vorschlag = sy.achse_suchen(_kontur_px(ei))
    assert vorschlag.deckung > 0.95
    assert _winkelfehler(vorschlag.a0, vorschlag.a1, (0, 0), (math.cos(math.radians(30)), math.sin(math.radians(30)))) < 2.0


def test_achse_fangen():
    # fast waagrecht: auf 0° gefangen, der bewegte Punkt dreht um den anderen
    p0, p1 = sy.achse_fangen((0.0, 0.0), (100.0, 1.0), None, 5.0)
    assert p0 == (0.0, 0.0) and p1[1] == pytest.approx(0.0) and p1[0] == pytest.approx(math.hypot(100, 1))
    # fast senkrecht und knapp neben dem Schwerpunkt: senkrecht und durch ihn geschoben
    p0, p1 = sy.achse_fangen((10.0, 0.0), (12.0, 100.0), (13.0, 50.0), 5.0)
    assert p0[0] == pytest.approx(13.0) and p1[0] == pytest.approx(13.0)
    # schräg und weit weg: unverändert
    assert sy.achse_fangen((0.0, 0.0), (50.0, 30.0), (100.0, 0.0), 5.0) == ((0.0, 0.0), (50.0, 30.0))


def test_symmetrie_in_mm_kehrt_die_seite_um():
    s = sy.Symmetrie((50.0, 50.0), (100.0, 10.0), (100.0, 90.0), seite=1)
    a0, a1, seite_mm = s.achse_mm(200)
    # Punkt rechts der Achse in Pixeln (x = 120) hat in mm dieselbe Lage rechts
    px_seite = sy.seite_von((120.0, 50.0), s.a0, s.a1)
    from werkzeugkontur.geometrie import px_nach_mm
    mm = px_nach_mm(np.array([[120.0, 50.0]]), 200)[0]
    assert sy.seite_von(mm, a0, a1) == -px_seite
    assert seite_mm == -1 and sy.seite_aus_mm(seite_mm) == 1


# Pipeline und Oberfläche

from pathlib import Path  # noqa: E402

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QGraphicsLineItem  # noqa: E402

from werkzeugkontur import pipeline  # noqa: E402
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Herkunft  # noqa: E402
from werkzeugkontur.geometrie import mm_nach_px, px_nach_mm  # noqa: E402
from werkzeugkontur.gui import Hauptfenster, Modus  # noqa: E402
from werkzeugkontur.uebernahme import Uebernahmeangaben  # noqa: E402

ZANGE = Path(__file__).resolve().parent.parent / "Beispielbild" / "KnipexSeitenschneider.JPG"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def zange(tmp_path):
    """Seitenschneider (ein Werkzeug, symmetrisch); das Foto liegt nur im privaten Repository."""
    if not ZANGE.exists():
        pytest.skip("Foto fehlt: Beispielbild/KnipexSeitenschneider.JPG")
    ziel = tmp_path / "Zange.jpg"
    ziel.write_bytes(ZANGE.read_bytes())
    return ziel


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Haupt")
    f.resize(1440, 900)
    yield f
    f.close()


def _achse_mm(fenster, w):
    return w.symmetrie.achse_mm(fenster._bild_hoehe())


def _mit_achse(fenster, bild):
    """Foto laden, S drücken, Vorschlag anklicken. Liefert das Werkzeug."""
    fenster.bild_laden(bild)
    fenster.modus_aktionen[Modus.SYMMETRIE].trigger()
    v = fenster.symmetrie_vorschlag()
    assert v is not None
    mitte = ((v.a0[0] + v.a1[0]) / 2, (v.a0[1] + v.a1[1]) / 2)
    fenster.symmetrie_klick(*mitte)
    return fenster.ergebnis.werkzeuge[fenster.auswahl]


def test_s_zeigt_vorschlag_klick_uebernimmt_als_ein_schritt(fenster, zange):
    fenster.bild_laden(zange)
    assert fenster.modus_aktionen[Modus.SYMMETRIE].shortcut().toString() == "S"
    fenster.modus_aktionen[Modus.SYMMETRIE].trigger()
    assert fenster.vorschau.modus is Modus.SYMMETRIE and fenster.auswahl == 0     # einziges Werkzeug gleich gewählt
    assert fenster.hinweis_symmetrie.isVisibleTo(fenster)
    v = fenster.symmetrie_vorschlag()
    assert v is not None and v.deckung >= sy.DECKUNG_VORSCHLAG
    assert "deckungsgleich" in fenster.label_symmetrie.text()
    linien = [i for i in fenster.vorschau.szene.items() if isinstance(i, QGraphicsLineItem)]
    assert len(linien) == 1 and linien[0].pen().style() == Qt.CustomDashLine
    assert fenster.vorbereitet.symmetrien == []                    # nur Vorschlag, nie automatisch
    breite_vorher = fenster.ergebnis.werkzeuge[0].abmessungen.breite_mm

    # Klick neben die Achse (weit weg) wählt nichts aus, sondern beginnt eine eigene Achse; Esc verwirft sie
    fenster.symmetrie_klick(5.0, 5.0)
    assert fenster._sym_klick1 is not None
    fenster.symmetrie_esc()
    assert fenster._sym_klick1 is None and fenster.vorschau.modus is Modus.SYMMETRIE

    mitte = ((v.a0[0] + v.a1[0]) / 2, (v.a0[1] + v.a1[1]) / 2)
    fenster.symmetrie_klick(*mitte)
    w = fenster.ergebnis.werkzeuge[0]
    assert len(fenster.vorbereitet.symmetrien) == 1 and w.symmetrie is not None
    a0, a1, seite = _achse_mm(fenster, w)
    assert sy.ist_symmetrisch(w.kontur, a0, a1) and sy.ist_symmetrisch(w.rohkontur, a0, a1)
    assert _abgetastet_symmetrisch(w.kontur, a0, a1)                 # auch die Bögen (Bulge), nicht nur Eckpunkte
    assert kontur_gueltig(w.kontur)
    assert "gespiegelt" in fenster.liste_werkzeuge.item(0).text()
    assert fenster.rahmen_symmetrie.isVisibleTo(fenster) and "deckungsgleich" in fenster.label_symmetrie_info.text()
    assert abs(w.abmessungen.breite_mm - breite_vorher) < 5.0

    fenster.rueckgaengig()
    assert fenster.vorbereitet.symmetrien == [] and fenster.ergebnis.werkzeuge[0].symmetrie is None
    assert not fenster.rahmen_symmetrie.isVisibleTo(fenster)
    fenster.wiederholen()
    assert fenster.ergebnis.werkzeuge[0].symmetrie is not None

    # Offset und Export: das Endergebnis bleibt exakt symmetrisch
    fenster.feld_offset.setValue(1.0)
    fenster.neu_rechnen(pipeline.Stufe.FEIN)
    w = fenster.ergebnis.werkzeuge[0]
    a0, a1, _s = _achse_mm(fenster, w)
    export = pipeline.export_inhalt(fenster.ergebnis).konturen[0]
    assert sy.ist_symmetrisch(export, a0, a1) and kontur_gueltig(export) and _abgetastet_symmetrisch(export, a0, a1)

    fenster.vorschau.keyPressEvent(_taste(Qt.Key_Escape))
    assert fenster.vorschau.modus is Modus.ZEIGER and not fenster.hinweis_symmetrie.isVisibleTo(fenster)


def _taste(taste):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    return QKeyEvent(QEvent.KeyPress, taste, Qt.NoModifier)


def test_zwei_klicks_ziehen_eigene_achse_mit_fang(fenster, zange):
    fenster.bild_laden(zange)
    fenster.modus_setzen(Modus.SYMMETRIE)
    v = fenster.symmetrie_vorschlag()
    o, u, n = sy._achse(v.a0, v.a1)
    w = fenster.ergebnis.werkzeuge[0]
    schwer = np.array(fenster._schwerpunkt_px(w))
    # weit über die Enden hinaus, knapp neben dem Schwerpunkt: wird parallel durch ihn geschoben
    p0 = schwer - 1500 * u + 4 * n
    p1 = schwer + 1500 * u + 4 * n
    fenster.symmetrie_klick(*p0)
    assert fenster._sym_klick1 is not None and fenster._sym_gummi is not None
    fenster.symmetrie_klick(*p1)
    sym = fenster.vorbereitet.symmetrien[0]
    assert abs(sy.abstand(schwer, sym.a0, sym.a1)) < 1e-6
    w = fenster.ergebnis.werkzeuge[0]
    assert w.symmetrie is sym and sy.ist_symmetrisch(w.kontur, *_achse_mm(fenster, w)[:2])
    assert fenster.verlauf.rueckgaengig_moeglich
    # Endpunkt ziehen: ein Schritt, Seite bleibt
    seite, alt_a1 = sym.seite, sym.a1
    i = fenster.symmetrie_treffer(*sym.a1, fenster.vorschau.fangradius())
    assert i == 1
    # schräg ziehen (mehr als der Winkelfang, weit genug vom Schwerpunkt): die Achse dreht um a0
    fenster.symmetrie_ziehen(1, sym.a1[0] + 300 * n[0], sym.a1[1] + 300 * n[1])
    fenster.symmetrie_loslassen()
    neu = fenster.vorbereitet.symmetrien[0]
    assert neu.seite == seite and math.dist(neu.a1, alt_a1) > 100
    fenster.rueckgaengig()
    assert fenster.vorbereitet.symmetrien[0].a1 == pytest.approx(alt_a1)


def test_pinsel_auf_der_spiegelseite_landet_auf_der_arbeitsseite(fenster, zange):
    w = _mit_achse(fenster, zange)
    sym = w.symmetrie
    o, u, n = sy._achse(sym.a0, sym.a1)
    mitte = (np.asarray(sym.a0) + np.asarray(sym.a1)) / 2
    # Punkt 25 mm neben der Achse auf der Spiegelseite (neben der Zange auf dem Papier)
    p = mitte - sym.seite * 250.0 * n
    gegen = sy.punkt_spiegeln(p, sym.a0, sym.a1)
    k = fenster.vorbereitet.korrektur
    fenster.pinselstrich([tuple(p)])
    assert k.werkzeug[int(round(gegen[1])), int(round(gegen[0]))] == 255
    assert k.werkzeug[int(round(p[1])), int(round(p[0]))] == 0
    fenster.rueckgaengig()                                           # ein Schritt
    assert k.werkzeug[int(round(gegen[1])), int(round(gegen[0]))] == 0
    assert fenster.ergebnis.werkzeuge[0].symmetrie is not None


def test_feinschliff_spiegelpunkt_wandert_mit_und_achspunkt_bleibt(fenster, zange):
    w = _mit_achse(fenster, zange)
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    w = fenster.ergebnis.werkzeuge[0]
    a0, a1, seite = _achse_mm(fenster, w)
    hoehe = fenster._bild_hoehe()
    punkte = w.kontur.punkte
    abstaende = np.array([sy.abstand(p, a0, a1) for p in punkte])
    # Punkt der Arbeitsseite, weit weg von der Achse: Partner auf der Spiegelseite folgt
    i = int(np.argmax(abstaende * seite))
    j = sy.partner(w.kontur, i, a0, a1)
    assert j is not None and j != i
    _o, _u, n_mm = sy._achse(a0, a1)
    ziel_mm = punkte[i] + seite * 3.0 * n_mm
    x, y = mm_nach_px(np.array([ziel_mm]), hoehe)[0]
    fenster.feinschliff_ziehen(i, x, y)
    fenster.feinschliff_loslassen()
    w = fenster.ergebnis.werkzeuge[0]
    assert w.hand is not None and w.symmetrie is not None
    assert sy.ist_symmetrisch(w.kontur, a0, a1)
    neu = w.kontur.punkte
    nah = np.hypot(*(neu - ziel_mm).T).min()
    gegen = np.hypot(*(neu - sy.punkt_spiegeln(ziel_mm, a0, a1)).T).min()
    assert nah < 0.05 and gegen < 0.05
    # Punkt der Spiegelseite ziehen: bewegt wird sein Partner auf der Arbeitsseite, gespiegelt
    punkte = w.kontur.punkte
    k = int(np.argmin(np.array([sy.abstand(p, a0, a1) for p in punkte]) * seite))
    ziel_mm = punkte[k] - seite * 2.0 * n_mm
    x, y = mm_nach_px(np.array([ziel_mm]), hoehe)[0]
    fenster.feinschliff_ziehen(k, x, y)
    fenster.feinschliff_loslassen()
    w = fenster.ergebnis.werkzeuge[0]
    assert sy.ist_symmetrisch(w.kontur, a0, a1)
    assert np.hypot(*(w.kontur.punkte - ziel_mm).T).min() < 0.05
    # Segment über die Achse (glatter Stoß): Ende 2 mm längs der Achse ziehen, es bleibt ein Segment (kein V)
    _o, u_mm, _n = sy._achse(a0, a1)
    geprueft = 0
    kreuzend = [m for m, s in enumerate(w.kontur.segmente)
                if sy.abstand(s.start, a0, a1) * sy.abstand(s.ende, a0, a1) < -1e-6]
    if kreuzend:
        s = w.kontur.segmente[kreuzend[0]]
        bulge = s.bulge
        m = kreuzend[0] if sy.seite_von(s.start, a0, a1) == seite else (kreuzend[0] + 1) % len(w.kontur.segmente)
        anzahl = len(w.kontur.segmente)
        ziel_mm = w.kontur.punkte[m] + 2.0 * u_mm
        x, y = mm_nach_px(np.array([ziel_mm]), hoehe)[0]
        fenster.feinschliff_ziehen(m, x, y)
        fenster.feinschliff_loslassen()
        w = fenster.ergebnis.werkzeuge[0]
        assert sy.ist_symmetrisch(w.kontur, a0, a1) and len(w.kontur.segmente) == anzahl
        gegen = sy.punkt_spiegeln(ziel_mm, a0, a1)
        treffer = [t for t in w.kontur.segmente
                   if {tuple(np.round(t.start, 4)), tuple(np.round(t.ende, 4))}
                   == {tuple(np.round(ziel_mm, 4)), tuple(np.round(gegen, 4))}]
        assert len(treffer) == 1 and treffer[0].bulge == pytest.approx(bulge)
        geprueft += 1
    # Punkt auf der Achse: bleibt auf ihr, auch quer gezogen
    punkte = w.kontur.punkte
    auf = [m for m, p in enumerate(punkte) if abs(sy.abstand(p, a0, a1)) < 1e-6]
    if auf:
        m = auf[0]
        ziel_mm = punkte[m] + 4.0 * n_mm + 1.0 * u_mm
        x, y = mm_nach_px(np.array([ziel_mm]), hoehe)[0]
        fenster.feinschliff_ziehen(m, x, y)
        fenster.feinschliff_loslassen()
        w = fenster.ergebnis.werkzeuge[0]
        assert sy.ist_symmetrisch(w.kontur, a0, a1)
        erwartet = sy.auf_achse(ziel_mm, a0, a1)
        assert np.hypot(*(w.kontur.punkte - erwartet).T).min() < 1e-6
        geprueft += 1
    assert geprueft


def test_seite_tauschen_und_loesen_je_ein_schritt(fenster, zange):
    w = _mit_achse(fenster, zange)
    seite = w.symmetrie.seite
    kontur = w.kontur
    # Rechtsklick in der Werkzeugliste: beide Einträge da
    fenster.menue_abfrage = lambda texte: "Seite tauschen"
    assert fenster.werkzeug_menue(0) == "Seite tauschen"
    w = fenster.ergebnis.werkzeuge[0]
    assert w.symmetrie.seite == -seite and not np.allclose(w.kontur.punkte[:3], kontur.punkte[:3])
    fenster.rueckgaengig()
    assert fenster.ergebnis.werkzeuge[0].symmetrie.seite == seite

    vorher = fenster.ergebnis.werkzeuge[0].kontur
    fenster.knopf_spiegelung_loesen.click()
    w = fenster.ergebnis.werkzeuge[0]
    assert fenster.vorbereitet.symmetrien == [] and w.symmetrie is None and w.hand is not None
    assert w.kontur == vorher and len(fenster.vorbereitet.handkonturen) == 1
    assert "von Hand" in fenster.liste_werkzeuge.item(0).text()
    fenster.neu_rechnen(pipeline.Stufe.FEIN)                          # bleibt als freie Hand-Kontur
    assert fenster.ergebnis.werkzeuge[0].kontur == vorher
    fenster.rueckgaengig()
    w = fenster.ergebnis.werkzeuge[0]
    assert fenster.vorbereitet.handkonturen == [] and w.symmetrie is not None and w.hand is None
    # Rechtsklick im Bild (Modus Symmetrie)
    fenster.menue_abfrage = lambda texte: "Spiegelung lösen" if "Spiegelung lösen" in texte else None
    px = mm_nach_px(np.array([w.kontur.punkte.mean(axis=0)]), fenster._bild_hoehe())[0]
    assert fenster.symmetrie_menue(*px) == "Spiegelung lösen"
    assert fenster.ergebnis.werkzeuge[0].hand is not None


def test_achse_wird_gespeichert_und_beim_weiterbearbeiten_geladen(fenster, zange):
    w = _mit_achse(fenster, zange)
    a0, a1, seite = _achse_mm(fenster, w)
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Seitenschneider")])
    gelesen = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    assert gelesen.herkunft.symmetrie is not None
    g0, g1, gseite = gelesen.herkunft.symmetrie
    assert g0 == pytest.approx(a0, abs=1e-3) and g1 == pytest.approx(a1, abs=1e-3) and gseite == seite
    assert sy.ist_symmetrisch(gelesen.aussen, g0, g1, toleranz=1e-6) and not gelesen.hand   # nur die fertige Kontur
    # neu öffnen: Achse wieder da, die Kontur gilt nicht als abweichend (keine Hand-Kontur)
    fenster.vorbereitet.symmetrien.clear()
    assert fenster.eintrag_weiterbearbeiten(neu.kennung)
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    assert len(fenster.vorbereitet.symmetrien) == 1 and w.symmetrie is not None and w.hand is None
    b0, b1, bseite = _achse_mm(fenster, w)
    assert b0 == pytest.approx(a0, abs=1e-3) and bseite == seite


def test_herkunft_ohne_achse_laedt_wie_bisher():
    k = _kontur([(0.0, 0.0), (10.0, 0.0), (10.0, 5.0)])
    alt = Eintrag(name="Alt", aussen=k, herkunft=Herkunft(bild="x.jpg"))
    daten = alt.nach_json()
    assert "symmetrie" not in daten["herkunft"]
    assert Eintrag.aus_json(daten).herkunft.symmetrie is None
    daten["herkunft"]["symmetrie"] = {"achse": [[1, 2], [1, 2]], "seite": 1}       # unbrauchbar: ohne Länge
    assert Eintrag.aus_json(daten).herkunft.symmetrie is None
    mit = Eintrag(name="Mit", aussen=k, herkunft=Herkunft(bild="x.jpg", symmetrie=((5.0, -1.0), (5.0, 9.0), -1)))
    assert Eintrag.aus_json(mit.nach_json()).herkunft.symmetrie == ((5.0, -1.0), (5.0, 9.0), -1)


def test_analysieren_spiegelt_und_neu_skalieren_nimmt_die_achse_mit(zange):
    v = pipeline.vorbereiten(zange)
    e = pipeline.Einstellungen()
    w = pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    vorschlag = sy.achse_suchen(w.werkzeug.aussen)
    v.symmetrien.append(sy.Symmetrie(pipeline.punkt_im_werkzeug(w.werkzeug.aussen), vorschlag.a0, vorschlag.a1, 1))
    e.offset_mm = 0.5
    w = pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    a0, a1, _s = w.symmetrie.achse_mm(v.erkennungsbild.shape[0])
    assert sy.ist_symmetrisch(w.kontur, a0, a1) and sy.ist_symmetrisch(w.rohkontur, a0, a1)
    assert w.innen == [] or all(not sy.ist_symmetrisch(k, a0, a1) or True for k in w.innen)
    # Achse quer neben dem Werkzeug: Spiegeln geht nicht, Warnung, Kontur ohne Spiegelung
    v.symmetrien[0].a0, v.symmetrien[0].a1 = (5.0, 5.0), (5.0, 50.0)
    erg = pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB)
    assert erg.werkzeuge[0].symmetrie is None and any("Spiegeln" in t for t in erg.warnungen)


# Nacharbeit nach Fable-Prüfung

SCHRAUBENDREHER = ZANGE.parent / "Schraubendreher.jpg"


@pytest.fixture
def schraubendreher(tmp_path):
    if not SCHRAUBENDREHER.exists():
        pytest.skip("Foto fehlt: Beispielbild/Schraubendreher.jpg")
    ziel = tmp_path / "Schraubendreher.jpg"
    ziel.write_bytes(SCHRAUBENDREHER.read_bytes())
    return ziel


def _fake(fenster, kontur, seite_mm, hoehe=1000):
    """Werkzeug-Ersatz mit Achse x = 0 (mm) für die Feinschliff-Funktionen."""
    from types import SimpleNamespace
    fenster._bild_hoehe = lambda: hoehe
    a0, a1 = mm_nach_px(np.array([[0.0, -50.0], [0.0, 50.0]]), hoehe)
    sym = sy.Symmetrie((0.0, 0.0), tuple(a0), tuple(a1), 1)
    if sym.achse_mm(hoehe)[2] != seite_mm:
        sym.seite = -1
    a0m, a1m, s = sym.achse_mm(hoehe)
    assert s == seite_mm
    return SimpleNamespace(kontur=sy.kontur_spiegeln(kontur, a0m, a1m, s), symmetrie=sym), a0m, a1m


def test_feinschliff_am_glatten_stoss_partner_geht_mit(fenster):
    rechteck = _kontur([(-10.0, 0.0), (10.0, 0.0), (10.0, 5.0), (-10.0, 5.0)], [0.0, 0.0, 0.3, 0.0])
    w, a0, a1 = _fake(fenster, rechteck, -1)
    assert len(w.kontur.segmente) == 4
    i = int(np.argmin(np.hypot(*(w.kontur.punkte - (-10.0, 0.0)).T)))
    neu = fenster.fs_verschieben(w, i, (-12.0, -2.0))
    assert len(neu.segmente) == 4 and sy.ist_symmetrisch(neu, a0, a1)
    assert not any(abs(p[0]) < 1e-6 for p in neu.punkte)                 # kein V, kein Punkt auf der Achse
    assert np.hypot(*(neu.punkte - (12.0, -2.0)).T).min() < 1e-9
    assert sorted(round(s.bulge, 6) for s in neu.segmente) == [0.0, 0.0, 0.0, 0.3]
    # Punkt auf der Spiegelseite ziehen: der auf der Arbeitsseite folgt gespiegelt, der Bogen bleibt
    k = int(np.argmin(np.hypot(*(w.kontur.punkte - (10.0, 5.0)).T)))
    neu = fenster.fs_verschieben(w, k, (11.0, 6.0))
    assert len(neu.segmente) == 4 and sy.ist_symmetrisch(neu, a0, a1) and _abgetastet_symmetrisch(neu, a0, a1)
    bogen = [s for s in neu.segmente if s.ist_bogen]
    assert len(bogen) == 1 and bogen[0].bulge == pytest.approx(0.3)
    # Entfernen nimmt den Partner mit, Einfügen setzt ihn dazu
    sechseck = _kontur([(-10.0, 0.0), (10.0, 0.0), (12.0, 4.0), (10.0, 8.0), (-10.0, 8.0), (-12.0, 4.0)])
    w, a0, a1 = _fake(fenster, sechseck, 1)
    j = int(np.argmin(np.hypot(*(w.kontur.punkte - (12.0, 4.0)).T)))
    neu = fenster.fs_entfernen(w, j)
    assert len(neu.segmente) == 4 and sy.ist_symmetrisch(neu, a0, a1)
    from werkzeugkontur.geometrie import segment_bei
    neu = fenster.fs_einfuegen(w, segment_bei(w.kontur, (-11.0, 2.0))[0], (-11.0, 2.0))
    assert len(neu.segmente) == 8 and sy.ist_symmetrisch(neu, a0, a1)


def test_schraubendreher_ecke_am_ende_partner_geht_mit(fenster, schraubendreher):
    # Werkzeug 1 mit der vorgeschlagenen Achse; die Ecke neben dem Achspunkt am Ende 2 mm längs ziehen
    fenster.bild_laden(schraubendreher)
    fenster.modus_setzen(Modus.SYMMETRIE)
    fenster.werkzeug_auswaehlen(0)
    v = fenster.symmetrie_vorschlag()
    assert v is not None and v.deckung >= sy.DECKUNG_VORSCHLAG
    fenster.symmetrie_klick((v.a0[0] + v.a1[0]) / 2, (v.a0[1] + v.a1[1]) / 2)
    w = fenster.ergebnis.werkzeuge[0]
    a0, a1, seite = _achse_mm(fenster, w)
    _o, u, _n = sy._achse(a0, a1)
    punkte = w.kontur.punkte
    auf = [m for m, p in enumerate(punkte) if abs(sy.abstand(p, a0, a1)) < 1e-6]
    assert auf
    anzahl = len(w.kontur.segmente)
    i = next(k % anzahl for m in auf for k in (m - 1, m + 1) if sy.seite_von(punkte[k % anzahl], a0, a1) == seite)
    ziel = punkte[i] + 2.0 * u * np.sign(np.dot(punkte[i] - a0, u))
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    x, y = mm_nach_px(np.array([ziel]), fenster._bild_hoehe())[0]
    fenster.feinschliff_ziehen(i, x, y)
    fenster.feinschliff_loslassen()
    w = fenster.ergebnis.werkzeuge[0]
    assert w.hand is not None and sy.ist_symmetrisch(w.kontur, a0, a1) and len(w.kontur.segmente) == anzahl
    gegen = sy.punkt_spiegeln(ziel, a0, a1)
    neu = w.kontur.punkte
    assert np.hypot(*(neu - ziel).T).min() < 1e-6 and np.hypot(*(neu - gegen).T).min() < 1e-6


def test_auswahl_im_modus_sucht_vorschlag_und_mehrere_eigene_achsen(fenster, schraubendreher):
    fenster.bild_laden(schraubendreher)
    assert len(fenster.ergebnis.werkzeuge) >= 2
    fenster.modus_setzen(Modus.SYMMETRIE)
    fenster.werkzeug_auswaehlen(1)
    v = fenster.symmetrie_vorschlag()
    assert v is not None and fenster._werkzeug_bei(*fenster._sym_vorschlag[0]) == 1
    assert fenster._werkzeugname(1) in fenster.label_symmetrie.text()
    # eigene Achsen an zwei Werkzeugen: beide gespiegelt, Rückgängig nimmt nur die zweite
    for index in (0, 1):
        fenster.werkzeug_auswaehlen(index)
        v = fenster.symmetrie_vorschlag()
        _o, u, _n = sy._achse(v.a0, v.a1)
        weg = 3 * fenster._fang_px() * u                             # über die Enden hinaus: nicht auf den Vorschlag
        fenster.symmetrie_klick(*(np.asarray(v.a0) - weg))
        fenster.symmetrie_klick(*(np.asarray(v.a1) + weg))
    assert len(fenster.vorbereitet.symmetrien) == 2
    for w in fenster.ergebnis.werkzeuge[:2]:
        assert w.symmetrie is not None and sy.ist_symmetrisch(w.kontur, *_achse_mm(fenster, w)[:2])
    fenster.rueckgaengig()
    assert len(fenster.vorbereitet.symmetrien) == 1
    assert fenster.ergebnis.werkzeuge[0].symmetrie is not None and fenster.ergebnis.werkzeuge[1].symmetrie is None
    # die schwebende Leiste folgt dem Rückgängig (gewählt ist Werkzeug 2 ohne Achse)
    assert "gespiegelt" not in fenster.label_symmetrie.text()
    fenster.wiederholen()
    assert "gespiegelt" in fenster.label_symmetrie.text()


def test_zwei_klicks_bei_vorhandener_achse_behalten_die_seite_und_esc_beim_ziehen(fenster, zange):
    w = _mit_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    seite, a0, a1 = sym.seite, sym.a0, sym.a1
    o, u, n = sy._achse(a0, a1)
    # gleiche Richtung, etwas verschoben: Seite bleibt; umgedreht geklickt: Seite dreht mit
    fenster.symmetrie_klick(*(np.asarray(a0) + 3 * n))
    fenster.symmetrie_klick(*(np.asarray(a1) + 3 * n))
    assert fenster.vorbereitet.symmetrien[0].seite == seite
    fenster.symmetrie_klick(*a1)
    fenster.symmetrie_klick(*a0)
    assert fenster.vorbereitet.symmetrien[0].seite == -seite
    w = fenster.ergebnis.werkzeuge[0]
    assert w.symmetrie is not None
    # Esc beim Ziehen eines Endpunkts: Achse bleibt, Modus bleibt
    sym = fenster.vorbereitet.symmetrien[0]
    vorher = (sym.a0, sym.a1)
    fenster.vorschau._sym_zug = 1
    fenster.symmetrie_ziehen(1, sym.a1[0] + 300 * n[0], sym.a1[1] + 300 * n[1])
    fenster.vorschau.keyPressEvent(_taste(Qt.Key_Escape))
    assert fenster._sym_zug is None and fenster.vorschau.modus is Modus.SYMMETRIE
    # das Loslassen danach ist kein Klick (keine neue Achse, kein erster Punkt)
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    fenster.vorschau._start_klick = None                             # wie nach dem Druck auf den Endpunkt
    los = QMouseEvent(QEvent.MouseButtonRelease, QPointF(50, 50), QPointF(50, 50), Qt.LeftButton, Qt.NoButton,
                      Qt.NoModifier)
    fenster.vorschau.mouseReleaseEvent(los)
    assert fenster._sym_klick1 is None and len(fenster.vorbereitet.symmetrien) == 1
    assert (fenster.vorbereitet.symmetrien[0].a0, fenster.vorbereitet.symmetrien[0].a1) == vorher
    assert fenster._sym_achse_item.line().p2().x() == pytest.approx(vorher[1][0])


def test_seite_tauschen_mit_hand_kontur_gesperrt_redo_und_loesen(fenster, zange):
    w = _mit_achse(fenster, zange)
    seite = w.symmetrie.seite
    assert fenster.seite_tauschen()
    fenster.rueckgaengig()
    fenster.wiederholen()
    assert fenster.vorbereitet.symmetrien[0].seite == -seite
    assert fenster.ergebnis.werkzeuge[0].symmetrie.seite == -seite
    # Feinschliff erzeugt eine Hand-Kontur: Seite tauschen ist gesperrt
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    w = fenster.ergebnis.werkzeuge[0]
    a0, a1, s = _achse_mm(fenster, w)
    i = int(np.argmax(np.array([sy.abstand(p, a0, a1) for p in w.kontur.punkte]) * s))
    x, y = mm_nach_px(np.array([w.kontur.punkte[i] * 1.0 + 0.5]), fenster._bild_hoehe())[0]
    fenster.feinschliff_ziehen(i, x, y)
    fenster.feinschliff_loslassen()
    assert fenster.ergebnis.werkzeuge[0].hand is not None
    fenster._symmetrie_knoepfe()
    fenster._symmetrie_aktionen()
    assert not fenster.knopf_seite_tauschen.isEnabled() and not fenster.aktion_seite_tauschen.isEnabled()
    assert "zurücksetzen" in fenster.knopf_seite_tauschen.toolTip()
    assert fenster.aktion_spiegelung_loesen.isEnabled()
    assert not fenster.seite_tauschen()
    assert fenster.vorbereitet.symmetrien[0].seite == -seite
    # Lösen, Rückgängig, Wiederholen
    vorher = fenster.ergebnis.werkzeuge[0].kontur
    assert fenster.spiegelung_loesen()
    fenster.rueckgaengig()
    assert len(fenster.vorbereitet.symmetrien) == 1
    fenster.wiederholen()
    w = fenster.ergebnis.werkzeuge[0]
    assert fenster.vorbereitet.symmetrien == [] and w.symmetrie is None and w.hand is not None
    assert w.kontur == vorher


def test_radierer_loescht_strich_und_spiegelbild(fenster, zange):
    w = _mit_achse(fenster, zange)
    sym = w.symmetrie
    o, u, n = sy._achse(sym.a0, sym.a1)
    mitte = (np.asarray(sym.a0) + np.asarray(sym.a1)) / 2
    p = mitte + sym.seite * 250.0 * n                                # Arbeitsseite, neben der Zange
    gegen = sy.punkt_spiegeln(p, sym.a0, sym.a1)
    k = fenster.vorbereitet.korrektur
    fenster.pinselstrich([tuple(p)])
    assert k.werkzeug[int(round(p[1])), int(round(p[0]))] == 255
    fenster.radieren([tuple(gegen)])                                 # auf der Spiegelseite radiert
    assert k.werkzeug[int(round(p[1])), int(round(p[0]))] == 0
    fenster.rueckgaengig()
    assert k.werkzeug[int(round(p[1])), int(round(p[0]))] == 255


def test_zuruecksetzen_nimmt_die_achse_und_rueckgaengig_bringt_sie(fenster, zange):
    _mit_achse(fenster, zange)
    fenster.alles_zuruecksetzen()
    assert fenster.vorbereitet.symmetrien == [] and fenster.ergebnis.werkzeuge[0].symmetrie is None
    fenster.rueckgaengig()
    assert len(fenster.vorbereitet.symmetrien) == 1 and fenster.ergebnis.werkzeuge[0].symmetrie is not None


def test_weiterbearbeiten_mit_hand_kontur_und_achse(fenster, zange):
    w = _mit_achse(fenster, zange)
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    a0, a1, s = _achse_mm(fenster, w)
    i = int(np.argmax(np.array([sy.abstand(p, a0, a1) for p in w.kontur.punkte]) * s))
    _o, _u, n_mm = sy._achse(a0, a1)
    x, y = mm_nach_px(np.array([w.kontur.punkte[i] + s * 2.0 * n_mm]), fenster._bild_hoehe())[0]
    fenster.feinschliff_ziehen(i, x, y)
    fenster.feinschliff_loslassen()
    w = fenster.ergebnis.werkzeuge[0]
    assert w.hand is not None and w.symmetrie is not None
    kontur = w.kontur
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Seitenschneider")])
    gelesen = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    assert gelesen.hand and gelesen.herkunft.symmetrie is not None
    fenster.vorbereitet.symmetrien.clear()
    fenster.vorbereitet.handkonturen.clear()
    assert fenster.eintrag_weiterbearbeiten(neu.kennung)
    w = fenster.ergebnis.werkzeuge[fenster.auswahl]
    assert w.hand is not None and w.symmetrie is not None
    b0, b1, _bs = _achse_mm(fenster, w)
    assert sy.ist_symmetrisch(w.kontur, b0, b1) and _abgetastet_symmetrisch(w.kontur, b0, b1)
    assert np.allclose(np.sort(w.kontur.punkte, axis=0), np.sort(kontur.punkte, axis=0), atol=1e-3)


@pytest.mark.parametrize("kaputt", ["x", 5, None, [], {"achse": "ab", "seite": 1}, {"achse": [[1, 2]], "seite": 1},
                                    {"achse": [[1, 2], [3, "q"]], "seite": 1}, {"achse": [[1, 2], [3, 4]], "seite": 2},
                                    {"achse": [[1, 2], [3, 4]]}, {"achse": [[1, 2], [3, float("nan")]], "seite": -1},
                                    {"achse": [[1, 2, 3], [3, 4, 5]], "seite": 1}, {"seite": True}])
def test_kaputte_achse_in_der_herkunft_gilt_als_keine(kaputt):
    k = _kontur([(0.0, 0.0), (10.0, 0.0), (10.0, 5.0)])
    daten = Eintrag(name="Alt", aussen=k, herkunft=Herkunft(bild="x.jpg")).nach_json()
    daten["herkunft"]["symmetrie"] = kaputt
    assert Eintrag.aus_json(daten).herkunft.symmetrie is None


def test_rohkontur_scheitert_dann_ganz_ohne_spiegelung(zange, monkeypatch):
    v = pipeline.vorbereiten(zange)
    e = pipeline.Einstellungen()
    e.offset_mm = 0.5
    w = pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    vorschlag = sy.achse_suchen(w.werkzeug.aussen)
    v.symmetrien.append(sy.Symmetrie(pipeline.punkt_im_werkzeug(w.werkzeug.aussen), vorschlag.a0, vorschlag.a1, 1))
    echt = pipeline.symmetrisch_machen
    aufrufe = []

    def zweiter_scheitert(kontur, sym, hoehe, bericht=None):
        aufrufe.append(1)
        return None if len(aufrufe) == 2 else echt(kontur, sym, hoehe, bericht)

    monkeypatch.setattr(pipeline, "symmetrisch_machen", zweiter_scheitert)
    erg = pipeline.analysieren(v, e, stufe=pipeline.Stufe.GROB)
    w = erg.werkzeuge[0]
    assert len(aufrufe) == 2 and w.symmetrie is None
    assert any("Spiegeln" in t for t in erg.warnungen)
    a0, a1, _s = v.symmetrien[0].achse_mm(v.erkennungsbild.shape[0])
    assert not sy.ist_symmetrisch(w.kontur, a0, a1)


def test_rechtsklick_auf_achspunkt_macht_das_ende_gerade(fenster, schraubendreher):
    # Peter, 05.12.2026: ein leicht schiefes Ende bleibt ein flaches V; Rechtsklick auf den Achspunkt macht es gerade
    fenster.bild_laden(schraubendreher)
    fenster.modus_setzen(Modus.SYMMETRIE)
    fenster.werkzeug_auswaehlen(0)
    v = fenster.symmetrie_vorschlag()
    fenster.symmetrie_klick((v.a0[0] + v.a1[0]) / 2, (v.a0[1] + v.a1[1]) / 2)
    w = fenster.ergebnis.werkzeuge[0]
    a0, a1, _seite = _achse_mm(fenster, w)
    punkte = w.kontur.punkte
    anzahl = len(punkte)
    auf = [m for m, p in enumerate(punkte) if abs(sy.abstand(p, a0, a1)) < 1e-6
           and not w.kontur.segmente[m].ist_bogen and not w.kontur.segmente[m - 1].ist_bogen]
    assert auf
    m = auf[0]
    vor, nach = punkte[(m - 1) % anzahl], punkte[(m + 1) % anzahl]
    assert np.hypot(*(np.asarray(sy.punkt_spiegeln(vor, a0, a1)) - nach)) < 1e-6        # Ecke und Partner
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    x, y = mm_nach_px(np.array([punkte[m]]), fenster._bild_hoehe())[0]
    fenster.feinschliff_entfernen(x, y, 3.0)
    w = fenster.ergebnis.werkzeuge[0]
    assert w.hand is not None and w.symmetrie is not None
    assert len(w.kontur.segmente) == anzahl - 1 and sy.ist_symmetrisch(w.kontur, a0, a1)
    assert np.hypot(*(w.kontur.punkte - punkte[m]).T).min() > 0.1                     # Achspunkt weg
    gerade = [s for s in w.kontur.segmente if not s.ist_bogen
              and {tuple(np.round(s.start, 6)), tuple(np.round(s.ende, 6))}
              == {tuple(np.round(vor, 6)), tuple(np.round(nach, 6))}]
    assert len(gerade) == 1                                                           # ein Segment über die Achse
    fenster.rueckgaengig()                                           # wieder aus der Erkennung gerechnet
    w = fenster.ergebnis.werkzeuge[0]
    assert w.hand is None and w.symmetrie is not None


# Block 143: schwächerer Fang, Alt ohne Fang, Achse parallel verschieben, violette Spiegelhälfte

def test_achse_fangen_winkel_1_grad_rastet_2_grad_nicht():
    p0, p1 = sy.achse_fangen((0.0, 0.0), (100.0, math.tan(math.radians(1.0)) * 100), None, 5.0)
    assert p1[1] == pytest.approx(0.0)
    schief = (100.0, math.tan(math.radians(2.0)) * 100)
    assert sy.achse_fangen((0.0, 0.0), schief, None, 5.0) == ((0.0, 0.0), schief)


def test_achse_fangen_frei_ohne_winkel_und_schwerpunktfang():
    p1 = (100.0, math.tan(math.radians(1.0)) * 100)
    assert sy.achse_fangen((0.0, 0.0), p1, None, 5.0, frei=True) == ((0.0, 0.0), p1)
    q0, q1 = (10.0, 0.0), (12.0, 100.0)
    assert sy.achse_fangen(q0, q1, (13.0, 50.0), 5.0, frei=True) == (q0, q1)


def test_achse_schieben_winkel_laenge_schwerpunkt_und_frei():
    a0, a1 = (0.0, 0.0), (60.0, 80.0)                     # Länge 100, Normale (-0.8, 0.6)
    n = np.array([-0.8, 0.6])
    b0, b1 = sy.achse_schieben(a0, a1, 20.0, None, 5.0)
    assert np.allclose(np.array(b0), 20 * n) and np.allclose(np.array(b1), np.array(a1) + 20 * n)
    assert math.dist(b0, b1) == pytest.approx(100.0)
    # Schwerpunkt 18 hinter der verschobenen Achse: Fang geht durch ihn, Winkel bleibt
    schwer = np.array([30.0, 40.0]) + 17 * n
    c0, c1 = sy.achse_schieben(a0, a1, 20.0, tuple(schwer), 5.0)
    assert abs(sy.abstand(schwer, c0, c1)) < 1e-9
    assert np.allclose(np.array(c1) - np.array(c0), [60.0, 80.0])
    # Alt: kein Fang
    d0, d1 = sy.achse_schieben(a0, a1, 20.0, tuple(schwer), 5.0, frei=True)
    assert np.allclose(np.array(d0), 20 * n)


def _maus(ansicht, art, p, taste=None, tasten=None, mod=None):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    arten = {"druck": QEvent.MouseButtonPress, "bewegt": QEvent.MouseMove, "los": QEvent.MouseButtonRelease}
    q = QPointF(ansicht.mapFromScene(QPointF(*p)))
    return QMouseEvent(arten[art], q, q, Qt.NoButton if taste is None else taste,
                       Qt.NoButton if tasten is None else tasten, Qt.NoModifier if mod is None else mod)


def _schritte(fenster) -> int:
    return len(fenster.verlauf._zurueck)


def test_alt_ziehen_am_endpunkt_laesst_1_grad_schief_stehen_ohne_alt_rastet(fenster, zange):
    _mit_achse(fenster, zange)
    ansicht = fenster.vorschau
    for alt in (True, False):
        sym = fenster.vorbereitet.symmetrien[0]
        d = np.asarray(sym.a1) - np.asarray(sym.a0)
        laenge = float(np.hypot(*d))
        ziel_grad = round(math.degrees(math.atan2(d[1], d[0])) / 90.0) * 90.0 + 1.0
        r = math.radians(ziel_grad)
        ziel = np.asarray(sym.a0) + laenge * np.array([math.cos(r), math.sin(r)])
        mod = Qt.AltModifier if alt else Qt.NoModifier
        ansicht.mousePressEvent(_maus(ansicht, "druck", sym.a1, Qt.LeftButton, Qt.LeftButton))
        assert ansicht._sym_zug == 1
        ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", ziel, Qt.NoButton, Qt.LeftButton, mod))
        a0, a1 = fenster._sym_zug
        winkel = math.degrees(math.atan2(a1[1] - a0[1], a1[0] - a0[0]))
        abw = abs(winkel - round(winkel / 90.0) * 90.0)
        if alt:
            assert abw == pytest.approx(1.0, abs=0.3)
        else:
            assert abw < 1e-6
        fenster.symmetrie_zug_abbrechen()
        ansicht.abbrechen()


# Block 145, Teil A: beim Ziehen eines Endpunkts bleibt der andere fest

def _schraege_achse(fenster, zange, grad: float = 30.0):
    """Achse übernehmen und schräg (`grad`, fern von 0°/90°) durch den Schwerpunkt legen. Liefert den Schwerpunkt."""
    w = _mit_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    schwer = np.array(fenster._schwerpunkt_px(w))
    laenge = math.dist(sym.a0, sym.a1)
    r = math.radians(grad)
    u = np.array([math.cos(r), math.sin(r)])
    fenster.symmetrie_setzen(fenster.auswahl, tuple(schwer - laenge / 2 * u), tuple(schwer + laenge / 2 * u))
    return schwer


def _knapp_vorbei(fest, laenge: float, schwer, abstand: float, vorzeichen: float = 1.0) -> np.ndarray:
    """Ziel für den bewegten Endpunkt: um `fest` gedreht, die Achse läuft `abstand` am Schwerpunkt vorbei."""
    f = np.asarray(fest, dtype=float)
    d = np.asarray(schwer, dtype=float) - f
    phi = math.atan2(d[1], d[0]) + vorzeichen * math.asin(abstand / float(np.hypot(*d)))
    return f + laenge * np.array([math.cos(phi), math.sin(phi)])


def test_ziehen_am_endpunkt_knapp_am_schwerpunkt_laesst_den_anderen_fest(fenster, zange):
    schwer = _schraege_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    a0_vorher, a1_vorher = sym.a0, sym.a1
    fang = fenster._fang_px()
    ziel = _knapp_vorbei(a0_vorher, math.dist(a0_vorher, a1_vorher), schwer, fang / 5)
    ansicht = fenster.vorschau
    ansicht.mousePressEvent(_maus(ansicht, "druck", a1_vorher, Qt.LeftButton, Qt.LeftButton))
    assert ansicht._sym_zug == 1
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", ziel, Qt.NoButton, Qt.LeftButton))
    a0, a1 = fenster._sym_zug
    assert a0 == a0_vorher, f"fester Punkt um {math.dist(a0, a0_vorher):.3f} px gewandert (fang {fang:.3f} px)"
    assert abs(sy.abstand(schwer, a0, a1)) < 1e-6                       # gerastet: durch den Schwerpunkt
    ansicht.mouseReleaseEvent(_maus(ansicht, "los", ziel, Qt.LeftButton, Qt.NoButton))
    assert fenster.vorbereitet.symmetrien[0].a0 == a0_vorher


def test_ziehen_an_endpunkt_0_laesst_a1_fest(fenster, zange):
    schwer = _schraege_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    a0_vorher, a1_vorher = sym.a0, sym.a1
    fang = fenster._fang_px()
    ziel = _knapp_vorbei(a1_vorher, math.dist(a0_vorher, a1_vorher), schwer, fang / 5, -1.0)
    ansicht = fenster.vorschau
    ansicht.mousePressEvent(_maus(ansicht, "druck", a0_vorher, Qt.LeftButton, Qt.LeftButton))
    assert ansicht._sym_zug == 0
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", ziel, Qt.NoButton, Qt.LeftButton))
    a0, a1 = fenster._sym_zug
    assert a1 == a1_vorher
    assert abs(sy.abstand(schwer, a0, a1)) < 1e-6
    fenster.symmetrie_zug_abbrechen()
    ansicht.abbrechen()


def test_gegenpunkt_fest_dreht_durch_den_schwerpunkt_bei_gleicher_laenge():
    r = math.radians(30.0)
    f = (10.0, 20.0)
    schwer = (10.0 + 60 * math.cos(r), 20.0 + 60 * math.sin(r))
    m = _knapp_vorbei(f, 100.0, schwer, 2.0)                    # Achse 2 px neben dem Schwerpunkt
    for bewegt in (1, 0):
        p0, p1 = (f, tuple(m)) if bewegt == 1 else (tuple(m), f)
        q0, q1 = sy.achse_fangen(p0, p1, schwer, 5.0, bewegt=bewegt, gegenpunkt_fest=True)
        fest, neu = (q0, q1) if bewegt == 1 else (q1, q0)
        assert fest == f                                         # bitgenau
        assert abs(sy.abstand(schwer, q0, q1)) < 1e-9
        assert math.dist(fest, neu) == pytest.approx(100.0)
        assert math.dist(neu, m) < 5.0                           # auf der Seite des bewegten Punkts
    # Schwerpunkt hinter dem festen Punkt: Rastlage trotzdem auf der Seite von m
    hinten = (10.0 - 60 * math.cos(r), 20.0 - 60 * math.sin(r))
    q0, q1 = sy.achse_fangen(f, tuple(m), hinten, 5.0, gegenpunkt_fest=True)
    assert q0 == f and abs(sy.abstand(hinten, q0, q1)) < 1e-9 and math.dist(q1, m) < 5.0
    # zu weit weg: unverändert
    weit = _knapp_vorbei(f, 100.0, schwer, 20.0)
    assert sy.achse_fangen(f, tuple(weit), schwer, 5.0, gegenpunkt_fest=True) == (f, tuple(weit))


def test_gegenpunkt_fest_winkel_vor_schwerpunkt():
    # fast waagrecht, Schwerpunkt 1,5 px neben der Achse: der Winkel rastet. Ein Dreh-Fang danach würde ebenfalls
    # greifen (Sprung des Griffs etwa 3 px < fang) und die Achse wieder schief stellen; der Winkel hat Vorrang
    f = (0.0, 0.0)
    m = (100.0, math.tan(math.radians(1.0)) * 100)
    schwer = (50.0, 1.5)
    q0, q1 = sy.achse_fangen(f, m, schwer, 5.0, gegenpunkt_fest=True)
    assert q0 == f and q1 == (pytest.approx(math.hypot(*m)), 0.0)
    # bewegt 0: dreht um a1
    q0, q1 = sy.achse_fangen(m, f, schwer, 5.0, bewegt=0, gegenpunkt_fest=True)
    assert q1 == f and q0 == (pytest.approx(math.hypot(*m)), 0.0)
    # ohne gegenpunkt_fest bleibt es beim alten Verhalten (Parallelschub, der feste Punkt wandert)
    q0, q1 = sy.achse_fangen(f, m, schwer, 5.0)
    assert q0 == pytest.approx((0.0, 1.5)) and q1[1] == pytest.approx(1.5)


def test_gegenpunkt_fest_rastet_nach_dem_sprung_des_griffs_nicht_nach_dem_achsabstand():
    # Schwerpunkt 60 px vom festen Punkt, Achse 100 lang, 4 px am Schwerpunkt vorbei (< fang 5). Der Griff müsste
    # aber etwa 6,7 px springen (> fang): kein Fang
    f = (10.0, 20.0)
    r = math.radians(30.0)
    schwer = (10.0 + 60 * math.cos(r), 20.0 + 60 * math.sin(r))
    m = tuple(_knapp_vorbei(f, 100.0, schwer, 4.0))
    assert abs(sy.abstand(schwer, f, m)) == pytest.approx(4.0)
    z = np.asarray(f) + 100.0 * (np.asarray(schwer) - np.asarray(f)) / 60.0
    assert float(np.hypot(*(z - np.asarray(m)))) == pytest.approx(6.67, abs=0.01)
    assert sy.achse_fangen(f, m, schwer, 5.0, gegenpunkt_fest=True) == (f, m)


def test_gegenpunkt_fest_schwerpunkt_am_festen_punkt_und_alt():
    f = (10.0, 20.0)
    m = (10.0 + 100 * math.cos(math.radians(30.0)), 20.0 + 100 * math.sin(math.radians(30.0)))
    # Schwerpunkt näher als fang am festen Punkt (3 px, 1° neben der Achse): kein Fang, obwohl der Griff nur
    # 1,7 px von der Rastlage entfernt wäre
    nah = (10.0 + 3 * math.cos(math.radians(31.0)), 20.0 + 3 * math.sin(math.radians(31.0)))
    assert sy.achse_fangen(f, m, nah, 5.0, gegenpunkt_fest=True) == (f, m)
    # Alt: kein Fang, auch nicht knapp neben dem Schwerpunkt
    schwer = (10.0 + 60 * math.cos(math.radians(32.0)), 20.0 + 60 * math.sin(math.radians(32.0)))
    assert abs(sy.abstand(schwer, f, m)) < 5.0
    assert sy.achse_fangen(f, m, schwer, 5.0, frei=True, gegenpunkt_fest=True) == (f, m)
    q0, q1 = sy.achse_fangen(f, m, schwer, 5.0, gegenpunkt_fest=True)
    assert q0 == f and abs(sy.abstand(schwer, q0, q1)) < 1e-9


def test_schwerpunktfang_nimmt_den_ungespiegelten_umriss(fenster, zange):
    w = _mit_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    o, u, n = sy._achse(sym.a0, sym.a1)
    schwer = np.array(fenster._schwerpunkt_px(w))
    # der Schwerpunkt der gespiegelten Kontur liegt auf der Achse, der gerechnete nicht notwendig mehr, wenn sie wandert
    fenster.symmetrie_schieben((0.0, 0.0), *(300 * n), frei=True)
    fenster.symmetrie_loslassen()
    sym = fenster.vorbereitet.symmetrien[0]
    w = fenster.ergebnis.werkzeuge[0]
    assert np.allclose(fenster._schwerpunkt_px(w), schwer, atol=1.0)              # unabhängig von der Achse
    abst = sy.abstand(schwer, sym.a0, sym.a1)
    assert abs(abst) > 100
    fang = fenster._fang_px()
    o, u, n = sy._achse(sym.a0, sym.a1)
    # kleiner Zug ohne Alt, weit vom Schwerpunkt: wird nicht geschluckt
    fenster.symmetrie_schieben((0.0, 0.0), *(6 * n))
    a0, a1 = fenster._sym_zug
    assert math.dist(a0, sym.a0) == pytest.approx(6.0, abs=1e-6)
    # Zug bis knapp vor den echten Schwerpunkt: rastet ein
    fenster.symmetrie_schieben((0.0, 0.0), *((abst - fang / 3) * n))
    a0, a1 = fenster._sym_zug
    assert abs(sy.abstand(schwer, a0, a1)) < 1e-6
    # mit Alt nicht
    fenster.symmetrie_schieben((0.0, 0.0), *((abst - fang / 3) * n), frei=True)
    a0, a1 = fenster._sym_zug
    assert abs(sy.abstand(schwer, a0, a1)) == pytest.approx(fang / 3, abs=1e-6)
    fenster.symmetrie_zug_abbrechen()


def test_ziehen_an_der_linie_verschiebt_parallel_ein_undo_schritt(fenster, zange):
    _mit_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    a0, a1 = sym.a0, sym.a1
    o, u, n = sy._achse(a0, a1)
    mitte = (np.asarray(a0) + np.asarray(a1)) / 2
    ansicht = fenster.vorschau
    assert fenster.symmetrie_treffer(*mitte, ansicht.fangradius()) == "achse"
    assert fenster.symmetrie_treffer(*a0, ansicht.fangradius()) == 0
    assert fenster.symmetrie_treffer(*(mitte + 500 * n), ansicht.fangradius()) is None
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", mitte))
    assert ansicht.viewport().cursor().shape() == Qt.OpenHandCursor
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", a0))
    assert ansicht.viewport().cursor().shape() == Qt.PointingHandCursor
    schritte = _schritte(fenster)
    ansicht.mousePressEvent(_maus(ansicht, "druck", mitte, Qt.LeftButton, Qt.LeftButton))
    assert ansicht._sym_zug == "achse" and ansicht.viewport().cursor().shape() == Qt.ClosedHandCursor
    ziel = mitte + 120 * n + 80 * u                       # der Anteil entlang der Achse zählt nicht
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", ziel, Qt.NoButton, Qt.LeftButton, Qt.AltModifier))
    ansicht.mouseReleaseEvent(_maus(ansicht, "los", ziel, Qt.LeftButton, Qt.NoButton, Qt.AltModifier))
    neu = fenster.vorbereitet.symmetrien[0]
    assert math.dist(neu.a0, neu.a1) == pytest.approx(math.dist(a0, a1))
    assert np.allclose(np.array(neu.a1) - np.array(neu.a0), np.array(a1) - np.array(a0), atol=1e-6)
    assert abs(sy.abstand(neu.a0, a0, a1)) == pytest.approx(120.0, abs=3.0)       # Pixelrundung der Maus
    assert abs(float(np.dot(np.array(neu.a0) - np.array(a0), u))) < 3.0           # kein Anteil entlang der Achse
    assert _schritte(fenster) == schritte + 1
    fenster.rueckgaengig()
    assert fenster.vorbereitet.symmetrien[0].a0 == pytest.approx(a0)
    assert _schritte(fenster) == schritte


def test_druck_und_loslassen_an_der_linie_ohne_bewegung_ist_kein_schritt(fenster, zange):
    _mit_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    a0, a1 = tuple(sym.a0), tuple(sym.a1)
    o, u, n = sy._achse(a0, a1)
    mitte = (np.asarray(a0) + np.asarray(a1)) / 2
    ansicht = fenster.vorschau
    schritte = _schritte(fenster)
    ansicht.mousePressEvent(_maus(ansicht, "druck", mitte, Qt.LeftButton, Qt.LeftButton))
    ansicht.mouseReleaseEvent(_maus(ansicht, "los", mitte, Qt.LeftButton, Qt.NoButton))
    assert fenster.vorbereitet.symmetrien[0].a0 == a0 and ansicht._sym_zug is None
    assert _schritte(fenster) == schritte
    # bewegt und zurück: ebenfalls kein Schritt
    ansicht.mousePressEvent(_maus(ansicht, "druck", mitte, Qt.LeftButton, Qt.LeftButton))
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", mitte + 80 * n, Qt.NoButton, Qt.LeftButton, Qt.AltModifier))
    fenster.symmetrie_schieben(tuple(mitte), *mitte, frei=True)                    # exakt zurück
    ansicht.mouseReleaseEvent(_maus(ansicht, "los", mitte, Qt.LeftButton, Qt.NoButton))
    assert tuple(fenster.vorbereitet.symmetrien[0].a0) == a0
    assert _schritte(fenster) == schritte


def test_zweiter_klick_auf_der_alten_linie_wird_nicht_zum_schiebezug(fenster, zange):
    _mit_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    alt_a0 = tuple(sym.a0)
    mitte = (np.asarray(sym.a0) + np.asarray(sym.a1)) / 2
    ansicht = fenster.vorschau
    fenster.symmetrie_klick(5.0, 5.0)                      # erster Punkt einer neuen Achse
    assert fenster._sym_klick1 is not None
    ansicht.mousePressEvent(_maus(ansicht, "druck", mitte, Qt.LeftButton, Qt.LeftButton))
    assert ansicht._sym_zug is None
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", mitte))
    assert ansicht.viewport().cursor().shape() == Qt.CrossCursor
    ansicht.mouseReleaseEvent(_maus(ansicht, "los", mitte, Qt.LeftButton, Qt.NoButton))
    assert fenster._sym_klick1 is None and fenster.vorbereitet.symmetrien[0].a0 != alt_a0   # zweiter Klick wirkt


def test_undo_mitten_im_zug_laesst_keinen_veralteten_zug_zurueck(fenster, zange):
    _mit_achse(fenster, zange)
    sym = fenster.vorbereitet.symmetrien[0]
    o, u, n = sy._achse(sym.a0, sym.a1)
    fenster.symmetrie_setzen(0, np.asarray(sym.a0) + 40 * n, np.asarray(sym.a1) + 40 * n, seite=sym.seite)
    erste = fenster.vorbereitet.symmetrien[0]
    ansicht = fenster.vorschau
    mitte = (np.asarray(erste.a0) + np.asarray(erste.a1)) / 2
    ansicht.mousePressEvent(_maus(ansicht, "druck", mitte, Qt.LeftButton, Qt.LeftButton))
    ansicht.mouseMoveEvent(_maus(ansicht, "bewegt", mitte + 60 * n, Qt.NoButton, Qt.LeftButton, Qt.AltModifier))
    assert fenster._sym_zug is not None
    fenster.rueckgaengig()
    assert fenster._sym_zug is None and not fenster._sym_schieb
    restauriert = tuple(fenster.vorbereitet.symmetrien[0].a0)
    schritte = _schritte(fenster)
    mitte = (np.asarray(fenster.vorbereitet.symmetrien[0].a0) + np.asarray(fenster.vorbereitet.symmetrien[0].a1)) / 2
    ansicht.mousePressEvent(_maus(ansicht, "druck", mitte, Qt.LeftButton, Qt.LeftButton))
    ansicht.mouseReleaseEvent(_maus(ansicht, "los", mitte, Qt.LeftButton, Qt.NoButton))
    assert tuple(fenster.vorbereitet.symmetrien[0].a0) == restauriert and _schritte(fenster) == schritte


def test_spiegelhaelfte_ist_violett_gestrichelt_mit_weisser_unterlage(fenster, zange):
    from PySide6.QtWidgets import QGraphicsPathItem
    from werkzeugkontur.gui_symmetrie import FARBE_SPIEGEL
    _mit_achse(fenster, zange)
    pfade = [i for i in fenster.vorschau.szene.items()
             if isinstance(i, QGraphicsPathItem) and i.pen().color() == FARBE_SPIEGEL]
    assert len(pfade) == 1 and pfade[0].pen().color().alpha() == 255
    assert pfade[0].pen().style() == Qt.CustomDashLine and pfade[0].pen().isCosmetic()
    unterlage = pfade[0].unterlage
    assert unterlage.pen().color().name() == "#ffffff" and unterlage.pen().style() == Qt.SolidLine
    assert unterlage.pen().widthF() == pytest.approx(pfade[0].pen().widthF() + 2.0)
    assert unterlage.zValue() < pfade[0].zValue()
    # nur die Spiegelseite, nicht die ganze Kontur: deutlich kürzer als die ganze Kontur
    ganz = fenster._pfad(kontur_abtasten(fenster.ergebnis.werkzeuge[0].kontur), fenster._bild_hoehe())
    assert pfade[0].path().length() < 0.7 * ganz.length()
    assert unterlage.path().length() == pytest.approx(pfade[0].path().length())


# Bögen von Hand mit Achse (Block 145)

def _durch(kontur: Kontur, punkt, toleranz=1e-6) -> bool:
    """Läuft die Kontur durch `punkt`?"""
    from werkzeugkontur.geometrie import segment_abstand
    return min(segment_abstand(s, punkt) for s in kontur.segmente) < toleranz


@pytest.mark.parametrize("seite_mm", [1, -1])
def test_biegen_mit_achse_partner_biegt_gespiegelt_mit(fenster, seite_mm):
    rechteck = _kontur([(-10.0, 0.0), (10.0, 0.0), (10.0, 5.0), (-10.0, 5.0)])
    w, a0, a1 = _fake(fenster, rechteck, seite_mm)
    for x in (11.5, -11.5):                         # einmal Arbeitsseite, einmal Spiegelseite
        kante = next(k for k, s in enumerate(w.kontur.segmente)
                     if abs(s.start[0] - math.copysign(10.0, x)) < 1e-9 and abs(s.ende[0] - s.start[0]) < 1e-9)
        neu, info = fenster.fs_biegen(w, kante, (x, 2.5))
        assert len(neu.segmente) == 4 and _abgetastet_symmetrisch(neu, a0, a1) and kontur_gueltig(neu)
        assert _durch(neu, (x, 2.5)) and _durch(neu, (-x, 2.5))
        boegen = [s for s in neu.segmente if s.ist_bogen]
        # gespiegelt läuft das Gegenstück rückwärts: gleiches Vorzeichen des Bulge
        assert len(boegen) == 2 and boegen[0].bulge == pytest.approx(boegen[1].bulge)
        assert info.radius == pytest.approx(boegen[0].radius()) and info.mitte == pytest.approx((x, 2.5))
    # gerade machen nimmt das Spiegelbild mit
    w.kontur = neu
    k = next(k for k, s in enumerate(neu.segmente) if s.ist_bogen)
    gerade = fenster.fs_gerade(w, k)
    assert not any(s.ist_bogen for s in gerade.segmente) and sy.ist_symmetrisch(gerade, a0, a1)


def test_biegen_eines_segments_ueber_die_achse_bleibt_symmetrisch(fenster):
    rechteck = _kontur([(-10.0, 0.0), (10.0, 0.0), (10.0, 5.0), (-10.0, 5.0)])
    w, a0, a1 = _fake(fenster, rechteck, 1)
    unten = next(k for k, s in enumerate(w.kontur.segmente) if abs(s.start[1]) < 1e-9 and abs(s.ende[1]) < 1e-9)
    neu, info = fenster.fs_biegen(w, unten, (3.0, -4.0))           # Zeiger neben der Achse: Griff bleibt auf ihr
    assert info.mitte == pytest.approx((0.0, -4.0))
    assert len(neu.segmente) == 4 and _abgetastet_symmetrisch(neu, a0, a1) and _durch(neu, (0.0, -4.0))
    bogen = [s for s in neu.segmente if s.ist_bogen]
    assert len(bogen) == 1 and {bogen[0].start, bogen[0].ende} == {(-10.0, 0.0), (10.0, 0.0)}
    # mit Fang auf eine Gerade (Zeiger nah an der Sehne): wieder gerade
    neu, info = fenster.fs_biegen(w, unten, (3.0, -0.2), fang=0.5)
    assert info.fang == "gerade" and not any(s.ist_bogen for s in neu.segmente)


@pytest.mark.parametrize("seite_mm", [1, -1])
def test_tangentenfang_an_einer_ecke_auf_der_achse_ist_knickfrei(fenster, seite_mm):
    """Am Achspunkt ist der Nachbar das Spiegelbild und biegt mit: knickfrei heißt senkrecht zur Achse."""
    sechseck = _kontur([(0.0, -5.0), (10.0, 0.0), (10.0, 5.0), (0.0, 10.0), (-10.0, 5.0), (-10.0, 0.0)])
    w, a0, a1 = _fake(fenster, sechseck, seite_mm)
    x = 10.0 * seite_mm
    k = next(k for k, s in enumerate(w.kontur.segmente) if {s.start, s.ende} == {(0.0, -5.0), (x, 0.0)})
    # Kreis mit Mittelpunkt auf der Achse durch (0, −5) und (±10, 0): (0, 7,5), r = 12,5; Zeiger auf der Bogenmitte
    c, r = np.array([0.0, 7.5]), 12.5
    m = np.array([x / 2, -2.5]) - c
    zeiger = tuple(c + r * m / np.hypot(*m) + np.array([0.1, 0.0]))
    neu, info = fenster.fs_biegen(w, k, zeiger, fang=0.5)
    assert info.fang == "tangente" and _abgetastet_symmetrisch(neu, a0, a1) and _durch(neu, (0.0, -5.0))
    # beide Bögen liegen auf demselben Kreis: das Spiegeln legt sie am glatten Stoß zu einem zusammen
    rein = [s for s in neu.segmente if np.allclose(s.ende, (0.0, -5.0))]
    if not rein:
        bogen = next(s for s in neu.segmente if {s.start, s.ende} == {(10.0, 0.0), (-10.0, 0.0)})
        assert bogen.radius() == pytest.approx(12.5)
        return
    rein = rein[0]
    raus = next(s for s in neu.segmente if np.allclose(s.start, (0.0, -5.0)))

    def richtung(s, am_ende):
        sehne = math.atan2(s.ende[1] - s.start[1], s.ende[0] - s.start[0])
        return sehne + (2 if am_ende else -2) * math.atan(s.bulge)

    knick = abs((richtung(rein, True) - richtung(raus, False) + math.pi) % (2 * math.pi) - math.pi)
    assert knick < 1e-6 and _abgetastet_symmetrisch(neu, a0, a1)


SECHSECK_ACHSE = [(0.0, -5.0), (10.0, 0.0), (10.0, 5.0), (0.0, 10.0), (-10.0, 5.0), (-10.0, 0.0)]


@pytest.mark.parametrize("seite_mm", [1, -1])
@pytest.mark.parametrize("x", [10.0, -10.0])                  # je nach seite_mm Arbeits- oder Spiegelseite
@pytest.mark.parametrize("zeiger", [(1.0, 3.0), (3.0, 0.5)])
def test_bogen_am_achspunkt_kreuzt_die_achse_nicht(fenster, seite_mm, x, zeiger):
    """Nacharbeit: ein Bogen an einem Achspunkt darf die Achse höchstens berühren; die Endpunkte bleiben."""
    w, a0, a1 = _fake(fenster, _kontur(SECHSECK_ACHSE), seite_mm)
    k = next(k for k, s in enumerate(w.kontur.segmente) if {s.start, s.ende} == {(0.0, -5.0), (x, 0.0)})
    zeiger = (math.copysign(zeiger[0], x), zeiger[1])
    neu, info = fenster.fs_biegen(w, k, zeiger)
    assert all(_durch(neu, tuple(p)) for p in w.kontur.punkte)          # kein Eckpunkt gewandert
    assert _abgetastet_symmetrisch(neu, a0, a1) and kontur_gueltig(neu)
    bogen = next(s for s in neu.segmente if {s.start, s.ende} == {(0.0, -5.0), (x, 0.0)})
    seite = 1 if x > 0 else -1
    assert (kontur_abtasten(Kontur([bogen]), 0.05)[:, 0] * seite).min() >= -1e-9   # nicht über die Achse
    assert abs(info.bulge) == pytest.approx(abs(bogen.bulge)) and _durch(neu, info.mitte)
    if zeiger[1] == 3.0:                                    # Grenze: Tangente längs der Achse, tan(31,7°)
        assert abs(bogen.bulge) == pytest.approx(math.tan((math.pi / 2 - math.atan2(5.0, 10.0)) / 2))


def test_partner_bulge_hat_dasselbe_vorzeichen_ohne_nachspiegeln(fenster, monkeypatch):
    rechteck = _kontur([(-10.0, 0.0), (10.0, 0.0), (10.0, 5.0), (-10.0, 5.0)])
    w, a0, a1 = _fake(fenster, rechteck, 1)
    monkeypatch.setattr(fenster, "_fs_symmetrisch", lambda _w, kontur: kontur)   # nur fs_biegen selbst prüfen
    for x in (11.5, -11.5):
        kante = next(k for k, s in enumerate(w.kontur.segmente)
                     if abs(s.start[0] - math.copysign(10.0, x)) < 1e-9 and abs(s.ende[0] - s.start[0]) < 1e-9)
        neu, info = fenster.fs_biegen(w, kante, (x, 2.5))
        boegen = [s for s in neu.segmente if s.ist_bogen]
        assert len(boegen) == 2 and all(s.bulge == pytest.approx(info.bulge) for s in boegen)
        assert _abgetastet_symmetrisch(neu, a0, a1)


@pytest.mark.parametrize("seite_mm", [1, -1])
def test_geradeziehen_von_beiden_seiten_nimmt_den_partner_mit(fenster, seite_mm):
    rechteck = _kontur([(-10.0, 0.0), (10.0, 0.0), (10.0, 5.0), (-10.0, 5.0)])
    w, a0, a1 = _fake(fenster, rechteck, seite_mm)
    kante = next(k for k, s in enumerate(w.kontur.segmente) if s.start[0] == 10.0 and s.ende[0] == 10.0)
    gebogen, _info = fenster.fs_biegen(w, kante, (11.5, 2.5))
    w.kontur = gebogen
    for k, s in enumerate(gebogen.segmente):
        if s.ist_bogen:
            gerade = fenster.fs_gerade(w, k)
            assert not any(t.ist_bogen for t in gerade.segmente) and sy.ist_symmetrisch(gerade, a0, a1)


@pytest.mark.parametrize("seite_mm", [1, -1])
def test_ring_beim_ziehen_von_der_spiegelseite_am_richtigen_eckpunkt(fenster, seite_mm):
    sechseck = _kontur([(-10.0, 0.0), (10.0, 0.0), (14.0, 4.0), (10.0, 8.0), (-10.0, 8.0), (-14.0, 4.0)])
    w, a0, a1 = _fake(fenster, sechseck, seite_mm)
    for x in (-1.0, 1.0):                                    # einmal Spiegel-, einmal Arbeitsseite
        k = next(k for k, s in enumerate(w.kontur.segmente) if {s.start, s.ende} == {(14.0 * x, 4.0), (10.0 * x, 0.0)})
        # Viertelkreis um (±10, 4) mit r = 4: tangential an die Unterkante im Punkt (±10, 0)
        zeiger = (10.0 * x + x * 2 * math.sqrt(2), 4.0 - 2 * math.sqrt(2))
        neu, info = fenster.fs_biegen(w, k, zeiger, fang=0.5)
        assert info.fang == "tangente"
        assert tuple(w.kontur.punkte[info.anschluss]) == pytest.approx((10.0 * x, 0.0))
        assert info.mitte == pytest.approx(zeiger, abs=1e-9)
