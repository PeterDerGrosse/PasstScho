# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 58: Data-Matrix-Code mit Katalogdaten und Prüfung der Druckbarkeit (Lastenheft der Suite S27d bis S27f)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from werkzeugkontur import datamatrix as dm
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Eintrag, Katalogdaten
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

WERA = Katalogdaten("Wera", "05073660001", "Schraubendreher Kraftform Plus", "PH 2")

# Referenzen aus libdmtx (ASCII-Modus), Zeilen von oben, 1 = dunkel
REFERENZ_123456 = [
    "1010101010", "1100101101", "1100000100", "1100011101", "1100001000",
    "1000001111", "1110110000", "1111011001", "1001110100", "1111111111",
]
REFERENZ_WERA = [
    "1010101010101010", "1010111001100111", "1100000101110100", "1110001100010001",
    "1110011000001100", "1000000001011011", "1011111011000010", "1011001000110001",
    "1010001011100110", "1100101000111001", "1111001010011100", "1110100011001101",
    "1111111011001100", "1001001100110101", "1100111001110010", "1111111111111111",
]


def _rechteck(laenge=60.0, breite=30.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib(katalog=WERA, name="Stab") -> dict:
    return {"stab": Eintrag(name, _rechteck(), hoehe_mm=6.0, kennung="stab", katalog=katalog)}


def _einsatz(**kw) -> Einsatz:
    """Bin 2 × 2 (84 mm) mit einem Stab 60 × 30 mm; Tasche 62 × 32 mm von y = −6 bis 26."""
    kw.setdefault("offset_mm", 1.0)                 # Maße unten mit Offset 1 mm und Tasche 6 mm (alter Standard)
    return Einsatz(breite=2, tiefe=2, groesse_automatisch=False, werkzeuge=[Platzierung("stab", 0.0, 10.0)], **kw)


def _zeilen(m) -> list[str]:
    return ["".join(str(v) for v in z) for z in m]


def _dunkle_flaeche(x: em.BeschriftungImBin) -> float:
    summe = 0.0
    for z in x.satz.zeichen:
        (k,) = z.konturen
        (a, b), (c, d) = k.segmente[0][1], k.segmente[1][2]
        summe += abs(c - a) * abs(d - b)
    return summe


# Kodierung (S27f)

def test_reed_solomon_nach_dem_beispiel_der_norm():
    assert dm.codewoerter("123456") == [142, 164, 186]
    assert dm.reed_solomon([142, 164, 186], 5) == [114, 25, 5, 88, 102]


def test_codewoerter_ascii_ziffernpaare_upper_shift_und_eci():
    assert dm.codewoerter("A1") == [66, 50]                          # einzelne Ziffer: Wert + 1
    assert dm.codewoerter("07") == [137]
    assert dm.codewoerter("ü") == [dm.ECI, 27, 235, 0xC3 - 127, 235, 0xBC - 127]   # UTF-8 mit ECI 26
    assert dm.codewoerter(b"\xfc") == [235, 0xFC - 127]               # Bytes ohne ECI
    assert dm.auffuellen([66], 3) == [66, 129, 70]                   # 253-Zustands-Verfahren


def test_matrizen_wie_libdmtx():
    assert _zeilen(dm.matrix("123456")) == REFERENZ_123456
    assert _zeilen(dm.matrix("Wera\n05073660001")) == REFERENZ_WERA


def test_symbol_waechst_mit_dem_inhalt():
    groessen = [dm.groesse("x" * n) for n in (1, 5, 20, 40, 100, 400, 1500)]
    assert groessen == sorted(groessen) and groessen[0] == 10 and groessen[-1] == 144
    assert dm.groesse("Wera\n05073660001") == 16
    with pytest.raises(dm.ZuLang):
        dm.matrix("x" * 1600)


def _bild(m, px=6, rand=3):
    from PIL import Image
    n = len(m)
    bild = Image.new("L", ((n + 2 * rand) * px,) * 2, 255)
    for r, zeile in enumerate(m):
        for c, v in enumerate(zeile):
            if v:
                bild.paste(0, ((c + rand) * px, (r + rand) * px, (c + rand + 1) * px, (r + rand + 1) * px))
    return bild


@pytest.mark.parametrize("inhalt", ["", "A", "Wera\n05073660001", "Knipex\n87 01 250\nCobra 250 mm",
                                    "x" * 200, "0123456789" * 80])
def test_decoder_liest_den_code(inhalt):
    pylibdmtx = pytest.importorskip("pylibdmtx.pylibdmtx")
    m = dm.matrix(inhalt)
    gelesen = pylibdmtx.decode(_bild(m, 3 if len(m) > 60 else 6), max_count=1)
    assert gelesen and gelesen[0].data == inhalt.encode()


def test_decoder_liest_utf8_mit_eci():
    pylibdmtx = pytest.importorskip("pylibdmtx.pylibdmtx")
    gelesen = pylibdmtx.decode(_bild(dm.matrix("Würth\n0614 176 712")), max_count=1)
    # libdmtx wertet ECI nicht aus und gibt die Nummer als Byte 26 aus; danach folgt das UTF-8 unverändert
    assert gelesen[0].data == b"\x1a" + "Würth\n0614 176 712".encode()


# Inhalt und Druckbarkeit (S27d, S27e)

def test_inhalt_je_feld_eine_zeile_in_fester_reihenfolge():
    eintrag = _bib()["stab"]
    assert em.code_inhalt(["artikelnummer", "hersteller"], eintrag) == ("Wera\n05073660001", ())
    alle = em.code_inhalt(em.CODE_FELDER, eintrag)[0].split("\n")
    assert alle == ["Wera", "05073660001", "Schraubendreher Kraftform Plus", "PH 2", "Stab"]
    ohne = Eintrag("Zange", _rechteck(), katalog=Katalogdaten("Knipex", "", "Zange\nlang", ""))
    assert em.code_inhalt(em.CODE_FELDER, ohne) == ("Knipex\nZange lang\nZange", ("artikelnummer", "groesse"))
    assert em.code_inhalt(em.CODE_FELDER_STANDARD, None) == ("", ("hersteller", "artikelnummer"))


def test_modulgroesse_und_auswege():
    eintrag = _bib()["stab"]
    s = em.code_stand(em.DataMatrix(), eintrag)
    assert s.status == "16 × 16 Module · 0,94 mm" and s.zu_klein
    assert s.meldung.endswith("Code auf 16 mm vergrößern oder ‚Artikelnummer‘ weglassen")
    assert "Modul 0,94 mm, mindestens 1,0 mm" in s.meldung
    assert not em.code_stand(em.DataMatrix(kante_mm=16.0), eintrag).zu_klein
    assert not em.code_stand(em.DataMatrix(), eintrag, mindestmodul_mm=0.9).zu_klein
    lang = em.code_stand(em.DataMatrix(("hersteller", "artikelnummer", "bezeichnung"), kante_mm=20.0), eintrag)
    assert lang.status.startswith("26 × 26") and lang.zu_klein
    assert lang.meldung.endswith("Code auf 26 mm vergrößern oder ‚Bezeichnung‘ weglassen")
    einzeln = em.code_stand(em.DataMatrix(("bezeichnung",), kante_mm=10.0), eintrag)
    assert einzeln.zu_klein and einzeln.weglassen is None and einzeln.meldung.endswith("vergrößern")


def test_fehlendes_feld_gelb_und_benannt():
    e = _einsatz()
    bib = _bib(Katalogdaten("Wera", "", "", ""))
    c, _p = em.code_anlegen(e, bib, (0.0, 10.0))
    s = em.code_stand(c, bib["stab"])
    assert s.fehlend == ("artikelnummer",) and s.fehlt_text == "Artikelnummer fehlt"
    befunde = [b for b in em.pruefen(e, bib) if b.beschriftung_id == c.id]
    assert [b.art for b in befunde] == ["code_feld"] and "Artikelnummer fehlt" in befunde[0].text
    c.felder = ("hersteller", "artikelnummer", "groesse")
    assert em.code_stand(c, bib["stab"]).fehlt_text == "Artikelnummer und Größe fehlen"
    frei = em.DataMatrix(x_mm=0.0, y_mm=-30.0)
    e.beschriftungen.append(frei)
    assert any(b.art == "code_feld" and "kein Werkzeug" in b.text for b in em.pruefen(e, bib))


def test_code_nur_am_werkzeug():
    e = _einsatz()
    with pytest.raises(ValueError, match="Tasche"):
        em.code_anlegen(e, _bib(), (0.0, -35.0))
    assert not e.beschriftungen and not e.werkzeuge[0].beschriftungen
    c, p = em.code_anlegen(e, _bib(), (0.0, -24.0))                  # Rand 9,6 mm neben der Tasche: verankert
    assert p is e.werkzeuge[0] and p.beschriftungen == [c] and c.felder == em.CODE_FELDER_STANDARD


def test_json_hin_und_zurueck_und_standard():
    e = _einsatz()
    c, p = em.code_anlegen(e, _bib(), (0.0, 10.0), felder=("name", "hersteller"), kante_mm=18.0)
    d = e.nach_json()
    b = d["werkzeuge"][0]["beschriftungen"][0]
    assert b["art"] == "datamatrix" and b["felder"] == ["hersteller", "name"] and b["kante_mm"] == 18.0
    assert Einsatz.aus_json(d) == e
    assert em.beschriftung_aus_json({"art": "datamatrix", "x_mm": 1, "y_mm": 2, "felder": ["unbekannt"]}).felder == ()
    assert em.beschriftung_aus_json({"art": "datamatrix", "x_mm": 1, "y_mm": 2}).felder == em.CODE_FELDER_STANDARD
    standard = em.standard_aus_platzierung(p)
    neu = Platzierung("stab")
    assert em.standard_anwenden(neu, standard) == 1
    k = neu.beschriftungen[0]
    assert isinstance(k, em.DataMatrix) and k.id != c.id and (k.felder, k.kante_mm) == (c.felder, 18.0)


def test_inhalt_folgt_dem_werkzeug():
    e = _einsatz()
    em.code_anlegen(e, _bib(), (0.0, 10.0))
    vorher = em.beschriftungen(e, _bib())[0]
    nachher = em.beschriftungen(e, _bib(Katalogdaten("Wera", "05073660001999999", "", "")))[0]
    assert vorher.satz != nachher.satz
    assert em.code_stand(nachher.objekt, nachher.eintrag).inhalt == "Wera\n05073660001999999"


# Lage, Ruhezone, Kollision (S27e)

def test_rahmen_mit_ruhezone():
    e = _einsatz()
    em.code_anlegen(e, _bib(), (0.0, 10.0), kante_mm=15.0)
    x = em.beschriftungen(e, _bib())[0]
    halb = 7.5 + 15.0 / 16
    assert x.satz.rahmen == pytest.approx((-halb, -halb, halb, halb))
    dunkel = sum(sum(z) for z in dm.matrix("Wera\n05073660001"))
    assert _dunkle_flaeche(x) == pytest.approx(dunkel * (15.0 / 16) ** 2, rel=0.05)


def test_ganzer_code_ueber_einer_kante_bleibt_ganz():
    e = _einsatz()
    bib = _bib()
    innen, _ = em.code_anlegen(e, bib, (0.0, 10.0))                  # im Taschenboden
    oben, _ = em.code_anlegen(e, bib, (0.0, -24.0))                  # auf der Oberfläche
    kante, _ = em.code_anlegen(e, bib, (-20.0, -9.0))                # Ruhezone reicht in die Tasche
    x = {b.id: b for b in em.beschriftungen(e, bib)}
    assert x[innen.id].ebene_mm == pytest.approx(6.0) and not x[innen.id].ueber_kante
    assert x[oben.id].oberflaeche and not x[oben.id].ueber_kante
    k = x[kante.id]
    assert k.oberflaeche and k.kante and k.ueber_kante and k.weg == 0 and all(k.auf_ebene)
    texte = [b.text for b in em.pruefen(e, bib) if b.beschriftung_id == kante.id]
    assert any("samt Ruhezone über einer Kante" in t and "ganz auf der Ebene" in t for t in texte)


def test_nur_die_ruhezone_ueber_der_kante_zaehlt():
    e = _einsatz()
    bib = _bib()
    # Tasche bis y = −6, die Fase reicht 0,5 mm weiter. Module enden 7,5 mm über der Mitte, die Ruhezone 8,44 mm.
    em.code_anlegen(e, bib, (0.0, -14.8))                            # Module bis −7,3, Ruhezone bis −6,36: in der Fase
    assert em.beschriftungen(e, bib)[0].kante
    e.werkzeuge[0].beschriftungen.clear()
    em.code_anlegen(e, bib, (0.0, -15.5))                            # Ruhezone bis −7,06: frei
    assert not em.beschriftungen(e, bib)[0].kante


def test_beschriftung_in_der_ruhezone():
    e = _einsatz()
    bib = _bib()
    c, _ = em.code_anlegen(e, bib, (0.0, -24.0))
    assert not any(b.art == "code_ruhe" for b in em.pruefen(e, bib, mindestmodul_mm=0.6))
    e.beschriftungen.append(em.Text("Fach", 15.0, -24.0, hoehe_mm=5.0))   # ragt in die Ruhezone
    befunde = [b for b in em.pruefen(e, bib, mindestmodul_mm=0.6) if b.art == "code_ruhe"]
    assert len(befunde) == 1 and befunde[0].beschriftung_id == c.id and "Ruhezone" in befunde[0].text


def test_groesse_automatisch_rechnet_die_ruhezone_mit():
    e = Einsatz(werkzeuge=[Platzierung("stab")])
    bib = _bib()
    n_ohne = em.groesse_vorschlagen(e, bib)[:2]
    em.code_anlegen(e, bib, (0.0, -24.0))
    n, m, _dx, _dy = em.groesse_vorschlagen(e, bib)
    assert n_ohne == (2, 1) and (n, m) == (2, 2)


# Körper (S27d)

@pytest.fixture(scope="module")
def koerper():
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    roh = einsatz_koerper(_einsatz(), bib)
    e = _einsatz()
    em.code_anlegen(e, bib, (0.0, -24.0))                            # Oberfläche
    em.code_anlegen(e, bib, (0.0, 10.0))                             # Taschenboden
    einfarbig = einsatz_koerper(e, bib)
    e.schrift, e.boden_farbig = em.SCHRIFT_ZWEIFARBIG, True
    beide = einsatz_koerper(e, bib, farben=None)
    boden = einsatz_koerper(_einsatz(boden_farbig=True), bib, farben=True)
    flaeche = _dunkle_flaeche(em.beschriftungen(e, bib)[0])
    return {"roh": roh, "einfarbig": einfarbig, "beide": beide, "boden": boden, "flaeche": flaeche}


def test_module_vertieft(koerper):
    k = koerper["einfarbig"]
    assert k.teil.is_valid and not k.warnungen
    weg = koerper["roh"].teil.volume - k.teil.volume
    assert weg == pytest.approx(2 * koerper["flaeche"] * em.SCHRIFT_TIEFE_MM, rel=0.02)


def test_zweifarbig_oben_gefuellt_im_farbigen_boden_ausgespart(koerper):
    k, a = koerper["beide"], koerper["flaeche"]
    assert k.farbe is not None and k.farbe.is_valid and k.grund.is_valid and not k.warnungen
    schicht = koerper["boden"].farbe.volume
    assert k.farbe.volume == pytest.approx(schicht - a * em.FARBSCHICHT_MM + a * em.SCHRIFT_TIEFE_MM, rel=0.02)
    assert k.grund.volume + k.farbe.volume == pytest.approx(koerper["roh"].teil.volume, rel=1e-5)


def test_dxf_mit_modulen(tmp_path):
    from werkzeugkontur import einsatz_export as ex
    e = _einsatz()
    em.code_anlegen(e, _bib(), (0.0, 10.0))
    layer = {l.name: l for l in ex.export_inhalt(e, _bib()).weitere}
    assert len(layer[ex.LAYER_BESCHRIFTUNG].konturen) == len(em.beschriftungen(e, _bib())[0].zeichen)


# Optionen (S73)

def test_mindestmodul_in_den_optionen(tmp_path):
    from werkzeugkontur import optionen as op
    extra = {"hauptordner": str(tmp_path)}
    o, _ = op.laden(extra, tmp_path)
    assert o.mindestmodul_mm == 1.0
    op.schreiben(type(o)(o.hauptordner).mit_mindestmodul(0.8), extra)
    assert extra["mindestmodul_mm"] == 0.8 and op.laden(extra, tmp_path)[0].mindestmodul_mm == 0.8
    assert op.mindestmodul(5) == 2.0 and op.mindestmodul(0.1) == 0.6 and op.mindestmodul("x") == 1.0


# Einsatz-Designer (S27d, S27e)

@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    from werkzeugkontur.bibliothek import Bibliothek
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 30), "Messzeug", hoehe_mm=10.0, kennung="stab", katalog=WERA))
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.einsatz_ansicht.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    f.show()
    yield f
    f.close()


