# SPDX-License-Identifier: GPL-3.0-or-later
"""Optionen-Dialog, Hauptordner und Einsätze im festen Ordner (Block 50: S66, S67, S73, S35)."""

import json
import os
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import ablage as ab
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import optionen as op
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_optionen import OptionenDialog


def _rechteck(b: float, h: float) -> Kontur:
    p = [(0.0, 0.0), (b, 0.0), (b, h), (0.0, h)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _einsatz_datei(pfad: Path, name: str, kennung: str | None, **mehr) -> Path:
    daten = em.Einsatz(name=name).nach_json()
    daten.update(mehr)
    if kennung is None:
        daten.pop("kennung")
    else:
        daten["kennung"] = kennung
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    return pfad


# Hauptordner und Übernahme des alten Bibliotheksordners (S66)

def test_hauptordner_standard_und_gesetzt(tmp_path):
    extra = {}
    assert ab.hauptordner_aus_einstellungen(extra, tmp_path) == (tmp_path / "Werkzeugkontur", None)
    assert extra["hauptordner"] == str(tmp_path / "Werkzeugkontur")
    extra = {"hauptordner": str(tmp_path / "Woanders")}
    assert ab.hauptordner_aus_einstellungen(extra, tmp_path) == (tmp_path / "Woanders", None)
    a = ab.Ablage(tmp_path / "H")
    assert (a.bibliothek, a.einsaetze, a.schubladen) == (tmp_path / "H" / "Bibliothek", tmp_path / "H" / "Einsätze",
                                                         tmp_path / "H" / "Schubladen")
    assert not (tmp_path / "H").exists()                           # Auflösen legt nichts an


def test_uebernahme_alter_bibliotheksordner(tmp_path):
    extra = {"bibliothek_ordner": str(tmp_path / "NAS" / "bibliothek")}   # Groß und klein egal (Windows)
    assert ab.hauptordner_aus_einstellungen(extra, tmp_path) == (tmp_path / "NAS", None)
    assert extra == {"hauptordner": str(tmp_path / "NAS")}         # alter Schlüssel weg: läuft nur einmal
    extra = {"bibliothek_ordner": str(tmp_path / "Werkzeuge")}
    haupt, hinweis = ab.hauptordner_aus_einstellungen(extra, tmp_path)
    assert haupt == tmp_path / "Werkzeugkontur" and "Werkzeuge" in hinweis and "Bibliothek" in hinweis
    assert "bibliothek_ordner" not in extra
    extra = {"bibliothek_ordner": str(tmp_path / "Bibliothek"), "hauptordner": str(tmp_path / "Neu")}
    assert ab.hauptordner_aus_einstellungen(extra, tmp_path) == (tmp_path / "Neu", None)


def test_optionen_laden_und_schreiben(tmp_path):
    o, hinweis = op.laden({}, tmp_path)
    assert hinweis is None and o.druckbett is em.H2D_EINE_DUESE and o.ablage.bibliothek.parent == o.hauptordner
    extra = {}
    op.schreiben(o.mit_druckbett(em.H2D_ZWEI_DUESEN), extra)
    assert extra["druckbett"] == {"breite_mm": 300.0, "tiefe_mm": 320.0}           # alter Schlüssel weiter da
    assert extra["drucker_standard"] == em.H2D_ZWEI_DUESEN.name
    assert op.laden(extra, tmp_path)[0].druckbett is em.H2D_ZWEI_DUESEN
    eigen = op.druckbett(250, 200)
    assert eigen.name == op.EIGENES_DRUCKBETT and (eigen.breite_mm, eigen.tiefe_mm) == (250.0, 200.0)
    assert op.laden({"druckbett": {"breite_mm": "x"}}, tmp_path)[0].druckbett is em.H2D_EINE_DUESE


# Einsätze, erkannt an der Kennung (S67)

def test_einlesen_doppelte_kennung_juengere_bekommt_neue(tmp_path):
    ordner = tmp_path / "Einsätze"
    alt = _einsatz_datei(ordner / "b_alt.json", "Alt", "gleich01", bemerkung="bleibt")
    jung = _einsatz_datei(ordner / "a_jung.json", "Jung", "gleich01", bemerkung="bleibt auch")
    os.utime(alt, (1_700_000_000, 1_700_000_000))
    os.utime(jung, (1_700_000_100, 1_700_000_100))
    verz = ab.einlesen(ordner)
    assert len(verz.dateien) == 2 and len(verz.kennungen()) == 2
    assert verz.finden("gleich01").pfad == alt
    assert len(verz.hinweise) == 1 and "a_jung.json" in verz.hinweise[0] and "b_alt.json" in verz.hinweise[0]
    neu = json.loads(jung.read_text(encoding="utf-8"))
    assert neu["kennung"] != "gleich01" and neu["bemerkung"] == "bleibt auch"     # unbekannte Felder bleiben
    assert ab.einlesen(ordner).hinweise == []                       # zweites Einlesen: nichts mehr zu tun


def test_einlesen_gleiche_zeit_ohne_kennung_und_kaputte(tmp_path):
    ordner = tmp_path / "Einsätze"
    a = _einsatz_datei(ordner / "a.json", "A", "gleich01")
    b = _einsatz_datei(ordner / "b.json", "B", "gleich01")
    for p in (a, b):
        os.utime(p, (1_700_000_000, 1_700_000_000))
    ohne = _einsatz_datei(ordner / "ohne.json", "Ohne", None)
    (ordner / "kaputt.json").write_text("{kein json", encoding="utf-8")
    (ordner / "liste.json").write_text("[1, 2]", encoding="utf-8")
    _einsatz_datei(ordner / "zukunft.json", "Zukunft", "zukunft1", format=em.FORMAT + 1)
    (ordner / "Fach.stl").write_text("solid", encoding="utf-8")      # nur JSON zählt
    verz = ab.einsaetze(ab.Ablage(tmp_path))
    assert [d.name for d in verz.dateien] == ["A", "B", "Ohne"]
    assert verz.finden("gleich01").pfad == a                        # Gleichstand: der Dateiname entscheidet
    assert json.loads(ohne.read_text(encoding="utf-8"))["kennung"]  # ohne Kennung: still eine vergeben
    texte = " ".join(verz.hinweise)
    assert "kaputt.json" in texte and "liste.json" in texte and "neuer" in texte and "b.json" in texte


def test_fehlender_ordner_ist_leer(tmp_path):
    verz = ab.einsaetze(ab.Ablage(tmp_path / "H"))
    assert verz.dateien == [] and verz.hinweise == [] and not (tmp_path / "H").exists()


def test_freier_pfad_und_dateiname(tmp_path):
    assert ab.freier_pfad(tmp_path / "fehlt", "Fach") == tmp_path / "fehlt" / "Fach.json"
    (tmp_path / "fach.json").write_text("{}", encoding="utf-8")
    (tmp_path / "Fach (2).json").write_text("{}", encoding="utf-8")
    assert ab.freier_pfad(tmp_path, "Fach") == tmp_path / "Fach (3).json"
    assert ab.dateiname('Fach: links/oben?') == "Fach_ links_oben_" and ab.dateiname("  ") == "Einsatz"


def test_importieren_kopiert_mit_neuer_kennung(tmp_path):
    a = ab.Ablage(tmp_path / "H")
    _einsatz_datei(a.einsaetze / "Fach.json", "Fach", "gleich01")
    quelle = _einsatz_datei(tmp_path / "aussen" / "Fach.json", "Fach von Max", "gleich01", bemerkung="x")
    ziel, hinweis = ab.einsatz_importieren(a, quelle)
    assert ziel == a.einsaetze / "Fach (2).json" and quelle.exists()
    daten = json.loads(ziel.read_text(encoding="utf-8"))
    assert daten["kennung"] != "gleich01" and daten["bemerkung"] == "x" and "gleich01" in hinweis
    andere = _einsatz_datei(tmp_path / "aussen" / "Anders.json", "Anders", "anders01")
    ziel, hinweis = ab.einsatz_importieren(a, andere)
    assert hinweis is None and json.loads(ziel.read_text(encoding="utf-8"))["kennung"] == "anders01"
    with pytest.raises(ValueError):
        ab.einsatz_importieren(a, _einsatz_datei(tmp_path / "z.json", "Z", "z", format=em.FORMAT + 1))


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    for name in ("Alt", "Neu"):
        bib = Bibliothek.oeffnen(tmp_path / name / "Bibliothek")
        bib.speichern(Eintrag(f"Stab {name}", _rechteck(100, 20), hoehe_mm=10.0, kennung=f"stab{name.lower()}"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Alt")
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    yield f
    f.close()


def test_dialog_aendert_ordner_und_druckbett(app, tmp_path):
    d = OptionenDialog(op.Optionen(tmp_path / "Alt"))
    assert d.liste_drucker.count() == 4 and d.liste_drucker.currentRow() == 0
    d.ordner_abfrage = lambda start: tmp_path / "Neu" if start == tmp_path / "Alt" else None
    assert d.ordner_waehlen() and d.label_hauptordner.text() == str(tmp_path / "Neu")
    assert d.drucker_als_standard(1)
    assert d.ergebnis().druckbett is em.H2D_ZWEI_DUESEN and "(Standard)" in d.liste_drucker.item(1).text()
    d.drucker_abfrage = lambda drucker, andere: drucker.mit_bett(300.0, 280.0)     # eigene Maße
    assert d.drucker_bearbeiten(1)
    assert (d.ergebnis().druckbett.breite_mm, d.ergebnis().druckbett.tiefe_mm) == (300.0, 280.0)
    assert d.ergebnis().hauptordner == tmp_path / "Neu"
    d.close()


def test_zahnrad_wechselt_hauptordner_und_druckbett_und_speichert(fenster, tmp_path):
    f = fenster
    assert not f.knopf_optionen.isHidden()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.name_abfrage = lambda v: v
    a.hinzufuegen("stabalt")
    a.speichern()
    assert a.ordner == tmp_path / "Alt" / "Bibliothek" and (tmp_path / "Alt" / "Einsätze" / "Einsatz.json").exists()
    f.bereich_setzen(BEREICH_BIBLIOTHEK)
    assert list(f.bibliothek_ansicht.bib.eintraege) == ["stabalt"]
    eigen = op.druckbett(250, 250)
    f.optionen_abfrage = lambda o: replace(o.mit_druckbett(eigen), hauptordner=tmp_path / "Neu")
    assert f.optionen_oeffnen()
    # alles neu geladen, nichts verschoben
    assert list(f.bibliothek_ansicht.bib.eintraege) == ["stabneu"]
    assert a.pfad is None and a.einsatz.werkzeuge == [] and a.einsatzordner() == tmp_path / "Neu" / "Einsätze"
    assert not (tmp_path / "Neu" / "Einsätze").exists() and (tmp_path / "Alt" / "Einsätze" / "Einsatz.json").exists()
    f.bereich_setzen(BEREICH_EINSATZ)
    assert list(a.bib.eintraege) == ["stabneu"] and (a.druckbett.breite_mm, a.druckbett.tiefe_mm) == (250, 250)
    gespeichert = json.loads((tmp_path / "einstellungen.json").read_text(encoding="utf-8"))
    assert gespeichert["hauptordner"] == str(tmp_path / "Neu")
    assert gespeichert["druckbett"] == {"breite_mm": 250.0, "tiefe_mm": 250.0}
    # ein neues Fenster startet mit beidem
    g = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    assert g.optionen.hauptordner == tmp_path / "Neu" and g.einsatz_ansicht.druckbett == a.druckbett
    g.close()


def test_ordnerwechsel_mit_ungespeichertem_einsatz_nur_nach_rueckfrage(fenster, tmp_path):
    f = fenster
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.hinzufuegen("stabalt")
    a.rueckfrage = lambda _titel, _text: False
    assert not f.hauptordner_setzen(tmp_path / "Neu")
    assert f.optionen.hauptordner == tmp_path / "Alt" and len(a.einsatz.werkzeuge) == 1
    # über den Dialog: das Druckbett gilt trotzdem, der Ordner bleibt
    f.optionen_abfrage = lambda o: replace(o.mit_druckbett(em.H2D_ZWEI_DUESEN), hauptordner=tmp_path / "Neu")
    f.optionen_oeffnen()
    assert f.optionen.hauptordner == tmp_path / "Alt" and a.druckbett is em.H2D_ZWEI_DUESEN
    a.rueckfrage = lambda _titel, _text: True
    assert f.hauptordner_setzen(tmp_path / "Neu") and a.einsatz.werkzeuge == [] and list(a.bib.eintraege) == ["stabneu"]


def test_start_uebernimmt_alten_bibliotheksordner(app, tmp_path):
    datei = tmp_path / "einstellungen.json"
    datei.write_text(json.dumps({"bibliothek_ordner": str(tmp_path / "NAS" / "Bibliothek")}), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=datei)
    assert f.optionen.hauptordner == tmp_path / "NAS" and f.ablage_hinweis is None
    gespeichert = json.loads(datei.read_text(encoding="utf-8"))     # sofort gespeichert
    assert "bibliothek_ordner" not in gespeichert and gespeichert["hauptordner"] == str(tmp_path / "NAS")
    f.close()
    datei.write_text(json.dumps({"bibliothek_ordner": str(tmp_path / "Werkzeuge")}), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=datei)
    gezeigt = []
    f.hinweis_anzeigen = lambda titel, text: gezeigt.append(text)
    app.processEvents()                                              # Hinweis erst nach dem Start
    assert len(gezeigt) == 1 and "Werkzeuge" in gezeigt[0] and f.ablage_hinweis is None
    f.close()


# Zweifarbiger Taschenboden als globale Einstellung (Block 93)

def test_farbboden_speichern_und_laden(tmp_path):
    haupt = tmp_path / "Haupt"
    extra: dict = {}
    o, _ = op.laden(extra, tmp_path)
    assert not o.boden_farbig and o.farbschicht_mm == em.FARBSCHICHT_MM
    op.schreiben(replace(o, hauptordner=haupt, boden_farbig=True, farbschicht_mm=0.8), extra)
    o2, _ = op.laden(json.loads(json.dumps(extra)), tmp_path)
    assert o2.boden_farbig and o2.farbschicht_mm == 0.8
    o3, _ = op.laden({"boden_farbig": "ja", "farbschicht_mm": "x"}, tmp_path)
    assert not o3.boden_farbig and o3.farbschicht_mm == em.FARBSCHICHT_MM
    mk3s = next(i for i, d in enumerate(o2.drucker) if not d.zweifarbig)
    assert o2.farbboden_wirksam is True and replace(o2, standard=mk3s).farbboden_wirksam is False



# Block 126 (UI15): Navigation, Tastatur, kurze Tooltips

def test_navigation_wechselt_seite_und_merkt_bereich(app, tmp_path):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    assert OptionenDialog.zuletzt == "allgemein"                      # conftest setzt zurück
    d = OptionenDialog(op.Optionen(tmp_path))
    try:
        d.show()
        assert d.BEREICHE == ("allgemein", "ablage", "sicherung", "bibliotheken", "drucker", "einsatz")
        assert d.bereich == "allgemein" and d.focusWidget() is d.navigation and d.navigation.accessibleName()
        assert [d.navigation.item(i).text() for i in range(d.navigation.count())] == [
            "Allgemein", "Ablage", "Sicherung", "Bibliotheken", "Drucker", "Einsatz"]
        QTest.keyClick(d.navigation, Qt.Key_Down)                     # Pfeile wechseln die Seite
        QTest.keyClick(d.navigation, Qt.Key_Down)
        assert d.bereich == "sicherung" and d.seiten.currentIndex() == 2
        assert d.seiten.currentWidget().isAncestorOf(d.haken_automatisch)
        rect = d.navigation.visualItemRect(d.navigation.item(2))      # Strg+Klick hebt die Auswahl nicht auf
        QTest.mouseClick(d.navigation.viewport(), Qt.LeftButton, Qt.ControlModifier, rect.center())
        assert d.navigation.item(2).isSelected() and d.bereich == "sicherung"
        assert all(s.focusPolicy() == Qt.NoFocus for s in d.scrolls.values())   # Scrollflächen kein Tab-Stopp
    finally:
        d.close()
    zweiter = OptionenDialog(op.Optionen(tmp_path))                  # zuletzt gewählt, für die Sitzung
    assert zweiter.bereich == "sicherung"
    zweiter.close()
    dritter = OptionenDialog(op.Optionen(tmp_path), bereich="drucker")   # direkt auf einem Bereich öffnen
    assert dritter.bereich == "drucker" and dritter.seiten.currentWidget().isAncestorOf(dritter.liste_drucker)
    dritter.close()


@pytest.mark.parametrize("feld", ["navigation", "auswahl_sprache", "liste_drucker", "feld_anzahl"])
def test_enter_uebernimmt_esc_bricht_ab(app, tmp_path, feld):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog
    bereich = {"auswahl_sprache": "allgemein", "liste_drucker": "drucker", "feld_anzahl": "sicherung"}.get(feld)
    for taste, ergebnis in ((Qt.Key_Return, QDialog.Accepted), (Qt.Key_Escape, QDialog.Rejected)):
        d = OptionenDialog(op.Optionen(tmp_path), bereich=bereich)
        d.show()
        app.processEvents()
        widget = getattr(d, feld)
        widget.setFocus()
        d.setResult(QDialog.Rejected if ergebnis == QDialog.Accepted else QDialog.Accepted)   # nicht schon so
        QTest.keyClick(widget, taste)
        assert d.result() == ergebnis and not d.isVisible(), (feld, taste)
        d.close()
    d = OptionenDialog(op.Optionen(tmp_path))
    assert d.knopf_uebernehmen.isDefault() and d.knopf_uebernehmen.property("rolle") == "haupt"
    d.close()


def test_tooltips_kurz_und_bedienelemente_benannt(app, tmp_path):
    """UI14: Tooltips im Optionen- und im Drucker-Dialog höchstens 90 Zeichen in einer Zeile; Ausnahme ist der volle
    Pfad eines gekürzten `PfadLabel`. Jedes Bedienelement hat einen Text oder einen Namen für Screenreader."""
    from PySide6.QtWidgets import QAbstractButton, QAbstractSpinBox, QComboBox, QListWidget, QWidget

    from werkzeugkontur.gui_optionen import DruckerDialog, PfadLabel
    d = OptionenDialog(op.Optionen(tmp_path))
    dd = DruckerDialog(d.optionen.drucker[0], [], d)
    zu_lang = []
    for dialog in (d, dd):
        for w in dialog.findChildren(QWidget):
            text = w.toolTip()
            if text and not isinstance(w, PfadLabel) and (len(text) > 90 or "\n" in text):
                zu_lang.append((type(w).__name__, len(text), text))
            if isinstance(w, (QAbstractButton, QComboBox, QAbstractSpinBox, QListWidget)) and w.objectName() not in (
                    "qt_spinbox_lineedit",):
                assert (w.text() if isinstance(w, QAbstractButton) else "") or w.accessibleName(), w
    for liste in (d.liste_drucker, d.navigation):
        for i in range(liste.count()):
            text = liste.item(i).toolTip()
            if len(text) > 90:
                zu_lang.append(("Eintrag", len(text), text))
    assert zu_lang == []
    dd.close()
    d.close()


def test_vorschau_3d_wird_gespeichert_und_geladen(tmp_path):
    """Block 130: Schalter „3D-Vorschau“ des Einsatzes je Rechner; fehlt der Schlüssel, ist sie an."""
    from dataclasses import replace

    from werkzeugkontur import optionen as op
    extra: dict = {}
    o, _ = op.laden(extra, tmp_path)
    assert o.vorschau_3d is True
    op.schreiben(replace(o, vorschau_3d=False), extra)
    assert extra[op.SCHLUESSEL_VORSCHAU_3D] is False
    assert op.laden(extra, tmp_path)[0].vorschau_3d is False
