# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 102: kleinere Punkte aus Stufe 2. Rückfrage beim Schließen mit ungespeichertem Einsatz, rote Taschen in der
3D-Vorschau, Bin direkt als Netz (neue Bin-Größe schnell in der Vorschau)."""

import logging
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m3
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_vorschau3d import NetzAnsicht
from werkzeugkontur.netz3d import ROT, Netz


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    return bib.ordner


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner.parent)
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    yield f
    a.schliessen_frage = lambda _titel, _text: "verwerfen"
    f.close()


# a) Rückfrage beim Schließen

def test_schliessen_ohne_aenderung_fragt_nicht(fenster):
    a = fenster.einsatz_ansicht
    a.schliessen_frage = lambda *_: pytest.fail("Rückfrage unerwartet")
    fenster.show()
    assert fenster.close()


def test_schliessen_abbrechen_und_verwerfen(fenster):
    a = fenster.einsatz_ansicht
    a.hinzufuegen("klotz")
    assert a.geaendert
    fragen = []
    a.schliessen_frage = lambda titel, text: fragen.append((titel, text)) or "abbrechen"
    fenster.show()
    assert not fenster.close() and fenster.isVisible()
    assert fragen[0][0] == "Einsatz nicht gespeichert" and "Speichern?" in fragen[0][1]
    a.schliessen_frage = lambda *_: "verwerfen"
    assert fenster.close()
    assert not list(a.einsatzordner().glob("*.json"))


def test_schliessen_speichern(fenster):
    a = fenster.einsatz_ansicht
    a.hinzufuegen("klotz")
    a.schliessen_frage = lambda *_: "speichern"
    a.name_abfrage = lambda _v: None                        # Namensfrage abgebrochen: Fenster bleibt
    fenster.show()
    assert not fenster.close() and fenster.isVisible()
    a.name_abfrage = lambda _v: "Klötze"
    assert fenster.close()
    assert (a.einsatzordner() / "Klötze.json").exists()


def test_schliessen_erst_alle_antworten_dann_handeln(fenster):
    """Block 102b: Planer „Verwerfen“, Einsatz „Abbrechen“: der Planer behält seine Änderungen."""
    a = fenster.einsatz_ansicht
    sa = fenster.schublade_ansicht
    getan = []
    sa.verlassen_antwort = lambda: "verwerfen"
    sa.verlassen_ausfuehren = lambda antwort: getan.append(antwort) or True
    a.hinzufuegen("klotz")
    a.schliessen_frage = lambda *_: "abbrechen"
    fenster.show()
    assert not fenster.close() and fenster.isVisible()
    assert getan == []                                      # noch nichts verworfen
    a.schliessen_frage = lambda *_: "verwerfen"
    assert fenster.close()
    assert getan == ["verwerfen"]


def test_schliessen_echter_planer_behaelt_aenderungen(fenster):
    from werkzeugkontur.gui import REITER_SCHUBLADEN
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    k = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(k, 400, 300, 80)
    assert fenster.schublade_planen(k)
    sa = fenster.schublade_ansicht
    sa.innenmass_setzen(410, 300, 80)
    assert sa.geaendert
    sa.frage = lambda *_: "verwerfen"
    a = fenster.einsatz_ansicht                             # Einsatz geändert, ohne den Planer zu verlassen
    a.hinzufuegen("klotz")
    assert sa.geaendert and a.geaendert
    a.schliessen_frage = lambda *_: "abbrechen"
    fenster.show()
    assert not fenster.close() and fenster.isVisible()
    assert sa.geaendert                                     # Planer-Änderung nicht verworfen
    a.schliessen_frage = lambda *_: "verwerfen"
    assert fenster.close()


def test_schliessen_planer_abbrechen_fragt_einsatz_nicht(fenster):
    a = fenster.einsatz_ansicht
    sa = fenster.schublade_ansicht
    sa.verlassen_antwort = lambda: "abbrechen"
    sa.verlassen_ausfuehren = lambda antwort: pytest.fail("nichts ausführen")
    a.hinzufuegen("klotz")
    a.schliessen_frage = lambda *_: pytest.fail("Einsatz nicht fragen")
    fenster.show()
    assert not fenster.close() and fenster.isVisible()
    sa.verlassen_antwort = lambda: "ok"
    sa.verlassen_ausfuehren = lambda antwort: True


@pytest.mark.parametrize("was", ["json", "vorschau", "step"])
def test_schliessen_speichern_mit_fehler_bleibt_offen(fenster, monkeypatch, was):
    """Block 102b: jede Ausnahme beim Speichern im Schließen gibt eine Meldung, das Fenster bleibt offen."""
    from werkzeugkontur import gui_einsatz
    a = fenster.einsatz_ansicht
    a.hinzufuegen("klotz")
    a.schliessen_frage = lambda *_: "speichern"
    a.name_abfrage = lambda _v: "Klötze"
    hinweise = []
    a.fehler_hinweis = lambda titel, text: hinweise.append((titel, text))

    def kaputt(*_args, **_kw):
        raise RuntimeError("kaputt")
    ziel = {"json": (gui_einsatz.em, "speichern"), "vorschau": (gui_einsatz, "vorschau_schreiben"),
            "step": (a, "_step_beim_speichern")}[was]
    monkeypatch.setattr(*ziel, kaputt)
    beendet = []
    echt_beenden = a.beenden
    a.beenden = lambda: beendet.append(True) or echt_beenden()
    fenster.show()
    assert not fenster.close() and fenster.isVisible()
    assert not beendet
    if was == "json":
        assert a.geaendert and not (a.einsatzordner() / "Klötze.json").exists()
        assert a.letzte_meldung.startswith("Speichern fehlgeschlagen")
        assert hinweise and hinweise[0][0] == "Speichern fehlgeschlagen" and "kaputt" in hinweise[0][1]
        a.schliessen_frage = lambda *_: "verwerfen"
    else:
        assert hinweise and "kaputt" in hinweise[0][1]
        assert (a.einsatzordner() / "Klötze.json").exists() and not a.geaendert
    assert fenster.close()                                  # zweiter Versuch schließt, der Rest läuft
    assert beendet


# b) Rote Taschen in 3D

def _bin_netz(oben: float = 21.0) -> Netz:
    """Bin 1 × 1 ohne Fuß mit einer Tasche 20 × 10 × 6 in der Mitte, als Netz aus Manifold."""
    koerper = m3.Manifold.cube((40.0, 40.0, oben), True).translate((0, 0, oben / 2))
    tasche = m3.Manifold.cube((20.0, 10.0, 6.01), True).translate((0, 0, oben - 3.0 + 0.005))
    netz = (koerper - tasche).to_mesh()
    return Netz(np.asarray(netz.vert_properties)[:, :3], np.asarray(netz.tri_verts))


def test_netz_in_bereichen():
    netz = _bin_netz()
    umriss = np.array([[-10.0, -5.0], [10.0, -5.0], [10.0, 5.0], [-10.0, 5.0]])
    rot = netz.in_bereichen([(umriss, 0.5, 21.0 - 6.5, 21.0 - 0.01)])
    mitte = netz.ecken[netz.dreiecke].mean(axis=1)
    assert rot.any()
    assert np.all(mitte[rot, 2] < 21.0) and np.all(mitte[rot, 2] > 14.0)       # Wände und Boden der Tasche
    assert not rot[mitte[:, 2] < 1e-6].any()                                    # Unterseite bleibt
    assert np.all(np.abs(mitte[rot, 0]) <= 10.6) and np.all(np.abs(mitte[rot, 1]) <= 5.6)
    assert not netz.in_bereichen([]).any()


def test_netzansicht_faerbt_und_behaelt_rot(app):
    v = NetzAnsicht()
    umriss = np.array([[-10.0, -5.0], [10.0, -5.0], [10.0, 5.0], [-10.0, 5.0]])
    v.rot_setzen([(umriss, 0.5, 14.5, 20.99)])                 # vor dem Netz gesetzt
    v.netz_setzen(_bin_netz(), "1 × 1", 21.0)
    stufe = v._daten[:, 6]
    assert np.any(stufe == ROT)
    assert v._hochladen
    v.netz_setzen(_bin_netz(), "1 × 1", 21.0)                   # neues Netz: bleibt rot
    assert np.any(v._daten[:, 6] == ROT)
    v.rot_setzen([])
    assert not np.any(v._daten[:, 6] == ROT)
    assert np.any(v._daten[:, 6] > 0)                           # Böden nach Tiefe gefärbt wie vorher


def test_rote_tasche_im_designer_auch_in_3d(fenster):
    from werkzeugkontur.gui_vorschau3d import _im_prozess
    a = fenster.einsatz_ansicht
    fenster.resize(1600, 900)
    fenster.show()
    s = a.vorschau.steuerung
    s.rechnen = _im_prozess                                       # im Testprozess, ohne Start des Rechenprozesses
    a.schalter_groesse.setChecked(False)                          # 1 × 1: der Stab (100 mm) ragt hinaus
    id = a.hinzufuegen("stab")
    assert id in a.rote_ids()
    assert len(a.vorschau.ansicht.rote_bereiche) == 1
    assert s.warten(120) and s.fehler is None
    v = a.vorschau.ansicht
    rot = v._daten[:, 6] == ROT
    assert rot.any()
    z = v._daten[:, 2]
    assert not np.any(rot & (z < gm.FUSS_HOEHE_MM))               # Füße bleiben grau
    a.feld_breite.setValue(3)                                     # passt: nicht mehr rot
    assert not a.rote_ids() and a.vorschau.ansicht.rote_bereiche == []
    assert s.warten(60)
    assert not np.any(a.vorschau.ansicht._daten[:, 6] == ROT)


# c) Bin direkt als Netz

_MS = gm.Loecher(magnete=True, schrauben=True)
SCHALEN = [gm.Schale(1, 1, 3), gm.Schale(2, 1, 3, lippe=False),
           gm.Schale(3, 2, 4, loecher=gm.Loecher(magnete=True)),
           gm.Schale(2, 2, 6, loecher=_MS),
           gm.Schale(3, 2, 3, loecher=gm.Loecher(schrauben=True, muster=gm.Lochmuster.ECKEN)),
           gm.Schale(1, 1, 3, loecher=_MS),
           gm.Schale(2, 3, 4, loecher=_MS),
           gm.Schale(2, 3, 4, loecher=gm.Loecher(magnete=True, schrauben=True, muster=gm.Lochmuster.ECKEN)),
           gm.Schale(2, 3, 4, lippe=False, loecher=_MS)]
SCHALEN_IDS = ["1x1", "ohne_lippe", "magnete", "magnete_schrauben", "ecken", "1x1_magnete_schrauben",
               "2x3_magnete_schrauben", "2x3_ecken", "2x3_ohne_lippe"]


def _null_dreiecke(m) -> int:
    netz = m.to_mesh()
    e = np.asarray(netz.vert_properties)[:, :3].astype(float)
    d = np.asarray(netz.tri_verts)
    flaeche = 0.5 * np.linalg.norm(np.cross(e[d[:, 1]] - e[d[:, 0]], e[d[:, 2]] - e[d[:, 0]]), axis=1)
    return int(np.count_nonzero(flaeche < 1e-9))


@pytest.mark.parametrize("schale", SCHALEN, ids=SCHALEN_IDS)
def test_netz_bin_wie_brep(schale):
    netz = nk.bin_netz(schale)
    assert netz.status() == m3.Error.NoError and len(netz.decompose()) == 1 and netz.genus() == 0
    assert _null_dreiecke(netz) == 0                                  # Fuß und Block an den Außenecken verschweißt
    with g.GEOMETRIE_SPERRE:
        e, d = nk.brep_netz(g.bin_koerper(schale))
    brep = nk.manifold_aus_netz(e, d)
    abweichung = (netz - brep).volume() + (brep - netz).volume()      # symmetrische Differenz
    # absolut: ein fehlendes Schraubenloch (Ø 3 × 6 mm) sind 42 mm³, die Sehnen der Bögen je Zelle etwa 2 mm³
    assert abweichung < 6.0 + 2.0 * schale.breite * schale.tiefe, abweichung
    assert netz.bounding_box() == pytest.approx(brep.bounding_box(), abs=0.02)


def test_bin_netz_ohne_null_dreiecke_im_einsatz():
    m, _ = nk._bin(gm.Schale(2, 1, 3, lippe=False))
    assert _null_dreiecke(m) == 0


def test_netz_bin_rueckfall_protokolliert(monkeypatch, caplog):
    def kaputt(schale):
        raise RuntimeError("kaputt")
    echt = nk.bin_netz
    monkeypatch.setattr(nk.log, "propagate", True)                    # Protokoll der App leitet sonst nicht weiter
    monkeypatch.setattr(nk, "bin_netz", kaputt)
    nk.zwischenspeicher_leeren()
    with caplog.at_level(logging.DEBUG, logger="werkzeugkontur"):
        nk._bin(gm.Schale(1, 1, 3))
    assert any(r.levelno == logging.WARNING and "kaputt" in r.getMessage() for r in caplog.records)
    caplog.clear()
    monkeypatch.setattr(nk, "bin_netz", echt)
    with caplog.at_level(logging.DEBUG, logger="werkzeugkontur"):
        nk._bin(gm.Schale(2, 1, 3, ueberstand=(0.0, 10.0, 0.0, 0.0)))  # Überstand: erwartet, nur debug
    assert not any(r.levelno >= logging.WARNING for r in caplog.records)
    assert any(r.levelno == logging.DEBUG and "Überstand" in r.getMessage() for r in caplog.records)
    nk.zwischenspeicher_leeren()


def test_netz_bin_ohne_ueberstand_und_schnell():
    with pytest.raises(ValueError):
        nk.bin_netz(gm.Schale(2, 1, 3, ueberstand=(0.0, 10.0, 0.0, 0.0)))
    nk.zwischenspeicher_leeren()
    g.zwischenspeicher_leeren()
    nk.bin_netz(gm.Schale(1, 1, 3))                                   # Fuß einmal bauen
    t = time.perf_counter()
    m, oberkante = nk._bin(gm.Schale(7, 5, 4, loecher=gm.Loecher(magnete=True)))
    assert time.perf_counter() - t < 0.5                              # B-Rep: etwa 1,5 s
    assert g.ZWISCHENSPEICHER_STATISTIK["gebaut"] == 0                # build123d nicht gebraucht
    assert oberkante.area() > 0 and nk.statistik["bin_neu"] == 1
    # mit Überstand weiter über das B-Rep
    nk._bin(gm.Schale(2, 1, 3, ueberstand=(0.0, 10.0, 0.0, 0.0)))
    assert g.ZWISCHENSPEICHER_STATISTIK["gebaut"] == 1
