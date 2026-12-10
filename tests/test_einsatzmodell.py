# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 38: Einsatz als Datenmodell (Lastenheft der Suite S20, S21, S21a, S22, S23, S35, S60, B5)."""

import json
import math
import pickle

import numpy as np
import pytest

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment
from werkzeugkontur.gridmass import Lochmuster, Loecher


def _rechteck(laenge=100.0, breite=20.0, x0=10.0, y0=10.0, bogen=0.0) -> Kontur:
    p = [(x0, y0), (x0 + laenge, y0), (x0 + laenge, y0 + breite), (x0, y0 + breite)]
    bulge = [0.0, bogen, 0.0, 0.0]
    return Kontur([Segment(p[i], p[(i + 1) % 4], bulge[i]) for i in range(4)])


def _l_form() -> Kontur:
    """Unsymmetrisch: langer Schenkel nach rechts, kurzer nach oben (für das Spiegeln)."""
    p = [(0, 0), (60, 0), (60, 10), (10, 10), (10, 30), (0, 30)]
    return Kontur([Segment(p[i], p[(i + 1) % len(p)]) for i in range(len(p))])


def _bib(**eintraege) -> dict:
    return {e.kennung: e for e in eintraege.values()}


def _stab(kennung="stab", hoehe=10.0, **kw) -> Eintrag:
    return Eintrag("Stab", _rechteck(**kw), hoehe_mm=hoehe, kennung=kennung)


def _arten(befunde) -> list[str]:
    return [b.art for b in befunde]


# Speichern und Laden (S60, S62)

def test_json_hin_und_zurueck(tmp_path):
    e = Einsatz("Schublade 1 links", 4, 2, hoehe=5, lippe=False,
                loecher=Loecher(magnete=True, schrauben=True, magnet_durchmesser_mm=6.0, muster=Lochmuster.ECKEN),
                boden_mm=1.5, tiefe_mm=12.0, offset_mm=0.8, fase_mm=0.0, steg_mm=3.0,
                werkzeuge=[Platzierung("abc", 12.5, -3.0, 37.5, True, tiefe_mm=8.0),
                           Platzierung("abc", -40.0, 0.0, offset_mm=2.0)])
    pfad = em.speichern(e, tmp_path / "Einsätze" / "links.json")
    assert json.loads(pfad.read_text(encoding="utf-8"))["format"] == em.FORMAT
    wieder = em.laden(pfad)
    assert wieder == e
    assert wieder.werkzeuge[0].id != wieder.werkzeuge[1].id          # Duplikate bleiben unterscheidbar
    ohne = Einsatz(loecher=None)
    assert Einsatz.aus_json(ohne.nach_json()).loecher is None


def test_laden_meldet_fehler(tmp_path):
    daten = Einsatz().nach_json()
    daten["format"] = em.FORMAT + 1
    pfad = tmp_path / "neu.json"
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    with pytest.raises(ValueError, match="neuer"):
        em.laden(pfad)
    (tmp_path / "kaputt.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="kaputt.json"):
        em.laden(tmp_path / "kaputt.json")
    with pytest.raises(ValueError, match="Kennung"):
        Einsatz.aus_json({"werkzeuge": [{"x_mm": 1}]})


# Lage der Taschen (S20)

def test_drehen_um_den_rahmenmittelpunkt():
    bib = _bib(a=_stab())
    t = em.tasche_aufloesen(Einsatz(), Platzierung("stab", 5.0, -7.0, 90.0), bib["stab"])
    x0, y0, x1, y1 = t.rahmen()
    rest = t.rest_offset_mm
    assert (x1 - x0 - 2 * rest, y1 - y0 - 2 * rest) == pytest.approx((20, 100), abs=1e-6)
    assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((5.0, -7.0), abs=1e-6)


def test_spiegeln_kehrt_lage_und_bogen_um():
    l_form = Eintrag("L", _l_form(), kennung="l")
    normal = em.tasche_aufloesen(Einsatz(), Platzierung("l"), l_form)
    gespiegelt = em.tasche_aufloesen(Einsatz(), Platzierung("l", gespiegelt=True), l_form)
    # der kurze Schenkel wandert von links nach rechts
    def schenkel_x(t):
        p = t.punkte
        return p[p[:, 1] > 5][:, 0].mean()                    # um den Rahmen zentriert: y von −15 bis 15
    assert schenkel_x(normal) < 0 < schenkel_x(gespiegelt)
    bogen = Eintrag("B", _rechteck(bogen=1.0), kennung="b")
    t = em.tasche_aufloesen(Einsatz(), Platzierung("b", gespiegelt=True), bogen)
    assert [s.bulge for s in t.aussen.segmente] == [0.0, -1.0, 0.0, 0.0]
    # Fläche bleibt gleich (Bogen nach außen gewölbt wie vorher)
    def flaeche(p):
        return abs(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1))) / 2
    ungespiegelt = em.tasche_aufloesen(Einsatz(), Platzierung("b"), bogen)
    assert flaeche(t.punkte) == pytest.approx(flaeche(ungespiegelt.punkte), rel=1e-3)


# Tiefe und Offset (S22, S22a, S23)

def test_tiefe_und_offset_standard_und_ueberschrieben():
    stab = _stab(hoehe=10.0)
    ohne = Eintrag("Ohne", _rechteck(), kennung="ohne")
    hand = Eintrag("Hand", _rechteck(), hoehe_mm=4.0, hand=True, offset_enthalten_mm=1.0, kennung="hand")
    e = Einsatz(offset_mm=1.5)
    t = em.tasche_aufloesen(e, Platzierung("stab"), stab)
    assert (t.tiefe_mm, t.rest_offset_mm, t.tiefe_ueberschrieben, t.offset_ueberschrieben) == (10.0, 1.5, False, False)   # Werkzeughöhe
    t = em.tasche_aufloesen(e, Platzierung("stab", tiefe_mm=6.0, offset_mm=0.5), stab)
    assert (t.tiefe_mm, t.rest_offset_mm, t.tiefe_ueberschrieben, t.offset_ueberschrieben) == (6.0, 0.5, True, True)
    assert em.tasche_aufloesen(Einsatz(tiefe_mm=20.0), Platzierung("stab"), stab).tiefe_mm == 20.0
    t = em.tasche_aufloesen(e, Platzierung("ohne"), ohne)
    assert t.hoehe_fehlt and t.tiefe_mm == em.TIEFE_OHNE_HOEHE_MM
    assert em.tasche_aufloesen(e, Platzierung("hand"), hand).rest_offset_mm == pytest.approx(0.5)


