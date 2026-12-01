# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 134 (Lastenheft F60): eigener Maßstab über eine Bezugsstrecke im Foto."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from werkzeugkontur import PX_PRO_MM, pipeline
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Herkunft
from werkzeugkontur.entzerrung import (MassstabUngueltig, Referenz, bild_laden, massstab_faktor, massstab_plausibel,
                                       px_pro_mm_im_foto, skalieren_ueber_quadrat, skalieren_ueber_strecke,
                                       strecke_px, strecke_zu_kurz, unsicherheit_prozent)
from werkzeugkontur.geometrie import Darstellung, Kontur, Segment
from werkzeugkontur.gui import BEREICH_ERFASSUNG, Hauptfenster, Modus
from werkzeugkontur.korrektur import Korrektur, Ziel
from werkzeugkontur.pipeline import (Handkontur, Profil, WerkzeugEinstellungen, handkontur_mit_pinsel, neu_skalieren,
                                     quadrat_neu_waehlen, vorbereiten)
from werkzeugkontur.uebernahme import Uebernahmeangaben

from conftest import BEISPIELBILD


# Rechnung (reine Funktionen)

def test_faktor_unsicherheit_und_kurze_strecke():
    s = ((10.0, 20.0), (610.0, 820.0))                       # 1000 px
    assert strecke_px(s) == pytest.approx(1000.0)
    assert massstab_faktor(s, 100.0) == pytest.approx(100.0 * PX_PRO_MM / 1000.0)
    assert px_pro_mm_im_foto(s, 100.0) == pytest.approx(10.0)
    assert unsicherheit_prozent(s) == pytest.approx(0.1)     # ±1 px auf 1000 px
    assert strecke_zu_kurz(s, 3001) and not strecke_zu_kurz(s, 3000)
    # fehlt etwas, gibt es keinen Maßstab, auch keinen falschen
    assert massstab_faktor(None, 100.0) is None and massstab_faktor(s, None) is None
    assert massstab_faktor(s, 0.0) is None and massstab_faktor(((0, 0), (3, 4)), 10.0) is None   # 5 px: zu kurz
    assert unsicherheit_prozent(None) is None and not strecke_zu_kurz(None, 100)


def test_skalieren_gleichmaessig_ohne_drehung():
    bild = np.full((300, 400, 3), 255, np.uint8)
    s = ((0.0, 0.0), (200.0, 0.0))                            # 200 px sind 50 mm: 4 px/mm im Foto
    e = skalieren_ueber_strecke(bild, s, 50.0)
    assert e.quelle == "strecke" and e.bild.shape[:2] == (750, 1000)      # Faktor 2,5 bei 10 px/mm
    assert e.breite_mm == pytest.approx(100.0) and e.hoehe_mm == pytest.approx(75.0)
    assert e.ins_bild((200.0, 0.0)) == pytest.approx((500.0, 0.0))
    assert e.ins_foto(e.ins_bild((123.0, 45.0))) == pytest.approx((123.0, 45.0))
    ohne = skalieren_ueber_strecke(bild, s, None)
    assert ohne.quelle == "ohne_massstab" and ohne.bild is bild
    assert not massstab_plausibel(bild.shape, ((0, 0), (10.5, 0)), 4000.0)   # riesiges Bild: Länge vertippt
    with pytest.raises(MassstabUngueltig):
        skalieren_ueber_strecke(bild, ((0, 0), (10.5, 0)), 4000.0)


def _quadratkante_im_foto():
    """Obere Kante des Kalibrierquadrats im Beispielbild in Pixeln des Fotos (50 mm)."""
    e = skalieren_ueber_quadrat(bild_laden(BEISPIELBILD))
    ol, or_ = e.ecken_original[0], e.ecken_original[1]
    return (float(ol[0]), float(ol[1])), (float(or_[0]), float(or_[1]))


def test_vorbereiten_mit_strecke_misst_das_quadrat(tmp_path):
    ohne = vorbereiten(BEISPIELBILD, referenz=Referenz.EIGEN)
    assert ohne.massstab_fehlt and ohne.quadrat is None and ohne.strecke is None
    s = _quadratkante_im_foto()
    v = vorbereiten(BEISPIELBILD, referenz=Referenz.EIGEN, strecke=s, strecke_mm=50.0)
    assert not v.massstab_fehlt and v.strecke == s and v.strecke_mm == 50.0
    assert v.quadrat is not None and abs(v.quadrat.kante_mm - 50.0) < 1.0     # Kontrolle passt


def test_ohne_massstab_bleibt_gespeicherte_korrektur(tmp_path):
    import shutil
    bild = tmp_path / "foto.jpeg"
    shutil.copy(BEISPIELBILD, bild)
    datei = Korrektur.dateipfad(bild)
    k = Korrektur(10, 10)
    k.pinsel([(5, 5)], 0.3)
    k.speichern(datei)
    v = vorbereiten(bild, referenz=Referenz.EIGEN)
    v.korrektur_speichern()                                   # leer, aber im Raster des Fotos: nichts löschen
    assert datei.exists()


