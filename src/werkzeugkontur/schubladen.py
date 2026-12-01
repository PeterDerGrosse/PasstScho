# SPDX-License-Identifier: GPL-3.0-or-later
"""Schubladen und Schränke (S46 bis S48): Datenmodell, Dateien und Änderungen.

Eine Schublade ist ein eigenes Objekt mit einer JSON-Datei in `Schubladen/`, erkannt an der Kennung (S67); der
Dateiname ist frei und bleibt beim Umbenennen. Sie hat Ort, Schrank und Nummer (zusammen eindeutig, der Ort ohne
Groß und klein und ohne doppelte Leerzeichen verglichen), Bemerkung, optional das Innenmaß und zwei Listen:
Einsätze und lose Werkzeuge, je mit Kennung und Anzahl. Lose Werkzeuge zeigt das Programm seit Block 78 nirgends
mehr (S87); in alten Dateien bleiben sie erhalten und werden unverändert zurückgeschrieben. Eine Zeile je Kennung. Felder, die das Programm nicht
kennt, bleiben beim Schreiben erhalten, in der Datei wie in jedem Listeneintrag; so kann ein Eintrag später eine
Position im Raster bekommen (Schubladenplaner S50 bis S54), ohne dass sich das Format ändert.

Ein Schrank ist kein Objekt (S47). `Schubladen/schraenke.json` hält je Ort und Schranknummer die Bemerkung. Ein
Schrank entsteht mit seiner ersten Schublade und verschwindet mit der letzten, seine Bemerkung dann auch.

`Bestand` ist der Inhalt des Ordners im Speicher. Seine Methoden prüfen und ändern nur den Speicher und werfen
ValueError mit einem Satz für den Nutzer. `aenderung(alt, neu)` rechnet daraus die Dateien, die sich ändern,
samt ihrem bisherigen Inhalt als Bytes; damit ist jede Aktion ein Schritt, auch wenn sie viele Dateien betrifft.

Ohne Qt.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import ablage as ab
from . import dateien
from . import sprache
from .bibliothek import tags_bereinigen
from .sprache import tx

FORMAT = 1
SCHRAENKE = "schraenke.json"
PLAETZE = "plaetze"                 # Plätze eines Einsatzes im Raster (Block 60, `platzierung.py`)
STANDARDBINS = "standardbins"       # alte Standard-Bins (Block 64), nur noch zum Umwandeln (`standardbins_umwandeln`)
PFEIL = " › "


def ort_bereinigen(ort: str) -> str:
    return " ".join(str(ort).split())


def ort_schluessel(ort: str) -> str:
    """Vergleichsform eines Orts: ohne Groß und klein, Leerzeichen zusammengefasst."""
    return ort_bereinigen(ort).casefold()


def natuerlich(text: str) -> list:
    """Sortierschlüssel, bei dem „Regal 10“ nach „Regal 2“ kommt."""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", text.casefold()) if t]


def zahl_text(wert: float, dezimalzeichen: str | None = None) -> str:
    """Millimeter für die Anzeige mit dem Dezimalzeichen der Sprache (Deutsch: Komma), ganze Zahlen ohne
    Nachkommastelle. Für Dateinamen ein festes `dezimalzeichen` angeben (Block 123)."""
    zeichen = dezimalzeichen or sprache.dezimalzeichen()
    return f"{wert:.0f}" if abs(wert - round(wert)) < 1e-9 else f"{wert:.1f}".replace(".", zeichen)


def _ganzzahl(wert, feld: str) -> int:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or int(wert) != wert or wert < 1:
        raise ValueError(tx("schubladen.fehler.ganzzahl", feld=feld, wert=repr(wert)))
    return int(wert)


def _mass(wert, feld: str) -> float | None:
    if wert is None:
        return None
    if isinstance(wert, bool) or not isinstance(wert, (int, float)) or wert < 0:
        raise ValueError(tx("schubladen.fehler.innenmass_zahl", feld=feld, wert=repr(wert)))
    return float(wert) if wert > 0 else None


# Datenmodell

@dataclass
class Posten:
    """Ein Einsatz oder ein loses Werkzeug in einer Schublade. `extra` hält Felder, die dieses Modul nicht deutet,
    darunter die Plätze eines Einsatzes im Raster (`extra["plaetze"]`, siehe `platzierung.py`). Es gilt immer
    `anzahl >= len(plaetze)`."""
    kennung: str
    anzahl: int = 1
    extra: dict = field(default_factory=dict)

    def nach_json(self) -> dict:
        return {**self.extra, "kennung": self.kennung, "anzahl": self.anzahl}

    @classmethod
    def aus_json(cls, d) -> Posten:
        if not isinstance(d, dict):
            raise ValueError(tx("schubladen.fehler.eintrag_kein_objekt"))
        kennung = d.get("kennung")
        if not isinstance(kennung, str) or not kennung:
            raise ValueError(tx("schubladen.fehler.eintrag_ohne_kennung"))
        anzahl = _ganzzahl(d.get("anzahl", 1), tx("schubladen.feld.anzahl"))
        plaetze = d.get(PLAETZE)
        if isinstance(plaetze, list):           # die Plätze sind die Wahrheit: nie weniger Exemplare als Plätze
            anzahl = max(anzahl, sum(1 for e in plaetze if isinstance(e, dict)))
        return cls(kennung, anzahl, {k: v for k, v in d.items() if k not in ("kennung", "anzahl")})


@dataclass
class Innenmass:
    """Innenmaß in mm; None heißt nicht angegeben. `hoehe` ist die nutzbare Höhe."""
    breite: float | None = None
    tiefe: float | None = None
    hoehe: float | None = None

    @property
    def leer(self) -> bool:
        return self.breite is None and self.tiefe is None and self.hoehe is None

    def nach_json(self) -> dict | None:
        if self.leer:
            return None
        return {k: v for k, v in (("breite", self.breite), ("tiefe", self.tiefe), ("hoehe", self.hoehe))
                if v is not None}

    @classmethod
    def aus_json(cls, d) -> Innenmass:
        if d is None:
            return cls()
        if not isinstance(d, dict):
            raise ValueError(tx("schubladen.fehler.innenmass_kein_objekt"))
        return cls(_mass(d.get("breite"), tx("schubladen.feld.breite")),
                   _mass(d.get("tiefe"), tx("schubladen.feld.tiefe")),
                   _mass(d.get("hoehe"), tx("schubladen.feld.hoehe")))

    def text(self) -> str:
        if self.leer:
            return ""
        teile = [(lambda w: tx("schubladen.innenmass.breite", wert=w), self.breite),
                 (lambda w: tx("schubladen.innenmass.tiefe", wert=w), self.tiefe),
                 (lambda w: tx("schubladen.innenmass.hoehe", wert=w), self.hoehe)]
        return tx("schubladen.innenmass.masse", masse=" × ".join(k(zahl_text(v)) for k, v in teile if v is not None))


BEKANNT = ("format", "kennung", "ort", "schrank", "nummer", "bemerkung", "innenmass", "einsaetze", "werkzeuge",
           STANDARDBINS, "tags")


@dataclass
class Schublade:
    kennung: str
    ort: str
    schrank: int = 1
    nummer: int = 1                 # von oben nach unten gezählt
    bemerkung: str = ""
    innenmass: Innenmass = field(default_factory=Innenmass)
    einsaetze: list[Posten] = field(default_factory=list)
    werkzeuge: list[Posten] = field(default_factory=list)     # lose
    extra: dict = field(default_factory=dict)
    # Alte Standard-Bins (Block 64): ein Posten je Art, Kennung „std:…“. Seit Block 90 nur zum Lesen für die
    # Umwandlung in Einsätze (`standardbins_umwandeln`); bis dahin werden sie unverändert zurückgeschrieben.
    standardbins: list[Posten] = field(default_factory=list)
    # freie Schlagwörter wie bei den Werkzeugen (Block 104); nur im JSON, wenn gesetzt
    tags: list[str] = field(default_factory=list)

    @property
    def platz(self) -> tuple[str, int, int]:
        return ort_schluessel(self.ort), self.schrank, self.nummer

    def liste(self, art: str) -> list[Posten]:
        """`art` ist "einsatz" oder "werkzeug"."""
        if art == "einsatz":
            return self.einsaetze
        if art == "werkzeug":
            return self.werkzeuge
        raise ValueError(f"unbekannte Art {art!r}")

    def anzahl(self, art: str, kennung: str) -> int:
        return sum(p.anzahl for p in self.liste(art) if p.kennung == kennung)

    def nach_json(self) -> dict:
        d = {**self.extra, "format": FORMAT, "kennung": self.kennung, "ort": self.ort, "schrank": self.schrank,
             "nummer": self.nummer, "bemerkung": self.bemerkung, "innenmass": self.innenmass.nach_json(),
             "einsaetze": [p.nach_json() for p in self.einsaetze],
             "werkzeuge": [p.nach_json() for p in self.werkzeuge]}
        if self.standardbins:
            d[STANDARDBINS] = [p.nach_json() for p in self.standardbins]
        if tags_bereinigen(self.tags):
            d["tags"] = tags_bereinigen(self.tags)
        return d

    @classmethod
    def aus_json(cls, d: dict) -> Schublade:
        if not isinstance(d, dict):
            raise ValueError(tx("schubladen.fehler.schublade_kein_objekt"))
        fmt = d.get("format", FORMAT)
        if not isinstance(fmt, int) or fmt > FORMAT:
            raise ValueError(tx("schubladen.fehler.format_neuer", format=fmt, programm=FORMAT))
        ort = ort_bereinigen(d.get("ort") or "") if isinstance(d.get("ort", ""), str) else ""
        if not ort:
            raise ValueError(tx("schubladen.fehler.ohne_ort"))
        listen = {}
        for name in ("einsaetze", "werkzeuge"):
            roh = d.get(name) or []
            if not isinstance(roh, list):
                raise ValueError(tx("schubladen.fehler.keine_liste", name=name))
            listen[name] = [Posten.aus_json(p) for p in roh]
        roh = d.get(STANDARDBINS)
        bins = []
        for eintrag in roh if isinstance(roh, list) else []:
            try:
                bins.append(Posten.aus_json(eintrag))
            except ValueError:                  # Eintrag ohne Kennung: fällt beim nächsten Schreiben weg
                continue
        bemerkung = d.get("bemerkung") or ""
        return cls(kennung=str(d.get("kennung") or ""), ort=ort,
                   schrank=_ganzzahl(d.get("schrank", 1), tx("schubladen.feld.schrank")),
                   nummer=_ganzzahl(d.get("nummer", 1), tx("schubladen.feld.nummer")),
                   bemerkung=bemerkung if isinstance(bemerkung, str) else str(bemerkung),
                   innenmass=Innenmass.aus_json(d.get("innenmass")), einsaetze=listen["einsaetze"],
                   werkzeuge=listen["werkzeuge"], extra={k: v for k, v in d.items() if k not in BEKANNT},
                   standardbins=bins, tags=tags_bereinigen(d.get("tags")))


def posten_setzen(liste: list[Posten], kennung: str, anzahl: int) -> None:
    """Anzahl einer Kennung setzen; 0 entfernt die Zeile, eine neue Kennung kommt ans Ende. Sinkt die Anzahl unter
    die Zahl der Plätze (Block 60), fallen die zuletzt gesetzten Plätze weg."""
    for i, p in enumerate(liste):
        if p.kennung == kennung:
            if anzahl <= 0:
                del liste[i]
            else:
                p.anzahl = anzahl
                plaetze = p.extra.get(PLAETZE)
                if isinstance(plaetze, list) and len(plaetze) > anzahl:
                    p.extra[PLAETZE] = plaetze[:anzahl]
            return
    if anzahl > 0:
        liste.append(Posten(kennung, anzahl))


# Bestand im Speicher

@dataclass
class Bestand:
    """Alle Schubladen eines Ordners samt Schrankbemerkungen. `pfade` ordnet jeder Kennung ihre Datei zu."""
    schubladen: list[Schublade] = field(default_factory=list)
    bemerkungen: dict[tuple[str, int], str] = field(default_factory=dict)      # (Ortsschlüssel, Schrank)
    pfade: dict[str, Path] = field(default_factory=dict)
    hinweise: list[str] = field(default_factory=list)

    def kopie(self) -> Bestand:
        return Bestand(copy.deepcopy(self.schubladen), dict(self.bemerkungen), dict(self.pfade), list(self.hinweise))

    def finden(self, kennung: str) -> Schublade | None:
        return next((s for s in self.schubladen if s.kennung == kennung), None)

    def kennungen(self) -> set[str]:
        return {s.kennung for s in self.schubladen}

    # Orte und Schränke

    def orte(self) -> list[str]:
        """Vorhandene Orte in der Schreibweise der Schubladen, natürlich sortiert."""
        gesehen: dict[str, str] = {}
        for s in self.schubladen:
            gesehen.setdefault(ort_schluessel(s.ort), s.ort)
        return sorted(gesehen.values(), key=natuerlich)

    def ort_name(self, ort: str, ausser: str | None = None) -> str:
        """Schreibweise eines vorhandenen Orts (ohne die Schublade `ausser`), sonst der bereinigte Text."""
        schluessel = ort_schluessel(ort)
        for s in self.schubladen:
            if s.kennung != ausser and ort_schluessel(s.ort) == schluessel:
                return s.ort
        return ort_bereinigen(ort)

    def schraenke(self, ort: str) -> list[int]:
        schluessel = ort_schluessel(ort)
        return sorted({s.schrank for s in self.schubladen if ort_schluessel(s.ort) == schluessel})

    def schubladen_in(self, ort: str, schrank: int | None = None) -> list[Schublade]:
        schluessel = ort_schluessel(ort)
        return sorted((s for s in self.schubladen if ort_schluessel(s.ort) == schluessel
                       and (schrank is None or s.schrank == schrank)),
                      key=lambda s: (s.schrank, s.nummer, s.kennung))

    def schrank_bemerkung(self, ort: str, schrank: int) -> str:
        return self.bemerkungen.get((ort_schluessel(ort), schrank), "")

    def baum(self) -> list[tuple[str, list[tuple[int, str, list[Schublade]]]]]:
        """Ort › Schrank › Schublade, Orte natürlich, Schränke und Nummern numerisch sortiert."""
        return [(ort, [(nr, self.schrank_bemerkung(ort, nr), self.schubladen_in(ort, nr))
                       for nr in self.schraenke(ort)]) for ort in self.orte()]

    def schrank_text(self, ort: str, schrank: int) -> str:
        bemerkung = self.schrank_bemerkung(ort, schrank)
        if bemerkung:
            return tx("schubladen.anzeige.schrank_bemerkung", nr=schrank, bemerkung=bemerkung)
        return tx("schubladen.anzeige.schrank", nr=schrank)

    def anzeige(self, s: Schublade) -> str:
        """„Werkstatt › Schrank 2 (Rollwagen) › Schublade 3“."""
        return PFEIL.join((s.ort, self.schrank_text(s.ort, s.schrank), tx("schubladen.anzeige.schublade", nr=s.nummer)))

    def belegt(self, ort: str, schrank: int, nummer: int, ausser: str | None = None) -> Schublade | None:
        platz = (ort_schluessel(ort), schrank, nummer)
        return next((s for s in self.schubladen if s.platz == platz and s.kennung != ausser), None)

    def naechste_nummer(self, ort: str, schrank: int) -> int:
        """Kleinste freie Nummer im Schrank (ohne Lücken also die nächste nach der letzten)."""
        vergeben = {s.nummer for s in self.schubladen_in(ort, schrank)}
        n = 1
        while n in vergeben:
            n += 1
        return n

    def neue_kennung(self) -> str:
        neu = ab.neue_kennung()
        while neu in self.kennungen():
            neu = ab.neue_kennung()
        return neu

    # Änderungen im Speicher

    def _pruefen(self, s: Schublade) -> None:
        s.ort = ort_bereinigen(s.ort)
        if not s.ort:
            raise ValueError(tx("schubladen.fehler.ort_leer"))
        _ganzzahl(s.schrank, tx("schubladen.feld.schrank"))
        _ganzzahl(s.nummer, tx("schubladen.feld.nummer"))
        s.ort = self.ort_name(s.ort, ausser=s.kennung)
        vorhanden = self.belegt(s.ort, s.schrank, s.nummer, ausser=s.kennung)
        if vorhanden is not None:
            raise ValueError(tx("schubladen.fehler.gibt_es_schon", schublade=self.anzeige(vorhanden)))

    def anlegen(self, s: Schublade) -> Schublade:
        """Neue Schublade aufnehmen. Ohne Kennung bekommt sie eine. Ein Ort, den es in anderer Schreibweise
        schon gibt, übernimmt deren Schreibweise."""
        s = copy.deepcopy(s)
        if not s.kennung or s.kennung in self.kennungen():
            s.kennung = self.neue_kennung()
        self._pruefen(s)
        self.schubladen.append(s)
        self._abgleichen()
        return s

    def ersetzen(self, s: Schublade) -> Schublade:
        """Geänderte Schublade (gleiche Kennung) übernehmen; prüft die Eindeutigkeit des Platzes."""
        s = copy.deepcopy(s)
        alt = self.finden(s.kennung)
        if alt is None:
            raise ValueError(tx("schubladen.fehler.gibt_es_nicht_mehr"))
        self._pruefen(s)
        self.schubladen[self.schubladen.index(alt)] = s
        self._abgleichen()
        return s

    def entfernen(self, kennung: str) -> Schublade:
        s = self.finden(kennung)
        if s is None:
            raise ValueError(tx("schubladen.fehler.gibt_es_nicht_mehr"))
        self.schubladen.remove(s)
        self.pfade.pop(kennung, None)
        self._abgleichen()
        return s

    def _umhaengen(self, betroffen: list[Schublade], ziel: Callable[[Schublade], tuple[str, int]]) -> None:
        """Schubladen an einen neuen Ort oder in einen anderen Schrank; prüft alle gegen die übrigen, bevor sich
        etwas ändert. Schrankbemerkungen ziehen mit (eine vorhandene am Ziel bleibt, wenn sie nicht leer ist)."""
        kennungen = {s.kennung for s in betroffen}
        uebrige = {s.platz: s for s in self.schubladen if s.kennung not in kennungen}
        neue: dict[str, tuple[str, int]] = {}
        for s in betroffen:
            ort, schrank = ziel(s)
            platz = (ort_schluessel(ort), schrank, s.nummer)
            if platz in uebrige:
                raise ValueError(tx("schubladen.fehler.gibt_es_schon", schublade=self.anzeige(uebrige[platz])))
            neue[s.kennung] = (ort, schrank)
        mitnehmen: dict[tuple[str, int], str] = {}
        for s in betroffen:
            ort, schrank = neue[s.kennung]
            text = self.schrank_bemerkung(s.ort, s.schrank)
            if text:
                mitnehmen.setdefault((ort_schluessel(ort), schrank), text)
            s.ort, s.schrank = ort, schrank
        for schluessel, text in mitnehmen.items():
            if not self.bemerkungen.get(schluessel):
                self.bemerkungen[schluessel] = text
        self._abgleichen()

    def ort_umbenennen(self, alt: str, neu: str) -> int:
        """Alle Schubladen eines Orts bekommen den neuen Namen, in einem Schritt. Gibt es den neuen Ort schon,
        kommen die Schränke dazu, sofern keine Schublade dort ihren Platz schon besetzt. Liefert die Anzahl."""
        neu = ort_bereinigen(neu)
        if not neu:
            raise ValueError(tx("schubladen.fehler.ort_leer"))
        betroffen = self.schubladen_in(alt)
        if not betroffen:
            raise ValueError(tx("schubladen.fehler.ort_fehlt", ort=alt))
        if ort_schluessel(neu) != ort_schluessel(alt):
            neu = self.ort_name(neu)            # vorhandener Ort: dessen Schreibweise
        self._umhaengen(betroffen, lambda s: (neu, s.schrank))
        return len(betroffen)

    def schrank_verschieben(self, ort: str, schrank: int, neuer_ort: str, neue_nummer: int) -> int:
        """Einen Schrank umnummerieren oder an einen anderen Ort stellen, alle Schubladen darin in einem Schritt."""
        neuer_ort = ort_bereinigen(neuer_ort)
        if not neuer_ort:
            raise ValueError(tx("schubladen.fehler.ort_leer"))
        neue_nummer = _ganzzahl(neue_nummer, tx("schubladen.feld.schrank"))
        betroffen = self.schubladen_in(ort, schrank)
        if not betroffen:
            raise ValueError(tx("schubladen.fehler.schrank_fehlt", schrank=schrank, ort=ort))
        # Gleicher Ort: Schreibweise bleibt (umbenannt wird der Ort als Ganzes); anderer Ort: dessen Schreibweise
        neuer_ort = betroffen[0].ort if ort_schluessel(neuer_ort) == ort_schluessel(ort) else self.ort_name(neuer_ort)
        self._umhaengen(betroffen, lambda s: (neuer_ort, neue_nummer))
        return len(betroffen)

    def schrank_bemerkung_setzen(self, ort: str, schrank: int, text: str) -> None:
        if not self.schubladen_in(ort, schrank):
            raise ValueError(tx("schubladen.fehler.schrank_fehlt", schrank=schrank, ort=ort))
        self.bemerkungen[(ort_schluessel(ort), schrank)] = " ".join(text.split())

    def _abgleichen(self) -> None:
        """Schränke folgen den Schubladen: jeder belegte Schrank hat einen Eintrag, leere verschwinden."""
        belegt = {(ort_schluessel(s.ort), s.schrank) for s in self.schubladen}
        for schluessel in list(self.bemerkungen):
            if schluessel not in belegt:
                del self.bemerkungen[schluessel]
        for schluessel in belegt:
            self.bemerkungen.setdefault(schluessel, "")

    def schraenke_json(self) -> dict | None:
        """Inhalt von `schraenke.json`; None, wenn es keinen Schrank gibt."""
        eintraege = []
        for ort, schraenke in self.baum():
            for nr, bemerkung, _liste in schraenke:
                eintraege.append({"ort": ort, "schrank": nr, "bemerkung": bemerkung})
        return {"format": FORMAT, "schraenke": eintraege} if eintraege else None

    # Bezüge (S12, S74; Block 54 sucht darüber)

    def mit(self, art: str, kennung: str) -> list[tuple[Schublade, int]]:
        """Schubladen, in denen der Einsatz (`art` "einsatz") liegt, mit Anzahl, sortiert wie
        der Baum."""
        treffer = [(s, s.anzahl(art, kennung)) for s in self.schubladen]
        treffer = [(s, n) for s, n in treffer if n > 0]
        return sorted(treffer, key=lambda t: (natuerlich(t[0].ort), t[0].schrank, t[0].nummer))


# Dateien

def lesen(ordner: Path | None) -> Bestand:
    """Ordner Schubladen einlesen. Ein fehlender Ordner ist leer und wird nicht angelegt. Dateien, die sich nicht
    lesen lassen, und Schubladen auf demselben Platz stehen als Hinweis da."""
    if ordner is None:
        return Bestand()
    ordner = Path(ordner)
    verz = ab.einlesen(ordner, Schublade.aus_json, ausser=(SCHRAENKE,))
    bestand = Bestand(hinweise=list(verz.hinweise))
    plaetze: dict[tuple[str, int, int], ab.Datei] = {}
    for d in verz.dateien:
        s = Schublade.aus_json(d.daten)                 # beim Einlesen geprüft
        s.kennung = d.kennung
        if s.platz in plaetze:
            bestand.hinweise.append(tx("schubladen.hinweis.gleicher_platz", datei=d.pfad.name,
                                       andere=plaetze[s.platz].pfad.name, ort=s.ort, schrank=s.schrank,
                                       nummer=s.nummer))
        plaetze.setdefault(s.platz, d)
        bestand.schubladen.append(s)
        bestand.pfade[s.kennung] = d.pfad
    pfad = ordner / SCHRAENKE
    if pfad.is_file():
        try:
            roh = ab.lesen(pfad)
            for e in roh.get("schraenke") or []:
                if isinstance(e, dict) and isinstance(e.get("ort"), str) and isinstance(e.get("schrank"), int):
                    bestand.bemerkungen[(ort_schluessel(e["ort"]), e["schrank"])] = str(e.get("bemerkung") or "")
        except (ValueError, AttributeError) as fehler:
            bestand.hinweise.append(f"{SCHRAENKE}: {fehler}")
    bestand._abgleichen()
    return bestand


def _bytes(daten: dict) -> bytes:
    return json.dumps(daten, ensure_ascii=False, indent=2).encode("utf-8")


def _inhalt(pfad: Path) -> bytes | None:
    return pfad.read_bytes() if pfad.is_file() else None


def _setzen(pfad: Path, inhalt: bytes | None) -> None:
    if inhalt is None:
        if pfad.exists():
            pfad.unlink()
        return
    pfad.parent.mkdir(parents=True, exist_ok=True)
    dateien.schreiben(pfad, inhalt)


@dataclass
class Aenderung:
    """Dateien, die sich durch eine Aktion ändern: Pfad -> (Inhalt vorher, Inhalt nachher), None heißt keine Datei."""
    dateien: dict[Path, tuple[bytes | None, bytes | None]] = field(default_factory=dict)

    @property
    def leer(self) -> bool:
        return not self.dateien

    def anwenden(self) -> None:
        for pfad, (_vorher, nachher) in self.dateien.items():
            _setzen(pfad, nachher)

    def zuruecknehmen(self) -> None:
        for pfad, (vorher, _nachher) in self.dateien.items():
            _setzen(pfad, vorher)


def dateistamm(s: Schublade) -> str:
    """Vorschlag für den Dateinamen einer neuen Schublade: „Werkstatt-2-3“."""
    return ab.dateiname(f"{s.ort}-{s.schrank}-{s.nummer}", "Schublade")


def aenderung(ordner: Path, alt: Bestand, neu: Bestand) -> Aenderung:
    """Dateien zwischen zwei Ständen. Nur geänderte Schubladen werden geschrieben, neue bekommen eine Datei
    „Ort-Schrank-Nummer.json“ (bei Belegung mit Zähler), entfernte verlieren ihre. `neu.pfade` wird ergänzt."""
    ordner = Path(ordner)
    dateien: dict[Path, tuple[bytes | None, bytes | None]] = {}
    geplant: set[str] = set()
    for s in neu.schubladen:
        vorher = alt.finden(s.kennung)
        if vorher is not None and vorher == s and s.kennung in alt.pfade:
            neu.pfade[s.kennung] = alt.pfade[s.kennung]
            continue
        pfad = alt.pfade.get(s.kennung) or neu.pfade.get(s.kennung)
        if pfad is None:
            stamm, n = dateistamm(s), 2
            pfad = ab.freier_pfad(ordner, stamm)
            while pfad.name.casefold() in geplant:
                pfad = ab.freier_pfad(ordner, f"{stamm} ({n})")
                n += 1
        geplant.add(pfad.name.casefold())
        neu.pfade[s.kennung] = pfad
        dateien[pfad] = (_inhalt(pfad), _bytes(s.nach_json()))
    for s in alt.schubladen:
        if neu.finden(s.kennung) is None and s.kennung in alt.pfade:
            pfad = alt.pfade[s.kennung]
            dateien[pfad] = (_inhalt(pfad), None)
    schraenke_neu = neu.schraenke_json()
    if schraenke_neu != alt.schraenke_json() or (schraenke_neu is None and (ordner / SCHRAENKE).exists()):
        pfad = ordner / SCHRAENKE
        dateien[pfad] = (_inhalt(pfad), None if schraenke_neu is None else _bytes(schraenke_neu))
    return Aenderung({p: v for p, v in dateien.items() if v[0] != v[1]})


# Einsätze in Schubladen

def einsatz_hoehe_mm(daten: dict, eintraege: dict) -> float | None:
    """Gesamthöhe eines Einsatzes in mm samt Stapellippe; steht die Höhe auf automatisch, die aus den Taschen
    (wie die Liste im Reiter Einsätze). None, wenn sie sich nicht rechnen lässt."""
    from . import einsatzmodell as em
    try:
        e = em.einsatz_aus_daten(daten)
        return em.schale(e, em.taschen(e, eintraege)[0]).gesamthoehe_mm
    except (ValueError, KeyError, TypeError):
        return None


def hoehenwarnungen(s: Schublade, hoehe: Callable[[str], float | None], name: Callable[[str], str]) -> list[str]:
    """Warnungen für Einsätze, die höher sind als die nutzbare Höhe der Schublade (S48)."""
    grenze = s.innenmass.hoehe
    if grenze is None:
        return []
    warnungen = []
    for p in s.einsaetze:
        h = hoehe(p.kennung)
        if h is not None and h > grenze + 1e-9:
            warnungen.append(tx("schubladen.hinweis.zu_hoch", name=name(p.kennung), hoehe=zahl_text(h),
                                grenze=zahl_text(grenze)))
    return warnungen


def fundorte(bestand: Bestand, art: str, kennung: str) -> list[tuple[str, str]]:
    """Fundorte eines Einsatzes als (Zeile, Kennung der Schublade): „Werkstatt › Schrank 2 › Schublade 3 (2×)“. Die
    Kennung ist das Sprungziel in den Reiter Schubladen (S49). Lose Werkzeuge in alten Dateien zählen nicht mehr
    (S87): für `art` "werkzeug" gibt es keine Fundorte."""
    if art != "einsatz":
        return []
    return [(tx("schubladen.anzeige.fundort_anzahl", fundort=bestand.anzeige(s), anzahl=n) if n > 1
             else bestand.anzeige(s), s.kennung) for s, n in bestand.mit(art, kennung)]


def fundort_zeilen(bestand: Bestand, art: str, kennung: str) -> list[str]:
    """Zeilen für „Liegt in“ und die Rückfragen beim Löschen, siehe `fundorte`."""
    return [text for text, _k in fundorte(bestand, art, kennung)]
