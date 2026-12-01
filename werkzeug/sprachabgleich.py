# SPDX-License-Identifier: GPL-3.0-or-later
"""Abgleich der Übersetzungen mit der deutschen Quelle (Block 125, Regeln in docs/sprachen/pflege.md).

Code-Agenten schreiben neue oder geänderte Texte nur deutsch in `sprachen/de/*.toml`. Am Blockende oder vor einem
Release übersetzt ein Agent nur das Delta. Dieses Skript sagt, was das Delta ist:

- fehlt: Schlüssel steht in de, in der Sprache nicht oder leer (das Programm zeigt dort den deutschen Text)
- geändert: der deutsche Text hat sich seit der letzten Bestätigung geändert, oder der Schlüssel wurde nie bestätigt
- verwaist: Schlüssel steht in der Sprache, in de nicht mehr
- unlesbar: TOML-Datei der Sprache mit Syntaxfehler oder doppeltem Schlüssel (das Programm überspringt sie)
- Platzhalter: andere Platzhalter als im Deutschen, oder der Text lässt sich nicht formatieren (verirrte Klammer)
- Mehrzahl: Text statt Mehrzahl oder umgekehrt, oder nicht die Formen der Sprache (en/fr/es: one, other; zh: other)

Unlesbar, verwaist, Platzhalter und Mehrzahl sind Fehler (`tests/test_sprachabgleich.py` schlägt fehl). Fehlend und geändert
sind der Normalfall zwischen zwei Übersetzungsläufen.

Prüfwert: je Sprache `sprachen/<code>/_quelle.json` mit {Schlüssel: Prüfwert des deutschen Textes zum Zeitpunkt der
Bestätigung}. Prüfwert = die ersten 10 Hex-Zeichen von sha256 über den gelesenen Wert als JSON (Text oder
Mehrzahlformen, Schlüssel sortiert). Kommentare und Formatierung der TOML-Datei zählen nicht. Der Loader
(`sprache.tabelle_laden`) liest nur `*.toml`, die exe bekommt nur `*.toml` (installer/werkzeugkontur.spec).

Aufruf (im Projektordner):

    .venv/Scripts/python.exe werkzeug/sprachabgleich.py                  alle Sprachen, lesbare Liste
    .venv/Scripts/python.exe werkzeug/sprachabgleich.py fr --kurz        nur Französisch, nur Zahlen
    .venv/Scripts/python.exe werkzeug/sprachabgleich.py --arbeitsliste %TEMP%/passtscho_arbeit.json
    .venv/Scripts/python.exe werkzeug/sprachabgleich.py --bestaetigen fr
    .venv/Scripts/python.exe werkzeug/sprachabgleich.py --nur-fehler

Exit-Code: 0 nichts offen, 1 nur fehlende oder geänderte Übersetzungen (mit `--nur-fehler` nicht gezählt), 3 Fehler
(unlesbar, verwaist, Platzhalter, Mehrzahl; beim Bestätigen auch übergangene Schlüssel), 2 falscher Aufruf.

`--bestaetigen` schreibt den aktuellen deutschen Prüfwert für alle Schlüssel, die in der Sprache vorhanden sind und
deren Platzhalter und Mehrzahl stimmen; mit `--arbeitsliste` nur für die Schlüssel dieser Liste und nur, wenn der
deutsche Text noch dem der Liste entspricht (sonst „veraltet“, neue Arbeitsliste ziehen). Bei einer unlesbaren Datei
(de oder Sprache) wird nichts geschrieben. Prüfwerte fehlender Schlüssel bleiben stehen (eine versehentlich gelöschte
und wieder eingefügte Übersetzung gilt dann wieder als aktuell, solange de gleich blieb); Einträge für Schlüssel, die
es in de nicht mehr gibt, fallen weg.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import string
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
if str(WURZEL / "src") not in sys.path:
    sys.path.insert(0, str(WURZEL / "src"))

from werkzeugkontur import sprache  # noqa: E402

PRUEFWERT_DATEI = "_quelle.json"
PRUEFWERT_LAENGE = 10
# Mehrzahlformen je Sprache (CLDR, nur ganze Zahlen), wie in tests/test_sprache.py
FORMEN = {"de": {"one", "other"}, "en": {"one", "other"}, "fr": {"one", "other"}, "es": {"one", "other"},
          "zh": {"other"}}
ARTEN = ("unlesbar", "fehlt", "geaendert", "verwaist", "platzhalter", "mehrzahl")
FEHLER_ARTEN = ("unlesbar", "verwaist", "platzhalter", "mehrzahl")
ANZEIGE = {"unlesbar": "unlesbar", "fehlt": "fehlt", "geaendert": "geändert", "verwaist": "verwaist",
           "platzhalter": "Platzhalter", "mehrzahl": "Mehrzahl", "veraltet": "veraltet"}
EXIT_OFFEN = 1                      # nur fehlende oder geänderte Übersetzungen
EXIT_FEHLER = 3                     # unlesbar, verwaist, Platzhalter, Mehrzahl (2 ist ein falscher Aufruf)


def andere_sprachen() -> list[str]:
    return [c for c in sprache.SPRACHEN if c != sprache.QUELLE]


# Prüfwert

def pruefwert(wert) -> str:
    """Kurzer Prüfwert eines Textes oder einer Mehrzahl (gelesener Wert, nicht die TOML-Zeile)."""
    roh = json.dumps(wert, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(roh.encode("utf-8")).hexdigest()[:PRUEFWERT_LAENGE]


def pruefwerte_laden(code: str, ordner: Path) -> dict[str, str]:
    datei = ordner / code / PRUEFWERT_DATEI
    if not datei.is_file():
        return {}
    daten = json.loads(datei.read_text(encoding="utf-8-sig"))
    return {str(k): str(v) for k, v in daten.items()}


def pruefwerte_schreiben(code: str, ordner: Path, werte: dict[str, str]) -> Path:
    datei = ordner / code / PRUEFWERT_DATEI
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(json.dumps(dict(sorted(werte.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                     newline="\n")
    return datei


# Kommentare der deutschen Quelle (tomllib verwirft sie)

_TABELLE = re.compile(r"^\s*\[([A-Za-z0-9_.\-]+)\]\s*(?:#.*)?$")
_ZUWEISUNG = re.compile(r"^\s*([A-Za-z0-9_\-]+)\s*=")


def _inline_kommentar(zeile: str) -> str:
    """Kommentar hinter dem Wert: das erste #, vor dem die Zeile gültiges TOML ist (ein # im Text zählt nicht)."""
    for treffer in re.finditer("#", zeile):
        try:
            tomllib.loads(zeile[:treffer.start()])
        except tomllib.TOMLDecodeError:
            continue
        return zeile[treffer.end():].strip()
    return ""


