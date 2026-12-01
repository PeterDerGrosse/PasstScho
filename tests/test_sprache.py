# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 123: Sprachen (Lastenheft UI13). Texttabelle, Mehrzahl, Platzhalter, Zahlenformat, Sprachwahl,
Vollständigkeit je Sprache und Breite der Bildtexte in den Hilfe-Karten."""
import os
import re
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QFontMetricsF, QTextLayout
from PySide6.QtWidgets import QApplication

from werkzeugkontur import sprache

SRC = Path(sprache.__file__).parent
ANDERE = [c for c in sprache.SPRACHEN if c != sprache.QUELLE]
# Mehrzahlformen, die jede Sprache je Eintrag braucht (CLDR, nur ganze Zahlen)
FORMEN = {"de": {"one", "other"}, "en": {"one", "other"}, "fr": {"one", "other"}, "es": {"one", "other"},
          "zh": {"other"}}
BILD_MAX_PX = 272                    # Grafik 280 px breit, Text mittig auf 140, je Seite 4 px Luft


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def tabellen(tmp_path, monkeypatch):
    """Eigener Sprachordner für Tests der Mechanik (die echten Tabellen bleiben unberührt)."""
    (tmp_path / "de").mkdir()
    (tmp_path / "fr").mkdir()
    (tmp_path / "zh").mkdir()
    (tmp_path / "de" / "probe.toml").write_text(
        '[werkzeuge]\nanzahl = { one = "{n} Werkzeug", other = "{n} Werkzeuge" }\n'
        'gruss = "Hallo {name}"\nnur_de = "nur deutsch"\n', encoding="utf-8")
    (tmp_path / "fr" / "probe.toml").write_text(
        '[werkzeuge]\nanzahl = { one = "{n} outil", other = "{n} outils" }\ngruss = "Bonjour {name}"\n',
        encoding="utf-8")
    (tmp_path / "zh" / "probe.toml").write_text('[werkzeuge]\nanzahl = { other = "{n} 件工具" }\n', encoding="utf-8")
    monkeypatch.setattr(sprache, "ORDNER", tmp_path)
    sprache.neu_laden()
    yield
    sprache.setzen("de")
    sprache.neu_laden()


def test_tests_laufen_deutsch():
    assert os.environ[sprache.UMGEBUNG] == "de"
    assert sprache.aktiv() == "de"
    assert sprache.bestimmen({"sprache": "zh"}) == "de"          # Umgebung schlägt die Einstellung


def test_mehrzahl_platzhalter_und_rueckfall(tabellen):
    tx = sprache.tx
    assert tx("probe.werkzeuge.anzahl", n=1) == "1 Werkzeug"
    assert tx("probe.werkzeuge.anzahl", n=3) == "3 Werkzeuge"
    assert tx("probe.werkzeuge.anzahl", n=0) == "0 Werkzeuge"
    assert tx("probe.werkzeuge.gruss", name="Peter") == "Hallo Peter"
    sprache.setzen("fr")
    assert tx("probe.werkzeuge.anzahl", n=0) == "0 outil"            # Französisch: 0 ist Einzahl
    assert tx("probe.werkzeuge.anzahl", n=1) == "1 outil"
    assert tx("probe.werkzeuge.anzahl", n=2) == "2 outils"
    assert tx("probe.werkzeuge.nur_de") == "nur deutsch"             # fehlt: deutscher Text
    sprache.setzen("zh")
    assert tx("probe.werkzeuge.anzahl", n=1) == "1 件工具"
    assert tx("probe.werkzeuge.gruss", name="A") == "Hallo A"
    assert tx("probe.gibt.es.nicht") == "probe.gibt.es.nicht"        # fehlt überall: Schlüssel
    sprache.setzen("de")
    assert tx("probe.werkzeuge.gruss") == "Hallo {name}"             # Wert fehlt: Platzhalter bleibt, kein Absturz


def test_tx_stuerzt_nicht_ab(tabellen, tmp_path):
    """Kaputte Texte geben den Rohtext zurück, kaputte Dateien fallen auf Deutsch zurück, leere Texte gelten als
    fehlend."""
    (tmp_path / "de" / "kaputt.toml").write_text(
        'a = "offen { Klammer"\nb = "zu } Klammer"\nc = "leer {}"\nd = "Zahl {0}"\ne = "Feld {n.x}"\n'
        'f = "Format {n:zz}"\ng = "gut {n}"\n', encoding="utf-8")
    (tmp_path / "fr" / "kaputt.toml").write_text('g = ""\n', encoding="utf-8")
    (tmp_path / "fr" / "syntax.toml").write_text('das ist = kein toml = "\n', encoding="utf-8")
    (tmp_path / "de" / "bom.toml").write_bytes('\ufeffh = "mit BOM"\n'.encode("utf-8"))
    sprache.neu_laden()
    tx = sprache.tx
    assert tx("kaputt.a", n=1) == "offen { Klammer"
    assert tx("kaputt.b", n=1) == "zu } Klammer"
    assert tx("kaputt.c", n=1) == "leer {}"
    assert tx("kaputt.d", n=1) == "Zahl {0}"
    assert tx("kaputt.e", n=1) == "Feld {n.x}"
    assert tx("kaputt.f", n=1) == "Format {n:zz}"
    assert tx("bom.h") == "mit BOM"
    sprache.setzen("fr")
    assert tx("kaputt.g", n=2) == "gut 2"                             # leerer Text: deutsch
    assert tx("probe.werkzeuge.gruss", name="A") == "Bonjour A"       # Syntaxfehler in einer Datei stört die anderen nicht


def test_tabelle_flach_und_mehrzahl_erkannt(tabellen):
    t = sprache.tabelle("de")
    assert t["probe.werkzeuge.anzahl"] == {"one": "{n} Werkzeug", "other": "{n} Werkzeuge"}
    assert sprache.platzhalter("{n} von {gesamt} {{kein}}") == {"n", "gesamt"}


def test_zahlenformat_je_sprache():
    erwartet = {"de": "12,5", "en": "12.5", "fr": "12,5", "es": "12,5", "zh": "12.5"}
    try:
        for code, text in erwartet.items():
            sprache.setzen(code)
            assert sprache.zahl(12.5) == text
        sprache.setzen("de")
        assert sprache.zahl(2.50, 2, kuerzen=True) == "2,5"
        assert sprache.zahl(3.0, 2, kuerzen=True) == "3"
        assert sprache.zahl(-0.01, 1) == "0,0"
        assert sprache.zahl(7, 0) == "7"
    finally:
        sprache.setzen("de")


def _alle_verfuegbar(monkeypatch):
    monkeypatch.setattr(sprache, "verfuegbar", lambda code: code in sprache.SPRACHEN)


def test_sprachwahl_reihenfolge(monkeypatch):
    monkeypatch.delenv(sprache.UMGEBUNG)
    _alle_verfuegbar(monkeypatch)
    monkeypatch.setattr(sprache, "windows_sprache", lambda: "fr")
    assert sprache.bestimmen({}) == "fr"                             # ohne Wahl: Windows
    assert sprache.bestimmen({"sprache": "es"}) == "es"              # Wahl schlägt Windows
    assert sprache.bestimmen({"sprache": "xx"}) == "fr"              # unbekannte Wahl zählt nicht
    monkeypatch.setattr(sprache, "windows_sprache", lambda: None)
    assert sprache.bestimmen({}) == "en"                             # sonst Englisch
    monkeypatch.setenv(sprache.UMGEBUNG, "zh-CN")
    assert sprache.bestimmen({"sprache": "es"}) == "zh"


def test_leere_sprache_wird_nicht_gewaehlt(monkeypatch):
    """Bis die Übersetzungen da sind, ergibt eine leere Sprache Deutsch (sonst fremde Qt-Knöpfe und Zahlen)."""
    monkeypatch.delenv(sprache.UMGEBUNG)
    monkeypatch.setattr(sprache, "tabelle", lambda code: {"x.y": "z"} if code in ("de", "fr") else {})
    monkeypatch.setattr(sprache, "windows_sprache", lambda: "en")
    assert sprache.bestimmen({}) == "de"
    assert sprache.bestimmen({"sprache": "zh"}) == "de"
    assert sprache.bestimmen({"sprache": "fr"}) == "fr"
    assert [c for c, _n in sprache.auswahl()] == ["", "de", "fr"]


def test_waehlen_meldet_neustart(monkeypatch):
    monkeypatch.delenv(sprache.UMGEBUNG)
    _alle_verfuegbar(monkeypatch)
    monkeypatch.setattr(sprache, "windows_sprache", lambda: "de")
    extra = {}
    assert sprache.waehlen(extra, "de") is False and extra == {"sprache": "de"}
    assert sprache.waehlen(extra, "en") is True and extra == {"sprache": "en"}
    assert sprache.waehlen(extra, "") is False and extra == {}       # automatisch = Windows = Deutsch
    assert [c for c, _n in sprache.auswahl()] == ["", "de", "en", "fr", "es", "zh"]
    assert sprache.auswahl()[0][1] == "Wie Windows"


def test_windows_sprache_ist_ein_code_oder_none():
    assert sprache.windows_sprache() in (*sprache.SPRACHEN, None)


def test_windows_sprache_alle_varianten():
    """LANGID über die Hauptsprache: auch Varianten wie es-419 oder de-AT, Chinesisch traditionell als zh."""
    haupt = sprache.WINDOWS_HAUPTSPRACHE
    for langid, code in ((0x0407, "de"), (0x0C07, "de"), (0x0409, "en"), (0x0809, "en"), (0x040C, "fr"),
                         (0x0C0C, "fr"), (0x0C0A, "es"), (0x580A, "es"), (0x0804, "zh"), (0x0404, "zh"),
                         (0x0411, None)):
        assert haupt.get(langid & 0x3FF) == code, hex(langid)


def test_sprache_braucht_kein_qt():
    befehl = "import sys, werkzeugkontur.sprache as s; s.tx('allgemein.sprache.automatisch'); " \
             "print('PySide6' in sys.modules)"
    aus = subprocess.run([sys.executable, "-c", befehl], capture_output=True, text=True, cwd=SRC.parent,
                         env={**os.environ, "PYTHONPATH": str(SRC.parent)}, timeout=60)
    assert aus.returncode == 0, aus.stderr
    assert aus.stdout.strip() == "False"


# Vollständigkeit

def _quelle():
    return sprache.tabelle_laden(sprache.QUELLE)


def test_quelle_gueltig():
    quelle = _quelle()
    assert quelle
    for schluessel, wert in quelle.items():
        formen = wert if isinstance(wert, dict) else {"other": wert}
        assert set(formen) <= FORMEN["de"] | {"other"}, schluessel
        for text in formen.values():
            assert isinstance(text, str) and text.strip(), schluessel
            assert not re.search(r"\{[^{}]*[:!][^{}]*\}", text), f"{schluessel}: Platzhalter ohne Formatangabe"
        if isinstance(wert, dict):
            assert set(wert) == FORMEN["de"], schluessel
            assert "n" in sprache.platzhalter(wert["other"]), f"{schluessel}: Mehrzahl braucht {{n}}"


def _schluessel_im_code() -> set[str]:
    """Schlüssel, die der Code wörtlich abruft: tx("…") und bildtext("…") (Hilfe-Karten)."""
    gefunden = set()
    for datei in SRC.glob("*.py"):
        text = datei.read_text(encoding="utf-8")
        gefunden |= set(re.findall(r"\btx\(\s*\"([a-z0-9_.]+)\"", text))
        gefunden |= {"hilfekarten." + s for s in re.findall(r"\bbildtext(?:_schrift)?\(\s*\"([a-z0-9_.]+)\"", text)}
    return gefunden


def test_code_nutzt_nur_vorhandene_schluessel():
    from werkzeugkontur import gui_hilfekarte as hk
    quelle = _quelle()
    fehlen = sorted(s for s in _schluessel_im_code() if s not in quelle)
    assert not fehlen, fehlen
    for s in hk.KARTEN:
        assert f"hilfekarten.{s}.titel" in quelle and f"hilfekarten.{s}.satz" in quelle, s
    # kein Bildtext ohne Verwendung (verwaiste Texte würden sonst mitübersetzt)
    bild = {s for s in quelle if s.startswith("hilfekarten.") and ".bild" in s}
    assert bild <= _schluessel_im_code(), sorted(bild - _schluessel_im_code())


@pytest.mark.parametrize("code", list(sprache.SPRACHEN))
def test_jeder_text_formatierbar(code):
    """Jeder Text jeder Sprache läuft durch str.format, mit allen Platzhaltern belegt (keine verirrten Klammern)."""
    import string
    fehler = []
    for schluessel, wert in sprache.tabelle_laden(code).items():
        for text in (wert.values() if isinstance(wert, dict) else [wert]):
            try:
                string.Formatter().vformat(text, (), {p: "x" for p in sprache.platzhalter(text)})
            except (ValueError, IndexError, KeyError, AttributeError) as f:
                fehler.append((schluessel, text, str(f)))
    assert not fehler, fehler


def test_zahlen_im_hauptfenster_folgen_der_sprache(app, tmp_path, monkeypatch):
    """Fenster und Dialoge rechnen nach `beim_start` im Format der Sprache, auch wenn das Fenster vorher entstand."""
    from PySide6.QtCore import QLocale
    from PySide6.QtWidgets import QDialog, QDoubleSpinBox
    from werkzeugkontur.gui import Hauptfenster
    monkeypatch.setenv(sprache.UMGEBUNG, "en")
    _alle_verfuegbar(monkeypatch)
    fenster = None
    try:
        fenster = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
        assert sprache.aktiv() == "en"
        felder = fenster.findChildren(QDoubleSpinBox)
        assert felder
        for feld in felder:
            assert feld.locale().decimalPoint() == ".", feld.objectName()
        assert "12.50" in felder[0].textFromValue(12.5) or "12.5" in felder[0].textFromValue(12.5)
        dialog = QDialog(fenster)
        assert QDoubleSpinBox(dialog).locale().decimalPoint() == "."
        dialog.deleteLater()
    finally:
        if fenster is not None:
            fenster.close()
            fenster.deleteLater()
        sprache.setzen("de")
        sprache.qt_anwenden()
        assert QLocale().decimalPoint() == ","


@pytest.mark.parametrize("code", ANDERE)
def test_sprache_vollstaendig(code):
    """Jede Sprache: keine fremden Schlüssel, gleiche Platzhalter und ihre Mehrzahlformen (Regeln in
    `werkzeug/sprachabgleich.py`). Seit Block 125 ist ein fehlender oder veralteter Schlüssel kein Fehler mehr: Code-
    Agenten schreiben neue Texte nur deutsch, übersetzt wird das Delta am Blockende; bis dahin kommt der deutsche
    Text. Eine noch leere Sprache (Übersetzung steht aus) ist xfail."""
    ziel = sprache.tabelle_laden(code)
    if not ziel:
        pytest.xfail(f"{code}: noch nicht übersetzt")
    from test_sprachabgleich import sa
    assert sa.FORMEN == FORMEN
    assert [(b.art, b.schluessel, b.grund) for b in sa.abgleichen(code).fehler()] == []


# Bildtexte der Hilfe-Karten

def _fehlende_zeichen(text: str, schrift) -> list[str]:
    """Zeichen ohne Glyphe (auch nach Ausweichschrift): Glyphe 0 zeichnet Kästchen, die eine Breite haben."""
    layout = QTextLayout(text, schrift)
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    fehlt = []
    for lauf in layout.glyphRuns():
        if 0 in lauf.glyphIndexes():
            fehlt.append(lauf.rawFont().familyName())
    return fehlt


def _familien(text: str, schrift) -> list[str]:
    layout = QTextLayout(text, schrift)
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    return [lauf.rawFont().familyName() for lauf in layout.glyphRuns()]


@pytest.mark.parametrize("code", list(sprache.SPRACHEN))
def test_bildtexte_passen(app, code):
    from werkzeugkontur import gui_hilfekarte as hk
    from werkzeugkontur import stil
    if code != sprache.QUELLE and not sprache.tabelle_laden(code):
        pytest.skip(f"{code}: noch nicht übersetzt")
    stil.schriften_laden()
    try:
        sprache.setzen(code)
        sprache.schrift_ausweiche_setzen(code)
        zu_breit, ohne_glyphe = [], []
        for schluessel in sorted(_schluessel_im_code()):
            if not schluessel.startswith("hilfekarten.") or ".bild" not in schluessel:
                continue
            kurz = schluessel.removeprefix("hilfekarten.")
            schrift = hk.bildtext_schrift(kurz)
            text = hk.bildtext(kurz)
            breite = QFontMetricsF(schrift).horizontalAdvance(text)
            if breite > BILD_MAX_PX:
                zu_breit.append((kurz, round(breite), text))
            if _fehlende_zeichen(text, schrift):
                ohne_glyphe.append((kurz, text))
        assert not zu_breit, zu_breit
        assert not ohne_glyphe, ohne_glyphe
    finally:
        sprache.setzen("de")
        sprache.schrift_ausweiche_setzen("de")


def test_ausweichschrift_nur_fuer_chinesisch(app):
    from PySide6.QtGui import QFont
    try:
        sprache.schrift_ausweiche_setzen("zh")
        assert [s.casefold() for s in QFont.substitutes("Inter")][:2] == ["microsoft yahei ui", "microsoft yahei"]
        from werkzeugkontur import gui_hilfekarte as hk
        from werkzeugkontur import stil
        stil.schriften_laden()
        assert _fehlende_zeichen("磁铁孔 · 底部", hk.bildtext_schrift()) == []      # Chinesisch zeichnet echte Glyphen
        assert "Microsoft YaHei UI" in _familien("Ab磁铁孔", hk.bildtext_schrift())   # nicht SimSun oder MS UI Gothic
        assert _fehlende_zeichen("a󰀁", hk.bildtext_schrift()) != []       # die Prüfung erkennt Kästchen
        sprache.schrift_ausweiche_setzen("de")
        assert QFont.substitutes("Inter") == []
    finally:
        sprache.schrift_ausweiche_setzen("de")
