# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 124: Mindestbreite des Hauptfensters je Seite, kein Überdecken in der Gruppe Sicherung. Block 126: feste
Größe des Optionen-Dialogs, jede Seite ohne Überdecken. Die Prüfungen stehen in `fensterpruefung.py`, damit Block 123 sie je Sprache wiederholen kann."""

import json
from dataclasses import replace

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QApplication

from fensterpruefung import (
    LANGE_MELDUNG,
    MINDESTBREITE_ZIEL,
    OPTIONEN_GROESSE_ZIEL,
    SEITEN,
    breiten_je_seite,
    mindestbreite_hauptfenster,
    ueberlappungen,
)
from werkzeugkontur import pipeline, stil
from werkzeugkontur.bausteine import BREITE_INSPEKTOR, inhalt_breite_ok
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import Hauptfenster
from werkzeugkontur.gui_optionen import OptionenDialog


@pytest.fixture(scope="module", autouse=True)
def _ohne_fremde_fenster():
    """Wie in test_farbmodus.py: Der helle Durchlauf wechselt das Stylesheet der Anwendung, das poliert alle offenen
    Fenster neu. Fenster früherer Tests werden deshalb vorher geschlossen; danach gilt wieder dunkel."""
    from PySide6.QtCore import QCoreApplication, QEvent
    a = QApplication.instance() or QApplication([])
    for w in QApplication.topLevelWidgets():
        w.close()
        w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()
    yield
    stil.modus_setzen("dunkel")
    stil.anwenden(a)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(params=["dunkel", "hell"])
def fenster(request, tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_a: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Messschieber mit einem recht langen Namen", _rechteck(238, 77), "Messzeug", hoehe_mm=16.0,
                          kennung="mess"))
    einst = tmp_path / "einstellungen.json"
    einst.write_text(json.dumps({"farbmodus": request.param}), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=einst)
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    QApplication.processEvents()
    yield f
    f.close()
    stil.modus_setzen("dunkel")


def _inspektoren(f):
    return {"Erfassung": f.inspektor_erfassung, "Bibliotheken": f.bibliothek_ansicht.inspektor,
            "Einsatz": f.einsatz_ansicht.inspektor, "Schublade": f.schublade_ansicht.inspektor}


def test_mindestbreite_je_seite(fenster):
    """Auf jeder Seite, mit einer Meldung länger als das Fenster: Mindestbreite unter dem Ziel, und bei dieser Breite
    bleibt der Inspektor 380 px breit und schneidet nichts ab."""
    f = fenster
    f.bereich_setzen(SEITEN["Einsatz"])
    f.einsatz_ansicht.rueckfrage = lambda *_a: True
    f.einsatz_ansicht.hinzufuegen("mess")
    inspektoren = _inspektoren(f)
    for name, index in SEITEN.items():
        f.bereich_setzen(index)
        f.statusBar().showMessage(LANGE_MELDUNG)
        breite = mindestbreite_hauptfenster(f)
        assert breite <= MINDESTBREITE_ZIEL, f"{name}: {breite} px, {breiten_je_seite(f)}"
        f.resize(breite, 900)
        QApplication.processEvents()
        assert f.width() == breite
        insp = inspektoren[name]
        assert insp.width() == BREITE_INSPEKTOR and inhalt_breite_ok(insp), name
        f.resize(1440, 900)


def test_lange_meldung_verbreitert_das_fenster_nicht(fenster):
    """Früher verbreiterte eine lange Meldung in der Statuszeile das ganze Fenster (über 1400 px). Jetzt kürzt sie mit
    „…“; der volle Text steht dann im Tooltip und bleibt über currentMessage lesbar. Kurze Meldungen ohne Tooltip."""
    f = fenster
    f.bereich_setzen(SEITEN["Einsatz"])
    f.statusBar().showMessage("kurz")
    ohne = mindestbreite_hauptfenster(f)
    assert f.statusBar().text.toolTip() == ""
    f.statusBar().showMessage(LANGE_MELDUNG)
    assert mindestbreite_hauptfenster(f) == ohne
    f.resize(ohne, 900)                                  # bei Mindestbreite passt die Meldung nicht: gekürzt
    QApplication.processEvents()
    text = f.statusBar().text
    assert text.gekuerzt()
    assert text.text() == text.toolTip() == f.statusBar().currentMessage() == LANGE_MELDUNG
    assert breiten_je_seite(f)["Statuszeile"] < 200


def _optionen_lang(f, tmp_path):
    """Optionen mit langen Pfaden in beiden Zielen, einem Fehlertext und neun Druckern: der ungünstigste Fall für
    Sicherung und Drucker."""
    lang = tmp_path / "Ein sehr langer Ordnername für die Sicherungen von PasstScho in der Werkstatt" / "2026"
    s = replace(f.optionen.sicherung, ziel1=lang, ziel2=lang / "zweites Ziel auf dem Netzlaufwerk",
                fehler1="Sicherung fehlgeschlagen: Das Ziel ist nicht erreichbar (Netzlaufwerk getrennt).")
    o = replace(f.optionen, sicherung=s)
    return o.mit_drucker(list(o.drucker) + [o.drucker[i % 3].umbenannt(f"Eigener Drucker mit langem Namen {i}")
                                            for i in range(5)])


def _fuss_sichtbar(d) -> bool:
    """Version, „Abbrechen“ und „Übernehmen“ liegen sichtbar ganz im Dialog."""
    return all(w.isVisible() and d.rect().contains(w.geometry().translated(w.parentWidget().mapTo(d, w.pos()) - w.pos()))
               for w in (d.label_version, d.knopf_abbrechen, d.knopf_uebernehmen))


def _seiten_pruefen(d, senkrecht: bool = True) -> None:
    """Jede Seite einmal zeigen: kein Überdecken, nichts abgeschnitten, waagrecht kein Bildlauf, Fuß sichtbar; mit
    `senkrecht` (volle Größe) auch senkrecht kein Bildlauf."""
    for bereich in d.BEREICHE:
        d.bereich_zeigen(bereich)
        QApplication.processEvents()
        assert d.bereich == bereich and d.seiten.currentWidget().isAncestorOf(d.scrolls[bereich])
        assert d.scrolls[bereich].horizontalScrollBar().maximum() == 0, bereich
        if senkrecht:
            assert d.scrolls[bereich].verticalScrollBar().maximum() == 0, bereich
        assert ueberlappungen(d) == [], bereich
        assert _fuss_sichtbar(d), bereich


@pytest.mark.parametrize("verfuegbar, breite", [
    (812, 1400),        # 1440 × 900 bei 100 %, abzüglich Taskleiste und 40 px
    (680, 1326),        # 1366 × 768 bei 100 % (Block 132)
    (632, 1112),        # 1440 × 900 bei 125 % (1152 × 720 logisch)
])
def test_optionen_feste_groesse_jede_seite(fenster, tmp_path, verfuegbar, breite):
    """Block 126 (UI15): feste Größe, die nicht mit dem Inhalt wächst; jede Seite hell und dunkel ohne Überdecken und
    ohne abgeschnittene Felder und ohne Bildlauf (lange Pfade, Fehlertext, acht Drucker: die Liste scrollt in
    sich)."""
    f = fenster
    d = OptionenDialog(_optionen_lang(f, tmp_path), f)
    try:
        d.show()
        d.groesse_anpassen(verfuegbar, breite)
        QApplication.processEvents()
        assert d.size() == QSize(*OPTIONEN_GROESSE_ZIEL) == d.minimumSize() == d.maximumSize(), d.size()
        _seiten_pruefen(d)
        d.bereich_zeigen("sicherung")
        QApplication.processEvents()
        assert ueberlappungen(d.gruppe_sicherung) == []
        assert d.liste_drucker.count() == 9 and d.liste_drucker.verticalScrollBar().maximum() > 0
        for bereich, label, pfad in (("ablage", d.label_hauptordner, d.optionen.hauptordner),
                                     ("sicherung", d.label_ziele[1], d.optionen.sicherung.ziel1),
                                     ("sicherung", d.label_ziele[2], d.optionen.sicherung.ziel2)):
            d.bereich_zeigen(bereich)
            QApplication.processEvents()
            assert label.text() == label.toolTip() == str(pfad)              # schon beim Bau, nicht erst nach setText
            assert label.width() >= 180, (label.text(), label.width())
            assert label.textInteractionFlags() & Qt.TextSelectableByMouse
    finally:
        d.close()


def test_optionen_scrollt_auf_kleinem_bildschirm(fenster, tmp_path):
    f = fenster
    d = OptionenDialog(_optionen_lang(f, tmp_path), f, bereich="sicherung")
    try:
        d.show()
        d.groesse_anpassen(460, 1400)
        QApplication.processEvents()
        assert d.height() == 460 and d.width() == OPTIONEN_GROESSE_ZIEL[0]
        scroll = d.scrolls["sicherung"]
        leiste = scroll.verticalScrollBar()
        assert leiste.maximum() > 0                       # bei voller Größe 0 (test_optionen_feste_groesse_jede_seite)
        assert _fuss_sichtbar(d)                                             # Fuß bleibt stehen
        letztes = d.feld_anzahl
        sichtbar = scroll.viewport().rect()
        assert not sichtbar.contains(letztes.mapTo(scroll.viewport(), letztes.rect().bottomRight()))
        leiste.setValue(leiste.maximum())                                    # per Bildlauf erreichbar
        QApplication.processEvents()
        assert sichtbar.contains(letztes.mapTo(scroll.viewport(), letztes.rect().bottomRight()))
        _seiten_pruefen(d, senkrecht=False)
    finally:
        d.close()


def test_pruefung_findet_ueberdecken():
    """Gegenprobe für `ueberlappungen`: ein Label über einem Knopf und ein zu niedriges umbrechendes Label."""
    from PySide6.QtWidgets import QLabel, QPushButton, QWidget
    QApplication.instance() or QApplication([])
    w = QWidget()
    w.resize(300, 200)
    knopf = QPushButton("Knopf", w)
    knopf.setGeometry(10, 10, 120, 30)
    label = QLabel("Text über dem Knopf", w)
    label.setGeometry(60, 20, 150, 20)
    lang = QLabel("Ein langer Text, der bei dieser Breite auf mehrere Zeilen umbrechen muss und nicht passt.", w)
    lang.setWordWrap(True)
    lang.setGeometry(10, 120, 120, 16)
    raus = QPushButton("Raus", w)
    raus.setGeometry(250, 170, 100, 30)
    w.show()
    befunde = ueberlappungen(w)
    w.close()
    assert any("überdeckt" in b for b in befunde)
    assert any("abgeschnitten" in b for b in befunde)
    assert any("ragt aus" in b and "Raus" in b for b in befunde)


def test_schwebende_hinweise_der_erfassung_passen_bei_mindestbreite(fenster, beispielbild_kopie):
    """Der Aufnahmehinweis beim ersten Foto schwebt über dem Bild und zählt nicht zur Mindestbreite; bei 1279 px
    reichte sein Knopf „Schließen“ unter den Inspektor. Jetzt stehen die Knöpfe untereinander."""
    f = fenster
    f.bereich_setzen(SEITEN["Erfassung"])
    f.bild_laden(beispielbild_kopie)
    f.resize(mindestbreite_hauptfenster(f), 900)
    QApplication.processEvents()
    flaeche = f.bildflaeche
    sichtbar = [h for h in flaeche.hinweise if h.isVisible()]
    assert f.hinweis_aufnahme in sichtbar
    for hinweis in sichtbar:
        assert flaeche.rect().contains(hinweis.geometry()), (hinweis.geometry(), flaeche.size())


def test_schwebende_hinweise_mit_langem_werkzeugnamen_brechen_um(fenster, beispielbild_kopie):
    """Nacharbeit Block 123: „Feinschliff“ und „Neu erfassen“ nennen den Werkzeugnamen; mit langem Namen ragten sie
    bei Mindestbreite aus der Bildfläche (1092 px in 827 px). Jetzt brechen ihre Texte um, nichts wird abgeschnitten.
    Kurze Hinweise bleiben einzeilig."""
    from werkzeugkontur.sprache import tx
    f = fenster
    f.bereich_setzen(SEITEN["Erfassung"])
    f.bild_laden(beispielbild_kopie)
    f.resize(mindestbreite_hauptfenster(f), 900)
    QApplication.processEvents()
    flaeche = f.bildflaeche
    name = "Messschieber mit einem recht langen Namen für die Werkstatt im Keller"
    f.label_feinschliff.setText(tx("erfassung.bild.feinschliff_punkte", name=name))
    f.label_ersetzen.setText(tx("erfassung.bild.ersetzen", name=name))
    for hinweis, label in ((f.hinweis_feinschliff, f.label_feinschliff), (f.hinweis_ersetzen, f.label_ersetzen)):
        for h in flaeche.hinweise:
            h.hide()
        hinweis.show()
        flaeche.anordnen()
        QApplication.processEvents()
        assert flaeche.rect().contains(hinweis.geometry()), (hinweis.geometry(), flaeche.size())
        assert label.wordWrap() and ueberlappungen(hinweis) == []
    # kurzer Text: wieder einzeilig in natürlicher Breite
    f.label_ersetzen.setText(tx("erfassung.bild.ersetzen", name="Zange"))
    flaeche.anordnen()
    QApplication.processEvents()
    assert not f.label_ersetzen.wordWrap() and f.hinweis_ersetzen.width() < flaeche.width() - 2 * flaeche.RAND


def test_drehfelder_mit_sondertext_werden_nicht_abgeschnitten(fenster):
    """Nacharbeit Block 123: „wie Tasche“ (113 statt 149 px), Innenmaß „leer“ (110 statt 125) und Lage x/y (117 statt
    129) waren schmaler als ihr minimumSizeHint. Jetzt: Sondertext-Felder schrumpfen nur bis dahin, Lage x und y und
    die Innenmaße (Planer und Bibliotheken › Schubladen) stehen in eigenen Zeilen, „Zurücksetzen“ der Muldentiefe
    unter dem Feld. Der Inspektor passt."""
    from PySide6.QtWidgets import QAbstractSpinBox
    from werkzeugkontur.bausteine import Gruppe
    f = fenster
    f.bereich_setzen(SEITEN["Einsatz"])
    e = f.einsatz_ansicht
    e.rueckfrage = lambda *_a: True
    e.hinzufuegen("mess")
    f.resize(mindestbreite_hauptfenster(f), 900)

    def pruefen(inspektor, felder=()):
        for g in inspektor.koerper.findChildren(Gruppe):
            g._klappen(True, melden=False)
        QApplication.processEvents()
        zu_schmal = [(sb.accessibleName(), sb.width(), sb.minimumSizeHint().width())
                     for sb in inspektor.koerper.findChildren(QAbstractSpinBox)
                     if sb.isVisible() and (sb.specialValueText() or sb in felder)
                     and sb.width() < sb.minimumSizeHint().width()]
        assert zu_schmal == [] and inhalt_breite_ok(inspektor, False)

    for art in ("werkzeug", "mulde"):
        e._auswahl_seite_setzen(art)
        e._reiter_zeigen(1)
        pruefen(e.inspektor, (e.feld_x, e.feld_y))
    assert e.feld_mulde_tiefe.specialValueText() and e.knopf_mulde_tiefe.isVisible()
    f.bereich_setzen(SEITEN["Schublade"])
    pruefen(f.schublade_ansicht.inspektor)
    assert all(feld.isVisible() for feld in f.schublade_ansicht.felder_mass.values())
    from werkzeugkontur.gui import REITER_SCHUBLADEN
    f.bereich_setzen(SEITEN["Bibliotheken"])
    f.reiter_setzen(REITER_SCHUBLADEN)
    f.schubladen_ansicht.neue_schublade("Werkstatt", 1)            # ohne Innenmaß: alle drei Felder „leer“
    pruefen(f.schubladen_ansicht.inspektor)
    assert all(feld.isVisible() for feld in f.schubladen_ansicht.felder_mass.values())


def test_optionen_wie_im_programm_geoeffnet(fenster, tmp_path):
    """Wie `Hauptfenster._optionen_dialog`: nur bauen und zeigen, ohne groesse_anpassen von außen. Größe und Layout
    stehen schon beim Zeigen; ein zweites Anpassen ändert nichts. Der Bildschirm ist offscreen 800 × 800, also
    schmaler als 860 px: der Dialog wird so breit wie der Bildschirm abzüglich 40 px und bleibt ganz darin."""
    f = fenster
    d = OptionenDialog(_optionen_lang(f, tmp_path), f)
    try:
        d.show()
        QApplication.processEvents()
        bereich = d.screen().availableGeometry()
        assert d.width() == min(OPTIONEN_GROESSE_ZIEL[0], bereich.width() - 40)
        assert d.height() == min(OPTIONEN_GROESSE_ZIEL[1], bereich.height() - 40)
        assert bereich.contains(d.frameGeometry()), (d.frameGeometry(), bereich)
        _seiten_pruefen(d, senkrecht=False)
        groesse = d.size()
        d.groesse_anpassen()
        QApplication.processEvents()
        assert d.size() == groesse
    finally:
        d.close()


@pytest.mark.parametrize("breite, waagrecht", [
    (920, False),       # 150 % auf 1440 × 900 (960 logisch): volle Breite
    (760, False),       # Bildschirm 800 px breit: die Seiten werden schmaler, nichts scrollt waagrecht
    (700, False),       # wie Block 124: bis 700 px scrollt keine Seite waagrecht
    (400, True),        # schmaler als eine Seite: scrollt auch waagrecht, bleibt im Bildschirm
])
def test_optionen_auf_schmalem_bildschirm(fenster, tmp_path, breite, waagrecht):
    f = fenster
    d = OptionenDialog(_optionen_lang(f, tmp_path), f, bereich="sicherung")
    try:
        d.show()
        d.groesse_anpassen(560, breite)
        QApplication.processEvents()
        assert d.width() == min(breite, OPTIONEN_GROESSE_ZIEL[0]) and d.height() == 560, d.size()
        assert (d.scrolls["sicherung"].horizontalScrollBar().maximum() > 0) is waagrecht
        assert _fuss_sichtbar(d)
        if not waagrecht:
            _seiten_pruefen(d, senkrecht=False)
    finally:
        d.close()


def test_optionen_farbwechsel_bei_offenem_dialog(fenster, tmp_path):
    """„Wie Windows“ und Windows schaltet um, während der Dialog offen ist: `farbmodus_anwenden` ruft `farben_neu`,
    der eigene Stil (Navigation, Seitentitel, Fuß) kommt aus den neuen Tokens."""
    from werkzeugkontur.gui_optionen import _stil_lokal
    f = fenster
    d = OptionenDialog(_optionen_lang(f, tmp_path), f)
    try:
        d.show()
        QApplication.processEvents()
        neu = "dunkel" if stil.ist_hell() else "hell"
        vorher = d.wurzel.styleSheet()
        f.farbmodus_anwenden(neu)
        QApplication.processEvents()
        assert d.wurzel.styleSheet() == _stil_lokal() != vorher
        assert stil.css("panel") in d.wurzel.styleSheet() and stil.css("text") in d.wurzel.styleSheet()
    finally:
        d.close()


@pytest.mark.parametrize("frei, erwartet", [
    ((1920, 1040), (1440, 900)),        # großer Bildschirm: Vorgabe
    ((1366, 728), (1366, 688)),         # 1366 × 768 mit Taskleiste: Fläche minus 40 px Rahmen
])
def test_startgroesse_auf_bildschirm_begrenzt(tmp_path, monkeypatch, frei, erwartet):
    """Block 132: Das Hauptfenster startet höchstens so groß wie die freie Bildschirmfläche, nie unter der
    Mindestgröße. conftest setzt in Tests sonst fest 1440 × 900, hier läuft die echte Funktion."""
    from PySide6.QtCore import QRect

    class Bildschirm:
        def availableGeometry(self):
            return QRect(0, 0, *frei)

    QApplication.instance() or QApplication([])
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    try:
        monkeypatch.setattr(QApplication, "primaryScreen", staticmethod(lambda: Bildschirm()))
        f._startgroesse_echt()                                       # echte Funktion, conftest ersetzt die andere
        assert (f.width(), f.height()) == (max(f.minimumWidth(), erwartet[0]), max(f.minimumHeight(), erwartet[1]))
    finally:
        f.close()


def test_felder_der_form_nicht_zu_schmal(fenster):
    """Block 132 Spur C: In Einsatz › Auswahl Form standen Breite × Länge in einer Zeile und der Eckenradius neben
    „Seiten gleich“; die Felder waren 94 statt 113 px breit (Radius 97 statt 108). Jetzt Breite und Länge in eigenen
    Zeilen, „Seiten gleich“ darunter, der Radius allein. Der Inspektor bleibt 380 px breit."""
    from PySide6.QtWidgets import QAbstractSpinBox
    f = fenster
    f.bereich_setzen(SEITEN["Einsatz"])
    e = f.einsatz_ansicht
    e.rueckfrage = lambda *_a: True
    e.hinzufuegen("mess")
    f.resize(mindestbreite_hauptfenster(f), 900)
    e._auswahl_seite_setzen("form")
    e._reiter_zeigen(1)
    QApplication.processEvents()
    seite = e.auswahl_seiten["form"]
    felder = [sb for sb in seite.findChildren(QAbstractSpinBox) if sb.isVisible()]
    assert len(felder) >= 5
    zu_schmal = [(sb.accessibleName(), sb.width(), sb.minimumSizeHint().width())
                 for sb in felder if sb.width() < sb.minimumSizeHint().width()]
    assert zu_schmal == []
    assert ueberlappungen(seite) == []
    assert e.inspektor.width() == BREITE_INSPEKTOR and inhalt_breite_ok(e.inspektor, False)
