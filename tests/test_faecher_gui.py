# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 89: Standard-Bin-Dialog und Fächerwände im Einsatz-Designer (Suite S51, S52a)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import pipeline
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur import drucker as drk
from werkzeugkontur import gridmass as gm
from werkzeugkontur.gui_einsatz import (FAECHER_GESPERRT, STANDARDBIN_VOLL, StandardBinDialog, WandItem,
                                        standardbin_name)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: pytest.fail(f"Rückfrage unerwartet: {_text}")
    a.hoehe_abfrage = lambda _e: pytest.fail("Höhenabfrage unerwartet")
    a.wand_lage_abfrage = lambda *_a: pytest.fail("Lage der Wand unerwartet")
    f.resize(1600, 1000)
    f.bereich_setzen(BEREICH_EINSATZ)
    f.show()
    app.processEvents()
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster):
    return fenster.einsatz_ansicht


def _bin(a, breite=3, tiefe=2, x=2, y=2, **mehr):
    werte = {"breite": breite, "tiefe": tiefe, "hoehe": 6, "faecher_x": x, "faecher_y": y, **mehr}
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, **werte}
    assert a.aktion_standardbin.isEnabled()
    a.aktion_standardbin.trigger()
    QApplication.processEvents()
    assert a.einsatz.faecher is not None
    return a.einsatz.faecher


def _maus(v, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    ereignis = QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)), knopf, gedrueckt, tasten)
    QApplication.sendEvent(v.viewport(), ereignis)


def _ziehen(v, start, ziel, schritte=5, tasten=Qt.NoModifier, loslassen=True):
    start, ziel = QPointF(start), QPointF(ziel)
    _maus(v, QEvent.MouseButtonPress, start, tasten=tasten)
    for i in range(1, schritte + 1):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * i / schritte, Qt.NoButton, tasten=tasten)
    if loslassen:
        _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=tasten)


def _klick(v, punkt, tasten=Qt.NoModifier, doppelt=False):
    _maus(v, QEvent.MouseButtonPress, punkt, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=tasten)
    if doppelt:
        _maus(v, QEvent.MouseButtonDblClick, punkt, tasten=tasten)
        _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton, tasten=tasten)


def _waende(plan, achse):
    return sorted((w for w in plan.waende() if w.wand.achse == achse), key=lambda w: (w.wand.pos, w.rechteck.x0,
                                                                                   w.rechteck.y0))


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


# Modell (faecher.py)

def test_flucht_entfernen_und_gleich_geteilt():
    e = em.Einsatz(breite=3, tiefe=2)
    plan = fc.faecher_gleich(e, 2, 3)
    quer = _waende(plan, sp.Y)
    erste = [w.id for w in quer if abs(w.wand.pos - quer[0].wand.pos) < 1e-6]
    assert len(erste) == 2 and fc.flucht(plan, erste[0]) == fc.flucht(plan, erste[1])
    assert set(fc.flucht(plan, erste[0])) == set(erste)
    laengs = _waende(plan, sp.X)[0].id
    assert fc.flucht(plan, laengs) == [laengs]
    assert fc.gleich_geteilt(plan) == (2, 3)
    # die Längswand trägt auf beiden Seiten Wände, die erste Querwand nur hinten: sie lässt sich entfernen
    assert "beiden Seiten" in fc.entfernen_grund(plan, [laengs])
    assert fc.entfernen_grund(plan, erste) is None
    fc.waende_entfernen(plan, erste)
    assert len(plan.felder()) == 4 and fc.gleich_geteilt(plan) is None
    # Rastpunkte: das Drittel liegt genau dort, wo gleich_teilen die Wand setzt
    plan = fc.gleich_teilen(*fc.innenmass(e), 3, 1)
    w1 = _waende(plan, sp.X)[0]
    plan2 = fc.gleich_teilen(*fc.innenmass(e), 2, 1)
    w = _waende(plan2, sp.X)[0]
    assert w1.wand.pos in [p.pos for p in fc.rastpunkte(plan2, [w.id]) if p.text == "1/3"]


# Dialog und Anlegen

def test_dialog_sperrt_ok_wenn_die_faecher_nicht_passen(app):
    d = StandardBinDialog(None, {"breite": 1, "tiefe": 1, "faecher_x": 2, "faecher_y": 1})
    ok = d.knoepfe.button(QDialogButtonBox.Ok)
    assert ok.isEnabled() and "2 Fächer" in d.label_ergebnis.text()
    d.feld_faecher_x.setValue(10)
    assert not ok.isEnabled() and "passen nicht" in d.label_ergebnis.text()
    d.feld_faecher_x.setValue(3)
    d.feld_hoehe.setValue(8)
    w = d.werte()
    assert (w["faecher_x"], w["hoehe"], w["lippe"], w["magnete"]) == (3, 8, True, False)
    nur = StandardBinDialog(None, {"breite": 2, "tiefe": 1}, nur_faecher=True)
    assert nur.windowTitle() == "Fächer gleich teilen" and not nur.feld_breite.isVisibleTo(nur)
    d.deleteLater()
    nur.deleteLater()


