# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 144, Spur B (Daten): Linienebene eines Werkzeugs neben der Tasche."""

import hashlib
import json
import math
import zipfile
from dataclasses import replace

import cv2
import ezdxf
import numpy as np
import pytest

from werkzeugkontur import PX_PRO_MM, pipeline
from werkzeugkontur import bibliothek_export as be
from werkzeugkontur import einsatzmodell as em
from werkzeugkontur import sicherung as si
from werkzeugkontur.bibliothek import (
    DATEI_WERKZEUG, ORDNER_FOTOS, Bibliothek, Eintrag, Herkunft, Linie, angleichen, erfassung_uebernehmen,
    foto_ablegen, linie_im_foto, unbenutzte_fotos,
)
from werkzeugkontur.einsatz_export import kontur_inhalt
from werkzeugkontur.erkennung import UMRISS_MAX_MM
from werkzeugkontur.export import LAYER_LINIE, dxf_schreiben, svg_schreiben
from werkzeugkontur.geometrie import Kontur, Segment, kontur_abtasten
from werkzeugkontur.korrektur import Korrektur, Ziel, ist_korrekturdatei, werkzeug_bereich
from werkzeugkontur.uebernahme import (
    eintrag_aus_erkennung, kontur_abweichung_mm, linie_abgleichen, linie_wiederherstellen,
)

DUNKEL = (30, 30, 30)


def _px(mm):
    return int(round(mm * PX_PRO_MM))


def _kontur(punkte, bulges=None) -> Kontur:
    n = len(punkte)
    bulges = bulges or [0.0] * n
    return Kontur([Segment(tuple(map(float, punkte[i])), tuple(map(float, punkte[(i + 1) % n])), bulges[i])
                   for i in range(n)])


