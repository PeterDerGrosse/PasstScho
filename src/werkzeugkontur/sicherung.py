# SPDX-License-Identifier: GPL-3.0-or-later
"""Sicherung des Hauptordners als ZIP (S68) und Wiederherstellen.

Das Modul kennt kein Qt. Fehler eines Ziels (fehlendes Laufwerk, kein Zugriff) wirft nichts, sondern stehen im
`Ergebnis`; das andere Ziel läuft trotzdem. Eine ZIP entsteht unter einem Zwischennamen und bekommt ihren Namen
erst am Ende, so gibt es keine halben Archive. Aufbewahrung und Löschen betreffen nur Dateien nach dem eigenen
Namensmuster `Werkzeugkontur_JJJJ-MM-TT[_HH-MM-SS].zip`.
"""

from __future__ import annotations

import os
import re
import zipfile
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath

from . import dateien
from . import sprache
from .sprache import tx

PRAEFIX = "Werkzeugkontur_"
NAMENSMUSTER = re.compile(r"^Werkzeugkontur_(\d{4})-(\d{2})-(\d{2})(?:_(\d{2})-(\d{2})-(\d{2}))?\.zip$")
ZWISCHEN_ENDUNG = ".part"
STANDARD_ANZAHL = 14
# Zwischen- und Sperrdateien gehören nicht in die Sicherung
AUSGESCHLOSSEN = (".tmp", ".lock", ".part")


@dataclass(frozen=True)
class Ergebnis:
    ziel: Path
    pfad: Path | None = None          # die geschriebene ZIP, bei Fehler None
    fehler: str | None = None
    geloescht: list[Path] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.fehler is None and self.pfad is not None


def zip_name(jetzt: datetime, mit_uhrzeit: bool = False) -> str:
    stamm = f"{PRAEFIX}{jetzt:%Y-%m-%d}"
    return f"{stamm}_{jetzt:%H-%M-%S}.zip" if mit_uhrzeit else f"{stamm}.zip"


def _zeit_aus_name(name: str) -> datetime | None:
    treffer = NAMENSMUSTER.match(name)
    if not treffer:
        return None
    teile = [int(t) if t else 0 for t in treffer.groups()]
    try:
        return datetime(*teile)
    except ValueError:
        return None


def eigene_sicherungen(ziel: Path) -> list[Path]:
    """Eigene ZIP-Dateien im Ziel, die älteste zuerst."""
    try:
        pfade = [p for p in Path(ziel).iterdir() if p.is_file() and _zeit_aus_name(p.name) is not None]
    except OSError:
        return []
    return sorted(pfade, key=lambda p: (_zeit_aus_name(p.name), p.name))


def _ausgeschlossen(name: str) -> bool:
    return name.lower().endswith(AUSGESCHLOSSEN)


def _unterhalb(pfad: Path, ordner: Path) -> bool:
    try:
        Path(pfad).resolve().relative_to(Path(ordner).resolve())
        return True
    except (ValueError, OSError):
        return False


def _dateien(hauptordner: Path, ausser: Path | None = None) -> list[Path]:
    """Alle Dateien unterhalb des Hauptordners, ohne Zwischendateien und ohne das Sicherungsziel (falls darin)."""
    hauptordner = Path(hauptordner)
    ergebnis: list[Path] = []
    for wurzel, ordner, namen in os.walk(hauptordner):
        wurzel = Path(wurzel)
        if ausser is not None:
            ordner[:] = [o for o in ordner if not _unterhalb(wurzel / o, ausser)]
        ordner.sort()
        for name in sorted(namen):
            if not _ausgeschlossen(name):
                ergebnis.append(wurzel / name)
    return ergebnis


def juengste_aenderung(hauptordner: Path, ausser: Path | None = None) -> float | None:
    """Jüngste Änderungszeit aller Dateien im Hauptordner; None, wenn es keine gibt."""
    neueste: float | None = None
    for pfad in _dateien(hauptordner, ausser):
        try:
            zeit = pfad.stat().st_mtime
        except OSError:
            continue
        if neueste is None or zeit > neueste:
            neueste = zeit
    return neueste


