# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 83: Netzkern mit manifold3d (Spike) gegen den B-Rep-Weg: dichtes Netz, Volumen, Zwischenspeicher, Zeit."""

import math
import time

import manifold3d as m3
import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import netzkern as nk
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.netz3d import Netz

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _mit_bogen() -> Kontur:
    """Rechteck 40 × 16 mit einem Halbkreis an der rechten Seite (Bulge 1)."""
    return Kontur([Segment((0.0, 0.0), (40.0, 0.0)), Segment((40.0, 0.0), (40.0, 16.0), 1.0),
                   Segment((40.0, 16.0), (0.0, 16.0)), Segment((0.0, 16.0), (0.0, 0.0))])


def _einfach():
    bib = {"stab": Eintrag("Stab", _mit_bogen(), hoehe_mm=8.0, kennung="stab")}
    einsatz = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.8,
                         werkzeuge=[em.Platzierung("stab", 0.0, 0.0, drehung_grad=10.0)])
    return einsatz, bib


def _fuenf():
    """Wie Fall a aus `werkzeug/messen_vorschau.py`: 3 × 2 mit fünf Rechtecken."""
    masse = [(90, 10), (50, 12), (40, 12), (45, 10), (40, 14)]
    bib = {f"w{i}": Eintrag(f"W{i}", _rechteck(l, b), hoehe_mm=10.0, kennung=f"w{i}") for i, (l, b) in enumerate(masse)}
    lagen = [(0, 28), (-32, 0), (32, 0), (-32, -28), (32, -28)]
    werkzeuge = [em.Platzierung(f"w{i}", float(x), float(y)) for i, (x, y) in enumerate(lagen)]
    return em.Einsatz(breite=3, tiefe=2, groesse_automatisch=False, werkzeuge=werkzeuge), bib


def _brep(einsatz, bib):
    return ez.einsatz_koerper(einsatz, bib, UNBEGRENZT, bin_gemerkt=True,
                              farben=True if einsatz.zweifarbig else False)


def _dicht(m: m3.Manifold) -> None:
    assert m.status() == m3.Error.NoError
    assert len(m.decompose()) == 1


def test_einfach_dicht_und_volumen_wie_brep():
    einsatz, bib = _einfach()
    k = nk.netzkern_koerper(einsatz, bib)
    _dicht(k.teil)
    assert k.teil.genus() == 0
    ref = _brep(einsatz, bib).teil.volume
    assert abs(k.teil.volume() - ref) / ref < 0.005


def test_gespiegelt_mit_mulde_und_form_volumen_wie_brep():
    einsatz, bib = _einfach()
    einsatz.werkzeuge[0].gespiegelt = True
    em.mulde_anlegen(einsatz, bib, (-12.0, 0.0), (8.0, 0.0), breite_mm=14.0)
    em.form_anlegen(einsatz, bib, em.FORM_KREIS, (12.0, 0.0), 6.0)
    k = nk.netzkern_koerper(einsatz, bib)
    _dicht(k.teil)
    ref = _brep(einsatz, bib).teil.volume
    assert abs(k.teil.volume() - ref) / ref < 0.005


def test_vorschau_netz_wie_b_rep_weg():
    einsatz, bib = _einfach()
    v = nk.vorschau_netz_manifold(einsatz, bib)
    assert isinstance(v, ez.VorschauNetz)
    assert isinstance(v.netz, Netz) and not v.netz.leer and v.netz.farbig is None
    assert v.schale == em.schale(einsatz, em.taschen(einsatz, bib)[0])


def test_zweifarbig_farbschicht_markiert_und_volumen_wie_brep():
    einsatz, bib = _einfach()
    einsatz.boden_farbig = True
    k = nk.netzkern_koerper(einsatz, bib)
    ref = _brep(einsatz, bib)
    assert k.farbe is not None and ref.farbe is not None
    assert abs(k.farbe.volume() - ref.farbe.volume) / ref.farbe.volume < 0.005
    assert abs(k.teil.volume() - ref.teil.volume) / ref.teil.volume < 0.005
    v = nk.vorschau_netz_manifold(einsatz, bib)
    assert v.netz.farbig is not None and v.netz.farbig.any() and not v.netz.farbig.all()


