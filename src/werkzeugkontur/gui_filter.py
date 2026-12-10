# SPDX-License-Identifier: GPL-3.0-or-later
"""Filterknopf mit Klappfeld neben dem Suchfeld der Bibliothekslisten (Lastenheft der Suite S98, Block 130).

`FilterKnopf` zeigt „Filter“ oder „Filter (n)“ mit der Zahl der aktiven Filter. Ein Klick öffnet das Klappfeld
(`FilterFeld`, ein Popup im Stil der Karten) mit den Feldern seiner Art (`filter.KRITERIEN`). Jede Änderung wirkt
sofort: Der Knopf ändert seinen `zustand` (ein `filter.Filterzustand`) und sendet `geaendert`. „Zurücksetzen“ hebt
alle Filter auf. Der Zustand lebt im Knopf, also je Liste bis zum Programmende.

Die Werte der Auswahlfelder (Kategorien, Hersteller, Tags, Schränke) setzt der Besitzer aus seinen Daten über
`werte_setzen`, jedes Mal bevor er die Liste füllt. Ein gewählter Wert, den es nicht mehr gibt, fällt dabei aus dem
Zustand (sonst blendete ein unsichtbarer Filter alles aus). Das Ergebnis („3 von 12 Werkzeuge“) meldet der Besitzer
mit `ergebnis_setzen`; es steht unten im Klappfeld.

Für Tests und Sprünge: `setzen(**kriterien)` setzt Kriterien wie ein Klick im Feld (mit Signal),
`zuruecksetzen(melden=False)` hebt still alles auf.
"""

from __future__ import annotations

import time

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QSizePolicy, QSpinBox, QStyle,
                               QStyledItemDelegate, QStyleOptionViewItem,
                               QVBoxLayout, QWidget)

from . import filter as fl
from .bausteine import Segmente
from .bibliothek import tag_schluessel
from .sprache import tx
from .stil import farbe

# Werte des Umschalters „Bauart“ (Block 146) in der Reihenfolge der Segmente: Alle, Gridfinity, Flach
BAUART_WERTE = (None, fl.BAUART_GRIDFINITY, fl.BAUART_FLACH)
FELD_BREITE = 320                   # Klappfeld; die Listen links sind nur 232 px breit, das Feld steht darüber
TAGS_ZEILEN = 6                     # so viele Tags zeigt die Liste ohne Rollen


def knopf_text(n: int) -> str:
    return tx("allgemein.filter.knopf_n", n=n) if n else tx("allgemein.filter.knopf")


def _gleich(a, b) -> bool:
    """Wert eines Auswahlfelds gleich dem im Zustand? Texte (Hersteller) ohne Groß- und Kleinschreibung."""
    if isinstance(a, str) and isinstance(b, str):
        return a.casefold() == b.casefold()
    return a == b


def _css(name: str) -> str:
    c = farbe(name)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})"