def test_hoehe_automatisch_aus_der_tiefsten_tasche():
    bib = _bib(a=_stab("flach", hoehe=3.0), b=_stab("hoch", hoehe=20.0))
    e = Einsatz(breite=3, tiefe=2, werkzeuge=[Platzierung("flach", 0, -20), Platzierung("hoch", 0, 20)])
    liste, _ = em.taschen(e, bib)
    assert em.schale(e, liste).hoehe == 4                      # 4,75 + 2 + 21 = 27,75 → 28 mm
    e.hoehe = 3
    assert em.schale(e, liste).hoehe == 3
    tiefe = [b for b in em.pruefen(e, bib) if b.art == "tiefe"]
    assert len(tiefe) == 1 and "hoch" not in tiefe[0].text and tiefe[0].ids == (e.werkzeuge[1].id,)


# Prüfungen (S21a, S35)

def test_steg_zwischen_zwei_nahen_werkzeugen():
    bib = _bib(a=_stab("a"), b=_stab("b"))
    e = Einsatz(breite=3, tiefe=2, offset_mm=1.0,                # Offset fest 1 mm (Standard 0,5)
                werkzeuge=[Platzierung("a", 0, -12.5), Platzierung("b", 0, 12.5)])
    # Abstand der Werkzeuge 5 mm, je 1 mm Offset → Steg 3 mm
    assert _arten(em.pruefen(e, bib)) == []
    e.werkzeuge[1].y_mm = 10.5                                  # Werkzeuge 3 mm auseinander → Steg 1 mm
    befunde = em.pruefen(e, bib)
    assert _arten(befunde) == ["steg"] and befunde[0].wert_mm == pytest.approx(1.0, abs=0.01)
    assert set(befunde[0].ids) == {p.id for p in e.werkzeuge} and "1,0 mm" in befunde[0].text
    e.steg_mm = 0.5
    assert _arten(em.pruefen(e, bib)) == []
    e.werkzeuge[1].y_mm = 0.0
    assert "überlappen" in em.pruefen(e, bib)[0].text


def test_ueberkreuzte_taschen_ohne_ecke_im_anderen():
    """Plus-Form: keine Ecke liegt in der anderen Tasche, die Ränder kreuzen sich trotzdem."""
    bib = _bib(a=_stab("a"), b=_stab("b"))
    e = Einsatz(breite=3, tiefe=3, werkzeuge=[Platzierung("a"), Platzierung("b", drehung_grad=90)])
    befunde = em.pruefen(e, bib)
    assert _arten(befunde) == ["steg"] and befunde[0].wert_mm == 0.0


def test_wand_und_ausserhalb():
    bib = _bib(a=_stab("a"))
    e = Einsatz(breite=3, tiefe=1, offset_mm=1.0, werkzeuge=[Platzierung("a")])  # 125,5 × 41,5; Tasche 102 × 22
    assert _arten(em.pruefen(e, bib)) == []
    e.werkzeuge[0].y_mm = 8.0                                   # Tasche bis 19 mm, Wand bei 20,75 → 1,75 mm
    befunde = em.pruefen(e, bib)
    assert _arten(befunde) == ["wand"] and befunde[0].wert_mm == pytest.approx(1.75, abs=0.01)
    e.werkzeuge[0].y_mm = 15.0
    assert _arten(em.pruefen(e, bib)) == ["ausserhalb"]


def test_lage_pruefen_nur_fuer_die_bewegten():
    bib = _bib(a=_stab("a"), b=_stab("b"), c=_stab("c"))
    e = Einsatz(breite=3, tiefe=3, offset_mm=1.0,              # Offset fest 1 mm: a–b Steg 1 mm, c ragt hinaus
                werkzeuge=[Platzierung("a", 0, -12.5, id="a"), Platzierung("b", 0, 10.5, id="b"),
                           Platzierung("c", 0, 60, id="c")])
    liste, _ = em.taschen(e, bib)
    assert _arten(em.pruefen(e, bib)) == ["steg", "ausserhalb"]
    assert _arten(em.lage_pruefen(e, liste, {"c"})) == ["ausserhalb"]
    assert _arten(em.lage_pruefen(e, liste, {"c"}, wand=False)) == []
    befunde = em.lage_pruefen(e, liste, {"b"})
    assert _arten(befunde) == ["steg"] and befunde[0].wert_mm == pytest.approx(1.0, abs=0.01)


def test_offset_umriss_und_schnelle_stegpruefung():
    import time
    rechteck = np.array([[0, 0], [100, 0], [100, 20], [0, 20]], float)
    u = em.offset_umriss(rechteck, 1.0)
    assert u.min(axis=0) == pytest.approx((-1, -1), abs=0.15) and u.max(axis=0) == pytest.approx((101, 21), abs=0.15)
    # große, verrauschte Kontur wie eine erfasste Zange: Umriss und Steg in Millisekunden statt Sekunden
    rng = np.random.default_rng(1)
    t = np.linspace(0, 2 * math.pi, 3200, endpoint=False)
    r = 60 + 8 * np.sin(7 * t) + rng.normal(0, 0.05, t.size)
    zange = np.c_[2.5 * r * np.cos(t), r * np.sin(t)]
    start = time.perf_counter()
    em.offset_umriss(zange, 1.0)
    abstand = em.randabstand(zange, zange + [0, 122])
    assert time.perf_counter() - start < 0.5
    assert 1.0 < abstand < 2.5                                       # nah, aber getrennt
    assert em.randabstand(zange, zange + [0, 10]) == 0.0
    assert em.randabstand(zange, zange + [0, 140], grenze=5.0) == 5.0


def test_wandabstand_in_der_abgerundeten_ecke():
    # Punkt genau in der Ecke des Rechtecks liegt außerhalb der Rundung
    b, t = 83.5, 41.5
    assert em.wandabstand(np.array([[b / 2 - 0.5, t / 2 - 0.5]]), b, t) < 0
    r = 3.75
    mitte = np.array([b / 2 - r, t / 2 - r])
    innen = mitte + 1.0 / math.sqrt(2) * np.array([1, 1])        # 1 mm vom Mittelpunkt der Rundung
    assert em.wandabstand(innen[None], b, t) == pytest.approx(r - 1.0, abs=1e-9)


