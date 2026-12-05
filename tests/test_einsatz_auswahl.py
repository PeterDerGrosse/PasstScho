# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 141 Spur A: Auswahlrahmen und gemischte Mehrfachauswahl in der Draufsicht des Einsatzes (Lastenheft der
Suite S106). Rahmen von links nach rechts (nur ganz umschlossene) und von rechts nach links (Berührung), Strg+Rahmen
und Strg+Klick je Art, Klick ins Fach gegen Rahmen im Bin mit Fächern, Umschalt-Ziehen zeichnet weiter eine Wand,
gemeinsames Verschieben mit Maus und Pfeiltasten in je einem Schritt, Entf und Strg+D für die ganze Auswahl, Strg+A,
Rechtsklickmenü mit dem Gemeinsamen.

Prüfbilder (Rahmen in beiden Richtungen, gemischte Auswahl, Dunkel und Hell) nur, wenn die Umgebungsvariable
PASSTSCHO_PRUEFBILDER auf einen Ordner zeigt."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline, rastung, stil
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_einsatz import VERSATZ_DUPLIKAT_MM


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(60, 24), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(30, 20), hoehe_mm=8.0, kennung="klotz"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    a.hoehe_abfrage = lambda _e: pytest.fail("Höhenabfrage unerwartet")
    a.wand_lage_abfrage = lambda *_a: pytest.fail("Lage der Wand unerwartet")
    app.processEvents()
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster):
    """Bin 4 × 3 ohne Automatik: Stab bei (−40, 25), freier Kreis bei (40, 30), freier Text bei (40, −40), freie
    Griffmulde von (15, −10) nach (30, −10)."""
    a = fenster.einsatz_ansicht
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 3)
    a.stab = a.hinzufuegen("stab", -40.0, 25.0)
    a.kreis = a.form_anlegen(em.FORM_KREIS, (40.0, 30.0), 10.0)
    a.text = a.text_anlegen((40.0, -40.0), "Hallo")
    a.mulde = a.mulde_anlegen((15.0, -10.0), (30.0, -10.0))
    a.waehlen(None)
    a.draufsicht.setFocus()
    QApplication.processEvents()
    assert a.einsatz.formen[0].id == a.kreis and a.einsatz.beschriftungen[0].id == a.text
    assert a.einsatz.mulden[0].id == a.mulde
    return a


def _maus(v, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    e = QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)), knopf, gedrueckt, tasten)
    QApplication.sendEvent(v.viewport(), e)


def _vp(v, x, y) -> QPointF:
    """Viewport-Punkt zu mm im Bin (y nach oben)."""
    return QPointF(v.mapFromScene(QPointF(x, -y)))


def _ziehen(v, start, ziel, schritte=6, tasten=Qt.NoModifier, loslassen=True):
    start, ziel = QPointF(start), QPointF(ziel)
    _maus(v, QEvent.MouseButtonPress, start, tasten=tasten)
    for i in range(1, schritte + 1):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * i / schritte, Qt.NoButton, tasten=tasten)
    if loslassen:
        _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=tasten)


def _klick(v, punkt, tasten=Qt.NoModifier):
    _maus(v, QEvent.MouseButtonPress, punkt, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=tasten)


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


def _lagen(a):
    """Lage jedes Elements im Bin: Werkzeuge, freie Formen, Texte, Mulden (Achse) und Zapfen."""
    e = a.einsatz
    return ({p.id: (p.x_mm, p.y_mm) for p in e.werkzeuge}
            | {f.id: (f.x_mm, f.y_mm) for f in e.formen}
            | {b.id: (b.x_mm, b.y_mm) for b in e.beschriftungen}
            | {m.id: (m.x1_mm, m.y1_mm, m.x2_mm, m.y2_mm) for m in e.mulden}
            | {("zapfen", i): z for i, z in enumerate(e.zapfen)})


def _verschoben(vorher, nachher, dx, dy, ids, abs_=0.02):
    for k in ids:
        alt, neu = vorher[k], nachher[k]
        erwartet = [w + (dx if j % 2 == 0 else dy) for j, w in enumerate(alt)]
        assert list(neu) == pytest.approx(erwartet, abs=abs_), k


# Auswahlrahmen

