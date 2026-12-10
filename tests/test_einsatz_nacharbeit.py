# SPDX-License-Identifier: GPL-3.0-or-later
"""Nacharbeit zu Block 93, 96 und 97 im Einsatz-Designer: Fehler, die Peter im echten Programm gefunden hat. Die Tests
laufen im gezeigten Hauptfenster mit Werkzeugen aus der Bibliothek und echten Mausereignissen (QTest)."""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from test_einsatz_gui import _feste_groesse as _feste_groesse_gui, _mm, _p  # noqa: F401
from test_einsatz_gui import ansicht, app, fenster, ordner  # noqa: F401


def _feste_groesse(a, breite=4, tiefe=3):
    """Wie in test_einsatz_gui, dazu Offset fest 1 mm: Fangpunkte und Koordinaten hier rechnen mit dem Offset vor dem
    10.12.2026 (Standard seitdem 0,5 mm)."""
    _feste_groesse_gui(a, breite, tiefe)
    a.eigenschaft_setzen("offset_mm", 1.0)


def _zentrum(v):
    return v.mapToScene(v.viewport().rect().center())


# Block 97a: Rechts-Ziehen in der Draufsicht

def _rechts_ziehen(v, start: QPoint, weg: QPoint, schritte: int) -> None:
    """Wie mit der echten Maus: viele kleine Bewegungen mit gedrückter rechter Taste."""
    QTest.mousePress(v.viewport(), Qt.RightButton, Qt.NoModifier, start)
    for i in range(1, schritte + 1):
        QTest.mouseMove(v.viewport(), start + weg * (i / schritte))
    QTest.mouseRelease(v.viewport(), Qt.RightButton, Qt.NoModifier, start + weg)


def test_rechts_ziehen_folgt_der_maus_bis_zum_loslassen(fenster, ansicht, app):
    fenster.show()
    QTest.qWaitForWindowExposed(fenster)
    a = ansicht
    _feste_groesse(a)
    a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    menues = []
    a.menue_abfrage = lambda texte: menues.append(texte) or None
    skala = v.transform().m11()
    vorher = _zentrum(v)
    start = QPoint(v.viewport().width() // 2, v.viewport().height() // 2)
    _rechts_ziehen(v, start, QPoint(-90, 60), 30)                    # 3 × 2 px je Schritt
    app.processEvents()
    nachher = _zentrum(v)
    # der Inhalt folgt der Maus über den ganzen Weg, nicht nur beim ersten Schritt
    assert nachher.x() - vorher.x() == pytest.approx(90 / skala, abs=2 / skala)
    assert nachher.y() - vorher.y() == pytest.approx(-60 / skala, abs=2 / skala)
    assert menues == []
    # bleibt nach dem nächsten Neuaufbau (Schritt im Einsatz) erhalten
    a.verschieben([a.einsatz.werkzeuge[0].id], 2.0, 0.0)
    app.processEvents()
    assert _zentrum(v).x() == pytest.approx(nachher.x(), abs=0.01)
    assert _zentrum(v).y() == pytest.approx(nachher.y(), abs=0.01)
    # Rechtsklick ohne Weg öffnet weiter das Menü
    _rechts_ziehen(v, start, QPoint(0, 0), 1)
    assert len(menues) == 1


# Block 97b: Mausrad zoomt um die Mausposition

def test_mausrad_zoomt_um_die_mausposition_draufsicht(fenster, ansicht, app):
    from conftest import rad_zoom_pruefen
    fenster.show()
    QTest.qWaitForWindowExposed(fenster)
    _feste_groesse(ansicht)
    ansicht.hinzufuegen("stab")
    app.processEvents()
    v = ansicht.draufsicht
    rad_zoom_pruefen(v, app)
    from werkzeugkontur.gui_ansicht import vom_benutzer_bewegt
    assert vom_benutzer_bewegt(v)


# Block 96a: Fang ab dem ersten Punkt

def _marke(v):
    from werkzeugkontur.gui_einsatz import FangMarke
    return [i for i in v.szene.items() if isinstance(i, FangMarke)]


def _vp(v, x, y) -> QPoint:
    return _mm(v, x, y).toPoint()


def _bewegen(v, punkt: QPoint, tasten=Qt.NoModifier) -> None:
    """Mausbewegung ohne Taste direkt an den Viewport zustellen; QTest.mouseMove geht in der vollen Suite gelegentlich
    verloren (wie `_bewegen` in test_schublade_gui)."""
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    QApplication.sendEvent(v.viewport(), QMouseEvent(QEvent.MouseMove, QPointF(punkt), v.viewport().mapToGlobal(
        QPointF(punkt)), Qt.NoButton, Qt.NoButton, tasten))


def _stab_ohne_auswahl(fenster, ansicht, app):
    """Stab im gezeigten Fenster, nichts gewählt: dann liegt kein Item mit eigenem Mauszeiger (Drehgriff) in der
    Szene, das Qt die Mausverfolgung einschalten ließe – wie nach dem Öffnen eines Einsatzes."""
    fenster.show()
    QTest.qWaitForWindowExposed(fenster)
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("stab")
    a.waehlen(None)
    app.processEvents()
    return a, pid, a.draufsicht


def test_erster_punkt_faengt_schon_beim_ueberfahren(fenster, ansicht, app):
    a, pid, v = _stab_ohne_auswahl(fenster, ansicht, app)
    f = v.linien_fangpunkte()
    unten = next(p for p in f if p[0] < -50.5 and p[1] < -10.5)        # Mitte der Rundung unten links
    oben = next(p for p in f if p[0] > 50.5 and p[1] > 10.5)
    QTest.keyClick(v, Qt.Key_L)
    assert v.linien_modus
    # nur überfahren, ohne Taste: die Marke zeigt den Fangpunkt schon vor dem ersten Klick
    nahe = _vp(v, unten[0] - 0.4, unten[1] - 0.3)
    _bewegen(v, nahe + QPoint(10, 0))
    _bewegen(v, nahe)
    app.processEvents()
    assert len(_marke(v)) == 1
    assert _marke(v)[0].pos().x() == pytest.approx(unten[0]) and -_marke(v)[0].pos().y() == pytest.approx(unten[1])
    # der Klick setzt den gefangenen Punkt
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, nahe)
    erster = v._linie_neu["punkte"][0]
    assert (erster.x(), -erster.y()) == pytest.approx(tuple(unten))
    # die Vorschau folgt der Maus ohne Taste, mit Marke am zweiten Fangpunkt
    _bewegen(v, _vp(v, oben[0] + 0.3, oben[1] + 0.2))
    app.processEvents()
    assert len(_marke(v)) == 1 and "mm" in v.winkel_text
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, _vp(v, oben[0] + 0.3, oben[1] + 0.2))
    QTest.keyClick(v, Qt.Key_Return)
    l = _p(a, pid).linien[0]
    assert a.linien_gueltig[l.id]
    # mit Alt weiter frei: keine Marke beim Überfahren
    QTest.keyClick(v, Qt.Key_L)
    _alt_bewegen(v, nahe)
    assert _marke(v) == []
    QTest.keyClick(v, Qt.Key_Escape)


