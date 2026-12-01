# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 130 Spur A: Vorschaubilder in Listen und Vorschau-Karte (Lastenheft S97), Farbe der Kategorien.

Kleine Bilder in der Bibliotheksliste des Designers, der Einsatzliste des Planers und der Inhaltsliste im Reiter
Schubladen; Karte nach 1 s Ruhe in Designer, Planer und den Reitern Werkzeuge, Einsätze, Schubladen; kein Tooltip über
Einträgen mit Karte; keine Karte bei modalem Dialog oder gedrückter Maustaste; Kategorie in eigener Farbe."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from conftest import schublade_belegen
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QHelpEvent, QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gui_vorschaukarte as vk
from werkzeugkontur import pipeline, stil
from werkzeugkontur.bibliothek import Bibliothek, Eintrag, Katalogdaten
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import (BEREICH_EINSATZ, BEREICH_SCHUBLADE, REITER_EINSAETZE, REITER_SCHUBLADEN,
                                REITER_WERKZEUGE, Hauptfenster)
from werkzeugkontur.gui_bibliothek import ROLLE_KENNUNG as ROLLE_WERKZEUG
from werkzeugkontur.gui_einsatz import ROLLE_KENNUNG as ROLLE_VORRAT


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ordner(tmp_path):
    """Stab mit Foto und Katalogdaten, Klotz ohne Foto; Einsätze Hoch (mit Stab) und Flach."""
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bild = np.full((40, 200, 3), 180, np.uint8)
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab", tags=["Wera"],
                          katalog=Katalogdaten("Knipex", "03 02 180", "Stab", "")), bild)
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), kennung="klotz"))
    einsaetze = haupt / "Einsätze"
    einsaetze.mkdir(parents=True)
    for kennung, name, hoehe in (("hoch", "Hoch", 6), ("flach", "Flach", 3)):
        e = em.Einsatz(name=name, hoehe=hoehe, groesse_automatisch=False, tags=["rot"] if kennung == "hoch" else [])
        if kennung == "hoch":
            e.werkzeuge = [em.Platzierung("stab")]
        daten = {**e.nach_json(), "kennung": kennung}
        (einsaetze / f"{name}.json").write_text(json.dumps(daten), encoding="utf-8")
    return haupt