class FilterFeld(QFrame):
    """Das Klappfeld: Kopf mit „Zurücksetzen“, die Felder der Art und unten das Ergebnis."""

    def __init__(self, knopf: FilterKnopf) -> None:
        super().__init__(knopf, Qt.Popup)
        self.knopf = knopf
        art = knopf.zustand.art
        self.setObjectName("filterfeld")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(FELD_BREITE)
        self.zu_seit = 0.0                       # Zeitpunkt des letzten Schließens (Klick auf den Knopf schließt nur)
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(14, 12, 14, 12)
        spalte.setSpacing(8)
        kopf = QHBoxLayout()
        titel = QLabel(tx("allgemein.filter.titel"))
        titel.setProperty("rolle", "ueberschrift")
        kopf.addWidget(titel, 1)
        self.knopf_zuruecksetzen = QPushButton(tx("allgemein.filter.zuruecksetzen"))
        self.knopf_zuruecksetzen.setProperty("rolle", "ghost")
        self.knopf_zuruecksetzen.setToolTip(tx("allgemein.filter.zuruecksetzen_tipp"))
        self.knopf_zuruecksetzen.clicked.connect(lambda: knopf.zuruecksetzen())
        kopf.addWidget(self.knopf_zuruecksetzen)
        spalte.addLayout(kopf)

        # Raster: Auswahlfelder mit Beschriftung links, Bereiche mit Beschriftung darüber, Kästchen über die Breite
        form = QGridLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)
        self.form = form

        def links(text, widget: QWidget) -> None:
            r = form.rowCount()
            label = text if isinstance(text, QLabel) else QLabel(text)
            form.addWidget(label, r, 0, Qt.AlignLeft | Qt.AlignTop)
            form.addWidget(widget, r, 1)

        def breit(widget: QWidget) -> None:
            form.addWidget(widget, form.rowCount(), 0, 1, 2)
        self.felder: dict[str, QWidget] = {}
        self._bereich_zeilen: dict[str, tuple[QWidget, QWidget]] = {}      # Beschriftung und Felder je Bereich
        kriterien = fl.KRITERIEN[art]
        for k in kriterien:
            if k == "bauart":                       # Block 146: Alle | Gridfinity | Flach über die ganze Breite
                feld = Segmente([tx("allgemein.filter.alle"), tx("allgemein.filter.bauart_gridfinity"),
                                 tx("allgemein.filter.bauart_flach")])
                feld.setObjectName("filterbauart")
                feld.setAccessibleName(tx("allgemein.filter.bauart"))
                feld.setToolTip(tx("allgemein.filter.bauart_tipp"))
                feld.gewaehlt.connect(lambda _i: self._aus_feld("bauart"))
                label = QLabel(tx("allgemein.filter.bauart"))
                label.setToolTip(tx("allgemein.filter.bauart_tipp"))
                breit(label)
                breit(feld)
            elif k in ("kategorie", "hersteller", "schrank", "faecher"):
                feld = QComboBox()
                feld.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                feld.setMinimumContentsLength(8)
                feld.setAccessibleName(tx(f"allgemein.filter.{k}"))
                if k == "faecher":
                    for text, wert in ((tx("allgemein.filter.faecher_egal"), None),
                                       (tx("allgemein.filter.faecher_ja"), True),
                                       (tx("allgemein.filter.faecher_nein"), False)):
                        feld.addItem(text, wert)
                    feld.setToolTip(tx("allgemein.filter.faecher_tipp"))
                else:
                    feld.addItem(tx("allgemein.filter.alle"), None)
                feld.currentIndexChanged.connect(lambda _i, k=k: self._aus_feld(k))
                links(tx(f"allgemein.filter.{k}"), feld)
            elif k == "tags":
                feld = QListWidget()
                feld.setObjectName("filtertags")
                feld.setAccessibleName(tx("allgemein.filter.tags"))
                feld.setToolTip(tx("allgemein.filter.tags_tipp"))
                feld.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
                feld.itemChanged.connect(lambda _item: self._aus_feld("tags"))
                self.label_keine_tags = QLabel(tx("allgemein.filter.keine_tags"))
                self.label_keine_tags.setProperty("rolle", "gedaempft")
                behaelter = QWidget()
                z = QVBoxLayout(behaelter)
                z.setContentsMargins(0, 0, 0, 0)
                z.addWidget(feld)
                z.addWidget(self.label_keine_tags)
                links(tx("allgemein.filter.tags"), behaelter)
            elif k in ("laenge", "breite", "groesse", "hoehe"):
                von, bis = self._bereich(k, art)
                zeile = QWidget()
                z = QHBoxLayout(zeile)
                z.setContentsMargins(0, 0, 0, 0)
                z.setSpacing(6)
                z.addWidget(von, 1)
                strich = QLabel("–")
                z.addWidget(strich)
                z.addWidget(bis, 1)
                feld = (von, bis)
                name = tx(f"allgemein.filter.{k}_einsatz" if k == "hoehe" else f"allgemein.filter.{k}")
                label = QLabel(name)
                label.setToolTip(tx(f"allgemein.filter.{k}_tipp"))
                breit(label)
                breit(zeile)
                self._bereich_zeilen[k] = (label, zeile)
            else:                                   # Kästchen
                text = (tx(f"allgemein.filter.nur_unbenutzt_{art}") if k == "nur_unbenutzt"
                        else tx(f"allgemein.filter.{k}"))
                feld = QCheckBox(text)
                feld.toggled.connect(lambda _an, k=k: self._aus_feld(k))
                breit(feld)
            self.felder[k] = feld
        spalte.addLayout(form)
        self.label_ergebnis = QLabel("")
        self.label_ergebnis.setProperty("rolle", "gedaempft")
        self.label_ergebnis.setWordWrap(True)
        spalte.addWidget(self.label_ergebnis)
        self._sperre = False
        self.farben_neu()

    def _bereich(self, k: str, art: str) -> tuple:
        """Von- und Bis-Feld: mm mit einer Stelle oder ganze Einheiten; der kleinste Wert heißt „–“ (offen)."""
        felder = []
        for seite in ("von", "bis"):
            if k in ("laenge", "breite"):
                f = QDoubleSpinBox()
                f.setDecimals(1)
                f.setRange(0, 2000)
                f.setSingleStep(5)
                f.setSuffix(" mm")
            else:
                f = QSpinBox()
                f.setRange(0, 40 if k == "hoehe" else 20)
            f.setSpecialValueText("–")
            f.setKeyboardTracking(False)
            f.setAccessibleName(tx(f"allgemein.filter.{seite}_zugang",
                                   name=tx(f"allgemein.filter.{k}_einsatz" if k == "hoehe" else f"allgemein.filter.{k}")))
            f.setToolTip(tx(f"allgemein.filter.{seite}_tipp"))
            f.valueChanged.connect(lambda _w, k=k: self._aus_feld(k))
            felder.append(f)
        return tuple(felder)

    # Zustand <-> Felder

    def _aus_feld(self, k: str) -> None:
        if self._sperre:
            return
        z = self.knopf.zustand
        feld = self.felder[k]
        if isinstance(feld, Segmente):
            setattr(z, k, BAUART_WERTE[max(0, feld.index())])
            self._sperren()
        elif isinstance(feld, QComboBox):
            setattr(z, k, feld.currentData())
        elif isinstance(feld, QListWidget):
            z.tags = [feld.item(i).data(Qt.UserRole) for i in range(feld.count())
                      if feld.item(i).checkState() == Qt.Checked]
        elif isinstance(feld, tuple):
            setattr(z, k, tuple(None if f.value() <= f.minimum() else f.value() for f in feld))
        else:
            setattr(z, k, feld.isChecked())
        self.knopf._geaendert()

    def aus_zustand(self) -> None:
        """Felder aus dem Zustand des Knopfs, ohne Signale."""
        z = self.knopf.zustand
        self._sperre = True
        try:
            for k, feld in self.felder.items():
                wert = getattr(z, k)
                if isinstance(feld, Segmente):
                    feld.waehlen(BAUART_WERTE.index(wert) if wert in BAUART_WERTE else 0)
                elif isinstance(feld, QComboBox):
                    i = next((i for i in range(feld.count()) if _gleich(feld.itemData(i), wert)), 0)
                    feld.setCurrentIndex(i)
                elif isinstance(feld, QListWidget):
                    gewaehlt = {tag_schluessel(t) for t in wert}
                    for i in range(feld.count()):
                        item = feld.item(i)
                        item.setCheckState(Qt.Checked if tag_schluessel(item.data(Qt.UserRole)) in gewaehlt
                                           else Qt.Unchecked)
                elif isinstance(feld, tuple):
                    for f, w in zip(feld, wert):
                        f.setValue(f.minimum() if w is None else w)
                else:
                    feld.setChecked(bool(wert))
            self.knopf_zuruecksetzen.setEnabled(z.aktiv)
            self._sperren()
        finally:
            self._sperre = False

    def _sperren(self) -> None:
        """Bei Bauart Flach gelten Größe und Höhe in Einheiten nicht (Block 146): Die Zeilen sind gesperrt, der
        Tooltip nennt den Grund. Ihr Wert bleibt und wirkt bei Alle weiter auf die Gridfinity-Bins."""
        flach = getattr(self.knopf.zustand, "bauart", None) == fl.BAUART_FLACH
        for k, (label, zeile) in self._bereich_zeilen.items():
            if k not in ("groesse", "hoehe"):
                continue
            label.setEnabled(not flach)
            zeile.setEnabled(not flach)
            label.setToolTip(tx("allgemein.filter.nur_gridfinity_tipp") if flach
                             else tx(f"allgemein.filter.{k}_tipp"))

    def auswahl_fuellen(self, k: str, werte: list[tuple[object, str]]) -> None:
        """Einträge eines Auswahlfelds (nach „Alle“) bzw. der Tag-Liste: (Wert, Anzeige)."""
        feld = self.felder.get(k)
        if feld is None:
            return
        self._sperre = True
        try:
            if isinstance(feld, QComboBox):
                while feld.count() > 1:
                    feld.removeItem(1)
                for wert, text in werte:
                    feld.addItem(text, wert)
            elif isinstance(feld, QListWidget):
                feld.clear()
                for wert, text in werte:
                    item = QListWidgetItem(text)
                    item.setData(Qt.UserRole, wert)
                    item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Unchecked)
                    feld.addItem(item)
                feld.setVisible(bool(werte))
                self.label_keine_tags.setVisible(not werte)
                # Höhe nach der Zahl der Tags, ab TAGS_ZEILEN rollt die Liste
                zeile = feld.fontMetrics().height() + 10          # Polster der Einträge, siehe farben_neu
                feld.setFixedHeight(min(TAGS_ZEILEN, max(1, len(werte))) * zeile + 8)
        finally:
            self._sperre = False
        self.aus_zustand()

    # Aussehen und Öffnen

    def farben_neu(self) -> None:
        """Farben aus dem Farbmodus, beim Aufbau, beim Öffnen und nach einem Wechsel (Block 120)."""
        self.setStyleSheet(
            f"QFrame#filterfeld {{ background: {_css('karte')}; border: 1px solid {_css('rahmen_feld')}; "
            f"border-radius: 0; }}"
            f"QFrame#filterfeld QLabel:disabled {{ color: {_css('text_aus')}; }}"     # Größe bei Flach (Block 146)
            f"QListWidget#filtertags {{ background: {_css('panel')}; border: 1px solid {_css('rahmen')}; "
            f"border-radius: 6px; color: {_css('text')}; padding: 2px; outline: none; }}"
            f"QListWidget#filtertags::item {{ padding: 3px 4px; border: none; }}"
            f"QListWidget#filtertags::item:hover {{ background: {_css('karte_hover')}; }}"
            f"QListWidget#filtertags::indicator {{ width: 14px; height: 14px; border-radius: 4px; "
            f"border: 2px solid {_css('haken_rahmen')}; background: transparent; }}"
            f"QListWidget#filtertags::indicator:checked {{ background: {_css('akzent')}; "
            f"border-color: {_css('akzent')}; }}")

    def oeffnen(self) -> None:
        self.farben_neu()
        self.aus_zustand()
        self.adjustSize()
        knopf = self.knopf
        pos = knopf.mapToGlobal(QPoint(0, knopf.height() + 4))
        bildschirm = (knopf.screen() or QApplication.primaryScreen()).availableGeometry()
        x = min(max(pos.x(), bildschirm.left()), bildschirm.right() - self.width())
        y = pos.y()
        if y + self.height() > bildschirm.bottom():
            y = max(bildschirm.top(), knopf.mapToGlobal(QPoint(0, 0)).y() - self.height() - 4)
        self.move(x, y)
        self.show()

    def hideEvent(self, event) -> None:  # noqa: N802
        self.zu_seit = time.monotonic()
        super().hideEvent(event)


