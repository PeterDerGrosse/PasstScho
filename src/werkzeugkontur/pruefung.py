# SPDX-License-Identifier: GPL-3.0-or-later
"""Prüfmittel: Overlays, Basislinie und Bericht für die Beispielbilder (Block 21).

Aufruf: python -m werkzeugkontur.pruefung [--merken] [--nur Name] [--stufe grob|fein] [--darstellung polygon|geometrie]
        [--hinweise] [--ziel pruefung]
Bewertet wird visuell über die PNGs im Zielordner; die Basislinie (`<Name>.konturen.json`) zeigt, was sich
gegenüber dem gemerkten Stand verändert hat. Neben die Beispielbilder wird nichts geschrieben.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

from . import PX_PRO_MM
from .entzerrung import Referenz
from .erkennung import DUNKEL_ANTEIL, PAPIER_GRAU, hinweise_rechnen
from .geometrie import Darstellung, Kontur, kontur_abtasten, mm_nach_px, selbstschnitte
from .pipeline import Einstellungen, Ergebnis, Stufe, Vorbereitet, analysieren, vorbereiten

PROJEKT = Path(__file__).resolve().parents[2]
BEISPIELE = PROJEKT / "Beispielbild"
BILDER = {
    "Messschieber.jpeg": Referenz.A4,
    "Schraubendreher.jpg": Referenz.QUADRAT,
    "Schere.jpg": Referenz.A4,
    "Miniratsche_oben.jpg": Referenz.A4,
    "MiniratscheSeite.jpg": Referenz.A4,
    # Systemkamera, Blatt nicht ganz im Bild: Maßstab aus dem Quadrat
    "Abisolierzange.JPG": Referenz.QUADRAT,
    "InnensechkantschluesselKurz.JPG": Referenz.QUADRAT,
    "InnensechskantschluesselLang.JPG": Referenz.QUADRAT,
    "InnensechskantschluesselZoll.JPG": Referenz.QUADRAT,
    "KnipexSeitenschneider.JPG": Referenz.QUADRAT,
    "Torxschluessel.JPG": Referenz.QUADRAT,
}

# Farben (BGR)
ORANGE = (0, 140, 255)
GRUEN = (0, 200, 0)
BLAU = (255, 120, 0)
CYAN = (255, 255, 0)
MAGENTA = (255, 0, 255)
ROT = (0, 0, 255)
# Farbe je Herkunft eines Segments (Geometrie-Modus); Polygon und Geraden orange
FARBE_ART = {"bogen": MAGENTA, "rest": ROT}
MASKE_ANTEIL = 0.3          # Deckkraft der Maske im Overlay
HAUSDORFF_PX_PRO_MM = 10    # Raster für den Hausdorff-Abstand


def durchlauf(pfad: Path | str, referenz: Referenz, stufe: str = "fein",
              darstellung: str = "geometrie", empfindlichkeit: float | None = None,
              umriss_mm: float | None = None) -> tuple[Vorbereitet, Ergebnis, dict[str, float]]:
    """Vorbereiten und Analysieren mit Standardwerten; Laufzeiten in Sekunden.

    „analysieren“ ist die grobe Stufe ohne Kantennachzug und Vereinfachung, „feinabgleich“ die Zeit
    für GrabCut (bei Stufe grob 0), „nachzug“ die für den Kantennachzug, „vereinfachen“ die für
    Offset und Vereinfachung aller Konturen.

    Ohne `empfindlichkeit` läuft der Scan wie beim Öffnen in der Oberfläche und sein Vorschlag gilt
    („scan“ in den Zeiten); mit Wert gilt dieser feste Wert und es gibt keinen Scan.
    """
    t0 = time.perf_counter()
    v = vorbereiten(pfad, referenz=referenz, auto_empfindlichkeit=empfindlichkeit is None)
    t1 = time.perf_counter()
    wert = empfindlichkeit if empfindlichkeit is not None else (
        v.empfindlichkeit_vorschlag if v.empfindlichkeit_vorschlag is not None else 0.5)
    einst = Einstellungen(referenz=referenz, darstellung=Darstellung(darstellung), empfindlichkeit=wert)
    if umriss_mm is not None:
        einst.umriss_schliessen_mm = umriss_mm      # "Umriss vereinfachen" (F57), sonst der Standard
    e = analysieren(v, einst, stufe=Stufe(stufe))
    t2 = time.perf_counter()
    return v, e, {"vorbereiten": t1 - t0 - v.scan_laufzeit, "scan": v.scan_laufzeit,
                  "analysieren": t2 - t1 - e.laufzeit_fein - e.laufzeit_nachzug - e.laufzeit_vereinfachen,
                  "feinabgleich": e.laufzeit_fein, "nachzug": e.laufzeit_nachzug,
                  "vereinfachen": e.laufzeit_vereinfachen}


def konturen_speichern(ergebnis: Ergebnis, pfad: Path | str) -> None:
    """Basislinie: je Werkzeug Rohkontur, Maße und Segmentzahl als JSON."""
    daten = [{
        "roh_mm": np.round(w.roh_mm, 2).tolist(),
        "laenge_mm": round(float(w.abmessungen.laenge_mm), 2),
        "breite_mm": round(float(w.abmessungen.breite_mm), 2),
        "segmente": len(w.kontur.segmente),
    } for w in ergebnis.werkzeuge]
    Path(pfad).write_text(json.dumps(daten), encoding="utf-8")


def konturen_laden(pfad: Path | str) -> list[dict] | None:
    """Gemerkte Basislinie oder None, wenn es keine gibt."""
    pfad = Path(pfad)
    if not pfad.exists():
        return None
    return json.loads(pfad.read_text(encoding="utf-8"))


def _ascii(text: str) -> str:
    """putText kennt nur ASCII."""
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss"),
                 ("×", "x"), ("Δ", "d"), ("−", "-")):
        text = text.replace(a, b)
    return text.encode("ascii", "replace").decode("ascii")


def _text(bild: np.ndarray, text: str, ort: tuple[int, int], groesse: float, farbe: tuple[int, int, int]) -> None:
    """Text mit dunklem Rand, damit er auf Papier und Werkzeug lesbar bleibt."""
    text = _ascii(text)
    dicke = max(1, int(round(groesse * 2)))
    cv2.putText(bild, text, ort, cv2.FONT_HERSHEY_SIMPLEX, groesse, (0, 0, 0), dicke + 3, cv2.LINE_AA)
    cv2.putText(bild, text, ort, cv2.FONT_HERSHEY_SIMPLEX, groesse, farbe, dicke, cv2.LINE_AA)


def _linie(bild: np.ndarray, punkte_mm: np.ndarray, hoehe_px: int, farbe: tuple[int, int, int], dicke: int) -> None:
    if len(punkte_mm) < 2:
        return
    px = np.round(mm_nach_px(punkte_mm, hoehe_px)).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(bild, [px], True, farbe, dicke, cv2.LINE_AA)


def _kontur_zeichnen(bild: np.ndarray, kontur: Kontur, hoehe_px: int, dicke: int) -> None:
    """Fertige Kontur: Geraden orange, Bögen magenta, Polygonreste rot, Ecken als Punkte."""
    for s in kontur.segmente:
        punkte = np.vstack([kontur_abtasten(Kontur([s])), [s.ende]])
        px = np.round(mm_nach_px(punkte, hoehe_px)).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(bild, [px], False, FARBE_ART.get(s.art, ORANGE), dicke, cv2.LINE_AA)
    for x, y in np.round(mm_nach_px(kontur.punkte, hoehe_px)).astype(int):
        cv2.circle(bild, (int(x), int(y)), dicke + 2, (255, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(bild, (int(x), int(y)), dicke + 2, (0, 0, 0), 1, cv2.LINE_AA)


def _linie_px(bild: np.ndarray, punkte_px: np.ndarray, farbe: tuple[int, int, int]) -> None:
    """Geschlossene Linie, 1 px, auf 1/16 Pixel genau (für die Kontur vor und nach dem Kantennachzug)."""
    p = np.round(np.asarray(punkte_px, dtype=float).reshape(-1, 2) * 16).astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(bild, [p], True, farbe, 1, cv2.LINE_AA, 4)


def _zeichnen(ergebnis: Ergebnis, alt: list[dict] | None, mit_warnungen: bool = True,
              nachzug: bool = False) -> np.ndarray:
    """Entzerrtes Bild in voller Auflösung mit Maske, alter und neuer Kontur, Beschriftung und Quadrat.

    nachzug: statt der fertigen Kontur die Kontur der Maske (grün) und die nachgezogene (orange),
    beide 1 px breit; für die Ausschnitte, in denen Zehntelmillimeter zu sehen sind.
    """
    basis = ergebnis.vorbereitet.entzerrt.bild
    hoehe = basis.shape[0]
    farbe = np.zeros_like(basis)
    farbe[:] = ORANGE
    gemischt = cv2.addWeighted(basis, 1 - MASKE_ANTEIL, farbe, MASKE_ANTEIL, 0)
    bild = np.where(ergebnis.maske[..., None] > 0, gemischt, basis).astype(np.uint8)
    for eintrag in alt or []:
        _linie(bild, np.array(eintrag["roh_mm"], dtype=float), hoehe, BLAU, 1)
    quadrat = ergebnis.vorbereitet.quadrat
    if quadrat is not None:
        cv2.polylines(bild, [np.round(quadrat.ecken).astype(np.int32).reshape(-1, 1, 2)], True, CYAN, 3, cv2.LINE_AA)
        for ecke in quadrat.ecken:
            cv2.circle(bild, (int(round(ecke[0])), int(round(ecke[1]))), 8, CYAN, -1, cv2.LINE_AA)
    for nr, w in enumerate(ergebnis.werkzeuge, start=1):
        if nachzug and w.aussen_fein_px is not None:
            _linie_px(bild, w.werkzeug.aussen, GRUEN)
            _linie_px(bild, w.aussen_fein_px, ORANGE)
        else:
            _kontur_zeichnen(bild, w.kontur, hoehe, 2)
        x, y, _, _ = cv2.boundingRect(w.werkzeug.aussen.astype(np.int32).reshape(-1, 1, 2))
        a = w.abmessungen
        _text(bild, f"{nr}: {a.laenge_mm:.1f} x {a.breite_mm:.1f} mm", (x + 10, max(40, y + 40)), 1.3, ORANGE)
    if mit_warnungen:
        for i, warnung in enumerate(reversed(ergebnis.warnungen)):
            _text(bild, warnung, (20, hoehe - 20 - i * 40), 0.9, (255, 255, 255))
    return bild


def uebersichtsbild(ergebnis: Ergebnis, alt: list[dict] | None, massstab: float = 0.5) -> np.ndarray:
    """Ganzes Blatt mit allen Overlays, auf `massstab` verkleinert."""
    bild = _zeichnen(ergebnis, alt)
    return cv2.resize(bild, None, fx=massstab, fy=massstab, interpolation=cv2.INTER_AREA)


def detailbilder(ergebnis: Ergebnis, alt: list[dict] | None, rand_mm: float = 5.0) -> list[tuple[str, np.ndarray]]:
    """Je Werkzeug ein Ausschnitt 1:1 (Bounding Box plus Rand): Kontur der Maske grün, nach dem
    Kantennachzug orange, gemerkte Kontur blau."""
    bild = _zeichnen(ergebnis, alt, mit_warnungen=False, nachzug=True)
    hoehe, breite = bild.shape[:2]
    rand = int(round(rand_mm * PX_PRO_MM))
    ausgabe = []
    for nr, w in enumerate(ergebnis.werkzeuge, start=1):
        x, y, b, h = cv2.boundingRect(w.werkzeug.aussen.astype(np.int32).reshape(-1, 1, 2))
        x0, y0 = max(0, x - rand), max(0, y - rand)
        x1, y1 = min(breite, x + b + rand), min(hoehe, y + h + rand)
        ausgabe.append((f"W{nr}", bild[y0:y1, x0:x1].copy()))
    return ausgabe


# Feste Skalen der Hinweiskarten, damit die Bilder untereinander vergleichbar bleiben (Wert -> weiß).
HINWEIS_SKALEN = {"chrom": 0.2, "textur": 10.0, "kantenstaerke": 32.0}


def hinweisbild(vorbereitet: Vorbereitet) -> np.ndarray:
    """2x2-Kachel der Hinweise: dunkel (Graubild, Treffer bei s = 0,5 rot), bunt (Chromatizität),
    Textur und Kantenstärke, jeweils mit fester Skala; halbe Auflösung."""
    h = vorbereitet.hinweise
    if h is None:
        h = hinweise_rechnen(vorbereitet.erkennungsbild, vorbereitet.hintergrund)
    hoehe, breite = h.grau.shape[:2]

    def skaliert(karte: np.ndarray, voll: float) -> np.ndarray:
        return np.clip(karte / voll * 255, 0, 255).astype(np.uint8)

    def kachel(inhalt: np.ndarray, titel: str) -> np.ndarray:
        k = cv2.cvtColor(inhalt, cv2.COLOR_GRAY2BGR) if inhalt.ndim == 2 else inhalt.copy()
        _text(k, titel, (30, 80), 2.0, (255, 255, 255))
        return k

    dunkel = cv2.cvtColor(h.grau, cv2.COLOR_GRAY2BGR)
    dunkel[h.grau < (DUNKEL_ANTEIL + 0.15 * 0.5) * PAPIER_GRAU] = (0, 0, 255)
    oben = np.hstack([kachel(dunkel, "dunkel (rot, s = 0,5)"),
                      kachel(skaliert(h.chrom, HINWEIS_SKALEN["chrom"]), f"bunt: chrom 0 bis {HINWEIS_SKALEN['chrom']:g}")])
    unten = np.hstack([kachel(skaliert(h.textur, HINWEIS_SKALEN["textur"]), f"textur 0 bis {HINWEIS_SKALEN['textur']:g}"),
                       kachel(skaliert(h.kantenstaerke, HINWEIS_SKALEN["kantenstaerke"]),
                              f"kantenstaerke 0 bis {HINWEIS_SKALEN['kantenstaerke']:g}")])
    return cv2.resize(np.vstack([oben, unten]), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)


def hausdorff(a_mm: np.ndarray, b_mm: np.ndarray) -> float:
    """Hausdorff-Abstand zweier geschlossener Konturen in mm (Raster 10 px/mm, beide Richtungen, Maximum)."""
    a = np.asarray(a_mm, dtype=float).reshape(-1, 2)
    b = np.asarray(b_mm, dtype=float).reshape(-1, 2)
    unten = np.minimum(a.min(axis=0), b.min(axis=0)) - 1.0
    oben = np.maximum(a.max(axis=0), b.max(axis=0)) + 1.0
    groesse = np.ceil((oben - unten) * HAUSDORFF_PX_PRO_MM).astype(int) + 1

    def raster(p: np.ndarray) -> np.ndarray:
        r = np.zeros((groesse[1], groesse[0]), np.uint8)
        q = np.round((p - unten) * HAUSDORFF_PX_PRO_MM).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(r, [q], True, 255, 1)
        return r

    ra, rb = raster(a), raster(b)
    # Abstand zu den Linienpixeln der einen Kontur, ausgewertet auf den Linienpixeln der anderen.
    ab = cv2.distanceTransform(cv2.bitwise_not(ra), cv2.DIST_L2, 5)[rb > 0].max()
    ba = cv2.distanceTransform(cv2.bitwise_not(rb), cv2.DIST_L2, 5)[ra > 0].max()
    return float(max(ab, ba) / HAUSDORFF_PX_PRO_MM)


def _partner(roh_mm: np.ndarray, alt: list[dict]) -> int | None:
    """Index des Basislinien-Werkzeugs, dessen Bounding Box sich am stärksten mit roh_mm überdeckt.

    Die Nummern folgen der Fläche; ändert sich die Erkennung, ändert sich die Reihenfolge.
    Deshalb wird über die Lage zugeordnet und nicht über die Nummer.
    """
    def box(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        p = np.asarray(p, dtype=float).reshape(-1, 2)
        return p.min(axis=0), p.max(axis=0)

    a0, a1 = box(roh_mm)
    beste, beste_anteil = None, 0.0
    for i, eintrag in enumerate(alt):
        b0, b1 = box(eintrag["roh_mm"])
        schnitt = np.prod(np.clip(np.minimum(a1, b1) - np.maximum(a0, b0), 0, None))
        vereinigt = np.prod(a1 - a0) + np.prod(b1 - b0) - schnitt
        anteil = schnitt / vereinigt if vereinigt > 0 else 0.0
        if anteil > beste_anteil:
            beste, beste_anteil = i, anteil
    return beste


def verschiebung_mm(w) -> tuple[float, float]:
    """Mittlere und größte Verschiebung durch den Kantennachzug in mm (Punkt für Punkt)."""
    if w.aussen_fein_px is None:
        return 0.0, 0.0
    d = np.linalg.norm(np.asarray(w.aussen_fein_px, dtype=float).reshape(-1, 2)
                       - np.asarray(w.werkzeug.aussen, dtype=float).reshape(-1, 2), axis=1) / PX_PRO_MM
    return float(d.mean()), float(d.max())


def bericht(name: str, ergebnis: Ergebnis, alt: list[dict] | None, zeiten: dict[str, float]) -> str:
    """Textbericht je Bild: Anzahl, Maße, Segmente, Kantennachzug, Abweichung zur Basislinie, Laufzeiten, Warnungen.

    Im Geometrie-Modus stehen hinter der Segmentzahl Geraden, Bögen und Polygonreste. Jedes Werkzeug
    wird mit dem Basislinien-Werkzeug verglichen, das am selben Ort liegt (`_partner`). Schneidet sich
    eine fertige Kontur selbst (Bögen abgetastet), steht das als Warnung darunter.
    """
    darstellung = ergebnis.einstellungen.darstellung.value
    zeilen = [f"{name}: {len(ergebnis.werkzeuge)} Werkzeuge (Stufe {ergebnis.stufe.value}, Darstellung {darstellung}, "
              f"Empfindlichkeit {ergebnis.einstellungen.empfindlichkeit:.2f})"]
    kurve = ergebnis.vorbereitet.empfindlichkeit_kurve
    if kurve:
        zeilen.append("  Scan: " + ", ".join(f"{s:.2f}: {n}/{f:.0f}" for s, n, f in kurve) + " (Anzahl/Fläche mm²)"
                      + f"; Vorschlag {ergebnis.vorbereitet.empfindlichkeit_vorschlag:.2f}")
    benutzt: set[int] = set()
    for nr, w in enumerate(ergebnis.werkzeuge, start=1):
        a = w.abmessungen
        mittel, groesste = verschiebung_mm(w)
        k = w.kontur
        aufteilung = ""
        if k.anzahl("gerade") + k.anzahl("bogen") + k.anzahl("rest"):
            aufteilung = f" ({k.anzahl('gerade')} Geraden, {k.anzahl('bogen')} Bögen, {k.anzahl('rest')} Reste)"
        zeile = (f"  W{nr}: {a.laenge_mm:.1f} x {a.breite_mm:.1f} mm, {len(k.segmente)} Segmente{aufteilung}, "
                 f"Nachzug {mittel:.2f}/{groesste:.2f} mm")
        if alt is not None:
            i = _partner(w.roh_mm, alt)
            if i is not None:
                benutzt.add(i)
                vorher = alt[i]
                abstand = hausdorff(np.array(vorher["roh_mm"]), w.roh_mm)
                zeile += (f"; alt W{i + 1} {vorher['laenge_mm']:.1f} x {vorher['breite_mm']:.1f}, "
                          f"{vorher.get('segmente', '?')} Segmente, "
                          f"d {a.laenge_mm - vorher['laenge_mm']:+.1f} x {a.breite_mm - vorher['breite_mm']:+.1f} mm, "
                          f"Hausdorff {abstand:.2f} mm")
            else:
                zeile += "; neu (nicht in der Basislinie)"
        zeilen.append(zeile)
    if alt is not None and len(benutzt) < len(alt):
        fehlen = ", ".join(f"W{i + 1}" for i in range(len(alt)) if i not in benutzt)
        zeilen.append(f"  ohne Gegenstück aus der Basislinie: {fehlen}")
    if alt is None:
        zeilen.append("  keine Basislinie (mit --merken anlegen)")
    for nr, w in enumerate(ergebnis.werkzeuge, start=1):
        schnitte = selbstschnitte(kontur_abtasten(w.kontur))
        if schnitte:
            zeilen.append(f"  Warnung: Kontur W{nr} schneidet sich selbst ({len(schnitte)} Stelle"
                          f"{'n' if len(schnitte) != 1 else ''})")
    zeilen.append("  Laufzeit: " + ", ".join(f"{k} {v:.2f} s" for k, v in zeiten.items()))
    zeilen.extend(f"  Warnung: {w}" for w in ergebnis.warnungen)
    return "\n".join(zeilen)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="werkzeugkontur.pruefung", description=__doc__.splitlines()[0])
    parser.add_argument("--merken", action="store_true", help="Konturen als Basislinie speichern")
    parser.add_argument("--nur", help="nur Bilder, deren Name diesen Text enthält")
    parser.add_argument("--stufe", choices=["grob", "fein"], default="fein")
    parser.add_argument("--darstellung", choices=["polygon", "geometrie"], default="geometrie")
    parser.add_argument("--empfindlichkeit", type=float, help="fester Wert 0 bis 1 statt Scan")
    parser.add_argument("--umriss", type=float, help="Umriss vereinfachen in mm (0 = aus, 60 = Gummiband) statt Standard")
    parser.add_argument("--hinweise", action="store_true", help="zusätzlich <Name>_hinweise.png schreiben")
    parser.add_argument("--ziel", default=str(PROJEKT / "pruefung"), help="Ausgabeordner (Standard: pruefung/)")
    args = parser.parse_args(argv)

    ziel = Path(args.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    berichte = []
    for datei, referenz in BILDER.items():
        name = Path(datei).stem
        if args.nur and args.nur.lower() not in datei.lower():
            continue
        if not (BEISPIELE / datei).exists():
            print(f"{datei}: Bild fehlt, übersprungen")
            continue
        v, e, zeiten = durchlauf(BEISPIELE / datei, referenz, args.stufe, args.darstellung, args.empfindlichkeit, args.umriss)
        json_pfad = ziel / f"{name}.konturen.json"
        alt = konturen_laden(json_pfad)
        if args.merken:
            konturen_speichern(e, json_pfad)
        cv2.imwrite(str(ziel / f"{name}.png"), uebersichtsbild(e, alt))
        for kennung, bild in detailbilder(e, alt):
            cv2.imwrite(str(ziel / f"{name}_{kennung}.png"), bild)
        if args.hinweise:
            cv2.imwrite(str(ziel / f"{name}_hinweise.png"), hinweisbild(v))
        berichte.append(bericht(name, e, alt, zeiten))
    text = "\n\n".join(berichte)
    (ziel / "bericht.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"\nAusgabe in {ziel}" + (" (Basislinie gemerkt)" if args.merken else ""))


if __name__ == "__main__":
    main()
