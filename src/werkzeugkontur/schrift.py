# SPDX-License-Identifier: GPL-3.0-or-later
"""Umrisse einer Beschriftung aus der mitgelieferten Schrift (Lastenheft der Suite S27a).

Schrift ist Atkinson Hyperlegible Bold (SIL Open Font License 1.1, Lizenz in `schriften/OFL.txt`), geladen aus dem
Repository von Google Fonts auf GitHub (`ofl/atkinsonhyperlegible`). Die Umrisse kommen über fontTools aus der Datei,
ohne Qt und ohne Geometriekern. Draufsicht, Vorschaubild, Ebenenprüfung, DXF und SVG und der 3D-Körper nehmen alle
dieselben Umrisse; so stimmen roter Rahmen, Export und Körper überein.

Maße: `hoehe_mm` ist die Großbuchstabenhöhe (S27a). Zeilenabstand aus Ober- und Unterlänge der Schrift. Der Block ist
um die Mitte seines Rahmens zentriert, jede Zeile für sich mittig. Kerning (GPOS) wird nicht angewandt.

Ein Umriss besteht aus Segmenten: ("linie", p0, p1) oder ("bogen", p0, c, p1) mit quadratischer Bézierkurve. Der
Körper baut daraus echte Kurven, alles andere tastet ab (`abtasten`).

Systemschriften (Block 105): Jeder Text kann eine installierte Schrift tragen (`schriftart`, ihr voller Name wie
„Arial Bold“). Leer heißt die Vorgabe Atkinson Hyperlegible Bold. `systemschriften` sucht einmal je Prozess alle
TTF und OTF in den Schriftordnern von Windows (System und Benutzer) und behält nur die, die diese Pipeline verarbeiten
kann: TrueType- oder CFF-Umrisse (kein CFF2), Zeichen A, O, B, 8, a, g vorhanden, A und O mit Umrissen, O mit Loch.
`schriftdatei` findet die Datei zu einem Namen nur auf schnellen Wegen (Block 102b): Hinweis aus dem Einsatz, dann
Registry. Die volle Suche dauert im frischen Prozess Sekunden und läuft deshalb nur beim
Aufklappen der Liste, nie bei der Frage „fehlt die Schrift?“ (GUI, Rechenprozess, B-Rep-Dienst). Eine Schrift, die nur
die Suche findet (nicht in der Registry), speichert der Text mit ihrem Pfad als Hinweis (`schriftdatei` im JSON,
`datei_hinweis`); der Hinweis wird zuerst geprüft. Fehlt die Schrift, setzen alle Wege mit Atkinson
(`wirksame_schrift`), der Name bleibt im Einsatz.
"""

from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

SCHRIFT_DATEI = Path(__file__).with_name("schriften") / "AtkinsonHyperlegible-Bold.ttf"
LIZENZ_DATEI = SCHRIFT_DATEI.with_name("OFL.txt")
SCHRIFT_NAME = "Atkinson Hyperlegible Bold"
PRUEFZEICHEN = "AOB8ag"          # muss eine Systemschrift haben, um wählbar zu sein
ENDUNGEN = (".ttf", ".otf")
MAX_ZEILEN = 2                   # zweizeilig möglich (S27a)

Segment = tuple                  # ("linie", p0, p1) | ("bogen", p0, c, p1), Punkte als (x, y) in mm


@dataclass(frozen=True)
class Kontur:
    """Geschlossener Umriss aus Segmenten; `loch`: liegt in einem anderen Umriss desselben Zeichens."""

    segmente: tuple[Segment, ...]
    loch: bool = False

    def punkte(self, schritt_mm: float = 0.2) -> np.ndarray:
        return abtasten(self.segmente, schritt_mm)


@dataclass(frozen=True)
class Zeichen:
    """Ein Zeichen (Glyphe) mit allen Umrissen; fällt beim Export nur als Ganzes weg („schwebende Buchstaben“)."""

    zeichen: str
    konturen: tuple[Kontur, ...]


@dataclass(frozen=True)
class Satz:
    """Gesetzter Text um den Ursprung, ungedreht, in mm."""

    zeichen: tuple[Zeichen, ...]
    breite_mm: float             # Rahmen des Blocks (Vorschub, Zeilenhöhe)
    hoehe_mm: float
    rahmen: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)   # x0, y0, x1, y1 über Block und Umrisse