def test_druckbett_h2d():
    assert em.H2D_EINE_DUESE.passt(322, 310) and not em.H2D_ZWEI_DUESEN.passt(322, 310)
    assert em.H2D_ZWEI_DUESEN.passt(310, 300)                  # um 90° gedreht
    e = Einsatz(breite=8, tiefe=7)                               # 335,5 × 293,5 mm
    assert _arten(em.pruefen(e, {})) == ["druckbett"]
    e.breite = 7
    assert em.pruefen(e, {}) == [] and em.pruefen(e, {}, em.H2D_ZWEI_DUESEN) == []


def test_fehlender_eintrag_und_fehlende_hoehe():
    bib = _bib(a=Eintrag("Ohne Höhe", _rechteck(), kennung="ohne"))
    e = Einsatz(breite=3, tiefe=2, werkzeuge=[Platzierung("weg", 0, -12), Platzierung("ohne", 0, 12)])
    liste, befunde = em.taschen(e, bib)
    assert len(liste) == 1 and _arten(befunde) == ["fehlt"] and befunde[0].ids == (e.werkzeuge[0].id,)
    assert _arten(em.pruefen(e, bib)) == ["fehlt", "hoehe"]


def test_groesse_vorschlagen_und_mittig_setzen():
    bib = _bib(a=_stab("a"), b=_stab("b"))
    e = Einsatz(werkzeuge=[Platzierung("a", 30, 50), Platzierung("b", 30, 80)])
    n, m, dx, dy = em.groesse_vorschlagen(e, bib)
    # 102 + 4 → 3 Einheiten; 30 + 22 + 4 = 56 → 2 Einheiten
    assert (n, m) == (3, 2) and (dx, dy) == pytest.approx((-30, -65))
    e.breite, e.tiefe = n, m
    for p in e.werkzeuge:
        p.x_mm += dx
        p.y_mm += dy
    assert em.pruefen(e, bib) == []
    assert em.groesse_vorschlagen(Einsatz(), bib) == (1, 1, 0.0, 0.0)


def test_groesse_automatisch_im_json_und_alte_dateien_ohne():
    assert Einsatz().groesse_automatisch
    aus = Einsatz(groesse_automatisch=False)
    assert Einsatz.aus_json(aus.nach_json()) == aus
    alt = Einsatz().nach_json()
    del alt["groesse_automatisch"]
    assert not Einsatz.aus_json(alt).groesse_automatisch           # sonst rückte die erste Änderung das Layout


def test_groesse_anpassen_mittig_und_beim_verschieben():
    bib = _bib(a=_stab("a"), b=_stab("b"))
    e = Einsatz(werkzeuge=[Platzierung("a", 30, 50), Platzierung("b", 30, 80)])
    assert em.groesse_anpassen(e, bib)
    assert (e.breite, e.tiefe) == (3, 2) and [(p.x_mm, p.y_mm) for p in e.werkzeuge] == [(0, -15), (0, 15)]
    assert not em.groesse_anpassen(e, bib)                           # passt schon
    # Verschieben: in der Lücke bis zur Wand bleibt das Werkzeug, wo es hingezogen wurde
    e = Einsatz(breite=3, tiefe=1, werkzeuge=[Platzierung("a", 5.0, 0.0)])      # 125,5 breit, Tasche 101
    assert not em.groesse_anpassen(e, bib, mittig=False) and e.werkzeuge[0].x_mm == 5.0
    assert em.groesse_anpassen(e, bib, mittig=True) and e.werkzeuge[0].x_mm == 0.0
    # über den Rand gezogen: nur so weit zurück, dass der Steg zur Wand reicht
    e.werkzeuge[0].x_mm = 30.0
    assert em.groesse_anpassen(e, bib, mittig=False)
    assert e.werkzeuge[0].x_mm == pytest.approx(125.5 / 2 - 2 - 50.5, abs=0.001) and em.pruefen(e, bib) == []
    # fehlt ein Eintrag, bleibt alles
    e.werkzeuge.append(Platzierung("weg", 100, 100))
    assert not em.groesse_anpassen(e, bib) and (e.breite, e.werkzeuge[1].x_mm) == (3, 100)


# B5: neu erfasster Eintrag ändert die Tasche

def test_neu_erfassen_aendert_die_tasche(tmp_path):
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    eintrag = bib.speichern(Eintrag("Stab", _rechteck(100, 20), hoehe_mm=10.0))
    e = Einsatz(breite=3, tiefe=1, werkzeuge=[Platzierung(eintrag.kennung)])
    em.speichern(e, tmp_path / "e.json")
    vorher = em.taschen(em.laden(tmp_path / "e.json"), Bibliothek.oeffnen(tmp_path / "Bibliothek"))[0][0]
    eintrag.aussen = _rechteck(110, 25)                          # neues Foto, gleiche Kennung
    bib.speichern(eintrag)
    nachher = em.taschen(em.laden(tmp_path / "e.json"), Bibliothek.oeffnen(tmp_path / "Bibliothek"))[0][0]
    breite = lambda t: t.rahmen()[2] - t.rahmen()[0]          # noqa: E731
    assert breite(nachher) - breite(vorher) == pytest.approx(10, abs=1e-6)


# Griffmulden (S25)

def _mit_mulde(drehung=0.0, gespiegelt=False, **mulde) -> tuple[Einsatz, dict]:
    """Stab 100 × 20 (Rahmen um (60, 20)) mit einer Mulde quer bei x = 40 im Rahmen des Werkzeugs."""
    bib = _bib(a=_stab(hoehe=10.0))
    p = Platzierung("stab", 0.0, 0.0, drehung, gespiegelt, mulden=[em.Griffmulde(40, 10, 40, 30, **mulde)])
    return Einsatz(breite=3, tiefe=2, werkzeuge=[p]), bib


