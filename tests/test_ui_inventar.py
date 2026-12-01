# SPDX-License-Identifier: GPL-3.0-or-later
"""Gegenprobe zum Oberflächen-Umbau (Lastenheft 3.12, Blöcke 113–118): kein Bedienelement geht verloren.

`tests/daten/ui_inventar.json` hält je Bereich jedes Widget und jede QAction, die als Attribut an einer Ansicht hängt.
Geprüft werden Existenz (Alias zählt), Typfamilie, Anbindung ans Fenster, Platz im Layout, `hide()` am Widget selbst,
Kürzel samt Zustand und Kontext, Einbindung der Aktionen und doppelt belegte Kürzel; Einzelheiten und bekannte
Grenzen im Kopf von `werkzeug/ui_inventar.py`. Texte prüft der Test nicht, neue Elemente stören nicht.

Fällt ein Element mit Absicht weg oder wandert es, gehört es mit Begründung und Ersatz in
`tests/daten/ui_inventar_ausnahmen.json`, z. B. {"einsatz.knopf_pdf": "im Export-Dialog als Format PDF 1:1"}.
Ohne Präfix fallen alle Prüfungen des Eintrags weg (gestrichen). "versteckt:<eintrag>", "typ:<eintrag>" und
"kuerzel:<eintrag>" schalten nur diese eine Prüfung ab; "kuerzel:Ctrl+P" gilt für ein Kürzel ohne Attribut.

Inventar neu erzeugen, nur bewusst (das Skript prüft vorher und bricht bei Befunden ab, `--trotzdem` schreibt dennoch):
    .venv/Scripts/python.exe werkzeug/ui_inventar.py
"""

import importlib.util
import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QAbstractButton, QApplication, QDialog, QFrame, QGroupBox, QLabel, QMenu, QPushButton,
                               QTabWidget, QToolButton, QVBoxLayout, QWidget)

from werkzeugkontur.gui import Hauptfenster

_PFAD = Path(__file__).resolve().parent.parent / "werkzeug" / "ui_inventar.py"
_spec = importlib.util.spec_from_file_location("ui_inventar", _PFAD)
inv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(inv)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path):
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Ablage")
    f.show()                    # alle Bereiche durchschalten braucht nur der Vergleich mit der Datei
    app.processEvents()
    yield f
    f.close()


@pytest.fixture
def inventar(fenster):
    stand = inv.erfassen(fenster)
    assert inv.pruefen(fenster, stand, {}, doppelt=False) == []
    return stand


def _befunde(fenster, inventar, ausnahmen=None, doppelt=False) -> str:
    return "\n".join(inv.pruefen(fenster, inventar, ausnahmen or {}))


def _knopf_umsetzen(knopf: QWidget) -> QWidget:
    """Knopf an seinem Platz im Layout in einen neuen Behälter legen (Gruppe), wie ein legitimer Umbau."""
    eltern = knopf.parentWidget()
    behaelter = QGroupBox("Gruppe", eltern)
    assert _ersetzen_verschachtelt(eltern.layout(), knopf, behaelter)
    QVBoxLayout(behaelter).addWidget(knopf)
    return behaelter


def _ersetzen_verschachtelt(layout, alt, neu) -> bool:
    return layout.replaceWidget(alt, neu, Qt.FindChildrenRecursively) is not None


def test_inventar_stimmt(fenster, app):
    inv.alle_bereiche_zeigen(fenster, app)
    inventar = inv.lesen(inv.INVENTAR)
    assert inventar.get("eintraege"), f"Inventar fehlt: {inv.INVENTAR}"
    fehler = inv.pruefen(fenster, inventar, inv.lesen(inv.AUSNAHMEN))
    assert not fehler, inv.bericht(fehler)


def test_ausnahmedatei_gueltig():
    assert inv.AUSNAHMEN.exists(), "Ausnahmedatei fehlt (leer: {})"
    assert isinstance(json.loads(inv.AUSNAHMEN.read_text(encoding="utf-8")), dict)