def _alt_bewegen(v, punkt: QPoint) -> None:
    _bewegen(v, punkt, Qt.AltModifier)


def _zeichnen_frei(v, *punkte_mm) -> None:
    """Linie mit Alt (ohne Fang und Ausrichtung) zeichnen und mit Enter beenden."""
    QTest.keyClick(v, Qt.Key_L)
    for x, y in punkte_mm:
        QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.AltModifier, _vp(v, x, y))
    QTest.keyClick(v, Qt.Key_Return)


def _kante(a):
    """Umriss der Stabtasche (Zerlegung prüft darauf) im Bin: halbe Länge und halbe Breite."""
    import numpy as np
    from werkzeugkontur import einsatzmodell as em
    t = a.taschen_liste[0]
    u = t.nach_bin(em.zerlegung(t).umriss)
    return float(np.max(np.abs(u[:, 0]))), float(np.max(np.abs(u[:, 1])))


# Block 96b: Enden bleiben, wo sie gesetzt wurden; ein Ende auf der Kontur ist der Schnittpunkt

def _bin_punkte(a, pid):
    import numpy as np
    return a.taschen_liste[0].nach_bin(np.array(_p(a, pid).linien[0].punkte))


def _teile(a):
    from werkzeugkontur import einsatzmodell as em
    z = em.zerlegung(a.taschen_liste[0])
    return len(z.teile), len(z.teile_koerper)


def test_enden_knapp_innen_bleiben_und_teilen_trotzdem(fenster, ansicht, app):
    a, pid, v = _stab_ohne_auswahl(fenster, ansicht, app)
    _, halb_y = _kante(a)
    # quer, beide Enden 0,5 mm innen: gültig, zwei Teile, gespeichert wie gezeichnet
    _zeichnen_frei(v, (-20, -(halb_y - 0.5)), (-20, halb_y - 0.5))
    l = _p(a, pid).linien[0]
    assert a.linien_gueltig[l.id] and _teile(a) == (2, 2)
    pkt = _bin_punkte(a, pid)
    assert pkt[0][1] == pytest.approx(-(halb_y - 0.5), abs=0.3) and pkt[1][1] == pytest.approx(halb_y - 0.5, abs=0.3)
    a.rueckgaengig()
    # mit Knick in der Mitte: drei Punkte, wie gezeichnet, zwei Teile
    _zeichnen_frei(v, (10, -(halb_y - 0.5)), (20, 0), (10, halb_y - 0.5))
    l = _p(a, pid).linien[0]
    pkt = _bin_punkte(a, pid)
    assert a.linien_gueltig[l.id] and len(pkt) == 3 and _teile(a) == (2, 2)
    assert abs(pkt[0][1]) < halb_y and abs(pkt[2][1]) < halb_y
    a.rueckgaengig()
    # Enden außen bleiben, wo sie sind
    _zeichnen_frei(v, (0, -(halb_y + 4)), (0, halb_y + 4))
    pkt = _bin_punkte(a, pid)
    assert pkt[0][1] == pytest.approx(-(halb_y + 4), abs=0.3) and pkt[1][1] == pytest.approx(halb_y + 4, abs=0.3)