def test_verschieben_nimmt_tasche_aus_dem_zwischenspeicher():
    einsatz, bib = _einfach()
    nk.zwischenspeicher_leeren()
    nk.netzkern_koerper(einsatz, bib)
    neu = nk.statistik["taschen_neu"]
    treffer = nk.statistik["taschen_treffer"]
    assert neu >= 1
    einsatz.werkzeuge[0].x_mm += 1.0
    k = nk.netzkern_koerper(einsatz, bib)
    assert nk.statistik["taschen_neu"] == neu
    assert nk.statistik["taschen_treffer"] > treffer
    assert nk.statistik["bin_treffer"] >= 1
    _dicht(k.teil)


def test_fuenf_werkzeuge_warm_schnell():
    einsatz, bib = _fuenf()
    nk.netzkern_koerper(einsatz, bib)                    # kalt: Bin und Taschen
    zeiten = []
    for k in range(3):
        einsatz.werkzeuge[0].x_mm += 1.0 if k % 2 == 0 else -1.0
        start = time.perf_counter()
        nk.vorschau_netz_manifold(einsatz, bib)
        zeiten.append(time.perf_counter() - start)
    assert min(zeiten) < 0.5


@pytest.mark.parametrize("bulge", [0.4, -0.7, 1.0])
def test_bogen_als_polygon_auf_demselben_kreis_wie_kontur_abtasten(bulge):
    from werkzeugkontur.geometrie import kontur_abtasten
    k = Kontur([Segment((0.0, 0.0), (10.0, 0.0), bulge), Segment((10.0, 0.0), (0.0, 0.0))])
    r = k.segmente[0].radius()
    mitte = (5.0, 2.5 * (1 - bulge * bulge) / bulge)
    p = nk.kontur_polygon(k)
    assert len(p) > 8
    for q in list(p) + list(kontur_abtasten(k)):
        assert math.dist(q, mitte) == pytest.approx(r, abs=1e-6)


def _steg_einsatz(steg_mm: float = 4.0):
    """Block 103: zwei Klötze 40 × 20 (Tasche mit 1 mm Offset) mit schmalem Steg, eine Mulde (8 mm, Rundung 3 mm)
    quer darüber; ohne Fase, damit der Schnitt knapp unter der Oberkante die Wände zeigt."""
    bib = {"klotz": Eintrag("Klotz", _rechteck(40, 20), hoehe_mm=5.0, kennung="klotz")}
    e = em.Einsatz(breite=3, tiefe=2, groesse_automatisch=False, fase_mm=0.0,
                   werkzeuge=[em.Platzierung("klotz", 0, -11 - steg_mm / 2), em.Platzierung("klotz", 0, 11 + steg_mm / 2)])
    e.mulden.append(em.Griffmulde(0, -30, 0, 30, breite_mm=8.0))
    return e, bib


def _material_bei(k, oben, x, y, tiefe=1.0) -> bool:
    schnitt = k.teil.slice(oben - tiefe)
    q = m3.CrossSection.square((0.2, 0.2)).translate((x - 0.1, y - 0.1))
    return (schnitt ^ q).area() > 0.02


