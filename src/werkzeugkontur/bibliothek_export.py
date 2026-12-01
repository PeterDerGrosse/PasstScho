# SPDX-License-Identifier: GPL-3.0-or-later
"""Export und Import ganzer Bibliotheken als ZIP (Suite S86, S67).

Das Modul kennt kein Qt. Ein Export packt einen Bereich des Hauptordners (Werkzeuge = `Bibliothek/`, Einsätze =
`Einsätze/`, Schubladen = `Schubladen/`) samt einer kleinen Kennungsdatei (`KENNUNG`: Programm, Bereich, Format, Datum,
Programmversion). Der Import führt zusammen und löscht nie etwas:

- Erkannt wird an der Kennung in der Datei (Werkzeug-, Einsatz-, Schubladenkennung), nicht am Dateinamen.
- Neue Kennungen kommen dazu. Ist ein Dateiname schon mit anderer Kennung belegt, bekommt die Kopie einen freien Namen.
- Gibt es eine Kennung schon, gilt die Entscheidung für alle: `ERSETZEN` schreibt die Dateien des Eintrags in die
  vorhandene Stelle (überzählige Dateien dort bleiben), `UEBERSPRINGEN` lässt ihn, wie er ist.
- `listen.json` der Werkzeuge und `schraenke.json` der Schubladen werden vereinigt, nie ersetzt.
- `Bibliothek/Fotos/` (Kopien der Herkunftsfotos, Block 110) ist kein Werkzeug: Der Export packt den Ordner mit, der
  Import kopiert fehlende Fotos dazu, auch wenn die Werkzeuge dazu übersprungen oder ersetzt werden. Vorhandene Dateien
  bleiben (gleicher Ordnername heißt gleicher Inhalt).
- Verweisen Einsätze auf Werkzeuge oder Schubladen auf Einsätze und Werkzeuge, die es im Ziel nicht gibt, steht das im
  Bericht; importiert wird trotzdem.

`vorschau` prüft nur (neu, Konflikt, fehlerhaft), `importieren` führt aus. Eine ZIP, die nicht zum Bereich passt, keine
Kennungsdatei hat oder einen Pfad außerhalb enthält (zip-slip), wird ganz abgelehnt (ValueError), bevor etwas geschrieben wird.
"""

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from . import __version__, dateien
from . import ablage as ab
from . import sicherung as si
from .anzeigetexte import Texte
from .bibliothek import DATEI_LISTEN, DATEI_WERKZEUG, FORMAT as BIBLIOTHEK_FORMAT, ORDNER_FOTOS, STARTKATEGORIEN
from .sprache import tx

KENNUNG = "werkzeugkontur_export.json"      # bleibt nach der Umbenennung (Block 119), sonst passen alte ZIPs nicht
# Im Kopf der ZIP steht weiter „Werkzeugkontur“: Stände vor Block 119 prüfen genau diesen Wert und könnten neue
# Exporte sonst nicht importieren. Nur der Dateiname-Vorschlag trägt den neuen Namen.
PROGRAMM = "Werkzeugkontur"
DATEINAME_PROGRAMM = "PasstScho"
PROGRAMME_LESEN = frozenset({PROGRAMM, DATEINAME_PROGRAMM})   # Import: beide Namen, falls je „PasstScho“ im Kopf steht
FORMAT = 1

WERKZEUGE, EINSAETZE, SCHUBLADEN = "werkzeuge", "einsaetze", "schubladen"
BEREICHE = (WERKZEUGE, EINSAETZE, SCHUBLADEN)
# Anzeige-Namen der Bereiche (auch im Vorschlag für den Dateinamen der ZIP)
NAMEN = Texte({WERKZEUGE: lambda: tx("bibliothek.export.bereich.werkzeuge"),
               EINSAETZE: lambda: tx("bibliothek.export.bereich.einsaetze"),
               SCHUBLADEN: lambda: tx("bibliothek.export.bereich.schubladen")})
ORDNER = {WERKZEUGE: ab.BIBLIOTHEK, EINSAETZE: ab.EINSAETZE, SCHUBLADEN: ab.SCHUBLADEN}

