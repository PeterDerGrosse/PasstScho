# SPDX-License-Identifier: GPL-3.0-or-later
"""Einsatz als PDF im Maßstab 1:1 mit Prüflinealen (Suite S34).

Das PDF zeigt die Draufsicht aus dem DXF- und SVG-Export (`einsatz_export.export_inhalt`): die Schnittkontur der
Taschen samt Griffmulden kräftig schwarz, dazu Werkzeugumriss, Formen, Zonen, Beschriftung und den Außenumriss des
Bins dünn. Ausgedruckt legt man das echte Werkzeug auf und sieht vor dem 3D-Druck, ob es passt.

Aufteilung auf A4: Ist der Einsatz größer als die Zeichenfläche einer Seite, kommt er auf mehrere Seiten, die sich
um `UEBERLAPPUNG_MM` überlappen. In der Mitte jedes Überlappungsstreifens liegt eine gestrichelte Schnittlinie mit
Passkreuzen; die Kreuze stehen auf beiden Nachbarseiten, so lassen sich die Seiten deckungsgleich aufeinanderkleben.
Die Seiten heißen wie Felder auf einem Plan: Reihen mit Buchstaben von oben (A, B …), Spalten mit Zahlen von links
(A1, A2 …). Hochkant oder quer entscheidet die kleinere Seitenzahl, bei Gleichstand hochkant. Der Inhalt liegt
mittig auf der Fläche aller Seiten.

Jede Seite trägt am linken und unteren Rand je ein Prüflineal von 100 mm (senkrecht und waagerecht) mit
Millimeterstrichen, außerhalb der Zeichenfläche. Damit lässt sich jede Seite für sich nachmessen. Alle Texte sind
Umrisse der mitgelieferten Schrift (`schrift.py`), keine Systemschrift. Fehlt ihr ein Zeichen (Chinesisch, Block 123),
kommt die Zeile als Umriss aus der Schrift der Oberfläche (Inter bzw. Segoe UI mit der Ausweichschrift Microsoft
YaHei); auch dann wird keine Schrift ins PDF eingebettet.

`plan` rechnet ohne Qt (Seiten, Lineale, Passkreuze in mm); `pdf_schreiben` braucht eine QGuiApplication.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import einsatz_export as ex
from .export import LAYER_LINIE
from . import einsatzmodell as em
from . import programm, schrift
from .geometrie import kontur_abtasten
from .schrift import Kontur
from .sprache import tx

A4_MM = (210.0, 297.0)
RAND_MM = 8.0                    # unbedruckbarer Rand ringsum
LINEAL_BAND_MM = 14.0            # links und unten: Platz für die Prüflineale
KOPF_MM = 10.0                   # oben: Kopfzeile
UEBERLAPPUNG_MM = 10.0           # Nachbarseiten zeigen so viel gemeinsam
INHALT_RAND_MM = 3.0             # um den Einsatz frei
LINEAL_MM = 100.0
PASSKREUZ_MM = 3.0               # halbe Armlänge eines Passkreuzes
PASSKREUZ_EINZUG_MM = 6.0        # Passkreuze so weit vom Rand der Zeichenfläche
SCHRIFT_MM = 2.0                 # Großbuchstabenhöhe der Texte


def prueftext() -> tuple[str, str, str]:
    """Hinweis neben den Linealen, drei Zeilen, in der Sprache der Oberfläche."""
    return (tx("pdf.pruef_zeile1"), tx("pdf.pruef_zeile2"), tx("pdf.pruef_zeile3", laenge=f"{LINEAL_MM:g}"))


# Layer aus dem DXF/SVG-Export in Zeichenreihenfolge: Name, Strichstärke in mm. „Tasche“ fehlt, die Schnittkontur
# „Tasche_Mulden“ enthält sie (mit den Griffmulden).
LAYER = ((ex.LAYER_BIN, 0.2), (ex.LAYER_BIN_RASTER, 0.1), (ex.LAYER_WERKZEUG, 0.15), (ex.LAYER_ZONEN, 0.15),
         (ex.LAYER_FORMEN, 0.25), (ex.LAYER_MULDEN, 0.15), (ex.LAYER_BESCHRIFTUNG, 0.1),
         (LAYER_LINIE, 0.15), (ex.LAYER_TASCHE_MULDEN, 0.35))   # „Linie“: Band der Werkzeuglinie (Block 144)
FARBE_TASCHE = "#000000"         # Schnittkontur schwarz, auch wenn der Export Rot nimmt


@dataclass(frozen=True)
class Seite:
    """Eine A4-Seite: Name, Lage im Plan und der Ausschnitt des Einsatzes (mm, Koordinaten des Bins, y nach oben)."""

    name: str                    # „A1“
    reihe: int                   # 0 oben
    spalte: int                  # 0 links
    fenster: tuple[float, float, float, float]       # x0, y0, x1, y1


@dataclass
class Strich:
    """Gerader Strich in Seiten-mm (Ursprung oben links, y nach unten)."""

    a: tuple[float, float]
    b: tuple[float, float]


@dataclass
class Plan:
    """Aufteilung auf Seiten mit allem, was gezeichnet wird. Seiten-mm: Ursprung oben links, y nach unten."""

    titel: str
    hochkant: bool
    seite_mm: tuple[float, float]                     # Breite, Höhe des Blatts
    flaeche: tuple[float, float, float, float]        # Zeichenfläche x, y, Breite, Höhe
    rahmen: tuple[float, float, float, float]         # Inhalt in Koordinaten des Bins
    spalten: int
    reihen: int
    seiten: list[Seite]
    layer: list[tuple[str, str, float, list[np.ndarray]]]  # Name, Farbe, Strichstärke, geschlossene Züge (Bin-mm)
    schnitte_x: list[float] = field(default_factory=list)  # senkrechte Schnittlinien (Bin-mm)
    schnitte_y: list[float] = field(default_factory=list)  # waagerechte Schnittlinien

    def nach_seite(self, s: Seite, punkte) -> np.ndarray:
        """Punkte aus Koordinaten des Bins auf die Seite `s` (Seiten-mm, y nach unten, nicht gespiegelt)."""
        p = np.atleast_2d(np.asarray(punkte, dtype=float))
        fx, fy, _fb, fh = self.flaeche
        return np.column_stack([fx + (p[:, 0] - s.fenster[0]), fy + fh - (p[:, 1] - s.fenster[1])])

    def lineale(self) -> list[Strich]:
        """Grundlinien der beiden Prüflineale auf jeder Seite: zuerst waagerecht, dann senkrecht, je 100 mm."""
        fx, fy, _fb, fh = self.flaeche
        unten = fy + fh
        waagerecht = Strich((fx, unten + 3.0), (fx + LINEAL_MM, unten + 3.0))
        senkrecht = Strich((fx - 3.0, unten), (fx - 3.0, unten - LINEAL_MM))
        return [waagerecht, senkrecht]

    def lineal_striche(self) -> list[Strich]:
        """Millimeterstriche beider Lineale: jeder Millimeter kurz, alle 5 mm mittel, alle 10 mm lang."""
        waagerecht, senkrecht = self.lineale()
        striche = []
        for mm in range(int(LINEAL_MM) + 1):
            laenge = 3.5 if mm % 10 == 0 else 2.5 if mm % 5 == 0 else 1.5
            x, y = waagerecht.a[0] + mm, waagerecht.a[1]
            striche.append(Strich((x, y), (x, y + laenge)))            # nach unten, weg von der Zeichnung
            x, y = senkrecht.a[0], senkrecht.a[1] - mm
            striche.append(Strich((x, y), (x - laenge, y)))            # nach links
        return striche

    def passkreuze(self, s: Seite) -> list[tuple[float, float]]:
        """Passkreuze auf der Seite `s` in Koordinaten des Bins: auf jeder Schnittlinie, die durch das Fenster der
        Seite läuft, je zwei nahe den Enden des Fensters. Die Nachbarseite zeigt dieselben Kreuze."""
        x0, y0, x1, y1 = s.fenster
        kreuze = [(x, y) for x in self.schnitte_x for y in self.schnitte_y      # wo vier Seiten zusammenkommen
                  if x0 < x < x1 and y0 < y < y1]
        kandidaten = [(x, y) for x in self.schnitte_x if x0 < x < x1
                      for y in (y0 + PASSKREUZ_EINZUG_MM, y1 - PASSKREUZ_EINZUG_MM)]
        kandidaten += [(x, y) for y in self.schnitte_y if y0 < y < y1
                       for x in (x0 + PASSKREUZ_EINZUG_MM, x1 - PASSKREUZ_EINZUG_MM)]
        for k in kandidaten:                          # nicht doppelt neben einem Kreuz an einer Ecke
            if all(math.dist(k, q) > 4 * PASSKREUZ_MM for q in kreuze):
                kreuze.append(k)
        return kreuze

    def nachbarn(self, s: Seite) -> list[str]:
        """„rechts A2“, „unten B1“ … für die Kopfzeile."""
        namen = {(t.reihe, t.spalte): t.name for t in self.seiten}
        ergebnis = []
        for text, dr, ds in ((lambda n: tx("pdf.nachbar.links", seite=n), 0, -1),
                             (lambda n: tx("pdf.nachbar.rechts", seite=n), 0, 1),
                             (lambda n: tx("pdf.nachbar.oben", seite=n), -1, 0),
                             (lambda n: tx("pdf.nachbar.unten", seite=n), 1, 0)):
            name = namen.get((s.reihe + dr, s.spalte + ds))
            if name:
                ergebnis.append(text(name))
        return ergebnis


def _flaeche(seite_mm: tuple[float, float]) -> tuple[float, float, float, float]:
    b, h = seite_mm
    x = RAND_MM + LINEAL_BAND_MM
    y = RAND_MM + KOPF_MM
    return x, y, b - x - RAND_MM, h - y - RAND_MM - LINEAL_BAND_MM


def _anzahl(laenge: float, fenster: float) -> int:
    if laenge <= fenster + 1e-9:
        return 1
    return 1 + math.ceil((laenge - fenster) / (fenster - UEBERLAPPUNG_MM) - 1e-9)


def aufteilen(rahmen: tuple[float, float, float, float], seite_mm: tuple[float, float]) -> tuple[int, int]:
    """Spalten und Reihen für einen Inhalt mit diesem Rahmen auf Blättern dieser Größe."""
    _x, _y, fb, fh = _flaeche(seite_mm)
    return _anzahl(rahmen[2] - rahmen[0], fb), _anzahl(rahmen[3] - rahmen[1], fh)


def _reihenname(index: int) -> str:
    """0 → A, 25 → Z, 26 → AA."""
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(ord("A") + rest) + name
    return name


def plan_aus_inhalt(inhalt, rahmen_bin: tuple[float, float, float, float], titel: str | None = None) -> Plan:
    """Plan aus den Layern eines Exports (`einsatz_export.export_inhalt`) und dem Außenrahmen des Bins. Ohne Titel:
    „Einsatz“ in der Sprache der Oberfläche."""
    if titel is None:
        titel = tx("pdf.titel")
    layer = []
    xs, ys = [rahmen_bin[0], rahmen_bin[2]], [rahmen_bin[1], rahmen_bin[3]]
    vorhanden = {l.name: l for l in inhalt.weitere}
    for name, staerke in LAYER:
        l = vorhanden.get(name)
        if l is None or not l.konturen:
            continue
        zuege = [kontur_abtasten(k, 0.2) for k in l.konturen]
        zuege = [z for z in zuege if len(z) >= 2]
        for z in zuege:
            xs += [float(z[:, 0].min()), float(z[:, 0].max())]
            ys += [float(z[:, 1].min()), float(z[:, 1].max())]
        farbe = FARBE_TASCHE if name == ex.LAYER_TASCHE_MULDEN else l.farbe_svg
        layer.append((name, farbe, staerke, zuege))
    r = INHALT_RAND_MM
    rahmen = (min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r)
    wahl = []
    for hochkant in (True, False):
        seite_mm = A4_MM if hochkant else A4_MM[::-1]
        spalten, reihen = aufteilen(rahmen, seite_mm)
        wahl.append((spalten * reihen, not hochkant, hochkant, seite_mm, spalten, reihen))
    _n, _quer, hochkant, seite_mm, spalten, reihen = min(wahl)
    _fx, _fy, fb, fh = _flaeche(seite_mm)
    schritt_x, schritt_y = fb - UEBERLAPPUNG_MM, fh - UEBERLAPPUNG_MM
    # Die Seiten decken mehr ab als den Inhalt; der Rest verteilt sich gleich auf beide Seiten, der Inhalt liegt mittig
    links = rahmen[0] - ((spalten - 1) * schritt_x + fb - (rahmen[2] - rahmen[0])) / 2
    unten = rahmen[1] - ((reihen - 1) * schritt_y + fh - (rahmen[3] - rahmen[1])) / 2
    seiten = []
    for reihe in range(reihen):                       # Reihe 0 oben
        y0 = unten + (reihen - 1 - reihe) * schritt_y
        for spalte in range(spalten):
            x0 = links + spalte * schritt_x
            seiten.append(Seite(f"{_reihenname(reihe)}{spalte + 1}", reihe, spalte, (x0, y0, x0 + fb, y0 + fh)))
    schnitte_x = [links + i * schritt_x + UEBERLAPPUNG_MM / 2 for i in range(1, spalten)]
    schnitte_y = [unten + k * schritt_y + UEBERLAPPUNG_MM / 2 for k in range(1, reihen)]
    return Plan(titel, hochkant, seite_mm, _flaeche(seite_mm), rahmen, spalten, reihen, seiten, layer, schnitte_x,
                schnitte_y)


def plan(einsatz: em.Einsatz, bibliothek) -> Plan:
    """Plan eines Einsatzes; Werkzeuge, die in der Bibliothek fehlen, fallen weg wie im DXF."""
    liste, _ = em.taschen(einsatz, bibliothek)
    schale = em.schale(einsatz, liste)
    titel = f"{einsatz.name} {schale.breite} × {schale.tiefe} × {schale.hoehe}"
    return plan_aus_inhalt(ex.export_inhalt(einsatz, bibliothek), schale.koerper_rahmen, titel)


def _verschoben(k: Kontur, dx: float, dy: float) -> Kontur:
    return Kontur(tuple((s[0], *((p[0] + dx, p[1] + dy) for p in s[1:])) for s in k.segmente), k.loch)


def _zeilen_setzen(zeilen: tuple[str, ...], hoehe: float, ausrichtung: str) -> list[tuple[Kontur, ...]]:
    """Zeilen untereinander setzen. x = 0 ist bei „links“ der linke Rand, bei „mitte“ die Mitte, bei „rechts“ der
    rechte Rand; die erste Grundlinie liegt bei y = 0. Liefert je Zeichen die Gruppe seiner Umrisse."""
    abstand = schrift.zeilenabstand_mm(hoehe)
    teile = []
    for i, zeile in enumerate(zeilen):
        satz = schrift.setzen(zeile, hoehe)
        dx = {"links": satz.breite_mm / 2, "mitte": 0.0, "rechts": -satz.breite_mm / 2}[ausrichtung]
        dy = -i * abstand + hoehe / 2        # `setzen` legt die Grundlinie einer Zeile auf −hoehe/2
        for z in satz.zeichen:
            teile.append(tuple(_verschoben(k, dx, dy) for k in z.konturen))
    return teile


def _setzbar(zeilen: tuple[str, ...]) -> bool:
    """Hat die mitgelieferte Schrift alle Zeichen? Sonst würde `schrift.setzen` Fragezeichen setzen."""
    try:
        cmap = schrift._schrift("").ttf.getBestCmap()
    except Exception:                                    # noqa: BLE001 – ohne Schrift wie bisher
        return True
    return all(ord(z) in cmap for zeile in zeilen for z in zeile if not z.isspace())


def _pfad_systemschrift(zeilen: tuple[str, ...], hoehe: float, ausrichtung: str, x: float, y: float):
    """Zeilen als Umrisse aus der Schrift der Oberfläche (für Zeichen, die der mitgelieferten Schrift fehlen; für
    Chinesisch greift die Ausweichschrift aus `sprache.schrift_ausweiche_setzen`). Großbuchstabenhöhe `hoehe`, erste
    Grundlinie bei y, Ausrichtung wie `_zeilen_setzen`."""
    from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath, QTransform
    font = QFont()
    font.setFamilies(["Inter", "Segoe UI"])
    font.setPixelSize(100)
    masse = QFontMetricsF(font)
    pfad = QPainterPath()
    for i, zeile in enumerate(zeilen):
        breite = masse.horizontalAdvance(zeile)
        dx = {"links": 0.0, "mitte": -breite / 2, "rechts": -breite}[ausrichtung]
        pfad.addText(dx, i * masse.lineSpacing(), font, zeile)
    faktor = hoehe / (masse.capHeight() or 70.0)
    return QTransform().translate(x, y).scale(faktor, faktor).map(pfad)


def _pfad_aus_teilen(teile, mitte_x: float, mitte_y: float):
    """Alle Umrisse als QPainterPath (gerade-ungerade gefüllt, Löcher bleiben frei); y ist wie im PDF nach unten."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QPainterPath
    pfad = QPainterPath()
    pfad.setFillRule(Qt.OddEvenFill)

    def p(xy) -> QPointF:
        return QPointF(mitte_x + xy[0], mitte_y - xy[1])
    for gruppe in teile:
        for k in gruppe:
            if not k.segmente:
                continue
            pfad.moveTo(p(k.segmente[0][1]))
            for s in k.segmente:
                if s[0] == "linie":
                    pfad.lineTo(p(s[2]))
                else:
                    pfad.quadTo(p(s[2]), p(s[3]))
            pfad.closeSubpath()
    return pfad


