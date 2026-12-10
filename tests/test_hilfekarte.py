# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 117: Hilfe-Karten im Einsatz (Lastenheft UI9). Ruhezeit, Schließen beim Verlassen, Phase der Animation,
Zuordnung vollständig, Tooltips unverändert."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QImage, QKeyEvent, QMouseEvent, QPainter, QWheelEvent
from PySide6.QtWidgets import QApplication

from werkzeugkontur import gui_einsatz
from werkzeugkontur import gui_hilfekarte as hk
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster

PFLICHT = ["magnete", "schrauben", "lochmuster", "ueberstand", "zweifarbig", "lippe", "boden", "offset", "fase",
           "steg", "griffmulde", "schnitt", "kreis", "rechteck", "langloch", "sechskant"]
DANACH = ["anordnen", "text", "code", "faecher", "lage", "drehung", "spiegeln", "einsatz_standard",
          "rast_raster", "rast_fluchten", "rast_mitte", "rast_abstaende", "spiel", "zapfen", "label_separat",
          "form_hoehe", "scoop",   # Block 136
          "trennwand", "wandradius",   # Block 140
          "farben",   # Block 140
          "querschnitt",   # Block 146
          "einsatzbibliothek",   # Block 146
          "magnete_eingedrueckt"]   # Block 146
# Block 134 und 135: Karten in der Erfassung, nicht im Einsatz
ERFASSUNG = ["eigener_massstab", "erfassung_zeiger", "erfassung_pinsel", "erfassung_messen", "erfassung_feinschliff",
             "erfassung_pinselgroesse", "erfassung_bezug", "erfassung_sollmass", "erfassung_kontrolle",
             "erfassung_empfindlichkeit", "erfassung_luecken", "erfassung_helligkeit", "erfassung_innen",
             "erfassung_uebertragen", "erfassung_umriss", "erfassung_toleranz", "erfassung_offset",
             "erfassung_darstellung",
             "erfassung_symmetrie",   # Block 142
             "erfassung_linienebene"]   # Block 146: gemalte Zeile, `anmelden_bereich` (test_linienebene_gui)
