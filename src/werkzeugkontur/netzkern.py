# SPDX-License-Identifier: GPL-3.0-or-later
"""Netzkern: Körper des Einsatzes auf Dreiecksnetzen mit Manifold (Block 83 als Spike, Block 84 im Einsatz).

Der B-Rep-Weg (`einsatz.vorschau_netz`) baut bei jeder Änderung den ganzen Körper mit OpenCascade und tesselliert
ihn danach. Hier entsteht dasselbe Modell gleich als Netz mit `manifold3d`: ein boolescher Schnitt kostet
Millisekunden statt Sekunden, und am Ende ist das Netz schon da.

Aufbau, gleiche Regeln wie in `einsatz` (dort steht die Begründung der einzelnen Schritte):

- Bin: der gemerkte build123d-Körper (`gridfinity.bin_koerper(gemerkt=True)`), einmal fein tesselliert und je
  Schalen-Schlüssel als `Manifold` gemerkt, dazu die ebene Oberkante als Querschnitt (ohne Fuß der Lippe).
- Taschen: Kontur als `CrossSection` (Bögen in Sehnen mit PFEIL_MM), Offset über `CrossSection.offset` mit runden
  Ecken, extrudiert. Gemerkt im Rahmen des Werkzeugs, im Bin nur per Transformation platziert.
- Stufen (Formen, Zonen): Rang für Rang wie `_stufen_schneiden`, gerechnet im Raum der Schnittkörper: was eine Stufe
  füllt, fällt aus dem Schnittkörper heraus, was sie schneidet, kommt dazu.
- Griffmulden: Muldenkörper als konvexe Hülle (Kugelkappen an beiden Enden, oben der Kreis der Wand), die Rundung als
  Treppe aus RUNDUNG_STUFEN Stufen wie `_rundung_an_tasche`.
- Fase: Schleifen aus dem Querschnitt der Oberkante (Bin-Oberkante minus Schnitt der Schnittkörper knapp unter der
  Oberkante), Zuordnung zu den Öffnungen wie `kantenfase.fasen`, Wandtiefe aus tieferen Schnitten der
  Schnittkörper, Keile als Netz aus `kantenfase.schleifen_netze`.
- Schrift und Code: Zeichenumrisse als Querschnitt extrudiert; zweite Farbe wie `einsatz._zweifarbig` und
  `einsatz.farbschicht`.
- Alle Schnittkörper gehen in einem `batch_boolean` vom Bin ab.

- Fächer (Block 88): Innenraum als Querschnitt minus Trennwände, extrudiert, in derselben Abzugsliste; ohne Fase.
  Scoops (Block 136) gehen als Füllkörper vom Innenraum ab (`scoop_koerper`).

Seit Block 84 rechnen Vorschau, STL und 3MF mit dem Netzkern; das exakte B-Rep entsteht nur noch für STEP im
Hintergrund (`brep_dienst`). `einsatz_netz` liefert dafür dieselbe Form wie `einsatz.einsatz_koerper`, die Teile als
`NetzTeil` mit Volumen, Rahmen und Netz.

Rückfälle wie im B-Rep-Weg: Scheitern Formen und Zonen, Griffmulden, Fase, Beschriftung oder die
zweite Farbe, fehlt nur dieser Teil, und eine Warnung sagt es (gleicher Wortlaut wie in `einsatz`).

Zwischenspeicher mit fester Grenze, zuletzt benutzt zuletzt verdrängt: Bins (fein tesselliert, groß) BINS_GRENZE,
Taschen TASCHEN_GRENZE, Schrift je Text, Schrift und Größe SCHRIFT_GRENZE.

Ohne Qt.
"""

from __future__ import annotations

import dataclasses
import logging
import math
from collections import OrderedDict

import manifold3d as m3
import numpy as np

from . import einsatz as ez
from . import einsatzmodell as em
from . import faecher as fc
from . import faecher_elemente as fe
from . import form_scoop as fs
from . import gridfinity as g
from . import kantenfase as kf
from .geometrie import Kontur
from .netz3d import Netz, netz_vereinigen
from .zeitnahme import phase
from . import sprache
from .sprache import tx

log = logging.getLogger("werkzeugkontur")

PFEIL_MM = 0.01                  # Pfeilhöhe beim Zerlegen von Bögen und Kreisen in Sehnen
BIN_TOLERANZ_MM = 0.02           # Sehnenfehler der Tesselierung des Bins
WAND_TOLERANZ_MM = 0.02          # so nah am tieferen Rand gilt eine Wand als senkrecht
WAND_SCHRITT_MM = 0.25           # wie `kantenfase.wandtiefe`
SCHRIFT_SCHRITT_MM = 0.1         # Abtastung der Zeichenumrisse
UEBER = ez._UEBER_OBERKANTE_MM
EINLAGE_OEFFNEN_MM = ez.EINLAGE_OEFFNEN_MM

BINS_GRENZE = 8                  # ein Bin 2 × 1 hat fein tesselliert etwa 1 MB
TASCHEN_GRENZE = 256             # Querschnitte und Körper der Taschen im Rahmen des Werkzeugs
SCHRIFT_GRENZE = 128             # Zeichenumrisse je Text, Schrift und Größe
_BINS: OrderedDict[tuple, tuple[m3.Manifold, m3.CrossSection]] = OrderedDict()
_TASCHEN: OrderedDict[tuple, object] = OrderedDict()
_SCHRIFT: OrderedDict[tuple, list] = OrderedDict()
_GRENZEN = {id(_BINS): BINS_GRENZE, id(_TASCHEN): TASCHEN_GRENZE, id(_SCHRIFT): SCHRIFT_GRENZE}
statistik = {"bin_neu": 0, "bin_treffer": 0, "taschen_neu": 0, "taschen_treffer": 0, "schrift_neu": 0,
             "schrift_treffer": 0}


def zwischenspeicher_leeren() -> None:
    _BINS.clear()
    _TASCHEN.clear()
    _SCHRIFT.clear()
    for k in statistik:
        statistik[k] = 0


def zwischenspeicher_groesse() -> dict[str, int]:
    """Einträge je Zwischenspeicher (für Tests und den Blick auf den Speicher)."""
    return {"bins": len(_BINS), "taschen": len(_TASCHEN), "schrift": len(_SCHRIFT)}


def _merken(speicher: OrderedDict, schluessel, wert):
    speicher[schluessel] = wert
    speicher.move_to_end(schluessel)
    while len(speicher) > _GRENZEN[id(speicher)]:
        speicher.popitem(last=False)
    return wert


def _holen(speicher: OrderedDict, schluessel):
    """Gemerkten Wert holen und als zuletzt benutzt markieren; None, wenn nicht da."""
    wert = speicher.get(schluessel)
    if wert is not None:
        speicher.move_to_end(schluessel)
    return wert


def _kreisteile(radius: float) -> int:
    """Teile eines vollen Kreises, damit die Sehne höchstens PFEIL_MM vom Bogen abweicht."""
    r = max(abs(radius), PFEIL_MM)
    schritt = 2 * math.acos(max(1 - PFEIL_MM / r, -1.0))
    return max(8, int(math.ceil(2 * math.pi / schritt)))


# Netze umwandeln

def manifold_aus_netz(ecken: np.ndarray, dreiecke: np.ndarray, verschweissen: bool = True) -> m3.Manifold:
    """Dreiecksnetz als Manifold; gleiche Ecken an Flächengrenzen werden verschweißt."""
    netz = m3.Mesh(vert_properties=np.ascontiguousarray(ecken, dtype=np.float32),
                   tri_verts=np.ascontiguousarray(dreiecke, dtype=np.uint32))
    if verschweissen:
        netz.merge()
    return m3.Manifold(netz)


def netz_aus_manifold(m: m3.Manifold) -> Netz:
    netz = m.to_mesh()
    return Netz(np.asarray(netz.vert_properties)[:, :3], np.asarray(netz.tri_verts))


def brep_netz(teil, toleranz_mm: float = BIN_TOLERANZ_MM, kopie: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Ecken und Dreiecke eines build123d-Körpers über `BRep_Tool.Triangulation`, Dreiecke nach außen gedreht.
    `kopie`: auf einer Kopie tessellieren, damit die Triangulierung eines gemerkten Körpers unberührt bleibt."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    form = BRepBuilderAPI_Copy(teil.wrapped, True, False).Shape() if kopie else teil.wrapped
    BRepMesh_IncrementalMesh(form, toleranz_mm, False, 0.2, True)
    ecken, dreiecke, n = [], [], 0
    such = TopExp_Explorer(form, TopAbs_FACE)
    while such.More():
        f = TopoDS.Face(such.Current())
        lage = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, lage)
        if tri is not None:
            tr = lage.Transformation()
            p = np.array([[q.X(), q.Y(), q.Z()] for q in (tri.Node(i).Transformed(tr)
                                                          for i in range(1, tri.NbNodes() + 1))])
            d = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
            if f.Orientation() == TopAbs_REVERSED:
                d = d[:, ::-1]
            ecken.append(p)
            dreiecke.append(d + n)
            n += len(p)
        such.Next()
    return np.vstack(ecken), np.vstack(dreiecke)


# Bin

def _abgerundet_pkt(breite: float, tiefe: float, radius: float, mitte=(0.0, 0.0)) -> np.ndarray:
    """Rechteck mit abgerundeten Ecken als Punktfolge (gegen den Uhrzeigersinn), wie `gridfinity._abgerundet`."""
    radius = max(0.01, min(radius, breite / 2 - 0.01, tiefe / 2 - 0.01))
    n = max(2, int(math.ceil(_kreisteile(radius) / 4)))
    hx, hy = breite / 2 - radius, tiefe / 2 - radius
    punkte = []
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        w = np.linspace(i * math.pi / 2, (i + 1) * math.pi / 2, n + 1)
        punkte.append(np.column_stack([sx * hx + radius * np.cos(w), sy * hy + radius * np.sin(w)]))
    return np.vstack(punkte) + np.asarray(mitte, dtype=float)


def _profil_netz(breite: float, tiefe: float, profil, z0: float = 0.0, radius: float = g.ECKRADIUS_MM,
                 mitte=(0.0, 0.0)) -> m3.Manifold:
    """Wie `gridfinity._profilkoerper`: je Profilstück die Hülle der beiden abgerundeten Rechtecke. Die Rechtecke
    haben dieselben Eckmitten, die Hülle ist deshalb genau der Loft."""
    teile = []
    for (e1, h1), (e2, h2) in zip(profil, profil[1:]):
        unten = _abgerundet_pkt(breite - 2 * e1, tiefe - 2 * e1, radius - e1, mitte)
        oben = _abgerundet_pkt(breite - 2 * e2, tiefe - 2 * e2, radius - e2, mitte)
        teile.append(m3.Manifold.hull_points(np.vstack([
            np.column_stack([unten, np.full(len(unten), z0 + h1)]),
            np.column_stack([oben, np.full(len(oben), z0 + h2)])])))
    return _vereinigt(teile)


_FUSS_NETZ: list[m3.Manifold] = []


def _fuss_netz() -> m3.Manifold:
    """Ein Fuß (`gridfinity.fuss`) als Manifold, einmal gebaut."""
    if not _FUSS_NETZ:
        a = g.RASTER_MM - g.SPIEL_MM
        _FUSS_NETZ.append(_profil_netz(a, a, g.FUSS_PROFIL))
    return _FUSS_NETZ[0]


def bin_netz(schale: g.Schale) -> m3.Manifold:
    """Bin direkt als Manifold, dieselben Teile wie `gridfinity._bin_bauen` (Block 102): Füße, Block, Lippe,
    Löcher. Ohne build123d, deshalb kommt eine neue Bin-Größe in Millisekunden statt in 0,5 bis 1,5 s. Bins mit
    Überstand (geschnittene Füße) kann es nicht: ValueError, dann baut `_bin` über das B-Rep."""
    if schale.mit_ueberstand:
        raise ValueError("Bin mit Überstand nur über das B-Rep")
    b, t = schale.aussen_mm
    oben = schale.oberkante_mm
    if schale.flach:                     # Block 146: Block mit Fase unten wie `gridfinity._flach_bauen`
        teile = [_profil_netz(b, t, g.flach_profil(oben))]
    else:
        fuss = _fuss_netz()
        teile = [fuss.translate((x, y, 0.0)) for x, y in schale.zellmitten()]
        teile.append(_prisma(_polygon_cs(_abgerundet_pkt(b, t, g.ECKRADIUS_MM)), g.FUSS_HOEHE_MM, oben))
    if schale.lippe:
        aussen = _prisma(_polygon_cs(_abgerundet_pkt(b, t, g.ECKRADIUS_MM)), oben, oben + g.LIPPE_HOEHE_MM)
        u = g._UEBERSTAND
        profil = [(g.LIPPE_PROFIL[0][0], -u), *g.LIPPE_PROFIL[1:]]
        innen = _profil_netz(b, t, profil, oben)
        deckel = _prisma(_polygon_cs(_abgerundet_pkt(b + 1, t + 1, g.ECKRADIUS_MM)),
                         oben + g.LIPPE_HOEHE_MM - u, oben + g.LIPPE_HOEHE_MM + 1)
        teile.append(aussen - innen - deckel)
    koerper = _vereinigt(teile)
    l = schale.loecher
    hohlraeume = 0
    if l is not None and (l.magnete or l.schrauben):
        loecher = []
        unten, oben_h = l.hohlraum_mm()
        for x, y in schale.alle_lochpositionen():
            if l.eingedrueckt:            # geschlossener Hohlraum (Block 146) wie `gridfinity._loecher`
                d = l.magnet_durchmesser_mm
                loecher.append(m3.Manifold.cylinder(oben_h - unten, d / 2, d / 2, _kreisteile(d / 2))
                               .translate((x, y, unten)))
                hohlraeume += 1
            for an, d, tiefe in ((l.magnete and not l.eingedrueckt, l.magnet_durchmesser_mm, l.magnet_tiefe_mm),
                                 (l.schrauben_wirksam, l.schraube_durchmesser_mm, l.schraube_tiefe_mm)):
                if an:
                    loecher.append(m3.Manifold.cylinder(tiefe + g._UEBERSTAND, d / 2, d / 2, _kreisteile(d / 2))
                                   .translate((x, y, -g._UEBERSTAND)))
        koerper = koerper - _vereinigt(loecher)
    koerper = verschweisst(koerper)
    if koerper.status() != m3.Error.NoError or len(koerper.decompose()) != 1 + hohlraeume:
        raise ValueError("Netz-Bin nicht dicht")
    return koerper


