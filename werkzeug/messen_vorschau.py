# SPDX-License-Identifier: GPL-3.0-or-later
"""Misst die Rechenzeit der 3D-Vorschau je Phase (Block 82). Kein Test, keine Änderung am Programm.

Aufruf (aus dem Projektordner):
    .venv/Scripts/python.exe werkzeug/messen_vorschau.py [--warm 3] [--ausgabe datei.md] [--ohne-designer]

Je Fall: ein kalter Lauf (Bin-Zwischenspeicher leer) und mehrere warme Läufe, bei denen ein Werkzeug um 1 mm
verschoben wird (Median). Phasenzeiten kommen aus `werkzeugkontur.zeitnahme`. Dazu: Pickle-Weg des Schnappschusses
(Einsatz + Einträge, wie `VorschauSteuerung.anstossen` und der Rechenprozess ihn brauchen) und die Zeit von
`_anzeigen` im Designer (offscreen) für die Zange mit 2 mm Fase.

Block 84: `--ende-zu-ende` misst stattdessen die Latenz der Vorschau, wie der Designer sie erlebt: von
`VorschauSteuerung.anstossen` bis das Netz in der Ansicht gesetzt ist (`NetzAnsicht.netz_setzen`), mit Entprellen,
Rechenprozess (Netzkern) und Rückweg. Je Fall der erste Lauf (Rechenprozess startet, Bin kalt) und der Median warmer
Läufe nach 1 mm Verschiebung.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import pickle
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "src"))

from werkzeugkontur import einsatz as ez                                   # noqa: E402
from werkzeugkontur import einsatzmodell as em                             # noqa: E402
from werkzeugkontur import gridfinity as g                                 # noqa: E402
from werkzeugkontur import zeitnahme as zn                                 # noqa: E402
from werkzeugkontur.bibliothek import Eintrag, Katalogdaten                # noqa: E402
from werkzeugkontur.zonen import innerster_punkt                         # noqa: E402
from werkzeugkontur.geometrie import Kontur, Segment                       # noqa: E402

ZANGE = WURZEL / "tests" / "daten" / "abisolierzange"
FAELLE = ("a: 3×2, 5 Werkzeuge", "b: Zange, 2 mm Fase", "c: Zange, 2 Zonen", "d: Zange, zweifarbig, Text + Code")


def _rechteck(laenge: float, breite: float) -> Kontur:
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4]) for i in range(4)])


def fall_a():
    """Bin 3 × 2 mit fünf Rechtecken in drei Reihen."""
    masse = [(90, 10), (50, 12), (40, 12), (45, 10), (40, 14)]
    bib = {f"w{i}": Eintrag(f"W{i}", _rechteck(l, b), hoehe_mm=10.0, kennung=f"w{i}") for i, (l, b) in enumerate(masse)}
    lagen = [(0, 28), (-32, 0), (32, 0), (-32, -28), (32, -28)]
    werkzeuge = [em.Platzierung(f"w{i}", float(x), float(y)) for i, (x, y) in enumerate(lagen)]
    return em.Einsatz(breite=3, tiefe=2, groesse_automatisch=False, werkzeuge=werkzeuge), bib


def _zange(fase: float):
    eintrag = Eintrag.aus_json(json.loads((ZANGE / "werkzeug.json").read_text(encoding="utf-8")))
    einsatz = em.Einsatz.aus_json(json.loads((ZANGE / "einsatz.json").read_text(encoding="utf-8")))
    einsatz.fase_mm = fase
    return einsatz, {eintrag.kennung: eintrag}


def fall_b():
    return _zange(2.0)


def _rahmen(einsatz, bib):
    liste, _ = em.taschen(einsatz, bib)
    t = liste[0]
    return t.punkte.min(axis=0), t.punkte.max(axis=0)       # `punkte` liegen schon in Koordinaten des Bins


def fall_c():
    """Zange mit einer Schnittlinie quer zur Länge und zwei Zonen (tiefer und noch tiefer als die Grundtasche)."""
    einsatz, bib = _zange(2.0)
    kleinste, groesste = _rahmen(einsatz, bib)
    mitte = (kleinste + groesste) / 2
    breite, hoehe = groesste - kleinste
    if breite > hoehe:        # Zange liegt in x: senkrechte Linie
        linie = [(mitte[0], kleinste[1] - 5), (mitte[0], groesste[1] + 5)]
    else:
        linie = [(kleinste[0] - 5, mitte[1]), (groesste[0] + 5, mitte[1])]
    assert em.linie_anlegen(einsatz, bib, linie) is not None, "Linie fand kein Werkzeug"
    t = em.taschen(einsatz, bib)[0][0]
    teile = em.zerlegung(t).teile
    assert len(teile) >= 2, "Linie teilt die Tasche nicht"
    for teil, tiefe in zip(teile[:2], (4.0, 8.0)):
        punkt = t.nach_bin(np.array(innerster_punkt(teil)))
        z = em.zone_anlegen(einsatz, bib, einsatz.werkzeuge[0].id, tuple(float(x) for x in punkt))
        assert z is not None, "Zone nicht anlegbar"
        em.zone_setzen(einsatz, z[0].id, "tiefe_mm", tiefe)
    assert len(einsatz.werkzeuge[0].zonen) == 2
    return einsatz, bib


def fall_d():
    """Zange, zweifarbiger Boden und zweifarbige Schrift, ein Text und ein Data-Matrix-Code in der Tasche."""
    einsatz, bib = _zange(2.0)
    eintrag = next(iter(bib.values()))
    eintrag.katalog = Katalogdaten("Knipex", "12 42 195", "Abisolierzange", "195 mm")
    einsatz.schrift = em.SCHRIFT_ZWEIFARBIG
    einsatz.boden_farbig = True
    kleinste, groesste = _rahmen(einsatz, bib)
    mitte = (kleinste + groesste) / 2
    breite, hoehe = groesste - kleinste
    lang = 1 if hoehe > breite else 0                 # Achse der Länge
    versatz = [0.0, 0.0]
    versatz[lang] = 0.2 * (hoehe if lang else breite)
    em.text_anlegen(einsatz, bib, (float(mitte[0] - versatz[0]), float(mitte[1] - versatz[1])), "Abisolierzange")
    em.code_anlegen(einsatz, bib, (float(mitte[0] + versatz[0]), float(mitte[1] + versatz[1])))
    return einsatz, bib


BAUER = (fall_a, fall_b, fall_c, fall_d)


def messen_fall(bauer, warm: int) -> dict:
    """Ein kalter und `warm` warme Läufe. Rückgabe: Gesamt- und Phasenzeiten (Sekunden), warm als Median."""
    einsatz, bib = bauer()
    basis = einsatz.werkzeuge[0].x_mm
    g.zwischenspeicher_leeren()
    zn.zuruecksetzen()
    start = time.perf_counter()
    v = ez.vorschau_netz(einsatz, bib)
    kalt = {"gesamt": time.perf_counter() - start, **zn.summen()}
    warnungen = list(v.warnungen)
    laeufe = []
    for k in range(warm):
        einsatz.werkzeuge[0].x_mm = basis + (1.0 if k % 2 == 0 else 0.0)
        zn.zuruecksetzen()
        start = time.perf_counter()
        ez.vorschau_netz(einsatz, bib)
        laeufe.append({"gesamt": time.perf_counter() - start, **zn.summen()})
    namen = {n for lauf in laeufe for n in lauf}
    median = {n: statistics.median(lauf.get(n, 0.0) for lauf in laeufe) for n in namen}
    return {"kalt": kalt, "warm": median, "warm_alle": [lauf["gesamt"] for lauf in laeufe], "warnungen": warnungen,
            "dreiecke": int(len(v.netz.dreiecke))}


def pickle_weg(einsatz, bib, n: int = 5) -> dict:
    """Schnappschuss wie in `VorschauSteuerung.anstossen`: deepcopy der Einträge, Einsatz über JSON, dann pickle."""
    from werkzeugkontur import gui_vorschau3d as gv

    def messe(f):
        zeiten = []
        for _ in range(n):
            t = time.perf_counter()
            r = f()
            zeiten.append(time.perf_counter() - t)
        return statistics.median(zeiten), r

    t_stand, stand = messe(lambda: gv._geometrie_stand(einsatz, bib))
    t_kopie, benutzt = messe(lambda: copy.deepcopy(stand[1]))
    t_json, kopie = messe(lambda: em.Einsatz.aus_json(einsatz.nach_json()))
    t_dump, daten = messe(lambda: pickle.dumps((kopie, benutzt), protocol=pickle.HIGHEST_PROTOCOL))
    t_load, _ = messe(lambda: pickle.loads(daten))
    return {"stand": t_stand, "deepcopy": t_kopie, "einsatz_json": t_json, "dumps": t_dump, "loads": t_load,
            "kilobyte": len(daten) / 1024}


def anzeigen_zeit(n: int = 3) -> dict:
    """`_anzeigen` im Designer (offscreen) mit der Zange. Das Fenster ist nicht sichtbar, die Vorschau rechnet nicht."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from werkzeugkontur import speicherbereinigung
    speicherbereinigung.einrichten(app)        # GC nur im GUI-Thread wie im Programm (Block 107)
    from werkzeugkontur.bibliothek import OHNE_KATEGORIE, Bibliothek
    from werkzeugkontur.gui import BEREICH_EINSATZ, Hauptfenster
    einsatz, bib = fall_b()
    eintrag = next(iter(bib.values()))
    with tempfile.TemporaryDirectory() as tmp:
        wurzel = Path(tmp)
        ablage = copy.copy(eintrag)
        ablage.kategorie = OHNE_KATEGORIE                 # die Kategorie der Zange gibt es in der leeren Bibliothek nicht
        Bibliothek.oeffnen(wurzel / "Bibliothek").speichern(ablage)
        f = Hauptfenster(einstellungsdatei=wurzel / "einstellungen.json")
        f.hauptordner_setzen(wurzel)
        f.bereich_setzen(BEREICH_EINSATZ)
        a = f.einsatz_ansicht
        a.schliessen_frage = lambda *_: "verwerfen"      # Rückfrage beim Schließen (Block 102) würde hängen
        a.einsatz = einsatz
        fehlt = eintrag.kennung not in a._eintraege()
        gemerkt: list[float] = []
        angestossen: list[bool] = []
        original = a.vorschau.steuerung.anstossen

        def messend(*args, **kw):
            t = time.perf_counter()
            r = original(*args, **kw)
            gemerkt.append(time.perf_counter() - t)
            angestossen.append(bool(r))
            return r
        a.vorschau.steuerung.anstossen = messend
        gesamt, anstoss = [], []
        for _ in range(n):
            einsatz.werkzeuge[0].x_mm += 1.0              # geänderter Stand, sonst bricht `anstossen` früh ab
            gemerkt.clear()
            t = time.perf_counter()
            a._anzeigen()
            gesamt.append(time.perf_counter() - t)
            anstoss.append(sum(gemerkt))
        a.vorschau.steuerung.beenden()
        f.close()
        app.processEvents()
    return {"anzeigen": statistics.median(gesamt), "davon_anstossen": statistics.median(anstoss),
            "eintrag_fehlte": fehlt, "angestossen": all(angestossen) and len(angestossen) == n}