def test_neu_skalieren_nimmt_pinsel_anker_und_handkontur_mit():
    s = _quadratkante_im_foto()
    v = vorbereiten(BEISPIELBILD, referenz=Referenz.EIGEN, strecke=s, strecke_mm=50.0)
    h, b = v.entzerrt.bild.shape[:2]
    k = v.korrektur
    assert k.pinsel([(400.0, 400.0)], 2.0, Ziel.WERKZEUG)
    v.profile.append(Profil((400.0, 400.0), WerkzeugEinstellungen()))
    quadrat = [(10.0, 10.0), (20.0, 10.0), (20.0, 20.0), (10.0, 20.0)]
    v.handkonturen.append(Handkontur((400.0, 400.0), Kontur([Segment(quadrat[i], quadrat[(i + 1) % 4])
                                                              for i in range(4)])))
    faktor = neu_skalieren(v, s, 55.0)
    assert faktor == pytest.approx(1.1, abs=0.01)
    assert v.korrektur is k and k.werkzeug.shape == v.entzerrt.bild.shape[:2] != (h, b)
    assert k.werkzeug[int(400 * faktor), int(400 * faktor)] == 255
    assert v.profile[0].punkt == pytest.approx((400.0 * faktor, 400.0 * faktor), rel=0.01)
    seg = v.handkonturen[0].kontur.segmente[1]
    assert seg.start[0] == pytest.approx(20.0 * faktor, rel=0.01)
    assert k.rueckgaengig() and not k.werkzeug.any()          # der Verlauf der Korrektur passt zum neuen Raster
    assert neu_skalieren(v, s, None) is None and v.massstab_fehlt and v.korrektur is k


def test_korrektur_speichert_im_bezugsraster(tmp_path):
    """Die Datei liegt im Bezugsraster (beim eigenen Maßstab das Foto) und passt bei jedem Maßstab."""
    datei = tmp_path / "f.korrektur.png"
    gespeichert = Korrektur(40, 60)
    gespeichert.groesse_setzen(80, 120)
    gespeichert.pinsel([(60, 40)], 0.5)
    gespeichert.speichern(datei)
    k = Korrektur.laden(datei, 40, 60)
    assert k.werkzeug[20, 30] == 255
    k.groesse_setzen(100, 150)
    assert (k.hoehe, k.breite) == (100, 150) and k.werkzeug[50, 75] == 255


def test_herkunft_speichert_strecke():
    s = ((1.5, 2.25), (300.0, 400.125))
    e = Eintrag(name="x", aussen=Kontur([Segment((0, 0), (1, 0)), Segment((1, 0), (1, 1)), Segment((1, 1), (0, 0))]),
                herkunft=Herkunft(bild="a.jpg", bezug="eigen", strecke=s, strecke_mm=100.0))
    daten = e.nach_json()
    daten["kennung"] = daten.get("kennung") or "k1"
    zurueck = Eintrag.aus_json(daten)
    assert zurueck.herkunft.strecke == s and zurueck.herkunft.strecke_mm == 100.0
    alt = dict(daten, herkunft={"bild": "a.jpg", "bezug": "a4"})
    assert Eintrag.aus_json(alt).herkunft.strecke is None


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def meldungen(monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _el, titel, text, *_a: texte.append((titel, text)))
    return texte


@pytest.fixture
def fenster(app, tmp_path, monkeypatch, meldungen):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.resize(1440, 900)
    yield f
    f.close()


def _eigen(fenster):
    fenster.auswahl_referenz.setCurrentIndex(fenster.auswahl_referenz.findData(Referenz.EIGEN))


def _szene(fenster, punkt):
    return fenster.vorbereitet.entzerrt.ins_bild(punkt)


def _mit_massstab(fenster, bild):
    """Foto mit eigenem Maßstab: Strecke über die Quadratkante gezogen, Länge 50 mm eingegeben."""
    _eigen(fenster)
    fenster.bild_laden(bild)
    p0, p1 = _quadratkante_im_foto()
    assert fenster.bezugsstrecke_gezogen(_szene(fenster, p0), _szene(fenster, p1))
    fenster.feld_strecke_mm.setValue(50.0)
    assert not fenster.vorbereitet.massstab_fehlt


def test_bezug_vorab_waehlbar_und_modus_startet(fenster, beispielbild_kopie):
    _eigen(fenster)                                           # ohne Bild: Schritt Maßstab ist offen (UI6)
    assert fenster.rahmen_strecke.isVisibleTo(fenster) and fenster.gruppe_massstab.aufgeklappt
    assert fenster.einst.referenz is Referenz.EIGEN
    assert fenster.label_strecke_hinweis.text().startswith("Foto senkrecht von oben")
    fenster.bild_laden(beispielbild_kopie)
    v = fenster.vorbereitet
    assert v.massstab_fehlt and fenster.ergebnis is None and not fenster.knopf_export.isEnabled()
    assert fenster.vorschau.modus is Modus.BEZUGSSTRECKE and fenster.knopf_strecke.isChecked()
    assert fenster.modus_aktionen[Modus.MESSEN].isChecked()   # das Messwerkzeug im Modus Bezugsstrecke
    assert "Linie über ein bekanntes Maß" in fenster.statusBar().currentMessage()
    assert fenster.statusBar()._zustaende[BEREICH_ERFASSUNG] == "warnung"
    assert fenster.label_strecke.text().startswith("Strecke fehlt")
    assert not fenster.messung_hinzufuegen((10.0, 10.0), (500.0, 10.0))     # kein Maß ohne Maßstab
    # Strecke da, Länge fehlt: weiter kein Maßstab, klarer Zustand
    assert fenster.bezugsstrecke_gezogen((100.0, 500.0), (1100.0, 500.0))
    assert v.massstab_fehlt and fenster.label_strecke.text().startswith("Länge fehlt")
    assert "Länge der Strecke" in fenster.statusBar().currentMessage()
    assert "±0,10 %" in fenster.label_strecke.text()
    fenster.feld_strecke_mm.setValue(70.0)
    assert not v.massstab_fehlt and fenster.ergebnis is not None and fenster.knopf_export.isEnabled()
    assert v.entzerrt.bild.shape[1] == round(v.original.shape[1] * 0.7)       # 1000 px = 70 mm bei 10 px/mm
    assert "70 mm" in fenster.statusBar().currentMessage()


