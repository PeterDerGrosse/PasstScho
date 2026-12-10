# SPDX-License-Identifier: GPL-3.0-or-later
"""Nacharbeit Block 146 (10.12.): Werkzeughöhe im Querschnitt. Linie auf Taschenboden plus Höhe im Katalog, Maß zur
Oberkante (Überstand, Senkmaß, bündig), keine Linie ohne Höhe oder ohne Boden. Nur offscreen.

Prüfbilder: mit der Umgebungsvariable PRUEFBILDER_146C (Ordner) schreibt `test_pruefbilder` die Bilder dorthin."""

import os
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import manifold3d as m3
import numpy as np
import pytest
from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication, QWidget

from werkzeugkontur import gridmass as gm
from werkzeugkontur import gui_vorschau3d as v3
from werkzeugkontur import querschnitt as qs
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.netz3d import Netz
from werkzeugkontur.netzkern import netz_aus_manifold as _netz_aus_manifold


def netz_aus_manifold(m) -> Netz:
    n = _netz_aus_manifold(m)
    return Netz(n.ecken.copy(), n.dreiecke.copy())


# Prüfkörper wie in test_querschnitt: Block 80 × 40 × 20, Tasche x −25 … 5, y −10 … 10, Boden z = 8
B, T, H = 80.0, 40.0, 20.0
TASCHE = np.array([[-25.0, -10.0], [5.0, -10.0], [5.0, 10.0], [-25.0, 10.0]])


def _koerper() -> m3.Manifold:
    block = m3.Manifold.cube((B, T, H), True).translate((0, 0, H / 2))
    return block - m3.Manifold.cube((30, 20, 13)).translate((-25, -10, 8))


@pytest.fixture(scope="module")
def netz() -> Netz:
    return netz_aus_manifold(_koerper())


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _fensterlage_vergessen():
    """Lage und Größe des 2D-Fensters gelten bis zum Programmende; andere Tests im selben Prozess erwarten den Start."""
    yield
    from werkzeugkontur import gui_querschnitt as gq
    gq._GEMERKT.update(lage=None, groesse=None)


def _tasche(hoehe: float, boden: float = 8.0, ringe=(TASCHE,), id_: str = "a") -> qs.WerkzeugTasche:
    return qs.WerkzeugTasche(id_, "Stab", tuple(ringe), boden, H, hoehe)


def _schnitt(netz, achse="x", lage=-10.0) -> qs.Querschnitt:
    return qs.schneiden(qs.koerper_aus_netz(netz), achse, lage)


# Rechnung

@pytest.mark.parametrize("hoehe, art, abstand", [(13.0, "ueberstand", 1.0), (11.5, "senkmass", -0.5),
                                                 (12.04, "buendig", 0.04), (11.96, "buendig", -0.04)])
def test_hoehe_und_abstand(netz, hoehe, art, abstand):
    m, = qs.werkzeug_marken(_schnitt(netz), [_tasche(hoehe)])
    assert m.boden_z == pytest.approx(8.0) and m.oben_z == pytest.approx(H)
    assert m.werkzeug_z == pytest.approx(8.0 + hoehe)
    assert m.art == art and m.abstand_mm == pytest.approx(abstand)
    assert len(m.abschnitte) == 1                                     # u = y, Breite der geschnittenen Tasche
    assert m.abschnitte[0] == pytest.approx((-10.0, 10.0))


def test_schnitt_quer_zu_y_und_daneben(netz):
    m, = qs.werkzeug_marken(_schnitt(netz, "y", 0.0), [_tasche(13.0)])
    assert (m.u0, m.u1) == pytest.approx((-25.0, 5.0))
    assert qs.werkzeug_marken(_schnitt(netz, "x", 20.0), [_tasche(13.0)]) == []   # Ebene trifft die Tasche nicht


def _auflage(koerper_m: m3.Manifold, tasche=None):
    t = tasche or _tasche(10.0)
    return qs.auflagen(qs.koerper_aus_netz(netz_aus_manifold(koerper_m)), [t])[t.id]