def geaendert(hauptordner: Path, letzte: float | None, ausser: Path | None = None) -> bool:
    """Gibt es Dateien, die jünger sind als die letzte Sicherung? Ohne letzte Sicherung zählt jede Datei."""
    neueste = juengste_aenderung(hauptordner, ausser)
    if neueste is None:
        return False
    return letzte is None or neueste > letzte


def faellig(hauptordner: Path, letzte: float | None, jetzt: datetime, ausser: Path | None = None) -> bool:
    """Automatische Sicherung: höchstens einmal am Tag und nur bei Änderungen seit der letzten."""
    if letzte is not None and datetime.fromtimestamp(letzte).date() == jetzt.date():
        return False
    return geaendert(hauptordner, letzte, ausser)


def _freier_name(ziel: Path, jetzt: datetime, mit_uhrzeit: bool) -> str:
    """Name, den es im Ziel noch nicht gibt: erst nur das Datum (sonst mit Uhrzeit), bei Gleichstand die nächste Sekunde."""
    belegt = {p.name.casefold() for p in Path(ziel).glob(f"{PRAEFIX}*.zip")}
    zeit = jetzt.replace(microsecond=0)
    name = zip_name(zeit, mit_uhrzeit)
    while name.casefold() in belegt:
        mit_uhrzeit = True
        name = zip_name(zeit, True)
        zeit += timedelta(seconds=1)
    return name


def sichern(hauptordner: Path, ziel: Path, anzahl: int = STANDARD_ANZAHL, jetzt: datetime | None = None,
            zweite_am_tag: bool = False) -> Ergebnis:
    """ZIP des Hauptordners im Ziel anlegen und danach die Aufbewahrung durchsetzen. Wirft nichts.

    `zweite_am_tag`: Die Uhrzeit gleich anhängen (manuelle Sicherung); sonst nur, wenn der Name belegt ist.
    """
    ziel = Path(ziel)
    jetzt = jetzt or datetime.now()
    hauptordner = Path(hauptordner)
    if not hauptordner.is_dir():
        return Ergebnis(ziel, fehler=tx("sicherung.hauptordner_fehlt", ordner=hauptordner))
    zwischen: Path | None = None
    try:
        ziel.mkdir(parents=True, exist_ok=True)
        name = _freier_name(ziel, jetzt, zweite_am_tag)
        endgueltig = ziel / name
        zwischen = ziel / (name + ZWISCHEN_ENDUNG)
        with zipfile.ZipFile(zwischen, "w", zipfile.ZIP_DEFLATED) as archiv:
            for pfad in _dateien(hauptordner, ziel):
                relativ = pfad.relative_to(hauptordner).as_posix()
                try:
                    archiv.write(pfad, relativ)
                except FileNotFoundError:
                    continue                    # zwischendurch gelöscht
        dateien.umbenennen(zwischen, endgueltig)        # wirft, wenn es den Namen inzwischen gibt: nie überschreiben
        zwischen = None
    except (OSError, zipfile.BadZipFile) as fehler:
        if zwischen is not None:
            try:
                zwischen.unlink()
            except OSError:
                pass
        return Ergebnis(ziel, fehler=str(fehler))
    geloescht = aufbewahren(ziel, anzahl, behalten=endgueltig)
    return Ergebnis(ziel, endgueltig, None, geloescht)


def aufbewahren(ziel: Path, anzahl: int, behalten: Path | None = None) -> list[Path]:
    """Die neuesten `anzahl` eigenen ZIP-Dateien bleiben, ältere werden gelöscht. Andere Dateien bleiben immer."""
    anzahl = max(1, int(anzahl))
    vorhanden = eigene_sicherungen(ziel)
    geloescht: list[Path] = []
    for pfad in vorhanden[: max(0, len(vorhanden) - anzahl)]:
        if behalten is not None and pfad == behalten:
            continue
        try:
            pfad.unlink()
        except OSError:
            continue
        geloescht.append(pfad)
    return geloescht


# Einstellungen und Ablauf über beide Ziele

SCHLUESSEL = "sicherung"
STANDARD_ORDNER = "Werkzeugkontur-Sicherungen"


