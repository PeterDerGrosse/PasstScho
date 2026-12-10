# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 144, Spur C1: Oberfläche der Linienebene in Erfassung und Bibliothek.

Synthetisches Foto mit zwei Werkzeugen (ein U mit Gummiband-Tasche, ein Rechteck) und eigenem Maßstab, damit die Tests
ohne private Fotos laufen. Die Tests laufen im Expertenmodus (conftest); der einfache Modus wird eigens umgeschaltet."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from werkzeugkontur import PX_PRO_MM, pipeline
from werkzeugkontur import symmetrie as sy
from werkzeugkontur.bausteine import expertenmodus_aktiv
from werkzeugkontur.bibliothek import Bibliothek
from werkzeugkontur.entzerrung import Referenz
from werkzeugkontur.erkennung import UMRISS_MAX_MM
from werkzeugkontur.geometrie import kontur_abtasten, mm_nach_px
from werkzeugkontur.gui import (EBENE_ANLEGEN, EBENE_LINIE, EBENE_TASCHE, FARBE_LINIE, ROLLE_EBENEN,
                                ROLLE_LINIE_ABZEICHEN, Hauptfenster, Modus)
from werkzeugkontur.sprache import tx
from werkzeugkontur.uebernahme import Uebernahmeangaben

DUNKEL = (30, 30, 30)


def _px(mm):
    return int(round(mm * PX_PRO_MM))


def _bild():
    """U (zwei Schenkel 6 mm, 12 mm Spalt, Steg unten) links, Rechteck rechts, auf hellem Papier."""
    bild = np.full((_px(110), _px(170), 3), 225, np.uint8)
    bild[_px(20):_px(80), _px(20):_px(26)] = DUNKEL
    bild[_px(20):_px(80), _px(38):_px(44)] = DUNKEL
    bild[_px(72):_px(80), _px(20):_px(44)] = DUNKEL
    bild[_px(30):_px(60), _px(110):_px(150)] = DUNKEL
    return bild


def _flaeche(kontur) -> float:
    p = kontur_abtasten(kontur)
    return abs(float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))) / 2


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Haupt")
    f.resize(1440, 900)
    yield f
    f.close()


def _laden(f, tmp_path):
    """Foto laden (eigener Maßstab, 10 px je mm) und am U die Tasche auf Gummiband stellen. Liefert den Index des U."""
    foto = tmp_path / "Zwei.png"
    cv2.imwrite(str(foto), _bild())
    f.auswahl_referenz.setCurrentIndex(f.auswahl_referenz.findData(Referenz.EIGEN))
    f._massstab_vorgabe[foto.absolute()] = (((0.0, 0.0), (_px(10), 0.0)), 10.0)
    assert f.bild_laden(foto)
    assert len(f.ergebnis.werkzeuge) == 2
    u = _index_bei(f, 23, 50)
    f.werkzeug_auswaehlen(u)
    f.feld_umriss.setValue(UMRISS_MAX_MM)                 # eigene Regler der Tasche: Gummiband
    f.verlauf.abschliessen()
    f.neu_rechnen()
    return _index_bei(f, 23, 50)


def _index_bei(f, x_mm, y_mm):
    """Werkzeug an (x, y) in mm des Bildes, y von oben gemessen wie im Bild."""
    return f._werkzeug_bei(_px(x_mm), _px(y_mm))


def _mit_linie(f, tmp_path):
    u = _laden(f, tmp_path)
    assert f.linienebene_anlegen(u)
    u = f.auswahl
    assert f.linie_gewaehlt()
    return u


def test_anlegen_und_entfernen_mit_rueckgaengig(fenster, tmp_path):
    u = _laden(fenster, tmp_path)
    assert fenster.linienebene_von(u) is None and not fenster.linie_gewaehlt()
    daten = fenster.liste_werkzeuge.item(u).data(ROLLE_EBENEN)
    assert daten[EBENE_TASCHE] == tx("erfassung.kontur.gummiband") and daten[EBENE_LINIE] is None
    assert fenster.linienebene_anlegen(u)
    u = fenster.auswahl
    w = fenster.ergebnis.werkzeuge[u]
    assert fenster.linie_gewaehlt() and w.linienebene is not None and w.linie is not None
    assert fenster.liste_werkzeuge.item(u).data(ROLLE_EBENEN)["aktiv"] == EBENE_LINIE
    assert not fenster.linienebene_anlegen(u)                # schon da
    fenster.rueckgaengig()
    assert fenster.vorbereitet.linien == [] and not fenster.linie_gewaehlt()
    fenster.wiederholen()
    assert len(fenster.vorbereitet.linien) == 1 and fenster.ergebnis.werkzeuge[_index_bei(fenster, 23, 50)].linie
    u = _index_bei(fenster, 23, 50)
    assert fenster.linienebene_entfernen(u)
    assert fenster.vorbereitet.linien == [] and fenster.linie_entfernt(u)
    assert fenster.liste_werkzeuge.item(u).data(ROLLE_EBENEN)[EBENE_LINIE] is None
    fenster.rueckgaengig()
    u = _index_bei(fenster, 23, 50)
    assert fenster.linienebene_von(u) is not None and not fenster.linie_entfernt(u)


def test_anlegen_mit_taschenstrichen_rollt_die_linienkorrektur_mit(fenster, tmp_path):
    u = _laden(fenster, tmp_path)
    fenster.pinselstrich([(_px(32), _px(30)), (_px(32), _px(40))])     # in die Tasche, im Spalt des U
    assert not fenster.vorbereitet.korrektur.leer
    assert fenster.linienebene_anlegen(_index_bei(fenster, 23, 50))
    kl = fenster.vorbereitet.korrektur_linie
    assert kl is not None and not kl.leer                   # Striche der Tasche im Bereich des Werkzeugs kopiert
    fenster.rueckgaengig()
    assert kl.leer and fenster.vorbereitet.linien == []
    assert not fenster.vorbereitet.korrektur.leer          # der Strich der Tasche bleibt
    fenster.wiederholen()
    assert not kl.leer


