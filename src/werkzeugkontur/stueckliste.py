# SPDX-License-Identifier: GPL-3.0-or-later
"""Stückliste und Druckauftrag einer Schublade, eines Schranks oder eines Orts (Suite S53, S54), ohne Qt.

Die Stückliste zählt, was für eine Schublade gedruckt und gekauft werden muss:

- Grundplatten: je Kachel Feld, Größe in Einheiten und mm und die Löcher der Variante (`kacheln.kachelung`). Magnete
  und Schrauben zählen genau wie die Kacheln selbst: vier Magnetlöcher je Zelle mit Profil, eine Schraube je Zelle,
  in schmalen Teilzellen nur die Löcher, die mit 1 mm Wand in die Kachel passen.
- Einsätze nach Art: je Einsatz eine Zeile mit Größe „B × T × H“ in Einheiten und der Anzahl aus der Schublade
  (`Posten.anzahl`, also auch nicht platzierte Exemplare; wie viele platziert sind, steht dabei). Magnete und
  Schrauben je Stück aus dem Lochmuster des Einsatzes (`Schale.lochpositionen`).
- Standard-Bins sind seit Block 88 Einsätze mit Fächern und zählen wie jeder Einsatz (die eigene Liste ist mit
  Block 90 entfallen).
- Lose Werkzeuge in alten Schubladendateien kommen nicht vor (S87); sie bleiben nur in der Datei.

„Je Projekt“ (S53) heißt hier: alle Schubladen eines Schranks oder eines Orts aus dem Reiter Schubladen. Ein eigenes
Projekt-Objekt gibt es nicht (S60 ist offen). Einsätze werden dann über alle Schubladen zusammengezählt, Kacheln
bleiben je Schublade.

Der Druckauftrag (S54) schreibt in einen Ordner: alle Kacheln je Schublade mit Druckliste (`kacheln.exportieren`),
je Einsatz eine Datei (3MF, zweifarbig mit zwei Körpern, wenn der Einsatz eine zweite
Farbe hat, oder STL) mit der Anzahl im Namen, und die Stückliste als CSV (UTF-8 mit BOM; Trenner und Dezimalzeichen nach der Sprache, Deutsch Semikolon und Komma) und als Text. Ein Fehler an einer
Datei wird gesammelt, die übrigen Dateien entstehen trotzdem. Weil die Körper dabei ohnehin entstehen, nennt der
Druckauftrag eine grobe Filamentmenge: Volumen der Körper mal Dichte von PLA, also eine Obergrenze bei voller Füllung.
build123d wird erst im Druckauftrag geladen.
"""

from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import ablage as ab
from . import gridmass as gm
from . import kacheln as ka
from . import platzierung as pz
from . import schubladenplan as sp
from . import sprache
from .anzeigetexte import csv_format, saetze, satz
from .schubladen import Bestand, Schublade, zahl_text
from .sprache import tx

DICHTE_PLA_G_CM3 = 1.24
UEBERSTAND_ZUSATZ = "_Ueberstand"           # wie `gui_einsatz.UEBERSTAND_ZUSATZ` (S28b)
FORMATE = ("3mf", "stl")
FORMAT_NAMEN = {"3mf": "3MF", "stl": "STL"}
STUECKLISTE = "Stueckliste"
ORDNER = "Druckauftraege"
MAGNETE = "magnete"                          # Art der Befestigung (Kennung, nicht Anzeige)
SCHRAUBEN = "schrauben"


# Datenmodell

