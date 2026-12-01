# SPDX-License-Identifier: GPL-3.0-or-later
"""Feinabgleich der Werkzeugmaske (Block 23): GrabCut je Werkzeug als Nachschritt.

Dazu der Kantennachzug (Block 24, `kante_nachziehen`), der in beiden Stufen läuft.

Die Kantenmethode (`erkennung.werkzeugmaske`) entscheidet pixelweise und trifft weiche Kanten
(Helligkeitsrampe an einer Klinge) an wechselnden Stellen; die Kontur wird zackig. GrabCut
lernt je Werkzeug ein Farbmodell für Werkzeug und Papier und legt die Grenze über einen
Graphenschnitt, der kurze, glatte Ränder bevorzugt. Die Grobmaske gibt dabei vor, wo gesucht
wird: ihr Kern ist sicher Werkzeug, alles weiter als GRABCUT_BAND_MM draußen sicher Papier.

Die Oberfläche rechnet beim Ziehen eines Reglers nur grob und ruft diesen Schritt erst nach
dem Loslassen (Lastenheft F51, F56).
"""

from __future__ import annotations

import hashlib

import cv2
import numpy as np

from . import PX_PRO_MM
from .erkennung import RANDSTREIFEN_MM, Werkzeug
from .korrektur import Korrektur


def loecher_fuellen(maske: np.ndarray) -> np.ndarray:
    """Füllt eingeschlossene Löcher (vom Rand aus nicht erreichbare Nicht-Werkzeug-Pixel).

    Die Maske bekommt einen freien Rand, damit die Flutfüllung auch dann vom Rand aus läuft,
    wenn die Maske selbst bis in die Ecke reicht (sonst wäre das Ergebnis leer).
    """
    frei = np.pad((maske == 0).astype(np.uint8), 1, constant_values=1)
    fuell = np.zeros((frei.shape[0] + 2, frei.shape[1] + 2), dtype=np.uint8)
    cv2.floodFill(frei, fuell, (0, 0), 2)
    return (frei[1:-1, 1:-1] != 2).astype(np.uint8) * 255

# So weit darf GrabCut die Grobmaske nach außen schieben; weiter draußen ist sicher Papier.
# 3 mm decken die Helligkeitsrampe an der Schere (2 mm) und den Rest eines Schlagschattens.
GRABCUT_BAND_MM = 3.0
# Was tiefer als das in der Grobmaske liegt, ist sicher Werkzeug. Zugleich die tiefste Kerbe,
# die GrabCut in eine papierhelle Spiegelung am Rand schneiden kann.
GRABCUT_KERN_MM = 2.0
# Rand um die Bounding Box des Werkzeugs: Platz für das Band und genug Papier für das Farbmodell.
GRABCUT_RAND_MM = 5.0
# Größere Ausschnitte rechnet GrabCut in halber Auflösung (Laufzeit wächst mit der Pixelzahl).
GRABCUT_MAX_PIXEL = 1_000_000
GRABCUT_ITERATIONEN = 1
# Weicht die Fläche eines Werkzeugs danach um mehr als diesen Anteil ab, hat GrabCut das Papier
# oder eine Spiegelung genommen; dann bleibt die Grobmaske.
GRABCUT_MAX_AENDERUNG = 0.30
# Schmale Teile (Schaft, Spitze) haben keinen Kern; dort ist ihr Grat sicher Werkzeug, sofern er
# weiter als dieses Vielfache von GRABCUT_KERN_MM vom Kern entfernt liegt.
GRAT_ABSTAND_FAKTOR = 2.0
GRAT_ANTEIL = 0.5
# Ältere Einträge fallen aus dem Zwischenspeicher, damit er beim Ziehen eines Reglers nicht wächst.
CACHE_MAX_EINTRAEGE = 64

