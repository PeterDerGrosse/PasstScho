# SPDX-License-Identifier: GPL-3.0-or-later
"""Bausteine und Stil aus Block 113: Gruppe, Inspektor, Aktionsleiste, schwebende Leiste, Rollen, Symbole, Inter."""

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)
import pytest

from werkzeugkontur import bausteine as b
from werkzeugkontur import stil


@pytest.fixture
def app():
    """Volles Stylesheet an der Anwendung für diese Tests (im Programm hängt es am Hauptfenster). Gesetzt wird nur,
    wenn es nicht schon hängt: Jedes setStyleSheet an der Anwendung poliert alle noch lebenden Widgets neu, nach
    Tests mit Hauptfenster kostete das sonst 7 bis 9 s je Test."""
    a = QApplication.instance() or QApplication([])
    voll = stil.stylesheet()
    if a.styleSheet() != voll:
        a.setStyleSheet(voll)
    return a


@pytest.fixture(scope="module", autouse=True)
def _kleines_sheet_danach():
    """Nach dem Modul wieder das kleine Stylesheet wie im Programm."""
    yield
    a = QApplication.instance()
    if a is not None:
        stil.anwenden(a)


def test_inter_geladen(app):
    assert "Inter" in stil.schriften_laden()
    stile = QFontDatabase.styles("Inter")
    for s in ("Regular", "Medium", "SemiBold", "Bold", "ExtraBold"):
        assert s in stile
    assert (stil.SCHRIFT_ORDNER / "OFL-Inter.txt").is_file()


def test_kleines_stylesheet_an_der_anwendung():
    a = QApplication.instance() or QApplication([])
    stil.anwenden(a)
    text = a.styleSheet()
    assert text == stil.stylesheet_anwendung() and "QMenu" in text and "QToolTip" in text and "Inter" in text
    assert len(text) < len(stil.stylesheet()) / 4


def test_farben_mit_deckkraft_in_qt_reihenfolge():
    # Entwurf #4cc2ff1f = Akzent mit 12 % Deckkraft; Qt liest #AARRGGBB
    c = stil.farbe("nav_an_grund")
    assert (c.red(), c.green(), c.blue(), c.alpha()) == (0x4c, 0xc2, 0xff, 0x1f)
    assert stil.css("nav_an_grund") == "rgba(76, 194, 255, 31)"
    assert stil.css("akzent") == "#4cc2ff"


def _leuchtdichte(hexwert: str) -> float:
    werte = []
    for i in (1, 3, 5):
        x = int(hexwert[i:i + 2], 16) / 255
        werte.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * werte[0] + 0.7152 * werte[1] + 0.0722 * werte[2]


def _kontrast(a: str, b_: str) -> float:
    hell, dunkel = sorted((_leuchtdichte(a), _leuchtdichte(b_)), reverse=True)
    return (hell + 0.05) / (dunkel + 0.05)


@pytest.mark.parametrize("vorne,hinten", [
    ("text", "panel"), ("text_hell", "karte"), ("text_gedaempft", "karte"), ("text_gedaempft", "hintergrund"),
    ("auf_akzent", "akzent"), ("gefahr_text", "karte"), ("link", "panel"), ("nav_an_text", "panel"),
    ("text_stark", "rahmen_feld"),
])
def test_kontrast_mindestens_4_5(vorne, hinten):
    assert _kontrast(stil.FARBEN[vorne], stil.FARBEN[hinten]) >= 4.5


ENTWURF_SYMBOLE = ("rueckgaengig", "wiederholen", "einstellungen", "ordner", "bild", "zeiger", "pinsel", "messen",
                   "feinschliff", "auge", "ki", "haken", "pfeil_rechts", "pfeil_unten", "export", "auswahl",
                   "griffmulde", "kreis", "rechteck", "langloch", "sechskant", "raster", "schnitt", "text", "code",
                   "auswaehlen", "wand", "feld")


@pytest.mark.parametrize("name", ENTWURF_SYMBOLE)
def test_symbole_aus_dem_entwurf(app, name):
    bild = stil.symbol(name, farbe_an=None).pixmap(20, 20).toImage()
    assert any(bild.pixelColor(x, y).alpha() > 0 for x in range(bild.width()) for y in range(bild.height()))


def test_current_color_wird_strichfarbe():
    assert b"currentColor" not in stil._svg("griffmulde", "#ff0000")
    assert b'fill="#ff0000"' in stil._svg("griffmulde", "#ff0000")


