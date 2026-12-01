# SPDX-License-Identifier: GPL-3.0-or-later
"""Sicherung als ZIP mit zwei Zielen und Wiederherstellen (Block 51: S68)."""

import json
import os
import zipfile
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import optionen as op
from werkzeugkontur import sicherung as si
from werkzeugkontur.gui import Hauptfenster
from werkzeugkontur.gui_optionen import OptionenDialog

JETZT = datetime(2026, 11, 20, 14, 30, 5)


def _haupt(pfad: Path) -> Path:
    (pfad / "Bibliothek" / "stab").mkdir(parents=True)
    (pfad / "Einsätze").mkdir()
    (pfad / "Bibliothek" / "stab" / "werkzeug.json").write_text('{"a": 1}', encoding="utf-8")
    (pfad / "Einsätze" / "Fach.json").write_text('{"b": 2}', encoding="utf-8")
    (pfad / "Einsätze" / "Fach.json.tmp").write_text("halb", encoding="utf-8")
    return pfad


def _zeit(pfad: Path, t: float) -> None:
    os.utime(pfad, (t, t))


def _zips(ordner: Path) -> list[Path]:
    return sorted(ordner.glob("Werkzeugkontur_*.zip"))


def test_zip_inhalt_und_name(tmp_path):
    haupt = _haupt(tmp_path / "H")
    e = si.sichern(haupt, tmp_path / "Ziel", jetzt=JETZT)
    assert e.ok and e.pfad == tmp_path / "Ziel" / "Werkzeugkontur_2026-11-20.zip"
    with zipfile.ZipFile(e.pfad) as z:
        assert sorted(z.namelist()) == ["Bibliothek/stab/werkzeug.json", "Einsätze/Fach.json"]   # relativ, ohne .tmp
        assert json.loads(z.read("Einsätze/Fach.json")) == {"b": 2}
    assert [p.name for p in (tmp_path / "Ziel").iterdir()] == [e.pfad.name]    # keine Zwischendatei übrig


def test_zweite_am_selben_tag_ueberschreibt_nie(tmp_path):
    haupt = _haupt(tmp_path / "H")
    ziel = tmp_path / "Ziel"
    erste = si.sichern(haupt, ziel, jetzt=JETZT).pfad
    zweite = si.sichern(haupt, ziel, jetzt=JETZT, zweite_am_tag=True).pfad
    dritte = si.sichern(haupt, ziel, jetzt=JETZT, zweite_am_tag=True).pfad     # sogar in derselben Sekunde
    vierte = si.sichern(haupt, ziel, jetzt=JETZT).pfad                          # automatisch, Name belegt
    assert erste.name == "Werkzeugkontur_2026-11-20.zip"
    assert zweite.name == "Werkzeugkontur_2026-11-20_14-30-05.zip"
    assert dritte.name == "Werkzeugkontur_2026-11-20_14-30-06.zip"
    assert vierte.name == "Werkzeugkontur_2026-11-20_14-30-07.zip"
    assert all(p.exists() for p in (erste, zweite, dritte, vierte))


def test_aufbewahrung_nur_eigene_dateien(tmp_path):
    haupt = _haupt(tmp_path / "H")
    ziel = tmp_path / "Ziel"
    ziel.mkdir()
    fremd = [ziel / "Urlaub.zip", ziel / "Werkzeugkontur_alt.zip", ziel / "Werkzeugkontur_2026-11-01.txt",
             ziel / "notiz.txt"]
    for p in fremd:
        p.write_text("x", encoding="utf-8")
    for tag in (1, 2, 3, 4):
        (ziel / f"Werkzeugkontur_2026-11-{tag:02d}.zip").write_text("alt", encoding="utf-8")
    (ziel / "Werkzeugkontur_2026-11-03_08-00-00.zip").write_text("alt", encoding="utf-8")
    e = si.sichern(haupt, ziel, anzahl=3, jetzt=JETZT)
    assert sorted(p.name for p in si.eigene_sicherungen(ziel)) == [
        "Werkzeugkontur_2026-11-03_08-00-00.zip", "Werkzeugkontur_2026-11-04.zip", "Werkzeugkontur_2026-11-20.zip"]
    assert len(e.geloescht) == 3 and all(p.exists() for p in fremd)
    assert si.sichern(haupt, ziel, anzahl=0, jetzt=JETZT, zweite_am_tag=True).ok      # mindestens eine bleibt
    assert len(si.eigene_sicherungen(ziel)) == 1 and all(p.exists() for p in fremd)