def test_auflage_hoechstes_material_der_ganzen_tasche():
    """Das Werkzeug liegt auf dem höchsten Material der ganzen Tasche: eine schmale tiefe Nut quer überbrückt es
    (Grundboden), ein Sockel hebt es, über die ganze Tasche wie nur in einem Teil (Sockeloberkante). Durchgeschnitten:
    keine Auflage."""
    nut = _koerper() - m3.Manifold.cube((4, 20, 5)).translate((-12, -10, 3))
    assert _auflage(nut) == pytest.approx(8.0)
    assert _auflage(_koerper() + m3.Manifold.cube((30, 20, 4)).translate((-25, -10, 8))) == pytest.approx(12.0)
    assert _auflage(_koerper() + m3.Manifold.cube((4, 6, 4)).translate((-12, -3, 8))) == pytest.approx(12.0)
    assert _auflage(_koerper()) == pytest.approx(8.0)
    durch = m3.Manifold.cube((B, T, H), True).translate((0, 0, H / 2)) - m3.Manifold.cube((30, 20, 30)).translate(
        (-25, -10, -5))
    assert _auflage(durch) is None


def test_auflage_gleich_in_jeder_lage_auch_in_nut_und_spielfuge():
    """Im Rechenprozess einmal je Netz: der Schnitt durch die Nut oder durch die Spielfuge einer Einlage (zweite Farbe,
    Oberseite bündig mit dem Boden) zeigt dieselbe Linie wie daneben."""
    from werkzeugkontur.netz3d import netz_vereinigen
    nut = netz_aus_manifold(_koerper() - m3.Manifold.cube((4, 20, 5)).translate((-12, -10, 3)))
    t = _tasche(11.0)
    qs.netz_merken("nut", nut, [t])
    for lage in (-10.0, -20.0):                                                   # in der Nut und daneben
        m, = qs.werkzeug_marken(qs.schnitt_im_prozess("nut", None, "x", lage), [t])
        assert m.boden_z == pytest.approx(8.0) and m.art == "senkmass" and m.abstand_mm == pytest.approx(-1.0)
    grund = _koerper() - m3.Manifold.cube((20.6, 12.6, 1.6)).translate((-20.3, -6.3, 6.4))
    einlage = netz_aus_manifold(m3.Manifold.cube((20, 12, 1.6)).translate((-20, -6, 6.4)))
    beide = netz_vereinigen(netz_aus_manifold(grund), einlage)
    qs.netz_merken("einlage", beide, [t])
    for lage in (-20.15, -10.0):                                                  # in der Fuge und über der Einlage
        q = qs.schnitt_im_prozess("einlage", None, "x", lage)
        m, = qs.werkzeug_marken(q, [t])
        assert m.boden_z == pytest.approx(8.0, abs=1e-4)
    # ohne Auflage im Schnitt (Netz nicht gemerkt): Boden der Angabe; darunter kein Material: keine Linie
    durch = netz_aus_manifold(m3.Manifold.cube((B, T, H), True).translate((0, 0, H / 2))
                              - m3.Manifold.cube((30, 20, 30)).translate((-25, -10, -5)))
    assert qs.werkzeug_marken(_schnitt(durch), [_tasche(10.0, boden=-5.0)]) == []
    qs.netz_merken("durch", durch, [t])
    assert qs.werkzeug_marken(qs.schnitt_im_prozess("durch", None, "x", -10.0), [t]) == []


def test_echter_rechenprozess_liefert_angaben(app):
    """`_vorschau_rechnen` im Rechenprozess: die Angaben kommen über die Prozessgrenze mit dem Netz zurück."""
    e, bib = _pruef_einsatz((11.0,))
    v = v3._vorschau_rechnen(e, bib)
    try:
        t, = v.werkzeug_taschen
        assert t.name == "Schraubendreher" and t.hoehe_mm == pytest.approx(12.0)
        assert t.oben_z == pytest.approx(v.schale.oberkante_mm) and t.boden_z == pytest.approx(t.oben_z - 11.0)
        q = v3._querschnitt_rechnen(v.schnitt_schluessel, v.netz, "x", 0.0)
        m, = qs.werkzeug_marken(q, v.werkzeug_taschen)
        assert m.art == "ueberstand" and m.abstand_mm == pytest.approx(1.0)
    finally:
        v3.rechenprozess_beenden()