def test_standardbin_im_designer_ein_schritt(ansicht):
    a = ansicht
    assert a.knopf_standardbin.text() == "Standard-Bin …"
    plan = _bin(a, 3, 2, 2, 3, lippe=False, schrauben=True)
    e = a.einsatz
    assert (e.breite, e.tiefe, e.hoehe, e.lippe) == (3, 2, 6, False)
    assert not e.loecher.magnete and e.loecher.schrauben
    assert _schritte(a) == ["Standard-Bin"]
    assert fc.gleich_geteilt(plan) == (2, 3) and e.name == "Bin 3×2×6 2×3" == standardbin_name(
        {"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": 2, "faecher_y": 3})
    assert a.pfad is None and a.geaendert and "Noch nicht gespeichert" in a.letzte_meldung
    assert a.faecher_panel.isVisible() and "6 Fächer, 2 × 3 gleich geteilt" in a.label_faecher.text()
    assert len(a.draufsicht.wand_items) == 5 and len(a.draufsicht.fach_items) == 6
    assert "6 Fächer" in a.label_masse.text()
    # ein Schritt: Rückgängig gibt den leeren Einsatz
    assert a.rueckgaengig() is not None and a.einsatz.faecher is None and not a.faecher_panel.isVisible()
    assert a.rueckgaengig() is None
    a.wiederholen()
    assert a.einsatz.faecher is not None
    # ungespeicherter Bin: ein neuer fragt nach (Bin ohne Werkzeuge zählt auch)
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append(text) or False
    a.standardbin_abfrage = lambda vorgabe, nur: dict(vorgabe)
    assert not a.standardbin_neu() and len(fragen) == 1 and a.einsatz.name == "Bin 3×2×6 2×3"
    assert not a.neu() and len(fragen) == 2


def _freigaben(a):
    elemente = [a.knopf_mulde, a.knopf_text, a.knopf_code, a.knopf_linie, a.knopf_raster, *a.knoepfe_form.values(),
                a.feld_fase, a.feld_taschentiefe, a.feld_offset, a.feld_steg, a.schalter_boden_sparen,
                *a.felder_ueberstand.values(),
                *a.auswahl_unterseite.values(), a.knopf_hinzufuegen, a.knopf_anordnen, a.schalter_groesse, a.tabelle,
                a.feld_oeffnung_fase, a.knopf_oeffnung_standard, a.aktion_mulde, a.aktion_kreis, a.aktion_rechteck,
                a.aktion_langloch, a.aktion_sechskant, a.aktion_text, a.aktion_code, a.aktion_linie,
                a.aktion_anordnen, a.aktion_hinzufuegen, a.aktion_fase, a.aktion_fase_standard]
    return [(e.isEnabled(), e.toolTip()) for e in elemente]


@pytest.mark.parametrize("mit_werkzeug", [False, True])
def test_freigaben_nach_rueckgaengig_wie_vorher(ansicht, mit_werkzeug):
    a = ansicht
    if mit_werkzeug:
        a.waehlen(a.hinzufuegen("stab"))
    vorher = _freigaben(a)
    a.rueckfrage = lambda _t, _x: True
    _bin(a)
    assert _freigaben(a) != vorher
    a.rueckgaengig()
    if mit_werkzeug:                                  # neu() hat den Verlauf geleert: Stand wie nach neu()
        a.neu(fragen=False)
        a.waehlen(a.hinzufuegen("stab"))
    assert _freigaben(a) == vorher


