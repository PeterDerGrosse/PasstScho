# SPDX-License-Identifier: GPL-3.0-or-later
"""Bereich Bibliotheken (S74): Reiter Werkzeuge, Einsätze und Schubladen (S75, `gui_schubladen.py`).

`BibliothekenAnsicht` ist die Seite im Hauptfenster. Oben schalten Segmentknöpfe zwischen den Reitern, darunter
liegt je Reiter eine eigene Ansicht mit eigenem Verlauf; Strg+Z wirkt auf den sichtbaren Reiter. Neue Reiter
meldet `reiter_hinzufuegen` an.

`EinsaetzeAnsicht` ist der Reiter Einsätze: links die Einsätze aus dem Ordner `Einsätze/` mit Vorschaubild,
Bin-Größe und Zahl der Werkzeuge (filterbar über die Suche, S49, und nach Tag, Block 104), rechts die Details. Name und Bemerkung gehen direkt in die JSON, und zwar nur
diese Felder im Rohinhalt, damit unbekannte Felder bleiben. Der Dateiname ändert sich beim Umbenennen nicht (wie
beim Speichern im Designer, Block 50). Löschen, Duplizieren und Importieren merken sich die Dateien als Bytes im
Verlauf; Rückgängig legt sie genau so wieder hin. Tags (Block 104) gehen ebenso direkt in die JSON; ohne Tags fällt
der Schlüssel weg.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QItemSelectionModel, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QFocusEvent, QFont, QFontMetrics, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import ablage as ab
from . import einsatzmodell as em
from . import gui_exportdialog
from . import suche
from .bausteine import Inspektor, KurzLabel
from .bibliothek import tags_bereinigen
from . import filter as fl
from .gui_filter import FilterKnopf
from .gui_tags import TagEditor, tag_vorschlaege
from .gui_vorschaukarte import EinsatzBilder, VorschauKarte, einsatz_vorschau
from .bezuege import werkzeuge_im_einsatz
from . import gui_kontextmenue as km
from .gui_reiterleiste import Reiterleiste, aktion
from .sprache import tx, zahl
from .stil import HOEHE_AKTIONSLEISTE, farbe, symbol
from .verlauf import Schritt, Verlauf

ROLLE_KENNUNG = Qt.UserRole + 30
ROLLE_WERKZEUG = Qt.UserRole + 31
ROLLE_SCHUBLADE = Qt.UserRole + 32

LISTENBILD_PX = 88                  # Vorschaubild in der Liste
DETAILBILD_HOEHE = 180
# Deutsch für `tests/test_suche_gui.py`; die Seite nimmt `kein_treffer()` in der Sprache (Block 123)
KEIN_TREFFER = "Kein Einsatz passt zur Suche."
MERK_KOPIE = "einsaetze.kopie"      # Schlüssel im Merker des Export-Dialogs


def kein_treffer() -> str:
    return tx("einsaetze.liste.kein_treffer")


def formate_kopie() -> tuple:
    """„Kopie exportieren …“ über den Export-Dialog (Block 115): ein Format, die Einsatz-Datei samt
    Vorschaubild."""
    return (gui_exportdialog.Format("json", tx("einsaetze.kopie.format"), ".json", True,
                                    tx("einsaetze.kopie.format_hinweis")),)


def ist_flach(einsatz: em.Einsatz, daten: dict | None = None) -> bool:
    """Bauart flach (Block 146)? Aus dem Rohinhalt der JSON, sonst aus dem Modell. Das Feld `bauart` bringt Spur A;
    ohne es ist jeder Einsatz Gridfinity. Ein Bin mit Fächern ist immer Gridfinity (wie `Einsatz.flach`)."""
    if daten is not None:
        return fl.bauart(daten) == fl.BAUART_FLACH
    flach = getattr(einsatz, "flach", None)
    if isinstance(flach, bool):
        return flach
    return getattr(einsatz, "bauart", fl.BAUART_GRIDFINITY) == fl.BAUART_FLACH and einsatz.faecher is None


def bauart_kennzeichen(flach: bool) -> str:
    """Kurzes Abzeichen der Bauart in Listen: „Flach“ oder „GF“."""
    return tx("einsaetze.bauart.flach") if flach else tx("einsaetze.bauart.gridfinity")


def _mm(wert) -> float | None:
    try:
        w = float(wert)
    except (TypeError, ValueError):
        return None
    return w if w == w and w > 0 else None


def flach_masse_mm(einsatz: em.Einsatz, eintraege, daten: dict | None = None) -> tuple:
    """Breite, Tiefe und Höhe eines flachen Einsatzes in mm (Höhe None, wenn sie sich nicht bestimmen lässt). Mit
    dem Modell aus Spur A (`Einsatz.flach`) aus `aussen_mm` und `oberkante_mm`, sonst aus dem Rohinhalt
    (`flach_mass_mm`, `flach_hoehe_mm`)."""
    daten = daten if isinstance(daten, dict) else {}
    if getattr(einsatz, "flach", False) is True:
        b, t = einsatz.aussen_mm
        oberkante = getattr(em, "oberkante_mm", None)
        try:
            h = oberkante(einsatz, em.taschen(einsatz, eintraege)[0]) if oberkante is not None else None
        except (ValueError, KeyError, TypeError, AttributeError):
            h = None
        return float(b), float(t), _mm(h)
    roh = daten.get("flach_mass_mm")
    try:
        b, t = (float(v) for v in roh)
    except (TypeError, ValueError):
        b, t = einsatz.aussen_mm
    return b, t, _mm(daten.get("flach_hoehe_mm"))


def masse_text(einsatz: em.Einsatz, eintraege, daten: dict | None = None) -> str:
    """Bin-Größe in Einheiten „B × T × H“. Steht die Höhe auf automatisch, die aus den Taschen. Flache Einsätze
    (Block 146) in mm: „186 × 92 × 15,6 mm“."""
    if ist_flach(einsatz, daten):
        b, t, h = flach_masse_mm(einsatz, eintraege, daten)
        teile = [zahl(b, 1, kuerzen=True), zahl(t, 1, kuerzen=True), "–" if h is None else zahl(h, 1, kuerzen=True)]
        return tx("einsaetze.bauart.masse_mm", masse=" × ".join(teile))
    hoehe = einsatz.hoehe
    if hoehe is None:
        hoehe = em.hoehe_fuer_taschen(einsatz, em.taschen(einsatz, eintraege)[0])
    return f"{einsatz.breite} × {einsatz.tiefe} × {hoehe}"


def ueberstand_abzeichen(einsatz: em.Einsatz) -> str:
    """„Überstand: rechts 17,5 mm“ für die Details; leer ohne Überstand."""
    text = em.ueberstand_text(einsatz.ueberstand)
    return tx("einsaetze.ueberstand.mit_mass", mass=text) if text else ""


def anzahl_text(n: int) -> str:
    return tx("einsaetze.liste.werkzeuge", n=n)


def json_zahl(ordner: Path, ausser: tuple[str, ...] = ()) -> int:
    """Zahl der JSON-Dateien im Ordner, ohne sie zu lesen (Zähler am Unterreiter, Review K5). `ab.einlesen` liest
    jede Datei und schreibt bei doppelter Kennung zurück; das soll beim bloßen Zählen nicht passieren. Ein
    fehlender Ordner zählt 0."""
    auslassen = {n.casefold() for n in ausser}
    try:
        return sum(1 for p in Path(ordner).glob("*.json") if p.is_file() and p.name.casefold() not in auslassen)
    except OSError:
        return 0


def freier_name(name: str, belegt: set[str]) -> str:
    """„Name (2)“, „Name (3)“ … der erste, den es noch nicht gibt (Groß und klein gelten als gleich)."""
    belegt = {b.casefold() for b in belegt}
    n = 2
    while f"{name} ({n})".casefold() in belegt:
        n += 1
    return f"{name} ({n})"


@dataclass(frozen=True)
class Dateistand:
    """Eine Einsatz-Datei samt Vorschaubild als Bytes, um sie nach dem Löschen genau so wieder anzulegen."""
    pfad: Path
    json: bytes
    bild: bytes | None


class Bemerkungsfeld(QPlainTextEdit):
    """Mehrzeiliges Feld, das wie ein QLineEdit beim Verlassen `fertig` meldet."""

    fertig = Signal()

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802
        super().focusOutEvent(event)
        self.fertig.emit()


class EinsaetzeAnsicht(QWidget):
    """Reiter Einsätze. `laden(ablage)` liest den Ordner; die Bibliothekseinträge (für Höhe, Vorschau und Namen der
    Werkzeuge) liefert `eintraege_quelle`, die der Bereich setzt."""

    oeffnen_angefordert = Signal(str)       # Pfad: das Hauptfenster öffnet ihn im Bereich Einsatz
    werkzeug_zeigen = Signal(str)           # Kennung: zum Reiter Werkzeuge springen und es wählen
    schublade_zeigen = Signal(str)          # Kennung: Klick unter „Liegt in“ springt zur Schublade (S49)
    datei_geaendert = Signal(str, dict)     # Pfad und geschriebene Felder (Name, Bemerkung, Tags)
    datei_entfernt = Signal(str)            # Pfad einer gelöschten Datei
    verlauf_geaendert = Signal()
    meldung = Signal(str)
    anzahl_geaendert = Signal(int)          # Zahl aller Einsätze, für den Zähler am Unterreiter (Block 115)

    @staticmethod
    def anzahl_vorab(ablage: ab.Ablage) -> int:
        """Zahl der Einsätze, bevor der Reiter geladen ist (Zähler am Unterreiter): nur die Dateien zählen, nichts
        lesen und nichts zurückschreiben. Ein Verzeichnis zu listen kostet so wenig wie ein gemerkter Wert und
        veraltet nicht."""
        return json_zahl(ablage.einsaetze)

    def anzahl(self) -> int:
        """Zahl aller Einsätze im geladenen Ordner."""
        return len(self.verz.dateien)

    def __init__(self, ablage: ab.Ablage | None = None) -> None:
        super().__init__()
        self.ablage = ablage
        self.verz = ab.Verzeichnis([], [])
        self.eintraege_quelle: Callable[[], dict] = dict
        # „Liegt in“ und Rückfrage beim Löschen: Fundorte eines Einsatzes als (Zeile, Kennung der Schublade), zum
        # Beispiel „Werkstatt › Schrank 2 › Schublade 3 (2×)“. Das Hauptfenster setzt sie auf die Schubladen
        # (Block 53). Die Details merken sich das Ergebnis bis zum nächsten `laden` (S49).
        self.fundorte: Callable[[str], list[tuple[str, str]]] = lambda _kennung: []
        self._fundorte_gemerkt: dict[str, list[tuple[str, str]]] = {}
        self.treffer: dict[str, str] = {}   # Kennung: Grund, nur bei aktiver Suche
        self._bezuege = self._neue_bezuege()   # für den Filter (S98), neu nach laden und Änderungen der Ordner
        self.verlauf = Verlauf()
        self.letzte_meldung = ""
        self._sperre = False
        self._schrittfehler: str | None = None
        # Vorschaubilder (S74), gemeinsam mit Planer und Reiter Schubladen gerechnet (gui_vorschaukarte, S97)
        self.bilder = EinsatzBilder(lambda: self.eintraege_quelle())
        # Dialoge, für Tests ersetzbar
        self.rueckfrage: Callable[[str, str], bool] = self._rueckfrage_dialog
        # gemerkte Wahl des Export-Dialogs (Block 115) unter MERK_KOPIE; das Hauptfenster setzt das gemeinsame dict
        self.export_merker: dict = {}
        # Rechtsklickmenü (S88): Texte -> gewählter Text oder None; None zeigt das echte Menü, Tests ersetzen es
        self.menue_abfrage: Callable[[list[str]], str | None] | None = None
        self.druck_dienst = None            # „Drucken …“ (S79), setzt das Hauptfenster

        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        spalte.addWidget(self._leiste())
        unten = QHBoxLayout()
        unten.setContentsMargins(0, 0, 0, 0)
        unten.setSpacing(0)
        unten.addWidget(self._flaeche(), 1)
        unten.addWidget(self._detailbereich())
        spalte.addLayout(unten, 1)
        self._liste_fuellen()

    # Aufbau

    def _aktionen(self) -> None:
        """Aktionen des Reiters (S81, S85): Öffnen, Drucken und Löschen in der Leiste; Duplizieren und „Kopie
        exportieren …“ im Rechtsklickmenü der Liste. Entf und Enter gelten in der Liste."""
        self.aktion_oeffnen = aktion(self, tx("einsaetze.aktion.oeffnen"), tx("einsaetze.aktion.oeffnen_tipp"),
                                     self.oeffnen, [QKeySequence(Qt.Key_Return), QKeySequence(Qt.Key_Enter)])
        self.aktion_haupt = self.aktion_oeffnen
        self.aktion_drucken = aktion(self, tx("einsaetze.aktion.drucken"), tx("einsaetze.aktion.drucken_tipp"),
                                     lambda: self.drucken())
        self.aktion_loeschen = aktion(self, tx("einsaetze.aktion.loeschen"), tx("einsaetze.aktion.loeschen_tipp"),
                                      lambda: self.gewaehlt() and self.loeschen(self.gewaehlt().kennung),
                                      QKeySequence.Delete)
        self.aktion_duplizieren = aktion(self, tx("einsaetze.aktion.duplizieren"),
                                         tx("einsaetze.aktion.duplizieren_tipp"),
                                         lambda: self.gewaehlt() and self.duplizieren(self.gewaehlt().kennung))
        self.aktion_kopie_exportieren = aktion(
            self, tx("einsaetze.aktion.kopie_exportieren"), tx("einsaetze.aktion.kopie_exportieren_tipp"),
            lambda: self.gewaehlt() and self.kopie_exportieren(self.gewaehlt().kennung))

    def _leiste(self) -> QWidget:
        self._aktionen()
        leiste = Reiterleiste()
        self.leiste = leiste
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("einsaetze.suche.platzhalter"))
        self.feld_suche.setToolTip(tx("einsaetze.suche.tipp"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.setMinimumWidth(220)
        self.feld_suche.setAccessibleName(tx("einsaetze.suche.zugang"))
        self.feld_suche.textChanged.connect(lambda _t: self._liste_fuellen())
        leiste.links(self.feld_suche, 2)
        # Filter (S98): Größe, Tags, unbenutzte, Fächer; zusätzlich zur Suche
        self.knopf_filter = FilterKnopf(fl.EINSATZ)
        self.knopf_filter.geaendert.connect(lambda: None if self._sperre else self._liste_fuellen())
        leiste.links(self.knopf_filter)
        self.label_anzahl = KurzLabel("")
        self.label_anzahl.setProperty("rolle", "gedaempft")
        leiste.anzahl(self.label_anzahl)
        leiste.aktionen([], self.aktion_haupt, self.aktion_drucken, self.aktion_loeschen, [self.aktion_duplizieren])
        self.knopf_oeffnen = leiste.knopf(self.aktion_oeffnen)
        self.knopf_drucken = leiste.knopf(self.aktion_drucken)
        self.knopf_duplizieren = leiste.knopf(self.aktion_duplizieren)
        self.knopf_loeschen = leiste.knopf(self.aktion_loeschen)
        return leiste

    def _flaeche(self) -> QWidget:
        flaeche = QWidget()
        flaeche.setObjectName("bibliotheksflaeche")
        flaeche.setAttribute(Qt.WA_StyledBackground, True)
        spalte = QVBoxLayout(flaeche)
        spalte.setContentsMargins(16, 16, 16, 16)
        spalte.setSpacing(12)
        self.rahmen_fehler = QFrame()
        self.rahmen_fehler.setObjectName("warnungen")
        z = QHBoxLayout(self.rahmen_fehler)
        z.setContentsMargins(12, 8, 12, 8)
        self.label_fehler = QLabel("")
        self.label_fehler.setProperty("rolle", "warnung")
        self.label_fehler.setWordWrap(True)
        self.label_fehler.setTextInteractionFlags(Qt.TextSelectableByMouse)
        z.addWidget(self.label_fehler)
        self.rahmen_fehler.hide()
        spalte.addWidget(self.rahmen_fehler)
        self.mitte = QStackedWidget()
        self.liste = QListWidget()
        self.liste.setObjectName("einsatzliste")
        self.liste.setViewMode(QListView.ListMode)
        self.liste.setIconSize(QSize(LISTENBILD_PX, LISTENBILD_PX))
        # Mehrfachauswahl für „Drucken …“ (S79); Details, Löschen und Öffnen gelten dem aktuellen Eintrag
        self.liste.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(lambda pos: self.kontextmenue(self.liste.itemAt(pos)))
        self.liste.setUniformItemSizes(True)
        self.liste.setSpacing(2)
        self.liste.setFrameShape(QFrame.NoFrame)
        self.liste.setAccessibleName(tx("einsaetze.liste.zugang"))
        self.liste.currentItemChanged.connect(lambda *_a: None if self._sperre else self._detail_fuellen())
        self.liste.itemSelectionChanged.connect(lambda: None if self._sperre else self._aktionen_anpassen())
        self.liste.itemDoubleClicked.connect(lambda _item: self.oeffnen())
        self.liste.addAction(self.aktion_loeschen)              # Entf
        self.liste.addAction(self.aktion_oeffnen)               # Enter
        self.karte = VorschauKarte(self.liste, self._karte_daten, seite="rechts")   # nach 1 s statt Tooltip (S97)
        self.mitte.addWidget(self.liste)
        self.label_leer = QLabel(tx("einsaetze.liste.leer"))
        self.label_leer.setObjectName("leerhinweis")
        self.label_leer.setAlignment(Qt.AlignCenter)
        self.label_leer.setWordWrap(True)
        self.mitte.addWidget(self.label_leer)
        spalte.addWidget(self.mitte, 1)
        return flaeche

    def _ueberschrift(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("rolle", "hell")
        return label

    def _detailbereich(self) -> QWidget:
        """Inspektor (Block 115, Entwurf Bib_Einsaetze): Name mit Dateiname, Vorschau, Maße, Name, Bemerkung, Tags,
        Werkzeuge und „Liegt in“; unten Öffnen (blau), Duplizieren, Drucken und Löschen (rot)."""
        insp = Inspektor()
        self.inspektor = insp
        kopf = QHBoxLayout()
        kopf.setSpacing(8)
        self.label_titel = KurzLabel(tx("einsaetze.detail.titel"))
        self.label_titel.setObjectName("gruppentitel")
        kopf.addWidget(self.label_titel, 1)
        self.label_datei = KurzLabel("")
        self.label_datei.setProperty("rolle", "gedaempft")
        self.label_datei.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        kopf.addWidget(self.label_datei, 1)
        insp.inhalt_layout.addLayout(kopf)
        self.bildfeld = QLabel()
        self.bildfeld.setObjectName("bildfeld")
        self.bildfeld.setAlignment(Qt.AlignCenter)
        self.bildfeld.setFixedHeight(DETAILBILD_HOEHE)
        self.bildfeld.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        insp.hinzufuegen(self.bildfeld)
        self.label_masse = QLabel("")
        self.label_masse.setProperty("rolle", "gedaempft")
        self.label_masse.setWordWrap(True)
        insp.hinzufuegen(self.label_masse)
        self.label_ueberstand = QLabel("")
        self.label_ueberstand.setProperty("rolle", "abzeichen")
        self.label_ueberstand.setAccessibleName(tx("einsaetze.ueberstand.abzeichen"))
        self.label_ueberstand.setToolTip(tx("einsaetze.ueberstand.tipp"))
        self.label_ueberstand.setWordWrap(True)
        self.label_ueberstand.hide()
        insp.inhalt_layout.addWidget(self.label_ueberstand, 0, Qt.AlignLeft)

        def block(text: str, feld: QWidget) -> QWidget:
            """Beschriftung über dem Feld (Entwurf: Name, Bemerkung, Tags, Werkzeuge, Liegt in)."""
            w = QWidget()
            spalte = QVBoxLayout(w)
            spalte.setContentsMargins(0, 0, 0, 0)
            spalte.setSpacing(6)
            spalte.addWidget(self._ueberschrift(text))
            spalte.addWidget(feld)
            return w
        self.feld_name = QLineEdit()
        self.feld_name.setAccessibleName(tx("einsaetze.detail.name"))
        self.feld_name.setToolTip(tx("einsaetze.detail.name_tipp"))
        self.feld_name.editingFinished.connect(self._name_fertig)
        insp.hinzufuegen(block(tx("einsaetze.detail.name"), self.feld_name))
        self.feld_bemerkung = Bemerkungsfeld()
        self.feld_bemerkung.setAccessibleName(tx("einsaetze.detail.bemerkung"))
        self.feld_bemerkung.setPlaceholderText(tx("einsaetze.detail.bemerkung_platzhalter"))
        self.feld_bemerkung.setTabChangesFocus(True)
        self.feld_bemerkung.setFixedHeight(64)
        self.feld_bemerkung.fertig.connect(self._bemerkung_fertig)
        insp.hinzufuegen(block(tx("einsaetze.detail.bemerkung"), self.feld_bemerkung))
        self.tag_editor = TagEditor()
        self.tag_editor.setToolTip(tx("einsaetze.detail.tags_tipp"))
        self.tag_editor.feld.setToolTip(tx("einsaetze.detail.tag_feld_tipp"))
        self.tag_editor.geaendert.connect(self._tags_fertig)
        insp.hinzufuegen(block(tx("einsaetze.detail.tags"), self.tag_editor))
        self.werkzeugliste = QListWidget()
        self.werkzeugliste.setObjectName("einsatzwerkzeuge")
        self.werkzeugliste.setAccessibleName(tx("einsaetze.detail.werkzeuge_zugang"))
        self.werkzeugliste.setToolTip(tx("einsaetze.detail.werkzeuge_tipp"))
        self.werkzeugliste.setSelectionMode(QAbstractItemView.NoSelection)
        self.werkzeugliste.setWordWrap(True)
        self.werkzeugliste.setMinimumHeight(64)
        self.werkzeugliste.setMaximumHeight(124)
        self.werkzeugliste.itemClicked.connect(self._werkzeug_geklickt)
        self.menue_werkzeuge = km.Verweisliste(self, self.werkzeugliste, tx("einsaetze.aktion.werkzeug_zeigen"),
                                               self._werkzeug_geklickt)
        insp.hinzufuegen(block(tx("einsaetze.detail.werkzeuge"), self.werkzeugliste))
        self.liste_fundorte = QListWidget()
        self.liste_fundorte.setObjectName("einsatzfundorte")
        self.liste_fundorte.setAccessibleName(tx("einsaetze.detail.liegt_in"))
        self.liste_fundorte.setToolTip(tx("einsaetze.detail.liegt_in_tipp"))
        self.liste_fundorte.setSelectionMode(QAbstractItemView.NoSelection)
        self.liste_fundorte.setWordWrap(True)
        self.liste_fundorte.setMinimumHeight(40)
        self.liste_fundorte.setMaximumHeight(96)
        self.liste_fundorte.itemClicked.connect(self._fundort_geklickt)
        self.menue_fundorte = km.Verweisliste(self, self.liste_fundorte, tx("einsaetze.aktion.schublade_zeigen"),
                                              self._fundort_geklickt)
        insp.hinzufuegen(block(tx("einsaetze.detail.liegt_in"), self.liste_fundorte))
        # Aktionen auf die Auswahl unten (UI3): Öffnen blau und Löschen rot, darunter Duplizieren und Drucken
        self.leiste.fuss_fuellen(insp, [[self.aktion_oeffnen, self.aktion_loeschen],
                                        [self.aktion_duplizieren, self.aktion_drucken]])
        self.detail_felder = [self.feld_name, self.feld_bemerkung, self.tag_editor, self.werkzeugliste,
                              self.liste_fundorte]
        return insp

    # Laden und Anzeigen

    def laden(self, ablage: ab.Ablage | None = None) -> None:
        """Ordner Einsätze (neu) einlesen. Ein anderer Hauptordner leert den Verlauf."""
        if ablage is not None and ablage != self.ablage:
            if self.ablage is not None:
                self.verlauf.leeren()
                self.verlauf_geaendert.emit()
            self.ablage = ablage
            self.bilder.leeren()
        kennung = self._gewaehlte_kennung()
        self._fundorte_gemerkt.clear()
        self.verz = ab.einsaetze(self.ablage) if self.ablage is not None else ab.Verzeichnis([], [])
        self.bilder.pruefen()                          # Ordner neu gelesen: Stände der Dateien neu prüfen
        self._bezuege = self._neue_bezuege()
        self._liste_fuellen(kennung)

    def _neue_bezuege(self) -> fl.Bezuege:
        """Bezüge für den Filter (S98): Schubladen für „nur unbenutzte“ und die automatische Höhe, beides erst beim
        ersten Bedarf gerechnet."""
        def bestand():
            from . import schubladen as sb
            return sb.lesen(self.ablage.schubladen) if self.ablage is not None else None

        def hoehe(datei):
            e = self._einsatz(datei)
            return em.hoehe_fuer_taschen(e, em.taschen(e, self.eintraege_quelle())[0])
        return fl.Bezuege(bestand=bestand, hoehe=hoehe)

    def fundorte_vergessen(self) -> None:
        """Schubladen haben sich geändert (S82): „Liegt in“ neu bestimmen, und bei „nur unbenutzte“ oder Höhe im
        Filter die Liste neu filtern."""
        self._fundorte_gemerkt.clear()
        self._bezuege = self._neue_bezuege()
        z = self.knopf_filter.zustand
        if self.ablage is not None and (z.nur_unbenutzt or z.hoehe != fl.OFFEN):
            self._liste_fuellen()
            return
        if self.ablage is not None and self.isVisible():                # sonst beim Zeigen
            self._detail_fuellen()

    def bibliothek_geaendert(self, _kennungen: list | None = None, _art: str = "") -> None:
        """Signal der gemeinsamen Bibliothek (S76): Namen, „fehlt“ und gerechnete Vorschaubilder neu. Der Ordner
        Einsätze wird dafür nicht neu gelesen; vor dem ersten Laden passiert nichts."""
        self.bilder.bibliothek_geaendert()
        self._bezuege = self._neue_bezuege()           # automatische Höhen hängen an der Bibliothek
        if self.ablage is not None:
            self._liste_fuellen()

    @property
    def ordner(self) -> Path | None:
        return self.ablage.einsaetze if self.ablage is not None else None

    def _einsatz(self, datei: ab.Datei) -> em.Einsatz:
        return em.einsatz_aus_daten(datei.daten)       # beim Einlesen geprüft, Stände wie em.laden (Block 109)

    def vorschau(self, datei: ab.Datei) -> QPixmap | None:
        """Vorschaubild: das PNG neben der JSON, sonst die Draufsicht aus der JSON gerechnet (nur im Speicher); im
        hellen Modus immer gerechnet (Block 120). Gemerkt in `EinsatzBilder`."""
        return self.bilder.bild(datei)

    def farben_neu(self) -> None:
        """Farbmodus gewechselt (Block 120): nur die Vorschaubilder in Liste und Detail neu rechnen bzw. laden. Liste
        und Felder bleiben, damit ein angefangener Name oder eine Bemerkung nicht verloren geht."""
        self.bilder.leeren()
        for i in range(self.liste.count()):
            item = self.liste.item(i)
            datei = self.verz.finden(item.data(ROLLE_KENNUNG))
            if datei is None:
                continue
            bild = self._listenbild(datei)
            symbol_ = QIcon(bild)
            symbol_.addPixmap(bild, QIcon.Selected)
            item.setIcon(symbol_)
        datei = self.gewaehlt()
        pix = self.vorschau(datei) if datei is not None else None
        if pix is not None:
            ziel = QSize(self.inspektor.nutzbare_breite() - 32 - 12, DETAILBILD_HOEHE - 12)
            self.bildfeld.setPixmap(pix.scaled(ziel, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    @staticmethod
    def platzhalter(px: int) -> QPixmap:
        pix = QPixmap(px, px)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        stift = QPen(farbe("rahmen_feld"), 1.5, Qt.DashLine)
        p.setPen(stift)
        p.drawRoundedRect(QRectF(4, 4, px - 8, px - 8), 8, 8)
        p.end()
        return pix

    def _listenbild(self, datei: ab.Datei) -> QPixmap:
        """Kleines Bild, gleich klein gerechnet bzw. gelesen (S97); das große bleibt dem Detail."""
        pix = self.bilder.klein(datei, QSize(LISTENBILD_PX, LISTENBILD_PX), self.liste.devicePixelRatioF())
        return pix if pix is not None else self.platzhalter(LISTENBILD_PX)

    def zeilentext(self, datei: ab.Datei) -> str:
        e = self._einsatz(datei)
        flach = ist_flach(e, datei.daten)
        # wie im Entwurf: Maße, dann Abzeichen der Bauart (Block 146) und Werkzeuge
        zeile = (f"{datei.name}\n{masse_text(e, self.eintraege_quelle(), datei.daten)}  ·  {bauart_kennzeichen(flach)}"
                 f"  ·  {anzahl_text(len(e.werkzeuge))}")
        if e.mit_ueberstand:                       # Abzeichen in der Liste (S28b), das Maß steht im Tooltip
            zeile += "  ·  " + tx("einsaetze.ueberstand.abzeichen")
        if e.tags:
            zeile += "\n" + tx("einsaetze.liste.tags", tags=tx("befunde.trenner").join(e.tags))
        return zeile

    def tags(self, datei: ab.Datei) -> list[str]:
        """Tags eines Einsatzes (Block 104), aus dem Rohinhalt."""
        return suche.datei_tags(datei)

    def sichtbare(self) -> list[ab.Datei]:
        """Einsätze, die zur Suche (S49) und zum Filter (S98) passen; ohne beides alle. Füllt `treffer` mit dem
        Grund je Einsatz."""
        text = self.feld_suche.text()
        z = self.knopf_filter.zustand
        dateien = ([d for d in self.verz.dateien if fl.einsatz_passt(d, z, self._bezuege)] if z.aktiv
                   else list(self.verz.dateien))
        if not suche.woerter(text):
            self.treffer = {}
            return dateien
        self.treffer = suche.einsaetze(dateien, self.eintraege_quelle(), text)
        return [d for d in dateien if d.kennung in self.treffer]

    def _liste_fuellen(self, kennung: str | None = None) -> None:
        kennung = kennung or self._gewaehlte_kennung()
        markiert = set(self.gewaehlte_kennungen()) if self.liste.count() else set()
        scroll = self.liste.verticalScrollBar().value()      # bleibt beim Neuaufbau (S82)
        self.knopf_filter.werte_setzen(tags=tag_vorschlaege(self.tags(d) for d in self.verz.dateien))
        dateien = self.sichtbare()
        self._sperre = True
        try:
            self.liste.clear()
            for datei in dateien:
                bild = self._listenbild(datei)
                symbol_ = QIcon(bild)
                symbol_.addPixmap(bild, QIcon.Selected)        # gewählt nicht blau eingefärbt
                grund = self.treffer.get(datei.kennung, "")
                text = self.zeilentext(datei) + (f"\n{grund}" if grund else "")
                item = QListWidgetItem(symbol_, text)
                item.setData(ROLLE_KENNUNG, datei.kennung)     # Datei, Überstand und Grund zeigt die Karte (S97)
                item.setSizeHint(QSize(0, LISTENBILD_PX + 12))
                self.liste.addItem(item)
                if datei.kennung == kennung:
                    self.liste.setCurrentItem(item)
            for i in range(self.liste.count()):
                item = self.liste.item(i)
                if item.data(ROLLE_KENNUNG) in markiert:
                    item.setSelected(True)
        finally:
            self._sperre = False
        self.liste.doItemsLayout()
        self.liste.verticalScrollBar().setValue(scroll)
        if self.verz.hinweise:
            self.label_fehler.setText("\n".join(self.verz.hinweise))
        self.rahmen_fehler.setVisible(bool(self.verz.hinweise))
        n = len(self.verz.dateien)
        self.label_leer.setText(kein_treffer() if n else tx("einsaetze.liste.leer"))
        self.mitte.setCurrentWidget(self.liste if dateien else self.label_leer)
        anzahl = tx("einsaetze.liste.anzahl", n=n)
        if len(dateien) != n:
            anzahl = tx("einsaetze.liste.gefiltert", gezeigt=len(dateien), gesamt=anzahl)
        self.knopf_filter.ergebnis_setzen(anzahl)
        # Statuszeile rechts (Block 115): Anzahl und Ordner im Hauptordner, der volle Pfad im Tooltip
        self.label_anzahl.setText(tx("einsaetze.liste.mit_ordner", anzahl=anzahl, ordner=self.ordner.name)
                                  if self.ordner else anzahl)
        self.label_anzahl.setToolTip(str(self.ordner) if self.ordner else "")
        self.anzahl_geaendert.emit(n)
        self._detail_fuellen()

    # Auswahl und Details

    def _karte_daten(self, index):
        """Inhalt der Vorschau-Karte (S97): Draufsicht, B × T × H, Werkzeuge, Überstand, Tags, Grund, Datei."""
        kennung = index.data(ROLLE_KENNUNG)
        datei = self.verz.finden(kennung) if kennung else None
        if datei is None:
            return None
        return einsatz_vorschau(datei, self.eintraege_quelle(), self.bilder, self.treffer.get(kennung, ""))

    def _gewaehlte_kennung(self) -> str | None:
        item = self.liste.currentItem()
        return None if item is None else item.data(ROLLE_KENNUNG)

    def gewaehlt(self) -> ab.Datei | None:
        k = self._gewaehlte_kennung()
        return None if k is None else self.verz.finden(k)

    def einsatz_waehlen(self, kennung: str | None) -> bool:
        """Einsatz wählen. Blenden Suche oder Filter ihn aus, werden sie dafür zurückgesetzt (Sprung aus einem
        anderen Reiter, neuer oder importierter Einsatz)."""
        if self._waehlen(kennung):
            return True
        gefiltert = bool(self.feld_suche.text()) or self.knopf_filter.zustand.aktiv
        if kennung is not None and gefiltert and self.verz.finden(kennung) is not None:
            self.knopf_filter.zuruecksetzen(melden=False)
            self.feld_suche.blockSignals(True)
            self.feld_suche.clear()
            self.feld_suche.blockSignals(False)
            self._liste_fuellen()
            return self._waehlen(kennung)
        return False

    def _waehlen(self, kennung: str | None) -> bool:
        for i in range(self.liste.count()):
            if self.liste.item(i).data(ROLLE_KENNUNG) == kennung:
                self.liste.setCurrentRow(i, QItemSelectionModel.ClearAndSelect)    # nur dieser markiert
                return True
        self.liste.setCurrentItem(None)
        return False

    def werkzeugzeilen(self, datei: ab.Datei) -> list[tuple[str, str, bool]]:
        """Enthaltene Werkzeuge als (Kennung, Text, vorhanden), in der Reihenfolge im Einsatz."""
        eintraege = self.eintraege_quelle()
        try:                                            # Namen mit dem übernommenen Stand (Block 109)
            wirksam = em.wirksame_eintraege(self._einsatz(datei), eintraege)
        except (ValueError, KeyError, TypeError):
            wirksam = {}
        zeilen = []
        for kennung, anzahl in werkzeuge_im_einsatz(datei.daten):
            e = wirksam.get(kennung) or eintraege.get(kennung)
            menge = tx("einsaetze.detail.werkzeug_menge", anzahl=anzahl) if anzahl > 1 else ""
            if e is None:
                zeilen.append((kennung, tx("einsaetze.detail.werkzeug_fehlt", menge=menge, name=kennung), False))
            elif kennung not in eintraege:
                zeilen.append((kennung, tx("einsaetze.detail.werkzeug_fehlt_alt", menge=menge, name=e.name), False))
            else:
                zeilen.append((kennung, tx("einsaetze.detail.werkzeug", menge=menge, name=e.name), True))
        return zeilen

    def _detail_fuellen(self) -> None:
        datei = self.gewaehlt()
        self._sperre = True
        try:
            for feld in self.detail_felder:
                feld.setEnabled(datei is not None)
            self._aktionen_anpassen()
            self.werkzeugliste.clear()
            if datei is None:
                self.label_titel.setText(tx("einsaetze.detail.titel"))
                self.label_datei.setText("")
                self.bildfeld.setPixmap(QPixmap())
                self.bildfeld.setText(tx("einsaetze.detail.anklicken") if self.verz.dateien else "")
                self.label_masse.setText("")
                self.label_ueberstand.hide()
                self.feld_name.setText("")
                self.feld_bemerkung.setPlainText("")
                self.tag_editor.tags_setzen([], [])
                self.liste_fundorte.clear()
                return
            e = self._einsatz(datei)
            self.label_titel.setText(datei.name)
            self.label_titel.setToolTip(datei.name)
            self.label_datei.setText(datei.pfad.name)
            pix = self.vorschau(datei)
            if pix is None:
                self.bildfeld.setPixmap(QPixmap())
                self.bildfeld.setText(tx("einsaetze.detail.kein_bild"))
            else:
                ziel = QSize(self.inspektor.nutzbare_breite() - 32 - 12, DETAILBILD_HOEHE - 12)
                self.bildfeld.setPixmap(pix.scaled(ziel, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            schluessel = "masse_flach" if ist_flach(e, datei.daten) else "masse"      # flach in mm (Block 146)
            self.label_masse.setText(tx(f"einsaetze.detail.{schluessel}",
                                        masse=masse_text(e, self.eintraege_quelle(), datei.daten),
                                        werkzeuge=anzahl_text(len(e.werkzeuge))))      # der Dateiname steht im Kopf
            abzeichen = ueberstand_abzeichen(e)
            self.label_ueberstand.setText(abzeichen)
            self.label_ueberstand.setVisible(bool(abzeichen))
            self.feld_name.setText(datei.name)
            self.feld_bemerkung.setPlainText(e.bemerkung)
            self.tag_editor.tags_setzen(self.tags(datei), tag_vorschlaege(self.tags(d) for d in self.verz.dateien))
            for kennung, text, da in self.werkzeugzeilen(datei):
                item = QListWidgetItem(text)
                item.setData(ROLLE_WERKZEUG, kennung)
                if not da:
                    item.setForeground(farbe("warnung"))
                    item.setToolTip(tx("einsaetze.detail.werkzeug_weg_tipp", kennung=kennung))
                self.werkzeugliste.addItem(item)
            if not self.werkzeugliste.count():
                leer = QListWidgetItem(tx("einsaetze.detail.keine_werkzeuge"))
                leer.setFlags(Qt.NoItemFlags)
                self.werkzeugliste.addItem(leer)
            self._fundorte_fuellen(datei.kennung)
        finally:
            self._sperre = False

    def _aktionen_anpassen(self) -> None:
        """Ohne Auswahl deaktiviert (S81). Drucken gilt allen markierten, die übrigen dem aktuellen Eintrag."""
        eins = self.gewaehlt() is not None
        for a in (self.aktion_oeffnen, self.aktion_loeschen, self.aktion_duplizieren, self.aktion_kopie_exportieren):
            a.setEnabled(eins)
        self.aktion_drucken.setEnabled(bool(self.gewaehlte_kennungen()))

    def _fundorte_fuellen(self, kennung: str) -> None:
        if kennung not in self._fundorte_gemerkt:
            self._fundorte_gemerkt[kennung] = self.fundorte(kennung)
        self.liste_fundorte.clear()
        for text, schublade in self._fundorte_gemerkt[kennung]:
            item = QListWidgetItem(text)
            item.setData(ROLLE_SCHUBLADE, schublade)
            item.setToolTip(text)
            self.liste_fundorte.addItem(item)
        if not self.liste_fundorte.count():
            leer = QListWidgetItem(tx("einsaetze.detail.keine_schublade"))
            leer.setFlags(Qt.NoItemFlags)
            self.liste_fundorte.addItem(leer)

    def fundort_texte(self) -> list[str]:
        """Zeilen unter „Liegt in“, für Tests."""
        return [self.liste_fundorte.item(i).text() for i in range(self.liste_fundorte.count())]

    def fundort_klicken(self, zeile: int) -> None:
        """Wie ein Klick auf eine Zeile unter „Liegt in“."""
        self._fundort_geklickt(self.liste_fundorte.item(zeile))

    def _fundort_geklickt(self, item: QListWidgetItem | None) -> None:
        schublade = None if item is None else item.data(ROLLE_SCHUBLADE)
        if schublade:
            self.schublade_zeigen.emit(schublade)

    def _name_fertig(self) -> None:
        datei = self.gewaehlt()
        if self._sperre or datei is None:
            return
        name = " ".join(self.feld_name.text().split())
        if not name:
            self._melden(tx("einsaetze.meldung.name_leer"))
            self.feld_name.setText(datei.name)
            return
        self.umbenennen(datei.kennung, name)

    def _bemerkung_fertig(self) -> None:
        datei = self.gewaehlt()
        if not self._sperre and datei is not None:
            self.bemerkung_setzen(datei.kennung, self.feld_bemerkung.toPlainText().strip())

    def _tags_fertig(self, tags: list) -> None:
        datei = self.gewaehlt()
        if not self._sperre and datei is not None:
            self.tags_setzen(datei.kennung, tags)

    def _werkzeug_geklickt(self, item: QListWidgetItem) -> None:
        kennung = item.data(ROLLE_WERKZEUG)
        if not kennung:
            return
        if kennung not in self.eintraege_quelle():
            self._melden(tx("einsaetze.meldung.werkzeug_fehlt", kennung=kennung))
            return
        self.werkzeug_zeigen.emit(kennung)

    # Melden und Verlauf

    def _melden(self, text: str) -> None:
        self.letzte_meldung = text
        self.meldung.emit(text)

    def _merken(self, name: str, zurueck: Callable[[], str | None], vor: Callable[[], str | None]) -> None:
        def mit_nachlauf(wirkung):
            def laeuft() -> None:
                kennung = None
                try:
                    kennung = wirkung()
                except (OSError, ValueError) as fehler:
                    self._schrittfehler = tx("einsaetze.meldung.ging_nicht", name=name, fehler=fehler)
                self.laden()
                if kennung is not None:
                    self.einsatz_waehlen(kennung)
            return laeuft
        self.verlauf.merken(Schritt(name, mit_nachlauf(zurueck), mit_nachlauf(vor)))
        self.verlauf_geaendert.emit()

    def rueckgaengig(self) -> Schritt | None:
        return self._schritt(self.verlauf.rueckgaengig, lambda name: tx("einsaetze.meldung.rueckgaengig", name=name),
                             tx("einsaetze.meldung.nichts_rueckgaengig"))

    def wiederholen(self) -> Schritt | None:
        return self._schritt(self.verlauf.wiederholen, lambda name: tx("einsaetze.meldung.wiederholt", name=name),
                             tx("einsaetze.meldung.nichts_wiederholen"))

    def _schritt(self, ausfuehren, meldung: Callable[[str], str], nichts: str) -> Schritt | None:
        self._schrittfehler = None
        schritt = ausfuehren()
        self.verlauf_geaendert.emit()
        if schritt is None:
            self._melden(nichts)
        else:
            self._melden(self._schrittfehler or meldung(schritt.name))
        return schritt

    # Dateien

    def _datei(self, kennung: str) -> ab.Datei:
        """Datei zur Kennung, frisch eingelesen (zwischen zwei Schritten kann sich der Ordner geändert haben)."""
        datei = self.verz.finden(kennung)
        if datei is None or not datei.pfad.is_file():
            self.verz = ab.einsaetze(self.ablage) if self.ablage is not None else ab.Verzeichnis([], [])
            datei = self.verz.finden(kennung)
        if datei is None:
            raise ValueError(tx("einsaetze.meldung.gibt_es_nicht_mehr", kennung=kennung))
        return datei

    def _felder_schreiben(self, kennung: str, felder: dict) -> str:
        """Nur diese Felder im Rohinhalt ändern; unbekannte Felder bleiben. Leere Tags entfernen den Schlüssel."""
        datei = self._datei(kennung)
        daten = {**ab.lesen(datei.pfad), **felder}
        if "tags" in felder and not felder["tags"]:
            daten.pop("tags")
        ab.json_schreiben(daten, datei.pfad)
        self.datei_geaendert.emit(str(datei.pfad), dict(felder))
        return kennung

    def _feld_aendern(self, kennung: str, feld: str, wert: str, schrittname: str) -> bool:
        """`schrittname` ist Anzeige-Text (Verlauf und Meldung), schon in der Sprache."""
        try:
            datei = self._datei(kennung)
        except ValueError as fehler:
            self._melden(str(fehler))
            return False
        alt = str(datei.daten.get(feld) or ("" if feld == "bemerkung" else datei.name))
        if alt == wert:
            return False
        try:
            self._felder_schreiben(kennung, {feld: wert})
        except (OSError, ValueError) as fehler:
            self._melden(tx("einsaetze.meldung.ging_nicht", name=schrittname, fehler=fehler))
            self.laden()
            return False
        self._merken(schrittname, lambda: self._felder_schreiben(kennung, {feld: alt}),
                     lambda: self._felder_schreiben(kennung, {feld: wert}))
        self.laden()
        self.einsatz_waehlen(kennung)
        return True

    def umbenennen(self, kennung: str, name: str) -> bool:
        """Name in der JSON ändern. Der Dateiname bleibt (wie beim Speichern im Designer)."""
        name = " ".join(name.split())
        if not name:
            return False
        if self._feld_aendern(kennung, "name", name, tx("einsaetze.schritt.umbenennen")):
            self._melden(tx("einsaetze.meldung.umbenannt", name=name))
            return True
        return False

    def bemerkung_setzen(self, kennung: str, text: str) -> bool:
        if self._feld_aendern(kennung, "bemerkung", text.strip(), tx("einsaetze.schritt.bemerkung")):
            self._melden(tx("einsaetze.meldung.bemerkung"))
            return True
        return False

    def tags_setzen(self, kennung: str, tags) -> bool:
        """Tags des Einsatzes ersetzen (Block 104, bereinigt wie bei den Werkzeugen); ein Schritt im Verlauf. Der
        Designer übernimmt sie, wenn der Einsatz dort offen ist (`datei_geaendert`)."""
        try:
            datei = self._datei(kennung)
        except ValueError as fehler:
            self._melden(str(fehler))
            return False
        alt, neu = self.tags(datei), tags_bereinigen(tags)
        if alt == neu:
            return False
        try:
            self._felder_schreiben(kennung, {"tags": neu})
        except (OSError, ValueError) as fehler:
            self._melden(tx("einsaetze.meldung.ging_nicht", name=tx("einsaetze.schritt.tags"), fehler=fehler))
            self.laden()
            return False
        self._merken(tx("einsaetze.schritt.tags"), lambda: self._felder_schreiben(kennung, {"tags": alt}),
                     lambda: self._felder_schreiben(kennung, {"tags": neu}))
        self.laden()
        # Filter und Suche bleiben (Block 102b): verliert der Einsatz den gefilterten Tag, fällt er aus der Liste;
        # der Tag fällt erst aus dem Filter, wenn keiner ihn mehr trägt (`FilterKnopf.werte_setzen`)
        self._waehlen(kennung)
        self._melden(tx("einsaetze.meldung.tags", name=datei.name, tags=tx("befunde.trenner").join(neu)) if neu
                     else tx("einsaetze.meldung.tags_keine", name=datei.name))
        return True

    @staticmethod
    def _stand(datei: ab.Datei) -> Dateistand:
        bild = ab.vorschaupfad(datei.pfad)
        return Dateistand(datei.pfad, datei.pfad.read_bytes(), bild.read_bytes() if bild.is_file() else None)

    def _stand_schreiben(self, stand: Dateistand, kennung: str) -> str:
        """Datei samt Bild wieder anlegen; ist der Name inzwischen belegt, mit Zähler daneben."""
        pfad = stand.pfad
        if pfad.exists():
            pfad = ab.freier_pfad(pfad.parent, pfad.stem)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(stand.json)
        bild = ab.vorschaupfad(pfad)
        if stand.bild is not None:
            bild.write_bytes(stand.bild)
        elif bild.exists():
            bild.unlink()
        return kennung

    def _entfernen(self, kennung: str) -> None:
        datei = self._datei(kennung)
        datei.pfad.unlink()
        bild = ab.vorschaupfad(datei.pfad)
        if bild.exists():
            bild.unlink()
        step = ab.steppfad(datei.pfad)              # exaktes Modell (Block 84) entsteht bei Bedarf neu
        if step.exists():
            step.unlink()
        self.bilder.vergessen(datei.pfad)
        self.datei_entfernt.emit(str(datei.pfad))

    def _nach_entfernen(self, kennung: str) -> None:
        """Für Schritte: entfernen, liefert keine Auswahl."""
        self._entfernen(kennung)

    def loeschen(self, kennung: str) -> bool:
        """Nach Rückfrage löschen; die Rückfrage nennt die Schubladen, in denen der Einsatz liegt. Datei und Bild
        bleiben als Bytes im Verlauf."""
        datei = self.verz.finden(kennung)
        if datei is None:
            return False
        orte = [zeile for zeile, _s in self.fundorte(kennung)]
        text = tx("einsaetze.loeschen.frage", name=datei.name) + "\n\n"
        if orte:
            text += tx("einsaetze.loeschen.liegt_in") + "\n" + "\n".join(f"• {o}" for o in orte) + "\n\n"
        text += tx("einsaetze.loeschen.dateien", datei=datei.pfad.name)
        if not self.rueckfrage(tx("einsaetze.loeschen.titel"), text):
            self._melden(tx("einsaetze.meldung.nicht_geloescht"))
            return False
        try:
            stand = self._stand(datei)
            self._entfernen(kennung)
        except (OSError, ValueError) as fehler:
            self._melden(tx("einsaetze.meldung.ging_nicht", name=tx("einsaetze.schritt.loeschen"), fehler=fehler))
            self.laden()
            return False
        self._merken(tx("einsaetze.schritt.loeschen"), lambda: self._stand_schreiben(stand, kennung),
                     lambda: self._nach_entfernen(kennung))
        self.laden()
        self._melden(tx("einsaetze.meldung.geloescht", name=datei.name))
        return True

    def _neue_kennung(self) -> str:
        vorhanden = self.verz.kennungen()
        neu = ab.neue_kennung()
        while neu in vorhanden:
            neu = ab.neue_kennung()
        return neu

    def duplizieren(self, kennung: str) -> str | None:
        """Kopie mit neuer Kennung und Namen „Name (2)“, als eigene Datei samt Vorschaubild. Liefert die Kennung."""
        try:
            datei = self._datei(kennung)
            name = freier_name(datei.name, {d.name for d in self.verz.dateien})
            neu = self._neue_kennung()
            daten = {**ab.lesen(datei.pfad), "kennung": neu, "name": name}
            ziel = ab.json_schreiben(daten, ab.freier_pfad(datei.pfad.parent, ab.dateiname(name)))
            bild = ab.vorschaupfad(datei.pfad)
            if bild.is_file():
                shutil.copyfile(bild, ab.vorschaupfad(ziel))
            step = ab.steppfad(datei.pfad)          # gleiche Geometrie: das exakte Modell passt auch zur Kopie
            if step.is_file():
                shutil.copyfile(step, ab.steppfad(ziel))
            stand = self._stand(ab.Datei(neu, name, ziel, daten))
        except (OSError, ValueError) as fehler:
            self._melden(tx("einsaetze.meldung.ging_nicht", name=tx("einsaetze.schritt.duplizieren"), fehler=fehler))
            self.laden()
            return None
        self._merken(tx("einsaetze.schritt.duplizieren"), lambda: self._nach_entfernen(neu),
                     lambda: self._stand_schreiben(stand, neu))
        self.laden()
        self.einsatz_waehlen(neu)
        self._melden(tx("einsaetze.meldung.angelegt", name=name, datei=ziel.name))
        return neu

    def kopie_exportieren(self, kennung: str, ziel: str | Path | None = None) -> Path | None:
        """JSON-Kopie (bitgleich, mit Vorschaubild daneben) an einen Ort außerhalb des Ordners Einsätze. Ohne `ziel`
        fragt der Export-Dialog (Block 115, ein Format „Einsatz-Datei“); er sperrt Ziele im Ordner Einsätze."""
        datei = self.verz.finden(kennung)
        if datei is None:
            return None
        if ziel is None:
            ordner = datei.pfad.parent
            mit_bild = ab.vorschaupfad(datei.pfad).is_file()

            def dateien(w) -> list[Path]:
                """JSON und, wenn vorhanden, das Vorschaubild daneben: beide nennt die Überschreib-Warnung (K6)."""
                json_pfad = w.pfad("json")
                return [json_pfad] + ([ab.vorschaupfad(json_pfad)] if mit_bild else [])
            wahl = gui_exportdialog.export_fragen(
                self, tx("einsaetze.kopie.titel"), formate_kopie(), Path.home() / datei.pfad.stem,
                merk_schluessel=MERK_KOPIE,
                merker=self.export_merker, dateien=dateien,
                pruefen=lambda w: tx("einsaetze.meldung.gleiche_kennung") if ab.liegt_in(w.pfad("json"), ordner)
                else None)
            if wahl is None:
                return None
            ziel = wahl.pfad("json")
        ziel = Path(ziel)
        if ab.liegt_in(ziel, datei.pfad.parent):
            self._melden(tx("einsaetze.meldung.gleiche_kennung"))
            return None
        try:
            ziel.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(datei.pfad, ziel)
            bild = ab.vorschaupfad(datei.pfad)
            if bild.is_file():
                shutil.copyfile(bild, ab.vorschaupfad(ziel))
        except OSError as fehler:
            self._melden(tx("einsaetze.meldung.export_fehler", fehler=fehler))
            return None
        self._melden(tx("einsaetze.meldung.kopie_geschrieben", ziel=ziel))
        return ziel

    def oeffnen(self) -> bool:
        datei = self.gewaehlt()
        if datei is None:
            return False
        self.oeffnen_angefordert.emit(str(datei.pfad))
        return True

    def fokus(self) -> None:
        self.liste.setFocus()

    # Drucken (S79)

    def gewaehlte_kennungen(self) -> list[str]:
        """Kennungen aller markierten Einsätze in der Reihenfolge der Liste; ohne Markierung der aktuelle."""
        kennungen = [self.liste.item(i).data(ROLLE_KENNUNG) for i in range(self.liste.count())
                     if self.liste.item(i).isSelected()]
        if not kennungen and self._gewaehlte_kennung() is not None:
            kennungen = [self._gewaehlte_kennung()]
        return [k for k in kennungen if k is not None]

    def kontextmenue(self, item: QListWidgetItem | None = None) -> str | None:
        """Rechtsklick in der Liste (S85, S88). Ein Klick auf einen nicht markierten Einsatz wählt ihn zuerst. Bei
        einem Einsatz: Öffnen, Drucken …, Duplizieren, Kopie exportieren …, Löschen …; bei mehreren nur das, was
        für alle gilt (Drucken …). Die Einträge sind die Aktionen der Leiste."""
        if item is not None and not item.isSelected():
            self.liste.setCurrentItem(item, QItemSelectionModel.ClearAndSelect)
        kennungen = self.gewaehlte_kennungen()
        if not kennungen:
            return None
        if len(kennungen) == 1:
            aktionen = [self.aktion_oeffnen, self.aktion_drucken, None, self.aktion_duplizieren,
                        self.aktion_kopie_exportieren, None, self.aktion_loeschen]
        else:
            aktionen = [self.aktion_drucken]
        return km.zeigen(self.liste, aktionen, self.menue_abfrage)

    def drucken(self, kennungen: list[str] | None = None):
        """Markierte Einsätze in eine 3MF mit getrennten Objekten (S79). Liefert `drucken.Schnelldruck` oder None."""
        from .drucken import Druckteil
        if self.druck_dienst is None:
            self._melden(tx("einsaetze.meldung.drucken_nur_hauptfenster"))
            return None
        teile = []
        for kennung in kennungen if kennungen is not None else self.gewaehlte_kennungen():
            datei = self.verz.finden(kennung)
            if datei is not None:
                teile.append(Druckteil(datei.name, self._einsatz(datei), self.eintraege_quelle()))
        return self.druck_dienst.drucken(teile, self)

    # Dialoge

    def _rueckfrage_dialog(self, titel: str, text: str) -> bool:
        antwort = QMessageBox.question(self, titel, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return antwort == QMessageBox.Yes


class BibliothekenAnsicht(QWidget):
    """Bereich Bibliotheken: Zeile der Unterreiter mit Zähler (UI7), rechts daneben die Zusatzaktionen des sichtbaren
    Reiters („Listen …“, „Katalog …“ bzw. „Neue Schublade“), darunter die Ansicht des gewählten Reiters.

    Jede Ansicht eines Reiters bringt `verlauf`, `rueckgaengig()`, `wiederholen()`, `laden(ablage)` und das Signal
    `verlauf_geaendert` mit, optional `fokus()`, `kopf_rechts` (Widget mit den Zusatzaktionen), `label_anzahl` (Anzahl
    und Ordner, wandert in `status_info` für die Statuszeile), `anzahl_geaendert(int)` und `anzahl_vorab(ablage)` für
    den Zähler. Das Hauptfenster behandelt den Bereich selbst wie eine solche Ansicht: `verlauf` ist der des sichtbaren
    Reiters, `verlauf_geaendert` kommt auch beim Reiterwechsel."""

    verlauf_geaendert = Signal()
    reiter_geaendert = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.ablage: ab.Ablage | None = None
        self.ansichten: list[QWidget] = []
        self.zaehler: list[QLabel] = []         # Zähler am Unterreiter, eigenes Label neben dem Knopftext
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(0)
        leiste = QWidget()
        leiste.setObjectName("reiterleiste")
        leiste.setAttribute(Qt.WA_StyledBackground, True)
        leiste.setFixedHeight(HOEHE_AKTIONSLEISTE + 4)
        zeile = QHBoxLayout(leiste)
        zeile.setContentsMargins(16, 8, 16, 8)
        zeile.setSpacing(12)
        segmente = QFrame()
        segmente.setObjectName("seg")
        self._segmentzeile = QHBoxLayout(segmente)
        self._segmentzeile.setContentsMargins(3, 3, 3, 3)
        self._segmentzeile.setSpacing(2)
        zeile.addWidget(segmente)
        zeile.addStretch(1)
        # Zusatzaktionen des sichtbaren Reiters, rechts bündig
        self.kopf_rechts = QStackedWidget()
        self.kopf_rechts.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        zeile.addWidget(self.kopf_rechts)
        spalte.addWidget(leiste)
        self.gruppe = QButtonGroup(self)
        self.gruppe.setExclusive(True)
        self.gruppe.idClicked.connect(self.reiter_setzen)
        self.stapel = QStackedWidget()
        spalte.addWidget(self.stapel, 1)
        # Anzahl und Ordner des sichtbaren Reiters für die Statuszeile (UI4, UI7); das Hauptfenster setzt das Widget
        # rechts in die Statuszeile und zeigt es nur im Bereich Bibliotheken
        self.status_info = QStackedWidget()
        self.status_info.setObjectName("statusinfo")
        self.status_info.setMaximumWidth(520)
        self.status_info.setContentsMargins(0, 0, 12, 0)

    def reiter_hinzufuegen(self, titel: str, ansicht: QWidget, tipp: str = "") -> int:
        """Reiter anmelden (Block 53: Schubladen). Liefert seinen Index."""
        index = len(self.ansichten)
        self.ansichten.append(ansicht)
        knopf = QPushButton(titel)
        knopf.setCheckable(True)
        knopf.setProperty("rolle", "seg")
        knopf.setFocusPolicy(Qt.TabFocus)
        if tipp:
            knopf.setToolTip(tipp)
        innen = QHBoxLayout(knopf)
        innen.setContentsMargins(0, 0, 10, 0)
        innen.addStretch(1)
        zaehler = QLabel("")
        zaehler.setObjectName("reiterzaehler")
        zaehler.setProperty("rolle", "gedaempft")
        zaehler.setAttribute(Qt.WA_TransparentForMouseEvents)
        innen.addWidget(zaehler)
        self.zaehler.append(zaehler)
        self.gruppe.addButton(knopf, index)
        self._segmentzeile.addWidget(knopf)
        self.stapel.addWidget(ansicht)
        rechts = getattr(ansicht, "kopf_rechts", None)
        self.kopf_rechts.addWidget(rechts if isinstance(rechts, QWidget) else QWidget())
        anzahl = getattr(ansicht, "label_anzahl", None)
        self.status_info.addWidget(anzahl if isinstance(anzahl, QWidget) else QLabel(""))
        if hasattr(ansicht, "anzahl_geaendert"):
            ansicht.anzahl_geaendert.connect(lambda n, i=index: self.zaehler_setzen(i, n))
        ansicht.verlauf_geaendert.connect(self.verlauf_geaendert.emit)
        self.zaehler_setzen(index, None)
        if index == 0:
            knopf.setChecked(True)
        return index

    def zaehler_setzen(self, index: int, anzahl: int | None) -> None:
        """Zähler „· 4“ neben dem Text des Unterreiters; None lässt ihn leer. Der Knopf wird so breit, dass der
        mittige Text frei bleibt."""
        label, knopf = self.zaehler[index], self.gruppe.button(index)
        label.setText("" if anzahl is None else f"· {anzahl}")
        fm = knopf.fontMetrics()
        fett = QFont(knopf.font())
        fett.setBold(True)
        text = QFontMetrics(fett).horizontalAdvance(knopf.text())
        zahl = label.fontMetrics().horizontalAdvance(label.text()) if label.text() else 0
        # Text mittig, Zähler 10 px vom rechten Rand: Breite so, dass 6 px zwischen beiden bleiben
        knopf.setMinimumWidth(max(80, text + 2 * zahl + 32 + fm.averageCharWidth() // 2))

    def zaehler_text(self, index: int) -> str:
        return self.zaehler[index].text()

    def knopf(self, index: int) -> QPushButton:
        return self.gruppe.button(index)

    @property
    def index(self) -> int:
        return self.stapel.currentIndex()

    @property
    def aktive_ansicht(self) -> QWidget:
        return self.ansichten[self.index]

    def laden(self, ablage: ab.Ablage | None = None, einlesen: bool = True) -> None:
        """Beim Umschalten in den Bereich: Werkzeuge (Reiter 0) laden immer, weil die anderen Reiter ihre Einträge
        brauchen, danach der sichtbare Reiter. `einlesen` gilt für die gemeinsame Bibliothek (S76). Reiter, die noch
        nie geladen waren, liefern ihren Zähler über `anzahl_vorab`."""
        if ablage is not None:
            self.ablage = ablage
        self.ansichten[0].laden(self.ablage, einlesen=einlesen)
        if self.index != 0:
            self.aktive_ansicht.laden(self.ablage)
        if self.ablage is not None:
            for i, ansicht in enumerate(self.ansichten):
                if not i or i == self.index:
                    continue
                try:
                    if getattr(ansicht, "ablage", None) == self.ablage and hasattr(ansicht, "anzahl"):
                        self.zaehler_setzen(i, ansicht.anzahl())
                    elif hasattr(ansicht, "anzahl_vorab"):
                        self.zaehler_setzen(i, ansicht.anzahl_vorab(self.ablage))
                except (OSError, ValueError):
                    self.zaehler_setzen(i, None)

    def reiter_setzen(self, index: int) -> bool:
        """Reiter zeigen. Hat die sichtbare Ansicht ungespeicherte Änderungen (`verlassen_ok`, Werkzeuge mit
        Entwurf, Block 108), entscheidet erst deren Rückfrage; bei Abbrechen bleibt der Reiter (False)."""
        if not 0 <= index < len(self.ansichten):
            return False
        if index != self.index and self.ansichten:
            alt = self.aktive_ansicht
            if hasattr(alt, "verlassen_ok") and not alt.verlassen_ok():
                self.gruppe.button(self.index).setChecked(True)
                return False
        werkzeuge = self.ansichten[0]
        if index != 0 and self.ablage is not None and getattr(werkzeuge, "bib", True) is None:
            werkzeuge.laden(self.ablage)
        if self.ablage is not None:
            if index == 0:                              # die gemeinsame Bibliothek ist aktuell (S76)
                werkzeuge.laden(self.ablage, einlesen=False)
            else:
                self.ansichten[index].laden(self.ablage)
        self.stapel.setCurrentIndex(index)
        self.kopf_rechts.setCurrentIndex(index)
        self.status_info.setCurrentIndex(index)
        knopf = self.gruppe.button(index)
        if not knopf.isChecked():
            knopf.setChecked(True)
        self.fokus()
        self.reiter_geaendert.emit(index)
        self.verlauf_geaendert.emit()
        return True

    def fokus(self) -> None:
        ansicht = self.aktive_ansicht
        if hasattr(ansicht, "fokus"):
            ansicht.fokus()
        elif hasattr(ansicht, "liste"):
            ansicht.liste.setFocus()

    # wie eine Ansicht mit Verlauf

    @property
    def verlauf(self) -> Verlauf:
        return self.aktive_ansicht.verlauf

    def rueckgaengig(self):
        return self.aktive_ansicht.rueckgaengig()

    def wiederholen(self):
        return self.aktive_ansicht.wiederholen()
