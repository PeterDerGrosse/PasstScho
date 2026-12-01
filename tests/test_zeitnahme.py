# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 82: Zeitnehmer für die Rechenphasen der 3D-Vorschau."""

import time

import pytest

from werkzeugkontur import zeitnahme as zn


@pytest.fixture(autouse=True)
def _sauber():
    vorher = zn.ist_an()
    zn.zuruecksetzen()
    yield
    zn.einschalten(vorher)
    zn.zuruecksetzen()


def test_aus_sammelt_nichts():
    zn.einschalten(False)
    with zn.phase("bin"):
        with zn.phase("innen"):
            pass
    assert zn.summen() == {} and zn.anzahlen() == {}


def test_an_summiert_je_phase_und_verschachtelt():
    zn.einschalten(True)
    for _ in range(2):
        with zn.phase("fase"):
            with zn.phase("wandtiefe"):
                time.sleep(0.01)
    with zn.phase("bin"):
        pass
    summen = zn.summen()
    assert set(summen) == {"fase", "fase/wandtiefe", "bin"}
    assert summen["fase/wandtiefe"] >= 0.02 and summen["fase"] >= summen["fase/wandtiefe"]
    assert zn.anzahlen() == {"fase": 2, "fase/wandtiefe": 2, "bin": 1}
    zn.zuruecksetzen()
    assert zn.summen() == {}


def test_ausnahme_zaehlt_mit_und_haelt_den_pfad_sauber():
    zn.einschalten(True)
    with pytest.raises(ValueError):
        with zn.phase("a"):
            raise ValueError("x")
    with zn.phase("b"):
        pass
    assert set(zn.summen()) == {"a", "b"}


def test_vorschau_netz_liefert_phasen_nur_wenn_an():
    from werkzeugkontur import einsatz as ez
    from werkzeugkontur import einsatzmodell as em
    from werkzeugkontur.bibliothek import Eintrag
    from werkzeugkontur.geometrie import Kontur, Segment
    p = [(0.0, 0.0), (30.0, 0.0), (30.0, 12.0), (0.0, 12.0)]
    bib = {"stab": Eintrag("Stab", Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)]), hoehe_mm=5.0,
                           kennung="stab")}
    e = em.Einsatz(breite=1, tiefe=1, groesse_automatisch=False, werkzeuge=[em.Platzierung("stab", 0.0, 6.0)])
    zn.einschalten(False)
    ez.vorschau_netz(e, bib)
    assert zn.summen() == {}
    zn.einschalten(True)
    ez.vorschau_netz(e, bib)
    namen = set(zn.summen())
    assert {"bin", "taschen", "fase", "is_valid", "tesselierung", "vorbereitung"} <= namen