ERSETZEN, UEBERSPRINGEN = "ersetzen", "ueberspringen"
NEU, KONFLIKT, FEHLERHAFT = "neu", "konflikt", "fehlerhaft"
SCHRAENKE = "schraenke.json"
FOTO_ORDNER_MUSTER = re.compile(r"^[0-9a-f]{12}$")      # Fotos/<Prüfsumme>/ (Block 110)


def ordner(hauptordner: Path, bereich: str) -> Path:
    return Path(hauptordner) / ORDNER[bereich]


def vorschlag_name(bereich: str, datum: datetime | None = None) -> str:
    """`PasstScho_Werkzeuge_2026-11-23.zip`"""
    return f"{DATEINAME_PROGRAMM}_{NAMEN[bereich]}_{(datum or datetime.now()):%Y-%m-%d}.zip"


# Ergebnisse

@dataclass(frozen=True)
class Posten:
    kennung: str
    name: str
    status: str                         # NEU, KONFLIKT, FEHLERHAFT
    hinweis: str = ""


@dataclass(frozen=True)
class Vorschau:
    bereich: str
    posten: list[Posten]
    datum: str = ""

    def mit_status(self, status: str) -> list[Posten]:
        return [p for p in self.posten if p.status == status]

    @property
    def neu(self) -> int:
        return len(self.mit_status(NEU))

    @property
    def konflikte(self) -> int:
        return len(self.mit_status(KONFLIKT))

    @property
    def fehlerhaft(self) -> int:
        return len(self.mit_status(FEHLERHAFT))


@dataclass
class Bericht:
    bereich: str
    importiert: int = 0
    ersetzt: int = 0
    uebersprungen: int = 0
    fehlerhaft: int = 0
    dateien_vereinigt: bool = False     # listen.json oder schraenke.json neu geschrieben
    fotos: int = 0                      # dazukopierte Dateien unter Bibliothek/Fotos (Block 110)
    umbenannt: int = 0                  # davon neu importierte unter anderem Dateinamen
    fehlende_verweise: list[tuple[str, int]] = field(default_factory=list)   # (Name, Zahl fehlender Verweise)
    hinweise: list[str] = field(default_factory=list)

    @property
    def geaendert(self) -> bool:
        return bool(self.importiert or self.ersetzt or self.dateien_vereinigt or self.fotos)

    def text(self, zeilen_max: int = 8) -> str:
        werte = dict(bereich=NAMEN[self.bereich], importiert=self.importiert, ersetzt=self.ersetzt,
                     uebersprungen=self.uebersprungen, fehlerhaft=self.fehlerhaft)
        zeilen = [tx("bibliothek.export.bericht.ergebnis_fehlerhaft", **werte) if self.fehlerhaft
                  else tx("bibliothek.export.bericht.ergebnis", **werte)]
        if self.umbenannt:
            zeilen.append(tx("bibliothek.export.bericht.umbenannt", n=self.umbenannt))
        if self.fotos:
            zeilen.append(tx("bibliothek.export.bericht.fotos", n=self.fotos))
        if self.fehlende_verweise:
            zeilen.append(tx("bibliothek.export.bericht.verweise_werkzeuge") if self.bereich == EINSAETZE
                          else tx("bibliothek.export.bericht.verweise_einsaetze") if self.bereich == SCHUBLADEN
                          else tx("bibliothek.export.bericht.verweise_eintraege"))
            zeilen += [f"  {name}: {n}" for name, n in self.fehlende_verweise[:zeilen_max]]
            if len(self.fehlende_verweise) > zeilen_max:
                zeilen.append("  " + tx("bibliothek.export.bericht.weitere",
                                        n=len(self.fehlende_verweise) - zeilen_max))
        zeilen += self.hinweise[:zeilen_max]
        return "\n".join(zeilen)


# Export