def test_aenderung_und_einmal_am_tag(tmp_path):
    haupt = _haupt(tmp_path / "H")
    fach = haupt / "Einsätze" / "Fach.json"
    for p in haupt.rglob("*"):
        if p.is_file():
            _zeit(p, 1_700_000_000)
    (haupt / "Einsätze" / "Fach.json.tmp").write_text("neu", encoding="utf-8")      # Zwischendatei zählt nicht
    assert si.juengste_aenderung(haupt) == 1_700_000_000
    assert si.geaendert(haupt, None) and not si.geaendert(haupt, 1_700_000_000.0)
    assert si.geaendert(haupt, 1_699_999_999.0)
    assert not si.geaendert(tmp_path / "leer", None)
    gestern = datetime(2026, 11, 19, 20, 0).timestamp()
    heute_frueh = datetime(2026, 11, 20, 8, 0).timestamp()
    _zeit(fach, datetime(2026, 11, 20, 4, 0).timestamp())
    assert si.faellig(haupt, gestern, JETZT)                   # neuer Tag und geändert
    assert not si.faellig(haupt, heute_frueh, JETZT)           # heute schon gesichert
    _zeit(fach, gestern - 3600)
    _zeit(haupt / "Bibliothek" / "stab" / "werkzeug.json", gestern - 3600)
    assert not si.faellig(haupt, gestern, JETZT)               # nichts geändert
    assert si.faellig(haupt, None, JETZT)                      # nie gesichert, Dateien da


def test_ziel_in_hauptordner_wird_nicht_mitgesichert(tmp_path):
    haupt = _haupt(tmp_path / "H")
    ziel = haupt / "Sicherungen"
    assert si.sichern(haupt, ziel, jetzt=JETZT).ok
    e = si.sichern(haupt, ziel, jetzt=JETZT, zweite_am_tag=True)
    with zipfile.ZipFile(e.pfad) as z:
        assert not any(n.startswith("Sicherungen") for n in z.namelist())


def test_unerreichbares_ziel_haelt_das_andere_nicht_auf(tmp_path):
    haupt = _haupt(tmp_path / "H")
    belegt = tmp_path / "Datei"
    belegt.write_text("ich bin kein Ordner", encoding="utf-8")
    kaputt = si.sichern(haupt, belegt / "Unter", jetzt=JETZT)       # mkdir scheitert wie bei fehlendem Laufwerk
    assert not kaputt.ok and kaputt.fehler and kaputt.pfad is None
    assert not si.sichern(tmp_path / "gibtsnicht", tmp_path / "Z", jetzt=JETZT).ok
    s = si.Sicherung(ziel1=belegt / "Unter", ziel2=tmp_path / "Z2")
    neu, ergebnisse = si.ausfuehren(haupt, s, JETZT)
    assert [e.ok for e in ergebnisse] == [False, True]
    assert neu.letzte1 is None and neu.letzte2 == JETZT.timestamp()
    assert "Ziel 1" in neu.fehler1 and "20.11.2026 14:30" in neu.fehler1 and neu.fehler2 is None
    assert (tmp_path / "Z2" / "Werkzeugkontur_2026-11-20.zip").exists()
    # nächster Lauf am selben Tag: Ziel 1 versucht es erneut, Ziel 2 ist für heute fertig
    _zeit(haupt / "Einsätze" / "Fach.json", JETZT.timestamp() + 5)
    _neu2, ergebnisse = si.ausfuehren(haupt, neu, datetime(2026, 11, 20, 18, 0))
    assert [e.ziel for e in ergebnisse] == [belegt / "Unter"]


