# SPDX-License-Identifier: GPL-3.0-or-later
"""Setzt die SPDX-Zeile in jede .py-Datei unter src/, tests/, werkzeug/ und installer/ (Block 138).

Aufruf: .venv/Scripts/python.exe werkzeug/spdx_zeilen.py

Die Zeile kommt als erste Zeile, nach einer Shebang- und einer Encoding-Zeile. Am übrigen Inhalt ändert sich
nichts: BOM und Zeilenende (CRLF/LF) bleiben, eine Datei mit Zeile bleibt unverändert. `tests/test_lizenzzeilen.py`
prüft, dass keine Datei fehlt.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ZEILE = b"# SPDX-License-Identifier: GPL-3.0-or-later"
ORDNER = ("src", "tests", "werkzeug", "installer")
_BOM = b"\xef\xbb\xbf"
_ENCODING = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*[-\w.]+")


def hat_zeile(daten: bytes) -> bool:
    """Steht die SPDX-Zeile in den ersten drei Zeilen (vor ihr höchstens Shebang und Encoding)?"""
    return any(z.strip() == ZEILE for z in daten.removeprefix(_BOM).splitlines()[:3])


def mit_zeile(daten: bytes) -> bytes:
    """Inhalt mit SPDX-Zeile; ohne Änderung, wenn sie schon da ist."""
    if hat_zeile(daten):
        return daten
    bom = _BOM if daten.startswith(_BOM) else b""
    rest = daten[len(bom):]
    zeilen = rest.splitlines(keepends=True)
    ende = b"\r\n" if b"\r\n" in rest else b"\n"
    vorne = 0
    if zeilen and zeilen[0].startswith(b"#!"):
        vorne = 1
    if len(zeilen) > vorne and _ENCODING.match(zeilen[vorne]):
        vorne += 1
    kopf = zeilen[:vorne]
    if kopf and not kopf[-1].endswith((b"\n", b"\r")):
        kopf[-1] += ende
    return bom + b"".join(kopf) + ZEILE + ende + b"".join(zeilen[vorne:])


def dateien(wurzel: Path) -> list[Path]:
    return sorted(p for o in ORDNER if (wurzel / o).is_dir() for p in (wurzel / o).rglob("*.py")
                  if "__pycache__" not in p.parts)


def main() -> int:
    wurzel = Path(__file__).resolve().parent.parent
    geaendert = 0
    for pfad in dateien(wurzel):
        alt = pfad.read_bytes()
        neu = mit_zeile(alt)
        if neu != alt:
            pfad.write_bytes(neu)
            geaendert += 1
    print(f"SPDX-Zeile ergänzt in {geaendert} Dateien")
    return 0


if __name__ == "__main__":
    sys.exit(main())