BEREICHE = ["erfassung_linienebene"]
# Block 146 Spur D: Karten im Schubladenplaner (Zeile „Restmaß“ im Inspektor)
SCHUBLADE = ["schublade_restmass"]


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _fenster_bauen(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.activateWindow()
    QApplication.processEvents()
    return f


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = _fenster_bauen(tmp_path)
    yield f
    f.einsatz_ansicht.hilfekarte.schliessen()
    f.close()


class _Uhr:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def _steuern(h, punkt):
    """Uhr und Maus der Hilfe-Karte ersetzen; liefert (uhr, setze_maus)."""
    uhr = _Uhr()
    lage = {"p": punkt}
    h.uhr = uhr
    h.maus = lambda: lage["p"]
    return uhr, lambda p: lage.__setitem__("p", p)


def _mitte(w) -> QPoint:
    return w.mapToGlobal(w.rect().center())


# Keyframes

def test_ease_und_keyframes_wie_css():
    assert hk.ease(0.0) == 0.0 and hk.ease(1.0) == 1.0
    assert 0.79 < hk.ease(0.5) < 0.81                       # cubic-bezier(.25,.1,.25,1) bei 0,5 ≈ 0,802
    assert hk.pop(0.0) == (0.0, 0.2) and hk.pop(0.5) == (1.0, 1.0)
    deckkraft, _s = hk.pop(0.5, verzoegerung_s=1.6)          # halbe Runde verzögert = Phase 0
    assert deckkraft == 0.0
    assert hk.bl(0.1) == 0.0 and hk.bl(0.6) == 1.0
    assert hk.fd(0.1) == 1.0 and hk.fd(0.6) == pytest.approx(0.08)
    assert hk.gr(0.6) == pytest.approx(1.45) and hk.ly(0.6) == 1.0 and hk.dp(0.6) == 0.0
    assert hk.dw(0.0) == 0.0 and hk.dw(0.6) == 400.0
    assert hk.lf(0.8) == pytest.approx(-16.0) and hk.of(0.6) == pytest.approx(1.16)
    assert hk.bl(1.6) == hk.bl(0.6)                          # Schleife


# Zuordnung

def test_zuordnung_vollstaendig_und_zeichnet(app):
    assert list(hk.KARTEN) == PFLICHT + DANACH + ERFASSUNG + SCHUBLADE
    for schluessel, karte in hk.KARTEN.items():
        assert karte.titel and karte.satz.endswith((".", ")")), schluessel
        assert "Tascherand" not in karte.satz
        for phase in (0.0, 0.1, 0.25, 0.45, 0.6, 0.85, 0.99):
            bild = QImage(hk.GRAFIK_BREITE, hk.GRAFIK_HOEHE, QImage.Format_ARGB32)
            bild.fill(0)
            p = QPainter(bild)
            try:
                karte.zeichnen(p, phase)                       # Fehler in paintEvent sähe pytest nicht
            finally:
                p.end()


def test_karte_hoehe_mit_umbruch(app):
    fenster = hk.KartenFenster()
    fenster.zeigen_fuer("ueberstand")
    lang = fenster.height()
    fenster.zeigen_fuer("sechskant")
    assert fenster.width() == hk.KARTE_BREITE and lang > fenster.height() > hk.GRAFIK_HOEHE + 40
    fenster.zeigen_fuer("ueberstand")
    satz = fenster.label_satz.heightForWidth(hk.KARTE_BREITE - 30)
    assert satz >= 2 * fenster.label_satz.fontMetrics().height()          # Überstand bricht auf mehrere Zeilen um
    assert fenster.height() >= hk.GRAFIK_HOEHE + satz + 40               # und wird nicht abgeschnitten
    fenster.deleteLater()


def test_einsatz_meldet_jede_karte_an(fenster):
    a = fenster.einsatz_ansicht
    assert set(a.hilfekarte.zeilen) == set(hk.KARTEN) - set(ERFASSUNG) - set(SCHUBLADE)
    assert a.hilfekarte.zeilen["kreis"][1] == "rechts" and a.hilfekarte.zeilen["offset"][1] == "links"


def test_erfassung_meldet_eigenen_massstab_an(fenster):
    """Block 134 (F60): Karte `eigener_massstab` an der Zeile „Länge der Strecke“ im Schritt Maßstab."""
    widgets, seite = fenster.hilfekarte.zeilen["eigener_massstab"]
    assert set(fenster.hilfekarte.zeilen) == set(ERFASSUNG) - set(BEREICHE) and seite == "links"
    assert [b[0] for b in fenster.hilfekarte.bereiche] == BEREICHE
    assert fenster.hilfekarte.zeilen["erfassung_zeiger"][1] == "rechts"
    assert fenster.hilfekarte.zeilen["erfassung_pinselgroesse"][1] == "rechts"
    assert fenster.feld_strecke_mm in widgets and fenster.label_strecke_titel in widgets
    assert "Lineal" in hk.KARTEN["eigener_massstab"].satz and "Je länger" in hk.KARTEN["eigener_massstab"].satz


# Zeitverhalten

def test_karte_nach_einer_sekunde_ruhe_und_weg_beim_verlassen(fenster):
    a = fenster.einsatz_ansicht
    a.inspektor_reiter.gewaehlt.emit(0)
    a.gruppen["taschen"].setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    a.inspektor.scroll.ensureWidgetVisible(a.feld_offset)
    QApplication.processEvents()
    h = a.hilfekarte
    uhr, maus = _steuern(h, _mitte(a.feld_offset))
    h.pruefen()
    assert h.aktiv == "offset" and h.sichtbar is None
    assert hk.RUHE_MS == 1000                                  # Block 126: 1 s statt 3 s
    uhr.t += 0.9
    h.pruefen()
    assert h.sichtbar is None
    uhr.t += 0.1
    h.pruefen()
    assert h.sichtbar == "offset"
    assert h.fenster.label_titel.text() == "Offset"
    assert h.fenster.geometry().right() < a.inspektor.mapToGlobal(QPoint(0, 0)).x()   # links vom Inspektor
    # Lücke zwischen Beschriftung und Feld zählt zur Zeile
    label = a._hilfe_labels["offset"]
    luecke = QPoint((label.mapToGlobal(QPoint(label.width(), 0)).x() + a.feld_offset.mapToGlobal(QPoint(0, 0)).x())
                    // 2, _mitte(a.feld_offset).y())
    maus(luecke)
    h.pruefen()
    assert h.sichtbar == "offset"
    # Verlassen schließt sofort, ohne Wartezeit
    maus(_mitte(a.feld_offset) + QPoint(0, 300))
    h.pruefen()
    assert h.sichtbar is None and h.aktiv is None and not h.takt.isActive()


def test_nach_dem_bedienen_keine_karte_bis_die_maus_die_zeile_verlaesst(fenster):
    """Tippen, Klicken, Rad in einer Zeile: keine Karte mehr in ihr, auch nicht nach 1 s Pause, bis die Maus die
    Zeile verlässt (Block 126). Danach gilt wieder die Ruhezeit."""
    a = fenster.einsatz_ansicht
    a.inspektor_reiter.gewaehlt.emit(0)
    a.gruppen["taschen"].setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    a.inspektor.scroll.ensureWidgetVisible(a.feld_offset)
    QApplication.processEvents()
    h = a.hilfekarte
    eingabe = a.feld_offset.lineEdit()
    uhr, maus = _steuern(h, _mitte(a.feld_offset))
    # das Rad über dem Feld selbst scrollt den Inspektor (RadFilter, Block 91), über der Beschriftung zählt es
    label = a._hilfe_labels["offset"]
    for ziel, ereignis in (
            (eingabe, QKeyEvent(QEvent.KeyPress, Qt.Key_5, Qt.NoModifier, "5")),
            (eingabe, QMouseEvent(QEvent.MouseButtonPress, QPointF(5, 5), QPointF(_mitte(eingabe)), Qt.LeftButton,
                                  Qt.LeftButton, Qt.NoModifier)),
            (label, QWheelEvent(QPointF(5, 5), QPointF(_mitte(label)), QPoint(), QPoint(0, 120), Qt.NoButton,
                                Qt.NoModifier, Qt.NoScrollPhase, False))):
        h.pruefen()
        QApplication.sendEvent(ziel, ereignis)
        uhr.t += 5.0
        h.pruefen()
        assert h.sichtbar is None, ereignis.type()
        # Maus raus und wieder rein: nach 1 s Ruhe kommt die Karte wieder
        maus(_mitte(a.feld_offset) + QPoint(0, 300))
        h.pruefen()
        maus(_mitte(a.feld_offset))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "offset", ereignis.type()
        h.schliessen()
    # Tippen mit der Maus außerhalb jeder Zeile sperrt nichts: Später kommt die Karte beim Überfahren wie sonst
    maus(_mitte(a.feld_offset) + QPoint(0, 300))
    h.pruefen()
    QApplication.sendEvent(eingabe, QKeyEvent(QEvent.KeyPress, Qt.Key_6, Qt.NoModifier, "6"))
    assert not h._bedient
    maus(_mitte(a.feld_offset))
    h.pruefen()
    uhr.t += 1.0
    h.pruefen()
    assert h.sichtbar == "offset"


def test_wackeln_vor_dem_erscheinen_beginnt_die_ruhe_neu(fenster):
    a = fenster.einsatz_ansicht
    knopf = a.knoepfe_form[gui_einsatz.em.FORM_KREIS]
    h = a.hilfekarte
    uhr, maus = _steuern(h, _mitte(knopf))
    h.pruefen()
    uhr.t += 0.7
    maus(_mitte(knopf) + QPoint(6, 0))
    h.pruefen()
    uhr.t += 0.7
    h.pruefen()
    assert h.sichtbar is None
    uhr.t += 0.3
    h.pruefen()
    assert h.sichtbar == "kreis"
    leiste = a.zeichenleiste
    assert h.fenster.geometry().left() > leiste.mapToGlobal(QPoint(leiste.width(), 0)).x()   # rechts der Leiste


def test_phase_laeuft_in_einer_schleife_von_3_2_s(fenster):
    a = fenster.einsatz_ansicht
    h = a.hilfekarte
    uhr, _maus = _steuern(h, _mitte(a.knopf_text))
    h.pruefen()
    uhr.t += 3.0
    h.pruefen()
    assert h.sichtbar == "text" and h.fenster.phase == 0.0
    uhr.t += 1.6
    h.pruefen()
    assert h.fenster.phase == pytest.approx(0.5)
    uhr.t += 3.2
    h.pruefen()
    assert h.fenster.phase == pytest.approx(0.5)


def test_ausgescrollte_zeile_zeigt_keine_karte(fenster):
    a = fenster.einsatz_ansicht
    a.inspektor_reiter.gewaehlt.emit(0)
    for g in a.gruppen.values():
        g.setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    a.inspektor.scroll.verticalScrollBar().setValue(a.inspektor.scroll.verticalScrollBar().maximum())
    QApplication.processEvents()
    h = a.hilfekarte
    assert a.schalter_magnete.isVisible()                      # sichtbar im Sinne von Qt, aber ausgescrollt
    assert h.zeile_rechteck("magnete") is None
    oben = a.inspektor.scroll.viewport().mapToGlobal(QPoint(40, 10))
    assert h.zeile_unter(oben) != "magnete"


def test_gesperrtes_feld_behaelt_seinen_tooltip(fenster):
    a = fenster.einsatz_ansicht
    assert a.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": 2, "faecher_y": 2}, fragen=False)
    a.inspektor_reiter.gewaehlt.emit(0)
    a.gruppen["taschen"].setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    a.inspektor.scroll.ensureWidgetVisible(a.feld_offset)
    QApplication.processEvents()
    assert not a.feld_offset.isEnabled()
    h = a.hilfekarte
    uhr, _maus = _steuern(h, _mitte(a.feld_offset))
    h.pruefen()
    uhr.t += 5.0
    h.pruefen()
    assert h.sichtbar is None


def test_tooltips_unveraendert(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    mit = _fenster_bauen(tmp_path / "mit")
    a = mit.einsatz_ansicht
    namen = {}
    for schluessel, (widgets, _seite) in a.hilfekarte.zeilen.items():
        for w in widgets:
            for name, wert in vars(a).items():
                if wert is w:
                    namen[name] = w.toolTip()
    monkeypatch.setattr(gui_einsatz.EinsatzAnsicht, "_hilfe_anmelden", lambda self: None)
    ohne = _fenster_bauen(tmp_path / "ohne")
    b = ohne.einsatz_ansicht
    assert len(namen) > 15
    for name, tooltip in namen.items():
        assert getattr(b, name).toolTip() == tooltip, name
    for karte in hk.KARTEN.values():
        assert karte.satz not in namen.values()
    a.hilfekarte.schliessen()
    mit.close()
    ohne.close()


# Review 117

def _sichtbar_machen(a, w):
    if a.seite_einsatz.isAncestorOf(w):
        a._reiter_zeigen(0)
    elif a.seite_auswahl.isAncestorOf(w):
        a._reiter_zeigen(1)
    if a.inspektor.isAncestorOf(w):
        a.inspektor.scroll.ensureWidgetVisible(w, 0, 40)
    QApplication.processEvents()


def test_jedes_angemeldete_widget_trifft_seine_karte(fenster):
    a = fenster.einsatz_ansicht
    pid = a.hinzufuegen("stab")
    a.waehlen(pid)
    for g in a.gruppen.values():
        g.setAufgeklappt(True, merken=False)
    h = a.hilfekarte
    geprueft = []
    for schluessel, (widgets, _seite) in h.zeilen.items():
        for w in widgets:
            _sichtbar_machen(a, w)
            if not w.isVisible() or not w.isEnabled() or w.visibleRegion().isEmpty():
                continue
            assert h.zeile_unter(_mitte(w)) == schluessel, (schluessel, w.objectName() or w.text())
            geprueft.append(schluessel)
    assert {"drehung", "spiegeln", "lage", "offset", "kreis", "ueberstand"} <= set(geprueft)


def test_fensterwechsel_schliesst_und_stoppt_den_takt(fenster):
    from PySide6.QtWidgets import QWidget
    a = fenster.einsatz_ansicht
    h = a.hilfekarte
    uhr, _maus = _steuern(h, _mitte(a.knopf_text))
    h.takt.start()
    h.pruefen()
    uhr.t += 3.0
    h.pruefen()
    assert h.sichtbar == "text"
    anderes = QWidget()
    anderes.show()
    anderes.activateWindow()
    QApplication.processEvents()
    if QApplication.activeWindow() is not anderes:
        anderes.close()
        pytest.skip("Plattform setzt das aktive Fenster nicht")
    h.pruefen()
    assert h.sichtbar is None and not h.takt.isActive()
    anderes.close()
    assert not (h.fenster.windowFlags() & Qt.WindowStaysOnTopHint)
    assert (h.fenster.windowFlags() & Qt.WindowType_Mask) != Qt.ToolTip


def test_keine_karte_bei_modalem_dialog(fenster, monkeypatch):
    from PySide6.QtWidgets import QWidget
    a = fenster.einsatz_ansicht
    h = a.hilfekarte
    uhr, _maus = _steuern(h, _mitte(a.knopf_code))
    dialog = QWidget()
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: dialog))
    h.pruefen()
    uhr.t += 5.0
    h.pruefen()
    assert h.sichtbar is None
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: None))
    h.pruefen()
    uhr.t += 3.0
    h.pruefen()
    assert h.sichtbar == "code"


