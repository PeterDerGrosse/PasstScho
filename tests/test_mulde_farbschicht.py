# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 132: Griffmulde knapp unter einem farbigen Boden (offener Punkt aus Block 129 Spur B).

Die gebauten Tiefen der Mulden (`einsatzmodell.mulden_tiefen`) halten Abstand zu den Böden der Taschen, Formen und
Zonen, und eine Mulde endet nie in der Farbschicht eines farbigen Bodens, den sie schneidet: sie rückt über ihn.
Netzkern und B-Rep bauen mit denselben Tiefen, die Einlagen und die Zapfenprüfung rechnen mit ihnen.
"""

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import netzkern as nk
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)
ABSTAND = em.MULDE_ABSTAND_MM


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


# Tasche 7 mm tief und Offset 1 mm wie vor dem 10.12.2026 (Höhen und Raster unten hängen daran)
BIB = {"klotz": Eintrag("Klotz", _rechteck(40.0, 30.0), hoehe_mm=7.0, kennung="klotz")}


def _mit_tasche(farbig: bool = True) -> tuple[em.Einsatz, float]:
    """Bin 2 × 2 mit einer Tasche 40 × 30 um die Mitte (Bin x −20 … 20); liefert Einsatz und Taschentiefe."""
    e = em.Einsatz(breite=2, tiefe=2, groesse_automatisch=False, fase_mm=0.0, offset_mm=1.0)
    e.boden_farbig = farbig
    e.werkzeuge.append(em.Platzierung("klotz", 0.0, 0.0))
    return e, em.taschen(e, BIB)[0][0].tiefe_mm


def _mit_form(farbig_form: bool = True) -> em.Einsatz:
    """Voller Bin 2 × 2 mit Kreis Ø 22 mm, 8 mm tief, um die Mitte."""
    e = em.Einsatz(breite=2, tiefe=2, groesse_automatisch=False, fase_mm=0.0)
    e.boden_farbig = True
    kreis, _ = em.form_anlegen(e, {}, em.FORM_KREIS, (0.0, 0.0), 22.0, tiefe_mm=8.0)
    kreis.farbiger_boden = farbig_form
    return e


def _tiefen(e: em.Einsatz) -> list[float]:
    liste, _ = em.taschen(e, BIB)
    return em.mulden_tiefen(e, liste, em.mulden_aufloesen(e, liste))


# Modell: gebaute Tiefen

@pytest.mark.parametrize("unter", [0.02, 0.3, "fast_dicke"])
def test_mulde_in_der_farbschicht_der_tasche_rueckt_ueber_den_boden(unter):
    e, t = _mit_tasche()
    d = e.farbschicht_mm - 0.02 if unter == "fast_dicke" else unter
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + d, breite_mm=12.0)
    (tiefe,) = _tiefen(e)
    assert tiefe <= t - ABSTAND + 1e-9 and tiefe > t - e.farbschicht_mm - 2 * ABSTAND


def test_mulde_durch_die_schicht_neben_dem_boden_und_ohne_farbe_bleibt():
    e, t = _mit_tasche()
    tief = t + e.farbschicht_mm + 0.2                                # schneidet die Schicht ganz durch
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=tief, breite_mm=12.0)
    em.mulde_anlegen(e, BIB, (-34.0, 30.0), (34.0, 30.0), tiefe_mm=t + 0.3, breite_mm=12.0)   # neben der Tasche
    assert _tiefen(e) == pytest.approx([tief, t + 0.3])
    aus, t = _mit_tasche(farbig=False)
    em.mulde_anlegen(aus, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    assert _tiefen(aus) == pytest.approx([t + 0.3])                  # ohne Farbschicht nur der Abstand
    em.mulde_anlegen(aus, BIB, (-30.0, 10.0), (-15.0, 10.0), tiefe_mm=t + 0.02, breite_mm=12.0)
    assert _tiefen(aus)[1] == pytest.approx(t + 0.02 - 2 * ABSTAND)


def test_form_und_zone_zaehlen_wie_taschen():
    # Boden der Form: Abstand immer, Farbschicht nur mit „Farbiger Boden“
    e = _mit_form()
    em.mulde_anlegen(e, {}, (-20.0, 0.0), (0.0, 0.0), tiefe_mm=8.3, breite_mm=12.0)
    assert _tiefen(e)[0] == pytest.approx(8.0 - ABSTAND)
    ohne = _mit_form(farbig_form=False)
    em.mulde_anlegen(ohne, {}, (-20.0, 0.0), (0.0, 0.0), tiefe_mm=8.3, breite_mm=12.0)
    em.mulde_anlegen(ohne, {}, (-20.0, 5.0), (0.0, 5.0), tiefe_mm=8.02, breite_mm=12.0)
    assert _tiefen(ohne) == pytest.approx([8.3, 8.02 - 2 * ABSTAND])
    # Zone: rechter Teil der Tasche 2 mm tiefer, Mulde 0,3 mm unter ihrem Boden
    z, t = _mit_tasche()
    p = z.werkzeuge[0]
    p.linien.append(em.Schnittlinie([(20.0, -3.0), (20.0, 33.0)]))       # teilt bei Bin x = 0
    p.zonen.append(em.Zone(30.0, 15.0, tiefe_mm=2.0))
    em.mulde_anlegen(z, BIB, (30.0, 0.0), (10.0, 0.0), tiefe_mm=t + 2.3, breite_mm=12.0)
    assert _tiefen(z)[0] == pytest.approx(t + 2.0 - ABSTAND)


# Geometrie: die Farbschicht bleibt ganz

def _farbvolumen(e: em.Einsatz, brep: bool = False) -> float:
    if brep:
        return ez.einsatz_koerper(e, BIB, UNBEGRENZT, bin_gemerkt=True, farben=True).farbe.volume
    return nk.netzkern_koerper(e, BIB).farbe.volume()


def test_farbschicht_unter_tasche_bleibt_ganz_netz_und_brep():
    leer, t = _mit_tasche()
    ohne_netz, ohne_brep = _farbvolumen(leer), _farbvolumen(leer, brep=True)
    for d in (0.02, 0.3, leer.farbschicht_mm - 0.02):
        e, _ = _mit_tasche()
        em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + d, breite_mm=12.0)
        assert _farbvolumen(e) == pytest.approx(ohne_netz, rel=1e-4)
    e, _ = _mit_tasche()
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    assert _farbvolumen(e, brep=True) == pytest.approx(ohne_brep, rel=1e-4)
    # tiefer als die Schicht: schneidet sie durch wie bisher
    e, _ = _mit_tasche()
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + leer.farbschicht_mm + 0.2, breite_mm=12.0)
    assert _farbvolumen(e) < ohne_netz - 5.0


def test_farbschicht_unter_form_bleibt_ganz():
    leer = _mit_form()
    ohne = _farbvolumen(leer)
    e = _mit_form()
    em.mulde_anlegen(e, {}, (-20.0, 0.0), (0.0, 0.0), tiefe_mm=8.3, breite_mm=12.0)
    assert _farbvolumen(e) == pytest.approx(ohne, rel=1e-3)
    assert _farbvolumen(e, brep=True) == pytest.approx(_farbvolumen(leer, brep=True), rel=1e-4)


# Einlage und Zapfen rechnen mit der gebauten Tiefe

def test_einlage_und_zapfen_mit_gebauter_tiefe():
    e, t = _mit_tasche(farbig=False)
    e.boden_einlage = True
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    liste, _ = em.taschen(e, BIB)
    mulden = em.mulden_aufloesen(e, liste)
    schale = em.schale(e, liste)
    tiefen = em.mulden_tiefen(e, liste, mulden)
    ((_, hoehe),) = em.einlage_mulden(e, mulden, schale, tiefen)
    assert hoehe > schale.oberkante_mm - t                           # Muldenboden über dem Taschenboden
    # Zapfen im Umriss der Mulde, aber in der Tasche: die Mulde reicht nicht unter den Boden, er trägt
    (z,) = em.zapfen_pruefen(e, [(-15.0, 0.0)], liste, schale)
    assert z.wirksam


def test_stand_schluessel_mitgedruckt_mit_mulde_zaehlt_die_schichtdicke():
    from werkzeugkontur import brep_dienst as bdienst
    e, t = _mit_tasche()
    s = bdienst.stand_schluessel(e, BIB)
    e.farbschicht_mm = 1.0
    assert bdienst.stand_schluessel(e, BIB) == s                     # ohne Mulde wie bisher
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    mit = bdienst.stand_schluessel(e, BIB)
    e.farbschicht_mm = 0.6
    assert bdienst.stand_schluessel(e, BIB) != mit


def test_mulde_auf_der_verlaengerten_kante_neben_der_tasche_bleibt():
    """Achse auf der Verlängerung einer Taschenkante (Rastung, Fluchten), aber weit daneben: kein Treffer."""
    e, t = _mit_tasche()
    umriss = em._offset_umriss_gemerkt(em.taschen(e, BIB)[0][0])
    oben = float(umriss[:, 1].max())
    assert (umriss[:, 1] > oben - 1e-6).sum() >= 2                 # gerade obere Kante
    em.mulde_anlegen(e, BIB, (35.0, oben), (40.0, oben), tiefe_mm=t + 0.3, breite_mm=4.0)
    assert _tiefen(e) == pytest.approx([t + 0.3])


# Nacharbeit nach der Fable-Prüfung

def test_hoehe_automatisch_mit_gebauter_muldentiefe():
    for farbig, oberkante in ((True, 14.0), (False, 21.0)):
        e, t = _mit_tasche(farbig)
        e.hoehe = None
        liste, _ = em.taschen(e, BIB)
        assert em.schale(e, liste).oberkante_mm == 14.0
        em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
        liste, _ = em.taschen(e, BIB)
        assert em.schale(e, liste).oberkante_mm == oberkante        # angehoben: keine Höheneinheit mehr


def test_hinweis_wenn_die_farbschicht_die_mulde_anhebt():
    e, t = _mit_tasche()
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    em.mulde_anlegen(e, BIB, (-30.0, 10.0), (-15.0, 10.0), breite_mm=12.0)          # Standard: Taschentiefe
    hinweise = [b for b in em.pruefen(e, BIB, UNBEGRENZT) if b.art == "mulde_angehoben"]
    befunde = em.pruefen(e, BIB, UNBEGRENZT)
    assert not [b for b in befunde if b.art == "mulde"]                 # nicht „zu tief, begrenzt“
    assert len(hinweise) == 1 and "angehoben" in hinweise[0].text and "Farbschicht" in hinweise[0].text
    assert hinweise[0].mulde_id == em.mulden(e, BIB)[0].id and hinweise[0].wert_mm == pytest.approx(0.35)
    aus, t = _mit_tasche(farbig=False)
    em.mulde_anlegen(aus, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    assert not [b for b in em.pruefen(aus, BIB, UNBEGRENZT) if b.art == "mulde_angehoben"]


def test_gestaffelte_boeden_zaehlen_wo_die_mulde_liegt():
    """Zone ersetzt den Taschenboden: eine Mulde 0,3 mm unter dem Taschenboden, die nur über der tieferen Zone liegt,
    erreicht keinen Boden und bleibt; über beiden Teilen rückt sie über den Taschenboden."""
    z, t = _mit_tasche()
    p = z.werkzeuge[0]
    p.linien.append(em.Schnittlinie([(20.0, -3.0), (20.0, 33.0)]))       # teilt bei Bin x = 0
    p.zonen.append(em.Zone(30.0, 15.0, tiefe_mm=2.0))                    # rechter Teil 2 mm tiefer
    em.mulde_anlegen(z, BIB, (30.0, 0.0), (10.0, 0.0), tiefe_mm=t + 0.3, breite_mm=6.0)
    em.mulde_anlegen(z, BIB, (-8.0, 8.0), (8.0, 8.0), tiefe_mm=t + 0.3, breite_mm=6.0)
    assert _tiefen(z) == pytest.approx([t + 0.3, t - ABSTAND])


def test_stand_schluessel_mit_mulde_an_der_platzierung():
    from werkzeugkontur import brep_dienst as bdienst
    e, t = _mit_tasche()
    em.mulde_anlegen(e, BIB, (-10.0, 0.0), (10.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    assert e.werkzeuge[0].mulden and not e.mulden                       # hängt am Werkzeug
    s = bdienst.stand_schluessel(e, BIB)
    e.farbschicht_mm = 1.0
    assert bdienst.stand_schluessel(e, BIB) != s


def test_flache_breite_mulde_netzkern_gleich_brep():
    e, t = _mit_tasche()
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-12.0, 0.0), tiefe_mm=t + 0.3, breite_mm=30.0)   # flache Schale
    (m,) = em.mulden(e, BIB)
    assert m.wandtiefe_mm == 0.0 and _tiefen(e)[0] < t
    netz = nk.netzkern_koerper(e, BIB)
    brep = ez.einsatz_koerper(e, BIB, UNBEGRENZT, bin_gemerkt=True, farben=True)
    assert not netz.warnungen and not brep.warnungen
    assert netz.teil.volume() == pytest.approx(brep.teil.volume, rel=1e-3)
    assert netz.farbe.volume() == pytest.approx(brep.farbe.volume, rel=2e-3)
    leer, _ = _mit_tasche()
    assert netz.farbe.volume() == pytest.approx(_farbvolumen(leer), rel=1e-3)


def test_mulden_scheitern_einlage_in_beiden_kernen_ganz(monkeypatch):
    """Scheitern die Mulden, spart keiner der Kerne die Einlage in ihrem Umriss aus (wie ohne Mulde)."""
    def einlagen(e):
        n = nk.netzkern_koerper(e, BIB, farben=False, einlagen=True)
        b = ez.einsatz_koerper(e, BIB, UNBEGRENZT, farben=False, einlagen=True)
        return sorted(x.volume() for x in n.einlagen), sorted(x.volume for x in b.einlagen)

    leer, t = _mit_tasche(farbig=False)
    leer.boden_einlage = True
    ohne_n, ohne_b = einlagen(leer)
    e, _ = _mit_tasche(farbig=False)
    e.boden_einlage = True
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-10.0, 0.0), tiefe_mm=t + 2.0, breite_mm=12.0)
    mit_n, _mit_b = einlagen(e)
    assert sum(mit_n) < sum(ohne_n) - 1.0                            # geschnitten: Umriss ausgespart

    def scheitert(*_a, **_k):
        raise ValueError("Probe")

    monkeypatch.setattr(nk, "_mulden", scheitert)
    monkeypatch.setattr(ez, "_muldenschnitte", scheitert)
    n, b = einlagen(e)
    assert n == pytest.approx(ohne_n, rel=5e-3) and b == pytest.approx(ohne_b, rel=5e-3)


# Zweite Nacharbeit: Laufzeit und Befunde bei begrenzter Höhe

def _grosser_bin() -> em.Einsatz:
    """Bin 5 × 4 mit 12 Taschen und 3 Mulden 190 × 25 mm, 0,3 mm unter dem farbigen Boden."""
    e = em.Einsatz(breite=5, tiefe=4, groesse_automatisch=False)
    e.boden_farbig = True
    for x in (-67.5, -22.5, 22.5, 67.5):
        for y in (-45.0, 0.0, 45.0):
            e.werkzeuge.append(em.Platzierung("klotz", x, y))
    t = em.taschen(e, BIB)[0][0].tiefe_mm
    for y in (-45.0, 0.0, 45.0):
        e.mulden.append(em.Griffmulde(-95.0, y, 95.0, y, breite_mm=25.0, tiefe_mm=t + 0.3))
    return e


def test_grosser_bin_wenige_proben_und_gemerkt(monkeypatch):
    e = _grosser_bin()
    liste, _ = em.taschen(e, BIB)
    mulden = em.mulden_aufloesen(e, liste)
    em._MULDEN_TIEFEN.clear()
    em._MULDEN_BOEDEN.clear()
    original, proben = em.boden_tiefe, []

    def zaehlen(punkte, *args):
        proben.append(len(punkte))
        return original(punkte, *args)

    monkeypatch.setattr(em, "boden_tiefe", zaehlen)
    tiefen = em.mulden_tiefen(e, liste, mulden)
    assert all(t < liste[0].tiefe_mm for t in tiefen)                # alle angehoben
    assert 0 < sum(proben) < 15000                                   # grob und an den Rändern fein, nicht 3 × 84 605
    proben.clear()
    assert em.mulden_tiefen(e, liste, mulden) == tiefen and not proben   # je Stand gemerkt
    em.pruefen(e, BIB, UNBEGRENZT)
    assert not proben                                                # `pruefen` und Höhe rechnen nichts neu


def test_begrenzt_durch_die_hoehe_bleibt_rot_mit_gewuenscht():
    e, t = _mit_tasche()
    e.hoehe = 2                                                      # Platz 7,25 mm
    em.mulde_anlegen(e, BIB, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=20.0, breite_mm=12.0)
    befunde = em.pruefen(e, BIB, UNBEGRENZT)
    rot = [b for b in befunde if b.art == "mulde"]
    assert len(rot) == 1 and "20" in rot[0].text                     # „zu tief (20 mm), auf 7,25 mm begrenzt“
    assert [b for b in befunde if b.art == "mulde_angehoben"]        # gebaut trotzdem über dem Boden


def test_tasche_fuellt_den_platz_farbschicht_ist_der_grund():
    bib = {"klotz": Eintrag("Klotz", _rechteck(40.0, 30.0), hoehe_mm=7.25, kennung="klotz")}   # Tasche 7,25 mm
    e = em.Einsatz(breite=2, tiefe=2, groesse_automatisch=False, fase_mm=0.0, offset_mm=1.0)
    e.boden_farbig = True
    e.werkzeuge.append(em.Platzierung("klotz", 0.0, 0.0))
    liste, _ = em.taschen(e, bib)
    t = liste[0].tiefe_mm
    assert em.platz_mm(e, liste) == pytest.approx(t)                 # Tasche füllt den Platz
    em.mulde_anlegen(e, bib, (-30.0, 0.0), (-15.0, 0.0), tiefe_mm=t + 0.3, breite_mm=12.0)
    befunde = em.pruefen(e, bib, UNBEGRENZT)
    assert not [b for b in befunde if b.art == "mulde"]
    (hinweis,) = [b for b in befunde if b.art == "mulde_angehoben"]
    assert hinweis.wert_mm == pytest.approx(0.35)
    liste, _ = em.taschen(e, bib)
    assert em.schale(e, liste).oberkante_mm == 14.0


# Dritte Nacharbeit: schmale Mulden gegen ein feines Referenzraster

def test_schmale_mulden_wie_referenzraster_0_1_mm(monkeypatch):
    """Grobes Raster mit Linien auf Achse und Enden gegen ein durchgehend feines Raster von 0,1 mm, auch für schmale
    Mulden ganz in der Tasche, an Ecken und Kanten: angehoben oder nicht wie die Referenz, die Tiefe höchstens einen
    Schritt anders (feine Proben 0,25 mm: am Rand eines Bodens kann die Referenz einen Schritt weiter heben)."""
    import random
    zufall = random.Random(132)
    faelle = []
    for _ in range(60):
        breite = zufall.uniform(2.0, 7.0)
        mitte = (zufall.uniform(-24.0, 24.0), zufall.uniform(-19.0, 19.0))
        winkel = zufall.uniform(0.0, math.pi)
        halb = zufall.uniform(0.0, 6.0)
        a = (mitte[0] - halb * math.cos(winkel), mitte[1] - halb * math.sin(winkel))
        b = (mitte[0] + halb * math.cos(winkel), mitte[1] + halb * math.sin(winkel))
        faelle.append((a, b, breite, zufall.uniform(0.02, 0.7)))
    faelle += [((-5.0, 0.0), (5.0, 0.0), 3.0, d) for d in (0.06, 0.3, 0.6)]       # ganz in der Tasche
    faelle += [((-20.0, -15.0), (-20.0, -15.0), 5.0, 0.1), ((20.0, 15.0), (24.0, 18.0), 5.0, 0.1)]   # Ecken

    def tiefen(fein: bool) -> list[tuple[float, bool]]:
        em._MULDEN_TIEFEN.clear()
        em._MULDEN_BOEDEN.clear()
        with monkeypatch.context() as mp:
            if fein:
                mp.setattr(em, "MULDE_RASTER_MM", 0.1)
                mp.setattr(em, "MULDE_PROBE_MM", 0.1)
            ergebnis = []
            for a, b, breite, d in faelle:
                e, t = _mit_tasche()
                em.mulde_anlegen(e, BIB, a, b, tiefe_mm=t + d, breite_mm=breite)
                liste, _ = em.taschen(e, BIB)
                ergebnis.append(em.mulden_tiefen_gruende(e, liste, em.mulden_aufloesen(e, liste))[0])
            return ergebnis

    grob, referenz = tiefen(False), tiefen(True)
    abweichend = [(f, g, r) for f, g, r in zip(faelle, grob, referenz)
                  if g[1] != r[1] or abs(g[0] - r[0]) > ABSTAND + 1e-9]
    assert not abweichend
    assert sum(abs(g[0] - r[0]) > 1e-9 for g, r in zip(grob, referenz)) <= 3                 # fast immer gleich