def exportieren(hauptordner: Path, bereich: str, ziel_zip: Path, jetzt: datetime | None = None) -> Path:
    """Bereich als ZIP schreiben (erst unter Zwischennamen, dann an den Zielnamen; eine vorhandene Datei wird
    ersetzt, das hat der Nutzer im Dateidialog bestätigt). Wirft ValueError bei unbekanntem Bereich oder wenn sich
    nicht schreiben lässt."""
    if bereich not in BEREICHE:
        raise ValueError(tx("bibliothek.export.fehler.bereich_unbekannt", bereich=repr(bereich)))
    hauptordner, ziel_zip = Path(hauptordner), Path(ziel_zip)
    quelle = ordner(hauptordner, bereich)
    jetzt = jetzt or datetime.now()
    kopf = {"programm": PROGRAMM, "bereich": bereich, "format": FORMAT, "datum": jetzt.isoformat(timespec="seconds"),
            "version": __version__}
    zwischen = ziel_zip.with_name(ziel_zip.name + si.ZWISCHEN_ENDUNG)
    try:
        ziel_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zwischen, "w", zipfile.ZIP_DEFLATED) as archiv:
            archiv.writestr(KENNUNG, json.dumps(kopf, ensure_ascii=False, indent=2))
            if quelle.is_dir():
                for pfad in si._dateien(quelle):
                    if pfad == ziel_zip or pfad == zwischen:
                        continue
                    if bereich == EINSAETZE and pfad.suffix.casefold() == ".step" and pfad.with_suffix(".json").exists():
                        continue                    # exaktes Modell (Block 84) entsteht beim Öffnen neu
                    try:
                        archiv.write(pfad, f"{ORDNER[bereich]}/{pfad.relative_to(quelle).as_posix()}")
                    except FileNotFoundError:
                        continue
        dateien.ersetzen(zwischen, ziel_zip)
    except (OSError, zipfile.BadZipFile) as fehler:
        try:
            zwischen.unlink()
        except OSError:
            pass
        raise ValueError(tx("bibliothek.export.fehler.exportieren", ziel=ziel_zip, fehler=fehler)) from fehler
    return ziel_zip


# Lesen der ZIP

@dataclass
class _Einheit:
    """Was zusammen importiert wird: ein Werkzeugordner, ein Einsatz (JSON mit Vorschaubild) oder eine Schublade."""
    stamm: str                                           # Ordnername bzw. Dateistamm in der ZIP
    dateien: list[tuple[zipfile.ZipInfo, tuple[str, ...]]]   # Eintrag, Pfad unterhalb der Einheit
    kennung: str = ""
    name: str = ""
    daten: dict | None = None
    fehler: str = ""


@dataclass
class _Paket:
    archiv: zipfile.ZipFile
    bereich: str
    datum: str
    einheiten: list[_Einheit]
    listen: bytes | None = None
    schraenke: bytes | None = None
    fotos: list[tuple[zipfile.ZipInfo, tuple[str, ...]]] = field(default_factory=list)   # (Eintrag, Pfad unter Fotos/)
    hinweise: list[str] = field(default_factory=list)


def _zip_oeffnen(zip_pfad: Path, bereich: str | None) -> tuple[zipfile.ZipFile, dict, str]:
    zip_pfad = Path(zip_pfad)
    try:
        archiv = zipfile.ZipFile(zip_pfad)
    except (OSError, zipfile.BadZipFile) as fehler:
        raise ValueError(tx("bibliothek.export.fehler.oeffnen", datei=zip_pfad.name, fehler=fehler)) from fehler
    try:
        for info in archiv.infolist():
            si._sicherer_pfad(info.filename)             # zip-slip: die ganze ZIP wird abgelehnt
        try:
            kopf = json.loads(archiv.read(KENNUNG).decode("utf-8"))
            if not isinstance(kopf, dict) or kopf.get("programm") not in PROGRAMME_LESEN:
                raise ValueError("falsches Programm")
        except (KeyError, ValueError, UnicodeDecodeError) as fehler:
            raise ValueError(tx("bibliothek.export.fehler.keine_bibliothekszip", datei=zip_pfad.name)) from fehler
        gefunden = kopf.get("bereich")
        if gefunden not in BEREICHE:
            raise ValueError(tx("bibliothek.export.fehler.kein_bereich", datei=zip_pfad.name))
        if bereich is not None and gefunden != bereich:
            raise ValueError(tx("bibliothek.export.fehler.falscher_bereich", datei=zip_pfad.name,
                                gefunden=NAMEN[gefunden], bereich=NAMEN[bereich]))
        if not isinstance(kopf.get("format"), int) or kopf["format"] > FORMAT:
            raise ValueError(tx("bibliothek.export.fehler.neuere_version", datei=zip_pfad.name,
                                format=kopf.get("format")))
    except Exception:
        archiv.close()
        raise
    return archiv, kopf, gefunden


