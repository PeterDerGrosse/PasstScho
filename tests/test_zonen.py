# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 45: Schnittlinien und Zonen (Lastenheft der Suite S36, S37a, S38, S39)."""

import json
import time

import numpy as np
import pytest

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import zonen as zg
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung, Schnittlinie, Zone
from werkzeugkontur.geometrie import Kontur, Segment

RECHTECK = np.array([[0, 0], [100, 0], [100, 20], [0, 20]], float)


def _flaechen(teile) -> list[float]:
    return sorted(round(abs(zg.flaeche(t)), 3) for t in teile)


# Zerlegung (zonen.py)

def test_eine_linie_zwei_teile_zwei_linien_drei():
    assert _flaechen(zg.zerlegen(RECHTECK, [[(30, -5), (30, 25)]])) == [600, 1400]
    teile = zg.zerlegen(RECHTECK, [[(30, -5), (30, 25)], [(60, -5), (70, 25)]])
    assert _flaechen(teile) == [600, 700, 700]
    assert sum(abs(zg.flaeche(t)) for t in teile) == pytest.approx(2000)


def test_ungueltige_linie_ohne_wirkung():
    for linie in ([(50, 5), (50, 30)],                       # beginnt in der Tasche
                  [(50, -5), (50, 10)],                      # endet in der Tasche
                  [(-5, -5), (-5, 30)],                      # daneben
                  [(0, -5), (0, 25)],                        # läuft nur am Rand entlang
                  [(50, -5)]):                               # ein Punkt
        assert not zg.gueltig(RECHTECK, linie), linie
        assert _flaechen(zg.zerlegen(RECHTECK, [linie])) == [2000]
    assert _flaechen(zg.zerlegen(RECHTECK, [[(50, 5), (50, 30)], [(30, -5), (30, 25)]])) == [600, 1400]


def test_linienzug_kreuzende_linien_und_ecken():
    # zweimal hinein und hinaus: zwei Sehnen, drei Teile
    zick = [(10, -5), (20, 10), (30, -5), (40, 10), (50, 25)]
    assert len(zg.zerlegen(RECHTECK, [zick])) == 3
    # zwei sich kreuzende Linien: vier Teile
    teile = zg.zerlegen(RECHTECK, [[(-5, -5), (105, 25)], [(-5, 25), (105, -5)]])
    assert len(teile) == 4 and sum(abs(zg.flaeche(t)) for t in teile) == pytest.approx(2000)
    # Linie genau durch zwei Ecken: Diagonale, zwei Dreiecke
    assert _flaechen(zg.zerlegen(RECHTECK, [[(-10, -2), (110, 22)]])) == [1000, 1000]
    # Linie berührt eine Ecke nur von außen: ohne Wirkung
    assert not zg.gueltig(RECHTECK, [(-10, 10), (10, -10)])


def test_dichte_kontur_schnell():
    w = np.linspace(0, 2 * np.pi, 3000, endpoint=False)
    ellipse = np.column_stack([50 * np.cos(w), 30 * np.sin(w)])
    start = time.perf_counter()
    teile = zg.zerlegen(ellipse, [[(-10, -40), (-10, 40)], [(20, -40), (25, 40)], [(-60, 0), (60, 5)]])
    assert time.perf_counter() - start < 0.5
    assert len(teile) == 6 and sum(abs(zg.flaeche(t)) for t in teile) == pytest.approx(abs(zg.flaeche(ellipse)))


def test_teil_an_und_innerster_punkt():
    teile = zg.zerlegen(RECHTECK, [[(30, -5), (30, 25)]])
    links = zg.teil_an(teile, (10, 10))
    assert links is not None and zg.teil_an(teile, (50, 10)) not in (None, links)
    assert zg.teil_an(teile, (30, 10)) is None and zg.teil_an(teile, (50, 30)) is None   # auf der Linie, außerhalb
    x, y = zg.innerster_punkt(teile[links])
    assert 9 <= x <= 21 and y == pytest.approx(10, abs=0.3)          # Inkreis Radius 10 im Quadrat 30 × 20


# Datenmodell

