# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 136, Merge der Spuren A (Formen, Texte, Codes im Fach) und B (Scoop): beide zusammen in beiden Kernen,
Lage auf dem Scoop (rot, nicht gebaut, live beim Ziehen), Farbe am Sockelfuß, Befundtexte und Löcher im Boden."""

from __future__ import annotations

import math
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m3
import numpy as np
import pytest

from werkzeugkontur import einlage as el
from werkzeugkontur import einsatz as ez
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import faecher as fc
from werkzeugkontur import faecher_elemente as fe
from werkzeugkontur import gridfinity as g
from werkzeugkontur import gridmass as gm
from werkzeugkontur import netzkern as nk
from werkzeugkontur import netzvergleich as nv

UNBEGRENZT = em.Druckbett("unbegrenzt", math.inf, math.inf)


def _bin(boden=3.0, bodenart=em.BODEN_AUS, loecher=None) -> em.Einsatz:
    e = em.Einsatz(breite=3, tiefe=2, hoehe=4, lippe=True, loecher=loecher or gm.Loecher())
    em.faecher_gleich(e, 3, 1)
    e.boden_mm = boden
    e.bodenart = bodenart
    e.farbschicht_mm = 0.6
    return e


def _mitte(f: fe.FachFlaeche) -> tuple[float, float]:
    return (f.lichte.x0 + f.lichte.x1) / 2, (f.lichte.y0 + f.lichte.y1) / 2


def _form(e, art=em.FORM_KREIS, mitte=(0.0, 0.0), breite=10.0, **werte) -> em.Form:
    f = em.Form(art, float(mitte[0]), float(mitte[1]), breite, breite, **werte)
    e.formen.append(f)
    return f


def _aufgeloest(e, id) -> em.FormImBin:
    return next(f for f in em.formen_aufloesen(e, []) if f.id == id)


def _alles(bodenart=em.BODEN_AUS, schrift=em.SCHRIFT_VERTIEFT) -> em.Einsatz:
    """Drei Fächer: links Vertiefung mit „Farbiger Boden“ und Sockel darin, Mitte Vertiefung und Text, rechts Scoop
    hinten mit Sockel davor, dazu Form und Text auf der Rampe (rot, nicht gebaut)."""
    e = _bin(bodenart=bodenart)
    a, b, c = fe.flaechen(e)
    fc.scoop_setzen(e.faecher, c.id, "hinten", 10.0)
    ax, ay = _mitte(a)
    _form(e, mitte=(ax, ay), breite=16.0, tiefe_mm=1.5, farbiger_boden=True)
    _form(e, mitte=(ax, ay), breite=6.0, erhoehend=True, tiefe_mm=5.0)
    bx, by = _mitte(b)
    _form(e, em.FORM_RECHTECK, (bx, by - 15.0), tiefe_mm=1.0)
    em.text_anlegen(e, {}, (bx, by + 15.0), "AB")
    cx, cy = _mitte(c)
    _form(e, em.FORM_SECHSKANT, (cx, cy - 10.0), breite=8.0, erhoehend=True, tiefe_mm=6.0)
    _form(e, mitte=(cx, c.lichte.y1 - 4.0), breite=6.0, tiefe_mm=1.0)            # auf der Rampe
    em.text_anlegen(e, {}, (cx, c.lichte.y1 - 6.0), "XY")                          # auf der Rampe
    e.schrift, e.schrift_tiefe_mm = schrift, 0.4
    if bodenart == em.BODEN_EINLAGE:
        e.zapfen = [(bx - 8.0, by), (cx, c.lichte.y1 - 5.0)]                       # der zweite auf der Rampe
    return e


def _xor(a: m3.Manifold, b: m3.Manifold) -> float:
    return (a - b).volume() + (b - a).volume()


def _punkt_in(cs: m3.CrossSection, p) -> bool:
    klein = m3.CrossSection.square((0.2, 0.2), True).translate(tuple(p))
    return (cs ^ klein).area() > 0.03


FAELLE = {"einfarbig": (em.BODEN_AUS, em.SCHRIFT_VERTIEFT), "zweifarbig": (em.BODEN_ZWEIFARBIG, em.SCHRIFT_VERTIEFT),
          "einlage": (em.BODEN_EINLAGE, em.SCHRIFT_ZWEIFARBIG)}


def test_lage_und_befunde_ohne_doppelte():
    e = _alles(em.BODEN_EINLAGE, em.SCHRIFT_ZWEIFARBIG)
    gebaut = {f.id for f in em.fach_formen_gebaut(e, [])}
    assert e.formen[4].id not in gebaut and len(gebaut) == 4
    assert _aufgeloest(e, e.formen[4].id).fach_grund == fe.SCOOP
    befunde = em.pruefen(e, {}, UNBEGRENZT)
    scoop = [b for b in befunde if b.art == "scoop"]
    assert sorted((b.form_id or "", b.beschriftung_id or "") for b in scoop) == sorted(
        [(e.formen[4].id, ""), ("", e.beschriftungen[1].id)])                     # je Element genau einer
    assert not any(b.beschriftung_id == e.beschriftungen[1].id and b.art != "scoop" for b in befunde)
    assert [b.zapfen_index for b in befunde if b.art == "zapfen"] == [1]           # 2b: Zapfen auf der Rampe
    # Label separat: Text auf der Rampe gibt keinen zweiten Befund und keine Tasche
    e.label_separat = True
    befunde = em.pruefen(e, {}, UNBEGRENZT)
    assert [b.art for b in befunde if b.beschriftung_id == e.beschriftungen[1].id] == ["scoop"]
    taschen = em.label_taschen(e, em.beschriftungen_aufloesen(e, []), em.schale(e, []))
    assert [t.schild.id for t in taschen] == [e.beschriftungen[0].id]


@pytest.mark.parametrize("name", list(FAELLE))
def test_beide_kerne_mit_scoop_formen_und_text(name):
    bodenart, schrift = FAELLE[name]
    e = _alles(bodenart, schrift)
    farben = None if bodenart != em.BODEN_AUS else False
    einlagen = bodenart == em.BODEN_EINLAGE
    k = nk.netzkern_koerper(e, {}, farben=farben, einlagen=einlagen)
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=farben, einlagen=einlagen)
        brep = nv.brep_manifold(ref.teil, 0.02)
    assert not k.warnungen and not ref.warnungen
    assert len(k.teil.decompose()) == 1 and len(brep.decompose()) == 1
    v = float(ref.teil.volume)
    assert abs(k.teil.volume() - v) / v < 0.002
    assert _xor(k.teil, brep) / v < 5e-4
    if bodenart == em.BODEN_ZWEIFARBIG:
        assert k.farbe.volume() == pytest.approx(ref.farbe.volume, rel=0.003)
        assert k.grund.volume() == pytest.approx(ref.grund.volume, rel=0.002)
        # keine Farbschicht unter der Rampe (Spur B) und keine unter dem Sockel (Spur A)
        z0, z1 = fc.farbschicht_z(e)
        schnitt = k.farbe.slice((z0 + z1) / 2)
        _a, _b, c = fe.flaechen(e)
        assert not _punkt_in(schnitt, (_mitte(c)[0], c.lichte.y1 - 3.0))
        assert not _punkt_in(schnitt, (_mitte(c)[0], _mitte(c)[1] - 10.0))
        assert _punkt_in(schnitt, (_mitte(c)[0] + 15.0, _mitte(c)[1] - 10.0))
    if einlagen:
        assert len(k.einlagen) == len(ref.einlagen) == 4                    # drei Fächer und der Boden der Vertiefung
        for a_, b_ in zip(sorted(x.volume() for x in k.einlagen), sorted(x.volume for x in ref.einlagen)):
            assert a_ == pytest.approx(b_, rel=0.005)
        assert [z.grund for z in k.zapfen] == [None, "scoop"]


@pytest.mark.parametrize("kern", ["netz", "brep"])
def test_sockelfuss_in_farbiger_vertiefung_in_grundfarbe(kern):
    """2c: Der Sockel in einer Vertiefung mit „Farbiger Boden“ ist bis zum Fuß Grundfarbe; der Boden der Vertiefung
    um ihn herum bleibt farbig."""
    e = _bin(bodenart=em.BODEN_ZWEIFARBIG)
    a = fe.flaechen(e)[0]
    ax, ay = _mitte(a)
    tief = _form(e, mitte=(ax, ay), breite=16.0, tiefe_mm=1.5, farbiger_boden=True)
    _form(e, mitte=(ax, ay), breite=6.0, erhoehend=True, tiefe_mm=5.0)
    if kern == "netz":
        farbe = nk.netzkern_koerper(e, {}, farben=None).farbe
    else:
        with g.GEOMETRIE_SPERRE:
            ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=None)
            farbe = nv.brep_manifold(ref.farbe, 0.02)
    b = e.hoehe * gm.HOEHENEINHEIT_MM - _aufgeloest(e, tief.id).tiefe_mm
    for z in (b - 0.3, b + 0.1, b + 0.4):
        schnitt = farbe.slice(z)
        assert not _punkt_in(schnitt, (ax, ay)) and not _punkt_in(schnitt, (ax + 2.5, ay)), z
    assert _punkt_in(farbe.slice(b - 0.3), (ax + 5.5, ay))
    # ohne Sockel ist die Mitte der Vertiefung farbig (der Test misst also etwas)
    e.formen.pop()
    assert _punkt_in(nk.netzkern_koerper(e, {}, farben=None).farbe.slice(b - 0.3), (ax, ay))


def test_schrift_ueber_dem_loch_ohne_platz_sagt_kein_platz():
    """2d: Text über einem Schraubloch bei 2 mm Boden wird gar nicht vertieft: kein „nur 0,0 mm tief“."""
    e = _bin(boden=2.0, loecher=gm.Loecher(schrauben=True))
    em.faecher_gleich(e, 1, 1)
    e.boden_mm = 2.0                                   # gespeicherter Bin von vor dem Standard 2,1 mm
    e.schrift, e.schrift_tiefe_mm = em.SCHRIFT_VERTIEFT, 1.0
    em.text_anlegen(e, {}, (-29.0, -8.0), "IIIIII")                 # Schraubloch der Zelle vorne links
    [befund] = [b for b in em.pruefen(e, {}, UNBEGRENZT) if b.art == "schrift_tiefe"]
    assert "kein Platz im Fachboden, wird nicht vertieft" in befund.text and "0,0 mm" not in befund.text
    noetig = fe.aufgerundet(1.0 + gm.SCHRAUBE_TIEFE_MM + gm.BODEN_UNTER_MAGNET_MM - gm.FUSS_HOEHE_MM)
    assert f"{noetig:.1f}".replace(".", ",") + " mm" in befund.text


def test_zapfen_automatisch_meidet_scoop_und_formen():
    """2b: automatische Zapfen landen nach dem Merge weder auf der Rampe noch auf einer gebauten Form."""
    e = _alles(em.BODEN_EINLAGE, em.SCHRIFT_ZWEIFARBIG)
    e.zapfen = []
    vorschlag = el.zapfen_automatisch(e, {})
    assert vorschlag
    assert all(z.grund is None for z in em.zapfen_pruefen(e, vorschlag, []))
    rampen = fe.scoop_rampen(e)
    for x, y in vorschlag:
        assert not any(r.x0 <= x <= r.x1 and r.y0 <= y <= r.y1 for r in rampen)




@pytest.mark.parametrize("ky", [-16.55, -16.5, -17.3, -12.0])
def test_einlagen_zweier_farbiger_vertiefungen_verschiedener_tiefe(ky):
    """Fable 30.11.2026: Rechteck 1,0 mm und Kreis 1,2 mm tief mit „Farbiger Boden“; der Netzkern baute eine sechste
    Einlage (deckungsgleich mit der des Rechtecks, 0,2 mm im Bin). Je Einlage gleich in beiden Kernen (XOR)."""
    e = _bin(bodenart=em.BODEN_EINLAGE)
    cx = _mitte(fe.flaechen(e)[2])[0]
    _form(e, em.FORM_RECHTECK, (cx - 4.0, -27.55), 6.0, tiefe_mm=1.0, farbiger_boden=True)
    _form(e, em.FORM_KREIS, (cx + 8.0, ky), 10.0, tiefe_mm=1.2, farbiger_boden=True)
    k = nk.netzkern_koerper(e, {}, farben=False, einlagen=True)
    with g.GEOMETRIE_SPERRE:
        ref = ez.einsatz_koerper(e, {}, UNBEGRENZT, bin_gemerkt=True, farben=False, einlagen=True)
        brep = [nv.brep_manifold(x, 0.01) for x in ref.einlagen]
    assert len(k.einlagen) == len(brep) == 5                    # drei Fächer, Rechteck, Kreis
    for a_ in k.einlagen:
        b_ = min(brep, key=lambda x: _xor(a_, x))
        assert _xor(a_, b_) / a_.volume() < 0.01
        assert (a_ ^ k.teil).volume() < 1e-3                     # keine Einlage steckt im Bin


def _loch_befunde(e):
    return [b for b in em.pruefen(e, {}, UNBEGRENZT) if b.art == "loch_rest"]


@pytest.mark.parametrize("boden, erwartet", [(2.0, "nur 0,75 mm Material. Boden auf 2,1 mm"),
                                             (1.0, "nach oben offen"), (1.25, "nach oben offen"), (2.05, None),
                                             (3.0, None)])
def test_fach_bin_material_ueber_den_schraubloechern(boden, erwartet):
    """2f: Schraubloch 6 mm, Fuß 4,75 mm: unter 2,05 mm Boden bleiben weniger als 0,8 mm, unter 1,25 mm ist es offen."""
    e = _bin(boden=boden, loecher=gm.Loecher(schrauben=True))
    befunde = _loch_befunde(e)
    if erwartet is None:
        assert befunde == []
        return
    [b] = befunde
    assert erwartet in b.text and "Schraubl" in b.text
    if "offen" in erwartet:
        assert "Boden auf 2,1 mm" in b.text
    # nichts gesperrt: der Körper entsteht wie bisher
    k = nk.netzkern_koerper(e, {}, farben=False)
    assert not k.warnungen and k.teil.volume() > 0


def test_fach_bin_mit_einlage_zaehlt_die_vertiefung_magnete_flach():
    e = _bin(boden=2.0, bodenart=em.BODEN_EINLAGE, loecher=gm.Loecher(schrauben=True))
    [b] = _loch_befunde(e)
    assert "0,15 mm" in b.text and "Boden auf 2,7 mm" in b.text
    # Magnete (2,4 mm tief) liegen weit unter dem Boden: kein Befund
    assert _loch_befunde(_bin(boden=0.8, loecher=gm.Loecher(magnete=True))) == []
    tief = _bin(boden=1.0, loecher=gm.Loecher(magnete=True, magnet_tiefe_mm=5.5))
    [b] = _loch_befunde(tief)
    assert "Magnetlöchern bleiben nur 0,25 mm" in b.text and "Boden auf 1,6 mm" in b.text


def test_voller_bin_nur_wo_eine_tasche_bis_zum_boden_reicht():
    """2f im vollen Bin: ohne Vertiefung über den Löchern kein Befund; erst eine Form bis zum Boden über einem Loch."""
    e = em.Einsatz(breite=2, tiefe=2, hoehe=4, loecher=gm.Loecher(schrauben=True))
    assert _loch_befunde(e) == []
    e.formen.append(em.Form(em.FORM_RECHTECK, 0.0, 0.0, 70.0, 70.0, tiefe_mm=10.0))
    assert _loch_befunde(e) == []                                         # Boden der Form weit über dem Loch
    e.formen[0].tiefe_mm = 50.0                                           # bis zum Boden (begrenzt)
    [b] = _loch_befunde(e)
    assert "0,75 mm" in b.text
    # eine kleine tiefe Form zwischen den Löchern trifft keines
    e.formen[0].breite_mm = e.formen[0].laenge_mm = 6.0
    assert _loch_befunde(e) == []



def _empfohlen(b) -> float:
    import re
    return float(re.search(r"Boden auf (\d+,\d) mm", b.text).group(1).replace(",", "."))


def _voll_mit_form(boden, einlage=False):
    e = em.Einsatz(breite=2, tiefe=2, hoehe=3, loecher=gm.Loecher(schrauben=True))
    e.boden_mm = boden
    e.formen.append(em.Form(em.FORM_RECHTECK, 0.0, 0.0, 70.0, 70.0, tiefe_mm=14.5))
    if einlage:
        e.bodenart, e.farbschicht_mm = em.BODEN_EINLAGE, 0.6
    return e


def _voll_mit_mulde(boden):
    e = em.Einsatz(breite=2, tiefe=2, hoehe=3, loecher=gm.Loecher(schrauben=True))
    e.boden_mm = boden
    x0, y0 = fe.loch_kreise(e)[0][:2]
    em.mulde_anlegen(e, {}, (x0 - 10.0, y0), (x0 + 10.0, y0), breite_mm=16.0, tiefe_mm=30.0)
    return e


EMPFEHLUNG = {"voll_form": lambda b: _voll_mit_form(b), "voll_form_einlage": lambda b: _voll_mit_form(b, True),
              "voll_mulde": _voll_mit_mulde,
              "fach": lambda b: _bin(boden=b, loecher=gm.Loecher(schrauben=True)),
              "fach_einlage": lambda b: _bin(boden=b, bodenart=em.BODEN_EINLAGE, loecher=gm.Loecher(schrauben=True)),
              "fach_magnet": lambda b: _bin(boden=b, loecher=gm.Loecher(magnete=True, magnet_tiefe_mm=5.5))}


@pytest.mark.parametrize("name", list(EMPFEHLUNG))
@pytest.mark.parametrize("boden", [0.8, 1.4])
def test_empfohlener_boden_beseitigt_den_befund(name, boden):
    """Fable 30.11.2026: Der empfohlene Boden ist direkt gerechnet; gesetzt, ist der Befund weg (vorher 1,1, 1,4 …)."""
    e = EMPFEHLUNG[name](boden)
    [b] = _loch_befunde(e)
    e = EMPFEHLUNG[name](_empfohlen(b))
    assert _loch_befunde(e) == []


def test_label_tasche_auf_dem_scoop_nennt_den_scoop():
    e = _bin()
    c = fe.flaechen(e)[2]
    fc.scoop_setzen(e.faecher, c.id, "hinten", 10.0)
    (s,) = fc.scoops_wirksam(e)
    e.label_separat = True
    em.text_anlegen(e, {}, (_mitte(c)[0], 0.0), "HH")
    (x,) = em.beschriftungen_aufloesen(e, [])
    oben = x.umriss()[:, 1].max()
    e.beschriftungen[0].y_mm = s.flaeche.y0 - oben - em.LABEL_RAND_MM / 2   # Text frei, sein Label-Rand reicht drauf
    (x,) = em.beschriftungen_aufloesen(e, [])
    assert x.ebene_mm is not None
    befunde = [b for b in em.pruefen(e, {}, UNBEGRENZT) if b.beschriftung_id == x.id]
    assert [b.art for b in befunde] == ["label"] and "Scoop" in befunde[0].text
    assert em.label_taschen(e, [x], em.schale(e, [])) == []


# Designer

from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from werkzeugkontur import pipeline  # noqa: E402
from werkzeugkontur.bibliothek import Bibliothek  # noqa: E402
from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def ansicht(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    bib = Bibliothek.oeffnen(tmp_path / "Ablage" / "Bibliothek")
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    f.resize(1600, 1000)
    f.show()
    f.bereich_setzen(BEREICH_EINSATZ)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    a.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 4, "faecher_x": 3, "faecher_y": 1}, fragen=False)
    assert a.einsatz.faecher is not None
    app.processEvents()
    yield a
    f.close()


def _maus(v, art, punkt, knopf=Qt.LeftButton, gedrueckt=Qt.LeftButton, tasten=Qt.NoModifier):
    QApplication.sendEvent(v.viewport(), QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)),
                                                     knopf, gedrueckt, tasten))


def _vp(v, x, y) -> QPointF:
    return QPointF(v.mapFromScene(QPointF(x, -y)))


def _klick(v, p, tasten=Qt.NoModifier):
    _maus(v, QEvent.MouseButtonPress, p, tasten=tasten)
    _maus(v, QEvent.MouseButtonRelease, p, gedrueckt=Qt.NoButton, tasten=tasten)


def _scoop_hinten(a) -> tuple[fe.FachFlaeche, object]:
    c = fe.flaechen(a.einsatz)[2]
    a.scoop_setzen("hinten", 10.0, fach=c.id)
    (s,) = fc.scoops_wirksam(a.einsatz)
    return c, s


def test_gui_text_und_code_auf_dem_scoop_rot_gestrichelt(ansicht):
    a = ansicht
    c, s = _scoop_hinten(a)
    cx = _mitte(c)[0]
    em.text_anlegen(a.einsatz, {}, (cx - 10.0, s.flaeche.y1 - 4.0), "AB")
    em.code_anlegen(a.einsatz, {}, (cx + 12.0, s.flaeche.y0 + 2.0), kante_mm=8.0)
    em.text_anlegen(a.einsatz, {}, _mitte(c), "OK")
    a._anzeigen()
    text, code, ok = (a.text_items[b.id] for b in a.einsatz.beschriftungen)
    assert text.rot and text.entfaellt
    assert code.rot and code.entfaellt
    assert not ok.rot and not ok.entfaellt
    assert len([b for b in a.befunde if b.art == "scoop"]) == 2


def test_gui_form_ohne_platz_rot_nicht_gelb(ansicht):
    """2e: Form ohne Platz im Fachboden wird nicht gebaut: rot gestrichelt wie die anderen nicht gebauten."""
    a = ansicht
    a.einsatz.boden_mm = 0.8
    a._anzeigen()
    fid = a.form_anlegen(em.FORM_KREIS, _mitte(fe.flaechen(a.einsatz)[0]), 10.0)
    a.form_setzen(fid, "tiefe_mm", 1.0)
    assert not _aufgeloest(a.einsatz, fid).gebaut
    item = a.form_items[fid]
    assert item.rot and item.entfaellt and fid in a.rote_formen() and fid not in a.gelbe_formen()
    assert any(b.form_id == fid and "kein Platz" in b.text for b in a.befunde)


def test_gui_live_ziehen_auf_den_scoop(ansicht):
    """2a: Beim Ziehen einer Form auf die Rampe wird sie sofort rot gestrichelt und die Statuszeile nennt den Grund,
    zurück ins Fach wieder normal; nach dem Loslassen gilt die volle Prüfung."""
    a = ansicht
    v = a.draufsicht
    c, s = _scoop_hinten(a)
    cx, cy = _mitte(c)
    fid = a.form_anlegen(em.FORM_KREIS, (cx, cy - 10.0), 6.0)
    a.form_waehlen(fid)
    QApplication.processEvents()
    start = _vp(v, cx, cy - 10.0)
    ziel = _vp(v, cx, s.flaeche.y1 - 4.0)
    _maus(v, QEvent.MouseButtonPress, start, tasten=Qt.AltModifier)
    for i in range(1, 7):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * i / 6, Qt.NoButton, tasten=Qt.AltModifier)
    item = a.form_items[fid]
    assert item.rot and item.entfaellt                                    # live, vor dem Loslassen
    assert "Scoop" in a._live_text
    # zurück ins Fach: wieder normal
    _maus(v, QEvent.MouseMove, start, Qt.NoButton, tasten=Qt.AltModifier)
    assert not item.rot and not item.entfaellt and a._live_text == ""
    _maus(v, QEvent.MouseMove, ziel, Qt.NoButton, tasten=Qt.AltModifier)
    _maus(v, QEvent.MouseButtonRelease, ziel, gedrueckt=Qt.NoButton, tasten=Qt.AltModifier)
    QApplication.processEvents()
    f = _aufgeloest(a.einsatz, fid)
    assert f.fach_grund == fe.SCOOP and not f.gebaut
    neu = a.form_items[fid]
    assert neu.rot and neu.entfaellt and a._live_text == ""
    assert any(b.art == "scoop" and b.form_id == fid for b in a.befunde)


def test_gui_live_ziehen_text_an_den_rampenfuss(ansicht):
    """2a: Live-Lage und volle Prüfung stimmen am Rampenfuß überein (Text knapp davor bzw. knapp darauf)."""
    a = ansicht
    v = a.draufsicht
    c, s = _scoop_hinten(a)
    cx, cy = _mitte(c)
    em.text_anlegen(a.einsatz, {}, (cx, cy - 15.0), "HH")
    a._anzeigen()
    t = a.einsatz.beschriftungen[0]
    x = next(x for x in a.texte_liste if x.id == t.id)
    oben = x.umriss()[:, 1].max() - x.mitte[1]                     # halbe Höhe des Rahmens über der Mitte
    for spalt, rot in ((0.05, False), (-0.05, True)):
        a.text_waehlen(t.id)
        QApplication.processEvents()
        y_neu = s.flaeche.y0 - spalt - oben
        start = _vp(v, t.x_mm, t.y_mm)
        ziel_szene = QPointF(t.x_mm, -y_neu)
        item = a.text_items[t.id]
        _maus(v, QEvent.MouseButtonPress, start, tasten=Qt.AltModifier)
        _maus(v, QEvent.MouseMove, _vp(v, t.x_mm, (t.y_mm + y_neu) / 2), Qt.NoButton, tasten=Qt.AltModifier)
        # genau an die Stelle setzen (die Maus rastet in Pixeln): wie `_textgriff_bewegen`
        d = v._text_griff
        assert d is not None
        d["werte"] = (ziel_szene, d["drehung0"], d["hoehe0"])
        item.setzen(item.mapFromScene(ziel_szene), d["drehung0"], d["hoehe0"])
        v.element_live.emit(item)
        assert item.rot == rot, spalt
        _maus(v, QEvent.MouseButtonRelease, _vp(v, t.x_mm, y_neu), gedrueckt=Qt.NoButton, tasten=Qt.AltModifier)
        QApplication.processEvents()
        t = a.einsatz.beschriftungen[0]
        assert t.y_mm == pytest.approx(y_neu, abs=1e-6)
        x = next(x for x in a.texte_liste if x.id == t.id)
        assert (x.grund == "fach_scoop") == rot and a.text_items[t.id].rot == rot, spalt


def test_gui_live_text_auf_eine_form_bleibt_rot(ansicht):
    """Fable 30.11.2026: Ein Text vom Scoop auf eine gebaute Form gezogen ist live rot (seine Zeichen entfallen dort),
    nicht fälschlich normal; neben der Form normal."""
    a = ansicht
    v = a.draufsicht
    c, s = _scoop_hinten(a)
    cx, cy = _mitte(c)
    a.form_anlegen(em.FORM_RECHTECK, (cx, cy - 15.0), 16.0)
    em.text_anlegen(a.einsatz, {}, (cx, s.flaeche.y1 - 4.0), "HH")       # auf der Rampe: rot
    a._anzeigen()
    t = a.einsatz.beschriftungen[0]
    a.text_waehlen(t.id)
    QApplication.processEvents()
    item = a.text_items[t.id]
    assert item.rot and item.entfaellt
    _maus(v, QEvent.MouseButtonPress, _vp(v, t.x_mm, t.y_mm), tasten=Qt.AltModifier)
    for y, rot in ((cy - 15.0, True), (cy + 5.0, False)):
        _maus(v, QEvent.MouseMove, _vp(v, t.x_mm, y), Qt.NoButton, tasten=Qt.AltModifier)
        assert item.rot == rot and not item.entfaellt, y
    _maus(v, QEvent.MouseMove, _vp(v, t.x_mm, cy - 15.0), Qt.NoButton, tasten=Qt.AltModifier)
    _maus(v, QEvent.MouseButtonRelease, _vp(v, t.x_mm, cy - 15.0), gedrueckt=Qt.NoButton, tasten=Qt.AltModifier)
    QApplication.processEvents()
    assert a.text_items[t.id].rot                                         # volle Prüfung: auch rot