def test_gruppe_klappt_und_merkt(app):
    b.gruppen_zustand.clear()
    g = b.Gruppe("Fuß", "Magnete an", schluessel="test.fuss")
    meldungen = []
    g.umgeschaltet.connect(meldungen.append)
    assert not g.aufgeklappt and g.inhalt.isHidden() and meldungen == []
    assert g.kurzfassung() == "Magnete an" and g.title() == "Fuß"
    g.kopf.click()
    assert g.aufgeklappt and not g.inhalt.isHidden() and meldungen == [True]
    assert b.gruppen_zustand["test.fuss"] is True
    neu = b.Gruppe("Fuß", schluessel="test.fuss")          # gemerkter Zustand gilt beim nächsten Aufbau
    assert neu.aufgeklappt
    g.kurz_setzen("Magnete aus")
    assert g.label_kurz.text() == "Magnete aus"
    ohne = b.Gruppe("Anzeige", aufgeklappt=True)
    ohne.setAufgeklappt(False)
    assert "Anzeige" not in b.gruppen_zustand and not ohne.aufgeklappt
    b.gruppen_zustand.clear()


def _inspektor_mit_inhalt() -> b.Inspektor:
    i = b.Inspektor()
    erste = b.Gruppe("Größe und Höhe", aufgeklappt=True)
    erste.setTrennlinie(False)
    erste.inhalt_layout.addWidget(b.feldzeile("Name", QLineEdit("Abisolierzange")))
    breit, schmal = QDoubleSpinBox(), QDoubleSpinBox()
    breit.setRange(0, 99999.99)
    erste.inhalt_layout.addWidget(b.feldzeile("Größe", breit, schmal))
    i.hinzufuegen(erste)
    zweite = b.Gruppe("Katalog", "Knipex · 0815 · Abisolierzange mit einem sehr langen Namen")
    auswahl = QComboBox()
    auswahl.addItem("Ein sehr langer Eintrag, der ohne Einpassen das ganze Panel verbreitern würde")
    zweite.inhalt_layout.addWidget(b.feldzeile("Hersteller", auswahl))
    zweite.inhalt_layout.addWidget(QLabel("Ein langer Hinweis, der umbrechen muss, statt über den Rand zu laufen, "
                                          "wie es heute in Bibliotheken › Schubladen passiert."))
    i.hinzufuegen(zweite)
    return i


def test_inspektor_zwingt_inhalt_auf_die_breite(app):
    i = _inspektor_mit_inhalt()
    i.resize(380, 700)
    i.show()
    app.processEvents()
    assert i.width() == 380
    assert b.inhalt_breite_ok(i)
    assert not i.koerper.findChildren(b.Gruppe)[1].aufgeklappt        # Prüfung lässt den Zustand stehen
    zu_breit = QWidget()
    zu_breit.setMinimumWidth(400)
    i.hinzufuegen(zu_breit)
    app.processEvents()                                   # neu angehängte Widgets erscheinen erst danach
    assert not b.inhalt_breite_ok(i)
    i.close()


def test_inspektor_fuss_erst_mit_aktion(app):
    i = b.Inspektor()
    assert i.fuss.isHidden()
    i.fuss_hinzufuegen(b.hauptaktion("Kontur exportieren …"))
    zeile = i.fuss_zeile()
    zeile.addWidget(b.knopf("Duplizieren"))
    zeile.addWidget(b.gefahr_knopf("Löschen …"))
    assert not i.fuss.isHidden()


def test_rollen_und_hoehen(app):
    haupt, gefahr, ghost, normal = b.hauptaktion("Planen"), b.gefahr_knopf("Löschen …", hoch=True), \
        b.ghost_knopf("Neu"), b.knopf("Speichern")
    assert haupt.property("rolle") == "haupt" and gefahr.property("rolle") == "gefahr"
    assert ghost.property("rolle") == "ghost"
    for k in (haupt, gefahr, ghost, normal):
        k.ensurePolished()
        assert k.focusPolicy() == Qt.TabFocus
    assert haupt.sizeHint().height() == stil.HOEHE_HAUPTAKTION
    assert gefahr.sizeHint().height() == stil.HOEHE_HAUPTAKTION
    assert normal.sizeHint().height() == stil.HOEHE_BEDIENELEMENT
    for feld in (QLineEdit(), QComboBox()):
        feld.ensurePolished()
        assert feld.sizeHint().height() == stil.HOEHE_BEDIENELEMENT
    dreh = QDoubleSpinBox()                    # Drehfeld rechnet mit der Schrifthöhe, je nach Lauf 35 oder 36 px
    dreh.ensurePolished()
    assert abs(dreh.sizeHint().height() - stil.HOEHE_BEDIENELEMENT) <= 1


