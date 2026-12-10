# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 57: Beschriftung und zweifarbiger Taschenboden (Lastenheft der Suite S27, S27a, S27b, S27c)."""

import math
import os
import re
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import schrift
from werkzeugkontur.bibliothek import Eintrag
from werkzeugkontur.einsatzmodell import Einsatz, Platzierung
from werkzeugkontur.geometrie import Kontur, Segment


def _rechteck(laenge=30.0, breite=12.0, x0=0.0, y0=0.0) -> Kontur:
    p = [(x0, y0), (x0 + laenge, y0), (x0 + laenge, y0 + breite), (x0, y0 + breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def _bib(laenge=30.0, breite=12.0, hoehe=6.0) -> dict:
    return {"stab": Eintrag("Stab", _rechteck(laenge, breite), hoehe_mm=hoehe, kennung="stab")}


def _einsatz(y=6.0, **kw) -> Einsatz:
    """Bin 1 × 1 mit einem Stab 30 × 12 mm (Tasche 32 × 14 mm, 6 mm tief) oben in der Mitte."""
    kw.setdefault("offset_mm", 1.0)                 # Maße unten mit Offset 1 mm und Tasche 6 mm (alter Standard)
    return Einsatz(breite=1, tiefe=1, groesse_automatisch=False, werkzeuge=[Platzierung("stab", 0.0, y)], **kw)


def _flaeche(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def _textflaeche(text: str, hoehe: float) -> float:
    """Fläche der Zeichen (Löcher abgezogen)."""
    summe = 0.0
    for z in schrift.setzen(text, hoehe).zeichen:
        for k in z.konturen:
            a = abs(_flaeche(k.punkte(0.05)))
            summe += -a if k.loch else a
    return summe


# Schrift (S27a)

def test_schrift_aus_der_mitgelieferten_datei():
    assert schrift.SCHRIFT_DATEI.is_file() and schrift.SCHRIFT_DATEI.parent.name == "schriften"
    assert "Open Font License" in schrift.LIZENZ_DATEI.read_text(encoding="utf-8")
    assert schrift.verfuegbar()
    h = schrift.setzen("H", 6.0)
    p = np.vstack([k.punkte() for z in h.zeichen for k in z.konturen])
    assert p[:, 1].max() - p[:, 1].min() == pytest.approx(6.0, abs=0.01)      # Großbuchstabenhöhe
    o = schrift.setzen("O", 10.0).zeichen[0]
    assert sorted(k.loch for k in o.konturen) == [False, True]                 # Loch erkannt
    ae = schrift.setzen("ä", 10.0).zeichen[0]
    assert len([k for k in ae.konturen if not k.loch]) == 3                     # Komponenten zerlegt
    zwei = schrift.setzen("AB\nCD", 6.0)
    assert len(zwei.zeichen) == 4 and zwei.hoehe_mm > 2 * 6.0
    assert schrift.zeilen("a\nb\nc") == ["a", "b c"]                            # höchstens zwei Zeilen
    x0, y0, x1, y1 = zwei.rahmen
    assert (x0 + x1) / 2 == pytest.approx(0.0, abs=1e-6) and (y0 + y1) / 2 == pytest.approx(0.0, abs=0.6)


# Modell (S27, S27c)

def test_json_hin_und_zurueck_und_alte_dateien():
    alt = _einsatz().nach_json()
    for schluessel in ("beschriftungen", "boden_farbig", "farbschicht_mm"):
        assert schluessel not in alt and schluessel not in alt["werkzeuge"][0]
    e = _einsatz(schrift=em.SCHRIFT_ZWEIFARBIG, schrift_tiefe_mm=0.8)
    e.beschriftungen.append(em.Text("Fach A", 5.0, -12.0, 30.0, 8.0))
    e.werkzeuge[0].beschriftungen.append(em.Text("Stab\nlinks", 15.0, 6.0))
    d = e.nach_json()
    assert d["schrift"] == "zweifarbig" and "boden_farbig" not in d and d["werkzeuge"][0]["beschriftungen"]
    assert Einsatz.aus_json(d) == e
    assert Einsatz.aus_json(alt).nach_json() == alt                  # alte Datei bleibt Zeichen für Zeichen gleich
    with pytest.raises(ValueError, match="Unbekannte Beschriftung"):
        Einsatz.aus_json(d | {"beschriftungen": [{"art": "kreis", "x_mm": 0, "y_mm": 0}]})
    d["schrift"] = "unbekannt"
    assert Einsatz.aus_json(d).schrift == em.SCHRIFT_VERTIEFT
    kopie = e.werkzeuge[0].kopie()
    assert kopie.beschriftungen[0].text == "Stab\nlinks" and kopie.beschriftungen[0].id != \
        e.werkzeuge[0].beschriftungen[0].id


def test_vorbelegung_und_verankerung():
    bib = _bib()
    e = _einsatz()
    t, p = em.text_anlegen(e, bib, (0.0, 6.0))                       # in der Tasche
    assert t.text == "Stab" and p is e.werkzeuge[0] and t in p.beschriftungen
    t2, p2 = em.text_anlegen(e, bib, (0.0, -6.0))                    # 5 mm unter der Tasche: daneben
    assert t2.text == "Stab" and p2 is e.werkzeuge[0]
    t3, p3 = em.text_anlegen(e, bib, (0.0, -17.0))                   # weiter weg: frei
    assert t3.text == "Stab" and p3 is None and t3 in e.beschriftungen   # Name vom nächsten Werkzeug (Block 91)
    t4, _ = em.text_anlegen(e, bib, (0.0, -17.0), "eigen", hoehe_mm=30.0)
    assert t4.text == "eigen" and t4.hoehe_mm == em.TEXT_HOEHE_MAX_MM
    assert em.beschriftung_entfernen(e, t4.id) and not em.beschriftung_entfernen(e, t4.id)


def test_verankerter_text_wandert_mit_und_wird_nie_gespiegelt():
    bib = _bib()
    e = _einsatz()
    t, _ = em.text_anlegen(e, bib, (5.0, 6.0), "AB")
    e.werkzeuge[0].x_mm += 3.0
    x = em.beschriftungen(e, bib)[0]
    assert x.mitte == pytest.approx((8.0, 6.0)) and x.platzierung_id == e.werkzeuge[0].id
    e.werkzeuge[0].drehung_grad = 90.0
    x = em.beschriftungen(e, bib)[0]
    assert x.drehung_grad == pytest.approx(90.0)
    e.werkzeuge[0].drehung_grad = 0.0
    e.werkzeuge[0].gespiegelt = True
    x = em.beschriftungen(e, bib)[0]
    links = [np.vstack([k.punkte() for k in z])[:, 0].mean() for z in x.zeichen]
    assert x.mitte[0] < 3.0 and links[0] < links[1]                  # Lage gespiegelt, „A“ bleibt links von „B“


def test_standard_nimmt_texte_mit():
    from werkzeugkontur.bibliothek import Eintrag as E
    from werkzeugkontur.gui_bibliothek import standard_text
    bib = _bib()
    e = _einsatz()
    t, p = em.text_anlegen(e, bib, (0.0, 6.0))
    assert em.standard_aus_platzierung(Platzierung("stab")) is None
    standard = em.standard_aus_platzierung(p)
    assert set(standard) == {"formen", "schnittlinien", "zonen", "beschriftungen"}
    neu = Platzierung("stab")
    assert em.standard_anwenden(neu, standard) == 1
    assert neu.beschriftungen[0].text == "Stab" and neu.beschriftungen[0].id != t.id
    p.beschriftungen.clear()
    p.formen.append(em.Form(em.FORM_KREIS, 0.0, 0.0))
    assert "beschriftungen" not in em.standard_aus_platzierung(p)
    eintrag = E("Stab", _rechteck(), kennung="x", standard=standard)
    assert eintrag.hat_standard and eintrag.standard_anzahl == (0, 0, 0) and eintrag.standard_beschriftungen == 1
    assert standard_text(eintrag).startswith("1 Beschriftung")


def test_ebene_nach_mittelpunkt_und_kante():
    bib = _bib()
    e = _einsatz()
    boden, _ = em.text_anlegen(e, bib, (0.0, 6.0), "AB")
    oben, _ = em.text_anlegen(e, bib, (0.0, -10.0), "AB")
    kante, _ = em.text_anlegen(e, bib, (0.0, -1.5), "AB")            # halb in der Tasche (Rand bei y = −1)
    draussen = em.Text("AB", 30.0, 0.0)
    e.beschriftungen.append(draussen)
    xs = {x.id: x for x in em.beschriftungen(e, bib)}
    assert xs[boden.id].ebene_mm == pytest.approx(6.0) and all(xs[boden.id].auf_ebene)
    assert xs[oben.id].oberflaeche and not xs[oben.id].ueber_kante
    assert xs[kante.id].ueber_kante and xs[kante.id].weg >= 1
    assert xs[draussen.id].ebene_mm is None and xs[draussen.id].grund == "ausserhalb"
    befunde = {b.beschriftung_id: b for b in em.pruefen(e, bib) if b.art == "beschriftung"}
    assert set(befunde) == {kante.id, draussen.id}
    assert "über einer Kante" in befunde[kante.id].text and "außerhalb" in befunde[draussen.id].text
    assert em.ebene_text(xs[boden.id]) == "Boden 6,0 mm tief" and em.ebene_text(xs[oben.id]) == "Oberfläche"


def test_text_in_der_fase_liegt_ueber_einer_kante():
    bib = _bib()
    e = _einsatz()
    t, _ = em.text_anlegen(e, bib, (0.0, -3.4), "AB", hoehe_mm=4.0)   # Oberkante knapp an der Fase der Tasche
    x = em.beschriftungen(e, bib)[0]
    assert x.oberflaeche and x.ueber_kante
    e.fase_mm = 0.0
    assert not em.beschriftungen(e, bib)[0].ueber_kante


def test_groesse_automatisch_rueckt_freie_texte_mit():
    bib = _bib()
    e = _einsatz(y=0.0)
    e.groesse_automatisch = True
    e.beschriftungen.append(em.Text("Fach", 40.0, 0.0))
    assert em.groesse_anpassen(e, bib)
    x0, _y0, x1, _y1 = em._gruppe([], weitere=[x.umriss() for x in em.beschriftungen(e, bib)])
    assert e.breite == 2 and e.beschriftungen[0].x_mm != 40.0 and x1 < e.aussen_mm[0] / 2


# Körper (S27, S27b)

@pytest.fixture(scope="module")
def koerper():
    from werkzeugkontur.einsatz import einsatz_koerper
    bib = _bib()
    roh = einsatz_koerper(_einsatz(), bib)
    e = _einsatz()
    em.text_anlegen(e, bib, (0.0, 6.0), "AB")                        # im Taschenboden
    em.text_anlegen(e, bib, (0.0, -11.0), "AB")                      # auf der Oberfläche
    einfarbig = einsatz_koerper(e, bib)
    e.schrift, e.boden_farbig = em.SCHRIFT_ZWEIFARBIG, True
    beide = einsatz_koerper(e, bib, farben=None)
    nur_boden = _einsatz(boden_farbig=True)
    boden = einsatz_koerper(nur_boden, bib, farben=True)
    return {"bib": bib, "roh": roh, "einfarbig": einfarbig, "beide": beide, "boden": boden, "einsatz": e}


def test_vertiefung_verringert_das_volumen(koerper):
    flaeche = _textflaeche("AB", em.TEXT_HOEHE_MM)
    weg = koerper["roh"].teil.volume - koerper["einfarbig"].teil.volume
    assert weg == pytest.approx(2 * flaeche * em.SCHRIFT_TIEFE_MM, rel=0.03)
    assert koerper["einfarbig"].grund is None and koerper["einfarbig"].farbe is None


def test_stl_und_step_nur_vertieft(koerper):
    k = koerper["beide"]
    assert k.teil.volume == pytest.approx(koerper["einfarbig"].teil.volume, rel=1e-6)
    assert len(k.teil.solids()) == 1


def test_farbschicht_hat_die_dicke(koerper):
    k = koerper["boden"]
    assert k.farbe is not None and k.grund is k.teil
    oben = k.schale.oberkante_mm
    box = k.farbe.bounding_box()
    assert box.min.Z == pytest.approx(oben - 6.0 - em.FARBSCHICHT_MM, abs=1e-3)
    assert box.max.Z == pytest.approx(oben - 6.0, abs=1e-3)
    # Boden der Tasche (32 × 14 mm mit gerundeten Ecken) mal Schichtdicke
    assert k.farbe.volume == pytest.approx(32 * 14 * em.FARBSCHICHT_MM, rel=0.03)
    assert k.grund.volume + k.farbe.volume == pytest.approx(koerper["roh"].teil.volume, rel=1e-6)


def test_schrift_im_farbigen_boden_ausgespart_und_oben_gefuellt(koerper):
    k, flaeche = koerper["beide"], _textflaeche("AB", em.TEXT_HOEHE_MM)
    schicht = koerper["boden"].farbe.volume
    # Farbe: Schicht ohne die Zeichen im Boden, dazu die Füllung der Zeichen oben
    assert k.farbe.volume == pytest.approx(schicht - flaeche * em.FARBSCHICHT_MM + flaeche * em.SCHRIFT_TIEFE_MM,
                                           rel=0.03)
    # die Grundfarbe füllt die Aussparung bündig, zusammen bleibt der Körper ohne Schrift
    assert k.grund.volume + k.farbe.volume == pytest.approx(koerper["roh"].teil.volume, rel=1e-5)
    oben = k.schale.oberkante_mm
    assert k.farbe.bounding_box().max.Z == pytest.approx(oben, abs=1e-3)


def test_dreimf_mit_zwei_teilen(koerper, tmp_path):
    from werkzeugkontur import gridfinity as g
    k = koerper["beide"]
    pfad = g.dreimf_zweifarbig("Einsatz Prüfung", k.grund, k.farbe, tmp_path / "zweifarbig.3mf")
    modell = zipfile.ZipFile(pfad).read("3D/3dmodel.model").decode("utf-8")
    namen = re.findall(r'<object [^>]*name="([^"]+)"', modell)
    assert sorted(namen) == sorted(["Einsatz Prüfung", g.TEIL_GRUND, g.TEIL_FARBE])
    assert len(re.findall(r"<component ", modell)) == 2 and len(re.findall(r"<item ", modell)) == 1


def test_vorschau_zeigt_die_zweite_farbe():
    from werkzeugkontur.einsatz import vorschau_netz
    from werkzeugkontur.netz3d import FARBIG
    bib = _bib()
    e = _einsatz(boden_farbig=True)
    v = vorschau_netz(e, bib)
    assert v.netz.farbig is not None and v.netz.farbig.any() and not v.netz.farbig.all()
    stufen = v.netz.flach_mit_stufen(v.schale.oberkante_mm)[:, 6]
    assert (stufen == FARBIG).sum() == 3 * v.netz.farbig.sum()
    assert vorschau_netz(_einsatz(), bib).netz.farbig is None


def test_dxf_und_svg_mit_beschriftung(tmp_path):
    from werkzeugkontur import einsatz_export as ex
    bib = _bib()
    e = _einsatz()
    em.text_anlegen(e, bib, (0.0, -11.0), "AB")
    em.text_anlegen(e, bib, (0.0, -1.5), "AB")                       # über der Kante: nur Zeichen auf der Ebene
    inhalt = ex.export_inhalt(e, bib)
    layer = {l.name: l for l in inhalt.weitere}
    erwartet = sum(len(z) for x in em.beschriftungen(e, bib) for z, a in zip(x.zeichen, x.auf_ebene) if a)
    assert len(layer[ex.LAYER_BESCHRIFTUNG].konturen) == erwartet
    pfade = ex.schreiben(e, bib, tmp_path / "Einsatz")
    assert "Beschriftung" in pfade[1].read_text(encoding="utf-8")
    assert ex.LAYER_BESCHRIFTUNG not in {l.name for l in ex.export_inhalt(_einsatz(), bib).weitere}


# Einsatz-Designer (S27a, S27c)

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
    bib.speichern(Eintrag("Stab", _rechteck(100, 20), "Messzeug", hoehe_mm=10.0, kennung="stab"))
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(bib.ordner.parent)
    a = f.einsatz_ansicht
    a.rueckfrage = lambda _titel, _text: True
    f.bereich_setzen(BEREICH_EINSATZ)
    f.show()
    yield a
    f.close()


def _maus(view, art, punkt, gedrueckt=None, tasten=None):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    gedrueckt = Qt.LeftButton if gedrueckt is None else gedrueckt
    ereignis = QMouseEvent(art, QPointF(punkt), view.viewport().mapToGlobal(QPointF(punkt)), Qt.LeftButton,
                           gedrueckt, Qt.NoModifier if tasten is None else tasten)
    QApplication.sendEvent(view.viewport(), ereignis)


def _ziehen(v, start, ziel, tasten=None):
    from PySide6.QtCore import QEvent, QPointF, Qt
    start, ziel = QPointF(start), QPointF(ziel)
    _maus(v, QEvent.MouseButtonPress, start)
    for i in range(1, 5):
        _maus(v, QEvent.MouseMove, start + (ziel - start) * i / 4, Qt.NoButton, tasten)
    _maus(v, QEvent.MouseButtonRelease, ziel, Qt.NoButton, tasten)


def test_text_setzen_mit_taste_t_und_rueckgaengig(ansicht, app):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtTest import QTest
    from werkzeugkontur.gui_einsatz import TextItem
    a = ansicht
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 3)
    a.eigenschaft_setzen("tiefe", 2)
    pid = a.hinzufuegen("stab")
    app.processEvents()
    v = a.draufsicht
    QTest.keyClick(v, Qt.Key_T)
    assert v.text_modus and a.knopf_text.isChecked()
    punkt = v.mapFromScene(QPointF(20.0, 0.0))                      # auf dem Stab
    _maus(v, QEvent.MouseButtonPress, punkt)
    _maus(v, QEvent.MouseButtonRelease, punkt, Qt.NoButton)
    assert not v.text_modus and not a.knopf_text.isChecked()
    p = a.einsatz.platzierung(pid)
    assert [b.text for b in p.beschriftungen] == ["Stab"] and a.text_gewaehlt == p.beschriftungen[0].id
    item = a.text_items[a.text_gewaehlt]
    assert isinstance(item, TextItem) and item.parentItem() is a.items[pid] and not item.rot
    assert a.label_text_ebene.text().startswith("Ebene: Boden 10,0 mm tief")   # Tiefe = Werkzeughöhe
    assert a.feld_text.toPlainText() == "Stab" and a.feld_text_hoehe.value() == em.TEXT_HOEHE_MM
    assert a.rueckgaengig().name == "Text" and not a.einsatz.platzierung(pid).beschriftungen
    assert a.text_gewaehlt is None and not a.text_items


def test_text_eigenschaften_griffe_und_entfernen(ansicht, app):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest
    a = ansicht
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 3)
    a.eigenschaft_setzen("tiefe", 2)
    id = a.text_anlegen((0.0, -30.0))                                # frei, kein Werkzeug
    assert a.einsatz.beschriftungen[0].text == em.TEXT_STANDARD and a.text_gewaehlt == id
    a.feld_text.setPlainText("Fach\nlinks")
    a.feld_text.fertig.emit()
    a.feld_text_hoehe.setValue(10.0)
    t = a.einsatz.beschriftungen[0]
    assert (t.text, t.hoehe_mm) == ("Fach\nlinks", 10.0)
    assert a.rueckgaengig().name == "Größe des Texts" and a.einsatz.beschriftungen[0].hoehe_mm == em.TEXT_HOEHE_MM
    a.wiederholen()
    app.processEvents()
    v = a.draufsicht
    dreh = v.text_griff_punkt("drehen")
    mitte = v.text_griff_punkt("mitte")
    assert dreh is not None and mitte is not None
    ziel = v.mapFromScene(v.mapToScene(mitte.toPoint()) + QPointF(-20.0, -20.0))   # nach links oben: 45° → rastet
    _ziehen(v, dreh, ziel)
    grad = a.einsatz.beschriftungen[0].drehung_grad
    assert grad % 15 == pytest.approx(0.0, abs=1e-6) and grad != 0.0
    mitte = v.text_griff_punkt("mitte")
    ziel = v.mapFromScene(v.mapToScene(mitte.toPoint()) + QPointF(-20.0, -27.0))
    _ziehen(v, v.text_griff_punkt("drehen"), ziel, Qt.AltModifier)
    assert a.einsatz.beschriftungen[0].drehung_grad % 15 != pytest.approx(0.0, abs=1e-6)   # Alt: frei
    mitte = v.text_griff_punkt("mitte")
    _ziehen(v, mitte, mitte + QPointF(30, 0))
    assert a.einsatz.beschriftungen[0].x_mm > 0.5 and a.verlauf._zurueck[-1].name == "Text verschieben"
    v.setFocus()                                             # das Textfeld hat nach dem Platzieren den Fokus (Block 91)
    QTest.keyClick(v, Qt.Key_Delete)
    assert not a.einsatz.beschriftungen and a.letzte_meldung.startswith("Text entfernt")


def test_als_standard_mit_text(ansicht):
    a = ansicht
    a.schalter_groesse.setChecked(False)
    a.eigenschaft_setzen("breite", 3)
    a.eigenschaft_setzen("tiefe", 2)
    pid = a.hinzufuegen("stab")
    a.text_anlegen((0.0, -15.0))                                     # 5 mm unter dem Stab: verankert
    assert a.einsatz.platzierung(pid).beschriftungen
    a.waehlen(pid)
    assert a.knopf_als_standard.isEnabled()
    assert a.als_standard_speichern(pid)
    assert "1 Text" in a.letzte_meldung and "Text(e)" not in a.letzte_meldung
    assert a.bib.eintrag("stab").standard_beschriftungen == 1


def test_draufsicht_bild_mit_text(ansicht):
    from werkzeugkontur.gui_einsatz import draufsicht_bild
    e = _einsatz()
    leer = draufsicht_bild(e, _bib())
    em.text_anlegen(e, _bib(), (0.0, -11.0), "AB")
    mit = draufsicht_bild(e, _bib())
    assert leer.size() == mit.size() and leer != mit
