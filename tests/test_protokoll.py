# SPDX-License-Identifier: GPL-3.0-or-later
"""Protokoll: Logdatei, unbehandelte Fehler, Meldung an die Oberfläche."""

import faulthandler
import sys
import threading

from werkzeugkontur import protokoll


def test_unbehandelter_fehler_landet_im_protokoll(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    meldungen = []
    try:
        pfad = protokoll.einrichten(tmp_path)
        protokoll.meldung_setzen(lambda titel, text: meldungen.append((titel, text)))
        protokoll.schritt("Einsatz", "Drehen")
        try:
            raise ValueError("kaputt")
        except ValueError:
            sys.excepthook(*sys.exc_info())
    finally:
        protokoll.meldung_setzen(None)
        faulthandler.disable()
        from PySide6.QtCore import qInstallMessageHandler
        qInstallMessageHandler(None)
        for h in list(protokoll.log.handlers):
            protokoll.log.removeHandler(h)
            h.close()
    text = pfad.read_text(encoding="utf-8")
    assert "Einsatz: Drehen" in text
    assert "ValueError: kaputt" in text and "Traceback" in text
    assert meldungen and "ValueError: kaputt" in meldungen[0][1]
    assert (tmp_path / protokoll.ABSTURZDATEI).exists()


def test_haengerwaechter_schreibt_stack(tmp_path, monkeypatch):
    import time
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    try:
        protokoll.einrichten(tmp_path)
        protokoll.waechter_starten(None, grenze_s=1)
        app.processEvents()
        time.sleep(1.6)                                  # GUI-Thread blockiert: der Wecker klingelt
    finally:
        protokoll.waechter_stoppen()
        faulthandler.disable()
        from PySide6.QtCore import qInstallMessageHandler
        qInstallMessageHandler(None)
        for h in list(protokoll.log.handlers):
            protokoll.log.removeHandler(h)
            h.close()
        protokoll._absturzdatei.flush()
    text = (tmp_path / protokoll.ABSTURZDATEI).read_text(encoding="utf-8")
    assert "Timeout" in text and "test_haengerwaechter_schreibt_stack" in text
