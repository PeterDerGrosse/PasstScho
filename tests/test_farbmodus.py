# SPDX-License-Identifier: GPL-3.0-or-later
"""Farbmodus dunkel und hell (Block 120): Farbsätze, Kontraste, Umschalten zur Laufzeit, Speichern in den Optionen."""

import json
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
)

from werkzeugkontur import optionen as op
from werkzeugkontur import stil

SAETZE = {"dunkel": stil.DUNKEL, "hell": stil.HELL}


@pytest.fixture(scope="module", autouse=True)
def _ohne_fremde_fenster():
    """Ein Wechsel des Stylesheets an der Anwendung poliert alle offenen Fenster neu. In der vollen Suite liegen
    hunderte Hauptfenster aus früheren Tests herum, dann dauert jeder Wechsel Minuten. Vor diesem Modul werden sie
    deshalb geschlossen und gelöscht; danach gilt wieder das dunkle Stylesheet an der Anwendung."""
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


@pytest.fixture(autouse=True)
def _dunkel_danach():
    """Der Farbmodus gilt für den ganzen Prozess: nach jedem Test wieder dunkel wie in allen übrigen Tests."""
    yield
    stil.modus_setzen("dunkel")


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _rgba(wert: str) -> tuple:
    """#rrggbb oder #aarrggbb (Qt-Reihenfolge) als Anteile 0 bis 1."""
    h = wert.lstrip("#")
    a = int(h[:2], 16) / 255 if len(h) == 8 else 1.0
    h = h[-6:]
    return int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a


def _ueber(vorne: tuple, hinten: tuple) -> tuple:
    """Farbe mit Deckkraft über einem deckenden Grund."""
    a = vorne[3]
    return tuple(vorne[i] * a + hinten[i] * (1 - a) for i in range(3)) + (1.0,)


def _farbe(satz: dict, name: str, grund: tuple | None = None, alpha: int | None = None) -> tuple:
    """Token als deckende Farbe; mit Deckkraft (im Token oder `alpha`) über `grund` (sonst Panel) gelegt."""
    c = _rgba(satz[name])
    if alpha is not None:
        c = c[:3] + (alpha / 255,)
    if c[3] < 1.0:
        c = _ueber(c, grund if grund is not None else _rgba(satz["panel"]))
    return c


def _leuchtdichte(c: tuple) -> float:
    werte = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c[:3]]
    return 0.2126 * werte[0] + 0.7152 * werte[1] + 0.0722 * werte[2]


def kontrast(a: tuple, b: tuple) -> float:
    hell, dunkel = sorted((_leuchtdichte(a), _leuchtdichte(b)), reverse=True)
    return (hell + 0.05) / (dunkel + 0.05)


def test_beide_saetze_haben_dieselben_tokens():
    assert set(stil.DUNKEL) == set(stil.HELL)
    assert stil.FARBEN == stil.DUNKEL                     # Start und Tests: dunkel


def test_dunkel_unveraendert():
    """Der dunkle Satz ist der aus Block 113; neue Tokens tragen dort den Wert, den sie ersetzen
    (Ausnahme `tag_rot_text`, Block 132: bewusst heller als `fehler`; `tag_gruen_text` trägt `erfolg_hell`, nicht
    `erfolg`, weil `erfolg` über `karte_hover` nur 4,2 : 1 erreicht, Block 132 Spur C)."""
    d = stil.DUNKEL
    assert (d["hintergrund"], d["panel"], d["karte"], d["akzent"], d["text"]) == (
        "#14161a", "#1b1e24", "#23272f", "#4cc2ff", "#e8eaed")
    assert d["akzent_text"] == d["akzent"] and d["verlauf_hell"] == d["text"]


def test_hell_nach_logo():
    h = stil.HELL
    assert h["hintergrund"] == "#f4f2ec"                  # Grund aus passtscho-hell.svg
    assert h["nav_an_grund"] == "#1f0b7fb8"               # Blau des Logos, 12 %
    svg = (stil.BILDER_ORDNER / "passtscho-hell.svg").read_text(encoding="utf-8")
    assert "#0b7fb8" in svg and "#f4f2ec" in svg


