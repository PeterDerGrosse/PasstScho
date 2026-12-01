# SPDX-License-Identifier: GPL-3.0-or-later
"""Raster und Ausrichten im Einsatz (Lastenheft der Suite S96, Block 128). Reine Rechnung ohne Qt.

Bezug jedes Elements ist sein achsparalleles Hüllrechteck in Koordinaten des Bins (mm, y nach oben): bei einem
Werkzeug die Tasche mit Offset in ihrer Drehung, bei mehreren gezogenen Elementen das gemeinsame Hüllrechteck.
`rasten` bekommt das Rechteck der gezogenen Auswahl an der Stelle, an der die Maus sie gerade hätte, und liefert den
Versatz, um den es einrastet, samt den Treffern für die Anzeige. x und y rasten unabhängig voneinander.

Einrastarten (je ein Schalter in `Einstellungen`):

- Raster: die Mitte des Rechtecks auf einen Rasterpunkt; Nullpunkt in der Mitte des Bins, Größe aus `GROESSEN`.
- Fluchten: Kanten auf Kanten (links/rechts, oben/unten, auch über Kreuz) und Mitte auf Mitte eines anderen
  Elements.
- Mittellinien: die Mitte des Rechtecks auf die Mittellinien des Bins.
- Gleiche Abstände: der Abstand zum Nachbarn gleicht dem eines anderen Paares in derselben Reihe, oder das Element
  steht mittig zwischen seinen beiden Nachbarn.

Fluchten, Mittellinien und Abstände fangen innerhalb von `fang_mm` (die Ansicht rechnet 8 px in mm um), bei
eingeschaltetem Raster höchstens im halben Rasterschritt, sonst schluckten sie bei kleiner Vergrößerung das Raster.
Sie gehen vor dem Raster: Liegt einer davon im Fang, gilt der nächste davon. Sonst springt die Mitte immer auf den
nächsten Rasterpunkt (Peter, Nacharbeit 28.11.2026). Gleich nahe Treffer erscheinen alle in der Anzeige. Der Rand des
Bins ist keine Einrastart.

Fluchten über Kreuz zwischen zwei Taschen (Werkzeugen) rasten im Abstand des Mindeststegs (`Bezuege.steg`) statt auf
Berührung, damit die Tasche nicht sofort rot wird; die Anzeige zeigt dann einen Maßpfeil mit dem Steg. Bei Formen,
Texten, Codes und Griffmulden bleibt es bei Berührung: Texte und Codes liegen auf der Oberfläche, Formen und Mulden
gehören meist zu einer Tasche und dürfen sie schneiden.

`Bezuege` bereitet die Rechtecke der übrigen Elemente einmal zu Beginn des Ziehens vor (auch die Abstände
benachbarter Paare), damit jede Mausbewegung nur noch vergleicht.

Dazu `ausrichten` und `verteilen` für das Rechtsklickmenü bei mehreren gewählten Elementen und `kante_rasten` für
Größengriffe (Kante auf die nächste Rasterlinie).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

Rechteck = tuple[float, float, float, float]      # x0, y0, x1, y1 mit x0 <= x1, y0 <= y1 (mm, y nach oben)
Punkt = tuple[float, float]

FANG_PX = 8                      # Fang in Bildschirmpixeln (S96)
GRID_MM = 42.0                   # Gridfinity-Einheit
# Rastergrößen: Schlüssel (so gespeichert) → mm. Reihenfolge wie in der Auswahl der Leiste
GROESSEN: dict[str, float] = {
    "1": 1.0, "2": 2.0, "2.5": 2.5, "5": 5.0, "10": 10.0,
    "42/2": GRID_MM / 2, "42/3": GRID_MM / 3, "42/4": GRID_MM / 4, "42/6": GRID_MM / 6,
}
GROESSE_STANDARD = "5"
EPS = 1e-6

RASTER, FLUCHT, MITTE, ABSTAND = "raster", "flucht", "mitte", "abstand"     # Arten der Treffer
FACH_MITTE, FACH_RAND = "fach_mitte", "fach_rand"   # Kandidaten im Bin mit Fächern (Block 136), angezeigt als MITTE/FLUCHT
MARKE_MITTE, MARKE_KANTE = "mitte", "kante"                                 # Kreis bzw. Quadrat in der Anzeige


@dataclass(frozen=True)
class Einstellungen:
    """Schalter der Leiste (S96), gespeichert je Rechner in den Optionen. Alles aus heißt frei."""
    raster: bool = True
    groesse: str = GROESSE_STANDARD
    fluchten: bool = True
    mittellinien: bool = True
    abstaende: bool = True

    @property
    def frei(self) -> bool:
        return not (self.raster or self.fluchten or self.mittellinien or self.abstaende)

    @property
    def schritt_mm(self) -> float:
        return GROESSEN.get(self.groesse, GROESSEN[GROESSE_STANDARD])

    def nach_dict(self) -> dict:
        return {"raster": self.raster, "groesse": self.groesse, "fluchten": self.fluchten,
                "mittellinien": self.mittellinien, "abstaende": self.abstaende}

    @classmethod
    def aus_dict(cls, d, vorgabe: Einstellungen | None = None) -> Einstellungen:
        """Aus den Einstellungen; Unlesbares fällt auf `vorgabe` (sonst die eingebaute) zurück."""
        basis = vorgabe if vorgabe is not None else cls()
        if not isinstance(d, dict):
            return basis
        werte = {}
        for name in ("raster", "fluchten", "mittellinien", "abstaende"):
            if isinstance(d.get(name), bool):
                werte[name] = d[name]
        if isinstance(d.get("groesse"), str) and d["groesse"] in GROESSEN:
            werte["groesse"] = d["groesse"]
        return replace(basis, **werte)

    def wirksam(self, groesse_automatisch: bool) -> Einstellungen:
        """Mit „Größe automatisch“ sind Raster und Mittellinien gesperrt (Peter, 28.11.2026): der Bin rückt die
        Werkzeuge nach dem Loslassen ohnehin mittig. Fluchten und Abstände bleiben."""
        return replace(self, raster=False, mittellinien=False) if groesse_automatisch else self

    @classmethod
    def aus(cls) -> Einstellungen:
        """Alle Einrastarten aus (frei); die Größe bleibt die eingebaute."""
        return cls(raster=False, fluchten=False, mittellinien=False, abstaende=False)


STANDARD = Einstellungen()       # Vorgabe ohne gespeicherte Einstellung (Tests setzen hier `Einstellungen.aus()`)


def standard() -> Einstellungen:
    """Vorgabe zur Laufzeit gelesen (Tests ersetzen `STANDARD`)."""
    return STANDARD


@dataclass(frozen=True)
class Treffer:
    """Ein Grund, aus dem gerade eingerastet wird, mit allem, was die Anzeige braucht (Koordinaten des Bins).

    `achse` "x": gleiche x-Werte (senkrechte Linie), "y": gleiche y-Werte (waagrechte Linie). `linie`: gestrichelte
    Linie vom gezogenen zum Bezugselement; `marken`: (Punkt, Art) an ihren Enden; `pfeile`: Maßpfeile bei gleichen
    Abständen (und beim Steg zwischen Taschen) mit `wert` in mm; `orte`: je Pfeil eine Stelle außerhalb der beiden
    Elemente (über ihnen bzw. rechts daneben) für den Wert, wenn die Lücke für ihn zu schmal ist."""
    art: str
    achse: str
    linie: tuple[Punkt, Punkt] | None = None
    marken: tuple[tuple[Punkt, str], ...] = ()
    pfeile: tuple[tuple[Punkt, Punkt], ...] = ()
    wert: float | None = None
    orte: tuple[Punkt, ...] = ()


@dataclass(frozen=True)
class Ergebnis:
    dx: float = 0.0
    dy: float = 0.0
    treffer: tuple[Treffer, ...] = ()

    @property
    def art_x(self) -> str | None:
        return next((t.art for t in self.treffer if t.achse == "x"), None)

    @property
    def art_y(self) -> str | None:
        return next((t.art for t in self.treffer if t.achse == "y"), None)


# Rechtecke

def huelle(rechtecke) -> Rechteck:
    """Gemeinsames Hüllrechteck mehrerer Rechtecke (Gruppe)."""
    r = list(rechtecke)
    if not r:
        raise ValueError("keine Rechtecke")
    return (min(a[0] for a in r), min(a[1] for a in r), max(a[2] for a in r), max(a[3] for a in r))


def huelle_punkte(punkte, aufweitung: float = 0.0) -> Rechteck:
    """Achsparalleles Hüllrechteck einer Punktfolge (etwa die gedrehte Kontur eines Werkzeugs), um `aufweitung`
    (Offset) größer: Das Hüllrechteck einer um r aufgeweiteten Kontur ist das der Kontur um r größer."""
    xs = [float(p[0]) for p in punkte]
    ys = [float(p[1]) for p in punkte]
    if not xs:
        raise ValueError("keine Punkte")
    return (min(xs) - aufweitung, min(ys) - aufweitung, max(xs) + aufweitung, max(ys) + aufweitung)


def verschoben(r: Rechteck, dx: float, dy: float) -> Rechteck:
    return (r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy)


def _lo(r: Rechteck, a: int) -> float:
    return r[a]


def _hi(r: Rechteck, a: int) -> float:
    return r[a + 2]


def _mi(r: Rechteck, a: int) -> float:
    return (r[a] + r[a + 2]) / 2


def _ueberlappen(r: Rechteck, s: Rechteck, a: int) -> bool:
    """Überlappen sich r und s auf Achse a (Berühren genügt nicht)?"""
    return min(_hi(r, a), _hi(s, a)) - max(_lo(r, a), _lo(s, a)) > EPS


def _punkt(a: int, wert: float, quer: float) -> Punkt:
    return (wert, quer) if a == 0 else (quer, wert)


# Vorbereitung

@dataclass
class Bezuege:
    """Rechtecke der übrigen Elemente und die Mitte des Bins, einmal zu Beginn des Ziehens vorbereitet.

    `bin_rechteck`: sichtbarer Körper des Bins (für die Länge der Mittellinien), `mitte`: Nullpunkt des Rasters und
    Lage der Mittellinien. `paare[a]`: Abstände benachbarter Paare auf Achse a (0 = x, 1 = y) als (Abstand, links,
    rechts), nur Paare, die sich quer dazu überlappen. `taschen`: je Rechteck, ob es eine Tasche (ein Werkzeug) ist;
    `steg`: Mindeststeg des Einsatzes für Fluchten über Kreuz zwischen Taschen."""
    rechtecke: list[Rechteck]
    bin_rechteck: Rechteck = (0.0, 0.0, 0.0, 0.0)
    mitte: Punkt = (0.0, 0.0)
    paare: tuple[list, list] = field(default_factory=lambda: ([], []))
    taschen: list[bool] | None = None
    steg: float = 0.0
    # Block 136: lichte Flächen der Fächer im Bin mit Fächern; die Mitte rastet an der Fachmitte (mit
    # „Mittellinien“), Kanten an den Fachrändern (mit „Fluchten“), jeweils im Fach unter der Mitte des Elements
    faecher: list[Rechteck] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.rechtecke = [tuple(float(v) for v in r) for r in self.rechtecke]
        self.faecher = [tuple(float(v) for v in r) for r in self.faecher]
        self.taschen = [bool(t) for t in self.taschen] if self.taschen is not None else [False] * len(self.rechtecke)
        if len(self.taschen) != len(self.rechtecke):
            raise ValueError("taschen und rechtecke verschieden lang")
        self.paare = (self._paare(0), self._paare(1))

    def _paare(self, a: int) -> list[tuple[float, Rechteck, Rechteck]]:
        q = 1 - a
        paare = []
        for p in self.rechtecke:
            rechts = [s for s in self.rechtecke if s is not p and _lo(s, a) >= _hi(p, a) - EPS and _ueberlappen(p, s, q)]
            if not rechts:
                continue
            nachbar = min(rechts, key=lambda s: _lo(s, a))
            abstand = _lo(nachbar, a) - _hi(p, a)
            if abstand > EPS:
                paare.append((abstand, p, nachbar))
        return paare


# Rasten

@dataclass(frozen=True)
class _Kandidat:
    d: float
    art: str
    daten: tuple = ()


def _kandidaten(r: Rechteck, b: Bezuege, e: Einstellungen, a: int, fang: float,
                tasche: bool = False) -> list[_Kandidat]:
    """Fluchten, Mittellinien und gleiche Abstände auf Achse a, die im Fang liegen."""
    erg: list[_Kandidat] = []
    punktfoermig = _hi(r, a) - _lo(r, a) < EPS
    if e.fluchten:
        # Kanten fluchten mit Kanten (auch über Kreuz, zwischen Taschen im Abstand des Stegs), Mitte mit Mitte; ein
        # Punkt mit Kanten und Mitten. Ziel: (Wert, Marke, Kante des Bezugs, Abstand dazu)
        for s, s_tasche in zip(b.rechtecke, b.taschen):
            steg = b.steg if tasche and s_tasche and b.steg > 0 else 0.0
            lo_s, hi_s, mi_s = _lo(s, a), _hi(s, a), _mi(s, a)
            if punktfoermig:
                paare = [(_mi(r, a), MARKE_MITTE, (lo_s, MARKE_KANTE, lo_s, 0.0)),
                         (_mi(r, a), MARKE_MITTE, (hi_s, MARKE_KANTE, hi_s, 0.0)),
                         (_mi(r, a), MARKE_MITTE, (mi_s, MARKE_MITTE, mi_s, 0.0))]
            else:
                paare = [(_lo(r, a), MARKE_KANTE, (lo_s, MARKE_KANTE, lo_s, 0.0)),
                         (_lo(r, a), MARKE_KANTE, (hi_s + steg, MARKE_KANTE, hi_s, steg)),
                         (_hi(r, a), MARKE_KANTE, (lo_s - steg, MARKE_KANTE, lo_s, steg)),
                         (_hi(r, a), MARKE_KANTE, (hi_s, MARKE_KANTE, hi_s, 0.0)),
                         (_mi(r, a), MARKE_MITTE, (mi_s, MARKE_MITTE, mi_s, 0.0))]
            for wr, kr, (ws, ks, kante_s, abstand) in paare:
                d = ws - wr
                if abs(d) <= fang:
                    erg.append(_Kandidat(d, FLUCHT, (s, ws, kr, ks, kante_s, abstand)))
    if e.mittellinien:
        d = b.mitte[a] - _mi(r, a)
        if abs(d) <= fang:
            erg.append(_Kandidat(d, MITTE, ()))
    erg += _fach_kandidaten(r, b, e, a, fang, punktfoermig)
    if e.abstaende and not punktfoermig:
        erg += _abstaende(r, b, a, fang)
    return erg


def _fach_kandidaten(r: Rechteck, b: Bezuege, e: Einstellungen, a: int, fang: float,
                     punktfoermig: bool) -> list[_Kandidat]:
    """Fachmitte und Fachrand (Block 136) im Fach, in dem die Mitte des Rechtecks liegt."""
    erg: list[_Kandidat] = []
    mx, my = _mi(r, 0), _mi(r, 1)
    for f in b.faecher:
        if not (f[0] - EPS <= mx <= f[2] + EPS and f[1] - EPS <= my <= f[3] + EPS):
            continue
        if e.mittellinien:
            d = _mi(f, a) - _mi(r, a)
            if abs(d) <= fang:
                erg.append(_Kandidat(d, FACH_MITTE, (f, _mi(f, a))))
        if e.fluchten:
            ziele = ([(_mi(r, a), _lo(f, a)), (_mi(r, a), _hi(f, a))] if punktfoermig else
                     [(_lo(r, a), _lo(f, a)), (_hi(r, a), _hi(f, a))])
            for wr, ws in ziele:
                d = ws - wr
                if abs(d) <= fang:
                    erg.append(_Kandidat(d, FACH_RAND, (f, ws)))
    return erg


def _abstaende(r: Rechteck, b: Bezuege, a: int, fang: float) -> list[_Kandidat]:
    q = 1 - a
    reihe = [s for s in b.rechtecke if _ueberlappen(r, s, q)]
    links = [s for s in reihe if _hi(s, a) <= _mi(r, a)]
    rechts = [s for s in reihe if _lo(s, a) >= _mi(r, a)]
    nl = max(links, key=lambda s: _hi(s, a)) if links else None
    nr = min(rechts, key=lambda s: _lo(s, a)) if rechts else None
    erg: list[_Kandidat] = []
    for abstand, p, s in b.paare[a]:
        if nl is not None:
            d = _hi(nl, a) + abstand - _lo(r, a)
            if abs(d) <= fang:
                erg.append(_Kandidat(d, ABSTAND, ("links", nl, abstand, p, s)))
        if nr is not None:
            d = _lo(nr, a) - abstand - _hi(r, a)
            if abs(d) <= fang:
                erg.append(_Kandidat(d, ABSTAND, ("rechts", nr, abstand, p, s)))
    if nl is not None and nr is not None:
        luecke = (_lo(nr, a) - _hi(nl, a) - (_hi(r, a) - _lo(r, a))) / 2
        if luecke > EPS:
            d = _hi(nl, a) + luecke - _lo(r, a)
            if abs(d) <= fang:
                erg.append(_Kandidat(d, ABSTAND, ("zwischen", nl, luecke, nr, None)))
    return erg


def _quer_mitte(r: Rechteck, s: Rechteck, q: int) -> float:
    """Mitte der Überlappung zweier Rechtecke quer zur Achse (dort stehen die Maßpfeile)."""
    lo, hi = max(_lo(r, q), _lo(s, q)), min(_hi(r, q), _hi(s, q))
    return (lo + hi) / 2 if hi >= lo else (_mi(r, q) + _mi(s, q)) / 2


def _pfeil(a: int, links: Rechteck, rechts: Rechteck, von: float | None = None,
           bis: float | None = None) -> tuple[tuple[Punkt, Punkt], Punkt]:
    """Maßpfeil zwischen zwei Rechtecken (von der rechten Kante des linken zur linken des rechten) und die Stelle für
    seinen Wert außerhalb beider: über ihnen (Achse x) bzw. rechts daneben (Achse y)."""
    q = 1 - a
    quer = _quer_mitte(links, rechts, q)
    von = _hi(links, a) if von is None else von
    bis = _lo(rechts, a) if bis is None else bis
    aussen = max(_hi(links, q), _hi(rechts, q))
    return (_punkt(a, von, quer), _punkt(a, bis, quer)), _punkt(a, (von + bis) / 2, aussen)


def _treffer(k: _Kandidat, r: Rechteck, b: Bezuege, a: int) -> Treffer:
    """Treffer für die Anzeige; `r` ist das schon eingerastete Rechteck."""
    achse = "x" if a == 0 else "y"
    q = 1 - a
    if k.art == FLUCHT:
        s, wert, kr, ks, kante_s, abstand = k.daten
        von, nach = _punkt(a, wert, _mi(r, q)), _punkt(a, wert, _mi(s, q))
        if abstand > EPS:                       # Steg zwischen Taschen: Maßpfeil von der Kante des Nachbarn
            links, rechts = (s, r) if kante_s < wert else (r, s)
            pfeil, ort = _pfeil(a, links, rechts, min(kante_s, wert), max(kante_s, wert))
            return Treffer(FLUCHT, achse, None, ((von, kr),), (pfeil,), abstand, (ort,))
        return Treffer(FLUCHT, achse, (von, nach), ((von, kr), (nach, ks)))
    if k.art in (FACH_MITTE, FACH_RAND):            # Linie über das Fach, Anzeige wie Mittellinie bzw. Flucht
        f, wert = k.daten
        linie = (_punkt(a, wert, _lo(f, q)), _punkt(a, wert, _hi(f, q)))
        marke = MARKE_MITTE if k.art == FACH_MITTE else MARKE_KANTE
        return Treffer(MITTE if k.art == FACH_MITTE else FLUCHT, achse, linie,
                       ((_punkt(a, wert, _mi(r, q)), marke),))
    if k.art == MITTE:
        wert = b.mitte[a]
        br = b.bin_rechteck
        linie = (_punkt(a, wert, _lo(br, q)), _punkt(a, wert, _hi(br, q)))
        return Treffer(MITTE, achse, linie, ((_punkt(a, wert, _mi(r, q)), MARKE_MITTE),))
    if k.art == ABSTAND:
        seite, n, abstand, p, s = k.daten
        if seite == "links":
            pfeile = (_pfeil(a, n, r), _pfeil(a, p, s))
        elif seite == "rechts":
            pfeile = (_pfeil(a, r, n), _pfeil(a, p, s))
        else:
            pfeile = (_pfeil(a, n, r), _pfeil(a, r, p))
        # doppelte Pfeile (das Paar ist der Nachbar selbst und dessen Nachbar) nur einmal
        eindeutig: dict = {}
        for pf, ort in pfeile:
            eindeutig.setdefault(tuple((round(x, 6), round(y, 6)) for x, y in pf), ort)
        return Treffer(ABSTAND, achse, None, (), tuple(eindeutig), abstand, tuple(eindeutig.values()))
    return Treffer(RASTER, achse, None, ((_punkt(a, _mi(r, a), _mi(r, q)), MARKE_MITTE),))


def _achse(r: Rechteck, b: Bezuege, e: Einstellungen, a: int, fang: float,
           tasche: bool = False) -> tuple[float, list[_Kandidat]]:
    if e.raster:                                # Fluchten schlucken das Raster sonst bei kleiner Vergrößerung
        fang = min(fang, e.schritt_mm / 2)
    kandidaten = _kandidaten(r, b, e, a, fang, tasche)
    if kandidaten:                              # Flucht, Mittellinie, Abstand im Fang: vor dem Raster
        bester = min(abs(k.d) for k in kandidaten)
        gleich = [k for k in kandidaten if abs(abs(k.d) - bester) < EPS]
        d = gleich[0].d
        return d, [k for k in gleich if abs(k.d - d) < EPS]
    if e.raster:
        g = e.schritt_mm
        m = b.mitte[a]
        ziel = m + round((_mi(r, a) - m) / g) * g
        d = ziel - _mi(r, a)                    # Raster an: die Mitte springt immer auf den nächsten Punkt
        return d, [_Kandidat(d, RASTER)]
    return 0.0, []


def rasten(rechteck: Rechteck, bezuege: Bezuege, einstellungen: Einstellungen, fang_mm: float,
           frei: bool = False, tasche: bool = False) -> Ergebnis:
    """Versatz (dx, dy), um den die gezogene Auswahl mit diesem Hüllrechteck einrastet, und die Treffer. `frei` (Alt)
    oder alle Schalter aus: kein Versatz, keine Treffer. Ein Rechteck ohne Ausdehnung ist ein Punkt (Anlegen eines
    Texts, Ecke einer Form): Er rastet mit seiner Mitte an Kanten und Mitten, gleiche Abstände gibt es für ihn nicht.
    `tasche`: die Auswahl sind Werkzeuge (Fluchten über Kreuz zu anderen Taschen im Abstand des Stegs)."""
    if frei or einstellungen.frei:
        return Ergebnis()
    r = tuple(float(v) for v in rechteck)
    dx, kx = _achse(r, bezuege, einstellungen, 0, fang_mm, tasche)
    dy, ky = _achse(r, bezuege, einstellungen, 1, fang_mm, tasche)
    fertig = verschoben(r, dx, dy)
    treffer = [_treffer(k, fertig, bezuege, 0) for k in kx] + [_treffer(k, fertig, bezuege, 1) for k in ky]
    eindeutig = tuple(dict.fromkeys(treffer))
    return Ergebnis(dx, dy, eindeutig)


def punkt_rasten(punkt: Punkt, bezuege: Bezuege, einstellungen: Einstellungen, fang_mm: float,
                 frei: bool = False) -> tuple[Punkt, Ergebnis]:
    """Einen Punkt rasten (Anlegen: Mitte eines Texts oder Codes, Startpunkt einer Form oder Mulde)."""
    x, y = float(punkt[0]), float(punkt[1])
    erg = rasten((x, y, x, y), bezuege, einstellungen, fang_mm, frei)
    return (x + erg.dx, y + erg.dy), erg


def kante_rasten(mitte: float, halb: float, einstellungen: Einstellungen, ursprung: float = 0.0,
                 minimum: float = 0.0, frei: bool = False, richtung: float = 1.0) -> float:
    """Größengriff (S96): halbe Ausdehnung so, dass die Kante `mitte + richtung · halb` auf der nächsten Rasterlinie
    liegt (`richtung` ±1: Seite des Griffs). Ohne Raster oder mit `frei` unverändert; nie kleiner als `minimum`
    (dann die nächste Linie weiter außen)."""
    if frei or not einstellungen.raster:
        return halb
    g = einstellungen.schritt_mm
    kante = ursprung + round((mitte + richtung * halb - ursprung) / g) * g
    neu = (kante - mitte) * richtung
    while neu < minimum - EPS:
        neu += g
    return neu


# Ausrichten und Verteilen (Rechtsklickmenü bei Mehrfachauswahl)

AUSRICHTEN = ("links", "rechts", "oben", "unten", "mitte_waagrecht", "mitte_senkrecht")


def ausrichten(rechtecke: list[Rechteck], art: str) -> list[Punkt]:
    """Versatz (dx, dy) je Rechteck. links/rechts/oben/unten: bündig an der äußersten Kante der Gruppe (oben ist
    das größte y); mitte_waagrecht: Mitten auf einer Waagrechten (gleiches y), mitte_senkrecht: Mitten übereinander
    (gleiches x), jeweils auf der Mitte des gemeinsamen Hüllrechtecks."""
    if art not in AUSRICHTEN:
        raise ValueError(art)
    if not rechtecke:
        return []
    h = huelle(rechtecke)
    erg = []
    for r in rechtecke:
        dx = dy = 0.0
        if art == "links":
            dx = h[0] - r[0]
        elif art == "rechts":
            dx = h[2] - r[2]
        elif art == "unten":
            dy = h[1] - r[1]
        elif art == "oben":
            dy = h[3] - r[3]
        elif art == "mitte_waagrecht":
            dy = _mi(h, 1) - _mi(r, 1)
        else:
            dx = _mi(h, 0) - _mi(r, 0)
        erg.append((dx, dy))
    return erg


def verteilen(rechtecke: list[Rechteck], achse: str) -> list[Punkt]:
    """Versatz je Rechteck für gleichmäßiges Verteilen entlang `achse` ("x" waagrecht, "y" senkrecht): die beiden
    äußeren bleiben, dazwischen werden die Abstände gleich (nach der Lage der Mitten geordnet). Unter drei Rechtecken
    ändert sich nichts."""
    a = 0 if achse == "x" else 1
    n = len(rechtecke)
    erg = [(0.0, 0.0)] * n
    if n < 3:
        return erg
    folge = sorted(range(n), key=lambda i: (_mi(rechtecke[i], a), i))
    erstes, letztes = rechtecke[folge[0]], rechtecke[folge[-1]]
    summe = sum(_hi(rechtecke[i], a) - _lo(rechtecke[i], a) for i in folge)
    luecke = (_hi(letztes, a) - _lo(erstes, a) - summe) / (n - 1)
    pos = _hi(erstes, a) + luecke
    for i in folge[1:-1]:
        r = rechtecke[i]
        d = pos - _lo(r, a)
        erg[i] = (d, 0.0) if a == 0 else (0.0, d)
        pos += _hi(r, a) - _lo(r, a) + luecke
    return erg
