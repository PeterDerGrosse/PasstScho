# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 36: Gridfinity-Körper nach der Originalspezifikation (Lastenheft der Suite S28 bis S30, S33)."""

import math

import pytest

bd = pytest.importorskip("build123d")

from werkzeugkontur import gridfinity as g
from werkzeugkontur.gridfinity import Lochmuster, Loecher, Schale


def _breite_bei(teil, z: float) -> tuple[float, float]:
    """Ausdehnung in x und y einer dünnen Scheibe des Körpers in Höhe z."""
    scheibe = teil & bd.Pos(0, 0, z) * bd.Box(1000, 1000, 0.02)
    b = scheibe.bounding_box()
    return round(b.max.X - b.min.X, 2), round(b.max.Y - b.min.Y, 2)


def _bb(teil):
    b = teil.bounding_box()
    return b.min, b.max


def test_fussprofil_nach_spezifikation():
    f = g.fuss()
    assert f.is_valid
    # unten 35,6 mm, nach 0,8 mm 37,2 mm, senkrecht bis 2,6 mm, oben 41,5 mm
    assert _breite_bei(f, 0.02)[0] == pytest.approx(35.6 + 0.04, abs=0.03)
    assert _breite_bei(f, 1.7) == pytest.approx((37.2, 37.2), abs=0.03)
    assert _breite_bei(f, 4.73)[0] == pytest.approx(41.5 - 0.04, abs=0.03)
    unten, oben = _bb(f)
    assert unten.Z == pytest.approx(0, abs=1e-6) and oben.Z == pytest.approx(4.75, abs=1e-6)


@pytest.mark.parametrize("n, m, h, lippe", [(1, 1, 2, False), (2, 1, 3, True), (3, 2, 5, True)])
def test_bin_aussenmasse_und_hoehe(n, m, h, lippe):
    s = Schale(n, m, h, lippe)
    teil = g.bin_koerper(s)
    assert teil.is_valid and len(teil.solids()) == 1
    unten, oben = _bb(teil)
    assert oben.X - unten.X == pytest.approx(n * 42 - 0.5, abs=1e-3)
    assert oben.Y - unten.Y == pytest.approx(m * 42 - 0.5, abs=1e-3)
    assert unten.Z == pytest.approx(0, abs=1e-6)
    assert oben.Z == pytest.approx(h * 7 + (4.4 if lippe else 0), abs=0.02)
    assert s.gesamthoehe_mm == pytest.approx(h * 7 + (4.4 if lippe else 0))


def test_lippe_innenprofil():
    s = Schale(1, 1, 3, True)
    teil = g.bin_koerper(s)
    # Ring: außen 41,5 mm, Öffnung innen 41,5 − 2 · Einzug
    lippe = teil & bd.Pos(0, 0, 21 + 1.6) * bd.Box(1000, 1000, 0.02)
    assert lippe.volume > 0
    # an der senkrechten Stufe (Einzug 1,9 mm) ist der Querschnitt ein Ring der Breite 1,9 mm
    flaeche_ring = lippe.volume / 0.02
    aussen = 41.5 ** 2 - (4 - math.pi) * 3.75 ** 2
    innen = (41.5 - 3.8) ** 2 - (4 - math.pi) * (3.75 - 1.9) ** 2
    assert flaeche_ring == pytest.approx(aussen - innen, rel=0.01)


def test_ohne_lippe_volumen_und_loecher():
    ohne = g.bin_koerper(Schale(2, 1, 3, False))
    mit_magnet = g.bin_koerper(Schale(2, 1, 3, False, Loecher(magnete=True)))
    loch = math.pi * 3.25 ** 2 * 2.4
    assert ohne.volume - mit_magnet.volume == pytest.approx(8 * loch, rel=0.01)
    beides = g.bin_koerper(Schale(2, 1, 3, False, Loecher(magnete=True, schrauben=True)))
    schraube_unter_magnet = math.pi * 1.5 ** 2 * (6.0 - 2.4)
    assert mit_magnet.volume - beides.volume == pytest.approx(8 * schraube_unter_magnet, rel=0.01)
    ecken = g.bin_koerper(Schale(2, 1, 3, False, Loecher(magnete=True, muster=Lochmuster.ECKEN)))
    assert ohne.volume - ecken.volume == pytest.approx(4 * loch, rel=0.01)


def test_lochpositionen():
    s = Schale(2, 1, 3, False, Loecher(magnete=True))
    pos = s.lochpositionen()
    assert len(pos) == 8
    xs = sorted({round(x, 3) for x, _ in pos})
    assert xs == [-34.0, -8.0, 8.0, 34.0]                # Zellmitten ±21, Löcher ±13 davon
    assert sorted({round(y, 3) for _, y in pos}) == [-13.0, 13.0]
    ecken = Schale(2, 1, 3, False, Loecher(magnete=True, muster=Lochmuster.ECKEN)).lochpositionen()
    assert sorted(ecken) == [(-34.0, -13.0), (-34.0, 13.0), (34.0, -13.0), (34.0, 13.0)]


def test_freie_lochmasse():
    s = Schale(1, 1, 2, False, Loecher(magnete=True, magnet_durchmesser_mm=6.0, magnet_tiefe_mm=3.0))
    ohne = g.bin_koerper(Schale(1, 1, 2, False))
    assert ohne.volume - g.bin_koerper(s).volume == pytest.approx(4 * math.pi * 9 * 3.0, rel=0.01)


def test_hilfsrechnungen():
    assert g.einheiten_fuer(41.5) == 1 and g.einheiten_fuer(41.6) == 2 and g.einheiten_fuer(1) == 1
    assert g.hoehe_fuer(0) == 1                            # 4,75 + 2 mm Boden passen in 7 mm
    assert g.hoehe_fuer(17.0) == 4                         # 4,75 + 2 + 17 = 23,75 → 28 mm
    with pytest.raises(ValueError):
        Schale(0, 1, 3)


def test_export_mit_umlaut_im_pfad(tmp_path):
    teil = g.bin_koerper(Schale(1, 1, 2, False))
    ordner = tmp_path / "Einsätze für Schlüssel"
    ordner.mkdir()
    for pfad in (g.stl_schreiben(teil, ordner / "Bin ä.stl"), g.step_schreiben(teil, ordner / "Bin ä.step"),
                 g.dreimf_schreiben({"Bin": teil}, ordner / "Bin ä.3mf")):
        assert pfad.exists() and pfad.stat().st_size > 1000


def test_export_stl_step_3mf(tmp_path):
    teil = g.bin_koerper(Schale(1, 1, 3, True, Loecher(magnete=True)))
    stl = g.stl_schreiben(teil, tmp_path / "bin.stl")
    step = g.step_schreiben(teil, tmp_path / "bin.step")
    dreimf = g.dreimf_schreiben({"Bin 1x1x3": teil}, tmp_path / "bin.3mf")
    assert stl.stat().st_size > 10_000 and step.stat().st_size > 10_000 and dreimf.stat().st_size > 1_000
    wieder = bd.import_step(str(step))
    assert wieder.volume == pytest.approx(teil.volume, rel=1e-4)
    netz = bd.import_stl(str(stl))
    b = netz.bounding_box()
    assert b.max.Z - b.min.Z == pytest.approx(21 + 4.4, abs=0.05)
    import zipfile
    with zipfile.ZipFile(dreimf) as z:
        assert any("3dmodel.model" in n for n in z.namelist())
        assert "Bin 1x1x3" in z.read([n for n in z.namelist() if n.endswith("3dmodel.model")][0]).decode("utf-8")
