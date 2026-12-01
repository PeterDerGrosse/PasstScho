# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 67: materialsparender Boden (Suite S31)."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridmass as gm
from werkzeugkontur import sparboden as sb
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

from test_einsatz_gui import ansicht, app, fenster, ordner  # noqa: F401


def _rechteck(laenge, breite) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


BIB = {"a": Eintrag("A", _rechteck(60, 15), hoehe_mm=10.0, kennung="a")}


def _einsatz(**kw) -> Einsatz:
    werte = dict(breite=3, tiefe=2, hoehe=5, groesse_automatisch=False, loecher=gm.Loecher(magnete=True),
                 werkzeuge=[Platzierung("a", -20.0, 15.0)])
    werte.update(kw)
    return Einsatz(**werte)


def _boden(e):
    liste, _ = em.taschen(e, BIB)
    return sb.hohlraeume(e, liste, em.schale(e, liste)), liste


def test_aus_als_standard_und_json():
    e = _einsatz()
    assert not e.boden_sparen and "boden_sparen" not in e.nach_json()
    alt = Einsatz.aus_json(e.nach_json())
    assert not alt.boden_sparen
    e.boden_sparen = True
    d = e.nach_json()
    assert d["boden_sparen"] is True and Einsatz.aus_json(json.loads(json.dumps(d))).boden_sparen


def test_abstand_zu_taschen_und_loechern():
    e = _einsatz(steg_mm=2.0)
    boden, liste = _boden(e)
    assert boden.schichten and boden.volumen_mm3 > 10_000
    sperre = sb.sperrflaechen(e, liste)
    schale = em.schale(e, liste)
    radius = sb.loch_radius(schale)
    assert radius == pytest.approx(gm.MAGNET_DURCHMESSER_MM / 2)
    for s in boden.schichten:
        for aussen, loecher in s.flaechen:
            for u in sperre:
                assert em.randabstand(aussen, u, 10.0) >= sb.abstand_mm(e) - 0.05
            for lx, ly in schale.lochpositionen():
                d = np.hypot(aussen[:, 0] - lx, aussen[:, 1] - ly).min()
                innen = em._innen(np.array([lx, ly]), aussen) and not any(em._innen(np.array([lx, ly]), l)
                                                                          for l in loecher)
                assert not innen and d >= radius + sb.WAND_FUSS_MM - 0.05


def test_decke_und_wand_im_fuss():
    e = _einsatz()
    boden, liste = _boden(e)
    schale = em.schale(e, liste)
    assert max(s.z1 for s in boden.schichten) <= schale.oberkante_mm - 1.2
    assert min(s.z0 for s in boden.schichten) < 0                   # unten offen
    halb = (gm.RASTER_MM - gm.SPIEL_MM) / 2 - gm.FUSS_PROFIL[0][0]  # Fuß unten
    for s in boden.schichten:
        for aussen, _ in s.flaechen:
            # jeder Punkt liegt mit Wand im Fuß einer Einheit
            for x, y in aussen:
                assert any(max(abs(x - mx), abs(y - my)) <= halb - sb.WAND_FUSS_MM + 0.05
                           for mx, my in schale.zellmitten())


def test_dach_in_stufen_von_45_grad():
    boden, _ = _boden(_einsatz())
    schichten = sorted(boden.schichten, key=lambda s: s.z0)
    for unten, oben in zip(schichten, schichten[1:]):
        hoehe = oben.z1 - oben.z0
        for aussen, _ in oben.flaechen:
            # die obere Schicht liegt in der unteren, mindestens um ihre Höhe eingerückt (45°)
            traeger = [a for a, _l in unten.flaechen if em._innen(aussen.mean(axis=0), a)]
            assert traeger
            innen = em._abstaende(aussen, traeger[0], np.inf)          # positiv innerhalb der unteren Schicht
            assert innen.min() >= hoehe - 0.3


def test_kein_platz_oder_zu_niedrig():
    voll = _einsatz(breite=2, tiefe=1, werkzeuge=[Platzierung("a")])
    boden, _ = _boden(voll)
    assert not boden.schichten and "Kein Platz" in boden.hinweis
    flach = _einsatz(hoehe=1)
    boden, _ = _boden(flach)
    assert not boden.schichten and "zu niedrig" in boden.hinweis


def test_koerper_spart_volumen_und_bleibt_gueltig():
    e = _einsatz()
    voll = ez.einsatz_koerper(e, BIB).teil
    e.boden_sparen = True
    k = ez.einsatz_koerper(e, BIB)
    boden, _ = _boden(e)
    assert k.teil.is_valid and not k.warnungen
    assert voll.volume - k.teil.volume == pytest.approx(boden.volumen_mm3, rel=0.03)
    assert k.teil.volume < 0.9 * voll.volume
    # Decke: über dem Hohlraum bleibt Material bis zur Oberkante
    z_max = max(s.z1 for s in boden.schichten)
    assert k.teil.bounding_box().max.Z >= k.schale.oberkante_mm
    assert z_max <= k.schale.oberkante_mm - sb.HAUT_MM + 1e-6


def test_vorschau_ohne_hohlraum():
    e = _einsatz(boden_sparen=True)
    from werkzeugkontur import gridfinity as g
    with g.GEOMETRIE_SPERRE:
        gemerkt = ez.einsatz_koerper(e, BIB, bin_gemerkt=True).teil
    e.boden_sparen = False
    with g.GEOMETRIE_SPERRE:
        ohne = ez.einsatz_koerper(e, BIB, bin_gemerkt=True).teil
    assert gemerkt.volume == pytest.approx(ohne.volume, rel=1e-6)


def test_schalter_im_designer(ansicht):
    a = ansicht
    a.hinzufuegen("klotz")
    assert not a.schalter_boden_sparen.isChecked() and a.schalter_boden_sparen.text() == "sparen"
    a.eigenschaft_setzen("hoehe", 4)
    a.eigenschaft_setzen("breite", 3)
    a.schalter_boden_sparen.setChecked(True)
    assert a.einsatz.boden_sparen
    assert "cm³" in a.schalter_boden_sparen.text()
    schritt = a.rueckgaengig()
    assert schritt.name == "Boden sparen" and not a.einsatz.boden_sparen
    assert not a.schalter_boden_sparen.isChecked()