def test_rahmen_links_rechts_ganz_rechts_links_beruehrt(ansicht, app):
    a = ansicht
    v = a.draufsicht
    # Rahmen umschließt den Stab (−71 bis −9 × 12 bis 38) ganz und schneidet den Kreis (35 bis 45 × 25 bis 35)
    links_oben, rechts_unten = _vp(v, -78.0, 45.0), _vp(v, 38.0, 10.0)
    _ziehen(v, links_oben, rechts_unten, loslassen=False)
    rahmen = v.auswahlrahmen
    assert rahmen is not None and rahmen.pen().style() == Qt.SolidLine           # links → rechts: durchgezogen
    _maus(v, QEvent.MouseButtonRelease, rechts_unten, gedrueckt=Qt.NoButton)
    assert v.auswahlrahmen is None
    assert a.auswahl_paare() == [("tasche", a.stab)] and a.gewaehlt == a.stab
    # rechts → links, gleicher Rahmen: Berührung reicht, der Kreis kommt dazu, gestrichelt
    _ziehen(v, rechts_unten, links_oben, loslassen=False)
    assert v.auswahlrahmen.pen().style() == Qt.DashLine
    _maus(v, QEvent.MouseButtonRelease, links_oben, gedrueckt=Qt.NoButton)
    assert a.auswahl_paare() == [("tasche", a.stab), ("form", a.kreis)]
    assert a._auswahl_art()[0] == "mehrfach" and a.gewaehlt is None and a.form_gewaehlt is None
    assert a.auswahl_seiten["mehrfach"].isVisibleTo(a.seite_auswahl)
    assert a.label_mehrfach.text() == "2 Elemente gewählt" and a.label_mehrfach_info.text() == "1 Werkzeug, 1 Form"
    assert a.inspektor_reiter.knoepfe[1].text() == "Auswahl · Mehrere"
    assert v.griff is None and v.form_griffe() == []                  # keine Griffe bei Mehrfachauswahl
    # ein Rahmen ohne Strg ersetzt die Auswahl, auch durch nichts
    _ziehen(v, _vp(v, 70.0, -50.0), _vp(v, 55.0, -55.0))
    assert a.auswahl_paare() == [] and a._auswahl_art()[0] == "nichts"
    # auch außerhalb des Bins beginnt ein Rahmen
    _ziehen(v, _vp(v, -100.0, 75.0), _vp(v, 50.0, 0.0))
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    a.auswahl_setzen([])
    _ziehen(v, _vp(v, 100.0, -75.0), _vp(v, 20.0, 28.0))
    assert set(a.auswahl_paare()) == {("form", a.kreis), ("text", a.text), ("mulde", a.mulde)}
    # Klick auf die leere Fläche ohne Ziehen hebt die Auswahl auf, kein Rahmen
    a.auswahl_setzen([("tasche", a.stab), ("text", a.text)])
    _klick(v, _vp(v, 70.0, -50.0))
    assert a.auswahl_paare() == [] and v.auswahlrahmen is None and _schritte(a)[-1] == "Griffmulde"


def test_strg_rahmen_nimmt_dazu(ansicht):
    a = ansicht
    v = a.draufsicht
    a.text_waehlen(a.text)
    v.setFocus()
    _ziehen(v, _vp(v, 32.0, 40.0), _vp(v, 50.0, 22.0), tasten=Qt.ControlModifier)
    assert a.auswahl_paare() == [("form", a.kreis), ("text", a.text)]
    # Strg+Rahmen nimmt auch Werkzeug und Mulde dazu
    _ziehen(v, _vp(v, -78.0, 45.0), _vp(v, 42.0, -22.0), tasten=Qt.ControlModifier)
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis), ("text", a.text), ("mulde", a.mulde)}


def test_strg_klick_je_art(ansicht, fenster):
    a = ansicht
    v = a.draufsicht
    code = a.code_anlegen((-40.0, 25.0))                              # hängt am Stab
    assert code is not None
    a.waehlen(None)
    v.setFocus()
    _klick(v, _vp(v, -60.0, 25.0))                                    # Stab (neben dem Code)
    assert a.auswahl_paare() == [("tasche", a.stab)]
    punkte = {("form", a.kreis): (40.0, 30.0), ("text", a.text): (40.0, -40.0),
              ("mulde", a.mulde): (22.5, -10.0), ("text", code): (-40.0, 25.0)}
    for paar, (x, y) in punkte.items():
        _klick(v, _vp(v, x, y), Qt.ControlModifier)
        assert paar in a.auswahl_paare(), paar
    assert len(a.auswahl_paare()) == 5 and a._auswahl_art()[0] == "mehrfach"
    assert "1 Werkzeug" in a.label_mehrfach_info.text() and "1 Code" in a.label_mehrfach_info.text()
    # Strg+Klick schaltet einzeln wieder heraus, auch das Werkzeug (Qt)
    _klick(v, _vp(v, 40.0, 30.0), Qt.ControlModifier)
    _klick(v, _vp(v, -60.0, 25.0), Qt.ControlModifier)
    assert set(a.auswahl_paare()) == {("text", a.text), ("mulde", a.mulde), ("text", code)}
    # Zapfen (nur bei „als Einlage“)
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    assert a.zapfen_setzen((-60.0, 25.0)) == 0
    a.text_waehlen(a.text)
    v.setFocus()
    _klick(v, _vp(v, -60.0, 25.0), Qt.ControlModifier)
    assert a.auswahl_paare() == [("text", a.text), ("zapfen", 0)]
    _klick(v, _vp(v, -60.0, 25.0), Qt.ControlModifier)
    assert a.auswahl_paare() == [("text", a.text)] and a.text_gewaehlt == a.text


def test_klick_auf_gewaehltes_waehlt_nur_dieses(ansicht):
    a = ansicht
    v = a.draufsicht
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("text", a.text)])
    _klick(v, _vp(v, 40.0, 30.0))
    assert a.auswahl_paare() == [("form", a.kreis)] and a.form_gewaehlt == a.kreis
    assert v.form_griffe()                                            # eine Form: Griffe wieder da
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis)])
    _klick(v, _vp(v, -60.0, 25.0))
    assert a.auswahl_paare() == [("tasche", a.stab)] and a.gewaehlt == a.stab and v.griff is not None


# Bin mit Fächern

def _faecher_bin(a, x=2, y=1):
    werte = {"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": x, "faecher_y": y}
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, **werte}
    a.aktion_standardbin.trigger()
    QApplication.processEvents()
    assert a.einsatz.faecher is not None
    return a.einsatz.faecher


