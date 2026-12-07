# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 144 Spur C2: Werkzeuglinie in der Oberfläche des Einsatzes (offscreen).

Gruppe „Taschen“ (Schalter, Breite, Abstand, Kurzinfo, nur im Expertenmodus, gesperrt ohne mitgedruckten Farbboden),
„Tasche dieses Werkzeugs“ (Überschreibung samt „Auf Standard“ und Hinweis zum Mindestmodul), „● angepasst“ und
Hinweiszeile, Band in der Draufsicht, Dialog „Als Standard setzen“.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QStackedWidget, QWidget

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur.bausteine import expertenmodus_aktiv
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Linie
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog, zeile_text

SILHOUETTE = [(0, -11), (50, -11), (50, -4), (90, -4), (105, -1.5), (105, 1.5), (90, 4), (50, 4), (50, 11), (0, 11)]
HUELLE = [(0, -11), (50, -11), (105, -1.5), (105, 1.5), (50, 11), (0, 11)]


def _poly(p) -> Kontur:
    return Kontur([Segment(tuple(map(float, p[i])), tuple(map(float, p[(i + 1) % len(p)]))) for i in range(len(p))])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Schraubendreher", _poly(HUELLE), hoehe_mm=12.0, kennung="sd",
                          linie=Linie(_poly(SILHOUETTE), False, 0.0)))
    bib.speichern(Eintrag("Klotz", _poly([(0, 0), (40, 0), (40, 20), (0, 20)]), hoehe_mm=5.0, kennung="klotz"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Ablage")
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.show()
    app.processEvents()
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster, app):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    app.processEvents()
    a = fenster.einsatz_ansicht
    a.eigenschaft_setzen("groesse_automatisch", False)
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    return a


def _farbboden(a, art: str) -> None:
    a.auswahl_farbboden.art_setzen(art)
    a._farbboden_melden()
    QApplication.processEvents()


def _sichtbar(w: QWidget) -> bool:
    """Wie in `test_expertenmodus`: kein Vorfahr unterhalb des Fensters ist ausdrücklich versteckt, außer Seiten eines
    Stapels, Seiten des Reiters „Auswahl“ und Inhalten eingeklappter Gruppen."""
    while w is not None:
        eltern = w.parentWidget()
        if eltern is None or w.isWindow():
            return True
        if w.isHidden():
            seite = (isinstance(eltern, QStackedWidget) or w.objectName().startswith("auswahl_")
                     or getattr(eltern, "inhalt", None) is w or any(getattr(v, "seite_auswahl", None) is w
                                                                    for v in _vorfahren(w)))
            if not seite:
                return False
        w = eltern
    return True


def _vorfahren(w: QWidget):
    while w is not None:
        yield w
        w = w.parentWidget()


def test_gruppe_taschen_zeilen_nur_im_expertenmodus_und_gesperrt_ohne_farbe(fenster, ansicht, app):
    a = ansicht
    felder = (a.schalter_werkzeuglinie, a.feld_linie_breite, a.feld_linie_abstand)
    assert all(_sichtbar(w) for w in felder)
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    assert not any(_sichtbar(w) for w in felder)
    fenster.expertenmodus_setzen(True)
    sd = a.hinzufuegen("sd", -20.0, 0.0)
    a.hinzufuegen("klotz", 40.0, 0.0)
    assert sd
    assert a.label_linie_anzahl.text() == "1 von 2 Werkzeugen"
    _farbboden(a, em.BODEN_AUS)
    assert not any(w.isEnabled() for w in felder)
    assert a.feld_linie_breite.toolTip() == "Nur mit mitgedrucktem Farbboden"
    _farbboden(a, em.BODEN_ZWEIFARBIG)
    assert all(w.isEnabled() for w in felder)
    assert a.einsatz.bodenart == em.BODEN_ZWEIFARBIG
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    assert not a.gruppen["taschen"].angepasst
    # versteckte Werte bleiben wirksam, „● angepasst“ und Hinweiszeile
    assert a.eigenschaft_setzen("linie_breite_mm", 0.8)
    app.processEvents()
    assert a.gruppen["taschen"].angepasst
    assert a.gruppen["taschen"].title() in a.label_expertenwerte.text()
    assert a.taschen_liste[0].linie_breite_mm == 0.8
    # Farbboden aus oder als Einlage: der Wert wirkt nicht, also nicht angepasst
    for art in (em.BODEN_AUS, em.BODEN_EINLAGE):
        _farbboden(a, art)
        a._experten_hinweis()
        assert not a.gruppen["taschen"].angepasst
    fenster.expertenmodus_setzen(True)
    # als Einlage gesperrt wie bei „aus“
    _farbboden(a, em.BODEN_EINLAGE)
    assert not any(w.isEnabled() for w in felder)
    assert a.schalter_werkzeuglinie.toolTip() == "Nur mit mitgedrucktem Farbboden"


def test_einsatz_werte_setzen_begrenzen_und_rueckgaengig(fenster, ansicht, app):
    a = ansicht
    a.hinzufuegen("sd", 0.0, 0.0)
    _farbboden(a, em.BODEN_ZWEIFARBIG)
    assert a.eigenschaft_setzen("linie_abstand_mm", 2.0)
    assert a.eigenschaft_setzen("linie_abstand_mm", 0.3)
    assert a.einsatz.linie_abstand_mm == 0.3
    assert a.eigenschaft_setzen("linie_abstand_mm", 0.02)
    assert a.einsatz.linie_abstand_mm == 0.1                      # mindestens 0,1 mm (Block 144f)
    assert a.feld_linie_abstand.minimum() == 0.1 and a.feld_wz_linie_abstand.minimum() == 0.1
    a.feld_linie_abstand.setValue(2.5)
    assert a.einsatz.linie_abstand_mm == 2.5
    a.schalter_werkzeuglinie.setChecked(False)
    assert a.einsatz.werkzeuglinie is False and not a.taschen_liste[0].linie_an
    assert not a.linien_baender
    a.rueckgaengig()
    assert a.einsatz.werkzeuglinie is True and a.linien_baender


def test_tasche_dieses_werkzeugs_ueberschreiben_und_auf_standard(fenster, ansicht, app):
    a = ansicht
    sd = a.hinzufuegen("sd", -20.0, 0.0)
    klotz = a.hinzufuegen("klotz", 40.0, 0.0)
    _farbboden(a, em.BODEN_ZWEIFARBIG)
    a.waehlen(klotz)
    app.processEvents()
    assert a.bereich_wz_linie.isHidden()                         # ohne Linienebene keine Zeilen
    a.waehlen(sd)
    app.processEvents()
    assert not a.bereich_wz_linie.isHidden()
    assert a.schalter_wz_linie.isChecked() and a.feld_wz_linie_breite.value() == 1.0
    assert not a.knopf_standard.isEnabled()
    a.feld_wz_linie_breite.setValue(0.8)
    p = a.einsatz.platzierung(sd)
    assert p.linie_breite_mm == 0.8 and p.linie is None
    assert a.feld_wz_linie_breite.font().bold() and not a.feld_wz_linie_abstand.font().bold()
    assert a.knopf_standard.isEnabled()
    # gelber Hinweis: Breite unter dem Mindestmodul des Druckers
    assert not a.huelle_wz_linie_hinweis.isHidden()
    assert "0,8 mm" in a.label_wz_linie_hinweis.text() and "Gedruckt wird trotzdem" in a.label_wz_linie_hinweis.text()
    assert any(b.art == "linie_breite" for b in a.befunde)
    a.werkzeug_linie_setzen(sd, "linie_abstand_mm", 0.05)
    assert p.linie_abstand_mm == 0.1
    a.schalter_wz_linie.setChecked(False)
    assert p.linie is False and sd not in a.linien_baender
    # Werkzeugtaschen im Hinweis des einfachen Modus, Link auf der Werkzeugseite
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    assert "Werkzeugtaschen" in a.label_expertenwerte.text()
    assert a.experten_links["werkzeug"].isVisibleTo(a.auswahl_seiten["werkzeug"])
    fenster.expertenmodus_setzen(True)
    app.processEvents()
    a.aktion_auf_standard.trigger()
    assert not p.linie_ueberschrieben
    assert a.huelle_wz_linie_hinweis.isHidden() and not a.knopf_standard.isEnabled()
    # Farbboden aus oder als Einlage: Zeilen gesperrt, eigene Linienwerte zählen nicht als „angepasst“
    a.feld_wz_linie_breite.setValue(1.5)
    assert p.linie_ueberschrieben
    for art in (em.BODEN_AUS, em.BODEN_EINLAGE):
        _farbboden(a, art)
        a.waehlen(sd)
        app.processEvents()
        assert not a.schalter_wz_linie.isEnabled()
        assert a.schalter_wz_linie.toolTip() == "Nur mit mitgedrucktem Farbboden"
        assert not a._abw_tasche(p, a._linie_mitgedruckt())
        fenster.expertenmodus_setzen(False)
        app.processEvents()
        assert a.zeile_expertenwerte.isHidden() or "Werkzeugtaschen" not in a.label_expertenwerte.text()
        fenster.expertenmodus_setzen(True)
        app.processEvents()


def test_band_in_der_draufsicht(fenster, ansicht, app):
    a = ansicht
    sd = a.hinzufuegen("sd", 0.0, 0.0)
    _farbboden(a, em.BODEN_AUS)
    assert a.items[sd].band is None
    _farbboden(a, em.BODEN_ZWEIFARBIG)
    band = a.items[sd].band
    assert band is not None and band.parentItem() is a.items[sd]
    # Block 144f: Mittellinie als kosmetische Linie, doppelt so dick wie die Werkzeugkontur, ohne Füllung
    stift = band.pen()
    assert stift.color().name() in ("#a8e600", "#4d7300") and stift.isCosmetic()
    assert stift.widthF() == 2 * a.items[sd].stift_werkzeug().widthF()
    assert band.brush().style() == Qt.NoBrush
    r = band.path().boundingRect()
    assert 90 < r.width() < 105 and 15 < r.height() < 22
    _farbboden(a, em.BODEN_EINLAGE)                          # als Einlage keine Linie (Variante c)
    assert a.items[sd].band is None and not a.linien_baender


def test_vorgaben_dialog_zeile_werkzeuglinie(fenster, ansicht, app):
    a = ansicht
    a.eigenschaft_setzen("linie_breite_mm", 1.5)
    dialog = VorgabenDialog(a, a.einsatz)
    try:
        assert "werkzeuglinie" in dialog.kaestchen
        assert set(em.EINSATZ_VORGABE_LINIE) <= set(dialog.felder())
    finally:
        dialog.close()
    assert zeile_text("werkzeuglinie", em.einsatz_vorgaben_werte(a.einsatz)) == "an, Breite 1,5 mm, Abstand 1,0 mm"


def test_expertenmodus_bleibt_an_nach_den_tests():
    assert expertenmodus_aktiv()
