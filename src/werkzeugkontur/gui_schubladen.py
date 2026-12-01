# SPDX-License-Identifier: GPL-3.0-or-later
"""Reiter Schubladen im Bereich Bibliotheken (S46 bis S48, S75, S87).

Links der Baum Ort › Schrank › Schublade, rechts die Details der Auswahl (gleiche Breite wie in den anderen
Reitern). Beim Ort lässt sich der Name ändern, beim Schrank Ort, Nummer und Bemerkung; das betrifft alle Schubladen
darunter in einem Schritt. Bei der Schublade sind Ort, Schrank, Nummer, Innenmaß und Bemerkung bearbeitbar. Den
Inhalt legt nur der Planer fest (S87): Die Detailseite listet platzierte Einsätze lesend mit ihrer
Anzahl, ein Klick auf einen Einsatz springt zu ihm. Lose Werkzeuge alter Dateien erscheinen nirgends, bleiben
aber in der Datei.

Unter dem Innenmaß steht eine kleine, nur lesbare Vorschau des Plans mit den platzierten Einsätzen (S75, Zeichnung
aus `gui_schublade`). Ein Doppelklick auf die Schublade im Baum oder „Planen“ öffnet sie im Bereich Schublade (Signal
`planen`). Hat die Schublade ein Innenmaß, nennt die Liste der Einsätze, wie viele platziert sind („2 von 3
platziert“, S51b). 
Das Suchfeld oben filtert den Baum über alle Ebenen (S49, `suche.py`); der Grund steht hinter der Schublade.
Daneben grenzt der Knopf „Filter“ nach Tags (Block 104, in den Details bearbeitet) und Schrank ein (S98).

Jede Aktion liest den Ordner frisch, ändert den Bestand im Speicher (`schubladen.Bestand`) und schreibt nur die
Dateien, die sich dadurch ändern. Ihr alter Inhalt bleibt als Bytes im Verlauf; Rückgängig legt ihn wieder hin.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import ablage as ab
from . import gui_druckauftrag as gd
from . import platzierung as pz
from . import schubladen as sb
from . import schubladenplan as sp
from . import stueckliste as st
from . import suche
from .bausteine import Inspektor, KurzLabel, feldzeile
from .einsatzmodell import H2D_EINE_DUESE
from .bibliothek import tags_bereinigen
from .gui_auswahl import Auswahlfeld
from . import filter as fl
from .gui_filter import FilterKnopf
from .gui_tags import TagEditor, tag_vorschlaege
from .gui_einsaetze import Bemerkungsfeld, json_zahl
from . import gui_kontextmenue as km
from .gui_reiterleiste import Reiterleiste, aktion
from .gui_schublade import VORSCHAU_HOEHE, Seite, SeitenStapel, plan_bild
from .gui_vorschaukarte import ROLLE_BILD, BildDelegate, EinsatzBilder, Vorschau, VorschauKarte, einsatz_vorschau
from .anzeigetexte import saetze
from .sprache import tx
from .stil import farbe
from .verlauf import Schritt, Verlauf

ROLLE_ART = Qt.UserRole + 40            # "ort", "schrank", "schublade"
ROLLE_ORT = Qt.UserRole + 41
ROLLE_SCHRANK = Qt.UserRole + 42
ROLLE_KENNUNG = Qt.UserRole + 43


class SchubladenAnsicht(QWidget):
    """Reiter Schubladen. `laden(ablage)` liest die Ordner Schubladen und Einsätze; die Werkzeuge der Bibliothek
    liefert `eintraege_quelle`, die das Hauptfenster setzt."""

    verlauf_geaendert = Signal()
    meldung = Signal(str)
    einsatz_zeigen = Signal(str)            # Klick auf einen Einsatz im Detailfeld
    planen = Signal(str)                    # Doppelklick auf eine Schublade oder „Planen“: Bereich Schublade
    anzahl_geaendert = Signal(int)          # Zahl aller Schubladen, für den Zähler am Unterreiter (Block 115)

    @staticmethod
    def anzahl_vorab(ablage: ab.Ablage) -> int:
        """Zahl der Schubladen, bevor der Reiter geladen ist (Zähler am Unterreiter): nur die Dateien zählen, ohne
        `schraenke.json`, nichts lesen und nichts zurückschreiben."""
        return json_zahl(ablage.schubladen, ausser=(sb.SCHRAENKE,))

    def anzahl(self) -> int:
        """Zahl aller Schubladen im geladenen Ordner."""
        return len(self.bestand.schubladen)

    def __init__(self, ablage: ab.Ablage | None = None) -> None:
        super().__init__()
        self.ablage = ablage
        self.bestand = sb.Bestand()
        self.einsaetze = ab.Verzeichnis([], [])
        self.eintraege_quelle: Callable[[], dict] = dict
        self.verlauf = Verlauf()
        self.letzte_meldung = ""
        self._sperre = False
        self._auswahl: tuple | None = None
        self._hoehen: dict[str, float | None] = {}
        self.einsatzbilder = EinsatzBilder(lambda: self.eintraege_quelle())   # Inhaltsliste und Karten (S97)
        self._schrittfehler: str | None = None
        self.treffer: dict[str, str] | None = None     # Kennung: Grund bei aktiver Suche (S49), sonst None
        self.druckbett = H2D_EINE_DUESE                 # aus den Optionen (S35), für die Kacheln der Stückliste
        # Dialoge, für Tests ersetzbar
        # Optionen des Hauptfensters (Druckerliste, S73), setzt das Hauptfenster; None: nur nach Druckbett
        self.optionen_quelle: Callable[[], object] | None = None
        # nach dem Druckauftrag: Dateiliste mit „Im Slicer öffnen“ (S79), für Tests ersetzbar
        self.auftrag_ergebnis: Callable[[Path, st.Ergebnis], None] = lambda o, e: gd.ergebnis_zeigen(self, o, e)
        self.druckauftrag_abfrage: Callable[[Path], tuple | None] = lambda v: gd.auftrag_dialog(
            self, v, self.optionen_quelle() if self.optionen_quelle else None)
        self.stueckliste_anzeige: Callable[[st.Stueckliste], bool] = lambda stl: gd.stueckliste_zeigen(self, stl)
        self.druck_dienst = None            # „Drucken …“ (S79, S81), setzt das Hauptfenster
        # Rechtsklickmenü (S88): Texte -> gewählter Text oder None; None zeigt das echte Menü, Tests ersetzen es
        self.menue_abfrage: Callable[[list[str]], str | None] | None = None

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
        self._anzeigen()

    # Aufbau

    def _aktionen(self) -> None:
        """Aktionen des Reiters (S81): Knöpfe der Leiste, Entf im Baum und später das Rechtsklickmenü (S88)."""
        self.aktion_neu = aktion(self, tx("schubladen.aktion.neu"), tx("schubladen.aktion.neu_tipp"),
                                 lambda: self.neue_schublade())
        self.aktion_duplizieren = aktion(self, tx("schubladen.aktion.duplizieren"),
                                         tx("schubladen.aktion.duplizieren_tipp"), lambda: self.duplizieren())
        self.aktion_stueckliste = aktion(self, tx("schubladen.aktion.stueckliste"),
                                         tx("schubladen.aktion.stueckliste_tipp"), lambda: self.stueckliste_anzeigen())
        self.aktion_planen = aktion(self, tx("schubladen.aktion.planen"), tx("schubladen.aktion.planen_tipp"),
                                    lambda: self._planen())
        self.aktion_haupt = self.aktion_planen
        self.aktion_drucken = aktion(self, tx("schubladen.aktion.drucken"), tx("schubladen.aktion.drucken_tipp"),
                                     lambda: self.drucken())
        self.aktion_loeschen = aktion(self, tx("schubladen.aktion.loeschen"), tx("schubladen.aktion.loeschen_tipp"),
                                      lambda: self.loeschen(), QKeySequence.Delete)

    def _leiste(self) -> QWidget:
        self._aktionen()
        leiste = Reiterleiste()
        self.leiste = leiste
        self.feld_suche = QLineEdit()
        self.feld_suche.setPlaceholderText(tx("schubladen.suche.platzhalter"))
        self.feld_suche.setToolTip(tx("schubladen.suche.tipp"))
        self.feld_suche.setClearButtonEnabled(True)
        self.feld_suche.setMinimumWidth(220)
        self.feld_suche.setAccessibleName(tx("schubladen.suche.zugang"))
        self.feld_suche.textChanged.connect(lambda _t: self._suche_geaendert())
        leiste.links(self.feld_suche, 2)
        # Filter (S98): Tags und Schrank; zusätzlich zur Suche
        self.knopf_filter = FilterKnopf(fl.SCHUBLADE)
        self.knopf_filter.geaendert.connect(lambda: None if self._sperre else self._suche_geaendert())
        leiste.links(self.knopf_filter)
        self.label_anzahl = KurzLabel("")
        self.label_anzahl.setProperty("rolle", "gedaempft")
        leiste.anzahl(self.label_anzahl)
        leiste.aktionen([self.aktion_neu], self.aktion_haupt, self.aktion_drucken, self.aktion_loeschen,
                        [self.aktion_duplizieren, self.aktion_stueckliste],
                        {self.aktion_neu: tx("schubladen.aktion.neu_knopf")})
        self.kopf_rechts = leiste.kopf_rechts           # holt der Bereich Bibliotheken in die Zeile der Unterreiter
        self.knopf_neu = leiste.knopf(self.aktion_neu)
        self.knopf_duplizieren = leiste.knopf(self.aktion_duplizieren)
        self.knopf_stueckliste = leiste.knopf(self.aktion_stueckliste)
        self.knopf_planen = leiste.knopf(self.aktion_planen)
        self.knopf_drucken = leiste.knopf(self.aktion_drucken)
        self.knopf_loeschen = leiste.knopf(self.aktion_loeschen)
        return leiste

    def _ueberschrift(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("rolle", "hell")
        return label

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
        zeile = QHBoxLayout()
        zeile.setSpacing(16)
        self.mitte = QStackedWidget()
        self.baum = QTreeWidget()
        self.baum.setObjectName("schubladenbaum")
        self.baum.setHeaderHidden(True)
        self.baum.setFrameShape(QFrame.NoFrame)
        self.baum.setAccessibleName(tx("schubladen.liste.zugang"))
        self.baum.setSelectionMode(QAbstractItemView.SingleSelection)
        self.baum.currentItemChanged.connect(lambda *_a: None if self._sperre else self._detail_fuellen())
        self.baum.itemDoubleClicked.connect(lambda item, _s: self._planen() if item.data(0, ROLLE_ART) == "schublade"
                                            else None)
        self.baum.addAction(self.aktion_loeschen)               # Entf
        self.baum.setContextMenuPolicy(Qt.CustomContextMenu)
        self.baum.customContextMenuRequested.connect(lambda pos: self.kontextmenue(self.baum.itemAt(pos), True))
        self.baum_karte = VorschauKarte(self.baum, self._baum_karte, seite="rechts")   # Schublade mit Plan (S97)
        self.mitte.addWidget(self.baum)
        self.label_leer = QLabel(tx("schubladen.liste.leer"))
        self.label_leer.setObjectName("leerhinweis")
        self.label_leer.setAlignment(Qt.AlignCenter)
        self.label_leer.setWordWrap(True)
        self.mitte.addWidget(self.label_leer)
        zeile.addWidget(self.mitte, 1)
        spalte.addLayout(zeile, 1)
        return flaeche

    def _detailbereich(self) -> QWidget:
        """Inspektor (Block 115, Entwurf Bib_Schubladen): Titel, je Auswahl eine Seite (leer, Ort, Schrank,
        Schublade), unten Planen (blau) und Löschen (rot), darunter Duplizieren, Stückliste und Drucken."""
        insp = Inspektor()
        self.inspektor = insp
        self.label_titel = QLabel(tx("schubladen.detail.titel"))
        self.label_titel.setObjectName("gruppentitel")
        self.label_titel.setWordWrap(True)
        self.label_titel.setProperty("_schmal", True)       # bricht selbst um, bleibt fett
        insp.hinzufuegen(self.label_titel)
        self.seiten = SeitenStapel()
        self.seite_leer = QLabel(tx("schubladen.detail.leer"))
        self.seite_leer.setProperty("rolle", "gedaempft")
        self.seite_leer.setWordWrap(True)
        self.seite_leer.setAlignment(Qt.AlignTop)
        self.seiten.addWidget(self.seite_leer)
        self.seiten.addWidget(self._ortseite())
        self.seiten.addWidget(self._schrankseite())
        self.seiten.addWidget(self._schubladenseite())
        insp.hinzufuegen(self.seiten)
        self.leiste.fuss_fuellen(insp, [[self.aktion_planen, self.aktion_loeschen],
                                        [self.aktion_duplizieren, self.aktion_stueckliste, self.aktion_drucken]])
        return insp

    def _raster(self) -> QGridLayout:
        r = QGridLayout()
        r.setContentsMargins(0, 0, 0, 0)
        r.setHorizontalSpacing(12)
        r.setVerticalSpacing(8)
        r.setColumnStretch(1, 1)
        return r

    def _ortseite(self) -> QWidget:
        seite = Seite()
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        r = self._raster()
        self.feld_ortsname = QLineEdit()
        self.feld_ortsname.setAccessibleName(tx("schubladen.detail.ort_zugang"))
        self.feld_ortsname.setToolTip(tx("schubladen.detail.ort_tipp"))
        self.feld_ortsname.editingFinished.connect(self._ortsname_fertig)
        r.addWidget(self._ueberschrift(tx("schubladen.detail.ort")), 0, 0)
        r.addWidget(self.feld_ortsname, 0, 1)
        spalte.addLayout(r)
        self.label_ortsinfo = QLabel("")
        self.label_ortsinfo.setProperty("rolle", "gedaempft")
        self.label_ortsinfo.setWordWrap(True)
        spalte.addWidget(self.label_ortsinfo)
        spalte.addStretch(1)
        return seite

    def _schrankseite(self) -> QWidget:
        seite = Seite()
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        r = self._raster()
        self.schrank_ort = Auswahlfeld()
        self.schrank_ort.setAccessibleName(tx("schubladen.detail.schrank_ort_zugang"))
        self.schrank_ort.setToolTip(tx("schubladen.detail.schrank_ort_tipp"))
        self.schrank_ort.editingFinished.connect(self._schrank_fertig)
        self.schrank_nummer = QSpinBox()
        self.schrank_nummer.setRange(1, 999)
        self.schrank_nummer.setAccessibleName(tx("schubladen.detail.schrank_nummer_zugang"))
        self.schrank_nummer.setToolTip(tx("schubladen.detail.schrank_nummer_tipp"))
        self.schrank_nummer.setKeyboardTracking(False)
        self.schrank_nummer.editingFinished.connect(self._schrank_fertig)
        self.schrank_bemerkung = QLineEdit()
        self.schrank_bemerkung.setAccessibleName(tx("schubladen.detail.schrank_bemerkung_zugang"))
        self.schrank_bemerkung.setPlaceholderText(tx("schubladen.detail.schrank_bemerkung_platzhalter"))
        self.schrank_bemerkung.editingFinished.connect(self._schrankbemerkung_fertig)
        for zeile, (text, feld) in enumerate(((tx("schubladen.detail.ort"), self.schrank_ort),
                                              (tx("schubladen.detail.nummer"), self.schrank_nummer),
                                              (tx("schubladen.detail.bemerkung"), self.schrank_bemerkung))):
            r.addWidget(self._ueberschrift(text), zeile, 0)
            r.addWidget(feld, zeile, 1)
        spalte.addLayout(r)
        self.label_schrankinfo = QLabel("")
        self.label_schrankinfo.setProperty("rolle", "gedaempft")
        self.label_schrankinfo.setWordWrap(True)
        spalte.addWidget(self.label_schrankinfo)
        spalte.addStretch(1)
        return seite

    @staticmethod
    def _oben(text: str, feld: QWidget) -> QWidget:
        """Beschriftung über dem Feld (Entwurf: Ort, Schrank, Nummer und Innenmaß nebeneinander)."""
        w = QWidget()
        spalte = QVBoxLayout(w)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(4)
        label = QLabel(text)
        label.setProperty("rolle", "gedaempft")
        spalte.addWidget(label)
        spalte.addWidget(feld)
        return w

    def _schubladenseite(self) -> QWidget:
        """Seite der Schublade (Block 115, UI5): Ort, Schrank und Nummer in drei Spalten mit Beschriftung oben, der
        Hinweis zur Nummer als eigene Zeile, das Innenmaß ebenso in drei Spalten; nichts läuft über den Rand."""
        seite = Seite()
        spalte = QVBoxLayout(seite)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(8)
        self.feld_ort = Auswahlfeld()
        self.feld_ort.setAccessibleName(tx("schubladen.detail.ort"))
        self.feld_ort.setToolTip(tx("schubladen.detail.feld_ort_tipp"))
        self.feld_ort.editingFinished.connect(self._platz_fertig)
        self.feld_schrank = QSpinBox()
        self.feld_schrank.setRange(1, 999)
        self.feld_schrank.setAccessibleName(tx("schubladen.detail.schrank"))
        self.feld_schrank.setKeyboardTracking(False)
        self.feld_schrank.editingFinished.connect(self._platz_fertig)
        self.feld_nummer = QSpinBox()
        self.feld_nummer.setRange(1, 999)
        self.feld_nummer.setAccessibleName(tx("schubladen.detail.nummer"))
        self.feld_nummer.setToolTip(tx("schubladen.detail.nummer_tipp"))
        self.feld_nummer.setKeyboardTracking(False)
        self.feld_nummer.editingFinished.connect(self._platz_fertig)
        platz = QGridLayout()
        platz.setContentsMargins(0, 0, 0, 0)
        platz.setHorizontalSpacing(8)
        platz.setVerticalSpacing(8)
        # Ort über die ganze Breite (das Auswahlfeld hält Platz für „neu“ frei), Schrank und Nummer darunter
        for zeile, spalte_, breite, text, feld in ((0, 0, 2, tx("schubladen.detail.ort"), self.feld_ort),
                                                   (1, 0, 1, tx("schubladen.detail.schrank"), self.feld_schrank),
                                                   (1, 1, 1, tx("schubladen.detail.nummer"), self.feld_nummer)):
            feld.setMinimumWidth(48)
            zelle = self._oben(text, feld)
            zelle.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)    # Spalten nach Stretch, nicht Inhalt
            platz.addWidget(zelle, zeile, spalte_, 1, breite)
        platz.setColumnStretch(0, 1)
        platz.setColumnStretch(1, 1)
        spalte.addLayout(platz)
        self.label_nummer_hinweis = QLabel(tx("schubladen.detail.nummer_hinweis"))
        self.label_nummer_hinweis.setProperty("rolle", "gedaempft")
        self.label_nummer_hinweis.setWordWrap(True)
        self.label_nummer_hinweis.setToolTip(tx("schubladen.detail.nummer_hinweis_tipp"))
        spalte.addWidget(self.label_nummer_hinweis)
        spalte.addWidget(self._ueberschrift(tx("schubladen.detail.innenmass")))
        self.felder_mass: dict[str, QDoubleSpinBox] = {}
        # je Maß eine Zeile: nebeneinander (Entwurf) reichten die 380 px nicht für „2000,0“ bzw. „leer“ (Block 123)
        for schluessel, lang in (("breite", tx("schubladen.detail.breite")),
                                 ("tiefe", tx("schubladen.detail.tiefe")),
                                 ("hoehe", tx("schubladen.detail.hoehe_lang"))):
            f = QDoubleSpinBox()
            f.setRange(0.0, 2000.0)
            f.setDecimals(1)
            f.setSingleStep(1.0)
            f.setSpecialValueText(tx("schubladen.detail.mass_leer"))
            f.setKeyboardTracking(False)
            f.setAccessibleName(tx("schubladen.detail.mass_zugang", mass=lang))
            f.setToolTip(tx("schubladen.detail.hoehe_tipp", mass=lang) if schluessel == "hoehe"
                         else tx("schubladen.detail.mass_tipp", mass=lang))
            f.editingFinished.connect(self._mass_fertig)
            self.felder_mass[schluessel] = f
            spalte.addWidget(feldzeile(tx("schubladen.detail.hoehe") if schluessel == "hoehe" else lang, f,
                                       breite=110))
        self.label_plan = QLabel("")
        self.label_plan.setObjectName("planvorschau")
        self.label_plan.setAccessibleName(tx("schubladen.detail.plan_zugang"))
        self.label_plan.setAlignment(Qt.AlignCenter)
        self.label_plan.setFixedHeight(VORSCHAU_HOEHE)
        self.label_plan.setWordWrap(True)
        self.label_plan.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.label_plan.setProperty("rolle", "gedaempft")
        self.label_plan.setToolTip(tx("schubladen.detail.plan_tipp"))
        spalte.addWidget(self.label_plan)
        spalte.addWidget(self._ueberschrift(tx("schubladen.detail.bemerkung")))
        self.feld_bemerkung = Bemerkungsfeld()
        self.feld_bemerkung.setAccessibleName(tx("schubladen.detail.bemerkung"))
        self.feld_bemerkung.setPlaceholderText(tx("schubladen.detail.bemerkung_platzhalter"))
        self.feld_bemerkung.setTabChangesFocus(True)
        self.feld_bemerkung.setFixedHeight(52)
        self.feld_bemerkung.fertig.connect(self._bemerkung_fertig)
        spalte.addWidget(self.feld_bemerkung)
        spalte.addWidget(self._ueberschrift(tx("schubladen.detail.tags")))
        self.tag_editor = TagEditor()
        self.tag_editor.setToolTip(tx("schubladen.detail.tags_tipp"))
        self.tag_editor.feld.setToolTip(tx("schubladen.detail.tag_feld_tipp"))
        self.tag_editor.geaendert.connect(self._tags_fertig)
        spalte.addWidget(self.tag_editor)
        spalte.addWidget(self._ueberschrift(tx("schubladen.detail.inhalt")))
        self.liste_inhalt = QListWidget()
        self.liste_inhalt.setObjectName("schubladeninhalt")
        self.liste_inhalt.setAccessibleName(tx("schubladen.detail.inhalt_zugang"))
        self.liste_inhalt.setToolTip(tx("schubladen.detail.inhalt_tipp"))
        self.liste_inhalt.setSelectionMode(QAbstractItemView.NoSelection)
        self.liste_inhalt.setWordWrap(True)
        self.liste_inhalt.setMinimumHeight(60)
        self.liste_inhalt.setMaximumHeight(200)            # Zeilen mit kleinem Bild der Draufsicht (S97)
        self.liste_inhalt.setItemDelegate(BildDelegate(self.liste_inhalt, self._inhaltsbild))
        self.inhalt_karte = VorschauKarte(self.liste_inhalt, self._inhalt_karte, seite="links")
        self.liste_inhalt.itemClicked.connect(self._inhalt_geklickt)
        self.menue_inhalt = km.Verweisliste(self, self.liste_inhalt, tx("schubladen.aktion.einsatz_zeigen"),
                                            self._inhalt_geklickt)
        spalte.addWidget(self.liste_inhalt)
        self.label_hoehe = QLabel("")
        self.label_hoehe.setProperty("rolle", "warnung")
        self.label_hoehe.setWordWrap(True)
        self.label_hoehe.hide()
        spalte.addWidget(self.label_hoehe)
        spalte.addStretch(1)
        return seite

    # Laden und Anzeigen

    @property
    def ordner(self):
        return self.ablage.schubladen if self.ablage is not None else None

    def laden(self, ablage: ab.Ablage | None = None) -> None:
        """Ordner Schubladen und Einsätze (neu) einlesen. Ein anderer Hauptordner leert den Verlauf."""
        if ablage is not None and ablage != self.ablage:
            if self.ablage is not None:
                self.verlauf.leeren()
                self.verlauf_geaendert.emit()
            self.ablage = ablage
            self._auswahl = None
            self.einsatzbilder.leeren()
        scroll = self.baum.verticalScrollBar().value()       # bleibt beim Neuladen (S82)
        self.bestand = sb.lesen(self.ordner)
        self.einsaetze = ab.einsaetze(self.ablage) if self.ablage is not None else ab.Verzeichnis([], [])
        self.einsatzbilder.pruefen()
        self._hoehen = {}
        self._anzeigen()
        self.baum.verticalScrollBar().setValue(scroll)

    def bibliothek_geaendert(self, _kennungen: list | None = None, _art: str = "") -> None:
        """Signal der gemeinsamen Bibliothek (S76): Namen, „fehlt“ und Höhen neu, ohne die Ordner neu zu lesen;
        vor dem ersten Laden passiert nichts."""
        self._hoehen = {}
        self.einsatzbilder.bibliothek_geaendert()
        if self.ablage is not None:
            self._anzeigen()

    def _anzeigen(self, auswahl: tuple | None = None, filter_zuruecksetzen: bool = True) -> None:
        if auswahl is not None:
            self._auswahl = auswahl
            self._baum_mit_auswahl(filter_zuruecksetzen)
        else:
            self._baum_fuellen()
        hinweise = self.bestand.hinweise + [tx("schubladen.liste.einsaetze_hinweis", hinweis=h)
                                            for h in self.einsaetze.hinweise]
        self.label_fehler.setText("\n".join(hinweise))
        self.rahmen_fehler.setVisible(bool(hinweise))
        self._anzahl_anzeigen()
        self._detail_fuellen()

    def _anzahl_anzeigen(self) -> None:
        n = len(self.bestand.schubladen)
        gezeigt = n if self.treffer is None else len(self.treffer)
        self.label_leer.setText(tx("schubladen.liste.kein_treffer") if n else tx("schubladen.liste.leer"))
        self.mitte.setCurrentWidget(self.baum if gezeigt else self.label_leer)
        text = tx("schubladen.liste.anzahl", n=n)
        if gezeigt != n:
            text = tx("schubladen.liste.gefiltert", gezeigt=gezeigt, gesamt=text)
        self.knopf_filter.ergebnis_setzen(text)
        # Statuszeile rechts (Block 115): Anzahl und Ordner im Hauptordner, der volle Pfad im Tooltip
        self.label_anzahl.setText(tx("schubladen.liste.mit_ordner", anzahl=text, ordner=self.ordner.name)
                                  if self.ordner else text)
        self.label_anzahl.setToolTip(str(self.ordner) if self.ordner else "")
        self.anzahl_geaendert.emit(n)

    def _suche_geaendert(self) -> None:
        self._baum_fuellen()
        self._anzahl_anzeigen()
        self._detail_fuellen()

    def _baum_mit_auswahl(self, filter_zuruecksetzen: bool = True) -> None:
        """Baum füllen und `_auswahl` wählen. Blenden Suche oder Filter sie aus (Sprung aus einem anderen Reiter,
        neue oder geänderte Schublade), werden sie zurückgesetzt. Nach geänderten Tags nicht (Block 102b): ein Tag
        fällt nur aus dem Filter, wenn keine Schublade ihn mehr trägt (`FilterKnopf.werte_setzen`)."""
        self._baum_fuellen()
        gefiltert = bool(self.feld_suche.text()) or self.knopf_filter.zustand.aktiv
        if (filter_zuruecksetzen and self.baum.currentItem() is None and self._auswahl is not None
                and gefiltert):
            self.feld_suche.blockSignals(True)
            self.feld_suche.clear()
            self.feld_suche.blockSignals(False)
            self.knopf_filter.zuruecksetzen(melden=False)
            self._baum_fuellen()
            self._anzahl_anzeigen()

    # Namen, Höhen, Warnungen

    def name(self, art: str, kennung: str) -> str | None:
        """Name eines Einsatzes oder Werkzeugs; None, wenn es ihn nicht (mehr) gibt."""
        if art == "einsatz":
            d = self.einsaetze.finden(kennung)
            return None if d is None else d.name
        e = self.eintraege_quelle().get(kennung)
        return None if e is None else e.name

    def _hoehe(self, kennung: str) -> float | None:
        if kennung not in self._hoehen:
            d = self.einsaetze.finden(kennung)
            self._hoehen[kennung] = None if d is None else sb.einsatz_hoehe_mm(d.daten, self.eintraege_quelle())
        return self._hoehen[kennung]

    def hoehenwarnungen(self, s: sb.Schublade) -> list[str]:
        return sb.hoehenwarnungen(s, self._hoehe, lambda k: self.name("einsatz", k) or k)

    def fehlende(self, s: sb.Schublade) -> list[str]:
        return [tx("schubladen.detail.einsatz_fehlt", kennung=p.kennung) for p in s.einsaetze
                if self.name("einsatz", p.kennung) is None]

    def inhalt(self, s: sb.Schublade) -> list[tuple[str, str, str, int, bool]]:
        """Inhalt der Schublade aus dem Plan, nur lesend (S87): (Art, Kennung, Text, Anzahl, vorhanden). Die Anzahl
        ist die Zahl der Plätze im Plan. Exemplare ohne Platz (alte Dateien, Feld entfallen, kein Innenmaß) stehen
        als eigene Zeile „nicht platziert“, damit nichts verschwindet."""
        plan = sp.plan_fuer(s)
        zeilen = []
        for p in s.einsaetze:
            name = self.name("einsatz", p.kennung)
            text, da = (name, True) if name is not None else (tx("schubladen.detail.inhalt_fehlt", kennung=p.kennung),
                                                              False)
            platziert = pz.platziert(s, plan, p.kennung)
            if platziert:
                zeilen.append(("einsatz", p.kennung, text, platziert, da))
            if p.anzahl > platziert:
                zeilen.append(("einsatz", p.kennung, tx("schubladen.detail.inhalt_nicht_platziert", text=text),
                               p.anzahl - platziert, da))
        return zeilen

    def groesse(self, kennung: str) -> pz.Groesse | None:
        """Größe und Höhe eines Einsatzes für die Vorschau; None, wenn es ihn nicht gibt."""
        d = self.einsaetze.finden(kennung)
        return None if d is None else pz.Groesse.aus_daten(d.daten, self._hoehe(kennung))

    # Baum

    @staticmethod
    def _schluessel(item: QTreeWidgetItem | None) -> tuple | None:
        if item is None:
            return None
        art = item.data(0, ROLLE_ART)
        if art == "schublade":
            return ("schublade", item.data(0, ROLLE_KENNUNG))
        if art == "schrank":
            return ("schrank", sb.ort_schluessel(item.data(0, ROLLE_ORT)), item.data(0, ROLLE_SCHRANK))
        return ("ort", sb.ort_schluessel(item.data(0, ROLLE_ORT)))

    def _suchen(self) -> dict[str, str] | None:
        """Passende Schubladen mit Grund (S49), nur die, die durch den Filter kommen (S98); None ohne Suchwörter
        und ohne Filter."""
        self.knopf_filter.werte_setzen(tags=tag_vorschlaege(s.tags for s in self.bestand.schubladen),
                                       schraenke=fl.schrank_werte(self.bestand))
        z = self.knopf_filter.zustand
        text = self.feld_suche.text()
        if not suche.woerter(text):
            if not z.aktiv:
                return None
            return {s.kennung: "" for s in self.bestand.schubladen if fl.schublade_passt(s, z)}
        treffer = suche.schubladen(self.bestand, self.einsaetze, self.eintraege_quelle(), text)
        return {k: g for k, g in treffer.items() if fl.schublade_passt(self.bestand.finden(k), z)}

    def _baum_fuellen(self) -> None:
        """Baum Ort › Schrank › Schublade. Bei aktiver Suche nur die passenden Schubladen mit Ort und Schrank,
        der Grund steht hinter der Schublade."""
        self.treffer = self._suchen()
        self._sperre = True
        try:
            self.baum.clear()
            gewaehlt = None
            for ort, schraenke in self.bestand.baum():
                if self.treffer is not None:
                    schraenke = [(nr, bem, [s for s in liste if s.kennung in self.treffer])
                                 for nr, bem, liste in schraenke]
                    schraenke = [t for t in schraenke if t[2]]
                    if not schraenke:
                        continue
                ort_item = QTreeWidgetItem([ort])
                ort_item.setData(0, ROLLE_ART, "ort")
                ort_item.setData(0, ROLLE_ORT, ort)
                self.baum.addTopLevelItem(ort_item)
                if self._auswahl == ("ort", sb.ort_schluessel(ort)):
                    gewaehlt = ort_item
                for nr, _bemerkung, liste in schraenke:
                    schrank_item = QTreeWidgetItem([self.bestand.schrank_text(ort, nr)])
                    schrank_item.setData(0, ROLLE_ART, "schrank")
                    schrank_item.setData(0, ROLLE_ORT, ort)
                    schrank_item.setData(0, ROLLE_SCHRANK, nr)
                    ort_item.addChild(schrank_item)
                    if self._auswahl == ("schrank", sb.ort_schluessel(ort), nr):
                        gewaehlt = schrank_item
                    for s in liste:
                        grund = (self.treffer or {}).get(s.kennung, "")
                        item = QTreeWidgetItem([self.baumtext(s) + (f"  —  {grund}" if grund else "")])
                        item.setData(0, ROLLE_ART, "schublade")
                        item.setData(0, ROLLE_ORT, ort)
                        item.setData(0, ROLLE_SCHRANK, nr)
                        item.setData(0, ROLLE_KENNUNG, s.kennung)
                        warnungen = self.hoehenwarnungen(s) + self.fehlende(s)   # Text in der Karte (S97)
                        if warnungen:
                            item.setForeground(0, farbe("warnung"))
                        schrank_item.addChild(item)
                        if self._auswahl == ("schublade", s.kennung):
                            gewaehlt = item
            self.baum.expandAll()
            self.baum.setCurrentItem(gewaehlt)
        finally:
            self._sperre = False

    def baumtext(self, s: sb.Schublade) -> str:
        teile = []
        if s.einsaetze:
            n = sum(p.anzahl for p in s.einsaetze)
            teile.append(tx("schubladen.baum.einsaetze", n=n))
        if s.bemerkung:
            text = tx("schubladen.anzeige.schublade_bemerkung", nr=s.nummer, bemerkung=s.bemerkung.splitlines()[0])
        else:
            text = tx("schubladen.anzeige.schublade", nr=s.nummer)
        if s.tags:
            teile.append(tx("schubladen.baum.tags", tags=tx("befunde.trenner").join(s.tags)))
        return text + (f"  ·  {'  ·  '.join(teile)}" if teile else "")

    def baumtexte(self) -> list[str]:
        """Alle Zeilen des Baums eingerückt, für Tests und Prüfbilder."""
        zeilen = []

        def gehen(item: QTreeWidgetItem, tiefe: int) -> None:
            zeilen.append("  " * tiefe + item.text(0))
            for i in range(item.childCount()):
                gehen(item.child(i), tiefe + 1)
        for i in range(self.baum.topLevelItemCount()):
            gehen(self.baum.topLevelItem(i), 0)
        return zeilen

    def waehlen(self, schluessel: tuple | None) -> bool:
        """Eintrag im Baum wählen: ("ort", Ort), ("schrank", Ort, Nummer) oder ("schublade", Kennung)."""
        if schluessel is not None and schluessel[0] in ("ort", "schrank"):
            schluessel = (schluessel[0], sb.ort_schluessel(schluessel[1])) + tuple(schluessel[2:])
        self._auswahl = schluessel
        self._baum_mit_auswahl()
        self._detail_fuellen()
        return self.baum.currentItem() is not None or schluessel is None

    def gewaehlt(self) -> sb.Schublade | None:
        s = self._schluessel(self.baum.currentItem())
        return self.bestand.finden(s[1]) if s and s[0] == "schublade" else None

    def kontextmenue(self, item: QTreeWidgetItem | None = None, leer_klick: bool = False) -> str | None:
        """Rechtsklick im Baum (S88). Er wählt den Eintrag unter der Maus. Auf einer Schublade: Planen, Drucken …,
        Duplizieren, Stückliste …, Neue Schublade, Löschen …; auf Ort oder Schrank: Neue Schublade (Ort und Schrank
        von dort), Stückliste …; auf freier Fläche (`leer_klick` ohne Item): Neue Schublade."""
        if item is not None and item is not self.baum.currentItem():
            self.baum.setCurrentItem(item)
        elif item is None and leer_klick:
            self.baum.setCurrentItem(None)
            self.baum.clearSelection()
        aktuell = self.baum.currentItem()
        art = None if aktuell is None else aktuell.data(0, ROLLE_ART)
        if art == "schublade":
            aktionen = [self.aktion_planen, self.aktion_drucken, None, self.aktion_duplizieren,
                        self.aktion_stueckliste, self.aktion_neu, None, self.aktion_loeschen]
        elif art in ("ort", "schrank"):
            aktionen = [self.aktion_neu, self.aktion_stueckliste]
        else:
            aktionen = [self.aktion_neu]
        return km.zeigen(self.baum, aktionen, self.menue_abfrage)

    def _kontext(self) -> tuple[str | None, int | None]:
        """Ort und Schrank der Auswahl (für „Neue Schublade“)."""
        item = self.baum.currentItem()
        if item is None:
            return None, None
        return item.data(0, ROLLE_ORT), item.data(0, ROLLE_SCHRANK)

    # Details

    def _detail_fuellen(self) -> None:
        item = self.baum.currentItem()
        self._auswahl = self._schluessel(item) if item is not None else self._auswahl
        self._sperre = True
        try:
            art = None if item is None else item.data(0, ROLLE_ART)
            if art == "ort":
                self._ort_fuellen(item.data(0, ROLLE_ORT))
            elif art == "schrank":
                self._schrank_fuellen(item.data(0, ROLLE_ORT), item.data(0, ROLLE_SCHRANK))
            elif art == "schublade" and self.gewaehlt() is not None:
                self._schublade_fuellen(self.gewaehlt())
            else:
                self.label_titel.setText(tx("schubladen.detail.titel"))
                self.seiten.setCurrentWidget(self.seite_leer)
                self.seite_leer.setText(tx("schubladen.detail.leer") if self.bestand.schubladen else "")
        finally:
            self._sperre = False
        self._knoepfe_anpassen()

    def _knoepfe_anpassen(self) -> None:
        """Aktionen ohne passende Auswahl deaktivieren statt ausblenden (S81)."""
        s = self.gewaehlt()
        schublade = s is not None
        self.aktion_neu.setEnabled(self.ablage is not None)
        self.aktion_duplizieren.setEnabled(schublade)
        self.aktion_loeschen.setEnabled(schublade)
        self.aktion_planen.setEnabled(schublade)
        self.aktion_stueckliste.setEnabled(self.baum.currentItem() is not None)
        druckbar = schublade and sp.plan_fuer(s) is not None
        self.aktion_drucken.setEnabled(druckbar)
        self.aktion_drucken.setToolTip(tx("schubladen.aktion.drucken_tipp") if druckbar or not schublade else
                                       tx("schubladen.aktion.drucken_gesperrt"))

    def _ort_fuellen(self, ort: str) -> None:
        self.label_titel.setText(ort)
        self.seiten.setCurrentIndex(1)
        self.feld_ortsname.setText(ort)
        schraenke = self.bestand.schraenke(ort)
        n = len(self.bestand.schubladen_in(ort))
        self.label_ortsinfo.setText(tx("schubladen.detail.ortsinfo",
                                       schraenke=tx("schubladen.detail.zahl.schraenke", n=len(schraenke)),
                                       schubladen=tx("schubladen.detail.zahl.schubladen", n=n)))

    def _schrank_fuellen(self, ort: str, nr: int) -> None:
        self.label_titel.setText(tx("schubladen.detail.schrank_titel", ort=ort,
                                    schrank=self.bestand.schrank_text(ort, nr)))
        self.seiten.setCurrentIndex(2)
        self.schrank_ort.werte_setzen(self.bestand.orte())
        self.schrank_ort.setText(ort)
        self.schrank_nummer.setValue(nr)
        self.schrank_bemerkung.setText(self.bestand.schrank_bemerkung(ort, nr))
        n = len(self.bestand.schubladen_in(ort, nr))
        self.label_schrankinfo.setText(tx("schubladen.detail.schrankinfo", n=n))

    def _schublade_fuellen(self, s: sb.Schublade) -> None:
        self.label_titel.setText(self.bestand.anzeige(s))
        self.seiten.setCurrentIndex(3)
        self.feld_ort.werte_setzen(self.bestand.orte())
        self.feld_ort.setText(s.ort)
        self.feld_schrank.setValue(s.schrank)
        self.feld_nummer.setValue(s.nummer)
        for schluessel, f in self.felder_mass.items():
            f.setValue(getattr(s.innenmass, schluessel) or 0.0)
        self.feld_bemerkung.setPlainText(s.bemerkung)
        self.tag_editor.tags_setzen(s.tags, tag_vorschlaege(x.tags for x in self.bestand.schubladen))
        self._inhalt_fuellen(s)
        self._hoehe_anzeigen(s)
        self._plan_zeigen(s)

    def farben_neu(self) -> None:
        """Farbmodus gewechselt (Block 120): Vorschau des Plans in den neuen Farben."""
        s = self.gewaehlt()
        if s is not None:
            self._plan_zeigen(s)

    def _plan_zeigen(self, s: sb.Schublade) -> None:
        """Kleine, nur lesbare Vorschau des Plans (S75)."""
        plan = sp.plan_fuer(s)
        if plan is None:
            self.label_plan.setPixmap(QPixmap())
            self.label_plan.setText(tx("schubladen.detail.plan_ohne_mass"))
            return
        breite = max(120, self.inspektor.nutzbare_breite() - 32)
        bild = plan_bild(plan, breite, VORSCHAU_HOEHE, pz.belegung(s, plan, self.groesse))
        self.label_plan.setText("")
        self.label_plan.setPixmap(QPixmap.fromImage(bild))

    def _planen(self) -> None:
        s = self.gewaehlt()
        if s is not None:
            self.planen.emit(s.kennung)

    def _hoehe_anzeigen(self, s: sb.Schublade) -> None:
        warnungen = self.hoehenwarnungen(s)
        self.label_hoehe.setText("\n".join(warnungen))
        self.label_hoehe.setVisible(bool(warnungen))

    def _inhalt_fuellen(self, s: sb.Schublade) -> None:
        self.liste_inhalt.clear()
        zeilen = self.inhalt(s)
        if not zeilen:
            hinweis = QListWidgetItem(tx("schubladen.detail.inhalt_leer"))
            hinweis.setFlags(Qt.NoItemFlags)
            self.liste_inhalt.addItem(hinweis)
        for art, kennung, text, anzahl, da in zeilen:
            item = QListWidgetItem(tx("schubladen.detail.inhalt_zeile", anzahl=anzahl, text=text))
            item.setData(ROLLE_ART, art)
            item.setData(ROLLE_KENNUNG, kennung)
            if not da:
                item.setForeground(farbe("warnung"))
            elif art == "einsatz":
                item.setData(ROLLE_BILD, kennung)              # kleines Bild der Draufsicht, Karte (S97)
            self.liste_inhalt.addItem(item)

    def _inhaltsbild(self, index, groesse, dpr: float):
        d = self.einsaetze.finden(index.data(ROLLE_KENNUNG))
        return self.einsatzbilder.klein(d, groesse, dpr, self.liste_inhalt.viewport().update) if d is not None else None

    def _inhalt_karte(self, index) -> Vorschau | None:
        """Karte eines Einsatzes in der Inhaltsliste (S97); fehlende Einsätze und der Hinweis ohne Karte."""
        if index.data(ROLLE_ART) != "einsatz":
            return None
        d = self.einsaetze.finden(index.data(ROLLE_KENNUNG))
        if d is None:
            return None
        v = einsatz_vorschau(d, self.eintraege_quelle(), self.einsatzbilder)
        v.zeilen.append((tx("vorschaukarte.schublade.inhalt_klick"), "text_gedaempft"))
        return v

    def _baum_karte(self, index) -> Vorschau | None:
        """Karte einer Schublade im Baum (S97): Plan, Innenmaß, Zahl der Einsätze, Ort, Tags, Grund, Hinweise."""
        if index.data(ROLLE_ART) != "schublade":
            return None
        s = self.bestand.finden(index.data(ROLLE_KENNUNG))
        if s is None:
            return None
        mass = s.innenmass.text()
        zeilen: list[tuple[str, str | None]] = [
            (tx("vorschaukarte.schublade.innenmass", masse=mass) if mass
             else tx("vorschaukarte.schublade.ohne_innenmass"), None),
            (tx("schubladen.baum.einsaetze", n=sum(p.anzahl for p in s.einsaetze)), None),
            (tx("vorschaukarte.schublade.ort", ort=sb.PFEIL.join((s.ort, self.bestand.schrank_text(s.ort, s.schrank)))),
             None)]
        if s.tags:
            zeilen.append((tx("schubladen.baum.tags", tags=tx("befunde.trenner").join(s.tags)), None))
        grund = (self.treffer or {}).get(s.kennung, "")
        if grund:
            zeilen.append((grund, "akzent_text"))
        zeilen += [(w, "warnung") for w in self.hoehenwarnungen(s) + self.fehlende(s)]
        titel = (tx("schubladen.anzeige.schublade_bemerkung", nr=s.nummer, bemerkung=s.bemerkung.splitlines()[0])
                 if s.bemerkung else tx("schubladen.anzeige.schublade", nr=s.nummer))

        def bild(groesse):
            plan = sp.plan_fuer(s)
            if plan is None:
                return None
            return plan_bild(plan, groesse.width(), groesse.height(), pz.belegung(s, plan, self.groesse))
        return Vorschau(titel, zeilen, bild)

    def inhalt_klicken(self, zeile: int) -> None:
        """Wie ein Klick auf die Zeile der Inhaltsliste (für Tests)."""
        self._inhalt_geklickt(self.liste_inhalt.item(zeile))

    def _inhalt_geklickt(self, item: QListWidgetItem | None) -> None:
        if item is None or item.data(ROLLE_ART) != "einsatz":
            return
        kennung = item.data(ROLLE_KENNUNG)
        if self.name("einsatz", kennung) is None:
            self._melden(tx("schubladen.meldung.einsatz_weg", kennung=kennung))
            return
        self.einsatz_zeigen.emit(kennung)

    # Stückliste und Druckauftrag (S53, S54)

    def stueckliste(self, bett=None) -> st.Stueckliste | None:
        """Stückliste der Auswahl im Baum: eine Schublade, alle Schubladen eines Schranks oder eines Orts. Die Pläne
        kommen aus den Dateien. None ohne Auswahl."""
        item = self.baum.currentItem()
        if item is None:
            return None
        art = item.data(0, ROLLE_ART)
        titel = praefix = ""
        if art == "schublade":
            s = self.gewaehlt()
            schubladen = [s] if s is not None else []
        else:
            ort = item.data(0, ROLLE_ORT)
            schrank = item.data(0, ROLLE_SCHRANK) if art == "schrank" else None
            schubladen = self.bestand.schubladen_in(ort, schrank)
            titel, praefix = st.auswahl_titel(self.bestand, ort, schrank)
        if not schubladen:
            return None
        return st.erstellen([(s, None) for s in schubladen], bett or self.druckbett, self.einsaetze,
                            self.eintraege_quelle(), self.bestand, titel, praefix)

    def stueckliste_anzeigen(self) -> list[Path]:
        """Stückliste im Dialog; wählt man dort den Druckauftrag, wird er erstellt."""
        stl = self.stueckliste()
        if stl is None:
            self._melden(tx("schubladen.meldung.auswahl_fehlt"))
            return []
        if self.stueckliste_anzeige(stl):
            return self.druckauftrag_erstellen(stl)
        return []

    def druckauftrag_erstellen(self, stl: st.Stueckliste | None = None) -> list[Path]:
        """Ordner abfragen, dann Kacheln, Einsätze und Stückliste der Auswahl schreiben (S54)."""
        stl = stl or self.stueckliste()
        if stl is None:
            self._melden(tx("schubladen.meldung.auswahl_fehlt"))
            return []
        if st.schritte(stl) == 0:
            self._melden(tx("schubladen.meldung.nichts_zu_drucken", probleme=saetze(*stl.probleme)))
            return []
        antwort = gd.ausfuehren(self, stl, self.ablage.hauptordner if self.ablage is not None else None,
                                self.eintraege_quelle(), self.druckbett, self.druckauftrag_abfrage,
                                self._standard_drucker(), lambda b: self.stueckliste(b) or stl)
        if antwort is None:
            return []
        ordner, erg = antwort
        self._melden(erg.text(ordner))
        self.auftrag_ergebnis(ordner, erg)
        return erg.pfade

    def drucken(self, kennung: str | None = None):
        """„Drucken …“ (S79, S81): alle Kacheln der Grundplatte der Schublade als getrennte Objekte in eine 3MF,
        geschnitten für das Bett des gewählten Druckers. Liefert `drucken.Schnelldruck` oder None."""
        from . import kacheln as ka
        from .drucken import Druckteil
        s = self.bestand.finden(kennung) if kennung is not None else self.gewaehlt()
        if s is None:
            self._melden(tx("schubladen.meldung.schublade_waehlen"))
            return None
        plan = sp.plan_fuer(s)
        if plan is None:
            self._melden(tx("schubladen.meldung.kein_innenmass"))
            return None
        if self.druck_dienst is None:
            self._melden(tx("schubladen.meldung.drucken_nur_hauptfenster"))
            return None
        return self.druck_dienst.drucken([Druckteil(tx("schubladen.druckteil.grundplatte", praefix=ka.praefix(s)),
                                                    plan=plan)], self)

    def _standard_drucker(self):
        return self.optionen_quelle().standard_drucker if self.optionen_quelle else None

    # Melden und Verlauf

    def _melden(self, text: str) -> None:
        self.letzte_meldung = text
        self.meldung.emit(text)

    def _aendern(self, name: str, tun: Callable[[sb.Bestand], tuple | None], kennung=None,
                 vorher: tuple | None = None, filter_zuruecksetzen: bool = True) -> bool:
        """Aktion als ein Schritt: Ordner frisch lesen, `tun` ändert den Bestand im Speicher und liefert die Auswahl
        danach, geschrieben werden nur die geänderten Dateien. ValueError aus `tun` ist eine Meldung."""
        if self.ablage is None:
            return False
        vorher_auswahl = vorher or self._auswahl
        alt = sb.lesen(self.ordner)
        neu = alt.kopie()
        try:
            nachher_auswahl = tun(neu)
        except ValueError as fehler:
            self._melden(str(fehler))
            self.bestand = alt
            self._anzeigen()
            return False
        aenderung = sb.aenderung(self.ordner, alt, neu)
        if aenderung.leer:
            return False
        try:
            aenderung.anwenden()
        except OSError as fehler:
            self._melden(tx("schubladen.meldung.ging_nicht", name=name, fehler=fehler))
            self.laden()
            return False

        def schritt(wirkung, auswahl):
            def laeuft() -> None:
                try:
                    wirkung()
                except OSError as fehler:
                    self._schrittfehler = tx("schubladen.meldung.ging_nicht", name=name, fehler=fehler)
                self._auswahl = auswahl
                self.laden()
            return laeuft
        self.verlauf.merken(Schritt(name, schritt(aenderung.zuruecknehmen, vorher_auswahl),
                                    schritt(aenderung.anwenden, nachher_auswahl or vorher_auswahl), kennung))
        self.verlauf_geaendert.emit()
        self.bestand = neu
        self._anzeigen(nachher_auswahl, filter_zuruecksetzen)
        return True

    def rueckgaengig(self) -> Schritt | None:
        return self._schritt(self.verlauf.rueckgaengig, lambda name: tx("schubladen.meldung.rueckgaengig", name=name),
                             tx("schubladen.meldung.nichts_rueckgaengig"))

    def wiederholen(self) -> Schritt | None:
        return self._schritt(self.verlauf.wiederholen, lambda name: tx("schubladen.meldung.wiederholt", name=name),
                             tx("schubladen.meldung.nichts_wiederholen"))

    def _schritt(self, ausfuehren, meldung: Callable[[str], str], nichts: str) -> Schritt | None:
        self._schrittfehler = None
        schritt = ausfuehren()
        self.verlauf_geaendert.emit()
        if schritt is None:
            self._melden(nichts)
        else:
            self._melden(self._schrittfehler or meldung(schritt.name))
        return schritt

    # Aktionen auf Schubladen

    def neue_schublade(self, ort: str | None = None, schrank: int | None = None) -> str | None:
        """Neue Schublade. Ort und Schrank von der Auswahl (sonst der erste Ort, Schrank 1), die Nummer ist die
        nächste freie. Liefert die Kennung."""
        if ort is None:
            ort, schrank_auswahl = self._kontext()
            schrank = schrank if schrank is not None else schrank_auswahl
        if ort is None:
            orte = self.bestand.orte()
            ort = orte[0] if orte else tx("schubladen.vorgabe.ort")
        if schrank is None:
            schraenke = self.bestand.schraenke(ort)
            schrank = schraenke[0] if schraenke else 1
        neu: list[sb.Schublade] = []

        def tun(b: sb.Bestand):
            s = b.anlegen(sb.Schublade("", ort, schrank, b.naechste_nummer(ort, schrank)))
            neu.append(s)
            return ("schublade", s.kennung)
        if not self._aendern(tx("schubladen.schritt.neu"), tun):
            return None
        self._melden(tx("schubladen.meldung.angelegt", schublade=self.bestand.anzeige(neu[0])))
        return neu[0].kennung

    def duplizieren(self, kennung: str | None = None) -> str | None:
        """Gleicher Inhalt unter der nächsten freien Nummer im selben Schrank. Liefert die neue Kennung."""
        kennung = kennung or (self.gewaehlt().kennung if self.gewaehlt() else None)
        if kennung is None:
            return None
        neu: list[sb.Schublade] = []

        def tun(b: sb.Bestand):
            vorlage = b.finden(kennung)
            if vorlage is None:
                raise ValueError(tx("schubladen.fehler.gibt_es_nicht_mehr"))
            kopie = sb.Schublade.aus_json(vorlage.nach_json())
            kopie.kennung = ""
            kopie.nummer = b.naechste_nummer(vorlage.ort, vorlage.schrank)
            s = b.anlegen(kopie)
            neu.append(s)
            return ("schublade", s.kennung)
        if not self._aendern(tx("schubladen.schritt.duplizieren"), tun):
            return None
        self._melden(tx("schubladen.meldung.angelegt", schublade=self.bestand.anzeige(neu[0])))
        return neu[0].kennung

    def loeschen(self, kennung: str | None = None) -> bool:
        """Schublade löschen, ohne Folgen für Einsätze und Werkzeuge (S48). Der Schrank verschwindet mit seiner
        letzten Schublade."""
        kennung = kennung or (self.gewaehlt().kennung if self.gewaehlt() else None)
        if kennung is None:
            return False
        weg: list[str] = []

        def tun(b: sb.Bestand):
            s = b.finden(kennung)
            if s is None:
                raise ValueError(tx("schubladen.fehler.gibt_es_nicht_mehr"))
            weg.append(b.anzeige(s))
            b.entfernen(kennung)
            if b.schubladen_in(s.ort, s.schrank):
                return ("schrank", sb.ort_schluessel(s.ort), s.schrank)
            if b.schubladen_in(s.ort):
                return ("ort", sb.ort_schluessel(s.ort))
            return ("leer",)
        if not self._aendern(tx("schubladen.schritt.loeschen"), tun, vorher=("schublade", kennung)):
            return False
        self._melden(tx("schubladen.meldung.geloescht", schublade=weg[0]))
        return True

    def _schublade_aendern(self, name: str, kennung: str, aendern: Callable[[sb.Schublade], None],
                           schritt_kennung=None, filter_zuruecksetzen: bool = True) -> bool:
        def tun(b: sb.Bestand):
            s = b.finden(kennung)
            if s is None:
                raise ValueError(tx("schubladen.fehler.gibt_es_nicht_mehr"))
            s = sb.Schublade.aus_json(s.nach_json())
            aendern(s)
            b.ersetzen(s)
            return ("schublade", kennung)
        return self._aendern(name, tun, schritt_kennung, filter_zuruecksetzen=filter_zuruecksetzen)

    def platz_setzen(self, kennung: str, ort: str, schrank: int, nummer: int) -> bool:
        """Ort, Schrank und Nummer einer Schublade; ein besetzter Platz wird abgelehnt und nennt die vorhandene."""
        def aendern(s: sb.Schublade) -> None:
            s.ort, s.schrank, s.nummer = ort, schrank, nummer
        if self._schublade_aendern(tx("schubladen.schritt.platz"), kennung, aendern):
            self._melden(tx("schubladen.meldung.platz", schublade=self.bestand.anzeige(self.bestand.finden(kennung))))
            return True
        return False

    def bemerkung_setzen(self, kennung: str, text: str) -> bool:
        def aendern(s: sb.Schublade) -> None:
            s.bemerkung = text.strip()
        return self._schublade_aendern(tx("schubladen.schritt.bemerkung"), kennung, aendern)

    def tags_setzen(self, kennung: str, tags) -> bool:
        """Tags der Schublade ersetzen (Block 104, bereinigt wie bei den Werkzeugen); ein Schritt im Verlauf."""
        neu = tags_bereinigen(tags)

        def aendern(s: sb.Schublade) -> None:
            s.tags = list(neu)
        if self._schublade_aendern(tx("schubladen.schritt.tags"), kennung, aendern, filter_zuruecksetzen=False):
            self._melden(tx("schubladen.meldung.tags", tags=tx("befunde.trenner").join(neu)) if neu
                         else tx("schubladen.meldung.tags_keine"))
            return True
        return False

    def innenmass_setzen(self, kennung: str, breite: float | None, tiefe: float | None,
                         hoehe: float | None) -> bool:
        """Innenmaß in mm; 0 oder None heißt leer."""
        def aendern(s: sb.Schublade) -> None:
            s.innenmass = sb.Innenmass(*(w if w else None for w in (breite, tiefe, hoehe)))
        return self._schublade_aendern(tx("schubladen.schritt.innenmass"), kennung, aendern)

    # Orte und Schränke

    def ort_umbenennen(self, alt: str, neu: str) -> bool:
        """Alle Schubladen eines Orts in einem Schritt."""
        anzahl: list[int] = []

        def tun(b: sb.Bestand):
            anzahl.append(b.ort_umbenennen(alt, neu))
            return ("ort", sb.ort_schluessel(neu))
        if self._aendern(tx("schubladen.schritt.ort_umbenennen"), tun):
            self._melden(tx("schubladen.meldung.ort_umbenannt", ort=sb.ort_bereinigen(neu), n=anzahl[0]))
            return True
        return False

    def schrank_verschieben(self, ort: str, schrank: int, neuer_ort: str, neue_nummer: int) -> bool:
        """Schrank umnummerieren oder an einen anderen Ort stellen, alle Schubladen darin in einem Schritt."""
        def tun(b: sb.Bestand):
            b.schrank_verschieben(ort, schrank, neuer_ort, neue_nummer)
            return ("schrank", sb.ort_schluessel(neuer_ort), neue_nummer)
        if self._aendern(tx("schubladen.schritt.schrank_umnummerieren"), tun):
            self._melden(tx("schubladen.meldung.schrank_verschoben", ort=sb.ort_bereinigen(neuer_ort), nr=neue_nummer))
            return True
        return False

    def schrank_bemerkung_setzen(self, ort: str, schrank: int, text: str) -> bool:
        def tun(b: sb.Bestand):
            b.schrank_bemerkung_setzen(ort, schrank, text)
            return ("schrank", sb.ort_schluessel(ort), schrank)
        return self._aendern(tx("schubladen.schritt.schrankbemerkung"), tun)

    # Felder fertig

    def _ortsname_fertig(self) -> None:
        item = self.baum.currentItem()
        if self._sperre or item is None or item.data(0, ROLLE_ART) != "ort":
            return
        alt, neu = item.data(0, ROLLE_ORT), sb.ort_bereinigen(self.feld_ortsname.text())
        if neu == alt:
            return
        if not self.ort_umbenennen(alt, neu):
            self.feld_ortsname.setText(alt)

    def _schrank_fertig(self) -> None:
        item = self.baum.currentItem()
        if self._sperre or item is None or item.data(0, ROLLE_ART) != "schrank":
            return
        ort, nr = item.data(0, ROLLE_ORT), item.data(0, ROLLE_SCHRANK)
        neuer_ort, neue_nr = sb.ort_bereinigen(self.schrank_ort.text()), self.schrank_nummer.value()
        if sb.ort_schluessel(neuer_ort) == sb.ort_schluessel(ort) and neue_nr == nr:
            return
        if not self.schrank_verschieben(ort, nr, neuer_ort, neue_nr):
            self._detail_fuellen()

    def _schrankbemerkung_fertig(self) -> None:
        item = self.baum.currentItem()
        if self._sperre or item is None or item.data(0, ROLLE_ART) != "schrank":
            return
        self.schrank_bemerkung_setzen(item.data(0, ROLLE_ORT), item.data(0, ROLLE_SCHRANK),
                                      self.schrank_bemerkung.text())

    def _platz_fertig(self) -> None:
        s = self.gewaehlt()
        if self._sperre or s is None:
            return
        ort = sb.ort_bereinigen(self.feld_ort.text())
        schrank, nummer = self.feld_schrank.value(), self.feld_nummer.value()
        if ort == s.ort and schrank == s.schrank and nummer == s.nummer:
            return
        if not self.platz_setzen(s.kennung, ort, schrank, nummer):
            self._detail_fuellen()

    def _tags_fertig(self, tags: list) -> None:
        s = self.gewaehlt()
        if not self._sperre and s is not None:
            self.tags_setzen(s.kennung, tags)

    def _bemerkung_fertig(self) -> None:
        s = self.gewaehlt()
        if not self._sperre and s is not None and self.feld_bemerkung.toPlainText().strip() != s.bemerkung:
            self.bemerkung_setzen(s.kennung, self.feld_bemerkung.toPlainText())

    def _mass_fertig(self) -> None:
        s = self.gewaehlt()
        if self._sperre or s is None:
            return
        werte = [self.felder_mass[k].value() or None for k in ("breite", "tiefe", "hoehe")]
        if werte != [s.innenmass.breite, s.innenmass.tiefe, s.innenmass.hoehe]:
            self.innenmass_setzen(s.kennung, *werte)

    def fokus(self) -> None:
        self.baum.setFocus()