def test_fach_klick_gegen_rahmen(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _faecher_bin(a)
    links, rechts = sorted(plan.felder(), key=lambda f: f.rechteck.x0)
    r = links.rechteck
    kreis = a.form_anlegen(em.FORM_KREIS, _bin_xy(v, (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), 8.0)
    assert kreis is not None
    a.waehlen(None)
    v.setFocus()
    # Klick ins Fach (weit weg von Kanten und Formen) wählt das Fach, erst beim Loslassen
    punkt = v.plan_punkt(r.x0 + 8.0, r.y0 + 8.0)
    _maus(v, QEvent.MouseButtonPress, punkt)
    assert a.fach_gewaehlt is None
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    assert a.fach_gewaehlt == links.id
    # Ziehen über KLICK_PX zieht den Rahmen auf: wählt die Form, das Fach ist abgewählt
    _ziehen(v, v.plan_punkt(r.x0 + 4.0, r.y0 + 4.0), v.plan_punkt(r.x1 - 4.0, r.y1 - 4.0))
    assert a.auswahl_paare() == [("form", kreis)] and a.fach_gewaehlt is None
    # ein leerer Rahmen hebt alles auf
    a.fach_waehlen(rechts.id)
    _ziehen(v, v.plan_punkt(rechts.rechteck.x0 + 4.0, rechts.rechteck.y0 + 4.0),
            v.plan_punkt(rechts.rechteck.x0 + 14.0, rechts.rechteck.y0 + 14.0))
    assert a.fach_gewaehlt is None and a.auswahl_paare() == []


def _bin_xy(v, x_plan, y_plan):
    """Plankoordinaten eines Fachs in mm im Bin (y nach oben)."""
    p = v.mapToScene(v.plan_punkt(x_plan, y_plan).toPoint())
    return p.x(), -p.y()


def test_umschalt_ziehen_zeichnet_weiter_eine_wand(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _faecher_bin(a, 2, 1)
    (wand,) = plan.waende()
    x = wand.wand.pos
    # Umschalt an der Wand: neue Wand quer dazu, kein Rahmen
    _ziehen(v, v.wand_punkt(wand.id), v.plan_punkt(x + 20.0, 30.0), tasten=Qt.ShiftModifier | Qt.AltModifier,
            loslassen=False)
    assert v.auswahlrahmen is None
    _maus(v, QEvent.MouseButtonRelease, v.plan_punkt(x + 20.0, 30.0), gedrueckt=Qt.NoButton,
          tasten=Qt.ShiftModifier | Qt.AltModifier)
    waende = a.einsatz.faecher.waende()
    assert len(waende) == 2 and any(w.wand.achse == sp.Y for w in waende)
    # Umschalt mitten im Fach: kein Rahmen, der Klick wählt das Fach wie bisher
    links = min(a.einsatz.faecher.felder(), key=lambda f: f.rechteck.x0)
    punkt = v.plan_punkt(links.rechteck.x0 + 6.0, links.rechteck.y0 + 6.0)
    _ziehen(v, punkt, punkt + QPointF(60, 40), tasten=Qt.ShiftModifier)
    assert v.auswahlrahmen is None and a.auswahl_paare() == []


# Gemeinsam verschieben

def test_gemischt_mit_maus_ziehen_ein_schritt(ansicht):
    a = ansicht
    v = a.draufsicht
    ids = [a.stab, a.kreis, a.text, a.mulde]
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("text", a.text), ("mulde", a.mulde)])
    vorher, n = _lagen(a), len(_schritte(a))
    # am Kreis anfassen, Alt: frei (ohne Rastung)
    _ziehen(v, _vp(v, 40.0, 30.0), _vp(v, 52.0, 24.0), tasten=Qt.AltModifier)
    nachher = _lagen(a)
    dx = nachher[a.kreis][0] - vorher[a.kreis][0]
    dy = nachher[a.kreis][1] - vorher[a.kreis][1]
    assert dx == pytest.approx(12.0, abs=0.6) and dy == pytest.approx(-6.0, abs=0.6)
    _verschoben(vorher, nachher, dx, dy, ids)
    assert len(_schritte(a)) == n + 1 and _schritte(a)[-1] == "Auswahl verschieben"
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis), ("text", a.text), ("mulde", a.mulde)}
    # am Werkzeug anfassen geht genauso
    _ziehen(v, _vp(v, -60.0 + dx, 25.0 + dy), _vp(v, -60.0 + dx - 6.0, 25.0 + dy), tasten=Qt.AltModifier)
    assert len(_schritte(a)) == n + 2
    zwei = _lagen(a)
    assert zwei[a.text][0] - nachher[a.text][0] == pytest.approx(zwei[a.stab][0] - nachher[a.stab][0], abs=0.02)
    a.rueckgaengig()
    a.rueckgaengig()
    assert _lagen(a) == vorher


def _huelle(v, items):
    r = [v.huelle(i) for i in items]
    return min(q[0] for q in r), min(q[1] for q in r), max(q[2] for q in r), max(q[3] for q in r)


