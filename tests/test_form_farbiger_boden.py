# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 129 Spur B: Kästchen „Farbiger Boden“ je Form (Lastenheft der Suite S27b mit Änderung Block 129, S37a).

Modell (JSON-Rundlauf, alte Werte „farbschicht“ bleiben aus), Geometrie im Netzkern und im B-Rep (Farbteil getrennt
verglichen, Volumen auf 0,1 %, Bounding-Box), Rangfolge mit Sockel, Schrift in der farbigen Form, 3MF mit zwei Teilen.
"""

import math
import os
import re
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import netzkern as nk
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)
SW_BIT = 6.35


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib() -> dict:
    return {"klotz": Eintrag("Klotz", _rechteck(40.0, 30.0), hoehe_mm=6.0, kennung="klotz")}


def _voller_bin(farbig: bool = True) -> em.Einsatz:
    """Voller Standard-Bin 2 × 2 (Block 127) mit Kreis für eine Stecknuss und Sechskant-Raster 4 × 2 für Bits."""
    e = em.Einsatz(breite=2, tiefe=2, groesse_automatisch=False, fase_mm=0.6)
    e.boden_farbig = True
    kreis, _ = em.form_anlegen(e, {}, em.FORM_KREIS, (-20.0, 12.0), 22.0, tiefe_mm=8.0)
    kreis.farbiger_boden = farbig
    for f, _ in em.raster_anlegen(e, {}, em.FORM_SECHSKANT, SW_BIT, spalten=4, reihen=2, mitte=(18.0, -12.0),
                                  tiefe_mm=10.0):
        f.farbiger_boden = farbig
    return e


def _beide(e: em.Einsatz, bib: dict):
    return nk.netzkern_koerper(e, bib), ez.einsatz_koerper(e, bib, UNBEGRENZT, bin_gemerkt=True, farben=True)


def _gleich(netz, brep, rel: float = 0.001) -> None:
    """Farbteil und Grundteil beider Kerne getrennt: Volumen auf `rel`, Bounding-Box des Farbteils auf 0,05 mm."""
    assert netz.farbe is not None and brep.farbe is not None
    assert netz.farbe.volume() == pytest.approx(brep.farbe.volume, rel=rel)
    assert netz.teil.volume() == pytest.approx(brep.teil.volume, rel=rel)
    bn, bb = netz.farbe.bounding_box(), brep.farbe.bounding_box()
    assert bn[:3] == pytest.approx((bb.min.X, bb.min.Y, bb.min.Z), abs=0.05)
    assert bn[3:] == pytest.approx((bb.max.X, bb.max.Y, bb.max.Z), abs=0.05)


def _sechseck_flaeche(sw: float) -> float:
    return math.sqrt(3) / 2 * sw * sw


# Modell

def test_json_rundlauf_nur_wenn_an():
    f = em.Form(em.FORM_KREIS, 1.0, 2.0)
    assert not f.farbiger_boden and "farbiger_boden" not in f.nach_json()
    f.farbiger_boden = True
    d = f.nach_json()
    assert d["farbiger_boden"] is True
    g = em.Form.aus_json(d)
    assert g.farbiger_boden and g.kopie().farbiger_boden


def test_datei_ohne_schluessel_aus_und_alte_farbschicht_bleibt_aus():
    d = em.Form(em.FORM_SECHSKANT, 0.0, 0.0).nach_json()
    assert not em.Form.aus_json(d).farbiger_boden
    alt = em.Form.aus_json(d | {"farbschicht": True})                # Block 70, gilt seit Block 93 nicht mehr
    assert not alt.farbiger_boden and alt.farbschicht is None
    assert not em.farbschicht_wirksam(alt)
    assert "farbschicht" not in alt.nach_json()


def test_einsatz_rundlauf_mit_raster():
    e = _voller_bin()
    neu = em.Einsatz.aus_json(e.nach_json())
    assert len(neu.formen) == 9 and all(f.farbiger_boden for f in neu.formen)


def test_wirksam_nur_bei_vertiefung():
    f = em.Form(em.FORM_KREIS, 0.0, 0.0, farbiger_boden=True)
    assert em.farbschicht_wirksam(f)
    f.erhoehend = True
    assert not em.farbschicht_wirksam(f)
    assert not em.farbschicht_wirksam(em.Form(em.FORM_KREIS, 0.0, 0.0))
    e = _voller_bin()
    assert all(em.farbwerte(e)[f.id] for f in e.formen)


# Geometrie

def test_voller_bin_kreis_und_bit_raster_netzkern_wie_brep():
    e = _voller_bin()
    netz, brep = _beide(e, {})
    _gleich(netz, brep)
    d = e.farbschicht_mm
    soll = (math.pi * 11.0 ** 2 + 8 * _sechseck_flaeche(SW_BIT + em.RASTER_SPIEL_MM)) * d
    assert brep.farbe.volume == pytest.approx(soll, rel=1e-3)
    oben = brep.schale.oberkante_mm
    bb = brep.farbe.bounding_box()
    assert bb.min.Z == pytest.approx(oben - 10.0 - d, abs=1e-3)      # Boden des Rasters
    assert bb.max.Z == pytest.approx(oben - 8.0, abs=1e-3)           # Boden des Kreises
    assert netz.grund is not None and brep.grund is not None
    assert netz.grund.volume() == pytest.approx(brep.grund.volume, rel=1e-3)


def test_ohne_kaestchen_keine_farbe_und_ohne_globalen_schalter_keine():
    netz, brep = _beide(_voller_bin(farbig=False), {})
    assert netz.farbe is None and brep.farbe is None
    e = _voller_bin()
    e.boden_farbig = False
    assert nk.netzkern_koerper(e, {}).farbe is None


def _klotz_mit_sockel(sockel_farbig: bool) -> tuple[em.Einsatz, dict, em.Form]:
    bib = _bib()
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.6,
                   werkzeuge=[em.Platzierung("klotz", 0.0, 0.0)])
    e.boden_farbig = True
    sockel, _ = em.form_anlegen(e, bib, em.FORM_RECHTECK, (0.0, 0.0), 24.0, 18.0, erhoehend=True, tiefe_mm=3.0)
    sockel.farbiger_boden = sockel_farbig
    return e, bib, sockel


def test_erhoehende_form_bekommt_keine_farbe():
    e, bib, _ = _klotz_mit_sockel(True)
    netz, brep = _beide(e, bib)
    _gleich(netz, brep)
    e_aus, _, _ = _klotz_mit_sockel(False)
    assert brep.farbe.volume == pytest.approx(ez.einsatz_koerper(e_aus, bib, UNBEGRENZT, bin_gemerkt=True,
                                                                  farben=True).farbe.volume, rel=1e-6)
    liste = em.taschen(e, bib)[0]
    assert not em.farbig_an(e, [(0.0, 0.0)], liste, em.stufen(e, liste))[0]      # Sockel in Grundfarbe
    assert em.farbig_an(e, [(18.0, 12.0)], liste, em.stufen(e, liste))[0]        # Tasche daneben farbig


def test_kreis_in_erhoehendem_rechteck_folgt_dem_tieferen_boden():
    """S37a: der abziehende Kreis bohrt durch den Sockel; seine Farbschicht liegt auf seinem Boden."""
    e, bib, _ = _klotz_mit_sockel(False)
    kreis, _ = em.form_anlegen(e, bib, em.FORM_KREIS, (0.0, 0.0), 10.0, tiefe_mm=2.0)
    kreis.farbiger_boden = True
    netz, brep = _beide(e, bib)
    _gleich(netz, brep)
    liste = em.taschen(e, bib)[0]
    stufen = em.stufen(e, liste)
    assert list(em.farbig_an(e, [(0.0, 0.0), (8.0, 0.0), (18.0, 12.0)], liste, stufen)) == [True, False, True]
    e_ohne, _, _ = _klotz_mit_sockel(False)
    ohne = ez.einsatz_koerper(e_ohne, bib, UNBEGRENZT, bin_gemerkt=True, farben=True).farbe.volume
    # Tasche ohne Sockelfläche war schon farbig; neu dazu kommt die Kreisfläche
    assert brep.farbe.volume - ohne == pytest.approx(math.pi * 25.0 * e.farbschicht_mm, rel=0.01)
    oben = brep.schale.oberkante_mm
    tiefe_kreis = em.taschen(e, bib)[0][0].tiefe_mm + 2.0
    assert brep.farbe.bounding_box().min.Z == pytest.approx(oben - tiefe_kreis - e.farbschicht_mm, abs=1e-3)


def test_schrift_in_farbiger_form_spart_die_farbschicht_aus():
    e = em.Einsatz(breite=1, tiefe=1, groesse_automatisch=False, fase_mm=0.6, schrift=em.SCHRIFT_ZWEIFARBIG)
    e.boden_farbig = True
    kreis, _ = em.form_anlegen(e, {}, em.FORM_KREIS, (0.0, 0.0), 30.0, tiefe_mm=6.0)
    kreis.farbiger_boden = True
    leer_netz, leer_brep = _beide(e, {})
    em.text_anlegen(e, {}, (0.0, 0.0), "AB")
    liste = em.taschen(e, {})[0]
    assert em.farbig_an(e, [(0.0, 0.0)], liste, em.stufen(e, liste))[0]
    netz, brep = _beide(e, {})
    _gleich(netz, brep, rel=0.005)
    assert brep.farbe.volume < leer_brep.farbe.volume * 0.98            # Zeichen aus der Schicht ausgespart
    assert netz.farbe.volume() < leer_netz.farbe.volume() * 0.98
    oben = brep.schale.oberkante_mm
    assert brep.farbe.bounding_box().max.Z == pytest.approx(oben - 6.0, abs=1e-3)   # nichts gefüllt oben


def test_dreimf_mit_zwei_teilen(tmp_path):
    from werkzeugkontur import gridfinity as g
    netz = nk.netzkern_koerper(_voller_bin(), {})
    brep = ez.einsatz_koerper(_voller_bin(), {}, UNBEGRENZT, bin_gemerkt=True, farben=True)
    pfad = g.dreimf_zweifarbig("Voller Bin", brep.grund, brep.farbe, tmp_path / "voll.3mf")
    modell = zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8")
    namen = re.findall(r'<object [^>]*name="([^"]+)"', modell)
    assert sorted(namen) == sorted(["Voller Bin", g.TEIL_GRUND, g.TEIL_FARBE])
    assert netz.farbe is not None and not netz.farbe.is_empty()


def test_druck_3mf_ohne_werkzeuge_mit_zwei_teilen(tmp_path):
    """Hauptfall: voller Bin nur mit Formen über den Weg von Export, Drucken und Druckauftrag (Netzkern)."""
    from werkzeugkontur import drucken
    from werkzeugkontur import drucker as dr
    from werkzeugkontur import netzdatei as nd
    d = drucken.einsatz_3mf_schreiben(_voller_bin(), {}, dr.H2D_EIN, "Voll", tmp_path / "voll.3mf")
    assert d.objekt.zweifarbig
    assert nd.bambu_teile(tmp_path / "voll.3mf") == [("Voll", [(nd.TEIL_GRUND, 1), (nd.TEIL_FARBE, 2)])]
    ohne = drucken.einsatz_3mf_schreiben(_voller_bin(farbig=False), {}, dr.H2D_EIN, "Ohne", tmp_path / "ohne.3mf")
    assert not ohne.objekt.zweifarbig
