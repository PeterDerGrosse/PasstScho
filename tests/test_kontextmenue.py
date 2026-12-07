# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 79: Rechtsklickmenüs in den Bibliotheken und der Erfassung (Lastenheft der Suite S88)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QWidget

from werkzeugkontur import ablage as ab
from werkzeugkontur import gui_kontextmenue as km
from werkzeugkontur import pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import REITER_EINSAETZE, REITER_SCHUBLADEN, REITER_WERKZEUGE, Hauptfenster, Modus
from werkzeugkontur.gui_bibliothek import ROLLE_KENNUNG


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


# Baustein

def test_menue_aus_aktionen_mit_trennern_kuerzel_und_zustand(app):
    eltern = QWidget()
    ausgeloest = []
    a = km.aktion(eltern, "Eins", lambda: ausgeloest.append("eins"), QKeySequence.Delete)
    b = km.aktion(eltern, "Zwei", lambda: ausgeloest.append("zwei"))
    c = km.aktion(eltern, "Drei", lambda: ausgeloest.append("drei"))
    b.setEnabled(False)
    c.setVisible(False)
    liste = [None, a, None, None, b, c, None]
    assert km.bereinigen(liste) == [a, None, b]                 # Trenner am Rand und doppelt fallen weg
    assert km.texte(liste) == ["Eins", "Zwei"]
    # das echte Menü: Kopien mit sichtbarem Kürzel und Zustand, ein Trenner
    menue = km.menue_bauen(eltern, liste)
    eintraege = menue.actions()
    assert [x.text() for x in eintraege if not x.isSeparator()] == ["Eins", "Zwei"]
    assert sum(x.isSeparator() for x in eintraege) == 1
    assert eintraege[0].isShortcutVisibleInContextMenu() and eintraege[0].shortcut() == a.shortcut()
    assert not eintraege[2].isEnabled() and eintraege[0] is not a
    # Abfrage: gewählter Text löst das Original genau einmal aus, deaktiviert nichts, None nichts
    assert km.zeigen(eltern, liste, lambda texte: "Eins") == "Eins" and ausgeloest == ["eins"]
    assert km.letztes_menue == [("Eins", True, a.shortcut().toString(QKeySequence.NativeText)), None,
                                ("Zwei", False, "")]
    assert km.zeigen(eltern, liste, lambda texte: "Zwei") == "Zwei" and ausgeloest == ["eins"]
    assert km.zeigen(eltern, liste, lambda texte: None) is None and ausgeloest == ["eins"]
    # ohne sichtbare Einträge kein Menü
    gefragt = []
    assert km.zeigen(eltern, [c, None], lambda texte: gefragt.append(texte)) is None and gefragt == []


def test_echtes_menue_findet_die_aktion_nicht_ueber_den_text(app, monkeypatch):
    """Block 123: Zwei gleich übersetzte Einträge. Das echte Menü löst die gewählte Aktion aus, nicht die erste mit
    gleichem Text."""
    from PySide6.QtWidgets import QMenu
    eltern = QWidget()
    ausgeloest = []
    a = km.aktion(eltern, "Gleich", lambda: ausgeloest.append("a"))
    b = km.aktion(eltern, "Gleich", lambda: ausgeloest.append("b"))
    wahl = []

    class Menue(QMenu):                                  # statt des modalen Menüs: wählt den Eintrag aus `wahl`
        def exec(self, *_a):  # noqa: A003
            return self.actions()[wahl[0]] if wahl else None
    monkeypatch.setattr(km, "QMenu", Menue)
    wahl.append(1)
    assert km.zeigen(eltern, [a, b]) == "Gleich" and ausgeloest == ["b"]
    wahl.clear()
    assert km.zeigen(eltern, [a, b]) is None and ausgeloest == ["b"]


# Bibliotheken

@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    """Werkzeug Stab im Einsatz Fach, Fach in der Schublade Werkstatt › Schrank 1 › 1; dazu Klotz ohne Verwendung."""
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(), "Messzeug", hoehe_mm=5.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(20, 10), hoehe_mm=5.0, kennung="klotz"))
    a = ab.Ablage(haupt)
    for name, werkzeuge in (("Fach", [Platzierung("stab", -15.0, 6.0)]), ("Leer", [])):
        e = Einsatz(name=name, breite=2, tiefe=1, groesse_automatisch=False, werkzeuge=werkzeuge)
        e.kennung = name.lower()
        ab.json_schreiben(e.nach_json(), a.einsaetze / f"{name}.json")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(haupt)
    f.resize(1500, 900)
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    f.reiter_setzen(REITER_SCHUBLADEN)
    s = f.schubladen_ansicht
    f.schublade_kennung = s.neue_schublade("Werkstatt", 1)
    schublade_belegen(s, f.schublade_kennung, "einsatz", "fach", 1)
    yield f
    f.close()