def _rechteck(x0, y0, x1, y1) -> Kontur:
    return _kontur([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


# Datenmodell und JSON

def _eintrag_mit_linie() -> Eintrag:
    aussen = _kontur([(10, 10), (80, 10), (80, 40), (10, 40)], [0.0, 0.4, 0.0, 0.0])     # mit Bogen
    linie = Linie(_kontur([(5, 15), (60, 15), (60, 35), (5, 35)], [0.0, 0.0, -0.3, 0.0]), hand=True,
                  einzug_enthalten_mm=0.5, einstellungen={"empfindlichkeit": 0.7, "umriss_schliessen_mm": 0.0},
                  symmetrie=((5.0, 25.0), (60.0, 25.0), -1))
    return Eintrag("Zange", aussen, herkunft=Herkunft(bild="x.jpg"), linie=linie, kennung="abc12345")


def test_json_rundlauf_mit_und_ohne_linie():
    e = _eintrag_mit_linie()
    daten = json.loads(json.dumps(e.nach_json()))
    assert daten["format"] == 1 and set(daten["linie"]) == {"kontur", "hand", "einzug_enthalten_mm", "einstellungen",
                                                            "symmetrie"}
    zurueck = Eintrag.aus_json(daten)
    assert zurueck.linie == e.linie
    ohne = Eintrag("Stab", _rechteck(0, 0, 10, 50), kennung="ohne0001")
    assert "linie" not in ohne.nach_json()
    assert Eintrag.aus_json(ohne.nach_json()).linie is None
    # ohne Achse kein Schlüssel „symmetrie“
    e.linie.symmetrie = None
    assert "symmetrie" not in e.nach_json()["linie"]


def test_alte_und_kaputte_eintraege_bleiben_gueltig():
    alt = {"format": 1, "kennung": "alt00001", "name": "Alt", "aussen": [[0, 0, 0], [10, 0, 0], [10, 10, 0]]}
    assert Eintrag.aus_json(alt).linie is None
    for kaputt in ({"kontur": [[0, 0, 0]]}, {"kontur": "x"}, [], "linie", {"hand": True},
                   {"kontur": [[0, 0, 0], [10, 0, 0], [10, 10, 0]], "einzug_enthalten_mm": "nan"}):
        assert Eintrag.aus_json({**alt, "linie": kaputt}).linie is None


def test_angleichen_verschiebt_die_linie_mit():
    alt = _eintrag_mit_linie()
    neu = _eintrag_mit_linie()
    verschoben = lambda k, dx, dy: Kontur([Segment((s.start[0] + dx, s.start[1] + dy),
                                                   (s.ende[0] + dx, s.ende[1] + dy), s.bulge) for s in k.segmente])
    neu.aussen = verschoben(neu.aussen, 7.0, -3.0)
    neu.linie.kontur = verschoben(neu.linie.kontur, 7.0, -3.0)
    (dx, dy), _ = angleichen(alt.aussen, neu)
    assert (round(dx, 3), round(dy, 3)) == (-7.0, 3.0)
    np.testing.assert_allclose(kontur_abtasten(neu.linie.kontur), kontur_abtasten(alt.linie.kontur), atol=1e-9)
    # im Foto liegt die Linie, wo sie lag
    np.testing.assert_allclose(kontur_abtasten(linie_im_foto(neu)),
                               kontur_abtasten(verschoben(alt.linie.kontur, 7.0, -3.0)), atol=1e-9)
    ziel = Eintrag("Ziel", _rechteck(0, 0, 1, 1), kennung="ziel0001")
    erfassung_uebernehmen(ziel, neu)
    assert ziel.linie is neu.linie and ziel.aussen is neu.aussen


# Werkzeugstand im Einsatz

def _alter_schluessel(daten: dict) -> str:
    """Schlüssel wie vor Block 144: nur die alten Felder."""
    text = json.dumps({k: daten.get(k) for k in em.STAND_FELDER}, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_stand_ohne_linie_behaelt_den_alten_schluessel():
    ohne = Eintrag("Stab", _rechteck(0, 0, 10, 50), kennung="ohne0001")
    daten = em.stand_daten(ohne)
    assert "linie" not in daten
    assert em.Werkzeugstand.aus_eintrag(ohne).schluessel == _alter_schluessel(daten)


def test_stand_friert_die_linie_ein():
    e = _eintrag_mit_linie()
    stand = em.Werkzeugstand.aus_eintrag(e)
    assert set(stand.daten["linie"]) == {"kontur", "hand", "einzug_enthalten_mm"}     # keine Regler, keine Achse
    assert stand.schluessel != _alter_schluessel(stand.daten)
    # Linie geändert: anderer Schlüssel, die Kopie behält die alte Linie
    alt_linie = e.linie.kontur
    e.linie = Linie(_rechteck(5, 15, 50, 35))
    assert em.eintrag_schluessel(e) != stand.schluessel
    kopie = em.eintrag_aus_stand(stand, e.kennung, e)
    assert kopie.linie.hand and kopie.linie.einzug_enthalten_mm == 0.5
    np.testing.assert_allclose(kontur_abtasten(kopie.linie.kontur), kontur_abtasten(alt_linie))
    # alter Stand ohne Linie: die Linie des aktuellen Eintrags kommt nicht mit
    ohne = Eintrag("Zange", e.aussen, kennung=e.kennung)
    kopie = em.eintrag_aus_stand(em.Werkzeugstand.aus_eintrag(ohne), e.kennung, e)
    assert kopie.linie is None


@pytest.mark.parametrize("drehung, gespiegelt", [(0.0, False), (37.0, False), (37.0, True), (180.0, True)])
def test_linie_bleibt_im_einsatz_deckungsgleich(drehung, gespiegelt):
    e = _eintrag_mit_linie()                       # die Linie ragt links 5 mm über die Tasche hinaus
    einsatz = em.Einsatz()
    p = em.Platzierung(e.kennung, x_mm=12.0, y_mm=-4.0, drehung_grad=drehung, gespiegelt=gespiegelt)
    t = em.tasche_aufloesen(einsatz, p, e)
    assert t.linie is not None and t.linie_einzug_enthalten_mm == 0.5
    # zurück in den Rahmen des Werkzeugs: genau die gespeicherte Linie (Bögen samt Wölbrichtung)
    np.testing.assert_allclose(t.nach_werkzeug(kontur_abtasten(t.linie)), kontur_abtasten(e.linie.kontur), atol=1e-6)
    np.testing.assert_allclose(t.nach_werkzeug(kontur_abtasten(t.aussen)), kontur_abtasten(e.aussen), atol=1e-6)
    # Drehpunkt ist der Rahmen der Tasche, nicht der der Linie
    assert t.bezug == em.bezugspunkt(e.aussen) != em.bezugspunkt(e.linie.kontur)
    ohne = em.tasche_aufloesen(einsatz, p, Eintrag("Stab", _rechteck(0, 0, 10, 50), kennung="ohne0001"))
    assert ohne.linie is None


# Korrektur nur im Bereich eines Werkzeugs

def _zwei_werkzeuge_bild():
    """Zwei Rechtecke 12 mm auseinander (näher als zwei Umkreise von 10 mm)."""
    bild = np.full((_px(100), _px(100), 3), 225, np.uint8)
    bild[_px(20):_px(80), _px(20):_px(40)] = DUNKEL
    bild[_px(20):_px(80), _px(52):_px(72)] = DUNKEL
    return bild


def _vorbereitet(bild):
    return pipeline.Vorbereitet(None, type("E", (), {"bild": bild, "info": "", "breite_mm": None,
                                                     "hoehe_mm": None})(), bild,
                                pipeline.hintergrund_schaetzen(bild), pipeline.papier_ausgleichen(bild), None,
                                Korrektur(*bild.shape[:2]))


@pytest.fixture
def ohne_feinabgleich(monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)


def _index_bei(erg, x_mm, y_mm):
    return next(i for i, w in enumerate(erg.werkzeuge)
                if cv2.pointPolygonTest(w.werkzeug.aussen, (float(_px(x_mm)), float(_px(y_mm))), False) >= 0)


def test_werkzeugbereiche_ueberschneiden_sich_nie():
    bild = _zwei_werkzeuge_bild()
    a = np.array([[_px(20), _px(20)], [_px(40), _px(20)], [_px(40), _px(80)], [_px(20), _px(80)]], np.int32)
    b = a + [_px(32), 0]
    form = bild.shape[:2]
    ba, bb = werkzeug_bereich([a, b], 0, form), werkzeug_bereich([a, b], 1, form)
    assert not (ba & bb).any()
    assert ba[_px(50), _px(45)] and not bb[_px(50), _px(45)]       # 5 mm neben A, 7 mm neben B
    assert bb[_px(50), _px(47)] and not ba[_px(50), _px(47)]
    assert ba[_px(50), _px(12)] and not ba[_px(50), _px(9)]          # Umkreis 10 mm nach außen


def test_anlegen_und_entfernen_wirken_nur_im_bereich_des_werkzeugs(ohne_feinabgleich):
    v = _vorbereitet(_zwei_werkzeuge_bild())
    v.korrektur.pinsel([(_px(30), _px(50))], 2.0, Ziel.WERKZEUG)     # Tasche A
    v.korrektur.pinsel([(_px(62), _px(50))], 2.0, Ziel.WERKZEUG)     # Tasche B
    erg = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert len(erg.werkzeuge) == 2
    ia, ib = _index_bei(erg, 30, 50), _index_bei(erg, 62, 50)
    anlegen_a = pipeline.linienebene_anlegen(erg, ia)
    assert anlegen_a is not None and anlegen_a.korrekturschritt
    assert pipeline.linienebene_anlegen(erg, ia) is None             # schon da
    kl = v.korrektur_linie
    assert kl.werkzeug[_px(50), _px(30)] and not kl.werkzeug[_px(50), _px(62)]
    # eigene Linienstriche für A, einer nah an der Lücke (4 mm neben A, 8 mm neben B)
    kl.pinsel([(_px(44), _px(30))], 1.0, Ziel.PAPIER)
    kl.pinsel([(_px(25), _px(70))], 1.0, Ziel.PAPIER)
    vorher_a = (kl.werkzeug.copy(), kl.papier.copy())
    erg = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert pipeline.linienebene_anlegen(erg, ib) is not None
    assert kl.werkzeug[_px(50), _px(62)]                              # B kopiert
    bereich_a = pipeline.werkzeug_bereich_px(erg, ia) > 0
    assert np.array_equal(kl.papier[bereich_a], vorher_a[1][bereich_a])   # A unverändert
    assert np.array_equal(kl.werkzeug[bereich_a], vorher_a[0][bereich_a])
    # Entfernen von B leert nur B
    erg = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert pipeline.linienebene_entfernen(erg, ib) is not None
    assert not kl.werkzeug[_px(50), _px(62)]
    assert kl.werkzeug[_px(50), _px(30)] and kl.papier[_px(30), _px(44)] and kl.papier[_px(70), _px(25)]
    assert len(v.linien) == 1 and pipeline.linienebene_entfernen(erg, ib) is None
    # Rückgängig in der Linienkorrektur holt B zurück
    assert kl.rueckgaengig() and kl.werkzeug[_px(50), _px(62)]


def test_linienkorrektur_wird_gespeichert_und_geladen(tmp_path):
    k = Korrektur(40, 60)
    k.pinsel([(10, 10)], 0.5)
    pfad = Korrektur.dateipfad_linie(tmp_path / "Zange.jpeg")
    assert pfad.name == "Zange.korrektur_linie.png" and ist_korrekturdatei(pfad)
    assert ist_korrekturdatei("a.KORREKTUR.png") and not ist_korrekturdatei("foto.png")
    k.speichern(pfad)
    assert np.array_equal(Korrektur.laden(pfad, 40, 60).werkzeug, k.werkzeug)


# Pipeline: Linie mit eigenen Reglern

def _u_bild():
    """U aus zwei Schenkeln (6 mm breit, 60 mm lang, 12 mm Abstand) und einem Steg unten."""
    bild = np.full((_px(110), _px(80), 3), 225, np.uint8)
    bild[_px(20):_px(80), _px(20):_px(26)] = DUNKEL
    bild[_px(20):_px(80), _px(38):_px(44)] = DUNKEL
    bild[_px(72):_px(80), _px(20):_px(44)] = DUNKEL
    return bild


def _flaeche(kontur):
    p = kontur_abtasten(kontur)
    return abs(float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))) / 2


def _mit_linie(stufe=pipeline.Stufe.GROB):
    v = _vorbereitet(_u_bild())
    einst = pipeline.Einstellungen(umriss_schliessen_mm=UMRISS_MAX_MM)            # Gummiband
    erg = pipeline.analysieren(v, einst, stufe=stufe)
    assert len(erg.werkzeuge) == 1 and erg.werkzeuge[0].linie is None
    ebene = pipeline.linienebene_anlegen(erg, 0).ebene
    ebene.einstellungen.umriss_schliessen_mm = 0.0
    return v, einst, pipeline.analysieren(v, einst, stufe=stufe)


@pytest.mark.parametrize("stufe", [pipeline.Stufe.GROB, pipeline.Stufe.FEIN])
def test_linie_ohne_gummiband_liegt_in_der_huelle(ohne_feinabgleich, stufe):
    v, einst, erg = _mit_linie(stufe)
    w = erg.werkzeuge[0]
    assert w.linienebene is v.linien[0] and w.linie is not None and w.linie_hinweise == []
    # Tasche: Hülle mit geschlossenem Spalt; Linie: das U, Spalt offen
    huelle = w.kontur
    assert _flaeche(w.linie.kontur) < 0.75 * _flaeche(huelle)
    poly = kontur_abtasten(huelle).astype(np.float32).reshape(-1, 1, 2)
    hoehe = v.erkennungsbild.shape[0] / PX_PRO_MM
    spalt = (32.0, hoehe - 40.0)                                       # mm, y nach oben
    assert cv2.pointPolygonTest(poly, spalt, False) > 0
    linie = kontur_abtasten(w.linie.kontur).astype(np.float32).reshape(-1, 1, 2)
    assert cv2.pointPolygonTest(linie, spalt, False) < 0
    assert all(cv2.pointPolygonTest(poly, (float(x), float(y)), True) > -0.6 for x, y in kontur_abtasten(w.linie.kontur))
    # ohne Linienebenen genau wie vorher
    v.linien.clear()
    ohne = pipeline.analysieren(v, einst, stufe=stufe).werkzeuge[0]
    assert ohne.linie is None and ohne.linienebene is None
    np.testing.assert_allclose(kontur_abtasten(ohne.kontur), kontur_abtasten(huelle))


def test_linie_zerfaellt_nimmt_das_groesste_teil(ohne_feinabgleich):
    bild = np.full((_px(110), _px(80), 3), 225, np.uint8)
    bild[_px(20):_px(80), _px(20):_px(26)] = DUNKEL                   # zwei Stäbe, 2 mm Spalt
    bild[_px(20):_px(50), _px(28):_px(34)] = DUNKEL
    v = _vorbereitet(bild)
    einst = pipeline.Einstellungen()                                 # Standard 5 mm verbindet
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    assert len(erg.werkzeuge) == 1
    pipeline.linienebene_anlegen(erg, 0).ebene.einstellungen.umriss_schliessen_mm = 0.0
    w = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    assert pipeline.LINIE_ZERFALLEN in w.linie_hinweise
    assert abs(w.linie.abmessungen.laenge_mm - 60) < 1.0 and abs(w.linie.abmessungen.breite_mm - 6) < 1.0


def test_linie_nicht_gefunden_und_hand_kontur_traegt_allein(ohne_feinabgleich):
    v, einst, erg = _mit_linie()
    ebene = v.linien[0]
    v.linienkorrektur().lasso([(0, 0), (_px(80), 0), (_px(80), _px(110)), (0, _px(110))], Ziel.PAPIER)
    w = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    assert w.linie is None and w.linie_hinweise == [pipeline.LINIE_NICHT_GEFUNDEN]
    assert len(erg.werkzeuge) == 1                                    # die Tasche bleibt
    hand = _rechteck(20, 30, 26, 90)
    ebene.hand = pipeline.Handkontur(ebene.punkt, hand, v.linienkorrektur().stand())
    w = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    assert w.linie is not None and w.linie.hand is ebene.hand
    assert kontur_abweichung_mm(w.linie.kontur, hand) < 1e-6


def test_export_der_erfassung_hat_layer_linie(ohne_feinabgleich, tmp_path):
    _v, _einst, erg = _mit_linie()
    inhalt = pipeline.export_inhalt(erg)
    assert [l.name for l in inhalt.weitere] == [LAYER_LINIE]
    pipeline.exportieren(erg, {"dxf": tmp_path / "a.dxf", "svg": tmp_path / "a.svg"})
    doc = ezdxf.readfile(tmp_path / "a.dxf")
    assert {e.dxf.layer for e in doc.modelspace()} == {"Kontur", LAYER_LINIE}
    assert f'id="{LAYER_LINIE}"' in (tmp_path / "a.svg").read_text(encoding="utf-8")


def test_dxf_der_werkzeugkontur_hat_layer_linie_nur_mit_linie(tmp_path):
    e = _eintrag_mit_linie()
    dxf_schreiben(kontur_inhalt(e), tmp_path / "mit.dxf")
    svg_schreiben(kontur_inhalt(e), tmp_path / "mit.svg")
    layer = {x.dxf.layer for x in ezdxf.readfile(tmp_path / "mit.dxf").modelspace()}
    assert LAYER_LINIE in layer
    linien = [x for x in ezdxf.readfile(tmp_path / "mit.dxf").modelspace() if x.dxf.layer == LAYER_LINIE]
    assert len(linien) == 1 and [round(b, 6) for *_xy, b in linien[0].get_points("xyb")] == [0.0, 0.0, -0.3, 0.0]
    assert f'id="{LAYER_LINIE}"' in (tmp_path / "mit.svg").read_text(encoding="utf-8")
    ohne = Eintrag("Stab", _rechteck(0, 0, 10, 50), kennung="ohne0001")
    dxf_schreiben(kontur_inhalt(ohne), tmp_path / "ohne.dxf")
    assert LAYER_LINIE not in {x.dxf.layer for x in ezdxf.readfile(tmp_path / "ohne.dxf").modelspace()}


# Übernahme und Weiterbearbeiten

def _weiterbearbeiten(eintrag, stufe=pipeline.Stufe.GROB):
    """Was `gui.eintrag_weiterbearbeiten` mit den Daten tut: Profil und Linienebene am selben Anker, rechnen,
    abgleichen."""
    v = _vorbereitet(_u_bild())
    einst = pipeline.Einstellungen()
    erg = pipeline.analysieren(v, einst, stufe=stufe)
    anker = pipeline.punkt_im_werkzeug(erg.werkzeuge[0].werkzeug.aussen)
    from werkzeugkontur.uebernahme import einstellungen_aus_herkunft
    standard = pipeline.WerkzeugEinstellungen.aus(einst)
    v.profile.append(pipeline.Profil(anker, einstellungen_aus_herkunft(eintrag.herkunft.einstellungen, standard)))
    ebene = linie_wiederherstellen(v, eintrag, anker, standard)
    assert ebene is not None and v.linien == [ebene]
    erg = pipeline.analysieren(v, einst, stufe=stufe)
    return v, einst, erg


def test_weiterbearbeiten_stellt_beide_ebenen_wieder_her(ohne_feinabgleich):
    _v, _einst, erg = _mit_linie()
    eintrag, _bild = eintrag_aus_erkennung(erg, 0, name="U")
    assert eintrag.linie is not None and not eintrag.linie.hand
    assert eintrag.linie.einstellungen["umriss_schliessen_mm"] == 0.0 and "eigene_regler" not in eintrag.linie.einstellungen
    eintrag = Eintrag.aus_json(json.loads(json.dumps(eintrag.nach_json())))
    v, einst, erg = _weiterbearbeiten(eintrag)
    w = erg.werkzeuge[0]
    assert w.linie is not None
    assert kontur_abweichung_mm(w.linie.kontur, eintrag.linie.kontur) < 0.3
    assert kontur_abweichung_mm(w.rohkontur, eintrag.aussen) < 0.3
    assert linie_abgleichen(v, w, eintrag, 0.5) is None
    # wieder übernommen: deckungsgleich zur Tasche wie zuvor (gleiches Foto, kein Versatz)
    neu, _ = eintrag_aus_erkennung(erg, 0, name="U")
    angleichen(eintrag.aussen, neu)
    assert kontur_abweichung_mm(neu.linie.kontur, eintrag.linie.kontur) < 0.3


def test_weiterbearbeiten_mit_hand_linie_und_abgleich(ohne_feinabgleich):
    v, einst, erg = _mit_linie()
    ebene = v.linien[0]
    hand = _rechteck(20, 30, 44, 90)                                  # bewusst anders als erkannt
    ebene.hand = pipeline.Handkontur(ebene.punkt, hand, v.linienkorrektur().stand())
    ebene.einstellungen.offset_mm = 0.4
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    eintrag, _ = eintrag_aus_erkennung(erg, 0, name="U")
    assert eintrag.linie.hand and eintrag.linie.einzug_enthalten_mm == 0.4
    v2, _e, erg2 = _weiterbearbeiten(eintrag)
    w = erg2.werkzeuge[0]
    assert w.linie.hand is v2.linien[0].hand and kontur_abweichung_mm(w.linie.kontur, hand) < 1e-6
    assert v2.linien[0].einstellungen.offset_mm == 0.4
    # erkannte Linie, die nicht mehr passt: die gespeicherte wird zur Hand-Kontur
    eintrag.linie = Linie(_rechteck(20, 30, 44, 90), einstellungen={"umriss_schliessen_mm": 0.0})
    v3, einst3, erg3 = _weiterbearbeiten(eintrag)
    abweichung = linie_abgleichen(v3, erg3.werkzeuge[0], eintrag, 0.5)
    assert abweichung is not None and abweichung > 0.5 and v3.linien[0].hand is not None
    w = pipeline.analysieren(v3, einst3, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    assert kontur_abweichung_mm(w.linie.kontur, eintrag.linie.kontur) < 1e-6


# Fotos: Kopie, Aufräumen, Sicherung, Export

def test_foto_kopie_und_aufraeumen_nehmen_die_linienkorrektur_mit(tmp_path):
    quelle = tmp_path / "Erfassung" / "Zange.jpg"
    quelle.parent.mkdir()
    quelle.write_bytes(b"foto")
    Korrektur.dateipfad(quelle).write_bytes(b"k")
    Korrektur.dateipfad_linie(quelle).write_bytes(b"l")
    bib = tmp_path / "Haupt" / "Bibliothek"
    relativ = foto_ablegen(bib, str(quelle))
    kopie = bib / relativ
    assert Korrektur.dateipfad_linie(kopie).read_bytes() == b"l" and Korrektur.dateipfad(kopie).read_bytes() == b"k"
    (bib / "zange").mkdir()
    (bib / "zange" / DATEI_WERKZEUG).write_text(json.dumps({"kennung": "zange", "herkunft": {"bild": relativ}}),
                                               encoding="utf-8")
    alt = bib / ORDNER_FOTOS / "0123456789ab"
    alt.mkdir()
    for name in ("Alt.jpg", "Alt.korrektur.png", "Alt.korrektur_linie.png"):
        (alt / name).write_bytes(b"x")
    fund = unbenutzte_fotos(bib)
    assert fund.fehler == []
    assert sorted(p.name for p in fund.dateien) == ["Alt.jpg", "Alt.korrektur.png", "Alt.korrektur_linie.png"]


def test_sicherung_und_bibliotheksexport_nehmen_die_linienkorrektur_mit(tmp_path):
    haupt = tmp_path / "Haupt"
    bib = Bibliothek.oeffnen(haupt / "Bibliothek")
    bib.speichern(_eintrag_mit_linie())
    fotos = haupt / "Bibliothek" / ORDNER_FOTOS / "ab12cd34ef56"
    fotos.mkdir(parents=True)
    for name in ("Zange.jpg", "Zange.korrektur.png", "Zange.korrektur_linie.png"):
        (fotos / name).write_bytes(name.encode())
    e = si.sichern(haupt, tmp_path / "Ziel")
    with zipfile.ZipFile(e.pfad) as z:
        assert "Bibliothek/Fotos/ab12cd34ef56/Zange.korrektur_linie.png" in z.namelist()
    paket = be.exportieren(haupt, be.WERKZEUGE, tmp_path / "w.zip")
    ziel = tmp_path / "Ziel2"
    be.importieren(ziel, paket, be.UEBERSPRINGEN, be.WERKZEUGE)
    kopie = ziel / "Bibliothek" / ORDNER_FOTOS / "ab12cd34ef56" / "Zange.korrektur_linie.png"
    assert kopie.read_bytes() == b"Zange.korrektur_linie.png"
    neu = Bibliothek.oeffnen(ziel / "Bibliothek")
    assert neu.eintraege["abc12345"].linie == _eintrag_mit_linie().linie


def test_vorbereiten_laedt_und_neu_skalieren_nimmt_die_linienebene_mit(tmp_path, ohne_feinabgleich):
    from werkzeugkontur.entzerrung import Referenz
    foto = tmp_path / "U.png"
    cv2.imwrite(str(foto), _u_bild())
    hoehe, breite = _u_bild().shape[:2]
    k = Korrektur(hoehe, breite)
    k.pinsel([(_px(23), _px(50))], 1.0, Ziel.PAPIER)
    k.speichern(Korrektur.dateipfad_linie(foto))
    strecke = ((0.0, 0.0), (100.0, 0.0))                              # 100 px = 10 mm: Faktor 1
    v = pipeline.vorbereiten(foto, referenz=Referenz.EIGEN, strecke=strecke, strecke_mm=10.0)
    assert v.korrektur_linie is not None and v.korrektur_linie.papier[_px(50), _px(23)]
    einst = pipeline.Einstellungen(referenz=Referenz.EIGEN)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    ebene = pipeline.linienebene_anlegen(erg, 0).ebene
    ebene.hand = pipeline.Handkontur(ebene.punkt, _rechteck(20, 30, 26, 90), v.linienkorrektur().stand())
    ebene.symmetrie = pipeline.Symmetrie(ebene.punkt, (300.0, 100.0), (300.0, 900.0), 1)
    punkt = ebene.punkt
    faktor = pipeline.neu_skalieren(v, strecke, 11.0)
    assert faktor == pytest.approx(1.1, abs=0.01)
    assert v.korrektur_linie.werkzeug.shape == v.erkennungsbild.shape[:2]
    assert ebene.punkt == pytest.approx((punkt[0] * faktor, punkt[1] * faktor), rel=0.01)
    assert ebene.hand.punkt == pytest.approx(ebene.punkt, rel=0.01)
    assert ebene.hand.kontur.segmente[1].start[0] == pytest.approx(26.0 * faktor, rel=0.01)
    assert ebene.symmetrie.a0 == pytest.approx((300.0 * faktor, 100.0 * faktor), rel=0.01)
    # Speichern schreibt die Linienkorrektur im Raster des Fotos zurück
    v.korrektur_linie.pinsel([(_px(40), _px(40))], 1.0, Ziel.WERKZEUG)
    v.korrektur_speichern()
    assert Korrektur.laden(Korrektur.dateipfad_linie(foto), hoehe, breite).werkzeug.any()


def test_offset_der_linie_wirkt_nach_innen_und_wird_als_einzug_gespeichert(ohne_feinabgleich):
    v, einst, erg = _mit_linie()
    ohne = erg.werkzeuge[0].linie
    v.linien[0].einstellungen.offset_mm = 1.0
    w = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    # Linie kleiner, ganz innerhalb der Linie ohne Einzug, Rohkontur unverändert ohne Einzug
    assert _flaeche(w.linie.kontur) < _flaeche(ohne.kontur) - 50
    poly = kontur_abtasten(ohne.kontur).astype(np.float32).reshape(-1, 1, 2)
    assert all(cv2.pointPolygonTest(poly, (float(x), float(y)), True) > 0.7 for x, y in kontur_abtasten(w.linie.kontur))
    assert kontur_abweichung_mm(w.linie.rohkontur, ohne.rohkontur) < 0.05
    # Tasche bleibt nach außen: dort vergrößert ein Offset
    einst_t = pipeline.Einstellungen(umriss_schliessen_mm=UMRISS_MAX_MM, offset_mm=1.0)
    t = pipeline.analysieren(v, einst_t, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    assert _flaeche(t.kontur) > _flaeche(t.rohkontur)
    # gespeichert: die fertige Linie samt Einzug, Weiterbearbeiten rechnet sie wieder so
    eintrag, _ = eintrag_aus_erkennung(pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB), 0,
                                       name="U")
    assert eintrag.linie.einzug_enthalten_mm == 1.0 and not eintrag.linie.hand
    assert kontur_abweichung_mm(eintrag.linie.kontur, w.linie.kontur) < 1e-6
    v2, _e, erg2 = _weiterbearbeiten(eintrag)
    assert v2.linien[0].einstellungen.offset_mm == 1.0
    assert kontur_abweichung_mm(erg2.werkzeuge[0].linie.kontur, eintrag.linie.kontur) < 0.3
    assert linie_abgleichen(v2, erg2.werkzeuge[0], eintrag, 0.5) is None
    em_t = em.tasche_aufloesen(em.Einsatz(), em.Platzierung(eintrag.kennung), eintrag)
    assert em_t.linie_einzug_enthalten_mm == 1.0


# Nacharbeit nach der Fable-Prüfung

def _u_mit_offset(hand: bool):
    v = _vorbereitet(_u_bild())
    einst = pipeline.Einstellungen(umriss_schliessen_mm=0.0, offset_mm=1.0)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    w = erg.werkzeuge[0]
    if hand:
        anker = pipeline.punkt_im_werkzeug(w.werkzeug.aussen)
        v.handkonturen.append(pipeline.Handkontur(anker, w.kontur, v.korrektur.stand()))
        erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
        assert erg.werkzeuge[0].hand is not None
    return v, einst, erg


@pytest.mark.parametrize("hand", [False, True])
def test_anlegen_startet_mit_einzug_null_auf_der_werkzeugkante(ohne_feinabgleich, hand):
    v, einst, erg = _u_mit_offset(hand)
    w = erg.werkzeuge[0]
    assert _flaeche(w.kontur) > _flaeche(w.rohkontur) + 50              # Tasche mit Offset 1 mm nach außen
    aenderung = pipeline.linienebene_anlegen(erg, 0)
    ebene = aenderung.ebene
    assert ebene.einstellungen.offset_mm == 0.0 and not aenderung.korrekturschritt
    if hand:
        # ohne den Offset der Tasche; Hin- und Zurückversetzen rundet Innenecken um einige Zehntel
        assert kontur_abweichung_mm(ebene.hand.kontur, w.rohkontur) < 0.5
    linie = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).werkzeuge[0].linie
    assert kontur_abweichung_mm(linie.kontur, w.rohkontur) < 0.5
    eintrag, _ = eintrag_aus_erkennung(pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB), 0, name="U")
    assert eintrag.linie.einzug_enthalten_mm == 0.0 and eintrag.linie.hand == hand


