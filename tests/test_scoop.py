# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 136 Spur B: Scoop im Bin mit Fächern (S51, S52a). Gerundete Rampe zwischen Fachboden und einer Fachwand.

Modell im `Faecherplan` (Feld, Datei, alte Dateien, Grenzen, Teilen, gleich teilen, Überstand), Füllkörper in Netzkern
und B-Rep (gleiche Geometrie, mit Lippe und in der Ecke), Farbschicht und Einlage ohne Rampe, Prüfung „liegt auf dem
Scoop“ (Zapfen, Form, Text), Stand-Schlüssel, Export und die Bedienung im Designer (Rechtsklick mit echten
Mausereignissen, Seite „Fach“, Radius-Dialog, Verlauf, Draufsicht)."""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import brep_dienst as bdienst
from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import faecher_elemente as fe
from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur import netzvergleich as nv
from werkzeugkontur import schubladenplan as sp

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _bin(breite=2, tiefe=2, x=2, y=2, hoehe=4, lippe=True, bodenart=em.BODEN_AUS, **mehr) -> em.Einsatz:
    e = em.Einsatz(breite=breite, tiefe=tiefe, hoehe=hoehe, lippe=lippe, **mehr)
    e.bodenart = bodenart
    em.faecher_gleich(e, x, y)
    return e


def _ids(e):
    return [f.id for f in e.faecher.felder()]


def _rampe(r: float, laenge: float) -> float:
    """Volumen einer Viertelkreis-Hohlkehle: Quadrat minus Viertelkreis, mal Länge."""
    return r * r * (1 - math.pi / 4) * laenge


# Modell

def test_scoop_im_feld_datei_und_alte_datei():
    e = _bin()
    f1, f2, f3, f4 = _ids(e)
    alt = e.nach_json()
    assert "scoop" not in str(alt)                                  # ohne Scoop schreibt der Plan nichts dazu
    # eine alte Datei liest unverändert: gleiche Daten, kein Scoop
    wieder = em.Einsatz.aus_json(alt)
    assert wieder.nach_json() == alt and not fc.hat_scoops(wieder.faecher)
    assert fc.scoop_setzen(e.faecher, f1, "vorne") == fc.Scoop("vorne", fc.SCOOP_STANDARD_MM)
    fc.scoop_setzen(e.faecher, f3, "rechts", 7.5)
    assert fc.scoop_setzen(e.faecher, f3, "hinten") == fc.Scoop("hinten", 7.5)    # Radius bleibt beim Wandwechsel
    assert fc.scoop_setzen(e.faecher, f2, "links", 1.0).radius_mm == fc.SCOOP_MIN_MM   # Eingabe ab 3 mm
    d = e.nach_json()
    wieder = em.Einsatz.aus_json(d)
    assert wieder.faecher == e.faecher and fc.scoop(wieder.faecher, f3) == fc.Scoop("hinten", 7.5)
    assert bdienst.stand_schluessel(e, {}) != bdienst.stand_schluessel(em.Einsatz.aus_json(alt), {})
    assert fc.scoop_setzen(e.faecher, f2, None) is None and fc.scoop(e.faecher, f2) is None
    # Unlesbares in der Datei: kein Scoop bzw. Standardradius, nie ein Fehler
    feld = e.faecher.feld(f4).feld
    feld.extra["scoop"] = {"wand": "oben", "radius_mm": 5}
    assert fc.scoop(e.faecher, f4) is None
    feld.extra["scoop"] = {"wand": "links", "radius_mm": "viel"}
    assert fc.scoop(e.faecher, f4) == fc.Scoop("links", fc.SCOOP_STANDARD_MM)
    assert fc.scoops_entfernen(e.faecher) == 3 and not fc.hat_scoops(e.faecher)
    with pytest.raises(ValueError):
        fc.scoop_setzen(e.faecher, f1, "oben")


def test_grenzen_hoehe_weite_und_entfallen():
    e = _bin(hoehe=3, lippe=True)
    f1 = _ids(e)[0]
    hoehe = fc.fachhoehe_mm(e)
    # Fachhöhe: Oberkante der Trennwände (mit Lippe 1 mm unter der Wandoberkante) über dem Fachboden
    assert hoehe == pytest.approx(3 * gm.HOEHENEINHEIT_MM - gm.TRENNWAND_UNTER_LIPPE_MM - fc.boden_z(e))
    ohne_lippe = _bin(hoehe=3, lippe=False)
    assert fc.fachhoehe_mm(ohne_lippe) == pytest.approx(hoehe + gm.TRENNWAND_UNTER_LIPPE_MM)
    fc.scoop_setzen(e.faecher, f1, "vorne", 50.0)
    (s,) = fc.scoops_aufloesen(e)
    bx, by = fc.fach_masse(e.faecher, f1)
    assert min(hoehe, by / 2) == hoehe                               # hier begrenzt die Höhe
    assert s.radius_mm == pytest.approx(hoehe) and s.grund == "hoehe" and s.gewuenscht_mm == 50.0
    text = fc.scoop_text(e, s)
    assert "begrenzt" in text and "höher als das Fach" in text
    # hoher Bin: die halbe Fachweite quer zur Wand begrenzt
    hoch = _bin(hoehe=10, x=2, y=4)
    f = _ids(hoch)[0]
    fc.scoop_setzen(hoch.faecher, f, "vorne", 50.0)
    (s,) = fc.scoops_aufloesen(hoch)
    assert s.radius_mm == pytest.approx(fc.fach_masse(hoch.faecher, f)[1] / 2) and s.grund == "weite"
    fc.scoop_setzen(hoch.faecher, f, "links", 50.0)                 # quer zur Wand zählt die andere Weite
    (s,) = fc.scoops_aufloesen(hoch)
    assert s.radius_mm == pytest.approx(fc.fach_masse(hoch.faecher, f)[0] / 2)
    # passt: kein Hinweis
    fc.scoop_setzen(hoch.faecher, f, "links", 10.0)
    (s,) = fc.scoops_aufloesen(hoch)
    assert s.radius_mm == 10.0 and s.grund is None and fc.scoop_text(hoch, s) is None
    # schmales Fach (Mindestfach 5 mm: lichte Weite 3,8 mm): unter 3 mm Radius entfällt der Scoop mit Hinweis
    schmal = _bin(x=1, y=1)
    plan = schmal.faecher
    wand = plan.teilen("f1", sp.Y, gm.FACH_MIN_MM)
    vorne = plan.wand(wand).wand.a.id
    assert fc.fach_masse(plan, vorne)[1] == pytest.approx(gm.FACH_MIN_MM - gm.TRENNWAND_MM / 2)
    fc.scoop_setzen(plan, vorne, "vorne")
    (s,) = fc.scoops_aufloesen(schmal)
    assert not s.wirksam and s.radius_mm == 0.0 and s.grund == "weite"
    assert fc.scoops_wirksam(schmal) == [] and fc.scoop_flaechen(schmal) == []
    assert "entfällt" in fc.scoop_text(schmal, s)
    assert s.flaeche.tiefe == pytest.approx(fc.fach_masse(plan, vorne)[1] / 2)   # die Draufsicht zeigt den Platz
    befunde = [b for b in em.pruefen(schmal, {}) if b.art == "scoop_begrenzt"]
    assert len(befunde) == 1 and befunde[0].fach_id == vorne


@pytest.mark.parametrize("wand, achse, behaelt", [
    ("vorne", sp.Y, "a"), ("hinten", sp.Y, "b"), ("links", sp.X, "a"), ("rechts", sp.X, "b"),
    ("vorne", sp.X, "beide"), ("links", sp.Y, "beide")])
def test_teilen_die_haelfte_an_der_scoop_wand_behaelt_ihn(wand, achse, behaelt):
    e = _bin(x=1, y=1)
    plan = e.faecher
    fc.scoop_setzen(plan, "f1", wand, 6.0)
    mitte = (plan.breite if achse == sp.X else plan.tiefe) / 2
    w = plan.wand(plan.teilen("f1", achse, mitte)).wand
    a, b = fc.scoop(plan, w.a.id), fc.scoop(plan, w.b.id)
    erwartet = fc.Scoop(wand, 6.0)
    assert (a, b) == {"a": (erwartet, None), "b": (None, erwartet), "beide": (erwartet, erwartet)}[behaelt]


def test_gleich_geteilt_und_ueberstand_mit_scoops():
    e = _bin(x=2, y=1)
    f1, f2 = _ids(e)
    fc.scoop_setzen(e.faecher, f2, "rechts")
    assert fc.gleich_geteilt(e.faecher) == (2, 1)                   # ein Scoop ist keine Wand von Hand
    # Überstand ändern: der gleich geteilte Plan wird neu geteilt, die Scoops bleiben an ihren Fächern
    alt = fc.innenraum(e)
    e.ueberstand = {"rechts": 10.0}
    neu = fc.plan_verschieben(e.faecher, alt, fc.innenraum(e))
    assert fc.scoop(neu, f2) == fc.Scoop("rechts", fc.SCOOP_STANDARD_MM) and fc.scoop(neu, f1) is None


# Geometrie

def _vergleich(e):
    k = nk.netzkern_koerper(e, {}, farben=False)
    assert not k.warnungen and k.teil.status() == m3.Error.NoError and len(k.teil.decompose()) == 1
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=False)
        assert not ref.warnungen and ref.teil.is_valid
        v_brep = float(ref.teil.volume)
        brep = nv.brep_manifold(ref.teil, 0.02)
    assert abs(k.teil.volume() - v_brep) / v_brep < 0.002
    h = nv.hausdorff(k.teil, brep, k.schale.oberkante_mm, 0.0, anzahl=20000, kante_mm=1.0)
    for richtung, werte in h.items():
        assert werte["p999"] < 0.05, (richtung, werte)
    return k, ref


@pytest.mark.parametrize("lippe", [True, False])
def test_netzkern_wie_brep_mit_scoops_an_allen_waenden(lippe):
    """Vier Fächer, vier Wände: an der Außenwand in der Ecke (Eckradius), an Trennwänden, mit und ohne Lippe."""
    e = _bin(x=2, y=2, hoehe=4, lippe=lippe)
    ohne = nk.netzkern_koerper(e, {}, farben=False).teil.volume()
    f1, f2, f3, f4 = _ids(e)                    # vorne links, hinten links, vorne rechts, hinten rechts
    fc.scoop_setzen(e.faecher, f1, "vorne")
    fc.scoop_setzen(e.faecher, f2, "rechts", 6.0)                   # an der Trennwand
    fc.scoop_setzen(e.faecher, f3, "links", 8.0)                    # an der Trennwand
    fc.scoop_setzen(e.faecher, f4, "hinten", 12.0)
    k, _ref = _vergleich(e)
    erwartet = 0.0
    for s in fc.scoops_wirksam(e):
        laenge = s.flaeche.breite if s.wand in ("vorne", "hinten") else s.flaeche.tiefe
        erwartet += _rampe(s.radius_mm, laenge)
    # in den Ecken des Innenraums fehlt etwas Rampe (dort ist schon die Rundung), sonst die volle Hohlkehle
    assert 0.97 * erwartet < k.teil.volume() - ohne < erwartet


def test_querschnitt_ist_ein_viertelkreis():
    """Schnitt quer durch die Rampe in der Mitte des Fachs: Höhe der Oberfläche über dem Boden wie der Kreis."""
    e = _bin(x=1, y=1, hoehe=6)
    fc.scoop_setzen(e.faecher, "f1", "vorne", 15.0)
    (s,) = fc.scoops_wirksam(e)
    k = nk.netzkern_koerper(e, {}, farben=False).teil
    boden, r, y0 = fc.boden_z(e), s.radius_mm, s.wandflaeche
    x = (s.flaeche.x0 + s.flaeche.x1) / 2
    for d in (1.0, 4.0, 7.5, 12.0):
        soll = boden + r - math.sqrt(r * r - (r - (d - 0.1)) ** 2)     # die wandnahe Kante des Stabs ist am höchsten
        # dünner Stab senkrecht an der Stelle d vor der Wand: geschnitten mit dem Körper reicht er bis zur Rampe
        stab = m3.Manifold.cube((0.2, 0.2, r + 3.0)).translate((x - 0.1, y0 + d - 0.1, boden - 0.5))
        oben = (k ^ stab).bounding_box()[5]
        assert oben == pytest.approx(soll, abs=0.15), d


def test_farbschicht_mitgedruckt_nicht_unter_der_rampe():
    e = _bin(x=2, y=1, hoehe=3, bodenart=em.BODEN_ZWEIFARBIG)
    f1, f2 = _ids(e)
    fc.scoop_setzen(e.faecher, f1, "vorne")
    fc.scoop_setzen(e.faecher, f2, "links", 6.0)
    k = nk.netzkern_koerper(e, {}, farben=None)
    assert k.farbe is not None and not k.warnungen
    z0, z1 = fc.farbschicht_z(e)
    for s in fc.scoops_wirksam(e):
        r = s.flaeche
        unter = m3.Manifold.cube((r.breite - 0.4, r.tiefe - 0.4, z1 - z0 + 0.2)).translate(
            (r.x0 + 0.2, r.y0 + 0.2, z0 - 0.1))
        assert (k.farbe ^ unter).volume() < 1e-6                     # keine Farbe unter der Rampe
        assert (k.grund ^ unter).volume() == pytest.approx(unter.volume(), rel=0.02)   # dort ist Grundfarbe
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=None)
    assert not b.warnungen
    assert float(b.farbe.volume) == pytest.approx(k.farbe.volume(), rel=5e-3)
    assert float(b.grund.volume) == pytest.approx(k.grund.volume(), rel=5e-3)


def test_einlage_endet_am_fuss_der_rampe_und_bleibt_flach():
    from werkzeugkontur import einlage as el
    e = _bin(x=2, y=1, hoehe=3, bodenart=em.BODEN_EINLAGE)
    f1, f2 = _ids(e)
    fc.scoop_setzen(e.faecher, f1, "vorne")
    fc.scoop_setzen(e.faecher, f2, "links", 6.0)
    e.zapfen = el.zapfen_automatisch(e, {})
    rampen = fc.scoop_flaechen(e)
    assert e.zapfen and not any(em._kreis_trifft(em._kreisproben(np.array([p]), 1.0)[0], r)
                                for p in e.zapfen for r in rampen)
    n = nk.netzkern_koerper(e, {}, farben=False, einlagen=True)
    assert not n.warnungen and len(n.einlagen) == 2 and all(z.wirksam for z in n.zapfen)
    z0, z1 = fc.farbschicht_z(e)
    for s in fc.scoops_wirksam(e):
        r = s.koerper
        unter = m3.Manifold.cube((r.breite, r.tiefe, z1 - z0)).translate((r.x0, r.y0, z0))
        for x in n.einlagen:                                         # keine Einlage unter der Rampe
            assert (x ^ unter).volume() < 1e-6
            assert x.bounding_box()[5] == pytest.approx(z1, abs=1e-4)  # flach, Oberkante am Fachboden
        # unter der Rampe ist der Bin voll (keine Vertiefung, kein Hohlraum)
        drin = m3.CrossSection.square((r.breite, r.tiefe)).translate((r.x0, r.y0)) ^ nk._faecher_querschnitt(e)[1]
        voll = nk._prisma(drin, z0, z1)
        assert voll.volume() > 0 and (n.teil ^ voll).volume() == pytest.approx(voll.volume(), rel=1e-4)
    b = ez.einsatz_koerper(e, {}, UNBEGRENZT, farben=False, einlagen=True)
    assert not b.warnungen
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=5e-3)
    assert sorted(x.volume for x in b.einlagen) == pytest.approx(sorted(x.volume() for x in n.einlagen), rel=5e-3)


def test_export_3mf_stl_step(tmp_path):
    from werkzeugkontur import drucken as dr
    from werkzeugkontur import drucker as drk
    from werkzeugkontur import netzdatei as nd
    e = _bin(x=2, y=1, hoehe=3)
    fc.scoop_setzen(e.faecher, _ids(e)[0], "vorne")
    k = nk.einsatz_netz(e, {})
    ohne = nk.einsatz_netz(_bin(x=2, y=1, hoehe=3), {})
    assert k.teil.is_valid and k.teil.volume > ohne.teil.volume + 100
    assert nd.stl_schreiben(k.teil, tmp_path / "bin.stl").stat().st_size > 0
    druck = dr.einsatz_3mf_schreiben(e, {}, drk.H2D_EIN, "Bin", tmp_path / "bin.3mf")
    assert druck.koerper.teil.is_valid and (tmp_path / "bin.3mf").stat().st_size > 0
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(e, {}, UNBEGRENZT, farben=False)
        pfad = g.step_schreiben(b.teil, tmp_path / "bin.step")
    assert pfad.stat().st_size > 0


def test_kern_stand_erhoeht():
    assert tuple(int(t) for t in bdienst.KERN_STAND.split(".")) >= (136, 2)


# Prüfung „liegt auf dem Scoop“

def test_scoop_flaechen_in_bin_koordinaten():
    e = _bin(x=2, y=1, hoehe=4, ueberstand={"rechts": 10.0})
    f1, f2 = _ids(e)
    fc.scoop_setzen(e.faecher, f2, "rechts", 8.0)
    (p,) = fc.scoop_flaechen(e)
    raum = fc.innenraum(e)
    assert p.shape == (4, 2)
    assert p[:, 0].max() == pytest.approx(raum.x1) and p[:, 0].min() == pytest.approx(raum.x1 - 8.0)
    assert p[:, 1].min() == pytest.approx(raum.y0) and p[:, 1].max() == pytest.approx(raum.y1)
    assert list(fc.scoop_flaechen_je_fach(e)) == [f2]


def test_zapfen_auf_der_rampe_entfaellt_mit_grund():
    e = _bin(x=1, y=1, hoehe=3, bodenart=em.BODEN_EINLAGE)
    fc.scoop_setzen(e.faecher, "f1", "vorne", 10.0)
    raum = fc.innenraum(e)
    auf, neben = (-21.0, raum.y0 + 5.0), (-21.0, -21.0)
    z = em.zapfen_pruefen(e, [auf, neben], [])
    assert [x.grund for x in z] == ["scoop", None]
    e.zapfen = [auf, neben]
    befunde = [b for b in em.pruefen(e, {}) if b.art == "zapfen"]
    assert [b.zapfen_index for b in befunde] == [0] and "Scoop" in befunde[0].text
    # die Fläche der Farbschicht (Zapfen „knapp“, Einlage) spart den Füllkörper aus
    assert not em._faecher_innen(e, np.array([auf]))[0] and em._faecher_innen(e, np.array([neben]))[0]


def _scoop_rot(e):
    return [b for b in em.pruefen(e, {}) if b.art == "scoop"]


def test_form_und_text_auf_der_rampe_rot():
    """Seit dem Merge (Block 136) meldet die Lageprüfung im Fach (`faecher_elemente.lage_pruefen`, Grund `SCOOP`)
    Elemente auf der Rampe; `scoop_befunde` meldet nur noch begrenzte Scoops, kein Element doppelt."""
    e = _bin(x=1, y=1, hoehe=4)
    fc.scoop_setzen(e.faecher, "f1", "vorne", 10.0)
    raum = fc.innenraum(e)
    em.form_anlegen(e, {}, em.FORM_KREIS, (0.0, raum.y0 + 4.0), 6.0)           # auf der Rampe
    em.form_anlegen(e, {}, em.FORM_RECHTECK, (0.0, 0.0), 8.0, 8.0)            # mitten im Fach
    em.text_anlegen(e, {}, (-20.0, raum.y0 + 8.0), "AB")                      # ragt auf die Rampe
    rote = _scoop_rot(e)
    assert len(rote) == 2
    assert {b.form_id for b in rote if b.form_id} == {e.formen[0].id}
    assert {b.beschriftung_id for b in rote if b.beschriftung_id} == {e.beschriftungen[0].id}
    assert all("liegt auf einem Scoop" in b.text for b in rote)
    assert em.scoop_befunde(e) == []
    # auf der Rampe nicht gebaut, der Text ohne Ebene
    assert [f.id for f in em.fach_formen_gebaut(e, [])] == [e.formen[1].id]
    (x,) = em.beschriftungen_aufloesen(e, [])
    assert x.ebene_mm is None and x.grund == "fach_scoop" and em.ebene_text(x) == "keine Ebene (auf einem Scoop)"
    # Text von der Rampe geschoben: nicht mehr rot
    e.beschriftungen[0].y_mm = 0.0
    assert len(_scoop_rot(e)) == 1
    fc.scoop_setzen(e.faecher, "f1", None)
    assert _scoop_rot(e) == []


def test_flaeche_im_rechteck():
    a = np.array([(0, 0), (10, 0), (10, 10), (0, 10)], float)
    assert em.flaeche_im_rechteck(a, 5, 5, 20, 20) == pytest.approx(25.0)
    assert em.flaeche_im_rechteck(a, 0, 0, 10, 10) == pytest.approx(100.0)          # deckungsgleich
    assert em.flaeche_im_rechteck(a, 10, 0, 20, 10) == 0.0                           # nur die Kante gemeinsam
    assert em.flaeche_im_rechteck(a, 20, 0, 30, 10) == 0.0
    assert em.flaeche_im_rechteck(a, -5, 4, 15, 6) == pytest.approx(20.0)            # Kanten kreuzen sich
    l_form = np.array([(0, 0), (10, 0), (10, 2), (2, 2), (2, 10), (0, 10)], float)
    assert em.flaeche_im_rechteck(l_form, 5, 5, 8, 8) == 0.0                          # in der Bucht


@pytest.mark.parametrize("wand", ["vorne", "hinten", "links", "rechts"])
def test_buendige_und_deckungsgleiche_elemente_auf_der_rampe(wand):
    """Fable 30.11.2026: bündig an der Scoop-Wand, über die volle Fachbreite, deckungsgleich mit der Rampe: rot.
    Berühren am Rampenfuß nicht (Spalt 0 und +0,001 mm), 0,001 mm darauf schon."""
    e = _bin(x=1, y=1, hoehe=4)
    fc.scoop_setzen(e.faecher, "f1", wand, 10.0)
    (s,) = fc.scoops_wirksam(e)
    f = s.flaeche
    laengs = wand in ("vorne", "hinten")

    def rot(mitte, b, l, rand_erlaubt=False):
        e.formen = []
        em.form_anlegen(e, {}, em.FORM_RECHTECK, mitte, b, l)
        # rot: auf der Rampe; nur deckungsgleich (bis in die Ecken des Innenraums) schon „reicht über das Fach“
        (f,) = em.formen_aufloesen(e, [])
        assert f.fach_grund in ((fe.SCOOP, fe.RAND, None) if rand_erlaubt else (fe.SCOOP, None)), f.fach_grund
        return f.fach_grund is not None
    # am Fuß der Rampe: 8 × 8 dahinter mit Spalt
    for spalt, erwartet in ((0.0, False), (0.001, False), (-0.001, True), (-0.01, True)):
        d = 4.0 + spalt
        mitte = {"vorne": (0.0, f.y1 + d), "hinten": (0.0, f.y0 - d), "links": (f.x1 + d, 0.0),
                 "rechts": (f.x0 - d, 0.0)}[wand]
        assert rot(mitte, 8.0, 8.0) == erwartet, spalt
    c = ((f.x0 + f.x1) / 2, (f.y0 + f.y1) / 2)
    assert rot(c, 12.0, 10.0) if laengs else rot(c, 10.0, 12.0)                          # bündig an Wand und Fuß
    assert rot(c, f.breite, f.tiefe, rand_erlaubt=True)                                    # deckungsgleich
    assert rot(c, f.breite, 4.0) if laengs else rot(c, 4.0, f.tiefe)                       # volle Fachbreite, mitten


def test_wand_entfernen_uebernimmt_den_scoop_dessen_wand_steht():
    """Fable 30.11.2026: Bin 2 × 2, Scoop hinten im Fach hinten links, Wand zum vorderen Fach entfernen."""
    e = _bin(x=2, y=2)
    plan = e.faecher
    vorne_links, hinten_links = _ids(e)[:2]
    wand = next(w for w in plan.waende() if w.wand.achse == sp.Y and w.rechteck.x0 < 1)
    # vorne links bleibt (bei Gleichstand Seite a); sein Scoop an der entfernten Wand fällt weg
    fc.scoop_setzen(plan, hinten_links, "hinten")
    fc.scoop_setzen(plan, vorne_links, "hinten", 6.0)
    assert fc.waende_entfernen(plan, [wand.id]) == 1
    (bleibt,) = [f.id for f in plan.felder() if f.rechteck.x0 < 1]
    assert fc.scoop(plan, bleibt) == fc.Scoop("hinten", fc.SCOOP_STANDARD_MM)
    # zwei Scoops an stehenden Wänden: das bleibende Fach behält seinen, der andere geht verloren
    e = _bin(x=2, y=2)
    plan = e.faecher
    vorne_links, hinten_links = _ids(e)[:2]
    wand = next(w for w in plan.waende() if w.wand.achse == sp.Y and w.rechteck.x0 < 1)
    fc.scoop_setzen(plan, hinten_links, "hinten")
    fc.scoop_setzen(plan, vorne_links, "links", 6.0)
    assert fc.waende_entfernen(plan, [wand.id]) == 1
    assert fc.scoop(plan, vorne_links) == fc.Scoop("links", 6.0)


def test_ueberstand_weniger_gleiche_faecher_behaelt_scoops_mit_kennung():
    """Fable 30.11.2026: Überstand kleiner, statt 8 passen nur 7 gleiche Fächer: Scoops der Fächer, deren Kennung es
    noch gibt, bleiben; die übrigen nennt ein Hinweis."""
    alt = sp.Rechteck(0.0, 0.0, 49.1, 39.1)
    neu_raum = sp.Rechteck(0.0, 0.0, 39.1, 39.1)
    plan = fc.gleich_teilen(alt.breite, alt.tiefe, 8, 1)
    ids = [f.id for f in plan.felder()]
    for i in ids:
        fc.scoop_setzen(plan, i, "vorne", 3.0)
    neu = fc.plan_verschieben(plan, alt, neu_raum)
    neue_ids = [f.id for f in neu.felder()]
    assert len(neue_ids) < 8
    assert [i for i in neue_ids if fc.scoop(neu, i) is not None] == [i for i in neue_ids if i in ids]
    weg = len([i for i in ids if i not in neue_ids])
    assert weg >= 1 and any(f"{weg} Scoop" in h for h in neu.hinweise)


# Designer

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from werkzeugkontur import pipeline  # noqa: E402
from werkzeugkontur.bibliothek import Bibliothek  # noqa: E402
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster  # noqa: E402
from werkzeugkontur.gui_einsatz import ScoopItem  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1440, 900)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: pytest.fail(f"Rückfrage unerwartet: {_text}")
    a.scoop_radius_abfrage = lambda *_a: pytest.fail("Radius-Dialog unerwartet")
    app.processEvents()
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster):
    a = fenster.einsatz_ansicht
    a.standardbin_neu({"breite": 2, "tiefe": 2, "hoehe": 4, "faecher_x": 2, "faecher_y": 2}, fragen=False)
    assert a.einsatz.faecher is not None
    QApplication.processEvents()
    return a


def _maus(v, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    e = QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)), knopf, gedrueckt, tasten)
    QApplication.sendEvent(v.viewport(), e)


def _rechtsklick(v, punkt):
    punkt = QPointF(punkt).toPoint()
    QTest.mousePress(v.viewport(), Qt.RightButton, Qt.NoModifier, punkt)
    QTest.mouseRelease(v.viewport(), Qt.RightButton, Qt.NoModifier, punkt)
    QApplication.processEvents()


def _klick(v, punkt):
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, gedrueckt=Qt.NoButton)
    QApplication.processEvents()


def _schritte(a):
    return [s.name for s in a.verlauf._zurueck]


def test_rechtsklick_ins_fach_setzt_scoop_mit_verlauf(ansicht):
    a = ansicht
    v = a.draufsicht
    f1 = _ids(a.einsatz)[0]
    gewaehlt = []
    a.menue_abfrage = lambda texte: gewaehlt.append(texte) or "Scoop › Scoop vorne"
    _rechtsklick(v, v.fach_punkt(f1))
    texte = gewaehlt[0]
    assert {"Scoop › Scoop vorne", "Scoop › Scoop hinten", "Scoop › Scoop links", "Scoop › Scoop rechts",
            "Scoop › Kein Scoop", "Scoop › Radius …"} <= set(texte)
    assert a.fach_gewaehlt == f1
    assert fc.scoop(a.einsatz.faecher, f1) == fc.Scoop("vorne", 10.0) and _schritte(a)[-1] == "Scoop ändern"
    assert isinstance(v.scoop_items.get(f1), ScoopItem) and v.scoop_items[f1].gewaehlt
    # im Menü ist die gewählte Wand abgehakt, „Radius …“ frei
    a.menue_aktionen(("fach", f1))
    assert a.aktion_scoop_wand["vorne"].isChecked() and not a.aktion_scoop_aus.isChecked()
    assert a.aktion_scoop_radius.isEnabled()
    # Klick auf die Rampe wählt das Fach
    a.fach_waehlen(None)
    _klick(v, v.scoop_punkt(f1))
    assert a.fach_gewaehlt == f1
    # Radius über den Dialog, zu groß: begrenzt mit gelbem Hinweis
    a.scoop_radius_abfrage = lambda titel, text, wert, von, bis: 80.0
    a.menue_abfrage = lambda texte: "Scoop › Radius …"
    _rechtsklick(v, v.fach_punkt(f1))
    assert fc.scoop(a.einsatz.faecher, f1).radius_mm == 80.0
    assert a.label_scoop_hinweis.isVisibleTo(a.seite_auswahl) and "begrenzt" in a.label_scoop_hinweis.text()
    assert any(b.art == "scoop_begrenzt" and b.fach_id == f1 for b in a.befunde)
    # Rückgängig und Wiederholen
    a.rueckgaengig()
    assert fc.scoop(a.einsatz.faecher, f1).radius_mm == 10.0
    a.rueckgaengig()
    assert fc.scoop(a.einsatz.faecher, f1) is None and f1 not in v.scoop_items
    a.wiederholen()
    assert fc.scoop(a.einsatz.faecher, f1) == fc.Scoop("vorne", 10.0) and f1 in v.scoop_items
    # abschalten über das Menü
    a.menue_abfrage = lambda texte: "Scoop › Kein Scoop"
    _rechtsklick(v, v.fach_punkt(f1))
    assert fc.scoop(a.einsatz.faecher, f1) is None


def test_seite_fach_waehlt_wand_und_radius(ansicht):
    a = ansicht
    f2 = _ids(a.einsatz)[1]
    a.fach_waehlen(f2)
    a._reiter_zeigen(1)
    assert a.scoop_bereich.isVisibleTo(a.seite_auswahl) and not a.feld_scoop_radius.isEnabled()
    k = a.auswahl_scoop
    k.setCurrentIndex(k.findData("rechts"))
    assert fc.scoop(a.einsatz.faecher, f2) == fc.Scoop("rechts", 10.0) and a.feld_scoop_radius.isEnabled()
    n = len(_schritte(a))
    a.feld_scoop_radius.setValue(6.0)
    a.feld_scoop_radius.setValue(6.5)                 # Pfeil- oder Radschritte: ein Schritt im Verlauf
    assert fc.scoop(a.einsatz.faecher, f2) == fc.Scoop("rechts", 6.5)
    assert len(_schritte(a)) == n + 1 and _schritte(a)[-2:] == ["Scoop ändern", "Scoop ändern"]
    a.rueckgaengig()
    assert fc.scoop(a.einsatz.faecher, f2) == fc.Scoop("rechts", 10.0)
    a.wiederholen()
    k.setCurrentIndex(0)
    assert fc.scoop(a.einsatz.faecher, f2) is None
    # eine Wand gewählt: keine Zeile Scoop
    a.wand_waehlen(a.einsatz.faecher.waende()[0].id)
    assert not a.scoop_bereich.isVisibleTo(a.seite_auswahl)


def test_teilen_und_gleich_teilen_im_designer(ansicht):
    a = ansicht
    f1 = _ids(a.einsatz)[0]
    assert a.scoop_setzen("hinten", fach=f1)
    r = a.einsatz.faecher.feld(f1).rechteck
    wand = a.wand_teilen(f1, sp.Y, (r.y0 + r.y1) / 2)
    w = a.einsatz.faecher.wand(wand).wand
    assert fc.scoop(a.einsatz.faecher, w.a.id) is None and fc.scoop(a.einsatz.faecher, w.b.id).wand == "hinten"
    # „Gleich teilen …“ nach Wänden von Hand: eine Rückfrage, die die Scoops nennt; danach keine Scoops
    fragen = []
    a.rueckfrage = lambda titel, text: fragen.append(text) or True
    assert a.faecher_gleich_teilen(2, 2)
    assert len(fragen) == 1 and "Scoops fallen dabei weg" in fragen[0] and not fc.hat_scoops(a.einsatz.faecher)
    # gleich geteilt, aber mit Scoop: eigene Rückfrage
    a.scoop_setzen("links", fach=_ids(a.einsatz)[0])
    fragen.clear()
    assert a.faecher_gleich_teilen(3, 2)
    assert len(fragen) == 1 and "Scoops fallen dabei weg" in fragen[0] and not fc.hat_scoops(a.einsatz.faecher)
    a.rueckfrage = lambda titel, text: False
    a.scoop_setzen("links", fach=_ids(a.einsatz)[0])
    assert not a.faecher_gleich_teilen(2, 2) and fc.hat_scoops(a.einsatz.faecher)


def test_vorschau_und_draufsicht_folgen_dem_scoop(ansicht):
    a = ansicht
    f1 = _ids(a.einsatz)[0]
    schluessel = a.stand_schluessel()
    a.scoop_setzen("vorne", fach=f1)
    assert a.stand_schluessel() != schluessel
    # beim Ziehen einer Wand wandert die Rampe mit (Draufsicht aus dem Plan der Vorschau)
    v = a.draufsicht
    vorher = v.scoop_items[f1].rechteck
    wand = next(w for w in a.einsatz.faecher.waende() if w.wand.achse == sp.X)
    assert a.waende_verschieben([wand.id], wand.wand.pos + 8.0)
    assert v.scoop_items[f1].rechteck.width() == pytest.approx(vorher.width() + 8.0, abs=0.05)


def test_zapfen_auf_der_rampe_setzt_nichts(ansicht):
    a = ansicht
    f1 = _ids(a.einsatz)[0]
    k = a.auswahl_farbboden
    k.setCurrentIndex(k.findData("einlage"))
    k.activated.emit(k.currentIndex())
    QApplication.processEvents()
    a.scoop_setzen("vorne", fach=f1)
    (p,) = fc.scoop_flaechen(a.einsatz)
    mitte = tuple(p.mean(axis=0))
    assert a.zapfen_setzen(mitte) is None and a.einsatz.zapfen == []
    a.einsatz.zapfen.append(mitte)                  # z. B. aus einer älteren Datei: rot gestrichelt mit Grund
    a._anzeigen()
    assert a.zapfen_items[0].rot
    assert any(b.art == "zapfen" and "Scoop" in b.text for b in a.befunde)


@pytest.mark.parametrize("art", [em.BODEN_ZWEIFARBIG, em.BODEN_EINLAGE])
def test_vorschau_farbe_nur_im_fachboden_nicht_auf_der_rampe(art):
    """3D-Vorschau (Netzkern wie im Designer): Dreiecke der zweiten Farbe liegen nur in der Farbschicht unter dem
    Fachboden und nie im Grundriss einer Rampe."""
    e = _bin(x=2, y=1, hoehe=3, bodenart=art)
    f1, f2 = _ids(e)
    fc.scoop_setzen(e.faecher, f1, "vorne")
    fc.scoop_setzen(e.faecher, f2, "links", 6.0)
    v = nk.vorschau_netz_manifold(e, {})
    netz = v.netz
    assert netz.farbig is not None and netz.farbig.any() and not v.warnungen
    z0, z1 = fc.farbschicht_z(e)
    ecken = np.asarray(netz.ecken)[np.asarray(netz.dreiecke)[np.asarray(netz.farbig)]]     # (n, 3, 3)
    assert ecken[:, :, 2].max() <= z1 + 1e-3 and ecken[:, :, 2].min() >= z0 - em.ZAPFEN_HOEHE_MM - 1e-3
    mitten = ecken.mean(axis=1)
    for s in fc.scoops_wirksam(e):
        r = s.koerper
        drin = (mitten[:, 0] > r.x0 + 0.05) & (mitten[:, 0] < r.x1 - 0.05) & (mitten[:, 1] > r.y0 + 0.05) & (
            mitten[:, 1] < r.y1 - 0.05)
        assert not drin.any()


def test_wand_entfernen_nennt_verlorene_scoops(ansicht):
    a = ansicht
    plan = a.einsatz.faecher
    vorne_links, hinten_links = _ids(a.einsatz)[:2]
    a.scoop_setzen("vorne", fach=hinten_links)        # an der Wand, die gleich wegfällt
    meldungen = []
    a._melden = lambda text, *_a, **_k: meldungen.append(text)
    wand = next(w for w in plan.waende() if w.wand.achse == sp.Y and w.rechteck.x0 < 1)
    assert a.wand_entfernen([wand.id])
    assert "1 Scoop fällt dabei weg" in meldungen[-1] and not fc.hat_scoops(a.einsatz.faecher)