def _vorbereiten(a, app) -> str:
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 3)
    a.eigenschaft_setzen("tiefe", 2)
    pid = a.hinzufuegen("stab")
    app.processEvents()
    return pid


def _klick(v, punkt):
    from PySide6.QtCore import QEvent, Qt
    from test_beschriftung import _maus
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, Qt.NoButton)


def test_code_setzen_mit_taste_d_und_rueckgaengig(fenster, app):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest
    from werkzeugkontur.gui_einsatz import CodeItem
    a = fenster.einsatz_ansicht
    pid = _vorbereiten(a, app)
    v = a.draufsicht
    QTest.keyClick(v, Qt.Key_T)
    QTest.keyClick(v, Qt.Key_D)                                      # wechselt vom Text zum Code
    assert v.code_modus and a.knopf_code.isChecked() and not a.knopf_text.isChecked()
    _klick(v, v.mapFromScene(QPointF(20.0, 0.0)))                    # in der Tasche
    assert not v.text_modus and not a.knopf_code.isChecked()
    p = a.einsatz.platzierung(pid)
    (c,) = p.beschriftungen
    assert isinstance(c, em.DataMatrix) and a.text_gewaehlt == c.id and c.kante_auto and c.kante_mm == 16.0
    a.text_setzen(c.id, "kante_mm", 15.0)                            # von Hand zu klein: Automatik aus, Befund rot
    assert not a.einsatz.platzierung(pid).beschriftungen[0].kante_auto
    item = a.text_items[c.id]
    assert isinstance(item, CodeItem) and item.parentItem() is a.items[pid] and item.rot and not item.gelb
    assert a.code_panel.isVisibleTo(a) and not a.text_panel.isVisibleTo(a)
    assert a.label_code_status.text() == "16 × 16 Module · 0,94 mm"
    assert "Code auf 16 mm vergrößern oder ‚Artikelnummer‘ weglassen" in a.label_code_info.text()
    assert "16 × 16 Module" in a.letzte_meldung
    assert [f for f, k in a.code_kaestchen.items() if k.isChecked()] == ["hersteller", "artikelnummer"]
    assert a.rueckgaengig().name == "Größe des Codes"
    assert a.rueckgaengig().name == "Code" and not a.einsatz.platzierung(pid).beschriftungen
    QTest.keyClick(v, Qt.Key_D)
    _klick(v, v.mapFromScene(QPointF(0.0, -38.0)))                   # weit weg von der Tasche
    assert not a.einsatz.platzierung(pid).beschriftungen and "Tasche" in a.letzte_meldung


