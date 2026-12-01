# SPDX-License-Identifier: GPL-3.0-or-later
"""Einlagen, Zapfen und Labels zum separaten Druck (Lastenheft der Suite S99 bis S102, Block 131), ohne Qt.

Bei der Stufe „Einlage separat“ des Farbbodens (S27b, S99) bekommt der Bin dort, wo beim zweifarbigen Druck die
Farbschicht läge, eine Vertiefung in Schichtstärke; die Farbschicht wird ein eigenes Teil je zusammenhängendem Bereich,
umlaufend um das Spiel kleiner. Zapfen (S100) an der Unterseite der Einlage greifen in Bohrungen des Bins. Mit „Label
separat“ (S101) steht keine Schrift im Bin, sondern je Text und Code eine flache Tasche, in die ein Label passt: Platte
in der Grundfarbe, Schrift erhaben in der zweiten Farbe.

Die Körper baut der Netzkern (`netzkern.netzkern_koerper(..., einlagen=True)`) und für STEP das B-Rep
(`einsatz.einsatz_koerper(..., einlagen=True)`), beide nach denselben Regeln (`einsatzmodell`: Zapfen, Taschen der
Labels). Eingebaut liegen sie wie im Bin (3D-Vorschau); für den Druck dreht `einlagen_koerper` die Einlagen um
(Sichtseite auf dem Bett, Zapfen oben) und `label_koerper` legt die Labels flach (Schrift oben).

Schnittstelle für den Export (Spur C):

    einlagen_objekte(einsatz, eintraege, zweifarbig=True, koerper=None, brep=False) -> list[drucken.Objekt]

Je Einlage und je Label ein `drucken.Objekt` in Drucklage, mittig über dem Ursprung, z ab 0, mit `art`
(`drucken.ART_EINLAGE` bzw. `drucken.ART_LABEL`). Eine Einlage hat ein Teil
(Name „Einlage n“, Anzeigefarbe der zweiten Farbe). Eine zweifarbige Einlage (Block 135: Schrift im farbigen Boden mit
„zweifarbig gefüllt“) hat zwei Teile mit festem Filament, auf jedem Drucker: die Einlage in Filament 2, die Schrift
(„Einlage n, Schrift“) in Filament 1, also umgekehrt zum Bin; für STL hängt die einfarbige Fassung (Schrift vertieft,
`netzkern.einlage_einfarbig`) als `einfarbig_teil` am Objekt, mit `einfarbig=True` (STEP) besteht das Objekt nur aus
ihr. Ein Label hat mit `zweifarbig` zwei Teile (`gridfinity.TEIL_GRUND`
Platte, `gridfinity.TEIL_FARBE` Schrift), sonst ein vereinigtes Teil mit `farbwechsel_mm` auf Höhe der Platte
(`drucken.farbwechsel_hoehe(LABEL_DICKE_MM)`). Körper sind `netzkern.NetzTeil` (STL, 3MF) bzw. mit `brep=True`
build123d-Körper (STEP). `koerper`: schon gebauter Einsatz mit `einlagen=True` (`netzkern.einsatz_netz` bzw.
`einsatz.einsatz_koerper`), damit der Bin nicht zweimal entsteht. Ohne Einlage und ohne Label: leere Liste.
"""

from __future__ import annotations

import math

import cv2
import manifold3d as m3
import numpy as np

from . import einsatzmodell as em
from . import netzkern as nk
from .sprache import tx

ZAPFEN_RASTER_MM = 1.0           # Abstand der Kandidaten für automatische Zapfen
ZAPFEN_KANDIDATEN_MAX = 600      # höchstens so viele je Einlage (sonst gröberes Raster)


def _netz_koerper(einsatz: em.Einsatz, eintraege, koerper=None):
    if koerper is not None:
        return koerper
    return nk.netzkern_koerper(einsatz, eintraege, farben=False, einlagen=True)


def _m(t):
    return t.manifold if isinstance(t, nk.NetzTeil) else t