@dataclass(frozen=True)
class EinsatzZeile:
    """Ein Einsatz der Stückliste, über alle Schubladen zusammengezählt. `groesse` None: Einsatz fehlt oder ist
    unlesbar. `schubladen`: (Präfix der Schublade, Anzahl darin)."""
    kennung: str
    name: str
    anzahl: int
    platziert: int
    groesse: tuple[int, int, int] | None = None            # flach (Block 146): Maß und Höhe in mm
    groesse_anzeige: str = ""                             # flach: „84 × 42 × 13 mm“ statt der Einheiten
    ueberstand: str = ""
    zweifarbig: bool = False
    magnete_je: int = 0
    schrauben_je: int = 0
    magnet_mass: tuple[float, float] | None = None       # Durchmesser und Tiefe der Löcher
    schraube_mass: tuple[float, float] | None = None
    fehlende_werkzeuge: tuple[str, ...] = ()
    stamm: str = ""                                       # Dateistamm wie beim Export im Designer
    schrift_hoehe_mm: float | None = None                 # Gesamthöhe, wenn erhabene Schrift sie bestimmt (Block 70)
    schubladen: tuple[tuple[str, int], ...] = ()
    daten: dict | None = field(default=None, compare=False, repr=False)

    @property
    def fehlt(self) -> bool:
        return self.groesse is None

    @property
    def groesse_text(self) -> str:
        if self.groesse is None:
            return "–"
        return self.groesse_anzeige or " × ".join(str(g) for g in self.groesse)

    @property
    def magnete(self) -> int:
        return self.magnete_je * self.anzahl

    @property
    def schrauben(self) -> int:
        return self.schrauben_je * self.anzahl

    def bemerkung(self) -> str:
        teile = [] if self.fehlt else [tx("stueckliste.bemerkung.platziert", platziert=self.platziert,
                                          anzahl=self.anzahl)]
        if self.ueberstand:
            teile.append(tx("stueckliste.bemerkung.ueberstand", ueberstand=self.ueberstand))
        if self.zweifarbig:
            teile.append(tx("stueckliste.bemerkung.zweifarbig"))
        if self.schrift_hoehe_mm is not None:
            teile.append(tx("stueckliste.bemerkung.schrift_hoch", hoehe=ka.hundertstel(self.schrift_hoehe_mm)))
        if self.fehlt:
            teile.append(tx("stueckliste.bemerkung.einsatz_fehlt"))
        if self.fehlende_werkzeuge:
            teile.append(tx("stueckliste.bemerkung.werkzeuge_fehlen", n=len(self.fehlende_werkzeuge)))
        return tx("befunde.trenner").join(teile)


@dataclass(frozen=True)
class SchubladenTeil:
    """Grundplatte einer Schublade in der Stückliste. `plan` und `kachelung` None: kein Innenmaß."""
    schublade: Schublade
    titel: str
    praefix: str
    plan: sp.Plan | None
    kachelung: ka.Kachelung | None

    @property
    def kacheln(self) -> list[ka.Kachel]:
        return self.kachelung.kacheln if self.kachelung is not None else []

    @property
    def variante(self) -> str:
        return self.plan.grundplatte.variante if self.plan is not None else gm.SCHLANK


@dataclass
class Stueckliste:
    titel: str
    praefix: str                                     # für Dateinamen: „Werkstatt-S1-2“, „Werkstatt-S1“, „Werkstatt“
    teile: list[SchubladenTeil]
    einsaetze: list[EinsatzZeile]
    probleme: list[str]
    datum: dt.date = field(default_factory=dt.date.today)

    @property
    def kacheln_anzahl(self) -> int:
        return sum(len(t.kacheln) for t in self.teile)

    @property
    def einsaetze_anzahl(self) -> int:
        return sum(e.anzahl for e in self.einsaetze if not e.fehlt)

    def befestigung(self) -> list[tuple[str, int, int, int]]:
        """Magnete und Schrauben je Art und Maß: (Text, zusammen, davon Grundplatten, davon Einsätze)."""
        return [(text, n, p, e) for _art, text, n, p, e in self.befestigung_arten()]

    def befestigung_arten(self) -> list[tuple[str, str, int, int, int]]:
        """Wie `befestigung`, vorn die Art als Kennung (`MAGNETE` oder `SCHRAUBEN`), damit niemand am Anzeigetext
        unterscheiden muss (Block 123)."""
        summen: dict[str, list] = {}

        def dazu(art: str, text: str, platte: int, einsatz: int) -> None:
            if platte or einsatz:
                s = summen.setdefault(text, [art, 0, 0])
                s[1] += platte
                s[2] += einsatz
        for t in self.teile:
            if t.plan is None:
                continue
            g = t.plan.grundplatte
            dazu(MAGNETE, magnet_text(g.magnet_durchmesser_mm, g.magnet_tiefe_mm),
                 sum(len(k.magnete) for k in t.kacheln), 0)
            dazu(SCHRAUBEN, tx("stueckliste.befestigung.senkkopf", d=zahl_text(g.schraube_durchmesser_mm),
                               senkung=zahl_text(g.senkung_durchmesser_mm)), sum(len(k.schrauben) for k in t.kacheln), 0)
        for e in self.einsaetze:
            if e.magnet_mass is not None:
                dazu(MAGNETE, magnet_text(*e.magnet_mass), 0, e.magnete)
            if e.schraube_mass is not None:
                d, tiefe = e.schraube_mass
                dazu(SCHRAUBEN, tx("stueckliste.befestigung.schrauben", d=ka.hundertstel(d), t=ka.hundertstel(tiefe)),
                     0, e.schrauben)
        return [(art, text, p + e, p, e) for text, (art, p, e) in summen.items()]

    def kurztext(self) -> str:
        """„4 Kacheln, 5 Einsätze, 48 Magnete, 0 Schrauben“ für Eigenschaften und Statuszeile."""
        return tx("stueckliste.kurz.trenner").join(self.kurztext_teile())

    def kurztext_teile(self) -> list[str]:
        """Die vier Teile des Kurztexts einzeln (Kacheln, Einsätze, Magnete, Schrauben), z. B. für eine Liste."""
        bef = self.befestigung_arten()
        magnete = sum(n for art, _text, n, _p, _e in bef if art == MAGNETE)
        schrauben = sum(n for art, _text, n, _p, _e in bef if art != MAGNETE)
        return [tx("stueckliste.kurz.kacheln", n=self.kacheln_anzahl),
                tx("stueckliste.kurz.einsaetze", n=self.einsaetze_anzahl),
                tx("stueckliste.kurz.magnete", n=magnete), tx("stueckliste.kurz.schrauben", n=schrauben)]


