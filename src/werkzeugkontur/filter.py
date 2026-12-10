# SPDX-License-Identifier: GPL-3.0-or-later
"""Filter der Bibliothekslisten (S98): Zustand je Liste und die Prüfung, ob ein Objekt durchkommt.

Die Filter wirken zusätzlich zur Suche (S49, `suche.py`), also als UND. Jedes Kriterium ist für sich aktiv oder
nicht; `anzahl_aktiv` zählt die aktiven für den Knopf „Filter (n)“. Mehrere Tags gelten als ODER: ein Treffer
genügt.

Arten und Kriterien:
- Werkzeug: Kategorie, Hersteller, Tags (auch das abgeleitete „neu“), Länge und Breite von–bis in mm, nur unbenutzte
  (in keinem Einsatz), Höhe fehlt, ohne „nicht mehr verwenden“
- Einsatz: Größe in Einheiten von–bis (Breite und Tiefe müssen beide im Bereich liegen, die Lage des Bins spielt
  so keine Rolle), Höhe in Einheiten von–bis (automatische Höhe aus den Taschen), Tags, nur unbenutzte (in keiner
  Schublade), mit Fächern ja/nein, Bauart Gridfinity oder flach (Block 146). Größe und Höhe in Einheiten gelten nur
  für Gridfinity-Bins, flache Einsätze kommen da immer durch
- Schublade: Tags, Schrank (Ort und Nummer, weil „Schrank 1“ an mehreren Orten stehen kann)

Grenzen: von und bis gelten einschließlich, gemessen am Wert, wie die Liste ihn zeigt (mm auf eine Stelle gerundet).
Eine leere Grenze (None) ist offen. Steht von über bis, gilt der Bereich dazwischen (die Grenzen werden getauscht).

Teure Werte rechnet der Aufrufer nur, solange ihr Kriterium aktiv ist: Die Bezüge („unbenutzt“) stehen in `Bezuege`
und werden dort beim ersten Bedarf einmal berechnet, die Maße eines Werkzeugs merkt sich `masse` je Kontur, die
automatische Höhe eines Einsatzes liefert `Bezuege.einsatz_hoehe` und merkt sie sich je Datei.

Ohne Qt.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, fields, replace

from .bezuege import werkzeuge_im_einsatz

WERKZEUG, EINSATZ, SCHUBLADE = "werkzeug", "einsatz", "schublade"

# Bauart eines Einsatzes (Block 146), wie `gridmass.BAUARTEN` aus Spur A; hier als Text, damit der Filter auch ohne
# das Modellfeld läuft
BAUART_GRIDFINITY, BAUART_FLACH = "gridfinity", "flach"

Bereich = tuple[float | None, float | None]
OFFEN: Bereich = (None, None)

# Kriterien je Art, in der Reihenfolge des Klappfelds
KRITERIEN = {
    WERKZEUG: ("kategorie", "hersteller", "tags", "laenge", "breite", "nur_unbenutzt", "hoehe_fehlt",
               "ohne_nicht_verwenden"),
    EINSATZ: ("bauart", "groesse", "hoehe", "tags", "nur_unbenutzt", "faecher"),
    SCHUBLADE: ("tags", "schrank"),
}


@dataclass
class Filterzustand:
    """Filter einer Liste. Felder, die nicht zur Art gehören, bleiben unbeachtet."""
    art: str = WERKZEUG
    kategorie: str | None = None                # gespeicherter Schlüssel (auch OHNE_KATEGORIE)
    hersteller: str | None = None
    tags: list[str] = field(default_factory=list)   # ODER; verglichen ohne Groß- und Kleinschreibung
    laenge: Bereich = OFFEN                     # mm
    breite: Bereich = OFFEN                     # mm
    nur_unbenutzt: bool = False
    hoehe_fehlt: bool = False
    ohne_nicht_verwenden: bool = False
    groesse: Bereich = OFFEN                    # Einheiten, gilt für Breite und Tiefe des Bins
    hoehe: Bereich = OFFEN                      # Einheiten
    faecher: bool | None = None                 # None: egal
    bauart: str | None = None                   # Block 146: BAUART_GRIDFINITY, BAUART_FLACH oder None (alle)
    schrank: tuple[str, int] | None = None      # (Ort-Schlüssel, Nummer), siehe `schrank_schluessel`

    def kriterien(self) -> list[str]:
        """Namen der aktiven Kriterien dieser Art."""
        return [k for k in KRITERIEN.get(self.art, ())
                if (getattr(self, k) is not None if k in ("faecher", "bauart") else _aktiv(getattr(self, k)))]

    def anzahl_aktiv(self) -> int:
        return len(self.kriterien())

    @property
    def aktiv(self) -> bool:
        return bool(self.kriterien())

    def zuruecksetzen(self) -> None:
        """Alle Kriterien aufheben; die Art bleibt."""
        leer = Filterzustand(self.art)
        for f in fields(self):
            setattr(self, f.name, getattr(leer, f.name))

    def kopie(self) -> Filterzustand:
        return replace(self, tags=list(self.tags))


def _aktiv(wert) -> bool:
    if isinstance(wert, tuple) and len(wert) == 2 and not isinstance(wert[0], str):
        return wert[0] is not None or wert[1] is not None          # Bereich
    if isinstance(wert, list):
        return bool(wert)
    if isinstance(wert, bool):
        return wert
    return wert is not None


def anzahl_aktiv(zustand: Filterzustand) -> int:
    """Zahl der aktiven Filter für den Knopf „Filter (n)“."""
    return zustand.anzahl_aktiv()


def im_bereich(wert: float | None, bereich: Bereich, stellen: int = 1) -> bool:
    """Liegt der Wert (gerundet wie angezeigt) im Bereich? Offene Grenzen passen immer; ohne Wert passt nur ein ganz
    offener Bereich."""
    von, bis = bereich
    if von is None and bis is None:
        return True
    if wert is None:
        return False
    if von is not None and bis is not None and von > bis:
        von, bis = bis, von
    w = round(float(wert), stellen)
    return (von is None or w >= round(von, stellen)) and (bis is None or w <= round(bis, stellen))


def _schluessel(tag: str) -> str:
    return " ".join(str(tag).split()).casefold()


def traegt_einen(tags: Iterable[str], gesucht: Iterable[str]) -> bool:
    """Trägt die Liste mindestens einen der gesuchten Tags? Ohne gesuchte: immer."""
    gesucht = {_schluessel(t) for t in gesucht}
    return not gesucht or any(_schluessel(t) in gesucht for t in tags)


def schrank_schluessel(ort: str, nr: int) -> tuple[str, int]:
    from .schubladen import ort_schluessel
    return ort_schluessel(ort), int(nr)


# Teure Werte, einmal berechnet

_MASSE: dict[str, tuple[object, tuple[float, float]]] = {}


def masse(e) -> tuple[float, float]:
    """Länge und Breite eines Werkzeugs, gemerkt je Kennung, solange die Außenkontur dieselbe ist (`Eintrag.masse`
    tastet die Kontur bei jedem Zugriff neu ab)."""
    gemerkt = _MASSE.get(e.kennung)
    if gemerkt is not None and gemerkt[0] is e.aussen:
        return gemerkt[1]
    m = e.masse
    _MASSE[e.kennung] = (e.aussen, m)
    return m


class Bezuege:
    """Bezüge für „nur unbenutzte“ und die automatische Höhe der Einsätze. Die Quellen sind Funktionen (oder fertige
    Mengen), die erst beim ersten Bedarf einmal gerufen werden; danach gilt das Ergebnis, bis der Besitzer ein neues
    Objekt anlegt (nach `laden` oder einer Änderung der Ordner).

    - `einsaetze`: Einsätze (`ablage.Datei`) oder Funktion dafür; daraus die Menge der benutzten Werkzeuge
    - `bestand`: `schubladen.Bestand` oder Funktion dafür; daraus die Menge der benutzten Einsätze
    - `hoehe`: Funktion Datei -> Höhe in Einheiten (automatisch aus den Taschen); gemerkt je Kennung
    - `werkzeuge_benutzt`, `einsaetze_benutzt`: fertige Mengen oder Funktionen dafür statt der Ableitung aus
      `einsaetze` bzw. `bestand`, etwa wenn ein offener, ungespeicherter Einsatz mitzählt"""

    def __init__(self, einsaetze=None, bestand=None, hoehe: Callable | None = None,
                 werkzeuge_benutzt=None, einsaetze_benutzt=None) -> None:
        self._einsaetze = einsaetze
        self._bestand = bestand
        self._hoehe = hoehe
        self._quelle_werkzeuge = werkzeuge_benutzt
        self._quelle_einsaetze = einsaetze_benutzt
        self._werkzeuge_benutzt: set[str] | None = None
        self._einsaetze_benutzt: set[str] | None = None
        self._hoehen: dict[str, int | None] = {}

    @staticmethod
    def _wert(quelle):
        return quelle() if callable(quelle) else quelle

    @property
    def werkzeuge_benutzt(self) -> set[str]:
        """Kennungen der Werkzeuge, die in mindestens einem Einsatz liegen."""
        if self._werkzeuge_benutzt is None and self._quelle_werkzeuge is not None:
            self._werkzeuge_benutzt = set(self._wert(self._quelle_werkzeuge))
        if self._werkzeuge_benutzt is None:
            dateien = self._wert(self._einsaetze)
            dateien = getattr(dateien, "dateien", dateien) or []
            self._werkzeuge_benutzt = {k for d in dateien for k, _n in werkzeuge_im_einsatz(d.daten)}
        return self._werkzeuge_benutzt

    @property
    def einsaetze_benutzt(self) -> set[str]:
        """Kennungen der Einsätze, die in mindestens einer Schublade liegen."""
        if self._einsaetze_benutzt is None and self._quelle_einsaetze is not None:
            self._einsaetze_benutzt = set(self._wert(self._quelle_einsaetze))
        if self._einsaetze_benutzt is None:
            bestand = self._wert(self._bestand)
            schubladen = getattr(bestand, "schubladen", None) or []
            self._einsaetze_benutzt = {p.kennung for s in schubladen for p in s.einsaetze}
        return self._einsaetze_benutzt

    def einsatz_hoehe(self, datei) -> int | None:
        """Höhe in Einheiten: die eingestellte, sonst die automatische aus den Taschen (gemerkt)."""
        hoehe = datei.daten.get("hoehe") if isinstance(datei.daten, dict) else None
        if hoehe is not None:
            try:
                return int(hoehe)
            except (TypeError, ValueError):
                return None
        if datei.kennung not in self._hoehen:
            try:
                self._hoehen[datei.kennung] = self._hoehe(datei) if self._hoehe is not None else None
            except (ValueError, KeyError, TypeError):
                self._hoehen[datei.kennung] = None
        return self._hoehen[datei.kennung]


# Prüfung je Art

def werkzeug_passt(e, zustand: Filterzustand, bezuege: Bezuege | None = None, jetzt_=None) -> bool:
    """`e` ist ein `bibliothek.Eintrag`."""
    z = zustand
    if z.kategorie is not None and e.kategorie != z.kategorie:
        return False
    if z.hersteller is not None:
        k = getattr(e, "katalog", None)
        if k is None or _schluessel(k.hersteller) != _schluessel(z.hersteller):
            return False
    if z.ohne_nicht_verwenden and e.nicht_verwenden:
        return False
    if z.hoehe_fehlt and e.hoehe_mm is not None:
        return False
    if z.tags and not traegt_einen(e.chips(jetzt_), z.tags):
        return False
    if z.laenge != OFFEN or z.breite != OFFEN:
        laenge, breite = masse(e)
        if not (im_bereich(laenge, z.laenge) and im_bereich(breite, z.breite)):
            return False
    if z.nur_unbenutzt and bezuege is not None and e.kennung in bezuege.werkzeuge_benutzt:
        return False
    return True


def bauart(daten) -> str:
    """Bauart eines Einsatzes aus dem Rohinhalt der JSON (Block 146): Fehlt der Schlüssel (ältere Dateien) oder hat
    der Bin Fächer, ist er Gridfinity, wie `einsatzmodell.Einsatz.flach`."""
    from .faecher import SCHLUESSEL as FAECHER
    if not isinstance(daten, dict):
        return BAUART_GRIDFINITY
    return BAUART_FLACH if daten.get("bauart") == BAUART_FLACH and daten.get(FAECHER) is None else BAUART_GRIDFINITY


def einsatz_passt(datei, zustand: Filterzustand, bezuege: Bezuege | None = None) -> bool:
    """`datei` ist eine `ablage.Datei` aus dem Ordner Einsätze (Rohinhalt, ohne geladenes Modell)."""
    from .faecher import SCHLUESSEL as FAECHER
    from .suche import datei_tags
    z = zustand
    daten = datei.daten if isinstance(datei.daten, dict) else {}
    art = bauart(daten)
    if z.bauart is not None and art != z.bauart:
        return False
    if z.tags and not traegt_einen(datei_tags(datei), z.tags):
        return False
    if z.faecher is not None and (daten.get(FAECHER) is not None) != z.faecher:
        return False
    gridfinity = art == BAUART_GRIDFINITY       # Größe und Höhe in Einheiten gelten nur für Gridfinity-Bins
    if gridfinity and z.groesse != OFFEN:
        try:
            b, t = int(daten.get("breite", 1)), int(daten.get("tiefe", 1))
        except (TypeError, ValueError):
            return False
        if not (im_bereich(b, z.groesse, 0) and im_bereich(t, z.groesse, 0)):
            return False
    if gridfinity and z.hoehe != OFFEN:
        h = bezuege.einsatz_hoehe(datei) if bezuege is not None else daten.get("hoehe")
        if not im_bereich(h, z.hoehe, 0):
            return False
    if z.nur_unbenutzt and bezuege is not None and datei.kennung in bezuege.einsaetze_benutzt:
        return False
    return True


def schublade_passt(s, zustand: Filterzustand) -> bool:
    """`s` ist eine `schubladen.Schublade`."""
    z = zustand
    if z.tags and not traegt_einen(getattr(s, "tags", []), z.tags):
        return False
    if z.schrank is not None and schrank_schluessel(s.ort, s.schrank) != tuple(z.schrank):
        return False
    return True


def passt(objekt, zustand: Filterzustand, bezuege: Bezuege | None = None) -> bool:
    """Kommt das Objekt durch den Filter seiner Art?"""
    if zustand.art == WERKZEUG:
        return werkzeug_passt(objekt, zustand, bezuege)
    if zustand.art == EINSATZ:
        return einsatz_passt(objekt, zustand, bezuege)
    return schublade_passt(objekt, zustand)


# Werte für das Klappfeld, aus den vorhandenen Daten

def hersteller_werte(eintraege: Iterable) -> list[str]:
    """Hersteller der Werkzeuge, eindeutig ohne Groß- und Kleinschreibung (erste Schreibweise), sortiert."""
    gesehen: dict[str, str] = {}
    for e in eintraege:
        k = getattr(e, "katalog", None)
        name = " ".join(k.hersteller.split()) if k is not None and k.hersteller else ""
        if name:
            gesehen.setdefault(name.casefold(), name)
    return sorted(gesehen.values(), key=str.casefold)


def schrank_werte(bestand) -> list[tuple[tuple[str, int], str]]:
    """Schränke des Bestands als (Schlüssel, Anzeige „Werkstatt › Schrank 2 (Rollwagen)“), sortiert wie der Baum."""
    from .schubladen import PFEIL
    return [(schrank_schluessel(ort, nr), PFEIL.join((ort, bestand.schrank_text(ort, nr))))
            for ort, schraenke in bestand.baum() for nr, _bem, _liste in schraenke]


def werkzeug_werte(bib) -> dict:
    """Werte des Klappfelds für Werkzeuge aus der Bibliothek (`FilterKnopf.werte_setzen(**…)`): Kategorien als
    (Schlüssel, Anzeige) in der Reihenfolge der Liste, dann „Ohne Kategorie“ und benutzte Kategorien außerhalb der
    Liste; Hersteller; Tags mit „neu“ vorn und nur die benutzten (S11a)."""
    from .bibliothek import OHNE_KATEGORIE, TAG_NEU, kategorie_anzeige, tag_schluessel
    from .katalogliste import tagliste
    if bib is None:
        return {"kategorien": [], "hersteller": [], "tags": [TAG_NEU]}
    eintraege = list(bib.eintraege.values())
    kategorien = [*bib.kategorien, OHNE_KATEGORIE]
    kategorien += sorted({e.kategorie for e in eintraege} - set(kategorien), key=str.casefold)
    benutzt = {tag_schluessel(t) for e in eintraege for t in e.tags}
    tags = [TAG_NEU, *(t for t in tagliste(eintraege) if tag_schluessel(t) in benutzt)]
    return {"kategorien": [(k, kategorie_anzeige(k)) for k in kategorien], "hersteller": hersteller_werte(eintraege),
            "tags": tags}


_GELESEN: dict[str, tuple[tuple, object]] = {}


def _stand(ordner) -> tuple:
    """Stand eines Ordners: Name, Änderungszeit und Größe jeder Datei darin (billig, ohne sie zu lesen)."""
    import os
    try:
        with os.scandir(ordner) as eintraege:
            return tuple(sorted((e.name, e.stat().st_mtime_ns, e.stat().st_size) for e in eintraege if e.is_file()))
    except OSError:
        return ()


def gelesen(ordner, lesen: Callable):
    """`lesen()` für den Ordner, gemerkt, solange sich keine Datei darin ändert. So kostet „nur unbenutzte“ bei jedem
    Tastendruck nur einen Blick auf die Dateiliste, nicht das Einlesen aller Einsätze oder Schubladen."""
    schluessel = str(ordner)
    stand = _stand(ordner)
    gemerkt = _GELESEN.get(schluessel)
    if gemerkt is not None and gemerkt[0] == stand:
        return gemerkt[1]
    wert = lesen()
    _GELESEN[schluessel] = (stand, wert)
    return wert


def einsaetze_gelesen(ablage) -> list:
    """Einsätze (`ablage.Datei`) des Hauptordners, neu gelesen nur nach einer Änderung im Ordner (`gelesen`)."""
    if ablage is None:
        return []
    from .ablage import einsaetze as lesen
    return gelesen(ablage.einsaetze, lambda: lesen(ablage)).dateien


def bestand_gelesen(ablage):
    """Schubladen des Hauptordners (`schubladen.Bestand`), neu gelesen nur nach einer Änderung im Ordner."""
    if ablage is None:
        return None
    from .schubladen import lesen
    return gelesen(ablage.schubladen, lambda: lesen(ablage.schubladen))


def werkzeuge_benutzt(dateien, offen=None) -> set[str]:
    """Werkzeuge, die in einem der Einsätze liegen. `offen` ist ein geladener Einsatz (`einsatzmodell.Einsatz`), der
    gerade bearbeitet wird: Er zählt so, wie er am Bildschirm steht, seine Datei nicht (auch ungespeichert)."""
    ausser = getattr(offen, "kennung", None)
    menge = {k for d in dateien if d.kennung != ausser for k, _n in werkzeuge_im_einsatz(d.daten)}
    if offen is not None:
        menge |= {p.kennung for p in offen.werkzeuge}
    return menge


def einsaetze_benutzt(bestand, offen=None) -> set[str]:
    """Einsätze, die in einer Schublade liegen. `offen` ist die Schublade, die der Planer gerade bearbeitet: Sie
    zählt so, wie sie am Bildschirm steht, ihre gespeicherte Fassung nicht."""
    ausser = getattr(offen, "kennung", None)
    menge = {p.kennung for s in (getattr(bestand, "schubladen", None) or []) if s.kennung != ausser
             for p in s.einsaetze}
    if offen is not None:
        menge |= {p.kennung for p in offen.einsaetze}
    return menge


def bezuege_aus_ablage(ablage, hoehe: Callable | None = None, offen=None) -> Bezuege:
    """Bezüge aus dem Hauptordner: Einsätze und Schubladen werden erst beim ersten Bedarf gelesen, und nur dann neu,
    wenn sich im Ordner etwas geändert hat (`gelesen`). `offen`: ein Einsatz am Bildschirm, der mitzählt."""
    return Bezuege(einsaetze=lambda: einsaetze_gelesen(ablage), bestand=lambda: bestand_gelesen(ablage), hoehe=hoehe,
                   werkzeuge_benutzt=lambda: werkzeuge_benutzt(einsaetze_gelesen(ablage), offen))