def test_gemischt_ziehen_rastet_am_huellrechteck(ansicht):
    a = ansicht
    v = a.draufsicht
    v.rastung_setzen(rastung.Einstellungen(raster=True, fluchten=False, mittellinien=False, abstaende=False))
    a.auswahl_setzen([("form", a.kreis), ("text", a.text)])
    vorher = _lagen(a)
    x0, y0, x1, y1 = _huelle(v, [a.form_items[a.kreis], a.text_items[a.text]])
    assert abs((y0 + y1) / 2 / 5.0 - round((y0 + y1) / 2 / 5.0)) > 0.1      # Mitte anfangs nicht auf dem Raster
    _ziehen(v, _vp(v, 40.0, 30.0), _vp(v, 43.3, 31.7))
    nachher = _lagen(a)
    dx, dy = (nachher[a.kreis][0] - vorher[a.kreis][0]), (nachher[a.kreis][1] - vorher[a.kreis][1])
    _verschoben(vorher, nachher, dx, dy, [a.kreis, a.text])            # beide um denselben Versatz
    x0, y0, x1, y1 = _huelle(v, [a.form_items[a.kreis], a.text_items[a.text]])
    for mitte in ((x0 + x1) / 2, (y0 + y1) / 2):                     # Mitte des Hüllrechtecks auf dem 5-mm-Raster
        assert mitte / 5.0 == pytest.approx(round(mitte / 5.0), abs=0.01)
    # mit Alt frei: genau der Mausweg (bis auf ein Pixel)
    vorher = nachher
    _ziehen(v, _vp(v, 40.0 + dx, 30.0 + dy), _vp(v, 43.3 + dx, 31.7 + dy), tasten=Qt.AltModifier)
    nachher = _lagen(a)
    px = 1.0 / v.transform().m11()
    assert nachher[a.kreis][0] - vorher[a.kreis][0] == pytest.approx(3.3, abs=px + 0.01)
    assert nachher[a.kreis][1] - vorher[a.kreis][1] == pytest.approx(1.7, abs=px + 0.01)


def test_gemischt_pfeiltasten_ein_schritt(ansicht):
    a = ansicht
    v = a.draufsicht
    ids = [a.stab, a.kreis, a.text, a.mulde]
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("text", a.text), ("mulde", a.mulde)])
    vorher, n = _lagen(a), len(_schritte(a))
    v.setFocus()
    QTest.keyClick(v, Qt.Key_Right)
    _verschoben(vorher, _lagen(a), 1.0, 0.0, ids)
    assert len(_schritte(a)) == n + 1 and _schritte(a)[-1] == "Auswahl verschieben"
    # die Auswahl bleibt: der zweite Pfeil (Umschalt: 0,1 mm) bewegt wieder alle
    QTest.keyClick(v, Qt.Key_Down, Qt.ShiftModifier)
    _verschoben(vorher, _lagen(a), 1.0, -0.1, ids)
    assert len(a.auswahl_paare()) == 4
    a.rueckgaengig()
    assert _lagen(a) == vorher


def test_haengendes_reist_mit_dem_werkzeug(ansicht):
    a = ansicht
    v = a.draufsicht
    form = a.form_anlegen(em.FORM_KREIS, (-50.0, 25.0), 6.0)        # hängt am Stab
    assert em.form_suchen(a.einsatz, form)[1] is not None
    a.auswahl_setzen([("tasche", a.stab), ("form", form), ("text", a.text)])
    x0 = next(f.mitte for f in a.formen_liste if f.id == form)
    v.setFocus()
    QTest.keyClick(v, Qt.Key_Left)
    x1 = next(f.mitte for f in a.formen_liste if f.id == form)
    assert x1[0] == pytest.approx(x0[0] - 1.0, abs=0.01)             # nicht doppelt
    # der Rahmen und Strg+A wählen nur das Werkzeug, nicht was daran hängt
    a.aktion_alle.trigger()
    assert ("form", form) not in a.auswahl_paare() and ("tasche", a.stab) in a.auswahl_paare()


def test_zapfen_wandern_beim_gemischten_verschieben(ansicht, fenster):
    a = ansicht
    v = a.draufsicht
    klotz = a.hinzufuegen("klotz", -40.0, -30.0)
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    assert a.zapfen_setzen((-55.0, 25.0)) == 0                      # im Stab, nicht gewählt
    assert a.zapfen_setzen((-40.0, -30.0)) == 1                     # im Klotz, gewählt (Klotz nicht)
    a.auswahl_setzen([("tasche", a.stab), ("zapfen", 1), ("form", a.kreis)])
    vorher = _lagen(a)
    v.setFocus()
    QTest.keyClick(v, Qt.Key_Up)
    nachher = _lagen(a)
    _verschoben(vorher, nachher, 0.0, 1.0, [a.stab, a.kreis, ("zapfen", 0), ("zapfen", 1)])
    assert nachher[klotz] == vorher[klotz] and nachher[a.text] == vorher[a.text]
    assert _schritte(a)[-1] == "Auswahl verschieben"


def test_rueckgaengig_haelt_auswahl_und_felder_gleich(ansicht):
    a = ansicht
    v = a.draufsicht
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("mulde", a.mulde)])
    v.setFocus()
    QTest.keyClick(v, Qt.Key_Right)
    assert len(a.auswahl_paare()) == 3 and a._auswahl_art()[0] == "mehrfach"
    a.rueckgaengig()                                                  # Auswahl bleibt nach Rückgängig
    assert len(a.auswahl_paare()) == 3 and a._auswahl_art()[0] == "mehrfach"
    a.rueckgaengig()                                                  # vor dem Anlegen der Mulde: sie fällt heraus
    assert a.auswahl_paare() == [("tasche", a.stab), ("form", a.kreis)] and a._auswahl_art()[0] == "mehrfach"
    a.rueckgaengig()                                                  # vor dem Text, die Auswahl bleibt gleich
    a.rueckgaengig()                                                  # vor dem Kreis: nur das Werkzeug bleibt
    assert a.auswahl_paare() == [("tasche", a.stab)]
    assert a._auswahl_art() == ("werkzeug", a.stab) and a.gewaehlt == a.stab and v.griff is not None


