# SPDX-License-Identifier: GPL-3.0-or-later
"""Drucken für einen gewählten Drucker (Suite S35, S78 bis S80, Blöcke 71 und 72), ohne Qt.

- `fuer_drucker`: Einsatz für einen einfarbigen Drucker wie den MK3S ohne MMU (S80). Die Farbschicht im Taschenboden
  entfällt, weil die Böden auf verschiedenen Höhen liegen; zweifarbig gefüllte Schrift wird vertieft gedruckt, nur
  Schrift in einer Einlage bleibt zweifarbig (Block 135, `Einsatz.einlage_schrift_farbig`). Erhaben
  in der zweiten Farbe bleibt: der Körper wird einteilig (vereinigt) geschrieben, und die 3MF bekommt einen Farbwechsel
  M600 auf Höhe der Oberkante im Format von PrusaSlicer (`farbwechsel_einfuegen`).
- `bett_warnung`: Passt ein Einsatz oder eine Kachel nicht aufs Bett des Druckers (auch um 90° gedreht),
  ein Text mit dem Vorschlag einer Teilung auf einer Rasterlinie ohne Tasche (S35). Geteilt wird im Slicer, die Datei
  wird trotzdem geschrieben.
- `objekte_schreiben`: eine 3MF mit getrennten Objekten (S79); zweifarbige Objekte bestehen aus ihren Teilen
  „Grundkörper“ und „Farbe“ wie in `gridfinity.dreimf_zweifarbig`. Die Objekte liegen nebeneinander in einer Reihe,
  Anordnen und Verteilen auf Platten macht der Slicer. Für Bambu Studio mit zwei Filamenten hält die Reihe das
  Rechteck des Reinigungsturms frei, soweit das geht (S94, `anordnung`, `turm_warnung`).
- `schnelldruck`: „Drucken …“ schreibt nach `<Hauptordner>/Druckauftraege/Schnelldruck/<Name>_<Datum>.3mf`, ohne
  Stückliste (S79).
- `im_slicer_oeffnen`: startet den Slicer des Druckers mit der Datei und wartet nicht (S78). Der Aufruf geht über
  `starten`, in Tests ersetzt durch eine Attrappe; ebenso `ordner_starten` für den Ordner im Explorer. Mit
  `nacheinander` startet er je Datei einmal (Bin, dann Einlagen, S102).
- Einlagen und Labels (S99, S101, S102, Block 131): eigene Datei `<name>_einlagen.<format>` neben dem Bin
  (`einlagen_pfad`), weil kein Slicer eine fremde 3MF auf zwei Platten verteilt (Prüfung in `netzdatei`). Die Körper
  kommen aus `einlage.einlagen_objekte`; ohne Einlagen und Labels bleibt alles wie bisher.

Seit Block 84 kommen Einsätze aus dem Netzkern (`netzkern.einsatz_netz`); `objekte_schreiben` schreibt Netze und
build123d-Körper (Kacheln) über `netzdatei`.

Farbwechsel (Block 71): Das Format stammt aus dem Quelltext von PrusaSlicer (`3mf_legacy.cpp`, Lesen und Schreiben
von `Metadata/Prusa_Slicer_custom_gcode_per_print_z.xml`; `CustomGCode::Type::ColorChange` ist 0). `print_z` ist die
Oberseite der ersten Schicht in der neuen Farbe, gemessen ab der Unterseite des Objekts auf dem Bett. Angenommen sind
0,2 mm Schichthöhe, auch für die erste Schicht (Profile „0.20mm“ des MK3S): Die Oberkante wird auf das Raster von
0,2 mm aufgerundet (bis zu einer Viertelschicht darüber gilt als darauf), der Wechsel kommt eine Schicht darüber.
Der Wechsel gilt für die ganze Platte: Mit Stapellippe druckt auch die Lippe in der zweiten Farbe, erhabene Schrift
auf Taschen-, Zonen- oder Formböden bleibt in der Grundfarbe. Ob PrusaSlicer den Wechsel aus einer 3MF ohne eigene
Projektdaten übernimmt, prüft B17 am Gerät.

Druckpause für eingedruckte Magnete (Block 146, S30a): Typ 1 (`CustomGCode::Type::PausePrint`, PrusaSlicer
`CustomGCode.hpp`, gleiche Zählung in Bambu Studio), gcode M601, Text in `extra`, in derselben Datei wie ein
Farbwechsel. `print_z` ist wie beim Farbwechsel die Oberseite der ersten Schicht nach der Pause, also der ersten
Deckschicht über dem Hohlraum (`pause_print_z`). PrusaSlicer (Tag version_2.9.4, `3mf.cpp`
`_extract_custom_gcode_per_print_z_from_archive`) liest die Datei immer; `Plater::priv::load_files` übernimmt die
Einträge aber nur mit `load_config`, also bei „Projekt öffnen“, nicht bei „Importieren“ oder Ziehen ohne
Konfiguration. Bambu Studio (Tag v02.09.02.62, `bbs_3mf.cpp`, `_load_model_from_file`) liest
`Metadata/custom_gcode_per_layer.xml` nur, wenn `Application` mit „BambuStudio-“ beginnt; Dateien der Suite bekommen
die Pause deshalb nicht in die Datei, der Hinweis (`pause_text`) nennt die Höhe zum Setzen von Hand.
"""

from __future__ import annotations

import datetime as dt
import math
import os
import subprocess
import zipfile
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import ablage as ab
from . import einsatzmodell as em
from . import gridmass as gm
from . import sprache
from .drucker import SLICER_BAMBU, Drucker
from .sprache import tx

SCHICHT_MM = gm.SCHICHT_MM           # angenommene Schichthöhe für Farbwechsel und Pause
PAUSE_TYP = 1                        # CustomGCode::Type::PausePrint
PAUSE_GCODE = "M601"
FARBWECHSEL_DATEI = "Metadata/Prusa_Slicer_custom_gcode_per_print_z.xml"
FARBE_ZWEITE_HEX = "#E88A2B"         # Anzeigefarbe der zweiten Farbe wie `gridfinity.FARBE_ZWEITE`
SCHNELLDRUCK = "Schnelldruck"
SCHNELLDRUCK_STAMM = "Druck"        # Dateistamm ohne Teilenamen; bleibt in jeder Sprache deutsch
DRUCKAUFTRAEGE = "Druckauftraege"    # wie `stueckliste.ORDNER`
OBJEKT_ABSTAND_MM = 10.0             # Abstand der Objekte in der Reihe
TURM_ABSTAND_MM = 10.0               # S94: so viel Luft bleibt zwischen Objekten und dem Turmrechteck
RAND_ZUR_TASCHE_MM = 1.0             # so nah darf eine Teilungslinie an eine Öffnung heran


# Einfarbiger Drucker (S80)

def schrift_im_bin(einsatz: em.Einsatz, eintraege) -> bool:
    """Steht Schrift im Bin selbst, nicht nur in Einlagen (Block 135)? Ohne `eintraege` oder bei einem Fehler: ja (der
    Hinweis zur vertieften Schrift kommt dann wie vor Block 135)."""
    if eintraege is None or not einsatz.boden_einlage:
        return True
    try:
        e = em.bauform(einsatz)
        liste, _ = em.taschen(e, eintraege)
        stufen = em.stufen(e, liste)
        mulden = em.mulden_aufloesen(e, liste)
        schilder = [x for x in em.beschriftungen_aufloesen(e, liste, stufen, mulden) if x.ebene_mm is not None]
        drin = em.schrift_im_farbboden(e, schilder, liste, stufen, mulden)
        return any(x.id not in drin for x in schilder)
    except Exception:                                   # noqa: BLE001 – lieber ein Hinweis zu viel
        return True