def test_anlegen_ohne_taschenstriche_gibt_keinen_korrekturschritt(ohne_feinabgleich):
    v = _vorbereitet(_zwei_werkzeuge_bild())
    erg = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    ia, ib = _index_bei(erg, 30, 50), _index_bei(erg, 62, 50)
    assert not pipeline.linienebene_anlegen(erg, ia).korrekturschritt
    kl = v.korrektur_linie
    kl.pinsel([(_px(44), _px(30))], 1.0, Ziel.PAPIER)                  # eigener Linienstrich von A
    schritte = len(kl._schritte)
    erg = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert not pipeline.linienebene_anlegen(erg, ib).korrekturschritt
    assert len(kl._schritte) == schritte and kl.papier[_px(30), _px(44)]
    erg = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert not pipeline.linienebene_entfernen(erg, ib).korrekturschritt
    assert kl.papier[_px(30), _px(44)]
    erg = pipeline.analysieren(v, pipeline.Einstellungen(), stufe=pipeline.Stufe.GROB)
    assert pipeline.linienebene_entfernen(erg, ia).korrekturschritt and not kl.papier.any()


def test_pinselstriche_an_der_hand_linie_bekommen_den_einzug():
    k = Korrektur(_px(100), _px(100))
    hand = pipeline.Handkontur((float(_px(30)), float(_px(50))), _rechteck(20, 30, 40, 70), k.stand())
    k.pinsel([(_px(40), _px(50)), (_px(48), _px(50))], 3.0)            # nach der Hand-Kontur, schließt an
    ohne, _ = pipeline.handkontur_mit_pinsel(hand, k, _px(100), 0.0, 0.2, pipeline.Darstellung.POLYGON)
    mit, _ = pipeline.handkontur_mit_pinsel(hand, k, _px(100), -1.0, 0.2, pipeline.Darstellung.POLYGON)
    rechts = lambda kontur: kontur_abtasten(kontur)[:, 0].max()
    assert rechts(ohne) == pytest.approx(51.0, abs=0.3)
    assert rechts(mit) == pytest.approx(50.0, abs=0.3)                # 1 mm Einzug wie die Hand-Kontur