def _abfrage(ansicht, wahl=None):
    menues = []
    ansicht.menue_abfrage = lambda texte: menues.append(texte) or wahl
    return menues


def _item(liste, kennung):
    return next(liste.item(i) for i in range(liste.count()) if liste.item(i).data(ROLLE_KENNUNG) == kennung)


def test_werkzeugliste(fenster):
    f = fenster
    f.reiter_setzen(REITER_WERKZEUGE)
    w = f.bibliothek_ansicht
    w.eintrag_waehlen("klotz")
    menues = _abfrage(w)
    assert w.kontextmenue(_item(w.liste, "stab")) is None
    assert w.gewaehlt().kennung == "stab"                           # Rechtsklick wählt zuerst
    assert menues[-1] == ["Foto in der Erfassung öffnen", "Kontur exportieren …", "Listen …",
                          "Katalog …", "Löschen …"]                 # ohne Standard kein „Standard entfernen“
    assert ("Foto in der Erfassung öffnen", False, "") in km.letztes_menue    # ohne Foto deaktiviert
    loeschen = next(e for e in km.letztes_menue if e and e[0] == "Löschen …")
    assert loeschen[1] and loeschen[2]                              # Kürzel Entf steht daneben
    # ein Eintrag löst dieselbe Aktion aus wie der Knopf der Leiste
    fragen = []
    w.rueckfrage = lambda titel, _text: fragen.append(titel) or False
    _abfrage(w, "Löschen …")
    assert w.kontextmenue() == "Löschen …"
    w.knopf_loeschen.click()
    assert fragen == ["Werkzeug löschen", "Werkzeug löschen"]
    w.rueckfrage = lambda _titel, _text: True
    assert w.kontextmenue() == "Löschen …" and "stab" not in w.bib.eintraege
    # auf eine Gruppenüberschrift oder ohne Auswahl kein Menü
    w.eintrag_waehlen(None)
    menues = _abfrage(w)
    assert w.kontextmenue() is None and menues == []


def test_verwendet_in_springt_zur_schublade(fenster):
    f = fenster
    f.reiter_setzen(REITER_WERKZEUGE)
    w = f.bibliothek_ansicht
    w.eintrag_waehlen("stab")
    assert "Werkstatt" in w.verwendet_texte()[0]
    menues = _abfrage(w, "Schublade zeigen")
    assert w.menue_verwendet.menue(0) == "Schublade zeigen" and menues[-1] == ["Schublade zeigen"]
    assert f.schubladen_ansicht.gewaehlt().kennung == f.schublade_kennung
    # Hinweiszeile ohne Ziel: kein Menü
    w.eintrag_waehlen("klotz")
    assert w.menue_verwendet.menue(0) is None


def test_einsatzliste_und_detaillisten(fenster):
    f = fenster
    f.reiter_setzen(REITER_EINSAETZE)
    e = f.einsaetze_ansicht
    e.einsatz_waehlen("leer")
    menues = _abfrage(e, "Duplizieren")
    item = next(e.liste.item(i) for i in range(e.liste.count()) if e.liste.item(i).text().startswith("Fach"))
    assert e.kontextmenue(item) == "Duplizieren"
    assert menues[-1] == ["Öffnen", "Drucken …", "Duplizieren", "Kopie exportieren …", "Löschen …"]
    assert e.gewaehlt().name == "Fach (2)"                          # Rechtsklick wählte Fach, dann dupliziert
    # Mehrfachauswahl: Rechtsklick auf einen markierten behält alle, nur Drucken gilt für alle
    for i in range(e.liste.count()):
        e.liste.item(i).setSelected(True)
    menues = _abfrage(e)
    e.kontextmenue(e.liste.item(0))
    assert menues[-1] == ["Drucken …"] and len(e.gewaehlte_kennungen()) == 3
    # Detaillisten: „Werkzeuge“ springt zum Werkzeug, „Liegt in“ zur Schublade
    e.einsatz_waehlen("fach")
    _abfrage(e, "Werkzeug zeigen")
    assert e.menue_werkzeuge.menue(0) == "Werkzeug zeigen"
    assert f.bibliothek_ansicht.gewaehlt().kennung == "stab"
    f.reiter_setzen(REITER_EINSAETZE)
    e.einsatz_waehlen("fach")
    menues = _abfrage(e, "Schublade zeigen")
    assert e.menue_fundorte.menue(0) == "Schublade zeigen" and menues[-1] == ["Schublade zeigen"]
    assert f.schubladen_ansicht.gewaehlt().kennung == f.schublade_kennung


