# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 108: Detailfelder der Bibliothek mit Speichern und Verwerfen."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, REITER_EINSAETZE, REITER_WERKZEUGE, Hauptfenster
from werkzeugkontur.gui_bibliothek import GEAENDERT_ZEICHEN

PRUEFBILDER = Path(os.environ["PRUEFBILDER"]) if os.environ.get("PRUEFBILDER") else None   # Prüfbilder nur auf Wunsch


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Kombizange 180", _rechteck(180, 60), "Zangen", kennung="zange001",
                          katalog=Katalogdaten("Knipex", "03 02 180", "Kombizange", "180 mm")),
                  np.full((60, 120, 3), 200, np.uint8))
    bib.speichern(Eintrag("Schlosserhammer", _rechteck(300, 100), "Hämmer", kennung="hammer01"))
    return bib.ordner


@pytest.fixture
def fenster(app, tmp_path, ordner):
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner.parent)
    f.bibliothek_ansicht.rueckfrage = lambda _titel, _text: True
    yield f
    f.close()


class Fragen(list):
    """Attrappe der Rückfrage: merkt sich die Texte, antwortet mit `antwort`."""

    def __init__(self, antwort: str) -> None:
        super().__init__()
        self.antwort = antwort

    def __call__(self, titel: str, text: str) -> str:
        self.append(text)
        return self.antwort


def _ansicht(fenster, antwort: str = "abbrechen"):
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    a = fenster.bibliothek_ansicht
    a.frage = Fragen(antwort)
    a.eintrag_waehlen("zange001")
    return a


def _platte(ordner, kennung: str = "zange001") -> Eintrag:
    return Bibliothek.oeffnen(ordner).eintrag(kennung)


def _name_tippen(a, name: str) -> None:
    a.feld_name.setText(name)
    a.feld_name.editingFinished.emit()


def test_entwurf_sammelt_markiert_und_speichert_in_einem_schritt(fenster, ordner, app):
    a = _ansicht(fenster)
    assert not a.knopf_speichern.isEnabled() and not a.knopf_verwerfen.isEnabled()
    schritte = len(a.verlauf._zurueck)
    _name_tippen(a, "Kombizange Knipex")
    a.feld_hoehe.setValue(16.5)
    a.feld_hoehe.editingFinished.emit()
    a.feld_hersteller.setText("Knipex")                             # unverändert: kein Feld im Entwurf
    a.feld_groesse.setText("185 mm")
    a.feld_groesse.editingFinished.emit()
    assert a.entwurf_felder() == ["name", "hoehe_mm", "groesse"]
    assert _platte(ordner).name == "Kombizange 180" and _platte(ordner).hoehe_mm is None   # noch nichts geschrieben
    assert a._feldlabels["name"].text() == "Name" + GEAENDERT_ZEICHEN and a._feldlabels["name"].property("rolle") == "geaendert"
    assert a._feldlabels["kategorie"].text() == "Kategorie" and a._feldlabels["groesse"].property("rolle") == "geaendert"
    assert a.knopf_speichern.isEnabled() and a.knopf_verwerfen.isEnabled() and a.aktion_speichern.isEnabled()
    if PRUEFBILDER is not None and PRUEFBILDER.is_dir():
        fenster.resize(1400, 900)
        fenster.show()
        app.processEvents()
        a.grab().save(str(PRUEFBILDER / "b108_details_entwurf.png"))
    assert a.aktion_speichern.shortcut().toString() == "Ctrl+S"
    a.aktion_speichern.trigger()                                    # wie Strg+S
    e = _platte(ordner)
    assert e.name == "Kombizange Knipex" and e.hoehe_mm == 16.5 and e.katalog.groesse == "185 mm"
    assert (ordner / "Kombizange Knipex-zange001").is_dir() and not (ordner / "Kombizange 180-zange001").exists()
    assert len(a.verlauf._zurueck) == schritte + 1 and not a.hat_entwurf
    assert a._feldlabels["name"].text() == "Name" and not a.knopf_speichern.isEnabled()
    assert "gespeichert" in a.letzte_meldung
    fenster.rueckgaengig()                                          # ein Schritt nimmt alles zurück
    e = _platte(ordner)
    assert e.name == "Kombizange 180" and e.hoehe_mm is None and e.katalog.groesse == "180 mm"
    assert a.feld_name.text() == "Kombizange 180"
    fenster.wiederholen()
    assert _platte(ordner).name == "Kombizange Knipex"


