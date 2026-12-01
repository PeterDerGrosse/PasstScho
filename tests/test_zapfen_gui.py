# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 131 Spur B: Farbiger Boden dreistufig in Seitenleiste, Optionen und Standard-Bin-Dialog, Werkzeug „Zapfen“
(nur bei „als Einlage“) mit Setzen, Ziehen, Entf, Rechtsklick, Verlauf und „Zapfen automatisch“, Kästchen „Label
separat“ samt Zeile im Dialog „Als Standard setzen“ (S99 bis S101)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import optionen as op
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster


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
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    app.processEvents()
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster):
    a = fenster.einsatz_ansicht
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 2)
    a.eigenschaft_setzen("tiefe", 1)
    a.hinzufuegen("stab", 0.0, 0.0)
    return a


def _stufe(a, art):
    """Stufe in der Seitenleiste wählen wie mit der Maus."""
    k = a.auswahl_farbboden
    k.setCurrentIndex(k.findData(art))
    k.activated.emit(k.currentIndex())
    QApplication.processEvents()


def _maus(v, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    e = QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)), knopf, gedrueckt, tasten)
    QApplication.sendEvent(v.viewport(), e)


def _vp(v, x, y) -> QPointF:
    """Viewport-Punkt zu mm im Bin (y nach oben)."""
    return QPointF(v.mapFromScene(QPointF(x, -y)))


def _klick(v, x, y):
    p = _vp(v, x, y)
    _maus(v, QEvent.MouseButtonPress, p)
    _maus(v, QEvent.MouseButtonRelease, p, gedrueckt=Qt.NoButton)


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


# Farbiger Boden dreistufig

def test_zapfen_werkzeug_nur_bei_einlage(fenster, ansicht):
    a = ansicht
    assert a.auswahl_farbboden.art() == "aus"
    assert a.knopf_zapfen.isHidden() and not a.aktion_zapfen.isEnabled() and not a.knopf_zapfen_auto.isEnabled()
    _stufe(a, "einlage")
    assert fenster.optionen.bodenart == "einlage" and a.einsatz.boden_einlage
    assert not a.knopf_zapfen.isHidden() and a.aktion_zapfen.isEnabled() and a.knopf_zapfen_auto.isEnabled()
    assert a.feld_spiel.isEnabled() and a.feld_farbschicht.isEnabled()
    assert a.aktion_zapfen in a.menue_aktionen(None) and a.aktion_zapfen_auto in a.menue_aktionen(None)
    a.knopf_zapfen.click()
    assert a.draufsicht.zapfen_modus and a.knopf_zapfen.isChecked()
    assert "Zapfen" in a.letzte_meldung                               # Schritte des Werkzeugs in der Statuszeile
    # Zapfen setzen, dann auf „mitgedruckt“: ausgeblendet, nicht gelöscht, Werkzeug beendet
    assert a.zapfen_setzen((0.0, 0.0)) == 0
    _stufe(a, "zweifarbig")
    assert a.knopf_zapfen.isHidden() and not a.draufsicht.zapfen_modus and not a.aktion_zapfen.isEnabled()
    assert a.einsatz.zapfen == [(0.0, 0.0)] and a.zapfen_items == {} and a.zapfen_gewaehlt is None
    assert not a.feld_spiel.isEnabled()
    assert a.aktion_zapfen not in a.menue_aktionen(None)
    _stufe(a, "einlage")
    assert list(a.zapfen_items) == [0]


def test_mitgedruckt_gesperrt_bei_einfarbigem_drucker(fenster, ansicht):
    a = ansicht
    mk3s = next(i for i, d in enumerate(fenster.optionen.drucker) if not d.zweifarbig)
    from dataclasses import replace
    assert fenster.optionen_anwenden(replace(fenster.optionen, standard=mk3s))
    k = a.auswahl_farbboden
    eintrag = k.model().item(k.findData("zweifarbig"))
    assert not eintrag.isEnabled() and dr.PRUSA_MK3S.anzeige in eintrag.toolTip() and k.isEnabled()
    _stufe(a, "einlage")                                              # als Einlage geht auf jedem Drucker
    assert a.einsatz.boden_einlage and not a.knopf_zapfen.isHidden()