def ende_zu_ende(bauer, warm: int = 5) -> dict:
    """Latenz Änderung → Netz in der Ansicht mit dem echten Rechenprozess (offscreen, Fenster gezeigt)."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from werkzeugkontur import speicherbereinigung
    speicherbereinigung.einrichten(app)        # GC nur im GUI-Thread wie im Programm (Block 107)
    from werkzeugkontur import gui_vorschau3d as v
    feld = v.VorschauFeld()
    feld.resize(600, 400)
    feld.show()
    gesetzt: list[float] = []
    original = feld.ansicht.netz_setzen

    def setzen(*args, **kw):
        original(*args, **kw)
        gesetzt.append(time.perf_counter())
    feld.ansicht.netz_setzen = setzen
    feld.steuerung.netz_da.disconnect()
    feld.steuerung.netz_da.connect(feld._netz_da)
    einsatz, bib = bauer()

    def einmal() -> float:
        gesetzt.clear()
        t = time.perf_counter()
        feld.anstossen(einsatz, bib)
        while not gesetzt and time.perf_counter() - t < 120:
            app.processEvents()
            time.sleep(0.001)
        return (gesetzt[0] if gesetzt else float("nan")) - t

    erster = einmal()
    laeufe = []
    for k in range(warm):
        einsatz.werkzeuge[0].x_mm += 1.0 if k % 2 == 0 else -1.0
        laeufe.append(einmal())
    rechnung = feld.steuerung.ergebnis.dauer_s
    feld.beenden()
    v.rechenprozess_beenden()
    feld.close()
    app.processEvents()
    return {"erster": erster, "warm": statistics.median(laeufe), "laeufe": laeufe, "rechnung": rechnung,
            "schnell": rechnung < v.SCHNELL_S}


def _phasenliste(ergebnisse: dict[str, dict]) -> list[str]:
    namen: dict[str, None] = {}
    for r in ergebnisse.values():
        for lauf in ("kalt", "warm"):
            for n in r[lauf]:
                if n != "gesamt":
                    namen[n] = None
    return sorted(namen)


def tabelle(ergebnisse: dict[str, dict], lauf: str) -> str:
    faelle = list(ergebnisse)
    zeilen = ["| Phase | " + " | ".join(faelle) + " |", "|---|" + "---:|" * len(faelle)]
    for n in _phasenliste(ergebnisse):
        werte = [ergebnisse[f][lauf].get(n) for f in faelle]
        if all(w is None or w < 0.0005 for w in werte):
            continue
        zeilen.append(f"| {n} | " + " | ".join("–" if w is None else f"{w:.3f}" for w in werte) + " |")
    zeilen.append("| **Gesamt (vorschau_netz)** | "
                  + " | ".join(f"**{ergebnisse[f][lauf]['gesamt']:.3f}**" for f in faelle) + " |")
    return "\n".join(zeilen)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--warm", type=int, default=3, help="warme Läufe je Fall (Median)")
    ap.add_argument("--ausgabe", type=Path, help="Markdown-Datei zusätzlich zu stdout")
    ap.add_argument("--ohne-designer", action="store_true")
    ap.add_argument("--ende-zu-ende", action="store_true", help="Latenz Änderung → Netz in der Ansicht (Block 84)")
    args = ap.parse_args()
    if args.ende_zu_ende:
        zeilen = ["| Fall | erster Lauf (Prozessstart, Bin kalt) | warm, Median | davon Rechnung im Thread | "
                  "folgt beim Ziehen |", "|---|---:|---:|---:|---|"]
        for name, bauer in zip(FAELLE, BAUER):
            print(f"messe {name} ...", file=sys.stderr, flush=True)
            r = ende_zu_ende(bauer, max(args.warm, 3))
            zeilen.append(f"| {name} | {r['erster']:.3f} | {r['warm']:.3f} | {r['rechnung']:.3f} | "
                          f"{'ja' if r['schnell'] else 'nein'} |")
            print("  Einzelläufe: " + ", ".join(f"{x:.3f}" for x in r["laeufe"]), file=sys.stderr)
        text = "\n".join(zeilen)
        print(text)
        if args.ausgabe:
            args.ausgabe.write_text(text + "\n", encoding="utf-8")
        return
    zn.einschalten()
    ergebnisse: dict[str, dict] = {}
    for name, bauer in zip(FAELLE, BAUER):
        print(f"messe {name} ...", file=sys.stderr, flush=True)
        ergebnisse[name] = messen_fall(bauer, args.warm)
    teile = [f"Zeiten in Sekunden, `vorschau_netz` im eigenen Prozess ohne Qt. Phasen verschachtelt als „außen/innen“, "
             f"die äußere Phase enthält die inneren. Warm: Median über {args.warm} Läufe nach 1 mm Verschiebung "
             "eines Werkzeugs.", "", "**Kalt (erster Lauf, Bin-Cache leer)**", "", tabelle(ergebnisse, "kalt"), "",
             "**Warm (Median)**", "", tabelle(ergebnisse, "warm"), ""]
    teile.append("Warme Einzelläufe (Gesamt, s): " + "; ".join(
        f"{n[:1]}: " + ", ".join(f"{x:.2f}" for x in r["warm_alle"]) for n, r in ergebnisse.items()))
    teile.append("Dreiecke: " + "; ".join(f"{n[:1]}: {r['dreiecke']}" for n, r in ergebnisse.items()))
    warn = [f"{n[:1]}: {w}" for n, r in ergebnisse.items() for w in r["warnungen"]]
    if warn:
        teile += ["", "Warnungen beim Bau:", *[f"- {w}" for w in warn]]
    teile += ["", "**Schnappschuss und Pickle (Median, Zange)**", "", "| Schritt | Zeit s |", "|---|---:|"]
    einsatz, bib = fall_b()
    p = pickle_weg(einsatz, bib)
    for schluessel, text in (("stand", "`_geometrie_stand` (JSON des Einsatzes)"),
                             ("deepcopy", "`copy.deepcopy` der Einträge"),
                             ("einsatz_json", "Einsatz über `nach_json`/`aus_json`"),
                             ("dumps", "`pickle.dumps` (Einsatz + Einträge)"), ("loads", "`pickle.loads`")):
        teile.append(f"| {text} | {p[schluessel]:.4f} |")
    teile.append(f"| Größe des Pickles | {p['kilobyte']:.0f} KB |")
    if not args.ohne_designer:
        print("messe _anzeigen ...", file=sys.stderr, flush=True)
        d = anzeigen_zeit()
        teile += ["", f"`_anzeigen` im Designer (Zange, offscreen, Median): {d['anzeigen']:.4f} s, "
                      f"davon `VorschauSteuerung.anstossen` (Schnappschuss) {d['davon_anstossen']:.4f} s."
                      + (" Hinweis: Eintrag fehlte in der Bibliothek." if d["eintrag_fehlte"] else "")
                      + ("" if d["angestossen"] else " Hinweis: `anstossen` hat nicht jedes Mal einen neuen Stand angenommen.")]
    text = "\n".join(teile)
    print(text)
    if args.ausgabe:
        args.ausgabe.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
