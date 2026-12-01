# SPDX-License-Identifier: GPL-3.0-or-later
"""Suche durch alle Ebenen der Bibliotheken (S49).

Die Suche zerlegt den Text an Leerzeichen in Wörter. Ein Wort passt, wenn es ohne Groß- und Kleinschreibung in
einem Feld vorkommt (Teilwort genügt, wie bei der Artikelnummer „03 02“). Ein Objekt ist ein Treffer, wenn jedes
Wort passt, und zwar auf das Objekt selbst oder auf etwas, das es enthält. Jedes Wort zählt dabei für sich:
„Wera Rollwagen“ findet eine Schublade im Schrank mit der Bemerkung „Rollwagen“, die ein Werkzeug von Wera enthält.

Eigene Felder:
- Werkzeug: Name, Kategorie, Hersteller, Artikelnummer, Bezeichnung, Größe, Tags (S11a; auch das abgeleitete „neu“)
- Einsatz: Name, Bemerkung, Tags (Block 104); enthält Werkzeuge
- Schublade: Ort, „Schrank N“ mit Bemerkung des Schranks, „Schublade N“ mit Bemerkung, Tags; enthält Einsätze (mit
  ihren Werkzeugen); lose Werkzeuge alter Dateien zählen nicht mehr (S87)

Schrank und Nummer stehen als Text „Schrank 2“ und „Schublade 3“ da. Ein Wort „2“ passt deshalb auch auf
„Schublade 12“; das bleibt so, weil Artikelnummern Teilwörter brauchen.

Passt ein Treffer schon mit seinen eigenen Feldern, hat er keinen Grund. Sonst nennt der Grund, was ihn trägt:
„enthält: Ringschlüssel 10 mm (Wera)“, „Einsatz „Ringschlüssel 8–13“ enthält: …“.

Ohne Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .bezuege import werkzeuge_im_einsatz
from .sprache import tx

HOECHSTENS = 3                      # Namen je Gruppe im Grund, danach „und N weitere“


def enthaelt() -> str:
    """Vorsatz im Grund: „enthält“ in der Sprache der Oberfläche (beim Aufruf geholt, nie beim Import)."""
    return tx("allgemein.suche.enthaelt")


def __getattr__(name: str):
    if name == "ENTHAELT":                  # alter Name der Konstante, jetzt in der aktiven Sprache
        return enthaelt()
    raise AttributeError(name)


def woerter(text: str) -> list[str]:
    """Suchwörter: an Leerzeichen getrennt, ohne Groß- und Kleinschreibung, doppelte nur einmal."""
    return list(dict.fromkeys(text.casefold().split()))


# Felder der Objekte

def werkzeug_felder(e, jetzt_=None) -> list[str]:
    """Name, Kategorie, Katalogfelder und Chips (Tags und abgeleitetes „neu“) eines Bibliothekseintrags
    (`bibliothek.Eintrag`). `jetzt_` ist für Tests einsetzbar."""
    from .bibliothek import kategorie_anzeige
    anzeige = kategorie_anzeige(e.kategorie)          # „Ohne Kategorie“ auch in der Sprache der Oberfläche finden
    felder = [e.name, e.kategorie, *([anzeige] if anzeige != e.kategorie else []), *e.chips(jetzt_)]
    k = getattr(e, "katalog", None)
    if k is not None:
        felder += [k.hersteller, k.artikelnummer, k.bezeichnung, k.groesse]
    return [f for f in felder if f]


def werkzeug_bezeichnung(e) -> str:
    """„Ringschlüssel 10 mm (Wera)“: Name mit Hersteller, wenn der nicht schon im Namen steht."""
    k = getattr(e, "katalog", None)
    hersteller = k.hersteller.strip() if k is not None else ""
    if hersteller and hersteller.casefold() not in e.name.casefold():
        return f"{e.name} ({hersteller})"
    return e.name


# Baum aus Knoten: eigene Felder und enthaltene Knoten

@dataclass
class Knoten:
    felder: list[str]
    bezeichnung: str                # so erscheint er im Grund des Objekts darüber
    vorsatz: str = field(default_factory=enthaelt)      # „enthält“
    kinder: list[Knoten] = field(default_factory=list)

    def eigene(self, woerter_: list[str]) -> set[str]:
        text = "\n".join(self.felder).casefold()
        return {w for w in woerter_ if w in text}

    def abgedeckt(self, woerter_: list[str]) -> set[str]:
        """Wörter, die der Knoten selbst oder etwas darin trägt."""
        treffer = self.eigene(woerter_)
        rest = [w for w in woerter_ if w not in treffer]
        for kind in self.kinder:
            if not rest:
                break
            treffer |= kind.abgedeckt(rest)
            rest = [w for w in rest if w not in treffer]
        return treffer


def _namen(namen: list[str]) -> str:
    liste = tx("befunde.trenner").join
    if len(namen) <= HOECHSTENS:
        return liste(namen)
    return tx("allgemein.suche.namen_und_weitere", namen=liste(namen[:HOECHSTENS]), n=len(namen) - HOECHSTENS)


def grund(knoten: Knoten, woerter_: list[str]) -> str:
    """Grund für einen Treffer; leer, wenn die eigenen Felder alle Wörter tragen."""
    rest = [w for w in woerter_ if w not in knoten.eigene(woerter_)]
    if not rest:
        return ""
    # Ein enthaltener Knoten, der alle übrigen Wörter trägt, genügt als Grund
    tragende = [k for k in knoten.kinder if k.abgedeckt(rest)]
    ganz = [k for k in tragende if len(k.abgedeckt(rest)) == len(rest)]
    if ganz:
        tragende = ganz
    gruppen: dict[str, list[str]] = {}
    ketten: list[str] = []
    for kind in tragende:
        unterrest = [w for w in rest if w in kind.abgedeckt(rest)]
        weiter = grund(kind, unterrest)
        if weiter:
            ketten.append(f"{kind.bezeichnung} {weiter}")
        else:
            gruppen.setdefault(kind.vorsatz, []).append(kind.bezeichnung)
    teile = [tx("allgemein.suche.grund", vorsatz=vorsatz, namen=_namen(namen)) for vorsatz, namen in gruppen.items()]
    if len(ketten) > HOECHSTENS:
        ketten = ketten[:HOECHSTENS] + [tx("allgemein.suche.und_weitere", n=len(ketten) - HOECHSTENS)]
    text = ""
    for t in teile + ketten:
        text = tx("allgemein.suche.gruende", erster=text, zweiter=t) if text else t
    return text


def treffer(knoten: Knoten, text: str) -> str | None:
    """Grund, wenn der Knoten zur Suche passt („“ bei direktem Treffer oder leerer Suche); sonst None."""
    w = woerter(text)
    if not w:
        return ""
    if len(knoten.abgedeckt(w)) < len(w):
        return None
    return grund(knoten, w)


# Knoten der drei Ebenen

def werkzeug_knoten(kennung: str, eintraege: dict, vorsatz: str | None = None) -> Knoten:
    vorsatz = vorsatz or enthaelt()
    e = eintraege.get(kennung)
    if e is None:
        return Knoten([kennung], tx("allgemein.suche.werkzeug_fehlt", kennung=kennung), vorsatz)
    return Knoten(werkzeug_felder(e), werkzeug_bezeichnung(e), vorsatz)


def datei_tags(datei) -> list[str]:
    """Tags einer `ablage.Datei` (Einsatz) aus dem Rohinhalt, bereinigt; ohne Schlüssel keine (Block 104)."""
    from .bibliothek import tags_bereinigen
    return tags_bereinigen(datei.daten.get("tags")) if isinstance(datei.daten, dict) else []


def einsatz_knoten(datei, eintraege: dict) -> Knoten:
    """`datei` ist eine `ablage.Datei` aus dem Ordner Einsätze."""
    bemerkung = datei.daten.get("bemerkung") if isinstance(datei.daten, dict) else ""
    quelle = eintraege
    if isinstance(datei.daten, dict) and datei.daten.get("staende"):
        # gelöschte Werkzeuge mit übernommenem Stand (Block 109) bleiben unter ihrem alten Namen findbar
        from . import einsatzmodell as em
        try:
            wirksam = em.wirksame_eintraege(em.Einsatz.aus_json(datei.daten), eintraege)
        except (ValueError, KeyError, TypeError):
            wirksam = {}
        fehlend = {k: e for k, e in wirksam.items() if eintraege.get(k) is None}
        if fehlend:
            quelle = {**dict(getattr(eintraege, "eintraege", eintraege)), **fehlend}
    kinder = [werkzeug_knoten(k, quelle) for k, _n in werkzeuge_im_einsatz(datei.daten)]
    return Knoten([datei.name, bemerkung if isinstance(bemerkung, str) else "", *datei_tags(datei)],
                  tx("allgemein.suche.einsatz", name=datei.name), enthaelt(), kinder)


def schublade_knoten(s, bestand, einsaetze, eintraege: dict) -> Knoten:
    """`s` ist eine `schubladen.Schublade`, `einsaetze` das `ablage.Verzeichnis` der Einsätze."""
    kinder = []
    for p in s.einsaetze:
        d = einsaetze.finden(p.kennung)
        kinder.append(einsatz_knoten(d, eintraege) if d is not None
                      else Knoten([p.kennung], tx("allgemein.suche.einsatz_fehlt", kennung=p.kennung)))
    # Schrank und Schublade wie angezeigt (in der Sprache) und zusätzlich deutsch, damit „Schrank 2“ immer passt
    schrank = tx("schubladen.anzeige.schrank", nr=s.schrank)
    schublade = tx("schubladen.anzeige.schublade", nr=s.nummer)
    deutsch = [t for t in (f"Schrank {s.schrank}", f"Schublade {s.nummer}") if t not in (schrank, schublade)]
    felder = [s.ort, schrank, bestand.schrank_bemerkung(s.ort, s.schrank), schublade, *deutsch,
              s.bemerkung, *getattr(s, "tags", [])]
    return Knoten(felder, bestand.anzeige(s), enthaelt(), kinder)


# Suche je Reiter: Kennung des Treffers und Grund, in der Reihenfolge der Eingabe

def werkzeuge(eintraege: dict, text: str) -> dict[str, str]:
    ergebnis = {}
    for kennung in eintraege:
        g = treffer(werkzeug_knoten(kennung, eintraege), text)
        if g is not None:
            ergebnis[kennung] = g
    return ergebnis


def einsaetze(dateien, eintraege: dict, text: str) -> dict[str, str]:
    """`dateien`: die `ablage.Datei`-Objekte des Ordners Einsätze."""
    ergebnis = {}
    for d in dateien:
        g = treffer(einsatz_knoten(d, eintraege), text)
        if g is not None:
            ergebnis[d.kennung] = g
    return ergebnis


def schubladen(bestand, einsaetze_, eintraege: dict, text: str) -> dict[str, str]:
    """Schubladen des Bestands, die passen, mit Grund."""
    ergebnis = {}
    for s in bestand.schubladen:
        g = treffer(schublade_knoten(s, bestand, einsaetze_, eintraege), text)
        if g is not None:
            ergebnis[s.kennung] = g
    return ergebnis