def _json(archiv: zipfile.ZipFile, info: zipfile.ZipInfo) -> dict:
    daten = json.loads(archiv.read(info).decode("utf-8"))
    if not isinstance(daten, dict):
        raise ValueError(tx("bibliothek.export.fehler.enthaelt_kein_objekt"))
    return daten


def _pruefen(bereich: str, daten: dict) -> None:
    """Wirft ValueError, wenn der Inhalt nicht zum Bereich passt."""
    if bereich == WERKZEUGE:
        from .bibliothek import Eintrag
        Eintrag.aus_json(daten)
    elif bereich == EINSAETZE:
        from .einsatzmodell import Einsatz
        Einsatz.aus_json(daten)
    else:
        from .schubladen import Schublade
        Schublade.aus_json(daten)


def _paket(zip_pfad: Path, bereich: str | None) -> _Paket:
    archiv, kopf, bereich = _zip_oeffnen(zip_pfad, bereich)
    wurzel = ORDNER[bereich]
    paket = _Paket(archiv, bereich, str(kopf.get("datum") or ""), [])
    gruppen: dict[str, _Einheit] = {}
    ignoriert = 0
    for info in archiv.infolist():
        if info.is_dir():
            continue
        teile = si._sicherer_pfad(info.filename).parts
        if teile == (KENNUNG,):
            continue
        if len(teile) < 2 or teile[0] != wurzel or si._ausgeschlossen(teile[-1]):
            ignoriert += 1
            continue
        innen = teile[1:]
        if bereich == WERKZEUGE:
            if len(innen) == 1:
                if innen[0].casefold() == DATEI_LISTEN:
                    paket.listen = archiv.read(info)
                else:
                    ignoriert += 1
                continue
            if innen[0].casefold() == ORDNER_FOTOS.casefold():
                if len(innen) == 3 and FOTO_ORDNER_MUSTER.match(innen[1]):   # Fotos/<Prüfsumme>/<Datei>
                    paket.fotos.append((info, innen[1:]))
                else:
                    ignoriert += 1
                continue
            einheit = gruppen.setdefault(innen[0], _Einheit(innen[0], []))
            einheit.dateien.append((info, innen[1:]))
        else:
            if len(innen) != 1:
                ignoriert += 1
                continue
            datei = PurePosixPath(innen[0])
            if datei.name.casefold() == SCHRAENKE and bereich == SCHUBLADEN:
                paket.schraenke = archiv.read(info)
                continue
            if datei.suffix.casefold() == ".json":
                einheit = gruppen.setdefault(datei.stem, _Einheit(datei.stem, []))
                einheit.dateien.insert(0, (info, (datei.name,)))
            elif bereich == EINSAETZE and datei.suffix.casefold() == ".png":
                gruppen.setdefault(datei.stem, _Einheit(datei.stem, [])).dateien.append((info, (datei.name,)))
            else:
                ignoriert += 1
    if ignoriert:
        paket.hinweise.append(tx("bibliothek.export.hinweis.ignoriert", n=ignoriert, bereich=NAMEN[bereich]))
    gesehen: dict[str, str] = {}
    for stamm in sorted(gruppen, key=str.casefold):
        einheit = gruppen[stamm]
        einheit.name = stamm
        hauptdatei = next((i for i, rel in einheit.dateien
                           if (rel == (DATEI_WERKZEUG,) if bereich == WERKZEUGE else rel[-1].casefold().endswith(".json"))),
                          None)
        try:
            if hauptdatei is None:
                raise ValueError(tx("bibliothek.export.fehler.keine_json") if bereich != WERKZEUGE
                                 else tx("bibliothek.export.fehler.ohne_datei", datei=DATEI_WERKZEUG))
            daten = _json(archiv, hauptdatei)
            _pruefen(bereich, daten)
            kennung = daten.get("kennung")
            if not isinstance(kennung, str) or not kennung:
                raise ValueError(tx("bibliothek.export.fehler.ohne_kennung"))
            if kennung in gesehen:
                raise ValueError(tx("bibliothek.export.fehler.kennung_doppelt", kennung=kennung, stamm=gesehen[kennung]))
            gesehen[kennung] = stamm
            einheit.kennung, einheit.daten = kennung, daten
            einheit.name = (tx("bibliothek.export.schublade", ort=daten.get("ort"), schrank=daten.get("schrank"),
                               nummer=daten.get("nummer"))
                            if bereich == SCHUBLADEN else str(daten.get("name") or stamm))
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeDecodeError, zipfile.BadZipFile) as fehler:
            einheit.fehler = f"{stamm}: {fehler}"
        paket.einheiten.append(einheit)
    return paket


