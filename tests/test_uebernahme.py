# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 32: Übernahme erkannter Werkzeuge in die Bibliothek (Lastenheft der Suite S1, S2, S15)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import cv2
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import pipeline
from werkzeugkontur import PX_PRO_MM
from werkzeugkontur.bibliothek import (
    BILD_FREI_RAND_MM,
    BILD_MAX_PX_ALT,
    BILD_PX_PRO_MM,
    BILD_RAND_ALT_MM,
    OHNE_KATEGORIE,
    Bibliothek,
    bild_fuer_ueberlagerung,
    bild_lesen,
)
from werkzeugkontur.geometrie import kontur_abtasten, mm_nach_px, punkt_verschieben
from werkzeugkontur.gui import Hauptfenster, Modus
from werkzeugkontur.uebernahme import Uebernahmeangaben, eintrag_aus_erkennung, namensvorschlag


@pytest.fixture(scope="module")
def ergebnis(beispielbild_pfad):
    v = pipeline.vorbereiten(beispielbild_pfad)
    e = pipeline.Einstellungen()
    e.offset_mm = 1.0                                   # die Bibliothek speichert ohne diesen Offset
    return pipeline.analysieren(v, e)


def test_eintrag_ohne_offset_mit_herkunft(ergebnis):
    w = ergebnis.werkzeuge[0]
    eintrag, bild = eintrag_aus_erkennung(ergebnis, 0, kategorie="Messzeug")
    assert eintrag.name == namensvorschlag(ergebnis, 0) == "Messschieber 1"
    assert eintrag.aussen == w.rohkontur and not eintrag.hand and eintrag.offset_enthalten_mm == 0
    laenge, breite = eintrag.masse
    assert laenge == pytest.approx(w.abmessungen.laenge_mm - 2.0, abs=0.8)    # Offset 1 mm je Seite fehlt (Toleranz 0,5)
    assert eintrag.herkunft.bild.endswith("Messschieber.jpeg") and eintrag.herkunft.datum
    assert eintrag.herkunft.einstellungen["offset_mm"] == 1.0
    assert eintrag.herkunft.einstellungen["darstellung"] == "geometrie"
    assert eintrag.herkunft.einstellungen["eigene_regler"] is False
    # S39a statt Aufhellen und 800 px: freigestellt mit Alphakanal, 5 px/mm, Lage im Eintrag
    lage = eintrag.bildlage
    assert bild.ndim == 3 and bild.shape[2] == 4 and lage.px_pro_mm == BILD_PX_PRO_MM
    p = kontur_abtasten(eintrag.aussen)
    soll_b, soll_h = p.max(axis=0) - p.min(axis=0) + 2 * BILD_FREI_RAND_MM
    assert bild.shape[1] == pytest.approx(soll_b * 5, abs=4) and bild.shape[0] == pytest.approx(soll_h * 5, abs=4)
    assert lage.links_mm <= p[:, 0].min() - BILD_FREI_RAND_MM and lage.unten_mm <= p[:, 1].min() - BILD_FREI_RAND_MM
    assert bild[0, 0, 3] == 0 and bild[-1, -1, 3] == 0                         # Ecken außerhalb: transparent
    innen = 0.25 * p[np.argmin(p[:, 0])] + 0.75 * p[np.argmax(p[:, 0])]         # irgendwo im Schieber
    u, v = (innen[0] - lage.links_mm) * 5, bild.shape[0] - (innen[1] - lage.unten_mm) * 5
    deckend = bild[:, :, 3] == 255
    assert deckend.mean() < 0.8 and deckend[int(v) - 2:int(v) + 3, int(u) - 2:int(u) + 3].any()


def test_bild_deckt_sich_mit_dem_foto(ergebnis):
    """Ein Punkt der Kontur hat im Bibliotheksbild dieselbe Farbe wie im entzerrten Foto (Lage auf 0,2 mm)."""
    eintrag, bild = eintrag_aus_erkennung(ergebnis, 0)
    foto = ergebnis.vorbereitet.entzerrt.bild
    lage = eintrag.bildlage
    gross = cv2.resize(foto, None, fx=BILD_PX_PRO_MM / PX_PRO_MM, fy=BILD_PX_PRO_MM / PX_PRO_MM,
                       interpolation=cv2.INTER_AREA)
    # dasselbe Raster: linke Kante des Bildes liegt im verkleinerten Foto bei links · 5 px
    x0, y_oben = round(lage.links_mm * 5), round(gross.shape[0] - (lage.unten_mm * 5 + bild.shape[0]))
    teil = gross[y_oben:y_oben + bild.shape[0], x0:x0 + bild.shape[1]].astype(int)
    deckend = bild[:, :, 3] == 255
    assert np.abs(teil[deckend] - bild[:, :, :3][deckend].astype(int)).max() <= 2


