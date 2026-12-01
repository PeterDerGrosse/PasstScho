# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 128 (S96): Raster und Ausrichten im Einsatz, reine Rechnung (`rastung.py`)."""

import math

import pytest

from werkzeugkontur import rastung as ra
from werkzeugkontur.rastung import Bezuege, Einstellungen

NUR_RASTER = Einstellungen(raster=True, groesse="5", fluchten=False, mittellinien=False, abstaende=False)
NUR_FLUCHT = Einstellungen(raster=False, fluchten=True, mittellinien=False, abstaende=False)
NUR_MITTE = Einstellungen(raster=False, fluchten=False, mittellinien=True, abstaende=False)
NUR_ABSTAND = Einstellungen(raster=False, fluchten=False, mittellinien=False, abstaende=True)
ALLE = Einstellungen()
BIN = (-63.0, -42.0, 63.0, 42.0)


def _bez(*rechtecke, mitte=(0.0, 0.0)):
    return Bezuege(list(rechtecke), BIN, mitte)


def test_standard_und_speichern():
    e = Einstellungen()
    assert (e.raster, e.groesse, e.fluchten, e.mittellinien, e.abstaende) == (True, "5", True, True, True)
    assert e.schritt_mm == 5.0 and not e.frei and Einstellungen.aus().frei
    assert [ra.GROESSEN[k] for k in ("1", "2", "2.5", "5", "10")] == [1, 2, 2.5, 5, 10]
    assert ra.GROESSEN["42/2"] == 21 and ra.GROESSEN["42/3"] == 14 and ra.GROESSEN["42/4"] == 10.5
    assert ra.GROESSEN["42/6"] == 7
    neu = Einstellungen(raster=False, groesse="42/4", fluchten=True, mittellinien=False, abstaende=True)
    assert Einstellungen.aus_dict(neu.nach_dict()) == neu
    # Unlesbares fällt auf die Vorgabe zurück, Lesbares bleibt
    assert Einstellungen.aus_dict({"raster": "ja", "groesse": "7", "fluchten": False}) == Einstellungen(fluchten=False)
    assert Einstellungen.aus_dict(None, neu) == neu


def test_raster_mitte_auf_rasterpunkt():
    b = _bez()
    erg = ra.rasten((1.0, 2.0, 9.6, 6.0), b, NUR_RASTER, 2.0)       # Mitte (5,3; 4,0) → (5; 5)
    assert erg.dx == pytest.approx(-0.3) and erg.dy == pytest.approx(1.0)
    assert erg.art_x == ra.RASTER and erg.art_y == ra.RASTER


def test_raster_nullpunkt_in_der_bin_mitte_und_gridfinity_teilung():
    b = _bez(mitte=(1.0, 0.0))                                     # Nullpunkt verschoben (Überstand)
    erg = ra.rasten((-1.0, -1.0, 1.0, 1.0), b, NUR_RASTER, 3.0)
    assert erg.dx == pytest.approx(1.0) and erg.dy == pytest.approx(0.0)
    e = Einstellungen(raster=True, groesse="42/4", fluchten=False, mittellinien=False, abstaende=False)
    erg = ra.rasten((9.0, 0.0, 13.0, 2.0), _bez(), e, 2.0)           # Mitte 11 → 10,5
    assert erg.dx == pytest.approx(-0.5) and erg.dy == pytest.approx(-1.0)


def test_raster_springt_immer_fluchten_nur_im_fang():
    b = _bez((40.0, 40.0, 50.0, 50.0))
    # Raster an: die Mitte springt immer auf den nächsten Punkt, auch weit außerhalb des Fangs (Peter, Nacharbeit)
    erg = ra.rasten((0.0, 0.0, 4.0, 4.0), b, NUR_RASTER, 0.5)
    assert (erg.dx, erg.dy) == pytest.approx((-2.0, -2.0))            # Mitte 2 → 0
    # Fluchten nur im Fang: 0,6 neben der Kante des anderen
    assert ra.rasten((40.6, 0.0, 45.6, 4.0), b, NUR_FLUCHT, 0.5).dx == 0.0
    assert ra.rasten((40.6, 0.0, 45.6, 4.0), b, NUR_FLUCHT, 0.7).dx == pytest.approx(-0.6)