@pytest.fixture
def fenster(app, tmp_path, ordner, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(ordner)
    f.resize(1440, 900)
    f.show()
    f.activateWindow()
    QApplication.processEvents()
    yield f
    if stil.ist_hell():
        _modus(stil.MODUS_DUNKEL)
    # Kartenfenster abbauen: offscreen kann ein gezeigtes Tool-Fenster Fokusfenster bleiben, ein späterer
    # Fokuswechsel schlösse dann das Popup eines anderen Tests (Filter-Klappfeld)
    for w in QApplication.allWidgets():
        if isinstance(w, vk.VorschauFenster):
            w.hide()
            w.deleteLater()
    f.close()
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    QApplication.processEvents()


def _modus(name: str) -> None:
    """Farbmodus nur für Token und Listeneinträge wechseln, wie `Hauptfenster.farbmodus_anwenden` es tut, ohne alle
    Stylesheets neu zu setzen (das kostet bei vielen Fenstern aus früheren Tests Minuten)."""
    alt = dict(stil.FARBEN)
    stil.modus_setzen(name)
    stil.eintraege_umfaerben(alt)


class _Uhr:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def _steuern(karte, punkt):
    uhr = _Uhr()
    lage = {"p": punkt}
    karte.uhr = uhr
    karte.maus = lambda: lage["p"]
    return uhr, lambda p: lage.__setitem__("p", p)


def _mitte(liste, item) -> QPoint:
    liste.scrollToItem(item)
    r = liste.visualItemRect(item)
    return liste.viewport().mapToGlobal(r.center())


def _item(liste, rolle, kennung):
    return next(liste.item(i) for i in range(liste.count()) if liste.item(i).data(rolle) == kennung)


def _designer(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    QApplication.processEvents()
    return fenster.einsatz_ansicht


def _erscheint(karte, punkt):
    """Maus auf den Punkt, 1 s Ruhe; liefert die offene Karte."""
    uhr, maus = _steuern(karte, punkt)
    karte.pruefen()
    uhr.t += 1.0
    karte.pruefen()
    return karte.sichtbar


def test_karte_nach_echtem_farbwechsel(fenster):
    """Farbmodus über das Hauptfenster: die offene Karte schließt, die nächste hat die Farben des neuen Modus."""
    a = _designer(fenster)
    karte = a.vorrat_karte
    punkt = _mitte(a.vorrat, _item(a.vorrat, ROLLE_VORRAT, "stab"))
    assert _erscheint(karte, punkt) is not None
    fenster.farbmodus_anwenden("hell")
    try:
        assert karte.sichtbar is None
        karte.maus = lambda: punkt + QPoint(0, 3000)
        karte.pruefen()
        assert _erscheint(karte, punkt) is not None
        assert stil.HELL["kategorie"] in karte.fenster.label_zeilen.text()
        assert stil.HELL["text"] in karte.fenster.styleSheet()
    finally:
        fenster.farbmodus_anwenden("dunkel")


# Kleine Bilder

def test_bilder_in_der_designer_liste(fenster):
    a = _designer(fenster)
    delegate = a.vorrat.itemDelegate()
    assert isinstance(delegate, vk.BildDelegate)
    for kennung in ("stab", "klotz"):                       # Foto bzw. Kontur
        item = _item(a.vorrat, ROLLE_VORRAT, kennung)
        index = a.vorrat.indexFromItem(item)
        assert index.data(vk.ROLLE_BILD) == kennung
        QApplication.processEvents()                         # neue Runde: höchstens JE_RUNDE neue Bilder
        pix = delegate.quelle(index, vk.LISTENBILD, 1.0)
        assert pix is not None and not pix.isNull() and pix.size() == vk.LISTENBILD
        assert a.vorrat.visualItemRect(item).height() >= vk.LISTENBILD.height()
    kopf = a.vorrat.item(0)
    assert kopf.data(vk.ROLLE_BILD) is None and kopf.data(ROLLE_VORRAT) is None
    a.vorrat.viewport().grab()                               # Zeichnen ohne Fehler


def test_foto_und_kontur_unterscheiden_sich(fenster):
    _designer(fenster)                                       # lädt die Bibliothek
    bilder = fenster.bibliothek_dienst.bilder
    stab = fenster.bibliothek_dienst.eintraege["stab"]
    klotz = fenster.bibliothek_dienst.eintraege["klotz"]
    assert bilder.foto(stab) is not None and bilder.foto(klotz) is None
    gross = bilder.gross(stab, QSize(280, 160))
    assert gross is not None and not gross.isNull()


def test_bilder_in_der_planer_liste_und_im_reiter_schubladen(fenster):
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    p = fenster.schublade_ansicht
    QApplication.processEvents()
    assert isinstance(p.einsatzliste.itemDelegate(), vk.BildDelegate)
    for i in range(p.einsatzliste.count()):
        index = p.einsatzliste.indexFromItem(p.einsatzliste.item(i))
        QApplication.processEvents()
        pix = p.einsatzliste.itemDelegate().quelle(index, vk.LISTENBILD, 1.0)
        assert pix is not None and not pix.isNull()           # ohne PNG gerechnet
    p.einsatzliste.viewport().grab()
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    k = r.neue_schublade("Werkstatt", 1)
    schublade_belegen(r, k, "einsatz", "hoch")
    r.waehlen(("schublade", k))
    item = r.liste_inhalt.item(0)
    assert item.data(vk.ROLLE_BILD) == "hoch"
    QApplication.processEvents()
    pix = r.liste_inhalt.itemDelegate().quelle(r.liste_inhalt.indexFromItem(item), vk.LISTENBILD, 1.0)
    assert pix is not None and not pix.isNull()
    r.liste_inhalt.viewport().grab()


def test_bilder_gemerkt_und_nach_aenderung_neu(fenster, ordner):
    _designer(fenster)
    dienst = fenster.bibliothek_dienst
    stab = dienst.eintraege["stab"]
    eins = dienst.bilder.klein(stab)
    assert dienst.bilder.klein(stab) is eins                 # gemerkt
    stab.hoehe_mm = 12.0
    dienst.bib.speichern(stab)                               # Signal der Bibliothek (S76) verwirft die Bilder
    assert dienst.bilder.klein(dienst.eintraege["stab"]) is not eins
    # Einsätze: eine gemeinsame Quelle; gemerkt, neu nach Änderung der Datei, sobald der Ordner neu gelesen ist
    fenster.reiter_setzen(REITER_EINSAETZE)
    e = fenster.einsaetze_ansicht
    bilder = fenster.einsatzbilder
    assert e.bilder is bilder and fenster.schublade_ansicht.einsatzbilder is bilder
    assert fenster.schubladen_ansicht.einsatzbilder is bilder
    datei = next(d for d in e.verz.dateien if d.kennung == "hoch")
    QApplication.processEvents()
    klein = bilder.klein(datei)
    assert klein is not None and bilder.klein(datei) is klein
    st = datei.pfad.stat()
    os.utime(datei.pfad, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
    assert bilder.klein(datei) is klein                      # im Zeichnen kein Dateizugriff: Stand gemerkt
    e.laden()                                                # Ordner neu gelesen (Ablage-Beobachter)
    datei = next(d for d in e.verz.dateien if d.kennung == "hoch")
    QApplication.processEvents()
    assert bilder.klein(datei) is not klein


def test_planer_bilder_nach_aenderung_der_bibliothek(fenster):
    _designer(fenster)
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    p = fenster.schublade_ansicht
    QApplication.processEvents()
    index = p.einsatzliste.indexFromItem(_item(p.einsatzliste, Qt.UserRole, "hoch"))
    vorher = p.einsatzliste.itemDelegate().quelle(index, vk.LISTENBILD, 1.0)
    assert vorher is not None
    dienst = fenster.bibliothek_dienst
    stab = dienst.eintraege["stab"]
    stab.hoehe_mm = 14.0
    dienst.bib.speichern(stab)                               # Hoch enthält den Stab, ohne PNG gerechnet
    QApplication.processEvents()
    nachher = p.einsatzliste.itemDelegate().quelle(index, vk.LISTENBILD, 1.0)
    assert nachher is not None and nachher is not vorher


def test_bilder_erst_beim_zeichnen_und_je_runde_begrenzt(fenster):
    a = _designer(fenster)
    dienst = fenster.bibliothek_dienst
    with dienst.bib.sammeln():
        for i in range(40):
            dienst.bib.speichern(Eintrag(f"Teil {i:02d}", _rechteck(50 + i, 20), "Messzeug", hoehe_mm=5.0,
                                         kennung=f"teil{i:02d}"))
    QApplication.processEvents()
    bilder = dienst.bilder
    bilder.leeren()
    start = bilder.gerechnet_gesamt
    a._vorrat_fuellen()
    assert bilder.gerechnet_gesamt == start                  # Füllen und Zeilenhöhe laden nichts
    QApplication.processEvents()
    start = bilder.gerechnet_gesamt
    a.vorrat.viewport().grab()
    assert bilder.gerechnet_gesamt - start <= vk._Runde.JE_RUNDE   # ein Zeichnen: höchstens drei neue Bilder
    for _ in range(30):                                       # Runden: der Rest kommt nach, nur sichtbare Zeilen
        QApplication.processEvents()
        a.vorrat.viewport().grab()
    sichtbar = sum(1 for i in range(a.vorrat.count())
                   if a.vorrat.item(i).data(vk.ROLLE_BILD)
                   and a.vorrat.viewport().rect().intersects(a.vorrat.visualItemRect(a.vorrat.item(i))))
    gerechnet = bilder.gerechnet_gesamt - start
    assert 0 < gerechnet <= sichtbar < 42, (gerechnet, sichtbar)


def test_speicher_der_fotos_begrenzt(fenster):
    """Volle Fotos bleiben nur für die letzten FOTOS Werkzeuge; die Liste merkt sich nur das kleine Bild."""
    _designer(fenster)
    dienst = fenster.bibliothek_dienst
    foto = np.full((400, 1600, 3), 150, np.uint8)
    with dienst.bib.sammeln():
        for i in range(12):
            dienst.bib.speichern(Eintrag(f"Foto {i}", _rechteck(160, 40), "Messzeug", kennung=f"foto{i}"), foto)
    bilder = dienst.bilder
    for i in range(12):
        e = dienst.eintraege[f"foto{i}"]
        QApplication.processEvents()
        assert bilder.klein(e) is not None
        bilder.gross(e, QSize(560, 320))
    _zahl, groesse = bilder.speicher()
    assert len(bilder._fotos) <= bilder.FOTOS and len(bilder._gross) <= bilder.GROSS
    voll = 1600 * 400 * 4
    grenze = bilder.FOTOS * voll + bilder.GROSS * 560 * 320 * 4 + len(bilder._klein) * 48 * 32 * 4 * 4
    assert groesse <= grenze and groesse < 12 * voll / 2     # vorher: alle 12 Fotos voll im Speicher (30,7 MB)
    bilder.leeren()
    assert bilder.speicher() == (0, 0)


# Karte

def test_designer_karte_nach_einer_sekunde_mit_daten(fenster):
    a = _designer(fenster)
    karte = a.vorrat_karte
    item = _item(a.vorrat, ROLLE_VORRAT, "stab")
    uhr, maus = _steuern(karte, _mitte(a.vorrat, item))
    karte.pruefen()
    assert karte.sichtbar is None
    uhr.t += 0.9
    karte.pruefen()
    assert karte.sichtbar is None
    uhr.t += 0.1
    karte.pruefen()
    v = karte.sichtbar
    assert v is not None and v.titel == "Stab"
    assert "100,0 × 20,0 mm, Höhe 10,0 mm" in v.text
    assert "Kategorie: Messzeug" in v.text and "Hersteller: Knipex · 03 02 180" in v.text and "Tags: Wera" in v.text
    assert ("Kategorie: Messzeug", "kategorie") in v.zeilen
    assert karte.fenster.pixmap is not None and not karte.fenster.pixmap.isNull()
    # rechts neben der Liste
    assert karte.fenster.geometry().left() > a.vorrat.viewport().mapToGlobal(QPoint(a.vorrat.viewport().width(), 0)).x()
    # Verlassen schließt sofort
    maus(_mitte(a.vorrat, item) + QPoint(0, 2000))
    karte.pruefen()
    assert karte.sichtbar is None and not karte.takt.isActive()


def test_von_der_kopfzeile_auf_den_eintrag(fenster):
    """Innerhalb der Liste gibt es kein neues Enter: Der Takt läuft über der Kopfzeile weiter."""
    a = _designer(fenster)
    karte = a.vorrat_karte
    kopf = a.vorrat.item(0)
    uhr, maus = _steuern(karte, _mitte(a.vorrat, kopf))
    karte.takt.start()
    karte.pruefen()
    uhr.t += 2.0
    karte.pruefen()
    assert karte.sichtbar is None and karte.takt.isActive()
    maus(_mitte(a.vorrat, _item(a.vorrat, ROLLE_VORRAT, "klotz")))
    karte.pruefen()
    uhr.t += 1.0
    karte.pruefen()
    assert karte.sichtbar is not None and karte.sichtbar.titel == "Klotz"
    assert "Höhe fehlt (wird abgefragt)" in karte.sichtbar.text


def test_klick_schliesst_und_sperrt_bis_zum_verlassen(fenster):
    a = _designer(fenster)
    karte = a.vorrat_karte
    item = _item(a.vorrat, ROLLE_VORRAT, "stab")
    punkt = _mitte(a.vorrat, item)
    assert _erscheint(karte, punkt) is not None
    lokal = a.vorrat.viewport().mapFromGlobal(punkt)
    QApplication.sendEvent(a.vorrat.viewport(), QMouseEvent(QEvent.MouseButtonPress, QPointF(lokal), QPointF(punkt),
                                                            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    QApplication.sendEvent(a.vorrat.viewport(), QMouseEvent(QEvent.MouseButtonRelease, QPointF(lokal),
                                                            QPointF(punkt), Qt.LeftButton, Qt.NoButton,
                                                            Qt.NoModifier))
    assert karte.sichtbar is None
    karte.uhr.t += 5.0
    karte.pruefen()
    assert karte.sichtbar is None                            # bleibt zu, solange die Maus auf dem Eintrag bleibt
    karte.maus = lambda: punkt + QPoint(0, 2000)
    karte.pruefen()
    karte.maus = lambda: punkt
    karte.pruefen()
    karte.uhr.t += 1.0
    karte.pruefen()
    assert karte.sichtbar is not None


def test_kein_tooltip_ueber_eintrag_mit_karte(fenster):
    a = _designer(fenster)
    karte = a.vorrat_karte
    viewport = a.vorrat.viewport()
    item = _item(a.vorrat, ROLLE_VORRAT, "stab")
    assert item.toolTip() == ""
    lokal = a.vorrat.visualItemRect(item).center()
    ereignis = QHelpEvent(QEvent.ToolTip, lokal, viewport.mapToGlobal(lokal))
    assert karte.eventFilter(viewport, ereignis) is True
    kopf = a.vorrat.visualItemRect(a.vorrat.item(0)).center()
    assert karte.eventFilter(viewport, QHelpEvent(QEvent.ToolTip, kopf, viewport.mapToGlobal(kopf))) is False


def test_keine_karte_bei_modalem_dialog_oder_gedrueckter_taste(fenster, monkeypatch):
    a = _designer(fenster)
    karte = a.vorrat_karte
    punkt = _mitte(a.vorrat, _item(a.vorrat, ROLLE_VORRAT, "stab"))
    dialog = QWidget()
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: dialog))
    assert _erscheint(karte, punkt) is None
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: None))
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))
    assert _erscheint(karte, punkt) is None                  # Ziehen
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.NoButton))
    assert _erscheint(karte, punkt) is not None