def test_grundbefunde_und_bericht(fenster, inventar):
    """Gelöschtes Attribut, abgehängtes Widget, anderes Kürzel, Aktion ohne Widget, verlorenes freies Kürzel;
    Kopf des Berichts und Prüfung der Ausnahmen."""
    e = inventar["eintraege"]
    assert e["erfassung.aktion_bereich_bibliothek"]["kuerzel"] == ["Ctrl+2"]
    ea = fenster.einsatz_ansicht
    knopf_drucken, knopf_neu = ea.knopf_drucken, ea.knopf_neu
    del ea.knopf_drucken
    knopf_neu.setParent(None)
    fenster.aktion_bereich_bibliothek.setShortcut(QKeySequence("Ctrl+9"))
    for w in list(fenster.aktion_oeffnen.associatedObjects()):
        w.removeAction(fenster.aktion_oeffnen)
    erfasst = {id(inv._aufloesen(fenster, x)) for x in e.values()}
    frei_v = [a for a in fenster.findChildren(QAction) if id(a) not in erfasst and inv._kuerzel(a) == ["V"]]
    assert len(frei_v) == 1
    frei_v[0].setShortcut(QKeySequence())
    fehler = _befunde(fenster, inventar)
    assert "Tastenkürzel V: 0 statt 1" in fehler
    assert "einsatz.knopf_drucken: fehlt" in fehler
    assert "einsatz.knopf_neu: nicht mehr erreichbar" in fehler
    assert "erfassung.aktion_bereich_bibliothek: Tastenkürzel" in fehler
    assert "erfassung.aktion_oeffnen: Aktion hängt" in fehler
    knopf_neu.deleteLater()
    # Bericht und Ausnahmen
    fehler = inv.pruefen(fenster, inventar, {"gibt.es_nicht": "x", "einsatz.knopf_neu": " ",
                                             "versteckt:gibt.es_nicht": "x", "typ:auch.nicht": "x"})
    assert "Ausnahme gibt.es_nicht: kein solcher Eintrag im Inventar" in fehler
    assert "Ausnahme versteckt:gibt.es_nicht: kein solcher Eintrag im Inventar" in fehler
    assert "Ausnahme typ:auch.nicht: kein solcher Eintrag im Inventar" in fehler
    assert "Ausnahme einsatz.knopf_neu: Begründung/Ersatz fehlt" in fehler
    text = inv.bericht(fehler)
    zeilen = text.splitlines()
    assert zeilen[0] == f"{len(fehler)} Befunde"
    assert str(inv.AUSNAHMEN) in zeilen[1] and all(p in zeilen[1] for p in inv.PRAEFIXE)
    rest = inv.pruefen(fenster, inventar, {"einsatz.knopf_drucken": "Beispiel einer Ausnahme"},
                       doppelt=False)
    assert rest and not any(f.startswith("einsatz.knopf_drucken:") for f in rest)
    ea.knopf_drucken = knopf_drucken


def test_versteckt_nur_am_widget(fenster, inventar):
    """Negativ: hide() am Knopf selbst, mit Name des versteckten Vorfahren. Positiv: eingeklappte Gruppe."""
    ea = fenster.einsatz_ansicht
    ea.knopf_speichern.hide()
    assert "einsatz.knopf_speichern: jetzt versteckt (hide() am Widget selbst)" in _befunde(fenster, inventar)
    nur = {"versteckt:einsatz.knopf_speichern": "erscheint erst bei Änderungen"}
    assert inv.pruefen(fenster, inventar, nur, doppelt=False) == []
    ea.knopf_speichern.show()
    gruppe = _knopf_umsetzen(ea.knopf_neu)
    gruppe.hide()
    assert inv.pruefen(fenster, inventar, {}, doppelt=False) == []
    ea.knopf_neu.hide()
    assert "einsatz.knopf_neu: jetzt versteckt (hide() am Widget selbst; auch versteckt: QGroupBox)" \
        in _befunde(fenster, inventar)
    # „versteckt:“ lässt Anbindung und Kürzel aktiv
    ea.knopf_speichern.hide()
    ea.knopf_speichern.setParent(None)
    fenster.aktion_bereich_bibliothek.setShortcut(QKeySequence("Ctrl+9"))
    fehler = _befunde(fenster, inventar, {**nur, "versteckt:erfassung.aktion_bereich_bibliothek": "x"})
    assert "einsatz.knopf_speichern: nicht mehr erreichbar" in fehler
    assert "erfassung.aktion_bereich_bibliothek: Tastenkürzel" in fehler


