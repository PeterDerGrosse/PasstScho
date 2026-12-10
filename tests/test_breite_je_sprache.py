# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 125: Breitentest je Sprache, automatisch statt Prüfbilder von Hand.

Die Sprache gilt einmal je Prozess, und conftest erzwingt Deutsch. Deshalb läuft `breite_je_sprache.py` je Sprache
in einem eigenen Prozess mit `PASSTSCHO_SPRACHE=<code>`, alle fünf gleichzeitig (zusammen wenige Sekunden). Geprüft
werden Mindestbreite des Hauptfensters, Inspektor-Inhalt aller Seiten bei 380 px, Überdecken und Abschneiden, der
Optionen-Dialog bei 1440 × 900 und die Hilfe-Karten (Einzelheiten im Kopf von `breite_je_sprache.py`). Die Bildtexte
der Hilfe-Karten misst `test_sprache.py::test_bildtexte_passen` je Sprache.

Deutsch läuft als Vergleich mit: Befunde, die es im Deutschen am selben Widget gibt (gleiche Kennung: Seite, Pfad des
Widgets ab einem eindeutigen objectName, Art), sind keine Frage der Übersetzung und gehören zu
`test_fenstergroesse.py`. Offene Befunde einer Sprache stehen mit Messwert in BEKANNT; ist einer erledigt, schlägt
der Test fehl, damit der Eintrag entfernt wird."""

import json
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

from werkzeugkontur import sprache

HIER = Path(__file__).resolve().parent
SRC = HIER.parent / "src"
ANDERE = [c for c in sprache.SPRACHEN if c != sprache.QUELLE]
ZEIT_S = 150                       # je Prozess gemessen 2–4 s; großzügig, weil parallel die volle Suite laufen kann

# Offene Befunde je Sprache: {Kennung wie in breite_je_sprache.py}. Gemessen 27.11.2026.
BEKANNT = {
    # Reiter „Einsatz“, Überstand links und rechts: „izquierda 0,0 mm“ 164 statt 173 px, „derecha 0,0 mm“ 164 statt
    # 166 px. Präfix aus einsatz.eigenschaften.ueberstand_praefix mit befunde.seite.links/rechts; kürzere Wörter
    # (oder ein Präfix ohne Seitenname) im nächsten Übersetzungslauf. Seit Block 140 (Gruppe „Farben“ an Platz 2)
    # war die Gruppe Überstand gruppe4, seit Block 146 (Gruppe „Bauart“ oben) gruppe5
    "es": {"Einsatz › Einsatz: inspektorinhalt/QWidget0/QWidget0/gruppe5/QWidget0/QDoubleSpinBox2 zu schmal",
           "Einsatz › Einsatz: inspektorinhalt/QWidget0/QWidget0/gruppe5/QWidget0/QDoubleSpinBox3 zu schmal",
           # Optionen › Einsatz: Block 146 „Bauart“ und „Magnete“ in zwei Zeilen (in einer Zeile scrollte die Seite
           # bei 700 px waagrecht); auf Spanisch reicht die Höhe dann um eine Zeile nicht. Nach dem Übersetzungs-Delta
           # prüfen, ob kürzere Texte (Standard-Hinweis, Knopf) es lösen
           "Optionen › einsatz: Bildlauf senkrecht"},
}


def _baum_beenden(prozess: subprocess.Popen) -> None:
    """Prozess samt Rechenprozessen beenden (die 3D-Vorschau und der B-Rep-Dienst starten eigene Prozesse)."""
    if prozess.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(prozess.pid)], capture_output=True, timeout=30)
    else:
        prozess.kill()
    prozess.wait(timeout=30)


@pytest.fixture(scope="module")
def ergebnisse(tmp_path_factory):
    ordner = tmp_path_factory.mktemp("breite")
    umgebung = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(SRC),
                "BREITE_HAENGT_S": str(ZEIT_S + 60)}       # eigener Abbruch erst nach unserem (sonst Waisen)
    laeufe = {}
    start = time.monotonic()
    for code in sprache.SPRACHEN:
        aus = ordner / f"{code}.json"
        log = open(ordner / f"{code}.log", "wb")
        # Arbeitsordner vom Test vorgegeben: auch ein abgeschossener Lauf lässt nichts in %TEMP% liegen
        arbeit = ordner / f"{code}_arbeit"
        laeufe[code] = (subprocess.Popen([sys.executable, str(HIER / "breite_je_sprache.py"), code, str(aus),
                                          str(arbeit)],
                                         env={**umgebung, sprache.UMGEBUNG: code}, stdout=log,
                                         stderr=subprocess.STDOUT, cwd=str(ordner)), aus, log, arbeit)
    ergebnis = {}
    try:
        for code, (prozess, aus, log, arbeit) in laeufe.items():
            rest = max(1.0, ZEIT_S - (time.monotonic() - start))
            try:
                prozess.wait(timeout=rest)
            except subprocess.TimeoutExpired:
                pass
            _baum_beenden(prozess)
            log.close()
            text = (ordner / f"{code}.log").read_text(encoding="utf-8", errors="replace")[-3000:]
            if prozess.returncode == 0 and aus.exists():
                ergebnis[code] = json.loads(aus.read_text(encoding="utf-8"))
            else:
                ergebnis[code] = {"abbruch": f"Exit {prozess.returncode}\n{text}"}
    finally:
        for prozess, _aus, log, arbeit in laeufe.values():
            _baum_beenden(prozess)
            log.close()
            shutil.rmtree(arbeit, ignore_errors=True)
    return ergebnis


def _pruefen_lief(ergebnisse, code):
    e = ergebnisse[code]
    assert "abbruch" not in e, e.get("abbruch")
    assert e["sprache"] == code, f"Prozess lief in {e['sprache']}, nicht {code}"
    assert Path(e["modul"]).resolve().is_relative_to(SRC.resolve()), e["modul"]       # Paket aus diesem Ordner
    return e


def neue_und_erledigte(deutsch: list, befunde: list, bekannt: set[str]) -> tuple[dict, set]:
    """Neue Befunde (Kennung: Anzahl über Deutsch und BEKANNT hinaus) und erledigte BEKANNT-Einträge."""
    erlaubt = Counter(k for k, _t in deutsch) + Counter(bekannt)
    ist = Counter(k for k, _t in befunde)
    neu = {k: n - erlaubt[k] for k, n in ist.items() if n > erlaubt[k]}
    return neu, {k for k in bekannt if k not in ist}


@pytest.mark.parametrize("code", ANDERE)
def test_breite_je_sprache(ergebnisse, code):
    """Neue Befunde gegenüber Deutsch und BEKANNT sind Fehler, ebenso ein erledigter BEKANNT-Eintrag."""
    deutsch = _pruefen_lief(ergebnisse, sprache.QUELLE)
    e = _pruefen_lief(ergebnisse, code)
    neu, erledigt = neue_und_erledigte(deutsch["befunde"], e["befunde"], BEKANNT.get(code, set()))
    texte = "\n  ".join(t for _k, t in e["befunde"])
    assert not neu, (f"{code}: neue Befunde {neu}\n  {texte}\nMindestbreite {e['mindestbreite']}, "
                     f"Optionen {e['optionen']}")
    assert not erledigt, f"{code}: erledigt, Eintrag aus BEKANNT entfernen: {sorted(erledigt)}"


def test_deutsch_ohne_befunde(ergebnisse):
    """Deutsch selbst ohne Befund (Block 132 Spur C): Bis dahin waren die Felder in Einsatz › Auswahl Form zu schmal
    (94 statt 113 px) und im Dialog „Als Standard setzen“ überdeckten sich die Werte der Zeile Löcher, in allen
    Sprachen. Weil der Vergleich Befunde erlaubt, die es auch im Deutschen gibt, fiel das je Sprache nicht auf."""
    e = _pruefen_lief(ergebnisse, sprache.QUELLE)
    assert e["befunde"] == [], "\n  ".join(t for _k, t in e["befunde"])


def test_vergleich_deutsch_lief_und_kennungen_sind_genau(ergebnisse):
    """Deutsch lief. Der Vergleich geht über das einzelne Widget: zwei beliebige neue Befunde lassen sich nicht mit
    zwei bekannten verrechnen, und ein erledigter Eintrag fällt auf."""
    e = _pruefen_lief(ergebnisse, sprache.QUELLE)
    assert set(e["mindestbreite"]) == {"Erfassung", "Bibliotheken", "Einsatz", "Schublade"}
    for kennung, _text in e["befunde"]:
        assert not any(z.isdigit() for z in kennung.split(":")[0]) and "'" not in kennung and '"' not in kennung
    a = ["S: x/QDoubleSpinBox2 zu schmal", "t"]
    b = ["S: x/QDoubleSpinBox3 zu schmal", "t"]
    c = ["S: y/QLabel0 abgeschnitten", "t"]
    assert neue_und_erledigte([], [a, c], {a[0], b[0]}) == ({c[0]: 1}, {b[0]})
    assert neue_und_erledigte([c], [a, c], {a[0]}) == ({}, set())


def test_widget_pfad_ohne_texte():
    """Kennung eines Widgets: Klasse und Nummer, bis zu einem eindeutigen objectName; Text (auch mit Apostroph) spielt
    keine Rolle."""
    from PySide6.QtWidgets import QApplication, QLabel, QWidget

    from fensterpruefung import widget_pfad
    QApplication.instance() or QApplication([])
    w = QWidget()
    innen = QWidget(w)
    innen.setObjectName("innen")
    QLabel("l'outil", innen)
    zweites = QLabel("“Zange”", innen)
    gleich = QWidget(w)
    gleich.setObjectName("gruppe")
    noch = QWidget(w)
    noch.setObjectName("gruppe")
    feld = QLabel("x", noch)
    assert widget_pfad(zweites, w) == "innen/QLabel1"
    assert widget_pfad(feld, w) == "gruppe1/QLabel0"          # objectName nicht eindeutig: mit Nummer weiter
    w.deleteLater()