def magnet_text(durchmesser: float, tiefe: float) -> str:
    return tx("stueckliste.befestigung.magnete", d=ka.hundertstel(durchmesser), t=ka.hundertstel(tiefe))


def einsatz_stamm(name: str, groesse: tuple[int, int, int] | str, ueberstand: bool) -> str:
    """Dateistamm wie `gui_einsatz.export_name`: „Ratsche 2x1x5_Ueberstand“; `groesse` als Text so übernommen
    (flach „84x42x13mm“, `Schale.groesse_name`)."""
    if not isinstance(groesse, str):
        groesse = "x".join(str(v) for v in groesse)
    return f"{ab.dateiname(name)} {groesse}" + (UEBERSTAND_ZUSATZ if ueberstand else "")


# Stückliste rechnen

def _einsatz_info(kennung: str, datei: ab.Datei | None, eintraege: dict) -> dict:
    """Größe, Löcher und fehlende Werkzeuge eines Einsatzes; leer, wenn es ihn nicht gibt."""
    from . import einsatzmodell as em
    if datei is None:
        return {}
    try:
        e = em.einsatz_aus_daten(datei.daten)
        liste, befunde = em.taschen(e, eintraege)
        s = em.schale(e, liste)
    except (ValueError, KeyError, TypeError):
        return {}
    l = e.loecher
    n = len(s.alle_lochpositionen())             # samt Löchern im geschnittenen Fuß des Überstands
    magnete = n if l is not None and l.magnete else 0
    schrauben = n if l is not None and l.schrauben_wirksam else 0
    groesse = (*s.aussen_mm, s.oberkante_mm) if s.flach else (s.breite, s.tiefe, s.hoehe)
    return {"name": e.name or datei.name, "groesse": groesse,
            "groesse_anzeige": s.groesse_name(" × ") if s.flach else "",
            "ueberstand": em.ueberstand_text(e.ueberstand), "zweifarbig": e.zweifarbig,
            "magnete_je": magnete, "schrauben_je": schrauben,
            "magnet_mass": (l.magnet_durchmesser_mm, l.magnet_tiefe_mm) if magnete else None,
            "schraube_mass": (l.schraube_durchmesser_mm, l.schraube_tiefe_mm) if schrauben else None,
            "fehlende_werkzeuge": tuple(b.text for b in befunde if b.art == "fehlt"),
            "stamm": einsatz_stamm(e.name or datei.name, s.groesse_name(), e.mit_ueberstand),
            # Gesamthöhe nur, wenn die erhabene Schrift sie über Oberkante und Lippe hebt (Block 70)
            "schrift_hoehe_mm": s.gesamthoehe_mm if s.erhebung_mm > 0 and not s.lippe else None,
            "daten": datei.daten}