# Text: mindestens 4,5 : 1. (Schrift, Grund, Untergrund für Gründe mit Deckkraft)
GRUENDE = ("hintergrund", "bildflaeche", "panel", "karte", "karte_hover")
TEXT_PAARE = [(v, g, None) for v in ("text", "text_hell", "text_gedaempft", "link", "kategorie") for g in GRUENDE] + [
    ("akzent_text", "hintergrund", None), ("akzent_text", "panel", None), ("akzent_text", "karte", None),
    ("akzent", "panel", None),                            # Zellen „eigener Wert“ in der Werkzeugtabelle des Einsatzes
    ("akzent_text", "bildflaeche", None),                 # „rechnet …“ in der 3D-Vorschau
    ("warnung", "panel", None), ("warnung", "karte", None), ("warnung", "bildflaeche", None),
    ("fehler", "panel", None), ("fehler", "karte", None), ("erfolg", "panel", None), ("erfolg", "karte", None),
    ("erfolg_hell", "panel", None), ("gefahr_text", "karte", None), ("gefahr_text", "karte_hover", None),
    ("auf_akzent", "akzent", None), ("auf_akzent", "akzent_hover", None), ("auf_erfolg", "erfolg", None),
    ("nav_an_text", "nav_an_grund", "panel"),             # aktiver Reiter im Kopf
    ("text_stark", "rahmen_feld", None),                  # gewähltes Segment, gewählter Listeneintrag
    ("text", "rahmen_feld", None),
    ("text", "schwebe_grund", "bildflaeche"),             # schwebende Leisten über dem Bild
    ("text_hell", "hinweis_grund", "bildflaeche"),
    # Hilfefenster (Block 137): Hinweis-Kasten, Kasten der Hilfe-Karte und Buchstabenleiste auf Akzentgrund
    ("kasten_text", "kasten", None), ("kasten_marke", "kasten", None), ("link", "kasten", None),
    ("nav_an_text", "nav_an_grund", "hintergrund"), ("nav_an_text", "nav_an_grund", "panel"),
    ("text_hell", "nav_an_grund", "hintergrund"),
    ("text_stark", "nav_an_grund", "hintergrund"),
]


@pytest.mark.parametrize("satz", SAETZE)
@pytest.mark.parametrize("vorne,hinten,unter", TEXT_PAARE)
def test_kontrast_text(satz, vorne, hinten, unter):
    s = SAETZE[satz]
    grund = _farbe(s, hinten, _rgba(s[unter]) if unter else None)
    assert kontrast(_farbe(s, vorne, grund), grund) >= 4.5


@pytest.mark.parametrize("satz", SAETZE)
@pytest.mark.parametrize("unter", ("panel", "karte", "karte_hover"))
def test_kontrast_tag_chips(satz, unter):
    """Tag-Chips (gui_tags.chip_farben): Schrift auf getöntem Grund über Panel (Details), Karte (Kachel) und Karte
    unter der Maus (`karte_hover`). „nicht mehr verwenden“ hatte im dunklen Satz mit `fehler` nur 3,9 : 1, jetzt
    Token `tag_rot_text` (Block 132). Über `karte_hover` lagen „neu“ (beide Sätze, 4,2 : 1) und gewöhnliche Tags
    (hell, 4,4 : 1) darunter, seitdem eigene Tokens `tag_gruen_text` und `tag_blau_text` (Block 132 Spur C).
    Gilt bei voller Deckkraft (Details, TagEditor). In Liste und Kachel sind Einträge mit „nicht mehr
    verwenden“ samt Chip mit 45 % Deckkraft ausgegraut (S11b, gui_bibliothek), das ist gewollt; deshalb fehlt der
    rote Chip über `karte_hover` (hell 4,2 : 1)."""
    s = SAETZE[satz]
    for schrift, grund, alpha in (("tag_gruen_text", "erfolg", 60), ("tag_rot_text", "fehler", 60),
                                  ("tag_blau_text", "akzent", 45)):
        if schrift == "tag_rot_text" and unter == "karte_hover":
            continue
        g = _farbe(s, grund, _rgba(s[unter]), alpha)
        assert kontrast(_farbe(s, schrift), g) >= 4.5, (schrift, grund)


def test_tag_chip_nutzt_token():
    from werkzeugkontur.gui_tags import chip_farben
    from werkzeugkontur.bibliothek import TAG_NEU, TAG_NICHT_VERWENDEN
    assert chip_farben(TAG_NICHT_VERWENDEN)[1].name() == stil.FARBEN["tag_rot_text"]
    assert chip_farben(TAG_NEU)[1].name() == stil.FARBEN["tag_gruen_text"]
    assert chip_farben("Werkstatt")[1].name() == stil.FARBEN["tag_blau_text"]
    assert stil.HELL["tag_rot_text"] == stil.HELL["fehler"]       # heller Satz unverändert