def test_ebenenwahl_schaltet_regler_und_werte_bleiben_getrennt(fenster, tmp_path):
    u = _mit_linie(fenster, tmp_path)
    ebene = fenster.linienebene_von(u)
    assert fenster.feld_umriss.value() == pytest.approx(UMRISS_MAX_MM)     # Start: Stand der Tasche
    assert fenster.label_gilt_kontur.isVisibleTo(fenster) and fenster.label_gilt_erkennung.isVisibleTo(fenster)
    assert fenster.feld_offset.label_name.text() == tx("erfassung.kontur.einzug")
    assert not fenster.knopf_uebertragen.isEnabled()
    huelle = _flaeche(fenster.ergebnis.werkzeuge[u].linie.kontur)
    schritte = len(fenster.verlauf._zurueck) if hasattr(fenster.verlauf, "_zurueck") else None
    fenster.feld_umriss.setValue(0.0)                        # nur die Linie: echte Silhouette
    fenster.verlauf.abschliessen()
    assert fenster.verlauf.rueckgaengig_moeglich
    if schritte is not None:
        assert len(fenster.verlauf._zurueck) == schritte + 1
    fenster.neu_rechnen()
    u = _index_bei(fenster, 23, 50)
    w = fenster.ergebnis.werkzeuge[u]
    assert ebene.einstellungen.umriss_schliessen_mm == 0.0
    assert w.profil is not None and w.profil.einstellungen.umriss_schliessen_mm == pytest.approx(UMRISS_MAX_MM)
    assert _flaeche(w.linie.kontur) < 0.8 * huelle < _flaeche(w.kontur)
    # Tasche wählen: die Regler zeigen wieder die Tasche, Offset heißt Offset
    assert fenster.ebene_waehlen(u, False)
    assert not fenster.linie_gewaehlt() and fenster.feld_umriss.value() == pytest.approx(UMRISS_MAX_MM)
    assert fenster.feld_offset.label_name.text() == tx("erfassung.kontur.offset")
    # Punkt 7 (Fable): mit Linienebene steht auch bei gewählter Tasche, wofür die Regler gelten
    assert fenster.label_gilt_kontur.isVisibleTo(fenster)
    assert fenster.label_gilt_kontur.text() == tx("erfassung.ebene.gilt_tasche")
    fenster.feld_offset.setValue(1.0)                       # Offset der Tasche ändert die Linie nicht
    assert fenster.linienebene_von(u).einstellungen.offset_mm == 0.0
    # zurück auf die Linie: ihr Einzug, Rückgängig nimmt ihn wieder
    fenster.ebene_waehlen(u, True)
    assert fenster.feld_umriss.value() == 0.0 and fenster.feld_offset.value() == 0.0
    fenster.feld_offset.setValue(0.5)
    fenster.verlauf.abschliessen()
    assert fenster.linienebene_von(u).einstellungen.offset_mm == pytest.approx(0.5)
    fenster.rueckgaengig()
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)).einstellungen.offset_mm == 0.0


def test_pinsel_schreibt_in_die_korrektur_der_gewaehlten_ebene(fenster, tmp_path):
    u = _mit_linie(fenster, tmp_path)
    v = fenster.vorbereitet
    assert v.korrektur.leer
    fenster.pinselstrich([(_px(32), _px(30)), (_px(32), _px(40))])
    assert v.korrektur.leer and not v.linienkorrektur().leer
    fenster.rueckgaengig()
    assert v.linienkorrektur().leer
    fenster.ebene_waehlen(_index_bei(fenster, 23, 50), False)
    fenster.pinselstrich([(_px(32), _px(30)), (_px(32), _px(40))])
    assert not v.korrektur.leer and v.linienkorrektur().leer
    # Radierer der Linie löscht nur dort
    fenster.ebene_waehlen(_index_bei(fenster, 23, 50), True)
    fenster.radieren([(_px(32), _px(30)), (_px(32), _px(40))])
    assert not v.korrektur.leer


def test_feinschliff_und_symmetrie_wirken_auf_die_linie(fenster, tmp_path):
    u = _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.verlauf.abschliessen()
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    u = fenster.auswahl
    l = fenster.ergebnis.werkzeuge[u].linie
    assert fenster._feinschliff_werkzeug() is l and fenster._fs_linie is not None
    x, y = mm_nach_px(l.kontur.punkte[:1], fenster._bild_hoehe())[0]
    fenster.feinschliff_ziehen(0, x + 5, y + 5)
    fenster.feinschliff_loslassen()
    assert fenster.linienebene_von(u).hand is not None and fenster.vorbereitet.handkonturen == []
    assert fenster.ergebnis.werkzeuge[u].hand is None
    fenster.rueckgaengig()
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)).hand is None
    # Achse an der Linie: die Tasche bleibt ohne Achse
    fenster.modus_setzen(Modus.ZEIGER)
    u = _index_bei(fenster, 23, 50)
    fenster.ebene_waehlen(u, True)
    a0, a1 = (float(_px(32)), float(_px(10))), (float(_px(32)), float(_px(90)))
    assert fenster.symmetrie_setzen(u, a0, a1) is not None
    u = _index_bei(fenster, 23, 50)
    assert fenster.vorbereitet.symmetrien == [] and fenster.linienebene_von(u).symmetrie is not None
    assert fenster.symmetrie_von(u) is fenster.linienebene_von(u).symmetrie
    assert fenster.ergebnis.werkzeuge[u].symmetrie is None
    fenster.rueckgaengig()
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)).symmetrie is None


def test_weiterbearbeiten_stellt_beide_ebenen_her_und_ersetzen_behaelt_die_linie(fenster, tmp_path):
    u = _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.verlauf.abschliessen()
    [neu] = fenster.in_bibliothek_uebernehmen([fenster.auswahl], [Uebernahmeangaben("U-Profil")])
    gelesen = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    assert gelesen.linie is not None and gelesen.linie.einstellungen["umriss_schliessen_mm"] == 0.0
    linie_vorher = gelesen.linie.kontur
    # Weiterbearbeiten: beide Ebenen wieder da, Tasche mit Gummiband, Linie ohne
    assert fenster.eintrag_weiterbearbeiten(neu.kennung)
    u = fenster.auswahl
    w = fenster.ergebnis.werkzeuge[u]
    ebene = fenster.linienebene_von(u)
    assert len(fenster.vorbereitet.linien) == 1 and ebene is not None and w.linie is not None
    assert ebene.einstellungen.umriss_schliessen_mm == 0.0
    assert w.einstellungen.umriss_schliessen_mm == pytest.approx(UMRISS_MAX_MM)
    assert fenster.ersetzen_ziel == neu.kennung
    # „Ersetzt …“ ohne Linie in der Erfassung (Ebene nicht ausdrücklich entfernt): die gespeicherte bleibt
    fenster.vorbereitet.linien.clear()
    fenster.neu_rechnen()
    assert fenster.eintrag_ersetzen(_index_bei(fenster, 23, 50))
    gelesen = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    assert gelesen.linie is not None and gelesen.linie.kontur == linie_vorher
    # ausdrücklich entfernt: die Linie fällt auch in der Bibliothek weg
    assert fenster.eintrag_weiterbearbeiten(neu.kennung)
    assert fenster.linienebene_entfernen(fenster.auswahl)
    assert fenster.eintrag_ersetzen(_index_bei(fenster, 23, 50))
    assert Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung).linie is None