def test_linie_von_ecke_zu_ecke_gefangen_bleibt_und_teilt_in_zwei(fenster, ansicht, app):
    a, pid, v = _stab_ohne_auswahl(fenster, ansicht, app)
    f = v.linien_fangpunkte()
    unten = next(p for p in f if p[0] < -50.5 and p[1] < -10.5)        # Mitte der Rundung unten links
    oben = next(p for p in f if p[0] > 50.5 and p[1] > 10.5)
    QTest.keyClick(v, Qt.Key_L)
    for p, d in ((unten, -0.25), (oben, 0.25)):                      # knapp daneben, schräg nach außen
        _bewegen(v, _vp(v, p[0] + d, p[1] + d))
        QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, _vp(v, p[0] + d, p[1] + d))
    QTest.keyClick(v, Qt.Key_Return)
    l = _p(a, pid).linien[0]
    pkt = _bin_punkte(a, pid)
    assert pkt[0] == pytest.approx(unten, abs=1e-3) and pkt[1] == pytest.approx(oben, abs=1e-3)
    assert a.linien_gueltig[l.id] and _teile(a) == (2, 2)
    # auch von Rundungsanfang zu Rundungsanfang (unten links, oben rechts): gültig, zwei Teile
    a.rueckgaengig()
    links = next(p for p in f if p[0] < -50.5 and abs(p[1] + 10) < 0.01)
    rechts = next(p for p in f if p[0] > 50.5 and abs(p[1] - 10) < 0.01)
    QTest.keyClick(v, Qt.Key_L)
    for p in (links, rechts):
        _bewegen(v, _vp(v, p[0] + 0.2, p[1] + 0.2))
        QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, _vp(v, p[0] + 0.2, p[1] + 0.2))
    QTest.keyClick(v, Qt.Key_Return)
    pkt = _bin_punkte(a, pid)
    assert pkt[0] == pytest.approx(links, abs=1e-3) and pkt[1] == pytest.approx(rechts, abs=1e-3)
    assert a.linien_gueltig[_p(a, pid).linien[0].id] and _teile(a) == (2, 2)


def _winkel_ohne_auswahl(fenster, ansicht, app):
    """L-förmiges Werkzeug (60 × 50, Schenkel 20) aus der Bibliothek, wie die Backe am Griff eines Seitenschneiders:
    eine Innenecke, an der die Kontur abknickt."""
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment
    p = [(0.0, 0.0), (60.0, 0.0), (60.0, 20.0), (20.0, 20.0), (20.0, 50.0), (0.0, 50.0)]
    ansicht.bib.speichern(Eintrag("Winkel", Kontur([Segment(p[i], p[(i + 1) % 6], 0.0) for i in range(6)]),
                                  hoehe_mm=10.0, kennung="winkel"))
    fenster.show()
    QTest.qWaitForWindowExposed(fenster)
    a = ansicht
    _feste_groesse(a)
    pid = a.hinzufuegen("winkel")
    a.waehlen(None)
    app.processEvents()
    return a, pid, a.draufsicht


def test_schraege_linie_endet_auf_der_innenecke_zwei_teile(fenster, ansicht, app):
    import numpy as np
    a, pid, v = _winkel_ohne_auswahl(fenster, ansicht, app)
    t = a.taschen_liste[0]
    ecke = t.nach_bin(np.array([[21.0, 21.0]]))[0]                     # Innenecke der Tasche (1 mm Offset)
    f = v.linien_fangpunkte()
    abstand = np.hypot(*(f - ecke).T)
    assert abstand.min() < 0.1                                       # auf der gerechneten Kante, knapp an der Ecke
    ecke = f[int(np.argmin(abstand))]
    # schräg von unten außen auf die Ecke, gefangen; geradeaus weiter läge der andere Schenkel
    start = ecke + (19.0, -31.0)
    QTest.keyClick(v, Qt.Key_L)
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.AltModifier, _vp(v, *start))
    nahe = _vp(v, ecke[0] + 0.3, ecke[1] - 0.25)
    _bewegen(v, nahe)
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, nahe)
    QTest.keyClick(v, Qt.Key_Return)
    l = _p(a, pid).linien[0]
    pkt = _bin_punkte(a, pid)
    assert len(pkt) == 2 and pkt[1] == pytest.approx(ecke, abs=1e-3) and pkt[0] == pytest.approx(start, abs=0.3)
    assert a.linien_gueltig[l.id] and _teile(a) == (2, 2)
    # am Griff gezogen und wieder auf die Ecke gelassen: bleibt dort, weiter zwei Teile
    a.linie_waehlen(l.id)
    app.processEvents()
    griff = v.linien_griff_punkt(1).toPoint()
    weg = _vp(v, ecke[0] - 2, ecke[1] - 3)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, griff)
    for i in range(1, 7):
        QTest.mouseMove(v.viewport(), griff + (weg - griff) * (i / 6))
    for i in range(1, 7):
        QTest.mouseMove(v.viewport(), weg + (nahe - weg) * (i / 6))
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, nahe)
    pkt = _bin_punkte(a, pid)
    assert pkt[1] == pytest.approx(ecke, abs=1e-3)
    assert a.linien_gueltig[l.id] and _teile(a) == (2, 2)


