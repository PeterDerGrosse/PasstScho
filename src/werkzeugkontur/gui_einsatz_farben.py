# SPDX-License-Identifier: GPL-3.0-or-later
"""Gruppe „Farben“ im Reiter „Einsatz“ (Block 140 Spur C): gebündelte Übersicht über alles, was in Filament 2 kommt.

Die Gruppe hat keine eigenen Daten. Sie spiegelt die vorhandenen Stellen und schreibt über deren Wege zurück:

- Farbiger Boden, Farbschicht und Spiel: Quelle sind die Felder der Gruppe „Taschen“ (`auswahl_farbboden`,
  `feld_farbschicht`, `feld_spiel`). Eine Änderung hier setzt sie still und meldet über `_farbboden_melden` an das
  Hauptfenster (Optionen, kein Verlaufsschritt); `_farbboden_sperren` gleicht danach in die Kopie zurück
  (`farbboden_abgleichen`). Das deckt auch Optionen und Druckerwechsel ab.
- Schrift und Codes: Ausführung, „in zweiter Farbe“ und „Label separat“ setzen über `_feld` wie die Gruppe
  „Beschriftung“ (dieselben Verlaufsschritte); gefüllt wird aus `_schriftfelder_fuellen` (`schrift_fuellen`).
- Formen: „alle an“ / „alle aus“ setzen „Farbiger Boden“ aller vertiefenden Formen in einem Schritt, gesperrt wie das
  Kästchen der Form (`_form_farbig_sperrgrund`). Zähler und Kurzfassung kommen aus `_kurzfassungen_setzen`.

Die Ansicht (`gui_einsatz.EinsatzAnsicht`) wird übergeben; das Modul importiert `gui_einsatz` nicht."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget

from . import einsatzmodell as em
from . import stil
from .bausteine import FarbbodenAuswahl
from .drucken import FARBE_ZWEITE_HEX
from .netzdatei import FARBE_GRUND
from .sprache import tx

GROESSE_FLAECHE = 14           # Kantenlänge der Farbfläche in px


def farbe_filament(nummer: int) -> QColor:
    """Anzeigefarbe von Filament 1 (Grundkörper, grau wie in der 3MF) oder 2 (zweite Farbe, orange)."""
    if nummer == 1:
        return QColor.fromRgbF(*FARBE_GRUND)
    return QColor(FARBE_ZWEITE_HEX)


class FarbFlaeche(QWidget):
    """Kleine Farbfläche eines Filaments. Die Füllung ist die Farbe des Filaments und gilt in beiden Farbmodi, der Rand
    kommt beim Zeichnen aus dem Token „rahmen_feld“ und folgt so dem Modus."""

    def __init__(self, nummer: int) -> None:
        super().__init__()
        self.nummer = nummer
        self.setFixedSize(GROESSE_FLAECHE, GROESSE_FLAECHE)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(GROESSE_FLAECHE, GROESSE_FLAECHE)

    def paintEvent(self, _ereignis) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(stil.farbe("rahmen_feld"), 1))
        p.setBrush(farbe_filament(self.nummer))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 3, 3)
        p.end()


def _still(*widgets):
    """Signale der Widgets für die Dauer eines with-Blocks sperren."""
    class _Block:
        def __enter__(self):
            for w in widgets:
                w.blockSignals(True)

        def __exit__(self, *_a):
            for w in widgets:
                w.blockSignals(False)
    return _Block()


def formen_vertiefend(einsatz: em.Einsatz, formen_liste) -> list[em.Form]:
    """Formen, die einen farbigen Boden haben können: alle vertiefenden Formen des Einsatzes (frei, im Fach, an einem
    Werkzeug, auch aus einem Raster). Sockel (erhöhend) zählen nicht. Grundlage ist die aufgelöste Liste der Ansicht,
    Formen an fehlenden Werkzeugen fallen wie dort weg."""
    return [f.form for f in formen_liste if not f.form.erhoehend]


class FarbenBereich(QWidget):
    """Inhalt der Gruppe „Farben“. `ansicht`: die EinsatzAnsicht mit `_raster`, `_zeile`, `_zahlfeld`, `_feld`,
    `_aendern` und den Originalfeldern der Gruppen „Taschen“ und „Beschriftung“ (die dürfen erst später entstehen)."""

    def __init__(self, ansicht) -> None:
        super().__init__()
        self.ansicht = ansicht
        self.gruppe = None                       # setzt die Ansicht nach dem Einhängen (Kurzfassung)
        a = ansicht
        r = a._raster()
        r.setContentsMargins(0, 0, 0, 0)
        self.setLayout(r)

        # Filamente: nur Anzeige
        self.flaechen = {}
        self.labels_filament = {}
        zeile = 0
        for nummer, text in ((1, tx("einsatz.farben.grundkoerper")), (2, tx("einsatz.farben.zweite_farbe"))):
            flaeche = self.flaechen[nummer] = FarbFlaeche(nummer)
            name = QLabel(text)
            name.setProperty("rolle", "wert")
            box = QHBoxLayout()
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(8)
            box.addWidget(flaeche, 0, Qt.AlignVCenter)
            box.addWidget(name, 1)
            label = QLabel(tx("einsatz.farben.filament", nummer=nummer))
            label.setObjectName("feldlabel")
            r.addWidget(label, zeile, 0)
            r.addLayout(box, zeile, 1)
            self.labels_filament[nummer] = (label, flaeche, name)
            zeile += 1

        # Drucker: zweifarbig oder einfarbig mit Namen, Link in die Optionen (Seite „Drucker“)
        self.label_drucker = QLabel("")             # lange Druckernamen brechen um statt zu kürzen
        self.label_drucker.setProperty("rolle", "wert")
        self.label_drucker.setWordWrap(True)
        self.label_drucker.setAccessibleName(tx("einsatz.farben.drucker"))
        self.label_drucker_titel = a._zeile(r, zeile, tx("einsatz.farben.drucker"), self.label_drucker)
        self.knopf_drucker = QPushButton(tx("einsatz.farben.drucker_optionen"))
        self.knopf_drucker.setProperty("rolle", "link")
        self.knopf_drucker.setToolTip(tx("einsatz.farben.drucker_optionen_tipp"))
        self.knopf_drucker.clicked.connect(lambda: a.optionen_gewuenscht.emit("drucker"))
        r.addWidget(self.knopf_drucker, zeile + 1, 1, Qt.AlignLeft)
        zeile += 2

        # Farbiger Boden: zweite Instanz, Quelle sind die Felder der Gruppe „Taschen“
        self.auswahl_farbboden = FarbbodenAuswahl()
        self.auswahl_farbboden.gewaehlt.connect(self._farbboden_gewaehlt)
        self.feld_farbschicht = a._zahlfeld(tx("einsatz.eigenschaften.dicke_farbschicht"), em.FARBSCHICHT_MIN_MM,
                                            em.FARBSCHICHT_MAX_MM, 0.1)
        self.feld_farbschicht.setValue(em.FARBSCHICHT_MM)
        self.feld_farbschicht.valueChanged.connect(lambda v: self._zahl_geaendert("feld_farbschicht", v))
        self.feld_spiel = a._zahlfeld(tx("einsatz.farbboden.spiel_zugang"), em.EINLAGE_SPIEL_MIN_MM,
                                      em.EINLAGE_SPIEL_MAX_MM, 0.05, stellen=2)
        self.feld_spiel.setValue(em.EINLAGE_SPIEL_MM)
        self.feld_spiel.valueChanged.connect(lambda v: self._zahl_geaendert("feld_spiel", v))
        self.label_farbboden = a._zeile(r, zeile, tx("einsatz.farbboden.titel"), self.auswahl_farbboden)
        r.addWidget(self.auswahl_farbboden.warnung, zeile + 1, 1)
        # Dicke und Spiel nur im Expertenmodus (Block 144), wie in der Gruppe „Taschen“. „● angepasst“ zeigt nur
        # „Taschen“, damit die Hinweiszeile jeden Wert einmal nennt
        self.label_farbschicht = a._zeile_experte(r, zeile + 2, tx("einsatz.farbboden.dicke"), self.feld_farbschicht)
        self.label_spiel = a._zeile_experte(r, zeile + 3, tx("einsatz.farbboden.spiel"), self.feld_spiel)
        zeile += 4

        # Schrift und Codes: dieselben Setter wie die Gruppe „Beschriftung“
        self.auswahl_schrift = QComboBox()
        self.auswahl_schrift.setAccessibleName(tx("einsatz.schriftbereich.ausfuehrung_schrift"))
        self.auswahl_schrift.addItem(tx("einsatz.schriftbereich.vertieft"), em.SCHRIFT_VERTIEFT)
        self.auswahl_schrift.addItem(tx("einsatz.schriftbereich.zweifarbig_gefuellt_buendig"), em.SCHRIFT_ZWEIFARBIG)
        self.auswahl_schrift.addItem(tx("einsatz.schriftbereich.erhaben"), em.SCHRIFT_ERHABEN)
        self.auswahl_schrift.setToolTip(tx("einsatz.schriftbereich.gilt_alle_texte_codes_tipp"))
        self.auswahl_schrift.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.auswahl_schrift.setMinimumContentsLength(8)
        self.auswahl_schrift.activated.connect(
            lambda _i: a._feld("schrift", str(self.auswahl_schrift.currentData())))
        self.label_schrift = a._zeile(r, zeile, tx("einsatz.farben.schrift"), self.auswahl_schrift)
        self.schalter_schrift_farbig = QCheckBox(tx("einsatz.schriftbereich.zweiter_farbe"))
        self.schalter_schrift_farbig.setAccessibleName(tx("einsatz.schriftbereich.erhabene_schrift_zweiter_farbe"))
        self.schalter_schrift_farbig.setToolTip(tx("einsatz.schriftbereich.erhabene_schrift_codes_eigener_tipp"))
        self.schalter_schrift_farbig.toggled.connect(lambda an: a._feld("schrift_farbig", bool(an)))
        r.addWidget(self.schalter_schrift_farbig, zeile + 1, 1)
        self.schalter_label_separat = QCheckBox(tx("einsatz.schriftbereich.label_separat"))
        self.schalter_label_separat.setAccessibleName(tx("einsatz.schriftbereich.label_separat_zugang"))
        self.schalter_label_separat.setToolTip(tx("einsatz.schriftbereich.label_separat_tipp"))
        self.schalter_label_separat.toggled.connect(lambda an: a._feld("label_separat", bool(an)))
        r.addWidget(self.schalter_label_separat, zeile + 2, 1)
        zeile += 3

        # Formen mit farbigem Boden
        self.label_formen = QLabel("")
        self.label_formen.setProperty("rolle", "wert")
        self.label_formen.setWordWrap(True)
        self.label_formen.setAccessibleName(tx("einsatz.farben.formen"))
        self.label_formen_titel = a._zeile(r, zeile, tx("einsatz.farben.formen"), self.label_formen)
        self.knopf_alle_an = QPushButton(tx("einsatz.farben.alle_an"))
        self.knopf_alle_aus = QPushButton(tx("einsatz.farben.alle_aus"))
        self.knopf_alle_an.clicked.connect(lambda: self.formen_alle_setzen(True))
        self.knopf_alle_aus.clicked.connect(lambda: self.formen_alle_setzen(False))
        knoepfe = QHBoxLayout()
        knoepfe.setContentsMargins(0, 0, 0, 0)
        knoepfe.setSpacing(8)
        knoepfe.addWidget(self.knopf_alle_an)
        knoepfe.addWidget(self.knopf_alle_aus)
        knoepfe.addStretch(1)
        r.addLayout(knoepfe, zeile + 1, 1)

    # Hilfe-Karten

    def hilfe_anmelden(self, h) -> None:
        """Karte „farben“ über Filamenten und Drucker; die Kopien bekommen die Karten ihrer Originale."""
        f1, f2 = self.labels_filament[1], self.labels_filament[2]
        h.anmelden("farben", *f1, *f2, self.label_drucker_titel, self.label_drucker)
        h.anmelden("zweifarbig", self.label_farbboden, self.auswahl_farbboden, self.label_farbschicht,
                   self.feld_farbschicht)
        h.anmelden("spiel", self.label_spiel, self.feld_spiel)
        h.anmelden("label_separat", self.schalter_label_separat)

    # Farbiger Boden

    def _farbboden_gewaehlt(self, art: str) -> None:
        self.ansicht.auswahl_farbboden.art_setzen(art)
        self.ansicht._farbboden_melden()

    def _zahl_geaendert(self, name: str, wert: float) -> None:
        original = getattr(self.ansicht, name)
        with _still(original):
            original.setValue(float(wert))
        self.ansicht._farbboden_melden()

    def farbboden_abgleichen(self, dicke_frei: bool, spiel_frei: bool) -> None:
        """Stufe, Dicke, Spiel und Tooltips aus den Feldern der Gruppe „Taschen“ still übernehmen, dazu die Zeile
        Drucker. `dicke_frei`, `spiel_frei`: Freigabe von Farbschicht und Spiel, wie `_farbboden_sperren` sie
        bestimmt. Läuft am Ende von `_farbboden_sperren`, also auch beim Aufbau und bei jedem Druckerwechsel."""
        a = self.ansicht
        k, dicke, spiel = self.auswahl_farbboden, self.feld_farbschicht, self.feld_spiel
        with _still(k, dicke, spiel):
            k.drucker_setzen(a.drucker.zweifarbig, tx("einsatz.farbboden_sperren.druckt_einfarbig_kurz",
                                                      name=a.drucker.anzeige))
            k.art_setzen(a.auswahl_farbboden.art())
            k.setToolTip(a.auswahl_farbboden.toolTip())
            for kopie, original, frei in ((dicke, a.feld_farbschicht, dicke_frei), (spiel, a.feld_spiel, spiel_frei)):
                kopie.setValue(original.value())
                kopie.setEnabled(bool(frei))
                kopie.setToolTip(original.toolTip())
        self.label_drucker.setText(tx("einsatz.farben.drucker_zweifarbig" if a.drucker.zweifarbig
                                      else "einsatz.farben.drucker_einfarbig", name=a.drucker.anzeige))

    # Schrift und Codes

    def schrift_fuellen(self) -> None:
        """Ausführung samt Sperre und Grund am Eintrag „zweifarbig gefüllt“, „in zweiter Farbe“ (nur bei erhaben) und
        „Label separat“ wie in der Gruppe „Beschriftung“. Läuft am Ende von `_schriftfelder_fuellen`."""
        a, e = self.ansicht, self.ansicht.einsatz
        with _still(self.auswahl_schrift, self.schalter_schrift_farbig, self.schalter_label_separat):
            self.auswahl_schrift.setCurrentIndex(a.auswahl_schrift.currentIndex())
            quelle, ziel = a.auswahl_schrift.model(), self.auswahl_schrift.model()
            for i in range(self.auswahl_schrift.count()):
                ziel.item(i).setEnabled(quelle.item(i).isEnabled())
                ziel.item(i).setToolTip(quelle.item(i).toolTip())
            self.schalter_schrift_farbig.setChecked(e.schrift_farbig)
            self.schalter_schrift_farbig.setVisible(e.erhaben)
            self.schalter_label_separat.setChecked(e.label_separat)

    # Formen

    def _formen(self) -> list[em.Form]:
        return formen_vertiefend(self.ansicht.einsatz, getattr(self.ansicht, "formen_liste", []))

    def formen_zaehlen(self) -> tuple[int, int]:
        """(x, y): x vertiefende Formen mit farbigem Boden von y vertiefenden Formen."""
        formen = self._formen()
        return sum(1 for f in formen if f.farbiger_boden), len(formen)

    def formen_sperrgrund(self, an: bool) -> str | None:
        """Grund, aus dem „alle an“ bzw. „alle aus“ gerade nichts tun kann, sonst None."""
        x, y = self.formen_zaehlen()
        if not y:
            return tx("einsatz.farben.keine_formen_tipp")
        a = self.ansicht
        grund = a._form_farbig_sperrgrund()
        if grund is not None:
            # einfarbiger Drucker: derselbe Grund wie an der Form; sonst ist der Farbboden aus, einschalten geht oben
            return grund if not a.drucker.zweifarbig else tx("einsatz.farben.boden_aus_tipp")
        if an and x == y:
            return tx("einsatz.farben.schon_alle_an_tipp")
        if not an and x == 0:
            return tx("einsatz.farben.keine_an_tipp")
        return None

    def formen_alle_setzen(self, an: bool) -> bool:
        """„Farbiger Boden“ aller vertiefenden Formen des Einsatzes an oder aus (auch im Fach und an fehlenden
        Werkzeugen), ein Schritt im Verlauf über `formen_farbig_setzen`. Gesperrt wie das Kästchen der Form
        (einfarbiger Drucker, Farbboden aus); Sockel bleiben, wie sie sind."""
        if self.formen_sperrgrund(an) is not None:
            return False
        return self.ansicht.formen_farbig_setzen(
            None, an, tx("einsatz.farben.schritt_alle_an" if an else "einsatz.farben.schritt_alle_aus"))

    def _formen_fuellen(self) -> None:
        x, y = self.formen_zaehlen()
        self.label_formen.setText(tx("einsatz.farben.formen_anzahl", x=x, y=y) if y
                                  else tx("einsatz.farben.formen_keine"))
        sockel = sum(1 for f in getattr(self.ansicht, "formen_liste", []) if f.form.erhoehend)
        self.label_formen.setToolTip(tx("einsatz.formbereich.farbiger_boden_sockel_tipp") if sockel else "")
        for knopf, an, tipp in ((self.knopf_alle_an, True, "einsatz.farben.alle_an_tipp"),
                                (self.knopf_alle_aus, False, "einsatz.farben.alle_aus_tipp")):
            grund = self.formen_sperrgrund(an)
            knopf.setEnabled(grund is None)
            knopf.setToolTip(grund or tx(tipp))

    # Kurzfassung

    def kurzfassung(self) -> str:
        """Kurzfassung im Kopf der Gruppe, etwa „Boden: als Einlage · Schrift: erhaben, Farbe 2 · 3 Formen farbig“; bei
        einfarbigem Drucker vorne „einfarbig“. Der Boden ist die wirksame Stufe des Einsatzes."""
        a, e = self.ansicht, self.ansicht.einsatz
        teile = [] if a.drucker.zweifarbig else [tx("einsatz.farben.kurz_einfarbig")]
        boden = {em.BODEN_AUS: "einsatz.farbboden.aus", em.BODEN_ZWEIFARBIG: "einsatz.farbboden.zweifarbig",
                 em.BODEN_EINLAGE: "einsatz.farbboden.einlage"}[e.bodenart]
        teile.append(tx("einsatz.farben.kurz_boden", art=tx(boden)))
        schrift = [tx({em.SCHRIFT_VERTIEFT: "einsatz.farben.kurz_vertieft",
                       em.SCHRIFT_ZWEIFARBIG: "einsatz.farben.kurz_gefuellt",
                       em.SCHRIFT_ERHABEN: "einsatz.farben.kurz_erhaben"}.get(e.schrift, "einsatz.farben.kurz_vertieft"))]
        if e.erhaben and e.schrift_farbig:
            schrift.append(tx("einsatz.farben.kurz_farbe_2"))
        if e.label_separat:
            schrift.append(tx("einsatz.farben.kurz_label"))
        teile.append(tx("einsatz.farben.kurz_schrift", art=", ".join(schrift)))
        x, _y = self.formen_zaehlen()
        if x and a._form_farbig_sperrgrund() is None:
            teile.append(tx("einsatz.farben.kurz_formen", n=x))
        return " · ".join(teile)

    def aktualisieren(self) -> None:
        """Zähler der Formen, Sperren der Knöpfe und Kurzfassung; läuft aus `_kurzfassungen_setzen`."""
        self._formen_fuellen()
        if self.gruppe is not None:
            self.gruppe.kurz_setzen(self.kurzfassung())