def test_warnung_bei_verwaister_linie(fenster, tmp_path, erwartete_dialoge, monkeypatch):
    u = _mit_linie(fenster, tmp_path)
    _auf_papier(fenster.linienebene_von(u), (float(_px(160)), float(_px(100))))   # auf dem Papier (rechts unten)
    fenster.neu_rechnen()
    assert fenster.ergebnis.linien_verwaist
    assert tx("erfassung.ebene.hinweis_verwaist", n=1) in fenster.label_warnungen.text()
    geoeffnet = []
    monkeypatch.setattr(fenster, "_uebernahme_angaben", lambda indizes: geoeffnet.append(indizes))
    fenster.werkzeug_auswaehlen(None)
    fenster.in_bibliothek_dialog()                           # Rückfrage: Abbrechen (Dialog-Wache)
    assert geoeffnet == [] and any("Linienebene ohne Werkzeug" in d for d in erwartete_dialoge)
    assert not fenster.einsatz_aus_erfassung()
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *_a, **_k: QMessageBox.Yes))
    fenster.in_bibliothek_dialog()
    assert len(geoeffnet) == 1


def test_einfacher_modus_zeigt_abzeichen_statt_ebenenzeilen(fenster, tmp_path):
    u = _mit_linie(fenster, tmp_path)
    fenster._expertenmodus_umschalten(False)
    try:
        assert not expertenmodus_aktiv() and not fenster.linie_gewaehlt()
        u = fenster.auswahl
        item = fenster.liste_werkzeuge.item(u)
        assert item.data(ROLLE_EBENEN) is None and item.data(ROLLE_LINIE_ABZEICHEN)
        anderes = fenster.liste_werkzeuge.item(1 - u)
        assert not anderes.data(ROLLE_LINIE_ABZEICHEN)
        assert fenster.feld_umriss.value() == pytest.approx(UMRISS_MAX_MM)          # Regler der Tasche
        assert not fenster.aktion_linie_anlegen.isVisible() and not fenster.aktion_linie_entfernen.isVisible()
        # die Linie bleibt als gestrichelte Vorschau im Bild
        striche = [i for i in fenster.vorschau.szene.items()
                   if hasattr(i, "pen") and i.pen().color() == FARBE_LINIE]
        assert striche and all(i.pen().style() != Qt.SolidLine for i in striche)
        texte = []
        fenster.menue_abfrage = lambda t: texte.extend(t) or None
        fenster.werkzeug_menue(u)
        assert tx("erfassung.ebene.entfernen") not in texte and tx("erfassung.ebene.anlegen_aktion") not in texte
        # Pinsel gilt der Tasche
        fenster.pinselstrich([(_px(32), _px(30)), (_px(32), _px(40))])
        assert not fenster.vorbereitet.korrektur.leer
    finally:
        fenster._expertenmodus_umschalten(True)
    assert fenster.liste_werkzeuge.item(fenster.auswahl).data(ROLLE_EBENEN) is not None


def test_klick_und_rechtsklick_auf_ebenenzeilen(fenster, tmp_path, app):
    fenster.show()
    u = _laden(fenster, tmp_path)
    app.processEvents()
    liste = fenster.liste_werkzeuge
    fenster.inspektor_erfassung.scroll.ensureWidgetVisible(liste)
    app.processEvents()

    def zeile(art, index):
        rect = liste.visualItemRect(liste.item(index))
        return next(r for a, r in liste.karte.zeilen(rect, liste.model().index(index, 0)) if a == art)

    r = zeile(EBENE_ANLEGEN, u)
    QTest.mouseClick(liste.viewport(), Qt.LeftButton, Qt.NoModifier, r.center().toPoint())
    app.processEvents()
    u = _index_bei(fenster, 23, 50)
    assert fenster.linienebene_von(u) is not None and fenster.linie_gewaehlt()
    r = zeile(EBENE_TASCHE, u)
    QTest.mouseClick(liste.viewport(), Qt.LeftButton, Qt.NoModifier, r.center().toPoint())
    app.processEvents()
    assert not fenster.linie_gewaehlt() and fenster.auswahl == u
    texte = []
    fenster.menue_abfrage = lambda t: texte.extend(t) or None
    fenster._listenmenue(zeile(EBENE_TASCHE, u).center().toPoint())
    assert tx("erfassung.ebene.entfernen") not in texte
    texte.clear()
    fenster.menue_abfrage = lambda t: texte.extend(t) or tx("erfassung.ebene.entfernen")
    fenster._listenmenue(zeile(EBENE_LINIE, u).center().toPoint())
    assert tx("erfassung.ebene.entfernen") in texte
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)) is None
    # am Rechteck ohne Linie: Anlegen im Menü
    texte.clear()
    fenster.menue_abfrage = lambda t: texte.extend(t) or None
    andere = _index_bei(fenster, 130, 45)
    fenster._listenmenue(liste.visualItemRect(liste.item(andere)).topLeft() + QPoint(60, 20))
    assert tx("erfassung.ebene.anlegen_aktion") in texte


def _tooltip_bei(widget, pos):
    """Tooltip-Ereignis an `pos` (lokal) durch die Filter schicken; der gezeigte Text oder None."""
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QToolTip

    def weg():
        QToolTip.hideText()
        for _ in range(100):
            if not QToolTip.isVisible():
                return
            QTest.qWait(20)
    weg()
    QApplication.sendEvent(widget, QHelpEvent(QEvent.ToolTip, pos, widget.mapToGlobal(pos)))
    text = QToolTip.text() if QToolTip.isVisible() else None
    weg()
    return text


