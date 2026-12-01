# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 77: Export und Import ganzer Bibliotheken (Suite S86, S67)."""

import json
import os
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QDialog

from werkzeugkontur import bibliothek_export as be
from werkzeugkontur import optionen as op
from werkzeugkontur import pipeline
from werkzeugkontur import schubladen as sb
from werkzeugkontur.bibliothek import DATEI_LISTEN, Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import REITER_EINSAETZE, Hauptfenster
from werkzeugkontur.gui_optionen import OptionenDialog


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _einsatz(ordner: Path, stamm: str, kennung: str, name: str, *werkzeuge: str) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    daten = {"format": 1, "kennung": kennung, "name": name,
             "werkzeuge": [{"kennung": k, "x_mm": 0, "y_mm": 0} for k in werkzeuge]}
    pfad = ordner / f"{stamm}.json"
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    pfad.with_suffix(".png").write_bytes(b"PNG" + kennung.encode())
    return pfad


def _schublade(ordner: Path, stamm: str, kennung: str, nummer: int, einsaetze=(), werkzeuge=()) -> Path:
    ordner.mkdir(parents=True, exist_ok=True)
    s = sb.Schublade(kennung, "Werkstatt", 1, nummer, einsaetze=[sb.Posten(k, 1) for k in einsaetze],
                     werkzeuge=[sb.Posten(k, 1) for k in werkzeuge])
    pfad = ordner / f"{stamm}.json"
    pfad.write_text(json.dumps(s.nach_json()), encoding="utf-8")
    return pfad


@pytest.fixture
def quelle(tmp_path):
    """Hauptordner mit zwei Werkzeugen, zwei Einsätzen und zwei Schubladen samt Schrankbemerkung."""
    haupt = tmp_path / "Quelle"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), kennung="klotz"))
    bib.listen["hersteller"] = ["Wera"]
    bib._listen_speichern()
    _einsatz(haupt / "Einsätze", "Fach", "e1", "Fach", "stab", "klotz")
    _einsatz(haupt / "Einsätze", "Zweit", "e2", "Zweit", "stab")
    _schublade(haupt / "Schubladen", "Werkstatt-1-1", "s1", 1, einsaetze=["e1"], werkzeuge=["stab"])
    _schublade(haupt / "Schubladen", "Werkstatt-1-2", "s2", 2, einsaetze=["e2"])
    (haupt / "Schubladen" / "schraenke.json").write_text(
        json.dumps({"format": 1, "schraenke": [{"ort": "Werkstatt", "schrank": 1, "bemerkung": "Rollwagen"}]}),
        encoding="utf-8")
    return haupt


def _dateien(wurzel: Path) -> dict[str, bytes]:
    return {p.relative_to(wurzel).as_posix(): p.read_bytes() for p in sorted(wurzel.rglob("*")) if p.is_file()}


# Rundlauf

@pytest.mark.parametrize("bereich", be.BEREICHE)
def test_rundlauf_je_bereich(tmp_path, quelle, bereich):
    ziel_zip = be.exportieren(quelle, bereich, tmp_path / "ex.zip")
    with zipfile.ZipFile(ziel_zip) as z:
        kopf = json.loads(z.read(be.KENNUNG))
        assert (kopf["bereich"], kopf["format"], kopf["programm"]) == (bereich, be.FORMAT, "Werkzeugkontur")   # bleibt für ältere Stände (Block 119)
        assert kopf["datum"] and kopf["version"]
        assert all(n == be.KENNUNG or n.startswith(be.ORDNER[bereich] + "/") for n in z.namelist())
    leer = tmp_path / "Leer"
    leer.mkdir()
    bericht = be.importieren(leer, ziel_zip, be.UEBERSPRINGEN, bereich)
    assert bericht.importiert == 2 and bericht.ersetzt == bericht.uebersprungen == bericht.fehlerhaft == 0
    assert _dateien(be.ordner(leer, bereich)) == _dateien(be.ordner(quelle, bereich))
    assert [p for p in leer.iterdir()] == [be.ordner(leer, bereich)]          # nur der eigene Bereich