def test_fang_der_fluchten_hoechstens_halber_rasterschritt():
    e = Einstellungen(raster=True, groesse="2", mittellinien=False, abstaende=False)
    b = _bez((21.3, 30.0, 31.0, 40.0))
    # linke Kante 19,8 liegt 1,5 neben der Flucht 21,3: im Fang 3 mm, aber über dem halben Raster (1 mm)
    erg = ra.rasten((19.8, 0.0, 24.2, 4.0), b, e, 3.0)                 # Mitte 22 liegt auf dem Raster
    assert erg.art_x == ra.RASTER and erg.dx == pytest.approx(0.0)
    erg = ra.rasten((20.5, 0.0, 26.5, 4.0), b, e, 3.0)                 # 0,8 daneben: Flucht gewinnt
    assert erg.art_x == ra.FLUCHT and erg.dx == pytest.approx(0.8)


def test_raster_und_mittellinien_gesperrt_bei_groesse_automatisch():
    e = Einstellungen()
    w = e.wirksam(True)
    assert not w.raster and not w.mittellinien and w.fluchten and w.abstaende and w.groesse == e.groesse
    assert e.wirksam(False) == e


def test_fluchten_ueber_kreuz_zwischen_taschen_im_abstand_des_stegs():
    anderer = (0.0, 0.0, 30.0, 20.0)
    b = Bezuege([anderer], BIN, (0.0, 0.0), taschen=[True], steg=2.0)
    # gezogene Tasche links neben dem anderen: rechte Kante rastet 2 mm vor dessen linker Kante
    erg = ra.rasten((-21.5, 2.0, -1.5, 18.0), b, NUR_FLUCHT, 1.0, tasche=True)
    assert erg.dx == pytest.approx(-0.5)
    t = erg.treffer[0]
    assert t.art == ra.FLUCHT and t.wert == pytest.approx(2.0) and len(t.pfeile) == 1
    (a, z), = t.pfeile
    assert sorted((a[0], z[0])) == pytest.approx([-2.0, 0.0])
    assert t.orte[0][1] == pytest.approx(20.0)                         # Wert über beiden Elementen
    # gleiche Seite (linke an linke Kante) bleibt bündig
    erg = ra.rasten((0.4, 30.0, 10.4, 40.0), b, NUR_FLUCHT, 1.0, tasche=True)
    assert erg.dx == pytest.approx(-0.4)
    # andere Elemente (keine Tasche) rasten auf Berührung
    erg = ra.rasten((-20.6, 2.0, -0.6, 18.0), b, NUR_FLUCHT, 1.0, tasche=False)
    assert erg.dx == pytest.approx(0.6)


def test_fluchten_kanten_und_mitten():
    anderer = (20.0, 10.0, 40.0, 30.0)
    b = _bez(anderer)
    # linke Kante 19,4 → 20 (linke Kante des anderen)
    erg = ra.rasten((19.4, -20.0, 29.4, -10.0), b, NUR_FLUCHT, 1.0)
    assert erg.dx == pytest.approx(0.6) and erg.dy == 0.0
    t = erg.treffer[0]
    assert t.art == ra.FLUCHT and t.achse == "x"
    (von, kv), (nach, kn) = t.marken
    assert kv == kn == ra.MARKE_KANTE and von == pytest.approx((20.0, -15.0)) and nach == pytest.approx((20.0, 20.0))
    # Mitte auf Mitte: Mitte 29,5 → 30, Kreis an beiden Enden
    erg = ra.rasten((27.0, -20.0, 32.0, -10.0), b, NUR_FLUCHT, 1.0)
    assert erg.dx == pytest.approx(0.5)
    assert {k for _p, k in erg.treffer[0].marken} == {ra.MARKE_MITTE}
    # über Kreuz: rechte Kante an linke Kante; Oberkante an Unterkante (y)
    erg = ra.rasten((5.0, 29.2, 19.7, 35.0), b, NUR_FLUCHT, 1.0)
    assert erg.dx == pytest.approx(0.3) and erg.dy == pytest.approx(0.8)
    assert {t.achse for t in erg.treffer} == {"x", "y"}


def test_mittellinien_des_bins():
    b = _bez(mitte=(0.0, 0.0))
    erg = ra.rasten((-4.0, 10.0, 5.0, 20.0), b, NUR_MITTE, 1.0)      # Mitte x 0,5 → 0
    assert erg.dx == pytest.approx(-0.5) and erg.dy == 0.0
    t = erg.treffer[0]
    assert t.art == ra.MITTE and t.linie == ((0.0, BIN[1]), (0.0, BIN[3]))   # über die ganze Tiefe des Bins
    assert t.marken[0] == ((0.0, 15.0), ra.MARKE_MITTE)