def test_code_eigenschaften_griff_und_entfernen(fenster, app):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest
    from test_beschriftung import _ziehen
    a = fenster.einsatz_ansicht
    pid = _vorbereiten(a, app)
    id = a.code_anlegen((20.0, 0.0))
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    a.code_kaestchen["bezeichnung"].setChecked(True)
    assert c.felder == ("hersteller", "artikelnummer", "bezeichnung")
    assert a.label_code_status.text().startswith("26 × 26")
    assert a.rueckgaengig().name == "Inhalt des Codes" and a.einsatz.platzierung(pid).beschriftungen[0].felder == \
        em.CODE_FELDER_STANDARD
    a.feld_code_kante.setValue(16.0)
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_mm == 16.0 and a.label_code_status.text() == "16 × 16 Module · 1,00 mm"
    assert not a.text_items[id].rot
    app.processEvents()
    v = a.draufsicht
    ecke = v.text_griff_punkt("groesse")
    mitte = v.text_griff_punkt("mitte")
    assert ecke is not None
    _ziehen(v, ecke, ecke + (ecke - mitte) * 0.5)                    # größer ziehen
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_mm > 16.0 and c.kante_mm == round(c.kante_mm) and a.verlauf._zurueck[-1].name == "Größe des Codes"
    QTest.keyClick(v, Qt.Key_Delete)
    assert not a.einsatz.platzierung(pid).beschriftungen and a.letzte_meldung.startswith("Code entfernt")


