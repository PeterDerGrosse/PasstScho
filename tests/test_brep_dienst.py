# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 84: exaktes Modell (B-Rep) für STEP im Hintergrund, stille Kontrolle, Export aus dem Netz.

Die Tests mit echtem Hintergrundprozess schalten `brep_dienst.AKTIV` an (die Testumgebung schaltet ihn sonst ab).
"""

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from werkzeugkontur import ablage as ab
from werkzeugkontur import ablage_beobachter as abb
from werkzeugkontur import brep_dienst as bdienst
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import netzdatei as nd

from test_einsatz_gui import ansicht, app, fenster, ordner  # noqa: F401
from test_netzkern import _einfach


@pytest.fixture
def aktiv(monkeypatch):
    monkeypatch.setattr(bdienst, "AKTIV", True)


@pytest.fixture
def dienst(tmp_path):
    d = bdienst.BrepDienst(tmp_path / "brep")
    yield d
    d.beenden()


def _bis_gestartet(d: bdienst.BrepDienst, timeout_s: float = 60.0) -> bool:
    ende = time.perf_counter() + timeout_s
    while time.perf_counter() < ende:
        d.abholen()
        if d._laeuft is not None:
            return True
        time.sleep(0.01)
    return False


# Schlüssel und Datei

def test_stand_schluessel_folgt_der_geometrie():
    einsatz, bib = _einfach()
    s = bdienst.stand_schluessel(einsatz, bib)
    einsatz.name = "Anderer Name"
    assert bdienst.stand_schluessel(einsatz, bib) == s                   # Name zählt nicht
    einsatz.werkzeuge[0].x_mm += 0.5
    assert bdienst.stand_schluessel(einsatz, bib) != s
    einsatz.werkzeuge[0].x_mm -= 0.5
    bib["stab"].hoehe_mm = 9.0                                            # Eintrag zählt
    assert bdienst.stand_schluessel(einsatz, bib) != s


def test_step_traegt_den_stand_im_kopf(tmp_path):
    quelle = tmp_path / "roh.step"
    quelle.write_text("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('Open CASCADE Model'),'2;1');\nENDSEC;\n",
                      encoding="utf-8")
    ziel = bdienst.step_mit_stand(quelle, tmp_path / "Einsätze" / "Zange.step", "abc123")
    assert bdienst.schluessel_lesen(ziel) == "abc123"
    assert "FILE_DESCRIPTION(('Open CASCADE Model','Werkzeugkontur Stand abc123'),'2;1');" in ziel.read_text("utf-8")
    bdienst.step_mit_stand(ziel, ziel, "def456")                         # neuer Stand ersetzt den alten
    assert bdienst.schluessel_lesen(ziel) == "def456"
    assert bdienst.schluessel_lesen(tmp_path / "fehlt.step") is None


def test_hinweis_und_sperre_bei_abweichung():
    gut = bdienst.Ergebnis("s", step=None, volumen_brep=100.0, volumen_netz=100.2)
    assert gut.abweichung == pytest.approx(0.2 / 100.2) and gut.hinweis == ""
    schief = bdienst.Ergebnis("s", step=None, volumen_brep=100.0, volumen_netz=101.0)
    assert not schief.step_ok and "STEP gesperrt" in schief.hinweis and "0,99" in schief.hinweis.replace(".", ",")
    kaputt = bdienst.Ergebnis("s", fehler="BRep_API: command not done")
    assert not kaputt.step_ok and "ließ sich nicht bauen" in kaputt.hinweis


def test_beobachter_uebergeht_step_neben_der_json(tmp_path):
    (tmp_path / "Zange.json").write_text("{}", encoding="utf-8")
    vorher = abb.fingerabdruck(tmp_path)
    (tmp_path / "Zange.step").write_text("ISO-10303-21;", encoding="utf-8")
    (tmp_path / "Zange.step.neu").write_text("x", encoding="utf-8")
    assert abb.fingerabdruck(tmp_path) == vorher
    (tmp_path / "Neu.json").write_text("{}", encoding="utf-8")
    assert abb.fingerabdruck(tmp_path) != vorher


# Hintergrundprozess

def test_hintergrund_rechnet_step_und_vergleicht_volumen(aktiv, dienst):
    einsatz, bib = _einfach()
    assert dienst.anstossen(einsatz, bib)
    erg = dienst.warten(timeout_s=180)
    assert erg is not None and erg.fehler is None, erg
    assert erg.step.exists() and bdienst.schluessel_lesen(erg.step) == dienst.schluessel
    assert erg.abweichung < 0.005 and erg.step_ok and erg.hinweis == ""
    assert not dienst.anstossen(einsatz, bib)                            # gleicher Stand: nichts zu rechnen


def test_neue_generation_verwirft_die_alte(aktiv, dienst):
    einsatz, bib = _einfach()
    dienst.anstossen(einsatz, bib)
    alt = dienst.schluessel
    assert _bis_gestartet(dienst)
    einsatz.werkzeuge[0].x_mm += 2.0
    dienst.anstossen(einsatz, bib)
    neu = dienst.schluessel
    erg = dienst.warten(neu, timeout_s=180)
    assert erg is not None and erg.step_ok
    assert dienst.ergebnis(alt) is None and dienst.abgebrochen == 1     # überholt: abgebrochen, nicht gemerkt


def test_haengende_rechnung_startet_den_prozess_neu(aktiv, dienst):
    einsatz, bib = _einfach()
    dienst.anstossen(einsatz, bib)
    assert _bis_gestartet(dienst)
    dienst.frist_s = 0.0                                                 # die laufende gilt sofort als hängend
    einsatz.werkzeuge[0].x_mm += 2.0
    dienst.anstossen(einsatz, bib)
    dienst.abholen()
    assert dienst.neustarts == 1
    dienst.frist_s = bdienst.FRIST_S
    erg = dienst.warten(timeout_s=180)
    assert erg is not None and erg.step_ok


def test_ohne_hintergrund_rechnet_der_export_selbst(dienst):
    einsatz, bib = _einfach()
    assert not bdienst.AKTIV
    dienst.anstossen(einsatz, bib)
    assert dienst._prozess is None and dienst.rechnet
    erg = dienst.jetzt_rechnen(einsatz, bib)
    assert erg.step_ok and dienst.ergebnis(dienst.schluessel) is erg and not dienst.rechnet


# Designer

def _ziel(tmp_path):
    return tmp_path / "Export" / "klotz"            # Ordner und Basisname für den Export-Dialog (Block 116)


def test_stl_und_3mf_ohne_b_rep(ansicht, tmp_path, monkeypatch, export_wahl):
    """STL und 3MF kommen aus dem Netz; scheitert das exakte Modell, fehlt nur die STEP."""
    from werkzeugkontur import einsatz as ez
    a = ansicht
    a.hinzufuegen("klotz")

    def kein_brep(*_a, **_k):
        raise RuntimeError("B-Rep kaputt")
    monkeypatch.setattr(ez, "einsatz_koerper", kein_brep)
    export_wahl(_ziel(tmp_path))
    pfade = a.exportieren()
    assert [p.suffix for p in pfade] == [".stl", ".3mf", ".dxf", ".svg"]
    dreiecke, _n = nd.stl_lesen(pfade[0])
    assert len(dreiecke) > 1000
    assert "STEP gesperrt" in a.letzte_meldung and "B-Rep kaputt" in a.letzte_meldung
    assert a.label_hinweis.isVisibleTo(a.window()) and "STEP gesperrt" in a.label_hinweis.text()
    assert "STEP gesperrt" in a.knopf_export.toolTip()


def test_hinweis_bei_abweichung_sperrt_step(ansicht, tmp_path, export_wahl):
    a = ansicht
    a.hinzufuegen("klotz")
    schluessel = a.stand_schluessel()
    a.brep._merken(bdienst.Ergebnis(schluessel, step=tmp_path / "egal.step", volumen_brep=100.0, volumen_netz=103.0))
    a.brep.anstossen(*a._schnappschuss())
    a._hinweis_zeigen()
    assert "weichen im Volumen um 2,91 %".replace(",", ".") in a.label_hinweis.text().replace(",", ".")
    export_wahl(_ziel(tmp_path))
    pfade = a.exportieren()
    assert ".step" not in [p.suffix for p in pfade] and ".stl" in [p.suffix for p in pfade]
    assert "STEP gesperrt" in a.letzte_meldung


def test_export_wartet_auf_das_exakte_modell(aktiv, ansicht, tmp_path, export_wahl):
    a = ansicht
    a.hinzufuegen("klotz")
    gewartet = []

    def warten(schluessel):
        gewartet.append(a.brep.ergebnis(schluessel))                    # beim Aufruf noch nicht da
        return a.brep.warten(schluessel, timeout_s=180)
    a.step_warten = warten
    export_wahl(_ziel(tmp_path))
    pfade = a.exportieren()
    assert gewartet == [None]
    assert [p.suffix for p in pfade] == [".stl", ".step", ".3mf", ".dxf", ".svg"]
    assert bdienst.schluessel_lesen(pfade[1]) == a.stand_schluessel()


def test_gespeicherte_step_wird_beim_oeffnen_genutzt(ansicht, tmp_path, monkeypatch, export_wahl):
    a = ansicht
    a.hinzufuegen("klotz")
    a.name_abfrage = lambda _v: "Klotzeinsatz"
    export_wahl(_ziel(tmp_path))
    assert len(a.exportieren()) == 5                                     # rechnet das exakte Modell (ohne Hintergrund)
    pfad = a.speichern()
    step = ab.steppfad(pfad)
    assert step.exists() and bdienst.schluessel_lesen(step) == a.stand_schluessel()
    schluessel = a.stand_schluessel()
    # neu öffnen: kein Rechnen nötig, das B-Rep darf gar nicht gebaut werden
    from werkzeugkontur import einsatz as ez
    monkeypatch.setattr(ez, "einsatz_koerper", lambda *_a, **_k: pytest.fail("B-Rep neu gerechnet"))
    a.brep.ergebnisse.clear()
    assert a.neu(fragen=False)
    assert a.oeffnen(pfad)
    erg = a.brep.ergebnis(schluessel)
    assert erg is not None and erg.step_ok
    export_wahl(tmp_path / "Zweiter" / "klotz")
    pfade = a.exportieren()
    assert [p.suffix for p in pfade] == [".stl", ".step", ".3mf", ".dxf", ".svg"]
    # geändert und gespeichert: die alte STEP passt nicht mehr und verschwindet
    a.verschieben([a.einsatz.werkzeuge[0].id], 3.0, 0.0)
    a.speichern()
    assert not step.exists()


def test_vorschau_folgt_beim_ziehen_wenn_schnell(ansicht):
    a = ansicht
    a.window().show()
    s = a.vorschau.steuerung
    a.hinzufuegen("klotz")
    assert s.warten(120)
    id = a.einsatz.werkzeuge[0].id
    vorher = s._generation
    s.ergebnis.dauer_s = 0.01                                            # schnell gerechnet
    a._live_anstossen(("lage", (id,), 4.0, 0.0))
    a._live_pruefen()
    assert s._generation > vorher
    assert s._auftrag[0].platzierung(id).x_mm == pytest.approx(a.einsatz.platzierung(id).x_mm + 4.0)
    assert a.einsatz.platzierung(id).x_mm != s._auftrag[0].platzierung(id).x_mm   # der Einsatz bleibt
    a._live_ende()                                                       # losgelassen ohne Änderung
    assert s._auftrag[0].platzierung(id).x_mm == pytest.approx(a.einsatz.platzierung(id).x_mm)
    assert s.warten(60)
    s.ergebnis.dauer_s = 1.0                                             # langsam: beim Ziehen nicht mitrechnen
    vorher = s._generation
    a._live_anstossen(("lage", (id,), 6.0, 0.0))
    a._live_pruefen()
    assert s._generation == vorher
