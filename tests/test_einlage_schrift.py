# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 135 (S99, S100): Texte und Codes im farbigen Boden in der Einlage statt ausgespart.

„zweifarbig gefüllt“: zweifarbige Einlage (Schrift in der Grundfarbe bündig über die volle Dicke), „vertieft“: in die
Einlage vertieft, erhaben und zu dünne Einlage: ausgespart wie bisher. Netzkern gegen B-Rep, Drucklage lesbar, Zapfen,
Export (3MF je Filament, STL und STEP einfarbig), Vorschau, Hinweise.
"""

import math
import zipfile
from dataclasses import replace

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import brep_dienst as bdienst
from werkzeugkontur import drucken
from werkzeugkontur import drucker as dr
from werkzeugkontur import einlage as el
from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridfinity as g
from werkzeugkontur import netzdatei as nd
from werkzeugkontur import netzkern as nk
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _einsatz(schrift=em.SCHRIFT_ZWEIFARBIG, text="FBO8", code=True, zapfen=(), dicke=0.6, tiefe=0.6):
    """Bin 2 × 1 mit einer breiten farbigen Tasche, darin ein unsymmetrischer Text und ein Code."""
    bib = {"platte": Eintrag("Platte", _rechteck(60.0, 26.0), hoehe_mm=8.0, kennung="platte")}
    e = em.Einsatz(breite=2, tiefe=1, groesse_automatisch=False, fase_mm=0.5,
                   werkzeuge=[em.Platzierung("platte", 0.0, 0.0)])
    e.bodenart = em.BODEN_EINLAGE
    e.farbschicht_mm = dicke
    e.schrift = schrift
    e.schrift_tiefe_mm = tiefe
    e.zapfen = list(zapfen)
    if text:
        em.text_anlegen(e, bib, (-10.0, 0.0), text)
    if code:
        em.code_anlegen(e, bib, (14.0, 0.0), felder=("name",), kante_mm=8.0)
    return e, bib


def _ohne_schrift(e):
    return replace(e, beschriftungen=[], werkzeuge=[replace(p, beschriftungen=[]) for p in e.werkzeuge])


@pytest.fixture
def vorgaben():
    alt = em.farbvorgaben()
    yield
    em.farbvorgaben_setzen(alt.bodenart, alt.farbschicht_mm, alt.zweifarbig, alt.einlage_spiel_mm)


# Regel

def test_art_der_schrift_in_der_einlage():
    e, _bib = _einsatz()
    assert em.einlage_schrift_art(e) == em.EINLAGE_SCHRIFT_FARBIG
    e.schrift = em.SCHRIFT_VERTIEFT
    assert em.einlage_schrift_art(e) == em.EINLAGE_SCHRIFT_VERTIEFT
    assert em.einlage_schrift_tiefe(e) == pytest.approx(0.4)              # 0,6 mm Schicht minus 0,2 Rest
    e.schrift_tiefe_mm = 0.3
    assert em.einlage_schrift_tiefe(e) == pytest.approx(0.3)
    e.farbschicht_mm = 0.3                                                # nur 0,1 mm Platz: Rückfall
    assert em.einlage_schrift_art(e) == em.EINLAGE_SCHRIFT_AUSGESPART
    e.farbschicht_mm = 0.4
    assert em.einlage_schrift_art(e) == em.EINLAGE_SCHRIFT_VERTIEFT
    e.schrift = em.SCHRIFT_ERHABEN
    e.schrift_farbig = True
    assert em.einlage_schrift_art(e) == em.EINLAGE_SCHRIFT_AUSGESPART
    # die Wahl übersteht `fuer_drucker` (Laufzeitwert, nicht in der Datei)
    z, _bib = _einsatz()
    einfarbig, _h = drucken.fuer_drucker(z, dr.PRUSA_MK3S)
    assert einfarbig.schrift == em.SCHRIFT_VERTIEFT and em.einlage_schrift_art(einfarbig) == em.EINLAGE_SCHRIFT_FARBIG
    assert "einlage_schrift_farbig" not in einfarbig.nach_json() and einfarbig.nach_json() == replace(
        z, schrift=em.SCHRIFT_VERTIEFT, schrift_tiefe_mm=einfarbig.schrift_tiefe_mm).nach_json()
    assert em.einlage_schrift_art(em.bauform(einfarbig)) == em.EINLAGE_SCHRIFT_FARBIG


# Geometrie

def test_zweifarbige_einlage_netzkern_gleich_brep():
    """Schrift und Code als eigener Körper in der Einlage, bündig über die volle Dicke; zusammen genau die Einlage
    ohne Schrift. Der Bin hat unter der ganzen Einlage die Vertiefung, ohne Erhebungen. Punzen (B, O, 8) und Module
    bleiben in der Einlage eingebettet: Einlage und Schrift zusammen sind ein Stück."""
    e, bib = _einsatz()
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert not n.warnungen and not b.warnungen
    assert len(n.einlagen) == len(b.einlagen) == 1
    sn, sb = n.einlage_schrift[0], b.einlage_schrift[0]
    assert sn is not None and sb is not None
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-4)
    assert b.einlagen[0].volume == pytest.approx(n.einlagen[0].volume(), rel=3e-3)
    assert sb.volume == pytest.approx(sn.volume(), rel=3e-3)
    leer = nk.netzkern_koerper(_ohne_schrift(e), bib, farben=False, einlagen=True)
    assert n.einlagen[0].volume() + sn.volume() == pytest.approx(leer.einlagen[0].volume(), rel=1e-6)
    assert n.teil.volume() == pytest.approx(leer.teil.volume(), rel=1e-6)          # keine Erhebungen im Bin
    assert (n.einlagen[0] ^ sn).volume() < 1e-6
    assert (n.teil ^ sn).volume() < 1e-3 and (n.teil ^ n.einlagen[0]).volume() < 1e-3
    oben = n.einlagen[0].bounding_box()
    assert sn.bounding_box()[2] == pytest.approx(oben[2]) and sn.bounding_box()[5] == pytest.approx(oben[5])
    assert len(sn.decompose()) > 10                                               # Module und Buchstaben
    assert len(n.einlagen[0].decompose()) > 1                                     # Punzen als Inseln
    ganz = m3.Manifold.batch_boolean([n.einlagen[0], sn], m3.OpType.Add)
    assert len(ganz.decompose()) == 1                                             # keine losen Splitter
    assert not [x for x in em.pruefen(e, bib) if x.art.startswith("einlage")]


def test_vertiefte_schrift_in_der_einlage_von_der_sichtseite():
    e, bib = _einsatz(schrift=em.SCHRIFT_VERTIEFT)
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert not n.warnungen and not b.warnungen
    assert n.einlage_schrift == [None] and b.einlage_schrift == [None]
    leer = nk.netzkern_koerper(_ohne_schrift(e), bib, farben=False, einlagen=True)
    assert n.teil.volume() == pytest.approx(leer.teil.volume(), rel=1e-6)
    x = n.einlagen[0]
    z1 = x.bounding_box()[5]
    voll = leer.einlagen[0].slice(z1 - 0.5).area()
    assert x.slice(z1 - 0.5).area() == pytest.approx(voll, rel=1e-6)            # unter der Tiefe 0,4 voll
    assert x.slice(z1 - 0.1).area() < voll - 10.0                                 # Vertiefung oben offen
    weg = leer.einlagen[0].volume() - x.volume()
    assert weg == pytest.approx((voll - x.slice(z1 - 0.1).area()) * 0.4, rel=1e-3)
    assert b.einlagen[0].volume == pytest.approx(x.volume(), rel=3e-3)
    assert b.teil.volume == pytest.approx(n.teil.volume(), rel=1e-4)
    assert len(x.decompose()) == 1


def test_rueckfall_zu_duenn_ausgespart_mit_hinweis():
    e, bib = _einsatz(schrift=em.SCHRIFT_VERTIEFT, dicke=0.3)
    befunde = [x for x in em.pruefen(e, bib) if x.art.startswith("einlage")]
    assert [x.art for x in befunde] == ["einlage_schrift_duenn"]
    assert befunde[0].text == ("Die Einlage ist mit 0,3 mm zu dünn für vertiefte Schrift (ab 0,4 mm); die Schrift "
                               "wird aus der Einlage ausgespart.")
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    leer = nk.netzkern_koerper(_ohne_schrift(e), bib, farben=False, einlagen=True)
    assert n.einlage_schrift and all(s_ is None for s_ in n.einlage_schrift)
    assert n.teil.volume() > leer.teil.volume() + 1.0                             # Bin füllt die Aussparung
    assert max(x.genus() for x in n.einlagen) > 0


def test_erhabene_schrift_unveraendert_ausgespart():
    e, bib = _einsatz(schrift=em.SCHRIFT_ERHABEN, code=False)
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    leer = nk.netzkern_koerper(_ohne_schrift(e), bib, farben=False, einlagen=True)
    assert n.einlage_schrift and all(s_ is None for s_ in n.einlage_schrift)
    assert max(x.genus() for x in n.einlagen) > 0
    assert n.teil.volume() > leer.teil.volume() + 1.0
    assert not [x for x in em.pruefen(e, bib) if x.art.startswith("einlage")]


# Drucklage: von der Sichtseite lesbar, nicht gespiegelt

def _flaeche(cs: m3.CrossSection) -> m3.CrossSection:
    x0, y0, x1, y1 = cs.bounds()
    return cs.translate((-(x0 + x1) / 2, -(y0 + y1) / 2))


def test_drucklage_lesbar_nicht_gespiegelt():
    """Gedruckt liegt die Sichtseite auf dem Bett. Von unten gesehen (Spiegelung an y) muss die Schrift so aussehen
    wie im Bin von oben; ohne die Spiegelung (also gespiegelt gedruckt) darf sie nicht passen. Einlage und Schrift
    haben dieselbe Verschiebung."""
    e, bib = _einsatz(code=False, text="F7R", zapfen=[(20.0, 6.0)])
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    schrift = k.einlage_schrift[0]
    z1 = schrift.bounding_box()[5]
    oben = _flaeche(schrift.slice(z1 - 0.05))                                     # im Bin von oben
    [(einlage_d, schrift_d)] = el.einlage_teile(e, bib, koerper=k)
    assert schrift_d.bounding_box()[2] == pytest.approx(0.0, abs=1e-6)            # Sichtseite auf dem Bett
    assert einlage_d.bounding_box()[2] == pytest.approx(0.0, abs=1e-6)
    assert einlage_d.bounding_box()[5] > schrift_d.bounding_box()[5]              # Zapfen bzw. Einlage oben
    bett = schrift_d.slice(0.05)
    von_unten = _flaeche(bett.mirror((0.0, 1.0)))
    assert (von_unten ^ oben).area() == pytest.approx(oben.area(), rel=1e-3)
    assert (von_unten - oben).area() < 1e-3 * oben.area()
    gespiegelt = _flaeche(bett)
    assert (gespiegelt - oben).area() > 0.2 * oben.area()
    # gleiche Verschiebung: Schrift liegt gegenüber der Einlage wie eingebaut
    eingebaut = k.einlagen[0].bounding_box(), schrift.bounding_box()
    druck = einlage_d.bounding_box(), schrift_d.bounding_box()
    assert druck[1][0] - druck[0][0] == pytest.approx(eingebaut[1][0] - eingebaut[0][0], abs=1e-6)
    assert druck[1][4] - druck[0][1] == pytest.approx(-(eingebaut[1][1] - eingebaut[0][4]), abs=1e-6)
    # B-Rep ebenso
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    eb, sb = ez.druck_lage_einlage(b.einlagen[0], b.einlage_schrift[0])
    rb = sb.bounding_box()
    assert rb.min.Z == pytest.approx(0.0, abs=1e-6)
    assert (rb.min.X, rb.min.Y, rb.max.X, rb.max.Y) == pytest.approx(
        (druck[1][0], druck[1][1], druck[1][3], druck[1][4]), abs=0.03)


def test_vertiefte_schrift_in_drucklage_auf_dem_bett():
    e, bib = _einsatz(schrift=em.SCHRIFT_VERTIEFT, code=False, text="F7R")
    [(einlage_d, schrift_d)] = el.einlage_teile(e, bib)
    assert schrift_d is None
    leer = el.einlage_teile(_ohne_schrift(e), bib)[0][0]
    assert einlage_d.slice(0.1).area() < leer.slice(0.1).area() - 5.0            # offen zum Bett
    assert einlage_d.slice(0.5).area() == pytest.approx(leer.slice(0.5).area(), rel=1e-6)


# Zapfen

def test_zapfen_in_zweifarbiger_schrift_traegt():
    """Zweifarbig geht die Schrift durch die volle Dicke: ein Zapfen darunter wirkt und wird gebaut (Mitte unter
    einem Buchstaben, am vollen Querschnitt geprüft). Vertieft oder ausgespart entfällt er (Grund „schrift“)."""
    stelle = (-10.0, 0.0)
    e, bib = _einsatz(code=False, zapfen=[stelle, (20.0, 6.0)])
    k = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert [z.grund for z in k.zapfen] == [None, None]
    z = k.zapfen[0]
    stifte = k.einlagen[0].slice(z.z_unten - em.ZAPFEN_HOEHE_MM / 2)
    assert len(stifte.decompose()) == 2
    assert (k.einlage_schrift[0] ^ k.einlagen[0]).volume() < 1e-6
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    assert [x.grund for x in b.zapfen] == [None, None]
    assert b.einlagen[0].volume == pytest.approx(k.einlagen[0].volume(), rel=3e-3)
    for art in (em.SCHRIFT_VERTIEFT, em.SCHRIFT_ERHABEN):
        e.schrift = art
        assert [x.grund for x in em.zapfen_aufloesen(e, em.taschen(e, bib)[0])] == ["schrift", None]


# Export und Vorschau

def test_einlagen_objekte_zwei_teile_je_filament():
    e, bib = _einsatz()
    k = nk.einsatz_netz(e, bib, farben=False, einlagen=True)
    [o] = el.einlagen_objekte(e, bib, koerper=k)
    assert o.art == drucken.ART_EINLAGE and o.zweifarbig
    assert [(t[0], t[2], t[3]) for t in o.teile] == [("Einlage 1", g.FARBE_ZWEITE, 2),
                                                     ("Einlage 1, Schrift", g.FARBE_GRUND, 1)]
    assert all(t[1].is_valid for t in o.teile)
    assert min(t[1].bounding_box().min.Z for t in o.teile) == pytest.approx(0.0, abs=1e-6)
    einfarbig = o.einfarbig_teil
    assert einfarbig is not None and len(einfarbig.solids()) == 1
    vertieft, _b = _einsatz(schrift=em.SCHRIFT_VERTIEFT)
    v = el.einlagen_objekte(vertieft, bib)[0]
    assert len(v.teile) == 1 and v.einfarbig_teil is None
    assert einfarbig.volume == pytest.approx(v.teile[0][1].volume, rel=1e-6)      # wie vertieft (0,4 mm)
    # STEP: einfarbig, ein Teil, aus dem B-Rep
    [s] = el.einlagen_objekte(e, bib, brep=True, einfarbig=True)
    assert len(s.teile) == 1 and s.teile[0][1].volume == pytest.approx(einfarbig.volume, rel=3e-3)
    [s2] = el.einlagen_objekte(e, bib, brep=True)
    assert len(s2.teile) == 2


@pytest.mark.parametrize("drucker", [dr.H2D_EIN, dr.PRUSA_MK3S])
def test_einlagen_3mf_und_stl(tmp_path, drucker):
    """3MF: Einlage Filament 2, Schrift Filament 1 auf jedem Drucker; auf dem einfarbigen ein Hinweis. STL: einfarbig
    mit vertiefter Schrift (wie der zweifarbige Bin)."""
    e, bib = _einsatz()
    d = drucken.einlagen_druck(e, bib, drucker)
    [o] = d.objekte
    assert [nd.teil_filament(t, i) for i, t in enumerate(o.teile, start=1)] == [2, 1]
    hinweis = [h for h in d.hinweise if "mehrfarbigen Drucker" in h]
    assert bool(hinweis) == (not drucker.zweifarbig)
    pfad = tmp_path / "Platte_einlagen.3mf"
    drucken.einlagen_3mf_schreiben(d, pfad, drucker)
    if drucker.slicer == dr.SLICER_BAMBU:
        assert nd.bambu_teile(pfad) == [("Einlage 1", [("Einlage 1", 2), ("Einlage 1, Schrift", 1)])]
    else:
        assert not any(h.startswith("In PrusaSlicer") for h in d.hinweise)        # einfarbig: kein Extruder 2
        text = zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8")
        assert "Einlage 1, Schrift" in text
    stl = drucken.einlagen_stl_schreiben(d.objekte, tmp_path / "Platte_einlagen.stl", drucker)
    p, _normalen = nd.stl_lesen(stl)
    volumen = float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()) / 6
    assert volumen == pytest.approx(o.einfarbig_teil.volume, rel=1e-3)


def test_fuer_einfarbigen_drucker_bin_vertieft_einlage_zweifarbig(tmp_path):
    """Schnelldruck auf dem MK3S: Schrift im Bin wird vertieft (S80), die Einlage bleibt zweifarbig, Bin und
    Einlage passen zusammen (volle Vertiefung)."""
    e, bib = _einsatz()
    em.text_anlegen(e, bib, (0.0, 15.5), "OBEN")                                   # auf der Oberfläche
    erg = drucken.schnelldruck([drucken.Druckteil("Platte", e, bib)], dr.PRUSA_MK3S, tmp_path)
    assert erg.fehler == [] and erg.einlagen_pfad.is_file()
    [o] = erg.einlagen.objekte
    assert len(o.teile) == 2
    assert any("mehrfarbigen Drucker" in h for h in erg.hinweise)


def test_vorschau_schrift_der_einlage_in_grundfarbe():
    e, bib = _einsatz()
    k = nk.netzkern_koerper(e, bib, einlagen=True)
    v = nk.vorschau_netz_manifold(e, bib)
    farbig = sum(len(nk.netz_aus_manifold(x).dreiecke) for x in k.einlagen)
    assert int(v.netz.farbig.sum()) == farbig                                     # nur die Einlage farbig
    grund = len(v.netz.dreiecke) - farbig
    assert grund == len(nk.netz_aus_manifold(m3.Manifold.compose([k.teil, k.einlage_schrift[0]])).dreiecke)
    r = ez.vorschau_netz(e, bib)                                                  # Rückfall aus dem B-Rep
    assert r.netz.farbig is not None and r.netz.farbig.any() and not r.netz.farbig.all()


# Hinweise und Stand

def test_hinweis_zweifarbige_einlage_bei_einfarbigem_standarddrucker(vorgaben):
    e, bib = _einsatz()
    em.farbvorgaben_setzen(em.BODEN_EINLAGE, 0.6, drucker_zweifarbig=False)
    befunde = [x for x in em.pruefen(e, bib) if x.art.startswith("einlage")]
    assert [(x.art, x.text, x.ids) for x in befunde] == [
        ("einlage_zweifarbig", "Die Einlage ist zweifarbig (Schrift in der Grundfarbe) und braucht einen mehrfarbigen "
         "Drucker.", ())]
    from werkzeugkontur.gui_einsatz import ROTE_ARTEN
    assert "einlage_zweifarbig" not in ROTE_ARTEN and "einlage_schrift_duenn" not in ROTE_ARTEN
    ohne, _b = _einsatz(text="", code=False)
    em.text_anlegen(ohne, bib, (0.0, 15.5), "OBEN")                               # nur auf der Oberfläche
    assert not [x for x in em.pruefen(ohne, bib) if x.art.startswith("einlage")]
    em.farbvorgaben_setzen(em.BODEN_EINLAGE, 0.6, drucker_zweifarbig=True)
    assert not [x for x in em.pruefen(e, bib) if x.art.startswith("einlage")]


def test_kern_stand_erhoeht():
    assert tuple(map(int, bdienst.KERN_STAND.split("."))) >= (136, 3)      # Block 136: Formen und Scoop zusammen


@pytest.mark.parametrize("spiel", [0.0, 0.1])
def test_zweifarbig_schraeg_brep_gueltig_und_step(tmp_path, spiel):
    """Text und Code bei krummem Winkel: im B-Rep sind Einlage, Schrift und die einfarbige Fassung gültig, Schrift
    und Einlage durchdringen sich nicht, die einfarbige Fassung ist ein Körper; die STEP der Einlagen entsteht aus
    echten Körpern."""
    e, bib = _einsatz(text="", code=False)
    e.einlage_spiel_mm = spiel
    em.text_anlegen(e, bib, (-10.0, 0.0), "BOA8", drehung_grad=33.3)
    em.code_anlegen(e, bib, (14.0, 0.0), felder=("name",), kante_mm=8.0, drehung_grad=33.3)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    n = nk.netzkern_koerper(e, bib, farben=False, einlagen=True)
    assert not b.warnungen and len(b.einlagen) == len(n.einlagen) == 1
    x, s = b.einlagen[0], b.einlage_schrift[0]
    assert x.is_valid and s is not None and s.is_valid
    schnitt = x & s
    assert (0.0 if schnitt is None else schnitt.volume) < 1e-3
    for k in (x, s):
        schnitt = b.teil & k
        assert (0.0 if schnitt is None else schnitt.volume) < 1e-3
    assert s.volume == pytest.approx(n.einlage_schrift[0].volume(), rel=3e-3)
    ein = ez.einlage_einfarbig(x, s, e)
    assert ein.is_valid and len(ein.solids()) == 1
    assert ein.volume == pytest.approx(nk.einlage_einfarbig(n.einlagen[0], n.einlage_schrift[0], e).volume(),
                                       rel=3e-3)
    pfad, anzahl = drucken.einlagen_step_schreiben(e, bib, tmp_path / "Platte_einlagen.step", dr.H2D_EIN)
    import build123d as bd
    zurueck = bd.import_step(str(pfad))
    assert anzahl == 1 and len(zurueck.solids()) == 1
    assert zurueck.volume == pytest.approx(ein.volume, rel=1e-3)


# Nacharbeit nach der Fable-Prüfung (Block 135)

def test_einfarbige_fassung_in_drucklage_offen_zum_bett():
    """STL- und STEP-Fassung einer zweifarbigen Einlage: die Schrift ist von der Sichtseite her vertieft, also in
    Drucklage zum Bett offen (Schnitt bei 0,05 mm) und unter der Zapfenseite voll (Dicke − 0,05 mm), genau wie die
    echte vertiefte Einlage; in beiden Kernen."""
    e, bib = _einsatz(code=True, text="F7R")
    v, _b = _einsatz(schrift=em.SCHRIFT_VERTIEFT, code=True, text="F7R")
    dicke = e.farbschicht_mm
    [o] = el.einlagen_objekte(e, bib)
    [ov] = el.einlagen_objekte(v, bib)
    ein, echt = o.einfarbig_teil.manifold, ov.teile[0][1].manifold
    leer = el.einlagen_objekte(_ohne_schrift(e), bib)[0].teile[0][1].manifold
    assert ein.slice(0.05).area() < leer.slice(0.05).area() - 5.0                 # offen zum Bett
    assert ein.slice(dicke - 0.05).area() == pytest.approx(leer.slice(dicke - 0.05).area(), rel=1e-6)
    assert (ein.slice(0.05) ^ echt.slice(0.05)).area() == pytest.approx(echt.slice(0.05).area(), rel=1e-6)
    assert ein.volume() == pytest.approx(echt.volume(), rel=1e-6)
    [s] = el.einlagen_objekte(e, bib, brep=True, einfarbig=True)
    [sv] = el.einlagen_objekte(v, bib, brep=True)
    b, bv = s.teile[0][1], sv.teile[0][1]
    assert b.volume == pytest.approx(bv.volume, rel=3e-3)
    unten = ez._als_querschnitt(ez._schnitt(b, 0.05))
    oben = ez._als_querschnitt(ez._schnitt(b, dicke - 0.05))
    assert unten.area() == pytest.approx(ein.slice(0.05).area(), rel=3e-3)
    assert oben.area() == pytest.approx(ein.slice(dicke - 0.05).area(), rel=3e-3)


def test_brep_drucklage_nicht_gespiegelt_gegen_netzkern():
    """Die Schrift der B-Rep-Einlage in Drucklage deckt sich mit der des Netzkerns (nicht nur im Rahmen)."""
    e, bib = _einsatz(code=False, text="F7R")
    [(_e, sn)] = el.einlage_teile(e, bib)
    b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=False, einlagen=True)
    _eb, sb = ez.druck_lage_einlage(b.einlagen[0], b.einlage_schrift[0])
    a = sn.slice(0.05)
    q = ez._als_querschnitt(ez._schnitt(sb, 0.05))
    assert (a ^ q).area() == pytest.approx(a.area(), rel=5e-3)
    assert (q - a).area() < 5e-3 * a.area()
    assert (q.mirror((0.0, 1.0)) - a).area() > 0.2 * a.area()                     # gespiegelt passte nicht


def _farben_prusa(pfad) -> dict:
    """Teilname → Anzeigefarbe (#RRGGBB) aus der PrusaSlicer-Variante der 3MF."""
    import xml.etree.ElementTree as ET
    ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
    wurzel = ET.fromstring(zipfile.ZipFile(pfad).read("3D/3dmodel.model"))
    farben = {}
    for gruppe in wurzel.iter(f"{ns}basematerials"):
        farben[gruppe.get("id")] = [b.get("displaycolor") for b in gruppe.iter(f"{ns}base")]
    return {o.get("name"): farben[o.get("pid")][int(o.get("pindex") or 0)][:7].upper()
            for o in wurzel.iter(f"{ns}object") if o.get("pid") in farben}


def test_prusa_3mf_farbe_je_teil_und_hinweise(tmp_path):
    """PrusaSlicer: die Einlage trägt die zweite Farbe, die Schrift die Grundfarbe (Filament weist man dort im Slicer
    zu, der Hinweis nennt die Schrift, Labels nur, wenn es welche gibt)."""
    e, bib = _einsatz()
    for drucker in (dr.PRUSA_MK3S, replace(dr.H2D_EIN, slicer=dr.SLICER_PRUSA)):
        d = drucken.einlagen_druck(e, bib, drucker)
        pfad = tmp_path / f"{drucker.zweifarbig}_einlagen.3mf"
        drucken.einlagen_3mf_schreiben(d, pfad, drucker)
        farben = _farben_prusa(pfad)
        assert farben["Einlage 1"] == "#E88A2B" and farben["Einlage 1, Schrift"] != "#E88A2B"
        prusa = [h for h in d.hinweise if h.startswith("In PrusaSlicer")]
        if drucker.zweifarbig:
            assert prusa == ["In PrusaSlicer die Einlagen dem zweiten Extruder zuweisen, die Schrift in den Einlagen "
                             "dem ersten."]
        else:
            assert prusa == [] and any("mehrfarbigen Drucker" in h for h in d.hinweise)


def test_hinweis_vertiefte_schrift_nur_mit_schrift_im_bin():
    e, bib = _einsatz()
    assert not [h for h in drucken.fuer_drucker(e, dr.PRUSA_MK3S, bib)[1] if "vertieft" in h]
    em.text_anlegen(e, bib, (0.0, 15.5), "OBEN")                                   # auf der Oberfläche
    assert [h for h in drucken.fuer_drucker(e, dr.PRUSA_MK3S, bib)[1] if "vertieft" in h]
    assert [h for h in drucken.fuer_drucker(_einsatz()[0], dr.PRUSA_MK3S)[1] if "vertieft" in h]   # ohne Einträge


def test_automatische_zapfen_meiden_zweifarbige_schrift_nicht():
    """Code 24 mm bei x = 17,5 reicht bis in die Ecken der Einlage: zweifarbig trägt die Schrift, die Zapfen stehen
    wie ohne Schrift; vertieft weichen sie aus."""
    e, bib = _einsatz(text="", code=False)
    em.code_anlegen(e, bib, (17.5, 0.0), felder=("name",), kante_mm=24.0)
    ohne = el.zapfen_automatisch(_ohne_schrift(e), bib)
    flaeche = el.zapfen_automatisch(e, bib)
    assert len(ohne) == 2 and np.allclose(flaeche, ohne)
    gesperrt = el.zapfen_automatisch(replace(e, schrift=em.SCHRIFT_VERTIEFT), bib)
    assert len(gesperrt) != 2 or not np.allclose(gesperrt, ohne)


def test_druckauftrag_mit_zweifarbiger_einlage(tmp_path, vorgaben):
    from werkzeugkontur import ablage as ab
    from werkzeugkontur import schubladen as sb
    from werkzeugkontur import stueckliste as st
    from werkzeugkontur.einsatzmodell import H2D_EINE_DUESE
    e, bib = _einsatz()
    a = ab.Ablage(tmp_path / "Haupt")
    e.kennung = "platte"
    ab.json_schreiben(e.nach_json(), a.einsaetze / "Platte.json")
    s = sb.Schublade("s1", "Werkstatt", 1, 2)
    s.einsaetze = [sb.Posten("platte", 1)]
    em.farbvorgaben_setzen(em.BODEN_EINLAGE, 0.6, True)
    stl = st.erstellen([(s, None)], H2D_EINE_DUESE, ab.einsaetze(a), bib)
    erg = st.druckauftrag_schreiben(stl, tmp_path / "A", bib, H2D_EINE_DUESE, "3mf", drucker=dr.H2D_EIN)
    einlagen = [p for p in erg.pfade if p.name.endswith("_einlagen.3mf")]
    assert len(einlagen) == 1, erg.fehler
    assert nd.bambu_teile(einlagen[0]) == [("Einlage 1", [("Einlage 1", 2), ("Einlage 1, Schrift", 1)])]
