# SPDX-License-Identifier: GPL-3.0-or-later
"""Auto-Anordnen (S21b): Werkzeuge eines Einsatzes platzsparend legen, als Vorschlag mit einem Schritt im Verlauf.

Vorgehen:

- Jedes Werkzeug ist ein Teil. Sein Grundriss ist alles, was auch die Größe des Bins bestimmt (`_gruppe`): Tasche mit
  Offset, Griffmulden, abziehende Formen und Beschriftungen, die am Werkzeug hängen. Diese wandern über den Rahmen des
  Werkzeugs von selbst mit, geändert werden nur Lage und Drehung.
- Probiert werden die Drehungen 0°, 90°, 180° und 270° und dieselben vier Lagen um die bisherige Drehung, falls sie
  schräg war. Gespiegelt wird nie. Ein Teil mit Beschriftung kommt nicht so zu liegen, dass eine Schrift auf dem
  Kopf steht.
- Freie Mulden, Formen und Beschriftungen bleiben als Gruppe zusammen (ein Raster aus Bit-Löchern zerfällt nicht)
  und werden nur verschoben. Liegt eine solche Gruppe an einer Tasche (näher als der Steg), hängt sie für das
  Anordnen an diesem Werkzeug; dann wird das Werkzeug nur verschoben, nicht gedreht.
- Dauerhafte Gruppen (Block 141 Spur B, `Einsatz.gruppen`) sind ein starrer Block: alle Mitglieder samt dem, was an
  ihren Werkzeugen hängt, werden gemeinsam verschoben, nie gedreht und nicht einzeln umsortiert. Zapfen zählen nicht
  (sie wandern in der Oberfläche mit ihrem Träger oder ihrer Gruppe).
- Gepackt wird auf einem Raster von 0,5 mm: Jeder Grundriss wird um den halben Steg aufgeweitet, die Fläche des Bins
  um den halben Steg eingezogen (mit den abgerundeten Ecken). Grundrisse, die sich auf dem Raster nicht berühren,
  halten also den Steg ein. Das Teil kommt an die unterste, dann linkeste freie Stelle (bottom-left), die größten
  zuerst; dazu zwei weitere Reihenfolgen und dieselben drei links zuerst (mit Überstand auch von oben und von
  rechts, damit eine tiefe Tasche nicht vorne im Überstand landet). Von den Lösungen der kleinsten Größe gewinnt
  die mit dem kleinsten Rahmen.
- Größe: mit „Größe automatisch“ die kleinste Fläche in Einheiten (bei Gleichstand die quadratischere, dann die
  breitere), bis zum Druckbett. Sonst nur die eingestellte Größe; passt dort nichts, bleibt alles, wie es war.
- Jede Lösung geht durch `einsatzmodell.pruefen`: kein neuer Befund zu Steg, Wand oder Rand. Ist die bisherige
  Anordnung schon ohne solche Befunde und mindestens so klein, bleibt sie.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import einsatzmodell as em
from . import gridmass as gm
from .sprache import tx

RASTER_MM = 0.5
WINKEL = (0.0, 90.0, 180.0, 270.0)
FREI_NAEHE_MM = 3.0              # freie Objekte so nah beieinander bilden eine Gruppe
GROESSE_MAX = 20                 # Einheiten je Seite höchstens (wie im Designer)
ZEITGRENZE_S = 4.0               # danach keine weiteren Größen mehr versuchen
LAGE_ARTEN = ("steg", "wand", "ausserhalb")         # darf ein Vorschlag nie haben
ZUSATZ_ARTEN = ("beschriftung",)        # hängt auch an der Lage: nicht mehr Befunde als vorher


@dataclass
class Ergebnis:
    geaendert: bool
    text: str
    vorher: tuple[int, int] = (1, 1)
    nachher: tuple[int, int] = (1, 1)


@dataclass
class _Lage:
    """Ein Teil in einer Drehung: Grundriss als Maske auf dem Raster und die Lage ihres Ursprungs."""

    winkel: float | None                 # absolute Drehung des Werkzeugs; None: nur verschieben
    maske: np.ndarray                    # uint8, Zeile = y, Spalte = x
    x0: float                            # Ecke der Maske, wenn der Bezug des Teils auf (0, 0) liegt
    y0: float


@dataclass
class _Teil:
    name: str
    platzierung: em.Platzierung | None   # Werkzeug; None: Gruppe aus freien Objekten
    frei: list = field(default_factory=list)          # freie Objekte (Griffmulde, Form, Text, DataMatrix)
    bezug: tuple[float, float] = (0.0, 0.0)           # nur verschieben: Bezug vor dem Anordnen
    lagen: list[_Lage] = field(default_factory=list)
    flaeche: float = 0.0                 # Pixel der größten Maske, zum Sortieren
    weitere: list = field(default_factory=list)       # Gruppe (Block 141): weitere Werkzeuge, starr mitverschoben


# Grundrisse

def _drehen(punkte: np.ndarray, winkel: float) -> np.ndarray:
    r = math.radians(winkel)
    c, s = math.cos(r), math.sin(r)
    return np.column_stack([c * punkte[:, 0] - s * punkte[:, 1], s * punkte[:, 0] + c * punkte[:, 1]])


def _maske(polygone: list[np.ndarray], aufweitung: float, reserve_px: int) -> tuple[np.ndarray, float, float]:
    """Polygone auf das Raster, um `aufweitung` (plus Reserve) gewachsen. Ergebnis: Maske und ihre Ecke."""
    alle = np.vstack(polygone)
    k = int(math.ceil(aufweitung / RASTER_MM)) + reserve_px
    rand = (k + 2) * RASTER_MM
    x0, y0 = alle.min(axis=0) - rand
    x1, y1 = alle.max(axis=0) + rand
    b = int(math.ceil((x1 - x0) / RASTER_MM)) + 1
    h = int(math.ceil((y1 - y0) / RASTER_MM)) + 1
    maske = np.zeros((h, b), np.uint8)
    teile = 16
    for p in polygone:
        # Pixel (Zeile i, Spalte j) steht für das Quadrat ab x0 + j·R, Mitte bei +R/2
        q = np.round(((p - (x0, y0)) / RASTER_MM - 0.5) * teile).astype(np.int32)
        cv2.fillPoly(maske, [q.reshape(-1, 1, 2)], 1, cv2.LINE_8, 4)
        cv2.polylines(maske, [q.reshape(-1, 1, 2)], True, 1, 1, cv2.LINE_8, 4)
    if k > 0:
        maske = cv2.dilate(maske, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1)))
    # leere Ränder abschneiden
    zeilen, spalten = np.flatnonzero(maske.any(axis=1)), np.flatnonzero(maske.any(axis=0))
    maske = maske[zeilen[0]:zeilen[-1] + 1, spalten[0]:spalten[-1] + 1]
    return np.ascontiguousarray(maske), float(x0 + spalten[0] * RASTER_MM), float(y0 + zeilen[0] * RASTER_MM)


def _normal(winkel: float) -> float:
    """Winkel nach (−180, 180]."""
    w = math.fmod(winkel, 360.0)
    if w <= -180:
        w += 360
    elif w > 180:
        w -= 360
    return w


def _werkzeug_grundriss(einsatz: em.Einsatz, eintraege: dict, p: em.Platzierung
                        ) -> tuple[list[np.ndarray], list[float]]:
    """Grundriss eines Werkzeugs ungedreht mit dem Bezug auf (0, 0), dazu die Drehungen seiner Beschriftungen."""
    probe = em.Platzierung(p.kennung, 0.0, 0.0, 0.0, p.gespiegelt, p.tiefe_mm, p.offset_mm, p.id, p.mulden, p.formen,
                           p.linien, p.zonen, p.beschriftungen, stand=p.stand)
    leer = em.Einsatz(breite=einsatz.breite, tiefe=einsatz.tiefe, hoehe=einsatz.hoehe, boden_mm=einsatz.boden_mm,
                      tiefe_mm=einsatz.tiefe_mm, offset_mm=einsatz.offset_mm, steg_mm=einsatz.steg_mm,
                      werkzeuge=[probe])
    t = em.tasche_aufloesen(leer, probe, em.wirksamer_eintrag(p, eintraege))
    polygone = [em.offset_umriss(t.punkte, t.rest_offset_mm) if t.rest_offset_mm > 0 else t.punkte]
    polygone += [em.mulde_umriss(m) for m in em.mulden_aufloesen(leer, [t])]
    polygone += [f.umriss() for f in em.formen_aufloesen(leer, [t]) if not f.erhoehend and not f.wirkungslos]
    schilder = em.beschriftungen_aufloesen(leer, [t], ebenen=False) if p.beschriftungen else []
    polygone += [x.umriss() for x in schilder]
    return polygone, [x.drehung_grad for x in schilder]


def _lesbar(winkel: float, schriften: list[float]) -> bool:
    return all(abs(_normal(s + winkel)) <= 90.0 + 1e-6 for s in schriften)


def _freie_objekte(einsatz: em.Einsatz, liste: list[em.Tasche]) -> list[tuple[object, np.ndarray]]:
    """Freie Mulden, Formen und Beschriftungen mit ihrem Umriss im Bin."""
    objekte = []
    for m in em.mulden_aufloesen(einsatz, liste):
        if m.platzierung_id is None:
            objekte.append((m.griffmulde, em.mulde_umriss(m)))
    for f in em.formen_aufloesen(einsatz, liste):
        if f.frei:
            objekte.append((f.form, f.umriss()))
    if einsatz.beschriftungen:
        for x in em.beschriftungen_aufloesen(einsatz, liste, ebenen=False):
            if x.frei:
                objekte.append((x.objekt, x.umriss()))
    return objekte


def _rahmen_abstand(a: np.ndarray, b: np.ndarray) -> float:
    lo = np.maximum(a.min(axis=0) - b.max(axis=0), b.min(axis=0) - a.max(axis=0))
    return float(np.linalg.norm(np.maximum(lo, 0.0)))


def _gruppieren(objekte: list[tuple[object, np.ndarray]]) -> list[list[int]]:
    """Freie Objekte, deren Rahmen sich bis auf FREI_NAEHE_MM nahekommen, in Gruppen (Union-Find)."""
    eltern = list(range(len(objekte)))

    def wurzel(i: int) -> int:
        while eltern[i] != i:
            eltern[i] = eltern[eltern[i]]
            i = eltern[i]
        return i

    for i in range(len(objekte)):
        for j in range(i + 1, len(objekte)):
            if _rahmen_abstand(objekte[i][1], objekte[j][1]) <= FREI_NAEHE_MM:
                eltern[wurzel(i)] = wurzel(j)
    gruppen: dict[int, list[int]] = {}
    for i in range(len(objekte)):
        gruppen.setdefault(wurzel(i), []).append(i)
    return list(gruppen.values())


def _werkzeug_im_bin(einsatz: em.Einsatz, t: em.Tasche) -> list[np.ndarray]:
    """Grundriss eines Werkzeugs in seiner jetzigen Lage im Bin: Tasche mit Offset und was an ihm hängt."""
    p = t.platzierung
    polygone = [em.offset_umriss(t.punkte, t.rest_offset_mm) if t.rest_offset_mm > 0 else t.punkte]
    polygone += [em.mulde_umriss(m) for m in em.mulden_aufloesen(einsatz, [t]) if m.platzierung_id == p.id]
    polygone += [f.umriss() for f in em.formen_aufloesen(einsatz, [t])
                 if f.platzierung_id == p.id and not f.erhoehend and not f.wirkungslos]
    if p.beschriftungen:
        polygone += [x.umriss() for x in em.beschriftungen_aufloesen(einsatz, [t], ebenen=False)
                     if x.platzierung_id == p.id]
    return polygone


def _teile(einsatz: em.Einsatz, eintraege: dict, reserve_px: int) -> list[_Teil]:
    liste, _ = em.taschen(einsatz, eintraege)
    aufweitung = einsatz.steg_mm / 2
    nach_id = {t.platzierung.id: t for t in liste}
    objekte = _freie_objekte(einsatz, liste)
    # dauerhafte Gruppen (Block 141 Spur B): je Gruppe Werkzeuge und freie Objekte, starr als ein Teil
    gruppe_von: dict[tuple[str, str], int] = {}
    for k, g in enumerate(einsatz.gruppen):
        for art, kennung in g.mitglieder:
            if art != "zapfen":
                gruppe_von[("tasche" if art == "tasche" else "frei", kennung)] = k
    im_verbund = {i for i, (o, _u) in enumerate(objekte) if ("frei", o.id) in gruppe_von}
    # freie Gruppen zuordnen: an einer Tasche hängen oder eigene Teile
    anhang: dict[str, list[int]] = {}
    eigene: list[list[int]] = []
    ohne = [i for i in range(len(objekte)) if i not in im_verbund]
    for teilgruppe in _gruppieren([objekte[i] for i in ohne]):
        gruppe = [ohne[i] for i in teilgruppe]
        ziel = None
        for t in liste:
            tasche = em.offset_umriss(t.punkte, t.rest_offset_mm) if t.rest_offset_mm > 0 else t.punkte
            if any(_rahmen_abstand(objekte[i][1], tasche) < einsatz.steg_mm and
                   em.randabstand(objekte[i][1], tasche, einsatz.steg_mm + 1.0) < einsatz.steg_mm for i in gruppe):
                ziel = t.platzierung.id
                break
        if ziel is None:
            eigene.append(gruppe)
        else:
            anhang.setdefault(ziel, []).extend(gruppe)
    teile = []
    verbund: dict[int, dict] = {}                 # Gruppe -> Werkzeuge und freie Objekte
    for p in einsatz.werkzeuge:
        k = gruppe_von.get(("tasche", p.id))
        if k is not None:
            verbund.setdefault(k, {"werkzeuge": [], "frei": []})["werkzeuge"].append(p)
    for i in sorted(im_verbund):
        verbund.setdefault(gruppe_von[("frei", objekte[i][0].id)], {"werkzeuge": [], "frei": []})["frei"].append(i)
    for p in einsatz.werkzeuge:
        if ("tasche", p.id) in gruppe_von:
            continue
        t = nach_id[p.id]
        teil = _Teil(t.eintrag.name, p)
        if p.id in anhang:
            # starr: bisherige Drehung, Grundriss im Bin relativ zur bisherigen Lage
            polygone = _werkzeug_im_bin(einsatz, t) + [objekte[i][1] for i in anhang[p.id]]
            teil.frei = [objekte[i][0] for i in anhang[p.id]]
            teil.bezug = (p.x_mm, p.y_mm)
            rel = [q - teil.bezug for q in polygone]
            teil.lagen.append(_Lage(None, *_maske(rel, aufweitung, reserve_px)))
        else:
            polygone, schriften = _werkzeug_grundriss(einsatz, eintraege, p)
            winkel = list(WINKEL)
            schraeg = math.fmod(p.drehung_grad, 90.0)
            if abs(schraeg) > 1e-6 and abs(abs(schraeg) - 90.0) > 1e-6:
                winkel += [(p.drehung_grad + w) % 360.0 for w in WINKEL]
            erlaubt = [w for w in winkel if _lesbar(w, schriften)] or winkel
            for w in erlaubt:
                teil.lagen.append(_Lage(w, *_maske([_drehen(q, w) for q in polygone], aufweitung, reserve_px)))
        teile.append(teil)
    for k in sorted(verbund):
        werkzeuge, frei = verbund[k]["werkzeuge"], list(verbund[k]["frei"])
        polygone = []
        for p in werkzeuge:
            polygone += _werkzeug_im_bin(einsatz, nach_id[p.id])
            frei += anhang.get(p.id, [])
        polygone += [objekte[i][1] for i in frei]
        if not polygone:
            continue
        bezug = (werkzeuge[0].x_mm, werkzeuge[0].y_mm) if werkzeuge else tuple(
            float(v) for v in np.vstack(polygone).min(axis=0))
        teil = _Teil("Gruppe", werkzeuge[0] if werkzeuge else None, [objekte[i][0] for i in frei], bezug,
                     weitere=werkzeuge[1:])
        teil.lagen.append(_Lage(None, *_maske([q - bezug for q in polygone], aufweitung, reserve_px)))
        teile.append(teil)
    for gruppe in eigene:
        polygone = [objekte[i][1] for i in gruppe]
        alle = np.vstack(polygone)
        bezug = tuple(float(v) for v in alle.min(axis=0))
        teil = _Teil("freie Objekte", None, [objekte[i][0] for i in gruppe], bezug)
        teil.lagen.append(_Lage(None, *_maske([q - bezug for q in polygone], aufweitung, reserve_px)))
        teile.append(teil)
    for teil in teile:
        teil.flaeche = max(int(l.maske.sum()) for l in teil.lagen)
    return teile


# Packen

@dataclass
class _Flaeche:
    """Freie Fläche des Bins auf dem Raster: 1 = belegt (außerhalb des um den halben Steg eingezogenen Umrisses)."""

    belegt: np.ndarray
    x0: float
    y0: float


def _flaeche(n: int, m: int, einsatz: em.Einsatz) -> _Flaeche:
    b, t = n * gm.RASTER_MM - gm.SPIEL_MM, m * gm.RASTER_MM - gm.SPIEL_MM
    x0, y0, x1, y1 = gm.koerper_rahmen(b, t, einsatz.ueberstand_tupel)
    spalten = int(math.floor((x1 - x0) / RASTER_MM))
    zeilen = int(math.floor((y1 - y0) / RASTER_MM))
    xs = x0 + (np.arange(spalten) + 0.5) * RASTER_MM
    ys = y0 + (np.arange(zeilen) + 0.5) * RASTER_MM
    gx, gy = np.meshgrid(xs, ys)
    # Abstand zur Außenkante (abgerundetes Rechteck) wie `einsatzmodell.wandabstand`, je Pixelmitte
    r = gm.ECKRADIUS_MM
    halb = np.array([(x1 - x0) / 2 - r, (y1 - y0) / 2 - r])
    qx = np.abs(gx - (x0 + x1) / 2) - halb[0]
    qy = np.abs(gy - (y0 + y1) / 2) - halb[1]
    aussen = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    grenze = einsatz.steg_mm / 2 + RASTER_MM * math.sqrt(0.5)    # ganzes Pixel innerhalb
    belegt = (-aussen < grenze).astype(np.uint8)
    return _Flaeche(belegt, float(x0), float(y0))


RICHTUNGEN = ("unten", "links", "oben", "rechts")


def _packen(flaeche: _Flaeche, teile: list[_Teil], reihenfolge: list[int], richtung: str
            ) -> list[tuple[_Lage, float, float]] | None:
    """Teile nacheinander an die erste freie Stelle in `richtung` legen: „unten“ ist bottom-left (kleinstes y, dann
    kleinstes x), „links“ left-bottom, „oben“ und „rechts“ von der anderen Seite (hilft bei Überstand vorne)."""
    belegt = flaeche.belegt.copy()
    hoehe, breite = belegt.shape
    wahl: list[tuple[_Lage, float, float] | None] = [None] * len(teile)
    for i in reihenfolge:
        bestes = None
        for lage in teile[i].lagen:
            h, b = lage.maske.shape
            if h > hoehe or b > breite:
                continue
            treffer = cv2.matchTemplate(belegt.astype(np.float32), lage.maske.astype(np.float32), cv2.TM_CCORR)
            frei = np.argwhere(treffer < 0.5)
            if not len(frei):
                continue
            # Zeilen und Spalten der Lage in Bin-Koordinaten (Ecke der Maske), damit Lagen verschiedener Größe
            # vergleichbar sind
            zy = flaeche.y0 + frei[:, 0] * RASTER_MM + (h * RASTER_MM if richtung == "oben" else 0.0)
            sx = flaeche.x0 + frei[:, 1] * RASTER_MM + (b * RASTER_MM if richtung == "rechts" else 0.0)
            haupt, neben = {"unten": (zy, sx), "links": (sx, zy), "oben": (-zy, sx), "rechts": (-sx, zy)}[richtung]
            k = np.lexsort((neben, haupt))[0]
            schluessel = (float(haupt[k]), float(neben[k]))
            if bestes is None or schluessel < bestes[0]:
                bestes = (schluessel, lage, int(frei[k, 0]), int(frei[k, 1]))
        if bestes is None:
            return None
        _, lage, zi, sj = bestes
        h, b = lage.maske.shape
        belegt[zi:zi + h, sj:sj + b] |= lage.maske
        wahl[i] = (lage, flaeche.x0 + sj * RASTER_MM - lage.x0, flaeche.y0 + zi * RASTER_MM - lage.y0)
    return wahl


def _reihenfolgen(teile: list[_Teil]) -> list[list[int]]:
    alle = range(len(teile))

    def ausdehnung(i: int) -> float:
        return max(max(l.maske.shape) for l in teile[i].lagen)

    def hoehe(i: int) -> float:
        return min(l.maske.shape[0] for l in teile[i].lagen)

    folgen = [sorted(alle, key=lambda i: -teile[i].flaeche), sorted(alle, key=lambda i: -ausdehnung(i)),
              sorted(alle, key=lambda i: (-hoehe(i), -teile[i].flaeche))]
    eindeutig = []
    for f in folgen:
        if f not in eindeutig:
            eindeutig.append(f)
    return eindeutig


def _rahmenflaeche(wahl: list[tuple[_Lage, float, float]]) -> float:
    x0 = min(t[1] + t[0].x0 for t in wahl)
    y0 = min(t[2] + t[0].y0 for t in wahl)
    x1 = max(t[1] + t[0].x0 + t[0].maske.shape[1] * RASTER_MM for t in wahl)
    y1 = max(t[2] + t[0].y0 + t[0].maske.shape[0] * RASTER_MM for t in wahl)
    return (x1 - x0) * (y1 - y0)


def _groessen(einsatz: em.Einsatz, druckbett: em.Druckbett) -> list[tuple[int, int]]:
    if not einsatz.groesse_automatisch:
        return [(einsatz.breite, einsatz.tiefe)]
    groessen = []
    for n in range(1, GROESSE_MAX + 1):
        for m in range(1, GROESSE_MAX + 1):
            b, t = n * gm.RASTER_MM - gm.SPIEL_MM, m * gm.RASTER_MM - gm.SPIEL_MM
            x0, y0, x1, y1 = gm.koerper_rahmen(b, t, einsatz.ueberstand_tupel)
            if druckbett.passt(x1 - x0, y1 - y0):
                groessen.append((n, m))
    return sorted(groessen, key=lambda g: (g[0] * g[1], abs(g[0] - g[1]), -g[0]))


# Anwenden und prüfen

def _anwenden(einsatz: em.Einsatz, teile: list[_Teil], wahl: list[tuple[_Lage, float, float]]) -> None:
    for teil, (lage, tx, ty) in zip(teile, wahl):
        p = teil.platzierung
        if lage.winkel is not None:
            p.x_mm, p.y_mm = round(tx, 3), round(ty, 3)
            p.drehung_grad = round(lage.winkel % 360.0, 6)
            continue
        dx, dy = tx - teil.bezug[0], ty - teil.bezug[1]
        for q in ([p] if p is not None else []) + list(teil.weitere):
            q.x_mm, q.y_mm = round(q.x_mm + dx, 3), round(q.y_mm + dy, 3)
        for o in teil.frei:
            if isinstance(o, em.Griffmulde):
                o.x1_mm, o.x2_mm = round(o.x1_mm + dx, 3), round(o.x2_mm + dx, 3)
                o.y1_mm, o.y2_mm = round(o.y1_mm + dy, 3), round(o.y2_mm + dy, 3)
            else:
                o.x_mm, o.y_mm = round(o.x_mm + dx, 3), round(o.y_mm + dy, 3)


def lagebefunde(einsatz: em.Einsatz, bibliothek) -> list[em.Befund]:
    """Befunde zu Steg, Wand und Rand: was das Anordnen nie hinterlassen darf."""
    unbegrenzt = em.Druckbett("unbegrenzt", math.inf, math.inf)
    return [b for b in em.pruefen(einsatz, bibliothek, unbegrenzt) if b.art in LAGE_ARTEN]


def _zaehlen(einsatz: em.Einsatz, bibliothek) -> dict[str, int]:
    """Befunde, die von der Lage abhängen, nach Art gezählt."""
    unbegrenzt = em.Druckbett("unbegrenzt", math.inf, math.inf)
    zahl: dict[str, int] = {}
    for b in em.pruefen(einsatz, bibliothek, unbegrenzt):
        if b.art in LAGE_ARTEN or b.art in ZUSATZ_ARTEN:
            zahl[b.art] = zahl.get(b.art, 0) + 1
    return zahl


def _zulaessig(einsatz: em.Einsatz, bibliothek, vorher: dict[str, int]) -> bool:
    """Kein Befund zu Steg, Wand oder Rand und nicht mehr Befunde zur Beschriftung als vorher (Schrift über einer
    Kante). Taschen im Überstand haben die volle Tiefe (Block 69) und brauchen keine eigene Prüfung."""
    jetzt = _zaehlen(einsatz, bibliothek)
    return (not any(jetzt.get(a, 0) for a in LAGE_ARTEN)
            and all(jetzt.get(a, 0) <= vorher.get(a, 0) for a in ZUSATZ_ARTEN))


def _kopie(einsatz: em.Einsatz) -> em.Einsatz:
    return em.Einsatz.aus_json(einsatz.nach_json())


def _mittig_fest(einsatz: em.Einsatz, bibliothek) -> None:
    """Feste Größe: die Gruppe in die Mitte der Fläche rücken (wie die Automatik, ohne die Größe zu ändern)."""
    auto = einsatz.groesse_automatisch
    breite, tiefe = einsatz.breite, einsatz.tiefe
    n, m, dx, dy = em.groesse_vorschlagen(einsatz, bibliothek)
    if (n, m) != (breite, tiefe):
        return                                   # Rahmen samt Steg füllt die Fläche schon (oder mehr): so lassen
    einsatz.groesse_automatisch = True
    em.groesse_anpassen(einsatz, bibliothek, mittig=True)
    einsatz.groesse_automatisch = auto
    einsatz.breite, einsatz.tiefe = breite, tiefe


def _uebernehmen(ziel: em.Einsatz, quelle: em.Einsatz) -> None:
    """Lagen und Größe aus der geprüften Kopie in den Einsatz schreiben; die Objekte selbst bleiben dieselben."""
    ziel.breite, ziel.tiefe = quelle.breite, quelle.tiefe
    for p, q in zip(ziel.werkzeuge, quelle.werkzeuge):
        p.x_mm, p.y_mm, p.drehung_grad = q.x_mm, q.y_mm, q.drehung_grad
    for g, h in zip(ziel.mulden, quelle.mulden):
        g.x1_mm, g.y1_mm, g.x2_mm, g.y2_mm = h.x1_mm, h.y1_mm, h.x2_mm, h.y2_mm
    for a, b in zip([*ziel.formen, *ziel.beschriftungen], [*quelle.formen, *quelle.beschriftungen]):
        a.x_mm, a.y_mm = b.x_mm, b.y_mm


def _stand(einsatz: em.Einsatz) -> tuple:
    return (einsatz.breite, einsatz.tiefe, [(p.x_mm, p.y_mm, p.drehung_grad) for p in einsatz.werkzeuge],
            [(g.x1_mm, g.y1_mm, g.x2_mm, g.y2_mm) for g in einsatz.mulden],
            [(f.x_mm, f.y_mm) for f in [*einsatz.formen, *einsatz.beschriftungen]])


def _gruppenflaeche(einsatz: em.Einsatz, bibliothek) -> float:
    liste, _ = em.taschen(einsatz, bibliothek)
    alle_formen = [f for f in em.formen_aufloesen(einsatz, liste) if not f.erhoehend and not f.wirkungslos]
    schilder = [x.umriss() for x in em.beschriftungen_aufloesen(einsatz, liste, ebenen=False)]
    x0, y0, x1, y1 = em._gruppe(liste, em.mulden_aufloesen(einsatz, liste), alle_formen, schilder)
    return float((x1 - x0) * (y1 - y0))


def _versuch(einsatz: em.Einsatz, eintraege: dict, druckbett: em.Druckbett, reserve_px: int,
             beginn: float, vorher: dict[str, int]) -> em.Einsatz | None:
    """Beste geprüfte Anordnung als Kopie des Einsatzes, None, wenn keine gefunden wurde."""
    teile = _teile(einsatz, eintraege, reserve_px)
    summe = sum(min(int(l.maske.sum()) for l in t.lagen) for t in teile)
    folgen = _reihenfolgen(teile)
    for n, m in _groessen(einsatz, druckbett):
        flaeche = _flaeche(n, m, einsatz)
        if summe > int((flaeche.belegt == 0).sum()):
            continue
        if time.monotonic() - beginn > ZEITGRENZE_S:
            return None
        loesungen = []
        for folge in folgen:
            # von oben und rechts nur mit Überstand: dort hilft es, sonst kostet es nur Zeit
            for richtung in RICHTUNGEN if einsatz.mit_ueberstand else RICHTUNGEN[:2]:
                wahl = _packen(flaeche, teile, folge, richtung)
                if wahl is not None:
                    loesungen.append((_rahmenflaeche(wahl), len(loesungen), wahl))
        for _, _, wahl in sorted(loesungen, key=lambda x: x[:2]):
            kopie = _kopie(einsatz)
            k_teile = _teile_zuordnen(kopie, teile)
            _anwenden(kopie, k_teile, wahl)
            kopie.breite, kopie.tiefe = n, m
            if kopie.groesse_automatisch:
                em.groesse_anpassen(kopie, eintraege, mittig=True)
            else:
                versuch = _kopie(kopie)
                _mittig_fest(versuch, eintraege)
                if _zulaessig(versuch, eintraege, vorher):
                    kopie = versuch
            if _zulaessig(kopie, eintraege, vorher):
                return kopie
    return None


def _teile_zuordnen(kopie: em.Einsatz, teile: list[_Teil]) -> list[_Teil]:
    """Dieselben Teile, aber mit den Objekten der Kopie (gleiche ids)."""
    werkzeuge = {p.id: p for p in kopie.werkzeuge}
    frei = {o.id: o for o in [*kopie.mulden, *kopie.formen, *kopie.beschriftungen]}
    return [_Teil(t.name, None if t.platzierung is None else werkzeuge[t.platzierung.id],
                  [frei[o.id] for o in t.frei], t.bezug, t.lagen, t.flaeche, [werkzeuge[q.id] for q in t.weitere])
            for t in teile]


def anordnen(einsatz: em.Einsatz, bibliothek, druckbett: em.Druckbett = em.H2D_EINE_DUESE) -> Ergebnis:
    """Werkzeuge und freie Objekte platzsparend anordnen (S21b). Ändert den Einsatz nur, wenn es eine geprüfte
    Anordnung gibt, die kleiner oder kompakter ist als die bisherige; der Text sagt, was geschah."""
    eintraege = getattr(bibliothek, "eintraege", bibliothek)
    vorher = (einsatz.breite, einsatz.tiefe)
    if not einsatz.werkzeuge and not einsatz.mulden and not einsatz.formen and not einsatz.beschriftungen:
        return Ergebnis(False, tx("befunde.anordnen.nichts_anzuordnen_einsatz_leer"), vorher, vorher)
    fehlt = [p.kennung for p in einsatz.werkzeuge if p.kennung not in eintraege]
    if fehlt:
        return Ergebnis(False, tx("befunde.anordnen.anordnen_geht_nicht_werkzeug"), vorher, vorher)
    beginn = time.monotonic()
    bisher = _zaehlen(einsatz, eintraege)
    neu = None
    for reserve in (1, 2, 3):                    # mehr Reserve, falls die Prüfung doch einen Befund findet
        neu = _versuch(einsatz, eintraege, druckbett, reserve, beginn, bisher)
        if neu is not None or time.monotonic() - beginn > ZEITGRENZE_S:
            break
    if neu is None:
        if not any(bisher.get(a, 0) for a in LAGE_ARTEN) and (einsatz.werkzeuge or einsatz.formen):
            text = tx("befunde.anordnen.keine_bessere_anordnung_gefunden")
        elif time.monotonic() - beginn > ZEITGRENZE_S:
            text = tx("befunde.anordnen.keine_anordnung_verfuegbaren_zeit")
        elif einsatz.groesse_automatisch:
            text = tx("befunde.anordnen.keine_anordnung_gefunden_druckbett")
        else:
            text = (tx("befunde.anordnen.werkzeuge_passen_steg_nicht", breite=vorher[0], tiefe=vorher[1]))
        return Ergebnis(False, text, vorher, vorher)
    nachher = (neu.breite, neu.tiefe)
    bisher_gut = not any(bisher.get(a, 0) for a in LAGE_ARTEN)
    if bisher_gut:
        kleiner = nachher[0] * nachher[1] < vorher[0] * vorher[1]
        gleich = nachher[0] * nachher[1] == vorher[0] * vorher[1]
        if not kleiner and not (gleich and _gruppenflaeche(neu, eintraege) < _gruppenflaeche(einsatz, eintraege)
                                - 1.0):
            return Ergebnis(False, tx("befunde.anordnen.anordnung_schon_klein_vorschlag", breite=vorher[0],
                                         tiefe=vorher[1]), vorher, vorher)
    alt = _stand(einsatz)
    _uebernehmen(einsatz, neu)
    if _stand(einsatz) == alt:
        return Ergebnis(False, tx("befunde.anordnen.anordnung_schon_klein_ohne_masse"), vorher, vorher)
    if nachher != vorher:
        text = tx("befunde.anordnen.angeordnet_x_x_einheiten", breite_vorher=vorher[0], tiefe_vorher=vorher[1],
                  breite=nachher[0], tiefe=nachher[1])
    else:
        text = tx("befunde.anordnen.angeordnet_x_einheiten", breite=nachher[0], tiefe=nachher[1])
    return Ergebnis(True, tx("befunde.anordnen.zuruecknehmen", text=text), vorher, nachher)