def erstellen(schubladen: list[tuple[Schublade, sp.Plan | None]], bett: ka.Bett, einsaetze: ab.Verzeichnis,
              eintraege: dict, bestand: Bestand | None = None, titel: str = "", praefix: str = "",
              zwischenspeicher: dict | None = None) -> Stueckliste:
    """Stückliste für eine oder mehrere Schubladen. Je Schublade der Plan, der gilt (im Planer der bearbeitete
    Stand); None nimmt den aus der Datei (`plan_fuer`). `bestand` liefert die Anzeige „Ort › Schrank › Schublade“.
    `zwischenspeicher` merkt sich Größe und Löcher je Einsatz (der Planer leert ihn, wenn sich Einsätze oder die
    Bibliothek ändern)."""
    teile: list[SchubladenTeil] = []
    probleme: list[str] = []
    einsatz_summe: dict[str, dict] = {}
    infos: dict[str, dict] = zwischenspeicher if zwischenspeicher is not None else {}
    for s, plan in schubladen:
        plan = plan if plan is not None else sp.plan_fuer(s)
        anzeige = (bestand.anzeige(s) if bestand is not None
                   else tx("stueckliste.titel.schublade", ort=s.ort, schrank=s.schrank, nummer=s.nummer))
        vorne = ka.praefix(s)
        kachelung = ka.kachelung(plan, bett) if plan is not None else None
        teile.append(SchubladenTeil(s, anzeige, vorne, plan, kachelung))
        if plan is None:
            probleme.append(tx("stueckliste.problem.ohne_innenmass", schublade=anzeige))
        elif not kachelung.kacheln:
            probleme.append(tx("stueckliste.problem.kein_feld", schublade=anzeige))
        if kachelung is not None:
            probleme += [f"{anzeige}: {h}" for h in kachelung.hinweise]
        for p in s.einsaetze:
            if p.kennung not in infos:
                infos[p.kennung] = _einsatz_info(p.kennung, einsaetze.finden(p.kennung), eintraege)
            z = einsatz_summe.setdefault(p.kennung, {"anzahl": 0, "platziert": 0, "schubladen": []})
            z["anzahl"] += p.anzahl
            z["platziert"] += pz.platziert(s, plan, p.kennung)
            z["schubladen"].append((vorne, p.anzahl))
    zeilen = []
    for kennung, z in einsatz_summe.items():
        info = infos[kennung]
        zeile = EinsatzZeile(kennung, info.get("name", kennung), z["anzahl"], z["platziert"],
                             schubladen=tuple(z["schubladen"]),
                             **{k: v for k, v in info.items() if k != "name"})
        zeilen.append(zeile)
        if zeile.fehlt:
            probleme.append(tx("stueckliste.problem.einsatz_fehlt", kennung=kennung))
        elif zeile.fehlende_werkzeuge:
            probleme.append(tx("stueckliste.problem.werkzeuge_fehlen", name=zeile.name,
                               werkzeuge="; ".join(zeile.fehlende_werkzeuge)))
    zeilen.sort(key=lambda e: (e.fehlt, e.name.casefold(), e.kennung))
    if not titel:
        titel = teile[0].titel if len(teile) == 1 else tx("stueckliste.titel.schubladen", n=len(teile))
    if not praefix:
        praefix = teile[0].praefix if len(teile) == 1 else "Schubladen"
    return Stueckliste(titel, praefix, teile, zeilen, probleme)


def auswahl_titel(bestand: Bestand, ort: str, schrank: int | None = None) -> tuple[str, str]:
    """Titel und Dateipräfix für einen Ort oder Schrank: („Werkstatt › Schrank 1“, „Werkstatt-S1“)."""
    name = bestand.ort_name(ort)
    if schrank is None:
        return name, ka.ascii_name(name)
    return f"{name} › {bestand.schrank_text(name, schrank)}", ka.ascii_name(f"{name}-S{schrank}")


# Ausgabe

def _mm(rechteck: sp.Rechteck) -> str:
    return f"{zahl_text(sp.runden(rechteck.breite))} × {zahl_text(sp.runden(rechteck.tiefe))} mm"


def _gramm(g: float) -> str:
    return f"{g:.0f} g"