def einlage_teile(einsatz: em.Einsatz, eintraege, eingebaut: bool = False, koerper=None
                  ) -> list[tuple[m3.Manifold, m3.Manifold | None]]:
    """Einlagen des Einsatzes (Netzkern) mit ihren Zapfen als (Einlage, Schrift oder None), Block 135: `eingebaut` wie
    im Bin (Vorschau), sonst für den Druck umgedreht, Sichtseite auf z = 0, Zapfen nach oben, beide mit derselben
    Verschiebung mittig über dem Ursprung (gedreht, nie gespiegelt: die Schrift ist von der Sichtseite lesbar). Leer
    ohne „Einlage separat“."""
    if not einsatz.boden_einlage:
        return []
    k = _netz_koerper(einsatz, eintraege, koerper)
    schriften = list(getattr(k, "einlage_schrift", [])) or [None] * len(k.einlagen)
    teile = [(_m(e), None if s_ is None else _m(s_)) for e, s_ in zip(k.einlagen, schriften)]
    if eingebaut:
        return teile
    return [(nk.druck_lage_einlage(e), None) if s_ is None else nk.druck_lage_einlage(e, s_) for e, s_ in teile]


def einlagen_koerper(einsatz: em.Einsatz, eintraege, eingebaut: bool = False, koerper=None) -> list[m3.Manifold]:
    """Einlagen des Einsatzes (Netzkern) mit ihren Zapfen, ohne die Schrift zweifarbiger Einlagen
    (`einlage_teile`): `eingebaut` wie im Bin (Vorschau), sonst für den Druck umgedreht, Sichtseite auf z = 0, Zapfen
    nach oben, mittig über dem Ursprung. Leer ohne „Einlage separat“."""
    return [e for e, _s in einlage_teile(einsatz, eintraege, eingebaut, koerper)]


def label_koerper(einsatz: em.Einsatz, eintraege, eingebaut: bool = False, koerper=None
                  ) -> list[tuple[m3.Manifold, m3.Manifold | None]]:
    """Labels des Einsatzes (Netzkern) als (Platte, Schrift oder None): `eingebaut` oben bündig mit der Ebene, die
    Schrift darüber (Vorschau), sonst liegend mit der Schrift oben, zurückgedreht, Unterseite auf z = 0. Leer ohne
    „Label separat“."""
    if not einsatz.label_separat:
        return []
    k = _netz_koerper(einsatz, eintraege, koerper)
    teile = [(_m(p), None if s is None else _m(s)) for p, s in k.labels]
    if eingebaut:
        return teile
    return [tuple(nk.druck_lage_label(t, paar)) for t, paar in zip(k.label_taschen, teile)]