def test_planer_karte_und_ziehen(fenster):
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    p = fenster.schublade_ansicht
    QApplication.processEvents()
    liste = p.einsatzliste
    item = _item(liste, Qt.UserRole, "hoch")
    assert item.toolTip() == ""
    v = _erscheint(p.einsatzliste_karte, _mitte(liste, item))
    assert v is not None and v.titel == "Hoch"
    assert "× 6 Einheiten · 1 Werkzeug" in v.text and "Tags: rot" in v.text and "Datei: Hoch.json" in v.text
    p.einsatzliste_karte.schliessen()
    liste.zieht = True                                       # eigene Zieh-Logik des Planers
    assert _erscheint(p.einsatzliste_karte, _mitte(liste, item)) is None
    liste.zieht = False


def test_reiter_werkzeuge_liste_und_kacheln(fenster):
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    QApplication.processEvents()
    for kacheln in (False, True):
        w.ansicht_setzen(kacheln)
        QApplication.processEvents()
        item = _item(w.liste, ROLLE_WERKZEUG, "stab")
        assert item.toolTip() == ""
        v = _erscheint(w.karte, _mitte(w.liste, item))
        assert v is not None and "Hersteller: Knipex · 03 02 180" in v.text, kacheln
        w.karte.schliessen()
    klotz = w.karte.fuer_item(_item(w.liste, ROLLE_WERKZEUG, "klotz"))
    assert "Höhe fehlt" in klotz.text and "abgefragt" not in klotz.text      # kurz im Reiter Werkzeuge