def fuer_drucker(einsatz: em.Einsatz, drucker: Drucker, eintraege=None) -> tuple[em.Einsatz, list[str]]:
    """Einsatz so, wie ihn der Drucker drucken kann, und Hinweise dazu. Zweifarbige Drucker bekommen ihn unverändert;
    der gespeicherte Einsatz wird nie geändert. `eintraege` (Block 135): damit der Hinweis zur vertieften Schrift nur
    kommt, wenn Schrift außerhalb der Einlagen betroffen ist."""
    if drucker.zweifarbig:
        return einsatz, []
    neu, hinweise = einsatz, []
    if einsatz.boden_farbig:
        neu = replace(neu, boden_farbig=False)
        hinweise.append(tx("druckauftrag.hinweis.einfarbig_boden", drucker=drucker.anzeige))
    if einsatz.schrift == em.SCHRIFT_ZWEIFARBIG and not einsatz.label_separat:
        # mit „Label separat“ steht keine Schrift im Bin, das Label bekommt einen Farbwechsel (S101)
        # unter 0,6 mm sähe man die Schrift nicht (Vorgabe zweifarbig ist 0,2 mm); Block 93
        # Schrift in einer Einlage bleibt zweifarbig (Block 135, S99: der Nutzer entscheidet, die Einlagen-Datei
        # kann auf einem anderen Drucker laufen; Hinweis in `einlagen_fuer_drucker`)
        neu = replace(neu, schrift=em.SCHRIFT_VERTIEFT,
                      schrift_tiefe_mm=max(einsatz.schrift_tiefe_mm, em.SCHRIFT_TIEFE_ALT_MM),
                      einlage_schrift_farbig=em.einlage_schrift_farbig(einsatz))
        if schrift_im_bin(einsatz, eintraege):
            hinweise.append(tx("druckauftrag.hinweis.einfarbig_schrift", drucker=drucker.anzeige))
    return neu, hinweise


def farbwechsel_noetig(einsatz: em.Einsatz, drucker: Drucker) -> bool:
    """Braucht der Einsatz auf diesem Drucker einen Farbwechsel M600 (erhaben in der zweiten Farbe, einfarbig)?"""
    return not drucker.zweifarbig and einsatz.erhaben and einsatz.schrift_farbig


def farbwechsel_hoehe(oberkante_mm: float, unten_mm: float = 0.0, schicht_mm: float = SCHICHT_MM) -> float:
    """`print_z` des Farbwechsels: Oberseite der ersten Schicht über der Oberkante, ab der Unterseite des Objekts.
    Die Oberkante wird auf das Schichtraster aufgerundet (bis eine Viertelschicht darüber gilt als darauf)."""
    h = oberkante_mm - unten_mm
    n = math.ceil(h / schicht_mm - 0.25)
    return round((n + 1) * schicht_mm, 3)


def farbwechsel_xml(print_z: float | None, farbe: str = FARBE_ZWEITE_HEX, pausen=()) -> str:
    """Inhalt von `Metadata/Prusa_Slicer_custom_gcode_per_print_z.xml` mit einem Farbwechsel (Typ 0, M600) für einen
    Drucker mit einem Extruder. `gcode` steht für PrusaSlicer bis 2.2 dabei, die `type` noch nicht kennen.
    `pausen` (Block 146): dazu Druckpausen (Typ 1, M601) als (print_z, Text); ohne Farbwechsel `print_z` None. Die
    Einträge nach der Höhe sortiert."""
    from xml.sax.saxutils import quoteattr
    codes = []
    if print_z is not None:
        codes.append((print_z, f'<code print_z="{print_z:g}" type="0" extruder="1" color="{farbe}" extra="" '
                               f'gcode="M600"/>'))
    for z, text in pausen:
        codes.append((z, f'<code print_z="{z:g}" type="{PAUSE_TYP}" extruder="1" color="" extra={quoteattr(text)} '
                         f'gcode="{PAUSE_GCODE}"/>'))
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<custom_gcodes_per_print_z bed_idx="0">\n'
            + "".join(c + "\n" for _z, c in sorted(codes, key=lambda c: c[0]))
            + '<mode value="SingleExtruder"/>\n'
            '</custom_gcodes_per_print_z>\n')


def farbwechsel_einfuegen(pfad: Path, print_z: float | None, pausen=()) -> None:
    """Farbwechsel und Pausen (Block 146, (print_z, Text)) in eine fertige 3MF schreiben (ZIP, angehängt)."""
    if print_z is None and not pausen:
        return
    with zipfile.ZipFile(pfad, "a", compression=zipfile.ZIP_DEFLATED) as z:
        if FARBWECHSEL_DATEI in z.namelist():
            raise ValueError("Die 3MF enthält schon Farbwechsel")
        z.writestr(FARBWECHSEL_DATEI, farbwechsel_xml(print_z, pausen=pausen))


# Druckpause für eingedruckte Magnete (Block 146, S30a)

def pause_print_z(loecher: gm.Loecher | None, unten_mm: float = 0.0, schicht_mm: float = SCHICHT_MM) -> float | None:
    """`print_z` der Pause ab der Unterseite des Objekts: Oberseite der ersten Deckschicht über dem Hohlraum
    (`gridmass.pause_hoehe_mm` plus eine Schicht), wie `farbwechsel_hoehe`. None ohne eingedruckte Magnete."""
    oben = gm.pause_hoehe_mm(loecher)
    if oben is None:
        return None
    return round(gm.auf_schicht(oben - unten_mm, schicht_mm) + schicht_mm, 3)


def pause_meldung() -> str:
    """Text der Pause im Slicer (`extra`): was der Drucker in der Pause anzeigt."""
    return tx("druckauftrag.pause.meldung")


def pause_text(drucker: Drucker | None, print_z: float) -> str:
    """Hinweis zur Pause für Exportdialog und Druckauftrag: Höhe der Schicht, vor der pausiert wird, und Oberkante
    des Hohlraums. PrusaSlicer: steht in der Datei (wirkt beim Öffnen als Projekt); Bambu Studio: von Hand setzen.
    Ohne Drucker nur die Höhe."""
    werte = {"hoehe": em_zahl(print_z), "oberkante": em_zahl(round(print_z - SCHICHT_MM, 3))}
    if drucker is None:
        return tx("druckauftrag.pause.hinweis", **werte)
    if farbwechsel_in_datei(drucker):
        return tx("druckauftrag.pause.prusa", **werte)
    return tx("druckauftrag.pause.bambu", **werte)


def pausen_lesen(pfad: Path) -> list[tuple[float, str]]:
    """Pausen (print_z, Text) einer 3MF (für Tests und Meldungen)."""
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(pfad) as z:
        if FARBWECHSEL_DATEI not in z.namelist():
            return []
        wurzel = ET.fromstring(z.read(FARBWECHSEL_DATEI))
    return [(float(c.get("print_z")), c.get("extra") or "") for c in wurzel.iter("code")
            if c.get("type") == str(PAUSE_TYP)]


def farbwechsel_in_datei(drucker: Drucker) -> bool:
    """Steht der Farbwechsel in der 3MF? Nur für PrusaSlicer: Bambu Studio liest die Datei von PrusaSlicer bei fremden
    3MF nicht (Block 121), dort setzt der Nutzer den Filamentwechsel von Hand."""
    from .netzdatei import fuer_bambu
    return not fuer_bambu(drucker.slicer)


def farbwechsel_text(drucker: Drucker, print_z: float | None = None) -> str:
    """Hinweis zum Farbwechsel für diesen Drucker; mit `print_z` die Höhe, sonst „auf Höhe der Oberkante“."""
    wo = tx("druckauftrag.hinweis.wo_oberkante")
    if print_z is not None:
        wo = tx("druckauftrag.hinweis.wo_hoehe", hoehe=em_zahl(print_z))
    if farbwechsel_in_datei(drucker):
        return tx("druckauftrag.hinweis.farbwechsel_m600", wo=wo)
    return tx("druckauftrag.hinweis.farbwechsel_bambu", wo=wo)


def farbwechsel_fuer_drucker(pfad: Path, print_z: float | None, drucker: Drucker | None, pausen=()) -> None:
    """Farbwechsel und Druckpausen (Block 146, `pausen_fuer`) in die 3MF schreiben, wenn es sie gibt und der Slicer
    des Druckers sie liest; ohne Drucker wie für PrusaSlicer (die Datei ohne Slicer ist dessen Format)."""
    if drucker is not None and not farbwechsel_in_datei(drucker):
        return
    farbwechsel_einfuegen(pfad, print_z, pausen)


def farbwechsel_lesen(pfad: Path) -> list[float]:
    """`print_z` aller Farbwechsel M600 einer 3MF (für Tests und Meldungen); Pausen (Block 146) zählen nicht."""
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(pfad) as z:
        if FARBWECHSEL_DATEI not in z.namelist():
            return []
        wurzel = ET.fromstring(z.read(FARBWECHSEL_DATEI))
    return [float(c.get("print_z")) for c in wurzel.iter("code")
            if c.get("type") == "0" or (c.get("type") is None and c.get("gcode") == "M600")]


