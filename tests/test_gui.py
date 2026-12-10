# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 7: Oberfläche ohne Bildschirm (QT_QPA_PLATFORM=offscreen)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import ezdxf
import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget

from werkzeugkontur.geometrie import Darstellung
from werkzeugkontur.gui import Hauptfenster, einstellungen_laden, einstellungen_speichern
from werkzeugkontur import pipeline, verfeinerung
from werkzeugkontur.pipeline import Einstellungen, Stufe, punkt_im_werkzeug
from werkzeugkontur.bausteine import ROLLE_NAME
from werkzeugkontur.uebernahme import namensvorschlag


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _ohne_feinabgleich(bild, maske, *_args):
    """Identität statt GrabCut, damit die Oberflächentests nicht je Feinabgleich eine Sekunde warten."""
    return maske


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", _ohne_feinabgleich)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    yield f
    f.close()


def test_fenster_startet_leer(fenster):
    # Block 146: Name und Version; genau der Anzeigename aus main, sonst hängt Qt ihn an („… - PasstScho 0.8.0“)
    from werkzeugkontur import __version__, programm
    assert fenster.windowTitle() == f"PasstScho {__version__}" == programm.titel()
    import inspect

    from werkzeugkontur import gui
    assert "setApplicationDisplayName(programm.titel())" in inspect.getsource(gui.main)
    assert not fenster.knopf_export.isEnabled()
    assert fenster.liste_werkzeuge.count() == 0


# Jedes Bedienelement der alten Oberfläche muss im neuen Aufbau erreichbar bleiben (Abnahme Oberfläche).
ALTE_BEDIENELEMENTE = [
    "knopf_oeffnen", "auswahl_referenz", "schalter_quadrat", "feld_quadrat", "knopf_quadrat",
    "label_quadrat", "label_entzerrung", "regler_empfindlichkeit", "feld_luecken",
    "schalter_helligkeit", "knopf_pipette", "bereichsleiste", "label_helligkeit", "schalter_innen",
    "knopf_uebertragen", "knopf_erkennung", "feld_toleranz", "feld_offset",
    "radio_polygon", "radio_geometrie",
    "liste_werkzeuge", "knopf_export", "feld_pinsel",
]


def test_alle_bedienelemente_erreichbar(fenster, beispielbild_kopie, app):
    """Jedes alte Bedienelement ist in einem Zustand der Schritte sichtbar. Seit Block 114 ist immer nur ein Schritt
    offen (UI6): geprüft wird je Schritt, nicht mehr alle gleichzeitig."""
    from werkzeugkontur.entzerrung import Referenz
    from werkzeugkontur.gui import Modus
    fenster.resize(1440, 900)
    fenster.show()
    fenster.bild_laden(beispielbild_kopie)
    fenster.auswahl_referenz.setCurrentIndex(fenster.auswahl_referenz.findData(Referenz.QUADRAT))
    fenster._regler_aus_einstellungen()
    fenster.modus_setzen(Modus.PINSEL)                          # Pinselgröße schwebt über dem Bild
    gesehen = set()
    for abschnitt in fenster.abschnitte:                        # Akkordeon: einer offen, die anderen zu
        if not abschnitt.aufgeklappt:
            abschnitt.kopf.click()
        assert [a.aufgeklappt for a in fenster.abschnitte].count(True) == 1 and abschnitt.aufgeklappt
        if abschnitt is fenster.gruppe_erkennung and not fenster.gruppe_erweitert.aufgeklappt:
            fenster.knopf_erweitert.click()                     # „Erweiterte Einstellungen“
        app.processEvents()
        gesehen |= {name for name in ALTE_BEDIENELEMENTE if getattr(fenster, name).isVisible()}
    assert sorted(set(ALTE_BEDIENELEMENTE) - gesehen) == []
    # Werkzeuge, Rückgängig/Wiederholen, Zurücksetzen, Korrekturen anzeigen und F5 hängen an Aktionen
    for aktion in (fenster.aktion_rueckgaengig, fenster.aktion_wiederholen, fenster.aktion_zuruecksetzen,
                   fenster.aktion_korrekturen_zeigen, fenster.aktion_erkennung, *fenster.modus_aktionen.values()):
        assert any(w.isVisible() for w in aktion.associatedObjects() if hasattr(w, "isVisible")) \
            or not aktion.shortcut().isEmpty()
    assert fenster.aktion_erkennung.shortcut().toString() == "F5"
    # Zugeklappt bleiben die Werte erhalten, und der Zustand des Akkordeons wird gemerkt
    fenster.gruppe_kontur.kopf.click()
    assert not fenster.feld_toleranz.isVisible() and fenster.extra["abschnitte_offen"][2] is False
    fenster.gruppe_massstab.kopf.click()
    assert fenster.extra["abschnitte_offen"] == [True, False, False]
    # Tastatur: Knöpfe nehmen den Fokus per Tab (sichtbarer Rahmen), nicht per Mausklick
    assert fenster.knopf_export.focusPolicy() == Qt.TabFocus


def test_inspektor_fest_und_nichts_zu_breit(fenster, beispielbild_kopie, app):
    """Block 114 (UI1, UI5): Inspektor fest 380 px statt ziehbarem Teiler; in keinem Zustand ist der Inhalt breiter
    (Start, jeder Schritt offen mit aufgeklappten Gruppen, Werkzeug gewählt, langer Name beim Ersetzen). Bei
    kleinem Fenster scrollt der Inhalt, die Fußleiste bleibt stehen."""
    from werkzeugkontur.bausteine import inhalt_breite_ok
    insp = fenster.inspektor_erfassung
    fenster.resize(1440, 900)
    fenster.show()
    app.processEvents()
    assert insp.width() == 380 and inhalt_breite_ok(insp)                # Start ohne Bild
    fenster.bild_laden(beispielbild_kopie)
    for i in range(3):
        fenster._schritt_oeffnen(i)
        app.processEvents()
        assert inhalt_breite_ok(insp), f"Schritt {i + 1} zu breit"
    fenster.werkzeug_auswaehlen(0)
    fenster.ersetzen_ziel = "x"
    fenster._ersetzen_name = lambda: "Sehr langer Name eines Werkzeugs mit Katalognummer 1234-5678-90"
    fenster._ersetzen_anzeigen()
    app.processEvents()
    assert fenster.knopf_bibliothek.text().startswith("Ersetzt Sehr langer")
    assert inhalt_breite_ok(insp) and insp.width() == 380
    fenster.resize(1100, 700)
    fenster._schritt_oeffnen(1)
    fenster._erweitert_umschalten(True)
    app.processEvents()
    assert insp.scroll.verticalScrollBar().maximum() > 0                # Inhalt scrollt
    assert insp.koerper.minimumSizeHint().width() <= insp.scroll.viewport().width()   # nichts abgeschnitten
    assert fenster.knopf_export.isVisible() and fenster.knopf_bibliothek.isVisible()  # Fußleiste bleibt
    assert "panel_breite" not in fenster.extra


def test_schritte_exklusiv_und_startzustand(app, tmp_path, beispielbild_kopie):
    """Block 114 (UI6): Ohne Bild ist „Maßstab“ offen (Bezug vorab wählbar), Erkennung und Kontur sind gesperrt mit
    „nach dem Öffnen“; das wird nicht gemerkt. Mit Bild öffnet der gemerkte Schritt; ein alter Stand mit mehreren
    offenen Schritten öffnet nur einen."""
    datei = tmp_path / "e.json"
    einstellungen_speichern(Einstellungen(), {"abschnitte_offen": [True, True, True]}, datei)
    f = Hauptfenster(einstellungsdatei=datei)
    try:
        assert [a.aufgeklappt for a in f.abschnitte] == [True, False, False]
        assert not f.gruppe_erkennung.isEnabled() and not f.gruppe_kontur.isEnabled()
        assert f.gruppe_erkennung.label_info.text() == "nach dem Öffnen"
        assert f.auswahl_referenz.isEnabled()
        assert f.extra["abschnitte_offen"] == [True, True, True]         # der Startzustand merkt nichts
        f.bild_laden(beispielbild_kopie)
        assert [a.aufgeklappt for a in f.abschnitte] == [False, True, False]
        assert f.gruppe_erkennung.isEnabled() and f.gruppe_erkennung.graphicsEffect() is None
        f.gruppe_kontur.kopf.click()
        assert [a.aufgeklappt for a in f.abschnitte] == [False, False, True]
        assert f.extra["abschnitte_offen"] == [False, False, True]
        assert not f.gruppe_erweitert.aufgeklappt and f.gruppe_erweitert.kurzfassung()
    finally:
        f.close()