def test_mulde_json_hin_und_zurueck_und_alte_dateien():
    e, _ = _mit_mulde(tiefe_mm=7.5, rundung_mm=2.0)
    e.mulden.append(em.Griffmulde(1, 2, 1, 2, breite_mm=15.0))
    wieder = Einsatz.aus_json(json.loads(json.dumps(e.nach_json())))
    assert wieder == e and wieder.werkzeuge[0].mulden[0].tiefe_mm == 7.5 and wieder.mulden[0].breite_mm == 15.0
    assert pickle.loads(pickle.dumps(e)) == e                    # 3D-Vorschau rechnet in einem eigenen Prozess
    alt = e.nach_json()
    del alt["mulden"]
    for p in alt["werkzeuge"]:
        del p["mulden"]
    alt = Einsatz.aus_json(alt)
    assert alt.mulden == [] and alt.werkzeuge[0].mulden == [] and alt.nach_json()["format"] == em.FORMAT
    with pytest.raises(ValueError, match="Achse"):
        em.Griffmulde.aus_json({"x1_mm": 1})


def test_mulde_wandert_mit_drehung_und_spiegelung():
    for drehung, gespiegelt in ((0.0, False), (90.0, False), (37.0, True)):
        e, bib = _mit_mulde(drehung, gespiegelt)
        e.werkzeuge[0].x_mm, e.werkzeuge[0].y_mm = 5.0, -3.0
        t = em.taschen(e, bib)[0][0]
        m = em.mulden(e, bib)[0]
        erwartet = t.nach_bin(np.array([[40.0, 10.0], [40.0, 30.0]]))
        assert np.allclose([m.a, m.b], erwartet)
        assert np.allclose(t.nach_werkzeug(erwartet), [[40, 10], [40, 30]])
        # Mulde liegt 20 mm links der Werkzeugmitte (im Rahmen), quer zur langen Seite
        mitte = (np.array(m.a) + np.array(m.b)) / 2
        assert math.dist(mitte, (5.0, -3.0)) == pytest.approx(20.0)
        assert m.tiefe_mm == t.tiefe_mm == 10.0 and m.platzierung_id == t.platzierung.id and m.name == "Stab"
    # gespiegelt: Mulde auf der anderen Seite der Mitte
    a = em.mulden(*_mit_mulde())[0]
    b = em.mulden(*_mit_mulde(gespiegelt=True))[0]
    assert a.a[0] == pytest.approx(-20.0) and b.a[0] == pytest.approx(20.0)


def test_mulde_querschnitt_und_tiefe():
    e, bib = _mit_mulde(tiefe_mm=4.0)
    m = em.mulden(e, bib)[0]
    assert m.radius_mm == pytest.approx((100 + 16) / 8) and m.wandtiefe_mm == 0.0      # flach: R = (B²/4+T²)/2T
    e, bib = _mit_mulde()
    m = em.mulden(e, bib)[0]
    assert (m.tiefe_mm, m.radius_mm, m.wandtiefe_mm) == (10.0, 10.0, 0.0)              # Tasche 10 = Werkzeughöhe
    # frei: tiefste Tasche, ohne Taschen 10 mm
    e.mulden.append(em.Griffmulde(0, 0, 0, 0))
    assert em.mulden(e, bib)[1].tiefe_mm == 10.0 and em.mulden(e, bib)[1].platzierung_id is None
    assert em.mulden(Einsatz(mulden=[em.Griffmulde(0, 0, 0, 0)]), {})[0].tiefe_mm == em.MULDE_TIEFE_FREI_MM


def test_mulde_hoehe_boden_und_wand():
    e, bib = _mit_mulde(tiefe_mm=25.0)
    liste = em.taschen(e, bib)[0]
    assert em.hoehe_fuer_taschen(e, liste) == 5                  # 4,75 + 2 + 25 → 5 Einheiten, Tasche allein 3
    assert em.schale(e, liste).hoehe == 5 and not any(b.art == "mulde" for b in em.pruefen(e, bib))
    e.hoehe = 3                                                  # lässt 21 − 4,75 − 2 = 14,25 mm
    befunde = [b for b in em.pruefen(e, bib) if b.art == "mulde"]
    assert len(befunde) == 1 and "14,25" in befunde[0].text and befunde[0].ids == (e.werkzeuge[0].id,)
    assert befunde[0].mulde_id == e.werkzeuge[0].mulden[0].id
    assert em.mulden(e, bib)[0].tiefe_mm == pytest.approx(14.25) and em.mulden(e, bib)[0].begrenzt
    # Wand: Bin 1 × 1, Mulde ragt quer zum Stab hinaus
    bib = _bib(a=_stab(laenge=20, breite=20, hoehe=10.0))
    p = Platzierung("stab", mulden=[em.Griffmulde(10, 20, 30, 20)])        # Achse 20 mm, breite 20 → 40 mm lang
    e = Einsatz(breite=1, tiefe=1, werkzeuge=[p])
    arten = {b.art: b for b in em.pruefen(e, bib)}
    assert "wand" in arten and arten["wand"].mulde_id == p.mulden[0].id and "Griffmulde" in arten["wand"].text
    p.mulden[0].x1_mm, p.mulden[0].x2_mm = -5, 45
    assert "ausserhalb" in {b.art for b in em.pruefen(e, bib)}
    assert {b.art for b in em.lage_pruefen(e, em.taschen(e, bib)[0], {p.id})} >= {"ausserhalb"}
    # freie Mulde am Rand: Befund ohne Platzierung
    e = Einsatz(mulden=[em.Griffmulde(15, 0, 15, 0)])
    befund = next(b for b in em.pruefen(e, {}) if b.art == "ausserhalb")
    assert befund.ids == () and befund.mulde_id == e.mulden[0].id


def test_groesse_vorschlagen_mit_mulde_und_freie_mulden_ruecken():
    e, bib = _mit_mulde()
    g = e.werkzeuge[0].mulden[0]
    g.y1_mm = g.y2_mm = 20.0                                     # runde Mulde in der Tasche
    assert em.groesse_vorschlagen(e, bib)[:2] == (3, 1)          # 102 + 4 breit, 22 + 4 tief
    g.y1_mm, g.y2_mm = -5.0, 45.0                                # quer 50 + 20 = 70 mm, plus Steg 74
    n, m, dx, dy = em.groesse_vorschlagen(e, bib)
    assert (n, m) == (3, 2) and dx == pytest.approx(0.0) and dy == pytest.approx(0.0)
    frei = Einsatz(groesse_automatisch=True, mulden=[em.Griffmulde(100, 100, 140, 100)])
    assert em.groesse_vorschlagen(frei, {})[:2] == (2, 1)        # 40 + 20 + 4 = 64 mm
    assert em.groesse_anpassen(frei, {})
    g = frei.mulden[0]
    assert (g.x1_mm, g.x2_mm, g.y1_mm) == pytest.approx((-20.0, 20.0, 0.0))