def test_live_aus_der_bibliothek_und_gelber_rahmen(fenster, app):
    a = fenster.einsatz_ansicht
    _vorbereiten(a, app)
    id = a.code_anlegen((20.0, 0.0))
    a.feld_code_kante.setValue(20.0)
    assert not a.text_items[id].gelb
    eintrag = a.bib.eintrag("stab")
    eintrag.katalog = Katalogdaten("Wera", "", "", "")
    a.bib.speichern(eintrag)                                         # meldet sich über die gemeinsame Bibliothek
    app.processEvents()
    item = a.text_items[id]
    assert item.gelb and not item.rot and "Artikelnummer fehlt" in a.label_code_info.text()
    assert a.label_code_status.text().startswith("12 × 12")


def test_mindestmodul_aus_den_optionen_und_export_warnt(fenster, app, tmp_path):
    from dataclasses import replace
    a = fenster.einsatz_ansicht
    _vorbereiten(a, app)
    id = a.code_anlegen((20.0, 0.0))
    a.text_setzen(id, "kante_mm", 15.0)
    assert a.text_items[id].rot
    assert fenster.optionen_anwenden(fenster.optionen.mit_mindestmodul(0.9))
    assert a.mindestmodul_mm == 0.9 and not a.text_items[id].rot
    assert fenster.optionen_anwenden(fenster.optionen.mit_mindestmodul(1.0))
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append(text) or False
    assert a.exportieren() == []
    assert "Code an „Stab“ ist zu klein" in fragen[0] and "Trotzdem exportieren?" in fragen[0]


