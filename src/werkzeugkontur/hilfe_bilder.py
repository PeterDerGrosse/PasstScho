# SPDX-License-Identifier: GPL-3.0-or-later
"""Bildschirmfotos für die Hilfe (Block 133, S103), je Sprache und Farbmodus aus der laufenden Software.

    python -m werkzeugkontur.hilfe_bilder [--sprache de,en,...] [--modus dunkel,hell] [--ziel build/hilfe_bilder]
                                          [--szenen name,...] [--parallel 2]

schreibt `<ziel>/<sprache>/<modus>/<name>.png` für die festen Namen in SZENEN (Schnittstelle der Hilfe, Block 133).
Ohne `--sprache` alle Sprachen der Software, ohne `--modus` beide Farbmodi. Die Sprache gilt einmal je Prozess
(`sprache.UMGEBUNG`), deshalb läuft jede Kombination aus Sprache und Modus in einem eigenen Prozess
(`--intern`). Qt läuft immer mit der Plattform „offscreen“: kein Fenster erscheint auf dem Bildschirm, ein Klick
des Nutzers kann nichts verfälschen.

Durchgang wie im Kapitel „Erste Schritte“: in einem Temp-Ordner (Hauptordner, Dokumente, %LOCALAPPDATA%) das Foto
`Beispielbild/Abisolierzange.JPG` öffnen, die Schritte der Erfassung zeigen, die Zange in die Bibliothek übernehmen,
daraus einen Einsatz machen, ihn speichern, in eine Schublade legen und die Seiten aufnehmen. Modale Dialoge werden
nicht ausgeführt: `QDialog.exec` zeigt den Dialog, nimmt ihn auf (wenn die Szene ihn erwartet) und gibt
„Abbrechen“ bzw. bei der Übernahme „OK“ zurück; Meldungsfenster antworten mit ihrer Vorgabe.

Die 3D-Vorschau zeichnet ohne Bildschirm kein OpenGL. Für `einsatz_3d` malt `netz_bild` das Netz der Vorschau
deshalb mit QPainter in die Fläche der Ansicht (flach schattiert wie der Shader, Tiefe nach Maler-Verfahren).

`hilfe_fenster` öffnet das Hilfefenster bei „Erste Schritte“ mit den Bildschirmfotos aus `--ziel`,
`massstab_eigener` zeigt den eigenen Maßstab (Block 134) am Foto `Beispielbild/KnipexSeitenschneider.JPG`. Szenen,
die es im Stand der Software nicht gibt, werden mit Meldung übersprungen. Jeder andere Fehler zählt, auch in einer
Vorstufe einer nicht gewählten Szene (`--szenen`): Rückgabewert 0 nur, wenn alles durchkam, sonst 1, mit dem Ende des
Protokolls des Laufs. Fehlt, was eine Szene zeigen soll (kein Werkzeug erkannt, Gruppe nicht gefunden), scheitert
sie, statt ein leeres Bild als „ok“ zu schreiben. Modale Wege ohne Ersatz (Dateidialoge, Kontextmenüs, Eingabedialoge) sind Fehler statt Hänger.
Vor jeder Aufnahme prüft `pfade_pruefen`, dass kein sichtbarer Text den Temp-Pfad oder das Benutzerverzeichnis zeigt.

Jeder Lauf hat eine Frist (`--zeit`, Standard ZEIT_S); danach bricht er hart ab. Sein TEMP liegt im Arbeitsordner
des Elternprozesses, der ihn am Ende samt allem, was liegen blieb, löscht.

`lauf` ersetzt Klassen von Qt und der Software für den ganzen Prozess (`QDialog.exec`, Meldungsfenster, Ordner):
nur in einem eigenen Prozess aufrufen, nicht im Prozess von pytest."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_SCHRIFTEN = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"


def _offscreen() -> None:
    """Nie sichtbare Fenster (auch in den Unterprozessen); erst beim Aufruf, nicht beim Import des Moduls."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    if _SCHRIFTEN.is_dir():
        os.environ.setdefault("QT_QPA_FONTDIR", str(_SCHRIFTEN))

PROJEKT = Path(__file__).resolve().parents[2]
FOTO = PROJEKT / "Beispielbild" / "Abisolierzange.JPG"
FOTO_MASSSTAB = PROJEKT / "Beispielbild" / "KnipexSeitenschneider.JPG"     # Szene massstab_eigener (F60)
ZIEL = PROJEKT / "build" / "hilfe_bilder"
MODI = ("dunkel", "hell")
FENSTER = (1460, 900)
WARTEN_3D_S = 120.0
ZEIT_S = 180.0                   # Frist je Lauf (gemessen 11 bis 14 s)
NACHFRIST_S = 15.0               # so lange wartet der Elternprozess nach der Frist, bevor er den Lauf beendet
# Statt der Temp-Pfade (mit dem Benutzernamen) zeigen die Bilder diese Beispielpfade
BEISPIEL_DOKUMENTE = r"C:\Users\Benutzer\Documents"
BEISPIEL_TEMP = r"C:\Users\Benutzer\AppData\Local\Temp"

# Feste Namen (Schnittstelle der Hilfe, Block 133), in der Reihenfolge des Durchgangs
SZENEN = ("erfassung_start", "einsatz_leer", "optionen", "erfassung_bezug", "erfassung_erkannt", "erfassung_kontur",
          "uebernahme_dialog", "einsatz_zange", "export_dialog", "einsatz_3d", "bibliothek_werkzeuge",
          "bibliothek_einsaetze", "schublade_planer", "grundplatte", "bibliothek_schubladen", "hilfe_fenster",
          "massstab_eigener")