def test_standardbin_dialog_zeigt_die_karten_der_seitenleiste(fenster):
    """Standard-Bin-Dialog (Block 127): Löcher, Überstand, Lippe, Farbboden und Fächer haben dieselben Karten wie die
    Seitenleiste; im Modus „Fächer gleich teilen“ nur die Fächer."""
    from werkzeugkontur.gui_einsatz import StandardBinDialog
    d = StandardBinDialog(fenster, {})
    try:
        d.show()
        QApplication.processEvents()
        h = d.hilfekarte
        assert set(h.zeilen) == {"faecher", "lippe", "magnete", "schrauben", "lochmuster", "ueberstand", "zweifarbig",
                                 "trennwand", "wandradius"}                     # Trennwände seit Block 140
        uhr, maus = _steuern(h, _mitte(d.felder_ueberstand["rechts"]))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "ueberstand"
        maus(_mitte(d.schalter_magnete))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "magnete"
    finally:
        d.close()
    n = StandardBinDialog(fenster, {}, nur_faecher=True)
    try:
        assert set(n.hilfekarte.zeilen) == {"faecher", "trennwand", "wandradius"}
    finally:
        n.close()


def test_vorgaben_dialog_zeigt_die_karten_der_seitenleiste(fenster):
    """Dialog „Als Standard setzen“ (Block 129): Lippe, Löcher (Magnete, Schrauben, Lochmuster), Boden, Offset, Fase
    und Mindeststeg haben die Karten der Seitenleiste; Taschentiefe und Schrift haben keine."""
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur import gridmass as gm
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    e = em.Einsatz(loecher=gm.Loecher(True, True))
    d = VorgabenDialog(fenster, e)
    try:
        d.show()
        QApplication.processEvents()
        h = d.hilfekarte
        assert set(h.zeilen) == {"lippe", "magnete", "schrauben", "lochmuster", "boden", "offset", "fase", "steg",
                                 "label_separat", "trennwand"}                  # Trennwände seit Block 140
        uhr, maus = _steuern(h, _mitte(d.kaestchen["offset"]))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "offset"
        maus(_mitte(d.wert_labels["loecher"][1]))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "schrauben"
        maus(_mitte(d.kaestchen["schrift"]))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar is None
    finally:
        d.hilfekarte.schliessen()
        d.close()