def einlagen_objekte(einsatz: em.Einsatz, eintraege, zweifarbig: bool = True, koerper=None, brep: bool = False,
                     einfarbig: bool = False) -> list:
    """Objekte des zweiten Betts (S102): je Einlage und Label ein `drucken.Objekt` in Drucklage. Signatur und Form
    siehe Moduldokumentation. `zweifarbig`: der Drucker druckt zwei Farben (Label in zwei Teilen), sonst ein Teil mit
    Farbwechsel. `brep`: Körper aus dem B-Rep (`koerper` dann ein `einsatz.EinsatzKoerper` mit Einlagen).
    `einfarbig` (Block 135, STEP): zweifarbige Einlagen als ein Teil mit vertiefter Schrift."""
    from . import drucken
    from . import gridfinity as g
    if not (einsatz.boden_einlage or einsatz.label_separat):
        return []
    if brep:
        from . import einsatz as ez
        if koerper is None:
            koerper = ez.einsatz_koerper(einsatz, eintraege, em.Druckbett("unbegrenzt", math.inf, math.inf),
                                         einlagen=True)
        schriften = list(getattr(koerper, "einlage_schrift", [])) or [None] * len(koerper.einlagen)
        einlagen = list(zip(koerper.einlagen, schriften))          # eingebaut, Drucklage erst unten
        lage = ez.druck_lage_einlage
        labels = [ez.druck_lage_label(t, paar) for t, paar in zip(koerper.label_taschen, koerper.labels)]

        def vereint(a, b):
            return a if b is None else a.fuse(b).clean()

        def teil(k):
            return k

        def einfarbig_(e, s_):
            return ez.einlage_einfarbig(e, s_, einsatz)
    else:
        k = _netz_koerper(einsatz, eintraege, koerper)
        einlagen = einlage_teile(einsatz, eintraege, eingebaut=True, koerper=k) if einsatz.boden_einlage else []
        lage = nk.druck_lage_einlage
        labels = label_koerper(einsatz, eintraege, koerper=k) if einsatz.label_separat else []

        def einfarbig_(e, s_):
            return nk.einlage_einfarbig(e, s_, einsatz)

        def vereint(a, b):
            return a if b is None else m3.Manifold.batch_boolean([a, b], m3.OpType.Add)

        teil = nk.NetzTeil
    objekte = []
    for i, (eingebaut, schrift_eingebaut) in enumerate(einlagen):
        name = tx("befunde.einlage.einlage", nummer=i + 1)
        if schrift_eingebaut is None:
            objekte.append(drucken.Objekt(name, [(name, teil(lage(eingebaut)), g.FARBE_ZWEITE)],
                                          art=drucken.ART_EINLAGE))
            continue
        # die einfarbige Fassung entsteht eingebaut (Schrift von der Sichtseite vertieft), erst dann in Drucklage;
        # ihr Rahmen ist der von Einlage und Schrift zusammen, also dieselbe Verschiebung
        ein = lage(einfarbig_(eingebaut, schrift_eingebaut))
        if einfarbig:
            objekte.append(drucken.Objekt(name, [(name, teil(ein), g.FARBE_ZWEITE)], art=drucken.ART_EINLAGE))
        else:
            e, schrift = lage(eingebaut, schrift_eingebaut)
            # zweifarbige Einlage (Block 135): Filament fest je Teil, umgekehrt zum Bin (Einlage 2, Schrift 1)
            o = drucken.Objekt(name, [(name, teil(e), g.FARBE_ZWEITE, 2),
                                      (tx("befunde.einlage.schrift", nummer=i + 1), teil(schrift), g.FARBE_GRUND, 1)],
                               art=drucken.ART_EINLAGE)
            o.einfarbig_teil = teil(ein)
            objekte.append(o)
    for i, (platte, schrift) in enumerate(labels):
        name = tx("befunde.einlage.label", nummer=i + 1)
        if zweifarbig and schrift is not None:
            objekte.append(drucken.Objekt(name, [(g.TEIL_GRUND, teil(platte), g.FARBE_GRUND),
                                                 (g.TEIL_FARBE, teil(schrift), g.FARBE_ZWEITE)],
                                          art=drucken.ART_LABEL))
        else:
            o = drucken.Objekt(name, [(name, teil(vereint(platte, schrift)), None)], art=drucken.ART_LABEL)
            if schrift is not None:
                o.farbwechsel_mm = drucken.farbwechsel_hoehe(em.LABEL_DICKE_MM)
            objekte.append(o)
    return objekte


def _kandidaten(innen: m3.CrossSection) -> np.ndarray:
    """Punkte im erlaubten Bereich der Mitten: Ecken seines Umrisses und ein Raster im Inneren."""
    ecken = [np.asarray(p, dtype=float) for p in innen.simplify(0.05).to_polygons()]
    x0, y0, x1, y1 = innen.bounds()
    schritt = ZAPFEN_RASTER_MM
    while ((x1 - x0) / schritt + 1) * ((y1 - y0) / schritt + 1) > ZAPFEN_KANDIDATEN_MAX:
        schritt *= 1.5
    xs, ys = np.meshgrid(np.arange(x0, x1 + 1e-9, schritt), np.arange(y0, y1 + 1e-9, schritt))
    raster = np.column_stack([xs.ravel(), ys.ravel()])
    drin = np.zeros(len(raster), bool)
    for p in ecken:
        if len(p) >= 3:
            k = p.astype(np.float32).reshape(-1, 1, 2)
            drin ^= np.array([cv2.pointPolygonTest(k, (float(x), float(y)), False) >= 0 for x, y in raster], bool)
    alle = [raster[drin]] + [p for p in ecken if len(p)]
    return np.vstack(alle) if alle else np.zeros((0, 2))


def _weitestes_paar(p: np.ndarray) -> tuple[int, int, float]:
    """Indizes der beiden Punkte mit dem größten Abstand (über die konvexe Hülle) und der Abstand."""
    if len(p) < 2:
        return 0, 0, 0.0
    huelle = cv2.convexHull(p.astype(np.float32), returnPoints=False).ravel()
    q = p[huelle]
    d = np.linalg.norm(q[:, None, :] - q[None, :, :], axis=2)
    i, j = np.unravel_index(int(np.argmax(d)), d.shape)
    return int(huelle[i]), int(huelle[j]), float(d[i, j])


