# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 107: Speicherbereinigung nur im Hauptthread, Views ohne Referenzzyklus."""

import gc
import os
import threading
import weakref

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import speicherbereinigung as sp


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class _Zyklus:
    def __init__(self):
        self.ich = self


def test_automatik_in_tests_aus():
    assert not gc.isenabled()


def test_faellige_generation(monkeypatch):
    monkeypatch.setattr(gc, "get_threshold", lambda: (700, 10, 10))
    monkeypatch.setattr(gc, "get_count", lambda: (5, 0, 0))
    assert sp.faellige_generation() is None
    monkeypatch.setattr(gc, "get_count", lambda: (701, 3, 0))
    assert sp.faellige_generation() == 0
    monkeypatch.setattr(gc, "get_count", lambda: (701, 11, 4))
    assert sp.faellige_generation() == 1
    monkeypatch.setattr(gc, "get_count", lambda: (701, 11, 11))
    assert sp.faellige_generation() == 2


def test_nebenthread_sammelt_nicht():
    z = _Zyklus()
    ref = weakref.ref(z)
    del z
    ergebnis = []
    for _ in range(3000):                       # weit über jede Schwelle, auch im Nebenthread
        _Zyklus()
    t = threading.Thread(target=lambda: ergebnis.append(sp.faellig_sammeln()))
    t.start()
    t.join()
    assert ergebnis == [0] and ref() is not None
    assert sp.faellig_sammeln() > 0 and ref() is None    # im Hauptthread schon


def test_rechts_ziehen_haelt_view_nicht_fest(app):
    """Ohne Zyklus View ↔ RechtsZiehen verschwindet die View sofort mit dem letzten Verweis, nicht erst bei einer
    Speicherbereinigung, die in einem beliebigen Thread laufen könnte."""
    from werkzeugkontur.gui_einsatz import Draufsicht
    v = Draufsicht()
    ref = weakref.ref(v)
    assert v._rechts_ziehen.view is v
    del v
    assert ref() is None