def verschweisst(m: m3.Manifold) -> m3.Manifold:
    """Deckungsgleiche Ecken zusammenlegen und die dabei entarteten Dreiecke weglassen (Block 102b).

    Fuß und Block treffen sich an den Außenecken des Bins genau auf denselben Bogen; die Vereinigung lässt dort Ecken
    an gleicher Stelle unverschmolzen stehen, und jedes Dreieck mit zwei davon hat die Fläche null (in STL und 3MF
    sichtbar). `simplify` legt sie nicht zusammen. Geht das Verschweißen schief, bleibt das Netz wie es war."""
    netz = m.to_mesh()
    ecken = np.asarray(netz.vert_properties)[:, :3]
    dreiecke = np.asarray(netz.tri_verts)
    einzeln, neu = np.unique(ecken, axis=0, return_inverse=True)
    if len(einzeln) == len(ecken):
        return m
    d = neu.ravel()[dreiecke]
    heil = (d[:, 0] != d[:, 1]) & (d[:, 1] != d[:, 2]) & (d[:, 0] != d[:, 2])
    ergebnis = m3.Manifold(m3.Mesh(vert_properties=np.ascontiguousarray(einzeln, dtype=np.float32),
                                   tri_verts=np.ascontiguousarray(d[heil], dtype=np.uint32)))
    if ergebnis.status() != m3.Error.NoError or len(ergebnis.decompose()) != len(m.decompose()):
        return m
    return ergebnis


def _bin(schale: g.Schale) -> tuple[m3.Manifold, m3.CrossSection]:
    """Bin als Manifold und die ebene Oberkante als Querschnitt (ohne den Fuß der Lippe), je Schale gemerkt.
    Gebaut direkt als Netz (`bin_netz`); mit Überstand oder wenn das scheitert über das B-Rep."""
    schluessel = dataclasses.astuple(dataclasses.replace(schale, erhebung_mm=0.0))
    gemerkt = _holen(_BINS, schluessel)
    if gemerkt is not None:
        statistik["bin_treffer"] += 1
        return gemerkt
    statistik["bin_neu"] += 1
    try:
        m = bin_netz(schale)
    except Exception as fehler:                          # noqa: BLE001 – Überstand oder Fehler: über das B-Rep
        if schale.mit_ueberstand and isinstance(fehler, ValueError):
            log.debug("Bin mit Überstand über das B-Rep")
        else:
            log.warning("Netz-Bin gescheitert, Rückfall auf das B-Rep: %r", fehler, exc_info=fehler)
        with g.GEOMETRIE_SPERRE:
            teil = g.bin_koerper(schale, gemerkt=True)
            ecken, dreiecke = brep_netz(teil)
        m = manifold_aus_netz(ecken, dreiecke)
    if m.status() != m3.Error.NoError:
        raise ValueError(f"Netz des Bins nicht dicht ({m.status()})")
    oben = schale.oberkante_mm
    oberkante = m.slice(oben - 1e-3) - m.slice(oben + 1e-3)
    return _merken(_BINS, schluessel, (m, oberkante))


# Taschen

def kontur_polygon(k: Kontur) -> np.ndarray:
    """Kontur als Polygon; Bögen in Sehnen mit höchstens PFEIL_MM Abweichung."""
    punkte = []
    for s in k.segmente:
        a, e = np.asarray(s.start, dtype=float), np.asarray(s.ende, dtype=float)
        punkte.append(a)
        if not s.ist_bogen or np.linalg.norm(e - a) < 1e-9:
            continue
        b = s.bulge
        d = e - a
        mitte = (a + e) / 2 + np.array([-d[1], d[0]]) * (1 - b * b) / (4 * b)
        winkel = 4 * math.atan(b)
        r = float(np.linalg.norm(a - mitte))
        n = max(2, int(math.ceil(abs(winkel) / (2 * math.pi) * _kreisteile(r))))
        w0 = math.atan2(a[1] - mitte[1], a[0] - mitte[0])
        w = w0 + winkel * np.arange(1, n) / n
        punkte.extend(mitte + r * np.column_stack([np.cos(w), np.sin(w)]))
    return np.asarray(punkte, dtype=float)


def _konturschluessel(k: Kontur) -> int:
    return hash(tuple((s.start, s.ende, s.bulge) for s in k.segmente))


def _lage(t: em.Tasche) -> np.ndarray:
    """Affine 2 × 3-Matrix vom Rahmen des Werkzeugs in den Bin (wie `punkte_transformieren`)."""
    p = t.platzierung
    r = math.radians(p.drehung_grad)
    c, s = math.cos(r), math.sin(r)
    a = np.array([[c, -s], [s, c]]) @ np.diag([-1.0 if p.gespiegelt else 1.0, 1.0])
    return np.column_stack([a, np.array([p.x_mm, p.y_mm]) - a @ np.asarray(t.bezug, dtype=float)])


def _lage3(lage2: np.ndarray, dz: float) -> np.ndarray:
    m = np.zeros((3, 4))
    m[:2, :2] = lage2[:, :2]
    m[2, 2] = 1.0
    m[:2, 3] = lage2[:, 2]
    m[2, 3] = dz
    return m


def _tasche_rahmen(t: em.Tasche) -> tuple[tuple, m3.CrossSection]:
    """Querschnitt der Tasche mit Rest-Offset im Rahmen des Werkzeugs, gemerkt."""
    e = t.eintrag
    schluessel = ("flaeche", _konturschluessel(e.aussen), tuple(_konturschluessel(k) for k in e.innen),
                  round(t.rest_offset_mm, 4))
    cs = _holen(_TASCHEN, schluessel)
    if cs is not None:
        statistik["taschen_treffer"] += 1
        return schluessel, cs
    statistik["taschen_neu"] += 1
    aussen = kontur_polygon(e.aussen)
    if _flaeche(aussen) < 0:
        aussen = aussen[::-1]
    loecher = [p[::-1] if _flaeche(p) > 0 else p for p in (kontur_polygon(k) for k in e.innen)]
    cs = m3.CrossSection([aussen] + loecher, m3.FillRule.Positive)
    if abs(t.rest_offset_mm) > 1e-6:
        cs = cs.offset(t.rest_offset_mm, m3.JoinType.Round, 2.0, _kreisteile(t.rest_offset_mm))
    return schluessel, _merken(_TASCHEN, schluessel, cs)


def _flaeche(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)) / 2


def tasche_querschnitt(t: em.Tasche) -> m3.CrossSection:
    """Querschnitt der Tasche im Bin."""
    return _tasche_rahmen(t)[1].transform(_lage(t))


def _tasche_koerper(t: em.Tasche, oben: float) -> m3.Manifold:
    """Schnittkörper der Tasche: von Taschenboden bis UEBER über die Oberkante, im Rahmen gemerkt."""
    schluessel, cs = _tasche_rahmen(t)
    hoehe = t.tiefe_mm + UEBER
    s2 = ("koerper", schluessel, round(hoehe, 4))
    k = _holen(_TASCHEN, s2)
    if k is None:
        k = _merken(_TASCHEN, s2, cs.extrude(hoehe))
    else:
        statistik["taschen_treffer"] += 1
    return k.transform(_lage3(_lage(t), oben - t.tiefe_mm))


def _prisma(cs: m3.CrossSection, z0: float, z1: float) -> m3.Manifold:
    return cs.extrude(z1 - z0).translate((0.0, 0.0, z0))


def _polygon_cs(p) -> m3.CrossSection:
    p = np.asarray(p, dtype=float)
    return m3.CrossSection([p if _flaeche(p) > 0 else p[::-1]], m3.FillRule.Positive)


def _vereinigt(teile: list[m3.Manifold]) -> m3.Manifold:
    if not teile:
        return m3.Manifold()
    return teile[0] if len(teile) == 1 else m3.Manifold.batch_boolean(teile, m3.OpType.Add)


# Stufen (Formen, Zonen)

def _stufen(k: m3.Manifold, liste: list[em.Tasche], stufen: list[em.Stufe], oben: float,
            flaechen: dict[str, m3.CrossSection], scoops: dict[str, fs.FormScoopLage] | None = None,
            fuss_mm: float = g.FUSS_HOEHE_MM) -> m3.Manifold:
    """Stufen wie `einsatz._stufen_schneiden`, aber im Raum der Schnittkörper: `k` ist alles, was aus dem Bin fällt.
    Füllen heißt hier: aus `k` herausnehmen (der Sockel liegt im vollen Bin über dem Fuß). Rechtecke mit Scoop
    (Block 140) schneiden ohne dessen Füllkörper."""
    taschen = {t.platzierung.id: t for t in liste}
    tiefste = {t.platzierung.id: t.tiefe_mm for t in liste}
    unten_min = fuss_mm + 0.05             # flach (Block 146): über der Unterseite
    for rang in sorted({s.rang for s in stufen}):
        im_rang = [s for s in stufen if s.rang == rang and (s.tasche_id is None or s.tasche_id in taschen)]
        fuellen = []
        for s in im_rang:
            if s.tasche_id is not None and s.tiefe_mm < tiefste[s.tasche_id] - 1e-6:
                z0 = max(oben - tiefste[s.tasche_id] - ez.FUELLUNG_UNTER_BODEN_MM, unten_min)
                z1 = oben - s.tiefe_mm
                fuellen.append(_prisma(_polygon_cs(s.umriss) ^ flaechen[s.tasche_id], z0, z1))
        if fuellen:
            k = m3.Manifold.batch_boolean([k] + fuellen, m3.OpType.Subtract)
        schnitte = []
        for s in im_rang:
            if s.tiefe_mm < 0.01:
                continue
            cs = _polygon_cs(s.umriss)
            if s.nur_in_tasche:
                cs = cs ^ flaechen[s.tasche_id]
            schnitt = _prisma(cs, oben - s.tiefe_mm, oben + UEBER)
            if scoops and s.id in scoops:
                schnitt = schnitt - form_scoop_koerper(scoops[s.id], oben)
            schnitte.append(schnitt)
        if schnitte:
            k = m3.Manifold.batch_boolean([k] + schnitte, m3.OpType.Add)
        for s in im_rang:
            if s.tasche_id is not None:
                tiefste[s.tasche_id] = max(tiefste[s.tasche_id], s.tiefe_mm)
    return k


# Griffmulden

def mulde_koerper(m: em.Mulde, oben: float, tiefe: float, aufweitung: float = 0.0) -> m3.Manifold:
    """Muldenkörper wie `einsatz._muldenkoerper`: runder Boden, darüber senkrechte Wände bis über die Oberkante
    oder, flach, die Kugelkappe bis dorthin. Der Körper ist konvex und entsteht als Hülle aus Punkten auf den
    Kugeln um beide Achsenenden und dem Kreis der Oberkante."""
    r0 = em.muldenradius(m.breite_mm, tiefe)
    z_achse = oben - tiefe + r0
    r = r0 + aufweitung
    z_oben = oben + UEBER
    tief = z_achse < z_oben - 1e-3
    if tief:
        w_max = math.pi / 2
    else:
        w_max = math.acos(min(max((z_achse - z_oben) / r, -1.0), 1.0))
    n = _kreisteile(r)
    ringe = max(2, int(math.ceil(w_max / (2 * math.pi / n))) + 1)
    um = np.linspace(0, 2 * math.pi, n, endpoint=False)
    kreis = np.column_stack([np.cos(um), np.sin(um)])
    punkte = []
    enden = [m.a] if m.achslaenge_mm < 1e-3 else [m.a, m.b]
    for a in enden:
        a = np.asarray(a, dtype=float)
        punkte.append([[a[0], a[1], z_achse - r]])
        for w in np.linspace(0, w_max, ringe)[1:]:
            rho, z = r * math.sin(w), z_achse - r * math.cos(w)
            punkte.append(np.column_stack([a + rho * kreis, np.full(n, z)]))
        rand = r if tief else r * math.sin(w_max)
        punkte.append(np.column_stack([a + rand * kreis, np.full(n, z_oben)]))
    return m3.Manifold.hull_points(np.vstack(punkte))


def _mulden(liste: list[em.Tasche], mulden: list[em.Mulde], tiefen: list[float], oben: float,
            flaechen: dict[str, m3.CrossSection], warnungen: list[str]) -> list[m3.Manifold]:
    """Schnittkörper der Griffmulden samt Rundung wie `einsatz._muldenschnitte`, in den gebauten Tiefen
    (`einsatzmodell.mulden_tiefen`)."""
    umrisse = [_polygon_cs(em.mulde_umriss(m)) for m in mulden]
    # Gegenstücke wie `einsatzmodell._rundung`: Taschen, die die Mulde schneidet, und frühere Mulden
    gegen: list[list[str]] = []
    mulde_mulde = False
    for i, m in enumerate(mulden):
        ids = [t.platzierung.id for t in liste if (umrisse[i] ^ flaechen[t.platzierung.id]).area() > 1e-6]
        for j in range(i):
            if (umrisse[i] ^ umrisse[j]).area() > 1e-6:
                ids.append(mulden[j].id)
                mulde_mulde = True
        gegen.append(ids)
    rundung_flaechen = em.rundungsflaechen(liste, mulden) if mulde_mulde else [([], ids) for ids in gegen]
    waende = {m.id: t - em.muldenradius(m.breite_mm, t) for m, t in zip(mulden, tiefen)}
    waende |= {t.platzierung.id: t.tiefe_mm - ez.MULDE_ABSTAND_MM for t in liste}
    taschen = {t.platzierung.id: t for t in liste}
    stege = em.steg_abtrag(liste, mulden)
    ergebnis = []
    for m, tiefe, ids, (rundung, _), (steg, steg_ids) in zip(mulden, tiefen, gegen, rundung_flaechen, stege):
        teile = [mulde_koerper(m, oben, tiefe)]
        if steg:                    # schmaler Steg neben der Mulde: auf Länge der Rundung weg (Block 103)
            unten = oben - min(taschen[i].tiefe_mm for i in steg_ids) + ez.MULDE_ABSTAND_MM
            flaeche = m3.CrossSection.batch_boolean([_polygon_cs(p) for p in steg], m3.OpType.Add)
            teile.append(mulde_koerper(m, oben, tiefe, m.rundung_mm) ^ _prisma(flaeche, unten, oben + UEBER))
        an_taschen = [taschen[i] for i in ids if i in taschen]
        if m.rundung_mm > 0 and an_taschen:
            r = m.rundung_mm
            for t in an_taschen:
                flaeche = flaechen[t.platzierung.id]
                unten = oben - t.tiefe_mm + ez.MULDE_ABSTAND_MM
                for k in range(1, ez.RUNDUNG_STUFEN + 1):
                    d = r * k / ez.RUNDUNG_STUFEN
                    mitte = r * (k - 0.5) / ez.RUNDUNG_STUFEN
                    e = r - math.sqrt(max(r * r - (r - mitte) ** 2, 0.0))
                    if e < 0.02:
                        continue
                    band = _prisma(flaeche.offset(e, m3.JoinType.Round, 2.0, _kreisteile(e)), unten, oben + UEBER)
                    teile.append(mulde_koerper(m, oben, tiefe, d) ^ band)
        mulden_gegen = [i for i in ids if i not in taschen]
        wand = min([waende[m.id]] + [waende[i] for i in mulden_gegen]) if mulden_gegen else 0.0
        if rundung and mulden_gegen and wand > ez.MULDE_ABSTAND_MM:
            for p in rundung:
                teile.append(_prisma(_polygon_cs(p), oben - wand, oben + UEBER))
        ergebnis.append(_vereinigt(teile))
    return ergebnis


