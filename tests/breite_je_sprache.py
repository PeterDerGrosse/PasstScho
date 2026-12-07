# SPDX-License-Identifier: GPL-3.0-or-later
"""Breitenprüfung in einer Sprache, als eigener Prozess (Block 125). Kein Testmodul: `test_breite_je_sprache.py`
startet das Skript je Sprache mit `PASSTSCHO_SPRACHE=<code>`, weil die Sprache einmal je Prozess gilt und conftest
Deutsch erzwingt.

    PASSTSCHO_SPRACHE=fr .venv/Scripts/python.exe tests/breite_je_sprache.py fr ergebnis.json [arbeitsordner]

Ohne Arbeitsordner nimmt das Skript einen Temp-Ordner und löscht ihn am Ende; der Test gibt einen Ordner unter seinem
tmp_path vor, damit auch ein abgebrochener Lauf nichts in %TEMP% liegen lässt.

Baut das Hauptfenster (dunkel) mit einer Bibliothek in einem Temp-Ordner wie `test_fenstergroesse.py` und schreibt
Messwerte und Befunde als JSON. Geprüft wird mit den Werkzeugen aus `fensterpruefung.py`:

- je Seite mit langer Meldung: Mindestbreite ≤ MINDESTBREITE_ZIEL, bei dieser Breite Inspektor 380 px mit
  `inhalt_breite_ok` und ohne Befund von `ueberlappungen`
- alle Auswahl-Seiten des Einsatzes, Bibliotheken mit gewähltem Werkzeug, Bibliotheken › Schubladen mit neuer
  Schublade und der Planer (Schublade), jeweils mit allen Gruppen aufgeklappt
- Optionen-Dialog bei 1440 × 900 mit langen Pfaden, Fehlertext und neun Druckern: feste Größe OPTIONEN_GROESSE_ZIEL
  (Block 126), jede Seite ohne Überdecken, ohne abgeschnittene Felder, ohne Bildlauf, Fuß sichtbar
- Standard-Bin-Dialog (Block 127) in beiden Arten und als „Fächer gleich teilen“ ohne Überdecken und Abschneiden
- Dialog „Als Standard setzen“ (Block 129) mit langen Werten und beim Bin mit Fächern ohne Überdecken und
  Abschneiden
- Drucker-Dialog mit dem H3C (Block 127, Zeile Reinigungsturm): ohne Überdecken und abgeschnittene Felder
- Hilfe-Karten: Titel einzeilig in der Kartenbreite, Satz nicht abgeschnitten
- Hilfefenster (Block 133) in der Mindestgröße ohne Überdecken

Befunde in `befunde` als [Kennung, Text], leer heißt in Ordnung. Die Kennung ist frei von Texten und Zahlen
(Seite, Pfad des Widgets ab dem nächsten Vorfahren mit objectName, Art), damit der Test die Sprachen mit Deutsch
vergleichen kann."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path[:0] = [str(HIER), str(HIER.parent / "src")]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_SCHRIFTEN = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
if _SCHRIFTEN.is_dir():
    os.environ.setdefault("QT_QPA_FONTDIR", str(_SCHRIFTEN))


def _rechteck(laenge: float, breite: float):
    from werkzeugkontur.geometrie import Kontur, Segment
    p = [(0.0, 0.0), (laenge, 0.0), (laenge, breite), (0.0, breite)]
    return Kontur([Segment(p[i], p[(i + 1) % 4], 0.0) for i in range(4)])


def _wie_conftest(tmp: Path) -> None:
    """Was conftest.py für jeden Test einstellt, hier von Hand (pytest läuft im Prozess nicht): Dokumente und
    %LOCALAPPDATA% im Temp-Ordner, keine modalen Rückfragen, kein Ordnerbeobachter, kein B-Rep im Hintergrund, kein
    Slicer oder Explorer."""
    from werkzeugkontur import ablage_beobachter, anzeigetexte, brep_dienst, drucken, drucker, gui, gui_einsatz
    from werkzeugkontur import programm
    from werkzeugkontur.gui_auswahl import Auswahlfeld
    from werkzeugkontur.gui_bibliothek import BibliothekAnsicht
    from werkzeugkontur.gui_einsatz import EinsatzAnsicht

    def unerwartet(*_a, **_k):
        raise AssertionError("unerwartete Rückfrage im Breitentest")

    for name in ("Dokumente", "LocalAppData"):
        (tmp / name).mkdir(exist_ok=True)
    gui.dokumente_ordner = lambda: tmp / "Dokumente"
    programm.lokaler_ordner = lambda: tmp / "LocalAppData"
    Auswahlfeld._frage_dialog = unerwartet
    EinsatzAnsicht._schliessen_dialog = lambda self, _titel, _text: "verwerfen"
    BibliothekAnsicht._frage_dialog = lambda self, _titel, _text: "verwerfen"
    gui_einsatz.stand_dialog = unerwartet
    ablage_beobachter.AKTIV = False
    brep_dienst.AKTIV = False
    drucken.starten = drucken.ordner_starten = lambda *_a: None
    drucker.slicer_suchen = lambda *_a, **_k: None
    os.startfile = lambda *_a, **_k: None
    anzeigetexte.windows_region = lambda: None


def pruefen(code: str, tmp: Path) -> dict:
    from dataclasses import replace

    from PySide6.QtWidgets import QApplication

    import werkzeugkontur
    from fensterpruefung import LANGE_MELDUNG, MINDESTBREITE_ZIEL, OPTIONEN_GROESSE_ZIEL, SEITEN, \
        mindestbreite_hauptfenster, ueberlappungen_mit_kennung
    from werkzeugkontur import gui_hilfekarte as hk
    from werkzeugkontur import pipeline, speicherbereinigung, sprache
    from werkzeugkontur.bausteine import BREITE_INSPEKTOR, Gruppe, inhalt_breite_ok
    from werkzeugkontur.bibliothek import Bibliothek, Eintrag
    from werkzeugkontur.gui import REITER_SCHUBLADEN, REITER_WERKZEUGE, Hauptfenster
    from werkzeugkontur.gui_optionen import OptionenDialog

    speicherbereinigung.automatik_aus()
    app = QApplication.instance() or QApplication([])
    pipeline.verfeinerer = lambda bild, maske, *_a: maske
    _wie_conftest(tmp)
    befunde: list[list[str]] = []

    def melden(kennung: str, text: str) -> None:
        befunde.append([kennung, text])

    def layout_pruefen(name: str, container) -> None:
        """Befunde von `ueberlappungen` ohne die, bei denen ein Widget nur niedriger ist als sein minimumSizeHint
        (Höhe der Drehfelder und Textfelder aus dem Stil, unabhängig von der Sprache); zu schmal zählt."""
        for kennung, text in ueberlappungen_mit_kennung(container):
            if not kennung.endswith(" zu niedrig"):
                melden(f"{name}: {kennung}", f"{name}: {text}")
    werte: dict = {"modul": werkzeugkontur.__file__}

    bib = Bibliothek.oeffnen(tmp / "Ablage" / "Bibliothek")
    bib.speichern(Eintrag("Messschieber mit einem recht langen Namen", _rechteck(238, 77), "Messzeug", hoehe_mm=16.0,
                          kennung="mess"))
    einst = tmp / "einstellungen.json"
    # Expertenmodus an (Block 144): alle Einstellungen sichtbar, damit jede Zeile gemessen wird
    einst.write_text(json.dumps({"farbmodus": "dunkel", "expertenmodus": True}), encoding="utf-8")
    f = Hauptfenster(einstellungsdatei=einst)
    werte["sprache"] = sprache.aktiv()
    if sprache.aktiv() != code:
        return {**werte, "befunde": [["Sprache", f"Sprache {sprache.aktiv()} statt {code}"]]}
    try:
        f.hauptordner_setzen(bib.ordner.parent)
        f.resize(1440, 900)
        f.show()
        QApplication.processEvents()

        def inspektor_pruefen(name: str, insp) -> None:
            for g in insp.koerper.findChildren(Gruppe):
                g._klappen(True, melden=False)
            QApplication.processEvents()
            if insp.width() != BREITE_INSPEKTOR:
                melden(f"{name}: Inspektorbreite", f"{name}: Inspektor {insp.width()} px statt {BREITE_INSPEKTOR}")
            if not inhalt_breite_ok(insp, False):
                melden(f"{name}: Inhalt zu breit", f"{name}: Inhalt {insp.koerper.minimumSizeHint().width()} px "
                       f"breiter als {insp.nutzbare_breite()} px (Fuß {insp.fuss.minimumSizeHint().width()} px)")
            layout_pruefen(name, insp)

        # Seiten mit langer Meldung bei Mindestbreite
        f.bereich_setzen(SEITEN["Einsatz"])
        e = f.einsatz_ansicht
        e.rueckfrage = lambda *_a: True
        e.hinzufuegen("mess")
        inspektoren = {"Erfassung": f.inspektor_erfassung, "Bibliotheken": f.bibliothek_ansicht.inspektor,
                       "Einsatz": e.inspektor, "Schublade": f.schublade_ansicht.inspektor}
        breiten = {}
        for name, index in SEITEN.items():
            f.bereich_setzen(index)
            f.statusBar().showMessage(LANGE_MELDUNG)
            breite = mindestbreite_hauptfenster(f)
            breiten[name] = breite
            if breite > MINDESTBREITE_ZIEL:
                melden(f"{name}: Mindestbreite", f"{name}: Mindestbreite {breite} px > {MINDESTBREITE_ZIEL}")
            f.resize(breite, 900)
            QApplication.processEvents()
            inspektor_pruefen(name, inspektoren[name])
        werte["mindestbreite"] = breiten
        breite = max(breiten.values())
        f.resize(breite, 900)

        # alle Auswahl-Seiten des Einsatzes
        f.bereich_setzen(SEITEN["Einsatz"])
        for art in e.auswahl_seiten:
            e._auswahl_seite_setzen(art)
            e._reiter_zeigen(1)
            inspektor_pruefen(f"Einsatz › Auswahl {art}", e.inspektor)
        e._reiter_zeigen(0)
        inspektor_pruefen("Einsatz › Einsatz", e.inspektor)

        # Bibliotheken: Werkzeug gewählt, Schublade gewählt
        f.bereich_setzen(SEITEN["Bibliotheken"])
        f.reiter_setzen(REITER_WERKZEUGE)
        f.bibliothek_ansicht.eintrag_waehlen("mess")
        inspektor_pruefen("Bibliotheken › Werkzeug", f.bibliothek_ansicht.inspektor)
        f.reiter_setzen(REITER_SCHUBLADEN)
        f.schubladen_ansicht.neue_schublade("Werkstatt", 1)
        inspektor_pruefen("Bibliotheken › Schublade", f.schubladen_ansicht.inspektor)
        f.bereich_setzen(SEITEN["Schublade"])
        inspektor_pruefen("Planer", f.schublade_ansicht.inspektor)
        f.resize(1440, 900)

        # Optionen auf 1440 × 900 mit langen Pfaden und Fehlertext
        lang = tmp / "Ein sehr langer Ordnername für die Sicherungen von PasstScho in der Werkstatt" / "2026"
        s = replace(f.optionen.sicherung, ziel1=lang, ziel2=lang / "zweites Ziel auf dem Netzlaufwerk",
                    fehler1="Sicherung fehlgeschlagen: Das Ziel ist nicht erreichbar (Netzlaufwerk getrennt).")
        o = replace(f.optionen, sicherung=s)
        o = o.mit_drucker(list(o.drucker) + [o.drucker[i % 3].umbenannt(f"Eigener Drucker mit langem Namen {i}")
                                             for i in range(5)])
        d = OptionenDialog(o, f)
        try:
            d.show()
            d.groesse_anpassen(812, 1400)
            QApplication.processEvents()
            werte["optionen"] = [d.width(), d.height()]
            if (d.width(), d.height()) != OPTIONEN_GROESSE_ZIEL:
                melden("Optionen: Größe", f"Optionen: {d.width()} × {d.height()} px statt {OPTIONEN_GROESSE_ZIEL}")
            for bereich in d.BEREICHE:                  # jede Seite einmal zeigen (Block 126)
                d.bereich_zeigen(bereich)
                QApplication.processEvents()
                name = f"Optionen › {bereich}"
                waagrecht = d.scrolls[bereich].horizontalScrollBar().maximum()
                if waagrecht:
                    melden(f"{name}: Bildlauf waagrecht", f"{name}: waagrecht {waagrecht} px Bildlauf")
                senkrecht = d.scrolls[bereich].verticalScrollBar().maximum()
                if senkrecht:
                    melden(f"{name}: Bildlauf senkrecht", f"{name}: senkrecht {senkrecht} px Bildlauf")
                fuss = [w for w in (d.label_version, d.knopf_abbrechen, d.knopf_uebernehmen)
                        if not d.rect().contains(w.geometry().translated(w.parentWidget().mapTo(d, w.pos()) - w.pos()))]
                if fuss:
                    melden(f"{name}: Fuß", f"{name}: Fuß nicht ganz sichtbar")
                layout_pruefen(name, d)
        finally:
            d.close()

        # Standard-Bin-Dialog (Block 127): beide Arten und „Fächer gleich teilen“, mit Überstand
        from werkzeugkontur.gui_einsatz import STANDARDBIN_VOLL, StandardBinDialog
        for art, nur in (("faecher", False), (STANDARDBIN_VOLL, False), ("faecher", True)):
            sb = StandardBinDialog(f, {"art": art, "ueberstand": {"rechts": 10.0}}, nur_faecher=nur)
            try:
                sb.show()
                QApplication.processEvents()
                layout_pruefen(f"Standard-Bin {art}{' nur Fächer' if nur else ''}", sb)
            finally:
                sb.close()
                sb.deleteLater()

        # Dialog „Als Standard setzen“ (Block 129): längste Werte (beide Löcher, erhaben in Farbe), jede Zeile mit
        # „bisher …“, und beim Bin mit Fächern mit gesperrten Zeilen
        from werkzeugkontur import einsatzmodell as em
        from werkzeugkontur import gridmass as gm
        from werkzeugkontur.gui_einsatz_vorgaben import VorgabenDialog
        lang = em.Einsatz(lippe=False, loecher=gm.Loecher(True, True, 10.5, 2.4, 3.5, 6.5, gm.Lochmuster.ECKEN),
                          boden_mm=12.5, boden_sparen=True, tiefe_mm=25.5, offset_mm=1.5, fase_mm=2.5, steg_mm=8.5,
                          schrift=em.SCHRIFT_ERHABEN, schrift_hoehe_mm=1.5, schrift_farbig=True)
        bin_ = em.einsatz_neu()
        bin_.breite, bin_.tiefe, bin_.hoehe = 2, 1, 6
        em.faecher_gleich(bin_, 2, 1)
        for name, einsatz in (("Einsatz", lang), ("Bin mit Fächern", bin_)):
            vd = VorgabenDialog(f, einsatz)
            try:
                vd.show()
                QApplication.processEvents()
                layout_pruefen(f"Als Standard setzen {name}", vd)
            finally:
                vd.close()
                vd.deleteLater()

        # Drucker-Dialog (Block 127: Zeile Reinigungsturm) mit dem H3C, Breite wie gebaut
        from werkzeugkontur import drucker as dr
        from werkzeugkontur.gui_optionen import DruckerDialog
        dd = DruckerDialog(dr.BAMBU_H3C, [], f)
        try:
            dd.show()
            QApplication.processEvents()
            werte["druckerdialog"] = [dd.width(), dd.height()]
            layout_pruefen("Drucker-Dialog", dd)
        finally:
            dd.close()

        # Hilfe-Karten
        karte = hk.KartenFenster()
        try:
            breite_text = hk.KARTE_BREITE - 2 - 28
            for schluessel in hk.KARTEN:
                karte.zeigen_fuer(schluessel)
                karte.show()
                QApplication.processEvents()
                titel = karte.label_titel.sizeHint().width()
                if titel > breite_text:
                    melden(f"Hilfe-Karte {schluessel}: Titel zu breit",
                           f"Hilfe-Karte {schluessel}: Titel {titel} px breiter als {breite_text} px")
                layout_pruefen(f"Hilfe-Karte {schluessel}", karte)
        finally:
            karte.close()
            karte.deleteLater()

        # Hilfefenster (Block 133) in der kleinsten Größe: Kopf mit Pfeilen und Suchfeld ohne Überdecken
        from werkzeugkontur import gui_hilfe
        hilfe = f.hilfe_oeffnen()
        try:
            hilfe.resize(gui_hilfe.GROESSE_MIN)
            QApplication.processEvents()
            layout_pruefen("Hilfefenster", hilfe)
        finally:
            hilfe.close()
    finally:
        f.close()
        f.deleteLater()
        QApplication.processEvents()
        from werkzeugkontur import gui_vorschau3d
        gui_vorschau3d.rechenprozess_beenden()          # 3D-Vorschau rechnet in einem eigenen Prozess
    return {**werte, "befunde": befunde}


def main() -> int:
    import faulthandler
    code, ausgabe = sys.argv[1], Path(sys.argv[2])
    faulthandler.dump_traceback_later(float(os.environ.get("BREITE_HAENGT_S", "150")), exit=True)
    if len(sys.argv) > 3:
        arbeit = Path(sys.argv[3])
        arbeit.mkdir(parents=True, exist_ok=True)
        ergebnis = pruefen(code, arbeit)
    else:
        with tempfile.TemporaryDirectory(prefix="breite_") as tmp:
            ergebnis = pruefen(code, Path(tmp))
    ausgabe.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
