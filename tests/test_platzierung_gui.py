# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 60: Einsätze im Bereich Schublade platzieren (Suite S51a, S51b, S52)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from conftest import schublade_belegen
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import pipeline
from werkzeugkontur import platzierung as pz
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.gui import BEREICH_EINSATZ, BEREICH_SCHUBLADE, REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_schublade import plan_bild

E = sp.EINHEIT_MM
X0, Y0 = 3.0, 20.5          # Raster der Schublade 510 × 335: 12 × 7 Einheiten ab hier


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    haupt = tmp_path / "Haupt"
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    for kennung, name, b, t in (("ratschen", "Ratschen", 2, 3), ("zangen", "Zangen", 1, 1)):
        daten = {**em.Einsatz(name=name, breite=b, tiefe=t).nach_json(), "kennung": kennung}
        (einsaetze / f"{name}.json").write_text(json.dumps(daten), encoding="utf-8")
    # Vorschaubild für die Ratschen (S74): links grün, rechts blau
    bild = QImage(200, 300, QImage.Format_ARGB32)
    bild.fill(QColor(0, 200, 0))
    for x in range(100, 200):
        for y in range(300):
            bild.setPixelColor(x, y, QColor(0, 0, 220))
    assert bild.save(str(einsaetze / "Ratschen.png"))
    return haupt


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.resize(1500, 900)
    antworten = []
    f.schublade_ansicht.frage = lambda _titel, _text: antworten.pop(0) if antworten else "verwerfen"
    f.antworten = antworten
    yield f
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    f.close()


def _offen(fenster, hoehe=100.0, anzahl=2):
    """Beispielschublade 510 × 335 mit zwei Ratschen ohne Plätze, offen im Bereich Schublade."""
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(kennung, 510.0, 335.0, hoehe)
    schublade_belegen(r, kennung, "einsatz", "ratschen", anzahl)
    pfad = r.bestand.pfade[kennung]
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["zukunft"] = {"wert": 1}
    pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    r.laden()
    assert fenster.schublade_planen(kennung)
    return fenster.schublade_ansicht, kennung


def _datei(fenster, kennung) -> dict:
    return json.loads(fenster.schubladen_ansicht.bestand.pfade[kennung].read_text(encoding="utf-8"))


def _plaetze(a, kennung="ratschen"):
    p = next(p for p in a.schublade.einsaetze if p.kennung == kennung)
    return [(x.feld, x.i, x.j, x.drehung) for x in pz.plaetze(p)]


def test_hineinziehen_rastet_dreht_und_zaehlt(fenster):
    a, _k = _offen(fenster)
    assert "Ratschen  ·  0 von 2 platziert" in a.listentexte()
    # Ziehen über der Draufsicht: der Einsatz zeigt, wo er einrastet
    a.liste_zug("ratschen", X0 + 5 * E, Y0 + 2.5 * E)
    assert a.zeichenstand.geist == ("ratschen", 0) and "Feld F1, Zelle 5, 2" in a.etikett
    assert [b.platz.i for b in a.anzeige_belegung()] == [4] and _plaetze(a) == []
    a.drehen()                                              # R während des Ziehens
    assert "90°" in a.etikett
    a.liste_zug("ratschen", None, None)                     # außerhalb der Draufsicht: nichts zu sehen
    assert a.zeichenstand.geist is None and a.anzeige_belegung() == []
    a.liste_zug("ratschen", X0 + 5 * E, Y0 + 2.5 * E)
    assert a.liste_los() == 0
    assert _plaetze(a) == [("f1", 4, 2, 90)] and a.zeichenstand.auswahl == ("einsatz", "ratschen", 0)
    assert "Ratschen  ·  1 von 2 platziert" in a.listentexte() and a.geaendert
    assert a.zeichenstand.geist is None and a.etikett == ""
    # zwei weitere: das dritte Hineinziehen erhöht die Anzahl
    assert a.ablegen_bei("ratschen", X0 + 1 * E, Y0 + 1.5 * E) == 1
    assert a.ablegen_bei("ratschen", X0 + 9 * E, Y0 + 1.5 * E) == 2
    assert a.zaehlung("ratschen") == (3, 3) and "Ratschen  ·  3 von 3 platziert" in a.listentexte()
    assert "3 von 3 platziert" in a.letzte_meldung
    a.rueckgaengig()
    assert a.zaehlung("ratschen") == (2, 2)
    a.rueckgaengig()
    a.rueckgaengig()
    assert a.zaehlung("ratschen") == (0, 2) and not a.geaendert
    # ein Einsatz, der noch nicht in der Schublade liegt, kommt mit Anzahl 1 dazu
    assert a.ablegen_bei("zangen", 100, 100) == 0 and a.zaehlung("zangen") == (1, 1)


