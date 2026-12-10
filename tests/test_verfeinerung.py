# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 23: Feinabgleich mit GrabCut (verfeinerung.py, F56)."""

import cv2
import numpy as np
import pytest

from werkzeugkontur import PX_PRO_MM, verfeinerung
from werkzeugkontur.erkennung import Parameter, Werkzeug, werkzeugmaske, werkzeuge_finden
from werkzeugkontur.korrektur import Korrektur, Ziel

from test_korrektur import _breite_bei, _chrom_mit_spiegelung


def _rauschen(bild, sigma=3.0, start=1):
    """Etwas Bildrauschen wie im Foto; auf glatten Flächen fände GrabCut kein Farbmodell."""
    zufall = np.random.default_rng(start)
    return np.clip(bild + zufall.normal(0, sigma, bild.shape), 0, 255).astype(np.uint8)


def _werkzeuge(maske):
    return werkzeuge_finden(np.zeros((*maske.shape, 3), np.uint8), Parameter(), None, maske=maske)


def _masse_mm(maske):
    ys, xs = np.nonzero(maske)
    return (xs.max() - xs.min() + 1) / PX_PRO_MM, (ys.max() - ys.min() + 1) / PX_PRO_MM


def _stab_mit_grober_maske():
    """Stab 100 x 20 mm auf Papier, leicht unscharf; die Grobmaske ist rundum 1 mm zu weit."""
    bild = np.full((60 * PX_PRO_MM, 140 * PX_PRO_MM, 3), 225, np.uint8)
    cv2.rectangle(bild, (20 * PX_PRO_MM, 20 * PX_PRO_MM), (120 * PX_PRO_MM - 1, 40 * PX_PRO_MM - 1), (70, 75, 80), -1)
    bild = _rauschen(cv2.GaussianBlur(bild, (0, 0), 1.0))
    grob = np.zeros(bild.shape[:2], np.uint8)
    cv2.rectangle(grob, (19 * PX_PRO_MM, 19 * PX_PRO_MM), (121 * PX_PRO_MM - 1, 41 * PX_PRO_MM - 1), 255, -1)
    return bild, grob


def test_grobmaske_zu_weit_wird_eng():
    bild, grob = _stab_mit_grober_maske()
    warnungen = []
    fein = verfeinerung.grabcut_verfeinern(bild, grob, _werkzeuge(grob), Korrektur(*grob.shape), False, {}, warnungen)
    laenge, breite = _masse_mm(fein)
    assert abs(laenge - 100) <= 0.3 and abs(breite - 20) <= 0.3, f"{laenge:.2f} x {breite:.2f} mm"
    assert warnungen == []


def test_spiegelungskerbe_mit_pinsel_bleibt_zu():
    """Papierhelle Spiegelung am Rand: GrabCut hält sie für Papier, der Pinselstrich ist aber sicher Werkzeug."""
    bild = _rauschen(_chrom_mit_spiegelung())
    k = Korrektur(*bild.shape[:2])
    k.pinsel([(102 * PX_PRO_MM, 78 * PX_PRO_MM), (102 * PX_PRO_MM, 92 * PX_PRO_MM)], 3.0, Ziel.WERKZEUG)
    grob = werkzeugmaske(bild, Parameter(), korrektur=k)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None, maske=grob)
    assert len(werkzeuge) == 1
    fein = verfeinerung.grabcut_verfeinern(bild, grob, werkzeuge, k, False, {}, [])
    nachher = _werkzeuge(fein)
    assert len(nachher) == 1
    assert 19.6 <= _breite_bei(nachher[0], 85) <= 21.5          # Kerbe bleibt zu
    assert abs(_breite_bei(nachher[0], 120) - 20) < 0.5


def test_ausreisser_wird_verworfen(monkeypatch):
    """Liefert GrabCut den ganzen Ausschnitt als Werkzeug, bleibt die Grobmaske und es gibt eine Warnung."""
    def alles_werkzeug(bild, labels, *_args):
        labels[:] = cv2.GC_FGD

    monkeypatch.setattr(verfeinerung, "_grabcut", alles_werkzeug)
    bild, grob = _stab_mit_grober_maske()
    warnungen = []
    fein = verfeinerung.grabcut_verfeinern(bild, grob, _werkzeuge(grob), Korrektur(*grob.shape), False, {}, warnungen)
    assert np.array_equal(fein, grob)
    assert len(warnungen) == 1 and "Feinabgleich" in warnungen[0]


