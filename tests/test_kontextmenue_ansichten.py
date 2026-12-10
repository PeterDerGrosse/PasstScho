# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 79: Rechtsklickmenüs im Einsatz-Designer, in der 3D-Vorschau und im Planer (Lastenheft der Suite S88)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from conftest import schublade_belegen
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gui_kontextmenue as km
from werkzeugkontur import pipeline
from werkzeugkontur import schubladenplan as sp
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, REITER_SCHUBLADEN, Hauptfenster
from werkzeugkontur.gui_einsatz import ROLLE_ID, ROLLE_KENNUNG
from werkzeugkontur.netz3d import Netz

E = sp.EINHEIT_MM
X0, Y0 = 3.0, 20.5          # Raster der Schublade 510 × 335: 12 × 7 Einheiten ab hier


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    daten = {**em.Einsatz(name="Ratschen", breite=2, tiefe=3).nach_json(), "kennung": "ratschen"}
    (einsaetze / "Ratschen.json").write_text(json.dumps(daten), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(haupt)
    f.resize(1500, 900)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    yield f
    f.schublade_ansicht.frage = lambda _titel, _text: "verwerfen"
    f.close()
    # Block 107: zerstören statt nur verstecken. Signal-Lambdas halten das Fenster sonst bis Programmende am Leben,
    # in der vollen Suite Hunderte unsichtbare Hauptfenster samt Szenen und 3D-Ansicht.
    f.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def _abfrage(ansicht, wahl=None):
    menues = []
    ansicht.menue_abfrage = lambda texte: menues.append(texte) or wahl
    return menues


def _maus(view, art, punkt, knopf, gedrueckt):
    ereignis = QMouseEvent(art, QPointF(punkt), view.mapToGlobal(QPointF(punkt)), knopf, gedrueckt, Qt.NoModifier)
    QApplication.sendEvent(view, ereignis)


def _rechtsklick(view, start, ende=None):
    """Rechte Maus drücken, optional ziehen, loslassen (Viewport der Draufsicht oder 3D-Widget)."""
    ende = start if ende is None else ende
    _maus(view, QEvent.MouseButtonPress, start, Qt.RightButton, Qt.RightButton)
    if ende != start:
        _maus(view, QEvent.MouseMove, (QPointF(start) + QPointF(ende)) / 2, Qt.NoButton, Qt.RightButton)
        _maus(view, QEvent.MouseMove, ende, Qt.NoButton, Qt.RightButton)
    _maus(view, QEvent.MouseButtonRelease, ende, Qt.RightButton, Qt.NoButton)


# Einsatz-Designer

@pytest.fixture
def designer(fenster, app):
    fenster.show()
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 3)
    a.ids = (a.hinzufuegen("stab", 0.0, -25.0), a.hinzufuegen("klotz", 0.0, 25.0))
    app.processEvents()
    return a


WERKZEUG = ["Drehen 90° links", "Drehen 90° rechts", "Spiegeln", "Duplizieren", "Auf Standard",
            "Als Standard des Werkzeugs speichern", "Schnittlinie zeichnen", "Entfernen"]


def test_designer_werkzeug_mit_maus(designer, app):
    a = designer
    stab, klotz = a.ids
    v = a.draufsicht
    a.waehlen(klotz)
    menues = _abfrage(a, "Spiegeln")
    punkt = v.mapFromScene(QPointF(30.0, 25.0))                     # auf dem Stab (y nach unten in der Szene)
    _rechtsklick(v.viewport(), punkt)
    app.processEvents()
    assert a.gewaehlt == stab and menues[-1] == WERKZEUG            # Rechtsklick wählt das Werkzeug zuerst
    assert a.einsatz.platzierung(stab).gespiegelt                    # wie der Knopf „Spiegeln“
    a.knopf_spiegeln.click()
    assert not a.einsatz.platzierung(stab).gespiegelt
    # mit Ziehen kein Menü
    n = len(menues)
    _rechtsklick(v.viewport(), punkt, QPointF(punkt) + QPointF(40, 0))
    app.processEvents()
    assert len(menues) == n
    # Kürzel stehen im Menü
    assert ("Spiegeln", True, "S") in km.letztes_menue and any(e and e[0] == "Entfernen" and e[2]
                                                               for e in km.letztes_menue)