def test_ausfuehren_auto_nur_bei_aenderung_manuell_immer(tmp_path):
    haupt = _haupt(tmp_path / "H")
    for datei in haupt.rglob("*.json"):                            # Dateien sicher älter als der Sicherungsbeginn,
        _zeit(datei, JETZT.timestamp() - 3600)                     # sonst entscheidet die Uhr-Auflösung
    s = si.Sicherung(ziel1=tmp_path / "Z1")
    s1, erg = si.ausfuehren(haupt, s, JETZT)
    assert len(erg) == 1 and s1.letzte1 == JETZT.timestamp()
    spaeter = JETZT + __import__("datetime").timedelta(days=1)
    assert si.ausfuehren(haupt, s1, spaeter)[1] == []              # neuer Tag, aber nichts geändert
    _s2, erg = si.ausfuehren(haupt, s1, spaeter, automatisch=False)
    assert len(erg) == 1 and erg[0].pfad.name == f"Werkzeugkontur_{spaeter:%Y-%m-%d}_{spaeter:%H-%M-%S}.zip"
    gleich = si.Sicherung(ziel1=tmp_path / "Z1", ziel2=tmp_path / "Z1")
    assert [n for n, _ in gleich.ziele()] == [1]                   # gleiches Ziel zweimal zählt einmal


def test_wiederherstellen_in_neuen_ordner(tmp_path):
    haupt = _haupt(tmp_path / "H")
    zip_pfad = si.sichern(haupt, tmp_path / "Z", jetzt=JETZT).pfad
    neu = si.wiederherstellen(zip_pfad, tmp_path / "Neu" / "Haupt")
    assert neu == tmp_path / "Neu" / "Haupt"
    assert (neu / "Bibliothek" / "stab" / "werkzeug.json").read_text(encoding="utf-8") == '{"a": 1}'
    assert (neu / "Einsätze" / "Fach.json").exists() and not (neu / "Einsätze" / "Fach.json.tmp").exists()
    leer = tmp_path / "Leer"
    leer.mkdir()
    assert si.wiederherstellen(zip_pfad, leer) == leer and (leer / "Einsätze").is_dir()   # leerer Ordner geht


def test_wiederherstellen_lehnt_nicht_leeren_ordner_ab(tmp_path):
    haupt = _haupt(tmp_path / "H")
    zip_pfad = si.sichern(haupt, tmp_path / "Z", jetzt=JETZT).pfad
    voll = tmp_path / "Voll"
    voll.mkdir()
    (voll / "meine.txt").write_text("bleibt", encoding="utf-8")
    with pytest.raises(ValueError, match="nicht leer"):
        si.wiederherstellen(zip_pfad, voll)
    assert [p.name for p in voll.iterdir()] == ["meine.txt"]
    with pytest.raises(ValueError):
        si.wiederherstellen(zip_pfad, voll / "meine.txt")
    kaputt = tmp_path / "kaputt.zip"
    kaputt.write_text("keine zip", encoding="utf-8")
    with pytest.raises(ValueError, match="öffnen"):
        si.wiederherstellen(kaputt, tmp_path / "X")


@pytest.mark.parametrize("name", ["../draussen.txt", "a/../../draussen.txt", "/abs.txt", "C:/abs.txt",
                                  "..\\draussen.txt"])
