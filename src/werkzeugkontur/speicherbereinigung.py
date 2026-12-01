# SPDX-License-Identifier: GPL-3.0-or-later
"""Zyklische Speicherbereinigung nur im GUI-Thread (Block 107).

Python sammelt Referenzzyklen in dem Thread, der gerade Objekte anlegt und dabei die Schwelle überschreitet. Das
kann ein Rechen-Thread sein (3D-Vorschau, Prozess-Pool, 3D-Maus). Liegt in so einem Zyklus ein Qt-Objekt, etwa ein
Fenster ohne Eltern, wird es in diesem fremden Thread zerstört, während der GUI-Thread es noch benutzt. Folge:
Heap-Korruption (Windows-Fehler 0xc0000374), selten und an zufälliger Stelle.

Deshalb bleibt die automatische Bereinigung aus. `faellig_sammeln()` prüft dieselben Schwellen wie Python selbst und
sammelt die fällige Generation, aufgerufen aus dem GUI-Thread: im Programm über einen QTimer, in den Tests nach
jedem Test (conftest.py).
"""

from __future__ import annotations

import gc
import threading

INTERVALL_MS = 500


def faellige_generation() -> int | None:
    """Älteste Generation, deren Schwelle überschritten ist (wie Pythons eigene Regel), sonst None."""
    zaehler, schwellen = gc.get_count(), gc.get_threshold()
    generation = None
    for g in range(3):
        if schwellen[g] and zaehler[g] > schwellen[g]:
            generation = g
        else:
            break
    return generation


def faellig_sammeln() -> int:
    """Fällige Generation sammeln; nur im Hauptthread. Liefert die Zahl gefundener unerreichbarer Objekte."""
    if threading.current_thread() is not threading.main_thread():
        return 0
    generation = faellige_generation()
    return gc.collect(generation) if generation is not None else 0


def automatik_aus() -> None:
    """Automatische Bereinigung abschalten; ab jetzt sammelt nur noch `faellig_sammeln()`."""
    gc.disable()


def einrichten(eltern):
    """Im Programm: Automatik aus, QTimer am Objekt `eltern` (GUI-Thread) sammelt regelmäßig. Liefert den Timer."""
    from PySide6.QtCore import QTimer
    automatik_aus()
    zeitgeber = QTimer(eltern)
    zeitgeber.setInterval(INTERVALL_MS)
    zeitgeber.timeout.connect(faellig_sammeln)
    zeitgeber.start()
    return zeitgeber