def test_fingerabdruck_sieht_einzug_und_hand_der_linie():
    e = _eintrag_mit_linie()
    vorher = em.eintrag_schluessel(e)
    e.linie = Linie(e.linie.kontur, e.linie.hand, 0.8, e.linie.einstellungen, e.linie.symmetrie)   # gleiche Kontur
    assert em.eintrag_schluessel(e) != vorher
    zwischen = em.eintrag_schluessel(e)
    e.linie = Linie(e.linie.kontur, False, 0.8)
    assert em.eintrag_schluessel(e) != zwischen
    assert em.eintrag_schluessel(e) == em.Werkzeugstand.aus_eintrag(e).schluessel


def test_verwaiste_linienebene_und_erfassung_uebernehmen(ohne_feinabgleich):
    v, einst, erg = _mit_linie()
    assert erg.linien_verwaist == []
    weg = pipeline.Linienebene((1.0, 1.0), pipeline.WerkzeugEinstellungen())
    v.linien.append(weg)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    assert erg.linien_verwaist == [weg] and erg.werkzeuge[0].linie is not None
    ziel = _eintrag_mit_linie()
    alt = ziel.linie
    neu = Eintrag("Neu", _rechteck(0, 0, 10, 10), kennung="neu00001")   # Erfassung ohne Linie
    erfassung_uebernehmen(ziel, neu)
    assert ziel.linie is alt and ziel.aussen is neu.aussen
    erfassung_uebernehmen(ziel, neu, linie_entfernt=True)
    assert ziel.linie is None


