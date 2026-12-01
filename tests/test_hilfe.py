# SPDX-License-Identifier: GPL-3.0-or-later
"""Bedienhilfe (Block 133, Lastenheft S103): harte Prüfungen der Quellen, Hilfefenster, Suche, F1, Abgleich.

Harte Tests nur für Kaputtes in den echten Kapiteln (tote Links, Anker ohne Ziel, unbekannte Bilder und Karten);
fehlende Inhalte meldet `hilfe_abgleich` als Bericht. Fenster, Suche und F1 laufen gegen eigene Kapitel in `tmp_path`,
nicht gegen die Texte der Hilfe, damit sie beim Schreiben der Inhalte nicht brechen.
"""
import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt, QUrl
from PySide6.QtGui import QColor, QTextCursor, QTextFormat
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from werkzeugkontur import gui_hilfe as gh
from werkzeugkontur import gui_hilfekarte as hk
from werkzeugkontur import hilfe_abgleich as ha
from werkzeugkontur import hilfe_inhalt as hi
from werkzeugkontur import pipeline, sprache, stil
from werkzeugkontur.gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, BEREICH_ERFASSUNG, BEREICH_SCHUBLADE, Hauptfenster
from werkzeugkontur.sprache import tx

ECHT = Path(hi.__file__).with_name("hilfe")
SPRACHORDNER = sorted(p for p in ECHT.iterdir() if p.is_dir() and p.name in sprache.SPRACHEN)


def _kapitel_echt():
    for ordner in SPRACHORDNER:
        for datei in sorted(ordner.glob("*.md")):
            yield ordner.name, datei


def _kartenschluessel() -> set[str]:
    return set(ha.kartenschluessel())


# Karten, die der Text schon nennt, die es im Code aber noch nicht gibt: Schlüssel → Block, der sie bringt. Ist die
# Karte da, schlägt test_karten_noch_offen fehl, damit der Eintrag hier wegkommt.
KARTEN_NOCH_OFFEN: dict[str, str] = {}             # eigener_massstab kam mit Block 134


# Harte Prüfungen der echten Quellen

def test_alle_kapitel_deutsch_mit_titel():
    for datei in hi.KAPITEL:
        pfad = ECHT / "de" / datei
        assert pfad.is_file(), f"Kapitel fehlt: {pfad}"
        erste = pfad.read_text(encoding="utf-8").splitlines()[0]
        assert erste.startswith("# ") and erste[2:].strip(), f"{datei}: erste Zeile muss „# Titel“ sein"


def test_nur_bekannte_kapitel_und_sprachen():
    for ordner in ECHT.iterdir():
        if ordner.is_dir():
            assert ordner.name in set(sprache.SPRACHEN) | {"bilder", "screenshots"}, f"unbekannter Ordner {ordner}"
    for _code, datei in _kapitel_echt():
        assert datei.name in hi.KAPITEL, f"unbekanntes Kapitel {datei} (Namen fest, siehe hilfe_inhalt.KAPITEL)"


def test_anker_gueltig_und_eindeutig():
    fehler = []
    for code, datei in _kapitel_echt():
        text = datei.read_text(encoding="utf-8")
        namen = [a for _e, _n, a in hi.ueberschriften(text) if a]
        for a in namen:
            if not hi.ANKER_NAME.match(a):
                fehler.append(f"{code}/{datei.name}: Anker {a!r} (nur a-z, 0-9, _)")
        doppelt = {a for a in namen if namen.count(a) > 1}
        if doppelt:
            fehler.append(f"{code}/{datei.name}: Anker doppelt {sorted(doppelt)}")
        for nr, zeile in enumerate(text.splitlines(), 1):
            if "{#" in zeile and not (zeile.startswith("#") and re.search(r"\{#[^}]*\}\s*$", zeile)):
                fehler.append(f"{code}/{datei.name}:{nr}: Anker nur am Ende einer Überschrift")
    # ein Kartenschlüssel darf nur in einem Kapitel Anker sein, sonst ist F1 nicht eindeutig
    for code in (o.name for o in SPRACHORDNER):
        for k in _kartenschluessel():
            orte = [d for d in hi.KAPITEL if k in hi.anker(hi.quelle(d, code, ECHT)[0])
                    and (ECHT / code / d).is_file()]
            if len(orte) > 1:
                fehler.append(f"{code}: Anker der Karte {k} in mehreren Kapiteln {orte}")
    assert not fehler, "\n".join(fehler)


def test_keine_toten_links():
    fehler = []
    for code, datei in _kapitel_echt():
        text = datei.read_text(encoding="utf-8")
        for nr, _t, ziel in hi.links(text):
            if hi.ist_extern(ziel):
                continue
            kapitel, anker = hi.ziel_zerlegen(ziel, datei.name)
            if kapitel not in hi.KAPITEL or "/" in ziel.partition("#")[0]:
                fehler.append(f"{code}/{datei.name}:{nr}: Link auf {ziel!r}, kein Kapitel")
                continue
            ziel_text = hi.quelle(kapitel, code, ECHT)[0]
            if anker and anker not in hi.anker(ziel_text):
                fehler.append(f"{code}/{datei.name}:{nr}: Anker {anker!r} fehlt in {kapitel}")
    assert not fehler, "\n".join(fehler)


def test_bilder_nur_aus_der_festen_liste():
    fehler = []
    for code, datei in _kapitel_echt():
        for nr, name in hi.bilder(datei.read_text(encoding="utf-8")):
            if name not in hi.BILDNAMEN:
                fehler.append(f"{code}/{datei.name}:{nr}: bild:{name} steht nicht in der festen Liste")
            elif name in hi.FOTO_TIPPS and (ECHT / "bilder").is_dir():
                for modus in hi.MODI:
                    if not (ECHT / "bilder" / f"{name}_{modus}.svg").is_file():
                        fehler.append(f"{code}/{datei.name}:{nr}: bilder/{name}_{modus}.svg fehlt")
    assert not fehler, "\n".join(fehler)


