# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 96: Schnittlinien mit Fang an der Taschenkante, Ausrichtung zur Bin-Kante und Ziehen der ganzen Linie."""

import math
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtTest import QTest

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import zonen as zg
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

from test_einsatz_gui import _feste_groesse as _feste_groesse_gui, _maus, _mm, _p, _ziehen  # noqa: F401
from test_einsatz_gui import ansicht, app, fenster, ordner  # noqa: F401


def _feste_groesse(a, breite=4, tiefe=3):
    """Wie in test_einsatz_gui, dazu Offset fest 1 mm: Fangpunkte und Koordinaten hier rechnen mit dem Offset vor dem
    10.12.2026 (Standard seitdem 0,5 mm)."""
    _feste_groesse_gui(a, breite, tiefe)
    a.eigenschaft_setzen("offset_mm", 1.0)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _rund(r: float) -> Kontur:
    return Kontur([Segment((r, 0.0), (-r, 0.0), 1.0), Segment((-r, 0.0), (r, 0.0), 1.0)])


def _bib() -> dict:
    """Stab 100 × 20 und Scheibe Ø 20, je Höhe 10: Taschen mit 1 mm Offset (fest, `_taschen`)."""
    return {"stab": Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0, kennung="stab"),
            "rund": Eintrag("Rund", _rund(10.0), hoehe_mm=10.0, kennung="rund"),
            "klotz": Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz")}


def _taschen(*platzierungen) -> tuple[Einsatz, list[em.Tasche]]:
    e = Einsatz(breite=4, tiefe=3, groesse_automatisch=False, offset_mm=1.0, werkzeuge=list(platzierungen))
    return e, em.taschen(e, _bib())[0]


def _enthalten(punkte, soll, abs=0.02) -> bool:
    return any(math.dist(p, soll) <= abs for p in punkte)


# Fangpunkte (Modell)

def test_fangpunkte_rechteck_ecken_auf_der_taschenkante():
    _, liste = _taschen(Platzierung("stab"))
    f = em.linien_fangpunkte(liste)
    # je Ecke Anfang, Mitte und Ende der Rundung (1 mm Offset), sonst nichts
    assert len(f) == 12
    for sx in (-1, 1):
        for sy in (-1, 1):
            assert _enthalten(f, (sx * 51, sy * 10)) and _enthalten(f, (sx * 50, sy * 11))
            # Mitte der Rundung: auf die abgetastete Kante gelegt (Sehne), daher etwas innen
            assert _enthalten(f, (sx * (50 + math.sqrt(0.5)), sy * (10 + math.sqrt(0.5))), 0.05)


def test_fangpunkte_rundtasche_bogenenden_und_mitten():
    _, liste = _taschen(Platzierung("rund", x_mm=20.0, y_mm=5.0))
    f = em.linien_fangpunkte(liste)
    assert len(f) == 4
    for soll in ((31, 5), (9, 5), (20, 16), (20, -6)):                # Radius 11 mit Offset
        assert _enthalten(f, soll, 0.05)


def test_viele_kurze_stuecke_ohne_knick_liefern_keine_fangpunkte():
    w = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    p = [(30 * math.cos(a), 20 * math.sin(a)) for a in w]
    ellipse = Kontur([Segment(p[i], p[(i + 1) % len(p)]) for i in range(len(p))])
    bib = {"ell": Eintrag("Ellipse", ellipse, hoehe_mm=10.0, kennung="ell")}
    e = Einsatz(breite=4, tiefe=3, groesse_automatisch=False, werkzeuge=[Platzierung("ell")])
    assert len(em.linien_fangpunkte(em.taschen(e, bib)[0])) == 0


def test_punkt_rastet_an_ecke_mit_alt_nicht():
    _, liste = _taschen(Platzierung("stab"))
    f = em.linien_fangpunkte(liste)
    punkt, treffer = em.punkt_fangen((-50.4, -11.6), f, 1.0)
    assert treffer is not None and punkt == pytest.approx((-50, -11), abs=0.02)
    assert em.punkt_fangen((-50.4, -11.6), f, 1.0, frei=True) == ((-50.4, -11.6), None)
    assert em.punkt_fangen((-45.0, -11.6), f, 1.0)[1] is None         # zu weit weg


def test_fast_waagrecht_wird_waagrecht_mit_alt_nicht():
    assert em.richtung_rasten((0, 0), (40, 1.0)) == ((40, 0), em.WAAGRECHT)      # 1,4°
    assert em.richtung_rasten((0, 0), (-0.5, 30)) == ((0, 30), em.SENKRECHT)
    assert em.richtung_rasten((0, 0), (40, 1.0), frei=True) == ((40, 1.0), None)
    assert em.richtung_rasten((0, 0), (40, 3.0))[1] is None                       # 4,3°: bleibt schräg
    assert em.ausrichtung((0, 0), (0, 5)) == em.SENKRECHT and em.ausrichtung((0, 0), (5, 1)) is None


