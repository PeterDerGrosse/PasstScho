# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemeinsamer Export-Dialog (Block 113): Häkchen und Sperre, exklusive Gruppe, Merken, Vorschau, Warnung."""

import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QDialog

from werkzeugkontur import gui_exportdialog as ed
from werkzeugkontur.gui_exportdialog import ExportDialog, Format, Option

PRUEFBILDER = Path(os.environ["PRUEFBILDER"]) if os.environ.get("PRUEFBILDER") else None   # Prüfbilder nur auf Wunsch


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _dialog(tmp_path, formate=ed.FORMATE_EINSATZ, optionen=ed.OPTIONEN_EINSATZ, merker=None, **weitere):
    return ExportDialog(None, "Einsatz exportieren", formate, tmp_path / "Ratsche 3x2x4", optionen,
                        "einsatz", merker, **weitere)


def test_standards_wie_heute(app, tmp_path):
    d = _dialog(tmp_path)
    assert d.wahl().formate == {"stl", "3mf", "step", "dxf", "svg"}
    assert d.wahl().optionen == {"slicer": True}
    assert _dialog(tmp_path, ed.FORMATE_ERFASSUNG, ()).wahl().formate == {"dxf"}
    assert _dialog(tmp_path, ed.FORMATE_KONTUR, ()).wahl().formate == {"dxf", "svg"}
    assert _dialog(tmp_path, ed.FORMATE_GRUNDPLATTE, ()).wahl().formate == {"stl"}


def test_mindestens_ein_format(app, tmp_path):
    d = _dialog(tmp_path, ed.FORMATE_KONTUR, ())
    assert d.knopf_export.isEnabled()
    d.haekchen["dxf"].setChecked(False)
    assert d.knopf_export.isEnabled()
    d.haekchen["svg"].setChecked(False)
    assert not d.knopf_export.isEnabled() and "Mindestens ein Format" in d.label_warnung.text()
    d.accept()
    assert d.result() != QDialog.Accepted
    d.haekchen["svg"].setChecked(True)
    assert d.knopf_export.isEnabled()


def test_name_und_ordner_pruefen(app, tmp_path):
    d = _dialog(tmp_path, ed.FORMATE_KONTUR, ())
    d.feld_name.setText("a/b")
    assert not d.knopf_export.isEnabled()
    d.feld_name.setText("  ")
    assert not d.knopf_export.isEnabled()
    d.feld_name.setText("Zange\t1")
    assert not d.knopf_export.isEnabled()
    assert d.label_dateien.text() == "Keine Datei."             # bei Fehler im Namen keine Liste
    d.feld_name.setText("Zange 1.5")
    assert d.knopf_export.isEnabled()
    assert d.wahl().pfad("dxf") == tmp_path / "Zange 1.5.dxf"     # Punkt im Namen bleibt
    d.feld_ordner.setText("")
    assert not d.knopf_export.isEnabled()
    d.feld_ordner.setText("relativ\\ordner")
    assert not d.knopf_export.isEnabled() and "vollständigen Pfad" in d.label_warnung.text()
    d.feld_ordner.setText(str(tmp_path / "a?b"))
    assert not d.knopf_export.isEnabled() and "Zeichen" in d.label_warnung.text()
    datei = tmp_path / "datei.txt"
    datei.write_text("x")
    d.feld_ordner.setText(str(datei))
    assert not d.knopf_export.isEnabled() and "eine Datei" in d.label_warnung.text()
    d.feld_ordner.setText(str(tmp_path / "neu" / "unter"))   # gibt es noch nicht: erlaubt
    assert d.knopf_export.isEnabled()


def test_pruefen_der_seite(app, tmp_path):
    d = _dialog(tmp_path, pruefen=lambda w: "Nicht im Ordner Einsätze." if "json" in w.formate else None)
    assert d.knopf_export.isEnabled()
    d.haekchen["json"].setChecked(True)
    assert not d.knopf_export.isEnabled() and d.label_warnung.text() == "Nicht im Ordner Einsätze."


def test_option_braucht_format(app, tmp_path):
    d = _dialog(tmp_path)
    d.haekchen["3mf"].setChecked(False)
    assert not d.option_haekchen["slicer"].isEnabled()
    assert d.wahl().optionen == {"slicer": False}
    d.haekchen["3mf"].setChecked(True)
    assert d.wahl().optionen == {"slicer": True}


def test_exklusive_gruppe(app, tmp_path):
    d = _dialog(tmp_path, ed.FORMATE_GRUNDPLATTE, ())
    assert type(d.haekchen["stl"]).__name__ == "QRadioButton"
    d.haekchen["3mf"].setChecked(True)
    assert d.wahl().formate == {"3mf"}
    d.haekchen["step"].setChecked(True)
    assert d.wahl().formate == {"step"}
    d.haekchen["step"].click()                   # ein gewählter Radioknopf lässt sich nicht abwählen
    assert d.wahl().formate == {"step"} and d.knopf_export.isEnabled()