def test_verwaister_rest_im_layout(fenster, inventar):
    """Negativ: replaceWidget, Attribut zeigt weiter auf den alten Knopf. Überlagerungen sind layoutfrei."""
    e = inventar["eintraege"]
    assert e["erfassung.hinweis_pinsel"]["layoutfrei"] is True
    assert e["einsatz.knopf_neu"]["layoutfrei"] is False
    ea = fenster.einsatz_ansicht
    alt = ea.knopf_neu
    assert _ersetzen_verschachtelt(alt.parentWidget().layout(), alt, QPushButton("Neu", alt.parentWidget()))
    assert "einsatz.knopf_neu: steht in keinem Layout mehr" in _befunde(fenster, inventar)


def test_verwaister_behaelter(fenster, inventar):
    """Negativ: der Behälter eines Knopfs wird per replaceWidget ersetzt und versteckt, der Knopf bleibt darin."""
    ea = fenster.einsatz_ansicht
    behaelter = ea.knopf_neu.parentWidget()
    oben = behaelter.parentWidget()
    assert oben.layout() is not None and _ersetzen_verschachtelt(oben.layout(), behaelter, QWidget(oben))
    behaelter.hide()
    fehler = _befunde(fenster, inventar)
    assert "einsatz.knopf_neu: steht in keinem Layout mehr (verwaister Rest? lose: " in fehler


def test_menue_und_dialog_nur_angebunden(fenster, inventar):
    """Ein Menü ohne Eltern zählt nur über setMenu/menuAction an einem angebundenen Widget."""
    ea = fenster.einsatz_ansicht
    menue = QMenu()
    ea.knopf_neu.setParent(menue)
    assert "einsatz.knopf_neu: nicht mehr erreichbar" in _befunde(fenster, inventar)
    knopf = QToolButton(fenster)
    fenster.statusBar().addWidget(knopf)
    knopf.setMenu(menue)
    fehler = _befunde(fenster, inventar)
    assert "einsatz.knopf_neu: nicht mehr erreichbar" not in fehler
    # Aktion nur in einem losen Menü: nicht eingebunden; hängt das Menü am Knopf, wieder ja
    a = fenster.aktion_oeffnen
    for w in list(a.associatedObjects()):
        w.removeAction(a)
    los = QMenu()
    los.addAction(a)
    assert "erfassung.aktion_oeffnen: Aktion hängt" in _befunde(fenster, inventar)
    knopf2 = QToolButton(fenster)
    fenster.statusBar().addWidget(knopf2)
    knopf2.setMenu(los)
    assert "erfassung.aktion_oeffnen: Aktion hängt" not in _befunde(fenster, inventar)
    # Dialog ohne Eltern: nicht erreichbar; Dialog am Fenster: erreichbar
    lose = QDialog()
    ea.knopf_neu.setParent(lose)
    assert "einsatz.knopf_neu: nicht mehr erreichbar" in _befunde(fenster, inventar)
    ea.knopf_neu.setParent(QDialog(fenster))
    assert "einsatz.knopf_neu: nicht mehr erreichbar" not in _befunde(fenster, inventar)
    ea.knopf_neu.setParent(ea)


def test_alias(fenster, inventar):
    """Positiv: ein Name entfällt, das Objekt hängt unter dem anderen weiter. Negativ: Name zeigt auf Ersatz."""
    e = inventar["eintraege"]
    bib = fenster.bibliothek_ansicht
    assert "bibliotheken.werkzeuge.aktion_kontur_exportieren" in e["bibliotheken.werkzeuge.aktion_haupt"]["alias"]
    alt = bib.aktion_haupt
    del bib.aktion_haupt
    assert inv.pruefen(fenster, inventar, {}, doppelt=False) == []
    bib.aktion_haupt = QAction("Ersatz", bib)
    assert ("bibliotheken.werkzeuge.aktion_haupt: Alias getrennt, bibliotheken.werkzeuge.aktion_kontur_exportieren"
            in _befunde(fenster, inventar))
    del bib.aktion_haupt
    bib.aktion_kontur_exportieren = QAction("Ersatz", bib)     # beide Namen weg vom Original: Verlust
    fehler = _befunde(fenster, inventar)
    assert "bibliotheken.werkzeuge.aktion_haupt: fehlt" in fehler
    assert "bibliotheken.werkzeuge.aktion_kontur_exportieren: Alias getrennt" in fehler
    bib.aktion_haupt = bib.aktion_kontur_exportieren = alt