def pdf_schreiben(p: Plan, pfad: str | Path) -> int:
    """PDF schreiben; liefert die Zahl der Seiten."""
    from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPageLayout, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen


    pfad = Path(pfad)
    schreiber = QPdfWriter(str(pfad))
    schreiber.setTitle(p.titel)
    schreiber.setCreator(programm.NAME)
    schreiber.setResolution(600)
    schreiber.setPageLayout(QPageLayout(QPageSize(QPageSize.A4),
                                        QPageLayout.Portrait if p.hochkant else QPageLayout.Landscape,
                                        QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter))
    maler = QPainter()
    if not maler.begin(schreiber):
        raise OSError(tx("pdf.nicht_anlegbar", datei=pfad.name))

    def text(inhalt: str | tuple[str, ...], x: float, y: float, hoehe: float = SCHRIFT_MM,
             ausrichtung: str = "links") -> None:
        """Text als Umrisse (eine Zeile oder ein Tupel von Zeilen), erste Grundlinie bei y (Seiten-mm)."""
        zeilen = (inhalt,) if isinstance(inhalt, str) else tuple(inhalt)
        maler.setPen(Qt.NoPen)
        maler.setBrush(QColor(0, 0, 0))
        if _setzbar(zeilen):
            maler.drawPath(_pfad_aus_teilen(_zeilen_setzen(zeilen, hoehe, ausrichtung), x, y))
        else:
            maler.drawPath(_pfad_systemschrift(zeilen, hoehe, ausrichtung, x, y))

    def strich(s: Strich, breite: float = 0.15) -> None:
        maler.setPen(QPen(QColor(0, 0, 0), breite))
        maler.drawLine(QPointF(*s.a), QPointF(*s.b))

    try:
        punkte_je_mm = schreiber.resolution() / 25.4
        maler.scale(punkte_je_mm, punkte_je_mm)
        maler.setRenderHint(QPainter.Antialiasing, True)
        fx, fy, fb, fh = p.flaeche
        pruef = prueftext()
        for nummer, s in enumerate(p.seiten):
            if nummer:
                schreiber.newPage()
            # Zeichnung, auf die Zeichenfläche beschnitten
            maler.save()
            maler.setClipRect(QRectF(fx, fy, fb, fh))
            maler.setBrush(Qt.NoBrush)
            for _name, farbe, staerke, zuege in p.layer:
                stift = QPen(QColor(farbe), staerke)
                stift.setJoinStyle(Qt.RoundJoin)
                maler.setPen(stift)
                for z in zuege:
                    q = p.nach_seite(s, z)
                    weg = QPainterPath(QPointF(*q[0]))
                    for x, y in q[1:]:
                        weg.lineTo(x, y)
                    weg.closeSubpath()
                    maler.drawPath(weg)
            # Schnittlinien (gestrichelt) und Passkreuze
            schnitt = QPen(QColor(120, 120, 120), 0.1)
            schnitt.setDashPattern([8, 8])
            maler.setPen(schnitt)
            x0, y0, x1, y1 = s.fenster
            for x in p.schnitte_x:
                if x0 < x < x1:
                    a, b = p.nach_seite(s, [(x, y0), (x, y1)])
                    maler.drawLine(QPointF(*a), QPointF(*b))
            for y in p.schnitte_y:
                if y0 < y < y1:
                    a, b = p.nach_seite(s, [(x0, y), (x1, y)])
                    maler.drawLine(QPointF(*a), QPointF(*b))
            maler.setPen(QPen(QColor(0, 0, 0), 0.15))
            for kreuz in p.passkreuze(s):
                (cx, cy), = p.nach_seite(s, [kreuz])
                maler.drawLine(QPointF(cx - PASSKREUZ_MM, cy), QPointF(cx + PASSKREUZ_MM, cy))
                maler.drawLine(QPointF(cx, cy - PASSKREUZ_MM), QPointF(cx, cy + PASSKREUZ_MM))
                maler.drawEllipse(QPointF(cx, cy), PASSKREUZ_MM * 0.6, PASSKREUZ_MM * 0.6)
            maler.restore()
            # Prüflineale mit Zahlen in Zentimetern
            for linie in p.lineale():
                strich(linie, 0.2)
            for kurz in p.lineal_striche():
                strich(kurz, 0.1)
            waagerecht, senkrecht = p.lineale()
            for cm in range(int(LINEAL_MM // 10) + 1):
                text(str(cm), waagerecht.a[0] + 10 * cm, waagerecht.a[1] + 3.5 + 1.0 + SCHRIFT_MM * 0.9,
                     SCHRIFT_MM * 0.8, "mitte")
                text(str(cm), senkrecht.a[0] - 4.5, senkrecht.a[1] - 10 * cm + SCHRIFT_MM * 0.4,
                     SCHRIFT_MM * 0.8, "rechts")
            text(pruef, waagerecht.b[0] + 4.0, waagerecht.a[1] + 1.0, SCHRIFT_MM * 0.8)
            # Kopfzeile
            kopf = tx("pdf.kopf", titel=p.titel, seite=s.name, nummer=nummer + 1, anzahl=len(p.seiten))
            if p.seiten[1:]:
                kopf += " · " + tx("befunde.trenner").join(p.nachbarn(s))
            text(kopf, fx, RAND_MM + 4.0)
    finally:
        maler.end()
    return len(p.seiten)