# Bestand im Ziel

def _vorhandene(hauptordner: Path, bereich: str) -> dict[str, Path]:
    """Kennung -> Ordner (Werkzeuge) oder JSON-Datei (Einsätze, Schubladen) im Ziel. Liest nur, ändert nichts."""
    wurzel = ordner(hauptordner, bereich)
    ergebnis: dict[str, Path] = {}
    if not wurzel.is_dir():
        return ergebnis
    if bereich == WERKZEUGE:
        kandidaten = [(p / DATEI_WERKZEUG, p) for p in sorted(wurzel.iterdir())
                      if p.is_dir() and p.name.casefold() != ORDNER_FOTOS.casefold()]
    else:
        kandidaten = [(p, p) for p in sorted(wurzel.glob("*.json"))
                      if p.is_file() and not (bereich == SCHUBLADEN and p.name.casefold() == SCHRAENKE)]
    for datei, ziel in kandidaten:
        try:
            kennung = ab.lesen(datei).get("kennung")
        except (ValueError, OSError):
            continue
        if isinstance(kennung, str) and kennung:
            ergebnis.setdefault(kennung, ziel)
    return ergebnis


def vorschau(hauptordner: Path, zip_pfad: Path, bereich: str | None = None) -> Vorschau:
    """Nur prüfen: je Eintrag der ZIP neu, Konflikt (Kennung gibt es im Ziel) oder fehlerhaft. Schreibt nichts.
    Wirft ValueError bei einer ZIP, die nicht passt."""
    paket = _paket(zip_pfad, bereich)
    with paket.archiv:
        vorhanden = _vorhandene(hauptordner, paket.bereich)
        posten = []
        for e in paket.einheiten:
            if e.fehler:
                posten.append(Posten("", e.stamm, FEHLERHAFT, e.fehler))
            else:
                posten.append(Posten(e.kennung, e.name, KONFLIKT if e.kennung in vorhanden else NEU))
    return Vorschau(paket.bereich, posten, paket.datum)


# Import

def _begriffe(werte) -> list[str]:
    return [" ".join(str(w).split()) for w in werte if " ".join(str(w).split())] if isinstance(werte, list) else []


def _vereinigt(alt: list[str], neu: list[str]) -> list[str]:
    ergebnis, belegt = list(alt), {w.casefold() for w in alt}
    for w in neu:
        if w.casefold() not in belegt:
            ergebnis.append(w)
            belegt.add(w.casefold())
    return ergebnis


def listen_vereinigen(vorhanden: dict | None, neu: dict) -> dict:
    """`listen.json` vereinigen: Werte des Ziels bleiben in ihrer Reihenfolge, neue kommen ans Ende (Groß und klein
    gelten als gleich); Artikelnummern je Hersteller. Fehlt die Datei im Ziel, zählen die Startkategorien als vorhanden."""
    basis = dict(vorhanden) if isinstance(vorhanden, dict) else {"format": BIBLIOTHEK_FORMAT,
                                                                  "kategorie": list(STARTKATEGORIEN)}
    ergebnis = {"format": basis.get("format", BIBLIOTHEK_FORMAT)}      # Reihenfolge wie beim Schreiben im Programm
    for name in ("kategorie", "hersteller"):
        ergebnis[name] = _vereinigt(_begriffe(basis.get(name)), _begriffe(neu.get(name)))
    nummern = {}
    for quelle in (basis.get("artikelnummer"), neu.get("artikelnummer")):
        if isinstance(quelle, dict):
            for hersteller, liste in quelle.items():
                h = " ".join(str(hersteller).split())
                if h:
                    nummern[h] = _vereinigt(nummern.get(h, []), _begriffe(liste))
    ergebnis["artikelnummer"] = nummern
    for name in ("bezeichnung", "tag"):
        ergebnis[name] = _vereinigt(_begriffe(basis.get(name)), _begriffe(neu.get(name)))
    ergebnis.update({k: v for k, v in basis.items() if k not in ergebnis})      # Unbekanntes des Ziels bleibt
    return ergebnis