def test_kurze_strecke_gibt_hinweis(fenster, beispielbild_kopie):
    _eigen(fenster)
    fenster.bild_laden(beispielbild_kopie)
    breite = fenster.vorbereitet.original.shape[1]
    fenster.bezugsstrecke_gezogen((100.0, 500.0), (100.0 + breite / 4, 500.0))
    assert "längere Strecke wählen" in fenster.label_strecke.text()
    assert fenster.label_strecke.property("rolle") == "warnung"


def test_kontrolle_ueber_quadrat_und_ohne_quadrat_keine_warnung(fenster, beispielbild_kopie, monkeypatch):
    _mit_massstab(fenster, beispielbild_kopie)
    assert "Abweichung" in fenster.label_quadrat.text()
    assert fenster.label_quadrat.property("rolle") == "erfolg"
    assert abs(fenster.vorbereitet.quadrat.kante_mm - 50.0) < 1.0
    fenster.feld_strecke_mm.setValue(40.0)                    # falsche Länge: das Quadrat zeigt es
    assert fenster.label_quadrat.property("rolle") == "warnung"
    assert any("Kalibrierquadrat misst" in w for w in fenster.ergebnis.warnungen)
    monkeypatch.setattr(pipeline, "quadrat_finden", lambda *_a, **_k: None)
    fenster.feld_strecke_mm.setValue(50.0)
    assert fenster.vorbereitet.quadrat is None
    assert fenster.label_quadrat.text() == "kein Quadrat im Bild"
    assert fenster.label_quadrat.property("rolle") == "wert"
    assert not any("Quadrat" in w for w in fenster.ergebnis.warnungen)


def test_endpunkt_ziehen_mit_lupe_und_neurechnen(fenster, beispielbild_kopie, app):
    _mit_massstab(fenster, beispielbild_kopie)
    fenster.show()
    fenster.modus_setzen(Modus.ZEIGER)                        # Endpunkte ziehen geht auch im Zeiger
    v = fenster.vorschau
    v.einpassen()
    app.processEvents()
    alt = fenster.vorbereitet.strecke
    breite_vorher = fenster.vorbereitet.entzerrt.bild.shape[1]
    start = v.mapFromScene(*_szene(fenster, alt[1]))
    ziel = start + QPoint(-40, 0)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(v.viewport(), ziel)
    assert v.lupe.isVisible() and v._bezug_zug == 1
    assert fenster.vorbereitet.strecke == alt                 # gerechnet wird erst beim Loslassen
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, ziel)
    assert not v.lupe.isVisible()
    neu = fenster.vorbereitet.strecke
    assert neu[0] == alt[0] and neu[1][0] < alt[1][0] - 5
    assert fenster.vorbereitet.entzerrt.bild.shape[1] > breite_vorher   # kürzere Strecke, gleiche Länge: größer
    fenster.rueckgaengig()
    assert fenster.vorbereitet.strecke == alt and fenster.vorbereitet.entzerrt.bild.shape[1] == breite_vorher


def test_pfeiltasten_schieben_um_ein_pixel_und_verschmelzen(fenster, beispielbild_kopie, app):
    _mit_massstab(fenster, beispielbild_kopie)
    alt = fenster.vorbereitet.strecke
    schritte = len(fenster.verlauf._zurueck)
    fenster.vorschau.setFocus()
    assert fenster._bezug_gewaehlt == 1
    for _ in range(3):
        QTest.keyClick(fenster.vorschau, Qt.Key_Right)
    assert fenster.vorbereitet.strecke == alt                 # erst nach kurzer Ruhe
    fenster.bezugtimer.timeout.emit()
    assert fenster.vorbereitet.strecke[1] == pytest.approx((alt[1][0] + 3, alt[1][1]))
    QTest.keyClick(fenster.vorschau, Qt.Key_Up)
    fenster.bezugtimer.timeout.emit()
    assert fenster.vorbereitet.strecke[1] == pytest.approx((alt[1][0] + 3, alt[1][1] - 1))
    assert len(fenster.verlauf._zurueck) == schritte + 1      # dicht aufeinander: ein Schritt
    fenster.rueckgaengig()
    assert fenster.vorbereitet.strecke == alt


def test_verlauf_zuruecksetzen_und_neues_bild(fenster, beispielbild_kopie):
    _mit_massstab(fenster, beispielbild_kopie)
    v = fenster.vorbereitet
    s = v.strecke
    fenster.regler_empfindlichkeit.setValue(80)
    fenster.alles_zuruecksetzen()                             # Strecke und Länge gehören zum Foto (F37)
    assert v.strecke == s and v.strecke_mm == 50.0 and not v.massstab_fehlt
    fenster.rueckgaengig()                                    # Zurücksetzen
    fenster.verlauf.abschliessen()
    fenster.rueckgaengig()                                    # Regler
    fenster.rueckgaengig()                                    # Länge
    assert v.strecke_mm is None and v.massstab_fehlt and fenster.feld_strecke_mm.value() == 0.0
    fenster.rueckgaengig()                                    # Strecke
    assert v.strecke is None
    fenster.wiederholen()
    fenster.wiederholen()
    assert v.strecke == s and v.strecke_mm == 50.0 and fenster.ergebnis is not None
    # Bezug gewechselt und zurück: dasselbe Foto bekommt Strecke und Länge wieder
    fenster.auswahl_referenz.setCurrentIndex(fenster.auswahl_referenz.findData(Referenz.A4))
    assert fenster.vorbereitet.original is None and fenster.vorbereitet.strecke is None
    _eigen(fenster)
    assert fenster.vorbereitet.strecke == s and fenster.vorbereitet.strecke_mm == 50.0