def test_hilfekarte_auf_der_zeile_linienebene_anlegen(fenster, tmp_path, app):
    """Block 146: Über „+ Linienebene anlegen“ erscheint nach 1 s die Hilfe-Karte (F1 springt zum Abschnitt), über
    „Tasche“ und dem Kopf der Karte nicht; dort bleiben die Tooltips. Auf der Zeile schluckt die Karte den Tooltip,
    ohne Karte nennt er die Linienebene."""
    from werkzeugkontur import gui_hilfekarte as hk
    from werkzeugkontur import hilfe_inhalt as hi
    fenster.show()
    fenster.activateWindow()
    u = _laden(fenster, tmp_path)
    app.processEvents()
    liste = fenster.liste_werkzeuge
    fenster.inspektor_erfassung.scroll.ensureWidgetVisible(liste)
    app.processEvents()
    vp = liste.viewport()

    def lokal(art):
        rect = liste.visualItemRect(liste.item(u))
        return next(r for a, r in liste.karte.zeilen(rect, liste.model().index(u, 0)) if a == art).center().toPoint()

    kopf = liste.visualItemRect(liste.item(u)).topLeft() + QPoint(60, 20)
    h = fenster.hilfekarte
    lage, uhr = {"p": QPoint()}, {"t": 100.0}
    h.maus = lambda: lage["p"]
    h.uhr = lambda: uhr["t"]

    def nach_ruhe(pos):
        h.schliessen()
        fenster.activateWindow()
        app.processEvents()
        assert h._bereit()
        lage["p"] = vp.mapToGlobal(pos)
        h.aktiv = None
        h._bedient.clear()
        h.pruefen()
        uhr["t"] += 1.1
        h.pruefen()
        gezeigt = h.sichtbar
        h.schliessen()
        return gezeigt

    assert "erfassung_linienebene" not in h.zeilen and h.bereiche[0][0] == "erfassung_linienebene"
    assert nach_ruhe(lokal(EBENE_ANLEGEN)) == "erfassung_linienebene"
    lage["p"] = vp.mapToGlobal(lokal(EBENE_ANLEGEN))
    assert hk.karte_fuer_f1() == "erfassung_linienebene"
    assert hi.kapitel_mit_anker("erfassung_linienebene", "de") == "10_erfassung.md"
    assert nach_ruhe(lokal(EBENE_TASCHE)) is None
    assert nach_ruhe(kopf) is None
    # über der Liste läuft der Takt weiter: Innerhalb des Viewports kommt beim Wechsel auf die Zeile kein Enter
    lage["p"] = vp.mapToGlobal(kopf)
    h.takt.start()
    h.pruefen()
    assert h.takt.isActive()
    lage["p"] = vp.mapToGlobal(kopf) + QPoint(0, 2000)
    h.pruefen()
    assert not h.takt.isActive()
    # Tooltips: auf der Zeile geschluckt, auf der Karte wie bisher
    assert _tooltip_bei(vp, lokal(EBENE_ANLEGEN)) is None
    assert _tooltip_bei(vp, kopf) not in (None, tx("erfassung.ebene.anlegen_tipp"))        # Tooltip der Karte
    gemerkt = list(h.bereiche)
    h.bereiche.clear()                                     # ohne Karte: eigener Tooltip der Zeile
    try:
        tipp = _tooltip_bei(vp, lokal(EBENE_ANLEGEN))
    finally:
        h.bereiche[:] = gemerkt
    assert tipp == tx("erfassung.ebene.anlegen_tipp") and len(tipp) <= 90


def test_bibliothek_zeigt_die_linie(fenster, tmp_path):
    from werkzeugkontur.stil import farbe
    _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.verlauf.abschliessen()
    [neu] = fenster.in_bibliothek_uebernehmen([fenster.auswahl], [Uebernahmeangaben("U-Profil")])
    ansicht = fenster.bibliothek_ansicht
    if ansicht.bib is None:
        ansicht.laden(fenster.ablage, einlesen=False)
    e = ansicht.bib.eintraege[neu.kennung]
    pix, klein = ansicht._vorschau(e)
    assert pix is not None and klein is not None
    bild = pix.toImage()
    lime = farbe("linie")
    treffer = sum(1 for x in range(0, bild.width(), 2) for y in range(0, bild.height(), 2)
                  if abs(bild.pixelColor(x, y).green() - lime.green()) < 30
                  and abs(bild.pixelColor(x, y).red() - lime.red()) < 30
                  and bild.pixelColor(x, y).blue() < 80)
    assert treffer > 20
    ansicht.konturvorschau.kontur_setzen(e)
    assert ansicht.konturvorschau.linie is not None
    ansicht.eintrag_waehlen(neu.kennung)
    assert tx("bibliothek.inspektor.linie") in ansicht.label_masse.text()


# Nacharbeit nach der Fable-Prüfung (Block 144, Spur C1)

def _anderes_foto(f, tmp_path, name="Anders.png"):
    """Dasselbe Motiv als anderes Foto (ein Pixel anders: andere Prüfsumme, gleiche Werkzeuge)."""
    bild = _bild()
    bild[0, 0] = (200, 200, 200)
    foto = tmp_path / name
    cv2.imwrite(str(foto), bild)
    f._massstab_vorgabe[foto.absolute()] = (((0.0, 0.0), (_px(10), 0.0)), 10.0)
    assert f.bild_laden(foto)
    assert len(f.ergebnis.werkzeuge) == 2
    return _index_bei(f, 23, 50)


def _gespeichert_mit_linie(f, tmp_path, name="U-Profil"):
    _mit_linie(f, tmp_path)
    f.feld_umriss.setValue(0.0)
    f.verlauf.abschliessen()
    [neu] = f.in_bibliothek_uebernehmen([f.auswahl], [Uebernahmeangaben(name)])
    assert neu.linie is not None
    return neu.kennung


def _bib_eintrag(f, kennung):
    return Bibliothek.oeffnen(f.bibliotheksordner).eintrag(kennung)


def _ueberschreiben_antworten(f):
    from werkzeugkontur.gui import UEBERSCHREIBEN
    f.namensrueckfrage = lambda _name, _weitere: (UEBERSCHREIBEN, False)


