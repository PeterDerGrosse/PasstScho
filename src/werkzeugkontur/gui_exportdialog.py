# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemeinsamer Export-Dialog der Suite (Block 113): ein Knopf „Exportieren …“ je Seite, dahinter dieser Dialog.

Die Seite gibt die möglichen Formate (`Format`), optionale Häkchen (`Option`), ein Ziel (Ordner und Basisname als
ein `Path`) und ein dict zum Merken mit. Der Dialog zeigt je Format ein Häkchen, bei einer exklusiven Gruppe
Radioknöpfe (genau eines, z. B. STL/3MF/STEP der Grundplatten), Ordner und Basisname, die Liste der entstehenden
Dateien und eine Warnung, wenn davon schon welche da sind. Er schreibt nichts und legt keinen Ordner an; das Ergebnis
ist eine `ExportWahl`, geschrieben wird in der Seite.

Gemerkt wird je `merk_schluessel` im übergebenen dict (Einstellungen oder `extra` der Seite), nur beim Exportieren
und nur JSON-taugliche Werte: `{"formate": [...], "ordner": "...", "optionen": {...}}`. Unbekannte Schlüssel
fallen beim Lesen weg; bleibt kein Format übrig oder passt eine exklusive Gruppe nicht, gelten die Standards.

Einstieg für die Seiten ist `export_fragen(...)`; Tests ersetzen die Funktion (wie `stand_dialog` in
`gui_einsatz`) oder bedienen `ExportDialog` direkt ohne `exec()`.
"""

from __future__ import annotations

import re
import weakref
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from . import kacheln as ka
from . import sprache
from .sprache import tx
from .stil import FARBEN, HOEHE_BEDIENELEMENT

UNGUELTIGE_ZEICHEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
UNGUELTIG_IM_ORDNER = re.compile(r'[<>:"|?*\x00-\x1f]')      # hinter dem Laufwerk; Trenner sind erlaubt
VORSCHAU_MAX = 8                 # so viele Dateinamen stehen in der Liste, der Rest als „… und n weitere“


@dataclass(frozen=True)
class Format:
    """Ein Exportformat. `endung` wird an den Basisnamen gehängt (mit Punkt, auch mit Zusatz wie „_1zu1.pdf“).
    `gruppe`: Überschrift, unter der das Format steht. `exklusiv_gruppe`: Formate mit gleichem Wert schließen sich
    aus (Radioknöpfe, genau eines gewählt)."""
    schluessel: str
    name: str
    endung: str
    standard_an: bool = True
    hinweis: str = ""
    gruppe: str | None = None
    exklusiv_gruppe: str | None = None


@dataclass(frozen=True)
class Option:
    """Zusätzliches Häkchen unter den Formaten. `braucht`: Schlüssel eines Formats; ist es nicht gewählt, ist die
    Option gesperrt und gilt als aus (z. B. Slicer nur mit 3MF)."""
    schluessel: str
    text: str
    standard: bool = False
    braucht: str | None = None
    hinweis: str = ""


@dataclass
class ExportWahl:
    """Ergebnis des Dialogs. `formate` sind Schlüssel, `reihenfolge` dieselben in der Reihenfolge der Formatliste."""
    formate: set[str]
    ordner: Path
    name: str
    optionen: dict[str, bool] = field(default_factory=dict)
    endungen: dict[str, str] = field(default_factory=dict)
    reihenfolge: list[str] = field(default_factory=list)

    def pfad(self, schluessel: str) -> Path:
        """Zielpfad eines Formats: Ordner / (Basisname + Endung). Ohne `with_suffix`, damit ein Punkt im Namen
        bleibt."""
        return self.ordner / f"{self.name}{self.endungen.get(schluessel, '.' + schluessel)}"

    def pfade(self) -> list[Path]:
        return [self.pfad(s) for s in (self.reihenfolge or sorted(self.formate))]


# Formatlisten der vier Seiten (Vorschlag, Standards wie das heutige Verhalten). Die Listen enthalten Texte und
# entstehen deshalb erst beim ersten Zugriff in der aktiven Sprache (Block 123): `FORMATE_EINSATZ` usw. bleiben als
# Namen des Moduls erreichbar (`__getattr__` unten), einmal gebaut ist es je Sprache dasselbe Tupel.

def _formate_erfassung() -> tuple[Format, ...]:
    return (
        Format("dxf", "DXF", ".dxf", True, tx("exportdialog.hinweis.erfassung_dxf")),
        Format("svg", "SVG", ".svg", False, tx("exportdialog.hinweis.erfassung_svg")),
    )


def _formate_kontur() -> tuple[Format, ...]:
    ebenen = tx("exportdialog.hinweis.kontur_ebenen")
    return (
        Format("dxf", "DXF", ".dxf", True, ebenen),
        Format("svg", "SVG", ".svg", True, ebenen),
    )


def _formate_einsatz() -> tuple[Format, ...]:
    modell, zeichnung = tx("exportdialog.gruppe.modell"), tx("exportdialog.gruppe.zeichnung")
    draufsicht = tx("exportdialog.hinweis.draufsicht")
    return (
        Format("stl", "STL", ".stl", True, tx("exportdialog.hinweis.stl"), modell),
        Format("3mf", "3MF", ".3mf", True, tx("exportdialog.hinweis.3mf"), modell),
        Format("step", "STEP", ".step", True, tx("exportdialog.hinweis.step"), modell),
        Format("dxf", "DXF", ".dxf", True, draufsicht, zeichnung),
        Format("svg", "SVG", ".svg", True, draufsicht, zeichnung),
        Format("pdf", tx("exportdialog.format.pdf"), "_1zu1.pdf", False, tx("exportdialog.hinweis.pdf"), zeichnung),
        Format("json", tx("exportdialog.format.einsatz_datei"), ".json", False, tx("exportdialog.hinweis.json"),
               tx("exportdialog.gruppe.einsatz_datei")),
    )


def _option_slicer() -> Option:
    return Option("slicer", tx("exportdialog.option.slicer"), True, braucht="3mf",
                  hinweis=tx("exportdialog.option.slicer_hinweis"))


def _grundplatte_hinweise() -> dict[str, str]:
    return {"stl": tx("exportdialog.hinweis.grundplatte_stl"), "3mf": tx("exportdialog.hinweis.grundplatte_3mf"),
            "step": tx("exportdialog.hinweis.grundplatte_step")}


def _formate_grundplatte() -> tuple[Format, ...]:
    hinweise = _grundplatte_hinweise()
    return tuple(
        Format(f, ka.FORMAT_NAMEN.get(f, f.upper()), f".{f}", i == 0, hinweise.get(f, ""),
               tx("exportdialog.gruppe.kachel"), exklusiv_gruppe="kachel")
        for i, f in enumerate(ka.FORMATE)
    )


_FABRIKEN: dict[str, Callable[[], object]] = {
    "FORMATE_ERFASSUNG": _formate_erfassung,
    "FORMATE_KONTUR": _formate_kontur,
    "FORMATE_EINSATZ": _formate_einsatz,
    "OPTION_SLICER": _option_slicer,
    "OPTIONEN_EINSATZ": lambda: (__getattr__("OPTION_SLICER"),),
    "FORMATE_GRUNDPLATTE": _formate_grundplatte,
    "_GRUNDPLATTE_HINWEISE": _grundplatte_hinweise,
}
_GEBAUT: dict[tuple, object] = {}


def __getattr__(name: str):
    """`FORMATE_*`, `OPTION_SLICER`, `OPTIONEN_EINSATZ` und `_GRUNDPLATTE_HINWEISE` in der aktiven Sprache, je
    Sprache und Tabellenstand einmal gebaut (Vergleiche mit `is` bleiben gültig; `sprache.neu_laden` oder ein
    Sprachwechsel bauen neu)."""
    fabrik = _FABRIKEN.get(name)
    if fabrik is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    schluessel = (name, *sprache.stand())
    if schluessel not in _GEBAUT:
        _GEBAUT[schluessel] = fabrik()
    return _GEBAUT[schluessel]


def grundplatten_dateien(namen: Callable[[ExportWahl], list[str]]) -> Callable[[ExportWahl], list[Path]]:
    """`dateien` für den Dialog der Grundplatten. `namen(wahl)` liefert die Dateinamen aller Kacheln, mit
    `wahl.name` als Präfix `vorne` und dem einen gewählten Format, z. B.
    `[ka.dateiname(wahl.name, k, next(iter(wahl.formate))) for k in kachelung.kacheln]`. Dazu kommt die Druckliste
    `{vorne}_Druckliste.csv` (fester deutscher Name, `ka.druckliste_name`) wie in `ka.exportieren`. Ohne Kacheln bleibt die Liste leer (Export gesperrt)."""
    def dateien(wahl: ExportWahl) -> list[Path]:
        kacheln = list(namen(wahl))
        if not kacheln:
            return []
        return [wahl.ordner / n for n in [*kacheln, f"{wahl.name}_{ka.druckliste_name()}"]]
    return dateien


EINLAGEN_FORMATE = ("stl", "3mf", "step")     # Formate mit zweiter Datei für Einlagen und Labels (S102)


def einsatz_dateien(wahl: ExportWahl) -> list[Path]:
    """`dateien` für den Export eines Einsatzes mit Einlagen oder Labels (Block 131): je gewähltem STL, 3MF und STEP
    gleich dahinter `<name>_einlagen.<format>` (`drucken.einlagen_pfad`)."""
    from .drucken import einlagen_pfad
    erg = []
    for s in (wahl.reihenfolge or sorted(wahl.formate)):
        erg.append(wahl.pfad(s))
        if s in EINLAGEN_FORMATE:
            erg.append(einlagen_pfad(wahl.pfad(s)))
    return erg


def _ordner_dialog(parent: QWidget, titel: str, start: Path) -> Path | None:
    ordner = QFileDialog.getExistingDirectory(parent, titel, str(start))
    return Path(ordner) if ordner else None


def _vorhandener_elternordner(pfad: Path) -> Path:
    for p in (pfad, *pfad.parents):
        if p.is_dir():
            return p
    return Path.home()


class ExportDialog(QDialog):
    """Formate wählen, Ziel festlegen, Dateien ansehen. `wahl()` liefert die aktuelle Auswahl, `exec()` Accepted
    beim Exportieren; dann ist sie im Merker abgelegt.

    `ziel`: Ordner und Basisname, z. B. `Einsaetze/Ratsche 3x2x4` (keine Endung). `merker`: dict der Seite, in dem
    unter `merk_schluessel` gemerkt wird; None merkt nichts. `ordner_merken`: True nimmt den zuletzt gewählten
    Ordner statt `ziel.parent`, wenn es ihn noch gibt. `dateien`: eigene Dateiliste für Vorschau und
    Überschreib-Warnung (Grundplatten); Standard je Format `wahl.pfad`. `pruefen`: liefert einen Grund, warum
    nicht exportiert werden kann (z. B. Ordner Einsätze), oder None. `formate_start`, `optionen_start`: Anfangswahl
    aus einer Einstellung der Seite, mit Vorrang vor dem Merker (Zurückschreiben macht die Seite). `hinweise`: Sätze,
    die unter den Formaten stehen, etwa die Druckpause für eingedruckte Magnete (Block 146)."""

    def __init__(self, parent: QWidget | None, titel: str, formate: Iterable[Format], ziel: Path,
                 optionen: Iterable[Option] = (), merk_schluessel: str = "", merker: dict | None = None,
                 ordner_merken: bool = True, dateien: Callable[[ExportWahl], list[Path]] | None = None,
                 pruefen: Callable[[ExportWahl], str | None] | None = None,
                 formate_start: set[str] | None = None, optionen_start: dict[str, bool] | None = None,
                 hinweise: Iterable[str] = ()) -> None:
        super().__init__(parent)
        self.formate = tuple(formate)
        self.optionen = tuple(optionen)
        if not self.formate:
            raise ValueError("Der Export-Dialog braucht mindestens ein Format.")
        self.merk_schluessel = merk_schluessel
        self.merker = merker
        self._dateien = dateien
        self._pruefen = pruefen
        self.ordner_abfrage: Callable[[QWidget, str, Path], Path | None] = _ordner_dialog   # austauschbar (Tests)
        self.setWindowTitle(titel)
        self.setObjectName("exportdialog")
        self.setMinimumWidth(620)
        self.setStyleSheet(_zusatzstil())

        gemerkt = self._gemerkt()
        ordner = Path(ziel).parent
        gemerkter_ordner = gemerkt.get("ordner")
        if ordner_merken and isinstance(gemerkter_ordner, str) and gemerkter_ordner.strip():
            try:
                if Path(gemerkter_ordner).is_dir():
                    ordner = Path(gemerkter_ordner)
            except (OSError, ValueError):
                pass
        an = self._anfangswahl(list(formate_start) if formate_start is not None else gemerkt.get("formate"))

        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(20, 20, 20, 16)
        spalte.setSpacing(12)

        # Formate
        self.haekchen: dict[str, QCheckBox | QRadioButton] = {}
        self._exklusiv: dict[str, QButtonGroup] = {}
        karte, raster = self._karte()
        zeile = 0
        letzte_gruppe: object = object()
        for f in self.formate:
            if f.gruppe != letzte_gruppe:
                kopf = QLabel(f.gruppe or tx("exportdialog.gruppe.formate"))
                kopf.setProperty("rolle", "ueberschrift")
                if zeile:
                    raster.setRowMinimumHeight(zeile, 6)
                    zeile += 1
                raster.addWidget(kopf, zeile, 0, 1, 2)
                zeile += 1
                letzte_gruppe = f.gruppe
            if f.exklusiv_gruppe:
                knopf = QRadioButton(f.name)
                gruppe = self._exklusiv.get(f.exklusiv_gruppe)
                if gruppe is None:
                    gruppe = self._exklusiv[f.exklusiv_gruppe] = QButtonGroup(self)
                    gruppe.setExclusive(True)
                gruppe.addButton(knopf)
            else:
                knopf = QCheckBox(f.name)
            knopf.setProperty("rolle", "stark")
            knopf.setObjectName(f"format_{f.schluessel}")
            knopf.setChecked(f.schluessel in an)
            knopf.setToolTip(f.hinweis)
            knopf.toggled.connect(self._aktualisieren)
            self.haekchen[f.schluessel] = knopf
            raster.addWidget(knopf, zeile, 0)
            if f.hinweis:
                h = QLabel(f.hinweis)
                h.setProperty("rolle", "gedaempft")
                raster.addWidget(h, zeile, 1)
            zeile += 1
        raster.setColumnStretch(1, 1)
        spalte.addWidget(karte)

        # Optionen
        self.option_haekchen: dict[str, QCheckBox] = {}
        if self.optionen:
            werte = gemerkt.get("optionen") if isinstance(gemerkt.get("optionen"), dict) else {}
            if optionen_start is not None:
                werte = {**werte, **optionen_start}
            for o in self.optionen:
                k = QCheckBox(o.text)
                k.setObjectName(f"option_{o.schluessel}")
                wert = werte.get(o.schluessel)
                k.setChecked(wert if isinstance(wert, bool) else o.standard)
                k.setToolTip(o.hinweis)
                k.toggled.connect(self._aktualisieren)
                self.option_haekchen[o.schluessel] = k
                spalte.addWidget(k)

        # Hinweise der Seite (Block 146: Druckpause bei eingedruckten Magneten)
        self.label_hinweise: list[QLabel] = []
        for text in hinweise:
            if not text:
                continue
            h = QLabel(text)
            h.setObjectName("exporthinweis")
            h.setProperty("rolle", "warnung")
            h.setWordWrap(True)
            h.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.label_hinweise.append(h)
            spalte.addWidget(h)

        # Ziel
        karte, raster = self._karte()
        kopf = QLabel(tx("exportdialog.gruppe.ziel"))
        kopf.setProperty("rolle", "ueberschrift")
        raster.addWidget(kopf, 0, 0, 1, 3)
        raster.addWidget(self._beschriftung(tx("exportdialog.feld.ordner")), 1, 0)
        self.feld_ordner = QLineEdit(str(ordner))
        self.feld_ordner.setAccessibleName(tx("exportdialog.feld.ordner_zugang"))
        self.feld_ordner.textChanged.connect(self._aktualisieren)
        raster.addWidget(self.feld_ordner, 1, 1)
        self.knopf_ordner = QPushButton(tx("exportdialog.knopf.ordner_waehlen"))
        self.knopf_ordner.setAutoDefault(False)
        self.knopf_ordner.clicked.connect(self.ordner_waehlen)
        raster.addWidget(self.knopf_ordner, 1, 2)
        raster.addWidget(self._beschriftung(tx("exportdialog.feld.name")), 2, 0)
        self.feld_name = QLineEdit(Path(ziel).name)
        self.feld_name.setAccessibleName(tx("exportdialog.feld.name_zugang"))
        self.feld_name.textChanged.connect(self._aktualisieren)
        raster.addWidget(self.feld_name, 2, 1, 1, 2)
        raster.setColumnStretch(1, 1)
        kopf = QLabel(tx("exportdialog.gruppe.es_entstehen"))
        kopf.setProperty("rolle", "ueberschrift")
        raster.setRowMinimumHeight(3, 4)
        raster.addWidget(kopf, 4, 0, 1, 3)
        self.label_dateien = QLabel()
        self.label_dateien.setObjectName("exportdateien")
        self.label_dateien.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.label_dateien.setWordWrap(True)
        raster.addWidget(self.label_dateien, 5, 0, 1, 3)
        self.label_warnung = QLabel()
        self.label_warnung.setProperty("rolle", "warnung")
        self.label_warnung.setWordWrap(True)
        raster.addWidget(self.label_warnung, 6, 0, 1, 3)
        spalte.addWidget(karte)
        spalte.addStretch(1)

        # Knöpfe
        knoepfe = QHBoxLayout()
        knoepfe.addStretch(1)
        self.knopf_export = QPushButton(tx("exportdialog.knopf.exportieren"))
        self.knopf_export.setProperty("rolle", "akzent")
        self.knopf_export.setDefault(True)
        self.knopf_export.clicked.connect(self.accept)
        self.knopf_abbrechen = QPushButton(tx("exportdialog.knopf.abbrechen"))
        self.knopf_abbrechen.setAutoDefault(False)
        self.knopf_abbrechen.clicked.connect(self.reject)
        for k in (self.knopf_export, self.knopf_abbrechen, self.knopf_ordner):
            k.setMinimumHeight(HOEHE_BEDIENELEMENT)
        self.knopf_export.setMinimumWidth(130)
        knoepfe.addWidget(self.knopf_export)
        knoepfe.addWidget(self.knopf_abbrechen)
        spalte.addLayout(knoepfe)

        reihe = [*self.haekchen.values(), *self.option_haekchen.values(), self.feld_ordner, self.knopf_ordner,
                 self.feld_name, self.knopf_export, self.knopf_abbrechen]
        for a, b in zip(reihe, reihe[1:]):
            QWidget.setTabOrder(a, b)
        self._aktualisieren()

    # Aufbau

    @staticmethod
    def _karte() -> tuple[QFrame, QGridLayout]:
        karte = QFrame()
        karte.setObjectName("abschnitt")
        raster = QGridLayout(karte)
        raster.setContentsMargins(16, 12, 16, 14)
        raster.setHorizontalSpacing(12)
        raster.setVerticalSpacing(6)
        return karte, raster

    @staticmethod
    def _beschriftung(text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("rolle", "hell")
        return label

    def _gemerkt(self) -> dict:
        if self.merker is None or not self.merk_schluessel:
            return {}
        wert = self.merker.get(self.merk_schluessel)
        return wert if isinstance(wert, dict) else {}

    def _anfangswahl(self, gemerkt) -> set[str]:
        bekannt = {f.schluessel for f in self.formate}
        if isinstance(gemerkt, (list, tuple)):
            wahl = {s for s in gemerkt if isinstance(s, str) and s in bekannt}
            if wahl and self._gruppen_ok(wahl):
                return wahl
        wahl = {f.schluessel for f in self.formate if f.standard_an}
        for gruppe in {f.exklusiv_gruppe for f in self.formate if f.exklusiv_gruppe}:
            mitglieder = [f.schluessel for f in self.formate if f.exklusiv_gruppe == gruppe]
            an = [s for s in mitglieder if s in wahl] or mitglieder[:1]
            wahl = (wahl - set(mitglieder)) | {an[0]}
        return wahl

    def _gruppen_ok(self, wahl: set[str]) -> bool:
        for gruppe in {f.exklusiv_gruppe for f in self.formate if f.exklusiv_gruppe}:
            if sum(1 for f in self.formate if f.exklusiv_gruppe == gruppe and f.schluessel in wahl) != 1:
                return False
        return True

    # Zustand

    def wahl(self) -> ExportWahl:
        reihenfolge = [f.schluessel for f in self.formate if self.haekchen[f.schluessel].isChecked()]
        optionen = {}
        for o in self.optionen:
            k = self.option_haekchen[o.schluessel]
            optionen[o.schluessel] = k.isChecked() and k.isEnabled()
        return ExportWahl(set(reihenfolge), Path(self.feld_ordner.text().strip()), self.feld_name.text().strip(),
                          optionen, {f.schluessel: f.endung for f in self.formate}, reihenfolge)

    def dateien(self) -> list[Path]:
        """Die Dateien, die mit der aktuellen Wahl entstehen."""
        w = self.wahl()
        if not w.formate:
            return []
        return list(self._dateien(w)) if self._dateien is not None else w.pfade()

    def vorhandene(self) -> list[Path]:
        return [p for p in self.dateien() if p.exists()]

    def grund(self) -> str | None:
        """Warum „Exportieren“ gesperrt ist, oder None."""
        w = self.wahl()
        if not w.formate:
            return tx("exportdialog.grund.kein_format")
        if not w.name:
            return tx("exportdialog.grund.kein_name")
        if UNGUELTIGE_ZEICHEN.search(w.name):
            return tx("exportdialog.grund.name_zeichen")
        grund = self._ordner_grund(self.feld_ordner.text().strip())
        if grund is not None:
            return grund
        if not self.dateien():
            return tx("exportdialog.grund.keine_datei")
        if self._pruefen is not None:
            return self._pruefen(w)
        return None

    @staticmethod
    def _ordner_grund(text: str) -> str | None:
        if not text:
            return tx("exportdialog.grund.kein_ordner")
        ordner = Path(text)
        if not ordner.is_absolute():
            return tx("exportdialog.grund.ordner_relativ")
        if UNGUELTIG_IM_ORDNER.search(text[len(ordner.drive):]):
            return tx("exportdialog.grund.ordner_zeichen")
        try:
            if ordner.exists() and not ordner.is_dir():
                return tx("exportdialog.grund.ordner_ist_datei")
        except (OSError, ValueError):
            return tx("exportdialog.grund.ordner_ungueltig")
        return None

    def _aktualisieren(self, *_args) -> None:
        gewaehlt = {s for s, k in self.haekchen.items() if k.isChecked()}
        for o in self.optionen:
            self.option_haekchen[o.schluessel].setEnabled(o.braucht is None or o.braucht in gewaehlt)
        grund = self.grund()
        self.knopf_export.setEnabled(grund is None)
        dateien = self.dateien() if grund is None else []
        if dateien:
            namen = [p.name for p in dateien[:VORSCHAU_MAX]]
            if len(dateien) > VORSCHAU_MAX:
                namen.append(tx("exportdialog.dateien.weitere", n=len(dateien) - VORSCHAU_MAX))
            self.label_dateien.setText("\n".join(namen))
            self.label_dateien.setProperty("rolle", "wert")
        else:
            self.label_dateien.setText(tx("exportdialog.dateien.keine") if gewaehlt
                                       else tx("exportdialog.dateien.kein_format"))
            self.label_dateien.setProperty("rolle", "gedaempft")
        self.label_dateien.style().unpolish(self.label_dateien)
        self.label_dateien.style().polish(self.label_dateien)
        vorhanden = [p for p in dateien if p.exists()]
        if grund is not None:
            self.label_warnung.setProperty("rolle", "fehler")
            self.label_warnung.setText(grund)
        elif vorhanden:
            self.label_warnung.setProperty("rolle", "warnung")
            if len(vorhanden) == 1:
                self.label_warnung.setText(tx("exportdialog.dateien.vorhanden_eine", name=vorhanden[0].name))
            else:
                self.label_warnung.setText(tx("exportdialog.dateien.vorhanden_mehrere", n=len(vorhanden)))
        else:
            self.label_warnung.setText("")
        self.label_warnung.setVisible(bool(self.label_warnung.text()))
        self.label_warnung.style().unpolish(self.label_warnung)
        self.label_warnung.style().polish(self.label_warnung)
        self.knopf_export.setText(tx("exportdialog.knopf.ueberschreiben") if grund is None and vorhanden
                                  else tx("exportdialog.knopf.exportieren"))

    # Bedienung

    def ordner_waehlen(self) -> None:
        start = _vorhandener_elternordner(Path(self.feld_ordner.text().strip() or Path.home()))
        ordner = self.ordner_abfrage(self, tx("exportdialog.ordnerdialog.titel"), start)
        if ordner is not None:
            self.feld_ordner.setText(str(ordner))

    def merken(self) -> None:
        if self.merker is None or not self.merk_schluessel:
            return
        w = self.wahl()
        roh = {s: k.isChecked() for s, k in self.option_haekchen.items()}   # gesperrt heißt nicht abgewählt
        self.merker[self.merk_schluessel] = {"formate": list(w.reihenfolge), "ordner": str(w.ordner),
                                             "optionen": roh}

    def accept(self) -> None:
        if self.grund() is not None:
            return
        self.merken()
        super().accept()


def _zusatzstil() -> str:
    """Radioknöpfe hat das zentrale Stylesheet nicht: hier wie die Häkchen, nur rund."""
    f = FARBEN
    return (f'QRadioButton {{ spacing: 8px; color: {f["text"]}; font-weight: 500; min-height: 28px; }}'
            f'QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 9px;'
            f' border: 2px solid {f["haken_rahmen"]}; background: transparent; }}'
            f'QRadioButton::indicator:checked {{ border: 5px solid {f["akzent"]}; width: 8px; height: 8px;'
            f' background: {f["auf_akzent"]}; border-radius: 9px; }}'
            f'QRadioButton:focus {{ color: {f["akzent_text"]}; }}'
            f'QLabel#exportdateien {{ font-family: Consolas, monospace; }}')


# Zähler für den Spendenhinweis (Block 138): Die Seiten rufen `export_erledigt()`, wenn ein Export über diesen Dialog
# geschrieben ist (Erfassung, Kontur, Einsatz, Grundplatten; nicht „Kopie exportieren“ und nicht „Drucken …“). Das
# Hauptfenster meldet sich mit `beim_export_anmelden` an; schwache Verweise, damit geschlossene Fenster wegfallen.
_beim_export: list[weakref.WeakMethod] = []


def beim_export_anmelden(methode: Callable[[], object]) -> None:
    _beim_export.append(weakref.WeakMethod(methode))


def export_erledigt() -> None:
    for ref in list(_beim_export):
        methode = ref()
        if methode is None or not shiboken6.isValid(methode.__self__):     # Fenster weg (auch nur in Qt gelöscht)
            _beim_export.remove(ref)
            continue
        try:
            methode()
        except RuntimeError:                           # Qt-Objekt schon gelöscht
            _beim_export.remove(ref)


def export_fragen(parent: QWidget | None, titel: str, formate: Iterable[Format], ziel: Path,
                  optionen: Iterable[Option] = (), merk_schluessel: str = "", merker: dict | None = None,
                  **weitere) -> ExportWahl | None:
    """Dialog modal zeigen; die Wahl oder None bei Abbrechen. Austauschbarer Einstieg für die Seiten und Tests;
    `weitere` geht an `ExportDialog` (ordner_merken, dateien, pruefen, formate_start,
    optionen_start, hinweise)."""
    dialog = ExportDialog(parent, titel, formate, ziel, optionen, merk_schluessel, merker, **weitere)
    angenommen = dialog.exec() == QDialog.Accepted
    wahl = dialog.wahl() if angenommen else None
    dialog.deleteLater()
    return wahl