class Regler(QWidget):
    """Ersatzklasse gleichen Namens wie werkzeugkontur.gui.Regler (neue Optik, gleiche Rolle)."""

    def value(self):
        return 0.0


class _EigenerSchalter(QAbstractButton):
    def paintEvent(self, _ereignis):
        pass


def test_typfamilie(fenster, inventar):
    """Positiv: Knopf ↔ Werkzeugknopf, Behälter ↔ Gruppe, Kästchen → eigener Schalter. Negativ: Regler → Label,
    Zeile → Label, Kästchen → nicht ankreuzbar. „typ:“ schaltet nur die Typprüfung ab."""
    e = inventar["eintraege"]
    ea = fenster.einsatz_ansicht
    knopf = next(k for k, x in e.items() if x["qt_klasse"] == "QPushButton" and x["bereich"] == "einsatz"
                 and x["schluessel"] is None and "." not in x["attr"] and "alias" not in x)
    behaelter = next(k for k, x in e.items() if x["klasse"] == "QWidget" and x["bereich"] == "einsatz"
                     and x["schluessel"] is None and "." not in x["attr"])
    kaestchen = next(k for k, x in e.items() if x["klasse"] == "QCheckBox" and x["bereich"] == "einsatz"
                     and x["schluessel"] is None and "." not in x["attr"])
    namen = {n: e[n]["attr"] for n in (knopf, behaelter, kaestchen)}
    alt = {n: getattr(ea, a) for n, a in namen.items()}
    setattr(ea, namen[knopf], QToolButton(alt[knopf].parentWidget()))
    setattr(ea, namen[behaelter], QFrame(alt[behaelter].parentWidget()))
    schalter = _EigenerSchalter(alt[kaestchen].parentWidget())
    schalter.setCheckable(True)
    setattr(ea, namen[kaestchen], schalter)
    fehler = inv.pruefen(fenster, inventar, {}, doppelt=False)
    assert not [f for f in fehler if "Typwechsel" in f], fehler
    pinsel_alt = fenster.feld_pinsel
    fenster.feld_pinsel = Regler(fenster)                    # eigene Klasse über den Namen in der Vererbung
    stapel = QTabWidget(fenster)                             # Behälterfamilie in beide Richtungen
    assert "erfassung.feld_pinsel: Typwechsel" not in _befunde(fenster, inventar)
    assert inv._typ_passt(stapel, {"klasse": "QStackedWidget", "qt_klasse": "QStackedWidget"})
    fenster.feld_pinsel = pinsel_alt
    schalter.setCheckable(False)
    pinsel, suche = fenster.feld_pinsel, fenster.bibliothek_ansicht.feld_suche
    fenster.feld_pinsel = QLabel(fenster)
    fenster.bibliothek_ansicht.feld_suche = QLabel(fenster.bibliothek_ansicht)
    fehler = _befunde(fenster, inventar)
    assert "erfassung.feld_pinsel: Typwechsel Regler (QWidget) → QLabel" in fehler
    assert "bibliotheken.werkzeuge.feld_suche: Typwechsel QLineEdit (QLineEdit) → QLabel" in fehler
    assert f"{kaestchen}: Typwechsel QCheckBox" in fehler
    rest = _befunde(fenster, inventar, {"typ:erfassung.feld_pinsel": "Regler jetzt als Feld"})
    assert "erfassung.feld_pinsel: Typwechsel" not in rest
    for n, a in namen.items():
        setattr(ea, a, alt[n])
    fenster.feld_pinsel, fenster.bibliothek_ansicht.feld_suche = pinsel, suche


