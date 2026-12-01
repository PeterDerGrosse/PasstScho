# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 66: Einsatz als PDF im Maßstab 1:1 mit Prüflinealen auf A4-Seiten (Suite S34)."""

import os
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatz_export as ex
from werkzeugkontur import einsatz_pdf as ep
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Griffmulde, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

from test_einsatz_gui import ansicht, app, fenster, ordner  # noqa: F401


def _rechteck(laenge, breite) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib():
    return {"stab": Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0, kennung="stab"),
            "klotz": Eintrag("Klotz", _rechteck(20, 20), hoehe_mm=5.0, kennung="klotz")}


def _klein() -> Einsatz:
    return Einsatz(breite=3, tiefe=1, werkzeuge=[Platzierung("stab", 0.0, 0.0)])


def _gross() -> Einsatz:
    """7 × 8 Einheiten (293,5 × 335,5 mm), Klotz rechts oben, Stab mit Griffmulde."""
    return Einsatz(breite=7, tiefe=8, groesse_automatisch=False,
                   werkzeuge=[Platzierung("stab", -60.0, -100.0, mulden=[Griffmulde(50, -5, 50, 25)]),
                              Platzierung("klotz", 120.0, 140.0)])


def _seiten_im_pdf(pfad) -> int:
    daten = pfad.read_bytes()
    assert daten.startswith(b"%PDF")
    return int(re.findall(rb"/Count\s+(\d+)", daten)[0])


def test_kleiner_einsatz_eine_seite_hochkant():
    p = ep.plan(_klein(), _bib())
    assert (p.spalten, p.reihen, p.hochkant) == (1, 1, True) and [s.name for s in p.seiten] == ["A1"]
    assert p.titel == "Einsatz 3 × 1 × 3" and p.schnitte_x == [] and p.schnitte_y == []
    assert p.passkreuze(p.seiten[0]) == [] and p.nachbarn(p.seiten[0]) == []
    # Inhalt ist der Bin mit Rand; mittig auf der Seite
    x0, y0, x1, y1 = p.rahmen
    assert (x1 - x0, y1 - y0) == pytest.approx((125.5 + 6, 41.5 + 6))
    s = p.seiten[0]
    assert (s.fenster[0] + s.fenster[2]) / 2 == pytest.approx(0) and (s.fenster[1] + s.fenster[3]) / 2 == pytest.approx(0)


def test_prueflineale_100_mm_auf_jeder_seite_ausserhalb_der_zeichnung():
    p = ep.plan(_gross(), _bib())
    waagerecht, senkrecht = p.lineale()
    assert waagerecht.a[1] == waagerecht.b[1] and waagerecht.b[0] - waagerecht.a[0] == pytest.approx(ep.LINEAL_MM)
    assert senkrecht.a[0] == senkrecht.b[0] and senkrecht.a[1] - senkrecht.b[1] == pytest.approx(ep.LINEAL_MM)
    fx, fy, fb, fh = p.flaeche
    assert waagerecht.a[1] > fy + fh and senkrecht.a[0] < fx                 # außerhalb der Zeichenfläche
    breite, hoehe = p.seite_mm
    for x, y in (waagerecht.a, waagerecht.b, senkrecht.a, senkrecht.b):
        assert ep.RAND_MM <= x <= breite - ep.RAND_MM and ep.RAND_MM <= y <= hoehe - ep.RAND_MM
    striche = p.lineal_striche()
    assert len(striche) == 2 * 101                                           # 0 bis 100 mm je Lineal
    lang = [s for s in striche if max(abs(s.b[0] - s.a[0]), abs(s.b[1] - s.a[1])) == pytest.approx(3.5)]
    assert len(lang) == 2 * 11


def test_grosser_einsatz_auf_vier_seiten_mit_passkreuzen():
    p = ep.plan(_gross(), _bib())
    assert (p.spalten, p.reihen, p.hochkant) == (2, 2, True)
    assert [s.name for s in p.seiten] == ["A1", "A2", "B1", "B2"]
    a1, a2, b1, b2 = p.seiten
    assert p.nachbarn(a1) == ["rechts A2", "unten B1"] and p.nachbarn(b2) == ["links B1", "oben A2"]
    # Nachbarn überlappen um 10 mm, die Schnittlinie liegt in der Mitte des Streifens
    assert a1.fenster[2] - a2.fenster[0] == pytest.approx(ep.UEBERLAPPUNG_MM)
    assert b1.fenster[3] - a1.fenster[1] == pytest.approx(ep.UEBERLAPPUNG_MM)
    assert p.schnitte_x == [pytest.approx(a2.fenster[0] + ep.UEBERLAPPUNG_MM / 2)]
    # alle Seiten zusammen decken den Inhalt
    assert min(s.fenster[0] for s in p.seiten) <= p.rahmen[0] and max(s.fenster[2] for s in p.seiten) >= p.rahmen[2]
    assert min(s.fenster[1] for s in p.seiten) <= p.rahmen[1] and max(s.fenster[3] for s in p.seiten) >= p.rahmen[3]
    # das Kreuz in der Mitte steht auf allen vier Seiten, die übrigen je auf zwei
    mitte = (p.schnitte_x[0], p.schnitte_y[0])
    assert all(mitte in p.passkreuze(s) for s in p.seiten)
    alle = [k for s in p.seiten for k in p.passkreuze(s)]
    assert all(alle.count(k) >= 2 for k in alle)


def test_quer_wenn_es_weniger_seiten_gibt():
    breit = Einsatz(breite=6, tiefe=3, groesse_automatisch=False)       # 251,5 × 125,5 mm
    p = ep.plan(breit, _bib())
    assert (p.hochkant, p.spalten, p.reihen, len(p.seiten)) == (False, 1, 1, 1)
    assert ep.aufteilen(p.rahmen, ep.A4_MM) == (2, 1)                    # hochkant wären es zwei