def test_ueberschreiben_ueber_den_namen_regeln_fuer_die_linie(fenster, tmp_path):
    """Punkt 1 und 9: gleiches Foto ohne Linie behält die alte, ausdrücklich entfernt löscht sie (Rückgängig in der
    Bibliothek holt sie wieder), ein anderes Foto ohne Linie löscht sie mit Hinweis."""
    kennung = _gespeichert_mit_linie(fenster, tmp_path)
    _ueberschreiben_antworten(fenster)
    u = _index_bei(fenster, 23, 50)
    # gleiches Foto, Linie nicht ausdrücklich entfernt (hier: nur aus der Liste genommen): sie bleibt
    fenster.vorbereitet.linien.clear()
    fenster.neu_rechnen()
    fenster.in_bibliothek_uebernehmen([u], [Uebernahmeangaben("U-Profil")])
    gelesen = _bib_eintrag(fenster, kennung)
    assert gelesen.linie is not None
    # die Kopie unter Fotos/<Prüfsumme> zählt als dasselbe Foto, auch in anderer Schreibweise
    teile = gelesen.herkunft.bild.split("/")
    assert teile[0] == "Fotos"
    gelesen.herkunft.bild = "/".join([teile[0], teile[1].upper(), *teile[2:]])
    assert fenster._gleiches_foto(gelesen)
    # gleiches Foto, ausdrücklich entfernt: sie fällt weg
    assert fenster.linienebene_anlegen(u)
    assert fenster.linienebene_entfernen(_index_bei(fenster, 23, 50))
    fenster.in_bibliothek_uebernehmen([_index_bei(fenster, 23, 50)], [Uebernahmeangaben("U-Profil")])
    assert _bib_eintrag(fenster, kennung).linie is None
    assert tx("erfassung.uebernahme.linie_neues_foto", namen="U-Profil") not in fenster.statusBar().currentMessage()
    ansicht = fenster.bibliothek_ansicht
    ansicht.rueckgaengig()
    assert ansicht.bib.eintraege[kennung].linie is not None and _bib_eintrag(fenster, kennung).linie is not None
    # anderes Foto ohne Linie: die alte passt nicht zur neuen Kontur und fällt weg, die Statuszeile sagt es
    u = _anderes_foto(fenster, tmp_path)
    fenster.in_bibliothek_uebernehmen([u], [Uebernahmeangaben("U-Profil")])
    assert _bib_eintrag(fenster, kennung).linie is None
    assert tx("erfassung.uebernahme.linie_neues_foto", namen="U-Profil") in fenster.statusBar().currentMessage()


def test_ersetzt_aus_anderem_foto_entfernt_die_alte_linie(fenster, tmp_path):
    """Punkt 1 und 9: „Ersetzt …“ (Neu erfassen) aus einem anderen Foto ohne Linie; Rückgängig in der Bibliothek."""
    kennung = _gespeichert_mit_linie(fenster, tmp_path)
    u = _anderes_foto(fenster, tmp_path)
    fenster.neu_erfassen_beginnen(kennung)
    assert fenster.eintrag_ersetzen(u)
    assert _bib_eintrag(fenster, kennung).linie is None
    assert tx("erfassung.status.linie_neues_foto") in fenster.statusBar().currentMessage()
    fenster.bibliothek_ansicht.rueckgaengig()
    assert _bib_eintrag(fenster, kennung).linie is not None
    # mit neuer Linie aus dem anderen Foto: die neue ersetzt die alte, ohne Hinweis
    fenster.bereich_setzen(0)
    u = _anderes_foto(fenster, tmp_path, "Drittes.png")
    assert fenster.linienebene_anlegen(u)
    fenster.neu_erfassen_beginnen(kennung)
    assert fenster.eintrag_ersetzen(fenster.auswahl)
    assert _bib_eintrag(fenster, kennung).linie is not None
    assert tx("erfassung.status.linie_neues_foto") not in fenster.statusBar().currentMessage()


def test_hand_linie_sperrt_den_einzug_und_speichert_den_enthaltenen(fenster, tmp_path):
    """Punkt 2: Hand-Kontur der Linie, der Einzug-Regler zeigt den Hinweis und ändert den gespeicherten Einzug nicht."""
    u = _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.feld_offset.setValue(0.5)
    fenster.verlauf.abschliessen()
    fenster.neu_rechnen()
    assert fenster.feld_offset.slider.isEnabled()
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    u = fenster.auswahl
    l = fenster.ergebnis.werkzeuge[u].linie
    x, y = mm_nach_px(l.kontur.punkte[:1], fenster._bild_hoehe())[0]
    fenster.feinschliff_ziehen(0, x + 5, y + 5)
    fenster.feinschliff_loslassen()
    fenster.modus_setzen(Modus.ZEIGER)
    u = _index_bei(fenster, 23, 50)
    assert fenster.linienebene_von(u).hand is not None and fenster.linie_gewaehlt()
    assert not fenster.feld_offset.slider.isEnabled()
    assert fenster.feld_offset.label_wert.text() == tx("erfassung.kontur.einzug_hand")
    fenster.feld_offset.setValue(1.5)                        # auch programmatisch: der enthaltene Einzug bleibt
    fenster.verlauf.abschliessen()
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)).einstellungen.offset_mm == pytest.approx(0.5)
    [neu] = fenster.in_bibliothek_uebernehmen([_index_bei(fenster, 23, 50)], [Uebernahmeangaben("U-Hand")])
    gelesen = _bib_eintrag(fenster, neu.kennung)
    assert gelesen.linie.hand and gelesen.linie.einzug_enthalten_mm == pytest.approx(0.5)
    # die Tasche hat ihren eigenen, freien Offset-Regler
    fenster.ebene_waehlen(_index_bei(fenster, 23, 50), False)
    assert fenster.feld_offset.slider.isEnabled()
    assert fenster.feld_offset.label_wert.text() != tx("erfassung.kontur.einzug_hand")


def _auf_papier(ebene, punkt):
    """Anker samt zuletzt gerechneter Linie auf das Papier verschieben: so trifft die Ebene kein Werkzeug mehr, auch
    nicht über die Überdeckung (`pipeline._linien_neu_verankern`), und bleibt verwaist."""
    if ebene.zuletzt_px is not None:
        ebene.zuletzt_px = ebene.zuletzt_px + np.round(np.subtract(punkt, ebene.punkt)).astype(np.int32)
    ebene.punkt = punkt


def _verwaist_bei(f, u, x_mm, y_mm):
    _auf_papier(f.linienebene_von(u), (float(_px(x_mm)), float(_px(y_mm))))
    f.neu_rechnen()
    assert f.ergebnis.linien_verwaist