GRABCUT_ZUFALLSSTART = 23
GRABCUT_SCHLIESSEN_PX = 2
# Danach ein Öffnen mit 3 × 3: nimmt Zacken von 1 bis 2 px Breite weg, die GrabCut an der Kante
# stehen lässt (Messschieber: ein Ausläufer hin und zurück, die fertige Kontur schnitt sich dort).
# Schäfte ab 1 mm (10 px) bleiben; schmale Teile ohne Kern sind über das Band geschützt.
GRABCUT_OEFFNEN_PX = 1
# Austauschbar für Tests: gleiche Signatur wie cv2.grabCut, schreibt in die Labelmaske.
_grabcut = cv2.grabCut


def _hash(*felder: np.ndarray) -> str:
    h = hashlib.blake2b(digest_size=16)
    for feld in felder:
        h.update(np.ascontiguousarray(feld).tobytes())
    return h.hexdigest()


def _kern(eigene: np.ndarray, kern_px: float) -> np.ndarray:
    """Sicherer Kern: tiefer als kern_px in der Fläche. Wo die Fläche dafür zu schmal ist
    (Schaft, Spitze), zählt ihr Grat (lokales Maximum des Abstands zum Rand), damit dünne
    Teile nicht ohne festen Anker bleiben und vom Werkzeug abfallen."""
    abstand = cv2.distanceTransform(eigene, cv2.DIST_L2, 5)
    kern = abstand > kern_px
    # Grat als Band um die Mittellinie: mindestens GRAT_ANTEIL des größten Randabstands in der
    # Umgebung. Anders als die reine Mittellinie (lokales Maximum) reißt das Band nicht ab.
    fenster = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(kern_px) + 1,) * 2)
    grat = (abstand >= GRAT_ANTEIL * cv2.dilate(abstand, fenster)) & (abstand >= 1.5)
    # Der Grat läuft auch in jede Zacke der Grobmaske; die soll GrabCut aber glätten dürfen.
    # Deshalb zählt er nur fern vom Kern, also in Teilen, die durchweg schmal sind.
    fern = cv2.distanceTransform((~kern).astype(np.uint8), cv2.DIST_L2, 5) > GRAT_ABSTAND_FAKTOR * kern_px
    return kern | (grat & fern)


def _labels(eigene: np.ndarray, grob: np.ndarray, kern: np.ndarray, band_px: float,
            werkzeug_hand: np.ndarray, papier_hand: np.ndarray, rand: np.ndarray) -> np.ndarray:
    """Labelmaske für GrabCut; spätere Zeilen haben Vorrang."""
    labels = np.full(eigene.shape, cv2.GC_PR_BGD, np.uint8)
    aussen = cv2.distanceTransform((eigene == 0).astype(np.uint8), cv2.DIST_L2, 5)
    labels[aussen > band_px] = cv2.GC_BGD
    labels[grob > 0] = cv2.GC_PR_FGD                  # andere Werkzeuge im Ausschnitt bleiben offen
    labels[kern | (werkzeug_hand > 0)] = cv2.GC_FGD
    labels[(papier_hand > 0) | rand] = cv2.GC_BGD
    return labels


