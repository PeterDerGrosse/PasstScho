# SPDX-License-Identifier: GPL-3.0-or-later
"""Lizenzen der Bibliotheken (Block 138), ohne Qt.

`pakete()` liefert je Paket Name, Version, Lizenz und Link. Gesammelt wird über `importlib.metadata` die Hülle der
Abhängigkeiten ab `WURZELN` (die Pakete aus requirements.txt ohne pytest), nicht alles, was in der Umgebung liegt.
Dazu kommen fest die Bausteine in fremden Paketen (Qt, OpenCascade, FFmpeg) und die mitgelieferten Schriften (OFL).

Beim Bau der exe schreibt `python -m werkzeugkontur.lizenzen --ziel build\\lizenzen` (aus bauen.bat):
- `lizenzen.json`: die Liste, die Spec legt sie nach `werkzeugkontur/lizenzen.json` ins Paket. Im Programm liest
  `pakete()` diese Datei; im Quellbetrieb (keine Datei) läuft dieselbe Sammlung zur Laufzeit.
- `lizenzen/`: die Lizenztexte für den Ordner `lizenzen` neben PasstScho.exe. Aus den Paketen selbst je Paket alle
  LICENSE-, COPYING-, NOTICE- und AUTHORS-Dateien der Metadaten (Apache-NOTICE so, wie die Pakete sie mitbringen) und
  die Drittlizenzen von OpenCV (`cv2/LICENSE-3RD-PARTY.txt`, darin FFmpeg); dazu die Texte aus `installer/lizenzen`
  (LGPL 3 und GPL 3 von Qt, LGPL 2.1 und Ausnahme von OpenCascade, LGPL 2.1 von FFmpeg), die keines der Pakete
  enthält, und die OFL der Schriften. `UEBERSICHT.txt` nennt alles.
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import sys
from dataclasses import asdict, dataclass
from importlib import metadata
from pathlib import Path

HIER = Path(__file__).resolve().parent
DATEI = HIER / "lizenzen.json"           # nur in der exe vorhanden (Spec)
SCHRIFTEN = HIER / "schriften"
REPO_TEXTE = HIER.parent.parent / "installer" / "lizenzen"

# requirements.txt ohne pytest (Test) – test_lizenzen prüft, dass beide zusammenpassen
WURZELN = ("opencv-python", "numpy", "PySide6", "ezdxf", "Pillow", "build123d", "fonttools", "manifold3d", "hidapi")

_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_TEXTDATEI = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.IGNORECASE)


@dataclass(frozen=True)
class Paket:
    name: str
    version: str
    lizenz: str
    link: str
    art: str = ""                    # "" Python-Paket, BAUSTEIN (in `paket` enthalten) oder SCHRIFT
    paket: str = ""                  # bei BAUSTEIN: das Paket, das ihn mitbringt


BAUSTEIN = "baustein"
SCHRIFT = "schrift"

# Bausteine in fremden Paketen und Schriften: stehen in keinen Python-Metadaten. Anzeigetexte baut der Dialog (tx)
FEST = (
    Paket("Qt", "", "LGPL-3.0-only", "https://www.qt.io/licensing/open-source-lgpl-obligations", BAUSTEIN, "PySide6"),
    Paket("Open CASCADE Technology", "", "LGPL-2.1-only WITH OCCT-exception-1.0", "https://dev.opencascade.org",
          BAUSTEIN, "cadquery-ocp-novtk"),       # build123d braucht cadquery-ocp-novtk (über cadquery-ocp-proxy)
    Paket("FFmpeg", "", "LGPL-2.1-or-later", "https://ffmpeg.org/legal.html", BAUSTEIN, "opencv-python"),
    Paket("Inter", "", "OFL-1.1", "https://rsms.me/inter/", SCHRIFT),
    Paket("Atkinson Hyperlegible", "", "OFL-1.1", "https://www.brailleinstitute.org/freefont/", SCHRIFT),
)


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _abhaengigkeiten(dist: metadata.Distribution) -> list[str]:
    """Namen der Pflicht-Abhängigkeiten. Extras fallen weg; andere Marker (Plattform) wertet `packaging` aus, wenn
    vorhanden, sonst zählen sie mit."""
    namen = []
    for zeile in dist.requires or []:
        teile = zeile.split(";", 1)
        marker = teile[1] if len(teile) > 1 else ""
        if "extra" in marker:
            continue
        if marker.strip():
            try:
                from packaging.markers import Marker          # nur zur Auswertung, keine Pflicht
                if not Marker(marker).evaluate():
                    continue
            except Exception:                                  # noqa: BLE001 – ohne packaging: mitzählen
                pass
        treffer = _NAME.match(teile[0])
        if treffer:
            namen.append(treffer.group(1))
    return namen


def huelle(wurzeln=WURZELN) -> dict[str, metadata.Distribution]:
    """Alle installierten Pakete, die `wurzeln` brauchen, samt diesen; Schlüssel ist der normierte Name."""
    gefunden: dict[str, metadata.Distribution] = {}
    offen = list(wurzeln)
    while offen:
        name = offen.pop()
        schluessel = _norm(name)
        if schluessel in gefunden:
            continue
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        gefunden[schluessel] = dist
        offen.extend(_abhaengigkeiten(dist))
    return gefunden


_ERKENNUNG = (("Apache License", "Apache-2.0"), ("Permission is hereby granted, free of charge", "MIT"),
              ("Redistribution and use in source and binary forms", "BSD"),
              ("GNU LESSER GENERAL PUBLIC LICENSE", "LGPL"), ("GNU GENERAL PUBLIC LICENSE", "GPL"))


def _aus_lizenzdatei(dist: metadata.Distribution | None) -> str:
    """Lizenz am Anfang der mitgelieferten Lizenzdatei erkennen (Pakete ohne Angabe in den Metadaten, z. B. ocpsvg)."""
    if dist is None:
        return ""
    for quelle, _ziel in _texte_aus_paket(dist):
        if not re.search(r"LICEN[CS]E|COPYING", quelle.name, re.IGNORECASE):
            continue
        try:
            kopf = quelle.read_text(encoding="utf-8", errors="replace")[:2000]
        except OSError:
            continue
        for merkmal, name in _ERKENNUNG:
            if merkmal in kopf:
                return name
    return ""


def lizenz_text(meta, dist: metadata.Distribution | None = None) -> str:
    """Kurzangabe der Lizenz: License-Expression, sonst Klassifikatoren, sonst ein kurzes License-Feld, sonst aus der
    Lizenzdatei erkannt; leer, wenn nichts davon (der Dialog zeigt dafür einen Text)."""
    ausdruck = (meta.get("License-Expression") or "").strip()
    if ausdruck:
        return ausdruck
    klassen = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    klassen = [k for k in klassen if k and k != "OSI Approved"]
    if klassen:
        return " / ".join(dict.fromkeys(klassen))
    feld = (meta.get("License") or "").strip()
    if feld and "\n" not in feld and len(feld) <= 60:
        return feld
    return _aus_lizenzdatei(dist)


def link_text(meta) -> str:
    """Homepage oder Quelle des Pakets, sonst PyPI."""
    urls = {}
    for eintrag in meta.get_all("Project-URL") or []:
        name, _, url = eintrag.partition(",")
        urls[name.strip().lower()] = url.strip()
    for name in ("homepage", "source", "repository", "source code"):
        if urls.get(name, "").startswith("http"):
            return urls[name]
    seite = (meta.get("Home-page") or "").strip()
    if seite.startswith("http"):
        return seite
    return f"https://pypi.org/project/{meta.get('Name')}/"


def sammeln(wurzeln=WURZELN) -> list[Paket]:
    """Liste aus den installierten Paketen, sortiert nach Name, mit den festen Einträgen."""
    liste = []
    for dist in huelle(wurzeln).values():
        meta = dist.metadata
        liste.append(Paket(meta.get("Name") or "?", dist.version, lizenz_text(meta, dist), link_text(meta)))
    liste += FEST
    liste.append(Paket("Python", platform.python_version(), "PSF-2.0", "https://docs.python.org/3/license.html"))
    return sorted(liste, key=lambda p: p.name.casefold())


def pakete() -> list[Paket]:
    """Die mitgelieferte Liste (exe), sonst zur Laufzeit gesammelt (Quellbetrieb)."""
    if DATEI.is_file():
        try:
            roh = json.loads(DATEI.read_text(encoding="utf-8"))
            return [Paket(**{k: str(v) for k, v in e.items() if k in Paket.__dataclass_fields__}) for e in roh]
        except (OSError, ValueError, TypeError):
            pass
    return sammeln()


def _texte_aus_paket(dist: metadata.Distribution) -> list[tuple[Path, Path]]:
    """Lizenzdateien eines Pakets als (Quelle, Pfad im Ziel): in den Metadaten (`*.dist-info`, Unterordner wie bei
    numpy bleiben erhalten) und die Drittlizenzen von OpenCV."""
    dateien = []
    for datei in dist.files or []:
        teile = datei.parts
        in_meta = bool(teile) and teile[0].endswith(".dist-info")
        drittlizenz = datei.name == "LICENSE-3RD-PARTY.txt"
        if (in_meta and _TEXTDATEI.search(datei.name)) or drittlizenz:
            pfad = Path(dist.locate_file(datei))
            if pfad.is_file():
                dateien.append((pfad, Path(*teile[1:]) if in_meta else Path(datei.name)))
    return dateien


def ordner_schreiben(ziel: Path, wurzeln=WURZELN, repo_texte: Path = REPO_TEXTE) -> list[Path]:
    """`ziel/lizenzen.json` und `ziel/lizenzen/…` schreiben (siehe Modul-Docstring). Liefert die geschriebenen Dateien.
    Bricht ab, wenn ein Text aus `installer/lizenzen` fehlt."""
    ziel = Path(ziel)
    texte = ziel / "lizenzen"
    if texte.exists():
        shutil.rmtree(texte)
    texte.mkdir(parents=True)
    geschrieben = []
    liste = sammeln(wurzeln)
    (ziel / DATEI.name).write_text(json.dumps([asdict(p) for p in liste], ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    geschrieben.append(ziel / DATEI.name)
    zeilen = ["Lizenzen der Bibliotheken in PasstScho", "", "PasstScho selbst: GPL-3.0-or-later (LICENSE).", ""]
    for dist in sorted(huelle(wurzeln).values(), key=lambda d: _norm(d.metadata.get("Name") or "")):
        name = dist.metadata.get("Name") or "?"
        for quelle, relativ in _texte_aus_paket(dist):
            if relativ.parts and relativ.parts[0] == "licenses":      # dist-info/licenses/… wie die Pakete sie ablegen
                relativ = Path(*relativ.parts[1:])
            datei = texte / name / relativ
            if datei.exists():                          # gleicher Name in dist-info und Paket (cv2)
                continue
            datei.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(quelle, datei)
            geschrieben.append(datei)
    noetig = ("Qt-LGPL-3.0-only.txt", "Qt-GPL-3.0-only.txt", "OCCT-LGPL-2.1.txt", "OCCT-LGPL-Exception-1.0.txt",
              "FFmpeg-LGPL-2.1.txt")
    fehlen = [n for n in noetig if not (Path(repo_texte) / n).is_file()]
    if fehlen:
        raise FileNotFoundError(f"Lizenztexte fehlen in {repo_texte}: {', '.join(fehlen)}")
    for name in noetig:
        datei = texte / name
        shutil.copyfile(Path(repo_texte) / name, datei)
        geschrieben.append(datei)
    python = Path(sys.base_prefix) / "LICENSE.txt"         # CPython steckt in der exe
    if python.is_file():
        datei = texte / "Python" / "LICENSE.txt"
        datei.parent.mkdir(exist_ok=True)
        shutil.copyfile(python, datei)
        geschrieben.append(datei)
    for name in ("OFL.txt", "OFL-Inter.txt"):
        if (SCHRIFTEN / name).is_file():
            datei = texte / "Schriften" / name
            datei.parent.mkdir(exist_ok=True)
            shutil.copyfile(SCHRIFTEN / name, datei)
            geschrieben.append(datei)
    for p in liste:
        zusatz = f" (in {p.paket})" if p.art == BAUSTEIN else " (Schrift)" if p.art == SCHRIFT else ""
        zeilen.append(f"{p.name} {p.version}".strip() + f" – {p.lizenz or '?'} – {p.link}{zusatz}")
    zeilen += ["", "Qt: LGPL-3.0 (Qt-LGPL-3.0-only.txt mit Qt-GPL-3.0-only.txt). Die Qt-Bibliotheken liegen als",
               "eigene DLL-Dateien im Programmordner und lassen sich austauschen.",
               "Open CASCADE Technology: LGPL-2.1 mit Ausnahme (OCCT-LGPL-2.1.txt, OCCT-LGPL-Exception-1.0.txt).",
               "FFmpeg in OpenCV: LGPL-2.1 (FFmpeg-LGPL-2.1.txt, opencv-python/LICENSE-3RD-PARTY.txt).",
               "Schriften Inter und Atkinson Hyperlegible: SIL Open Font License 1.1 (Schriften/)."]
    uebersicht = texte / "UEBERSICHT.txt"
    uebersicht.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    geschrieben.append(uebersicht)
    return geschrieben


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lizenzliste und Lizenztexte für den Bau der exe schreiben")
    parser.add_argument("--ziel", type=Path, required=True)
    args = parser.parse_args(argv)
    dateien = ordner_schreiben(args.ziel)
    print(f"{len(dateien)} Dateien nach {args.ziel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