def test_verwaiste_linie_entfernen_und_rueckfrage_nur_fuer_betroffene(fenster, tmp_path, erwartete_dialoge,
                                                                       monkeypatch):
    """Punkt 3 und 9: Rückfrage nur für das nächstgelegene Werkzeug, auch auf dem Weg „Ersetzt …“; Entfernen per
    Link und Kontextmenü, mit Rückgängig."""
    from werkzeugkontur.gui import LINK_VERWAIST
    u = _mit_linie(fenster, tmp_path)
    _verwaist_bei(fenster, u, 10, 50)                        # links neben dem U auf dem Papier
    u, r = _index_bei(fenster, 23, 50), _index_bei(fenster, 130, 45)
    assert fenster._verwaist_betroffen() == {u}
    assert LINK_VERWAIST in fenster.label_warnungen.text()
    geoeffnet = []
    monkeypatch.setattr(fenster, "_uebernahme_angaben", lambda indizes: geoeffnet.append(indizes))
    fenster.werkzeug_auswaehlen(r)                           # nur das Rechteck: keine Rückfrage
    fenster.in_bibliothek_dialog()
    assert geoeffnet == [[r]] and not erwartete_dialoge
    fenster.werkzeug_auswaehlen(u)                           # das U: Rückfrage, Abbrechen (Dialog-Wache)
    fenster.in_bibliothek_dialog()
    assert geoeffnet == [[r]] and any("Linienebene ohne Werkzeug" in d for d in erwartete_dialoge)
    # „Ersetzt …“ mit dem betroffenen Werkzeug fragt ebenso
    [eintrag] = fenster.in_bibliothek_uebernehmen([r], [Uebernahmeangaben("Rechteck")])
    fenster.neu_erfassen_beginnen(eintrag.kennung)
    erwartete_dialoge.clear()
    assert not fenster.eintrag_ersetzen(u)
    assert any("Linienebene ohne Werkzeug" in d for d in erwartete_dialoge)
    fenster.neu_erfassen_abbrechen()
    # im einfachen Modus kein Link und kein Entfernen (Linienebenen bearbeitet nur der Expertenmodus)
    fenster._expertenmodus_umschalten(False)
    try:
        assert LINK_VERWAIST not in fenster.label_warnungen.text()
        assert not fenster.verwaiste_linien_entfernen() and len(fenster.vorbereitet.linien) == 1
    finally:
        fenster._expertenmodus_umschalten(True)
    # Entfernen über den Link im Hinweis, Rückgängig holt sie zurück
    fenster.label_warnungen.linkActivated.emit(LINK_VERWAIST)
    assert fenster.vorbereitet.linien == [] and not fenster.ergebnis.linien_verwaist
    assert LINK_VERWAIST not in fenster.label_warnungen.text()
    fenster.rueckgaengig()
    assert len(fenster.vorbereitet.linien) == 1 and fenster.ergebnis.linien_verwaist
    # Entfernen über das Kontextmenü, auch ohne gewähltes Werkzeug
    fenster.werkzeug_auswaehlen(None)
    texte = []
    fenster.menue_abfrage = lambda t: texte.extend(t) or tx("erfassung.ebene.verwaist_entfernen")
    fenster.werkzeug_menue(None)
    assert tx("erfassung.ebene.verwaist_entfernen") in texte
    assert fenster.vorbereitet.linien == []


def test_wieder_angelegt_bereinigt_die_entfernt_liste(fenster, tmp_path):
    """Punkt 4: erneutes Anlegen nimmt den Anker aus `_linien_entfernt`, Rückgängig stellt ihn wieder her."""
    u = _mit_linie(fenster, tmp_path)
    assert fenster.linienebene_entfernen(u)
    assert len(fenster._linien_entfernt) == 1
    assert fenster.linienebene_anlegen(_index_bei(fenster, 23, 50))
    assert fenster._linien_entfernt == []
    fenster.rueckgaengig()
    assert len(fenster._linien_entfernt) == 1 and fenster.linie_entfernt(_index_bei(fenster, 23, 50))


def test_alles_auf_standard_mit_linien(fenster, tmp_path):
    """Punkt 5 und 9: im einfachen Modus bleiben Linienebenen und ihre Pinselstriche, im Expertenmodus fallen sie weg
    (Rückgängig holt sie wieder)."""
    u = _mit_linie(fenster, tmp_path)
    fenster.pinselstrich([(_px(32), _px(30)), (_px(32), _px(40))])
    v = fenster.vorbereitet
    assert not v.linienkorrektur().leer
    fenster._expertenmodus_umschalten(False)
    try:
        fenster.alles_zuruecksetzen()
        # die Ebene bleibt und gehört weiter zum U, obwohl die Tasche jetzt ohne Gummiband ist (Anker neu gesetzt)
        assert len(v.linien) == 1 and not v.linienkorrektur().leer
        assert not fenster.ergebnis.linien_verwaist
        assert fenster.linienebene_von(_index_bei(fenster, 23, 50)) is not None
        fenster.rueckgaengig()
        assert fenster.ergebnis.werkzeuge[_index_bei(fenster, 23, 50)].profil is not None   # Gummiband wieder da
        fenster.wiederholen()
        assert not fenster.ergebnis.linien_verwaist
    finally:
        fenster._expertenmodus_umschalten(True)
    fenster.alles_zuruecksetzen()
    assert v.linien == [] and v.linienkorrektur().leer
    fenster.rueckgaengig()
    assert len(v.linien) == 1 and not v.linienkorrektur().leer


def test_pinsel_der_linie_wirkt_nur_im_bereich_des_werkzeugs(fenster, tmp_path):
    """Punkt 6: Striche außerhalb des Bereichs des gewählten Werkzeugs fallen weg."""
    u = _mit_linie(fenster, tmp_path)
    kl = fenster.vorbereitet.linienkorrektur()
    fenster.pinselstrich([(_px(125), _px(40)), (_px(135), _px(40))])   # im Rechteck, also beim Nachbarn
    assert kl.leer
    # über beide Bereiche: nur der Teil beim U bleibt
    fenster.pinselstrich([(_px(32), _px(30)), (_px(130), _px(30))])
    assert not kl.leer
    bereich_r = pipeline.werkzeug_bereich_px(fenster.ergebnis, _index_bei(fenster, 130, 45))
    stand = kl.im_raster(kl.stand())
    assert stand is not None and stand.shape == bereich_r.shape
    assert not np.any((stand > 0) & (bereich_r > 0))
    bereich_u = pipeline.werkzeug_bereich_px(fenster.ergebnis, _index_bei(fenster, 23, 50))
    assert np.any((stand > 0) & (bereich_u > 0))
    # der Radierer leert die Linienkorrektur (Punkt 9)
    fenster.radieren([(_px(32), _px(30)), (_px(130), _px(30))])
    assert kl.leer