def test_optionen_dialog_dreistufig_mit_spiel(app, tmp_path):
    from werkzeugkontur.gui_optionen import OptionenDialog
    d = OptionenDialog(op.Optionen(tmp_path))
    try:
        k = d.auswahl_farbboden
        assert k.art() == "aus" and not d.feld_farbschicht.isEnabled() and d.feld_spiel.isEnabled()   # Label separat
        assert d.feld_spiel.value() == pytest.approx(em.EINLAGE_SPIEL_MM)
        assert (d.feld_spiel.minimum(), d.feld_spiel.maximum()) == (0.0, 0.5)
        k.setCurrentIndex(k.findData("einlage"))
        k.activated.emit(k.currentIndex())
        assert d.ergebnis().bodenart == "einlage" and d.feld_spiel.isEnabled() and d.feld_farbschicht.isEnabled()
        d.feld_spiel.setValue(0.25)
        assert d.ergebnis().einlage_spiel_mm == pytest.approx(0.25)
        k.setCurrentIndex(k.findData("zweifarbig"))
        k.activated.emit(k.currentIndex())
        assert d.ergebnis().bodenart == "zweifarbig" and d.feld_spiel.isEnabled()
        # Standarddrucker im Dialog auf den einfarbigen: „mitgedruckt“ gesperrt, solange nicht gewählt
        mk3s = next(i for i, x in enumerate(d.optionen.drucker) if not x.zweifarbig)
        k.setCurrentIndex(k.findData("aus"))
        k.activated.emit(k.currentIndex())
        d.drucker_als_standard(mk3s)
        assert not k.mitgedruckt_frei()
        assert d.optionen.standard_drucker.anzeige in k.model().item(k.findData("zweifarbig")).toolTip()
    finally:
        d.deleteLater()


# Zapfen

def test_zapfen_per_klick_setzen_mit_verlauf(ansicht, app):
    a = ansicht
    v = a.draufsicht
    _stufe(a, "einlage")
    v.zapfen_modus_setzen(True)
    _klick(v, 40.0, 18.0)                                            # neben der Tasche: kein Zapfen, Meldung
    assert a.einsatz.zapfen == [] and "farbigen Bereich" in a.letzte_meldung
    _klick(v, -12.0, 0.0)
    assert a.einsatz.zapfen == [pytest.approx((-12.0, 0.0), abs=0.2)] and v.zapfen_modus   # Modus bleibt
    assert a.zapfen_gewaehlt == 0 and a.zapfen_items[0].isSelected()
    assert a._auswahl_art() == ("zapfen", 0) and a.auswahl_seiten["zapfen"].isVisibleTo(a.seite_auswahl)
    assert "Zapfen 1" in a.label_zapfen.text()
    _klick(v, 12.0, 0.0)
    assert len(a.einsatz.zapfen) == 2 and _schritte(a)[-2:] == ["Zapfen setzen", "Zapfen setzen"]
    QTest.keyClick(v, Qt.Key_Escape)
    assert not v.zapfen_modus
    a.rueckgaengig()
    assert len(a.einsatz.zapfen) == 1
    a.wiederholen()
    assert len(a.einsatz.zapfen) == 2
    # gespeichert je Einsatz
    assert a.einsatz.nach_json()["zapfen"][1] == pytest.approx([12.0, 0.0], abs=0.2)


