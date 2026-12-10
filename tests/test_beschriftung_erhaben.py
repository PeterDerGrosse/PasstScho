# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 70: Beschriftung vertieft, zweifarbig gefüllt oder erhaben, Farbschicht nur unter Werkzeugen (Lastenheft der
Suite S27, S27b, S27d)."""

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import build123d as bd
import numpy as np
import pytest

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import schrift
from werkzeugkontur import schubladen as sb
from werkzeugkontur.bibliothek import Eintrag, Katalogdaten
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment

WERA = Katalogdaten("Wera", "05073660001", "Schraubendreher Kraftform Plus", "PH 2")


def _rechteck(laenge=30.0, breite=12.0) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib() -> dict:
    return {"stab": Eintrag("Stab", _rechteck(), hoehe_mm=6.0, kennung="stab", katalog=WERA)}


def _einsatz(**kw) -> Einsatz:
    """Bin 2 × 1 (83,5 × 41,5 mm) ohne Lippe, Stab 30 × 12 mm links oben (Tasche 32 × 14 mm, 6 mm tief, von x = −31
    bis 1 und y = −1 bis 13)."""
    kw.setdefault("lippe", False)
    kw.setdefault("offset_mm", 1.0)                 # Maße unten mit Offset 1 mm und Tasche 6 mm (alter Standard)
    return Einsatz(breite=2, tiefe=1, groesse_automatisch=False, werkzeuge=[Platzierung("stab", -15.0, 6.0)], **kw)


def _flaeche(p) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def _textflaeche(text: str, hoehe: float) -> float:
    summe = 0.0
    for z in schrift.setzen(text, hoehe).zeichen:
        for k in z.konturen:
            a = abs(_flaeche(k.punkte(0.05)))
            summe += -a if k.loch else a
    return summe


def _drin(teil, x, y, z) -> bool:
    return teil is not None and teil.is_inside(bd.Vector(x, y, z))


# Modell

def test_json_nur_bei_abweichung_und_alte_dateien():
    e = _einsatz()
    e.formen.append(em.Form(em.FORM_SECHSKANT, 20.0, 8.0, 6.35, 6.35, tiefe_mm=8.0))
    d = e.nach_json()
    for schluessel in ("schrift_hoehe_mm", "schrift_farbig"):
        assert schluessel not in d
    assert d["schrift"] == "zweifarbig" and d["schrift_tiefe_mm"] == em.SCHRIFT_TIEFE_MM    # Block 91: immer geschrieben
    assert "farbschicht" not in d["werkzeuge"][0] and "farbschicht" not in d["formen"][0]
    e.schrift, e.schrift_hoehe_mm, e.schrift_farbig = em.SCHRIFT_ERHABEN, 1.2, True
    e.boden_farbig, e.farbschicht_mm = True, 0.4                      # Block 93: Laufzeitwerte, nicht gespeichert
    d = e.nach_json()
    assert (d["schrift"], d["schrift_hoehe_mm"], d["schrift_farbig"]) == ("erhaben", 1.2, True)
    assert "boden_farbig" not in d and "farbschicht_mm" not in d and "farbschicht" not in d["werkzeuge"][0]
    # alte Datei mit Schalter und Kästchen je Element: lädt, ignoriert beides, die Ausführung bleibt
    alt = {"format": 1, "breite": 1, "tiefe": 1, "schrift": "zweifarbig", "boden_farbig": True, "farbschicht_mm": 1.5,
           "werkzeuge": [{"kennung": "stab", "farbschicht": False, "zonen": [{"x_mm": 1, "y_mm": 1, "farbschicht": True}]}],
           "formen": [{"art": "sechskant", "x_mm": 0, "y_mm": 0, "farbschicht": True}],
           "mulden": [{"x1_mm": 0, "y1_mm": 0, "x2_mm": 5, "y2_mm": 0, "farbschicht": True}]}
    a = Einsatz.aus_json(alt)
    assert a.schrift == em.SCHRIFT_ZWEIFARBIG and not a.boden_farbig and a.farbschicht_mm == em.FARBSCHICHT_MM
    assert (a.schrift_hoehe_mm, a.schrift_farbig) == (em.SCHRIFT_HOEHE_MM, False)
    assert em.farbschicht_wirksam(a.werkzeuge[0]) and em.farbschicht_wirksam(a.werkzeuge[0].zonen[0], a.werkzeuge[0])
    assert not em.farbschicht_wirksam(a.mulden[0])
    em.farbvorgaben_setzen(True, 1.5)
    try:
        b = Einsatz.aus_json(alt)
        assert b.boden_farbig and b.farbschicht_mm == 1.5 and b.zweifarbig
    finally:
        em.farbvorgaben_setzen(False)
    assert a.werkzeuge[0].farbschicht is None and a.werkzeuge[0].zonen[0].farbschicht is None
    assert a.mulden[0].farbschicht is None


def test_zweifarbig_nur_mit_zweiter_farbe():
    assert not _einsatz(schrift=em.SCHRIFT_ERHABEN).zweifarbig
    assert _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True).zweifarbig
    assert not _einsatz(schrift=em.SCHRIFT_VERTIEFT, schrift_farbig=True).zweifarbig


def test_standard_nach_art():
    p = Platzierung("stab")
    zone, form, mulde = em.Zone(1.0, 1.0), em.Form(em.FORM_SECHSKANT, 0, 0), em.Griffmulde(0, 0, 5, 0)
    p.zonen.append(zone)
    assert em.farbschicht_wirksam(p) and em.farbschicht_wirksam(zone, p)
    assert not em.farbschicht_wirksam(form) and not em.farbschicht_wirksam(mulde)
    p.farbschicht = False                                            # alte Abweichungen gelten nicht mehr (Block 93)
    assert em.farbschicht_wirksam(p) and em.farbschicht_wirksam(zone, p)


def test_farbig_an_nach_der_regel_des_koerpers():
    bib = _bib()
    e = _einsatz(boden_farbig=True)
    hex_ = em.Form(em.FORM_SECHSKANT, 20.0, 8.0, 10.0, 10.0, tiefe_mm=8.0)
    e.formen.append(hex_)
    e.mulden.append(em.Griffmulde(10.0, -12.0, 30.0, -12.0, 10.0, 5.0))
    liste = em.taschen(e, bib)[0]
    punkte = [(-15.0, 6.0), (20.0, 8.0), (20.0, -12.0), (0.0, -15.0)]

    def farbig():
        return list(em.farbig_an(e, punkte, liste, em.stufen(e, liste), em.mulden_aufloesen(e, liste)))
    assert farbig() == [True, False, False, False]


def test_gesamthoehe_mit_erhebung_ohne_lippe():
    bib = _bib()
    e = _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_hoehe_mm=1.5)
    liste = em.taschen(e, bib)[0]
    oben = em.schale(e, liste).oberkante_mm
    assert em.schale(e, liste).gesamthoehe_mm == pytest.approx(oben)           # ohne Beschriftung
    em.text_anlegen(e, bib, (-15.0, 6.0), "AB")                                 # im Taschenboden, 6 mm tief
    assert em.schale(e, liste).gesamthoehe_mm == pytest.approx(oben)
    em.text_anlegen(e, bib, (15.0, -10.0), "AB")                                # auf der Oberfläche
    assert em.schale(e, liste).erhebung_mm == pytest.approx(1.5)
    assert em.schale(e, liste).gesamthoehe_mm == pytest.approx(oben + 1.5)
    e.schrift = em.SCHRIFT_VERTIEFT
    assert em.schale(e, liste).gesamthoehe_mm == pytest.approx(oben)
    e.schrift, e.lippe = em.SCHRIFT_ERHABEN, True                               # die Lippe ist höher
    assert em.schale(e, liste).gesamthoehe_mm == pytest.approx(oben + 4.4)


def test_planer_warnt_mit_erhabener_schrift():
    bib = _bib()
    e = _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_hoehe_mm=2.0, hoehe=3)
    em.text_anlegen(e, bib, (15.0, -10.0), "AB")
    s = SimpleNamespace(innenmass=SimpleNamespace(hoehe=22.0), einsaetze=[SimpleNamespace(kennung="e")])
    hoch = sb.einsatz_hoehe_mm(e.nach_json(), bib)
    assert hoch == pytest.approx(23.0)
    assert sb.hoehenwarnungen(s, {"e": hoch}.get, lambda _k: "Fach") == \
        ["Einsatz „Fach“ ist 23 mm hoch, nutzbar sind 22 mm."]
    e.schrift = em.SCHRIFT_VERTIEFT
    flach = sb.einsatz_hoehe_mm(e.nach_json(), bib)
    assert flach == pytest.approx(21.0) and sb.hoehenwarnungen(s, {"e": flach}.get, lambda _k: "Fach") == []


def test_stueckliste_nennt_die_hoehe():
    from werkzeugkontur import stueckliste as stl
    z = stl.EinsatzZeile("e", "Fach", 1, 1, (2, 1, 3), schrift_hoehe_mm=23.0)
    assert "mit erhabener Schrift 23 mm hoch" in z.bemerkung()
    assert "erhaben" not in stl.EinsatzZeile("e", "Fach", 1, 1, (2, 1, 3)).bemerkung()


def test_erhabene_schrift_nicht_in_der_lippe():
    bib = _bib()
    e = _einsatz(lippe=True, schrift=em.SCHRIFT_ERHABEN)
    em.text_anlegen(e, bib, (20.0, -17.0), "AB")                    # Zeichen 1,5 mm vom Rand
    (x,) = em.beschriftungen(e, bib)
    assert x.oberflaeche and not any(x.auf_ebene)
    assert any(b.art == "beschriftung" for b in em.pruefen(e, bib))
    e.schrift = em.SCHRIFT_VERTIEFT                                   # vertieft wie bisher
    assert all(em.beschriftungen(e, bib)[0].auf_ebene)
    e.schrift, e.lippe = em.SCHRIFT_ERHABEN, False
    assert all(em.beschriftungen(e, bib)[0].auf_ebene)


def test_erhabene_schrift_nicht_in_der_lippe_ueber_dem_ueberstand():
    """Block 81: Die Lippe läuft bis an den Außenrand des Überstands; die Randregel misst von dort."""
    bib = _bib()
    e = _einsatz(lippe=True, schrift=em.SCHRIFT_ERHABEN, ueberstand={"vorne": 10.0})
    em.text_anlegen(e, bib, (20.0, -27.0), "AB")                    # 1,5 mm vom Außenrand des Überstands
    em.text_anlegen(e, bib, (20.0, -17.0), "CD")                    # über der alten Rasterkante, weit vom Rand
    am_rand, innen = em.beschriftungen(e, bib)
    assert am_rand.oberflaeche and not any(am_rand.auf_ebene)
    assert innen.oberflaeche and all(innen.auf_ebene)


def test_begrenzte_tiefe_als_hinweis():
    bib = _bib()
    # Höhe 2 (14 mm), Boden 0,5 mm, Tasche 8,5 mm tief: Taschenboden auf 5,5 mm, über dem Fuß 0,75 mm
    e = Einsatz(breite=2, tiefe=1, hoehe=2, boden_mm=0.5, groesse_automatisch=False, lippe=False,
                schrift_tiefe_mm=0.6, werkzeuge=[Platzierung("stab", -15.0, 6.0, tiefe_mm=8.5)])
    em.text_anlegen(e, bib, (-15.0, 6.0), "AB")
    befunde = [b for b in em.pruefen(e, bib) if b.art == "schrift_tiefe"]
    assert len(befunde) == 1 and "auf 0,3 mm begrenzt" in befunde[0].text
    assert befunde[0].wert_mm == pytest.approx(0.6 - 0.35)
    e.schrift_tiefe_mm = 0.3
    assert not [b for b in em.pruefen(e, bib) if b.art == "schrift_tiefe"]
    e.schrift_tiefe_mm, e.schrift = 0.6, em.SCHRIFT_ERHABEN               # erhaben: nichts zu begrenzen
    assert not [b for b in em.pruefen(e, bib) if b.art == "schrift_tiefe"]


# Körper

@pytest.fixture(scope="module")
def koerper():
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    roh = einsatz_koerper(_einsatz(), bib)
    e = _einsatz(schrift=em.SCHRIFT_ERHABEN)
    em.text_anlegen(e, bib, (-15.0, 6.0), "AB")                       # im Taschenboden
    em.text_anlegen(e, bib, (15.0, -12.0), "AB")                      # auf der Oberfläche
    em.code_anlegen(e, bib, (12.0, 6.0))                              # Code auf der Oberfläche
    einfarbig = einsatz_koerper(e, bib, farben=None)
    e2 = Einsatz.aus_json(e.nach_json())
    e2.schrift_farbig, e2.boden_farbig = True, True
    zweifarbig = einsatz_koerper(e2, bib, farben=None)
    boden = einsatz_koerper(_einsatz(boden_farbig=True), bib, farben=True)
    schilder = em.beschriftungen(e, bib)
    code = next(x for x in schilder if x.code)
    modul = sum(abs(k.segmente[1][2][0] - k.segmente[0][1][0]) * abs(k.segmente[1][2][1] - k.segmente[0][1][1])
                for z in code.satz.zeichen for k in z.konturen)
    return {"bib": bib, "roh": roh, "einfarbig": einfarbig, "zweifarbig": zweifarbig, "boden": boden,
            "text": _textflaeche("AB", em.TEXT_HOEHE_MM), "code": modul}


def test_erhaben_einfarbig(koerper):
    k = koerper["einfarbig"]
    assert k.teil.is_valid and len(k.teil.solids()) == 1 and not k.warnungen
    assert k.grund is None and k.farbe is None
    dazu = k.teil.volume - koerper["roh"].teil.volume
    soll = (2 * koerper["text"] + koerper["code"]) * em.SCHRIFT_HOEHE_MM
    assert dazu == pytest.approx(soll, rel=0.03)
    oben = k.schale.oberkante_mm
    assert k.teil.bounding_box().max.Z == pytest.approx(oben + em.SCHRIFT_HOEHE_MM, abs=1e-3)
    assert k.schale.gesamthoehe_mm == pytest.approx(oben + em.SCHRIFT_HOEHE_MM)


def test_erhaben_zweifarbig_mit_farbschicht_darunter(koerper):
    k = koerper["zweifarbig"]
    assert k.grund.is_valid and k.farbe.is_valid and not k.warnungen
    schicht = koerper["boden"].farbe.volume
    erhaben = (2 * koerper["text"] + koerper["code"]) * em.SCHRIFT_HOEHE_MM
    # Farbe: ganze Schicht (keine Aussparung unter erhabener Schrift) und alle Zeichen
    assert k.farbe.volume == pytest.approx(schicht + erhaben, rel=0.03)
    assert k.grund.volume == pytest.approx(koerper["roh"].teil.volume - schicht, rel=1e-4)
    # STL und STEP: einfarbig erhaben, vereinigt
    assert len(k.teil.solids()) == 1
    assert k.teil.volume == pytest.approx(koerper["einfarbig"].teil.volume, rel=1e-5)
    # die Schicht unter dem Zeichen im Taschenboden bleibt ganz
    oben = k.schale.oberkante_mm
    assert _drin(k.farbe, -15.0, 6.0, oben - 6.0 - em.FARBSCHICHT_MM / 2) or \
        _drin(k.farbe, -16.0, 6.0, oben - 6.0 - em.FARBSCHICHT_MM / 2)


def test_dreimf_mit_erhabener_farbe(koerper, tmp_path):
    import re
    import zipfile
    from werkzeugkontur import gridfinity as g
    k = koerper["zweifarbig"]
    pfad = g.dreimf_zweifarbig("Erhaben", k.grund, k.farbe, tmp_path / "erhaben.3mf")
    modell = zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8")
    assert sorted(re.findall(r'<object [^>]*name="([^"]+)"', modell)) == sorted(["Erhaben", g.TEIL_GRUND,
                                                                                 g.TEIL_FARBE])


def test_erhaben_einfarbig_in_der_3mf_ohne_farbe():
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    e = _einsatz(schrift=em.SCHRIFT_ERHABEN, boden_farbig=True)
    em.text_anlegen(e, bib, (15.0, -12.0), "AB")
    k = einsatz_koerper(e, bib, farben=None)
    oben = k.schale.oberkante_mm
    assert k.grund.is_valid and k.farbe.is_valid and not k.warnungen
    assert k.grund.bounding_box().max.Z == pytest.approx(oben + em.SCHRIFT_HOEHE_MM, abs=1e-3)
    assert k.farbe.bounding_box().max.Z == pytest.approx(oben - 6.0, abs=1e-3)       # nur die Schicht


def test_farbschicht_nur_unter_werkzeug_nicht_unter_sechskant_und_mulde():
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    e = _einsatz(boden_farbig=True)
    hex_ = em.Form(em.FORM_SECHSKANT, 20.0, 8.0, 10.0, 10.0, tiefe_mm=8.0)
    e.formen.append(hex_)
    e.mulden.append(em.Griffmulde(10.0, -12.0, 30.0, -12.0, 10.0, 5.0))
    k = einsatz_koerper(e, bib, farben=True)
    oben, d = k.schale.oberkante_mm, em.FARBSCHICHT_MM
    assert k.farbe is not None and k.farbe.is_valid and not k.warnungen
    assert _drin(k.farbe, -15.0, 6.0, oben - 6.0 - d / 2)               # Werkzeug: farbig
    assert not _drin(k.farbe, 20.0, 8.0, oben - 8.0 - d / 2)            # Sechskant ohne Kästchen: Grundfarbe
    assert _drin(k.grund, 20.0, 8.0, oben - 8.0 - d / 2)
    assert not _drin(k.farbe, 20.0, -12.0, oben - 5.0 - d / 2)          # Griffmulde: Grundfarbe
    assert k.farbe.volume == pytest.approx(32 * 14 * d, rel=0.03)


def test_globale_option_steuert_die_farbschicht():
    """Block 93: Schalter und Dicke kommen aus den Optionen; geladene Einsätze bekommen sie, ohne dass die Datei sie
    nennt. Netzkern (Vorschau, 3MF) und B-Rep folgen demselben Wert."""
    from werkzeugkontur import netzkern
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    daten = _einsatz().nach_json()
    aus = Einsatz.aus_json(daten)
    assert not aus.boden_farbig
    assert einsatz_koerper(aus, bib, farben=True).farbe is None
    em.farbvorgaben_setzen(True, 0.8)
    an = Einsatz.aus_json(daten)
    assert an.boden_farbig and an.farbschicht_mm == 0.8
    k = einsatz_koerper(an, bib, farben=True)
    assert k.farbe is not None and k.farbe.volume == pytest.approx(32 * 14 * 0.8, rel=0.03)
    nk = netzkern.netzkern_koerper(an, bib)
    assert nk.farbe is not None and nk.farbe.volume() == pytest.approx(32 * 14 * 0.8, rel=0.03)
    em.farbvorgaben_setzen(True, 0.8, drucker_zweifarbig=False)
    assert netzkern.netzkern_koerper(Einsatz.aus_json(daten), bib).farbe is None
    assert einsatz_koerper(Einsatz.aus_json(daten), bib, farben=True).farbe is None


def test_zone_folgt_der_tasche():
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    e = _einsatz(boden_farbig=True)
    p = e.werkzeuge[0]
    p.linien.append(em.Schnittlinie([(15.0, -3.0), (15.0, 15.0)]))       # teilt die Tasche bei x = 15 (im Werkzeug)
    p.zonen.append(em.Zone(25.0, 6.0, tiefe_mm=2.0))                      # rechter Teil 2 mm tiefer
    k = einsatz_koerper(e, bib, farben=True)
    oben, d = k.schale.oberkante_mm, em.FARBSCHICHT_MM
    links, rechts = (-25.0, 6.0), (-5.0, 6.0)
    assert _drin(k.farbe, *links, oben - 6.0 - d / 2) and _drin(k.farbe, *rechts, oben - 8.0 - d / 2)


def test_schrift_auf_boden_ohne_farbe_wird_nicht_verschluckt():
    """Schrift im Boden einer Form ohne Farbschicht ist zweifarbig gefüllt wie auf der Oberfläche."""
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    e = _einsatz(boden_farbig=True, schrift=em.SCHRIFT_ZWEIFARBIG)
    e.formen.append(em.Form(em.FORM_RECHTECK, 18.0, -5.0, 30.0, 16.0, tiefe_mm=3.0))
    em.text_anlegen(e, bib, (18.0, -5.0), "AB")
    k = einsatz_koerper(e, bib, farben=None)
    oben, d = k.schale.oberkante_mm, em.FARBSCHICHT_MM
    assert not k.warnungen and k.farbe is not None
    flaeche = _textflaeche("AB", em.TEXT_HOEHE_MM)
    schicht = 32 * 14 * d
    assert k.farbe.volume == pytest.approx(schicht + flaeche * em.SCHRIFT_TIEFE_MM, rel=0.03)
    assert k.farbe.bounding_box().max.Z == pytest.approx(oben - 3.0, abs=1e-3)


def test_griffmulde_ueber_der_tasche_bleibt_grundfarbe():
    """Eine Mulde quer über die Tasche endet knapp über deren Boden; die Schicht der Tasche bleibt trotzdem ganz (der
    Schnitt mit dem runden Muldenboden scheiterte früher still). Mit Kästchen färbt die Mulde ihren Boden außerhalb
    der Tasche."""
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    e = _einsatz(boden_farbig=True)
    e.mulden.append(em.Griffmulde(-15.0, 2.0, -15.0, 10.0, 16.0))
    k = einsatz_koerper(e, bib, farben=True)
    oben, d = k.schale.oberkante_mm, em.FARBSCHICHT_MM
    assert not k.warnungen and k.farbe.volume == pytest.approx(32 * 14 * d, rel=0.03)
    assert not _drin(k.farbe, -15.0, -4.0, oben - 1.0)


def test_vorschau_zeigt_erhabene_farbe():
    from werkzeugkontur.einsatz import vorschau_netz
    bib = _bib()
    e = _einsatz(schrift=em.SCHRIFT_ERHABEN, schrift_farbig=True)
    em.text_anlegen(e, bib, (15.0, -12.0), "AB")
    v = vorschau_netz(e, bib)
    assert v.netz.farbig is not None and v.netz.farbig.any()
    assert v.schale.gesamthoehe_mm == pytest.approx(v.schale.oberkante_mm + em.SCHRIFT_HOEHE_MM)
    from werkzeugkontur.netz3d import beschriftung
    assert f"{v.schale.oberkante_mm + 0.6:.1f} mm hoch".replace(".", ",") in beschriftung(v.schale)


# Designer

@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ansicht(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    from werkzeugkontur.bibliothek import Bibliothek
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    bib = Bibliothek.oeffnen(tmp_path / "Bibliothek")
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab", katalog=WERA))
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    f.show()
    yield a
    f.close()


def test_ausfuehrung_im_abschnitt_beschriftung(ansicht):
    a = ansicht
    fenster = a.window()
    for w in (a.auswahl_schrift, a.feld_schrift_tiefe, a.feld_schrift_hoehe, a.schalter_schrift_farbig):
        assert a.schrift_panel.isAncestorOf(w)
        assert not a.text_panel.isAncestorOf(w) and not a.code_panel.isAncestorOf(w)
    assert [a.auswahl_schrift.itemData(i) for i in range(a.auswahl_schrift.count())] == list(em.SCHRIFT_ARTEN)
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 3)
    a.hinzufuegen("stab")
    id = a.code_anlegen((0.0, -25.0))
    assert id is not None and a.code_panel.isVisibleTo(fenster) and not a.text_panel.isVisibleTo(fenster)
    # Block 116: die Ausführung gilt für den ganzen Einsatz und steht im Reiter „Einsatz“, Gruppe Beschriftung; der
    # Knopf „Ausführung der Schrift …“ auf der Seite Code springt dorthin
    assert not a.schrift_panel.isVisibleTo(fenster)
    verweis = next(k for k in a.code_panel.findChildren(type(a.knopf_code_entfernen))
                   if k.text() == "Ausführung der Schrift …")
    verweis.click()
    assert a.seite_einsatz.isVisibleTo(fenster) and a.gruppen["beschriftung"].aufgeklappt
    assert a.schrift_panel.isVisibleTo(fenster) and a.auswahl_schrift.isVisibleTo(fenster)
    assert a.feld_schrift_tiefe.isVisibleTo(fenster) and not a.feld_schrift_hoehe.isVisibleTo(fenster)
    # erhaben: Höhe und Kästchen statt Tiefe, je ein Schritt
    a.auswahl_schrift.setCurrentIndex(2)
    a.auswahl_schrift.activated.emit(2)
    assert a.einsatz.schrift == em.SCHRIFT_ERHABEN and a.label_schrift_mass.text() == "Höhe"
    assert a.feld_schrift_hoehe.isVisibleTo(fenster) and not a.feld_schrift_tiefe.isVisibleTo(fenster)
    a.feld_schrift_hoehe.setValue(1.0)
    a.schalter_schrift_farbig.setChecked(True)
    assert (a.einsatz.schrift_hoehe_mm, a.einsatz.schrift_farbig, a.einsatz.zweifarbig) == (1.0, True, True)
    assert a.rueckgaengig().name == "Schrift in zweiter Farbe" and not a.einsatz.schrift_farbig
    assert a.rueckgaengig().name == "Höhe der Schrift" and a.einsatz.schrift_hoehe_mm == em.SCHRIFT_HOEHE_MM
    assert a.rueckgaengig().name == "Ausführung der Schrift" and a.einsatz.schrift == em.SCHRIFT_ZWEIFARBIG
    assert a.wiederholen().name == "Ausführung der Schrift" and a.einsatz.schrift == em.SCHRIFT_ERHABEN
    assert not a.schalter_schrift_farbig.isChecked()


def test_hinweis_zur_begrenzten_tiefe(ansicht):
    a = ansicht
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 4)
    a.eigenschaft_setzen("tiefe", 3)
    pid = a.hinzufuegen("stab")
    # Block 116: der Hinweis steht im Reiter „Einsatz“ (Gruppe Beschriftung), gewählt ist der Text im Reiter
    # „Auswahl“; geprüft wird deshalb die Sichtbarkeit im Abschnitt selbst
    assert not a.label_schrift_hinweis.isVisibleTo(a.schrift_panel)
    a.eigenschaft_setzen("hoehe", 3)                                  # 21 mm
    a.eigenschaft_setzen("boden_mm", 0.5)
    a.tiefe_setzen(pid, 15.5)                                         # Boden auf 5,5 mm
    a.einsatz.schrift_tiefe_mm = 0.6                                  # Vorgabe seit Block 91 ist 0,2 mm: dann kein Hinweis
    a.text_anlegen((0.0, 0.0))
    assert a.label_schrift_hinweis.isVisibleTo(a.schrift_panel) and "begrenzt" in a.label_schrift_hinweis.text()
    assert "begrenzt" in a.label_text_ebene.text()


def test_seitenfeld_ohne_farbschicht_kaestchen(ansicht):
    a = ansicht
    for name in ("schalter_wz_farbschicht", "schalter_form_farbschicht",
                 "schalter_zone_farbschicht", "schalter_mulde_farbschicht"):
        assert not hasattr(a, name), name


def test_farbvorgaben_gelten_fuer_offenen_einsatz(ansicht):
    a = ansicht
    assert not a.einsatz.boden_farbig
    try:
        em.farbvorgaben_setzen(True, 0.8)
        a.farbvorgaben_neu()
        assert a.einsatz.boden_farbig and a.einsatz.farbschicht_mm == 0.8 and a.einsatz.zweifarbig
        assert "boden_farbig" not in a.einsatz.nach_json()
        em.farbvorgaben_setzen(True, 0.8, drucker_zweifarbig=False)       # einfarbiger Standarddrucker: aus
        assert not Einsatz().boden_farbig and Einsatz().schrift == em.SCHRIFT_VERTIEFT
        assert Einsatz().schrift_tiefe_mm == em.SCHRIFT_TIEFE_ALT_MM
    finally:
        em.farbvorgaben_setzen(False)

def _p_json(a, pid):
    return next(d for d in a.einsatz.nach_json()["werkzeuge"] if d["id"] == pid)