def test_freie_felder_nehmen_nichts_an(fenster):
    a, _k = _offen(fenster)
    assert a.feld_umschalten("f1")
    assert a.ablegen_bei("ratschen", 100, 100) is None and "Gridfinity-Einsätze nur" in a.letzte_meldung
    a.liste_zug("ratschen", 100, 100)
    assert a.zeichenstand.geist is None and "Gridfinity-Einsätze nur" in a.label_status.text()
    assert a.liste_los() is None and _plaetze(a) == []
    # Feld wieder Gridfinity, platzieren, dann frei: der Platz gilt als nicht platziert und kommt zurück
    a.rueckgaengig()
    a.ablegen_bei("ratschen", 100, 100)
    a.feld_umschalten("f1")
    assert a.zaehlung("ratschen") == (0, 2) and a.belegung() == [] and a.zeichenstand.auswahl is None
    a.rueckgaengig()
    assert a.zaehlung("ratschen") == (1, 2)


def test_verschieben_drehen_raeumen_und_herausnehmen(fenster):
    a, _k = _offen(fenster)
    a.ablegen_bei("ratschen", X0 + 1 * E, Y0 + 1.5 * E)     # Zellen (0, 0) bis (1, 2)
    assert _plaetze(a) == [("f1", 0, 0, 0)]
    a.waehlen(None)
    # gegriffen links vorne in der Zelle (0, 0), gezogen um vier Einheiten nach rechts und eine nach hinten
    a.maus_druck(X0 + 10, Y0 + 10)
    assert a.zeichenstand.auswahl == ("einsatz", "ratschen", 0)
    a.maus_zug(X0 + 4 * E + 10, Y0 + E + 10)
    assert a.zeichenstand.geist == ("ratschen", 0) and _plaetze(a) == [("f1", 0, 0, 0)]
    a.maus_rechts(X0 + 4 * E + 10, Y0 + E + 10)            # Rechtsklick dreht beim Ziehen
    a.maus_los(X0 + 4 * E + 10, Y0 + E + 10)
    # der Griff dreht mit: Die gegriffene Ecke links vorne liegt nach der Drehung rechts vorne unter der Maus
    assert _plaetze(a) == [("f1", 1, 1, 90)]
    assert "Feld F1, Zelle 2, 2, 90°" in a.letzte_meldung
    a.rueckgaengig()
    assert _plaetze(a) == [("f1", 0, 0, 0)]
    # ohne Bewegung nur gewählt
    a.maus_druck(X0 + 10, Y0 + 10)
    a.maus_los(X0 + 10, Y0 + 10)
    assert _plaetze(a) == [("f1", 0, 0, 0)] and a.seiten.currentIndex() == 3
    # in ein freies Feld verschieben geht nicht
    w = a.teilen("f1", sp.X, 300)
    rechts = a.plan.wand(w).wand.b.id
    a.feld_art_setzen(rechts, sp.FREI)
    a.maus_druck(X0 + 10, Y0 + 10)
    a.maus_zug(400, 100)
    a.maus_los(400, 100)
    assert _plaetze(a) == [("f1", 0, 0, 0)] and "Gridfinity-Einsätze nur" in a.letzte_meldung
    # R über die Aktion dreht den gewählten Einsatz
    a.waehlen(("einsatz", "ratschen", 0))
    taste = next(x for x in a.sicht.actions() if x.text() == "Drehen 90°")
    taste.trigger()
    assert _plaetze(a) == [("f1", 0, 0, 90)]
    # Rechtsklick auf einen Einsatz öffnet das Kontextmenü, „Drehen 90°“ dreht ihn (Block 72)
    menues = []
    a.menue_abfrage = lambda eintraege: menues.append(eintraege) or "Drehen 90°"
    a.maus_rechts(X0 + 10, Y0 + 10)
    assert menues == [["Drehen 90°", "Im Einsatz-Designer öffnen", "Überstand vorschlagen …", "Drucken …",
                       "Platz räumen", "Aus der Schublade nehmen", "Restmaße ausblenden"]]
    assert _plaetze(a) == [("f1", 0, 0, 180)]
    # Entf räumt den Platz, die Anzahl bleibt
    a.waehlen(("einsatz", "ratschen", 0))
    entf = next(x for x in a.sicht.actions() if x.text() == "Entfernen")
    entf.trigger()
    assert _plaetze(a) == [] and a.zaehlung("ratschen") == (0, 2)
    a.rueckgaengig()
    a.waehlen(("einsatz", "ratschen", 0))
    a.knopf_heraus.click()
    assert _plaetze(a) == [] and a.zaehlung("ratschen") == (0, 1)
    a.rueckgaengig()
    assert a.zaehlung("ratschen") == (1, 2)