class Uebersprungen(Exception):
    """Die Szene gibt es in diesem Stand der Software nicht."""


# Netz der 3D-Vorschau ohne OpenGL

def netz_bild(ansicht, breite: int, hoehe: int):
    """Das Netz einer `NetzAnsicht` mit ihrer Kamera als QImage, flach schattiert wie `_SHADER_FLAECHEN`
    (Grundfarbe, Böden nach Tiefe, zweite Farbe, rote Taschen, Schnittfläche des Querschnitts), Dreiecke von hinten
    nach vorn gemalt, darüber die Einblendung (Titel oben links, Bedienung unten). Mit Querschnitt (Block 146) fällt
    wie im Shader die Seite vor der Ebene weg: Dreiecke, die sie kreuzen, werden an ihr abgeschnitten."""
    import numpy as np
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPolygonF

    from . import gui_vorschau3d as v3
    from .sprache import tx
    from .stil import farbe

    bild = QImage(breite, hoehe, QImage.Format_ARGB32_Premultiplied)
    bild.fill(farbe("bildflaeche"))
    p = QPainter(bild)
    try:
        netz = ansicht.netz
        if netz is not None and not netz.leer:
            k = ansicht.kamera
            k.seitenverhaeltnis = breite / max(hoehe, 1)
            daten = netz.flach_mit_stufen(ansicht._oben_mm)
            if ansicht.rote_bereiche:
                rot = netz.in_bereichen(ansicht.rote_bereiche)
                daten[np.repeat(rot, 3), 6] = v3.ROT
            if ansicht._kappe is not None and ansicht.schnitt is not None:
                daten = np.vstack([daten, ansicht._kappe])
            ecken = daten[:, :3].reshape(-1, 3, 3).astype(float)
            normale = daten[0::3, 3:6].astype(float)
            stufe = daten[0::3, 6].astype(float)
            m = k.ansicht()
            rechts, hoch = m[0, :3], m[1, :3]
            licht1 = (k.auge() - k.ziel) + (rechts * 0.35 + hoch * 0.6) * k.abstand
            licht1 /= np.linalg.norm(licht1)
            licht2 = np.array([-0.4, 0.3, 1.0])
            licht2 /= np.linalg.norm(licht2)
            hell = np.minimum(0.28 + 0.62 * np.abs(normale @ licht1) + 0.22 * np.abs(normale @ licht2), 1.15)

            def rgb(c: QColor) -> np.ndarray:
                return np.array([c.redF(), c.greenF(), c.blueF()])
            grund = rgb(farbe("text_gedaempft"))
            boden = (rgb(QColor(v3.BODEN_FLACH))[None, :] * (1 - np.clip(stufe, 0, 1))[:, None]
                     + rgb(QColor(v3.BODEN_TIEF))[None, :] * np.clip(stufe, 0, 1)[:, None])
            f = np.where((stufe > 0.001)[:, None], boden, grund[None, :])
            f = np.where((stufe <= -0.5)[:, None], rgb(QColor(v3.ZWEITFARBE))[None, :], f)
            f = np.where((stufe <= -1.5)[:, None], rgb(farbe("fehler"))[None, :], f)
            f = np.where((stufe <= -2.5)[:, None], rgb(farbe("akzent"))[None, :], f)
            f = np.clip(f * hell[:, None], 0, 1)

            # je Vieleck vier Ecken (ein Dreieck wiederholt seine letzte), so bleibt die Projektion ein Aufruf
            vielecke = np.concatenate([ecken, ecken[:, 2:3]], axis=1)
            gueltig = np.ones(len(vielecke), bool)
            ebene = ansicht.schnitt_ebene()
            if ebene is not None:
                seite = ecken @ np.asarray(ebene[0], dtype=float) - ebene[1]
                gueltig = ~np.all(seite > 0, axis=1)
                kreuzt = np.flatnonzero(gueltig & np.any(seite > 0, axis=1))
                for i, ecke in zip(kreuzt, _abschneiden(list(ecken[kreuzt]), *ebene)):
                    if ecke is None:
                        gueltig[i] = False
                    else:
                        vielecke[i] = np.vstack([ecke, ecke[-1:]])[:4]
            h = np.concatenate([vielecke.reshape(-1, 3), np.ones((len(vielecke) * 4, 1))], axis=1) @ k.matrix().T
            w = h[:, 3:4]
            ndc = h[:, :3] / w
            x = ((ndc[:, 0] + 1) / 2 * breite).reshape(-1, 4)
            y = ((1 - ndc[:, 1]) / 2 * hoehe).reshape(-1, 4)
            tiefe = w.reshape(-1, 4).mean(axis=1)               # Abstand vor der Kamera
            sichtbar = np.all(w.reshape(-1, 4) > 0, axis=1) & gueltig
            reihe = np.argsort(-tiefe)
            p.setRenderHint(QPainter.Antialiasing, True)
            for i in reihe:
                if not sichtbar[i]:
                    continue
                c = QColor.fromRgbF(*f[i])
                p.setPen(QPen(c, 0.6))
                p.setBrush(QBrush(c))
                p.drawPolygon(QPolygonF([QPointF(x[i, j], y[i, j]) for j in range(4)]))
            ansicht.weggeschnitten_zeichnen(p, breite, hoehe)
        rand = 12
        r = QRectF(rand, rand + ansicht.oben_frei, breite - 2 * rand, hoehe - 2 * rand - ansicht.oben_frei)
        p.setFont(ansicht.font())
        if ansicht.titel:
            p.setPen(farbe("text"))
            p.drawText(r, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, ansicht.titel)
        unten = ansicht.meldung or ansicht.bedienung()
        p.setPen(farbe("fehler" if ansicht.meldung_fehler else "warnung") if ansicht.meldung
                 else farbe("text_gedaempft"))
        p.drawText(r, Qt.AlignLeft | Qt.AlignBottom | Qt.TextWordWrap, unten)
    finally:
        p.end()
    return bild