def test_optionen_dialog_mit_mindestmodul(app, tmp_path):
    from werkzeugkontur.gui_optionen import DruckerDialog, OptionenDialog
    from werkzeugkontur.optionen import Optionen
    d = OptionenDialog(Optionen(tmp_path))
    gefragt = []

    def abfrage(drucker, andere):
        dialog = DruckerDialog(drucker, andere, d)
        gefragt.append(dialog)
        assert dialog.feld_mindestmodul.value() == 1.0
        assert (dialog.feld_mindestmodul.minimum(), dialog.feld_mindestmodul.maximum()) == (0.6, 2.0)
        dialog.feld_mindestmodul.setValue(1.4)
        return dialog.ergebnis()
    d.drucker_abfrage = abfrage
    assert d.drucker_bearbeiten(0) and gefragt
    assert d.ergebnis().mindestmodul_mm == 1.4


# Kante automatisch (Block 94)

def test_kante_automatisch_folgt_dem_inhalt():
    e = _einsatz()
    bib = _bib()
    c, _ = em.code_anlegen(e, bib, (0.0, 10.0))
    assert c.kante_auto and c.kante_mm == 16.0 and c.nach_json()["kante_auto"] is True   # 16 Module · Modul 1,0 mm
    c.felder = ("hersteller", "artikelnummer", "bezeichnung")
    assert em.codes_kante_anpassen(e, bib) and c.kante_mm == 26.0
    c.felder = ("hersteller",)
    assert em.codes_kante_anpassen(e, bib) and c.kante_mm == 12.0
    assert not em.codes_kante_anpassen(e, bib)
    assert em.code_stand(c, bib["stab"]).zu_klein is False
    # Mindestmodul wechselt
    assert em.codes_kante_anpassen(e, bib, 0.6) and c.kante_mm == 8.0                     # 12 Module · 0,6 mm = 7,2
    c.felder = ("hersteller", "artikelnummer", "bezeichnung", "groesse")
    assert em.codes_kante_anpassen(e, bib, 2.0) and c.kante_mm == em.CODE_KANTE_MAX_MM    # über 60 mm: Grenze bleibt
    # von Hand: nichts mehr automatisch
    c.kante_auto, c.kante_mm = False, 20.0
    assert not em.codes_kante_anpassen(e, bib, 0.6) and c.kante_mm == 20.0