def test_groesse_automatisch_haelt_die_abstaende(ansicht):
    a = ansicht
    v = a.draufsicht
    a.schalter_groesse.setChecked(True)
    QApplication.processEvents()
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("text", a.text)])
    vorher = _lagen(a)
    v.setFocus()
    for _ in range(3):
        QTest.keyClick(v, Qt.Key_Left)
    nachher = _lagen(a)
    d = [nachher[k][0] - vorher[k][0] for k in (a.stab, a.kreis, a.text)]
    assert d[0] == pytest.approx(d[1], abs=0.02) and d[0] == pytest.approx(d[2], abs=0.02)


def test_strg_klick_nimmt_form_zum_fach_ohne_fachrahmen(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _faecher_bin(a)
    r = plan.felder()[0].rechteck
    kreis = a.form_anlegen(em.FORM_KREIS, _bin_xy(v, (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), 8.0)
    a.fach_waehlen(plan.felder()[0].id)
    assert v.fach_items[plan.felder()[0].id].gewaehlt
    v.setFocus()
    _klick(v, _vp(v, *_bin_xy(v, (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)), Qt.ControlModifier)
    assert a.auswahl_paare() == [("form", kreis)] and a.fach_gewaehlt is None
    assert not any(i.gewaehlt for i in v.fach_items.values())


# Entfernen, Duplizieren, Strg+A, Menü

def test_entf_und_strg_d_gemischt(ansicht):
    a = ansicht
    v = a.draufsicht
    paare = [("tasche", a.stab), ("form", a.kreis), ("text", a.text), ("mulde", a.mulde)]
    a.auswahl_setzen(paare)
    vorher, n = a.einsatz.nach_json(), len(_schritte(a))
    assert a.aktion_duplizieren.shortcut().toString() == "Ctrl+D"
    v.setFocus()
    a.aktion_duplizieren.trigger()
    e = a.einsatz
    assert (len(e.werkzeuge), len(e.formen), len(e.beschriftungen), len(e.mulden)) == (2, 2, 2, 2)
    assert len(_schritte(a)) == n + 1 and _schritte(a)[-1] == "Auswahl duplizieren"
    kopie = {("tasche", e.werkzeuge[1].id), ("form", e.formen[1].id), ("text", e.beschriftungen[1].id),
             ("mulde", e.mulden[1].id)}
    assert set(a.auswahl_paare()) == kopie                            # das Duplikat ist gewählt
    assert e.formen[1].x_mm == pytest.approx(e.formen[0].x_mm + VERSATZ_DUPLIKAT_MM)
    assert e.formen[1].y_mm == pytest.approx(e.formen[0].y_mm - VERSATZ_DUPLIKAT_MM)
    assert e.werkzeuge[1].x_mm == pytest.approx(e.werkzeuge[0].x_mm + VERSATZ_DUPLIKAT_MM)
    assert e.beschriftungen[1].text == "Hallo" and e.beschriftungen[1].id != e.beschriftungen[0].id
    # Entf entfernt die ganze (kopierte) Auswahl in einem Schritt
    a.aktion_entfernen.trigger()
    e = a.einsatz
    assert (len(e.werkzeuge), len(e.formen), len(e.beschriftungen), len(e.mulden)) == (1, 1, 1, 1)
    assert _schritte(a)[-1] == "Auswahl entfernen" and len(_schritte(a)) == n + 2
    assert a.auswahl_paare() == [] and "4 Elemente entfernt" in a.letzte_meldung
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.einsatz.nach_json() == vorher


def test_entf_nimmt_zapfen_in_entfernten_taschen_mit(ansicht, fenster):
    a = ansicht
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    klotz = a.hinzufuegen("klotz", -40.0, -30.0)
    assert a.zapfen_setzen((-55.0, 25.0)) == 0                      # im Stab
    assert a.zapfen_setzen((-40.0, -30.0)) == 1                     # im Klotz, gewählt
    assert a.zapfen_setzen((-30.0, -30.0)) == 2                     # im Klotz, bleibt
    a.auswahl_setzen([("tasche", a.stab), ("zapfen", 1), ("text", a.text)])
    a.aktion_entfernen.trigger()
    assert [p.id for p in a.einsatz.werkzeuge] == [klotz]
    assert a.einsatz.zapfen == [pytest.approx((-30.0, -30.0), abs=0.01)]


def test_strg_a_waehlt_alles_ausser_waenden(ansicht, fenster):
    a = ansicht
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    assert a.zapfen_setzen((-55.0, 25.0)) == 0
    assert a.aktion_alle.shortcut().toString() == "Ctrl+A"
    a.draufsicht.setFocus()
    a.aktion_alle.trigger()
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis), ("text", a.text), ("mulde", a.mulde),
                                      ("zapfen", 0)}
    # im Bin mit Fächern: Formen ja, Wände und Fächer nein
    plan = _faecher_bin(a)
    r = plan.felder()[0].rechteck
    kreis = a.form_anlegen(em.FORM_KREIS, _bin_xy(a.draufsicht, (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), 8.0)
    a.fach_waehlen(plan.felder()[0].id)
    a.aktion_alle.trigger()
    assert a.auswahl_paare() == [("form", kreis)] and a.fach_gewaehlt is None and a.wand_gewaehlt is None


def test_kontextmenue_gemischt_nur_gemeinsames(ansicht, app):
    a = ansicht
    v = a.draufsicht
    menues = []
    a.menue_abfrage = lambda texte: menues.append(texte) or None
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("text", a.text)])
    # Rechtsklick auf ein gewähltes Element behält die Auswahl und zeigt nur Duplizieren und Entfernen
    punkt = _vp(v, 40.0, 30.0)
    _maus(v, QEvent.MouseButtonPress, punkt, Qt.RightButton, Qt.RightButton)
    _maus(v, QEvent.MouseButtonRelease, punkt, Qt.RightButton, Qt.NoButton)
    app.processEvents()
    # Spur B: ohne Gruppe dazu „Gruppieren“
    assert menues[-1] == ["Gruppieren", "Duplizieren", "Entfernen"] and len(a.auswahl_paare()) == 3
    assert a.menue_aktionen(("tasche", a.stab)) == [a.aktion_gruppieren, None, a.aktion_duplizieren, None,
                                                     a.aktion_entfernen]
    # Entfernen aus dem Menü wirkt auf alle
    a.menue_abfrage = lambda texte: "Entfernen"
    a.draufsicht_menue(punkt)
    assert not a.einsatz.werkzeuge and not a.einsatz.formen and not a.einsatz.beschriftungen
    a.rueckgaengig()
    # Rechtsklick auf ein nicht gewähltes Element wählt nur dieses
    a.auswahl_setzen([("form", a.kreis), ("text", a.text)])
    assert a.menue_aktionen(("mulde", a.mulde)) == [a.aktion_mulde_tiefe, None, a.aktion_entfernen]
    assert a.auswahl_paare() == [("mulde", a.mulde)]
    # reine Werkzeugauswahl bleibt wie bisher (Ausrichten, Drehen …)
    klotz = a.hinzufuegen("klotz", 40.0, -10.0)
    a.auswahl_setzen([("tasche", a.stab), ("tasche", klotz)])
    aktionen = a.menue_aktionen(("tasche", a.stab))
    assert a.menue_ausrichten in aktionen and a.aktion_links in aktionen and len(a.auswahl_paare()) == 2