def test_weiterbearbeiten_linie_nicht_gefunden_und_abweichung(fenster, tmp_path, monkeypatch):
    """Punkt 8 und 9: Hinweis bei fehlender Linie, echte Abweichung macht die Linie zur Hand-Kontur."""
    from werkzeugkontur import gui
    from werkzeugkontur.bibliothek import _verschieben
    kennung = _gespeichert_mit_linie(fenster, tmp_path)
    # echte Abweichung: die gespeicherte Linie liegt 2 mm daneben
    bib = fenster.bibliothek_ansicht.bib if fenster.bibliothek_ansicht.bib is not None else fenster._bibliothek()
    e = bib.eintraege[kennung]
    e.linie.kontur = _verschieben(e.linie.kontur, 2.0, 0.0)
    assert fenster.eintrag_weiterbearbeiten(kennung)
    u = fenster.auswahl
    assert fenster.linienebene_von(u).hand is not None
    assert tx("erfassung.status.linie_abweichung", wert="2")[:20] in fenster.statusBar().currentMessage()
    fenster.neu_erfassen_abbrechen()                         # abbrechen: die Bibliothek bleibt, wie sie war
    assert _bib_eintrag(fenster, kennung).linie.hand is False
    # Linie im Foto nicht gefunden (unendliche Abweichung): eigener Hinweis
    echt = gui.linie_abgleichen

    def nicht_gefunden(v, w, eintrag, grenze):
        echt(v, w, eintrag, -1.0)
        return float("inf")

    monkeypatch.setattr(gui, "linie_abgleichen", nicht_gefunden)
    assert fenster.eintrag_weiterbearbeiten(kennung)
    assert tx("erfassung.status.linie_nicht_gefunden") in fenster.statusBar().currentMessage()


def test_weiterbearbeiten_bricht_ab_ohne_linienreste(fenster, tmp_path, erwartete_dialoge):
    """Punkt 9: passt die Kontur nicht ins Foto, bleibt keine Linienebene zurück."""
    from werkzeugkontur.bibliothek import _verschieben
    kennung = _gespeichert_mit_linie(fenster, tmp_path)
    bib = fenster.bibliothek_ansicht.bib if fenster.bibliothek_ansicht.bib is not None else fenster._bibliothek()
    e = bib.eintraege[kennung]
    e.aussen = _verschieben(e.aussen, 60.0, 0.0)              # liegt jetzt auf dem Papier
    assert not fenster.eintrag_weiterbearbeiten(kennung)
    assert fenster.vorbereitet.linien == [] and erwartete_dialoge


def test_fremder_linienstrich_ohne_korrekturschritt(fenster, tmp_path):
    """Punkt 9: Anlegen am U kopiert keine Taschenstriche (korrekturschritt=False); Rückgängig lässt den Linienstrich
    am Rechteck stehen."""
    u = _laden(fenster, tmp_path)
    r = _index_bei(fenster, 130, 45)
    assert fenster.linienebene_anlegen(r)
    fenster.pinselstrich([(_px(125), _px(62)), (_px(135), _px(62))])   # Linienstrich am Rechteck
    kl = fenster.vorbereitet.linienkorrektur()
    assert not kl.leer
    vorher = kl.stand().copy()
    assert fenster.linienebene_anlegen(_index_bei(fenster, 23, 50))
    fenster.rueckgaengig()                                   # nur die Ebene des U geht, die Korrektur bleibt
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)) is None
    assert np.array_equal(kl.stand(), vorher)
    fenster.wiederholen()
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)) is not None and np.array_equal(kl.stand(), vorher)


def test_mehrere_werkzeuge_mit_linie_wechseln(fenster, tmp_path):
    """Punkt 9: Linien an beiden Werkzeugen, Regler je Ebene getrennt beim Wechsel."""
    u = _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.verlauf.abschliessen()
    r = _index_bei(fenster, 130, 45)
    assert fenster.linienebene_anlegen(r)
    assert fenster.auswahl == _index_bei(fenster, 130, 45) and fenster.linie_gewaehlt()
    fenster.feld_offset.setValue(0.5)
    fenster.verlauf.abschliessen()
    fenster.neu_rechnen()
    assert fenster.ebene_waehlen(_index_bei(fenster, 23, 50), True)
    assert fenster.feld_umriss.value() == 0.0 and fenster.feld_offset.value() == 0.0
    assert fenster.ebene_waehlen(_index_bei(fenster, 130, 45), True)
    assert fenster.feld_offset.value() == pytest.approx(0.5)
    assert fenster.ebene_waehlen(_index_bei(fenster, 130, 45), False)
    assert fenster.feld_offset.value() == 0.0 and fenster.label_gilt_kontur.text() == tx("erfassung.ebene.gilt_tasche")
    daten = [fenster.liste_werkzeuge.item(i).data(ROLLE_EBENEN) for i in range(2)]
    assert all(d[EBENE_LINIE] is not None for d in daten)


def test_feinschliff_an_gespiegelter_linie(fenster, tmp_path):
    """Punkt 9: Achse an der Linie, danach Feinschliff: Hand-Kontur, Achse bleibt, Kontur bleibt symmetrisch."""
    u = _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.verlauf.abschliessen()
    a0, a1 = (float(_px(32)), float(_px(10))), (float(_px(32)), float(_px(90)))
    assert fenster.symmetrie_setzen(u, a0, a1) is not None
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    u = fenster.auswahl
    l = fenster.ergebnis.werkzeuge[u].linie
    assert l.symmetrie is not None
    x, y = mm_nach_px(l.kontur.punkte[:1], fenster._bild_hoehe())[0]
    fenster.feinschliff_ziehen(0, x + 5, y + 5)
    fenster.feinschliff_loslassen()
    u = _index_bei(fenster, 23, 50)
    ebene = fenster.linienebene_von(u)
    assert ebene.hand is not None and ebene.symmetrie is not None
    p = kontur_abtasten(fenster.ergebnis.werkzeuge[u].linie.kontur)
    mitte = (p[:, 0].min() + p[:, 0].max()) / 2
    assert mitte == pytest.approx(32.0, abs=0.5)
    assert fenster.vorbereitet.handkonturen == [] and fenster.ergebnis.werkzeuge[u].hand is None


def test_endpunkt_ziehen_an_der_achse_der_linie_laesst_den_anderen_fest(fenster, tmp_path):
    """Block 145, Teil A: auch an der Linienebene bleibt beim Ziehen eines Endpunkts der andere liegen."""
    u = _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.verlauf.abschliessen()
    schwer = np.array(fenster._schwerpunkt_px(fenster._sym_ziel()))
    r = np.radians(30.0)
    richtung = np.array([np.cos(r), np.sin(r)])
    halb = float(_px(40))
    assert fenster.symmetrie_setzen(u, tuple(schwer - halb * richtung), tuple(schwer + halb * richtung)) is not None
    u = _index_bei(fenster, 23, 50)
    sym = fenster.linienebene_von(u).symmetrie
    assert sym is not None and fenster.symmetrie_von(u) is sym and fenster.vorbereitet.symmetrien == []
    a0_vorher = sym.a0
    schwer = np.array(fenster._schwerpunkt_px(fenster._sym_ziel()))      # nach dem Setzen neu gerechnet
    fang = fenster._fang_px()
    # a1 um a0 drehen, bis die Achse fang/5 am Schwerpunkt vorbeiläuft
    d = schwer - np.asarray(a0_vorher)
    phi = np.arctan2(d[1], d[0]) + np.arcsin(fang / 5 / float(np.hypot(*d)))
    ziel = np.asarray(a0_vorher) + 2 * halb * np.array([np.cos(phi), np.sin(phi)])
    fenster.symmetrie_ziehen(1, float(ziel[0]), float(ziel[1]))
    a0, a1 = fenster._sym_zug
    assert a0 == a0_vorher
    assert abs(sy.abstand(schwer, a0, a1)) < 1e-6
    fenster.symmetrie_loslassen()
    sym = fenster.linienebene_von(_index_bei(fenster, 23, 50)).symmetrie
    assert sym.a0 == a0_vorher and fenster.vorbereitet.symmetrien == []