def test_reiter_und_kontextmenue(fenster, inventar):
    """Reiterknöpfe der Bibliotheken stehen im Inventar; Aktionen aus Rechtsklickmenüs mit Baufunktion gelten als
    eingebunden."""
    e = inventar["eintraege"]
    assert [k for k in e if k.startswith("bibliotheken.reiter")] == [f"bibliotheken.reiter[{i}]" for i in range(3)]
    gruppe = fenster.bibliotheken.gruppe
    gruppe.removeButton(gruppe.button(2))
    gruppe.addButton(QPushButton("Ersatz ohne Platz"), 2)         # Reiter ersetzt, Ersatz hängt nirgends
    assert "bibliotheken.reiter[2]: nicht mehr erreichbar" in _befunde(fenster, inventar)
    assert e["einsatz.aktion_pdf"]["eingebunden"] is True       # nur im Rechtsklickmenü der Draufsicht
    ea = fenster.einsatz_ansicht
    ea.menue_aktionen = lambda _treffer: []
    assert "einsatz.aktion_pdf: Aktion hängt an keinem erreichbaren Widget mehr" in _befunde(fenster, inventar)
    del ea.menue_aktionen


def test_kuerzel_zustand_und_doppelt(fenster, inventar):
    a = fenster.aktion_bereich_bibliothek
    assert inventar["eintraege"]["erfassung.aktion_bereich_bibliothek"]["kuerzel_zustand"]["aktiv"] is True
    a.setEnabled(False)
    a.setShortcutContext(Qt.WidgetShortcut)
    fehler = _befunde(fenster, inventar)
    assert "erfassung.aktion_bereich_bibliothek: Kürzel-Zustand aktiv True → False" in fehler
    assert "erfassung.aktion_bereich_bibliothek: Kürzel-Zustand kontext" in fehler
    assert not _befunde(fenster, inventar, {"kuerzel:erfassung.aktion_bereich_bibliothek": "umgebaut"})
    a.setEnabled(True)
    a.setShortcutContext(Qt.WindowShortcut)
    doppelt = QAction("Doppelt", fenster)
    doppelt.setShortcut(QKeySequence("Ctrl+2"))
    fenster.addAction(doppelt)
    assert "Kürzel Ctrl+2 doppelt" in _befunde(fenster, inventar, doppelt=True)


def test_kontextmenue_baufehler(fenster, inventar):
    """Eine registrierte Baufunktion, die nicht mehr läuft: beim Prüfen ein Befund, beim Erfassen ein Abbruch."""
    fenster.einsatz_ansicht.menue_aktionen = None
    assert "Rechtsklickmenü einsatz lässt sich nicht mehr bauen" in _befunde(fenster, inventar)
    with pytest.raises(RuntimeError, match="Rechtsklickmenü einsatz"):
        inv.erfassen(fenster)
    del fenster.einsatz_ansicht.menue_aktionen


def test_neu_erzeugen_bricht_bei_befunden_ab(fenster, inventar, tmp_path):
    pfad, ausnahmen = tmp_path / "inventar.json", tmp_path / "ausnahmen.json"
    inv.schreiben(inventar, pfad)
    ausnahmen.write_text("{}", encoding="utf-8")
    code, text = inv.neu_erzeugen(fenster, pfad, ausnahmen)
    assert code == 0 and "Geschrieben" in text
    knopf_drucken = fenster.einsatz_ansicht.knopf_drucken
    del fenster.einsatz_ansicht.knopf_drucken
    vorher = pfad.read_text(encoding="utf-8")
    code, text = inv.neu_erzeugen(fenster, pfad, ausnahmen)
    assert code == 1 and text.startswith("1 Befunde") and "einsatz.knopf_drucken: fehlt" in text
    assert pfad.read_text(encoding="utf-8") == vorher
    code, text = inv.neu_erzeugen(fenster, pfad, ausnahmen, trotzdem=True)
    assert code == 0 and "einsatz.knopf_drucken: fehlt" in text and "Trotzdem geschrieben" in text
    assert "einsatz.knopf_drucken" not in inv.lesen(pfad)["eintraege"]
    # bewusst gestrichen: Vorprüfung grün, danach Hinweis auf die nun überflüssige Ausnahme
    inv.schreiben(inventar, pfad)
    ausnahmen.write_text('{"einsatz.knopf_drucken": "gestrichen"}', encoding="utf-8")
    code, text = inv.neu_erzeugen(fenster, pfad, ausnahmen)
    assert code == 0 and "bitte entfernen: einsatz.knopf_drucken" in text
    fenster.einsatz_ansicht.knopf_drucken = knopf_drucken