def test_werkzeuge_und_formen_sind_gesperrt(ansicht):
    a = ansicht
    tipp = a.knopf_mulde.toolTip()
    _bin(a)
    gesperrt = [a.knopf_mulde, a.knopf_linie, a.feld_fase, a.schalter_boden_sparen, a.knopf_hinzufuegen,
                a.knopf_anordnen, a.schalter_groesse]
    for w in gesperrt:
        assert not w.isEnabled() and w.toolTip() == FAECHER_GESPERRT, w.accessibleName() or w.text()
    # Block 136: Formen, Raster, Text und Code sind im Bin mit Fächern frei
    for w in (a.knopf_text, a.knopf_code, a.knopf_raster, *a.knoepfe_form.values()):
        assert w.isEnabled() and w.toolTip() != FAECHER_GESPERRT, w.accessibleName() or w.text()
    # Überstand bleibt frei (Block 127), der Tooltip nennt ihn nicht mehr
    assert all(f.isEnabled() and f.toolTip() != FAECHER_GESPERRT for f in a.felder_ueberstand.values())
    assert "Überstand" not in FAECHER_GESPERRT
    for aktion in (a.aktion_mulde, a.aktion_linie, a.aktion_hinzufuegen):
        assert not aktion.isEnabled()
    for aktion in (a.aktion_kreis, a.aktion_text, a.aktion_code):
        assert aktion.isEnabled()
    # Bibliothek auf einen Bin mit Fächern: Meldung, kein Schritt
    stand = a.einsatz.nach_json()
    a.draufsicht.abgelegt.emit("stab", 0.0, 0.0)
    assert a.einsatz.nach_json() == stand and "nimmt keine Werkzeuge auf" in a.letzte_meldung
    assert a.hinzufuegen("stab") is None
    # zurück zum Einsatz ohne Fächer: alles wieder frei, Tooltip wie vorher
    a.rueckgaengig()
    assert a.knopf_mulde.isEnabled() and a.knopf_mulde.toolTip() == tipp and a.aktion_mulde.isEnabled()
    assert a.knopf_hinzufuegen.isEnabled()


# Wände in der Draufsicht

def test_wand_ziehen_rastet_auf_das_drittel(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 2, 1, 2, 1)
    wand = _waende(plan, sp.X)[0]
    pos0 = wand.wand.pos
    drittel = sp.runden(fc.gleich_lagen(plan, sp.X, 0.0, plan.breite, 3)[0])
    mitte_y = plan.tiefe / 2
    start = v.wand_punkt(wand.id)
    ziel = v.plan_punkt(drittel + 0.6, mitte_y)
    assert 0.6 * v.transform().m11() < 8.0               # im Fangbereich
    _ziehen(v, start, ziel, loslassen=False)
    item = v.wand_items[wand.id]
    assert item.gruen and "1/3" in v._schild_wand.text and "links" in v._schild_wand.text
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton)
    assert a.einsatz.faecher.wand(wand.id).wand.pos == pytest.approx(drittel)
    assert _schritte(a) == ["Standard-Bin", "Wand verschieben"]
    a.rueckgaengig()
    assert a.einsatz.faecher.wand(wand.id).wand.pos == pytest.approx(pos0)
    # mit Alt frei in ganzen mm
    ziel = v.plan_punkt(27.0, mitte_y)
    _ziehen(v, v.wand_punkt(wand.id), ziel, tasten=Qt.AltModifier)
    assert a.einsatz.faecher.wand(wand.id).wand.pos == pytest.approx(27.0)
    # nie schmaler als das Mindestfach
    _ziehen(v, v.wand_punkt(wand.id), v.plan_punkt(-20.0, mitte_y))
    assert a.einsatz.faecher.wand(wand.id).wand.pos == pytest.approx(fc.gm.FACH_MIN_MM)


def test_fluchtende_stuecke_gemeinsam_strg_einzeln(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 3, 2, 2, 2)
    stuecke = _waende(plan, sp.Y)
    assert len(stuecke) == 2
    links, rechts = stuecke
    pos0 = links.wand.pos
    # Klick wählt beide Stücke
    _klick(v, v.wand_punkt(links.id))
    assert set(a.wand_ids()) == {links.id, rechts.id} and v.waende_gewaehlt == {links.id, rechts.id}
    assert "2 fluchtende Stücke" in a.letzte_meldung and "Strg" in a.letzte_meldung
    # Ziehen verschiebt beide in einem Schritt
    _ziehen(v, v.wand_punkt(links.id), v.plan_punkt(links.mitte[0], 30.0), tasten=Qt.AltModifier)
    p = a.einsatz.faecher
    assert p.wand(links.id).wand.pos == pytest.approx(30.0) == p.wand(rechts.id).wand.pos
    assert _schritte(a) == ["Standard-Bin", "Wände verschieben"]
    a.rueckgaengig()
    p = a.einsatz.faecher
    assert p.wand(links.id).wand.pos == pytest.approx(pos0) == p.wand(rechts.id).wand.pos
    # Strg: nur das angeklickte Stück
    _ziehen(v, v.wand_punkt(rechts.id), v.plan_punkt(rechts.mitte[0], 50.0),
            tasten=Qt.ControlModifier | Qt.AltModifier)
    p = a.einsatz.faecher
    assert p.wand(rechts.id).wand.pos == pytest.approx(50.0) and p.wand(links.id).wand.pos == pytest.approx(pos0)
    assert a.wand_ids() == [rechts.id] and a.wand_einzeln