def test_kopie_und_entfernen_mit_mulden():
    e, bib = _mit_mulde()
    p = e.werkzeuge[0]
    k = p.kopie(x_mm=10.0)
    assert k.id != p.id and k.x_mm == 10.0 and len(k.mulden) == 1
    assert k.mulden[0].id != p.mulden[0].id and k.mulden is not p.mulden
    k.mulden[0].x1_mm = 0.0
    assert p.mulden[0].x1_mm == 40.0
    e.werkzeuge.append(k)
    assert len(em.mulden(e, bib)) == 2
    assert em.mulde_suchen(e, k.mulden[0].id) == (k.mulden[0], k)
    assert em.mulde_entfernen(e, k.mulden[0].id) and not em.mulde_entfernen(e, "gibtsnicht")
    e.werkzeuge.remove(p)                                        # mit dem Werkzeug geht die Mulde
    assert em.mulden(e, bib) == []


def test_werkzeug_unter_linie_und_mulde_anlegen():
    bib = _bib(a=_stab("a"), b=_stab("b"))
    e = Einsatz(breite=3, tiefe=2, werkzeuge=[Platzierung("a", 0, -15, 30.0), Platzierung("b", 0, 15)])
    a, b = e.werkzeuge
    assert em.werkzeug_unter_linie(e, bib, (-80, -60), (-70, -60)) is None           # vorbei
    assert em.werkzeug_unter_linie(e, bib, (40, 25), (40, 40)) is b                   # nur b
    assert em.werkzeug_unter_linie(e, bib, (0, -15), (0, -15)) is a                   # Punkt in a
    assert em.werkzeug_unter_linie(e, bib, (10, -30), (10, 22)) is a                  # längere Strecke in a
    g, p = em.mulde_anlegen(e, bib, (10, -30), (10, 0), tiefe_mm=6.0)
    assert p is a and g in a.mulden and g.tiefe_mm == 6.0
    m = next(m for m in em.mulden(e, bib) if m.id == g.id)
    assert np.allclose([m.a, m.b], [(10, -30), (10, 0)], atol=1e-3)
    a.drehung_grad = 120.0                                        # Werkzeug dreht, Mulde mit
    em.mulde_achse_setzen(e, bib, g.id, (0, -20), (0, -10))
    m = next(m for m in em.mulden(e, bib) if m.id == g.id)
    assert np.allclose([m.a, m.b], [(0, -20), (0, -10)], atol=1e-3)
    g2, p2 = em.mulde_anlegen(e, bib, (-60, 50), (-50, 50))
    assert p2 is None and e.mulden == [g2] and (g2.x1_mm, g2.y1_mm) == (-60, 50)


def test_umriss_mit_mulde_rundet_und_laesst_stege():
    bib = _bib(a=_stab("a", hoehe=20.0), b=_stab("b", hoehe=20.0))
    # zwei Taschen mit 2 mm Steg (Konturen 4 mm auseinander, je 1 mm Offset); Mulde nur über a
    e = Einsatz(breite=3, tiefe=2, offset_mm=1.0,                # Offset fest 1 mm (Standard 0,5)
                werkzeuge=[Platzierung("a", 0, 0), Platzierung("b", 0, 24)])
    a, b = e.werkzeuge
    liste = em.taschen(e, bib)[0]
    ohne = em.taschen_umriss_mit_mulden(liste, [])
    assert len(ohne) == 2 and all(u.loecher == [] for u in ohne)
    a.mulden.append(em.Griffmulde(40, 0, 40, 15))                 # quer über die Unterkante von a, 8 mm vor b
    alle = em.mulden_aufloesen(e, liste)
    umrisse = em.taschen_umriss_mit_mulden(liste, alle)
    assert len(umrisse) == 2
    mit = next(u for u in umrisse if a.id in u.ids)
    assert alle[0].id in mit.ids and b.id not in mit.ids
    flaeche = lambda p: abs(em._flaeche(p))                     # noqa: E731
    tasche = 102 * 22 - (4 - math.pi)
    muldenteil = 20 * 9 + math.pi * 100 / 2                       # unter der Tasche: 9 mm Achse und Halbkreis
    zusatz = sum(abs(em._flaeche(p)) for p in em.rundungsflaechen(liste, alle, ueberstand_mm=0.0)[0][0])
    assert zusatz == pytest.approx(2 * (1 - math.pi / 4) * 9, rel=0.2)    # zwei Ecken mit r = 3
    assert flaeche(mit.aussen) == pytest.approx(tasche + muldenteil + zusatz, rel=0.01)
    # Steg zu b bleibt: b hat den alten Umriss
    alt_b = next(u for u in ohne if b.id in u.ids)
    assert np.array_equal(next(u for u in umrisse if b.id in u.ids).aussen, alt_b.aussen)
    # Rundung 0 und flache Mulde: keine Zusatzfläche
    a.mulden[0].rundung_mm = 0.0
    assert em.rundungsflaechen(liste, em.mulden_aufloesen(e, liste)) == [([], [a.id])]
    a.mulden[0].rundung_mm, a.mulden[0].tiefe_mm = 3.0, 5.0
    assert em.rundungsflaechen(liste, em.mulden_aufloesen(e, liste)) == [([], [a.id])]