def _abschneiden(vielecke: list, n, d: float) -> list:
    """Vielecke an der Ebene n · p = d abschneiden (Sutherland-Hodgman), behalten wird n · p ≤ d; ganz dahinter:
    None. Wie `discard` im Shader der Vorschau (Querschnitt, Block 146)."""
    import numpy as np
    n = np.asarray(n, dtype=float)
    ergebnis = []
    for ecke in vielecke:
        s = ecke @ n - d
        if np.all(s <= 0):
            ergebnis.append(ecke)
            continue
        if np.all(s > 0):
            ergebnis.append(None)
            continue
        neu = []
        for j in range(len(ecke)):
            a, b = ecke[j], ecke[(j + 1) % len(ecke)]
            sa, sb = s[j], s[(j + 1) % len(ecke)]
            if sa <= 0:
                neu.append(a)
            if (sa <= 0) != (sb <= 0):
                neu.append(a + (b - a) * (sa / (sa - sb)))
        ergebnis.append(np.array(neu) if len(neu) >= 3 else None)
    return ergebnis


# Ein Lauf (eine Sprache, ein Farbmodus) im eigenen Prozess

def _abschirmen(tmp: Path) -> None:
    """Wie conftest für Tests: Dokumente und %LOCALAPPDATA% im Temp-Ordner, kein Ordnerbeobachter, kein B-Rep im
    Hintergrund, kein Slicer oder Explorer, Rückfragen beim Verlassen „verwerfen“."""
    from . import ablage_beobachter, anzeigetexte, brep_dienst, drucken, drucker, gui, gui_einsatz, programm
    from .gui_bibliothek import BibliothekAnsicht
    from .gui_einsatz import EinsatzAnsicht

    for name in ("Dokumente", "LocalAppData"):
        (tmp / name).mkdir(parents=True, exist_ok=True)
    gui.dokumente_ordner = lambda: tmp / "Dokumente"
    programm.lokaler_ordner = lambda: tmp / "LocalAppData"
    EinsatzAnsicht._schliessen_dialog = lambda self, _titel, _text: "verwerfen"
    BibliothekAnsicht._frage_dialog = lambda self, _titel, _text: "verwerfen"
    gui_einsatz.stand_dialog = lambda *_a, **_k: None
    ablage_beobachter.AKTIV = False
    brep_dienst.AKTIV = False
    drucken.starten = drucken.ordner_starten = lambda *_a, **_k: None
    drucker.slicer_suchen = lambda *_a, **_k: None
    os.startfile = lambda *_a, **_k: None
    anzeigetexte.windows_region = lambda: None


class _Dialoge:
    """Ersetzt `QDialog.exec` und die Meldungsfenster: nichts wartet auf eine Eingabe. `erwarten(name, ok)` lässt
    den nächsten Dialog aufnehmen und mit OK (sonst Abbrechen) schließen; `vorher(dialog)` darf ihn vorher füllen."""

    def __init__(self, aufnehmen) -> None:
        from PySide6.QtWidgets import QDialog, QMessageBox
        self._aufnehmen = aufnehmen
        self.name: str | None = None
        self.ok = False
        self.vorher = None
        self.gesehen: list[str] = []
        dialoge = self

        def exec_ersatz(dialog, *_a, **_k):
            from PySide6.QtWidgets import QApplication
            dialoge.gesehen.append(type(dialog).__name__)
            if dialoge.name is None:
                return QDialog.Rejected
            name, ok, vorher = dialoge.name, dialoge.ok, dialoge.vorher
            dialoge.name, dialoge.vorher = None, None
            dialog.show()
            if vorher is not None:
                vorher(dialog)
            for _ in range(5):
                QApplication.processEvents()
            aufnehmen(name, (dialog,))
            dialog.hide()
            if ok:
                dialog.accept()
                return QDialog.Accepted
            dialog.reject()
            return QDialog.Rejected
        QDialog.exec = exec_ersatz
        QDialog.exec_ = exec_ersatz

        def meldung(standard):
            def ersatz(*_a, **_k):
                return standard
            return staticmethod(ersatz)
        QMessageBox.warning = meldung(QMessageBox.Ok)
        QMessageBox.critical = meldung(QMessageBox.Ok)
        QMessageBox.information = meldung(QMessageBox.Ok)
        QMessageBox.question = meldung(QMessageBox.No)

        # Ohne Ersatz würden diese warten: Fehler statt Hänger. Kommt der Aufruf aus einem Qt-Signal, schluckt
        # PySide die Ausnahme; `unerwartet` merkt ihn deshalb auch, `lauf` prüft das nach jeder Szene.
        from PySide6.QtWidgets import QFileDialog, QInputDialog, QMenu
        self.unerwartet: list[str] = []

        def gesperrt(name):
            def ersatz(*_a, **_k):
                dialoge.unerwartet.append(name)
                raise RuntimeError(f"unerwartet: {name}")
            return ersatz
        for klasse, namen in ((QFileDialog, ("getOpenFileName", "getOpenFileNames", "getSaveFileName",
                                             "getExistingDirectory", "getOpenFileUrl", "getSaveFileUrl",
                                             "getExistingDirectoryUrl")),
                              (QInputDialog, ("getText", "getInt", "getDouble", "getItem", "getMultiLineText"))):
            for n in namen:
                setattr(klasse, n, staticmethod(gesperrt(f"{klasse.__name__}.{n}")))
        QMenu.exec = gesperrt("QMenu.exec")
        QMenu.exec_ = gesperrt("QMenu.exec")

    def erwarten(self, name: str, ok: bool = False, vorher=None) -> None:
        self.name, self.ok, self.vorher = name, ok, vorher