# Nacharbeit nach der Prüfung durch Fable

def test_drehen_spiegeln_ausrichten_gemischt_ohne_wirkung(ansicht):
    a = ansicht
    klotz = a.hinzufuegen("klotz", 40.0, -10.0)
    a.auswahl_setzen([("tasche", a.stab), ("tasche", klotz), ("form", a.kreis)])
    vorher, n = a.einsatz.nach_json(), len(_schritte(a))
    for aktion in (a.aktion_links, a.aktion_rechts, a.aktion_spiegeln):
        a.letzte_meldung = ""
        aktion.trigger()
        assert "ausschließlich Werkzeuge" in a.letzte_meldung
    assert not a.ausrichten("links") and not a.drehen(90.0) and not a.spiegeln()
    assert a.einsatz.nach_json() == vorher and len(_schritte(a)) == n
    assert len(a.auswahl_paare()) == 3
    # reine Werkzeugauswahl dreht wie bisher
    a.auswahl_setzen([("tasche", a.stab), ("tasche", klotz)])
    a.aktion_links.trigger()
    assert {p.drehung_grad for p in a.einsatz.werkzeuge} == {90.0}


def test_seite_mehrere_auch_bei_gleicher_art(ansicht):
    a = ansicht
    kreis2 = a.form_anlegen(em.FORM_KREIS, (60.0, 30.0), 8.0)
    a.auswahl_setzen([("form", a.kreis), ("form", kreis2)])
    art, _id = a._auswahl_art()
    assert art == "mehrfach" and a.label_mehrfach.text() == "2 Elemente gewählt"
    klotz = a.hinzufuegen("klotz", 40.0, -10.0)
    a.auswahl_setzen([("tasche", a.stab), ("tasche", klotz)])
    assert a._auswahl_art()[0] == "werkzeug"                          # Werkzeuge allein wie bisher


def test_esc_bricht_rahmen_und_gemeinsames_ziehen_ab(ansicht):
    a = ansicht
    v = a.draufsicht
    _ziehen(v, _vp(v, 75.0, 50.0), _vp(v, -78.0, 10.0), loslassen=False)
    assert v.auswahlrahmen is not None
    QTest.keyClick(v, Qt.Key_Escape)
    assert v.auswahlrahmen is None
    _maus(v, QEvent.MouseButtonRelease, _vp(v, -78.0, 10.0), gedrueckt=Qt.NoButton)
    assert a.auswahl_paare() == []
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis)])
    vorher, n = _lagen(a), len(_schritte(a))
    _ziehen(v, _vp(v, 40.0, 30.0), _vp(v, 55.0, 20.0), tasten=Qt.AltModifier, loslassen=False)
    QTest.keyClick(v, Qt.Key_Escape)
    _maus(v, QEvent.MouseButtonRelease, _vp(v, 55.0, 20.0), gedrueckt=Qt.NoButton)
    QApplication.processEvents()
    assert _lagen(a) == vorher and len(_schritte(a)) == n and len(a.auswahl_paare()) == 2
    assert v.taschenitem(a.stab).pos() == QPointF(0.0, 0.0)