# Objekte und 3MF (S78, S79)

@dataclass
class Objekt:
    """Ein Objekt der 3MF: ein Teil (einfarbig) oder mehrere (Name, Körper, Anzeigefarbe RGBA oder None)."""
    name: str
    teile: list[tuple[str, object, tuple | None]]
    farbwechsel_mm: float | None = None          # braucht einen Farbwechsel auf dieser Höhe (ab Unterseite)
    art: str | None = None                       # ART_EINLAGE oder ART_LABEL (Block 131), sonst None
    # Block 135: zweifarbige Einlage als ein Körper mit vertiefter Schrift (für STL, die keine Teile kennt)
    einfarbig_teil: object = None
    pause_mm: float | None = None                # Block 146: Druckpause (print_z ab Unterseite) für Magnete

    @property
    def zweifarbig(self) -> bool:
        """Braucht das Objekt zwei Filamente? Ein Teil kann als vierten Wert sein Filament tragen
        (`netzdatei.teil_filament`), sonst gilt: erstes Teil 1, weitere 2."""
        from .netzdatei import teil_filament
        return len({teil_filament(t, i) for i, t in enumerate(self.teile, start=1)}) > 1


@dataclass
class EinsatzDruck:
    """Ergebnis von `einsatz_objekt`: das Objekt, der Körper (`einsatz.EinsatzKoerper`) und die Hinweise."""
    objekt: Objekt
    koerper: object
    hinweise: list[str] = field(default_factory=list)
    turm_hinweis: str | None = None              # Hinweis zum Reinigungsturm (S94), steht auch in `hinweise`


def objekt_aus_koerper(k, einsatz: em.Einsatz, drucker: Drucker, name: str) -> tuple[Objekt, list[str]]:
    """Objekt der 3MF aus einem gebauten Einsatz (`einsatz` schon nach `fuer_drucker`). Zweifarbig mit seinen Teilen;
    auf einem einfarbigen Drucker mit erhabener Schrift in der zweiten Farbe einteilig mit Farbwechsel."""
    from . import gridfinity as g
    hinweise: list[str] = []
    if drucker.zweifarbig and k.farbe is not None:
        objekt = Objekt(name, [(g.TEIL_GRUND, k.grund, g.FARBE_GRUND), (g.TEIL_FARBE, k.farbe, g.FARBE_ZWEITE)])
        pause_dazu(objekt, k, drucker, hinweise)
        return objekt, hinweise
    objekt = Objekt(name, [(name, k.teil, None)])
    pause_dazu(objekt, k, drucker, hinweise)
    if farbwechsel_noetig(einsatz, drucker):
        oben = [x for x in k.beschriftungen if x.oberflaeche and any(x.auf_ebene)]
        if not oben:
            hinweise.append(tx("druckauftrag.hinweis.keine_schrift_oben"))
            return objekt, hinweise
        unten = k.teil.bounding_box().min.Z
        objekt.farbwechsel_mm = farbwechsel_hoehe(k.schale.oberkante_mm, unten)
        hinweise.append(farbwechsel_text(drucker, objekt.farbwechsel_mm))
        if k.schale.lippe:
            hinweise.append(tx("druckauftrag.hinweis.lippe_zweite_farbe"))
        if any(x.ebene_mm is not None and not x.oberflaeche for x in k.beschriftungen):
            hinweise.append(tx("druckauftrag.hinweis.schrift_grundfarbe"))
    return objekt, hinweise


def pause_dazu(objekt: Objekt, k, drucker: Drucker, hinweise: list[str]) -> None:
    """Druckpause für eingedruckte Magnete (Block 146) am Objekt eintragen und den Hinweis anhängen."""
    schale = getattr(k, "schale", None)
    if schale is None or gm.pause_hoehe_mm(schale.loecher) is None:
        return
    unten = k.teil.bounding_box().min.Z
    objekt.pause_mm = pause_print_z(schale.loecher, unten)
    hinweise.append(pause_text(drucker, objekt.pause_mm))


def em_zahl(wert: float) -> str:
    """„21,2“: Zahl für die Anzeige mit dem Dezimalzeichen der Sprache, ohne unnötige Nullen."""
    return f"{wert:g}".replace(".", sprache.dezimalzeichen())


def einsatz_objekt(einsatz: em.Einsatz, eintraege, drucker: Drucker, name: str) -> EinsatzDruck:
    """Einsatz für den Drucker bauen: Objekt der 3MF samt Körper und Hinweisen (S80). Seit Block 84 aus dem Netzkern
    (`netzkern.einsatz_netz`), das B-Rep braucht nur STEP."""
    from .netzkern import einsatz_netz
    e, hinweise = fuer_drucker(einsatz, drucker, eintraege)
    # mit Einlagen und Labels gleich mitgebaut, damit `einlagen_objekte` den Körper wiederverwendet (Block 131)
    k = einsatz_netz(e, eintraege, farben=True if drucker.zweifarbig else False, einlagen=hat_einlagen(e, eintraege))
    objekt, mehr = objekt_aus_koerper(k, e, drucker, name)
    return EinsatzDruck(objekt, k, hinweise + mehr + list(k.warnungen))


# Reinigungsturm (S94, Block 127)
#
# Bambu Studio liest bei einer fremden 3MF (ohne `project_settings.config`) zwar die Lage der Objekte, schiebt sie
# aber beim Laden als Gruppe in die Plattenmitte: `Plater::priv::load_files` ruft für `type_3mf && !is_project_file`
# `Model::center_instances_around_point(bed_center)` auf (src/slic3r/GUI/Plater.cpp, Tag v02.09.02.62; gemessen
# wird der Rahmen aller druckenden Teile). `is_project_file` wird nur mit geladenen Projekt-Einstellungen wahr, also
# nie für Dateien der Suite, auch nicht mit `model_settings.config`. Eine Ecke des Betts lässt sich deshalb nicht
# vorgeben. Die Anordnung legt die Mitte der Gruppe selbst auf (0, 0); dann verschiebt Bambu Studio nichts, und die
# Lage zur Plattenmitte ist bekannt. Das Turmrechteck (`Drucker.turm_mm`) ist ebenfalls ab Plattenmitte gemessen.
# Frei machen lässt sich der Turm nur, indem die Gruppe anders geformt wird: als Reihe entlang x oder y und um 90°
# gedreht (Drehung im Druckauftrag der 3MF, die Bambu Studio übernimmt). Den Turm selbst stellt Bambu Studio an die
# Standardlage aus dem Maschinenprofil (`default_wipe_tower_pos`), weil es `wipe_tower_x/y` fremder Dateien nicht liest.

TURM_FREI = "frei"                   # Turmrechteck samt Abstand frei, Gruppe auf der Platte
TURM_VERSCHIEBEN = "verschieben"     # mittig nicht frei, auf der Platte gäbe es aber eine Lage daneben
TURM_KEIN_PLATZ = "kein_platz"       # auch frei verschoben passt die Gruppe nicht neben das Rechteck


@dataclass
class Anordnung:
    """Lage je Objekt (dx, dy, gedreht) für `netzdatei.dreimf_schreiben` und das Ergebnis für den Turm."""
    lagen: list[tuple[float, float, bool]]
    turm: str = TURM_FREI

    @property
    def frei(self) -> bool:
        return self.turm == TURM_FREI


def turm_fuer(objekte: list[Objekt], drucker: Drucker | None) -> tuple[float, float, float, float] | None:
    """Turmrechteck, das die 3MF frei halten soll: nur für Bambu Studio, nur mit Rechteck beim Drucker und nur, wenn
    ein Objekt zwei Filamente braucht (sonst baut Bambu Studio keinen Turm)."""
    if drucker is None or drucker.slicer != SLICER_BAMBU or drucker.turm_mm is None:
        return None
    return drucker.turm_mm if any(o.zweifarbig for o in objekte) else None


def _rahmen_2d(objekt: Objekt) -> tuple[float, float, float, float]:
    from . import netzdatei as nd
    rahmen = [nd.rahmen(t[1]) for t in objekt.teile]
    return (float(min(r[0][0] for r in rahmen)), float(min(r[0][1] for r in rahmen)),
            float(max(r[1][0] for r in rahmen)), float(max(r[1][1] for r in rahmen)))