def test_zurueck_auf_den_alten_wert_ist_kein_entwurf_und_verwerfen(fenster, ordner):
    a = _ansicht(fenster)
    _name_tippen(a, "Andere Zange")
    _name_tippen(a, "Kombizange 180")
    assert not a.hat_entwurf and not a.knopf_speichern.isEnabled()
    _name_tippen(a, "Andere Zange")
    assert a.details_verwerfen() and a.feld_name.text() == "Kombizange 180" and not a.hat_entwurf
    assert _platte(ordner).name == "Kombizange 180"


def test_wechsel_des_eintrags_fragt(fenster, ordner):
    a = _ansicht(fenster, "abbrechen")
    _name_tippen(a, "Zange neu")
    a.eintrag_waehlen("hammer01")                                   # Abbrechen: bleibt bei der Zange
    assert len(a.frage) == 1 and "Kombizange 180" in a.frage[0] and "Name" in a.frage[0]
    assert a.gewaehlt().kennung == "zange001" and a.feld_name.text() == "Zange neu" and a.hat_entwurf
    a.frage.antwort = "verwerfen"
    a.eintrag_waehlen("hammer01")
    assert a.gewaehlt().kennung == "hammer01" and not a.hat_entwurf and _platte(ordner).name == "Kombizange 180"
    a.eintrag_waehlen("zange001")                                   # ohne Entwurf keine Frage
    assert len(a.frage) == 2
    _name_tippen(a, "Zange neu")
    a.frage.antwort = "speichern"
    a.eintrag_waehlen("hammer01")
    assert a.gewaehlt().kennung == "hammer01" and _platte(ordner).name == "Zange neu" and not a.hat_entwurf
    assert a.feld_name.text() == "Schlosserhammer"


def test_beobachter_frischt_auf_entwurf_bleibt(fenster, ordner):
    a = _ansicht(fenster)
    _name_tippen(a, "Zange neu")
    a.tags_setzen("zange001", ["Elektro"])                          # sofort wirksam, Meldung an alle
    a.bib.eintrag("zange001").hoehe_mm = 9.0                        # wie ein Import von außen
    a.bib.speichern(a.bib.eintrag("zange001"))
    assert a.feld_name.text() == "Zange neu" and a.feld_hoehe.value() == 9.0
    assert a.tag_editor.tags() == ["Elektro"] and a.entwurf_felder() == ["name"]
    a.feld_suche.setText("hammer")                                  # Suche blendet die Zange nicht aus
    assert a.gewaehlt().kennung == "zange001"
    a.feld_suche.setText("")
    assert a.details_speichern()
    e = _platte(ordner)
    assert e.name == "Zange neu" and e.hoehe_mm == 9.0 and e.tags == ["Elektro"]


def test_speichern_wirkt_auf_den_aktuellen_eintrag(fenster, ordner):
    """Ein Ersetzen aus der Erfassung zwischen Eingabe und Speichern bleibt erhalten."""
    a = _ansicht(fenster)
    a.feld_hoehe.setValue(22.0)
    a.feld_hoehe.editingFinished.emit()
    neu = Eintrag("egal", _rechteck(190, 65))
    assert a.eintrag_ersetzen("zange001", neu, None)                # sofort wirksam
    assert a.entwurf_felder() == ["hoehe_mm"] and a.feld_hoehe.value() == 22.0
    assert a.details_speichern()
    e = _platte(ordner)
    assert e.hoehe_mm == 22.0 and e.masse == pytest.approx((190.0, 65.0))


def test_geloeschter_eintrag_laesst_den_entwurf_verfallen(fenster, ordner):
    a = _ansicht(fenster)
    _name_tippen(a, "Zange neu")
    a.bib.loeschen("zange001")                                      # von außen, z. B. ein anderes Fenster
    assert not a.hat_entwurf and "verfallen" in a.letzte_meldung
    assert "verfallen" in fenster.statusBar().currentMessage()