def _rechteck(laenge=100.0, breite=20.0, x0=10.0, y0=10.0) -> Kontur:
    p = [(x0, y0), (x0 + laenge, y0), (x0 + laenge, y0 + breite), (x0, y0 + breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib() -> dict:
    """Stab 100 × 20, Rahmen um (60, 20), Höhe 11: Tasche 11 mm, 1 mm Offset (fest gesetzt; Standard seit 10.12.2026:
    Tasche = Werkzeughöhe, Offset 0,5 mm)."""
    return {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=11.0, kennung="stab")}


def _einsatz(**kw) -> tuple[Einsatz, Platzierung]:
    p = Platzierung("stab", **kw)
    return Einsatz(breite=4, tiefe=2, groesse_automatisch=False, offset_mm=1.0, werkzeuge=[p]), p


def _zone(e, id) -> em.ZoneImBin:
    return next(z for z in em.zonen(e, _bib()) if z.id == id)


def test_json_hin_und_zurueck_und_alte_dateien(tmp_path):
    e, p = _einsatz(drehung_grad=30.0, gespiegelt=True)
    p.linien = [Schnittlinie([(40, 0), (40, 40)]), Schnittlinie([(80, 0), (75, 20), (80, 40)])]
    p.zonen = [Zone(20, 20, tiefe_mm=3.0), Zone(100, 20, erhoehend=True, tiefe_mm=2.5)]
    pfad = em.speichern(e, tmp_path / "zonen.json")
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    assert daten["format"] == em.FORMAT == 1
    assert daten["werkzeuge"][0]["zonen"][1]["wirkung"] == "erhoehend"
    assert daten["werkzeuge"][0]["schnittlinien"][1]["punkte"] == [[80, 0], [75, 20], [80, 40]]
    assert em.laden(pfad) == e
    del daten["werkzeuge"][0]["zonen"], daten["werkzeuge"][0]["schnittlinien"]       # Datei aus Block 44
    alt = Einsatz.aus_json(daten)
    assert alt.werkzeuge[0].linien == [] and alt.werkzeuge[0].zonen == []
    kopie = p.kopie()
    assert [l.punkte for l in kopie.linien] == [l.punkte for l in p.linien]
    assert {l.id for l in kopie.linien}.isdisjoint(l.id for l in p.linien)
    assert {z.id for z in kopie.zonen}.isdisjoint(z.id for z in p.zonen)
    with pytest.raises(ValueError, match="zwei Punkten"):
        Schnittlinie.aus_json({"punkte": [[1, 2]]})


def test_linie_anlegen_haengt_am_werkzeug():
    e, p = _einsatz(x_mm=5.0, drehung_grad=90.0)
    l, an = em.linie_anlegen(e, _bib(), [(-20, 0), (30, 0)])          # quer über den gedrehten Stab
    assert an is p and p.linien == [l]
    assert l.punkte == [pytest.approx((60, 45)), pytest.approx((60, -5))]   # im Rahmen: x = 60, y = 45 … −5
    t = em.taschen(e, _bib())[0][0]
    assert em.zerlegung(t).gueltig[l.id] and len(em.teile_im_bin(t)) == 2
    assert em.linie_anlegen(e, _bib(), [(100, 100), (120, 100)]) is None            # über keinem Werkzeug
    falsch, _ = em.linie_anlegen(e, _bib(), [(5, 0), (30, 0)])                      # beginnt in der Tasche
    assert em.zerlegung(em.taschen(e, _bib())[0][0]).gueltig[falsch.id]   # läuft für die Rechnung bis zur Kante
    assert falsch.punkte == [pytest.approx((60, 20)), pytest.approx((60, -5))]   # gespeichert wie gesetzt (96b)
    em.linie_punkte_setzen(e, _bib(), falsch.id, [(100, 100), (120, 100)])  # weit weg: bleibt, ohne Wirkung
    assert not em.zerlegung(em.taschen(e, _bib())[0][0]).gueltig[falsch.id]
    befunde = [b for b in em.pruefen(e, _bib()) if b.art == "linie"]
    assert len(befunde) == 1 and befunde[0].linie_id == falsch.id and "ohne Wirkung" in befunde[0].text
    em.linie_punkte_setzen(e, _bib(), falsch.id, [(5, 60), (5, -60)])     # der Länge nach
    assert em.zerlegung(em.taschen(e, _bib())[0][0]).gueltig[falsch.id]
    assert em.linie_entfernen(e, falsch.id) and not em.linie_entfernen(e, falsch.id)


def test_zone_anlegen_bezugspunkt_und_auswahl():
    e, p = _einsatz()
    assert em.zone_anlegen(e, _bib(), p.id, (-30, 0)) is None                       # ohne Linie kein Teil
    em.linie_anlegen(e, _bib(), [(-20, -20), (-20, 20)])                             # im Rahmen x = 40
    zone, neu = em.zone_anlegen(e, _bib(), p.id, (-45, 5))
    assert neu and zone.tiefe_mm == 0 and not zone.erhoehend and p.zonen == [zone]
    assert 9 < zone.x_mm < 40 and zone.y_mm == pytest.approx(20, abs=0.3)          # innerster Punkt im Rahmen
    assert em.zone_anlegen(e, _bib(), p.id, (-30, -8)) == (zone, False)             # derselbe Teil
    zwei, neu = em.zone_anlegen(e, _bib(), p.id, (10, 0))
    assert neu and zwei is not zone and len(p.zonen) == 2
    assert em.zone_anlegen(e, _bib(), p.id, (-20, 0)) is None                       # auf der Linie
    z = _zone(e, zone.id)
    assert z.grund is None and z.relativ_mm == 0 and z.tiefe_mm == 11
    x0, y0 = z.umriss.min(axis=0)
    x1, y1 = z.umriss.max(axis=0)
    assert (x0, y0, x1, y1) == pytest.approx((-51, -11, -20, 11), abs=0.1)


def test_bezugspunkt_folgt_dem_teil_und_konflikte():
    e, p = _einsatz()
    l, _ = em.linie_anlegen(e, _bib(), [(-20, -20), (-20, 20)])
    a, _ = em.zone_anlegen(e, _bib(), p.id, (-40, 0))                              # links, Bezug bei x ≈ 25
    b, _ = em.zone_anlegen(e, _bib(), p.id, (10, 0))
    em.zone_setzen(e, a.id, "tiefe_mm", 3.0)                                        # a rückt ans Ende
    assert [z.id for z in p.zonen] == [b.id, a.id]
    # Linie nach links über den Bezugspunkt von a: a liegt jetzt im rechten Teil, zusammen mit b; a gewinnt
    em.linie_punkte_setzen(e, _bib(), l.id, [(-45, -20), (-45, 20)])
    za, zb = _zone(e, a.id), _zone(e, b.id)
    assert za.grund is None and zb.grund == "verdeckt"
    assert za.umriss.min(axis=0)[0] == pytest.approx(-45, abs=0.01)
    assert not [x for x in em.pruefen(e, _bib()) if x.art == "zone"]               # b hat Stufe 0: kein Befund
    em.zone_setzen(e, b.id, "tiefe_mm", 1.0)                                        # jetzt gewinnt b
    assert _zone(e, b.id).grund is None and _zone(e, a.id).grund == "verdeckt"
    befund = next(x for x in em.pruefen(e, _bib()) if x.art == "zone")
    assert befund.zone_id == a.id and "später geänderte" in befund.text
    # ohne gültige Linie wirkt keine Zone
    em.linie_entfernen(e, l.id)
    assert {_zone(e, a.id).grund, _zone(e, b.id).grund} == {"keine_linie"}
    # Bezugspunkt außerhalb der Tasche
    em.linie_anlegen(e, _bib(), [(-20, -20), (-20, 20)])
    p.zonen.append(Zone(60, 60, tiefe_mm=2.0))
    assert _zone(e, p.zonen[-1].id).grund == "ausserhalb"
    assert em.zone_entfernen(e, p.zonen[-1].id) and len(p.zonen) == 2


@pytest.mark.parametrize("drehung, gespiegelt", [(0.0, False), (90.0, False), (37.0, True)])
def test_zonen_wandern_mit_dem_werkzeug(drehung, gespiegelt):
    e, p = _einsatz(x_mm=3.0, y_mm=-4.0, drehung_grad=drehung, gespiegelt=gespiegelt)
    p.linien = [Schnittlinie([(40, 0), (40, 40)])]
    p.zonen = [Zone(20, 20, tiefe_mm=2.0)]
    t = em.taschen(e, _bib())[0][0]
    z = em.zonen(e, _bib())[0]
    erwartet = t.nach_bin(em.zerlegung(t).teile[zg.teil_an(em.zerlegung(t).teile, (20, 20))])
    assert np.allclose(z.umriss, erwartet)
    assert z.punkt == pytest.approx(tuple(t.nach_bin(np.array([20.0, 20.0]))))
    # das linke Ende des Stabs (Rahmen x = 9) liegt in der Zone, das rechte nicht
    links, rechts = t.nach_bin(np.array([[10.0, 20.0], [100.0, 20.0]]))
    tiefe = em.boden_tiefe(np.array([links, rechts]), [t], em.stufen(e, [t]))
    assert list(tiefe) == pytest.approx([13, 11])


def test_zonen_ueberstehen_offset_und_werkzeughoehe():
    e, p = _einsatz()
    em.linie_anlegen(e, _bib(), [(-20, -20), (-20, 20)])
    zone, _ = em.zone_anlegen(e, _bib(), p.id, (-40, 0))
    em.zone_setzen(e, zone.id, "tiefe_mm", 4.0)
    p.offset_mm = 3.0
    z = _zone(e, zone.id)
    assert z.grund is None and z.umriss.min(axis=0)[0] == pytest.approx(-53, abs=0.1)
    p.tiefe_mm = 20.0                                                # Stufe wandert mit der Taschentiefe
    assert _zone(e, zone.id).tiefe_mm == 24 and em.hoehe_fuer_taschen(e, em.taschen(e, _bib())[0]) == 5


def test_rangfolge_form_vor_zone_und_sockel():
    e, p = _einsatz()
    em.linie_anlegen(e, _bib(), [(-20, -20), (-20, 20)])
    tief, _ = em.zone_anlegen(e, _bib(), p.id, (-40, 0))
    sockel, _ = em.zone_anlegen(e, _bib(), p.id, (20, 0))
    em.zone_setzen(e, tief.id, "tiefe_mm", 5.0)
    em.zone_setzen(e, sockel.id, "erhoehend", True)
    em.zone_setzen(e, sockel.id, "tiefe_mm", 4.0)
    em.form_anlegen(e, _bib(), em.FORM_KREIS, (-35, 0), 6, tiefe_mm=2.0)           # flacher als die Zone: gilt
    em.form_anlegen(e, _bib(), em.FORM_KREIS, (30, 0), 6, tiefe_mm=1.0)            # bohrt durch den Sockel
    liste = em.taschen(e, _bib())[0]
    punkte = np.array([[-45, 0], [-35, 0], [0, 0], [30, 0], [-20.5, 0], [-19.5, 0], [0, 15]])
    assert list(em.boden_tiefe(punkte, liste, em.stufen(e, liste))) == pytest.approx([16, 13, 7, 12, 16, 7, 0])
    assert [s.rang for s in em.stufen(e, liste)] == [em.RANG_FORM, em.RANG_FORM, em.RANG_ZONE, em.RANG_ZONE]
    # Griffmulden bleiben auf der Tiefe der Grundtasche
    em.mulde_anlegen(e, _bib(), (-40, -20), (-40, 20))
    assert em.mulden(e, _bib())[0].tiefe_mm == 11


def test_begrenzung_und_bin_hoehe():
    e, p = _einsatz()
    em.linie_anlegen(e, _bib(), [(-20, -20), (-20, 20)])
    zone, _ = em.zone_anlegen(e, _bib(), p.id, (-40, 0))
    liste = em.taschen(e, _bib())[0]
    assert em.hoehe_fuer_taschen(e, liste) == 3
    em.zone_setzen(e, zone.id, "tiefe_mm", 14.0)                                    # 25 mm → Höhe 5
    assert em.hoehe_fuer_taschen(e, liste) == 5 and not _zone(e, zone.id).begrenzt
    e.hoehe = 3                                                                     # 14,25 mm Platz
    z = _zone(e, zone.id)
    assert z.begrenzt and z.tiefe_mm == pytest.approx(14.25) and z.tiefe_gewuenscht_mm == 25
    befund = next(b for b in em.pruefen(e, _bib()) if b.art == "zone")
    assert "zu tief" in befund.text and befund.zone_id == zone.id
    em.zone_setzen(e, zone.id, "erhoehend", True)                                   # Sockel 14 über 11 mm Tasche
    z = _zone(e, zone.id)
    assert z.begrenzt and z.tiefe_mm == 0 and "Oberkante" in next(
        b for b in em.pruefen(e, _bib()) if b.art == "zone").text
    # Zonen ändern die Größe nicht
    e.groesse_automatisch = True
    vorher = em.groesse_vorschlagen(e, _bib())
    p.zonen.clear()
    assert em.groesse_vorschlagen(e, _bib()) == vorher


def test_zone_mit_stufe_null_ohne_stufe_im_koerper():
    e, p = _einsatz()
    em.linie_anlegen(e, _bib(), [(-20, -20), (-20, 20)])
    em.zone_anlegen(e, _bib(), p.id, (-40, 0))
    assert em.stufen(e, em.taschen(e, _bib())[0]) == []
    assert not [b for b in em.pruefen(e, _bib()) if b.art in ("zone", "linie")]


def test_dichte_kontur_zerlegung_schnell():
    w = np.linspace(0, 2 * np.pi, 3000, endpoint=False)
    r = 1 + 0.25 * np.cos(3 * w)
    q = np.column_stack([95 * r * np.cos(w), 50 * r * np.sin(w)])
    kontur = Kontur([Segment(tuple(q[i]), tuple(q[(i + 1) % len(q)])) for i in range(len(q))])
    bib = {"dicht": Eintrag("Dicht", kontur, hoehe_mm=12.0, kennung="dicht")}
    e = Einsatz(werkzeuge=[Platzierung("dicht")])
    start = time.perf_counter()
    em.linie_anlegen(e, bib, [(40, -80), (45, 80)])
    em.linie_anlegen(e, bib, [(-40, -80), (-30, 0), (-40, 80)])
    zone, _ = em.zone_anlegen(e, bib, e.werkzeuge[0].id, (80, 0))
    em.zone_setzen(e, zone.id, "tiefe_mm", 3.0)
    em.pruefen(e, bib)
    assert time.perf_counter() - start < 2.0
    assert len(em.teile_im_bin(em.taschen(e, bib)[0][0])) == 3
    start = time.perf_counter()
    for grad in range(0, 90, 10):                                    # Drehen rechnet die Zerlegung nicht neu
        e.werkzeuge[0].drehung_grad = grad
        em.zonen(e, bib)
    assert time.perf_counter() - start < 1.0
    assert em.zonen(e, bib)[0].tiefe_mm == 15                       # Werkzeughöhe 12 + 3


# Block 101a: Befunde aus dem Review

def test_engstelle_unter_einem_millimeter_ende_gefangen_auf_der_fernen_kante():
    """Linie von außen über eine 0,8 mm schmale Stelle, Ende auf der fernen Kante: der Eintritt liegt näher als
    ENDE_NAHE_MM am Ende, ist aber kein Austritt; das Ende bleibt, die Linie teilt."""
    streifen = np.array([[0, 0], [20, 0], [20, 0.8], [0, 0.8]], float)
    for linie in ([(10, -5), (10, 0.8)], [(8, -3), (10, 0.8)]):
        r = zg.linie_rechnen(streifen, linie)
        assert zg.gueltig(streifen, r), linie
        assert len(zg.zerlegen(streifen, [r])) == 2
        assert min(np.hypot(*(r - linie[-1]).T)) < 0.05


def _l_tasche():
    """L-förmiges Werkzeug (60 × 50, Schenkel 20 breit), Tasche mit 1 mm Offset (fest gesetzt), im Bin mittig."""
    p = [(0, 0), (60, 0), (60, 20), (20, 20), (20, 50), (0, 50)]
    bib = {"l": Eintrag("L", Kontur([Segment(p[i], p[(i + 1) % 6], 0.0) for i in range(6)]), hoehe_mm=10.0,
                        kennung="l")}
    return Einsatz(breite=4, tiefe=3, groesse_automatisch=False, offset_mm=1.0, werkzeuge=[Platzierung("l")]), bib


def _gross(t):
    return em.offset_umriss(em.kontur_abtasten(t.eintrag.aussen), max(t.rest_offset_mm, 0.0) + em.ZONE_ZUGABE_MM)


@pytest.mark.parametrize("a, b", [((30, -4), (-30, 26)), ((30, -26), (-9, 25)), ((31, -5), (-9, 25))])
def test_l_tasche_koerper_gleich_viele_teile_wie_anzeige(a, b):
    """Linie von Fangpunkt zu Fangpunkt, ein Ende berührt die Tasche nur von außen: im Band zur größeren Tasche des
    Körpers entsteht kein Splitter; die Teile des Körpers decken die größere Tasche ganz ab."""
    e, bib = _l_tasche()
    f = em.linien_fangpunkte(em.taschen(e, bib)[0])
    assert min(np.hypot(*(np.asarray(f) - a).T)) < 0.01 and min(np.hypot(*(np.asarray(f) - b).T)) < 0.01
    l, _ = em.linie_anlegen(e, bib, [a, b])
    t = em.taschen(e, bib)[0][0]
    z = em.zerlegung(t)
    assert z.gueltig[l.id] and len(z.teile) == 2
    assert len(z.teile_koerper) == 2
    assert sum(abs(zg.flaeche(k)) for k in z.teile_koerper) == pytest.approx(abs(zg.flaeche(_gross(t))), abs=1e-3)
    for teil in z.teile:                         # jeder Teil der Anzeige liegt in einem Teil des Körpers
        assert zg.teil_an(z.teile_koerper, zg.innerster_punkt(teil)) is not None


def test_alte_linien_mit_enden_aussen_koerper_wie_bisher():
    e, bib = _l_tasche()
    t = em.taschen(e, bib)[0][0]
    umriss, gross = em.zerlegung(t).umriss, _gross(t)
    for linie in ([(-40, -15), (40, -15)], [(-20, -40), (-20, 40)], [(40, -40), (-40, 40)]):
        linie = t.nach_werkzeug(np.array(linie, float))
        assert np.array_equal(zg.linie_koerper(umriss, gross, linie), zg.linie_rechnen(gross, linie))
