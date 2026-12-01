# SPDX-License-Identifier: GPL-3.0-or-later
"""Fase an der Oberkante jeder Öffnung (Lastenheft der Suite S24, Abnahme B16), Block 68.

Gefast wird der fertige Körper: Taschen, Formen, Zonen und Griffmulden sind schon geschnitten. Die Kanten der
ebenen Oberkante bilden geschlossene Schleifen; jede Schleife, die eine Öffnung begrenzt (auch Inseln darin), wird
in einem Zug gefast. Die Fläche der Fase ist überall 45° geneigt und folgt dem Abstand zur Öffnung: ein Punkt im
Material im Abstand d von der Öffnung wird bis auf die Höhe Oberkante − Fase + d abgetragen.

Gebaut wird der Schnittkörper aus einfachen Stücken, die zusammen genau diese Fläche ergeben:

- je gerader Kante ein Keil (Dreieck im Querschnitt, entlang der Kante extrudiert),
- je Bogen derselbe Keil um den Mittelpunkt gedreht,
- an Ecken, an denen die Öffnung nach außen springt, ein Kegelausschnitt zwischen den beiden Keilen.

Der Keil ragt unten FASE_UEBERSTAND_MM in die Öffnung hinein: so schneidet die Fase die Taschenwand, statt auf ihr
zu enden (gleiche Flächen von Fase und Wand ergaben ungültige Körper). Wo die Öffnung spitz nach außen springt,
wird dieser Überstand auf der Winkelhalbierenden gekürzt, damit er nicht hinter der Nachbarwand ins Material
reicht. Alle Stücke werden in einer booleschen Operation vereinigt und dann vom Körper abgezogen.

Die frühere Fase (Block 37 bis 67) war ein Loft zwischen zwei getrennt abgetasteten Offset-Polygonen je Tasche. In
engen Kurven verband er falsche Punkte, die Flächen verdrehten sich, und Griffmulden schnitten die Fase danach an.
Die Kantenfase von OpenCascade (BRepFilletAPI_MakeChamfer) und der Evolved-Körper (BRepOffsetAPI_MakeEvolved)
scheiterten an der Abisolierzange schon bei 0,5 mm; deshalb dieser Weg.

Fasen lassen sich nur an senkrechten Wänden: an flachen Griffmulden (Schale ohne senkrechte Wand) träfe eine 45°-Fläche
den Muldenboden nicht, diese Kanten bleiben scharf. Ist eine Wand senkrecht, aber flacher als die Fase, wird die
Fase der ganzen Öffnung auf diese Tiefe begrenzt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import build123d as bd
import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid, BRepBuilderAPI_Sewing
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepTools import BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Pnt
from OCP.ShapeFix import ShapeFix_Solid
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_ON, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as _KantenKarte

from . import sprache
from .sprache import tx
from .zeitnahme import phase

FASE_UEBERSTAND_MM = 0.1     # so weit reicht der Keil unten in die Öffnung hinein
UEBER_OBERKANTE_MM = 0.01    # Schnittkörper ragen so weit über die Oberkante
SPITZ_GRAD = 100.0           # Innenwinkel der Öffnung, ab dem der Überstand an der Ecke gekürzt wird
SEHNE_MM = 0.05              # Abweichung beim Zerlegen von Kanten, die weder Strecke noch Bogen sind
WAND_MIN_MM = 1.0            # senkrechte Wand kürzer als das: Kante bleibt ohne Fase
_PROBE_MM = 0.3              # Probepunkte neben der Kante, um die Öffnung zu erkennen


@dataclass
class Stueck:
    """Ein Stück einer Schleife in Laufrichtung; das Material liegt links. Bögen mit Mittelpunkt und Drehwinkel
    (Grad, gegen den Uhrzeigersinn positiv)."""

    a: np.ndarray
    b: np.ndarray
    mitte: np.ndarray | None = None
    winkel: float = 0.0
    kante: object = None                 # TopoDS_Edge im Körper (für die Wand darunter)

    @property
    def bogen(self) -> bool:
        return self.mitte is not None

    def tangente(self, ende: bool) -> np.ndarray:
        if not self.bogen:
            d = self.b - self.a
            return d / np.linalg.norm(d)
        p = self.b if ende else self.a
        r = p - self.mitte
        t = np.array([-r[1], r[0]]) * (1 if self.winkel > 0 else -1)
        return t / np.linalg.norm(t)

    def punkt(self, s: float) -> np.ndarray:
        if not self.bogen:
            return self.a + (self.b - self.a) * s
        r = self.a - self.mitte
        w = math.radians(self.winkel) * s
        c, si = math.cos(w), math.sin(w)
        return self.mitte + np.array([c * r[0] - si * r[1], si * r[0] + c * r[1]])

    def neben(self, abstand: float) -> np.ndarray:
        """Punkt neben der Mitte: positiver Abstand links (Material), negativer rechts (Öffnung)."""
        p = self.punkt(0.5)
        if self.bogen:
            r = p - self.mitte
            t = np.array([-r[1], r[0]]) * (1 if self.winkel > 0 else -1)
            t = t / np.linalg.norm(t)
        else:
            t = self.tangente(False)
        return p + np.array([-t[1], t[0]]) * abstand

    @property
    def laenge(self) -> float:
        if not self.bogen:
            return float(np.linalg.norm(self.b - self.a))
        return abs(math.radians(self.winkel)) * float(np.linalg.norm(self.a - self.mitte))


@dataclass
class Schleife:
    """Geschlossene Kantenfolge der Oberkante; Material links, Öffnung rechts."""

    stuecke: list[Stueck]
    oeffnung: int | None = None          # Index der Öffnung im Modell, None: Außenrand, Sockel oder unbekannt

    def proben(self, seite: float, abstand: float = _PROBE_MM, je_mm: float = 2.0) -> np.ndarray:
        """Punkte neben der Schleife: `seite` +1 im Material, −1 in der Öffnung."""
        ergebnis = []
        for s in self.stuecke:
            n = max(int(s.laenge / je_mm), 1)
            for k in range(n):
                t = (k + 0.5) / n
                p = s.punkt(t)
                if s.bogen:
                    r = p - s.mitte
                    tan = np.array([-r[1], r[0]]) * (1 if s.winkel > 0 else -1)
                    tan /= np.linalg.norm(tan)
                else:
                    tan = s.tangente(False)
                links = np.array([-tan[1], tan[0]])
                ergebnis.append(p + links * abstand * seite)
        return np.array(ergebnis)


def _v(p, z: float) -> bd.Vector:
    return bd.Vector(float(p[0]), float(p[1]), float(z))


def oberkante_flaechen(teil: bd.Shape, oben: float) -> list[bd.Face]:
    """Ebene, nach oben zeigende Flächen auf Höhe der Oberkante."""
    return [f for f in teil.faces() if f.geom_type == bd.GeomType.PLANE and abs(f.center().Z - oben) < 1e-4
            and f.normal_at().Z > 0.99]


def _kanten_geordnet(draht: bd.Wire) -> list[tuple[bd.Edge, bool]]:
    """Kanten des Drahts in Laufrichtung, mit der Angabe, ob die Kante gegen ihre Kurve läuft."""
    ergebnis = []
    erkunder = BRepTools_WireExplorer(draht.wrapped)
    while erkunder.More():
        kante = erkunder.Current()
        ergebnis.append((bd.Edge(kante), erkunder.Orientation() == TopAbs_REVERSED))
        erkunder.Next()
    return ergebnis


def _stuecke(kante: bd.Edge, rueckwaerts: bool) -> list[Stueck]:
    a, b = kante.position_at(0), kante.position_at(1)
    if rueckwaerts:
        a, b = b, a
    pa, pb = np.array([a.X, a.Y]), np.array([b.X, b.Y])
    if kante.geom_type == bd.GeomType.LINE:
        return [Stueck(pa, pb, kante=kante.wrapped)] if np.linalg.norm(pb - pa) > 1e-7 else []
    if kante.geom_type == bd.GeomType.CIRCLE:
        c = kante.arc_center
        mitte = np.array([c.X, c.Y])
        t = kante.tangent_at(1 if rueckwaerts else 0) * (-1 if rueckwaerts else 1)
        ra = pa - mitte
        gegen_uhr = ra[0] * t.Y - ra[1] * t.X > 0
        w0, w1 = math.atan2(ra[1], ra[0]), math.atan2(pb[1] - mitte[1], pb[0] - mitte[0])
        winkel = ((w1 - w0) if gegen_uhr else (w0 - w1)) % (2 * math.pi)
        if winkel < 1e-9:
            winkel = 2 * math.pi
        return [Stueck(pa, pb, mitte, math.degrees(winkel if gegen_uhr else -winkel), kante.wrapped)]
    # andere Kurven: in Strecken zerlegen
    n = max(int(math.ceil(kante.length / 0.5)), 2)
    while n < 2000:
        t = np.linspace(0, 1, n + 1)
        p = np.array([[q.X, q.Y] for q in (kante.position_at(x) for x in t)])
        mitten = np.array([[q.X, q.Y] for q in (kante.position_at(x) for x in (t[:-1] + t[1:]) / 2)])
        if np.max(np.linalg.norm(mitten - (p[:-1] + p[1:]) / 2, axis=1)) <= SEHNE_MM:
            break
        n *= 2
    if rueckwaerts:
        p = p[::-1]
    return [Stueck(p[i], p[i + 1], kante=kante.wrapped) for i in range(len(p) - 1)
            if np.linalg.norm(p[i + 1] - p[i]) > 1e-7]


def _verketten(kanten: list[list[Stueck]]) -> list[Stueck]:
    """Stücke der Kanten in Laufrichtung aneinanderhängen: jede Kante so herum, dass sie dort beginnt, wo die
    vorige endet (die Richtung der Kurve im Draht ist nicht verlässlich)."""
    kanten = [k for k in kanten if k]
    if not kanten:
        return []
    if len(kanten) > 1:
        a, b = kanten[0], kanten[1]
        ende = min(np.linalg.norm(a[-1].b - b[0].a), np.linalg.norm(a[-1].b - b[-1].b))
        anfang = min(np.linalg.norm(a[0].a - b[0].a), np.linalg.norm(a[0].a - b[-1].b))
        if anfang < ende:
            kanten[0] = _umkehren(a)
    ergebnis = list(kanten[0])
    for k in kanten[1:]:
        if np.linalg.norm(k[-1].b - ergebnis[-1].b) < np.linalg.norm(k[0].a - ergebnis[-1].b):
            k = _umkehren(k)
        ergebnis += k
    return ergebnis


def _umkehren(stuecke: list[Stueck]) -> list[Stueck]:
    return [Stueck(s.b, s.a, s.mitte, -s.winkel, s.kante) for s in reversed(stuecke)]


def _flaecheninhalt(stuecke: list[Stueck]) -> float:
    p = np.array([q for s in stuecke for q in ([s.punkt(t) for t in np.linspace(0, 1, 9)[:-1]] if s.bogen
                                               else [s.a])])
    x, y = p[:, 0], p[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)) / 2


def schleifen(teil: bd.Shape, oben: float) -> list[Schleife]:
    """Alle Kantenschleifen der Oberkante, so ausgerichtet, dass das Material links liegt. Außendraht einer Fläche:
    Material innen (gegen den Uhrzeigersinn), Löcher: Material außen (im Uhrzeigersinn)."""
    ergebnis = []
    for f in oberkante_flaechen(teil, oben):
        aussen = f.outer_wire()
        for draht in f.wires():
            stuecke = _verketten([_stuecke(kante, False) for kante, _ in _kanten_geordnet(draht)])
            if not stuecke:
                continue
            innen_material = draht.is_same(aussen) if hasattr(draht, "is_same") else draht.wrapped.IsSame(
                aussen.wrapped)
            gegen_uhr = _flaecheninhalt(stuecke) > 0
            if gegen_uhr != innen_material:
                stuecke = _umkehren(stuecke)
            ergebnis.append(Schleife(stuecke))
    return ergebnis


# Wand unter einer Kante

def _kanten_flaechen(teil: bd.Shape) -> _KantenKarte:
    karte = _KantenKarte()
    TopExp.MapShapesAndAncestors_s(teil.wrapped, TopAbs_EDGE, TopAbs_FACE, karte)
    return karte


def _senkrecht(flaeche) -> bool:
    s = BRepAdaptor_Surface(flaeche)
    if s.GetType() == GeomAbs_Plane:
        return abs(s.Plane().Axis().Direction().Z()) < 1e-6
    if s.GetType() == GeomAbs_Cylinder:
        return abs(s.Cylinder().Axis().Direction().Z()) > 1 - 1e-9
    return False


def _in_flaeche(flaeche, p: gp_Pnt) -> bool:
    return BRepClass_FaceClassifier(flaeche, p, 1e-5).State() in (TopAbs_IN, TopAbs_ON)


def wandtiefe(karte, oberkante: list, s: Stueck, oben: float, bis: float) -> float:
    """Tiefe, bis zu der die Wand unter dem Stück senkrecht ist (in 0,25-mm-Schritten, höchstens `bis`); 0, wenn
    die Wand nicht senkrecht ist (Schale einer flachen Griffmulde)."""
    if s.kante is None or not karte.Contains(s.kante):
        return 0.0
    waende = [TopoDS.Face(f) for f in karte.FindFromKey(s.kante) if not any(f.IsSame(o) for o in oberkante)]
    if not waende or not all(_senkrecht(f) for f in waende):
        return 0.0
    tiefe = 0.0
    proben = [s.punkt(0.5)] + ([s.punkt(0.1), s.punkt(0.9)] if s.laenge > 1.0 else [])
    schritt = 0.25
    while tiefe < bis:
        z = oben - min(tiefe + schritt, bis)
        if not all(any(_in_flaeche(f, gp_Pnt(float(p[0]), float(p[1]), z)) for f in waende) for p in proben):
            break
        tiefe = min(tiefe + schritt, bis)
    return tiefe


# Schnittkörper

def _vielflach(flaechen: list[list[bd.Vector]]) -> bd.Solid:
    naht = BRepBuilderAPI_Sewing(1e-7)
    for f in flaechen:
        naht.Add(bd.Face(bd.Wire.make_polygon(f, close=True)).wrapped)
    naht.Perform()
    huelle = naht.SewedShape()
    huelle = TopoDS.Shell(huelle)
    reparatur = ShapeFix_Solid(BRepBuilderAPI_MakeSolid(huelle).Solid())
    reparatur.Perform()
    return bd.Solid(reparatur.Solid())


def _linienkeil(s: Stueck, oben: float, fase: float, e: float, k0: float, k1: float) -> bd.Solid:
    """Keil entlang einer Strecke; `k0`, `k1` kürzen den Überstand in der Öffnung an Anfang und Ende."""
    t = s.tangente(False)
    m = np.array([-t[1], t[0]])                          # ins Material
    o = UEBER_OBERKANTE_MM

    def p(q, x, z):
        return _v(q + m * x, oben + z)

    if k0 <= 0 and k1 <= 0:
        profil = bd.Face(bd.Wire.make_polygon([p(s.a, fase + o, o), p(s.a, -e, -fase - e), p(s.a, -e, o)],
                                              close=True))
        return bd.Solid.extrude(profil, _v(s.b - s.a, 0))
    q0, q1 = s.a + t * k0, s.b - t * k1
    a0, a1 = p(s.a, fase + o, o), p(s.b, fase + o, o)
    w0, w1 = p(s.a, 0, -fase), p(s.b, 0, -fase)
    d0, d1 = p(s.a, 0, o), p(s.b, 0, o)
    b0, b1 = p(q0, -e, -fase - e), p(q1, -e, -fase - e)
    c0, c1 = p(q0, -e, o), p(q1, -e, o)
    return _vielflach([[a0, a1, w1, b1, b0, w0], [b0, b1, c1, c0], [a0, d0, c0, c1, d1, a1],
                       [a0, w0, d0], [w0, b0, c0, d0], [a1, d1, w1], [w1, d1, c1, b1]])


def _drehkoerper(mitte: np.ndarray, start: np.ndarray, winkel: float, profil: list[tuple[float, float]],
                 oben: float) -> bd.Solid:
    """Profil (Abstand zur Achse, Höhe über `oben`) um die senkrechte Achse durch `mitte` gedreht, ab der Richtung
    `start` um `winkel` Grad."""
    w0 = math.atan2(start[1], start[0])
    q = [_v(mitte + np.array([math.cos(w0), math.sin(w0)]) * rho, oben + z) for rho, z in profil]
    return bd.Solid.revolve(bd.Face(bd.Wire.make_polygon(q, close=True)), winkel,
                            bd.Axis((float(mitte[0]), float(mitte[1]), 0), (0, 0, 1)))


def _bogenkeil(s: Stueck, oben: float, fase: float, e: float) -> bd.Solid:
    """Keil entlang eines Bogens: Querschnitt am Anfang um den Mittelpunkt gedreht. Liegt der Mittelpunkt im
    Material näher als die Fase, endet der Querschnitt an der Drehachse."""
    t = s.tangente(False)
    m = np.array([-t[1], t[0]])
    r = float(np.linalg.norm(s.a - s.mitte))
    zum_mittelpunkt = float(np.dot(m, s.mitte - s.a)) > 0
    o = UEBER_OBERKANTE_MM
    if not zum_mittelpunkt:
        e = min(e, r / 2)

    def p(x, z):                                         # x quer zur Kante ins Material → Abstand zur Achse
        return (r - x if zum_mittelpunkt else r + x), z

    if zum_mittelpunkt and r < fase + o:
        punkte = [p(r, -fase + r), p(-e, -fase - e), p(-e, o), p(r, o)]
    else:
        punkte = [p(fase + o, o), p(-e, -fase - e), p(-e, o)]
    return _drehkoerper(s.mitte, s.a - s.mitte, s.winkel, punkte, oben)


def _kegel(ecke: np.ndarray, t_davor: np.ndarray, drehung: float, oben: float, fase: float) -> bd.Solid:
    """Kegelausschnitt an einer Ecke, an der die Öffnung nach außen springt, zwischen den Normalen beider Kanten."""
    m = np.array([-t_davor[1], t_davor[0]])
    o = UEBER_OBERKANTE_MM
    return _drehkoerper(ecke, m, drehung, [(0.0, -fase), (fase + o, o), (0.0, o)], oben)


def _drehung(ta: np.ndarray, tb: np.ndarray) -> float:
    """Richtungsänderung in Grad, links positiv."""
    return math.degrees(math.atan2(ta[0] * tb[1] - ta[1] * tb[0], ta[0] * tb[0] + ta[1] * tb[1]))


def schleifen_keile(schleife: Schleife, oben: float, fase: float, ohne: set[int] = frozenset(),
                    e: float = FASE_UEBERSTAND_MM) -> list[bd.Solid]:
    """Schnittkörper einer Schleife; Stücke mit dem Index in `ohne` bleiben ohne Fase."""
    st = schleife.stuecke
    n = len(st)
    drehung = [_drehung(st[i - 1].tangente(True), st[i].tangente(False)) for i in range(n)]

    def kuerzung(i: int) -> float:
        """Kürzung des Überstands an Knoten i (Anfang von Stück i), wo die Öffnung spitz nach außen springt."""
        d = -drehung[i]                                  # rechts herum: Öffnung konvex
        if d <= 1e-6:
            return 0.0
        innen = 180.0 - d
        if innen > SPITZ_GRAD:
            return 0.0
        return e / math.tan(math.radians(max(innen, 1.0)) / 2)

    teile = []
    for i, s in enumerate(st):
        if i in ohne:
            continue
        if s.bogen:
            teile.append(_bogenkeil(s, oben, fase, e))
            continue
        k0, k1 = kuerzung(i), kuerzung((i + 1) % n)
        ee = e
        if k0 + k1 > 0.8 * s.laenge:
            faktor = 0.8 * s.laenge / (k0 + k1)
            ee, k0, k1 = e * faktor, k0 * faktor, k1 * faktor
        teile.append(_linienkeil(s, oben, fase, ee, k0, k1))
    for i in range(n):
        if drehung[i] < -1e-4 and i not in ohne and (i - 1) % n not in ohne:
            teile.append(_kegel(st[i].a, st[i - 1].tangente(True), drehung[i], oben, fase))
    return teile


# Schnittkörper als Netz: ganze Ketten in einem Stück

GEHRUNG_KONVEX_GRAD = 20.0   # springt die Öffnung um höchstens so viel nach außen: Gehrung statt Kegel
BOGEN_PFEIL_MM = 0.01        # Bögen werden für das Netz in Sehnen mit dieser Pfeilhöhe zerlegt
KEGEL_PFEIL_MM = 0.01        # ebenso die Kegel an Ecken


def _sehnen(schleife: Schleife, ohne: set[int]) -> list[tuple[np.ndarray, np.ndarray, bool]]:
    """Schleife als Streckenzug (Anfang, Ende, ohne Fase); Bögen in Sehnen zerlegt."""
    ergebnis = []
    for i, s in enumerate(schleife.stuecke):
        weg = i in ohne
        if not s.bogen:
            ergebnis.append((s.a, s.b, weg))
            continue
        r = float(np.linalg.norm(s.a - s.mitte))
        schritt = 2 * math.acos(max(1 - BOGEN_PFEIL_MM / max(r, BOGEN_PFEIL_MM), -1.0))
        n = max(int(math.ceil(abs(math.radians(s.winkel)) / schritt)), 1)
        punkte = [s.a] + [s.punkt(k / n) for k in range(1, n)] + [s.b]
        ergebnis += [(punkte[k], punkte[k + 1], weg) for k in range(n)]
    return [x for x in ergebnis if np.linalg.norm(x[1] - x[0]) > 1e-6]


class _Netz:
    def __init__(self) -> None:
        self.punkte: list[tuple[float, float, float]] = []
        self.dreiecke: list[tuple[int, int, int]] = []

    def punkt(self, p2: np.ndarray, z: float) -> int:
        self.punkte.append((float(p2[0]), float(p2[1]), float(z)))
        return len(self.punkte) - 1

    def viereck(self, p0: int, q0: int, q1: int, p1: int) -> None:
        if p0 == q0 and p1 == q1:
            return
        if p0 == q0:
            self.dreiecke.append((p0, q1, p1))
        elif p1 == q1:
            self.dreiecke.append((p0, q0, q1))
        else:
            self.dreiecke += [(p0, q0, q1), (p0, q1, p1)]

    def koerper(self) -> bd.Solid:
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeShapeOnMesh
        from OCP.Poly import Poly_Triangle, Poly_Triangulation
        from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
        p = np.array(self.punkte)
        d = np.array(self.dreiecke)
        volumen = np.einsum("ij,ij->i", p[d[:, 0]], np.cross(p[d[:, 1]], p[d[:, 2]])).sum() / 6
        if volumen < 0:
            d = d[:, ::-1]
        netz = Poly_Triangulation(len(p), len(d), False)
        for i, q in enumerate(p, 1):
            netz.SetNode(i, gp_Pnt(*q))
        for i, (a, b, c) in enumerate(d, 1):
            netz.SetTriangle(i, Poly_Triangle(int(a) + 1, int(b) + 1, int(c) + 1))
        huelle = BRepBuilderAPI_MakeShapeOnMesh(netz)
        huelle.Build()
        from OCP.BRep import BRep_Builder
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS_Shell
        bauer = BRep_Builder()
        schale = TopoDS_Shell()
        bauer.MakeShell(schale)
        such = TopExp_Explorer(huelle.Shape(), TopAbs_FACE)
        while such.More():
            bauer.Add(schale, such.Current())
            such.Next()
        schale.Closed(True)
        roh = BRepBuilderAPI_MakeSolid(schale).Solid()
        vereinigen = ShapeUpgrade_UnifySameDomain(roh, True, True, True)
        vereinigen.Build()
        return bd.Solid(TopoDS.Solid(vereinigen.Shape()))


def schleifen_netzkoerper(schleife: Schleife, oben: float, fase: float, ohne: set[int] = frozenset(),
                          e: float = FASE_UEBERSTAND_MM) -> list[bd.Solid]:
    """Schnittkörper einer Schleife als Körper von OpenCascade (`schleifen_netze`, je Netz ein Körper)."""
    return [netz.koerper() for netz in schleifen_netze(schleife, oben, fase, ohne, e)]


def schleifen_netze(schleife: Schleife, oben: float, fase: float, ohne: set[int] = frozenset(),
                    e: float = FASE_UEBERSTAND_MM) -> list[_Netz]:
    """Schnittkörper einer Schleife als wenige geschlossene Dreiecksnetze statt vieler Keile. Der Netzkern
    (`netzkern`, Block 83) nimmt sie direkt, `schleifen_netzkoerper` macht daraus Körper für OpenCascade.

    Die Schleife wird zum Streckenzug (Bögen in Sehnen). Zwischen zwei Strecken treffen sich die Keile auf der
    Winkelhalbierenden (Gehrung): an Ecken, an denen das Material vorspringt, ist das genau der Grat der Fase; an
    flach nach außen springenden Ecken der Öffnung (bis GEHRUNG_KONVEX_GRAD) weicht der Grat kaum vom Kegel ab, an
    stärkeren steht ein Kegelfächer. Passt die Gehrung nicht in die Strecken (die Fase verschluckt eine Kante),
    bricht die Kette dort; die Ketten werden dann vereinigt. So hängen Keile und Kegel innerhalb einer Kette ohne
    boolesche Operation zusammen, die sich bei tangentialen Flächen sonst lange rechnet."""
    o = UEBER_OBERKANTE_MM
    sehnen = _sehnen(schleife, ohne)
    n = len(sehnen)
    if n == 0:
        return []
    t = [(b - a) / np.linalg.norm(b - a) for a, b, _ in sehnen]
    m = [np.array([-x[1], x[0]]) for x in t]
    laenge = [float(np.linalg.norm(b - a)) for a, b, _ in sehnen]
    weg = [w for _, _, w in sehnen]
    dreh = [math.atan2(t[j - 1][0] * t[j][1] - t[j - 1][1] * t[j][0], float(np.dot(t[j - 1], t[j])))
            for j in range(n)]                           # an Knoten j (Anfang von Strecke j), links positiv
    geschlossen = all(not w for w in weg)
    art = []
    for j in range(n):
        if weg[j] or weg[j - 1] or (not geschlossen and n == 1):
            art.append("bruch")
        elif dreh[j] >= -math.radians(GEHRUNG_KONVEX_GRAD):
            art.append("gehrung")
        else:
            art.append("faecher")
    xs = (fase + o, 0.0, -e)

    def verschiebung(j: int, x: float) -> float:
        """Wie weit der Punkt im Abstand x am Knoten j entlang der Kante verschoben ist (positiv: Kante kürzer)."""
        if art[j] == "gehrung":
            return x * math.tan(dreh[j] / 2)
        if art[j] == "faecher" and x < 0:
            return -x * math.tan(-dreh[j] / 2)
        return 0.0

    for _ in range(n):
        geaendert = False
        for j in range(n):
            if weg[j]:
                continue
            k = (j + 1) % n
            for x in xs:
                if laenge[j] - verschiebung(j, x) - verschiebung(k, x) < 0.02:
                    ziel = j if abs(verschiebung(j, x)) >= abs(verschiebung(k, x)) else k
                    if art[ziel] != "bruch":
                        art[ziel] = "bruch"
                        geaendert = True
                    elif art[k if ziel == j else j] != "bruch":
                        art[k if ziel == j else j] = "bruch"
                        geaendert = True
                    break
        if not geaendert:
            break

    brueche = [j for j in range(n) if art[j] == "bruch"]
    if brueche:
        ketten = []
        for i, b in enumerate(brueche):
            ende = brueche[(i + 1) % len(brueche)]
            laenge_kette = (ende - b) % n or n
            ketten.append([(b + k) % n for k in range(laenge_kette)])
    else:
        ketten = [list(range(n))]
    ergebnis = []
    for kette in ketten:
        kette = [j for j in kette if not weg[j]]
        if not kette:
            continue
        netz = _Netz()
        stationen: list[list[int]] = []
        offen = bool(brueche)

        def station(v: np.ndarray, richtung: np.ndarray, innen: np.ndarray) -> list[int]:
            """Querschnitt A, W, B, C, D: außen oben, Wandkante, innen unten, innen oben, über der Wandkante."""
            return [netz.punkt(v + richtung * (fase + o), o + oben), netz.punkt(v, oben - fase),
                    netz.punkt(v + innen * (-e), oben - fase - e), netz.punkt(v + innen * (-e), oben + o),
                    netz.punkt(v, oben + o)]

        def knoten(j: int, als_anfang: bool) -> list[list[int]]:
            """Querschnitte am Knoten j in Laufrichtung."""
            v = sehnen[j][0]
            vorher, nachher = m[j - 1], m[j]
            u = (vorher + nachher) / (1 + float(np.dot(vorher, nachher)))
            if art[j] == "bruch":
                eigen = nachher if als_anfang else vorher
                return [station(v, eigen, eigen)]
            if art[j] == "gehrung":
                q = station(v, u, u)
                return [q]
            erste = station(v, vorher, u)
            folge = [erste]
            winkel = dreh[j]
            schritt = 2 * math.acos(max(1 - KEGEL_PFEIL_MM / max(fase, KEGEL_PFEIL_MM), -1.0))
            teile = max(int(math.ceil(abs(winkel) / schritt)), 1)
            for k in range(1, teile + 1):
                w = winkel * k / teile
                r = np.array([vorher[0] * math.cos(w) - vorher[1] * math.sin(w),
                              vorher[0] * math.sin(w) + vorher[1] * math.cos(w)])
                folge.append([netz.punkt(v + r * (fase + o), o + oben)] + erste[1:])
            return folge

        def band(s: list[int], q: list[int]) -> None:
            for a in range(5):
                b = (a + 1) % 5
                netz.viereck(s[a], q[a], q[b], s[b])

        def deckel(s: list[int], umkehren: bool) -> None:
            a, w, b, c, d = s
            for dreieck in ((d, a, w), (d, w, b), (d, b, c)):
                netz.dreiecke.append(dreieck[::-1] if umkehren else dreieck)

        anfang_kette = knoten(kette[0], True) if offen else None
        letzte = None
        erste_station = None
        for idx, j in enumerate(kette):
            folge = anfang_kette if (idx == 0 and offen) else knoten(j, True)
            if letzte is not None:
                band(letzte, folge[0])
            for a_, b_ in zip(folge, folge[1:]):
                band(a_, b_)
            if erste_station is None:
                erste_station = folge[0]
            letzte = folge[-1]
            # Ende der Strecke j: am nächsten Knoten
            k = (j + 1) % n
            if offen and (idx == len(kette) - 1):
                ende = knoten(k, False)[0] if art[k] == "bruch" else knoten(k, True)[0]
                band(letzte, ende)
                letzte = ende
        if offen:
            deckel(erste_station, False)
            deckel(letzte, True)
        else:
            band(letzte, erste_station)
        ergebnis.append(netz)
    return ergebnis


@dataclass
class FasenErgebnis:
    teil: bd.Shape
    warnungen: list[str] = field(default_factory=list)
    gefast: int = 0                      # Zahl der gefasten Schleifen


def _vereinigt_abziehen(teil: bd.Shape, keile: list[bd.Solid]) -> bd.Shape:
    with phase("boolean"):
        werkzeug = keile[0] if len(keile) == 1 else keile[0].fuse(*keile[1:])
        ergebnis = (teil - werkzeug).clean()
        gueltig = ergebnis.is_valid
    if not gueltig:
        raise ValueError(tx("befunde.koerper.ergebnis_geometrisch_ungueltig"))
    return ergebnis


def fasen(teil: bd.Shape, oben: float, zuordnen, fase_von, name_von=lambda i: tx("befunde.namen.oeffnung"),
          sockel=lambda punkte: np.zeros(len(punkte), bool)) -> FasenErgebnis:
    """Alle Öffnungen des Körpers fasen.

    `zuordnen(punkte)` liefert je Punkt (in der Öffnung neben der Kante) den Index der Öffnung oder −1,
    `fase_von(index)` die Fase in mm, `sockel(punkte)` True für Punkte auf einem Sockel bis zur Oberkante (Stufen
    bleiben senkrecht, S24). Scheitert der Schnitt aller Öffnungen in einem Zug, wird jede Öffnung einzeln versucht;
    was dann noch scheitert, bleibt ohne Fase und steht in den Warnungen."""
    warnungen: list[str] = []
    karte = None
    oberkante = None
    plaene: dict[int, tuple[list[Schleife], list[set[int]], float]] = {}
    begrenzt: dict[int, float] = {}
    flach: set[int] = set()            # Öffnungen mit Kanten ohne senkrechte Wand (flache Mulde): bleiben scharf
    with phase("schleifen"):
        alle = schleifen(teil, oben)
    marken: list[np.ndarray] = []                       # je Schleife und Stück: Index der Öffnung oder −1
    for schleife in alle:
        with phase("zuordnung"):
            nummern = np.asarray(zuordnen(np.array([st.neben(-_PROBE_MM) for st in schleife.stuecke])))
            if np.all(nummern < 0) or np.mean(sockel(schleife.proben(+1))) > 0.5:
                nummern = np.full(len(schleife.stuecke), -1)   # Außenrand des Bins oder Insel aus einem Sockel
        marken.append(nummern)
    for nummer in sorted({int(x) for nr in marken for x in nr if x >= 0}):
        fase = float(fase_von(nummer))
        if fase <= 0:
            continue
        if karte is None:
            with phase("kantenkarte"):
                karte = _kanten_flaechen(teil)
                oberkante = [f.wrapped for f in oberkante_flaechen(teil, oben)]
        eigene = [(s, nr) for s, nr in zip(alle, marken) if np.any(nr == nummer)]
        bis = fase + FASE_UEBERSTAND_MM + 0.05
        ohne: list[set[int]] = []
        for s, nr in eigene:
            weg = {i for i in range(len(s.stuecke)) if nr[i] != nummer}   # Außenrand, andere Öffnung
            for i, st in enumerate(s.stuecke):
                if i in weg:
                    continue
                with phase("wandtiefe"):
                    tiefe = wandtiefe(karte, oberkante, st, oben, bis)
                if tiefe < min(WAND_MIN_MM, bis - 1e-9):
                    weg.add(i)
                    flach.add(nummer)
                elif tiefe < bis - 1e-9:
                    fase = min(fase, tiefe - FASE_UEBERSTAND_MM - 0.05)
                    begrenzt[nummer] = fase
            ohne.append(weg)
        plaene[nummer] = ([s for s, _ in eigene], ohne, fase)
    for nummer, wert in begrenzt.items():
        warnungen.append(tx("befunde.koerper.fase_begrenzt", name=name_von(nummer), fase=sprache.zahl(wert, 1)))
    if not plaene:
        return FasenErgebnis(teil, warnungen, 0)

    def koerper(nummer: int, bauart) -> list[bd.Solid]:
        eigene, ohne, fase = plaene[nummer]
        return [k for s, weg in zip(eigene, ohne) for k in bauart(s, oben, fase, weg)]

    for bauart in (schleifen_netzkoerper, schleifen_keile):      # erst als Netz, sonst Keil für Keil
        try:
            with phase("netzaufbau"):
                keile = [k for nummer in plaene for k in koerper(nummer, bauart)]
            return FasenErgebnis(_vereinigt_abziehen(teil, keile), warnungen, len(plaene))
        except Exception:                                # noqa: BLE001 – Geometriekern meldet vieles
            pass
    gefast = 0
    for nummer in plaene:                                # einzeln: was scheitert, bleibt ohne Fase
        fehler = None
        for bauart in (schleifen_netzkoerper, schleifen_keile):
            try:
                teil = _vereinigt_abziehen(teil, koerper(nummer, bauart))
                gefast += 1
                break
            except Exception as f:                       # noqa: BLE001
                fehler = f
        else:
            warnungen.append(tx("befunde.koerper.fase_an_liess_nicht", name=name_von(nummer), fehler=fehler))
    return FasenErgebnis(teil, warnungen, gefast)