def test_kein_bin_rand():
    erg = ra.rasten((-62.5, 0.0, -50.0, 10.0), _bez(), Einstellungen(raster=False), 1.0)
    assert erg.dx == 0.0                                            # linke Kante 0,5 vom Rand: kein Fang


def test_gleiche_abstaende_wie_ein_anderes_paar():
    a, b_ = (0.0, 0.0, 10.0, 10.0), (15.0, 0.0, 25.0, 10.0)        # Paar mit 5 mm Abstand
    b = _bez(a, b_)
    erg = ra.rasten((30.6, 2.0, 40.6, 8.0), b, NUR_ABSTAND, 1.0)    # rechts daneben, 5,6 vom Nachbarn
    assert erg.dx == pytest.approx(-0.6) and erg.dy == 0.0
    t = erg.treffer[0]
    assert t.art == ra.ABSTAND and t.wert == pytest.approx(5.0) and len(t.pfeile) == 2
    starts = sorted(p[0][0] for p in t.pfeile)
    assert starts == pytest.approx([10.0, 25.0])


def test_gleiche_abstaende_mittig_zwischen_nachbarn():
    b = _bez((0.0, 0.0, 10.0, 10.0), (40.0, 0.0, 50.0, 10.0))
    erg = ra.rasten((19.2, 0.0, 29.2, 10.0), b, NUR_ABSTAND, 1.0)  # mittig hieße 20 bis 30
    assert erg.dx == pytest.approx(0.8)
    assert erg.treffer[0].wert == pytest.approx(10.0)


def test_abstaende_nur_in_derselben_reihe():
    b = _bez((0.0, 0.0, 10.0, 10.0), (15.0, 0.0, 25.0, 10.0))
    erg = ra.rasten((30.6, 50.0, 40.6, 60.0), b, NUR_ABSTAND, 1.0)   # höher, keine Überlappung in y
    assert erg.dx == 0.0 and erg.treffer == ()


def test_fluchten_vor_raster():
    b = _bez((20.3, 30.0, 30.3, 40.0))
    # linke Kante 20 liegt auf dem Raster der Mitte nicht; Flucht 20,3 ist im Fang und gewinnt
    erg = ra.rasten((19.8, 0.0, 29.8, 10.0), b, ALLE, 1.0)
    assert erg.dx == pytest.approx(0.5) and erg.art_x == ra.FLUCHT
    # ohne Flucht im Fang greift das Raster
    erg = ra.rasten((52.0, 0.0, 62.0, 10.0), b, ALLE, 2.0)          # Mitte 57 → 55
    assert erg.art_x == ra.RASTER and erg.dx == pytest.approx(-2.0)


def test_raster_greift_wenn_nichts_anderes_im_fang():
    b = _bez((100.0, 100.0, 110.0, 110.0))
    erg = ra.rasten((51.0, 1.0, 61.0, 11.0), b, ALLE, 1.5)          # Mitte (56; 6) → (55; 5)
    assert (erg.art_x, erg.art_y) == (ra.RASTER, ra.RASTER)
    assert (erg.dx, erg.dy) == pytest.approx((-1.0, -1.0))


def test_x_und_y_unabhaengig():
    b = _bez((20.0, 30.0, 30.0, 40.0))
    erg = ra.rasten((20.4, 3.0, 30.4, 7.6), b, Einstellungen(raster=True, mittellinien=False, abstaende=False), 1.0)
    # x fluchtet mit dem anderen (−0,4), y rastet am Raster (Mitte 5,3 → 5)
    assert erg.dx == pytest.approx(-0.4) and erg.dy == pytest.approx(-0.3)
    assert (erg.art_x, erg.art_y) == (ra.FLUCHT, ra.RASTER)


def test_frei_und_alles_aus():
    b = _bez((20.0, 30.0, 30.0, 40.0))
    assert ra.rasten((20.4, 3.0, 30.4, 7.6), b, ALLE, 1.0, frei=True) == ra.Ergebnis()
    assert ra.rasten((20.4, 3.0, 30.4, 7.6), b, Einstellungen.aus(), 1.0) == ra.Ergebnis()


def test_gruppe_rastet_mit_gemeinsamem_huellrechteck():
    gruppe = ra.huelle([(0.0, 0.0, 10.0, 4.0), (12.0, 6.0, 20.6, 10.0)])
    assert gruppe == (0.0, 0.0, 20.6, 10.0)
    # rechte Kante der Gruppe 20,6 fluchtet mit der linken Kante des anderen (21); die Kante des ersten Elements
    # (10) zählt nicht für sich
    b = _bez((21.0, 50.0, 30.0, 70.0), (10.5, 80.0, 11.0, 90.0))
    erg = ra.rasten(gruppe, b, NUR_FLUCHT, 1.0)
    assert erg.dx == pytest.approx(0.4) and erg.treffer[0].marken[0][0] == pytest.approx((21.0, 5.0))