def test_end_griff_knapp_innen_loslassen_bleibt_und_ist_gueltig(fenster, ansicht, app):
    a, pid, v = _stab_ohne_auswahl(fenster, ansicht, app)
    _, halb_y = _kante(a)
    lid = a.linie_anlegen([(-20, -25), (-20, 25)])
    a.linie_waehlen(lid)
    app.processEvents()
    start = v.linien_griff_punkt(1).toPoint()
    ziel = _vp(v, -20, halb_y - 0.5)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.AltModifier, start)
    for i in range(1, 9):
        QTest.mouseMove(v.viewport(), start + (ziel - start) * (i / 8))
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.AltModifier, ziel)
    assert a.linien_gueltig[lid] and _teile(a) == (2, 2)
    pkt = _bin_punkte(a, pid)
    assert pkt[0][1] == pytest.approx(-25, abs=0.01)
    assert halb_y - 1.0 < pkt[1][1] < halb_y                         # innen, nicht verlängert


def test_rechenlinie_ohne_zweite_kreuzung():
    """Modell: Enden auf der Kontur oder innen werden nur für die Rechnung bis knapp über die Kante geführt."""
    import numpy as np
    from werkzeugkontur import zonen as zg
    winkel = np.array([(0, 0), (60, 0), (60, 20), (20, 20), (20, 50), (0, 50)], dtype=float)
    # Ende auf der Innenecke, geradeaus läge der andere Schenkel: endet an der Ecke, zwei Teile
    r = zg.linie_rechnen(winkel, [(39, -11), (20, 20)])
    assert zg.gueltig(winkel, r) and len(zg.zerlegen(winkel, [r])) == 2
    assert np.hypot(*(r[0] - (39, -11))) < 1e-9 and min(np.hypot(*(r - (20, 20)).T)) < 1e-9
    assert np.max(np.hypot(*(r - (20, 20)).T)[-1:]) < 0.1
    # Außenecke, Strahl schräg hinaus: kein Wiedereintritt
    r = zg.linie_rechnen(winkel, [(30, 10), (60, 20)])
    assert zg.gueltig(winkel, r) and len(zg.zerlegen(winkel, [r])) == 2
    # Ende 0,03 mm neben der Kante gilt als auf ihr, Ende innen läuft bis zur ersten Kreuzung
    r = zg.linie_rechnen(winkel, [(10, 0.03), (10, 45)])
    assert zg.gueltig(winkel, r) and len(zg.zerlegen(winkel, [r])) == 2
    assert 50 <= r[-1][1] < 50.1 and -0.1 < r[0][1] <= 0
    # Ende innen im unteren Schenkel, Richtung Innenecke: endet dort, nicht im anderen Schenkel
    r = zg.linie_rechnen(winkel, [(40, 0.0), (30, 10)])
    assert zg.gueltig(winkel, r) and len(zg.zerlegen(winkel, [r])) == 2
    # außen bleibt unverändert
    assert np.array_equal(zg.linie_rechnen(winkel, [(10, -5), (10, 55)]), np.array([(10, -5), (10, 55)], float))


def test_linie_in_eigener_tasche_nicht_in_der_nachbartasche():
    """Modell: zwei Taschen übereinander mit Steg; das Ende knapp unter der Nachbartasche teilt nur die eigene."""
    import numpy as np
    from test_schnittlinie_fang import _bib, _taschen
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.einsatzmodell import Platzierung
    e, liste = _taschen(Platzierung("stab"), Platzierung("klotz", y_mm=26.0))
    stab = liste[0]
    oben = float(np.max(stab.nach_bin(em.zerlegung(stab).umriss)[:, 1]))
    l, p = em.linie_anlegen(e, _bib(), [(-10, -5), (-10, oben - 0.5)])
    liste = em.taschen(e, _bib())[0]
    assert p.kennung == "stab"
    assert liste[0].nach_bin(np.array(l.punkte)) == pytest.approx(np.array([(-10, -5), (-10, oben - 0.5)]), abs=1e-3)
    assert len(em.zerlegung(liste[0]).teile) == 2 and not em.zerlegung(liste[1]).geteilt
    # durchquert den Stab ganz, Anfang im Klotz daneben: hängt am Stab
    e, umgekehrt = _taschen(Platzierung("klotz", y_mm=26.0), Platzierung("stab"))
    klotz_unten = float(np.min(umgekehrt[0].nach_bin(em.zerlegung(umgekehrt[0]).umriss)[:, 1]))
    assert em.linie_anlegen(e, _bib(), [(-10.0, klotz_unten + 2.0), (-10.0, -20.0)])[1].kennung == "stab"



