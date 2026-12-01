# SPDX-License-Identifier: GPL-3.0-or-later
"""Wache gegen modale Dialoge in Tests (conftest `_dialog_wache`, 01.12.2026)."""

import pytest

QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_statische_meldung_kehrt_sofort_zurueck(app, erwartete_dialoge):
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    assert QMessageBox.warning(None, "Titel", "Text") == QMessageBox.StandardButton.Ok
    assert QMessageBox.question(None, "Frage", "Wirklich?") == QMessageBox.StandardButton.Cancel
    assert QFileDialog.getOpenFileName(None, "Öffnen") == ("", "")
    assert erwartete_dialoge == ["QMessageBox.warning: Titel – Text", "QMessageBox.question: Frage – Wirklich?",
                                 "QFileDialog.getOpenFileName: Öffnen"]


def test_exec_mit_schliessendem_timer_bleibt_unbemerkt(app, _dialog_wache):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog
    d = QDialog()
    QTimer.singleShot(0, d.accept)
    assert d.exec() == QDialog.DialogCode.Accepted
    assert _dialog_wache == []


def test_haengendes_exec_wird_abgebrochen(app, erwartete_dialoge, monkeypatch):
    import conftest
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(conftest, "DIALOG_WACHE_MS", 50)
    box = QMessageBox(QMessageBox.Icon.Warning, "Hängt", "Niemand klickt")
    box.exec()
    assert erwartete_dialoge and "Hängt – Niemand klickt" in erwartete_dialoge[0]