def test_aktionsleiste(app):
    a = b.Aktionsleiste()
    oeffnen = b.knopf("Bild öffnen", "ordner")
    a.links_hinzufuegen(oeffnen)
    info = a.info("Zange.jpg · 4032 × 3024 px")
    a.rechts_hinzufuegen(b.ghost_knopf("Alles zurücksetzen"))
    assert a.height() == stil.HOEHE_AKTIONSLEISTE and a.links() is a.links_layout and a.rechts() is a.rechts_layout
    assert a.links_layout.indexOf(info) == 1 and oeffnen.focusPolicy() == Qt.TabFocus


def test_schwebende_leiste_folgt_der_flaeche(app):
    flaeche = QWidget()
    flaeche.resize(600, 500)
    leiste = b.SchwebendeLeiste(flaeche, "senkrecht", abstand=(12, 52))
    auswahl = leiste.knopf("Auswahl", "auswahl")
    leiste.trenner()
    kreis = leiste.knopf("Kreis", "kreis")
    flaeche.show()
    app.processEvents()
    assert auswahl.size() == QSize(64, 52) and auswahl.toolButtonStyle() == Qt.ToolButtonTextUnderIcon
    assert leiste.pos().x() == 12 and leiste.pos().y() == 52
    kreis.click()
    auswahl.click()
    assert auswahl.isChecked() and not kreis.isChecked()           # exklusiv
    unten = b.SchwebendeLeiste(flaeche, "waagrecht", "unten_mitte", abstand=(0, 20))
    unten.knopf("Wand")
    unten.show()
    flaeche.resize(800, 700)
    app.processEvents()
    assert unten.geometry().bottom() == 700 - 20 - 1
    assert abs(unten.geometry().center().x() - 400) <= 1
    assert unten.testAttribute(Qt.WA_NoMousePropagation)
    flaeche.close()


def test_feldzeile_und_kleinteile(app):
    zeile = b.feldzeile(QCheckBox("Magnete"), QDoubleSpinBox(), QDoubleSpinBox())
    assert zeile.beschriftung.width() == b.FELD_BESCHRIFTUNG or zeile.beschriftung.minimumWidth() == 96
    assert b.sektion_label("Bibliothek").text() == "BIBLIOTHEK"
    assert b.chip("neu", neu=True).property("rolle") == "chip_neu"
    seg = b.Segmente(["Werkzeuge · 4", "Einsätze · 2"])
    gewaehlt = []
    seg.gewaehlt.connect(gewaehlt.append)
    seg.knoepfe[1].click()
    assert seg.index() == 1 and gewaehlt == [1]
    seg.text_setzen(0, "Werkzeuge · 5")
    assert seg.knoepfe[0].text() == "Werkzeuge · 5"
    assert isinstance(b.zeilenkarte("Werkstatt › Schrank 1"), QWidget)


def test_schmal_machen_laesst_kurzlabel_und_knoepfe(app):
    w = QWidget()
    kurz = b.KurzLabel("lang", w)
    normal = QLabel("lang", w)
    k = QPushButton("Knopf", w)
    b.schmal_machen(w)
    assert normal.wordWrap() and not kurz.wordWrap() and k.text() == "Knopf"


# Review Block 113

def test_inspektor_stirbt_vor_dem_timer(app):
    """F1: Der Timer zum Einpassen hängt am Inspektor; stirbt der vorher, passiert nichts."""
    import shiboken6
    i = b.Inspektor()
    i.hinzufuegen(QLabel("neu"))
    i.deleteLater()
    app.sendPostedEvents(None, QEvent.DeferredDelete)    # löscht den Inspektor, bevor sein Timer läuft
    app.processEvents()
    assert not shiboken6.isValid(i)


def test_gruppe_oeffnen_ohne_merken(app):
    """S1: automatisches Öffnen mit merken=False lässt den gemerkten Zustand stehen; Signal nur bei Wechsel."""
    b.gruppen_zustand.clear()
    g = b.Gruppe("Auswahl", schluessel="test.auswahl")
    meldungen = []
    g.umgeschaltet.connect(meldungen.append)
    g.setAufgeklappt(True, merken=False)
    assert g.aufgeklappt and "test.auswahl" not in b.gruppen_zustand and meldungen == [True]
    g.setAufgeklappt(True)
    assert meldungen == [True] and b.gruppen_zustand["test.auswahl"] is True      # kein zweites Signal
    b.gruppen_zustand.clear()


def test_chip_zeile_wird_nicht_umgebrochen(app):
    """S2: Chips, Sektionen und Gruppentitel bleiben einzeilig, auch im Inspektor."""
    i = b.Inspektor()
    g = b.Gruppe("Tags", aufgeklappt=True)
    zeile = QWidget()
    lay = QHBoxLayout(zeile)
    chips = [b.chip("Elektrowerkzeuge"), b.chip("neu", neu=True), b.sektion_label("Bibliothek")]
    for c in chips:
        lay.addWidget(c)
    g.inhalt_layout.addWidget(zeile)
    i.hinzufuegen(g)
    i.resize(380, 400)
    i.show()
    app.processEvents()
    i._einpassen()
    assert not any(c.wordWrap() for c in chips) and not g.label_titel.wordWrap()
    for c in chips:
        assert c.width() >= c.sizeHint().width() and c.height() <= 24 or c.property("rolle") == "sektion"
    i.close()