def test_exklusiv_gemischt_mit_haekchen(app, tmp_path):
    formate = (Format("a", "A", ".a", exklusiv_gruppe="g"), Format("b", "B", ".b", exklusiv_gruppe="g"),
               Format("c", "C", ".c", False))
    d = _dialog(tmp_path, formate, ())
    assert d.wahl().formate == {"a"}                   # zwei Standards in der Gruppe: der erste gilt
    d.haekchen["c"].setChecked(True)
    d.haekchen["b"].setChecked(True)
    assert d.wahl().formate == {"b", "c"}


def test_merken_je_schluessel(app, tmp_path):
    anderer = tmp_path / "Export"
    anderer.mkdir()
    merker: dict = {"fremd": 1}
    d = _dialog(tmp_path, merker=merker)
    d.haekchen["step"].setChecked(False)
    d.haekchen["pdf"].setChecked(True)
    d.option_haekchen["slicer"].setChecked(False)
    d.feld_ordner.setText(str(anderer))
    d.accept()
    assert d.result() == QDialog.Accepted
    assert merker["einsatz"] == {"formate": ["stl", "3mf", "dxf", "svg", "pdf"], "ordner": str(anderer),
                                 "optionen": {"slicer": False}}
    assert merker["fremd"] == 1
    neu = _dialog(tmp_path, merker=merker)
    assert neu.wahl().formate == {"stl", "3mf", "dxf", "svg", "pdf"}
    assert neu.wahl().ordner == anderer and neu.wahl().optionen == {"slicer": False}
    assert neu.feld_name.text() == "Ratsche 3x2x4"                    # der Name kommt immer von der Seite
    # anderer Schlüssel: eigene Wahl
    erf = ExportDialog(None, "Exportieren", ed.FORMATE_ERFASSUNG, tmp_path / "Bild", (), "erfassung", merker)
    assert erf.wahl().formate == {"dxf"} and erf.wahl().ordner == tmp_path


def test_merken_ohne_ordnervorrang_und_kaputte_werte(app, tmp_path):
    merker = {"einsatz": {"formate": ["xyz"], "ordner": str(tmp_path / "gibtsnicht"), "optionen": "kaputt"}}
    d = _dialog(tmp_path / "Einsaetze", merker=merker)
    assert d.wahl().formate == {"stl", "3mf", "step", "dxf", "svg"}       # unbekannt: Standards
    assert d.wahl().ordner == tmp_path / "Einsaetze"                      # gemerkter Ordner fehlt
    merker = {"einsatz": {"formate": ["dxf"], "ordner": str(tmp_path)}}
    d = _dialog(tmp_path / "Einsaetze", merker=merker, ordner_merken=False)
    assert d.wahl().formate == {"dxf"} and d.wahl().ordner == tmp_path / "Einsaetze"
    gp = {"g": {"formate": ["stl", "3mf"]}}                               # zwei in exklusiver Gruppe: Standards
    d = ExportDialog(None, "Grundplatten", ed.FORMATE_GRUNDPLATTE, tmp_path / "S1", (), "g", gp)
    assert d.wahl().formate == {"stl"}


def test_slicer_gesperrt_bleibt_gemerkt(app, tmp_path):
    merker: dict = {}
    d = _dialog(tmp_path, merker=merker)
    d.haekchen["3mf"].setChecked(False)
    assert d.wahl().optionen == {"slicer": False}             # wirksam aus
    d.accept()
    assert merker["einsatz"]["optionen"] == {"slicer": True}  # roh gemerkt
    neu = _dialog(tmp_path, merker=merker)
    neu.haekchen["3mf"].setChecked(True)
    assert neu.wahl().optionen == {"slicer": True}


@pytest.mark.parametrize("muell", [
    None, 5, "text", [], {"formate": "stl", "ordner": 7, "optionen": None},
    {"formate": [1, None, ["stl"], {"a": 1}], "ordner": ["C:/"], "optionen": {"slicer": "ja"}},
    {"formate": ["stl", 3], "ordner": "\x00kaputt", "optionen": {"slicer": False, 1: True}},
])
def test_kaputter_merker_wirft_nie(app, tmp_path, muell):
    merker = {"einsatz": muell}
    d = _dialog(tmp_path, merker=merker)
    assert d.wahl().formate and d.wahl().ordner == tmp_path
    d.accept()
    assert d.result() == QDialog.Accepted and isinstance(merker["einsatz"], dict)