def test_umriss_mit_dichter_kontur_schnell():
    import time
    rng = np.random.default_rng(3)
    w = np.linspace(0, 2 * np.pi, 3000, endpoint=False)
    r = 1 + 0.25 * np.cos(3 * w)
    p = np.column_stack([95 * r * np.cos(w), 50 * r * np.sin(w)]) + rng.normal(0, 0.05, (3000, 2))
    bib = {"dicht": Eintrag("Dicht", Kontur([Segment(tuple(p[i]), tuple(p[(i + 1) % 3000])) for i in range(3000)]),
                            hoehe_mm=12.0, kennung="dicht")}
    e = Einsatz(breite=6, tiefe=4, werkzeuge=[Platzierung("dicht")])
    em.mulde_anlegen(e, bib, (0, -70), (0, 70))
    liste = em.taschen(e, bib)[0]
    alle = em.mulden_aufloesen(e, liste)
    em.taschen_umriss_mit_mulden(liste, alle)                      # Offset-Umriss der Tasche gemerkt
    e.werkzeuge[0].x_mm = 3.0                                      # verschoben: Umriss neu
    liste = em.taschen(e, bib)[0]
    alle = em.mulden_aufloesen(e, liste)
    start = time.perf_counter()
    umrisse = em.taschen_umriss_mit_mulden(liste, alle)
    dauer = time.perf_counter() - start
    assert len(umrisse) == 1 and dauer < 0.15                      # Ziel < 50 ms, Luft für langsame Rechner
    start = time.perf_counter()
    assert em.taschen_umriss_mit_mulden(liste, alle) is umrisse
    assert time.perf_counter() - start < 0.01


# Formen (S37, S37a, S39)

def _mit_form(drehung=0.0, gespiegelt=False, **form) -> tuple[Einsatz, dict]:
    """Stab 100 × 20 (Rahmen um (60, 20), Höhe 10, Tasche 10 mm) mit einem Rechteck bei x = 40 im Rahmen."""
    bib = _bib(a=_stab(hoehe=10.0))
    werte = dict(breite_mm=8.0, laenge_mm=4.0, drehung_grad=30.0) | form
    p = Platzierung("stab", 0.0, 0.0, drehung, gespiegelt, formen=[em.Form(em.FORM_RECHTECK, 40, 20, **werte)])
    return Einsatz(breite=3, tiefe=2, werkzeuge=[p]), bib


def test_form_json_hin_und_zurueck_und_alte_dateien():
    e, _ = _mit_form(erhoehend=True, tiefe_mm=2.5, eckenradius_mm=1.0, seiten_gleich=True)
    e.formen.append(em.Form(em.FORM_KREIS, 1, 2, 6.35, tiefe_mm=12.0))
    daten = json.loads(json.dumps(e.nach_json()))
    assert daten["werkzeuge"][0]["formen"][0]["wirkung"] == "erhoehend"
    wieder = Einsatz.aus_json(daten)
    assert wieder == e and wieder.werkzeuge[0].formen[0].relativ_mm == -2.5 and wieder.formen[0].breite_mm == 6.35
    assert pickle.loads(pickle.dumps(e)) == e
    alt = e.nach_json()
    del alt["formen"]
    for p in alt["werkzeuge"]:
        del p["formen"]
    alt = Einsatz.aus_json(alt)
    assert alt.formen == [] and alt.werkzeuge[0].formen == [] and alt.nach_json()["format"] == em.FORMAT
    with pytest.raises(ValueError, match="Form"):
        em.Form.aus_json({"art": "stern", "x_mm": 0, "y_mm": 0})
    k = e.werkzeuge[0].kopie()
    assert k.formen[0].id != e.werkzeuge[0].formen[0].id and k.formen[0].tiefe_mm == 2.5


def test_form_umriss_kreis_und_rechteck():
    k = em.form_umriss(em.FORM_KREIS, (5, 5), 0, 10, 10, 5)
    assert np.allclose(np.hypot(*(k - 5).T), 5) and em._flaeche(k) > 0                    # gegen den Uhrzeigersinn
    r = em.form_umriss(em.FORM_RECHTECK, (0, 0), 90, 20, 10, 0)
    assert np.allclose(np.ptp(r, axis=0), (10, 20))                                       # gedreht: hoch
    gerundet = em.form_umriss(em.FORM_RECHTECK, (0, 0), 0, 20, 10, 2)
    assert abs(em._flaeche(gerundet)) == pytest.approx(200 - (4 - math.pi) * 4, rel=2e-3)
    weiter = em.form_umriss(em.FORM_RECHTECK, (0, 0), 0, 20, 10, 0, aufweitung_mm=1.0)
    assert abs(em._flaeche(weiter)) == pytest.approx(22 * 12 - (4 - math.pi), rel=2e-3)   # Ecken mit Radius 1


@pytest.mark.parametrize("drehung, gespiegelt", [(0.0, False), (90.0, False), (37.0, True)])
def test_form_wandert_mit_drehung_und_spiegelung(drehung, gespiegelt):
    e, bib = _mit_form(drehung, gespiegelt)
    e.werkzeuge[0].x_mm, e.werkzeuge[0].y_mm = 5.0, -3.0
    t = em.taschen(e, bib)[0][0]
    f = em.formen(e, bib)[0]
    # Ecken der Form im Rahmen des Werkzeugs, mit der Abbildung der Kontur in den Bin
    ecken_rahmen = em.form_umriss(em.FORM_RECHTECK, (40, 20), 30.0, 8, 4, 0)
    erwartet = t.nach_bin(ecken_rahmen)
    d = np.linalg.norm(f.umriss()[:, None] - erwartet[None], axis=2)      # gleiche Ecken (Reihenfolge egal)
    assert d.min(axis=1).max() < 1e-6 and d.min(axis=0).max() < 1e-6
    assert math.dist(f.mitte, (5.0, -3.0)) == pytest.approx(20.0) and f.platzierung_id == t.platzierung.id


def test_form_tiefe_relativ_und_wandert_mit_der_werkzeughoehe():
    e, bib = _mit_form(tiefe_mm=4.0)
    f = em.formen(e, bib)[0]
    assert (f.basis_mm, f.tiefe_mm, f.relativ_mm) == (10.0, 14.0, 4.0) and not f.begrenzt
    bib["stab"].hoehe_mm = 20.0                                   # Werkzeughöhe ändert sich: Stufe wandert mit
    f = em.formen(e, bib)[0]
    assert (f.basis_mm, f.tiefe_mm, f.relativ_mm) == (20.0, 24.0, 4.0)
    e.werkzeuge[0].formen[0].erhoehend = True
    f = em.formen(e, bib)[0]
    assert (f.tiefe_mm, f.relativ_mm) == (16.0, -4.0)
    # frei: ab Oberkante, nur abziehend
    frei = Einsatz(formen=[em.Form(em.FORM_KREIS, 0, 0, 7, tiefe_mm=9.0)])
    f = em.formen(frei, {})[0]
    assert f.frei and f.tiefe_mm == 9.0 and f.relativ_mm is None and not f.wirkungslos
    frei.formen[0].erhoehend = True
    f = em.formen(frei, {})[0]
    assert f.wirkungslos and em.stufen(frei, []) == []
    assert any(b.art == "form" and "ohne Wirkung" in b.text for b in em.pruefen(frei, {}))