def test_karten_nur_mit_vorhandenem_schluessel():
    fehler = []
    schluessel = _kartenschluessel()
    for code, datei in _kapitel_echt():
        text = datei.read_text(encoding="utf-8")
        gut = {nr for nr, _k in hi.karten(text)}
        for nr, zeile in enumerate(text.splitlines(), 1):
            if "{{" in zeile and "karte" in zeile and nr not in gut:
                fehler.append(f"{code}/{datei.name}:{nr}: Karten-Einschub nur als eigene Zeile {{{{karte:<key>}}}}")
        for nr, k in hi.karten(text):
            if k not in schluessel and k not in KARTEN_NOCH_OFFEN:
                fehler.append(f"{code}/{datei.name}:{nr}: keine Hilfe-Karte {k!r}")
    assert not fehler, "\n".join(fehler)


def test_karten_noch_offen():
    erledigt = sorted(k for k in KARTEN_NOCH_OFFEN if k in _kartenschluessel())
    assert not erledigt, f"Karte jetzt vorhanden, aus KARTEN_NOCH_OFFEN entfernen: {erledigt}"


def test_kartenschluessel_wie_im_code():
    assert _kartenschluessel() == set(hk.KARTEN)


# Inhalt ohne Qt (eigene Kapitel)

FIXTURE = {
    "01_erste_schritte.md": ("# Erste Schritte\n\nFoto der Abisolierzange öffnen.\n\n## Foto {#foto}\n\nSenkrecht, "
                             "auf der Straße.\n\n~~~\n```\n## kein Kopf\n~~~\n"),
    "11_bibliotheken.md": "# Bibliotheken\n\n## Werkzeuge {#werkzeuge}\n\nListe.\n\n## Einsätze {#einsaetze}\n\nX.\n",
    "12_einsatz.md": (
        "# Einsatz\n\nMit <kbd>F1</kbd> zur [Foto-Seite](01_erste_schritte.md#foto) und [unten](#spiel).\n\n"
        "## Raster\n\n| Taste | Wirkung |\n|---|---|\n| <kbd>R</kbd> | Raster |\n\n"
        "## Offset {#offset}\n\n{{karte:offset}}\n\nMehr zum Offset, Datei `<name>_einlagen.<format>`.\n\n"
        "## Spiel {#spiel}\n\n{{karte:spiel}}\n\n![Licht](bild:foto_licht)\n\n![Zange](bild:einsatz_zange)\n\n"
        "```\n## kein Kopf {#nein}\n```\n"),
}


@pytest.fixture
def hilfe(tmp_path, monkeypatch):
    ordner = tmp_path / "hilfe"
    (ordner / "de").mkdir(parents=True)
    for name, text in FIXTURE.items():
        (ordner / "de" / name).write_text(text, encoding="utf-8")
    (ordner / "bilder").mkdir()
    for modus, farbe in (("dunkel", "red"), ("hell", "blue")):
        (ordner / "bilder" / f"foto_licht_{modus}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="400"><rect width="1600" height="400" '
            f'fill="{farbe}"/></svg>', encoding="utf-8")
    monkeypatch.setattr(hi, "ORDNER", ordner)
    monkeypatch.setattr(hi, "BUILD_BILDER", tmp_path / "build" / "hilfe_bilder")
    return ordner


def test_ueberschriften_anker_und_code(hilfe):
    text = FIXTURE["12_einsatz.md"]
    assert hi.ueberschriften(text) == [(1, "Einsatz", None), (2, "Raster", None), (2, "Offset", "offset"),
                                       (2, "Spiel", "spiel")]
    assert hi.anker_liste(text) == ["abschnitt_0", "abschnitt_1", "offset", "spiel"]
    assert hi.kapitel_mit_anker("spiel", "de") == "12_einsatz.md"
    assert hi.kapitel_mit_anker("nein", "de") is None              # im Codeblock zählt nichts
    assert hi.ziel_zerlegen("#spiel", "12_einsatz.md") == ("12_einsatz.md", "spiel")
    assert hi.ziel_zerlegen("01_erste_schritte.md", "x.md") == ("01_erste_schritte.md", "")


def test_rueckfall_auf_deutsch(hilfe):
    (hilfe / "en").mkdir()
    (hilfe / "en" / "12_einsatz.md").write_text("# Insert\n", encoding="utf-8")
    assert hi.quelle("12_einsatz.md", "en") == ("# Insert\n", "en")
    assert hi.quelle("01_erste_schritte.md", "en")[1] == "de"
    md = hi.vorbereiten(FIXTURE["01_erste_schritte.md"], "en", "dunkel", rueckfall=True)
    assert md.index("# Erste Schritte") < md.index(hi.MARKE_RUECKFALL) < md.index("## Foto")
    assert hi.quelle("99_gibt_es_nicht.md", "en") == ("", "de")


def test_bildaufloesung(hilfe, tmp_path):
    build = tmp_path / "build" / "hilfe_bilder"
    assert hi.bild_pfad("foto_licht", "de", "hell") == hilfe / "bilder" / "foto_licht_hell.svg"
    assert hi.bild_pfad("einsatz_zange", "en", "dunkel") is None
    (build / "de" / "dunkel").mkdir(parents=True)
    (build / "de" / "dunkel" / "einsatz_zange.png").write_bytes(b"x")
    assert hi.bild_pfad("einsatz_zange", "en", "dunkel") == build / "de" / "dunkel" / "einsatz_zange.png"
    (hilfe / "screenshots" / "en" / "dunkel").mkdir(parents=True)
    (hilfe / "screenshots" / "en" / "dunkel" / "einsatz_zange.png").write_bytes(b"x")
    assert hi.bild_pfad("einsatz_zange", "en", "dunkel") == hilfe / "screenshots" / "en" / "dunkel" / "einsatz_zange.png"
    md = hi.vorbereiten("![a](bild:einsatz_zange) ![b](bild:optionen) <kbd>Strg</kbd>", "de", "hell")
    assert hi.MARKE_BILD_FEHLT in md and "`Strg`" in md and "bild:" not in md