def test_startwerte_vor_merker(app, tmp_path):
    merker = {"einsatz": {"formate": ["dxf"], "optionen": {"slicer": True}}}
    d = _dialog(tmp_path, merker=merker, formate_start={"stl", "svg"}, optionen_start={"slicer": False})
    assert d.wahl().formate == {"stl", "svg"} and d.wahl().optionen == {"slicer": False}
    erf = ExportDialog(None, "Exportieren", ed.FORMATE_ERFASSUNG, tmp_path / "Bild", formate_start={"svg"})
    assert erf.wahl().formate == {"svg"}
    leer = ExportDialog(None, "Exportieren", ed.FORMATE_ERFASSUNG, tmp_path / "Bild", formate_start=set())
    assert leer.wahl().formate == {"dxf"}                    # nichts gewählt: Standards


def test_abbrechen_merkt_nichts(app, tmp_path):
    merker: dict = {}
    d = _dialog(tmp_path, merker=merker)
    d.haekchen["stl"].setChecked(False)
    d.reject()
    assert merker == {}


def test_dateinamen_vorschau(app, tmp_path):
    d = _dialog(tmp_path)
    d.haekchen["pdf"].setChecked(True)
    d.haekchen["json"].setChecked(True)
    namen = [p.name for p in d.dateien()]
    assert namen == ["Ratsche 3x2x4.stl", "Ratsche 3x2x4.3mf", "Ratsche 3x2x4.step", "Ratsche 3x2x4.dxf",
                     "Ratsche 3x2x4.svg", "Ratsche 3x2x4_1zu1.pdf", "Ratsche 3x2x4.json"]
    assert d.label_dateien.text().splitlines() == namen
    d.feld_name.setText("Neu")
    assert d.label_dateien.text().splitlines()[0] == "Neu.stl"


def _kachelnamen(wahl):
    endung = next(iter(wahl.formate))
    return [f"{wahl.name}_FeldF1_Kachel{i}_4x3.{endung}" for i in range(1, 11)]


def test_vorschau_grundplatten_viele_dateien(app, tmp_path):
    d = ExportDialog(None, "Grundplatten exportieren", ed.FORMATE_GRUNDPLATTE, tmp_path / "S1" / "S1", (), "g",
                     None, ordner_merken=False, dateien=ed.grundplatten_dateien(_kachelnamen))
    d.haekchen["3mf"].setChecked(True)
    assert len(d.dateien()) == 11 and d.dateien()[-1].name == "S1_Druckliste.csv"     # wie ka.exportieren
    assert d.wahl().ordner == tmp_path / "S1"
    zeilen = d.label_dateien.text().splitlines()
    assert zeilen[0] == "S1_FeldF1_Kachel1_4x3.3mf" and zeilen[-1] == "… und 3 weitere"
    d.feld_name.setText("Keller")                            # der Name ist das Präfix
    assert d.dateien()[0].name == "Keller_FeldF1_Kachel1_4x3.3mf"
    assert d.dateien()[-1].name == "Keller_Druckliste.csv"


def test_grundplatte_ohne_kacheln_gesperrt(app, tmp_path):
    d = ExportDialog(None, "Grundplatten", ed.FORMATE_GRUNDPLATTE, tmp_path / "S1", (), "g", None,
                     dateien=ed.grundplatten_dateien(lambda _w: []))
    assert not d.knopf_export.isEnabled() and "keine Datei" in d.label_warnung.text()


def test_grundplatte_alle_kachelformate(app, tmp_path):
    from werkzeugkontur import kacheln as ka
    d = ExportDialog(None, "Grundplatten", ed.FORMATE_GRUNDPLATTE, tmp_path / "S1")
    assert list(d.haekchen) == list(ka.FORMATE)


def test_ueberschreib_warnung(app, tmp_path):
    d = _dialog(tmp_path, ed.FORMATE_KONTUR, ())
    assert not d.label_warnung.text() and d.knopf_export.text() == "Exportieren"
    (tmp_path / "Ratsche 3x2x4.svg").write_text("alt")
    d.feld_name.setText("Ratsche 3x2x4")                # neu prüfen
    d._aktualisieren()
    assert "„Ratsche 3x2x4.svg“ gibt es schon" in d.label_warnung.text()
    assert d.knopf_export.text() == "Überschreiben" and d.knopf_export.isEnabled()
    (tmp_path / "Ratsche 3x2x4.dxf").write_text("alt")
    d._aktualisieren()
    assert "2 der Dateien" in d.label_warnung.text()
    d.haekchen["dxf"].setChecked(False)
    d.haekchen["svg"].setChecked(False)
    assert "Mindestens ein Format" in d.label_warnung.text()