def test_zapfen_ziehen_entf_und_rechtsklick(ansicht, app):
    a = ansicht
    v = a.draufsicht
    _stufe(a, "einlage")
    assert a.zapfen_setzen((-12.0, 0.0)) == 0
    assert a.zapfen_setzen((12.0, 0.0)) == 1
    a.zapfen_waehlen(None)
    # Ziehen mit Alt (frei), ein Schritt
    start, ziel = _vp(v, -12.0, 0.0), _vp(v, -8.0, 3.0)
    _maus(v, QEvent.MouseButtonPress, start)
    assert a.zapfen_gewaehlt == 0
    for i in range(1, 6):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * (i / 5), knopf=Qt.NoButton, tasten=Qt.AltModifier)
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=Qt.AltModifier)
    x, y = a.einsatz.zapfen[0]
    assert abs(x + 8.0) < 0.5 and abs(y - 3.0) < 0.5 and _schritte(a)[-1] == "Zapfen verschieben"
    assert a.zapfen_gewaehlt == 0
    # außerhalb gezogen: bleibt, der Befund nennt ihn, die Anzeige ist rot
    assert a.zapfen_verschieben(0, (40.0, 18.0))
    assert any(b.art == "zapfen" and b.zapfen_index == 0 for b in a.befunde)
    assert "Zapfen 1" in a.label_befunde.text() and a.zapfen_items[0].rot
    assert a.label_zapfen_befund.isVisibleTo(a.seite_auswahl)
    a.rueckgaengig()
    # Entf löscht den gewählten
    a.zapfen_waehlen(1)
    v.setFocus()
    a.aktion_entfernen.trigger()
    assert len(a.einsatz.zapfen) == 1 and _schritte(a)[-1] == "Zapfen entfernen" and a.zapfen_gewaehlt is None
    # Rechtsklick: wählt ihn, Menü mit Entfernen
    treffer = v.element_unter(_vp(v, *a.einsatz.zapfen[0]))
    assert treffer == ("zapfen", 0)
    assert a.menue_aktionen(treffer) == [a.aktion_entfernen] and a.zapfen_gewaehlt == 0
    a.menue_abfrage = lambda texte: texte[0]
    a.draufsicht_menue(_vp(v, *a.einsatz.zapfen[0]))
    assert a.einsatz.zapfen == []
    # eine andere Auswahl wählt den Zapfen ab
    a.rueckgaengig()
    a.zapfen_waehlen(0)
    a.waehlen(a.einsatz.werkzeuge[0].id)
    assert a.zapfen_gewaehlt is None and not a.zapfen_items[0].isSelected()


def test_zapfen_automatisch_ein_schritt(ansicht):
    a = ansicht
    assert a.zapfen_automatisch() == 0                               # ohne Einlage nichts
    _stufe(a, "einlage")
    a.zapfen_setzen((0.0, 0.0))
    n = a.zapfen_automatisch()
    assert n == 2 and len(a.einsatz.zapfen) == 2 and _schritte(a)[-1] == "Zapfen automatisch"
    assert "2 Zapfen gesetzt" in a.letzte_meldung
    assert not [b for b in a.befunde if b.art == "zapfen"]
    (x0, _y0), (x1, _y1) = a.einsatz.zapfen
    assert abs(x1 - x0) > 20                                         # weit auseinander
    a.rueckgaengig()
    assert a.einsatz.zapfen == [(0.0, 0.0)]


def test_vorschau_rechnet_mit_zapfen_und_label(ansicht):
    a = ansicht
    _stufe(a, "einlage")
    steuerung = a.vorschau.steuerung
    generation = steuerung._generation
    a.zapfen_setzen((0.0, 0.0))
    assert steuerung._generation > generation and steuerung._auftrag[0].zapfen == [(0.0, 0.0)]
    assert steuerung._auftrag[0].boden_einlage
    generation = steuerung._generation
    a.schalter_label_separat.setChecked(True)
    assert steuerung._generation > generation and steuerung._auftrag[0].label_separat


# Label separat

