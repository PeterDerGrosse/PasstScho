# SPDX-License-Identifier: GPL-3.0-or-later
"""Manuelle Korrektur der Erkennung (Lastenheft 3.8): Pinsel, Radierer, Rückgängig.

Zwei Masken im entzerrten Bild: `werkzeug` (diese Pixel sind immer Werkzeug) und
`papier` (diese Pixel sind nie Werkzeug). Sie liegen über dem Ergebnis der Automatik.
Jede Änderung ist rückgängig und wiederholbar; die Masken werden als PNG neben dem
Bild gespeichert und beim nächsten Öffnen wieder geladen.

Linienebene (Block 144): Die Taschenebene malt in `<Stamm>.korrektur.png`, die Linienebene aller Werkzeuge eines Fotos
in `<Stamm>.korrektur_linie.png` (`Korrektur.dateipfad_linie`). Beide Dateien gelten pro Foto für alle Werkzeuge;
`werkzeug_bereich` grenzt den Teil eines Werkzeugs ab (Umkreis, der dem Werkzeug näher liegt als jedem anderen), in
dem `bereich_uebernehmen` die Taschenkorrektur in die Linienkorrektur kopiert und `radieren_flaeche` sie wieder leert.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

import cv2
import numpy as np

from . import PX_PRO_MM

# Werte in der gespeicherten PNG
_WERT_WERKZEUG = 1
_WERT_PAPIER = 2
MAX_RUECKGAENGIG = 40
# So weit um ein Werkzeug herum wirken seine eigenen Regler (F49).
UMKREIS_MM = 10.0


class Ziel(Enum):
    WERKZEUG = "werkzeug"
    PAPIER = "papier"


def strich_maske(punkte_px: list[tuple[float, float]] | np.ndarray, radius_mm: float,
                 form: tuple[int, int]) -> np.ndarray:
    """Maske (255) eines Strichs mit rundem Pinsel; ein einzelner Punkt ergibt einen Kreis."""
    flaeche = np.zeros(form, dtype=np.uint8)
    punkte = np.asarray(punkte_px, dtype=float).reshape(-1, 2)
    if len(punkte) == 0:
        return flaeche
    radius = max(1, int(round(radius_mm * PX_PRO_MM)))
    ganz = np.round(punkte).astype(np.int32)
    if len(ganz) == 1:
        cv2.circle(flaeche, tuple(int(v) for v in ganz[0]), radius, 255, cv2.FILLED)
    else:
        cv2.polylines(flaeche, [ganz], False, 255, thickness=2 * radius, lineType=cv2.LINE_8)
    return flaeche


def umfeld_maske(kontur: np.ndarray, form: tuple[int, int], umkreis_mm: float = UMKREIS_MM) -> np.ndarray:
    """Maske (255) der Werkzeugfläche samt Umkreis: Wirkungsbereich eigener Regler."""
    maske = np.zeros(form, dtype=np.uint8)
    cv2.drawContours(maske, [np.asarray(kontur, dtype=np.int32).reshape(-1, 1, 2)], -1, 255, cv2.FILLED)
    radius = max(1, int(round(umkreis_mm * PX_PRO_MM)))
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    return cv2.dilate(maske, kern)


Ausschnitt = tuple[int, int, int, int]       # x0, y0, x1, y1 in Pixeln (x1, y1 ausschließlich)


def werkzeug_ausschnitt(kontur_px: np.ndarray, form: tuple[int, int], rand_mm: float = UMKREIS_MM) -> Ausschnitt:
    """Achsparalleler Ausschnitt um die Kontur samt `rand_mm` (und einem Pixel), auf das Bild beschnitten."""
    x, y, b, h = cv2.boundingRect(np.asarray(kontur_px, dtype=np.int32).reshape(-1, 1, 2))
    r = int(np.ceil(rand_mm * PX_PRO_MM)) + 1
    return max(0, x - r), max(0, y - r), min(form[1], x + b + r), min(form[0], y + h + r)


def _gefuellt_im(kontur_px: np.ndarray, ausschnitt: Ausschnitt) -> np.ndarray:
    x0, y0, x1, y1 = ausschnitt
    flaeche = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.drawContours(flaeche, [np.asarray(kontur_px, dtype=np.int32).reshape(-1, 1, 2) - (x0, y0)], -1, 255,
                     cv2.FILLED)
    return flaeche


def werkzeug_bereich_ausschnitt(konturen_px: list[np.ndarray], index: int, form: tuple[int, int],
                                umkreis_mm: float = UMKREIS_MM) -> tuple[np.ndarray, Ausschnitt]:
    """Bereich von Werkzeug `index` wie `werkzeug_bereich`, aber nur im Ausschnitt um das Werkzeug gerechnet
    (Kontur samt Umkreis): Maske des Ausschnitts und der Ausschnitt. Abstände zu den Nachbarn kommen aus einem um den
    Umkreis größeren Ausschnitt; weiter weg kann kein Nachbar einem Pixel des Umkreises näher sein."""
    eigen_a = werkzeug_ausschnitt(konturen_px[index], form, umkreis_mm)
    x0, y0, x1, y1 = eigen_a
    radius = max(1, int(round(umkreis_mm * PX_PRO_MM)))
    # Abstand statt Dilatation: ein Kern von 2 · 10 mm kostet auf einem Ausschnitt eine halbe Sekunde
    eigen_abstand = cv2.distanceTransform(255 - _gefuellt_im(konturen_px[index], eigen_a), cv2.DIST_L2,
                                          cv2.DIST_MASK_PRECISE)
    eigen = np.where(eigen_abstand <= radius, 255, 0).astype(np.uint8)
    if not eigen.any():
        return eigen, eigen_a
    r = radius + 2
    gross = (max(0, x0 - r), max(0, y0 - r), min(form[1], x1 + r), min(form[0], y1 + r))
    gx0, gy0, gx1, gy1 = gross
    innen = (slice(y0 - gy0, y1 - gy0), slice(x0 - gx0, x1 - gx0))

    def abstand(kontur: np.ndarray) -> np.ndarray:
        """Abstand jedes Pixels des eigenen Ausschnitts zur Fläche der Kontur (0 darin)."""
        return cv2.distanceTransform(255 - _gefuellt_im(kontur, gross), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)[innen]

    zu_mir = None
    for i, kontur in enumerate(konturen_px):
        if i == index:
            continue
        kx, ky, kb, kh = cv2.boundingRect(np.asarray(kontur, dtype=np.int32).reshape(-1, 1, 2))
        if kx >= gx1 or ky >= gy1 or kx + kb <= gx0 or ky + kh <= gy0:
            continue                                  # zu weit weg, um im Umkreis näher zu liegen
        if zu_mir is None:
            zu_mir = abstand(konturen_px[index])
        fremd = abstand(kontur)
        naeher = fremd < zu_mir if i > index else fremd <= zu_mir
        eigen[naeher] = 0
    return eigen, eigen_a


def werkzeug_bereich(konturen_px: list[np.ndarray], index: int, form: tuple[int, int],
                     umkreis_mm: float = UMKREIS_MM) -> np.ndarray:
    """Maske (255) des Bereichs, der zu Werkzeug `index` gehört (Block 144): seine Fläche samt Umkreis, ohne die
    Pixel, die einem anderen Werkzeug näher liegen (gleich nah zählt zum kleineren Index). Die Bereiche zweier
    Werkzeuge überschneiden sich nie, auch wenn sie näher als zwei Umkreise beieinander liegen. Die Konturen stehen
    in Pixeln des Anzeigerasters (`Werkzeug.aussen`). Bildgroß; gerechnet wird im Ausschnitt
    (`werkzeug_bereich_ausschnitt`)."""
    teil, (x0, y0, x1, y1) = werkzeug_bereich_ausschnitt(konturen_px, index, form, umkreis_mm)
    maske = np.zeros(form, np.uint8)
    maske[y0:y1, x0:x1] = teil
    return maske


def ist_korrekturdatei(name: str | Path) -> bool:
    """Gehört die Datei zu den Pinselstrichen eines Fotos (Taschen- oder Linienebene) statt ein Foto zu sein?"""
    n = Path(name).name.casefold()
    return n.endswith(".korrektur.png") or n.endswith(".korrektur_linie.png")


@dataclass
class _Schritt:
    """Ein rückgängig machbarer Schritt: alter Zustand beider Masken in einem Ausschnitt."""

    y0: int
    y1: int
    x0: int
    x1: int
    werkzeug: np.ndarray
    papier: np.ndarray


def _quellindex(alt: int, neu: int) -> np.ndarray:
    """Quellzeile (bzw. -spalte) je Zeile des neuen Rasters: nächster Nachbar über die Pixelmitten. Die einzige
    Abtastung zwischen Bezugsraster und Anzeigeraster (F60), für Masken und Pinselstände gleichermaßen."""
    return np.minimum(np.floor((np.arange(neu) + 0.5) * alt / neu).astype(np.intp), alt - 1)


@dataclass
class Korrektur:
    """Masken in einem festen Bezugsraster, dazu ihr Bild im aktuellen Raster (`werkzeug`, `papier`).

    Ohne eigenen Maßstab sind beide Raster gleich und `werkzeug`/`papier` sind die Masken selbst. Beim eigenen
    Maßstab (F60) ist das Bezugsraster das Foto: Striche, Schritte für Rückgängig und Wiederholen und die
    Pinselstände der Hand-Konturen bleiben dort und werden nie umskaliert. Ein neuer Maßstab ändert nur das
    Anzeigeraster, das immer mit derselben Abtastung (`_quellindex`) aus dem Bezugsraster entsteht.
    """

    hoehe: int
    breite: int
    werkzeug: np.ndarray = field(init=False)
    papier: np.ndarray = field(init=False)
    _schritte: list[_Schritt] = field(default_factory=list, init=False, repr=False)
    _wieder: list[_Schritt] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        self._bh, self._bb = self.hoehe, self.breite
        self._bw = np.zeros((self.hoehe, self.breite), dtype=np.uint8)
        self._bp = np.zeros((self.hoehe, self.breite), dtype=np.uint8)
        self._abbildung_rechnen()

    @property
    def bezug_form(self) -> tuple[int, int]:
        return self._bh, self._bb

    @property
    def leer(self) -> bool:
        return not self._bw.any() and not self._bp.any()

    @property
    def rueckgaengig_moeglich(self) -> bool:
        return bool(self._schritte)

    @property
    def wiederholen_moeglich(self) -> bool:
        return bool(self._wieder)

    # Bezugsraster und Anzeige

    @property
    def _gleich(self) -> bool:
        return (self.hoehe, self.breite) == (self._bh, self._bb)

    def _abbildung_rechnen(self) -> None:
        """Indizes für beide Richtungen und das Anzeigebild neu aufbauen."""
        if self._gleich:
            self.werkzeug, self.papier = self._bw, self._bp     # dieselben Felder, keine Kopie
            return
        self._zeilen = _quellindex(self._bh, self.hoehe)         # Anzeige -> Bezug
        self._spalten = _quellindex(self._bb, self.breite)
        self._bzeilen = _quellindex(self.hoehe, self._bh)        # Bezug -> Anzeige
        self._bspalten = _quellindex(self.breite, self._bb)
        self.werkzeug = np.ascontiguousarray(self._bw[self._zeilen][:, self._spalten])
        self.papier = np.ascontiguousarray(self._bp[self._zeilen][:, self._spalten])

    def _anzeige_auffrischen(self, y0: int, y1: int, x0: int, x1: int) -> None:
        """Nach einer Änderung im Bezugsraster (Ausschnitt y0:y1, x0:x1) das Anzeigebild dort nachziehen."""
        if self._gleich:
            return
        a0, a1 = (int(np.searchsorted(self._zeilen, g)) for g in (y0, y1))
        b0, b1 = (int(np.searchsorted(self._spalten, g)) for g in (x0, x1))
        z, sp = self._zeilen[a0:a1], self._spalten[b0:b1]
        self.werkzeug[a0:a1, b0:b1] = self._bw[z][:, sp]
        self.papier[a0:a1, b0:b1] = self._bp[z][:, sp]

    def _in_bezug(self, flaeche: np.ndarray) -> tuple[int, int, int, int, np.ndarray] | None:
        """Fläche im Anzeigeraster (≠ 0 = betroffen) als Ausschnitt im Bezugsraster: y0, y1, x0, x1 und die
        betroffenen Pixel darin. None, wenn im Bezugsraster nichts getroffen ist."""
        ys, xs = np.nonzero(flaeche)
        if len(ys) == 0:
            return None
        y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
        if self._gleich:
            return y0, y1, x0, x1, flaeche[y0:y1, x0:x1] > 0
        j0, j1 = (int(np.searchsorted(self._bzeilen, g)) for g in (y0, y1))
        i0, i1 = (int(np.searchsorted(self._bspalten, g)) for g in (x0, x1))
        teil = flaeche[self._bzeilen[j0:j1]][:, self._bspalten[i0:i1]] > 0
        ys, xs = np.nonzero(teil)
        if len(ys) == 0:
            return None
        a0, a1, b0, b1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
        return j0 + a0, j0 + a1, i0 + b0, i0 + b1, teil[a0:a1, b0:b1]

    def stand(self) -> np.ndarray:
        """Pinselstand für eine Hand-Kontur: Kopie der Werkzeugmaske im Bezugsraster."""
        return self._bw.copy()

    def stand_gleich(self, stand: np.ndarray | None) -> bool:
        """Entspricht `stand` (aus `stand()`) der aktuellen Werkzeugmaske?"""
        return stand is not None and np.array_equal(stand, self._bw)

    def im_raster(self, maske: np.ndarray | None) -> np.ndarray | None:
        """Maske im Bezugsraster (etwa ein Pinselstand) im Anzeigeraster, mit derselben Abtastung wie `werkzeug`.
        Passt die Form zu keinem der beiden Raster, kommt None."""
        if maske is None:
            return None
        if maske.shape == (self._bh, self._bb):
            return maske if self._gleich else maske[self._zeilen][:, self._spalten]
        return maske if maske.shape == (self.hoehe, self.breite) else None

    # Änderungen (alle im Bezugsraster)

    def _merken(self, y0: int, y1: int, x0: int, x1: int, stapel: list[_Schritt]) -> None:
        """Legt den aktuellen Zustand des Ausschnitts auf den Stapel (Rückgängig oder Wiederholen)."""
        stapel.append(_Schritt(y0, y1, x0, x1, self._bw[y0:y1, x0:x1].copy(), self._bp[y0:y1, x0:x1].copy()))
        del stapel[:-MAX_RUECKGAENGIG]

    def _setzen(self, bereich: tuple[int, int, int, int, np.ndarray], werkzeug: int, papier: int) -> None:
        y0, y1, x0, x1, betroffen = bereich
        self._merken(y0, y1, x0, x1, self._schritte)
        self._wieder.clear()
        self._bw[y0:y1, x0:x1][betroffen] = werkzeug
        self._bp[y0:y1, x0:x1][betroffen] = papier
        self._anzeige_auffrischen(y0, y1, x0, x1)

    def _anwenden(self, flaeche: np.ndarray, ziel: Ziel) -> bool:
        """Setzt die Fläche (255 = betroffen, im Anzeigeraster) in der Zielmaske und löscht sie in der anderen."""
        bereich = self._in_bezug(flaeche)
        if bereich is None:
            return False
        if ziel is Ziel.WERKZEUG:
            self._setzen(bereich, 255, 0)
        else:
            self._setzen(bereich, 0, 255)
        return True

    def pinsel(self, punkte_px: list[tuple[float, float]] | np.ndarray, radius_mm: float,
               ziel: Ziel = Ziel.WERKZEUG) -> bool:
        """Pinselstrich entlang der Punkte mit rundem Pinsel."""
        return self._anwenden(strich_maske(punkte_px, radius_mm, (self.hoehe, self.breite)), ziel)

    def flaeche_anwenden(self, flaeche: np.ndarray, ziel: Ziel = Ziel.WERKZEUG) -> bool:
        """Fertige Strichfläche (255, Anzeigeraster) als ein Schritt, etwa an einer Achse gefaltet (Block 142)."""
        return self._anwenden(flaeche, ziel)

    def bereich_uebernehmen(self, quelle: "Korrektur", flaeche: np.ndarray) -> bool:
        """Beide Masken von `quelle` in der Fläche (255, Anzeigeraster) in diese Korrektur kopieren, als ein
        rückgängig machbarer Schritt (Block 144: Linienebene anlegen). Außerhalb der Fläche bleibt alles, wie es ist,
        auch Striche anderer Werkzeuge. Kopiert wird im Bezugsraster; beide Korrekturen gehören zum selben Foto.
        False, wenn sich nichts ändert."""
        if quelle.bezug_form != self.bezug_form:
            raise ValueError("Korrekturen verschiedener Fotos")
        bereich = self._in_bezug(flaeche)
        if bereich is None:
            return False
        y0, y1, x0, x1, betroffen = bereich
        neu_w = quelle._bw[y0:y1, x0:x1][betroffen]
        neu_p = quelle._bp[y0:y1, x0:x1][betroffen]
        if (np.array_equal(self._bw[y0:y1, x0:x1][betroffen], neu_w)
                and np.array_equal(self._bp[y0:y1, x0:x1][betroffen], neu_p)):
            return False
        self._merken(y0, y1, x0, x1, self._schritte)
        self._wieder.clear()
        self._bw[y0:y1, x0:x1][betroffen] = neu_w
        self._bp[y0:y1, x0:x1][betroffen] = neu_p
        self._anzeige_auffrischen(y0, y1, x0, x1)
        return True

    def radieren(self, punkte_px: list[tuple[float, float]] | np.ndarray, radius_mm: float) -> bool:
        """Korrekturen entlang des Strichs entfernen (beide Masken). False, wenn dort nichts war."""
        return self.radieren_flaeche(strich_maske(punkte_px, radius_mm, (self.hoehe, self.breite)))

    def radieren_flaeche(self, flaeche: np.ndarray) -> bool:
        """Korrekturen in der Fläche (255, Anzeigeraster) entfernen; False, wenn dort nichts war."""
        bereich = self._in_bezug(flaeche)
        if bereich is None:
            return False
        y0, y1, x0, x1, betroffen = bereich
        betroffen = betroffen & ((self._bw[y0:y1, x0:x1] > 0) | (self._bp[y0:y1, x0:x1] > 0))
        ys, xs = np.nonzero(betroffen)
        if len(ys) == 0:
            return False
        a0, a1, b0, b1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
        self._setzen((y0 + a0, y0 + a1, x0 + b0, x0 + b1, betroffen[a0:a1, b0:b1]), 0, 0)
        return True

    def lasso(self, ecken_px: list[tuple[float, float]] | np.ndarray, ziel: Ziel) -> bool:
        """Gefülltes Polygon."""
        ecken = np.asarray(ecken_px, dtype=float).reshape(-1, 2)
        if len(ecken) < 3:
            return False
        flaeche = np.zeros((self.hoehe, self.breite), dtype=np.uint8)
        cv2.fillPoly(flaeche, [np.round(ecken).astype(np.int32)], 255)
        return self._anwenden(flaeche, ziel)

    def _zuruecklegen(self, von: list[_Schritt], nach: list[_Schritt]) -> bool:
        if not von:
            return False
        s = von.pop()
        self._merken(s.y0, s.y1, s.x0, s.x1, nach)
        self._bw[s.y0:s.y1, s.x0:s.x1] = s.werkzeug
        self._bp[s.y0:s.y1, s.x0:s.x1] = s.papier
        self._anzeige_auffrischen(s.y0, s.y1, s.x0, s.x1)
        return True

    def rueckgaengig(self) -> bool:
        return self._zuruecklegen(self._schritte, self._wieder)

    def wiederholen(self) -> bool:
        """Den zuletzt rückgängig gemachten Schritt wieder anwenden."""
        return self._zuruecklegen(self._wieder, self._schritte)

    def loeschen(self) -> None:
        """Alle Korrekturen entfernen (als ein rückgängig machbarer Schritt)."""
        if self.leer:
            return
        self._merken(0, self._bh, 0, self._bb, self._schritte)
        self._wieder.clear()
        self._bw[:] = 0
        self._bp[:] = 0
        self._anzeige_auffrischen(0, self._bh, 0, self._bb)

    def groesse_setzen(self, hoehe: int, breite: int) -> None:
        """Anderes Anzeigeraster desselben Fotos (eigener Maßstab, F60), an Ort und Stelle. Masken und Schritte
        bleiben im Bezugsraster und unverändert; nur `werkzeug` und `papier` werden neu abgetastet. Verlaufsschritte,
        die dieses Objekt halten, bleiben gültig, und jeder Wechsel zurück zeigt pixelgleich dasselbe."""
        if (hoehe, breite) != (self.hoehe, self.breite):
            self.hoehe, self.breite = hoehe, breite
            self._abbildung_rechnen()

    # Speichern und Laden

    @staticmethod
    def dateipfad(bildpfad: str | Path) -> Path:
        """PNG neben dem Bild: Zange.jpeg -> Zange.korrektur.png"""
        bildpfad = Path(bildpfad)
        return bildpfad.with_name(bildpfad.stem + ".korrektur.png")

    @staticmethod
    def dateipfad_linie(bildpfad: str | Path) -> Path:
        """PNG der Linienebene neben dem Bild (Block 144): Zange.jpeg -> Zange.korrektur_linie.png"""
        bildpfad = Path(bildpfad)
        return bildpfad.with_name(bildpfad.stem + ".korrektur_linie.png")

    @staticmethod
    def dateipfade(bildpfad: str | Path) -> tuple[Path, Path]:
        """Beide Korrekturdateien eines Fotos: Taschen- und Linienebene."""
        return Korrektur.dateipfad(bildpfad), Korrektur.dateipfad_linie(bildpfad)

    def leere_kopie(self) -> "Korrektur":
        """Leere Korrektur mit demselben Bezugs- und Anzeigeraster (Linienebene eines Fotos ohne Datei)."""
        k = Korrektur(*self.bezug_form)
        k.groesse_setzen(self.hoehe, self.breite)
        return k

    def speichern(self, pfad: str | Path) -> None:
        pfad = Path(pfad)
        if self.leer:
            if pfad.exists():
                pfad.unlink()
            return
        daten = np.zeros((self._bh, self._bb), dtype=np.uint8)     # im Bezugsraster, beim eigenen Maßstab das Foto
        daten[self._bw > 0] = _WERT_WERKZEUG
        daten[self._bp > 0] = _WERT_PAPIER
        erfolg, puffer = cv2.imencode(".png", daten)
        if erfolg:
            pfad.write_bytes(puffer.tobytes())

    @classmethod
    def laden(cls, pfad: str | Path, hoehe: int, breite: int) -> "Korrektur":
        """Lädt die Masken in ein Bezugsraster `hoehe` × `breite`; passt die Größe nicht (anderes Bild, andere
        Entzerrung), kommt eine leere Korrektur."""
        k = cls(hoehe, breite)
        pfad = Path(pfad)
        if not pfad.exists():
            return k
        daten = cv2.imdecode(np.frombuffer(pfad.read_bytes(), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
        if daten is None or daten.shape[:2] != (hoehe, breite):
            return k
        if daten.ndim == 3:
            daten = daten[:, :, 0]
        k._bw[daten == _WERT_WERKZEUG] = 255
        k._bp[daten == _WERT_PAPIER] = 255
        return k