def test_designer_mehrfachauswahl_zeigt_nur_gemeinsames(designer, app):
    a = designer
    stab, klotz = a.ids
    for item in a.items.values():
        item.setSelected(True)
    app.processEvents()
    assert sorted(a._ziel_ids()) == sorted([stab, klotz])
    menues = _abfrage(a)
    _rechtsklick(a.draufsicht.viewport(), a.draufsicht.mapFromScene(QPointF(30.0, 25.0)))
    app.processEvents()
    # Ausrichten und Verteilen bei mehreren im Untermenü „Ausrichten“ (Block 128, S96)
    aus = "Ausrichten › "
    assert menues[-1] == ["Drehen 90° links", "Drehen 90° rechts", "Spiegeln", "Duplizieren", aus + "Links bündig",
                          aus + "Rechts bündig", aus + "Oben bündig", aus + "Unten bündig",
                          aus + "Mitten auf gleiche Höhe", aus + "Mitten übereinander",
                          aus + "Waagrecht gleichmäßig verteilen", aus + "Senkrecht gleichmäßig verteilen",
                          "Gruppieren", "Entfernen"]                     # Gruppieren seit Block 141 Spur B
    assert sorted(a._ziel_ids()) == sorted([stab, klotz])            # Rechtsklick auf ein gewähltes behält alle
    _abfrage(a, "Drehen 90° links")
    a.draufsicht_menue(a.draufsicht.mapFromScene(QPointF(30.0, 25.0)))
    assert a.einsatz.platzierung(stab).drehung_grad == 90.0 and a.einsatz.platzierung(klotz).drehung_grad == 90.0


def test_designer_elemente_und_leere_flaeche(designer, app):
    a = designer
    stab, _klotz = a.ids
    v = a.draufsicht
    # Griffmulde, Form, Text: Menü des Elements, Entfernen löst die gemeinsame Aktion aus
    mulde = a.mulde_anlegen((60.0, -25.0), (60.0, -25.0))
    form = a.form_anlegen(em.FORM_KREIS, (-60.0, 0.0), 10.0)
    text = a.text_anlegen((-60.0, 40.0), "AB")
    app.processEvents()
    menues = _abfrage(a)
    a.menue_aktionen(("mulde", mulde))
    assert a.mulde_gewaehlt == mulde
    for art, id, erwartet in (("mulde", mulde, ["Tiefe zurücksetzen", "Entfernen"]), ("form", form, ["Entfernen"]),
                              ("text", text, ["Entfernen"])):
        menues = _abfrage(a, "Entfernen")
        km.zeigen(v, a.menue_aktionen((art, id)), a.menue_abfrage)
        assert menues[-1] == erwartet, art
    assert a.mulden_liste == [] and a.einsatz.formen == [] and not a.einsatz.beschriftungen
    # Treffer per Maus: auf dem Werkzeug „tasche“, daneben die leere Fläche
    assert v.element_unter(v.mapFromScene(QPointF(30.0, 25.0))) == ("tasche", stab)
    leer = v.mapFromScene(QPointF(-75.0, -55.0))
    assert v.element_unter(leer) is None
    menues = _abfrage(a)
    _rechtsklick(v.viewport(), leer)
    app.processEvents()
    assert menues[-1] == ["Griffmulde setzen", "Kreis aufziehen", "Rechteck aufziehen", "Langloch aufziehen",
                          "Sechskant aufziehen", "Text setzen", "Data-Matrix-Code setzen", "Schnittlinie zeichnen",
                          "Anordnen", "Fotos zeigen", "Alles auswählen", "Standard-Bin …", "Als Standard setzen …",
                          "Speichern", "Drucken …", "Exportieren …",
                          "PDF 1:1 …", "Kopie exportieren …", "Rückgängig", "Wiederholen"]
    # Rückgängig aus dem Menü ist die Aktion des Hauptfensters
    n = len(a.einsatz.beschriftungen)
    _abfrage(a, "Rückgängig")
    a.draufsicht_menue(leer)
    assert len(a.einsatz.beschriftungen) == n + 1
    # Speichern aus dem Menü ist die Aktion von Strg+S und dem Knopf
    gespeichert = []
    a.speichern = lambda *args: gespeichert.append("menü")
    _abfrage(a, "Speichern")
    a.draufsicht_menue(leer)
    a.knopf_speichern.click()
    assert gespeichert == ["menü", "menü"]