def test_suche_ohne_qt(hilfe):
    treffer = hi.suchen("abisolierzange", "de")
    assert [(t.datei, t.anker) for t in treffer] == [("01_erste_schritte.md", "abschnitt_0")]
    assert "Abisolierzange" in treffer[0].ausschnitt
    assert [(t.datei, t.anker) for t in hi.suchen("mehr offset", "de")] == [("12_einsatz.md", "offset")]
    # der Kartentext zählt mit, wenn die Suche ihn bekommt
    nur_karte = hi.suchen("Kraft einlegen", "de", karte_text=gh.karten_text)
    assert ("12_einsatz.md", "spiel") in [(t.datei, t.anker) for t in nur_karte]
    assert hi.suchen("   ", "de") == []
    strasse = hi.suchen("STRASSE", "de")                    # casefold: ß = ss; der Ausschnitt bleibt richtig
    assert [t.anker for t in strasse] == ["foto"] and "Straße" in strasse[0].ausschnitt
    assert "kein Kopf" not in [n for _e, n, _a in hi.ueberschriften(FIXTURE["01_erste_schritte.md"])]
    assert [t.anker for t in hi.suchen("<name>_einlagen", "de")] == ["offset"]     # spitze Klammern bleiben


# Fenster

@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    stil.schriften_laden()
    return a


@pytest.fixture
def hf(app, hilfe):
    f = gh.HilfeFenster()
    yield f
    f.close()
    f.deleteLater()


def _anker_im_dokument(doc) -> set[str]:
    namen = set()
    block = doc.begin()
    while block.isValid():
        it = block.begin()
        while not it.atEnd():
            namen |= set(it.fragment().charFormat().anchorNames())
            it += 1
        block = block.next()
    return namen


def test_fenster_zeigt_kapitel_mit_ankern_karte_und_bildern(hf):
    hf.zeigen("12_einsatz.md#spiel")
    QApplication.processEvents()
    assert hf.isVisible() and not hf.isModal() and hf.text.kapitel() == "12_einsatz.md"
    assert hf.text.source().fragment() == "spiel"
    doc = hf.text.document()
    assert {"abschnitt_0", "abschnitt_1", "offset", "spiel"} <= _anker_im_dokument(doc)
    text = doc.toPlainText()
    assert "@@" not in text and "{#spiel}" not in text and "{{" not in text
    assert tx("hilfekarten.spiel.satz") in text and tx("hilfekarten.offset.titel") in text
    assert tx("hilfe.fenster.bild_fehlt") in text                       # Bildschirmfoto fehlt: Platzhalter
    assert "<name>_einlagen.<format>" in text                            # Code mit spitzen Klammern bleibt
    bilder = []
    block = doc.begin()
    while block.isValid():
        it = block.begin()
        while not it.atEnd():
            cf = it.fragment().charFormat()
            if cf.isImageFormat() and cf.toImageFormat().name() != gh.KARTE_SYMBOL:     # „?“ der Karten
                bilder.append(cf.toImageFormat())
            it += 1
        block = block.next()
    assert len(bilder) == 1 and bilder[0].name().endswith("foto_licht_dunkel.svg")
    breite = bilder[0].width()                                          # 1600 × 400 verkleinert, Seiten wie vorher
    assert 320 <= breite <= min(gh.BILD_BREITE_MAX, hf.text.viewport().width())
    assert bilder[0].height() == pytest.approx(breite / 4, abs=1)
    assert "## Offset" not in text and "`" not in text and "kbd" not in text
    # Inhaltsverzeichnis: Kapitel in fester Reihenfolge, darunter die ##-Abschnitte
    # davor je Gruppe ein Kopf, nicht wählbar (Block 137)
    baum = hf.baum_inhalt
    assert [baum.topLevelItem(i).text(0) for i in range(baum.topLevelItemCount())] == [
        "START", "Erste Schritte", "BEREICHE", "Bibliotheken", "Einsatz"]
    assert baum.topLevelItem(0).flags() == Qt.NoItemFlags and baum.topLevelItem(0).data(0, gh.ROLLE_ZIEL) is None
    einsatz = baum.topLevelItem(4)
    assert [einsatz.child(i).text(0) for i in range(einsatz.childCount())] == ["Raster", "Offset", "Spiel"]
    assert baum.currentItem() is einsatz
    hf._eintrag_gewaehlt(einsatz.child(1))
    assert hf.text.source().fragment() == "offset"


def test_links_zurueck_und_vor(hf):
    hf.zeigen("12_einsatz.md")
    assert not hf.knopf_zurueck.isEnabled()
    # Link wie ein Klick: relative Ziele lösen sich an der Quelle auf
    hf.text.setSource(hf.text.source().resolved(QUrl("01_erste_schritte.md#foto")))
    assert hf.text.kapitel() == "01_erste_schritte.md" and hf.text.source().fragment() == "foto"
    assert hf.knopf_zurueck.isEnabled() and not hf.knopf_vor.isEnabled()
    assert "foto" in _anker_im_dokument(hf.text.document())
    hf.knopf_zurueck.click()
    assert hf.text.kapitel() == "12_einsatz.md" and hf.knopf_vor.isEnabled()
    hf.knopf_vor.click()
    assert hf.text.kapitel() == "01_erste_schritte.md"
    hf.ziel_oeffnen("#gibt_es_nicht")                           # fehlender Anker: Kapitel bleibt, kein Fehler
    assert hf.text.kapitel() == "01_erste_schritte.md"
    hf.ziel_oeffnen("99_unbekannt.md")
    assert hf.text.kapitel() == hi.ERSTE_SCHRITTE


def test_suche_im_fenster(hf):
    hf.zeigen()
    assert hf.text.kapitel() == hi.ERSTE_SCHRITTE                     # ohne Ziel: Erste Schritte
    treffer = hf.suchen("offset")
    assert hf.links.currentWidget() is hf.liste_treffer
    assert ("12_einsatz.md", "offset") in [(t.datei, t.anker) for t in treffer]
    assert hf.liste_treffer.count() == len(treffer)
    item = next(hf.liste_treffer.item(i) for i in range(hf.liste_treffer.count())
                if hf.liste_treffer.item(i).data(gh.ROLLE_ZIEL) == "12_einsatz.md#offset")
    assert "Einsatz › Offset" in item.text()
    hf._eintrag_gewaehlt(item)
    assert hf.text.kapitel() == "12_einsatz.md" and hf.text.source().fragment() == "offset"
    assert hf.suchen("xyzzy") == [] and hf.liste_treffer.item(0).text() == tx("hilfe.fenster.kein_treffer")
    hf.feld_suche.setText("abisolierzange")
    hf._erster_treffer()                                              # Eingabe öffnet den ersten Treffer
    assert hf.text.kapitel() == "01_erste_schritte.md"
    assert hf.suchen("") == [] and hf.links.currentWidget() is hf.baum_inhalt