def test_entf_entfernt_oder_sagt_warum_nicht(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 3, 2, 2, 2)
    laengs = _waende(plan, sp.X)[0]
    quer = _waende(plan, sp.Y)[0]
    _klick(v, v.plan_punkt(laengs.wand.pos, 2.0))        # unten an der Längswand, nicht auf der Querwand
    assert a.wand_ids() == [laengs.id]
    v.setFocus()
    QTest.keyClick(v, Qt.Key_Delete)
    assert a.einsatz.faecher.wand(laengs.id) is not None and "trägt auf beiden Seiten" in a.letzte_meldung
    _klick(v, v.wand_punkt(quer.id))
    QTest.keyClick(v, Qt.Key_Delete)
    p = a.einsatz.faecher
    assert len(p.felder()) == 2 and [w.id for w in p.waende()] == [laengs.id]
    assert a.wand_gewaehlt is None
    a.rueckgaengig()
    assert len(a.einsatz.faecher.felder()) == 4


def test_wand_senkrecht_und_waagrecht_per_klick_ins_fach(ansicht):
    a = ansicht
    v = a.draufsicht
    _bin(a, 2, 2, 1, 1)
    senkrecht, waagrecht = a.knoepfe_wand[sp.X], a.knoepfe_wand[sp.Y]
    assert (senkrecht.text(), waagrecht.text()) == ("Wand senkrecht", "Wand waagrecht")
    assert not senkrecht.icon().isNull() and senkrecht.isEnabled() and v.wand_modus is None
    senkrecht.click()
    assert v.wand_modus == sp.X and senkrecht.isChecked() and not waagrecht.isChecked()
    # Überfahren zeigt die Wand als Vorschau, ohne etwas zu ändern
    _maus(v, QEvent.MouseMove, v.plan_punkt(30.2, 20.0), Qt.NoButton, tasten=Qt.AltModifier)
    assert any(i.vorschau for i in v.wand_items.values()) and a.einsatz.faecher.waende() == []
    _klick(v, v.plan_punkt(30.2, 20.0), tasten=Qt.AltModifier)
    p = a.einsatz.faecher
    (w,) = p.waende()
    assert w.wand.achse == sp.X and w.wand.pos == pytest.approx(30.0) and a.wand_gewaehlt == w.id
    assert v.wand_modus is None and not senkrecht.isChecked() and "senkrecht" in a.letzte_meldung
    # waagrecht: Knopf, dann Klick in das rechte Fach; Esc und zweiter Klick auf den Knopf brechen ab
    waagrecht.click()
    assert v.wand_modus == sp.Y
    QTest.keyClick(v, Qt.Key_Escape)
    assert v.wand_modus is None and not waagrecht.isChecked()
    waagrecht.click()
    waagrecht.click()
    assert v.wand_modus is None
    waagrecht.click()
    rechtes = max(p.felder(), key=lambda f: f.rechteck.x0)
    _klick(v, v.plan_punkt(rechtes.rechteck.x0 + 10.0, 40.4), tasten=Qt.AltModifier)
    q = next(x for x in a.einsatz.faecher.waende() if x.wand.achse == sp.Y)
    assert q.wand.pos == pytest.approx(40.0) and q.rechteck.x0 == pytest.approx(w.wand.pos)
    assert a.wand_gewaehlt == q.id and v.wand_modus is None and len(a.einsatz.faecher.felder()) == 3
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.einsatz.faecher.waende() == []


def test_wand_im_zu_schmalen_fach_bleibt_werkzeug(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 2, 2, 1, 1)
    lage = plan.felder()[0].rechteck
    a.knoepfe_wand[sp.X].click()
    # Klick neben das Bin: kein Fach, Werkzeug bleibt
    _klick(v, v.mapFromScene(QPointF(-200.0, -150.0)))
    assert v.wand_modus == sp.X and a.einsatz.faecher.waende() == []
    plan.min_feld_mm = lage.breite  # Fach kann nicht mehr geteilt werden
    _klick(v, v.plan_punkt(lage.x0 + lage.breite / 2, 20.0))
    assert v.wand_modus == sp.X and a.einsatz.faecher.waende() == [] and "zu schmal" in a.letzte_meldung


def test_neue_wand_vom_innenrand_ziehen(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 2, 2, 1, 1)
    start = v.plan_punkt(0.3, 20.0)
    ziel = v.plan_punkt(40.0, 33.4)
    _ziehen(v, start, ziel, tasten=Qt.AltModifier, loslassen=False)
    assert any(i.vorschau for i in v.wand_items.values())
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=Qt.AltModifier)
    (w,) = a.einsatz.faecher.waende()
    assert w.wand.achse == sp.Y and w.wand.pos == pytest.approx(33.0) and a.wand_gewaehlt == w.id
    a.rueckgaengig()
    assert a.einsatz.faecher.waende() == [] and plan is not None


