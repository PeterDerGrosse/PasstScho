# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 128 (S96): Raster und Ausrichten in der Draufsicht des Einsatzes, mit echten Mausereignissen.

conftest schaltet die Rastung für alle Tests aus; diese Tests schalten sie über die Leiste bzw. `rastung_setzen` an."""

import json

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import gui_kontextmenue as km
from werkzeugkontur import rastung as ra
from werkzeugkontur.bibliothek import Bibliothek, Eintrag
from werkzeugkontur.geometrie import Kontur, Segment

NUR_RASTER = ra.Einstellungen(raster=True, groesse="5", fluchten=False, mittellinien=False, abstaende=False)
NUR_FLUCHT = ra.Einstellungen(raster=False, fluchten=True, mittellinien=False, abstaende=False)
NUR_MITTE = ra.Einstellungen(raster=False, fluchten=False, mittellinien=True, abstaende=False)
NUR_ABSTAND = ra.Einstellungen(raster=False, fluchten=False, mittellinien=False, abstaende=True)


def _rechteck(b: float, h: float) -> Kontur:
    p = [(0.0, 0.0), (b, 0.0), (b, h), (0.0, h)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _fenster(tmp_path, einstellungen=None):
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    bib = Bibliothek.oeffnen(tmp_path / "Haupt" / "Bibliothek")
    if not bib.eintraege:
        bib.speichern(Eintrag("Stab", _rechteck(60, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
        bib.speichern(Eintrag("Klotz", _rechteck(24, 24), "Messzeug", hoehe_mm=10.0, kennung="klotz"))
    f = Hauptfenster(einstellungsdatei=einstellungen or tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    f.resize(1440, 900)
    f.show()
    a.schalter_groesse.setChecked(False)            # Größenautomatik rückt sonst nach dem Loslassen alles
    a.feld_breite.setValue(5)
    a.feld_tiefe.setValue(4)
    QApplication.processEvents()
    return f


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = _fenster(tmp_path)
    yield f
    f.close()


@pytest.fixture
def ansicht(fenster):
    return fenster.einsatz_ansicht


def _maus(v, art, punkt, gedrueckt=Qt.LeftButton, taste=Qt.LeftButton, mod=Qt.NoModifier):
    QApplication.sendEvent(v.viewport(), QMouseEvent(art, QPointF(punkt), v.viewport().mapToGlobal(QPointF(punkt)),
                                                     taste, gedrueckt, mod))


def _druecken(v, start, mod=Qt.NoModifier):
    _maus(v, QEvent.MouseButtonPress, start, mod=mod)


def _zug(v, start, ziel, schritte=6, mod=Qt.NoModifier):
    start, ziel = QPointF(start), QPointF(ziel)
    for i in range(1, schritte + 1):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * (i / schritte), mod=mod)


def _los(v, ziel, mod=Qt.NoModifier):
    _maus(v, QEvent.MouseButtonRelease, ziel, Qt.NoButton, mod=mod)


def _ziehen(v, start, ziel, schritte=6, mod=Qt.NoModifier):
    _druecken(v, start, mod)
    _zug(v, start, ziel, schritte, mod)
    _los(v, ziel, mod)


def _vp(v, x_mm, y_mm) -> QPointF:
    """Punkt des Bins (mm, y nach oben) im Viewport, ohne auf Pixel zu runden."""
    return v.viewportTransform().map(QPointF(x_mm, -y_mm))


def _fang(v) -> float:
    return ra.FANG_PX / v._px_je_mm()


def _huelle(a, id):
    return next(t for t in a.taschen_liste if t.platzierung.id == id).rahmen()


def _mitte(r):
    return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


# Werkzeuge ziehen

def test_werkzeug_rastet_am_raster_und_alt_haelt_frei(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    pid = a.hinzufuegen("stab")
    v = a.draufsicht
    f = _fang(v)
    m0 = _mitte(_huelle(a, pid))
    assert m0 == pytest.approx((0.0, 0.0), abs=1e-6)
    ziel = (10 + 0.4 * f, 5 - 0.4 * f)                         # knapp neben dem Rasterpunkt (10; 5)
    _ziehen(v, _vp(v, 0, 0), _vp(v, *ziel))
    assert _mitte(_huelle(a, pid)) == pytest.approx((10.0, 5.0), abs=1e-3)
    assert v.rast_anzeige is None                               # die Anzeige gilt nur beim Ziehen
    # mit Alt frei: landet, wo die Maus es hinzieht
    _ziehen(v, _vp(v, 10, 5), _vp(v, 10 + ziel[0], 5 + ziel[1]), mod=Qt.AltModifier)
    x, y = _mitte(_huelle(a, pid))
    assert x == pytest.approx(10 + ziel[0], abs=0.6 / v._px_je_mm() + 1e-3)
    assert abs(x - 20) > 0.1 and abs(y - 10) > 0.1


def test_raster_springt_auch_weit_weg_und_alt_haelt_frei(ansicht, app):
    """Mit Raster an springt die Mitte immer auf den nächsten Rasterpunkt, auch weit außerhalb des Fangs
    (Peter, 28.11.2026); nur Alt hält frei."""
    a = ansicht
    a.rastung_setzen(ra.Einstellungen(raster=True, groesse="42/2", fluchten=False, mittellinien=False,
                                      abstaende=False))
    pid = a.hinzufuegen("stab")
    v = a.draufsicht
    assert 21 > 2 * _fang(v) + 2                                # 21 mm Raster ist bei dieser Vergrößerung weit
    _ziehen(v, _vp(v, 0, 0), _vp(v, 12.0, 0))                    # näher an 21 als an 0
    assert _mitte(_huelle(a, pid))[0] == pytest.approx(21.0, abs=1e-3)
    _ziehen(v, _vp(v, 21, 0), _vp(v, 31.5, 0), mod=Qt.AltModifier)
    assert _mitte(_huelle(a, pid))[0] == pytest.approx(31.5, abs=0.6 / v._px_je_mm() + 1e-3)


def test_viele_schritte_enden_wie_einer(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    pid = a.hinzufuegen("stab")
    v = a.draufsicht
    f = _fang(v)
    _ziehen(v, _vp(v, 0, 0), _vp(v, 15 + 0.3 * f, -5 - 0.3 * f), schritte=1)
    eins = _mitte(_huelle(a, pid))
    a.rueckgaengig()
    _ziehen(v, _vp(v, 0, 0), _vp(v, 15 + 0.3 * f, -5 - 0.3 * f), schritte=25)
    assert _mitte(_huelle(a, pid)) == pytest.approx(eins, abs=1e-6)
    assert eins == pytest.approx((15.0, -5.0), abs=1e-3)


def test_flucht_linie_beim_ziehen_und_weg_nach_dem_loslassen(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_FLUCHT)
    stab = a.hinzufuegen("stab", 0.0, 30.0)
    klotz = a.hinzufuegen("klotz", 30.0, -25.0)
    v = a.draufsicht
    f = _fang(v)
    links_stab = _huelle(a, stab)[0]
    k = _huelle(a, klotz)
    start = _vp(v, *_mitte(k))
    versatz = links_stab - k[0] + 0.4 * f                       # linke Kante knapp neben der des Stabs
    _druecken(v, start)
    _zug(v, start, _vp(v, _mitte(k)[0] + versatz, _mitte(k)[1]))
    anzeige = v.rast_anzeige
    assert anzeige is not None and anzeige.isVisible()
    t = next(t for t in anzeige.treffer if t.achse == "x")
    assert t.art == ra.FLUCHT and {art for _p, art in t.marken} == {ra.MARKE_KANTE}
    assert t.linie[0][0] == pytest.approx(links_stab) and t.linie[1][0] == pytest.approx(links_stab)
    _los(v, _vp(v, _mitte(k)[0] + versatz, _mitte(k)[1]))
    assert v.rast_anzeige is None
    assert _huelle(a, klotz)[0] == pytest.approx(links_stab, abs=1e-3)


def test_mittellinie_des_bins(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_MITTE)
    pid = a.hinzufuegen("klotz", -30.0, 20.0)
    v = a.draufsicht
    f = _fang(v)
    m = _mitte(_huelle(a, pid))
    _ziehen(v, _vp(v, *m), _vp(v, 0.5 * f, m[1] - 3))
    assert _mitte(_huelle(a, pid))[0] == pytest.approx(0.0, abs=1e-3)


def test_gleiche_abstaende_zeigen_masspfeile(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_ABSTAND)
    a.hinzufuegen("klotz", -50.0, 0.0)
    a.hinzufuegen("klotz", -15.0, 0.0)
    dritter = a.hinzufuegen("klotz", 40.0, 0.0)
    v = a.draufsicht
    f = _fang(v)
    k = _huelle(a, dritter)
    breite = k[2] - k[0]
    abstand = 35.0 - breite                                    # Abstand der ersten beiden
    soll = -15.0 + 35.0                                        # gleicher Abstand rechts: Mitte bei 20
    start = _vp(v, *_mitte(k))
    _druecken(v, start)
    _zug(v, start, _vp(v, soll + 0.4 * f, 0.0))
    anzeige = v.rast_anzeige
    assert anzeige is not None
    t = next(t for t in anzeige.treffer if t.art == ra.ABSTAND)
    assert t.wert == pytest.approx(abstand) and len(t.pfeile) == 2
    _los(v, _vp(v, soll + 0.4 * f, 0.0))
    assert _mitte(_huelle(a, dritter))[0] == pytest.approx(soll, abs=1e-3)


def test_gruppe_rastet_mit_gemeinsamem_huellrechteck(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_FLUCHT)
    stab = a.hinzufuegen("stab", -20.0, 30.0)
    k1 = a.hinzufuegen("klotz", 10.0, -20.0)
    k2 = a.hinzufuegen("klotz", 45.0, -20.0)
    v = a.draufsicht
    for id in (k1, k2):
        a.items[id].setSelected(True)
    app.processEvents()
    f = _fang(v)
    rechts_stab = _huelle(a, stab)[2]
    gruppe_rechts = _huelle(a, k2)[2]
    versatz = rechts_stab - gruppe_rechts + 0.4 * f
    start = _vp(v, *_mitte(_huelle(a, k1)))
    _druecken(v, start, Qt.ControlModifier)                    # Strg: die Auswahl bleibt
    ziel = start + QPointF(versatz * v._px_je_mm(), 0)
    _zug(v, start, ziel)
    _los(v, ziel)
    assert _huelle(a, k2)[2] == pytest.approx(rechts_stab, abs=1e-3)
    assert _huelle(a, k2)[0] - _huelle(a, k1)[0] == pytest.approx(35.0, abs=1e-3)      # Abstand bleibt


def test_rasten_beim_ablegen_aus_der_bibliothek(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    v = a.draufsicht
    f = _fang(v)
    pid = a.hinzufuegen("klotz", 20 + 0.3 * f, -10 + 0.3 * f, rasten=True)
    assert _mitte(_huelle(a, pid)) == pytest.approx((20.0, -10.0), abs=1e-3)
    v.ablage_frei = True                                        # Alt beim Ablegen
    pid = a.hinzufuegen("klotz", -40 + 0.3 * f, 20.0 + 0.3 * f, rasten=True)
    assert _mitte(_huelle(a, pid))[0] == pytest.approx(-40 + 0.3 * f, abs=1e-3)


# Formen, Texte, Griffmulden

def test_form_verschieben_rastet(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    id = a.form_anlegen(em.FORM_RECHTECK, (-40.0, 30.0), 12.0, 8.0)
    app.processEvents()
    v = a.draufsicht
    f = _fang(v)
    _ziehen(v, _vp(v, -40, 30), _vp(v, -30 + 0.4 * f, 20 - 0.4 * f))
    form = next(x for x in a.formen_liste if x.id == id)
    assert form.mitte == pytest.approx((-30.0, 20.0), abs=1e-3)
    assert v.rast_anzeige is None


def test_form_aufziehen_rastet_ecken_und_groesse_am_raster(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    v = a.draufsicht
    f = _fang(v)
    v.form_modus_setzen(em.FORM_RECHTECK)
    _ziehen(v, _vp(v, -50 + 0.3 * f, 30 - 0.3 * f), _vp(v, -30 - 0.3 * f, 15 + 0.3 * f))
    form = a.einsatz.formen[-1]
    assert (form.breite_mm, form.laenge_mm) == pytest.approx((20.0, 15.0), abs=1e-3)
    assert (form.x_mm, form.y_mm) == pytest.approx((-40.0, 22.5), abs=1e-3)
    # Größengriff: Kante auf der nächsten Rasterlinie
    a.form_waehlen(form.id)
    app.processEvents()
    p = v.form_griff_punkt("groesse")
    _ziehen(v, p, p + QPointF(4.2 * v._px_je_mm(), 0))        # rechte Kante −30 → −25,8 → −25
    form = next(x for x in a.einsatz.formen if x.id == form.id)
    assert form.breite_mm == pytest.approx(30.0, abs=1e-3)


def test_text_anlegen_rastet(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    v = a.draufsicht
    f = _fang(v)
    v.text_modus_setzen(True)
    p = _vp(v, 35 + 0.3 * f, -30 + 0.3 * f)
    _druecken(v, p)
    _los(v, p)
    t = a.einsatz.beschriftungen[-1]
    assert (t.x_mm, t.y_mm) == pytest.approx((35.0, -30.0), abs=1e-3)


def test_mulde_verschieben_rastet(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    id = a.mulde_anlegen((-40.0, -30.0), (-20.0, -30.0))
    app.processEvents()
    v = a.draufsicht
    f = _fang(v)
    _ziehen(v, _vp(v, -30, -30), _vp(v, -20 + 0.4 * f, -25 + 0.3 * f))
    m = next(m for m in a.einsatz.mulden if m.id == id)
    assert ((m.x1_mm + m.x2_mm) / 2, (m.y1_mm + m.y2_mm) / 2) == pytest.approx((-20.0, -25.0), abs=1e-3)


# Leiste und Einstellungen

def test_leiste_schaltet_und_wird_je_rechner_gespeichert(app, tmp_path, monkeypatch):
    from werkzeugkontur import pipeline
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    datei = tmp_path / "einstellungen.json"
    f = _fenster(tmp_path, datei)
    a = f.einsatz_ansicht
    v = a.draufsicht
    assert a.rastung.frei and v.rasterpunkte is None              # Vorgabe der Tests: alles aus
    a.knopf_rast_raster.click()
    assert v.rastung.raster and v.rasterpunkte is not None
    a.auswahl_rastergroesse.setCurrentIndex(a.auswahl_rastergroesse.findData("42/4"))
    assert v.rastung.schritt_mm == pytest.approx(10.5) and v.rasterpunkte.schritt == pytest.approx(10.5)
    a.knopf_rast_fluchten.click()
    gespeichert = json.loads(datei.read_text(encoding="utf-8"))["rastung"]
    assert gespeichert == {"raster": True, "groesse": "42/4", "fluchten": True, "mittellinien": False,
                           "abstaende": False}
    f.close()
    # neues Fenster: die Leiste steht wie zuvor
    f = _fenster(tmp_path, datei)
    a = f.einsatz_ansicht
    assert a.knopf_rast_raster.isChecked() and a.knopf_rast_fluchten.isChecked()
    assert not a.knopf_rast_mitte.isChecked() and a.auswahl_rastergroesse.currentData() == "42/4"
    assert a.draufsicht.rastung == ra.Einstellungen(True, "42/4", True, False, False)
    # alles aus: frei, keine Rasterpunkte
    a.knopf_rast_raster.click()
    a.knopf_rast_fluchten.click()
    assert a.draufsicht.rastung.frei and a.draufsicht.rasterpunkte is None
    f.close()


def test_rasterpunkte_ueberstehen_den_neuaufbau(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    a.hinzufuegen("stab")                                       # baut die Szene neu auf
    v = a.draufsicht
    punkte = v.rasterpunkte
    assert punkte is not None and punkte.shape().isEmpty()
    assert punkte.boundingRect().width() == pytest.approx(a.einsatz.aussen_mm[0], abs=0.6)
    # Klicks gehen durch die Punkte: Klick auf das Werkzeug wählt es
    a.waehlen(None)
    p = _vp(v, 0, 0)
    _druecken(v, p)
    _los(v, p)
    assert a.gewaehlt is not None


def test_bin_mit_faechern_leiste_frei(ansicht, app):
    """Block 136: Im Bin mit Fächern gibt es Formen, Texte und Codes, die Leiste ist frei (Raster sichtbar)."""
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    a.standardbin_neu({"x": 2, "y": 2}, fragen=False)
    assert a.einsatz.faecher is not None
    for w in (a.knopf_rast_raster, a.auswahl_rastergroesse, a.knopf_rast_fluchten, a.knopf_rast_mitte,
              a.knopf_rast_abstaende):
        assert w.isEnabled()
    assert a.draufsicht.rasterpunkte is not None
    a.neu(fragen=False)                                         # neuer Bin: „Größe automatisch“ an
    a.schalter_groesse.setChecked(False)
    assert a.knopf_rast_raster.isEnabled() and a.draufsicht.rasterpunkte is not None


# Nacharbeit nach der Prüfung (Peter, 28.11.2026)

def test_groesse_automatisch_sperrt_raster_und_mittellinien(ansicht, app):
    """Programmvorgabe: alles an, Automatik an. Raster, Größe und Mittellinien gesperrt (Grund im Tooltip), keine
    Rasterpunkte, keine Raster- oder Mittellinienrastung; Fluchten bleiben."""
    a = ansicht
    a.rastung_setzen(ra.Einstellungen())
    a.schalter_groesse.setChecked(True)
    app.processEvents()
    v = a.draufsicht
    for w in (a.knopf_rast_raster, a.auswahl_rastergroesse, a.knopf_rast_mitte):
        assert not w.isEnabled() and "Größe automatisch" in w.toolTip()
    assert a.knopf_rast_fluchten.isEnabled() and a.knopf_rast_abstaende.isEnabled()
    assert a.knopf_rast_raster.isChecked()                      # Zustand bleibt, wirkt nur nicht
    assert v.rasterpunkte is None
    assert not v.rast_wirksam.raster and not v.rast_wirksam.mittellinien and v.rast_wirksam.fluchten
    stab = a.hinzufuegen("stab", 0.0, 0.0)
    app.processEvents()
    h0 = _huelle(a, stab)
    # allein im Bin, 1,3 mm neben jedem 5-mm-Rasterpunkt: bleibt frei
    _ziehen(v, _vp(v, *_mitte(h0)), _vp(v, _mitte(h0)[0] + 1.3, _mitte(h0)[1] + 1.3))
    h = _huelle(a, stab)
    assert _mitte(h)[0] - _mitte(h0)[0] == pytest.approx(1.3, abs=0.6 / v._px_je_mm() + 1e-3)
    a.schalter_groesse.setChecked(False)
    app.processEvents()
    assert a.knopf_rast_raster.isEnabled() and v.rasterpunkte is not None


def test_automatik_an_fluchten_rasten_weiter(ansicht, app):
    a = ansicht
    a.rastung_setzen(ra.Einstellungen())
    a.schalter_groesse.setChecked(True)
    klotz = a.hinzufuegen("klotz", -30.0, 0.0)
    stab = a.hinzufuegen("stab", 30.0, 40.0)
    app.processEvents()
    v = a.draufsicht
    k, h = _huelle(a, klotz), _huelle(a, stab)
    dx = k[0] - h[0] + 0.3 * _fang(v)
    # nur waagrecht ziehen; die Automatik rückt nach dem Loslassen, die Flucht zum Klotz bleibt
    _druecken(v, _vp(v, *_mitte(h)))
    _zug(v, _vp(v, *_mitte(h)), _vp(v, _mitte(h)[0] + dx, _mitte(h)[1]))
    assert v.rast_anzeige is not None
    _los(v, _vp(v, _mitte(h)[0] + dx, _mitte(h)[1]))
    k, h = _huelle(a, klotz), _huelle(a, stab)
    assert h[0] == pytest.approx(k[0], abs=1e-3)


def test_zweite_zoomstufe_und_fang_hoechstens_halber_rasterschritt(ansicht, app):
    """Herausgezoomt ist der Fang (8 px) in mm groß; Fluchten fangen aber höchstens einen halben Rasterschritt
    weit (2,5 mm bei 5 mm), danach gewinnt das Raster."""
    a = ansicht
    a.rastung_setzen(ra.Einstellungen(raster=True, groesse="5", fluchten=True, mittellinien=False, abstaende=False))
    v = a.draufsicht
    v.scale(0.8, 0.8)
    app.processEvents()
    assert _fang(v) > 2.5 + 1.0                                  # Fang deutlich größer als ein halber Schritt
    klotz = a.hinzufuegen("klotz", -40.5, 30.0)                   # bündig links: Mitte des Stabs bei −22,5
    stab = a.hinzufuegen("stab", 20.0, -20.0)
    app.processEvents()
    k, h = _huelle(a, klotz), _huelle(a, stab)
    # 3,5 mm neben der Flucht: außerhalb von g/2, also Raster
    dx = k[0] - h[0] + 3.5
    _ziehen(v, _vp(v, *_mitte(h)), _vp(v, _mitte(h)[0] + dx, _mitte(h)[1]))
    assert _mitte(_huelle(a, stab))[0] == pytest.approx(-20.0, abs=1e-3)
    # 0,5 mm neben der Flucht (Raster 2 mm weg): Flucht vor Raster; wieder von weit her (unter 3 px gilt als Klick)
    a.rueckgaengig()
    h = _huelle(a, stab)
    dx = k[0] - h[0] + 0.5
    _ziehen(v, _vp(v, *_mitte(h)), _vp(v, _mitte(h)[0] + dx, _mitte(h)[1]))
    assert _huelle(a, stab)[0] == pytest.approx(k[0], abs=1e-3)


def test_flucht_vor_raster_beim_ziehen(ansicht, app):
    a = ansicht
    a.rastung_setzen(ra.Einstellungen(raster=True, groesse="5", fluchten=True, mittellinien=False, abstaende=False))
    v = a.draufsicht
    klotz = a.hinzufuegen("klotz", -41.2, 30.0)
    stab = a.hinzufuegen("stab", 10.0, -20.0)
    app.processEvents()
    k, h = _huelle(a, klotz), _huelle(a, stab)
    dx = k[0] - h[0] + 0.3 * _fang(v)
    _ziehen(v, _vp(v, *_mitte(h)), _vp(v, _mitte(h)[0] + dx, _mitte(h)[1]))
    h = _huelle(a, stab)
    assert h[0] == pytest.approx(k[0], abs=1e-3)                 # x an der Flucht
    assert _mitte(h)[1] / 5 == pytest.approx(round(_mitte(h)[1] / 5), abs=1e-3)   # y weiter am Raster


def test_raster_mit_ueberstand_bleibt_auf_der_mitte_des_bins(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    a.ueberstand_setzen({"links": 12.0})
    app.processEvents()
    v = a.draufsicht
    assert a.einsatz.ueberstand_tupel != (0.0, 0.0, 0.0, 0.0)
    assert v.bin_mitte == (0.0, 0.0)
    pid = a.hinzufuegen("klotz", 0.0, 0.0)
    app.processEvents()
    f = _fang(v)
    _ziehen(v, _vp(v, 0, 0), _vp(v, -60 + 0.3 * f, 10 - 0.3 * f))
    assert _mitte(_huelle(a, pid)) == pytest.approx((-60.0, 10.0), abs=1e-3)


def test_mittelgriff_von_text_und_code_rastet(ansicht, app):
    """Die Mitte des Hüllrechtecks rastet (bei Text liegt der Ankerpunkt je nach Schrift leicht daneben)."""
    from werkzeugkontur.gui_einsatz import TextItem
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    v = a.draufsicht
    s = v._px_je_mm()

    def mitte(id):
        return _mitte(v.huelle(next(i for i in v.szene.items() if isinstance(i, TextItem) and i.id == id)))
    tid = a.text_anlegen((-50.0, 30.0), "Abc")
    app.processEvents()
    m0 = mitte(tid)
    p = v.text_griff_punkt("mitte")
    _ziehen(v, p, p + QPointF((-40.0 - m0[0] + 1.1) * s, -(30.0 - m0[1] + 0.9) * s))
    assert mitte(tid) == pytest.approx((-40.0, 30.0), abs=1e-3)
    a.hinzufuegen("klotz", 40.0, 0.0)
    app.processEvents()
    cid = a.code_anlegen((40.0, 0.0))
    assert cid is not None
    app.processEvents()
    m0 = mitte(cid)
    ziel = (round(m0[0] / 5) * 5 + 5, round(m0[1] / 5) * 5)
    p = v.text_griff_punkt("mitte")
    _ziehen(v, p, p + QPointF((ziel[0] - m0[0] + 1.1) * s, -(ziel[1] - m0[1] - 0.9) * s))
    assert mitte(cid) == pytest.approx(ziel, abs=1e-3)


def test_rechteck_aufziehen_gemischte_achsen_bei_starkem_zoom(ansicht, app):
    """Nur die eingerastete Achse ist genau, die andere bleibt im Schritt 0,5 mm (stark gezoomt: der Fang ist
    kleiner als ein Schritt)."""
    a = ansicht
    a.rastung_setzen(NUR_FLUCHT)
    v = a.draufsicht
    klotz = a.hinzufuegen("klotz", 30.0, 20.0)
    app.processEvents()
    k = _huelle(a, klotz)
    v.scale(20.0, 20.0)
    v.centerOn(QPointF(k[0] - 5.0, -(k[1] - 3.0)))
    app.processEvents()
    f = _fang(v)
    assert f < 0.25
    v.form_modus_setzen(em.FORM_RECHTECK)
    start = (k[0] - 10.0, k[1] - 6.0)
    ende = (k[0] + 0.3 * f, k[1] - 0.9)                            # x an der Kante des Klotzes, y frei (5,1)
    _ziehen(v, _vp(v, *start), _vp(v, *ende))
    form = a.einsatz.formen[-1]
    assert form.x_mm + form.breite_mm / 2 == pytest.approx(k[0], abs=1e-3)
    assert form.laenge_mm * 2 == pytest.approx(round(form.laenge_mm * 2), abs=1e-6)   # Schritt 0,5 mm
    assert form.laenge_mm == pytest.approx(5.0, abs=0.01)


def test_groessengriff_nur_in_x_behaelt_die_laenge(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    id = a.form_anlegen(em.FORM_RECHTECK, (-40.0, 30.0), 12.0, 8.0)
    a.form_waehlen(id)
    app.processEvents()
    v = a.draufsicht
    p = v.form_griff_punkt("groesse")
    _ziehen(v, p, p + QPointF(3.0 * v._px_je_mm(), 0))
    form = next(x for x in a.einsatz.formen if x.id == id)
    assert form.laenge_mm == pytest.approx(8.0, abs=1e-6)
    assert form.breite_mm == pytest.approx(20.0, abs=1e-3)       # rechte Kante −34 → −31 → −30


def test_kreis_durchmesser_in_rasterschritten_umschalt_fein(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    v = a.draufsicht
    f = _fang(v)
    v.form_modus_setzen(em.FORM_KREIS)
    _ziehen(v, _vp(v, -40 + 0.3 * f, 20 + 0.3 * f), _vp(v, -40 + 8.3, 20))
    form = a.einsatz.formen[-1]
    assert (form.x_mm, form.y_mm) == pytest.approx((-40.0, 20.0), abs=1e-3)
    assert form.breite_mm == pytest.approx(15.0, abs=1e-3)       # 2 · 8,3 = 16,6 → 15 (Schritt 5)
    a.form_waehlen(form.id)
    app.processEvents()
    p = v.form_griff_punkt("groesse")
    _ziehen(v, p, p + QPointF(3.1 * v._px_je_mm(), 0))
    form = next(x for x in a.einsatz.formen if x.id == form.id)
    assert form.breite_mm == pytest.approx(20.0, abs=1e-3)       # 15 + 6,2 → 20 (Schritt 5)
    p = v.form_griff_punkt("groesse")
    _ziehen(v, p, p + QPointF(-1.6 * v._px_je_mm(), 0), mod=Qt.ShiftModifier)
    form = next(x for x in a.einsatz.formen if x.id == form.id)
    assert form.breite_mm == pytest.approx(17.0, abs=0.51)       # Umschalt: 20 − 3,2 → 17,0 (Schritt 0,5)
    assert form.breite_mm * 2 == pytest.approx(round(form.breite_mm * 2), abs=1e-6)


def test_mulde_ende_rastet_am_raster(ansicht, app):
    a = ansicht
    a.rastung_setzen(NUR_RASTER)
    v = a.draufsicht
    f = _fang(v)
    v.mulden_modus_setzen(True)
    _ziehen(v, _vp(v, -40 + 0.3 * f, -30), _vp(v, -15.6, -24.4))
    m = a.einsatz.mulden[-1]
    assert (m.x1_mm, m.y1_mm, m.x2_mm, m.y2_mm) == pytest.approx((-40.0, -30.0, -15.0, -25.0), abs=1e-3)
    assert v.rast_anzeige is None


# Ausrichten und Verteilen

AUS = "Ausrichten › "          # Untermenü „Ausrichten“ (flach in der Abfrage)


def _menue(a, ids, wahl=None):
    texte = []

    def abfrage(eintraege):
        texte.append(eintraege)
        return None if wahl is None else AUS + wahl
    a.menue_abfrage = abfrage
    for id in ids:
        a.items[id].setSelected(True)
    QApplication.processEvents()
    v = a.draufsicht
    a.draufsicht_menue(_vp(v, *_mitte(_huelle(a, ids[0]))))
    return texte[-1]


def test_ausrichten_im_menue_mit_einem_rueckgaengig(ansicht, app):
    a = ansicht
    ids = [a.hinzufuegen("klotz", -50.0, 20.0), a.hinzufuegen("stab", 0.0, -10.0), a.hinzufuegen("klotz", 50.0, 5.0)]
    texte = _menue(a, ids)
    for eintrag in ("Links bündig", "Rechts bündig", "Oben bündig", "Unten bündig", "Mitten auf gleiche Höhe",
                    "Mitten übereinander", "Waagrecht gleichmäßig verteilen", "Senkrecht gleichmäßig verteilen"):
        assert AUS + eintrag in texte
    vorher = {i: _huelle(a, i) for i in ids}
    _menue(a, ids, "Oben bündig")
    oben = [_huelle(a, i)[3] for i in ids]
    assert oben == pytest.approx([max(r[3] for r in vorher.values())] * 3, abs=1e-3)   # oben = größtes y
    assert [_huelle(a, i)[0] for i in ids] == pytest.approx([vorher[i][0] for i in ids], abs=1e-3)
    schritt = a.rueckgaengig()
    assert schritt.name == "Ausrichten"
    assert [w for i in ids for w in _huelle(a, i)] == pytest.approx([w for i in ids for w in vorher[i]], abs=1e-3)
    # in der Draufsicht liegt „oben“ auch oben (Szene: y nach unten)
    _menue(a, ids, "Oben bündig")
    v = a.draufsicht
    oberkanten = {round(v.mapFromScene(a.items[i].tasche.boundingRect().topLeft()).y()) for i in ids}
    assert len(oberkanten) == 1
    _menue(a, ids, "Mitten übereinander")
    assert len({round(_mitte(_huelle(a, i))[0], 3) for i in ids}) == 1


def test_verteilen_ab_drei_und_ein_schritt(ansicht, app):
    a = ansicht
    ids = [a.hinzufuegen("klotz", -60.0, 0.0), a.hinzufuegen("klotz", -30.0, 0.0), a.hinzufuegen("klotz", 60.0, 0.0)]
    _menue(a, ids, "Waagrecht gleichmäßig verteilen")
    r = sorted((_huelle(a, i) for i in ids), key=lambda h: h[0])
    assert r[1][0] - r[0][2] == pytest.approx(r[2][0] - r[1][2], abs=1e-3)
    assert a.rueckgaengig().name == "Verteilen"
    # zwei gewählt: Verteilen steht gesperrt im Menü
    for i in ids:
        a.items[i].setSelected(False)
    _menue(a, ids[:2])
    eintraege = {e[0]: e[1] for e in km.letztes_menue if e}
    assert eintraege[AUS + "Waagrecht gleichmäßig verteilen"] is False and eintraege[AUS + "Links bündig"] is True


def test_gedrehtes_werkzeug_rastet_mit_seiner_huelle(ansicht, app):
    """Hüllrechteck des gedrehten Werkzeugs (Tasche mit Offset) beim Ziehen und beim Ausrichten gleich."""
    a = ansicht
    a.rastung_setzen(NUR_FLUCHT)
    stab = a.hinzufuegen("stab", -10.0, 30.0)
    gedreht = a.hinzufuegen("stab", 30.0, -20.0)
    a.drehung_setzen(gedreht, 30.0)
    v = a.draufsicht
    f = _fang(v)
    g = _huelle(a, gedreht)
    assert g[2] - g[0] > 50 and g[3] - g[1] > 30                 # gedreht: breiter und höher als 60 × 20 waagrecht
    links = _huelle(a, stab)[0]
    a.waehlen(None)
    start = _vp(v, *_mitte(g))
    ziel = start + QPointF((links - g[0] + 0.4 * f) * v._px_je_mm(), 0)
    _ziehen(v, start, ziel)
    assert _huelle(a, gedreht)[0] == pytest.approx(links, abs=1e-3)
    a.verschieben([gedreht], 7.3, 0.0)
    _menue(a, [stab, gedreht], "Links bündig")
    assert _huelle(a, gedreht)[0] == pytest.approx(_huelle(a, stab)[0], abs=1e-3)


def test_zittriger_klick_rastet_nicht(ansicht, app):
    a = ansicht
    pid = a.hinzufuegen("stab", 2.3, 1.7)                      # neben dem Raster
    a.rastung_setzen(NUR_RASTER)
    a.waehlen(None)
    v = a.draufsicht
    vorher = _huelle(a, pid)
    p = _vp(v, 2.3, 1.7)
    _druecken(v, p)
    _maus(v, QEvent.MouseMove, p + QPointF(1, 0))
    _los(v, p + QPointF(1, 0))
    assert _mitte(_huelle(a, pid))[0] == pytest.approx(_mitte(vorher)[0], abs=1.5 / v._px_je_mm())
    assert abs(_mitte(_huelle(a, pid))[0] - 0.0) > 1.0