# Block 101: Werkzeugkontur orange, Ausschnitt grün, Legende; Fang nur auf der Ausschnittkontur

def _gruene_pixel(v) -> int:
    from werkzeugkontur.stil import farbe
    bild = v.viewport().grab().toImage()
    soll = farbe("ausschnitt")
    n = 0
    for y in range(0, bild.height(), 2):
        for x in range(0, bild.width(), 2):
            c = bild.pixelColor(x, y)
            if abs(c.red() - soll.red()) < 40 and abs(c.green() - soll.green()) < 40 and abs(c.blue() - soll.blue()) < 40:
                n += 1
    return n


def test_farben_und_legende_in_der_draufsicht(fenster, ansicht, app):
    from werkzeugkontur.stil import farbe
    a, pid, v = _stab_ohne_auswahl(fenster, ansicht, app)
    item = a.items[pid]
    # Offset 1 mm: Werkzeugkontur orange, Ausschnitt grün, im gezeichneten Bild zu sehen
    assert item.stift_werkzeug().color() == farbe("kontur")
    assert item.stift_ausschnitt().color() == farbe("ausschnitt")
    # Block 111: eigenes, satteres Grün und doppelt so dick wie bisher; gewählt mindestens genauso dick
    from werkzeugkontur.gui_einsatz import LINIE_AUSSCHNITT
    assert LINIE_AUSSCHNITT == pytest.approx(2.4) and farbe("ausschnitt") != farbe("erfolg")
    assert item.stift_ausschnitt().widthF() == pytest.approx(LINIE_AUSSCHNITT)
    assert _gruene_pixel(v) > 20
    # Legende unten links über der Draufsicht, klein, bleibt beim Zoomen und Schieben
    leg = v.legende
    assert leg.isVisible() and leg.parent() is v
    texte = dict((t, f) for f, t in leg.eintraege)
    assert texte["Werkzeugkontur"] == "kontur" and texte["Ausschnitt (Offset)"] == "ausschnitt"
    assert "Zu knapp" not in texte
    vp = v.viewport().geometry()
    assert leg.geometry().left() < vp.left() + 20 and leg.geometry().bottom() > vp.bottom() - 20
    assert leg.width() < vp.width() / 2 and leg.height() < vp.height() / 3
    from pathlib import Path
    ziel = Path(__file__).resolve().parent.parent / "pruefung" / "block101_farben.png"
    if ziel.parent.is_dir():
        v.grab().save(str(ziel))
    vorher = leg.geometry()
    from conftest import rad_zoom_pruefen
    rad_zoom_pruefen(v, app)
    _rechts_ziehen(v, QPoint(vp.width() // 2, vp.height() // 2), QPoint(40, -30), 10)
    assert leg.geometry() == vorher
    # Offset 0: die Werkzeugkontur ist der Ausschnitt und erscheint grün
    a.eigenschaft_setzen("offset_mm", 0.0)
    app.processEvents()
    item = a.items[pid]
    assert item.stift_werkzeug().color() == farbe("ausschnitt") and item.stift_ausschnitt().color() == farbe("ausschnitt")
    item.setSelected(True)
    assert item.stift_ausschnitt().widthF() >= LINIE_AUSSCHNITT
    # ohne Werkzeug keine Legende
    assert a.entfernen([pid])
    app.processEvents()
    assert not a.einsatz.werkzeuge and not leg.isVisible()


def test_vorschaubild_mit_denselben_farben():
    from PySide6.QtGui import QColor
    from test_schnittlinie_fang import _bib
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.gui_einsatz import draufsicht_bild
    from werkzeugkontur.stil import farbe
    e = em.Einsatz(breite=4, tiefe=3, groesse_automatisch=False, werkzeuge=[em.Platzierung("stab")])
    bild = draufsicht_bild(e, _bib(), 600)

    def zaehlen(name):
        soll = farbe(name)
        n = 0
        for y in range(bild.height()):
            for x in range(bild.width()):
                c = QColor(bild.pixelColor(x, y))
                if c.alpha() > 200 and all(abs(a - b) < 30 for a, b in zip(c.getRgb()[:3], soll.getRgb()[:3])):
                    n += 1
        return n
    assert zaehlen("ausschnitt") > 50                                # Ausschnittkontur grün
    # Block 111: doppelt so breit wie bis Block 110 (linie * 0,8): deutlich mehr grüne Pixel als orange Kontur
    assert zaehlen("ausschnitt") > zaehlen("kontur")


def test_fangpunkte_nur_auf_der_ausschnittkontur():
    """Mit Offset liegt kein Fangpunkt auf der Werkzeugkontur, auch nicht an einer Innenkontur; ohne Offset liegen
    sie auf ihr (dann ist sie der Ausschnitt)."""
    import numpy as np
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment, kontur_abtasten

    def rechteck(x0, y0, x1, y1):
        p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])
    bib = {"ring": Eintrag("Ring", rechteck(0, 0, 60, 30), innen=[rechteck(15, 8, 45, 22)], hoehe_mm=10.0,
                           kennung="ring")}
    for offset in (1.0, 2.5):
        e = em.Einsatz(breite=4, tiefe=3, groesse_automatisch=False, offset_mm=offset,
                       werkzeuge=[em.Platzierung("ring", 3.0, -2.0, drehung_grad=30.0)])
        liste = em.taschen(e, bib)[0]
        t = liste[0]
        f = em.linien_fangpunkte(liste)
        assert len(f) >= 4
        for k in [t.aussen, *t.innen]:
            rand = np.asarray(kontur_abtasten(k), dtype=float)
            _, abstand = em._naechste_auf_rand(f, rand)
            assert abstand.min() > t.rest_offset_mm - 0.2, (offset, abstand.min())
        kante = t.nach_bin(em.zerlegung(t).umriss)
        assert em._naechste_auf_rand(f, kante)[1].max() < 0.2       # alle auf der Ausschnittkontur
    e = em.Einsatz(breite=4, tiefe=3, groesse_automatisch=False, offset_mm=0.0, werkzeuge=[em.Platzierung("ring")])
    liste = em.taschen(e, bib)[0]
    f = em.linien_fangpunkte(liste)
    rand = np.asarray(kontur_abtasten(liste[0].aussen), dtype=float)
    assert len(f) == 4 and em._naechste_auf_rand(f, rand)[1].max() < 1e-6