def test_lage_der_wand_setzen(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 2, 1, 2, 1)
    w = plan.waende()[0]
    gefragt = []

    def abfrage(titel, text, wert, von, bis):
        gefragt.append((titel, text, wert, von, bis))
        return 30.0
    a.wand_lage_abfrage = abfrage
    vorher = fc.lichte_weiten(plan, w.id)[0]
    _klick(v, v.wand_punkt(w.id), doppelt=True)
    assert gefragt and "links" in gefragt[0][1] and gefragt[0][2] == pytest.approx(vorher, abs=0.05)
    links, _rechts = fc.lichte_weiten(a.einsatz.faecher, w.id)
    assert links == pytest.approx(30.0, abs=0.06)
    # über das Rechtsklickmenü
    a.wand_lage_abfrage = lambda *_a: 20.0
    a.menue_abfrage = lambda texte: "Lage der Wand …"
    a.draufsicht_menue(v.wand_punkt(w.id))
    assert fc.lichte_weiten(a.einsatz.faecher, w.id)[0] == pytest.approx(20.0, abs=0.06)


def test_kontextmenues_fuer_wand_fach_und_flaeche(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 3, 2, 2, 2)
    quer = _waende(plan, sp.Y)[0]
    menues = []
    a.menue_abfrage = lambda texte: menues.append(texte) or None
    assert v.element_unter(v.wand_punkt(quer.id)) == ("wand", quer.id)
    a.draufsicht_menue(v.wand_punkt(quer.id))
    assert menues[-1] == ["Lage der Wand …", "Nur dieses Stück wählen", "Entfernen"]
    assert len(a.wand_ids()) == 2
    fach = plan.felder()[0]
    assert v.element_unter(v.fach_punkt(fach.id)) == ("fach", fach.id)
    a.draufsicht_menue(v.fach_punkt(fach.id))
    elemente = [x.text() for x in a._fach_elemente_aktionen()]
    assert menues[-1] == ["Wand senkrecht hier", "Wand waagrecht hier", *elemente, "Fächer gleich teilen …",
                          "Scoop › Scoop vorne", "Scoop › Scoop rechts", "Scoop › Scoop hinten", "Scoop › Scoop links",
                          "Scoop › Kein Scoop", "Scoop › Radius …"]   # Elemente und Scoop seit Block 136
    assert elemente[:4] == ["Kreis aufziehen", "Rechteck aufziehen", "Langloch aufziehen", "Sechskant aufziehen"]
    assert a.fach_gewaehlt == fach.id and a.wand_gewaehlt is None
    leer = v.mapFromScene(QPointF(-200.0, -150.0))
    assert v.element_unter(leer) is None
    a.draufsicht_menue(leer)
    assert menues[-1][:len(elemente) + 2] == [*elemente, "Fächer gleich teilen …", "Standard-Bin …"]
    assert "Griffmulde setzen" not in menues[-1]
    # Eintrag auslösen: Wand waagrecht an der Klickstelle im angeklickten Fach
    a.menue_abfrage = lambda texte: "Wand waagrecht hier"
    a.draufsicht_menue(v.fach_punkt(fach.id))
    assert len(a.einsatz.faecher.felder()) == 5
    # Strg-Stück über das Menü, Entf über das Menü
    a.menue_abfrage = lambda texte: "Nur dieses Stück wählen"
    a.draufsicht_menue(v.wand_punkt(quer.id))
    assert a.wand_ids() == [quer.id]
    a.menue_abfrage = lambda texte: menues.append(texte) or None
    a.draufsicht_menue(v.wand_punkt(quer.id))
    assert menues[-1] == ["Lage der Wand …", "Ganze Flucht wählen", "Entfernen"] and a.wand_ids() == [quer.id]
    a.menue_abfrage = lambda texte: "Entfernen"
    a.draufsicht_menue(v.wand_punkt(quer.id))
    assert a.einsatz.faecher.wand(quer.id) is None


def test_faecher_gleich_teilen_fragt_bei_geaenderten_waenden(ansicht):
    a = ansicht
    plan = _bin(a, 3, 2, 2, 2)
    a.standardbin_abfrage = lambda vorgabe, nur: (nur and vorgabe["faecher_x"] == 2 and {**vorgabe, "faecher_x": 3})
    assert a.faecher_gleich_teilen()                 # gleich geteilt: ohne Rückfrage
    assert fc.gleich_geteilt(a.einsatz.faecher) == (3, 2)
    w = a.einsatz.faecher.waende()[0]
    a.waende_verschieben([w.id], w.wand.pos + 3)
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append(text) or False
    assert not a.faecher_gleich_teilen(2, 2) and fragen and fc.gleich_geteilt(a.einsatz.faecher) is None
    a.rueckfrage = lambda titel, text: True
    assert a.faecher_gleich_teilen(2, 2) and fc.gleich_geteilt(a.einsatz.faecher) == (2, 2)
    assert plan is not a.einsatz.faecher