def test_eckpunkt_rastet_je_nachbar_und_fang_hat_vorrang():
    linie = [(0, 0), (30, 31), (60, 30)]
    p, treffer = em.linienpunkt_fangen(linie, 1, (30.5, 30.8), np.zeros((0, 2)), 1.0)
    assert treffer is None and p == pytest.approx((30.5, 30))           # waagrecht zum rechten Nachbarn
    # zugleich senkrecht zum linken und waagrecht zum rechten Nachbarn
    p, _ = em.linienpunkt_fangen([(0, 0), (5, 5), (60, 30)], 1, (0.4, 30.3), np.zeros((0, 2)), 1.0)
    assert p == pytest.approx((0, 30))
    fang = np.array([[30.0, 30.6]])
    p, treffer = em.linienpunkt_fangen(linie, 1, (30.5, 30.8), fang, 1.0)
    assert treffer == (30.0, 30.6) and p == (30.0, 30.6)


def test_linie_versatz_fangen_am_linienzug_und_achse():
    linie = [(-20, -25), (-20, 25)]
    fang = np.array([[-50.0, -11.0]])
    # frei verschoben: nichts in der Nähe
    assert em.linie_versatz_fangen(linie, (5, 2), fang, 1.0) == ((5, 2), None)
    # nahe am Fangpunkt: der Linienzug (nicht ein Punkt) läuft genau durch ihn
    v, treffer = em.linie_versatz_fangen(linie, (-29.4, 3), fang, 1.0)
    assert treffer == (-50.0, -11.0) and v == pytest.approx((-30, 3))
    # nur x: y bleibt null, auch beim Fangen
    v, treffer = em.linie_versatz_fangen(linie, (-29.4, 3), fang, 1.0, achse="x")
    assert treffer == (-50.0, -11.0) and v == pytest.approx((-30, 0))
    assert em.linie_versatz_fangen(linie, (-29.4, 3), fang, 1.0, frei=True, achse="x") == ((-29.4, 0), None)


def test_linie_von_ecke_zu_ecke_wird_gueltig():
    """Block 96b: gefangene Enden auf der Kante bleiben und sind die Schnittpunkte."""
    _, liste = _taschen(Platzierung("stab"))
    t = liste[0]
    f = em.linien_fangpunkte(liste)
    a = next(p for p in f if p[0] < -50.5 and p[1] < -10.5)            # Mitte der Rundung unten links
    b = next(p for p in f if p[0] > 50.5 and p[1] > 10.5)
    umriss = em.zerlegung(t).umriss
    roh = t.nach_werkzeug(np.array([a, b]))
    rechen = zg.linie_rechnen(umriss, roh)
    assert zg.gueltig(umriss, rechen) and len(zg.zerlegen(umriss, [rechen])) == 2
    assert math.dist(rechen[0], roh[0]) < 0.05 and math.dist(rechen[-1], roh[-1]) < 0.05


def test_linie_wandert_beim_setzen_in_die_andere_tasche():
    stab, klotz = Platzierung("stab"), Platzierung("klotz", y_mm=40.0)
    e, _ = _taschen(stab, klotz)
    l, an = em.linie_anlegen(e, _bib(), [(-20, -25), (-20, 25)])
    assert an is stab
    # quert noch den Stab: bleibt, auch wenn sie den Klotz berührt
    assert em.linie_punkte_setzen(e, _bib(), l.id, [(-10, -25), (-10, 60)]) is stab
    # quert nur noch den Klotz: wandert mit derselben id
    assert em.linie_punkte_setzen(e, _bib(), l.id, [(-10, 25), (-10, 55)]) is klotz
    assert stab.linien == [] and klotz.linien == [l]
    assert em.linie_suchen(e, l.id) == (l, klotz)
    # quert keine Tasche: bleibt, ungültig
    assert em.linie_punkte_setzen(e, _bib(), l.id, [(80, 0), (90, 0)]) is klotz


# Draufsicht

def _druck(v, punkt, tasten=Qt.NoModifier, doppelt=False):
    _maus(v, QEvent.MouseMove, punkt, Qt.NoButton, Qt.NoButton, tasten)
    _maus(v, QEvent.MouseButtonPress, punkt, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=tasten)
    if doppelt:
        _maus(v, QEvent.MouseButtonDblClick, punkt, tasten=tasten)
        _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=tasten)


def _marke(v):
    from werkzeugkontur.gui_einsatz import FangMarke
    return [i for i in v.szene.items() if isinstance(i, FangMarke)]


