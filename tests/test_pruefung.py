# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 21: Prüfmittel (Overlays, Basislinie, Bericht)."""

import numpy as np
import pytest

from werkzeugkontur import pruefung
from werkzeugkontur.entzerrung import Referenz


@pytest.fixture(scope="module")
def lauf(beispielbild_pfad):
    return pruefung.durchlauf(beispielbild_pfad, Referenz.A4, "fein")


def test_uebersichtsbild_form(lauf):
    assert pruefung.uebersichtsbild(lauf[1], None, 0.5).shape == (1485, 1050, 3)


def test_detailbilder(lauf):
    bilder = pruefung.detailbilder(lauf[1], None)
    assert len(bilder) >= 1
    name, bild = bilder[0]
    assert name == "W1" and bild.ndim == 3 and bild.shape[2] == 3


def test_json_roundtrip(tmp_path, lauf):
    pfad = tmp_path / "x.konturen.json"
    assert pruefung.konturen_laden(pfad) is None
    pruefung.konturen_speichern(lauf[1], pfad)
    geladen = pruefung.konturen_laden(pfad)
    assert len(geladen) == len(lauf[1].werkzeuge)
    w = lauf[1].werkzeuge[0]
    assert np.allclose(np.array(geladen[0]["roh_mm"]), w.roh_mm, atol=0.01)
    assert abs(geladen[0]["laenge_mm"] - w.abmessungen.laenge_mm) < 0.01
    assert geladen[0]["segmente"] == len(w.kontur.segmente)


def test_bericht(lauf):
    v, e, zeiten = lauf
    text = pruefung.bericht("Messschieber", e, None, zeiten)
    assert "Messschieber" in text and "238" in text
    assert "Stufe fein" in text and "feinabgleich" in text      # Block 23: Stufe und Laufzeit getrennt
    assert "Nachzug 0." in text and "nachzug" in text            # Block 24: Verschiebung und Laufzeit
    assert "Darstellung geometrie" in text and "Geraden" in text and "vereinfachen" in text   # Block 25
    assert "schneidet sich selbst" not in text                    # Zacke nach GrabCut entfernt (Block 25)
    alt = [{"roh_mm": e.werkzeuge[0].roh_mm.tolist(), "laenge_mm": 238.0, "breite_mm": 76.0, "segmente": 1}]
    assert "Hausdorff 0.00 mm" in pruefung.bericht("Messschieber", e, alt, zeiten)


def test_hausdorff_gegen_sich_selbst(lauf):
    k = lauf[1].werkzeuge[0].roh_mm
    assert pruefung.hausdorff(k, k) == 0.0
    assert abs(pruefung.hausdorff(k, k + [1.0, 0.0]) - 1.0) < 0.2


def test_hinweisbild(lauf):
    assert pruefung.hinweisbild(lauf[0]).shape == (2970, 2100, 3)


def test_messschieber_ohne_selbstschnitt(lauf):
    # Block 24 hinterließ eine 1 px breite Zacke der GrabCut-Maske, die fertige Kontur schnitt sich dort.
    from werkzeugkontur.geometrie import Darstellung, kontur_abtasten, selbstschnitte, vereinfachen
    w = lauf[1].werkzeuge[0]
    assert not selbstschnitte(kontur_abtasten(w.kontur))
    assert not selbstschnitte(vereinfachen(w.roh_mm, 0.2, Darstellung.POLYGON).punkte)


def test_durchlauf_polygon(beispielbild_pfad):
    _, e, _ = pruefung.durchlauf(beispielbild_pfad, Referenz.A4, "grob", "polygon")
    text = pruefung.bericht("Messschieber", e, None, {})
    assert "Darstellung polygon" in text and "Geraden" not in text
