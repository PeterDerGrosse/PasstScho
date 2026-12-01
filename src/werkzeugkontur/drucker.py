# SPDX-License-Identifier: GPL-3.0-or-later
"""Drucker (Suite S35, S73, S80, Block 71), ohne Qt: Name, Druckbett, Slicer, zweifarbig ja oder nein, Pfad zur
Programmdatei des Slicers und Mindestmodul des Data-Matrix-Codes.

Die Liste der Drucker steht in den Optionen (`optionen.py`), einer ist der Standard. Vorgaben sind der Bambu Lab H2D
mit einer und mit zwei Düsen (Bambu Studio, zweifarbig), der Prusa MK3S ohne MMU (PrusaSlicer, einfarbig) und seit
Block 127 der Bambu Lab H3C (Bambu Studio, mehrfarbig mit neun Werkzeugen, daher ohne Wahl der Düse).

Reinigungsturm (S94, Block 127): `turm_mm` ist das Rechteck, das Bambu Studio für den Reinigungsturm braucht, als
(x, y, Breite, Tiefe) in mm. x und y sind die vordere linke Ecke, gemessen ab der Mitte der Platte in Bambu Studio
(x nach rechts, y nach hinten). Bezugspunkt ist die Plattenmitte, weil Bambu Studio die Objekte einer fremden 3MF
als Gruppe in die Plattenmitte schiebt (siehe `drucken.anordnung`); so hängt das Rechteck nicht davon ab, dass die
Platte des H2D (350 mm) breiter ist als sein Druckbett hier (325 bzw. 300 mm je Düse). None: nichts frei halten.

Der Pfad zum Slicer ist None, solange der Nutzer keinen gewählt hat; dann sucht `programm` bei jedem Aufruf an den
üblichen Orten unter Programme und in der Registry (App Paths, Uninstall). So bleibt das Laden der Optionen frei von
Zugriffen auf Platte und Registry, und ein später installierter Slicer wird ohne Zutun gefunden.

Namen der Vorgaben (Block 123): „Bambu Lab H2D, eine Düse“, „… zwei Düsen“, „Eigener Drucker“ und „Eigenes Druckbett“
sind feste Kennungen. So stehen sie im Speicher und in `einstellungen.json` (wie seit jeher, alte Einstellungen gelten
unverändert), angezeigt wird die Übersetzung (`anzeigename`). Ein Name, den der Nutzer eingibt, ist Nutzerinhalt und
bleibt, wie er ist.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, replace
from pathlib import Path

from .sprache import tx, zahl
from .einsatzmodell import (DRUCKBETTEN, H2D_EINE_DUESE, H2D_ZWEI_DUESEN, H3C, MINDESTMODUL_MAX_MM,
                            MINDESTMODUL_MIN_MM, MINDESTMODUL_MM, MK3S, Druckbett)

SLICER_PRUSA = "prusaslicer"
SLICER_BAMBU = "bambustudio"
SLICER = (SLICER_PRUSA, SLICER_BAMBU)
SLICER_NAMEN = {SLICER_PRUSA: "PrusaSlicer", SLICER_BAMBU: "Bambu Studio"}
SLICER_DATEI = {SLICER_PRUSA: "prusa-slicer.exe", SLICER_BAMBU: "bambu-studio.exe"}
# Unterordner unter Programme, in denen die Installer den Slicer ablegen
SLICER_ORDNER = {SLICER_PRUSA: (r"Prusa3D\PrusaSlicer", "PrusaSlicer"),
                 SLICER_BAMBU: ("Bambu Studio", "BambuStudio")}
# Anfang des Anzeigenamens im Uninstall-Zweig der Registry (nicht „Windows-Treiberpaket – Prusa …“)
SLICER_ANZEIGE = {SLICER_PRUSA: "PrusaSlicer", SLICER_BAMBU: "Bambu Studio"}

BETT_MIN_MM = 50.0
BETT_MAX_MM = 1000.0


def bett(name: str, breite_mm: float, tiefe_mm: float) -> Druckbett:
    """Druckbett mit diesem Namen und diesen Maßen, auf 50 bis 1000 mm begrenzt. Stimmt alles mit einer Vorgabe
    überein, die Vorgabe selbst (Vergleiche mit `is` bleiben gültig)."""
    b = min(max(float(breite_mm), BETT_MIN_MM), BETT_MAX_MM)
    t = min(max(float(tiefe_mm), BETT_MIN_MM), BETT_MAX_MM)
    for vorgabe in DRUCKBETTEN:
        if (vorgabe.name, vorgabe.breite_mm, vorgabe.tiefe_mm) == (name, b, t):
            return vorgabe
    return Druckbett(name, b, t)


def mindestmodul(wert) -> float:
    """Mindestmodul des Data-Matrix-Codes in mm, auf 0,6 bis 2,0 mm begrenzt; Unlesbares ergibt den Standard."""
    try:
        mm = float(wert)
    except (TypeError, ValueError):
        return MINDESTMODUL_MM
    if mm != mm:                                     # NaN
        return MINDESTMODUL_MM
    return round(min(max(mm, MINDESTMODUL_MIN_MM), MINDESTMODUL_MAX_MM), 2)


# Reinigungsturm (S94, Block 127). Quellen: Quelltext von Bambu Studio, github.com/bambulab/BambuStudio, Tag v02.09.02.62
# (= installierte bambu-studio.exe), und die Profile der Installation (resources/profiles/BBL, Stand 02.09.00.89).
# - Lage: `default_wipe_tower_pos` im Maschinenprofil, relativ zur Platte (0…1). H2D: „0.644x0.977“ (geerbt aus
#   fdm_machine_common), H3C: „1x0“. `get_wipe_tower_default_pos` (src/slic3r/GUI/PartPlate.cpp) multipliziert mit
#   Breite und Tiefe der Platte (`printable_area`: H2D 350 × 320, H3C 330 × 320); `estimate_wipe_tower_polygon`
#   klemmt die vordere linke Ecke auf [Rand, Platte − Turm − Rand], Rand `WIPE_TOWER_MARGIN` = 15 mm
#   (src/libslic3r/libslic3r.h).
# - Größe: `prime_tower_width` 60 mm in allen Prozessprofilen von H2D und H3C. Mit Rippenwand (Standard) ist der
#   Turm quadratisch und je nach Spülmenge und Höhe meist kleiner; 60 × 60 mm deckt beides ab.
# - Brim: `prime_tower_brim_width` −1 = automatisch, `WipeTower::get_auto_brim_by_height` höchstens 8 mm.
# Weil die Größe vom Druck abhängt, ist das Rechteck die Hülle aller Lagen für Türme bis 60 mm samt Brim.
TURM_RAND_MM = 15.0
TURM_GROESSE_MM = 60.0
TURM_BRIM_MM = 8.0


def turm_aus_profil(platte_b: float, platte_t: float, rel_x: float, rel_y: float) -> tuple[float, float, float, float]:
    """Rechteck „Reinigungsturm frei halten“ (x, y, Breite, Tiefe ab Plattenmitte) aus der relativen Standardlage
    eines Maschinenprofils, wie Bambu Studio sie umrechnet und klemmt, für Türme bis `TURM_GROESSE_MM` samt Brim."""
    def spanne(rel: float, laenge: float) -> tuple[float, float]:
        start = min(max(rel, 0.0), 1.0) * laenge
        a = min(max(start, TURM_RAND_MM), laenge - TURM_GROESSE_MM - TURM_RAND_MM)        # größter Turm
        b = min(max(start, TURM_RAND_MM) + TURM_GROESSE_MM, laenge - TURM_RAND_MM)
        return a - TURM_BRIM_MM - laenge / 2, b + TURM_BRIM_MM - laenge / 2
    x0, x1 = spanne(rel_x, platte_b)
    y0, y1 = spanne(rel_y, platte_t)
    return round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)


TURM_H2D = turm_aus_profil(350.0, 320.0, 0.644, 0.977)     # (42.4, 77.0, 76.0, 76.0): hinten, rechts der Mitte
TURM_H3C = turm_aus_profil(330.0, 320.0, 1.0, 0.0)         # (82.0, -153.0, 76.0, 76.0): vorne rechts
# Platte in Bambu Studio je Druckbett (`printable_area`): Der H2D hat eine Platte von 350 mm Breite, sein Druckbett
# hier ist das Fenster einer Düse (325 mm) bzw. beider Düsen (300 mm). Sonst gilt die Platte gleich dem Druckbett.
PLATTEN_MM = {(325.0, 320.0): (350.0, 320.0), (300.0, 320.0): (350.0, 320.0), (330.0, 320.0): (330.0, 320.0)}
# Bereich, den die Düse(n) erreichen, als (x0, y0, x1, y1) ab Plattenmitte (S94). H2D (Profil „Bambu Lab H2D 0.4
# nozzle“, `extruder_printable_area`): linke Düse x 0…325, rechte 25…350 von 350 mm. Welche Düse ein Druck mit einer
# Düse nimmt, weiß die Suite nicht; beide Varianten gelten deshalb mit der Schnittmenge 25…325 (die um die Mitte
# zentrierte Gruppe darf damit wie mit einer einzelnen Düse höchstens 300 mm breit sein). H3C: keine
# `extruder_printable_area`, kein `bed_exclude_area`, also die ganze Platte 330 × 320.
BEREICHE_MM = {(325.0, 320.0): (-150.0, -160.0, 150.0, 160.0), (300.0, 320.0): (-150.0, -160.0, 150.0, 160.0),
               (330.0, 320.0): (-165.0, -160.0, 165.0, 160.0)}
# Turmrechteck der Vorgaben je Druckbett, für alte Einträge ohne `turm_mm` und neue Drucker (Block 127)
TURM_JE_BETT = {(325.0, 320.0): TURM_H2D, (300.0, 320.0): TURM_H2D, (330.0, 320.0): TURM_H3C}
TURM_MIN_MM = -500.0                                        # Grenzen der Felder im Drucker-Dialog
TURM_MAX_MM = 500.0


def turm_vorgabe(slicer: str, breite_mm: float, tiefe_mm: float) -> tuple[float, float, float, float] | None:
    """Turmrechteck eines Bambu-Druckers mit dem Druckbett einer Vorgabe (H2D, H3C), sonst None."""
    if slicer != SLICER_BAMBU:
        return None
    return TURM_JE_BETT.get((float(breite_mm), float(tiefe_mm)))


def turm(wert) -> tuple[float, float, float, float] | None:
    """Turmrechteck aus den Einstellungen: vier Zahlen, Breite und Tiefe größer 0; sonst None."""
    if not isinstance(wert, (list, tuple)) or len(wert) != 4:
        return None
    try:
        x, y, b, t = (float(v) for v in wert)
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in (x, y, b, t)) or b <= 0 or t <= 0:
        return None
    x, y = (min(max(v, TURM_MIN_MM), TURM_MAX_MM) for v in (x, y))
    b, t = (min(v, TURM_MAX_MM) for v in (b, t))
    return round(x, 1), round(y, 1), round(b, 1), round(t, 1)


@dataclass(frozen=True)
class Drucker:
    """Ein Drucker der Liste in Optionen › Drucker (S73). Das Druckbett trägt den Namen des Druckers, damit Warnungen
    ihn nennen."""

    name: str
    bett: Druckbett
    slicer: str = SLICER_BAMBU
    zweifarbig: bool = True
    slicer_pfad: Path | None = None              # None: automatisch suchen
    mindestmodul_mm: float = MINDESTMODUL_MM
    turm_mm: tuple[float, float, float, float] | None = None   # Reinigungsturm frei halten (S94), ab Plattenmitte

    @property
    def platte_mm(self) -> tuple[float, float]:
        """Breite und Tiefe der Platte im Slicer (S94): beim H2D 350 × 320 mm, sonst das Druckbett."""
        masse = (self.bett.breite_mm, self.bett.tiefe_mm)
        return PLATTEN_MM.get(masse, masse) if self.slicer == SLICER_BAMBU else masse

    @property
    def bereich_mm(self) -> tuple[float, float, float, float]:
        """Von den Düsen erreichbarer Bereich (x0, y0, x1, y1) ab Plattenmitte (S94): beim H2D x −150…150 (25…325 mm
        der Platte), sonst die ganze Platte um die Mitte."""
        masse = (self.bett.breite_mm, self.bett.tiefe_mm)
        if self.slicer == SLICER_BAMBU and masse in BEREICHE_MM:
            return BEREICHE_MM[masse]
        b, t = self.platte_mm
        return -b / 2, -t / 2, b / 2, t / 2

    @property
    def slicer_name(self) -> str:
        return SLICER_NAMEN.get(self.slicer, self.slicer)

    @property
    def anzeige(self) -> str:
        """Name für die Anzeige: bei Vorgaben übersetzt, sonst wie eingegeben."""
        return anzeigename(self.name)

    @property
    def text(self) -> str:
        """„Prusa MK3S · 250 × 210 mm · PrusaSlicer · einfarbig“ für Listen."""
        farbe = tx("drucker.zweifarbig") if self.zweifarbig else tx("drucker.einfarbig")
        return tx("drucker.listenzeile", name=self.anzeige, breite=zahl(self.bett.breite_mm, 2, kuerzen=True),
                  tiefe=zahl(self.bett.tiefe_mm, 2, kuerzen=True), slicer=self.slicer_name, farbe=farbe)

    def programm(self) -> Path | None:
        """Programmdatei des Slicers: der gewählte Pfad, wenn es die Datei gibt, ohne Wahl die automatisch gefundene;
        None, wenn keine da ist."""
        if self.slicer_pfad is not None:
            return self.slicer_pfad if self.slicer_pfad.is_file() else None
        return slicer_suchen(self.slicer)

    def umbenannt(self, name: str) -> Drucker:
        return replace(self, name=name, bett=bett(name, self.bett.breite_mm, self.bett.tiefe_mm))

    def mit_bett(self, breite_mm: float, tiefe_mm: float) -> Drucker:
        return replace(self, bett=bett(self.name, breite_mm, tiefe_mm))

    def nach_dict(self) -> dict:
        d = {"name": self.name, "breite_mm": self.bett.breite_mm, "tiefe_mm": self.bett.tiefe_mm,
             "slicer": self.slicer, "zweifarbig": self.zweifarbig, "mindestmodul_mm": self.mindestmodul_mm,
             "turm_mm": list(self.turm_mm) if self.turm_mm is not None else None}   # null: abgeschaltet
        if self.slicer_pfad is not None:
            d["slicer_pfad"] = str(self.slicer_pfad)
        return d

    @classmethod
    def aus_dict(cls, d: dict) -> Drucker:
        """Drucker aus den Einstellungen; ValueError, wenn Name oder Maße fehlen. Fehlt `turm_mm` (vor Block 127),
        gilt die Vorgabe gleichen Namens (H2D, H3C), sonst die zum Druckbett eines Bambu-Druckers (325 oder
        300 × 320 mm: H2D, 330 × 320 mm: H3C), sonst keins; `null` heißt abgeschaltet."""
        if not isinstance(d, dict):
            raise ValueError("kein Drucker")
        name = str(d.get("name") or "").strip()
        if not name:
            raise ValueError("Drucker ohne Namen")
        try:
            b = bett(name, d["breite_mm"], d["tiefe_mm"])
        except (KeyError, TypeError, ValueError) as fehler:
            raise ValueError(f"Drucker „{name}“ ohne gültiges Druckbett") from fehler
        slicer = d.get("slicer") if d.get("slicer") in SLICER else SLICER_BAMBU
        pfad = d.get("slicer_pfad")
        if "turm_mm" in d:
            turm_mm = turm(d["turm_mm"])
        else:
            turm_mm = next((v.turm_mm for v in VORGABEN if v.name == name),
                           turm_vorgabe(slicer, b.breite_mm, b.tiefe_mm))
        return cls(name, b, slicer, bool(d.get("zweifarbig", True)), Path(pfad) if pfad else None,
                   mindestmodul(d.get("mindestmodul_mm", MINDESTMODUL_MM)), turm_mm)


H2D_EIN = Drucker(H2D_EINE_DUESE.name, H2D_EINE_DUESE, SLICER_BAMBU, True, turm_mm=TURM_H2D)
H2D_ZWEI = Drucker(H2D_ZWEI_DUESEN.name, H2D_ZWEI_DUESEN, SLICER_BAMBU, True, turm_mm=TURM_H2D)
PRUSA_MK3S = Drucker(MK3S.name, MK3S, SLICER_PRUSA, False)
BAMBU_H3C = Drucker(H3C.name, H3C, SLICER_BAMBU, True, turm_mm=TURM_H3C)    # Block 127, ein Eintrag ohne Düsenwahl
VORGABEN = (H2D_EIN, H2D_ZWEI, PRUSA_MK3S, BAMBU_H3C)
EIGENER_DRUCKER = "Eigener Drucker"        # Kennung, Anzeige über `anzeigename`
EIGENES_DRUCKBETT = "Eigenes Druckbett"    # Kennung (optionen.EIGENES_DRUCKBETT), Anzeige über `anzeigename`


def anzeigename(name: str) -> str:
    """Anzeige eines Drucker- oder Druckbettnamens: Kennungen der Vorgaben übersetzt, alles andere unverändert."""
    texte = {
        H2D_EINE_DUESE.name: lambda: tx("drucker.vorgabe.h2d_eine_duese"),
        H2D_ZWEI_DUESEN.name: lambda: tx("drucker.vorgabe.h2d_zwei_duesen"),
        EIGENER_DRUCKER: lambda: tx("drucker.vorgabe.eigener_drucker"),
        EIGENES_DRUCKBETT: lambda: tx("drucker.vorgabe.eigenes_druckbett"),
    }
    text = texte.get(name)
    return text() if text is not None else name


def name_aus_anzeige(text: str, bisher: str | None = None) -> str:
    """Eingegebenen Namen zurück auf die Kennung: Steht dort die Anzeige des bisherigen Namens oder einer Vorgabe (ohne
    Groß und Klein, wie die Duplikatprüfung), gilt deren Kennung; sonst der Text (Nutzerinhalt). Ein eigener Name, der
    der Übersetzung einer Vorgabe gleicht, wird damit still zu deren Kennung (so entschieden, Block 123)."""
    gesucht = text.casefold()
    for kennung in ([bisher] if bisher else []) + [H2D_EINE_DUESE.name, H2D_ZWEI_DUESEN.name, EIGENER_DRUCKER]:
        if gesucht == anzeigename(kennung).casefold():
            return kennung
    return text


def freier_name(namen, wunsch: str) -> str:
    """`wunsch`, oder mit „ 2“, „ 3“ … dahinter, bis kein Name der Liste gleich ist (ohne Groß und Klein)."""
    belegt = {n.casefold() for n in namen}
    if wunsch.casefold() not in belegt:
        return wunsch
    n = 2
    while f"{wunsch} {n}".casefold() in belegt:
        n += 1
    return f"{wunsch} {n}"


# Slicer suchen (Block 71)

def _programmordner() -> list[Path]:
    orte = []
    for variable in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        wert = os.environ.get(variable)
        if wert and Path(wert) not in orte:
            orte.append(Path(wert))
    lokal = os.environ.get("LOCALAPPDATA")
    if lokal:
        orte.append(Path(lokal) / "Programs")
    for standard in (Path(r"C:\Program Files"), Path(r"C:\Program Files (x86)")):
        if standard not in orte:
            orte.append(standard)
    return orte


def _exe_aus_wert(wert, datei: str) -> Path | None:
    """Pfad aus einem Registry-Wert: Ordner (InstallLocation) oder Programmdatei, auch in Anführungszeichen und mit
    „,0“ dahinter (DisplayIcon)."""
    if not isinstance(wert, str) or not wert.strip():
        return None
    text = wert.strip()
    if "," in text and not text.lower().endswith(".exe"):
        text = text.rsplit(",", 1)[0]
    text = text.strip().strip('"')
    pfad = Path(text)
    if pfad.suffix.lower() != ".exe":
        pfad = pfad / datei
    return pfad if pfad.name.lower() == datei.lower() and pfad.is_file() else None


def _registry_kandidaten(slicer: str, reg) -> list[Path]:
    """Programmdatei aus App Paths und aus dem Uninstall-Zweig (HKLM, WOW6432Node, HKCU)."""
    datei = SLICER_DATEI[slicer]
    anzeige = SLICER_ANZEIGE[slicer].casefold()
    funde: list[Path] = []
    wurzeln = (reg.HKEY_LOCAL_MACHINE, reg.HKEY_CURRENT_USER)

    def lesen(schluessel, name: str):
        try:
            return reg.QueryValueEx(schluessel, name)[0]
        except OSError:
            return None
    for wurzel in wurzeln:
        try:
            with reg.OpenKey(wurzel, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{datei}") as k:
                pfad = _exe_aus_wert(lesen(k, ""), datei)
                if pfad is not None:
                    funde.append(pfad)
        except OSError:
            pass
    zweige = ((reg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
              (reg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
              (reg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"))
    for wurzel, zweig in zweige:
        try:
            oberer = reg.OpenKey(wurzel, zweig)
        except OSError:
            continue
        with oberer:
            i = 0
            while True:
                try:
                    unter = reg.EnumKey(oberer, i)
                except OSError:
                    break
                i += 1
                try:
                    with reg.OpenKey(oberer, unter) as k:
                        name = lesen(k, "DisplayName")
                        if not isinstance(name, str) or not name.casefold().startswith(anzeige):
                            continue
                        for wert in (lesen(k, "InstallLocation"), lesen(k, "DisplayIcon")):
                            pfad = _exe_aus_wert(wert, datei)
                            if pfad is not None:
                                funde.append(pfad)
                                break
                except OSError:
                    continue
    return funde


def slicer_suchen(slicer: str) -> Path | None:
    """Slicer automatisch suchen (`slicer_finden` an allen Orten); in Tests ersetzt, damit nichts vom Rechner abhängt."""
    return slicer_finden(slicer)


def slicer_finden(slicer: str, orte: list[Path] | None = None, reg="winreg") -> Path | None:
    """Programmdatei des Slicers an den üblichen Orten (Programme, Programme (x86), Programme des Nutzers), danach in
    der Registry. `orte` und `reg` (Modul mit der Schnittstelle von `winreg`, None: ohne Registry) sind für Tests
    ersetzbar. None, wenn nichts gefunden wird."""
    if slicer not in SLICER_DATEI:
        return None
    datei = SLICER_DATEI[slicer]
    for basis in (orte if orte is not None else _programmordner()):
        for unter in SLICER_ORDNER[slicer]:
            pfad = Path(basis) / unter / datei
            if pfad.is_file():
                return pfad
    if reg == "winreg":
        try:
            import winreg as reg
        except ImportError:                          # nicht unter Windows
            reg = None
    if reg is not None:
        funde = _registry_kandidaten(slicer, reg)
        if funde:
            return funde[0]
    return None
