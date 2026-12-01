# SPDX-License-Identifier: GPL-3.0-or-later
"""Grundplatten je Gridfinity-Feld und ihre Kacheln nach Druckbett (Suite S40 bis S45, B2, B14), ohne Qt und build123d.

Je Gridfinity-Feld eine Grundplatte: das Feld abzüglich des Spiels zur Wand je Seite (S40), aufgeteilt in die Zellen
des Rasters (`schubladenplan.FeldRaster`): ganze Zellen und Teilzellen tragen das Aufnahmeprofil, auch schmale Reste
(S41a, Block 74). Die Tasche einer Teilzelle ist die Tasche einer ganzen Zelle, an der Rasterlinie ausgerichtet und
nach außen verschoben, also dasselbe Raster wie der geschnittene Fuß unter einem Überstand (S28a); der Rand der Platte
schneidet sie senkrecht ab.

Kacheln (S42): Passt die Platte nicht aufs Druckbett, wird sie als Gitter geschnitten, die Schnitte laufen durch die
ganze Platte. Geschnitten wird nur auf inneren Rasterlinien zwischen ganzen Zellen; eine Teilzelle bleibt also an
der Nachbarzelle, und keine Kachel ist schmaler als eine Einheit. Je Achse wird
gierig geteilt (Block 98): vom Anfang her die am weitesten entfernte Rasterlinie, bei der das Stück noch aufs Bett
passt, zuletzt die kleinere Restkachel hinten rechts. So füllen die Kacheln das Druckbett möglichst aus. Alle Kacheln
einer Platte liegen gleich auf dem Bett (gerade oder um 90° gedreht); die Zuordnung mit weniger Kacheln gewinnt, bei
Gleichstand die mit der größeren kleinsten Kachel. Steckverbinder gibt es nicht.

Ein Feld mit weniger als einer ganzen Einheit in einer Richtung bekommt keine Grundplatte (Hinweis).

Nummern der Kacheln laufen über die ganze Schublade, je Feld in der Reihenfolge des Plans, im Feld von vorne nach
hinten und links nach rechts. Koordinaten in mm wie im Plan: Ursprung vorne links an der Innenwand.

Export (S44): `exportieren` schreibt je Kachel eine Datei (STL, 3MF oder STEP) und die Druckliste als CSV (UTF-8 mit
BOM; Kopfzeile, Trenner und Dezimalzeichen nach der Sprache, Deutsch: Semikolon und Komma). build123d wird erst dort
geladen. Texte aus `sprachen/<code>/schublade.toml` (Tabellen `variante`, `kacheln`).
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

from . import gridmass as gm
from . import schubladenplan as sp
from . import sprache
from .anzeigetexte import Texte, csv_format
from .schubladen import Schublade, zahl_text
from .sprache import tx

EINHEIT_MM = gm.RASTER_MM
LOCH_WAND_MM = gm.LOCH_WAND_MM      # Magnet- oder Schraubloch nur mit so viel Wand zum Rand der Kachel
FORMATE = ("stl", "3mf", "step")
FORMAT_NAMEN = {"stl": "STL", "3mf": "3MF", "step": "STEP"}   # nur Produktnamen, bleiben in jeder Sprache
VARIANTEN_NAMEN = Texte({gm.SCHLANK: lambda: tx("schublade.variante.schlank"),
                         gm.MAGNETE: lambda: tx("schublade.variante.magnete"),
                         gm.SCHRAUBEN: lambda: tx("schublade.variante.schrauben")})
DRUCKLISTE = "Druckliste.csv"       # Dateiname bleibt in jeder Sprache deutsch wie die Kacheldateien
_EPS = 1e-6
_BETT_TOLERANZ_MM = 0.01      # wie `einsatzmodell.Druckbett.passt`


class Bett(Protocol):
    """Was die Kachelung vom Druckbett braucht: Maße und `passt` (gerade oder gedreht), wie `einsatzmodell.Druckbett`.
    """
    breite_mm: float
    tiefe_mm: float

    def passt(self, breite_mm: float, tiefe_mm: float) -> bool: ...


@dataclass(frozen=True)
class Kachel:
    """Eine Kachel der Grundplatte. `rechteck`, `taschen` und `loecher` in Koordinaten der Schublade. Taschen sind
    die Quadrate (42 mm) der Aufnahmeprofile, die die Kachel schneidet; sie ragen bei Teilzellen über die Kachel
    hinaus. `ecken`: abgerundet (Ecke der ganzen Platte) vorne links, vorne rechts, hinten rechts, hinten links."""
    nummer: int
    feld_id: str
    spalte: int
    zeile: int
    rechteck: sp.Rechteck
    taschen: tuple[sp.Rechteck, ...]
    ecken: tuple[bool, bool, bool, bool]
    magnete: tuple[tuple[float, float], ...]
    schrauben: tuple[tuple[float, float], ...]
    passt: bool

    @property
    def einheiten(self) -> tuple[float, float]:
        """Breite und Tiefe in Einheiten, auf 0,1 gerundet (S44: Teilzellen als Dezimalzahl)."""
        return (round(self.rechteck.breite / EINHEIT_MM, 1), round(self.rechteck.tiefe / EINHEIT_MM, 1))

    @property
    def einheiten_text(self) -> str:
        """„4,6 × 3“."""
        b, t = self.einheiten
        return f"{zahl_text(b)} × {zahl_text(t)}"

    @property
    def mass_text(self) -> str:
        return tx("schublade.kacheln.mass", breite=zahl_text(sp.runden(self.rechteck.breite)),
                  tiefe=zahl_text(sp.runden(self.rechteck.tiefe)))

    def schluessel(self, einstellung: gm.Grundplatte) -> tuple:
        """Form der Kachel ohne ihre Lage (Ursprung vorne links an der Kachel): gleiche Schlüssel, gleicher Körper."""
        x0, y0 = self.rechteck.x0, self.rechteck.y0

        def r(w: float) -> float:
            return round(w, 3)
        return (r(self.rechteck.breite), r(self.rechteck.tiefe),
                tuple(sorted((r(t.x0 - x0), r(t.y0 - y0)) for t in self.taschen)), self.ecken,
                tuple(sorted((r(x - x0), r(y - y0)) for x, y in self.magnete)),
                tuple(sorted((r(x - x0), r(y - y0)) for x, y in self.schrauben)),
                einstellung.variante, r(einstellung.boden_mm), r(einstellung.magnet_durchmesser_mm),
                r(einstellung.magnet_tiefe_mm), r(einstellung.schraube_durchmesser_mm),
                r(einstellung.senkung_durchmesser_mm))


@dataclass(frozen=True)
class FeldPlatte:
    """Grundplatte eines Felds: Umriss, Raster, Kacheln (Spalten und Zeilen als Spannen in mm)."""
    feld_id: str
    rechteck: sp.Rechteck
    raster: sp.FeldRaster
    spalten: tuple[tuple[float, float], ...]
    zeilen: tuple[tuple[float, float], ...]
    kacheln: tuple[Kachel, ...]


@dataclass(frozen=True)
class Kachelung:
    """Alle Grundplatten einer Schublade. `hinweise`: Felder ohne Platte, Kacheln, die nicht aufs Bett passen."""
    platten: tuple[FeldPlatte, ...]
    hinweise: tuple[str, ...]

    @property
    def kacheln(self) -> list[Kachel]:
        return [k for p in self.platten for k in p.kacheln]


def druckliste_name() -> str:
    """Dateiname der Druckliste; fest deutsch (`DRUCKLISTE`), damit Dateinamen nicht von der Sprache abhängen."""
    return DRUCKLISTE


def hundertstel(wert: float) -> str:
    """Maß auf 0,01 mm mit dem Dezimalzeichen der Sprache, ohne Nullen am Ende: „4,65“, „7,85“, „3“."""
    return f"{wert:.2f}".rstrip("0").rstrip(".").replace(".", sprache.dezimalzeichen())


# Achse

def _achse(ar: sp.AchsRaster) -> tuple[float, float, list[float], list[tuple[float, float, str]]]:
    """Umriss (Anfang, Ende) der Platte auf einer Achse, die inneren Rasterlinien (mögliche Schnitte) und die Teile.
    Der Umriss ist die Summe der Teile, nicht Feld minus Spiel: der Rest ist auf 0,1 mm gerundet."""
    teile = ar.teile()
    anfang, ende = teile[0][0], teile[-1][0] + teile[-1][1]
    linien = [ar.raster_start + k * EINHEIT_MM for k in range(1, ar.n)]
    return anfang, ende, linien, teile


def teilung(anfang: float, ende: float, linien: list[float], stuecke: int) -> list[tuple[float, float]] | None:
    """Spanne in `stuecke` Stücke teilen, Schnitte nur auf `linien`, mit dem kleinsten größten Stück (Minimax).
    None, wenn es nicht so viele Schnittlinien gibt."""
    if stuecke < 1 or stuecke - 1 > len(linien):
        return None
    punkte = [anfang, *linien, ende]
    n = len(punkte) - 1
    unendlich = float("inf")
    # beste[m][c]: kleinstes größtes Stück, wenn m Stücke von punkte[0] bis punkte[c] reichen
    beste = [[unendlich] * (n + 1) for _ in range(stuecke + 1)]
    zurueck = [[-1] * (n + 1) for _ in range(stuecke + 1)]
    beste[0][0] = 0.0
    for m in range(1, stuecke + 1):
        for c in range(1, n + 1):
            for v in range(c):
                if beste[m - 1][v] == unendlich:
                    continue
                wert = max(beste[m - 1][v], punkte[c] - punkte[v])
                if wert < beste[m][c] - _EPS:
                    beste[m][c], zurueck[m][c] = wert, v
    if beste[stuecke][n] == unendlich:
        return None
    grenzen, c = [n], n
    for m in range(stuecke, 0, -1):
        c = zurueck[m][c]
        grenzen.append(c)
    grenzen.reverse()
    return [(punkte[a], punkte[b]) for a, b in zip(grenzen, grenzen[1:])]


def _taschenspanne(teile: list[tuple[float, float, str]], index: int, n: int) -> tuple[float, float]:
    """Spanne der Tasche (42 mm) eines Teils: an der ganzen Zelle selbst, bei einer Teilzelle vor dem Raster an
    der Rasterlinie nach außen verschoben, sonst ab ihrem Anfang. Jede Teilzelle hat eine Tasche (S41a)."""
    a, b, art = teile[index]
    if art == sp.GANZ:
        return a, a + EINHEIT_MM
    if index == 0 and n > 0:
        return a + b - EINHEIT_MM, a + b
    return a, a + EINHEIT_MM


# Kachelung

def _loch_drin(x: float, y: float, r: float, rechteck: sp.Rechteck) -> bool:
    """Regel aus `gridmass.loch_drin` (gilt auch für den geschnittenen Fuß im Überstand, Block 69)."""
    return gm.loch_drin(x, y, r, (rechteck.x0, rechteck.y0, rechteck.x1, rechteck.y1), LOCH_WAND_MM)


def teilung_gierig(anfang: float, ende: float, linien: list[float], grenze: float) -> list[tuple[float, float]] | None:
    """Spanne vom Anfang her so teilen, dass jedes Stück höchstens `grenze` lang ist: Schnitt jeweils auf der am
    weitesten entfernten Rasterlinie, bei der das Stück noch passt. Volle Stücke liegen am Anfang, das kleinere
    Reststück am Ende. None, wenn zwischen zwei Linien mehr als `grenze` liegt (kein erlaubter Schnitt)."""
    punkte = [anfang, *linien, ende]
    stuecke, i = [], 0
    while i < len(punkte) - 1:
        j = i
        while j + 1 < len(punkte) and punkte[j + 1] - punkte[i] <= grenze + _EPS:
            j += 1
        if j == i:
            return None
        stuecke.append((punkte[i], punkte[j]))
        i = j
    return stuecke


def _bettteilung(x0: float, x1: float, lx: list[float], y0: float, y1: float, ly: list[float],
                 bett: Bett) -> tuple[list, list, bool] | None:
    """Gierige Teilung beider Achsen aufs Druckbett: die Kacheln füllen das Bett möglichst aus (volle Kacheln ab
    vorne links, kleinere Restkachel hinten rechts). Alle Kacheln einer Platte liegen gleich ausgerichtet auf dem Bett:
    entweder x auf der Bett-Breite und y auf der Bett-Tiefe oder beide vertauscht (Kachel um 90° gedreht). Gewinnt
    die Zuordnung mit weniger Kacheln, bei Gleichstand die mit der größeren kleinsten Kachel (Fläche), danach die
    ungedrehte. None, wenn keine Zuordnung passt."""
    beste = None
    for gx, gy in ((bett.breite_mm, bett.tiefe_mm), (bett.tiefe_mm, bett.breite_mm)):
        sx = teilung_gierig(x0, x1, lx, gx + _BETT_TOLERANZ_MM)
        sy = teilung_gierig(y0, y1, ly, gy + _BETT_TOLERANZ_MM)
        if sx is None or sy is None:
            continue
        if not bett.passt(max(b - a for a, b in sx), max(b - a for a, b in sy)):
            continue
        klein = min(b - a for a, b in sx) * min(b - a for a, b in sy)
        wert = (len(sx) * len(sy), -klein)
        if beste is None or wert[0] < beste[0][0] or (wert[0] == beste[0][0] and wert[1] < beste[0][1] - _EPS):
            beste = (wert, (sx, sy, True))
    return beste[1] if beste else None


def _platte(raster: sp.FeldRaster, bett: Bett, einstellung: gm.Grundplatte, nummer: int) -> FeldPlatte:
    x0, x1, lx, tx = _achse(raster.x)
    y0, y1, ly, ty = _achse(raster.y)
    umriss = sp.Rechteck(x0, y0, x1, y1)
    wahl = _bettteilung(x0, x1, lx, y0, y1, ly, bett)
    if wahl is None:                       # Bett kleiner als zwei Einheiten: so fein wie möglich
        wahl = (teilung(x0, x1, lx, len(lx) + 1), teilung(y0, y1, ly, len(ly) + 1), False)
    spalten, zeilen, _passt = wahl
    # Taschen aller Zellen, auch der Teilzellen
    taschen = []
    for kx in range(len(tx)):
        sx = _taschenspanne(tx, kx, raster.nx)
        for ky in range(len(ty)):
            sy = _taschenspanne(ty, ky, raster.ny)
            # Mitte der Zelle (nicht der Tasche): ordnet die Tasche ihrer Kachel zu
            mitte = (tx[kx][0] + tx[kx][1] / 2, ty[ky][0] + ty[ky][1] / 2)
            taschen.append((sp.Rechteck(sx[0], sy[0], sx[1], sy[1]), mitte))
    d = EINHEIT_MM / 2 - gm.LOCH_ABSTAND_RAND_MM
    kacheln = []
    for zeile, (a_y, b_y) in enumerate(zeilen):
        for spalte, (a_x, b_x) in enumerate(spalten):
            r = sp.Rechteck(a_x, a_y, b_x, b_y)
            eigene = tuple(t for t, (mx, my) in taschen if a_x < mx < b_x and a_y < my < b_y)
            magnete, schrauben = [], []
            if einstellung.variante == gm.MAGNETE:
                rm = einstellung.magnet_durchmesser_mm / 2
                for t in eigene:
                    cx, cy = (t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2
                    magnete += [(cx + sx * d, cy + sy * d) for sy in (-1, 1) for sx in (-1, 1)
                                if _loch_drin(cx + sx * d, cy + sy * d, rm, r)]
            elif einstellung.variante == gm.SCHRAUBEN:
                rs = einstellung.senkung_durchmesser_mm / 2
                for t in eigene:
                    cx, cy = (t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2
                    if _loch_drin(cx, cy, rs, r):
                        schrauben.append((cx, cy))
            ecken = (spalte == 0 and zeile == 0, spalte == len(spalten) - 1 and zeile == 0,
                     spalte == len(spalten) - 1 and zeile == len(zeilen) - 1,
                     spalte == 0 and zeile == len(zeilen) - 1)
            kacheln.append(Kachel(nummer, raster.feld_id, spalte, zeile, r, eigene, ecken, tuple(magnete),
                                  tuple(schrauben), bett.passt(r.breite, r.tiefe)))
            nummer += 1
    return FeldPlatte(raster.feld_id, umriss, raster, tuple(spalten), tuple(zeilen), tuple(kacheln))


def kachelung(plan: sp.Plan, bett: Bett) -> Kachelung:
    """Grundplatten aller Gridfinity-Felder des Plans mit ihren Kacheln."""
    platten, hinweise = [], []
    nummer = 1
    for lage in plan.felder():
        raster = sp.raster(lage, plan.spiel_mm)
        if raster is None:
            continue
        if raster.nx < 1 or raster.ny < 1:
            hinweise.append(tx("schublade.kacheln.feld_zu_schmal", feld=lage.id.upper()))
            continue
        platte = _platte(raster, bett, plan.grundplatte, nummer)
        nummer += len(platte.kacheln)
        platten.append(platte)
        grosse = [k for k in platte.kacheln if not k.passt]
        if grosse:
            hinweise.append(tx("schublade.kacheln.passt_nicht", feld=lage.id.upper(), n=len(grosse),
                               breite=zahl_text(bett.breite_mm), tiefe=zahl_text(bett.tiefe_mm)))
    return Kachelung(tuple(platten), tuple(hinweise))


def kachel_text(k: Kachelung) -> str:
    """„4 Kacheln in 1 Feld“ für Eigenschaften und Statuszeile."""
    n, f = len(k.kacheln), len(k.platten)
    if not n:
        return tx("schublade.kacheln.keine")
    kacheln = tx("schublade.kacheln.anzahl", n=n)
    return tx("schublade.kacheln.in_feldern", kacheln=kacheln, n=f) if f > 1 else kacheln


# Dateien

_ERSATZ = (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss"), ("×", "x"))


def ascii_name(text: str) -> str:
    """Nur Buchstaben, Ziffern, Komma, Punkt, Minus und Unterstrich; Umlaute umschrieben, der Rest wird „_“."""
    for a, b in _ERSATZ:
        text = text.replace(a, b)
    text = re.sub(r"[^A-Za-z0-9,.\-_]+", "_", text.encode("ascii", "ignore").decode("ascii"))
    return text.strip("._") or "Schublade"


def praefix(s: Schublade | None) -> str:
    """„Werkstatt-S1-3“: Ort, Schrank und Nummer der Schublade."""
    if s is None:
        return "Schublade"
    return ascii_name(f"{s.ort}-S{s.schrank}-{s.nummer}")


def dateiname(vorne: str, k: Kachel, endung: str) -> str:
    """„Werkstatt-S1-3_FeldF1_Kachel2_4,6x3.stl“."""
    b, t = k.einheiten
    return ascii_name(f"{vorne}_Feld{k.feld_id.upper()}_Kachel{k.nummer}_{zahl_text(b, ',')}x{zahl_text(t, ',')}") + f".{endung}"


def druckliste_schreiben(pfad: Path, kacheln: list[Kachel], einstellung: gm.Grundplatte,
                         dateien: list[str] | None = None) -> Path:
    """Druckliste als CSV (UTF-8 mit BOM). Kopfzeile in der Sprache, Trenner und Dezimalzeichen nach der
    Windows-Region (`csv_format`, deutsch: Semikolon, Dezimalkomma). Lage: vordere linke Ecke der Kachel ab Innenwand
    links und vorne."""
    pfad = Path(pfad)
    trenner, dezimal = csv_format()
    with pfad.open("w", encoding="utf-8-sig", newline="") as datei, sprache.dezimalzeichen_fuer(dezimal):
        w = csv.writer(datei, delimiter=trenner)
        w.writerow([tx("schublade.kacheln.spalte.kachel"), tx("schublade.kacheln.spalte.feld"),
                    tx("schublade.kacheln.spalte.einheiten"), tx("schublade.kacheln.spalte.breite"),
                    tx("schublade.kacheln.spalte.tiefe"), tx("schublade.kacheln.spalte.lage_links"),
                    tx("schublade.kacheln.spalte.lage_vorne"), tx("schublade.kacheln.spalte.spalte"),
                    tx("schublade.kacheln.spalte.zeile"), tx("schublade.kacheln.spalte.variante"),
                    tx("schublade.kacheln.spalte.hoehe"), tx("schublade.kacheln.spalte.datei")])
        for i, k in enumerate(kacheln):
            r = k.rechteck
            w.writerow([k.nummer, k.feld_id.upper(), k.einheiten_text, zahl_text(sp.runden(r.breite)),
                        zahl_text(sp.runden(r.tiefe)), zahl_text(sp.runden(r.x0)), zahl_text(sp.runden(r.y0)),
                        k.spalte + 1, k.zeile + 1, VARIANTEN_NAMEN[einstellung.variante],
                        hundertstel(einstellung.hoehe_mm),
                        dateien[i] if dateien else ""])
    return pfad


def exportieren(plan: sp.Plan, bett: Bett, ordner: Path, endung: str = "stl", vorne: str = "Schublade",
                fortschritt: Callable[[int, int], bool] | None = None,
                fehler: Callable[[str, Exception], None] | None = None) -> list[Path]:
    """Je Kachel eine Datei in `ordner` und die Druckliste. `fortschritt(fertig, gesamt)` nach jeder Kachel; liefert
    es False, bricht der Export ab (die Druckliste fehlt dann). Liefert die geschriebenen Pfade.

    Ohne `fehler` bricht ein Fehler an einer Kachel den Export ab. Mit `fehler(dateiname, ausnahme)` (Druckauftrag,
    S54) wird er gemeldet und die nächste Kachel gerechnet; in der Druckliste bleibt die Spalte Datei dann leer."""
    if endung not in FORMATE:
        raise ValueError(tx("schublade.kacheln.format_unbekannt", format=repr(endung)))
    from . import gridfinity as g             # build123d erst hier laden
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    kacheln = kachelung(plan, bett).kacheln
    if not kacheln:
        raise ValueError(tx("schublade.kacheln.keine_grundplatte"))
    pfade, namen = [], []
    for i, k in enumerate(kacheln):
        if fortschritt is not None and not fortschritt(i, len(kacheln)):
            return pfade
        name = dateiname(vorne, k, endung)
        ziel = ordner / name
        try:
            with g.GEOMETRIE_SPERRE:
                teil = g.grundplatte_koerper(k, plan.grundplatte, gemerkt=True)
                if endung == "stl":
                    g.stl_schreiben(teil, ziel)
                elif endung == "step":
                    g.step_schreiben(teil, ziel)
                else:
                    g.dreimf_schreiben({Path(name).stem: teil}, ziel)
        except Exception as ausnahme:              # noqa: BLE001 – Geometriekern und Dateisystem melden vieles
            if fehler is None:
                raise
            fehler(name, ausnahme)
            namen.append("")
            continue
        pfade.append(ziel)
        namen.append(name)
    if fortschritt is not None:
        fortschritt(len(kacheln), len(kacheln))
    pfade.append(druckliste_schreiben(ordner / f"{vorne}_{druckliste_name()}", kacheln, plan.grundplatte, namen))
    return pfade
