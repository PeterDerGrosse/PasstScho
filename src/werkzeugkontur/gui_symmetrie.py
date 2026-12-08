# SPDX-License-Identifier: GPL-3.0-or-later
"""Symmetrie-Modus der Erfassung (Block 142): Bedienung im Hauptfenster.

Werkzeug „Symmetrie“ (Taste S) in der linken Leiste. Am gewählten Werkzeug sucht das Programm die Achse mit bester
Deckung von Umriss und Spiegelbild; ab DECKUNG_VORSCHLAG erscheint sie gestrichelt als Vorschlag, wirksam nur per
Klick darauf. Zwei Klicks ziehen eine eigene Achse (Fang auf 0°/90° und den Schwerpunkt), ihre Endpunkte lassen sich
ziehen; der andere Endpunkt bleibt dabei fest, der Fang dreht nur um ihn (Block 145). Die Spiegelseite wird
gestrichelt und abgeblendet gezeichnet. „Seite tauschen“ und „Spiegelung lösen“ stehen im Rechtsklickmenü und in der
Seitenleiste. Jede Aktion ist ein Schritt im Verlauf.

`SymmetrieErfassung` ist eine Mischklasse für `gui.Hauptfenster` (kein QObject); sie benutzt dessen Zustand
(`vorbereitet`, `ergebnis`, `auswahl`, `vorschau`, `verlauf`) und Methoden (`_merken`, `neu_rechnen`, `werkzeug_auswaehlen`,
`_anzeige_aktualisieren`, `_werkzeug_bei`, `_werkzeugname`, `linie_gewaehlt`, `_gewaehlte_linienebene`).

Linienebene (Block 144): Ist am gewählten Werkzeug die Linie gewählt, gilt alles der Linie. Die Achse liegt dann an der
Linienebene (`Linienebene.symmetrie`), Geometrie und Hand-Kontur kommen aus dem Ergebnis der Linie (`_sym_ziel`). Das
Werkzeug selbst (Anker, Treffer im Bild) bleibt das der Tasche.
"""

from __future__ import annotations

import math
from dataclasses import replace

import cv2
import numpy as np
from PySide6.QtCore import QLineF, QPointF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsPathItem

from . import PX_PRO_MM
from . import gui_kontextmenue as km
from . import symmetrie as sy
from .bausteine import Ziehpunkt, expertenmodus_aktiv
from .bibliothek import schwerpunkt_und_achse
from .geometrie import (Biegung, Kontur, Segment, bogenmitte, kontur_abtasten, kontur_kopie, mm_nach_px,
                        punkt_einfuegen, punkt_entfernen, punkt_verschieben, segment_bei, segment_biegen, segment_gerade)
from .pipeline import Handkontur, Stufe, handkontur_fuer, punkt_im_werkzeug, symmetrisch_machen
from .protokoll import schritt
from .sprache import tx, zahl
from .stil import DUNKEL

FARBE_ACHSE = QColor(DUNKEL["akzent"])
FARBE_SPIEGEL = QColor("#8a2be2")        # Spiegelseite der Kontur: Violett, unabhängig vom Theme (Foto auf Papier)
FANG_PX = 10.0                          # Fang auf Achse und Schwerpunkt, Bildschirmpixel


def _abstand_zur_strecke(p, a, b) -> float:
    a, b, p = np.asarray(a, float), np.asarray(b, float), np.asarray(p, float)
    d = b - a
    t = float(np.clip(np.dot(p - a, d) / max(float(np.dot(d, d)), 1e-12), 0.0, 1.0))
    return float(np.linalg.norm(p - (a + t * d)))


class _SpiegelPfad(QGraphicsPathItem):
    """Gestrichelte Spiegelseite mit weißer Unterlage; setPath führt die Unterlage mit."""

    def __init__(self, pfad: QPainterPath, unterlage: QGraphicsPathItem) -> None:
        super().__init__(pfad)
        self.unterlage = unterlage

    def setPath(self, pfad: QPainterPath) -> None:  # noqa: N802
        super().setPath(pfad)
        self.unterlage.setPath(pfad)