def test_y_nach_unten_ohne_spiegeln():
    p = ep.plan(_klein(), _bib())
    s = p.seiten[0]
    rechts_oben, links_unten = p.nach_seite(s, [(50.0, 10.0), (-50.0, -10.0)])
    assert rechts_oben[0] > links_unten[0] and rechts_oben[1] < links_unten[1]
    assert rechts_oben[0] - links_unten[0] == pytest.approx(100.0)          # 1:1


def test_layer_mit_mulden_und_formen():
    e = _gross()
    em.form_anlegen(e, _bib(), em.FORM_SECHSKANT, (100, -100), 6.55)
    p = ep.plan(e, _bib())
    namen = [n for n, *_ in p.layer]
    assert namen[-1] == ex.LAYER_TASCHE_MULDEN and ex.LAYER_TASCHE not in namen
    assert {ex.LAYER_MULDEN, ex.LAYER_FORMEN, ex.LAYER_BIN, ex.LAYER_WERKZEUG} <= set(namen)
    schnitt = dict((n, z) for n, _f, _s, z in p.layer)[ex.LAYER_TASCHE_MULDEN]
    farbe = dict((n, f) for n, f, _s, _z in p.layer)[ex.LAYER_TASCHE_MULDEN]
    assert farbe == "#000000"
    # Stab mit Mulde quer darüber: die Schnittkontur ragt über die Tasche (22 mm) hinaus
    hoehen = sorted(float(np.ptp(z[:, 1])) for z in schnitt)
    assert hoehen[-1] > 40


def test_pdf_seitenzahl_und_a4(app, tmp_path):
    p = ep.plan(_gross(), _bib())
    pfad = tmp_path / "Einsatz.pdf"
    assert ep.pdf_schreiben(p, pfad) == 4 and _seiten_im_pdf(pfad) == 4
    box = [float(v) for v in re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)", pfad.read_bytes())[0]]
    assert box == pytest.approx([595, 842], abs=1)                       # A4 hochkant in Punkten
    klein = tmp_path / "klein.pdf"
    assert ep.pdf_schreiben(ep.plan(_klein(), _bib()), klein) == 1 and _seiten_im_pdf(klein) == 1


def test_pdf_aus_dem_designer(ansicht, tmp_path, export_wahl):
    """Block 116: PDF 1:1 ist ein Format im Export-Dialog; der Rechtsklick „PDF 1:1 …“ öffnet ihn mit PDF als
    Anfangswahl. Die Endung „_1zu1.pdf“ hängt der Dialog an den Basisnamen."""
    a = ansicht
    a.hinzufuegen("stab")
    aufrufe = []
    export_wahl(tmp_path / "Stab", aufrufe=aufrufe)
    ziel = a.pdf_exportieren()
    assert ziel == tmp_path / "Stab_1zu1.pdf" and _seiten_im_pdf(ziel) == 1
    assert aufrufe[0]["formate_start"] == {"pdf"} and aufrufe[0]["ziel"].parent == a.einsatzordner()
    assert "PDF 1:1 geschrieben: Stab_1zu1.pdf, 1 Seite A4 hochkant" in a.letzte_meldung
    export_wahl(None)                                                 # Abbrechen
    assert a.pdf_exportieren() is None
    direkt = a.pdf_exportieren(tmp_path / "direkt.pdf")              # mit Ziel ohne Dialog
    assert direkt == tmp_path / "direkt.pdf" and _seiten_im_pdf(direkt) == 1


def test_pdf_chinesisch_als_umriss_ohne_eingebettete_schrift(app, tmp_path, monkeypatch):
    """Block 123: Die PDF-Texte sind Umrisse. Fehlt der mitgelieferten Schrift ein Zeichen (Chinesisch), kommt die
    Zeile als Umriss aus Inter/Segoe UI mit der Ausweichschrift Microsoft YaHei, statt Fragezeichen zu setzen. Ins
    PDF wird keine Schrift eingebettet."""
    from PySide6.QtGui import QFont, QTextLayout
    from werkzeugkontur import sprache
    monkeypatch.setitem(sprache._tabellen, "zh", {"pdf.kopf": "{titel} · 第 {seite} 页（{nummer}/{anzahl}）",
                                                  "pdf.pruef_zeile1": "按 1:1 比例打印"})
    sprache.setzen("zh")
    sprache.schrift_ausweiche_setzen("zh")
    try:
        assert ep._setzbar(("Seite A1",)) and not ep._setzbar(("第 A1 页",))
        weg = ep._pfad_systemschrift(("按 1:1 比例打印",), 2.0, "links", 10.0, 20.0)
        rahmen = weg.boundingRect()
        assert weg.elementCount() > 100 and 1.5 < rahmen.height() < 5.0 and rahmen.left() >= 9.5
        schrift = QFont()
        schrift.setFamilies(["Inter", "Segoe UI"])
        layout = QTextLayout("按比例打印", schrift)
        layout.beginLayout()
        layout.createLine()
        layout.endLayout()
        laeufe = layout.glyphRuns()
        assert all(0 not in l.glyphIndexes() for l in laeufe)                  # keine Kästchen
        assert any("YaHei" in l.rawFont().familyName() for l in laeufe)
        pfad = tmp_path / "zh.pdf"
        assert ep.pdf_schreiben(ep.plan(_klein(), _bib()), pfad) == 1
        daten = pfad.read_bytes()
        assert not any(m in daten for m in (b"/FontFile", b"/BaseFont", b"/Type /Font"))   # leeres /Font << >> steht immer da
    finally:
        sprache.setzen("de")
        sprache.schrift_ausweiche_setzen("de")
