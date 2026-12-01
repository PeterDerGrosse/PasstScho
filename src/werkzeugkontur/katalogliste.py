# SPDX-License-Identifier: GPL-3.0-or-later
"""Der Katalog als abgeleitete Liste (Lastenheft der Suite S17, S18, S19).

Es gibt keine eigene Katalogdatei: Die Liste entsteht aus den Katalogdaten der Werkzeuge in der
Bibliothek und den geladenen Herstellerlisten (CSV). Sie liefert die Werte für die Auswahlfelder
(Hersteller, Artikelnummer, Bezeichnung, Größe) und sucht zu Hersteller und Artikelnummer den
passenden Eintrag.

Hersteller und Artikelnummer kennzeichnen einen Eintrag, ohne Groß-/Kleinschreibung und Rand-Leerzeichen
(wie `KatalogEintrag.schluessel`). Gibt es einen Schlüssel mehrfach, werden die Felder einzeln
zusammengeführt: Es gilt der erste nicht leere Wert, zuerst aus den eigenen Werkzeugen (nach Kennung
sortiert), dann aus den Herstellerlisten in Ladereihenfolge. Die eigenen Daten gehen vor, weil sie der
Nutzer gepflegt hat; ein leeres eigenes Feld verdeckt aber nicht den Wert aus der Herstellerliste.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .bibliothek import TAG_NICHT_VERWENDEN, Bibliothek, Eintrag, Katalogdaten
from .katalog import KatalogEintrag, Kataloge

KOPFZEILE = ("Hersteller", "Artikelnummer", "Bezeichnung", "Größe")


def _schluessel(hersteller: str, artikelnummer: str) -> tuple[str, str]:
    return hersteller.strip().casefold(), artikelnummer.strip().casefold()


def _eindeutig(werte: Iterable[str]) -> list[str]:
    """Nicht leere Werte ohne Rand-Leerzeichen, eindeutig ohne Groß-/Kleinschreibung (erste Schreibweise gilt),
    sortiert."""
    erste: dict[str, str] = {}
    for w in werte:
        w = w.strip()
        if w:
            erste.setdefault(w.casefold(), w)
    return sorted(erste.values(), key=str.casefold)


def _eigene_daten(eintraege: Iterable[Eintrag]) -> list[Katalogdaten]:
    """Katalogdaten der Werkzeuge, nach Kennung sortiert, Felder ohne Rand-Leerzeichen."""
    daten = []
    for e in sorted(eintraege, key=lambda e: e.kennung):
        k = e.katalog
        if k is not None:
            daten.append(Katalogdaten(k.hersteller.strip(), k.artikelnummer.strip(), k.bezeichnung.strip(),
                                      k.groesse.strip()))
    return daten


def _zusammenfuehren(zeilen: Iterable[Katalogdaten | KatalogEintrag]) -> dict[tuple[str, str], KatalogEintrag]:
    """Je Schlüssel ein Eintrag; jedes Feld bekommt den ersten nicht leeren Wert. Zeilen ohne Hersteller oder
    Artikelnummer haben keinen Schlüssel und fallen weg."""
    ergebnis: dict[tuple[str, str], KatalogEintrag] = {}
    for z in zeilen:
        hersteller, nummer = z.hersteller.strip(), z.artikelnummer.strip()
        if not hersteller or not nummer:
            continue
        schluessel = _schluessel(hersteller, nummer)
        e = ergebnis.setdefault(schluessel, KatalogEintrag(hersteller, nummer, ""))
        e.bezeichnung = e.bezeichnung or z.bezeichnung.strip()
        e.groesse = e.groesse or z.groesse.strip()
    return ergebnis


@dataclass
class Katalogliste:
    """Werte und Einträge für die Auswahlfelder, abgeleitet aus Bibliothek und Herstellerlisten."""

    eigene: list[Katalogdaten]
    fremde: list[KatalogEintrag]

    def __post_init__(self) -> None:
        self._eintraege = _zusammenfuehren([*self.eigene, *self.fremde])

    @classmethod
    def ableiten(cls, eintraege: Iterable[Eintrag] = (), kataloge: Kataloge | None = None) -> "Katalogliste":
        fremde = [e for _k, e in kataloge.alle_eintraege] if kataloge is not None else []
        return cls(_eigene_daten(eintraege), fremde)

    @property
    def eintraege(self) -> list[KatalogEintrag]:
        """Alle Einträge mit Hersteller und Artikelnummer, nach Hersteller und Artikelnummer sortiert."""
        return sorted(self._eintraege.values(), key=lambda e: (e.hersteller.casefold(), e.artikelnummer.casefold()))

    def hersteller(self) -> list[str]:
        """Alle Hersteller, auch von Werkzeugen ohne Artikelnummer."""
        return _eindeutig(z.hersteller for z in [*self.eigene, *self.fremde])

    def artikelnummern(self, hersteller: str = "") -> list[KatalogEintrag]:
        """Einträge des Herstellers (ohne Groß-/Kleinschreibung), ohne Hersteller alle."""
        h = hersteller.strip().casefold()
        return [e for e in self.eintraege if not h or e.hersteller.casefold() == h]

    def finden(self, hersteller: str, artikelnummer: str) -> KatalogEintrag | None:
        """Eintrag zu Hersteller und Artikelnummer (zusammengeführt, siehe Moduldoku), sonst None."""
        e = self._eintraege.get(_schluessel(hersteller, artikelnummer))
        return None if e is None else KatalogEintrag(e.hersteller, e.artikelnummer, e.bezeichnung, e.groesse)

    def bezeichnungen(self) -> list[str]:
        return _eindeutig(z.bezeichnung for z in [*self.eigene, *self.fremde])

    def groessen(self) -> list[str]:
        return _eindeutig(z.groesse for z in [*self.eigene, *self.fremde])


# Tags (S11a)

def tagliste(eintraege: Iterable[Eintrag], gespeichert: Iterable[str] = ()) -> list[str]:
    """Alle Tags der Werkzeuge, abgeleitet wie die Katalogliste, vereint mit den gespeicherten Tags der Liste
    (S83): eindeutig ohne Groß-/Kleinschreibung (erste Schreibweise nach Kennung gilt), sortiert. „nicht mehr
    verwenden“ steht immer dabei, „neu“ nie."""
    liste = _eindeutig([TAG_NICHT_VERWENDEN, *(t for e in sorted(eintraege, key=lambda e: e.kennung)
                                              for t in e.tags), *gespeichert])
    return liste


# Listen für die Auswahlfelder und den Listen-Dialog (S83)

def listenwerte(bib: Bibliothek, liste: str, hersteller: str = "", kataloge: Kataloge | None = None,
                katalogliste: "Katalogliste | None" = None) -> list[str]:
    """Angezeigte Werte einer Liste: die gespeicherten (`listen.json`), die der Werkzeuge und die der geladenen
    Herstellerlisten (CSV). Kategorien stehen in gespeicherter Reihenfolge, die anderen sortiert; bei
    Artikelnummer gilt `hersteller`, leer heißt alle."""
    if liste == "kategorie":
        return list(bib.kategorien)
    if liste == "tag":
        return tagliste(bib.eintraege.values(), bib.listen["tag"])
    kl = katalogliste or Katalogliste.ableiten(bib.eintraege.values(), kataloge)
    if liste == "hersteller":
        return _eindeutig([*bib.listen["hersteller"], *kl.hersteller()])
    if liste == "bezeichnung":
        return _eindeutig([*bib.listen["bezeichnung"], *kl.bezeichnungen()])
    if liste == "artikelnummer":
        return _eindeutig([*(n for _h, n in bib.artikelnummern_gespeichert(hersteller)),
                           *(e.artikelnummer for e in kl.artikelnummern(hersteller))])
    raise ValueError(f"Unbekannte Liste „{liste}“")


def artikelnummern_mit_gespeicherten(bib: Bibliothek, katalogliste: Katalogliste,
                                     hersteller: str = "") -> list[KatalogEintrag]:
    """Einträge der Katalogliste zu `hersteller` (leer: alle) und dazu die gespeicherten Nummern, zu denen es sonst
    keinen Eintrag gibt (ohne Bezeichnung und Größe); nach Hersteller und Nummer sortiert."""
    eintraege = katalogliste.artikelnummern(hersteller)
    vorhanden = {_schluessel(e.hersteller, e.artikelnummer) for e in eintraege}
    for h, n in bib.artikelnummern_gespeichert(hersteller):
        if _schluessel(h, n) not in vorhanden:
            vorhanden.add(_schluessel(h, n))
            eintraege.append(KatalogEintrag(h, n, ""))
    return sorted(eintraege, key=lambda e: (e.hersteller.casefold(), e.artikelnummer.casefold()))


# Speichern als CSV (S19)

def eigene_katalogzeilen(eintraege: Iterable[Eintrag]) -> tuple[list[KatalogEintrag], int]:
    """Katalogdaten der eigenen Werkzeuge, eine Zeile je Hersteller und Artikelnummer, sortiert.

    Gleiche Schlüssel werden wie in der Katalogliste zusammengeführt. Zeilen ohne Hersteller, Artikelnummer oder
    Bezeichnung fallen weg, weil das Laden sie nicht annimmt (S17a); die zweite Zahl ist die Anzahl der
    Werkzeuge mit Katalogdaten, die deshalb fehlen."""
    daten = _eigene_daten(eintraege)
    zeilen = sorted(_zusammenfuehren(daten).values(),
                    key=lambda e: (e.hersteller.casefold(), e.artikelnummer.casefold()))
    gueltig = [z for z in zeilen if z.bezeichnung]
    schluessel = {z.schluessel for z in gueltig}
    fehlend = sum(1 for k in daten if _schluessel(k.hersteller, k.artikelnummer) not in schluessel)
    return gueltig, fehlend


def katalog_schreiben(pfad: Path | str, zeilen: Iterable[KatalogEintrag]) -> Path:
    """Katalogdatei im Format S17a: UTF-8 mit BOM (Excel erkennt so den Zeichensatz), Semikolon, CRLF."""
    pfad = Path(pfad)
    with pfad.open("w", encoding="utf-8-sig", newline="") as datei:
        schreiber = csv.writer(datei, delimiter=";", lineterminator="\r\n")
        schreiber.writerow(KOPFZEILE)
        for z in zeilen:
            schreiber.writerow((z.hersteller, z.artikelnummer, z.bezeichnung, z.groesse))
    return pfad