# Block 103: Griffmulden

def _druck_zug(v, start: QPoint, ziel: QPoint, tasten=Qt.NoModifier, schritte: int = 8, loslassen: bool = True):
    """Linke Taste drücken, in kleinen Schritten ziehen (wie mit der echten Maus), loslassen."""
    QTest.mousePress(v.viewport(), Qt.LeftButton, tasten, start)
    for i in range(1, schritte + 1):
        QTest.mouseMove(v.viewport(), start + (ziel - start) * (i / schritte))
    if loslassen:
        QTest.mouseRelease(v.viewport(), Qt.LeftButton, tasten, ziel)


def test_griffe_runder_mulde_bei_kleinem_zoom_auseinander(fenster, ansicht, app):
    import math

    from werkzeugkontur import gui_ansicht
    from werkzeugkontur.gui_einsatz import MULDE_GRIFF_MIN_PX
    a, pid, v = _stab_ohne_auswahl(fenster, ansicht, app)
    id = a.mulde_anlegen((30, 0), (30, 0))                           # rund, 20 mm
    app.processEvents()
    gui_ansicht.zoomen(v, 0.12)                                      # weit weg: 20 mm sind wenige Pixel
    app.processEvents()
    assert 20 * v.transform().m11() < 2 * MULDE_GRIFF_MIN_PX
    pa, pm, pb = (v.mulden_griff_punkt(k) for k in ("a", "mitte", "b"))
    for p in (pa, pb):
        assert math.hypot(p.x() - pm.x(), p.y() - pm.y()) >= MULDE_GRIFF_MIN_PX - 0.5
    # der rechte Griff ist dort, wo er gezeichnet ist, und ändert die Größe, nicht die Lage
    vorher = a.mulden_liste[0]
    _druck_zug(v, pb.toPoint(), pb.toPoint() + QPoint(4, 0), Qt.AltModifier)
    nachher = next(m for m in a.mulden_liste if m.id == id)
    assert nachher.a == pytest.approx(vorher.a, abs=1e-6) and nachher.b[0] > vorher.b[0] + 1.0


def test_werkzeug_unter_der_mulde_mit_alt_greifen(fenster, ansicht, app):
    a, pid, v = _stab_ohne_auswahl(fenster, ansicht, app)
    id = a.mulde_anlegen((20, -25), (20, 25))                        # quer über den Stab, hängt an ihm
    a.waehlen(None)
    app.processEvents()
    auf_mulde = _vp(v, 20, 5)
    # ohne Alt: die Mulde
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, auf_mulde)
    assert a.mulde_gewaehlt == id and a.gewaehlt is None
    # mit Alt: das Werkzeug darunter, Ziehen verschiebt es samt Mulde
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.AltModifier, auf_mulde)
    assert a.gewaehlt == pid and a.mulde_gewaehlt is None
    x0 = _p(a, pid).x_mm
    _druck_zug(v, auf_mulde, auf_mulde + QPoint(40, 0), Qt.AltModifier)
    app.processEvents()
    assert _p(a, pid).x_mm > x0 + 5
    assert a.gewaehlt == pid
    m = next(m for m in a.mulden_liste if m.id == id)
    assert m.a[0] > 25                                               # verankert: wandert mit


