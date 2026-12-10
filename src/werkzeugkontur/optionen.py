# SPDX-License-Identifier: GPL-3.0-or-later
"""Optionen je Rechner (S73): was der Optionen-Dialog einstellt, gespeichert in `einstellungen.json` (extra).

Abschnitte: Ablage (Hauptordner, S66), Sicherung (S68, siehe sicherung.py), Drucker und Darstellung (Farbmodus,
Block 120; Sprache, Block 123, gespeichert über `sprache.waehlen`). Seit Block 71 ist der
Abschnitt Drucker eine Liste (`drucker.Drucker`: Name, Druckbett nach S35, Slicer, zweifarbig, Pfad zum Slicer,
Mindestmodul des Data-Matrix-Codes nach S27e), einer davon ist der Standard. Druckbett und Mindestmodul der übrigen
Programmteile kommen vom Standarddrucker.

Alte Einstellungen (bis Block 70: ein Druckbett und ein Mindestmodul) werden übernommen: Passt das Druckbett zu einer
Vorgabe, wird diese der Standard, sonst kommt „Eigener Drucker“ mit den alten Maßen dazu (Bambu Studio, zweifarbig,
wie bisher angenommen). Das alte Mindestmodul gilt für alle Drucker. Die alten Schlüssel werden weiter geschrieben
(vom Standarddrucker), damit eine ältere Fassung auf demselben Rechner noch läuft.

Neue Vorgaben (Block 127, H3C): `drucker_vorgaben_stand` in den Einstellungen merkt, welche Vorgaben eine gespeicherte
Liste schon kennt. Fehlt der Schlüssel (Stand 1), bekommt die Liste beim Laden die Vorgaben der späteren Stände einmal
angehängt, sofern kein Drucker gleichen Namens da ist. `schreiben` setzt den aktuellen Stand; ein danach gelöschter
H3C kommt deshalb nicht zurück.

Raster und Ausrichten im Einsatz (Block 128, S96): die Schalter der Leiste unter der Draufsicht
(`rastung.Einstellungen`) unter `rastung`; fehlt der Schlüssel, gilt `rastung.standard()`.

Farbboden dreistufig (Block 131, S99): `farbboden` mit der Stufe und `einlage_spiel_mm`; `boden_farbig` wird weiter
geschrieben (wahr nur bei „zweifarbig“), fehlt `farbboden`, gilt es wie bisher (wahr: zweifarbig). Widersprechen sich
beide (eine ältere Version hat nur `boden_farbig` umgestellt), gewinnt `boden_farbig`.

Versionssuche und Spendenhinweis (Block 138, `versionssuche`): Schalter `versionssuche` (Standard an), Datum des
letzten Versuchs `versionssuche_letzte`, `netzhinweis_gezeigt` (Hinweis beim ersten Start), Zähler `exporte`,
`spendenhinweis_aus` und `spendenhinweis_version` (Version, in der er zuletzt kam). Nur die beiden Schalter stellt der
Dialog ein; den Rest führt das Hauptfenster (`Optionen.mit_zustand`).

Expertenmodus (Block 144): `expertenmodus`, Standard aus (einfacher Modus). Fehlt der Schlüssel, gilt
`EXPERTENMODUS_STANDARD` (Tests stellen ihn auf an, damit die ganze Oberfläche sichtbar ist).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from . import ablage as ab
from . import drucker as dr
from . import einsatzmodell as em
from . import rastung as ra
from . import sicherung as si
from . import sprache as sp
from .einsatzmodell import DRUCKBETTEN, MINDESTMODUL_MM, Druckbett

SCHLUESSEL_DRUCKBETT = "druckbett"             # alt, bis Block 70; weiter geschrieben
SCHLUESSEL_MINDESTMODUL = "mindestmodul_mm"    # alt, bis Block 70; weiter geschrieben
SCHLUESSEL_DRUCKER = "drucker"
SCHLUESSEL_STANDARD = "drucker_standard"
SCHLUESSEL_VORGABEN_STAND = "drucker_vorgaben_stand"     # Block 127
# Stand der Vorgaben: 1 = H2D eine und zwei Düsen, MK3S (Block 71); 2 = H3C dazu (Block 127)
VORGABEN_STAND = 2
NEUE_VORGABEN = {2: (dr.BAMBU_H3C,)}
SCHLUESSEL_SLICER_OEFFNEN = "slicer_oeffnen"
SCHLUESSEL_BODEN_FARBIG = "boden_farbig"     # bis Block 130 die einzige Angabe; weiter geschrieben (zweifarbig)
SCHLUESSEL_FARBBODEN = "farbboden"           # Block 131 (S99): Stufe aus `einsatzmodell.BODEN_ARTEN`
SCHLUESSEL_EINLAGE_SPIEL = "einlage_spiel_mm"
SCHLUESSEL_FARBSCHICHT = "farbschicht_mm"
SCHLUESSEL_EINSATZ_VORGABEN = "einsatz_vorgaben"   # Block 127 (S93): Vorgaben für neue Einsätze
SCHLUESSEL_RASTUNG = "rastung"             # Block 128 (S96): Leiste unter der Draufsicht
SCHLUESSEL_VORSCHAU_3D = "vorschau_3d"     # Block 130: 3D-Vorschau im Einsatz ein oder aus
SCHLUESSEL_EINSATZ_LEISTE = "einsatz_leiste"   # Block 146: linke Liste im Einsatz, „werkzeuge“ oder „einsaetze“
EINSATZ_LEISTEN = ("werkzeuge", "einsaetze")
SCHLUESSEL_FARBMODUS = "farbmodus"            # Block 120: dunkel, hell, system
SCHLUESSEL_VERSIONSSUCHE = "versionssuche"                  # Block 138: einmal am Tag nach neuer Version fragen
SCHLUESSEL_VERSIONSSUCHE_LETZTE = "versionssuche_letzte"    # Datum des letzten Versuchs (ISO)
SCHLUESSEL_NETZHINWEIS = "netzhinweis_gezeigt"              # Hinweis auf die Versionssuche beim ersten Start
SCHLUESSEL_EXPORTE = "exporte"                              # Zähler für den Spendenhinweis
SCHLUESSEL_SPENDE_AUS = "spendenhinweis_aus"
SCHLUESSEL_SPENDE_VERSION = "spendenhinweis_version"
SCHLUESSEL_EXPERTENMODUS = "expertenmodus"                  # Block 144: alle Einstellungen zeigen
EXPERTENMODUS_STANDARD = False                              # fehlt der Schlüssel: einfacher Modus
FARBMODI = ("dunkel", "hell", "system")
EIGENES_DRUCKBETT = dr.EIGENES_DRUCKBETT        # Kennung, Anzeige über `dr.anzeigename` (Block 123)
DRUCKBETT_MIN_MM = dr.BETT_MIN_MM
DRUCKBETT_MAX_MM = dr.BETT_MAX_MM
mindestmodul = dr.mindestmodul


def druckbett(breite_mm: float, tiefe_mm: float) -> Druckbett:
    """Druckbett mit diesen Maßen; stimmen sie mit einer Vorgabe überein, mit deren Namen."""
    b = min(max(float(breite_mm), DRUCKBETT_MIN_MM), DRUCKBETT_MAX_MM)
    t = min(max(float(tiefe_mm), DRUCKBETT_MIN_MM), DRUCKBETT_MAX_MM)
    for vorgabe in DRUCKBETTEN:
        if (vorgabe.breite_mm, vorgabe.tiefe_mm) == (b, t):
            return vorgabe
    return Druckbett(EIGENES_DRUCKBETT, b, t)


@dataclass(frozen=True)
class Optionen:
    hauptordner: Path
    drucker: tuple[dr.Drucker, ...] = dr.VORGABEN
    standard: int = 0                                   # Index des Standarddruckers in `drucker`
    sicherung: si.Sicherung = si.Sicherung()
    slicer_oeffnen: bool = True                         # Häkchen „danach im Slicer öffnen“ (S79)
    boden_farbig: bool = False                          # Taschenboden zweifarbig für alle Einsätze (Block 93)
    farbschicht_mm: float = em.FARBSCHICHT_MM           # Dicke der Farbschicht
    farbmodus: str = "dunkel"                           # Oberfläche dunkel, hell oder wie Windows (Block 120)
    sprache: str = ""                                   # Code der gewählten Sprache, "" wie Windows (Block 123)
    # Vorgaben für neue Einsätze (S93, Block 127, `einsatzmodell.einsatz_vorgaben_pruefen`); leer: eingebaute.
    # Taschenboden zweifarbig und Farbschicht gehören nicht dazu (global: `boden_farbig`, `farbschicht_mm`)
    einsatz_vorgaben: dict = field(default_factory=dict)
    # Raster und Ausrichten im Einsatz (S96, Block 128): Schalter der Leiste unter der Draufsicht
    rastung: ra.Einstellungen = field(default_factory=ra.standard)
    # 3D-Vorschau im Einsatz sichtbar (Block 130); aus gibt der Draufsicht die ganze Breite
    vorschau_3d: bool = True
    # linke Liste im Einsatz (Block 146): Werkzeuge der Bibliothek oder gespeicherte Einsätze, bleibt über Neustarts
    einsatz_leiste: str = "werkzeuge"
    # Farbboden als Einlage separat (S99, Block 131): dritte Stufe neben `boden_farbig` (zweifarbig mitgedruckt);
    # ist `boden_farbig` an, gilt zweifarbig (`bodenart`). Spiel der Einlage und der Labels je Seite
    boden_einlage: bool = False
    einlage_spiel_mm: float = em.EINLAGE_SPIEL_MM
    # Block 138: Versionssuche (Schalter im Dialog) und Spendenhinweis; Zustand führt das Hauptfenster
    versionssuche: bool = True
    versionssuche_letzte: str = ""
    netzhinweis_gezeigt: bool = False
    exporte: int = 0
    spendenhinweis_aus: bool = False
    spendenhinweis_version: str = ""
    # Block 144: Expertenmodus (Optionen › Allgemein und Schalter in der Kopfleiste); aus blendet Feineinstellungen aus
    expertenmodus: bool = False

    def mit_zustand(self, quelle: Optionen) -> Optionen:
        """Diese Optionen (aus dem Dialog) mit dem laufenden Zustand aus `quelle`: Zähler, Datum der letzten Suche,
        gezeigte Hinweise. Der Dialog arbeitet auf einer Kopie und darf diese Werte nicht zurückdrehen."""
        return replace(self, versionssuche_letzte=quelle.versionssuche_letzte,
                       netzhinweis_gezeigt=quelle.netzhinweis_gezeigt, exporte=quelle.exporte,
                       spendenhinweis_version=quelle.spendenhinweis_version)

    @property
    def bodenart(self) -> str:
        """Stufe des Farbbodens (S99): `em.BODEN_AUS`, `em.BODEN_ZWEIFARBIG` oder `em.BODEN_EINLAGE`."""
        if self.boden_farbig:
            return em.BODEN_ZWEIFARBIG
        return em.BODEN_EINLAGE if self.boden_einlage else em.BODEN_AUS

    def mit_bodenart(self, art) -> Optionen:
        """Optionen mit dieser Stufe des Farbbodens (auch True/False wie bis Block 130)."""
        art = em.bodenart_aus(art)
        return replace(self, boden_farbig=art == em.BODEN_ZWEIFARBIG, boden_einlage=art == em.BODEN_EINLAGE)

    @property
    def farbboden_wirksam(self) -> bool:
        """Gibt es eine Farbschicht? Zweifarbig nur mit zweifarbigem Standarddrucker, die Einlage auf jedem (S99)."""
        return (self.boden_farbig and self.standard_drucker.zweifarbig) or self.bodenart == em.BODEN_EINLAGE

    @property
    def ablage(self) -> ab.Ablage:
        return ab.Ablage(self.hauptordner)

    @property
    def standard_drucker(self) -> dr.Drucker:
        if not self.drucker:
            return dr.H2D_EIN
        return self.drucker[min(max(self.standard, 0), len(self.drucker) - 1)]

    @property
    def druckbett(self) -> Druckbett:
        return self.standard_drucker.bett

    @property
    def mindestmodul_mm(self) -> float:
        return self.standard_drucker.mindestmodul_mm

    def drucker_finden(self, name: str) -> dr.Drucker | None:
        return next((d for d in self.drucker if d.name == name), None)

    def mit_drucker(self, liste, standard: int | None = None) -> Optionen:
        liste = tuple(liste)
        s = self.standard if standard is None else standard
        return replace(self, drucker=liste, standard=min(max(s, 0), max(len(liste) - 1, 0)))

    def mit_standard_drucker(self, neu: dr.Drucker) -> Optionen:
        """Standarddrucker durch `neu` ersetzen."""
        liste = list(self.drucker) or [neu]
        liste[min(max(self.standard, 0), len(liste) - 1)] = neu
        return replace(self, drucker=tuple(liste))

    def mit_druckbett(self, bett: Druckbett) -> Optionen:
        """Gibt es einen Drucker mit genau diesem Bett, wird er der Standard; sonst bekommt der Standarddrucker die
        Maße des Betts (unter seinem Namen)."""
        for i, d in enumerate(self.drucker):
            if d.bett == bett:
                return replace(self, standard=i)
        return self.mit_standard_drucker(self.standard_drucker.mit_bett(bett.breite_mm, bett.tiefe_mm))

    def mit_mindestmodul(self, mm: float) -> Optionen:
        return self.mit_standard_drucker(replace(self.standard_drucker, mindestmodul_mm=mindestmodul(mm)))

    def mit_einsatz_vorgaben(self, einsatz: em.Einsatz, felder=None) -> Optionen:
        """„Als Standard setzen“ (S93): Einstellungen dieses Einsatzes als Vorgabe (bei einem Bin mit Fächern nur
        Lippe, Löcher und Boden), mit `felder` nur diese, der übrige Standard bleibt (Block 129). Taschenboden
        zweifarbig und Farbschicht sind global und bleiben, wie sie sind."""
        return replace(self, einsatz_vorgaben=em.einsatz_vorgaben_aus(einsatz, self.einsatz_vorgaben, felder))

    def mit_bauart_vorgabe(self, bauart: str | None = None, magnet_art: str | None = None) -> Optionen:
        """Bauart und Art der Magnete neuer Einsätze (Block 146, `einsatzmodell.bauart_vorgabe_setzen`); None lässt
        den Wert, wie er ist. Die übrigen Vorgaben bleiben."""
        return replace(self, einsatz_vorgaben=em.bauart_vorgabe_setzen(self.einsatz_vorgaben, bauart, magnet_art))

    def ohne_einsatz_vorgaben(self) -> Optionen:
        """„Standard zurücksetzen“ (S93): eingebaute Vorgaben; der Taschenboden bleibt."""
        return replace(self, einsatz_vorgaben={})


def _drucker_alt(extra: dict) -> tuple[tuple[dr.Drucker, ...], int]:
    """Druckerliste aus den Einstellungen bis Block 70 (ein Druckbett, ein Mindestmodul)."""
    modul = mindestmodul(extra.get(SCHLUESSEL_MINDESTMODUL, MINDESTMODUL_MM))
    liste = [replace(d, mindestmodul_mm=modul) for d in dr.VORGABEN]
    werte = extra.get(SCHLUESSEL_DRUCKBETT)
    if not isinstance(werte, dict):
        return tuple(liste), 0
    try:
        b = druckbett(werte["breite_mm"], werte["tiefe_mm"])
    except (KeyError, TypeError, ValueError):
        return tuple(liste), 0
    for i, d in enumerate(liste):
        if (d.bett.breite_mm, d.bett.tiefe_mm) == (b.breite_mm, b.tiefe_mm):
            return tuple(liste), i
    eigen = dr.Drucker(dr.EIGENER_DRUCKER, dr.bett(dr.EIGENER_DRUCKER, b.breite_mm, b.tiefe_mm), dr.SLICER_BAMBU,
                       True, None, modul)
    return tuple(liste + [eigen]), len(liste)


def drucker_laden(extra: dict) -> tuple[tuple[dr.Drucker, ...], int]:
    """Druckerliste und Index des Standards. Unlesbare Einträge fallen weg, doppelte Namen auch; bleibt keiner,
    gelten die Vorgaben bzw. die alten Einstellungen."""
    roh = extra.get(SCHLUESSEL_DRUCKER)
    if not isinstance(roh, list):
        return _drucker_alt(extra)
    liste: list[dr.Drucker] = []
    for d in roh:
        try:
            neu = dr.Drucker.aus_dict(d)
        except ValueError:
            continue
        if all(x.name.casefold() != neu.name.casefold() for x in liste):
            liste.append(neu)
    if not liste:
        return _drucker_alt(extra)
    stand = extra.get(SCHLUESSEL_VORGABEN_STAND, 1)
    try:
        stand = int(stand) if not isinstance(stand, bool) else 1        # auch 2.0 oder "2" aus fremder Hand
    except (TypeError, ValueError, OverflowError):
        stand = 1
    for s in range(max(stand, 1) + 1, VORGABEN_STAND + 1):       # einmal anhängen, was neu dazukam
        for neu in NEUE_VORGABEN.get(s, ()):
            if all(x.name.casefold() != neu.name.casefold() for x in liste):
                liste.append(neu)
    name = extra.get(SCHLUESSEL_STANDARD)
    standard = next((i for i, d in enumerate(liste) if d.name == name), 0)
    return tuple(liste), standard


def laden(extra: dict, dokumente: Path) -> tuple[Optionen, str | None]:
    """Optionen aus den Einstellungen. Ändert `extra` bei der Übernahme des alten Bibliotheksordners (S66). Sucht
    keinen Slicer (das geschieht erst beim Öffnen, `Drucker.programm`)."""
    haupt, hinweis = ab.hauptordner_aus_einstellungen(extra, dokumente)
    liste, standard = drucker_laden(extra)
    oeffnen = extra.get(SCHLUESSEL_SLICER_OEFFNEN, True)
    farbig = extra.get(SCHLUESSEL_BODEN_FARBIG, False)
    # Stufe seit Block 131; ältere Einstellungen kennen nur das Kästchen (True = zweifarbig). Widersprechen sich beide
    # (ältere Version hat nur das Kästchen umgestellt), gilt das Kästchen; „Einlage“ bleibt nur bei falschem Kästchen.
    art = extra.get(SCHLUESSEL_FARBBODEN)
    if farbig is True:
        art = em.BODEN_ZWEIFARBIG
    elif not (isinstance(art, str) and art in em.BODEN_ARTEN) or art == em.BODEN_ZWEIFARBIG:
        art = em.BODEN_AUS
    try:
        dicke = float(extra.get(SCHLUESSEL_FARBSCHICHT, em.FARBSCHICHT_MM))
    except (TypeError, ValueError):
        dicke = em.FARBSCHICHT_MM
    dicke = min(max(dicke, em.FARBSCHICHT_MIN_MM), em.FARBSCHICHT_MAX_MM)
    modus = extra.get(SCHLUESSEL_FARBMODUS, "dunkel")
    exporte = extra.get(SCHLUESSEL_EXPORTE, 0)
    if isinstance(exporte, bool) or not isinstance(exporte, (int, float)) or exporte != exporte:
        exporte = 0
    letzte = extra.get(SCHLUESSEL_VERSIONSSUCHE_LETZTE, "")
    gezeigt = extra.get(SCHLUESSEL_SPENDE_VERSION, "")
    experte = extra.get(SCHLUESSEL_EXPERTENMODUS)
    leiste = extra.get(SCHLUESSEL_EINSATZ_LEISTE)
    return Optionen(haupt, liste, standard, si.aus_einstellungen(extra, dokumente),
                    oeffnen if isinstance(oeffnen, bool) else True,
                    art == em.BODEN_ZWEIFARBIG, dicke,
                    modus if modus in FARBMODI else "dunkel", sp.gewaehlt(extra),
                    einsatz_vorgaben=em.einsatz_vorgaben_pruefen(extra.get(SCHLUESSEL_EINSATZ_VORGABEN)),
                    rastung=ra.Einstellungen.aus_dict(extra.get(SCHLUESSEL_RASTUNG), ra.standard()),
                    vorschau_3d=extra.get(SCHLUESSEL_VORSCHAU_3D) is not False,
                    einsatz_leiste=leiste if leiste in EINSATZ_LEISTEN else EINSATZ_LEISTEN[0],
                    boden_einlage=art == em.BODEN_EINLAGE,
                    einlage_spiel_mm=em.einlage_spiel_begrenzt(extra.get(SCHLUESSEL_EINLAGE_SPIEL,
                                                                        em.EINLAGE_SPIEL_MM)),
                    versionssuche=extra.get(SCHLUESSEL_VERSIONSSUCHE) is not False,
                    versionssuche_letzte=letzte if isinstance(letzte, str) else "",
                    netzhinweis_gezeigt=extra.get(SCHLUESSEL_NETZHINWEIS) is True,
                    exporte=max(0, int(min(exporte, 10**9))),
                    spendenhinweis_aus=extra.get(SCHLUESSEL_SPENDE_AUS) is True,
                    spendenhinweis_version=gezeigt if isinstance(gezeigt, str) else "",
                    expertenmodus=bool(experte) if isinstance(experte, bool) else bool(EXPERTENMODUS_STANDARD)), hinweis


def schreiben(optionen: Optionen, extra: dict) -> None:
    extra[ab.SCHLUESSEL_HAUPTORDNER] = str(optionen.hauptordner)
    extra[SCHLUESSEL_DRUCKER] = [d.nach_dict() for d in optionen.drucker]
    extra[SCHLUESSEL_STANDARD] = optionen.standard_drucker.name
    extra[SCHLUESSEL_VORGABEN_STAND] = VORGABEN_STAND
    extra[SCHLUESSEL_SLICER_OEFFNEN] = optionen.slicer_oeffnen
    extra[SCHLUESSEL_BODEN_FARBIG] = optionen.bodenart == em.BODEN_ZWEIFARBIG
    extra[SCHLUESSEL_FARBBODEN] = optionen.bodenart
    extra[SCHLUESSEL_EINLAGE_SPIEL] = em.einlage_spiel_begrenzt(optionen.einlage_spiel_mm)
    extra[SCHLUESSEL_FARBSCHICHT] = optionen.farbschicht_mm
    extra[SCHLUESSEL_FARBMODUS] = optionen.farbmodus
    extra[SCHLUESSEL_EINSATZ_VORGABEN] = em.einsatz_vorgaben_pruefen(optionen.einsatz_vorgaben)
    extra[SCHLUESSEL_RASTUNG] = optionen.rastung.nach_dict()
    extra[SCHLUESSEL_VORSCHAU_3D] = bool(optionen.vorschau_3d)
    extra[SCHLUESSEL_EINSATZ_LEISTE] = (optionen.einsatz_leiste if optionen.einsatz_leiste in EINSATZ_LEISTEN
                                        else EINSATZ_LEISTEN[0])
    extra[SCHLUESSEL_VERSIONSSUCHE] = bool(optionen.versionssuche)
    extra[SCHLUESSEL_VERSIONSSUCHE_LETZTE] = optionen.versionssuche_letzte
    extra[SCHLUESSEL_NETZHINWEIS] = bool(optionen.netzhinweis_gezeigt)
    extra[SCHLUESSEL_EXPORTE] = int(optionen.exporte)
    extra[SCHLUESSEL_SPENDE_AUS] = bool(optionen.spendenhinweis_aus)
    extra[SCHLUESSEL_SPENDE_VERSION] = optionen.spendenhinweis_version
    extra[SCHLUESSEL_EXPERTENMODUS] = bool(optionen.expertenmodus)
    sp.waehlen(extra, optionen.sprache)              # Schlüssel `sprache`, fehlt bei „Wie Windows“
    extra[SCHLUESSEL_DRUCKBETT] = {"breite_mm": optionen.druckbett.breite_mm,
                                   "tiefe_mm": optionen.druckbett.tiefe_mm}
    extra[SCHLUESSEL_MINDESTMODUL] = optionen.mindestmodul_mm
    si.in_einstellungen(optionen.sicherung, extra)
