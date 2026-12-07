# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 144 Spur A: Expertenmodus. Schalter in den Optionen und in der Kopfleiste, Baustein `nur_experte`,
„● angepasst“, Hinweiszeile im Reiter Einsatz, Stichproben aus der Tabelle „Nur im Expertenmodus sichtbar“, Kürzel
versteckter Werkzeuge und die Gruppe Fächer (nur bei einem Bin mit Fächern).

Die Tests starten wie alle anderen im Expertenmodus (`conftest._expertenmodus_an`) und schalten selbst um."""

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QStackedWidget, QWidget

from werkzeugkontur import bausteine
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import optionen as op
from werkzeugkontur import pipeline
from werkzeugkontur.bausteine import Gruppe, expertenmodus_aktiv, expertenmodus_anwenden, nur_experte
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, BEREICH_SCHUBLADE, Hauptfenster, Modus
from werkzeugkontur.gui_einsatz import STANDARDBIN_FAECHER, STANDARDBIN_VOLL
from werkzeugkontur.gui_optionen import DruckerDialog, OptionenDialog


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
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Ablage")
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.show()
    app.processEvents()
    yield f
    f.close()


def _gespeichert(f) -> dict:
    return json.loads(Path(f.einstellungsdatei).read_text(encoding="utf-8"))


def _sichtbar(w: QWidget) -> bool:
    """Sichtbar, sobald Bereich, Seite und Gruppe gezeigt werden: kein Vorfahr unterhalb des Fensters ist ausdrücklich
    versteckt, außer Seiten eines Stapels, Seiten des Reiters „Auswahl“ und Inhalten eingeklappter Gruppen."""
    while w is not None:
        eltern = w.parentWidget()
        if eltern is None or w.isWindow():
            return True                                     # das Fenster selbst darf zu sein (Dialog nicht gezeigt)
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


# Optionen und Schalter


def test_option_laden_und_schreiben(tmp_path, monkeypatch):
    monkeypatch.setattr(op, "EXPERTENMODUS_STANDARD", False)
    o, _ = op.laden({}, tmp_path)
    assert o.expertenmodus is False                          # Standard: einfacher Modus
    o, _ = op.laden({op.SCHLUESSEL_EXPERTENMODUS: True}, tmp_path)
    assert o.expertenmodus is True
    o, _ = op.laden({op.SCHLUESSEL_EXPERTENMODUS: "ja"}, tmp_path)
    assert o.expertenmodus is False                          # Unsinn gilt als fehlend
    extra: dict = {}
    op.schreiben(o.__class__(tmp_path, expertenmodus=True), extra)
    assert extra[op.SCHLUESSEL_EXPERTENMODUS] is True


def test_programm_startet_ohne_einstellung_im_einfachen_modus(app, tmp_path, monkeypatch):
    monkeypatch.setattr(op, "EXPERTENMODUS_STANDARD", False)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    try:
        assert not expertenmodus_aktiv() and not f.knopf_experte.isChecked()
        assert f.werkzeug_knoepfe[Modus.SYMMETRIE].isHidden()
    finally:
        f.close()


def test_schnellschalter_wirkt_live_und_wird_gespeichert(fenster, app):
    f = fenster
    assert expertenmodus_aktiv() and f.knopf_experte.isChecked()
    f.knopf_experte.click()
    app.processEvents()
    assert not expertenmodus_aktiv() and f.optionen.expertenmodus is False
    assert _gespeichert(f)[op.SCHLUESSEL_EXPERTENMODUS] is False
    assert not _sichtbar(f.einsatz_ansicht.gruppen["fuss"])
    f.knopf_experte.click()
    app.processEvents()
    assert expertenmodus_aktiv() and _gespeichert(f)[op.SCHLUESSEL_EXPERTENMODUS] is True
    assert _sichtbar(f.einsatz_ansicht.gruppen["fuss"])


def test_optionen_dialog_schaltet_und_synchronisiert_den_schalter(fenster, app):
    f = fenster
    d = OptionenDialog(f.optionen, f)
    try:
        assert d.schalter_experte.isChecked()
        d.schalter_experte.setChecked(False)
        f.optionen_anwenden(d.ergebnis())
    finally:
        d.close()
    app.processEvents()
    assert not expertenmodus_aktiv() and not f.knopf_experte.isChecked()
    assert _gespeichert(f)[op.SCHLUESSEL_EXPERTENMODUS] is False
    # im einfachen Modus: Farbschicht und Spiel auf der Seite Einsatz ausgeblendet, der Haken steht aus
    d = OptionenDialog(f.optionen, f, bereich="einsatz")
    try:
        assert not d.schalter_experte.isChecked()
        assert not _sichtbar(d.feld_farbschicht) and not _sichtbar(d.feld_spiel)
        assert _sichtbar(d.auswahl_farbboden)
    finally:
        d.close()


def test_drucker_dialog_ohne_mindestmodul_und_turm(app):
    expertenmodus_anwenden(False)
    d = DruckerDialog(op.dr.H2D_EIN, [])
    try:
        assert d.feld_mindestmodul.isHidden() and d.haken_turm.isHidden()
        assert all(feld.isHidden() for feld in d.felder_turm)
        assert not d.feld_name.isHidden() and not d.haken_zweifarbig.isHidden()
        assert d.ergebnis().mindestmodul_mm == op.dr.H2D_EIN.mindestmodul_mm        # Wert gilt weiter
    finally:
        d.close()
    expertenmodus_anwenden(True)
    d = DruckerDialog(op.dr.H2D_EIN, [])
    try:
        assert not d.feld_mindestmodul.isHidden() and not d.haken_turm.isHidden()
    finally:
        d.close()


# Baustein


def test_baustein_gruppe_merkt_den_wunsch_der_seite(app):
    wurzel = QWidget()
    g = Gruppe("Test")
    from PySide6.QtWidgets import QVBoxLayout
    QVBoxLayout(wurzel).addWidget(g)
    feld = QCheckBox("Wert")
    zeile = bausteine.huelle(feld)
    g.inhalt_layout.addWidget(zeile)
    wert = {"an": False}
    nur_experte(zeile, abweichend=lambda: wert["an"])
    wurzel.show()
    expertenmodus_anwenden(False)
    assert zeile.isHidden() and not feld.isHidden()          # der Behälter, nicht das Feld
    assert not g.angepasst
    wert["an"] = True
    bausteine.experten_hinweise_aktualisieren()
    assert g.angepasst and g.label_angepasst.isVisibleTo(g)
    assert "Expertenmodus" in g.kopf.toolTip()
    expertenmodus_anwenden(True)
    assert not zeile.isHidden() and not g.angepasst        # im Expertenmodus kein Hinweis
    # ganze Gruppe: Wunsch der Seite (aus) bleibt beim Umschalten erhalten
    nur_experte(g)
    g.setVisible(False)
    expertenmodus_anwenden(False)
    expertenmodus_anwenden(True)
    assert g.isHidden()
    g.setVisible(True)
    assert not g.isHidden()
    expertenmodus_anwenden(False)
    assert g.isHidden()
    g.setVisible(True)                                       # Seite will zeigen, der einfache Modus nicht
    assert g.isHidden()
    expertenmodus_anwenden(True)
    assert not g.isHidden()
    wurzel.close()
    wurzel.deleteLater()


# Erfassung


def test_erfassung_einfach(fenster, app):
    f = fenster
    f.expertenmodus_setzen(False)
    app.processEvents()
    assert f.werkzeug_knoepfe[Modus.SYMMETRIE].isHidden()
    assert not f.modus_aktionen[Modus.SYMMETRIE].isVisible()
    assert not _sichtbar(f.schalter_helligkeit) and not _sichtbar(f.knopf_pipette)
    assert not _sichtbar(f.bereichsleiste) and not _sichtbar(f.schalter_innen)
    assert not _sichtbar(f.radio_polygon)
    for w in (f.feld_luecken, f.knopf_uebertragen, f.feld_toleranz, f.feld_offset, f.feld_umriss,
              f.werkzeug_knoepfe[Modus.FEINSCHLIFF], f.werkzeug_knoepfe[Modus.MESSEN]):
        assert _sichtbar(w), w
    assert not f.knopf_seite_tauschen.isVisibleTo(f.rahmen_symmetrie)
    f.expertenmodus_setzen(True)
    app.processEvents()
    assert not f.werkzeug_knoepfe[Modus.SYMMETRIE].isHidden()
    assert _sichtbar(f.schalter_helligkeit) and _sichtbar(f.radio_polygon)


def test_erfassung_angepasst_bei_versteckten_werten(fenster, app):
    f = fenster
    f.schalter_innen.setChecked(True)
    f.radio_polygon.setChecked(True)
    f.expertenmodus_setzen(False)
    app.processEvents()
    assert f.gruppe_erweitert.angepasst and f.gruppe_kontur.angepasst
    assert f.einst.innenkonturen is True                    # Wert wirkt weiter
    f.expertenmodus_setzen(True)
    assert not f.gruppe_erweitert.angepasst and not f.gruppe_kontur.angepasst
    f.schalter_innen.setChecked(False)
    f.radio_geometrie.setChecked(True)
    f.expertenmodus_setzen(False)
    assert not f.gruppe_erweitert.angepasst and not f.gruppe_kontur.angepasst


def test_erfassung_kuerzel_symmetrie_greift_im_einfachen_modus_nicht(fenster, app):
    f = fenster
    f.activateWindow()
    f.vorschau.setFocus()
    f.expertenmodus_setzen(False)
    app.processEvents()
    QTest.keyClick(f.vorschau, Qt.Key_S)
    app.processEvents()
    assert f.vorschau.modus is not Modus.SYMMETRIE
    f.expertenmodus_setzen(True)
    app.processEvents()
    QTest.keyClick(f.vorschau, Qt.Key_S)
    app.processEvents()
    assert f.vorschau.modus is Modus.SYMMETRIE
    f.expertenmodus_setzen(False)                            # der laufende Modus endet
    assert f.vorschau.modus is Modus.ZEIGER


# Einsatz


@pytest.fixture
def ansicht(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    QApplication.processEvents()
    return fenster.einsatz_ansicht


def test_einsatz_tabelle_stichproben(fenster, ansicht, app):
    a = ansicht
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    versteckt = [a.knoepfe_form[em.FORM_LANGLOCH], a.knoepfe_form[em.FORM_SECHSKANT], a.knopf_linie, a.knopf_code,
                 a.schalter_lippe, a.gruppen["fuss"], a.gruppen["ueberstand"], a.feld_boden, a.schalter_boden_sparen,
                 a.feld_steg, a.feld_farbschicht, a.feld_spiel, a.farben.feld_farbschicht, a.farben.feld_spiel,
                 a.gruppe_tasche_werkzeug, a.feld_mulde_tiefe, a.knopf_mulde_tiefe, a.feld_mulde_rundung,
                 a.feld_form_radius, a.schalter_form_gleich, a.feld_form_hoehe, a.schalter_form_farbig]
    for w in versteckt:
        assert not _sichtbar(w), w.accessibleName() or w
    sichtbar = [a.knopf_raster, a.knoepfe_form[em.FORM_KREIS], a.knopf_text, a.knopf_mulde, a.feld_offset,
                a.feld_taschentiefe, a.feld_fase, a.auswahl_farbboden, a.gruppen["beschriftung"], a.feld_hoehe,
                a.feld_mulde_breite, a.feld_form_breite, a.feld_form_drehung]
    for w in sichtbar:
        assert _sichtbar(w), w.accessibleName() or w
    for aktion in (a.aktion_langloch, a.aktion_sechskant, a.aktion_linie, a.aktion_code, a.menue_scoop,
                   a.menue_form_scoop, a.aktion_kopie):
        assert not aktion.isVisible(), aktion.text()
    assert a.aktion_kreis.isVisible() and a.aktion_text.isVisible()
    # Zeichenleiste: kein doppelter Trenner, wo „Schnitt“ fehlt
    assert a._trenner_schnitt.isHidden()
    fenster.expertenmodus_setzen(True)
    app.processEvents()
    for w in versteckt:
        if w is not a.gruppe_tasche_werkzeug:
            assert _sichtbar(w), w.accessibleName() or w
    assert all(x.isVisible() for x in (a.aktion_langloch, a.menue_scoop, a.aktion_kopie))


def test_einsatz_werte_bleiben_wirksam_und_angepasst(fenster, ansicht, app):
    a = ansicht
    a.eigenschaft_setzen("steg_mm", 5.0)
    a.eigenschaft_setzen("lippe", False)
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    assert a.einsatz.steg_mm == 5.0 and a.einsatz.lippe is False
    assert a.gruppen["taschen"].angepasst and a.gruppen["groesse"].angepasst
    assert not a.gruppen["anzeige"].angepasst
    assert a.zeile_expertenwerte.isVisibleTo(a.seite_einsatz)
    text = a.label_expertenwerte.text()
    assert a.gruppen["taschen"].title() in text and a.gruppen["groesse"].title() in text
    assert a.gruppen["fuss"].title() not in text                          # Fuß wie Standard
    a.eigenschaft_setzen("steg_mm", em.STEG_STANDARD_MM)
    a.eigenschaft_setzen("lippe", True)
    app.processEvents()
    assert not a.gruppen["taschen"].angepasst
    assert not a.zeile_expertenwerte.isVisibleTo(a.seite_einsatz)


def test_einsatz_hinweiszeile_schaltet_in_den_expertenmodus(fenster, ansicht, app):
    a = ansicht
    a._loch("magnete", True)
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    assert a.zeile_expertenwerte.isVisibleTo(a.seite_einsatz)
    assert a.gruppen["fuss"].title() in a.label_expertenwerte.text()
    assert a.gruppen["ueberstand"].title() not in a.label_expertenwerte.text()
    assert a.einsatz.loecher.magnete                                      # Wert wirkt weiter
    a.label_expertenwerte.linkActivated.emit("experte")
    app.processEvents()
    assert expertenmodus_aktiv() and fenster.knopf_experte.isChecked()
    assert _gespeichert(fenster)[op.SCHLUESSEL_EXPERTENMODUS] is True
    assert not a.zeile_expertenwerte.isVisibleTo(a.seite_einsatz)
    assert _sichtbar(a.gruppen["fuss"])


def test_einsatz_kuerzel_versteckter_werkzeuge_greifen_nicht(fenster, ansicht, app):
    a = ansicht
    v = a.draufsicht
    fenster.activateWindow()
    v.setFocus()
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    for taste in (Qt.Key_O, Qt.Key_H, Qt.Key_L, Qt.Key_D):
        QTest.keyClick(v, taste)
        app.processEvents()
        assert v.form_modus is None and not v.linien_modus and not v.text_modus, taste
    QTest.keyClick(v, Qt.Key_K)                                        # Kreis bleibt
    app.processEvents()
    assert v.form_modus == em.FORM_KREIS
    v.form_modus_setzen(None)
    fenster.expertenmodus_setzen(True)
    app.processEvents()
    QTest.keyClick(v, Qt.Key_O)
    app.processEvents()
    assert v.form_modus == em.FORM_LANGLOCH
    fenster.expertenmodus_setzen(False)                                # laufendes Langloch endet
    assert v.form_modus is None


def test_vorhandene_expertenelemente_bleiben_bedienbar(fenster, ansicht, app):
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    id = a.form_anlegen(em.FORM_LANGLOCH, (20.0, 0.0), 10.0, 30.0)
    assert id is not None
    fenster.expertenmodus_setzen(False)
    a.form_waehlen(None)
    a.form_waehlen(id)
    app.processEvents()
    assert a.form_gewaehlt == id and a.auswahl_seiten["form"].isVisibleTo(a.seite_auswahl)
    assert a.form_setzen(id, "drehung_grad", 30.0)                     # bearbeiten geht
    a.aktion_entfernen.trigger()                                       # löschen geht
    assert all(f.id != id for f in a.einsatz.formen)


def _maus(view, art, punkt, gedrueckt=Qt.LeftButton):
    ereignis = QMouseEvent(art, QPointF(punkt), view.viewport().mapToGlobal(QPointF(punkt)), Qt.LeftButton,
                           gedrueckt, Qt.NoModifier)
    QApplication.sendEvent(view.viewport(), ereignis)


def _kantenpunkt(o, aussen_mm: float = 0.3) -> QPointF:
    u = o.umrisse[0][0]
    i = int(np.argmax(np.linalg.norm(np.roll(u, -1, axis=0) - u, axis=1)))
    p0, p1 = u[i], u[(i + 1) % len(u)]
    t = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.array([t[1], -t[0]])
    m = (p0 + p1) / 2
    if o.abstand((m + n * aussen_mm)[None])[0] > 0:
        n = -n
    q = m + n * aussen_mm
    return QPointF(float(q[0]), float(-q[1]))


def test_oeffnung_im_einfachen_modus_nicht_anklickbar(fenster, ansicht, app):
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    eins = a.hinzufuegen("stab", 0.0, -15.0)
    app.processEvents()
    v = a.draufsicht
    o = em.oeffnung_suchen(a.oeffnungen_liste, eins)
    punkt = v.mapFromScene(_kantenpunkt(o))
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    app.processEvents()
    assert a.oeffnungen_gewaehlt == []
    fenster.expertenmodus_setzen(True)
    app.processEvents()
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    app.processEvents()
    assert [x.kennung for x in a.oeffnungen_gewaehlt] == [eins]
    fenster.expertenmodus_setzen(False)                                # gewählte Öffnung wird abgewählt
    assert a.oeffnungen_gewaehlt == []


def test_export_ohne_einsatz_datei_im_einfachen_modus(fenster, ansicht, export_wahl, tmp_path):
    a = ansicht
    a.hinzufuegen("stab")
    aufrufe: list = []
    export_wahl(None, aufrufe=aufrufe)
    fenster.expertenmodus_setzen(False)
    a.exportieren(befunde_fragen=False)
    assert "json" not in [f.schluessel for f in aufrufe[-1]["formate"]]
    fenster.expertenmodus_setzen(True)
    a.exportieren(befunde_fragen=False)
    assert "json" in [f.schluessel for f in aufrufe[-1]["formate"]]


def test_faecher_gruppe_nur_bei_bin_mit_faechern(fenster, ansicht, app):
    """Unabhängig vom Modus: die Gruppe Fächer erscheint nur mit Fächerplan (Standard-Bin „Fächer“)."""
    a = ansicht
    g = a.gruppen["faecher"]
    assert not _sichtbar(g)                                            # leerer Einsatz ohne Fächer
    assert a.standardbin_neu({"art": STANDARDBIN_FAECHER, "faecher_x": 2, "faecher_y": 1}, fragen=False)
    app.processEvents()
    assert a.einsatz.faecher is not None and _sichtbar(g)
    fenster.expertenmodus_setzen(False)
    assert _sichtbar(g)                                                # auch im einfachen Modus
    assert a.standardbin_neu({"art": STANDARDBIN_VOLL}, fragen=False)
    app.processEvents()
    assert a.einsatz.faecher is None and not _sichtbar(g)
    fenster.expertenmodus_setzen(True)
    assert not _sichtbar(g)


# Schublade


def test_schublade_einfach(fenster, app):
    f = fenster
    f.bereich_setzen(BEREICH_SCHUBLADE)
    s = f.schublade_ansicht
    f.expertenmodus_setzen(False)
    app.processEvents()
    for w in (s.feld_spiel, s.feld_magnet_d, s.feld_schraube_d, s.wahl_ausrichtung["x"], s.wahl_ausrichtung["y"],
              s.knopf_ueberstand):
        assert not _sichtbar(w), w.accessibleName()
    assert not s.aktion_ueberstand.isVisible()
    assert _sichtbar(s.wahl_variante) and _sichtbar(s.wahl_art) and _sichtbar(s.knopf_drehen)
    f.expertenmodus_setzen(True)
    app.processEvents()
    assert _sichtbar(s.feld_spiel) and _sichtbar(s.knopf_ueberstand) and s.aktion_ueberstand.isVisible()


# Nacharbeit nach der Prüfung (Block 144)


def test_kippschalter_experte_in_der_kopfleiste(fenster, app):
    from werkzeugkontur import stil
    from werkzeugkontur.bausteine import Kippschalter
    k = fenster.knopf_experte
    assert isinstance(k, Kippschalter) and k.isCheckable() and k.text() == "Experte"
    assert k.toolTip() == "Expertenmodus: mehr Einstellungen und Werkzeuge (gilt sofort)"
    assert k.sizeHint().width() >= 34 + 8 and k.isVisible()
    for modus in ("hell", "dunkel"):                      # zeichnet in beiden Farbmodi, an und aus
        fenster.farbmodus_anwenden(modus)
        for an in (False, True):
            fenster.expertenmodus_setzen(an)
            assert not k.grab().isNull()
    k.click()                                             # Klick schaltet und speichert
    assert not expertenmodus_aktiv() and _gespeichert(fenster)["expertenmodus"] is False


def test_erfassung_spiegelung_hinweis_im_einfachen_modus(fenster, app):
    f = fenster
    f.expertenmodus_setzen(False)
    app.processEvents()
    link = f.label_symmetrie_experte
    assert link.isVisibleTo(f.rahmen_symmetrie) and not f.zeile_symmetrie_knoepfe.isVisibleTo(f.rahmen_symmetrie)
    assert link.klartext() == "Gespiegelt · Bearbeiten im Expertenmodus"
    link.linkActivated.emit("experte")
    app.processEvents()
    assert expertenmodus_aktiv() and f.knopf_experte.isChecked() and _gespeichert(f)["expertenmodus"] is True
    assert not link.isVisibleTo(f.rahmen_symmetrie) and f.zeile_symmetrie_knoepfe.isVisibleTo(f.rahmen_symmetrie)


def test_erfassung_kurzfassung_erweitert_nur_sichtbares(fenster, app):
    f = fenster
    assert f.gruppe_erweitert.label_kurz.text() == "Lücken, Helligkeit, Löcher"
    f.expertenmodus_setzen(False)
    assert f.gruppe_erweitert.label_kurz.text() == "Lücken"
    f.expertenmodus_setzen(True)
    assert f.gruppe_erweitert.label_kurz.text() == "Lücken, Helligkeit, Löcher"


def _hinweis(a) -> str:
    return a.label_expertenwerte.text() if a.zeile_expertenwerte.isVisibleTo(a.seite_einsatz) else ""


def test_einsatz_elementwerte_angepasst_und_hinweis(fenster, ansicht, app):
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    eins = a.hinzufuegen("stab", 0.0, -15.0)
    mulde = a.mulde_anlegen((60.0, 20.0), (80.0, 20.0))
    form = a.form_anlegen(em.FORM_RECHTECK, (60.0, -40.0), 10.0, 10.0)
    assert eins and mulde and form
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    assert _hinweis(a) == ""                                           # alles wie beim Anlegen
    assert a.tiefe_setzen(eins, 4.0)
    assert a.mulde_setzen(mulde, "rundung_mm", em.MULDE_RUNDUNG_MM + 1.0)
    assert a.form_setzen(form, "seiten_gleich", True)
    app.processEvents()
    text = _hinweis(a)
    for name in ("Werkzeugtaschen", "Griffmulden", "Formen"):
        assert name in text, text
    assert "Öffnungen (Fase)" not in text
    # Zeile auf der Auswahlseite, solange der gewählte Gegenstand abweicht
    for art, waehlen, id in (("werkzeug", a.waehlen, eins), ("mulde", a.mulde_waehlen, mulde),
                             ("form", a.form_waehlen, form)):
        waehlen(id)
        app.processEvents()
        link = a.experten_links[art]
        assert link.isVisibleTo(a.auswahl_seiten[art]), art
        assert link.klartext() == "● angepasst – im Expertenmodus bearbeiten"
    a.form_setzen(form, "seiten_gleich", False)
    app.processEvents()
    assert not a.experten_links["form"].isVisibleTo(a.auswahl_seiten["form"])
    assert "Formen" not in _hinweis(a)
    fenster.expertenmodus_setzen(True)
    app.processEvents()
    assert not a.experten_links["werkzeug"].isVisible() and _hinweis(a) == ""
    # Fase je Öffnung: nur im Expertenmodus einstellbar, im einfachen Modus der Rückweg über die Hinweiszeile
    a.oeffnung_waehlen(eins)
    assert a.oeffnung_fase_setzen(1.5)
    fenster.expertenmodus_setzen(False)
    app.processEvents()
    assert "Öffnungen (Fase)" in _hinweis(a)
    a.label_expertenwerte.linkActivated.emit("experte")
    assert expertenmodus_aktiv()


def test_einsatz_farbschicht_und_spiel_nur_wenn_sie_wirken(fenster, ansicht, app):
    a = ansicht
    a.auswahl_farbboden.art_setzen(em.BODEN_AUS)
    a.feld_farbschicht.setValue(em.FARBSCHICHT_MM + 0.4)
    a.feld_spiel.setValue(em.EINLAGE_SPIEL_MM + 0.1)
    fenster.expertenmodus_setzen(False)
    a._experten_hinweis()
    assert not a.gruppen["taschen"].angepasst and not a.gruppen["farben"].angepasst
    a.auswahl_farbboden.art_setzen(em.BODEN_ZWEIFARBIG)
    a._experten_hinweis()
    assert a.gruppen["taschen"].angepasst and not a.gruppen["farben"].angepasst
    assert _hinweis(a).count(a.gruppen["taschen"].title()) == 1
    assert a.gruppen["farben"].title() not in _hinweis(a)                # eine Gruppe je Wert
    a.feld_farbschicht.setValue(em.FARBSCHICHT_MM)
    a._experten_hinweis()
    assert not a.gruppen["taschen"].angepasst                            # Spiel wirkt nur „als Einlage“
    a.auswahl_farbboden.art_setzen(em.BODEN_EINLAGE)
    a._experten_hinweis()
    assert a.gruppen["taschen"].angepasst


def test_raster_dialog_im_einfachen_modus(fenster, ansicht, app):
    from werkzeugkontur.gui_einsatz import RasterDialog
    werte = {"art": em.FORM_SECHSKANT, "farbiger_boden": True}
    fenster.expertenmodus_setzen(False)
    d = RasterDialog(ansicht, werte)
    arten = [d.auswahl_art.itemData(i) for i in range(d.auswahl_art.count())]
    assert arten == [em.FORM_KREIS, em.FORM_RECHTECK]
    assert d.auswahl_art.currentData() == em.FORM_RECHTECK                 # Vorgabe Rechteck
    assert not d.schalter_farbig.isVisibleTo(d) and d.werte()["farbiger_boden"] is False
    d.close()
    fenster.expertenmodus_setzen(True)
    d = RasterDialog(ansicht, werte)
    assert d.auswahl_art.count() == len(em.FORM_ARTEN) and d.auswahl_art.currentData() == em.FORM_SECHSKANT
    assert d.schalter_farbig.isVisibleTo(d) and d.werte()["farbiger_boden"] is True
    d.close()


def _menue_aktionen(aktionen) -> list:
    from werkzeugkontur import gui_kontextmenue as km
    return [x for x in km.bereinigen(aktionen) if x is not None]


def test_kontextmenue_ohne_expertenaktionen(fenster, ansicht, app):
    a = ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    eins = a.hinzufuegen("stab", 0.0, -15.0)
    mulde = a.mulde_anlegen((60.0, 20.0), (80.0, 20.0))
    fenster.expertenmodus_setzen(False)
    a.waehlen(eins)
    tasche = _menue_aktionen(a.menue_aktionen(("tasche", eins)))
    assert a.aktion_auf_standard in tasche and a.aktion_als_standard not in tasche
    a.mulde_waehlen(mulde)
    assert a.aktion_mulde_tiefe not in _menue_aktionen(a.menue_aktionen(("mulde", mulde)))
    fenster.expertenmodus_setzen(True)
    a.waehlen(eins)
    assert a.aktion_als_standard in _menue_aktionen(a.menue_aktionen(("tasche", eins)))
    a.mulde_waehlen(mulde)
    assert a.aktion_mulde_tiefe in _menue_aktionen(a.menue_aktionen(("mulde", mulde)))


def test_dialoge_melden_sich_ab(fenster, app):
    n0 = len(bausteine._EXPERTEN)
    for _ in range(3):
        x = DruckerDialog(op.dr.H2D_EIN, [], fenster)
        x.close()
        y = OptionenDialog(fenster.optionen, fenster)
        y.close()
        z = OptionenDialog(fenster.optionen, fenster)
        z.show()
        app.processEvents()
        z.reject()
    app.processEvents()
    assert len(bausteine._EXPERTEN) == n0


def test_schublade_feld_raster_angepasst(fenster, app):
    from werkzeugkontur import schubladenplan as sp
    from werkzeugkontur.gui import REITER_SCHUBLADEN
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    assert fenster.schublade_planen(kennung)
    s = fenster.schublade_ansicht
    s.frage = lambda _titel, _text: "verwerfen"                         # neuer Plan ist ungespeichert
    fenster.expertenmodus_setzen(False)
    s.waehlen(("feld", "f1"))
    app.processEvents()
    assert not s.label_feld_experte.isVisibleTo(s.seiten)                # Standard mittig
    s.plan.feld_setzen("f1", achse=sp.Y, ausrichtung=sp.ANFANG)     # direkt im Plan: ohne „ungespeichert“
    s.waehlen(("feld", "f1"))
    app.processEvents()
    assert s.label_feld_experte.isVisibleTo(s.seiten)
    fenster.expertenmodus_setzen(True)
    assert not s.label_feld_experte.isVisibleTo(s.seiten)