def test_wiederherstellen_lehnt_zip_slip_ab(tmp_path, name):
    boese = tmp_path / "boese.zip"
    with zipfile.ZipFile(boese, "w") as z:
        z.writestr("gut.txt", "ok")
        z.writestr(name, "böse")
    ziel = tmp_path / "Ziel" / "Haupt"
    with pytest.raises(ValueError, match="unzulässig"):
        si.wiederherstellen(boese, ziel)
    assert not ziel.exists()
    assert not (tmp_path / "draussen.txt").exists() and not (tmp_path / "Ziel" / "draussen.txt").exists()


# Einstellungen

def test_einstellungen_rundlauf_und_standard(tmp_path):
    s = si.aus_einstellungen({}, tmp_path)
    assert s.automatisch and s.ziel1 == tmp_path / "Werkzeugkontur-Sicherungen" and s.ziel2 is None and s.anzahl == 14
    extra = {}
    neu = replace(s, ziel2=tmp_path / "NAS", anzahl=5, letzte1=12.5, fehler2="kaputt", automatisch=False)
    si.in_einstellungen(neu, extra)
    assert si.aus_einstellungen(json.loads(json.dumps(extra)), tmp_path) == neu
    assert si.aus_einstellungen({"sicherung": {"anzahl": "x", "ziel1": ""}}, tmp_path).ziel1 is None
    assert si.aus_einstellungen({"sicherung": "quatsch"}, tmp_path).anzahl == 14
    assert replace(s, letzte1=5.0).mit_ziel(1, tmp_path / "Z").letzte1 is None


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_dialog_felder_und_ergebnis(app, tmp_path):
    haupt = _haupt(tmp_path / "H")
    s = si.Sicherung(ziel1=tmp_path / "Z1", letzte1=datetime(2026, 11, 19, 8, 5).timestamp())
    d = OptionenDialog(op.Optionen(haupt, sicherung=s))
    assert d.haken_automatisch.isChecked() and d.feld_anzahl.value() == 14
    assert "19.11.2026 08:05" in d.label_letzte[1].text()
    assert d.label_ziele[2].text() == "nicht gesetzt" and not d.knopf_ziel2_leeren.isEnabled()
    d.ziel_abfrage = lambda nummer, start: tmp_path / f"neu{nummer}"
    assert d.ziel_waehlen(2) and d.ziel_waehlen(1)
    assert "Noch nicht gesichert" in d.label_letzte[1].text()       # neues Ziel: alte Zeit gilt nicht mehr
    d.haken_automatisch.setChecked(False)
    d.feld_anzahl.setValue(3)
    e = d.ergebnis().sicherung
    assert (e.automatisch, e.ziel1, e.ziel2, e.anzahl) == (False, tmp_path / "neu1", tmp_path / "neu2", 3)
    d.knopf_ziel2_leeren.click()
    assert d.ergebnis().sicherung.ziel2 is None and d.label_ziele[2].text() == "nicht gesetzt"
    d.close()


def test_dialog_jetzt_sichern_und_wiederherstellen(app, tmp_path):
    haupt = _haupt(tmp_path / "H")
    (tmp_path / "Datei").write_text("blockiert", encoding="utf-8")
    d = OptionenDialog(op.Optionen(haupt, sicherung=si.Sicherung(ziel1=tmp_path / "Z1",
                                                                 ziel2=tmp_path / "Datei" / "x")))
    meldungen = []
    d.meldung = lambda titel, text: meldungen.append((titel, text))
    d.knopf_jetzt.click()
    assert len(_zips(tmp_path / "Z1")) == 1
    assert "Ziel 1" in meldungen[-1][1] and "Ziel 2: fehlgeschlagen" in meldungen[-1][1]
    s = d.ergebnis().sicherung
    assert s.letzte1 is not None and s.letzte2 is None and s.fehler2
    assert "Letzte Sicherung" in d.label_letzte[1].text() and "fehlgeschlagen" in d.label_letzte[2].text()
    d.knopf_jetzt.click()                                              # zweite am Tag: eigene Datei mit Uhrzeit
    assert len(_zips(tmp_path / "Z1")) == 2
    zip_pfad = _zips(tmp_path / "Z1")[0]
    d.zip_abfrage = lambda start: zip_pfad
    d.neuer_ordner_abfrage = lambda start: haupt                       # nicht leer: abgelehnt
    d.knopf_wiederherstellen.click()
    assert d.ergebnis().hauptordner == haupt and "nicht leer" in meldungen[-1][1]
    d.neuer_ordner_abfrage = lambda start: tmp_path / "Zurueck"
    d.knopf_wiederherstellen.click()
    assert d.ergebnis().hauptordner == tmp_path / "Zurueck"
    assert (tmp_path / "Zurueck" / "Einsätze" / "Fach.json").exists()
    assert d.label_hauptordner.text() == str(tmp_path / "Zurueck")
    d.close()