def test_weiterbearbeiten_mit_versatz(ohne_feinabgleich):
    _v, _einst, erg = _mit_linie()
    for hand in (False, True):
        eintrag, _ = eintrag_aus_erkennung(erg, 0, name="U")
        foto_linie = kontur_abtasten(eintrag.linie.kontur)
        if hand:
            eintrag.linie.hand = True
        alt = Kontur([Segment((s.start[0] + 3.0, s.start[1] + 2.0), (s.ende[0] + 3.0, s.ende[1] + 2.0), s.bulge)
                      for s in eintrag.aussen.segmente])
        angleichen(alt, eintrag)
        assert eintrag.herkunft.versatz_mm == pytest.approx((3.0, 2.0), abs=0.01)
        np.testing.assert_allclose(kontur_abtasten(linie_im_foto(eintrag)), foto_linie, atol=1e-6)
        v, _e, erg2 = _weiterbearbeiten(eintrag)
        w = erg2.werkzeuge[0]
        assert kontur_abweichung_mm(w.linie.kontur, linie_im_foto(eintrag)) < (1e-6 if hand else 0.3)
        assert linie_abgleichen(v, w, eintrag, 0.5) is None


@pytest.mark.parametrize("seite", [1, -1])
def test_mehrfach_geschnittene_achse_meldet_nichts(ohne_feinabgleich, seite):
    """Block 146: Schneidet die Achse den Umriss mehrfach (quer durch die Schenkel des U), gilt still das größte
    Stück. Weder die Tasche (Warnung) noch die Linie (Hinweis) meldet etwas; gespiegelt wird wie bisher."""
    from werkzeugkontur import symmetrie as sy
    v, einst, erg = _mit_linie()
    einst.umriss_schliessen_mm = 0.0                                   # auch die Tasche ist ein U
    quer = ((float(_px(10)), float(_px(40))), (float(_px(60)), float(_px(40))))
    ebene = v.linien[0]
    ebene.symmetrie = pipeline.Symmetrie(ebene.punkt, *quer, seite)
    schenkel = (float(_px(23)), float(_px(50)))                        # Anker im U, nicht im Spalt
    v.symmetrien.append(pipeline.Symmetrie(schenkel, *quer, seite))
    v.cache_ebenen.clear()                                             # die Achse steht nicht im Schlüssel des Stands
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    w = erg.werkzeuge[0]
    hoehe = v.erkennungsbild.shape[0]
    for ergebnis in (w, w.linie):
        assert ergebnis.symmetrie is not None
        a0, a1, _s = ergebnis.symmetrie.achse_mm(hoehe)
        assert sy.ist_symmetrisch(ergebnis.kontur, a0, a1)
    assert w.linie_hinweise == []
    assert not [t for t in erg.warnungen if "Achse" in t or "Spiegeln" in t], erg.warnungen
    assert not hasattr(pipeline, "LINIE_SCHLEIFEN") and not hasattr(pipeline, "SCHLEIFEN_WARNUNG_ANTEIL")


