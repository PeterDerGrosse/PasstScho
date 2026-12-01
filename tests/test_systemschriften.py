# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 105: Systemschriften für die Beschriftung (Lastenheft der Suite S27a)."""

import os
import shutil
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import netzkern as nk
from werkzeugkontur import pipeline
from werkzeugkontur import schrift
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
from werkzeugkontur.gui_schrift import FEHLT, VORGABE_TEXT, SchriftAuswahl

WINDOWS_FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
ARIAL = WINDOWS_FONTS / "arialbd.ttf"


def _cff_datei() -> Path | None:
    """Eine OTF mit CFF-Umrissen, die die Pipeline verarbeiten kann (kubische Kurven)."""
    for p in sorted(WINDOWS_FONTS.glob("*.otf")):
        if schrift.pruefen(p):
            return p
    return None


def _caches_leeren() -> None:
    """Wie ein frischer Prozess: keine Suche gelaufen, keine Hinweise gemerkt."""
    schrift.systemschriften.cache_clear()
    schrift.schriftdatei.cache_clear()
    schrift._HINWEISE.clear()


REGISTRY: list = []


@pytest.fixture
def schriftordner(tmp_path, monkeypatch):
    """Schriftordner mit Arial Fett, einer CFF-Schrift, einer kaputten Datei und einem Symbolfont. Die Registry
    (`REGISTRY`) kennt Arial und die CFF-Schrift; Tests können Einträge entfernen."""
    if not ARIAL.is_file():
        pytest.skip("Arial fehlt")
    ordner = tmp_path / "Fonts"
    ordner.mkdir()
    shutil.copy(ARIAL, ordner / ARIAL.name)
    cff = _cff_datei()
    if cff is not None:
        shutil.copy(cff, ordner / cff.name)
    (ordner / "kaputt.ttf").write_bytes(b"keine Schrift")
    symbol = WINDOWS_FONTS / "webdings.ttf"
    if symbol.is_file():
        shutil.copy(symbol, ordner / symbol.name)
    monkeypatch.setattr(schrift, "schriftordner", lambda: [ordner])
    REGISTRY[:] = [("Arial Bold (TrueType)", ordner / ARIAL.name)]
    if cff is not None:
        REGISTRY.append((f"{schrift.pruefen(cff)} (OpenType)", ordner / cff.name))
    monkeypatch.setattr(schrift, "_registry_dateien", lambda: list(REGISTRY))
    _caches_leeren()
    yield ordner, cff
    REGISTRY.clear()
    _caches_leeren()