def test_cache_spart_zweiten_aufruf(monkeypatch):
    aufrufe = []

    def zaehlen(bild, labels, *_args):
        aufrufe.append(1)

    monkeypatch.setattr(verfeinerung, "_grabcut", zaehlen)
    bild, grob = _stab_mit_grober_maske()
    cache, k = {}, Korrektur(*grob.shape)
    erst = verfeinerung.grabcut_verfeinern(bild, grob, _werkzeuge(grob), k, False, cache, [])
    zweit = verfeinerung.grabcut_verfeinern(bild, grob, _werkzeuge(grob), k, False, cache, [])
    assert len(aufrufe) == 1 and np.array_equal(erst, zweit)
    k.pinsel([(150, 150)], 0.5, Ziel.PAPIER)                      # Korrektur im Ausschnitt geändert: neu rechnen
    verfeinerung.grabcut_verfeinern(bild, grob, _werkzeuge(grob), k, False, cache, [])
    assert len(aufrufe) == 2


@pytest.mark.parametrize("abstand_mm", [2.0, 4.0])
def test_nachbarn_verschmelzen_nicht(abstand_mm):
    """Zwei Stäbe dicht nebeneinander bleiben zwei Werkzeuge."""
    bild = np.full((60 * PX_PRO_MM, 140 * PX_PRO_MM, 3), 225, np.uint8)
    oben = int((20 + 8 + abstand_mm) * PX_PRO_MM)
    cv2.rectangle(bild, (20 * PX_PRO_MM, 20 * PX_PRO_MM), (120 * PX_PRO_MM - 1, 28 * PX_PRO_MM - 1), (70, 75, 80), -1)
    cv2.rectangle(bild, (20 * PX_PRO_MM, oben), (120 * PX_PRO_MM - 1, oben + 8 * PX_PRO_MM - 1), (70, 75, 80), -1)
    bild = _rauschen(cv2.GaussianBlur(bild, (0, 0), 1.0))
    grob = werkzeugmaske(bild, Parameter())
    werkzeuge = werkzeuge_finden(bild, Parameter(), None, maske=grob)
    assert len(werkzeuge) == 2
    fein = verfeinerung.grabcut_verfeinern(bild, grob, werkzeuge, Korrektur(*grob.shape), False, {}, [])
    assert len(_werkzeuge(fein)) == 2


def test_innenkonturen_aus_eigenen_reglern_bleiben(monkeypatch):
    """Innenkonturen nur im Profil eines Werkzeugs (F49): der Feinabgleich füllt sein Loch nicht."""
    from werkzeugkontur import pipeline
    from werkzeugkontur.pipeline import Profil, WerkzeugEinstellungen
    from test_korrektur import _blatt, _rechteck
    monkeypatch.setattr(pipeline, "verfeinerer", verfeinerung.grabcut_verfeinern)
    bild = _blatt()
    _rechteck(bild, 60, 60, 50, 50, (70, 75, 80))
    _rechteck(bild, 75, 75, 20, 20, (225, 225, 225))
    bild = _rauschen(bild)
    v = pipeline.Vorbereitet(None, type("E", (), {"bild": bild, "info": ""})(), bild,
                             pipeline.hintergrund_schaetzen(bild), pipeline.papier_ausgleichen(bild), None,
                             Korrektur(*bild.shape[:2]))
    v.profile.append(Profil((65 * PX_PRO_MM, 85 * PX_PRO_MM), WerkzeugEinstellungen(innenkonturen=True)))
    for stufe in (pipeline.Stufe.GROB, pipeline.Stufe.FEIN):
        e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=stufe)
        assert len(e.werkzeuge) == 1 and e.werkzeuge[0].profil is not None
        assert len(e.werkzeuge[0].innen) == 1, stufe


# Block 24: Kantennachzug (verfeinerung.kante_nachziehen)