def pfade_ersetzen(wurzel, tmp: Path) -> None:
    """Temp-Pfade in Beschriftungen, Feldern und Knöpfen unter `wurzel` durch die Beispielpfade ersetzen: die Bilder
    zeigen weder den Benutzernamen noch zufällige Ordnernamen."""
    from PySide6.QtWidgets import QAbstractButton, QLabel, QLineEdit
    ersatz = []
    for echt, beispiel in ((tmp / "Dokumente", BEISPIEL_DOKUMENTE), (tmp, BEISPIEL_TEMP)):
        formen = {str(echt), echt.as_posix(), str(echt.resolve()), echt.resolve().as_posix()}
        ersatz += [(form, beispiel) for form in sorted(formen, key=len, reverse=True)]
    arten = (QLabel, QLineEdit, QAbstractButton)
    for w in [wurzel] + [c for art in arten for c in wurzel.findChildren(art)]:
        if not isinstance(w, arten):
            continue
        text = neu = w.text()
        for echt, beispiel in ersatz:
            neu = neu.replace(echt, beispiel)
        if neu != text:
            w.blockSignals(True)
            w.setText(neu)
            w.blockSignals(False)
        if isinstance(w, QLineEdit):
            w.setCursorPosition(0)                  # Anfang des Pfads zeigen, nicht das Ende
        tipp = w.toolTip()
        if tipp:
            for echt, beispiel in ersatz:
                tipp = tipp.replace(echt, beispiel)
            w.setToolTip(tipp)


def sichtbare_texte(wurzel) -> list[str]:
    """Texte, die ein Bild von `wurzel` zeigen kann: Fenstertitel, Beschriftungen, Felder, Knöpfe, Textfelder und
    die Einträge sichtbarer Listen, Bäume, Tabellen und Auswahlfelder (auch zugeklappte)."""
    from PySide6.QtCore import QModelIndex, Qt
    from PySide6.QtWidgets import QAbstractButton, QAbstractItemView, QComboBox, QLabel, QLineEdit, \
        QPlainTextEdit, QTextEdit, QWidget
    texte: list[str] = []

    def modell(m, eltern=QModelIndex()) -> None:
        try:
            spalten = max(1, m.columnCount(eltern))
        except TypeError:                           # Listenmodelle (QListWidget) verbergen columnCount
            spalten = 1
        for zeile in range(m.rowCount(eltern)):
            for spalte in range(spalten):
                i = m.index(zeile, spalte, eltern)
                wert = m.data(i, Qt.DisplayRole)
                if wert is not None:
                    texte.append(str(wert))
                if spalte == 0 and m.rowCount(i) > 0:      # Baum: Unterzeilen
                    modell(m, i)

    for w in [wurzel] + wurzel.findChildren(QWidget):
        if w is not wurzel and not w.isVisibleTo(wurzel):
            continue
        texte.append(w.windowTitle())
        if isinstance(w, (QLabel, QLineEdit, QAbstractButton)):
            texte.append(w.text())
        elif isinstance(w, QPlainTextEdit):
            texte.append(w.toPlainText())
        elif isinstance(w, QTextEdit):
            texte.append(w.toPlainText())
        if isinstance(w, QComboBox):
            texte += [w.itemText(i) for i in range(w.count())]
        elif isinstance(w, QAbstractItemView) and w.model() is not None:
            modell(w.model())
    return texte


def pfade_pruefen(wurzel, tmp: Path) -> None:
    """Scheitert, wenn ein sichtbarer Text unter `wurzel` den Temp-Ordner oder das Benutzerverzeichnis enthält."""
    verboten = set()
    for pfad in (tmp, Path.home()):
        for form in (str(pfad), pfad.as_posix(), str(pfad.resolve()), pfad.resolve().as_posix()):
            verboten.add(form.lower())
    for text in sichtbare_texte(wurzel):
        klein = text.lower()
        for form in verboten:
            if form in klein:
                raise RuntimeError(f"Bild zeigt einen echten Pfad: {text[:200]!r}")