def _grabcut_roi(bild: np.ndarray, grob: np.ndarray, eigene: np.ndarray, werkzeug_hand: np.ndarray,
                 papier_hand: np.ndarray, rand: np.ndarray, innenkonturen: bool) -> np.ndarray | None:
    """Verfeinerte Fläche des Werkzeugs im Ausschnitt (255) oder None, wenn GrabCut scheitert."""
    faktor = 1
    while bild.shape[0] * bild.shape[1] / (faktor * faktor) > GRABCUT_MAX_PIXEL:
        faktor *= 2
    kern_voll = _kern(eigene, GRABCUT_KERN_MM * PX_PRO_MM)
    if faktor == 1:
        bild_k, labels = bild, _labels(eigene, grob, kern_voll, GRABCUT_BAND_MM * PX_PRO_MM,
                                       werkzeug_hand, papier_hand, rand)
    else:
        groesse = (int(np.ceil(bild.shape[1] / faktor)), int(np.ceil(bild.shape[0] / faktor)))
        bild_k = cv2.resize(bild, groesse, interpolation=cv2.INTER_AREA)

        def klein(m: np.ndarray) -> np.ndarray:
            return cv2.resize(m.astype(np.uint8), groesse, interpolation=cv2.INTER_NEAREST)

        # Kern flächig verkleinern, damit ein ein Pixel breiter Grat nicht verloren geht.
        kern_k = cv2.resize(kern_voll.astype(np.uint8), groesse, interpolation=cv2.INTER_AREA) > 0
        labels = _labels(klein(eigene), klein(grob), kern_k, GRABCUT_BAND_MM * PX_PRO_MM / faktor,
                         klein(werkzeug_hand), klein(papier_hand), klein(rand) > 0)
    if not (labels == cv2.GC_BGD).any() and not (labels == cv2.GC_PR_BGD).any():
        return None
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    # GrabCut startet seine Farbmodelle mit k-means aus dem globalen Zufallsgenerator von OpenCV;
    # fester Startwert, damit dasselbe Bild immer dieselbe Kontur ergibt.
    cv2.setRNGSeed(GRABCUT_ZUFALLSSTART)
    try:
        _grabcut(bild_k, labels, None, bgd, fgd, GRABCUT_ITERATIONEN, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return None
    vorn = ((labels == cv2.GC_FGD) | (labels == cv2.GC_PR_FGD)).astype(np.float32)
    if faktor != 1:
        # Linear hochrechnen und bei der Hälfte schneiden: glatte Kante statt Treppen der halben Auflösung.
        vorn = cv2.resize(vorn, (bild.shape[1], bild.shape[0]), interpolation=cv2.INTER_LINEAR)
    neu = (vorn >= 0.5).astype(np.uint8) * 255
    if GRABCUT_SCHLIESSEN_PX > 0:
        kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * GRABCUT_SCHLIESSEN_PX + 1,) * 2)
        neu = cv2.morphologyEx(neu, cv2.MORPH_CLOSE, kern)
    if GRABCUT_OEFFNEN_PX > 0:
        kern = np.ones((2 * GRABCUT_OEFFNEN_PX + 1,) * 2, np.uint8)
        neu = cv2.morphologyEx(neu, cv2.MORPH_OPEN, kern)
    neu[kern_voll | (werkzeug_hand > 0)] = 255
    neu[(papier_hand > 0) | rand] = 0
    # Nicht in Nachbarn wachsen: deren Grobfläche samt einem Pixel Abstand bleibt frei.
    andere = (grob > 0) & (eigene == 0)
    neu[cv2.dilate(andere.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = 0
    # Nur was am Kern hängt; abgelöste Inseln im Band sind Schatten oder Papier.
    anzahl, teile = cv2.connectedComponents(neu)
    behalten = np.zeros(anzahl, bool)
    behalten[np.unique(teile[kern_voll & (neu > 0)])] = True
    behalten[0] = False
    neu = behalten[teile].astype(np.uint8) * 255
    if not innenkonturen:
        neu = loecher_fuellen(neu)
        neu[(papier_hand > 0) | rand] = 0
    return neu


def grabcut_verfeinern(bild: np.ndarray, maske: np.ndarray, werkzeuge: list[Werkzeug], korrektur: Korrektur,
                       innenkonturen: bool, cache: dict, warnungen: list[str] | None = None) -> np.ndarray:
    """Grobmaske (255 = Werkzeug) je Werkzeug mit GrabCut nachschärfen; liefert eine neue Maske.

    Je Werkzeug ein Ausschnitt (Bounding Box plus GRABCUT_RAND_MM). Labels: Grobmaske
    „wahrscheinlich Werkzeug“, ihr Kern und die Pinselstriche „sicher Werkzeug“, weiter als
    GRABCUT_BAND_MM draußen, Radierer und Randstreifen „sicher Papier“, dazwischen „wahrscheinlich
    Papier“. Es bleiben nur Teile, die am Kern hängen; Löcher werden gefüllt, sofern keine
    Innenkonturen gewünscht sind. Weicht die Fläche um mehr als GRABCUT_MAX_AENDERUNG ab, bleibt
    die Grobmaske (Sammelwarnung). Alle Werkzeuge rechnen auf der Eingabemaske, die Reihenfolge
    spielt keine Rolle. Ergebnisse liegen in `cache` (Schlüssel: Ausschnitt, Grobmaske, Korrektur).
    """
    hoehe, breite = maske.shape
    rand_px = int(round(GRABCUT_RAND_MM * PX_PRO_MM))
    streifen = int(RANDSTREIFEN_MM * PX_PRO_MM)
    gesamt = maske.copy()
    verworfen = 0
    for w in werkzeuge:
        x, y, b, h = cv2.boundingRect(np.asarray(w.aussen, dtype=np.int32).reshape(-1, 1, 2))
        x0, y0 = max(0, x - rand_px), max(0, y - rand_px)
        x1, y1 = min(breite, x + b + rand_px), min(hoehe, y + h + rand_px)
        ausschnitt = (slice(y0, y1), slice(x0, x1))
        grob = maske[ausschnitt]
        eigene = np.zeros(grob.shape, np.uint8)
        cv2.drawContours(eigene, [np.asarray(w.aussen, dtype=np.int32).reshape(-1, 1, 2) - (x0, y0)], -1, 1,
                         cv2.FILLED)
        eigene &= (grob > 0).astype(np.uint8)            # Löcher der Grobmaske bleiben Löcher
        werkzeug_hand, papier_hand = korrektur.werkzeug[ausschnitt], korrektur.papier[ausschnitt]
        schluessel = ((x0, y0, x1, y1), _hash(grob, eigene), _hash(werkzeug_hand, papier_hand), innenkonturen)
        eintrag = cache.get(schluessel)
        if eintrag is None:
            rand = np.zeros(grob.shape, bool)
            yy, xx = np.mgrid[y0:y1, x0:x1]
            rand[(yy < streifen) | (yy >= hoehe - streifen) | (xx < streifen) | (xx >= breite - streifen)] = True
            neu = _grabcut_roi(bild[ausschnitt], grob, eigene, werkzeug_hand, papier_hand, rand, innenkonturen)
            flaeche = max(1, int(np.count_nonzero(eigene)))
            ok = neu is not None and abs(np.count_nonzero(neu) - flaeche) <= GRABCUT_MAX_AENDERUNG * flaeche
            eintrag = (neu if ok else None, neu is not None and not ok)
            while len(cache) >= CACHE_MAX_EINTRAEGE:
                cache.pop(next(iter(cache)))
            cache[schluessel] = eintrag
        neu, abgelehnt = eintrag
        if abgelehnt:
            verworfen += 1
        if neu is None:
            continue
        ziel = gesamt[ausschnitt]
        ziel[eigene > 0] = 0
        ziel |= neu
    if verworfen and warnungen is not None:
        warnungen.append(f"Feinabgleich für {verworfen} Werkzeug{'e' if verworfen != 1 else ''} verworfen "
                         f"(Fläche änderte sich um mehr als {GRABCUT_MAX_AENDERUNG * 100:.0f} %); dort gilt die Grobmaske.")
    gesamt |= korrektur.werkzeug
    gesamt[korrektur.papier > 0] = 0
    return gesamt


# --- Kantennachzug (Block 24) ---------------------------------------------------------------
# Die Kontur einer Maske läuft über die Mitten der äußersten Werkzeugpixel, in Treppen von
# einem Pixel. Der Nachzug sucht entlang der Normalen die nächste Kante (Maximum der
# Kantenstärke) und setzt den Punkt dorthin, auf Bruchteile eines Pixels genau.

# So weit wird nach innen und außen gesucht. An den Beispielbildern waren Verschiebungen über
# 0,4 mm fast immer falsch: Innenkante hinter einer hellen Fase (Schere), Farbkante hinter dem
# hellen Rand eines Griffs (Miniratsche), Nachbarteil. Die Maske liegt sonst auf 0,3 mm genau.
NACHZUG_FENSTER_MM = 0.5
# Schwächere Maxima (Grauwerte je Pixel wie `Hinweise.kantenstaerke`) sind keine Kante; dort
# bleibt der Punkt. Wie KANTE_WEICH in der Erkennung: darunter liegen Halbschatten und Rampen.
NACHZUG_MIN_STAERKE = 8.0
# Glättung der Kontur (σ in Pixeln), aus der Tangente und Normale kommen.
NACHZUG_GLAETTUNG = 2.0
# Median über so viele Nachbarpunkte glättet die Verschiebungen entlang der Kontur.
NACHZUG_MEDIAN = 7
# Verlauf der Nachbarn (Median über so viele Punkte), an dem sich die Wahl der Kante ausrichtet,
# und die erlaubte Abweichung davon in Pixeln.
NACHZUG_VERLAUF = 15
NACHZUG_AUSREISSER_PX = 1.5
# Nach innen nur so weit, wie der Abstand zum Rand der Maske mindestens dieses Vielfache der
# Suchtiefe ist: hinter der Mittellinie eines schmalen Schafts liegt die Gegenkante.
NACHZUG_INNEN_ANTEIL = 0.8
# remap verlangt Karten unter 32767 Zeilen.
_REMAP_ZEILEN = 32000


def _zyklisch_glaetten(punkte: np.ndarray, sigma: float) -> np.ndarray:
    """Gauß-Glättung einer geschlossenen Punktfolge (das Ende schließt an den Anfang an)."""
    r = max(1, int(3 * sigma + 0.5))
    x = np.arange(-r, r + 1, dtype=np.float64)
    g = np.exp(-x * x / (2 * sigma * sigma))
    g /= g.sum()
    erweitert = np.pad(punkte, ((r, r), (0, 0)), mode="wrap")
    return np.stack([np.convolve(erweitert[:, j], g, mode="valid") for j in range(2)], axis=1)


def _abtasten(karte: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Bilinear abgetastete Werte von `karte` an (xs, ys); außerhalb des Bildes 0."""
    ergebnis = np.empty(xs.shape, np.float32)
    for a in range(0, len(xs), _REMAP_ZEILEN):
        b = a + _REMAP_ZEILEN
        ergebnis[a:b] = cv2.remap(karte, xs[a:b], ys[a:b], cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_CONSTANT, borderValue=0).reshape(xs[a:b].shape)
    return ergebnis


def _median_zyklisch(werte: np.ndarray, breite: int) -> np.ndarray:
    """Gleitender Median über `breite` Nachbarn einer geschlossenen Folge. NaN zählt nicht mit;
    haben weniger als die Hälfte der Nachbarn einen Wert, ist das Ergebnis NaN."""
    r = breite // 2
    if r == 0 or len(werte) < breite:
        return werte.copy()
    # Sortieren schiebt NaN ans Ende; der Median liegt dann in der Mitte der gültigen Werte
    # (np.nanmedian wäre hier zehnmal langsamer).
    stapel = np.sort(np.stack([np.roll(werte, s) for s in range(-r, r + 1)], axis=1), axis=1)
    anzahl = np.isfinite(stapel).sum(axis=1)
    unten = np.take_along_axis(stapel, np.maximum(anzahl - 1, 0)[:, None] // 2, axis=1)[:, 0]
    oben = np.take_along_axis(stapel, (anzahl // 2)[:, None], axis=1)[:, 0]
    return np.where(anzahl > r, (unten + oben) / 2, np.nan)


def kante_nachziehen(kantenstaerke: np.ndarray, kontur_px: np.ndarray, gesperrt: np.ndarray | None = None,
                     randabstand: np.ndarray | None = None,
                     fenster_mm: float | None = None) -> np.ndarray:
    """Setzt jeden Konturpunkt auf die nächste Kante entlang seiner Normalen.

    kontur_px: geschlossene Kontur (N x 2 oder N x 1 x 2, Pixelmitten wie bei findContours).
    gesperrt: Maske (≠ 0), in der Punkte bleiben, wo sie sind (Handkorrektur, Quadrat, Blattrand).
    randabstand: distanceTransform der Werkzeugmaske. Damit endet die Suche nach innen an der
    Mittellinie (Schaft schmaler als das Fenster) und nach außen am nächsten Werkzeug.
    Liefert float32 N x 2 in denselben Koordinaten, Punkt für Punkt zur Eingabe passend.

    Kante heißt: lokales Maximum der Kantenstärke ab NACHZUG_MIN_STAERKE, nicht am Rand des
    Suchbereichs. Von mehreren gilt die nächste, nicht die stärkste: Innenkanten (Facetten,
    Spiegelungen) sind oft stärker als der Rand, die Maske liegt aber schon dicht an ihm. Ohne
    Kante bleibt der Punkt. Die Verschiebungen werden entlang der Kontur mit einem Median
    geglättet und auf ±fenster_mm begrenzt (Standard NACHZUG_FENSTER_MM); die Lage kommt aus einer
    Parabel durch drei Werte.
    """
    p = np.asarray(kontur_px, dtype=np.float64).reshape(-1, 2)
    n_punkte = len(p)
    if n_punkte < NACHZUG_MEDIAN:
        return p.astype(np.float32)
    if fenster_mm is None:
        fenster_mm = NACHZUG_FENSTER_MM
    k_max = max(1, int(round(fenster_mm * PX_PRO_MM)))
    k = np.arange(-k_max, k_max + 1, dtype=np.float64)

    # Normale aus der geglätteten Kontur, Richtung vom Werkzeug zum Papier. Bei einer Außenkontur
    # zeigt sie nach außen, bei einem Loch in die Öffnung; das Vorzeichen folgt der Umlaufrichtung.
    glatt = _zyklisch_glaetten(p, NACHZUG_GLAETTUNG)
    tangente = np.roll(glatt, -1, axis=0) - np.roll(glatt, 1, axis=0)
    tangente /= np.maximum(np.linalg.norm(tangente, axis=1, keepdims=True), 1e-9)
    normale = np.stack([tangente[:, 1], -tangente[:, 0]], axis=1)
    if cv2.contourArea(p.astype(np.float32).reshape(-1, 1, 2), oriented=True) > 0:
        normale = -normale

    def strahl(versatz: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        xs = (glatt[:, 0:1] + normale[:, 0:1] * versatz[None, :]).astype(np.float32)
        ys = (glatt[:, 1:2] + normale[:, 1:2] * versatz[None, :]).astype(np.float32)
        return xs, ys

    if randabstand is not None:
        randabstand = randabstand.astype(np.float32, copy=False)
        # Unabhängig von der Umlaufrichtung: auf der Innenseite (-n) muss die Maske liegen.
        seiten = _abtasten(randabstand, *strahl(np.array([-2.0, 2.0])))
        if float(seiten[:, 0].sum()) < float(seiten[:, 1].sum()):
            normale = -normale

    xs, ys = strahl(k)
    staerke = _abtasten(kantenstaerke.astype(np.float32, copy=False), xs, ys).astype(np.float64)
    gueltig = np.ones(staerke.shape, bool)
    if randabstand is not None:
        a = _abtasten(randabstand, xs, ys)
        # Nach innen (k < 0) nur, solange der Randabstand mit der Tiefe mitwächst; hinter der
        # ersten Stelle, an der das nicht mehr gilt, ist alles gesperrt.
        tiefe = -k[:k_max]
        innen_ok = a[:, :k_max] >= NACHZUG_INNEN_ANTEIL * tiefe[None, :] - 1.0
        gueltig[:, :k_max] = np.logical_and.accumulate(innen_ok[:, ::-1], axis=1)[:, ::-1]
        # Nach außen (k > 1) nicht in eine Werkzeugfläche: Nachbar oder Gegenseite einer Kerbe.
        aussen_ok = a[:, k_max + 1:] <= 1.0
        aussen_ok[:, 0] = True
        gueltig[:, k_max + 1:] = np.logical_and.accumulate(aussen_ok, axis=1)

    # Kandidaten: lokale Maxima mit gültigen Nachbarn (also nicht am Rand des Suchbereichs).
    mitte = staerke[:, 1:-1]
    kandidat = np.zeros(staerke.shape, bool)
    kandidat[:, 1:-1] = ((mitte >= staerke[:, :-2]) & (mitte > staerke[:, 2:]) & (mitte >= NACHZUG_MIN_STAERKE)
                         & gueltig[:, :-2] & gueltig[:, 1:-1] & gueltig[:, 2:])
    zeilen = np.arange(n_punkte)

    def lage(ziel: np.ndarray) -> np.ndarray:
        """Lage (Pixel entlang n) des Kandidaten, der `ziel` am nächsten liegt; NaN ohne Kandidat."""
        entfernung = np.where(kandidat, np.abs(k[None, :] - ziel[:, None]), np.inf)
        idx = np.argmin(entfernung, axis=1)
        ok = np.isfinite(entfernung[zeilen, idx])
        spitze = staerke[zeilen, idx]
        links = staerke[zeilen, np.maximum(idx - 1, 0)]
        rechts = staerke[zeilen, np.minimum(idx + 1, 2 * k_max)]
        # Parabel durch die drei Werte um das Maximum: Lage auf Bruchteile eines Pixels.
        with np.errstate(all="ignore"):
            nenner = links - 2 * spitze + rechts
            delta = np.where(ok & (nenner < 0), 0.5 * (links - rechts) / nenner, 0.0)
        delta = np.clip(np.nan_to_num(delta), -0.5, 0.5)
        return np.where(ok, k[idx] + delta, np.nan)

    # Erst je Punkt die nächste Kante, dann die, die zum Verlauf der Nachbarn passt. Liegen zwei
    # Kanten etwa gleich weit weg (Spiegelung am Rand einer Klinge), springt die Wahl sonst von
    # Punkt zu Punkt hin und her. Was danach mehr als NACHZUG_AUSREISSER_PX vom Verlauf abweicht,
    # zählt nicht.
    naechste = lage(np.zeros(n_punkte))
    verlauf = _median_zyklisch(naechste, NACHZUG_VERLAUF)
    gewaehlt = lage(np.nan_to_num(verlauf))
    gewaehlt[~(np.abs(gewaehlt - verlauf) <= NACHZUG_AUSREISSER_PX)] = np.nan
    verschiebung = np.clip(_median_zyklisch(gewaehlt, NACHZUG_MEDIAN), -k_max, k_max)
    # Nur Punkte mit eigener Kante bewegen; der Median füllt sonst Lücken aus den Nachbarn, und
    # an Spitzen, wo die Suche nach innen früh endet, würde die Spitze kürzer.
    bewegt = np.isfinite(verschiebung) & np.isfinite(naechste)
    neu = np.where(bewegt[:, None], glatt + normale * np.nan_to_num(verschiebung)[:, None], p)

    # Keine Schleifen: läuft ein neues Stück gegen die Tangente, obwohl das alte mit ihr lief,
    # bleiben seine Endpunkte, wo sie waren.
    alt_vor = np.einsum("ij,ij->i", np.roll(p, -1, axis=0) - p, tangente) >= 0
    for _ in range(3):
        rueckwaerts = (np.einsum("ij,ij->i", np.roll(neu, -1, axis=0) - neu, tangente) < 0) & alt_vor
        rueckwaerts &= bewegt | np.roll(bewegt, -1)
        if not rueckwaerts.any():
            break
        zurueck = rueckwaerts | np.roll(rueckwaerts, 1)
        bewegt &= ~zurueck
        neu[zurueck] = p[zurueck]

    if gesperrt is not None:
        hoehe, breite = gesperrt.shape[:2]
        ix = np.clip(np.round(p[:, 0]).astype(int), 0, breite - 1)
        iy = np.clip(np.round(p[:, 1]).astype(int), 0, hoehe - 1)
        fest = gesperrt[iy, ix] > 0
        neu[fest] = p[fest]
    return neu.astype(np.float32)
