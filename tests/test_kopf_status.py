# SPDX-License-Identifier: GPL-3.0-or-later
"""Kopf (UI1, UI2) und Statuszeile je Bereich (UI4), Block 113."""

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QPushButton
import pytest

from werkzeugkontur import pipeline
from werkzeugkontur.gui import (
    BEREICH_BIBLIOTHEK,
    BEREICH_EINSATZ,
    BEREICH_ERFASSUNG,
    BEREICH_SCHUBLADE,
    Hauptfenster,
    Modus,
)
from werkzeugkontur.stil import stylesheet, stylesheet_anwendung


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_a: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    yield f
    f.close()


def test_kopf_nach_ui1(fenster, app):
    fenster.show()
    app.processEvents()
    assert not hasattr(fenster, "knopf_export_kopf")                      # kein zweites Exportieren (UI2)
    kopf = fenster.centralWidget().layout().itemAt(0).widget()
    assert kopf.objectName() == "kopfleiste" and kopf.height() == 56
    assert fenster.knopf_oeffnen not in kopf.findChildren(QPushButton)    # Bild öffnen nur in der Erfassung
    assert fenster.knopf_oeffnen.parent() is fenster.aktionsleiste_erfassung
    assert fenster.knopf_alles_zuruecksetzen.text() == "Alles zurücksetzen"
    assert fenster.aktion_zuruecksetzen.text() == "Zurücksetzen"
    for bereich, text in ((BEREICH_ERFASSUNG, "Erfassung"), (BEREICH_BIBLIOTHEK, "Bibliotheken"),
                          (BEREICH_EINSATZ, "Einsatz"), (BEREICH_SCHUBLADE, "Schublade")):
        k = fenster.bereich_gruppe.button(bereich)
        assert k.text() == text and k.property("rolle") == "nav"
        assert fenster.reiter_ziffern[bereich].text() == str(bereich + 1)
    assert fenster.reiter_ziffern[BEREICH_ERFASSUNG].property("an") == "true"
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert fenster.reiter_ziffern[BEREICH_EINSATZ].property("an") == "true"
    assert fenster.reiter_ziffern[BEREICH_ERFASSUNG].property("an") == "false"
    logo = kopf.findChild(type(fenster.label_datei), "logo")
    assert logo is not None and not logo.pixmap().isNull()
    assert kopf.findChild(type(fenster.label_datei), "marke_passt").text() == "Passt"
    assert kopf.findChild(type(fenster.label_datei), "marke_scho").text() == "Scho"


def test_stylesheet_auch_fuer_dialoge(fenster, app):
    """Volles Stylesheet am Fenster, kleines an der Anwendung für Fenster ohne Eltern (Review Block 113)."""
    assert fenster.styleSheet() == stylesheet() and app.styleSheet() == stylesheet_anwendung()
    d = QDialog()                                                          # ohne Elternfenster
    d.ensurePolished()
    assert d.palette().window().color().name() == "#14161a"
    m = QMessageBox()
    m.ensurePolished()
    assert m.palette().window().color().name() == "#14161a"


def test_startmeldung_bleibt(fenster):
    """Die Startmeldung wird nicht mehr durch modus_setzen(ZEIGER) im Konstruktor überschrieben (UI4)."""
    assert fenster.statusBar().currentMessage().startswith("Bild öffnen, um zu beginnen.")


def test_hinweis_je_bereich(fenster, app):
    status = fenster.statusBar()
    start = status.currentMessage()
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert "Draufsicht" in status.currentMessage()
    fenster.modus_setzen(Modus.PINSEL)                     # Hinweis der Erfassung nur in deren Fach
    assert status.currentMessage().startswith("Werkzeug aus der Bibliothek")
    assert status.meldung(BEREICH_ERFASSUNG).startswith("Pinsel:")
    fenster.einsatz_ansicht.meldung.emit("Einsatz gespeichert.")
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    assert status.currentMessage().startswith("Ordner ")
    fenster.bibliothek_ansicht.meldung.emit("Wiederholt: Löschen.")
    assert status.currentMessage() == "Wiederholt: Löschen."
    fenster.bereich_setzen(BEREICH_EINSATZ)                # Text des Bereichs kommt wieder
    assert status.currentMessage() == "Einsatz gespeichert."
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    assert "Schublade" in status.currentMessage()
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    assert status.currentMessage().startswith("Pinsel:") and status.currentMessage() != start


def test_punkt_je_bereich(fenster):
    status = fenster.statusBar()
    assert "#9aa3af" in status.punkt.styleSheet()          # Erfassung ohne Bild: grau
    fenster.bereich_setzen(BEREICH_EINSATZ)
    assert "#3ecf8e" in status.punkt.styleSheet()          # andere Bereiche: bereit
    status.zustand_setzen("warnung", BEREICH_ERFASSUNG)
    assert "#3ecf8e" in status.punkt.styleSheet()
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    assert "#ffb020" in status.punkt.styleSheet()


def test_step_hinweis_nur_im_einsatz(fenster, app):
    fenster.show()
    fenster.einsatz_ansicht.label_hinweis.setText("STEP gesperrt")
    fenster.einsatz_ansicht.label_hinweis.setVisible(True)
    app.processEvents()
    assert not fenster.einsatz_ansicht.label_hinweis.isVisible()
    fenster.bereich_setzen(BEREICH_EINSATZ)
    app.processEvents()
    assert fenster.einsatz_ansicht.label_hinweis.isVisible()


def test_klappzustand_der_gruppen_wird_gespeichert(app, tmp_path, monkeypatch):
    from werkzeugkontur.bausteine import Gruppe, gruppen_zustand
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_a: maske)
    datei = tmp_path / "einstellungen.json"
    f = Hauptfenster(einstellungsdatei=datei)
    Gruppe("Fuß", schluessel="test.fuss").setAufgeklappt(True)
    f.close()
    gruppen_zustand.clear()
    f = Hauptfenster(einstellungsdatei=datei)
    assert Gruppe("Fuß", schluessel="test.fuss").aufgeklappt
    f.close()
    gruppen_zustand.clear()


def test_meldungen_der_erfassung_bleiben_in_ihrem_fach(fenster, beispielbild_kopie, app):
    """F2: Bild laden aus einem anderen Bereich schreibt nicht in dessen Fach (Review Block 113)."""
    status = fenster.statusBar()
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    vorher = status.meldung(BEREICH_BIBLIOTHEK)
    fenster.alles_zuruecksetzen()                          # Meldung der Erfassung, ausgelöst in den Bibliotheken
    assert status.meldung(BEREICH_BIBLIOTHEK) == vorher and status.meldung(BEREICH_ERFASSUNG) != ""
    fenster.bild_laden(beispielbild_kopie)                 # wechselt in die Erfassung
    assert status.meldung(BEREICH_BIBLIOTHEK) == vorher
    assert not status.meldung(BEREICH_BIBLIOTHEK).startswith("Lade")
    assert fenster.bereiche.currentIndex() == BEREICH_ERFASSUNG


def test_kopf_zuruecksetzen_alias(fenster):
    assert fenster._kopf_zuruecksetzen is fenster.knopf_alles_zuruecksetzen