def kommentare(datei: Path) -> dict[str, dict[str, str]]:
    """{Schlüssel: {"kommentar": …, "tabelle": …}} einer TOML-Datei der Quelle. `kommentar` sind die Kommentarzeilen
    direkt über dem Eintrag und der Kommentar hinter dem Wert, `tabelle` die Kommentarzeilen direkt über der
    Tabellenüberschrift. Der Kopf der Datei (vor dem ersten Eintrag) zählt nicht. Erwartet die Form der Quelle:
    ein Eintrag je Zeile, keine mehrzeiligen Texte, keine Schlüssel mit Punkt."""
    bereich = datei.stem
    tabelle, tabelle_kommentar = "", ""
    oben: list[str] = []
    ergebnis: dict[str, dict[str, str]] = {}
    for zeile in datei.read_bytes().decode("utf-8-sig").splitlines():
        s = zeile.strip()
        if s.startswith("#"):
            oben.append(s.lstrip("#").strip())
            continue
        if not s:
            oben = []
            continue
        t = _TABELLE.match(zeile)
        if t:
            tabelle, tabelle_kommentar, oben = t.group(1), " ".join(oben), []
            continue
        z = _ZUWEISUNG.match(zeile)
        if z:
            pfad = ".".join(p for p in (bereich, tabelle, z.group(1)) if p)
            teile = [*oben, _inline_kommentar(zeile)] if "#" in zeile else oben
            ergebnis[pfad] = {"kommentar": " ".join(t for t in teile if t), "tabelle": tabelle_kommentar}
        oben = []
    return ergebnis