def test_designer_oeffnung_fase(designer, app):
    a = designer
    stab, _klotz = a.ids
    o = em.oeffnung_suchen(a.oeffnungen_liste, stab)
    menues = _abfrage(a)
    aktionen = a.menue_aktionen(("oeffnung", o.kennung))
    assert [x.text() for x in aktionen] == ["Fase …", "Fase auf Standard"]
    assert [x.kennung for x in a.oeffnungen_gewaehlt] == [o.kennung]
    a.feld_oeffnung_fase.setValue(2.0)
    assert a.einsatz.platzierung(stab).fase_mm == 2.0
    _abfrage(a, "Fase auf Standard")
    km.zeigen(a.draufsicht, a.menue_aktionen(("oeffnung", o.kennung)), a.menue_abfrage)
    assert a.einsatz.platzierung(stab).fase_mm is None               # wie der Knopf „Auf Standard“
    assert menues == []


def test_3d_rechtsklick_ohne_ziehen_oeffnet_menue(designer, app):
    a = designer
    stab, _klotz = a.ids
    ansicht3d = a.vorschau.ansicht
    oben = em.schale(a.einsatz, a.taschen_liste).oberkante_mm
    ansicht3d.resize(400, 300)
    ansicht3d.netz = Netz(np.array([[-100, -100, oben], [100, -100, oben], [100, 100, oben], [-100, 100, oben]],
                                   np.float32), np.array([[0, 1, 2], [0, 2, 3]], np.uint32))
    ansicht3d.kamera.seitenverhaeltnis = 400 / 300
    ansicht3d.kamera.einpassen(np.array([-100, -100, 0]), np.array([100, 100, oben]))
    gemeldet = []
    ansicht3d.rechtsklick.connect(gemeldet.append)
    menues = _abfrage(a)
    _rechtsklick(ansicht3d, QPointF(200, 150))
    assert len(gemeldet) == 1 and gemeldet[0][2] == pytest.approx(oben, abs=1e-3)
    assert menues[-1][0] == "Griffmulde setzen"                      # Mitte der Platte: keine Kante, leere Fläche
    # Ziehen schwenkt, kein Menü
    _rechtsklick(ansicht3d, QPointF(200, 150), QPointF(260, 180))
    assert len(gemeldet) == 1 and len(menues) == 1
    # Treffer an der Kante einer Öffnung: Menü der Öffnung, sie wird gewählt
    o = em.oeffnung_suchen(a.oeffnungen_liste, stab)
    u = o.umrisse[0][0]
    i = int(np.argmax(np.linalg.norm(np.roll(u, -1, axis=0) - u, axis=1)))
    m = (u[i] + u[(i + 1) % len(u)]) / 2
    a._vorschau_rechtsklick((float(m[0]), float(m[1]), oben - 0.2))
    assert menues[-1] == ["Fase …", "Fase auf Standard"] and [x.kennung for x in a.oeffnungen_gewaehlt] == [o.kennung]
    a._vorschau_rechtsklick(None)                                    # kein Treffer im Netz
    assert menues[-1][0] == "Griffmulde setzen"


# Planer

@pytest.fixture
def planer(fenster):
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    kennung = r.neue_schublade("Werkstatt", 1)
    r.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
    schublade_belegen(r, kennung, "einsatz", "ratschen", 1)
    assert fenster.schublade_planen(kennung)
    a = fenster.schublade_ansicht
    assert a.ablegen_bei("ratschen", X0 + E, Y0 + 1.5 * E) is not None
    return a


