# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 138: Die vier Zählstellen des Spendenhinweises über den echten Exportweg (Erfassung, Kontur, Einsatz,
Grundplatten). Gezählt wird nur, was geschrieben ist; „Kopie exportieren“ (nur JSON) zählt nicht."""

import os
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from werkzeugkontur import gui as gui_modul
from werkzeugkontur import gui_exportdialog, pipeline
from werkzeugkontur.gui import REITER_SCHUBLADEN
from werkzeugkontur.gui_exportdialog import ExportWahl

from test_einsatz_gui import ansicht, app, fenster, ordner  # noqa: F401


@pytest.fixture
def zaehler(monkeypatch):
    aufrufe = []
    echt = gui_exportdialog.export_erledigt
    monkeypatch.setattr(gui_exportdialog, "export_erledigt", lambda: (aufrufe.append(1), echt()))
    return aufrufe


def test_erfassung_zaehlt_nach_dem_schreiben(fenster, zaehler, tmp_path, monkeypatch):
    geschrieben = [tmp_path / "a.dxf"]
    monkeypatch.setattr(gui_modul, "exportieren", lambda _e, pfade: geschrieben)
    fenster.ergebnis = SimpleNamespace(stufe=pipeline.Stufe.FEIN)
    fenster.vorbereitet = SimpleNamespace(korrektur_speichern=lambda: None)
    fenster.veraltet = False
    assert fenster.exportieren({"dxf": tmp_path / "a.dxf"}) == geschrieben
    assert zaehler == [1] and fenster.optionen.exporte == 1

    def kaputt(_e, _p):
        raise OSError("voll")
    monkeypatch.setattr(gui_modul, "exportieren", kaputt)
    monkeypatch.setattr(gui_modul.QMessageBox, "warning", lambda *a: None)
    assert fenster.exportieren({"dxf": tmp_path / "a.dxf"}) == []
    assert zaehler == [1]                               # Fehler: nicht gezählt


def test_kontur_zaehlt(fenster, zaehler, monkeypatch):
    a = fenster.bibliothek_ansicht
    a.laden(fenster.ablage)
    def fragen(parent, titel, formate, ziel, **weitere):
        return ExportWahl({"dxf"}, ziel.parent, ziel.name, endungen={"dxf": ".dxf"}, reihenfolge=["dxf"])
    monkeypatch.setattr(gui_exportdialog, "export_fragen", fragen)
    pfade = a.kontur_exportieren("stab")
    assert pfade and pfade[0].exists()
    assert zaehler == [1]
    monkeypatch.setattr(gui_exportdialog, "export_fragen", lambda *a_, **k: None)
    assert a.kontur_exportieren("stab") == [] and zaehler == [1]


def test_einsatz_pdf_zaehlt_nur_geschrieben(ansicht, zaehler, tmp_path, export_wahl, monkeypatch):
    a = ansicht
    a.hinzufuegen("stab")
    export_wahl(tmp_path / "Stab")
    assert a.pdf_exportieren() is not None and zaehler == [1]

    def kaputt(_pfad):
        raise OSError("gesperrt")
    monkeypatch.setattr(a, "_pdf_schreiben", kaputt)
    a.pdf_exportieren()                                 # PDF nicht geschrieben: keine Zählung
    assert zaehler == [1]


def test_kopie_exportieren_zaehlt_nicht(ansicht, zaehler, tmp_path, export_wahl):
    a = ansicht
    a.hinzufuegen("stab")
    export_wahl(tmp_path / "Kopie")
    ziel = a.kopie_exportieren()
    assert ziel is not None and ziel.suffix == ".json" and ziel.exists()
    assert zaehler == []
    assert a.kopie_exportieren(tmp_path / "direkt.json") is not None and zaehler == []


def test_grundplatten_zaehlen(fenster, zaehler, tmp_path, monkeypatch):
    fenster.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Büro", 1)
    r.innenmass_setzen(kennung, 200.0, 150.0, 100.0)
    assert fenster.schublade_planen(kennung)

    def fragen(_parent, _titel, formate, ziel, **weitere):
        return ExportWahl({"stl"}, tmp_path / "Ausgabe", "B", endungen={"stl": ".stl"}, reihenfolge=["stl"])
    monkeypatch.setattr(gui_exportdialog, "export_fragen", fragen)
    pfade = fenster.schublade_ansicht.grundplatten_exportieren()
    assert pfade and all(Path(p).exists() for p in pfade)
    assert zaehler == [1]