def test_breite_aendern_passt_den_plan_an(ansicht):
    a = ansicht
    _bin(a, 3, 1, 3, 1)
    a.eigenschaft_setzen("breite", 1)
    p = a.einsatz.faecher
    assert (p.breite, p.tiefe) == pytest.approx(fc.innenmass(a.einsatz))
    assert len(p.felder()) < 3 and "passt nicht" in a.letzte_meldung
    assert all(i.rechteck.right() <= fc.innenraum(a.einsatz).x1 + 1e-6 for i in a.draufsicht.wand_items.values())
    a.rueckgaengig()
    assert len(a.einsatz.faecher.felder()) == 3


def test_speichern_und_laden_rundlauf(ansicht):
    a = ansicht
    v = a.draufsicht
    plan = _bin(a, 3, 2, 2, 2)
    stueck = _waende(plan, sp.Y)[1]
    _ziehen(v, v.wand_punkt(stueck.id), v.plan_punkt(stueck.mitte[0], 25.0),
            tasten=Qt.ControlModifier | Qt.AltModifier)
    vorschlaege = []
    a.name_abfrage = lambda vorschlag: vorschlaege.append(vorschlag) or vorschlag
    pfad = a.speichern()
    assert pfad is not None and vorschlaege == ["Bin 3×2×6 2×2"] and pfad.stem == "Bin 3×2×6 2×2"
    gespeichert = a.einsatz.faecher
    assert pfad.with_suffix(".png").exists()
    a.neu()
    assert a.einsatz.faecher is None
    assert a.oeffnen(pfad)
    assert a.einsatz.faecher == gespeichert and not a.geaendert
    assert a.einsatz.faecher.wand(stueck.id).wand.pos == pytest.approx(25.0)
    assert len(v.wand_items) == 3 and isinstance(next(iter(v.wand_items.values())), WandItem)


# Block 127: Art „voll“, Überstand und Farbboden im Standard-Bin

def test_dialog_art_ueberstand_und_farbboden(app):
    d = StandardBinDialog(None, {"breite": 1, "tiefe": 1, "faecher_x": 10, "faecher_y": 1}, drucker=drk.H2D_EIN,
                          bodenart="zweifarbig")
    ok = d.knoepfe.button(QDialogButtonBox.Ok)
    assert not ok.isEnabled() and d.feld_faecher_x.isEnabled()
    d.art_setzen(STANDARDBIN_VOLL)                 # voll: Fächer egal, OK frei
    assert ok.isEnabled() and not d.feld_faecher_x.isEnabled() and not d.label_faecher.isEnabled()
    assert "Voller Einsatz 41,5 × 41,5 mm" in d.label_ergebnis.text()
    assert not d.auswahl_unterseite["rechts"].isEnabled()
    d.felder_ueberstand["rechts"].setValue(10.0)
    d.auswahl_unterseite["rechts"].setCurrentIndex(1)
    assert d.auswahl_unterseite["rechts"].isEnabled() and "51,5 × 41,5 mm" in d.label_ergebnis.text()
    w = d.werte()
    assert w["art"] == STANDARDBIN_VOLL and w["ueberstand"]["rechts"] == 10.0 and w["unterseite"]["rechts"] == gm.FLACH
    assert w["bodenart"] == "zweifarbig" and d.auswahl_farbboden.mitgedruckt_frei()
    d.auswahl_farbboden.art_setzen("einlage")
    assert d.werte()["bodenart"] == "einlage"
    d.auswahl_farbboden.art_setzen("zweifarbig")
    # Fächer mit Überstand: die Fächer wachsen mit, das lichte Maß nennt den größeren Innenraum
    d.art_setzen("faecher")
    d.feld_faecher_x.setValue(2)
    assert ok.isEnabled() and "Innenraum 49,1 × 39,1 mm" in d.label_ergebnis.text()
    # einfarbiger Standarddrucker (Block 131): gespeichertes „mitgedruckt“ steht da wie in der Seitenleiste, wirkt
    # nicht (Warnung); nach einer anderen Wahl gesperrt mit Grund am Eintrag, „als Einlage“ frei
    mk3 = StandardBinDialog(None, {}, drucker=drk.PRUSA_MK3S, bodenart="zweifarbig")
    k = mk3.auswahl_farbboden
    eintrag = k.model().item(k.findData("zweifarbig"))
    assert k.art() == "zweifarbig" and k.wirkungslos() and not k.warnung.isHidden()
    assert drk.PRUSA_MK3S.anzeige in k.warnung.text() and mk3.werte()["bodenart"] == "zweifarbig"
    k.art_setzen("aus")
    assert not eintrag.isEnabled() and k.warnung.isHidden()
    assert drk.PRUSA_MK3S.anzeige in eintrag.toolTip() and mk3.werte()["bodenart"] == "aus"
    assert mk3.auswahl_farbboden.model().item(mk3.auswahl_farbboden.findData("einlage")).isEnabled()
    # nur Fächer: Art, Überstand und Farbboden sind nicht zu sehen, die Art bleibt Fächer
    nur = StandardBinDialog(None, {"art": STANDARDBIN_VOLL, "breite": 2, "tiefe": 1}, nur_faecher=True)
    assert not nur.auswahl_art.isVisibleTo(nur) and not nur.felder_ueberstand["vorne"].isVisibleTo(nur)
    assert not nur.auswahl_farbboden.isVisibleTo(nur) and nur.werte()["art"] == "faecher"
    assert "bodenart" not in nur.werte()
    assert "Innenraum" in nur.label_ergebnis.text()
    for x in (d, mk3, nur):
        x.deleteLater()