def text(stl: Stueckliste, dateien: dict[str, str] | None = None, filament_g: float | None = None) -> str:
    """Stückliste für Menschen. `dateien`: Kennung des Einsatzes oder „Kachel <Präfix> <Nummer>“ zur Datei im
    Druckauftrag."""
    dateien = dateien or {}
    z = [tx("stueckliste.text.kopf", titel=stl.titel),
         tx("stueckliste.text.stand", datum=tx("stueckliste.datum", tag=f"{stl.datum.day:02d}",
                                                     monat=f"{stl.datum.month:02d}", jahr=stl.datum.year)), ""]
    z.append(tx("stueckliste.text.zusammen", kurz=stl.kurztext()))
    z.append("")
    z.append(tx("stueckliste.text.grundplatten"))
    for t in stl.teile:
        if not t.kacheln:
            z.append("  " + tx("stueckliste.text.keine_grundplatte", titel=t.titel))
            continue
        g = t.plan.grundplatte
        z.append("  " + tx("stueckliste.text.grundplatte", titel=t.titel, kacheln=ka.kachel_text(t.kachelung),
                           variante=ka.VARIANTEN_NAMEN[g.variante], hoehe=ka.hundertstel(g.hoehe_mm)))
        for k in t.kacheln:
            loecher = ""
            if k.magnete:
                loecher = tx("stueckliste.text.loecher_anhang",
                             loecher=tx("stueckliste.text.loecher_magnete", n=len(k.magnete)))
            elif k.schrauben:
                loecher = tx("stueckliste.text.loecher_anhang",
                             loecher=tx("stueckliste.text.loecher_schrauben", n=len(k.schrauben)))
            datei = dateien.get(f"Kachel {t.praefix} {k.nummer}")
            z.append("    " + tx("stueckliste.text.kachel", nummer=k.nummer, feld=k.feld_id.upper(),
                                 einheiten=k.einheiten_text, mass=_mm(k.rechteck), loecher=loecher)
                     + (f" – {datei}" if datei else ""))
    z.append("")
    z.append(tx("stueckliste.text.einsaetze"))
    if not stl.einsaetze:
        z.append("  " + tx("stueckliste.text.keine"))
    for e in stl.einsaetze:
        zeile = "  " + tx("stueckliste.text.einsatz_zeile", anzahl=e.anzahl, name=e.name, groesse=e.groesse_text)
        if e.magnete_je or e.schrauben_je:
            je = tx("befunde.trenner").join(t for t in (tx("stueckliste.text.loecher_magnete", n=e.magnete_je) if e.magnete_je else "",
                                       tx("stueckliste.text.loecher_schrauben", n=e.schrauben_je)
                                       if e.schrauben_je else "") if t)
            zeile += tx("stueckliste.text.je_stueck", was=je)
        bemerkung = e.bemerkung()
        if bemerkung:
            zeile += tx("stueckliste.text.bemerkung", bemerkung=bemerkung)
        if len(stl.teile) > 1:
            zeile += tx("stueckliste.text.in_schubladen",
                        schubladen=tx("befunde.trenner").join(f"{p} ({n})" for p, n in e.schubladen))
        if dateien.get(e.kennung):
            zeile += f" – {dateien[e.kennung]}"
        z.append(zeile)
    z.append("")
    z.append(tx("stueckliste.text.befestigung"))
    bef = stl.befestigung()
    if not bef:
        z.append("  " + tx("stueckliste.text.keine"))
    for art, n, platte, einsatz in bef:
        z.append("  " + tx("stueckliste.text.befestigung_zeile", art=art, n=n, platte=platte, einsatz=einsatz))
    z.append("")
    if filament_g is not None:
        z.append("")
        z.append(tx("stueckliste.text.filament", gramm=_gramm(filament_g), dichte=ka.hundertstel(DICHTE_PLA_G_CM3)))
    if stl.probleme:
        z.append("")
        z.append(tx("stueckliste.text.probleme"))
        z += [f"  {p}" for p in stl.probleme]
    return "\n".join(z) + "\n"


CSV_SPALTEN = ("art", "schublade", "teil", "groesse", "mass", "anzahl", "magnete", "schrauben", "datei", "bemerkung")


def csv_kopf() -> list[str]:
    """Kopfzeile der Stückliste-CSV in der Sprache der Oberfläche (Peter, 27.11.2026)."""
    return [tx(f"stueckliste.csv.{s}") for s in CSV_SPALTEN]