def test_label_separat_kaestchen_mit_verlauf_und_standard(ansicht, monkeypatch):
    a = ansicht
    k = a.schalter_label_separat
    a._reiter_zeigen(0)
    a.gruppen["beschriftung"].setAufgeklappt(True, merken=False)
    assert k.isVisibleTo(a) and not k.isChecked()
    a.auswahl_schrift.setCurrentIndex(a.auswahl_schrift.findData(em.SCHRIFT_VERTIEFT))
    k.click()
    assert a.einsatz.label_separat and _schritte(a)[-1] == "Label separat"
    assert id(k) in a.hilfekarte._widgets
    a.rueckgaengig()
    assert not a.einsatz.label_separat and not k.isChecked()
    a.wiederholen()
    assert k.isChecked()
    # Dialog „Als Standard setzen“: eigene Zeile mit dem Wert
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    d = VorgabenDialog(a, a.einsatz)
    try:
        assert "label_separat" in d.kaestchen and d.kaestchen["label_separat"].isChecked()
        assert d.wert_labels["label_separat"][0].text() == "an"
        assert d.kaestchen["label_separat"].text() == "Label separat"
        d.kaestchen["schrift"].setChecked(False)
        assert "label_separat" in d.felder() and "schrift" not in d.felder()
        assert "label_separat" in d.hilfekarte.zeilen
    finally:
        d.deleteLater()


def test_zapfen_wandern_mit_dem_werkzeug(ansicht):
    """Zapfen in der Tasche eines verschobenen Werkzeugs gehen mit, im selben Schritt; andere bleiben."""
    a = ansicht
    _stufe(a, "einlage")
    pid = a.einsatz.werkzeuge[0].id
    assert a.verschieben([pid], 0.0, 6.0)                            # Tasche oberhalb der Mitte: y gespiegelt?
    assert a.zapfen_setzen((-12.0, 10.0)) == 0
    a.einsatz.zapfen.append((-12.0, -10.0))         # gespiegelt außerhalb der Tasche, darf nicht mitgehen
    assert a.verschieben([pid], 3.0, -2.0)
    assert a.einsatz.zapfen[0] == pytest.approx((-9.0, 8.0)) and a.einsatz.zapfen[1] == (-12.0, -10.0)
    a.rueckgaengig()
    assert a.einsatz.zapfen[0] == pytest.approx((-12.0, 10.0))


def test_standardbin_auf_einfarbigem_drucker_laesst_mitgedruckt_stehen(fenster, ansicht):
    """Gespeichert „mitgedruckt“, Standarddrucker einfarbig: Der Dialog zeigt es wie die Seitenleiste, mit Warnung;
    unverändert übernommen bleibt die Einstellung. „als Einlage“ im Dialog gilt."""
    from dataclasses import replace
    a = ansicht
    _stufe(a, "zweifarbig")
    mk3s = next(i for i, d in enumerate(fenster.optionen.drucker) if not d.zweifarbig)
    assert fenster.optionen_anwenden(replace(fenster.optionen, standard=mk3s))
    gezeigt, dialoge = [], []
    a.standardbin_abfrage = lambda vorgabe, nur: gezeigt.append(a._standardbin_dialog(vorgabe, nur)) or None
    from werkzeugkontur import gui_einsatz
    alt = gui_einsatz.StandardBinDialog.exec
    gui_einsatz.StandardBinDialog.exec = lambda self: dialoge.append(
        (self.auswahl_farbboden.wirkungslos(), self.auswahl_farbboden.warnung.isVisibleTo(self))) or 1
    try:
        assert not a.standardbin_neu()
    finally:
        gui_einsatz.StandardBinDialog.exec = alt
    assert gezeigt[0]["bodenart"] == "zweifarbig" and dialoge == [(True, True)]
    assert a.auswahl_farbboden.art() == "zweifarbig" and a.auswahl_farbboden.wirkungslos()
    a.standardbin_abfrage = lambda vorgabe, nur: {**vorgabe, **gezeigt[0]}
    assert a.standardbin_neu(fragen=False)
    assert fenster.optionen.bodenart == "zweifarbig"
    assert a.standardbin_neu({**gezeigt[0], "bodenart": "einlage"}, fragen=False)
    assert fenster.optionen.bodenart == "einlage" and a.einsatz.boden_einlage