def test_kante_automatisch_json_alte_datei_behaelt_kante():
    alt = em.DataMatrix.aus_json({"x_mm": 0.0, "y_mm": 0.0, "kante_mm": 15.0})
    assert not alt.kante_auto and alt.kante_mm == 15.0 and "kante_auto" not in alt.nach_json()
    neu = em.DataMatrix.aus_json({"x_mm": 0.0, "y_mm": 0.0, "kante_mm": 16.0, "kante_auto": True})
    assert neu.kante_auto and em.DataMatrix.aus_json(neu.nach_json()).kante_auto
    e = _einsatz()
    bib = _bib()
    e.platzierung(next(iter(e.werkzeuge)).id).beschriftungen.append(alt)
    em.codes_kante_anpassen(e, bib)
    assert alt.kante_mm == 15.0


def test_kante_automatisch_gui_hand_schaltet_aus_kaestchen_rechnet_neu(fenster, app):
    a = fenster.einsatz_ansicht
    pid = _vorbereiten(a, app)
    id = a.code_anlegen((20.0, 0.0))
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_auto and c.kante_mm == 16.0 and a.kaestchen_code_auto.isChecked()
    assert a.feld_code_kante.value() == 16.0
    a.code_kaestchen["bezeichnung"].setChecked(True)                 # längerer Inhalt: größere Kante, ein Schritt
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_mm == 26.0 and c.kante_auto and a.verlauf._zurueck[-1].name == "Inhalt des Codes"
    assert a.feld_code_kante.value() == 26.0
    a.feld_code_kante.setValue(30.0)                                 # von Hand
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_mm == 30.0 and not c.kante_auto and not a.kaestchen_code_auto.isChecked()
    a.kaestchen_code_auto.setChecked(True)                           # sofort neu berechnen
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_auto and c.kante_mm == 26.0
    assert a.verlauf._zurueck[-1].name == "Größe des Codes automatisch"
    a.mindestmodul_setzen(0.6)                                       # Einstellung: Kante folgt
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_auto and c.kante_mm == 16.0                       # 26 Module · 0,6 mm = 15,6
    a.rueckgaengig()                                                 # zurück zum Stand von Hand
    c = a.einsatz.platzierung(pid).beschriftungen[0]
    assert c.kante_mm == 30.0 and not c.kante_auto and not a.kaestchen_code_auto.isChecked()
