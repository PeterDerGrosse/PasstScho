# SPDX-License-Identifier: GPL-3.0-or-later
"""Abgleich der Bedienhilfe mit der Oberfläche (Block 133, Lastenheft S103). Ein Bericht, kein Test.

Aufruf: `python -m werkzeugkontur.hilfe_abgleich [--seit <commit>] [--sprache de]`

Meldet als Markdown-Liste zum Einfügen in AUFGABEN.md („Hilfe nachziehen“):
- Hilfe-Karten ohne Abschnitt: Kartenschlüssel (Tabellen in `sprachen/de/hilfekarten.toml`), zu denen kein Kapitel
  eine Überschrift mit dem Anker `{#<schlüssel>}` hat;
- mit `--seit`: Kapitel, deren Seiten-Module oder Texttabellen sich seit dem Commit geändert haben (`git diff
  --name-only <commit>`, auch noch nicht eingecheckte Änderungen).

Endet immer mit 0, auch ohne git oder mit unbekanntem Commit (steht dann im Bericht).
"""

from __future__ import annotations

import argparse
import datetime
import subprocess
import sys
import tomllib
from pathlib import Path

from . import hilfe_inhalt as hi

PAKET = Path(__file__).resolve().parent
REPO = PAKET.parents[1]

# Kapitel → Dateien unter src/werkzeugkontur, deren Änderung das Kapitel betreffen kann (Module der Seite und ihre
# Texttabellen). Kapitel ohne Seite (Grundlagen, Begriffe) fehlen; Tastenkürzel betreffen alle Seiten.
SEITEN: dict[str, tuple[str, ...]] = {
    "01_erste_schritte.md": ("gui.py", "uebernahme.py"),
    "03_fotografieren.md": ("erkennung.py", "entzerrung.py", "bezuege.py"),
    "10_erfassung.md": ("gui.py", "gui_ansicht.py", "uebernahme.py", "korrektur.py", "sprachen/de/erfassung.toml",
                        "sprachen/de/erkennung.toml"),
    "11_bibliotheken.md": ("gui_bibliothek.py", "gui_einsaetze.py", "gui_schubladen.py", "gui_katalog.py",
                           "gui_tags.py", "gui_filter.py", "gui_vorschaukarte.py", "sprachen/de/bibliothek.toml",
                           "sprachen/de/einsaetze.toml", "sprachen/de/schubladen.toml", "sprachen/de/katalog.toml"),
    "12_einsatz.md": ("gui_einsatz.py", "gui_einsatz_stand.py", "gui_einsatz_vorgaben.py", "gui_vorschau3d.py",
                      "gui_hilfekarte.py", "sprachen/de/einsatz.toml", "sprachen/de/hilfekarten.toml",
                      "sprachen/de/vorschau3d.toml"),
    "13_schublade.md": ("gui_schublade.py", "schubladenplan.py", "sprachen/de/schublade.toml"),
    "14_grundplatte.md": ("gui_schublade.py", "kacheln.py", "gridfinity.py"),
    "15_export_drucken.md": ("gui_exportdialog.py", "gui_drucken.py", "gui_druckauftrag.py", "drucken.py",
                             "sprachen/de/exportdialog.toml", "sprachen/de/druckauftrag.toml",
                             "sprachen/de/drucker.toml"),
    "16_optionen.md": ("gui_optionen.py", "optionen.py", "sprachen/de/optionen.toml"),
    "20_tastenkuerzel.md": ("gui.py", "gui_einsatz.py", "gui_schublade.py", "gui_bibliothek.py", "gui_3dmaus.py"),
}


def kartenschluessel(datei: Path | None = None) -> list[str]:
    """Kartenschlüssel aus der deutschen Texttabelle der Hilfe-Karten (Tabellen der obersten Ebene)."""
    datei = datei or PAKET / "sprachen" / "de" / "hilfekarten.toml"
    with open(datei, "rb") as f:
        return [k for k, v in tomllib.load(f).items() if isinstance(v, dict)]


def karten_ohne_abschnitt(sprache: str = hi.QUELLE, ordner: Path | None = None,
                          schluessel: list[str] | None = None) -> list[str]:
    vorhanden: set[str] = set()
    for datei in hi.KAPITEL:
        vorhanden |= hi.anker(hi.quelle(datei, sprache, ordner)[0])
    return [k for k in (schluessel if schluessel is not None else kartenschluessel()) if k not in vorhanden]


def geaenderte_dateien(seit: str, repo: Path = REPO) -> list[str]:
    """Geänderte Dateien unter src/werkzeugkontur seit dem Commit, relativ zum Paket; Fehler als RuntimeError."""
    try:
        lauf = subprocess.run(["git", "diff", "--name-only", seit, "--", "src/werkzeugkontur"], cwd=repo,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError) as fehler:
        raise RuntimeError(f"git nicht aufrufbar: {fehler}") from fehler
    if lauf.returncode != 0:
        raise RuntimeError(lauf.stderr.strip() or f"git diff endete mit {lauf.returncode}")
    return [z.strip().removeprefix("src/werkzeugkontur/") for z in lauf.stdout.splitlines() if z.strip()]


def betroffene_kapitel(geaendert: list[str]) -> dict[str, list[str]]:
    treffer: dict[str, list[str]] = {}
    for datei, seiten in SEITEN.items():
        liste = [g for g in geaendert if g in seiten]
        if liste:
            treffer[datei] = liste
    return treffer


def bericht(seit: str | None = None, sprache: str = hi.QUELLE, ordner: Path | None = None,
            repo: Path = REPO) -> str:
    zeilen = [f"### Hilfe nachziehen (hilfe_abgleich, {datetime.date.today():%d.%m.%Y}, Sprache {sprache})", ""]
    fehlen = karten_ohne_abschnitt(sprache, ordner)
    if fehlen:
        for k in fehlen:
            zeilen.append(f"- [ ] Hilfe-Karte `{k}`: kein Abschnitt mit Anker `{{#{k}}}` in der Hilfe")
    else:
        zeilen.append("- Jede Hilfe-Karte hat einen Abschnitt.")
    if seit:
        try:
            kapitel = betroffene_kapitel(geaenderte_dateien(seit, repo))
        except RuntimeError as fehler:
            zeilen.append(f"- Änderungen seit `{seit}` nicht ermittelt: {fehler}")
        else:
            if not kapitel:
                zeilen.append(f"- Seit `{seit}` keine Änderung an Seiten, die ein Kapitel betreffen.")
            for datei, liste in kapitel.items():
                titel = hi.kapitel_titel(datei, sprache, ordner)
                namen = ", ".join(f"`{g}`" for g in liste)
                zeilen.append(f"- [ ] Kapitel „{titel}“ (`{datei}`) prüfen, seit `{seit}` geändert: {namen}")
    return "\n".join(zeilen) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m werkzeugkontur.hilfe_abgleich",
                                     description="Bericht: Hilfe-Karten ohne Abschnitt, Kapitel zu geänderten Seiten.")
    parser.add_argument("--seit", help="Commit, ab dem geänderte Seiten gemeldet werden")
    parser.add_argument("--sprache", default=hi.QUELLE, help="Sprache der Hilfe (Standard de)")
    try:
        args = parser.parse_args(argv)
    except SystemExit:                  # falscher Aufruf: Hinweis steht schon da, Bericht bleibt Bericht
        return 0
    text = bericht(args.seit, args.sprache)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
