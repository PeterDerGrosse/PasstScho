# SPDX-License-Identifier: GPL-3.0-or-later
"""Inventar der Bedienelemente (Gegenprobe zum Oberflächen-Umbau, Lastenheft 3.12, Blöcke 113–118).

Baut das Hauptfenster ohne Bildschirm mit leerer Ablage in einem Temp-Ordner und erfasst je Bereich alle Widgets und
QActions, die als Attribut an der Ansicht hängen (`self.<name>`, auch private), dazu die Werte von Dicts mit Widgets
(`werkzeug_knoepfe[zeiger]`), eine Ebene tiefer Knöpfe und Aktionen in eigenen Klassen (`vorschau.knopf_zuruecksetzen`)
und die Reiterknöpfe der Bibliotheken (`bibliotheken.reiter[0]`). Ein Objekt unter mehreren Namen steht unter jedem
Namen im Inventar (Alias). Listen fehlen: ihre Glieder hängen alle auch unter eigenem Namen.

Bereiche: erfassung (Hauptfenster), bibliotheken (Leiste) mit bibliotheken.werkzeuge / .einsaetze / .schubladen,
einsatz (`fenster.einsatz_ansicht`), schublade (`fenster.schublade_ansicht`).

Geprüft wird je Eintrag (`pruefen`):
- Existenz: Attribut oder Schlüssel da. Fehlt nur ein Name und hängt dasselbe Objekt unter einem Alias weiter, ist
  das kein Verlust; zeigen zwei Alias-Namen auf verschiedene Objekte, ist eines ersetzt worden.
- Typfamilie: eigene Klassen müssen in der Vererbung des neuen Objekts vorkommen (Regler bleibt Regler oder
  Unterklasse); QPushButton ↔ QToolButton gleichwertig; QWidget/QFrame/QGroupBox/… sind eine Behälterfamilie;
  QCheckBox darf ein eigener, ankreuzbarer QAbstractButton werden.
- Anbindung: Widget lebt und hängt über `parentWidget()` am Fenster. Ein Menü zählt nur, wenn es selbst am Fenster
  hängt oder über `menuAction()` bzw. `setMenu` an einem angebundenen Widget; ein Dialog nur über seine Eltern.
- Layout: das Widget und jeder Vorfahr bis zum Fenster stehen (auch verschachtelt) im Layout ihres Elternteils, sonst
  ist es ein verwaister Rest (etwa nach `layout.replaceWidget` am Widget oder an seinem Behälter). QSplitter, QStackedWidget, QScrollArea, QTabWidget und QMainWindow gelten als
  Behälter ohne Layout. Widgets, die schon beim Start frei liegen (Überlagerungen in der Bildfläche), stehen mit
  `layoutfrei: true` im Inventar und sind ausgenommen.
- Versteckt: nur `hide()` am Widget selbst (nicht an Behältern, eine eingeklappte Gruppe ist kein Verlust).
- Aktionen: dieselben Kürzel, dieselbe Sichtbarkeit, Aktivität und `shortcutContext()` beim Start; weiter
  eingebunden (an einem angebundenen Widget, an einem Knopf über `aktion`/`defaultAction()` oder in einem der
  Rechtsklickmenüs mit Baufunktion ohne `exec`, siehe `KONTEXTMENUES`).
- Kürzel an Aktionen ohne Attribut: je Kürzel mindestens so viele wie im Inventar.
- Kein Kürzel ist in einem Bereich doppelt belegt (zwei aktive Aktionen, die zugleich greifen würden).

Bekannte Grenzen:
- Rechtsklickmenüs baut der Test nur für die leere Fläche der Draufsicht im Einsatz auf. Menüs, die eine Auswahl
  oder geladene Daten brauchen (Elemente im Einsatz wie Tasche, Mulde, Wand, Fach, Öffnung; der Planer ohne
  Schublade; Listen der Bibliotheken; Werkzeugliste der Erfassung; Verweislisten; 3D-Vorschau), nicht: deren
  Aktionen prüft er nur auf Existenz, Typ und Kürzel.
- Doppelte Kürzel vergleicht er nur unter Aktionen, die im leeren Startzustand aktiv sind; Kürzel, die erst mit
  Auswahl greifen (Entf, R, Strg+D …), bleiben außen vor.
- Behälterfamilie: QWidget, QFrame, QGroupBox, QToolBox, QTabWidget, QScrollArea, QStackedWidget und QSplitter
  dürfen untereinander wechseln; eigene Verbund-Elemente auf QWidget/QFrame-Basis nur zu Klassen gleichen Namens.
- Tasten, die ein `keyPressEvent` direkt auswertet (Pfeiltasten, Entf in Szenen …), sind keine QActions und fehlen.
- Inhalte von Dialogen, die erst beim Öffnen entstehen (Export, Druckauftrag, Optionen …), fehlen.
- Texte prüft der Test nicht, neue Elemente stören nicht.

Ausnahmen in tests/daten/ui_inventar_ausnahmen.json, je Schlüssel eine Begründung mit Ersatz:
- "<eintrag>": Element bewusst gestrichen, alle Prüfungen aus.
- "versteckt:<eintrag>", "typ:<eintrag>", "kuerzel:<eintrag>": nur diese Prüfung aus.
- "kuerzel:<Taste>": Kürzel an einer Aktion ohne Attribut entfällt.

Neu erzeugen (nur bewusst): `.venv/Scripts/python.exe werkzeug/ui_inventar.py`. Das Skript prüft zuerst gegen das
vorhandene Inventar samt Ausnahmen und bricht bei Befunden ab; `--trotzdem` schreibt dennoch und listet die Verluste.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from enum import Enum
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
INVENTAR = PROJEKT / "tests" / "daten" / "ui_inventar.json"
AUSNAHMEN = PROJEKT / "tests" / "daten" / "ui_inventar_ausnahmen.json"
PRAEFIXE = ("versteckt:", "typ:", "kuerzel:")

# Ansichten anderer Bereiche: gehören nicht zur Erfassung, auch wenn das Hauptfenster sie hält.
WURZELN = ("bibliotheken", "bibliothek_ansicht", "einsaetze_ansicht", "schubladen_ansicht", "einsatz_ansicht",
           "schublade_ansicht")
KNOPF_FAMILIE = ("QPushButton", "QToolButton")     # gleichwertig: Umbau darf zwischen beiden wechseln
BEHAELTER = ("QWidget", "QFrame", "QGroupBox", "QToolBox", "QTabWidget", "QScrollArea", "QStackedWidget",
             "QSplitter")
KONTEXT_NAMEN = {0: "Widget", 1: "Fenster", 2: "Anwendung", 3: "WidgetMitKindern"}

# Rechtsklickmenüs mit Baufunktion ohne exec: (Bereich, Aufruf) → Liste der Aktionen (None = Trenner). Der Planer
# fehlt: `menue_aktionen` braucht eine geladene Schublade.
KONTEXTMENUES = (
    ("einsatz", lambda a: a.menue_aktionen(None)),                    # leere Fläche der Draufsicht
)


def bereiche(fenster) -> list[tuple[str, object]]:
    return [("einsatz", fenster.einsatz_ansicht), ("schublade", fenster.schublade_ansicht),
            ("bibliotheken.werkzeuge", fenster.bibliothek_ansicht),
            ("bibliotheken.einsaetze", fenster.einsaetze_ansicht),
            ("bibliotheken.schubladen", fenster.schubladen_ansicht),
            ("bibliotheken", fenster.bibliotheken), ("erfassung", fenster)]


def _zustaende(fenster):
    """Alle Bereiche und Reiter der Reihe nach zeigen (Generator: hält in jedem Zustand an)."""
    from werkzeugkontur.gui import BEREICH_BIBLIOTHEK
    for i in range(fenster.bereiche.count()):
        fenster.bereich_setzen(i)
        if i == BEREICH_BIBLIOTHEK:
            for r in range(len(fenster.bibliotheken.ansichten)):
                fenster.bibliotheken.reiter_setzen(r)
                yield f"{i}.{r}"
            fenster.bibliotheken.reiter_setzen(0)
        else:
            yield str(i)


def alle_bereiche_zeigen(fenster, app) -> None:
    """Jeden Bereich und Reiter einmal zeigen, falls etwas erst beim Zeigen entsteht; danach zurück in die Erfassung."""
    from werkzeugkontur.gui import BEREICH_ERFASSUNG
    fenster.show()
    app.processEvents()
    for _z in _zustaende(fenster):
        app.processEvents()
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    app.processEvents()


def _qt_klasse(obj) -> str:
    """Erste PySide6-Klasse in der Vererbung (AktionsKnopf → QPushButton)."""
    for k in type(obj).__mro__:
        if k.__module__.startswith("PySide6"):
            return k.__name__
    return type(obj).__name__


def _schluessel(k) -> str:
    if isinstance(k, Enum):
        return str(k.value)
    if isinstance(k, tuple):
        return ",".join(_schluessel(x) for x in k)
    return str(k)


def _bedienelement(v) -> bool:
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QWidget
    return isinstance(v, (QWidget, QAction))


def _aus_projekt(v) -> bool:
    return type(v).__module__.startswith("werkzeugkontur")


def _kandidaten(ansicht):
    """(attr, schluessel, objekt) für Attribute der Ansicht, ihre Dicts, eine Ebene tiefer (nur Knöpfe und Aktionen
    in eigenen Klassen) und die Reiterknöpfe einer Reiterleiste mit `gruppe`."""
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QAbstractButton, QButtonGroup
    tiefer = []
    for name, wert in sorted(vars(ansicht).items()):
        if ansicht.__class__.__name__ == "Hauptfenster" and name in WURZELN:
            continue
        if _bedienelement(wert):
            yield name, None, wert
            if _aus_projekt(wert):
                tiefer.append((name, wert))
        elif isinstance(wert, dict):
            for k, v in wert.items():
                if _bedienelement(v):
                    yield name, _schluessel(k), v
        elif _aus_projekt(wert) and hasattr(wert, "__dict__"):
            tiefer.append((name, wert))
    for name, obj in tiefer:
        for unter, v in sorted(vars(obj).items()):
            if isinstance(v, (QAbstractButton, QAction)) and v is not ansicht:
                yield f"{name}.{unter}", None, v
    gruppe = getattr(ansicht, "gruppe", None)
    if ansicht.__class__.__name__ == "BibliothekenAnsicht" and isinstance(gruppe, QButtonGroup):
        for knopf in gruppe.buttons():
            yield "reiter", str(gruppe.id(knopf)), knopf


def _text(obj) -> str:
    for methode in ("text", "title", "placeholderText", "windowTitle"):
        f = getattr(obj, methode, None)
        if callable(f):
            try:
                t = f()
            except TypeError:
                continue
            if isinstance(t, str) and t.strip():
                t = re.sub(r"[A-Za-z]:[\\/]\S*", "<pfad>", t)     # Temp-Ordner wechseln je Lauf
                return " ".join(t.split())[:80]
    return ""


def _kuerzel(aktion) -> list[str]:
    from PySide6.QtGui import QKeySequence
    return sorted(s.toString(QKeySequence.PortableText) for s in aktion.shortcuts() if not s.isEmpty())


def _kontext(aktion) -> str:
    return KONTEXT_NAMEN.get(int(aktion.shortcutContext().value), str(aktion.shortcutContext()))


class Lage:
    """Zusammenhänge im Fenster, einmal je Prüfung gesammelt: Menüs an Knöpfen, Knöpfe an Aktionen, Aktionen in den
    Rechtsklickmenüs."""

    def __init__(self, fenster, streng: bool = False) -> None:
        from PySide6.QtWidgets import QAbstractButton, QToolButton
        self.fenster = fenster
        self.menue_knoepfe: dict[int, list] = {}
        self.aktion_knoepfe: dict[int, list] = {}
        for b in fenster.findChildren(QAbstractButton):
            m = b.menu() if hasattr(b, "menu") else None
            if m is not None:
                self.menue_knoepfe.setdefault(id(m), []).append(b)
            for a in (getattr(b, "aktion", None), b.defaultAction() if isinstance(b, QToolButton) else None):
                if a is not None:
                    self.aktion_knoepfe.setdefault(id(a), []).append(b)
        self.kontextmenue: set[int] = set()
        self.menue_fehler: list[str] = []
        ansichten = dict(bereiche(fenster))
        for bereich, bauen in KONTEXTMENUES:
            try:
                liste = bauen(ansichten[bereich])
            except Exception as fehler:     # beim Erfassen ein Fehler im Inventar-Werkzeug, beim Prüfen ein Befund
                if streng:
                    raise RuntimeError(f"Rechtsklickmenü {bereich} lässt sich nicht bauen") from fehler
                self.menue_fehler.append(f"Rechtsklickmenü {bereich} lässt sich nicht mehr bauen: {fehler!r}")
                continue
            if angebunden(ansichten[bereich], self):
                self.kontextmenue |= {id(a) for a in liste if a is not None}

    def name(self, w) -> str:
        return w.objectName() or type(w).__name__


def angebunden(obj, lage: Lage, _besucht: frozenset = frozenset()) -> bool:
    """Widget lebt und hängt über seine Eltern am Fenster; ein Menü ohne Eltern nur über menuAction()/setMenu."""
    import shiboken6
    from PySide6.QtWidgets import QMenu, QWidget
    if not shiboken6.isValid(obj):
        return False
    w = obj
    while w.parentWidget() is not None:
        w = w.parentWidget()
    if w is lage.fenster:
        return True
    if isinstance(w, QMenu) and id(w) not in _besucht:
        besucht = _besucht | {id(w)}
        ziele = [o for o in w.menuAction().associatedObjects() if isinstance(o, QWidget) and o is not w]
        ziele += lage.menue_knoepfe.get(id(w), [])
        return any(angebunden(z, lage, besucht) for z in ziele)
    return False


def eingebunden(aktion, lage: Lage) -> bool:
    """QAction hängt an einem angebundenen Widget, Knopf (aktion/defaultAction) oder steckt in einem Rechtsklickmenü."""
    import shiboken6
    from PySide6.QtWidgets import QWidget
    if not shiboken6.isValid(aktion):
        return False
    if id(aktion) in lage.kontextmenue:
        return True
    ziele = [o for o in aktion.associatedObjects() if isinstance(o, QWidget)]
    ziele += lage.aktion_knoepfe.get(id(aktion), [])
    return any(angebunden(z, lage) for z in ziele)


def _layout_enthaelt(layout, w) -> bool:
    for i in range(layout.count()):
        item = layout.itemAt(i)
        if item.widget() is w:
            return True
        if item.layout() is not None and _layout_enthaelt(item.layout(), w):
            return True
    return False


def im_layout(w) -> bool:
    """Widget steht im Layout seines Elternteils (verschachtelt) oder in einem Behälter ohne Layout."""
    from PySide6.QtWidgets import (QAbstractScrollArea, QMainWindow, QScrollArea, QSplitter, QStackedWidget,
                                   QTabWidget)
    eltern = w.parentWidget()
    if eltern is None or w.isWindow():
        return True
    if isinstance(eltern, (QSplitter, QStackedWidget, QTabWidget, QMainWindow)):
        return True
    from werkzeugkontur.bausteine import SchwebendeLeiste
    if isinstance(w, SchwebendeLeiste):
        return True     # gewollte Überlagerung über einer Fläche (Block 113), ihre Knöpfe stehen in ihrem Layout
    if isinstance(eltern, QAbstractScrollArea) and w in (eltern.viewport(), eltern.verticalScrollBar(),
                                                         eltern.horizontalScrollBar()):
        return True
    oben = eltern.parentWidget()
    if isinstance(oben, QAbstractScrollArea) and oben.viewport() is eltern:
        return not isinstance(oben, QScrollArea) or oben.widget() is w
    lay = eltern.layout()
    return lay is not None and _layout_enthaelt(lay, w)


def lose_im_layout(w, fenster):
    """Erstes Widget auf dem Weg zum Fenster (das Widget selbst oder ein Vorfahr), das in keinem Layout steht, sonst
    None. Fenster, Dialoge und Menüs beenden den Weg."""
    while w is not None and w is not fenster and not w.isWindow():
        if not im_layout(w):
            return w
        w = w.parentWidget()
    return None


def versteckt(w) -> bool:
    """`hide()` am Widget selbst. Seiten eines QStackedWidget zählen nicht (umschaltbar)."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QStackedWidget
    return (w.isHidden() and w.testAttribute(Qt.WA_WState_ExplicitShowHide)
            and not isinstance(w.parentWidget(), QStackedWidget))