def lauf(code: str, modus: str, ziel: Path, foto: Path, szenen: list[str] | None = None) -> dict:
    """Alle Szenen (oder bis zur letzten aus `szenen`) aufnehmen. Ergebnis: {name: "ok" | "übersprungen: …" |
    "fehler: …"} und die Laufzeit."""
    import traceback

    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication

    _offscreen()
    from . import speicherbereinigung, sprache
    speicherbereinigung.automatik_aus()
    app = QApplication.instance() or QApplication([])
    if app.platformName() != "offscreen":
        raise RuntimeError(f"Qt-Plattform {app.platformName()} statt offscreen")
    start = time.monotonic()
    ausgabe = ziel / code / modus
    ausgabe.mkdir(parents=True, exist_ok=True)
    gewuenscht = set(szenen) if szenen else set(SZENEN)
    letzte = max(SZENEN.index(s) for s in gewuenscht)
    ergebnis: dict[str, str] = {}

    def speichern(name: str, pixmap) -> None:
        if name in gewuenscht:
            if isinstance(pixmap, tuple):          # (widget,): Pfade ersetzen, dann aufnehmen
                widget = pixmap[0]
                pfade_ersetzen(widget, tmp)
                for _ in range(3):
                    app.processEvents()
                pfade_pruefen(widget, tmp)
                pixmap = widget.grab()
            if not pixmap.save(str(ausgabe / f"{name}.png"), "PNG"):
                raise OSError(f"{name}.png nicht geschrieben")
            ergebnis[name] = "ok"

    dialoge = _Dialoge(speichern)
    tmp = Path(tempfile.mkdtemp(prefix="hilfe_bilder_"))
    f = None
    try:
        _abschirmen(tmp)
        from .gui import BEREICH_BIBLIOTHEK, BEREICH_EINSATZ, BEREICH_ERFASSUNG, REITER_EINSAETZE, \
            REITER_SCHUBLADEN, REITER_WERKZEUGE, Hauptfenster
        haupt = tmp / "Dokumente" / "PasstScho"
        haupt.mkdir(parents=True)
        einst = tmp / "einstellungen.json"
        # Expertenmodus an (Block 144): die Hilfe zeigt alle Werkzeuge, auch Spiegeln und Symmetrie
        einst.write_text(json.dumps({"farbmodus": modus, "expertenmodus": True}), encoding="utf-8")
        f = Hauptfenster(einstellungsdatei=einst)
        if sprache.aktiv() != code:
            raise RuntimeError(f"Sprache {sprache.aktiv()} statt {code}")
        f.hauptordner_setzen(haupt)
        f.resize(*FENSTER)
        f.show()

        def ruhe(n: int = 8) -> None:
            for _ in range(n):
                app.processEvents()

        def fenster(name: str) -> None:
            ruhe()
            speichern(name, (f,))

        def einpassen() -> None:
            ruhe()
            f.einsatz_ansicht.draufsicht.einpassen()

        foto_kopie = tmp / "Fotos" / foto.name
        foto_kopie.parent.mkdir()
        shutil.copy(foto, foto_kopie)
        zustand: dict = {}

        def einsatz_kennung() -> str:
            if "einsatz" not in zustand:
                raise RuntimeError("kein gespeicherter Einsatz (Übernahme fehlgeschlagen?)")
            kennung = json.loads(Path(zustand["einsatz"]).read_text(encoding="utf-8")).get("kennung")
            if not kennung:
                raise RuntimeError("Einsatz ohne Kennung")
            return kennung

        def s_erfassung_start():
            f.bereich_setzen(BEREICH_ERFASSUNG)
            fenster("erfassung_start")

        def s_einsatz_leer():
            f.bereich_setzen(BEREICH_EINSATZ)
            f.einsatz_ansicht.neu(fragen=False)
            f.einsatz_ansicht.vorschau_3d_setzen(False)
            einpassen()
            fenster("einsatz_leer")

        def s_optionen():
            from .gui_optionen import OptionenDialog
            d = OptionenDialog(f.optionen, f)
            try:
                d.show()
                ruhe()
                speichern("optionen", (d,))
            finally:
                d.close()
                d.deleteLater()

        def s_erfassung_bezug():
            f.bereich_setzen(BEREICH_ERFASSUNG)
            # Bezug im Beispielfoto: Kalibrierquadrat 50 mm ohne Entzerrung (das Blatt ist links angeschnitten)
            from .entzerrung import Referenz
            f.auswahl_referenz.setCurrentIndex(f.auswahl_referenz.findData(Referenz.QUADRAT))
            f.feld_quadrat.setValue(50.0)
            if not f.bild_laden(foto_kopie):
                raise RuntimeError("Foto ließ sich nicht laden")
            f._fein_sicherstellen()
            f.aufnahmehinweis_schliessen()              # der Tipp läge über dem Foto
            f._schritt_oeffnen(0)
            fenster("erfassung_bezug")

        def s_erfassung_erkannt():
            f._schritt_oeffnen(1)
            fenster("erfassung_erkannt")

        def s_erfassung_kontur():
            if f.ergebnis is None or len(f.ergebnis.werkzeuge) != 1:
                anzahl = 0 if f.ergebnis is None else len(f.ergebnis.werkzeuge)
                raise RuntimeError(f"{anzahl} Werkzeuge erkannt statt 1")
            f.werkzeug_auswaehlen(0)
            f._schritt_oeffnen(2)
            fenster("erfassung_kontur")

        def s_uebernahme_dialog():
            def fuellen(d):
                d.feld_name.setText("Abisolierzange")
                d.feld_hoehe.setValue(18.0)
            dialoge.erwarten("uebernahme_dialog", ok=True, vorher=fuellen)
            if not f.einsatz_aus_erfassung():
                raise RuntimeError("Übernahme in Bibliothek und Einsatz scheiterte")
            if "uebernahme_dialog" in gewuenscht and "uebernahme_dialog" not in ergebnis:
                raise RuntimeError(f"Übernahmedialog kam nicht (Dialoge: {dialoge.gesehen})")
            a = f.einsatz_ansicht
            a.eigenschaft_setzen("name", "Abisolierzange")
            pfad = a.speichern(a.einsatzordner() / "Abisolierzange.json")
            if pfad is None:
                raise RuntimeError(f"Einsatz nicht gespeichert: {a.speicher_probleme}")
            zustand["einsatz"] = pfad

        def s_einsatz_zange():
            f.bereich_setzen(BEREICH_EINSATZ)
            f.einsatz_ansicht.vorschau_3d_setzen(False)
            einpassen()
            fenster("einsatz_zange")

        def s_export_dialog():
            dialoge.erwarten("export_dialog")
            f.einsatz_ansicht.exportieren(befunde_fragen=False)
            if "export_dialog" in gewuenscht and "export_dialog" not in ergebnis:
                raise RuntimeError(f"Export-Dialog kam nicht (Dialoge: {dialoge.gesehen})")

        def s_einsatz_3d():
            from PySide6.QtGui import QPainter

            from .gui_vorschau3d import NetzAnsicht
            a = f.einsatz_ansicht
            a.vorschau_3d_setzen(True)
            einpassen()
            ansichten = [n for n in a.findChildren(NetzAnsicht) if n.isVisible()]
            if not ansichten:
                raise Uebersprungen("3D-Vorschau nicht sichtbar")
            n = ansichten[0]
            ende = time.monotonic() + WARTEN_3D_S
            while (n.netz is None or n.zustand) and time.monotonic() < ende:
                app.processEvents()
                time.sleep(0.05)
            if n.netz is None:
                raise RuntimeError("3D-Vorschau hat nicht gerechnet")
            pfade_ersetzen(f, tmp)
            ruhe()
            pfade_pruefen(f, tmp)
            bild = f.grab()
            p = QPainter(bild)
            try:
                p.drawImage(n.mapTo(f, QPoint(0, 0)), netz_bild(n, n.width(), n.height()))
            finally:
                p.end()
            speichern("einsatz_3d", bild)
            a.vorschau_3d_setzen(False)

        def s_bibliothek_werkzeuge():
            f.bereich_setzen(BEREICH_BIBLIOTHEK)
            f.reiter_setzen(REITER_WERKZEUGE)
            bib = f.bibliothek_dienst.sicherstellen(f.ablage)
            kennungen = list(bib.eintraege) if bib is not None else []
            if not kennungen:
                raise RuntimeError("Bibliothek ohne Werkzeug (Übernahme fehlgeschlagen?)")
            if not f.bibliothek_ansicht.eintrag_waehlen(kennungen[0]):
                raise RuntimeError("Werkzeug ließ sich nicht wählen")
            fenster("bibliothek_werkzeuge")

        def s_bibliothek_einsaetze():
            f.bereich_setzen(BEREICH_BIBLIOTHEK)
            f.reiter_setzen(REITER_EINSAETZE)
            e = f.einsaetze_ansicht
            e.laden(f.ablage)
            if not e.einsatz_waehlen(einsatz_kennung()):
                raise RuntimeError("Einsatz ließ sich nicht wählen")
            fenster("bibliothek_einsaetze")

        def s_schublade_planer():
            f.bereich_setzen(BEREICH_BIBLIOTHEK)
            f.reiter_setzen(REITER_SCHUBLADEN)
            r = f.schubladen_ansicht
            kennung = r.neue_schublade("Werkbank", 1)
            r.innenmass_setzen(kennung, 510.0, 335.0, 100.0)
            zustand["schublade"] = kennung
            if not f.schublade_planen(kennung):
                raise RuntimeError("Planer ließ sich nicht öffnen")
            s = f.schublade_ansicht
            s.frage = lambda _titel, _text: "speichern"
            if s.ablegen_bei(einsatz_kennung(), 0.0, 0.0) is None:    # wählt den Einsatz
                raise RuntimeError("Einsatz ließ sich nicht in die Schublade legen")
            if not s.speichern():
                raise RuntimeError("Schublade nicht gespeichert")
            fenster("schublade_planer")

        def s_grundplatte():
            s = f.schublade_ansicht
            if s.plan is None:
                raise RuntimeError("kein Plan im Planer")
            s.waehlen(None)
            ruhe()
            s.gruppe_grundplatte._klappen(True, melden=False)
            ziel_w = s.gruppe_grundplatte
            ruhe()
            if not ziel_w.isVisible():
                raise RuntimeError("Gruppe Grundplatte nicht sichtbar")
            bereich = ziel_w.parentWidget()
            while bereich is not None and not hasattr(bereich, "ensureWidgetVisible"):
                bereich = bereich.parentWidget()
            if bereich is not None:
                bereich.ensureWidgetVisible(ziel_w)
            fenster("grundplatte")

        def s_bibliothek_schubladen():
            f.bereich_setzen(BEREICH_BIBLIOTHEK)
            f.reiter_setzen(REITER_SCHUBLADEN)
            r = f.schubladen_ansicht
            r.laden(f.ablage)
            if "schublade" not in zustand or not r.waehlen(("schublade", zustand["schublade"])):
                raise RuntimeError("Schublade ließ sich nicht wählen")
            fenster("bibliothek_schubladen")

        def s_hilfe_fenster():
            # Bilder der Hilfe aus dem Ziel dieses Laufs (die Szenen davor sind schon geschrieben), nicht nur aus
            # build/hilfe_bilder; fehlt eines, steht im Fenster der Platzhalter
            from . import hilfe_inhalt
            hilfe_inhalt.BUILD_BILDER = ziel
            fenster_hilfe = f.hilfe_oeffnen("01_erste_schritte.md")
            ruhe()
            if fenster_hilfe.text.kapitel() != "01_erste_schritte.md":
                raise RuntimeError("Hilfefenster zeigt nicht „Erste Schritte“")
            speichern("hilfe_fenster", (fenster_hilfe,))
            fenster_hilfe.close()

        def s_massstab_eigener():
            # Eigener Maßstab (F60) am Seitenschneider: Bezugsstrecke diagonal über das Kalibrierquadrat (70,71 mm),
            # ein Endpunkt gegriffen, damit die Lupe mit Fadenkreuz zu sehen ist
            from .entzerrung import Referenz, bild_laden, skalieren_ueber_quadrat
            knipex = tmp / "Fotos" / FOTO_MASSSTAB.name
            shutil.copy(FOTO_MASSSTAB, knipex)
            ecken = skalieren_ueber_quadrat(bild_laden(knipex)).ecken_original
            diagonale = [(float(ecken[i][0]), float(ecken[i][1])) for i in (0, 2)]
            f.bereich_setzen(BEREICH_ERFASSUNG)
            f.auswahl_referenz.setCurrentIndex(f.auswahl_referenz.findData(Referenz.EIGEN))
            if not f.bild_laden(knipex):
                raise RuntimeError("Foto für den eigenen Maßstab ließ sich nicht laden")
            f.aufnahmehinweis_schliessen()
            e = f.vorbereitet.entzerrt
            if not f.bezugsstrecke_gezogen(e.ins_bild(diagonale[0]), e.ins_bild(diagonale[1])):
                raise RuntimeError("Bezugsstrecke nicht übernommen")
            f.feld_strecke_mm.setValue(70.71)
            if f.vorbereitet.massstab_fehlt or f.ergebnis is None:
                raise RuntimeError("eigener Maßstab nicht gesetzt")
            f._fein_sicherstellen()
            f._schritt_oeffnen(0)
            ruhe()
            v = f.vorschau
            v.einpassen()
            ruhe()
            # Näher heranzoomen, Anker am Anfangspunkt (oben links): Das Quadrat wächst nach unten rechts und bleibt
            # unter der Hinweisleiste. Beim eingepassten Bild (28 %) liegen Schild „Bezug 70,71“ in der Streckenmitte
            # und Lupe am Endpunkt nur ~100 px auseinander und berühren sich.
            anfang, ende = f.bezug_endpunkt(0), f.bezug_endpunkt(1)
            # Anker 100 px rechts vom Anfangspunkt (gleiche Höhe): Das Quadrat rückt nach links, die Lupe am Endpunkt
            # springt am rechten Rand nicht auf die andere Seite. Englisch ist das Schild länger und braucht Zoom 2.
            from PySide6.QtCore import QPointF
            punkt = v.mapFromScene(*anfang)
            v.zoomen(2.0, QPointF(punkt.x() + 100, punkt.y()))
            ruhe()
            f.bezug_ziehen(1, ende[0], ende[1], v.mapFromScene(*ende))     # Endpunkt bleibt, die Lupe erscheint
            ruhe()
            try:
                fenster("massstab_eigener")
            finally:
                f.bezug_abbrechen()

        lokal = locals()
        ablauf = {name: lokal[f"s_{name}"] for name in SZENEN}
        for i, name in enumerate(SZENEN):
            if i > letzte:
                break
            vorher = len(dialoge.unerwartet)
            try:
                ablauf[name]()
                if len(dialoge.unerwartet) > vorher:
                    raise RuntimeError(f"unerwartet: {', '.join(dialoge.unerwartet[vorher:])}")
                if name in gewuenscht and name not in ergebnis:
                    ergebnis[name] = "fehler: kein Bild"
            except Uebersprungen as grund:
                ergebnis[name] = f"übersprungen: {grund}"
            except Exception as fehler:                       # noqa: BLE001 – weiter mit der nächsten Szene
                ergebnis[name] = f"fehler: {fehler}"
                traceback.print_exc()
    finally:
        if f is not None:
            f.close()
            f.deleteLater()
            app.processEvents()
        try:
            from . import gui_vorschau3d
            gui_vorschau3d.rechenprozess_beenden()
        except Exception:                                     # noqa: BLE001
            pass
        shutil.rmtree(tmp, ignore_errors=True)
    # gewählte Szenen und jeder Fehler einer Vorstufe
    return {"szenen": {k: v for k, v in ergebnis.items() if k in gewuenscht or v.startswith("fehler")},
            "sekunden": time.monotonic() - start}