def alle_kommentare(ordner: Path) -> dict[str, dict[str, str]]:
    ergebnis: dict[str, dict[str, str]] = {}
    for datei in sorted((ordner / sprache.QUELLE).glob("*.toml")):
        ergebnis.update(kommentare(datei))
    return ergebnis


# Abgleich

@dataclass
class Befund:
    art: str
    schluessel: str
    grund: str = ""


@dataclass
class Abgleich:
    code: str
    befunde: list[Befund] = field(default_factory=list)

    def von(self, art: str) -> list[Befund]:
        return [b for b in self.befunde if b.art == art]

    def anzahl(self, arten=ARTEN) -> int:
        return sum(1 for b in self.befunde if b.art in arten)

    def fehler(self) -> list[Befund]:
        return [b for b in self.befunde if b.art in FEHLER_ARTEN]


def _formen(wert) -> dict:
    return wert if isinstance(wert, dict) else {"other": wert}


def _leer(wert) -> bool:
    return not isinstance(wert, (str, dict)) or not any(isinstance(t, str) and t.strip()
                                                         for t in _formen(wert).values())


def _formatierbar(text: str) -> bool:
    try:
        string.Formatter().vformat(text, (), {p: "x" for p in sprache.platzhalter(text)})
    except (ValueError, IndexError, KeyError, AttributeError, TypeError):
        return False
    return True


def eintrag_pruefen(code: str, quelle, ziel) -> tuple[str, str] | None:
    """Fehler eines vorhandenen, nicht leeren Eintrags: ("mehrzahl" | "platzhalter", Grund) oder None."""
    if sprache.ist_mehrzahl(quelle):
        if not isinstance(ziel, dict):
            return "mehrzahl", "Text statt Mehrzahl"
        if set(ziel) != FORMEN.get(code, {"one", "other"}):
            return "mehrzahl", f"Formen {sorted(ziel)} statt {sorted(FORMEN.get(code, {'one', 'other'}))}"
    elif not isinstance(ziel, str):
        return "mehrzahl", "Mehrzahl statt Text"
    soll = set().union(*(sprache.platzhalter(t) for t in _formen(quelle).values()))
    for form, text in _formen(ziel).items():
        if not isinstance(text, str) or not text.strip():
            return "mehrzahl", f"Form {form} leer"
        if not _formatierbar(text):
            return "platzhalter", f"{form}: nicht formatierbar (Klammer)"
        ist = sprache.platzhalter(text)
        # in Einzahlformen darf {n} fehlen („un outil“), sonst müssen alle Platzhalter da sein
        if not (ist <= soll and (soll - ist <= {"n"} if form == "one" else ist == soll)):
            return "platzhalter", f"{form}: {sorted(ist)} statt {sorted(soll)}"
    return None