def _schraenke_vereinigen(vorhanden: bytes | None, neu: bytes, ersetzen: bool) -> dict | None:
    """Schrankeinträge (Ort, Schrank, Bemerkung) vereinigen; ein vorhandener Eintrag bleibt, außer seine Bemerkung ist
    leer (oder `ersetzen` und die neue Bemerkung nicht leer)."""
    def lesen(roh: bytes | None) -> list[dict]:
        try:
            daten = json.loads(roh.decode("utf-8")) if roh else {}
            eintraege = daten.get("schraenke") if isinstance(daten, dict) else None
        except (ValueError, UnicodeDecodeError):
            return []
        return [e for e in eintraege or [] if isinstance(e, dict) and isinstance(e.get("ort"), str)
                and isinstance(e.get("schrank"), int) and not isinstance(e.get("schrank"), bool)]
    alt, zusatz = lesen(vorhanden), lesen(neu)
    index = {(e["ort"].casefold(), e["schrank"]): e for e in alt}
    for e in zusatz:
        schluessel = (e["ort"].casefold(), e["schrank"])
        bisher = index.get(schluessel)
        if bisher is None:
            index[schluessel] = e
            alt.append(e)
        else:
            bem = str(e.get("bemerkung") or "")
            if bem and (ersetzen or not str(bisher.get("bemerkung") or "")):
                bisher["bemerkung"] = bem
    if not alt:
        return None
    roh = {}
    try:
        roh = json.loads(vorhanden.decode("utf-8")) if vorhanden else {}
    except (ValueError, UnicodeDecodeError):
        pass
    basis = {k: v for k, v in roh.items() if k != "schraenke"} if isinstance(roh, dict) else {}
    return {"format": 1, **basis, "schraenke": alt}


def _verweise(bereich: str, daten: dict) -> tuple[list[str], list[str]]:
    """Kennungen der Werkzeuge und der Einsätze, auf die ein Eintrag verweist."""
    def kennungen(schluessel: str) -> list[str]:
        liste = daten.get(schluessel)
        return [p["kennung"] for p in liste if isinstance(p, dict) and isinstance(p.get("kennung"), str)] \
            if isinstance(liste, list) else []
    if bereich == EINSAETZE:
        return kennungen("werkzeuge"), []
    if bereich == SCHUBLADEN:
        return kennungen("werkzeuge"), kennungen("einsaetze")
    return [], []


def _schreiben(archiv: zipfile.ZipFile, info: zipfile.ZipInfo, ziel: Path) -> None:
    dateien.schreiben(ziel, archiv.read(info))
    if info.date_time[0] >= 1980:
        try:
            import os
            zeit = datetime(*info.date_time).timestamp()
            os.utime(ziel, (zeit, zeit))
        except (ValueError, OSError):
            pass


def _freier_ordner(wurzel: Path, name: str) -> Path:
    belegt = {p.name.casefold() for p in wurzel.iterdir()} if wurzel.is_dir() else set()
    kandidat, n = name, 2
    while kandidat.casefold() in belegt:
        kandidat, n = f"{name} ({n})", n + 1
    return wurzel / kandidat


