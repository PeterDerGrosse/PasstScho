# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 131 (S99 bis S101): Farbboden als Einlage, Zapfen, Label separat.

Volumen und Lage im Netzkern, Netzkern gegen B-Rep, Drucklage, Prüfung der Zapfen, Optionen und Datei.
"""

import math
from dataclasses import replace

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einlage as el
from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur import optionen as op
from werkzeugkontur import sparboden as sb
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _mit_bogen() -> Kontur:
    return Kontur([Segment((0.0, 0.0), (40.0, 0.0)), Segment((40.0, 0.0), (40.0, 16.0), 1.0),
                   Segment((40.0, 16.0), (0.0, 16.0)), Segment((0.0, 16.0), (0.0, 0.0))])


def _stab(art=em.BODEN_EINLAGE, zapfen=()):
    """Gedrehter Stab mit Bogen (asymmetrisch), 2 × 1, Fase."""
    bib = {"stab": Eintrag("Stab", _mit_bogen(), hoehe_mm=8.0, kennung="stab")}
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.8,
                   werkzeuge=[em.Platzierung("stab", 0.0, 0.0, drehung_grad=10.0)])
    e.bodenart = art
    e.zapfen = list(zapfen)
    return e, bib


ZAPFEN = [(-10.0, 0.0), (15.0, 2.0)]


def _bohrung_mm3(e) -> float:
    return math.pi * em.bohrung_radius(e) ** 2 * em.BOHRUNG_TIEFE_MM


def _zapfen_mm3() -> float:
    return math.pi * (em.ZAPFEN_DURCHMESSER_MM / 2) ** 2 * em.ZAPFEN_HOEHE_MM


# Optionen und globale Einstellung

def test_optionen_migration_und_speichern(tmp_path):
    alt, _ = op.laden({"boden_farbig": True, "farbschicht_mm": 0.8}, tmp_path)
    assert alt.bodenart == em.BODEN_ZWEIFARBIG and alt.boden_farbig and not alt.boden_einlage
    aus, _ = op.laden({"boden_farbig": "ja"}, tmp_path)
    assert aus.bodenart == em.BODEN_AUS and aus.einlage_spiel_mm == em.EINLAGE_SPIEL_MM
    neu, _ = op.laden({"boden_farbig": False, "farbboden": "einlage", "einlage_spiel_mm": 0.9}, tmp_path)
    assert neu.bodenart == em.BODEN_EINLAGE and not neu.boden_farbig and neu.einlage_spiel_mm == 0.5
    # Widerspruch (ältere Version hat nur das Kästchen umgestellt): das Kästchen gewinnt
    an, _ = op.laden({"boden_farbig": True, "farbboden": "einlage"}, tmp_path)
    assert an.bodenart == em.BODEN_ZWEIFARBIG
    ab, _ = op.laden({"boden_farbig": False, "farbboden": "zweifarbig"}, tmp_path)
    assert ab.bodenart == em.BODEN_AUS
    unbekannt, _ = op.laden({"farbboden": "bunt", "einlage_spiel_mm": "x"}, tmp_path)
    assert unbekannt.bodenart == em.BODEN_AUS and unbekannt.einlage_spiel_mm == em.EINLAGE_SPIEL_MM
    extra = {}
    op.schreiben(replace(neu.mit_bodenart(em.BODEN_EINLAGE), hauptordner=tmp_path, einlage_spiel_mm=0.2), extra)
    # die alte Fassung liest nur das Kästchen: Einlage ist dort „aus“
    assert extra["farbboden"] == "einlage" and extra["boden_farbig"] is False and extra["einlage_spiel_mm"] == 0.2
    wieder, _ = op.laden(extra, tmp_path)
    assert wieder.bodenart == em.BODEN_EINLAGE and wieder.einlage_spiel_mm == 0.2
    op.schreiben(replace(wieder.mit_bodenart(True), hauptordner=tmp_path), extra)
    assert extra["farbboden"] == "zweifarbig" and extra["boden_farbig"] is True


def test_farbvorgaben_einlage_auf_jedem_drucker():
    em.farbvorgaben_setzen(em.BODEN_EINLAGE, 0.8, drucker_zweifarbig=False, einlage_spiel_mm=0.2)
    e = em.Einsatz()
    assert e.bodenart == em.BODEN_EINLAGE and e.boden_einlage and not e.boden_farbig
    assert e.farbschicht_vorhanden and not e.zweifarbig and e.einlage_spiel_mm == 0.2 and e.farbschicht_mm == 0.8
    em.farbvorgaben_setzen(em.BODEN_ZWEIFARBIG, drucker_zweifarbig=False)
    assert em.Einsatz().bodenart == em.BODEN_AUS                      # mitgedruckt nur zweifarbig
    em.farbvorgaben_setzen(True)                                      # Wahrheitswert wie bis Block 130
    assert em.Einsatz().bodenart == em.BODEN_ZWEIFARBIG and em.Einsatz().einlage_spiel_mm == em.EINLAGE_SPIEL_MM
    geladen = em.Einsatz.aus_json(em.Einsatz().nach_json())
    assert geladen.boden_farbig and "farbboden" not in em.Einsatz().nach_json()
    em.farbvorgaben_setzen(em.BODEN_EINLAGE)
    e = em.Einsatz(boden_farbig=True)
    em.farbvorgaben_anwenden(e)
    assert e.bodenart == em.BODEN_EINLAGE


def test_einfarbiger_drucker_behaelt_die_einlage():
    e, _bib = _stab()
    neu, hinweise = drucken.fuer_drucker(e, dr.PRUSA_MK3S)
    assert neu.boden_einlage and neu.farbschicht_vorhanden
    assert tx_nicht_in(hinweise, "druckauftrag.hinweis.einfarbig_boden")


def tx_nicht_in(hinweise, schluessel) -> bool:
    from werkzeugkontur.sprache import tx
    return all(h != tx(schluessel, drucker=dr.PRUSA_MK3S.anzeige) for h in hinweise)


# Datei und Vorgaben

def test_zapfen_und_label_speichern_und_laden():
    e, _bib = _stab(zapfen=[(1.23456, -2.0), (3, 4)])
    e.label_separat = True
    d = e.nach_json()
    assert d["zapfen"] == [[1.235, -2.0], [3.0, 4.0]] and d["label_separat"] is True
    assert "boden_einlage" not in d and "farbboden" not in d and "einlage_spiel_mm" not in d   # global, nicht gespeichert
    a = em.Einsatz.aus_json(d)
    assert a.zapfen == [(1.235, -2.0), (3.0, 4.0)] and a.label_separat
    leer = em.Einsatz().nach_json()
    assert "zapfen" not in leer and "label_separat" not in leer
    alt = em.Einsatz.aus_json({"format": 1, "breite": 1, "tiefe": 1})
    assert alt.zapfen == [] and not alt.label_separat
    kaputt = em.Einsatz.aus_json({"format": 1, "zapfen": [[1, 2], [1], "x", [True, 2], [math.nan, 1], [5, 6.5]],
                                  "label_separat": "ja"})
    assert kaputt.zapfen == [(1.0, 2.0), (5.0, 6.5)] and not kaputt.label_separat
    assert em.zapfen_aus_json("viele") == []


def test_label_separat_in_den_einsatz_vorgaben():
    quelle = em.Einsatz(label_separat=True)
    v = em.einsatz_vorgaben_aus(quelle)
    assert v["label_separat"] is True and "label_separat" in em.EINSATZ_VORGABE_FELDER
    assert dict(em.EINSATZ_VORGABE_ZEILEN)["label_separat"] == ("label_separat",)      # eigene Zeile (Spur B)
    assert em.einsatz_vorgaben_pruefen({"label_separat": 1}) == {}
    em.einsatz_vorgaben_setzen(v)
    assert em.einsatz_neu().label_separat
    em.einsatz_vorgaben_setzen({})
    assert not em.einsatz_neu().label_separat


def test_groesse_anpassen_rueckt_zapfen_mit():
    bib = {"k": Eintrag("K", _rechteck(30, 10), hoehe_mm=5.0, kennung="k")}
    e = em.Einsatz(breite=3, tiefe=1, groesse_automatisch=True, werkzeuge=[em.Platzierung("k", 30.0, 0.0)],
                   zapfen=[(30.0, 0.0)])
    assert em.groesse_anpassen(e, bib)
    p = e.werkzeuge[0]
    assert e.zapfen == [(p.x_mm, p.y_mm)]


# Geometrie im Netzkern

def test_volumen_einlage_gegen_zweifarbig():
    """Bin + Bohrungen ≈ Grundkörper des zweifarbigen Drucks; Einlage ≈ Farbschicht minus Spielring plus Zapfen."""
    zwei, bib = _stab(em.BODEN_ZWEIFARBIG)
    z = nk.netzkern_koerper(zwei, bib, farben=None)
    e, _ = _stab(zapfen=ZAPFEN)
    k = nk.netzkern_koerper(e, bib, farben=None, einlagen=True)
    assert k.farbe is None and k.grund is None and not k.warnungen
    assert all(x.wirksam for x in k.zapfen) and len(k.einlagen) == 1
    # Häute der Schicht an den Wänden (schmaler als 2 × (Spiel + Öffnen)) bleiben Grundfarbe: Bin minimal voller
    assert k.teil.volume() + 2 * _bohrung_mm3(e) == pytest.approx(z.grund.volume(), rel=1e-4)
    einlage = k.einlagen[0].volume()
    ring = z.farbe.volume() + 2 * _zapfen_mm3() - einlage
    umfang = z.farbe.slice(z.schale.oberkante_mm - 9.0 - 0.3).to_polygons()
    laenge = sum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1).sum() for p in map(np.asarray, umfang))
    assert ring == pytest.approx(laenge * em.EINLAGE_SPIEL_MM * em.FARBSCHICHT_MM, rel=0.1)
    # ohne Spiel füllt die Einlage die Vertiefung genau
    e0, _ = _stab(zapfen=ZAPFEN)
    e0.einlage_spiel_mm = 0.0
    k0 = nk.netzkern_koerper(e0, bib, farben=False, einlagen=True)
    assert k0.einlagen[0].volume() == pytest.approx(z.farbe.volume() + 2 * _zapfen_mm3(), rel=5e-3)
    # Bin, Einlage und Zapfen durchdringen sich nicht
    assert (k.teil ^ k.einlagen[0]).volume() < 1e-3


def test_zapfen_sitzt_in_der_bohrung():
    e, bib = _stab(zapfen=ZAPFEN)
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    einlage = k.einlagen[0]
    for z in k.zapfen:
        zz = z.z_unten - em.ZAPFEN_HOEHE_MM / 2
        stift = einlage.slice(zz)
        assert len(stift.decompose()) == 2
        nah = stift ^ m3.CrossSection.circle(1.5, 64).translate((z.x, z.y))
        assert nah.area() == pytest.approx(math.pi, rel=0.015)                  # Kreis als Vieleck
        x0, y0, x1, y1 = nah.bounds()
        assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((z.x, z.y), abs=0.01)   # Vieleck, ungerade Eckenzahl
        # Bohrung: Ø 2 mm plus zweimal Spiel, frei bis BOHRUNG_TIEFE_MM unter die Schicht, darunter Material
        rb = em.bohrung_radius(e)
        assert rb == pytest.approx(1.1)
        frei = m3.CrossSection.circle(rb - 0.01, 64).translate((z.x, z.y))
        assert (k.teil.slice(z.z_unten - em.BOHRUNG_TIEFE_MM + 0.05) ^ frei).area() < 1e-6
        assert (k.teil.slice(z.z_unten - em.BOHRUNG_TIEFE_MM - 0.05) ^ frei).area() == pytest.approx(frei.area())
        assert z.z_unten - em.ZAPFEN_HOEHE_MM > z.z_unten - em.BOHRUNG_TIEFE_MM     # Luft unter dem Zapfen


def test_drucklage_ist_gedreht_nicht_gespiegelt():
    e, bib = _stab(zapfen=ZAPFEN)
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    ein = k.einlagen[0]
    druck = el.einlagen_koerper(e, bib, koerper=k)[0]
    assert druck.volume() == pytest.approx(ein.volume(), rel=1e-9)
    x0, y0, z0, x1, y1, z1 = ein.bounding_box()
    d = druck.bounding_box()
    assert d[2] == pytest.approx(0.0, abs=1e-6) and d[5] == pytest.approx(z1 - z0, abs=1e-6)
    # Sichtseite unten: der volle Querschnitt knapp über dem Bett, die Zapfen oben
    assert druck.slice(0.05).area() == pytest.approx(ein.slice(z1 - 0.05).area(), rel=1e-3)
    oben = druck.slice(d[5] - 0.5)
    assert oben.area() == pytest.approx(2 * math.pi, rel=0.015) and len(oben.decompose()) == 2
    # 180° um x: y wechselt das Vorzeichen (eine Spiegelung in z ließe y, wie es ist)
    mitten = sorted(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in (s.bounds() for s in oben.decompose()))
    erwartet = sorted((zx - (x0 + x1) / 2, -zy + (y0 + y1) / 2) for zx, zy in ZAPFEN)
    assert np.allclose(mitten, erwartet, atol=0.01)


def test_zapfen_ohne_einlage_ohne_wirkung_und_ausserhalb_mit_befund():
    zwei, bib = _stab(em.BODEN_ZWEIFARBIG, zapfen=ZAPFEN)
    ohne, _ = _stab(em.BODEN_ZWEIFARBIG)
    a = nk.netzkern_koerper(zwei, bib, farben=None)
    b = nk.netzkern_koerper(ohne, bib, farben=None)
    assert a.grund.volume() == pytest.approx(b.grund.volume(), rel=1e-12) and a.zapfen == []
    assert zwei.zapfen == ZAPFEN and not [x for x in em.pruefen(zwei, bib) if x.art == "zapfen"]
    # außerhalb jedes farbigen Bereichs: Befund, keine Bohrung
    e, _ = _stab(zapfen=[(80.0, 0.0)])
    leer, _ = _stab()
    k = nk.netzkern_koerper(e, bib, farben=False)
    assert k.zapfen[0].grund == "ausserhalb"
    assert k.teil.volume() == pytest.approx(nk.netzkern_koerper(leer, bib, farben=False).teil.volume(), rel=1e-12)
    befunde = [x for x in em.pruefen(e, bib) if x.art == "zapfen"]
    assert len(befunde) == 1 and befunde[0].zapfen_index == 0
    assert befunde[0].text == ("Zapfen 1 liegt nicht ganz in einem farbigen Bereich innerhalb der Stapellippe und "
                               "entfällt.")
    # halb über den Rand der Tasche: auch außerhalb
    rand = em.zapfen_pruefen(e, [(0.0, 13.8)], em.taschen(e, bib)[0])
    assert rand[0].grund == "ausserhalb"


def _tief_mit_loechern(loecher):
    """Tasche bis auf den Boden über dem Fuß (Unterkante der Schicht 6,15 mm), Löcher darunter."""
    bib = {"k": Eintrag("K", _rechteck(60, 30), hoehe_mm=5.0, kennung="k")}
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3, tiefe_mm=14.25, groesse_automatisch=False, loecher=loecher,
                   werkzeuge=[em.Platzierung("k", 0.0, 0.0)])
    e.bodenart = em.BODEN_EINLAGE
    return e, bib


def test_konflikt_mit_magnet_und_schraubloch():
    loch = gm.Schale(2, 1).lochpositionen()[2]                     # (8, -13) ... unter der Tasche
    e, bib = _tief_mit_loechern(gm.Loecher(magnete=False, schrauben=True))
    assert abs(loch[0]) < 30 and abs(loch[1]) < 15
    e.zapfen = [(loch[0] + 1.0, loch[1]), (-15.0, 0.0)]          # der zweite über einem vollen Fuß
    befunde = [x for x in em.pruefen(e, bib) if x.art == "zapfen"]
    assert [x.zapfen_index for x in befunde] == [0]
    assert befunde[0].text == "Zapfen 1: Die Bohrung trifft ein Magnet- oder Schraubloch, der Zapfen entfällt."
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert [z.grund for z in k.zapfen] == ["loch", None]
    assert sum(len(x.slice(k.zapfen[1].z_unten - 0.5).decompose()) for x in k.einlagen) == 1
    # Magnete sind flach: nur ein tiefes Magnetloch trifft
    flach, _ = _tief_mit_loechern(gm.Loecher(magnete=True))
    flach.zapfen = list(e.zapfen)
    assert all(z.wirksam for z in em.zapfen_aufloesen(flach, em.taschen(flach, bib)[0]))
    tief, _ = _tief_mit_loechern(gm.Loecher(magnete=True, magnet_tiefe_mm=5.5))
    tief.zapfen = list(e.zapfen)
    assert [z.grund for z in em.zapfen_aufloesen(tief, em.taschen(tief, bib)[0])] == ["loch", None]
    # automatische Zapfen halten Abstand zu den Löchern
    for x, y in el.zapfen_automatisch(e, bib):
        assert all(math.hypot(x - lx, y - ly) >= em.bohrung_radius(e) + 1.5 for lx, ly in
                   gm.Schale(2, 1).alle_lochpositionen())


def test_konflikt_mit_sparboden_und_duennem_boden():
    e, bib = _tief_mit_loechern(None)
    e.boden_sparen = True
    liste = em.taschen(e, bib)[0]
    quadrat = np.array([[-5.0, -5.0], [5.0, -5.0], [5.0, 5.0], [-5.0, 5.0]])
    hohl = sb.Sparboden([sb.Schicht([(quadrat, [])], 0.0, 5.5)])
    z = em.zapfen_pruefen(e, [(0.0, 0.0), (20.0, 0.0)], liste, sparboden_=hohl)
    assert [x.grund for x in z] == ["sparboden", None]
    assert em.zapfen_befunde(z)[0].text == "Zapfen 1: Die Bohrung trifft den sparenden Boden, der Zapfen entfällt."
    # Bohrung reicht in den Fuß: zwischen zwei Füßen (x = 0) ist dort Luft
    duenn, _ = _tief_mit_loechern(None)
    duenn.tiefe_mm = 14.6                                          # Unterkante der Schicht 5,8 mm
    z = em.zapfen_pruefen(duenn, [(0.0, 0.0), (21.0, 0.0)], em.taschen(duenn, bib)[0])
    assert [x.grund for x in z] == ["boden", None]


def test_automatische_zapfen_zwei_mit_randabstand():
    e, bib = _stab()
    z = el.zapfen_automatisch(e, bib)
    assert len(z) == 2 and math.dist(*z) > 30.0
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    umriss = k.einlagen[0].project()
    for x, y in z:
        kreis = m3.CrossSection.circle(em.ZAPFEN_RAND_MM - 0.02, 64).translate((x, y))
        assert (kreis - umriss).area() < 1e-6
    assert e.zapfen == []                                          # der Einsatz bleibt
    e.zapfen = z
    assert all(x.wirksam for x in em.zapfen_aufloesen(e, k.taschen))
    zwei, _ = _stab(em.BODEN_ZWEIFARBIG)
    assert el.zapfen_automatisch(zwei, bib) == []


def test_automatische_zapfen_kleine_einlagen():
    bib = {}
    e = em.Einsatz(breite=1, tiefe=1, groesse_automatisch=False)
    em.form_anlegen(e, bib, em.FORM_KREIS, (-8.0, 0.0), 7.0, farbiger_boden=True)      # Einlage Ø 6,8: einer
    em.form_anlegen(e, bib, em.FORM_KREIS, (10.0, 0.0), 4.0, farbiger_boden=True)      # Ø 3,8: keiner
    e.bodenart = em.BODEN_EINLAGE
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert len(k.einlagen) == 2
    z = el.zapfen_automatisch(e, bib)
    assert len(z) == 1 and math.dist(z[0], (-8.0, 0.0)) < 1.0


def test_faecher_einlage_je_fach():
    e = em.Einsatz(breite=2, tiefe=1, hoehe=3, loecher=gm.Loecher(magnete=True))
    em.faecher_gleich(e, 2, 1)
    e.bodenart = em.BODEN_EINLAGE
    e.zapfen = el.zapfen_automatisch(e, {})
    assert len(e.zapfen) == 4
    n = nk.netzkern_koerper(e, {}, farben=False, einlagen=True)
    assert len(n.einlagen) == 2 and all(x.wirksam for x in n.zapfen)
    z0, z1 = em.fc.farbschicht_z(e)
    for x in n.einlagen:
        assert x.bounding_box()[5] == pytest.approx(z1, abs=1e-4)
        assert x.bounding_box()[2] == pytest.approx(z0 - em.ZAPFEN_HOEHE_MM, abs=1e-4)
    b = ez.einsatz_koerper(e, {}, UNBEGRENZT, farben=False, einlagen=True)
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=5e-3)
    assert sorted(x.volume for x in b.einlagen) == pytest.approx(sorted(x.volume() for x in n.einlagen), rel=5e-3)


# Label separat

def _mit_labels():
    e, bib = _stab(em.BODEN_AUS)
    e.label_separat = True
    e.breite = 3
    em.text_anlegen(e, bib, (30.0, -12.0), "AB")                  # auf der Oberfläche
    em.text_anlegen(e, bib, (-45.0, 0.0), "Hallo", drehung_grad=30.0)
    em.text_anlegen(e, bib, (2.0, 0.0), "IN")                     # im Taschenboden
    return e, bib


def test_label_oben_buendig_und_ohne_schrift_im_bin():
    e, bib = _mit_labels()
    e.schrift = em.SCHRIFT_ZWEIFARBIG
    assert not e.zweifarbig                                        # keine Schrift im Bin, kein zweiter Körper
    k = nk.netzkern_koerper(e, bib, farben=None, einlagen=True)
    assert k.farbe is None and len(k.labels) == 3 and k.beschriftungen == []
    oben = k.schale.oberkante_mm
    for t, (platte, schrift) in zip(k.label_taschen, k.labels):
        _x0, _y0, pz0, _x1, _y1, pz1 = platte.bounding_box()
        assert pz1 == pytest.approx(t.z_oben, abs=1e-5) and pz1 - pz0 == pytest.approx(em.LABEL_DICKE_MM, abs=1e-5)
        sb_ = schrift.bounding_box()
        assert sb_[2] == pytest.approx(t.z_oben, abs=1e-5)
        assert sb_[5] == pytest.approx(t.z_oben + em.label_schrift_mm(e), abs=1e-5)
        assert (platte ^ k.teil).volume() < 1e-3 and (schrift ^ k.teil).volume() < 1e-3
        # Tasche: Platte plus Spiel je Seite, 1,2 mm tief
        tasche = nk._rechteck_rund(t, em.LABEL_RAND_MM)
        assert (k.teil.slice(t.z_oben - 0.6) ^ tasche).area() < 1e-6
        assert (k.teil.slice(t.z_oben - em.LABEL_DICKE_MM - 0.05) ^ tasche).area() == pytest.approx(tasche.area())
        rand = tasche.area() - platte.slice(t.z_oben - 0.6).area()
        umfang = 2 * (t.breite_mm + t.hoehe_mm) + 2 * math.pi * em.LABEL_RAND_MM
        assert rand == pytest.approx(umfang * em.EINLAGE_SPIEL_MM, rel=0.03)
    hoehen = {t.schild.objekt.text: t.z_oben for t in k.label_taschen}
    assert hoehen["AB"] == hoehen["Hallo"] == oben and hoehen["IN"] < oben - 5.0
    # Höhe der Schrift über der Oberkante zählt zur Gesamthöhe
    assert em.erhebung_mm(e, k.taschen) == pytest.approx(em.label_schrift_mm(e))
    # ohne Label: Schrift vertieft im Bin
    ohne = replace(e, label_separat=False)
    assert ohne.zweifarbig and nk.netzkern_koerper(ohne, bib, farben=None).farbe is not None


def test_label_drucklage_liegend_zurueckgedreht():
    e, bib = _mit_labels()
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    druck = el.label_koerper(e, bib, koerper=k)
    i = next(i for i, t in enumerate(k.label_taschen) if t.schild.objekt.text == "Hallo")
    t = k.label_taschen[i]
    assert t.drehung_grad == pytest.approx(30.0)
    platte, schrift = druck[i]
    x0, y0, z0, x1, y1, z1 = platte.bounding_box()
    b = t.breite_mm + 2 * (em.LABEL_RAND_MM - e.einlage_spiel_mm)
    h = t.hoehe_mm + 2 * (em.LABEL_RAND_MM - e.einlage_spiel_mm)
    assert (x1 - x0, y1 - y0, z0, z1) == pytest.approx((b, h, 0.0, em.LABEL_DICKE_MM), abs=1e-4)
    assert (x0 + x1, y0 + y1) == pytest.approx((0.0, 0.0), abs=1e-4)
    s = schrift.bounding_box()
    assert s[2] == pytest.approx(em.LABEL_DICKE_MM, abs=1e-5) and s[0] > x0 and s[3] < x1


def test_label_code_bekommt_tasche():
    e, bib = _stab(em.BODEN_AUS)
    e.label_separat = True
    em.code_anlegen(e, bib, (30.0, -8.0), felder=("name",), kante_mm=10.0)
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert len(k.labels) == 1 and k.labels[0][1] is not None
    assert k.label_taschen[0].breite_mm >= 10.0


# Netzkern gegen B-Rep, Objekte, Vorschau

def test_netzkern_gegen_brep():
    e, bib = _mit_labels()
    e.bodenart = em.BODEN_EINLAGE
    e.zapfen = list(ZAPFEN)
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert not n.warnungen and not b.warnungen
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-3)
    assert len(b.einlagen) == len(n.einlagen) == 1 and len(b.labels) == len(n.labels) == 3

    def gleich(bb, mm):
        r = bb.bounding_box()
        assert (r.min.X, r.min.Y, r.min.Z, r.max.X, r.max.Y, r.max.Z) == pytest.approx(mm.bounding_box(), abs=0.03)
        assert bb.volume == pytest.approx(mm.volume(), rel=3e-3)
    gleich(b.einlagen[0], n.einlagen[0])
    gleich(ez.druck_lage_einlage(b.einlagen[0]), nk.druck_lage_einlage(n.einlagen[0]))
    for t, (bp, bs), (np_, ns) in zip(n.label_taschen, b.labels, n.labels):
        gleich(bp, np_)
        gleich(bs, ns)
        for x, y in zip(ez.druck_lage_label(t, (bp, bs)), nk.druck_lage_label(t, (np_, ns))):
            gleich(x, y)


def test_einlagen_objekte_fuer_den_export():
    e, bib = _mit_labels()
    e.bodenart = em.BODEN_EINLAGE
    k = nk.einsatz_netz(e, bib, farben=False, einlagen=True)
    objekte = el.einlagen_objekte(e, bib, koerper=k)
    assert [o.name for o in objekte] == ["Einlage 1", "Label 1", "Label 2", "Label 3"]
    assert len(objekte[0].teile) == 1 and objekte[0].teile[0][2] == g.FARBE_ZWEITE
    assert [n for n, _t, _f in objekte[1].teile] == [g.TEIL_GRUND, g.TEIL_FARBE] and objekte[1].zweifarbig
    for o in objekte:
        r = [t.bounding_box() for _n, t, _f in o.teile]
        assert min(x.min.Z for x in r) == pytest.approx(0.0, abs=1e-6)
        assert all(isinstance(t, nk.NetzTeil) and t.is_valid for _n, t, _f in o.teile)
    einfarbig = el.einlagen_objekte(e, bib, zweifarbig=False, koerper=k)
    assert all(len(o.teile) == 1 for o in einfarbig)
    assert einfarbig[1].farbwechsel_mm == pytest.approx(drucken.farbwechsel_hoehe(em.LABEL_DICKE_MM))
    assert einfarbig[0].farbwechsel_mm is None
    brep = el.einlagen_objekte(e, bib, brep=True)
    assert [o.name for o in brep] == [o.name for o in objekte]
    assert el.einlagen_objekte(_stab(em.BODEN_ZWEIFARBIG)[0], bib) == []


def test_vorschau_zeigt_einlagen_und_labels_farbig():
    e, bib = _mit_labels()
    e.bodenart = em.BODEN_EINLAGE
    v = nk.vorschau_netz_manifold(e, bib)
    assert v.netz.farbig is not None and v.netz.farbig.any() and not v.netz.farbig.all()
    k = nk.netzkern_koerper(e, bib, einlagen=True)
    farbig = sum(x.num_tri() for x in k.einlagen) + sum(s.num_tri() for _p, s in k.labels)
    assert int(v.netz.farbig.sum()) == pytest.approx(farbig, rel=0.01)
    ohne = nk.vorschau_netz_manifold(_stab(em.BODEN_AUS)[0], bib)
    assert ohne.netz.farbig is None
    rueckfall = ez.vorschau_netz(e, bib)
    assert rueckfall.netz.farbig is not None and rueckfall.netz.farbig.any()


def test_schrift_im_farbigen_boden_ausgespart():
    """Ohne Label, erhabene Schrift (seit Block 135 nur noch sie und der Rückfall bei zu dünner Einlage): Schrift im
    farbigen Boden ist aus der Einlage ausgespart, der Bin bleibt ein Teil."""
    e, bib = _stab(em.BODEN_EINLAGE)
    e.schrift = em.SCHRIFT_ERHABEN
    em.text_anlegen(e, bib, (2.0, 0.0), "IN")
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert len(k.teil.decompose()) == 1 and len(k.einlagen) == 1
    assert k.einlagen[0].genus() > 0                               # Löcher der Buchstaben
    assert (k.teil ^ k.einlagen[0]).volume() < 1e-3
    assert not [b for b in em.pruefen(e, bib) if b.art == "schrift_tiefe"]


def test_schnittstelle_fuer_spur_c():
    e, bib = _mit_labels()
    e.bodenart = em.BODEN_EINLAGE
    assert nk.hat_einlagen(e, bib) and not nk.hat_einlagen(_stab(em.BODEN_ZWEIFARBIG)[0], bib)
    # der Export gibt den Einsatz nach `fuer_drucker` weiter: auf dem MK3S bleibt die Einlage
    mk3, _ = drucken.fuer_drucker(e, dr.PRUSA_MK3S)
    netz = nk.einlagen_objekte(mk3, bib)
    assert [n for n, _t in netz] == ["Einlage 1", "Label 1", "Label 2", "Label 3"]
    assert len(netz[0][1]) == 1 and [t[0] for t in netz[1][1]] == [g.TEIL_GRUND, g.TEIL_FARBE]
    assert all(isinstance(t[1], nk.NetzTeil) for _n, teile in netz for t in teile)
    brep = ez.einlagen_objekte(mk3, bib)
    assert [n for n, _t in brep] == [n for n, _t in netz]
    assert brep[0][1][0][1].volume == pytest.approx(netz[0][1][0][1].volume, rel=3e-3)
    assert nk.einlagen_objekte(_stab(em.BODEN_AUS)[0], bib) == []


def test_gestufte_einlage_je_bodenhoehe_ein_teil():
    """Peter 28.11.2026: jede Bodenhöhe eine eigene, flache Einlage mit eigenen Zapfen. Form mit „Farbiger Boden“
    0,3 mm tiefer (weniger als die Schicht) und eine 2 mm tiefer: drei Teile, Netzkern und B-Rep gleich."""
    e, bib = _stab()
    em.form_anlegen(e, bib, em.FORM_KREIS, (5.0, 0.0), 8.0, tiefe_mm=0.3, farbiger_boden=True)
    em.form_anlegen(e, bib, em.FORM_KREIS, (-15.0, 0.0), 6.0, tiefe_mm=2.0, farbiger_boden=True)
    e.zapfen = el.zapfen_automatisch(e, bib)
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert not n.warnungen and not b.warnungen
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-3)
    assert len(n.einlagen) == len(b.einlagen) == 3
    dicke = em.FARBSCHICHT_MM
    oben = n.schale.oberkante_mm
    boeden = []
    for x in n.einlagen:
        hoehen = nk._hoehen(x)
        unten = hoehen[-1] - dicke
        # flach: Ober- und Unterseite, darunter nur die Zapfen
        assert [h for h in hoehen if h > unten - 1e-4] == pytest.approx([unten, hoehen[-1]], abs=1e-4)
        assert set(np.round(hoehen, 4)) <= {round(unten - em.ZAPFEN_HOEHE_MM, 4), round(unten, 4),
                                            round(hoehen[-1], 4)}
        boeden.append(round(oben - hoehen[-1], 3))
        assert (n.teil ^ x).volume() < 1e-3
        # Zapfen je Teil: in jedem Teil seine eigenen (großer Ring zwei, kleine Kreise einer)
        stifte = len(x.slice(unten - em.ZAPFEN_HOEHE_MM / 2).decompose())
        assert stifte == (2 if x.volume() > 100 else 1)
    assert sorted(boeden) == [9.0, 9.3, 11.0]
    # zwischen den Stufen-Einlagen Spiel auf beiden Seiten: der Ring hat ein Loch, größer als die Form um 2 × Spiel
    ring = max(n.einlagen, key=lambda x: x.volume())
    punkt = m3.CrossSection.circle(0.1, 8).translate((5.0, 0.0))
    kreis = next(x for x in n.einlagen if (x.project() ^ punkt).area() > 0)
    r_loch = 8.0 / 2 + e.einlage_spiel_mm
    assert (m3.CrossSection.circle(r_loch - 0.02, 64).translate((5.0, 0.0)) ^ ring.project()).area() < 1e-3
    assert kreis.project().area() < math.pi * (4.0 - e.einlage_spiel_mm + 0.02) ** 2
    assert sorted(x.volume for x in b.einlagen) == pytest.approx(sorted(x.volume() for x in n.einlagen), rel=5e-3)
    assert len(e.zapfen) == 4 and all(z.wirksam for z in n.zapfen)


# Nacharbeit nach der Prüfung (Block 131)

def test_stand_schluessel_mit_einlage():
    from werkzeugkontur import brep_dienst as bdienst
    e, bib = _stab(em.BODEN_ZWEIFARBIG)
    s = bdienst.stand_schluessel(e, bib)
    e.farbschicht_mm = 1.0
    e.einlage_spiel_mm = 0.3
    assert bdienst.stand_schluessel(e, bib) == s                 # ohne Einlage zählen die globalen Werte nicht
    e.bodenart = em.BODEN_EINLAGE
    mit = bdienst.stand_schluessel(e, bib)
    assert mit != s
    e.farbschicht_mm = 0.8
    assert bdienst.stand_schluessel(e, bib) != mit
    dicke = bdienst.stand_schluessel(e, bib)
    e.einlage_spiel_mm = 0.2
    assert bdienst.stand_schluessel(e, bib) != dicke


def test_text_und_code_im_farbigen_boden_netzkern_gleich_brep():
    """Fläche mit Löchern (Schrift und Code ausgespart, erhaben, Block 135): beide Kerne versetzen auch die
    Innenkonturen, Punzen unter Ø 2 mm bleiben Grundfarbe, beide bauen gleich viele Teile."""
    e, bib = _stab()
    e.schrift = em.SCHRIFT_ERHABEN
    em.text_anlegen(e, bib, (-6.0, 0.0), "BOA8")
    em.code_anlegen(e, bib, (12.0, 0.0), felder=("name",), kante_mm=8.0)
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert not n.warnungen and not b.warnungen
    assert len(n.einlagen) == len(b.einlagen) == 2
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-3)
    assert sorted(x.volume for x in b.einlagen) == pytest.approx(sorted(x.volume() for x in n.einlagen), rel=3e-3,
                                                          abs=0.05)   # B-Rep 0,005 mm kleiner (ABTAST_RAND_MM)
    for x in n.einlagen:
        assert (n.teil ^ x).volume() < 1e-3
        assert not x.project().offset(-em.EINLAGE_MIN_RADIUS_MM + 0.01, m3.JoinType.Round).is_empty()
    gross = max(n.einlagen, key=lambda x: x.volume())
    assert gross.genus() > 0                                       # Schrift und Code als Löcher


def test_kruemel_unter_zwei_mm_bleiben_grundfarbe():
    bib = {}
    e = em.Einsatz(breite=1, tiefe=1, groesse_automatisch=False)
    em.form_anlegen(e, bib, em.FORM_KREIS, (-8.0, 0.0), 3.0, farbiger_boden=True)      # Ø 2,8 nach dem Spiel
    em.form_anlegen(e, bib, em.FORM_KREIS, (10.0, 0.0), 2.1, farbiger_boden=True)      # Ø 1,9: keine Einlage
    e.bodenart = em.BODEN_EINLAGE
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert len(n.einlagen) == len(b.einlagen) == 1
    assert n.einlagen[0].bounding_box()[0] < 0
    # am kleinen Kreis keine Vertiefung: der Bin dort wie ohne Einlage
    aus = replace(e)
    aus.bodenart = em.BODEN_AUS
    ohne = nk.netzkern_koerper(aus, bib, farben=False)
    fenster = m3.Manifold.cube((6.0, 6.0, 60.0)).translate((7.0, -3.0, -1.0))
    assert (n.teil ^ fenster).volume() == pytest.approx((ohne.teil ^ fenster).volume(), abs=1e-3)
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-3)


def test_faecher_bin_einlage_auf_lichte_weite_der_lippe():
    """Peter 28.11.2026: Fächer-Bin 1 × 1, Innenraum 39,1 mm, Lippe lichte Weite 36,3 mm: die Einlage wird auf die
    Lippe minus Spiel gekürzt, außerhalb bleibt Grundfarbe ohne Vertiefung."""
    werte = {}
    for lippe in (True, False):
        f = em.Einsatz(breite=1, tiefe=1, hoehe=3, lippe=lippe)
        em.faecher_gleich(f, 1, 1)
        f.bodenart = em.BODEN_EINLAGE
        n = nk.netzkern_koerper(f, {}, farben=False, einlagen=True)
        b = ez.einsatz_koerper(f, {}, UNBEGRENZT, farben=False, einlagen=True)
        assert not n.warnungen and not b.warnungen and len(n.einlagen) == len(b.einlagen) == 1
        x0, y0, _z0, x1, y1, _z1 = n.einlagen[0].bounding_box()
        werte[lippe] = (x1 - x0, y1 - y0)
        assert b.einlagen[0].volume == pytest.approx(n.einlagen[0].volume(), rel=3e-3)
        assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-3)
        if lippe:
            o = em.lippe_oeffnung(n.schale)
            assert o[2] == pytest.approx(36.3) and o[3] == pytest.approx(36.3)
            # die Vertiefung reicht nur bis zur Lippe, darüber hinaus bleibt die Farbschicht Grundfarbe
            z0, z1 = em.fc.farbschicht_z(f)
            schnitt = n.teil.slice((z0 + z1) / 2)
            luft = max((m3.CrossSection.square((38.0, 38.0), True) - schnitt).decompose(), key=lambda c: c.area())
            r = luft.bounds()
            assert r[2] - r[0] == pytest.approx(36.3, abs=0.05) and r[3] - r[1] == pytest.approx(36.3, abs=0.05)
    spiel = 2 * em.EINLAGE_SPIEL_MM
    assert werte[True] == pytest.approx((36.3 - spiel, 36.3 - spiel), abs=0.02)
    assert werte[False] == pytest.approx((39.1 - spiel, 39.1 - spiel), abs=0.02)


def test_einlage_boden_zu_duenn_befund():
    e, bib = _tief_mit_loechern(None)
    e.farbschicht_mm = 1.0
    assert not [x for x in em.pruefen(e, bib) if x.art == "einlage_boden"]
    e.tiefe_mm = 15.0                                              # Unterkante der Schicht 4,75 + 0,25 mm
    befunde = [x for x in em.pruefen(e, bib) if x.art == "einlage_boden"]
    assert len(befunde) == 1 and befunde[0].wert_mm == pytest.approx(0.25, abs=1e-6)
    assert befunde[0].text == ("Unter der Vertiefung für die Einlage bleiben über dem Fuß nur 0,25 mm statt 0,4 mm. "
                               "Farbschicht dünner oder Bin höher wählen.")
    e.bodenart = em.BODEN_ZWEIFARBIG
    assert not [x for x in em.pruefen(e, bib) if x.art == "einlage_boden"]


def test_zapfen_abstand_zum_loch_und_zum_rand():
    e, bib = _tief_mit_loechern(gm.Loecher(magnete=False, schrauben=True))
    liste = em.taschen(e, bib)[0]
    lx, ly = gm.Schale(2, 1).lochpositionen()[2]                   # Schraubloch Ø 3, 6 mm tief
    grenze = em.bohrung_radius(e) + 1.5 + em.REST_UNTER_SCHRIFT_MM
    z = em.zapfen_pruefen(e, [(lx, ly + grenze - 0.1), (lx, ly + grenze + 0.1)], liste)
    assert [x.grund for x in z] == ["loch", None]                 # berührt nicht, aber weniger als 0,4 mm Rest
    # flacher: Bohrung endet 0,4 mm über dem Loch, dann darf sie darüber liegen
    hoch, _ = _tief_mit_loechern(gm.Loecher(magnete=False, schrauben=True))
    hoch.tiefe_mm = 12.0                                           # Unterkante der Bohrung 7,2 mm
    assert em.zapfen_pruefen(hoch, [(lx, ly + 2.0)], em.taschen(hoch, bib)[0])[0].wirksam
    # näher als 2,5 mm am Rand der Einlage: wirksam mit Hinweis
    z = em.zapfen_pruefen(hoch, [(0.0, 14.0), (0.0, 11.0), (0.0, 15.5)], em.taschen(hoch, bib)[0])
    assert [(x.grund, x.rand_knapp) for x in z] == [(None, True), (None, False), ("ausserhalb", False)]
    hoch.zapfen = [(0.0, 14.0), (0.0, 0.0)]
    befunde = [x for x in em.pruefen(hoch, bib) if x.art.startswith("zapfen")]
    assert [(x.art, x.zapfen_index) for x in befunde] == [("zapfen_rand", 0)]
    assert befunde[0].text == "Zapfen 1 sitzt näher als 2,5 mm am Rand der Einlage. Das geht, hält aber schlechter."


def test_zapfen_in_schrift_oder_unter_label_ohne_wirkung():
    """In vertiefter Schrift der Einlage trägt der Zapfen nicht (Block 135; zweifarbig siehe test_einlage_schrift)."""
    e, bib = _stab(zapfen=[(2.0, 0.0), (-12.0, 0.0)])
    e.schrift = em.SCHRIFT_VERTIEFT
    em.text_anlegen(e, bib, (2.0, 0.0), "IN")
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert [z.grund for z in k.zapfen] == ["schrift", None]
    befunde = [x for x in em.pruefen(e, bib) if x.art == "zapfen"]
    assert len(befunde) == 1 and befunde[0].text == (
        "Zapfen 1 liegt in ausgesparter oder vertiefter Schrift oder unter einer Label-Tasche und trägt dort nicht, "
        "er entfällt.")
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert [z.grund for z in b.zapfen] == ["schrift", None]
    e.label_separat = True
    assert [z.grund for z in em.zapfen_aufloesen(e, em.taschen(e, bib)[0])] == ["schrift", None]


def test_label_ragt_in_lippe_befund():
    e, bib = _mit_labels()
    assert not [x for x in em.pruefen(e, bib) if x.art == "label"]
    em.text_anlegen(e, bib, (-45.0, 18.5), "Rand")
    befunde = [x for x in em.pruefen(e, bib) if x.art == "label"]
    assert len(befunde) == 1 and befunde[0].text.endswith("Die Label-Tasche ragt in die Stapellippe oder eine Wand.")
    e.label_separat = False
    assert not [x for x in em.pruefen(e, bib) if x.art == "label"]


@pytest.mark.parametrize("schrift", [em.SCHRIFT_ZWEIFARBIG, em.SCHRIFT_ERHABEN])
def test_einlage_mit_schrift_im_bin_und_farben_none(schrift):
    """Einlage zusammen mit zweifarbiger oder erhabener (farbiger) Schrift auf der Oberfläche, Export mit beiden
    Körpern (farben=None): Bin, Farbe und Einlage entstehen ohne Warnung, in beiden Kernen gleich."""
    e, bib = _stab()
    e.schrift = schrift
    e.schrift_farbig = True
    em.text_anlegen(e, bib, (30.0, -12.0), "AB")
    assert e.zweifarbig
    n = nk.netzkern_koerper(e, bib, farben=None, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=None, einlagen=True)
    assert not n.warnungen and not b.warnungen
    assert n.farbe is not None and b.farbe is not None and len(n.einlagen) == len(b.einlagen) == 1
    assert b.grund.volume == pytest.approx(n.grund.volume(), rel=1e-3)
    assert b.farbe.volume == pytest.approx(n.farbe.volume(), rel=1e-2)
    # die Farbe ist nur die Schrift: die Farbschicht des Bodens steckt in der Einlage
    assert n.farbe.volume() < 50.0
    assert (n.grund ^ n.einlagen[0]).volume() < 1e-3


# Nacharbeit nach der zweiten Prüfung (Block 131): Hälse, Lappen, Bodenhöhen aus dem Modell

def _kreise(*kreise):
    bib = {}
    e = em.Einsatz(breite=1, tiefe=1, groesse_automatisch=False)
    for x, y, d in kreise:
        em.form_anlegen(e, bib, em.FORM_KREIS, (x, y), d, farbiger_boden=True)
    e.bodenart = em.BODEN_EINLAGE
    return e, bib


def _beide(e, bib, teile):
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert not n.warnungen and not b.warnungen
    assert len(n.einlagen) == len(b.einlagen) == teile
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-4)
    assert sorted(x.volume for x in b.einlagen) == pytest.approx(sorted(x.volume() for x in n.einlagen), rel=5e-3)
    for x in n.einlagen:
        assert (n.teil ^ x).volume() < 1e-3
    return n, b


@pytest.mark.parametrize("kreise", [
    ((-3.65, 0.0, 10.0), (3.65, 0.0, 5.0)),          # Hantel: Hals schmaler als 2 mm
    ((-4.95, 0.0, 10.0), (4.95, 0.0, 10.0)),         # Kreisraster r 5, Abstand 9,9
])
def test_hantel_mit_schmalem_hals_in_beiden_kernen(kreise):
    """Fable 28.11.2026: zerfällt der Querschnitt beim Versatz, baut das B-Rep trotzdem die Einlage (vorher still
    ohne Einlage und ohne Vertiefung)."""
    _beide(*_kreise(*kreise), teile=1)


def test_abgeschnuerter_lappen_ohne_einlage_ohne_vertiefung():
    """Kreis Ø 10 mit angehängtem Ø 2,1 (Hals unter 0,4 mm): der kleine Lappen fasst keine Einlage und bekommt
    keine Vertiefung (S99), in beiden Kernen."""
    e, bib = _kreise((-3.02, 0.0, 10.0), (3.02, 0.0, 2.1))
    n, b = _beide(e, bib, teile=1)
    aus = replace(e)
    aus.bodenart = em.BODEN_AUS
    ohne = nk.netzkern_koerper(aus, bib, farben=False)
    fenster = m3.Manifold.cube((1.6, 3.0, 60.0)).translate((3.0, -1.5, -1.0))    # nur der Lappen
    assert (n.teil ^ fenster).volume() == pytest.approx((ohne.teil ^ fenster).volume(), abs=1e-3)


def test_stufe_knapp_tiefer_und_mulde_quer_gleich_in_beiden_kernen():
    """Bodenhöhen aus dem Modell statt aus den Ecken der Netze: Stufe 0,06 mm tiefer ergibt in beiden Kernen zwei
    Teile; eine Griffmulde, die tiefer als der Boden quer durch die farbige Tasche geht, nimmt ihren Umriss aus der
    Einlage (keine Vertiefung, keine Durchdringung). Endet sie in der Farbschicht (0,2 mm tiefer), rückt sie über den
    Boden (Block 132, `einsatzmodell.mulden_tiefen`): die Einlage bleibt ganz."""
    e, bib = _stab()
    em.form_anlegen(e, bib, em.FORM_KREIS, (5.0, 0.0), 8.0, tiefe_mm=0.06, farbiger_boden=True)
    n, _b = _beide(e, bib, teile=2)
    oben = n.schale.oberkante_mm
    assert sorted(round(oben - x.bounding_box()[5], 3) for x in n.einlagen) == [9.0, 9.06]
    for tiefer, teile in ((0.2, 1), (0.7, 2)):
        m, bib2 = _stab()
        t = em.taschen(m, bib2)[0][0]
        m.mulden.append(em.Griffmulde(0.0, -25.0, 0.0, 25.0, breite_mm=8.0, tiefe_mm=t.tiefe_mm + tiefer))
        n, _b = _beide(m, bib2, teile=teile)
        mulde = m3.CrossSection([np.asarray(em.mulde_umriss(em.mulden_aufloesen(em.bauform(m), n.taschen)[0]))],
                                m3.FillRule.Positive)
        schnitt = sum((x.project() ^ mulde).area() for x in n.einlagen)
        assert schnitt < 1e-6 if teile == 2 else schnitt > 10.0


def test_automatische_zapfen_ohne_befund():
    """Automatisch gesetzte Zapfen liegen genau 2,5 mm vom Rand: kein Hinweis „zu nah am Rand“, auch an der Lippe
    (dort zählte das Spiel doppelt)."""
    faecher = []
    for b_, t_, n_ in ((1, 1, 1), (2, 1, 2), (2, 2, 4)):
        f = em.Einsatz(breite=b_, tiefe=t_, hoehe=3)
        em.faecher_gleich(f, n_ if n_ < 4 else 2, 1 if n_ < 4 else 2)
        faecher.append((f, {}))
    for e, bib in [_stab(), *faecher]:
        e.bodenart = em.BODEN_EINLAGE
        e.zapfen = el.zapfen_automatisch(e, bib)
        assert e.zapfen
        assert not [x for x in em.pruefen(e, bib) if x.art.startswith("zapfen")], e.zapfen


# Nacharbeit nach der dritten Prüfung (Block 131)

def test_zapfen_an_und_in_tiefer_mulde():
    """Mulde quer durch die farbige Tasche, 0,7 mm tiefer als der Boden: in ihrem Umriss keine Einlage, also auch kein
    Zapfen; daneben wirksam, mit Hinweis, wenn er näher als 2,5 mm am Rand der Einlage sitzt."""
    e, bib = _stab(zapfen=[(4.5, 0.5), (0.0, 0.0), (6.0, 0.5), (-12.0, 0.0)])
    t = em.taschen(e, bib)[0][0]
    e.mulden.append(em.Griffmulde(0.0, -25.0, 0.0, 25.0, breite_mm=8.0, tiefe_mm=t.tiefe_mm + 0.7))
    z = em.zapfen_aufloesen(e, em.taschen(e, bib)[0])
    assert [(x.grund, x.rand_knapp) for x in z] == [("ausserhalb", False), ("ausserhalb", False), (None, True),
                                                     (None, False)]
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert all((k.teil ^ x).volume() < 1e-3 for x in k.einlagen)
    stifte = sum(len(x.slice(z[2].z_unten - em.ZAPFEN_HOEHE_MM / 2).decompose()) for x in k.einlagen)
    assert stifte == 2


@pytest.mark.parametrize("spiel", [0.0, 0.1])
def test_text_und_code_schraeg_brep_gueltig_ohne_ueberlappung(spiel):
    """Text und Code im farbigen Boden bei krummem Winkel: die B-Rep-Einlagen sind gültig und durchdringen den Bin
    nicht, auch ohne Spiel."""
    e, bib = _stab()
    e.einlage_spiel_mm = spiel
    em.text_anlegen(e, bib, (-6.0, 0.0), "BOA8", drehung_grad=33.3)
    em.code_anlegen(e, bib, (12.0, 0.0), felder=("name",), kante_mm=8.0, drehung_grad=33.3)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert not b.warnungen and len(b.einlagen) == len(n.einlagen) >= 1
    for x in b.einlagen:
        assert x.is_valid
        schnitt = b.teil & x
        assert (0.0 if schnitt is None else schnitt.volume) < 1e-3
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-4)