def test_werkzeuge_mit_listen_und_schubladen_mit_schraenke(tmp_path, quelle):
    z = be.exportieren(quelle, be.WERKZEUGE, tmp_path / "w.zip")
    with zipfile.ZipFile(z) as arch:
        assert "Bibliothek/" + DATEI_LISTEN in arch.namelist()
    z = be.exportieren(quelle, be.SCHUBLADEN, tmp_path / "s.zip")
    with zipfile.ZipFile(z) as arch:
        assert "Schubladen/schraenke.json" in arch.namelist()


def test_vorschlag_name():
    from datetime import datetime
    assert be.vorschlag_name(be.WERKZEUGE, datetime(2026, 11, 23)) == "PasstScho_Werkzeuge_2026-11-23.zip"
    assert be.vorschlag_name(be.EINSAETZE, datetime(2026, 1, 2)) == "PasstScho_Einsätze_2026-01-02.zip"


# Konflikte

def test_vorschau_neu_konflikt_fehlerhaft(tmp_path, quelle):
    z = tmp_path / "e.zip"
    be.exportieren(quelle, be.EINSAETZE, z)
    ziel = tmp_path / "Ziel"
    _einsatz(ziel / "Einsätze", "Anders", "e1", "Anders")                    # gleiche Kennung, anderer Dateiname
    with zipfile.ZipFile(z, "a") as arch:
        arch.writestr("Einsätze/Kaputt.json", "{kein json")
    v = be.vorschau(ziel, z, be.EINSAETZE)
    assert (v.neu, v.konflikte, v.fehlerhaft) == (1, 1, 1)
    assert [p.kennung for p in v.mit_status(be.KONFLIKT)] == ["e1"]
    assert "Kaputt" in v.mit_status(be.FEHLERHAFT)[0].hinweis
    assert _dateien(ziel) == {"Einsätze/Anders.json": (ziel / "Einsätze" / "Anders.json").read_bytes(),
                              "Einsätze/Anders.png": (ziel / "Einsätze" / "Anders.png").read_bytes()}   # Vorschau schreibt nichts


def test_ersetzen_und_ueberspringen(tmp_path, quelle):
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    ziel = tmp_path / "Ziel"
    vorhanden = _einsatz(ziel / "Einsätze", "Anders", "e1", "Alter Name")
    alt = vorhanden.read_bytes()
    b = be.importieren(ziel, z, be.UEBERSPRINGEN, be.EINSAETZE)
    assert (b.importiert, b.uebersprungen, b.ersetzt) == (1, 1, 0) and vorhanden.read_bytes() == alt
    assert (ziel / "Einsätze" / "Zweit.json").is_file() and not (ziel / "Einsätze" / "Fach.json").exists()
    zweiter = tmp_path / "Z2"
    _einsatz(zweiter / "Einsätze", "Anders", "e1", "Alter Name")
    b = be.importieren(zweiter, z, be.ERSETZEN, be.EINSAETZE)
    assert (b.importiert, b.ersetzt, b.uebersprungen) == (1, 1, 0)
    neu = zweiter / "Einsätze" / "Anders.json"                              # ersetzt an der vorhandenen Stelle
    assert json.loads(neu.read_text(encoding="utf-8"))["name"] == "Fach"
    assert (zweiter / "Einsätze" / "Anders.png").read_bytes() == b"PNGe1"
    assert not (zweiter / "Einsätze" / "Fach.json").exists()
    assert len(list((zweiter / "Einsätze").glob("*.json"))) == 2