def test_reiter_einsaetze_karte(fenster):
    fenster.reiter_setzen(REITER_EINSAETZE)
    e = fenster.einsaetze_ansicht
    QApplication.processEvents()
    item = _item(e.liste, Qt.UserRole + 30, "flach")
    assert item.toolTip() == ""
    v = _erscheint(e.karte, _mitte(e.liste, item))
    assert v is not None and v.titel == "Flach" and "× 3 Einheiten" in v.text


def test_reiter_schubladen_baum_und_inhalt(fenster):
    fenster.reiter_setzen(REITER_SCHUBLADEN)
    r = fenster.schubladen_ansicht
    k = r.neue_schublade("Werkstatt", 1)
    schublade_belegen(r, k, "einsatz", "hoch", 2)
    assert r.innenmass_setzen(k, 400, 300, 50)
    r.waehlen(("schublade", k))
    QApplication.processEvents()
    item = r.baum.currentItem()
    assert item.toolTip(0) == ""
    v = _erscheint(r.baum_karte, _mitte(r.baum, item))
    assert v is not None and v.titel == "Schublade 1"
    assert "Innenmaß: B 400 × T 300 × H 50 mm" in v.text and "2 Einsätze" in v.text
    assert "Ort: Werkstatt › Schrank 1" in v.text
    assert r.baum_karte.fenster.pixmap is not None                          # Plan
    r.baum_karte.schliessen()
    # Ort und Schrank haben keine Karte
    assert r.baum_karte.fuer_item(r.baum.topLevelItem(0)) is None
    # Inhaltsliste: Karte wie Einsatz, links neben der Liste (rechts im Fenster)
    r.inspektor.scroll.ensureWidgetVisible(r.liste_inhalt)
    QApplication.processEvents()
    inhalt = r.liste_inhalt.item(0)
    v = _erscheint(r.inhalt_karte, _mitte(r.liste_inhalt, inhalt))
    assert v is not None and v.titel == "Hoch" and "Klick zeigt ihn im Reiter Einsätze" in v.text
    assert r.inhalt_karte.fenster.geometry().right() < r.liste_inhalt.mapToGlobal(QPoint(0, 0)).x()