def test_rueckfall_hinweis_im_fenster(hf, hilfe, monkeypatch):
    monkeypatch.setattr(sprache, "aktiv", lambda: "en")
    hf.zeigen("12_einsatz.md")
    assert hf.text.rueckfall and tx("hilfe.fenster.rueckfall") in hf.text.document().toPlainText()
    (hilfe / "en").mkdir()
    (hilfe / "en" / "12_einsatz.md").write_text("# Insert\n\nEnglish.\n", encoding="utf-8")
    hf.zeigen("12_einsatz.md")
    assert not hf.text.rueckfall and "English." in hf.text.document().toPlainText()
    assert tx("hilfe.fenster.rueckfall") not in hf.text.document().toPlainText()


def test_farbmodus_laedt_neu(hf, app):
    hf.zeigen("12_einsatz.md#spiel")
    try:
        stil.modus_setzen("hell")
        hf.farben_neu()
        assert hf.styleSheet().count(stil.FARBEN["hintergrund"]) >= 1
        namen = []
        block = hf.text.document().begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                cf = it.fragment().charFormat()
                if cf.isImageFormat() and cf.toImageFormat().name() != gh.KARTE_SYMBOL:
                    namen.append(cf.toImageFormat().name())
                it += 1
            block = block.next()
        assert namen and namen[0].endswith("foto_licht_hell.svg")
        # Gruppenköpfe tragen ihre Farbe am Eintrag: nach dem Wechsel die des neuen Satzes (Block 137)
        kopf = hf.baum_inhalt.topLevelItem(0)
        assert kopf.data(0, gh.ROLLE_GRUPPE)
        assert kopf.foreground(0).color().name() == QColor(stil.FARBEN["text_gedaempft"]).name()
        assert hf.text.source().fragment() == "spiel"
    finally:
        stil.modus_setzen("dunkel")


def test_lage_merken_und_pruefen(app, hilfe):
    gemerkt = []
    f = gh.HilfeFenster(lage=[100, 120, 800, 600], lage_merken=gemerkt.append)
    try:
        f.zeigen()
        assert (f.width(), f.height()) == (800, 600)
        f.resize(700, 500)
        f.hide()
        assert gemerkt[-1][2:4] == [700, 500]
    finally:
        f.deleteLater()
    frei = QApplication.primaryScreen().availableGeometry()
    gut = [frei.left() + 100, frei.top() + 100, 700, 500]
    assert gh.lage_rechteck(gut) == gh.QRect(*gut) and gh.lage_rechteck(gut + [1]) == gh.QRect(*gut)
    # weit neben jedem Bildschirm oder Titelleiste über dem oberen Rand: auf den Bildschirm geschoben
    for lage in ([-50000, 0, 700, 500], [frei.left() + 100, frei.top() - 5, 700, 500]):
        r = gh.lage_rechteck(lage)
        assert r is not None and frei.contains(r) and r.top() >= frei.top() + gh.TITEL_PX, (lage, r)
    assert gh.lage_rechteck([0, 0, 100, 100]) is None                     # kleiner als das Minimum
    assert gh.lage_rechteck("kaputt") is None and gh.lage_rechteck(None) is None


def test_maximiert_gemerkt(app, hilfe):
    frei = QApplication.primaryScreen().availableGeometry()
    f = gh.HilfeFenster(lage=[frei.left() + 50, frei.top() + 80, 800, 600, 1])
    try:
        f.zeigen()
        assert f.isMaximized()
        assert f.lage_liste()[4] == 1
    finally:
        f.deleteLater()


# Anbindung im Hauptfenster

@pytest.fixture
def fenster(app, hilfe, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path / "Ablage")
    f.resize(1440, 900)
    f.show()
    f.activateWindow()
    QApplication.processEvents()
    yield f
    f.einsatz_ansicht.hilfekarte.schliessen()
    if f.hilfe_fenster is not None:
        f.hilfe_fenster.close()
    f.close()


def test_f1_je_seite(fenster, hilfe):
    erwartet = {BEREICH_ERFASSUNG: "10_erfassung.md", BEREICH_EINSATZ: "12_einsatz.md",
                BEREICH_SCHUBLADE: "13_schublade.md"}
    for bereich, ziel in erwartet.items():
        fenster.bereich_setzen(bereich)
        QApplication.processEvents()
        assert gh.ziel_fuer(fenster) == ziel
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    for index, ziel in enumerate(("11_bibliotheken.md#werkzeuge", "11_bibliotheken.md#einsaetze",
                                  "11_bibliotheken.md")):          # Anker „schubladen“ fehlt: Kapitel oben
        fenster.bibliotheken.knopf(index).click()
        QApplication.processEvents()
        assert gh.ziel_fuer(fenster) == ziel