def zapfen_automatisch(einsatz: em.Einsatz, eintraege) -> list[tuple[float, float]]:
    """Vorschlag für die Zapfen (S100): je Einlage zwei möglichst weit auseinander, Mittelpunkt mindestens
    ZAPFEN_RAND_MM vom Rand der Einlage (nach dem Spiel) und nur, wo die Bohrung kein Loch, keinen sparenden Boden und
    keinen zu dünnen Boden trifft (`einsatzmodell.zapfen_pruefen`). Liegen die erlaubten Stellen enger als
    ZAPFEN_ABSTAND_MIN_MM beisammen, einer in ihrer Mitte; ohne erlaubte Stelle keiner. Ändert den Einsatz nicht;
    leer ohne „Einlage separat“."""
    if not einsatz.boden_einlage:
        return []
    from dataclasses import replace
    ohne = replace(einsatz, zapfen=[])
    k = nk.netzkern_koerper(ohne, eintraege, farben=False, einlagen=True)
    e = em.bauform(ohne)
    liste = k.taschen
    stufen = em.stufen(e, liste) if e.faecher is None else []
    mulden = em.mulden_aufloesen(e, liste) if e.faecher is None else []
    sparboden_ = None
    if e.boden_sparen and e.faecher is None:
        from . import sparboden as sb
        try:
            sparboden_ = sb.hohlraeume_gemerkt(e, liste, k.schale)
        except Exception:                                # noqa: BLE001
            sparboden_ = None
    ergebnis: list[tuple[float, float]] = []
    schriften = list(k.einlage_schrift) or [None] * len(k.einlagen)
    for einlage, schrift in zip(k.einlagen, schriften):
        # zweifarbige Schrift trägt (Block 135): die Fläche ist Einlage und Schrift zusammen
        flaeche = einlage.project() if schrift is None else (einlage.project() + schrift.project())
        innen = flaeche.offset(-em.ZAPFEN_RAND_MM, m3.JoinType.Round,
                                         circular_segments=nk._kreisteile(em.ZAPFEN_RAND_MM))
        if innen.is_empty():
            continue
        p = _kandidaten(innen)
        if not len(p):
            continue
        geprueft = em.zapfen_pruefen(e, p, liste, k.schale, stufen, mulden, sparboden_)
        p = np.array([(z.x, z.y) for z in geprueft if z.wirksam])
        if not len(p):
            continue
        i, j, d = _weitestes_paar(p)
        if d >= em.ZAPFEN_ABSTAND_MIN_MM:
            gewaehlt = [p[i], p[j]]
        else:
            mitte = p.mean(axis=0)
            gewaehlt = [p[int(np.argmin(np.linalg.norm(p - mitte, axis=1)))]]
        ergebnis += [(round(float(x), 3), round(float(y), 3)) for x, y in gewaehlt]
    return ergebnis


def als_tupel(objekte) -> list[tuple[str, list[tuple[str, object, tuple | None]]]]:
    """`drucken.Objekt`-Liste als [(name, [(teilname, koerper, farbe), ...]), ...] (Form für Spur C)."""
    return [(o.name, list(o.teile)) for o in objekte]


def hat_einlagen(einsatz: em.Einsatz, eintraege=None) -> bool:
    """Schnell, ohne Geometrie: gibt es voraussichtlich Einlagen oder Labels? Einlage: Stufe „Einlage“ und ein Element
    mit Farbschicht (Werkzeug, Form mit „Farbiger Boden“, Bin mit Fächern). Label: „Label separat“ und mindestens eine
    Beschriftung. Kann wahr sein, obwohl der Bau nichts liefert (etwa Beschriftung außerhalb des Bins)."""
    einlage = einsatz.boden_einlage and (
        einsatz.faecher is not None or bool(einsatz.werkzeuge)
        or any(f.farbiger_boden and not f.erhoehend for f in einsatz.formen))
    label = einsatz.label_separat and (bool(einsatz.beschriftungen)
                                       or any(p.beschriftungen for p in einsatz.werkzeuge))
    return bool(einlage or label)


__all__ = ["einlage_teile", "einlagen_koerper", "label_koerper", "einlagen_objekte", "zapfen_automatisch", "hat_einlagen",
           "als_tupel"]