def test_haken_der_gewaehlten_karte_klickbar(fenster, beispielbild_kopie, app):
    """Review F1 (Block 114): Die gewählte Karte ist höher (Namensfeld). Der Klick auf den gemalten Haken schaltet den
    Export um, ein Klick in die Lücke zwischen Haken und Namensfeld nicht."""
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from werkzeugkontur.bausteine import WerkzeugKarte
    fenster.resize(1440, 900)
    fenster.show()
    fenster.bild_laden(beispielbild_kopie)
    fenster.liste_werkzeuge.setCurrentRow(0)
    app.processEvents()
    liste = fenster.liste_werkzeuge
    assert liste.karte.feld_zeile == 0 and fenster.feld_werkzeugname.isVisible()
    r = liste.visualItemRect(liste.item(0))
    # im Expertenmodus (Testvorgabe) mit den Ebenenzeilen (Block 144)
    ebenen = liste.karte.ebenen_hoehe(liste.model().index(0, 0))
    assert ebenen > 0
    assert r.height() == WerkzeugKarte.HOEHE + WerkzeugKarte.ABSTAND + liste.karte.FELD + ebenen
    fenster.inspektor_erfassung.scroll.ensureWidgetVisible(liste)
    app.processEvents()
    x = r.left() + 14 + 12                                       # Mitte des gemalten Hakens
    mitte = r.top() + (WerkzeugKarte.HOEHE - 1) // 2
    aktiv = fenster.ergebnis.werkzeuge[0].werkzeug.aktiv
    QTest.mouseClick(liste.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x, mitte))
    app.processEvents()
    assert fenster.ergebnis.werkzeuge[0].werkzeug.aktiv is (not aktiv)
    QTest.mouseClick(liste.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(x, mitte + 22))   # Lücke darunter
    app.processEvents()
    assert fenster.ergebnis.werkzeuge[0].werkzeug.aktiv is (not aktiv)


def test_export_mit_echtem_dialog(fenster, beispielbild_kopie, tmp_path, app):
    """Review (Block 114): der echte Export-Dialog ohne monkeypatch bis zu den geschriebenen Dateien."""
    from PySide6.QtCore import QTimer
    from werkzeugkontur import gui_exportdialog as ed
    fenster.bild_laden(beispielbild_kopie)
    gesehen = []

    def bedienen():
        dialog = fenster.findChild(ed.ExportDialog)
        gesehen.append(dialog)
        dialog.feld_ordner.setText(str(tmp_path / "aus"))
        dialog.feld_name.setText("Zange 1.5")
        dialog.haekchen["svg"].setChecked(True)
        dialog.knopf_export.click()

    QTimer.singleShot(0, bedienen)
    pfade = fenster.export_dialog()
    assert gesehen and gesehen[0] is not None
    assert [p.name for p in pfade] == ["Zange 1.5.dxf", "Zange 1.5.svg"] and all(p.is_file() for p in pfade)
    assert len(ezdxf.readfile(pfade[0]).modelspace().query("LWPOLYLINE")) == 1
    assert "<svg" in pfade[1].read_text(encoding="utf-8")
    assert fenster.einst.dxf_exportieren and fenster.einst.svg_exportieren
    assert fenster.extra["export_erfassung"]["formate"] == ["dxf", "svg"]