def test_schwebende_leiste_abwaehlen_und_aktion(app):
    """S3 und Aktion: abwaehlen() nimmt die Wahl in der exklusiven Gruppe weg; der Knopf folgt visible der Aktion."""
    from PySide6.QtGui import QAction
    flaeche = QWidget()
    flaeche.resize(500, 500)
    leiste = b.SchwebendeLeiste(flaeche, "waagrecht")
    k = leiste.knopf("Wand")
    k.click()
    k.setChecked(False)
    assert k.isChecked()                                   # exklusiv: setChecked(False) wirkt nicht
    leiste.abwaehlen()
    assert not k.isChecked()
    aktion = QAction("Feld", flaeche)
    ak = leiste.aktion_hinzufuegen(aktion, "feld")
    flaeche.show()
    app.processEvents()
    aktion.setVisible(False)
    assert ak.isHidden()
    aktion.setVisible(True)
    assert not ak.isHidden()
    flaeche.close()


def test_schwebende_leiste_kompakt_in_niedriger_flaeche(app):
    """S4: Zehn Symbole passen nicht in 400 px Höhe: kompakt, alle Knöpfe innerhalb der Fläche."""
    flaeche = QWidget()
    flaeche.resize(600, 400)
    leiste = b.SchwebendeLeiste(flaeche, "senkrecht", abstand=(12, 52))
    namen = ("auswahl", "griffmulde", "kreis", "rechteck", "langloch", "sechskant", "raster", "schnitt", "text",
             "code")
    for n in namen:
        leiste.knopf(n.capitalize(), n)
        if n in ("auswahl", "griffmulde", "raster", "schnitt"):
            leiste.trenner()
    flaeche.show()
    app.processEvents()
    assert leiste.kompakt
    for k in leiste.knoepfe:
        oben = k.mapTo(flaeche, k.rect().topLeft())
        unten = k.mapTo(flaeche, k.rect().bottomRight())
        assert oben.y() >= 0 and unten.y() < 400
        assert k.toolTip() and k.toolButtonStyle() == Qt.ToolButtonIconOnly
    flaeche.resize(600, 900)                               # wieder Platz: zurück zu Symbol und Text
    app.processEvents()
    assert not leiste.kompakt and leiste.knoepfe[0].size() == QSize(64, 52)
    flaeche.close()


def test_schwebende_leiste_haengt_an_der_ansicht(app):
    """S5: Am Viewport einer Scrollfläche würde die Leiste mitscrollen; sie hängt an der Ansicht."""
    from PySide6.QtWidgets import QGraphicsScene, QGraphicsView
    szene = QGraphicsScene(0, 0, 3000, 3000)
    ansicht = QGraphicsView(szene)
    ansicht.resize(500, 400)
    leiste = b.SchwebendeLeiste(ansicht.viewport(), "waagrecht", "oben_mitte", abstand=(0, 14))
    leiste.knopf("Wand")
    ansicht.show()
    app.processEvents()
    assert leiste.parentWidget() is ansicht
    vorher = leiste.pos()
    ansicht.verticalScrollBar().setValue(800)
    ansicht.horizontalScrollBar().setValue(600)
    app.processEvents()
    assert leiste.pos() == vorher
    ansicht.close()


@pytest.mark.parametrize("rolle", [None, "link", "akzent", "chip", "export", "segment", "seg", "nav", "haupt",
                                   "gefahr", "ghost", "flach", "karte_klein", "kopf"])
def test_fokus_aendert_keine_groesse(app, rolle):
    """S6: Fokus zeigt 2 px Akzent, ändert aber weder Größe noch Textlage."""
    w = QWidget()
    lay = QHBoxLayout(w)
    k = QPushButton("Erweiterte Einstellungen")
    if rolle:
        k.setProperty("rolle", rolle)
    andere = QPushButton("x")
    lay.addWidget(k)
    lay.addWidget(andere)
    w.show()
    app.processEvents()
    ohne = k.sizeHint()
    k.setFocus(Qt.TabFocusReason)
    app.processEvents()
    if not k.hasFocus():
        w.close()
        pytest.skip("Fokus ohne aktives Fenster nicht möglich")
    k.style().unpolish(k)
    k.style().polish(k)
    assert k.sizeHint() == ohne
    w.close()
