# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 123, Stufe 2: Sprachwahl in Optionen › Darstellung. Gespeichert in den Einstellungen (`sprache`), Hinweis auf
den Neustart nur, wenn die neue Wahl eine andere Sprache ergibt."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import optionen as op
from werkzeugkontur import pipeline, sprache


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ohne_umgebung(monkeypatch):
    """Wie im Programm: ohne PASSTSCHO_SPRACHE, Windows auf Deutsch, alle Sprachen wählbar."""
    monkeypatch.delenv(sprache.UMGEBUNG)
    monkeypatch.setattr(sprache, "verfuegbar", lambda code: code in sprache.SPRACHEN)
    monkeypatch.setattr(sprache, "windows_sprache", lambda: "de")
    yield
    sprache.setzen("de")


def test_laden_und_schreiben(tmp_path, ohne_umgebung):
    o, _ = op.laden({"sprache": "fr"}, tmp_path)
    assert o.sprache == "fr"
    assert op.laden({}, tmp_path)[0].sprache == ""
    extra = {"sprache": "fr"}
    op.schreiben(o.__class__(tmp_path), extra)                   # „Wie Windows“: Schlüssel fällt weg
    assert "sprache" not in extra
    op.schreiben(o, extra)
    assert extra["sprache"] == "fr"


def test_auswahl_im_dialog(app, tmp_path, ohne_umgebung):
    from werkzeugkontur.gui_optionen import OptionenDialog
    d = OptionenDialog(op.Optionen(tmp_path, sprache="es"))
    try:
        a = d.auswahl_sprache
        assert [a.itemData(i) for i in range(a.count())] == ["", "de", "en", "fr", "es", "zh"]
        assert a.itemText(0) == "Wie Windows" and a.itemText(4) == "Español" and a.currentData() == "es"
        a.setCurrentIndex(a.findData("zh"))
        assert d.ergebnis().sprache == "zh"
        a.setCurrentIndex(0)
        assert d.ergebnis().sprache == ""
    finally:
        d.close()


def test_gespeicherte_sprache_nicht_waehlbar_wird_wie_windows(app, tmp_path, monkeypatch):
    """Review Spur A: Ist die gespeicherte Sprache gerade nicht wählbar (leere Tabelle), zeigt der Dialog „Wie
    Windows“ und schreibt beim Übernehmen auch "" zurück statt still den alten Code."""
    from werkzeugkontur.gui_optionen import OptionenDialog
    monkeypatch.setattr(sprache, "verfuegbar", lambda code: code == "de")
    d = OptionenDialog(op.Optionen(tmp_path, sprache="en"))
    try:
        assert d.auswahl_sprache.findData("en") < 0 and d.auswahl_sprache.currentData() == ""
        assert d.ergebnis().sprache == ""
    finally:
        d.close()


def test_uebernehmen_speichert_und_meldet_neustart(app, tmp_path, monkeypatch, ohne_umgebung):
    from werkzeugkontur.gui import Hauptfenster
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_a: maske)
    datei = tmp_path / "einstellungen.json"
    f = Hauptfenster(einstellungsdatei=datei)
    try:
        assert sprache.aktiv() == "de" and f.optionen.sprache == ""
        hinweise = []
        f.hinweis_anzeigen = lambda titel, text: hinweise.append((titel, text))
        from dataclasses import replace
        assert f.optionen_anwenden(replace(f.optionen, sprache="en"))
        assert json.loads(datei.read_text(encoding="utf-8"))["sprache"] == "en"
        assert hinweise == [("Sprache", "Die neue Sprache gilt nach einem Neustart von PasstScho.")]
        assert sprache.aktiv() == "de"                                    # gilt erst nach dem Neustart
        # zurück auf „Wie Windows“ (Deutsch, wie gerade aktiv): kein Neustart nötig
        assert f.optionen_anwenden(replace(f.optionen, sprache=""))
        assert "sprache" not in json.loads(datei.read_text(encoding="utf-8")) and len(hinweise) == 1
        # Deutsch ausdrücklich: dieselbe Sprache, kein Hinweis; andere Optionen ändern meldet nichts
        assert f.optionen_anwenden(replace(f.optionen, sprache="de"))
        assert f.optionen_anwenden(replace(f.optionen, farbschicht_mm=0.6)) and len(hinweise) == 1
    finally:
        f.close()
        f.deleteLater()