class FilterKnopf(QPushButton):
    """Knopf „Filter (n)“ mit Klappfeld; siehe Modulkopf. `art` ist `filter.WERKZEUG`, `EINSATZ` oder `SCHUBLADE`."""

    geaendert = Signal()

    def __init__(self, art: str, parent: QWidget | None = None) -> None:
        super().__init__(knopf_text(0), parent)
        self.zustand = fl.Filterzustand(art)
        self.setObjectName("filterknopf")
        self.setFocusPolicy(Qt.TabFocus)
        self.setToolTip(tx(f"allgemein.filter.tipp_{art}"))
        self.setAccessibleName(tx("allgemein.filter.zugang"))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.feld = FilterFeld(self)
        self.clicked.connect(self._geklickt)

    @property
    def art(self) -> str:
        return self.zustand.art

    def anzahl_aktiv(self) -> int:
        return self.zustand.anzahl_aktiv()

    def _geklickt(self) -> None:
        if time.monotonic() - self.feld.zu_seit < 0.25:     # der Klick hat das offene Feld gerade geschlossen
            return
        self.feld.oeffnen()

    def _text_neu(self) -> None:
        self.setText(knopf_text(self.anzahl_aktiv()))
        self.feld.knopf_zuruecksetzen.setEnabled(self.zustand.aktiv)

    def _geaendert(self) -> None:
        self._text_neu()
        self.geaendert.emit()

    def setzen(self, melden: bool = True, **kriterien) -> None:
        """Kriterien setzen wie im Klappfeld (Felder folgen), mit `melden` danach `geaendert`."""
        for k, wert in kriterien.items():
            if not hasattr(self.zustand, k) or k == "art":
                raise AttributeError(k)
            setattr(self.zustand, k, list(wert) if k == "tags" else wert)
        self.feld.aus_zustand()
        if melden:
            self._geaendert()
        else:
            self._text_neu()

    def zuruecksetzen(self, melden: bool = True) -> bool:
        """Alle Filter aufheben; gibt an, ob einer aktiv war. Mit `melden` kommt `geaendert`."""
        war = self.zustand.aktiv
        self.zustand.zuruecksetzen()
        self.feld.aus_zustand()
        self._text_neu()
        if melden and war:
            self.geaendert.emit()
        return war

    def werte_setzen(self, kategorien: list[tuple[str, str]] | None = None, hersteller: list[str] | None = None,
                     tags: list[str] | None = None, schraenke: list[tuple[tuple[str, int], str]] | None = None) -> bool:
        """Werte der Auswahlfelder aus den Daten: Kategorien als (Schlüssel, Anzeige), Hersteller und Tags als Text,
        Schränke als (Schlüssel, Anzeige). Gewählte Werte, die es nicht mehr gibt, fallen aus dem Zustand; gibt an,
        ob das geschah. Sendet kein Signal (der Besitzer füllt danach ohnehin die Liste)."""
        z = self.zustand
        vorher = z.kopie()
        if kategorien is not None and "kategorie" in self.feld.felder:
            if z.kategorie is not None and z.kategorie not in {k for k, _t in kategorien}:
                z.kategorie = None
            self.feld.auswahl_fuellen("kategorie", list(kategorien))
        if hersteller is not None and "hersteller" in self.feld.felder:
            if z.hersteller is not None and z.hersteller.casefold() not in {h.casefold() for h in hersteller}:
                z.hersteller = None
            self.feld.auswahl_fuellen("hersteller", [(h, h) for h in hersteller])
        if tags is not None and "tags" in self.feld.felder:
            vorhanden = {tag_schluessel(t) for t in tags}
            z.tags = [t for t in z.tags if tag_schluessel(t) in vorhanden]
            self.feld.auswahl_fuellen("tags", [(t, t) for t in tags])
        if schraenke is not None and "schrank" in self.feld.felder:
            if z.schrank is not None and tuple(z.schrank) not in {k for k, _t in schraenke}:
                z.schrank = None
            self.feld.auswahl_fuellen("schrank", list(schraenke))
        self.feld.aus_zustand()
        self._text_neu()
        return z != vorher

    def ergebnis_setzen(self, text: str) -> None:
        """Ergebnis unten im Klappfeld, etwa „3 von 12 Werkzeuge“."""
        self.feld.label_ergebnis.setText(text)

    def ergebnis(self) -> str:
        return self.feld.label_ergebnis.text()