def unlesbare(code: str, ordner: Path | None = None) -> list[Befund]:
    """TOML-Dateien einer Sprache, die sich nicht lesen lassen (Syntaxfehler, doppelter Schlüssel, kein UTF-8). Der
    Loader überspringt sie mit Warnung; ihre Schlüssel erschienen sonst nur als „fehlt“ (bzw. bei de: alle
    Übersetzungen der Datei als „verwaist“). Schlüssel des Befunds: `<code>/<datei>`."""
    befunde = []
    for datei in sorted(((ordner or sprache.ORDNER) / code).glob("*.toml")):
        try:
            tomllib.loads(datei.read_bytes().decode("utf-8-sig"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as fehler:
            befunde.append(Befund("unlesbar", f"{code}/{datei.name}", str(fehler)))
    return befunde


def abgleichen(code: str, ordner: Path | None = None, quelle: dict | None = None) -> Abgleich:
    """Befunde einer Sprache. Ist eine Datei der Quelle unlesbar, steht sie als „unlesbar“ in jeder Sprache, und
    „verwaist“ wird nicht gemeldet: sonst sähe jede gültige Übersetzung dieser Datei verwaist aus."""
    ordner = ordner or sprache.ORDNER
    quelle = sprache.tabelle_laden(sprache.QUELLE, ordner) if quelle is None else quelle
    ziel = sprache.tabelle_laden(code, ordner)
    werte = pruefwerte_laden(code, ordner)
    ergebnis = Abgleich(code)
    quelle_kaputt = unlesbare(sprache.QUELLE, ordner)
    ergebnis.befunde += quelle_kaputt + unlesbare(code, ordner)
    kaputte_mehrzahl: set[str] = set()
    for schluessel in sorted(set(ziel) - set(quelle)):
        # `{ one = "…" }` ohne other liest der Loader als Gruppe: foo.one statt foo
        vorne, _, form = schluessel.rpartition(".")
        if form in sprache.MEHRZAHLFORMEN and sprache.ist_mehrzahl(quelle.get(vorne)):
            kaputte_mehrzahl.add(vorne)
        elif not quelle_kaputt:
            ergebnis.befunde.append(Befund("verwaist", schluessel))
    for schluessel, wert in quelle.items():
        if schluessel in kaputte_mehrzahl:
            ergebnis.befunde.append(Befund("mehrzahl", schluessel, "Form other fehlt"))
            continue
        uebersetzt = ziel.get(schluessel)
        if uebersetzt is None or _leer(uebersetzt):
            ergebnis.befunde.append(Befund("fehlt", schluessel))
            continue
        fehler = eintrag_pruefen(code, wert, uebersetzt)
        if fehler:
            ergebnis.befunde.append(Befund(fehler[0], schluessel, fehler[1]))
        elif schluessel not in werte:
            ergebnis.befunde.append(Befund("geaendert", schluessel, "nie bestätigt"))
        elif werte[schluessel] != pruefwert(wert):
            ergebnis.befunde.append(Befund("geaendert", schluessel, "deutscher Text geändert"))
    ergebnis.befunde.sort(key=lambda b: (ARTEN.index(b.art), b.schluessel))
    return ergebnis


def bestaetigen(code: str, ordner: Path | None = None, nur=None) -> tuple[int, list[Befund]]:
    """Aktuellen deutschen Prüfwert für jeden vorhandenen, fehlerfreien Schlüssel der Sprache schreiben.

    `nur`: Menge von Schlüsseln, oder {Schlüssel: deutscher Text laut Arbeitsliste}. Mit Text wird nur bestätigt, wenn
    der deutsche Text heute noch derselbe ist (sonst hat sich die Quelle seit der Arbeitsliste geändert, z. B. durch
    eine parallel gemergte Spur; Befund „veraltet“).

    Ist eine Datei der Quelle oder der Sprache unlesbar, wird nichts geschrieben (Rückgabe 0 und die Befunde).
    Prüfwerte von Schlüsseln, die in der Sprache fehlen, fehlerhaft sind oder nicht in `nur` stehen, bleiben, wie sie
    waren; nur Einträge für Schlüssel, die es in de nicht mehr gibt, fallen weg. Rückgabe: Zahl der neu bestätigten
    Schlüssel und die übergangenen Schlüssel mit Grund."""
    ordner = ordner or sprache.ORDNER
    kaputt = unlesbare(sprache.QUELLE, ordner) + unlesbare(code, ordner)
    if kaputt:
        return 0, kaputt
    quelle = sprache.tabelle_laden(sprache.QUELLE, ordner)
    alt = pruefwerte_laden(code, ordner)
    befunde = {b.schluessel: b for b in abgleichen(code, ordner, quelle).befunde}
    neu: dict[str, str] = {}
    uebergangen: list[Befund] = []
    geaendert = 0
    for schluessel, wert in quelle.items():
        befund = befunde.get(schluessel)
        bestaetigt = befund is None or befund.art == "geaendert"
        if bestaetigt and nur is not None:
            if schluessel not in nur:
                bestaetigt = False
            elif isinstance(nur, dict) and nur[schluessel] is not None \
                    and pruefwert(nur[schluessel]) != pruefwert(wert):
                bestaetigt = False
                uebergangen.append(Befund("veraltet", schluessel, "deutscher Text seit der Arbeitsliste geändert"))
        elif befund is not None and befund.art in FEHLER_ARTEN:
            uebergangen.append(befund)
        elif befund is not None and befund.art == "fehlt" and nur is not None and schluessel in nur:
            uebergangen.append(Befund("fehlt", schluessel, "steht in der Arbeitsliste, noch nicht übersetzt"))
        if bestaetigt:
            neu[schluessel] = pruefwert(wert)
            geaendert += neu[schluessel] != alt.get(schluessel)
        elif schluessel in alt:
            neu[schluessel] = alt[schluessel]
    pruefwerte_schreiben(code, ordner, neu)
    return geaendert, uebergangen


def arbeitsliste(abgleiche: list[Abgleich], ordner: Path | None = None, arten=ARTEN) -> list[dict]:
    """Einträge für den Übersetzer-Agenten: je offenem Schlüssel Sprache, Art, Bereich, Schlüssel (ohne Bereich, so wie
    er in der Datei steht), deutscher Text, bisherige Übersetzung, Kommentare aus der de-Datei."""
    ordner = ordner or sprache.ORDNER
    quelle = sprache.tabelle_laden(sprache.QUELLE, ordner)
    notizen = alle_kommentare(ordner)
    liste = []
    for a in abgleiche:
        ziel = sprache.tabelle_laden(a.code, ordner)
        for b in a.befunde:
            if b.art not in arten:
                continue
            if b.art == "unlesbar":                     # Schlüssel ist hier `<code>/<datei>`
                liste.append({"sprache": a.code, "art": b.art, "grund": b.grund,
                              "bereich": Path(b.schluessel).stem, "datei": f"sprachen/{b.schluessel}",
                              "schluessel": "", "deutsch": None, "bisher": None, "kommentar": "",
                              "tabelle_kommentar": ""})
                continue
            bereich, _, pfad = b.schluessel.partition(".")
            notiz = notizen.get(b.schluessel, {})
            liste.append({"sprache": a.code, "art": b.art, "grund": b.grund, "bereich": bereich, "datei":
                          f"sprachen/{a.code}/{bereich}.toml", "schluessel": pfad, "deutsch": quelle.get(b.schluessel),
                          "bisher": ziel.get(b.schluessel), "kommentar": notiz.get("kommentar", ""),
                          "tabelle_kommentar": notiz.get("tabelle", "")})
    return liste


# Ausgabe

def _kurztext(wert, laenge: int = 70) -> str:
    if wert is None:
        return ""
    text = wert if isinstance(wert, str) else " | ".join(f"{k}: {v}" for k, v in sorted(wert.items()))
    return text if len(text) <= laenge else text[:laenge - 1] + "…"


def bericht(abgleiche: list[Abgleich], quelle: dict, kurz: bool = False, arten=ARTEN) -> str:
    zeilen = []
    for a in abgleiche:
        zahlen = ", ".join(f"{len(a.von(art))} {ANZEIGE[art]}" for art in arten
                           if art != "unlesbar" or a.von(art))
        zeilen.append(f"{a.code}: {zahlen}")
        if kurz:
            continue
        for b in a.befunde:
            if b.art not in arten:
                continue
            grund = f" ({b.grund})" if b.grund and b.grund != "deutscher Text geändert" else ""
            if b.art in ("verwaist", "unlesbar"):
                zeilen.append(f"  {ANZEIGE[b.art]:<11} {b.schluessel}{grund}")
            else:
                zeilen.append(f"  {ANZEIGE[b.art]:<11} {b.schluessel}{grund}  „{_kurztext(quelle.get(b.schluessel))}“")
    return "\n".join(zeilen)


def main(argumente: list[str] | None = None) -> int:
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="sprachabgleich", description=__doc__.split("\n\n")[0])
    ap.add_argument("sprachen", nargs="*", help="Codes (Vorgabe: alle außer de)")
    ap.add_argument("--arbeitsliste", type=Path, metavar="DATEI",
                    help="offene Schlüssel als JSON für den Übersetzer schreiben; mit --bestaetigen: nur diese bestätigen")
    ap.add_argument("--bestaetigen", nargs="+", metavar="CODE",
                    help="Prüfwerte der vorhandenen, fehlerfreien Schlüssel dieser Sprachen fortschreiben")
    ap.add_argument("--nur-fehler", action="store_true", help="nur Unlesbar, Verwaist, Platzhalter und Mehrzahl")
    ap.add_argument("--kurz", action="store_true", help="nur die Zahlen je Sprache")
    ap.add_argument("--ordner", type=Path, default=sprache.ORDNER, help=argparse.SUPPRESS)
    args = ap.parse_args(argumente)
    alle = andere_sprachen()
    for code in [*args.sprachen, *(args.bestaetigen or [])]:
        if code not in alle:
            ap.error(f"unbekannte Sprache {code!r}, möglich: {', '.join(alle)}")

    if args.bestaetigen:
        nur = None
        if args.arbeitsliste:
            eintraege = json.loads(args.arbeitsliste.read_text(encoding="utf-8-sig"))
            nur = {}
            for e in eintraege:
                if e.get("art") in ("unlesbar", "verwaist") or not e.get("schluessel"):
                    continue
                nur.setdefault(e["sprache"], {})[f"{e['bereich']}.{e['schluessel']}"] = e.get("deutsch")
        offen = 0
        for code in args.bestaetigen:
            zahl, uebergangen = bestaetigen(code, args.ordner, None if nur is None else nur.get(code, {}))
            if any(b.art == "unlesbar" for b in uebergangen):
                print(f"{code}: nicht bestätigt, Datei unlesbar (erst reparieren, Prüfwerte unverändert):")
            else:
                print(f"{code}: {zahl} Schlüssel bestätigt" + (f", {len(uebergangen)} übergangen:"
                                                                if uebergangen else ""))
            for b in uebergangen:
                print(f"  {ANZEIGE[b.art]:<11} {b.schluessel} ({b.grund})")
            offen += len(uebergangen)
        return EXIT_FEHLER if offen else 0

    arten = FEHLER_ARTEN if args.nur_fehler else ARTEN
    quelle = sprache.tabelle_laden(sprache.QUELLE, args.ordner)
    abgleiche = [abgleichen(c, args.ordner, quelle) for c in (args.sprachen or alle)]
    print(bericht(abgleiche, quelle, args.kurz, arten))
    if args.arbeitsliste:
        liste = arbeitsliste(abgleiche, args.ordner, arten)
        args.arbeitsliste.write_text(json.dumps(liste, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                                     newline="\n")
        print(f"Arbeitsliste: {len(liste)} Einträge in {args.arbeitsliste}")
    if any(a.fehler() for a in abgleiche):
        return EXIT_FEHLER
    return EXIT_OFFEN if any(a.anzahl(arten) for a in abgleiche) else 0


if __name__ == "__main__":
    sys.exit(main())