def test_symmetrie_und_einzug_samt_uebernahme_und_weiterbearbeiten(ohne_feinabgleich):
    from werkzeugkontur import symmetrie as sy
    v, einst, erg = _mit_linie()
    ebene = v.linien[0]
    ebene.einstellungen.offset_mm = 0.5
    ebene.symmetrie = pipeline.Symmetrie(ebene.punkt, (float(_px(32)), float(_px(10))),
                                         (float(_px(32)), float(_px(100))), 1)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    w = erg.werkzeuge[0]
    assert w.linie.symmetrie is ebene.symmetrie and w.linie_hinweise == []
    a0, a1, _s = ebene.symmetrie.achse_mm(v.erkennungsbild.shape[0])
    assert sy.ist_symmetrisch(w.linie.kontur, a0, a1)
    eintrag, _ = eintrag_aus_erkennung(erg, 0, name="U")
    eintrag = Eintrag.aus_json(json.loads(json.dumps(eintrag.nach_json())))
    assert eintrag.linie.einzug_enthalten_mm == 0.5 and eintrag.linie.symmetrie is not None
    v2, _e, erg2 = _weiterbearbeiten(eintrag)
    w2 = erg2.werkzeuge[0]
    assert v2.linien[0].symmetrie is not None and w2.linie.symmetrie is not None
    assert sy.ist_symmetrisch(w2.linie.kontur, a0, a1)
    assert kontur_abweichung_mm(w2.linie.kontur, eintrag.linie.kontur) < 0.3
    assert linie_abgleichen(v2, w2, eintrag, 0.5) is None


def test_negativer_einzug_gilt_als_null(ohne_feinabgleich):
    v, einst, erg = _mit_linie()
    null = erg.werkzeuge[0].linie
    v.linien[0].einstellungen.offset_mm = -1.0
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    assert kontur_abweichung_mm(erg.werkzeuge[0].linie.kontur, null.kontur) < 1e-6
    eintrag, _ = eintrag_aus_erkennung(erg, 0, name="U")
    assert eintrag.linie.einzug_enthalten_mm == 0.0
    daten = eintrag.nach_json()
    daten["linie"]["einzug_enthalten_mm"] = -0.5                       # von Hand verändert: unbrauchbar
    assert Eintrag.aus_json(daten).linie is None


def test_alter_stand_ohne_linie_gegen_eintrag_mit_linie():
    from werkzeugkontur.sprache import tx
    e = _eintrag_mit_linie()
    ohne = Eintrag(e.name, e.aussen, herkunft=e.herkunft, kennung=e.kennung)
    p = em.Platzierung(e.kennung)
    p.stand = em.Werkzeugstand.aus_eintrag(ohne)
    assert not em.stand_aktuell(p, {e.kennung: e})
    assert em.stand_unterschiede(p.stand.daten, em.stand_daten(e)) == [tx("befunde.stand.linie_neu")]   # Spur C2
    assert em.wirksamer_eintrag(p, {e.kennung: e}).linie is None
    p.stand = em.Werkzeugstand.aus_eintrag(e)
    assert em.stand_aktuell(p, {e.kennung: e})


def test_bibliotheksimport_ersetzen_bringt_die_linie(tmp_path):
    quelle = tmp_path / "Quelle"
    Bibliothek.oeffnen(quelle / "Bibliothek").speichern(_eintrag_mit_linie())
    paket = be.exportieren(quelle, be.WERKZEUGE, tmp_path / "w.zip")
    ziel = tmp_path / "Ziel"
    bib = Bibliothek.oeffnen(ziel / "Bibliothek")
    alt = _eintrag_mit_linie()
    alt.linie = None
    bib.speichern(alt)
    b = be.importieren(ziel, paket, be.ERSETZEN, be.WERKZEUGE)
    assert b.ersetzt == 1
    assert Bibliothek.oeffnen(ziel / "Bibliothek").eintraege["abc12345"].linie == _eintrag_mit_linie().linie