def test_rot_markiert_aber_erlaubt(fenster):
    a, _k = _offen(fenster, hoehe=10.0)
    a.ablegen_bei("ratschen", X0 + 1 * E, Y0 + 1.5 * E)
    a.ablegen_bei("ratschen", X0 + 2 * E, Y0 + 2.5 * E)     # überlappt um eine Spalte und zwei Zeilen
    befunde = [b.befunde for b in a.belegung()]
    assert befunde == [{pz.UEBERLAPPUNG, pz.ZU_HOCH}] * 2
    a.waehlen(("einsatz", "ratschen", 1))
    assert a.seiten.currentIndex() == 3 and not a.label_e_befunde.isHidden()
    assert a.label_e_befunde.text().startswith("Rot markiert: Überlappt einen anderen Einsatz")
    assert "2 Einsätze rot markiert" in a.label_status.text()
    assert a.label_e_groesse.text() == "2 × 3 E (83,5 × 125,5 mm)" and a.label_e_zahl.text() == "2 von 2 platziert"
    # über das Feld hinaus: eine Wand macht das Feld schmaler als die Einsätze, die Plätze bleiben
    a.innenmass_setzen(510, 335, 100)
    a.teilen("f1", sp.X, 80)                               # f1 links nur 1 Einheit breit
    assert [b.befunde for b in a.belegung()] == [{pz.AUSSERHALB, pz.WAND, pz.UEBERLAPPUNG}] * 2
    assert _plaetze(a) == [("f1", 0, 0, 0), ("f1", 1, 1, 0)]


def test_freie_flaeche_im_feld_und_im_status(fenster):
    a, _k = _offen(fenster)
    a.ablegen_bei("ratschen", X0 + 1 * E, Y0 + 1.5 * E)
    a.waehlen(("feld", "f1"))
    assert a.label_feld_frei.text() == "78 von 84 E frei"
    assert "84 ganze Einheiten, 78 frei" in a.label_status.text() and "1 Einsatz platziert" in a.label_status.text()
    a.waehlen(None)
    assert "Einsätze 1 von 2 platziert" in a.label_schublade_info.text()


def test_speichern_neu_laden_und_reiter(fenster, app):
    a, k = _offen(fenster)
    a.ablegen_bei("ratschen", X0 + 1 * E, Y0 + 1.5 * E)
    a.drehen()
    assert a.speichern() and not a.geaendert
    daten = _datei(fenster, k)
    assert daten["zukunft"] == {"wert": 1} and "plan" in daten
    assert daten["einsaetze"] == [{"plaetze": [{"feld": "f1", "zelle": [0, 0], "drehung": 90}],
                                   "kennung": "ratschen", "anzahl": 2}]
    # Reiter Schubladen: Inhalt lesend aus dem Plan, ein Exemplar platziert, eines nicht (S87), Vorschau mit Einsatz
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    r.waehlen(("schublade", k))
    assert [r.liste_inhalt.item(i).text() for i in range(r.liste_inhalt.count())] == [
        "1 × Ratschen", "1 × Ratschen · nicht platziert"]
    assert not r.label_plan.pixmap().isNull()
    # wieder im Planer: der Platz ist da
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    assert _plaetze(a) == [("f1", 0, 0, 90)] and a.zaehlung("ratschen") == (1, 2)
    # Bemerkung aus dem Reiter bleiben beim Speichern im Planer
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r.bemerkung_setzen(k, "oben links")
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    a.ablegen_bei("ratschen", X0 + 9 * E, Y0 + 1.5 * E)
    assert a.speichern()
    daten = _datei(fenster, k)
    assert daten["bemerkung"] == "oben links" and len(daten["einsaetze"][0]["plaetze"]) == 2