def importieren(hauptordner: Path, zip_pfad: Path, entscheidung: str = UEBERSPRINGEN,
                bereich: str | None = None) -> Bericht:
    """ZIP in den Hauptordner einmischen. `entscheidung` gilt für alle Einträge, deren Kennung es schon gibt;
    `bereich` ist der Bereich, in dem der Nutzer importiert (sonst gilt der der ZIP). Wirft ValueError bei einer ZIP,
    die nicht passt; Fehler einzelner Einträge stehen im Bericht."""
    if entscheidung not in (ERSETZEN, UEBERSPRINGEN):
        raise ValueError(tx("bibliothek.export.fehler.entscheidung_unbekannt", entscheidung=repr(entscheidung)))
    hauptordner = Path(hauptordner)
    paket = _paket(zip_pfad, bereich)
    b = paket.bereich
    bericht = Bericht(b, hinweise=list(paket.hinweise))
    with paket.archiv:
        wurzel = ordner(hauptordner, b)
        vorhanden = _vorhandene(hauptordner, b)
        angelegt: list[_Einheit] = []
        for e in paket.einheiten:
            if e.fehler:
                bericht.fehlerhaft += 1
                bericht.hinweise.append(tx("bibliothek.export.hinweis.fehlerhaft", fehler=e.fehler))
                continue
            konflikt = e.kennung in vorhanden
            if konflikt and entscheidung == UEBERSPRINGEN:
                bericht.uebersprungen += 1
                continue
            try:
                umbenannt = _einheit_schreiben(paket, e, wurzel, vorhanden.get(e.kennung))
            except OSError as fehler:
                bericht.fehlerhaft += 1
                bericht.hinweise.append(tx("bibliothek.export.hinweis.nicht_geschrieben", stamm=e.stamm, fehler=fehler))
                continue
            if konflikt:
                bericht.ersetzt += 1
            else:
                bericht.importiert += 1
                bericht.umbenannt += 1 if umbenannt else 0
            angelegt.append(e)
        if b == WERKZEUGE and paket.fotos:
            _fotos_schreiben(paket, wurzel, bericht)
        if b == WERKZEUGE and paket.listen is not None:
            _listen_schreiben(hauptordner, paket.listen, bericht)
            bericht.dateien_vereinigt = True
        if b == SCHUBLADEN and paket.schraenke is not None:
            try:
                _schraenke_schreiben(wurzel, paket.schraenke, entscheidung == ERSETZEN)
                bericht.dateien_vereinigt = True
            except OSError as fehler:
                bericht.hinweise.append(tx("bibliothek.export.hinweis.datei_nicht_geschrieben", datei=SCHRAENKE,
                                                fehler=fehler))
        if b == SCHUBLADEN:
            _platz_hinweise(wurzel, angelegt, bericht)
        if b in (EINSAETZE, SCHUBLADEN):
            _verweise_pruefen(hauptordner, b, angelegt, bericht)
    return bericht


def _einheit_schreiben(paket: _Paket, e: _Einheit, wurzel: Path, vorhanden: Path | None) -> bool:
    """Dateien einer Einheit schreiben. `vorhanden`: Ort des Eintrags mit gleicher Kennung (dann wird dort ersetzt).
    Liefert True, wenn ein neuer Eintrag unter einem anderen als dem Namen in der ZIP angelegt wurde."""
    umbenannt = False
    if paket.bereich == WERKZEUGE:
        ziel = vorhanden if vorhanden is not None else wurzel / e.stamm
        if vorhanden is None and ziel.exists():
            ziel, umbenannt = _freier_ordner(wurzel, e.stamm), True
        ziel.mkdir(parents=True, exist_ok=True)
        for info, innen in e.dateien:
            pfad = ziel.joinpath(*innen)
            pfad.parent.mkdir(parents=True, exist_ok=True)
            _schreiben(paket.archiv, info, pfad)
        return umbenannt
    wurzel.mkdir(parents=True, exist_ok=True)
    if vorhanden is not None:
        json_pfad = vorhanden
    else:
        json_pfad = ab.freier_pfad(wurzel, ab.dateiname(e.stamm))
        umbenannt = json_pfad.stem != e.stamm
    for info, innen in e.dateien:
        pfad = json_pfad if innen[-1].casefold().endswith(".json") else ab.vorschaupfad(json_pfad)
        if pfad.suffix.casefold() == ".png" and vorhanden is None and pfad.exists():
            continue                                    # Bild ohne Datei im Ziel: nichts überschreiben
        _schreiben(paket.archiv, info, pfad)
    return umbenannt