def test_karte_im_modalen_dialog(fenster, monkeypatch):
    """Mit exec ist der Dialog selbst das aktive modale Fenster: Seine Karten erscheinen trotzdem, ein anderer
    modaler Dialog darüber schließt sie (Block 129)."""
    from PySide6.QtWidgets import QWidget

    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    d = VorgabenDialog(fenster, em.Einsatz())
    try:
        d.show()
        QApplication.processEvents()
        monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: d))
        monkeypatch.setattr(QApplication, "activeWindow", staticmethod(lambda: d))
        h = d.hilfekarte
        uhr, _maus = _steuern(h, _mitte(d.kaestchen["fase"]))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "fase"
        anderer = QWidget()
        monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: anderer))
        h.pruefen()
        assert h.sichtbar is None
    finally:
        d.hilfekarte.schliessen()
        d.close()


@pytest.mark.parametrize("art", ["vorgaben", "standardbin"])
def test_karte_im_dialog_liegt_links_ausserhalb(fenster, art):
    """In Dialogen steht die Karte links neben dem Fenster, nicht über den Kästchen (Block 129)."""
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur import gridmass as gm
    from werkzeugkontur.gui_einsatz import StandardBinDialog
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    if art == "vorgaben":
        d = VorgabenDialog(fenster, em.Einsatz(loecher=gm.Loecher(True, True)))
        ziel = lambda: d.wert_labels["loecher"][1]                       # noqa: E731
    else:
        d = StandardBinDialog(fenster, {})
        ziel = lambda: d.schalter_schrauben                             # noqa: E731
    try:
        d.show()
        d.move(420, 40)
        QApplication.processEvents()
        h = d.hilfekarte
        uhr, _maus = _steuern(h, _mitte(ziel()))
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "schrauben"
        assert h.fenster.frameGeometry().right() < d.frameGeometry().left()
    finally:
        d.hilfekarte.schliessen()
        d.close()


