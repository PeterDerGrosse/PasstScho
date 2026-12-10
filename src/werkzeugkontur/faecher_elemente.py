# SPDX-License-Identifier: GPL-3.0-or-later
"""Formen, Texte und Codes im Bin mit Fächern (Block 136). Ohne Qt und ohne build123d.

Regeln (Grilling mit Peter, 30.11.2026):

- Jedes Element liegt ganz in einem Fach, gemessen an der lichten Fläche des Fachs (bis zur Fläche der Trennwand bzw.
  zum Innenrand samt Eckenrundung). Eine erhöhende Form darf eine Wand berühren und verschmilzt mit ihr; sie darf bis
  zur Mittellinie der Wand reichen, nicht darüber hinaus ins Nachbarfach. Sonst ist das Element rot und wird nicht
  gebaut (wie ein Zapfen, der entfällt). Die Lage steht in Koordinaten des Bins: Werden Wände verschoben oder neu
  geteilt, bleibt das Element stehen und wird gegebenenfalls rot.
- Tiefe und Höhe zählen ab dem Fachboden. Vertieft reicht ein Element nur in den Fachboden, nie ins Fußprofil: unter
  der tiefsten Stelle bleiben `gridmass.BODEN_UNTER_MAGNET_MM` über dem Fuß bzw. über einem Magnet- oder Schraubloch
  unter dem Element (`untergrenze_z`), bei einer Form mit farbigem Boden unter dessen Farbschicht. Bleibt keine
  Tiefe, wird die Form nicht gebaut. Erhöhend höchstens bis zur Oberkante der Trennwände (mit Lippe `TRENNWAND_UNTER_LIPPE_MM` darunter).
  Zu tief oder zu hoch: begrenzt, mit gelbem Hinweis, der den nötigen Boden nennt.

Die Flächen sind konvex (Rechteck geschnitten mit dem abgerundeten Innenraum); es genügt, die Ecken eines Umrisses zu
prüfen.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import faecher as fc
from . import gridmass as gm
from . import schubladenplan as sp

TOLERANZ_MM = 1e-3
TIEFE_NEU_MM = 1.0               # neue vertiefte Form im Fach, wenn der Boden mehr nicht hergibt (dann begrenzt)

# Gründe, warum ein Element nicht gebaut wird
AUSSERHALB = "fach_ausserhalb"   # Mitte in keinem Fach (auf einer Wand, außerhalb des Innenraums)
RAND = "fach_rand"               # reicht über das Fach hinaus
SCOOP = "fach_scoop"             # liegt auf der Rampe eines Scoops (Block 136, Merge der Spuren A und B)
SCOOP_FLAECHE_MIN_MM2 = 1e-6     # gemeinsame Fläche mit der Rampe, ab der ein Element auf ihr liegt


@dataclass(frozen=True)
class FachFlaeche:
    """Ein Fach im Koordinatensystem des Bins: `lichte` Fläche bis zu den Wandflächen, `bis_mitte` bis zu den
    Mittellinien der Wände bzw. eine halbe Außenwand in die Außenwand (Grenze für erhöhende Formen). `zwickel`: die
    gerundeten Ecken des Fachs (Radius der Trennwände, Block 140); die lichte Fläche bleibt mit ihnen konvex."""
    id: str
    lichte: sp.Rechteck
    bis_mitte: sp.Rechteck
    zwickel: tuple = ()


def flaechen(einsatz) -> list[FachFlaeche]:
    """Fächer des Einsatzes als Flächen im Bin; leer ohne Fächer."""
    plan = fc.plan_fuer(einsatz)
    if plan is None:
        return []
    raum = fc.innenraum(einsatz)
    return plan_flaechen(plan, (raum.x0, raum.y0))


def plan_flaechen(plan: fc.Faecherplan, ursprung: tuple[float, float]) -> list[FachFlaeche]:
    """Fächer eines Plans als Flächen im Bin; `ursprung`: Innenecke vorne links (`faecher.innenraum`)."""
    h, a = fc.wanddicke(plan) / 2, gm.BIN_WAND_MM / 2
    je_fach: dict[str, list[fc.Zwickel]] = {}
    for z in fc.zwickel_im_plan(plan):
        je_fach.setdefault(z.feld_id, []).append(fc.Zwickel(z.feld_id, z.x + ursprung[0], z.y + ursprung[1], z.sx,
                                                            z.sy, z.radius_mm))
    ergebnis = []
    for lage in plan.felder():
        r = lage.rechteck
        rand = [fc._ist_rand(plan, sp.X, r.x0), fc._ist_rand(plan, sp.Y, r.y0), fc._ist_rand(plan, sp.X, r.x1),
                fc._ist_rand(plan, sp.Y, r.y1)]
        x0, y0, x1, y1 = ursprung[0] + r.x0, ursprung[1] + r.y0, ursprung[0] + r.x1, ursprung[1] + r.y1
        lichte = sp.Rechteck(x0 + (0 if rand[0] else h), y0 + (0 if rand[1] else h), x1 - (0 if rand[2] else h),
                             y1 - (0 if rand[3] else h))
        mitte = sp.Rechteck(x0 - (a if rand[0] else 0), y0 - (a if rand[1] else 0), x1 + (a if rand[2] else 0),
                            y1 + (a if rand[3] else 0))
        ergebnis.append(FachFlaeche(lage.id, lichte, mitte, tuple(je_fach.get(lage.id, ()))))
    return ergebnis


def _im_rechteck(p: np.ndarray, r: sp.Rechteck, tol: float = TOLERANZ_MM) -> np.ndarray:
    return ((p[:, 0] >= r.x0 - tol) & (p[:, 0] <= r.x1 + tol) & (p[:, 1] >= r.y0 - tol) & (p[:, 1] <= r.y1 + tol))


def _im_innenraum(einsatz, p: np.ndarray, aufweitung: float = 0.0, tol: float = TOLERANZ_MM) -> np.ndarray:
    """Liegen die Punkte im abgerundeten Innenraum (um `aufweitung` nach außen versetzt)?"""
    r = fc.innenraum(einsatz)
    ecke = fc.eckradius_mm() + aufweitung
    cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
    hx, hy = r.breite / 2 + aufweitung - ecke, r.tiefe / 2 + aufweitung - ecke
    dx = np.maximum(np.abs(p[:, 0] - cx) - hx, 0.0)
    dy = np.maximum(np.abs(p[:, 1] - cy) - hy, 0.0)
    return (np.hypot(dx, dy) <= ecke + tol) & (np.abs(p[:, 0] - cx) <= hx + ecke + tol) \
        & (np.abs(p[:, 1] - cy) <= hy + ecke + tol)


def fach_an(einsatz, punkt, faecher: list[FachFlaeche] | None = None) -> FachFlaeche | None:
    """Fach, in dessen lichter Fläche der Punkt liegt; None auf einer Wand oder außerhalb."""
    p = np.asarray(punkt, dtype=float).reshape(1, 2)
    for f in faecher if faecher is not None else flaechen(einsatz):
        if _im_rechteck(p, f.lichte, 0.0)[0] and _im_innenraum(einsatz, p, 0.0, 0.0)[0]:
            return f
    return None


def lage_pruefen(einsatz, mitte, umriss, erhoehend: bool = False, faecher: list[FachFlaeche] | None = None,
                 rampen: list[sp.Rechteck] | None = None) -> tuple[str | None, str | None]:
    """(Fach, Grund) eines Elements mit Mitte und Umriss (Ecken, im Bin): das Fach, in dem es ganz liegt, und None;
    sonst das Fach unter der Mitte (oder None) und `AUSSERHALB` bzw. `RAND`. Eine erhöhende Form darf bis zur
    Mittellinie der Wände reichen. Liegt es ganz im Fach, aber auf der Rampe eines Scoops (`rampen`, ohne Angabe die
    gebauten Scoops des Einsatzes), ist der Grund `SCOOP`."""
    if faecher is None:
        faecher = flaechen(einsatz)
    fach, grund = _lage_im_fach(einsatz, mitte, umriss, erhoehend, faecher)
    if grund is None and fach is not None:
        if rampen is None:
            rampen = scoop_rampen(einsatz)
        if auf_rampe(umriss, rampen):
            return fach, SCOOP
    return fach, grund


def scoop_rampen(einsatz) -> list[sp.Rechteck]:
    """Rampen der gebauten Scoops von oben (achsparallele Rechtecke im Bin, `faecher.scoops_wirksam`)."""
    return [s.flaeche for s in fc.scoops_wirksam(einsatz)] if einsatz.faecher is not None else []


def flaeche_im_rechteck(umriss, x0: float, y0: float, x1: float, y1: float) -> float:
    """Fläche des Polygons `umriss` innerhalb des achsparallelen Rechtecks (Sutherland-Hodgman an den vier Kanten,
    dann Gaußsche Fläche). Bündige und deckungsgleiche Kanten zählen richtig; nur Berühren ergibt 0."""
    punkte = _im_rechteck_geschnitten(umriss, x0, y0, x1, y1)
    if len(punkte) < 3:
        return 0.0
    q = np.asarray(punkte)
    return float(abs(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1))) / 2)


def _im_rechteck_geschnitten(umriss, x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    """Polygon `umriss` am geschlossenen achsparallelen Rechteck geschnitten (Sutherland-Hodgman an den vier Kanten);
    Punkte auf dem Rand bleiben."""
    punkte = [tuple(map(float, q)) for q in np.asarray(umriss, dtype=float).reshape(-1, 2)]
    for achse, grenze, innen_groesser in ((0, x0, True), (0, x1, False), (1, y0, True), (1, y1, False)):
        if not punkte:
            return []

        def drin(q):
            return q[achse] >= grenze if innen_groesser else q[achse] <= grenze

        def schnitt(a, b):
            t = (grenze - a[achse]) / (b[achse] - a[achse])
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        neu = []
        for k, b in enumerate(punkte):
            a = punkte[k - 1]
            if drin(b):
                if not drin(a):
                    neu.append(schnitt(a, b))
                neu.append(b)
            elif drin(a):
                neu.append(schnitt(a, b))
        punkte = neu
    return punkte


def im_zwickel(umriss, zwickel) -> bool:
    """Reicht der Umriss in das Material eines der Zwickel (gerundete Fachecken, Block 140)? Der Umriss wird am
    geschlossenen Quadrat des Zwickels geschnitten; der Abstand zur Kreismitte ist konvex, also liegt der fernste Punkt
    des Schnitts auf einer seiner Ecken. Liegt eine davon mehr als `TOLERANZ_MM` hinter dem Bogen, reicht der Umriss
    hinein, auch bündig an den Wandflächen und mit einer Kante quer durch den Zwickel ohne Ecke darin."""
    for z in zwickel:
        q = z.rechteck()
        cx, cy = z.mitte
        punkte = _im_rechteck_geschnitten(umriss, q.x0 - TOLERANZ_MM, q.y0 - TOLERANZ_MM, q.x1 + TOLERANZ_MM,
                                          q.y1 + TOLERANZ_MM)
        if punkte and max(math.hypot(x - cx, y - cy) for x, y in punkte) > z.radius_mm + TOLERANZ_MM:
            return True
    return False


def auf_rampe(umriss, rampen) -> bool:
    """Teilt der Umriss Fläche mit einer der Rampen? Nur Berühren zählt nicht. Rampen sind achsparallele Rechtecke
    (Scoops der Fächer) oder Scoops an Rechteck-Formen (`form_scoop.FormScoopLage`, Block 140, auch gedreht)."""
    return any((r.anteil(umriss) if hasattr(r, "anteil") else flaeche_im_rechteck(umriss, r.x0, r.y0, r.x1, r.y1))
               > SCOOP_FLAECHE_MIN_MM2 for r in rampen)


def _lage_im_fach(einsatz, mitte, umriss, erhoehend: bool,
                  faecher: list[FachFlaeche]) -> tuple[str | None, str | None]:
    p = np.asarray(umriss, dtype=float).reshape(-1, 2)
    m = np.asarray(mitte, dtype=float).reshape(1, 2)
    fach = fach_an(einsatz, m, faecher)
    if fach is None and erhoehend:
        # die Mitte einer erhöhenden Form darf auf der Wand liegen, solange die Form nicht übers Fach hinausreicht
        for f in faecher:
            if _im_rechteck(p, f.bis_mitte).all() and _im_innenraum(einsatz, p, gm.BIN_WAND_MM / 2).all():
                return f.id, None
        return None, AUSSERHALB
    if fach is None:
        return None, AUSSERHALB
    if erhoehend:
        ok = _im_rechteck(p, fach.bis_mitte).all() and _im_innenraum(einsatz, p, gm.BIN_WAND_MM / 2).all()
    else:
        # gerundete Ecken (Block 140): Umriss gegen die Fläche der Zwickel, nicht nur seine Ecken
        ok = (_im_rechteck(p, fach.lichte).all() and _im_innenraum(einsatz, p).all()
              and not im_zwickel(p, fach.zwickel))
    return fach.id, None if ok else RAND


# Magnet- und Schraublöcher reichen von unten in den Fuß und je nach Tiefe darüber hinaus (Schrauben 6 mm, Magnete
# bis 10 mm, Fuß 4,75 mm). Unter einem Element, das ein Loch überdeckt, bleibt der Rest über der Oberkante des Lochs.

def loch_kreise(einsatz, mit_art: bool = False) -> list[tuple]:
    """Löcher des Bins als (x, y, Radius, Oberkante z), mit `mit_art` dahinter "magnete" bzw. "schrauben"; leer ohne
    Löcher."""
    l = einsatz.loecher
    if l is None or not (l.magnete or l.schrauben):
        return []
    if getattr(einsatz, "flach", False):                 # Block 146: Höhe zählt nicht
        schale = gm.Schale(1, 1, 1, False, l, bauart=gm.BAUART_FLACH, flach_aussen_mm=einsatz.aussen_mm,
                           flach_hoehe_mm=gm.FLACH_MIN_MM)
    else:
        schale = gm.Schale(einsatz.breite, einsatz.tiefe, max(int(einsatz.hoehe or 1), 1), einsatz.lippe, l,
                           einsatz.ueberstand_tupel, einsatz.unterseite_tupel)
    # eingedruckte Magnete (Block 146): Oberkante des Hohlraums statt der Magnettiefe; Schrauben gibt es dann nicht
    magnet_oben = l.magnet_oberkante_mm()
    kreise = []
    for x, y in schale.alle_lochpositionen():
        if l.magnete:
            kreise.append((x, y, l.magnet_durchmesser_mm / 2, magnet_oben, "magnete"))
        if l.schrauben_wirksam:
            kreise.append((x, y, l.schraube_durchmesser_mm / 2, l.schraube_tiefe_mm, "schrauben"))
    return kreise if mit_art else [k[:4] for k in kreise]


def _innen(p: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Liegen die Punkte `p` (n × 2) im Polygon (Strahlverfahren)?"""
    x, y = p[:, 0][:, None], p[:, 1][:, None]
    x0, y0 = poly[:, 0][None, :], poly[:, 1][None, :]
    x1, y1 = np.roll(poly[:, 0], -1)[None, :], np.roll(poly[:, 1], -1)[None, :]
    kreuzt = (y0 > y) != (y1 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xs = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
    return (np.count_nonzero(kreuzt & (x < xs), axis=1) % 2) == 1


def _abstand_zum_rand(p: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Kleinster Abstand der Punkte `p` zu den Kanten des Polygons."""
    a, b = poly, np.roll(poly, -1, axis=0)
    d = b - a
    laenge2 = np.maximum((d ** 2).sum(axis=1), 1e-12)
    t = np.clip(((p[:, None, :] - a[None]) * d[None]).sum(axis=2) / laenge2[None], 0.0, 1.0)
    naechster = a[None] + t[..., None] * d[None]
    return np.linalg.norm(p[:, None, :] - naechster, axis=2).min(axis=1)


def kreis_trifft(umriss, x: float, y: float, r: float) -> bool:
    """Überdeckt der Umriss den Kreis (Mitte innen oder Rand näher als `r`)?"""
    poly = np.asarray(umriss, dtype=float).reshape(-1, 2)
    m = np.array([[x, y]])
    return bool(_innen(m, poly)[0] or _abstand_zum_rand(m, poly)[0] < r)


def ueberlappt(a, b) -> bool:
    """Überlappen sich zwei Umrisse (Polygone)? Eine Ecke des einen im anderen oder zwei Kanten kreuzen sich."""
    a = np.asarray(a, dtype=float).reshape(-1, 2)
    b = np.asarray(b, dtype=float).reshape(-1, 2)
    if _innen(a, b).any() or _innen(b, a).any():
        return True
    p, r = a, np.roll(a, -1, axis=0) - a
    q, s = b, np.roll(b, -1, axis=0) - b
    nenner = r[:, None, 0] * s[None, :, 1] - r[:, None, 1] * s[None, :, 0]
    qp = q[None] - p[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (qp[..., 0] * s[None, :, 1] - qp[..., 1] * s[None, :, 0]) / nenner
        u = (qp[..., 0] * r[:, None, 1] - qp[..., 1] * r[:, None, 0]) / nenner
    return bool(np.any((np.abs(nenner) > 1e-12) & (t > 0) & (t < 1) & (u > 0) & (u < 1)))


def loch_oberkante_z(einsatz, umriss, kreise=None) -> float:
    """Höchste Oberkante eines Lochs unter dem Umriss (samt `BODEN_UNTER_MAGNET_MM` Rand seitlich), mindestens die
    Oberkante des Fußes."""
    z = gm.FUSS_HOEHE_MM
    if umriss is None:
        return z
    for x, y, r, oben in loch_kreise(einsatz) if kreise is None else kreise:
        if oben > z and kreis_trifft(umriss, x, y, r + gm.BODEN_UNTER_MAGNET_MM):
            z = oben
    return z


def untergrenze_z(einsatz, umriss=None, kreise=None) -> float:
    """Tiefste erlaubte Stelle eines vertieften Elements mit diesem Umriss: über dem Fuß bzw. über dem höchsten Loch
    darunter bleiben `BODEN_UNTER_MAGNET_MM`."""
    return loch_oberkante_z(einsatz, umriss, kreise) + gm.BODEN_UNTER_MAGNET_MM


def boden_frei_mm(einsatz, farbig: bool = False, umriss=None, kreise=None) -> float:
    """So tief darf ein Element in den Fachboden: bis `untergrenze_z` (ohne Umriss nur über dem Fuß), mit farbigem
    Boden unter der tiefsten Stelle zusätzlich minus die Farbschicht. Kann negativ sein (dann wird nichts vertieft)."""
    rest = fc.boden_z(einsatz) - untergrenze_z(einsatz, umriss, kreise)
    if farbig:
        rest -= max(einsatz.farbschicht_mm, 0.1)
    return rest


def boden_noetig_mm(einsatz, tiefe_mm: float, farbig: bool = False, umriss=None, kreise=None) -> float:
    """Fachboden, den die Tiefe `tiefe_mm` braucht (für den Hinweis), mit derselben Grenze wie `boden_frei_mm`, auf
    0,1 mm aufgerundet (der Hinweis nennt nie weniger, als nötig ist)."""
    return aufgerundet(tiefe_mm + untergrenze_z(einsatz, umriss, kreise) - gm.FUSS_HOEHE_MM
                       + (max(einsatz.farbschicht_mm, 0.1) if farbig else 0.0))


def aufgerundet(wert: float) -> float:
    """Auf 0,1 mm aufgerundet (nötiger Boden)."""
    return float(np.ceil(wert * 10 - 1e-6) / 10)


def abgerundet(wert: float) -> float:
    """Auf 0,1 mm abgerundet (wirksame Tiefe im Hinweis: nie mehr, als gebaut wird)."""
    return float(np.floor(wert * 10 + 1e-6) / 10)


def hoehe_frei_mm(einsatz, oberkante_mm: float) -> float:
    """So hoch darf eine erhöhende Form über dem Fachboden stehen: bis zur Oberkante der Trennwände."""
    return fc.wandhoehe_mm(einsatz, oberkante_mm) - fc.boden_z(einsatz)


def fachboden_tiefe(einsatz, oberkante_mm: float) -> float:
    """Tiefe des Fachbodens ab Oberkante (Ebene der Texte, Bezug der Formen)."""
    return oberkante_mm - fc.boden_z(einsatz)


def tiefe_neu_mm(einsatz) -> float:
    """Tiefe einer neuen vertieften Form im Fach: so tief, wie der Boden erlaubt (auf 0,1 mm abgerundet); gibt er
    nichts her, TIEFE_NEU_MM (dann begrenzt mit Hinweis)."""
    frei = np.floor(boden_frei_mm(einsatz) * 10 + 1e-6) / 10
    return float(frei) if frei >= 0.2 - 1e-9 else TIEFE_NEU_MM


# Bau (beide Kerne gleich)

SCHNITT_UEBER_MM = 0.5           # vertiefte Form: der Schnitt reicht so weit über den Fachboden in den leeren Raum
# Farbschicht am Boden einer vertieften Form: das Prisma reicht nur so weit über deren Boden (wie die Bänder im vollen
# Bin, unter `EinlageEbene.ueber`). Mit 0,5 mm lagen seine Wände deckungsgleich auf denen des Schnitts, der Schnitt
# der Einlagen-Ebene darüber traf sie und brachte Konturen ohne Fläche (Fable 30.11.2026).
FARBE_UEBER_BODEN_MM = 0.02
SOCKEL_UNTER_MM = 0.3            # erhöhende Form: der Körper reicht so weit in den Fachboden (ein Körper, keine Haut)


def form_hoehen(einsatz, f, oberkante_mm: float, formen=()) -> tuple[float, float]:
    """Unter- und Oberkante des Körpers einer gebauten Form (`einsatzmodell.FormImBin` im Fach): vertieft der Schnitt
    vom Boden der Form bis über den Fachboden, erhöhend der Sockel von knapp unter dem Fachboden bis zu seiner Höhe.
    Liegt ein Sockel über einer gebauten vertieften Form aus `formen`, reicht er bis knapp unter deren Boden (ein
    Körper, nichts schwebt), aber nicht in ein Loch darunter."""
    boden = fc.boden_z(einsatz)
    if f.erhoehend:
        unten = boden - SOCKEL_UNTER_MM
        umriss = None
        for g in formen:
            if g is f or g.erhoehend:
                continue
            if umriss is None:
                umriss = f.umriss()
            if oberkante_mm - g.tiefe_mm - SOCKEL_UNTER_MM < unten and ueberlappt(umriss, g.umriss()):
                unten = oberkante_mm - g.tiefe_mm - SOCKEL_UNTER_MM
        if umriss is not None and unten < boden - SOCKEL_UNTER_MM:
            unten = max(unten, loch_oberkante_z(einsatz, umriss) + 0.01)
        return unten, oberkante_mm - f.tiefe_mm
    return oberkante_mm - f.tiefe_mm, boden + SCHNITT_UEBER_MM


def farbschicht_ohne(f, farbschicht_vorhanden: bool = True) -> bool:
    """Nimmt die gebaute Form ihre Fläche aus der Farbschicht des Fachbodens? Erhöhend immer (Grundfarbe), vertieft
    ohne „Farbiger Boden“ (Boden in der Grundfarbe)."""
    return f.erhoehend or not (f.form.farbiger_boden and farbschicht_vorhanden)
