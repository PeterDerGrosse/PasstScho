# SPDX-License-Identifier: GPL-3.0-or-later
"""Querschnitt durch das Netz der 3D-Vorschau (Block 146, Spur C). Ohne Qt.

Die Ebene steht senkrecht: quer zu x (Achse „x“, Ebene x = lage) oder quer zu y (Achse „y“, Ebene y = lage), Lage in
Koordinaten des Bins (mm, Mitte des Bins bei 0 wie im Netz). Der Schnitt läuft mit manifold3d: Körper so drehen, dass
die Achse nach oben zeigt, `slice` auf der Höhe der Lage, `to_polygons`. Das Ergebnis liegt in der Ebene mit den
Koordinaten (u, v): v ist immer z, u ist y beim Schnitt quer zu x und x beim Schnitt quer zu y. Ringe kommen wie von
manifold3d: außen gegen den Uhrzeigersinn, Löcher (geschlossene Hohlräume, etwa eingedruckte Magnete) im Uhrzeigersinn.
Gezeichnet wird mit der Regel „gerade/ungerade“, damit sind Löcher Löcher.

Gerechnet wird im Rechenprozess der Vorschau (`gui_vorschau3d`). Dort merkt `netz_merken` das zuletzt gerechnete Netz
unter einem Schlüssel; eine Anfrage mit diesem Schlüssel schickt das Netz nicht noch einmal über die Prozessgrenze.
Der Manifold-Körper entsteht beim ersten Schnitt und bleibt bis zum nächsten Netz.

Dazu die reine Rechnung für die Oberfläche: Einrasten des Schiebers (`einrasten`) und die Messung unter der Maus im
2D-Fenster (`messen`): Wand waagrecht, Boden und Decke senkrecht.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import gridmass as gm

ACHSEN = ("x", "y")
EBENE_TOLERANZ_MM = 1e-3          # so weit hinter der Ebene bleibt eine Fläche stehen (Schnittfläche liegt genau drauf)

# Grenzen der Messanzeige: darunter steht der Wert rot (Wand: Mindeststeg des Einsatzes, sonst diese Werte)
DECKE_MIN_MM = gm.DECKE_MIN_MM   # Decke über einem eingedruckten Magneten (Block 146, Spur A)
BODEN_MIN_MM = 1.0               # kleinstes druckbares Modul (einsatzmodell.MINDESTMODUL_MM)
UNTER_HOHLRAUM_MIN_MM = gm.BODEN_UNTER_EINGEDRUECKT_MM   # Boden unter einem eingedruckten Magneten (Standard)

# Drehung je Achse als 3 × 4-Matrix: (x, y, z) → (u, v, w), geschnitten wird bei w = lage
_DREHUNG = {
    "x": np.array([[0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [1.0, 0.0, 0.0, 0.0]]),
    "y": np.array([[1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 1.0, 0.0, 0.0]]),
}


@dataclass
class Querschnitt:
    """Schnitt durch alle Körper des Netzes. `ringe`: alle Körper zusammen (Umriss und Messung), `ringe_farbig`: nur die
    zweite Farbe. `punkte` und `dreiecke`: die Schnittfläche trianguliert (für die gefüllte Fläche in 3D)."""

    achse: str
    lage_mm: float
    ringe: list[np.ndarray] = field(default_factory=list)
    ringe_farbig: list[np.ndarray] = field(default_factory=list)
    punkte: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    dreiecke: np.ndarray = field(default_factory=lambda: np.zeros((0, 3), dtype=np.int64))
    fehler: str | None = None
    # Auflage je Werkzeugtasche (id → z, None: kein Material unter der Tasche), im Rechenprozess einmal je Netz
    # (`auflagen`); fehlt eine Tasche hier, gilt der Boden ihrer Angabe
    auflagen: dict = field(default_factory=dict)

    @property
    def leer(self) -> bool:
        return not self.ringe

    def flaeche(self) -> float:
        """Fläche in mm² (Löcher abgezogen)."""
        return float(sum(_flaeche(r) for r in self.ringe))

    def rahmen(self) -> tuple[float, float, float, float] | None:
        """(u0, v0, u1, v1) aller Ringe; None ohne Schnitt."""
        if not self.ringe:
            return None
        p = np.vstack(self.ringe)
        return float(p[:, 0].min()), float(p[:, 1].min()), float(p[:, 0].max()), float(p[:, 1].max())


def _flaeche(ring: np.ndarray) -> float:
    x, y = ring[:, 0], ring[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def punkte_3d(achse: str, lage_mm: float, uv: np.ndarray) -> np.ndarray:
    """Punkte (u, v) der Schnittebene im Raum (N, 3)."""
    uv = np.asarray(uv, dtype=float).reshape(-1, 2)
    w = np.full(len(uv), float(lage_mm))
    if achse == "x":
        return np.column_stack([w, uv[:, 0], uv[:, 1]])
    return np.column_stack([uv[:, 0], w, uv[:, 1]])


def achse_index(achse: str) -> int:
    if achse not in ACHSEN:
        raise ValueError(f"achse {achse!r}")
    return ACHSEN.index(achse)


def u_index(achse: str) -> int:
    """Raumachse der waagrechten Koordinate u im Schnitt: y beim Schnitt quer zu x, sonst x."""
    return 1 if achse_index(achse) == 0 else 0


# Körper aus dem Netz

def _koerper(ecken: np.ndarray, dreiecke: np.ndarray):
    import manifold3d as m3
    if len(dreiecke) == 0:
        return None
    benutzt, neu = np.unique(dreiecke.reshape(-1), return_inverse=True)
    mesh = m3.Mesh(vert_properties=np.ascontiguousarray(ecken[benutzt], dtype=np.float32),
                   tri_verts=np.ascontiguousarray(neu.reshape(-1, 3), dtype=np.uint32))
    m = m3.Manifold(mesh)
    if m.status() != m3.Error.NoError:
        mesh.merge()                                  # B-Rep-Rückfall: Ecken an Flächengrenzen nicht verschweißt
        m = m3.Manifold(mesh)
    if m.status() != m3.Error.NoError:
        raise ValueError(f"Netz nicht geschlossen ({m.status()})")
    return m


def koerper_aus_netz(netz) -> list:
    """Manifold-Körper des Netzes: Grundfarbe und zweite Farbe getrennt (`Netz.farbig`), weil sich beide berühren und
    ein gemeinsames Verschweißen sie verkleben könnte. Liste von (Manifold, farbig)."""
    ecken = np.asarray(netz.ecken, dtype=np.float32)
    dreiecke = np.asarray(netz.dreiecke, dtype=np.int64)
    farbig = getattr(netz, "farbig", None)
    if farbig is None:
        gruppen = [(dreiecke, False)]
    else:
        farbig = np.asarray(farbig, dtype=bool)
        gruppen = [(dreiecke[~farbig], False), (dreiecke[farbig], True)]
    ergebnis = []
    for d, ist_farbig in gruppen:
        m = _koerper(ecken, d)
        if m is not None:
            ergebnis.append((m, ist_farbig))
    return ergebnis


def schneiden(koerper: list, achse: str, lage_mm: float) -> Querschnitt:
    """Querschnitt der Körper (`koerper_aus_netz`) an der Ebene."""
    import manifold3d as m3
    matrix = _DREHUNG[ACHSEN[achse_index(achse)]]
    alle = None
    farbig = None
    for m, ist_farbig in koerper:
        cs = m.transform(matrix).slice(float(lage_mm))
        alle = cs if alle is None else alle + cs
        if ist_farbig:
            farbig = cs if farbig is None else farbig + cs
    q = Querschnitt(achse, float(lage_mm))
    if alle is None or alle.is_empty():
        return q
    q.ringe = [np.asarray(r, dtype=float) for r in alle.to_polygons() if len(r) >= 3]
    if farbig is not None and not farbig.is_empty():
        q.ringe_farbig = [np.asarray(r, dtype=float) for r in farbig.to_polygons() if len(r) >= 3]
    if q.ringe:
        q.punkte = np.vstack(q.ringe)
        q.dreiecke = np.asarray(m3.triangulate(q.ringe), dtype=np.int64).reshape(-1, 3)
    return q


# Im Rechenprozess

_GEMERKT: dict = {"schluessel": None, "netz": None, "koerper": None, "fehler": None, "taschen": (),
                  "auflagen": None}


def netz_merken(schluessel: str, netz, taschen=()) -> None:
    """Im Rechenprozess: das gerade gerechnete Netz der Vorschau für spätere Schnitte merken (ein Netz), dazu die
    Werkzeugtaschen (`werkzeug_taschen`) für die Auflage, gerechnet erst beim ersten Schnitt."""
    _GEMERKT.update(schluessel=schluessel, netz=netz, koerper=None, fehler=None, taschen=tuple(taschen),
                    auflagen=None)


def schnitt_im_prozess(schluessel: str | None, netz, achse: str, lage_mm: float) -> Querschnitt | None:
    """Schnitt mit dem gemerkten Netz (`schluessel`) oder dem mitgeschickten. None: Schlüssel unbekannt und kein Netz
    dabei, dann schickt die Oberfläche das Netz mit. Ein Fehler steht in `Querschnitt.fehler`."""
    if netz is None:
        if schluessel is None or schluessel != _GEMERKT["schluessel"]:
            return None
    elif schluessel is not None:
        if schluessel != _GEMERKT["schluessel"]:
            netz_merken(schluessel, netz)
    else:
        _GEMERKT.update(schluessel=None, netz=netz, koerper=None, fehler=None, taschen=(), auflagen=None)
    if _GEMERKT["fehler"] is not None:                # Körper ließ sich nicht bauen: nicht je Lage neu versuchen
        return Querschnitt(achse, float(lage_mm), fehler=_GEMERKT["fehler"])
    try:
        if _GEMERKT["koerper"] is None:
            try:
                _GEMERKT["koerper"] = koerper_aus_netz(_GEMERKT["netz"])
            except Exception as fehler:               # noqa: BLE001 – B-Rep-Netz offen, manifold meldet vieles
                _GEMERKT["fehler"] = str(fehler) or type(fehler).__name__
                raise
        if _GEMERKT["auflagen"] is None:
            try:
                _GEMERKT["auflagen"] = auflagen(_GEMERKT["koerper"], _GEMERKT["taschen"])
            except Exception:                         # noqa: BLE001 – dann der Boden der Angaben
                _GEMERKT["auflagen"] = {}
        q = schneiden(_GEMERKT["koerper"], achse, lage_mm)
        q.auflagen = dict(_GEMERKT["auflagen"])
        return q
    except Exception as fehler:                       # noqa: BLE001
        return Querschnitt(achse, float(lage_mm), fehler=str(fehler) or type(fehler).__name__)


# Schieber

def einrasten(wert: float, ziele, fang: float) -> float:
    """Nächstes Ziel, wenn es höchstens `fang` entfernt ist, sonst der Wert selbst."""
    ziele = [float(z) for z in ziele]
    if not ziele or fang <= 0:
        return float(wert)
    naechstes = min(ziele, key=lambda z: abs(z - wert))
    return naechstes if abs(naechstes - wert) <= fang else float(wert)


def rastziele(punkte, achse: str) -> list[float]:
    """Koordinaten der Rastpunkte (x, y) längs der Achse, sortiert und ohne Doppelte (auf 0,01 mm)."""
    i = achse_index(achse)
    return sorted({round(float(p[i]), 2) for p in punkte})


# Messung unter der Maus

@dataclass(frozen=True)
class Messung:
    """Stärke unter der Maus: `art` wand, boden, unter_hohlraum (Boden unter einem geschlossenen Hohlraum, etwa einem
    eingedruckten Magneten) oder decke; die Strecke von `a` nach `b` (u, v) in mm."""

    art: str
    wert_mm: float
    a: tuple[float, float]
    b: tuple[float, float]


def laeufe(ringe: list[np.ndarray], fest: float, senkrecht: bool) -> list[tuple[float, float]]:
    """Abschnitte im Material längs einer Geraden: waagrecht bei v = fest (Abschnitte in u) oder senkrecht bei
    u = fest (Abschnitte in v). Gerade/ungerade über alle Ringe."""
    schnitte = []
    a_i, b_i = (0, 1) if senkrecht else (1, 0)          # a_i: Koordinate, die fest ist; b_i: längs der Geraden
    for r in ringe:
        p, q = r, np.roll(r, -1, axis=0)
        pa, qa = p[:, a_i], q[:, a_i]
        kreuzt = (pa <= fest) != (qa <= fest)
        if not kreuzt.any():
            continue
        t = (fest - pa[kreuzt]) / (qa[kreuzt] - pa[kreuzt])
        schnitte.extend(p[kreuzt, b_i] + t * (q[kreuzt, b_i] - p[kreuzt, b_i]))
    schnitte.sort()
    return [(float(schnitte[i]), float(schnitte[i + 1])) for i in range(0, len(schnitte) - 1, 2)]


def _in(abschnitte: list[tuple[float, float]], x: float) -> tuple[float, float] | None:
    for a, b in abschnitte:
        if a <= x <= b:
            return a, b
    return None


def messen(q: Querschnitt, u: float, v: float) -> Messung | None:
    """Stärke des Materials unter dem Punkt (u, v): Ist der waagrechte Abschnitt kürzer als der senkrechte, eine Wand
    (waagrecht gemessen), sonst senkrecht: eine Decke, wenn unter dem Abschnitt nach einer Lücke wieder Material kommt
    (geschlossener Hohlraum darunter), „unter_hohlraum“, wenn erst darüber nach einer Lücke wieder Material kommt (die
    Haut unter einem eingedruckten Magneten), sonst ein Boden. None außerhalb des Materials."""
    if not q.ringe:
        return None
    senk = _in(laeufe(q.ringe, u, True), v)
    waag = _in(laeufe(q.ringe, v, False), u)
    if senk is None or waag is None:
        return None
    breite, hoehe = waag[1] - waag[0], senk[1] - senk[0]
    if breite < hoehe:
        return Messung("wand", breite, (waag[0], v), (waag[1], v))
    senkrecht = laeufe(q.ringe, u, True)
    if any(ab[1] < senk[0] - 1e-6 for ab in senkrecht):
        art = "decke"
    elif any(ab[0] > senk[1] + 1e-6 for ab in senkrecht):
        art = "unter_hohlraum"
    else:
        art = "boden"
    return Messung(art, hoehe, (u, senk[0]), (u, senk[1]))


def zu_duenn(m: Messung, steg_mm: float) -> bool:
    """Liegt die Messung unter ihrer Grenze (rot)? Wand: Mindeststeg, Decke DECKE_MIN_MM, Boden BODEN_MIN_MM, Boden
    unter einem Hohlraum UNTER_HOHLRAUM_MIN_MM. Toleranz 1 µm (Netz in float32, Hohlraum auf dem 0,2-mm-Raster)."""
    grenze = {"wand": steg_mm, "decke": DECKE_MIN_MM, "boden": BODEN_MIN_MM,
              "unter_hohlraum": UNTER_HOHLRAUM_MIN_MM}[m.art]
    return m.wert_mm < grenze - 1e-3


# Werkzeughöhe im Schnitt (Nacharbeit Block 146, 10.12.)
#
# Je Werkzeugtasche, die der Schnitt trifft und deren Werkzeug eine Höhe im Katalog hat: Linie auf Taschenboden plus
# Höhe, dazu der Abstand zur Oberkante (Überstand nach oben, Senkmaß nach unten, bündig unter BUENDIG_MM). Die Angaben
# zur Tasche (`werkzeug_taschen`) entstehen im Rechenprozess aus demselben Einsatz wie das Netz. Das Werkzeug liegt auf
# dem höchsten Material der ganzen Tasche auf (`auflagen`: Körper samt zweiter Farbe im Taschenumriss, RAND_MM nach
# innen, unter der Oberkante): ein Sockel hebt es, eine Mulde, Nut oder die Spielfuge einer Einlage darunter
# überbrückt es. Ein Schnitt allein kann das nicht entscheiden; so ist die Linie in jeder Lage des Schnitts gleich.
# Gerechnet wird die Auflage einmal je Netz beim ersten Schnitt. Eine zu tiefe Tasche wird nicht begrenzt, sie
# schneidet durch: ohne Material darunter gibt es keine Linie (`werkzeug_marken`).

BUENDIG_MM = 0.05            # |Werkzeugoberkante − Oberkante| darunter: bündig
RAND_MM = 0.5                # so weit innerhalb des Taschenumrisses zählt Material als Auflage (Wand, Fase, Rundung)


@dataclass(frozen=True)
class WerkzeugTasche:
    """Grundtasche eines Werkzeugs: Umriss wie gebaut (Ringe (x, y) im Bin, mit Offset und Inseln), Boden z der
    Grundtasche (Oberkante minus Taschentiefe), Oberkante z des Körpers ohne Lippe, Höhe des Werkzeugs im Katalog."""

    id: str
    name: str
    ringe: tuple
    boden_z: float
    oben_z: float
    hoehe_mm: float


@dataclass(frozen=True)
class WerkzeugMarke:
    """Werkzeughöhe in einem Schnitt: Abschnitte (u0, u1) der geschnittenen Tasche, Boden, Oberkante, Höhe (mm)."""

    id: str
    name: str
    abschnitte: tuple
    boden_z: float
    oben_z: float
    hoehe_mm: float

    @property
    def werkzeug_z(self) -> float:
        return self.boden_z + self.hoehe_mm

    @property
    def abstand_mm(self) -> float:
        """Werkzeugoberkante minus Oberkante: positiv Überstand, negativ Senkmaß."""
        return self.werkzeug_z - self.oben_z

    @property
    def art(self) -> str:
        """„ueberstand“, „senkmass“ oder „buendig“."""
        d = self.abstand_mm
        if abs(d) < BUENDIG_MM:
            return "buendig"
        return "ueberstand" if d > 0 else "senkmass"

    @property
    def u0(self) -> float:
        return min(a for a, _ in self.abschnitte)

    @property
    def u1(self) -> float:
        return max(b for _, b in self.abschnitte)


def werkzeug_taschen(einsatz, eintraege, oben_mm: float | None = None) -> list[WerkzeugTasche]:
    """Im Rechenprozess, zum Netz der Vorschau: Grundtaschen der Werkzeuge mit Höhe im Katalog (`Eintrag.hoehe_mm`),
    so wie der Netzkern sie baut (`einsatzmodell.bauform`, `netzkern.tasche_querschnitt`). Ohne Höhe keine Angabe.
    `oben_mm`: Oberkante der Schale, aus der das Netz entstand (sonst neu gerechnet)."""
    from . import einsatzmodell as em
    from . import netzkern as nk
    einsatz = em.bauform(einsatz)
    liste, _ = em.taschen(einsatz, eintraege)
    if not liste:
        return []
    oben = float(em.schale(einsatz, liste).oberkante_mm if oben_mm is None else oben_mm)
    ergebnis = []
    for t in liste:
        hoehe = getattr(t.eintrag, "hoehe_mm", None)
        if hoehe is None or hoehe <= 0:
            continue
        ringe = tuple(np.asarray(r, dtype=float) for r in nk.tasche_querschnitt(t).to_polygons() if len(r) >= 3)
        if ringe:
            ergebnis.append(WerkzeugTasche(t.platzierung.id, str(t.eintrag.name), ringe, oben - float(t.tiefe_mm),
                                           oben, float(hoehe)))
    return ergebnis


def _prisma(t: WerkzeugTasche, z0: float):
    """Taschenumriss RAND_MM nach innen (Inseln wachsen mit), von z0 bis knapp unter die Oberkante; None ohne Fläche."""
    import manifold3d as m3
    cs = m3.CrossSection([np.asarray(r, dtype=float) for r in t.ringe], m3.FillRule.EvenOdd)
    innen = cs.offset(-RAND_MM, m3.JoinType.Round, 2.0, 16)
    if innen.is_empty():
        innen = cs
    if innen.is_empty() or t.oben_z - 1e-3 <= z0:
        return None
    return innen.extrude(t.oben_z - 1e-3 - z0).translate((0.0, 0.0, z0))


def auflagen(koerper: list, taschen) -> dict:
    """Auflage je Werkzeugtasche (id → z): höchstes Material der Körper (`koerper_aus_netz`, zweite Farbe dabei, etwa
    eine Einlage) im Umriss der Tasche, RAND_MM nach innen, unter der Oberkante; None ohne Material darunter. Erst alle
    Taschen zusammen mit dem großen Körper geschnitten, dann das kleine Ergebnis je Tasche."""
    import manifold3d as m3
    taschen = list(taschen)
    if not taschen:
        return {}
    if not koerper:
        return {t.id: None for t in taschen}
    z0 = min(m.bounding_box()[2] for m, _f in koerper) - 1.0
    prismen = {t.id: _prisma(t, z0) for t in taschen}
    alle = [p for p in prismen.values() if p is not None]
    if not alle:
        return {t.id: None for t in taschen}
    zusammen = m3.Manifold.batch_boolean(alle, m3.OpType.Add) if len(alle) > 1 else alle[0]
    material = [m ^ zusammen for m, _f in koerper]
    material = [m for m in material if not m.is_empty()]
    ergebnis = {}
    for t in taschen:
        hoch = None
        p = prismen[t.id]
        for m in material if p is not None else ():
            stueck = m ^ p
            if not stueck.is_empty():
                z = float(stueck.bounding_box()[5])
                hoch = z if hoch is None else max(hoch, z)
        ergebnis[t.id] = hoch
    return ergebnis


def werkzeug_marken(q: Querschnitt, taschen) -> list[WerkzeugMarke]:
    """Werkzeughöhe je Tasche, die der Schnitt `q` trifft (Abschnitte kürzer als 0,2 mm zählen nicht), nach u
    sortiert. Boden ist die Auflage aus `q.auflagen`; fehlt sie (Netz nicht im Rechenprozess gemerkt), der Boden der
    Angabe. Ohne Material unter der Tasche (durchgeschnitten) keine Marke."""
    if q is None or q.leer or not taschen:
        return []
    unten = q.rahmen()[1]
    ergebnis = []
    for t in taschen:
        abschnitte = [(a, b) for a, b in laeufe(list(t.ringe), q.lage_mm, q.achse == "x") if b - a >= 0.2]
        if not abschnitte:
            continue
        boden = q.auflagen[t.id] if t.id in q.auflagen else float(t.boden_z)
        if boden is None or boden <= unten + 1e-3:
            continue
        ergebnis.append(WerkzeugMarke(t.id, t.name, tuple(abschnitte), boden, float(t.oben_z), float(t.hoehe_mm)))
    return sorted(ergebnis, key=lambda m: m.u0)