def test_pinsel_dann_bezug_aendern_dann_zweimal_rueckgaengig(fenster, beispielbild_kopie):
    _mit_massstab(fenster, beispielbild_kopie)
    k = fenster.vorbereitet.korrektur
    fenster.pinselstrich([(300.0, 300.0), (320.0, 300.0)])
    assert not k.leer
    fenster.feld_strecke_mm.setValue(55.0)
    assert fenster.vorbereitet.korrektur is k and not k.leer   # Pinselstriche skalieren mit
    fenster.rueckgaengig()                                    # Länge
    fenster.rueckgaengig()                                    # Pinsel
    assert k.leer and fenster.vorbereitet.strecke_mm == 50.0


def test_rechtsklick_messstrecke_als_bezugsstrecke(fenster, beispielbild_kopie, app):
    fenster.bild_laden(beispielbild_kopie)                    # Bezug A4
    assert fenster.einst.referenz is Referenz.A4
    kante_a4 = fenster.vorbereitet.quadrat.kante_mm
    fenster.messung_hinzufuegen((100.0, 100.0), (600.0, 100.0))      # 50 mm im entzerrten Bild
    gefragt = []
    fenster.laengen_abfrage = lambda vorschlag: (gefragt.append(vorschlag), 50.0)[1]
    fenster.menue_abfrage = lambda texte: "Als Bezugsstrecke verwenden …"
    assert fenster.messung_menue(1500.0, 1500.0) is None      # neben der Strecke: kein Menü
    assert fenster.messung_menue(300.0, 102.0) == "Als Bezugsstrecke verwenden …"
    assert gefragt == [50.0]
    assert fenster.einst.referenz is Referenz.EIGEN and fenster.auswahl_referenz.currentData() is Referenz.EIGEN
    v = fenster.vorbereitet
    assert v.strecke_mm == 50.0 and not v.massstab_fehlt
    # über die Entzerrung zurück ins Foto: der neue Maßstab misst das Quadrat fast wie A4
    assert v.quadrat.kante_mm == pytest.approx(kante_a4, rel=0.03)
    # Menü mit beiden Einträgen; „Messung entfernen“ entfernt sie
    fenster.messung_hinzufuegen((100.0, 300.0), (600.0, 300.0))
    texte = []
    fenster.menue_abfrage = lambda t: (texte.extend(t), "Messung entfernen")[1]
    fenster.messung_menue(300.0, 301.0)
    assert texte == ["Als Bezugsstrecke verwenden …", "Messung entfernen"] and fenster.messungen == []


def test_rechtsklick_mit_der_maus_oeffnet_das_menue(fenster, beispielbild_kopie, app):
    fenster.show()
    fenster.bild_laden(beispielbild_kopie)
    fenster.modus_setzen(Modus.MESSEN)
    fenster.messung_hinzufuegen((100.0, 100.0), (600.0, 100.0))
    menues = []
    fenster.menue_abfrage = lambda t: (menues.append(t), None)[1]
    v = fenster.vorschau
    app.processEvents()
    pos = v.mapFromScene(350.0, 100.0)
    QTest.mousePress(v.viewport(), Qt.RightButton, Qt.NoModifier, pos)
    QTest.mouseRelease(v.viewport(), Qt.RightButton, Qt.NoModifier, pos)
    assert menues and menues[0][0] == "Als Bezugsstrecke verwenden …"
    assert len(fenster.messungen) == 1                        # ohne Wahl bleibt die Strecke


def test_esc_im_messen_laesst_die_bezugsstrecke(fenster, beispielbild_kopie):
    _mit_massstab(fenster, beispielbild_kopie)
    fenster.modus_setzen(Modus.MESSEN)
    fenster.messung_hinzufuegen((100.0, 100.0), (600.0, 100.0))
    QTest.keyClick(fenster.vorschau, Qt.Key_Escape)
    assert fenster.messungen == [] and fenster.vorbereitet.strecke is not None
    fenster.modus_setzen(Modus.BEZUGSSTRECKE)
    QTest.keyClick(fenster.vorschau, Qt.Key_Escape)
    assert fenster.vorschau.modus is Modus.ZEIGER and fenster.vorbereitet.strecke is not None


def test_weiterbearbeiten_bringt_strecke_und_laenge_zurueck(fenster, beispielbild_kopie, tmp_path):
    fenster.hauptordner_setzen(tmp_path / "Haupt")
    _mit_massstab(fenster, beispielbild_kopie)
    s = fenster.vorbereitet.strecke
    [neu] = fenster.in_bibliothek_uebernehmen([0], [Uebernahmeangaben("Messschieber", "Messzeug")])
    eintrag = Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(neu.kennung)
    assert eintrag.herkunft.bezug == "eigen" and np.allclose(eintrag.herkunft.strecke, s, atol=1e-3)
    assert eintrag.herkunft.strecke_mm == 50.0
    fenster.auswahl_referenz.setCurrentIndex(fenster.auswahl_referenz.findData(Referenz.A4))
    assert fenster.eintrag_weiterbearbeiten(neu.kennung)
    v = fenster.vorbereitet
    assert fenster.einst.referenz is Referenz.EIGEN and np.allclose(v.strecke, s, atol=1e-3)
    assert v.strecke_mm == 50.0 and not v.massstab_fehlt