@dataclass(frozen=True)
class Sicherung:
    """Einstellungen der Sicherung je Rechner. `letzte` ist der Beginn der letzten gelungenen Sicherung je Ziel
    (Unix-Zeit), `fehler` der Text der letzten fehlgeschlagenen, bis er beim Start gezeigt wurde."""
    automatisch: bool = True
    ziel1: Path | None = None
    ziel2: Path | None = None
    anzahl: int = STANDARD_ANZAHL
    letzte1: float | None = None
    letzte2: float | None = None
    fehler1: str | None = None
    fehler2: str | None = None

    def ziele(self) -> list[tuple[int, Path]]:
        """Die gesetzten Ziele mit ihrer Nummer; ein zweites Ziel gleich dem ersten zählt nicht doppelt."""
        ergebnis = []
        if self.ziel1:
            ergebnis.append((1, self.ziel1))
        if self.ziel2 and (not self.ziel1 or _normal(self.ziel2) != _normal(self.ziel1)):
            ergebnis.append((2, self.ziel2))
        return ergebnis

    def letzte(self, nummer: int) -> float | None:
        return self.letzte1 if nummer == 1 else self.letzte2

    def mit_ziel(self, nummer: int, ziel: Path | None) -> "Sicherung":
        """Anderes Ziel: Die letzte Sicherung und der Fehler des alten Ziels gelten nicht mehr."""
        if nummer == 1:
            return replace(self, ziel1=ziel, letzte1=None, fehler1=None)
        return replace(self, ziel2=ziel, letzte2=None, fehler2=None)


def _normal(pfad: Path) -> str:
    return os.path.normcase(os.path.normpath(str(pfad)))


def standard_ziel(dokumente: Path) -> Path:
    return Path(dokumente) / STANDARD_ORDNER


def aus_einstellungen(extra: dict, dokumente: Path) -> Sicherung:
    werte = extra.get(SCHLUESSEL)
    if not isinstance(werte, dict):
        werte = {}

    def pfad(name: str) -> Path | None:
        wert = werte.get(name)
        return Path(wert) if isinstance(wert, str) and wert else None

    def zahl(name: str) -> float | None:
        wert = werte.get(name)
        return float(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool) else None

    def text(name: str) -> str | None:
        wert = werte.get(name)
        return wert if isinstance(wert, str) and wert else None

    anzahl = werte.get("anzahl")
    ziel1 = pfad("ziel1") if "ziel1" in werte else standard_ziel(dokumente)
    return Sicherung(
        automatisch=werte.get("automatisch", True) is not False,
        ziel1=ziel1,
        ziel2=pfad("ziel2"),
        anzahl=min(max(anzahl, 1), 999) if isinstance(anzahl, int) and not isinstance(anzahl, bool) else STANDARD_ANZAHL,
        letzte1=zahl("letzte1"), letzte2=zahl("letzte2"), fehler1=text("fehler1"), fehler2=text("fehler2"))


def in_einstellungen(sicherung: Sicherung, extra: dict) -> None:
    extra[SCHLUESSEL] = {
        "automatisch": sicherung.automatisch,
        "ziel1": str(sicherung.ziel1) if sicherung.ziel1 else "",
        "ziel2": str(sicherung.ziel2) if sicherung.ziel2 else "",
        "anzahl": sicherung.anzahl,
        "letzte1": sicherung.letzte1, "letzte2": sicherung.letzte2,
        "fehler1": sicherung.fehler1, "fehler2": sicherung.fehler2,
    }


def ausfuehren(hauptordner: Path, sicherung: Sicherung, jetzt: datetime | None = None,
               automatisch: bool = True) -> tuple[Sicherung, list[Ergebnis]]:
    """Alle Ziele nacheinander sichern. Automatisch nur, wenn es fällig ist (einmal am Tag, nur bei Änderung,
    je Ziel); manuell immer. Ein Fehler an einem Ziel hält das andere nicht auf; er steht im Ergebnis und,
    mit Zeit, in `fehler1` bzw. `fehler2`. Liefert die neuen Einstellungen und die Ergebnisse der beteiligten Ziele."""
    jetzt = jetzt or datetime.now()
    beginn = jetzt.timestamp()
    ergebnisse: list[Ergebnis] = []
    for nummer, ziel in sicherung.ziele():
        letzte = sicherung.letzte(nummer)
        if automatisch and not faellig(hauptordner, letzte, jetzt, ziel):
            continue
        ergebnis = sichern(hauptordner, ziel, sicherung.anzahl, jetzt, zweite_am_tag=not automatisch)
        ergebnisse.append(ergebnis)
        if ergebnis.ok:
            sicherung = replace(sicherung, **{f"letzte{nummer}": beginn, f"fehler{nummer}": None})
        else:
            meldung = tx("sicherung.fehlgeschlagen", nummer=nummer, datum=tx("sicherung.datum_zeit", **sprache.datum_zeit_werte(jetzt)),
                         fehler=ergebnis.fehler)
            sicherung = replace(sicherung, **{f"fehler{nummer}": meldung})
    return sicherung, ergebnisse