def test_dialog_layout_ohne_ueberlappung(app):
    from fensterpruefung import ueberlappungen
    for art, nur in (("faecher", False), (STANDARDBIN_VOLL, False), ("faecher", True)):
        d = StandardBinDialog(None, {"art": art}, nur_faecher=nur)
        d.show()
        QApplication.processEvents()
        befunde = [b for b in ueberlappungen(d) if "zu niedrig" not in b]
        assert befunde == [], (art, nur, befunde)
        d.close()
        d.deleteLater()


def test_voller_bin_nimmt_werkzeug_kreis_und_raster(ansicht):
    a = ansicht
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, "art": STANDARDBIN_VOLL, "breite": 3, "tiefe": 2,
                                                  "hoehe": 4, "lippe": False, "ueberstand": {"vorne": 6.0}}
    assert a.standardbin_neu()
    e = a.einsatz
    assert e.faecher is None and e.name == "Bin 3×2×4 voll" and _schritte(a) == ["Standard-Bin"]
    assert (e.breite, e.tiefe, e.hoehe, e.lippe, e.groesse_automatisch) == (3, 2, 4, False, False)
    assert e.ueberstand["vorne"] == 6.0 and "Voller Einsatz" in a.letzte_meldung
    # nichts gesperrt: Werkzeug, Kreis für eine Stecknuss, Sechskant-Raster für Bits
    assert a.knopf_hinzufuegen.isEnabled() and a.knopf_raster.isEnabled() and a.felder_ueberstand["vorne"].isEnabled()
    assert a.hinzufuegen("stab", 0.0, 20.0) is not None
    assert a.form_anlegen(em.FORM_KREIS, (-40.0, -15.0), 22.0) is not None
    assert len(a.raster_anlegen(em.FORM_SECHSKANT, 6.35, spalten=5, reihen=2, mitte=(25.0, -15.0))) == 10
    e = a.einsatz
    assert len(e.werkzeuge) == 1 and len(e.formen) == 11 and (e.breite, e.tiefe, e.hoehe) == (3, 2, 4)
    assert not [b for b in em.pruefen(e, a._eintraege()) if b.art == "faecher"]


def test_faecher_mit_ueberstand_und_farbboden_aus_dem_dialog(fenster, ansicht):
    a = ansicht
    assert a.drucker.zweifarbig and not fenster.optionen.boden_farbig
    plan = _bin(a, 2, 1, 2, 1, ueberstand={"rechts": 10.0}, unterseite={"rechts": gm.FLACH}, boden_farbig=True)
    e = a.einsatz
    assert e.ueberstand["rechts"] == 10.0 and e.unterseite["rechts"] == gm.FLACH
    assert (plan.breite, plan.tiefe) == pytest.approx(fc.innenmass(e)) and fc.gleich_geteilt(plan) == (2, 1)
    assert plan.breite == pytest.approx(2 * 42 - 0.5 + 10.0 - 2.4)
    # Farbboden ist die globale Einstellung: über das Kästchen der Seitenleiste in die Optionen
    assert fenster.optionen.boden_farbig and a.auswahl_farbboden.art() == "zweifarbig" and e.boden_farbig
    assert a.auswahl_unterseite["rechts"].isEnabled() and a.felder_ueberstand["rechts"].isEnabled()
    # der Dialog beginnt beim nächsten Mal mit dem letzten Überstand, ohne den Farbboden (der kommt von der Leiste)
    vorgaben = []
    a.standardbin_abfrage = lambda vorgabe, nur: vorgaben.append(vorgabe) or None
    assert not a.standardbin_neu()
    assert vorgaben[0]["ueberstand"]["rechts"] == 10.0 and vorgaben[0]["unterseite"]["rechts"] == gm.FLACH
    assert "boden_farbig" not in vorgaben[0] and "bodenart" not in vorgaben[0]
    # Rückfrage abgelehnt: kein neuer Bin, die globale Einstellung bleibt
    a.rueckfrage = lambda _t, _x: False
    assert not a.standardbin_neu({"breite": 1, "tiefe": 1, "boden_farbig": False})
    assert fenster.optionen.boden_farbig and a.einsatz.ueberstand["rechts"] == 10.0
    # ohne Schlüssel bleibt die Einstellung
    a.rueckfrage = lambda _t, _x: True
    _bin(a, 2, 1, 2, 1, ueberstand={})
    assert fenster.optionen.boden_farbig and not a.einsatz.mit_ueberstand