def csv_schreiben(pfad: Path, stl: Stueckliste, dateien: dict[str, str] | None = None,
                  filament_g: float | None = None) -> Path:
    """Stückliste als CSV wie die Druckliste (UTF-8 mit BOM; Kopfzeile nach der Sprache, Trenner und Dezimalzeichen
    nach der Windows-Region, `anzeigetexte.csv_format`). Eine Zeile je Kachel, je Einsatz, je Art von Magneten und
    Schrauben."""
    dateien = dateien or {}
    pfad = Path(pfad)
    trenner, dezimal = csv_format()
    with pfad.open("w", encoding="utf-8-sig", newline="") as datei, sprache.dezimalzeichen_fuer(dezimal):
        w = csv.writer(datei, delimiter=trenner)
        w.writerow(csv_kopf())
        for t in stl.teile:
            for k in t.kacheln:
                w.writerow([tx("stueckliste.csv.grundplatte"), t.praefix,
                            tx("stueckliste.csv.kachel", nummer=k.nummer, feld=k.feld_id.upper()),
                            tx("stueckliste.csv.einheiten", einheiten=k.einheiten_text), _mm(k.rechteck), 1,
                            len(k.magnete), len(k.schrauben),
                            dateien.get(f"Kachel {t.praefix} {k.nummer}", ""), ka.VARIANTEN_NAMEN[t.variante]])
        for e in stl.einsaetze:
            w.writerow([tx("stueckliste.csv.einsatz"), tx("befunde.trenner").join(f"{p} ({n})" for p, n in e.schubladen), e.name, e.groesse_text, "",
                        e.anzahl, e.magnete, e.schrauben, dateien.get(e.kennung, ""), e.bemerkung()])
        for art, text_, n, platte, einsatz in stl.befestigung_arten():
            w.writerow([tx("stueckliste.csv.magnete") if art == MAGNETE else tx("stueckliste.csv.schrauben"), "",
                        text_, "", "", n, "", "", "", tx("stueckliste.csv.summen", platte=platte, einsatz=einsatz)])
        if filament_g is not None:
            w.writerow([tx("stueckliste.csv.filament"), "", tx("stueckliste.csv.filament_teil"), "",
                        _gramm(filament_g), "", "", "", "",
                        tx("stueckliste.csv.dichte", dichte=ka.hundertstel(DICHTE_PLA_G_CM3))])
    return pfad


# Druckauftrag (S54)

def ordner_vorschlag(hauptordner: Path, praefix: str, datum: dt.date | None = None) -> Path:
    """`<Hauptordner>/Druckauftraege/Werkstatt-S1-2_2026-11-20`, bei einem vorhandenen Ordner mit „_2“, „_3“ …"""
    datum = datum or dt.date.today()
    basis = Path(hauptordner) / ORDNER / f"{praefix}_{datum.isoformat()}"
    ziel, n = basis, 2
    while ziel.exists():
        ziel = basis.with_name(f"{basis.name}_{n}")
        n += 1
    return ziel


def einsatz_dateiname(e: EinsatzZeile, endung: str) -> str:
    """„Ratsche 2x1x5_Ueberstand_3x.3mf“: Stamm wie im Designer, dahinter die Anzahl."""
    return f"{e.stamm}_{e.anzahl}x.{endung}"


@dataclass
class Ergebnis:
    pfade: list[Path] = field(default_factory=list)
    fehler: list[str] = field(default_factory=list)
    abgebrochen: bool = False
    filament_g: float | None = None
    drucker: object = None                      # gewählter Drucker (Block 71), None: nur nach Druckbett

    def text(self, ordner: Path) -> str:
        if self.abgebrochen:
            return tx("stueckliste.auftrag.abgebrochen", n=len(self.pfade), ordner=ordner)
        t = tx("stueckliste.auftrag.ergebnis", n=len(self.pfade), ordner=ordner)
        if self.filament_g is not None:
            t += tx("stueckliste.auftrag.filament", gramm=_gramm(self.filament_g))
        t = satz(t)
        if self.fehler:
            t = saetze(t, satz(tx("stueckliste.auftrag.probleme", n=len(self.fehler), fehler=saetze(*self.fehler))))
        return t