def test_zapfen_im_bin_mit_faechern_und_gerastet_ziehen(fenster, app):
    """Bin mit Fächern: der Fachboden ist die Einlage, das Werkzeug „Zapfen“ gilt dort (seit Block 135 wieder);
    gesetzte Zapfen lassen sich ziehen, ohne Alt gerastet."""
    a = fenster.einsatz_ansicht
    a.standardbin_neu({"breite": 2, "tiefe": 1, "hoehe": 3, "faecher_x": 1, "faecher_y": 1}, fragen=False)
    assert a.einsatz.faecher is not None
    _stufe(a, "einlage")
    v = a.draufsicht
    assert not a.knopf_zapfen.isHidden() and a.knopf_zapfen.isEnabled()
    assert a.zapfen_setzen((-20.0, 0.0)) == 0
    a.zapfen_gewaehlt = None
    start, ziel = _vp(v, -20.0, 0.0), _vp(v, 9.2, 0.3)
    _maus(v, QEvent.MouseButtonPress, start)
    for i in range(1, 6):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * (i / 5), knopf=Qt.NoButton)
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton)
    x, y = a.einsatz.zapfen[0]
    assert (x, y) != pytest.approx((-20.0, 0.0), abs=0.5) and _schritte(a)[-1] == "Zapfen verschieben"
    assert not [b for b in a.befunde if b.art == "zapfen"]


# Nacharbeit nach der Fable-Prüfung

def _zapfen_im_werkzeug(a, stufe="einlage"):
    """Werkzeug mit Mitte (10, 5), ein Zapfen darin bei (20, 8) und ein freier außerhalb; liefert die Platzierung."""
    _stufe(a, "einlage")
    p = a.einsatz.werkzeuge[0]
    assert a.verschieben([p.id], 10.0 - p.x_mm, 5.0 - p.y_mm)
    assert a.zapfen_setzen((20.0, 8.0)) == 0
    a.einsatz.zapfen.append((-50.0, -20.0))         # frei, außerhalb jeder Tasche: bleibt stehen
    if stufe != "einlage":
        _stufe(a, stufe)
    return a.einsatz.werkzeuge[0]


def test_zapfen_wandern_bei_lage_drehen_spiegeln(ansicht):
    a = ansicht
    p = _zapfen_im_werkzeug(a)
    a.waehlen(p.id)
    assert a._lage("x_mm", 14.0)                                     # X-Feld
    assert a.einsatz.zapfen[0] == pytest.approx((24.0, 8.0)) and a.einsatz.zapfen[1] == (-50.0, -20.0)
    assert a._lage("y_mm", 3.0)                                      # Y-Feld
    assert a.einsatz.zapfen[0] == pytest.approx((24.0, 6.0))
    assert a.drehen(90, [p.id])                                      # um die Mitte des Werkzeugs (14, 3)
    assert a.einsatz.zapfen[0] == pytest.approx((14.0 - 3.0, 3.0 + 10.0))
    a.rueckgaengig()
    assert a.einsatz.zapfen[0] == pytest.approx((24.0, 6.0))
    assert a.spiegeln([p.id])                                        # gespiegelt an der Mitte
    assert a.einsatz.zapfen[0] == pytest.approx((4.0, 6.0))
    assert a.drehung_setzen(p.id, 180)
    assert a.einsatz.zapfen[0] == pytest.approx((24.0, 0.0))
    assert a.einsatz.zapfen[1] == (-50.0, -20.0)


def test_zapfen_wandern_beim_anordnen_und_in_jeder_stufe(ansicht):
    a = ansicht
    p = _zapfen_im_werkzeug(a, stufe="aus")
    assert not a.einsatz.boden_einlage
    assert a.verschieben([p.id], 2.0, 1.0)                           # ausgeblendet, wandert trotzdem
    assert a.einsatz.zapfen[0] == pytest.approx((22.0, 9.0))
    lokal = a.taschen_liste[0].nach_werkzeug((22.0, 9.0))
    a.anordnen()
    t = a.taschen_liste[0]
    assert a.einsatz.zapfen[0] == pytest.approx(tuple(t.nach_bin(lokal)), abs=2e-3)


def test_zapfen_wandern_mit_der_form(ansicht):
    a = ansicht
    _stufe(a, "einlage")
    f = a.form_anlegen(em.FORM_KREIS, (-15.0, 0.0), 12.0)            # hängt am Werkzeug
    assert f is not None
    a.einsatz.zapfen.append((-16.0, 1.0))
    a._anzeigen()
    a.zapfen_gewaehlt = None
    a.form_waehlen(f)
    a._pfeil(5.0, 0.0)
    assert a.einsatz.zapfen[0] == pytest.approx((-11.0, 1.0))