def test_gedrehtes_werkzeug_huelle():
    # Rechteck 40 × 10 um 30° gedreht, Offset 1 mm: Hülle = Hülle der gedrehten Ecken ± 1
    w = math.radians(30)
    ecken = [(x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w))
             for x, y in ((-20, -5), (20, -5), (20, 5), (-20, 5))]
    r = ra.huelle_punkte(ecken, 1.0)
    halb_b = 20 * math.cos(w) + 5 * math.sin(w) + 1
    halb_h = 20 * math.sin(w) + 5 * math.cos(w) + 1
    assert r == pytest.approx((-halb_b, -halb_h, halb_b, halb_h))
    # eingerastet wird mit dieser Hülle: linke Kante an eine Flucht
    b = _bez((-halb_b - 0.4, 30.0, 0.0, 40.0))
    erg = ra.rasten(r, b, NUR_FLUCHT, 1.0)
    assert erg.dx == pytest.approx(-0.4)


def test_punkt_rastet_an_kanten_und_mitten():
    b = _bez((20.0, 10.0, 40.0, 30.0))
    p, erg = ra.punkt_rasten((19.6, 20.7), b, NUR_FLUCHT, 1.0)
    assert p == pytest.approx((20.0, 20.0))
    p, _ = ra.punkt_rasten((3.2, 4.1), b, NUR_RASTER, 2.0)
    assert p == pytest.approx((5.0, 5.0))


def test_kante_rasten():
    e = Einstellungen(raster=True, groesse="5")
    assert ra.kante_rasten(0.0, 7.0, e) == pytest.approx(5.0)
    assert ra.kante_rasten(1.0, 7.0, e) == pytest.approx(9.0)           # Kante 8 → 10
    assert ra.kante_rasten(0.0, 1.0, e, minimum=0.5) == pytest.approx(5.0)   # nie kleiner als das Minimum
    assert ra.kante_rasten(0.0, 7.0, e, frei=True) == 7.0
    assert ra.kante_rasten(0.0, 7.0, Einstellungen(raster=False)) == 7.0


def test_ausrichten():
    r = [(0.0, 0.0, 10.0, 10.0), (20.0, 5.0, 26.0, 30.0)]
    assert ra.ausrichten(r, "links") == [(0.0, 0.0), (-20.0, 0.0)]
    assert ra.ausrichten(r, "rechts") == [(16.0, 0.0), (0.0, 0.0)]
    assert ra.ausrichten(r, "oben") == [(0.0, 20.0), (0.0, 0.0)]          # oben = größtes y
    assert ra.ausrichten(r, "unten") == [(0.0, 0.0), (0.0, -5.0)]
    assert ra.ausrichten(r, "mitte_waagrecht") == [(0.0, 10.0), (0.0, -2.5)]   # gleiches y, Mitte der Hülle 15
    assert ra.ausrichten(r, "mitte_senkrecht") == [(8.0, 0.0), (-10.0, 0.0)]   # gleiches x, Mitte der Hülle 13
    with pytest.raises(ValueError):
        ra.ausrichten(r, "diagonal")


def test_verteilen():
    r = [(0.0, 0.0, 10.0, 5.0), (12.0, 0.0, 16.0, 5.0), (50.0, 0.0, 60.0, 5.0), (40.0, 0.0, 44.0, 5.0)]
    d = ra.verteilen(r, "x")
    # Gesamt 0 bis 60, Breiten 28, drei Lücken je 32/3
    luecke = 32 / 3
    assert d[0] == (0.0, 0.0) and d[2] == (0.0, 0.0)
    assert d[1][0] == pytest.approx(10 + luecke - 12)
    assert d[3][0] == pytest.approx(10 + luecke + 4 + luecke - 40)
    assert ra.verteilen(r[:2], "x") == [(0.0, 0.0), (0.0, 0.0)]
    senk = ra.verteilen([(0.0, 0.0, 5.0, 10.0), (0.0, 11.0, 5.0, 13.0), (0.0, 30.0, 5.0, 40.0)], "y")
    assert senk[1] == pytest.approx((0.0, 8.0))                     # Lücken je 9: 10 + 9 = 19