def schritte(stl: Stueckliste) -> int:
    """Zahl der Schritte für den Fortschritt: Kacheln plus Einsätze, die es gibt."""
    return stl.kacheln_anzahl + sum(1 for e in stl.einsaetze if not e.fehlt)


def _volumen(koerper) -> float:
    """Volumen in mm³ für die Schätzung: Eigenschaft (Netz, build123d) oder Methode (manifold3d)."""
    v = getattr(koerper, "volume", 0.0)
    return float(v() if callable(v) else v)


def druckauftrag_schreiben(stl: Stueckliste, ordner: Path, eintraege: dict, bett: ka.Bett, endung: str = "3mf",
                           fortschritt: Callable[[int, int, str], bool] | None = None,
                           drucker=None) -> Ergebnis:
    """Alle Dateien der Stückliste in `ordner`. `fortschritt(fertig, gesamt, was)` vor jedem Teil; liefert es
    False, bricht der Auftrag ab (dann ohne Stückliste). Fehler je Datei stehen in `Ergebnis.fehler`.

    `drucker` (`drucker.Drucker`, Block 71): Kacheln für sein Bett, Einsätze so, wie er sie drucken kann (S80: ein
    einfarbiger Drucker ohne Farbschicht, erhabene Schrift in der zweiten Farbe mit Farbwechsel M600 in der 3MF).
    None: wie bisher nur mit `bett`, zweifarbig."""
    if endung not in FORMATE:
        raise ValueError(f"unbekanntes Format {endung!r}")
    from . import drucken
    from . import gridfinity as g              # build123d erst hier laden
    from . import netzdatei as nd
    from .einsatzmodell import einsatz_aus_daten
    from .netzkern import einsatz_netz
    if drucker is not None:
        bett = drucker.bett
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    erg = Ergebnis()
    erg.fehler += [p for p in stl.probleme]
    gesamt, fertig = schritte(stl), 0
    dateien: dict[str, str] = {}
    volumen = 0.0                               # mm³ aller zu druckenden Teile

    def weiter(was: str) -> bool:
        return fortschritt is None or fortschritt(fertig, gesamt, was)

    for t in stl.teile:
        if not t.kacheln:
            continue
        start = fertig
        stopp = []

        def kachel_fortschritt(i: int, n: int, t=t, start=start) -> bool:
            nonlocal fertig
            fertig = start + i
            if i >= n:
                return True
            ok = weiter(tx("stueckliste.auftrag.kachel_fortschritt", praefix=t.praefix, i=i + 1, n=n))
            if not ok:
                stopp.append(True)
            return ok

        def kachel_fehler(name: str, ausnahme: Exception) -> None:
            erg.fehler.append(f"{name}: {ausnahme}")
        try:
            pfade = ka.exportieren(t.plan, bett, ordner, endung, t.praefix, kachel_fortschritt, kachel_fehler)
        except Exception as ausnahme:          # noqa: BLE001 – Geometriekern meldet vieles
            erg.fehler.append(tx("stueckliste.auftrag.grundplatte_fehler", praefix=t.praefix, fehler=ausnahme))
            fertig = start + len(t.kacheln)
            continue
        erg.pfade += pfade
        if stopp:
            erg.abgebrochen = True
            return erg
        geschrieben = {p.name for p in pfade}
        for k in t.kacheln:
            name = ka.dateiname(t.praefix, k, endung)
            if name in geschrieben:
                dateien[f"Kachel {t.praefix} {k.nummer}"] = name
                try:
                    with g.GEOMETRIE_SPERRE:
                        volumen += g.grundplatte_koerper(k, t.plan.grundplatte, gemerkt=True).volume
                except Exception:              # noqa: BLE001 – nur für die Schätzung
                    pass
    namen: set[str] = set()
    for e in stl.einsaetze:
        if e.fehlt:
            continue
        if not weiter(tx("stueckliste.auftrag.einsatz_fortschritt", name=e.name)):
            erg.abgebrochen = True
            return erg
        name = einsatz_dateiname(e, endung)
        n = 2
        while name.casefold() in namen:         # zwei Einsätze mit gleichem Namen und gleicher Größe
            name = f"{e.stamm}_{n}_{e.anzahl}x.{endung}"
            n += 1
        namen.add(name.casefold())
        ziel = ordner / name
        einlagen_ziel = None
        try:
            einsatz = einsatz_aus_daten(e.daten)      # Stände geprüft wie em.laden (Block 109)
            objekt = Path(name).stem
            warnung = drucken.einsatz_bett_warnung(einsatz, eintraege, drucker, e.name) if drucker else None
            if warnung:
                erg.fehler.append(warnung)              # Datei entsteht trotzdem (S35)
            if drucker is not None and endung == "3mf":
                d = drucken.einsatz_3mf_schreiben(einsatz, eintraege, drucker, objekt, ziel)
                if d.turm_hinweis:
                    erg.fehler.append(f"{e.name}: {d.turm_hinweis}")    # Datei entsteht trotzdem (S94)
                if d.objekt.pause_mm is not None:          # eingedruckte Magnete (Block 146): Pausenhöhe nennen
                    erg.fehler.append(f"{e.name}: {drucken.pause_text(drucker, d.objekt.pause_mm)}")
                volumen += sum(t[1].volume for t in d.objekt.teile) * e.anzahl
                gebaut = None
                try:                                    # Einlagen und Labels daneben (S102); Fehler behalten den Bin
                    einlagen_ziel, einlagen, hinweise = drucken.einlagen_datei_schreiben(
                        drucken.fuer_drucker(einsatz, drucker)[0], eintraege, drucker, ziel, d.koerper)
                    erg.fehler += [f"{e.name}: {h}" for h in hinweise]
                    if einlagen is not None:
                        volumen += sum(_volumen(t[1]) for o in einlagen.objekte for t in o.teile) * e.anzahl
                except Exception as ausnahme:          # noqa: BLE001 – Geometriekern und Dateisystem
                    erg.fehler.append(tx("druckauftrag.einlagen.fehler", name=e.name, fehler=ausnahme))
            else:
                if drucker is not None:
                    einsatz, _hinweise = drucken.fuer_drucker(einsatz, drucker)
                # STL und 3MF aus dem Netzkern (Block 84)
                gebaut = einsatz_netz(einsatz, eintraege, farben=None if endung == "3mf" else False)
            k = gebaut
            # eingedruckte Magnete (Block 146): Pause M601 in die 3MF (Format von PrusaSlicer), Höhe als Hinweis
            pause = None if k is None else drucken.pause_print_z(k.schale.loecher, k.teil.bounding_box().min.Z)
            if k is None:
                pass                            # schon geschrieben
            elif endung == "stl":
                nd.stl_schreiben(k.teil, ziel)
                volumen += k.teil.volume * e.anzahl
            elif k.farbe is not None:
                nd.dreimf_zweifarbig(objekt, k.grund, k.farbe, ziel)
                volumen += (k.grund.volume + k.farbe.volume) * e.anzahl
            else:
                nd.dreimf_einfach(objekt, k.teil, ziel)
                volumen += k.teil.volume * e.anzahl
            if pause is not None:
                if endung == "3mf":
                    drucken.farbwechsel_einfuegen(ziel, None, [(pause, drucken.pause_meldung())])
                erg.fehler.append(f"{e.name}: {drucken.pause_text(None, pause)}")
        except Exception as ausnahme:          # noqa: BLE001 – Geometriekern und Dateisystem melden vieles
            erg.fehler.append(f"{name}: {ausnahme}")
        else:
            erg.pfade.append(ziel)
            if einlagen_ziel is not None:
                erg.pfade.append(einlagen_ziel)
            dateien[e.kennung] = name
        fertig += 1
    if fortschritt is not None:
        fortschritt(gesamt, gesamt, tx("stueckliste.auftrag.stueckliste_fortschritt"))
    erg.filament_g = volumen / 1000.0 * DICHTE_PLA_G_CM3 if volumen > 0 else None
    for schreiben, endung_liste in ((csv_schreiben, "csv"), (None, "txt")):
        ziel = ordner / f"{stl.praefix}_{STUECKLISTE}.{endung_liste}"
        try:
            if schreiben is not None:
                schreiben(ziel, stl, dateien, erg.filament_g)
            else:
                ziel.write_text(text(stl, dateien, erg.filament_g), encoding="utf-8")
        except OSError as ausnahme:
            erg.fehler.append(f"{ziel.name}: {ausnahme}")
        else:
            erg.pfade.append(ziel)
    return erg