def test_ordner_waehlen_austauschbar(app, tmp_path):
    d = _dialog(tmp_path / "fehlt" / "noch", ed.FORMATE_KONTUR, ())
    aufrufe = []

    def abfrage(_parent, _titel, start):
        aufrufe.append(start)
        return tmp_path / "gewaehlt"
    d.ordner_abfrage = abfrage
    d.ordner_waehlen()
    assert aufrufe == [tmp_path]                          # Start im nächsten vorhandenen Ordner
    assert d.wahl().ordner == tmp_path / "gewaehlt"
    assert not (tmp_path / "fehlt").exists()             # der Dialog legt nichts an
    d.ordner_abfrage = lambda *_: None
    d.ordner_waehlen()
    assert d.wahl().ordner == tmp_path / "gewaehlt"


def test_tasten_und_reihenfolge(app, tmp_path):
    d = _dialog(tmp_path, ed.FORMATE_KONTUR, ())
    assert d.knopf_export.isDefault() and not d.knopf_abbrechen.autoDefault() and not d.knopf_ordner.autoDefault()
    from PySide6.QtCore import Qt
    reihe, w = [d.haekchen["dxf"]], d.haekchen["dxf"]
    while len(reihe) < 7:
        w = w.nextInFocusChain()
        if w.focusPolicy() & Qt.TabFocus:
            reihe.append(w)
    assert reihe[1:7] == [d.haekchen["svg"], d.feld_ordner, d.knopf_ordner, d.feld_name, d.knopf_export,
                          d.knopf_abbrechen]


def test_export_fragen(app, tmp_path, monkeypatch):
    monkeypatch.setattr(ExportDialog, "exec", lambda self: QDialog.Rejected)
    assert ed.export_fragen(None, "Exportieren", ed.FORMATE_KONTUR, tmp_path / "K") is None

    def annehmen(self):
        self.haekchen["svg"].setChecked(False)
        self.accept()
        return self.result()
    monkeypatch.setattr(ExportDialog, "exec", annehmen)
    merker: dict = {}
    wahl = ed.export_fragen(None, "Exportieren", ed.FORMATE_KONTUR, tmp_path / "K", merk_schluessel="k",
                            merker=merker)
    assert wahl.formate == {"dxf"} and wahl.pfade() == [tmp_path / "K.dxf"] and merker["k"]["formate"] == ["dxf"]


def test_ohne_formate_fehler(app, tmp_path):
    with pytest.raises(ValueError):
        ExportDialog(None, "x", (), tmp_path / "a")


def test_eigene_option_ohne_bedingung(app, tmp_path):
    d = _dialog(tmp_path, ed.FORMATE_KONTUR, (Option("zip", "Als ZIP", False),))
    assert d.option_haekchen["zip"].isEnabled() and d.wahl().optionen == {"zip": False}


@pytest.mark.skipif(PRUEFBILDER is None, reason="Prüfbilder nur mit PRUEFBILDER")
def test_pruefbilder(app, tmp_path):
    from PySide6.QtWidgets import QMainWindow
    from werkzeugkontur.stil import stylesheet
    fenster = QMainWindow()                       # Stylesheet wie im Hauptfenster, der Dialog erbt es
    fenster.setStyleSheet(stylesheet())
    PRUEFBILDER.mkdir(parents=True, exist_ok=True)
    (tmp_path / "Ratsche 3x2x4.stl").write_text("alt")

    def namen(wahl):
        return [f"{wahl.name}_FeldF1_Kachel{i}_4x3.{next(iter(wahl.formate))}" for i in range(1, 7)]
    varianten = {
        "erfassung": dict(titel="Exportieren", formate=ed.FORMATE_ERFASSUNG, ziel=tmp_path / "Messschieber"),
        "kontur": dict(titel="Kontur exportieren", formate=ed.FORMATE_KONTUR, ziel=tmp_path / "Seitenschneider"),
        "einsatz": dict(titel="Einsatz exportieren", formate=ed.FORMATE_EINSATZ, ziel=tmp_path / "Ratsche 3x2x4",
                        optionen=ed.OPTIONEN_EINSATZ),
        "grundplatte": dict(titel="Grundplatten exportieren", formate=ed.FORMATE_GRUNDPLATTE,
                            ziel=tmp_path / "Werkstatt-S1-3", ordner_merken=False, dateien=ed.grundplatten_dateien(namen)),
    }
    for name, a in varianten.items():
        d = ExportDialog(fenster, a.pop("titel"), a.pop("formate"), a.pop("ziel"), **a)
        d.adjustSize()
        d.show()
        app.processEvents()
        assert d.height() < 860, f"{name} passt nicht auf 1440×900"
        d.grab().save(str(PRUEFBILDER / f"export_{name}.png"))
        d.close()