# Farbe

def test_kategorie_in_eigener_farbe_beide_modi(fenster):
    a = _designer(fenster)
    kopf = a.vorrat.item(0)
    assert kopf.foreground().color().name() == stil.DUNKEL["kategorie"]
    _modus(stil.MODUS_HELL)
    assert a.vorrat.item(0).foreground().color().name() == stil.HELL["kategorie"]
    assert stil.HELL["kategorie"] not in {v for k, v in stil.HELL.items() if k != "kategorie"}
    assert stil.DUNKEL["kategorie"] not in {v for k, v in stil.DUNKEL.items() if k != "kategorie"}
    # Karte: Kategorie und Hersteller in der Farbe des Modus
    html = vk.VorschauFenster.zeilen_html([("Kategorie: Messzeug", "kategorie")])
    assert stil.HELL["kategorie"] in html
    _modus(stil.MODUS_DUNKEL)
    assert a.vorrat.item(0).foreground().color().name() == stil.DUNKEL["kategorie"]


def test_planer_bild_und_grund_der_suche_in_einem_delegate(fenster):
    """Spur B zeichnet den Grund der Suche gedämpft unter dem Namen (GrundZeile); das Bild steht daneben, die Karte
    nennt den Grund auch."""
    from werkzeugkontur.gui_filter import GrundZeile
    _designer(fenster)                                       # lädt die Bibliothek (Suche nach enthaltenen Werkzeugen)
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    p = fenster.schublade_ansicht
    QApplication.processEvents()
    assert isinstance(p.einsatzliste.itemDelegate(), vk.BildDelegate)
    assert isinstance(p.einsatzliste.itemDelegate(), GrundZeile)
    hoehe_vorher = p.einsatzliste.visualItemRect(_item(p.einsatzliste, Qt.UserRole, "hoch")).height()
    p.feld_suche.setText("knipex")                          # Hersteller des Stabs im Einsatz
    QApplication.processEvents()
    assert p.listentexte() == ["Hoch"] and p.listengruende()[0]
    item = p.einsatzliste.item(0)
    assert item.data(vk.ROLLE_BILD) == "hoch"
    assert p.einsatzliste.visualItemRect(item).height() > hoehe_vorher
    assert p.listengruende()[0] in p.einsatzliste_karte.fuer_item(item).text
    p.einsatzliste.viewport().grab()