def test_karte_schliesst_wenn_der_dialog_zugeht(fenster):
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    d = VorgabenDialog(fenster, em.Einsatz())
    try:
        d.show()
        QApplication.processEvents()
        h = d.hilfekarte
        uhr, _maus = _steuern(h, _mitte(d.kaestchen["fase"]))
        h.takt.start()
        h.pruefen()
        uhr.t += 1.0
        h.pruefen()
        assert h.sichtbar == "fase"
        d.reject()
        QApplication.processEvents()
        assert h.sichtbar is None and not h.takt.isActive()
    finally:
        d.close()


def test_karte_bei_echtem_exec(fenster):
    """Echter modaler Dialog mit exec (Block 129): seine Karte erscheint, die des Hauptfensters bleibt weg, eine
    Meldung darüber schließt sie; nach Abbrechen ändert sich nichts."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMessageBox

    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
    a = fenster.einsatz_ansicht
    fenster.bereich_setzen(BEREICH_EINSATZ)
    QApplication.processEvents()
    ergebnis: dict = {}

    def im_dialog():
        try:
            d = QApplication.activeModalWidget()
            ergebnis["dialog"] = isinstance(d, VorgabenDialog)
            d.activateWindow()
            QApplication.processEvents()
            h = d.hilfekarte
            uhr, _maus = _steuern(h, _mitte(d.kaestchen["offset"]))
            h.pruefen()
            uhr.t += 1.0
            h.pruefen()
            ergebnis["karte"] = h.sichtbar
            haupt = a.hilfekarte
            huhr, _hm = _steuern(haupt, _mitte(a.feld_offset))
            haupt.pruefen()
            huhr.t += 2.0
            haupt.pruefen()
            ergebnis["haupt"] = haupt.sichtbar
            box = QMessageBox(QMessageBox.Information, "x", "y", QMessageBox.Ok, d)
            box.setModal(True)
            box.show()
            QApplication.processEvents()
            h.pruefen()
            ergebnis["unter_meldung"] = h.sichtbar
            box.close()
            box.deleteLater()
        finally:
            QApplication.activeModalWidget().reject()
    QTimer.singleShot(0, im_dialog)
    assert not a.einsatz_als_standard()
    assert ergebnis == {"dialog": True, "karte": "offset", "haupt": None, "unter_meldung": None}
    assert em.einsatz_vorgaben() == {}


# Block 135: Hilfe-Karten der Erfassung (UI9)

REGLER_KARTEN = ("erfassung_pinselgroesse", "erfassung_empfindlichkeit", "erfassung_luecken", "erfassung_umriss",
                 "erfassung_toleranz", "erfassung_offset")


def test_regler_karten_nennen_die_richtung(app):
    """Bei Reglern sagt die Karte, in welche Richtung man dreht (Peter, 30.11.2026)."""
    for schluessel in REGLER_KARTEN:
        karte = hk.KARTEN[schluessel]
        assert "rechts" in karte.satz or "links" in karte.satz, schluessel
    for schluessel in ("erfassung_empfindlichkeit", "erfassung_umriss", "erfassung_offset"):
        assert "nach rechts" in hk.KARTEN[schluessel].satz.lower(), schluessel
    for schluessel in ERFASSUNG[1:]:
        assert hk.KARTEN[schluessel].satz.count(". ") <= 1, schluessel       # Titel und ein bis zwei Sätze


@pytest.fixture
def erfassung(app, tmp_path, monkeypatch, beispielbild_kopie):
    """Hauptfenster in der Erfassung mit dem Beispielbild (Erkennung und Kontur frei), alle Schritte zugänglich."""
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.resize(1440, 900)
    f.show()
    f.activateWindow()
    assert f.bild_laden(beispielbild_kopie)
    QApplication.processEvents()
    yield f
    f.hilfekarte.schliessen()
    f.close()


def _erfassung_sichtbar(f, w) -> None:
    """Schritt aufklappen, „Erweiterte Einstellungen“ öffnen, Pinsel für die Pinselgröße, Zeile einscrollen."""
    from werkzeugkontur.gui import Modus
    for a in f.abschnitte:
        if a.isAncestorOf(w):
            f._schritt_oeffnen(f.abschnitte.index(a))
    if f.gruppe_erweitert.isAncestorOf(w):
        f.gruppe_erweitert.setAufgeklappt(True)
    if w is f.feld_pinsel:
        f.modus_setzen(Modus.PINSEL)
    QApplication.processEvents()
    if f.inspektor_erfassung.isAncestorOf(w):
        f.inspektor_erfassung.scroll.ensureWidgetVisible(w, 0, 40)
    QApplication.processEvents()


def _karte_nach_ruhe(f, w) -> str | None:
    """Maus 1,1 s ruhig auf der Mitte von `w`: welche Karte ist dann zu sehen? Offscreen wird die Karte beim Zeigen
    das aktive Fenster und nach dem Schließen keins mehr; deshalb das Hauptfenster vorher wieder aktivieren."""
    h = f.hilfekarte
    h.schliessen()
    f.activateWindow()
    QApplication.processEvents()
    assert h._bereit()                                 # Gegenprobe: am Fenster liegt es nicht
    uhr, _maus = _steuern(h, _mitte(w))
    h.aktiv = None
    h._bedient.clear()
    h.pruefen()
    uhr.t += 1.1
    h.pruefen()
    gezeigt = h.sichtbar
    h.schliessen()
    return gezeigt


def test_erfassung_jede_karte_erscheint(erfassung):
    """Jede angemeldete, freie Zeile zeigt nach 1 s Ruhe ihre Karte. Übersprungen wird nur, was im Beispielbild
    (ein Werkzeug) gesperrt sein muss; die Karte von „Übertragen“ prüft der Sperrtest nach der Freigabe."""
    f = erfassung
    from werkzeugkontur.gui import Modus, Referenz
    f.auswahl_referenz.setCurrentIndex(f.auswahl_referenz.findData(Referenz.EIGEN))     # Zeile eigener Maßstab
    QApplication.processEvents()
    h = f.hilfekarte
    erreicht, uebersprungen = set(), []
    for schluessel, (widgets, _seite) in h.zeilen.items():
        for w in widgets:
            _erfassung_sichtbar(f, w)
            if not w.isVisible() or not w.isEnabled() or w.visibleRegion().isEmpty():
                uebersprungen.append(w)
                continue
            assert _karte_nach_ruhe(f, w) == schluessel, (schluessel, type(w).__name__)
            erreicht.add(schluessel)
    assert uebersprungen == [f.knopf_uebertragen]
    assert erreicht == set(ERFASSUNG) - {"erfassung_uebertragen"} - set(BEREICHE)
    f.modus_setzen(Modus.ZEIGER)


def _tip_weg() -> None:
    """Tooltip schließen und warten, bis er wirklich weg ist (Qt blendet ihn verzögert aus, wie test_tooltips)."""
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QToolTip
    QToolTip.hideText()
    for _ in range(100):
        if not QToolTip.isVisible():
            return
        QTest.qWait(20)


def _tooltip(widget):
    """Tooltip-Ereignis durch die Filter schicken; der gezeigte Text oder None."""
    from PySide6.QtCore import QEvent as E
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QToolTip
    _tip_weg()
    mitte = widget.rect().center()
    QApplication.sendEvent(widget, QHelpEvent(E.ToolTip, mitte, widget.mapToGlobal(mitte)))
    text = QToolTip.text() if QToolTip.isVisible() else None
    _tip_weg()
    return text


def test_erfassung_kein_tooltip_ueber_eintrag_mit_karte(erfassung):
    f = erfassung
    for w in (f.werkzeug_knoepfe[next(iter(f.werkzeug_knoepfe))], f.auswahl_referenz, f.feld_toleranz.slider,
              f.feld_toleranz, f.radio_geometrie, f.knopf_pipette):
        _erfassung_sichtbar(f, w)
        assert w.isEnabled() and _tooltip(w) is None, type(w).__name__
    # Gegenprobe: ohne Karte bleibt der Tooltip (Fußleiste)
    assert id(f.knopf_export) not in f.hilfekarte._widgets
    assert _tooltip(f.knopf_export) == f.knopf_export.toolTip()


def test_erfassung_gesperrt_zeigt_grund_statt_karte(erfassung):
    """„Einstellungen auf alle Objekte übertragen“ (Beispielbild: ein Werkzeug) und „Kontrolle“ beim Bezug
    Kalibrierquadrat sind gesperrt: keine Karte, der Tooltip nennt den Grund. Frei kommt am selben Punkt die Karte."""
    from werkzeugkontur.gui import Referenz
    from werkzeugkontur.sprache import tx
    f = erfassung
    knopf = f.knopf_uebertragen
    _erfassung_sichtbar(f, knopf)
    assert knopf.isVisible() and not knopf.isEnabled() and id(knopf) in f.hilfekarte._widgets
    assert len(f.ergebnis.werkzeuge) < 2
    assert _tooltip(knopf) == tx("erfassung.erkennung.uebertragen_zu_wenige")
    assert _karte_nach_ruhe(f, knopf) is None
    f._sperrgrund(knopf, True, tx("erfassung.erkennung.uebertragen_tipp"), "")
    assert _tooltip(knopf) is None and _karte_nach_ruhe(f, knopf) == "erfassung_uebertragen"
    f.auswahl_referenz.setCurrentIndex(f.auswahl_referenz.findData(Referenz.QUADRAT))
    QApplication.processEvents()
    schalter = f.schalter_quadrat
    _erfassung_sichtbar(f, schalter)
    assert not schalter.isEnabled() and _tooltip(schalter) == tx("erfassung.massstab.kontrolle_gesperrt")
    assert _karte_nach_ruhe(f, schalter) is None
    f.auswahl_referenz.setCurrentIndex(f.auswahl_referenz.findData(Referenz.A4))
    QApplication.processEvents()
    _erfassung_sichtbar(f, schalter)
    assert schalter.isEnabled() and schalter.toolTip() == tx("erfassung.massstab.kontrolle_tipp")
    assert _tooltip(schalter) is None and _karte_nach_ruhe(f, schalter) == "erfassung_kontrolle"


def test_uebertragen_sperrgrund_je_fall(app):
    """Zwei Gründe: weniger als zwei erkannt (dann hilft auch keine Auswahl), sonst fehlt die Auswahl."""
    from werkzeugkontur.sprache import tx
    assert tx("erfassung.erkennung.uebertragen_zu_wenige") != tx("erfassung.erkennung.uebertragen_ohne_auswahl")
    for text in (tx("erfassung.erkennung.uebertragen_zu_wenige"), tx("erfassung.erkennung.uebertragen_ohne_auswahl")):
        assert len(text) <= 90


def test_strecke_ziehen_ohne_foto_nennt_den_grund(app, tmp_path, monkeypatch, beispielbild_kopie):
    """Eigener Maßstab vorab gewählt, noch kein Foto: „Strecke ziehen“ ist gesperrt, nennt den Grund und zeigt keine
    Karte. Nach dem Laden eines Fotos gilt der normale Zustand: frei, kurzer Tooltip, Karte."""
    from werkzeugkontur.gui import Referenz
    from werkzeugkontur.sprache import tx
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.resize(1440, 900)
    f.show()
    f.auswahl_referenz.setCurrentIndex(f.auswahl_referenz.findData(Referenz.EIGEN))
    QApplication.processEvents()
    knopf = f.knopf_strecke
    _erfassung_sichtbar(f, knopf)
    assert knopf.isVisible() and not knopf.isEnabled() and id(knopf) in f.hilfekarte._widgets
    assert _tooltip(knopf) == tx("erfassung.massstab.strecke_gesperrt")
    assert _karte_nach_ruhe(f, knopf) is None
    assert f.bild_laden(beispielbild_kopie)
    QApplication.processEvents()
    _erfassung_sichtbar(f, knopf)
    assert knopf.isEnabled() and knopf.toolTip() == tx("erfassung.massstab.strecke_ziehen_tipp")
    assert _tooltip(knopf) is None and _karte_nach_ruhe(f, knopf) == "eigener_massstab"
    f.close()