def test_zeichnen_rastet_an_ecken_alt_frei_und_pruefbild(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    f = v.linien_fangpunkte()
    assert len(f) == 12 and v._linien_fang_mm() > 0.8
    # Fangpunkte folgen dem Werkzeug (nach jedem Aufbau neu), auch nach mehreren Schritten ohne Linie
    a.verschieben([pid], 5.0, 0.0)
    a.verschieben([pid], -5.0, 0.0)
    a.verschieben([pid], 3.0, 0.0)
    assert _enthalten(v.linien_fangpunkte(), (-47, -11))
    a.rueckgaengig()
    f = v.linien_fangpunkte()
    assert _enthalten(f, (-50, -11))
    unten = next(p for p in f if p[0] < -50.5 and p[1] < -10.5)
    oben = next(p for p in f if p[0] > 50.5 and p[1] > 10.5)
    QTest.keyClick(v, Qt.Key_L)
    _druck(v, _mm(v, unten[0] - 0.3, unten[1] - 0.3))
    assert len(_marke(v)) == 1                                       # Treffer markiert
    _maus(v, QEvent.MouseMove, _mm(v, oben[0] + 0.3, oben[1] + 0.2), Qt.NoButton, Qt.NoButton)
    assert len(_marke(v)) == 1 and "mm" in v.winkel_text
    ziel = Path(__file__).resolve().parent.parent / "pruefung" / "block96_schnittlinie.png"
    if ziel.parent.is_dir():
        v.grab().save(str(ziel))
    _druck(v, _mm(v, oben[0] + 0.3, oben[1] + 0.2), doppelt=True)
    assert _marke(v) == [] and v.winkel_text == ""
    l = _p(a, pid).linien[0]
    assert a.linien_gueltig[l.id]                                    # Enden auf der Kante: Schnittpunkte (96b)
    t = a.taschen_liste[0]
    pkt = t.nach_bin(np.array(l.punkte))
    assert pkt[0] == pytest.approx(unten, abs=0.01) and pkt[1] == pytest.approx(oben, abs=0.01)
    # mit Alt rastet nichts: der Punkt bleibt, wo geklickt wurde
    a.rueckgaengig()
    QTest.keyClick(v, Qt.Key_L)
    _druck(v, _mm(v, -50.3, -12.0), Qt.AltModifier)
    assert _marke(v) == []
    _druck(v, _mm(v, -49.5, 25.0), Qt.AltModifier, doppelt=True)
    l = _p(a, pid).linien[0]
    pkt = a.taschen_liste[0].nach_bin(np.array(l.punkte))
    assert pkt[0] == pytest.approx((-50.3, -12.0), abs=0.3) and pkt[1] == pytest.approx((-49.5, 25), abs=0.3)


def test_zeichnen_fast_senkrecht_wird_senkrecht(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    QTest.keyClick(v, Qt.Key_L)
    _druck(v, _mm(v, -20, -25))
    _maus(v, QEvent.MouseMove, _mm(v, -20.8, 25), Qt.NoButton, Qt.NoButton)
    assert v.winkel_text.startswith("senkrecht")
    _druck(v, _mm(v, -20.8, 25), doppelt=True)
    l = _p(a, pid).linien[0]
    pkt = a.taschen_liste[0].nach_bin(np.array(l.punkte))
    assert pkt[1][0] == pytest.approx(pkt[0][0], abs=1e-6)          # genau senkrecht
    assert "senkrecht" in a.label_zone_info.text()                   # ruhend: im Seitenfeld
    item = a.linien_items[l.id]
    assert len(item.ausgerichtete_stuecke()) == 1 and "senkrecht" in item.toolTip()


def test_ganze_linie_ziehen_umschalt_und_ein_schritt(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    lid = a.linie_anlegen([(-20, -25), (-20, 25)])
    app.processEvents()
    v = a.draufsicht

    def bin_punkte():
        l = _p(a, pid).linien[0]
        return a.taschen_liste[0].nach_bin(np.array(l.punkte))

    # Klick auf die Linie ohne Ziehen: nur wählen, kein Schritt
    a.waehlen(pid)
    schritte = len(a.verlauf._zurueck)
    _druck(v, _mm(v, -20, 15))
    assert a.linie_gewaehlt == lid and len(a.verlauf._zurueck) == schritte
    assert v.linien_mitte_punkt() is not None
    # an der Linie ziehen: alle Punkte wandern, ein Schritt
    _ziehen(v, _mm(v, -20, 15), _mm(v, 0, 18))
    # Start und Ziel liegen auf ganzen Pixeln: Toleranz mindestens ein Pixel in mm (hängt an der Größe der Ansicht)
    pixel_mm = 1.0 / abs(v.transform().m11())
    assert bin_punkte() == pytest.approx(np.array([(0, -22), (0, 28)]), abs=max(0.3, 1.2 * pixel_mm))
    assert len(a.verlauf._zurueck) == schritte + 1 and a.rueckgaengig().name == "Schnittlinie ändern"
    assert bin_punkte() == pytest.approx(np.array([(-20, -25), (-20, 25)]), abs=1e-3)
    # mit Umschalt nur x
    _ziehen(v, _mm(v, -20, 15), _mm(v, 0, 18), tasten=Qt.ShiftModifier)
    assert bin_punkte() == pytest.approx(np.array([(0, -25), (0, 25)]), abs=0.3)
    a.rueckgaengig()
    # am Mittelgriff ziehen, mit Umschalt: nur y (größere Bewegung)
    app.processEvents()
    m = v.linien_mitte_punkt()
    _ziehen(v, m, m + (_mm(v, 1, -3) - _mm(v, 0, 0)), tasten=Qt.ShiftModifier)
    assert bin_punkte() == pytest.approx(np.array([(-20, -28), (-20, 22)]), abs=0.3)
    assert a.linien_gueltig[lid] and a.linie_gewaehlt == lid


def test_eckgriff_rastet_an_ecke_mit_alt_nicht(fenster, ansicht, app):
    fenster.show()
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    lid = a.linie_anlegen([(-20, -25), (-20, 25)])
    app.processEvents()
    v = a.draufsicht
    # unteren Punkt nahe an die Ecke ziehen: rastet, Marke, bleibt beim Loslassen auf der Ecke
    _ziehen(v, v.linien_griff_punkt(0), _mm(v, -50.2, -11.3), loslassen=False)
    assert len(_marke(v)) == 1
    _maus(v, QEvent.MouseButtonRelease, _mm(v, -50.2, -11.3), gedrueckt=Qt.NoButton)
    assert _marke(v) == []
    pkt = a.taschen_liste[0].nach_bin(np.array(_p(a, pid).linien[0].punkte))
    assert pkt[0] == pytest.approx((-50, -11), abs=0.01)                # bleibt auf der Ecke (Block 96b)
    assert a.linien_gueltig[lid]
    a.rueckgaengig()
    app.processEvents()
    # mit Alt: kein Fang
    _ziehen(v, v.linien_griff_punkt(0), _mm(v, -50.2, -11.3), tasten=Qt.AltModifier, loslassen=False)
    assert _marke(v) == []
    _maus(v, QEvent.MouseButtonRelease, _mm(v, -50.2, -11.3), gedrueckt=Qt.NoButton, tasten=Qt.AltModifier)
    pkt = a.taschen_liste[0].nach_bin(np.array(_p(a, pid).linien[0].punkte))
    assert pkt[0] == pytest.approx((-50.2, -11.3), abs=0.3)


def test_gefangene_enden_an_echter_kontur_teilen_in_zwei():
    """Block 96b an der erfassten Abisolierzange (Raster-Kante): Fangpunkte liegen genau auf der Kante, auf der die
    Zerlegung rechnet; eine Linie von Fangpunkt zu Fangpunkt quer durch die Tasche teilt sie in genau zwei Teile."""
    import json
    from werkzeugkontur.bibliothek import Eintrag
    daten = Path(__file__).resolve().parent / "daten" / "abisolierzange"
    eintrag = Eintrag.aus_json(json.loads((daten / "werkzeug.json").read_text(encoding="utf-8")))
    bib = {eintrag.kennung: eintrag}
    for offset in (1.0, 2.0):
        e = Einsatz.aus_json(json.loads((daten / "einsatz.json").read_text(encoding="utf-8")))
        e.offset_mm = offset
        for p in e.werkzeuge:
            p.offset_mm, p.linien, p.zonen = None, [], []
        t = em.taschen(e, bib)[0][0]
        umriss = em.zerlegung(t).umriss
        f = em.linien_fangpunkte([t])
        assert np.abs(zg.abstand_innen(t.nach_werkzeug(f), umriss)).max() < 1e-6
        paare = 0
        for i in range(0, len(f), 3):
            for j in range(i + 1, len(f), 2):
                strecke = t.nach_werkzeug(f[i] + np.linspace(0.02, 0.98, 25)[:, None] * (f[j] - f[i]))
                if math.dist(f[i], f[j]) < 5 or zg.abstand_innen(strecke, umriss).min() < 0.2:
                    continue
                l, _ = em.linie_anlegen(e, bib, [tuple(f[i]), tuple(f[j])])
                z = em.zerlegung(em.taschen(e, bib)[0][0])
                assert z.gueltig[l.id] and len(z.teile) == 2, (offset, f[i], f[j])
                em.linie_entfernen(e, l.id)
                paare += 1
                if paare >= 12:
                    break
            if paare >= 12:
                break
        assert paare >= 5