def test_form_bin_hoehe_und_begrenzung():
    e, bib = _mit_form(tiefe_mm=14.0)                             # 10 + 14 = 24 mm → 5 Einheiten
    liste = em.taschen(e, bib)[0]
    assert em.hoehe_fuer_taschen(e, liste) == 5 and not any(b.art == "form" for b in em.pruefen(e, bib))
    e.hoehe = 3                                                   # lässt 14,25 mm
    f = em.formen(e, bib)[0]
    assert f.tiefe_mm == pytest.approx(14.25) and f.begrenzt
    befund = next(b for b in em.pruefen(e, bib) if b.art == "form")
    assert befund.form_id == f.id and befund.ids == (e.werkzeuge[0].id,) and "14,25" in befund.text
    # Sockel höher als die Tasche tief: höchstens bis zur Oberkante
    e, bib = _mit_form(erhoehend=True, tiefe_mm=15.0)
    f = em.formen(e, bib)[0]
    assert f.tiefe_gewuenscht_mm == -5.0 and f.tiefe_mm == 0.0 and f.begrenzt
    assert any(b.art == "form" and "Oberkante" in b.text for b in em.pruefen(e, bib))
    # freie Form bestimmt die Höhe
    frei = Einsatz(formen=[em.Form(em.FORM_KREIS, 0, 0, 7, tiefe_mm=30.0)])
    assert em.hoehe_fuer_taschen(frei, []) == 6                   # 4,75 + 2 + 30 = 36,75 → 6


def test_boden_tiefe_rangfolge():
    """Abziehendes Rechteck, erhöhendes Rechteck mit abziehendem Kreis darin, Form über den Rand, freie Form."""
    bib = _bib(a=_stab(laenge=100, breite=40, hoehe=10.0))         # Tasche 10 mm, Rahmen um (60, 30)
    p = Platzierung("stab", formen=[
        em.Form(em.FORM_RECHTECK, 30, 30, 20, 20, erhoehend=True, tiefe_mm=5.0),     # Sockel bei 5 mm
        em.Form(em.FORM_KREIS, 30, 30, 6, tiefe_mm=2.0),                             # bohrt durch: 12 mm
        em.Form(em.FORM_RECHTECK, 90, 30, 10, 10, tiefe_mm=4.0),                     # 14 mm
        em.Form(em.FORM_RECHTECK, 60, 52, 10, 10, tiefe_mm=0.0),                     # über den Rand: 10 mm
    ])
    e = Einsatz(breite=4, tiefe=3, werkzeuge=[p], formen=[em.Form(em.FORM_KREIS, -70, 0, 8, tiefe_mm=6.0)])
    liste = em.taschen(e, bib)[0]
    st = em.stufen(e, liste)
    assert len(st) == 5 and all(s.rang == em.RANG_FORM for s in st)
    punkte = {"tasche": (0, 15), "sockel": (-25, -5), "kreis": (-30, 0), "rechteck": (30, 0),
              "ueber_rand": (0, 24), "neben": (0, 40), "frei": (-70, 0), "leer": (-70, 40)}
    tiefen = dict(zip(punkte, em.boden_tiefe(np.array(list(punkte.values()), float), liste, st)))
    assert tiefen == pytest.approx({"tasche": 10, "sockel": 5, "kreis": 12, "rechteck": 14, "ueber_rand": 10,
                                    "neben": 0, "frei": 6, "leer": 0})
    # ein Sockel über den Taschenrand wirkt nur in der Tasche
    p.formen[0].x_mm = 15.0                                       # ragt 5 mm links über die Tasche (Offset 0,5)
    st = em.stufen(e, em.taschen(e, bib)[0])
    assert em.boden_tiefe(np.array([[-53.5, 0.0], [-45.0, 0.0]]), liste, st) == pytest.approx([0.0, 5.0])


def test_form_anlegen_haengt_am_werkzeug_oder_frei():
    bib = _bib(a=_stab("a"))
    e = Einsatz(breite=3, tiefe=2, werkzeuge=[Platzierung("a", 0, 0, 90.0, True)])
    a = e.werkzeuge[0]
    f, p = em.form_anlegen(e, bib, em.FORM_RECHTECK, (0, 10), 8, 4, 20.0)
    assert p is a and f in a.formen and f.tiefe_mm == em.FORM_STUFE_MM and not f.erhoehend
    g = next(x for x in em.formen(e, bib) if x.id == f.id)
    assert g.mitte == pytest.approx((0, 10), abs=1e-3) and g.drehung_grad == pytest.approx(20.0)
    em.form_lage_setzen(e, bib, f.id, (2, -5), 45.0)
    g = next(x for x in em.formen(e, bib) if x.id == f.id)
    assert g.mitte == pytest.approx((2, -5), abs=1e-3) and g.drehung_grad == pytest.approx(45.0)
    h, q = em.form_anlegen(e, bib, em.FORM_KREIS, (-70, 40), 6, erhoehend=True)
    assert q is None and e.formen == [h] and h.tiefe_mm == em.FORM_TIEFE_FREI_MM and not h.erhoehend
    assert em.form_suchen(e, f.id) == (f, a) and em.form_entfernen(e, f.id) and not em.form_entfernen(e, f.id)
    assert a.formen == []