def abtasten(segmente, schritt_mm: float = 0.2) -> np.ndarray:
    """Segmente als Punktfolge (ohne den doppelten Endpunkt), Bögen mit höchstens `schritt_mm` Sehne."""
    punkte = []
    for s in segmente:
        if s[0] == "linie":
            punkte.append(s[1])
            continue
        p0, c, p1 = (np.asarray(p, dtype=float) for p in s[1:])
        laenge = np.linalg.norm(c - p0) + np.linalg.norm(p1 - c)
        n = max(2, math.ceil(laenge / max(schritt_mm, 1e-3)))
        t = np.linspace(0.0, 1.0, n, endpoint=False)[:, None]
        punkte.extend(((1 - t) ** 2 * p0 + 2 * (1 - t) * t * c + t ** 2 * p1).tolist())
    return np.asarray(punkte, dtype=float).reshape(-1, 2)


def _flaeche(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def _innen(punkt, polygon: np.ndarray) -> bool:
    """Gerade-Ungerade-Regel ohne OpenCV (dieses Modul soll schlank bleiben)."""
    x, y = punkt
    xs, ys = polygon[:, 0], polygon[:, 1]
    xn, yn = np.roll(xs, -1), np.roll(ys, -1)
    kreuzt = (ys > y) != (yn > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xk = xs + (y - ys) * (xn - xs) / (yn - ys)
    return bool(np.count_nonzero(kreuzt & (x < xk)) % 2)


try:                                             # fontTools kommt mit ezdxf und build123d
    from fontTools.pens.basePen import BasePen
    from fontTools.ttLib import TTFont
except ImportError:                              # pragma: no cover – dann gibt es keine Schrift
    BasePen = object
    TTFont = None


class _Sammler(BasePen):
    """Sammelt die Umrisse einer Glyphe in Schrifteinheiten; Komponenten (ä) zerlegt BasePen selbst."""

    def __init__(self, glyphen) -> None:
        super().__init__(glyphen)
        self.konturen: list[list[Segment]] = []
        self._aktuell: list[Segment] = []
        self._start = self._letzter = (0.0, 0.0)

    def _moveTo(self, p) -> None:  # noqa: N802
        self._aktuell = []
        self._start = self._letzter = (float(p[0]), float(p[1]))

    def _lineTo(self, p) -> None:  # noqa: N802
        p = (float(p[0]), float(p[1]))
        if p != self._letzter:
            self._aktuell.append(("linie", self._letzter, p))
        self._letzter = p

    def _qCurveToOne(self, c, p) -> None:  # noqa: N802
        p = (float(p[0]), float(p[1]))
        self._aktuell.append(("bogen", self._letzter, (float(c[0]), float(c[1])), p))
        self._letzter = p

    def _curveToOne(self, c1, c2, p) -> None:  # noqa: N802 – kubisch (nur OTF): als eine quadratische angenähert
        a, e = np.asarray(self._letzter, float), np.asarray(p, float)
        c = (3 * np.asarray(c1, float) + 3 * np.asarray(c2, float) - a - e) / 4
        self._qCurveToOne((float(c[0]), float(c[1])), (float(e[0]), float(e[1])))

    def _closePath(self) -> None:  # noqa: N802
        if self._letzter != self._start:
            self._aktuell.append(("linie", self._letzter, self._start))
        if len(self._aktuell) >= 2:
            self.konturen.append(self._aktuell)
        self._aktuell = []

    _endPath = _closePath


@dataclass(frozen=True)
class _Schrift:
    em: float
    gross: float                 # Großbuchstabenhöhe in Schrifteinheiten
    zeile: float                 # Zeilenabstand in Schrifteinheiten
    ttf: object                  # fontTools.ttLib.TTFont


# Systemschriften (Block 105)

def schriftordner() -> list[Path]:
    """Schriftordner von Windows: System und Benutzer (dort landen Schriften, die ohne Adminrechte installiert sind)."""
    ordner = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"]
    lokal = os.environ.get("LOCALAPPDATA")
    if lokal:
        ordner.append(Path(lokal) / "Microsoft" / "Windows" / "Fonts")
    return ordner


def _voller_name(f) -> str:
    try:
        return " ".join(str(f["name"].getBestFullName() or "").split())
    except Exception:                                    # noqa: BLE001 – kaputte Namenstabelle
        return ""


def pruefen(pfad: Path) -> str | None:
    """Voller Name der Schrift, wenn diese Pipeline sie verarbeiten kann (siehe Modultext); sonst None."""
    if TTFont is None or pfad.suffix.lower() not in ENDUNGEN:
        return None
    stumm = logging.getLogger("fontTools")
    stufe = stumm.level
    stumm.setLevel(logging.ERROR)                        # Zeitstempel und Ähnliches in fremden Schriften
    try:
        f = TTFont(str(pfad), lazy=True)
        try:
            if "CFF2" in f or not ("glyf" in f or "CFF " in f) or "head" not in f or "hhea" not in f:
                return None
            cmap = f.getBestCmap() or {}
            if not all(ord(c) in cmap for c in PRUEFZEICHEN):
                return None
            menge = f.getGlyphSet()
            for c in "AO":
                sammler = _Sammler(menge)
                menge[cmap[ord(c)]].draw(sammler)
                if not sammler.konturen:
                    return None
                if c == "O" and sum(k.loch for k in _loecher_bestimmen(sammler.konturen)) < 1:
                    return None
            return _voller_name(f) or None
        finally:
            f.close()
    except Exception:                                    # noqa: BLE001 – jede kaputte Datei heißt: nicht wählbar
        return None
    finally:
        stumm.setLevel(stufe)


def systemschriften() -> dict[str, Path]:
    """Wählbare Systemschriften als {voller Name: Datei}, nach Namen sortiert, einmal je Prozess gesucht (etwa 2 bis
    3 s bei 700 Dateien, im frischen Prozess länger). Gleicher Name in zwei Ordnern: der erste gilt. Atkinson steht
    nicht darin. Nur für die Liste zum Wählen; `schriftdatei` nimmt das Ergebnis nie."""
    return _systemschriften_suchen()


def suche_gelaufen() -> bool:
    """Hat `systemschriften` in diesem Prozess schon gesucht?"""
    return _systemschriften_suchen.cache_info().currsize > 0


@lru_cache(maxsize=1)
def _systemschriften_suchen() -> dict[str, Path]:
    gefunden: dict[str, Path] = {}
    for ordner in schriftordner():
        try:
            dateien = sorted(p for p in ordner.iterdir() if p.suffix.lower() in ENDUNGEN)
        except OSError:
            continue
        for pfad in dateien:
            name = pruefen(pfad)
            if name and name.casefold() != SCHRIFT_NAME.casefold():
                gefunden.setdefault(name, pfad)
    return dict(sorted(gefunden.items(), key=lambda e: e[0].casefold()))


systemschriften.cache_clear = _systemschriften_suchen.cache_clear      # für Tests wie bei lru_cache


def _registry_dateien() -> list[tuple[str, Path]]:
    """Einträge der Windows-Registry für Schriften (Anzeigename, Datei), System und Benutzer."""
    try:
        import winreg
    except ImportError:                                  # pragma: no cover – nicht Windows
        return []
    ergebnis = []
    for wurzel in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            schluessel = winreg.OpenKey(wurzel, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
        except OSError:
            continue
        i = 0
        while True:
            try:
                name, wert, _typ = winreg.EnumValue(schluessel, i)
            except OSError:
                break
            i += 1
            if isinstance(wert, str):
                pfad = Path(wert) if os.path.isabs(wert) else schriftordner()[0] / wert
                ergebnis.append((str(name), pfad))
    return ergebnis


_HINWEISE: dict[str, Path] = {}  # Name (casefold) -> Datei aus dem Einsatz, nur über die Suche gefunden (Block 102b)


def _name(name) -> str:
    return " ".join(str(name or "").split())


def hinweis_merken(name: str, datei) -> None:
    """Pfad aus dem Einsatz (`Text.schriftdatei`) für diesen Namen merken; `schriftdatei` prüft ihn zuerst."""
    name = _name(name)
    if not name or not datei:
        return
    pfad = Path(datei)
    if _HINWEISE.get(name.casefold()) != pfad:
        _HINWEISE[name.casefold()] = pfad
        schriftdatei.cache_clear()


def _registry_datei(name: str) -> Path | None:
    """Datei über die Registry-Einträge mit gleichem ersten Wort (Millisekunden)."""
    wort = name.split()[0].casefold()
    for anzeige, pfad in _registry_dateien():
        if anzeige.casefold().startswith(wort) and pfad.is_file():
            gefunden = pruefen(pfad)
            if gefunden is not None and gefunden.casefold() == name.casefold():
                return pfad
    return None


@lru_cache(maxsize=64)
def schriftdatei(name: str) -> Path | None:
    """Datei der Schrift mit diesem vollen Namen; leer oder Atkinson: die mitgelieferte Datei; nicht gefunden oder
    nicht verarbeitbar: None. Nur schnelle Wege (Block 102b): erst ein Hinweis aus dem Einsatz (`hinweis_merken`),
    dann die Registry. Die Suche bleibt außen vor, auch wenn sie schon gelaufen ist: so setzen GUI, Rechenprozess
    und B-Rep-Dienst immer gleich."""
    name = _name(name)
    if not name or name.casefold() == SCHRIFT_NAME.casefold():
        return SCHRIFT_DATEI
    hinweis = _HINWEISE.get(name.casefold())
    if hinweis is not None and hinweis.is_file() and (pruefen(hinweis) or "").casefold() == name.casefold():
        return hinweis
    return _registry_datei(name)


def datei_hinweis(name: str) -> str:
    """Pfad, den ein Text zu dieser Schrift im JSON mitspeichert: nur, wenn die Registry sie nicht kennt, sie aber
    über einen Hinweis oder eine schon gelaufene Suche gefunden wird. Sonst leer."""
    name = _name(name)
    if not name or name.casefold() == SCHRIFT_NAME.casefold() or _registry_datei(name) is not None:
        return ""
    pfad = schriftdatei(name)
    if pfad is None and suche_gelaufen():
        pfad = next((p for n, p in _systemschriften_suchen().items() if n.casefold() == name.casefold()), None)
    if pfad is not None:
        hinweis_merken(name, pfad)
    return str(pfad) if pfad is not None else ""


def vorhanden(name: str, datei: str = "") -> bool:
    """Lässt sich mit dieser Schrift setzen? Leer (Vorgabe) immer. `datei`: Hinweis aus dem Einsatz."""
    hinweis_merken(name, datei)
    return schriftdatei(name) is not None


def wirksame_schrift(name: str, datei: str = "") -> str:
    """Schrift, mit der tatsächlich gesetzt wird: der Name, wenn vorhanden, sonst die Vorgabe Atkinson (leer)."""
    name = _name(name)
    return name if name and name.casefold() != SCHRIFT_NAME.casefold() and vorhanden(name, datei) else ""


@lru_cache(maxsize=16)
def _schrift(name: str = "") -> _Schrift:
    pfad = schriftdatei(name) if name else SCHRIFT_DATEI
    if pfad is None:                                     # fehlende Schrift: Rückfall auf die Vorgabe
        pfad = SCHRIFT_DATEI
    if TTFont is None or not pfad.is_file():
        raise FileNotFoundError(f"Schrift {pfad.name} fehlt")
    f = TTFont(str(pfad), lazy=True)
    em = float(f["head"].unitsPerEm)
    hhea = f["hhea"]
    os2 = f["OS/2"] if "OS/2" in f else None
    gross = float(getattr(os2, "sCapHeight", 0) or 0)
    if gross <= 0:                                       # ältere Schriften ohne Angabe: Höhe des H messen
        try:
            menge, cmap = f.getGlyphSet(), f.getBestCmap()
            from fontTools.pens.boundsPen import BoundsPen
            stift = BoundsPen(menge)
            menge[cmap[ord("H")]].draw(stift)
            gross = float(stift.bounds[3]) if stift.bounds else 0.0
        except Exception:                                # noqa: BLE001
            gross = 0.0
    gross = gross or 0.7 * em
    zeile = float(hhea.ascent - hhea.descent + hhea.lineGap) or 1.2 * em
    return _Schrift(em, gross, zeile, f)


@lru_cache(maxsize=4096)
def _glyphe(zeichen: str, name: str = "") -> tuple[float, tuple]:
    """Vorschub und Konturen (Schrifteinheiten) eines Zeichens; unbekannte Zeichen werden zum Fragezeichen."""
    f = _schrift(name).ttf
    cmap = f.getBestCmap()
    glyphe = cmap.get(ord(zeichen)) or cmap.get(ord("?")) or ".notdef"
    menge = f.getGlyphSet()
    sammler = _Sammler(menge)
    menge[glyphe].draw(sammler)
    return float(menge[glyphe].width), tuple(tuple(k) for k in sammler.konturen)


def verfuegbar() -> bool:
    try:
        _schrift()
        return True
    except (FileNotFoundError, OSError, KeyError):
        return False


def zeilen(text: str) -> list[str]:
    """Text in höchstens MAX_ZEILEN Zeilen (weitere hängen an der letzten), ohne Steuerzeichen."""
    teile = [z.replace("\t", " ").replace("\r", "") for z in str(text).split("\n")]
    if len(teile) > MAX_ZEILEN:
        teile = teile[:MAX_ZEILEN - 1] + [" ".join(teile[MAX_ZEILEN - 1:])]
    return teile


def zeilenabstand_mm(hoehe_mm: float, schriftart: str = "", datei: str = "") -> float:
    """Abstand zweier Grundlinien bei Großbuchstabenhöhe `hoehe_mm` (wie in `setzen`)."""
    s = _schrift(wirksame_schrift(schriftart, datei))
    return s.zeile * float(hoehe_mm) / s.gross


def _skalieren(seg: Segment, faktor: float, dx: float, dy: float) -> Segment:
    return (seg[0], *((p[0] * faktor + dx, p[1] * faktor + dy) for p in seg[1:]))


def setzen(text: str, hoehe_mm: float, schriftart: str = "", datei: str = "") -> Satz:
    """Text mit Großbuchstabenhöhe `hoehe_mm` setzen, Block um den Ursprung. Leerer Text: leerer Satz. `schriftart`:
    voller Name einer Systemschrift (Block 105); leer oder nicht vorhanden: Atkinson Hyperlegible Bold. `datei`:
    Pfad als Hinweis (`Text.schriftdatei`)."""
    return _setzen(text, float(hoehe_mm), wirksame_schrift(schriftart, datei))


@lru_cache(maxsize=256)
def _setzen(text: str, hoehe_mm: float, schriftart: str) -> Satz:
    s = _schrift(schriftart)
    faktor = float(hoehe_mm) / s.gross
    reihen = zeilen(text)
    zeile_mm = s.zeile * faktor
    breiten = [sum(_glyphe(z, schriftart)[0] for z in r) * faktor for r in reihen]
    breite = max(breiten, default=0.0)
    # Grundlinien: Mitte des Blocks (erste Oberkante bis letzte Grundlinie) auf y = 0
    hoehe = hoehe_mm + (len(reihen) - 1) * zeile_mm
    erste = hoehe / 2 - hoehe_mm
    zeichen = []
    for i, (reihe, b) in enumerate(zip(reihen, breiten)):
        x = -b / 2
        y = erste - i * zeile_mm
        for z in reihe:
            vorschub, konturen = _glyphe(z, schriftart)
            if konturen:
                ks = [tuple(_skalieren(seg, faktor, x, y) for seg in k) for k in konturen]
                zeichen.append(Zeichen(z, _loecher_bestimmen(ks)))
            x += vorschub * faktor
    punkte = [k.punkte(0.5) for z in zeichen for k in z.konturen]
    x0, y0, x1, y1 = -breite / 2, -hoehe / 2, breite / 2, hoehe / 2
    if punkte:
        alle = np.vstack(punkte)
        x0, y0 = min(x0, float(alle[:, 0].min())), min(y0, float(alle[:, 1].min()))
        x1, y1 = max(x1, float(alle[:, 0].max())), max(y1, float(alle[:, 1].max()))
    if x1 - x0 < hoehe_mm:                       # leerer Text: Rahmen bleibt greifbar
        x0, x1 = -hoehe_mm / 2, hoehe_mm / 2
    return Satz(tuple(zeichen), breite, hoehe, (x0, y0, x1, y1))


def _loecher_bestimmen(konturen: list[tuple]) -> tuple[Kontur, ...]:
    """Loch ist, was in einer ungeraden Zahl anderer Umrisse desselben Zeichens liegt (ohne Annahme über die
    Laufrichtung)."""
    punkte = [abtasten(k, 0.5) for k in konturen]
    ergebnis = []
    for i, (k, p) in enumerate(zip(konturen, punkte)):
        if len(p) < 3 or abs(_flaeche(p)) < 1e-6:
            continue
        probe = p[0]
        tiefe = sum(_innen(probe, q) for j, q in enumerate(punkte) if j != i and len(q) >= 3)
        ergebnis.append(Kontur(k, bool(tiefe % 2)))
    return tuple(ergebnis)


def transformieren(seg: Segment, mitte, drehung_grad: float) -> Segment:
    """Segment um den Ursprung drehen (gegen den Uhrzeigersinn) und nach `mitte` schieben."""
    r = math.radians(drehung_grad)
    c, s = math.cos(r), math.sin(r)
    mx, my = float(mitte[0]), float(mitte[1])
    return (seg[0], *((mx + c * x - s * y, my + s * x + c * y) for x, y in seg[1:]))
