# SPDX-License-Identifier: GPL-3.0-or-later
"""Erkannte Werkzeuge in die Bibliothek übernehmen (Lastenheft der Suite S1, S2, S15, S39a)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from enum import Enum

import cv2
import numpy as np

from . import PX_PRO_MM
from .bibliothek import (
    BILD_FREI_RAND_MM,
    BILD_PX_PRO_MM,
    OHNE_KATEGORIE,
    Bildlage,
    Eintrag,
    Herkunft,
    Katalogdaten,
    Linie,
    freistellen,
    jetzt,
    linie_im_foto,
    tags_bereinigen,
)
from .geometrie import Darstellung, Kontur, kontur_abtasten, kontur_kopie, mm_nach_px, px_nach_mm, vereinfachen
from .pipeline import (FELDER_WERKZEUG, Ergebnis, Handkontur, Linienebene, Vorbereitet,
                       WerkzeugEinstellungen, WerkzeugErgebnis, linien_einzug, name_fuer, symmetrisch_machen)
from .symmetrie import Symmetrie, seite_aus_mm

UEBERDECKUNG_MIN = 0.6     # Anteil gemeinsamer Fläche, ab dem ein erkanntes Werkzeug zur gespeicherten Kontur passt


def namensvorschlag(ergebnis: Ergebnis, index: int) -> str:
    """Der in der Erfassung vergebene Name, sonst „Bildname Nr“ (S2), Nr wie in der Werkzeugliste."""
    eigener = name_fuer(ergebnis.vorbereitet.namen, ergebnis.werkzeuge[index].werkzeug.aussen)
    return eigener.name if eigener is not None else f"{ergebnis.vorbereitet.pfad.stem} {index + 1}"


@dataclass
class Uebernahmeangaben:
    """Was der Dialog „In Bibliothek übernehmen“ je Werkzeug abfragt (S2, S17). Leere Felder heißen „keine Angabe“:
    ohne Höhe wird sie beim ersten Einsatz abgefragt, ohne Katalogfelder ist der Eintrag nicht verknüpft."""

    name: str = ""
    kategorie: str = OHNE_KATEGORIE
    hoehe_mm: float | None = None
    hersteller: str = ""
    artikelnummer: str = ""
    bezeichnung: str = ""
    groesse: str = ""
    tags: list[str] = field(default_factory=list)

    def katalogdaten(self) -> Katalogdaten | None:
        """Die vier Katalogfelder, None wenn alle leer sind."""
        k = Katalogdaten(self.hersteller.strip(), self.artikelnummer.strip(), self.bezeichnung.strip(),
                         self.groesse.strip())
        return None if not any((k.hersteller, k.artikelnummer, k.bezeichnung, k.groesse)) else k


def _einstellungen_als_dict(w: WerkzeugErgebnis) -> dict:
    daten = {k: (v.value if isinstance(v, Enum) else v) for k, v in asdict(w.einstellungen).items()}
    daten["eigene_regler"] = w.profil is not None
    return daten


def linie_aus_ergebnis(w: WerkzeugErgebnis, hoehe_px: int) -> Linie | None:
    """Linienebene eines Werkzeugs für die Bibliothek (Block 144): die fertige Kontur samt Einzug (der Offset der Linie
    wirkt nach innen), vermerkt als `einzug_enthalten_mm`; erkannt oder von Hand gleich. Im Rahmen der Außenkontur
    (mm des entzerrten Fotos). None ohne Linie oder wenn die Linienebene nichts gefunden hat."""
    l = w.linie
    if l is None:
        return None
    kontur, hand, offset = l.kontur, l.hand is not None, linien_einzug(l.einstellungen)
    einstellungen = _einstellungen_als_dict(l)
    einstellungen.pop("eigene_regler", None)         # die Linie hat immer eigene Regler
    return Linie(kontur_kopie(kontur), hand, offset, einstellungen,
                 None if l.symmetrie is None else l.symmetrie.achse_mm(hoehe_px))


def bildausschnitt(bild: np.ndarray, kontur: Kontur, px_pro_mm: float = BILD_PX_PRO_MM,
                   rand_mm: float = BILD_FREI_RAND_MM) -> tuple[np.ndarray, Bildlage]:
    """Entzerrtes Foto um die Kontur, freigestellt (BGRA, außerhalb von Kontur plus Rand transparent) und auf
    `px_pro_mm` gebracht, mit seiner Lage in mm (S39a).

    Die Bildkanten liegen auf dem Pixelraster des Ziels; bei 5 px/mm sind das genau zwei Fotopixel, das
    Verkleinern mittelt also ganze Pixel. Reicht der Ausschnitt über das Foto hinaus, ist das Stück transparent;
    die Lage bleibt dadurch genau."""
    hoehe, breite = bild.shape[:2]
    if bild.ndim == 2:
        bild = cv2.cvtColor(bild, cv2.COLOR_GRAY2BGR)
    p = kontur_abtasten(kontur)
    luft = rand_mm + 1.0 / px_pro_mm                # ein Pixel mehr, damit der Rand nicht anstößt
    links, unten = np.floor((p.min(axis=0) - luft) * px_pro_mm) / px_pro_mm
    rechts, oben = np.ceil((p.max(axis=0) + luft) * px_pro_mm) / px_pro_mm
    # Pixelkanten im Foto (x = mm · PX_PRO_MM, y von oben)
    x0, x1 = int(round(links * PX_PRO_MM)), int(round(rechts * PX_PRO_MM))
    y0, y1 = int(round(hoehe - oben * PX_PRO_MM)), int(round(hoehe - unten * PX_PRO_MM))
    cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(breite, x1), min(hoehe, y1)
    teil = cv2.cvtColor(np.ascontiguousarray(bild[cy0:cy1, cx0:cx1, :3]), cv2.COLOR_BGR2BGRA)
    teil = cv2.copyMakeBorder(teil, cy0 - y0, y1 - cy1, cx0 - x0, x1 - cx1, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    ziel = (int(round((rechts - links) * px_pro_mm)), int(round((oben - unten) * px_pro_mm)))
    ausschnitt = cv2.resize(teil, ziel, interpolation=cv2.INTER_AREA)
    ausschnitt[:, :, 3] = np.where(ausschnitt[:, :, 3] == 255, 255, 0)   # Fotorand nicht halb deckend
    lage = Bildlage(float(links), float(unten), float(px_pro_mm))
    return freistellen(ausschnitt, kontur, lage, rand_mm), lage


def eintrag_aus_erkennung(ergebnis: Ergebnis, index: int, name: str | None = None,
                          kategorie: str = OHNE_KATEGORIE, hoehe_mm: float | None = None,
                          katalog: Katalogdaten | None = None,
                          tags: list[str] | None = None) -> tuple[Eintrag, np.ndarray]:
    """Bibliothekseintrag und Bildausschnitt für Werkzeug `index` des Ergebnisses.

    Gespeichert wird die vereinfachte Kontur ohne den Offset der Erkennung. Eine Hand-Kontur (F59)
    wird so übernommen, wie sie ist; sie enthält den Offset, der beim Feinschliff galt. Innenkonturen
    (nur mit Schalter) kommen ohne Offset aus der Pixelkontur. Das Bild ist um die gespeicherte Kontur
    freigestellt, seine Lage steht im Eintrag (S39a). Höhe und Katalogdaten kommen aus dem Dialog (S2, S17);
    eine Höhe von 0 oder weniger gilt als leer. Tags (S11a) kommen bereinigt in den Eintrag. Eine Linienebene kommt als
    `linie` mit (Block 144, `linie_aus_ergebnis`).
    """
    w = ergebnis.werkzeuge[index]
    e = w.einstellungen
    hoehe_px = ergebnis.vorbereitet.entzerrt.bild.shape[0]
    if w.hand is not None:
        aussen, hand, offset = w.kontur, True, float(e.offset_mm)
    else:
        aussen, hand, offset = w.rohkontur, False, 0.0
    innen = []
    if e.innenkonturen:
        for loch in w.werkzeug.innen:
            punkte = px_nach_mm(loch, hoehe_px)
            if len(punkte) >= 3:
                innen.append(vereinfachen(punkte, e.toleranz_mm, e.darstellung))
    v = ergebnis.vorbereitet
    eintrag = Eintrag(
        name=(name or namensvorschlag(ergebnis, index)).strip(),
        aussen=kontur_kopie(aussen),
        kategorie=kategorie,
        innen=innen,
        hoehe_mm=None if hoehe_mm is None or hoehe_mm <= 0 else round(float(hoehe_mm), 2),
        katalog=katalog,
        tags=tags_bereinigen(tags or []),
        hand=hand,
        offset_enthalten_mm=offset,
        herkunft=Herkunft(bild=str(v.pfad), datum=jetzt(), bezug=ergebnis.einstellungen.referenz.value,
                          einstellungen=_einstellungen_als_dict(w), strecke=v.strecke, strecke_mm=v.strecke_mm,
                          symmetrie=None if w.symmetrie is None else w.symmetrie.achse_mm(hoehe_px)),
        linie=linie_aus_ergebnis(w, hoehe_px),
    )
    bild, eintrag.bildlage = bildausschnitt(v.entzerrt.bild, eintrag.aussen)
    return eintrag, bild


# Weiterbearbeiten aus der Bibliothek (Block 95)

def einstellungen_aus_herkunft(daten: dict, standard: WerkzeugEinstellungen) -> WerkzeugEinstellungen:
    """Die Regler eines Werkzeugs aus `Herkunft.einstellungen` zurück (Umkehrung von `_einstellungen_als_dict`).
    Fehlende oder unbrauchbare Werte kommen aus `standard`."""
    ergebnis = replace(standard)
    if not isinstance(daten, dict):
        return ergebnis
    for name in FELDER_WERKZEUG:
        if name not in daten:
            continue
        alt = getattr(standard, name)
        try:
            if isinstance(alt, Darstellung):
                wert = Darstellung.GEOMETRIE if daten[name] == "boegen" else Darstellung(daten[name])
            elif isinstance(alt, bool):
                wert = bool(daten[name])
            else:
                wert = float(daten[name])
                if not np.isfinite(wert):
                    continue
        except (TypeError, ValueError):
            continue
        setattr(ergebnis, name, wert)
    return ergebnis


def werkzeug_zur_kontur(werkzeuge: list[WerkzeugErgebnis], kontur: Kontur, form: tuple[int, int],
                        mindestens: float = UEBERDECKUNG_MIN) -> int | None:
    """Index des erkannten Werkzeugs, das die gespeicherte Kontur (mm im Raster des entzerrten Bildes der Form
    `form`) am besten überdeckt, gemessen als gemeinsame Fläche durch Vereinigung. None, wenn keines mindestens
    `mindestens` erreicht; dann liegt das Werkzeug woanders oder der Maßstab stimmt nicht."""
    hoehe, breite = form
    teil = 4                                         # Viertelraster genügt für den Vergleich
    klein = (hoehe // teil + 1, breite // teil + 1)
    gespeichert = np.zeros(klein, np.uint8)
    px = mm_nach_px(kontur_abtasten(kontur), hoehe) / teil
    cv2.fillPoly(gespeichert, [np.round(px).astype(np.int32)], 1)
    beste, index = 0.0, None
    for i, w in enumerate(werkzeuge):
        maske = np.zeros(klein, np.uint8)
        cv2.fillPoly(maske, [np.round(np.asarray(w.werkzeug.aussen, float).reshape(-1, 2) / teil).astype(np.int32)], 1)
        vereinigung = int(np.count_nonzero(maske | gespeichert))
        if vereinigung == 0:
            continue
        anteil = int(np.count_nonzero(maske & gespeichert)) / vereinigung
        if anteil > beste:
            beste, index = anteil, i
    return index if beste >= mindestens else None


def kontur_abweichung_mm(a: Kontur, b: Kontur) -> float:
    """Größter Abstand zwischen zwei Konturen in mm (in beide Richtungen gemessen, auf 0,5 mm abgetastet)."""
    pa, pb = kontur_abtasten(a), kontur_abtasten(b)

    def einseitig(punkte: np.ndarray, umriss: np.ndarray) -> float:
        poly = umriss.astype(np.float32).reshape(-1, 1, 2)
        return max(abs(cv2.pointPolygonTest(poly, (float(x), float(y)), True)) for x, y in punkte)

    return max(einseitig(pa, pb), einseitig(pb, pa))


# Weiterbearbeiten der Linienebene (Block 144)

def linie_wiederherstellen(v: Vorbereitet, eintrag: Eintrag, anker: tuple[float, float],
                           standard: WerkzeugEinstellungen) -> Linienebene | None:
    """Linienebene eines Eintrags beim Weiterbearbeiten wieder anlegen, am selben Anker wie das Profil der Tasche und
    vor dem Rechnen: Regler aus `linie.einstellungen` (Fehlendes aus `standard`), eine Hand-Kontur als Hand-Kontur
    (Pinselstand der Linienkorrektur, wie sie mit dem Foto geladen ist), die Achse in Pixeln. None ohne Linie."""
    if eintrag.linie is None:
        return None
    l = eintrag.linie
    teil = einstellungen_aus_herkunft(l.einstellungen, standard)
    korrektur = v.linienkorrektur()
    hand = None
    if l.hand:
        hand = Handkontur(anker, linie_im_foto(eintrag), korrektur.stand())
    teil.offset_mm = l.einzug_enthalten_mm             # der Einzug, den die Kontur enthält, gilt wieder
    sym = None
    if l.symmetrie is not None:
        a0_mm, a1_mm, seite_mm = l.symmetrie
        a0, a1 = mm_nach_px(np.array([a0_mm, a1_mm], dtype=float), v.erkennungsbild.shape[0])
        sym = Symmetrie(anker, (float(a0[0]), float(a0[1])), (float(a1[0]), float(a1[1])), seite_aus_mm(seite_mm))
    ebene = Linienebene(anker, teil, hand, sym)
    # die gespeicherte Linie als Bezug, falls der Anker neben das Werkzeug fällt (`pipeline._linien_neu_verankern`)
    ebene.zuletzt_px = np.round(mm_nach_px(kontur_abtasten(linie_im_foto(eintrag)),
                                           v.erkennungsbild.shape[0])).astype(np.int32).reshape(-1, 1, 2)
    v.linien.append(ebene)
    return ebene


def linie_abgleichen(v: Vorbereitet, w: WerkzeugErgebnis, eintrag: Eintrag, grenze_mm: float) -> float | None:
    """Nach dem Rechnen beim Weiterbearbeiten: Weicht die gerechnete Linie von Werkzeug `w` (Tasche) um mehr als
    `grenze_mm` von der gespeicherten ab oder fehlt sie, gilt die gespeicherte als Hand-Kontur der Linie (wie bei der
    Tasche; die gespeicherte enthält ihren Einzug schon und gilt so, samt Achse). Verglichen werden die fertigen
    Konturen. Liefert die Abweichung in mm (unendlich, wenn die Linie fehlt), wenn die Hand-Kontur gesetzt wurde, sonst
    None. Danach muss neu gerechnet werden."""
    ebene, l = w.linienebene, eintrag.linie
    if ebene is None or l is None or ebene.hand is not None:
        return None
    im_foto = linie_im_foto(eintrag)
    abweichung = float("inf") if w.linie is None else kontur_abweichung_mm(w.linie.kontur, im_foto)
    if abweichung <= grenze_mm:
        return None
    kontur = kontur_kopie(im_foto)
    if ebene.symmetrie is not None:
        kontur = symmetrisch_machen(kontur, ebene.symmetrie, v.erkennungsbild.shape[0]) or kontur
    ebene.hand = Handkontur(ebene.punkt, kontur, v.linienkorrektur().stand())
    return abweichung