def test_vorschau_mit_einsaetzen_und_bild(fenster):
    a, _k = _offen(fenster)
    assert a.bild("ratschen") is not None and a.bild("zangen") is None
    a.ablegen_bei("ratschen", X0 + 1 * E, Y0 + 1.5 * E)
    plan, belegt = a.plan, a.belegung()
    ohne = plan_bild(plan, 510, 335)
    mit = plan_bild(plan, 510, 335, belegt)
    mit_bild = plan_bild(plan, 510, 335, belegt, a.bild)
    # Einsatz links vorne: Pixel in seiner Mitte (Bild: y nach unten, Rand 4 px, Maßstab knapp 1 px/mm)
    x, y = 4 + X0 + 0.5 * E, 335 - (Y0 + 1.5 * E)
    assert ohne.pixelColor(int(x), int(y)) != mit.pixelColor(int(x), int(y))
    links = mit_bild.pixelColor(int(4 + X0 + 20), int(y))
    rechts = mit_bild.pixelColor(int(4 + X0 + 64), int(y))
    assert links.green() > links.blue() and rechts.blue() > rechts.green()
    # gedreht um 90° gegen den Uhrzeigersinn: das grüne linke Ende liegt jetzt vorne (unten im Bild)
    a.drehen()
    gedreht = plan_bild(plan, 510, 335, a.belegung(), a.bild)
    b = a.belegung()[0].abdruck.fuss
    mx = 4 + (b.x0 + b.x1) / 2
    vorne = gedreht.pixelColor(int(mx), int(335 - b.y0 - 15))
    hinten = gedreht.pixelColor(int(mx), int(335 - b.y1 + 15))
    assert vorne.green() > vorne.blue() and hinten.blue() > hinten.green()


def test_im_designer_oeffnen(fenster):
    a, _k = _offen(fenster)
    a.ablegen_bei("ratschen", 100, 100)
    fenster.antworten.append("abbrechen")
    a.knopf_designer.click()
    assert fenster.bereiche.currentIndex() == BEREICH_SCHUBLADE and a.geaendert
    fenster.antworten.append("speichern")
    a.waehlen(("einsatz", "ratschen", 0))
    a.knopf_designer.click()
    assert fenster.bereiche.currentIndex() == BEREICH_EINSATZ
    assert fenster.einsatz_ansicht.pfad is not None and fenster.einsatz_ansicht.pfad.stem == "Ratschen"


def test_echtes_ziehen_aus_der_liste(fenster, app):
    a, _k = _offen(fenster)
    fenster.show()
    app.processEvents()
    liste, v = a.einsatzliste, a.sicht
    feld = liste.viewport()                                 # Mausereignisse gehen an den Viewport der Liste
    zeile = next(i for i in range(liste.count()) if liste.item(i).data(Qt.UserRole) == "ratschen")
    start = liste.visualItemRect(liste.item(zeile)).center()

    def maus(art, lokal_in, punkt_global, knopf, knoepfe):
        lokal = feld.mapFromGlobal(punkt_global) if lokal_in is None else lokal_in
        QApplication.sendEvent(feld, QMouseEvent(art, QPointF(lokal), QPointF(punkt_global), knopf, knoepfe,
                                                 Qt.NoModifier))
    ziel = v.viewport().mapToGlobal(v.mapFromScene(QPointF(X0 + 5.2 * E, a.plan.tiefe - (Y0 + 2.7 * E))))
    maus(QEvent.MouseButtonPress, start, feld.mapToGlobal(start), Qt.LeftButton, Qt.LeftButton)
    maus(QEvent.MouseMove, None, feld.mapToGlobal(start + QPoint(30, 0)), Qt.NoButton, Qt.LeftButton)
    assert liste.zieht and a.zeichenstand.geist is None
    maus(QEvent.MouseMove, None, ziel, Qt.NoButton, Qt.LeftButton)
    assert a.zeichenstand.geist == ("ratschen", 0)
    QTest.keyClick(liste, Qt.Key_R)
    maus(QEvent.MouseMove, None, ziel, Qt.NoButton, Qt.LeftButton)
    maus(QEvent.MouseButtonRelease, None, ziel, Qt.LeftButton, Qt.NoButton)
    assert not liste.zieht and _plaetze(a) == [("f1", 4, 2, 90)]


def test_prueffbild(fenster, app, tmp_path):
    a, _k = _offen(fenster, hoehe=60.0)
    w = a.teilen("f1", sp.X, 300)
    rechts = a.plan.wand(w).wand.b.id
    a.feld_art_setzen(rechts, sp.FREI)
    a.ablegen_bei("ratschen", X0 + 1 * E, Y0 + 1.5 * E)
    a.ablegen_bei("ratschen", X0 + 3 * E, Y0 + 1.5 * E, 90)
    a.ablegen_bei("zangen", X0 + 3.5 * E, Y0 + 1.5 * E)     # überlappt die gedrehte Ratsche
    a.waehlen(("einsatz", "ratschen", 1))
    fenster.show()
    app.processEvents()
    pfad = tmp_path / "platzierung.png"
    assert fenster.grab().save(str(pfad))
    ziel = os.environ.get("PRUEFBILD_ORDNER")
    if ziel:
        fenster.grab().save(os.path.join(ziel, "platzierung.png"))
    assert a.label_titel.text() == "RATSCHEN"