def test_bereich_uebernehmen_und_radieren_beim_eigenen_massstab():
    quelle, ziel = Korrektur(100, 120), Korrektur(100, 120)
    quelle.pinsel([(20, 20)], 0.3)                                    # im Bezugsraster gemalt
    ziel.pinsel([(100, 80)], 0.3, Ziel.PAPIER)                        # fremder Strich außerhalb des Bereichs
    for k in (quelle, ziel):
        k.groesse_setzen(150, 180)                                    # Anzeigeraster 1,5-fach
    flaeche = np.zeros((150, 180), np.uint8)
    flaeche[:90, :90] = 255                                           # entspricht Bezug [:60, :60]
    assert ziel.bereich_uebernehmen(quelle, flaeche)
    assert np.array_equal(ziel.stand()[:60, :60], quelle.stand()[:60, :60])
    assert ziel._bp[80, 100] and np.array_equal(ziel.werkzeug, ziel.im_raster(ziel.stand()))
    assert not ziel.bereich_uebernehmen(quelle, flaeche)              # nichts mehr zu tun: kein Schritt
    assert ziel.radieren_flaeche(flaeche) and not ziel.stand().any() and ziel._bp[80, 100]
    assert ziel.rueckgaengig() and ziel.stand()[20, 20]


def test_linie_mit_echtem_grabcut():
    v, einst, erg = _mit_linie(pipeline.Stufe.FEIN)
    w = erg.werkzeuge[0]
    assert w.linie is not None and w.linie_hinweise == []
    assert _flaeche(w.linie.kontur) < 0.75 * _flaeche(w.kontur)
    assert abs(w.linie.abmessungen.laenge_mm - 60) < 1.0 and abs(w.linie.abmessungen.breite_mm - 24) < 1.0
    assert erg.laufzeit_fein > 0


# Neu verankern: Anker im Spalt nach dem Wechsel von Gummiband auf den Umriss (Block 144 Teil D)

def _im(kontur_px, punkt) -> bool:
    return cv2.pointPolygonTest(kontur_px, (float(punkt[0]), float(punkt[1])), False) >= 0


def test_gummiband_auf_umriss_verankert_die_linie_neu(ohne_feinabgleich):
    v, einst, erg = _mit_linie()
    ebene = v.linien[0]
    assert erg.werkzeuge[0].linie is not None and ebene.zuletzt_px is not None
    spalt = (_px(32), _px(50))
    ebene.verankern(spalt)                          # wie der Hüllenschwerpunkt: im Spalt des U
    assert _im(erg.werkzeuge[0].werkzeug.aussen, spalt)
    stand = ebene.kopie()                           # Schnappschuss im Verlauf (vor dem Rechnen)
    einst = pipeline.Einstellungen(umriss_schliessen_mm=0.0)      # Tasche jetzt der Umriss
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    w = erg.werkzeuge[0]
    assert len(erg.werkzeuge) == 1 and not _im(w.werkzeug.aussen, spalt)
    assert erg.linien_verwaist == [] and w.linienebene is ebene and w.linie is not None
    assert v.linien == [ebene] and ebene.punkt != spalt and _im(w.werkzeug.aussen, ebene.punkt)
    # dauerhaft: das nächste Rechnen findet die Ebene am neuen Anker, ohne sie zu verschieben
    punkt = ebene.punkt
    assert pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).werkzeuge[0].linienebene is ebene
    assert ebene.punkt == punkt
    # Wiederholen im Verlauf setzt den alten Anker samt Linie zurück: wieder verankert
    v.linien[:] = [stand.kopie()]
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    assert erg.linien_verwaist == [] and erg.werkzeuge[0].linie is not None and v.linien[0].punkt == punkt
    # ohne gerechnete Linie und ohne Hand-Kontur gibt es keinen Bezug: verwaist
    ohne = stand.kopie()
    ohne.zuletzt_px = None
    v.linien[:] = [ohne]
    assert pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).linien_verwaist == [ohne]
    assert ohne.punkt == spalt


def test_neu_verankern_mit_hand_kontur_setzt_alle_anker(ohne_feinabgleich):
    v, einst, _erg = _mit_linie()
    ebene = v.linien[0]
    ebene.hand = pipeline.Handkontur(ebene.punkt, _rechteck(20, 30, 26, 90), v.linienkorrektur().stand())
    ebene.zuletzt_px = None                         # Bezug ist die Hand-Kontur (wie die gespeicherte Linie)
    ebene.verankern((_px(32), _px(50)))
    erg = pipeline.analysieren(v, pipeline.Einstellungen(umriss_schliessen_mm=0.0), stufe=pipeline.Stufe.GROB)
    assert erg.linien_verwaist == [] and erg.werkzeuge[0].linienebene is ebene
    assert ebene.hand.punkt == ebene.punkt and _im(erg.werkzeuge[0].werkzeug.aussen, ebene.punkt)


def test_weiterbearbeiten_bringt_die_gespeicherte_linie_als_bezug(ohne_feinabgleich):
    _v, _einst, erg = _mit_linie()
    eintrag, _bild = eintrag_aus_erkennung(erg, 0, name="U")
    v = _vorbereitet(_u_bild())
    standard = pipeline.WerkzeugEinstellungen.aus(pipeline.Einstellungen())
    ebene = linie_wiederherstellen(v, eintrag, (_px(32), _px(50)), standard)     # Anker im Spalt
    assert ebene.zuletzt_px is not None
    erg = pipeline.analysieren(v, pipeline.Einstellungen(umriss_schliessen_mm=0.0), stufe=pipeline.Stufe.GROB)
    assert erg.linien_verwaist == [] and erg.werkzeuge[0].linie is not None
    assert kontur_abweichung_mm(erg.werkzeuge[0].linie.kontur, eintrag.linie.kontur) < 0.3


def test_neu_verankern_geht_nicht_an_das_falsche_werkzeug(ohne_feinabgleich):
    v = _vorbereitet(_zwei_werkzeuge_bild())
    einst = pipeline.Einstellungen(umriss_schliessen_mm=0.0)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    ia = _index_bei(erg, 30, 50)
    ebene = pipeline.linienebene_anlegen(erg, ia).ebene
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    assert erg.werkzeuge[ia].linie is not None
    # Anker in der Lücke, näher an B (2 mm) als an A (10 mm): die Linie gehört trotzdem zu A
    ebene.verankern((_px(50), _px(50)))
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    ia, ib = _index_bei(erg, 30, 50), _index_bei(erg, 62, 50)
    assert erg.linien_verwaist == [] and erg.werkzeuge[ia].linienebene is ebene
    assert erg.werkzeuge[ib].linienebene is None and erg.werkzeuge[ib].linie is None
    # A hat schon eine Ebene: die verwaiste bleibt verwaist und springt nicht zu B
    ebene.verankern((_px(50), _px(50)))
    andere = pipeline.Linienebene((float(_px(30)), float(_px(30))), pipeline.WerkzeugEinstellungen.aus(einst))
    v.linien.insert(0, andere)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    assert erg.linien_verwaist == [ebene] and ebene.punkt == (_px(50), _px(50))
    assert erg.werkzeuge[ia].linienebene is andere and erg.werkzeuge[ib].linienebene is None


# Zwischenspeicher je Ebene: eine Änderung an einer Ebene rechnet die andere nicht neu (Block 144 Teil D)

@pytest.fixture
def zaehler(monkeypatch):
    """Zählt die Maskenrechnungen: ganzes Bild = Tasche, Ausschnitt = Linie. Der Feinabgleich trägt 0,5 mm ab, so
    unterscheidet sich ein FEIN- von einem GROB-Stand."""
    zahl = {"tasche": 0, "linie": 0}
    original = pipeline.werkzeugmaske

    def zaehlen(bild, *args, **kwargs):
        zahl["tasche" if bild.shape[:2] == zahl["form"] else "linie"] += 1
        return original(bild, *args, **kwargs)

    def fein(bild, maske, *_args):
        return cv2.erode(maske, np.ones((11, 11), np.uint8))

    monkeypatch.setattr(pipeline, "werkzeugmaske", zaehlen)
    monkeypatch.setattr(pipeline, "verfeinerer", fein)
    return zahl