def test_im_modell_ohne_hoehe_keine_angabe():
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment
    p = [(0, 0), (60, 0), (60, 20), (0, 20)]
    stab = Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])
    bib = {"a": Eintrag("A", stab, hoehe_mm=10.0, kennung="a"), "b": Eintrag("B", stab, kennung="b")}
    e = Einsatz(breite=3, tiefe=2, werkzeuge=[Platzierung("a", y_mm=-20.0, tiefe_mm=12.0),
                                              Platzierung("b", y_mm=20.0, tiefe_mm=12.0)])
    taschen = qs.werkzeug_taschen(e, bib)
    assert [t.name for t in taschen] == ["A"] and taschen[0].hoehe_mm == pytest.approx(10.0)
    t = taschen[0]
    assert t.oben_z == pytest.approx(21.0) and t.boden_z == pytest.approx(9.0)    # 3 Einheiten, 12 mm tief
    x = np.vstack(t.ringe)
    assert x[:, 1].min() == pytest.approx(-30.0 - e.offset_mm, abs=0.05)          # Umriss mit Offset, im Bin


def test_im_echten_netz_gridfinity_und_flach():
    """Netzkern wie in der Vorschau: Boden der Angabe und im Schnitt gleich (Gridfinity, flach); eine zu tiefe Tasche
    bei fester Höhe schneidet durch und bekommt keine Linie."""
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment
    from werkzeugkontur.netzkern import vorschau_netz_manifold
    p = [(0, 0), (60, 0), (60, 20), (0, 20)]
    stab = Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])
    bib = {"a": Eintrag("A", stab, hoehe_mm=10.0, kennung="a")}
    faelle = [({}, 12.0, "senkmass", -2.0), ({}, 9.0, "ueberstand", 1.0), ({"bauart": gm.BAUART_FLACH}, 10.0,
              "buendig", 0.0), ({"hoehe": 2}, 30.0, None, None)]
    for extra, tiefe, art, abstand in faelle:
        e = Einsatz(breite=2, tiefe=1, werkzeuge=[Platzierung("a", tiefe_mm=tiefe)])
        for k, w in extra.items():
            setattr(e, k, w)
        netz = vorschau_netz_manifold(e, bib).netz
        marken = qs.werkzeug_marken(_schnitt(netz, "y", 0.0), qs.werkzeug_taschen(e, bib))
        if art is None:
            assert marken == [], extra
            continue
        m, = marken
        assert m.art == art and m.abstand_mm == pytest.approx(abstand, abs=1e-3), extra
        assert m.boden_z == pytest.approx(m.oben_z - tiefe)


def test_schild_ausweichen(app):
    belegt = []
    a = QRectF(10, 50, 80, 16)
    erstes = _gq().schild_ausweichen(QRectF(a), belegt)
    zweites = _gq().schild_ausweichen(QRectF(a), belegt)
    assert erstes == a and not zweites.intersects(erstes) and zweites.bottom() < erstes.top()
    # oben kein Platz: nach unten
    grenze = QRectF(0, 0, 200, 200)
    belegt = [QRectF(0, 0, 200, 20)]
    k = _gq().schild_ausweichen(QRectF(150, 4, 80, 16), belegt, grenze)
    assert k.top() >= 20 and k.right() <= 200


def _gq():
    from werkzeugkontur import gui_querschnitt as gq
    return gq


# Oberfläche (offscreen)

def _ergebnis(netz, taschen):
    def rechnen(_einsatz, _eintraege):
        return SimpleNamespace(netz=netz, schale=gm.Schale(2, 1, 3, False), warnungen=[], werkzeug_taschen=taschen)
    return rechnen


def _direkt(_schluessel, netz, achse, lage):
    return qs.schneiden(qs.koerper_aus_netz(netz), achse, lage)


def _feld(app, netz, taschen):
    fenster = QWidget()
    fenster.resize(1200, 700)
    f = v3.VorschauFeld(_ergebnis(netz, taschen), fenster, schnitt_rechnen=_direkt)
    f.setGeometry(700, 0, 500, 700)
    f.steuerung.verzoegerung_ms = 0
    fenster.show()
    f.anstossen(Einsatz(breite=2), {})
    assert f.steuerung.warten(10) and f.ansicht.netz is not None
    return fenster, f