def test_f1_taste_und_fragezeichen(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    QApplication.processEvents()
    assert fenster.f1_gedrueckt()
    h = fenster.hilfe_fenster
    assert h is not None and h.isVisible() and h.text.kapitel() == "12_einsatz.md"
    assert h.parentWidget() is fenster and h.isWindow()
    h.hide()
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    QApplication.processEvents()
    QTest.keyClick(fenster.vorschau, Qt.Key_F1)                       # Ereignis an der Anwendung abgefangen
    assert h.isVisible() and h.text.kapitel() == "10_erfassung.md"
    h.hide()
    fenster.bereich_setzen(BEREICH_SCHUBLADE)
    fenster.knopf_hilfe.click()
    assert fenster.hilfe_fenster is h and h.isVisible() and h.text.kapitel() == "13_schublade.md"
    assert fenster.knopf_hilfe.toolTip() == tx("hilfe.knopf.tipp")
    h.hide()
    assert fenster.extra[gh.SCHLUESSEL_LAGE][2:4] == [h.width(), h.height()]
    # kein eigener Filter an der Anwendung: F1 hängt am Filter des Scrollrads (jeder Filter sieht jedes Ereignis)
    from werkzeugkontur import gui_rad
    assert gui_rad._filter.tasten == gh.F1.taste
    assert len(QApplication.instance().findChildren(gui_rad.RadFilter)) == 1


def test_f1_zur_karte_unter_der_maus(fenster):
    fenster.bereich_setzen(BEREICH_EINSATZ)
    a = fenster.einsatz_ansicht
    a.inspektor_reiter.gewaehlt.emit(0)
    a.gruppen["taschen"].setAufgeklappt(True, merken=False)
    QApplication.processEvents()
    a.inspektor.scroll.ensureWidgetVisible(a.feld_offset)
    QApplication.processEvents()
    h = a.hilfekarte
    punkt = a.feld_offset.mapToGlobal(a.feld_offset.rect().center())
    h.maus = lambda: punkt
    assert hk.karte_fuer_f1() == "offset"
    assert gh.ziel_fuer(fenster) == "12_einsatz.md#offset"
    fenster.f1_gedrueckt()
    assert fenster.hilfe_fenster.text.source().fragment() == "offset"
    # offene Karte geht vor; Anker fehlt in der Hilfe: Kapitel der Seite
    h.maus = lambda: QPoint(-10000, -10000)
    h.fenster.zeigen_fuer("magnete")
    h.fenster.show()
    assert hk.karte_fuer_f1() == "magnete"
    assert gh.ziel_fuer(fenster) == "12_einsatz.md"
    h.fenster.hide()


class ExportDialog(QDialog):
    """Gleicher Klassenname wie der echte Export-Dialog: die Zuordnung geht über den Namen."""


def test_f1_im_modalen_dialog(fenster):
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    dialog = ExportDialog(fenster)
    dialog.setWindowModality(Qt.ApplicationModal)
    dialog.show()
    QApplication.processEvents()
    try:
        assert QApplication.activeModalWidget() is dialog
        assert gh.ziel_fuer(fenster) == "15_export_drucken.md"
        assert fenster.f1_gedrueckt()
        h = fenster.hilfe_fenster
        assert h.parentWidget() is dialog and h.isVisible() and h.isWindow()      # sonst wäre es gesperrt
        assert h.text.kapitel() == "15_export_drucken.md"
        fenster.bereich_setzen(BEREICH_SCHUBLADE)
        assert gh.ziel_fuer(fenster) == "14_grundplatte.md"                         # Grundplatten exportieren
    finally:
        dialog.hide()
    QApplication.processEvents()
    assert h.parentWidget() is fenster and h.isVisible()
    dialog.deleteLater()
    QApplication.processEvents()
    assert h.isVisible()                                                            # überlebt den Dialog


def test_leere_zustaende_verlinken_erste_schritte(fenster):
    start = fenster.startflaeche
    assert start.isVisible() and "href" in start.label_hilfe.text()
    start.label_hilfe.linkActivated.emit(hi.ERSTE_SCHRITTE)
    assert fenster.hilfe_fenster.text.kapitel() == hi.ERSTE_SCHRITTE
    fenster.hilfe_fenster.hide()
    fenster.bereich_setzen(BEREICH_BIBLIOTHEK)
    QApplication.processEvents()
    b = fenster.bibliothek_ansicht
    assert b.mitte.currentWidget() is b.label_leer
    assert tx("hilfe.leer.erste_schritte") in b.label_leer.text() and "href" in b.label_leer.text()
    b.label_leer.linkActivated.emit(hi.ERSTE_SCHRITTE)
    assert fenster.hilfe_fenster.isVisible()


def test_karte_zeigt_f1_hinweis(app):
    karte = hk.KartenFenster()
    try:
        karte.zeigen_fuer("spiel")
        assert karte.label_f1.text() == tx("hilfe.karte.f1")
        ohne = (2 + hk.GRAFIK_HOEHE + 12 + karte.label_titel.sizeHint().height() + 4
                + karte.label_satz.heightForWidth(hk.KARTE_BREITE - 30) + 14)
        assert karte.height() >= ohne + karte.label_f1.sizeHint().height()
    finally:
        karte.deleteLater()


# Abgleich (Bericht)

def test_abgleich_bericht(hilfe, monkeypatch, capsys):
    fehlen = ha.karten_ohne_abschnitt("de")
    assert "spiel" not in fehlen and "offset" not in fehlen and "magnete" in fehlen
    assert ha.betroffene_kapitel(["gui_einsatz.py", "gui_optionen.py", "egal.py"]) == {
        "12_einsatz.md": ["gui_einsatz.py"], "16_optionen.md": ["gui_optionen.py"],
        "20_tastenkuerzel.md": ["gui_einsatz.py"]}
    monkeypatch.setattr(ha, "geaenderte_dateien", lambda seit, repo=ha.REPO: ["gui_einsatz.py"])
    text = ha.bericht("abc123")
    assert "- [ ] Hilfe-Karte `magnete`" in text
    assert "- [ ] Kapitel „Einsatz“ (`12_einsatz.md`) prüfen, seit `abc123` geändert: `gui_einsatz.py`" in text


def test_abgleich_endet_immer_mit_null(capsys):
    assert ha.main(["--seit", "gibt_es_sicher_nicht_123"]) == 0
    assert "nicht ermittelt" in capsys.readouterr().out
    assert ha.main(["--unbekannt"]) == 0


# Nacharbeit nach der Prüfung (Fable)

def test_lage_bleibt_beim_beenden_mit_offener_hilfe(fenster):
    """Programm mit offener Hilfe schließen: Lage und Größe stehen in der gespeicherten Einstellungsdatei."""
    import json
    h = fenster.hilfe_oeffnen("12_einsatz.md")
    h.resize(733, 544)
    QApplication.processEvents()
    fenster.close()
    assert not h.isVisible()
    gespeichert = json.loads(fenster.einstellungsdatei.read_text(encoding="utf-8"))[gh.SCHLUESSEL_LAGE]
    assert gespeichert[2:4] == [733, 544]


class OptionenDialog(QDialog):
    """Gleicher Name wie der echte Optionen-Dialog."""


def test_verschachtelte_modale_dialoge(fenster):
    aussen = OptionenDialog(fenster)
    aussen.setWindowModality(Qt.ApplicationModal)
    aussen.show()
    innen = ExportDialog(aussen)
    innen.setWindowModality(Qt.ApplicationModal)
    innen.show()
    QApplication.processEvents()
    try:
        assert QApplication.activeModalWidget() is innen
        fenster.f1_gedrueckt()
        h = fenster.hilfe_fenster
        assert h.parentWidget() is innen
        innen.hide()
        assert h.parentWidget() is fenster                    # sofort sicher zu Hause
        QApplication.processEvents()
        assert QApplication.activeModalWidget() is aussen
        assert h.parentWidget() is aussen and h.isVisible()   # danach am Dialog darunter, sonst wäre es gesperrt
        aussen.hide()
        QApplication.processEvents()
        assert h.parentWidget() is fenster and h.isVisible()
    finally:
        innen.hide()
        aussen.hide()
        innen.deleteLater()
        aussen.deleteLater()


def test_bild_glatt_verkleinert_und_gross_per_klick(hf, hilfe):
    hf.resize(900, 700)
    hf.zeigen("12_einsatz.md#spiel")
    QApplication.processEvents()
    doc = hf.text.document()
    pfad = hilfe / "bilder" / "foto_licht_dunkel.svg"
    url = QUrl.fromLocalFile(str(pfad.resolve()))
    bild = doc.resource(gh.QTextDocument.ImageResource, url)
    assert bild is not None and bild.width() == hf.text._bildgrenze() < 1600     # vorskaliert, nicht im Dokument
    # Stelle des Bilds im Text: Klick darauf öffnet es in Originalgröße
    block = doc.begin()
    stelle = None
    while block.isValid() and stelle is None:
        it = block.begin()
        while not it.atEnd():
            cf = it.fragment().charFormat()
            if cf.isImageFormat() and cf.toImageFormat().name() != gh.KARTE_SYMBOL:
                stelle = it.fragment().position()
                break
            it += 1
        block = block.next()
    c = QTextCursor(doc)
    c.setPosition(stelle)
    hf.text.setTextCursor(c)
    hf.text.ensureCursorVisible()
    QApplication.processEvents()
    links = hf.text.cursorRect(c)
    punkt = QPoint(links.x() + 20, links.bottom() - 20)
    assert Path(hf.text.bild_an(punkt)) == pfad.resolve()
    QTest.mouseClick(hf.text.viewport(), Qt.LeftButton, Qt.NoModifier, punkt)
    gross = [w for w in QApplication.topLevelWidgets() if isinstance(w, gh.BildFenster) and w.isVisible()]
    assert len(gross) == 1 and gross[0].label_bild.pixmap().width() == 1600
    assert gross[0].windowTitle() == tx("hilfe.fenster.bild_titel") and not gross[0].isModal()
    gross[0].close()


def test_echte_ueberschriften_wie_im_dokument(app):
    """Jedes echte Kapitel laden: die Überschriften im Dokument von Qt stimmen mit `ueberschriften` überein (sonst
    säßen die Anker an falschen Stellen, etwa bei Setext-Überschriften oder # in Listen und Zitaten)."""
    f = gh.HilfeFenster()
    fehler = []
    try:
        for code, datei in _kapitel_echt():
            if code != sprache.aktiv():
                continue
            f.zeigen(datei.name)
            doc = f.text.document()
            im_dokument = []
            block = doc.begin()
            while block.isValid():
                if block.blockFormat().headingLevel() > 0:
                    im_dokument.append((block.blockFormat().headingLevel(), block.text().replace("​", "")))
                block = block.next()
            erwartet = [(e, re.sub(r"[*`]", "", n).strip()) for e, n, _a in hi.ueberschriften(datei.read_text(encoding="utf-8"))]
            if [e for e, _n in im_dokument] != [e for e, _n in erwartet] or \
                    [re.sub(r"\s+", " ", n).strip() for _e, n in im_dokument] != [n for _e, n in erwartet]:
                fehler.append(f"{datei.name}: Dokument {im_dokument} ≠ Quelle {erwartet}")
    finally:
        f.close()
        f.deleteLater()
    assert not fehler, "\n".join(fehler)


def test_keine_html_tags_ausser_kbd():
    """Außer <kbd> kein HTML im Text (Qt zeigte es nicht oder anders); in Code (`…` und Codeblöcken) ist alles frei."""
    fehler = []
    for code, datei in _kapitel_echt():
        for nr, zeile, art in hi.zeilen(datei.read_text(encoding="utf-8")):
            if art != "text":
                continue
            ohne_code = re.sub(r"(`+).*?\1", "", zeile)
            for tag in re.findall(r"</?([A-Za-z][A-Za-z0-9]*)\b[^>]*>", ohne_code):
                if tag.lower() != "kbd":
                    fehler.append(f"{code}/{datei.name}:{nr}: <{tag}> außerhalb von Code")
    assert not fehler, "\n".join(fehler)


def test_links_in_leeren_zustaenden_per_tastatur(fenster):
    for label in (fenster.startflaeche.label_hilfe, fenster.bibliothek_ansicht.label_leer):
        assert label.textInteractionFlags() & Qt.LinksAccessibleByKeyboard
        assert label.focusPolicy() & Qt.TabFocus


def test_strg_f_und_codebloecke(hf):
    hf.zeigen("01_erste_schritte.md")
    assert hf.kuerzel_suche.key() == gh.QKeySequence(gh.QKeySequence.Find)
    hf.feld_suche.setText("abc")
    hf._suche_fokus()
    assert hf.feld_suche.selectedText() == "abc"
    # Codeblock bleibt Festbreite, ohne Tastenhintergrund
    block = hf.text.document().begin()
    while block.isValid() and "kein Kopf" not in block.text():
        block = block.next()
    assert block.isValid() and block.blockFormat().nonBreakableLines()
    cf = block.begin().fragment().charFormat()
    assert cf.background().style() == Qt.NoBrush


# Aussehen nach dem Mockup (Block 137)

def test_zitate_und_bilder_in_allen_sprachen_gleich():
    """Neues Markup steht in jeder Sprache gleich: je Kapitel dieselbe Zahl Hinweis-Kästen (`> `) und dieselben
    Bilder in derselben Reihenfolge wie im deutschen Kapitel."""
    fehler = []
    for code, datei in _kapitel_echt():
        if code == hi.QUELLE:
            continue
        de = (ECHT / hi.QUELLE / datei.name).read_text(encoding="utf-8")
        text = datei.read_text(encoding="utf-8")
        zitate = [len([z for _nr, z, art in hi.zeilen(t) if art == "text" and z.lstrip().startswith(">")])
                  for t in (de, text)]
        if zitate[0] != zitate[1]:
            fehler.append(f"{code}/{datei.name}: {zitate[1]} Zitatzeilen, deutsch {zitate[0]}")
        if [n for _nr, n in hi.bilder(de)] != [n for _nr, n in hi.bilder(text)]:
            fehler.append(f"{code}/{datei.name}: Bilder anders als im deutschen Kapitel")
    assert not fehler, "\n".join(fehler)


def test_diagramme_in_der_bildliste():
    for name in hi.DIAGRAMME:
        assert name in hi.BILDNAMEN
        for modus in hi.MODI:
            assert (ECHT / "bilder" / f"{name}_{modus}.svg").is_file()


def test_gruppen_der_kapitel():
    assert [hi.gruppe(d) for d in hi.KAPITEL] == (["start"] + ["grundlagen"] * 2 + ["bereiche"] * 7
                                                  + ["nachschlagen"] * 3)


def _rahmen(doc):
    """Rahmen im Hauptrahmen ohne Tabellen: (Rahmen, Hintergrund #rrggbb)."""
    from PySide6.QtGui import QTextTable
    return [(r, r.frameFormat().background().color().name()) for r in doc.rootFrame().childFrames()
            if not isinstance(r, QTextTable)]


def test_hinweis_kasten(hf, hilfe):
    (hilfe / "de" / "12_einsatz.md").write_text(
        "# Einsatz\n\nEinleitung.\n\n## Spiel {#spiel}\n\nVorher.\n\n"
        "> **Erfahrungswert:** Meist 0,15 mm, siehe [Spiel](#spiel).\n\nNachher.\n\n## Ende {#ende}\n\nSchluss.\n",
        encoding="utf-8")
    hf.zeigen("12_einsatz.md")
    doc = hf.text.document()
    kaesten = [r for r, farbe in _rahmen(doc) if farbe == QColor(stil.FARBEN["kasten"]).name()]
    assert len(kaesten) == 1
    block = doc.findBlock(kaesten[0].firstPosition())
    assert block.text().startswith("Erfahrungswert:") and "0,15 mm" in block.text()
    assert block.blockFormat().intProperty(QTextFormat.BlockQuoteLevel) == 0 and block.blockFormat().leftMargin() == 0
    farben = {}
    it = block.begin()
    while not it.atEnd():
        cf = it.fragment().charFormat()
        farben[it.fragment().text().strip()] = cf.foreground().color().name()
        it += 1
    assert farben["Erfahrungswert:"] == QColor(stil.FARBEN["kasten_marke"]).name()
    assert farben["Spiel"] == QColor(stil.FARBEN["link"]).name()
    # Sprung im selben Kapitel baut nicht noch einmal um (auch keine Abstände); kein Zitat bleibt übrig
    hoehe = doc.size().height()
    hf.ziel_oeffnen("#ende")
    hf.ziel_oeffnen("#spiel")
    assert hf.text.source().fragment() == "spiel"
    assert len([r for r, farbe in _rahmen(doc) if farbe == QColor(stil.FARBEN["kasten"]).name()]) == 1
    assert doc.size().height() == hoehe
    b = doc.begin()
    while b.isValid():
        assert b.blockFormat().intProperty(QTextFormat.BlockQuoteLevel) == 0, b.text()
        b = b.next()


def test_karte_mit_kopf_und_symbol(hf):
    hf.zeigen("12_einsatz.md#offset")
    doc = hf.text.document()
    karten = [r for r, farbe in _rahmen(doc) if farbe == QColor(stil.FARBEN["nav_an_grund"]).name()]
    assert len(karten) == 2                                      # offset und spiel
    text = doc.toPlainText()
    assert text.count(tx("hilfe.fenster.karte_marke")) == 2
    assert not doc.resource(gh.QTextDocument.ImageResource, QUrl(gh.KARTE_SYMBOL)).isNull()


BEGRIFFE = ("# Begriffe\n\nWörter mit fester Bedeutung.\n\n## A bis E {#begriffe_a_e}\n\n**Bezug**: Woher der "
            "Maßstab kommt.\n\n**Bin**: Ein Kasten.\n\n**Einheit**: 42 mm, siehe [oben](#begriffe_a_e).\n\n"
            "## F bis Z {#begriffe_f_z}\n\n**Énorme** : Ein Akzent.\n\n**Zapfen**: Ein Stift.\n")


def _leiste(doc) -> list[tuple[str, str]]:
    """Links mit Hintergrund (Buchstabenleiste): (Text, Ziel)."""
    aus = []
    b = doc.begin()
    while b.isValid():
        it = b.begin()
        while not it.atEnd():
            cf = it.fragment().charFormat()
            if cf.isAnchor() and cf.anchorHref() and cf.background().style() != Qt.NoBrush:
                aus.append((it.fragment().text().strip("\u00a0"), cf.anchorHref()))
            it += 1
        b = b.next()
    return aus


def test_begriffe_mit_buchstabenleiste(hf, hilfe):
    (hilfe / "de" / "21_begriffe.md").write_text(BEGRIFFE, encoding="utf-8")
    hf.zeigen("21_begriffe.md")
    doc = hf.text.document()
    assert _leiste(doc) == [("B", "#buchstabe_b"), ("E", "#buchstabe_e"), ("Z", "#buchstabe_z")]
    anker = _anker_im_dokument(doc)
    assert {"buchstabe_b", "buchstabe_e", "buchstabe_z", "begriffe_a_e", "begriffe_f_z"} <= anker
    text = doc.toPlainText()
    # toPlainText macht aus dem Zeilenumbruch im Absatz (U+2028) ein \n
    assert "Bezug\nWoher der Maßstab kommt." in text and "Énorme\nEin Akzent." in text
    assert "Bezug:" not in text
    # Klick auf einen Buchstaben, zweimal: eine Leiste, die Anker bleiben, die Überschriften stimmen
    hoehe = doc.size().height()
    for _ in range(2):
        hf.text.setSource(hf.text.source().resolved(QUrl("#buchstabe_e")))
        assert hf.text.source().fragment() == "buchstabe_e"
    assert len(_leiste(doc)) == 3 and _anker_im_dokument(doc) == anker
    assert doc.size().height() == hoehe
    ebenen = []
    b = doc.begin()
    while b.isValid():
        if b.blockFormat().headingLevel():
            ebenen.append(b.blockFormat().headingLevel())
        b = b.next()
    assert ebenen == [1, 2, 2]                                   # große Buchstaben sind keine Überschriften


def test_begriffe_ohne_lateinische_buchstaben(hf, hilfe):
    """zh: die Begriffe beginnen nicht mit Buchstaben, die Leiste zeigt die Abschnitte."""
    (hilfe / "de" / "21_begriffe.md").write_text(
        "# 术语\n\n说明。\n\n## A 至 E {#begriffe_a_e}\n\n**凹槽**：收纳盒。\n\n**Data-Matrix 码**：码。\n\n"
        "## F 至 K {#begriffe_f_k}\n\n**版本**：状态。\n", encoding="utf-8")
    hf.zeigen("21_begriffe.md")
    doc = hf.text.document()
    assert _leiste(doc) == [("A 至 E", "#begriffe_a_e"), ("F 至 K", "#begriffe_f_k")]
    assert not any(a.startswith("buchstabe_") for a in _anker_im_dokument(doc))
    assert "凹槽\n收纳盒。" in doc.toPlainText()


def test_titel_einleitung_und_spalte(hf, hilfe):
    hf.zeigen("12_einsatz.md")
    hf.resize(1400, 800)                                         # nach zeigen: das setzt die gemerkte Lage
    QApplication.processEvents()
    assert hf.text.lineWrapMode() == gh.QTextEdit.FixedPixelWidth
    assert hf.text.lineWrapColumnOrWidth() == gh.SPALTE_MAX
    assert hf.text._bildgrenze() <= gh.SPALTE_MAX
    doc = hf.text.document()
    titel = doc.begin()
    assert titel.blockFormat().headingLevel() == 1
    assert titel.begin().fragment().charFormat().font().pixelSize() == 2 * hf.text._schriftgroesse()
    hf.resize(700, 600)
    QApplication.processEvents()
    assert hf.text.lineWrapMode() == gh.QTextEdit.WidgetWidth
    assert hf.label_titel.text().endswith(tx("hilfe.fenster.titel"))
    assert hf.feld_suche.maximumWidth() == gh.SUCHE_BREITE_MAX


def test_einleitung_nicht_auf_dem_rueckfall_hinweis(hf, hilfe, monkeypatch):
    """Fehlt das Kapitel in der Sprache, steht der Hinweis unter dem Titel; die Einleitung ist der Absatz danach."""
    (hilfe / "en").mkdir()
    monkeypatch.setattr(sprache, "aktiv", lambda: "en")
    hf.zeigen("01_erste_schritte.md")
    doc = hf.text.document()
    groesse = round(hf.text._schriftgroesse() * 1.15)
    b = doc.begin()
    while b.isValid() and not b.text().startswith(tx("hilfe.fenster.rueckfall")):
        b = b.next()
    assert b.isValid() and b.begin().fragment().charFormat().font().pixelSize() != groesse
    while b.isValid() and "Abisolierzange" not in b.text():
        b = b.next()
    assert b.begin().fragment().charFormat().font().pixelSize() == groesse


def test_tabellenkopf_auf_panel(hf):
    from PySide6.QtGui import QTextTable
    hf.zeigen("12_einsatz.md")
    tabellen = [r for r in hf.text.document().rootFrame().childFrames() if isinstance(r, QTextTable)]
    assert tabellen
    kopf = tabellen[0].cellAt(0, 0).format().background()
    assert kopf.color().name() == QColor(stil.FARBEN["panel"]).name()
    assert tabellen[0].cellAt(1, 0).format().background().style() == Qt.NoBrush


def test_echte_kapitel_aller_sprachen_im_fenster(app, monkeypatch):
    """Jedes echte Kapitel in jeder Sprache laden: keine Marke und kein Zitat bleibt übrig, jeder Link führt auf ein
    Kapitel und einen vorhandenen Anker."""
    f = gh.HilfeFenster()
    fehler = []
    try:
        for ordner in SPRACHORDNER:
            monkeypatch.setattr(sprache, "aktiv", lambda c=ordner.name: c)
            for datei in hi.KAPITEL:
                f.zeigen(datei)
                doc = f.text.document()
                ort = f"{ordner.name}/{datei}"
                if "@@" in doc.toPlainText():
                    fehler.append(f"{ort}: Marke übrig")
                im_dokument = _anker_im_dokument(doc)
                b = doc.begin()
                while b.isValid():
                    if b.blockFormat().intProperty(QTextFormat.BlockQuoteLevel):
                        fehler.append(f"{ort}: Zitat übrig: {b.text()[:40]}")
                    it = b.begin()
                    while not it.atEnd():
                        ziel = it.fragment().charFormat().anchorHref()
                        if ziel and not hi.ist_extern(ziel):
                            kapitel, anker = hi.ziel_zerlegen(ziel, datei)
                            if kapitel not in hi.KAPITEL:
                                fehler.append(f"{ort}: Link {ziel}")
                            elif anker and anker not in (im_dokument if kapitel == datei else
                                                         hi.anker(hi.quelle(kapitel, ordner.name)[0])):
                                fehler.append(f"{ort}: Anker fehlt {ziel}")
                        it += 1
                    b = b.next()
    finally:
        f.close()
        f.deleteLater()
    assert not fehler, "\n".join(fehler)