class SymmetrieErfassung:
    """Mischklasse für das Hauptfenster: Symmetrie-Modus, Achse setzen, Seite tauschen, Spiegelung lösen."""

    def _symmetrie_init(self) -> None:
        self._sym_vorschlag: tuple[tuple[float, float], sy.Vorschlag] | None = None   # Anker im Werkzeug, Vorschlag
        self._sym_klick1: tuple[float, float] | None = None     # erster Punkt einer eigenen Achse
        self._sym_gummi: QGraphicsLineItem | None = None         # Linie vom ersten Punkt zur Maus
        self._sym_zug: tuple[tuple[float, float], tuple[float, float]] | None = None   # Achse beim Ziehen
        self._sym_achse_item: QGraphicsLineItem | None = None
        self._sym_schieb = False                                 # Zug ist ein Verschieben der ganzen Achse
        self._sym_griffe: list[Ziehpunkt] = []
        self._fs_spiegel: _SpiegelPfad | None = None             # Spiegelseite im Feinschliff
        self._fs_halb: QGraphicsPathItem | None = None           # Arbeitsseite im Feinschliff (Vorschau beim Ziehen)

    # Hilfen

    def _sym_modus(self) -> bool:
        from .gui import Modus
        return self.vorschau.modus is Modus.SYMMETRIE

    def _sym_gewaehlt(self):
        if self.ergebnis is None or self.auswahl is None or not 0 <= self.auswahl < len(self.ergebnis.werkzeuge):
            return None
        return self.ergebnis.werkzeuge[self.auswahl]

    def _sym_ziel(self):
        """Ergebnis der gewählten Ebene: die Linie (None, wenn sie nichts gefunden hat) oder die Tasche (Block 144)."""
        w = self._sym_gewaehlt()
        if w is None or not self.linie_gewaehlt():
            return w
        return w.linie if w.linienebene is not None else None

    def symmetrie_von(self, index: int) -> sy.Symmetrie | None:
        """Symmetrie des Werkzeugs `index` (gesetzt, auch wenn die Spiegelung gerade nicht geht); am gewählten
        Werkzeug mit gewählter Linie die Achse der Linienebene (Block 144)."""
        if self.ergebnis is None or self.vorbereitet is None or not 0 <= index < len(self.ergebnis.werkzeuge):
            return None
        if index == self.auswahl and self.linie_gewaehlt():
            return self._gewaehlte_linienebene().symmetrie
        return sy.symmetrie_fuer(self.vorbereitet.symmetrien, self.ergebnis.werkzeuge[index].werkzeug.aussen)

    def _fang_px(self) -> float:
        return FANG_PX / max(self.vorschau.transform().m11(), 1e-6)

    def _schwerpunkt_px(self, w) -> tuple[float, float] | None:
        """Flächenschwerpunkt des ungespiegelten Umrisses (die gespiegelte Kontur hat ihn immer auf der Achse)."""
        if w is None:
            return None
        umriss = w.aussen_fein_px if w.aussen_fein_px is not None else w.werkzeug.aussen
        p = np.asarray(umriss, dtype=np.float32).reshape(-1, 2)
        m = cv2.moments(p)
        if abs(m["m00"]) < 1e-9:
            return float(p[:, 0].mean()), float(p[:, 1].mean())
        return float(m["m10"] / m["m00"]), float(m["m01"] / m["m00"])

    def symmetrie_vorschlag(self) -> sy.Vorschlag | None:
        """Vorschlag am gewählten Werkzeug, solange er zu ihm gehört."""
        if self._sym_vorschlag is None:
            return None
        anker, vorschlag = self._sym_vorschlag
        return vorschlag if self.auswahl is not None and self._werkzeug_bei(*anker) == self.auswahl else None

    # Modus

    def symmetrie_beginnen(self) -> None:
        """Modus an: ein einzelnes Werkzeug gleich wählen, am gewählten den Achsvorschlag suchen."""
        self._sym_klick1 = None
        if self.ergebnis is None:
            return
        if self.auswahl is None and len(self.ergebnis.werkzeuge) == 1:
            self.werkzeug_auswaehlen(0)
        self._symmetrie_vorschlagen()
        self._anzeige_aktualisieren()
        self._symmetrie_melden()

    def symmetrie_beenden(self) -> None:
        self._sym_klick1 = None
        self._sym_zug = None
        self._sym_vorschlag = None

    def _symmetrie_vorschlagen(self) -> None:
        """Achse mit bester Deckung am gewählten Werkzeug suchen (Start: Schwerpunkt und Hauptachse)."""
        w = self._sym_gewaehlt()
        ziel = self._sym_ziel()                     # Linie oder Tasche (Block 144)
        if w is None or ziel is None:
            self._sym_vorschlag = None
            return
        if self._sym_vorschlag is not None and self._werkzeug_bei(*self._sym_vorschlag[0]) == self.auswahl:
            return
        anker = punkt_im_werkzeug(w.werkzeug.aussen)
        (cx, cy), winkel = schwerpunkt_und_achse(ziel.kontur)
        mitte = mm_nach_px(np.array([[cx, cy]]), self._bild_hoehe())[0]
        winkel_px = None if winkel is None else (-winkel) % 180.0      # y zeigt im Bild nach unten
        self._sym_vorschlag = (anker, sy.achse_suchen(ziel.werkzeug.aussen, (float(mitte[0]), float(mitte[1])),
                                                      winkel_px))

    def _symmetrie_melden(self) -> None:
        """Text der schwebenden Leiste und Statuszeile nach dem Stand."""
        from .gui import BEREICH_ERFASSUNG
        w = self._sym_gewaehlt()
        knopf_frei = w is not None and self.symmetrie_von(self.auswahl) is not None
        if hasattr(self, "label_symmetrie"):
            if w is None:
                text = tx("erfassung.symmetrie.bild_waehlen")
            elif self._sym_klick1 is not None:
                text = tx("erfassung.symmetrie.bild_zweiter")
            elif knopf_frei:
                text = tx("erfassung.symmetrie.bild_aktiv", name=self._werkzeugname(self.auswahl))
            else:
                v = self.symmetrie_vorschlag()
                prozent = zahl(100 * v.deckung, 0) if v is not None else "–"
                text = tx("erfassung.symmetrie.bild_vorschlag" if v is not None and v.deckung >= sy.DECKUNG_VORSCHLAG
                          else "erfassung.symmetrie.bild_kein_vorschlag", name=self._werkzeugname(self.auswahl),
                          prozent=prozent, schwelle=zahl(100 * sy.DECKUNG_VORSCHLAG, 0))
            self.label_symmetrie.setText(text)
            self.bildflaeche.anordnen()
        self._symmetrie_knoepfe()
        if not self._sym_modus():
            return
        if w is None:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_waehlen"))

    def _symmetrie_knoepfe(self) -> None:
        """Seitenleiste: Zeile „Symmetrie“ nur am gewählten Werkzeug mit Achse."""
        if not hasattr(self, "rahmen_symmetrie"):
            return
        da = self._sym_ziel() is not None and self.symmetrie_von(self.auswahl) is not None
        self.rahmen_symmetrie.setVisible(da)
        # Block 144: im einfachen Modus statt „Seite tauschen / Spiegelung lösen“ der Link in den Expertenmodus
        self.label_symmetrie_experte.setVisible(not expertenmodus_aktiv())
        if da:
            sym = self.symmetrie_von(self.auswahl)
            w = self._sym_ziel()
            frei = w.hand is None
            self.knopf_seite_tauschen.setEnabled(frei)
            self.knopf_seite_tauschen.setToolTip(tx("erfassung.symmetrie.seite_tauschen_tipp" if frei
                                                    else "erfassung.symmetrie.seite_gesperrt_tipp"))
            if w.symmetrie is None:
                self.label_symmetrie_info.setText(tx("erfassung.symmetrie.info_geht_nicht"))
            elif sym.deckung is not None:
                self.label_symmetrie_info.setText(tx("erfassung.symmetrie.info", prozent=zahl(100 * sym.deckung, 0)))
            else:
                self.label_symmetrie_info.setText(tx("erfassung.symmetrie.info_ohne"))

    @staticmethod
    def _seite_fuer(sym: sy.Symmetrie, a0, a1) -> int:
        """Seite einer neuen Achse, wenn sie eine alte ersetzt: die Seite gilt zur Richtung a0 → a1 und bleibt,
        solange die Achse nicht umgedreht wurde."""
        _o, u_alt, _n = sy._achse(sym.a0, sym.a1)
        _o, u_neu, _n = sy._achse(a0, a1)
        return sym.seite if float(np.dot(u_alt, u_neu)) >= 0 else -sym.seite

    def symmetrie_zug_abbrechen(self) -> None:
        """Esc beim Ziehen eines Endpunkts: die Achse bleibt, wie sie war."""
        self._sym_zug = None
        self._anzeige_aktualisieren()

    def symmetrie_esc(self) -> None:
        """Esc: eine halb gezogene Achse verwerfen, sonst den Modus beenden."""
        from .gui import Modus
        if self._sym_klick1 is not None:
            self._sym_klick1 = None
            self._anzeige_aktualisieren()
            self._symmetrie_melden()
            return
        self.modus_setzen(Modus.ZEIGER)

    # Klicks und Ziehen im Bild

    def _werkzeug_unter(self, x: float, y: float) -> int | None:
        index = self._werkzeug_bei(x, y)
        if index is None and self.ergebnis is not None:
            for i, w in enumerate(self.ergebnis.werkzeuge):
                umriss = mm_nach_px(kontur_abtasten(w.kontur), self._bild_hoehe()).astype(np.float32)
                if cv2.pointPolygonTest(umriss.reshape(-1, 1, 2), (float(x), float(y)), False) >= 0:
                    return i
        return index

    def symmetrie_klick(self, x: float, y: float, frei: bool = False) -> None:
        """Klick im Modus: zweiter Punkt einer eigenen Achse, Werkzeug wählen, Vorschlag übernehmen oder erster
        Punkt einer eigenen Achse."""
        from .gui import BEREICH_ERFASSUNG
        if self.ergebnis is None or self.vorbereitet is None:
            return
        fang = self._fang_px()
        if self._sym_klick1 is not None and self.auswahl is not None:
            p0, self._sym_klick1 = self._sym_klick1, None
            if math.dist(p0, (x, y)) < 2 * fang:
                self._anzeige_aktualisieren()
                self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_zu_kurz"))
                self._symmetrie_melden()
                return
            a0, a1 = sy.achse_fangen(p0, (x, y), self._schwerpunkt_px(self._sym_ziel()), fang, bewegt=1, frei=frei)
            alt = self.symmetrie_von(self.auswahl)
            seite = None if alt is None else self._seite_fuer(alt, a0, a1)
            self.symmetrie_setzen(self.auswahl, a0, a1, seite=seite, name=tx("erfassung.symmetrie.verlauf_eigene"))
            return
        index = self._werkzeug_unter(x, y)
        if index is not None and index != self.auswahl:
            self.werkzeug_auswaehlen(index)
            self._symmetrie_vorschlagen()
            self._anzeige_aktualisieren()
            self._symmetrie_melden()
            return
        if self.auswahl is None:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_waehlen"))
            return
        v = self.symmetrie_vorschlag()
        if (v is not None and v.deckung >= sy.DECKUNG_VORSCHLAG and self.symmetrie_von(self.auswahl) is None
                and _abstand_zur_strecke((x, y), v.a0, v.a1) <= fang):
            self.symmetrie_setzen(self.auswahl, v.a0, v.a1, deckung=v.deckung,
                                  name=tx("erfassung.symmetrie.verlauf_vorschlag"))
            return
        self._sym_klick1 = (x, y)
        self._anzeige_aktualisieren()
        self.symmetrie_maus(x, y)
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_zweiter"))
        self._symmetrie_melden()

    def symmetrie_maus(self, x: float, y: float, frei: bool = False) -> None:
        """Maus ohne Taste: die halb gezogene Achse folgt (mit Fang)."""
        if self._sym_klick1 is None or self._sym_gummi is None:
            return
        schwer = self._schwerpunkt_px(self._sym_ziel())
        a0, a1 = sy.achse_fangen(self._sym_klick1, (x, y), schwer, self._fang_px(), bewegt=1, frei=frei)
        self._sym_gummi.setLine(QLineF(QPointF(*a0), QPointF(*a1)))

    def symmetrie_treffer(self, x: float, y: float, radius: float) -> int | str | None:
        """Endpunkt (0 oder 1, Vorrang) der Achse des gewählten Werkzeugs unter (x, y), "achse" bei einem Treffer
        auf der Linie dazwischen, sonst None."""
        if self.auswahl is None:
            return None
        sym = self.symmetrie_von(self.auswahl)
        if sym is None:
            return None
        abstaende = [math.dist(p, (x, y)) for p in (sym.a0, sym.a1)]
        i = int(np.argmin(abstaende))
        if abstaende[i] <= radius:
            return i
        return "achse" if _abstand_zur_strecke((x, y), sym.a0, sym.a1) <= radius else None

    def symmetrie_ziehen(self, index: int, x: float, y: float, frei: bool = False) -> None:
        """Endpunkt ziehen: nur Linie und Griffe nachführen. Der andere Endpunkt bleibt fest (Block 145); Fang auf
        0°/90° um ihn, sonst Drehung durch den Schwerpunkt (Alt: kein Fang)."""
        sym = self.symmetrie_von(self.auswahl) if self.auswahl is not None else None
        if sym is None:
            return
        fest = sym.a1 if index == 0 else sym.a0
        p0, p1 = ((x, y), fest) if index == 0 else (fest, (x, y))
        a0, a1 = sy.achse_fangen(p0, p1, self._schwerpunkt_px(self._sym_ziel()), self._fang_px(), bewegt=index,
                                frei=frei, gegenpunkt_fest=True)
        self._sym_zug = (a0, a1)
        self._sym_schieb = False
        self._sym_achse_nachfuehren(a0, a1)

    def _sym_achse_nachfuehren(self, a0, a1) -> None:
        if self._sym_achse_item is not None:
            self._sym_achse_item.setLine(QLineF(QPointF(*a0), QPointF(*a1)))
        for griff, p in zip(self._sym_griffe, (a0, a1)):
            griff.setPos(*p)

    def symmetrie_schieben(self, start, x: float, y: float, frei: bool = False) -> None:
        """Achse am Strich parallel verschieben: die Bewegung gilt nur entlang der Normalen, Winkel und Länge bleiben;
        Fang auf den Schwerpunkt (Alt: aus). Nur Linie und Griffe nachführen."""
        sym = self.symmetrie_von(self.auswahl) if self.auswahl is not None else None
        if sym is None or math.dist(sym.a0, sym.a1) < 1e-9:
            return
        _o, _u, n = sy._achse(sym.a0, sym.a1)
        versatz = float(np.dot(np.array([x - start[0], y - start[1]]), n))
        a0, a1 = sy.achse_schieben(sym.a0, sym.a1, versatz, self._schwerpunkt_px(self._sym_ziel()),
                                   self._fang_px(), frei)
        self._sym_zug = (a0, a1)
        self._sym_schieb = True
        self._sym_achse_nachfuehren(a0, a1)

    def symmetrie_loslassen(self) -> None:
        zug, self._sym_zug = self._sym_zug, None
        sym = self.symmetrie_von(self.auswahl) if self.auswahl is not None else None
        if zug is None or sym is None:
            return
        a0, a1 = zug
        if math.dist(a0, a1) < 2 * self._fang_px():
            self._anzeige_aktualisieren()
            return
        seite = self._seite_fuer(sym, a0, a1)
        if math.dist(a0, sym.a0) < 1e-6 and math.dist(a1, sym.a1) < 1e-6:
            self._anzeige_aktualisieren()                # nichts bewegt: kein Schritt
            return
        name = tx("erfassung.symmetrie.verlauf_verschieben" if self._sym_schieb
                  else "erfassung.symmetrie.verlauf_ziehen")
        self._sym_schieb = False
        self.symmetrie_setzen(self.auswahl, a0, a1, seite=seite, name=name)

    def symmetrie_menue(self, x: float, y: float) -> str | None:
        """Rechtsklick im Modus: Werkzeug darunter wählen, dann Seite tauschen und Spiegelung lösen."""
        index = self._werkzeug_unter(x, y)
        if index is not None and index != self.auswahl:
            self.werkzeug_auswaehlen(index)
            self._symmetrie_vorschlagen()
            self._anzeige_aktualisieren()
        if self.auswahl is None:
            return None
        self._symmetrie_aktionen()
        for aktion in (self.aktion_seite_tauschen, self.aktion_spiegelung_loesen):
            aktion.setVisible(True)          # das Menü der Liste blendet sie ohne Achse oder im einfachen Modus aus
        return km.zeigen(self.vorschau, [self.aktion_seite_tauschen, self.aktion_spiegelung_loesen],
                         self.menue_abfrage)

    def _symmetrie_aktionen(self) -> None:
        da = self.auswahl is not None and self.symmetrie_von(self.auswahl) is not None
        w = self._sym_ziel()
        self.aktion_seite_tauschen.setEnabled(da and w is not None and w.hand is None)
        self.aktion_spiegelung_loesen.setEnabled(da)

    # Aktionen (je ein Schritt im Verlauf)

    def _symmetrien_merken(self, name: str, vorher: list[sy.Symmetrie], hand_vorher=None, linien_vorher=None) -> None:
        """Schritt im Verlauf: Achsen, bei Bedarf Hand-Konturen und Linienebenen (Block 144) als Kopien."""
        v = self.vorbereitet
        nachher = [s.kopie() for s in v.symmetrien]
        hand_nachher = [h.kopie() for h in v.handkonturen] if hand_vorher is not None else None
        linien_nachher = [l.kopie() for l in v.linien] if linien_vorher is not None else None

        def setzen(stand: list[sy.Symmetrie], hand, linien) -> None:
            v.symmetrien[:] = [s.kopie() for s in stand]
            if hand is not None:
                v.handkonturen[:] = [h.kopie() for h in hand]
            if linien is not None:
                v.linien[:] = [l.kopie() for l in linien]

        self._merken(name, lambda: setzen(vorher, hand_vorher, linien_vorher),
                     lambda: setzen(nachher, hand_nachher, linien_nachher))
        self.verlauf.abschliessen()

    def symmetrie_setzen(self, index: int, a0, a1, seite: int | None = None, deckung: float | None = None,
                         name: str | None = None) -> sy.Symmetrie | None:
        """Achse am Werkzeug `index` setzen oder ersetzen (Pixel). Ohne `seite` wählt das Programm die Seite, deren
        Kontur besser an echten Bildkanten liegt; ohne `deckung` wird sie gerechnet."""
        from .gui import BEREICH_ERFASSUNG
        v = self.vorbereitet
        if v is None or self.ergebnis is None or not 0 <= index < len(self.ergebnis.werkzeuge):
            return None
        w = self.ergebnis.werkzeuge[index]
        ebene = self._gewaehlte_linienebene() if index == self.auswahl else None
        if ebene is not None:                       # Achse der Linie (Block 144): Geometrie aus deren Ergebnis
            w = self._sym_ziel()
            if w is None:
                return None
        a0 = (float(a0[0]), float(a0[1]))
        a1 = (float(a1[0]), float(a1[1]))
        umriss = w.aussen_fein_px if w.aussen_fein_px is not None else w.werkzeug.aussen
        if seite is None:
            if v.hinweise is not None:
                seite = sy.arbeitsseite_waehlen(v.hinweise.kantenstaerke, umriss, a0, a1)[0]
            else:
                seite = 1
        if deckung is None:
            deckung = sy.deckung(w.werkzeug.aussen, a0, a1)
        vorher = [s.kopie() for s in v.symmetrien]
        linien_vorher = [l.kopie() for l in v.linien]
        if ebene is not None:
            sym = ebene.symmetrie
            if sym is None:
                sym = ebene.symmetrie = sy.Symmetrie(ebene.punkt, a0, a1, int(seite), float(deckung))
            else:
                sym.a0, sym.a1, sym.seite, sym.deckung = a0, a1, int(seite), float(deckung)
        else:
            sym = sy.symmetrie_fuer(v.symmetrien, w.werkzeug.aussen)
            if sym is None:
                sym = sy.Symmetrie(punkt_im_werkzeug(w.werkzeug.aussen), a0, a1, int(seite), float(deckung))
                v.symmetrien.append(sym)
            else:
                sym.a0, sym.a1, sym.seite, sym.deckung = a0, a1, int(seite), float(deckung)
        schritt("Erfassung", "Symmetrie setzen")
        self._symmetrien_merken(name or tx("erfassung.symmetrie.verlauf_eigene"), vorher,
                                linien_vorher=linien_vorher if ebene is not None else None)
        self.neu_rechnen(Stufe.FEIN)
        self._symmetrie_melden()
        w = self._sym_ziel()
        if w is not None and w.symmetrie is None:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_geht_nicht"), art="warnung")
        else:
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_gesetzt",
                                                          name=self._werkzeugname(index),
                                                          prozent=zahl(100 * deckung, 0)))
        return sym

    def seite_tauschen(self) -> bool:
        """Arbeitsseite und Spiegelseite tauschen (ein Schritt)."""
        from .gui import BEREICH_ERFASSUNG
        if self.auswahl is None or self.vorbereitet is None:
            return False
        sym = self.symmetrie_von(self.auswahl)
        if sym is None:
            return False
        w = self._sym_ziel()
        if w is not None and w.hand is not None:
            # eine Hand-Kontur (Feinschliff) ist schon symmetrisch: tauschen ergäbe dieselbe Kontur
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_seite_gesperrt"),
                                    art="warnung")
            return False
        vorher = [s.kopie() for s in self.vorbereitet.symmetrien]
        linien_vorher = [l.kopie() for l in self.vorbereitet.linien] if self.linie_gewaehlt() else None
        sym.seite = -sym.seite
        self._symmetrien_merken(tx("erfassung.symmetrie.verlauf_seite"), vorher, linien_vorher=linien_vorher)
        self.neu_rechnen(Stufe.FEIN)
        self._symmetrie_melden()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_seite"))
        return True

    def spiegelung_loesen(self) -> bool:
        """Die gespiegelte Kontur wird eine freie Hand-Kontur (F59), die Achse fällt weg (ein Schritt)."""
        from .gui import BEREICH_ERFASSUNG
        w = self._sym_gewaehlt()
        v = self.vorbereitet
        if w is None or v is None:
            return False
        sym = self.symmetrie_von(self.auswahl)
        if sym is None:
            return False
        ebene = self._gewaehlte_linienebene()
        if ebene is not None:                       # Linie (Block 144): die gespiegelte Linie wird ihre Hand-Kontur
            l = self._sym_ziel()
            if l is None:
                return False
            linien_vorher = [x.kopie() for x in v.linien]
            k = v.linienkorrektur()
            if ebene.hand is None:
                ebene.hand = Handkontur(ebene.punkt, kontur_kopie(l.kontur), k.stand())
            else:
                ebene.hand.kontur = kontur_kopie(l.kontur)
                if not k.stand_gleich(ebene.hand.pinsel_stand):
                    ebene.hand.pinsel_stand = k.stand()
            ebene.symmetrie = None
            self._symmetrien_merken(tx("erfassung.symmetrie.verlauf_loesen"), [s.kopie() for s in v.symmetrien],
                                    linien_vorher=linien_vorher)
            l.symmetrie, l.hand = None, ebene.hand
            self._anzeige_aktualisieren()
            self._symmetrie_melden()
            self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_geloest",
                                                          name=self._werkzeugname(self.auswahl)))
            return True
        vorher = [s.kopie() for s in v.symmetrien]
        hand_vorher = [h.kopie() for h in v.handkonturen]
        hand = handkontur_fuer(v.handkonturen, w.werkzeug.aussen)
        if hand is None:
            hand = Handkontur(punkt_im_werkzeug(w.werkzeug.aussen), kontur_kopie(w.kontur), v.korrektur.stand())
            v.handkonturen.append(hand)
        else:
            hand.kontur = kontur_kopie(w.kontur)
            if not v.korrektur.stand_gleich(hand.pinsel_stand):
                hand.pinsel_stand = v.korrektur.stand()
        v.symmetrien.remove(sym)
        self._symmetrien_merken(tx("erfassung.symmetrie.verlauf_loesen"), vorher, hand_vorher)
        w.symmetrie, w.hand = None, hand          # die Kontur bleibt, wie sie ist: kein Neurechnen
        self._anzeige_aktualisieren()
        self._symmetrie_melden()
        self.statusBar().melden(BEREICH_ERFASSUNG, tx("erfassung.symmetrie.status_geloest",
                                                      name=self._werkzeugname(self.auswahl)))
        return True

    # Pinsel: Striche auf der Spiegelseite wirken auf der Arbeitsseite

    def symmetrie_falten(self, flaeche: np.ndarray, punkte, beide: bool = False) -> np.ndarray:
        """Pinselfläche (Anzeigeraster) an der Achse des Werkzeugs falten, an dem der Strich liegt. `beide`
        (Radierer): Strich und Spiegelbild zusammen, damit er auf beiden Seiten löscht."""
        if self.ergebnis is None or self.vorbereitet is None:
            return flaeche
        p = np.asarray(punkte, dtype=float).reshape(-1, 2)
        if len(p) == 0:
            return flaeche
        # Linie gewählt (Block 144): nur die Achse der Linienebene des gewählten Werkzeugs zählt
        ebene = self._gewaehlte_linienebene()
        if ebene is not None:
            paare = [(self.ergebnis.werkzeuge[self.auswahl], ebene.symmetrie)]
        else:
            paare = [(w, sy.symmetrie_fuer(self.vorbereitet.symmetrien, w.werkzeug.aussen))
                     for w in self.ergebnis.werkzeuge]
        grenze = -5.0 * PX_PRO_MM
        bester = None
        for w, sym in paare:
            if sym is None:
                continue
            nah = max(cv2.pointPolygonTest(w.werkzeug.aussen, (float(x), float(y)), True) for x, y in p)
            if nah >= grenze and (bester is None or nah > bester[0]):
                bester = (nah, sym)
        if bester is None:
            return flaeche
        sym = bester[1]
        if beide:
            return flaeche | sy.maske_spiegeln(flaeche, sym.a0, sym.a1)
        return sy.maske_falten(flaeche, sym.a0, sym.a1, sym.seite)

    # Feinschliff: Spiegelpunkt wandert mit, Punkte auf der Achse bleiben auf ihr

    def _fs_achse(self, w):
        return None if w is None or w.symmetrie is None else w.symmetrie.achse_mm(self._bild_hoehe())

    def _fs_symmetrisch(self, w, kontur: Kontur) -> Kontur:
        if w is None or w.symmetrie is None:
            return kontur
        return symmetrisch_machen(kontur, w.symmetrie, self._bild_hoehe()) or kontur

    def fs_verschieben(self, w, index: int, punkt: tuple[float, float]) -> Kontur:
        """Eckpunkt `index` nach `punkt` (mm). Mit Achse: ein Punkt der Spiegelseite bewegt seinen Partner auf der
        Arbeitsseite, ein Punkt auf der Achse bleibt auf ihr, kein Punkt geht über sie hinweg."""
        achse = self._fs_achse(w)
        if achse is None:
            return punkt_verschieben(w.kontur, index, punkt)
        a0, a1, seite = achse
        alt = w.kontur.punkte[index]
        lage = sy.seite_von(alt, a0, a1, 1e-6)
        if lage == 0:
            return self._fs_symmetrisch(w, punkt_verschieben(w.kontur, index, sy.auf_achse(punkt, a0, a1)))
        j = sy.partner(w.kontur, index, a0, a1)
        if lage != seite:
            if j is None:
                return punkt_verschieben(w.kontur, index, punkt)
            index, j, punkt = j, index, sy.punkt_spiegeln(punkt, a0, a1)
        if sy.seite_von(punkt, a0, a1, 0.0) == -seite:
            punkt = sy.auf_achse(punkt, a0, a1)
        neu = punkt_verschieben(w.kontur, index, punkt)
        if j is not None and j != index:
            # der Partner geht vor dem Spiegeln mit: ein Segment über die Achse bleibt senkrecht zu ihr und eins
            neu = punkt_verschieben(neu, j, sy.punkt_spiegeln(punkt, a0, a1))
        return self._fs_symmetrisch(w, neu)

    def fs_einfuegen(self, w, segment: int, punkt: tuple[float, float]) -> Kontur:
        achse = self._fs_achse(w)
        if achse is None:
            return punkt_einfuegen(w.kontur, segment, punkt)
        a0, a1, seite = achse
        lage = sy.seite_von(punkt, a0, a1, 1e-3)
        if lage == -seite:
            punkt = sy.punkt_spiegeln(punkt, a0, a1)
            segment, _abstand = segment_bei(w.kontur, punkt)
        neu = punkt_einfuegen(w.kontur, segment, punkt)
        if lage != 0:                                       # das Spiegelbild gleich mit, wie beim Verschieben
            gegen = sy.punkt_spiegeln(punkt, a0, a1)
            neu = punkt_einfuegen(neu, segment_bei(neu, gegen)[0], gegen)
        return self._fs_symmetrisch(w, neu)

    def fs_entfernen(self, w, index: int) -> Kontur:
        achse = self._fs_achse(w)
        if achse is None:
            return punkt_entfernen(w.kontur, index)
        a0, a1, _seite = achse
        j = sy.partner(w.kontur, index, a0, a1)
        neu = w.kontur
        # Punkt und Partner zusammen entfernen (den höheren Index zuerst), sonst knickt ein Segment über die Achse
        for k in sorted({index, index if j is None else j}, reverse=True):
            neu = punkt_entfernen(neu, k)
        return self._fs_symmetrisch(w, neu)

    def fs_biegen(self, w, index: int, punkt: tuple[float, float], fang: float = 0.0,
                  frei: bool = False) -> tuple[Kontur, Biegung]:
        """Segment `index` durch `punkt` (mm) biegen (Block 145). Mit Achse: ein Segment der Spiegelseite biegt sein
        Gegenstück auf der Arbeitsseite mit gespiegeltem Zeiger, das Spiegelbild folgt beim Spiegeln. Bei einem
        Segment über die Achse (seine Endpunkte sind Spiegelpartner) bleibt der Zeiger auf der Achse, der Bogen
        bleibt so symmetrisch. Ein Segment auf der Achse bleibt, wie es ist. Biegung.mitte und Biegung.anschluss
        beziehen sich auf das gezogene Segment und die Eckpunkte von w.kontur."""
        achse = self._fs_achse(w)
        if achse is None:
            return segment_biegen(w.kontur, index, punkt, fang, frei)
        a0, a1, seite = achse
        k = w.kontur
        n = len(k.segmente)
        i = index % n
        s = k.segmente[i]
        lage = (sy.seite_von(s.start, a0, a1, 1e-6), sy.seite_von(s.ende, a0, a1, 1e-6))
        if lage == (0, 0):
            return kontur_kopie(k), Biegung(s.bulge, s.radius(), mitte=bogenmitte(s))
        if lage[0] == -lage[1] and sy.partner(k, i, a0, a1) == (i + 1) % n:
            neu, info = segment_biegen(k, i, sy.auf_achse(punkt, a0, a1), fang, frei)
            return self._fs_symmetrisch(w, neu), info
        gespiegelt = False
        if seite not in lage:
            # Spiegelseite: das Gegenstück läuft vom Partner des Endes zum Partner des Anfangs
            j = sy.partner(k, (i + 1) % n, a0, a1)
            if j is None or sy.partner(k, i, a0, a1) != (j + 1) % n:
                return segment_biegen(k, i, punkt, fang, frei)
            i, punkt, gespiegelt = j, sy.punkt_spiegeln(punkt, a0, a1), True
        m = sy.partner(k, (i + 1) % n, a0, a1)
        # Liegt eine Ecke auf der Achse, ist der Nachbar dort das Spiegelbild und biegt mit: knickfrei ist dann nur
        # die Richtung senkrecht zur Achse. Für den Fang tritt eine Gerade in dieser Richtung an seine Stelle.
        # Ein Bogen an einem Achspunkt darf die Achse berühren, aber nicht kreuzen (sonst verschöbe das Spiegeln den
        # Achspunkt): Grenze ist die Tangente längs der Achse.
        _o, richtung, normale = sy._achse(a0, a1)
        fang_kontur = kontur_kopie(k)
        s = k.segmente[i]
        bereich = [-1.0, 1.0]
        sehne = math.atan2(s.ende[1] - s.start[1], s.ende[0] - s.start[0])
        for ecke, nachbar, vorher in ((s.start, (i - 1) % n, True), (s.ende, (i + 1) % n, False)):
            if sy.seite_von(ecke, a0, a1, 1e-6) != 0:
                continue
            for d in (richtung, -richtung):
                phi = math.atan2(d[1], d[0])
                w_halb = (sehne - phi) if vorher else (phi - sehne)
                b = math.tan(((w_halb + math.pi) % (2 * math.pi) - math.pi) / 2)
                if b < 0:
                    bereich[0] = max(bereich[0], b)
                else:
                    bereich[1] = min(bereich[1], b)
            if nachbar == m:
                p = np.asarray(ecke, dtype=float)
                d = seite * normale if vorher else -seite * normale
                fang_kontur.segmente[nachbar] = (Segment(tuple(p - d), ecke) if vorher else Segment(ecke, tuple(p + d)))
        gebogen, info = segment_biegen(fang_kontur, i, punkt, fang, frei, bereich=tuple(bereich))
        neu = kontur_kopie(k)
        neu.segmente[i] = gebogen.segmente[i]
        if m is not None and m != i and sy.partner(k, i, a0, a1) == (m + 1) % n:
            # Gegenstück gleich mit: gespiegelt und rückwärts behält der Bulge sein Vorzeichen
            g = neu.segmente[m]
            neu.segmente[m] = Segment(g.start, g.ende, info.bulge, "bogen" if info.bulge else "gerade")
        if gespiegelt:
            anschluss = None if info.anschluss is None else sy.partner(k, info.anschluss, a0, a1)
            info = replace(info, anschluss=anschluss, mitte=sy.punkt_spiegeln(info.mitte, a0, a1))
        return self._fs_symmetrisch(w, neu), info

    def fs_gerade(self, w, index: int) -> Kontur:
        """Segment `index` gerade machen; mit Achse auch sein Spiegelbild."""
        neu = segment_gerade(w.kontur, index)
        achse = self._fs_achse(w)
        if achse is None:
            return neu
        a0, a1, _seite = achse
        n = len(neu.segmente)
        i = index % n
        m = sy.partner(w.kontur, (i + 1) % n, a0, a1)
        if m is not None and sy.partner(w.kontur, i, a0, a1) == (m + 1) % n:
            neu = segment_gerade(neu, m)
        return self._fs_symmetrisch(w, neu)

    def fs_vorschau(self, kontur: Kontur) -> None:
        """Beim Ziehen im Feinschliff: Arbeitsseite und Marker nachführen."""
        w = self._feinschliff_werkzeug()
        if w is None or w.symmetrie is None:
            return
        arbeit, spiegel = self._halbpfad(kontur, w.symmetrie)
        if self._fs_halb is not None:
            self._fs_halb.setPath(arbeit)
        if self._fs_spiegel is not None:
            self._fs_spiegel.setPath(spiegel)
        punkte = mm_nach_px(kontur.punkte, self._bild_hoehe())
        if len(punkte) == len(self._fs_marker):
            for marker, (x, y) in zip(self._fs_marker, punkte):
                marker.setPos(float(x), float(y))

    # Zeichnen

    def _halbpfad(self, kontur: Kontur, sym: sy.Symmetrie) -> tuple[QPainterPath, QPainterPath]:
        """Pfade der Arbeitsseite und der Spiegelseite (Pixel), aus der abgetasteten Kontur."""
        hoehe = self._bild_hoehe()
        mm = kontur_abtasten(kontur, 0.3)
        px = mm_nach_px(mm, hoehe)
        a0, a1, seite = sym.achse_mm(hoehe)
        o, _u, n = sy._achse(a0, a1)
        d = (mm - o) @ n * seite
        arbeit, spiegel = QPainterPath(), QPainterPath()
        anzahl = len(px)
        for pfad, auf_seite in ((arbeit, d >= -1e-6), (spiegel, d <= 1e-6)):
            offen = False
            for k in range(anzahl + 1):
                i = k % anzahl
                if auf_seite[i]:
                    if not offen:
                        pfad.moveTo(float(px[i, 0]), float(px[i, 1]))
                        offen = True
                    else:
                        pfad.lineTo(float(px[i, 0]), float(px[i, 1]))
                else:
                    offen = False
        return arbeit, spiegel

    def symmetrie_linien(self, w, stift: QPen, gewaehlt: bool):
        """Kontur eines gespiegelten Werkzeugs: Arbeitsseite wie sonst, Spiegelseite violett gestrichelt,
        dazu die Achse strichpunktiert. Liefert (Linie der Spiegelseite, Linie der Arbeitsseite, weitere Items)."""
        szene = self.vorschau.szene
        sym = w.symmetrie
        arbeit, pfad = self._halbpfad(w.kontur, sym)
        # nur die Spiegelseite violett gestrichelt auf weißer Unterlage (die hebt die Striche über dunklen Werkzeugen
        # ab, auf Papier fällt sie nicht auf), die Arbeitsseite bleibt orange ohne Saum
        weiss = QPen(QColor("white"), stift.widthF() + 2.0)
        weiss.setCosmetic(stift.isCosmetic())
        weiss.setJoinStyle(Qt.RoundJoin)
        unterlage = QGraphicsPathItem(pfad)
        unterlage.setPen(weiss)
        unterlage.setZValue(1.9)
        szene.addItem(unterlage)
        spiegel = QPen(stift)
        spiegel.setColor(FARBE_SPIEGEL)
        spiegel.setStyle(Qt.CustomDashLine)
        spiegel.setDashPattern([3, 2.5])
        ganz = _SpiegelPfad(pfad, unterlage)
        ganz.setPen(spiegel)
        ganz.setZValue(2)
        szene.addItem(ganz)
        arbeit_item = QGraphicsPathItem(arbeit)
        arbeit_item.setPen(stift)
        arbeit_item.setZValue(2.1)
        szene.addItem(arbeit_item)
        achse = szene.addLine(QLineF(QPointF(*sym.a0), QPointF(*sym.a1)), self._achsenstift(gewaehlt, aktiv=True))
        achse.setZValue(3)
        return ganz, arbeit_item, achse

    @staticmethod
    def _achsenstift(gewaehlt: bool, aktiv: bool) -> QPen:
        farbe = QColor(FARBE_ACHSE)
        if not gewaehlt:
            farbe.setAlpha(150)
        stift = QPen(farbe, 2.0 if gewaehlt else 1.5)
        stift.setCosmetic(True)
        stift.setDashPattern([8, 3, 2, 3] if aktiv else [5, 4])
        return stift

    def symmetrie_zeichnen(self) -> None:
        """Im Modus: Vorschlag gestrichelt, Griffe der wirksamen Achse, halb gezogene Achse."""
        self._sym_achse_item = None
        self._sym_griffe = []
        self._sym_gummi = None
        if not self._sym_modus() or self.ergebnis is None:
            self._symmetrie_knoepfe()
            return
        szene = self.vorschau.szene
        w = self._sym_gewaehlt()
        sym = self.symmetrie_von(self.auswahl) if w is not None else None
        if sym is None:
            self._symmetrie_vorschlagen()            # anderes Werkzeug gewählt oder neu gerechnet (Vorschlag verworfen)
        if sym is not None:
            achse = szene.addLine(QLineF(QPointF(*sym.a0), QPointF(*sym.a1)), self._achsenstift(True, aktiv=True))
            achse.setZValue(5)
            self._sym_achse_item = achse
            for p in (sym.a0, sym.a1):
                griff = Ziehpunkt()
                griff.setPos(*p)
                szene.addItem(griff)
                self._sym_griffe.append(griff)
        elif w is not None:
            v = self.symmetrie_vorschlag()
            if v is not None and v.deckung >= sy.DECKUNG_VORSCHLAG:
                linie = szene.addLine(QLineF(QPointF(*v.a0), QPointF(*v.a1)), self._achsenstift(True, aktiv=False))
                linie.setZValue(5)
                self._sym_achse_item = linie
        if self._sym_klick1 is not None:
            stift = self._achsenstift(True, aktiv=True)
            self._sym_gummi = szene.addLine(QLineF(QPointF(*self._sym_klick1), QPointF(*self._sym_klick1)), stift)
            self._sym_gummi.setZValue(5)
            griff = Ziehpunkt()
            griff.setPos(*self._sym_klick1)
            szene.addItem(griff)
        self._symmetrie_melden()                         # auch nach Rückgängig, Wiederholen, anderer Auswahl