def test_planer_einsatz_wand_feld_leer(planer):
    a = planer
    menues = _abfrage(a)
    a.maus_rechts(X0 + 10, Y0 + 10)
    assert menues[-1] == ["Drehen 90°", "Im Einsatz-Designer öffnen", "Überstand vorschlagen …", "Drucken …",
                          "Platz räumen", "Aus der Schublade nehmen", "Restmaße ausblenden"]
    assert ("Drehen 90°", True, "R") in km.letztes_menue
    # Platz räumen über das Menü = Knopf „Platz räumen“ = Entf
    _abfrage(a, "Platz räumen")
    a.maus_rechts(X0 + 10, Y0 + 10)
    assert all(b.kennung != "ratschen" for b in a.belegung()) and a.zaehlung("ratschen") == (0, 1)
    a.rueckgaengig()
    # Feld mit Kachel: Art, Ausrichtung je Achse, Trennwände, Drucken, Grundplatten
    menues = _abfrage(a)
    a.maus_rechts(X0 + E * 9, Y0 + E * 5)
    assert a.zeichenstand.auswahl[0] == "feld"
    assert menues[-1] == ["Feld Gridfinity", "Feld frei", "Raster bündig links", "Raster mittig (links–rechts)",
                          "Raster bündig rechts", "Raster bündig vorne", "Raster mittig (vorne–hinten)",
                          "Raster bündig hinten", "Wand senkrecht hier", "Wand waagrecht hier", "Drucken …",
                          "Grundplatten exportieren …"]
    feld = a.zeichenstand.auswahl[1]
    _abfrage(a, "Raster bündig rechts")
    a.maus_rechts(X0 + E * 9, Y0 + E * 5)
    assert a.plan.feld(feld).feld.ausrichtung[sp.X] == sp.ENDE
    # nah an der Kante zusätzlich „Bündig an dieser Kante“
    menues = _abfrage(a, "Bündig an dieser Kante")
    lage = a.plan.feld(feld)
    a.maus_rechts(lage.rechteck.x0 + 3.0, (lage.rechteck.y0 + lage.rechteck.y1) / 2)
    assert "Bündig an dieser Kante" in menues[-1]
    assert a.plan.feld(feld).feld.ausrichtung[sp.X] == sp.ANFANG
    # Wand: Lage und Entfernen
    wand = a.teilen(feld, sp.X, 400.0)
    w = a.plan.wand(wand).wand
    menues = _abfrage(a, "Wand entfernen")
    a.maus_rechts(w.pos, (lage.rechteck.y0 + lage.rechteck.y1) / 2 + 30.0)
    assert menues[-1] == ["Lage der Wand …", "Wand entfernen"]
    assert a.plan.wand(wand) is None
    # außerhalb der Felder: Aktionen der Schublade samt Rückgängig des Hauptfensters
    menues = _abfrage(a)
    a.maus_rechts(-50.0, -50.0)
    assert menues[-1] == ["Grundplatten exportieren …", "Druckauftrag erstellen …", "Stückliste anzeigen …",
                          "Speichern", "Rückgängig", "Wiederholen"]


def test_planer_rechtsklick_mit_maus_und_beim_ziehen(planer, app):
    a = planer
    menues = _abfrage(a, None)
    a.sicht.show()
    app.processEvents()
    # beim Ziehen dreht der Rechtsklick und zeigt kein Menü
    a.maus_druck(X0 + 10, Y0 + 10)
    a.maus_zug(X0 + E * 3, Y0 + 10)
    assert a.maus_rechts(X0 + E * 3, Y0 + 10) == "Drehen 90°" and menues == []
    a.maus_los(X0 + E * 3, Y0 + 10)
    # ohne Ziehen das Menü, auch über das Mausereignis der Draufsicht
    a.maus_rechts(X0 + E * 9, Y0 + E * 5)
    assert len(menues) == 1


def test_designer_vorrat_und_tabelle(designer):
    a = designer
    stab, klotz = a.ids
    item = next(a.vorrat.item(i) for i in range(a.vorrat.count()) if a.vorrat.item(i).data(ROLLE_KENNUNG) == "klotz")
    menues = _abfrage(a, "Hinzufügen")
    a.vorrat_menue(item)
    assert menues[-1] == ["Hinzufügen"] and len(a.einsatz.werkzeuge) == 3     # wie der Knopf „Hinzufügen“
    zeile = next(i for i in range(a.tabelle.rowCount()) if a.tabelle.item(i, 0).data(ROLLE_ID) == klotz)
    menues = _abfrage(a)
    a.tabelle_menue(zeile)
    assert menues[-1] == WERKZEUG and a.gewaehlt == klotz
