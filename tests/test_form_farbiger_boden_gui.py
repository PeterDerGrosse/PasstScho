# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 129 Spur B: Kästchen „Farbiger Boden“ in den Eigenschaften der Form (S27b): Einzel- und Mehrfachauswahl
mit Zwischenzustand, Sperre mit Grund, ein Rückgängig-Schritt je Änderung."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from werkzeugkontur import drucker as dr
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ansicht(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    f.farbboden_setzen(True, 0.6)                             # globaler Schalter wie im Seitenfeld
    assert a.einsatz.boden_farbig and a.drucker.zweifarbig
    yield a
    f.close()


def _raster(a, n=3) -> list[str]:
    a.einsatz.groesse_automatisch = False
    a.einsatz.breite = a.einsatz.tiefe = 3
    ids = a.raster_anlegen(em.FORM_SECHSKANT, 6.35, spalten=n, reihen=1)
    assert len(ids) == n
    return ids


def _formen(a, ids):
    return [em.form_suchen(a.einsatz, i)[0] for i in ids]


def _waehlen(a, ids):
    a.form_waehlen(ids[0])
    for i in ids[1:]:
        a.form_items[i].setSelected(True)
    assert set(a._formen_gewaehlt_ids()) == set(ids)


def test_kaestchen_einzeln_mit_rueckgaengig(ansicht):
    a = ansicht
    ids = _raster(a, 2)
    assert a.gruppe_aufloesen()                        # Raster ist seit Block 141 eine Gruppe: einzeln wählen
    a.form_waehlen(ids[0])
    k = a.schalter_form_farbig
    assert k.isEnabled() and k.checkState() == Qt.Unchecked and k.text() == "Farbiger Boden"
    assert len(k.toolTip()) <= 90
    k.click()
    assert [f.farbiger_boden for f in _formen(a, ids)] == [True, False]
    assert a.schalter_form_farbig.checkState() == Qt.Checked
    assert a.einsatz.nach_json()["formen"][0]["farbiger_boden"] is True
    assert a.rueckgaengig().name == "Farbiger Boden der Form"
    assert not _formen(a, ids)[0].farbiger_boden
    assert a.schalter_form_farbig.checkState() == Qt.Unchecked


def test_mehrfachauswahl_zwischenzustand_und_ein_schritt(ansicht):
    a = ansicht
    ids = _raster(a, 3)
    a.formen_farbig_setzen([ids[1]], True)
    _waehlen(a, ids)
    k = a.schalter_form_farbig
    assert k.checkState() == Qt.PartiallyChecked                       # gemischt
    k.click()                                                          # gemischt: alle an
    assert all(f.farbiger_boden for f in _formen(a, ids))
    assert a.schalter_form_farbig.checkState() == Qt.Checked
    assert set(a._formen_gewaehlt_ids()) == set(ids)                   # Auswahl bleibt
    a.schalter_form_farbig.click()                                     # alle an: alle aus
    assert not any(f.farbiger_boden for f in _formen(a, ids))
    a.rueckgaengig()                                                   # ein Schritt für alle drei
    assert all(f.farbiger_boden for f in _formen(a, ids))
    a.rueckgaengig()
    assert [f.farbiger_boden for f in _formen(a, ids)] == [False, True, False]


def test_gesperrt_mit_grund(ansicht):
    a = ansicht
    ids = _raster(a, 1)
    a.form_waehlen(ids[0])
    assert a.schalter_form_farbig.isEnabled()
    a.window().farbboden_setzen(False, 0.6)                            # Taschenboden global aus
    assert not a.einsatz.boden_farbig
    assert not a.schalter_form_farbig.isEnabled()
    assert "Farbiger Boden ist aus" in a.schalter_form_farbig.toolTip()
    a.window().farbboden_setzen(True, 0.6)
    assert a.schalter_form_farbig.isEnabled()
    a.drucker_setzen(dr.PRUSA_MK3S)                                     # einfarbiger Drucker
    assert not a.schalter_form_farbig.isEnabled()
    assert "einfarbig" in a.schalter_form_farbig.toolTip()


def test_sockel_gesperrt(ansicht):
    a = ansicht
    a.einsatz.groesse_automatisch = False
    a.einsatz.breite = a.einsatz.tiefe = 3
    form, _ = em.form_anlegen(a.einsatz, a._eintraege(), em.FORM_KREIS, (0.0, 0.0), 8.0)
    form.erhoehend = True                                              # nur im Modell: Sockel ohne Werkzeug
    a._anzeigen()
    a.form_waehlen(form.id)
    assert not a.schalter_form_farbig.isEnabled() and "Sockel" in a.schalter_form_farbig.toolTip()


def test_ohne_form_gesperrt(ansicht):
    a = ansicht
    a.form_waehlen(None)
    assert not a.schalter_form_farbig.isEnabled()


def test_mehrfachauswahl_ueberspringt_sockel(ansicht):
    a = ansicht
    ids = _raster(a, 3)
    em.form_suchen(a.einsatz, ids[2])[0].erhoehend = True             # nur im Modell: ein Sockel in der Auswahl
    a._anzeigen()
    _waehlen(a, ids)
    k = a.schalter_form_farbig
    assert k.isEnabled() and k.checkState() == Qt.Unchecked            # der Sockel zählt nicht mit
    k.click()
    assert [f.farbiger_boden for f in _formen(a, ids)] == [True, True, False]
    assert a.schalter_form_farbig.checkState() == Qt.Checked


def test_raster_dialog_mit_kaestchen_und_alle_formen_gewaehlt(ansicht):
    from werkzeugkontur.gui_einsatz import RasterDialog
    a = ansicht
    gesehen = []

    def abfrage(werte):
        gesehen.append(dict(werte))
        return dict(werte, spalten=4, reihen=2, farbiger_boden=True)
    a.raster_abfrage = abfrage
    ids = a.raster_dialog()
    assert gesehen[0]["farbig_sperre"] is None
    assert len(ids) == 8 and all(f.farbiger_boden for f in _formen(a, ids))
    assert set(a._formen_gewaehlt_ids()) == set(ids)                   # alle Formen des Rasters gewählt
    assert a.schalter_form_farbig.checkState() == Qt.Checked
    assert a.rueckgaengig().name.startswith("Raster")                  # ein Schritt
    d = RasterDialog(None, {"art": em.FORM_SECHSKANT, "breite_mm": 6.35, "farbiger_boden": True})
    assert d.schalter_farbig.isEnabled() and d.werte()["farbiger_boden"] is True
    assert len(d.schalter_farbig.toolTip()) <= 90
    a.window().farbboden_setzen(False, 0.6)                            # Taschenboden aus: im Dialog gesperrt
    a.raster_abfrage = lambda w: gesehen.append(dict(w)) or None
    a.raster_dialog()
    grund = gesehen[-1]["farbig_sperre"]
    assert grund and "Farbiger Boden ist aus" in grund
    d = RasterDialog(None, {"art": em.FORM_SECHSKANT, "breite_mm": 6.35, "farbiger_boden": True,
                            "farbig_sperre": grund})
    assert not d.schalter_farbig.isEnabled() and d.schalter_farbig.toolTip() == grund
    assert d.werte()["farbiger_boden"] is False