def _gedreht(r: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """Rahmen nach 90° gegen den Uhrzeigersinn um den Ursprung: (x, y) wird (−y, x), wie `netzdatei._lage`."""
    x0, y0, x1, y1 = r
    return -y1, x0, -y0, x1


def _reihe(rahmen: list[tuple[float, float, float, float]], achse: int) -> list[tuple[float, float]]:
    """Verschiebungen für eine Reihe entlang x (achse 0) oder y (1), Abstand `OBJEKT_ABSTAND_MM`, Unterkante bzw.
    linke Kante bei 0."""
    lagen = []
    lauf = 0.0
    for x0, y0, x1, y1 in rahmen:
        if achse == 0:
            lagen.append((lauf - x0, -y0))
            lauf += (x1 - x0) + OBJEKT_ABSTAND_MM
        else:
            lagen.append((-x0, lauf - y0))
            lauf += (y1 - y0) + OBJEKT_ABSTAND_MM
    return lagen


def _ueberlappt(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def _sperre(turm: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x, y, b, t = turm
    return x - TURM_ABSTAND_MM, y - TURM_ABSTAND_MM, x + b + TURM_ABSTAND_MM, y + t + TURM_ABSTAND_MM


def _platz_daneben(breite: float, tiefe: float, sperre, bereich: tuple[float, float, float, float]) -> bool:
    """Passt ein Rahmen breite × tiefe irgendwo in den erreichbaren Bereich (ab Plattenmitte), ohne die Sperre zu
    berühren? Links, rechts, vor oder hinter der Sperre, je über den ganzen Bereich."""
    bx0, by0, bx1, by1 = bereich
    if breite > bx1 - bx0 + 1e-6 or tiefe > by1 - by0 + 1e-6:
        return False
    x0, y0, x1, y1 = max(sperre[0], bx0), max(sperre[1], by0), min(sperre[2], bx1), min(sperre[3], by1)
    if x0 >= x1 or y0 >= y1:
        return True                                  # die Sperre liegt nicht im Bereich
    return (x0 - bx0 >= breite - 1e-6 or bx1 - x1 >= breite - 1e-6
            or y0 - by0 >= tiefe - 1e-6 or by1 - y1 >= tiefe - 1e-6)


def _reihen_umbrechen(rahmen: list[tuple[float, float, float, float]], zeile_mm: float) -> list[tuple[float, float]]:
    """Wie `_reihe` entlang x, aber eine neue Reihe dahinter, sobald die nächste Breite über `zeile_mm` hinausginge
    (Einlagen und Labels, Block 131); Abstand `OBJEKT_ABSTAND_MM` auch zwischen den Reihen."""
    lagen = []
    x = y = tiefe = 0.0
    for x0, y0, x1, y1 in rahmen:
        b, t = x1 - x0, y1 - y0
        if x > 0 and x + b > zeile_mm + 1e-6:
            x, y, tiefe = 0.0, y + tiefe + OBJEKT_ABSTAND_MM, 0.0
        lagen.append((x - x0, y - y0))
        x += b + OBJEKT_ABSTAND_MM
        tiefe = max(tiefe, t)
    return lagen


def anordnung(objekte: list[Objekt], turm: tuple[float, float, float, float] | None = None,
              bereich: tuple[float, float, float, float] | None = None,
              zeile_mm: float | None = None) -> Anordnung:
    """Lage je Objekt und Ergebnis für den Reinigungsturm. Ohne Turm die bisherige Reihe entlang x ab (0, 0), ohne
    Drehung. Mit Turm liegt die Mitte der Gruppe auf der Plattenmitte (0, 0, siehe oben). Versucht werden die Reihe
    entlang x, die entlang y und beide mit allen Objekten um 90° gedreht; die erste, die zentriert im erreichbaren
    Bereich liegt (`bereich`, (x0, y0, x1, y1) ab Plattenmitte, `Drucker.bereich_mm`; None: ohne Prüfung) und das
    Turmrechteck samt `TURM_ABSTAND_MM` frei lässt, gilt. Passt keine, bleibt die Reihe entlang x, und das Ergebnis
    sagt, ob die Gruppe im Bereich irgendwo neben dem Turm Platz hätte (`TURM_VERSCHIEBEN`) oder nicht
    (`TURM_KEIN_PLATZ`). `zeile_mm`: Reihen höchstens so breit, danach die nächste dahinter
    (`_reihen_umbrechen`); mit Turm werden zuerst solche Reihen versucht (volle Breite, dann neben dem Turm), passt
    keine, gilt die erste."""
    rahmen = [_rahmen_2d(o) for o in objekte]
    if turm is None:
        lagen = _reihe(rahmen, 0) if zeile_mm is None else _reihen_umbrechen(rahmen, zeile_mm)
        return Anordnung([(dx, dy, False) for dx, dy in lagen])
    sperre = _sperre(turm)
    erste = None
    platz = False
    kandidaten = []
    if zeile_mm is not None:                         # Einlagen: zuerst in Reihen, ganz breit oder neben dem Turm
        for breite in (zeile_mm, zeile_mm - turm[2] - 2 * TURM_ABSTAND_MM):
            if breite > 0:
                kandidaten.append((False, _reihen_umbrechen(rahmen, breite)))
    kandidaten += [(drehen, _reihe([_gedreht(x) for x in rahmen] if drehen else rahmen, achse))
                   for drehen in (False, True) for achse in (0, 1)]
    for drehen, lagen in kandidaten:
        r = [_gedreht(x) for x in rahmen] if drehen else rahmen
        flaechen = [(x0 + dx, y0 + dy, x1 + dx, y1 + dy) for (x0, y0, x1, y1), (dx, dy) in zip(r, lagen)]
        gx0, gy0 = min(f[0] for f in flaechen), min(f[1] for f in flaechen)
        gx1, gy1 = max(f[2] for f in flaechen), max(f[3] for f in flaechen)
        mx, my = (gx0 + gx1) / 2, (gy0 + gy1) / 2
        lagen3 = [(dx - mx, dy - my, drehen) for dx, dy in lagen]
        if erste is None:
            erste = lagen3
        hb, ht = (gx1 - gx0) / 2, (gy1 - gy0) / 2          # zentriert: halbe Breite und Tiefe um (0, 0)
        if bereich is not None and not (-hb >= bereich[0] - 1e-6 and hb <= bereich[2] + 1e-6
                                        and -ht >= bereich[1] - 1e-6 and ht <= bereich[3] + 1e-6):
            continue
        if not any(_ueberlappt((f[0] - mx, f[1] - my, f[2] - mx, f[3] - my), sperre) for f in flaechen):
            return Anordnung(lagen3)
        if bereich is None or _platz_daneben(gx1 - gx0, gy1 - gy0, sperre, bereich):
            platz = True
    return Anordnung(erste, TURM_VERSCHIEBEN if platz else TURM_KEIN_PLATZ)


def turm_text(anordnung_: Anordnung, objekte: list[Objekt]) -> str | None:
    """Hinweis zum Reinigungsturm (S94): bei einem Objekt über „den Bin“, bei mehreren über „die Teile“."""
    if anordnung_.frei:
        return None
    teile = "_teile" if len(objekte) > 1 else ""
    if anordnung_.turm == TURM_VERSCHIEBEN:
        return tx(f"druckauftrag.hinweis.turm_verschieben{teile}")
    return tx(f"druckauftrag.hinweis.turm_kein_platz{teile}")


def turm_warnung(objekte: list[Objekt], drucker: Drucker | None) -> str | None:
    """Hinweis, wenn die Objekte auf der Platte von Bambu Studio das Turmrechteck des Druckers berühren (S94)."""
    turm = turm_fuer(objekte, drucker)
    if turm is None:
        return None
    return turm_text(anordnung(objekte, turm, drucker.bereich_mm), objekte)


def objekte_schreiben(objekte: list[Objekt], pfad: Path, farbwechsel_mm: float | None = None,
                      slicer: str | None = None, turm: tuple[float, float, float, float] | None = None,
                      bereich: tuple[float, float, float, float] | None = None,
                      zeile_mm: float | None = None) -> Anordnung:
    """3MF mit getrennten Objekten, nebeneinander in einer Reihe (je ein Druckauftrag, build item). Ein Objekt aus
    mehreren Teilen wird ein Objekt mit Komponenten, wie in `gridfinity.dreimf_zweifarbig`. `farbwechsel_mm`: dazu
    ein Farbwechsel M600 im Format von PrusaSlicer (nicht für Bambu Studio, `farbwechsel_in_datei`). Die Teile
    dürfen Netze (`netzkern.NetzTeil`) oder build123d-Körper sein (`netzdatei`). `slicer` = `drucker.slicer`: für
    Bambu Studio die Variante mit Filament je Teil (Block 121, `netzdatei._dreimf_bambu`). `turm` (`turm_fuer`) und
    `bereich` (`Drucker.bereich_mm`): Rechteck des Reinigungsturms, das frei bleiben soll (S94, `anordnung`); None:
    Reihe ab (0, 0) wie bisher; `zeile_mm` bricht sie in mehrere Reihen um (`anordnung`). Liefert die Anordnung (für
    `turm_text`)."""
    from . import netzdatei as nd
    if not objekte:
        raise ValueError("Nichts zu schreiben")
    pfad = Path(pfad)
    eintraege = []
    lage = anordnung(objekte, turm, bereich, zeile_mm)
    for objekt, l in zip(objekte, lage.lagen):
        teile = list(objekt.teile)
        if len(teile) == 1:                          # Farbe und Filament bleiben (Einlage in Filament 2, Block 131)
            teile = [(objekt.name, *teile[0][1:])]
        eintraege.append((objekt.name, teile, l))
    nd.dreimf_schreiben(eintraege, pfad, slicer)
    if not nd.fuer_bambu(slicer):          # Bambu Studio liest beides bei fremden 3MF nicht (Block 121, 146)
        farbwechsel_einfuegen(pfad, farbwechsel_mm, pausen_fuer(objekte))
    return lage


def pausen_fuer(objekte: list[Objekt]) -> list[tuple[float, str]]:
    """Druckpausen aller Objekte einer Platte (Block 146): je Höhe eine; eine Pause hält die ganze Platte an."""
    return [(z, pause_meldung()) for z in sorted({o.pause_mm for o in objekte if o.pause_mm is not None})]


def objekte_fuer_drucker(objekte: list[Objekt], pfad: Path, drucker: Drucker,
                         farbwechsel_mm: float | None = None, umbrechen: bool = False) -> str | None:
    """3MF für den Drucker schreiben (`objekte_schreiben` mit Turm und Platte des Druckers); liefert den Hinweis zum
    Reinigungsturm oder None. Die Datei entsteht auch mit Hinweis (S94). `umbrechen`: ohne Turm in Reihen so breit
    wie der Bereich der Düsen (Einlagen und Labels)."""
    bereich = drucker.bereich_mm
    lage = objekte_schreiben(objekte, pfad, farbwechsel_mm, drucker.slicer, turm_fuer(objekte, drucker),
                             bereich, bereich[2] - bereich[0] if umbrechen else None)
    return turm_text(lage, objekte)


def farbwechsel_fuer(objekte: list[Objekt]) -> tuple[float | None, list[str]]:
    """Ein gemeinsamer Farbwechsel für alle Objekte einer Platte und Hinweise. Der Wechsel gilt in PrusaSlicer für die
    ganze Platte; brauchen Objekte verschiedene Höhen, gibt es keinen (die Schrift bleibt in der Grundfarbe)."""
    hoehen = sorted({o.farbwechsel_mm for o in objekte if o.farbwechsel_mm is not None})
    if not hoehen:
        return None, []
    if len(hoehen) > 1:
        return None, [tx("druckauftrag.hinweis.hoehen_verschieden", hoehen=tx("befunde.trenner").join(em_zahl(h) for h in hoehen))]
    z = hoehen[0]
    hinweise = []
    hoeher = [o.name for o in objekte if o.farbwechsel_mm is None and _hoehe(o) > z - SCHICHT_MM + 1e-6]
    if hoeher:
        hinweise.append(tx("druckauftrag.hinweis.ab_hoehe", hoehe=em_zahl(z), objekte=tx("befunde.trenner").join(hoeher)))
    return z, hinweise


def _hoehe(objekt: Objekt) -> float:
    from . import netzdatei as nd
    rahmen = [nd.rahmen(t[1]) for t in objekt.teile]
    return max(r[1][2] for r in rahmen) - min(r[0][2] for r in rahmen)


def einsatz_3mf_schreiben(einsatz: em.Einsatz, eintraege, drucker: Drucker, name: str, pfad: Path) -> EinsatzDruck:
    """Ein Einsatz als 3MF für den Drucker (Druckauftrag, Export): zweifarbig mit zwei Teilen, einfarbig einteilig,
    mit Farbwechsel, wenn nötig."""
    d = einsatz_objekt(einsatz, eintraege, drucker, name)
    d.turm_hinweis = objekte_fuer_drucker([d.objekt], pfad, drucker, d.objekt.farbwechsel_mm)
    if d.turm_hinweis:
        d.hinweise.append(d.turm_hinweis)            # die Datei ist trotzdem geschrieben (S94)
    return d


# Einlagen und Labels (S99, S101, S102, Block 131)
#
# Die Körper baut `einlage.einlagen_objekte(einsatz, eintraege, zweifarbig, koerper, brep)` (Spur A): je Einlage und
# Label ein `Objekt` in Drucklage mit `art`. Dort fällt auch die Entscheidung über die Teile: auf einem zweifarbigen
# Drucker das Label als Platte (`TEIL_GRUND`) und Schrift (`TEIL_FARBE`), sonst ein vereinigtes Teil mit
# `farbwechsel_mm` auf Höhe der Platte. Hier kommt nur das Filament je Teil dazu (`einlagen_fuer_drucker`): Einlage
# ganz in Filament 2 (sie ist die Farbschicht), beim Label die Schrift in 2, alles andere in 1; auf einem einfarbigen
# Drucker alles in 1. In Bambu Studio ist das ein Druck ohne Handgriff (Filament je Teil in `model_settings.config`);
# PrusaSlicer verwirft die Filamentnummer fremder 3MF, dort weist man Einlagen und Schrift im Slicer dem zweiten
# Extruder zu, das sagt ein Hinweis. Der Farbwechsel des einfarbigen Drucks steht für PrusaSlicer in der 3MF
# (`farbwechsel_in_datei`) und gilt für die ganze Platte: Einlagen neben Labels drucken dann in der Farbe vor dem
# Wechsel, auch das sagt ein Hinweis. Der Bin wird mit `einlagen=True` gebaut und als `koerper` weitergegeben.
# Gerufen wird mit dem Einsatz nach `fuer_drucker`, damit Vertiefung und Einlage zusammenpassen; für STEP und die
# Dateiliste im Export-Dialog mit dem gespeicherten Einsatz.
# Ausnahme (Block 135): Eine zweifarbige Einlage (Schrift in der Einlage, „zweifarbig gefüllt“) hat ihr Filament je
# Teil fest, auf jedem Drucker: Einlage 2, Schrift 1. Auf einem einfarbigen Drucker sagt ein Hinweis, dass sie einen
# mehrfarbigen braucht; STL und STEP bekommen sie einfarbig mit vertiefter Schrift (`Objekt.einfarbig_teil`).

ART_EINLAGE = "einlage"
ART_LABEL = "label"
EINLAGEN_ZUSATZ = "_einlagen"        # Dateiname `<name>_einlagen.<format>`, in jeder Sprache gleich (S102)


def einlagen_pfad(pfad: Path) -> Path:
    """`Ordner/Ratsche 3x2x4.3mf` → `Ordner/Ratsche 3x2x4_einlagen.3mf` (Punkte im Namen bleiben)."""
    pfad = Path(pfad)
    return pfad.with_name(f"{pfad.stem}{EINLAGEN_ZUSATZ}{pfad.suffix}")


def einlagen_objekte(einsatz: em.Einsatz, eintraege, drucker: Drucker | None = None, koerper=None,
                     brep: bool = False, einfarbig: bool = False) -> list[Objekt]:
    """Einlagen und Labels aus `einlage.einlagen_objekte`; Label in zwei Teilen, wenn der Drucker zweifarbig ist
    (ohne Drucker, etwa für STEP, immer). `koerper`: der mit `einlagen=True` gebaute Bin. `einfarbig` (STEP, Block 135):
    zweifarbige Einlagen als ein Teil mit vertiefter Schrift."""
    from .einlage import einlagen_objekte as bauen
    zwei = True if drucker is None else drucker.zweifarbig
    mehr = {"einfarbig": True} if einfarbig else {}
    return list(bauen(einsatz, eintraege, zweifarbig=zwei, koerper=koerper, brep=brep, **mehr))


def hat_einlagen(einsatz: em.Einsatz, eintraege) -> bool:
    """Gibt es Einlagen oder Labels? Schnell, ohne Geometrie (`einlage.hat_einlagen`)."""
    from .einlage import hat_einlagen as pruefen
    return bool(pruefen(einsatz, eintraege))


@dataclass
class EinlagenDruck:
    """Einlagen und Labels für einen Drucker: die Objekte der Datei, der gemeinsame Farbwechsel der Labels (nur
    einfarbig) und die Hinweise dazu."""
    objekte: list[Objekt]
    farbwechsel_mm: float | None = None
    hinweise: list[str] = field(default_factory=list)

    @property
    def labels(self) -> int:
        return sum(1 for o in self.objekte if o.art == ART_LABEL)


def einlagen_fuer_drucker(objekte: list[Objekt], drucker: Drucker) -> EinlagenDruck | None:
    """Objekte der Einlagen-Datei mit Filament je Teil und gemeinsamem Farbwechsel (siehe oben); None ohne Einlagen.
    Die Art kommt aus `Objekt.art`; ohne sie gilt ein Objekt mit `TEIL_GRUND` oder `TEIL_FARBE` als Label."""
    from . import netzdatei as nd
    if not objekte:
        return None
    zwei = drucker.zweifarbig
    neu = []
    for o in objekte:
        art = o.art or (ART_LABEL if any(t[0] in (nd.TEIL_GRUND, nd.TEIL_FARBE) for t in o.teile) else ART_EINLAGE)
        teile = []
        for t in o.teile:
            if art == ART_EINLAGE and len(t) > 3 and t[3] is not None:
                # zweifarbige Einlage (Block 135): Filament und Farbe fest, auch auf einem einfarbigen Drucker (der
                # Nutzer druckt sie auf einem mehrfarbigen; Hinweis `einlage_zweifarbig`)
                teile.append(tuple(t[:4]))
                continue
            zweite = zwei and (art == ART_EINLAGE or t[0] == nd.TEIL_FARBE)
            teile.append((t[0], t[1], t[2] if zwei else None, 2 if zweite else 1))
        neu.append(Objekt(o.name, teile, None if zwei else o.farbwechsel_mm, art, o.einfarbig_teil))
    d = EinlagenDruck(neu)
    if any(o.farbwechsel_mm is not None for o in neu):
        d.farbwechsel_mm, d.hinweise = farbwechsel_fuer(neu)
        if d.farbwechsel_mm is not None:
            d.hinweise.insert(0, tx("druckauftrag.einlagen.labels_farbwechsel",
                                    hinweis=farbwechsel_text(drucker, d.farbwechsel_mm)))
        if any(o.art == ART_EINLAGE for o in neu):
            d.hinweise.append(tx("druckauftrag.einlagen.einfarbig_gemischt"))
    zweifarbige_einlage = any(o.art == ART_EINLAGE and o.zweifarbig for o in neu)
    if zwei and farbwechsel_in_datei(drucker):       # PrusaSlicer liest das Filament je Teil nicht
        labels = d.labels > 0
        schluessel = {(True, True): "prusa_extruder_schrift", (True, False): "prusa_extruder_schrift_ohne_label",
                      (False, True): "prusa_extruder", (False, False): "prusa_extruder_ohne_label"}
        d.hinweise.append(tx(f"druckauftrag.einlagen.{schluessel[zweifarbige_einlage, labels]}"))
    if zweifarbige_einlage and not zwei:
        d.hinweise.insert(0, tx("druckauftrag.einlagen.zweifarbig_einfarbig", drucker=drucker.anzeige))
    return d


def einlagen_druck(einsatz: em.Einsatz, eintraege, drucker: Drucker, koerper=None) -> EinlagenDruck | None:
    """Einlagen und Labels des Einsatzes (schon nach `fuer_drucker`) für den Drucker; None, wenn es keine gibt.
    `koerper`: der mit `einlagen=True` gebaute Bin."""
    return einlagen_fuer_drucker(einlagen_objekte(einsatz, eintraege, drucker, koerper), drucker)


def _gruppe_zu_gross(objekte: list[Objekt], lagen, drucker: Drucker) -> str | None:
    """Hinweis, wenn der Rahmen aller Teile nach der Anordnung breiter oder tiefer ist als der Bereich der Düsen."""
    flaechen = []
    for o, (dx, dy, gedreht) in zip(objekte, lagen):
        r = _rahmen_2d(o)
        r = _gedreht(r) if gedreht else r
        flaechen.append((r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy))
    breite = max(f[2] for f in flaechen) - min(f[0] for f in flaechen)
    tiefe = max(f[3] for f in flaechen) - min(f[1] for f in flaechen)
    x0, y0, x1, y1 = drucker.bereich_mm
    if breite <= x1 - x0 + 1e-6 and tiefe <= y1 - y0 + 1e-6:
        return None
    return tx("druckauftrag.einlagen.zu_gross", breite=em_zahl(round(breite)), tiefe=em_zahl(round(tiefe)),
              drucker=_bett_text(drucker))


def einlagen_3mf_schreiben(d: EinlagenDruck, pfad: Path, drucker: Drucker) -> list[str]:
    """Die Einlagen-Datei als 3MF (`objekte_schreiben`, in Reihen innerhalb des Bereichs der Düsen, mit Farbwechsel
    für PrusaSlicer); liefert die Hinweise samt denen zum Reinigungsturm (S94) und zu einer zu großen Gruppe."""
    bereich = drucker.bereich_mm
    lage = objekte_schreiben(d.objekte, Path(pfad), d.farbwechsel_mm, drucker.slicer, turm_fuer(d.objekte, drucker),
                             bereich, bereich[2] - bereich[0])
    zusatz = [turm_text(lage, d.objekte), _gruppe_zu_gross(d.objekte, lage.lagen, drucker)]
    return [*d.hinweise, *(h for h in zusatz if h)]


def einlagen_datei_schreiben(einsatz: em.Einsatz, eintraege, drucker: Drucker, bin_pfad: Path,
                             koerper=None) -> tuple[Path | None, EinlagenDruck | None, list[str]]:
    """Einlagen-3MF neben `bin_pfad` (Schnelldruck, Druckauftrag): Pfad, Einlagen und Hinweise; (None, None, [])
    ohne Einlagen. `einsatz` schon nach `fuer_drucker`. Fehler gehen durch, der Aufrufer meldet sie und behält den
    Bin."""
    d = einlagen_druck(einsatz, eintraege, drucker, koerper)
    if d is None:
        return None, None, []
    ziel = einlagen_pfad(bin_pfad)
    return ziel, d, einlagen_3mf_schreiben(d, ziel, drucker)


class _Netz:
    """Ein Netz aus fertigen Ecken und Dreiecken für `netzdatei.stl_schreiben`."""

    def __init__(self, ecken, dreiecke) -> None:
        self.ecken, self.dreiecke = ecken, dreiecke

    def netz(self):
        return self.ecken, self.dreiecke


def _lagen_ohne_turm(objekte: list[Objekt], drucker: Drucker) -> list[tuple[float, float]]:
    """Lagen (dx, dy) in Reihen so breit wie der Bereich der Düsen; ohne Turm wird nie gedreht."""
    x0, _y0, x1, _y1 = drucker.bereich_mm
    return [(dx, dy) for dx, dy, _g in anordnung(objekte, zeile_mm=x1 - x0).lagen]


def einlagen_stl_schreiben(objekte: list[Objekt], pfad: Path, drucker: Drucker) -> Path:
    """Alle Einlagen und Labels in einer STL, in Reihen nebeneinander wie in der 3MF (eine STL kennt keine
    getrennten Objekte; der Slicer teilt sie mit „In Objekte teilen“)."""
    import numpy as np
    from . import netzdatei as nd
    ecken, dreiecke, n = [], [], 0
    for objekt, (dx, dy) in zip(objekte, _lagen_ohne_turm(objekte, drucker)):
        # zweifarbige Einlage (Block 135): einfarbig mit vertiefter Schrift wie der zweifarbige Bin in der STL
        koerper = [objekt.einfarbig_teil] if objekt.einfarbig_teil is not None else [t[1] for t in objekt.teile]
        for k in koerper:
            e, d = nd.netz_von(k)
            e = np.array(e, dtype=np.float64)
            e[:, 0] += dx
            e[:, 1] += dy
            ecken.append(e)
            dreiecke.append(np.asarray(d, dtype=np.int64) + n)
            n += len(e)
    return nd.stl_schreiben(_Netz(np.vstack(ecken), np.vstack(dreiecke)), pfad)


def einlagen_step_schreiben(einsatz: em.Einsatz, eintraege, pfad: Path,
                            drucker: Drucker) -> tuple[Path | None, int]:
    """Einlagen und Labels als STEP aus den build123d-Körpern (`einlagen_objekte(brep=True)`, Label in zwei
    Teilen), angeordnet wie in der STL; liefert den Pfad und die Zahl der Teile, (None, 0), wenn es keine gibt."""
    objekte = einlagen_objekte(einsatz, eintraege, brep=True, einfarbig=True)   # wie der zweifarbige Bin (Block 135)
    if not objekte:
        return None, 0
    import build123d as bd
    from . import gridfinity as g
    koerper = []
    for objekt, (dx, dy) in zip(objekte, _lagen_ohne_turm(objekte, drucker)):
        koerper += [bd.Pos(dx, dy, 0) * t[1] for t in objekt.teile]
    return g.step_schreiben(bd.Compound(children=koerper), pfad), len(objekte)


def einlagen_text(dateien: list[Path], n: int) -> str:
    """Satz für die Meldung: welche Datei(en) die `n` Einlagen und Labels enthalten."""
    return tx("druckauftrag.einlagen.geschrieben", dateien=tx("befunde.trenner").join(p.name for p in dateien),
              teile=tx("druckauftrag.einlagen.teile", n=n))


# Bettprüfung und Teilung (S35)

def _passt_halb(bett, a_mm: float, b_mm: float, quer_mm: float) -> bool:
    return bett.passt(a_mm, quer_mm) and bett.passt(b_mm, quer_mm)


def teilung_vorschlagen(einsatz: em.Einsatz, eintraege, bett) -> str | None:
    """Rasterlinie im Inneren, deren Schnitt keine Tasche, Griffmulde, Form oder Beschriftung trifft und nach der
    beide Teile aufs Bett passen; die nächste zur Mitte. Text oder None."""
    x0, y0, x1, y1 = einsatz.koerper_rahmen
    liste, _ = em.taschen(einsatz, eintraege)
    umrisse = [aussen for o in em.oeffnungen(einsatz, liste) for aussen, _l in o.umrisse]
    umrisse += [f.umriss() for f in em.formen_aufloesen(einsatz, liste) if f.erhoehend or f.im_fach]   # Fach: Block 136
    umrisse += [x.umriss() for x in em.beschriftungen_aufloesen(einsatz, liste, ebenen=False)]
    kandidaten = []
    for achse, n, a0, a1, quer in (("x", einsatz.breite, x0, x1, y1 - y0), ("y", einsatz.tiefe, y0, y1, x1 - x0)):
        spalte = 0 if achse == "x" else 1
        for k in range(1, n):
            linie = -n * gm.RASTER_MM / 2 + k * gm.RASTER_MM
            if not _passt_halb(bett, linie - a0, a1 - linie, quer):
                continue
            getroffen = any(u[:, spalte].min() < linie + RAND_ZUR_TASCHE_MM and
                            u[:, spalte].max() > linie - RAND_ZUR_TASCHE_MM for u in umrisse if len(u))
            if not getroffen:
                kandidaten.append((abs(linie - (a0 + a1) / 2), achse, k, n))
    if not kandidaten:
        return None
    _d, achse, k, n = min(kandidaten)
    if achse == "x":
        return tx("druckauftrag.bett.teilen_links", k=k, n=n, rest=n - k)
    return tx("druckauftrag.bett.teilen_vorne", k=k, n=n, rest=n - k)


def _bett_text(drucker: Drucker) -> str:
    return tx("druckauftrag.bett.drucker", name=drucker.anzeige, breite=em_zahl(drucker.bett.breite_mm),
              tiefe=em_zahl(drucker.bett.tiefe_mm))


def einsatz_bett_warnung(einsatz: em.Einsatz, eintraege, drucker: Drucker, name: str | None = None) -> str | None:
    """Warnung, wenn der Einsatz samt Überstand nicht aufs Bett passt (gerade oder um 90° gedreht), mit Vorschlag."""
    x0, y0, x1, y1 = einsatz.koerper_rahmen
    b, t = x1 - x0, y1 - y0
    if drucker.bett.passt(b, t):
        return None
    text = tx("druckauftrag.bett.passt_nicht", name=name or einsatz.name, breite=em_zahl(round(b, 1)),
              tiefe=em_zahl(round(t, 1)), drucker=_bett_text(drucker))
    if einsatz.flach:                       # Block 146: kein Raster, an dem sich teilen ließe
        return text + tx("druckauftrag.bett.flach_kleiner") + tx("druckauftrag.bett.trotzdem")
    vorschlag = teilung_vorschlagen(einsatz, eintraege, drucker.bett)
    if vorschlag:
        text += tx("druckauftrag.bett.vorschlag", vorschlag=vorschlag)
    else:
        text += tx("druckauftrag.bett.kein_vorschlag")
    return text + tx("druckauftrag.bett.trotzdem")


def flach_bett_befund(einsatz: em.Einsatz, drucker: Drucker) -> em.Befund | None:
    """Befund `druckbett_flach` (Block 146), wenn ein flacher Einsatz größer ist als das Bett des Druckers (auch um
    90° gedreht); None bei Gridfinity oder wenn er passt. `wert_mm`: Überstand über das Bett in der knappsten Lage
    (gerade oder gedreht, je die größere Überschreitung der beiden Richtungen)."""
    if not einsatz.flach:
        return None
    b, t = einsatz.aussen_mm
    if drucker.bett.passt(b, t):
        return None
    bb, bt = drucker.bett.breite_mm, drucker.bett.tiefe_mm
    ueber = min(max(b - bb, t - bt), max(b - bt, t - bb))
    return em.Befund("druckbett_flach", tx("befunde.bauart.flach_zu_gross", b=em_zahl(round(b, 1)),
                                           t=em_zahl(round(t, 1)), drucker=_bett_text(drucker)),
                     wert_mm=ueber)


# Schnelldruck (S79)

@dataclass
class Druckteil:
    """Was „Drucken …“ druckt: ein Einsatz (Daten und Einträge der Bibliothek), die Kachel der Grundplatte an einem
    Punkt der Schublade (`plan`, `punkt`) oder ohne `punkt` alle Kacheln der Grundplatte (Reiter Schubladen, S81)."""
    name: str
    einsatz: em.Einsatz | None = None
    eintraege: dict = field(default_factory=dict)
    plan: object = None
    punkt: tuple[float, float] | None = None


def _kacheln_am_punkt(teil: Druckteil, drucker: Drucker):
    """Kachelung für das Bett des Druckers und die Kachel am Punkt; ohne Punkt alle Kacheln."""
    from . import kacheln as ka
    k = ka.kachelung(teil.plan, drucker.bett)
    if teil.punkt is None:
        return k, list(k.kacheln)
    x, y = teil.punkt
    treffer = [c for c in k.kacheln if c.rechteck.x0 - 1e-6 <= x <= c.rechteck.x1 + 1e-6
               and c.rechteck.y0 - 1e-6 <= y <= c.rechteck.y1 + 1e-6]
    return k, treffer[:1]


def bett_warnung(teil: Druckteil, drucker: Drucker) -> str | None:
    """Warnung zum Druckbett für ein Teil des Schnelldrucks, None wenn es passt."""
    if teil.einsatz is not None:
        return einsatz_bett_warnung(teil.einsatz, teil.eintraege, drucker, teil.name)
    if teil.plan is not None:
        _k, treffer = _kacheln_am_punkt(teil, drucker)
        zu_gross = [tx("schublade.zeichnung.kachel", nummer=c.nummer) for c in treffer if not c.passt]
        if len(zu_gross) == 1:
            return tx("druckauftrag.bett.kachel_passt_nicht", kachel=zu_gross[0], drucker=_bett_text(drucker))
        if zu_gross:
            return tx("druckauftrag.bett.kacheln_passen_nicht", kacheln=tx("befunde.trenner").join(zu_gross),
                      drucker=_bett_text(drucker))
    return None


def teil_objekte(teil: Druckteil, drucker: Drucker) -> tuple[list[Objekt], list[str]]:
    """Objekte der 3MF für ein Teil und Hinweise. Kacheln werden für den Drucker neu geschnitten; gedruckt wird die
    Kachel am angeklickten Punkt."""
    from . import gridfinity as g
    if teil.einsatz is not None:
        d = einsatz_objekt(teil.einsatz, teil.eintraege, drucker, teil.name)
        return [d.objekt], d.hinweise
    if teil.plan is not None:
        k, treffer = _kacheln_am_punkt(teil, drucker)
        if not treffer:
            return [], [tx("druckauftrag.schnelldruck.keine_kachel_hier") if teil.punkt is not None
                        else tx("druckauftrag.schnelldruck.keine_grundplatte")]
        objekte = []
        for c in treffer:
            name = tx("druckauftrag.schnelldruck.objekt_kachel", name=teil.name, nummer=c.nummer,
                      einheiten=c.einheiten_text).replace(" × ", "x")
            objekte.append(Objekt(name, [(name, g.grundplatte_koerper(c, teil.plan.grundplatte), None)]))
        welche = (tx("druckauftrag.schnelldruck.gedruckt_wird", nummer=treffer[0].nummer) if teil.punkt is not None
                  else tx("druckauftrag.schnelldruck.alle"))
        hinweise = [tx("druckauftrag.schnelldruck.geschnitten", drucker=drucker.anzeige, n=len(k.kacheln),
                       welche=welche)]
        return objekte, hinweise
    return [], []


def schnelldruck_pfad(hauptordner: Path, name: str, jetzt: dt.datetime | None = None) -> Path:
    """`<Hauptordner>/Druckauftraege/Schnelldruck/<Name>_<Datum>_<Uhrzeit>.3mf`, mit Zähler, falls es die Datei schon
    gibt."""
    jetzt = jetzt or dt.datetime.now()
    ordner = Path(hauptordner) / DRUCKAUFTRAEGE / SCHNELLDRUCK
    stamm = f"{ab.dateiname(name) or SCHNELLDRUCK_STAMM}_{jetzt:%Y-%m-%d_%H%M%S}"
    pfad = ordner / f"{stamm}.3mf"
    n = 2
    while pfad.exists():
        pfad = ordner / f"{stamm}_{n}.3mf"
        n += 1
    return pfad


def sammelname(teile: list[Druckteil]) -> str:
    """Name der Datei: der Name des einen Teils, bei mehreren der erste mit „und 2 weitere“."""
    if not teile:
        return SCHNELLDRUCK_STAMM
    if len(teile) == 1:
        return teile[0].name
    return tx("druckauftrag.schnelldruck.und_weitere", name=teile[0].name, n=len(teile) - 1)


@dataclass
class Schnelldruck:
    pfad: Path | None = None
    objekte: int = 0
    hinweise: list[str] = field(default_factory=list)
    fehler: list[str] = field(default_factory=list)
    farbwechsel_mm: float | None = None
    einlagen_pfad: Path | None = None            # zweite Datei mit Einlagen und Labels (S102)
    einlagen: EinlagenDruck | None = None

    @property
    def dateien(self) -> list[Path]:
        """Die geschriebenen Dateien in der Reihenfolge für den Slicer: Bin, dann Einlagen."""
        return [p for p in (self.pfad, self.einlagen_pfad) if p is not None]


def schnelldruck(teile: list[Druckteil], drucker: Drucker, hauptordner: Path,
                 jetzt: dt.datetime | None = None) -> Schnelldruck:
    """Alle Teile in eine 3MF unter Druckauftraege/Schnelldruck schreiben (S79). Was sich nicht bauen lässt, steht in
    den Fehlern; die übrigen Teile werden trotzdem geschrieben."""
    erg = Schnelldruck()
    objekte: list[Objekt] = []
    einlagen: list[Objekt] = []
    for teil in teile:
        warnung = bett_warnung(teil, drucker)
        if warnung:
            erg.hinweise.append(warnung)
        koerper = None
        try:
            if teil.einsatz is not None:             # wie `teil_objekte`, aber mit dem Körper für die Einlagen
                d = einsatz_objekt(teil.einsatz, teil.eintraege, drucker, teil.name)
                neu, hinweise, koerper = [d.objekt], d.hinweise, d.koerper
            else:
                neu, hinweise = teil_objekte(teil, drucker)
        except Exception as fehler:                  # noqa: BLE001 – Geometriekern meldet vieles
            erg.fehler.append(f"{teil.name}: {fehler}")
            continue
        if teil.einsatz is not None:                 # ein Fehler der Einlagen nimmt den Bin nicht mit
            try:
                einlagen += einlagen_objekte(fuer_drucker(teil.einsatz, drucker)[0], teil.eintraege, drucker,
                                             koerper)
            except Exception as fehler:              # noqa: BLE001 – Geometriekern meldet vieles
                erg.fehler.append(tx("druckauftrag.einlagen.fehler", name=teil.name, fehler=fehler))
        objekte += neu
        erg.hinweise += [h for h in hinweise if h not in erg.hinweise]
    if not objekte:
        if not erg.fehler:
            erg.fehler.append(tx("druckauftrag.schnelldruck.nichts"))
        return erg
    z, hinweise = farbwechsel_fuer(objekte) if farbwechsel_in_datei(drucker) else (None, [])
    erg.hinweise += hinweise
    pfad = schnelldruck_pfad(hauptordner, sammelname(teile), jetzt)
    try:
        turm = objekte_fuer_drucker(objekte, pfad, drucker, z)
    except Exception as fehler:                      # noqa: BLE001 – Geometriekern und Dateisystem
        erg.fehler.append(f"{pfad.name}: {fehler}")
        return erg
    if turm:
        erg.hinweise.append(turm)                    # erst nach dem Schreiben (S94)
    erg.pfad, erg.objekte, erg.farbwechsel_mm = pfad, len(objekte), z
    try:
        d = einlagen_fuer_drucker(einlagen, drucker)
        if d is not None:                            # zweite Datei neben dem Bin (S102)
            ziel = einlagen_pfad(pfad)
            hinweise = einlagen_3mf_schreiben(d, ziel, drucker)
            erg.einlagen_pfad, erg.einlagen = ziel, d
            erg.hinweise += [h for h in hinweise if h not in erg.hinweise]
    except Exception as fehler:                      # noqa: BLE001 – Geometriekern und Dateisystem
        erg.fehler.append(tx("druckauftrag.einlagen.fehler", name=pfad.name, fehler=fehler))
    return erg


# Übergabe an den Slicer (S78)

def starten(befehl: list[str]) -> None:
    """Programm starten, ohne auf das Ende zu warten. In Tests ersetzt (conftest), damit nie ein Slicer startet."""
    subprocess.Popen(befehl, close_fds=True)         # noqa: S603 – Pfad aus den Optionen


def ordner_starten(pfad: Path) -> None:
    """Ordner im Explorer öffnen. In Tests ersetzt (conftest)."""
    os.startfile(str(pfad))                          # noqa: S606 – nur Windows


def slicer_fehlt_text(drucker: Drucker) -> str:
    wo = f" ({drucker.slicer_pfad})" if drucker.slicer_pfad is not None else ""
    return tx("druckauftrag.slicer.fehlt", slicer=drucker.slicer_name, drucker=drucker.anzeige, wo=wo)


def im_slicer_oeffnen(drucker: Drucker, dateien: list[Path], nacheinander: bool = False) -> str | None:
    """Dateien im Slicer des Druckers öffnen (S78), ohne zu warten. Liefert eine Fehlermeldung oder None.
    `nacheinander`: je Datei ein eigener Start in der Reihenfolge der Liste (Bin, dann Einlagen, S102), damit der
    Slicer sie nicht auf eine Platte zusammenlädt; scheitert ein Start, folgen keine weiteren."""
    exe = drucker.programm()
    if exe is None:
        return slicer_fehlt_text(drucker)
    gruppen = [[d] for d in dateien] if nacheinander else [list(dateien)]
    try:
        for gruppe in gruppen:
            starten([str(exe), *[str(Path(d)) for d in gruppe]])
    except OSError as fehler:
        return tx("druckauftrag.slicer.startet_nicht", slicer=drucker.slicer_name, fehler=fehler)
    return None


def ordner_oeffnen(pfad: Path) -> str | None:
    try:
        ordner_starten(Path(pfad))
    except OSError as fehler:
        return tx("druckauftrag.slicer.ordner_fehler", fehler=fehler)
    return None