def test_gesamtumriss_einer_gruppe_bleibt_beim_ziehen(fenster, ansicht, app):
    from werkzeugkontur.gui_einsatz import GruppenItem
    fenster.show()
    QTest.qWaitForWindowExposed(fenster)
    a = ansicht
    _feste_groesse(a)
    eins = a.hinzufuegen("klotz", 0, -20)
    zwei = a.hinzufuegen("klotz", 0, 20)
    a.mulde_anlegen((0, -20), (0, 20))
    a.waehlen(None)
    app.processEvents()
    v = a.draufsicht

    def gruppe():
        return next(i for i in v.szene.items() if isinstance(i, GruppenItem))
    # ein Werkzeug ziehen: der Umriss bleibt stehen, gestrichelt (gilt erst nach dem Loslassen neu)
    start = _vp(v, 15, -20)
    _druck_zug(v, start, start + QPoint(30, 0), loslassen=False)
    g = gruppe()
    assert g.isVisible() and g.veraltet and g.pen().style() == Qt.DashLine
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, start + QPoint(30, 0))
    a.rueckgaengig()
    app.processEvents()
    # beide gewählt: der Umriss zieht mit, durchgezogen
    a.items[eins].setSelected(True)
    a.items[zwei].setSelected(True)
    start = _vp(v, 15, -20)
    _druck_zug(v, start, start + QPoint(30, 0), loslassen=False)
    g = gruppe()
    assert g.isVisible() and not g.veraltet and g.pen().style() == Qt.SolidLine
    assert g.pos().x() == pytest.approx(30 / v.transform().m11(), abs=1.5 / v.transform().m11())
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, start + QPoint(30, 0))
    app.processEvents()
    assert gruppe().isVisible() and gruppe().pos().x() == 0



def test_gruppenumriss_nimmt_keine_maus_an_und_liegt_ueber_dem_bin(app):
    """Block 101a: Maus und Ebene gelten von Anfang an, nicht erst nach dem ersten Ziehen."""
    from PySide6.QtGui import QPainterPath

    from werkzeugkontur.gui_einsatz import GruppenItem
    g = GruppenItem(QPainterPath(), ["a", "b"], False)
    assert g.acceptedMouseButtons() == Qt.NoButton and g.zValue() == 1
    g.veraltet_setzen(True)
    g.veraltet_setzen(False)
    assert g.acceptedMouseButtons() == Qt.NoButton and g.zValue() == 1


def test_gruppe_hin_und_zurueck_gezogen_umriss_wieder_an_seinem_platz(fenster, ansicht, app):
    """Block 101a: zurück auf den Startpixel gezogen und losgelassen ist nichts bewegt; der Gesamtumriss steht wieder
    an seinem Platz und ist durchgezogen, ob die ganze Gruppe oder nur ein Werkzeug gezogen wurde."""
    from werkzeugkontur.gui_einsatz import GruppenItem
    fenster.show()
    QTest.qWaitForWindowExposed(fenster)
    a = ansicht
    _feste_groesse(a)
    eins = a.hinzufuegen("klotz", 0, -20)
    zwei = a.hinzufuegen("klotz", 0, 20)
    a.mulde_anlegen((0, -20), (0, 20))
    a.waehlen(None)
    app.processEvents()
    v = a.draufsicht

    def gruppe():
        return next(i for i in v.szene.items() if isinstance(i, GruppenItem))
    schritte = len(a.verlauf._zurueck)
    for beide in (True, False):
        a.waehlen(None)
        if beide:
            a.items[eins].setSelected(True)
            a.items[zwei].setSelected(True)
        app.processEvents()
        start = _vp(v, 15, -20)
        _druck_zug(v, start, start + QPoint(30, 0), loslassen=False)
        assert gruppe().pos().x() != 0 if beide else gruppe().veraltet
        for i in range(1, 9):                                        # mit gedrückter Taste zurück
            QTest.mouseMove(v.viewport(), start + QPoint(30, 0) * (1 - i / 8))
        QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
        app.processEvents()
        g = gruppe()
        assert g.pos().x() == 0 and not g.veraltet and g.pen().style() == Qt.SolidLine, beide
        assert all(t.ohne_tasche for t in (a.items[eins], a.items[zwei]))
        if not beide:                                                # Drehgriff am gewählten Werkzeug, nicht versetzt
            assert v.griff is not None and v.griff.pos() == v.griff.anker
        assert len(a.verlauf._zurueck) == schritte


# Block 93a: Taschenboden zweifarbig im Seitenfeld des Einsatzes

