# SPDX-License-Identifier: GPL-3.0-or-later
"""Selbstaktualisierung (Suite S82, Block 75): beobachtet Bibliothek/, Einsätze/ und Schubladen/ im Hauptordner.

Ein `QFileSystemWatcher` sieht den Hauptordner (die Unterordner entstehen erst beim ersten Schreiben), die drei
Unterordner und in der Bibliothek jeden Werkzeugordner. Unter Windows meldet ein Ordner auch geänderte Dateien darin.
Meldungen werden je Bereich 300 ms entprellt. Die gemeinsame Bibliothek (S76) hat keinen eigenen Ordner, sie ist
`Bibliothek/` des Hauptordners.

Eigene Schreibvorgänge lösen kein zweites Neuladen aus: Je Bereich merkt sich der Beobachter einen Fingerabdruck
(Name, Änderungszeit und Größe aller Dateien). Nach einer eigenen Änderung ruft das Hauptfenster `merken(bereich)`;
stimmt der Fingerabdruck nach dem Entprellen damit überein, passiert nichts. Rutscht eine eigene Änderung durch, kostet
das höchstens ein Neuladen, das selbst nichts schreibt; eine Schleife entsteht nicht.

Das exakte Modell eines Einsatzes (STEP neben der JSON, Block 84) schreibt der Designer auch nach dem Speichern, sobald
der Hintergrund fertig ist. Dateien mit den Endungen in `UEBERGANGEN` zählen deshalb nicht zum Fingerabdruck: Die
Listen zeigen sie nicht, und ein Neuladen deswegen wäre unnötig.

`AKTIV` schaltet das Beobachten ab (die Testumgebung tut das, nur die Tests der Selbstaktualisierung schalten es an).
"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from .ablage import Ablage

AKTIV = True
ENTPRELLEN_MS = 300
BIBLIOTHEK, EINSAETZE, SCHUBLADEN = "bibliothek", "einsaetze", "schubladen"
BEREICHE = (BIBLIOTHEK, EINSAETZE, SCHUBLADEN)
UEBERGANGEN = (".step", ".step.neu")     # exaktes Modell neben der JSON und seine Zwischendatei


def fingerabdruck(ordner: Path, tiefe: int = 1) -> frozenset:
    """Name, Änderungszeit und Größe aller Dateien im Ordner und `tiefe` Ebenen darunter; leer, wenn es ihn nicht gibt."""
    teile = set()

    def gehen(o: str, rest: int) -> None:
        try:
            with os.scandir(o) as eintraege:
                for e in eintraege:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            teile.add((e.path, "ordner"))
                            if rest > 0:
                                gehen(e.path, rest - 1)
                        elif not e.name.lower().endswith(UEBERGANGEN):
                            st = e.stat()
                            teile.add((e.path, st.st_mtime_ns, st.st_size))
                    except OSError:
                        continue
        except OSError:
            pass
    gehen(str(ordner), tiefe)
    return frozenset(teile)


class AblageBeobachter(QObject):
    """Meldet je Bereich `geaendert(bereich)`, wenn sich dort von außen etwas geändert hat."""

    geaendert = Signal(str)

    def __init__(self, ablage: Ablage | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.ablage: Ablage | None = None
        self.watcher: QFileSystemWatcher | None = None
        self._stand: dict[str, frozenset] = {}
        self._offen: set[str] = set()
        self.zeitgeber = QTimer(self)
        self.zeitgeber.setSingleShot(True)
        self.zeitgeber.setInterval(ENTPRELLEN_MS)
        self.zeitgeber.timeout.connect(self._pruefen)
        if ablage is not None:
            self.ablage_setzen(ablage)

    # Pfade

    def ordner(self, bereich: str) -> Path | None:
        if self.ablage is None:
            return None
        return {BIBLIOTHEK: self.ablage.bibliothek, EINSAETZE: self.ablage.einsaetze,
                SCHUBLADEN: self.ablage.schubladen}[bereich]

    def _soll_pfade(self) -> list[str]:
        """Hauptordner, die drei Bereiche und die Werkzeugordner der Bibliothek, soweit vorhanden."""
        if self.ablage is None:
            return []
        pfade = [self.ablage.hauptordner, *(self.ordner(b) for b in BEREICHE)]
        try:
            with os.scandir(self.ablage.bibliothek) as eintraege:
                pfade += [Path(e.path) for e in eintraege if e.is_dir(follow_symlinks=False)]
        except OSError:
            pass
        return [str(p) for p in pfade if p.is_dir()]

    def _pfade_abgleichen(self) -> None:
        if self.watcher is None:
            return
        soll = {os.path.normcase(os.path.normpath(p)): p for p in self._soll_pfade()}
        ist = {os.path.normcase(os.path.normpath(p)): p for p in self.watcher.directories()}
        weg = [p for k, p in ist.items() if k not in soll]
        neu = [p for k, p in soll.items() if k not in ist]
        if weg:
            self.watcher.removePaths(weg)
        if neu:
            self.watcher.addPaths(neu)

    def pfade(self) -> list[str]:
        """Beobachtete Ordner, für Tests."""
        return list(self.watcher.directories()) if self.watcher is not None else []

    # Steuerung

    def ablage_setzen(self, ablage: Ablage | None) -> None:
        """Anderer Hauptordner (Optionen): alte Pfade weg, neue beobachten, Fingerabdrücke neu."""
        if self.watcher is not None:
            alt = self.watcher.directories()
            if alt:
                self.watcher.removePaths(alt)
        self.ablage = ablage
        self._offen.clear()
        self.zeitgeber.stop()
        if ablage is None or not AKTIV:
            return
        if self.watcher is None:
            self.watcher = QFileSystemWatcher(self)
            self.watcher.directoryChanged.connect(self._meldung)
            self.watcher.fileChanged.connect(self._meldung)
        for b in BEREICHE:
            self.merken(b)
        self._pfade_abgleichen()

    def merken(self, bereich: str) -> None:
        """Nach einer eigenen Änderung: den jetzigen Stand als bekannt merken."""
        ordner = self.ordner(bereich)
        if ordner is not None:
            self._stand[bereich] = fingerabdruck(ordner, 1 if bereich == BIBLIOTHEK else 0)

    def _bereich(self, pfad: str) -> list[str]:
        """Bereiche, die eine Meldung für `pfad` betreffen kann. Der Hauptordner selbst: alle (ein Bereich entstand)."""
        if self.ablage is None:
            return []
        p = os.path.normcase(os.path.normpath(pfad))
        for b in BEREICHE:
            o = os.path.normcase(os.path.normpath(str(self.ordner(b))))
            if p == o or p.startswith(o + os.sep):
                return [b]
        return list(BEREICHE)

    def _meldung(self, pfad: str) -> None:
        self._offen.update(self._bereich(pfad))
        self.zeitgeber.start()                  # entprellen: jede neue Meldung schiebt die Prüfung hinaus

    def _pruefen(self) -> None:
        """Nach dem Entprellen: Pfade abgleichen (neue Werkzeugordner) und nur geänderte Bereiche melden."""
        offen, self._offen = self._offen, set()
        self._pfade_abgleichen()
        for b in BEREICHE:
            if b not in offen:
                continue
            ordner = self.ordner(b)
            if ordner is None:
                continue
            jetzt = fingerabdruck(ordner, 1 if b == BIBLIOTHEK else 0)
            if jetzt == self._stand.get(b):
                continue                        # eigene Änderung oder nichts Wesentliches
            self._stand[b] = jetzt
            self.geaendert.emit(b)
            self.merken(b)                      # was beim Neuladen geschrieben wurde, gehört dazu