def test_fenster_zeigt_linie_und_mass(app, netz):
    fenster, f = _feld(app, netz, [_tasche(13.0)])
    try:
        f.knopf_querschnitt.click()
        f.leiste.feld.setValue(30.0)                                  # x = −10: durch die Tasche
        assert f.schnitt_steuerung.warten(10)
        bild = f.fenster.bild
        m, = bild.marken
        assert m.art == "ueberstand"
        bild.einpassen()
        # Werkzeugoberkante (21 mm) liegt im Bild, samt Schild darüber
        assert bild.nach_bild(0, m.werkzeug_z - bild.null_v).y() > 16
        bild.grab()
        texte = [t for t, _r in bild.schilder]
        assert sorted(texte) == ["Werkzeug 13,0 mm", "Überstand 1,0 mm"]
        rechtecke = [r for _t, r in bild.schilder]
        assert not rechtecke[0].intersects(rechtecke[1])
        # Schild der Höhe fest links über seiner Linie am Taschenanfang
        hoehe = dict(bild.schilder)["Werkzeug 13,0 mm"]
        anfang = bild.nach_bild(m.u0 - bild.null_u, m.werkzeug_z - bild.null_v)
        assert hoehe.left() == pytest.approx(anfang.x() + 2) and hoehe.bottom() == pytest.approx(anfang.y() - 3)
        # zoomen: Schrift wächst mit, bleibt aber zwischen 10 und 13 px
        klein = bild.schrift_marken().pixelSize()
        bild.px_mm = 40.0
        assert 10 <= klein <= bild.schrift_marken().pixelSize() <= 13
    finally:
        f.beenden()
        fenster.close()


def test_fenster_mehrere_taschen_schilder_ueberdecken_sich_nicht(app, netz):
    """Zwei Werkzeuge in derselben Tasche (gleiche Lage der Schilder) und eins ohne Treffer: zwei Marken, vier
    Schilder ohne Überdeckung; „bündig“ ohne Maßlinie."""
    taschen = [_tasche(11.5, id_="a"), _tasche(12.0, id_="b"),
               _tasche(13.0, ringe=(TASCHE + [60.0, 0.0],), id_="c")]
    fenster, f = _feld(app, netz, taschen)
    try:
        f.knopf_querschnitt.click()
        f.leiste.feld.setValue(30.0)
        assert f.schnitt_steuerung.warten(10)
        bild = f.fenster.bild
        assert [m.id for m in bild.marken] == ["a", "b"]
        bild.grab()
        texte = sorted(t for t, _r in bild.schilder)
        assert texte == sorted(["Werkzeug 11,5 mm", "Senkmaß 0,5 mm", "Werkzeug 12,0 mm", "bündig"])
        r = [r for _t, r in bild.schilder]
        assert not any(r[i].intersects(r[j]) for i in range(len(r)) for j in range(i + 1, len(r)))
    finally:
        f.beenden()
        fenster.close()


def test_schilder_nur_fuer_sichtbares(app, netz):
    """Zoom 40 px/mm: Tasche aus dem Bild geschoben, dann keine Schilder; Linie im Bild, Maßlinie draußen, dann nur das
    Schild der Höhe, ganz im Bild (nichts klebt am Rand)."""
    from PySide6.QtCore import QPointF
    fenster, f = _feld(app, netz, [_tasche(13.0)])
    try:
        f.knopf_querschnitt.click()
        f.leiste.feld.setValue(30.0)
        assert f.schnitt_steuerung.warten(10)
        bild = f.fenster.bild
        m, = bild.marken
        bild.px_mm = 40.0
        bild.mitte = QPointF(-30.0, m.werkzeug_z - bild.null_v)                    # Tasche weit rechts außerhalb
        bild.grab()
        assert bild.schilder == []
        bild.mitte = QPointF(m.u0 - bild.null_u, m.werkzeug_z - bild.null_v)       # Taschenanfang in der Mitte
        bild.grab()
        assert [t for t, _r in bild.schilder] == ["Werkzeug 13,0 mm"]
        r = bild.schilder[0][1]
        assert QRectF(bild.rect()).contains(r) and r.left() == pytest.approx(bild.width() / 2 + 2)
        # Linie knapp unter dem Oberrand: Schild darunter, im Bild
        bild.mitte = QPointF(m.u0 - bild.null_u, m.werkzeug_z - bild.null_v - (bild.height() / 2 - 5) / bild.px_mm)
        bild.grab()
        r = dict(bild.schilder)["Werkzeug 13,0 mm"]
        assert QRectF(bild.rect()).contains(r) and r.top() >= 5
        # nur 10 px Linie am linken Rand sichtbar: kein Schild der Höhe
        bild.mitte = QPointF(m.u1 - bild.null_u + (bild.width() / 2 - 10) / bild.px_mm, m.werkzeug_z - bild.null_v)
        bild.grab()
        assert "Werkzeug 13,0 mm" not in dict(bild.schilder)
        assert all(QRectF(bild.rect()).contains(r) for _t, r in bild.schilder)
    finally:
        f.beenden()
        fenster.close()