def test_aenderung_einer_ebene_rechnet_die_andere_nicht_neu(zaehler):
    v = _vorbereitet(_u_bild())
    zaehler["form"] = v.erkennungsbild.shape[:2]
    einst = pipeline.Einstellungen(umriss_schliessen_mm=UMRISS_MAX_MM)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.FEIN)
    ebene = pipeline.linienebene_anlegen(erg, 0).ebene
    ebene.einstellungen.umriss_schliessen_mm = 0.0
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.FEIN)
    tasche_fein, linie_fein = _flaeche(erg.werkzeuge[0].kontur), _flaeche(erg.werkzeuge[0].linie.kontur)

    def zug(stufe):
        vorher = dict(zaehler)
        erg = pipeline.analysieren(v, einst, stufe=stufe)
        return erg, zaehler["tasche"] - vorher["tasche"], zaehler["linie"] - vorher["linie"]

    # nichts geändert: weder Tasche noch Linie neu
    erg, t, l = zug(pipeline.Stufe.FEIN)
    assert (t, l) == (0, 0) and erg.werkzeuge[0].linie is not None
    # nur die Linie: die Tasche kommt aus dem Speicher, auch beim Ziehen (GROB) im FEIN-Stand
    ebene.einstellungen.empfindlichkeit = 0.45
    erg, t, l = zug(pipeline.Stufe.GROB)
    assert t == 0 and l > 0 and erg.stufe is pipeline.Stufe.GROB
    assert _flaeche(erg.werkzeuge[0].kontur) == pytest.approx(tasche_fein)
    erg, t, l = zug(pipeline.Stufe.FEIN)
    assert t == 0 and l > 0
    linie_fein = _flaeche(erg.werkzeuge[0].linie.kontur)
    # Pinsel der Linie: ebenso nur die Linie
    v.linienkorrektur().pinsel([(_px(23), _px(40))], 1.0, Ziel.WERKZEUG)
    _erg, t, l = zug(pipeline.Stufe.GROB)
    assert t == 0 and l > 0
    erg, t, l = zug(pipeline.Stufe.FEIN)
    linie_fein = _flaeche(erg.werkzeuge[0].linie.kontur)
    # nur die Tasche, Pixelkontur gleich (Offset): die Linie bleibt, GROB wie FEIN
    einst = replace(einst, offset_mm=1.0)
    erg, t, l = zug(pipeline.Stufe.GROB)
    assert t > 0 and l == 0 and _flaeche(erg.werkzeuge[0].linie.kontur) == pytest.approx(linie_fein)
    erg, t, l = zug(pipeline.Stufe.FEIN)
    assert t > 0 and l == 0 and _flaeche(erg.werkzeuge[0].linie.kontur) == pytest.approx(linie_fein)
    # die Tasche ändert ihre Kontur (Pinsel der Tasche unter dem Steg): beim Ziehen bleibt die Linie im FEIN-Stand,
    # erst FEIN rechnet sie neu
    v.korrektur.pinsel([(_px(26), _px(82)), (_px(38), _px(82))], 2.0, Ziel.WERKZEUG)
    erg, t, l = zug(pipeline.Stufe.GROB)
    assert _flaeche(erg.werkzeuge[0].kontur) > tasche_fein + 10
    assert t > 0 and l == 0 and _flaeche(erg.werkzeuge[0].linie.kontur) == pytest.approx(linie_fein)
    _erg, t, l = zug(pipeline.Stufe.FEIN)
    assert t > 0 and l > 0


def test_speicher_gibt_kopien_und_haengt_die_aktuellen_objekte_an(zaehler):
    v = _vorbereitet(_zwei_werkzeuge_bild())
    zaehler["form"] = v.erkennungsbild.shape[:2]
    einst = pipeline.Einstellungen(umriss_schliessen_mm=0.0)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.FEIN)
    ia = _index_bei(erg, 30, 50)
    profil = pipeline.Profil(pipeline.punkt_im_werkzeug(erg.werkzeuge[ia].werkzeug.aussen),
                             pipeline.WerkzeugEinstellungen.aus(einst))
    v.profile.append(profil)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.FEIN)
    erg.werkzeuge[ia].werkzeug.aktiv = False                 # Aufrufer ändern ihre Kopie
    v.profile[:] = [profil.kopie()]                          # Rückgängig: gleiche Werte, neues Objekt
    vorher = zaehler["tasche"]
    erg2 = pipeline.analysieren(v, einst, {0: True, 1: False}, stufe=pipeline.Stufe.GROB)
    assert zaehler["tasche"] == vorher
    assert erg2.werkzeuge[ia].profil is v.profile[0] and erg2.werkzeuge[ia].einstellungen is v.profile[0].einstellungen
    assert [w.aktiv for w in erg2.werkzeuge] == [True, False]
    assert erg2.werkzeuge[ia].werkzeug is not erg.werkzeuge[ia].werkzeug


def test_neu_verankern_rechnet_die_linie_beim_ziehen_nicht_grob(zaehler):
    """Gummiband → Umriss mit dem Anker im Spalt: Die Linie wird neu verankert und bleibt beim Ziehen im FEIN-Stand."""
    v = _vorbereitet(_u_bild())
    zaehler["form"] = v.erkennungsbild.shape[:2]
    einst = pipeline.Einstellungen(umriss_schliessen_mm=UMRISS_MAX_MM)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.FEIN)
    ebene = pipeline.linienebene_anlegen(erg, 0).ebene
    ebene.einstellungen.umriss_schliessen_mm = 0.0
    spalt = (float(_px(32)), float(_px(50)))
    ebene.verankern(spalt)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.FEIN)
    linie_fein = _flaeche(erg.werkzeuge[0].linie.kontur)
    einst = replace(einst, umriss_schliessen_mm=0.0)
    vorher = zaehler["linie"]
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    assert zaehler["linie"] == vorher and erg.linien_verwaist == [] and ebene.punkt != spalt
    assert _flaeche(erg.werkzeuge[0].linie.kontur) == pytest.approx(linie_fein)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.FEIN)
    assert zaehler["linie"] > vorher and erg.werkzeuge[0].linie is not None


def test_abgebrochene_linienrechnung_bleibt_nicht_im_speicher(ohne_feinabgleich, monkeypatch):
    """Wirft die Linienrechnung, darf der nächste Lauf mit gleichen Eingaben keinen halben Stand ohne Linie treffen."""
    v = _vorbereitet(_u_bild())
    einst = pipeline.Einstellungen(umriss_schliessen_mm=UMRISS_MAX_MM)
    erg = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    pipeline.linienebene_anlegen(erg, 0).ebene.einstellungen.umriss_schliessen_mm = 0.0
    echt = pipeline._geometrie
    aufrufe = []

    def wirft(teil, e, *args, **kwargs):
        if kwargs.get("richtung") == pipeline.LINIE_OFFSET_RICHTUNG and not aufrufe:
            aufrufe.append(1)
            raise RuntimeError("Abbruch in der Linienrechnung")
        return echt(teil, e, *args, **kwargs)

    monkeypatch.setattr(pipeline, "_geometrie", wirft)
    with pytest.raises(RuntimeError):
        pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB)
    w = pipeline.analysieren(v, einst, stufe=pipeline.Stufe.GROB).werkzeuge[0]
    assert aufrufe and w.linie is not None