def test_neues_foto_beginnt_ohne_strecke_und_laenge(fenster, beispielbild_kopie, tmp_path):
    """Strecke und Länge gehören zum Foto: ein anderes Foto beginnt leer, auch eine vorab eingegebene Länge gilt
    nur für das erste Foto. Zurück zum ersten Foto sind beide wieder da."""
    import shutil
    zweites = tmp_path / "zweites.jpeg"
    shutil.copy(BEISPIELBILD, zweites)
    _eigen(fenster)
    fenster.feld_strecke_mm.setValue(50.0)                    # vorab, ohne Bild
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.vorbereitet.strecke_mm == 50.0 and fenster.vorbereitet.massstab_fehlt
    p0, p1 = _quadratkante_im_foto()
    fenster.bezugsstrecke_gezogen(_szene(fenster, p0), _szene(fenster, p1))
    assert not fenster.vorbereitet.massstab_fehlt
    s = fenster.vorbereitet.strecke
    fenster.bild_laden(zweites)
    v = fenster.vorbereitet
    assert v.strecke is None and v.strecke_mm is None and v.massstab_fehlt
    assert fenster.feld_strecke_mm.value() == 0.0
    fenster.bild_laden(beispielbild_kopie)
    assert fenster.vorbereitet.strecke == s and fenster.vorbereitet.strecke_mm == 50.0


# Nacharbeit nach der Prüfung (Fable)

def test_klick_neben_endpunkt_waehlt_nur_aus(fenster, beispielbild_kopie, app):
    """Klick mit Versatz auf einen Endpunkt ohne Bewegung: nur Auswahl, kein Schritt, kein Neuskalieren. Ziehen
    verschiebt um den Mausweg, der Greifversatz bleibt."""
    _mit_massstab(fenster, beispielbild_kopie)
    fenster.show()
    fenster.modus_setzen(Modus.ZEIGER)
    v = fenster.vorschau
    v.einpassen()
    app.processEvents()
    alt = fenster.vorbereitet.strecke
    bild_vorher = fenster.vorbereitet.entzerrt.bild
    schritte = len(fenster.verlauf._zurueck)
    endpunkt = v.mapFromScene(*_szene(fenster, alt[0]))
    klick = endpunkt + QPoint(6, 4)                           # innerhalb des Fangs, neben der Mitte
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, klick)
    assert fenster._bezug_gewaehlt == 0 and fenster.vorbereitet.strecke == alt
    assert len(fenster.verlauf._zurueck) == schritte and fenster.vorbereitet.entzerrt.bild is bild_vorher
    zoom = v.transform().m11()
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, klick)
    QTest.mouseMove(v.viewport(), klick + QPoint(0, 30))
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, klick + QPoint(0, 30))
    neu = fenster.vorbereitet.strecke
    faktor = fenster.vorbereitet.original.shape[1] / bild_vorher.shape[1]     # Szene -> Foto (vor dem Neuskalieren)
    assert neu[0][0] == pytest.approx(alt[0][0], abs=2 * faktor / zoom)        # kein Sprung zur Klickposition
    assert neu[0][1] - alt[0][1] == pytest.approx(30 / zoom * faktor, abs=2 * faktor / zoom)
    assert len(fenster.verlauf._zurueck) == schritte + 1


def test_pfeiltasten_nur_nach_auswahl_im_selben_modus(fenster, beispielbild_kopie):
    _mit_massstab(fenster, beispielbild_kopie)
    alt = fenster.vorbereitet.strecke
    for modus in (Modus.ZEIGER, Modus.PINSEL, Modus.FEINSCHLIFF, Modus.MESSEN):
        fenster.modus_setzen(modus)                           # Moduswechsel hebt die Wahl auf
        fenster.vorschau.setFocus()
        QTest.keyClick(fenster.vorschau, Qt.Key_Right)
        fenster.bezugtimer.timeout.emit()
        assert fenster._bezug_gewaehlt is None and fenster.vorbereitet.strecke == alt, modus


def test_esc_beim_ziehen_stellt_den_stand_wieder_her(fenster, beispielbild_kopie, app):
    _mit_massstab(fenster, beispielbild_kopie)
    fenster.show()
    fenster.modus_setzen(Modus.ZEIGER)
    v = fenster.vorschau
    v.einpassen()
    app.processEvents()
    alt = fenster.vorbereitet.strecke
    schritte = len(fenster.verlauf._zurueck)
    start = v.mapFromScene(*_szene(fenster, alt[1]))
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(v.viewport(), start + QPoint(-40, 0))
    fenster.neu_rechnen()                                     # Neurechnen mitten im Ziehen übernimmt nichts
    assert v._bezug_zug == 1 and fenster._bezug_temp is not None
    assert fenster.vorbereitet.strecke == alt
    QTest.keyClick(v, Qt.Key_Escape)
    assert v._bezug_zug is None and fenster._bezug_temp is None and not v.lupe.isVisible()
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, start + QPoint(-40, 0))
    assert fenster.vorbereitet.strecke == alt and len(fenster.verlauf._zurueck) == schritte