def _fotos_schreiben(paket: _Paket, wurzel: Path, bericht: Bericht) -> None:
    """Fehlende Dateien unter Fotos/ dazukopieren, unabhängig von der Entscheidung für die Werkzeuge: ein übersprungener
    Eintrag im Ziel kann auf dasselbe Foto verweisen. Vorhandenes bleibt (auch eine Korrektur des Ziels)."""
    fotos = wurzel / ORDNER_FOTOS
    for info, innen in paket.fotos:
        pfad = fotos.joinpath(*innen)
        if not si._unterhalb(pfad, fotos):
            bericht.hinweise.append(tx("bibliothek.export.hinweis.foto_pfad", pfad="/".join(innen)))
            continue
        if pfad.exists():
            continue
        try:
            pfad.parent.mkdir(parents=True, exist_ok=True)
            _schreiben(paket.archiv, info, pfad)
        except OSError as fehler:
            bericht.hinweise.append(tx("bibliothek.export.hinweis.foto_nicht_geschrieben", pfad="/".join(innen),
                                        fehler=fehler))
            continue
        bericht.fotos += 1


def _listen_schreiben(hauptordner: Path, roh: bytes, bericht: Bericht) -> None:
    pfad = ordner(hauptordner, WERKZEUGE) / DATEI_LISTEN
    try:
        neu = json.loads(roh.decode("utf-8"))
        if not isinstance(neu, dict):
            raise ValueError(tx("bibliothek.export.fehler.kein_objekt"))
        try:
            vorhanden = ab.lesen(pfad) if pfad.is_file() else None
        except ValueError:
            vorhanden = None
        ab.json_schreiben(listen_vereinigen(vorhanden, neu), pfad)
    except (ValueError, OSError, UnicodeDecodeError) as fehler:
        bericht.hinweise.append(tx("bibliothek.export.hinweis.nicht_vereinigt", datei=DATEI_LISTEN, fehler=fehler))


def _schraenke_schreiben(wurzel: Path, roh: bytes, ersetzen: bool) -> None:
    pfad = wurzel / SCHRAENKE
    if not pfad.is_file():
        wurzel.mkdir(parents=True, exist_ok=True)
        dateien.schreiben(pfad, roh)                    # nichts zu vereinigen: bitgleich übernehmen
        return
    vorhanden = pfad.read_bytes()
    daten = _schraenke_vereinigen(vorhanden, roh, ersetzen)
    if daten is not None:
        ab.json_schreiben(daten, pfad)


def _platz_hinweise(wurzel: Path, angelegt: list[_Einheit], bericht: Bericht) -> None:
    """Zwei Schubladen mit verschiedener Kennung auf demselben Platz (Ort, Schrank, Nummer) meldet das Programm
    beim Laden als Hinweis; der Bericht nennt es vorher."""
    from .schubladen import Schublade
    plaetze: dict[tuple, list[str]] = {}
    if wurzel.is_dir():
        for p in sorted(wurzel.glob("*.json")):
            if p.name.casefold() == SCHRAENKE:
                continue
            try:
                s = Schublade.aus_json(ab.lesen(p))
            except (ValueError, KeyError, TypeError):
                continue
            plaetze.setdefault(s.platz, []).append(p.name)
    for liste in plaetze.values():
        if len(liste) > 1:
            bericht.hinweise.append(tx("bibliothek.export.hinweis.gleicher_platz", dateien=tx("befunde.trenner").join(liste)))


def _verweise_pruefen(hauptordner: Path, bereich: str, angelegt: list[_Einheit], bericht: Bericht) -> None:
    werkzeuge = set(_vorhandene(hauptordner, WERKZEUGE))
    einsaetze = set(_vorhandene(hauptordner, EINSAETZE)) if bereich == SCHUBLADEN else set()
    for e in angelegt:
        w, s = _verweise(bereich, e.daten or {})
        fehlend = len({k for k in w if k not in werkzeuge}) + len({k for k in s if k not in einsaetze})
        if fehlend:
            bericht.fehlende_verweise.append((e.name, fehlend))