def test_werkzeug_entfernen_nimmt_zapfen_mit(ansicht):
    a = ansicht
    p = _zapfen_im_werkzeug(a)
    assert a.entfernen([p.id])
    assert a.einsatz.zapfen == [(-50.0, -20.0)]
    a.rueckgaengig()
    assert len(a.einsatz.zapfen) == 2 and a.einsatz.zapfen[0] == pytest.approx((20.0, 8.0))


def test_zapfen_auswahl_nach_rueckgaengig_und_neu(ansicht):
    """Gewählt bleibt nur derselbe Zapfen (an seiner Stelle); Entf löscht danach nicht den falschen."""
    a = ansicht
    _stufe(a, "einlage")
    a.zapfen_setzen((-20.0, 0.0))
    a.zapfen_setzen((20.0, 0.0))
    a.zapfen_entfernen(0)
    a.zapfen_waehlen(0)                                              # jetzt der bei x = 20
    a.rueckgaengig()                                                 # der bei x = -20 ist wieder Nummer 1
    assert a.zapfen_gewaehlt == 1
    a.zapfen_entfernen()
    assert a.einsatz.zapfen == [(-20.0, 0.0)]
    a.zapfen_waehlen(0)
    a.neu(fragen=False)
    assert a.zapfen_gewaehlt is None


def test_pfeiltasten_doppelklick_und_automatisch_ohne_aenderung(ansicht, app):
    a = ansicht
    _stufe(a, "einlage")
    a.zapfen_setzen((-20.0, 0.0))
    n = len(_schritte(a))
    a._pfeil(1.0, 0.0)
    a._pfeil(1.0, 0.0)                                               # verschmilzt zu einem Schritt
    assert a.einsatz.zapfen[0] == pytest.approx((-18.0, 0.0)) and len(_schritte(a)) == n + 1
    v = a.draufsicht
    a.knopf_zapfen.click()
    p = _vp(v, 10.0, 0.0)
    _maus(v, QEvent.MouseButtonPress, p)
    _maus(v, QEvent.MouseButtonRelease, p, gedrueckt=Qt.NoButton)
    _maus(v, QEvent.MouseButtonDblClick, p)
    _maus(v, QEvent.MouseButtonRelease, p, gedrueckt=Qt.NoButton)
    assert len(a.einsatz.zapfen) == 2
    QTest.keyClick(v, Qt.Key_Escape)
    assert a.zapfen_automatisch() == 2
    schritte = len(_schritte(a))
    assert a.zapfen_automatisch() == 2
    assert len(_schritte(a)) == schritte and "schon" in a.letzte_meldung


def test_spiel_frei_mit_label_separat_und_zapfen_flaeche(ansicht):
    a = ansicht
    assert a.auswahl_farbboden.art() == "aus" and not a.feld_spiel.isEnabled()
    a.schalter_label_separat.setChecked(True)
    assert a.einsatz.label_separat and a.feld_spiel.isEnabled() and not a.knopf_zapfen_auto.isEnabled()
    # Zapfen: Trefferfläche wächst mit der Mindestgröße der Zeichnung, die Zeichenfläche umfasst sie
    from werkzeugkontur.gui_einsatz import ZAPFEN_MIN_PX, ZapfenItem
    z = ZapfenItem(0, QPointF(0, 0))
    z._skala_setzen(0.5)
    assert z.shape().boundingRect().width() == pytest.approx(2 * ZAPFEN_MIN_PX / 0.5)
    assert z.boundingRect().contains(z.shape().boundingRect())


# Block 135: Werkzeug „Zapfen“ im Bin mit Fächern frei (Block 132 hatte es gesperrt), Klick ohne Wirkung setzt nichts

