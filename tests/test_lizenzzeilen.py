# SPDX-License-Identifier: GPL-3.0-or-later
"""Block 138: Jede .py-Datei unter src/, tests/, werkzeug/ und installer/ trägt die SPDX-Zeile (GPLv3)."""
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
ZEILE = "# SPDX-License-Identifier: GPL-3.0-or-later"
ORDNER = ("src", "tests", "werkzeug", "installer")      # werkzeug/ fehlt im öffentlichen Repository


def _hat_zeile(pfad: Path) -> bool:
    text = pfad.read_bytes().decode("utf-8", errors="replace").lstrip("﻿")
    kopf = text.splitlines()[:3]                         # vor der Zeile höchstens Shebang und Encoding
    return any(z.strip() == ZEILE for z in kopf)


def test_jede_py_datei_hat_spdx_zeile():
    dateien = [p for o in ORDNER if (WURZEL / o).is_dir() for p in (WURZEL / o).rglob("*.py")
               if "__pycache__" not in p.parts]
    assert len(dateien) > 100
    fehlen = sorted(p.relative_to(WURZEL).as_posix() for p in dateien if not _hat_zeile(p))
    assert not fehlen, ("SPDX-Zeile fehlt (werkzeug/spdx_zeilen.py ergänzt sie):\n  " + "\n  ".join(fehlen))