def test_dialog_ohne_ziel_meldet(app, tmp_path):
    d = OptionenDialog(op.Optionen(tmp_path / "H"))
    meldungen = []
    d.meldung = lambda titel, text: meldungen.append(text)
    assert d.jetzt_sichern() == [] and "kein Ziel" in meldungen[0]
    d.close()


def _fenster(tmp_path, **sicherung) -> Hauptfenster:
    datei = tmp_path / "einstellungen.json"
    haupt = _haupt(tmp_path / "H")
    extra = {"hauptordner": str(haupt)}
    si.in_einstellungen(si.Sicherung(ziel1=tmp_path / "Z1", **sicherung), extra)
    datei.write_text(json.dumps(extra), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=datei)
    f.automatisch_sichern = True                    # wie in main()
    return f


def test_schliessen_sichert_automatisch_einmal_am_tag(app, tmp_path):
    (tmp_path / "Datei").write_text("blockiert", encoding="utf-8")
    f = _fenster(tmp_path, ziel2=tmp_path / "Datei" / "x")
    f.close()
    assert len(_zips(tmp_path / "Z1")) == 1
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))["sicherung"]
    assert gespeichert["letzte1"] and gespeichert["letzte2"] is None and "Ziel 2" in gespeichert["fehler2"]
    # zweites Fenster am selben Tag: Hinweis beim Start; Ziel 1 nicht erneut, Ziel 2 versucht es wieder
    g = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    g.automatisch_sichern = True
    gezeigt = []
    g.hinweis_anzeigen = lambda titel, text: gezeigt.append(text)
    app.processEvents()
    assert len(gezeigt) == 1 and "Ziel 2 fehlgeschlagen" in gezeigt[0]
    assert g.optionen.sicherung.fehler2 is None
    g.close()
    assert len(_zips(tmp_path / "Z1")) == 1
    neu = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))["sicherung"]
    assert "Ziel 2" in neu["fehler2"]                                           # erneut versucht, wieder gemerkt


def test_ohne_main_sichert_das_fenster_nicht(app, tmp_path):
    """Skripte, die das Fenster selbst bauen, sichern nie ins echte Ziel (Block 132)."""
    f = _fenster(tmp_path)
    f.automatisch_sichern = False
    f.close()
    assert not (tmp_path / "Z1").exists()
    assert Hauptfenster.automatisch_sichern is False


def test_schliessen_ohne_haken_sichert_nicht(app, tmp_path):
    f = _fenster(tmp_path, automatisch=False)
    f.close()
    assert not (tmp_path / "Z1").exists()


def test_optionen_anwenden_uebernimmt_sicherung(app, tmp_path):
    f = _fenster(tmp_path)
    f.optionen_abfrage = lambda o: replace(o, sicherung=replace(o.sicherung, anzahl=7, ziel2=tmp_path / "Z2"))
    assert f.optionen_oeffnen()
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))["sicherung"]
    assert gespeichert["anzahl"] == 7 and gespeichert["ziel2"] == str(tmp_path / "Z2")
    f.close()
    assert len(list((tmp_path / "Z2").glob("*.zip"))) == 1