def test_nach_klick_mit_gedrueckter_taste_laeuft_der_takt_weiter(fenster, monkeypatch):
    """Ein Takt bei gedrückter Taste oder offenem Dialog darf den Takt nicht stoppen und die Sperre nicht lösen:
    Innerhalb der Liste kommt kein neues Enter."""
    a = _designer(fenster)
    karte = a.vorrat_karte
    stab = _mitte(a.vorrat, _item(a.vorrat, ROLLE_VORRAT, "stab"))
    klotz = _mitte(a.vorrat, _item(a.vorrat, ROLLE_VORRAT, "klotz"))
    uhr, maus = _steuern(karte, stab)
    karte.takt.start()
    karte.pruefen()
    lokal = a.vorrat.viewport().mapFromGlobal(stab)
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.LeftButton))
    QApplication.sendEvent(a.vorrat.viewport(), QMouseEvent(QEvent.MouseButtonPress, QPointF(lokal), QPointF(stab),
                                                            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    karte.pruefen()
    monkeypatch.setattr(QApplication, "mouseButtons", staticmethod(lambda: Qt.NoButton))
    QApplication.sendEvent(a.vorrat.viewport(), QMouseEvent(QEvent.MouseButtonRelease, QPointF(lokal), QPointF(stab),
                                                            Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
    assert karte.takt.isActive()
    uhr.t += 5.0
    karte.pruefen()
    assert karte.sichtbar is None                            # bedienter Eintrag bleibt gesperrt
    maus(klotz)
    karte.pruefen()
    uhr.t += 1.0
    karte.pruefen()
    assert karte.sichtbar is not None and karte.sichtbar.titel == "Klotz"
    # dasselbe mit einem modalen Dialog zwischendurch
    karte.schliessen()
    maus(stab)
    karte.pruefen()
    dialog = QWidget()
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: dialog))
    uhr.t += 2.0
    karte.pruefen()
    assert karte.sichtbar is None and karte.takt.isActive()
    monkeypatch.setattr(QApplication, "activeModalWidget", staticmethod(lambda: None))
    karte.pruefen()
    uhr.t += 1.0
    karte.pruefen()
    assert karte.sichtbar is not None and karte.sichtbar.titel == "Stab"


def test_enter_startet_den_takt_und_verstecken_schliesst(fenster):
    a = _designer(fenster)
    karte = a.vorrat_karte
    punkt = _mitte(a.vorrat, _item(a.vorrat, ROLLE_VORRAT, "stab"))
    _steuern(karte, punkt)
    karte.takt.stop()
    QApplication.sendEvent(a.vorrat.viewport(), QEvent(QEvent.Enter))
    assert karte.takt.isActive()
    karte.uhr.t += 1.0
    karte.pruefen()
    assert karte.sichtbar is not None
    a.vorrat.hide()
    assert karte.sichtbar is None and not karte.takt.isActive()
    a.vorrat.show()


def test_lage_am_bildschirmrand_nie_unter_der_maus(fenster):
    a = _designer(fenster)
    karte = a.vorrat_karte
    bildschirm = QRect(0, 0, 1000, 700)
    groesse = QSize(vk.KARTE_BREITE, 320)
    for liste, maus in ((QRect(760, 100, 232, 500), QPoint(900, 650)),     # rechts unten am Rand
                        (QRect(0, 0, 232, 700), QPoint(100, 690)),          # links unten
                        (QRect(0, 0, 1000, 700), QPoint(990, 20))):         # breite Liste, Maus am rechten Rand
        eintrag = QRect(liste.left(), maus.y() - 15, liste.width(), 30)
        x, y = karte.lage(liste, eintrag, maus, groesse, bildschirm)
        r = QRect(QPoint(x, y), groesse)
        assert bildschirm.contains(r), (x, y)
        assert not r.contains(maus), (x, y)


def test_lage_in_kacheln_und_breiter_liste(fenster):
    fenster.reiter_setzen(REITER_WERKZEUGE)
    w = fenster.bibliothek_ansicht
    QApplication.processEvents()
    w.ansicht_setzen(True)
    QApplication.processEvents()
    item = _item(w.liste, ROLLE_WERKZEUG, "stab")
    punkt = _mitte(w.liste, item)
    assert _erscheint(w.karte, punkt) is not None
    r = w.liste.visualItemRect(item)
    kachel = QRect(w.liste.viewport().mapToGlobal(r.topLeft()), r.size())
    karte = w.karte.fenster.geometry()
    assert not karte.intersects(kachel)
    assert min(abs(karte.left() - kachel.right()), abs(kachel.left() - karte.right())) <= vk.ABSTAND_PX + 2
    w.karte.schliessen()
    w.ansicht_setzen(False)                                  # Liste über die ganze Breite
    QApplication.processEvents()
    assert w.liste.viewport().width() >= vk.BREIT_PX
    item = _item(w.liste, ROLLE_WERKZEUG, "stab")
    punkt = _mitte(w.liste, item) - QPoint(150, 0)
    assert _erscheint(w.karte, punkt) is not None
    karte = w.karte.fenster.geometry()
    assert not karte.contains(punkt)
    assert min(abs(karte.left() - punkt.x()), abs(punkt.x() - karte.right())) <= 3 * vk.ABSTAND_PX   # neben der Maus