def test_startflaeche_ziehen_und_ablegen(fenster, beispielbild_kopie, tmp_path, app):
    """Block 114 (UI6): Ohne Bild liegt die Öffnen-Fläche über der Bildfläche. Eine gezogene Bilddatei hebt sie
    hervor (QFrame#ablageflaeche[aktiv]) und wird beim Ablegen geöffnet; andere Dateien werden abgewiesen."""
    from PySide6.QtCore import QMimeData, QPoint, QPointF, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent
    fenster.resize(1440, 900)
    fenster.show()
    app.processEvents()
    start = fenster.startflaeche
    assert start.isVisible() and start.geometry() == fenster.bildflaeche.rect()
    assert fenster.ablageflaeche.objectName() == "ablageflaeche" and fenster.knopf_ablage_oeffnen.isVisible()
    assert not fenster._zoomleiste.isVisible()

    def mime(pfad):
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(str(pfad))])
        return m

    text = tmp_path / "notiz.txt"
    text.write_text("x", encoding="utf-8")
    daten_text = mime(text)                                      # Referenz halten: das Ereignis besitzt sie nicht
    falsch = QDragEnterEvent(QPoint(20, 20), Qt.CopyAction, daten_text, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(start, falsch)
    assert not falsch.isAccepted() and fenster.ablageflaeche.property("aktiv") == "false"

    daten = mime(beispielbild_kopie)
    ziehen = QDragEnterEvent(QPoint(20, 20), Qt.CopyAction, daten, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(start, ziehen)
    assert ziehen.isAccepted() and fenster.ablageflaeche.property("aktiv") == "true"
    QApplication.sendEvent(start, QDragLeaveEvent())
    assert fenster.ablageflaeche.property("aktiv") == "false"
    QApplication.sendEvent(start, QDragEnterEvent(QPoint(20, 20), Qt.CopyAction, daten, Qt.LeftButton, Qt.NoModifier))
    ablegen = QDropEvent(QPointF(20, 20), Qt.CopyAction, daten, Qt.LeftButton, Qt.NoModifier)
    QApplication.sendEvent(start, ablegen)
    app.processEvents()
    assert ablegen.isAccepted() and fenster.vorbereitet is not None
    assert fenster.vorbereitet.pfad == beispielbild_kopie.absolute()
    assert not start.isVisible() and fenster._zoomleiste.isVisible()
    assert fenster.ablageflaeche.property("aktiv") == "false"


def test_mausrad_zoomt_um_die_mausposition_vorschau(fenster, beispielbild_kopie, app):
    """Block 97b: Vorschau der Erfassung; der Zoom-Knopf zeigt weiter den Maßstab."""
    from conftest import rad_zoom_pruefen
    fenster.resize(1200, 800)
    fenster.show()
    assert fenster.bild_laden(beispielbild_kopie)
    app.processEvents()
    rad_zoom_pruefen(fenster.vorschau, app)
    assert fenster.knopf_zoom.text() == f"{fenster.vorschau.transform().m11() * 100:.0f} %"


def test_bild_laden_und_anzeigen(fenster, beispielbild_kopie):
    assert fenster.bild_laden(beispielbild_kopie)
    assert fenster.ergebnis is not None
    assert fenster.liste_werkzeuge.count() == 1
    assert "mm" in fenster.label_quadrat.text()
    assert "Gridfinity 6 × 2" in fenster.liste_werkzeuge.item(0).text()
    assert fenster.knopf_export.isEnabled()
    # Vorschau enthält Bild, Quadrat, Beschriftungen und die Kontur
    assert len(fenster.vorschau.szene.items()) >= 4


def test_regler_rechnen_live_gedrosselt(fenster, beispielbild_kopie, app, monkeypatch):
    from PySide6.QtTest import QTest
    from werkzeugkontur import verlauf
    monkeypatch.setattr(verlauf, "VERSCHMELZEN_SEKUNDEN", 30.0)    # langsame Rechner: Zug bleibt ein Zug
    fenster.bild_laden(beispielbild_kopie)
    # Ohne "Umriss vereinfachen": Mit 5 mm, Offset 0,5 mm und ohne Feinabgleich schneidet sich der
    # Geometrie-Fit an einer Kehle selbst und fällt aufs Polygon zurück (AUFGABEN.md, Offen für später).
    fenster.feld_umriss.setValue(0.0)
    fenster.erkennung_starten()
    assert not fenster.veraltet and fenster.knopf_erkennung.isEnabled()
    laenge_vorher = fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm
    fenster.feld_offset.setValue(1.0)
    assert fenster.veraltet and fenster.rechentimer.isActive()
    assert fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm == laenge_vorher   # erst nach der Drosselung
    schritte = len(fenster.verlauf._zurueck)
    QTest.qWait(400)                                                              # Timer feuert von selbst
    assert not fenster.veraltet and not fenster.rechentimer.isActive()
    assert fenster.ergebnis.stufe is Stufe.GROB and fenster.feintimer.isActive()  # grob, fein folgt
    assert "· grob" in fenster.liste_werkzeuge.item(0).text()
    assert abs(fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm - laenge_vorher - 2.0) < 0.2
    QTest.qWait(400)                                                              # 300 ms Stillstand: fein
    assert fenster.ergebnis.stufe is Stufe.FEIN and not fenster.feintimer.isActive()
    assert "grob" not in fenster.liste_werkzeuge.item(0).text()
    assert len(fenster.verlauf._zurueck) == schritte                              # kein eigener Verlaufsschritt
    fenster.feld_offset.setValue(0.75)                                            # Reglerzug verschmilzt weiter
    assert len(fenster.verlauf._zurueck) == schritte
    fenster.feld_offset.setValue(0.5)
    fenster.erkennung_starten()                                                   # Knopf rechnet sofort fein
    assert not fenster.rechentimer.isActive() and not fenster.feintimer.isActive()
    assert fenster.ergebnis.stufe is Stufe.FEIN
    assert abs(fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm - laenge_vorher - 1.0) < 0.2
    fenster.radio_polygon.setChecked(True)
    fenster.knopf_erkennung.click()
    assert fenster.einst.darstellung is Darstellung.POLYGON
    assert fenster.ergebnis.werkzeuge[0].kontur.anzahl_boegen == 0
    fenster.radio_geometrie.setChecked(True)
    fenster.knopf_erkennung.click()
    assert fenster.einst.darstellung is Darstellung.GEOMETRIE
    assert fenster.ergebnis.werkzeuge[0].kontur.anzahl("gerade") >= 1


def test_regler_bewegt_stoppt_feinabgleich(fenster, beispielbild_kopie, app):
    from PySide6.QtTest import QTest
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.ergebnis.stufe is Stufe.GROB and fenster.feintimer.isActive()
    fenster.feld_offset.setValue(1.0)                       # Regler bewegt: kein Feinabgleich auf altem Stand
    assert not fenster.feintimer.isActive() and fenster.rechentimer.isActive()


def test_feinabgleich_laesst_meldung_stehen(fenster, beispielbild_kopie, app):
    from PySide6.QtTest import QTest
    fenster.bild_laden(beispielbild_kopie)
    fenster.statusBar().showMessage("Rückgängig: Regler.")
    QTest.qWait(400)
    assert fenster.ergebnis.stufe is Stufe.FEIN
    assert fenster.statusBar().currentMessage() == "Rückgängig: Regler."
    assert "grob" not in fenster.gruppe_erkennung.label_info.text()


def test_ausschluss_folgt_dem_werkzeug(fenster, beispielbild_kopie, monkeypatch):
    """Der Feinabgleich ändert die Reihenfolge der Werkzeuge: der Ausschluss bleibt am Werkzeug, nicht am Index."""
    import cv2
    fenster.bild_laden(beispielbild_kopie)
    assert "· grob" in fenster.gruppe_erkennung.label_info.text()
    k = fenster.vorbereitet.korrektur
    from werkzeugkontur.korrektur import Ziel
    k.lasso([(300, 300), (600, 300), (600, 500), (300, 500)], Ziel.WERKZEUG)   # zweites, kleines Werkzeug
    fenster.neu_rechnen()
    assert len(fenster.ergebnis.werkzeuge) == 2
    fenster.werkzeug_umschalten(1, False)                                        # das kleine ausschließen

    def grosses_wird_klein(bild, maske, werkzeuge, *_args):
        neu = np.zeros_like(maske)
        neu[300:501, 300:601] = maske[300:501, 300:601]                          # Lasso-Werkzeug bleibt
        x, y = punkt_im_werkzeug(werkzeuge[0].aussen)                            # Messschieber schrumpft
        cv2.circle(neu, (int(x), int(y)), 50, 255, -1)
        return neu

    monkeypatch.setattr(pipeline, "verfeinerer", grosses_wird_klein)
    fenster.erkennung_starten()
    assert len(fenster.ergebnis.werkzeuge) == 2
    lasso = fenster.ergebnis.werkzeuge[fenster._werkzeug_bei(450, 400)]
    assert fenster.ergebnis.werkzeuge.index(lasso) == 0                          # Reihenfolge getauscht
    assert not lasso.aktiv and fenster.ergebnis.werkzeuge[1].aktiv


def test_export_rechnet_vorher_fein(fenster, beispielbild_kopie, tmp_path):
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.ergebnis.stufe is Stufe.GROB
    assert fenster.exportieren({"dxf": tmp_path / "aus.dxf"})
    assert fenster.ergebnis.stufe is Stufe.FEIN and not fenster.feintimer.isActive()


def test_feinabgleich_echt(fenster, beispielbild_kopie, monkeypatch):
    """Ohne Stub: GrabCut läuft wirklich, die Maße bleiben in der Toleranz."""
    from conftest import MESSSCHIEBER_LAENGE_MM, TOLERANZ_MM
    monkeypatch.setattr(pipeline, "verfeinerer", verfeinerung.grabcut_verfeinern)
    fenster.bild_laden(beispielbild_kopie)
    grob = fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm
    fenster.erkennung_starten()
    assert fenster.ergebnis.stufe is Stufe.FEIN and fenster.ergebnis.laufzeit_fein > 0
    assert len(fenster.ergebnis.werkzeuge) == 1
    fein = fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm
    assert abs(fein - MESSSCHIEBER_LAENGE_MM) <= TOLERANZ_MM and abs(fein - grob) < 1.0


def test_klick_waehlt_doppelklick_schaltet(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    w = fenster.ergebnis.werkzeuge[0]
    mitte = w.werkzeug.aussen.reshape(-1, 2).mean(axis=0)
    x, y = float(mitte[0]), float(mitte[1])
    fenster.klick_im_bild(x, y)                      # Klick wählt aus, exportiert bleibt
    assert fenster.auswahl == 0 and w.aktiv
    assert fenster.liste_werkzeuge.currentRow() == 0
    assert "(Werkzeug 1)" in fenster.gruppe_erkennung.title()
    fenster.doppelklick_im_bild(x, y)                # Doppelklick nimmt aus dem Export
    assert not w.aktiv
    assert fenster.liste_werkzeuge.item(0).checkState() == Qt.Unchecked
    fenster.liste_werkzeuge.item(0).setCheckState(Qt.Checked)
    assert w.aktiv
    fenster.klick_im_bild(5.0, 5.0)                  # Papier: Auswahl weg
    assert fenster.auswahl is None and w.aktiv
    assert fenster.gruppe_erkennung.title() == "Erkennung"
    fenster.liste_werkzeuge.setCurrentRow(0)          # Auswahl über die Liste
    assert fenster.auswahl == 0
    fenster.klick_im_bild(5.0, 5.0)
    fenster.feld_offset.setValue(1.0)                 # ohne Auswahl: allgemeiner Regler
    fenster.liste_werkzeuge.setCurrentRow(0)
    fenster.erkennung_starten()                       # Auswahl überlebt das Neurechnen
    assert fenster.auswahl == 0
    assert fenster.vorbereitet.profile == []


def test_quadrat_neu_waehlen_per_klick(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    q = fenster.vorbereitet.quadrat
    fenster.knopf_quadrat.setChecked(True)
    fenster.klick_im_bild(*q.mitte)
    assert not fenster.knopf_quadrat.isChecked()
    assert abs(fenster.vorbereitet.quadrat.kante_mm - q.kante_mm) < 0.01
    fenster.knopf_quadrat.setChecked(True)
    fenster.klick_im_bild(5.0, 5.0)
    assert "keine quadratische" in fenster.statusBar().currentMessage()


def test_export_aus_der_oberflaeche(fenster, beispielbild_kopie, tmp_path, monkeypatch):
    """Block 114: ein Knopf „Exportieren …“, die Formate wählt der Export-Dialog. Anfangswahl aus den Einstellungen,
    nach dem Exportieren zurückgeschrieben; die Schreiber bekommen fertige Pfade (ein Punkt im Namen bleibt)."""
    from werkzeugkontur import gui_exportdialog as ed
    assert not fenster.knopf_export.isEnabled()                  # ohne Bild
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.knopf_export.text() == "Exportieren …" and fenster.knopf_export.isEnabled()
    assert fenster.label_anzahl.text() == "1 von 1 für Export gewählt"      # Export im Kopf entfällt (UI2)
    fenster.werkzeug_umschalten(0)                               # aus dem Export genommen: Zahl folgt
    assert fenster.label_anzahl.text() == "0 von 1 für Export gewählt"
    fenster.werkzeug_umschalten(0)
    aufrufe, antworten = [], []

    def frage(parent, titel, formate, ziel, **weitere):
        aufrufe.append((formate, ziel, weitere))
        return antworten.pop(0)

    monkeypatch.setattr(ed, "export_fragen", frage)
    antworten.append(ed.ExportWahl({"dxf", "svg"}, tmp_path / "neu", "Zange 1.5", reihenfolge=["dxf", "svg"]))
    pfade = fenster.export_dialog()
    formate, ziel, weitere = aufrufe[-1]
    assert formate == ed.FORMATE_ERFASSUNG and weitere["formate_start"] == {"dxf"}   # Standard: nur DXF
    assert ziel == beispielbild_kopie.parent / beispielbild_kopie.stem and weitere["ordner_merken"] is False
    assert weitere["merker"] is fenster.extra
    assert [p.name for p in pfade] == ["Zange 1.5.dxf", "Zange 1.5.svg"] and pfade[0].parent == tmp_path / "neu"
    assert len(ezdxf.readfile(pfade[0]).modelspace().query("LWPOLYLINE")) == 1
    assert "Geschrieben" in fenster.statusBar().currentMessage()
    assert fenster.einst.dxf_exportieren and fenster.einst.svg_exportieren   # zurückgeschrieben
    antworten.append(ed.ExportWahl({"svg"}, tmp_path, "nur_svg"))            # nur SVG, über den Knopf
    fenster.knopf_export.click()
    assert aufrufe[-1][2]["formate_start"] == {"dxf", "svg"}
    assert (tmp_path / "nur_svg.svg").exists() and not (tmp_path / "nur_svg.dxf").exists()
    assert not fenster.einst.dxf_exportieren and fenster.einst.svg_exportieren
    antworten.append(None)                                       # Abbrechen: nichts geschrieben, Wahl bleibt
    assert fenster.export_dialog() == [] and fenster.einst.svg_exportieren and not fenster.einst.dxf_exportieren
    assert fenster.exportieren({}) == []
    assert "Kein Exportformat" in fenster.statusBar().currentMessage()


def test_alte_exportschalter_werden_uebersetzt(tmp_path):
    datei = tmp_path / "e.json"
    datei.write_text('{"svg_zusaetzlich": true, "rohkontur_exportieren": true, "blattrahmen_exportieren": true}',
                     encoding="utf-8")
    geladen, extra = einstellungen_laden(datei)
    assert geladen.svg_exportieren and geladen.dxf_exportieren and extra == {}


def test_werkzeugleiste_links_mit_hinweisen(fenster, app):
    from werkzeugkontur.gui import Modus
    fenster.show()
    app.processEvents()
    knoepfe = fenster.werkzeug_knoepfe
    assert list(knoepfe) == [Modus.ZEIGER, Modus.PINSEL, Modus.MESSEN, Modus.FEINSCHLIFF, Modus.SYMMETRIE]
    assert [k.text() for k in knoepfe.values()] == ["Zeiger", "Pinsel", "Messen", "Kontur", "Spiegeln"]   # Block 142
    assert all(k.width() == 56 and k.height() == 56 for k in knoepfe.values())
    # Pinselgröße nur beim Pinsel, Messhinweis nur beim Messen
    assert not fenster.hinweis_pinsel.isVisible() and not fenster.hinweis_messen.isVisible()
    knoepfe[Modus.PINSEL].click()
    assert fenster.vorschau.modus is Modus.PINSEL and knoepfe[Modus.PINSEL].isChecked()
    assert fenster.hinweis_pinsel.isVisible() and not fenster.hinweis_messen.isVisible()
    knoepfe[Modus.MESSEN].click()
    assert fenster.hinweis_messen.isVisible() and not fenster.hinweis_pinsel.isVisible()
    assert fenster.modus_aktionen[Modus.ZEIGER].shortcut().toString() == "V"
    fenster.modus_aktionen[Modus.ZEIGER].trigger()
    assert not fenster.hinweis_messen.isVisible()


def test_messen(fenster, beispielbild_kopie):
    from werkzeugkontur.gui import Modus
    fenster.bild_laden(beispielbild_kopie)
    fenster.modus_aktionen[Modus.MESSEN].trigger()
    assert fenster.vorschau.modus is Modus.MESSEN
    assert fenster.messung_hinzufuegen((100.0, 100.0), (400.0, 500.0))      # 30 x 40 mm: 50 mm
    assert "50,0 mm" in fenster.statusBar().currentMessage()   # Block 123: Dezimalzeichen der Sprache
    assert not fenster.messung_hinzufuegen((100.0, 100.0), (101.0, 101.0))  # zu kurz
    fenster.messung_hinzufuegen((1000.0, 1000.0), (1000.0, 1300.0))
    texte = [t.text() for t in fenster._messung_items if hasattr(t, "text")]
    assert any(t.startswith("50,0 mm") for t in texte) and any(t.startswith("30,0 mm") for t in texte)
    fenster.erkennung_starten()                                              # überlebt das Neurechnen
    assert len(fenster.messungen) == 2 and all(i.scene() is fenster.vorschau.szene for i in fenster._messung_items)
    assert not fenster.messung_entfernen_bei(1800.0, 200.0)                  # weit weg
    assert fenster.messung_entfernen_bei(1003.0, 1150.0)
    assert fenster.messungen == [((100.0, 100.0), (400.0, 500.0))]
    fenster.messungen_loeschen()
    assert fenster.messungen == [] and fenster._messung_items == []
    fenster.messung_hinzufuegen((100.0, 100.0), (400.0, 100.0))
    fenster.bild_laden(beispielbild_kopie)                                   # neues Bild leert
    assert fenster.messungen == []


def test_sollmass_skaliert_bei_bezug_quadrat(fenster, beispielbild_kopie):
    from werkzeugkontur.entzerrung import Referenz
    fenster.bild_laden(beispielbild_kopie)
    # A4: Quadrat ist nur Kontrolle, die Messung bleibt, die Abweichung ändert sich
    kante = fenster.vorbereitet.quadrat.kante_mm
    fenster.feld_quadrat.setValue(45.0)
    assert abs(fenster.vorbereitet.quadrat.kante_mm - kante) < 1e-6
    assert "+" in fenster.label_quadrat.text()
    fenster.feld_quadrat.setValue(50.0)
    # Bezug Quadrat: das Sollmaß setzt den Maßstab
    fenster.auswahl_referenz.setCurrentIndex(fenster.auswahl_referenz.findData(Referenz.QUADRAT))
    laenge = fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm
    assert abs(fenster.vorbereitet.quadrat.kante_mm - 50.0) < 0.5
    fenster.feld_quadrat.setValue(45.0)
    assert fenster.einst.quadrat_soll_mm == 45.0
    assert abs(fenster.vorbereitet.quadrat.kante_mm - 45.0) < 0.5
    assert abs(fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm / laenge - 0.9) < 0.01
    assert "Sollmaß" in fenster.statusBar().currentMessage()


def test_werkzeugleiste_zeiger_pinsel_messen(fenster, beispielbild_kopie):
    from werkzeugkontur.gui import Modus
    fenster.bild_laden(beispielbild_kopie)
    assert set(fenster.modus_aktionen) == {Modus.ZEIGER, Modus.PINSEL, Modus.MESSEN, Modus.FEINSCHLIFF,
                                           Modus.SYMMETRIE}       # Block 142
    assert fenster.vorschau.modus is Modus.ZEIGER
    fenster.modus_aktionen[Modus.PINSEL].trigger()
    assert fenster.vorschau.modus is Modus.PINSEL
    fenster.knopf_pipette.setChecked(True)          # Pipette: eigener Modus, kein Knopf der Leiste gedrückt
    assert fenster.vorschau.modus is Modus.HELLIGKEIT
    assert fenster.modus_gruppe.checkedAction() is None
    fenster.knopf_pipette.setChecked(False)
    assert fenster.vorschau.modus is Modus.ZEIGER
    fenster.knopf_quadrat.setChecked(True)         # Quadratwahl holt den Zeiger zurück
    assert fenster.vorschau.modus is Modus.ZEIGER
    fenster.knopf_quadrat.setChecked(False)


def test_pinsel_und_radierer_rueckgaengig(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    assert len(fenster.ergebnis.werkzeuge) == 1
    fenster.feld_pinsel.setValue(4.0)
    fenster.pinselstrich([(300, 300), (300, 600)])      # Strich auf leerem Papier: neues "Werkzeug"
    assert len(fenster.ergebnis.werkzeuge) == 2
    assert fenster.vorschau.korrektur_item is not None
    k = fenster.vorbereitet.korrektur
    fenster.radieren([(300, 450)])                       # rechte Maustaste: radiert mitten im Strich
    assert k.werkzeug[450, 300] == 0 and k.papier[450, 300] == 0 and k.werkzeug[320, 300] > 0
    fenster.radieren([(1500, 1500)])                     # dort ist nichts gemalt
    assert "nichts gemalt" in fenster.statusBar().currentMessage()
    fenster.rueckgaengig()                               # Radierer zurück
    assert k.werkzeug[450, 300] > 0
    assert fenster.aktion_wiederholen.isEnabled()
    fenster.wiederholen()
    assert k.werkzeug[450, 300] == 0
    fenster.alles_zuruecksetzen()
    assert len(fenster.ergebnis.werkzeuge) == 1
    assert fenster.vorschau.korrektur_item is None
    assert not fenster.aktion_wiederholen.isEnabled()    # Zurücksetzen verwirft den Wiederholen-Stapel
    fenster.aktion_rueckgaengig.trigger()               # Zurücksetzen ist rückgängig machbar
    assert not k.leer
    assert fenster.aktion_zuruecksetzen.text() == "Zurücksetzen"
    assert not fenster.aktion_rueckgaengig.icon().isNull() and not fenster.aktion_wiederholen.icon().isNull()


def test_erkannte_flaeche_orange_hinterlegt(fenster, beispielbild_kopie):
    from PySide6.QtWidgets import QGraphicsPathItem
    fenster.bild_laden(beispielbild_kopie)
    flaechen = [i for i in fenster.vorschau.szene.items()
                if isinstance(i, QGraphicsPathItem) and i.brush().style() != Qt.NoBrush]
    assert len(flaechen) == len(fenster.ergebnis.werkzeuge) == 1
    farbe = flaechen[0].brush().color()
    assert (farbe.name(), farbe.alpha()) == ("#ffb020", 51)         # Konturfarbe, 80 % transparent
    assert flaechen[0].zValue() < 2                                 # unter der Konturlinie


def test_helligkeitsbereich_fahnen_und_band(fenster, beispielbild_kopie):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    fenster.bild_laden(beispielbild_kopie)
    leiste = fenster.bereichsleiste
    assert not leiste.bereich_aktiv and fenster.label_helligkeit.text() == "aus"
    leiste.resize(400, leiste.height())
    y = int(leiste._leiste().center().y())
    x = lambda anteil: int(round(leiste._x(anteil)))
    # Fahne "bis" ziehen: schaltet den Bereich ein, wird zum Regler des Bilds
    QTest.mousePress(leiste, Qt.LeftButton, Qt.NoModifier, QPoint(x(0.6), y))
    QTest.mouseMove(leiste, QPoint(x(0.8), y))
    QTest.mouseRelease(leiste, Qt.LeftButton, Qt.NoModifier, QPoint(x(0.8), y))
    assert fenster.schalter_helligkeit.isChecked() and leiste.bereich_aktiv
    assert abs(fenster.einst.helligkeit_bis - 0.8) < 0.02 and fenster.einst.helligkeit_von == 0.0
    assert fenster.label_helligkeit.text() == "0 % bis 80 %"
    assert fenster.veraltet
    # Klick daneben: die nähere Fahne springt dorthin (hier "bis")
    QTest.mouseClick(leiste, Qt.LeftButton, Qt.NoModifier, QPoint(x(0.95), y))
    assert abs(fenster.einst.helligkeit_bis - 0.95) < 0.02
    leiste.bereich_setzen(0.2, 0.5, True)
    # Im Band ziehen verschiebt den Bereich, die Breite bleibt
    QTest.mousePress(leiste, Qt.LeftButton, Qt.NoModifier, QPoint(x(0.35), y))
    QTest.mouseMove(leiste, QPoint(x(0.55), y))
    QTest.mouseRelease(leiste, Qt.LeftButton, Qt.NoModifier, QPoint(x(0.55), y))
    von, bis = fenster.einst.helligkeit_von, fenster.einst.helligkeit_bis
    assert abs(von - 0.4) < 0.02 and abs(bis - von - 0.3) < 1e-6
    # Am Rand wird nicht über das Ende hinaus geschoben
    QTest.mousePress(leiste, Qt.LeftButton, Qt.NoModifier, QPoint(x(0.55), y))
    QTest.mouseMove(leiste, QPoint(leiste.width() - 1, y))
    QTest.mouseRelease(leiste, Qt.LeftButton, Qt.NoModifier, QPoint(leiste.width() - 1, y))
    assert abs(fenster.einst.helligkeit_bis - leiste.MAX_ANTEIL) < 1e-6
    assert abs(fenster.einst.helligkeit_bis - fenster.einst.helligkeit_von - 0.3) < 1e-6
    leiste.repaint()                                                # zeichnet ohne Fehler
    fenster.erkennung_starten()
    fenster.werkzeug_auswaehlen(0)
    fenster.schalter_helligkeit.setChecked(False)                   # mit Auswahl: eigener Regler von Werkzeug 1
    assert fenster.label_helligkeit.text() == "aus" and fenster.einst.helligkeit_an
    assert not fenster.vorbereitet.profile[0].einstellungen.helligkeit_an
    fenster.werkzeug_auswaehlen(None)                               # ohne Auswahl: allgemeiner Regler
    assert fenster.schalter_helligkeit.isChecked()
    fenster.schalter_helligkeit.setChecked(False)
    assert fenster.label_helligkeit.text() == "aus" and not fenster.einst.helligkeit_an
    fenster.feld_toleranz.setValue(0.35)
    assert fenster.feld_toleranz.value() == 0.35
    assert "mm" in fenster.feld_toleranz.label_wert.text()
    fenster.regler_empfindlichkeit.setValue(80)
    assert fenster.einst.empfindlichkeit == 0.8


def test_pipette_setzt_helligkeitsbereich_aus_strich(fenster, beispielbild_kopie):
    import cv2
    import numpy as np
    from werkzeugkontur.erkennung import PAPIER_GRAU
    from werkzeugkontur.gui import Modus
    fenster.bild_laden(beispielbild_kopie)
    w = fenster.ergebnis.werkzeuge[0]
    innen = np.zeros(fenster.vorbereitet.grau.shape, dtype=np.uint8)
    cv2.drawContours(innen, [w.werkzeug.aussen], -1, 255, cv2.FILLED)
    innen = cv2.erode(innen, np.ones((41, 41), np.uint8))          # sicher im Werkzeug bleiben
    ys, xs = np.nonzero(innen)
    strich = [(float(xs[i]), float(ys[i])) for i in np.linspace(0, len(xs) - 1, 5).astype(int)]
    fenster.knopf_pipette.setChecked(True)
    assert fenster.vorschau.modus is Modus.HELLIGKEIT
    assert fenster.helligkeit_aufnehmen(strich)
    assert fenster.vorschau.modus is Modus.ZEIGER and not fenster.knopf_pipette.isChecked()
    e = fenster.einst
    assert e.helligkeit_an and fenster.schalter_helligkeit.isChecked()
    # Der Bereich deckt die Grauwerte unter dem Strich (ohne Ausreißer)
    werte = [fenster.vorbereitet.grau[int(y), int(x)] / PAPIER_GRAU for x, y in strich]
    assert e.helligkeit_von <= np.percentile(werte, 50) <= e.helligkeit_bis
    assert "Pipette" in fenster.statusBar().currentMessage()
    fenster.rueckgaengig()                                          # ein Schritt im Verlauf
    assert not fenster.einst.helligkeit_an
    assert not fenster.helligkeit_aufnehmen([])


def _zwei_werkzeuge(fenster, beispielbild_kopie):
    """Beispielbild plus ein dicker Pinselpunkt auf leerem Papier: zwei Werkzeuge, der Messschieber ist Nr. 1."""
    fenster.feld_pinsel.setValue(4.0)                   # vor dem Laden: Pinselgröße ist kein Schritt im Verlauf
    fenster.bild_laden(beispielbild_kopie)
    fenster.pinselstrich([(500, 2650)])
    assert len(fenster.ergebnis.werkzeuge) == 2
    return fenster.ergebnis.werkzeuge


def test_eigene_regler_je_werkzeug_und_uebertragen(fenster, beispielbild_kopie):
    w1, w2 = _zwei_werkzeuge(fenster, beispielbild_kopie)
    l1, l2 = w1.abmessungen.laenge_mm, w2.abmessungen.laenge_mm
    assert not fenster.knopf_uebertragen.isEnabled()    # ohne Auswahl
    fenster.werkzeug_auswaehlen(1)                      # Pinselpunkt
    assert fenster.knopf_uebertragen.isEnabled()
    assert "(Werkzeug 2)" in fenster.gruppe_kontur.title()
    fenster.feld_offset.setValue(1.0)                   # eigener Regler nur für Werkzeug 2
    assert len(fenster.vorbereitet.profile) == 1 and fenster.einst.offset_mm == 0.0
    assert "eigene Regler" in fenster.gruppe_kontur.title()
    fenster.erkennung_starten()
    w1, w2 = fenster.ergebnis.werkzeuge
    assert abs(w1.abmessungen.laenge_mm - l1) < 0.2
    assert abs(w2.abmessungen.laenge_mm - l2 - 2.0) < 0.2
    assert w2.profil is not None and w1.profil is None
    assert "eigene Regler" in fenster.liste_werkzeuge.item(1).text()
    # Auswahl wechseln: Regler zeigen die allgemeinen Werte
    fenster.werkzeug_auswaehlen(0)
    assert fenster.feld_offset.value() == 0.0
    fenster.werkzeug_auswaehlen(1)
    assert fenster.feld_offset.value() == 1.0
    # Übertragen: Regler von Werkzeug 2 gelten für alle, eigene Regler fallen weg
    fenster.knopf_uebertragen.click()
    assert fenster.vorbereitet.profile == [] and fenster.einst.offset_mm == 1.0
    w1, w2 = fenster.ergebnis.werkzeuge
    assert abs(w1.abmessungen.laenge_mm - l1 - 2.0) < 0.2
    assert "Werkzeug 2" in fenster.statusBar().currentMessage()
    fenster.rueckgaengig()                              # ein Schritt
    assert len(fenster.vorbereitet.profile) == 1 and fenster.einst.offset_mm == 0.0
    # Nur ein Werkzeug: kein Übertragen
    fenster.alles_zuruecksetzen()
    fenster.werkzeug_auswaehlen(0)
    assert len(fenster.ergebnis.werkzeuge) == 1 and not fenster.knopf_uebertragen.isEnabled()


def test_werkzeug_umbenennen_in_der_erfassung(fenster, beispielbild_kopie):
    _zwei_werkzeuge(fenster, beispielbild_kopie)
    assert not fenster.feld_werkzeugname.isEnabled()    # ohne Auswahl
    fenster.werkzeug_auswaehlen(0)
    assert fenster.feld_werkzeugname.isEnabled() and fenster.feld_werkzeugname.text() == ""
    assert fenster.feld_werkzeugname.placeholderText() == f"{beispielbild_kopie.stem} 1"
    fenster.feld_werkzeugname.setText("  Messschieber   Mahr ")
    fenster.feld_werkzeugname.editingFinished.emit()
    assert fenster.liste_werkzeuge.item(0).data(ROLLE_NAME) == "Messschieber Mahr"
    assert fenster.liste_werkzeuge.item(1).data(ROLLE_NAME) == "Werkzeug 2"
    assert "(Messschieber Mahr)" in fenster.gruppe_kontur.title()
    assert namensvorschlag(fenster.ergebnis, 0) == "Messschieber Mahr"
    assert namensvorschlag(fenster.ergebnis, 1) == f"{beispielbild_kopie.stem} 2"
    # Neu rechnen: der Name bleibt am Messschieber
    fenster.feld_offset.setValue(1.0)
    fenster.erkennung_starten()
    assert fenster.liste_werkzeuge.item(0).data(ROLLE_NAME) == "Messschieber Mahr"
    # Rückgängig und Wiederholen, ohne die Regler anzufassen
    while fenster.vorbereitet.namen:
        fenster.rueckgaengig()
    assert fenster.liste_werkzeuge.item(0).data(ROLLE_NAME) == "Werkzeug 1"
    fenster.wiederholen()
    assert fenster.liste_werkzeuge.item(0).data(ROLLE_NAME) == "Messschieber Mahr"
    # Leerer Name: zurück zum Vorschlag
    fenster.werkzeug_umbenennen(0, "   ")
    assert fenster.vorbereitet.namen == []
    assert fenster.liste_werkzeuge.item(0).data(ROLLE_NAME) == "Werkzeug 1"


def test_verlauf_fuer_alle_aktionen(fenster, beispielbild_kopie):
    w1, w2 = _zwei_werkzeuge(fenster, beispielbild_kopie)       # Schritt 1: Pinsel
    l1 = w1.abmessungen.laenge_mm
    fenster.feld_offset.setValue(0.5)                            # Schritt 2: Regler (ein Zug, mehrere Werte)
    fenster.feld_offset.setValue(1.0)
    fenster.erkennung_starten()
    fenster.werkzeug_auswaehlen(1)
    fenster.feld_toleranz.setValue(0.8)                          # Schritt 3: eigener Regler
    fenster.erkennung_starten()
    fenster.werkzeug_umschalten(0)                               # Schritt 4: Export aus
    assert not fenster.ergebnis.werkzeuge[0].aktiv
    assert fenster.aktion_rueckgaengig.isEnabled() and not fenster.aktion_wiederholen.isEnabled()

    fenster.rueckgaengig()                                       # Export wieder an
    assert fenster.ergebnis.werkzeuge[0].aktiv
    assert "Export" in fenster.statusBar().currentMessage()
    fenster.rueckgaengig()                                       # eigener Regler weg
    assert fenster.vorbereitet.profile == []
    assert fenster.feld_toleranz.value() == 0.5
    fenster.rueckgaengig()                                       # Offset zurück auf 0 (ein Schritt für den ganzen Zug)
    assert fenster.einst.offset_mm == 0.0 and fenster.feld_offset.value() == 0.0
    assert abs(fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm - l1) < 0.2
    fenster.rueckgaengig()                                       # Pinsel weg
    assert len(fenster.ergebnis.werkzeuge) == 1 and fenster.vorbereitet.korrektur.leer
    assert not fenster.aktion_rueckgaengig.isEnabled()
    fenster.wiederholen()                                        # Pinsel
    fenster.wiederholen()                                        # Offset 1,0
    assert len(fenster.ergebnis.werkzeuge) == 2 and fenster.einst.offset_mm == 1.0
    assert abs(fenster.ergebnis.werkzeuge[0].abmessungen.laenge_mm - l1 - 2.0) < 0.2
    fenster.wiederholen()                                        # eigener Regler
    assert len(fenster.vorbereitet.profile) == 1
    fenster.wiederholen()                                        # Export aus
    assert not fenster.ergebnis.werkzeuge[0].aktiv
    assert not fenster.aktion_wiederholen.isEnabled()
    fenster.rueckgaengig()
    fenster.feld_luecken.setValue(3.0)                           # neuer Schritt verwirft Wiederholen
    assert not fenster.aktion_wiederholen.isEnabled()


def test_zuruecksetzen_nimmt_pinsel_und_profile_mit(fenster, beispielbild_kopie):
    _zwei_werkzeuge(fenster, beispielbild_kopie)
    fenster.werkzeug_auswaehlen(1)
    fenster.feld_offset.setValue(1.0)
    fenster.werkzeug_auswaehlen(None)
    assert len(fenster.vorbereitet.profile) == 1
    fenster.alles_zuruecksetzen()
    v = fenster.vorbereitet
    assert v.korrektur.leer and v.profile == []
    assert len(fenster.ergebnis.werkzeuge) == 1
    fenster.rueckgaengig()                                       # alles in einem Schritt zurück
    assert not v.korrektur.leer and len(v.profile) == 1
    assert len(fenster.ergebnis.werkzeuge) == 2
    fenster.wiederholen()
    assert v.korrektur.leer and v.profile == []


def test_regler_zuruecksetzen(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fenster.feld_quadrat.setValue(49.9)
    fenster.feld_offset.setValue(0.8)
    fenster.feld_luecken.setValue(2.0)
    fenster.radio_polygon.setChecked(True)
    fenster.alles_zuruecksetzen()
    assert fenster.feld_offset.value() == 0.0
    assert fenster.feld_luecken.value() == 0.0
    assert fenster.radio_geometrie.isChecked()          # Standard ist seit Block 25 Geometrie
    assert fenster.feld_quadrat.value() == 49.9          # Sollmaß bleibt
    vorschlag = fenster.vorbereitet.empfindlichkeit_vorschlag
    assert fenster.einst == Einstellungen(quadrat_soll_mm=49.9, empfindlichkeit=vorschlag)


def test_referenz_umschalten_laedt_neu(fenster, beispielbild_kopie):
    from werkzeugkontur.entzerrung import Referenz
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.vorbereitet.entzerrt.quelle == "blatt"
    assert "DIN-A4" in fenster.label_entzerrung.text()
    fenster.auswahl_referenz.setCurrentIndex(fenster.auswahl_referenz.findData(Referenz.QUADRAT))
    assert fenster.vorbereitet.entzerrt.quelle == "skaliert"
    assert not any("Keine Entzerrung" in w for w in fenster.ergebnis.warnungen)
    assert fenster.schalter_quadrat.isChecked() and not fenster.schalter_quadrat.isEnabled()
    fenster.auswahl_referenz.setCurrentIndex(fenster.auswahl_referenz.findData(Referenz.A4))
    assert fenster.vorbereitet.entzerrt.quelle == "blatt"
    assert fenster.schalter_quadrat.isEnabled()
    # Quadratkontrolle aus: Messwert verschwindet, Bild bleibt
    fenster.schalter_quadrat.setChecked(False)
    assert fenster.vorbereitet.quadrat is None
    assert fenster.label_quadrat.text() == "aus"
    fenster.schalter_quadrat.setChecked(True)
    assert fenster.vorbereitet.quadrat is not None


def test_einstellungen_werden_gespeichert_und_geladen(tmp_path):
    datei = tmp_path / "e.json"
    e = Einstellungen(empfindlichkeit=0.7, offset_mm=0.8, darstellung=Darstellung.POLYGON, svg_exportieren=True)
    einstellungen_speichern(e, {"letzter_ordner": "C:/Bilder"}, datei)
    geladen, extra = einstellungen_laden(datei)
    assert geladen == e
    assert extra == {"letzter_ordner": "C:/Bilder"}
    assert einstellungen_laden(tmp_path / "fehlt.json")[0] == Einstellungen()
    # Bezug wird als Text gespeichert; der alte Schalter wird übersetzt
    from werkzeugkontur.entzerrung import Referenz
    einstellungen_speichern(Einstellungen(referenz=Referenz.QUADRAT), {}, datei)
    assert einstellungen_laden(datei)[0] == Einstellungen(referenz=Referenz.QUADRAT)
    # Millimeterpapier gibt es nicht mehr (Block 20): Bezug fällt auf A4 zurück, raster_mm wandert nicht in extra
    datei.write_text('{"referenz": "millimeterpapier", "raster_mm": 5}', encoding="utf-8")
    geladen, extra = einstellungen_laden(datei)
    assert geladen.referenz is Referenz.A4 and extra == {}
    # "Linien und Bögen" bis Block 24 heißt jetzt Geometrie; Polygon bleibt Polygon
    datei.write_text('{"darstellung": "boegen"}', encoding="utf-8")
    assert einstellungen_laden(datei)[0].darstellung is Darstellung.GEOMETRIE
    datei.write_text('{"darstellung": "polygon"}', encoding="utf-8")
    assert einstellungen_laden(datei)[0].darstellung is Darstellung.POLYGON
    datei.write_text('{"entzerrung_ueber_blatt": false}', encoding="utf-8")
    geladen, extra = einstellungen_laden(datei)
    assert geladen.referenz is Referenz.QUADRAT and extra == {}
    # Alte Helligkeitsgrenze wird zum Bereich 0 bis Grenze
    datei.write_text('{"helligkeitsgrenze": 0.35}', encoding="utf-8")
    geladen, extra = einstellungen_laden(datei)
    assert geladen.helligkeit_an and geladen.helligkeit_von == 0.0 and geladen.helligkeit_bis == 0.35 and extra == {}
    # Pinselgröße gilt nur noch von 0,2 bis 4 mm (Block 47); ältere Werte bis 30 mm werden begrenzt
    datei.write_text('{"pinsel_mm": 15}', encoding="utf-8")
    assert einstellungen_laden(datei)[0].pinsel_mm == 4.0
    datei.write_text('{"pinsel_mm": 0.05}', encoding="utf-8")
    assert einstellungen_laden(datei)[0].pinsel_mm == 0.2
    # Das Gridfinity-Feld der Erfassung entfällt (Block 47): alte Schlüssel fallen beim Laden weg
    datei.write_text('{"gridfinity_an": true, "gridfinity_n": 3, "gridfinity_m": 2}', encoding="utf-8")
    geladen, extra = einstellungen_laden(datei)
    assert geladen == Einstellungen() and extra == {}


def test_alte_einstellungen_mit_ki_maske_laden(tmp_path):
    """Die KI-Maske entfällt (27.11.2026); alte Dateien mit dem Schlüssel laden weiter."""
    datei = tmp_path / "e.json"
    datei.write_text('{"ki_maske": true, "offset_mm": 0.5}', encoding="utf-8")
    geladen, extra = einstellungen_laden(datei)
    assert geladen.offset_mm == 0.5 and extra == {}
    einstellungen_speichern(geladen, extra, datei)
    assert "ki_maske" not in datei.read_text(encoding="utf-8")


def test_alte_einstellungen_werden_begrenzt(tmp_path):
    datei = tmp_path / "e.json"
    datei.write_text('{"offset_mm": 2.6, "toleranz_mm": 3.5, "pipette_toleranz": 40.0}', encoding="utf-8")
    geladen, extra = einstellungen_laden(datei)
    assert geladen.offset_mm == 2.0 and geladen.toleranz_mm == 2.0
    assert extra == {}                                             # alter Schlüssel der Farbpipette fällt weg
    datei.write_text('{"toleranz_mm": 0.02}', encoding="utf-8")
    assert einstellungen_laden(datei)[0].toleranz_mm == 0.1         # zu fein: zu viele Konturpunkte
    assert Einstellungen().toleranz_mm == 0.5


def test_fenster_uebernimmt_gespeicherte_regler(app, tmp_path):
    datei = tmp_path / "e.json"
    einstellungen_speichern(Einstellungen(toleranz_mm=0.5, innenkonturen=True), {}, datei)
    f = Hauptfenster(einstellungsdatei=datei)
    assert f.feld_toleranz.value() == 0.5
    assert f.schalter_innen.isChecked()
    f.feld_toleranz.setValue(0.3)
    f.close()
    assert einstellungen_laden(datei)[0].toleranz_mm == 0.3


def test_bild_laden_setzt_empfindlichkeit_aus_dem_scan(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    vorschlag = fenster.vorbereitet.empfindlichkeit_vorschlag
    assert vorschlag is not None
    assert fenster.regler_empfindlichkeit.value() == round(100 * vorschlag)
    assert fenster.einst.empfindlichkeit == vorschlag
    assert fenster.ergebnis.einstellungen.empfindlichkeit == vorschlag
    assert len(fenster.verlauf._zurueck) == 0                       # kein Verlaufsschritt
    assert f"automatisch {round(100 * vorschlag)} %" in fenster.gruppe_erkennung.label_info.text()


def test_zuruecksetzen_stellt_automatik_her(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    vorschlag = fenster.vorbereitet.empfindlichkeit_vorschlag
    fenster.regler_empfindlichkeit.setValue(80)
    fenster.alles_zuruecksetzen()
    assert fenster.regler_empfindlichkeit.value() == round(100 * vorschlag)
    assert fenster.einst.empfindlichkeit == vorschlag
    assert "automatisch" in fenster.gruppe_erkennung.label_info.text()


def test_zuruecksetzen_setzt_alles_zurueck(fenster, beispielbild_kopie):
    """Ein Knopf für alles: Regler, Schalter, Pinsel, eigene Regler, Export-Auswahl, Messen.
    Bezug und Sollmaß bleiben; Strg+Z holt alles in einem Schritt zurück."""
    from werkzeugkontur.entzerrung import Referenz
    _zwei_werkzeuge(fenster, beispielbild_kopie)                 # Pinselpunkt: zweites Werkzeug
    fenster.feld_quadrat.setValue(49.9)
    fenster.feld_umriss.setValue(12.0)
    fenster.feld_toleranz.setValue(0.9)
    fenster.schalter_innen.setChecked(True)
    fenster.einst.svg_exportieren = True                         # Wahl aus dem Export-Dialog (Block 114)
    fenster.schalter_quadrat.setChecked(False)
    fenster.feld_pinsel.setValue(3.0)
    fenster.erkennung_starten()
    fenster.werkzeug_auswaehlen(1)
    fenster.feld_offset.setValue(1.0)                            # eigener Regler für Werkzeug 2
    fenster.erkennung_starten()
    fenster.werkzeug_auswaehlen(None)
    fenster.werkzeug_umschalten(0)                               # Werkzeug 1 aus dem Export
    fenster.messung_hinzufuegen((100.0, 100.0), (400.0, 100.0))
    v = fenster.vorbereitet
    assert len(v.profile) == 1 and not v.korrektur.leer and v.quadrat is None
    schritte = len(fenster.verlauf._zurueck)
    anzahl_vorher = len(fenster.ergebnis.werkzeuge)             # ohne Quadrat-Kontrolle zählt das Quadrat mit

    fenster.aktion_zuruecksetzen.trigger()
    vorschlag = v.empfindlichkeit_vorschlag
    assert fenster.einst == Einstellungen(quadrat_soll_mm=49.9, empfindlichkeit=vorschlag)
    assert fenster.einst.referenz is Referenz.A4 and fenster.feld_quadrat.value() == 49.9
    assert v.profile == [] and v.korrektur.leer and v.quadrat is not None
    assert fenster.messungen == []
    assert len(fenster.ergebnis.werkzeuge) == 1 and all(w.aktiv for w in fenster.ergebnis.werkzeuge)
    assert fenster.feld_umriss.value() == 5.0 and fenster.feld_toleranz.value() == 0.5
    assert not fenster.schalter_innen.isChecked() and not fenster.einst.svg_exportieren
    assert fenster.schalter_quadrat.isChecked() and fenster.feld_pinsel.value() == 2.0
    assert len(fenster.verlauf._zurueck) == schritte + 1         # ein Schritt

    fenster.rueckgaengig()                                       # alles wieder da
    assert len(v.profile) == 1 and not v.korrektur.leer and v.quadrat is None
    assert fenster.einst.umriss_schliessen_mm == 12.0 and fenster.einst.innenkonturen and fenster.einst.svg_exportieren
    assert len(fenster.messungen) == 1
    assert len(fenster.ergebnis.werkzeuge) == anzahl_vorher
    assert [w.aktiv for w in fenster.ergebnis.werkzeuge].count(False) == 1

    fenster.wiederholen()
    assert v.profile == [] and v.korrektur.leer and fenster.messungen == []
    assert all(w.aktiv for w in fenster.ergebnis.werkzeuge)
    schritte = len(fenster.verlauf._zurueck)
    fenster.alles_zuruecksetzen()                                # schon Standard: kein weiterer Schritt
    assert len(fenster.verlauf._zurueck) == schritte


def test_kein_knopf_regler_zuruecksetzen_mehr(fenster):
    assert not hasattr(fenster, "knopf_zuruecksetzen")
    assert fenster.aktion_zuruecksetzen.text() == "Zurücksetzen"


def test_umriss_regler(fenster, beispielbild_kopie):
    """Block 27: Der Regler „Umriss vereinfachen“ startet bei 5 mm und schreibt in die Einstellungen (F57)."""
    assert fenster.feld_umriss.value() == 5.0
    fenster.bild_laden(beispielbild_kopie)
    fenster.feld_umriss.setValue(12.5)
    assert fenster.einst.umriss_schliessen_mm == 12.5
    fenster.feld_umriss.setValue(0.0)
    assert fenster.feld_umriss.label_wert.text() == "aus" and fenster.einst.umriss_schliessen_mm == 0.0
    fenster.feld_umriss.setValue(60.0)
    assert fenster.feld_umriss.label_wert.text() == "Gummiband"
    fenster.alles_zuruecksetzen()
    assert fenster.feld_umriss.value() == 5.0


def test_alte_einstellungen_bekommen_neue_toleranz(tmp_path):
    datei = tmp_path / "e.json"
    datei.write_text('{"toleranz_mm": 0.2}', encoding="utf-8")       # Stand vor Block 27: alter Standard
    geladen, _ = einstellungen_laden(datei)
    assert geladen.toleranz_mm == 0.5 and geladen.umriss_schliessen_mm == 5.0
    datei.write_text('{"toleranz_mm": 0.3}', encoding="utf-8")       # bewusst gewählter Wert bleibt
    assert einstellungen_laden(datei)[0].toleranz_mm == 0.3
    datei.write_text('{"toleranz_mm": 0.2, "umriss_schliessen_mm": 8.0}', encoding="utf-8")   # neuer Stand: 0,2 gewollt
    geladen, _ = einstellungen_laden(datei)
    assert geladen.toleranz_mm == 0.2 and geladen.umriss_schliessen_mm == 8.0