def test_werkzeug_ersetzen_im_vorhandenen_ordner(tmp_path, quelle):
    z = be.exportieren(quelle, be.WERKZEUGE, tmp_path / "w.zip")
    ziel = tmp_path / "Ziel"
    bib = Bibliothek.oeffnen(ziel / "Bibliothek")
    bib.speichern(Eintrag("Stab alt", _rechteck(5, 5), kennung="stab"))
    ordner_alt = bib.eintraege["stab"].ordner
    b = be.importieren(ziel, z, be.ERSETZEN, be.WERKZEUGE)
    assert (b.importiert, b.ersetzt) == (1, 1)
    neu = Bibliothek.oeffnen(ziel / "Bibliothek")
    assert sorted(e.name for e in neu.eintraege.values()) == ["Klotz", "Stab"] and neu.fehler == []
    assert neu.eintraege["stab"].ordner == ordner_alt


# listen.json und Schränke

def test_listen_json_wird_vereinigt(tmp_path, quelle):
    z = be.exportieren(quelle, be.WERKZEUGE, tmp_path / "w.zip")
    ziel = tmp_path / "Ziel"
    bib = Bibliothek.oeffnen(ziel / "Bibliothek")
    bib.listen["hersteller"] = ["Knipex", "wera"]                         # „wera“ gilt als gleich
    bib.artikelnummern["Knipex"] = ["88 03"]
    bib._listen_speichern()
    kategorien_vorher = list(bib.kategorien)
    be.importieren(ziel, z, be.UEBERSPRINGEN, be.WERKZEUGE)
    daten = json.loads((ziel / "Bibliothek" / DATEI_LISTEN).read_text(encoding="utf-8"))
    assert daten["hersteller"] == ["Knipex", "wera"] and daten["artikelnummer"] == {"Knipex": ["88 03"]}
    assert daten["kategorie"][: len(kategorien_vorher)] == kategorien_vorher and "Messzeug" in daten["kategorie"]
    ziel2 = tmp_path / "Ziel2"                                              # ohne eigene listen.json: Startliste bleibt
    be.importieren(ziel2, z, be.UEBERSPRINGEN, be.WERKZEUGE)
    d2 = json.loads((ziel2 / "Bibliothek" / DATEI_LISTEN).read_text(encoding="utf-8"))
    assert d2["hersteller"] == ["Wera"] and "Zangen" in d2["kategorie"]


def test_schraenke_werden_vereinigt(tmp_path, quelle):
    z = be.exportieren(quelle, be.SCHUBLADEN, tmp_path / "s.zip")
    ziel = tmp_path / "Ziel"
    (ziel / "Schubladen").mkdir(parents=True)
    (ziel / "Schubladen" / "schraenke.json").write_text(json.dumps({"format": 1, "schraenke": [
        {"ort": "Keller", "schrank": 2, "bemerkung": "Regal"}, {"ort": "werkstatt", "schrank": 1, "bemerkung": "Eigene"}]}),
        encoding="utf-8")
    be.importieren(ziel, z, be.UEBERSPRINGEN, be.SCHUBLADEN)
    eintraege = json.loads((ziel / "Schubladen" / "schraenke.json").read_text(encoding="utf-8"))["schraenke"]
    assert {(e["ort"], e["schrank"], e["bemerkung"]) for e in eintraege} == {("Keller", 2, "Regal"),
                                                                              ("werkstatt", 1, "Eigene")}
    be.importieren(ziel, z, be.ERSETZEN, be.SCHUBLADEN)                    # ersetzen: die Bemerkung aus der ZIP gilt
    eintraege = json.loads((ziel / "Schubladen" / "schraenke.json").read_text(encoding="utf-8"))["schraenke"]
    assert len(eintraege) == 2 and {e["bemerkung"] for e in eintraege} == {"Regal", "Rollwagen"}


# Verweise