# Aufruf

def _liste(text: str | None, alle) -> list[str]:
    if not text:
        return list(alle)
    werte = [t.strip() for t in text.split(",") if t.strip()]
    falsch = [w for w in werte if w not in alle]
    if falsch:
        raise SystemExit(f"Unbekannt: {', '.join(falsch)} (möglich: {', '.join(alle)})")
    return werte


def _nachkommen(pid: int) -> list[int]:
    """Prozesse, die `pid` gestartet hat, samt deren Nachkommen; auch wenn `pid` schon beendet ist (Rechenprozesse
    der 3D-Vorschau und des B-Rep überleben einen harten Abbruch)."""
    try:
        import psutil
    except ImportError:
        return []
    eltern: dict[int, list[int]] = {}
    for p in psutil.process_iter(["pid", "ppid"]):
        eltern.setdefault(p.info["ppid"], []).append(p.info["pid"])
    gefunden, offen = [], [pid]
    while offen:
        for kind in eltern.get(offen.pop(), []):
            if kind not in gefunden and kind != pid:
                gefunden.append(kind)
                offen.append(kind)
    return gefunden


def _baum_beenden(prozess: subprocess.Popen) -> None:
    """Lauf samt Nachkommen beenden, auch wenn der Lauf selbst schon zu Ende ist."""
    for kind in _nachkommen(prozess.pid):
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(kind)], capture_output=True, timeout=30)
        else:
            try:
                os.kill(kind, 9)
            except OSError:
                pass
    if prozess.poll() is None:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(prozess.pid)], capture_output=True, timeout=30)
        else:
            prozess.kill()
    prozess.wait(timeout=30)