# Grund der Suche als zweite, gedämpfte Zeile eines Listeneintrags (Planer, S49)

ROLLE_GRUND = Qt.UserRole + 41


class GrundZeile(QStyledItemDelegate):
    """Zeichnet einen Listeneintrag wie gewohnt und darunter den Grund (`ROLLE_GRUND`) in gedämpfter Farbe. Ohne
    Grund bleibt alles beim Standard."""

    def _rechtecke(self, option, index) -> tuple:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        stil = opt.widget.style() if opt.widget is not None else QApplication.style()
        text = stil.subElementRect(QStyle.SE_ItemViewItemText, opt, opt.widget).adjusted(2, 0, -2, 0)
        return opt, stil, text

    def sizeHint(self, option, index):  # noqa: N802
        groesse = super().sizeHint(option, index)
        grund = index.data(ROLLE_GRUND)
        if not grund:
            return groesse
        breite = max(60, (option.widget.viewport().width() if option.widget is not None else 200) - 16)
        fm = option.fontMetrics
        hoch = fm.boundingRect(0, 0, breite, 10_000, Qt.TextWordWrap, grund).height()
        groesse.setHeight(groesse.height() + hoch + 2)
        return groesse

    def paint(self, painter, option, index) -> None:
        grund = index.data(ROLLE_GRUND)
        if not grund:
            super().paint(painter, option, index)
            return
        opt, stil, _text = self._rechtecke(option, index)
        haupt = opt.text
        opt.text = ""
        stil.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        rahmen = stil.subElementRect(QStyle.SE_ItemViewItemText, opt, opt.widget).adjusted(2, 2, -2, -2)
        gewaehlt = bool(opt.state & QStyle.State_Selected)
        fm = opt.fontMetrics
        oben = fm.boundingRect(rahmen, Qt.TextWordWrap, haupt)
        painter.save()
        painter.setFont(opt.font)
        painter.setPen(opt.palette.color(QPalette.HighlightedText if gewaehlt else QPalette.Text))
        painter.drawText(rahmen, Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignTop, haupt)
        unten = rahmen.adjusted(0, oben.height() + 2, 0, 0)
        painter.setPen(farbe("text_gedaempft"))
        painter.drawText(unten, Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignTop, grund)
        painter.restore()