# Wiederherstellen

def _sicherer_pfad(name: str) -> PurePosixPath:
    """Eintrag einer ZIP als relativer Pfad; wirft ValueError bei absoluten Pfaden, Laufwerken und `..` (zip-slip).
    Ein Doppelpunkt ist in keinem Teil erlaubt: „Fotos/ab/C:x.py“ führt unter Windows auf Laufwerk C (Block 110)."""
    roh = name.replace("\\", "/")
    pfad = PurePosixPath(roh)
    if (pfad.is_absolute() or roh.startswith("/") or re.match(r"^[A-Za-z]:", roh)
            or ".." in pfad.parts or "\0" in roh or any(":" in teil for teil in pfad.parts)):
        raise ValueError(tx("sicherung.unzulaessiger_pfad", pfad=name))
    return pfad


def wiederherstellen(zip_pfad: Path, zielordner: Path) -> Path:
    """ZIP in einen neuen (oder leeren) Ordner entpacken und dessen Pfad liefern. Überschreibt nie.

    Wirft ValueError, wenn der Zielordner nicht leer ist, die ZIP unlesbar ist oder ein Eintrag aus dem Ordner
    herausführen würde. Geprüft wird alles vor dem ersten Schreiben.
    """
    zip_pfad, zielordner = Path(zip_pfad), Path(zielordner)
    if zielordner.exists():
        if not zielordner.is_dir():
            raise ValueError(tx("sicherung.kein_ordner", ordner=zielordner))
        if any(zielordner.iterdir()):
            raise ValueError(tx("sicherung.nicht_leer", ordner=zielordner))
    try:
        archiv = zipfile.ZipFile(zip_pfad)
    except (OSError, zipfile.BadZipFile) as fehler:
        raise ValueError(tx("sicherung.nicht_lesbar", datei=zip_pfad.name, fehler=fehler)) from fehler
    angelegt = not zielordner.exists()
    with archiv:
        eintraege = [(info, _sicherer_pfad(info.filename)) for info in archiv.infolist()]
        wurzel = zielordner.resolve()
        for _info, relativ in eintraege:
            if not _unterhalb((zielordner / Path(*relativ.parts)), zielordner) and relativ.parts:
                raise ValueError(tx("sicherung.unzulaessiger_pfad", pfad=relativ))
        try:
            zielordner.mkdir(parents=True, exist_ok=True)
            for info, relativ in eintraege:
                if not relativ.parts:
                    continue
                ziel = wurzel.joinpath(*relativ.parts)
                if info.is_dir():
                    ziel.mkdir(parents=True, exist_ok=True)
                    continue
                ziel.parent.mkdir(parents=True, exist_ok=True)
                with archiv.open(info) as quelle, open(ziel, "xb") as ausgabe:      # "x": nie überschreiben
                    while True:
                        stueck = quelle.read(1 << 20)
                        if not stueck:
                            break
                        ausgabe.write(stueck)
                if info.date_time[0] >= 1980:
                    try:
                        zeit = datetime(*info.date_time).timestamp()
                        os.utime(ziel, (zeit, zeit))
                    except (ValueError, OSError):
                        pass
        except (OSError, zipfile.BadZipFile) as fehler:
            if angelegt:
                import shutil
                shutil.rmtree(zielordner, ignore_errors=True)
            raise ValueError(tx("sicherung.entpacken_fehlgeschlagen", ordner=zielordner, fehler=fehler)) from fehler
    return zielordner