def _flaeche(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


# Suchen und Prüfen

def test_pruefen_nimmt_nur_verarbeitbare(schriftordner):
    ordner, cff = schriftordner
    assert schrift.pruefen(ARIAL) == "Arial Bold"
    assert schrift.pruefen(ordner / "kaputt.ttf") is None
    assert schrift.pruefen(WINDOWS_FONTS / "webdings.ttf") is None          # Symbolfont ohne Buchstaben
    assert schrift.pruefen(schrift.SCHRIFT_DATEI) == schrift.SCHRIFT_NAME
    namen = schrift.systemschriften()
    assert "Arial Bold" in namen and namen["Arial Bold"] == ordner / ARIAL.name
    assert all(p.name not in ("kaputt.ttf", "webdings.ttf") for p in namen.values())
    if cff is not None:
        assert schrift.pruefen(ordner / cff.name) in namen
    assert list(namen) == sorted(namen, key=str.casefold)


def test_schriftdatei_und_rueckfall(schriftordner):
    assert schrift.schriftdatei("") == schrift.SCHRIFT_DATEI
    assert schrift.schriftdatei(schrift.SCHRIFT_NAME) == schrift.SCHRIFT_DATEI
    assert schrift.schriftdatei("arial  bold").name == ARIAL.name                # Name ohne Groß- und Kleinschreibung
    assert schrift.schriftdatei("Gibt Es Nicht") is None
    assert schrift.wirksame_schrift("Gibt Es Nicht") == ""
    assert schrift.wirksame_schrift("Arial Bold") == "Arial Bold"
    vorgabe = schrift.setzen("AOB8", 10.0)
    fehlt = schrift.setzen("AOB8", 10.0, "Gibt Es Nicht")
    assert fehlt == vorgabe                                                   # Rückfall auf Atkinson


@pytest.mark.parametrize("art", ["truetype", "cff"])
def test_umrisse_mit_loechern(schriftordner, art):
    ordner, cff = schriftordner
    if art == "cff" and cff is None:
        pytest.skip("keine CFF-Schrift installiert")
    name = "Arial Bold" if art == "truetype" else schrift.pruefen(ordner / cff.name)
    satz = schrift.setzen("OB", 10.0, name)
    assert [sum(k.loch for k in z.konturen) for z in satz.zeichen] == [1, 2]
    assert satz != schrift.setzen("OB", 10.0)
    # Großbuchstabenhöhe gilt auch für die fremde Schrift (Rahmen des H etwa 10 mm)
    h = schrift.setzen("H", 10.0, name)
    ys = np.vstack([k.punkte() for z in h.zeichen for k in z.konturen])[:, 1]
    assert ys.max() - ys.min() == pytest.approx(10.0, abs=0.6)
    assert schrift.zeilenabstand_mm(10.0, name) > 10.0


# Modell, Befund, Körper

def test_text_json_mit_und_ohne_schrift():
    t = em.Text("AB", 1.0, 2.0)
    assert "schriftart" not in t.nach_json()                             # Vorgabe: kein Schlüssel
    assert em.Text.aus_json(t.nach_json()).schriftart == ""              # alte Datei
    t.schriftart = "Arial Bold"
    d = t.nach_json()
    assert d["schriftart"] == "Arial Bold" and em.Text.aus_json(d).schriftart == "Arial Bold"
    assert em.Text.aus_json({**d, "schriftart": 5}).schriftart == ""


def test_fehlende_schrift_gibt_hinweis_und_atkinson(schriftordner):
    bib = {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab")}
    e = Einsatz(breite=1, tiefe=1, groesse_automatisch=False, werkzeuge=[Platzierung("stab", 0.0, 6.0)])
    t, _ = em.text_anlegen(e, bib, (0.0, -12.0), "AB")
    t.schriftart = "Gibt Es Nicht"
    befunde = [b for b in em.pruefen(e, bib) if b.art == "schrift_fehlt"]
    assert len(befunde) == 1 and "„Gibt Es Nicht“" in befunde[0].text and schrift.SCHRIFT_NAME in befunde[0].text
    geladen = Einsatz.aus_json(e.nach_json())
    assert em.beschriftung_suchen(geladen, t.id)[0].schriftart == "Gibt Es Nicht"   # Name bleibt
    t.schriftart = "Arial Bold"
    assert not [b for b in em.pruefen(e, bib) if b.art == "schrift_fehlt"]


def test_koerper_mit_systemschrift(schriftordner):
    bib = {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab")}
    e = Einsatz(breite=1, tiefe=1, groesse_automatisch=False, schrift=em.SCHRIFT_VERTIEFT, schrift_tiefe_mm=0.6,
                werkzeuge=[Platzierung("stab", 0.0, 6.0)])
    t, _ = em.text_anlegen(e, bib, (0.0, -12.0), "OB")
    vorgabe = nk.netzkern_koerper(e, bib, farben=False).teil.volume()
    t.schriftart = "Arial Bold"
    arial = nk.netzkern_koerper(e, bib, farben=False)
    assert arial.teil.status().name == "NoError"
    assert abs(arial.teil.volume() - vorgabe) > 1.0                      # andere Zeichen, anderer Körper


def test_brep_und_export_mit_systemschrift(schriftordner):
    """STEP kommt aus dem B-Rep, DXF und SVG aus `einsatz_export`: beide nehmen die Systemschrift."""
    from werkzeugkontur import einsatz as ez
    from werkzeugkontur import einsatz_export as ex
    from werkzeugkontur import gridfinity as g
    bib = {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab")}
    e = Einsatz(breite=1, tiefe=1, groesse_automatisch=False, schrift=em.SCHRIFT_VERTIEFT, schrift_tiefe_mm=0.6,
                werkzeuge=[Platzierung("stab", 0.0, 6.0)])
    t, _ = em.text_anlegen(e, bib, (0.0, -12.0), "OB")
    unbegrenzt = em.Druckbett("unbegrenzt", float("inf"), float("inf"))

    def messen():
        with g.GEOMETRIE_SPERRE:
            volumen = float(ez.einsatz_koerper(e, bib, unbegrenzt).teil.volume)
        liste, _ = em.taschen(e, bib)
        x = em.beschriftungen_aufloesen(e, liste, em.stufen(e, liste, [], []), [])[0]
        flaeche = sum(abs(_flaeche(k.punkte(0.05))) * (-1 if k.loch else 1) for z in x.zeichen for k in z)
        from werkzeugkontur.geometrie import kontur_abtasten
        konturen = ex.beschriftungskonturen(x)
        punkte = np.vstack([kontur_abtasten(k) for k in konturen])
        return volumen, flaeche, (len(konturen), round(float(np.ptp(punkte[:, 0])), 2))

    v0, f0, k0 = messen()
    t.schriftart = "Arial Bold"
    v1, f1, k1 = messen()
    assert abs(v1 - v0) > 1.0 and abs(f1 - f0) > 1.0
    assert k0[0] == k1[0] == 5                                           # O: 2 Umrisse, B: 3 Umrisse
    assert abs(k1[1] - k0[1]) > 0.2                                     # DXF/SVG: andere Breite


def test_fehlt_pruefen_ohne_volle_suche(schriftordner):
    """Block 102b: „fehlt die Schrift?“ fragt nur Registry und Hinweis, die volle Suche läuft nur für die Liste."""
    ordner, _ = schriftordner
    bib = {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=5.0, kennung="stab")}
    e = Einsatz(breite=1, tiefe=1, groesse_automatisch=False, werkzeuge=[Platzierung("stab", 0.0, 6.0)])
    t, _ = em.text_anlegen(e, bib, (0.0, -12.0), "AB")
    t.schriftart = "Gibt Es Nicht"
    assert [b for b in em.pruefen(e, bib) if b.art == "schrift_fehlt"]
    assert schrift.setzen("AB", 10.0, "Gibt Es Nicht") == schrift.setzen("AB", 10.0)
    assert not schrift.suche_gelaufen()                                  # kein Scan für die fehlende Schrift
    t.schriftart = "Arial Bold"                                          # über die Registry
    assert not [b for b in em.pruefen(e, bib) if b.art == "schrift_fehlt"]
    assert schrift.datei_hinweis("Arial Bold") == ""                     # Registry kennt sie: kein Pfad nötig
    assert not schrift.suche_gelaufen()


def test_schrift_nur_ueber_suche_mit_hinweis(schriftordner):
    """Eine Schrift, die nur die Suche findet: ohne Suche fehlt sie; gewählt nach der Suche speichert der Text ihren
    Pfad, und ein frischer Prozess findet sie darüber ohne Suche."""
    ordner, _ = schriftordner
    REGISTRY.clear()                                                     # Arial nicht in der Registry
    assert schrift.schriftdatei("Arial Bold") is None and not schrift.suche_gelaufen()
    assert "Arial Bold" in schrift.systemschriften()                     # Liste aufgeklappt
    assert schrift.schriftdatei("Arial Bold") is None                    # gleiche Antwort wie im Rechenprozess
    hinweis = schrift.datei_hinweis("Arial Bold")                        # gewählt: Pfad aus der Suche
    assert hinweis == str(ordner / ARIAL.name)
    assert schrift.schriftdatei("Arial Bold") == ordner / ARIAL.name
    t = em.Text("OB", 0.0, 0.0, schriftart="Arial Bold", schriftdatei=hinweis)
    d = t.nach_json()
    assert d["schriftdatei"] == hinweis
    arial = t.teile()
    _caches_leeren()                                                     # frischer Prozess (Rechenprozess, B-Rep)
    geladen = em.Text.aus_json(d)
    assert geladen.schriftdatei == hinweis
    assert geladen.teile() == arial                                      # über den Hinweis, nicht über Atkinson
    assert not schrift.suche_gelaufen()
    # ohne Hinweis fehlt sie wieder
    _caches_leeren()
    ohne = em.Text.aus_json({k: v for k, v in d.items() if k != "schriftdatei"})
    assert ohne.teile() == schrift.setzen("OB", ohne.hoehe_mm)
    # falscher Hinweis (andere Schrift unter dem Pfad): fehlt
    _caches_leeren()
    falsch = em.Text.aus_json({**d, "schriftdatei": str(schrift.SCHRIFT_DATEI)})
    assert falsch.teile() == schrift.setzen("OB", falsch.hoehe_mm)


def test_text_json_schriftdatei_nur_mit_schrift():
    t = em.Text("AB", 1.0, 2.0, schriftart="X", schriftdatei="C:/Fonts/x.ttf")
    assert em.Text.aus_json(t.nach_json()).schriftdatei == "C:/Fonts/x.ttf"
    assert "schriftdatei" not in em.Text("AB", 1.0, 2.0, schriftdatei="C:/Fonts/x.ttf").nach_json()
    assert em.Text.aus_json({"x_mm": 0, "y_mm": 0, "schriftdatei": "C:/x.ttf"}).schriftdatei == ""
    assert em.Text.aus_json({"x_mm": 0, "y_mm": 0, "schriftart": "X", "schriftdatei": 5}).schriftdatei == ""


# Oberfläche

@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_schriftauswahl(app, schriftordner):
    w = SchriftAuswahl()
    assert w.count() == 1 and w.itemText(0) == VORGABE_TEXT and w.wert() == ""
    gemeldet = []
    w.gewaehlt.connect(gemeldet.append)
    w.wert_setzen("Gibt Es Nicht")
    assert w.currentText() == "Gibt Es Nicht" + FEHLT and w.wert() == "Gibt Es Nicht" and gemeldet == []
    w.wert_setzen("Arial Bold")
    assert w.currentText() == "Arial Bold"
    w.liste_fuellen()
    assert w.gefuellt and w.wert() == "Arial Bold"
    texte = [w.itemText(i) for i in range(w.count())]
    assert texte.count("Arial Bold") == 1 and texte[0] == VORGABE_TEXT
    w.activated.emit(0)
    assert gemeldet == [""]


def test_schrift_im_designer(app, tmp_path, monkeypatch, schriftordner):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz"))
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    try:
        f.hauptordner_setzen(tmp_path)
        f.bereich_setzen(BEREICH_EINSATZ)
        a = f.einsatz_ansicht
        a.rueckfrage = lambda *_: True
        a.hinzufuegen("klotz")
        id = a.text_anlegen((0.0, 0.0), "OB")
        assert a.text_gewaehlt == id
        w = a.auswahl_text_schrift
        assert w.isEnabled() and w.wert() == ""
        breite_vorher = a.text_items[id].rahmen_lokal.width()
        w.wert_setzen("Arial Bold")
        w.gewaehlt.emit("Arial Bold")                                     # wie eine Wahl in der Liste
        assert em.beschriftung_suchen(a.einsatz, id)[0].schriftart == "Arial Bold"
        assert a.text_items[id].rahmen_lokal.width() != pytest.approx(breite_vorher, abs=0.01)
        daten = a.einsatz.nach_json()
        texte = daten.get("beschriftungen", []) + [b for p in daten["werkzeuge"] for b in p.get("beschriftungen", [])]
        assert [b.get("schriftart") for b in texte] == ["Arial Bold"]             # Name im JSON
        a.rueckgaengig()
        assert em.beschriftung_suchen(a.einsatz, id)[0].schriftart == ""
        assert a.auswahl_text_schrift.wert() == ""
        a.wiederholen()
        w.gewaehlt.emit(schrift.SCHRIFT_NAME)                             # Atkinson ist die Vorgabe: leer
        assert em.beschriftung_suchen(a.einsatz, id)[0].schriftart == ""
        assert [b.get("schriftdatei") for b in texte] == [None]                   # Registry kennt Arial
        # nur über die Suche gefunden (Block 102b): Pfad als Hinweis im JSON
        REGISTRY.clear()
        _caches_leeren()
        w.liste_fuellen()
        w.gewaehlt.emit("Arial Bold")
        b = em.beschriftung_suchen(a.einsatz, id)[0]
        assert b.schriftart == "Arial Bold" and Path(b.schriftdatei).name == ARIAL.name
        w.gewaehlt.emit(schrift.SCHRIFT_NAME)
        assert em.beschriftung_suchen(a.einsatz, id)[0].schriftdatei == ""
    finally:
        f.close()