def test_unplausible_laenge_aus_a4_laesst_alles_beim_alten(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    v = fenster.vorbereitet
    fenster.messung_hinzufuegen((100.0, 100.0), (600.0, 100.0))
    fenster.laengen_abfrage = lambda _vorschlag: 4000.0
    fenster.menue_abfrage = lambda _texte: "Als Bezugsstrecke verwenden …"
    fenster.messung_menue(300.0, 102.0)
    assert fenster.einst.referenz is Referenz.A4 and fenster.auswahl_referenz.currentData() is Referenz.A4
    assert fenster.vorbereitet is v and len(fenster.messungen) == 1
    assert "unplausibel" in fenster.statusBar().currentMessage()
    assert not fenster._massstab_vorgabe


def test_maske_pixelgleich_nach_laenge_und_rueckgaengig(fenster, beispielbild_kopie):
    _mit_massstab(fenster, beispielbild_kopie)
    k = fenster.vorbereitet.korrektur
    fenster.pinselstrich([(300.0, 300.0), (500.0, 420.0)])
    fenster.pinselstrich([(320.0, 700.0), (700.0, 320.0)])
    vorher = k.werkzeug.copy()
    fenster.feld_strecke_mm.setValue(51.3)
    assert k.werkzeug.shape != vorher.shape
    fenster.rueckgaengig()
    assert np.array_equal(k.werkzeug, vorher)
    for i in range(40):                                       # hin und her ohne Wandern
        fenster.feld_strecke_mm.setValue(50.0 + (i % 2) * 0.7)
    fenster.feld_strecke_mm.setValue(50.0)
    assert np.array_equal(k.werkzeug, vorher)


def test_korrektur_wandert_nicht_und_rueckgaengig_ist_exakt():
    k = Korrektur(1500, 2000)
    k.pinsel([(300, 300), (900, 700)], 1.0)
    erster = k.werkzeug.copy()
    k.pinsel([(320, 700), (900, 320)], 0.3)
    ref = k.werkzeug.copy()
    rng = np.random.default_rng(1)
    for _ in range(40):
        f = rng.uniform(0.8, 1.2)
        k.groesse_setzen(int(round(1500 * f)), int(round(2000 * f)))
    k.groesse_setzen(1500, 2000)
    assert np.array_equal(k.werkzeug, ref)
    k.groesse_setzen(1650, 2200)
    k.rueckgaengig()
    k.groesse_setzen(1500, 2000)
    assert np.array_equal(k.werkzeug, erster)                 # Rückgängig im fremden Raster, zurück pixelgleich


def test_ueber_massstab_fehlt_skalieren_anker_und_handkonturen():
    """50 mm -> Länge gelöscht -> 100 mm: Anker und Hand-Konturen skalieren vom letzten gültigen Maßstab aus."""
    s = _quadratkante_im_foto()
    v = vorbereiten(BEISPIELBILD, referenz=Referenz.EIGEN, strecke=s, strecke_mm=50.0)
    h, b = v.entzerrt.bild.shape[:2]
    v.profile.append(Profil((400.0, 300.0), WerkzeugEinstellungen()))
    quadrat = [(10.0, 10.0), (20.0, 10.0), (20.0, 20.0), (10.0, 20.0)]
    v.handkonturen.append(Handkontur((400.0, 300.0), Kontur([Segment(quadrat[i], quadrat[(i + 1) % 4])
                                                              for i in range(4)]), v.korrektur.stand()))
    v.korrektur.pinsel([(400.0, 300.0)], 2.0, Ziel.WERKZEUG)
    assert neu_skalieren(v, s, None) is None and v.massstab_fehlt
    neu_skalieren(v, s, 100.0)
    h2, b2 = v.entzerrt.bild.shape[:2]
    kx, ky = b2 / b, h2 / h
    assert kx == pytest.approx(2.0, abs=0.01) and ky == pytest.approx(2.0, abs=0.01)
    assert v.profile[0].punkt == pytest.approx((400.0 * kx, 300.0 * ky))
    hand = v.handkonturen[0]
    assert hand.punkt == pytest.approx((400.0 * kx, 300.0 * ky))
    assert hand.kontur.segmente[1].start[0] == pytest.approx(20.0 * kx)
    # y in mm von unten: die Pixelzeile skaliert mit ky
    assert hand.kontur.segmente[1].start[1] == pytest.approx((h2 - (h - 10.0 * PX_PRO_MM) * ky) / PX_PRO_MM)
    assert hand.pinsel_stand.shape == tuple(v.foto_form[:2]) and v.korrektur.werkzeug.shape == (h2, b2)
    assert v.korrektur.werkzeug[int(300 * ky), int(400 * kx)] == 255


def test_massstab_fehlt_nach_massstab_speichert_pinsel(tmp_path):
    import shutil
    bild = tmp_path / "foto.jpeg"
    shutil.copy(BEISPIELBILD, bild)
    s = _quadratkante_im_foto()
    v = vorbereiten(bild, referenz=Referenz.EIGEN, strecke=s, strecke_mm=50.0)
    v.korrektur.pinsel([(400.0, 300.0)], 2.0, Ziel.WERKZEUG)
    neu_skalieren(v, s, None)
    v.korrektur_speichern()
    w = vorbereiten(bild, referenz=Referenz.EIGEN, strecke=s, strecke_mm=50.0)
    assert not w.korrektur.leer


def test_per_klick_gewaehltes_quadrat_bleibt_beim_neuskalieren(monkeypatch):
    """Nur ein per Klick gewähltes Quadrat wird an seiner Stelle gesucht, auch über „Maßstab fehlt“ hinweg;
    sonst genügt die eine automatische Suche."""
    s = _quadratkante_im_foto()
    v = vorbereiten(BEISPIELBILD, referenz=Referenz.EIGEN, strecke=s, strecke_mm=50.0)
    mitte = v.quadrat.mitte
    gefragt = []
    original = pipeline.quadrat_finden
    monkeypatch.setattr(pipeline, "quadrat_finden",
                        lambda bild, punkt=None: (gefragt.append(punkt), original(bild, punkt))[1])
    neu_skalieren(v, s, 52.0)
    assert gefragt == [None]                                  # automatisch: genau eine Suche
    assert quadrat_neu_waehlen(v, v.quadrat.mitte)
    gefragt.clear()
    neu_skalieren(v, s, None)
    assert v.quadrat is None and v.quadrat_klick is not None
    neu_skalieren(v, s, 55.0)
    assert len(gefragt) == 1 and gefragt[0] == pytest.approx((mitte[0] * 1.1, mitte[1] * 1.1), rel=0.01)
    assert v.quadrat is not None


def test_herkunft_ungerundet_und_vorgabe_ohne_strecke(fenster, beispielbild_kopie):
    s = ((1.23456789, 2.0), (300.000123456, 400.5))
    e = Eintrag(name="x", aussen=Kontur([Segment((0, 0), (1, 0)), Segment((1, 0), (1, 1)), Segment((1, 1), (0, 0))]),
                herkunft=Herkunft(bild="a.jpg", bezug="eigen", strecke=s, strecke_mm=100.0))
    daten = e.nach_json()
    daten["kennung"] = daten.get("kennung") or "k1"
    assert Eintrag.aus_json(daten).herkunft.strecke == s
    # Vorgabe ohne Strecke (alter Eintrag): die Strecke der Sitzung für dieses Foto gilt
    _mit_massstab(fenster, beispielbild_kopie)
    strecke = fenster.vorbereitet.strecke
    fenster._massstab_vorgabe[fenster.vorbereitet.pfad] = (None, None)
    fenster.bild_laden(fenster.vorbereitet.pfad)
    assert fenster.vorbereitet.strecke == strecke and fenster.vorbereitet.strecke_mm == 50.0


# Bezugsraster (zweite Fable-Prüfung N1, N2)

def _hand_mit_strich(monkeypatch):
    """Wie k2.py: Strich S1 über den Rand einer Hand-Kontur, vor ihr gemalt; Erkennung abgeschaltet."""
    monkeypatch.setattr(pipeline, "_erkennung_vorbereiten", lambda v, q: v.cache_fein.clear())
    s = _quadratkante_im_foto()
    v = vorbereiten(BEISPIELBILD, referenz=Referenz.EIGEN, strecke=s, strecke_mm=50.0)
    h = v.entzerrt.bild.shape[0]
    v.korrektur.pinsel([(300.0, 500.0), (700.0, 520.0), (900.0, 800.0)], 1.5, Ziel.WERKZEUG)
    y_o, y_u = (h - 400) / PX_PRO_MM, (h - 700) / PX_PRO_MM
    q = [(40.0, y_u), (80.0, y_u), (80.0, y_o), (40.0, y_o)]
    hand = Handkontur((600.0, 550.0), Kontur([Segment(q[i], q[(i + 1) % 4]) for i in range(4)]), v.korrektur.stand())
    v.handkonturen.append(hand)
    return v, s


def _hand_unveraendert(v):
    hand = v.handkonturen[0]
    kontur, umriss = handkontur_mit_pinsel(hand, v.korrektur, v.entzerrt.bild.shape[0], 1.0, 0.1,
                                           Darstellung.POLYGON)
    return umriss is None and len(kontur.segmente) == 4 and kontur == hand.kontur


def test_hand_kontur_bleibt_bei_jedem_massstab(monkeypatch):
    v, s = _hand_mit_strich(monkeypatch)
    assert _hand_unveraendert(v)
    for laenge in (50.1, 50.7, 51.3, 49.2, 55.0, 43.0, 61.7, 50.0):
        neu_skalieren(v, s, laenge)
        assert _hand_unveraendert(v), laenge


def test_hand_kontur_bleibt_nach_malen_im_fremden_raster(monkeypatch):
    v, s = _hand_mit_strich(monkeypatch)
    neu_skalieren(v, s, 51.3)
    v.korrektur.pinsel([(100.0, 100.0), (150.0, 100.0)], 1.0, Ziel.WERKZEUG)    # weit weg von der Hand-Kontur
    assert _hand_unveraendert(v)
    neu_skalieren(v, s, 52.1)
    assert _hand_unveraendert(v)
    v, s = _hand_mit_strich(monkeypatch)
    neu_skalieren(v, s, 40.0)
    v.korrektur.pinsel([(100.0, 100.0), (150.0, 100.0)], 1.0, Ziel.WERKZEUG)
    neu_skalieren(v, s, 50.0)
    assert _hand_unveraendert(v)


def test_hand_kontur_bleibt_mit_kopie(monkeypatch):
    v, s = _hand_mit_strich(monkeypatch)
    neu_skalieren(v, s, 51.3)
    v.handkonturen[:] = [h.kopie() for h in v.handkonturen]     # wie ein Verlaufsschritt
    neu_skalieren(v, s, 52.1)
    assert _hand_unveraendert(v)
    neu_skalieren(v, s, 50.0)
    assert _hand_unveraendert(v)


def test_strich_nach_der_hand_kontur_zaehlt_weiter(monkeypatch):
    """Gegenprobe: ein später gemalter Strich an der Hand-Kontur erweitert sie in jedem Raster."""
    v, s = _hand_mit_strich(monkeypatch)
    neu_skalieren(v, s, 45.0)
    k = 45.0 / 50.0
    v.korrektur.pinsel([(820.0 * k, 450.0 * k), (1000.0 * k, 450.0 * k)], 1.0, Ziel.WERKZEUG)
    for laenge in (45.0, 52.0, 50.0):
        neu_skalieren(v, s, laenge)
        assert not _hand_unveraendert(v), laenge


def test_rueckgaengig_im_kleinen_raster_ist_exakt():
    """N2: verkleinern, malen, rückgängig, zurück: pixelgleich zum Stand vorher."""
    k = Korrektur(1500, 2000)
    k.pinsel([(300, 300), (900, 700)], 1.0)
    ref = k.werkzeug.copy()
    k.groesse_setzen(600, 800)
    assert k.pinsel([(100, 100), (500, 300)], 0.8)
    assert k.rueckgaengig()
    k.groesse_setzen(1500, 2000)
    assert np.array_equal(k.werkzeug, ref)
    assert k.wiederholen() and k.werkzeug.any()


def test_strich_ohne_treffer_im_bezugsraster_ist_kein_schritt():
    k = Korrektur(100, 100)
    k.groesse_setzen(1000, 1000)
    assert not k.pinsel([(2.0, 2.0)], 0.1)                    # trifft keine Pixelmitte des Bezugsrasters
    assert not k.rueckgaengig_moeglich and k.leer
    assert k.pinsel([(55.0, 55.0)], 0.3) and k.werkzeug.flags.c_contiguous


# Zweite Fable-Prüfung: N3–N5

def test_feinabgleich_mitten_im_ziehen_einer_neuen_strecke(fenster, beispielbild_kopie, app):
    """N3: Feinabgleich und Neuzeichnen lassen eine laufende neue Strecke weiterlaufen; Loslassen übernimmt sie."""
    _mit_massstab(fenster, beispielbild_kopie)
    fenster.show()
    fenster.modus_setzen(Modus.BEZUGSSTRECKE)
    v = fenster.vorschau
    v.einpassen()
    app.processEvents()
    alt = fenster.vorbereitet.strecke
    start = QPoint(60, 60)
    ziel = start + QPoint(250, 0)
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(v.viewport(), ziel)
    assert v._bezug_start is not None and fenster._bezug_temp is not None
    fenster._feinabgleich()
    assert fenster.feintimer.isActive()                       # verschoben, nicht gerechnet
    fenster.neu_rechnen()
    assert v._bezug_start is not None and fenster._bezug_temp is not None
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, ziel)
    neu = fenster.vorbereitet.strecke
    assert neu != alt and strecke_px(neu) > 100
    assert v._bezug_start is None and fenster._bezug_temp is None