def _alter_ausschnitt(ergebnis, w) -> tuple[np.ndarray, tuple[float, float, float]]:
    """Bildausschnitt, wie ihn die Übernahme vor Block 43 schrieb: Kontur mit Offset plus 5 mm, höchstens 800 px."""
    bild = ergebnis.vorbereitet.entzerrt.bild
    hoehe, breite = bild.shape[:2]
    px = mm_nach_px(kontur_abtasten(w.kontur), hoehe)
    rand = BILD_RAND_ALT_MM * PX_PRO_MM
    x0, y0 = (np.floor(px.min(axis=0) - rand)).astype(int)
    x1, y1 = (np.ceil(px.max(axis=0) + rand)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(breite, x1), min(hoehe, y1)
    ausschnitt = bild[y0:y1, x0:x1].copy()
    faktor = BILD_MAX_PX_ALT / max(ausschnitt.shape[:2])
    if faktor < 1:
        ausschnitt = cv2.resize(ausschnitt, None, fx=faktor, fy=faktor, interpolation=cv2.INTER_AREA)
    # Fotopixel je Bildpixel über die lange Seite: das Runden der kurzen Seite verfälscht sonst
    return ausschnitt, (x0 / PX_PRO_MM, (hoehe - y1) / PX_PRO_MM, max(x1 - x0, y1 - y0) / max(ausschnitt.shape[:2]))


def test_alter_eintrag_mit_offset_zurueckgerechnet(ergebnis, tmp_path):
    """Alter Eintrag (Offset 1 mm in der Erkennung, verkleinert): Lage und Maßstab aus Kontur und Rand."""
    w = ergebnis.werkzeuge[0]
    eintrag, _ = eintrag_aus_erkennung(ergebnis, 0)
    eintrag.bildlage = None
    alt, (links, unten, fotopx_je_px) = _alter_ausschnitt(ergebnis, w)
    assert max(alt.shape[:2]) == BILD_MAX_PX_ALT                                # der Messschieber wurde verkleinert
    bib = Bibliothek.oeffnen(tmp_path)
    bib.speichern(eintrag, alt)
    vorher = eintrag.bildpfad.read_bytes()
    geladen = Bibliothek.oeffnen(tmp_path).eintrag(eintrag.kennung)
    u = bild_fuer_ueberlagerung(geladen)
    assert geladen.bildlage is None and u.hinweis == ""
    assert u.lage.px_pro_mm == pytest.approx(PX_PRO_MM / fotopx_je_px, rel=0.003)
    assert u.lage.links_mm == pytest.approx(links, abs=0.3) and u.lage.unten_mm == pytest.approx(unten, abs=0.3)
    p = kontur_abtasten(geladen.aussen)
    mitte_bild = u.lage.matrix(alt.shape[0]) @ [alt.shape[1] / 2, alt.shape[0] / 2, 1]
    assert mitte_bild == pytest.approx((p.min(axis=0) + p.max(axis=0)) / 2, abs=0.1)
    assert u.bild.shape[2] == 4 and u.bild[0, 0, 3] == 0
    assert geladen.bildpfad.read_bytes() == vorher                              # Datei unverändert


def test_hand_kontur_wird_mit_offset_vermerk_uebernommen(ergebnis):
    w = ergebnis.werkzeuge[0]
    hand = punkt_verschieben(w.kontur, 0, (w.kontur.punkte[0][0] + 5, w.kontur.punkte[0][1]))
    w_alt = (w.kontur, w.hand)
    try:
        w.kontur, w.hand = hand, pipeline.Handkontur((0.0, 0.0), hand)
        eintrag, _ = eintrag_aus_erkennung(ergebnis, 0)
    finally:
        w.kontur, w.hand = w_alt
    assert eintrag.hand and eintrag.aussen == hand and eintrag.offset_enthalten_mm == 1.0


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def fenster(app, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "verfeinerer", lambda bild, maske, *_args: maske)
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    f.hauptordner_setzen(tmp_path)
    yield f
    f.close()


def _zwei_werkzeuge(fenster, bild):
    fenster.feld_pinsel.setValue(4.0)
    fenster.bild_laden(bild)
    fenster.pinselstrich([(500, 2650)])
    assert len(fenster.ergebnis.werkzeuge) == 2


def test_knopf_und_uebernahme_aus_der_oberflaeche(fenster, beispielbild_kopie):
    assert not fenster.knopf_bibliothek.isEnabled()                            # ohne Bild
    _zwei_werkzeuge(fenster, beispielbild_kopie)
    assert fenster.knopf_bibliothek.isEnabled() and fenster._bibliothek_indizes() == [0, 1]
    fenster.werkzeug_umschalten(1)                                             # nicht im Export: nicht übernommen
    assert fenster._bibliothek_indizes() == [0]
    fenster.werkzeug_auswaehlen(1)                                             # Auswahl geht vor
    assert fenster._bibliothek_indizes() == [1]
    fenster.werkzeug_auswaehlen(None)
    fenster.werkzeug_umschalten(1)

    gespeichert = fenster.in_bibliothek_uebernehmen([0, 1], [Uebernahmeangaben("Messschieber Mahr", "Messzeug"),
                                                             Uebernahmeangaben("", "Sonstiges")])
    assert [e.name for e in gespeichert] == ["Messschieber Mahr", "Messschieber 2"]   # leerer Name: Vorschlag
    assert "Messschieber Mahr" in fenster.statusBar().currentMessage()
    bib = Bibliothek.oeffnen(fenster.bibliotheksordner)
    assert sorted(e.kategorie for e in bib.eintraege.values()) == ["Messzeug", "Sonstiges"]
    geladen = bib.eintrag(gespeichert[0].kennung)
    w = fenster.ergebnis.werkzeuge[0]
    assert geladen.masse == pytest.approx(gespeichert[0].masse, abs=0.01)
    assert geladen.masse[0] == pytest.approx(w.abmessungen.laenge_mm, abs=0.8)   # Offset 0: gleiche Maße bis auf die Toleranz
    assert bild_lesen(geladen.bildpfad) is not None


def test_hand_kontur_aus_dem_feinschliff_bleibt(fenster, beispielbild_kopie):
    fenster.bild_laden(beispielbild_kopie)
    fenster.modus_setzen(Modus.FEINSCHLIFF)
    w = fenster.ergebnis.werkzeuge[0]
    i = int(np.argmax(w.kontur.punkte[:, 0]))
    from werkzeugkontur.geometrie import mm_nach_px
    x, y = mm_nach_px(w.kontur.punkte[i:i + 1], fenster._bild_hoehe())[0]
    fenster.feinschliff_ziehen(i, float(x) + 50, float(y))
    fenster.feinschliff_loslassen()
    hand = fenster.ergebnis.werkzeuge[0].kontur
    [eintrag] = fenster.in_bibliothek_uebernehmen([0])
    assert eintrag.kategorie == OHNE_KATEGORIE and eintrag.hand
    assert Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(eintrag.kennung).aussen == hand
    assert len(kontur_abtasten(eintrag.aussen)) > 10


def test_uebernahme_legt_foto_und_pinselstriche_in_der_ablage_ab(fenster, beispielbild_kopie):
    """Block 110: Das Foto kommt nach Bibliothek/Fotos, `herkunft.bild` steht relativ; die Pinselstriche werden vor
    dem Kopieren gesichert, auch wenn das Foto noch offen ist."""
    from werkzeugkontur.korrektur import Korrektur
    fenster.bild_laden(beispielbild_kopie)
    k = fenster.vorbereitet.korrektur
    k.werkzeug[:4, :4] = 255                                                   # ein Pinselstrich, noch nicht gespeichert
    [e] = fenster.in_bibliothek_uebernehmen([0])
    assert e.herkunft.bild.startswith("Fotos/") and e.herkunft.bild.endswith("/" + beispielbild_kopie.name)
    assert e.fotopfad.read_bytes() == beispielbild_kopie.read_bytes()
    assert Korrektur.dateipfad(e.fotopfad).is_file()
    beispielbild_kopie.unlink()                                                # das Original darf jetzt fehlen
    assert Bibliothek.oeffnen(fenster.bibliotheksordner).eintrag(e.kennung).fotopfad.is_file()


def test_relativer_startpfad_wird_absolut(fenster, beispielbild_kopie, monkeypatch):
    """Block 110, Review: `python -m werkzeugkontur Messschieber.jpeg` liefert einen relativen Pfad."""
    monkeypatch.chdir(beispielbild_kopie.parent)
    fenster.bild_laden(beispielbild_kopie.name)
    assert fenster.vorbereitet.pfad.is_absolute()
    [e] = fenster.in_bibliothek_uebernehmen([0])
    assert e.herkunft.bild.startswith("Fotos/") and e.fotopfad.is_file()