def main(argv: list[str] | None = None) -> int:
    _offscreen()
    from . import sprache
    ap = argparse.ArgumentParser(prog="python -m werkzeugkontur.hilfe_bilder",
                                 description="Bildschirmfotos für die Hilfe je Sprache und Farbmodus")
    ap.add_argument("--sprache", help="Sprachen, mit Komma (Standard: alle)")
    ap.add_argument("--modus", help="dunkel, hell (Standard: beide)")
    ap.add_argument("--ziel", default=str(ZIEL), help="Ausgabeordner (Standard: build/hilfe_bilder)")
    ap.add_argument("--szenen", help="nur diese Bilder, mit Komma (Standard: alle)")
    ap.add_argument("--foto", default=str(FOTO), help="Beispielfoto (Standard: Beispielbild/Abisolierzange.JPG)")
    ap.add_argument("--parallel", type=int, default=2, help="gleichzeitige Läufe (Standard: 2)")
    ap.add_argument("--zeit", type=float, default=ZEIT_S,
                    help=f"Abbruch eines Laufs nach Sekunden (Standard: {ZEIT_S:.0f})")
    ap.add_argument("--intern", nargs=3, metavar=("SPRACHE", "MODUS", "ERGEBNIS"), help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    ziel = Path(args.ziel).absolute()
    szenen = _liste(args.szenen, SZENEN) if args.szenen else None

    if args.intern:
        import faulthandler
        code, modus, aus = args.intern
        faulthandler.dump_traceback_later(args.zeit, exit=True)
        ergebnis = lauf(code, modus, ziel, Path(args.foto), szenen)
        Path(aus).write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0

    sprachen = _liste(args.sprache, sprache.SPRACHEN)
    modi = _liste(args.modus, MODI)
    if not Path(args.foto).is_file():
        print(f"Beispielfoto fehlt: {args.foto}")
        return 1
    auftraege = [(c, m) for c in sprachen for m in modi]
    arbeit = Path(tempfile.mkdtemp(prefix="hilfe_bilder_lauf_"))
    src = str(Path(__file__).resolve().parents[1])
    umgebung = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "utf-8",
                "PYTHONPATH": os.pathsep.join([src] + [p for p in [os.environ.get("PYTHONPATH")] if p])}
    laufend: list = []
    fehler = False
    gesamt = time.monotonic()

    def abschliessen(eintrag) -> None:
        nonlocal fehler
        (c, m), prozess, aus, log, beginn = eintrag
        try:
            prozess.wait(timeout=max(1.0, args.zeit + NACHFRIST_S - (time.monotonic() - beginn)))
        except subprocess.TimeoutExpired:
            pass
        _baum_beenden(prozess)
        log.close()
        protokoll = Path(log.name).read_text(encoding="utf-8", errors="replace")[-4000:]
        if prozess.returncode == 0 and aus.exists():
            e = json.loads(aus.read_text(encoding="utf-8"))
            zeilen = [f"  {n}: {s}" for n, s in e["szenen"].items() if s != "ok"]
            ok = sum(1 for s in e["szenen"].values() if s == "ok")
            print(f"{c}/{m}: {ok} Bilder in {e['sekunden']:.0f} s")
            for z in zeilen:
                print(z)
            if any(s.startswith("fehler") for s in e["szenen"].values()):
                fehler = True
                print(f"--- Ende des Protokolls {c}/{m} ---\n{protokoll}")
        else:
            print(f"{c}/{m}: Abbruch (Exit {prozess.returncode})\n{protokoll}")
            fehler = True

    try:
        for c, m in auftraege:
            while len(laufend) >= max(1, args.parallel):
                fertig = next((e for e in laufend if e[1].poll() is not None), None)
                if fertig is None:
                    time.sleep(0.2)
                    if all(time.monotonic() - e[4] < args.zeit + NACHFRIST_S for e in laufend):
                        continue
                    fertig = laufend[0]
                laufend.remove(fertig)
                abschliessen(fertig)
            aus = arbeit / f"{c}_{m}.json"
            log = open(arbeit / f"{c}_{m}.log", "wb")
            temp = arbeit / f"{c}_{m}_temp"         # TEMP des Laufs: räumt mit `arbeit` auf, auch nach Abbruch
            temp.mkdir()
            befehl = [sys.executable, "-m", "werkzeugkontur.hilfe_bilder", "--intern", c, m, str(aus),
                      "--ziel", str(ziel), "--foto", str(Path(args.foto).absolute()), "--zeit", str(args.zeit)]
            if szenen:
                befehl += ["--szenen", ",".join(szenen)]
            prozess = subprocess.Popen(befehl, env={**umgebung, sprache.UMGEBUNG: c, "TEMP": str(temp),
                                                    "TMP": str(temp), "TMPDIR": str(temp)}, stdout=log,
                                       stderr=subprocess.STDOUT, cwd=str(arbeit))
            laufend.append(((c, m), prozess, aus, log, time.monotonic()))
        for e in laufend:
            abschliessen(e)
    finally:
        for _cm, prozess, _aus, log, _b in laufend:
            _baum_beenden(prozess)
            log.close()
        shutil.rmtree(arbeit, ignore_errors=True)
    print(f"Fertig in {time.monotonic() - gesamt:.0f} s: {ziel}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
