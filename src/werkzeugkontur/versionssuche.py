# SPDX-License-Identifier: GPL-3.0-or-later
"""Versionssuche und Spendenhinweis (Block 138), ohne Qt.

Versionssuche: höchstens einmal am Tag fragt das Programm die öffentliche GitHub-API nach dem neuesten Release
(`URL`). Gesendet wird nur die Anfrage selbst mit dem User-Agent „PasstScho/<version>“, ohne Konto, ohne Kennung und
ohne Daten über den Nutzer. Es ist die einzige eigene Internetverbindung des Programms. Ein Selbst-Update gibt es nicht,
nur einen Hinweis mit Link auf die Download-Seite.

`holen(url, kopf, zeitlimit) -> bytes` ist austauschbar (Tests ersetzen es, siehe conftest; dort wirft es). `suchen`
liefert immer ein `Ergebnis` und wirft nie: Fehler, kein Netz und 404 (das öffentliche Repository gibt es noch nicht)
sind `NICHT_ERREICHBAR`; die automatische Suche bleibt damit still, „Jetzt suchen“ im Dialog „Über“ zeigt es an.

Tags: „v0.4.0“, „0.4“, „V1.2.3“. Fehlende Stellen gelten als 0 (0.4 = 0.4.0). Ein Zusatz („v0.4.0-rc1“, „0.4.0.dev1“,
„0.4.0b2“) zählt als Vorabversion: kleiner als dieselbe Version ohne Zusatz, aber größer als jede ältere (0.4.0-rc1 >
0.3.0). Tags ohne Ziffern am Anfang oder mit mehr als 20 Stellen je Zahl gelten als ungültig, also nie als neuer.

Spendenhinweis: einmal nach dem `SPENDE_AB_EXPORT`. Export, danach höchstens einmal je neuer Version
(`spendenhinweis_faellig`). „Nicht mehr anzeigen“ schaltet ihn für immer ab.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Callable

from . import __version__

URL = "https://api.github.com/repos/PeterDerGrosse/PasstScho/releases/latest"
RELEASES = "https://github.com/PeterDerGrosse/PasstScho/releases"
ZEITLIMIT_S = 8.0
SPENDE_AB_EXPORT = 10

NEU = "neu"
AKTUELL = "aktuell"
NICHT_ERREICHBAR = "nicht_erreichbar"

_TAG = re.compile(r"^\s*[vV]?(\d{1,20}(?:\.\d{1,20}){0,5})([-_.+]?[A-Za-z][0-9A-Za-z.\-_+]{0,30})?\s*$")


@dataclass(frozen=True)
class Ergebnis:
    status: str                  # NEU, AKTUELL oder NICHT_ERREICHBAR
    version: str = ""            # Version des neuesten Release ohne „v“, z. B. "0.4.0"
    url: str = ""                # Download-Seite (html_url des Release)


def _zerlegen(text: str | None) -> tuple[tuple[int, ...], bool] | None:
    """(Zahlen, Vorabversion?) oder None."""
    if not isinstance(text, str) or len(text) > 80:
        return None
    treffer = _TAG.match(text)
    if treffer is None:
        return None
    return tuple(int(teil) for teil in treffer.group(1).split(".")), treffer.group(2) is not None


def version_tupel(text: str | None) -> tuple[int, ...] | None:
    """„v0.4.0“ → (0, 4, 0), „v0.4.0-rc1“ → (0, 4, 0) (Basis ohne Zusatz); None, wenn ungültig."""
    teile = _zerlegen(text)
    return teile[0] if teile is not None else None


def ist_neuer(tag: str | None, aktuell: str = __version__) -> bool:
    """Ist das Release `tag` neuer als die laufende Version? Ungültige Angaben: nein. Gleiche Basis: die Fassung
    ohne Zusatz ist neuer als die Vorabversion."""
    a, b = _zerlegen(tag), _zerlegen(aktuell)
    if a is None or b is None:
        return False
    laenge = max(len(a[0]), len(b[0]))
    za, zb = a[0] + (0,) * (laenge - len(a[0])), b[0] + (0,) * (laenge - len(b[0]))
    return (za, not a[1]) > (zb, not b[1])


def anzeige(version: str) -> str:
    """Version für den Hinweis „PasstScho x.y ist da“: ohne „v“ und ohne angehängtes „.0“ (0.4.0 → 0.4); eine
    Vorabversion bleibt, wie sie ist (0.4.0-rc1)."""
    teile = _zerlegen(version)
    if teile is None or teile[1]:
        return version.strip().lstrip("vV") if isinstance(version, str) else ""
    t = teile[0]
    while len(t) > 2 and t[-1] == 0:
        t = t[:-1]
    return ".".join(str(z) for z in t)


def faellig(letzte: str | None, heute: date | None = None) -> bool:
    """Automatische Suche fällig? Höchstens einmal am Kalendertag: `letzte` ist das Datum des letzten Versuchs
    (ISO, „2026-12-01“). Unlesbar oder in der Zukunft (Uhr verstellt) zählt als fällig."""
    heute = heute or date.today()
    try:
        zuletzt = date.fromisoformat(letzte) if letzte else None
    except (TypeError, ValueError):
        zuletzt = None
    return zuletzt is None or zuletzt != heute


def _urllib_holen(url: str, kopf: dict[str, str], zeitlimit: float) -> bytes:
    anfrage = urllib.request.Request(url, headers=kopf, method="GET")
    with urllib.request.urlopen(anfrage, timeout=zeitlimit) as antwort:      # noqa: S310 – feste https-URL
        return antwort.read(256 * 1024)


holen: Callable[[str, dict[str, str], float], bytes] = _urllib_holen


def kopfzeilen(version: str = __version__) -> dict[str, str]:
    """Nur User-Agent und Accept; keine Kennung, kein Konto."""
    return {"User-Agent": f"PasstScho/{version}", "Accept": "application/vnd.github+json"}


def suchen(version: str = __version__) -> Ergebnis:
    """Neuestes Release abfragen. Wirft nie; jeder Fehler (auch 404, kaputtes JSON) ist NICHT_ERREICHBAR."""
    try:
        roh = holen(URL, kopfzeilen(version), ZEITLIMIT_S)
        daten = json.loads(roh.decode("utf-8"))
        if not isinstance(daten, dict):
            return Ergebnis(NICHT_ERREICHBAR)
        tag = daten.get("tag_name")
        neu = version_tupel(tag)
        if neu is None:
            return Ergebnis(NICHT_ERREICHBAR)
        url = daten.get("html_url")
        if not (isinstance(url, str) and url.startswith("https://github.com/")):
            url = RELEASES
        text = tag.strip().lstrip("vV")
        return Ergebnis(NEU if ist_neuer(tag, version) else AKTUELL, text, url)
    except Exception:                                  # noqa: BLE001 – kein Netz, 404, Zeitlimit, Unsinn: still
        return Ergebnis(NICHT_ERREICHBAR)


def spendenhinweis_faellig(exporte: int, gezeigt_version: str, aus: bool, version: str = __version__) -> bool:
    """Nach dem Zählen eines Exports: Hinweis zeigen? Nie, wenn abgeschaltet oder vor dem 10. Export. Sonst einmal
    (noch nie gezeigt) und danach je Version höchstens einmal (gezeigt in einer anderen, älteren Version)."""
    if aus or exporte < SPENDE_AB_EXPORT:
        return False
    if not gezeigt_version:
        return True
    return ist_neuer(version, gezeigt_version)