def test_schmaler_steg_neben_der_mulde_auf_laenge_der_rundung_abgetragen():
    """Steg 4 mm < 2 × Rundung: neben der Mulde (Rand bei x = 4) fällt er bis 3 mm weit ganz weg, gerade
    abgeschnitten wie in der Draufsicht, statt halbrund zu enden; dahinter bleibt er."""
    e, bib = _steg_einsatz(4.0)
    k = nk.netzkern_koerper(e, bib, farben=False)
    _dicht(k.teil)
    oben = em.schale(em.bauform(e), em.taschen(e, bib)[0]).oberkante_mm
    for x in (4.5, 6.5, 6.8):
        assert not _material_bei(k, oben, x, 0.0), x                 # Mitte des Stegs, bis 2,8 mm neben der Mulde
        assert not _material_bei(k, oben, -x, 0.0), -x
    assert _material_bei(k, oben, 7.6, 0.0) and _material_bei(k, oben, 10.0, 0.0)
    # breiter Steg (8 mm > 2 × 3): bleibt mit Rundungen an den Ecken, die Mitte steht bis an die Mulde
    e, bib = _steg_einsatz(8.0)
    k = nk.netzkern_koerper(e, bib, farben=False)
    oben = em.schale(em.bauform(e), em.taschen(e, bib)[0]).oberkante_mm
    assert _material_bei(k, oben, 4.6, 0.0)


def test_schmaler_steg_brep_wie_netzkern():
    e, bib = _steg_einsatz(4.0)
    k = nk.netzkern_koerper(e, bib, farben=False)
    brep = _brep(e, bib)
    assert not any("Steg" in w or "Rundung" in w for w in brep.warnungen)
    assert abs(k.teil.volume() - brep.teil.volume) / brep.teil.volume < 0.005


def test_schmaler_steg_modell_gerade_abgeschnitten():
    """`steg_abtrag`: Fläche neben der Mulde (Rand bei x = ±4) 3 mm weit über die ganze Stegbreite, wie die
    Draufsicht ihn schließt; ein breiter Steg bekommt keine."""
    import numpy as np
    for steg, erwartet in ((4.0, True), (8.0, False)):
        e, bib = _steg_einsatz(steg)
        liste = em.taschen(e, bib)[0]
        flaechen, ids = em.steg_abtrag(liste, em.mulden_aufloesen(e, liste))[0]
        assert bool(flaechen) == erwartet
        if erwartet:
            alles = np.vstack(flaechen)
            assert len(ids) == 2
            assert np.max(alles[:, 0]) == pytest.approx(7.0, abs=0.3) and np.min(alles[:, 0]) == pytest.approx(-7.0, abs=0.3)
            assert np.min(alles[:, 1]) <= -steg / 2 and np.max(alles[:, 1]) >= steg / 2


def test_steg_bleibt_abgetragen_wenn_die_rundung_zwischen_mulden_scheitert(monkeypatch):
    """Block 101a: scheitert die Rundung zwischen zwei Mulden, bleiben im B-Rep Steg-Abtrag und Rundung an den Taschen
    erhalten (wie im Netzkern); nur die Kante zwischen den Mulden bleibt scharf."""
    e, bib = _steg_einsatz(4.0)
    e.mulden.insert(0, em.Griffmulde(-12, -16, 12, -16, breite_mm=8.0))   # kreuzt die Mulde über dem Steg
    liste = em.taschen(e, bib)[0]
    alle = em.mulden_aufloesen(e, liste)
    stegmulde = alle[1].id
    assert em.steg_abtrag(liste, alle)[1][0] and em.rundungsflaechen(liste, alle)[1][0]
    echt = em.rundungsflaechen

    def mit(ersatz):
        def rundungsflaechen(liste, alle, *a, **k):
            return [(ersatz if m.id == stegmulde else r, g) for m, (r, g) in zip(alle, echt(liste, alle, *a, **k))]
        return rundungsflaechen
    monkeypatch.setattr(em, "rundungsflaechen", mit([None]))          # kein Polygon: _polygon_draht scheitert
    gescheitert = _brep(e, bib)
    assert any("Rundung" in w for w in gescheitert.warnungen)
    assert not any("Steg" in w for w in gescheitert.warnungen)
    monkeypatch.setattr(em, "rundungsflaechen", mit([]))
    ohne = _brep(e, bib)
    assert not ohne.warnungen
    assert gescheitert.teil.volume == pytest.approx(ohne.teil.volume, abs=1.0)