def test_einfacher_modus_weiterbearbeiten_und_ersetzen_mit_linie(fenster, tmp_path):
    """Punkt 9: im einfachen Modus kommt die Linie beim Weiterbearbeiten mit (nicht gewählt), „Ersetzt …“ behält sie."""
    kennung = _gespeichert_mit_linie(fenster, tmp_path)
    linie_vorher = _bib_eintrag(fenster, kennung).linie.kontur
    fenster._expertenmodus_umschalten(False)
    try:
        assert fenster.eintrag_weiterbearbeiten(kennung)
        u = fenster.auswahl
        assert len(fenster.vorbereitet.linien) == 1 and not fenster.linie_gewaehlt()
        assert fenster.liste_werkzeuge.item(u).data(ROLLE_LINIE_ABZEICHEN)
        assert fenster.eintrag_ersetzen(u)
        gelesen = _bib_eintrag(fenster, kennung)
        assert gelesen.linie is not None
        assert _flaeche(gelesen.linie.kontur) == pytest.approx(_flaeche(linie_vorher), rel=0.02)
    finally:
        fenster._expertenmodus_umschalten(True)


def test_gummiband_auf_umriss_verankert_die_linie_neu_mit_verlauf(fenster, tmp_path):
    """Teil D: Die Tasche wechselt von Gummiband auf den Umriss, der Anker der Linie liegt dann im Spalt. Die Pipeline
    hängt die Ebene über ihre Linie wieder an das U, die Oberfläche übernimmt den neuen Anker; Rückgängig und
    Wiederholen bleiben ohne verwaiste Ebene."""
    u = _mit_linie(fenster, tmp_path)
    ebene = fenster.linienebene_von(u)
    spalt = (float(_px(32)), float(_px(50)))
    ebene.verankern(spalt)                                   # Anker im Spalt, gilt mit Gummiband noch
    fenster.neu_rechnen()
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)) is ebene
    fenster.ebene_waehlen(_index_bei(fenster, 23, 50), linie=False)
    fenster.feld_umriss.setValue(0.0)                        # Tasche: Umriss statt Gummiband
    fenster.verlauf.abschliessen()
    fenster.neu_rechnen()
    u = _index_bei(fenster, 23, 50)
    assert _index_bei(fenster, 32, 50) is None or _index_bei(fenster, 32, 50) != u    # Spalt offen
    assert not fenster.ergebnis.linien_verwaist
    w = fenster.ergebnis.werkzeuge[u]
    assert w.linie is not None and fenster.vorbereitet.linien[0].punkt != spalt
    fenster.rueckgaengig()
    assert not fenster.ergebnis.linien_verwaist and fenster.ergebnis.werkzeuge[_index_bei(fenster, 23, 50)].linie
    fenster.wiederholen()
    assert not fenster.ergebnis.linien_verwaist and fenster.ergebnis.werkzeuge[_index_bei(fenster, 23, 50)].linie


def test_bogen_biegen_in_der_linienebene(fenster, tmp_path):
    """Block 145: Biegen und Geradeziehen im Feinschliff wirken auf die gewählte Linie, nicht auf die Tasche."""
    from werkzeugkontur.geometrie import bogenmitte, kontur_gueltig, segment_biegen
    u = _mit_linie(fenster, tmp_path)
    fenster.feld_umriss.setValue(0.0)
    fenster.verlauf.abschliessen()
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    u = fenster.auswahl
    l = fenster.ergebnis.werkzeuge[u].linie
    tasche = fenster.ergebnis.werkzeuge[u].kontur
    assert fenster._feinschliff_werkzeug() is l
    hoehe = fenster._bild_hoehe()
    laengen = [np.hypot(*np.subtract(s.ende, s.start)) for s in l.kontur.segmente]
    i = int(np.argmax(laengen))
    s = l.kontur.segmente[i]
    mitte = np.array(bogenmitte(s))
    d = np.subtract(s.ende, s.start) / laengen[i]
    for vorzeichen in (1, -1):                              # die Seite, auf der die Linie gültig bleibt
        ziel_mm = mitte + vorzeichen * 2.0 * np.array([-d[1], d[0]])
        if kontur_gueltig(segment_biegen(l.kontur, i, tuple(ziel_mm))[0]):
            break
    x, y = mm_nach_px(np.array([ziel_mm]), hoehe)[0]
    gx, gy = mm_nach_px(np.array([mitte]), hoehe)[0]
    assert fenster.feinschliff_griff_treffer(gx, gy, 8.0) == i
    fenster.feinschliff_biegen(i, x, y, 8.0, frei=True)
    fenster.feinschliff_biegen_loslassen()
    u = fenster.auswahl
    ebene = fenster.linienebene_von(u)
    assert ebene.hand is not None and ebene.hand.kontur.segmente[i].ist_bogen
    assert fenster.vorbereitet.handkonturen == [] and fenster.ergebnis.werkzeuge[u].kontur == tasche
    assert fenster.verlauf._zurueck[-1].name == "Segment gebogen"
    # Rechtsklick auf den Griff: wieder gerade, eigener Schritt
    s = fenster.ergebnis.werkzeuge[u].linie.kontur.segmente[i]
    gx, gy = mm_nach_px(np.array([bogenmitte(s)]), hoehe)[0]
    fenster.feinschliff_rechtsklick(gx, gy, 8.0)
    assert not fenster.linienebene_von(fenster.auswahl).hand.kontur.segmente[i].ist_bogen
    assert fenster.verlauf._zurueck[-1].name == "Segment gerade"
    fenster.rueckgaengig()
    fenster.rueckgaengig()
    assert fenster.linienebene_von(_index_bei(fenster, 23, 50)).hand is None
