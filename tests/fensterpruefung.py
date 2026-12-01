# SPDX-License-Identifier: GPL-3.0-or-later
"""Wiederverwendbare Prüfungen für Fenstergröße und Layout (Block 124).

Gedacht auch für die Sprachen (Block 123): dieselben Prüfungen je Sprache wiederholen, z. B.

    for sprache in SPRACHEN:
        sprache_setzen(sprache)
        assert mindestbreite_hauptfenster(fenster) <= MINDESTBREITE_ZIEL
        assert ueberlappungen(dialog.gruppe_sicherung) == []
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QAbstractScrollArea, QApplication, QLabel, QWidget

MINDESTBREITE_ZIEL = 1360        # Hauptfenster: Luft unter 1440 px für längere Texte (Französisch, Spanisch)
OPTIONEN_GROESSE_ZIEL = (860, 600)   # Optionen-Dialog, feste Größe (Block 126): passt auf 1440 × 900 bei 125 %

SEITEN = {"Erfassung": 0, "Bibliotheken": 1, "Einsatz": 2, "Schublade": 3}   # Index in Hauptfenster.bereiche

# Lange Meldung für die Statuszeile: ein Text wie nach einem Export mit Pfad, länger als jedes Fenster breit
LANGE_MELDUNG = ("Exportiert nach C:/Users/Benutzer/Documents/PasstScho/Einsätze/Ein sehr langer Name eines "
                 "Einsatzes für die Werkstatt im Keller.dxf, .svg und .3mf. Der Slicer wurde mit der Datei gestartet; "
                 "die Stückliste liegt daneben im selben Ordner.")


def _statuszeile_neu(fenster) -> None:
    """QStatusBar ordnet sein inneres Layout erst bei einem LayoutRequest neu (sonst z. B. beim nächsten Ändern der
    Fenstergröße); bis dahin liefert minimumSizeHint den alten Wert. Hier sofort, damit eine neue Meldung zählt."""
    QApplication.processEvents()
    QApplication.sendEvent(fenster.statusBar(), QEvent(QEvent.LayoutRequest))
    QApplication.processEvents()


def mindestbreite_hauptfenster(fenster) -> int:
    """Kleinste Breite, auf die sich das Hauptfenster ziehen lässt (Mindestgröße aus den Layouts, samt Statuszeile)."""
    _statuszeile_neu(fenster)
    return max(fenster.minimumSizeHint().width(), fenster.minimumWidth())


def breiten_je_seite(fenster) -> dict[str, int]:
    """Mindestbreite je Seite: der Seiteninhalt allein (der Stapel nimmt sonst das Größte aller Seiten), dazu die
    Kopfleiste und die Statuszeile, die auf allen Seiten mitzählen. Zeigt, was die Breite treibt."""
    _statuszeile_neu(fenster)
    werte = {name: fenster.bereiche.widget(i).minimumSizeHint().width() for name, i in SEITEN.items()}
    kopf = fenster.centralWidget().findChild(QWidget, "kopfleiste")
    if kopf is not None:
        werte["Kopfleiste"] = kopf.minimumSizeHint().width()
    werte["Statuszeile"] = fenster.statusBar().minimumSizeHint().width()
    return werte


def ueberlappungen(container: QWidget) -> list[str]:
    """Layoutfehler unter `container` (sichtbar, nach show() und processEvents()):

    - zwei sichtbare Geschwister-Widgets überdecken sich,
    - ein Widget ragt über das Rechteck seines Elternteils hinaus (außer im Viewport einer Scrollfläche, dort ist
      das gewollt),
    - ein Widget ist kleiner als sein minimumSizeHint (Text oder Knopf abgeschnitten),
    - ein umbrechendes Label ist niedriger, als sein Text bei dieser Breite braucht.

    Liefert lesbare Befunde, leer heißt in Ordnung.

    Vorher werden alle Layouts unter `container` aktiviert: Eine Seite, die gerade erst sichtbar wurde (Reiter
    „Auswahl“, aufgeklappte Gruppe), hat sonst bis zum nächsten LayoutRequest noch die Größe aus ihrem sizeHint an
    der Stelle (0, 0) und würde als Befund gemeldet, ohne dass das Programm sie je so zeigt. (Den Befund „Kind bei
    (0, 0) mit 464 px in 378 px“ aus den Prüfskripten der Übersetzer erklärt das nicht sicher: Er ließ sich mit
    ihrem Skript weder auf main noch nach der Nacharbeit nachstellen, Ursache offen.)"""
    return [text for _kennung, text in _befunde(container)]


def ueberlappungen_mit_kennung(container: QWidget) -> list[tuple[str, str]]:
    """Wie `ueberlappungen`, je Befund mit einer Kennung ohne Texte und Zahlen: Pfad des Widgets ab dem nächsten
    Vorfahren mit objectName (sonst Klasse und Nummer unter den Geschwistern) und die Art des Befunds. So lassen sich
    Befunde verschiedener Sprachen vergleichen (Block 125)."""
    return _befunde(container)


def widget_pfad(w: QWidget, container: QWidget) -> str:
    """Sprachunabhängiger Pfad von `w` unter `container`, z. B. `auswahl_form/QDoubleSpinBox1`: je Stufe Klasse (oder
    objectName) und Nummer unter den gleichartigen Geschwistern, bis zu einem objectName, der unter `container`
    eindeutig ist."""
    teile = []
    while w is not None and w is not container:
        eltern = w.parentWidget()
        name = w.objectName()
        if name and len(container.findChildren(QWidget, name)) == 1:
            teile.append(name)
            break
        geschwister = [] if eltern is None else [
            k for k in eltern.findChildren(QWidget, options=Qt.FindDirectChildrenOnly)
            if type(k) is type(w) and k.objectName() == name]
        teile.append(f"{name or type(w).__name__}{geschwister.index(w) if w in geschwister else ''}")
        w = eltern
    return "/".join(reversed(teile))


def _befunde(container: QWidget) -> list[tuple[str, str]]:
    QApplication.processEvents()
    for w in [container, *container.findChildren(QWidget)]:
        if w.layout() is not None and w.isVisible():
            w.layout().activate()
    befunde: list[tuple[str, str]] = []

    def name(w: QWidget) -> str:
        text = w.text() if hasattr(w, "text") and callable(w.text) else ""
        return f"{type(w).__name__}({w.objectName() or text[:30]!r})"

    def pfad(w: QWidget) -> str:
        return widget_pfad(w, container)

    def pruefen(eltern: QWidget) -> None:
        kinder = [k for k in eltern.findChildren(QWidget, options=Qt.FindDirectChildrenOnly)
                  if k.isVisible() and not k.isWindow() and k.width() > 0 and k.height() > 0]
        for i, a in enumerate(kinder):
            for b in kinder[i + 1:]:
                schnitt = a.geometry().intersected(b.geometry())
                if schnitt.width() > 1 and schnitt.height() > 1:
                    befunde.append((f"{pfad(a)} überdeckt {pfad(b)}", f"{name(a)} überdeckt {name(b)}"))
        scroll = eltern.parentWidget()
        im_viewport = isinstance(scroll, QAbstractScrollArea) and scroll.viewport() is eltern
        for k in kinder:
            if not im_viewport and not eltern.rect().contains(k.geometry()):
                befunde.append((f"{pfad(k)} ragt aus", f"{name(k)} ragt aus {name(eltern)}: {k.geometry().getRect()} "
                                                      f"in {eltern.width()}×{eltern.height()}"))
            msh = k.minimumSizeHint()
            if msh.isValid() and k.width() < msh.width():
                befunde.append((f"{pfad(k)} zu schmal", f"{name(k)} kleiner als nötig: {k.width()}×{k.height()} statt "
                                                       f"{msh.width()}×{msh.height()}"))
            elif msh.isValid() and k.height() < msh.height():
                befunde.append((f"{pfad(k)} zu niedrig", f"{name(k)} kleiner als nötig: {k.width()}×{k.height()} "
                                                        f"statt {msh.width()}×{msh.height()}"))
            if isinstance(k, QLabel) and k.wordWrap() and k.text():
                noetig = k.heightForWidth(k.width())
                if noetig > k.height():
                    befunde.append((f"{pfad(k)} abgeschnitten",
                                    f"{name(k)} abgeschnitten: {k.height()} px statt {noetig} px hoch"))
            pruefen(k)

    pruefen(container)
    return befunde


# Tooltips (Block 126, Lastenheft UI14)

TOOLTIP_MAX = 90                 # Zeichen je Tooltip im Deutschen, eine Zeile


def _tooltip_text(roh) -> str:
    """Tooltip als reiner Text: HTML-Tags weg, <br> wird zum Zeilenumbruch. Umbrüche bleiben (`\n`), damit
    `tooltip_zu_lang` einen mehrzeiligen Tooltip erkennt."""
    import re
    text = str(roh or "")
    if "<" in text and ">" in text:
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return text.strip()


def tooltips_sammeln(wurzel: QWidget) -> list[tuple[str, str]]:
    """Alle Tooltips unter `wurzel` (auch versteckte Widgets und eigene Fenster darunter) als (Kennung, Text).

    Gesammelt werden `toolTip()` jedes Widgets, die Tooltips der Reiter (`QTabBar.tabToolTip`), `Qt.ToolTipRole`
    aller Einträge in Listen, Bäumen, Tabellen und Auswahllisten (rekursiv durch das Model) und die Tooltips der
    Elemente in Grafikszenen. Die Kennung ist der sprachunabhängige `widget_pfad`, bei Einträgen mit Zeile und Spalte
    (`pfad[2,0]`, im Baum `pfad[1/2,0]`), bei Reitern `pfad<tab 1>`, bei Szenenelementen `pfad{Klasse}`. Der Text ist
    ohne HTML-Tags, Zeilenumbrüche bleiben (`\n`)."""
    from PySide6.QtWidgets import QAbstractItemView, QComboBox, QGraphicsView, QTabBar

    ergebnis: list[tuple[str, str]] = []
    gesehen_models: set[int] = set()

    def model_durchgehen(model, pfad: str) -> None:
        if model is None or id(model) in gesehen_models:
            return
        gesehen_models.add(id(model))

        def spalten(eltern) -> int:
            try:
                return max(1, model.columnCount(eltern))
            except TypeError:                                  # Listen-Models: columnCount ist dort privat
                return 1

        def zweig(eltern, praefix: str) -> None:
            for r in range(model.rowCount(eltern)):
                for c in range(spalten(eltern)):
                    index = model.index(r, c, eltern)
                    text = _tooltip_text(model.data(index, Qt.ToolTipRole))
                    if text:
                        ergebnis.append((f"{pfad}[{praefix}{r},{c}]", text))
                    if c == 0 and model.rowCount(index) > 0:
                        zweig(index, f"{praefix}{r}/")
        zweig(QModelIndex(), "")

    from PySide6.QtCore import QModelIndex
    for w in [wurzel, *wurzel.findChildren(QWidget)]:
        pfad = widget_pfad(w, wurzel) or type(w).__name__
        text = _tooltip_text(w.toolTip())
        if text:
            ergebnis.append((pfad, text))
        if isinstance(w, QTabBar):
            for i in range(w.count()):
                text = _tooltip_text(w.tabToolTip(i))
                if text:
                    ergebnis.append((f"{pfad}<tab {i}>", text))
        if isinstance(w, QAbstractItemView):
            model_durchgehen(w.model(), pfad)
        elif isinstance(w, QComboBox):
            model_durchgehen(w.model(), pfad)
        if isinstance(w, QGraphicsView) and w.scene() is not None and id(w.scene()) not in gesehen_models:
            gesehen_models.add(id(w.scene()))
            for item in w.scene().items():
                text = _tooltip_text(item.toolTip())
                if text:
                    ergebnis.append((f"{pfad}{{{type(item).__name__}}}", text))
    # Aktionen mit eigenem Tooltip: Kontextmenüs zeigen ihn (`gui_kontextmenue.menue_bauen`, toolTipsVisible)
    from PySide6.QtGui import QAction
    for eltern in [wurzel, *wurzel.findChildren(QWidget)]:
        aktionen = eltern.findChildren(QAction, options=Qt.FindDirectChildrenOnly)
        for i, a in enumerate(aktionen):
            text = _tooltip_text(a.toolTip())
            ohne = a.text().replace("&&", "\0").replace("&", "").replace("\0", "&").strip()
            if text and text not in (ohne, ohne.removesuffix("...").strip(), ohne.removesuffix("…").strip()):
                pfad = widget_pfad(eltern, wurzel) or type(eltern).__name__
                ergebnis.append((f"{pfad}#{a.objectName() or f'aktion{i}'}", text))
    return ergebnis


def tooltip_zu_lang(text: str, grenze: int = TOOLTIP_MAX) -> bool:
    """Länger als `grenze` Zeichen oder mehr als eine Zeile?"""
    return len(text) > grenze or "\n" in text


def tooltips_oberflaeche(fenster, kennung: str, bild=None) -> dict[str, str]:
    """Alle Tooltips der Oberfläche, wie Block 126 sie prüft: `fenster` (Hauptfenster mit Hauptordner, gezeigt) wird
    durch die Zustände geschaltet, nach jedem werden die Tooltips gesammelt (`tooltips_sammeln`), je Kennung der
    längste Text. `kennung`: ein Werkzeug der Bibliothek.

    - Erfassung mit `bild` (falls angegeben), jeder Abschnitt einmal offen
    - Einsatz mit dem ersten Werkzeug der Bibliothek, Griffmulde, Kreis, Text, Code und Schnittlinie; jede Seite des
      Reiters „Auswahl“, danach ein Standard-Bin mit Fächern (gesperrte Felder, Wand gewählt)
    - Bibliotheken › Werkzeuge mit gewähltem Werkzeug, › Einsätze, › Schubladen mit neuer Schublade; Planer
    - Dialoge, die die Oberfläche öffnet: Übernahme, Export (Erfassung, Einsatz, Grundplatten), Standard-Bin, Raster,
      „Als Standard setzen“ (auch beim Bin mit Fächern), Listen, Katalog, Stückliste, Druckauftrag. Modale Dialoge
      werden beim Öffnen gesammelt und abgebrochen; Datei-, Eingabe- und Meldungsdialoge antworten leer bzw. mit
      „Nein“.

    Kennungen der Dialoge beginnen mit `Dialog <Klasse>: `. Der Optionen-Dialog gehört nicht dazu (eigene Prüfung)."""
    from unittest import mock

    from PySide6.QtWidgets import QDialog, QFileDialog, QInputDialog, QMessageBox

    app = QApplication.instance()
    alle: dict[str, str] = {}

    def merken(paare, praefix: str = "") -> None:
        for kennung, text in paare:
            kennung = praefix + kennung
            if len(text) > len(alle.get(kennung, "")):
                alle[kennung] = text

    def sammeln() -> None:
        app.processEvents()
        merken(tooltips_sammeln(fenster))
        for w in QApplication.topLevelWidgets():          # nicht modal geöffnete Dialoge (Katalog)
            if isinstance(w, QDialog) and w.isVisible() and type(w).__name__ != "OptionenDialog":
                merken(tooltips_sammeln(w), f"Dialog {type(w).__name__}: ")

    def dialog_exec(dialog, *_a, **_k):
        if type(dialog).__name__ not in ("OptionenDialog", "DruckerDialog", "QMessageBox"):
            dialog.show()
            app.processEvents()
            merken(tooltips_sammeln(dialog), f"Dialog {type(dialog).__name__}: ")
            dialog.hide()
        return QDialog.Rejected

    from werkzeugkontur.gui import REITER_EINSAETZE, REITER_SCHUBLADEN, REITER_WERKZEUGE
    flicken = [mock.patch.object(QDialog, "exec", dialog_exec),
               mock.patch.object(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", ""))),
               mock.patch.object(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", ""))),
               mock.patch.object(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: "")),
               mock.patch.object(QInputDialog, "getText", staticmethod(lambda *a, **k: ("", False))),
               mock.patch.object(QInputDialog, "getDouble", staticmethod(lambda *a, **k: (0.0, False))),
               mock.patch.object(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("", False))),
               mock.patch.object(QInputDialog, "getInt", staticmethod(lambda *a, **k: (0, False))),
               mock.patch.object(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.No)),
               mock.patch.object(QMessageBox, "warning", staticmethod(lambda *a, **k: QMessageBox.Ok)),
               mock.patch.object(QMessageBox, "information", staticmethod(lambda *a, **k: QMessageBox.Ok)),
               mock.patch.object(QMessageBox, "critical", staticmethod(lambda *a, **k: QMessageBox.Ok))]
    for f in flicken:
        f.start()
    try:
        sammeln()
        # Erfassung
        if bild is not None:
            fenster.bild_laden(bild)
        for abschnitt in fenster.abschnitte:
            if not abschnitt.aufgeklappt:
                abschnitt.kopf.click()
            sammeln()
        if bild is not None:
            fenster.knopf_bibliothek.click()                   # Übernahme-Dialog
            fenster.knopf_export.click()                       # Export-Dialog der Erfassung
        # Einsatz
        fenster.bereich_setzen(SEITEN["Einsatz"])
        e = fenster.einsatz_ansicht
        e.rueckfrage = lambda *_a: True
        pid = e.hinzufuegen(kennung)
        from werkzeugkontur import einsatzmodell as em
        e.waehlen(pid)
        sammeln()
        mulde = e.mulde_anlegen((-10.0, 0.0), (10.0, 0.0))
        form = e.form_anlegen(em.FORM_KREIS, (0.0, 0.0), 10.0)
        text = e.text_anlegen((0.0, 10.0))
        code = e.code_anlegen((5.0, -5.0))
        linie = e.linie_anlegen([(-5.0, -60.0), (-5.0, 60.0)])
        for waehlen, id in ((e.waehlen, pid), (e.mulde_waehlen, mulde), (e.form_waehlen, form),
                            (e.text_waehlen, text), (e.text_waehlen, code), (e.linie_waehlen, linie)):
            if id is not None:
                waehlen(id)
                e._reiter_zeigen(1)
                sammeln()
        if linie is not None:                                  # Teil links der Schnittlinie als Zone wählen
            e.linie_waehlen(linie)
            zone = e.teil_waehlen(pid, (-60.0, 0.0))
            if zone is not None:
                e.zone_waehlen(zone)
                e._reiter_zeigen(1)
                sammeln()
        e.name_abfrage = lambda _name: "Einsatz Tooltips"
        einsatz_pfad = e.speichern()                           # für die Listen in Einsätze, Vorrat und Schublade
        for art in e.auswahl_seiten:
            e._auswahl_seite_setzen(art)
            e._reiter_zeigen(1)
            sammeln()
        e._reiter_zeigen(0)
        sammeln()
        e.knopf_export.click()                                 # Export-Dialog des Einsatzes
        e.knopf_raster.click()                                 # Raster-Dialog
        e.knopf_standardbin.click()                            # Standard-Bin-Dialog (abgebrochen)
        e.knopf_einsatz_standard.click()                       # „Als Standard setzen“ (Block 129, abgebrochen)
        if e.standardbin_neu({"breite": 3, "tiefe": 2, "hoehe": 6, "faecher_x": 2, "faecher_y": 2}, fragen=False):
            e.knopf_einsatz_standard.click()                   # gesperrte Zeilen eines Bins mit Fächern
            plan = e.plan_aktuell()
            if plan is not None and plan.waende():
                e.wand_waehlen(plan.waende()[0].id)
                e._reiter_zeigen(1)
            sammeln()
            e._reiter_zeigen(0)
            sammeln()
        # Bibliotheken
        fenster.bereich_setzen(SEITEN["Bibliotheken"])
        fenster.reiter_setzen(REITER_WERKZEUGE)
        b = fenster.bibliothek_ansicht
        b.eintrag_waehlen(kennung)
        sammeln()
        b.aktion_listen.trigger()                              # Listen-Dialog
        b.aktion_katalog.trigger()                             # Katalog (nicht modal)
        sammeln()
        if getattr(b, "katalog_dialog", None) is not None:
            b.katalog_dialog.close()
        fenster.reiter_setzen(REITER_EINSAETZE)
        if einsatz_pfad is not None:
            fenster.einsaetze_ansicht.einsatz_waehlen(einsatz_pfad.stem)
        sammeln()
        fenster.reiter_setzen(REITER_SCHUBLADEN)
        s = fenster.schubladen_ansicht
        schublade = s.neue_schublade("Werkstatt", 1)
        sammeln()
        s.innenmass_setzen(schublade, 510.0, 335.0, 100.0)
        if einsatz_pfad is not None:                           # Einsatz in die Schublade legen (wie conftest)
            from werkzeugkontur import schubladen as sb
            alt = sb.lesen(s.ordner)
            neu = alt.kopie()
            sb.posten_setzen(neu.finden(schublade).liste("einsatz"), einsatz_pfad.stem, 1)
            sb.aenderung(s.ordner, alt, neu).anwenden()
            s.laden()
        sammeln()
        s.aktion_stueckliste.trigger()                         # Stückliste
        sammeln()
        # Planer mit der Schublade
        fenster.schublade_planen(schublade)
        sammeln()
        p = fenster.schublade_ansicht
        for knopf in p.werkzeug_knoepfe.values():
            knopf.click()
            sammeln()
        p.knopf_grundplatten.click()                           # Export-Dialog der Grundplatten
        p.knopf_druckauftrag.click()
        sammeln()
    finally:
        for f in reversed(flicken):
            f.stop()
    return alle
