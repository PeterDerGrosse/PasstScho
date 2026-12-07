# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 144: Rauchtest im einfachen Modus. Die übrigen Tests laufen im Expertenmodus (`conftest._expertenmodus_an`);
hier startet das Hauptfenster wie bei einem neuen Nutzer im einfachen Modus. Aufbau mit Einsatz samt Werkzeug,
Griffmulde und Form, Kontextmenüs, Fächer-Bin, Schublade, Optionen- und Drucker-Dialog, dann hin und zurück
umschalten. Prüft, dass nichts abstürzt, Versteckte versteckt bleiben und die Anmeldung nicht wächst."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import bausteine
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gui_kontextmenue as km
from werkzeugkontur import optionen as op
from werkzeugkontur import pipeline
from werkzeugkontur.bausteine import expertenmodus_aktiv, expertenmodus_anwenden
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, BEREICH_ERFASSUNG, BEREICH_SCHUBLADE, Hauptfenster, Modus
from werkzeugkontur.gui_einsatz import STANDARDBIN_FAECHER
from werkzeugkontur.gui_optionen import DruckerDialog, OptionenDialog


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture
def f(tmp_path, monkeypatch):
    assert os.environ["QT_QPA_PLATFORM"] == "offscreen"
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_a: maske)
    monkeypatch.setattr(op, "EXPERTENMODUS_STANDARD", False)          # wie ohne Einstellung: einfacher Modus
    expertenmodus_anwenden(False)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    w = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    w.hauptordner_setzen(tmp_path / "Ablage")
    w.einsatz_ansicht.rueckfrage = lambda _t, _x: True
    w.einsatz_ansicht.menue_abfrage = lambda _texte: None
    w.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    w.show()
    app.processEvents()
    yield w
    w.close()


def _texte(aktionen) -> list[str]:
    return [e[0] for e in km._flach(km.bereinigen(aktionen)) if e is not None]


def test_aufbau_und_umschalten_im_einfachen_modus(f):
    app = QApplication.instance()
    assert not expertenmodus_aktiv() and not f.knopf_experte.isChecked()
    a = f.einsatz_ansicht

    # Erfassung
    f.bereich_setzen(BEREICH_ERFASSUNG)
    app.processEvents()
    assert f.werkzeug_knoepfe[Modus.SYMMETRIE].isHidden() and f.rahmen_helligkeit_innen.isHidden()
    assert f.zeile_darstellung.isHidden() and f.gruppe_erweitert.label_kurz.text() == "Lücken"

    # Einsatz mit Werkzeug, Griffmulde und Form
    f.bereich_setzen(BEREICH_EINSATZ)
    app.processEvents()
    for w in (a.gruppen["fuss"], a.gruppen["ueberstand"], a.zeile_lippe, a.gruppe_tasche_werkzeug,
              a.knoepfe_form[em.FORM_LANGLOCH], a.knopf_code, a.knopf_linie):
        assert w.isHidden(), w
    assert not a.gruppen["faecher"].isVisibleTo(a.seite_einsatz)
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 2)
    eins = a.hinzufuegen("stab", 0.0, -15.0)
    mulde = a.mulde_anlegen((60.0, 20.0), (80.0, 20.0))
    form = a.form_anlegen(em.FORM_RECHTECK, (60.0, -40.0), 20.0, 20.0)
    assert eins and mulde and form
    app.processEvents()
    a.waehlen(eins)
    texte = _texte(a.menue_aktionen(("tasche", eins)))
    assert a.aktion_als_standard.text() not in texte and a.aktion_auf_standard.text() in texte
    assert a.aktion_linie.text() not in texte
    leer = _texte(a.menue_aktionen(None))
    assert a.aktion_kopie.text() not in leer
    a.mulde_waehlen(mulde)
    assert a.aktion_mulde_tiefe.text() not in _texte(a.menue_aktionen(("mulde", mulde)))
    a.form_waehlen(form)
    assert a.menue_form_scoop.text() not in _texte(a.menue_aktionen(("form", form)))     # Untermenü Scoop
    a._vorschau_rechtsklick(None)
    a.tiefe_setzen(eins, 3.0)
    app.processEvents()
    assert "Werkzeugtaschen" in a.label_expertenwerte.text()

    # hin und zurück, ein laufendes Langloch endet beim Ausschalten
    f.expertenmodus_setzen(True)
    app.processEvents()
    assert not a.gruppen["fuss"].isHidden() and not a.knoepfe_form[em.FORM_LANGLOCH].isHidden()
    a.aktion_langloch.trigger()
    app.processEvents()
    assert a.draufsicht.form_modus == em.FORM_LANGLOCH
    f.expertenmodus_setzen(False)
    app.processEvents()
    assert a.draufsicht.form_modus is None and a.gruppen["fuss"].isHidden()

    # Fächer-Bin im einfachen Modus
    assert a.standardbin_neu({"art": STANDARDBIN_FAECHER, "faecher_x": 2, "faecher_y": 1}, fragen=False)
    app.processEvents()
    assert a.gruppen["faecher"].isVisibleTo(a.seite_einsatz)
    _texte(a.menue_aktionen(None))

    # Schublade
    f.bereich_setzen(BEREICH_SCHUBLADE)
    app.processEvents()
    s = f.schublade_ansicht
    assert s.zeile_spiel.isHidden() and s.zeile_ueberstand.isHidden()

    # Dialoge: im einfachen Modus ohne Expertenzeilen, die Anmeldung wächst nicht
    n0 = len(bausteine._EXPERTEN)
    d = OptionenDialog(f.optionen, f, bereich="einsatz")
    d.show()
    app.processEvents()
    assert not d.feld_farbschicht.isVisibleTo(d) and not d.schalter_experte.isChecked()
    d.reject()
    dd = DruckerDialog(op.dr.H2D_EIN, [], f)
    dd.show()
    app.processEvents()
    assert not dd.feld_mindestmodul.isVisible()
    dd.reject()
    for _ in range(3):
        DruckerDialog(op.dr.H2D_EIN, [], f).close()
        OptionenDialog(f.optionen, f).close()
    app.processEvents()
    assert len(bausteine._EXPERTEN) == n0

    # zum Schluss noch einmal hin und zurück über alle Bereiche
    for an in (True, False, True):
        f.expertenmodus_setzen(an)
        for bereich in (BEREICH_ERFASSUNG, BEREICH_EINSATZ, BEREICH_SCHUBLADE):
            f.bereich_setzen(bereich)
            app.processEvents()
    assert expertenmodus_aktiv()
