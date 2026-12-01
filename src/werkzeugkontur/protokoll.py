# SPDX-License-Identifier: GPL-3.0-or-later
"""Protokoll für die Fehlersuche: Logdatei, unbehandelte Fehler und harte Abstürze.

Die Oberfläche läuft über pythonw ohne Konsole, unbehandelte Fehler wären sonst unsichtbar.
Alles landet im Ordner `protokoll` im Projekt:
- passtscho.log: Bedienschritte, Warnungen und Fehler mit Traceback (rotierend, 3 × 1 MB)
- absturz.log: Stack aller Threads bei einem harten Absturz (faulthandler), etwa in Qt oder OpenGL
"""

from __future__ import annotations

import faulthandler
import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

import os


def _standardordner() -> Path:
    """Im Projekt `protokoll/`; als installierte exe (PyInstaller) ist der Programmordner schreibgeschützt,
    dann `%LOCALAPPDATA%\\PasstScho\\protokoll` (bis Block 118 `%LOCALAPPDATA%\\werkzeugkontur\\protokoll`, der
    alte Ordner bleibt liegen)."""
    if getattr(sys, "frozen", False):
        basis = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(basis) / "PasstScho" / "protokoll"
    return Path(__file__).resolve().parents[2] / "protokoll"


ORDNER = _standardordner()
LOGDATEI = "passtscho.log"
ABSTURZDATEI = "absturz.log"

log = logging.getLogger("werkzeugkontur")

_absturzdatei = None        # offen halten, solange das Programm läuft (faulthandler schreibt hinein)
_meldung = None             # Rückruf der Oberfläche für unbehandelte Fehler (Titel, Text)


def einrichten(ordner: Path | None = None) -> Path:
    """Logdatei, Fehler-Hooks und faulthandler einrichten. Liefert den Pfad der Logdatei."""
    global _absturzdatei
    ordner = Path(ordner or ORDNER)
    ordner.mkdir(parents=True, exist_ok=True)
    pfad = ordner / LOGDATEI
    for h in list(log.handlers):
        log.removeHandler(h)
        h.close()
    handler = RotatingFileHandler(pfad, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(threadName)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False

    if _absturzdatei is not None:
        _absturzdatei.close()
    _absturzdatei = open(ordner / ABSTURZDATEI, "a", encoding="utf-8")
    faulthandler.enable(_absturzdatei, all_threads=True)

    sys.excepthook = _unbehandelt
    threading.excepthook = lambda a: _unbehandelt(a.exc_type, a.exc_value, a.exc_traceback, a.thread)
    _qt_meldungen()
    log.info("Start, Python %s, Protokoll %s", sys.version.split()[0], pfad)
    return pfad


HAENGER_S = 10              # so lange darf der GUI-Thread blockieren, bevor der Stack ins absturz.log geht
_waechter = None


def waechter_starten(hauptfenster_eltern=None, grenze_s: int = HAENGER_S) -> None:
    """Hängerwächter: Ein Timer im GUI-Thread stellt alle 2 s den faulthandler-Wecker neu. Blockiert der
    GUI-Thread länger als `grenze_s`, klingelt der Wecker und schreibt den Stack aller Threads ins
    absturz.log, alle `grenze_s` erneut, solange der Hänger dauert."""
    global _waechter
    if _absturzdatei is None:
        return
    from PySide6.QtCore import QTimer

    def neu_stellen() -> None:
        faulthandler.dump_traceback_later(grenze_s, repeat=True, file=_absturzdatei)
    _waechter = QTimer(hauptfenster_eltern)
    _waechter.setInterval(2000)
    _waechter.timeout.connect(neu_stellen)
    _waechter.start()
    neu_stellen()
    log.info("Hängerwächter aktiv, Grenze %d s", grenze_s)


def waechter_stoppen() -> None:
    global _waechter
    if _waechter is not None:
        _waechter.stop()
        _waechter = None
    faulthandler.cancel_dump_traceback_later()


def meldung_setzen(rueckruf) -> None:
    """Die Oberfläche zeigt unbehandelte Fehler damit an (rueckruf(titel, text))."""
    global _meldung
    _meldung = rueckruf


def _unbehandelt(typ, wert, tb, thread=None) -> None:
    if issubclass(typ, KeyboardInterrupt):
        sys.__excepthook__(typ, wert, tb)
        return
    wo = f" im Thread {thread.name}" if thread is not None else ""
    log.error("Unbehandelter Fehler%s", wo, exc_info=(typ, wert, tb))
    for h in log.handlers:
        h.flush()
    if _meldung is not None and thread is None:
        try:
            _meldung("Unerwarteter Fehler",
                     f"{typ.__name__}: {wert}\n\nDas Programm läuft weiter. Details stehen im Protokoll:\n"
                     f"{ORDNER / LOGDATEI}")
        except Exception:               # die Meldung selbst darf nichts mehr kaputt machen
            log.exception("Fehlermeldung konnte nicht angezeigt werden")


def _qt_meldungen() -> None:
    """Warnungen von Qt (z. B. OpenGL, Signale) ebenfalls ins Protokoll."""
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    except ImportError:
        return
    stufen = {QtMsgType.QtDebugMsg: logging.DEBUG, QtMsgType.QtInfoMsg: logging.INFO,
              QtMsgType.QtWarningMsg: logging.WARNING, QtMsgType.QtCriticalMsg: logging.ERROR,
              QtMsgType.QtFatalMsg: logging.CRITICAL}

    def handler(art, _kontext, text) -> None:
        log.log(stufen.get(art, logging.WARNING), "Qt: %s", text)
    qInstallMessageHandler(handler)


def schritt(bereich: str, text: str) -> None:
    """Bedienschritt als Spur für die Fehlersuche."""
    log.info("%s: %s", bereich, text)