def test_schubladenbaum(fenster):
    f = fenster
    f.reiter_setzen(REITER_SCHUBLADEN)
    s = f.schubladen_ansicht
    s.waehlen(None)
    item = s.baum.findItems("Werkstatt", Qt.MatchStartsWith)[0]
    schrank = item.child(0)
    schublade = schrank.child(0)
    menues = _abfrage(s)
    s.kontextmenue(schublade)
    assert s.gewaehlt().kennung == f.schublade_kennung
    assert menues[-1] == ["Planen", "Drucken …", "Duplizieren", "Stückliste …", "Neue Schublade", "Löschen …"]
    s.kontextmenue(item)
    assert menues[-1] == ["Neue Schublade", "Stückliste …"]
    # „Neue Schublade“ auf dem Schrank: Ort und Schrank von dort, gleiche Aktion wie der Knopf
    _abfrage(s, "Neue Schublade")
    assert s.kontextmenue(schrank) == "Neue Schublade"
    neu = s.gewaehlt()
    assert (neu.ort, neu.schrank, neu.nummer) == ("Werkstatt", 1, 2)
    s.knopf_neu.click()
    assert s.gewaehlt().nummer == 3
    # freie Fläche: nur „Neue Schublade“
    menues = _abfrage(s)
    s.kontextmenue(None, leer_klick=True)
    assert menues[-1] == ["Neue Schublade"] and s.baum.currentItem() is None
    # Inhalt der Schublade: Klick und Menü springen zum Einsatz
    s.waehlen(("schublade", f.schublade_kennung))
    menues = _abfrage(s, "Einsatz zeigen")
    assert s.menue_inhalt.menue(0) == "Einsatz zeigen"
    assert f.einsaetze_ansicht.gewaehlt().kennung == "fach"


# Erfassung

@pytest.fixture
def erfassung(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    yield f
    f.close()


def test_werkzeugliste_der_erfassung(erfassung, beispielbild_kopie):
    f = erfassung
    f.bild_laden(beispielbild_kopie)
    assert f.ergebnis is not None and f.liste_werkzeuge.count() >= 1
    f.werkzeug_auswaehlen(None)
    menues = _abfrage(f)
    assert f.werkzeug_menue(0) is None and f.auswahl == 0              # Rechtsklick wählt zuerst
    # Block 142: „Spiegeln“ (S) nach „Kontur“; „Seite tauschen“ und „Spiegelung lösen“ nur mit Achse
    # Block 144: „Linienebene anlegen“ im Expertenmodus (Testvorgabe), solange das Werkzeug keine hat
    assert menues[-1] == ["Umbenennen …", "Exportieren", "Kontur", "Spiegeln",
                          "Einstellungen auf alle Objekte übertragen", "Linienebene anlegen",
                          "In Bibliothek übernehmen"]
    assert ("Umbenennen …", True, QKeySequence(QKeySequence.fromString("F2")).toString(QKeySequence.NativeText)) \
        in km.letztes_menue
    # „Exportieren“ wirkt wie der Haken in der Liste
    aktiv = f.ergebnis.werkzeuge[0].werkzeug.aktiv
    _abfrage(f, "Exportieren")
    f.werkzeug_menue(0)
    assert f.ergebnis.werkzeuge[0].werkzeug.aktiv is (not aktiv)
    f.rueckgaengig()
    assert f.ergebnis.werkzeuge[0].werkzeug.aktiv is aktiv
    # „Kontur“ ist die Aktion der Werkzeugleiste (Feinschliff), danach auch „Kontur zurücksetzen“ (deaktiviert)
    _abfrage(f, "Kontur")
    f.werkzeug_menue(0)
    assert f.vorschau.modus is Modus.FEINSCHLIFF
    menues = _abfrage(f)
    f.werkzeug_menue(0)
    assert "Kontur zurücksetzen" in menues[-1]
    assert ("Kontur zurücksetzen", False, "") in km.letztes_menue
    f.modus_setzen(Modus.ZEIGER)
    # „Umbenennen …“ setzt den Fokus in das Namensfeld wie F2
    f.show()
    _abfrage(f, "Umbenennen …")
    f.werkzeug_menue(0)
    QApplication.processEvents()
    assert f.feld_werkzeugname.hasFocus() or QApplication.focusWidget() is f.feld_werkzeugname