@pytest.mark.parametrize("satz", SAETZE)
def test_kontrast_legende_im_einsatz(satz):
    """Legende der Draufsicht (gui_einsatz.Legende): Text text_hell auf Panel mit Deckkraft 200 über der
    Bildfläche, Farbstriche (Kontur, Ausschnitt, Fehler) mindestens 3 : 1."""
    s = SAETZE[satz]
    grund = _farbe(s, "panel", _rgba(s["bildflaeche"]), 200)
    assert kontrast(_farbe(s, "text_hell"), grund) >= 4.5
    for strich in ("kontur", "ausschnitt", "fehler"):
        assert kontrast(_farbe(s, strich), grund) >= 3.0, strich


# Grafik: mindestens 3 : 1 (Fokusrahmen, Häkchenrahmen, Konturfarben in Draufsicht und Bibliothek)
GRAFIK_PAARE = [("akzent", g) for g in ("hintergrund", "panel", "karte")] + [
    ("haken_rahmen", "panel"), ("haken_rahmen", "karte"),
    ("kontur", "bildflaeche"), ("kontur", "panel"), ("kontur", "karte"),
    ("ausschnitt", "bildflaeche"), ("ausschnitt", "panel"),
    ("fehler", "bildflaeche"), ("fehler", "panel"), ("warnung", "panel"), ("erfolg", "panel"),
    ("text_hell", "panel"), ("text_hell", "bildflaeche"),        # Bin-Rand der Draufsicht
    # Gruppenrahmen im Einsatz (Block 141): auf dem Bin, im Fächer-Innenraum und daneben
    ("gruppe", "panel"), ("gruppe", "hintergrund"), ("gruppe", "bildflaeche"),
    # Werkzeuglinie (Block 144): Draufsicht, Bibliothekskachel, Werkzeugkarte
    ("linie", "bildflaeche"), ("linie", "panel"), ("linie", "karte"),
]


@pytest.mark.parametrize("satz", SAETZE)
@pytest.mark.parametrize("vorne,hinten", GRAFIK_PAARE)
def test_kontrast_grafik(satz, vorne, hinten):
    s = SAETZE[satz]
    assert kontrast(_farbe(s, vorne), _farbe(s, hinten)) >= 3.0


def test_fokusrahmen_der_hauptaktion_hell():
    """Fokus der blauen Knöpfe: Rand text_stark auf dem Akzent."""
    s = stil.HELL
    assert kontrast(_farbe(s, "text_stark"), _farbe(s, "akzent")) >= 3.0


# Umschalten

def test_modus_setzen_tauscht_an_ort_und_stelle(app):
    farben = stil.FARBEN
    assert stil.modus_setzen("hell") is True
    assert stil.FARBEN is farben and farben == stil.HELL and stil.ist_hell() and stil.modus() == "hell"
    assert stil.modus_setzen("hell") is False
    assert stil.modus_setzen("unsinn") is True and stil.modus() == "dunkel" and farben == stil.DUNKEL


def test_stylesheet_hin_und_zurueck_gleich(app):
    dunkel, anwendung = stil.stylesheet(), stil.stylesheet_anwendung()
    stil.modus_setzen("hell")
    hell = stil.stylesheet()
    assert hell != dunkel and "#f4f2ec" in hell and "#14161a" not in hell
    stil.modus_setzen("dunkel")
    assert stil.stylesheet() == dunkel and stil.stylesheet_anwendung() == anwendung


def test_symbole_folgen_dem_modus(app):
    """Ein schon gesetztes Symbol zeichnet nach dem Wechsel in der neuen Farbe (Symbol-Engine)."""
    knopf = QPushButton()
    knopf.setIcon(stil.symbol("rechteck", farbe_name="text", farbe_an=None))

    def farbe_im_bild() -> str:
        bild = knopf.icon().pixmap(40, 40).toImage()
        punkte = [bild.pixelColor(x, y) for x in range(bild.width()) for y in range(bild.height())]
        return max(punkte, key=lambda c: c.alpha()).name()
    assert farbe_im_bild() == stil.DUNKEL["text"]
    stil.modus_setzen("hell")
    assert farbe_im_bild() == stil.HELL["text"]


def test_symbol_wie_bisher(app):
    """Die Engine zeichnet im dunklen Modus Pixel für Pixel wie das QIcon bis Block 119."""
    neu = stil.symbol("einstellungen", farbe_an=None, groesse=18).pixmap(18, 18).toImage()
    alt = stil._symbol_fest("einstellungen", "text_hell", None, 18, 2.0).pixmap(18, 18).toImage()
    assert neu == alt


