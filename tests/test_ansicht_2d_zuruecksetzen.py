# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 108: „Ansicht zurücksetzen“ auch über der Draufsicht des Einsatzes."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from werkzeugkontur import gui_ansicht as ga
from werkzeugkontur.gui import Hauptfenster


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_knopf_passt_draufsicht_wieder_ein(app, tmp_path):
    f = Hauptfenster(einstellungsdatei=tmp_path / "einstellungen.json")
    try:
        a = f.einsatz_ansicht
        v = a.draufsicht
        v.resize(600, 400)
        v.einpassen()
        mitte = v.mapToScene(v.viewport().rect().center())
        massstab = v.transform().m11()
        ga.zoomen(v, 2.0, v.viewport().rect().topLeft())
        assert ga.vom_benutzer_bewegt(v)
        assert v.transform().m11() == pytest.approx(2 * massstab)

        a.knopf_ansicht_2d.click()

        assert not ga.vom_benutzer_bewegt(v)
        assert v.transform().m11() == pytest.approx(massstab)
        neu = v.mapToScene(v.viewport().rect().center())
        assert abs(neu.x() - mitte.x()) < 1 and abs(neu.y() - mitte.y()) < 1
        assert a.knopf_ansicht_2d.text() == "Ansicht zurücksetzen"
    finally:
        f.close()
        f.deleteLater()