def test_verlorenes_loslassen_und_rechtsklick_beim_rahmen(ansicht, app):
    a = ansicht
    v = a.draufsicht
    menues = []
    a.menue_abfrage = lambda texte: menues.append(texte) or None
    start, ziel = _vp(v, 75.0, 50.0), _vp(v, -78.0, 10.0)
    _ziehen(v, start, ziel, loslassen=False)
    rahmen = v.auswahlrahmen
    assert rahmen is not None
    # Rechtsklick während des Aufziehens: kein Menü, der Rahmen läuft weiter
    _maus(v, QEvent.MouseButtonPress, ziel, Qt.RightButton, Qt.LeftButton | Qt.RightButton)
    _maus(v, QEvent.MouseButtonRelease, ziel, Qt.RightButton, Qt.LeftButton)
    app.processEvents()
    assert not menues and v.auswahlrahmen is rahmen
    # Bewegung ohne gedrückte Taste (Loslassen außerhalb verpasst): Rahmen weg, nichts gewählt
    _maus(v, QEvent.MouseMove, ziel, Qt.NoButton, Qt.NoButton)
    assert v.auswahlrahmen is None and rahmen.scene() is None and a.auswahl_paare() == []
    # hängender Rahmen und neuer Druck: der alte Rahmen verschwindet
    _ziehen(v, start, ziel, loslassen=False)
    alt = v.auswahlrahmen
    v._auswahlrahmen["aktiv"] = True
    _maus(v, QEvent.MouseButtonPress, _vp(v, 60.0, -55.0))
    assert alt.scene() is None and v.auswahlrahmen is None
    _maus(v, QEvent.MouseButtonRelease, _vp(v, 60.0, -55.0), gedrueckt=Qt.NoButton)
    # gemeinsames Ziehen ohne Loslassen: zurück an den Platz, kein Schritt
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis)])
    vorher, n = _lagen(a), len(_schritte(a))
    _ziehen(v, _vp(v, 40.0, 30.0), _vp(v, 55.0, 20.0), tasten=Qt.AltModifier, loslassen=False)
    assert v.taschenitem(a.stab).pos() != QPointF(0.0, 0.0)
    _maus(v, QEvent.MouseMove, _vp(v, 56.0, 20.0), Qt.NoButton, Qt.NoButton)
    assert v.taschenitem(a.stab).pos() == QPointF(0.0, 0.0)
    assert _lagen(a) == vorher and len(_schritte(a)) == n


def test_strg_ziehen_am_werkzeug_zieht_die_ganze_auswahl(ansicht):
    a = ansicht
    v = a.draufsicht
    a.auswahl_setzen([("form", a.kreis), ("text", a.text)])
    vorher, n = _lagen(a), len(_schritte(a))
    tasten = Qt.ControlModifier | Qt.AltModifier
    _ziehen(v, _vp(v, -60.0, 25.0), _vp(v, -50.0, 25.0), tasten=tasten)    # Werkzeug nicht gewählt: kommt dazu
    nachher = _lagen(a)
    dx = nachher[a.stab][0] - vorher[a.stab][0]
    assert dx == pytest.approx(10.0, abs=0.6)
    _verschoben(vorher, nachher, dx, nachher[a.stab][1] - vorher[a.stab][1], [a.stab, a.kreis, a.text])
    assert len(_schritte(a)) == n + 1
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis), ("text", a.text)}
    # Strg+Klick ohne Weg auf das Werkzeug nimmt es heraus, ein zweiter wieder dazu
    _klick(v, _vp(v, -60.0 + dx, 25.0), Qt.ControlModifier)
    assert set(a.auswahl_paare()) == {("form", a.kreis), ("text", a.text)}
    _klick(v, _vp(v, -60.0 + dx, 25.0), Qt.ControlModifier)
    assert ("tasche", a.stab) in a.auswahl_paare() and len(_schritte(a)) == n + 1


def test_duplikat_nimmt_zapfen_nur_mit_ihrem_traeger(ansicht, fenster):
    a = ansicht
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    a.hinzufuegen("klotz", -40.0, -30.0)
    assert a.zapfen_setzen((-55.0, 25.0)) == 0                      # im Stab, nicht gewählt
    assert a.zapfen_setzen((-40.0, -30.0)) == 1                     # im Klotz, gewählt, Klotz nicht
    a.auswahl_setzen([("tasche", a.stab), ("zapfen", 1), ("form", a.kreis)])
    a.aktion_duplizieren.trigger()
    z = a.einsatz.zapfen
    assert len(z) == 3                                               # nur der Zapfen im kopierten Stab kommt mit
    assert z[2] == pytest.approx((-55.0 + VERSATZ_DUPLIKAT_MM, 25.0 - VERSATZ_DUPLIKAT_MM), abs=0.01)
    assert not any(p[0] == "zapfen" for p in a.auswahl_paare())
    # Wiederholen nach Rückgängig stellt das Duplikat wieder her
    nach = a.einsatz.nach_json()
    a.rueckgaengig()
    assert len(a.einsatz.zapfen) == 2
    a.wiederholen()
    assert a.einsatz.nach_json() == nach


def test_wiederholen_nach_entfernen(ansicht):
    a = ansicht
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("mulde", a.mulde)])
    a.aktion_entfernen.trigger()
    nach = a.einsatz.nach_json()
    a.rueckgaengig()
    assert len(a.einsatz.werkzeuge) == 1 and len(a.einsatz.formen) == 1
    a.wiederholen()
    assert a.einsatz.nach_json() == nach and not a.einsatz.werkzeuge and not a.einsatz.mulden