def test_farbboden_im_seitenfeld_schaltet_die_globale_einstellung(fenster, ansicht, app, tmp_path):
    import json
    from dataclasses import replace

    from werkzeugkontur.gui_optionen import OptionenDialog
    fenster.show()
    QTest.qWaitForWindowExposed(fenster)
    a = ansicht
    _feste_groesse(a)
    a.hinzufuegen("stab")
    app.processEvents()
    assert fenster.optionen.standard_drucker.zweifarbig
    k, feld, spiel = a.auswahl_farbboden, a.feld_farbschicht, a.feld_spiel
    a.inspektor_reiter.knoepfe[0].click()                            # Block 116: Reiter „Einsatz“, Gruppe Taschen
    a.gruppen["taschen"].setAufgeklappt(True, merken=False)
    app.processEvents()
    assert k.isVisibleTo(a) and k.isEnabled() and k.art() == "aus" and not feld.isEnabled() and not spiel.isEnabled()

    def stufe(art):                                                  # wie eine Wahl mit der Maus
        k.setCurrentIndex(k.findData(art))
        k.activated.emit(k.currentIndex())

    steuerung = a.vorschau.steuerung
    schritte = len(a.verlauf._zurueck)
    generation = steuerung._generation
    stufe("zweifarbig")
    # global geändert, gespeichert, auf den offenen Einsatz übertragen, Vorschau rechnet mit Farbschicht neu
    assert feld.isEnabled() and not spiel.isEnabled()
    assert fenster.optionen.boden_farbig
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert gespeichert["boden_farbig"] is True and gespeichert["farbboden"] == "zweifarbig"
    assert a.einsatz.boden_farbig
    assert steuerung._generation > generation and steuerung._auftrag[0].boden_farbig
    assert len(a.verlauf._zurueck) == schritte                       # kein Schritt im Einsatz
    # Dicke ebenso
    feld.setValue(0.8)
    assert fenster.optionen.farbschicht_mm == pytest.approx(0.8) and a.einsatz.farbschicht_mm == pytest.approx(0.8)
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert gespeichert["farbschicht_mm"] == pytest.approx(0.8)
    # Block 131: „als Einlage“ mit Spiel, gespeichert und am Einsatz
    generation = steuerung._generation
    stufe("einlage")
    assert spiel.isEnabled() and feld.isEnabled() and a.einsatz.boden_einlage and not a.einsatz.boden_farbig
    spiel.setValue(0.2)
    assert fenster.optionen.einlage_spiel_mm == pytest.approx(0.2) and a.einsatz.einlage_spiel_mm == pytest.approx(0.2)
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert gespeichert["farbboden"] == "einlage" and gespeichert["einlage_spiel_mm"] == pytest.approx(0.2)
    assert steuerung._generation > generation and steuerung._auftrag[0].boden_einlage
    assert len(a.verlauf._zurueck) == schritte
    # der Optionen-Dialog zeigt denselben Wert
    dialog = OptionenDialog(fenster.optionen, fenster)
    assert dialog.auswahl_farbboden.art() == "einlage" and dialog.feld_farbschicht.value() == pytest.approx(0.8)
    assert dialog.feld_spiel.value() == pytest.approx(0.2) and dialog.feld_spiel.isEnabled()
    dialog.close()
    # über die Optionen geändert: die Auswahl folgt, die Vorschau rechnet neu
    generation = steuerung._generation
    assert fenster.optionen_anwenden(fenster.optionen.mit_bodenart("aus"))
    assert k.art() == "aus" and not a.einsatz.farbschicht_vorhanden and steuerung._generation > generation
    # einfarbiger Standarddrucker: „mitgedruckt“ gesperrt, Grund am Eintrag; „als Einlage“ geht weiter
    mk3s = next(i for i, d in enumerate(fenster.optionen.drucker) if not d.zweifarbig)
    assert fenster.optionen_anwenden(replace(fenster.optionen, standard=mk3s))
    eintrag = k.model().item(k.findData("zweifarbig"))
    assert not eintrag.isEnabled() and k.isEnabled()
    assert "einfarbig" in eintrag.toolTip() and fenster.optionen.standard_drucker.anzeige in eintrag.toolTip()
    stufe("einlage")
    assert a.einsatz.boden_einlage and fenster.optionen.bodenart == "einlage"
    # gespeichert „mitgedruckt“ auf dem einfarbigen Drucker: steht da, wirkt nicht; Warnung, Dicke gesperrt (Block 131)
    assert fenster.optionen_anwenden(fenster.optionen.mit_bodenart("zweifarbig"))
    warnung = k.warnung
    assert k.art() == "zweifarbig" and k.wirkungslos() and not a.einsatz.farbschicht_vorhanden
    assert warnung.isVisibleTo(a) and fenster.optionen.standard_drucker.anzeige in warnung.text()
    assert warnung.property("rolle") == "warnung" and not feld.isEnabled()
    dialog = OptionenDialog(fenster.optionen, fenster)
    assert dialog.auswahl_farbboden.art() == "zweifarbig" and not dialog.auswahl_farbboden.warnung.isHidden()
    assert not dialog.feld_farbschicht.isEnabled() and dialog.feld_spiel.isEnabled()
    dialog.close()