from werkzeugkontur.erkennung import hinweise_rechnen
from werkzeugkontur.geometrie import px_nach_mm

UEBERABTASTUNG = 4


def _gerendert(rechtecke, groesse_mm=(170, 100)):
    """Graue Rechtecke (x, y, b, h in mm, Kanten auf Bruchteilen eines Pixels) auf Papier 225.

    4-fach gerendert und mit INTER_AREA verkleinert, dann Gauß 0,8 px: die Kante liegt so
    zwischen den Pixeln wie im Foto, ihr Graustufenverlauf trägt die Lage.
    """
    f = PX_PRO_MM * UEBERABTASTUNG
    gross = np.full((groesse_mm[1] * f, groesse_mm[0] * f), 225, np.uint8)
    for x, y, b, h in rechtecke:
        gross[int(round(y * f)):int(round((y + h) * f)), int(round(x * f)):int(round((x + b) * f))] = 70
    klein = cv2.resize(gross, (groesse_mm[0] * PX_PRO_MM, groesse_mm[1] * PX_PRO_MM), interpolation=cv2.INTER_AREA)
    klein = cv2.GaussianBlur(klein.astype(np.float32), (0, 0), 0.8)
    return cv2.cvtColor(np.clip(klein, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


def _versetzt(maske, versatz_px):
    """Maske um versatz_px nach außen (positiv) oder innen (negativ) verschoben."""
    if versatz_px == 0:
        return maske
    kern = cv2.getStructuringElement(cv2.MORPH_RECT, (2 * abs(versatz_px) + 1,) * 2)
    return cv2.dilate(maske, kern) if versatz_px > 0 else cv2.erode(maske, kern)


def _nachzug_aufbau(rechtecke, versatz_px):
    bild = _gerendert(rechtecke)
    maske = _versetzt(werkzeugmaske(bild, Parameter()), versatz_px)
    werkzeuge = werkzeuge_finden(bild, Parameter(), None, maske=maske)
    assert len(werkzeuge) == len(rechtecke)
    randabstand = cv2.distanceTransform(maske, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    return hinweise_rechnen(bild).kantenstaerke, werkzeuge, randabstand, bild.shape[0]


def _kante_mm(punkte_px, hoehe_px, achse, von_mm, bis_mm, quer_von_mm, quer_bis_mm):
    """Mittlere Lage (mm, Bildkoordinaten) der Konturpunkte in einem Streifen: achse 0 = x einer
    senkrechten Kante, achse 1 = y einer waagrechten; quer begrenzt die Punkte entlang der Kante."""
    mm = px_nach_mm(punkte_px, hoehe_px)
    mm[:, 1] = hoehe_px / PX_PRO_MM - mm[:, 1]                  # y wieder nach unten wie im Bild
    lage, quer = mm[:, achse], mm[:, 1 - achse]
    auswahl = (lage >= von_mm) & (lage <= bis_mm) & (quer >= quer_von_mm) & (quer <= quer_bis_mm)
    assert auswahl.sum() > 50
    return float(lage[auswahl].mean())


@pytest.mark.parametrize("versatz_px", [-3, 3], ids=["zu_eng", "zu_weit"])
def test_nachzug_trifft_die_kante_auf_bruchteile_eines_pixels(versatz_px):
    """Rechteck mit Kanten bei 100,3 mm (links) und 40,7 mm (oben), Grobmaske 0,3 mm daneben."""
    staerke, werkzeuge, randabstand, hoehe = _nachzug_aufbau([(100.3, 40.7, 40.0, 30.0)], versatz_px)
    vorher = werkzeuge[0].aussen
    nachher = verfeinerung.kante_nachziehen(staerke, vorher, None, randabstand)
    assert nachher.dtype == np.float32 and nachher.shape == (len(vorher), 2)
    links = dict(achse=0, von_mm=99.0, bis_mm=101.6, quer_von_mm=43.0, quer_bis_mm=68.0)
    oben = dict(achse=1, von_mm=39.4, bis_mm=42.0, quer_von_mm=103.0, quer_bis_mm=138.0)
    for kante, soll in ((links, 100.3), (oben, 40.7)):
        alt = _kante_mm(vorher, hoehe, **kante)
        neu = _kante_mm(nachher, hoehe, **kante)
        assert abs(alt - soll) >= 0.2, f"vorher {alt:.3f} mm"
        assert abs(neu - soll) <= 0.05, f"nachher {neu:.3f} mm statt {soll} mm"


def test_nachzug_gesperrte_punkte_bleiben():
    staerke, werkzeuge, randabstand, _ = _nachzug_aufbau([(100.3, 40.7, 40.0, 30.0)], -3)
    vorher = werkzeuge[0].aussen.reshape(-1, 2)
    gesperrt = np.zeros(staerke.shape, np.uint8)
    gesperrt[:, :120 * PX_PRO_MM] = 255                         # linke Hälfte des Rechtecks
    nachher = verfeinerung.kante_nachziehen(staerke, vorher, gesperrt, randabstand)
    fest = vorher[:, 0] < 120 * PX_PRO_MM
    assert np.array_equal(nachher[fest], vorher[fest].astype(np.float32))
    assert np.abs(nachher[~fest] - vorher[~fest]).max() > 2      # rechts wird nachgezogen


def test_nachzug_ohne_kante_im_fenster_bleibt():
    staerke, werkzeuge, randabstand, _ = _nachzug_aufbau([(100.3, 40.7, 40.0, 30.0)], -3)
    vorher = werkzeuge[0].aussen.reshape(-1, 2)
    leer = np.zeros_like(staerke)
    assert np.array_equal(verfeinerung.kante_nachziehen(leer, vorher, None, randabstand), vorher.astype(np.float32))
    # Kante weiter weg als das Fenster: die Maske liegt 1 mm daneben, der Punkt bleibt.
    staerke, werkzeuge, randabstand, _ = _nachzug_aufbau([(100.3, 40.7, 40.0, 30.0)], -10)
    vorher = werkzeuge[0].aussen.reshape(-1, 2)
    nachher = verfeinerung.kante_nachziehen(staerke, vorher, None, randabstand)
    assert np.array_equal(nachher, vorher.astype(np.float32))


@pytest.mark.parametrize("versatz_px", [-1, 0, 2])
def test_nachzug_schmaler_stab_bleibt_breit(versatz_px):
    """Stab 1 mm breit: die Gegenkante liegt im Fenster, gewinnen darf sie nicht."""
    staerke, werkzeuge, randabstand, hoehe = _nachzug_aufbau([(80.25, 30.0, 1.0, 40.0)], versatz_px)
    nachher = verfeinerung.kante_nachziehen(staerke, werkzeuge[0].aussen, None, randabstand)
    streifen = dict(achse=0, quer_von_mm=35.0, quer_bis_mm=65.0)
    links = _kante_mm(nachher, hoehe, von_mm=79.0, bis_mm=80.75, **streifen)
    rechts = _kante_mm(nachher, hoehe, von_mm=80.75, bis_mm=82.5, **streifen)
    assert abs(links - 80.25) <= 0.05 and abs(rechts - 81.25) <= 0.05, f"{links:.3f} bis {rechts:.3f} mm"
    assert abs((rechts - links) - 1.0) <= 0.1


def test_nachzug_schleifenfrei_und_loch():
    """Ein Loch wird wie eine Außenkontur nachgezogen (zum Papier hin) und es entstehen keine Schleifen."""
    from werkzeugkontur.geometrie import selbstschnitte
    bild = _gerendert([(40.3, 20.3, 60.0, 50.0)])
    bild[int(35.55 * PX_PRO_MM):int(55.55 * PX_PRO_MM), int(60.55 * PX_PRO_MM):int(80.55 * PX_PRO_MM)] = 225
    bild = cv2.GaussianBlur(bild, (0, 0), 0.8)
    maske = werkzeugmaske(bild, Parameter(innenkonturen=True))
    werkzeuge = werkzeuge_finden(bild, Parameter(innenkonturen=True), None, maske=maske)
    assert len(werkzeuge) == 1 and len(werkzeuge[0].innen) == 1
    randabstand = cv2.distanceTransform(maske, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    staerke = hinweise_rechnen(bild).kantenstaerke
    loch = verfeinerung.kante_nachziehen(staerke, werkzeuge[0].innen[0], None, randabstand)
    hoehe = bild.shape[0]
    # Lochkante links bei 60,55 mm (Pixelgrenze 605): Nachzug landet dort, nicht im Werkzeug.
    links = _kante_mm(loch, hoehe, achse=0, von_mm=59.5, bis_mm=61.5, quer_von_mm=38.0, quer_bis_mm=53.0)
    assert abs(links - 60.5) <= 0.05
    assert selbstschnitte(px_nach_mm(loch, hoehe)) == []
    aussen = verfeinerung.kante_nachziehen(staerke, werkzeuge[0].aussen, None, randabstand)
    assert selbstschnitte(px_nach_mm(aussen, hoehe)) == []


def test_nachzug_schaft_ohne_eigene_kante_springt_nicht_auf_die_gegenkante():
    """Fehlt einer Seite des Schafts die Kante (papierhell), liegt die nächste Kante auf der
    Gegenseite. Die Suche nach innen endet an der Mittellinie, der Punkt bleibt."""
    staerke, werkzeuge, randabstand, hoehe = _nachzug_aufbau([(80.25, 30.0, 1.0, 40.0)], 0)
    staerke = staerke.copy()
    staerke[:, :int(80.75 * PX_PRO_MM)] = 0                     # linke Kante unsichtbar
    streifen = dict(achse=0, von_mm=79.0, bis_mm=80.75, quer_von_mm=35.0, quer_bis_mm=65.0)
    vorher = _kante_mm(werkzeuge[0].aussen, hoehe, **streifen)
    nachher = verfeinerung.kante_nachziehen(staerke, werkzeuge[0].aussen, None, randabstand, fenster_mm=1.5)
    assert abs(_kante_mm(nachher, hoehe, **streifen) - vorher) <= 0.05
    # Ohne Randabstand gewinnt die Gegenkante: daran sieht man, dass der Test die Grenze prüft.
    ohne = verfeinerung.kante_nachziehen(staerke, werkzeuge[0].aussen, None, None, fenster_mm=1.5)
    mm = px_nach_mm(ohne, hoehe)
    mitte = (hoehe / PX_PRO_MM - mm[:, 1] > 35.0) & (hoehe / PX_PRO_MM - mm[:, 1] < 65.0)
    assert mm[mitte, 0].min() > 80.5


def test_pipeline_nachzug_in_beiden_stufen_und_pinsel(monkeypatch):
    """analysieren zieht die Kontur in GROB und FEIN nach; roh_mm folgt der nachgezogenen Kontur,
    an Pinselstrichen bleibt die Kontur der Maske (F31)."""
    from werkzeugkontur import pipeline
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bild = _gerendert([(100.3, 40.7, 40.0, 30.0)])
    hoehe = bild.shape[0]
    v = pipeline.Vorbereitet(None, type("E", (), {"bild": bild, "info": ""})(), bild,
                             pipeline.hintergrund_schaetzen(bild), pipeline.papier_ausgleichen(bild), None,
                             Korrektur(*bild.shape[:2]))
    links = dict(achse=0, von_mm=99.0, bis_mm=101.6, quer_von_mm=43.0, quer_bis_mm=68.0)
    for stufe in (pipeline.Stufe.GROB, pipeline.Stufe.FEIN):
        e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=stufe)
        w = e.werkzeuge[0]
        assert np.allclose(w.roh_mm, px_nach_mm(w.aussen_fein_px, hoehe))
        assert abs(_kante_mm(w.aussen_fein_px, hoehe, **links) - 100.3) <= 0.05, stufe
        assert e.laufzeit_nachzug > 0

    v.korrektur.pinsel([(1000, 500), (1000, 600)], 0.5, Ziel.WERKZEUG)
    e = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    w = e.werkzeuge[0]
    gesperrt = pipeline.nachzug_gesperrt(v.korrektur, None, bild.shape[:2])
    p = w.werkzeug.aussen.reshape(-1, 2)
    fest = gesperrt[p[:, 1], p[:, 0]] > 0
    assert fest.sum() > 100
    assert np.array_equal(w.aussen_fein_px[fest], p[fest].astype(np.float32))


@pytest.mark.parametrize("verschiebung", [(5000, 5000), (-5000, -5000), (5000, -5000)])
def test_nachzug_gesperrt_quadrat_ausserhalb_des_ausschnitts(verschiebung):
    """Linienebene: im Ausschnitt um das Werkzeug kann das Quadrat samt Sperrzone ganz draußen liegen (Absturz in
    cv2.dilate mit leerem Ausschnitt). Dann sperrt es nichts, nur der Randstreifen bleibt."""
    from dataclasses import replace

    from werkzeugkontur import pipeline
    from werkzeugkontur.erkennung import Quadrat

    form = (400, 600)
    ecken = np.array([[100, 100], [200, 100], [200, 200], [100, 200]], np.int32) + np.array(verschiebung)
    quadrat = Quadrat(ecken.reshape(-1, 1, 2), ecken.astype(np.float32), np.full(4, 100.0), (150.0, 150.0))
    korrektur = pipeline._KorrekturTeil(np.zeros(form, np.uint8), np.zeros(form, np.uint8))
    gesperrt = pipeline.nachzug_gesperrt(korrektur, quadrat, form)
    ohne = pipeline.nachzug_gesperrt(korrektur, None, form)
    assert np.array_equal(gesperrt, ohne)
    # Gegenprobe: im Ausschnitt sperrt das Quadrat weiter
    drin = replace(quadrat, kontur=quadrat.kontur - np.array(verschiebung, np.int32))
    assert (pipeline.nachzug_gesperrt(korrektur, drin, form) > ohne).any()


def test_nachzug_luecke_ohne_kante_wird_nicht_aufgefuellt():
    """Fehlt die Kante nur auf einem kurzen Stück, bleiben genau diese Punkte stehen; der Median
    füllt die Lücke nicht aus den Nachbarn."""
    staerke, werkzeuge, randabstand, _ = _nachzug_aufbau([(100.3, 40.7, 40.0, 30.0)], -3)
    staerke = staerke.copy()
    staerke[550:553, :] = 0                                     # 0,3 mm ohne Kante, quer über das Rechteck
    vorher = werkzeuge[0].aussen.reshape(-1, 2)
    nachher = verfeinerung.kante_nachziehen(staerke, vorher, None, randabstand)
    luecke = (vorher[:, 1] >= 550) & (vorher[:, 1] < 553)
    assert luecke.sum() == 6
    assert np.array_equal(nachher[luecke], vorher[luecke].astype(np.float32))


def test_grob_rechnet_polygon_fein_geometrie(monkeypatch):
    """Beim Reglerziehen (GROB) genügt das Polygon, erst FEIN rechnet Geraden und Bögen (Block 26)."""
    from werkzeugkontur import pipeline
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bild = _gerendert([(100.3, 40.7, 40.0, 30.0)])
    v = pipeline.Vorbereitet(None, type("E", (), {"bild": bild, "info": ""})(), bild,
                             pipeline.hintergrund_schaetzen(bild), pipeline.papier_ausgleichen(bild), None,
                             Korrektur(*bild.shape[:2]))
    grob = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB).werkzeuge[0]
    fein = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.FEIN).werkzeuge[0]
    assert all(s.art == "" for s in grob.kontur.segmente)
    assert fein.kontur.anzahl("gerade") == 4
    assert grob.einstellungen.darstellung is fein.einstellungen.darstellung       # nur die Darstellung der Kontur


def test_loecher_fuellen():
    """Aus tests/test_ki.py übernommen (KI entfällt, die Funktion lebt in verfeinerung.py weiter)."""
    m = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(m, (10, 10), (89, 89), 255, cv2.FILLED)
    cv2.rectangle(m, (40, 40), (59, 59), 0, cv2.FILLED)
    gefuellt = verfeinerung.loecher_fuellen(m)
    assert gefuellt[50, 50] == 255 and gefuellt[5, 5] == 0
    ecke = np.full((20, 20), 255, dtype=np.uint8)                  # bis in die Ecke: nicht leer
    assert verfeinerung.loecher_fuellen(ecke).all()
