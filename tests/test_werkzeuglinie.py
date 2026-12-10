# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 144 Spur C2: Werkzeuglinie im Einsatz und im Druck, ohne Qt.

Modell (Felder, JSON, Vorgaben, Überschreibung je Werkzeug), Geometrie des Bands (`netzkern.linien_baender`),
zweifarbiger Körper in beiden Kernen, Einlage ohne Linie, Prüfung gegen das Mindestmodul, Zeichnung und Stand.
"""

import math

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatz_export as ex
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gridfinity as g
from werkzeugkontur import netzkern as nk
from werkzeugkontur.bibliothek import Eintrag, Linie
from werkzeugkontur.export import LAYER_LINIE
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.sprache import tx

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _poly(p) -> Kontur:
    return Kontur([Segment(tuple(map(float, p[i])), tuple(map(float, p[(i + 1) % len(p)]))) for i in range(len(p))])


# Schraubendreher entlang x: Griff 0..50 (22 mm breit), Schaft 50..90 (8 mm), Spitze 90..105 verjüngt auf 3 mm.
# Tasche als Gummiband (Hülle), Linie die echte Silhouette.
SILHOUETTE = [(0, -11), (50, -11), (50, -4), (90, -4), (105, -1.5), (105, 1.5), (90, 4), (50, 4), (50, 11), (0, 11)]
HUELLE = [(0, -11), (50, -11), (105, -1.5), (105, 1.5), (50, 11), (0, 11)]


def _sd(einzug: float = 0.0, linie=SILHOUETTE) -> Eintrag:
    return Eintrag("SD", _poly(HUELLE), hoehe_mm=12.0, kennung="sd",
                   linie=Linie(_poly(linie), False, einzug) if linie is not None else None)


def _einsatz(art=em.BODEN_ZWEIFARBIG, **platzierung) -> em.Einsatz:
    e = em.Einsatz(breite=3, tiefe=1, groesse_automatisch=False, werkzeuge=[em.Platzierung("sd", 0.0, 0.0,
                                                                                            **platzierung)])
    e.bodenart = art
    return e


def _band(e, bib):
    liste, _ = em.taschen(e, bib)
    return liste, nk.linien_baender(e, liste)


def _innenpunkte(band: m3.CrossSection) -> np.ndarray:
    """Punkte sicher im Band: Ecken des um 0,05 mm geschrumpften Bands."""
    klein = band.offset(-0.05, m3.JoinType.Miter)
    return np.vstack([np.asarray(q, dtype=float) for q in klein.to_polygons()])


def _breite_bei(band: m3.CrossSection, x: float) -> list[tuple[float, float]]:
    """Stücke des Bands auf der Senkrechten bei x (Schnitt mit einem 0,02 mm schmalen Streifen)."""
    streifen = m3.CrossSection.square((0.02, 200.0)).translate((x - 0.01, -100.0))
    teile = [t for t in (band ^ streifen).decompose() if t.area() > 1e-9]
    return sorted((float(t.bounds()[1]), float(t.bounds()[3])) for t in teile)


# Modell


def test_standard_und_json_rundlauf_alt_und_neu():
    e = em.Einsatz()
    assert e.werkzeuglinie is True and e.linie_breite_mm == 1.0 and e.linie_abstand_mm == 1.0
    d = e.nach_json()
    assert not {"werkzeuglinie", "linie_breite_mm", "linie_abstand_mm"} & set(d)      # alte Dateien bleiben gleich
    alt = em.Einsatz.aus_json({"format": 1, "werkzeuge": [{"kennung": "sd"}]})
    assert alt.werkzeuglinie is True and alt.linie_breite_mm == 1.0 and alt.linie_abstand_mm == 1.0
    p = alt.werkzeuge[0]
    assert p.linie is None and p.linie_breite_mm is None and p.linie_abstand_mm is None
    assert not {"linie", "linie_breite_mm", "linie_abstand_mm"} & set(p.nach_json())
    e = em.Einsatz(werkzeuglinie=False, linie_breite_mm=0.8, linie_abstand_mm=2.0,
                   werkzeuge=[em.Platzierung("sd", linie=True, linie_abstand_mm=1.5)])
    neu = em.Einsatz.aus_json(e.nach_json())
    assert (neu.werkzeuglinie, neu.linie_breite_mm, neu.linie_abstand_mm) == (False, 0.8, 2.0)
    q = neu.werkzeuge[0]
    assert (q.linie, q.linie_breite_mm, q.linie_abstand_mm) == (True, None, 1.5)
    assert neu.nach_json() == e.nach_json()


def test_abstand_unter_0_1_wird_auf_0_1_begrenzt():
    """Mindestabstand 0,1 mm (Entscheidung Peter, Block 144f), Standard weiter 1 mm."""
    assert em.LINIE_ABSTAND_MIN_MM == 0.1 and em.LINIE_ABSTAND_MM == 1.0
    roh = em.Einsatz(werkzeuge=[em.Platzierung("sd", linie_abstand_mm=0.3)]).nach_json()
    assert roh["werkzeuge"][0]["linie_abstand_mm"] == 0.3
    roh["linie_abstand_mm"] = 0.2
    e = em.Einsatz.aus_json(roh)
    assert e.linie_abstand_mm == 0.2 and e.werkzeuge[0].linie_abstand_mm == 0.3
    roh["linie_abstand_mm"] = 0.05
    roh["werkzeuge"][0]["linie_abstand_mm"] = 0.0
    e = em.Einsatz.aus_json(roh)
    assert e.linie_abstand_mm == 0.1 and e.werkzeuge[0].linie_abstand_mm == 0.1
    # auch ein Wert, der am Laden vorbei gesetzt wurde, wirkt höchstens mit 0,1 mm
    e.linie_abstand_mm = 0.01
    e.werkzeuge[0].linie_abstand_mm = None
    t = em.taschen(e, {"sd": _sd()})[0][0]
    assert t.linie_abstand_mm == 0.1
    assert em.linie_abstand_begrenzt(0.0) == 0.1 and em.linie_breite_begrenzt(-1) == em.LINIE_BREITE_MIN_MM


def test_ueberschreibung_je_werkzeug():
    e = _einsatz()
    e.werkzeuge.append(em.Platzierung("sd", 0.0, 0.0, linie=False))
    e.werkzeuge.append(em.Platzierung("sd", 0.0, 0.0, linie_breite_mm=2.0, linie_abstand_mm=3.0))
    liste, _ = em.taschen(e, {"sd": _sd()})
    assert [(t.linie_an, t.linie_breite_mm, t.linie_abstand_mm) for t in liste] == [
        (True, 1.0, 1.0), (False, 1.0, 1.0), (True, 2.0, 3.0)]
    e.werkzeuglinie = False                                    # Standard aus: nur das eingeschaltete Werkzeug
    e.werkzeuge[1].linie = True
    liste, _ = em.taschen(e, {"sd": _sd()})
    assert [t.linie_an for t in liste] == [False, True, False]
    assert e.werkzeuge[1].linie_ueberschrieben and not e.werkzeuge[0].linie_ueberschrieben
    # ohne Linienebene nie an
    t = em.taschen(_einsatz(), {"sd": _sd(linie=None)})[0][0]
    assert not t.linie_an and not em.linie_wirksam(_einsatz(), t)


def test_vorgaben_mit_werkzeuglinie():
    try:
        e = em.Einsatz(werkzeuglinie=False, linie_breite_mm=1.5, linie_abstand_mm=2.0)
        v = em.einsatz_vorgaben_aus(e, {}, felder=em.EINSATZ_VORGABE_LINIE)
        assert v == {"werkzeuglinie": False, "linie_breite_mm": 1.5, "linie_abstand_mm": 2.0}
        em.einsatz_vorgaben_setzen(v)
        neu = em.einsatz_neu()
        assert (neu.werkzeuglinie, neu.linie_breite_mm, neu.linie_abstand_mm) == (False, 1.5, 2.0)
        assert em.einsatz_vorgaben_pruefen({"linie_abstand_mm": 0.2})["linie_abstand_mm"] == 0.2
        assert em.einsatz_vorgaben_pruefen({"linie_abstand_mm": 0.05})["linie_abstand_mm"] == 0.1
        assert ("werkzeuglinie", em.EINSATZ_VORGABE_LINIE) in em.EINSATZ_VORGABE_ZEILEN
    finally:
        em.einsatz_vorgaben_setzen({})


# Geometrie des Bands


def test_band_liegt_im_farbbereich_und_im_abstand():
    e, bib = _einsatz(), {"sd": _sd()}
    liste, baender = _band(e, bib)
    band = baender[liste[0].platzierung.id]
    stufen = em.stufen(e, liste)
    punkte = _innenpunkte(band)
    assert em.farbig_an(e, punkte, liste, stufen).all()
    # Abstand: außen mindestens 1 mm innerhalb der Linie, Breite 1 mm
    linie = m3.CrossSection([nk.kontur_polygon(liste[0].linie)[::-1]], m3.FillRule.NonZero)
    assert (band - linie.offset(-1.0 + 0.02, m3.JoinType.Round, 2.0, 64)).area() < 1e-3
    # am Griff (22 mm breit) zwei Stücke je 1 mm, 1 mm innen
    x = liste[0].nach_bin(np.array([[25.0, 0.0]]))[0, 0]
    stuecke = _breite_bei(band, x)
    assert len(stuecke) == 2
    for (y0, y1), soll in zip(stuecke, (-10.0, 9.0)):
        assert abs(y1 - y0 - 1.0) < 0.02 and abs(y0 - soll) < 0.02


def test_einzug_der_linie_steckt_schon_in_der_kontur():
    """Die gespeicherte Linie enthält ihren Einzug; das Band beginnt nur noch „Abstand“ weiter innen."""
    eingezogen = [(x + (0.5 if x == 0 else 0), y - math.copysign(0.5, y)) for x, y in
                  [(0, -11), (50, -11), (50, 11), (0, 11)]]
    e = _einsatz()
    liste, baender = _band(e, {"sd": _sd(einzug=0.5, linie=eingezogen)})
    band = baender[liste[0].platzierung.id]
    x = liste[0].nach_bin(np.array([[25.0, 0.0]]))[0, 0]
    unten = _breite_bei(band, x)[0]
    assert abs(unten[0] - (-11.0 + 0.5 + 1.0)) < 0.02          # Einzug 0,5 + Abstand 1,0 ab Werkzeugkante


def test_duenne_stelle_ohne_band_breite_stelle_mit_zwei():
    e, bib = _einsatz(), {"sd": _sd()}
    liste, baender = _band(e, bib)
    band, t = baender[liste[0].platzierung.id], liste[0]
    assert len(_breite_bei(band, t.nach_bin(np.array([[70.0, 0.0]]))[0, 0])) == 2      # Schaft 8 mm
    assert _breite_bei(band, t.nach_bin(np.array([[103.0, 0.0]]))[0, 0]) == []         # Spitze ~3,5 mm
    # ein durchgehend 3 mm schmaler Schaft bekommt gar kein Band, auch keinen Keil
    schaft = [(0, -1.5), (60, -1.5), (60, 1.5), (0, 1.5)]
    eintrag = Eintrag("Schaft", _poly(schaft), hoehe_mm=5.0, kennung="sd", linie=Linie(_poly(schaft), False, 0.0))
    liste, baender = _band(_einsatz(), {"sd": eintrag})
    assert baender == {}


def test_kein_vollfuellen_an_der_spitze():
    """Wo es eng wird, endet das Band: die beiden Linien laufen in einem runden Bogen um eine Lücke von mindestens
    einer Breite zusammen. Nirgends ist das Band dicker als eingestellt (kein Keil, keine gefüllte Spitze)."""
    e, bib = _einsatz(), {"sd": _sd()}
    liste, baender = _band(e, bib)
    band, t = baender[liste[0].platzierung.id], liste[0]
    ende = max(x for x in np.arange(55.0, 105.0, 0.1)
               if _breite_bei(band, t.nach_bin(np.array([[x, 0.0]]))[0, 0]))
    assert 99.0 < ende < 101.5                           # Spitze schmaler als 2 × Abstand + 3 × Breite = 5 mm ab x = 99
    # kein Punkt des Bands liegt weiter als eine halbe Breite von seinem Rand: überall höchstens 1 mm dick
    assert band.offset(-0.5 - 0.02, m3.JoinType.Round, 2.0, 64).is_empty()
    for x in np.arange(55.0, ende - 1.5, 0.25):
        for y0, y1 in _breite_bei(band, t.nach_bin(np.array([[x, 0.0]]))[0, 0]):
            assert y1 - y0 < 1.0 + 0.05, (x, y0, y1)


def test_reststueck_unter_3_mm_entfaellt():
    """Ein Text schneidet vom Ende eines Bandstücks ein kurzes Stück ab: es fällt weg."""
    e, bib = _einsatz(), {"sd": _sd()}
    liste, ohne = _band(e, bib)
    band = ohne[liste[0].platzierung.id]
    roh = nk._linie_rahmen(liste[0]).transform(nk._lage(liste[0]))
    # Rohband und fertiges Band ohne Text sind gleich (keine Reste im Schraubendreher)
    assert abs(roh.area() - band.area()) < 1e-6
    # Linie, deren schmale Nase nur ein 2 mm langes Bandstück trägt
    nase = [(0, -10), (40, -10), (40, -2.6), (42.0, -2.6), (42.0, 2.6), (40, 2.6), (40, 10), (0, 10)]
    huelle = [(0, -10), (40, -10), (42, -2.6), (42, 2.6), (40, 10), (0, 10)]
    eintrag = Eintrag("N", _poly(huelle), hoehe_mm=5.0, kennung="sd", linie=Linie(_poly(nase), False, 0.0))
    liste, baender = _band(_einsatz(), {"sd": eintrag})
    teile = baender[liste[0].platzierung.id].decompose()
    assert all(nk._ausdehnung(x) >= em.LINIE_REST_MM for x in teile)
    roh = nk._linie_rahmen(liste[0]).transform(nk._lage(liste[0]))
    assert len(roh.decompose()) == 1 and len(teile) == 1


def test_text_unterbricht_das_band():
    e, bib = _einsatz(), {"sd": _sd()}
    liste, ohne = _band(e, bib)
    vorher = ohne[liste[0].platzierung.id]
    # Text am Werkzeug (Rahmen des Werkzeugs) auf dem Taschenboden, über dem unteren Bandstück des Griffs
    e.werkzeuge[0].beschriftungen.append(em.Text("AB", 25.0, -8.0, hoehe_mm=4.0))
    liste, baender = _band(e, bib)
    schilder = em.beschriftungen_aufloesen(e, liste)
    assert schilder and schilder[0].ebene_mm is not None and not schilder[0].oberflaeche
    nachher = baender[liste[0].platzierung.id]
    rahmen = m3.CrossSection([schilder[0].umriss(em.LINIE_TEXT_RAND_MM)], m3.FillRule.NonZero)
    assert (nachher ^ rahmen).area() < 1e-6                 # Text gewinnt
    assert nachher.area() < vorher.area() - 1.0
    assert len(vorher.to_polygons()) == 2 and len(nachher.to_polygons()) == 1   # Ring aufgeschnitten


def test_gespiegelt_und_gedreht():
    for drehung, spiegel in ((0.0, True), (37.0, False), (200.0, True)):
        e = em.Einsatz(breite=3, tiefe=2, groesse_automatisch=False,
                       werkzeuge=[em.Platzierung("sd", 0.0, 0.0, drehung_grad=drehung, gespiegelt=spiegel)])
        e.bodenart = em.BODEN_ZWEIFARBIG
        liste, baender = _band(e, {"sd": _sd()})
        band = baender[liste[0].platzierung.id]
        # gleiche Fläche wie ungedreht, und das Band liegt in der Tasche
        ref = nk._linie_rahmen(liste[0]).area()
        assert abs(band.area() - ref) / ref < 1e-3
        assert (band - nk.tasche_querschnitt(liste[0])).area() < 1e-6


def test_ohne_farbboden_oder_ohne_linie_kein_band():
    bib = {"sd": _sd()}
    assert _band(_einsatz(em.BODEN_AUS), bib)[1] == {}
    assert _band(_einsatz(em.BODEN_EINLAGE), bib)[1] == {}           # als Einlage keine Linie (Variante c)
    assert _band(_einsatz(linie=False), bib)[1] == {}
    assert _band(_einsatz(), {"sd": _sd(linie=None)})[1] == {}


# Körper


def _volumen(m) -> float:
    return float(m.volume()) if callable(getattr(m, "volume", None)) else float(m.volume)


def test_zweifarbig_band_in_grundfarbe_beide_kerne():
    bib = {"sd": _sd()}
    mit, ohne = _einsatz(), _einsatz(linie=False)
    liste, baender = _band(mit, bib)
    flaeche = baender[liste[0].platzierung.id].area()
    k_mit = nk.netzkern_koerper(mit, bib, farben=None)
    k_ohne = nk.netzkern_koerper(ohne, bib, farben=None)
    assert not k_mit.warnungen and not k_ohne.warnungen
    soll = flaeche * mit.farbschicht_mm
    assert abs((k_ohne.farbe.volume() - k_mit.farbe.volume()) - soll) / soll < 0.01
    assert abs((k_mit.grund.volume() - k_ohne.grund.volume()) - soll) / soll < 0.01
    # Grund und Farbe zusammen wie ohne Linie (bündig, nichts fehlt)
    summe = lambda k: k.grund.volume() + k.farbe.volume()                     # noqa: E731
    assert abs(summe(k_mit) - summe(k_ohne)) < 0.05
    # Bandfläche ist Grundfarbe: Punkte knapp unter dem Taschenboden liegen im Grund, nicht in der Farbe
    z = k_mit.schale.oberkante_mm - liste[0].tiefe_mm - mit.farbschicht_mm / 2
    p = _innenpunkte(baender[liste[0].platzierung.id])[0]
    probe = m3.Manifold.cube((0.05, 0.05, 0.05), True).translate((p[0], p[1], z))
    assert (k_mit.farbe ^ probe).volume() < 1e-9 and (k_mit.grund ^ probe).volume() > 1e-5
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(mit, bib, UNBEGRENZT, farben=None)
    assert not b.warnungen, b.warnungen
    assert abs(float(b.farbe.volume) - k_mit.farbe.volume()) / k_mit.farbe.volume() < 0.005
    assert abs(float(b.grund.volume) - k_mit.grund.volume()) / k_mit.grund.volume() < 0.005


def test_taschen_ohne_linie_und_farbboden_aus_unveraendert():
    """Kein Band, kein zusätzlicher Schnitt: das Netz ist dasselbe wie ohne Linienebene."""
    for art in (em.BODEN_AUS, em.BODEN_ZWEIFARBIG, em.BODEN_EINLAGE):
        for farben in (False, None):
            a = nk.netzkern_koerper(_einsatz(art), {"sd": _sd(linie=None)}, farben=farben, einlagen=True)
            mit = nk.netzkern_koerper(_einsatz(art, linie=False), {"sd": _sd()}, farben=farben, einlagen=True)
            for x, y in ((a.teil, mit.teil), (a.grund, mit.grund), (a.farbe, mit.farbe)):
                if x is None:
                    assert y is None
                    continue
                nx, ny = x.to_mesh(), y.to_mesh()
                assert np.array_equal(nx.vert_properties, ny.vert_properties)
                assert np.array_equal(nx.tri_verts, ny.tri_verts)
            assert [e.volume() for e in a.einlagen] == [e.volume() for e in mit.einlagen]
    # Farbboden aus: auch mit eingeschalteter Linie dasselbe Netz
    a = nk.netzkern_koerper(_einsatz(em.BODEN_AUS), {"sd": _sd(linie=None)}, farben=None)
    mit = nk.netzkern_koerper(_einsatz(em.BODEN_AUS), {"sd": _sd()}, farben=None)
    assert np.array_equal(a.teil.to_mesh().vert_properties, mit.teil.to_mesh().vert_properties)


def test_3mf_mit_band(tmp_path):
    """Zweifarbiger Export: zwei Körper, die Farbe kleiner als ohne Linie."""
    from werkzeugkontur import drucken
    bib = {"sd": _sd()}
    for e in (_einsatz(), _einsatz(linie=False)):
        k = nk.einsatz_netz(e, bib, farben=None)
        assert k.grund is not None and k.farbe is not None
    v = [nk.einsatz_netz(e, bib, farben=None).farbe.volume for e in (_einsatz(), _einsatz(linie=False))]
    assert v[0] < v[1]
    assert hasattr(drucken, "Objekt")


# Prüfung, Stand, Zeichnung


def test_hinweis_mindestmodul():
    bib = {"sd": _sd()}
    e = _einsatz(linie_breite_mm=0.8)
    befunde = [b for b in em.pruefen(e, bib, UNBEGRENZT, mindestmodul_mm=1.0) if b.art == "linie_breite"]
    assert len(befunde) == 1 and befunde[0].ids == (e.werkzeuge[0].id,) and "0,8" in befunde[0].text
    assert not [b for b in em.pruefen(e, bib, UNBEGRENZT, mindestmodul_mm=0.8) if b.art == "linie_breite"]
    assert not [b for b in em.pruefen(_einsatz(em.BODEN_AUS, linie_breite_mm=0.8), bib, UNBEGRENZT)
                if b.art == "linie_breite"]
    # gedruckt wird trotzdem: Körper mit Band
    assert nk.netzkern_koerper(e, bib, farben=None).farbe is not None


def test_stand_unterschiede_linie():
    e = _sd()
    alt = em.stand_daten(e)
    neu_e = _sd(linie=[(1, -10), (50, -10), (50, 10), (1, 10)])
    assert em.stand_unterschiede(alt, em.stand_daten(neu_e)) == [tx("befunde.stand.linie_geaendert")]
    assert em.stand_unterschiede(alt, em.stand_daten(_sd(linie=None))) == [tx("befunde.stand.linie_entfernt")]
    assert tx("befunde.stand.linie_geaendert") == "Linie geändert"


def test_zeichnung_mit_layer_linie(tmp_path):
    bib = {"sd": _sd()}
    inhalt = ex.export_inhalt(_einsatz(), bib)
    layer = {l.name: l for l in inhalt.weitere}
    assert LAYER_LINIE in layer and layer[LAYER_LINIE].konturen
    # Kanten des Bands: Außen- und Innenumriss
    assert len(layer[LAYER_LINIE].konturen) >= 2
    # ohne mitgedruckten Farbboden (aus, als Einlage) die Linienkontur selbst als Information, ohne Linie kein Layer
    for art in (em.BODEN_AUS, em.BODEN_EINLAGE):
        aus = {l.name: l for l in ex.export_inhalt(_einsatz(art), bib).weitere}
        assert len(aus[LAYER_LINIE].konturen) == 1
    ohne = {l.name for l in ex.export_inhalt(_einsatz(linie=False), bib).weitere}
    assert LAYER_LINIE not in ohne
    pfade = ex.schreiben(_einsatz(), bib, tmp_path / "einsatz")
    assert "Linie" in pfade[1].read_text(encoding="utf-8")
    from werkzeugkontur import einsatz_pdf
    plan = einsatz_pdf.plan_aus_inhalt(inhalt, em.schale(_einsatz(), em.taschen(_einsatz(), bib)[0]).koerper_rahmen)
    assert any(name == LAYER_LINIE for name, *_ in plan.layer)


# Nacharbeit nach der Fable-Prüfung (Block 144 Spur C2)


def _mit_zone(tiefe: float, erhoehend: bool = False, art=em.BODEN_ZWEIFARBIG, **platzierung) -> em.Einsatz:
    """Schraubendreher mit Schnittlinie quer durch den Griff bei x = 30 und Zone rechts davon."""
    e = _einsatz(art, **platzierung)
    p = e.werkzeuge[0]
    p.linien.append(em.Schnittlinie([(30.0, -15.0), (30.0, 15.0)]))
    p.zonen.append(em.Zone(70.0, 0.0, erhoehend=erhoehend, tiefe_mm=tiefe))
    return e


def _farbe_weniger(e_mit, e_ohne, bib) -> tuple[float, float]:
    """(fehlendes Farbvolumen Netz, dasselbe B-Rep) gegenüber dem Einsatz ohne Linie."""
    k_mit = nk.netzkern_koerper(e_mit, bib, farben=None)
    k_ohne = nk.netzkern_koerper(e_ohne, bib, farben=None)
    assert not k_mit.warnungen and not k_ohne.warnungen, k_mit.warnungen
    with g.GEOMETRIE_SPERRE:
        b_mit = ez.einsatz_koerper(e_mit, bib, UNBEGRENZT, farben=None)
        b_ohne = ez.einsatz_koerper(e_ohne, bib, UNBEGRENZT, farben=None)
    assert not b_mit.warnungen, b_mit.warnungen
    return (k_ohne.farbe.volume() - k_mit.farbe.volume(),
            float(b_ohne.farbe.volume) - float(b_mit.farbe.volume))


@pytest.mark.parametrize("tiefe, erhoehend", [(3.0, False), (0.4, True), (2.0, True)])
def test_band_je_bodenhoehe_in_zonen(tiefe, erhoehend):
    """Zone 3 mm tiefer, 0,4 mm erhöhend (dünner als die Farbschicht) und 2 mm erhöhend: das Band liegt in beiden
    Teilen der Tasche, jedes Teil ab seinem eigenen Boden, und Draufsicht (Fläche) und Druck (fehlende Farbe) passen
    in beiden Kernen zusammen."""
    bib = {"sd": _sd()}
    e = _mit_zone(tiefe, erhoehend)
    liste, _ = em.taschen(e, bib)
    t = liste[0]
    teile = nk.linien_teile(e, liste)[t.platzierung.id]
    zone = t.tiefe_mm - tiefe if erhoehend else t.tiefe_mm + tiefe
    assert sorted(round(d, 3) for d, _ in teile) == sorted([round(t.tiefe_mm, 3), round(zone, 3)])
    band = nk.linien_baender(e, liste)[t.platzierung.id]
    for x in (15.0, 70.0):                                   # links in der Tasche, rechts in der Zone
        assert len(_breite_bei(band, t.nach_bin(np.array([[x, 0.0]]))[0, 0])) == 2, x
    # jedes Teil liegt nur auf dem farbigen Boden seiner Höhe
    stufen = em.stufen(e, liste)
    for d, cs in teile:
        p = _innenpunkte(cs)
        assert np.allclose(em.boden_tiefe(p, liste, stufen), d, atol=1e-6)
        assert em.farbig_an(e, p, liste, stufen).all()
    soll = band.area() * e.farbschicht_mm
    netz, brep = _farbe_weniger(e, _mit_zone(tiefe, erhoehend, linie=False), bib)
    assert abs(netz - soll) / soll < 0.03, (netz, soll)
    assert abs(brep - netz) / netz < 0.01, (brep, netz)


def test_band_sichtbar_auf_duenner_erhoehender_zone():
    """Fable-Befund 6: Zone 0,4 mm erhöhend bei 0,6 mm Farbschicht. Auf dem Boden der Zone liegt Grundfarbe, wo die
    Draufsicht das Band zeigt."""
    bib = {"sd": _sd()}
    e = _mit_zone(0.4, True)
    k = nk.netzkern_koerper(e, bib, farben=None)
    liste = k.taschen
    t = liste[0]
    teile = dict((round(d, 3), cs) for d, cs in nk.linien_teile(e, liste)[t.platzierung.id])
    d = round(t.tiefe_mm - 0.4, 3)
    p = _innenpunkte(teile[d])[0]
    z = k.schale.oberkante_mm - d - 0.1                      # knapp unter dem Boden der Zone
    probe = m3.Manifold.cube((0.05, 0.05, 0.05), True).translate((p[0], p[1], z))
    assert (k.farbe ^ probe).volume() < 1e-9 and (k.grund ^ probe).volume() > 1e-5


def test_reststueck_nach_laenge_nicht_flaeche(monkeypatch):
    """Ein runder Klecks von 2,1 mm hat mehr Fläche als 3 mm × Breite, ist aber kürzer als 3 mm: er entfällt. Ein
    3,5 mm langer, 1 mm breiter Streifen bleibt."""
    klecks = m3.CrossSection.circle(1.05, 64)
    assert klecks.area() > em.LINIE_REST_MM * 1.0 and nk._ausdehnung(klecks) < em.LINIE_REST_MM
    streifen = m3.CrossSection.square((3.5, 1.0))
    assert nk._ausdehnung(streifen) >= em.LINIE_REST_MM
    e, bib = _einsatz(), {"sd": _sd()}
    liste, _ = em.taschen(e, bib)
    roh = nk._linie_rahmen(liste[0])
    klein = klecks.translate((20.0, 0.0)) + streifen.translate((30.0, -0.5))
    monkeypatch.setattr(nk, "_linie_rahmen", lambda _t: roh + klein)
    band = nk.linien_baender(e, liste)[liste[0].platzierung.id]
    lage = lambda x, y: liste[0].nach_bin(np.array([[x, y]]))[0]          # noqa: E731
    stuecke = band.decompose()
    assert len(stuecke) == len(roh.decompose()) + 1               # Streifen dabei, Klecks nicht
    punkt = m3.CrossSection.circle(0.3, 16)
    assert (band ^ punkt.translate(tuple(lage(20.0, 0.0)))).area() < 1e-9
    assert (band ^ punkt.translate(tuple(lage(31.75, 0.0)))).area() > 0.1


@pytest.mark.parametrize("breite_schaft, baender", [(4.05, 0), (4.2, 0), (6.0, 2)])
def test_zwei_baender_nur_mit_luecke_von_einer_breite(breite_schaft, baender):
    """Zwischen zwei Bändern bleibt mindestens eine Breite Farbe, sonst fehlt das Band dort (wie bei zu dünnen
    Teilen): Öffnung mit Abstand + 1,5 × Breite, das Teil braucht 2 × Abstand + 3 × Breite = 5 mm."""
    h = breite_schaft / 2
    schaft = [(0, -h), (60, -h), (60, h), (0, h)]
    eintrag = Eintrag("Schaft", _poly(schaft), hoehe_mm=5.0, kennung="sd", linie=Linie(_poly(schaft), False, 0.0))
    e = _einsatz()
    liste, alle = _band(e, {"sd": eintrag})
    if not baender:
        assert alle == {}
        return
    band, t = alle[liste[0].platzierung.id], liste[0]
    stuecke = _breite_bei(band, t.nach_bin(np.array([[30.0, 0.0]]))[0, 0])
    assert len(stuecke) == 2
    (_, oben_erstes), (unten_zweites, _) = stuecke
    assert unten_zweites - oben_erstes >= 1.0 - 0.02            # Lücke mindestens eine Breite
    for y0, y1 in stuecke:
        assert abs(y1 - y0 - 1.0) < 0.02


def _netz_aus_3mf(pfad, name: str) -> m3.Manifold:
    import xml.etree.ElementTree as ET
    import zipfile
    kern = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
    with zipfile.ZipFile(pfad) as z:
        wurzel = ET.fromstring(z.read("3D/3dmodel.model"))
    for o in wurzel.iter(f"{kern}object"):
        netz = o.find(f"{kern}mesh")
        if o.get("name") != name or netz is None:
            continue
        ecken = np.array([[float(v.get(a)) for a in "xyz"] for v in netz.iter(f"{kern}vertex")], dtype=np.float32)
        dreiecke = np.array([[int(d.get(a)) for a in ("v1", "v2", "v3")] for d in netz.iter(f"{kern}triangle")],
                            dtype=np.uint32)
        m = m3.Manifold(m3.Mesh(vert_properties=ecken, tri_verts=dreiecke))
        assert m.status() == m3.Error.NoError
        return m
    raise AssertionError(name)


def test_3mf_schreiben_und_lesen(tmp_path):
    """Echte Datei: zwei Teile „Grundkörper“ und „Farbe“ mit Filament 1 und 2; die Bandfläche gehört zum
    Grundkörper, die Körper überlappen nicht."""
    from werkzeugkontur import drucker as dr
    from werkzeugkontur import netzdatei as nd
    bib = {"sd": _sd()}
    e = _einsatz()
    k = nk.netzkern_koerper(e, bib, farben=None)
    pfad = nd.dreimf_zweifarbig("SD", k.grund, k.farbe, tmp_path / "sd.3mf", slicer=dr.SLICER_BAMBU)
    assert nd.bambu_teile(pfad) == [("SD", [(nd.TEIL_GRUND, 1), (nd.TEIL_FARBE, 2)])]
    grund, farbe = _netz_aus_3mf(pfad, nd.TEIL_GRUND), _netz_aus_3mf(pfad, nd.TEIL_FARBE)
    # Ecken als float32 in der Datei: die dünne Farbe ändert ihr Volumen um einige Zehntel mm³
    assert abs(grund.volume() - k.grund.volume()) / k.grund.volume() < 1e-3
    assert abs(farbe.volume() - k.farbe.volume()) / k.farbe.volume() < 1e-3
    assert (grund ^ farbe).volume() < 1e-3
    # Lage in der Datei gegenüber dem Kern (die Datei darf verschieben)
    versatz = np.asarray(grund.bounding_box()[:3]) - np.asarray(k.grund.bounding_box()[:3])
    t = k.taschen[0]
    band = nk.linien_baender(e, k.taschen)[t.platzierung.id]
    z = k.schale.oberkante_mm - t.tiefe_mm - e.farbschicht_mm / 2
    for p in _innenpunkte(band)[::25]:
        probe = m3.Manifold.cube((0.05, 0.05, 0.05), True).translate(tuple(np.array([p[0], p[1], z]) + versatz))
        assert (farbe ^ probe).volume() < 1e-9 and (grund ^ probe).volume() > 1e-5


@pytest.mark.parametrize("gespiegelt", [False, True])
def test_brep_und_netz_gleich_gedreht_mit_text(gespiegelt):
    """Vergleich der Kerne auch mit gedrehtem (und gespiegeltem) Werkzeug und einem Text, der das Band unterbricht.
    Gespiegelt fehlten dem Netz bis Block 144f rund 2 %: Keile der Farbschicht knapp über dem Boden deckten die nur
    0,01 mm hohe Aussparung zu (jetzt `einsatz.AUSSPARUNG_UEBER_MM`)."""
    bib = {"sd": _sd()}

    def einsatz(linie=None):
        e = em.Einsatz(breite=3, tiefe=2, groesse_automatisch=False,
                       werkzeuge=[em.Platzierung("sd", 0.0, 0.0, drehung_grad=37.0, gespiegelt=gespiegelt,
                                                 linie=linie)])
        e.bodenart = em.BODEN_ZWEIFARBIG
        e.werkzeuge[0].beschriftungen.append(em.Text("AB", 25.0, -8.0, hoehe_mm=4.0))
        return e

    mit = einsatz()
    liste, baender = _band(mit, bib)
    assert len(baender[liste[0].platzierung.id].to_polygons()) == 1          # Text schneidet den Ring auf
    netz, brep = _farbe_weniger(mit, einsatz(linie=False), bib)
    soll = baender[liste[0].platzierung.id].area() * mit.farbschicht_mm
    assert abs(netz - soll) / soll < 0.02, (netz, soll)
    assert abs(brep - netz) / netz < 0.01, (brep, netz)
    k = nk.netzkern_koerper(mit, bib, farben=None)
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(mit, bib, UNBEGRENZT, farben=None)
    assert abs(float(b.farbe.volume) - k.farbe.volume()) / k.farbe.volume() < 0.005
    assert abs(float(b.grund.volume) - k.grund.volume()) / k.grund.volume() < 0.005


def _netz_gleich(a, b) -> None:
    na, nb = a.to_mesh(), b.to_mesh()
    assert np.array_equal(na.vert_properties, nb.vert_properties)
    assert np.array_equal(na.tri_verts, nb.tri_verts)


def test_einlage_ohne_werkzeuglinie_bitgleich():
    """Variante c (Peter): bei „als Einlage“ keine Werkzeuglinie. Bin, Einlagen und Zapfen sind bitgleich zum Werkzeug
    ohne Linienebene, auch mit Zone, Text und einem Zapfen dort, wo sonst das Band läge."""
    def einsatz():
        e = _mit_zone(3.0, art=em.BODEN_EINLAGE)
        e.werkzeuge[0].beschriftungen.append(em.Text("AB", 25.0, 0.0, hoehe_mm=4.0))
        liste, _ = em.taschen(e, {"sd": _sd()})
        e.zapfen = [tuple(map(float, liste[0].nach_bin(np.array([[15.0, -9.5]]))[0]))]
        return e

    mit, ohne = {"sd": _sd()}, {"sd": _sd(linie=None)}
    e = einsatz()
    liste, _ = em.taschen(e, mit)
    assert not any(em.linie_wirksam(e, t) for t in liste) and nk.linien_teile(e, liste) == {}
    for farben in (False, None):
        a = nk.netzkern_koerper(einsatz(), mit, farben=farben, einlagen=True)
        b = nk.netzkern_koerper(einsatz(), ohne, farben=farben, einlagen=True)
        assert not a.warnungen
        _netz_gleich(a.teil, b.teil)
        assert len(a.einlagen) == len(b.einlagen) == 2                  # je Bodenhöhe ein Stück, kein Schlitz
        for x, y in zip(a.einlagen, b.einlagen):
            _netz_gleich(x, y)
        assert [z.wirksam for z in a.zapfen] == [z.wirksam for z in b.zapfen] == [True]
    with g.GEOMETRIE_SPERRE:
        ba = ez.einsatz_koerper(einsatz(), mit, UNBEGRENZT, farben=False, einlagen=True)
        bb = ez.einsatz_koerper(einsatz(), ohne, UNBEGRENZT, farben=False, einlagen=True)
    assert float(ba.teil.volume) == float(bb.teil.volume)
    assert [float(x.volume) for x in ba.einlagen] == [float(x.volume) for x in bb.einlagen]
    # kein Befund zur Breite, keine Linie in der Draufsicht
    assert not [b for b in em.pruefen(einsatz(), mit, UNBEGRENZT, mindestmodul_mm=5.0) if b.art == "linie_breite"]


def test_reststueck_an_der_zonengrenze_bleibt():
    """Eine Zone schneidet eine Ecke ab; das Band läuft durch sie hindurch. Ihr Stück ist kürzer als 3 mm, gehört
    aber zum durchgehenden Band und bleibt: keine Lücke an der Zonengrenze."""
    rechteck = [(0, -11), (50, -11), (50, 11), (0, 11)]
    bib = {"sd": Eintrag("K", _poly(rechteck), hoehe_mm=8.0, kennung="sd",
                         linie=Linie(_poly(rechteck), False, 0.0))}
    e = _einsatz()
    e.offset_mm = 1.0                    # Lage der Linie für 1 mm Offset gemessen (Standard bis 10.12.2026)
    e.werkzeuge[0].linien.append(em.Schnittlinie([(-3.0, 5.5), (8.5, 14.0)]))
    e.werkzeuge[0].zonen.append(em.Zone(0.0, 11.5, tiefe_mm=2.0))
    liste, _ = em.taschen(e, bib)
    teile = nk.linien_teile(e, liste)[liste[0].platzierung.id]
    assert len(teile) == 2
    (d_tasche, gross), (d_zone, klein) = sorted(teile, key=lambda x: x[0])
    assert abs(d_zone - d_tasche - 2.0) < 1e-6
    assert nk._ausdehnung(klein) < em.LINIE_REST_MM                    # allein wäre es ein Reststück
    ganz = nk.linien_baender(_einsatz(), em.taschen(_einsatz(), bib)[0])
    ref = next(iter(ganz.values()))
    assert abs(gross.area() + klein.area() - ref.area()) < 1e-6           # durchgehend, nichts fehlt
    band = nk.linien_baender(e, liste)[liste[0].platzierung.id]
    assert len(band.to_polygons()) == len(ref.to_polygons()) == 2       # geschlossener Ring


# Block 144f: Draufsicht, 3D-Vorschau (Netz) und B-Rep zeigen dasselbe Band

def _abisolierzange() -> Eintrag:
    """Abisolierzange aus Peters Test (nur Konturen): Gummiband-Tasche als Hand-Kontur, Linie nahe am Taschenrand."""
    import json
    from pathlib import Path

    from werkzeugkontur.bibliothek import kontur_aus_json
    d = json.loads((Path(__file__).parent / "daten" / "abisolierzange_linie.json").read_text(encoding="utf-8"))
    return Eintrag("Abisolierzange", kontur_aus_json(d["aussen"]), hoehe_mm=d["hoehe_mm"], kennung="az",
                   linie=Linie(kontur_aus_json(d["linie"]["kontur"]), d["linie"]["hand"],
                               d["linie"]["einzug_enthalten_mm"]))


def _zange_einsatz(offset: float, abstand: float) -> em.Einsatz:
    e = em.Einsatz(breite=3, tiefe=5, groesse_automatisch=False,
                   werkzeuge=[em.Platzierung("az", 0.0, 0.0, tiefe_mm=21.0, offset_mm=offset)])
    e.bodenart = em.BODEN_ZWEIFARBIG
    e.linie_breite_mm, e.linie_abstand_mm = 1.5, abstand
    return e


def _band_von_oben(farbe: m3.Manifold, band: m3.CrossSection, farbig: m3.CrossSection) -> tuple[float, float]:
    """(von der Farbe verdeckte Bandfläche, freie Fläche im farbigen Boden), von oben gesehen: Was im Farbboden nicht
    unter dem Farbkörper liegt, ist das sichtbare Band."""
    oben = farbe.project()
    return (band ^ oben).area(), (farbig - oben).area()


@pytest.mark.parametrize("offset, abstand", [(1.0, 1.0), (2.0, 1.0), (1.0, 0.1), (0.0, 0.1)])
def test_band_im_netz_wie_in_der_draufsicht(offset, abstand):
    """Peters Fall: Offset 1,0, Breite 1,5. Der Netzkern ließ an Taschenwänden flache Keile der Farbschicht bis
    0,02 mm über dem Boden stehen, die nur 0,01 mm hohe Aussparung des Bands blieb darunter, und die 3D-Vorschau
    zeigte Lücken, je nach Offset an anderer Stelle. Von oben gesehen ist das Band im Netz jetzt genau das der
    Draufsicht, auch mit 0,1 mm Abstand an der Taschenwand."""
    bib = {"az": _abisolierzange()}
    e = _zange_einsatz(offset, abstand)
    liste, baender = _band(e, bib)
    t = liste[0]
    band = baender[t.platzierung.id]
    farbig = nk.farbboeden(e, t, liste, em.stufen(e, liste))[0][1]
    assert band.area() > 1000.0
    k = nk.netzkern_koerper(e, bib, farben=True)
    assert not k.warnungen, k.warnungen
    verdeckt, frei = _band_von_oben(k.farbe, band, farbig)
    assert verdeckt < 0.01, verdeckt
    assert abs(frei - band.area()) < 0.05, (frei, band.area())


def test_band_im_brep_wie_in_der_draufsicht():
    """Dasselbe im B-Rep (Druck mit build123d), über sein Netz gemessen; Toleranz der Tessellierung."""
    bib = {"az": _abisolierzange()}
    e = _zange_einsatz(1.0, 1.0)
    liste, baender = _band(e, bib)
    t = liste[0]
    band = baender[t.platzierung.id]
    farbig = nk.farbboeden(e, t, liste, em.stufen(e, liste))[0][1]
    with g.GEOMETRIE_SPERRE:
        b = ez.einsatz_koerper(e, bib, UNBEGRENZT, farben=True)
    assert not b.warnungen, b.warnungen
    verdeckt, frei = _band_von_oben(nk.manifold_aus_netz(*nk.brep_netz(b.farbe)), band, farbig)
    assert verdeckt < 0.5, verdeckt
    assert abs(frei - band.area()) / band.area() < 0.002, (frei, band.area())


def _abstand_zum_rand(punkte: np.ndarray, polygone: list[np.ndarray]) -> np.ndarray:
    """Kleinster Abstand jedes Punkts zu den Kanten der Polygone."""
    d = np.full(len(punkte), np.inf)
    for q in polygone:
        a, b = q, np.roll(q, -1, axis=0)
        ab = b - a
        t = np.clip(((punkte[:, None, :] - a[None]) * ab[None]).sum(-1) / np.maximum((ab ** 2).sum(-1), 1e-12), 0, 1)
        naechst = a[None] + t[..., None] * ab[None]
        d = np.minimum(d, np.sqrt(((punkte[:, None, :] - naechst) ** 2).sum(-1)).min(axis=1))
    return d


@pytest.mark.parametrize("mit_text", [False, True])
def test_mittellinie_fuer_die_draufsicht(mit_text):
    """Draufsicht (Block 144f): Mittellinie des fertigen Bands, überall b/2 von seinen Kanten, geschlossen ohne
    Unterbrechung, vom Text aufgeschnitten und dort im Band endend."""
    e, bib = _einsatz(), {"sd": _sd()}
    if mit_text:
        e.werkzeuge[0].beschriftungen.append(em.Text("AB", 25.0, -8.0, hoehe_mm=4.0))
    liste, baender = _band(e, bib)
    band = baender[liste[0].platzierung.id]
    zuege = nk.linien_mittellinien(liste, baender)[liste[0].platzierung.id]
    geschlossen = [bool(np.allclose(z[0], z[-1])) for z in zuege]
    assert geschlossen == ([False] if mit_text else [True])
    punkte = np.vstack(zuege)
    rand = _abstand_zum_rand(punkte, nk.linien_polygone(band))
    b = liste[0].linie_breite_mm
    innen = nk._innen_maske(punkte, nk.linien_polygone(band.offset(1e-3, m3.JoinType.Miter)))
    assert innen.all()
    if mit_text:                                            # Enden an der Schnittkante des Texts
        assert rand.max() < 0.5 * b + 0.02
        assert rand[[0, -1]].max() < 0.25
    else:
        assert np.abs(rand - 0.5 * b).max() < 0.02