def test_gemeinsam_ziehen_mit_gewaehltem_zapfen(ansicht, fenster):
    a = ansicht
    v = a.draufsicht
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    klotz = a.hinzufuegen("klotz", -40.0, -30.0)
    assert a.zapfen_setzen((-55.0, 25.0)) == 0                      # im Stab: wandert mit dem Stab
    assert a.zapfen_setzen((-40.0, -30.0)) == 1                     # im Klotz, gewählt
    a.auswahl_setzen([("tasche", a.stab), ("zapfen", 1)])
    vorher, n = _lagen(a), len(_schritte(a))
    _ziehen(v, _vp(v, -40.0, -30.0), _vp(v, -34.0, -30.0), tasten=Qt.AltModifier)    # am Zapfen anfassen
    nachher = _lagen(a)
    dx = nachher[a.stab][0] - vorher[a.stab][0]
    assert dx == pytest.approx(6.0, abs=0.6)
    _verschoben(vorher, nachher, dx, 0.0, [a.stab, ("zapfen", 0), ("zapfen", 1)], abs_=0.6)
    assert nachher[klotz] == vorher[klotz] and len(_schritte(a)) == n + 1


def test_rahmen_rechts_links_ganz_in_einem_element(ansicht):
    a = ansicht
    v = a.draufsicht
    from PySide6.QtCore import QRectF
    # Rahmen ganz innerhalb der Tasche des Stabs und des Kreises: Berührung zählt, ganz umschlossen nicht
    innen = QRectF(QPointF(-45.0, -30.0), QPointF(-35.0, -20.0))
    assert ("tasche", a.stab) in v.elemente_im_rahmen(innen, ganz=False)
    assert v.elemente_im_rahmen(innen, ganz=True) == []
    im_kreis = QRectF(QPointF(39.0, -31.0), QPointF(41.0, -29.0))
    assert v.elemente_im_rahmen(im_kreis, ganz=False) == [("form", a.kreis)]


def test_kein_rahmen_in_den_modi(ansicht, fenster):
    a = ansicht
    v = a.draufsicht
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    start, ziel = _vp(v, 75.0, 50.0), _vp(v, 60.0, 42.0)
    modi = [(lambda: v.zapfen_modus_setzen(True), lambda: v.zapfen_modus_setzen(False)),
            (lambda: v.linien_modus_setzen(True), lambda: v.linien_modus_setzen(False)),
            (lambda: v.form_modus_setzen(em.FORM_KREIS), lambda: v.form_modus_setzen(None)),
            (lambda: v.text_modus_setzen(True), lambda: v.text_modus_setzen(False)),
            (lambda: v.mulden_modus_setzen(True), lambda: v.mulden_modus_setzen(False))]
    for an, aus in modi:
        an()
        _ziehen(v, start, ziel, loslassen=False)
        assert v.auswahlrahmen is None and v._auswahlrahmen is None
        _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton)
        QTest.keyClick(v, Qt.Key_Escape)
        aus()
        QApplication.processEvents()
    plan = _faecher_bin(a)
    v.wand_modus_setzen("x")
    r = plan.felder()[0].rechteck
    _ziehen(v, v.plan_punkt(r.x0 + 4.0, r.y0 + 4.0), v.plan_punkt(r.x1 - 4.0, r.y1 - 4.0), loslassen=False)
    assert v.auswahlrahmen is None and v._auswahlrahmen is None
    _maus(v, QEvent.MouseButtonRelease, v.plan_punkt(r.x1 - 4.0, r.y1 - 4.0), gedrueckt=Qt.NoButton)
    QTest.keyClick(v, Qt.Key_Escape)
    v.wand_modus_setzen(None)


def test_faecher_bin_klick_neben_den_bin_hebt_auswahl_auf(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _faecher_bin(a)
    r = plan.felder()[0].rechteck
    kreis = a.form_anlegen(em.FORM_KREIS, _bin_xy(v, (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), 8.0)
    a.auswahl_setzen([("form", kreis)])
    assert a.auswahl_paare() == [("form", kreis)]
    x, y = _bin_xy(v, r.x0, r.y0)
    v.setFocus()
    _klick(v, _vp(v, x - 30.0, y + 30.0))                          # weit neben dem Bin, kein Fach darunter
    assert a.auswahl_paare() == [] and a.fach_gewaehlt is None


# Prüfbilder

@pytest.mark.skipif(not os.environ.get("PASSTSCHO_PRUEFBILDER"), reason="nur mit PASSTSCHO_PRUEFBILDER")
def test_pruefbilder(ansicht, fenster):
    a = ansicht
    v = a.draufsicht
    ziel = Path(os.environ["PASSTSCHO_PRUEFBILDER"])
    ziel.mkdir(parents=True, exist_ok=True)
    a.hinzufuegen("klotz", -40.0, -35.0)
    try:
        for modus in (stil.MODUS_DUNKEL, stil.MODUS_HELL):
            fenster.farbmodus_anwenden(modus)
            QApplication.processEvents()
            for name, start, ende in (("links_rechts", (-78.0, 45.0), (38.0, 10.0)),
                                      ("rechts_links", (38.0, 10.0), (-78.0, 45.0))):
                a.auswahl_setzen([])
                _ziehen(v, _vp(v, *start), _vp(v, *ende), loslassen=False)
                QApplication.processEvents()
                assert v.grab().save(str(ziel / f"rahmen_{name}_{modus}.png"))
                _maus(v, QEvent.MouseButtonRelease, _vp(v, *ende), gedrueckt=Qt.NoButton)
                QApplication.processEvents()
                assert v.grab().save(str(ziel / f"rahmen_{name}_ergebnis_{modus}.png"))
            a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis), ("text", a.text), ("mulde", a.mulde)])
            a._reiter_zeigen(1)
            QApplication.processEvents()
            assert fenster.grab().save(str(ziel / f"gemischt_{modus}.png"))
    finally:
        fenster.farbmodus_anwenden(stil.MODUS_DUNKEL)