def test_logo_nach_modus(app):
    dunkel = stil.logo_pixmap(28).toImage()
    stil.modus_setzen("hell")
    hell = stil.logo_pixmap(28).toImage()
    assert hell != dunkel and hell == stil.logo_pixmap(28, hell=True).toImage()


def test_dunkler_satz_fuer_dateien(app):
    stil.modus_setzen("hell")
    with stil.dunkler_satz():
        assert stil.FARBEN == stil.DUNKEL
    assert stil.FARBEN == stil.HELL


def test_modi_in_optionen_und_stil_gleich():
    assert set(op.FARBMODI) == set(stil.MODI)


def test_optionen_farbmodus_laden_und_schreiben(tmp_path):
    o, _ = op.laden({}, tmp_path)
    assert o.farbmodus == "dunkel"                        # fehlt der Schlüssel: dunkel wie bisher
    o, _ = op.laden({"farbmodus": "hell"}, tmp_path)
    assert o.farbmodus == "hell"
    o, _ = op.laden({"farbmodus": 3}, tmp_path)
    assert o.farbmodus == "dunkel"
    extra = {}
    op.schreiben(replace(o, farbmodus="system"), extra)
    assert extra["farbmodus"] == "system"


def test_eintraege_umfaerben(app):
    liste = QListWidget()
    warn, normal = QListWidgetItem("fehlt"), QListWidgetItem("da")
    warn.setForeground(stil.farbe("warnung"))
    liste.addItem(warn)
    liste.addItem(normal)
    alt = dict(stil.FARBEN)
    stil.modus_setzen("hell")
    assert stil.eintraege_umfaerben(alt) >= 1
    assert warn.foreground().color().name() == stil.HELL["warnung"]
    assert normal.data(Qt.ForegroundRole) is None            # ohne eigene Schriftfarbe bleibt es so
    baum, tabelle = QTreeWidget(), QTableWidget(1, 2)
    kopf = QTreeWidgetItem(["Schublade"])
    kind = QTreeWidgetItem(["Einsatz"])
    kopf.addChild(kind)
    baum.addTopLevelItem(kopf)
    kind.setForeground(0, QColor(alt["warnung"]))
    zelle = QTableWidgetItem("10")
    zelle.setForeground(QColor(alt["akzent"]))
    tabelle.setItem(0, 1, zelle)
    assert stil.eintraege_umfaerben(alt) >= 2
    assert kind.foreground(0).color().name() == stil.HELL["warnung"]
    assert zelle.foreground().color().name() == stil.HELL["akzent"]


def test_optionen_dialog_farbmodus(app, tmp_path):
    from werkzeugkontur.gui_optionen import OptionenDialog
    o, _ = op.laden({}, tmp_path)
    d = OptionenDialog(o)
    assert d.auswahl_farbmodus.currentData() == "dunkel"
    assert [d.auswahl_farbmodus.itemText(i) for i in range(d.auswahl_farbmodus.count())] == [
        "Dunkel", "Hell", "Wie Windows"]
    d.auswahl_farbmodus.setCurrentIndex(d.auswahl_farbmodus.findData("hell"))
    assert d.ergebnis().farbmodus == "hell"