# Fase

class _Waende:
    """Ränder der Schnittkörper in tieferen Ebenen: eine Kante der Oberkante hat bis zur Tiefe d eine senkrechte
    Wand, wenn der Rand des Schnitts in der Tiefe d durch dieselben Punkte läuft (`kantenfase.wandtiefe` prüft
    dasselbe an den Flächen des B-Rep)."""

    def __init__(self, k: m3.Manifold, oben: float) -> None:
        self.k, self.oben = k, oben
        self.baeume: dict[float, object] = {}

    def baum(self, tiefe: float):
        from scipy.spatial import cKDTree
        schluessel = round(tiefe, 4)
        if schluessel not in self.baeume:
            punkte = []
            for p in self.k.slice(self.oben - tiefe).to_polygons():
                p = np.asarray(p, dtype=float)
                q = np.roll(p, -1, axis=0)
                n = np.maximum(np.ceil(np.linalg.norm(q - p, axis=1) / WAND_TOLERANZ_MM), 1).astype(int)
                start = np.repeat(p, n, axis=0)
                schritt = np.repeat((q - p) / n[:, None], n, axis=0)
                k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
                punkte.append(start + schritt * k[:, None])
            self.baeume[schluessel] = cKDTree(np.vstack(punkte)) if punkte else None
        return self.baeume[schluessel]

    def senkrecht(self, proben: np.ndarray, tiefe: float) -> np.ndarray:
        """Je Probe: liegt der Rand in dieser Tiefe senkrecht darunter (Abtastung WAND_TOLERANZ_MM, Abweichung
        höchstens zweimal so viel)?"""
        b = self.baum(tiefe)
        if b is None:
            return np.zeros(len(proben), bool)
        return b.query(proben)[0] <= 2 * WAND_TOLERANZ_MM

    def tiefen(self, stuecke: list[kf.Stueck], bis: float) -> np.ndarray:
        """Wandtiefe je Stück in Schritten von WAND_SCHRITT_MM bis höchstens `bis`. Zuerst wird `bis` selbst
        geprüft: senkrechte Wände (der Normalfall) brauchen so nur einen Schnitt."""
        proben, zu = [], []
        for i, s in enumerate(stuecke):
            for t in ((0.5, 0.1, 0.9) if s.laenge > 1.0 else (0.5,)):
                proben.append(s.punkt(t))
                zu.append(i)
        proben, zu = np.array(proben).reshape(-1, 2), np.array(zu, dtype=int)
        n = len(stuecke)

        def alle(tiefe: float, welche: np.ndarray) -> np.ndarray:
            maske = np.isin(zu, welche)
            gut = np.ones(n, bool)
            np.logical_and.at(gut, zu[maske], self.senkrecht(proben[maske], tiefe))
            return gut[welche]

        tiefe = np.zeros(n)
        alle_i = np.arange(n)
        voll = alle(bis, alle_i) if n else np.zeros(0, bool)
        tiefe[voll] = bis
        offen = alle_i[~voll]
        stand = 0.0
        while len(offen) and stand < bis - 1e-9:
            d = min(stand + WAND_SCHRITT_MM, bis)
            gut = alle(d, offen)
            tiefe[offen[gut]] = d
            offen = offen[gut]
            stand = d
        return tiefe


SCHLEIFE_GLATT_MM = 0.002       # Punkte so nah an der Geraden durch die Nachbarn fallen aus den Schleifen
SCHLEIFE_KURZ_MM = 0.05          # kürzere Strecken werden mit der Nachbarstrecke zusammengelegt


def _ohne_kurze(p: np.ndarray) -> np.ndarray:
    """Punkte, die näher als SCHLEIFE_KURZ_MM am vorigen behaltenen liegen, fallen weg. Winzige Strecken (Reste aus
    Offset und Schnitt) hätten eine zufällige Richtung, und ihr Keil stünde quer zur Kante."""
    behalten = [p[0]]
    for q in p[1:]:
        if np.linalg.norm(q - behalten[-1]) >= SCHLEIFE_KURZ_MM:
            behalten.append(q)
    while len(behalten) > 3 and np.linalg.norm(behalten[-1] - behalten[0]) < SCHLEIFE_KURZ_MM:
        behalten.pop()
    return np.array(behalten)


def _schleifen(region: m3.CrossSection) -> list[kf.Schleife]:
    """Ränder der ebenen Oberkante als Schleifen, Material links (Clipper: außen gegen, Löcher im Uhrzeigersinn)."""
    ergebnis = []
    for p in region.simplify(SCHLEIFE_GLATT_MM).to_polygons():
        p = _ohne_kurze(np.asarray(p, dtype=float))
        if len(p) < 3:
            continue
        n = len(p)
        stuecke = [kf.Stueck(p[i], p[(i + 1) % n]) for i in range(n) if np.linalg.norm(p[(i + 1) % n] - p[i]) > 1e-7]
        if stuecke:
            ergebnis.append(kf.Schleife(stuecke))
    return ergebnis


def _fase_netz(netz: kf._Netz) -> m3.Manifold:
    p = np.array(netz.punkte)
    d = np.array(netz.dreiecke)
    volumen = np.einsum("ij,ij->i", p[d[:, 0]], np.cross(p[d[:, 1]], p[d[:, 2]])).sum() / 6
    if volumen < 0:
        d = d[:, ::-1]
    m = manifold_aus_netz(p, d, verschweissen=False)
    if m.status() != m3.Error.NoError:
        m = manifold_aus_netz(p, d, verschweissen=True)
    if m.status() != m3.Error.NoError:
        raise ValueError(f"Fasennetz nicht dicht ({m.status()})")
    return m


def _fase(einsatz: em.Einsatz, liste: list[em.Tasche], mulden: list[em.Mulde], formen: list[em.FormImBin],
          stufen: list[em.Stufe], oben: float, k: m3.Manifold, oberkante: m3.CrossSection,
          warnungen: list[str]) -> list[m3.Manifold]:
    """Schnittkörper der Fase nach den Regeln von `kantenfase.fasen`."""
    with phase("oeffnungen"):
        oeffnungen = em.oeffnungen(einsatz, liste, mulden, formen)
    if not any(o.fase_mm > 0 for o in oeffnungen):
        return []
    with phase("schleifen"):
        alle = _schleifen(oberkante - k.slice(oben - 1e-3))
    sockel = em.sockel_umrisse(stufen)

    def auf_sockel(punkte: np.ndarray) -> np.ndarray:
        drin = np.zeros(len(punkte), bool)
        for u in sockel:
            drin |= em._abstaende(punkte, u, 1.0) > 0
        return drin

    with phase("zuordnung"):
        marken = []
        for schleife in alle:
            nummern = np.asarray(em.oeffnung_zuordnen(oeffnungen, np.array([st.neben(-kf._PROBE_MM)
                                                                             for st in schleife.stuecke])))
            if np.all(nummern < 0) or (sockel and np.mean(auf_sockel(schleife.proben(+1))) > 0.5):
                nummern = np.full(len(schleife.stuecke), -1)
            marken.append(nummern)
    waende = _Waende(k, oben)
    plaene = []
    with phase("wandtiefe"):
        for nummer in sorted({int(x) for nr in marken for x in nr if x >= 0}):
            fase = float(oeffnungen[nummer].fase_mm)
            if fase <= 0:
                continue
            eigene = [(s, nr) for s, nr in zip(alle, marken) if np.any(nr == nummer)]
            bis = fase + kf.FASE_UEBERSTAND_MM + 0.05
            begrenzt = None
            ohne = []
            for s, nr in eigene:
                weg = {i for i in range(len(s.stuecke)) if nr[i] != nummer}
                pruefen = [i for i in range(len(s.stuecke)) if i not in weg]
                for i, tiefe in zip(pruefen, waende.tiefen([s.stuecke[i] for i in pruefen], bis)):
                    if tiefe < min(kf.WAND_MIN_MM, bis - 1e-9):
                        weg.add(i)
                    elif tiefe < bis - 1e-9:
                        fase = min(fase, tiefe - kf.FASE_UEBERSTAND_MM - 0.05)
                        begrenzt = fase
                ohne.append(weg)
            if begrenzt is not None:
                warnungen.append(tx("befunde.koerper.fase_begrenzt", name=oeffnungen[nummer].name,
                                    fase=sprache.zahl(begrenzt, 1)))
            plaene.append(([s for s, _ in eigene], ohne, fase))
    schnitte = []
    with phase("netzaufbau"):
        for eigene, ohne, fase in plaene:
            for s, weg in zip(eigene, ohne):
                for netz in kf.schleifen_netze(s, oben, fase, weg):
                    schnitte.append(_fase_netz(netz))
    return schnitte


# Schrift und zweite Farbe

def _schrift_schluessel(x: em.BeschriftungImBin) -> tuple | None:
    """Was die Zeichen einer Beschriftung bestimmt (Text, Schrift, Größe; beim Code Inhalt und Kante), ohne Lage."""
    o = x.objekt
    try:
        if x.code:
            return ("code", o.inhalt(x.eintrag), float(o.kante))
        from .schrift import wirksame_schrift
        return ("text", o.text, min(max(float(o.hoehe_mm), em.TEXT_HOEHE_MIN_MM), em.TEXT_HOEHE_MAX_MM),
                wirksame_schrift(getattr(o, "schriftart", ""), getattr(o, "schriftdatei", "")))
    except Exception:                                    # noqa: BLE001 – dann eben ohne Zwischenspeicher
        return None


def _zeichen_lokal(x: em.BeschriftungImBin) -> list[list[np.ndarray]]:
    """Je Zeichen seine Umrisse als Polygone um den Ursprung, ungedreht, außen gegen den Uhrzeigersinn, Löcher im
    Uhrzeigersinn. Gemerkt je Text, Schrift und Größe: Verschieben und Drehen tastet nicht neu ab."""
    schluessel = _schrift_schluessel(x)
    gemerkt = _holen(_SCHRIFT, schluessel) if schluessel is not None else None
    if gemerkt is not None:
        statistik["schrift_treffer"] += 1
        return gemerkt
    statistik["schrift_neu"] += 1
    zeichen = []
    for z in x.satz.zeichen:
        polygone = []
        for kontur in z.konturen:
            q = np.asarray(kontur.punkte(SCHRIFT_SCHRITT_MM), dtype=float)
            if len(q) < 3:
                continue
            if (_flaeche(q) > 0) == kontur.loch:
                q = q[::-1]
            polygone.append(q)
        zeichen.append(polygone)
    return _merken(_SCHRIFT, schluessel, zeichen) if schluessel is not None else zeichen


def _zeichen_querschnitt(x: em.BeschriftungImBin, alle: bool = False) -> m3.CrossSection | None:
    """Umrisse aller Zeichen auf der Ebene (`alle`: auch daneben, für das Label): außen gegen den Uhrzeigersinn, Löcher
    im Uhrzeigersinn, Füllregel „nicht null“ (überlappende Umrisse eines Zeichens bleiben gefüllt). Gedreht um die
    Mitte wie `schrift.transformieren`, nie gespiegelt."""
    r = math.radians(x.drehung_grad)
    c, s = math.cos(r), math.sin(r)
    dreh = np.array([[c, s], [-s, c]])                  # Zeilenvektoren: p @ dreh dreht gegen den Uhrzeigersinn
    mitte = np.asarray(x.mitte, dtype=float)
    polygone = []
    zeichen = _zeichen_lokal(x)
    for polys, auf in zip(zeichen, (True,) * len(zeichen) if alle else x.auf_ebene):
        if not auf:
            continue
        polygone += [q @ dreh + mitte for q in polys]
    return m3.CrossSection(polygone, m3.FillRule.NonZero) if polygone else None


def _schrift_prisma(x: em.BeschriftungImBin, z0: float, z1: float) -> list[m3.Manifold]:
    cs = _zeichen_querschnitt(x)
    return [] if cs is None else [_prisma(cs, z0, z1)]


# Werkzeuglinie (Block 144): Band im farbigen Taschenboden, für beide Geometriekerne, die Draufsicht und die Zeichnung

def _linie_innen(t: em.Tasche) -> m3.CrossSection:
    """Innenfläche I des Bands (`_linie_rahmen`) im Rahmen des Werkzeugs, gemerkt; leer ohne Platz."""
    k = t.eintrag.linie.kontur
    a, b = t.linie_abstand_mm, t.linie_breite_mm
    schluessel = ("linie_innen", _konturschluessel(k), round(a, 4), round(b, 4))
    cs = _holen(_TASCHEN, schluessel)
    if cs is not None:
        return cs
    punkte = kontur_polygon(k)
    if len(punkte) < 3:
        return _merken(_TASCHEN, schluessel, m3.CrossSection())
    if _flaeche(punkte) < 0:
        punkte = punkte[::-1]
    linie = m3.CrossSection([punkte], m3.FillRule.Positive)
    innen = linie.offset(-(a + 1.5 * b), m3.JoinType.Round, 2.0, _kreisteile(a + 1.5 * b))
    if innen.is_empty():
        return _merken(_TASCHEN, schluessel, m3.CrossSection())
    return _merken(_TASCHEN, schluessel, innen.offset(0.5 * b, m3.JoinType.Round, 2.0, _kreisteile(0.5 * b)))


