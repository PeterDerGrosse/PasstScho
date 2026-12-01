# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 130: Filterknopf mit Klappfeld (Lastenheft der Suite S98)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QListWidget

from fensterpruefung import tooltip_zu_lang, tooltips_sammeln
from werkzeugkontur import filter as fl
from werkzeugkontur.gui_filter import FilterKnopf


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _signale(knopf) -> list:
    liste = []
    knopf.geaendert.connect(lambda: liste.append(1))
    return liste


def test_zahl_der_aktiven_filter_im_knopf(app):
    k = FilterKnopf(fl.WERKZEUG)
    signale = _signale(k)
    assert k.text() == "Filter" and k.anzahl_aktiv() == 0
    k.werte_setzen(kategorien=[("Zangen", "Zangen")], hersteller=["Wera"], tags=["neu", "Rollwagen"])
    k.setzen(kategorie="Zangen", tags=["Rollwagen"])
    assert k.text() == "Filter (2)" and len(signale) == 1
    k.setzen(laenge=(100, None))
    assert k.text() == "Filter (3)" and k.feld.felder["laenge"][0].value() == 100
    assert k.feld.felder["kategorie"].currentData() == "Zangen"
    tags = k.feld.felder["tags"]
    assert [tags.item(i).checkState() == Qt.Checked for i in range(tags.count())] == [False, True]


def test_felder_aendern_den_zustand_sofort(app):
    k = FilterKnopf(fl.WERKZEUG)
    k.werte_setzen(kategorien=[("Zangen", "Zangen"), ("Ohne Kategorie", "Ohne Kategorie")], hersteller=["Wera"],
                   tags=["neu", "Rollwagen"])
    signale = _signale(k)
    k.feld.felder["hersteller"].setCurrentIndex(1)
    assert k.zustand.hersteller == "Wera" and len(signale) == 1
    k.feld.felder["tags"].item(0).setCheckState(Qt.Checked)
    assert k.zustand.tags == ["neu"]
    k.feld.felder["nur_unbenutzt"].setChecked(True)
    k.feld.felder["breite"][1].setValue(30)
    assert k.zustand.nur_unbenutzt and k.zustand.breite == (None, 30)
    k.feld.felder["breite"][1].setValue(0)                 # kleinster Wert „–“: offen
    assert k.zustand.breite == fl.OFFEN
    assert k.anzahl_aktiv() == 3 and len(signale) == 5


def test_zuruecksetzen(app):
    k = FilterKnopf(fl.EINSATZ)
    k.werte_setzen(tags=["Elektro"])
    k.setzen(tags=["Elektro"], faecher=True, groesse=(2, 3))
    signale = _signale(k)
    assert k.feld.knopf_zuruecksetzen.isEnabled()
    k.feld.knopf_zuruecksetzen.click()
    assert k.zustand == fl.Filterzustand(fl.EINSATZ) and k.text() == "Filter" and len(signale) == 1
    assert k.feld.felder["faecher"].currentData() is None and not k.feld.knopf_zuruecksetzen.isEnabled()
    assert not k.zuruecksetzen() and len(signale) == 1     # nichts aktiv: kein Signal


def test_werte_aus_daten_und_weggefallene_fallen_heraus(app):
    k = FilterKnopf(fl.SCHUBLADE)
    k.werte_setzen(tags=["Rollwagen", "Feucht"], schraenke=[(("werkstatt", 2), "Werkstatt › Schrank 2")])
    schrank = k.feld.felder["schrank"]
    assert [schrank.itemText(i) for i in range(schrank.count())] == ["Alle", "Werkstatt › Schrank 2"]
    k.setzen(tags=["Rollwagen", "Feucht"], schrank=("werkstatt", 2))
    assert k.anzahl_aktiv() == 2
    assert k.werte_setzen(tags=["feucht"], schraenke=[])  # Rollwagen und der Schrank sind weg
    assert k.zustand.tags == ["Feucht"] and k.zustand.schrank is None and k.text() == "Filter (1)"
    assert not k.werte_setzen(tags=["Feucht"], schraenke=[])
    k.werte_setzen(tags=[])
    assert not k.feld.felder["tags"].isVisibleTo(k.feld) and k.feld.label_keine_tags.isVisibleTo(k.feld)


def test_felder_je_art(app):
    w = FilterKnopf(fl.WERKZEUG).feld.felder
    assert list(w) == list(fl.KRITERIEN[fl.WERKZEUG])
    assert isinstance(w["kategorie"], QComboBox) and isinstance(w["tags"], QListWidget)
    assert isinstance(w["hoehe_fehlt"], QCheckBox) and isinstance(w["laenge"], tuple)
    e = FilterKnopf(fl.EINSATZ).feld.felder
    assert list(e) == list(fl.KRITERIEN[fl.EINSATZ]) and isinstance(e["faecher"], QComboBox)
    assert e["nur_unbenutzt"].text() == "Nur unbenutzte (in keiner Schublade)"
    assert list(FilterKnopf(fl.SCHUBLADE).feld.felder) == ["tags", "schrank"]


def test_klappfeld_oeffnet_unter_dem_knopf_und_tooltips_kurz(app):
    k = FilterKnopf(fl.WERKZEUG)
    k.werte_setzen(kategorien=[("Zangen", "Zangen")], hersteller=["Wera"], tags=["neu"])
    k.ergebnis_setzen("3 von 12 Werkzeuge")
    k.show()
    k.click()
    app.processEvents()
    assert k.feld.isVisible() and k.ergebnis() == "3 von 12 Werkzeuge"
    assert k.feld.label_ergebnis.text() == "3 von 12 Werkzeuge"
    k.feld.hide()
    k.click()                                              # gerade geschlossen: der Klick öffnet nicht gleich
    assert not k.feld.isVisible()
    for art in (fl.WERKZEUG, fl.EINSATZ, fl.SCHUBLADE):
        kn = FilterKnopf(art)
        lang = [(kennung, t) for kennung, t in tooltips_sammeln(kn) if tooltip_zu_lang(t)]
        assert lang == []
    k.hide()


def test_setzen_unbekanntes_kriterium(app):
    with pytest.raises(AttributeError):
        FilterKnopf(fl.WERKZEUG).setzen(farbe="rot")