def test_form_wand_steg_und_groesse():
    bib = _bib(a=_stab("a", laenge=20, breite=20), b=_stab("b", laenge=20, breite=20))
    p = Platzierung("a", -20, 0, formen=[em.Form(em.FORM_RECHTECK, 40, 20, 30, 10)])   # ragt 5 mm rechts hinaus
    q = Platzierung("b", 30, 0)                                   # Tasche b links bei 19,5 mm, Form bis 15 mm
    e = Einsatz(breite=3, tiefe=1, steg_mm=5.0, werkzeuge=[p, q])
    befunde = [b for b in em.pruefen(e, bib) if b.form_id is not None]
    steg = next(b for b in befunde if b.art == "steg")
    assert steg.ids == (p.id, q.id) and steg.wert_mm == pytest.approx(4.5, abs=0.05)
    assert not any(b.art == "steg" and b.form_id is None for b in em.pruefen(e, bib))
    # ein Sockel ragt nicht hinaus: kein Steg-Befund
    p.formen[0].erhoehend = True
    assert not [b for b in em.pruefen(e, bib) if b.form_id is not None]
    # Größe automatisch: abziehende Form, die hinausragt, zählt mit; freie Formen rücken
    p.formen[0].erhoehend = False
    e = Einsatz(werkzeuge=[Platzierung("a", formen=[em.Form(em.FORM_RECHTECK, 20, 20, 50, 10)])])
    assert em.groesse_vorschlagen(e, bib)[:2] == (2, 1)           # 50 + 4 Steg = 54 mm
    frei = Einsatz(groesse_automatisch=True, formen=[em.Form(em.FORM_KREIS, 100, 100, 10)])
    assert em.groesse_anpassen(frei, {}) and (frei.formen[0].x_mm, frei.formen[0].y_mm) == (0.0, 0.0)
    # freie Form an der Wand
    frei.formen[0].x_mm = 14.0                                    # Wand 20,75 − 19 = 1,75 mm
    assert {b.art for b in em.pruefen(frei, {}) if b.form_id} == {"wand"}


# Standard im Bibliothekseintrag (S38, Block 46)

def test_standard_aus_platzierung_und_anwenden_mit_neuen_ids():
    p = Platzierung("stab", 10, 5, 37.0, True,
                    formen=[em.Form(em.FORM_KREIS, 30, 20, 6, 6, erhoehend=True, tiefe_mm=2)],
                    linien=[em.Schnittlinie([(50, 0), (50, 40)])],
                    zonen=[em.Zone(30, 20, tiefe_mm=4), em.Zone(31, 20, tiefe_mm=1)],
                    mulden=[em.Griffmulde(40, 10, 40, 30)])
    assert em.standard_aus_platzierung(Platzierung("stab")) is None
    standard = em.standard_aus_platzierung(p)
    assert set(standard) == {"formen", "schnittlinien", "zonen"}              # Mulden gehören nicht dazu
    assert standard == {k: p.nach_json()[k] for k in standard}               # Schreibweise des Einsatz-JSON
    standard = json.loads(json.dumps(standard))
    neu = Platzierung("stab", -20, 0)
    assert em.standard_anwenden(neu, standard) == 4
    assert [(f.art, f.x_mm, f.erhoehend, f.tiefe_mm) for f in neu.formen] == [(em.FORM_KREIS, 30, True, 2)]
    assert neu.linien[0].punkte == [(50, 0), (50, 40)] and [z.tiefe_mm for z in neu.zonen] == [4, 1]   # Reihenfolge
    alte_ids = {d["id"] for k in standard for d in standard[k]}
    neue_ids = {x.id for x in (*neu.formen, *neu.linien, *neu.zonen)}
    assert not alte_ids & neue_ids and neu.mulden == []
    zweite = Platzierung("stab")
    em.standard_anwenden(zweite, standard)
    assert not neue_ids & {x.id for x in (*zweite.formen, *zweite.linien, *zweite.zonen)}
    # im Einsatz geändert: der Standard bleibt
    neu.formen[0].tiefe_mm = 9.0
    neu.linien[0].punkte.append((0, 0))
    assert standard["formen"][0]["tiefe_mm"] == 2 and len(standard["schnittlinien"][0]["punkte"]) == 2
    # ohne Standard und unbrauchbar
    assert em.standard_anwenden(zweite, None) == 0 and len(zweite.formen) == 1
    for kaputt in ({"formen": [{"art": "stern", "x_mm": 0, "y_mm": 0}]}, {"zonen": ["x"]}, {"schnittlinien": 5}):
        with pytest.raises(ValueError):
            em.standard_anwenden(zweite, kaputt)
        assert len(zweite.formen) == 1 and len(zweite.zonen) == 2           # unverändert


# Block 91: Vorgaben ohne Magnete, zweifarbige Schrift 0,2 mm; ältere Dateien behalten ihre Werte

def test_block91_neue_vorgaben_und_json_rund():
    from werkzeugkontur import gridmass as gm
    e = em.Einsatz()
    assert e.loecher.magnete is False and e.schrift == em.SCHRIFT_ZWEIFARBIG and e.schrift_tiefe_mm == 0.2
    d = e.nach_json()
    assert d["loecher"]["magnete"] is False and d["schrift"] == "zweifarbig" and d["schrift_tiefe_mm"] == 0.2
    g = em.Einsatz.aus_json(d)
    assert g.loecher.magnete is False and g.schrift == em.SCHRIFT_ZWEIFARBIG and g.schrift_tiefe_mm == 0.2
    e2 = em.Einsatz(schrift=em.SCHRIFT_VERTIEFT, loecher=gm.Loecher(magnete=True))
    g2 = em.Einsatz.aus_json(e2.nach_json())
    assert g2.schrift == em.SCHRIFT_VERTIEFT and g2.loecher.magnete is True


def test_block91_alte_dateien_behalten_magnete_und_schrift():
    alt = {"format": 1, "name": "Alt", "breite": 1, "tiefe": 1,
           "loecher": {"schrauben": False}}                     # ohne Magnet-Schlüssel
    g = em.Einsatz.aus_json(alt)
    assert g.loecher.magnete is True and g.schrift == em.SCHRIFT_VERTIEFT and g.schrift_tiefe_mm == 0.6
    ohne = em.Einsatz.aus_json({"format": 1, "name": "Alt"})    # ganz ohne Löcher-Schlüssel
    assert ohne.loecher.magnete is True
    mit = em.Einsatz.aus_json({"format": 1, "loecher": {"magnete": False, "schrauben": False}})
    assert mit.loecher.magnete is False
    keine = em.Einsatz.aus_json({"format": 1, "loecher": None})
    assert keine.loecher is None