def test_greifen_uebernimmt_wartende_pfeiltasten(fenster, beispielbild_kopie, app):
    """N4: Pfeiltasten noch nicht gerechnet, dann einen Endpunkt greifen: erst die Pfeile, dann das Ziehen."""
    _mit_massstab(fenster, beispielbild_kopie)
    fenster.show()
    fenster.modus_setzen(Modus.ZEIGER)
    v = fenster.vorschau
    v.einpassen()
    app.processEvents()
    alt = fenster.vorbereitet.strecke
    fenster._bezug_gewaehlt = 1
    v.setFocus()
    for _ in range(3):
        QTest.keyClick(v, Qt.Key_Right)
    assert fenster.bezugtimer.isActive() and fenster.vorbereitet.strecke == alt
    start = v.mapFromScene(*_szene(fenster, alt[0]))
    QTest.mousePress(v.viewport(), Qt.LeftButton, Qt.NoModifier, start)
    assert not fenster.bezugtimer.isActive()
    assert fenster.vorbereitet.strecke[1] == pytest.approx((alt[1][0] + 3, alt[1][1]))
    assert v._bezug_zug == 0
    QTest.mouseMove(v.viewport(), start + QPoint(0, 40))
    fenster.bezugtimer.timeout.emit()                         # ein später Zeitgeber übernimmt nichts
    QTest.mouseRelease(v.viewport(), Qt.LeftButton, Qt.NoModifier, start + QPoint(0, 40))
    neu = fenster.vorbereitet.strecke
    assert neu[1] == pytest.approx((alt[1][0] + 3, alt[1][1])) and neu[0][1] > alt[0][1] + 5


