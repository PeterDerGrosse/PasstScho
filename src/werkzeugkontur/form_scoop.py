# SPDX-License-Identifier: GPL-3.0-or-later
"""Scoop an Rechteck-Formen (Block 140). Ohne Qt und ohne build123d.

Wie der Scoop im Fach (Block 136, `faecher`): eine Viertelkreis-Rampe von einer Seite des Rechtecks zu seinem Boden,
Radius gleich Höhe. Er gehört zur Form (`Form.scoop`, ein `faecher.Scoop` mit Wand und gewünschtem Radius) und gilt
für jedes vertiefte Rechteck: im Taschen-Bin frei oder an einer Tasche, im Bin mit Fächern im Fach. Die Wand bezieht
sich auf die Seite des Rechtecks (vorne ist die ohne Drehung vordere Seite) und dreht mit; an einer gespiegelten
Tasche tauschen links und rechts wie das Rechteck selbst.

Wirksam ist der Radius höchstens so groß wie die Tiefe der Form (frei ab Oberkante, an einer Tasche die Stufe unter
dem Taschenboden, im Fach unter dem Fachboden) und die halbe lichte Weite quer zur Wand; darüber begrenzt mit gelbem
Hinweis, unter `faecher.SCOOP_MIN_MM` entfällt er. An erhöhenden
Rechtecken bleibt der Scoop gespeichert, wird aber nicht gebaut (Hinweis); zurück auf vertieft ist er wieder da.

Gebaut wird er in beiden Kernen gleich: Der Schnittkörper der Form verliert den Füllkörper (Quader über der Rampe
minus Zylinder), so gewinnen überlappende Taschen und Mulden; andere Formen, Texte, Codes, Labels und Zapfen auf
der Rampe sind rot und werden nicht gebaut. Mit einer Fase an der eigenen Öffnung (nur Taschen-Bin) endet der
Füllkörper `FASE_ABSTAND_MM` plus Fase unter der Oberkante: Dort bleibt die Wand senkrecht, und die Fase läuft
ringsum, auch an der Scoop-Seite. Fehlt der Rampe dadurch mehr als `FASE_HINWEIS_MM`, sagt es ein gelber Hinweis;
bleiben weniger als `faecher.SCOOP_MIN_MM`, entfällt sie. Farbschicht und Farbregel nehmen den Grundriss der Rampe
heraus, geschnitten mit dem Umriss des Rechtecks (Eckenradius).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import faecher as fc
from . import schubladenplan as sp
from . import sprache
from .sprache import tx

# Abstand des Füllkörpers unter der Fase: der Keil der Fase ragt `kantenfase.FASE_UEBERSTAND_MM` (0,1 mm) unter die
# Fase, die Wandprüfung verlangt 0,05 mm mehr; 0,2 mm lässt dazu Luft
FASE_ABSTAND_MM = 0.2
FASE_HINWEIS_MM = 1.0            # fehlt der Rampe wegen der Fase mehr, nennt es ein gelber Hinweis

GRUND_TIEFE = "tiefe"            # Radius größer als die Tiefe der Form
GRUND_WEITE = "weite"            # Radius größer als die halbe Weite quer zur Wand
GRUND_STUFE = "stufe"            # an einer Tasche: Radius größer als die Stufe unter dem Taschenboden
GRUND_FASE = "fase"              # die Fase der Öffnung lässt der Rampe zu wenig Höhe


def wand_im_bin(wand: str, gespiegelt: bool) -> str:
    """Seite des Rechtecks, wie sie im Bin erscheint: an einer gespiegelten Tasche tauschen links und rechts (und
    zurück, die Abbildung ist ihre eigene Umkehrung)."""
    if gespiegelt and wand in ("links", "rechts"):
        return "rechts" if wand == "links" else "links"
    return wand


def sperrgrund(f) -> str | None:
    """Warum die Form (`einsatzmodell.Form` oder `FormImBin`) keinen Scoop bekommt: "art" (kein Rechteck),
    "erhoehend"; None: möglich."""
    from . import einsatzmodell as em
    form = getattr(f, "form", f)
    if form.art != em.FORM_RECHTECK:
        return "art"
    if form.erhoehend:
        return "erhoehend"
    return None


@dataclass(frozen=True)
class FormScoopLage:
    """Aufgelöster Scoop einer Rechteck-Form. Lokale Koordinaten: Mitte des Rechtecks im Ursprung, x entlang
    `breite_mm`, ohne Drehung. `radius_mm` wirksam (0, wenn er entfällt), `gewuenscht_mm` eingestellt, `grund`
    (`GRUND_TIEFE`, `GRUND_WEITE`) oder None; `hoehe_mm`: Höhe des Füllkörpers über dem Boden der Form (mit Fase
    niedriger als der Radius); `boden_tiefe_mm`: Boden der Form ab Oberkante. `flaeche_lokal`: Rampe von oben (beim
    entfallenen der Platz bis zur Grenze), `koerper_lokal`: Grundriss des Füllkörpers, an der Wand und den beiden
    Seiten `faecher.SCOOP_UEBER_MM` über das Rechteck hinaus (der Schnitt der Form begrenzt ihn)."""
    form_id: str
    wand: str                            # Seite im Bin-Rahmen des Rechtecks (nach dem Spiegeln)
    radius_mm: float
    gewuenscht_mm: float
    grund: str | None
    mitte: tuple[float, float]
    drehung_grad: float
    breite_mm: float
    laenge_mm: float
    eckenradius_mm: float
    boden_tiefe_mm: float
    hoehe_mm: float
    flaeche_lokal: sp.Rechteck
    koerper_lokal: sp.Rechteck

    @property
    def wirksam(self) -> bool:
        return self.radius_mm >= fc.SCOOP_MIN_MM - 1e-9

    @property
    def wandflaeche_lokal(self) -> float:
        """Lage der Wand auf der lokalen Achse quer zu ihr (y bei vorne/hinten, x bei links/rechts)."""
        hb, hl = self.breite_mm / 2, self.laenge_mm / 2
        return {"vorne": -hl, "hinten": hl, "links": -hb, "rechts": hb}[self.wand]

    def nach_bin(self, punkte) -> np.ndarray:
        """Lokale Punkte (n × 2) in Koordinaten des Bins."""
        p = np.asarray(punkte, dtype=float).reshape(-1, 2)
        r = math.radians(self.drehung_grad)
        c, s = math.cos(r), math.sin(r)
        return np.column_stack([self.mitte[0] + c * p[:, 0] - s * p[:, 1], self.mitte[1] + s * p[:, 0] + c * p[:, 1]])

    def nach_lokal(self, punkte) -> np.ndarray:
        """Punkte des Bins (n × 2) in lokale Koordinaten (Umkehrung von `nach_bin`)."""
        p = np.asarray(punkte, dtype=float).reshape(-1, 2) - np.asarray(self.mitte, dtype=float)
        r = math.radians(self.drehung_grad)
        c, s = math.cos(r), math.sin(r)
        return np.column_stack([c * p[:, 0] + s * p[:, 1], -s * p[:, 0] + c * p[:, 1]])

    @property
    def flaeche(self) -> np.ndarray:
        """Rampe von oben als Polygon im Bin (4 × 2, gegen den Uhrzeigersinn)."""
        return self.nach_bin(_ecken(self.flaeche_lokal))

    @property
    def koerper(self) -> np.ndarray:
        """Grundriss des Füllkörpers als Polygon im Bin (4 × 2, gegen den Uhrzeigersinn)."""
        return self.nach_bin(_ecken(self.koerper_lokal))

    @property
    def grundriss(self) -> np.ndarray:
        """Grundriss des Füllkörpers geschnitten mit dem Umriss des Rechtecks (Eckenradius, 0,05 mm weiter), als
        Polygon im Bin: dort liegt keine Farbschicht."""
        from . import einsatzmodell as em
        umriss = em.form_umriss(em.FORM_RECHTECK, (0.0, 0.0), 0.0, self.breite_mm, self.laenge_mm,
                                self.eckenradius_mm, 0.05)
        return self.nach_bin(_im_rechteck(umriss, self.koerper_lokal))

    def anteil(self, umriss) -> float:
        """Gemeinsame Fläche eines Umrisses (Polygon im Bin) mit der Rampe; nur Berühren ergibt 0."""
        from . import faecher_elemente as fe
        r = self.flaeche_lokal
        return fe.flaeche_im_rechteck(self.nach_lokal(umriss), r.x0, r.y0, r.x1, r.y1)


def _im_rechteck(punkte: np.ndarray, r: sp.Rechteck) -> np.ndarray:
    """Polygon (gegen den Uhrzeigersinn) am achsparallelen Rechteck geschnitten (Sutherland-Hodgman)."""
    pkt = [tuple(map(float, q)) for q in np.asarray(punkte, dtype=float)]
    for achse, grenze, groesser in ((0, r.x0, True), (0, r.x1, False), (1, r.y0, True), (1, r.y1, False)):
        if not pkt:
            break

        def drin(q):
            return q[achse] >= grenze if groesser else q[achse] <= grenze

        def schnitt(a, b):
            t = (grenze - a[achse]) / (b[achse] - a[achse])
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        neu = []
        for k, b in enumerate(pkt):
            a = pkt[k - 1]
            if drin(b):
                if not drin(a):
                    neu.append(schnitt(a, b))
                neu.append(b)
            elif drin(a):
                neu.append(schnitt(a, b))
        pkt = neu
    return np.array(pkt, dtype=float).reshape(-1, 2)


def _ecken(r: sp.Rechteck) -> np.ndarray:
    return np.array([(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)], dtype=float)


def gebaut(f) -> bool:
    """Wird die Form (`FormImBin`) als Vertiefung gebaut?"""
    if f.im_fach:
        return f.gebaut and not f.erhoehend
    return not f.wirkungslos and f.fach_grund is None and not f.erhoehend and f.tiefe_mm >= 0.01


def lage(f, fase_mm: float = 0.0) -> FormScoopLage | None:
    """Scoop einer aufgelösten Form (`einsatzmodell.FormImBin`) oder None: ohne Scoop, kein vertieftes Rechteck oder
    nicht gebaut. Auch ein entfallener Scoop kommt zurück (`wirksam` False). `fase_mm`: Fase der eigenen Öffnung
    (`fase_fuer`, Taschen-Bin), sie senkt den Füllkörper."""
    s = f.form.scoop
    if s is None or sperrgrund(f) is not None or not gebaut(f):
        return None
    b, l = f.breite_mm, f.laenge_mm
    wand = wand_im_bin(s.wand, getattr(f, "gespiegelt", False))
    tiefe, grund_ = grenz_tiefe(f)
    weite = l if wand in ("vorne", "hinten") else b
    grenze = tiefe
    if weite / 2 < grenze:
        grenze, grund_ = weite / 2, GRUND_WEITE
    radius, grund = s.radius_mm, None
    if radius > grenze + 1e-9:
        radius, grund = max(grenze, 0.0), grund_
    tief = max(radius, 0.0)
    if radius < fc.SCOOP_MIN_MM - 1e-9:
        radius = 0.0
    hoehe = radius
    if fase_mm > 0 and not f.im_fach and radius > 0:
        hoehe = min(radius, f.tiefe_mm - fase_mm - FASE_ABSTAND_MM)
        if hoehe < fc.SCOOP_MIN_MM - 1e-9:
            radius, hoehe, grund = 0.0, 0.0, GRUND_FASE           # zu wenig Höhe unter der Fase: entfällt
        elif hoehe < radius - FASE_HINWEIS_MM and grund is None:
            grund = GRUND_FASE                                   # Rampe endet deutlich unter dem Radius: Hinweis
    u = fc.SCOOP_UEBER_MM
    hb, hl = b / 2, l / 2
    if wand == "vorne":
        flaeche, koerper = sp.Rechteck(-hb, -hl, hb, -hl + tief), sp.Rechteck(-hb - u, -hl - u, hb + u, -hl + tief)
    elif wand == "hinten":
        flaeche, koerper = sp.Rechteck(-hb, hl - tief, hb, hl), sp.Rechteck(-hb - u, hl - tief, hb + u, hl + u)
    elif wand == "links":
        flaeche, koerper = sp.Rechteck(-hb, -hl, -hb + tief, hl), sp.Rechteck(-hb - u, -hl - u, -hb + tief, hl + u)
    else:
        flaeche, koerper = sp.Rechteck(hb - tief, -hl, hb, hl), sp.Rechteck(hb - tief, -hl - u, hb + u, hl + u)
    return FormScoopLage(f.id, wand, radius, s.radius_mm, grund, (float(f.mitte[0]), float(f.mitte[1])),
                         float(f.drehung_grad), b, l, float(f.eckenradius_mm), float(f.tiefe_mm), max(hoehe, 0.0),
                         flaeche, koerper)


def grenz_tiefe(f) -> tuple[float, str]:
    """Tiefe, die den Radius begrenzt, und ihr Grund: im Fach unter dem Fachboden, an einer Tasche die Stufe unter
    dem Taschenboden, frei ab Oberkante."""
    if f.im_fach:
        return f.stufe_fach_mm, GRUND_TIEFE
    if not f.frei:
        return f.tiefe_mm - f.basis_mm, GRUND_STUFE
    return f.tiefe_mm, GRUND_TIEFE


def fase_fuer(einsatz, f) -> float:
    """Fase, die den Füllkörper senkt: die der eigenen Öffnung (Wert der Form, sonst Standard des Einsatzes; an einer
    Tasche höchstens die größere von Form und Tasche, sie bilden eine Öffnung); im Bin mit Fächern keine."""
    if einsatz.faecher is not None:
        return 0.0
    werte = [f.form.fase_mm if f.form.fase_mm is not None else einsatz.fase_mm]
    if not f.frei:
        p = next((p for p in einsatz.werkzeuge if p.id == f.platzierung_id), None)
        if p is not None:
            werte.append(p.fase_mm if p.fase_mm is not None else einsatz.fase_mm)
    return max(max(werte), 0.0)


def lagen(einsatz, formen) -> list[FormScoopLage]:
    """Scoops aller Formen (`FormImBin`), auch entfallene."""
    ergebnis = []
    for f in formen:
        if f.form.scoop is None:
            continue
        x = lage(f, fase_fuer(einsatz, f))
        if x is not None:
            ergebnis.append(x)
    return ergebnis


def rampen(einsatz, formen) -> list[FormScoopLage]:
    """Die Scoops, die gebaut werden."""
    return [x for x in lagen(einsatz, formen) if x.wirksam]


def nach_form(einsatz, formen) -> dict[str, FormScoopLage]:
    """Gebaute Scoops je Form-Kennung."""
    return {x.form_id: x for x in rampen(einsatz, formen)}


def auf_fremder_rampe(umriss, rampen_liste, eigene_id: str | None = None) -> bool:
    """Teilt der Umriss Fläche mit der Rampe einer anderen Form? Nur Berühren zählt nicht."""
    from . import faecher_elemente as fe
    return any(r.form_id != eigene_id and r.anteil(umriss) > fe.SCOOP_FLAECHE_MIN_MM2 for r in rampen_liste)


def text(f, x: FormScoopLage) -> str | None:
    """Gelber Hinweis zu einem begrenzten oder entfallenen Scoop der Form `f` (`FormImBin`), sonst None."""
    from . import einsatzmodell as em
    if x.grund is None and x.radius_mm >= fc.SCOOP_MIN_MM - 1e-9:
        return None
    wer = em.form_name(f)
    wand = tx(f"befunde.seite.{x.wand}")
    grund = tx(f"befunde.scoop.grund_form_{x.grund or GRUND_WEITE}")
    if x.grund == GRUND_FASE and x.radius_mm >= fc.SCOOP_MIN_MM - 1e-9:
        return tx("befunde.scoop.form_fase", wand=wand, wer=wer, hoehe=sprache.zahl(x.hoehe_mm, 1, kuerzen=True))
    if x.radius_mm < fc.SCOOP_MIN_MM - 1e-9:
        return tx("befunde.scoop.form_entfaellt", wand=wand, wer=wer, grund=grund,
                  minimum=sprache.zahl(fc.SCOOP_MIN_MM, 1, kuerzen=True))
    return tx("befunde.scoop.form_begrenzt", wand=wand, wer=wer, grund=grund,
              gewuenscht=sprache.zahl(x.gewuenscht_mm, 1, kuerzen=True), radius=sprache.zahl(x.radius_mm, 1,
                                                                                               kuerzen=True))