def test_fehlende_verweise_im_bericht(tmp_path, quelle):
    ziel = tmp_path / "Ziel"
    Bibliothek.oeffnen(ziel / "Bibliothek").speichern(Eintrag("Stab", _rechteck(1, 1), kennung="stab"))
    b = be.importieren(ziel, be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip"), be.UEBERSPRINGEN, be.EINSAETZE)
    assert b.importiert == 2 and b.fehlende_verweise == [("Fach", 1)]       # „klotz“ fehlt, „stab“ gibt es
    assert "Fach: 1" in b.text() and "Werkzeuge" in b.text()
    b = be.importieren(ziel, be.exportieren(quelle, be.SCHUBLADEN, tmp_path / "s.zip"), be.UEBERSPRINGEN, be.SCHUBLADEN)
    assert b.importiert == 2 and b.fehlende_verweise == []                  # Einsätze eben importiert, „stab“ da
    leer = tmp_path / "Leer"
    b = be.importieren(leer, tmp_path / "s.zip", be.UEBERSPRINGEN, be.SCHUBLADEN)
    assert sorted(b.fehlende_verweise) == [("Werkstatt › Schrank 1 › Schublade 1", 2),
                                         ("Werkstatt › Schrank 1 › Schublade 2", 1)]   # e1 und stab bzw. e2 fehlen


# Ablehnung

def test_falscher_bereich_wird_abgelehnt(tmp_path, quelle):
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    ziel = tmp_path / "Ziel"
    with pytest.raises(ValueError, match="enthält Einsätze, nicht Werkzeuge"):
        be.importieren(ziel, z, be.UEBERSPRINGEN, be.WERKZEUGE)
    with pytest.raises(ValueError, match="Einsätze"):
        be.vorschau(ziel, z, be.WERKZEUGE)
    assert not ziel.exists()


def test_zip_ohne_kennungsdatei_wird_abgelehnt(tmp_path, quelle):
    from werkzeugkontur import sicherung as si
    sicherung = si.sichern(quelle, tmp_path / "Z").pfad
    with pytest.raises(ValueError, match="Wiederherstellen"):
        be.importieren(tmp_path / "Ziel", sicherung, be.UEBERSPRINGEN, be.EINSAETZE)
    kaputt = tmp_path / "kaputt.zip"
    kaputt.write_text("kein zip", encoding="utf-8")
    with pytest.raises(ValueError, match="lässt sich nicht öffnen"):
        be.importieren(tmp_path / "Ziel", kaputt, be.UEBERSPRINGEN)


def _programm_umschreiben(quelle_zip: Path, ziel_zip: Path, programm: str) -> Path:
    with zipfile.ZipFile(quelle_zip) as alt, zipfile.ZipFile(ziel_zip, "w") as neu:
        for info in alt.infolist():
            daten = alt.read(info)
            if info.filename == be.KENNUNG:
                kopf = json.loads(daten.decode("utf-8"))
                kopf["programm"] = programm
                daten = json.dumps(kopf).encode("utf-8")
            neu.writestr(info, daten)
    return ziel_zip


@pytest.mark.parametrize("programm", ["Werkzeugkontur", "PasstScho"])
def test_import_nimmt_exporte_vor_und_nach_der_umbenennung(tmp_path, quelle, programm):
    """Block 119: Der Import nimmt im Kopf „Werkzeugkontur“ (auch neue Exporte) und „PasstScho“."""
    z = _programm_umschreiben(be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip"), tmp_path / "p.zip", programm)
    v = be.vorschau(tmp_path / "Ziel", z, be.EINSAETZE)
    assert v.neu > 0 and v.fehlerhaft == 0


def test_import_lehnt_fremdes_programm_ab(tmp_path, quelle):
    z = _programm_umschreiben(be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip"), tmp_path / "p.zip", "Fremd")
    with pytest.raises(ValueError, match="keine Bibliotheks-ZIP aus PasstScho"):
        be.vorschau(tmp_path / "Ziel", z, be.EINSAETZE)


@pytest.mark.parametrize("name", ["../aussen.json", "Einsätze/../../aussen.json", "/abs.json", "C:/laufwerk.json"])
def test_zip_slip_wird_abgewiesen(tmp_path, quelle, name):
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    with zipfile.ZipFile(z, "a") as arch:
        arch.writestr(name, "{}")
    ziel = tmp_path / "Ziel"
    with pytest.raises(ValueError, match="unzulässigen Pfad"):
        be.importieren(ziel, z, be.UEBERSPRINGEN, be.EINSAETZE)
    assert not ziel.exists() and not (tmp_path / "aussen.json").exists()       # vor dem ersten Schreiben geprüft


def test_namenskollision_bei_anderer_kennung(tmp_path, quelle):
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    ziel = tmp_path / "Ziel"
    fremd = _einsatz(ziel / "Einsätze", "Fach", "fremd", "Fremder Fach")        # gleicher Dateiname, andere Kennung
    b = be.importieren(ziel, z, be.UEBERSPRINGEN, be.EINSAETZE)
    assert (b.importiert, b.umbenannt) == (2, 1)
    assert json.loads(fremd.read_text(encoding="utf-8"))["kennung"] == "fremd"
    kopie = ziel / "Einsätze" / "Fach (2).json"
    assert json.loads(kopie.read_text(encoding="utf-8"))["kennung"] == "e1"
    assert (ziel / "Einsätze" / "Fach (2).png").read_bytes() == b"PNGe1" and fremd.with_suffix(".png").read_bytes() == b"PNGfremd"


def test_werkzeugordner_namenskollision(tmp_path, quelle):
    z = be.exportieren(quelle, be.WERKZEUGE, tmp_path / "w.zip")
    ziel = tmp_path / "Ziel"
    (ziel / "Bibliothek" / "Stab-stab").mkdir(parents=True)                  # Ordner ohne werkzeug.json blockiert den Namen
    (ziel / "Bibliothek" / "Stab-stab" / "notiz.txt").write_text("bleibt", encoding="utf-8")
    b = be.importieren(ziel, z, be.UEBERSPRINGEN, be.WERKZEUGE)
    assert (b.importiert, b.umbenannt) == (2, 1)
    assert (ziel / "Bibliothek" / "Stab-stab" / "notiz.txt").read_text(encoding="utf-8") == "bleibt"
    assert (ziel / "Bibliothek" / "Stab-stab (2)" / "werkzeug.json").is_file()
    assert sorted(e.name for e in Bibliothek.oeffnen(ziel / "Bibliothek").eintraege.values()) == ["Klotz", "Stab"]


def test_doppelte_kennung_in_der_zip(tmp_path, quelle):
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    with zipfile.ZipFile(z, "a") as arch:
        arch.writestr("Einsätze/Doppelt.json", json.dumps({"format": 1, "kennung": "e1", "name": "Doppelt"}))
    b = be.importieren(tmp_path / "Ziel", z, be.UEBERSPRINGEN, be.EINSAETZE)
    assert (b.importiert, b.fehlerhaft) == (2, 1) and "Doppelt" in b.text()


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _dialog(tmp_path, haupt):
    d = OptionenDialog(op.Optionen(haupt))
    d.meldungen = []
    d.meldung = lambda titel, text: d.meldungen.append((titel, text))
    return d


def test_dialog_hat_die_sechs_knoepfe(app, tmp_path, quelle):
    d = _dialog(tmp_path, quelle)
    assert set(d.knoepfe_export) == set(d.knoepfe_import) == set(be.BEREICHE)
    assert all(k.text() == "Exportieren …" for k in d.knoepfe_export.values())
    assert all(k.text() == "Importieren …" for k in d.knoepfe_import.values())
    d.close()


def test_dialog_export_schreibt_datei(app, tmp_path, quelle):
    d = _dialog(tmp_path, quelle)
    gefragt = []
    ziel = tmp_path / "aus" / "Meine Werkzeuge"                              # ohne Endung: .zip wird ergänzt
    d.export_abfrage = lambda bereich, vorschlag: gefragt.append((bereich, vorschlag.name)) or ziel
    d.knoepfe_export[be.WERKZEUGE].click()
    assert gefragt[0][0] == be.WERKZEUGE and gefragt[0][1].startswith("PasstScho_Werkzeuge_") \
        and gefragt[0][1].endswith(".zip")
    geschrieben = tmp_path / "aus" / "Meine Werkzeuge.zip"
    assert geschrieben.is_file() and "exportiert" in d.meldungen[-1][1]
    d.export_abfrage = lambda *_a: None                                      # Abbruch: keine Meldung, keine Datei
    n = len(d.meldungen)
    assert d.bibliothek_exportieren(be.EINSAETZE) is None and len(d.meldungen) == n
    d.close()


def test_dialog_import_mit_rueckfrage_und_bericht(app, tmp_path, quelle):
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    ziel = tmp_path / "Ziel"
    _einsatz(ziel / "Einsätze", "Fach", "e1", "Alt")
    d = _dialog(tmp_path, ziel)
    signale = []
    d.bibliothek_importiert.connect(signale.append)
    fragen = []
    d.import_abfrage = lambda bereich: z
    d.konflikt_abfrage = lambda n: fragen.append(n) or None
    assert d.bibliothek_importieren(be.EINSAETZE) is None                     # Abbrechen: nichts geschieht
    assert fragen == [1] and signale == [] and not (ziel / "Einsätze" / "Zweit.json").exists() and d.meldungen == []
    d.konflikt_abfrage = lambda n: be.ERSETZEN
    bericht = d.bibliothek_importieren(be.EINSAETZE)
    assert (bericht.importiert, bericht.ersetzt) == (1, 1) and signale == [be.EINSAETZE]
    assert json.loads((ziel / "Einsätze" / "Fach.json").read_text(encoding="utf-8"))["name"] == "Fach"
    d.close()


def test_dialog_import_bericht_inhalt(app, tmp_path, quelle):
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    ziel = tmp_path / "Ziel"
    _einsatz(ziel / "Einsätze", "Fach", "e1", "Alt")
    d = _dialog(tmp_path, ziel)
    signale = []
    d.bibliothek_importiert.connect(signale.append)
    d.import_abfrage = lambda bereich: z
    d.konflikt_abfrage = lambda n: be.UEBERSPRINGEN
    bericht = d.bibliothek_importieren(be.EINSAETZE)
    assert (bericht.importiert, bericht.uebersprungen) == (1, 1) and signale == [be.EINSAETZE]
    titel, text = d.meldungen[-1]
    assert titel == "Importieren" and "1 importiert" in text and "1 übersprungen" in text
    assert "Werkzeuge" in text and "Fach" not in text.split("Verwiesene")[0]    # Hinweis auf fehlende Werkzeuge
    d.import_abfrage = lambda bereich: tmp_path / "e.zip"                     # falscher Bereich: Meldung, kein Signal
    signale.clear()
    assert d.bibliothek_importieren(be.SCHUBLADEN) is None
    assert "enthält Einsätze, nicht Schubladen" in d.meldungen[-1][1] and signale == []
    d.close()


def test_hauptfenster_laedt_nach_import_neu(app, tmp_path, quelle, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    z = be.exportieren(quelle, be.EINSAETZE, tmp_path / "e.zip")
    ziel = tmp_path / "Ziel"
    _einsatz(ziel / "Einsätze", "Vorhanden", "v1", "Vorhanden")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ziel)
    f.reiter_setzen(REITER_EINSAETZE)
    reiter = f.einsaetze_ansicht
    assert [d.name for d in reiter.verz.dateien] == ["Vorhanden"]
    monkeypatch.setattr(OptionenDialog, "_import_dialog", lambda self, bereich: z)
    monkeypatch.setattr(OptionenDialog, "_meldung_dialog", lambda self, titel, text: None)
    monkeypatch.setattr(OptionenDialog, "exec",
                        lambda self: self.bibliothek_importieren(be.EINSAETZE) and QDialog.Rejected)
    f.optionen_abfrage = f._optionen_dialog
    f.optionen_oeffnen()
    assert sorted(d.name for d in reiter.verz.dateien) == ["Fach", "Vorhanden", "Zweit"]
    f.close()
