# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 141 Spur B: dauerhafte Gruppen im Einsatz (Lastenheft der Suite S106). Gruppieren und Auflösen per Taste
und Menü, Speichern und Laden (auch alte Dateien und fehlende Mitglieder), Klick wählt die Gruppe, Ziehen und Pfeile
verschieben sie in einem Schritt, Doppelklick ins Mitglied und zurück, Strg+Klick und Auswahlrahmen fangen die ganze
Gruppe, flaches Verschmelzen, Auflösen unter zwei Mitgliedern, Anordnen hält die Gruppe starr, Duplikat und Raster
sind Gruppen, der Rahmen steht nur in der Draufsicht, Zapfen bekommen stabile Kennungen, Wand-Doppelklick im
Fächer-Bin bleibt.

Prüfbilder (Rahmen ungewählt, gewählt, im Mitglied; Dunkel und Hell) nur mit PASSTSCHO_PRUEFBILDER."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import anordnen as an
from werkzeugkontur import brep_dienst, pipeline, stil
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_einsatz import GRUPPENRAHMEN_ABSTAND_MM, GruppenRahmen, vorschau_schreiben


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
    Griffmulde von (15, −10) nach (30, −10). Nichts gewählt, keine Gruppe."""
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
    return a


def _maus(v, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    e = QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)), knopf, gedrueckt, tasten)
    QApplication.sendEvent(v.viewport(), e)


def _vp(v, x, y) -> QPointF:
    return QPointF(v.mapFromScene(QPointF(x, -y)))


def _ziehen(v, start, ziel, schritte=6, tasten=Qt.NoModifier):
    start, ziel = QPointF(start), QPointF(ziel)
    _maus(v, QEvent.MouseButtonPress, start, tasten=tasten)
    for i in range(1, schritte + 1):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * i / schritte, Qt.NoButton, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=tasten)


def _klick(v, punkt, tasten=Qt.NoModifier, doppelt=False):
    _maus(v, QEvent.MouseButtonPress, punkt, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=tasten)
    if doppelt:
        _maus(v, QEvent.MouseButtonDblClick, punkt, tasten=tasten)
        _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=tasten)
    QApplication.processEvents()


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


def _gruppe(a, *paare):
    a.auswahl_setzen(list(paare))
    kennung = a.gruppieren()
    assert kennung is not None
    return kennung


def _mitglieder(a):
    return [sorted(g.mitglieder) for g in a.einsatz.gruppen]


# Gruppieren und Auflösen

def test_gruppieren_und_aufloesen_per_taste(ansicht):
    a = ansicht
    v = a.draufsicht
    a.auswahl_setzen([("tasche", a.stab), ("form", a.kreis)])
    QTest.keyClick(v, Qt.Key_G, Qt.ControlModifier)
    assert _mitglieder(a) == [sorted([("tasche", a.stab), ("form", a.kreis)])]
    assert _schritte(a)[-1] == "Gruppieren"
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    assert a._gruppe_genau() == a.einsatz.gruppen[0].id
    QTest.keyClick(v, Qt.Key_G, Qt.ControlModifier | Qt.ShiftModifier)
    assert a.einsatz.gruppen == [] and _schritte(a)[-1] == "Gruppe auflösen"
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}       # bleibt gewählt
    a.rueckgaengig()
    assert len(a.einsatz.gruppen) == 1
    a.rueckgaengig()
    assert a.einsatz.gruppen == []


def test_gruppieren_und_aufloesen_per_menue(ansicht):
    a = ansicht
    a.auswahl_setzen([("form", a.kreis), ("text", a.text)])
    aktionen = a.menue_aktionen(("form", a.kreis))
    assert aktionen == [a.aktion_gruppieren, None, a.aktion_duplizieren, None, a.aktion_entfernen]
    assert a.aktion_gruppieren.shortcut().toString() == "Ctrl+G"
    assert a.aktion_gruppe_aufloesen.shortcut().toString() == "Ctrl+Shift+G"
    a.aktion_gruppieren.trigger()
    assert len(a.einsatz.gruppen) == 1
    # Rechtsklick auf ein Mitglied, nichts gewählt: die Gruppe wird gewählt, Menü der Gruppe
    a.auswahl_setzen([])
    aktionen = a.menue_aktionen(("text", a.text))
    assert set(a.auswahl_paare()) == {("form", a.kreis), ("text", a.text)}
    assert aktionen == [a.aktion_gruppe_aufloesen, None, a.aktion_duplizieren, None, a.aktion_entfernen]
    a.aktion_gruppe_aufloesen.trigger()
    assert a.einsatz.gruppen == []
    # reine Werkzeugauswahl: wie bisher plus „Gruppieren“
    klotz = a.hinzufuegen("klotz", -40.0, -30.0)
    a.auswahl_setzen([("tasche", a.stab), ("tasche", klotz)])
    aktionen = a.menue_aktionen(("tasche", a.stab))
    assert a.menue_ausrichten in aktionen and a.aktion_links in aktionen and a.aktion_gruppieren in aktionen


def test_seite_gruppe(ansicht):
    a = ansicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis), ("text", a.text))
    a._reiter_zeigen(1)
    QApplication.processEvents()
    assert a.label_mehrfach.text() == "Gruppe mit 3 Elementen"
    assert "1 Werkzeug" in a.label_mehrfach_info.text() and "1 Form" in a.label_mehrfach_info.text()
    assert a.knopf_gruppe_aufloesen.isVisibleTo(a) and not a.knopf_gruppieren.isVisibleTo(a)
    assert "Doppelklick" in a.label_mehrfach_hinweis.text()
    # Gruppe samt weiterem Element: „Mehrere“ mit beiden Knöpfen
    a.auswahl_setzen([("tasche", a.stab), ("mulde", a.mulde)])
    assert a.label_mehrfach.text() == "4 Elemente gewählt"
    assert a.knopf_gruppe_aufloesen.isVisibleTo(a) and a.knopf_gruppieren.isVisibleTo(a)
    a.knopf_gruppe_aufloesen.click()
    assert a.einsatz.gruppen == []


def test_verschmelzen_beim_gruppieren(ansicht):
    a = ansicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    a.auswahl_setzen([("form", a.kreis), ("text", a.text)])            # Kreis zieht die Gruppe mit
    assert len(a.auswahl_paare()) == 3
    a.gruppieren()
    assert _mitglieder(a) == [sorted([("tasche", a.stab), ("form", a.kreis), ("text", a.text)])]


def test_aufloesen_unter_zwei_mitgliedern(ansicht):
    a = ansicht
    _gruppe(a, ("form", a.kreis), ("text", a.text))
    a.gruppe_betreten(("text", a.text))
    assert a.auswahl_paare() == [("text", a.text)]
    a.aktion_entfernen.trigger()
    assert not a.einsatz.beschriftungen and a.einsatz.gruppen == []          # im selben Schritt aufgelöst
    a.rueckgaengig()
    assert _mitglieder(a) == [sorted([("form", a.kreis), ("text", a.text)])]
    # Entfernen der Gruppe entfernt alle Mitglieder
    a.auswahl_setzen([("form", a.kreis)])
    assert len(a.auswahl_paare()) == 2
    a.aktion_entfernen.trigger()
    assert not a.einsatz.formen and not a.einsatz.beschriftungen and a.einsatz.gruppen == []


# Speichern und Laden

def test_speichern_laden_rundlauf(tmp_path):
    e = em.Einsatz(zapfen=[(1.0, 2.0), (3.0, 4.0)])
    e.formen.append(em.Form(em.FORM_KREIS, 10.0, 10.0, 5.0, 5.0))
    e.beschriftungen.append(em.Text("A", 20.0, 20.0))
    assert e.zapfen_ids == ["z1", "z2"]
    assert "gruppen" not in e.nach_json() and "zapfen_ids" not in e.nach_json()
    g = em.gruppe_anlegen(e, [("form", e.formen[0].id), ("text", e.beschriftungen[0].id), ("zapfen", "z2")])
    pfad = em.speichern(e, tmp_path / "e.json")
    d = em.laden(pfad)
    assert [(x.id, x.mitglieder) for x in d.gruppen] == [(g.id, g.mitglieder)]
    assert d.zapfen_ids == ["z1", "z2"] and d.nach_json() == e.nach_json()
    # ohne Zapfen in Gruppen keine Kennungen im JSON
    e2 = em.Einsatz.aus_json(e.nach_json())
    e2.gruppen[0].mitglieder = [m for m in e2.gruppen[0].mitglieder if m[0] != "zapfen"]
    assert "zapfen_ids" not in e2.nach_json() and "gruppen" in e2.nach_json()


def test_speichern_oeffnen_in_der_oberflaeche(ansicht, tmp_path):
    a = ansicht
    v = a.draufsicht
    kennung = _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    pfad = a.speichern(tmp_path / "gruppe.json")
    assert a.neu(fragen=False) and a.einsatz.gruppen == []
    assert a.oeffnen(pfad)
    assert [g.id for g in a.einsatz.gruppen] == [kennung] and not a.geaendert
    assert kennung in v.gruppen_rahmen and a.auswahl_paare() == []
    _klick(v, _vp(v, 40.0, 30.0))
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}


def test_alte_datei_und_fehlendes_mitglied():
    e = em.Einsatz()
    e.formen += [em.Form(em.FORM_KREIS, 10.0, 10.0, 5.0, 5.0), em.Form(em.FORM_KREIS, 30.0, 10.0, 5.0, 5.0)]
    alt = e.nach_json()
    assert "gruppen" not in alt
    assert em.Einsatz.aus_json(alt).gruppen == []
    a, b = e.formen[0].id, e.formen[1].id
    d = dict(alt, gruppen=[{"id": "g1", "mitglieder": [["form", a], ["form", b], ["tasche", "weg"]]},
                           {"id": "g2", "mitglieder": [["form", a], ["zapfen", "z9"]]},      # a schon in g1
                           {"id": "g3", "mitglieder": "kaputt"}, "unsinn"])
    geladen = em.Einsatz.aus_json(d)
    assert [(g.id, g.mitglieder) for g in geladen.gruppen] == [("g1", [("form", a), ("form", b)])]
    # bleibt nur eines, löst sich die Gruppe still auf
    d["gruppen"] = [{"id": "g1", "mitglieder": [["form", a], ["tasche", "weg"]]}]
    assert em.Einsatz.aus_json(d).gruppen == []


def test_zapfen_kennungen_abwaertskompatibel(ansicht, fenster):
    a = ansicht
    d = em.Einsatz(zapfen=[(0.0, 0.0), (5.0, 5.0)]).nach_json()
    assert "zapfen_ids" not in d and em.Einsatz.aus_json(d).zapfen_ids == ["z1", "z2"]
    d["zapfen_ids"] = ["z1"]                                   # passt nicht: neu vergeben
    assert em.Einsatz.aus_json(d).zapfen_ids == ["z1", "z2"]
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    assert a.zapfen_setzen((-55.0, 25.0)) == 0                 # im Stab
    a.hinzufuegen("klotz", 55.0, -10.0)
    assert a.zapfen_setzen((55.0, -10.0)) == 1                 # im Klotz
    _gruppe(a, ("form", a.kreis), ("zapfen", 1))
    kennung = a.einsatz.zapfen_ids[1]
    assert ("zapfen", kennung) in a.einsatz.gruppen[0].mitglieder
    a.zapfen_entfernen(0)                                      # Index rückt nach, die Kennung bleibt
    assert a.einsatz.zapfen_ids == [kennung] and ("zapfen", kennung) in a.einsatz.gruppen[0].mitglieder
    a.auswahl_setzen([("form", a.kreis)])
    assert set(a.auswahl_paare()) == {("form", a.kreis), ("zapfen", 0)}
    # Zapfen der Gruppe wandert beim Verschieben mit
    a._pfeil(1.0, 0.0)
    assert a.einsatz.zapfen[0] == pytest.approx((56.0, -10.0))
    roh = em.Einsatz.aus_json(a.einsatz.nach_json())
    assert roh.zapfen_ids == [kennung]


# Klick, Ziehen, Pfeile

def test_klick_waehlt_gruppe(ansicht):
    a = ansicht
    v = a.draufsicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    a.auswahl_setzen([])
    _klick(v, _vp(v, 40.0, 30.0))
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    _klick(v, _vp(v, 0.0, -45.0))                              # daneben: nichts
    assert a.auswahl_paare() == []
    _klick(v, _vp(v, -40.0, 25.0))                             # Werkzeug
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    assert v.gruppe_aktiv() and not v._form_griffe and v.griff is None       # keine Griffe
    a.waehlen(a.stab)                                          # Wählen aus der Liste: ebenfalls die Gruppe
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}


def test_ziehen_verschiebt_gruppe_ein_schritt(ansicht):
    a = ansicht
    v = a.draufsicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    a.auswahl_setzen([])
    n = len(_schritte(a))
    p0 = a.einsatz.platzierung(a.stab)
    vorher = (p0.x_mm, p0.y_mm, a.einsatz.formen[0].x_mm, a.einsatz.formen[0].y_mm)
    _ziehen(v, _vp(v, 40.0, 30.0), _vp(v, 50.0, 25.0), tasten=Qt.AltModifier)    # Alt: frei
    p = a.einsatz.platzierung(a.stab)
    f = a.einsatz.formen[0]
    dx, dy = p.x_mm - vorher[0], p.y_mm - vorher[1]
    assert dx == pytest.approx(10.0, abs=0.3) and dy == pytest.approx(-5.0, abs=0.3)
    assert (f.x_mm - vorher[2], f.y_mm - vorher[3]) == pytest.approx((dx, dy), abs=1e-3)
    assert len(_schritte(a)) == n + 1
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    assert a.einsatz.platzierung(a.stab).drehung_grad == 0.0


def test_pfeil_verschiebt_gruppe(ansicht):
    a = ansicht
    v = a.draufsicht
    klotz = a.hinzufuegen("klotz", -40.0, -30.0)
    _gruppe(a, ("tasche", a.stab), ("tasche", klotz))          # nur Werkzeuge
    n = len(_schritte(a))
    QTest.keyClick(v, Qt.Key_Right)
    assert a.einsatz.platzierung(a.stab).x_mm == pytest.approx(-39.0)
    assert a.einsatz.platzierung(klotz).x_mm == pytest.approx(-39.0)
    assert len(_schritte(a)) == n + 1
    # Drehen und Spiegeln gehen bei einer Gruppe nicht
    QTest.keyClick(v, Qt.Key_R)
    QTest.keyClick(v, Qt.Key_S)
    assert a.einsatz.platzierung(a.stab).drehung_grad == 0.0 and not a.einsatz.platzierung(a.stab).gespiegelt
    assert len(_schritte(a)) == n + 1


def test_werkzeuggruppe_ziehen_und_duplizieren(ansicht):
    a = ansicht
    v = a.draufsicht
    klotz = a.hinzufuegen("klotz", -40.0, -30.0)
    _gruppe(a, ("tasche", a.stab), ("tasche", klotz))
    a.auswahl_setzen([])
    n = len(_schritte(a))
    _ziehen(v, _vp(v, -40.0, -30.0), _vp(v, -30.0, -30.0), tasten=Qt.AltModifier)
    assert a.einsatz.platzierung(a.stab).x_mm == pytest.approx(-30.0, abs=0.3)
    assert a.einsatz.platzierung(klotz).x_mm == pytest.approx(-30.0, abs=0.3)
    assert len(_schritte(a)) == n + 1
    a.aktion_duplizieren.trigger()
    assert len(a.einsatz.werkzeuge) == 4 and len(a.einsatz.gruppen) == 2


# Doppelklick ins Mitglied

def test_doppelklick_ins_mitglied_und_zurueck(ansicht):
    a = ansicht
    v = a.draufsicht
    kennung = _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    a.auswahl_setzen([])
    _klick(v, _vp(v, 40.0, 30.0), doppelt=True)
    assert a.gruppe_betreten_kennung == kennung and a.auswahl_paare() == [("form", a.kreis)]
    assert a.form_gewaehlt == a.kreis and v._form_griffe                # Griffe des Einzelelements
    # Ziehen bewegt nur das Mitglied
    stab_x = a.einsatz.platzierung(a.stab).x_mm
    _ziehen(v, _vp(v, 40.0, 30.0), _vp(v, 45.0, 30.0), tasten=Qt.AltModifier)
    assert a.einsatz.formen[0].x_mm == pytest.approx(45.0, abs=0.3)
    assert a.einsatz.platzierung(a.stab).x_mm == stab_x
    assert a.gruppe_betreten_kennung == kennung
    # Rechtsklick-Menü des Einzelelements
    assert a.aktion_gruppieren not in a.menue_aktionen(("form", a.kreis))
    assert a.auswahl_paare() == [("form", a.kreis)]
    # anderes Mitglied derselben Gruppe: bleibt drin
    _klick(v, _vp(v, -40.0, 25.0))
    assert a.auswahl_paare() == [("tasche", a.stab)] and a.gruppe_betreten_kennung == kennung
    # Esc wählt wieder die ganze Gruppe
    QTest.keyClick(v, Qt.Key_Escape)
    assert a.gruppe_betreten_kennung is None
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    # wieder hinein: Klick daneben wählt wieder die ganze Gruppe, erst der zweite leert die Auswahl
    _klick(v, _vp(v, 45.0, 30.0), doppelt=True)
    assert a.gruppe_betreten_kennung == kennung
    _klick(v, _vp(v, 0.0, -45.0))
    assert a.gruppe_betreten_kennung is None
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    _klick(v, _vp(v, 0.0, -45.0))
    assert a.auswahl_paare() == []
    _klick(v, _vp(v, 45.0, 30.0))
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}


# Strg+Klick und Auswahlrahmen

def test_strg_klick_schaltet_ganze_gruppe(ansicht):
    a = ansicht
    v = a.draufsicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    a.auswahl_setzen([("text", a.text)])
    _klick(v, _vp(v, 40.0, 30.0), tasten=Qt.ControlModifier)
    assert set(a.auswahl_paare()) == {("text", a.text), ("tasche", a.stab), ("form", a.kreis)}
    _klick(v, _vp(v, -40.0, 25.0), tasten=Qt.ControlModifier)
    assert a.auswahl_paare() == [("text", a.text)]
    _klick(v, _vp(v, -40.0, 25.0), tasten=Qt.ControlModifier)
    assert set(a.auswahl_paare()) == {("text", a.text), ("tasche", a.stab), ("form", a.kreis)}


def test_rahmen_faengt_ganze_gruppe(ansicht):
    a = ansicht
    v = a.draufsicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    a.auswahl_setzen([])
    # links → rechts ganz um den Kreis (35 bis 45 × 25 bis 35): der Stab kommt mit
    _ziehen(v, _vp(v, 30.0, 40.0), _vp(v, 50.0, 20.0))
    assert set(a.auswahl_paare()) == {("tasche", a.stab), ("form", a.kreis)}
    # links → rechts, der Kreis nur angeschnitten: nichts von der Gruppe
    a.auswahl_setzen([])
    _ziehen(v, _vp(v, 38.0, 40.0), _vp(v, 50.0, 20.0))
    assert a.auswahl_paare() == []


# Anordnen

def test_anordnen_haelt_gruppe_starr(ansicht):
    a = ansicht
    klotz = a.hinzufuegen("klotz", 40.0, -20.0)
    a.einsatz.platzierung(klotz).drehung_grad = 30.0
    _gruppe(a, ("tasche", a.stab), ("tasche", klotz), ("form", a.kreis))
    a.hinzufuegen("klotz", 60.0, 40.0)                         # einzeln, weit weg: Anordnen lohnt
    a.schalter_groesse.setChecked(True)
    e = a.einsatz
    vorher = {p.id: (p.x_mm, p.y_mm, p.drehung_grad) for p in e.werkzeuge}
    kreis0 = (e.formen[0].x_mm, e.formen[0].y_mm)
    assert a.anordnen()
    e = a.einsatz
    nachher = {p.id: (p.x_mm, p.y_mm, p.drehung_grad) for p in e.werkzeuge}
    dx, dy = nachher[a.stab][0] - vorher[a.stab][0], nachher[a.stab][1] - vorher[a.stab][1]
    assert abs(dx) + abs(dy) > 1.0                             # die Gruppe ist wirklich gewandert
    assert nachher[klotz] == pytest.approx((vorher[klotz][0] + dx, vorher[klotz][1] + dy, 30.0), abs=1e-3)
    assert nachher[a.stab][2] == 0.0
    assert (e.formen[0].x_mm, e.formen[0].y_mm) == pytest.approx((kreis0[0] + dx, kreis0[1] + dy), abs=1e-3)
    assert len(e.gruppen) == 1


def test_anordnen_modell_starr():
    """Ohne Oberfläche: `anordnen._teile` macht aus einer Gruppe ein Teil ohne Drehung."""
    eintraege = {"stab": Eintrag("Stab", _rechteck(60, 24), hoehe_mm=10.0, kennung="stab"),
                 "klotz": Eintrag("Klotz", _rechteck(30, 20), hoehe_mm=8.0, kennung="klotz")}
    e = em.Einsatz(breite=4, tiefe=3, groesse_automatisch=False)
    e.werkzeuge = [em.Platzierung("stab", -40.0, 25.0), em.Platzierung("klotz", 40.0, -25.0),
                   em.Platzierung("klotz", 0.0, 0.0)]
    em.gruppe_anlegen(e, [("tasche", e.werkzeuge[0].id), ("tasche", e.werkzeuge[1].id)])
    teile = an._teile(e, eintraege, 1)
    gruppe = [t for t in teile if t.weitere]
    assert len(teile) == 2 and len(gruppe) == 1
    assert all(l.winkel is None for l in gruppe[0].lagen)


# Duplikat und Raster

def test_duplikat_ist_gruppe(ansicht):
    a = ansicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis), ("mulde", a.mulde))
    QTest.keyClick(a.draufsicht, Qt.Key_D, Qt.ControlModifier)
    assert len(a.einsatz.gruppen) == 2
    neu = a.einsatz.gruppen[1]
    assert {art for art, _k in neu.mitglieder} == {"tasche", "form", "mulde"}
    assert set(a.auswahl_paare()) == set(neu.mitglieder) and a._gruppe_genau() == neu.id
    a.rueckgaengig()
    assert len(a.einsatz.gruppen) == 1


def test_raster_wird_gruppe(ansicht):
    a = ansicht
    ids = a.raster_anlegen(em.FORM_KREIS, 6.0, None, 3, 2)
    assert len(ids) == 6
    assert _mitglieder(a) == [sorted(("form", i) for i in ids)]
    assert set(a.auswahl_paare()) == {("form", i) for i in ids}
    assert a._gruppe_genau() == a.einsatz.gruppen[0].id
    assert a.gruppe_aufloesen()
    assert a.einsatz.gruppen == [] and len(a.einsatz.formen) == 7
    # nur eine Form: keine Gruppe
    a.raster_anlegen(em.FORM_KREIS, 6.0, None, 1, 1)
    assert a.einsatz.gruppen == []


# Rahmen: nur Draufsicht

def test_rahmen_in_der_draufsicht(ansicht):
    a = ansicht
    v = a.draufsicht
    kennung = _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    r = v.gruppen_rahmen[kennung]
    assert isinstance(r, GruppenRahmen) and r.shape().isEmpty()
    assert r.pen().style() == Qt.SolidLine and r.pen().color().name() == stil.FARBEN["gruppe"]
    huelle = v._rahmen_pfad(a.items[a.stab]).boundingRect().united(
        v._rahmen_pfad(a.form_items[a.kreis]).boundingRect())
    a_mm = GRUPPENRAHMEN_ABSTAND_MM
    assert r.rect() == huelle.adjusted(-a_mm, -a_mm, a_mm, a_mm)
    a.auswahl_setzen([])
    assert v.gruppen_rahmen[kennung].pen().style() == Qt.DashLine
    # Klick in den Rahmen neben die Mitglieder trifft den Rahmen nicht
    assert all(not isinstance(i, GruppenRahmen) for i in v.items(_vp(v, 0.0, 30.0).toPoint()))


def test_gruppen_nicht_in_export_und_3d(ansicht, tmp_path):
    a = ansicht
    eintraege = a._eintraege()
    schluessel = brep_dienst.stand_schluessel(a.einsatz, eintraege)
    vorschau_schreiben(a.einsatz, eintraege, tmp_path / "ohne.png")
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    assert brep_dienst.stand_schluessel(a.einsatz, eintraege) == schluessel
    vorschau_schreiben(a.einsatz, eintraege, tmp_path / "mit.png")
    assert QImage(str(tmp_path / "ohne.png")) == QImage(str(tmp_path / "mit.png"))
    from werkzeugkontur.gui_vorschau3d import _geometrie_stand
    ohne = em.Einsatz.aus_json(a.einsatz.nach_json())
    ohne.gruppen = []
    assert _geometrie_stand(a.einsatz, eintraege)[0] == _geometrie_stand(ohne, eintraege)[0]


# Fächer-Bin

def test_faecher_bin_gruppe_und_wand_doppelklick(ansicht):
    a = ansicht
    v = a.draufsicht
    werte = {"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": 2, "faecher_y": 1}
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, **werte}
    a.aktion_standardbin.trigger()
    QApplication.processEvents()
    plan = a.einsatz.faecher
    links = sorted(plan.felder(), key=lambda f: f.rechteck.x0)[0].rechteck

    def bin_xy(x, y):
        p = v.mapToScene(v.plan_punkt(x, y).toPoint())
        return p.x(), -p.y()
    mx, my = (links.x0 + links.x1) / 2, (links.y0 + links.y1) / 2
    k1 = a.form_anlegen(em.FORM_KREIS, bin_xy(mx - 8, my), 6.0)
    k2 = a.form_anlegen(em.FORM_KREIS, bin_xy(mx + 8, my), 6.0)
    kennung = _gruppe(a, ("form", k1), ("form", k2))
    a.auswahl_setzen([])
    _klick(v, v.plan_punkt(mx - 8, my))
    assert set(a.auswahl_paare()) == {("form", k1), ("form", k2)} and a.fach_gewaehlt is None
    _klick(v, v.plan_punkt(mx - 8, my), doppelt=True)
    assert a.gruppe_betreten_kennung == kennung and a.auswahl_paare() == [("form", k1)]
    # Doppelklick auf die Wand öffnet weiter die Lage der Wand
    gefragt = []
    a.wand_lage_abfrage = lambda *args: gefragt.append(args) or None
    w = plan.waende()[0]
    _klick(v, v.wand_punkt(w.id), doppelt=True)
    assert gefragt


# Nacharbeit nach der Prüfung durch Fable

def _zwei_zapfen(a, fenster):
    """Einlage an, Klotz bei (55, −10); Zapfen 0 im Stab, Zapfen 1 im Klotz."""
    fenster.farbboden_setzen(em.BODEN_EINLAGE, 0.6)
    klotz = a.hinzufuegen("klotz", 55.0, -10.0)
    assert a.zapfen_setzen((-55.0, 25.0)) == 0 and a.zapfen_setzen((55.0, -10.0)) == 1
    return klotz


def test_zapfen_automatisch_vergibt_neue_kennungen(ansicht, fenster, monkeypatch):
    a = ansicht
    _zwei_zapfen(a, fenster)
    _gruppe(a, ("form", a.kreis), ("text", a.text), ("zapfen", 1))
    alt = a.einsatz.zapfen_ids[1]
    from werkzeugkontur import einlage
    monkeypatch.setattr(einlage, "zapfen_automatisch", lambda *_a: [(-50.0, 20.0), (-30.0, 30.0)])
    assert a.zapfen_automatisch() == 2                          # gleiche Anzahl, andere Zapfen
    assert alt not in a.einsatz.zapfen_ids
    assert _mitglieder(a) == [sorted([("form", a.kreis), ("text", a.text)])]
    a.rueckgaengig()
    assert a.einsatz.zapfen_ids[1] == alt and ("zapfen", alt) in a.einsatz.gruppen[0].mitglieder


def test_versteckter_zapfen_wandert_mit(ansicht, fenster):
    a = ansicht
    _zwei_zapfen(a, fenster)
    kennung = _gruppe(a, ("form", a.kreis), ("zapfen", 1))
    fenster.farbboden_setzen(em.BODEN_ZWEIFARBIG, 0.6)          # Zapfen versteckt
    v = a.draufsicht
    assert v.alle_gruppen[kennung] == frozenset({("form", a.kreis)})
    assert kennung in v.gruppen_rahmen and v.gruppen_rahmen[kennung].isVisible()    # Rahmen um das eine
    a.auswahl_setzen([])
    _klick(v, _vp(v, 40.0, 30.0))
    assert a._gruppen_gewaehlt() == [kennung] and v.gruppe_aktiv()
    z = a.einsatz.zapfen[1]
    QTest.keyClick(v, Qt.Key_Right)
    assert a.einsatz.formen[0].x_mm == pytest.approx(41.0)
    assert a.einsatz.zapfen[1] == pytest.approx((z[0] + 1.0, z[1]))
    _ziehen(v, _vp(v, 41.0, 30.0), _vp(v, 46.0, 30.0), tasten=Qt.AltModifier)
    assert a.einsatz.zapfen[1][0] - z[0] == pytest.approx(a.einsatz.formen[0].x_mm - 40.0, abs=1e-3)


def test_freier_gruppenzapfen_beim_anordnen(ansicht, fenster):
    a = ansicht
    klotz = _zwei_zapfen(a, fenster)
    # Zapfen 1 aus dem Klotz an eine Stelle ohne Träger ziehen (das Modell erlaubt es, mit Befund)
    a.zapfen_verschieben(1, (60.0, 40.0))
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis), ("zapfen", 1))
    a.hinzufuegen("klotz", -60.0, -40.0)
    a.schalter_groesse.setChecked(True)
    e = a.einsatz
    stab0, z0 = (e.platzierung(a.stab).x_mm, e.platzierung(a.stab).y_mm), e.zapfen[1]
    assert a.anordnen()
    e = a.einsatz
    dx, dy = e.platzierung(a.stab).x_mm - stab0[0], e.platzierung(a.stab).y_mm - stab0[1]
    assert e.zapfen[1] == pytest.approx((z0[0] + dx, z0[1] + dy), abs=1e-3)
    nachher = list(e.zapfen)
    a.rueckgaengig()
    assert a.einsatz.zapfen[1] == pytest.approx(z0)
    a.wiederholen()
    assert [k for z in a.einsatz.zapfen for k in z] == pytest.approx([k for z in nachher for k in z])
    assert klotz in [p.id for p in a.einsatz.werkzeuge]


def test_rueckgaengig_im_mitglied_r_und_entf(ansicht):
    a = ansicht
    v = a.draufsicht
    klotz = a.hinzufuegen("klotz", -40.0, -30.0)
    kennung = _gruppe(a, ("tasche", a.stab), ("tasche", klotz), ("form", a.kreis))
    a.gruppe_betreten(("tasche", klotz))
    QTest.keyClick(v, Qt.Key_R)                                # im Mitglied: dreht nur den Klotz
    assert a.einsatz.platzierung(klotz).drehung_grad == pytest.approx(90.0)
    assert a.einsatz.platzierung(a.stab).drehung_grad == 0.0
    assert a.gruppe_betreten_kennung == kennung and a.auswahl_paare() == [("tasche", klotz)]
    a.rueckgaengig()
    assert a.einsatz.platzierung(klotz).drehung_grad == 0.0 and a.gruppe_betreten_kennung == kennung
    a.wiederholen()
    assert a.einsatz.platzierung(klotz).drehung_grad == pytest.approx(90.0)
    a.gruppe_betreten(("form", a.kreis)) if a.gruppe_betreten_kennung is None else a.form_waehlen(a.kreis)
    QTest.keyClick(v, Qt.Key_Delete)                           # nur der Kreis
    assert not a.einsatz.formen and len(a.einsatz.werkzeuge) == 2
    assert _mitglieder(a) == [sorted([("tasche", a.stab), ("tasche", klotz)])]
    a.rueckgaengig()
    assert len(a.einsatz.gruppen[0].mitglieder) == 3


def test_zapfen_vor_gruppenzapfen_entfernen_gemischt(ansicht, fenster):
    a = ansicht
    _zwei_zapfen(a, fenster)
    _gruppe(a, ("form", a.kreis), ("zapfen", 1))
    kennung = a.einsatz.zapfen_ids[1]
    a.auswahl_setzen([("zapfen", 0), ("text", a.text)])        # gemischt, ohne Gruppe
    a.aktion_entfernen.trigger()
    assert len(a.einsatz.zapfen) == 1 and a.einsatz.zapfen_ids == [kennung]
    assert ("zapfen", kennung) in a.einsatz.gruppen[0].mitglieder
    a.rueckgaengig()
    assert len(a.einsatz.zapfen) == 2 and a.einsatz.zapfen_ids[1] == kennung
    a.wiederholen()
    assert a.einsatz.zapfen_ids == [kennung] and ("zapfen", kennung) in a.einsatz.gruppen[0].mitglieder
    a.auswahl_setzen([("form", a.kreis)])
    assert set(a.auswahl_paare()) == {("form", a.kreis), ("zapfen", 0)}


def test_duplikat_einer_gruppe_mit_zapfen(ansicht, fenster):
    a = ansicht
    _zwei_zapfen(a, fenster)
    _gruppe(a, ("form", a.kreis), ("zapfen", 1))
    a.aktion_duplizieren.trigger()
    assert len(a.einsatz.zapfen) == 3 and len(a.einsatz.gruppen) == 2
    neu = a.einsatz.gruppen[1]
    zapfen = [k for art, k in neu.mitglieder if art == "zapfen"]
    assert zapfen == [a.einsatz.zapfen_ids[2]] and len(set(a.einsatz.zapfen_ids)) == 3
    assert set(a.auswahl_paare()) == {("form", neu.mitglieder[0][1] if neu.mitglieder[0][0] == "form"
                                       else neu.mitglieder[1][1]), ("zapfen", 2)}


def test_faecher_wechsel_mit_gruppe(ansicht):
    """„Standard-Bin …“ beginnt einen neuen Einsatz: Gruppen und eine betretene Gruppe sind weg."""
    a = ansicht
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    a.gruppe_betreten(("form", a.kreis))
    werte = {"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": 2, "faecher_y": 1}
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, **werte}
    a.aktion_standardbin.trigger()
    QApplication.processEvents()
    assert a.einsatz.faecher is not None and not a.einsatz.werkzeuge
    assert a.einsatz.gruppen == [] and a.draufsicht.gruppen_rahmen == {} and a.gruppe_betreten_kennung is None
    assert a.draufsicht.alle_gruppen == {} and a.auswahl_paare() == []


def test_export_svg_und_pdf_ohne_gruppenrahmen(ansicht, tmp_path, export_wahl):
    a = ansicht

    def schreiben(name):
        export_wahl(tmp_path / name, formate={"svg", "pdf"})
        pfade = a.exportieren({"svg", "pdf"}, befunde_fragen=False)
        return {p.suffix: p for p in pfade}
    ohne = schreiben("ohne")
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis))
    mit = schreiben("mit")
    farbe = stil.FARBEN["gruppe"].lstrip("#").lower()
    svg = mit[".svg"].read_text(encoding="utf-8").lower()
    assert farbe not in svg and stil.HELL["gruppe"].lstrip("#").lower() not in svg
    assert svg == ohne[".svg"].read_text(encoding="utf-8").lower().replace("ohne", "mit")

    def inhalt(pfad):
        return b"\n".join(z for z in pfad.read_bytes().split(b"\n")
                          if not any(k in z for k in (b"CreationDate", b"ModDate", b"/ID", b"ohne", b"mit")))
    assert len(inhalt(mit[".pdf"])) == len(inhalt(ohne[".pdf"]))


def test_gruppieren_ohne_ergebnis_und_schon_gruppe(ansicht):
    a = ansicht
    kennung = _gruppe(a, ("tasche", a.stab), ("form", a.kreis), ("text", a.text))
    n = len(_schritte(a))
    a.gruppe_betreten(("form", a.kreis))
    a.auswahl_setzen([("form", a.kreis), ("text", a.text)])    # Teilmenge der Gruppe (in der Gruppe)
    assert a.gruppieren(a.auswahl_paare()) is None and "schon" in a.letzte_meldung
    assert len(_schritte(a)) == n and [g.id for g in a.einsatz.gruppen] == [kennung]
    # angehängte Form allein mit einer freien: zu wenig
    p = a.einsatz.platzierung(a.stab)
    am = a.form_anlegen(em.FORM_KREIS, (p.x_mm, p.y_mm), 6.0)
    assert a.gruppieren([("form", am), ("mulde", a.mulde)]) is None and "mindestens zwei" in a.letzte_meldung


@pytest.mark.skipif(not os.environ.get("PASSTSCHO_PRUEFBILDER"), reason="nur mit PASSTSCHO_PRUEFBILDER")
def test_pruefbilder(ansicht, fenster):
    a = ansicht
    v = a.draufsicht
    ziel = Path(os.environ["PASSTSCHO_PRUEFBILDER"])
    ziel.mkdir(parents=True, exist_ok=True)
    _gruppe(a, ("tasche", a.stab), ("form", a.kreis), ("text", a.text))
    a.raster_anlegen(em.FORM_KREIS, 5.0, None, 3, 2, mitte=(-35.0, -30.0))
    try:
        for modus in (stil.MODUS_DUNKEL, stil.MODUS_HELL):
            fenster.farbmodus_anwenden(modus)
            a.auswahl_setzen([])
            QApplication.processEvents()
            assert v.grab().save(str(ziel / f"gruppen_ungewaehlt_{modus}.png"))
            _klick(v, _vp(v, 40.0, 30.0))
            a._reiter_zeigen(1)
            QApplication.processEvents()
            assert fenster.grab().save(str(ziel / f"gruppe_gewaehlt_{modus}.png"))
            _klick(v, _vp(v, 40.0, 30.0), doppelt=True)
            QApplication.processEvents()
            assert fenster.grab().save(str(ziel / f"gruppe_mitglied_{modus}.png"))
            QTest.keyClick(v, Qt.Key_Escape)
    finally:
        fenster.farbmodus_anwenden(stil.MODUS_DUNKEL)