def _bild(pix):
    """Farbe am linken Rand des Logos (Fläche des Quadrats), unabhängig von Größe und Format."""
    bild = pix.toImage()
    return bild.pixelColor(round(bild.width() * 0.12), bild.height() // 2).name()


def test_hauptfenster_startet_hell_und_schaltet_um(app, tmp_path):
    from werkzeugkontur.gui import Hauptfenster
    einst = tmp_path / "einst.json"
    einst.write_text(json.dumps({"farbmodus": "hell"}), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=einst)
    try:
        assert stil.ist_hell() and "#f4f2ec" in f.styleSheet()
        assert _bild(f.logo.pixmap()) == _bild(stil.logo_pixmap(28, hell=True)) == "#0b7fb8"
        assert f.optionen.farbmodus == "hell"
        f.optionen_anwenden(replace(f.optionen, farbmodus="dunkel"))
        assert not stil.ist_hell() and f.styleSheet() == stil.stylesheet() and "#14161a" in f.styleSheet()
        assert _bild(f.logo.pixmap()) == _bild(stil.logo_pixmap(28, hell=False))
        assert json.loads(einst.read_text(encoding="utf-8"))["farbmodus"] == "dunkel"
    finally:
        f.close()


def test_vorschau_png_unabhaengig_vom_modus(app, tmp_path):
    """Das Vorschaubild neben dem Einsatz bleibt eine Datei: im hellen Modus geschrieben sieht es aus wie dunkel."""
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.gui_einsatz import vorschau_schreiben
    e = em.Einsatz(name="Probe")
    dunkel = vorschau_schreiben(e, {}, tmp_path / "a.json").read_bytes()
    stil.modus_setzen("hell")
    hell = vorschau_schreiben(e, {}, tmp_path / "b.json").read_bytes()
    assert hell == dunkel and stil.FARBEN == stil.HELL


def test_gruppe_und_chip_farben_neu(app):
    from werkzeugkontur import bausteine
    from werkzeugkontur.gui_tags import Chip
    g = bausteine.Gruppe("Fuß")
    c = Chip("Zange")
    vorher_pfeil, vorher_chip = g.label_pfeil.pixmap().toImage(), c.styleSheet()
    stil.modus_setzen("hell")
    g.farben_neu()
    c.farben_neu()
    assert g.label_pfeil.pixmap().toImage() != vorher_pfeil and c.styleSheet() != vorher_chip


@pytest.mark.parametrize("satz", ["dunkel", "hell"])
def test_bereichsueberschrift_in_akzentblau(app, satz):
    """Titel der klappbaren Gruppen („Größe und Höhe“, „Fuß“ …) in Akzentblau, Inspektor-Titel mit demselben
    objectName bleiben in Textfarbe (Peter, 28.11.2026)."""
    from PySide6.QtWidgets import QLabel
    from werkzeugkontur import bausteine
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    stil.modus_setzen(satz)
    fenster = QWidget()
    fenster.setStyleSheet(stil.stylesheet())                # volles Stylesheet wie am Hauptfenster
    spalte = QVBoxLayout(fenster)
    g = bausteine.Gruppe("Fuß")
    kopf = QLabel("Werkzeug")
    kopf.setObjectName("gruppentitel")
    spalte.addWidget(g)
    spalte.addWidget(kopf)
    fenster.show()
    app.processEvents()
    def nah(label, token):
        """Ein gezeichnetes Pixel liegt nahe an der Farbe des Tokens (Schrift mit Kantenglättung)."""
        ziel = QColor(stil.FARBEN[token])
        bild = label.grab().toImage()
        return any(max(abs(c.red() - ziel.red()), abs(c.green() - ziel.green()), abs(c.blue() - ziel.blue())) <= 12
                   for x in range(bild.width()) for y in range(bild.height()) for c in [bild.pixelColor(x, y)])
    assert nah(g.label_titel, "akzent_text") and not nah(g.label_titel, "text")
    assert nah(kopf, "text") and not nah(kopf, "akzent_text")
    fenster.close()


def test_unbrauchbarer_eintrag_gilt_als_dunkel(app, tmp_path):
    """Ein Wert, der kein Text ist (von Hand geändert), führt nicht zum Absturz (Review Block 120)."""
    assert stil.modus_setzen(["hell"]) is False and stil.modus() == "dunkel"
    from werkzeugkontur.gui import Hauptfenster
    einst = tmp_path / "einst.json"
    einst.write_text(json.dumps({"farbmodus": ["hell"]}), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=einst)
    try:
        assert not stil.ist_hell() and f.optionen.farbmodus == "dunkel"
    finally:
        f.close()


def test_hell_nach_wie_windows_ohne_signalumweg(app, tmp_path):
    """Von Hell auf „Wie Windows“: Das Ergebnis kommt aus modus_setzen selbst, nicht aus dem Signal
    colorSchemeChanged (das ist währenddessen gesperrt)."""
    from werkzeugkontur.gui import Hauptfenster
    f = Hauptfenster(einstellungsdatei=tmp_path / "einst.json")
    aufrufe = []
    hints = QApplication.styleHints()
    hints.colorSchemeChanged.connect(aufrufe.append)
    try:
        f.optionen_anwenden(replace(f.optionen, farbmodus="hell"))
        assert stil.ist_hell()
        f.optionen_anwenden(replace(f.optionen, farbmodus="system"))
        assert stil.modus() == "system" and stil.ist_hell() == stil._system_hell()
        assert stil.FARBEN == (stil.HELL if stil.ist_hell() else stil.DUNKEL)
        assert f.styleSheet() == stil.stylesheet() and not aufrufe
    finally:
        hints.colorSchemeChanged.disconnect(aufrufe.append)
        f.close()