def test_ueberstand_aendern_haelt_die_waende(ansicht):
    a = ansicht
    plan = _bin(a, 3, 1, 3, 1)
    w = sorted(plan.waende(), key=lambda x: x.wand.pos)[0]
    assert a.waende_verschieben([w.id], w.wand.pos + 4.0)
    vorher = sorted((r.x0 + r.x1) / 2 for r in fc.fachwaende(a.einsatz))
    a.felder_ueberstand["links"].setValue(10.0)
    e = a.einsatz
    assert e.ueberstand["links"] == 10.0 and e.faecher.breite == pytest.approx(fc.innenmass(e)[0])
    assert sorted((r.x0 + r.x1) / 2 for r in fc.fachwaende(e)) == pytest.approx(vorher, abs=1e-6)
    assert len(a.draufsicht.wand_items) == 2
    a.rueckgaengig()
    assert not a.einsatz.mit_ueberstand and a.einsatz.faecher.breite == pytest.approx(fc.innenmass(a.einsatz)[0])


def test_dialog_in_der_pseudosprache(app, pseudosprache):
    """Alle Texte des Dialogs laufen durch die Tabelle, und die längeren Texte passen ins Layout."""
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QLabel

    from fensterpruefung import ueberlappungen
    d = StandardBinDialog(None, {"art": STANDARDBIN_VOLL}, drucker=drk.PRUSA_MK3S)
    d.show()
    QApplication.processEvents()
    texte = [w.text() for w in d.findChildren(QLabel) + d.findChildren(QAbstractButton)
             if w.isVisible() and w.text() not in ("", "×")]
    texte += [w.itemText(i) for w in d.findChildren(QComboBox) for i in range(w.count())]
    texte += [w.toolTip() for w in d.findChildren(QAbstractButton) if w.toolTip()]
    assert texte and all("⟦" in t for t in texte), [t for t in texte if "⟦" not in t]
    assert [b for b in ueberlappungen(d) if "zu niedrig" not in b] == []
    d.close()
    d.deleteLater()


def test_waende_im_ueberstand_setzen_und_ziehen(ansicht):
    """Block 127: Der Innenraum reicht in den Überstand; Wand-Werkzeug und Ziehen wirken dort wie im übrigen Bin
    (die Schraffur des Überstands fängt keine Klicks)."""
    a = ansicht
    v = a.draufsicht
    _bin(a, 2, 1, 1, 1, ueberstand={"links": 15.0, "vorne": 10.0})
    raum = fc.innenraum(a.einsatz)
    rumpf_x0, rumpf_y0 = -a.einsatz.aussen_mm[0] / 2, -a.einsatz.aussen_mm[1] / 2
    assert raum.x0 < rumpf_x0 - 10.0 and raum.y0 < rumpf_y0 - 5.0
    a.knoepfe_wand[sp.X].click()
    _klick(v, v.plan_punkt(8.0, 4.0), tasten=Qt.AltModifier)        # links im Überstand, vorne im Überstand
    (w,) = a.einsatz.faecher.waende()
    assert w.wand.achse == sp.X and w.wand.pos == pytest.approx(8.0)
    assert raum.x0 + 8.0 < rumpf_x0                                    # die Wand steht im Überstand
    a.knoepfe_wand[sp.Y].click()
    links = min(a.einsatz.faecher.felder(), key=lambda f: f.rechteck.x0)
    _klick(v, v.plan_punkt(4.0, 6.0), tasten=Qt.AltModifier)
    q = next(x for x in a.einsatz.faecher.waende() if x.wand.achse == sp.Y)
    assert q.wand.pos == pytest.approx(6.0) and q.rechteck.x1 == pytest.approx(links.rechteck.x1)
    a.wand_waehlen(w.id)
    _ziehen(v, v.wand_punkt(w.id), v.plan_punkt(12.0, 20.0), tasten=Qt.AltModifier)
    assert a.einsatz.faecher.wand(w.id).wand.pos == pytest.approx(12.0)
    for item in v.wand_items.values():
        r = item.rechteck
        assert raum.x0 - 1e-6 <= r.left() and r.right() <= raum.x1 + 1e-6