def _versteckter_vorfahr(w, lage: Lage, namen: dict[int, str]) -> str:
    v = w.parentWidget()
    while v is not None and v is not lage.fenster:
        if versteckt(v):
            return namen.get(id(v), lage.name(v))
        v = v.parentWidget()
    return ""


def doppelte_kuerzel(fenster) -> list[str]:
    """In jedem Bereich: Kürzel, die zwei aktive Aktionen zugleich greifen würden. Eine Aktion greift, wenn sie aktiv
    und sichtbar ist und an einem sichtbaren Widget hängt; Fenster-/Anwendungskürzel greifen überall, Kürzel mit
    Widget-Kontext nur im Fokus ihres Widgets (Konflikt mit Fensterkürzeln und mit Kürzeln an Vorfahren)."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QWidget
    from werkzeugkontur.gui import BEREICH_ERFASSUNG
    from PySide6.QtGui import QAction
    app = QApplication.instance()
    befunde: set[str] = set()
    for zustand in _zustaende(fenster):
        app.processEvents()
        fensterweit: dict[str, list[str]] = {}
        lokal: list[tuple[str, QWidget, str]] = []
        for a in fenster.findChildren(QAction):
            if not (a.isEnabled() and a.isVisible()) or not _kuerzel(a):
                continue
            ziele = [o for o in a.associatedObjects() if isinstance(o, QWidget) and o.isVisible()]
            if not ziele:
                continue
            for k in _kuerzel(a):
                if a.shortcutContext() in (Qt.WindowShortcut, Qt.ApplicationShortcut):
                    fensterweit.setdefault(k, []).append(a.text())
                else:
                    lokal.extend((k, z, a.text()) for z in ziele)
        for k, texte in fensterweit.items():
            if len(texte) > 1:
                befunde.add(f"Kürzel {k} doppelt (Bereich {zustand}): {sorted(texte)}")
        for i, (k, w, t) in enumerate(lokal):
            if k in fensterweit:
                befunde.add(f"Kürzel {k} doppelt (Bereich {zustand}): {sorted([t, *fensterweit[k]])}")
            for k2, w2, t2 in lokal[i + 1:]:
                if k2 == k and t2 != t and (w is w2 or w.isAncestorOf(w2) or w2.isAncestorOf(w)):
                    befunde.add(f"Kürzel {k} doppelt (Bereich {zustand}): {sorted([t, t2])}")
    fenster.bereich_setzen(BEREICH_ERFASSUNG)
    app.processEvents()
    return sorted(befunde)


def erfassen(fenster) -> dict:
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QWidget
    lage = Lage(fenster, streng=True)
    wurzeln = {id(a) for _n, a in bereiche(fenster)}
    eintraege: dict[str, dict] = {}
    objekte: dict[str, object] = {}
    for bereich, ansicht in bereiche(fenster):
        for attr, schluessel, obj in _kandidaten(ansicht):
            if id(obj) in wurzeln:
                continue
            name = f"{bereich}.{attr}" + (f"[{schluessel}]" if schluessel is not None else "")
            objekte[name] = obj
            e = {"bereich": bereich, "attr": attr, "schluessel": schluessel, "klasse": type(obj).__name__,
                 "qt_klasse": _qt_klasse(obj), "text": _text(obj)}
            if isinstance(obj, QAction):
                e["kuerzel"] = _kuerzel(obj)
                e["eingebunden"] = eingebunden(obj, lage)
                if e["kuerzel"]:
                    e["kuerzel_zustand"] = {"sichtbar": obj.isVisible(), "aktiv": obj.isEnabled(),
                                            "kontext": _kontext(obj)}
            elif isinstance(obj, QWidget):
                e["angebunden"] = angebunden(obj, lage)
                e["layoutfrei"] = lose_im_layout(obj, fenster) is not None
                e["versteckt"] = versteckt(obj)
            eintraege[name] = e
    nach_id: dict[int, list[str]] = {}
    for name, obj in objekte.items():
        nach_id.setdefault(id(obj), []).append(name)
    for namen in nach_id.values():
        if len(namen) > 1:
            for n in namen:
                eintraege[n]["alias"] = sorted(x for x in namen if x != n)
    frei: dict[str, int] = {}
    erfasst = {id(o) for o in objekte.values()}
    for a in fenster.findChildren(QAction):
        if id(a) not in erfasst:
            for k in _kuerzel(a):
                frei[k] = frei.get(k, 0) + 1
    return {"eintraege": dict(sorted(eintraege.items())), "kuerzel_ohne_attribut": dict(sorted(frei.items()))}


def _aufloesen(fenster, e: dict):
    from PySide6.QtWidgets import QButtonGroup
    wurzel = dict(bereiche(fenster))[e["bereich"]]
    if e["attr"] == "reiter":
        gruppe = getattr(wurzel, "gruppe", None)
        return gruppe.button(int(e["schluessel"])) if isinstance(gruppe, QButtonGroup) else None
    obj = wurzel
    for teil in e["attr"].split("."):
        if not hasattr(obj, teil):
            return None
        obj = getattr(obj, teil)
    if e["schluessel"] is not None:
        if not isinstance(obj, dict):
            return None
        treffer = [v for k, v in obj.items() if _schluessel(k) == e["schluessel"]]
        return treffer[0] if treffer else None
    return obj


def _typ_passt(obj, e: dict) -> bool:
    import PySide6.QtGui as gui
    import PySide6.QtWidgets as widgets
    klasse, qt = e["klasse"], e["qt_klasse"]
    if klasse != qt:                                    # eigene Klasse: Name in der Vererbung des neuen Objekts
        if klasse in (k.__name__ for k in type(obj).__mro__):
            return True
        if qt in ("QWidget", "QFrame"):                 # eigenes Verbund-Element ersetzt: echter Typwechsel
            return False
    if qt in BEHAELTER and _qt_klasse(obj) in BEHAELTER:
        return True
    if qt in ("QWidget", "QFrame"):
        return False
    soll = getattr(widgets, qt, None) or getattr(gui, qt, None)
    if soll is not None and isinstance(obj, soll):
        return True
    if qt in KNOPF_FAMILIE:
        return isinstance(obj, (widgets.QPushButton, widgets.QToolButton))
    if qt == "QCheckBox":
        return (isinstance(obj, widgets.QAbstractButton) and not type(obj).__module__.startswith("PySide6")
                and obj.isCheckable())
    return False


def ausnahmen_pruefen(inventar: dict, ausnahmen: dict) -> list[str]:
    fehler = []
    eintraege = inventar["eintraege"]
    for k, v in ausnahmen.items():
        praefix = next((p for p in PRAEFIXE if k.startswith(p)), "")
        rest = k[len(praefix):]
        bekannt = rest in eintraege or (praefix == "kuerzel:" and rest in inventar["kuerzel_ohne_attribut"])
        if not bekannt:
            fehler.append(f"Ausnahme {k}: kein solcher Eintrag im Inventar")
        if not isinstance(v, str) or not v.strip():
            fehler.append(f"Ausnahme {k}: Begründung/Ersatz fehlt")
    return fehler


def pruefen(fenster, inventar: dict, ausnahmen: dict, doppelt: bool = True) -> list[str]:
    """Befunde als Liste von Sätzen; leer, wenn jedes Element noch da, erreichbar und gleich belegt ist. `doppelt`:
    auch doppelt belegte Kürzel suchen (schaltet alle Bereiche einmal durch)."""
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QWidget
    fehler = ausnahmen_pruefen(inventar, ausnahmen)
    lage = Lage(fenster)
    fehler += lage.menue_fehler
    eintraege = inventar["eintraege"]
    jetzt = {name: _aufloesen(fenster, e) for name, e in eintraege.items()}
    namen = {id(o): n for n, o in jetzt.items() if o is not None}
    gefunden: set[int] = set()
    getrennt: set[tuple[str, str]] = set()
    for name, e in eintraege.items():
        if name in ausnahmen:
            continue
        obj = jetzt[name]
        if obj is None:
            andere = [jetzt[a] for a in e.get("alias", []) if jetzt.get(a) is not None]
            if andere and all(o is andere[0] for o in andere):
                continue                                  # nur ein Name entfallen, Objekt hängt unter Alias weiter
            fehler.append(f"{name}: fehlt ({e['qt_klasse']} „{e['text']}“)")
            continue
        if not isinstance(obj, (QWidget, QAction)):
            fehler.append(f"{name}: kein QWidget/QAction mehr, sondern {type(obj).__name__}")
            continue
        gefunden.add(id(obj))
        for a in e.get("alias", []):
            if jetzt.get(a) is not None and jetzt[a] is not obj and a not in ausnahmen:
                paar = tuple(sorted((name, a)))
                if paar not in getrennt:
                    getrennt.add(paar)
                    fehler.append(f"{paar[0]}: Alias getrennt, {paar[1]} zeigt auf ein anderes Objekt (ersetzt?)")
        if f"typ:{name}" not in ausnahmen and not _typ_passt(obj, e):
            fehler.append(f"{name}: Typwechsel {e['klasse']} ({e['qt_klasse']}) → {type(obj).__name__} "
                          f"({_qt_klasse(obj)})")
        if isinstance(obj, QAction):
            if f"kuerzel:{name}" not in ausnahmen:
                if _kuerzel(obj) != e.get("kuerzel", []):
                    fehler.append(f"{name}: Tastenkürzel {e.get('kuerzel', [])} → {_kuerzel(obj)}")
                z = e.get("kuerzel_zustand")
                if z is not None:
                    neu = {"sichtbar": obj.isVisible(), "aktiv": obj.isEnabled(), "kontext": _kontext(obj)}
                    for feld in ("sichtbar", "aktiv", "kontext"):
                        if neu[feld] != z[feld]:
                            fehler.append(f"{name}: Kürzel-Zustand {feld} {z[feld]} → {neu[feld]}")
            if e.get("eingebunden") and not eingebunden(obj, lage):
                fehler.append(f"{name}: Aktion hängt an keinem erreichbaren Widget mehr")
            continue
        if e.get("angebunden") and not angebunden(obj, lage):
            fehler.append(f"{name}: nicht mehr erreichbar (gelöscht oder ohne Eltern bis zum Fenster)")
            continue
        lose = lose_im_layout(obj, fenster) if e.get("layoutfrei") is False else None
        if lose is not None:
            fehler.append(f"{name}: steht in keinem Layout mehr (verwaister Rest?"
                          + ("" if lose is obj else f" lose: {namen.get(id(lose), lage.name(lose))}") + ")")
        if e.get("versteckt") is False and f"versteckt:{name}" not in ausnahmen and versteckt(obj):
            vorfahr = _versteckter_vorfahr(obj, lage, namen)
            fehler.append(f"{name}: jetzt versteckt (hide() am Widget selbst"
                          + (f"; auch versteckt: {vorfahr}" if vorfahr else "") + ")")
    frei: dict[str, int] = {}
    for a in fenster.findChildren(QAction):
        if id(a) not in gefunden:
            for k in _kuerzel(a):
                frei[k] = frei.get(k, 0) + 1
    for k, n in inventar["kuerzel_ohne_attribut"].items():
        if f"kuerzel:{k}" not in ausnahmen and frei.get(k, 0) < n:
            fehler.append(f"Tastenkürzel {k}: {frei.get(k, 0)} statt {n} Aktionen ohne Attribut")
    if doppelt:
        fehler += doppelte_kuerzel(fenster)
    return fehler


def bericht(fehler: list[str], ausnahmen_pfad: Path = AUSNAHMEN) -> str:
    kopf = [f"{len(fehler)} Befunde",
            f"Ausnahmen mit Begründung in {ausnahmen_pfad}: \"<eintrag>\" (gestrichen, alles aus), "
            + ", ".join(f"\"{p}<eintrag>\"" for p in PRAEFIXE) + " (nur diese Prüfung), \"kuerzel:<Taste>\""]
    return "\n".join(kopf + fehler)


def schreiben(inventar: dict, pfad: Path = INVENTAR) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with open(pfad, "w", encoding="utf-8", newline="\n") as f:
        json.dump(inventar, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def lesen(pfad: Path) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}


def neu_erzeugen(fenster, inventar_pfad: Path = INVENTAR, ausnahmen_pfad: Path = AUSNAHMEN,
                 trotzdem: bool = False) -> tuple[int, str]:
    """Erst gegen das vorhandene Inventar prüfen; bei Befunden abbrechen (1), mit `trotzdem` dennoch schreiben."""
    alt = lesen(inventar_pfad)
    fehler = pruefen(fenster, alt, lesen(ausnahmen_pfad)) if alt.get("eintraege") else []
    if fehler and not trotzdem:
        return 1, bericht(fehler, ausnahmen_pfad) + "\nNicht geschrieben (mit --trotzdem dennoch schreiben)."
    inventar = erfassen(fenster)
    schreiben(inventar, inventar_pfad)
    anzahl: dict[str, int] = {}
    for e in inventar["eintraege"].values():
        anzahl[e["bereich"]] = anzahl.get(e["bereich"], 0) + 1
    text = f"Geschrieben: {inventar_pfad} ({len(inventar['eintraege'])} Einträge: {dict(sorted(anzahl.items()))})"
    veraltet = [k for k in lesen(ausnahmen_pfad) if ausnahmen_pruefen(inventar, {k: "x"})]
    if veraltet:
        text += "\nAusnahmen ohne Eintrag im neuen Inventar, bitte entfernen: " + ", ".join(sorted(veraltet))
    if fehler:
        text = bericht(fehler, ausnahmen_pfad) + "\nTrotzdem geschrieben, diese Verluste sind jetzt Stand.\n" + text
    return 0, text


def _umgebung(ordner: Path) -> None:
    """Dieselben Attrappen wie tests/conftest.py, damit Skript und Test dasselbe Fenster bauen."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    schriften = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    if schriften.is_dir():
        os.environ.setdefault("QT_QPA_FONTDIR", str(schriften))
    sys.path.insert(0, str(PROJEKT / "src"))
    from werkzeugkontur import (ablage_beobachter, brep_dienst, drucken, drucker, einsatzmodell, gui, gui_einsatz,
                                speicherbereinigung)
    from werkzeugkontur.gui_auswahl import Auswahlfeld
    from werkzeugkontur.gui_bibliothek import BibliothekAnsicht
    from werkzeugkontur.gui_einsatz import EinsatzAnsicht
    speicherbereinigung.automatik_aus()
    (ordner / "Dokumente").mkdir()
    gui.dokumente_ordner = lambda: ordner / "Dokumente"

    def _fehler(*_a, **_k):
        raise AssertionError("unerwartete Rückfrage beim Erzeugen des Inventars")
    Auswahlfeld._frage_dialog = _fehler
    gui_einsatz.stand_dialog = _fehler
    EinsatzAnsicht._schliessen_dialog = lambda self, _t, _x: "verwerfen"
    BibliothekAnsicht._frage_dialog = lambda self, _t, _x: "verwerfen"
    einsatzmodell.farbvorgaben_setzen(False)
    ablage_beobachter.AKTIV = False
    brep_dienst.AKTIV = False
    drucken.starten = drucken.ordner_starten = lambda *_a: None
    drucker.slicer_suchen = lambda *_a, **_k: None
    os.startfile = lambda *_a: None


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        _umgebung(tmp)
        from PySide6.QtWidgets import QApplication
        from werkzeugkontur.gui import Hauptfenster
        app = QApplication.instance() or QApplication([])
        # Expertenmodus an (Block 144), wie in tests/conftest.py: das Inventar erfasst alle Elemente
        (tmp / "einstellungen.json").write_text(json.dumps({"expertenmodus": True}), encoding="utf-8")
        fenster = Hauptfenster(einstellungsdatei=tmp / "einstellungen.json")
        fenster.hauptordner_setzen(tmp / "Ablage")
        alle_bereiche_zeigen(fenster, app)
        code, text = neu_erzeugen(fenster, trotzdem="--trotzdem" in argv)
        print(text)
        fenster.close()
        app.processEvents()
    return code


if __name__ == "__main__":
    sys.exit(main())