def test_zapfen_werkzeug_im_bin_mit_faechern_frei(fenster, ansicht, app):
    """Knopf, Taste Z und Rechtsklickmenü wie im Bin ohne Fächer; echte Mausklicks auf den Fachboden setzen Zapfen
    (Fächer und Wände schlucken den Klick nicht), der Modus bleibt bis Esc."""
    a = ansicht
    _stufe(a, "einlage")
    tipp = a.knopf_zapfen.toolTip()
    a.knopf_zapfen.click()
    assert a.draufsicht.zapfen_modus
    a.standardbin_neu({"breite": 2, "tiefe": 1, "hoehe": 3, "faecher_x": 2, "faecher_y": 1}, fragen=False)
    app.processEvents()
    v = a.draufsicht
    assert a.einsatz.faecher is not None and v.zapfen_modus                # das Werkzeug läuft weiter
    assert not a.knopf_zapfen.isHidden() and a.knopf_zapfen.isEnabled() and a.knopf_zapfen.toolTip() == tipp
    assert a.aktion_zapfen.isEnabled() and a.aktion_zapfen in a.menue_aktionen(None)
    treffer = v.element_unter(_vp(v, -20.0, 0.0))                         # Rechtsklick in ein Fach
    assert treffer is not None and treffer[0] == "fach"
    assert a.aktion_zapfen in a.menue_aktionen(treffer) and a.aktion_zapfen_auto in a.menue_aktionen(treffer)
    assert a.knopf_mulde.toolTip() != tipp                                # die übrige Zeichenleiste bleibt gesperrt
    QTest.keyClick(v, Qt.Key_Escape)
    assert not v.zapfen_modus
    QTest.keyClick(v, Qt.Key_Z)
    assert v.zapfen_modus
    _klick(v, -20.0, 0.0)                                                 # linkes Fach
    _klick(v, 20.0, 0.0)                                                  # rechtes Fach
    app.processEvents()
    assert len(a.einsatz.zapfen) == 2 and v.zapfen_modus
    assert a.einsatz.zapfen[0] == pytest.approx((-20.0, 0.0), abs=0.3)
    assert not [b for b in a.befunde if b.art == "zapfen"]
    assert _schritte(a)[-2:] == ["Zapfen setzen", "Zapfen setzen"]
    # auf die Trennwand: kein Zapfen, der Grund steht sofort in der Statuszeile
    _klick(v, 0.0, 0.0)
    assert len(a.einsatz.zapfen) == 2 and a.letzte_meldung == (
        "Kein Zapfen gesetzt: Die Bohrung muss ganz in einem farbigen Bereich innerhalb der Stapellippe liegen.")
    QTest.keyClick(v, Qt.Key_Escape)
    assert a.zapfen_automatisch() > 0


def test_zapfen_frei_nach_rueckgaengig_und_wiederholen(fenster, ansicht, app):
    a = ansicht
    _stufe(a, "einlage")
    a.standardbin_neu({"breite": 2, "tiefe": 1, "hoehe": 3, "faecher_x": 2, "faecher_y": 1}, fragen=False)
    app.processEvents()
    assert a.einsatz.faecher is not None and a.knopf_zapfen.isEnabled()
    a.rueckgaengig()
    app.processEvents()
    assert a.einsatz.faecher is None and a.knopf_zapfen.isEnabled() and a.aktion_zapfen.isEnabled()
    a.wiederholen()
    app.processEvents()
    assert a.einsatz.faecher is not None
    assert a.knopf_zapfen.isEnabled() and a.aktion_zapfen.isEnabled() and a.knopf_zapfen_auto.isEnabled()
    _stufe(a, "aus")
    assert a.knopf_zapfen.isHidden() and not a.aktion_zapfen.isEnabled()