def test_zu_kurze_strecke_wird_mit_meldung_abgelehnt(fenster, beispielbild_kopie):
    """N5: unter 10 Pixeln im Foto gibt es keinen Maßstab, auch nicht über das Rechtsklickmenü."""
    fenster.bild_laden(beispielbild_kopie)                    # Bezug A4
    fenster.messung_hinzufuegen((100.0, 100.0), (104.0, 100.0))
    gefragt = []
    fenster.laengen_abfrage = lambda vorschlag: (gefragt.append(vorschlag), 1.0)[1]
    fenster.menue_abfrage = lambda _texte: "Als Bezugsstrecke verwenden …"
    fenster.messung_menue(102.0, 100.0)
    assert gefragt == [] and fenster.einst.referenz is Referenz.A4
    assert "zu kurz" in fenster.statusBar().meldung(BEREICH_ERFASSUNG)
    _mit_massstab(fenster, beispielbild_kopie)
    alt = fenster.vorbereitet.strecke
    assert not fenster._massstab_aendern(((500.0, 500.0), (506.0, 500.0)), 1.0, "x")
    assert fenster.vorbereitet.strecke == alt and "zu kurz" in fenster.statusBar().meldung(BEREICH_ERFASSUNG)


# Dritte Fable-Prüfung

def test_zuruecksetzen_raeumt_quadrat_klick_und_rueckgaengig_stellt_ihn_her(fenster, beispielbild_kopie):
    _mit_massstab(fenster, beispielbild_kopie)
    v = fenster.vorbereitet
    assert quadrat_neu_waehlen(v, v.quadrat.mitte)
    klick = v.quadrat_klick
    fenster.regler_empfindlichkeit.setValue(80)
    fenster.alles_zuruecksetzen()
    assert v.quadrat_klick is None
    fenster.rueckgaengig()
    assert v.quadrat_klick == klick


def test_abgelehnte_pfeiltasten_zeichnen_die_gueltige_strecke(fenster, beispielbild_kopie, monkeypatch):
    _mit_massstab(fenster, beispielbild_kopie)
    alt = fenster.vorbereitet.strecke
    gezeichnet = []
    original = fenster._bezug_zeichnen
    monkeypatch.setattr(fenster, "_bezug_zeichnen", lambda: (gezeichnet.append(fenster._strecke()), original())[1])
    fenster._bezug_temp = ((500.0, 500.0), (503.0, 500.0))     # wie eine Serie, die zu kurz endet
    fenster.bezugtimer.start()
    fenster.bezug_pfeile_abschliessen()
    assert fenster.vorbereitet.strecke == alt and fenster._bezug_temp is None
    assert gezeichnet and gezeichnet[-1] == alt