def test_fenster_ohne_angaben_keine_linie(app, netz):
    fenster, f = _feld(app, netz, [])
    try:
        f.knopf_querschnitt.click()
        f.leiste.feld.setValue(30.0)
        assert f.schnitt_steuerung.warten(10)
        bild = f.fenster.bild
        bild.grab()
        assert bild.marken == [] and bild.schilder == []
    finally:
        f.beenden()
        fenster.close()


# Prüfbilder (nur mit PRUEFBILDER_146C)

def _pruef_einsatz(tiefen):
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment
    p = [(0, 0), (70, 0), (70, 18), (0, 18)]
    stab = Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])
    bib = {"a": Eintrag("Schraubendreher", stab, hoehe_mm=12.0, kennung="a"),
           "b": Eintrag("Bit-Halter", stab, hoehe_mm=12.0, kennung="b")}
    lagen = [-22.0, 22.0] if len(tiefen) == 2 else [0.0]
    werkzeuge = [Platzierung(k, x_mm=0.0, y_mm=y, drehung_grad=0.0, tiefe_mm=t)
                 for (k, t), y in zip(zip("ab", tiefen), lagen)]
    return Einsatz(breite=2, tiefe=2, werkzeuge=werkzeuge), bib


@pytest.mark.skipif(not os.environ.get("PRUEFBILDER_146C"), reason="nur zum Erzeugen der Prüfbilder")
def test_pruefbilder(app):
    from werkzeugkontur import stil
    from werkzeugkontur.gui_querschnitt import QuerschnittFenster
    from werkzeugkontur.netzkern import vorschau_netz_manifold
    ziel = Path(os.environ["PRUEFBILDER_146C"])
    ziel.mkdir(parents=True, exist_ok=True)
    faelle = [("ueberstand_dunkel", "dunkel", (11.0,)), ("senkmass_hell", "hell", (12.5,)),
              ("zwei_taschen_dunkel", "dunkel", (11.0, 12.5)), ("zwei_taschen_hell", "hell", (12.0, 12.5))]
    try:
        for name, modus, tiefen in faelle:
            stil.modus_setzen(modus)
            e, bib = _pruef_einsatz(tiefen)
            netz = vorschau_netz_manifold(e, bib).netz
            q = _schnitt(netz, "x", 0.0)
            taschen = qs.werkzeug_taschen(e, bib)
            q.auflagen = qs.auflagen(qs.koerper_aus_netz(netz), taschen)
            marken = qs.werkzeug_marken(q, taschen)
            eltern = QWidget()
            eltern.setStyleSheet(stil.stylesheet())
            eltern.resize(900, 600)
            fenster = QuerschnittFenster(eltern)
            fenster.resize(560, 380)
            lo = netz.rahmen()[0]
            fenster.titel_setzen("x", -float(lo[0]))
            eltern.show()
            fenster.zeigen()
            fenster.bild.setzen(q, float(lo[1]), float(lo[2]), neu_einpassen=True, marken=marken)
            app.processEvents()
            fenster.bild.einpassen()
            fenster.grab().save(str(ziel / f"querschnitt_werkzeughoehe_{name}.png"))
            eltern.close()
    finally:
        stil.modus_setzen("dunkel")