def _linie_rahmen(t: em.Tasche) -> m3.CrossSection:
    """Band der Linienebene im Rahmen des Werkzeugs, ohne Zuschnitt, gemerkt. Mit a = Abstand, b = Breite ist
    I = (Linie ⊖ (a + 1,5 b)) ⊕ 0,5 b (Linie um a + b eingezogen und mit Radius b/2 geöffnet) und das Band
    (I ⊕ b) − I: überall genau b breit, außen höchstens a innerhalb der Linie. Es fehlt dort, wo das Teil schmaler
    ist als 2a + 3b, also wo zwischen den beiden Seiten weniger als b Farbe bliebe (Variante i: keine Mittellinie,
    kein Vollfüllen, keine zwei Bänder mit schmalerer Lücke als ein Band)."""
    k = t.eintrag.linie.kontur
    a, b = t.linie_abstand_mm, t.linie_breite_mm
    schluessel = ("linie", _konturschluessel(k), round(a, 4), round(b, 4))
    cs = _holen(_TASCHEN, schluessel)
    if cs is not None:
        return cs
    innen = _linie_innen(t)
    if innen.is_empty():
        return _merken(_TASCHEN, schluessel, m3.CrossSection())
    band = innen.offset(b, m3.JoinType.Round, 2.0, _kreisteile(b)) - innen
    return _merken(_TASCHEN, schluessel, band)


def _teilen(regionen: list, maske: m3.CrossSection, neu) -> list:
    """Regionen (Querschnitt, Werte …) an der Maske teilen; der Teil innen bekommt `neu(werte)`."""
    ergebnis = []
    for cs, *werte in regionen:
        innen = cs ^ maske
        if innen.area() < 1e-6:
            ergebnis.append((cs, *werte))
            continue
        aussen = cs - maske
        if aussen.area() >= 1e-6:
            ergebnis.append((aussen, *werte))
        ergebnis.append((innen, *neu(*werte)))
    return ergebnis


def farbboeden(einsatz: em.Einsatz, t: em.Tasche, liste: list[em.Tasche], stufen: list[em.Stufe],
               flaechen: dict[str, m3.CrossSection] | None = None) -> list[tuple[float, m3.CrossSection]]:
    """Farbige Böden in der Fläche der Tasche `t` je Bodentiefe (Block 144) als [(Tiefe ab Oberkante, Fläche)]: das
    2D-Gegenstück zu `einsatzmodell.boden_tiefe` und `einsatzmodell.farbig_an` und damit zu dem, was die Kerne als
    Farbschicht bauen. Tiefere fremde Taschen und die Rampen von Scoops fallen heraus; Zonen und Formen in der Tasche
    bringen ihre eigene Bodenhöhe mit, ob tiefer oder erhöhend."""
    flaechen = flaechen if flaechen is not None else {}

    def flaeche(u: em.Tasche) -> m3.CrossSection:
        if u.platzierung.id not in flaechen:
            flaechen[u.platzierung.id] = tasche_querschnitt(u)
        return flaechen[u.platzierung.id]

    nach_id = {u.platzierung.id: u for u in liste}
    dicke = max(einsatz.farbschicht_mm, 0.1)
    werte = em.farbwerte(einsatz)
    f = flaeche(t)
    tiefer = [flaeche(u) for u in liste if u is not t and u.tiefe_mm > t.tiefe_mm + 1e-6]
    if tiefer:
        f = f - m3.CrossSection.batch_boolean(tiefer, m3.OpType.Add)

    def stufe_flaeche(s: em.Stufe) -> m3.CrossSection | None:
        u = _polygon_cs(s.umriss)
        if s.nur_in_tasche:
            eigene = nach_id.get(s.tasche_id)
            if eigene is None:
                return None
            u = u ^ flaeche(eigene)
        return u

    # Bodentiefe wie `boden_tiefe`: je Rang ersetzen Stufen der eigenen Tasche die Tiefe (die tiefste gewinnt),
    # fremde schneiden nur tiefer
    regionen = [(f, t.tiefe_mm)]
    for rang in sorted({s.rang for s in stufen}):
        im_rang = [s for s in stufen if s.rang == rang]
        for s in sorted((s for s in im_rang if s.tasche_id == t.platzierung.id), key=lambda s: s.tiefe_mm):
            u = stufe_flaeche(s)
            if u is not None:
                regionen = _teilen(regionen, u, lambda _d, s=s: (s.tiefe_mm,))
        for s in (s for s in im_rang if s.tasche_id != t.platzierung.id):
            u = stufe_flaeche(s)
            if u is not None:
                regionen = _teilen(regionen, u, lambda d, s=s: (max(d, s.tiefe_mm),))
    # Farbe wie `farbig_an`: der Reihe nach färbt jedes Element, dessen Boden nah an der wirksamen Tiefe liegt
    regionen = [(cs, d, abs(d - t.tiefe_mm) < dicke and werte.get(t.platzierung.id, True)) for cs, d in regionen]
    for s in em.stufen_farbfolge(stufen):
        u = stufe_flaeche(s)
        if u is None:
            continue
        an = werte.get(s.id, False)
        nah = [r for r in regionen if abs(r[1] - s.tiefe_mm) < dicke]
        fern = [r for r in regionen if abs(r[1] - s.tiefe_mm) >= dicke]
        regionen = fern + _teilen(nah, u, lambda d, _f, an=an: (d, an))
    rampen = [_polygon_cs(x.grundriss) for x in fs.rampen(einsatz, [s.form for s in stufen if s.form is not None])]
    rampe = m3.CrossSection.batch_boolean(rampen, m3.OpType.Add) if rampen else None
    je_tiefe: dict[float, list[m3.CrossSection]] = {}
    for cs, d, farbig in regionen:
        if farbig:
            je_tiefe.setdefault(round(d, 6), []).append(cs)
    ergebnis = []
    for d, teile in sorted(je_tiefe.items()):
        cs = teile[0] if len(teile) == 1 else m3.CrossSection.batch_boolean(teile, m3.OpType.Add)
        if rampe is not None:
            cs = cs - rampe
        if cs.area() >= 1e-6:
            ergebnis.append((d, cs))
    return ergebnis


def _ausdehnung(cs: m3.CrossSection) -> float:
    """Größte Ausdehnung eines Stücks: größter Abstand zweier Punkte seiner Hülle."""
    punkte = [np.asarray(q, dtype=float) for q in cs.hull().to_polygons() if len(q)]
    if not punkte:
        return 0.0
    p = np.vstack(punkte)
    d = p[:, None, :] - p[None, :, :]
    return float(np.sqrt((d ** 2).sum(axis=2)).max())


def linien_teile(einsatz: em.Einsatz, liste: list[em.Tasche], stufen: list[em.Stufe] | None = None,
                 schilder: list | None = None, flaechen: dict[str, m3.CrossSection] | None = None
                 ) -> dict[str, list[tuple[float, m3.CrossSection]]]:
    """Bänder der Werkzeuglinie je Platzierung und farbiger Bodentiefe (Block 144) als [(Tiefe, Band)], in
    Koordinaten des Bins; nur Taschen mit wirksamer Linie (`einsatzmodell.linie_wirksam`), leere fehlen.

    Band im Rahmen des Werkzeugs (`_linie_rahmen`), in den Bin gelegt wie die Tasche, beschnitten auf alle farbigen
    Böden in ihrer Fläche (`farbboeden`), ohne die Rahmen aller Beschriftungen in einem Boden samt
    LINIE_TEXT_RAND_MM (Text gewinnt), ohne Reststücke, deren größte Ausdehnung unter LINIE_REST_MM liegt; erst dann
    nach Bodenhöhen geteilt. Die Kerne sparen jedes Teil ab seinem eigenen Boden aus. `schilder`: aufgelöste Beschriftungen; None löst sie
    selbst auf."""
    kandidaten = [t for t in liste if em.linie_wirksam(einsatz, t)]
    if not kandidaten:
        return {}
    if stufen is None:
        stufen = em.stufen(einsatz, liste)
    if schilder is None:
        schilder = em.beschriftungen_aufloesen(einsatz, liste, stufen, em.mulden_aufloesen(einsatz, liste))
    rand = em.LINIE_TEXT_RAND_MM + (em.LABEL_RAND_MM if einsatz.label_separat else 0.0)
    texte = [_polygon_cs(x.umriss(rand)) for x in schilder if x.ebene_mm is not None and not x.oberflaeche]
    text = m3.CrossSection.batch_boolean(texte, m3.OpType.Add) if texte else None
    flaechen = {} if flaechen is None else flaechen
    ergebnis = {}
    for t in kandidaten:
        band = _linie_rahmen(t)
        if band.is_empty():
            continue
        boeden = farbboeden(einsatz, t, liste, stufen, flaechen)
        if not boeden:
            continue
        farbig = boeden[0][1] if len(boeden) == 1 else m3.CrossSection.batch_boolean([cs for _d, cs in boeden],
                                                                                      m3.OpType.Add)
        band = band.transform(_lage(t)) ^ farbig
        if text is not None:
            band = band - text
        # Reststücke auf dem ganzen Band, erst danach nach Bodenhöhen teilen: an Zonengrenzen keine Lücke
        stuecke = [x for x in band.decompose() if _ausdehnung(x) >= em.LINIE_REST_MM]
        if not stuecke:
            continue
        band = stuecke[0] if len(stuecke) == 1 else m3.CrossSection.batch_boolean(stuecke, m3.OpType.Add)
        teile = [(tiefe, band ^ boden) for tiefe, boden in boeden] if len(boeden) > 1 else [(boeden[0][0], band)]
        teile = [(d, cs) for d, cs in teile if cs.area() >= 1e-6]
        if teile:
            ergebnis[t.platzierung.id] = teile
    return ergebnis


def baender_vereint(teile: dict[str, list[tuple[float, m3.CrossSection]]]) -> dict[str, m3.CrossSection]:
    """Teile je Bodentiefe (`linien_teile`) zu einem Band je Platzierung vereinigt."""
    return {k: (v[0][1] if len(v) == 1 else m3.CrossSection.batch_boolean([cs for _d, cs in v], m3.OpType.Add))
            for k, v in teile.items()}


def linien_baender(einsatz: em.Einsatz, liste: list[em.Tasche], stufen: list[em.Stufe] | None = None,
                   schilder: list | None = None, flaechen: dict[str, m3.CrossSection] | None = None
                   ) -> dict[str, m3.CrossSection]:
    """Fertiges Band der Werkzeuglinie je Platzierung über alle Bodenhöhen (`linien_teile`), für Draufsicht
    und Zeichnung."""
    return baender_vereint(linien_teile(einsatz, liste, stufen, schilder, flaechen))


def linien_prismen(einsatz: em.Einsatz, teile: dict[str, list[tuple[float, m3.CrossSection]]], oben: float
                   ) -> list[m3.Manifold]:
    """Aussparungen der Bänder aus der Farbschicht wie bei Schrift im farbigen Boden: je Teil von seinem Boden eine
    Schichtdicke und etwas mehr nach unten, nach oben über das Band der Farbschicht hinaus
    (`einsatz.AUSSPARUNG_UEBER_MM`): Keile der Schicht an Taschenwänden decken das Band sonst stellenweise zu."""
    dicke = max(einsatz.farbschicht_mm, 0.1)
    prismen = []
    for liste_teile in teile.values():
        for tiefe, band in liste_teile:
            z = oben - tiefe
            prismen.append(_prisma(band, z - dicke - ez.FARBE_UNTER_SCHICHT_MM - ez.UEBER_EBENE_MM,
                                   z + ez.AUSSPARUNG_UEBER_MM))
    return prismen


def linien_polygone(band: m3.CrossSection) -> list[np.ndarray]:
    """Umrisse eines Bands als Polygone (Außen und Löcher, für Draufsicht und Zeichnung)."""
    return [np.asarray(q, dtype=float) for q in band.to_polygons() if len(q) >= 3]


LINIE_MITTE_SCHRITT_MM = 0.2     # Abtastung der Mittellinie beim Zuschnitt auf das fertige Band


