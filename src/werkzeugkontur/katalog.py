# SPDX-License-Identifier: GPL-3.0-or-later
"""Werkzeugkatalog als CSV (Lastenheft der Suite S17, S17a).

Format: Kopfzeile `Hersteller;Artikelnummer;Bezeichnung;Größe`, Trennzeichen Semikolon, UTF-8
(auch mit BOM, Excel „CSV UTF-8“) oder Windows-1252 (Excel „CSV (Trennzeichen-getrennt)“).
Ein Semikolon am Zeilenende und leere Zeilen stören nicht. Fehlerhafte Zeilen werden
übersprungen und in `Katalog.meldungen` mit der Zeilennummer der Datei vermerkt.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path

from .bibliothek import Katalogdaten
from .sprache import tx

PFLICHTSPALTEN = ("hersteller", "artikelnummer", "bezeichnung")
# Spaltennamen der Datei (Dateiformat, bleiben in jeder Sprache deutsch), auch in den Meldungen
NAMEN_SPALTEN = {"hersteller": "Hersteller", "artikelnummer": "Artikelnummer", "bezeichnung": "Bezeichnung"}


class KatalogFehler(Exception):
    """Katalogdatei nicht lesbar oder ohne gültige Kopfzeile."""


@dataclass
class KatalogEintrag:
    hersteller: str
    artikelnummer: str
    bezeichnung: str
    groesse: str = ""

    def katalogdaten(self) -> Katalogdaten:
        """Verknüpfung für einen Bibliothekseintrag (S17)."""
        return Katalogdaten(self.hersteller, self.artikelnummer, self.bezeichnung, self.groesse)

    @property
    def schluessel(self) -> tuple[str, str]:
        return self.hersteller.strip().casefold(), self.artikelnummer.strip().casefold()


@dataclass
class Katalog:
    pfad: Path
    name: str
    eintraege: list[KatalogEintrag] = field(default_factory=list)
    meldungen: list[str] = field(default_factory=list)


def _text_lesen(pfad: Path) -> str:
    try:
        daten = pfad.read_bytes()
    except OSError as fehler:
        raise KatalogFehler(tx("katalog.laden.nicht_lesbar", datei=pfad.name, fehler=fehler)) from fehler
    try:
        return daten.decode("utf-8-sig")
    except UnicodeDecodeError:
        return daten.decode("cp1252", errors="replace")


def _spaltenname(text: str) -> str:
    name = "".join(text.split()).casefold()
    # casefold macht aus „ß“ ein „ss“, daher gelten „größe“ und „grösse“ (und „groesse“) als Größe
    return "groesse" if name in ("größe", "grösse") else name


def katalog_laden(pfad: Path | str) -> Katalog:
    pfad = Path(pfad)
    text = _text_lesen(pfad)
    zeilen = csv.reader(io.StringIO(text, newline=""), delimiter=";")
    katalog = Katalog(pfad=pfad, name=pfad.stem, eintraege=[], meldungen=[])

    spalten: dict[str, int] | None = None
    gesehen: set[tuple[str, str]] = set()
    for felder in zeilen:
        nummer = zeilen.line_num                 # Zeile in der Datei (bei Feldern über mehrere Zeilen die letzte)
        felder = [f.strip() for f in felder]
        if not any(felder):
            continue
        if spalten is None:
            spalten = {}
            for i, f in enumerate(felder):
                spalten.setdefault(_spaltenname(f), i)
            fehlend = [NAMEN_SPALTEN[s] for s in PFLICHTSPALTEN if s not in spalten]
            if fehlend:
                raise KatalogFehler(tx("katalog.laden.kopfzeile", datei=pfad.name, spalten=tx("befunde.trenner").join(fehlend)))
            continue

        def feld(name: str) -> str:
            i = spalten.get(name)
            return felder[i] if i is not None and i < len(felder) else ""

        fehlt = [NAMEN_SPALTEN[s] for s in PFLICHTSPALTEN if not feld(s)]
        if fehlt:
            katalog.meldungen.append(tx("katalog.laden.feld_fehlt", zeile=nummer, felder=tx("befunde.trenner").join(fehlt)))
            continue
        eintrag = KatalogEintrag(feld("hersteller"), feld("artikelnummer"), feld("bezeichnung"), feld("groesse"))
        if eintrag.schluessel in gesehen:
            katalog.meldungen.append(tx("katalog.laden.doppelt", zeile=nummer, hersteller=eintrag.hersteller,
                                        artikelnummer=eintrag.artikelnummer))
            continue
        gesehen.add(eintrag.schluessel)
        katalog.eintraege.append(eintrag)

    if spalten is None:
        raise KatalogFehler(tx("katalog.laden.leer", datei=pfad.name))
    return katalog


def hersteller_liste(eintraege: list[KatalogEintrag]) -> list[str]:
    """Hersteller sortiert und eindeutig (ohne Groß-/Kleinschreibung; es gilt die erste Schreibweise)."""
    erste: dict[str, str] = {}
    for e in eintraege:
        erste.setdefault(e.hersteller.casefold(), e.hersteller)
    return sorted(erste.values(), key=str.casefold)


def filtern(eintraege: list[KatalogEintrag], hersteller: str | None = None, text: str = "") -> list[KatalogEintrag]:
    woerter = text.casefold().split()
    ergebnis = []
    for e in eintraege:
        if hersteller and e.hersteller.casefold() != hersteller.strip().casefold():
            continue
        heu = " ".join((e.artikelnummer, e.bezeichnung, e.groesse)).casefold()
        if all(w in heu for w in woerter):
            ergebnis.append(e)
    return ergebnis


class Kataloge:
    """Mehrere gleichzeitig geladene Kataloge (S17)."""

    def __init__(self) -> None:
        self._kataloge: list[Katalog] = []

    @property
    def kataloge(self) -> list[Katalog]:
        return list(self._kataloge)

    def laden(self, pfad: Path | str) -> Katalog:
        """Lädt eine Datei; ein schon geladener Katalog mit gleichem Pfad wird an gleicher Stelle ersetzt."""
        neu = katalog_laden(pfad)
        for i, alt in enumerate(self._kataloge):
            if alt.pfad == neu.pfad:
                self._kataloge[i] = neu
                return neu
        self._kataloge.append(neu)
        return neu

    def entfernen(self, pfad: Path | str) -> None:
        pfad = Path(pfad)
        self._kataloge = [k for k in self._kataloge if k.pfad != pfad]

    @property
    def alle_eintraege(self) -> list[tuple[Katalog, KatalogEintrag]]:
        return [(k, e) for k in self._kataloge for e in k.eintraege]

    @property
    def pfade(self) -> list[Path]:
        return [k.pfad for k in self._kataloge]