def test_bereich_reiter_und_schliessen_fragen(fenster, ordner):
    a = _ansicht(fenster, "abbrechen")
    _name_tippen(a, "Zange neu")
    assert not fenster.bereich_setzen(BEREICH_EINSATZ)              # Abbrechen: bleibt im Bereich
    assert fenster.bereiche.currentIndex() == BEREICH_BIBLIOTHEK and a.hat_entwurf
    assert not fenster.bibliotheken.reiter_setzen(REITER_EINSAETZE)
    assert fenster.bibliotheken.index == REITER_WERKZEUGE and fenster.bibliotheken.knopf(REITER_WERKZEUGE).isChecked()
    assert not fenster._schliessen_klaeren() and a.hat_entwurf     # Schließen abgebrochen
    a.frage.antwort = "speichern"
    assert fenster._schliessen_klaeren() and _platte(ordner).name == "Zange neu"
    _name_tippen(a, "Zange drei")
    a.frage.antwort = "verwerfen"
    assert fenster.bibliotheken.reiter_setzen(REITER_EINSAETZE) and _platte(ordner).name == "Zange neu"
    assert len(a.frage) == 5


def test_doppelklick_fragt_vor_der_erfassung(fenster, ordner):
    a = _ansicht(fenster, "abbrechen")
    gesendet = []
    a.weiterbearbeiten.disconnect()                                 # ohne Hauptfenster: kein Foto öffnen
    a.weiterbearbeiten.connect(gesendet.append)
    _name_tippen(a, "Zange neu")
    a._doppelklick()
    assert gesendet == [] and a.hat_entwurf
    a.frage.antwort = "speichern"
    a._doppelklick()
    assert gesendet == ["zange001"] and _platte(ordner).name == "Zange neu"


def test_neue_kategorie_im_selben_schritt(fenster, ordner):
    a = _ansicht(fenster)
    assert a.listenwert_anlegen("kategorie", "Prüfmittel")          # Listenwerte bleiben sofort wirksam
    a.auswahl_kategorie.waehlen(a.auswahl_kategorie.werte().index("Prüfmittel"))
    assert _platte(ordner).kategorie == "Zangen" and a.details_speichern()
    assert _platte(ordner).kategorie == "Prüfmittel"
    a.rueckgaengig()
    assert _platte(ordner).kategorie == "Zangen"


# Review-Befunde Block 108

def test_tippen_und_sofort_strg_s(fenster, ordner, app):
    from PySide6.QtTest import QTest
    a = _ansicht(fenster)
    fenster.show()
    app.processEvents()
    assert a.aktion_speichern.isEnabled()                          # nicht vom Entwurf abhängig
    a.feld_name.setFocus()
    a.feld_name.selectAll()
    QTest.keyClicks(a.feld_name, "Zange getippt")
    assert a.entwurf_felder() == ["name"] and a.knopf_speichern.isEnabled()
    a.aktion_speichern.trigger()
    assert _platte(ordner).name == "Zange getippt"
    a.feld_groesse.setText("190 mm")                                # freies Feld: Entwurf beim Tippen
    assert "groesse" in a.entwurf_felder()
    a.aktion_speichern.trigger()
    assert _platte(ordner).katalog.groesse == "190 mm"


def test_mausklick_abbrechen_laesst_aktuell_und_markiert_gleich(fenster, ordner, app):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    a = _ansicht(fenster, "abbrechen")
    fenster.resize(1400, 900)
    fenster.show()
    app.processEvents()
    _name_tippen(a, "Zange neu")
    hammer = next(a.liste.item(i) for i in range(a.liste.count()) if a.liste.item(i).data(Qt.UserRole + 10) == "hammer01")
    QTest.mouseClick(a.liste.viewport(), Qt.LeftButton, Qt.NoModifier, a.liste.visualItemRect(hammer).center())
    app.processEvents()
    app.processEvents()
    assert len(a.frage) == 1 and a.gewaehlt().kennung == "zange001"
    assert a.liste.selectedItems() == [a.liste.currentItem()]


def test_speichern_mit_entwurf_gleich_dem_stand_ist_erfolg(fenster, ordner):
    a = _ansicht(fenster)
    _name_tippen(a, "Zange neu")
    a.bib.eintrag("zange001").name = "Zange neu"                    # inzwischen gleich, ohne Meldung
    assert a.verlassen_ausfuehren("speichern") and not a.hat_entwurf