def _innen_maske(punkte: np.ndarray, polygone: list[np.ndarray]) -> np.ndarray:
    """Punkte (N, 2) innerhalb der Polygone nach der Gerade-ungerade-Regel (Außen und Löcher)."""
    innen = np.zeros(len(punkte), bool)
    for q in polygone:
        lo, hi = q.min(axis=0), q.max(axis=0)
        idx = np.flatnonzero(np.all((punkte >= lo) & (punkte <= hi), axis=1))
        if not len(idx):
            continue
        x, y = punkte[idx, 0][:, None], punkte[idx, 1][:, None]
        a, b = q, np.roll(q, -1, axis=0)
        ax, ay, bx, by = a[:, 0][None, :], a[:, 1][None, :], b[:, 0][None, :], b[:, 1][None, :]
        quert = (ay > y) != (by > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xs = ax + (y - ay) * (bx - ax) / (by - ay)
        innen[idx] ^= (np.count_nonzero(quert & (x < xs), axis=1) % 2).astype(bool)
    return innen


def _abtasten(ring: np.ndarray, schritt: float) -> np.ndarray:
    """Geschlossenen Ring in Schritten von höchstens `schritt` abtasten (ohne doppelten Endpunkt)."""
    teile = []
    for a, b in zip(ring, np.roll(ring, -1, axis=0)):
        n = max(1, int(math.ceil(float(np.hypot(*(b - a))) / schritt)))
        teile.append(a + (b - a) * (np.arange(n)[:, None] / n))
    return np.vstack(teile)


def linien_mittellinien(liste: list[em.Tasche], baender: dict[str, m3.CrossSection]) -> dict[str, list[np.ndarray]]:
    """Mittellinie jedes fertigen Bands (`linien_baender`) als Linienzüge im Bin, für die Draufsicht (Block 144f):
    der Rand von I ⊕ b/2 (`_linie_innen`), auf das Band zugeschnitten. Wo Text, Farbboden oder Reststückfilter das
    Band unterbrechen, endet auch die Linie; ein geschlossener Zug wiederholt seinen ersten Punkt am Ende."""
    ergebnis = {}
    for t in liste:
        band = baender.get(t.platzierung.id)
        if band is None or band.is_empty():
            continue
        b = t.linie_breite_mm
        lage = _lage(t)
        mitte = _linie_innen(t).offset(0.5 * b, m3.JoinType.Round, 2.0, _kreisteile(0.5 * b)).transform(lage)
        # Die Mittellinie liegt im ungeschnittenen Band; geprüft wird nur gegen das, was der Zuschnitt wegnahm
        weg = _linie_rahmen(t).transform(lage) - band
        weg = [q for q in linien_polygone(weg)] if weg.area() > 1e-6 else []
        zuege = []
        for ring in mitte.to_polygons():
            ring = np.asarray(ring, dtype=float)
            if len(ring) < 2:
                continue
            if not weg:
                zuege.append(np.vstack([ring, ring[:1]]))
                continue
            p = _abtasten(ring, LINIE_MITTE_SCHRITT_MM)
            drin = ~_innen_maske(0.5 * (p + np.roll(p, -1, axis=0)), weg)          # Stück i: p[i] → p[i + 1]
            if drin.all():
                zuege.append(np.vstack([p, p[:1]]))
                continue
            if not drin.any():
                continue
            start = int(np.flatnonzero(~drin)[0]) + 1                        # Ring an einer Lücke aufschneiden
            p, drin = np.roll(p, -start, axis=0), np.roll(drin, -start)
            p = np.vstack([p, p[:1]])
            i = 0
            while i < len(drin):
                if not drin[i]:
                    i += 1
                    continue
                j = i
                while j < len(drin) and drin[j]:
                    j += 1
                zuege.append(p[i:j + 1])
                i = j
        if zuege:
            ergebnis[t.platzierung.id] = zuege
    return ergebnis


def _farbbereich(einsatz, liste, stufen, oben, dicke, flaechen) -> tuple[m3.Manifold | None, m3.CrossSection]:
    """Wie `einsatz._farbbereich`: Bänder unter den Böden, der Reihe nach dazu oder weg; dazu die belegte Fläche."""
    werte = em.farbwerte(einsatz)
    belegt = []
    bereich = None

    def band(cs, z_boden):
        return _prisma(cs, z_boden - dicke - ez.BAND_ZUGABE_MM, z_boden + ez.BAND_ZUGABE_MM)

    def malen(koerper, an):
        nonlocal bereich
        if an:
            bereich = koerper if bereich is None else bereich + koerper
        elif bereich is not None:
            bereich = bereich - koerper

    for t in liste:
        f = flaechen[t.platzierung.id]
        belegt.append(f)
        malen(band(f, oben - t.tiefe_mm), werte.get(t.platzierung.id, True))
    for s in em.stufen_farbfolge(stufen):
        f = _polygon_cs(s.umriss)
        belegt.append(f)
        an = werte.get(s.id, False)
        if s.tiefe_mm < 0.01 or (not an and bereich is None):
            continue
        if s.nur_in_tasche and s.tasche_id in flaechen:
            f = f ^ flaechen[s.tasche_id]
        malen(band(f, oben - s.tiefe_mm), an)
    # nicht unter der Rampe eines Rechtecks mit Scoop (Block 140), wie `einsatz._farbbereich`
    rampen = [_prisma(_polygon_cs(x.grundriss), em.fuss_mm(einsatz), oben + 1.0)
              for x in fs.rampen(einsatz, [s.form for s in stufen if s.form is not None])]
    if rampen and bereich is not None:
        bereich = bereich - _vereinigt(rampen)
    gesamt = m3.CrossSection.batch_boolean(belegt, m3.OpType.Add) if belegt else m3.CrossSection()
    return bereich, gesamt


def _farbschicht(einsatz, liste, schale, roh, bin_m, k_ohne_mulden, mulden, tiefen, stufen, flaechen,
                 warnungen) -> m3.Manifold | None:
    """Wie `einsatz.farbschicht`; der Hohlraum ohne Fase und ohne Mulden ist hier Bin ∩ Schnittkörper der Taschen
    und Stufen, ohne zweiten Bau des Kerns."""
    if einsatz.faecher is not None:
        return faecher_farbschicht(einsatz, roh)
    oben = schale.oberkante_mm
    dicke = max(einsatz.farbschicht_mm, 0.1)
    bereich, belegt = _farbbereich(einsatz, liste, stufen, oben, dicke, flaechen)
    teile = []
    werte = em.farbwerte(einsatz)
    for m, tiefe in zip(mulden, tiefen):
        if not werte.get(m.id, False):
            continue
        schicht = roh ^ mulde_koerper(m, oben, tiefe).translate((0.0, 0.0, -dicke))
        if not belegt.is_empty():
            schicht = schicht - _prisma(belegt, em.fuss_mm(einsatz), oben + 2.0)
        if schicht.volume() > 1e-6:
            teile.append(schicht)
    if bereich is not None and bereich.volume() > 1e-6:
        hohl = bin_m ^ k_ohne_mulden
        if hohl.volume() > 1e-6:
            schicht = m3.Manifold.batch_boolean([roh, hohl.translate((0.0, 0.0, -dicke)), bereich],
                                                m3.OpType.Intersect)
            if schicht.volume() > 1e-6:
                teile.insert(0, schicht)
    if not teile:
        return None
    schicht = _vereinigt(teile)
    return schicht if schicht.volume() > 1e-6 else None


def _zweifarbig(einsatz, liste, schale, roh, schilder, schicht, stufen, mulden_liste, linien=()
                ) -> tuple[m3.Manifold | None, m3.Manifold | None]:
    """Wie `einsatz._zweifarbig`, mit der fertigen Farbschicht. `linien`: Prismen der Werkzeuglinie
    (`linien_prismen`, Block 144), aus der Farbschicht ausgespart wie Schrift im farbigen Boden."""
    fuellungen, schnitte, aussparungen, erhaben_grund, erhaben_farbe = [], [], [], [], []
    gefuellt = einsatz.schrift == em.SCHRIFT_ZWEIFARBIG
    h = em.schrift_hoehe(einsatz)
    for x in schilder:
        if x.ebene_mm is None:
            continue
        z = ez._ebene_z(x, schale)
        im_farbboden = False
        if schicht is not None and not x.oberflaeche:
            im_farbboden = bool(em.farbig_an(einsatz, [x.mitte], liste, stufen, mulden_liste)[0])
        if einsatz.erhaben:
            if einsatz.schrift_farbig:
                erhaben_farbe += _schrift_prisma(x, z - (ez.IN_GRUND_MM if im_farbboden else 0.0), z + h)
            else:
                erhaben_grund += _schrift_prisma(x, z - (0.0 if im_farbboden else ez.IN_GRUND_MM), z + h)
            continue
        if im_farbboden:
            dicke = max(einsatz.farbschicht_mm, 0.1)
            aussparungen += _schrift_prisma(x, z - dicke - ez.FARBE_UNTER_SCHICHT_MM - ez.UEBER_EBENE_MM,
                                            z + ez.AUSSPARUNG_UEBER_MM)
            continue
        tiefe = ez._schrift_tiefe(einsatz, z, einsatz.schrift_tiefe_mm, x)
        if tiefe <= 0.01:
            continue
        schnitte += _schrift_prisma(x, z - tiefe, z + ez.UEBER_EBENE_MM)
        if gefuellt:
            fuellungen += _schrift_prisma(x, z - tiefe, z)
    if schicht is not None:
        aussparungen += list(linien)
    if schicht is not None and aussparungen:
        schicht = m3.Manifold.batch_boolean([schicht] + aussparungen, m3.OpType.Subtract)
    abzug = schnitte + ([schicht] if schicht is not None else [])
    grund = m3.Manifold.batch_boolean([roh] + abzug, m3.OpType.Subtract) if abzug else roh
    if erhaben_grund:
        grund = m3.Manifold.batch_boolean([grund] + erhaben_grund, m3.OpType.Add)
    farbteile = ([schicht] if schicht is not None else []) + fuellungen + erhaben_farbe
    if not farbteile:
        return None, None
    return grund, _vereinigt(farbteile)


# Einfarbige Beschriftung

def _schrift_schnitte(einsatz, schilder, schale) -> list[m3.Manifold]:
    schnitte = []
    for x in schilder:
        if x.ebene_mm is None:
            continue
        z = ez._ebene_z(x, schale)
        tiefe = ez._schrift_tiefe(einsatz, z, einsatz.schrift_tiefe_mm, x)
        if tiefe > 0.01:
            schnitte += _schrift_prisma(x, z - tiefe, z + ez.UEBER_EBENE_MM)
    return schnitte


def _einfarbig(roh: m3.Manifold, schilder, schale, einsatz, warnungen) -> m3.Manifold:
    """Wie `einsatz._einfarbig`: alle Beschriftungen vertieft geschnitten oder, erhaben, angesetzt. Zweifarbig gefüllt
    ist einfarbig vertieft."""
    if not schilder:
        return roh
    try:
        if einsatz.erhaben:
            h = em.schrift_hoehe(einsatz)
            teile = [p for x in schilder if x.ebene_mm is not None
                     for p in _schrift_prisma(x, ez._ebene_z(x, schale) - ez.IN_GRUND_MM, ez._ebene_z(x, schale) + h)]
            return m3.Manifold.batch_boolean([roh] + teile, m3.OpType.Add) if teile else roh
        schnitte = _schrift_schnitte(einsatz, schilder, schale)
        return m3.Manifold.batch_boolean([roh] + schnitte, m3.OpType.Subtract) if schnitte else roh
    except Exception as fehler:                          # noqa: BLE001
        warnungen.append(tx("befunde.koerper.beschriftung_ansetzen" if einsatz.erhaben else
                            "befunde.koerper.beschriftung_schneiden", fehler=fehler))
        return roh


# Fächer (Block 88)

def _faecher_querschnitt(einsatz: em.Einsatz) -> tuple[m3.CrossSection, m3.CrossSection]:
    """Innenraum eines Bins mit Fächern als Querschnitt (`faecher.innenraum`, mit Überstand verschoben, Block 127),
    einmal ganz und einmal ohne die Trennwände samt ihren Zwickeln (Block 140)."""
    innen = fc.innenraum(einsatz)
    b, t = innen.breite, innen.tiefe
    r = fc.eckradius_mm()
    raum = m3.CrossSection.square((b - 2 * r, t - 2 * r), True).offset(r, m3.JoinType.Round,
                                                                      circular_segments=_kreisteile(r))
    raum = raum.translate(((innen.x0 + innen.x1) / 2, (innen.y0 + innen.y1) / 2))
    waende = [m3.CrossSection.square((w.x1 - w.x0, w.y1 - w.y0)).translate((w.x0, w.y0))
              for w in fc.fachwaende(einsatz, UEBER)]
    waende += [zwickel_querschnitt(z) for z in fc.zwickel(einsatz)]       # Radius an den Stößen (Block 140)
    ohne = raum - m3.CrossSection.batch_boolean(waende, m3.OpType.Add) if waende else raum
    return raum, ohne


def zwickel_querschnitt(z: fc.Zwickel) -> m3.CrossSection:
    """Zwickel an einem Stoß der Trennwände (Block 140) wie `gridfinity.innenraum_koerper`: Quadrat (etwas in die
    Wände verlängert) minus Kreis; Ecken des Kreises genau an den Berührpunkten mit den Wandflächen."""
    q = z.rechteck(fc.ZWICKEL_UEBER_MM)
    n = 4 * math.ceil(_kreisteile(z.radius_mm) / 4)
    quadrat = m3.CrossSection.square((q.x1 - q.x0, q.y1 - q.y0)).translate((q.x0, q.y0))
    return quadrat - m3.CrossSection.circle(z.radius_mm, n).translate(z.mitte)


def fach_form_querschnitt(f: em.FormImBin) -> m3.CrossSection:
    """Umriss einer Form im Fach (Block 136), wie die Stufen als Polygon."""
    return _polygon_cs(f.umriss())


def fach_form_koerper(einsatz: em.Einsatz, f: em.FormImBin, oben: float, formen=()) -> m3.Manifold:
    """Schnitt einer vertieften bzw. Körper einer erhöhenden Form im Fach (`faecher_elemente.form_hoehen`); ein
    Rechteck mit Scoop (Block 140) schneidet ohne dessen Füllkörper."""
    k = _prisma(fach_form_querschnitt(f), *fe.form_hoehen(einsatz, f, oben, formen))
    x = fs.lage(f) if not f.erhoehend and f.form.scoop is not None else None
    if x is not None and x.wirksam:
        k = k - form_scoop_koerper(x, oben)
    return k


def faecher_farbschicht(einsatz: em.Einsatz, roh: m3.Manifold) -> m3.Manifold | None:
    """Farbschicht unter dem ganzen Fachboden wie `einsatz.faecher_farbschicht` (S27b, Block 127). Formen im Fach
    (Block 136): erhöhende und vertiefte ohne „Farbiger Boden“ nehmen ihre Fläche heraus, vertiefte mit bekommen die
    Schicht unter ihrem Boden; nicht unter der Rampe eines Scoops (Block 136, `faecher.farbschicht_ohne`)."""
    z0, z1 = fc.farbschicht_z(einsatz)
    flaeche = _faecher_querschnitt(einsatz)[1]
    formen = em.fach_formen_gebaut(einsatz, [])
    ohne = [fach_form_querschnitt(f) for f in formen if fe.farbschicht_ohne(f)]
    ohne += [m3.CrossSection.square((r.x1 - r.x0, r.y1 - r.y0)).translate((r.x0, r.y0))
             for r in fc.farbschicht_ohne(einsatz)]
    # nicht unter der Rampe eines Rechtecks mit Scoop (Block 140), auch nicht auf Höhe des Fachbodens
    rampen = fs.nach_form(einsatz, formen)
    ohne += [_polygon_cs(x.grundriss) for x in rampen.values()]
    if ohne:
        flaeche = flaeche - m3.CrossSection.batch_boolean(ohne, m3.OpType.Add)
    teile = [roh ^ _prisma(flaeche, z0, z1)]
    if formen:
        oben = em.schale(einsatz, []).oberkante_mm
        dicke = z1 - z0
        # ein Sockel in der Vertiefung bleibt bis zum Fuß in der Grundfarbe (Block 136, Merge)
        sockel = [f for f in formen if f.erhoehend]
        for f in formen:
            if not fe.farbschicht_ohne(f):
                b = oben - f.tiefe_mm
                cs = fach_form_querschnitt(f)
                darin = [fach_form_querschnitt(s) for s in sockel if fe.ueberlappt(s.umriss(), f.umriss())]
                if f.id in rampen:
                    darin.append(_polygon_cs(rampen[f.id].grundriss))
                if darin:
                    cs = cs - m3.CrossSection.batch_boolean(darin, m3.OpType.Add)
                teile.append(roh ^ _prisma(cs, b - dicke, b + fe.FARBE_UEBER_BODEN_MM))
    schicht = _vereinigt([t for t in teile if t.volume() > 1e-9])
    return schicht if schicht.volume() > 1e-6 else None


def faecher_raum(einsatz: em.Einsatz, schale: g.Schale, oberkante: m3.CrossSection) -> m3.Manifold:
    """Schneidender Körper des Innenraums mit Fächern wie `einsatz.faecher_raum`. Mit Lippe endet der Innenraum
    genau an der Wandoberkante (darüber sitzt der Fuß der Lippe); damit dort keine deckungsgleiche Fläche bleibt,
    reicht er innerhalb der ebenen Oberkante (`oberkante`, ohne Fuß der Lippe) etwas darüber."""
    raum, ohne = _faecher_querschnitt(einsatz)
    boden, oben = fc.boden_z(einsatz), schale.oberkante_mm
    if not schale.lippe:
        ergebnis = _prisma(ohne, boden, oben + UEBER)
    else:
        wand_oben = fc.wandhoehe_mm(einsatz, oben)
        teile = [_prisma(ohne, boden, oben), _prisma(raum, wand_oben, oben),
                 _prisma(raum ^ oberkante, oben - 0.1, oben + UEBER)]
        ergebnis = m3.Manifold.batch_boolean(teile, m3.OpType.Add)
    scoops = scoop_koerper(einsatz)
    return ergebnis - scoops if scoops is not None else ergebnis


def scoop_koerper(einsatz: em.Einsatz) -> m3.Manifold | None:
    """Füllkörper der gebauten Scoops (Block 136, `faecher.scoops_wirksam`) wie `einsatz.scoop_koerper`: je Scoop ein
    Quader über den Grundriss `koerper`, vom Fachboden (etwas darunter) bis Radius hoch, minus dem Zylinder mit dem
    Radius, dessen Achse Radius vor der Wandfläche und Radius über dem Boden entlang der Wand läuft. Vom Innenraum
    abgezogen bleibt die Hohlkehle stehen, mit dem Eckradius des Innenraums verschnitten. None ohne Scoop."""
    boden = fc.boden_z(einsatz)
    teile = [scoop_fuellkoerper(s.koerper, s.wand, s.radius_mm, s.wandflaeche, boden)
             for s in fc.scoops_wirksam(einsatz)]
    return m3.Manifold.batch_boolean(teile, m3.OpType.Add) if teile else None


def scoop_fuellkoerper(k, wand: str, r: float, wandflaeche: float, boden: float, hoehe: float | None = None,
                       mitte: tuple[float, float] | None = None, drehung_grad: float = 0.0) -> m3.Manifold:
    """Füllkörper eines Scoops wie `einsatz.scoop_fuellkoerper` (Block 136, allgemein seit Block 140): Quader über
    `k` minus Zylinder entlang der Wand, mit `mitte` aus lokalen Koordinaten gedreht und verschoben."""
    unten = fc.SCOOP_UEBER_MM
    h = r if hoehe is None else hoehe
    quader = m3.Manifold.cube((k.x1 - k.x0, k.y1 - k.y0, h + unten)).translate((k.x0, k.y0, boden - unten))
    n = 4 * math.ceil(_kreisteile(r) / 4)              # Ecken genau an den Berührpunkten mit Wand und Boden
    if wand in ("vorne", "hinten"):
        achse = wandflaeche + (r if wand == "vorne" else -r)
        zylinder = m3.Manifold.cylinder(k.x1 - k.x0 + 2.0, r, r, n).rotate((0.0, 90.0, 0.0)).translate(
            (k.x0 - 1.0, achse, boden + r))
    else:
        achse = wandflaeche + (r if wand == "links" else -r)
        zylinder = m3.Manifold.cylinder(k.y1 - k.y0 + 2.0, r, r, n).rotate((-90.0, 0.0, 0.0)).translate(
            (achse, k.y0 - 1.0, boden + r))
    koerper = quader - zylinder
    if mitte is not None:
        koerper = koerper.rotate((0.0, 0.0, drehung_grad)).translate((mitte[0], mitte[1], 0.0))
    return koerper


def form_scoop_koerper(x: fs.FormScoopLage, oben: float) -> m3.Manifold:
    """Füllkörper des Scoops an einer Rechteck-Form (Block 140) im Bin, wie `einsatz.form_scoop_koerper`."""
    return scoop_fuellkoerper(x.koerper_lokal, x.wand, x.radius_mm, x.wandflaeche_lokal, oben - x.boden_tiefe_mm,
                              x.hoehe_mm, x.mitte, x.drehung_grad)


# Einlage, Zapfen und Label (S99 bis S101, Block 131)

def _hoehen(m: m3.Manifold, toleranz: float = 1e-3) -> list[float]:
    """Verschiedene Höhen der Ecken eines Körpers, aufsteigend; näher als `toleranz` gelten als eine."""
    z = np.sort(np.asarray(m.to_mesh().vert_properties, dtype=float)[:, 2])
    hoehen: list[float] = []
    for w in z:
        if not hoehen or w - hoehen[-1] > toleranz:
            hoehen.append(float(w))
    return hoehen


def einlage_querschnitt(cs: m3.CrossSection, spiel: float) -> m3.CrossSection:
    """Querschnitt einer Lage um `spiel` nach innen versetzt und zugleich geöffnet: erst um EINLAGE_OEFFNEN_MM weiter
    nach innen, dann um so viel wieder nach außen. Das entfernt Häute schmaler als zweimal (Spiel + Öffnen), die an
    Wänden der Taschen von den Bändern der Farbschicht bleiben, und rundet nur konvexe Ecken mit diesem Radius."""
    innen = spiel + EINLAGE_OEFFNEN_MM
    cs = cs.offset(-innen, m3.JoinType.Round, circular_segments=_kreisteile(innen))
    if cs.is_empty():
        return cs
    return cs.offset(EINLAGE_OEFFNEN_MM, m3.JoinType.Round, circular_segments=_kreisteile(EINLAGE_OEFFNEN_MM))


def zapfen_koerper(z: em.ZapfenImBin, ueber: float = ez.IN_GRUND_MM) -> m3.Manifold:
    """Zapfen eingebaut: Ø ZAPFEN_DURCHMESSER_MM, ZAPFEN_HOEHE_MM unter der Unterkante der Schicht, reicht `ueber`
    in die Einlage."""
    r = em.ZAPFEN_DURCHMESSER_MM / 2
    return m3.Manifold.cylinder(em.ZAPFEN_HOEHE_MM + ueber, r, r, _kreisteile(r)).translate(
        (z.x, z.y, z.z_unten - em.ZAPFEN_HOEHE_MM))


def bohrung_koerper(einsatz: em.Einsatz, z: em.ZapfenImBin) -> m3.Manifold:
    """Bohrung im Bin: Radius `em.bohrung_radius`, BOHRUNG_TIEFE_MM ab der Unterkante der Schicht nach unten, oben
    etwas in die leere Vertiefung."""
    r = em.bohrung_radius(einsatz)
    return m3.Manifold.cylinder(em.BOHRUNG_TIEFE_MM + 0.05, r, r, _kreisteile(r)).translate(
        (z.x, z.y, z.z_unten - em.BOHRUNG_TIEFE_MM))


def lippe_querschnitt(schale_: g.Schale) -> m3.CrossSection | None:
    """Lichte Öffnung der Stapellippe (`einsatzmodell.lippe_oeffnung`) als Querschnitt; None ohne Lippe."""
    o = em.lippe_oeffnung(schale_)
    if o is None:
        return None
    cx, cy, b, t, r = o
    return m3.CrossSection.square((b - 2 * r, t - 2 * r), True).offset(
        r, m3.JoinType.Round, circular_segments=_kreisteile(r)).translate((cx, cy))


def _tragfaehig(cs: m3.CrossSection) -> bool:
    """Passt ein Kreis mit Ø 2 × EINLAGE_MIN_RADIUS_MM hinein?"""
    return not cs.offset(-em.EINLAGE_MIN_RADIUS_MM, m3.JoinType.Round, circular_segments=16).is_empty()


@dataclasses.dataclass
class EinlageStuecke:
    """Ergebnis von `einlage_stuecke`: die Querschnitte der Einlagen (schon um das Spiel kleiner) je mit der Höhe
    ihrer Oberkante, und die Bereiche der Farbschicht, die eine Vertiefung werden (je (Querschnitt, z0, z1)). Alles
    andere der Schicht bleibt Grundfarbe."""
    einlagen: list = dataclasses.field(default_factory=list)
    vertiefung: list = dataclasses.field(default_factory=list)
    # Block 135: je Einlage (gleiche Reihenfolge) der Querschnitt der Schrift in ihr oder None (`einlage_schrift_teilen`)
    schrift: list = dataclasses.field(default_factory=list)


HAUT_MM = 0.03                    # Häute der Farbschicht schmaler als 2 × HAUT_MM zählen nicht als Lage
KONTUR_EPS_MM = 1e-6              # Konturen ohne Fläche (Schnitt durch deckungsgleiche Wände) fallen vor dem Öffnen weg


def _polygon_querschnitt(umriss) -> m3.CrossSection:
    return m3.CrossSection([np.asarray(umriss, dtype=float)], m3.FillRule.Positive)


def einlage_stuecke(einsatz: em.Einsatz, schicht: m3.Manifold, schale_: g.Schale, ebenen: list,
                    mulden: list = ()) -> EinlageStuecke:
    """Farbschicht nach Bodenhöhen in Einlagen zerlegt (S99; je Bodenhöhe eigene Teile, Peter 28.11.2026): je Ebene
    aus dem Modell (`einsatzmodell.einlage_ebenen`) die Querschnitte der Schicht knapp darunter und darüber, weiter
    in `einlage_stuecke_flaechen` (den nutzt auch das B-Rep mit seinen abgetasteten Schnittflächen)."""
    flaechen = [(e_, schicht.slice(e_.unter), schicht.slice(e_.ueber)) for e_ in ebenen]
    return einlage_stuecke_flaechen(einsatz, flaechen, schale_, mulden)


def einlage_stuecke_flaechen(einsatz: em.Einsatz, flaechen: list, schale_: g.Schale, mulden: list = ()
                             ) -> EinlageStuecke:
    """Der 2D-Kern der Einlagen, für beide Geometriekerne derselbe. `flaechen`: je Ebene (Ebene, Querschnitt der
    Schicht knapp darunter, knapp darüber oder None).

    Die Fläche einer Ebene ist der Querschnitt darunter ohne den darüber; der darüber vorher um HAUT_MM geöffnet, so
    zählen nur echte Lagen höherer Böden, nicht die Häute der Bänder an den Wänden. Ohne die Umrisse tieferer
    Griffmulden (`einsatzmodell.einlage_mulden`), geschnitten mit der lichten Öffnung der Stapellippe (Peter
    28.11.2026). Je zusammenhängendem Stück wird die Fläche um das Spiel nach innen versetzt und geöffnet
    (`einlage_querschnitt`); nur Teile, in die danach ein Kreis von Ø 2 mm passt, werden Einlagen. Vertiefung wird nur,
    was nahe an diesen Einlagen liegt (sie um Spiel und Öffnen zurückversetzt, mit dem Stück geschnitten); abgeschnürte
    Lappen, Punzen und Splitter bleiben Grundfarbe."""
    spiel = max(einsatz.einlage_spiel_mm, 0.0)
    dicke = max(einsatz.farbschicht_mm, 0.1)
    lippe = lippe_querschnitt(schale_)
    zurueck = spiel + EINLAGE_OEFFNEN_MM + 0.01
    erg = EinlageStuecke()
    for ebene, unten, oben in flaechen:
        flaeche = unten
        if oben is not None and not oben.is_empty():
            # Ein Schnitt durch deckungsgleiche Wände (Farbprisma und Schnitt einer Form, Trennwände) liefert
            # Konturen ohne Fläche. Liegt eine davon zuunterst, hält Clipper beim Versetzen die ganze Gruppe für
            # verkehrt herum, und das Öffnen wird leer (Fable 30.11.2026: doppelte Einlage). Darum erst bereinigen.
            oben = oben.simplify(KONTUR_EPS_MM)
            flaeche = flaeche - oben.offset(-HAUT_MM, m3.JoinType.Miter).offset(HAUT_MM, m3.JoinType.Miter)
        tiefer = [_polygon_querschnitt(u) for u, z_unten in mulden if z_unten < ebene.z - 1e-3]
        if tiefer:
            flaeche = flaeche - m3.CrossSection.batch_boolean(tiefer, m3.OpType.Add)
        if lippe is not None:
            flaeche = flaeche ^ lippe
        if flaeche.is_empty() or flaeche.area() < 1e-9:
            continue
        for stueck in flaeche.decompose():
            klein = [k for k in einlage_querschnitt(stueck, spiel).decompose() if _tragfaehig(k)]
            if not klein:
                continue
            nah = m3.CrossSection.batch_boolean(klein, m3.OpType.Add).offset(
                zurueck, m3.JoinType.Round, circular_segments=_kreisteile(zurueck)) ^ stueck
            erg.vertiefung.append((nah, ebene.z - dicke - 0.02, ebene.z + 0.02))
            erg.einlagen += [(k, ebene.z) for k in klein]
    return erg


def einlage_schriften(schilder: list, schale_: g.Schale) -> list[tuple[m3.CrossSection, float]]:
    """Querschnitte der Schrift, die in der Einlage steht (Block 135), je mit der Höhe ihrer Ebene; nur Zeichen auf
    der Ebene, nie gespiegelt (`_zeichen_querschnitt`). Beide Kerne nehmen dieselben Querschnitte."""
    ergebnis = []
    for x in schilder:
        cs = _zeichen_querschnitt(x)
        if cs is not None and not cs.is_empty():
            ergebnis.append((cs, ez._ebene_z(x, schale_)))
    return ergebnis


EBENE_SCHRIFT_MM = 0.01          # Schrift gehört zur Einlage, deren Oberkante so nah an ihrer Ebene liegt


def einlage_schrift_teilen(einlagen: list, schriften: list) -> list:
    """Der 2D-Kern der Schrift in der Einlage (Block 135), für beide Geometriekerne derselbe: je Einlage (Querschnitt,
    Höhe) die Schrift ihrer Ebene, mit dem Querschnitt der Einlage geschnitten, oder None. Teile der Schrift außerhalb
    der Einlage (über den Rand, im Spiel) entfallen; Punzen und Module bleiben Teil der Einlage bzw. der Schrift."""
    ergebnis = []
    for cs, z in einlagen:
        teile = [t for t, zt in schriften if abs(zt - z) < EBENE_SCHRIFT_MM]
        if not teile:
            ergebnis.append(None)
            continue
        drin = m3.CrossSection.batch_boolean(teile, m3.OpType.Add) ^ cs
        ergebnis.append(None if drin.is_empty() or drin.area() < 1e-6 else drin)
    return ergebnis


def einlagen_aus_stuecken(einsatz: em.Einsatz, stuecke: EinlageStuecke, zapfen: list[em.ZapfenImBin]
                          ) -> list[tuple[m3.Manifold, m3.Manifold | None]]:
    """Einlagen eingebaut (S99, S100) als (Einlage, Schrift oder None): je Querschnitt aus `einlage_stuecke` ein
    flacher Körper von seiner Ebene eine Schichtdicke nach unten, dazu die wirksamen Zapfen, deren Mitte unter ihm
    liegt (geprüft am vollen Querschnitt, auch unter Schrift). Schrift in der Einlage (Block 135,
    `einsatzmodell.einlage_schrift_art`): zweifarbig ist sie ein eigener Körper über die volle Dicke, den die Einlage
    umschließt (Zapfen darunter berühren ihn nur); vertieft ist sie von der Sichtseite her
    `einsatzmodell.einlage_schrift_tiefe` tief geschnitten. Dieselbe Regel baut `einsatz.einlagen_aus_stuecken` im
    B-Rep."""
    dicke = max(einsatz.farbschicht_mm, 0.1)
    art = em.einlage_schrift_art(einsatz)
    schriften = stuecke.schrift or [None] * len(stuecke.einlagen)
    ergebnis = []
    for (stueck, z), text in zip(stuecke.einlagen, schriften):
        k = _prisma(stueck, z - dicke, z)
        stifte = [zapfen_koerper(z_) for z_ in zapfen if z_.wirksam and _traegt(k, z_)]
        if text is None:
            ergebnis.append((_vereinigt([k] + stifte) if stifte else k, None))
        elif art == em.EINLAGE_SCHRIFT_FARBIG:
            schrift = _prisma(text, z - dicke, z)
            rest = _prisma(stueck - text, z - dicke, z)
            stifte = [st - schrift for st in stifte]
            ergebnis.append((_vereinigt([rest] + stifte) if stifte else rest, schrift))
        else:
            tiefe = em.einlage_schrift_tiefe(einsatz)
            voll = _vereinigt([k] + stifte) if stifte else k
            ergebnis.append((voll - _prisma(text, z - tiefe, z + 0.05) if tiefe > 0.01 else voll, None))
    return ergebnis


def einlage_einfarbig(einlage: m3.Manifold, schrift: m3.Manifold | None, einsatz: em.Einsatz) -> m3.Manifold:
    """Einfarbige Fassung einer zweifarbigen Einlage für STL und STEP (Block 135), wie der zweifarbige Bin dort: die
    Schrift vertieft statt gefüllt, `einsatzmodell.einlage_einfarbig_tiefe` tief von der Sichtseite. Einlage und Schrift
    eingebaut übergeben (Sichtseite oben); in Drucklage bringt sie danach `druck_lage_einlage`. Ein Zapfen unter der
    Schrift sitzt hier auf der Restschicht. Ohne Schrift die Einlage selbst."""
    if schrift is None:
        return einlage
    tiefe = em.einlage_einfarbig_tiefe(einsatz)
    _x0, _y0, z0, _x1, _y1, z1 = schrift.bounding_box()
    unten = z1 - tiefe if tiefe > 0.01 else z1
    if unten <= z0 + 1e-6:
        return einlage
    sockel = schrift ^ m3.Manifold.cube((1e4, 1e4, unten - z0 + 1.0)).translate((-5e3, -5e3, z0 - 1.0))
    return m3.Manifold.batch_boolean([einlage, sockel], m3.OpType.Add)


def _traegt(k: m3.Manifold, z: em.ZapfenImBin) -> bool:
    """Liegt die Mitte des Zapfens in der Unterseite dieser Einlage?"""
    cs = k.slice(z.z_unten + 0.02)
    if cs.is_empty():
        return False
    punkt = m3.CrossSection.circle(0.05, 8).translate((z.x, z.y))
    return (cs ^ punkt).area() > 1e-4


def _rechteck_rund(t: em.LabelTasche, rand: float) -> m3.CrossSection:
    """Rechteck der Label-Tasche, um `rand` größer als der Rahmen, Ecken mit Radius `rand`, im Bin."""
    cs = m3.CrossSection.square((t.breite_mm, t.hoehe_mm), True)
    if rand > 1e-6:
        cs = cs.offset(rand, m3.JoinType.Round, circular_segments=_kreisteile(rand))
    return cs.translate(t.mitte_lokal).rotate(t.drehung_grad).translate(t.schild.mitte)


def label_tasche_koerper(t: em.LabelTasche) -> m3.Manifold:
    """Tasche des Labels im Bin (S101): LABEL_DICKE_MM tief ab der Ebene, oben etwas darüber."""
    return _prisma(_rechteck_rund(t, em.LABEL_RAND_MM), t.z_oben - em.LABEL_DICKE_MM, t.z_oben + UEBER)


def label_teile(einsatz: em.Einsatz, t: em.LabelTasche) -> tuple[m3.Manifold, m3.Manifold | None]:
    """Label eingebaut (S101): Platte (Taschenmaß minus Spiel je Seite) oben bündig mit der Ebene, darüber die Schrift
    bzw. die Module erhaben um `em.label_schrift_mm`; die Schrift berührt die Platte nur (zwei Teile der 3MF)."""
    spiel = min(max(einsatz.einlage_spiel_mm, 0.0), em.LABEL_RAND_MM)
    platte = _prisma(_rechteck_rund(t, em.LABEL_RAND_MM - spiel), t.z_oben - em.LABEL_DICKE_MM, t.z_oben)
    cs = _zeichen_querschnitt(t.schild, alle=True)
    schrift = None if cs is None else _prisma(cs, t.z_oben, t.z_oben + em.label_schrift_mm(einsatz))
    return platte, schrift


def druck_lage_einlage(m: m3.Manifold, schrift: m3.Manifold | None = None):
    """Einlage für den Druck: um 180° um die x-Achse gedreht (nie gespiegelt), Sichtseite auf z = 0, Zapfen nach oben,
    mittig über dem Ursprung. Mit `schrift` (Block 135) beide mit derselben Verschiebung (Rahmen beider), Ergebnis
    (Einlage, Schrift)."""
    g_ = m.rotate((180.0, 0.0, 0.0))
    gs = None if schrift is None else schrift.rotate((180.0, 0.0, 0.0))
    x0, y0, z0, x1, y1, _z1 = (g_ if gs is None else m3.Manifold.compose([g_, gs])).bounding_box()
    v = (-(x0 + x1) / 2, -(y0 + y1) / 2, -z0)
    if schrift is None:
        return g_.translate(v)
    return g_.translate(v), gs.translate(v)


def druck_lage_label(t: em.LabelTasche, teile) -> list:
    """Teile eines Labels für den Druck: liegend, Schrift oben, um die Drehung zurückgedreht, Mitte der Platte über dem
    Ursprung, Unterseite auf z = 0. Leere Teile (None) bleiben None."""
    mx, my = t.schild.mitte
    lx, ly = t.mitte_lokal

    def lage(m):
        if m is None:
            return None
        return (m.translate((-mx, -my, 0.0)).rotate((0.0, 0.0, -t.drehung_grad))
                .translate((-lx, -ly, -(t.z_oben - em.LABEL_DICKE_MM))))
    return [lage(m) for m in teile]


# Ganzes Modell

@dataclasses.dataclass
class NetzKoerper:
    """Ergebnis von `netzkern_koerper`. `teil` einfarbig bzw. (mit `farben=True`) Grundfarbe, `farbe` zweite Farbe
    oder None, `grund` wie in `einsatz.EinsatzKoerper`."""

    teil: m3.Manifold
    farbe: m3.Manifold | None
    schale: g.Schale
    warnungen: list[str]
    grund: m3.Manifold | None = None
    taschen: list = dataclasses.field(default_factory=list)
    mulden: list = dataclasses.field(default_factory=list)
    formen: list = dataclasses.field(default_factory=list)
    beschriftungen: list = dataclasses.field(default_factory=list)
    # Block 131: Einlagen und Labels eingebaut (nur mit `einlagen=True`), die geprüften Zapfen und Label-Taschen
    einlagen: list = dataclasses.field(default_factory=list)          # Manifold je Einlage
    # Block 135: je Einlage (gleiche Reihenfolge) der Körper der Schrift in der Grundfarbe oder None
    einlage_schrift: list = dataclasses.field(default_factory=list)
    labels: list = dataclasses.field(default_factory=list)            # (Platte, Schrift oder None) je Label
    zapfen: list = dataclasses.field(default_factory=list)            # em.ZapfenImBin
    label_taschen: list = dataclasses.field(default_factory=list)     # em.LabelTasche, gleiche Reihenfolge wie labels


def _geprueft(m: m3.Manifold, was: str) -> m3.Manifold:
    if m.status() != m3.Error.NoError:
        raise ValueError(f"{was}: Netz nicht dicht ({m.status().name})")
    return m


def netzkern_koerper(einsatz: em.Einsatz, eintraege, farben: bool | None = True,
                     einlagen: bool = False) -> NetzKoerper:
    """Einsatz als Manifold mit denselben Regeln wie `einsatz.einsatz_koerper`.

    `farben` wie dort: False nur `teil` einfarbig (STL, STEP), None dazu `grund` und `farbe` (3MF), True nur diese,
    `teil` ist dann gleich `grund` (Vorschau; Standard). Ohne zweite Farbe bleiben `grund` und `farbe` None.

    Block 131: Bei „Einlage separat“ hat der Bin in jedem Fall die Vertiefung der Farbschicht und die Bohrungen der
    Zapfen, bei „Label separat“ die Label-Taschen statt der Schrift. Einlagen und Labels selbst gehören nie zu `teil`,
    `grund` oder `farbe`; mit `einlagen` stehen sie eingebaut in `einlagen` und `labels`."""
    warnungen: list[str] = []
    with phase("vorbereitung"):
        einsatz = em.bauform(einsatz)
        liste, _ = em.taschen(einsatz, eintraege)
        schale = em.schale(einsatz, liste)
        oben = schale.oberkante_mm
        formen = em.formen_aufloesen(einsatz, liste)
        stufen = em.stufen(einsatz, liste, formen)
        mulden = em.mulden_aufloesen(einsatz, liste)
    with phase("bin"):
        bin_m, oberkante = _bin(schale)
    with phase("taschen"):
        flaechen = {t.platzierung.id: tasche_querschnitt(t) for t in liste}
        k = _vereinigt([_tasche_koerper(t, oben) for t in liste])
    if stufen:
        with phase("stufen"):
            try:
                k = _geprueft(_stufen(k, liste, stufen, oben, flaechen, fs.nach_form(einsatz, formen),
                                             em.fuss_mm(einsatz)), "Stufen")
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.formen_zonen_liessen_nicht", fehler=fehler))
    k_ohne_mulden = k
    tiefen = em.mulden_tiefen(einsatz, liste, mulden, stufen)
    gebaut: list[float] = []                            # leer, wenn die Mulden scheitern
    if mulden:
        with phase("mulden"):
            try:
                mulden_k = _mulden(liste, mulden, tiefen, oben, flaechen, warnungen)
                gebaut = tiefen
                k = _geprueft(_vereinigt([k] + mulden_k) if not k.is_empty() else _vereinigt(mulden_k), "Mulden")
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.griffmulden_liessen_nicht_schneiden", fehler=fehler))
                k = k_ohne_mulden
    fase: list[m3.Manifold] = []
    raum: list[m3.Manifold] = []
    sockel: list[m3.Manifold] = []
    if einsatz.faecher is None:
        with phase("fase"):
            try:
                fase = _fase(einsatz, liste, mulden, formen, stufen, oben, k, oberkante, warnungen)
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.fase_liess_nicht_erzeugen", fehler=fehler))
    else:
        with phase("faecher"):
            raum = [faecher_raum(einsatz, schale, oberkante)]
            # Formen im Fach (Block 136): vertiefte schneiden mit dem Innenraum, Sockel kommen nach dem Schnitt dazu
            fach_formen = em.fach_formen_gebaut(einsatz, liste)
            raum += [fach_form_koerper(einsatz, f, oben) for f in fach_formen if not f.erhoehend]
            sockel = [fach_form_koerper(einsatz, f, oben, fach_formen) for f in fach_formen if f.erhoehend]
    with phase("schrift_aufloesen"):
        schilder = em.beschriftungen_aufloesen(einsatz, liste, stufen, mulden)
    # Label separat (S101): keine Schrift im Bin, dafür je Beschriftung eine Tasche; Einlage (S99): Schrift im farbigen
    # Boden steht in der Einlage (Block 135, zweifarbig oder vertieft) oder ist aus ihr ausgespart (erhaben, Einlage
    # zu dünn); im Bin wird sie nicht vertieft, erhabene steht auf der ausgesparten Fläche
    taschen_label = em.label_taschen(einsatz, schilder, schale)
    ausgespart = em.schrift_ausgespart(einsatz, schilder, liste, stufen, mulden)
    in_einlage = em.schrift_in_einlage(einsatz, schilder, liste, stufen, mulden)
    schilder_bin = [] if einsatz.label_separat else [x for x in schilder if x.id not in in_einlage and (
        x.id not in ausgespart or einsatz.erhaben)]
    zwei = einsatz.zweifarbig and farben is not False
    baender = {}                                         # Werkzeuglinie (Block 144), nur mitgedruckt
    if einsatz.boden_farbig and zwei:
        with phase("werkzeuglinie"):
            try:
                baender = linien_teile(einsatz, liste, stufen, schilder, flaechen)
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.werkzeuglinie_liess_nicht", fehler=fehler))
    # vertiefte Schrift gleich in denselben Schnitt, wenn der Körper sie ohnehin einfarbig bekommt
    schrift_im_schnitt = not zwei and not einsatz.erhaben
    abzug = ([k] if not k.is_empty() else []) + fase + raum
    if schrift_im_schnitt:
        abzug += _schrift_schnitte(einsatz, schilder_bin, schale)
    if taschen_label:
        try:
            abzug += [label_tasche_koerper(t) for t in taschen_label]
        except Exception as fehler:                      # noqa: BLE001
            warnungen.append(tx("befunde.koerper.label_liess_nicht", fehler=fehler))
            taschen_label = []
    with phase("boolean"):
        roh = m3.Manifold.batch_boolean([bin_m] + abzug, m3.OpType.Subtract) if abzug else bin_m
        if sockel:
            roh = m3.Manifold.batch_boolean([roh] + sockel, m3.OpType.Add)
        roh.status()                                     # Manifold rechnet erst auf Nachfrage
    einlage_schicht, zapfen, stuecke = None, [], None
    if einsatz.boden_einlage:
        with phase("einlage"):
            try:
                einlage_schicht = _farbschicht(einsatz, liste, schale, roh, bin_m, k_ohne_mulden, mulden, gebaut,
                                               stufen, flaechen, warnungen)
                if einlage_schicht is not None:
                    dicke = max(einsatz.farbschicht_mm, 0.1)
                    aussparungen = [p for x in schilder if x.id in ausgespart
                                    for p in _schrift_prisma(x, ez._ebene_z(x, schale) - dicke
                                                             - ez.FARBE_UNTER_SCHICHT_MM - ez.UEBER_EBENE_MM,
                                                             ez._ebene_z(x, schale) + ez.UEBER_EBENE_MM)]
                    if aussparungen:
                        einlage_schicht = m3.Manifold.batch_boolean([einlage_schicht] + aussparungen,
                                                                    m3.OpType.Subtract)
                    stuecke = einlage_stuecke(einsatz, einlage_schicht, schale,
                                              em.einlage_ebenen(einsatz, liste, stufen, schale),
                                              em.einlage_mulden(einsatz, mulden, schale, gebaut))
                    stuecke.schrift = einlage_schrift_teilen(stuecke.einlagen, einlage_schriften(
                        [x for x in schilder if x.id in in_einlage], schale))
                    # Vertiefung nur, wo eine Einlage liegt; der Rest der Schicht bleibt Grundfarbe
                    einlage_schicht = einlage_schicht ^ m3.Manifold.batch_boolean(
                        [_prisma(cs, z0, z1) for cs, z0, z1 in stuecke.vertiefung], m3.OpType.Add) \
                        if stuecke.vertiefung else m3.Manifold()
                    zapfen = em.zapfen_aufloesen(einsatz, liste, schale, stufen, mulden, schilder)
                    bohrungen = [bohrung_koerper(einsatz, z) for z in zapfen if z.wirksam]
                    neu = m3.Manifold.batch_boolean([roh, einlage_schicht] + bohrungen, m3.OpType.Subtract)
                    _geprueft(neu, "Bin mit Vertiefung")
                    roh = neu
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.einlage_liess_nicht", fehler=fehler))
                einlage_schicht, zapfen, stuecke = None, [], None
    schilder = schilder_bin
    grund = farbe = None
    if zwei:
        with phase("farbschicht"):
            try:
                schicht = None
                if einsatz.boden_farbig:
                    schicht = _farbschicht(einsatz, liste, schale, roh, bin_m, k_ohne_mulden, mulden, gebaut, stufen,
                                           flaechen, warnungen)
                linien = linien_prismen(einsatz, baender, oben) if schicht is not None and baender else []
                grund, farbe = _zweifarbig(einsatz, liste, schale, roh, schilder, schicht, stufen, mulden, linien)
                if grund is not None:
                    _geprueft(grund, "Grundkörper")
                    _geprueft(farbe, "Farbkörper")
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.zweite_farbe_liess_nicht", fehler=fehler))
                grund = farbe = None
    if farben is not True or grund is None:
        with phase("schrift"):
            teil = roh if schrift_im_schnitt else _einfarbig(roh, schilder, schale, einsatz, warnungen)
    else:
        teil = grund
    if farben is True:
        grund = None if farbe is None else teil
    if zwei or stufen or mulden or einlage_schicht is not None:
        # Splitter entstehen nur, wo Schnittkörper genau auf einer Fläche enden (Bänder der Farbschicht, Zonen an
        # der Mulde); sonst spart das die Zerlegung
        with phase("bereinigen"):
            gleich = grund is teil
            teil = bereinigt(teil)
            grund = teil if gleich else (None if grund is None else bereinigt(grund))
            farbe = None if farbe is None else bereinigt(farbe)
    if teil.status() != m3.Error.NoError:
        warnungen.append(tx("befunde.koerper.koerper_geometrisch_ungueltig_vor"))
    ergebnis = NetzKoerper(teil, farbe, schale, warnungen, grund, liste, mulden, formen, schilder,
                           zapfen=zapfen, label_taschen=taschen_label)
    if einlagen and einlage_schicht is not None and stuecke is not None:
        with phase("einlagen"):
            try:
                paare = einlagen_aus_stuecken(einsatz, stuecke, zapfen)
                ergebnis.einlagen = [k_ for k_, _s in paare]
                ergebnis.einlage_schrift = [s_ for _k, s_ in paare]
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.einlagen_fehlen", fehler=fehler))
    if einlagen and taschen_label:
        with phase("labels"):
            try:
                ergebnis.labels = [label_teile(einsatz, t) for t in taschen_label]
            except Exception as fehler:                  # noqa: BLE001
                warnungen.append(tx("befunde.koerper.label_liess_nicht", fehler=fehler))
    return ergebnis


SPLITTER_MM3 = 1e-3              # Teile mit weniger Volumen sind Splitter aus fast deckungsgleichen Flächen


def bereinigt(m: m3.Manifold) -> m3.Manifold:
    """Splitter ohne Volumen entfernen. Sie entstehen, wo Schnittkörper genau auf einer Fläche enden (Bänder der
    Farbschicht, Zonen an der Mulde), und stören nur die Zählung der Teile, nicht das Bild.

    Geschlossene Hohlräume (eingedrückte Magnete, Block 146) liefert `decompose` als eigene Teile mit negativem
    Volumen; sie bleiben erhalten (`zusammengesetzt`). Scheitert das Zusammensetzen, bleibt das Netz samt Splittern."""
    teile = m.decompose()
    if len(teile) <= 1:
        return m
    behalten = [t for t in teile if abs(t.volume()) >= SPLITTER_MM3]
    if len(behalten) == len(teile):
        return m
    if not behalten:
        return m3.Manifold()
    try:
        return zusammengesetzt(behalten)
    except ValueError:
        return m


def zusammengesetzt(teile: list[m3.Manifold]) -> m3.Manifold:
    """Teile aus `decompose` wieder zu einem Manifold. `Manifold.compose` wirft Teile mit negativem Volumen weg, also
    die Hülle eines geschlossenen Hohlraums, die als eigenes Teil kam: dann die Netze unverändert aneinanderhängen."""
    if all(t.volume() >= 0 for t in teile):
        return m3.Manifold.compose(teile) if len(teile) > 1 else teile[0]
    ecken, dreiecke, n = [], [], 0
    for t in teile:
        netz = t.to_mesh64()
        e = np.asarray(netz.vert_properties, dtype=np.float64)[:, :3]
        ecken.append(e)
        dreiecke.append(np.asarray(netz.tri_verts, dtype=np.uint64) + n)
        n += len(e)
    ergebnis = m3.Manifold(m3.Mesh64(vert_properties=np.ascontiguousarray(np.vstack(ecken)),
                                     tri_verts=np.ascontiguousarray(np.vstack(dreiecke))))
    if ergebnis.status() != m3.Error.NoError:
        raise ValueError("Teile ließen sich nicht zusammensetzen")
    return ergebnis


def vorschau_netz_manifold(einsatz: em.Einsatz, eintraege) -> ez.VorschauNetz:
    """Netz des Einsatzes für die 3D-Vorschau wie `einsatz.vorschau_netz`, gerechnet mit dem Netzkern. Mit zweiter
    Farbe sind deren Dreiecke in `Netz.farbig` markiert. Einlagen und die Schrift der Labels (Block 131) erscheinen
    eingebaut in der zweiten Farbe, die Platten der Labels in der Grundfarbe."""
    k = netzkern_koerper(einsatz, eintraege, einlagen=True)
    with phase("ausgabe"):
        return ez.VorschauNetz(vorschau_netz_aus(k), k.schale, k.warnungen)


def vorschau_netz_aus(k) -> Netz:
    """Netz zum Zeichnen aus einem gebauten Körper (`NetzKoerper` oder `NetzEinsatz`): Bin, Platten der Labels und
    Schrift zweifarbiger Einlagen (Block 135) in der Grundfarbe; Farbkörper, Einlagen und Schrift der Labels in der
    zweiten Farbe."""
    def m_(t):
        return t.manifold if isinstance(t, NetzTeil) else t
    grund = [m_(k.teil)] + [m_(p) for p, _s in k.labels] + [m_(s) for s in k.einlage_schrift if s is not None]
    farbig = ([m_(k.farbe)] if k.farbe is not None else []) + [m_(e) for e in k.einlagen] + [
        m_(s) for _p, s in k.labels if s is not None]
    netz = netz_aus_manifold(m3.Manifold.compose(grund) if len(grund) > 1 else grund[0])
    if farbig:
        netz = netz_vereinigen(netz, netz_aus_manifold(m3.Manifold.compose(farbig) if len(farbig) > 1
                                                       else farbig[0]))
    return netz


# Export und Druck (Block 84)

@dataclasses.dataclass(frozen=True)
class _Punkt:
    X: float
    Y: float
    Z: float


@dataclasses.dataclass(frozen=True)
class _Rahmen:
    min: _Punkt
    max: _Punkt


class NetzTeil:
    """Ein Körper aus dem Netzkern für STL und 3MF, mit den Abfragen, die `drucken` und die Stückliste von einem
    build123d-Körper brauchen (`volume`, `bounding_box()`, `solids()`, `is_valid`), und dem Netz für die Schreiber."""

    def __init__(self, m: m3.Manifold) -> None:
        self.manifold = m

    @property
    def volume(self) -> float:
        return float(self.manifold.volume())

    @property
    def is_valid(self) -> bool:
        return self.manifold.status() == m3.Error.NoError and not self.manifold.is_empty()

    def bounding_box(self) -> _Rahmen:
        x0, y0, z0, x1, y1, z1 = self.manifold.bounding_box()
        return _Rahmen(_Punkt(x0, y0, z0), _Punkt(x1, y1, z1))

    def solids(self) -> list["NetzTeil"]:
        return [NetzTeil(t) for t in self.manifold.decompose()]

    def netz(self) -> tuple[np.ndarray, np.ndarray]:
        """Ecken (N, 3) und Dreiecke (M, 3), nach außen gewunden."""
        n = self.manifold.to_mesh()
        return (np.asarray(n.vert_properties, dtype=np.float64)[:, :3],
                np.asarray(n.tri_verts, dtype=np.int64))


@dataclasses.dataclass
class NetzEinsatz:
    """Ergebnis von `einsatz_netz`, in der Form von `einsatz.EinsatzKoerper` (Befunde leer)."""

    teil: NetzTeil
    schale: g.Schale
    taschen: list
    befunde: list
    warnungen: list[str] = dataclasses.field(default_factory=list)
    mulden: list = dataclasses.field(default_factory=list)
    formen: list = dataclasses.field(default_factory=list)
    beschriftungen: list = dataclasses.field(default_factory=list)
    grund: NetzTeil | None = None
    farbe: NetzTeil | None = None
    # Block 131 (nur mit `einlagen=True`): Einlagen und Labels eingebaut wie in `NetzKoerper`, als NetzTeil
    einlagen: list = dataclasses.field(default_factory=list)
    labels: list = dataclasses.field(default_factory=list)
    zapfen: list = dataclasses.field(default_factory=list)
    label_taschen: list = dataclasses.field(default_factory=list)
    einlage_schrift: list = dataclasses.field(default_factory=list)   # Block 135, NetzTeil oder None je Einlage


def einsatz_netz(einsatz: em.Einsatz, eintraege, farben: bool | None = False,
                 einlagen: bool = False) -> NetzEinsatz:
    """Einsatz für STL und 3MF aus dem Netzkern (Block 84) wie `einsatz.einsatz_koerper(einsatz, eintraege, …,
    farben=farben)`. Befunde prüft der Aufrufer selbst (`einsatzmodell.pruefen`). `einlagen`
    (Block 131): auch Einlagen und Labels eingebaut (für `einlage.einlagen_objekte`)."""
    k = netzkern_koerper(einsatz, eintraege, farben=farben, einlagen=einlagen)
    return NetzEinsatz(NetzTeil(k.teil), k.schale, k.taschen, [], k.warnungen, k.mulden, k.formen, k.beschriftungen,
                       None if k.grund is None else NetzTeil(k.grund), None if k.farbe is None else NetzTeil(k.farbe),
                       [NetzTeil(e) for e in k.einlagen],
                       [(NetzTeil(p), None if s is None else NetzTeil(s)) for p, s in k.labels],
                       k.zapfen, k.label_taschen, [None if s is None else NetzTeil(s) for s in k.einlage_schrift])


def einlagen_objekte(einsatz: em.Einsatz, eintraege, koerper=None) -> list:
    """Einlagen und Labels in Drucklage für STL, 3MF und Schnelldruck (Block 131, Schnittstelle für Spur C):
    [(name, [(teilname, NetzTeil, farbe RGBA), ...]), ...]. Einlage genau ein Teil (umgedreht, Zapfen oben), Label
    erst Platte (`gridfinity.TEIL_GRUND`), dann Schrift bzw. Module (`gridfinity.TEIL_FARBE`), liegend. Keine: [].
    `koerper`: schon gebaut mit `einsatz_netz(..., einlagen=True)`. Siehe `einlage.einlagen_objekte`."""
    from . import einlage
    return einlage.als_tupel(einlage.einlagen_objekte(einsatz, eintraege, zweifarbig=True, koerper=koerper))


def hat_einlagen(einsatz: em.Einsatz, eintraege=None) -> bool:
    """Schnelle Prüfung ohne Geometrie, ob es Einlagen oder Labels gibt (`einlage.hat_einlagen`)."""
    from . import einlage
    return einlage.hat_einlagen(einsatz, eintraege)