def test_klick_ohne_wirkung_setzt_keinen_zapfen_und_nennt_den_grund(ansicht, app):
    """Auch im Bin ohne Fächer: in vertiefter Schrift der Einlage trägt kein Zapfen, der Klick setzt nichts und nennt
    den Grund; zweifarbige Schrift trägt. Ziehen an eine solche Stelle bleibt erlaubt (Befund wie bisher)."""
    a = ansicht
    _stufe(a, "einlage")
    a.einsatz.schrift = em.SCHRIFT_VERTIEFT
    assert a._aendern("Text", lambda e: em.text_anlegen(e, a.bib, (-15.0, 0.0), "IN"))
    v = a.draufsicht
    a.knopf_zapfen.click()
    schritte = len(_schritte(a))
    _klick(v, -15.0, 0.0)
    assert a.einsatz.zapfen == [] and len(_schritte(a)) == schritte and v.zapfen_modus
    assert a.letzte_meldung == ("Kein Zapfen gesetzt: In ausgesparter oder vertiefter Schrift und unter einem Label "
                                "hält er nicht.")
    _klick(v, 15.0, 0.0)
    assert len(a.einsatz.zapfen) == 1 and a.letzte_meldung == "Zapfen 1 gesetzt."
    assert a.zapfen_verschieben(0, (-15.0, 0.0))                          # Ziehen: steht dort, mit Befund
    assert [b.art for b in a.befunde if b.zapfen_index == 0] == ["zapfen"]
    a.einsatz.schrift = em.SCHRIFT_ZWEIFARBIG
    assert a.zapfen_setzen((-15.0, 0.0)) == 1                             # zweifarbig trägt
    from werkzeugkontur.sprache import tx
    for grund in ("schrift", "loch", "sparboden", "boden"):
        assert tx(f"einsatz.zapfen.kein_{grund}").startswith("Kein Zapfen gesetzt: ")


def test_zweifarbig_gefuellt_bei_einlage_auch_auf_einfarbigem_drucker(fenster, ansicht):
    """Peter 30.11.2026: bei „als Einlage“ ist „zweifarbig gefüllt“ auch mit einfarbigem Standarddrucker wählbar (die
    Einlage läuft auf einem mehrfarbigen Drucker), nur ein Hinweis; sonst bleibt es gesperrt."""
    a = ansicht
    mk3s = next(i for i, d in enumerate(fenster.optionen.drucker) if not d.zweifarbig)
    from dataclasses import replace
    assert fenster.optionen_anwenden(replace(fenster.optionen, standard=mk3s))
    a.eigenschaft_setzen("schrift", em.SCHRIFT_VERTIEFT)
    k = a.auswahl_schrift
    eintrag = k.model().item(k.findData(em.SCHRIFT_ZWEIFARBIG))
    assert not eintrag.isEnabled()
    _stufe(a, "einlage")
    eintrag = k.model().item(k.findData(em.SCHRIFT_ZWEIFARBIG))
    assert eintrag.isEnabled() and "Mehrfarbdruck" in eintrag.toolTip()
    a.eigenschaft_setzen("schrift", em.SCHRIFT_ZWEIFARBIG)
    assert a._aendern("Text", lambda e: em.text_anlegen(e, a.bib, (-15.0, 0.0), "IN"))
    assert [b.art for b in a.befunde if b.art.startswith("einlage")] == ["einlage_zweifarbig"]
    # Schrift nur in der Einlage: kein „gefüllte Schrift wird vertieft“ an der Schrift; auf der Oberfläche schon
    assert "vertieft" not in a.label_schrift_hinweis.text()
    assert a._aendern("Text", lambda e: em.text_anlegen(e, a.bib, (0.0, 15.5), "OBEN"))
    assert "vertieft" in a.label_schrift_hinweis.text()
    # Block 136: auch im Bin mit Fächern kommt Schrift in die Einlage, „zweifarbig gefüllt“ ist dort frei
    a.eigenschaft_setzen("schrift", em.SCHRIFT_VERTIEFT)
    a.standardbin_neu({"breite": 2, "tiefe": 1, "hoehe": 3, "faecher_x": 2, "faecher_y": 1}, fragen=False)
    a.einsatz.schrift = em.SCHRIFT_VERTIEFT
    a._anzeigen()
    assert k.model().item(k.findData(em.SCHRIFT_ZWEIFARBIG)).isEnabled() == a.einsatz.boden_einlage
    a.einsatz.bodenart = em.BODEN_AUS
    a._anzeigen()
    assert not k.model().item(k.findData(em.SCHRIFT_ZWEIFARBIG)).isEnabled()
